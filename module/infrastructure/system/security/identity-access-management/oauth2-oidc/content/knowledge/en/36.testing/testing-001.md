# Full Authorization Code Path with PKCE

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Testing** chapter. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, and understand authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

The Authorization Code Flow is an OAuth 2.0 flow in which the client redirects the browser to the Authorization Endpoint, receives an authorization code via a redirect URI, and exchanges the code for tokens at the Token Endpoint over a back-channel. When using OpenID Connect, the token response typically also includes an ID Token so the RP can verify the user authentication result.

Proof Key for Code Exchange (PKCE) adds a temporary random secret for each authorization transaction. The client generates a `code_verifier`, sends a derived `code_challenge` in the authorization request, and sends the verifier again when exchanging the code. The Authorization Server only exchanges the code if the verifier matches the stored challenge. Therefore, an attacker who steals only the authorization code cannot exchange it on their own without the verifier.

Authorization Code with PKCE is the standard choice for web applications, SPAs, and native apps. Public clients cannot securely hold a static client secret; PKCE binds the code to the initiating transaction. Confidential clients should also use PKCE while authenticating the client at the Token Endpoint according to their registration.

After this lesson, learners will be able to:

- Describe the entire flow from the moment a user clicks sign-in until the client receives tokens and calls an API.
- Generate a `code_verifier` and `code_challenge` properly using the `S256` method.
- Distinguish the roles of `state`, `nonce`, the PKCE verifier, and the redirect URI.
- Validate the callback, exchange the authorization code, and handle the token response safely.
- Verify the ID Token per OIDC and the access token per Resource Server requirements.
- Distinguish public clients, confidential clients, and where client authentication occurs.
- Test success cases, error cases, replay, mismatches, and callback attacks.

## Participating Components

| Component | Role |
|---|---|
| End-User | The user who signs in and may grant consent. |
| User-Agent | Browser or system browser that performs redirects between the client and the Authorization Server. |
| OAuth Client | The application that initiates the authorization request, holds transaction state, and exchanges the code for tokens. |
| Authorization Server (AS) | Authenticates clients, processes authorization requests, login/consent, and issues codes and tokens. |
| OpenID Provider (OP) | An Authorization Server that provides OIDC authentication and ID Tokens. |
| Resource Server (RS) | The API that receives the access token and checks access permissions. |

In OIDC, the RP is the application that relies on the OP to authenticate the user. In plain OAuth, a client may only request permission to access an API without requiring an OIDC login. Do not equate an access token with proof of user authentication.

## Overview of the Authorization Code Flow with PKCE

```mermaid
sequenceDiagram
    participant U as End-User
    participant B as Browser / User-Agent
    participant C as OAuth Client / RP
    participant AS as Authorization Server / OP
    participant RS as Resource Server
    U->>C: Choose to sign in or connect account
    C->>C: Generate state, nonce, and PKCE verifier/challenge
    C->>B: Redirect to Authorization Endpoint
    B->>AS: Authorization Request (response_type=code)
    AS->>U: Login, MFA, or consent if needed
    U->>AS: Complete authentication/consent
    AS-->>B: Redirect callback with authorization code and state
    B->>C: Callback
    C->>C: Verify state and transaction
    C->>AS: POST Token Endpoint: code + code_verifier
    AS->>AS: Verify code, client, redirect_uri, and PKCE
    AS-->>C: Access token and ID Token if OIDC
    C->>C: Verify ID Token and create session
    C->>RS: API request with access token
    RS->>RS: Verify access token and authorization policy
    RS-->>C: API response
```

The steps below describe a complete transaction. An application may use a BFF or a client running directly in a browser/native app; how the transaction is stored and tokens are exchanged will differ, but the protocol constraints must still be upheld.

## Step 1: Create Transaction and PKCE Values

Before redirecting, the client generates distinct random values for this sign-in attempt:

- `code_verifier`: a cryptographically random string kept secret until the authorization code is exchanged.
- `code_challenge`: a value derived from the verifier to send through the Authorization Endpoint.
- `state`: a value linking the callback to the client-initiated transaction, helping prevent CSRF and response injection.
- `nonce`: an OIDC value linking the ID Token to the authentication request.

Each value has its own purpose. Do not use a single string as `state`, `nonce`, and `code_verifier`.

### Generating `code_verifier`

Per RFC 7636, `code_verifier` is a string of 43 to 128 characters using unreserved URI characters. It must be generated using a cryptographically secure random number generator.

Illustrative example:

```text
code_verifier = "gK7...random-url-safe-value...pQ"
```

Do not use a timestamp, user ID, email, sequence number, or predictable value as a verifier. Do not reuse verifiers across sign-in attempts.

### Computing `code_challenge` Using S256

With the `S256` method:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

BASE64URL encoding omits `=` padding. The example below only illustrates the formula, not a real verifier:

```text
verifier  = random string generated for this transaction
challenge = BASE64URL(SHA256(ASCII(verifier)))
method    = S256
```

Do not send `code_verifier` in the authorization request. Send only `code_challenge` and `code_challenge_method=S256`. Keep the verifier in an appropriate transaction store until the code is exchanged or the transaction expires.

### Generating `state` and `nonce`

`state` should be a sufficiently strong random value bound to the browser session/transaction and accepted only once. Upon callback, the client compares the received `state` against the stored transaction before proceeding.

With OIDC, `nonce` is also a random value stored with the transaction. The OP includes the nonce in the ID Token; the RP verifies that this value matches the transaction. Nonce does not replace state or PKCE.

### Storing the Transaction Securely

The transaction should store at least:

| Data | Purpose |
|---|---|
| `state` | Look up the transaction and verify the callback. |
| `code_verifier` | Used when exchanging the code at the Token Endpoint. |
| `nonce` | Verify the OIDC ID Token. |
| `issuer`/AS identifier | Bind the transaction to the correct Authorization Server. |
| `redirect_uri` | Used consistently in the authorization request and token request when required by the flow. |
| `created_at`/expiry | Reject stale or expired transactions. |
| Validated internal `return_to` | Redirect the user to a valid page after sign-in. |

Do not take `return_to` directly from an arbitrary URL to redirect after callback; apply an allowlist or validate a relative path to prevent open redirect. The transaction must be deleted or marked consumed after completion or failure.

## Step 2: Construct the Authorization Request

The client redirects the browser to the Authorization Endpoint resolved from a trusted issuer. A typical OIDC request contains the following parameters:

| Parameter | Value / Role |
|---|---|
| `response_type` | `code`, requesting the Authorization Code Flow. |
| `client_id` | Registered client identifier. |
| `redirect_uri` | Registered callback URI. |
| `scope` | Includes `openid` when requesting OIDC; may add `profile`, `email`, or API scopes. |
| `state` | Correlation value generated by the client. |
| `nonce` | OIDC nonce generated by the RP. |
| `code_challenge` | PKCE challenge computed from the verifier. |
| `code_challenge_method` | `S256`. |

Shortened URL example for illustration:

```http
GET /authorize?response_type=code&client_id=web-client-123&redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&scope=openid%20profile%20orders.read&state=st-random-91&nonce=no-random-27&code_challenge=challenge-value&code_challenge_method=S256 HTTP/1.1
Host: identity.example
```

In practice, URLs must be properly encoded. Do not include client secrets, `code_verifier`, access tokens, or refresh tokens in the authorization URL. If the request has many parameters or sensitive data, consider Pushed Authorization Requests depending on the Authorization Server's capabilities and policy.

### Checking Redirect URI

The Authorization Server must validate `redirect_uri` against the client registration. The client must also use the same redirect URI as required by the flow when exchanging the code. Do not use broad wildcards or caller-specified arbitrary callbacks.

The callback must be protected against open redirect. If the application accepts a `next`/`return_to` parameter, that value must not turn the endpoint into a redirector to untrusted external domains.

## Step 3: Authorization Server Authentication and Consent

The browser arrives at the Authorization Server. The server validates the client, redirect URI, response type, scope, PKCE parameters, and policies before issuing a code.

The user may need to:

- Sign in with a password, passkey, or other method.
- Complete MFA or step-up authentication.
- Choose an account if multiple accounts exist.
- Review and grant consent for the requested scopes/resources.
- Re-confirm when the session has expired or policy requires it.

The client must not assume that every authorization request succeeds. The user may cancel, deny consent, or fail to meet assurance requirements.

With `prompt=none`, the OP must not display interactive UI; if login/consent is required, the OP returns an error such as `login_required` or `consent_required`. The client should switch to an explicit interactive flow rather than retrying infinitely.

## Step 4: Authorization Server Returns the Callback

When authorization succeeds, the Authorization Server redirects the browser back to `redirect_uri` with the authorization code and state:

```http
GET /oidc/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=st-random-91 HTTP/1.1
Host: app.example
```

If an error occurs, the callback may contain `error` and related parameters instead of `code`. The client must handle errors according to the transaction and not treat any callback with a query string as a successful login.

An authorization code is a short-lived, single-use credential bound to the client and redirect URI per the authorization transaction. Do not write the code to access logs, analytics, browser telemetry, or error reports. The callback should avoid loading third-party resources that could receive the URL via `Referer`; apply an appropriate Referrer Policy and redirect to a clean URL after processing.

### Checking the Callback Before Exchanging the Code

1. Locate the transaction by `state` and compare it exactly against the stored value.
2. Confirm the transaction is not expired and has not been used.
3. Verify the issuer/authorization server response against configuration, especially when multiple OPs are supported.
4. If the callback contains `error`, handle the error and terminate the transaction.
5. If `code` is present, ensure the code belongs to the transaction and client being processed.
6. Retrieve the `code_verifier` and `redirect_uri` stored for the transaction; do not take the verifier from a query parameter.
7. Mark the transaction as processing/consumed atomically to prevent concurrent processing.

Do not exchange the code before checking state. If state is missing or mismatched, reject the callback and do not attempt to guess the transaction.

## Step 5: Exchange the Authorization Code at the Token Endpoint

The client sends a token request over back-channel HTTPS. The request includes the grant type, code, redirect URI when applicable, PKCE verifier, and client authentication if required by a confidential client.

Public client example:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=public-mobile-client&code=SplxlOBeZQQYbYS6WxSbIA&redirect_uri=com.example.app%3A%2F%2Fcallback&code_verifier=gK7...private-verifier...
```

Confidential client example:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=SplxlOBeZQQYbYS6WxSbIA&redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&code_verifier=gK7...private-verifier...
```

Both requests are illustrative only. The client authentication method must match the registration. Public clients have no confidential client secret; confidential clients authenticate using a registered method such as `client_secret_basic`, `private_key_jwt`, or mTLS.

### What Does the Authorization Server Check?

- The authorization code exists, is not expired, and has not been exchanged previously.
- The code was issued to the matching `client_id`.
- `redirect_uri` matches the value bound to the authorization request per OAuth rules.
- The PKCE verifier produces a challenge matching the stored `code_challenge`.
- Client authentication is valid if required by the client registration.
- Grant, consent, and policies still permit token issuance.

If the verifier is wrong, missing, or mismatched, the Token Endpoint must reject the code exchange. Do not retry by omitting PKCE or switching to `plain`.

## Step 6: Receive the Token Response

The token response in an OIDC Authorization Code Flow may include an access token, an ID Token, and expiration/scope information:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "eyJ...access-token...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "openid profile orders.read",
  "id_token": "eyJ...id-token..."
}
```

A refresh token may appear if the client, flow, and policy meet issuance conditions. Do not assume every authorization code exchange returns a refresh token.

The client must protect the token response from logs, browser history, and telemetry. Use `Cache-Control: no-store` responses as required by the token endpoint; do not store tokens in locations unsuitable for the threat model.

## Step 7: Verify the OIDC ID Token

The ID Token is a JWT containing claims attesting to the authentication event. The RP must verify the ID Token per OpenID Connect Core before creating a login session.

Key checks:

1. Verify the signature using a key from the trusted issuer's JWKS.
2. Verify the algorithm is in the allowlist and matches the key type.
3. Verify `iss` matches the exact issuer used in the authorization transaction.
4. Verify `aud` contains the RP's `client_id`.
5. If `azp` is present, verify the authorized party matches the client ID per OIDC rules; apply additional rules when multiple audiences are present.
6. Verify `exp`, `iat`, and `nbf` if present according to clock policy.
7. Verify `nonce` matches the value stored in the transaction.
8. If the request included `max_age`, verify `auth_time` as required.
9. If an assurance level was requested, verify `acr`/`amr` per the semantics agreed with the OP.
10. Only after successful verification should claims be used as the identity/session context.

Do not merely decode the payload and trust `sub`, email, or username. Do not use an access token in place of an ID Token to complete an OIDC login.

### Identity Key

In OIDC, a subject's identity is scoped within an issuer. The `(iss, sub)` pair is a better key than using only `sub` or email as a global identifier. Do not automatically merge accounts across issuers solely because the email matches.

## Step 8: Use the Access Token to Call the Resource Server

An access token is an authorization credential for an API. The client sends the token to the correct resource server/audience:

```http
GET /api/orders HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
```

The Resource Server verifies the token according to the system's token profile:

- Signature or token status via introspection.
- Issuer and audience/resource server.
- Expiration, revocation status, and token type.
- Required scopes/permissions for the endpoint.
- Permissions on the specific tenant and resource.

Do not send an ID Token to an API in place of an access token. The ID Token is intended for the RP; the access token is intended for the Resource Server. Even though both may be JWTs issued by the same OP, their semantics and audiences differ.

## Public Clients vs. Confidential Clients

| Characteristic | Public client | Confidential client |
|---|---|---|
| Ability to hold secrets | Cannot reliably protect a static client secret | Has a server-side environment capable of holding credentials. |
| Examples | SPA, mobile app, desktop app distributed to users | Web backend, service with a controlled operating environment. |
| PKCE | Uses PKCE; no secret substitute | Should also use PKCE to bind the authorization code. |
| Client authentication at Token Endpoint | Does not use a client secret as confidential proof; `client_id` is only an identifier | Authenticates with a registered method such as private key, mTLS, or a protected secret. |
| Where code is exchanged | May occur directly from the client per public client design | Typically on the backend over a back-channel. |

Do not embed a client secret in a SPA bundle or mobile binary. Obfuscation does not turn a secret into a confidential credential. PKCE is not client authentication; the two mechanisms address different risks.

## Distinct Roles of PKCE, State, and Nonce

| Value | Where checked? | Primary protection | Does not replace |
|---|---|---|---|
| `code_verifier`/`code_challenge` | Token Endpoint compares verifier against stored challenge | Prevents an attacker who steals the authorization code from exchanging it | Does not replace client authentication, state, or token validation. |
| `state` | Client/RP at callback | Binds the response to the client-initiated transaction, preventing CSRF/response injection | Does not prove ID Token signature and does not replace PKCE. |
| `nonce` | RP when verifying the ID Token | Binds the ID Token to the authentication request, preventing ID Token injection/replay across transactions | Does not replace state or PKCE. |
| `redirect_uri` | Authorization Server during authorization and token processing | Binds the code to the registered callback | Does not replace state/PKCE. |

Values must be random, bound to the transaction, time-limited, and non-reusable. Using PKCE is not a reason to omit state or nonce when the flow requires them.

## End-to-End Testing

End-to-end testing must verify both the protocol sequence and security outcomes. A single successful login in the UI is not enough to prove PKCE, state, nonce, and token validation are implemented properly.

### Setting Up the Test Environment

- Use a dedicated test issuer/OP, test client registration, and exact redirect URI.
- Separate public clients and confidential clients to test each model accurately.
- Be able to control user accounts, consent, MFA, and session expiry.
- Use test keys/JWKS and short-lived tokens; never use production credentials.
- Record correlation IDs and reason codes, redacting tokens/codes/verifiers.
- Use browser automation for real redirects/callbacks; use protocol-level tests for specific requests/responses.

### Happy Path

1. Client generates a fresh verifier, S256 challenge, state, and nonce.
2. Authorization request has valid `response_type=code`, `client_id`, `redirect_uri`, scope, and PKCE parameters.
3. OP authenticates the user and handles consent according to policy.
4. Callback receives code/state; client verifies state matches the transaction.
5. Token request sends the code and matching verifier; AS returns token response.
6. RP verifies the ID Token; RS verifies the access token on API calls.
7. Session is created with the right identity; API permits only granted scopes/resources.

### Negative Tests for PKCE and Authorization Code

| Test Case | Action | Expected Result |
|---|---|---|
| Valid verifier | Exchange code using the verifier that generated the challenge | Token Endpoint accepts if other checks pass. |
| Wrong verifier | Send a different verifier | Token Endpoint rejects. |
| Missing verifier | Omit `code_verifier` in a flow requiring PKCE | Reject. |
| Tampered challenge | Alter challenge in authorization request | Token cannot be exchanged with the original verifier; transaction must not be falsely accepted. |
| Policy-disallowed `plain` | Send `code_challenge_method=plain` when the system requires S256 | Reject. |
| Replayed code | Exchange the same authorization code a second time | Reject; code is single-use. |
| Expired code | Exchange code after its lifetime | Reject. |
| Code from another client | Use code with a different client ID | Reject. |
| Different redirect URI | Exchange code with a URI not matching the transaction | Reject. |
| Intercepted code without verifier | Attacker has the code but lacks the verifier | Cannot exchange the code for tokens. |

### Negative Tests for Callback and OIDC

| Test Case | Action | Expected Result |
|---|---|---|
| Valid state | Callback returns state bound to the transaction | Continue processing. |
| Wrong/missing state | Modify or omit state | Reject callback, do not exchange code. |
| Repeated callback | Resend callback after transaction is consumed | Reject or handle idempotently and safely; do not create a second unintended session. |
| Wrong nonce | ID Token contains a different nonce | RP rejects authentication. |
| Wrong issuer | ID Token has an `iss` different from the transaction issuer | RP rejects. |
| Wrong audience | ID Token does not contain the client ID in `aud` | RP rejects. |
| Invalid signature | ID Token is tampered with or signed by an untrusted key | RP rejects. |
| Expired ID Token | `exp` has passed | RP rejects. |
| Canceled authorization | OP returns `access_denied` or equivalent error | Client does not create an authenticated session. |
| Denied consent | User does not grant permission | Client does not assume scopes were granted. |

### Testing Access Tokens and APIs

- Token with valid audience, issuer, expiration, and scope: API permits per resource policy.
- Token with another API's audience: API rejects.
- ID Token sent to API: API rejects per token profile.
- Access token missing scope: returns appropriate authorization result, typically 403.
- Expired/revoked token: rejects token authentication.
- Valid token with wrong tenant/resource ownership: rejects object access.
- Tokens do not appear in logs, URLs, browser history, or telemetry.

## Testing by Application Type

### Web Application with Backend/BFF

- Backend creates and stores the transaction bound to the browser session.
- Browser receives only the appropriate session cookie; verifier/tokens remain server-side.
- Callback processes only initiated transactions; checks state before exchanging the code.
- BFF authenticates the client if confidential and sends the verifier over the back-channel.
- Session cookie has `Secure`, `HttpOnly`, and `SameSite` per architecture; CSRF protection for state-changing requests.
- After login, rotate the session identifier to mitigate session fixation.

### SPA

- Use Authorization Code + PKCE, without embedding a client secret.
- Transaction state/verifier are stored short-term and bound to the browser context.
- Mitigate XSS via CSP, output encoding, dependency controls, and restricted token storage.
- Do not place tokens in URLs; avoid logging callback query strings.
- Consider a BFF if refresh tokens/access tokens need to stay server-side.

### Mobile/Native App

- Use an external/system browser per RFC 8252 instead of an embedded webview that collects passwords directly.
- Use Authorization Code + PKCE; redirect URI uses registered app links/custom schemes with anti-interception controls.
- Do not embed a client secret in the binary.
- Store tokens/transaction data using OS protections; do not arbitrarily back up private material/tokens.
- Test app switching, callback hijacking, reinstallation, and multiple accounts/devices.

## Observability and Completion Criteria

A complete test should produce evidence for each stage:

| Stage | Safe Evidence to Record |
|---|---|
| Transaction start | Correlation ID, client ID, internal issuer ID, timestamp, PKCE method (`S256`); do not log verifier. |
| Authorization redirect | Configured endpoint/redirect URI ID, response type, scope names per policy; do not log full state/nonce if unnecessary. |
| Callback | Correlation ID, state check result, issuer response check, transaction status; do not log authorization code. |
| Token exchange | Client ID, grant type, result, latency, error code; do not log code/verifier/client secret/token. |
| ID Token validation | Issuer ID, key ID, results of iss/aud/nonce/time checks; do not log raw ID Token. |
| API call | Resource ID, scope decision, HTTP status, and correlation ID; do not log bearer token. |
| Session creation | Pseudonymized `(iss, sub)` identity reference, session rotation outcome, and timestamp. |

Completion criteria:

- Happy path succeeds for the right client/issuer/redirect URI.
- PKCE uses S256 and the verifier is kept confidential and sent at the proper time.
- Callbacks with wrong state do not exchange the code.
- Codes with wrong verifier, expiration, or replay are rejected.
- ID Token is fully verified before creating the RP session.
- Access tokens are sent only to resource servers matching the audience.
- Public clients do not rely on static client secrets.
- Logs/traces contain no codes, verifiers, secrets, or tokens.
- MFA, consent denial, user cancellation, timeout, and session expiry cases are handled in a controlled manner.
- Test suite confirms valid requests are accepted and invalid requests are rejected.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Using PKCE `plain` or a predictable verifier | Someone obtaining the code can derive the verifier | Generate verifier with CSPRNG and use `S256`. |
| Sending verifier in the authorization URL | Leaks PKCE secret via browser/logs | Send only challenge in front-channel; send verifier at Token Endpoint. |
| Reusing the same verifier/state/nonce across transactions | Breaks binding between login attempts | Generate unique, one-time, expiring values. |
| Skipping state check because PKCE is present | Callback injection/CSRF may not be handled properly per transaction | Check state and bind the callback to the browser session. |
| Omitting nonce in OIDC | ID Token could be used in the wrong transaction | Generate and verify nonce. |
| Exchanging the code before checking the callback | Could process a response not belonging to the transaction | Check state, issuer, and transaction before token request. |
| Accepting a code multiple times | Replay/unintended code exchange | Authorization codes are short-lived and single-use; server rejects second use. |
| Using a client secret in a SPA/mobile app | Secret can be extracted | Public clients use PKCE; do not assume secrets in binaries remain confidential. |
| Using an ID Token to call an API | Wrong token type/audience | APIs accept access tokens scoped for the target resource. |
| Only decoding the ID Token | Forged claims could be trusted | Verify signature, issuer, audience, nonce, and expiration. |
| Wildcard redirect URIs or arbitrary `return_to` | Open redirect/code leakage | Exact redirect URI registration; allowlist internal destinations. |
| Logging codes/tokens in access logs | Credential exposure | Redact query/header/body and use correlation IDs. |
| Uncontrolled callback retries | Duplicate sessions or repeated code exchange | Transaction state machine and idempotent consumed handling. |

## End-to-End Example

A web application `app.example` lets users sign in using OP `identity.example` and read orders via `api.example`.

1. The user clicks sign in. The RP generates a random verifier, S256 challenge, state, and nonce; stores the transaction server-side with the browser session.
2. The browser is redirected to the OP with `response_type=code`, `client_id`, `redirect_uri`, `scope=openid profile orders.read`, state, nonce, and PKCE challenge.
3. The OP verifies the client/request and displays login/MFA/consent per policy. The user completes it.
4. The OP redirects back to `/oidc/callback` with code and state.
5. The RP looks up the transaction by state, verifies state/issuer, checks the transaction is unexpired/unused, and retrieves the stored verifier.
6. The backend sends a POST to the Token Endpoint with the code, redirect URI, verifier, and registered client authentication.
7. The OP verifies code, client, redirect URI, and PKCE; returns access token and ID Token.
8. The RP verifies the ID Token signature using the correct issuer's JWKS, checks iss/aud/azp/exp/nonce and policy claims; then creates the session and rotates the session ID.
9. The backend calls `api.example` using the access token. The API checks signature/introspection, issuer, audience, expiry, scope, and permissions on the order.
10. If the callback is resent, the state transaction is already consumed and the code already exchanged, so the client does not unintentionally create a new session.

During testing, the team intentionally alters verifier, state, nonce, issuer, audience, redirect URI, and `kid`; each case must be rejected at the proper layer. The team also confirms no code, verifier, or token appears in browser history, logs, or traces.

## Key Principles to Remember

- Authorization Code Flow sends the browser through the Authorization Endpoint, receives a code at the callback, and exchanges it at the Token Endpoint over the back-channel.
- PKCE uses a per-transaction secret verifier and public challenge; choose `S256`.
- `state` links the callback to the transaction and mitigates CSRF/response injection; `nonce` links the ID Token to the OIDC authentication request.
- Redirect URIs must be registered exactly and used consistently; authorization codes are short-lived and single-use.
- Check state/issuer/transaction before exchanging the code; do not process mismatched callbacks.
- Public clients cannot hold static client secrets; confidential clients authenticate per registration. PKCE should still be used for both types.
- ID Tokens are for the RP and must be verified per OIDC; access tokens are for the Resource Server and must match the audience/API.
- Never replace signature/claim validation with decoding; never log codes, verifiers, secrets, or tokens.
- Test both happy paths and negative paths: verifier mismatch, state/nonce mismatch, code replay, redirect mismatch, wrong issuer/audience, and consent/login failure.
- End-to-end testing must cover the browser, OP, callback, Token Endpoint, RP session, and Resource Server; a UI showing login success is insufficient to prove protocol security.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252.html)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
