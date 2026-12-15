# Session Establishment and Token Issuance

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, a core topic of **Authentication** is distinguishing two actions often lumped together as "login": **session establishment** and **token issuance**. A system can authenticate a user successfully without yet granting API access; conversely, a service can obtain an access token via `client_credentials` without any human login session at all.

This lesson explains **who authenticates, where sessions are created, what conditions an Authorization Server evaluates to issue tokens, and what clients/APIs must trust**. The primary examples use OAuth 2.0 Authorization Code with PKCE and OpenID Connect (OIDC), while contrasting them with non-user flows.

## 1. Separating Three Concepts: Authentication, Session, and Token

- **Authentication:** proving or verifying an identity per policy, such as verifying a password combined with MFA, a passkey, or client key/certificate authentication.
- **Session establishment:** after authentication and policy evaluation, the server creates session state to recognize subsequent requests without forcing the entire authentication procedure on every access.
- **Token issuance:** the Authorization Server (AS) evaluates a valid request and creates a token with a specific purpose, recipient, permissions, and validity window. Having a session does not automatically authorize issuing every token a client asks for.

In the OAuth 2.0/OIDC model, distinguish **three trust scopes**:

| Scope | Primary managing party | Illustration | Purpose |
|---|---|---|---|
| **Session at Authorization Server / OpenID Provider** | AS, e.g., `auth.example.test` | AS login cookie referencing a server-side session | Recognizes that the user has authenticated with the AS and supports SSO per policy |
| **Application session (Relying Party/Client)** | Application, e.g., `app.example.test` | Application session cookie referencing login details and backend tokens | Maintains the application's login experience; session rules may differ from the AS |
| **API access** | Resource Server validating access tokens issued by the AS | `Authorization: Bearer <access_token>` | Permits specific operations per scope/audience and data policy |

For example, a user already has a valid login cookie at the AS. When opening a new application, the AS **may** use that session to authenticate the user without asking for the password again; however, the AS must still check the client, redirect URI, requested permissions, consent, or re-authentication requirements before issuing a code/token. Once the application holds an access token, the API must still validate the token and resource authorization on every request.

**Important note:** session cookies, authorization codes, access tokens, refresh tokens, and ID tokens are distinct artifacts. Do not swap their purposes simply because they were produced during the same login event.

## 2. Artifacts Produced During Login

| Artifact | Created by | Where used | Can it be used directly to call an API? |
|---|---|---|---|
| **Authentication transaction / temporary login state** | Client and/or AS | Links request with callback; holds `state`, PKCE verifier, and optionally `nonce` | No |
| **AS session cookie** | AS after authentication and session establishment | Browser sends to AS domain per cookie attributes | No; an AS cookie is not an API token |
| **Authorization code** | AS after accepting the authorization request | Client exchanges the code at the token endpoint | No; short-lived, single-use code |
| **Application session cookie/ID** | Application after processing callback successfully | Browser and application backend | Not directly; the backend may use server-held tokens to call APIs |
| **Access token** | AS | Client presents to Resource Server | Yes, if accepted by the API and sufficient permissions exist |
| **ID token** | OpenID Provider in OIDC | Client validates user authentication details | No; `aud` is typically the client ID |
| **Refresh token** | AS if client is eligible | Client sends to token endpoint to obtain new access tokens | No; not used at business APIs |

A **Session ID** is typically an unpredictable random value used to look up authentication state on the server. In stateless or hybrid systems, a cookie may carry session data protected by appropriate encryption/signing; either way, the server still needs expiration, hijacking defense, and session termination policies.

## 3. Verifying Identity Before Establishing a Session

Session establishment is only trustworthy when the authentication event is properly controlled. A typical workflow at the AS includes:

1. **Receiving the authentication request:** the AS knows which authorization transaction the request belongs to, which permissions were requested, which client is asking, and whether user interaction is required.
2. **Selecting authentication methods:** password, passkey/WebAuthn, MFA, device, or federated IdP depending on policy and risk level.
3. **Verifying evidence:** checking credentials/MFA via a trusted component; applying rate limiting, brute-force defenses, anomaly tracking, and appropriate lockout or backoff policies.
4. **Evaluating additional conditions:** account status, mandatory MFA, required authentication level, `max_age`, `prompt=login`, or step-up rules for sensitive actions.
5. **Establishing the AS session:** generating/rotating the session identifier, recording the authenticated subject, authentication timestamp, assurance level, and expiration; sending the session cookie over HTTPS if cookies are used.
6. **Continuing the authorization transaction:** a successful session is only one **input**; the AS proceeds to check client, redirect URI, PKCE, permissions, and consent before issuing an authorization code/token if valid.

If authentication fails, **do not create an authenticated logged-in session** and do not issue an authorization code based on an unproven identity. A pre-login session or transaction may still exist for CAPTCHA, rate limiting, and CSRF, but must not be treated as an authenticated session.

### Generating and protecting session identifiers

A good session identifier must be generated with a cryptographic random number generator, have sufficient entropy, not directly embed emails/passwords or guessable data, never leak via URLs, and never be arbitrarily reused. When transitioning from unauthenticated to authenticated state, the server should **rotate the session ID** to prevent session fixation.

Example AS cookie if the session uses cookies:

~~~http
HTTP/1.1 302 Found
Set-Cookie: __Host-as_session=<RANDOM_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
Location: https://app.example.test/callback?code=<AUTHORIZATION_CODE>&state=<STATE>
~~~

This is an illustrative message, not guidance to embed real tokens in documentation. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute. `HttpOnly` prevents JavaScript from reading the cookie; `Secure` restricts transmission to HTTPS; `SameSite` mitigates certain cross-site risks. The actual `SameSite` value must be compatible with redirect flows and the application's CSRF policy. These controls must be paired with XSS, CSRF, and session fixation defenses.

> The AS should manage **idle timeout** (inactivity period), **absolute lifetime** (maximum lifespan), context-appropriate session ID renewal/rotation, logout, and session invalidation when hijacking is detected. Having a cookie in the browser does not guarantee the server session is still valid.

## 4. Authorization Code + PKCE: From Login Intent to Code Issuance

In web/mobile applications with human users, the common option is **Authorization Code flow with PKCE**. OIDC adds the `openid` scope so the client receives an **ID token** upon completing the flow.

Diagram depicting both the AS session and the application session:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant C as Client / App Backend
    participant AS as Authorization Server
    participant API as Resource Server

    U->>B: Open application
    B->>C: GET /orders
    C-->>B: Redirect to login; generate state and PKCE
    B->>AS: Authorization request + state + code_challenge + nonce
    AS->>AS: Validate client, redirect URI, and request
    AS->>U: Authenticate / MFA as required
    AS->>AS: Establish or check AS session
    AS->>AS: Validate scope, audience, and consent/policy
    AS-->>B: Redirect containing authorization code + state
    B->>C: GET /callback?code=...&state=...
    C->>C: Verify state and original transaction
    C->>AS: Exchange code + code_verifier (+ client auth if required)
    AS->>AS: Verify code, PKCE, client, redirect URI; issue tokens
    AS-->>C: Access token + ID token (+ refresh token if eligible)
    C->>C: Validate ID token, create/rotate application session
    C-->>B: Set-Cookie application session
    B->>C: Request with session cookie
    C->>API: Authorization: Bearer access_token
    API->>API: Validate issuer, audience, expiry, scope, data permissions
    API-->>C: Permitted data
    C-->>B: Result for user
~~~

In this diagram, **the client backend holds the tokens and the browser holds an application session cookie** following the Backend-for-Frontend (BFF) pattern. For SPAs or native apps, token storage and transmission differ, but the validation rules for `state`, PKCE, issuer/audience, and token purpose remain unchanged.

### What is inside an authorization request?

Readable example with some values abbreviated for presentation:

~~~http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=openid%20profile%20orders%3Aread&state=<RANDOM_STATE>&nonce=<RANDOM_NONCE>&code_challenge=<BASE64URL_SHA256_VERIFIER>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

| Parameter | Who creates/verifies it? | Why is it needed? |
|---|---|---|
| `response_type=code` | Client requests; AS checks | Requests only an authorization code in the redirect step |
| `client_id` | AS registered client | Identifies the client receiving codes/tokens and its policy configuration |
| `redirect_uri` | Client sends; AS matches against registration | Prevents sending codes to unauthorized callbacks; uses exact matching per standard and client type |
| `scope` | Client requests; AS decides granted scope | E.g., `openid` enables OIDC, `orders:read` requests reading orders |
| `state` | Client generates randomly, stores with transaction; verifies on callback | Binds the response to the initial request; protects against CSRF and flow mix-ups |
| `nonce` | Client generates, then checks inside ID token when used | Binds the ID token to the OIDC request and reduces replay risk |
| `code_challenge` / `code_challenge_method=S256` | Client derives challenge from secret `code_verifier`; AS stores and checks | Prevents an attacker who only steals the code from exchanging it for tokens without the verifier |

**PKCE is not MFA** and `state` is not an access token. PKCE protects the **authorization code** exchange path, whereas `state` binds the callback to the transaction session. The client must keep `code_verifier` secret inside the corresponding transaction and never put the verifier in the authorization request URL.

The AS must reject unauthorized clients, invalid redirect URIs, malformed parameters, or requests violating policy; never send codes to arbitrary addresses or allow open redirects. When multiple AS instances exist, clients must also defend against **authorization server mix-up**: never exchange a code from issuer A at issuer B's token endpoint; check the `iss` parameter in the authorization response if supported alongside per-transaction issuer binding.

## 5. Authorization Code Issuance and Exchange for Tokens

After user authentication, the AS checks the authorization request and issues an **authorization code**. The code is a temporary, typically short-lived value, **single-use**, and bound to the client, redirect URI, PKCE challenge, and authorization grant details.

Example callback:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=<AUTHORIZATION_CODE>&state=<ORIGINAL_STATE>
~~~

At the callback, the client compares `state` against the previously stored value. If it mismatches, the transaction is missing, or the callback was already processed, the client must reject it and not exchange the code.

Next, the client backend calls the token endpoint over a secure connection:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <ENCODED_CONFIDENTIAL_CLIENT_CREDENTIALS>

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<ORIGINAL_CODE_VERIFIER>
~~~

The example above is a **confidential client** such as a web backend, illustrating HTTP Basic client authentication; the actual value is a server-side secret. The AS may configure another method such as private-key JWT or mTLS. For **public clients** like SPAs/native apps, token requests typically send `client_id` and the PKCE verifier without a trusted client secret. Never embed a client secret in browser JavaScript or mobile apps distributed to users.

The AS checks all conditions before issuing tokens:

1. The code exists, has not been used, has not expired, and was issued by this AS for the right client.
2. `redirect_uri` in the code exchange request matches the URI bound when the code was issued.
3. The AS identifies the exact client issued the code; confidential clients must authenticate per their registered method, while public clients are identified via `client_id` and grant/PKCE bindings.
4. `code_verifier` matches the stored PKCE challenge; with S256, the challenge is Base64url(SHA-256(verifier)) per PKCE rules.
5. The authorization grant remains valid, and the user/consent/scope/resource are not blocked by policy.
6. Once all checks succeed, the AS **marks the code as used in a race-safe manner** and issues tokens permitted by the grant.

If a code has already been exchanged once, the AS must not issue tokens a second time for the same code, even if the client resends the right verifier. Single-use codes and PKCE limit certain interception/replay attacks during redirects.

### Token endpoint response

Hypothetical example where the AS decides to issue an access token, ID token, and refresh token:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "openid profile orders:read",
  "id_token": "<SIGNED_ID_TOKEN>",
  "refresh_token": "<REFRESH_TOKEN>"
}
~~~

`expires_in: 600` means the access token has a stated lifetime of **600 seconds**, purely as an example. Not every client receives a refresh token. `id_token` is returned when OIDC applies per the corresponding flow; pure OAuth 2.0 does not issue ID tokens by default.

The token endpoint must not allow public caches to store responses containing tokens. Clients should also avoid logging response bodies, codes, or credentials.

## 6. How Does the Authorization Server Decide Token Issuance?

**Successful login** is a necessary condition in many user-facing grants, but is not sufficient for the AS to issue any requested permission. Issuance decisions must evaluate **client + subject/grant + resource/audience + scope + policy + time**.

| Input | What the AS must evaluate | Risk if omitted |
|---|---|---|
| **Client** | Registered, allowed grant type, redirect URI, PKCE, and client authentication method | Codes/tokens issued to fake apps or wrong callbacks |
| **Identity / subject** | Authenticated user, active account, strength/fulfillment of `max_age` or step-up | Token represents an insufficiently authenticated subject |
| **User authorization / consent** | Have the user, administrator, or policy approved the requested permissions? | Client obtains permissions the user never authorized |
| **Scope** | Intersection of client-requested scopes, AS policy, and what is permitted | Over-privileged access beyond need or actual authorization |
| **Resource / audience** | Which API is the token for; what claims does the profile require? | Token meant for API A misused at API B |
| **Lifetime and session policy** | Access token TTL, refresh token, session limits, token binding, re-auth requirements | Token persists too long or exceeds policy limits |
| **Current risk** | Device, login anomalies, MFA requirements, revoked session | Issuing tokens when risk is unacceptable |

**Scope** expresses permissions under an API contract; **role** or **permission** is system-level authorization data. An AS may encode some of this data in the token, yet the Resource Server must still check endpoint- and resource-level authorization. `orders:read` does not by itself grant access to view another user's orders.

**Audience** constrains the access token to its intended recipient. An access token with `aud: https://orders-api.example.test` is not automatically valid for `https://payments-api.example.test`, even with the same issuer and signature.

Regarding **consent**, not every authorization transaction shows a consent screen. The AS may rely on previously granted permissions, enterprise policy, or transactions requiring fresh confirmation. The absence of a consent screen does not mean the AS skips permission checks.

### Illustrative access token claims

For a signed JWT access token, the AS may issue a payload such as:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "client_id": "orders-web",
  "scope": "orders:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000600,
  "jti": "at-2026-001"
}
~~~

This is only an **illustrative payload**, not a signed access token. Timestamps are Unix seconds, and values do not represent a real system.

- `iss`: trusted issuer that the API must match exactly.
- `aud`: resource/API permitted to accept the token.
- `sub`: subject identifier per issuer; do not assume it is always an email.
- `scope`: granted permission set; claim name may vary by AS/profile.
- `iat`, `nbf`, `exp`: issued-at, not-before, and expiration timestamps.
- `jti`: token identifier if provided by profile, useful for tracing/revocation depending on design.

If the access token is an **opaque string**, the API cannot inspect internal claims directly like a JWT; the API typically uses introspection or another trusted state mechanism. Access decisions must still verify trusted issuer/result, audience, scope, status, and data permissions.

## 7. What Does an ID Token Confirm About the Login Event?

OIDC uses an **ID token** to inform the client about the authentication event. It differs from an access token because the ID token has the **client as its audience** and must be verified by the client per OIDC rules.

An illustrative ID token payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-web",
  "iat": 1800000000,
  "exp": 1800000600,
  "nonce": "n-illustrative-742",
  "auth_time": 1800000000,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:two-factor"
}
~~~

Meaning:

| Claim | Interpretation |
|---|---|
| `sub` | Authenticated user per the issuer's identifier |
| `aud` | Client permitted to receive this ID token, e.g., `orders-web` |
| `nonce` | Value sent by the client in the authorization request, to be matched when used |
| `auth_time` | Time of user authentication; differs from token issuance time when reusing an SSO session |
| `amr` | Authentication methods used, if provided by the OP per its conventions |
| `acr` | Authentication assurance level/context per profile/policy, not arbitrarily inferred |

Do not assume every OP always supplies `amr`, `acr`, or `auth_time`: their presence and verification requirements depend on the request, OIDC contract, and profile. If an API/operation requires step-up MFA, the architecture must have a reliable mechanism to confirm the appropriate authentication level; seeing an arbitrary string inside a token is not enough.

The client must **verify signature, `iss`, `aud`, `exp`, `nonce` if sent, and relevant OIDC checks** before establishing an application session from the ID token. Never extract user details merely by Base64url-decoding and trusting the result.

> **Token confusion:** An ID token with `aud = orders-web` is not an access token with `aud = orders-api`. A Resource Server must not allow an ID token to substitute for an access token merely because both share the same `sub` and issuer.

## 8. Establishing the Application Session After a Successful Callback

After a successful code exchange, a BFF-style client may perform:

1. Validate received tokens (especially the ID token in OIDC) and bind them to the authorization transaction.
2. Identify the application's account/subject based on `(iss, sub)`; do not use email as a globally unique key if emails can change or are unverified in context.
3. **Create or rotate the application session ID** after login to prevent session fixation.
4. Store access/refresh tokens in an access-controlled server store, encrypted where appropriate, along with issuer, expiration, subject, client, and scope.
5. Send an application session cookie with appropriate `HttpOnly; Secure; SameSite`; defend against CSRF on state-changing operations.
6. Delete the temporary transaction (`state`, `code_verifier`, `nonce`) once processed and prevent callback replay.

Illustrative pseudocode for the **client backend** flow, not directly runnable framework API code:

~~~text
function handleOidcCallback(request):
    attempt = lookupPendingLoginAttempt(request.browserTransactionCookie)

    if attempt is missing or expired:
        rejectLogin()
    if constantTimeCompare(request.query.state, attempt.state) is false:
        rejectLogin()
    if attempt.alreadyConsumed:
        rejectLogin()

    markAttemptConsumingAtomically(attempt)

    tokens = exchangeAuthorizationCodeAtTrustedTokenEndpoint(
        issuer = attempt.expectedIssuer,
        code = request.query.code,
        client = configuredClient,
        redirectUri = attempt.registeredRedirectUri,
        codeVerifier = attempt.codeVerifier
    )

    identity = validateOidcIdToken(
        tokens.id_token,
        expectedIssuer = attempt.expectedIssuer,
        expectedAudience = configuredClient.id,
        expectedNonce = attempt.nonce,
        trustedSigningKeys = configuredIssuerKeys
    )

    appUser = findOrCreateLocalUserByIssuerAndSubject(
        identity.iss, identity.sub
    )

    newSessionId = createNewUnpredictableSessionId()
    saveServerSession(
        sessionId = newSessionId,
        user = appUser,
        tokens = storeSecurely(tokens),
        idleAndAbsoluteExpiry = configuredSessionPolicy
    )
    expireAnyPreviousUnauthenticatedSession()
    deletePendingLoginAttempt(attempt)
    setSecureHttpOnlySessionCookie(newSessionId)

    redirectToValidatedPostLoginDestination()
~~~

Here, `markAttemptConsumingAtomically` expresses the goal of **preventing a callback from being processed twice** at the client layer; the AS must still guarantee an authorization code can only be exchanged once. Rollback handling when the token endpoint errors, times out, or the user refreshes the page must be explicitly designed so a session is never created from an uncertain outcome.

The application cookie is set on the application domain; the AS cookie is set on the AS domain. A backend should only recognize sessions belonging to itself, avoiding expanding cookie scope across domains unnecessarily.

### Is a server-side session mandatory?

No. An SPA may manage tokens in the frontend; a native app may use OS secure storage; service-to-service communication may have no user session. However, for browser applications, the BFF architecture reduces the chance of JavaScript directly reading tokens and allows the backend to coordinate refreshes. `HttpOnly` does not solve every XSS risk: malicious script can still issue commands under the user's session, so XSS, CSRF, and proper authorization remain necessary.

## 9. How Authentication Sessions Differ From Token Lifetimes

Different clocks can run **independently**:

| Expiration | Who manages the decision? | What happens when it expires? |
|---|---|---|
| **AS session** | AS | The user may have to re-authenticate on a new authorization request; already-issued tokens may not automatically expire immediately |
| **Application session** | Client/backend | The application prompts the user to log in again or re-checks session status |
| **Access token** | Defined by AS, checked by API | The API rejects expired tokens; a new token may be obtained under a valid grant |
| **Refresh token** | AS and client/session policy | The client may no longer use the expired/revoked refresh token; a new authorization may be required |
| **Authorization code** | AS | Cannot be exchanged for tokens once expired/used |

An illustrative configuration timeline:

~~~text
09:00  User authenticates with MFA at AS -> AS session created
09:01  AS issues code; client exchanges for AT1 (10 min) + RT1 (if permitted)
09:02  Client creates application session, 30-min idle timeout
09:11  AT1 expires; client may use RT1 to request AT2
09:20  User still active in app: application session has not hit idle timeout
09:44  Client just received new ATn, e.g., expiring at 09:54
09:45  User logs out of app -> destroys app session and requests RT revocation
09:46  Copy of ATn may still need a separate blocking mechanism before 09:54
~~~

These timestamps and TTLs are examples, not mandatory standard values. API access after logout depends on whether tokens are revoked/blocked at the API or remain valid until `exp`.

**Single Sign-On (SSO)** occurs when an active session at the AS enables logging into multiple clients per policy. SSO does not mean "one cookie works on every API." **Single Logout** or federated logout between the AS and clients requires specific mechanisms and configuration; deleting one application's cookie does not guarantee all applications are logged out.

### When re-authentication or step-up is needed

A client may request recent authentication via OIDC parameters such as `max_age` or `prompt=login` as needed. When policy demands higher trust (such as money transfers or changing security keys), the AS may enforce re-authentication/MFA even if an SSO session exists.

The **refresh token grant** typically lets a client request a new access token without direct user authentication during that call. It **does not increase authentication assurance** and does not replace re-authentication/step-up when business rules require it.

## 10. Token Issuance Flows That Do Not Necessarily Create a User Session

Do not equate "issuing an access token" with "a user just logged in via a browser."

| Grant/flow | Requires user session? | Scenario | Notes |
|---|---|---|---|
| **Authorization Code + PKCE** | Usually involves a user authentication event; AS may reuse prior SSO session | Web/native login and authorization | Validate `state`, PKCE, redirect, client, and grant |
| **Refresh token grant** | Does not require re-entering user credentials during refresh | Extending access under an active session/grant | Issue only to permitted clients; rotation/sender constraint and revocation per policy |
| **Client Credentials grant** | **No user** | Backend job calling internal API under service identity | AS authenticates client, issues token for client permissions; never fabricate a user `sub` |
| **OIDC Authorization Code** | Has user identity authentication context | Client needs to know who is logged in | AS returns ID token per OIDC; client validates ID token separately |

**Machine-to-machine** example:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <AUTHENTICATED_CONFIDENTIAL_CLIENT_CREDENTIALS>

grant_type=client_credentials&scope=inventory:read
~~~

Here the AS authenticates the **service/client** identity, checks client scopes/policy, and issues an access token. There is no authorization code, no login screen, no user ID token, and no browser session to create.

Avoid mechanisms that require clients to collect user passwords directly to exchange for tokens. For interactive users, Authorization Code + PKCE is a suitable foundational choice for many modern architectures; system-specific policies must still be applied.

## 11. Securing Session Establishment and Token Issuance

Critical risks arise **even before an API receives a token**.

| Risk | Manifestation | Required controls |
|---|---|---|
| **Session fixation** | Attacker tricks victim into using a known session ID; session ID does not change after login | Rotate/change session ID upon login or privilege elevation; generate random IDs |
| **Session hijacking** | Session cookie exposed via XSS, malware, insecure transport, or logs | HTTPS, `Secure`/`HttpOnly`, XSS defense, bounded session lifetime, revocation and monitoring |
| **Login CSRF / callback injection** | Client accepts a callback belonging to a different transaction | Random `state`, bound to browser transaction, validated before code exchange |
| **Authorization code interception** | Attacker obtains code via redirect/history/logs | PKCE S256, short-lived single-use codes, strict redirect URI, never log codes |
| **Open redirect** | Code is forwarded through an unauthorized URI | Registered redirect URI allowlist and strict matching; never trust arbitrary `returnUrl` |
| **Token substitution / ID token replay** | Client trusts an ID token not meant for it or not matching the login request | Validate `iss`, `aud`, signature, `exp`, `nonce` when used, and transaction |
| **Scope escalation** | AS grants permissions beyond user/client policy | Grant only permitted scopes/audiences, verify consent and grant constraints |
| **Refresh token theft/reuse** | Attacker repeatedly requests new access tokens | Secure refresh token storage, rotation/reuse detection, or sender constraint where suitable |
| **Logout/revocation desync** | App logged out yet old tokens still call API | Revoke refresh tokens, block access tokens when needed, short-lived access tokens, federated logout if available |
| **Credential leaks in logs/browser** | Codes, tokens, verifiers, session cookies appear in logs/URLs | Never log secrets, forbid tokens in query strings, minimize telemetry, protect storage |

Additional operational points:

- **Do not blindly trust a successful token endpoint response** if the client has not verified issuer/endpoints against configuration. Communicate only with trusted endpoints over TLS.
- **Do not make authorization decisions solely from ID token contents**; access tokens and the Resource Server remain responsible for API access checks.
- **Do not silently expand permissions upon refresh**; the AS must still enforce the grant, client identity, and current policy.
- **Do not publicly cache token responses**, and never write credentials or cookies to telemetry.
- **Enforce attempt limits, replay defenses, and lockouts/rate limits** at authentication endpoints and token endpoints according to grant type.
- **Protect signing keys and key rotation**, and publish JWKS/metadata through a trusted source so clients/APIs validate tokens properly.

## 12. Real-World Scenario: Logging In to View an Order

Suppose user Lan wants to view order `ORD-123` in the `orders-web` application.

**First login:**

1. Backend generates `state`, `nonce`, and `code_verifier`, storing a temporary transaction. Browser redirects to the AS with `code_challenge`.
2. AS validates client/redirect; user authenticates via passkey or password + MFA per policy. AS creates a session on the `auth.example.test` domain.
3. AS checks the `orders:read` permission, issues a short-lived single-use authorization code, and redirects to the registered callback.
4. Backend checks `state` and exchanges the code with `code_verifier`; AS verifies code/PKCE/client and issues an access token for `orders-api`, an ID token for `orders-web`, and a refresh token if policy allows.
5. Backend validates the ID token, creates a new application session, and sends the session cookie to the browser.
6. When the backend calls `GET /orders/ORD-123`, the API checks that the token has the right issuer, audience, expiration, `orders:read`, and **permission to view that specific order** before returning data.

**Subsequent visits:** the browser sends the application cookie to the backend. The backend may use a valid access token; when the access token expires, it may refresh if allowed. If the application session expires while the AS still has an SSO session, the application can initiate a new authorization flow and the AS may skip prompting for a password per policy. If the AS requires `max_age` or fresh MFA, the user must still re-authenticate.

### Analysis of 8 Commonly Confused Scenarios

| Scenario | Correct conclusion and handling |
|---|---|
| User already has an AS session cookie; new client requests `payments:write` | **Do not grant automatically**. AS checks client, permissions, consent, and new policy |
| Callback has a valid `code` but `state` mismatches | **Reject callback**, do not exchange code |
| Attacker has authorization code but lacks PKCE verifier | Must not receive tokens from token endpoint when PKCE is properly enforced by AS |
| Same code is exchanged a second time | **Reject** because codes are single-use |
| ID token has a valid signature but `aud` is another client | **Reject ID token** |
| Access token has `orders:read` but user does not own `ORD-123` | **Reject at API** even though token is valid |
| AS session expired while access token is still unexpired | Access token may remain usable until `exp`/revocation per policy; AS session expiry does not retroactively alter the token |
| Service uses `client_credentials` to obtain an access token | Token represents the **client/service**, with no user login to infer |

## 13. Implementation and Self-Assessment Checklist

Before promoting a login and token issuance flow to production, check each item in order:

1. **Identity:** Does the AS authenticate the right subject, enforce MFA/re-authentication when needed, and manage authentication assurance levels?
2. **Session:** Is the Session ID sufficiently random, rotated after login, protected with secure cookie attributes, and governed by idle/absolute expiry and logout?
3. **Authorization request:** Are `client_id`/`redirect_uri` accurately registered, `state` bound to the exact transaction, PKCE S256 enforced, and `nonce` used properly per OIDC?
4. **Code exchange:** Are codes short-lived, single-use, bound to client and redirect; does the token endpoint authenticate confidential clients when required and verify the verifier?
5. **Issuance policy:** Are scopes and audiences constrained by client, user, consent, resource, and policy? Are TTLs aligned with risk level?
6. **Token purpose:** Do APIs use **access tokens**, clients use **ID tokens** for OIDC authentication, and refresh tokens go only to the AS?
7. **Client session:** Does the client validate the ID token before creating a session, store tokens securely, defend against CSRF/XSS, and avoid logging secrets?
8. **Termination of validity:** Have refresh rotation/revocation, logout, token expiry, and re-authentication requirements been tested against realistic scenarios?

**Remember:** a session proves that **a system has maintained authentication state under its policy**; a token represents **a permission or authentication assertion issued for a specific purpose and recipient**. Keeping a clear boundary between session establishment and token issuance helps systems avoid over-privileging, confusing ID tokens with access tokens, and mistakenly trusting an old login for operations requiring re-authentication.

### Standards for Further Reading

- [OAuth 2.0 — RFC 6749](https://www.rfc-editor.org/rfc/rfc6749): foundational authorization framework and grants.
- [PKCE — RFC 7636](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes via verifier/challenge.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security guidance.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `nonce`, `auth_time`, and user authentication.
- [OAuth 2.0 Token Revocation — RFC 7009](https://www.rfc-editor.org/rfc/rfc7009), [Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662): managing token state/revocation.
- [JWT Access Token Profile — RFC 9068](https://www.rfc-editor.org/rfc/rfc9068): profile for JWT access tokens.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): protecting session IDs, cookies, and session lifecycles.
