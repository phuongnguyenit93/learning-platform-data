# Cookie fixation: preventing attackers from fixing a victim's session ID

## 1. What is cookie fixation?

**Session fixation** is an attack in which an attacker causes the victim's browser to use a session identifier (session ID) that the attacker already knows or can predict. If the application continues using that same session ID after the victim logs in, the attacker can reuse the known ID to access the authenticated session.

In web applications, the session ID is commonly stored in a cookie:

```http
Set-Cookie: sessionid=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cookies let the browser automatically send the session ID to the server on matching requests. This is convenient for session management, yet it creates an essential requirement: **a pre-login session ID must never continue as an authenticated session ID**.

Consider the scenario:

1. The attacker obtains a valid but unauthenticated session ID, such as an anonymous session.
2. The attacker finds a way to make the victim's browser use that session ID.
3. The victim logs in to the application.
4. If the server attaches the login state to the same session ID without changing the ID, the attacker still knows that ID.
5. The attacker sends requests with the known session ID; if the session remains active and the server accepts it, the account can be accessed unauthorizedly.

**Core point:** the application transitioned a session identifier known to an attacker from an unauthenticated state to an authenticated state. The primary defense is to **generate a new session ID after authentication or privilege changes, while invalidating the old session ID**.

Within the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, cookie fixation connects cookie scope, `Domain`, host-only, `SameSite`, `HttpOnly`, `Secure`, and browser trust boundaries. Cookie attributes matter greatly, yet server-side session lifecycle management is central to fixing this flaw.

### Learning outcomes

After this lesson, learners will be able to:

1. Describe the session fixation flow and distinguish it from session hijacking.
2. Identify sources that allow a session ID to be fixed: URLs, cookie injection, untrusted subdomains, or flawed session handling.
3. Explain why merely enabling `HttpOnly`, `Secure`, or `SameSite` is not enough.
4. Design a workflow to rotate session IDs after login, MFA, and privilege changes.
5. Choose host-only cookies with the `__Host-` prefix where appropriate to reduce subdomain risks.
6. Write tests confirming that pre- and post-authentication session IDs differ, old IDs no longer work, and logged-out sessions are revoked.

## 2. Session IDs and the lifecycle of a session

An application typically has multiple states:

| State | Example | Privileges |
| --- | --- | --- |
| No session | User just opened the page | No session state |
| Anonymous session | Temporary cart, language, login step | No account privileges |
| Authenticating | Entered password but awaiting MFA | Full privileges not yet granted |
| Authenticated | Login complete | Account-level privileges |
| Elevated | Confirmed MFA or admin operation | Higher privileges, requires re-binding the session |
| Logged out / expired | Session revoked or timed out | Access to protected resources denied |

The server usually maintains a session record:

```text
session ID ──> session store
                ├── userId
                ├── authenticated = true/false
                ├── createdAt
                ├── lastActivityAt
                ├── authenticationLevel
                └── expiry / revocation state
```

The session ID should be an opaque, unpredictable string generated with a cryptographically secure pseudorandom number generator (CSPRNG). The client does not need to know the user ID, roles, or sensitive data inside the session store; it holds only a reference identifier.

A good session ID needs to:

- Have enough entropy to be infeasible to guess via brute force.
- Contain no personal information or inferable privilege data.
- Be transmitted over HTTPS.
- Have its active status verified by the server on every request requiring authentication.
- Have a clear lifecycle: issuance, rotation, expiration, revocation, and logout.

Many frameworks provide built-in session middleware and session stores. Prefer maintained libraries, secure configurations, and official rotate/regenerate APIs rather than writing custom ID generation or manual session cookie parsing.

## 3. Session fixation flow

### 3.1. High-level attack diagram

```mermaid
sequenceDiagram
    participant Attacker as Attacker
    participant Victim as Victim's browser
    participant App as Application
    Attacker->>App: Obtain unauthenticated session ID S1
    Attacker->>Victim: Cause browser to use S1
    Victim->>App: Log in with cookie S1
    App->>App: Flaw: attach login state to S1
    App-->>Victim: Login succeeds, still using S1
    Attacker->>App: Send request with known S1
    App-->>Attacker: Accept authenticated session (if S1 remains valid)
```

This diagram illustrates an application with flawed session management. How an attacker gets the victim's browser to use a known ID depends on the attack surface and application configuration; specific techniques vary. The core design flaw is that the server **does not change the session ID when transitioning from anonymous to authenticated**.

### 3.2. Correct lifecycle

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant App as Application
    participant Store as Session store
    Browser->>App: First request
    App->>Store: Create anonymous session S1
    App-->>Browser: Set-Cookie S1
    Browser->>App: Log in with S1
    App->>Store: Authentication succeeds
    App->>Store: Create new session S2
    App->>Store: Copy allowed anonymous data to S2
    App->>Store: Revoke S1
    App-->>Browser: Set-Cookie S2
    Browser->>App: Next request with S2
    App->>Store: Verify S2 and permissions
    Store-->>App: Valid session
    App-->>Browser: Authorized response
```

After login, the new session must be issued securely. The server must not leave the old session able to access the authenticated state. If preserving an anonymous cart or language preference is needed, copy only permitted data to the new session and invalidate the old ID.

## 4. Distinguishing session fixation from session hijacking

Both attacks can lead to similar consequences, yet they differ in starting point:

| Aspect | Session fixation | Session hijacking |
| --- | --- | --- |
| Core idea | Cause the victim to use a session ID the attacker already knows | Steal or take over use of the victim's valid session ID |
| When the attacker learns the ID | Can be known before the victim logs in | Usually after the session has been created/authenticated |
| Typical primary flaw | Not rotating the ID after authentication or accepting client-controlled IDs | Session ID leaked via XSS, insecure network, logs, devices, or other channels |
| Central defense | Regenerate ID on authentication/privilege change; reject IDs from untrusted sources | Protect session secrecy, TLS, XSS defense, cookie flags, detection and revocation |

An application can suffer from both. For instance, XSS can let an attacker manipulate cookies or steal tokens; overly broad cookie `Domain` scopes can enable untrusted subdomains to interfere. Thus, you must both protect how session IDs are generated and transmitted and manage their lifecycle properly.

## 5. Pathways leading to session fixation

### 5.1. Session IDs in URLs

Some legacy systems place session IDs in query strings or paths:

```text
https://app.example.com/login?sessionid=known-value
https://app.example.com;jsessionid=known-value/profile
```

If the server accepts a session ID from a URL and uses it to restore a session, an attacker can send a link containing a known ID. URLs can also be saved in browser history, server logs, analytics, bookmarks, or `Referer` headers depending on policy.

**Defense:** never use URLs as a transport for session IDs. Accept session tokens only through securely configured cookies or a dedicated authentication mechanism. Reject unexpected session ID parameters; never automatically prefer a URL session ID when a cookie also exists.

### 5.2. Cookie injection from a subdomain

Suppose the application sets a session cookie with a broad `Domain`:

```http
Set-Cookie: session=server-value; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

The cookie can be sent to matching subdomains. If a subdomain like `legacy.example.com` or `preview.example.com` is compromised, an attacker can attempt to set a same-named cookie for the parent domain or create ambiguous cookies. When the application uses that cookie as a session ID without rotating after login, fixation risk rises.

**Defense:** prefer host-only cookies for sessions. For HTTPS applications, consider the `__Host-` prefix so browsers enforce `Secure`, `Path=/`, and no `Domain`. Inventory subdomains, DNS/CNAME records, and third-party services.

### 5.3. Client-chosen session IDs

If the server lets the client send an arbitrary value and creates/restores a session under that value, the session ID can be guessed or fixed. Example flawed design:

```text
If request has ?sid=...:
    use that sid as the session ID
If no session exists:
    create a session using the client-sent sid
```

The server must generate session IDs itself via CSPRNG and control issuance. Never let the client choose a session identifier, even if the value looks like a random token.

### 5.4. Failing to rotate after login or privilege elevation

Even when the server generates an initial random ID, the application remains vulnerable to fixation if it keeps that ID after login. Risk also arises when:

- The user completes MFA.
- The account switches to an administrative role.
- The user re-confirms their password to perform a sensitive operation.
- An anonymous session is upgraded into an account session.
- A federated login flow completes.

Rotate the session ID at boundaries where authentication state or privilege changes, not only when the user enters a password the first time.

## 6. What do cookie flags help with and what do they miss?

Cookie flags reduce certain attack surfaces, yet they do not replace regenerating the session ID.

| Attribute | Role | Limitations regarding fixation |
| --- | --- | --- |
| `Secure` | Sends the cookie only over secure connections per browser rules | Does not stop an untrusted HTTPS subdomain from setting a broad `Domain` cookie |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie` | Does not stop the browser from sending the cookie; does not fix a server reusing the session ID |
| `SameSite` | Restricts sending cookies in certain cross-site contexts | Does not block all same-site sources or cookie injection; does not replace session rotation |
| `Domain` | Defines the host scope receiving the cookie | A broad `Domain` increases hosts that can receive and set same-named cookies |
| `Path` | Limits request paths to which the cookie is sent | Not a strong security boundary and does not prevent session fixation |
| `__Host-` prefix | Enforces a host-only cookie with `Secure` and root `Path` in supporting browsers | Reduces subdomain cookie injection, yet the server must still rotate IDs |

### 6.1. Recommended session cookie configuration

For an HTTPS application on a single host, you can use:

```http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Points to note:

- No `Domain`, so the cookie is host-only.
- `__Host-` requires `Secure`, `Path=/`, and no `Domain` on prefix-supporting browsers.
- `HttpOnly` reduces the risk of JavaScript reading the session cookie directly.
- `SameSite=Lax` is a common choice; the application should evaluate login flows, navigations, and CSRF to select the right policy.
- The session ID must be newly generated by the server after login and privilege elevation.

If the application genuinely needs to share sessions across subdomains, evaluate the architecture and per-host risks. Never drop the `__Host-` prefix or widen `Domain` just as a quick workaround for session sharing.

## 7. Server-side defense workflow

### 7.1. Before authentication

- Only the server generates session IDs using a CSPRNG.
- Never accept session IDs via URLs, hidden form fields, or client-chosen parameters.
- Never reuse a user-supplied ID to create a new session.
- If creating an anonymous session, attach only non-sensitive data and restrict that session's privileges.
- Cookies must have narrow scope and proper flags.

### 7.2. Upon successful authentication

A secure login flow:

1. Verify credentials and required authentication steps.
2. Create a new session ID using the session manager/framework.
3. Attach user identity and authentication level to the new session.
4. Copy valid anonymous data if required by business logic.
5. Revoke the old session ID; ensure the old ID cannot access the authenticated state.
6. Send the new cookie via `Set-Cookie` with appropriate flags.

Rotation and revocation should occur as a consistent operation in the session store. Avoid a window where both the old ID and new ID can be used to access the same authenticated session.

### 7.3. Upon privilege elevation or sensitive state change

Rotate or re-issue the session after milestones such as:

- Completing MFA or step-up authentication.
- Switching from a regular user account to administrative privileges.
- Changing password, recovery email, or authentication methods.
- Linking or unlinking external accounts.
- Completing sign-in via an identity provider.

The goal is to ensure a session ID originating in a lower-privilege state never continues representing a higher-privilege state.

### 7.4. Upon logout or session revocation

Logout must:

1. Invalidate the session on the server or mark the token invalid.
2. Delete the cookie in the browser via a `Set-Cookie` header matching the name, host-only/`Domain` scope, and `Path`.
3. Revoke related refresh tokens or sessions if policy requires.
4. Ensure requests using the old ID are rejected.

Merely deleting the cookie in the browser without revoking the session on the server is insufficient: a leaked copy of the session ID can still be used until expiration.

## 8. Implementation example: rotating the session after login

The example below illustrates the **processing flow**, independent of a specific framework. Function names are illustrative; in real applications, use the official regenerate/rotate API of your session library.

```js
async function completeLogin(req, res, credentials) {
  const user = await verifyCredentials(credentials);
  if (!user) {
    return res.status(401).json({ error: "invalid_credentials" });
  }

  // Do not keep using the current anonymous session ID.
  const previousSessionId = req.session?.id;

  // Illustrative API: generate a new session ID via CSPRNG.
  const newSession = await sessionStore.create({
    userId: user.id,
    authenticated: true,
    authenticationLevel: "password",
    createdAt: Date.now()
  });

  // Only migrate vetted anonymous data.
  await migrateAllowedAnonymousData(previousSessionId, newSession.id);

  // Revoke old ID; the old ID must not map to an authenticated session.
  if (previousSessionId) {
    await sessionStore.revoke(previousSessionId);
  }

  res.setHeader(
    "Set-Cookie",
    "__Host-session=" + newSession.id + "; Path=/; Secure; HttpOnly; SameSite=Lax"
  );
  return res.json({ authenticated: true });
}
```

**Points to adapt in real implementations:**

- Use a session manager supporting ID regeneration with clear error handling/rollback.
- Ensure creating the new session and revoking the old session do not leave a half-completed state.
- Never log session IDs or send them to analytics.
- Never copy privilege data or authentication flags from an anonymous session.
- Configure cookies in a single place to avoid inadvertently emitting multiple conflicting `Set-Cookie` headers.
- Never return the session ID in a JSON response body; browsers receive cookies via headers.

### 8.1. Middleware/framework example

In frameworks with session middleware, look up the officially documented API for regenerate/rotate operations. Pseudocode example:

```js
await session.regenerate();
session.userId = user.id;
session.authenticated = true;
await session.save();
```

Do not assume every library uses the same function name or exact semantics. Verify that:

- A new session ID is genuinely created.
- The old session is invalidated or no longer maps to the login state.
- A new cookie is issued.
- Anonymous data is transferred only via an allowlist.
- In distributed session storage, all nodes observe revocation consistently.

## 9. Session fixation in JWT-based systems

JWTs are often used as bearer tokens and can be stored in cookies. Even without a traditional session store, fixation risk can still appear if the application accepts client-supplied tokens or keeps a pre-authentication token.

Principles:

- The server issues a fresh token after authentication; never elevate a client-chosen anonymous token.
- Tokens must have a valid signature, verified `iss`/`aud`/`exp`, and securely configured algorithms.
- Never place JWTs in URLs or logs.
- If early revocation before `exp` is needed, use revocation mechanisms such as a `jti` denylist, token version, or refresh-token rotation depending on architecture.
- If stored in a cookie, still configure `Secure`, `HttpOnly`, `SameSite`, and corresponding CSRF defenses.

Self-contained JWTs can be harder to revoke than session IDs referencing a server-side store. Never treat a JWT signature as anti-fixation protection; a signature only proves the token was issued by someone with the corresponding key and has not been altered under the verified algorithm.

## 10. Additional measures

### 10.1. TLS and HSTS

HTTPS protects cookies in transit and reduces the risk of observation or tampering by intermediaries. `Secure` restricts cookies to secure connections; HSTS instructs browsers to use HTTPS for the host during the policy window. These measures protect transport, yet **do not replace session ID rotation**.

### 10.2. Session ID entropy and lifetime

- Use a CSPRNG and sufficiently high-entropy session IDs (common guidance requires at least 64 bits of entropy; modern designs often choose 128 random bits or more for opaque IDs).
- Apply idle timeouts and absolute timeouts commensurate with sensitivity.
- Revoke sessions on logout, password change, or risk events per policy.
- Never reuse revoked session IDs.

Timeouts limit the exploitation window if an ID leaks, yet do not fix fixation while the session remains active.

### 10.3. Monitoring and detection

Log security events without logging raw session IDs:

- Session ID rotated after login/MFA/step-up.
- New login on an existing session.
- Requests using a revoked or old session.
- Anomalous sessions per risk detection policy.

When log correlation is needed, use a reference ID that cannot serve as a bearer credential; never put cookies or tokens into application logs, traces, URLs, or analytics.

Do not rely on IP or User-Agent binding as the sole anti-fixation layer. Mobile users, proxies, corporate networks, and browser updates can change these values; they can serve as auxiliary risk signals, not reliable identifiers.

## 11. Practice: verifying session rotation

Practice on a test application you control using dummy accounts and an isolated session store. The goal is to verify the **session lifecycle**, without needing to perform cookie fixation attacks on another user's browser.

### 11.1. Preparation

Create three test endpoints:

| Endpoint | Behavior |
| --- | --- |
| `GET /session` | Create or return an anonymous session |
| `POST /login` | Authenticate dummy account and rotate session |
| `POST /logout` | Revoke current session and delete cookie |

The session store must support looking up IDs and active/revoked status. Every ID must be generated server-side via CSPRNG. Do not accept `sid` parameters from query strings, paths, or forms.

### 11.2. Test matrix

| ID | Action | Expected result |
| --- | --- | --- |
| FIX-01 | Call `GET /session` initially | Server creates anonymous session `S1` |
| FIX-02 | Log in successfully using `S1` | Server issues `S2` distinct from `S1` |
| FIX-03 | Send protected request using `S2` | Server confirms identity and allows per permissions |
| FIX-04 | Send protected request using `S1` | Server rejects because `S1` is revoked or unauthenticated |
| FIX-05 | Failed login | Does not elevate anonymous session; does not create authenticated state |
| FIX-06 | Complete MFA | Session is rotated or authentication level is elevated per policy |
| FIX-07 | Log out using `S2` | Server revokes `S2` and browser receives expired cookie |
| FIX-08 | Resend request using `S2` after logout | Server rejects |
| FIX-09 | Send `?sid=known-value` | Server ignores or rejects the session ID parameter; does not use it as ID |
| FIX-10 | Set same-named cookie from subdomain in lab | App's host-only/`__Host-` session cookie is not replaced by the subdomain-set domain cookie |

### 11.3. Observing in DevTools

1. Open DevTools → **Application/Storage → Cookies**.
2. Call `GET /session`; note the cookie name and session ID `S1` in the lab environment (do not put real IDs in reports).
3. Log in; verify the response includes a new `Set-Cookie` and the browser stores an ID different from `S1`.
4. Open Network and check that post-login requests send the new ID.
5. In the server-side test environment, resend `S1` and verify the server rejects it.
6. Log out, verify the cookie is deleted, and confirm the session store revoked the ID.

In production, DevTools may display cookies for debugging, yet never capture or share real session values. In reports, state only "ID changed/unchanged" or use masked dummy values.

### 11.4. Pseudocode for automated tests

```js
describe("session fixation defenses", () => {
  it("rotates the anonymous session and revokes old IDs", async () => {
    const anonymous = await client.get("/session");
    const oldId = readCookie(anonymous, "__Host-session");

    const login = await client.post("/login", validTestCredentials);
    const newId = readCookie(login, "__Host-session");

    expect(newId).toBeTruthy();
    expect(newId).not.toBe(oldId);
    const response = await requestWithSession(oldId, "/account");
    expect(response.status).toBe(401);

    await client.post("/logout");
    const logoutCheck = await requestWithSession(newId, "/account");
    expect(logoutCheck.status).toBe(401);
  });
});
```

This is pseudocode because test client APIs, reading `Set-Cookie`, and crafting isolated requests depend on the framework. In real tests, keep `oldId` and `newId` scoped to the test, inspect the session store, and ensure requests send the intended cookies.

## 12. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "If a cookie has `HttpOnly`, fixation is impossible." | `HttpOnly` restricts JavaScript from reading cookies; it does not ensure session ID rotation |
| "`Secure` prevents all forged cookies." | `Secure` protects transmission over insecure connections; an untrusted HTTPS subdomain can still be a cookie injection surface if `Domain` is broad |
| "`SameSite=Strict` is enough." | `SameSite` does not block all same-site sources and does not fix servers reusing IDs |
| "A random session ID does not need to change after login." | The ID could already be known to an attacker beforehand; rotate at authentication boundaries |
| "Just delete the cookie on logout." | You must revoke the session server-side; copies of the old ID can still be used |
| "Session IDs can be sent in URLs for compatibility." | URLs leak into history, logs, referrers, and links; never use them as a session channel |
| "`Domain` cookies let subdomains share sessions safely." | Broad `Domain` widens hosts receiving cookies and risk from untrusted subdomains |
| "Signed JWTs prevent fixation." | Signatures do not replace issuing fresh tokens, lifecycle management, and revocation |
| "IP/User-Agent binding is enough." | Those values change and should only be auxiliary signals |
| "Rotate the ID while leaving the old ID active." | The old ID must be revoked or lose access to authenticated state |

## 13. Capstone scenario: application with an anonymous cart and login

**Context:** an online store creates an anonymous session to store a shopping cart. Users can log in with a password and complete MFA. The current session cookie is a domain cookie `Domain=example.com`, shared across `shop.example.com`, `api.example.com`, and `preview.example.com`.

Redesign it:

1. Separate anonymous cart state from authentication state; never grant account privileges to an anonymous session.
2. Choose host-only cookies for the app if architecture allows; consider `__Host-session` with `Secure; HttpOnly; Path=/`.
3. After password validation, create a new session; after MFA, rotate or elevate authentication context per policy and revoke the old session.
4. Transfer only validated cart items to the new session; never transfer roles, user IDs, or an `authenticated` flag from the client.
5. Revoke the old session and verify it cannot access account endpoints.
6. Upon logout, revoke server-side and delete the cookie with the matching scope.
7. Audit whether `preview`/`upload`/`legacy` subdomains can receive or set cookies.
8. Add CSRF protection for state-changing operations; `SameSite` is only a supplementary mitigation layer.

### Sample report

| Asset | Risk | Mitigation | Evidence |
| --- | --- | --- | --- |
| Anonymous session | ID fixed before login | Server-issued ID, limited privileges, reject URL IDs | `S1` generated randomly |
| Post-login session | Attacker knows `S1` and uses it after login | Rotate `S1` → `S2` and revoke `S1` | `S2` differs from `S1`; request with `S1` returns 401 |
| Post-MFA session | Low-privilege ID continues representing high privileges | Controlled rotation or authentication context upgrade | Pre-step-up session invalidated |
| Session cookie | Subdomain receives or overwrites cookie | Host-only, `__Host-` prefix, subdomain review | Cookie not sent to other hosts |
| Logout | Copied session ID remains valid | Server-side revocation and cookie expiration | Requests with old ID rejected |

### Completion criteria

A design meets requirements when:

- Session IDs are generated by the server, never chosen by the client.
- A new session ID is issued after login and necessary privilege elevations.
- Old IDs cannot access authenticated state.
- Cookies have scope and flags matching the architecture.
- Logout revokes the session on the server.
- Sensitive endpoints maintain authentication, authorization, and CSRF protection.
- Automated tests or verification evidence exist for each condition.

## 14. Cookie fixation prevention checklist

- [ ] Never accept session IDs from URLs, queries, paths, or hidden form fields.
- [ ] Server generates IDs via CSPRNG, sufficiently random and opaque.
- [ ] Rotate session IDs after successful login.
- [ ] Rotate or re-issue sessions upon completing MFA/step-up or privilege elevation.
- [ ] Revoke old session IDs after rotation.
- [ ] Transfer only allowlisted anonymous data to the new session.
- [ ] Use HTTPS and appropriate `Secure`, `HttpOnly`, and `SameSite` attributes.
- [ ] Prefer host-only cookies; consider the `__Host-` prefix.
- [ ] Avoid broad `Domain` scopes unless sharing is genuinely needed.
- [ ] Never let session IDs appear in URLs, logs, analytics, or referrers.
- [ ] Enforce idle timeout, absolute timeout, and revocation mechanisms.
- [ ] Logout must invalidate the session server-side and delete the cookie with matching scope.
- [ ] Test that old IDs are rejected after login, MFA, and logout.

### Key takeaway

**Cookie fixation happens when an application lets a session ID known beforehand by an attacker continue representing the victim's authenticated session.** The decisive defense is for the server to generate a new ID after login and privilege changes, revoke the old ID, and reject client-controlled IDs. `Secure`, `HttpOnly`, `SameSite`, host-only, and the `__Host-` prefix narrow the attack surface, yet they do not replace session lifecycle management. Authentication, authorization, CSRF protection, and session revocation must still be enforced on the server.
