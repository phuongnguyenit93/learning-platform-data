# How Session Cookies Differ from Access Tokens and ID Tokens

## 1. Objectives and scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, understand authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson explains three frequently confused concepts: **session cookies**, **access tokens**, and **ID tokens**. They may appear together after a single OIDC login, yet they serve different purposes. A cookie is an HTTP storage and transport mechanism; a session cookie typically carries a session identifier so the application recognizes an authenticated session. An access token is a credential for calling APIs. An ID token is an authentication assertion issued by an OpenID Provider to an OIDC client.

The scope covers protocol-level and general security architecture, applicable to web apps with a backend, Backend for Frontend (BFF), SPAs, mobile/native apps, and services. The lesson is not tied to Java, Spring, or any specific framework.

After this lesson, learners can:

- Distinguish cookies, session identifiers, application sessions, access tokens, and ID tokens.
- Describe how an OIDC client creates an application session after verifying an ID token.
- Explain why browsers send cookies automatically and how that creates CSRF risk.
- Choose appropriate cookie attributes and manage the session lifecycle securely.
- Contrast how browsers send cookies with how clients send access tokens in the Authorization header.
- Understand the limitations of HttpOnly, Secure, SameSite, and CORS.
- Design logout, session rotation, timeouts, and token revocation within the proper scope.

## 2. Three concepts, three roles

| Component | Nature | Purpose | Typical consumer |
|---|---|---|---|
| Session cookie | HTTP data stored and automatically sent by the browser per cookie rules | Carries a session identifier or protected session data so the app recognizes the browser session | Web application or BFF |
| Access token | OAuth 2.0 credential, either JWT or opaque | Authorizes access to APIs/resources per audience and granted permissions | Resource server/API |
| ID token | OIDC JWT issued by an OpenID Provider | Confirms authentication result and subject for the OIDC client | OIDC client/Relying Party |

A cookie is not automatically a token. A cookie is an HTTP-layer transport and storage mechanism. A cookie's value can be a random session ID, signed data, or even an access token if a system is designed that way. Regardless of what a cookie holds, the security semantics of a credential are still defined by its protocol and contract.

Similarly, a string that looks like a JWT does not automatically become an access token or an ID token. The recipient must know the expected token type and verify it against the proper profile, issuer, audience, expiration, and intended use.

## 3. Session cookies and session identifiers

### 3.1. What is a cookie?

A cookie is a name/value pair along with attributes sent by a server in an HTTP response via the Set-Cookie header. The browser stores the cookie and automatically sends it back on requests matching the domain, path, scheme, expiration, and SameSite policy.

Example response:

    Set-Cookie: __Host-app_session=RANDOM_OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax

In this example:

- `__Host-app_session` is the cookie name.
- The value is a random session identifier, not an access token or ID token.
- `Path=/` scopes the cookie to the entire path of the host.
- `Secure` instructs the browser to send the cookie only over HTTPS.
- `HttpOnly` prevents JavaScript from reading the cookie directly via the `document.cookie` API.
- `SameSite=Lax` restricts certain cross-site requests from carrying the cookie.

The cookie name and example string are illustrative. Applications must choose attributes suited to their domain, callback response mode, and actual navigation flows.

### 3.2. What is a session identifier?

A session identifier is an unpredictable random value used as a lookup key for a server-side session. It typically does not contain email, user ID, roles, access tokens, or personal information. The server uses the identifier to locate the session record containing the principal, creation timestamp, expiration, authentication status, and necessary session data.

Conceptual model:

    Browser
      Cookie: __Host-app_session = opaque-random-id
                    |
                    | HTTPS request
                    v
    Web application / BFF
      Session store
        opaque-random-id -> {
          principal_id,
          authenticated_at,
          created_at,
          last_activity_at,
          expires_at,
          authentication_context
        }

The cookie carries only a reference key. User permissions are determined from the session record and application policy on the server.

### 3.3. An application session is not the OpenID Provider's session

In OIDC, at least two independent sessions can exist:

- **OP session:** the user's login session at the OpenID Provider, typically maintained by a cookie on the OP's domain.
- **Relying Party (RP) session:** the user's login session at the application using OIDC, typically maintained by a cookie on the application's domain.

When a user logs into the OP, the RP receives an authorization code, exchanges it, and verifies the ID token. The RP then creates its own application session. The OP's cookie is not the RP's cookie, and the RP cannot read the OP's cookie.

A user can log out of the RP application while still keeping a session at the OP. On the next login, the OP may reuse its session and not ask the user for a password again. Conversely, OP logout does not necessarily clear local sessions at every RP unless a linked logout mechanism is in place.

## 4. Access tokens

An access token is a credential issued by an authorization server so a client can access protected resources. The resource server inspects the token against the pre-configured OAuth contract before permitting operations.

Key characteristics:

- Issued per client, grant, scope, resource/audience, and authorization policy.
- Can be a JWT or an opaque string.
- Typically has a shorter lifetime than a refresh token.
- Sent to the target API, typically in the HTTP Authorization header with the Bearer scheme.
- The resource server verifies issuer, audience, expiration, status, and scopes/permissions according to the token profile.

Example request:

    GET /v1/orders
    Authorization: Bearer ACCESS_TOKEN

An access token answers the question: which credential does the client hold to access this API and what permissions were granted? It is not OIDC login proof for a browser session.

Do not send an access token to a different API solely because that API trusts the same issuer. The token's audience must match the receiving resource server. Do not use an access token in place of an ID token to establish a login session when the application requires OIDC authentication.

## 5. ID tokens

An ID token is a JWT issued by an OpenID Provider per OIDC, containing claims about issuer, subject, audience, and authentication time. It is intended for the OIDC client/RP to verify the login result.

Common claims:

| Claim | Meaning |
|---|---|
| iss | Issuer that issued the ID token |
| sub | Subject identifier scoped to the issuer |
| aud | Audience; must include the RP's client_id |
| exp | Token expiration timestamp |
| iat | Token issuance timestamp |
| nonce | Value binding the ID token to the authorization request |
| auth_time | Time the OP most recently authenticated the user, when requested/provided |
| acr / amr | Authentication context or methods, if provided by the OP |

The RP must verify the signature, algorithm, issuer, audience, expiration, and nonce before trusting the ID token. If the request used `max_age`, the RP needs to check `auth_time`. If multiple audiences are present, apply the appropriate `azp` rules.

An ID token answers the question: which subject did the OP authenticate for this client in this OIDC transaction? It is not a credential for calling APIs. Do not send an ID token in the Authorization header to a resource server in place of an access token.

## 6. Flow from OIDC login to session cookie

A web application with a backend typically performs these steps:

1. The user initiates login. The backend generates a per-transaction state, nonce, and PKCE verifier; computes the code challenge using S256.
2. The browser is redirected to the authorization endpoint with `response_type=code`, `scope` including `openid`, `client_id`, `redirect_uri`, `state`, `nonce`, and `code_challenge`.
3. The OpenID Provider authenticates the user and handles consent according to policy.
4. The OP returns the authorization code and state to the application's callback.
5. The backend matches `state` against the pending transaction, checks session/browser binding, and exchanges the code at the token endpoint using the PKCE verifier.
6. The backend verifies the ID token: signature, `iss`, `aud`, `exp`, `iat`, `nonce`, and any additional conditions.
7. The backend resolves the internal principal from the verified issuer + subject.
8. The backend creates a new session identifier, stores the session record, and sends the session cookie via Set-Cookie.
9. The browser sends the session cookie on subsequent requests to the application; the backend queries the session store and enforces authorization policy.
10. When needing to call another API, the backend uses an access token with the matching audience. The RP's session cookie does not replace an access token at the target API.

Diagram:

    Browser             Web app / BFF             OpenID Provider
       |                       |                          |
       |-- Login -------------->|                          |
       |                       |-- authorize request ----->|
       |                       |   state, nonce, PKCE      |
       |<---------------------- redirect ------------------|
       |-- authenticate/consent -------------------------->|
       |<-- callback: code + state ------------------------|
       |                       |                          |
       |                       |-- token request + verifier ->|
       |                       |<-- ID token + access token ---|
       |                       |                          |
       |                       |-- verify ID token        |
       |                       |-- create local session   |
       |<-- Set-Cookie: session ID ------------------------|
       |                       |                          |
       |-- app request + Cookie -------------------------->|
       |<-- application response --------------------------|

The OP session and RP session have separate lifecycles. The RP does not need to store the ID token in a cookie to maintain a session. Typically, the cookie only contains a random session identifier; the backend keeps session information and required tokens in a protected store.

## 7. Why are session cookies different from access tokens?

### 7.1. Different recipients and scopes

A session cookie is normally sent to the application's domain to identify the browser session. An access token is sent to a resource server/API with the matching audience. Both values may represent the same user, but they are not interchangeable.

Example:

- The browser sends the session cookie to `app.example.com` to load the account page.
- The backend uses an access token with audience `orders-api` to call the Orders API.
- The Orders API verifies the access token and the `orders.read` scope.
- The ID token was verified by the RP at the callback to establish the session; it is not forwarded to the Orders API.

### 7.2. Different browser transmission behavior

Browsers automatically attach cookies whenever a request matches cookie rules. Consequently, a malicious website can attempt to trick the browser into sending requests to a logged-in application. This is the foundation of Cross-Site Request Forgery (CSRF) attacks.

Bearer access tokens are usually explicitly attached by the client to the Authorization header. Browsers do not automatically add this header just because they previously received an access token. This delivery mechanism reduces certain automatic-cookie CSRF risks, though it does not protect against XSS or token theft.

If an access token is placed inside a cookie, the browser will automatically send the cookie according to cookie rules. In that case, CSRF must be mitigated just like any other cookie credential. Changing the storage location does not change the nature of an access token.

### 7.3. Different verification logic

| Component | Verifying party | Checks |
|---|---|---|
| Cookie containing session ID | RP/web application | Cookie scope, session ID existence, session non-expiration, status, and principal in session store |
| Access token | Resource server | Signature/introspection, issuer, audience, expiration, scopes, and permissions |
| ID token | OIDC client/RP | Signature, issuer, audience=client_id, expiration, nonce, and relevant OIDC claims |

Do not decode a cookie string and assume it is an access token. Likewise, do not accept a JWT in a cookie as an ID token without performing full OIDC verification.

## 8. Cookie attributes to configure

### 8.1. Secure

`Secure` instructs the browser to send the cookie only over HTTPS connections. Production must use HTTPS across the entire login flow, callback, and application requests. If TLS terminates at a reverse proxy, configure trust boundaries accurately so the application knows the original request was HTTPS.

`Secure` does not encrypt the cookie value server-side and does not protect the cookie if an insecure HTTP endpoint is still misconfigured and served on the same host. Enforce HTTPS by default and configure HSTS appropriately.

### 8.2. HttpOnly

`HttpOnly` prevents page JavaScript from reading the cookie via `document.cookie`. This reduces the risk of malicious scripts directly extracting the session ID via XSS.

`HttpOnly` does not stop the browser from sending the cookie on requests triggered by scripts. If a page has XSS, malicious code can still perform actions under the user's session, read displayed data, and send authenticated requests. Therefore, XSS prevention through output encoding, CSP, dependency control, and minimizing script surface remains essential.

### 8.3. SameSite

`SameSite` controls whether the browser sends cookies in certain cross-site contexts:

| Value | General behavior | Notes |
|---|---|---|
| Strict | Restricts sending cookies in cross-site navigation/requests | Can break certain return flows from an OP or external links |
| Lax | Allows cookies in certain safe top-level navigations, typically GET | Often suitable for OIDC callbacks using query response mode, but must be tested in practice |
| None | Allows sending in cross-site contexts | Requires `Secure`; needs dedicated CSRF defenses |

Do not choose `SameSite` out of habit alone. OIDC callbacks may use `query` response mode or `form_post`; cookie behavior differs. If the callback is a cross-site POST, a `Lax` cookie may not be sent. Design `state` and transaction binding properly, pick the right response mode, and add CSRF defenses.

`SameSite` is an additional defense layer, not a replacement for `state`, CSRF tokens, or Origin/Referer checks where appropriate.

### 8.4. Domain, Path, and the `__Host-` prefix

- Omit the `Domain` attribute to create a host-only cookie if sharing cookies across subdomains is unnecessary.
- Use `Path=/` if the cookie needs to be sent across the entire application.
- Avoid sharing session cookies across subdomains with different trust levels.
- The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain`, helping restrict the cookie to the issuing host in supporting browsers.

Broadly sharing cookies across subdomains increases blast radius if one subdomain is compromised. Only broaden the scope when there is a clear architectural requirement.

### 8.5. Max-Age and Expires

`Max-Age` or `Expires` determines how long the browser retains the cookie. Cookies without an expiration attribute are generally treated as browser session cookies, yet browser close is not a reliable sole session expiration mechanism.

The server must independently enforce idle timeout and absolute timeout in the session record. Deleting a cookie in the browser does not guarantee the server session is invalidated; conversely, once the server session expires, a lingering cookie must not restore the session.

## 9. Application session lifecycle

### 9.1. Creating a session after authentication

Only create an authenticated session after a valid callback and verified ID token. The session identifier must be generated by a CSPRNG, have sufficient entropy, be unpredictable, and contain no personal data.

Do not accept user-chosen session IDs in URLs or forms. Do not use email addresses, timestamps, or incrementing numbers as session IDs.

### 9.2. Session rotation

After successful login, re-authentication, or privilege changes, the application should issue a new session ID and invalidate the old ID. This mitigates session fixation, where an attacker attempts to force a victim to use a session ID already known to the attacker.

Procedure:

1. Verify the login transaction.
2. Generate a new session ID using a CSPRNG.
3. Associate the new session with the principal and authentication context.
4. Invalidate the previous session ID or transfer only necessary data in a controlled manner.
5. Send `Set-Cookie` with the new value and proper security attributes.

Do not retain the pre-login session ID merely to avoid creating a new session.

### 9.3. Idle timeout and absolute timeout

A session needs at least two limits:

- **Idle timeout:** the session expires if there is no valid activity within a given period.
- **Absolute timeout:** the session expires after a maximum total duration since creation or authentication, even if requests continue.

Background activity or automated requests should not necessarily reset the idle timeout. Clearly define what counts as valid interaction. For sensitive operations, require re-authentication or step-up rather than relying solely on a valid session.

### 9.4. Session store

A session store can live in single-instance memory, a database, or a distributed store. In multi-instance systems, ensure all instances share a consistent view of session status and revocation.

A session record should contain at minimum:

| Field | Purpose |
|---|---|
| session_id or hash of session ID | Session lookup |
| principal_id | Verified internal account |
| created_at | Creation timestamp |
| authenticated_at | Authentication timestamp |
| last_activity_at | Most recent accepted activity |
| idle_expires_at | Expiration due to inactivity |
| absolute_expires_at | Maximum session expiration |
| auth_context | Required authentication method/level |
| revoked_at/status | Revocation or invalidation state |

If the session ID has high entropy, storing a hash of the ID in the store can reduce impact if store data is exposed. Either way, protect the store, restrict access, and avoid logging session IDs.

## 10. Session cookies and CSRF

CSRF occurs when a browser holds a valid session and is tricked by another site into sending a request to the application. Because cookies are attached automatically by the browser, the server may mistake a request triggered by an external site for an intentional user action.

Commonly combined defenses:

- Use an appropriate `SameSite` setting, but do not rely on it as the sole layer.
- Use CSRF tokens for state-changing requests.
- Validate `Origin` and/or `Referer` according to endpoint policy.
- Do not perform state changes via GET.
- Verify content type and HTTP method appropriately.
- For APIs using cookies, apply CSRF defenses even when the API enables CORS.

CORS primarily governs whether JavaScript from another origin can read responses; it does not prevent the browser from sending every cross-site request. CORS is not a substitute for CSRF tokens.

In an OIDC callback, `state` binds the response to the initiated transaction. `state` helps defend against login CSRF and callback injection, but does not replace CSRF protection for business operations after the user has logged in.

## 11. Session cookies and XSS

XSS allows unwanted scripts to execute in the application's origin. If a session cookie has `HttpOnly`, scripts cannot directly read the cookie value via `document.cookie`, yet the browser still automatically sends the cookie when the script makes same-origin requests.

Therefore:

- `HttpOnly` reduces the risk of stealing cookies via JavaScript, but does not stop unauthorized actions through the active session.
- `Secure` prevents the cookie from being sent over plain HTTP, but does not prevent XSS over HTTPS.
- `SameSite` mainly reduces certain cross-site requests, and does not block malicious scripts running in the same origin.
- CSP, context-aware output encoding, sanitization, and dependency controls remain essential.
- Do not place tokens or session IDs into the DOM, URLs, logs, or error messages.

If an attacker can execute scripts in the application origin, they can perform many actions as the user. Prevent XSS and scope session privileges according to least privilege.

## 12. Access tokens in web and BFF architectures

### 12.1. Web app with backend/BFF

With a BFF, the browser only needs the application's session cookie. The backend holds access tokens and refresh tokens in protected storage, then uses the access token to call APIs. The browser does not need visibility into API tokens.

Request flow:

    Browser -- Cookie: app_session --> BFF
    BFF -- Authorization: Bearer access_token --> Orders API
    Orders API -- response --> BFF
    BFF -- application response --> Browser

The BFF must protect the cookie with `Secure`, `HttpOnly`, and `SameSite`; enforce CSRF defenses; protect the token store; and verify user authorization before calling downstream APIs. A session cookie does not automatically grant access to every API.

### 12.2. SPA calling APIs directly

An SPA is a public client and cannot hold a client secret. If an SPA calls APIs directly, it can use authorization code with PKCE and send the access token in the `Authorization` header to APIs with the matching audience.

Access tokens in JavaScript face XSS risk. Storing tokens in `localStorage` keeps tokens persistent longer and readable by any same-origin script. Storing tokens in memory shortens persistence across reloads, yet does not stop active XSS from using the token. Consider a BFF if the browser should not hold tokens directly.

If an SPA chooses to place an access token in a cookie, the browser will automatically send the cookie and the system must handle CSRF. Do not assume an access token stored in a cookie shares the same transmission properties as an `Authorization` header.

## 13. Mobile/native and apps not using browser cookies like web apps

Mobile/native apps typically use an external user-agent for OIDC login and authorization code with PKCE. The application's local login session is managed per platform:

- The app can hold tokens in OS-provided secure storage if the architecture requires client-side tokens.
- Do not rely on the system browser's cookies as the native app's session store; the browser's cookie jar and the app's private storage have different boundaries.
- If the app has a backend, it can use server-side sessions and app-specific session credentials.
- Every login or account-linking attempt must have its own `state`, `nonce`, and verifier.
- On logout, clear the local session and handle tokens per policy; do not assume closing the browser means logging out of the OP.

Do not embed a client secret in mobile binaries because users can extract it. A native app is a public client and must use appropriate mechanisms.

## 14. Logout, session invalidation, and token revocation

Logout encompasses multiple scopes:

| Action | Effect |
|---|---|
| Clear cookie in browser | The browser stops sending that cookie in subsequent requests |
| Invalidate RP session | The server rejects the old session ID and deletes/marks the session record |
| OP logout | Terminates or alters the session at the OpenID Provider per OP-supported mechanisms |
| Revoke refresh token | The authorization server invalidates the refresh token per policy |
| Revoke access token | The authorization server/resource server handles access token revocation if supported |
| OIDC logout notification | The OP notifies RPs via configured front-channel/back-channel logout mechanisms |

Clearing a cookie does not mean the server session is invalidated. Invalidating the RP session also does not automatically revoke access tokens or refresh tokens. Issued JWT access tokens may continue to be accepted until expiration if the resource server lacks state checking or a denylist.

A secure web logout workflow typically:

1. Identifies the current session from the cookie.
2. Invalidates the session record server-side.
3. Clears the cookie via `Set-Cookie` with the same name, Domain/Path, and matching attributes.
4. Revokes refresh tokens or related tokens if policy requires.
5. Handles OP logout if the user requested signing out of the provider.
6. Writes an audit event containing no credentials.

If the system supports multiple devices/sessions, provide a way to list and revoke individual sessions or all sessions for the account.

## 15. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating a cookie as an access token | Confuses an application session credential with API access authorization | Separate session ID and access token; APIs validate access tokens |
| Sending an ID token to an API | API receives a client-targeted assertion instead of a resource credential | Use only an access token with the proper audience |
| Storing an ID token in a cookie to maintain a session without explicit design | Increases exposure/replay risk and confuses token purposes | Verify the ID token then create a dedicated RP session |
| Cookie without `Secure` | May be transmitted over plain HTTP | Enforce HTTPS and `Secure` |
| Cookie without `HttpOnly` | Scripts can directly read the session cookie under XSS | Use `HttpOnly` alongside XSS defenses |
| Picking `SameSite` arbitrarily | Breaks OIDC callbacks or login flows; or weakens CSRF defense | Check the response mode and add complementary CSRF defenses |
| Not rotating session ID after login | Increases session fixation risk | Issue a new ID and invalidate the old ID |
| Relying solely on cookie expiry | Server may still accept an old session | Enforce idle/absolute timeouts on the server |
| Only clearing cookies on logout | Server session record or tokens remain valid | Invalidate the server session and manage token lifecycles |
| Using CORS in place of CSRF defense | Browsers can still send cross-site requests | Use CSRF tokens, Origin validation, and SameSite |
| Broadly sharing cookies across subdomains | One compromised subdomain can impact sessions across the domain | Use host-only cookies or `__Host-` prefix where appropriate |
| Putting access tokens in cookies without CSRF protection | Browser automatically attaches the bearer credential to requests | Add CSRF defenses or use Authorization header / BFF design |

## 16. Session cookie and token design checklist

- [ ] Session cookies carry only a random session identifier, without unnecessary sensitive data.
- [ ] Session IDs are generated via CSPRNG, unpredictable, and not chosen by the client.
- [ ] Production cookies have `Secure`, `HttpOnly`, and `SameSite` matching actual flows.
- [ ] `Domain` is omitted unless subdomain sharing is needed; consider `__Host-` prefix and `Path=/`.
- [ ] Cookie expiry and server-side idle/absolute timeouts are configured separately and consistently.
- [ ] Server sessions are created only after ID token verification succeeds.
- [ ] Session IDs are rotated after login, re-authentication, and privilege changes.
- [ ] The session store can invalidate sessions and synchronize state across instances.
- [ ] CSRF defenses include token/origin validation as appropriate; do not rely solely on `SameSite` or CORS.
- [ ] `HttpOnly` is properly understood: blocks JavaScript from reading the cookie, not scripts from making authenticated requests.
- [ ] ID tokens are verified only by the RP; never used in place of access tokens.
- [ ] Access tokens are sent only to resource servers with matching audience.
- [ ] If access tokens are placed in cookies, the system includes corresponding CSRF defenses.
- [ ] A BFF holds tokens server-side if architecture dictates the browser should not hold access/refresh tokens.
- [ ] Logout invalidates the RP session on the server and clears the cookie with matching attributes.
- [ ] Token revocation and OP logout are handled separately per policy.
- [ ] Logs exclude cookies, session IDs, authorization codes, ID tokens, access tokens, and refresh tokens.

## 17. Practice exercises

1. A browser sends an `app_session` cookie to a web application. Explain how the server uses that value to locate the session record and why the cookie does not automatically prove permission to call the Orders API.
2. An API receives an ID token in the `Authorization` header. Identify the mistakes regarding audience and token purpose.
3. A BFF receives a session cookie from the browser and uses an access token to call an API. Sketch the two authentication boundaries and explain which party verifies each credential.
4. A cookie has `HttpOnly`, yet the application has an XSS vulnerability. What can an attacker still do, and what did `HttpOnly` prevent?
5. An OIDC callback uses `form_post`, while the session cookie has `SameSite=Lax`. Analyze the likelihood of the cookie not being sent and propose an appropriate callback/CSRF design.
6. A web app only deletes the cookie on logout. List which server-side states and tokens may still remain valid.
7. An SPA stores an access token in a cookie to call an API. Analyze the differences between automatic cookie transmission and sending an `Authorization` header, then propose CSRF defenses.
8. A native app logs in using the system browser. Explain why the OP's session cookie is not the application's local session.

## 18. Key terminology

| Term | Meaning |
|---|---|
| Cookie | Browser mechanism for storing and sending HTTP data based on domain/path/attributes |
| Session | Login or interaction state maintained by an application |
| Session identifier | Random value used to look up a session record |
| RP session | Client application session using OIDC |
| OP session | Login session at the OpenID Provider |
| Access token | Credential for accessing APIs/resources |
| ID token | JWT confirming authentication results for an OIDC client |
| Secure | Send cookies only over HTTPS |
| HttpOnly | Prevent JavaScript from directly reading cookies |
| SameSite | Control cookie transmission in certain cross-site contexts |
| CSRF | Attack causing a browser to send unwanted requests using automatically attached credentials |
| XSS | Malicious script running within the application's origin |
| Session fixation | Forcing a victim to use a session identifier already known to an attacker |
| Session rotation | Replacing the session identifier after authentication or privilege change events |
| Idle timeout | Expiring a session after a period of inactivity |
| Absolute timeout | Expiring a session after a maximum total duration |
| BFF | Backend for Frontend, holding tokens server-side and providing an application session to the browser |

Session cookies, access tokens, and ID tokens may participate in the same login flow, yet they do not share the same role. The RP verifies the ID token to learn which subject the OP authenticated, establishes its own application session using a session identifier, and uses an access token with the proper audience when calling APIs. Protecting each boundary properly prevents credential confusion, mitigates CSRF, and ensures accurate logout/session lifecycle control.
