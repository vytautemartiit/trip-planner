import auth

PASSWORD = "correct horse 1"


def login(client, username, password, ip="1.2.3.4"):
    return client.post("/auth/login", json={"username": username, "password": password},
                       headers={"CF-Connecting-IP": ip})


def test_one_network_cannot_keep_guessing(client, signup, monkeypatch):
    monkeypatch.setattr(auth, "MAX_FAILED_LOGINS_PER_IP", 3)
    signup("Ona")
    # wrong passwords for different usernames, so the per-username lock never kicks in
    for name in ("a1", "a2", "a3"):
        assert login(client, name, "wrong password").status_code == 401
    assert login(client, "ona", PASSWORD).status_code == 429  # this network is paused, even with the right password
    assert login(client, "ona", PASSWORD, ip="5.6.7.8").status_code == 200  # other networks are not


def test_signups_per_network_are_limited(client, monkeypatch):
    monkeypatch.setattr(auth, "MAX_SIGNUPS_PER_IP", 2)

    def register(name, ip="1.2.3.4"):
        return client.post("/auth/register", headers={"CF-Connecting-IP": ip}, json={
            "accept_terms": True, "username": name, "password": PASSWORD, "display_name": name,
            "home_country": "LT", "languages": ["lt"],
        })

    assert register("bot1").status_code == 200
    assert register("bot2").status_code == 200
    assert register("bot3").status_code == 429
    assert register("ona", ip="5.6.7.8").status_code == 200


def test_change_password(client, signup):
    here = signup("Ona")
    other_device = {"Authorization": f"Bearer {login(client, 'ona', PASSWORD).json()['token']}"}

    body = {"current_password": "not it", "new_password": "a brand new one"}
    assert client.post("/auth/password", headers=here, json=body).status_code == 401
    body = {"current_password": PASSWORD, "new_password": "short"}
    assert client.post("/auth/password", headers=here, json=body).status_code == 400

    body = {"current_password": PASSWORD, "new_password": "a brand new one"}
    assert client.post("/auth/password", headers=here, json=body).status_code == 200
    assert client.get("/auth/me", headers=here).status_code == 200  # still logged in here
    assert client.get("/auth/me", headers=other_device).status_code == 401  # logged out elsewhere
    assert login(client, "ona", PASSWORD).status_code == 401
    assert login(client, "ona", "a brand new one").status_code == 200


def test_change_password_needs_login(client):
    body = {"current_password": PASSWORD, "new_password": "a brand new one"}
    assert client.post("/auth/password", json=body).status_code == 401


def test_only_our_site_may_call_the_api(client):
    ours = client.get("/health", headers={"Origin": "https://vytautemartiit.github.io"})
    assert ours.headers.get("access-control-allow-origin") == "https://vytautemartiit.github.io"
    other = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in other.headers
