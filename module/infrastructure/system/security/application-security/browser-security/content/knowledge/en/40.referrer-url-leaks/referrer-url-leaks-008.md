# Minimizing Data in URLs: Limiting Leaks Through History, Referrers, and Logs

## Learning Objectives

After this lesson, learners will be able to:

1. Identify URL components and data that can leak via paths, queries, and redirects.
2. Explain why URLs frequently appear in browser history, bookmarks, Referer, server logs, proxies, CDNs, and analytics.
3. Classify data that should not be placed in URLs, including credentials, tokens, verification codes, and personal information.
4. Choose GET, POST, or server-side state based on purpose and data sensitivity.
5. Configure an appropriate Referrer-Policy and understand the differences between directives.
6. Design OAuth/OIDC callbacks and reset links to minimize how long secrets remain in URLs.
7. Clean URLs in the browser properly without confusing that with erasing already-recorded logs or history.
8. Redact sensitive queries/paths at reverse proxies, CDNs, WAFs, APMs, and analytics.
9. Prevent open redirects, URL injection, cache leakage, and full-URL error exposure.
10. Test referrer and URL leaks using DevTools, log tests, and a test matrix.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms, while practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. URLs are data traversing many browser and infrastructure layers. Minimizing sensitive information in URLs helps limit leaks via history, referrers, logs, analytics, and observability systems.

## 1. Why Is Data in URLs Easily Exposed?

URLs are designed to locate resources and can be saved, shared, logged, or sent along with requests. They are not a secret vault.

Example:

    https://shop.example.test/orders?customer=alice&token=secret-value

In this example, the token is in the query string. Even though the page uses HTTPS, the token can still appear in:

- Browser history and address-bar autocomplete lists.
- Bookmarks or URLs users copy to share.
- HTTP access logs at web servers, reverse proxies, CDNs, or WAFs.
- APM, distributed tracing, and error reporting systems.
- Analytics SDKs or third-party scripts reading location.href.
- The Referer header when the page navigates or loads other resources.
- Screenshots, screen recordings, clipboards, and customer support content.
- Logs written by the application itself during exceptions or debugging.

HTTPS encrypts data in transit between the corresponding TLS endpoints. HTTPS does not prevent browsers, servers, TLS-terminating proxies, or scripts running in the page from recording the URL.

### URLs Have Multiple Components

A URL has the general structure:

    https://user:password@example.test:8443/orders/123?tab=history#details

| Component | Example | Characteristics |
| --- | --- | --- |
| Scheme | https | Identifies the protocol |
| User information | user:password | Credentials embedded in the URL; avoid using |
| Host | example.test | Host or domain name |
| Port | 8443 | Connection port |
| Path | /orders/123 | Resource path; normally sent to the server |
| Query | ?tab=history | Request parameters; normally sent to the server |
| Fragment | #details | Client-side locator; not sent in normal HTTP requests |

Paths and queries commonly appear in request targets and infrastructure logs. Fragments are not sent in HTTP requests to the server, yet can still be stored by the browser in history and read by same-page JavaScript via location.hash or location.href.

Do not move a token from the query to the fragment and consider the problem solved. Fragments avoid some server logs and Referer headers, but can still be read by scripts, extensions, history, screenshots, or client-side code.

### User Information in URLs

Do not embed usernames/passwords in URLs:

    https://alice:password@example.test/

Doing so can cause credentials to appear in history, logs, monitoring tools, or UI elements. Modern browsers and URL libraries also enforce specific rules for handling user information. Use authentication mechanisms designed for HTTP/applications rather than embedding credentials in URLs.

## 2. What Data Should Not Be Placed in URLs?

Avoid placing the following in paths or queries:

- Passwords, PINs, and security answers.
- Access tokens, refresh tokens, session IDs, and API keys.
- OTP codes or recovery codes that can be used for authentication.
- Password-reset tokens or actionable invitation tokens.
- Payment details, account numbers, and sensitive identifying data.
- Emails, phone numbers, addresses, or personal data unless meant to be public.
- Internal data, customer names, or order details that do not need to appear in URLs.
- Search terms that could contain health, financial, or confidential business information.

Even if a value is encrypted or hashed, the URL may still contain a stable identifier capable of linking activity. Hashing does not automatically make data anonymous.

### Distinguishing Routing Data from Secret Data

Information suitable for URLs is generally routing data or non-sensitive UI state:

    /products/keyboard
    /catalog?category=office&page=2
    /help/shipping

Unsuitable information:

    /reset?token=long-lived-secret
    /account?access_token=...
    /invoice?card_number=...
    /search?q=medical-diagnosis-and-personal-details

A resource ID in a path is not necessarily secret, yet the backend must still verify authorization. Hard-to-guess URLs do not replace access control.

### Do Not Treat Hard-to-Guess URLs as Access Control

UUIDs or random strings can reduce URL guessability, but if anyone holding the URL can read the data, it remains a bearer capability. For URLs granting access, enforce TTL, scope, revocation, auditing, and intentional sharing mechanisms. For account resources, always authenticate and check permissions on the server.

## 3. Where URLs Can Appear

### Browser History and Sync

Browsers normally save visited URLs in history. Users can:

- Reopen URLs from history.
- Find URLs via the address bar.
- Sync history across devices.
- Copy URLs to the clipboard.
- Share URLs via chat, email, or support tickets.

Private browsing usually limits persistent history storage after closing the session, but does not prevent scripts or infrastructure systems from observing URLs during use.

### Referer Header

When a browser loads resources or navigates from one page to another, it can send the HTTP Referer header containing information about the source page. The HTTP header name is spelled Referer, even though the JavaScript property is referrer.

Depending on Referrer-Policy, the value may include:

- Origin.
- Origin plus path.
- Origin plus path and query.
- No referrer.

Fragments and user information are excluded from Referer per referrer-processing rules, yet sensitive queries/paths can still be sent if the policy allows.

### Servers, Proxies, and CDNs

The request target usually contains path and query. Many default access logs record the URL or request URI. Reverse proxies, CDNs, WAFs, and load balancers may also record request metadata.

Even if the application does not log queries, the URL can still reside in logs of upstream infrastructure.

### Analytics, APM, and Error Reporting

SDKs may automatically collect page URLs, routes, query parameters, or navigation events. Error reports frequently attach location.href to aid reproduction.

If a URL contains tokens or PII, sending telemetry can spread that data to third-party vendors and external storage systems.

### Redirects and Support Systems

A URL can pass through multiple redirects. Each hop can generate logs or forward referrers according to the active policy. Users may also take screenshots, send links, or paste URLs into tickets.

Do not inspect only the final page. Check all callbacks, redirects, proxies, and telemetry in the flow.

## 4. GET and POST: Choosing the Right Place for Data

### GET Is for Queries and Navigation

GET is suited for reading resources and representing bookmarkable/shareable state:

    GET /api/products?category=books&page=2

Do not put secrets in queries merely because an endpoint is an API. Query strings can still be logged or sent via Referer.

### POST Can Reduce Data Exposure via URLs

POST normally sends data in the request body:

    POST /api/session
    Content-Type: application/json

    {
      "email": "user@example.test",
      "password": "..."
    }

Bodies do not appear in URLs, browser history, or Referer. However, POST does not automatically make data safe:

- TLS is still needed to protect data in transit.
- Servers, WAFs, proxies, or APMs may record request bodies if configured to capture them.
- Browser DevTools can display payloads during debugging sessions.
- XSS can read data before it is sent.
- CSRF still needs handling if the request relies on session cookies.
- Caching and retries must be designed properly.

Do not move secrets from queries to bodies and then neglect log redaction, access control, and transport security.

### Do Not Use GET for State-Changing Operations

Never perform actions like changing an email, deleting an account, processing payment, or resetting a password via GET. GET can be prefetched, crawled, scanned by link scanners, or reopened by the browser.

Use methods with appropriate semantics—typically POST/PATCH/DELETE—along with authentication, authorization, and CSRF defenses if cookies are used.

### Post/Redirect/Get Pattern

After handling a POST successfully, the server can return a redirect so the browser navigates to a clean URL:

    POST /checkout/confirm
          |
          v
    Server processes and saves result
          |
          v
    303 See Other
    Location: /orders/123/confirmation
          |
          v
    GET /orders/123/confirmation

Redirects prevent form resubmission on reload and keep POST data out of URLs. Do not use queries in Location to pass tokens or personal data to the destination page.

## 5. Replacing Sensitive Data with Server-Side State

Instead of carrying full state or credentials in the URL, store sensitive state server-side and use an appropriate session identifier.

Example:

1. Browser submits data via POST to the server.
2. Server authenticates, checks permissions, and stores state.
3. Server binds the state to the session or a bounded random reference.
4. Browser is redirected to a clean URL.
5. Destination page reads the data from the server after authentication.

### Session Cookies

For session-based web applications, cookies should be configured according to requirements:

    Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax

Adjust this example to match your domain, architecture, and authentication flow. A `__Host-` cookie must use Secure, Path=/, and have no Domain attribute.

Session IDs should be random opaque values containing no readable user info or permissions. The server maintains state and supports revocation/rotation.

### Opaque References

If a URL is needed to open a temporary resource, a random reference can be used:

    /share/7a4c...opaque-reference

Yet this reference can act as a bearer capability. Require:

- Sufficiently high entropy.
- Narrow permission scope.
- Appropriate TTL.
- Revocation capability.
- Usage count limits if needed.
- Protection against accessing other resources via IDOR.
- No logging of raw references if they grant access.

If the URL leaks, others can use the reference while it remains valid. Opaque does not mean harmless.

## 6. Referrer-Policy Controls Outbound Data

Referrer-Policy specifies how much information the browser sends in the Referer header when loading resources or navigating. It is an important control for reducing URL leakage.

HTTP header:

    Referrer-Policy: strict-origin-when-cross-origin

This is the common default in modern browsers, though applications should declare it explicitly so behavior does not rest on assumptions about defaults.

### Common Directives

| Directive | Same origin | Cross-origin | HTTPS to HTTP |
| --- | --- | --- | --- |
| no-referrer | Do not send | Do not send | Do not send |
| same-origin | Send full URL | Do not send | Do not send |
| origin | Send origin only | Send origin only | Send origin only |
| strict-origin | Send origin only | Send origin only | Do not send |
| origin-when-cross-origin | Full URL | Send origin only | Send origin only |
| strict-origin-when-cross-origin | Full URL | Send origin only | Do not send |
| no-referrer-when-downgrade | Full URL | Full URL | Do not send |
| unsafe-url | Full URL | Full URL | Full URL |

Full URL in the table may contain path and query, excluding fragments and user information.

### no-referrer

Does not send Referer:

    Referrer-Policy: no-referrer

Suitable for pages with sensitive data, callback pages, or reset token flows when referrers are unnecessary. Verify business and analytics requirements before applying.

### same-origin

Sends referrer only when requests are same-origin. Cross-origin requests receive no Referer.

This policy is useful when keeping internal referrers while avoiding disclosing internal URLs to external websites.

### strict-origin-when-cross-origin

For same-origin requests, the browser can send the full URL. For cross-origin, it sends only the origin. When downgrading from HTTPS to HTTP, it sends no referrer.

This policy reduces path/query leaks to other origins, yet does not protect sensitive queries in same-origin requests. If the current page has a secret in its URL, same-origin requests can still cause the full URL to appear in Referer.

### unsafe-url

unsafe-url can send the full URL even when navigating from HTTPS to HTTP. Never use it on pages with sensitive data. It can disclose paths and queries to destination origins.

## 7. Where Should Referrer-Policy Be Set?

### HTTP Response Header

Recommended server configuration:

    Referrer-Policy: strict-origin-when-cross-origin

Or a stricter policy for sensitive pages:

    Referrer-Policy: no-referrer

The header applies to the document and requests initiated by that document according to browser rules. Configure a global policy on the server and stricter policies on sensitive routes.

### Meta Element

Can be declared in head:

    <meta name="referrer" content="no-referrer">

Meta is helpful when headers cannot be adjusted immediately, though HTTP response headers are the clearer administrative control. Place meta early in head, before resources or navigations that could fire.

### The referrerpolicy Attribute

Some elements support the referrerpolicy attribute:

    <a
      href="https://external.example.test/"
      referrerpolicy="no-referrer">
      Open external page
    </a>

For links that should not send a referrer, you can use:

    <a
      href="https://external.example.test/"
      rel="noreferrer">
      Open external page
    </a>

rel="noreferrer" prevents sending a referrer and behaves equivalently to noopener for that link. It is useful when opening external content in a new tab.

### Fetch API

You can specify referrerPolicy for a single request:

    fetch("/api/status", {
      method: "GET",
      referrerPolicy: "no-referrer"
    });

Not all APIs or requests allow applications to set an arbitrary Referer header. The browser controls this header; use Referrer-Policy rather than attempting to set Referer manually.

### document.referrer

The destination page can read document.referrer, though the value depends on policy and navigation context. It may be the full URL, origin only, or an empty string.

Do not use document.referrer as proof of authentication or a required data source. Users can navigate directly, policies can suppress referrers, and browsers may alter behavior.

## 8. Referrer-Policy Does Not Erase URLs Everywhere

Referrer-Policy controls only the referrer the browser sends with requests/navigations. It does not:

- Delete URLs from browser history.
- Remove queries from already-written access logs.
- Prevent the server from receiving the path/query of direct requests.
- Stop same-page scripts from reading location.href.
- Stop extensions or endpoint tools from recording URLs.
- Automatically redact analytics or APM.
- Remove URLs from clipboards, screenshots, or support tickets.
- Prevent applications from explicitly sending URLs via fetch/beacon.

Therefore, remove secrets from URLs rather than needing to rely on Referrer-Policy. The policy is a propagation-reduction layer, not a way to sanitize the data source.

### Redirects Do Not Automatically Erase Exposed Data

If the first URL contains a token and the server redirects to a clean URL, the token may still have appeared in:

- Request logs for the first URL.
- Browser history or telemetry.
- Referrer per the next request's policy.
- Error reports or traces.

Redirects only change the current URL or generate a subsequent request. They do not recall copies already recorded.

## 9. OAuth and OIDC Callbacks: An Exception Requiring Careful Handling

The OAuth Authorization Code Flow typically returns an authorization code and state to the redirect URI via query string, depending on response mode. This is an intentional protocol exception, not a license to place access tokens or refresh tokens in URLs.

Example callback:

    https://app.example.test/oauth/callback?code=SHORT_LIVED_CODE&state=RANDOM_STATE

### Protecting Authorization Codes

- Use Authorization Code Flow.
- For public clients like SPAs, use PKCE.
- Use state for CSRF protection bound to the initiated login transaction.
- Use redirect URIs matching registered URIs exactly.
- Codes must be short-lived, single-use, and bound to client/redirect URI per the protocol.
- Verify state before completing the flow.
- Never write raw codes or state to logs/analytics.
- Do not load unnecessary third-party scripts on the callback page.
- Exchange the code for tokens over the appropriate channel, then navigate to a clean URL.

### Do Not Place Access Tokens in Queries

Never use implicit-style URLs such as:

    https://app.example.test/callback?access_token=LONG_LIVED_TOKEN

Bearer tokens in URLs can leak via history, logs, and referrers. Use modern flows aligned with OAuth security best practices.

### Cleaning Callback URLs

After saving required state and handling the callback safely, the application can replace the current URL with a clean route:

    history.replaceState(
      null,
      "",
      "/dashboard"
    );

In SPAs, call this only after reading and handling the required callback parameters. This reduces how long tokens/codes stay visible in the address bar and current history entry.

replaceState does not remove requests that already reached the server, logs, APMs, screenshots, or previously collected telemetry. The callback server must still redact queries directly at the logging layer.

### Callback Pages Should Be Minimal

Callback pages should:

- Return Referrer-Policy: no-referrer.
- Load no analytics, ads, or third-party scripts.
- Never render code/state into the DOM.
- Never include queries in error messages.
- Never redirect to arbitrary URLs specified by query parameters.
- Handle errors with generic error codes and correlation IDs.

When using a BFF, the server can receive the callback, exchange the code on the backend, issue a session cookie, and redirect the browser to a clean URL. This keeps access tokens out of browser JavaScript.

## 10. Password-Reset and Invitation Links

Some email flows require a link with a token to prove the recipient owns the email or authorize a password reset. A token in a URL is a sensitive capability, so risk must be bounded.

Example:

    https://app.example.test/reset-password?token=ONE_TIME_SECRET

If the design requires tokens in links:

- Tokens have high entropy and single use.
- Short TTL, strictly scoped to the intended purpose.
- Store token hashes server-side where appropriate.
- Bind the token to the user and action.
- Allow revoking tokens when issuing new tokens or changing passwords.
- Never record queries in access logs, APM, or analytics.
- Reset pages return Referrer-Policy: no-referrer.
- Avoid loading unnecessary third-party images, scripts, fonts, or widgets.
- Never include tokens in subsequent redirect URLs.

### Do Not Consume Tokens on GET Alone

Email security scanners, link previews, or gateways may fetch URLs automatically before the user clicks. If GET immediately consumes the token, the link can become invalid before the real user opens it.

A common design:

1. GET opens a confirmation page and performs preliminary token checks without changing the password.
2. The page displays a form requiring the user to actively enter a new password.
3. POST submits the token along with the updated data.
4. Server verifies the token, session/CSRF per design, and consumes the token once transactionally.
5. Server revokes appropriate sessions and redirects to a clean URL.

Never use GET to change passwords, confirm payments, or perform sensitive actions.

### Minimize How Long Tokens Remain on the Page

Reset pages should use a no-referrer policy and have no third-party scripts. You can replace the current URL with a clean route after preserving the token in the necessary handling flow, while ensuring the POST form can still submit the token safely.

Never keep tokens in localStorage or analytics. Never put tokens in DOM text or error reports.

## 11. URL Parameters and Open Redirects

An endpoint often receives a destination URL from a query:

    /redirect?next=https://external.example.test/

If the server navigates to arbitrary URLs, attackers can create open redirects. These redirects can be used to deceive users, leak codes/tokens via tampered callbacks, or build hard-to-control redirect chains.

### Use Route Allowlists

Prefer mapping an internal key to a route:

    const destinations = {
      dashboard: "/dashboard",
      orders: "/orders"
    };

    const key = new URL(location.href).searchParams.get("next");
    const destination = destinations[key] ?? "/dashboard";

If URLs must be accepted, parse them with the URL API and verify exact origin matches:

    const target = new URL(candidate, location.origin);

    if (target.origin !== location.origin) {
      throw new Error("External redirect is not allowed");
    }

Do not use naive string checks like startsWith("/") without accounting for backslashes, encoding, and URL parser behavior. Ideally, use internal route identifiers instead of accepting arbitrary URLs.

### Do Not Put Tokens in Redirect Targets

Never append queries containing access tokens, session IDs, or reset tokens into Location headers. If state must span a redirect step, store it server-side or use a controlled short-lived reference.

## 12. Cleaning URLs Properly in the Browser

### URLSearchParams

When constructing queries for non-sensitive data, use URLSearchParams:

    const url = new URL("/catalog", location.origin);
    url.searchParams.set("category", "books");
    url.searchParams.set("page", "2");

    location.assign(url);

URLSearchParams handles parameter encoding properly and avoids manual string concatenation. It does not make data secret.

### history.replaceState()

After handling a temporary query, you can replace the current URL:

    const url = new URL(location.href);
    url.searchParams.delete("campaign");
    url.searchParams.delete("temporary_code");

    history.replaceState(
      history.state,
      "",
      url.pathname + url.search + url.hash
    );

Retain only necessary parameters. If the route holds state needed by the application, save that state safely before replacing the URL.

### replaceState Has Limitations

replaceState:

- Changes the URL of the current history entry.
- Generates no new navigation request.
- Does not erase already-written server logs or proxy logs.
- Does not recall copied URLs or URLs sent in Referer.
- Does not erase data already read by other scripts.
- Does not guarantee removal of synced copies or telemetry records.

Therefore, cleaning URLs is a downstream exposure-reduction measure. Initial designs must still avoid putting secrets in URLs.

### Do Not Use location.hash as a Secret Vault

Fragments are not sent in normal HTTP requests, yet same-origin scripts can read them and browsers save them in history. Some SDKs read the entire location.href. Never put long-lived tokens or personal data in fragments.

## 13. Redaction Across Servers, Proxies, and Observability

Applications must know which layers record URLs:

    Browser
      |
      v
    CDN / WAF
      |
      v
    Reverse proxy / Load balancer
      |
      v
    Web server
      |
      v
    Application
      |
      +--> APM / tracing
      +--> Analytics
      +--> Error reporting

Each layer can store request URLs or query parameters.

### Access Logs

Do not log raw queries for every endpoint if queries may contain sensitive data. Choose a log format containing only:

- Method.
- Route template or normalized path.
- Status code.
- Duration.
- Correlation ID.
- Pseudonymous user/tenant identifier when needed.

For example, instead of logging:

    GET /reset-password?token=ONE_TIME_SECRET

log:

    GET /reset-password [query_redacted]

Or use route templates and record that the request had a query without storing values.

### Allowlist-Based Redaction

Prefer logging only permitted query parameters, such as page or category. Other parameters are stripped or redacted by default.

Do not rely solely on denylists of names like token, password, or secret because attackers or developers might use other names such as key, code, auth, session, credential, or put sensitive data in the path.

### Paths Can Also Be Sensitive

Example:

    /users/alice@example.test/invoices/123

Emails in paths can appear in logs and referrers. Use route templates:

    /users/:userId/invoices/:invoiceId

Log pseudonymized IDs or route templates when actual values are unnecessary.

### APM and Distributed Tracing

Inspect attributes such as http.url, url.full, url.query, request.target, and span names. Field names vary across agents and telemetry standards.

Redact at the collector or instrumentation before data is sent to vendors. Redacting only in dashboards is too late if raw URLs have already been ingested and stored.

### Analytics and Error Reporting

Do not send intact location.href if queries may contain secrets or PII. Construct page identifiers from route templates:

    /orders/:orderId

instead of:

    /orders/123?customerEmail=alice@example.test

For SPAs, audit page_view, route_change, exception contexts, breadcrumbs, and replay tools.

### Retention and Access Controls

When sensitive URLs have been logged:

- Restrict who can access logs.
- Shorten retention where appropriate.
- Delete or redact copies according to data governance procedures.
- Check copies in CDNs, backups, archives, and vendors.
- Revoke credentials if the URL contained usable secrets.

## 14. Caching and Sensitive URLs

Query strings are typically part of the cache key. If a URL contains private data, caches may store responses under that key or improperly share responses across users if cache keys are misconfigured.

For sensitive responses:

    Cache-Control: no-store

no-store instructs HTTP caches not to store the response per HTTP caching rules. It does not erase request URLs from access logs, history, or APM.

Do not rely on query tokens to isolate caches. If a response depends on a session or Authorization, design explicit cache policies and cache keys; avoid shared caches for personalized responses unless isolation is guaranteed.

### Redirect Responses

Redirects containing Location can carry sensitive data if the application appends queries to the destination URL. Inspect 301, 302, 303, 307, and 308 responses in Network; do not inspect only the final URL.

## 15. Supporting Headers and Mechanisms

### Referrer-Policy

Reduces source-page information sent on subsequent requests:

    Referrer-Policy: strict-origin-when-cross-origin

For callback or secret-handling pages:

    Referrer-Policy: no-referrer

### Cache-Control

For responses containing sensitive data:

    Cache-Control: no-store

### Content Security Policy

Limits scripts and endpoints to reduce the risk of unwanted SDKs reading URLs and exfiltrating them:

    Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self'

Actual policies must fit required resources; this example illustrates a strict configuration.

CSP does not stop browser history or server access logs from storing URLs. It helps restrict certain script exfiltration paths.

### X-Content-Type-Options and Other Security Headers

Other security headers remain important for applications, yet do not directly strip URLs from logs/referrers. Clarify the exact purpose of each header rather than expecting one header to solve all leakage types.

## 16. Testing URL Leaks with DevTools

Perform in local/staging environments with synthetic data. Never put production tokens into URLs for testing.

### Step 1 — Inspect URLs and Network

1. Open DevTools → Network.
2. Walk through login, search, reset, or test callback flows.
3. Inspect Request URLs, query strings, and redirect chains.
4. Inspect request bodies separately.
5. Verify no access tokens, refresh tokens, session IDs, or unnecessary PII appear in URLs.

### Step 2 — Inspect Referer

1. Create a test page with a synthetic path/query containing no real secrets.
2. From that page, load a same-origin resource and a cross-origin resource you control.
3. Observe Request Headers → Referer.
4. Test strict-origin-when-cross-origin, same-origin, and no-referrer policies.
5. Check document.referrer on the destination page.

Compare results by scheme, origin, and downgrade. Never look at only a same-origin case and conclude cross-origin is protected.

### Step 3 — Inspect History and replaceState

1. Open a test route with a non-sensitive query.
2. Process the query in the application.
3. Call history.replaceState() to remove temporary parameters.
4. Inspect the address bar and current history entry.
5. Confirm the operation does not delete previously created requests/logs.

### Step 4 — Inspect Logs and Telemetry

1. Send a test request with a synthetic query marker like test_marker=URL_LEAK_CHECK.
2. Check CDN/WAF/proxy/web server logs.
3. Check APM spans and analytics events.
4. Verify the marker is redacted or only the route template is stored.
5. Verify error reports do not contain the full URL.

### Step 5 — Inspect OAuth/Reset Callbacks

1. Use a simulated authorization code and reset token in staging.
2. Verify the callback page loads no third-party scripts.
3. Check Referrer-Policy.
4. Verify queries are not recorded in logs.
5. Confirm tokens/codes are not consumed by GET previews alone.
6. After processing, confirm redirection to a clean URL.

### Test Matrix

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| Non-sensitive query | page=2, category=books | URL can be preserved for bookmarking |
| Secret in query | Fake token in query | Removed from design or rejected |
| Secret in path | Email/user identifier in path | Route/log normalized or pseudonymized |
| HTTPS same-origin referrer | strict-origin-when-cross-origin policy | Can send full URL same-origin |
| HTTPS cross-origin referrer | strict-origin-when-cross-origin policy | Sends origin only |
| HTTPS to HTTP | strict-origin-when-cross-origin policy | Sends no referrer |
| no-referrer | Navigation/requests from sensitive page | No Referer |
| unsafe-url | Isolated test environment | Observe full-URL exposure risk; never use in production |
| Fragment | Value after `#` | Not sent in normal HTTP requests, yet readable by scripts |
| replaceState | Strip query after callback | Clean address bar; earlier logs still exist |
| OAuth callback | Simulated code/state | Short-lived, single-use code; logs redacted; clean URL after handling |
| Reset link scanner | GET preview | Does not consume token or change password |
| POST body | Test data in body | Absent from URL; body logging still controlled |
| Access log | Test query marker | Sensitive values redacted |
| APM/analytics | Route with query marker | Raw queries not ingested when unnecessary |
| Sensitive response cache | Private response | Cache-Control no-store |
| Open redirect | next pointing to off-allowlist origin | Server rejects or uses internal route key |

## 17. Incident Response When URLs Already Contain Secrets

If tokens, password-reset codes, or session identifiers are found in URLs:

1. Identify the URL, data type, duration of exposure, and where it appeared.
2. Revoke sessions/tokens or invalidate one-time links if credentials remain usable.
3. Audit access logs, proxies, CDNs, WAFs, APMs, analytics, error reports, and backups.
4. Restrict log access and trigger deletion/redaction of copies per policy.
5. Fix the endpoint to stop issuing secrets in URLs or minimize TTL/scope if required by protocol.
6. Set an appropriate Referrer-Policy and remove third-party scripts from sensitive pages.
7. Update log redaction across all layers before data continues being ingested.
8. Inspect redirect chains, cache keys, and response cache policies.
9. Add regression tests for URLs, Referer, and logs.
10. Assess whether credentials were used unauthorizedly or personal data was shared out of scope.

Never simply delete the query in the browser and conclude the incident is handled. Copies in logs, history sync, telemetry, or vendor systems may still exist.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking HTTPS keeps URLs secret | URLs still appear in browsers and TLS-terminating endpoints | Do not put secrets in URLs |
| Avoiding queries only while leaving secrets in paths | Paths can still be logged and sent in Referer | Remove secrets from both paths and queries |
| Moving tokens to fragments and assuming safety | Scripts/history can still read fragments | Do not use URLs as token storage |
| Thinking POST bodies cannot be logged | Proxies/APMs can capture bodies | Redact bodies and protect telemetry |
| Using GET to change state | Prefetch/crawlers can trigger actions | Use POST/PATCH/DELETE and CSRF defenses |
| Setting Referrer-Policy only on destination pages | Requests already left the source page under another policy | Configure policies on source documents |
| Using strict-origin-when-cross-origin while keeping secrets in queries | Same-origin requests can send full URLs in Referer | Remove secrets from URLs or use no-referrer |
| Using unsafe-url | Exposes full URLs even on downgrade | Use a stricter policy |
| Thinking no-referrer deletes history and logs | Only the Referer header is controlled | Redact logs and avoid URL secrets from the start |
| Calling replaceState and thinking secrets vanished | Earlier logs/telemetry may still store them | Redact server-side and shorten exposure duration |
| Redacting only in dashboards | Raw URLs were already ingested into APM | Redact before sending/ingesting |
| Using only denylists of parameter names | Secrets can hide under other names or in paths | Allowlist log fields and route templates |
| Using reset link GETs to change passwords | Scanners can consume links | GET renders only; POST confirms the action |
| Trusting UUIDs as access control | Anyone with the URL can still access it | Authenticate, authorize, and enforce TTL and revocation |
| Redirecting to URLs dictated by queries | Open redirects and code/token leaks | Allowlist routes or exact origins |
| Not auditing analytics SDK URLs | Queries/PII can be sent to third parties | Audit page_view, breadcrumbs, and error contexts |

## 19. Reinforcement Questions

**Question 1.** Why should access tokens not be placed in query strings?

**Answer:** Queries can appear in history, Referer, access logs, proxies, APMs, analytics, and copies shared by users. Tokens can be used while still valid.

**Question 2.** Are fragments sent in HTTP requests?

**Answer:** Fragments are normally not sent to the server, yet same-page JavaScript and browser history can still read/store them. Do not use fragments as a secret vault.

**Question 3.** What does Referrer-Policy no-referrer do?

**Answer:** It stops the browser from sending Referer on requests/navigations governed by that policy. It does not erase history, logs, or data already collected by scripts.

**Question 4.** Does strict-origin-when-cross-origin ever send full URLs?

**Answer:** It can send full URLs for same-origin requests; it sends only the origin for cross-origin requests and sends nothing on HTTPS-to-HTTP downgrades.

**Question 5.** Does POST guarantee request bodies are never logged?

**Answer:** No. Proxies, WAFs, servers, or APMs can capture bodies if configured. Redaction and TLS are still required.

**Question 6.** Does history.replaceState() erase tokens from access logs?

**Answer:** No. It changes only the URL of the current history entry in the browser, without deleting previously recorded requests or copies.

**Question 7.** Why should password-reset links not consume tokens on GET alone?

**Answer:** Email scanners or link previews can fetch URLs automatically. Use GET to render the page and intentional POST to consume tokens/change state.

**Question 8.** Can OAuth callbacks contain authorization codes in queries?

**Answer:** Yes, under the Authorization Code Flow, though codes must be short-lived, single-use, protected by state/PKCE, and exchanged safely; never put long-lived access tokens in URLs.

**Question 9.** Why must redaction happen at CDNs/proxies/APMs?

**Answer:** These layers can record URLs before requests reach the application. Redacting only in dashboards is too late if raw data has already been ingested.

**Question 10.** Do hard-to-guess UUIDs replace authorization?

**Answer:** No. If anyone holding the UUID can gain access, it remains a capability. The server must authenticate and check permissions.

## 20. Summary

URLs are frequently stored and transmitted across browser history, Referer, server logs, proxies, CDNs, APMs, analytics, and support systems. Paths and queries are normally sent to the server; fragments are not sent in normal HTTP requests yet can still be read by JavaScript and browser history. Never put passwords, access/refresh tokens, session IDs, OTPs, or sensitive personal data in URLs.

Use GET for non-sensitive queries, POST for data sent in bodies, and server-side state for sensitive state. POST does not automatically protect bodies from logging or XSS. Use an appropriate Referrer-Policy, typically strict-origin-when-cross-origin for normal applications and no-referrer for sensitive callbacks/reset pages. This policy reduces Referer exposure but does not erase history or logs.

For OAuth/OIDC callbacks and reset links, limit TTL, enforce single use, verify state/PKCE, avoid third-party scripts, redact queries, and redirect to clean URLs after handling. Configure redaction at CDNs, proxies, servers, APMs, and analytics; audit paths, queries, redirect chains, and request bodies. history.replaceState() cleans only the URL displayed in the browser and does not recall copies recorded earlier.

## References

1. [W3C — Referrer Policy](https://www.w3.org/TR/referrer-policy/): algorithms and policies controlling Referer.
2. [MDN — Referrer-Policy HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): directives, examples, and implementation.
3. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics of methods, request targets, Referer, and responses.
4. [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization code flow, redirect URIs, and token endpoints.
5. [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security practices and reducing token leakage.
6. [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): state, nonce, ID tokens, and callback flows.
7. [OWASP — Information Exposure Through Query Strings in URL](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url): risks of information exposure via query strings.
8. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): designing reset links and password reset tokens.
