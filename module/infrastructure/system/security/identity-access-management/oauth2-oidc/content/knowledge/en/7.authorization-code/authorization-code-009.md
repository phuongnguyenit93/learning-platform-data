# Preventing Code Leaks via Logs, Redirect URLs, or History

In the Authorization Code Flow of OAuth 2.0 and OpenID Connect (OIDC), the **authorization code** is a temporary code returned by the Authorization Server to the client after the user completes authorization or authentication. The client sends this code to the token endpoint to exchange for an access token and, in OIDC transactions, typically an ID token as well. An authorization code is a single-use credential: if leaked before the client redeems it, an attacker may attempt to exchange the code and hijack the transaction.

Authorization codes typically travel through the browser in a redirect to a registered callback. With the common response mode, the code appears in the query string of the callback URL. The code's brief appearance at the callback is part of the flow; the client's job is to restrict where the code is sent, exchange it immediately, strip it from the visible URL, and prevent logging systems, analytics, referrers, or browser history from unintentionally retaining it.

The principles in this lesson apply to web servers, SPAs, native apps, and services with OAuth/OIDC callbacks. OAuth 2.0 handles authorization and OIDC adds identity authentication; both require protecting the authorization code throughout transit and exchange.

## 1. Why Must the Authorization Code Be Protected?

An authorization code is not an access token and is not used directly to call APIs. Nevertheless, it is a temporary proof allowing the client to request tokens at the token endpoint. If an attacker obtains the code, their ability to exchange it depends on the transaction's bindings:

- The code is issued to a specific client.
- The code is bound to the redirect URI used in the authorization request.
- The code is short-lived and single-use.
- With PKCE, the token endpoint requires `code_verifier` matching the `code_challenge` bound to the code.
- Confidential clients must also authenticate at the token endpoint via their registered method.

These bindings reduce the value of an intercepted code, but are no excuse to permit codes to appear in logs or pass through unrelated pages. If both the code and the data required to exchange it leak together, or malicious code running inside the client context reads transaction data, risk remains.

### 1.1. Places Where Codes Can Leak

| Location | How Leakage Occurs | Possible Consequences |
| --- | --- | --- |
| Callback URL | Code sits in the query string after redirect from the Authorization Server. | Recorded in access logs, proxy logs, browser history, or URL analytics tools. |
| Reverse proxy, CDN, WAF | Infrastructure logs the full request target or query string for troubleshooting. | Code appears in infrastructure logs accessible to a broad audience. |
| Application logs | Application logs raw requests, exceptions, callback URLs, or token requests. | Code is copied into centralized logs, backups, or alerting systems. |
| APM, tracing, analytics | Agents automatically capture URLs, query parameters, breadcrumbs, or request bodies. | Code is stored with third parties or dashboards outside security boundaries. |
| HTTP `Referer` | Callback page loads resources or navigates to another origin before cleaning the URL. | Browser may send the callback URL in the `Referer` header. |
| Browser history | Callback URL still contains `code` after the user has signed in. | Anyone with access to the browser profile or device can view old URLs. |
| Forwarding URLs | Application appends the code to `returnUrl`, deep links, or subsequent redirects. | Code may reach domains or apps never intended to receive it. |
| Error pages and user support | Error screens, screenshots, or incident tickets display the full URL. | Code and transaction parameters are shared unintentionally. |

It is not only the code that requires protection. `state`, `nonce`, `code_verifier`, access tokens, refresh tokens, ID tokens, and client credentials must also be kept out of logs and URLs according to their roles. In particular, `code_verifier` is a PKCE secret; never place it in the front-channel or logs.

## 2. The Authorization Code Flow and Where Codes Appear

With the `query` response mode, the Authorization Server redirects the browser to the callback with `code` and `state`. The client must validate the transaction, exchange the code at the token endpoint, and redirect the user to a clean URL.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant C as Client / RP
    participant AS as Authorization Server / OP

    U->>B: Start login
    B->>C: Login request
    C->>C: Generate state, nonce, and PKCE verifier/challenge
    C-->>B: Redirect to authorization endpoint
    B->>AS: Authorization request
    AS->>U: Authenticate and consent if needed
    U->>AS: Complete
    AS-->>B: Redirect callback?code=...&state=...
    B->>C: Send callback with code and state
    C->>C: Verify state, retrieve stored verifier
    C->>AS: POST token endpoint with code and code_verifier
    AS-->>C: Token response
    C->>C: Verify ID token if using OIDC
    C-->>B: Redirect to clean URL and create session
```

The code appears at the callback briefly. The client should not redirect the user to another page, load analytics scripts, or render content with external resources before processing the callback. Exchange the code via the back-channel over HTTPS and never carry the code into subsequent URLs.

### 2.1. Values That Must Be Kept Separate

| Value | Purpose | Where to Store During the Transaction |
| --- | --- | --- |
| `code` | Exchanged for tokens at the token endpoint. | Hold briefly in callback processing memory only; never log or persist long-term. |
| `state` | Links the callback to the client-initiated request, preventing CSRF and transaction confusion. | Random value tied to the pending session/transaction; typically stored server-side. |
| `nonce` | Binds the ID token to the OIDC authentication request. | Pending transaction state; matched against the ID token's `nonce` claim. |
| `code_verifier` | Proves the client that initiated the PKCE transaction is exchanging the code. | Client-side or server-side per architecture; never in URLs, never logged. |
| `code_challenge` | Value derived from the verifier sent in the authorization request. | May appear in the front-channel; does not replace protecting the verifier. |

Never embed sensitive data or a full return URL inside `state`. An unpredictable random value can serve as a lookup key to server-stored state. If a return path is needed, store it separately in the session and allow only validated internal paths.

## 3. Preventing Codes from Appearing in Logs

Logs are commonly shipped to centralized aggregators, search engines, monitoring platforms, or third-party vendors. Far more people have read access to logs than have access to tokens in production systems. Therefore, prevent codes from entering logs at the source rather than relying on post-hoc deletion.

### 3.1. Log Layers to Audit

- **Authorization Server:** authorization endpoint, token endpoint, and fraud-detection request/response logs.
- **Ingress, load balancers, and reverse proxies:** access logs often record the full request target, including the query string.
- **CDN and WAF:** event logs may retain URLs, parameters, bodies, or request payloads for analysis.
- **Application:** debug logs, exceptions, request dumps, HTTP logging middleware, and error pages.
- **APM and distributed tracing:** span attributes, URLs, breadcrumbs, and payloads automatically captured by agents.
- **Analytics and session replay:** behavior-tracking tools can record URLs or callback page DOM contents.
- **Support tools:** bug reports, screenshots, tickets, and user session recordings.

Never assume disabling logs in the application alone is enough. Audit the entire request path across infrastructure layers and observability tools.

### 3.2. Redacting Sensitive Query Parameters

For callbacks, the safest choice is not to log the query string at all. If infrastructure requires logging URLs for operations, parse queries structurally and scrub sensitive fields before writing. Field names that commonly must be stripped from logs include:

```text
code
state
id_token
access_token
refresh_token
code_verifier
client_secret
```

This list is a starting point; systems may have additional custom field names. Handle case sensitivity appropriately, account for URL encoding properly, and avoid naive regexes matching only one format. With `form_post`, also audit body logging since the code appears in the form body.

An example safe log should record the event and non-sensitive correlation identifiers:

```json
{
  "event": "oauth_callback_processed",
  "client_id": "collaboration-app",
  "transaction_id": "txn-7c91",
  "result": "success",
  "duration_ms": 142
}
```

Never place raw URLs, raw requests, codes, states, verifiers, or tokens in message fields. `client_id` is usually a public client identifier, yet must still adhere to logging policies and avoid unnecessary pairing with personal data.

### 3.3. Preventing Exceptions from Leaking Codes

A code exchange error can cause libraries or middleware to embed the request URL, form body, or token endpoint response in exceptions. Handle errors by error category and transaction ID; never concatenate the full request into error messages or send raw callback URLs to error-reporting services.

For diagnostics, record non-sensitive facts such as error type (`invalid_grant`, timeout, state mismatch), configured issuer, client ID, timestamp, and transaction ID. Never log the code to enable manual retries later. Authorization codes are short-lived and single-use; if exchange yields an indeterminate result, handle via transaction state and have the user restart the flow rather than saving codes in logs for manual retry.

## 4. Preventing Code Leaks via Forwarding URLs

A common mistake is receiving the callback and redirecting the user to the next URL while preserving the entire query string. This can route the code through far more systems than necessary.

Unsafe example:

```text
/continue?next=https://portal.example.com/home&code=AUTH_CODE
```

Or:

```text
https://portal.example.com/home?code=AUTH_CODE&state=...
```

The code should be sent only to the client's registered redirect URI. After receiving the callback, the client exchanges the code at the token endpoint and redirects the user to a clean URL without carrying `code`, `state`, tokens, or verifiers.

### 4.1. Using Exact Redirect URIs

- Register specific callbacks with the Authorization Server; avoid broad wildcards for domains or paths.
- Validate redirect URIs per protocol and provider rules; never pass user-supplied URIs arbitrarily into callbacks.
- Never place callbacks on domains shared with untrusted parties or where others can host arbitrary content.
- Never use an open redirect to forward codes from a callback to another domain.
- To return to an in-app page, store an internal path in transaction state and check against an allowlist; reject external user-supplied URLs.

### 4.2. Never Forward Codes in Application Queries

After processing the callback, never append the code to `returnUrl`, `next` parameters, fragments, deep links, or landing-page URLs. Never pass the code via postMessage to windows whose origin has not been verified. Never put the code into clipboards, notifications, analytics events, or HTML attributes.

If the callback runs in an SPA, read code and state, validate the pending transaction, and replace the current URL with a clean path before sending the code exchange request. Do not use `pushState`, which leaves a history entry retaining the callback URL; replace the current entry with `replaceState` immediately after capturing the needed values in memory.

## 5. Reducing Leakage via Browser History and Referer

With the `query` response mode, the code normally appears in the address bar after redirect. The browser may record that URL in history. If the callback page loads images, scripts, fonts, or navigates to another origin before cleaning the URL, the callback URL can also appear in `Referer` depending on browser policy.

### 5.1. Cleaning the URL Immediately After Callback

For web servers, the standard approach is handling the callback backend-side, exchanging the code immediately, and returning a redirect (typically `303 See Other`) to a clean path. The callback response should not render a resource-heavy page before redirecting.

For SPAs, process the code as early as possible:

1. Read `code` and `state` from the callback URL into temporary memory.
2. Validate `state` against the pending transaction and retrieve the corresponding `code_verifier`.
3. Immediately after validating the transaction and capturing required values in memory, call `history.replaceState` to remove sensitive query parameters from the current URL.
4. Send the code and verifier to the token endpoint over HTTPS.
5. Never store the code in `localStorage`, IndexedDB, cookies, or persistent state; never send it to logs or telemetry.
6. Navigate the app to a clean route and continue session establishment per architecture.

Illustrative example of replacing the URL after validating state and extracting required callback values:

```javascript
// Run immediately after reading parameters and verifying state of the pending transaction.
const cleanUrl = window.location.pathname;
window.history.replaceState({}, document.title, cleanUrl);
```

This snippet illustrates URL cleanup only; it does not replace `state` validation, PKCE, token exchange, or ID token verification. Applications should preserve genuinely required non-sensitive parameters by design rather than blindly keeping the entire query string.

### 5.2. Setting Referrer-Policy for the Callback

The callback page should emit the header:

```http
Referrer-Policy: no-referrer
```

This header instructs the browser not to send the callback URL in `Referer` when loading resources or navigating. Still, do not rely solely on this header: avoid loading third-party resources on the callback and clean the URL as soon as possible.

The callback should be a minimal handler page containing no analytics, ads, session replay, chat widgets, external scripts, or automatic cross-origin links. If the architecture requires HTML content, load only controlled same-origin resources after the URL is clean.

### 5.3. Cache-Control and Callback Content

Callback responses must not be stored in shared or browser caches. The following headers can be used:

```http
Cache-Control: no-store, max-age=0
Pragma: no-cache
Referrer-Policy: no-referrer
```

`no-store` instructs caches not to retain the response. `Pragma: no-cache` supports older intermediaries. These headers do not erase URLs already written to logs or history; they only prevent certain forms of HTTP response caching.

## 6. Safe Callback Handling on Web Servers

For web servers with a backend, let the backend receive the callback and exchange the code at the token endpoint. The browser needs only an application session cookie after the backend verifies the OIDC result and creates the session.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web backend
    participant AS as Authorization Server

    B->>W: GET /oauth/callback?code=...&state=...
    W->>W: Look up transaction by state and browser session
    W->>W: Retrieve code_verifier from server-side state
    W->>AS: POST /token (code, redirect_uri, code_verifier, client authentication)
    AS-->>W: Token response
    W->>W: Verify ID token and create local session
    W-->>B: 303 Location: /home (clean URL)
    Note over W,B: Set session cookie with appropriate Secure, HttpOnly, and SameSite
```

Backend workflow:

1. Receive callback over HTTPS at the registered redirect URI.
2. Verify `state` matches the stored transaction bound to the browser session that initiated login.
3. Retrieve `code_verifier` and required parameters from transaction state; never accept a verifier sent arbitrarily via browser query or form data.
4. Send the authorization code to the token endpoint over back-channel TLS, with exact redirect URI and client authentication if confidential.
5. Handle errors without logging the code or request body.
6. If using OIDC, fully verify the ID token before establishing a session: signature, `iss`, `aud`, `exp`, `nonce`, and related conditions.
7. Generate a new session identifier, set a secure cookie, and redirect to a clean internal URL.

Session cookies typically require `Secure` and `HttpOnly`; choose `SameSite` according to how callbacks are delivered and the application architecture. Never assume one SameSite value fits every response mode. Session cookies must be rotated after login to prevent session fixation.

Illustrative response upon completing callback processing:

```http
HTTP/1.1 303 See Other
Location: /home
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
Set-Cookie: __Host-app_session=SESSION_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
```

`SESSION_VALUE` in the example is an application session identifier, not an authorization code or access token. Cookie settings must match actual domain, path, and login flow requirements; the `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute.

## 7. What Should SPAs and Native Apps Watch Out For?

### 7.1. Single-Page Applications (SPAs)

An SPA runs in the browser, so the callback URL and JavaScript share the same context. SPAs are public clients and must use the Authorization Code Flow with PKCE; never embed `client_secret` in JavaScript.

- Use a dedicated callback route; do not load analytics or third-party scripts on this route.
- Verify `state` and retrieve the transaction's verifier before exchanging the code.
- Exchange the code with PKCE over HTTPS at the configured token endpoint; if using a BFF, let the BFF receive the callback and perform the exchange per that design.
- Clean the URL with `history.replaceState` immediately after verifying state and extracting required values, prior to token exchange.
- Never store the code in Web Storage, cookies, or telemetry data.
- Mitigate XSS using CSP, dependency controls, and output encoding; malicious same-origin code can read transaction data accessible to the SPA.
- Consider a Backend for Frontend (BFF) so the backend receives callbacks and holds tokens while the browser uses only a session cookie. A BFF still requires CSRF and XSS defenses.

PKCE reduces the risk of another party intercepting a code and exchanging it without the verifier. PKCE cannot prevent XSS or malicious code running inside the same app from reading both the code and verifier from the browser context.

### 7.2. Native Apps on Mobile and Desktop

Native apps are public clients because developers cannot keep a shared client secret confidential on user devices. Apps should open an external user-agent (typically the system browser), use the Authorization Code Flow with PKCE, and receive callbacks via an appropriate redirect URI.

- Prefer OS-verified app-claimed HTTPS URIs where supported; private-use URI schemes can be registered concurrently by other apps.
- Bind callbacks to pending transactions using `state` and the PKCE verifier.
- Never write deep link URLs or intents containing codes to system logs, crash reports, or analytics.
- Never pass codes through intermediary apps, clipboards, notifications, or custom forwarding URLs.
- Send the code and verifier to the token endpoint over HTTPS; store tokens in platform secure storage if session persistence is needed.
- Process callbacks once and reject codes from nonexistent or expired transactions.

If using `response_mode=form_post`, native apps must verify OP support and how the platform receives callbacks. Never assume every mobile app can receive form POSTs the same way a web server does.

### 7.3. Workloads and Service-to-Service

Automated workloads typically use Client Credentials or workload identity mechanisms rather than the Authorization Code Flow because there is no interactive user or browser callback. If a service architecture includes a component orchestrating user login, codes must still be protected at that component's callback. Never pass authorization codes through message queues, job payloads, or logs for another worker to exchange later.

## 8. Should You Use `response_mode=form_post`?

OIDC supports the `form_post` response mode on providers implementing it. Instead of placing the code in the query string of a GET redirect, the Authorization Server returns an auto-submitting HTML form that POSTs to the redirect URI; the code travels in the form body.

**Benefits:** the code does not appear directly in the callback URL's query string, reducing the risk of retention in browser history or `Referer` headers caused by URLs.

**Limitations:** request bodies can still be logged by reverse proxies, WAFs, application middleware, or APMs if body logging is enabled. Cross-site form POSTs also affect how `SameSite` cookies are sent; applications must design state binding and cookies accordingly. `form_post` does not eliminate the need for PKCE, `state` verification, TLS, log redaction, and safe callback handling.

Use it only when both OP and client support it, browser/cookie compatibility has been tested, and body logging on the callback is disabled or scrubbed. It is a mitigation against URL exposure, not a silver bullet.

## 9. PKCE, Short Lifetimes, and Client Authentication Are Defense Layers

The Authorization Server should issue unpredictable, short-lived, single-use codes bound to the transaction's client and redirect URI. Clients should use PKCE with `S256` for the Authorization Code Flow, even when confidential clients also authenticate at the token endpoint.

How PKCE works:

1. Client generates a random `code_verifier` and keeps it secret during the transaction.
2. Client derives `code_challenge` from the verifier using SHA-256 and sends the challenge in the authorization request.
3. Authorization Server binds the challenge to the authorization code.
4. When exchanging the code, the client sends `code_verifier` to the token endpoint.
5. Authorization Server recomputes the challenge and issues tokens only if the verifier matches.

Never log the verifier or put it in URLs. If the verifier leaks alongside the code, PKCE's anti-interception benefit is undermined. For confidential clients, client authentication remains essential; PKCE and client authentication address different threats and reinforce each other.

## 10. When an Authorization Code Leak Is Detected

If a code is discovered in logs, shared URLs, or analytics systems:

1. Identify the affected issuer, client, callback, and time window; audit access logs and where data was forwarded.
2. Restrict access to logs and telemetry containing the code; follow retention and incident response procedures to delete or shorten retention.
3. Determine whether the code is still valid or already exchanged. Expired or already-used codes cannot be reused; if still valid, cancel the pending login transaction or invalidate the code if supported by the Authorization Server.
4. If the code was exchanged for tokens, treat as a token compromise: revoke refresh/access tokens via supported mechanisms, terminate associated sessions, and audit API activity.
5. Check whether `code_verifier`, client credentials, or session cookies leaked alongside the code. If so, expand response scope accordingly.
6. Fix the logging, referrer, forwarding URL, or browser callback leak; verify with redacted test logs.

The standard OAuth token revocation endpoint is designed to revoke tokens, not as a universal authorization code revocation mechanism across all providers. Authorization codes are primarily protected by short lifetimes, single-use semantics, and transaction bindings; if a provider offers a way to cancel pending transactions/codes, follow their documentation. Otherwise, letting the code expire and requiring the user to restart is safer than attempting to use an exposed code.

## 11. Secure Configuration and Operations Example

The principles below translate into deployment requirements for application and infrastructure teams:

| Component | Requirement |
| --- | --- |
| Authorization Server | Random, short-lived, single-use codes; bind client, redirect URI, and PKCE; never log codes/token responses. |
| Redirect URI | HTTPS, strictly registered, no open redirects; minimal callback. |
| Reverse proxy/CDN/WAF | Omit callback query string logging or scrub `code`, `state`; disable body logging if using `form_post`. |
| Backend | Process callbacks and token exchanges server-side; never log raw requests/exceptions; redirect immediately to a clean URL. |
| SPA | PKCE S256, verify state, no third-party scripts on callback, use `replaceState`, consider BFF. |
| Browser | `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, keep callback URL out of analytics/history after processing. |
| APM/analytics | Strip sensitive URLs/queries/bodies, disable session replay on callbacks, log only transaction ID and outcome. |
| Native app | External user-agent, PKCE, verified redirect URI, never log deep links or intents containing codes. |

Example callback logging policy:

```text
Allowed fields:
  event_name
  transaction_id
  client_id
  issuer_id
  callback_result
  error_category
  duration_ms

Never record:
  full_request_url
  query_string
  authorization_code
  state_value
  code_verifier
  token_response
  session_cookie
```

Exact field names and configuration depend on the platform. What matters is enforcing the policy consistently across proxies, applications, APM, WAF, CDN, and support tooling.

## 12. Common Mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Logging full callback URLs in access logs | Authorization code and state are retained long-term in log systems. | Omit query strings or redact sensitive parameters before writing. |
| Forwarding the raw query string to landing pages | Code travels across more URLs and domains than intended. | Exchange the code first, then redirect to a clean URL. |
| Loading analytics or external scripts on callbacks | Callback URL may be sent in `Referer`; third-party scripts can read the URL. | Minimal callback, no third-party resources, set `Referrer-Policy: no-referrer`. |
| Not cleaning the URL after callback | Code lingers in the address bar and browser history. | Backend returns clean redirect or SPA uses `history.replaceState`. |
| Relying on PKCE alone and skipping log protection | Code may still leak with verifier or be abused in client context. | Protect codes, verifiers, logs, URLs, and sessions in depth. |
| Using `form_post` while still logging request bodies | Code moves from URL to body yet still gets persisted. | Scrub bodies or disable body logging on the callback. |
| Using wildcard callbacks or open redirects | Code may be diverted to an attacker's endpoint. | Register exact URIs and control return paths. |
| Pasting codes into tickets or screenshots | Temporary credential is shared with people who do not need access. | Mask URLs and share only transaction IDs and sanitized errors. |
| Saving codes for manual retry | Codes expire or get reused; logs become a credential store. | Handle errors per transaction; ask user to restart if exchange outcome is unknown. |

## 13. Authorization Code Protection Checklist

**Authorization Request and Callback**

- [ ] Use Authorization Code Flow with PKCE `S256`.
- [ ] Use HTTPS and strictly registered redirect URIs.
- [ ] Validate `state` and bind callbacks to the initiated session/transaction.
- [ ] Disallow open redirects or arbitrary user-supplied return URLs.
- [ ] Exchange the code immediately at the token endpoint and never reuse codes.

**Logs, URLs, and History**

- [ ] Proxies, CDNs, WAFs, and applications do not log raw callback query strings.
- [ ] APM, tracing, analytics, and session replay exclude sensitive URLs, queries, and bodies.
- [ ] Never log `code`, `state`, `code_verifier`, tokens, or client credentials.
- [ ] Backends redirect to clean URLs; SPAs call `history.replaceState` after processing.
- [ ] Callbacks load no third-party resources; emit `Referrer-Policy: no-referrer`.
- [ ] Callback responses emit `Cache-Control: no-store` and do not display codes in errors.

**Tokens and Sessions**

- [ ] `code_verifier` is kept separate and never appears in the front-channel.
- [ ] Confidential clients authenticate at the token endpoint per configuration.
- [ ] ID tokens are verified before creating OIDC sessions.
- [ ] Session identifiers are rotated after login; cookies have appropriate protective flags.
- [ ] Incident procedures exist for leaked codes/tokens and revoking tokens/sessions if codes were exchanged.

An authorization code should exist only within the right transaction, the right callback, and the brief window needed for token exchange. Map the code's path from the Authorization Server to the token endpoint, audit every place that could log or forward URLs, and confirm that after a successful sign-in no logs, landing pages, or browser history retain that code.
