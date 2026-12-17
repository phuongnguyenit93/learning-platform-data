# Lifecycle and Storage Location of Each Sensitive Data Type

In OAuth 2.0 and OpenID Connect (OIDC), a single login or authorization flow creates multiple types of data: authorization code, `state`, `nonce`, PKCE verifier, access token, ID token, refresh token, and session cookie. They often appear within the same workflow yet have different purposes, lifetimes, storage locations, and revocation methods.

Properly managing the lifecycle of this data is a core part of IAM security. OAuth 2.0 grants resource access permissions; OIDC adds identity authentication results. Web applications, SPAs, mobile apps, and services must know which data may pass through the browser, which data must remain server-side only, which data should be stored temporarily, and which data must be protected as long-lived credentials.

The overarching principle is **only create, transmit, store, and retain data for as long as needed for its intended purpose**. Not every value in an OAuth/OIDC flow is a token or credential, yet even single-use values such as authorization codes and `state` can pose risks if leaked or altered.

## 1. Looking at All Data in an OAuth/OIDC Transaction

An Authorization Code + PKCE transaction typically involves these components:

- **Client:** the application initiating the login or resource access request.
- **Authorization Server / OpenID Provider (AS/OP):** authenticates the user, handles consent, and issues codes/tokens.
- **Resource Server:** the API receiving access tokens and protecting resources.
- **Browser or user-agent:** carries the user to the AS and back to the client.
- **Session store and secret store:** stores sessions, tokens, or credentials on the trusted side when required by architecture.

During the transaction, the client generates random values to prevent forgery and bind responses to initial requests. The AS issues a code, which the client then exchanges for tokens. The client verifies the ID token to complete login; the access token is used when calling APIs; the refresh token may be used to request new access tokens. The application typically creates its own local session to maintain login state.

```mermaid
sequenceDiagram
    participant B as Browser / User-agent
    participant C as Client
    participant AS as Authorization Server / OP
    participant API as Resource Server
    C->>C: Generate state, nonce, code_verifier
    C->>B: Redirect with state, nonce, code_challenge
    B->>AS: Authorization request
    AS->>B: Login / consent
    B->>AS: Complete authentication
    AS->>B: Redirect with authorization code and state
    B->>C: Callback
    C->>C: Verify state, retrieve code_verifier
    C->>AS: Exchange code + code_verifier
    AS-->>C: ID token, access token, possibly refresh token
    C->>C: Verify ID token, create application session
    C->>API: Send access token
    API->>API: Verify token and permissions
    API-->>C: API result
```

The diagram illustrates that values do not all reside in one place. `state`, `nonce`, code challenge, and authorization code pass through the browser during part of the process; the PKCE verifier is typically kept inside the client; tokens are returned via the token endpoint; session cookies are used to maintain the application session. Exact storage locations depend on whether the client has a backend or runs directly in the browser.

## 2. Classifying Data and Sensitivity Levels

| Data | Purpose | Security Properties | Typical Lifecycle |
|---|---|---|---|
| `client_id` | Identifies a registered application | Typically public information, not a secret | Follows client registration lifecycle |
| `client_secret` / private key / certificate | Authenticates confidential clients | High-value credential; must stay in a trusted environment | Longer-lived than tokens; subject to expiration/rotation/revocation |
| `state` | Binds callback to initiated login request, prevents CSRF/login CSRF | Random value that must be unpredictable and rejected if mismatched | Single transaction, short-lived, deleted after callback |
| `nonce` | Binds ID token to OIDC request | Random value that must be unpredictable and matched | Single authentication transaction, short-lived |
| `code_verifier` | Proves the party exchanging the code holds the PKCE transaction secret | Temporary single-transaction secret | From initiation until code exchange or transaction expiration |
| `code_challenge` | Value derived from verifier, sent in authorization request | Does not need secrecy like verifier; must still bind to the right transaction | Single transaction, lives alongside the authorization code |
| Authorization code | Intermediate code exchanged for tokens | Sensitive single-use, short-lived data | From AS issuance until exchange or expiration |
| Access token | Grants access to resource servers | Access credential; bearer tokens can be used by whoever holds them | Relatively short lifetime; revocable depending on mechanism |
| ID token | Authentication proof for OIDC clients | Contains identity claims; must be protected against exposure or tampering | Used to verify login result; has `exp` |
| Refresh token | Requests new access tokens | High-value credential capable of sustaining long-term access | Longer than access token; requires rotation/revocation per policy |
| Session ID / session cookie | References application login session | Anyone holding a valid value may hijack the session | Follows timeout, logout, and session policy |
| Scope | Describes requested/granted permissions | Not a secret; can reveal permission model | Follows request and token/consent |
| Claims / UserInfo | Information about subject and session | May contain personal or sensitive data | Follows token/response and data retention policy |

Do not lump every value into a single concept of "token." `client_secret` authenticates the client; authorization codes exchange for tokens; access tokens grant API access; ID tokens provide authentication results; refresh tokens obtain new tokens; session cookies maintain application sessions. Each has its own recipient and verification rules.

## 3. Lifecycle of a Login Transaction

### Initiating the Transaction

When a user chooses to log in, the client creates a new transaction and generates random values:

- `state`: binds the callback response to the initial request.
- `nonce`: binds the received ID token to the OIDC authentication request.
- `code_verifier`: random secret used for PKCE.
- `code_challenge`: value derived from the verifier, typically using the `S256` method.

The client needs to store transaction state where it can be retrieved when the callback returns. The transaction should have a short lifetime, be bound to the initiating user's session or context, and be marked as used upon completion. If a user opens multiple login tabs simultaneously, each transaction must have its own identifier and data so verifiers, nonces, or states are never mixed across tabs.

Example client-side transaction data:

```json
{
  "transaction_id": "opaque-random-id",
  "state_hash_or_value": "random-state-value",
  "nonce": "random-nonce-value",
  "code_verifier": "high-entropy-temporary-value",
  "created_at": "2026-12-04T09:00:00Z",
  "expires_at": "2026-12-04T09:05:00Z",
  "used": false
}
```

This is a conceptual structure example. Real values must not be written to logs or shared documentation; exact storage depends on client architecture and data store protection level.

### Redirect and Callback

The client redirects the browser to the authorization endpoint with `client_id`, `redirect_uri`, scope including `openid`, `response_type=code`, `state`, `nonce`, and the PKCE challenge. These values may appear in navigation URLs, so never place secrets, verifiers, access tokens, or refresh tokens in the authorization URL.

When the AS redirects the browser back to the callback, the client must:

1. Identify the pending transaction based on the returned `state`.
2. Compare `state` strictly against the stored value; reject callbacks with missing or mismatched state.
3. Verify the transaction has not expired and has not been used.
4. Handle OAuth errors if present; do not proceed to exchange a code when the AS returns `access_denied` or other errors.
5. Retrieve the authorization code and verifier belonging to that exact transaction.
6. Mark the transaction as consumed or invalidate it immediately upon starting processing to prevent duplicate processing.

Do not trust a callback solely because it arrives at the right URL. An attacker may attempt to send forged callbacks, replay old responses, or inject a code from another transaction. `state`, PKCE, expiration, and concurrency controls together protect this step.

### Exchanging the Authorization Code

The client sends the code to the token endpoint over HTTPS along with `code_verifier`, `redirect_uri`, and required client details. The AS verifies that the code is unexpired, unused, belongs to the right client/redirect URI, and that the PKCE verifier matches the challenge. Confidential clients must also authenticate using their registered method.

If successful, the AS returns an ID token, access token, and possibly a refresh token. The authorization code can no longer be reused. The client should not retain the code longer than necessary; after successful exchange or transaction failure, clear transaction data and avoid logging the code.

### Verifying the ID Token and Creating an Application Session

The client verifies the ID token per OIDC, including signature, issuer (`iss`), audience (`aud`), expiration (`exp`), issued-at (`iat`), and `nonce` if sent. Depending on the flow and request, `azp`, `auth_time`, or related claims must also be checked.

After verification, the application creates its own login session. For web apps with a backend, the backend creates a fresh session ID and sends a protected cookie to the browser. For SPAs or mobile apps, the application maintains login state per its chosen architecture and protects tokens/refresh tokens according to the platform. Creating an application session does not mean the IdP session or API tokens share the same lifetime.

## 4. Lifecycle of Each Data Type

### `state`: Binding Request and Response

`state` is a value created by the client before redirecting. When the callback returns, the client checks `state` to confirm whether the response belongs to a pending request. Values should be randomly generated, unpredictable, unique per transaction, and short-lived.

`state` is not an access token and does not grant API permissions. However, if `state` is predictable or improperly checked, attackers can exploit callbacks to cause CSRF or login CSRF. Storing `state` alongside transaction data server-side fits backend web apps; public clients must store it temporarily and securely within the application context and bind it to the corresponding transaction.

After the callback is processed, delete `state` and transaction data. Do not reuse the same `state` across multiple logins or tabs.

### `nonce`: Binding the ID Token to the Authentication Request

`nonce` is created by the client and sent in the OIDC authorization request. The OP places the `nonce` into the ID token; the client checks whether the returned value matches the initiated transaction. This helps prevent replaying or injecting an old ID token into a new transaction.

The `nonce` must be random, unique per transaction, and accepted only once within that context. It must be kept until the ID token is verified and then deleted. `nonce` does not replace `state`: `state` validates the authorization response at callback, whereas `nonce` validates the ID token.

### PKCE Verifier and Challenge

`code_verifier` is a high-entropy random string generated by the client. The client computes `code_challenge` from the verifier, typically using `S256`, and sends the challenge in the authorization request. When exchanging the code, the client sends the verifier to the token endpoint for the AS to compare.

The verifier is a temporary single-transaction secret; the challenge does not need to be kept secret like the verifier. The verifier must exist from request creation until code exchange, and then be deleted. If the transaction expires or is canceled, the verifier must be discarded. Never put the verifier in URLs, analytics, or logs. In backend clients, store the verifier with the transaction server-side; in public clients, keep it in suitable temporary storage and prevent unrelated scripts from accessing it.

PKCE protects the code from being exchanged by a party that only obtained the code without the verifier. It does not replace `state` verification, `nonce` verification, client authentication, or protecting tokens after receipt.

### Authorization Code

An authorization code is issued by the AS after the user authenticates and/or approves the request. The code is passed through the callback and used to exchange for tokens at the token endpoint. Codes typically:

- Have a short lifetime.
- Are single-use; the AS rejects already-used or expired codes.
- Are bound to the registered client ID and redirect URI.
- Are bound to the PKCE challenge if the client uses PKCE.
- Must not be sent to resource servers or used as bearer tokens.

Codes can appear in callback query strings. Therefore, restrict URL logging, avoid third-party resources on the callback page, apply an appropriate `Referrer-Policy`, and redirect the user to a clean URL after processing. HTTPS protects transit, but does not stop codes from appearing in browser history or application logs if full URLs are recorded.

### Access Token

An access token is a credential allowing the client to access resource servers within the scopes and audience granted by the AS. The client typically sends the token in a header:

```http
Authorization: Bearer <access_token>
```

With bearer tokens, whichever party possesses the token can use it until it expires or is invalidated by system mechanisms. Therefore:

- Keep tokens in memory or secure storage appropriate to the architecture.
- Never put tokens into URLs, query strings, logs, crash reports, or analytics tools.
- Send tokens only to APIs with matching audiences over HTTPS.
- Do not share tokens across applications or tenants outside design boundaries.
- Use short-lived access tokens per policy and limit scopes.

Access tokens can be opaque tokens or JWTs. If JWTs are verified locally, the resource server checks signature, issuer, audience, expiration, and permissions. Revoking a refresh token does not necessarily invalidate existing JWT access tokens immediately; APIs may continue accepting them until `exp` unless introspection, denylists, or another state check exists.

### ID Token

An ID token is a JWT issued by an OpenID Provider for an OIDC client to verify authentication results. It typically contains `iss`, `sub`, `aud`, `exp`, `iat`, and may contain `nonce`, `auth_time`, `acr`, `amr`, or profile claims.

The ID token is intended for the client with the matching `client_id`. The client must verify the signature and claims per OIDC before using it to create a session or identify a subject. Do not send ID tokens to APIs as access tokens; APIs require access tokens issued for the API's audience.

ID tokens may contain personal data such as name or email. Store only truly needed claims, restrict access, and enforce data retention policies. Do not assume email is an immutable identifier; account linking should rely on the issuer and subject pair `(iss, sub)` per system policy.

### Refresh Token

A refresh token enables the client to request new access tokens without prompting the user to re-authenticate immediately. It can live longer than an access token and is therefore a high-value credential. Refresh tokens are sent only to the AS's token endpoint; never send them to resource APIs.

Managing refresh tokens requires:

- Receiving and storing them only when permitted by client type, grant, and policy.
- Protecting them server-side or in platform secure storage; avoiding places readable by arbitrary JavaScript.
- Using rotation when supported by the AS: on each refresh, the old token is invalidated and a new token is issued.
- Detecting reuse of a replaced refresh token; revoking the token family and requiring re-login as appropriate.
- Bounding lifetime, scopes, client, and usage context.
- Revoking on logout, client compromise, lost device, or consent withdrawal per policy.

Not every provider exhibits identical rotation or token revocation behavior. Clients must understand the exact provider policy and handle refresh failures without infinite retry loops.

### Session ID and Session Cookie

After successful authentication, web apps typically generate a random session ID and send it in a cookie. The cookie usually holds only an opaque identifier; session data lives in a server-side session store. Whoever holds a valid session ID can be treated as an authenticated session, so a session ID is also a credential.

Session cookies should use `Secure`, `HttpOnly`, and appropriate `SameSite` attributes. Rotate the session ID after login, re-authentication, or privilege elevation to prevent session fixation. Enforce idle timeouts, absolute timeouts, server-side revocation, and cookie deletion on logout. Because cookies are sent automatically by browsers, CSRF defenses are still required; `HttpOnly` reduces JavaScript's ability to read cookies, though it does not eliminate malicious scripts acting within the session.

The application session, the IdP session, and access/refresh token lifecycles are distinct states. Deleting the application cookie does not automatically end the SSO session at the IdP; revoking a refresh token also does not automatically clear session cookies across every application.

### Client Secrets, Private Keys, and Certificates

Confidential clients may use `client_secret`, `private_key_jwt`, or mTLS per AS configuration. These credentials typically live longer than authorization codes and must be stored in a secret manager or key store. They must never be sent to browsers, embedded in SPAs, or bundled inside mobile packages.

Client credentials need an owner, usage scope, lifetime, rotation workflow, and revocation process. If compromised, they must be rotated/revoked at the AS, and tokens issued during the exposure window must be assessed. Removing a secret from a file or repository does not invalidate the old secret.

### Scopes and Claims

Scopes describe permissions requested or granted to a client; scopes are not secrets. However, scope lists can reveal system functionality and privileges, so unnecessary exposure in public logs should still be avoided. Scopes should be minimal, and APIs must check permissions on specific resources.

Claims are data about a subject, client, or session. Claims may contain personal information and should not be retained longer than needed for business purposes. An access token may carry scopes/claims, yet one should not assume every provider uses the same format or claim names.

## 5. Where Does Data Live in Each Architecture?

Storage locations must be based on control over the execution environment. Backend web apps can keep tokens server-side; SPAs running in browsers have no absolute secret storage; mobile apps have OS-protected storage; background services can use secret managers or workload identities.

### Web App with Backend

In a backend web app, the backend is typically a confidential client. The browser holds only a session cookie; the backend stores OAuth transaction state, tokens, and client credentials server-side.

| Data | Appropriate Storage Location | Notes |
|---|---|---|
| `state`, `nonce`, PKCE verifier | Server-side transaction/session store, bound to browser and transaction | Short TTL; delete after callback or timeout |
| Authorization code | Processed temporarily only at callback/backend | Exchange immediately; do not log or persist long-term |
| Access token | Server-side memory or token store, encrypted if persisted | Accessible only to backends/services that need it |
| Refresh token | Server-side token store or controlled secret/token store | Encrypted, access-restricted, rotated, and revocable |
| Client secret/private key | Secret manager or HSM/key store | Never sent down to the browser |
| Session ID | Browser cookie; session data in server-side session store | `Secure`, `HttpOnly`, `SameSite` cookie; rotate ID |
| ID token/claims | Verified at backend; store only needed claims | Avoid storing the entire token unnecessarily |

The Backend for Frontend (BFF) pattern keeps access tokens and refresh tokens server-side; the browser calls the BFF using a session cookie. BFF reduces token exposure in JavaScript, yet still requires CSRF protection, XSS protection, and per-request authorization checks.

### Single-Page Application (SPA)

An SPA is a public client because JavaScript code executes in the browser. There is no reliable way to hide a client secret in bundles, source maps, frontend configs, or environment variables baked in at build time.

If an SPA calls APIs directly:

- Use Authorization Code + PKCE; do not embed client secrets.
- Keep `state`, `nonce`, and verifier temporarily per transaction; delete after callback.
- Minimize how long access tokens reside in memory and send them only to APIs with matching audiences.
- Avoid storing access tokens or refresh tokens in `localStorage` when safer options exist; same-origin JavaScript can read them if XSS occurs.
- If forced to use persistent browser storage, clearly evaluate XSS risks, origin access, and retention duration; do not treat encryption with a key available in JavaScript as real protection.
- Use CSP, output encoding, dependency hygiene, and minimize third-party scripts to mitigate XSS.

An SPA can keep access tokens in memory, though tokens may be lost on page reload and require appropriate login/refresh workflows. Holding refresh tokens in the browser increases impact if stolen; follow provider guidance and consider a BFF.

### Mobile Application

Mobile apps are also public clients. Use the system browser or a user-agent compliant with platform guidance, Authorization Code + PKCE, and verified redirect URIs. Do not embed client secrets in installation packages.

- Keep `state`, `nonce`, and PKCE verifier in temporary transaction storage; delete upon completion or cancellation.
- Keep access tokens in memory when feasible; avoid writing them to logs, clipboard, or plain files.
- If refresh tokens must be persisted, use OS secure storage such as Keychain/Keystore or equivalent mechanisms with appropriate access controls.
- Guard against insecure backups, rooted/jailbroken devices, and data extraction if a device is lost.
- Upon logout or suspected device loss, delete local tokens and revoke tokens/sessions server-side if supported by the provider.

### Background Services and Machine-to-Machine

Background services typically use Client Credentials or workload identity mechanisms. Client authentication credentials are retrieved from a secret manager, HSM, or workload identity system; do not hardcode them in source code, images, or shared config files.

Access tokens can be kept in memory or short-lived caches bound to audience/scope; refresh tokens are generally unnecessary for Client Credentials because the service can obtain new tokens by re-authenticating the client. If a provider enforces another policy, follow the registered contract. Services must not share token caches across workloads with differing permissions.

## 6. Transmission Channels and Common Leak Locations

### URLs and Browser History

Authorization requests and callbacks commonly use URLs. Consequently, parameters such as `state`, `nonce`, `code_challenge`, and authorization codes may appear in browser history, proxy logs, web access logs, or analytics tools if misconfigured. Never place access tokens, refresh tokens, client secrets, or PKCE verifiers in URLs.

On the callback page, restrict loading third-party scripts, pixels, images, or external content before processing the code. Configure an appropriate `Referrer-Policy`, exclude query strings from analytics, and redirect the user to a clean URL after completing the callback when architecture permits.

### HTTP Headers and Body

Access tokens are commonly sent in the `Authorization` header. Client credentials may be sent per the token endpoint's authentication method; refresh tokens are sent in the token request body. These requests/responses require HTTPS and must not be logged in full.

Do not send bearer tokens via query parameters. URLs are frequently recorded in browser history, reverse proxies, telemetry, and referrers. If an API is forced to support a special transport method, evaluate the risks and follow relevant standards; default to the `Authorization` header.

### Logs, Telemetry, and Crash Reports

Observability systems often collect URLs, headers, bodies, exceptions, traces, and user data. Configure redaction for `Authorization`, `Cookie`, `Set-Cookie`, `client_secret`, `code`, `code_verifier`, `access_token`, `id_token`, `refresh_token`, and similar sensitive fields. Client IDs, correlation IDs, error statuses, and endpoint types can be logged for troubleshooting without recording secret values.

### Memory, Temporary Files, and Backups

In-memory data can surface in core dumps, heap dumps, or crash reports. Temporary files, disk caches, snapshots, and backups may retain tokens longer than intended. Restrict read permissions, encrypt persisted data, set TTLs, delete data at end of lifecycle, and review backup/retention policies.

## 7. Expiration, Renewal, and Revocation

Sensitive data items have distinct lifecycles. The table below outlines common handling; actual lifetimes must follow AS configuration, client design, and organizational policy.

| Data | Lifetime | How Lifecycle Ends |
|---|---|---|
| `state`, `nonce`, verifier | Single transaction, typically minutes | Deleted after callback success/failure or transaction expiration |
| Authorization code | Short, single-use | AS marks as used or expired; client deletes temporary copy |
| Access token | Typically shorter than refresh token | `exp` reached; may be revocable or status-checked depending on token type |
| ID token | Per `exp` in token | Expires; client does not use it as an access token |
| Refresh token | May be longer than access token | Rotation, expiration, revocation, logout, or risk policy |
| Session cookie/ID | Per idle timeout and absolute timeout | Delete cookie and invalidate server-side session |
| Client secret/key/certificate | Per credential policy | Rotation, revocation, or key/certificate destruction |
| Claims/UserInfo | Per business purpose | Deleted or anonymized per data retention policy |

### Expiration Is Not Revocation

Expiration is the timestamp after which data is no longer valid as specified. Revocation is an active step to invalidate it before expiration. A locally verified JWT access token may remain valid until `exp` after a refresh token is revoked. If rapid revocation is required, systems can use opaque tokens with introspection, denylists, token versions, or an appropriate state-checking mechanism.

### Refresh Token Rotation

When the AS supports rotation, each time a refresh token is used, the client receives a new refresh token and the old one is invalidated. If the old token is reused, the AS can treat it as a sign the token was copied and revoke the entire token family. The client must save the new token atomically to prevent concurrent requests from using the old token.

If multiple tabs or instances refresh concurrently, a race condition can occur: one request exchanges the token successfully while another uses the old token and triggers reuse detection. Synchronize refresh operations per session/token family, update the latest token safely, and handle errors requiring re-authentication.

### Logout and Revocation

Logout can involve multiple actions: clearing the local session, deleting cookies, ending the IdP session, revoking refresh tokens, and handling issued access tokens. These actions do not synchronize automatically. Applications must explicitly define logout scope and execute endpoints/mechanisms supported by the provider.

## 8. Risks by Data Type

| Risk | Data Potentially Affected | Mitigations |
|---|---|---|
| Authorization code interception | Authorization code | PKCE, HTTPS, short-lived/single-use codes, exact redirect URI |
| CSRF/login CSRF | State, callback, application session | Random state, transaction binding, and appropriate cookies |
| ID token replay | ID token, nonce | Verify nonce, issuer, audience, expiration, and signature |
| Token theft | Access token, refresh token, session ID | Secure storage, HTTPS, shorter lifetimes, rotation/revocation |
| XSS | Tokens and session data accessible to JavaScript | CSP, output encoding, minimizing token access, considering BFF |
| Session fixation | Session ID | Rotate session ID after login/privilege elevation, timeouts, server-side revocation |
| Token substitution/confusion | ID token and access token | Verify token type, audience, issuer, and usage context |
| Secret leakage | Client secret, private key, certificate | Secret manager/HSM, secret scanning, audits, emergency rotation |
| Log/URL leakage | Code, token, cookie, verifier | Redaction, keep tokens out of URLs, clean callbacks and logs |
| Refresh token reuse | Refresh token family | Rotation, reuse detection, family revocation, and re-authentication |

A token with a valid signature can still be stolen. A valid session cookie can still be used from another device if leaked. Therefore, cryptographic verification must go hand in hand with protecting storage, transit, access controls, and session behavior.

## 9. Responding When Sensitive Data Is Leaked

When sensitive data leakage is suspected, identify the exact data type before revoking. Response actions for a `client_secret` differ from those for an access token, refresh token, or session ID.

1. **Classify:** determine data type, client, user, issuer, audience, scope, issuance time, and leak source.
2. **Contain:** restrict access to compromised logs, files, devices, or workloads; block further exposure paths.
3. **Revoke:** revoke refresh tokens/token families, invalidate sessions, rotate client credentials, or handle keys/certificates according to incident type.
4. **Assess access tokens:** review issued tokens and whether APIs may still accept them until expiration; use introspection/denylists if supported by the system.
5. **Investigate:** review token issuance, API access, secret manager audits, session events, and configuration changes.
6. **Recover:** issue new credentials, re-login, or reissue tokens through a trusted workflow; confirm old data is no longer accepted.
7. **Prevent recurrence:** fix storage locations, access permissions, log redaction, TTLs, rotation, and alerting.

For example, if an access token leaks, revoking the refresh token does not necessarily invalidate that access token immediately. If a refresh token leaks, revoke the token or token family and evaluate access tokens issued from it. If a session cookie leaks, invalidate the server-side session and rotate the session ID; clearing the cookie on the user's browser alone does not invalidate the attacker's copy.

## 10. Consolidated Example: Learner Logging Into a Learning Portal

A learner opens a learning portal using an organizational account:

1. The portal generates `state`, `nonce`, PKCE verifier, and challenge; the backend stores the transaction with a short TTL.
2. The browser is redirected to the IdP with the authorization request. The URL contains only necessary parameters, never secrets or tokens.
3. The IdP authenticates the user and redirects the browser back to the callback with an authorization code and `state`.
4. The backend matches `state`, retrieves the verifier, and exchanges the code at the token endpoint.
5. The backend verifies the ID token, specifically `iss`, `aud`, `exp`, signature, and `nonce`; then it deletes transaction data.
6. The backend creates a new session ID, stores the session server-side, and sends an appropriate `Secure`, `HttpOnly`, `SameSite` cookie to the browser.
7. When the learner opens the course list, the backend uses an access token with the matching audience and scope to call the API.
8. When the access token expires, the backend uses the refresh token if issued; the new token is stored safely and the old token is handled per rotation policy.
9. Upon logout, the backend invalidates the local session, clears the cookie, and performs related revocation/logout per provider policy.

In this example, the browser only needs to hold the session cookie. The backend manages OAuth transactions, tokens, and credentials. If the application were built as an SPA or mobile app, storage locations for state, verifier, and tokens would differ, yet the principles of short lifetimes, least privilege, and deleting data after use remain unchanged.

## 11. Design Principles and Implementation Verification

- Clearly classify identity data, transaction data, credentials, tokens, and session identifiers.
- Every transaction has its own `state`, `nonce`, and PKCE verifier; enforce TTLs and delete upon completion.
- Authorization codes must be exchanged once, within a short timeframe, matching client/redirect URI and PKCE.
- Access tokens are sent only to APIs with matching audiences; never use ID tokens in place of access tokens.
- ID tokens are verified only by OIDC clients; check signature, issuer, audience, expiration, and `nonce`.
- Refresh tokens are protected as high-value credentials; prefer rotation and handle reuse.
- Session IDs are rotated after login/privilege elevation; cookies have appropriate `Secure`, `HttpOnly`, and `SameSite` flags.
- Client secrets/private keys reside only in confidential clients and secret management systems; never embed them in SPAs/mobile apps.
- Do not store tokens, codes, verifiers, cookies, or secrets in URLs, logs, analytics, crash reports, or tickets.
- Set separate lifetimes and revocation workflows for IdP sessions, application sessions, access tokens, refresh tokens, and client credentials.
- Test behavior for logout, concurrent refresh, provider errors, leaked tokens, and lost devices.
- Explicitly define which data is backed up, encrypted, retained, and deleted per retention policy.

## 12. Recommended Standards References

- **OAuth 2.0 – RFC 6749:** roles, authorization code, access token, and refresh token.
- **Proof Key for Code Exchange – RFC 7636:** lifecycle and usage of PKCE verifier/challenge.
- **OpenID Connect Core 1.0:** ID tokens, nonce, claims, and authentication result verification.
- **OAuth 2.0 Token Revocation – RFC 7009:** revoking tokens.
- **OAuth 2.0 Token Introspection – RFC 7662:** checking token status at the authorization server.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for protecting codes, tokens, redirects, and refresh tokens.
- **OAuth 2.0 for Native Apps – RFC 8252:** applying OAuth to mobile/native applications.

Token lifetimes, storage methods, and revocation capabilities depend on the provider, client type, and application architecture. Before deployment, test actual AS behavior, assign ownership for each data type, and test normal flows as well as error scenarios, logout, concurrent refresh, and credential leakage.
