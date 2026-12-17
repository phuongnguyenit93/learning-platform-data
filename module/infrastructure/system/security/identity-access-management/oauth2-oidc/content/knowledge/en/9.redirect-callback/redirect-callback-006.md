# Binding Callbacks to Transactions and Browser Sessions

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Redirect and callback** chapter. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication; understand authorization codes, PKCE, scopes, access tokens, and ID tokens; verify tokens, manage sessions, consent, refresh, and revocation; and defend against attacks in web, mobile, and service applications.

This is protocol-level security knowledge applicable across platforms. The content does not depend on Java, Spring, or Spring Security.

In the Authorization Code flow, the authorization server redirects the user agent back to a registered **redirect URI** after processing the request. The client's response-receiving endpoint is commonly called the callback endpoint. The callback may carry an authorization code and state, or error details. Because data travels through the browser, the client must establish that the callback belongs to the right initiated transaction and the right browser session continuing that transaction.

This binding comprises multiple layers: the redirect URI must match the registered address; the callback must locate a valid transaction; the transaction must be tied to the browser/session that created the request; state must match; the issuer must be the selected provider; and the code may only be exchanged by the matching client, redirect URI, and PKCE verifier. Validating a single parameter in isolation is insufficient to protect the entire flow.

After this lesson, learners can:

- Distinguish a registered redirect URI from a callback endpoint and a post-login navigation path.
- Explain how to bind callbacks to transactions and browser/sessions.
- Choose response modes and cookie configurations suited to the callback flow.
- Handle successful callbacks, error callbacks, multiple tabs, timeouts, and replayed callbacks.
- Identify open redirects, login CSRF, session fixation, authorization server mix-up, and code leakage via URLs/logs.
- Apply callback principles to backend web apps, SPAs, mobile, and desktop apps.

## Redirect URI and Callback Endpoint

A **Redirect URI** is the address a client registers with the authorization server to receive authorization responses. In the authorization request, the client sends the `redirect_uri` parameter; the authorization server checks this value against client registration before redirecting the browser back. The endpoint at that address receives the response and performs callback handling.

Three concepts to keep separate:

| Concept | Role | Example |
|---|---|---|
| Redirect URI | Address registered and used in authorization request/response | `https://app.example/oidc/callback` |
| Callback endpoint | Application component receiving and handling the authorization response at the redirect URI | Handler receiving `code`, `state`, or `error` |
| Post-login return path | Internal page the user wants to return to after the callback completes | `/projects/42` |

A post-login return path is not a redirect URI. Never use a URL sent by the user in a query string as an arbitrary redirect URI. The application should register specific URIs per environment and navigate the user only to a validated internal path after verifying the callback successfully.

### Redirect URI Matching

The authorization server must match redirect URIs according to OAuth registration rules and provider policy. Clients should not rely on loose matching such as same prefix, same domain, or broad wildcards. Differences in scheme, host, port, path, and query can alter where the authorization response is delivered.

For example, if the client registers:

```text
https://app.example/oidc/callback
```

then the following addresses must not be automatically treated as equivalent:

```text
http://app.example/oidc/callback
https://app.example.evil.test/oidc/callback
https://app.example/redirect?to=https://attacker.test
https://app.example/oidc/other
```

The client must send the configured URI in the token request when exchanging the authorization code, per protocol and provider requirements. Do not reconstruct the URI from `Host`, `Forwarded`, query parameters, or untrusted callback data. If the application runs behind a reverse proxy, explicitly configure the public origin to prevent client-spoofed headers from altering the redirect URI.

### Separate Configuration per Environment and Client

Development, staging, and production should have separate client registrations or redirect URI configurations. This avoids test callbacks being used in production, reduces the risk of codes reaching untrusted servers, and limits impact if one environment is compromised.

Do not register `localhost`, wildcards, or broad custom URI schemes for production web apps without an explicit requirement. For native apps, use redirect URIs per platform/provider guidance, preferring Universal Links/App Links or HTTPS app-link mechanisms when supported.

## Callbacks Must Be Bound to a Transaction

Prior to redirecting, the client creates a transaction record containing values needed to validate the response, such as:

- Random `state` for this authorization attempt.
- `nonce` if it is an OIDC request.
- `code_verifier` and PKCE method if PKCE is used.
- Selected issuer/provider and corresponding trusted token endpoint.
- Client ID, redirect URI, and requested scopes/resources.
- Creation timestamp, expiration timestamp, and `PENDING` status.
- Reference to the browser/session that initiated the transaction.
- Validated internal path to open after login.

The client must persist the transaction successfully before redirecting. When the callback returns, it looks up the transaction by state within the right session/browser context, verifies it has not expired, and confirms it has not been consumed. The transaction is then atomically transitioned to a used state so that replayed callbacks or concurrent processing cannot reuse it.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Client / Callback
    participant S as Transaction + Session Store
    participant OP as Authorization Server / OP
    B->>C: Start login
    C->>S: Save state, nonce, verifier, issuer, redirect URI, and session ref
    S-->>C: Saved successfully
    C->>B: Redirect to authorization endpoint
    B->>OP: Authorization request
    OP->>B: Login / consent
    OP->>B: Redirect callback with code and state
    B->>C: Send authorization response
    C->>S: Look up transaction by state and browser session
    S-->>C: Transaction PENDING, valid session, unexpired
    C->>S: Consume transaction atomically
    C->>OP: Token request with code and PKCE verifier
    OP-->>C: Token response
    C->>C: Verify ID token and create application session
    C->>B: Navigate to validated internal return path
```

If no transaction is found, state mismatches, session does not match, issuer does not match, or the transaction is expired or already used, the callback must be rejected. Never bypass validation checks simply because the callback carries an authorization code that looks valid.

## Binding Callbacks to Browser/Session

State binds the authorization response to the transaction. Session binding adds proof that the transaction was created inside the browser/session submitting the callback. This prevents a transaction initiated by an attacker in their own session from being injected into a victim's browser.

For backend web apps, the backend stores transactions server-side and binds the record to the browser's session cookie. When the callback returns, the session cookie must point to the same session that created the transaction. Do not use IP address or User-Agent as the sole binding factor, as they can change or be spoofed.

For SPAs, transactions can be stored per tab in `sessionStorage` or memory isolated per login attempt. Same-origin JavaScript can still read this data if XSS occurs; minimize XSS surface and consider a BFF to keep verifiers/tokens server-side. Never use a single global variable for state/verifier if the user might open multiple tabs.

For mobile and desktop apps, the app stores transactions bound to the pending login attempt. When the OS delivers the callback back to the app, the app matches state against that transaction, checks the issuer, and uses the corresponding PKCE verifier. Do not accept a callback solely because a custom URI scheme matched; another app might register the same scheme.

## Cookies and Response Modes

Authorization responses can return to the client via different response modes. For the Authorization Code flow, the default is typically `query`, where code and state travel in the redirect URI's query string. Some providers support `form_post`, sending parameters in an HTTP POST body to the callback.

| Response Mode | How Data Reaches Callback | Key Considerations |
|---|---|---|
| `query` | Browser navigates to callback with `?code=...&state=...` | `SameSite=Lax` cookies are usually sent on top-level cross-site GETs; code/state risk appearing in URLs, browser history, and access logs. |
| `form_post` | Provider returns an HTML form auto-submitting via POST to callback | `SameSite=Lax` cookies are usually not sent on cross-site POSTs; `SameSite=None; Secure` may be needed if architecture requires cookies on the callback. Must check CSRF policy and provider support. |

Application session cookies should be configured with `Secure`, `HttpOnly`, narrow `Path`/`Domain` scope, and appropriate `SameSite`. Prefer host-only cookies; do not set a broad `Domain` unless sharing across subdomains is required. `HttpOnly` prevents JavaScript from reading cookies; `Secure` enforces transmission over HTTPS; `SameSite` governs whether browsers send cookies in cross-site contexts.

Do not change all cookies to `SameSite=None` just to make a callback work. Choose the response mode and cookie policy based on actual flows, test across supported browsers, and preserve state/session checks. If using `form_post`, understand the application's CSRF middleware: a callback from the provider is a legitimate cross-site POST per the protocol, yet you must not disable CSRF protection globally. Configure only a narrow exception for the callback that is already protected by transaction/state and corresponding OIDC/OAuth checks.

After validating the callback successfully, the application should rotate the session identifier before establishing the logged-in session to mitigate session fixation. New session cookies should be issued only after the ID token has been verified in OIDC or the appropriate authorization result has been processed.

## Step-by-Step Callback Processing

A callback handler should execute steps in a deliberate order:

1. **Receive at a fixed endpoint.** Handle responses only at the registered redirect URI. Validate HTTP method and format matching the chosen response mode.
2. **Read state and session.** Locate the pending transaction by state within the browser/session that initiated the request.
3. **Validate integrity.** Verify exact state match, session binding, TTL, unused status, and stored issuer.
4. **Handle authorization errors.** If the response contains `error`, handle it only after state/session are validated. Never render unescaped `error_description` directly as HTML.
5. **Consume the transaction.** Atomically transition status to `CONSUMED` to block replayed callbacks or two instances processing simultaneously.
6. **Exchange the authorization code.** Send the code to the stored issuer's exact token endpoint along with the matching redirect URI and PKCE verifier. Confidential clients authenticate via their registered method.
7. **Verify tokens.** For OIDC, validate signature, issuer, audience, expiration, nonce, and required claims before establishing identity/session.
8. **Clean up data and navigate.** Purge transaction/verifier upon completion; redirect to a validated internal return path. Keep codes/state out of further shared URLs or logs.

If state is missing or mismatched, the callback must stop. If the transaction is expired or already used, the user must start a new transaction. Never read the issuer, token endpoint, or redirect URI from the callback and trust them directly.

## Reducing Data Leakage at the Callback

With `query` response mode, code and state sit in the callback URL. Even though HTTPS protects data in transit, system components can still log full URLs. Ensure you:

- Configure reverse proxies, web servers, application logs, and tracing to strip or redact `code`, `state`, `error`, and sensitive data in queries/bodies.
- Avoid loading unnecessary third-party analytics, ads, images, or scripts on the callback page.
- Set `Referrer-Policy: no-referrer` or a suitably strict policy to prevent the callback URL from being sent in Referer when navigating to other resources.
- After handling the response, issue an internal redirect (typically 303 after POST) to a clean URL with no code/state; avoid storing the raw callback URL in app navigation history.
- Never write token responses, PKCE verifiers, or session cookies to logs, crash reports, or telemetry.
- Bound transaction lifetimes and exchange codes immediately once the callback is verified.

These measures reduce leakage within the client system. The authorization code still requires PKCE, an exact redirect URI, and single-use enforcement at the authorization server.

## Open Redirects and Return Paths

A secure callback endpoint must never become an open redirector. A common bug is taking `return_url`, `next`, or `redirect` from the query string and redirecting the user to that address after sign-in.

Unsafe example:

```text
https://app.example/login?return_url=https://attacker.example/fake-login
```

If the application uses `return_url` directly, an attacker can leverage the trusted domain to send users to a spoofed page. Instead:

- Store only application-relative paths, such as `/projects/42`.
- Reject absolute URLs, different schemes, different hosts, `//...` paths, or encoded variants that bypass checks.
- If redirecting to another host is required, use a server-configured allowlist.
- Apply the return path only after the callback and transaction have been verified.

The redirect URI is the destination for receiving the authorization response; the return path is the navigation target after completion. These two values must be managed separately.

## Multiple Providers and Authorization Server Mix-Up

Applications supporting multiple issuers must save the selected issuer/provider in the transaction before redirecting. The callback must not determine the token endpoint from an arbitrary parameter sent back by the browser.

When the response includes issuer identification (`iss`) per RFC 9207, the client must compare it against the stored issuer. If the provider does not support it, the client must use an architecture-appropriate anti-mix-up mechanism, such as per-issuer redirect URIs or transaction-bound endpoints. Random state alone does not identify which authorization server issued a code.

If the issuer in the response does not match the transaction, reject the callback and do not send the code to any token endpoint. This prevents one provider's code from being mistakenly sent to another provider's token endpoint.

## Applying by Platform

| Platform | Typical Redirect/Callback | Important Constraints |
|---|---|---|
| Backend Web | HTTPS callback on backend | Session cookie binds transaction; fixed redirect URI; callback exchanges code via back-channel; `Secure`, `HttpOnly`, appropriate `SameSite` cookies. |
| SPA | HTTPS callback in browser | Per-transaction/tab state, PKCE `S256`, nonce for OIDC; minimize third-party scripts and XSS; consider BFF to keep tokens server-side. |
| Mobile/native | Universal Links/App Links or registered custom URI scheme | Use system browser, PKCE, state bound to pending login; do not rely solely on scheme to authenticate callback. |
| Desktop | Loopback redirect or provider-supported URI scheme | Use system browser, PKCE, state, restrict loopback listener and timeout; accept callbacks only for active transactions. |
| Service-to-service | Usually no browser redirect | Client Credentials/workload identity is usually appropriate; do not create user callbacks without user interaction. |

## Common Mistakes

| Mistake | Consequence | Defense |
|---|---|---|
| Wildcard or prefix-matched redirect URIs | Authorization code may be sent to an attacker-controlled endpoint | Register specific URIs and match strictly. |
| Using callback as an open redirect | Users are sent to spoofed websites after login | Separate return path, allow only internal/allowlisted paths. |
| Not binding transactions to sessions | Callback from an attacker-created transaction can attach to victim's session | Validate state alongside browser/session binding. |
| Cookie not sent in `form_post` | Callback cannot find session and may lead to insecure workarounds | Choose appropriate response mode and SameSite; validate transaction and CSRF policy. |
| Disabling CSRF protection globally so POST callback works | Other endpoints get exposed to CSRF | Configure only a narrow callback exception, keeping mandatory state/session validation. |
| Trusting issuer or token endpoint from callback | Code can be sent to the wrong authorization server | Store trusted issuer/endpoint in transaction and validate response issuer when supported. |
| Not removing code from URL/logs | Code and state can leak via history, proxies, Referer, or analytics | Redact logs, limit third-party resources, clean URL after callback. |
| Not rotating session ID after login | Risk of session fixation | Issue a new session ID upon successful authentication. |
| Processing callbacks multiple times or concurrently | Same transaction can be used more than once | Consume transaction atomically, short TTL, and reject duplicate callbacks. |

## End-to-End Example

A backend web application supports sign-in via an OpenID Provider and returns users to the project page they were viewing.

1. The user opens `/projects/42` and chooses to sign in. The backend generates state `S1`, nonce `N1`, PKCE verifier `V1`, challenge `C1`, and stores the issuer, redirect URI, session reference, expiration, and return path `/projects/42` in the transaction store.
2. Once the transaction is saved, the backend redirects the browser to the authorization endpoint with `state=S1`, `nonce=N1`, and `code_challenge=C1`.
3. After user login, the OP redirects the browser back to `https://app.example/oidc/callback` with the code and state S1.
4. The browser sends the session cookie. The backend looks up transaction S1, verifies the cookie points to the right session, checks TTL, issuer, and `PENDING` status.
5. The backend consumes the transaction once and exchanges the code at the stored token endpoint using V1 and the exact redirect URI.
6. The backend validates the ID token, including signature, issuer, audience, expiration, and nonce N1. Next, the backend rotates the session ID, creates the logged-in session, and clears transaction data.
7. The backend redirects the user to `/projects/42` from the validated return path. The final URL contains neither code nor state.

If the callback arrives from a different browser, session binding mismatches so the backend rejects it. If the callback is replayed, the transaction is already consumed so the next attempt is rejected. If the cookie is omitted due to incompatible SameSite/response mode, the application reports an error and prompts to restart rather than skipping session binding.

## Key Takeaways

- Redirect URI is the registered callback; return path is the post-login internal page. Never use arbitrary URLs as redirect URIs or return paths.
- Callbacks must match a pending transaction, exact state, browser/session, issuer, and lifetime; transactions are consumed strictly once.
- `Secure`, `HttpOnly`, and `SameSite` cookies must align with the response mode. Top-level GET `query` and cross-site POST `form_post` have different cookie-sending behaviors.
- Never broadly disable CSRF protection to make callbacks work; configure only a narrow callback exception while still validating state/session.
- Protect codes/state from logs, history, Referer, and analytics; clean URLs after processing and rotate session IDs after login.
- With multiple providers, store the issuer in the transaction and verify response issuer when supported; state alone does not prevent authorization server mix-up.
