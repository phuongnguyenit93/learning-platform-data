# Combining JWTs with the Backend for Frontend Pattern

## 1. What Problem Does Backend for Frontend Solve?

A web application can call APIs directly from the browser and hold an access token client-side. If the access token is a JWT, code running on the page can read and send it in the `Authorization` header. This works, yet the token becomes present inside the browser environment: XSS vulnerabilities, third-party libraries, or malicious code running in the same origin can attempt to extract and abuse it.

**Backend for Frontend (BFF)** is an architectural pattern that places a dedicated backend between the web frontend and downstream APIs. The BFF acts on behalf of the browser application when communicating with authorization servers and resource servers. In the common model:

- The browser holds only a session cookie with a random value, typically an opaque session ID.
- The BFF stores access tokens, refresh tokens, and session state server-side.
- When the browser calls the BFF, the BFF resolves the session and retrieves the corresponding credentials.
- The BFF calls downstream APIs, sending the access token in the `Authorization` header.
- Resource servers still verify access tokens independently and make access decisions.

Thus, JWTs can continue to be used between the BFF and APIs while the browser never needs to hold raw JWT access tokens directly. **The BFF changes the boundary where tokens are stored and used; it does not change the nature or format of JWTs.**

This article is within the general **Security - JSON Web Token (JWT)** scope, focusing on integrating tokens with BFFs in web applications, independent of any programming language or framework.

## 2. A BFF Is Neither a Token Type Nor an OAuth Protocol

BFF is an **architectural pattern**. It is not:

- A new access token format.
- A variant of JWT.
- An OAuth 2.0 grant type.
- A token encryption mechanism.
- An automatic defense against XSS or CSRF.

A BFF typically operates as a server-side OAuth confidential client. It can use the Authorization Code Flow with PKCE to obtain tokens. Access tokens received by the BFF may be JWTs or opaque tokens depending on the authorization server. Refresh tokens may likewise be opaque or another format per policy; OAuth does not require refresh tokens to be JWTs.

| Component | Role |
| --- | --- |
| Browser / Frontend | Renders UI, sends requests to the BFF using a session cookie |
| BFF | Backend dedicated to the frontend; manages server-side sessions and tokens, orchestrates API calls |
| Authorization Server (AS) | Authenticates/authorizes under OAuth or OIDC, issues access tokens and refresh tokens |
| Resource Server (RS) | API protecting resources, verifies access tokens and checks permissions |
| Session Store | Stores session state and maps sessions to server-side credentials |

## 3. Overall Architecture

### 3.1. Typical Request Flow

```mermaid
flowchart LR
    B["Browser<br/>Cookie: session_id"] -->|"Request with session cookie"| F["BFF"]
    F --> S["Session Store<br/>session → token set"]
    S --> F
    F -->|"Authorization: Bearer access_token"| API["Resource Server / API"]
    API -->|"Verify token + permissions"| D["Resource"]
    D --> API
    API --> F
    F --> B
```

The browser sends the session cookie to the BFF. The BFF looks up the session and retrieves the access token server-side. The BFF calls the API with the access token; the API verifies the token per its supported profile. Responses flow back through the BFF to the browser.

### 3.2. Two Distinct Credential Boundaries

| Connection | Typical Credential | Verifying Party |
| --- | --- | --- |
| Browser → BFF | Cookie containing opaque session ID | BFF / session store |
| BFF → Resource Server | OAuth access token (JWT or opaque) | Resource server |
| BFF → Authorization Server | Authorization code, refresh token, and client authentication per flow | Authorization server |

The session cookie is not an access token. It merely helps the BFF identify the browser's session and look up server-side state. The access token is the actual credential the BFF presents to resource servers.

### 3.3. The BFF Holds Tokens Server-Side

A server-side session record might have a conceptual structure like:

```json
{
  "session_id_hash": "<hash-of-random-session-id>",
  "subject": "account-42",
  "issuer": "https://identity.example.org",
  "access_token_encrypted": "<encrypted-access-token>",
  "refresh_token_encrypted": "<encrypted-refresh-token>",
  "access_token_expires_at": 1893456900,
  "session_created_at": 1893456000,
  "last_activity_at": 1893456600
}
```

This is an illustrative example, not a mandatory schema. Systems may store opaque or JWT access tokens; refresh tokens might not be JWTs. If the session store suffers unauthorized access, plaintext tokens could be misused, so restrict access and protect sensitive data at rest.

## 4. Login Flow: Authorization Code Flow with PKCE

In the BFF model, the browser initiates login, yet the BFF typically exchanges the authorization code for tokens. The BFF is registered as a client fitting the confidential client model; client authentication executes server-side when required by configuration.

### 4.1. Key Steps

1. User visits the app; the BFF finds no valid session.
2. BFF creates a login transaction, generating `state`, `nonce` when using OIDC, and a PKCE verifier/challenge.
3. Browser redirects to the AS/OP authorization endpoint.
4. User authenticates and completes consent if required.
5. AS redirects browser back to the registered callback with authorization code and `state`.
6. BFF verifies `state`, then exchanges the code at the token endpoint using the PKCE verifier and client authentication if required.
7. If using OIDC, BFF verifies the ID token per OIDC Core.
8. BFF saves the token set and user state in the session store.
9. BFF generates a fresh session ID and sends a session cookie to the browser.
10. Browser uses the session cookie to call BFF endpoints.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server / OP
    participant S as Session Store
    U->>B: Open application
    B->>F: GET /login
    F->>F: Generate state, nonce, PKCE verifier/challenge
    F-->>B: Redirect to authorization endpoint
    B->>AS: Authorization request (code, PKCE, state, nonce)
    AS->>U: Authentication / consent
    U->>AS: Complete
    AS-->>B: Redirect callback with code + state
    B->>F: GET /callback?code=...&state=...
    F->>F: Verify state and login transaction
    F->>AS: Token request + code_verifier + client authentication
    AS-->>F: ID token + access token (+ refresh token)
    F->>F: Verify ID token if using OIDC
    F->>S: Store token set and create new session
    S-->>F: Session created
    F-->>B: Set-Cookie: session_id=...
```

The diagram shows a conceptual flow. Exact callback methods, cookies, client authentication, and response modes must match OAuth/OIDC configuration. For cross-site POST response modes, separately assess the `SameSite` attribute on transaction/correlation cookies.

### 4.2. Roles of state, nonce, and PKCE

| Value | Role | Verifying Party |
| --- | --- | --- |
| `state` | Binds authorization response to the initiated login transaction, mitigating CSRF/correlation attacks on redirects | BFF at callback |
| `nonce` | Binds ID token to the OIDC authentication request, mitigating replay/substitution | BFF when verifying ID token |
| PKCE `code_verifier` | Proves the party exchanging the authorization code holds the secret linked to the code challenge | AS at token endpoint |
| Client authentication | Authenticates the BFF as a confidential OAuth client per registered mechanism | AS at token endpoint |

These mechanisms solve different problems and do not replace one another. PKCE does not replace `state` checks, and `state` does not replace ID token verification.

## 5. The BFF Session Cookie

### 5.1. Cookie Holds Only the Session ID

In the BFF pattern, the browser typically receives a cookie holding a random session ID:

```http
Set-Cookie: __Host-bff_session=<random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Attributes serve clear purposes:

| Attribute | Purpose |
| --- | --- |
| `Secure` | Sends cookie only over HTTPS connections |
| `HttpOnly` | Prevents page scripts from reading cookie directly |
| `SameSite=Lax` | Restricts sending cookie in many cross-site contexts; evaluate against real redirect flows |
| `Path=/` | Scopes cookie across all paths on the host |
| `__Host-` prefix | Browser requires `Secure`, `Path=/`, and no `Domain`; locks cookie to the issuing host |

Cookies should be host-only with sufficiently unpredictable random values. Do not stuff access tokens or refresh tokens into session cookies merely to avoid a session store. A cookie carrying a session ID acts as a bearer credential for the BFF session; if stolen, an attacker can impersonate the session until invalidated.

### 5.2. Session ID Is Not a JWT

A session ID is usually an opaque random string carrying no claims. The BFF uses it as a lookup key for session state. There is no need to sign a JWT for the session cookie when the architecture already uses a controlled session store.

Distinguish:

- Cookie: the browser mechanism storing and transporting data.
- Session ID: the session identifier carried inside the cookie.
- Session record: the server-side session state.
- Access token: the credential the BFF uses to call resource servers.

Do not reuse one value for all purposes if doing so widens privilege scope or complicates revocation.

### 5.3. Session Lifecycle

The BFF must:

- Create a fresh session ID after successful login.
- Rotate the session ID after authentication-level changes or sensitive privilege elevation.
- Enforce idle timeouts and absolute timeouts.
- Invalidate the session record on logout or detected compromise.
- Delete the cookie using matching name, path, and attributes when terminating the session.
- Never place session IDs in URLs, logs, or analytics data.

If the session store is shared across multiple BFF instances, all instances must check the same state with consistent synchronization rules. Sticky sessions do not replace proper session lifecycle management.

## 6. BFF Calls APIs Using JWT Access Tokens

Once a session is established, the browser sends requests to the BFF with its session cookie:

```http
GET /bff/orders HTTP/1.1
Host: app.example.org
Cookie: __Host-bff_session=<random-session-id>
```

The BFF looks up the session record, retrieves the access token, and calls the resource server:

```http
GET /v1/orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <jwt-access-token>
```

### 6.1. Resource Servers Must Still Verify JWTs

Having a BFF authenticate a user session is never a reason to skip access token verification at the API. Resource servers must verify per agreed profile and contract:

1. Token matches supported access token type/profile.
2. Issuer is a trusted authorization server.
3. Signature is valid using permitted keys and algorithms.
4. Audience includes the current resource server.
5. Time claims such as `exp` and `nbf` are valid.
6. Scopes/permissions suffice for the operation.
7. Specific resource permissions are satisfied.
8. Sender constraint or revocation status is checked if required by the profile.

When using RFC 9068 JWT access tokens, resource servers must follow the profile, including distinguishing tokens by `typ: at+jwt` and checking mandatory claims.

### 6.2. The BFF Should Not Act as an Arbitrary Authorization Server

The BFF can restrict which endpoints are callable and select APIs matching the session, yet it should not forge or alter claims inside access tokens. Permissions must be granted by the AS and verified by the RS. The BFF may enforce extra UI policies or business checks, while the resource server remains the authority protecting resources.

### 6.3. Scope Down the APIs Exposed by the BFF

The BFF should expose APIs tailored to frontend needs rather than blindly proxying every backend endpoint. A BFF can:

- Aggregate data from multiple resource servers.
- Shape responses into frontend-friendly structures.
- Restrict methods and resources a session may request.
- Enforce rate limiting and input validation.
- Avoid forwarding unnecessary sensitive headers.

Do not forward the browser's session cookie to resource servers unless an explicit API contract requires it. Typically, the BFF sends only the access token and required metadata.

## 7. Where Are Access Tokens and Refresh Tokens Stored?

### 7.1. Server-Side Token Storage

In the BFF pattern, access tokens and refresh tokens reside in a server-side session store or token store. Key principles:

- Store only tokens needed for the session.
- Restrict read permissions on the session/token store per least privilege.
- Encrypt tokens at rest when required by data store or threat model; manage encryption keys separately and securely.
- Never log raw tokens into logs, traces, error reports, or analytics.
- Never return tokens in BFF responses to the browser.
- Delete tokens when sessions end or credentials are revoked per policy.
- Limit retention of records and backups.

Encryption at rest does not protect tokens if an attacker compromises the BFF process or decryption privileges. Protect runtime, secrets, access controls, and communication channels alike.

### 7.2. Keep Tokens Out of Browser Storage

The BFF's goal is minimizing access/refresh token presence in the browser environment. Avoid returning tokens to the frontend or saving them in:

- Local storage.
- Session storage.
- IndexedDB.
- Script-readable cookies.
- URLs or fragments.
- Client-side logs, telemetry, or error tracking.

The session cookie remains a sensitive credential that can be abused if stolen. Yet it is an opaque session handle that can be invalidated centrally, while access/refresh tokens stay protected and managed server-side.

### 7.3. Encryption and Data Separation

If tokens are stored in a data store:

- Store tokens as ciphertext using keys managed outside the data store.
- Separate session-data read privileges from token-decryption privileges where architecture permits.
- Rotate encryption keys and govern backup handling.
- Never reuse the same secret across session IDs, JWT signing, and token-store encryption.
- Restrict data returned on session lookups; never expose token sets to browser-facing endpoints.

## 8. Refresh Token Rotation in the BFF

### 8.1. Why Should the BFF Handle Refreshes?

Access tokens typically have short lifetimes. When an access token expires, the BFF can use the server-side refresh token to obtain a fresh access token. The browser never needs to see the refresh token or execute refreshes directly.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as BFF
    participant S as Session Store
    participant AS as Authorization Server
    participant API as Resource Server
    B->>F: Request + session cookie
    F->>S: Read session and token set
    S-->>F: Access token expired, refresh token valid
    F->>AS: Refresh grant + refresh token
    AS-->>F: New access token + new refresh token (if rotating)
    F->>S: Atomically persist new token set
    F->>API: Request + new access token
    API-->>F: Response
    F-->>B: Business response
```

### 8.2. Updating Token Sets Safely

If the authorization server enforces refresh token rotation, the old refresh token may be invalidated once used. The BFF must:

1. Lock or coordinate refreshes per session/token family so concurrent requests do not reuse the same refresh token.
2. Send the current refresh token to the exact token endpoint.
3. Receive the new access token and new refresh token if issued.
4. Atomically update the token set in the session store.
5. Proceed with requests only after the new token set is persisted.
6. Never reuse the old refresh token after successful rotation.

If multiple concurrent requests detect an expired access token simultaneously, they could all attempt to refresh. That can trigger reuse detection or cause one request to succeed while others fail. The BFF needs a single-flight/locking or equivalent coordination mechanism per session/token family.

If a refresh token is rejected or reuse is detected, the BFF should invalidate the associated session/credentials and prompt re-authentication per policy. Never retry indefinitely with a rejected refresh token.

### 8.3. When No Refresh Token Is Present

Not every token response includes a refresh token. If no refresh token exists or refresh fails, the BFF can:

- Leverage an active OP session through a new authorization flow if policy permits.
- Redirect the user through login/re-authentication.
- Terminate the BFF session if it cannot safely continue.

The BFF must never extend an access token's `exp` or alter claims to make an expired token appear valid.

## 9. CSRF: A Key Risk When a BFF Uses Cookies

### 9.1. Browsers Automatically Send Cookies

When a BFF uses a session cookie, browsers can attach it automatically based on domain/path/`SameSite` and request context. A malicious site may try to induce the user's browser to send requests to the BFF while logged in.

This is why a BFF **does not automatically eliminate CSRF**. Keeping access tokens server-side lowers browser token exposure, yet the session cookie creates a CSRF surface that must be defended.

### 9.2. CSRF Defense Layers

Depending on architecture, the BFF may combine:

- **CSRF tokens:** unpredictable values bound to the session/transaction; require the browser to return them in a custom header or body for BFF validation.
- **SameSite cookies:** use `Lax` or `Strict` where suitable; use `None; Secure` only when cross-site cookies are strictly necessary.
- **Origin validation:** on state-changing requests, check that `Origin` matches the configured frontend origin.
- **Referer validation:** usable as a supplementary signal when appropriate; never rely on it blindly.
- **Custom request headers:** can force cross-origin requests through browser preflight, though server-side checks remain mandatory.
- **HTTP method semantics:** never use `GET`/`HEAD` for state-changing operations.

No single measure fits every app. Define your threat model, how cookies are sent, and which endpoints mutate state.

### 9.3. BFF State, Nonce, and CSRF Tokens Differ

| Mechanism | Protection Scope | When Checked |
| --- | --- | --- |
| OAuth `state` | Binds authorization response to initiated login transaction | OAuth callback |
| OIDC `nonce` | Binds ID token to authentication request | ID token verification |
| BFF CSRF token | Protects browser → BFF requests using session cookies | BFF endpoints with CSRF risk |
| PKCE | Binds authorization code to holder of the verifier | Token endpoint |

Do not reuse one value across all mechanisms or skip one mechanism because another exists.

## 10. CORS and Same-Origin in the BFF Model

An operational advantage of a BFF is serving the frontend and BFF endpoints under the same origin:

```text
https://app.example.org/       -> Frontend
https://app.example.org/bff/*  -> BFF
```

When the browser calls a same-origin BFF, CORS is normally unnecessary on that hop. Because the BFF calls resource servers server-side, browser CORS does not apply to server-to-server calls.

If frontend and BFF sit on different origins, browsers may require CORS:

- Allow the exact frontend origin.
- If using cross-origin cookies with credentials mode `include`, return `Access-Control-Allow-Credentials: true` and a specific `Access-Control-Allow-Origin`; never use a wildcard.
- Permit needed methods and headers, including custom CSRF headers if used.
- Include `Vary: Origin` when responses depend on origin.
- Still validate CSRF tokens and sessions at the BFF.

CORS does not replace CSRF protection. Allowing an origin to read a response does not mean a request is authenticated or authorized to mutate state.

## 11. Logout and Token Revocation

### 11.1. Ending the BFF Session

When a user logs out, the BFF typically must:

1. Identify the current session.
2. Invalidate the session record in the session store.
3. Delete the session cookie using the matching name and cookie scope.
4. Delete or mark the token set unusable.
5. If a refresh token exists and the AS supports revocation, send a revocation request per policy.
6. Coordinate OIDC/OP logout if the app requires terminating the OP session as well.

Example cookie deletion:

```http
Set-Cookie: __Host-bff_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

Deleting the browser cookie without invalidating the server-side session record is insufficient. An attacker retaining a copy of the cookie could keep using it while the session record remains active.

### 11.2. Access JWTs May Remain Valid After Logout

Once the BFF deletes the session, it stops using that token set for new requests. However, an already issued access JWT may remain accepted by resource servers until `exp` if those resource servers check only signatures and claims without checking revocation state.

If early access token revocation is required, the system can employ:

- Short-lived access tokens.
- OAuth token revocation if supported by the AS with a mechanism for RS awareness.
- Introspection or denylists.
- Session/account state checks at the RS.
- Sender-constrained tokens and replay mitigations.

Revoking a refresh token blocks minting new tokens with that credential, yet does not automatically invalidate already-issued access JWTs immediately.

## 12. Securing the BFF and Mitigating XSS Risks

### 12.1. BFF Reduces Token Exposure Without Eliminating XSS

If access and refresh tokens are never returned to the browser, page scripts have a much harder time extracting raw tokens. This is a major BFF advantage. Nevertheless, XSS can still:

- Read data the user is permitted to view.
- Send requests to the BFF using the active session cookie.
- Perform actions on behalf of the user within session privileges.
- Read responses the frontend is permitted to receive.

`HttpOnly` prevents scripts from reading the session cookie directly, yet does not stop malicious scripts from sending same-origin requests because the browser attaches the cookie automatically.

Hence, it remains necessary to:

- Prevent XSS via output encoding, sanitization, and proper content policies.
- Restrict third-party scripts and their access.
- Deploy Content Security Policy (CSP) per threat model.
- Enforce CSRF defenses and authorization at the BFF/API.
- Bound session lifetimes and detect anomalous activity.

### 12.2. The BFF Is a High-Privilege Component

The BFF holds tokens capable of accessing resources on users' behalf. If the BFF is compromised, attackers can access the session store, token sets, and downstream APIs. Therefore:

- Restrict the BFF's network and data permissions.
- Protect client secrets and token-store encryption keys.
- Isolate environments and credentials across applications/tenants.
- Enforce authorization on every BFF endpoint.
- Never build an open proxy for arbitrary browser-supplied URLs.
- Prevent SSRF and restrict server-to-server call destinations.
- Cap request sizes, rates, and processing timeouts.
- Monitor token usage and never log raw tokens.

## 13. Multi-Instance Deployment and Session Store Management

In multi-instance BFF environments, sessions must be accessed consistently:

```mermaid
flowchart TD
    LB["Load Balancer"] --> B1["BFF instance A"]
    LB --> B2["BFF instance B"]
    LB --> B3["BFF instance C"]
    B1 --> S["Shared Session / Token Store"]
    B2 --> S
    B3 --> S
    B1 --> API["Resource APIs"]
    B2 --> API
    B3 --> API
```

Operational requirements:

- Session store availability and proper access controls.
- Every session ID resolves to the exact token set and state.
- Refresh token rotation updates must be atomic or protected by equivalent locking.
- Expired sessions must be purged per policy.
- Backups/replicas must not leak tokens or resurrect revoked credentials.
- When the session store is unavailable, the BFF must fail closed; never bypass session verification or synthesize default sessions.

Sticky sessions may reduce lookups yet do not solve consistency, revocation, and failover. Across multiple instances, a shared store or well-designed distributed session mechanism is typically easier to govern.

## 14. BFF vs. Other Token Storage Models

| Criterion | SPA Holding Tokens in Browser | BFF Holding Tokens Server-Side |
| --- | --- | --- |
| Access/refresh tokens present in browser | Possibly yes | No need to return to browser |
| Credential sent by browser to backend | Usually access token directly to API | Session cookie to BFF |
| API calls | Browser calls resource server | BFF calls resource server |
| XSS risk of stealing access token | Higher if token is readable from browser storage | Lower direct token theft risk; XSS can still act via session |
| CSRF risk | Depends on credential transport; JS-attached bearer headers behave differently from cookies | Requires protection because session cookies auto-send |
| Refresh token management | Browser-side or an intermediary backend | BFF-side |
| Infrastructure | Potentially fewer server components | Requires BFF and session/token store |
| Latency | Browser calls API directly | Adds one hop via BFF |
| UI-specific API control | Split across frontend/API | Can centralize endpoints and responses at BFF |

No single model suits every application. BFF fits well when keeping OAuth tokens server-side with a dedicated frontend backend. SPAs calling APIs directly can fit systems whose threat model, credential storage, and sender-constraint mechanisms have been thoroughly evaluated.

## 15. When Should You Use a BFF?

A BFF is worth considering when:

1. A web application wants to keep access/refresh tokens out of the browser environment.
2. Operating a dedicated backend and secure session store is feasible.
3. The UI needs to aggregate data from multiple APIs or requires frontend-tailored endpoints.
4. Centralizing refresh token management and server-side session policy is desired.
5. Reducing frontend coupling to internal access token structure is desired.
6. The team can handle CSRF, session lifecycle, secret management, and BFF operations.

A BFF may be unnecessary or ill-suited when:

- Clients are native/mobile apps lacking an analogous browser cookie model.
- Traffic is purely service-to-service without interactive browsers/users.
- Operating a BFF or session store with required availability and security is impractical.
- Adding a server hop causes unacceptable latency without commensurate benefit.
- The backend turns into a generic proxy, widening access without control.

Decisions should rest on threat model, UX needs, system topology, operational capability, and client type.

## 16. Common Design Mistakes

1. **Putting the access token into the session cookie:** conflates the session handle with an API credential and can widen exposure when cookies auto-send.
2. **Returning the refresh token to the frontend:** defeats keeping refresh credentials server-side.
3. **Treating cookies as proof of authorization on all APIs:** the BFF must still verify sessions and APIs must still verify access tokens.
4. **Failing to rotate session IDs after login:** introduces session fixation risk.
5. **Using cookies without CSRF protection:** cookies are sent automatically in matching contexts.
6. **Assuming SameSite completely replaces CSRF tokens:** `SameSite` is one defense layer and must be assessed per flow and browser.
7. **Assuming BFF eliminates XSS:** XSS can still call BFF endpoints and read permitted data.
8. **Letting concurrent requests refresh the same token:** triggers race conditions and unintended reuse detection.
9. **Storing plaintext tokens in data stores/logs:** magnifies blast radius if stores or observability systems leak.
10. **Failing to revoke server sessions on logout:** old cookies can remain usable.
11. **Assuming logout invalidates access JWTs instantly:** RSs may accept tokens until `exp` without state checks.
12. **Letting the BFF proxy arbitrary URLs:** can cause SSRF or turn the BFF into an internal pivot.
13. **Skipping JWT verification at the resource server because BFF authenticated:** breaks API trust boundaries.
14. **Sharing one session store or key across all apps:** widens compromise impact across systems.

## 17. Security Checklist for BFF + JWT

### OAuth/OIDC Flows

- [ ] BFF is registered with the right client type and uses Authorization Code Flow.
- [ ] PKCE is used; client authentication executes server-side when required.
- [ ] `state` is verified at the callback.
- [ ] `nonce` is verified when using OIDC.
- [ ] Redirect URIs are registered and matched exactly.
- [ ] ID tokens are verified per OIDC before using claims.

### Sessions and Cookies

- [ ] Browser receives only an opaque session ID; never access/refresh tokens.
- [ ] Cookies have `Secure`, `HttpOnly`, and appropriate `SameSite`.
- [ ] Session IDs have high entropy and rotate after login/privilege elevation.
- [ ] Idle timeouts, absolute timeouts, and server-side logout are implemented.
- [ ] Cookies are cleared with matching name/path/attributes on session termination.
- [ ] Session store is secured and shared consistently across instances.

### Token Store and Refresh

- [ ] Tokens are stored server-side with restricted access and encryption where appropriate.
- [ ] Tokens never appear in logs, URLs, traces, or browser-facing responses.
- [ ] Refresh token rotation is guarded with per-session locking/coordination.
- [ ] New token sets are persisted atomically before further use.
- [ ] Refresh reuse or refresh failure triggers revocation/re-login procedures.
- [ ] Logout triggers refresh token revocation where supported.

### CSRF, XSS, and CORS

- [ ] Cookie-authenticated endpoints enforce appropriate CSRF protection.
- [ ] `Origin` is validated on state-changing requests where applicable.
- [ ] `SameSite` is treated as one defense layer, not the sole defense.
- [ ] XSS mitigations include output encoding, CSP, and third-party script controls.
- [ ] CORS permits only necessary origins; credentialed CORS never uses wildcards.
- [ ] Allowing preflight is never equated with authorizing business access.

### Resource Servers and Operations

- [ ] RS independently verifies access tokens by profile, issuer, audience, signature, and timestamps.
- [ ] RS enforces scopes/permissions and resource access rights.
- [ ] Early access token revocation plan exists if required.
- [ ] BFF calls only permitted destinations with SSRF protections.
- [ ] Rate limiting, input validation, monitoring, and incident response are in place.
- [ ] Signing keys, client secrets, and token-store encryption keys are managed separately.

## 18. Conclusion

A BFF establishes a backend boundary between browsers and APIs. In the standard pattern, the browser holds a cookie containing an opaque session ID; the BFF stores access and refresh tokens server-side; the BFF sends access tokens to resource servers; resource servers still verify tokens and enforce permissions.

This pattern keeps access/refresh tokens out of the browser environment and centralizes refresh token management, yet requires operating a session store, securing the BFF, defending against CSRF, managing session lifecycles, and synchronizing refresh token rotation. `HttpOnly`, `SameSite`, and CORS do not automatically solve all these risks.

**JWTs and BFFs serve two distinct layers:** JWT is the credential format verifiable by resource servers; BFF is the architecture deciding where credentials are held and across which boundaries they travel. Secure designs verify access tokens at resource servers, protect cookies/sessions at the BFF, and enforce revocation mechanisms aligned with business requirements.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization codes, access tokens, and refresh tokens.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes to code verifiers.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security best practices.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, `nonce`, and OIDC verification.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access tokens and refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer access tokens.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session IDs, cookies, and session lifecycles.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF countermeasures.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): XSS mitigation.
