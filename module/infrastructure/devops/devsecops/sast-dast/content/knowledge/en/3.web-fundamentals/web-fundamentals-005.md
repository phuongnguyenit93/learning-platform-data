# Same-Origin Policy, CORS, and the Browser–Server Relationship

## 1. Why Understand Browser Security Mechanisms Before Web Testing?

In a web application, JavaScript running in the **browser** interacts with servers over HTTP(S). To protect user data when multiple sites are open simultaneously, browsers enforce the **Same-Origin Policy (SOP)**. When an app needs to call an API hosted at a different origin, the API server can use **CORS** (*Cross-Origin Resource Sharing*) to let the browser share responses under clearly defined conditions.

This is a key foundation for **DEVSECOPS_SAST_DAST**: security practitioners must distinguish **the server processing an HTTP request** from **the browser allowing JavaScript to read the response**. Confusing these two layers can cause a DAST report to be misread as "unexploitable" or "any origin can steal data", when real behavior depends on the HTTP method, cookies, authentication, CORS configuration, and browser policies.

Suppose there are two systems:

- The storefront runs at `https://shop.example.test`.
- The orders API runs at `https://api.example.test`.

A user logs into the storefront and clicks **View Orders**. Page JavaScript sends a `fetch()` call to the API. These two addresses have **different origins** despite sharing the registrable domain `example.test`; therefore JavaScript's ability to read the response is governed by CORS. The API must still **authenticate the session and verify order ownership**. CORS does not replace those two steps.

After this lesson, learners can identify an origin/site from a URL, predict when browsers enforce SOP and CORS, explain preflight and cookies, distinguish CORS from CSRF/authentication, and design verification checks using **Semgrep, CodeQL, OWASP ZAP, and real browser testing**.

## 2. What Is an Origin?

An **origin** is generally defined by the triple:

**`scheme` + `hostname` + `port`**.

Only when all three corresponding components match are two HTTP(S) URLs considered same-origin. Paths, query strings, and fragments do not participate in determining origin. If no port is specified, browsers use the protocol default (`80` for HTTP and `443` for HTTPS).

Taking `https://shop.example.test/products/12` as the base URL:

| URL to Compare | Same Origin? | Explanation |
|---|---|---|
| `https://shop.example.test/cart` | Yes | Same HTTPS, hostname, and default port |
| `https://shop.example.test:443/cart` | Yes | `:443` is the default HTTPS port |
| `https://shop.example.test:8443/cart` | No | Different port |
| `http://shop.example.test/cart` | No | Different scheme (`http`/`https`) |
| `https://api.example.test/orders` | No | Different hostname |
| `https://shop.example.test/cart?item=2` | Yes | Different path/query does not change origin |

In browser JavaScript, `window.location.origin` returns the current page's origin, e.g. `https://shop.example.test`. For special URLs or contexts like `file:`, `data:`, and sandboxed documents, the origin can be an **opaque origin**; do not infer permissions from standard HTTP(S) domain rules.

### 2.1. Distinguishing *same-origin* and *same-site*

These two terms serve different mechanisms:

- **Same-origin:** matching scheme, hostname, and port; the primary boundary for SOP, DOM access, and many browser APIs.
- **Same-site:** in modern classification, typically based on **scheme** and **registrable domain** (determined via the Public Suffix List); port does not determine site. This concept is critical when evaluating the `SameSite` cookie attribute.

For example, `https://shop.example.test` and `https://api.example.test` are **cross-origin yet same-site**. `https://shop.example.test` and `http://shop.example.test` are considered **cross-site** under the *schemeful same-site* model, even though the hostname is identical. `http://localhost:3000` and `http://localhost:5173` have different origins due to port, yet are generally considered same-site when the scheme matches.

**Consequence:** setting a `SameSite=Lax` cookie does not automatically permit a `fetch` call from one origin to read a response at another origin. That still requires a valid CORS policy for cross-origin access. Conversely, CORS permitting response reads does not mean cookies will be sent; cookies remain governed by `SameSite`, `Secure`, domain/path, and third-party cookie blocking policies.

## 3. What Does SOP Actually Block?

The core purpose of SOP is to stop JavaScript from one origin from **reading or manipulating private data** belonging to another origin without explicit permission. Without SOP, an untrusted page a user happens to open could try to read bank account contents logged into in another tab.

However, **SOP is not a ban on all cross-origin communication**. Distinguish these interactions:

| Action | Typical Behavior | What to Understand During Testing |
|---|---|---|
| JS reading DOM of a cross-origin iframe | Restricted by SOP | Embedding an iframe does not mean reading its contents |
| JS `fetch()` to a cross-origin API | Response is exposed to page script only if appropriate CORS checks pass | The server may have already received and processed the request even if page script cannot read the response |
| Embedding images, stylesheets, scripts, or navigating cross-origin | Often permitted, depending on resource type and additional policies | Loading/embedding a resource does not mean arbitrarily reading its contents via JS |
| Submitting an HTML form to another origin | Generally allowed to send requests/navigate | SOP/CORS alone is insufficient to stop CSRF |
| Accessing `localStorage` of another origin | Not shared directly across origins | Hosting untrusted apps on the same origin increases mutual-impact risk |
| Calling an API from `curl`, Postman, or another backend | Not subject to browser CORS blocking | The server must handle authentication, authorization, and data controls itself |

Other policies such as **Content Security Policy (CSP)**, `frame-ancestors`, `Cross-Origin-Resource-Policy`, `Cross-Origin-Opener-Policy`, and `Cross-Origin-Embedder-Policy` add restrictions for embedding or isolating content. Do not label every iframe, image, cookie, or script issue a "CORS bug".

### 3.1. Illustrating the Browser–Server Boundary

```mermaid
sequenceDiagram
    participant JS as JavaScript at shop.example.test
    participant Browser as Browser
    participant API as API at api.example.test
    JS->>Browser: fetch("https://api.example.test/orders")
    Browser->>API: HTTP request + Origin: https://shop.example.test
    API->>API: Authenticate and check access permissions
    API-->>Browser: HTTP response + CORS headers
    Browser->>Browser: Validate CORS policy and credentials
    alt Policy allows
        Browser-->>JS: Return response to JavaScript
    else Policy denies
        Browser-->>JS: Report cross-origin access error
    end
```

Key point: in the blocked branch, **the server may still have executed the HTTP request**. JavaScript seeing a CORS error does not prove the server rejected the action, nor does it prove the data is protected by access controls.

## 4. What Is CORS and Who Enforces the Policy?

**CORS** is a mechanism based on HTTP response headers enabling a server to specify which origins the browser may allow to access responses via CORS-controlled APIs. **The server declares the policy**, while **the browser checks and enforces** it for JavaScript.

In a cross-origin request from `https://shop.example.test`, the browser may include the request header:

```http
Origin: https://shop.example.test
```

If the API allows this origin, the response may contain:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
Content-Type: application/json

{"orders": []}
```

`Access-Control-Allow-Origin` (ACAO) indicates which origin is permitted to read the response. Common values are **a specific origin** or `*` for public responses appropriate for requests **without credentials**. You cannot list multiple comma-separated origins in a single ACAO header value. When the server chooses ACAO dynamically based on the incoming `Origin`, `Vary: Origin` helps caches separate variants and reduces the risk of serving the wrong policy to another origin.

### 4.1. Common CORS Headers

| Header | Sender | Core Meaning |
|---|---|---|
| `Origin` | Browser -> server | Origin initiating the request (or special values like `null` in certain contexts) |
| `Access-Control-Allow-Origin` | Server -> browser | Origin allowed to read the response, or `*` where appropriate |
| `Access-Control-Allow-Credentials` | Server -> browser | `true` allows exposing credentialed CORS responses when other conditions are met |
| `Access-Control-Allow-Methods` | Server -> browser | Methods approved in a preflight response |
| `Access-Control-Allow-Headers` | Server -> browser | Request headers approved in a preflight response |
| `Access-Control-Expose-Headers` | Server -> browser | Additional response headers that JavaScript is allowed to read |
| `Access-Control-Max-Age` | Server -> browser | Suggested preflight cache duration, which browsers may cap |
| `Access-Control-Request-Method` | Browser -> server | Method of the actual request queried during preflight |
| `Access-Control-Request-Headers` | Browser -> server | Non-safelisted request headers needing approval |
| `Vary: Origin` | Server -> cache/browser | Response may vary based on the `Origin` request header |

`Access-Control-Allow-Headers` and `Access-Control-Expose-Headers` address **two different directions**: the former allows **sending request headers**, while the latter allows **JavaScript to read response headers**. For instance, to let script read `X-Request-Id` on a cross-origin response, the API can add `Access-Control-Expose-Headers: X-Request-Id`.

### 4.2. Permission to Read a Response Differs from Resource Access Permission

An API may return:

```http
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Credentials: true
```

Yet this **does not verify that the caller is a legitimate customer**. The server must still validate tokens/sessions, roles, tenants, and ownership per business logic. Users or non-browser programs can craft HTTP requests without being subject to browser CORS restrictions. Therefore, never use `Origin` as proof of user identity.

## 5. Simple Requests and the Preflight Mechanism

Not every cross-origin request sends an `OPTIONS` request first. For requests meeting **CORS-safelisted** criteria (informally called *simple requests*), the browser may send the actual request immediately, then check CORS response headers before exposing the result to JavaScript. Typical conditions include `GET`, `HEAD`, or `POST` with default-allowed request headers/content types; exact criteria are defined by the Fetch specification.

For requests requiring prior approval, the browser sends a **preflight** `OPTIONS` request declaring the intended method and headers. For example, a `POST` sending JSON and `Authorization` from the storefront to the API:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

An appropriate allowing response is:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
```

If the preflight passes, the browser **then sends the actual request**. If preflight fails, the actual request for that flow is not sent by the browser. Conversely, for a request eligible to be sent directly, inability to read the response **does not prevent the request from reaching the server**, even if it mutates state. That is why CORS cannot serve as a general CSRF defense.

```mermaid
sequenceDiagram
    participant App as Frontend JS
    participant Browser as Browser
    participant API as Backend API
    App->>Browser: fetch POST JSON + Authorization
    Browser->>API: OPTIONS preflight (Origin, method, headers)
    API-->>Browser: 204 + CORS allow headers
    alt Preflight allowed
        Browser->>API: Actual POST + authentication
        API->>API: Check permissions and business logic
        API-->>Browser: Response + CORS headers
        Browser-->>App: Response if CORS valid
    else Preflight denied
        Browser-->>App: Report CORS error; actual POST not sent
    end
```

**Never treat "has preflight" as a sufficient security control.** Misconfiguration may allow unlisted origins; non-browser clients can call the API directly; some requests skip preflight; and preflight does not verify whether the user is authorized to act on the resource.

## 6. Credentials, Cookies, SameSite, and CSRF

### 6.1. What Does `fetch` with Credentials Mean?

In JavaScript, `fetch()` defaults to `credentials: "same-origin"`. When calling an API **cross-origin** and needing to send cookies or use appropriate session mechanisms, you typically set `credentials: "include"`:

```js
const response = await fetch('https://api.example.test/api/orders', {
  method: 'GET',
  credentials: 'include',
});

if (!response.ok) {
  throw new Error(`HTTP ${response.status}`);
}

const orders = await response.json();
```

For JavaScript to receive a response from a credentialed cross-origin request via CORS, the server must allow a **specific origin** and return `Access-Control-Allow-Credentials: true`. Never use `Access-Control-Allow-Origin: *` here: browsers refuse to expose credentialed responses to JavaScript when ACAO is a wildcard. Setting `credentials: "include"` also **does not guarantee cookies are actually sent**; browsers still apply cookie attributes, anti-tracking policies, and third-party cookie blocking rules.

### 6.2. Cookies Must Be Verified Separately

Example session cookie from an HTTPS service:

```http
Set-Cookie: sid=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

- **`Secure`**: restricts sending the cookie to secure connections under applicable rules; essential for production session cookies over HTTPS.
- **`HttpOnly`**: prevents normal JavaScript from reading the cookie value via `document.cookie`, though it does not neutralize all XSS impact.
- **`SameSite`**: helps govern when cookies are sent according to the request's site context. `Lax`/`Strict` typically limit sending in some cross-site contexts, whereas `SameSite=None` requires `Secure` under modern policies.
- **`Domain` and `Path`**: restrict cookie transmission scope; do not themselves constitute an authorization mechanism.

Because `https://shop.example.test` and `https://api.example.test` are **same-site yet cross-origin**, a `SameSite=Lax` cookie may still be sent to the API if cookie scope and other conditions match. If frontend and API are genuinely **cross-site**, third-party cookies may be restricted or blocked even when CORS permits access. Testing must use the target browser and realistic configuration, not just inspect server HTTP headers.

### 6.3. CORS Does Not Replace CSRF Defense

**CSRF** (*Cross-Site Request Forgery*) occurs when an unintended site causes a logged-in user's browser to send an action to a trusted service; the browser may automatically attach matching cookies. Even if the attacking page **cannot read the response** due to SOP/CORS, the state-changing action may still be processed by the server.

Mitigations typically combine, depending on architecture:

- Strong **CSRF tokens** verified server-side for state-changing actions when authentication relies on cookies.
- Choosing `SameSite` according to real usage flows while understanding its limits; never treat it as the sole defense for every case.
- Checking `Origin`/`Referer` on sensitive operations as an additional defense layer, while defining how requests missing those headers are handled.
- Never using `GET` for significant state changes; enforcing server-side authentication/authorization on all methods.
- Applying dedicated limits and confirmations for sensitive operations such as changing email, transferring funds, or managing payment methods.

If an app uses `Authorization: Bearer ...` explicitly attached by frontend code instead of auto-sent cookies, the CSRF surface differs, yet the system must still evaluate **XSS, token storage, CORS, authorization, and actual credential transmission**. Never treat all authentication architectures as identical.

## 7. Proper Backend CORS Configuration

Backend teams typically choose between **a single fixed origin** and **an allowlist of trusted origins**. For APIs using cookies or sensitive data, permit only configured origins, comparing full scheme/hostname/port rather than using loose string matching.

Example Express middleware illustrating CORS restricted to `https://shop.example.test` (assuming `express` is installed):

```js
import express from 'express';

const app = express();
const trustedOrigins = new Set(['https://shop.example.test']);

app.use((req, res, next) => {
  // Response may vary by Origin; caches must differentiate.
  res.vary('Origin');

  const origin = req.get('Origin');
  if (!origin || !trustedOrigins.has(origin)) {
    return next(); // Do not grant cross-origin read access via CORS for other origins.
  }

  res.set('Access-Control-Allow-Origin', origin);
  res.set('Access-Control-Allow-Credentials', 'true');

  if (req.method === 'OPTIONS' &&
      req.get('Access-Control-Request-Method')) {
    res.set('Access-Control-Allow-Methods', 'GET, POST');
    res.set('Access-Control-Allow-Headers',
      'Authorization, Content-Type, X-CSRF-Token');
    res.set('Access-Control-Max-Age', '600');
    return res.sendStatus(204);
  }

  return next();
});

// Real routes must still handle authentication, authorization, and CSRF per design.
app.get('/api/orders', authenticate, authorizeOrders, listOrders);
```

This is an **illustrative CORS middleware snippet**, not a standalone runnable server: `authenticate`, `authorizeOrders`, and `listOrders` must be implemented in the application. In real systems, scope preflight by used routes/methods/headers, manage allowlists per environment, and inspect all middleware, reverse proxies, CDNs, and caches. Omitting ACAO **does not make the backend automatically reject requests**; endpoints still need normal authentication, authorization, and state checks.

### 7.1. Misconfigurations That Easily Cause Confusion

| Configuration / Behavior | Problem | Approach |
|---|---|---|
| Reflecting any `Origin` with `Access-Control-Allow-Credentials: true` | May allow untrusted websites to read session-backed responses if browser sends credentials | Permit only trusted allowlists; verify server-side access permissions |
| `Access-Control-Allow-Origin: *` with credentialed requests | Browser refuses to let JS read the response due to invalid CORS combination | Use a specific origin when credentials are genuinely needed; avoid "allowing everything" |
| Checking only `origin.endsWith('example.test')` | May accept lookalike domains if boundary checks are wrong | Normalize and match exact origins; review subdomain rules |
| Automatically accepting `Origin: null` | Opens access to opaque-origin contexts such as sandboxes/files in some cases | Disallow `null` unless specifically required and risk-analyzed |
| Not handling `OPTIONS` or missing allow-methods/headers | Preflight fails even though the API supports the method | Declare required methods/headers explicitly and test preflight |
| Forgetting `Vary: Origin` with dynamic ACAO | Shared caches may serve the wrong response variant | Configure cache keys by `Origin`; check CDN/reverse proxy too |
| Enabling broad CORS as if it were authentication | Risks unwanted cross-origin reading; API can still be called directly | Separate response-sharing policy from identity/authorization checks |
| App CORS differs from proxy CORS | Duplicate, conflicting, or overwritten headers hard to diagnose | Inspect final HTTP responses along the actual traffic path |

**Not every ACAO `*` value is a critical vulnerability**: for public resources without credentials that are intentionally shared, a wildcard can be appropriate. Risk evaluation must consider **data type, credential mechanism, browser readability, and authentication context**.

## 8. Process for Inspecting and Verifying CORS with Browsers and HTTP Clients

### 8.1. Building Reproducible Test Scenarios

Suppose the application contract states only frontend `https://shop.example.test` may read `https://api.example.test/api/orders` via a browser; the API requires a valid session and denies access to another account's orders. Define a **verification matrix**:

| ID | Caller, State | Oracle to Verify | Method |
|---|---|---|---|
| `CORS-01` | Browser at `https://shop.example.test`, valid account | JS reads response matching permissions; ACAO matches origin, ACAC accurate if cookies used | Browser automation + Network check |
| `CORS-02` | Browser at an unlisted origin | JS cannot read sensitive data via CORS | Browser test from another test origin |
| `CORS-03` | Preflight for `POST` JSON + `Authorization` from valid origin | `OPTIONS` returns ACAM/ACAH for right method/headers; actual request succeeds if authorized | HTTP header test + browser |
| `CORS-04` | Preflight from unlisted origin | No CORS headers allowing unknown origin; browser halts preflighted request | HTTP header test + browser |
| `AUTH-01` | Request without token or invalid token | Backend rejects per API contract regardless of Origin header | API integration test, HTTP client |
| `AUTHZ-02` | Account A accesses B's order | Backend denies and returns no B data | Two-account API integration test |
| `CSRF-01` | State-changing request with cookie, missing/wrong CSRF token | Backend rejects per app CSRF policy | Stateful API/browser test |

Each case must log **URL, environment, build version, cookie/credential mode, test account and synthetic data, expected status/headers, and actual response**. If a case cannot be reproduced in a browser or lacks test accounts, mark `BLOCKED`/`NEEDS_REVIEW` rather than `PASS`.

### 8.2. Inspecting Headers with `curl`

A command to inspect the CORS policy returned for a regular request from an allowed origin:

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Origin: https://shop.example.test'
```

A command simulating a **preflight request**:

```bash
curl -i -X OPTIONS 'https://api.example.test/api/orders' \
  -H 'Origin: https://shop.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Comparing against an origin outside the allowlist:

```bash
curl -i -X OPTIONS 'https://api.example.test/api/orders' \
  -H 'Origin: https://untrusted.example.invalid' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

These domains and URLs are **illustrative addresses**, not live scan targets. Substitute the project's **authorized** staging endpoints. `curl` can send arbitrary `Origin` headers and **does not enforce CORS like a browser**; use it only to inspect server headers/status. In particular, an HTTP `200` from `curl` does not prove cross-origin JavaScript can read the response, while a `401` due to missing session is normal for authenticated endpoints.

### 8.3. Observing in Browser Developer Tools

On a valid test frontend, open the **Network** tab and inspect actual requests:

1. Confirm the **page origin** and API URL, verifying whether the call is truly cross-origin.
2. Locate any `OPTIONS` request and read `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
3. Inspect the preflight response: ACAO, ACAM, ACAH, ACAC, status, and preflight caching.
4. Check whether the actual request was sent; compare `Cookie`/`Authorization` within valid viewing permissions.
5. Read the actual response and Console messages; distinguish **CORS errors**, **HTTP 401/403**, network/TLS errors, and JavaScript errors.
6. Repeat with an unlisted frontend origin, different cookie/session, and an under-privileged account.

Do not conclude the backend skipped execution merely because `fetch()` threw `TypeError: Failed to fetch`: the browser may have blocked JavaScript from receiving the response even though the request reached the server. For state-changing actions, inspect **before/after data and server logs** using test accounts, avoiding systems with real user data.

## 9. Roles of SAST, DAST, and Browser Testing in DevSecOps

### 9.1. SAST: Finding Risky CORS Configuration Patterns in Code

**Semgrep** and **CodeQL** can help locate patterns needing review, such as:

- Middleware that unconditionally reflects `Origin` and enables `Access-Control-Allow-Credentials`.
- Configurations accepting loose wildcards/regexes on endpoints using cookies or private data.
- Duplicated or environment-divergent CORS configurations visible in source code.
- Weak authorization or validation logic in endpoints that CORS exposes to frontends.

Example running Semgrep within repository scope using a selected ruleset:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

`--config auto` is a starting example and **does not guarantee** rules cover all CORS or auth flaws. Teams should use framework-appropriate rules, managed configurations, and custom rules as needed. A static alert on `Access-Control-Allow-Origin: *` requires inspecting the **route, response type, credentials, and data scope** before deciding severity. CodeQL can support data-flow or pattern analysis for configured languages and queries; its detection also cannot cover every reverse proxy/CDN setup.

### 9.2. DAST: Checking Actual Staging HTTP Responses

**OWASP ZAP** can collect HTTP headers and flag alerts related to web/API configuration. For CORS, DAST helps inspect **actual responses behind proxies**, helping catch overly broad policies, missing headers, or inconsistencies across endpoints. However, HTTP-requesting tools **do not automatically prove all browser CORS enforcement behavior**; supplement them with browser automation for conclusions relying on SOP, cookies, and browser policies.

An illustrative ZAP Baseline command on Docker, only for authorized staging targets:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://api.example.test -r zap-report.html
```

Baseline Scan relies primarily on discovery and passive analysis. It **does not replace** two-account authorization tests or browser CORS tests from valid/invalid origins. If endpoints are only exposed via OpenAPI or require login, configure contexts, authentication, and scope; never equate "zero alerts" with "zero risk". Active scanning should run only within owner-approved environments, rates, and scope.

### 9.3. Why Combine Methods?

| Security Question | Suitable Technique | Limitation if Used Alone |
|---|---|---|
| Does middleware reflect any arbitrary `Origin`? | SAST + config review | Cannot see headers potentially overridden by proxies |
| Which CORS headers does the staging API return? | DAST/HTTP testing | Does not confirm whether browsers accept credentialed responses |
| Can a foreign site read sensitive data while logged in? | Controlled browser testing, DAST support | Requires realistic sessions, cookies, and browser policies |
| Does the backend reject under-privileged accounts? | API integration testing, authz review | CORS does not check resource ownership |
| Can a cross-site form mutate state? | CSRF browser/API testing | SOP blocking response reads does not block all requests |
| Is the flaw in code or in proxy/CDN? | SAST + DAST + deployment review | Must correlate commit, artifact, config, and environment |

## 10. Integrating CORS and SOP Checks into CI/CD

In a DevSecOps pipeline, focus on **verifiable criteria**, not just alert counts:

| Stage | Check | Evaluation Condition |
|---|---|---|
| Pull request | SAST for CORS, auth, and authz middleware; code review on allowlist changes | New findings triaged according to policy priority |
| Build / integration | Unit tests for allowlist config; API tests with and without tokens | Mandatory auth/authz assertions pass |
| Post-staging deploy | HTTP tests checking ACAO/ACAC/OPTIONS/Vary on listed endpoints | Headers reflect policy for allowed and denied origins |
| End-to-end staging | Browser automation from trusted and untrusted origins; cookie/session checks | JS reads only authorized data; stateful actions enforce auth/CSRF |
| Scheduled | ZAP, proxy/CDN checks, new endpoint review | Reports tied to build and findings handled by risk level |

Example set of **acceptance criteria** for the illustrative app:

- `CORS-ALLOW-01`: private endpoints return ACAO matching approved staging origins only; never reflect unlisted origins.
- `CORS-CRED-02`: for allowed cookie flows, responses include a specific ACAO and `Access-Control-Allow-Credentials: true`; never combine wildcard with credentialed policy.
- `CORS-PREFLIGHT-03`: `OPTIONS` with contract-valid methods/headers from a valid origin returns appropriate allow headers; denied origins cannot send preflighted actual requests in the browser.
- `AUTHZ-04`: customer A cannot read or edit customer B's orders via an HTTP client **even** when setting `Origin: https://shop.example.test`.
- `CSRF-05`: if the service uses session cookies and has state-changing actions, missing/invalid CSRF token cases are rejected per policy with no data modification.
- `CACHE-06`: for dynamic ACAO, responses through CDN/proxy include `Vary: Origin` or a verified equivalent cache key so variants are never served to the wrong origin.

Each result should record **criterion ID, commit SHA, staging URL, origin config, browser type/version where relevant, method, session state, secret-redacted request/response, and artifact link**. If test environments, accounts, or browser tests are unavailable, mark `BLOCKED` and feed it into release decisions rather than marking `PASS`.

### 10.1. Result Classification and False Positive Handling

A CORS result should be classified by **evidence and actual impact**:

1. **Confirmed (FAIL):** an origin outside the allowlist can read session-sensitive responses in a test browser, or the server allows unauthorized actions per the test case.
2. **Configuration needing review (NEEDS_REVIEW):** DAST observes broad ACAO or origin reflection, but data sensitivity, credential inclusion, and actual browser accessibility remain unverified.
3. **False positive (FALSE_POSITIVE):** the rule/alert assumes private data on an endpoint that intentionally serves public resources by design, and evidence confirms no stated impact.
4. **Cannot run (BLOCKED):** preview environment TLS error, test cookies broken, or missing suitable role; fix test conditions and rerun.
5. **Fixed (FIXED/RETESTED):** backed by commit/config change, re-test on the corresponding build, plus a regression test to prevent recurrence.

When suppressing false positives, scope suppressions by **rule, endpoint, and rationale**, naming the approver and re-evaluation date. Never silence all CORS alerts just to get a green build. Conversely, when an HTTP client gets `200` and DAST flags "CORS misconfiguration", verify in a **browser from an untrusted origin with a test session** before concluding data can be read. This step reduces both false positives and missed vulnerabilities.

## 11. Practice Scenario: Orders API and Staging CORS

A team operates two domains `https://shop.example.test` and `https://api.example.test`. Developers report the frontend fails calling `/api/orders` while `curl` still returns JSON. In the Network tab, the frontend sends `POST` JSON with `Authorization`; the server returns `200` for unauthenticated GET, yet the `OPTIONS` preflight lacks `Access-Control-Allow-Headers`.

**Problem 1 — Diagnosing the HTTP flow:** Explain why `curl` cannot prove CORS works, why `POST` JSON triggers preflight here, and which step blocks the frontend from sending the actual request.

**Problem 2 — Setting criteria:** Write test cases for a valid origin, unknown origin, unauthenticated account, and accessing another user's order. Each case must specify expected status/headers and data. Do not conclude merely with "just configure CORS right".

**Problem 3 — Triage:** A ZAP scan flags wildcard ACAO on `/public/catalog`, while `/api/orders` restricts to trusted origins. Analyze whether the catalog holds sensitive data or requires credentials before deciding whether the wildcard is a bug or intentional public sharing.

**Suggested Solutions:**

1. Identify the **frontend origin** and API, inspect `OPTIONS` with actual methods/headers, and configure allowed headers **for trusted origins only**. Retest in a browser, not solely with `curl`.
2. Separate **CORS read-permission** criteria from **backend auth/authz** criteria; use at least two test accounts and two distinct orders.
3. Evaluate the wildcard based on **sensitivity, caching, and cross-origin reading needs of public resources**. Document the rationale if the alert is a false positive.
4. Add tests to the staging pipeline and save build-linked evidence; if a proxy/CDN alters headers, verify final responses via the public hostname.

## 12. Summary Checklist

- [ ] Identify `scheme`, `hostname`, and `port` accurately; distinguish **same-origin** from **same-site**.
- [ ] Understand SOP primarily restricts **cross-origin reading/interaction**, not all HTTP requests.
- [ ] Distinguish **a request reaching the server** from **JavaScript being allowed to read the response**.
- [ ] Inspect `Origin`, `Access-Control-Allow-Origin`, preflight methods/headers, credentials, and `Vary: Origin` as appropriate.
- [ ] Never use CORS in place of **authentication, authorization, CSRF checks, and validation**.
- [ ] When cross-origin cookies are needed, check `fetch.credentials`, `SameSite`, `Secure`, cookie scope, and browser policies together.
- [ ] Do not infer "browser allows" from `curl`, nor infer "API is secure" from a clean ZAP scan.
- [ ] Use Semgrep/CodeQL for analyzable code and config; ZAP/HTTP tests for real responses; add browser tests and authorization cases.
- [ ] Store evidence with build, origin, role, test data, and expected criteria; triage alerts by real impact.

## 13. Summary

**SOP** establishes the security boundary between origins in the browser; **CORS** is how a server declares selective cross-origin response sharing for the browser to enforce. Both serve a different goal from server-side **user authentication and resource authorization**. Mastering that relationship prevents misinterpreting both CORS flaws and security scan results.

In DevSecOps, tie every assumption to a reproducible check: **SAST** finds risky code paths or configurations, **DAST** tests actual HTTP responses, **browser tests** verify browser policy enforcement, and **API integration tests** prove the server protects data and actions by role. Together these checks complement one another and produce meaningful evidence for triaging false positives, fixing root causes, and enforcing security criteria in CI/CD.
