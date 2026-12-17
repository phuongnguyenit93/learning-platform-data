# Prompt=login, Prompt=none, and Interaction Requirements

In OpenID Connect (OIDC), the `prompt` parameter tells the OpenID Provider (OP) how the client wants the login and consent steps to be handled. Two common values are `prompt=login` and `prompt=none`: `login` requests the OP to re-run the login step; `none` requests the OP to process the request without displaying any interactive UI. If the OP cannot fulfill the request under those constraints, it returns a protocol error so the client can decide the next step.

These two values serve different goals. `prompt=login` is useful when an application wants the user to re-authenticate, such as before a sensitive action. `prompt=none` is useful when an application wants to check whether an existing login session/consent is already sufficient to proceed without interrupting the user. Neither parameter replaces validating `state`, PKCE, `nonce`, verifying the ID token, or enforcing the application's session policy.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, these parameters bridge OIDC authentication, OAuth 2.0 authorization requests, and session management. Applications must distinguish the session at the OP from their own local session, handle interaction errors properly, and protect the transaction across browser redirects. The principles below apply to web apps, SPAs, mobile apps, and services with user login flows; they are independent of Java, Spring, or Spring Security.

## 1. What does `prompt` control?

`prompt` is a parameter in the OIDC authentication request sent to the authorization endpoint. It describes the type of user interaction the client expects the OP to perform. `prompt` is not a direct command for the client to log users in or establish a session itself; the OP still enforces policy, checks sessions, authenticates the user, and decides whether the request can succeed.

OIDC defines common prompt values:

| Value | Meaning | Expected behavior |
|---|---|---|
| `login` | Require re-login | The OP should prompt the user to re-authenticate, even if an OP session already exists |
| `none` | No interaction | The OP must not show login or consent UI; if it cannot complete silently, return an error |
| `consent` | Require consent | The OP should display the consent prompt per policy |
| `select_account` | Require account selection | The OP should let the user choose an account if multiple suitable accounts exist |

A request can include multiple space-delimited prompt values, such as `prompt=login%20consent`. However, `none` must not be combined with any other prompt value. A request containing `none` alongside `login`, `consent`, or `select_account` is invalid under OIDC.

### `prompt` does not dictate all authentication policies

The client can request a particular interaction mode, but the OP decides how to satisfy it based on configuration, supported authentication methods, and security policy. `prompt=login` does not by itself guarantee MFA, passkeys, or a specific assurance level. If an operation requires a higher authentication level, the client must use appropriate parameters and claims such as `max_age` and `acr_values`, then verify the returned authentication result against its contract with the OP.

## 2. Distinguishing OP sessions from application sessions

Users typically have at least two independent sessions in an OIDC system:

- **Session at the OP/Identity Provider:** maintained on the identity provider's domain, usually via an OP session cookie. This session enables SSO across clients trusting the same OP.
- **Session at the client/application:** created after the client receives and verifies the OIDC result. The application manages its own session cookies, timeouts, local permissions, and login state.

For example, a user logs into a learning portal through the organization's IdP. When opening another internal application, that second application can redirect the browser to the same OP. If the OP session is still valid and policy permits, the OP can complete the request without asking the user to re-enter a password. That is SSO.

Conversely, logging out of the learning portal does not automatically remove the OP session or sessions in other applications. Similarly, an active OP cookie does not mean the learning portal's session cookie is still valid. The client must manage its own application session and use logout/revocation per design when state synchronization is needed.

## 3. `prompt=login`: requiring re-authentication

`prompt=login` instructs the OP to perform the login step again rather than relying solely on an existing login session. The OP should require the user to re-authenticate, such as entering credentials, using a passkey, or completing an organization-approved method.

Common scenarios:

- The user is about to change their email, security settings, or account recovery methods.
- The user is about to execute an administrative action or high-impact transaction.
- The application wants to reduce risk when a session has existed for a long time or a device was just unlocked.
- The user explicitly clicks "Sign in with another account" or wants to re-authenticate.
- Policy requires re-login before modifying permissions or linking identities.

Example authorization request:

```http
GET /authorize?
  response_type=code&
  client_id=learning-portal&
  redirect_uri=https%3A%2F%2Fportal.example.org%2Foidc%2Fcallback&
  scope=openid%20profile&
  prompt=login&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Values are illustrative. The client still needs to use a registered redirect URI and generate a unique `state`, `nonce`, and PKCE verifier for the transaction. Never send user passwords in an authorization request.

### `prompt=login` vs. `max_age`

`prompt=login` asks the OP to run login interaction again. `max_age` specifies an age limit on the most recent authentication. The two parameters are related but not synonymous:

| Parameter | Purpose | Evidence to verify |
|---|---|---|
| `prompt=login` | Requests the OP to re-run the login step | Valid OIDC result; if exact authentication timing is required, send `max_age` and check `auth_time` |
| `max_age=300` | Accepts the last authentication only if no older than 300 seconds per policy | ID token contains `auth_time` and its value satisfies the limit |
| `max_age=0` | Requires authentication to be fresh at the time of the request | Verify `auth_time` against clock policy and allowed skew |

When `max_age` is sent, the OP must include the `auth_time` claim in the ID token. The client must verify `auth_time` rather than relying solely on having sent the parameter. When requiring a specific assurance level like MFA or an authentication context, the client can send `acr_values` per agreement with the OP and inspect the returned `acr` claim. Do not infer MFA from `prompt=login` alone.

## 4. `prompt=none`: checking session state without showing UI

`prompt=none` asks the OP to process the authentication request without displaying login or consent UI. If an existing OP session, account state, consent, and other conditions are all valid, the OP can complete the request and return a normal authorization response.

If user interaction is needed, the OP must not show a screen and pretend it fulfilled `prompt=none`. Instead, the OP returns an error to the verified redirect URI. The client uses this error to decide whether to transition to an interactive flow.

Appropriate use cases:

- Checking whether the user still has an SSO session at the OP.
- Attempting seamless login before displaying a login screen.
- Checking whether consent already covers a previously granted scope.
- Maintaining continuity across applications when the OP holds a session and the browser permits using it.
- Executing a non-interactive OIDC request under an agreed policy.

Example request:

```http
GET /authorize?
  response_type=code&
  client_id=learning-portal&
  redirect_uri=https%3A%2F%2Fportal.example.org%2Foidc%2Fcallback&
  scope=openid%20profile&
  prompt=none&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

If the request completes silently, the OP redirects to the callback with an authorization code and state. The client checks `state`, exchanges the code using the PKCE verifier, and verifies the ID token before creating or extending the application session.

### `prompt=none` is not a refresh token request

`prompt=none` is an authorization request at the authorization endpoint used to check/complete an OIDC login flow without interaction. A refresh token is sent to the token endpoint to obtain a new access token under an issued grant. The two mechanisms differ in endpoint, purpose, and policy.

A valid refresh token does not necessarily prove an active OP session or that the user authenticated recently. Conversely, `prompt=none` can fail even while the application still holds an unexpired access token. Clients must choose the mechanism matching what needs to be verified.

## 5. Errors when `prompt=none` cannot complete

The OP can return OIDC errors explaining why the request could not succeed without interaction. Common errors:

| Error | Meaning | Example scenario | Recommended handling |
|---|---|---|---|
| `login_required` | User is not logged in or lacks a suitable session | OP session cookie missing, expired, or violates policy | If the user is active, transition to an interactive request |
| `consent_required` | Consent is required but UI is disallowed | Client asks for a new ungranted scope | Initiate an interactive request to obtain consent if the feature needs that permission |
| `interaction_required` | Additional interaction is needed to complete | OP needs MFA, policy confirmation, or another interactive step | Switch to an interactive flow; explain the reason appropriately |
| `account_selection_required` | User needs to select an account | Multiple matching accounts exist and none can be safely auto-selected | Use an interactive flow, optionally supporting `prompt=select_account` |
| `invalid_request` | Request is malformed | Combining `none` with another prompt or invalid parameters | Fix the request; do not retry verbatim |

Specific error codes and handling should follow OIDC/provider rules. Clients should not treat every error as `login_required`: `consent_required` may require requesting new permissions, while `interaction_required` may require MFA or extra confirmation.

### Handling error callbacks

If the OP returns an error to the callback, the client must:

1. Verify `state` matches the pending transaction exactly.
2. Confirm the callback belongs to the issuer/authorization server selected for the transaction.
3. Verify the transaction has not expired and has not already been consumed.
4. Read `error` and safe descriptive fields; do not render raw untrusted internal text verbatim.
5. Do not call the token endpoint to exchange a code when the callback is an error.
6. Close or mark the transaction processed so replayed callbacks cannot alter state.
7. Choose the next step based on the error, user state, and feature being accessed.

Never create a session just because the callback returned to the right URL. Never inject unencoded `error_description` into HTML, and never log tokens, codes, or full callback URLs.

## 6. Transitioning from silent authentication to interactive flow

A common pattern tries `prompt=none` first, and only prompts for interaction when the OP indicates it is required:

1. The client checks its local application session. If valid, it can proceed per policy without sending a new authorization request.
2. If confirming SSO status or establishing an OIDC session is needed, the client creates an authorization request with `prompt=none`, `state`, `nonce`, and PKCE.
3. The OP completes silently if session/consent/policy permit.
4. If the OP returns `login_required`, `consent_required`, `interaction_required`, or an account-selection error, the client evaluates user context and decides whether interaction is needed.
5. If the feature requires proceeding, the client creates a fresh authorization request for an interactive flow. It may omit `prompt` to let the OP apply defaults, or use `prompt=login`/`prompt=consent`/`prompt=select_account` when the goal requires it.
6. The client verifies the callback and tokens as an independent transaction before updating the session.

```mermaid
flowchart TD
    A[Application needs OIDC login confirmation] --> B[Create new transaction: state, nonce, PKCE]
    B --> C[Send authorization request with prompt=none]
    C --> D{OP completes without UI?}
    D -- Yes --> E[Callback with code and state]
    E --> F[Verify state, exchange code, and verify ID token]
    F --> G[Create/update session if all checks pass]
    D -- No --> H[Callback with error and state]
    H --> I[Verify state and classify error]
    I --> J{User interaction needed?}
    J -- No --> K[Report error or stop feature]
    J -- Yes --> L[Create new transaction for interactive authorization request]
    L --> M[Login, MFA, or consent per policy]
    M --> N[Callback, exchange code, and verify token]
    N --> G
```

Do not reuse the code, nonce, or PKCE verifier from the `prompt=none` transaction for the subsequent interactive request. Each new transaction needs fresh `state`, `nonce`, and verifier to prevent cross-wiring responses or replaying callbacks.

## 7. `prompt=login` in step-up and sensitive operations

An application session may remain valid yet be too old for a sensitive operation. The application can ask the OP to re-authenticate via `prompt=login`, or set `max_age` to require recent authentication. When specific assurance is required, client and OP must agree on `acr_values` and how to interpret `acr`/`amr`.

For example, before a user changes an MFA method:

1. The application checks the policy requiring recent authentication.
2. The application creates a new authorization request with `prompt=login` and/or `max_age=0` depending on the goal.
3. The OP performs re-authentication per policy; it may require a password, passkey, or MFA.
4. The client exchanges the code, verifies the ID token, and inspects `auth_time` if `max_age` was requested.
5. The application checks assurance claims if policy mandates a specific authentication level.
6. Only then is the sensitive action permitted.

`prompt=login` is not an authorization mechanism. A user who re-authenticates successfully may still lack permission to modify the resource. APIs must check access tokens and authorization policies as usual.

## 8. Impact of browsers and cookies on `prompt=none`

Silent authentication typically relies on the browser sending the OP session cookie when redirecting to the authorization endpoint. In some legacy architectures, clients called the OP inside a hidden iframe to avoid page navigation. This approach can fail on modern browsers due to third-party cookie blocking, tracking prevention, partitioned storage, iframe restrictions, or security interaction requirements.

Points to understand:

- OP cookies may not be sent inside an iframe or third-party context.
- The OP may refuse rendering UI inside an iframe due to clickjacking defenses or CSP `frame-ancestors`.
- A user may be logged in at the top-level OP while the client's iframe cannot see that session.
- Browsers may cap cookie lifetimes or partition cookies, making silent cross-site SSO unreliable.
- A failed `prompt=none` request does not necessarily mean the user logged out everywhere; the cookie might simply not be sent in the current context.

Do not rely exclusively on hidden iframes or silent renew to maintain login state. Provide an interactive fallback, clear user messaging, and a session/token architecture compatible with browser privacy. For web apps, consider a Backend for Frontend (BFF) so the backend holds tokens and the browser holds a secure session cookie. For SPAs, use Authorization Code + PKCE and evaluate refresh tokens per provider policy, rotation/sender constraints, and secure storage capabilities.

## 9. Application across client types

### Web app with backend

The backend can store transaction state, nonce, and PKCE verifier server-side. When SSO needs to be checked, the browser redirects to the OP with `prompt=none`. If the OP returns a code, the backend validates state, exchanges the code, and verifies the ID token. If the OP returns an interaction error, the backend can initiate a new request with the appropriate prompt.

Do not create a new application session before verifying the ID token. Upon successful re-authentication, consider rotating the session ID to mitigate session fixation. Session cookies need `Secure`, `HttpOnly`, appropriate `SameSite`, and clear idle/absolute timeouts.

### SPA

An SPA can use `prompt=none` to attempt SSO, but must not assume browsers will send OP cookies inside iframes. Handle errors and provide a top-level redirect fallback. Every transaction must have its own state, nonce, and PKCE; transaction data must be tied to the exact tab/request and expire quickly.

If using a BFF, the backend can hold tokens and manage transactions. If the SPA holds tokens, minimize storage duration, restrict third-party scripts, and defend against XSS. `prompt=none` is not a substitute for refresh tokens or session management.

### Mobile apps

Native apps typically use an external user-agent/system browser. `prompt=login` can force re-authentication at the OP; `prompt=none` can complete if the browser session is shared and supported by the provider. If silent completion fails, the app transitions to a clear interactive experience. Callbacks via universal/app links or loopback must be bound to the right transaction and use PKCE.

Do not attempt to simulate an OP session by storing passwords inside the app. Mobile apps cannot hold client secrets; use Authorization Code + PKCE and platform secure token storage per provider guidance.

### Services and machine-to-machine

The Client Credentials flow does not authenticate interactive users via an OP and normally does not use `prompt`. If a service needs user authentication, it must act as an OIDC client within an appropriate user flow. Do not send `prompt=login` or `prompt=none` in Client Credentials token requests.

## 10. Combining `prompt` with other OIDC parameters

| Parameter | Relationship with `prompt=login` | Relationship with `prompt=none` |
|---|---|---|
| `state` | Used to bind callback to request; always verify | Must be used to protect callbacks and classify errors |
| `nonce` | Used in OIDC to bind ID token to request | Still needed if the OIDC request sends nonce; must be verified in ID token |
| PKCE | Binds code to the transaction-initiating client | Still used in Authorization Code Flow; never omit just because the request is non-interactive |
| `max_age` | Bounds authentication age; verify `auth_time` | If session fails the constraint, OP may return an error instead of prompting interactively |
| `acr_values` | Requests agreed authentication context/assurance | If step-up is needed or context is unmet, request may fail to complete silently |
| `login_hint` | Hints user account to reduce typing | Hint only; does not replace authentication or account selection when interaction is needed |
| `scope` | Specifies requested permissions/data; `openid` required for OIDC | New scopes may result in `consent_required` |
| `response_type=code` | Commonly used with PKCE in Authorization Code Flow | Can return a code if the OP completes without UI |

Never use `prompt` as a token endpoint parameter. It belongs to the authorization/authentication request at the authorization endpoint. When switching to an interactive flow, create a fresh request and never copy values from the old transaction.

## 11. Error handling and UX decisions

Clients should classify errors rather than displaying a generic "Login failed" message. Handling depends on the request's objective:

| Situation | Appropriate client behavior |
|---|---|
| `login_required` during SSO check | If the user is active, display a login option; otherwise keep unauthenticated state |
| `consent_required` when requesting new scopes | Explain why the feature needs permission and launch interactive consent when the user chooses to proceed |
| `interaction_required` | Transition to OP UI to complete MFA/confirmation or required step |
| `account_selection_required` | Ask user to select an account; do not guess an account by email |
| `access_denied` in an interactive flow | Respect the denial; keep features that do not require the permission available if applicable |
| `invalid_request` | Log configuration error and fix the request; do not auto-retry verbatim |
| OP temporarily unavailable | Ask user to retry later; never forge a session or skip token verification |

Do not continuously loop `prompt=none` after the OP returns an interaction-required error. Retrying will not conjure a new session or consent; it only generates load and creates a confusing experience.

## 12. Security risks when mishandling `prompt`

### Skipping re-authentication for sensitive actions

If an application needs recent authentication yet only checks the local session cookie, an unattended session on a device could be abused to make sensitive changes. Use `prompt=login` or `max_age` per policy and verify the authentication outcome.

### Treating `prompt=none` as proof the user is logged in

A client could falsely establish a session if it treats a callback redirect as success without checking state, code, ID token, and claims. Only accept the login when the entire transaction passes validation.

### Treating `prompt=none` errors as global system logout

Cookies might be blocked in the current context or the OP might require extra interaction. Distinguish technical errors, missing consent, missing session, and real logout. Do not wipe all sessions or user data simply because a silent request failed.

### Retrying with a stale transaction

Reusing `state`, `nonce`, or PKCE verifier can misbind an old callback to a new request. Every authorization request must have a fresh transaction and be consumed only once.

### Accepting an ID token without checking `auth_time`

A client sending `max_age` without checking `auth_time` will not know whether the OP satisfied the freshness requirement. When `max_age` is sent, verify the claim and time window per policy.

### Using `prompt=login` as a substitute for MFA

Re-logging in does not guarantee the required assurance level was met. If MFA or a specific method is required, agree on authentication context with the OP and verify the resulting claims.

## 13. Complete example: checking SSO then prompting interactively

Suppose a user opens a learning portal. The application needs to determine whether an existing OP session can be used before displaying personalized content.

1. The client creates transaction A with state `S_A`, nonce `N_A`, and PKCE verifier `V_A`.
2. The client redirects the browser to the OP with `prompt=none`, `scope=openid profile`, the registered redirect URI, and the challenge derived from `V_A`.
3. If the OP session and consent suffice, the OP returns a code with state `S_A`. The client verifies `state`, exchanges the code with `V_A`, verifies the ID token contains nonce `N_A`, and creates an application session.
4. If the OP returns `login_required`, the client checks `state`, closes transaction A, and displays a Sign In button.
5. When the user clicks Sign In, the client creates a new transaction B with state `S_B`, nonce `N_B`, and verifier `V_B`; sends an interactive request, optionally including `prompt=login` if re-authentication is required.
6. The OP authenticates the user and returns a code for transaction B. The client checks `S_B`, exchanges the code with `V_B`, and verifies the ID token and nonce `N_B`.
7. The client rotates the session ID and creates a new session after all checks pass.

Data from failed transaction A must never be reused in transaction B. If the user cancels login, the application stays unauthenticated and creates no session from old data.

## 14. Implementation checklist

- Is `prompt` sent correctly to the authorization endpoint using valid OIDC values?
- Does the request avoid combining `none` with any other prompt value?
- Does the application separate the OP session from the application session?
- Is `prompt=login` used when re-authentication is genuinely needed?
- If authentication freshness is required, does the client send `max_age` and check `auth_time`?
- If specific assurance is required, does the client agree on `acr_values` and check `acr`/`amr` per contract?
- Is `prompt=none` handled as a non-interactive request without expecting the OP to display UI?
- Does the client distinctly handle `login_required`, `consent_required`, `interaction_required`, and `account_selection_required`?
- Do error callbacks check state and issuer, and avoid calling the token endpoint without a code?
- Does every new request have a fresh state, nonce, and PKCE verifier/challenge?
- Does the client verify signature, issuer, audience, expiration, and nonce of the ID token before creating a session?
- Does silent authentication have an explicit interactive fallback?
- Does the application avoid hard reliance on hidden iframes/third-party cookies?
- Are refresh tokens and `prompt=none` used for their proper purposes, endpoints, and lifecycles?
- Are logout, session timeouts, and token revocation designed separately and clearly explained?
- Do logs strip authorization codes, tokens, cookies, verifiers, and authentication payloads?
- Were tests run covering active SSO, expired OP sessions, missing consent, MFA, multiple accounts, duplicate callbacks, and browsers blocking cookies?

## 15. Standards worth referencing

- **OpenID Connect Core 1.0:** authentication request, `prompt`, `max_age`, `auth_time`, interaction errors, and ID tokens.
- **OAuth 2.0 – RFC 6749:** authorization endpoint, redirect responses, and Authorization Code Grant.
- **Proof Key for Code Exchange – RFC 7636:** PKCE binding authorization codes to client transactions.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for protecting authorization flows, redirects, and tokens.
- **OpenID Connect Session Management 1.0:** OP/client session management concepts and session state checking in OIDC architectures.

`prompt=login` and `prompt=none` help clients steer the authentication experience according to session state and interaction requirements. To use them safely, applications must separate the OP session from the local session, handle OIDC errors accurately, start a fresh transaction when moving to interactive login, and create sessions only after fully verifying the OIDC result. When recent authentication or high assurance is required, verify the corresponding claims instead of inferring guarantees from the prompt parameter name.
