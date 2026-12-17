# Handling Expired Codes, Used Codes, and Duplicate Requests

In the Authorization Code Flow, the authorization server issues an **authorization code** after the user completes authentication and approves the request. The client sends the code to the token endpoint to exchange it for an access token and, when using OpenID Connect (OIDC), an ID token. An authorization code is temporary, short-lived, and may be exchanged only **once**. Consequently, expired codes, already-used codes, or duplicate callbacks must be handled as normal scenarios in the login lifecycle.

These scenarios easily arise when users reload the callback page, click the login button multiple times, open multiple tabs, mobile apps re-deliver deep links, networks time out, or clients automatically retry HTTP requests. If a client resubmits a code that was already successfully exchanged, the token endpoint must reject the subsequent attempt. Depending on the implementation and capabilities of the authorization server, detecting code reuse may also trigger revocation of tokens previously issued from that code. Thus, blind retries can break the very login session that was just created.

This lesson belongs to the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module and focuses on secure Authorization Code handling for web, SPA, mobile, and service applications. The principles apply at the protocol and architecture level, independent of programming language or framework.

## Authorization Codes Are Short-Lived and Single-Use

An authorization code is a credential used to complete an authorization transaction. It is usually delivered to `redirect_uri` through the browser, after which the client sends the code with binding metadata to the token endpoint. A code is not an access token and must not be used to call APIs.

Per OAuth 2.0 (RFC 6749), an authorization code must expire shortly after issuance. The specification recommends a maximum lifetime of 10 minutes. Actual lifetimes are determined by the authorization server and may be shorter. Clients must not assume all providers use the same minute count or compute expiration using local clocks; the server is the authority deciding whether a code remains valid.

Codes must also be bound to the requesting client. During code exchange, the authorization server checks which `client_id` the code was issued to, whether `redirect_uri` matches the initial request, and other protective constraints. With PKCE, the server also checks `code_verifier` against the `code_challenge` received in the authorization request. For confidential clients, the server authenticates the client per its registered method.

| Property | Operational Meaning |
| --- | --- |
| Short lifetime | Reduces the window during which an exposed code can be exploited. The server sets the lifetime and validates it on exchange. |
| Single-use | Once a code has been successfully exchanged, any subsequent exchange attempt must be rejected. |
| Bound to client | A code cannot be arbitrarily redeemed by another client. |
| Bound to redirect URI | If redirect URI was sent in the initial request, the client must pass the exact same value on exchange per OAuth rules. |
| Bound to PKCE | The client must prove possession of the matching `code_verifier`, reducing the risk of intercepted codes being used by another party. |
| Transmitted over TLS | Authorization request, callback, and token exchange must be protected with HTTPS/TLS. |

## Code Exchange Flow and Transaction Lifecycle States

An authorization code should be treated as a stateful transaction. On the authorization server side, a code may transition from `ISSUED` to `REDEEMED` or `EXPIRED`. On the client side, a transaction may transition from awaiting callback to exchanging the code, completed, or failed.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization server
    U->>C: Start login
    C->>C: Generate state, nonce, and PKCE verifier
    C->>AS: Authorization request
    AS->>U: Authenticate and process consent
    U->>AS: Complete
    AS-->>C: Callback with code and state
    C->>C: Verify state, identify transaction
    C->>AS: Token request with code and code_verifier
    AS->>AS: Validate client, redirect URI, PKCE, expiration, and code status
    AS-->>C: Token response or error
    C->>C: Persist outcome once and create session
```

Client-side state can be modeled as follows:

| State | Meaning | Appropriate Action |
| --- | --- | --- |
| `PENDING` | Authorization request created; awaiting callback. | Accept callbacks with matching `state` and an unused transaction. |
| `CALLBACK_RECEIVED` | Callback received and `state` verified. | Record the code for that transaction; do not treat duplicate callbacks as new transactions. |
| `EXCHANGING` | One process/worker is currently sending the token request. | Block other callbacks or concurrent workers from exchanging the same code. |
| `COMPLETED` | Valid token response received and session handling completed. | Duplicate callbacks simply route the user to the completed state; never resend the code. |
| `FAILED` | Transaction could not complete. | Classify the error, purge temporary data, and start a fresh transaction when needed. |
| `EXPIRED` | Transaction or code exceeded its lifetime. | Do not reuse the code; initiate a new authorization request. |

These state names are only a suggested implementation model. OAuth does not mandate exact client-side state names. What matters is that each transaction has a unique identifier, at most one worker exchanges the code, and a completed outcome is not re-executed if a callback arrives again.

## Expired Codes: Detection and Recovery

A code can expire when a callback is delayed, the app is suspended, the device loses connectivity, the user navigates back to an old page, or the client processes callbacks too slowly. Authorization servers typically return `invalid_grant` when a code is no longer valid. However, `invalid_grant` covers multiple causes such as expired codes, already-used codes, invalid codes, redirect URI mismatches, or unmet grant conditions. Clients should not assume this error has only a single cause.

Safe recovery process:

1. Verify the callback belongs to the current transaction via `state` and that the transaction is not already marked completed.
2. Send the token request once with the code, matching `redirect_uri`, and corresponding `code_verifier`; confidential clients authenticate per their registered method.
3. If the token endpoint returns `invalid_grant`, mark the transaction failed or expired. Do not resend the same code in a loop.
4. Delete the code, verifier, and temporary transaction data once no longer needed; never write them to logs.
5. If the user still wishes to sign in, initiate a fresh authorization request with a new `state`, `nonce`, and `code_verifier`. The authorization server will issue a new code after authentication/consent completes.

There is no need to expose technical details such as "authorization code expired" when the client cannot determine the exact cause with certainty. A user-friendly notice might say "Your sign-in session has expired. Please try signing in again." Internal logs can record the standard error category, issuer, client, and correlation ID without logging code or token values.

Clients should not decide locally that a code has expired based on callback arrival time or device clocks. The code is an opaque value whose validity belongs to the authorization server. If the system needs a client-side transaction time limit, use a dedicated TTL for transaction state; that TTL does not replace the server-enforced code lifetime.

## Used Codes: Preventing Replay and Handling Stale Callbacks

An authorization code may be exchanged successfully only once. If the client sends the same code a second time, the token endpoint must reject the request. According to RFC 6749, if an authorization code is used more than once, the authorization server must deny the request and should revoke, when possible, any tokens previously issued based on that code. This rule helps detect replay, yet it also means an accidental retry can invalidate the very first token response.

Common reasons a code gets resubmitted:

- The user refreshes the callback page after signing in.
- The user presses Back then Forward, or reopens the callback URL from browser history.
- The browser fires the callback twice due to double clicks, duplicate tabs, or abnormal navigation.
- An SPA attaches multiple handlers to the same event and both process the callback.
- A mobile app receives a deep link or universal link again due to repeated OS delivery.
- Two backend workers/processes receive the same callback or process the same transaction concurrently.
- A client or proxy automatically retries the POST to the token endpoint after a timeout.

Clients must detect duplicate callbacks by transaction, not merely by checking whether the URL has a `code` parameter. Once a transaction reaches `COMPLETED`, subsequent callbacks must not trigger another token exchange. The app can route the user to the authenticated destination or show the completed state.

On the authorization server side, marking a code used must be atomic. Two concurrent token requests for the same code must never both pass validation. One request must win and transition the code to redeemed; the other must be rejected. Reading status and updating later as two separate operations creates a race condition allowing multiple exchanges.

## Duplicate Requests and Ambiguous Timeouts

The hardest edge case occurs when the client sends a token request and receives no response. The request might never have reached the authorization server; alternatively, the server may have exchanged the code and issued tokens, but the response was lost in transit or the client disconnected before saving the result.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Token endpoint
    C->>AS: POST /token with authorization code
    AS->>AS: Exchange code and issue tokens
    AS--xC: Token response lost / timeout
    Note over C,AS: Client does not know whether server processed it
    C->>AS: Retry same code
    AS-->>C: invalid_grant because code was already used
```

The client cannot infer that a timeout means the server never processed the request. OAuth 2.0 does not guarantee general idempotency at the token endpoint for authorization code exchanges. Consequently, clients should not automatically retry the same code under generic HTTP retry policies.

Safe handling approach:

1. Configure sensible timeouts and cap token request attempts per transaction to one.
2. Disable automatic retries on code-exchange POST requests in HTTP clients, gateways, or service meshes where retries could resend the same body on ambiguous outcomes.
3. Only if it can be proven the request never left the client may transport-level handling proceed according to verified transport state. If unproven, treat the outcome as unknown and do not blindly resend the code.
4. Mark the transaction `OUTCOME_UNKNOWN` or equivalent to prevent duplicate callbacks from attempting another exchange.
5. Initiate a new authorization flow when the first token response cannot be confirmed. A fresh code, state, nonce, and PKCE verifier provide a clean transaction.
6. Upon receiving a successful token response, persist the result and mark the transaction completed in a consistent durable step before navigating to the application page.

In some systems, backends store the token response and transaction state in the same secure datastore to shrink the failure window between receiving tokens and establishing a session. Even so, never store access or refresh tokens unprotected, never log sensitive responses, and never assume tokens can be recovered from an already-exchanged authorization code.

## Preventing Multiple Processes from Exchanging the Same Code

On the client side, duplicate callback protection must work across tabs, processes, and concurrent requests. A boolean flag in a single page's memory is insufficient when an application runs across multiple instances or multiple workers.

Common safeguards:

- **Unique transaction IDs:** every authorization request gets an unpredictable `state` and its own transaction record. Never share one static state across logins.
- **One-time consumption at callback:** once `state` is verified, the client atomically transitions the transaction out of pending state. A second callback for the same transaction cannot proceed.
- **Distributed lock or compare-and-set:** in multi-instance backends, use conditional updates so only one instance transitions the transaction from `CALLBACK_RECEIVED` to `EXCHANGING`.
- **Idempotent internal outcome handling:** if a transaction is already `COMPLETED`, navigation or status rendering can safely repeat without running a new token exchange.
- **No network-layer retries:** configure HTTP libraries, gateways, and proxies to avoid automatically retrying token requests containing an authorization code body.
- **Browser/device transaction binding:** store state and PKCE verifiers in a context matched to the transaction; never let a callback from an unrelated tab consume another transaction's verifier or state.

For SPAs, prevent two callback handlers from simultaneously reading and exchanging a code. For mobile apps, deduplicate deep links by transaction and validate state before calling the token endpoint. For backends, transaction stores must use atomic operations or timed locks rather than in-process session variables alone.

## Roles of state, nonce, and PKCE When Handling Codes

These three mechanisms address related but distinct risks:

| Mechanism | Purpose | What It Does Not Replace |
| --- | --- | --- |
| `state` | Correlates the callback with the initiated authorization request, helping prevent CSRF and transaction confusion. | Does not prove the code has not been used and does not replace PKCE. |
| `nonce` | Binds the ID token to a specific OIDC request, helping detect replayed or misbound tokens. | Does not lock authorization code exchange at the token endpoint. |
| PKCE | Binds the authorization code to the client-generated `code_verifier`, reducing the risk of a code thief exchanging it for tokens. | Does not prevent the client itself from sending the same code twice or callback handlers from running repeatedly. |

With PKCE, the client creates a strong random `code_verifier`, computes `code_challenge` via SHA-256 (`S256`), and sends the challenge in the authorization request. During code exchange, the client sends the verifier; the authorization server checks that it matches the challenge. The verifier must remain bound to the transaction, never shared across logins, and never logged.

`state` must be checked before handling the code. Even if a callback carries `error` instead of `code`, the client must still verify state to confirm the response belongs to an initiated transaction. With OIDC, the client verifies `nonce` inside the ID token after receiving the token response. Passing state/nonce/PKCE checks does not turn an authorization code into a reusable code.

## Token Endpoint Errors and Classification

The token endpoint normally returns OAuth errors in JSON format. Common errors:

| Error | General Meaning | Client Handling |
| --- | --- | --- |
| `invalid_grant` | Grant or authorization code is invalid, expired, already used, or fails conditions. | Do not retry the same code endlessly; inspect transaction state and start a fresh flow when needed. |
| `invalid_client` | Client authentication failed or client is invalid. | Check client authentication, credentials, and registration configuration; do not mechanically force the user to log in again. |
| `unauthorized_client` | Client is not allowed to use the requested grant type. | Verify client registration and enabled grants. |
| `invalid_request` | Missing parameter, duplicate parameter, or malformed request. | Verify token request formatting and redirect URI/PKCE configuration. |
| `unsupported_grant_type` | Token endpoint does not support the submitted grant type. | Check `grant_type` and provider capabilities. |

Not all providers return details distinguishing an expired code from an already-used code. This helps avoid leaking sensitive information. Clients should handle `invalid_grant` safely, record a correlation ID, and rely on extra details only when explicitly documented by the provider.

When a resource server returns an error for an access token, that operates at a different layer. Do not confuse a token-exchange `invalid_grant` error with an API `401` or `403` error. Once a token response succeeds and the access token later expires, the client handles refresh tokens or starts a new authorization flow per policy; never revert to reusing the old authorization code.

## Protecting the Authorization Code in the Callback

Authorization codes commonly appear in the query string of callback URLs. Though short-lived and single-use, codes remain credentials requiring protection.

- Use only HTTPS for production redirect URIs; never accept arbitrary callback URLs or overly broad wildcards.
- Never write callback query strings containing `code` and `state` into access logs, analytics, crash reports, or telemetry.
- Callback pages should be minimal and avoid loading third-party scripts, images, or resources before code processing finishes.
- Apply an appropriate `Referrer-Policy: no-referrer` and prevent callback URLs from being shared via external links or content.
- Once callback parameters are read and processed, redirect to a clean URL leaving no `code`/`state` in the address bar or current history where the platform permits.
- Keep codes and verifiers in memory or protected transaction storage only as long as needed; delete them upon completion or failure.
- Never send codes to business APIs; codes are sent only to the token endpoint of the proper issuer.

If a callback URL is reopened from history, the client must recognize the transaction as already used or expired. Never rely on a user seeing a code in the address bar as evidence that the code is still valid.

## Differences by Application Type

| Application Type | Common Duplication Scenarios | Appropriate Protections |
| --- | --- | --- |
| **Web with backend** | User refreshes callback; reverse proxy forwards duplicate requests; multiple backend instances handle the same session. | Store transactions server-side; use atomic updates/locks; disable token exchange retries; redirect to a clean URL after completion. |
| **SPA** | Multiple callback handlers, page reload, router re-processing URL, or multiple tabs sharing state. | Use Authorization Code + PKCE; bind transaction state per tab/transaction; ensure only one handler consumes state; clean URL query after handling. |
| **Native mobile app** | OS re-delivers deep links, app resumes from background, or two callback instances run. | Use system browser, PKCE, claimed HTTPS links/app links where appropriate; deduplicate by transaction and store state securely. |
| **Intermediate service/backend** | Queue redelivery, worker retry, gateway retry, or timeout after token endpoint processed the request. | Mark transaction once before sending; disable blind retries; use `OUTCOME_UNKNOWN` state and start a fresh flow when outcome is unknown. |

Public clients like SPAs and mobile apps cannot hold a shared client secret. PKCE is the essential code-binding mechanism for these clients. Confidential clients should still use PKCE; client authentication adds one protective layer without eliminating duplicate callback or code replay risks.

## Practical Scenario: Callback Reloaded After Sign-In

An employee signs into an order management portal. The browser redirects to `https://app.example.com/callback?code=...&state=...`. The client checks state, sends the code and verifier to the token endpoint, and receives a successful token response. The client saves the session and navigates to the orders page.

Later, the user hits Reload while the browser still shows the callback URL because the app failed to clear the query string. If the callback handler runs again and submits the same code, the authorization server rejects it because the code was already exchanged. If the server detects code reuse, it may revoke the previously issued tokens per the mechanism described in RFC 6749.

The proper design is for the client to mark the transaction completed before redirecting, strip callback parameters from the URL, and when an old callback reappears, simply direct the user to the established session or initiate a fresh login if the session is no longer valid. The client must never resend the old code.

## Practical Scenario: Timeout During Code Exchange

A mobile app sends a token request over a cellular network. The authorization server processes the code and issues tokens, but the response never reaches the device due to dropped connectivity. The app does not know whether the code was exchanged.

If the app retries the same code, the token endpoint may return `invalid_grant`; depending on replay detection, tokens issued on the first attempt may be revoked. The app should mark the transaction outcome as unknown, disable automatic retries, and initiate a new authorization request via the system browser with a fresh state, nonce, and verifier. The user may re-authenticate or the provider may leverage an existing SSO session to finish faster.

## Testing Matrix

When testing the Authorization Code Flow, verify at least the following cases:

| Case | Expected Outcome |
| --- | --- |
| Valid code exchanged the first time | Token endpoint returns tokens per granted scopes; client verifies ID token if using OIDC. |
| Expired code | Token endpoint rejects; client does not retry the code and starts a fresh flow if needed. |
| Already-exchanged code resubmitted | Second attempt is rejected; client does not create a new session from the duplicate callback. |
| Two concurrent requests exchange the same code | At most one request succeeds; the other is rejected. |
| Mismatched or nonexistent `state` | Client rejects callback and does not send code to token endpoint. |
| Wrong `code_verifier` | Authorization server rejects the code exchange. |
| Mismatched `redirect_uri` | Authorization server rejects the token request per OAuth rules. |
| Token request times out with unknown outcome | Client does not blindly retry the same code; transaction is marked unknown and recovers safely. |
| Duplicate callback after transaction completion | Client does not call token endpoint again; routes to completed app state. |
| Wrong client authentication | Client classifies as configuration error rather than mistaking it for bad user credentials. |
| User denies consent | Client verifies state on the error callback and displays appropriate status; does not try exchanging a nonexistent code. |

Race condition tests must dispatch two concurrent code-exchange requests and verify that only one succeeds in consuming the code. Timeout tests should simulate a scenario where the server processed the request but the response was dropped, as that is the case most likely to trigger dangerous retries.

## Common Implementation Mistakes

- **Retrying the same authorization code on timeout.** The client does not know whether the server processed it; retrying can trigger replay detection and revoke the first tokens. Use a fresh flow when outcome cannot be determined.
- **Allowing callback handlers to execute multiple times.** Use single-use transaction state and atomic locks/updates so only one process exchanges the code.
- **Assuming `invalid_grant` always means expired code.** The error can indicate a used code, wrong client, wrong redirect URI, or invalid grant. Classify per protocol contract without guessing from a generic error code.
- **Not binding codes with PKCE.** Use Authorization Code + PKCE with `S256`, even when the client has its own authentication credentials.
- **Skipping `state` because PKCE is present.** State is still required to correlate callbacks with transactions and defend against CSRF/login mix-up.
- **Reusing state, nonce, or verifier across logins.** Every authorization request requires fresh, random values bound to its transaction.
- **Logging codes or tokens.** Redact sensitive data and limit logging of callbacks/query strings.
- **Treating duplicate callbacks as purely a UI bug.** They can cause code replay and revocation of issued tokens; handle them on both client and authorization server.
- **Letting proxies or HTTP libraries auto-retry token POSTs.** Audit retry configuration across clients, gateways, and service meshes.

When a code expires or has already been used, the client should close the current transaction and initiate a new authorization request if the user still needs to sign in. When a token exchange outcome is unknown due to timeout, treat it as indeterminate, avoid resending the old code, and recover with a fresh flow. The authorization server must enforce single-use atomically; the client must verify state, enforce PKCE, and prevent duplicate callbacks. These measures keep the Authorization Code Flow secure and reliable across web, mobile, and service applications.
