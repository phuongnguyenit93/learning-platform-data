# How Are Tokens Different from Sessions and Cookies?

When logging into an application, the browser may hold a cookie, the server may create a session, and an API may require an access token. These three concepts often appear together and are easily used interchangeably. However, they answer **three different questions**:

- **Session:** How does the application maintain a user's login state or interaction state?
- **Token:** What proof/authorization value does the client present for the server to authenticate and make access decisions?
- **Cookie:** By what mechanism does the browser store and automatically send a value to the server over HTTP?

A single system can use all three at once: the server holds a session, the browser holds a **session ID** in a cookie, and the backend uses an **access token** to call another API. Therefore, choosing "session vs. cookie vs. token" is often the wrong question: you need to identify **state**, **credentials**, and **transport/storage mechanism** first.

## 1. Understanding the Three Concepts Precisely

### 1.1. Session: A Working Session, Often Tied to Server-Side State

A session is the context of a sequence of interactions: for example, "user A logged in at 09:00, session expires after 30 minutes of inactivity." In a **server-side session** architecture, the server generates an unpredictable random identifier (session ID) and stores a corresponding record:

~~~text
Session store
  sessionId = "v7N...random..."
    userId      = 42
    loginAt     = 2026-11-23T09:00:00+07:00
    expiresAt   = ...
    privileges  = ...
~~~

Each request carrying the session ID is looked up by the server to determine whether the session is still valid and what permissions the user has. The session ID itself typically does not contain a name, role, or password; it is a **lookup key**, though anyone who steals an active session ID can typically use it as a bearer credential.

The word "session" also has the broader meaning of a *logical login session*, even when an application uses self-contained tokens and does not store a separate session record. Thus, **session is not necessarily synonymous with cookie** or a database table on the server. In this lesson, "server-side session" specifically refers to the model where the server stores state.

### 1.2. Token: A Value Serving as Proof for a Security Purpose

A token is a value provided by a client to perform a security operation, commonly used for authentication or authorization. A token's meaning depends on its type and issuer:

| Token/identifier type | What is it used for? | Primary recipient |
| --- | --- | --- |
| **Session ID** | Identifies a session stored on the server | Web server with a session store |
| **Access token** | Grants access to resources/APIs within granted limits | Resource server/API |
| **Refresh token** | Requests a new access token per authorization server policy | Authorization server |
| **ID token (OIDC)** | Conveys user authentication information to an OIDC client | OIDC client |
| **CSRF token** | Binds state-changing requests to a valid session/page to prevent CSRF | Web application |

**A token is not always a JWT.** There are two common forms:

- **Opaque token:** An unpredictable string whose contents the client cannot infer. The server looks it up or uses introspection to determine validity, subject, scopes, and related attributes.
- **JWT (JSON Web Token):** A token with Base64url-represented parts, usually consisting of a header, payload, and signature. With a signed JWT (JWS), a resource server can verify the signature and claims without querying a session store on every request, if the architecture allows. **A signed JWT's payload is not encrypted by default**: anyone holding the token can usually decode and read its claims.

JWT describes a **format**; access token, ID token, and refresh token describe **roles**. An access token can be a JWT or opaque. A JWT can be placed in a cookie or in an HTTP header. One should not assume "using JWT means it is definitely OAuth" or "using JWT means there is no session."

### 1.3. Cookie: A Browser Storage and Transmission Mechanism

A cookie is a name–value pair along with attributes such as host/path scope, expiration, and security flags. Servers typically send cookies via the <code>Set-Cookie</code> header; for matching requests, the browser automatically attaches the <code>Cookie</code> header.

A cookie can hold a session ID, a token, a language preference, or other data. **A cookie by itself does not authenticate a user.** The server must understand the submitted value, verify its validity, and check permissions.

"Session cookie" in browser terminology can also refer to **a cookie without an explicit <code>Expires</code> or <code>Max-Age</code>**, which is normally retained until the browser session ends; browser session-restore features may keep it alive longer than expected. This concept is **different** from a "server-side login session," which has its own expiration policy.

### 1.4. Comparing Layer by Layer

| Aspect | Server-side session | API access token | Cookie |
| --- | --- | --- | --- |
| Nature | Session state and session identifier | Credential carrying bounded access rights | Browser mechanism for storing/sending values |
| Typical client-visible value | Random session ID | Opaque or JWT access token | A name–value pair, potentially holding a session ID/token |
| Location of state/permissions | Primarily in the session store | Either on the server (opaque) or in signed JWT claims | Cookies do not determine permissions |
| How it is included in requests | Usually inside a cookie | Usually via <code>Authorization: Bearer ...</code>; can also be in a cookie | Browser automatically attaches <code>Cookie</code> per policy |
| Verification | Look up session ID, expiration, and permissions | Verify signature/claims or introspection, then check scope/audience | Server validates the received value itself |
| Revocation | Can delete/invalidate session on the server | Depends on token type and revocation mechanism | Deleting the cookie only removes the copy in that browser |
| Primary risks | Session ID theft/fixation, overly long-lived sessions | Token leakage/replay, wrong audience/scope, token surviving logout | CSRF due to automatic cookie sending; weak cookie configuration |

The key takeaway: **a session ID is also a form of token in the sense of a bearer credential**. A useful design distinction is typically "a server-side stateful session" versus "an access token verified by a resource server," rather than two completely disjoint sets of concepts.

## 2. Three Common Workflows

### 2.1. Web Login with Server-Side Session and Cookie

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web server
    participant S as Session store
    B->>W: POST /login (login credentials)
    W->>W: Authenticate and generate new random session ID
    W->>S: Store session ID → user, expiry, status
    W-->>B: Set-Cookie: __Host-session=<sid>; ...
    B->>W: GET /profile + Cookie: __Host-session=<sid>
    W->>S: Look up session and check validity
    S-->>W: userId and status
    W-->>B: Profile or 401
    B->>W: POST /logout (cookie attached automatically)
    W->>S: Invalidate session
    W-->>B: Clear cookie via Set-Cookie
~~~

Example response after login over HTTPS:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Set-Cookie: __Host-session=<session-id-ngau-nhien>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"message":"login successful"}
~~~

Subsequent request:

~~~http
GET /profile HTTP/1.1
Host: app.example.com
Cookie: __Host-session=<session-id-ngau-nhien>
~~~

The server must not rely solely on the cookie's presence. It must look up the session, check expiration/invalidation, and verify permissions on the target resource. Upon successful login or privilege elevation, **generate/rotate the session ID** to mitigate session fixation. On logout, invalidate the session **on the server** and instruct the browser to delete the cookie. Deleting the cookie alone does not block an attacker who still holds a copy of the session ID.

In the example, the <code>__Host-</code> prefix requires the cookie to be set over HTTPS with <code>Secure</code>, have <code>Path=/</code>, and have **no <code>Domain</code>** attribute. <code>HttpOnly</code> prevents JavaScript from reading the cookie through APIs such as <code>document.cookie</code>, while still allowing the browser to automatically send the cookie on matching requests.

### 2.2. Calling an API with an OAuth 2.0 Access Token

An application can obtain an access token from an authorization server via an appropriate flow, such as **Authorization Code + PKCE** for public clients. It sends the token to the **resource server/API**:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization server
    participant R as Resource server/API
    C->>A: Complete appropriate OAuth 2.0 flow
    A-->>C: Access token (and possibly refresh token)
    C->>R: GET /orders + Authorization: Bearer <access-token>
    R->>R: Verify token, audience, scope, and expiration
    R-->>C: 200 data / 401 / 403
    opt Need to renew access token
        C->>A: Send refresh token per policy
        A-->>C: New access token and possibly new refresh token
    end
~~~

~~~http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

Unlike cookies, the browser **does not automatically attach** the <code>Authorization: Bearer</code> header just because the client holds a token. The application or HTTP library explicitly sets this header.

For a **JWT access token**, the API must at a minimum verify the signature using a trusted key and allowed algorithm; check <code>iss</code> (issuer), <code>aud</code> (the exact target API), <code>exp</code>, and other time constraints such as <code>nbf</code> if present; and then check scope/permissions for the operation being called. It must ensure the token is truly an **access token intended for that API**, avoiding mistakenly accepting an ID token or a token from another system. Simply decoding the payload and trusting <code>sub</code> or <code>role</code> is **insufficient**.

Illustrative JWT payload example (**for demonstration only**, not a valid token):

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com",
  "scope": "orders:read",
  "iat": 1795380000,
  "exp": 1795380900
}
~~~

For an **opaque access token**, the resource server usually must look up token metadata or call a secured introspection endpoint to determine whether the token is active, and whether its audience, scope, and expiration are appropriate. Both JWTs and opaque tokens must be protected as secrets if they are bearer tokens.

**Access tokens, refresh tokens, and ID tokens are not interchangeable:**

- **Access token** is presented to the resource server to access APIs; scope only limits granted capabilities, and the API must check permissions on each resource.
- **Refresh token** is used only with the authorization server to request new tokens; do not send refresh tokens to resource APIs. Longer-lived refresh tokens generally require strong protection, rotation, and reuse detection according to client type and policy.
- **OpenID Connect ID token** proves the authentication event to the **OIDC client**, with its own issuer, audience, and OIDC requirements; APIs must not accept an ID token in place of an access token.

When a bearer access token is missing, invalid, or expired, the API typically returns **401 Unauthorized** (optionally with <code>WWW-Authenticate</code>); a valid token lacking sufficient permissions for the resource typically results in **403 Forbidden**.

### 2.3. JWT Inside a Cookie: Still a JWT and Still Has Cookie Characteristics

An application may respond with:

~~~http
Set-Cookie: __Host-auth=<jwt>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Here, **JWT is the token format**, and **cookie is the storage/transport mechanism**. The server must still verify the signature, issuer, audience, expiration, and permissions. If an API accepts a JWT from an automatically sent cookie, it remains vulnerable to **CSRF** like other cookie-based mechanisms; replacing a session ID with a JWT **does not automatically eliminate CSRF**.

Another approach is **Backend for Frontend (BFF)**: the browser holds only a session cookie protected with <code>HttpOnly</code>, while the BFF manages access/refresh tokens on the server and calls APIs on the browser's behalf. This model helps reduce exposing OAuth tokens directly in browser JavaScript, though it still requires protecting the session cookie, CSRF, and XSS.

## 3. "Stateful vs. Stateless" Is a Different Design Axis

Saying "cookies are stateful, JWTs are stateless" is an oversimplification:

| Configuration | What does the client hold? | What must the server do on each request? | Immediate revocation capability |
| --- | --- | --- | --- |
| Session ID in cookie | Opaque identifier | Query session store | Usually easy: invalidate the record |
| Opaque access token in Bearer header | Opaque token | Lookup or introspection (cacheable per policy) | Depends on issuing system and caching |
| JWT access token in Bearer header | Signed JWT | Verify signature, claims, and permission policy | Harder if checking JWT purely offline |
| JWT in cookie | Signed JWT | Verify JWT, optionally add status check | Depends on revocation handling |
| BFF + session cookie | Session ID | Query session; BFF manages API tokens | Can terminate browser session immediately |

**Stateless** here usually refers to the resource server's ability to verify a JWT without looking up each individual token's state on every request. It does not mean the entire system stores no data: the authorization server still manages users, signing keys, refresh tokens, consent, revocation events, or session state.

A major limitation of offline-verified JWTs is that **a stolen token can remain usable until it expires**, unless additional mechanisms such as a denylist, token version, status checks, or very short lifetimes are implemented. Rotating out a signing key can invalidate many tokens simultaneously and requires proper procedures. Conversely, session IDs or opaque tokens with status lookups are often more convenient when immediate revocation is needed, though availability, lookup cost, and caching must be considered.

## 4. Differences That Directly Affect Security

### 4.1. XSS and Credential Readability

If a token is stored in <code>localStorage</code> or storage readable by JavaScript, malicious JavaScript running in the same origin via XSS can steal the token and exfiltrate it. Keeping tokens only in JavaScript memory can reduce persistence, but it does not stop active XSS from accessing or using the token.

Setting <code>HttpOnly</code> on a cookie prevents JavaScript from directly reading the cookie's value; however, **XSS can still issue requests with the cookie automatically attached, read same-origin response data, or perform actions on behalf of the user**. XSS defense still requires context-appropriate output encoding, avoiding injecting untrusted HTML into the DOM, controlling dependencies, and considering CSP.

### 4.2. CSRF and Automatic Cookie Transmission

For requests matching host/path/SameSite rules, the browser automatically includes cookies with the request. A malicious site can attempt to trick the user's browser into making requests to an authenticated application. This creates the risk of **Cross-Site Request Forgery (CSRF)** when the server relies solely on cookies without verifying request intent.

Commonly combined mitigations:

- Use <code>SameSite=Lax</code> or <code>Strict</code> where appropriate; <code>SameSite=None</code> requires <code>Secure</code> in modern browsers and requires additional CSRF controls if cookies are sent cross-site.
- Use a server-verified **CSRF token**, or reliable <code>Origin</code>/<code>Referer</code> header checks per policy, especially on state-changing endpoints.
- Use <code>GET</code> only for safe, non-state-changing operations. Do not assume SameSite or CORS replaces all CSRF controls.

A bearer token that the application **explicitly** places in the <code>Authorization</code> header generally mitigates classic CSRF because cross-site requests do not automatically include that header. However, **XSS, token leakage, and misconfigured CORS** can still introduce other risks. "Cross-origin" and "cross-site" are distinct concepts; CORS governs cross-origin script access to responses and is neither an authentication switch nor a complete CSRF solution.

### 4.3. Token Theft and Replay

Most session IDs and Bearer OAuth access tokens share the property that **"whoever holds it can use it"** while the token remains valid. An attacker can replay the token in new requests unless additional binding exists. To mitigate this:

1. Enforce HTTPS/TLS; never place access tokens/session IDs in URLs or logs, analytics, error messages, or browser history.
2. Generate session IDs and opaque tokens using a cryptographic random source with sufficient entropy; do not rely on sequential IDs or predictable user information.
3. Issue access tokens with **short lifetimes, minimal audience, and minimal scope**. APIs must always verify the proper audience and permissions, even after token authentication succeeds.
4. Protect refresh tokens using environment-appropriate storage, rotation/reuse detection, or client binding per policy; revoke upon detecting abuse.
5. When replay reduction is needed in suitable scenarios, consider sender-constrained tokens such as **DPoP** or **mTLS**; these have their own implementation requirements and do not replace authentication and authorization checks.

### 4.4. Expiration and Logout Differ Across Designs

Consider a scenario where a user clicks logout at 10:00:

- **Server-side session:** the backend invalidates the session in the store, then clears the browser cookie. The old session ID is rejected immediately wherever up-to-date state is checked.
- **Offline-verified JWT access token:** if the JWT is valid until 10:15, deleting the browser's copy **does not automatically invalidate the JWT** at the API. Immediate blocking requires additional revocation/status-checking mechanisms.
- **Refresh token:** the server must revoke or invalidate the grant/refresh token per design. Revoking a refresh token prevents issuing new tokens but does not necessarily invalidate previously issued access tokens immediately.

Cookie expiration, token expiration, and server-side session expiration are **three independent clocks**. They must be designed to work together to avoid situations where the cookie remains while the session is dead, or the cookie is cleared while a stolen access token continues to be accepted.

## 5. Which Model Should You Choose for Each Application?

| Requirement | Reasonable starting point | What needs careful design |
| --- | --- | --- |
| Traditional server-rendered web app | Server-side session + protected cookie | Session store, session fixation, CSRF, timeouts, and logout |
| Single-page app with its own backend in the same system | Consider BFF + session cookie | CSRF, XSS, OAuth tokens managed at the BFF, cookie configuration |
| Mobile/native app calling APIs | OAuth 2.0 Authorization Code + PKCE, Bearer access token | Protecting tokens in OS secret storage, refresh handling, and audience |
| Service-to-service API | Access token issued via client credentials or appropriate workload identity mechanism | Audience, scope, trusted keys, replay, and token lifecycle |
| Multiple APIs requiring local verification | Signed JWT access token with strict validation | Early revocation, key rotation, audience/scope controls |
| System requiring immediate revocation and centralized control | Session/opaque token with state verification | Introspection latency/caching, store availability |

There is no single best choice for all systems. Start from the trust boundary: **who issues the credential, who uses it, what resources it accesses, where it is stored, when it expires, and how it is revoked**. Only then decide between JWT or opaque, cookie or header, and whether a session store is needed.

## 6. Common Misconceptions

| Statement | Assessment and reason |
| --- | --- |
| "Having a cookie means there is a login session." | **False.** A cookie might only store UI preferences; a session may use another mechanism for identification. |
| "A session ID is not a token." | **Inaccurate from a security perspective.** A session ID is an identifier that typically acts as a bearer credential. |
| "JWT is more secure than sessions because it needs no database." | **False.** Self-verifiability does not equal greater security; protection, claims, revocation, and operations must all be evaluated. |
| "Putting a JWT in an HttpOnly cookie makes it immune to CSRF." | **False.** The browser still attaches the cookie automatically; HttpOnly primarily blocks JavaScript from reading the value. |
| "A signed JWT keeps its payload secret." | **False.** Signatures detect tampering and authenticate the signer, not encrypt the data. |
| "Refresh tokens are used like access tokens to call APIs." | **False.** Refresh tokens belong to the token renewal flow with the authorization server. |
| "An API can use an OIDC ID token instead of an access token." | **False in standard designs.** ID tokens have an audience and purpose meant for the OIDC client. |
| "When a user logs out, all issued JWTs expire immediately." | **Not automatically.** Depends on lifetimes and actual revocation mechanisms. |
| "Cookies with Secure and HttpOnly are enough." | **False.** SameSite policy, CSRF, XSS, session lifecycle, and server-side controls are also required. |

## 7. Scenarios to Test Understanding

**Scenario A.** A user logs into a web app and sees `Set-Cookie: __Host-session=abc...`. The next request sends `Cookie: __Host-session=abc...`. The database holds `abc... → user-42`.

**Analysis:** This is a server-side session; the cookie is the transport for the session ID. For secure logout, delete/invalidate the session record and clear the cookie. If only the cookie is deleted, a leaked copy of the ID can still be replayed.

**Scenario B.** A mobile app stores an access token and calls an API with `Authorization: Bearer ...`. The API verifies the JWT signature and rejects requests when `aud` does not match its API.

**Analysis:** This is access-token authorization using a JWT; no cookie is required. Verifying `aud` prevents using tokens issued for another resource; the API must still check scopes and object-specific access permissions.

**Scenario C.** An SPA stores a JWT in `localStorage`. XSS reads the token and sends it to the attacker's server. Will switching to an `HttpOnly` cookie fix all XSS consequences?

**Analysis:** An `HttpOnly` cookie reduces the ability for JavaScript to **directly read and exfiltrate the value**, but XSS can still issue requests on behalf of the user. You still must address XSS sources, CSRF, and token lifecycle.

**Scenario D.** A system replaces the session ID in a cookie with a 60-minute JWT without a denylist. After logout, an attacker still holds a stolen JWT.

**Analysis:** If the API only verifies signature and `exp`, the attacker can reuse the JWT until expiration. Browser-side logout does not mean the token is revoked at the API.

## 8. Checklist When Designing Login and Token Mechanisms

1. **Identify the role:** Is this a session ID, access token, refresh token, or ID token? Who is the issuer and who is the audience?
2. **Identify credential placement:** Cookie sent automatically by the browser, Bearer header set explicitly by the client, or BFF managing tokens?
3. **Identify state storage:** Session store/introspection, offline JWT verification, or a hybrid? What happens if the store/issuer is unavailable?
4. **Verify upon receipt:** Never trust a credential merely because it is present; check signature/status, issuer, audience, timestamps, scope, and resource-level permissions.
5. **Reduce exposure/replay:** HTTPS, unpredictable IDs, proper storage, no token logging, short lifetimes, and least privilege.
6. **Protect the browser:** Appropriate `Secure`, `HttpOnly`, `SameSite` cookies; defend against XSS and CSRF according to the credential channel.
7. **Design expiration and revocation:** Session expiry, cookie expiry, token expiry, rotation, logout, and stolen-token handling must be consistent.
8. **Test failure cases:** Wrong audience, expired token, missing permissions, replay after logout, CSRF, session fixation, session store outage, and refresh token revocation.

**Remember:** Session is about **session/state**, token is about **the credential presented to authenticate or authorize**, and cookie is about **how the browser stores and automatically sends data**. The three concepts intersect in a security architecture; understanding each layer's role is the first step toward designing secure authentication, authorization, and OAuth 2.0/OIDC lifecycles.
