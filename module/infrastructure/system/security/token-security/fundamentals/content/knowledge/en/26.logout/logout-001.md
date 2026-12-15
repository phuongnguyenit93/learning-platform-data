# Local Logout and Authorization Server Logout

A user logs in to the `orders-web` application using OpenID Connect (OIDC), then clicks **Log out**. The application deletes the session cookie and redirects to the login page. However, when clicking **Sign in with organization account** again, the user may be logged in immediately without entering a password. This is not necessarily a bug: **the session at the application has ended, while the Single Sign-On (SSO) session at the OpenID Provider is still active**.

In an OAuth 2.0/OIDC system, "logout" is not a magic command that makes all authentication credentials and every token disappear. You must specify **which entity needs to be terminated**:

- **Local logout:** deletes or invalidates the login session of the application itself (Relying Party – RP), deletes credentials managed by the application, and stops activities using that session.
- **Authorization server/OpenID Provider logout:** requests the identity system to end the user's SSO authentication session according to **OIDC RP-Initiated Logout** or the provider's logout contract.
- **Token/grant revocation:** requests the AS to revoke access/refresh tokens or grants through an appropriate mechanism, such as RFC 7009. This is a separate goal and is **not automatically guaranteed** merely by the two logout types above.

This lesson belongs to the **Logout** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The content connects the trust model and lifecycle of **JWTs, opaque tokens, access tokens, refresh tokens, and ID tokens** in OAuth 2.0/OIDC; points out boundaries around issuer, audience, scope, session, storage, revocation, and the risk of stolen/replayed tokens; and provides Spring Security examples, diagrams, a risk matrix, and test cases.

## 1. The big picture: there is more than one session

A single OIDC login in a web application can create multiple independent states:

| State | Where it is managed | Example | Does it disappear automatically on local logout? |
|---|---|---|---|
| **RP/application session** | `orders-web` application or BFF | Server-side session, `JSESSIONID` cookie | **Yes**, if local logout is implemented properly. |
| **OP/AS SSO session** | OpenID Provider | Login cookie at `id.example.test` | **No**, because the application does not own the OP's cookie. |
| **Access token** | Issued by AS, held by client, accepted by RS | JWT/opaque token for `orders-api` | **Not guaranteed**; still depends on expiry/revocation. |
| **Refresh token** | Grant managed by AS; client stores token copy | Token to exchange for a new access token | **Not guaranteed** if the grant/token has not been revoked. |
| **ID token** | Issued by OP to RP to verify login | JWT `aud=orders-web` | Not a session cookie; deleting the stored copy does not automatically "invalidate" already-issued tokens. |
| **Session of another RP** | Another application, e.g., `reports-web` | Reports' cookie/session | **No**, unless a cross-application logout mechanism exists. |
| **Session on another device** | RP/OP/AS and that device | Mobile app on a phone | **No**, if only logging out the current browser. |

**The question "is the user logged out?" only makes sense when specifying which state was terminated.** For sensitive business operations, you must clearly state whether logout applies to the current session, the entire SSO, all devices, or revoking all grants.

### Practical example

```text
Browser:
    orders-web.example.test
        Cookie: JSESSIONID=RP_SESSION_A

Identity Provider:
    id.example.test
        Cookie: OP_SSO_SESSION_B

Orders Web Backend:
    OAuth authorized client:
        ID token (RP use)
        Access token (aud=orders-api)
        Refresh token (if issued)

Orders API:
    Only accepts access tokens with the right audience/scope
```

Deleting `RP_SESSION_A` does not delete the `OP_SSO_SESSION_B` cookie on the OP's domain. If an unexpired access token was copied by someone else before logout, that token may still be usable until expiry or until rejected by the RS through a revocation mechanism.

## 2. OAuth, OIDC, and roles related to logout

| Role | What it owns/manages |
|---|---|
| **Relying Party (RP)/OIDC client** | User session at the application, OAuth client state, token cache, and local logout logic. |
| **OpenID Provider (OP)** | User's SSO authentication session; ID token; OIDC Logout endpoints if supported. |
| **Authorization Server (AS)** | Grants, access/refresh tokens, token revocation/introspection, and authorization policies. May be the same system as the OP. |
| **Resource Server (RS)** | Validates access token, audience, scope, expiry, tenant, and resource permissions. |
| **Browser/user agent** | Stores cookies per origin, executes redirects and requests according to browser policies. |
| **End user** | Initiates logout and chooses logout scope when provided by the product. |

An OIDC OP is often also an AS, but the responsibilities of **SSO session management** and **tokens/grants management** remain distinct. OAuth 2.0 Core **does not define a global logout endpoint for all clients**.

## 3. Three operations to distinguish: local, OP/AS, and revocation

| Operation | Goal | Example mechanism | What is not guaranteed |
|---|---|---|---|
| **Local logout** | Terminate the session of one RP. | Invalidate server session, clear SecurityContext, expire cookie, clear session-scoped token cache. | OP SSO session, already-issued tokens, and other RP sessions ending automatically. |
| **OP/AS logout** | End the authentication session at the OP according to policy. | OIDC RP-Initiated Logout via `end_session_endpoint`. | Access/refresh tokens and all RP sessions being automatically revoked without secondary mechanisms. |
| **Token revocation** | Revoke tokens/grants at the AS. | RFC 7009 revocation endpoint or AS admin/grant policy. | RP/OP cookies and third-party data being automatically deleted. |
| **Front-/Back-Channel Logout** | Notify other RPs that the OP session has ended. | OIDC Front-Channel / Back-Channel Logout if implemented by all parties. | Every browser/device/session being closed without working correlation and endpoints. |

**"Authorization server logout"** can be used ambiguously. In OIDC, the accurate term is usually **OpenID Provider (OP) logout** for the **authentication/SSO session**. If you want to **revoke tokens or grants at the AS**, a separate revocation mechanism must be applied.

## 4. How does local logout work?

Local logout focuses on the **application currently in use**. For a web application with server-side sessions:

1. The user sends a **valid logout request**, which should use a CSRF-protected POST when authentication relies on browser cookies.
2. The application checks the current session and authorization to handle the request.
3. **Invalidate the server-side session**, clearing the authenticated principal and SecurityContext.
4. Delete or unlink the **OAuth2AuthorizedClient** and session-bound token storage when required by the architecture.
5. Expire the session cookie in the browser with the matching **Domain/Path/Secure/SameSite** attributes.
6. Cancel/stop background tasks belonging to the session if required by policy.
7. Write a logout audit log without exposing raw tokens/cookies.
8. Redirect or display a "Logged out" page without leaking private information.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as Orders Web / BFF
    participant OP as OpenID Provider
    U->>B: Click Log out
    B->>RP: POST /logout + CSRF + RP session cookie
    RP->>RP: Invalidate local session and SecurityContext
    RP->>RP: Clean up session-scoped OAuth authorized-client storage
    RP-->>B: Redirect /logged-out, expire RP cookie
    Note over OP: SSO session at OP may still remain
    B->>RP: GET /login
    RP-->>B: Redirect to OP
    B->>OP: Authentication Request
    OP-->>B: Valid SSO: can log in again without password
```

In this diagram, **there is no logout request to the OP**. Local logout can still be the right choice if the user only wants to exit the current application, especially when using multiple SSO applications.

### Invalidating the server session differs from deleting the cookie

If the application only returns:

```http
Set-Cookie: JSESSIONID=; Max-Age=0; Path=/; Secure; HttpOnly
```

while the **server-side session remains active**, a previously captured copy of the old cookie can continue to be used according to server policy. Therefore, you must **invalidate the session on the server**, not just delete traces on the browser side.

Conversely, if the server session has been invalidated but the cookie has not been cleared, the browser may keep sending a useless cookie; it is not equally dangerous, but it causes a confusing experience and requires cleanup.

## 5. Local logout with stateless JWT without a server-side session

Some applications receive a **Bearer JWT access token** in a header and have no server session. When the user clicks logout, the client can:

- Remove the access token from the application's own memory/storage.
- Remove the local refresh token from secure storage if present.
- Stop background refresh/sync jobs.
- Clear UI authenticated state, caches, and sensitive account-owned data.
- Request the AS to revoke the refresh token/grant if persistent login access must be terminated.

**You cannot "delete an already-issued JWT from everywhere" merely by deleting the local copy.** A JWT access token already copied by an attacker can remain valid if its signature/`iss`/`aud`/`exp` are valid and the RS does not check revocation status.

With an **opaque access token**, the RS can query RFC 7662 introspection; once the AS revokes it successfully and caches are updated, the RS can receive `active=false`. However, **introspection cache** latency still needs to be accounted for.

## 6. What is authorization server/OpenID Provider logout?

**OP logout** is terminating the **authentication session** that the OP holds for the user. An RP application can ask the OP to end the session using **OpenID Connect RP-Initiated Logout 1.0** when supported by the provider.

Key points to remember:

- The RP must identify the exact **OP/issuer** the user logged in with, rather than taking a logout URL from an untrusted request.
- The OP typically publishes **`end_session_endpoint`** in its discovery metadata per its supported profile.
- The RP can send **`id_token_hint`** so the OP can identify the related session/user/client.
- The RP can request a redirect to a registered **`post_logout_redirect_uri`**.
- The RP can send **`state`** to bind the logout response/redirect to the transaction.
- The OP may require **user confirmation**, depending on the trustworthiness of the request, hints, and policy.
- The OP decides which session(s) to end; do not assume logging out of an RP automatically logs out all devices/users.

**OP logout is not the same as RFC 7009 token revocation.** Even when the OP returns a "Logged out" page, the RP still needs a policy for stored tokens/grants.

### When local logout alone suffices

An application used on a corporate workstation sharing SSO across multiple systems. The user wants to close Orders only while continuing to use Reports. Local logout may be appropriate.

### When OP logout is needed

A public kiosk or a request to "Sign out of the organization account in this browser" may require both local logout and OP logout. However, **if the goal is to sign out of all sessions and devices**, RP-Initiated Logout alone is not sufficient: OP session management and a global revocation system according to policy are needed.

## 7. OIDC RP-Initiated Logout: overall flow

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as Orders RP / BFF
    participant OP as OIDC OpenID Provider
    participant RS as Orders API
    U->>B: Click Sign out from app and SSO
    B->>RP: POST /logout + CSRF token
    RP->>RP: Invalidate local session, clear state/token cache
    RP-->>B: Redirect to OP end_session_endpoint with safe hints
    B->>OP: RP-Initiated Logout Request
    OP->>OP: Validate hint/client/redirect, prompt confirmation if needed
    OP->>OP: End OP authentication session
    OP-->>B: Redirect to registered post_logout_redirect_uri
    B->>RP: GET /logged-out?state=...
    RP->>RP: Verify state if used; do not treat redirect as revocation proof
    RP-->>B: Render signed-out page
    Note over RS: Stolen bearer access token may still be valid
```

**Recommended order:** local cleanup should be performed reliably, even if the subsequent OP logout request fails. Do not keep the local session active just because the network to the OP is interrupted, and do not display a status saying "all tokens have been revoked" without actual confirmation/contract.

An application can request refresh token revocation **before or during the logout process**, but must handle races, timeouts, and revocation policies independently of the redirect flow.

## 8. Discovery and `end_session_endpoint`

An OP supporting RP-Initiated Logout may publish metadata:

```json
{
  "issuer": "https://id.example.test",
  "authorization_endpoint": "https://id.example.test/oauth2/authorize",
  "token_endpoint": "https://id.example.test/oauth2/token",
  "jwks_uri": "https://id.example.test/oauth2/jwks",
  "end_session_endpoint": "https://id.example.test/connect/logout"
}
```

This is an example of OIDC discovery metadata, not a real URL.

**Safety rules:**

1. Configure a **trusted issuer** for the client registration.
2. Obtain the endpoint/logout capabilities from the metadata of the **exact issuer** or an evaluated configuration.
3. Use HTTPS and validate certificates/hostnames.
4. Do not read `end_session_endpoint` from a user-supplied `returnUrl`, `iss`, or domain.
5. If the OP does not support RP-Initiated Logout, **do not construct a guessed logout URL**; perform local logout only or use a documented provider-specific flow.
6. When supporting multiple OPs, maintain a mapping **session → client registration → issuer → end-session endpoint**.

**A provider having an `end_session_endpoint` does not automatically guarantee it revokes access tokens.** That capability must be verified separately.

## 9. RP-Initiated Logout parameters

| Parameter | Role | Operational requirement |
|---|---|---|
| **`id_token_hint`** | ID token previously issued by the OP to the RP, helping the OP identify the user/session to log out. | Use an ID token belonging to the **correct OP/client**, protect it from exposure, and do not modify the JWT yourself. |
| **`logout_hint`** | Hint about the end-user session being logged out per OP convention. | Do not treat it as proof the caller is authorized to log out someone else. |
| **`client_id`** | Identifies the RP/client per registration, useful when no ID token hint is present. | Do not accept an arbitrary client ID as a reason to allow an unregistered redirect. |
| **`post_logout_redirect_uri`** | URI to which the OP may redirect the browser after processing logout. | Must be registered/accepted per OP policy; must not be an open redirect. |
| **`state`** | Binds the post-logout response/redirect to the transaction at the RP. | Generate unpredictably, single-use, short TTL; validate upon receiving the callback if used. |

Logical request example (values are placeholders):

```http
GET /connect/logout?id_token_hint=ENCODED_ID_TOKEN_HINT&post_logout_redirect_uri=https%3A%2F%2Fapp.example.test%2Flogged-out&state=RANDOM_LOGOUT_STATE HTTP/1.1
Host: id.example.test
```

**Not all parameters are required in every situation**, and the OP may require user confirmation when there is insufficient trusted information. When `post_logout_redirect_uri` is used, the OP must enforce URI registration/validation requirements according to the specification and policy. **Do not assume a caller is allowed to redirect to any URL just because `client_id` is present.**

### Note on `id_token_hint` in URLs

`id_token_hint` is a **signed ID token**, typically containing authentication information and possibly PII. When passed in a browser URL:

- Send it only to the **OP of the exact issuer**.
- Do not store raw logout URLs in access logs/analytics or customer support tickets.
- Limit Referer leakage, apply an appropriate Referrer-Policy, and use HTTPS.
- If the OP supports another way to send logout requests suitable for the profile, choose according to the contract/library capability.
- Do not treat an ID token as a password or a business API access token, yet still **protect it from exposure**.

**Do not send an access token or refresh token in place of `id_token_hint`.** The OP needs the exact hint type supported by the specification.

## 10. Post-logout redirect does not prove token revocation

A browser returning to:

```http
GET /logged-out?state=LOGOUT_STATE_PLACEHOLDER HTTP/1.1
Host: app.example.test
```

only proves the browser went through the corresponding redirect flow and the callback was handled by the RP according to state. **It is not evidence that**:

- all access tokens have been revoked;
- all refresh token families have been invalidated;
- other RPs have received the logout signal;
- all browser/device sessions have ended;
- data downloaded by a third-party client has been deleted.

The "Signed out of the application" status should be based on **local session invalidation**. The "Signed out of SSO" status can be based on the OP outcome/contract, while still stating the scope clearly. Do not use redirect `state` as an access token, and do not allow the callback to recreate an old session.

## 11. Local logout can trigger auto-login due to a live SSO session

A common scenario:

```text
T0: User logs in to Orders → local session RP-A + OP SSO session S.
T1: User performs local logout → RP-A is invalidated, S remains ACTIVE.
T2: User clicks Login → RP sends OIDC Authentication Request.
T3: OP sees SSO cookie S → does not prompt for password again.
T4: OP issues new code/ID token → RP creates local session RP-B.
```

**This is not local logout being reversed.** RP-A was deleted; RP-B is **a new session** established thanks to OP SSO. If the product requires the user to reauthenticate after local logout, OP logout or appropriate OIDC authentication freshness parameters (such as `prompt=login`, `max_age`/`auth_time`) may be needed on the next login.

**An OIDC nonce does not force the user to re-enter their password.** A nonce only binds the ID token to the authentication transaction; it does not override the OP session policy.

## 12. Logging out of one application does not automatically log out others

Suppose the user is using:

```text
orders-web.example.test → RP session ORD-1
reports-web.example.test → RP session REP-1
id.example.test        → OP session SSO-1
```

If Orders deletes ORD-1:

- Reports can still keep REP-1.
- The OP can still keep SSO-1.
- A user returning to Orders may log in immediately via SSO-1.

If Orders initiates OP logout:

- The OP may end SSO-1.
- Reports **does not necessarily** delete REP-1 unless Reports is notified and executes **OIDC Front-Channel Logout, Back-Channel Logout, or session integration**.
- Reports' access tokens may still remain valid per AS/RS policy.

**Single Logout (SLO)** is a cross-application integration requirement, not an automatic consequence of local logout.

## 13. OIDC Front-Channel Logout differs from RP-Initiated Logout

**RP-Initiated Logout** is about **the RP asking the OP to log out**.

**Front-Channel Logout** is a mechanism where **the OP notifies RPs via the user agent/browser** that the associated OP session has ended.

| Attribute | RP-Initiated Logout | Front-Channel Logout |
|---|---|---|
| Direction | RP → OP, usually via browser. | OP → RP via browser. |
| Purpose | Initiate logout of the OP session. | Request RPs to end the associated local session. |
| Trigger | User logs out in the app or an RP event. | OP logout, session expiry, or OP policy. |
| Browser dependency | Yes, in the redirect flow. | Yes; browser must execute the request/iframe. |
| Drawbacks | OP might not revoke tokens or log out all RPs. | Third-party cookies, iframe restrictions, network/browser behavior. |

Front-channel can use a registered **logout URI** for the RP and session info like `iss`/`sid` when supported. The RP must validate the source and binding per the profile and never treat an arbitrary GET to the logout URI from the Internet as a global admin command.

### Why can front-channel be unreliable?

Modern browsers restrict third-party cookies/iframes. An OP may try to load an RP's logout URI in an iframe, but the RP's session cookie is not sent; the RP cannot find the session to invalidate. **Therefore, never claim that front-channel always logs out all applications.**

If higher-reliability SLO is needed, consider **Back-Channel Logout** when both OP and RP support and operate it properly.

## 14. OIDC Back-Channel Logout: notification from OP to RP

Back-channel allows the OP to **send a Logout Token to the RP over server-to-server HTTP**, without relying on the browser to send RP cookies.

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Browser
    participant OP as OpenID Provider
    participant A as Orders RP
    participant B as Reports RP
    U->>OP: Log out SSO session
    OP->>OP: Identify affected sessions/clients
    OP->>A: POST backchannel_logout_uri + signed logout_token
    OP->>B: POST backchannel_logout_uri + signed logout_token
    A->>A: Validate token + correlate sid/sub + revoke local sessions
    B->>B: Validate token + correlate sid/sub + revoke local sessions
    A-->>OP: HTTP outcome
    B-->>OP: HTTP outcome
```

**A Logout Token is not an access token, refresh token, or regular ID token.** It is an event JWT specifically for **back-channel logout**, with claims/validation defined by OpenID Connect Back-Channel Logout 1.0.

### Components to validate

| Claim/attribute | Purpose |
|---|---|
| `iss` | Trusted OP/issuer emitting the signal. |
| `aud` | Which RP/client receives the Logout Token. |
| `iat`, `jti` | Issuance time and message identifier; supports replay protection. |
| `events` | Must indicate the back-channel logout event per the profile. |
| `sid` and/or `sub` | Identifies the related session/subject so the RP can log out. |
| JWT signature/algorithm | Proves the event came from a trusted OP, not a forged external POST. |

Per the Back-Channel Logout profile, a Logout Token **must not contain `nonce`** because it is not an ID token responding to an Authentication Request. The RS/RP must apply dedicated validation for Logout Tokens rather than reusing a generic OIDC ID token validator.

**If `sid` is present**, the RP should map it to the exact OP session/RP sessions to avoid unintentionally logging out all user sessions. **If keyed by `sub`**, the policy may affect multiple sessions of the same user; requirements must be clearly defined.

### Back-channel limitations

- Requires an endpoint that the OP can reach securely with stable connectivity.
- The RP must verify the Logout Token, prevent replay, and handle idempotency.
- If the RP is temporarily offline, a retry/queue policy and logout message TTL are needed.
- RP sessions may be distributed across multiple nodes, requiring consistent storage/invalidation layers.
- Back-channel local logout **does not by default revoke all already-issued JWT access tokens**; revocation remains a separate concern.

## 15. Session correlation: `sid` differs from `sub`

In OIDC, a user can be logged in from multiple devices and multiple sessions.

| Correlation key | Represents | Risk if misused |
|---|---|---|
| **`sid`** (OP-defined session ID) | An OP session or session context per profile. | Improper mapping → logging out the wrong session or missing a session. |
| **`sub`** | Subject/user at the OP. | Logging out by `sub` can affect **all sessions** of the user unintentionally. |
| **RP session ID** | Local session of the application. | Does not necessarily match OP `sid`. |
| **Client ID + issuer** | Trust domain of the RP/OP. | Using `sub` alone without issuer can confuse users. |

Example:

```text
OP issuer: https://id.example.test
subject: user-123

Device A:
    OP sid = SID-A
    Orders local session = ORD-A

Device B:
    OP sid = SID-B
    Orders local session = ORD-B
```

If the OP sends a Logout Token with `sid=SID-A`, the RP should terminate **ORD-A** based on trusted mapping, not delete ORD-B by default. If the policy truly is "Log out from all devices", an explicitly supported **session-wide/global invalidation** mechanism is required.

**Do not accept `sid` from an unauthenticated HTTP query** and delete a session; only trust session identifiers from verified OP messages.

## 16. RFC 7009 token revocation: a separate operation from logout

When you want to stop a client from exchanging a refresh token for new access tokens, calling the **OAuth 2.0 Token Revocation Endpoint** per RFC 7009 may be required.

Confidential client example:

```http
POST /oauth2/revoke HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTH_PLACEHOLDER

token=REFRESH_TOKEN_PLACEHOLDER&token_type_hint=refresh_token
```

- `token` is the credential to revoke.
- `token_type_hint` is only a **hint** about the token type.
- Client authentication/authorization applies per the AS.
- Do not pass a refresh token in a URL query string.
- Do not use the revoke endpoint as a substitute for OP logout.
- Per RFC 7009, a successful response is typically **HTTP 200** for a processed token, even when the token does not exist; do not use the response to enumerate tokens.
- Policy on additionally revoking related access tokens can vary by AS/grant lifecycle.

**Revoking a refresh token** is often a key step to prevent the client from requesting new access tokens with that refresh token. However, **already-issued access JWTs** can remain valid until `exp` if the RS does not check revocation state/denylist.

### What scope should token revocation cover?

| Business requirement | What to consider |
|---|---|
| Log out of this web session | Local session invalidation and clearing session token cache. |
| Prevent the app from continuing to refresh | Revoke the associated refresh token/grant. |
| Block unexpired access tokens | AS revocation + RS enforcement (opaque introspection, denylist, or policy). |
| Log out of browser SSO | RP-Initiated Logout to the OP. |
| Log out of all RPs | OP Front-/Back-Channel Logout and proper session mapping. |
| Log out of all devices | Session/grant/global revocation per AS/OP policy, not just a local endpoint. |

These are **related but distinct decisions**; the application must inform the user accurately of the scope completed.

## 17. JWTs and opaque tokens after logout: checks at the resource server

### Self-contained JWT

An illustrative access JWT payload:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410600,
  "jti": "TOKEN_REFERENCE_PLACEHOLDER"
}
```

This is only a payload, **not a signed JWT**. If the RS verifies signature, expiry, audience, and scope without checking revocation, a JWT copied before logout **can still be accepted until expiration**.

### Opaque token

The RS can call RFC 7662 introspection:

```json
{
  "active": false
}
```

After the AS revokes the token and the RS no longer holds a stale positive cache entry, the API can reject the token. However, an unexpired `active=true` entry in the **introspection cache** introduces a delay window.

| Property | Self-contained JWT | Opaque + introspection |
|---|---|---|
| Local verification | Signature/claims/JWKS. | Typically uses AS introspection over TLS. |
| Immediate revocation by default | No. | Can be faster, but depends on AS/RS caches. |
| Role of local logout | Does not automatically invalidate old JWTs. | Does not automatically invalidate opaque tokens if unrevoked. |
| Audience/scope | RS must verify. | RS must verify metadata from AS. |
| Token theft/replay | Bearer token can still be used while valid. | Same until rejected/revoked. |

**Do not use logout as an excuse to skip resource authorization.** The RS must still validate issuer, audience, scope, token type, expiry, tenant, and object permissions.

## 18. Refresh token rotation, reuse detection, and logout

A refresh token can allow a client to obtain new access tokens without user interaction. Therefore, if the system uses refresh tokens:

1. **Store securely** by client type (server-side BFF; OS-protected storage on mobile; SPA carries XSS risk).
2. **Use rotation or sender constraints** per OAuth Security BCP for public clients when issued refresh tokens.
3. **Revoke the token or grant** when the user disconnects/logs out per the security profile.
4. **Stop background refresh** and cancel syncs so no refresh request proceeds right after logout.
5. **Handle `invalid_grant`** as a signal that refreshing is no longer possible; do not silently re-log in against user intent.
6. **Reuse detection** when a refresh token family is rotated: upon seeing an old token reused, the AS can revoke the family and require reauthentication.
7. **Evaluate races**: an in-flight refresh request during logout may return a new token, requiring a session generation/revocation guard.

### A common race

```text
T0: Client starts POST /token grant_type=refresh_token.
T1: User clicks Logout.
T2: Client deletes local tokens.
T3: Token endpoint returns new access token + refresh token for T0 request.
T4: Async callback saves new token and flips state back to authenticated.  // WRONG
```

**How to handle:** mark the session/generation as cancelled before clearing the cache; cancel outstanding work if possible; when the response arrives, check that the session is still active before storing tokens. If policy requires, revoke the newly issued token from the race and write a safe audit entry.

## 19. Browser, SPA, BFF, and native mobile: logout boundaries

| Architecture | Local logout | OP/AS logout | Specific risks |
|---|---|---|---|
| **Server-rendered app / BFF** | Invalidate server session, clear cookie and server-side token storage. | Redirect browser to OP logout endpoint if supported. | Cookie/session fixation, CSRF, distributed sessions, server token store. |
| **SPA public client** | Clear credentials/UI state from browser storage; cancel refresh/network requests. | Open OP logout flow per browser/SDK/provider. | XSS, localStorage, multi-tab, silent re-login via OP cookie. |
| **Native mobile** | Delete app session, tokens/keys from Keychain/Keystore per policy. | System browser/ASWebAuthenticationSession or SDK/logout provider, if supported. | App lifecycle, shared browser SSO, device backups, stale callbacks. |
| **CLI/desktop** | Clear credential cache, session config, and memory. | Per flow permitted by OP; may require browser. | Token file permissions, shell history/logs, and long-running jobs. |

### BFF

With a BFF, the browser mainly holds an **HttpOnly Secure session cookie**, while access/refresh tokens stay on the backend. Local logout needs to:

- Invalidate the **server session** and related token entries.
- Clear the cookie with matching domain/path.
- Forbid replay of an old session ID.
- Block in-flight authorized-client updates belonging to a logged-out generation.
- If needed, call token revocation from the backend where credentials reside.
- Send the user to the OP logout endpoint using properly stored issuer/ID token hint info.

**An HttpOnly cookie does not eliminate CSRF.** Logout endpoints and cookie-authenticated actions must be protected according to the threat model.

### SPA

With an SPA, clearing localStorage/sessionStorage/memory does not prove tokens were revoked by the AS. If the app holds a refresh token, it must follow public-client token protection policies. Avoid exposing tokens or `id_token_hint` in logs, analytics, and navigations outside the trusted OP.

### Native mobile

Deleting tokens from the app does not automatically end the SSO session in the **system browser** or log out other apps. An application cannot arbitrarily delete the OP domain's cookies from the system browser. When OP logout is required, use the proper provider/OS-supported flow; otherwise, explain that only **this app's session** was ended.

## 20. Spring Security 6.x: local logout in a web app

With servlet-based Spring Security, the framework's standard logout mechanism can be used.

Spring Boot web app example:

```java
@Configuration
@EnableWebSecurity
public class WebSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/logged-out", "/health").permitAll()
            .anyRequest().authenticated());

        http.oauth2Login(Customizer.withDefaults());

        http.logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("JSESSIONID")
            .logoutSuccessUrl("/logged-out"));

        return http.build();
    }
}
```

When CSRF is enabled in Spring Security, logging out via **POST /logout** with the appropriate CSRF token is the expected behavior for session/cookie authentication. Do not add a custom state-changing `GET /logout` just for convenient link clicking.

Conceptual HTML/Thymeleaf form example:

```html
<form method="post" action="/logout">
  <input type="hidden"
         name="_csrf"
         value="CSRF_TOKEN_FROM_SERVER">
  <button type="submit">Log out</button>
</form>
```

`CSRF_TOKEN_FROM_SERVER` is a placeholder; a real application must render the token from the active CSRF mechanism. In Thymeleaf integrated with Spring Security, the hidden CSRF input may be inserted automatically when using the proper template mechanism; verify the actual HTTP request.

**Note:** `deleteCookies("JSESSIONID")` only works when the cookie domain/path match. Deleting the cookie in the browser **does not replace** invalidating the server session. With a distributed session repository or multiple cookies, check the actual configuration and remove session-scoped credentials/caches.

### Authorized client storage

Spring Security provides `OAuth2AuthorizedClientRepository`/`OAuth2AuthorizedClientService`. If tokens are stored in a database whose **lifecycle is not automatically tied to HttpSession**, merely invalidating the HTTP session may **leave authorized-client records intact**.

Determine which records belong to which user/session, whether they are needed after logout, and how to revoke/clean them up safely. Do not indiscriminately delete OAuth tokens for **all devices** if the user only requested local logout.

## 21. Spring Security: RP-Initiated Logout with the OP

Spring Security provides **`OidcClientInitiatedLogoutSuccessHandler`** for OIDC login and RP-Initiated Logout scenarios when supported by the OP.

Spring Security 6.x pattern:

```java
@Configuration
@EnableWebSecurity
public class OidcWebLogoutConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            ClientRegistrationRepository registrations)
            throws Exception {

        OidcClientInitiatedLogoutSuccessHandler oidcLogout =
            new OidcClientInitiatedLogoutSuccessHandler(registrations);

        oidcLogout.setPostLogoutRedirectUri(
            "{baseUrl}/logged-out");

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/logged-out", "/health").permitAll()
            .anyRequest().authenticated());

        http.oauth2Login(Customizer.withDefaults());

        http.logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .logoutSuccessHandler(oidcLogout));

        return http.build();
    }
}
```

This is an illustrative pattern using **OIDC RP-Initiated Logout**, not a complete production security configuration:

- The OP must support and publish **`end_session_endpoint`** for the issuer.
- **`post_logout_redirect_uri`** must be allowed/registered by the OP per contract.
- The framework can populate `id_token_hint` from the OIDC authentication if available; test the actual logout request.
- CSRF is still required for POST logout in apps using session cookies.
- Local session cleanup and OAuth authorized-client cleanup/revocation must be verified separately.
- This is a flow to **request OP logout**, not a guarantee that access/refresh tokens are revoked.
- Configuring `OidcClientInitiatedLogoutSuccessHandler` does not automatically enable Back-Channel Logout.

If the OP does not support `end_session_endpoint` or the session is not an OIDC login, handler behavior depends on version/library. The application should have a verified **local logout fallback**; do not redirect to a guessed URL.

## 22. Spring Security: separating token revocation from the logout handler

In a BFF system, a service responsible for cleanup can perform **token revocation** separately per RFC 7009.

Pseudocode:

```java
// Pseudocode: the interfaces below are application-defined.
void logoutCurrentSession(VerifiedSession session) {
    sessionRegistry.markLoggingOut(session.id());
    sessionRegistry.invalidate(session.id());

    oauthJobScheduler.cancelForSession(session.id());
    oauthAuthorizedClientStore.removeForSession(session.id());

    try {
        tokenRevocationService.revokeRefreshTokenIfPresent(
            session.issuer(),
            session.clientRegistrationId(),
            session.refreshToken());
    } catch (RevocationUnavailableException ex) {
        // Do not revive session. Per security policy, audit and
        // retry safely or mark revocation pending.
        audit.recordRevocationPending(session.reference());
    }

    redirectToProviderLogoutIfConfigured(session);
}
```

**The classes, methods, and execution order are pseudocode**, not built-in Spring APIs. In real code, you must:

- Avoid accidentally reading the refresh token from the store **after it has already been deleted**; capture it into a secure context before deletion while minimizing its lifetime in memory.
- Bind the revocation request to the exact AS issuer/client authentication.
- Guard idempotency and races with in-flight refreshes.
- Not delay local logout indefinitely due to an AS revoke timeout.
- If enqueuing a retry job, **do not store raw refresh tokens in an unencrypted queue** or logs; use a protected secret handle.
- Do not treat a logout success handler redirect as an indication of successful revocation.

**Revoking one user/session refresh token must not automatically delete tokens of all accounts** if the product only asks to exit the current session.

## 23. Browser cookies, CSRF, and logout safety

Logout is a state-changing action. If an app authenticates using cookies, an attacker may try to **force the browser to send a logout request** without the user intending it (logout CSRF).

### Required controls

- Use **POST** with CSRF protection for the logout endpoint when using cookie authentication.
- Set cookies as **Secure**, **HttpOnly** (for session cookies), and `SameSite` matching the OIDC redirect model.
- Prevent **session fixation** on login and ensure old session IDs are invalidated on logout.
- Use `Cache-Control: no-store` for sensitive private pages/data when appropriate.
- Ensure arbitrary state-changing GET logout actions are not used.
- Do not accept arbitrary `returnUrl` parameters leading to open redirects.
- Prevent cross-origin scripts from reading tokens from logout URLs or responses.
- Verify CORS/cookie/domain properly for the application; CORS **does not replace CSRF protection**.

### OP cookies and RP cookies

Browsers only allow an application to manipulate cookies within its own policy domain/path. An RP **cannot delete the OP's HttpOnly SSO cookie on another domain**. The valid approach is to navigate the user to the OP logout flow or use an SLO mechanism supported by the OP.

### SameSite and OIDC redirects

The OIDC Authorization Code flow uses cross-site redirects, so an overly strict `SameSite` cookie attribute can drop session/state on callback; an overly permissive one increases the CSRF surface. Choose attributes according to the flow (top-level GET, form_post, proxy, browser) and **test in practice**. Setting `SameSite=None` on every cookie is not recommended as a generic "fix for login/logout".

## 24. XSS, token storage, and logout not removing copied credentials

If an attacker can execute malicious JavaScript in an SPA, they can read tokens from storage accessible to scripts. Later, the user logs out and clears localStorage, yet the attacker **already has a copy of the token**.

| Event | What does local logout help with? | What risk remains? |
|---|---|---|
| Delete access token in memory | The client stops using the token. | A previously stolen copy may still work. |
| Delete refresh token in localStorage | Prevents the app itself from continuing to refresh. | An attacker who obtained the token can refresh if unrevoked/not sender-constrained. |
| Invalidate BFF session | Old cookie is rejected by the server. | An access token leaked elsewhere may still be valid. |
| OP SSO logout | Browser no longer has the corresponding SSO session per OP policy. | Already-issued JWT/opaque tokens are not automatically revoked. |
| Grant/refresh family revocation | Reduces ability to mint new tokens. | Already-issued access tokens may remain unexpired or cached before revocation updates. |

**Defense in depth:** prevent XSS, appropriate CSP, BFF when justified, short token TTLs, rotation/sender constraints, revocation/denylist/introspection, and least privilege.

Logout is one component of token lifecycle security, **not a substitute for protecting tokens from the outset**.

## 25. Sender-constrained tokens after logout

Access tokens can be bound to the key holder using:

- **DPoP** (RFC 9449): JWT proof per HTTP request, bound to key thumbprint.
- **mTLS-bound access token** (RFC 8705): token bound to a client certificate.

This reduces the ability of someone who only copied the token string to use it without the matching private key. However:

- If an attacker compromises **the runtime and signing key**, risk remains.
- Local logout can clear key material or key references per policy, but that does not mean the AS has revoked the token.
- The RS must still verify the DPoP proof/mTLS binding on every request.
- If a key is shared across multiple sessions, do not delete it in a way that breaks other legitimate sessions without a policy.
- Sender constraints do not replace issuer, audience, scope, and business authorization.

**Do not treat `cnf` in a JWT/introspection response as sufficient:** if the RS fails to verify the proof, the token can be used like a bearer credential even though it was intended to be sender-constrained.

## 26. Logout with multiple devices and multiple tenants

An account may have:

```text
Desktop browser, tenant A:
    RP session W-A
    OP session S-A
    Refresh family F-A

Mobile app, tenant A:
    App session M-A
    OP browser context S-M
    Refresh family F-M

Desktop browser, tenant B:
    RP session W-B
    OP session S-B (depends on OP)
    Refresh family F-B
```

**Logging out of W-A** must not automatically revoke F-M or log out tenant B if the user only intends to exit the desktop session.

When a feature requires **"Log out of all devices"**, design it explicitly:

1. Verify the actor has authority to request global logout.
2. Identify the set of sessions/grants by **issuer + subject + tenant + client policy**.
3. Revoke or invalidate each appropriate session at the RP/OP.
4. Revoke refresh token families/grants per policy.
5. Send SLO notifications to RPs if supported.
6. Enforce access-token revocation latency and protect sensitive routes.
7. Ensure the operation does not wrongly affect other tenants/users.
8. Audit outcomes, per-system errors, and retry/reconciliation mechanisms.

**Do not use a bare `sub` string to lock all sessions ecosystem-wide**: `sub` only has meaning within its issuer and appropriate context, and can collide across issuers.

## 27. Authorization server logout does not equal OAuth consent revocation

A third party may hold a grant for `orders.read` and a refresh token for background syncing outside the browser session. When the user logs out of OP SSO:

- The user may no longer be authenticated at the OP browser.
- The third-party client may still hold an **ACTIVE consent/grant**, depending on the AS.
- The third party's refresh token may continue working until revoked/expired.
- Data already downloaded by the client remains subject to retention policies.

**If the goal is "Disconnect third-party application"**, you must **revoke the consent/grant or application-specific token**, not just click Logout at the OP. If both SSO logout and app disconnection are needed, the UI must represent two actions or a clear scope choice.

This is also why **consent, authentication, authorization grants, and access-token validity** must be distinguished in every security incident.

## 28. Logout and access-token scope/audience

Suppose a Bearer token before logout has:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410600
}
```

The payload above is illustrative only.

An attacker holding the token might try:

- Calling **Payments API** → must be rejected due to **wrong audience**.
- Calling **Orders approve endpoint** → must be rejected if missing `orders.approve`.
- Calling **Orders read endpoint** → may still succeed if the token is active and object permissions match.

**Audience and scope narrow the blast radius, not prove the caller has an active RP session.** If logout requires the token to stop working immediately, the RS must participate in enforcement via denylist/introspection/grant state.

An API must not accept an ID token with `aud=orders-web` in place of an access token with `aud=orders-api` merely because the ID token was issued to a logged-in user.

## 29. Logout protocols and error codes to distinguish

| Stage | Scenario | Handling |
|---|---|---|
| Local RP logout | Session already expired or already logged out. | Idempotent local cleanup; do not recreate a session. |
| POST /logout | Missing/invalid CSRF with session cookie. | Block request, do not silently execute. |
| RP-Initiated Logout | OP lacks `end_session_endpoint`. | Local logout still completes; do not fabricate an unfounded URL. |
| RP-Initiated Logout | Unregistered `post_logout_redirect_uri`. | OP rejects redirect or handles per profile; no open redirect. |
| RP-Initiated Logout | `id_token_hint` from wrong issuer/client. | OP rejects or requests confirmation per policy, does not trust forged hint. |
| Back-Channel Logout | Logout Token with invalid signature/audience/issuer. | RP rejects, does not invalidate sessions. |
| Back-Channel Logout | `jti` replay. | RP handles idempotently/rejects replay per profile. |
| Token revocation | Client auth fails. | Handle revocation endpoint error, do not claim revoked. |
| Token revocation | Token does not exist. | Per RFC 7009 usually HTTP 200, do not enumerate tokens. |
| Token use at RS | Access token expired/invalid. | Usually `401 invalid_token`. |
| Token use at RS | Valid token lacking scope. | Usually `403 insufficient_scope`. |
| RS introspection | AS outage/timeout. | Do not fail-open; use within-policy cache or deny. |

**Do not collapse all outcomes into "Logout success"**. The system needs separate states: local logout completed, OP request initiated/completed when known, token revocation pending/failed, and SLO notification results.

## 30. Auditing logout without exposing credentials

| Event | Appropriate fields to log |
|---|---|
| `LOCAL_LOGOUT_REQUESTED` | RP session reference, trace ID, timestamp, logout scope. |
| `LOCAL_SESSION_INVALIDATED` | Session ref (hashed/HMACed), user/tenant ref, outcome. |
| `OIDC_RP_LOGOUT_INITIATED` | Trusted issuer, client ID, redirect registration reference. |
| `OIDC_OP_LOGOUT_RETURNED` | State correlation result, do not assert token revocation. |
| `OIDC_BACKCHANNEL_LOGOUT_RECEIVED` | Verified OP issuer, client, sid/sub ref, jti digest, validation outcome. |
| `TOKEN_REVOCATION_REQUESTED` | Grant/token reference, issuer, reason class. |
| `TOKEN_REVOCATION_CONFIRMED` | Response outcome, revocation propagation policy. |
| `TOKEN_REVOCATION_PENDING` | Safe retry handle, no raw token. |
| `GLOBAL_LOGOUT_REQUESTED` | Authorized subject, tenant, scope, step-up result. |
| `RESOURCE_TOKEN_DENIED` | Issuer/audience/policy reason, no raw access token. |

**Do not log** raw session cookies, access tokens, refresh tokens, full ID token hints, client secrets, authorization codes, PKCE verifiers, or private keys. Specifically avoid logging full OP logout URLs containing `id_token_hint`, callback query strings, and HTTP Authorization headers.

Use **opaque session IDs** and salted HMAC references/correlation IDs with proper key management and retention to investigate without storing raw credentials.

## 31. Common implementation mistakes

| Mistake | Impact | Remediation |
|---|---|---|
| Deleting cookie without invalidating server session. | Copied cookie can continue to be used. | Server session invalidation and cookie cleanup. |
| Clearing UI state and assuming access token is revoked. | Exposed bearer token can still work. | Revocation/RS enforcement as required. |
| Local logout claiming "logged out of full SSO". | User can silently log back in. | Reflect logout scope accurately. |
| Calling OP logout and assuming refresh token is revoked. | Offline access may remain active. | Separate RFC 7009/grant policy. |
| Revoking refresh without considering unexpired access JWTs. | API still has a token acceptance window. | TTL/denylist/introspection/revocation budget. |
| Not clearing persistent OAuth authorized-client store. | Backend retains credentials after session logout. | Cleanup by exact session/grant ownership. |
| Removing tokens while late refresh callback writes new tokens. | Login "resurrects". | Generation/cancel guard and race revocation. |
| Logout via GET without CSRF when using session cookies. | Logout CSRF, session disruption. | POST + CSRF protection. |
| RP trying to delete OP domain cookie. | No cross-origin permission; ineffective operation. | Official OP end-session flow. |
| Guessing provider logout endpoint. | Open redirect or wrong OP. | Trusted discovery/registration. |
| Accepting unchecked `post_logout_redirect_uri` from user. | Open redirect/phishing. | URI allowlist/registered exact match. |
| Logging raw `id_token_hint` in redirect URL. | Leaks PII/token and correlation data. | Redaction/Referrer-Policy/HTTPS. |
| Back-channel accepting unverified Logout Token. | Attacker logs out arbitrary sessions. | Signature/iss/aud/events/jti/sid validation. |
| Mapping `sid` of one issuer to another issuer's session. | Cross-issuer session confusion. | Bind issuer + client + sid. |
| Receiving `sub` and logging out all devices outside policy. | Overly broad logout. | Clear session-scoped vs subject-wide policy. |
| Front-channel iframe blocked yet treating SLO as complete. | Other RPs keep sessions. | Track delivery/use Back-Channel when needed. |
| Not handling OP outage. | Local session stays active or UI hangs. | Local-first cleanup, clear status, retry policy. |
| Checking only JWT signature at RS, skipping aud/scope. | Wrong-privilege/audience token gets used. | Full token validation and resource authorization. |
| Opaque introspection cache too long after revoke. | Stale active=true. | Cap TTL, invalidation, revocation budget. |
| Mobile app logout claiming browser SSO cookie is gone. | Automatic re-login, causing confusion. | Use system browser/provider flow; explain limitations. |
| Deleting all tenant tokens when user logs out one tab. | Broad impact and wrong authority. | Bind session/grant/subject precisely. |
| Token revocation request fails yet logged as success. | Attack window persists. | Distinguish pending/failed, audit/reconciliation. |

## 32. Test matrix for local and authorization server logout

Assume `orders-web` is an OIDC RP/BFF of `https://id.example.test`, Orders API is the RS for `aud=orders-api`; local web sessions are server-managed and the OP may support RP-Initiated Logout. The system uses access JWTs or opaque tokens depending on the profile.

| ID | Scenario | Expected result |
|---|---|---|
| L01 | User sends valid POST logout at Orders. | Local session invalidated and auth context cleared. |
| L02 | Browser deletes cookie while server session stays active. | Test catches bug; old cookie cannot be reused after proper logout. |
| L03 | GET /logout in a cookie-based app. | Does not change state without proper CSRF protection. |
| L04 | POST /logout missing CSRF token. | Rejected per CSRF policy. |
| L05 | POST logout called twice. | Idempotent, creates no new session. |
| L06 | `JSESSIONID` cookie has different Domain/Path. | Test ensures proper cookie cleanup and server session still invalidated. |
| L07 | Server uses distributed session store. | Session invalidated across all relevant nodes. |
| L08 | OAuth authorized client token store resides outside HttpSession. | Properly cleans up session-owned record when required by logout policy. |
| L09 | Local logout while OP SSO remains active. | Re-login may skip password; test distinguishes new vs old session. |
| L10 | Local logout without calling OP. | OP session and other RPs must not be assumed logged out. |
| L11 | User selects "Log out of SSO", OP supports end_session_endpoint. | RP redirects browser to OP logout request. |
| L12 | OP does not support end_session_endpoint. | Local logout succeeds; transparent fallback. |
| L13 | Logout URL from user-supplied issuer. | Redirect/token exfiltration blocked. |
| L14 | `id_token_hint` issued by another issuer. | OP/handler does not trust mismatched hint. |
| L15 | Unregistered `post_logout_redirect_uri`. | OP refuses to redirect to arbitrary URI. |
| L16 | Client passes user-supplied returnUrl. | No open redirect. |
| L17 | Logout `state` in return redirect mismatches. | RP does not treat callback as completed transaction. |
| L18 | OP requires confirmation due to missing trusted hint. | UI/flow follows OP policy, does not bypass verification. |
| L19 | OP logout succeeds while Reports app still has a session. | Do not claim SLO without propagation. |
| L20 | Front-channel logout blocked by cookies/iframe. | Test detects other RP still active, no false success. |
| L21 | Back-channel Logout Token with invalid signature. | RP rejects notification. |
| L22 | Back-channel Logout Token with wrong `aud`/issuer. | RP rejects. |
| L23 | Back-channel Logout Token missing valid `events` event. | RP rejects per profile. |
| L24 | Back-channel Logout Token `jti` replay. | Does not invalidate new/other sessions; idempotent handling. |
| L25 | Back-channel Logout Token has `sid=SID-A`. | RP logs out only sessions mapped to SID-A. |
| L26 | Back-channel `sub` used under subject-wide policy. | Affects only sessions matching issuer/client/subject. |
| L27 | Logout request cancelled midway by user. | Local session not revived, clear status. |
| L28 | Token revocation endpoint receives valid refresh token. | AS processes revocation per RFC 7009/policy. |
| L29 | Revoke non-existent token. | Per RFC 7009 success response does not leak token existence. |
| L30 | Revoke client authentication fails. | Do not report revocation succeeded. |
| L31 | Unexpired access JWT after local/OP logout. | Test reflects RS may still accept if unrevoked/not denylisted. |
| L32 | JWT with `jti` in denylist after revoke. | RS rejects per enforcement policy. |
| L33 | Opaque token returns introspection `active=false` after revoke. | RS rejects. |
| L34 | Unexpired opaque `active=true` cache after revoke. | Test measures revocation latency/TTL. |
| L35 | Access token with wrong `aud` after logout. | RS rejects even if unexpired. |
| L36 | Access token missing scope. | RS rejects operation. |
| L37 | ID token used as API access token. | RS rejects. |
| L38 | Refresh token used directly at API. | RS rejects token type. |
| L39 | Refresh request started before logout, returns token after logout. | Callback does not store/revive session. |
| L40 | Refresh token rotation reuse after logout. | AS detects/handles per family policy. |
| L41 | Local logout on device A. | Device B remains active without global policy. |
| L42 | Global logout attempted by unauthorized user. | Rejects over-privileged request. |
| L43 | Global logout for tenant A. | Does not mistakenly delete tenant B sessions. |
| L44 | SPA deletes localStorage token. | Do not claim token was revoked by AS. |
| L45 | BFF invalidates session cookie but misses token DB cleanup. | Test detects residual credential storage. |
| L46 | Mobile logs out of app then uses system browser with OP SSO. | Re-login may be silent; UI/flow reflects this accurately. |
| L47 | OP outage at logout redirect time. | Local logout remains in effect; do not fail open. |
| L48 | AS revocation timeout. | Record pending/failed per policy, do not claim revoked. |
| L49 | Two logout success callbacks arrive concurrently. | Idempotent, no race creating new session. |
| L50 | Old session ID replayed after logout. | Cannot access protected data. |
| L51 | Logout URL containing raw ID token in access log. | Redaction/security test detects issue. |
| L52 | API receives bearer copied by attacker before logout. | Threat test demonstrates residual replay risk until revoke/exp. |
| L53 | Multi-tab: tab 1 logs out, tab 2 calls API with old cookie. | Server rejects old session; UI synchronizes state. |
| L54 | Browser back-button shows old page with sensitive data. | Cache-control/UX policy limits data leakage. |
| L55 | App logs out while service worker/background job keeps refreshing. | Jobs are cancelled or stale responses ignored. |
| L56 | Back-channel network outage, one RP misses message. | Track delivery/retry and do not assert SLO completed. |
| L57 | User chooses to revoke connected third-party app. | AS revokes grant/refresh per policy, not just OP SSO session. |
| L58 | Consent revoked while third party already downloaded data. | Test confirms no promise of automatic data deletion. |
| L59 | Spring security config uses logout success handler without OP logout metadata. | Local logout fallback tested; no arbitrary redirect. |
| L60 | Audit log contains access token, refresh token, or cookies. | Security/redaction test fails. |

### Testing across layers

- **Unit tests:** session generation, cleanup idempotency, token cache ownership, logout state/issuer URI allowlist, race guards.
- **Browser end-to-end:** logout form POST+CSRF, cookie expiry, SameSite, multi-tab, back-button, SSO re-login, and OP redirect.
- **OIDC integration:** discovery `end_session_endpoint`, `id_token_hint`, `post_logout_redirect_uri` allowlist, state binding, OP confirmation.
- **Front-/Back-Channel tests:** delivery, `sid` mapping, JWT signature/issuer/audience/events/jti, replay, and failover.
- **AS revocation tests:** refresh/access revoke, 200 on unknown token, credential auth failure, grant/family propagation.
- **RS tests:** JWT signature/issuer/aud/scope, opaque introspection, denylist, revocation latency, tenant policy.
- **Resilience tests:** OP/AS outage, timeout, distributed sessions, stale callbacks, background jobs, and retries.
- **Operational/security tests:** token storage, cookie flags, log redaction, malicious return URL, logout CSRF, and incident investigation.

**A mock principal or Spring Security Test `jwt()` can verify endpoint authorization, but it does not prove OP SSO has logged out, a back-channel Logout Token was verified, or the AS revoked a refresh token.** To conclude end-to-end behavior, test against real systems or test doubles implementing the exact contract.

## 33. Study scenarios

### A. Logged out, yet clicking login skips the password

User performs local logout from Orders, but the OP still holds the SSO cookie.

**Question:** Did local logout fail?

> Not necessarily. The old RP session was invalidated; OP SSO is still active so it can establish a **new RP session** after an Authorization Code flow. If exiting SSO is required, use RP-Initiated Logout when supported by the OP.

### B. OP logged out, yet token still calls API

RP calls `end_session_endpoint` successfully, but the access JWT has 5 minutes left and the RS only validates signature/`exp`.

**Question:** Is this an OIDC logout bug or a missing token revocation requirement?

> OP logout manages the SSO session; issued access tokens have **their own lifecycle**. If policy requires API tokens to be rejected immediately, revocation/denylist/introspection or an appropriate token policy is needed.

### C. Refresh token still works after logout

Application closes the local session, but a refresh token in the database continues to be used by a background worker.

**Question:** What needs to be done?

> Bind authorized-client storage to the session/grant, stop jobs, handle races, and revoke the refresh token/grant if logout requires cutting off offline access.

### D. Back-channel token from a forged issuer

A POST request to the RP logout callback contains a JWT with the victim's `sid` but an invalid signature.

**Question:** Should the corresponding session be deleted?

> No. The RP must verify the Logout Token per the Back-Channel Logout profile: issuer, audience, signature, events, replay, and session binding. Never use an unverified `sid`.

### E. User wants to log out of Orders only, not Reports

Two RPs share OP SSO. User only clicks "Exit Orders".

**Question:** Should OP end-session always be called to "be safer"?

> Not by default. Doing so can affect Reports' SSO. A product/UX policy must distinguish **application logout** from **account/SSO logout**.

### F. Mobile app deleted tokens, yet browser still has SSO

Mobile app clears tokens from Keychain, then user taps Login again and the system browser uses the existing SSO session.

**Question:** Why?

> App local storage and the OP browser authentication session belong to **different boundaries**. Use the OP's logout flow to end SSO, or accurately communicate that only the app logged out.

### G. A JWT was stolen before logout

Attacker holds bearer access token `aud=orders-api, scope=orders.read`. User performs local logout.

**Question:** Is the attacker locked out immediately?

> Not guaranteed. If the token is unexpired and the RS does not check revocation, the attacker can use the token **within its granted audience/scope**. TTL, revocation, and sender constraints help reduce risk.

### H. User revokes a third-party app, yet data remains

User clicks "Disconnect partner" and the third party still keeps exported files.

**Question:** Does OAuth revoke automatically delete files?

> No. Token/grant revocation prevents future access; it does not automatically erase already-copied data. Separate data retention/deletion processes are required.

### Self-assessment

1. How do a local RP session and an OP SSO session differ?
2. Why does local logout not automatically delete an OP cookie on another domain?
3. Which endpoint/metadata does RP-Initiated Logout use, and for what purpose?
4. What does `id_token_hint` hint at? Can an access token be substituted for it?
5. Why must `post_logout_redirect_uri` be registered/validated?
6. Does logout `state` replace JWT signature/issuer validation?
7. How does Front-Channel Logout differ from Back-Channel Logout in channel and reliability?
8. How must a Logout Token be bound to issuer, client, and session?
9. How does `sid` differ from `sub` when logging out one device versus all devices?
10. How does RFC 7009 token revocation differ from OP logout in scope?
11. Why can a JWT with remaining `exp` still be accepted by an RS after logout?
12. With opaque tokens, how does the introspection cache affect revocation latency?
13. Why does refresh token rotation need a race guard on logout?
14. Why should GET /logout not be implemented instead of POST+CSRF for browser sessions?
15. Does mobile logout automatically clear the OP's SSO browser session?
16. Why do audience and scope still need to be checked by the RS even after logout?
17. Which systems must be tested to assert that global logout is complete?

## 34. Takeaways

- **Local logout ends the session at the RP**: invalidate server session, clear authentication, cookies, and session-scoped credentials/caches per policy.
- **OP/AS SSO logout is a separate operation**, using OIDC RP-Initiated Logout when supported by the OP. An RP **cannot delete another domain's OP cookies itself**.
- **Access/refresh token revocation is a separate mechanism** (e.g., RFC 7009); OP logout does not automatically guarantee all JWT/opaque tokens are invalidated.
- **OIDC RP-Initiated Logout** may use `end_session_endpoint`, `id_token_hint`, `post_logout_redirect_uri`, and `state` per profile/registration.
- **Front-Channel Logout** notifies via the browser, affected by cookie/iframe restrictions; **Back-Channel Logout** sends a Logout Token server-to-server, requiring JWT validation and session correlation.
- **`sid` enables per-session logout; `sub` targets the subject** and may affect multiple sessions; always bind issuer/client/tenant and policy.
- **Local logout does not revoke self-contained JWTs**. For opaque tokens, introspection can detect revocation, though caching still introduces latency.
- **Refresh tokens can sustain offline access**; cleanup/revocation and race protection against in-flight refreshes are required.
- **POST logout + CSRF, cookie/session security, open redirect prevention, and log redaction** are essential defenses for browser apps.
- **SPA/BFF/mobile have different storage and SSO boundaries**; do not promise ecosystem-wide logout when only clearing local state.
- **Audience, scope, token type, and object authorization must always be checked by the RS**; exposed tokens can be replayed within granted permissions until blocked.
- **A "log out all devices/apps" action requires global session and grant revocation design**, per-system outcome tracking, and transparent scope communication.

### Reference standards

- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): RP requesting OP logout, `end_session_endpoint`, `id_token_hint`, and post-logout redirect.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html): OP notifying RPs of logout via user-agent.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): Logout Token, server-to-server notification, `sid`, and JWT validation.
- [OpenID Connect Session Management 1.0](https://openid.net/specs/openid-connect-session-1_0.html): session management between OP and RP via browser.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): Authentication Request, ID token, `nonce`, and ID token validation.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer, metadata, end-session endpoint.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens and protocol limitations.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token status and `active`, revocation visibility.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, AS/RS/client roles, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token replay and `invalid_token`/`insufficient_scope`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): refresh security, token theft, redirect hardening, and sender constraints.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token type, issuer, audience, and scope.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens and replay protection.
- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): HttpSecurity logout, session invalidation, CSRF, and logout handlers.
- [Spring Security — OIDC Logout](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/logout.html): OIDC RP-Initiated Logout and Spring Security integration.
