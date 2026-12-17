# HTTP Request/Response, Methods, Status Codes, and Security-Related Headers

## Learning Objectives

After this lesson, you will be able to:

- Read an HTTP exchange consisting of a request, response, method, path, query, headers, body, and status code.
- Explain the difference between **safe methods**, **idempotent methods**, and requirements for authentication/authorization.
- Interpret common status codes from a security testing perspective without assuming a system is secure solely from the returned number.
- Recognize the role and limitations of headers and cookies related to TLS, content protection, caching, login sessions, CORS, and browser policies.
- Read requests/responses in OWASP ZAP, correlate them with configuration locations in source code when using Semgrep/CodeQL, and verify false positives before adding checks to CI/CD.

## 1. How Does HTTP Relate to SAST and DAST?

HTTP (Hypertext Transfer Protocol) is a protocol for exchanging requests and responses between a client and a server, commonly used for the web and APIs. The client can be a browser, a mobile app, another service, or a testing tool. An exchange consists of a **request** sent by the client and a **response** returned by the server; in practice, it may pass through a reverse proxy, API gateway, CDN, load balancer, or WAF.

In the **DEVSECOPS_SAST_DAST** module, HTTP is the bridge between the two approaches:

- **SAST** tools such as Semgrep and CodeQL inspect processing paths in source code: routes, authentication middleware, cookie assignment, response header configuration, redirect decisions, data manipulation, and input handling. SAST can identify risky patterns in code, but may not know the final configuration once the system is deployed.
- **DAST** tools such as OWASP ZAP send or observe HTTP(S) requests and record actual responses, thereby detecting signs of flaws in the running application, such as missing protective headers or endpoints returning data without proper authorization. Results are limited by the environment, paths, methods, and roles the tool actually reaches.

**Key takeaway:** An HTTP response is **observed evidence at a specific point in time and context**. It does not represent every route, user, browser, or environment. When correlating SAST/DAST, you must record the endpoint, method, URL, deployment version, authentication state, and intermediary configuration.

## 2. Request and Response Structure

### 2.1. HTTP Request Example

A logged-in client sends a request to create a test order to the staging environment:

~~~http
POST /api/orders?source=web HTTP/1.1
Host: shop-staging.example.test
Accept: application/json
Content-Type: application/json
Authorization: Bearer <REDACTED_TEST_TOKEN>
Origin: https://shop-staging.example.test
Content-Length: 36

{"productId":"SKU-123","quantity":1}
~~~

Message breakdown:

| Component | Example | Meaning and What to Check |
|---|---|---|
| Method | POST | Action the client requests the server to process; does not by itself determine safety or access permissions |
| Path | /api/orders | Target resource/route; must be within the authorized DAST scope |
| Query string | source=web | Parameters in the URL, which may appear in logs, history, or intermediary systems |
| Version | HTTP/1.1 | How the request is presented in the example; HTTP/2 and HTTP/3 use different transport framing |
| Host | shop-staging.example.test | Specifies the authority/virtual host in HTTP/1.1; very important when checking target scope |
| Accept | application/json | Response format the client can accept |
| Content-Type | application/json | Format of the body the client sends; the server still needs to validate the data rather than trusting this label |
| Authorization | Bearer ... | Authentication credential; only use test tokens and redact them in logs, screenshots, and reports |
| Origin | https://shop-staging.example.test | Source originating the request, important for CORS/CSRF; cannot be treated as authentication evidence |
| Body | Product and quantity JSON | Data requiring validation, authorization, and business logic controls |

The **blank line** marks the boundary between headers and body. A body is not required in every request. Header names are **case-insensitive**; some headers allow multiple values, but not all headers can be combined with commas by default (especially Set-Cookie).

In a browser, a URL typically takes the form:

~~~text
https://shop-staging.example.test:443/api/orders?source=web#summary
scheme:   https
host:     shop-staging.example.test
port:     443
path:     /api/orders
query:    source=web
fragment: summary
~~~

The **fragment** after `#` is processed by the browser on the client side and is not included in the standard HTTP request-target sent to the server. The **https** scheme indicates HTTP over TLS; TLS protects the transport channel, but does not replace authentication, authorization, validation, or business logic controls. Port 443 is the default HTTPS port and is usually omitted from the URL.

**Note on HTTP/2 and HTTP/3:** These two versions do not transmit a text-based request line like HTTP/1.1. Equivalent information is represented using pseudo-headers such as **:method**, **:scheme**, **:authority**, **:path**, and regular headers. Proxies such as ZAP may display a decoded or reconstructed human-readable HTTP view. Do not confuse the tool's display with the actual bytes on the wire.

### 2.2. HTTP Response Example

The server processes the request successfully and returns a new resource:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json; charset=utf-8
Location: /api/orders/ORD-1001
Cache-Control: no-store
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Content-Length: 36

{"id":"ORD-1001","status":"pending"}
~~~

- **201 Created** indicates the request was processed successfully and created a resource according to HTTP semantics; it does not prove that authorization or business checks are all correct.
- **Location** may point to the created resource. A redirect target or location influenced by user input must still be controlled.
- **Cache-Control: no-store** instructs caches not to store the corresponding request/response; appropriate for sensitive data, though it does not by itself eliminate all leakage paths.
- **X-Content-Type-Options: nosniff** instructs the browser to strictly follow the content type in supported contexts, reducing certain MIME sniffing risks.
- **Body** contains the data returned by the server. The data must be checked against the current role to detect unauthorized access.

The example is abbreviated; real servers may send additional headers such as Date or others. Content-Length in both examples is **36 bytes**, calculated from the corresponding ASCII body; in real applications, let the HTTP library determine framing and exact length automatically rather than setting it manually.

### 2.3. HTTP Is Inherently Stateless Across Sessions

Each request contains the information needed to process it, while login state is usually maintained at the application layer using a session cookie, bearer token, or equivalent mechanism. Two requests to the same URL using different cookies or accounts can receive completely different responses. Therefore, DAST must record the **user role**, session status, token expiration time, and authentication flow; if the session drops midway, the scanner may only see the login page.

## 3. HTTP Methods and Their Meaning in Security Testing

Two concepts must be distinguished:

- **Safe:** according to protocol semantics, the client does not request a change to application state. GET, HEAD, OPTIONS, and TRACE are defined as safe; the server may still write logs, collect metrics, or produce unintended side effects.
- **Idempotent:** sending the same request multiple times has the same **intended effect on server state** as sending it once. GET, HEAD, OPTIONS, TRACE, PUT, and DELETE have idempotent semantics; the responses across calls do not necessarily have to be identical.

| Method | Typical Purpose | Safe? | Idempotent? | Scanning Considerations |
|---|---|---|---|---|
| GET | Read a resource | Yes | Yes | Do not design state changes via GET; sensitive tokens/queries may be logged |
| HEAD | Like GET but without a response body | Yes | Yes | Headers may differ due to server/proxy behavior; do not infer from HEAD that GET has been adequately tested |
| POST | Submit data / process an action, often creating new state | No | Not guaranteed | Can create transactions, send notifications, or incur charges; use only test data and approved scope |
| PUT | Create/replace resource state at a specific URI | No | Yes | Still modifies data on the first call; check resource-level authorization |
| PATCH | Partially update a resource | No | Not guaranteed | Can be designed to be idempotent under appropriate conditions; not safe to repeat by default |
| DELETE | Delete a resource | No | Yes | Idempotent does not mean non-destructive; returning 204 then 404 on the next call can still be valid |
| OPTIONS | Query communication options of the target | Yes | Yes | Often used in CORS preflight; does not mean the endpoint actually allows every method |
| TRACE | Echo the request for diagnostic purposes | Yes per spec | Yes | Often disabled on public servers due to information disclosure risks |
| CONNECT | Ask a proxy to establish a tunnel | No | Not guaranteed | Proxy-related; not a typical business route |

**Protocol semantics do not replace authorization.** A GET can expose sensitive data if the backend lacks ownership checks; a DELETE can be a valid operation when the caller is authorized, yet still requires testing boundaries. An API using POST with an idempotency key can avoid creating duplicate transactions when the client retries; that does not change the default definition of POST.

**Object-level authorization example:** GET /api/orders/ORD-1001 returning 200 for the order owner is normal. If another test account also receives the full order without authorization, that may be an object-level authorization flaw (BOLA/IDOR). To conclude, you must verify the ownership relationship and actual response, not just observe a 200 status code.

**Note when running DAST:** A spider can follow GET links, while an active scan can try parameter variations, payloads, and other methods. You must know which routes create data or trigger webhooks and put control policies in place before execution. Do not treat a passive scan as completely free of side effects if the discovery phase still actively crawls the application.

## 4. HTTP Status Codes: Reading in Context

A status code is a signal about the outcome of processing a request, not an automatic conclusion about security. Main groups:

| Group | General Meaning | Notes |
|---|---|---|
| 1xx | Provisional informational response | E.g., 100 Continue, 101 Switching Protocols |
| 2xx | Success according to the protocol | Includes 200 OK, 201 Created, 202 Accepted, 204 No Content |
| 3xx | Redirection / using a cached copy | Includes 301, 302, 303, 304, 307, 308 |
| 4xx | Request not processed due to client conditions or server policy | Includes 400, 401, 403, 404, 405, 409, 415, 422, 429 |
| 5xx | Server or intermediary error | Includes 500, 502, 503, 504 |

### 4.1. Common Codes Encountered During Testing

| Code | Common Meaning | Security Questions to Ask |
|---|---|---|
| 200 OK | Request succeeded | Does the response contain the right data and permissions? Is it an HTML login page instead of the expected JSON? |
| 201 Created | Resource created | Who is authorized to create it? Are there limits against duplicate creation or real transactions? |
| 202 Accepted | Accepted for asynchronous processing | Has the background job run yet? Are there separate logs/status endpoints to verify? |
| 204 No Content | Succeeded, no body returned | Did any unexpected state change occur? |
| 301/308 | Permanent redirect | Is the target on the right host, HTTPS scheme, and within scan scope? |
| 302/303/307 | Redirect depending on type | Is it redirecting to login? 307/308 preserve the method and body during redirection |
| 304 Not Modified | Use cached copy after conditional request | No response body; consider cache behavior and full data source |
| 400 Bad Request | Invalid request | Is validation consistent and free of internal detail disclosure? |
| 401 Unauthorized | Missing or invalid authentication credentials | Is the token expired, wrong audience/scope, or unauthenticated? Is an appropriate WWW-Authenticate header present? |
| 403 Forbidden | Server refuses to process due to permissions/policy | Distinct from 401; do not assume authorization is correct for every resource |
| 404 Not Found | Not found, or server does not want to disclose existence | Must verify the endpoint matches the right environment, role, and version |
| 405 Method Not Allowed | Resource does not support the method | Check Allow; verify whether proxy and backend behave consistently |
| 409 Conflict | State conflict | Check consistency and business race condition handling |
| 412 Precondition Failed | Required If-Match/If-Unmodified-Since condition not met | Are write preconditions used to prevent concurrent overwrites? |
| 415 Unsupported Media Type | Server does not support the request media type | Check Content-Type and body parsing behavior |
| 422 Unprocessable Content | Syntactically valid content that cannot be processed semantically | Do not infer that all validation or authorization checks are correct |
| 429 Too Many Requests | Rate limited | Check whether policy applies per user/IP/token, and Retry-After if present |
| 500 Internal Server Error | Internal processing error | Are stack traces, SQL, secrets, or personal data reflected back? |
| 502/503/504 | Gateway error, service unavailable, or timeout | Distinguish application error, proxy/WAF block, or scanner load; check logs and timestamps |

**401 and 403:** Conventionally, 401 means lacking valid authentication credentials, whereas 403 means unauthorized even though the server understood the request. A system may intentionally return 404 instead of 403 to hide the existence of a resource. To test authorization, you must compare roles and returned data rather than forcing every system to use one single status code.

**Redirects can mislead:** An API endpoint requiring login may return 302 Location: /login, after which a browser or proxy automatically follows the redirect and shows 200 for the login page. If the scanner only records the final 200 code, an analyst can mistakenly think the API was accessed successfully. You must inspect the **entire request/response chain**, the Location header, Content-Type, and actual body.

**A success code does not equate to security:** 200 with someone else's data may be a bug; 403 on one route does not prove every route enforces authorization; 500 when sending test input must be verified because it could be an application bug or an environment issue.

## 5. Key Headers in Web Security

Headers are metadata fields in requests/responses. How the application, browser, proxy, and cache handle each header depends on context. There is no single "standard header set" that applies verbatim to every API and web page.

### 5.1. Login Sessions: Cookie, Set-Cookie, and Authorization

The server may issue a session cookie:

~~~http
Set-Cookie: __Host-session=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

| Attribute/Policy | Effect | Limitations to Remember |
|---|---|---|
| Secure | The browser only sends the cookie over a connection considered secure (usually HTTPS) | Does not guarantee the server has no XSS/CSRF bugs or that the token cannot leak via another channel |
| HttpOnly | Page JavaScript cannot read the cookie via document.cookie | The browser can still send the cookie automatically in requests; does not stop malicious scripts from performing allowed actions if XSS exists |
| SameSite=Strict/Lax/None | Controls cookie transmission in same-site/cross-site contexts | None requires combining with Secure in modern browsers; SameSite does not replace CSRF tokens and Origin checks when needed |
| Path | Restricts the path for which the browser sends the cookie | Not a strict security boundary between applications sharing the same origin |
| Domain | Specifies the host scope, which can include subdomains | Setting it too broadly can increase the attack surface |
| __Host- prefix | Supporting browsers require Secure, Path=/, and no Domain attribute | Helps restrict certain cookie-overwriting attacks; only effective when the name and attributes actually meet the rules |
| Authorization: Bearer | Carries a token in the request | Never leave real tokens in logs, reports, URLs, commits, or documentation examples |

If the flow uses **cookies for authentication**, check for CSRF exposure on state-changing actions. If it uses **Authorization: Bearer**, verify token policy, expiration, audience, and permissions; a leaked bearer token can be used by whoever holds it. Cookies/sessions and tokens do not automatically grant access rights: the server must check permissions for each resource.

### 5.2. Transport, Content, and Browser Protection

| Header | Illustrative Example | Purpose / Interpretation |
|---|---|---|
| Strict-Transport-Security | max-age=31536000; includeSubDomains | Instructs a browser that received the header over HTTPS to connect only via HTTPS for the duration; consider all subdomains before enabling includeSubDomains |
| Content-Security-Policy | default-src 'self'; object-src 'none'; base-uri 'self' | Restricts which resource origins the browser may load/execute; the policy must fit the app and does not automatically block all XSS |
| Content-Security-Policy (frame-ancestors) | frame-ancestors 'none' | Controls which origins may embed the page in a frame; helps reduce clickjacking risk |
| X-Frame-Options | DENY or SAMEORIGIN | Legacy frame protection mechanism; used when supporting older clients, note modern frame-ancestors policy |
| X-Content-Type-Options | nosniff | Limits MIME sniffing in browser-supported contexts; Content-Type must still be accurate |
| Referrer-Policy | strict-origin-when-cross-origin | Reduces URL information sent in Referer; avoid placing tokens in URLs in the first place |
| Permissions-Policy | geolocation=(), camera=() | Restricts certain browser features and document/iframe permissions depending on policy |
| Cache-Control | no-store | Instructs caches not to store the response; should be applied appropriately for sensitive content |

**HSTS has conditions:** The HSTS header is only processed by browsers when received over a valid HTTPS connection. Enabling includeSubDomains or preload without preparation can break access to subdomains that do not yet support HTTPS. HSTS does not encrypt content independently of TLS and does not replace secure TLS configuration.

**CSP must be evaluated by content type:** CSP is especially useful for HTML pages containing scripts, styles, frames, or embedded resources. An overly permissive policy such as allowing scripts from any source reduces its effectiveness; an overly strict policy can break the application. Distinguish Content-Security-Policy (enforcing) from Content-Security-Policy-Report-Only (logging violations without enforcing).

**Cache-Control:** no-store instructs HTTP caches not to store the response; private only restricts shared caches while still allowing private caches to store it; no-cache allows storing but requires revalidation before reuse. For account, transaction, or token data, choose policies matching sensitivity and check CDN/reverse proxy behavior as well. Do not conclude data is never stored anywhere simply because no-store is present.

**Is a missing header always a vulnerability?** No. For example, missing CSP on a JSON API does not by itself prove XSS; a header may be set at the gateway rather than in source code; 404/CDN error responses may use a different policy than the main page. Always state the **host, path, method, response type, environment, and actual impact** when assessing risk severity.

### 5.3. CORS, Origin, Preflight, and CSRF

CORS (Cross-Origin Resource Sharing) is a browser mechanism used to decide whether a script from one origin may read a response from another origin. CORS **is not an authentication/authorization mechanism** and does not prevent all cross-origin requests from being sent to the server.

A preflight request may look like this:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api-staging.example.test
Origin: https://app-staging.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type
~~~

The server may respond with:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app-staging.example.test
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

When allowing requests **with credentials** (cookies/HTTP authentication in the CORS context), Access-Control-Allow-Origin must not be `*`; browsers require a specific allowed origin and Access-Control-Allow-Credentials: true when needed. If the server arbitrarily reflects any caller's Origin and allows credentials, it can create a cross-origin data reading risk depending on the auth mechanism and context. **Vary: Origin** tells caches that the response depends on Origin; it does not replace allowlist validation.

**CSRF** exploits the browser's automatic sending of credentials, such as session cookies, to trigger unintended actions. CORS restricts script response reading, and does not by default block sending simple forms/requests. Defenses typically include proper CSRF tokens, SameSite, Origin/Referer checks on sensitive endpoints, and avoiding state changes via safe methods.

### 5.4. Headers Related to Caching, Redirects, Proxies, and Authentication

| Header | When to Inspect | Risk of Misinterpretation |
|---|---|---|
| Location | 3xx or 201 responses | Redirects may lead to out-of-scope hosts or a login page; Location URLs may be influenced by user data |
| WWW-Authenticate | 401 responses | Indicates the challenge scheme, does not by itself guarantee authorization policy |
| Allow | 405 or OPTIONS responses | Declared methods may not reflect everything the proxy/backend actually handles |
| Content-Type | Parsing bodies, HTML/JSON/files | Wrong media type can cause parsing errors or enable MIME sniffing |
| Content-Disposition | File downloads | Check filename, attachment/inline disposition, and response content |
| Vary | Responses affected by Origin, Accept-Encoding, etc. | Missing proper cache separation can serve responses to the wrong client |
| Retry-After | 429, 503, or certain redirects | Provides a retry timing hint; does not replace rate-limiting policy |
| Forwarded / X-Forwarded-* | Systems behind a reverse proxy | Do not trust client-supplied values if the proxy has not stripped/sanitized them; wrong trust boundaries affect URL, host, IP, and HTTPS detection |
| Host or :authority | Virtual hosting, routing | Untrusted Host values can affect link generation, redirects, or caching if used without validation |
| Server / X-Powered-By | Technology disclosure | Can reveal version info; by itself does not prove an exploitable vulnerability exists |

In multi-proxy architectures, the response seen by the browser may differ from the backend's response: a CDN may add or strip headers, a gateway may terminate HTTPS to HTTP, or a WAF may return a block page. Therefore, record both the **observation point** (ZAP/browser/client) and the **request path** during analysis.

## 6. Tracing an Authentication Flow: From Request to Alert

Suppose `/api/account` uses a session cookie. Consider three scenarios:

~~~text
GET /api/account -- no cookie
  -> 302 Location: /login (or 401 for a pure API)

GET /api/account -- valid cookie of user A
  -> 200 + user A account data

GET /api/account -- valid cookie of user B
  -> 200 + user B account data
~~~

DAST must compare **body, permissions, and session** rather than just counting status codes. If the third response contains user A's data when user B is not permitted to view it, that is a strong indicator of an authorization flaw to investigate. Conversely, the same 302 response when ZAP loses its cookie only proves the scanner was redirected to the login page; it is insufficient grounds to declare the endpoint secure.

Questions that must be answered before confirming a finding:

1. Which host/path was the request actually sent to, and with what method, query, headers, and body?
2. Did the client send a cookie/token, was the token still valid, and which user/role was active?
3. Did the response come from the backend, WAF, reverse proxy, or login page?
4. Were redirects followed automatically; how did the initial status and final status differ?
5. Does the body contain sensitive data, debug info, or unexpected HTML content?
6. Is it reproducible in an **authorized environment** on the same deployed version?

When recording evidence, redact Authorization, Cookie, Set-Cookie, personal data, CSRF tokens, and real data. Retain an abbreviated request/response sufficient for reproduction along with timestamp, endpoint, version, role, and test conditions.

## 7. Hands-On HTTP Observation with Tools

### 7.1. Manual Inspection with curl

The following commands illustrate usage against a hypothetical staging hostname; run only against authorized assets:

~~~bash
# View status, headers, and body of a GET
curl --include --silent --show-error https://shop-staging.example.test/api/health

# View response for HEAD; does not replace testing GET
curl --head --silent --show-error https://shop-staging.example.test/

# Simulate a CORS preflight
curl --include --silent --show-error \
  --request OPTIONS https://api-staging.example.test/api/profile \
  --header 'Origin: https://app-staging.example.test' \
  --header 'Access-Control-Request-Method: PATCH' \
  --header 'Access-Control-Request-Headers: authorization,content-type'
~~~

Do not pass real credentials into shell history by default; use securely provisioned test credentials. Avoid auto-following redirects when investigating 301/302/307 status codes or verifying scope, as a redirect can send requests to a host outside the allowlist.

### 7.2. Reading Requests/Responses with OWASP ZAP

Process for investigating an **authorized** endpoint:

1. Select the staging environment, hostname, context, and methods in scope; prepare a test session. Verify proxy settings and HTTPS handling for the test environment.
2. Send a controlled request from a browser or API tool through ZAP; observe it in History/Request/Response.
3. Inspect the request method, scheme, Host, path, query, Origin, Content-Type, redacted Authorization/Cookie, and body.
4. Inspect the **initial status**, redirect chain, Content-Type, Set-Cookie, Cache-Control, CSP, HSTS, CORS, and body content.
5. Cross-check results with actual routes/middleware, account permissions, and proxy/CDN configuration before classifying alerts.
6. Only when conditions are approved should active scan steps be run; configure allowlists, rate limits, and exclusions. Document unreachable endpoints so false coverage is not reported.

**Example alert requiring verification:** ZAP reports "Missing HSTS" on `http://shop-staging.example.test`. Check whether the app redirects to HTTPS, whether the final HTTPS response has HSTS, whether the header is added by a gateway, and whether staging has a different policy than production. If the scanner only recorded the HTTP response before redirect, the finding's interpretation may need adjustment based on the asset and real risk; do not dismiss the alert automatically.

**Example out-of-context alert:** An API returns 200 with `Content-Type: text/html` because ZAP was redirected to the login page, instead of `application/json` as designed. Before concluding the API leaks data or returns the wrong content type, restore the session and inspect a real request to the API endpoint. Similarly, missing CSP on a JSON response generally does not carry the same impact as on an HTML page executing scripts.

## 8. Connecting HTTP Results with SAST and CI/CD

### 8.1. What Should SAST Look For in Code?

In many applications, HTTP-related configuration spans multiple layers:

- **Controller/route:** HTTP method, path, status code, body validation, and object-level authorization checks.
- **Middleware:** session cookies, authentication, CSRF, CORS, CSP, caching, redirects, and input normalization.
- **API gateway/reverse proxy:** TLS termination, HSTS, security headers, rate limiting, route allowlists, Forwarded/X-Forwarded-*.
- **Frontend code:** sending requests, handling redirects, content inserted into the DOM, token transmission mechanisms, and error handling.

SAST can find a code path missing an authorization check or containing a dangerous configuration that DAST has not discovered. DAST, in turn, sees headers after passing through the gateway, even if backend code does not add them itself. **Do not take one SAST alert in source code and assert the production response definitely lacks a header**, nor take one valid response to prove the entire source codebase is secure.

Example layered check pseudocode (not a complete library):

~~~text
POST /api/orders
  -> authentication: verify login session
  -> authorization: verify permission to create order
  -> CSRF: check if using session cookie with browser
  -> validation: validate productId, quantity, and business limits
  -> service: create order in authorized environment
  -> response: 201 + Location + appropriate Cache-Control
~~~

Semgrep can be configured with rules to scan for risky patterns in corresponding code; CodeQL can query data flows or security logic in supported languages/frameworks. Finding quality depends on rules/queries, analysis paths, and source coverage. Complex business authorization checks still require code review and behavioral testing.

### 8.2. HTTP Checks Across Pipeline Stages

| Stage | Appropriate Checks | Expected Evidence |
|---|---|---|
| Pull request | SAST on route/middleware code, rules for input handling, URL/redirect construction, cookie/CORS config | Commit, file, rule/query, code location, and results |
| Build/deploy staging | Verify gateway config, image/build matches commit, TLS, host, environment variables | Artifact digest, deployment revision, applied config |
| Automated API tests | Send requests for approved roles and compare status/body/headers | Test case, expected/actual, account role, endpoint |
| DAST on staging | Scan by allowlist; inspect responses, redirects, cookies, and headers | URL, method, response, findings, and environment version |
| Pre-release triage | Verify findings, assess impact, dismiss false positives with evidence | Assignee, reproduction, decision, and rationale |

For automated checks, specific expectations can be set per response type:

- For dynamic HTML pages: check appropriate CSP and frame policies, correct Content-Type, and no debug info leakage.
- For sensitive responses: check Cache-Control per policy, and ensure data only appears for the right role.
- For session cookies: verify Secure, HttpOnly, SameSite, and appropriate Domain/Path scope.
- For APIs using CORS with credentials: allow only approved origins; test both preflight and actual requests.
- For post-login endpoints: confirm tests are not redirected to login due to session expiration during testing.

Do not mark a pipeline as "fully HTTP security tested" just because a health endpoint returned 200 or because ZAP reported zero findings. You must report **coverage** by host/path/method/role and note skipped or unreachable functionality.

### 8.3. Handling False Positives and Ambiguous Results

| Observed Result | Possibilities to Distinguish | How to Verify |
|---|---|---|
| Missing HSTS | HTTP response before redirect; HTTPS gateway missing header; internal-only host | Capture actual HTTPS response, check gateway and policy scope |
| Missing CSP | JSON response, HTML page, CDN error page, or policy at another layer | Identify Content-Type, origin, resource type, and effective final policy |
| CORS reflects Origin | Misconfiguration allowing cross-origin data reading; or intentional public endpoint | Check allowlist, credential mode, cookies/tokens, and response to untrusted origins |
| Endpoint always returns 200 | Actual response; or login page or error message inside the body | Compare Content-Type, response body, redirect chain, and session |
| Information disclosure detected | Real data, mock data, or version-revealing header | Determine sensitivity and exploitability under proper permissions |
| 500 when testing payloads | Coding bug, timeout, or WAF/backend rate/resource limit | Reproduce with minimal request, correlate logs and load conditions |

**Triage rule:** A finding must record (1) redacted request/response, (2) environment, timestamp, version, role, (3) reproduction conditions, (4) substantiated security impact, (5) status: confirmed, false positive, or insufficient data. Never delete an alert merely because its priority is low or the tool might be wrong.

## 9. Practice Exercise: Analyzing an HTTP Session

A staging application has a profile page and an update API. Testing is authorized using two test accounts A and B. Analyze the following four observations:

**Scenario A — Expired Login**

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

A tool automatically follows the redirect and shows 200 with the HTML body of the login page. **Question:** Can you conclude the profile API returned a valid 200? What additional evidence is needed?

**Scenario B — Session Cookie**

~~~http
Set-Cookie: session=<REDACTED>; Path=/; SameSite=None
~~~

**Question:** What additional attributes must be checked when the cookie is used over HTTPS? What does missing HttpOnly mean, and why can you not conclude CSRF is prevented based on the cookie alone?

**Scenario C — Account API**

~~~http
GET /api/accounts/A/profile HTTP/1.1
Host: api-staging.example.test
Authorization: Bearer <TOKEN_OF_USER_B>
~~~

The response returns 200 with all of account A's data. **Question:** What bug might this be? What authorization conditions must be verified before opening a finding?

**Scenario D — CORS with Credentials**

~~~http
Access-Control-Allow-Origin: https://untrusted.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Question:** What must be checked for requests with an Origin outside the allowlist? Why is Vary: Origin not enough to make this configuration safe?

### Suggested Answers and Completion Criteria

1. **A:** A 200 from the login page is not evidence that the API returned proper data. You need the original status, Location, Content-Type/body, cookies, and a request made after valid authentication.
2. **B:** Check Secure and HttpOnly, Domain/Path scope, and an application-appropriate SameSite policy. SameSite=None for cookies in modern browsers requires Secure; HttpOnly prevents scripts from reading the cookie, but does not by itself prevent CSRF. CSRF also depends on automatic cookie sending, anti-CSRF tokens, Origin checks, and endpoint design.
3. **C:** This may be BOLA/IDOR if B is not authorized to view account A. Verify the permission model, A/B data sources, B's session, and reproducibility on a request in the right environment.
4. **D:** If the server reflects an unauthorized origin and allows credentials, check whether a cross-origin script can read sensitive responses in the browser under the actual authentication mechanism. Vary only assists cache handling; it does not validate origin authorization.

**The exercise is complete** when you can explain the method, original status, relevant headers, body content, identity/role, and conclusion limits for each scenario, and propose one scoped DAST check and one location to review with SAST.

## 10. Checklist Before Finalizing an HTTP Result

- [ ] Record the exact environment, host, scheme, port, path, method, and deployed version.
- [ ] Inspect query/body, Content-Type, and authentication state of the request.
- [ ] Keep the initial status, redirect chain, and final response; do not infer from a single 200 or 403.
- [ ] Analyze security headers that are actually relevant to the content type and authentication model.
- [ ] Identify headers added or modified by the backend, proxy, CDN, or WAF as needed.
- [ ] Verify object-level authorization and business behavior, especially for state-changing methods.
- [ ] Redact cookies, bearer tokens, personal data, and sensitive data in reports.
- [ ] Correlate DAST findings with running source code/config and mark coverage gaps.
- [ ] Save reproduction evidence and classification rationale before accepting or dismissing an alert.

## Summary

Reading HTTP properly means reading the **entire exchange context**: what the request sends and under which identity, how the server/proxy responds, how the client follows redirects or uses caches, and under what conditions headers are enforced by the browser. Methods like GET, POST, PUT, PATCH, or DELETE describe action semantics; 2xx, 3xx, 4xx, and 5xx codes describe protocol outcomes; cookies, CORS, CSP, HSTS, and cache headers set specific constraints. When combining real data from ZAP with source inspection via Semgrep/CodeQL and evidence in CI/CD, a DevSecOps team has solid grounds to verify vulnerabilities, evaluate false positives, and clearly state which parts of the application have actually been tested.
