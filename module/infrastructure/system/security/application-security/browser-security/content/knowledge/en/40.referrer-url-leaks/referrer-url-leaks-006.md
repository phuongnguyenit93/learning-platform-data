# Queries Containing Secrets: Preventing Credential Leaks via URLs

Query strings are commonly used to pass filters, pagination, referral codes, and navigation state. However, placing passwords, access tokens, API keys, OTPs, or reset tokens into a query can expose those values in many places beyond the intended request.

URLs can be saved in browser history, bookmarks, reverse proxy/CDN/server logs, analytics systems, error monitoring tools, screenshots, and the Referer header of subsequent requests. HTTPS encrypts data in transit; it does not hide the URL from the browser, the receiving endpoint, or infrastructure components that terminate TLS.

This lesson focuses on identifying secrets in queries, understanding leakage paths, and redesigning credential transmission flows. The practical rule is not to place credentials or sensitive data in URLs. Use request bodies or appropriate headers, limit token lifetime and scope, redact logs, apply Referrer-Policy, and use redirect flows that clean URLs.

## Learning Objectives

After this lesson, you will be able to:

- Explain why query strings can leak via history, logs, Referer, and analytics.
- Distinguish between URL queries, fragments, request bodies, and HTTP headers.
- Understand how Referrer-Policy determines the Referer value sent.
- Identify passwords, tokens, API keys, OTPs, reset codes, and PII that should not be placed in URLs.
- Redesign APIs to pass secrets in the body or Authorization header.
- Handle magic links and password-reset tokens safely against link scanners.
- Understand why OAuth authorization codes can appear in callback URLs and how to reduce risks.
- Clean URLs after exchanging secrets without relying on redirects as log-deletion mechanisms.
- Configure Cache-Control, analytics, and log redaction.
- Respond when a secret has been written to URLs or logs.
- Test leakage paths without using real credentials.

## 1. How Do Query Strings Work?

A URL can consist of scheme, authority, path, query, and fragment:

~~~text
https://app.example.test/reset?token=SECRET_VALUE#confirm
\_________/ \________________/ \____________________/ \_______/
  scheme          authority             query          fragment
~~~

- Path identifies the resource or route.
- Query contains parameter pairs sent with the request.
- Fragment is handled client-side and is not sent in normal HTTP request targets.

Example:

~~~text
https://app.example.test/search?q=browser&page=2
~~~

Queries are suitable for non-sensitive data such as search keywords, filters, or page numbers. Problems begin when queries contain credentials or data outsiders must not see.

### 1.1 Queries Are Sent to the Server

In an HTTPS request:

~~~http
GET /account?email=person%40example.test&token=SECRET_VALUE HTTP/1.1
Host: app.example.test
~~~

The server receives the request target including the query. TLS encrypts the request in transit between TLS endpoints, yet the server after decryption still sees the full URL. Reverse proxies, load balancers, WAFs, or CDNs terminating TLS can also see the query.

Do not confuse a URL being encrypted in transit with the URL remaining secret across the entire system.

### 1.2 Queries Differ from Fragments

Example:

~~~text
https://app.example.test/callback?code=AUTH_CODE#access_token=TOKEN
~~~

- `code` is in the query, so it is sent to the server in the request target.
- `access_token` is in the fragment, so it is not sent in the HTTP request target.
- The fragment can still be read by same-page JavaScript and can appear in browser history, clipboards, screenshots, or client-side tools.

Putting a token in the fragment does not make it a safe storage location. Legacy OAuth implicit flows returned access tokens in fragments; new applications should use Authorization Code Flow with PKCE per current security guidance.

## 2. Where Queries Containing Secrets Can Leak

A secret in a URL can pass through many components:

~~~text
Browser address bar / history
          |
          | GET /path?token=SECRET
          v
CDN / WAF / reverse proxy
          |
          | request target with query
          v
Application server / access log
          |
          +---- analytics / tracing / error reporting
          |
          +---- response HTML
                    |
                    | request to another resource
                    v
                Referer policy
~~~

### 2.1 Browser History and Device Sync

Full URLs can appear in:

- Address bar and browser history.
- History synced to a browser account.
- Bookmarks or restored tabs.
- Clipboard when users copy links.
- Screenshots, screen recordings, or support captures.
- Extensions with permission to read history or tab URLs.

Other people sharing the machine or browser account can see old URLs. Removing the query from the address bar after page load does not guarantee it vanishes from all copies already created.

### 2.2 Servers and Logging Infrastructure

Many systems record the request line or full URL in:

- Web server access logs.
- Reverse proxy and ingress logs.
- CDN/WAF request logs.
- API gateways.
- APM, distributed tracing, and error reporting.
- SIEMs or centralized log storage.

Dangerous log example:

~~~text
GET /reset?token=eyJhbGciOi... HTTP/1.1 200
~~~

Anyone with log-read access can take the token and use it while still valid. Secrets can also be copied across multiple storage systems with varying retention periods.

### 2.3 Referer Header

When a page loads resources or navigates to another page, the browser may send a `Referer` header indicating the source URL.

If the source URL contains a secret in its query, Referer can disclose that value depending on Referrer-Policy and origin relationship.

With the modern default policy `strict-origin-when-cross-origin`, typical behavior is:

| Subsequent Request | Referer Usually Sent |
|---|---|
| Same-origin | Full source URL, including path and query; excluding fragment |
| Cross-origin at equal security level | Origin only, excluding path/query |
| HTTPS-to-HTTP navigation | Do not send Referer |

Therefore, you should not assume every cross-origin request receives queries. However, same-origin requests can still carry the full URL, and policies can be changed by the document, elements, or browser configuration.

`unsafe-url` can send the full source URL even on cross-origin requests. Avoid using this policy on pages with sensitive data.

### 2.4 Analytics and Third-Party Scripts

Analytics may collect `location.href`, page URLs, campaign parameters, or query strings. Session replay and error reporting tools can also record URLs.

Third-party scripts running in the page generally have permission to read `window.location` of that page. Even if Referrer-Policy sends only the origin on cross-origin requests, an already-loaded script can read the query and exfiltrate it in its own request.

Thus, setting `Referrer-Policy` alone is insufficient if a page has secrets in the URL and loads third-party scripts.

### 2.5 Caches and Intermediaries

URLs are part of the request cache key in many systems. Browser caches, CDNs, or proxies may store request/response metadata associated with the URL.

For responses containing credentials or pages handling secrets, consider `Cache-Control: no-store`, CDN cache bypass configuration, and keeping those responses out of Service Worker Cache Storage.

`no-store` reduces the risk of storing responses in HTTP caches per caching rules, but does not erase browser history, access logs, or analytics that already collected the URL.

## 3. What Data Should Not Be Placed in Queries?

| Data | Example | Risk |
|---|---|---|
| Password | `?password=...` | Exposure of login credentials |
| Access token | `?access_token=...` | Others can call APIs using the bearer token |
| Refresh token | `?refresh_token=...` | Can maintain long-term access |
| API key | `?api_key=...` | Exposure of service access rights |
| OTP | `?otp=123456` | Can be used before expiring |
| Password-reset token | `?token=...` | Takeover of password reset capability |
| Magic-link token | `?login_token=...` | Can log in as the user |
| Session ID | `?sid=...` | Session hijacking |
| Sensitive PII | email, phone, record ID | Exposure of personal data via logs/history |

Not every query parameter is a secret. `page=3`, `sort=price`, or public filters can usually reside in URLs. Classify data by impact if someone else views or replays the value.

### 3.1 Bearer Tokens Are Especially Dangerous

A bearer token grants authority to anyone who holds it. If a token appears in a URL, anyone reading that URL can use it until it expires or is revoked.

Do not put bearer tokens in queries, even when:

- The URL uses HTTPS.
- The token has a short lifetime.
- The URL is sent only via a POST redirect in a single step.
- The token is encoded or Base64URL-encoded.

Encoding is not encryption. Pass access tokens in `Authorization: Bearer ...` over TLS or use a BFF architecture to keep tokens server-side.

### 3.2 Do Not Use GET to Change State

GET URLs are easily saved, prefetched, crawled, cached, or reopened. Never use GET to perform sensitive actions such as:

- Changing an email or password.
- Confirming a payment.
- Deleting an account.
- Consuming an OTP.
- Completing a password reset.
- Logging out in a way that causes significant state change.

Use POST or an appropriate method, with CSRF protection and server-side permission checks. Switching to POST does not automatically prevent CSRF; cookies can still be sent automatically by browsers.

## 4. How Does Referrer-Policy Reduce Leaks?

`Referrer-Policy` controls what information is included in the `Referer` header of requests originating from a document or element.

The header can be configured on responses:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

Common values:

| Policy | Same-origin | Cross-origin | HTTPS to HTTP |
|---|---|---|---|
| `no-referrer` | Do not send | Do not send | Do not send |
| `same-origin` | Full source URL | Do not send | Do not send |
| `origin` | Origin only | Origin only | Origin only |
| `strict-origin` | Origin only | Origin only | Do not send |
| `origin-when-cross-origin` | Full URL | Origin only | Origin only |
| `strict-origin-when-cross-origin` | Full URL | Origin only | Do not send |
| `no-referrer-when-downgrade` | Full URL | Full URL | Do not send |
| `unsafe-url` | Full URL | Full URL | Full URL |

Modern browsers typically default to `strict-origin-when-cross-origin`, though applications should explicitly configure the appropriate policy rather than relying on defaults.

### 4.1 Configuring no-referrer

If a page handles reset tokens or magic links and does not need to send Referer on subsequent requests:

~~~http
Referrer-Policy: no-referrer
~~~

A meta element can be used:

~~~html
<meta name="referrer" content="no-referrer">
~~~

Response headers are usually the clearer page-level option. Meta policies must appear early in the document; do not wait until other resources or scripts have already loaded.

### 4.2 Per-Link Configuration

A link can request suppressing Referer:

~~~html
<a href="https://external.example.test/" rel="noreferrer">
  Open external website
</a>
~~~

`noreferrer` prevents sending Referer for that navigation and in modern browsers also implies behavior equivalent to `noopener` for the link.

This is a per-link measure. It does not replace a page-wide policy and does not stop the server from receiving the initial URL query.

### 4.3 Referrer-Policy Does Not Remove Secrets from URLs

If a page is opened at:

~~~text
https://app.example.test/reset?token=SECRET
~~~

`Referrer-Policy: no-referrer` controls only the Referer header for outgoing requests. It does not remove the token from:

- The initial request to `app.example.test`.
- Browser history or the address bar.
- CDN, proxy, and server access logs.
- Analytics/scripts that already read `location.href`.
- Screenshots, clipboards, or support captures.

Remove secrets from URLs and address places that have already recorded them. Referrer-Policy is a leak-reduction layer, not the primary solution for secrets in queries.

## 5. Moving Secrets to the Body or Headers

Instead of:

~~~http
GET /api/profile?access_token=SECRET HTTP/1.1
Host: api.example.test
~~~

Use:

~~~http
GET /api/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer SECRET
~~~

For sensitive data sent in the body:

~~~http
POST /api/password/reset HTTP/1.1
Host: app.example.test
Content-Type: application/json
Cache-Control: no-store
X-CSRF-Token: CSRF_VALUE

{
  "resetToken": "ONE_TIME_SECRET",
  "newPassword": "NEW_PASSWORD"
}
~~~

Bodies and headers do not appear in the browser address bar or Referer URL. However, proxies/APMs can still log bodies or Authorization headers if configured to do so. You still need:

- TLS.
- Log redaction.
- No caching of sensitive responses.
- Restricted log access permissions.
- Short retention.
- No sending credentials to third-party telemetry.

### 5.1 When to Use Headers?

- `Authorization`: credentials used to authenticate requests.
- CSRF header: anti-CSRF proof per application design.
- Custom headers for API keys in server-to-server systems if the protocol allows.

Do not place secrets in custom headers when browser APIs do not permit setting those headers, such as the WebSocket constructor. For browser applications, choose supported protocols or use a BFF.

### 5.2 When to Use Bodies?

Bodies are suitable for POST/PUT/PATCH when sending sensitive data or performing state-changing operations.

Do not use GET bodies as a substitute for queries: support and semantics for GET bodies are inconsistent, and proxies may handle them differently. Use methods with clear contracts.

### 5.3 Bodies Also Need Protection

POST bodies are not automatically safe. If logging middleware records request bodies, secrets can still leak. If an endpoint lacks CSRF protection, another website may still trigger cookie-authenticated requests in some contexts.

Redact sensitive fields before logging and verify permissions on the server.

## 6. Password-Reset and Magic-Link Tokens

Password-reset and magic links often require a link that users can open from email. This creates pressure to put a token in the URL, so the token must be designed as a single-use, short-lived, narrowly scoped credential.

### 6.1 Risks of Reset Links

A reset link can leak via:

- Email forwarding or mailbox compromise.
- Link previews and security scanners.
- Browser history.
- Proxy/CDN/server logs.
- Referer if the page loads resources or navigates unsafely.
- Analytics or third-party scripts.
- Screenshots and clipboards.

### 6.2 Use Random, Single-Use, Purpose-Limited Tokens

Reset tokens should:

- Be generated by a cryptographically secure random generator.
- Have sufficiently high entropy.
- Apply only to a single user and a single specific action.
- Have a short expiration per risk policy.
- Be stored hashed on the server if architecture permits.
- Be consumable only once.
- Be invalidated after password change or token revocation.

Never use access tokens or regular session tokens as reset tokens.

### 6.3 GET Displays the Page, POST Consumes the Token

Email security scanners may automatically open links to check for phishing or malware. If a GET request immediately changes the password, confirms a transaction, or logs the user in, the scanner may inadvertently consume the token.

A better flow:

~~~text
User opens email link
        |
        v
GET /reset?token=ONE_TIME_CODE
        |
        v
Server checks token and renders minimal page
        |
        v
User enters new password
        |
        v
POST /reset/complete
Body: token + new password + CSRF proof
        |
        v
Server re-verifies and atomically consumes token
        |
        v
Changes password, revokes appropriate sessions
        |
        v
Redirects to clean URL
~~~

GET renders only the confirmation page and changes no state. POST performs the action only after explicit user confirmation.

### 6.4 Clean the URL Early

After the server verifies the token and establishes a safe short-lived flow, it can move the browser to a clean URL with a redirect:

~~~http
HTTP/1.1 303 See Other
Location: /reset/confirm
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

If an SPA must handle it client-side, `history.replaceState()` can be called after exchanging the token. Still, server-side redirects are usually better because the secret is removed from the URL before loading the main page and third-party resources.

Do not treat redirects as log deletion. The initial request URL may still have been recorded at the CDN, proxy, or server.

## 7. OAuth Authorization Codes in Queries

The OAuth Authorization Code Flow usually returns an authorization code to the redirect URI via a query parameter:

~~~text
https://client.example.test/callback?code=AUTH_CODE&state=RANDOM_STATE
~~~

This is a special case designed by the protocol. An authorization code is not an access token and must be protected in multiple layers.

### 7.1 Why Can an Authorization Code Appear in a URL?

The browser is redirected to the callback URL. The client or backend uses the code to exchange for tokens at the token endpoint.

The code must:

- Have a short lifetime.
- Be single-use only.
- Be bound to the client and redirect URI.
- Not be exchangeable by an invalid client.
- Be protected with PKCE for public clients.
- Be bound to `state` to prevent CSRF in the redirect flow per OAuth/OIDC design.

### 7.2 PKCE Does Not Make Code URLs Safe Public Data

PKCE makes it harder for someone who obtains only the authorization code without `code_verifier` to exchange it for tokens. Yet the code remains sensitive data needing protection.

Do not log the code, send the code to analytics, or load third-party scripts on the callback before processing.

### 7.3 Minimal Callback Page

A callback page should:

1. Read code and state.
2. Verify state and the login flow.
3. Exchange the code at the token endpoint, preferably via backend/BFF if the architecture uses BFF.
4. Load no analytics, ads, or third-party scripts before processing the code.
5. Redirect to a clean URL.
6. Use `Cache-Control: no-store` and a strict Referrer-Policy.

Do not put access tokens or refresh tokens in queries. Avoid the implicit flow returning access tokens in fragments; use Authorization Code Flow with PKCE.

### 7.4 Do Not Log Callback URLs

Configure redaction rules for query parameters `code`, `state`, `error_description`, and other sensitive values. `state` is not an access token, yet it is still login transaction data and should not appear in unnecessary logs.

## 8. Clean URLs and Safe Redirects

After exchanging a secret, the application should move the user to a URL without credentials.

Example:

~~~js
// Client-side example only, after the code has been successfully processed.
history.replaceState(null, "", "/account");
~~~

`replaceState()` replaces the current URL in the page's history entry. It does not erase request logs, already-sent Referers, extensions that already read the URL, or copies in observability systems.

### 8.1 Redirects Must Not Create Open Redirects

If the redirect target comes from a query like `?next=...`, the server must validate the destination:

- Allow only internal relative paths or a specific origin allowlist.
- Reject dangerous schemes or unauthorized external URLs.
- Do not concatenate URL strings arbitrarily.
- Do not pass secrets along to another destination URL.

An open redirect can trick users who trust the initial domain into visiting a malicious site, while complicating query leakage.

### 8.2 Do Not Put Secrets in the Location Header

The `Location` header can contain the destination URL and be logged by proxies/servers. If a redirect must carry state, use a short-lived, single-use reference code carrying no independent authority, and exchange it server-side.

Do not forward raw queries containing tokens to the next page.

## 9. Caching, Logging, and Analytics

### 9.1 Cache-Control for Secret-Handling Pages

For reset pages, callbacks, or responses containing authentication data:

~~~http
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
~~~

`no-store` instructs caches not to store the response. It does not remove request URLs from access logs and does not protect against scripts already running in the page.

### 9.2 Redact at Every Layer

Configure redaction for fields or query keys such as:

- `token`
- `access_token`
- `refresh_token`
- `code`
- `password`
- `otp`
- `api_key`
- `reset_token`
- `login_token`
- `session`

Do not redact only in application logs. Check CDN, WAF, ingress, reverse proxy, API gateway, APM, tracing, analytics, and crash reporting.

Prefer allowlisting fields permitted in logs instead of logging the full URL and trying to strip every known secret.

### 9.3 Analytics Should Receive Only Cleaned URLs

Do not send raw `location.href` to analytics if the URL may contain secrets or PII. Construct a clean page identifier:

~~~js
const safePage = window.location.origin + window.location.pathname;

analytics.track("page_view", {
  page: safePage
});
~~~

If queries contain non-sensitive filters that the product needs to analyze, allow only approved keys and strip unnecessary values. Never rely on a single generic regex to catch all secrets.

### 9.4 Error Reporting and Session Replay

Before sending telemetry:

- Strip Authorization headers, cookies, and sensitive request bodies.
- Redact URL queries via allowlist.
- Mask form fields containing passwords/OTPs.
- Do not capture reset/magic-link pages unless necessary.
- Restrict who can access replay recordings.
- Set appropriate retention.

## 10. Handling Secrets Already Exposed in URLs

If an access token, reset token, or API key is found in URLs/logs:

1. Identify the secret type, permission scope, and time of exposure.
2. Revoke or rotate the secret if possible.
3. Invalidate related sessions/token families per policy.
4. Identify systems that received the URL: CDN, proxy, application logs, APM, analytics, browser history.
5. Restrict log access permissions and delete/expire copies per retention procedures.
6. Check access logs for anomalous token reuse requests.
7. Fix the flow so secrets no longer appear in URLs.
8. Add redaction and regression tests.
9. Report the incident per organizational procedures if user data was affected.

Do not just delete the URL from browser history and consider the incident resolved. If the token remains valid, prioritize revocation/rotation.

## 11. Before-and-After Design Examples

### 11.1 Search API

Before:

~~~text
GET /search?query=browser&api_key=SECRET
~~~

After:

~~~http
GET /search?query=browser HTTP/1.1
Authorization: Bearer SECRET
~~~

Long-lived API keys should not be embedded in browser clients. If a browser needs API access, consider a BFF or scoped credentials.

### 11.2 Password Reset

Before:

~~~text
GET /reset?token=LONG_LIVED_TOKEN&new_password=...
~~~

After:

~~~text
GET /reset?token=SHORT_LIVED_ONE_TIME_CODE
  -> minimal confirmation page, does not consume token

POST /reset/complete
  body: one-time code + new password + CSRF proof
  -> server consumes token atomically, changes password, revokes sessions
  -> redirects to clean URL
~~~

GET causes no state changes. POST requires explicit user confirmation and has CSRF protection.

### 11.3 OAuth Callback

The callback query may contain an authorization code per the protocol:

~~~text
GET /oauth/callback?code=SHORT_LIVED_CODE&state=TRANSACTION_STATE
~~~

The backend/BFF verifies state, exchanges the code via a PKCE-bound transaction, and redirects to a clean URL. Do not allow the callback page to load analytics or third-party scripts before the exchange.

## 12. Testing Queries Containing Secrets

Use only synthetic tokens in lab environments. Never copy real secrets into test URLs or screenshots.

### 12.1 Check Referer

Create a lab page:

~~~text
https://app.example.test/demo?token=FAKE_SECRET_123
~~~

From that page, load one same-origin resource and one cross-origin resource. Observe the Referer header on the lab server.

Compare policies:

- `strict-origin-when-cross-origin`
- `no-referrer`
- `same-origin`
- `unsafe-url`

Verify that queries can appear in same-origin Referer headers but do not appear in cross-origin headers under the modern default policy.

### 12.2 Check Server/Proxy Logs

Send requests with a fake token in the query. Inspect:

- CDN/WAF logs.
- Reverse proxy access logs.
- Application access logs.
- APM/tracing.
- Analytics events.

Identify which layers log full URLs and enable redaction.

### 12.3 Check Cleaning Redirects

Open a lab reset link with a fake token. Verify:

- The handling page loads no third-party scripts.
- The token is not sent to analytics.
- The server does not consume the token on GET alone.
- After successful exchange/submission, the browser lands on a clean URL.
- Logs remain redacted for the initial request.

### 12.4 Check Caching

Verify reset/callback responses include `Cache-Control: no-store`. Verify Service Worker fetch handlers do not store secret-containing responses in Cache Storage.

### 12.5 Check OAuth Callbacks

Use a simulated authorization code and a lab PKCE transaction. Verify the code is single-use, state is checked, the callback loads no third-party resources, and the URL is cleaned after exchange.

## 13. Common Implementation Mistakes

### 13.1 Thinking HTTPS Makes Queries Secret

TLS protects data in transit; it does not hide URLs from browsers, servers, TLS-terminating proxies, or logs.

### 13.2 Setting Referrer-Policy Only While Keeping Tokens in URLs

Referrer-Policy does not erase history, access logs, analytics, or the initial request URL. Remove secrets from URLs.

### 13.3 Assuming Cross-Origin Always Receives Full Referer

Modern defaults usually send only the origin for cross-origin requests at the same security level. However, same-origin requests can receive full URLs, and other policies can relax restrictions. Check the actual policy.

### 13.4 Using Fragments to Hide Tokens

Fragments are not sent to the server in normal requests, yet can still be read by JavaScript, history, extensions, or telemetry. Do not use fragments as credential storage.

### 13.5 Using GET to Consume Reset Links

Link scanners can open URLs automatically. GET should not perform state-changing actions or consume tokens.

### 13.6 Redirecting and Assuming Logs Are Clean

The initial request may already have been logged. Redact at every layer and revoke secrets if exposed.

### 13.7 Putting Secrets into Analytics for Debugging

Do not send raw URLs or tokens to analytics, tracing, replay, or crash reports. Use unprivileged reference IDs and redacted data.

### 13.8 Moving Secrets to POST While Logging Bodies

Bodies can also be logged. Configure redaction and restrict log-read permissions.

### 13.9 Using Wildcards for Referrer-Policy

`unsafe-url` can send full URLs cross-origin. Choose the minimal necessary policy, typically `no-referrer` for secret-handling pages.

### 13.10 Allowing Arbitrary Redirects

`next` or `returnUrl` can be abused as an open redirect. Validate destinations and do not carry secrets to the new URL.

## 14. Review Process for URLs Containing Secrets

Before deploying flows to production:

1. List all query parameters and classify the data.
2. Identify any secrets currently sent via URLs.
3. Move credentials to Authorization headers or appropriate POST bodies.
4. Use random, short-lived, single-use, purpose-bound tokens when link-based flows are required.
5. Never consume reset/magic tokens via GET alone.
6. Use Authorization Code Flow with PKCE; never put access/refresh tokens in queries.
7. Set a strict Referrer-Policy for callback/reset pages.
8. Do not load third-party scripts before handling secrets and cleaning URLs.
9. Use server-side redirects to clean URLs after exchange.
10. Set Cache-Control: no-store on sensitive responses.
11. Redact queries, headers, and bodies across CDN/proxy/server/APM/analytics.
12. Do not write raw URLs into telemetry or session replay.
13. Validate CSRF for cookie-authenticated POSTs.
14. Check open redirects and redirect chains.
15. Have a revoke/rotate procedure when secrets leak.
16. Test Referer, history, logs, caching, and multi-hop navigation.

## 15. Review Checklist for Queries Containing Secrets

- [ ] No passwords, access tokens, refresh tokens, API keys, or session IDs in queries.
- [ ] OTPs, reset tokens, and magic-link tokens have short lifetimes and single use.
- [ ] Secrets are transmitted via appropriate bodies or headers.
- [ ] GET is not used to change state or consume tokens.
- [ ] Reset/magic links are not consumed by GET/link scanners.
- [ ] OAuth callbacks use short-lived authorization codes and PKCE.
- [ ] Implicit flow is not used to return access tokens in fragments.
- [ ] Referrer-Policy is explicitly configured.
- [ ] Secret-handling pages use `no-referrer` where appropriate.
- [ ] No third-party scripts load before exchange and URL cleanup.
- [ ] Redirects to clean URLs do not pass secrets to other destinations.
- [ ] Redirect targets are allowlisted to prevent open redirects.
- [ ] Sensitive responses use `Cache-Control: no-store`.
- [ ] Service Workers do not cache token/callback responses.
- [ ] CDN, WAF, proxies, app servers, and APMs all redact sensitive queries.
- [ ] Analytics and session replay do not collect raw URLs or tokens.
- [ ] Request bodies and Authorization headers are also redacted in logs.
- [ ] CSRF protection exists for cookie-authenticated endpoints.
- [ ] A revoke/rotate procedure exists if secrets have leaked.
- [ ] Same-origin and cross-origin Referer behaviors have been tested.
- [ ] Browser history, redirects, and logs have been tested in a lab environment.

## 16. Practice Exercises

Perform these in a lab application you control. Use only fake tokens; never put real credentials into URLs.

### Exercise 1: Observe Query Leakage

Create a URL with `token=FAKE_SECRET`. Send requests through your lab CDN/proxy and check which layers record the full URL. Note the points requiring redaction.

### Exercise 2: Compare Referrer-Policy

Create a page with a synthetic query and load same-origin/cross-origin resources. Try `no-referrer`, `same-origin`, `strict-origin-when-cross-origin`, and `unsafe-url`. Compare the Referer headers.

### Exercise 3: Move API Keys Out of Queries

Modify a lab endpoint from `?api_key=...` to an Authorization header or BFF. Verify API logs no longer contain credentials in the request target.

### Exercise 4: Reset Tokens and Link Scanners

Create a single-use reset token. Simulate a scanner sending GET multiple times. Confirm the token is consumed only after the user submits a confirmation POST.

### Exercise 5: Clean the URL

After exchanging a lab token, perform a server-side redirect to a clean URL. Confirm the destination page receives no secret via Referer and logs redacted the initial request.

### Exercise 6: OAuth Callback

Create a lab callback with simulated code/state. Verify state, PKCE exchange, single-use code, and clean redirect. Confirm the callback loads no third-party analytics prior to handling.

### Exercise 7: Cache and Service Worker

Configure sensitive responses with `Cache-Control: no-store`. Verify browser cache and Service Worker Cache Storage do not store token responses.

### Exercise 8: Incident Response

Simulate a fake token being written into access logs. Execute token revocation, locate log copies, verify redaction, and document the response procedure for next time.

## 17. Self-Check Questions

**1. Why can secrets in queries leak even when the URL uses HTTPS?**

HTTPS encrypts data only in transit. Browsers, receiving servers, TLS-terminating proxies, and logging systems can still see the URL.

**2. How do queries differ from fragments?**

Queries are sent in the HTTP request target; fragments are not sent in normal requests, yet can still be read by JavaScript and browser history.

**3. What does the default `strict-origin-when-cross-origin` send?**

Typically sends the full URL for same-origin requests, origin only for cross-origin requests at equal security level, and nothing on HTTPS-to-HTTP downgrades.

**4. Does Referrer-Policy remove queries from browser history?**

No. It controls only the information in the Referer header of outgoing requests.

**5. How should access tokens be transmitted?**

Via the Authorization header over TLS or kept server-side using a BFF; never place tokens in URLs.

**6. Why should reset tokens not be consumed by GET?**

Email security scanners or link previews may open the link automatically. GET should only render the page; POST after confirmation should consume the token.

**7. Can OAuth authorization codes appear in queries?**

Yes, under the Authorization Code Flow. Codes must be short-lived, single-use, bound to the redirect URI/client, and protected by PKCE/state.

**8. Does `history.replaceState()` erase secrets from server logs?**

No. It changes only the URL in the browser's current history entry.

**9. Is moving secrets to a POST body safe enough on its own?**

No. TLS, CSRF protection when using cookies, log redaction, cache policies, and telemetry access controls are still needed.

**10. What should be done first when a token is discovered in URL logs?**

Assess scope, revoke/rotate the token if still valid, restrict access and handle log copies, then fix the flow and add redaction.

## Key Takeaways

Query strings are appropriate for non-sensitive navigation parameters, not for storing credentials. Secrets in URLs can appear in history, request logs, analytics, and Referer; neither HTTPS nor redirects erase those copies. Move secrets to request bodies/headers or a BFF, use short-lived single-use tokens for link-based flows, configure Referrer-Policy and no-store, redact across every layer, and test actual leakage paths.

## References

- [RFC 9110: HTTP Semantics — Referer](https://www.rfc-editor.org/rfc/rfc9110.html)
- [W3C: Referrer Policy](https://www.w3.org/TR/referrer-policy/)
- [MDN: Referrer-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy)
- [MDN: Referer header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer)
- [RFC 6749: OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 7636: Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html)
- [RFC 9700: Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [OWASP: Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [OWASP: REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [OWASP: Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
