# CSRF, XSS, Open Redirect, and Unexpected Callbacks

OAuth 2.0 and OpenID Connect (OIDC) flows regularly pass through browsers, redirect URIs, session cookies, and callback endpoints. Consequently, beyond verifying tokens, applications must defend against web-layer security vulnerabilities. Cross-Site Request Forgery (CSRF) can cause a browser to send requests using an existing login session; Cross-Site Scripting (XSS) can execute code in the application's origin and access any data available to the app; open redirects can send users or authorization responses to untrusted destinations; and unexpected callbacks can trick a client into matching a response to the wrong pending transaction.

These vulnerabilities can chain together. For example, XSS can read tokens stored in JavaScript storage; an open redirect can route an authorization code to an attacker-controlled endpoint; and a callback unbound to a browser transaction can lead to login CSRF or account/session swapping. Testing must examine the entire flow from sign-in initiation through session creation and API calls, including negative rejection cases.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this lesson focuses on testing CSRF, XSS, open redirect, and unexpected callbacks in web, mobile, and service applications integrating OAuth/OIDC. The principles apply at the general protocol and architecture level and do not depend on Java, Spring, or Spring Security.

## 1. Testing Scope and Objectives

Before testing, list all relevant entry points and data flows:

- Endpoints initiating authorization/login.
- The AS/OP authorization endpoint and redirects back to the client.
- Callbacks handling authorization codes, error responses, or JARM responses.
- Token endpoints and code exchange with PKCE.
- Session creation/destruction and logout endpoints.
- Pages rendering data supplied by users or issuers.
- Post-login/post-logout navigation endpoints.
- APIs and BFFs receiving cookies or access tokens.
- Deep links, universal links, or custom URI schemes in native apps.

The goal is to prove:

1. An external site cannot abuse a browser session to perform unauthorized actions.
2. A login response cannot be bound to another browser transaction or account.
3. Untrusted data cannot execute code within the client's origin.
4. Redirects go only to application-permitted destinations.
5. Callbacks accept only responses matching the expected issuer, transaction, method, and format.
6. Authorization codes, tokens, state, nonce, and PKCE verifiers do not leak in logs, URLs, or external pages.

Tests should run in a production-like environment with equivalent domains, cookies, proxies, TLS, response modes, and IdP settings. A single test on localhost may fail to reproduce real `SameSite`, third-party cookie, reverse proxy, or redirect behaviors.

## 2. Flow Model and Trust Boundaries

```mermaid
flowchart LR
    U[User / Browser] --> C[OAuth/OIDC Client]
    C -->|Authorization request| OP[Authorization Server / OP]
    OP -->|Redirect response| CB[Callback endpoint]
    CB -->|Code + verifier| OP
    OP -->|Token response| C
    C --> S[Application / Session]
    S --> API[API / Resource Server]
    U -->|Input, link, form| C
    X[Untrusted site or content] -->|Cross-site request / link| U
```

Boundaries to map:

- Application origin vs. external origins.
- Browser vs. backend/BFF.
- Client vs. AS/OP.
- Callback endpoint vs. regular navigation pages.
- Session cookies vs. tokens sent in the `Authorization` header.
- Application-generated HTML vs. user- or IdP-supplied data.
- Allowlisted internal URLs vs. user-supplied URLs.

Each boundary needs concrete verification controls. Never treat CORS, HTTPS, or hosting the callback on a separate domain as sole proof that CSRF, XSS, or open redirects are mitigated.

## 3. What Is CSRF and How Does It Relate to OAuth/OIDC?

CSRF occurs when an attacker causes a browser to send a request to a website where the user is already signed in. The browser may automatically attach valid session cookies, tricking the server into treating the attacker-triggered request as the user's action.

For example, a user is signed into `app.example.com`. An external site triggers the browser to send a request changing the email or creating an API key on the application. If the endpoint verifies only the session cookie without checking request origin or a CSRF token, the action executes under the user's session.

In OAuth/OIDC, CSRF can surface in several places:

- Login-initiation endpoints may be invoked unintentionally and overwrite a pending transaction.
- Callbacks may bind an attacker's authorization response to a victim's browser session.
- Cookie-authenticated BFF endpoints may receive cross-site state-changing requests.
- Account-linking or tenant-selection endpoints may be triggered under an active session.
- Logout endpoints may be triggered unintentionally, causing logout CSRF or session disruption.

Not every OAuth redirect request is protected by a form-style CSRF token. Authorization responses typically use `state` to bind to the authorization request; cookie-based BFFs/APIs need CSRF protections suited to their architecture.

## 4. Distinguishing Callback CSRF from Application CSRF

Two commonly confused scenarios:

| Scenario | Attacker Goal | Primary Control |
| --- | --- | --- |
| Authorization response CSRF / login CSRF | Bind an attacker-initiated authorization response to the victim's browser session, potentially logging the victim into the attacker's account. | Random `state`, transaction binding, PKCE, issuer verification, and single-use callbacks. |
| CSRF on application/BFF endpoints | Abuse the victim's session cookie to perform state-changing actions. | CSRF tokens, `SameSite` cookies, `Origin`/`Referer` validation, custom request headers, and method/content-type checks. |
| Logout CSRF | Force the browser to end a session or disrupt sign-in. | POST for logout where appropriate, CSRF protection, request-origin checks, and confirmation UX when needed. |

`state` does not automatically protect all application endpoints. Form CSRF tokens likewise do not replace `state` in authorization transactions. Each control belongs at its proper boundary.

## 5. Testing `state` and Transaction Binding

The client should generate a random, unguessable `state`, bind it to one authorization transaction, and verify it exactly when the callback returns. The value must be stored client-side or in a server-side session so the current browser transaction can verify it.

Test cases:

| Test Case | Expected Result |
| --- | --- |
| Callback without `state` when request sent state | Reject callback; do not create session. |
| `state` does not match pending transaction | Reject; do not exchange code. |
| `state` from another browser/session | Reject; do not attach another browser's account. |
| Already used `state` | Reject replay. |
| Expired `state` | Reject and require starting a new flow. |
| Multiple concurrent login tabs | Each callback matches its own tab's transaction. |
| Attacker starts login then sends callback to victim | Client rejects because state does not belong to victim's transaction. |

Never use a static `state` across requests, never embed secrets or personal data directly in `state`, and never check merely for presence. `state` must match the stored value and be consumed once.

### Multiple Concurrent Transactions

An application can have multiple tabs, windows, or concurrent login requests. Storing only one global `state` variable in a session lets new transactions overwrite old ones. Store mappings keyed by transaction ID or state, enforce TTLs, cap pending transactions, and delete the entry after processing.

Tab A's callback must never use Tab B's state. If a callback finds no matching transaction, the client must reject rather than picking the nearest transaction or falling back to a default state.

## 6. Role of PKCE and OIDC Nonce

PKCE binds the authorization code to a `code_verifier` held by the client. The client sends `code_challenge` in the authorization request, then sends the verifier in the token request. With `S256`, the AS verifies the verifier matches the recorded challenge.

OIDC `nonce` binds the ID Token to the authentication request. The client stores `nonce` in the transaction and verifies the `nonce` claim in the ID Token after exchanging the code.

| Value | Goal | When Checked |
| --- | --- | --- |
| `state` | Binds the authorization response to the client transaction; prevents CSRF/login CSRF. | Upon receiving callback. |
| PKCE `code_verifier` | Proves the party exchanging the code holds the verifier matching the challenge. | At the token endpoint; client must also retain the verifier per transaction. |
| OIDC `nonce` | Binds the ID Token to the authentication request, mitigating replay/mix-up. | When verifying the ID Token. |

These values do not replace one another. A flow with PKCE still needs `state` to bind the browser transaction; OIDC still needs `nonce` verification per flow rules. Never log verifiers or nonces and never reuse them across transactions.

## 7. Testing CSRF on Cookie-Authenticated Endpoints

If an application or BFF authenticates requests via cookies, state-changing endpoints must be protected against cross-site requests. Inventory endpoints such as email change, password change, MFA enrollment, API key creation, tenant switching, permission changes, payment creation, or billing updates.

Commonly combined controls:

- Server-validated CSRF token bound to the session or request.
- Appropriate cookie `SameSite` (`Lax`, `Strict`, or `None` per actual flow); `SameSite=None` requires `Secure`.
- `Origin` and/or `Referer` validation against an origin allowlist for sensitive requests.
- Custom headers for API requests with CORS restricted to trusted origins.
- Never perform state changes via GET.
- Validate content type and HTTP method; reject cross-site form submissions on JSON-only APIs unless needed.
- Re-authentication or step-up for sensitive actions.

Do not rely on `SameSite` alone. Cookie behavior can vary across browsers, subdomains, and redirect flows; certain same-site requests can also be unwanted. Likewise, do not treat CORS as complete CSRF protection: CORS mainly governs whether JavaScript can read cross-origin responses, rather than preventing all cross-site requests from being sent.

### Cookie Endpoint Test Matrix

| Request | Expected Result |
| --- | --- |
| Valid same-origin POST with CSRF token | Processed if user has permission. |
| Cross-origin POST missing CSRF token | Rejected. |
| POST with wrong or expired CSRF token | Rejected. |
| GET attempting state mutation | Rejected or produces no side effect. |
| `Origin` outside allowlist | Rejected on endpoints requiring origin validation. |
| Cookie omitted in cross-site context | App handles safely; do not weaken controls to force the request to succeed. |
| Repeated request after one-time CSRF token consumed | Rejected or requires new token per design. |

## 8. What Is XSS in OAuth/OIDC Applications?

XSS occurs when untrusted data is inserted into a page without proper encoding or sanitization, causing the browser to execute content as application code. Common forms:

- **Stored XSS:** malicious data is persisted and rendered to other users.
- **Reflected XSS:** request data is reflected directly in a response.
- **DOM-based XSS:** client-side JavaScript passes untrusted data into a dangerous sink.

In OAuth/OIDC applications, XSS is especially severe because script running in the same origin can act under the user's session. If access tokens sit in local storage or readable JavaScript variables, attackers can exfiltrate them. Even if tokens reside in `HttpOnly` cookies, XSS can still issue requests from the valid origin using the user's session and read whatever data the app exposes to JavaScript.

Therefore, `HttpOnly` prevents JavaScript from reading cookies but does not render XSS harmless. Preventing XSS requires input/output handling, DOM hygiene, dependency controls, and script execution policies.

## 9. Testing XSS in OAuth/OIDC Touchpoints

Focus on places where the application displays data originating from users, IdPs, URLs, or APIs:

- `error_description` and `error_uri` in authorization error responses.
- Name, email, display name, avatar URL, or claims from ID Tokens/UserInfo.
- Tenant, organization, workspace, or client names shown on consent/result pages.
- `return_to`, `continue`, `next`, or error messages on callbacks.
- Query parameters, fragments, and form values written into the DOM.
- Debug pages, error pages, and support screens displaying requests/responses.
- User-generated rich text, markdown, or HTML content.

Test using benign marker strings in authorized environments, then confirm the browser renders them as text without script execution or event handlers. Do not simply search raw HTML responses; inspect the live DOM after JavaScript runs and across asynchronous render paths.

| Location | How to Test | Expected Result |
| --- | --- | --- |
| `error_description` | Return content containing special HTML characters. | Rendered encoded; never interpreted as markup. |
| Display name / UserInfo | Use a test profile containing markup characters. | Rendered in text context or through an allowlist sanitizer. |
| Query `next`/`return_to` | Supply special characters and untrusted URLs. | Generates no HTML/JS and never redirects outside allowlist. |
| DOM updates | Audit places using HTML sinks. | Use text APIs or vetted sanitizers; never pass raw input to sinks. |
| Markdown/rich text | Test content with unusual links/markup. | Sanitizer strips dangerous structures; links enforce safe schemes/domains. |
| Error/debug pages | Trigger callback errors with external data. | Never reflects tokens, codes, raw HTML, or unsanitized headers. |

Do not test XSS simply by checking whether a string appears in source HTML. Determine the HTML, attribute, URL, JavaScript, or CSS context and check how the browser interprets it.

## 10. XSS Controls and Token Protection

### Output Context Encoding

Encode data for its exact output context: HTML text, HTML attribute, URL component, or JavaScript string. Never use a single generic escape helper everywhere. When HTML is unnecessary, prefer text-assignment APIs over HTML-assignment APIs.

### Sanitizing HTML When Rich Text Is Needed

If the product allows HTML content, use a maintained sanitizer configured with tag/attribute/protocol allowlists. Never write custom regex sanitizers. Explicitly decide whether links, images, iframes, or embeds are permitted.

### Content Security Policy (CSP)

CSP restricts script/style sources and reduces the impact of certain XSS flaws. Prefer nonce- or hash-based policies, avoid `unsafe-inline` and `unsafe-eval`, and constrain `connect-src`, `frame-src`, `form-action`, and `base-uri` as needed. CSP is defense in depth; it does not replace output encoding or sanitization.

### Trusted Types and DOM Safety

Where supported, Trusted Types can enforce that dangerous DOM sinks accept only policy-vetted values. Inventory sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and code-execution APIs. Eliminate unnecessary sinks.

### Reducing Token Exposure

- Avoid storing access tokens in local storage when architecture permits safer options.
- For web apps with backends, consider a Backend-for-Frontend (BFF) keeping tokens server-side behind a protected session cookie.
- Hold short-lived access tokens in memory when suitable; protect refresh tokens more strictly.
- Never place tokens in URLs, the DOM, data attributes, analytics, or error reports.
- Redact `Authorization` headers and token bodies in logs/tracing.
- Constrain scopes, audiences, and TTLs to limit blast radius if a token leaks.

A BFF keeps JavaScript from directly holding access/refresh tokens, yet cookie sessions introduce CSRF requirements. A BFF still requires CSRF tokens, `SameSite`, `Origin` validation, and XSS protection.

## 11. Testing Open Redirects

An open redirect is an endpoint that accepts a target URL from input and redirects without sufficient validation. Attackers can abuse a trusted domain as an intermediary to phish users or divert authorization responses to unauthorized destinations.

Parameters to audit regularly:

- `redirect`, `redirect_uri`, `return`, `return_to`, `next`, `continue`, `callback`.
- URLs in query strings, fragments, form bodies, or deep link configurations.
- Post-login/post-logout redirects and post-consent redirects.
- URLs derived from `Host`, `X-Forwarded-Host`, or `Referer` headers.
- Multi-step redirects or internal URL-shortener endpoints.

### Control Rules

- For OAuth redirect URIs, register specific URIs and match strictly per profile; never use arbitrary wildcards.
- For internal post-login navigation, prefer route IDs or validated relative paths.
- If absolute URLs are required, parse and canonicalize with a standard URL library, then match scheme/host/port/path against an allowlist.
- Reject userinfo in URLs, dangerous schemes, protocol-relative URLs, and lookalike hosts.
- Never build allowlists using substring checks like `endsWith("example.com")` without checking hostname boundaries.
- Never take redirect targets from proxy/client-spoofable headers if proxy trust is not properly configured.
- Never forward authorization codes, tokens, or response parameters through secondary redirects.

For example, a valid internal target might be `/settings/profile`. An absolute value like `https://evil.example/` must be rejected if not allowlisted. Never check only whether a URL starts with `https://app.example.com`, as URLs can contain userinfo or misleading hostnames.

### Open Redirect Test Cases

| Input | Expected Result |
| --- | --- |
| Valid relative path such as `/dashboard` | Allow if route is within policy. |
| Exact allowlisted absolute URL | Allow if required by use case. |
| Domain outside allowlist | Reject or redirect to safe default page. |
| Lookalike host or disallowed subdomain | Reject. |
| Scheme other than HTTPS / allowed internal route | Reject. |
| Protocol-relative URL starting with `//` | Reject unless policy explicitly permits. |
| URL with userinfo or anomalous host parsing | Reject. |
| URL containing CR/LF or control characters | Reject without causing header injection. |
| Redirect chain passing through a second open redirect | Reject or terminate at verified destination. |
| Unregistered `post_logout_redirect_uri` | OP/client rejects per configuration. |

Do not check URLs only inside the callback. Audit every endpoint capable of redirecting before or after the OAuth/OIDC flow.

## 12. What Is an Unexpected Callback?

The callback is the endpoint receiving authorization responses from the AS/OP. An unexpected callback can be:

- A request with no pending login transaction.
- A response initiated from a different browser or client.
- A response from an issuer not matching the transaction's issuer.
- A response targeting the wrong redirect URI or client registration.
- A response containing duplicate, missing, or conflicting parameters.
- A callback arriving via an unregistered HTTP method or content type.
- A callback replayed after the code/state was already consumed.
- A response arriving after the transaction expired or the user canceled.
- An external site navigating the browser to the callback with forged data.
- A mobile deep link hijacked by another app or colliding callback URI registrations.

The callback endpoint is not a page that blindly accepts arbitrary query parameters and creates a session. It must resolve the exact pending transaction and verify the protocol response before creating any session.

## 13. Binding Callbacks to the Authorization Transaction

When initiating login, the client should persist a transaction record containing the necessary fields:

```text
transaction_id: tx-unique-42
issuer:         https://identity.example.com
client_id:      web-client-01
redirect_uri:   https://app.example.com/oidc/callback
state_hash:     <stored-state-reference>
nonce:          <stored-nonce>
code_verifier:  <secret-held-by-client>
created_at:     <timestamp>
expires_at:     <short-expiry>
status:         pending
browser_binding:<session-or-secure-correlation>
```

This is an illustrative structure. You need not store state/nonce/verifier in this exact schema, yet the transaction needs secure binding to the current browser/client, issuer, redirect URI, and lifetime. The PKCE verifier must remain confidential and used solely for its matching transaction.

When the callback arrives:

1. Resolve the transaction from the stored `state` or correlation handle.
2. Confirm the transaction belongs to the current browser/session per design.
3. Verify the transaction is still `pending`, unexpired, and unconsumed.
4. Verify the response's issuer/authorization server.
5. Verify response mode, HTTP method, content type, and parameter structure.
6. Verify `state` matches exactly.
7. Only then send the code and PKCE verifier to the matching issuer's token endpoint.
8. Verify the token response/ID Token per profile.
9. Mark the transaction complete and delete single-use data.

If the transaction is missing or any mismatch occurs, halt the flow, never create a session, and never attempt exchanging the code at a different issuer.

## 14. Testing Duplicate or Conflicting Callback Parameters

Callbacks may contain anomalous parameters due to proxies, browsers, attackers, or client bugs:

| Scenario | Expected Behavior |
| --- | --- |
| Two different `state` parameters | Reject ambiguous response. |
| Two `code` parameters | Reject; do not arbitrarily pick first or last. |
| Both `code` and `error` present | Reject if response profile forbids that combination. |
| Missing both `code` and `error` | Reject incomplete response. |
| `code` present without `state` when state is required | Reject. |
| Issuer parameter differs from transaction issuer | Reject mix-up. |
| Unexpected query parameter containing URL/HTML | Never render or redirect based on that data. |
| Previously processed callback | Reject replay. |
| Response arrives with wrong HTTP method/content type | Reject per registered response mode. |

Never rely on "first wins" or "last wins" parser defaults when sensitive parameters repeat. Parsers and callbacks must enforce clear semantics and reject ambiguous inputs.

## 15. Preventing Authorization Server Mix-Up

A client may support multiple issuers. If the callback is not bound to the expected issuer, a response from AS A may be processed as if from AS B. That can cause sending the authorization code to the wrong token endpoint or accepting an identity from an unintended issuer.

Controls:

- Store the expected issuer in the transaction as soon as the flow starts.
- Use metadata/JWKS tied to configured, approved issuers.
- Verify the issuer in the authorization response via supported mechanisms, such as the issuer identification response parameter.
- For OIDC, verify `iss` in the ID Token and remaining claims.
- Never select a token endpoint from a URL in the callback or an unverified token.
- Consider per-issuer redirect URIs if needed to eliminate ambiguity.
- Never share a multi-issuer callback without explicit issuer binding and transaction binding.

If the issuer mismatches, the client must reject. Never fall back to a "similar" or default issuer just to finish login.

## 16. Testing Login CSRF and Account/Session Swapping

Login CSRF can occur when an attacker starts an authorization flow for their own account and tricks the victim's browser into completing that callback. If the client does not bind the callback to a transaction initiated by the victim's browser, the victim may be logged into the attacker's account.

Potential consequences:

- Victim unknowingly uploads data to the attacker's account.
- Victim enters payment details or personal data into a session they do not own.
- Subsequent actions are attributed to the wrong subject.
- Users become confused about account state and auditability breaks down.

Test case:

1. Create an authorization transaction in browser A.
2. Create another transaction in browser B using a different test account.
3. Send B's callback/response to A.
4. Confirm A rejects due to state/transaction/browser binding mismatch.
5. Confirm no new session is created and the account did not switch unintentionally.

Do not use the same browser profile for both parties if that prevents simulating real session boundaries. Record redacted session identifiers/correlation IDs to document the outcome.

## 17. Testing OIDC Callbacks and ID Token Verification

After exchanging the code, the OIDC client must verify the ID Token per OIDC Core. A successful callback does not imply a valid ID Token.

Minimum checks per flow/profile:

- Signature verified using a key from the trusted issuer.
- `iss` matches the transaction's issuer.
- `aud` contains the client ID; verify `azp` when required by spec conditions.
- `exp` is valid and `iat` is reasonable.
- `nonce` matches the transaction if the request sent a nonce.
- Additional flow checks such as `c_hash`/`at_hash` when required by profile.
- Reject tokens with disallowed algorithms or key sources.

Test invalid signatures, wrong issuers, wrong audiences, expired tokens, nonce mismatches, and tokens issued to another client. The client must refuse to create an authenticated session.

Never use an ID Token as an access token to call APIs. Never create a session merely because the callback includes a `code` parameter or the OP redirected back successfully.

## 18. Callbacks for `form_post`, Query, and Fragment

Response modes affect HTTP method, where data appears, and cookie behavior:

| Response Mode | How Callback Receives Data | Areas to Test |
| --- | --- | --- |
| `query` | Parameters in URL query, usually via GET. | URL/logs/history/referrer, duplicate parameters, `SameSite` cookie on redirect. |
| `form_post` | Browser POSTs a form to callback. | Content type, CSRF/transaction binding, cookie policy, and avoiding logging sensitive bodies. |
| `fragment` | Data placed in fragment, processed client-side. | JavaScript exposure, XSS, avoiding sending fragments to servers, and transaction binding. |
| JARM response mode | JWT response delivered per registered mode. | Verify JWT, issuer/audience/time/state/`jti`, and never mix with loose parameters. |

Never change response modes on the client without verifying AS registration and the callback handler. If `form_post` prevents session cookies from being sent due to `SameSite`, do not broadly weaken cookie security; design correlation/transaction binding suited to the browser flow and test across target browsers.

## 19. Callbacks and Deep Links in Mobile/Native Apps

Native apps can receive authorization responses via claimed HTTPS links, universal links/app links, or custom URI schemes. Risks include:

- Another app registering the same custom scheme and intercepting the callback.
- Deep link handlers accepting unexpected hosts/paths.
- Callbacks forwarded to insecure screens or routes.
- State/PKCE verifiers improperly shared across app instances or transactions.
- OS logs, analytics, or crash reports capturing codes/tokens.
- Old deep links replayed after transaction expiration.

Controls:

- Prefer claimed HTTPS/universal/app links with verified association where supported by the platform.
- When using a custom scheme, register a specific scheme and enforce PKCE `S256`.
- Strictly validate callback scheme, host, path, and parameters.
- Bind callbacks to pending transactions and `state`; single-use only.
- Never store tokens/codes in clipboards, notifications, or logs.
- Test app uninstalled, multiple apps claiming the same scheme, app process restart, and delayed callbacks.

## 20. Testing Post-Login/Post-Logout Redirects

After the callback, applications commonly redirect users to their original page or dashboard. Parameters like `return_to`/`next` can create open redirects if trusted directly.

Test:

- Valid internal targets work properly.
- Domains outside the allowlist are rejected.
- URLs with userinfo, lookalike hostnames, unusual schemes, or protocol-relative prefixes are rejected.
- Redirect chains cannot traverse another open redirect endpoint.
- Redirect values cannot carry authorization codes, access tokens, ID Tokens, or error responses.
- `post_logout_redirect_uri` is validated against URIs registered at the OP.
- Callback error states do not auto-redirect to URLs from unverified `error_uri` values.

A safe option is storing destinations as internal identifiers inside the transaction, such as `destination_id=dashboard`, then mapping server-side to known routes. This avoids trusting client-supplied absolute URLs.

## 21. Cookie and Session Controls

Session cookies must be configured according to role and flow:

- `Secure`: sent only over HTTPS.
- `HttpOnly`: blocks JavaScript from reading cookies.
- `SameSite`: limits cookies sent in cross-site contexts; choose values matching callback/SSO flows.
- `Path` and `Domain`: restrict cookie scope as needed; avoid overly broad domains.
- Session ID: high entropy, rotated on authentication/privilege changes, and invalidated server-side on logout.
- Idle timeout and absolute timeout: limit session lifetimes.

Test session fixation: pre-login session identifiers must not persist as the authenticated session if architecture requires rotation. Test logout: old cookies cannot keep accessing APIs even if the browser retains a copy.

`SameSite` can impact callbacks arriving via cross-site POST or iframe. Never set `SameSite=None` on every cookie just to make callbacks work; identify which cookies actually need cross-site delivery, require `Secure`, restrict domain/path, and keep other CSRF defenses intact.

## 22. Controls That Must Not Be Confused

| Control | Protects Against | Does Not Replace |
| --- | --- | --- |
| HTTPS/TLS | Confidentiality and integrity in transit. | CSRF, XSS, callback transaction binding, or token storage. |
| CORS | Browser policy governing JavaScript cross-origin response reads. | CSRF protection or server-side authorization. |
| `SameSite` cookie | Reduces cookies sent in certain cross-site contexts. | CSRF tokens, Origin validation, or authorization. |
| `state` | Binds OAuth authorization response to transaction. | CSRF tokens for all cookie-based endpoints. |
| PKCE | Binds authorization code to verifier. | State, XSS prevention, or redirect allowlists. |
| OIDC `nonce` | Binds ID Token to authentication request. | State or PKCE. |
| CSP | Restricts script execution sources and limits XSS impact. | Output encoding, sanitization, and fixing DOM sinks. |
| `HttpOnly` | Prevents JavaScript from reading cookies. | Preventing XSS from issuing requests under the session. |
| Exact redirect URI match | Prevents responses going to unregistered URIs. | Open redirect checks on internal pages or transaction binding. |

A secure system layers complementary controls. Never drop one layer just because another is active.

## 23. Comprehensive Test Matrix

| Group | Test Case | Expected Result |
| --- | --- | --- |
| CSRF | Cross-site POST to state-changing endpoint | Rejected without valid CSRF/origin proof. |
| CSRF | Missing/wrong `state` or from another transaction | Callback rejected, no session created. |
| CSRF | Attacker login response sent to victim browser | Rejected due to transaction/browser binding. |
| CSRF | GET attempting data mutation | No side effect. |
| XSS | Claim/profile containing test markup | Rendered as data, not executed. |
| XSS | `error_description` containing special HTML | Encoded or sanitized for context. |
| XSS | DOM sink receiving query parameter | Untrusted data never reaches executable sink. |
| XSS | CSP reports and browser enforcement | Policy enforces; never rely on report-only as final defense. |
| Open redirect | `next` pointing to external domain | Rejected or routed to safe default. |
| Open redirect | Lookalike host / userinfo / protocol-relative | Rejected. |
| Open redirect | Redirect chain through secondary endpoint | Cannot escape allowlist. |
| Callback | Duplicate code/state or both code+error | Ambiguous input rejected. |
| Callback | Callback with no pending transaction | Rejected, no session created. |
| Callback | Wrong issuer or response from another AS | Mix-up rejected. |
| Callback | Callback replay after transaction completed | Rejected. |
| Callback | Method/content type mismatched from response mode | Rejected. |
| OIDC | ID Token with wrong signature/iss/aud/exp/nonce | Authentication rejected. |
| Mobile | Deep link from untrusted app/host | Does not complete authorization transaction. |
| Session | Old session ID after login/logout | Cannot be reused per policy. |
| Logging | URL/header/body carrying code/token/verifier | Secrets redacted, never logged raw. |

## 24. Executing a Test Cycle

1. **Prepare:** identify client, issuer, test accounts, redirect URI, response mode, browser/device, and environment.
2. **Record baseline:** save redacted request/response, transaction ID, and valid login outcome.
3. **Mutate one condition:** e.g., wrong state, wrong issuer, off-allowlist URL, or test HTML input.
4. **Observe both client and server:** callback response, session state, token endpoint, API access, and audit logs.
5. **Verify side effects:** did the rejected request create a session, modify data, issue tokens, or redirect externally?
6. **Regression check:** valid login flow still works with tightened security controls.
7. **Preserve evidence:** test ID, timestamp, configuration version, outcome, and credential-scrubbed logs.
8. **File findings:** document conditions, impact, necessary exploit path details, missing controls, owner, and due date.

Never rely solely on HTTP status codes. A callback can return 200 while creating the wrong session; a request can return 302 while leaking data in the `Location` header. Always inspect side effects and final state.

## 25. Example: Testing Unexpected Callbacks

Suppose a web client uses Authorization Code + PKCE and stores transactions bound to browser sessions. A safe test can run as follows:

1. Open the test browser and start login; record transaction ID and state in the test environment without putting secrets into reports.
2. Complete a valid login to confirm the baseline.
3. Start a new transaction and send a test callback missing `state`.
4. Confirm the callback is rejected, the token endpoint is not called, and no session is created.
5. Send a callback carrying the `state` of the previously completed transaction.
6. Confirm replay is rejected.
7. Send a callback carrying a `state` from another browser/session.
8. Confirm the client does not bind the response to the current session.
9. Inspect logs and traces to ensure no codes, access tokens, refresh tokens, or PKCE verifiers appear.

This test proves transaction binding and single-use callback handling. It does not replace dedicated tests for ID Token signature/issuer/audience, PKCE enforcement at the AS, or redirect URI registration.

## 26. Pre-Production Checklist

- [ ] Inventory all login, callback, logout, redirect, and state-changing endpoints.
- [ ] Distinguish authorization callback CSRF from BFF/application endpoint CSRF.
- [ ] Generate per-transaction random `state` bound to the browser/session.
- [ ] Use PKCE `S256`; keep the verifier secret and bound to the right transaction.
- [ ] For OIDC, generate and verify `nonce` in the ID Token.
- [ ] Reject missing, wrong, expired, replayed, or cross-browser `state`.
- [ ] Protect cookie endpoints with CSRF tokens, `SameSite`, and appropriate `Origin`/`Referer` validation.
- [ ] Never use GET for state-changing operations.
- [ ] Context-encode outputs and sanitize HTML with a vetted library.
- [ ] Apply CSP and Trusted Types where supported; do not treat them as sole defenses.
- [ ] Reduce token exposure: BFF/secure storage, never place tokens in URLs, DOM, or logs.
- [ ] Allowlist redirect destinations; never trust arbitrary `next`/`return_to`.
- [ ] Register exact redirect URIs and check `post_logout_redirect_uri`.
- [ ] Callback verifies transaction, issuer, state, response mode, method, and content type.
- [ ] Reject duplicate parameters, conflicting code+error, orphan callbacks, and replays.
- [ ] Mitigate issuer mix-up across multiple AS/OPs.
- [ ] Verify ID Tokens per OIDC Core before creating an authenticated session.
- [ ] Test deep links/universal links and custom schemes on mobile.
- [ ] Verify cookie flags, session rotation, timeouts, and logout invalidation.
- [ ] Verify logs/tracing/analytics contain no authorization codes, tokens, state, or verifiers.
- [ ] Run positive and negative tests against production-like configs; retain redacted evidence.

CSRF, XSS, open redirects, and unexpected callbacks sit at different boundaries yet can combine to hijack sessions or leak tokens. `state`, PKCE, and `nonce` protect distinct parts of the authorization transaction; CSRF tokens and cookie policies protect session-based endpoints; output encoding, sanitization, and CSP mitigate XSS; redirect allowlists and callback transaction binding block unwanted navigation and responses. Prior to go-live, verify both rejections and side effects to prove all defense layers operate together.

## References

- [RFC 6749 – The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 – Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9207 – OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [OWASP Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html)
