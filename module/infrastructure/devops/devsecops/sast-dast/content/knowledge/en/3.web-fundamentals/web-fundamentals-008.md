# Testing Surface Differences Between Multi-Page Applications and SPAs

Two websites may look similar to end users while exposing very different **security testing surfaces**. In a **multi-page application (MPA)**, navigation typically requests a new HTML document from the server. In a **single-page application (SPA)**, the browser usually loads an HTML shell plus JavaScript code, then updates the UI using data from APIs without reloading the entire page.

This architectural difference directly impacts how endpoints are discovered, how authentication and authorization are verified, how UI states are explored, how scan results are interpreted, and how DAST coverage is evaluated. A scan can succeed technically yet miss most of an SPA's business flows if the scanner sees only the initial HTML shell.

This lesson belongs to the **Web Fundamentals** chapter of the **DEVSECOPS_SAST_DAST** module. Within the distinction between **SAST (Static Application Security Testing)** and **DAST (Dynamic Application Security Testing)**, we combine a source-code perspective with real HTTP behavior to select appropriate checks, verify alerts, minimize false positives, and integrate Semgrep, CodeQL, and OWASP ZAP into CI/CD.

**After this lesson, you will be able to:**

- Identify typical HTTP and navigation flows for MPAs, SPAs, and hybrid apps.
- Map the testing surface: HTML pages, forms, APIs, static assets, login sessions, dynamic routes, and browser state.
- Explain why traditional crawlers can miss client-side routes or APIs that appear only after JavaScript interaction.
- Test authentication, authorization, XSS, CSRF, caching, CORS, and sensitive data according to application architecture.
- Create a plan combining SAST (Semgrep/CodeQL), DAST (ZAP), and authenticated API tests in CI/CD.

## 1. What Does "Testing Surface" Mean?

The **testing surface** is the set of locations and behaviors that may require verification: URL paths, HTTP methods, forms, parameters, APIs, cookies, tokens, downloaded JavaScript code, user roles, UI states, redirect flows, and live application configurations.

This concept resembles **attack surface**, framed from a testing perspective: we need to know every point capable of accepting input or altering behavior in order to design tests and assess what has been checked. Not every endpoint contains a vulnerability, and not every flaw is visible from the URL alone.

For each inspection point, record at least:

| Attribute | Questions to Answer |
|---|---|
| Entry point | URL, form, API operation, WebSocket event, or client-side route? |
| Input | Path parameter, query, form body, JSON, header, file upload, event? |
| Context | Unauthenticated, regular user, admin, which tenant account? |
| State | Pre/post login, creating records, confirmation, switching tabs, or role changes? |
| Output | HTML, JSON, redirect, HTTP status, cookies, DOM, cache, or side effects? |
| Expectation | Which data is returned, who is permitted access, which actions are denied? |
| Evidence | Sanitized request/response, test results, traces, code location? |

**Key takeaway:** the count of discovered HTML pages is not an adequate measure of the testing surface. An SPA may return just one HTML document while interacting with dozens of APIs. Conversely, an MPA may have many pages that share a single API or authentication service.

## 2. How MPAs, SPAs, and Hybrid Applications Operate

### 2.1. MPA: Each Navigation Usually Loads a New Document

Traditional MPAs generally use server-side routes to map URLs to HTML. For instance, a user on the orders list clicks to view order details:

~~~http
GET /orders HTTP/1.1
Host: shop.example.test
Cookie: session=<session-test>
~~~

The server returns HTML for the list. When the user clicks the link to order 42, the browser sends another request:

~~~http
GET /orders/42 HTTP/1.1
Host: shop.example.test
Cookie: session=<session-test>
~~~

The server verifies the session and permissions, queries data, and renders HTML for the detail page. The browser reloads needed assets; navigating creates a new document and reinitializes the page's JavaScript environment.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as App Server
    participant D as Database
    U->>B: Open /orders
    B->>S: GET /orders
    S->>D: Fetch permitted list
    D-->>S: Data
    S-->>B: List HTML
    U->>B: Click /orders/42
    B->>S: GET /orders/42
    S->>D: Check permissions and fetch order 42
    D-->>S: Permitted data
    S-->>B: Detail HTML / permission error
~~~

Common indicators: returned HTML contains page content, **a href** links, forms with **action/method**, HTTP redirects (302/303/307/308), session cookies, and path or query parameters.

**Do not infer "MPA = no JavaScript".** An MPA can still call APIs via fetch/AJAX, use interactive components, or load partial UI fragments. Always observe the live flow.

### 2.2. SPA: Loads Shell, Switches Routes, and Fetches Data at Runtime

SPAs typically start with a request to **/** or **/app**; the server or CDN returns **index.html** and JavaScript/CSS bundles. Once JavaScript executes, a client router manages UI changes and calls APIs.

For example, a user visits **/app/orders/42**:

~~~http
GET /app/orders/42 HTTP/1.1
Host: shop.example.test
~~~

The server/CDN may return **index.html** for every client-side route, letting JavaScript decide what page to render. After loading the code, the app triggers an additional request:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
Cookie: session=<session-test>
Accept: application/json
~~~

The JSON response populates the DOM. When the user switches to another order, the SPA may use the **History API** to update the URL and call **/api/orders/43** without requesting a new HTML document. SPAs may also use hash routes like **/#/orders/42**; the portion after **#** is never sent to the server in HTTP requests, so the server cannot enforce authorization based on hash routes.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Router
    participant C as Web Server / CDN
    participant A as Backend API
    participant D as Database
    U->>B: Open /app/orders/42
    B->>C: GET /app/orders/42
    C-->>B: index.html + JS/CSS
    Note over B: JavaScript boots and resolves route
    B->>A: GET /api/orders/42 + session
    A->>D: Check permissions and fetch order 42
    D-->>A: Permitted data
    A-->>B: JSON / permission error
    Note over B: Render UI from response
    U->>B: Navigate to /app/orders/43
    Note over B: Router updates URL without reloading HTML
    B->>A: GET /api/orders/43 + session
    A-->>B: JSON / permission error
~~~

Here, critical inspection points typically sit in the **APIs**, **DOM-handling code**, **credential storage and transmission**, **route guards**, **application state**, and **post-interaction network traffic**.

**Do not infer "SPA = API on a different origin".** An SPA may call an API on the same origin, a different subdomain, through an API gateway, or via GraphQL; each topology impacts CORS, cookies, and scan scope differently.

### 2.3. Hybrid Apps: Classify by Flow, Not Just Project Label

Many modern applications combine **server-side rendering (SSR)**, **static site generation (SSG)**, **hydration**, partial data fetching, and client-side routing. A server-rendered page may behave like an SPA after hydration. Conversely, an MPA page may embed an SPA widget for chat or checkout.

Therefore, document **how each flow operates**: which endpoint returns HTML, which JavaScript navigates, which APIs are invoked, and where permission checks live. One system can exhibit both MPA and SPA surfaces.

## 3. Comparing Testing Surfaces: MPA vs. SPA

| Dimension | Traditional MPA (Typical) | SPA (Typical) | Testing Implications |
|---|---|---|---|
| Navigation | Requests new HTML document from server | Client router updates view/URL; calls APIs | Crawlers reading only HTML links can miss SPA routes |
| Data location | Server-rendered HTML; sometimes JSON | Mostly REST/GraphQL/APIs, sometimes preloaded state | Must inventory both HTML pages and API operations |
| Feature discovery | Links, form actions, redirects, sitemaps | JS routes, dynamic buttons, post-login/interactive APIs | Use a JS-executing browser and inspect Network traffic |
| Authentication | Typically server session cookies | Cookies or header tokens, depending on architecture | Verify credential transport, refresh, and logout |
| Authorization | Server must verify routes and actions | API/server must verify every operation; route guards are UX only | Never equate hidden buttons or client route blocks with real authorization |
| CSRF | Prominent with forms and cookies | Still applies if browsers auto-send cookies to APIs | Evaluate based on credential mechanism and state-changing actions |
| XSS | Appears in HTML templates and server output | Appears in DOM sinks, HTML rendering, and client libraries | Combine template/JS code review with behavioral tests |
| CORS | May be irrelevant for same-origin requests | Common when UI and API have distinct origins | Check origin/credential config on live APIs; never treat CORS as authz |
| Caching | HTML, CDNs, pages, and data may be cached | JS bundles, API responses, browser cache, service workers | Check post-logout data leaks, cache key mismatches, and stale assets |
| ZAP/crawler coverage | Traditional spiders find many links/forms | Needs browser execution, AJAX Spider, scripts, and API imports | Compare observed endpoints against expected inventory |
| Evidence reporting | Page URLs, HTML, forms, cookies, redirects | API URLs, JSON, tokens/cookies, routes, state, DOM | Log real requests and user context, not just screenshots |
| Relevant source code | Templates, controllers, middleware, validation | Client bundle/source, router, state, API handlers, middleware | Semgrep/CodeQL must scan both client and backend |

This table reflects common tendencies, **not rigid rules**. Concrete risks depend on design, auth scheme, data storage, cache policies, and deployment.

## 4. Mapping the Full Testing Surface of Each Architecture

### 4.1. For MPAs: Start from HTML Documents, Forms, and Redirects

When analyzing an MPA, build a list by **route + HTTP method + permission context**. A single route **/orders** may support **GET** to list orders and **POST** to create one; never collapse them into "scanned URL /orders".

Example:

| Feature | Request | What to Inspect |
|---|---|---|
| Login page | **GET /login**, **POST /login** | Form, cookies, redirects, auth errors, brute-force controls |
| Order list | **GET /orders** | Session, owner-scoped data, pagination |
| Order details | **GET /orders/{id}** | Object authorization, caching, sensitive fields |
| Change address | **POST /profile/address** | CSRF, validation, re-authentication if required |
| Download invoice | **GET /orders/{id}/receipt** | File authorization, content type, cache, download behavior |
| Logout | **POST /logout** or designed endpoint | Session invalidation and clearing private browser data |

Practical discovery steps:

1. Review links and forms in HTML, sitemaps, or shared route documentation.
2. Walk through logged-in flows across roles; capture requests on form submissions, searches, file downloads, and pagination.
3. Observe redirects, HTTP methods, cookies, anti-cache headers, and routes revealed only after actions.
4. Reconcile against the development team's feature list to spot flows the crawler missed.

**Easy to miss:** multi-step forms, pages linked only in post-login menus, file export endpoints, background API calls made by JS on an MPA page, and POST actions without direct links.

### 4.2. For SPAs: Observe the App After JavaScript Executes

In an SPA, fetching **index.html** alone reveals very little about real behavior. Open the app in a JavaScript-enabled browser, log in with test accounts, and step through distinct states.

Record these elements:

- **Client routes:** **/app/orders**, **/app/orders/:id**, **/app/settings**, nested routes, and role-gated routes.
- **REST/GraphQL operations:** paths, methods, JSON schemas, GraphQL operations, queries/mutations; in GraphQL, a single **/graphql** URL can represent many actions.
- **WebSocket or SSE:** connection endpoints, client-sent/received messages, auth mechanisms, and per-event authorization; cannot be assessed solely via HTTP GET/POST lists.
- **Uploads/downloads:** presigned URLs, object storage, exports, file previews, and linked data in responses.
- **Auth and sessions:** cookies, Authorization headers, session refresh, role switches, logout, token expiration, multi-tab behavior.
- **Browser inputs:** query params, hashes, localStorage, sessionStorage, postMessage payloads, drag-and-drop files, server-returned content.
- **Client-side assets:** JS bundles, lazy-loaded chunks, source maps when present, dynamic imports, and service workers.
- **Interaction-dependent states:** wizards, modals, secondary menu buttons, and items gated by feature flags or roles.

A controlled discovery cycle:

1. Open Developer Tools -> **Network**, preserve logs across route transitions, and filter **Fetch/XHR**, **WS**, or **Doc** as needed.
2. Start unauthenticated; record initialization requests, script bundles, and API responses.
3. Log in with a test account; walk through key features while monitoring requests and DOM updates.
4. Repeat with another role/tenant; compare **operations and actual accessibility**, not merely visible menus.
5. Build an inventory of method + path/operation + parameters + credentials + access level + trigger state.
6. Reconcile the observed inventory against provided OpenAPI/GraphQL schemas, business docs, and dev logs/tests (where authorized).

**Common pitfall:** the browser sends **GET /app/orders/42** on initial load and gets 200, while real data comes from **GET /api/orders/42**. Scanning **/app/orders/42** successfully does not mean the scanner tested the order-fetching API.

### 4.3. Measuring Coverage by Operations, Not Just URL Count

Use a simple matrix to measure scanned surface. For example, an SPA has **10 critical API operations**, some visible only after login. A tool observed **6/10** operations; that is **60% of inventoried operations**, not 60% security or 60% of vulnerabilities checked.

For each operation, distinguish:

- **Discovered:** the tool knows the endpoint/operation exists.
- **Valid request sent:** sufficient session and state existed to receive a business response.
- **Checks executed:** relevant tests ran, such as input validation, object permissions, or response headers.
- **Results verified:** outcomes checked against expectations, evidence, and alerts triaged.

More URLs is not automatically better: a GraphQL SPA may have a single URL while queries/mutations and role combinations create a wide surface.

## 5. Key Security Checkpoints in MPAs

### 5.1. Authentication, Cookies, and Redirects

Inspect session cookies on login responses and subsequent requests: **Secure**, **HttpOnly**, and **SameSite** per system requirements; expiration; session rotation after login; logout behavior; and role separation. Check every redirect sending users to internal pages or parameter-supplied URLs, especially when apps support **returnUrl**, **next**, or similar parameters.

Access to private pages must be verified **server-side**. When unauthenticated users redirect to **/login**, confirm private HTML content is not sent in the body before redirecting.

### 5.2. Forms, CSRF, and Action Integrity

MPA forms typically use POST/PUT/PATCH/DELETE requests. When browsers auto-send session cookies, state-changing endpoints may require **cross-site request forgery (CSRF)** defenses such as CSRF tokens and/or matching SameSite/Origin policies.

Never assume a form is safe because it uses hidden fields. Hidden fields are client data and can be modified. Any change to roles, money, addresses, or ownership must be validated server-side.

### 5.3. HTML Rendering, XSS, and Information Exposure

MPAs frequently embed user input into server-rendered HTML. Review how template engines apply **contextual escaping** (HTML text, attributes, URLs, JavaScript), avoid arbitrary escape-bypass mechanisms, and verify live responses to confirm proper encoding.

When serving private data, inspect **Cache-Control**, proxies/CDNs, download paths, and sensitive values in HTML. These issues can also occur in SPAs; in MPAs they often appear directly in document responses.

## 6. Key Security Checkpoints in SPAs

### 6.1. Client Routes and APIs: Hiding UI Is Not Authorization

An SPA may block **/app/admin** when the user lacks an admin role. This is sensible UX, yet **does not replace API-level authorization**.

Example client-side code:

~~~javascript
if (currentUser.role !== "admin") {
  router.navigate("/app/forbidden");
}
~~~

This snippet controls only whether the user sees the admin screen. Admin APIs must still verify server-side permissions on **every request**. Users can issue HTTP requests independently of the UI; never infer protected functionality merely because a button is absent.

Check for:

- **BFLA (Broken Function Level Authorization):** can regular accounts invoke admin operations?
- **BOLA/IDOR (Broken Object Level Authorization):** can account A access or modify B's objects?
- **Mass assignment/overposting:** does the API let callers alter server-restricted fields like role, ownerId, or price?
- **Multi-tenancy:** is every request constrained to the proper tenant?
- **Access after logout or role change:** does the API reject old sessions or stale credentials?

### 6.2. DOM-Based XSS and API Data

In SPAs, much data enters the DOM after requests complete. Danger often lies in passing untrusted strings to unsafe **HTML sinks**. Risky example:

~~~javascript
const params = new URLSearchParams(window.location.search);
const displayName = params.get("name") ?? "friend";
document.getElementById("welcome").innerHTML = displayName;
~~~

If **displayName** comes from an unchecked query string, using **innerHTML** lets the browser parse content as HTML. When only plain text is needed, use:

~~~javascript
const params = new URLSearchParams(window.location.search);
const displayName = params.get("name") ?? "friend";
document.getElementById("welcome").textContent = displayName;
~~~

When rich HTML is genuinely required, use maintained sanitization controls (tag/attribute allowlists plus supporting CSP), never ad-hoc character filters. Inspect both **data sources** (URL, API, postMessage, storage) and **DOM insertion points** (`innerHTML`, `insertAdjacentHTML`, URL/DOM manipulation equivalents).

**Note:** React, Vue, Angular, and template libraries apply default escaping in standard contexts, yet XSS can still arise via unsafe HTML-rendering APIs, risky configurations, or third-party packages.

### 6.3. How Tokens, Cookies, CSRF, and XSS Relate

SPAs do not mandate a single authentication scheme.

| Auth Method | What to Check | Security Consequence |
|---|---|---|
| **HttpOnly** session cookie | Secure, SameSite, CSRF defense, session expiry, logout | JS cannot read HttpOnly cookies directly, yet browsers may auto-send them; CSRF must still be assessed |
| Access token via **Authorization: Bearer** | Token storage, refresh, expiry, scopes, 401/403 handling | Headers are not auto-attached on typical cross-site requests; XSS can still act with session privileges |
| Token in **localStorage/sessionStorage** | JS readability, lifetime, clearing on logout, domain scope | Same-origin scripts can read storage; XSS can exfiltrate tokens |
| In-memory token only | Refresh/reload, lifetime, session loss, multi-tab behavior | Reduces persistent storage risk, does not replace XSS prevention |

Never apply the slogan **"SPAs don't need CSRF protection"**. If APIs rely on auto-sent cookies, assess CSRF on state-changing actions regardless of SPA vs. MPA architecture. Nor is **SameSite** a universal sole defense; suitable policy depends on login flows and origin/site layout.

### 6.4. CORS: Cross-Origin Read Control, Not Authorization

When the frontend runs at **https://app.example.test** and the API at **https://api.example.test**, browsers apply SOP and CORS to JavaScript requests. CORS governs **whether the browser allows script from another origin to read the response**, not authentication or business authorization.

Verify on the live API:

- Does **Access-Control-Allow-Origin** reflect an approved origin allowlist rather than accepting arbitrary origins improperly?
- Is **Access-Control-Allow-Credentials** enabled only when cookie/credential flows genuinely require it?
- How does the server handle **OPTIONS** preflights for custom headers and methods?
- Do sensitive multi-origin responses configure **Vary: Origin** and appropriate caching?
- Does the server enforce authorization independently of **Origin** and CORS headers?

Non-browser tools can send HTTP requests directly, so **CORS never blocks unauthorized API callers**. Do not equate console CORS errors with proof of exploitability; assess data sensitivity and credential rules.

### 6.5. Client Cache, Service Workers, and Post-Logout Data

SPAs commonly cache JS bundles, API responses, or offline state via **service workers**. Checks should include:

1. Log in and view private data as account A.
2. Log out or let the session expire; use Back/Forward navigation or reopen visited routes.
3. Check whether the API still returns stale server data and whether the UI displays sensitive data from state/cache.
4. Switch to account B in the same test browser; check whether cached data leaks across accounts.
5. For offline apps, audit storage and cleanup policies for service workers/IndexedDB if present.

Distinguish **data returned illicitly by the API** from **locally cached data still rendered after logout**. Both may need remediation, yet root causes and fixes differ.

### 6.6. Non-REST APIs: GraphQL, WebSockets, and Events

An SPA may send many actions through **POST /graphql**, such as list queries, detail queries, and update mutations. Inventory must track **operation names/fields, action types, and permissions**, not just the single endpoint.

With WebSockets, the initial connection may succeed while individual events still require channel, room, or resource permission checks. Traditional HTTP scanners may see the handshake without covering events. Automated DAST and scripted/manual tests play complementary roles.

## 7. End-to-End Scenario: Viewing Invoices

Suppose an app has two test accounts **A** and **B**, each owning invoices. Requirement: A views only A's invoices; B views only B's invoices. Let's test this single business requirement across both frontend architectures.

### 7.1. MPA Manifestation

User A opens:

~~~http
GET /invoices/42 HTTP/1.1
Host: billing.example.test
Cookie: session=<session-A>
~~~

The server authenticates, checks object permissions, and returns detail HTML or denies access. To test, seed invoice **42** owned by B in test fixtures, then request it with A's session. Returning B's invoice content indicates a **BOLA/IDOR** flaw.

When mapping the MPA, record **GET /invoices/{id}**, print/PDF download paths, edit forms, payment buttons, status actions, and post-action redirects.

### 7.2. SPA Manifestation

User A opens the route:

**/app/invoices/42**

The frontend may run client route checks, then send:

~~~http
GET /api/invoices/42 HTTP/1.1
Host: billing.example.test
Cookie: session=<session-A>
Accept: application/json
~~~

The API must authenticate A and enforce ownership on object **42** regardless of hidden or guarded client routes. A scanner seeing only HTML from **/app/invoices/42** will not test BOLA unless it observes or replays the API request.

Additional SPA points may include **GET /api/invoices**, **POST /api/invoices/{id}/pay**, **GET /api/invoices/{id}/pdf**, GraphQL mutations, or WebSocket payment-status updates.

### 7.3. Permission Testing Matrix

| Active Account | Target Object | Expected Server Response | Goal |
|---|---|---|---|
| A | Invoice owned by A | Allowed per policy | Verify legitimate flow |
| A | Invoice owned by B | Denied, no B data returned | Detect BOLA/IDOR |
| B | Invoice owned by B | Allowed per policy | Control check |
| Unauthenticated | Invoice A or B | Authentication required, no content leaked | Verify authentication |
| A | Non-existent ID | Appropriate error, no info leaked | Verify error handling |
| A | Admin-only action | Denied if A lacks privilege | Detect BFLA |

Do not assume every system must return **403**. Some intentionally return **404** when a resource is out of scope to limit existence probing; what matters is **neither leaking data nor permitting unauthorized actions**.

**Common mistake:** seeing an SPA hide the "View B's Invoice" button and concluding authorization is enforced. Send direct API requests in authorized tests, verifying ownership and actual responses.

### 7.4. Evidence to Collect

For both MPAs and SPAs, a finding report can include:

- Feature name, user-visible route, and **actual server/API request**.
- App version/commit, test environment, A/B roles, and fixture invoice ownership.
- HTTP method, path, status, relevant headers, and response excerpt proving the discrepancy (with tokens/cookies/sensitive data redacted).
- Expected result, observed result, reproduction steps, and impact.
- Server-side authorization fix plan, regression test, and post-fix verification run.

A screenshot showing only the SPA screen is supporting evidence; the corresponding request and authorization behavior demonstrate whether the API enforces policy.

## 8. DAST with OWASP ZAP: Adapting Discovery Strategy

**DAST** interacts with the running application, requiring an authorized test/staging environment, synthetic data, and clear endpoint scope. ZAP helps capture and probe HTTP(S) traffic, yet its ability to uncover flows depends on how the app navigates.

### 8.1. For MPAs: Spiders and Forms Are a Good Starting Point

Suggested workflow:

1. Point to the staging app via in-scope URLs; configure matching contexts/domains.
2. Browse or import key URLs; use the spider to discover links and forms.
3. Log in with test accounts as needed; verify the scanner actually maintains its session.
4. Run **passive scans** across observed responses to check headers, cookies, disclosures, and basic configs.
5. Reconcile captured URLs/methods against menus, forms, and workflows; add multi-account permission tests.
6. Consider **active scans** only with approval and state/data safeguards on staging.

Traditional spiders may fail to submit multi-step POST flows, handle dynamic CSRF tokens, or pass state-gated screens. Thus, **even for MPAs, crawlers do not guarantee full coverage**.

### 8.2. For SPAs: Execute JavaScript and Discover APIs

SPA workflows typically add:

1. Use a ZAP-proxied browser or integrated browser automation to load **JS bundles**, run routers, and trigger interactions.
2. Walk post-login states; capture Fetch/XHR, JSON, GraphQL, WebSocket (if any), and file download requests.
3. Use ZAP's **AJAX Spider** or browser-based discovery features in your version; verify discovery depth via captured request lists.
4. Import **OpenAPI** specs when available. For GraphQL, use suitable add-ons/methods to enumerate operations rather than relying solely on **/graphql**.
5. Configure authentication contexts and test accounts; verify requests actually run under the target role instead of redirecting to login.
6. Compare ZAP's operation list against the app inventory and permission matrix. Run dedicated tests for functions, objects, and workflows that automated scanning misses.
7. Govern active scans on authorized staging with limits on scope, rate, and data mutations.

**AJAX Spider is helpful yet does not guarantee complete SPA coverage.** It may miss multi-step wizards, edge states, feature flags, data-dependent flows, or WebSocket actions.

### 8.3. Baseline Scan to Start on Staging

Example using the official ZAP Docker image in a Bash/Linux runner (replace **STAGING_URL** with an authorized staging address):

~~~bash
docker run --rm \
  -v "$(pwd)":/zap/wrk/:rw \
  -t ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t "$STAGING_URL" \
  -r zap-baseline.html -J zap-baseline.json
~~~

A baseline scan performs a brief crawl and **passive** analysis per tool defaults, useful for early signals like security headers or response configurations. **Never treat baseline as full active DAST**, nor assume it traversed all SPA routes. URL discovery depends on run config, ZAP version, and app flows. Ensure **STAGING_URL** is set and points only to an authorized system before running.

For SPAs, typically add **browser-based crawl / AJAX Spider and API import** alongside baseline; these can move into the ZAP Automation Framework or dedicated CI jobs per pipeline design. Never run active scans against production or unauthorized tenants.

### 8.4. Measuring DAST Coverage with Evidence

Instead of reporting only "ZAP completed", record:

| Metric / Evidence | Why It Matters |
|---|---|
| Expected vs. actually observed operations/methods | Spots APIs or forms omitted from scope |
| Ratio of requests returning business responses vs. 401/login redirects | Confirms scanner maintained valid sessions |
| Roles/accounts tested | Shows which rows of the permission matrix remain uncovered |
| Pages/routes visible only after interaction | Confirms whether the spider executed and traversed JS flows |
| Passive vs. active scan results | Distinguishes actual scan depth |
| Manual / API authorization test results | Covers business flaws automated tools miss |
| Triaged findings report | Separates raw alerts from confirmed vulnerabilities |

Never infer "zero findings" means "zero vulnerabilities"; sometimes the scanner saw only **index.html**, a login page, or 401 responses.

## 9. Where Does SAST Complement DAST?

**SAST** inspects source code/static artifacts without running the app to fetch responses. It suits early checks on pull requests. Between MPAs and SPAs, scanned code scope differs.

| Code or Risk Area | MPA | SPA | Suitable Tools |
|---|---|---|---|
| Output rendering & input handling | Template engines, controllers, HTML escaping | DOM rendering, API data handling, URLs, and storage | Semgrep, CodeQL, contextual review |
| Authentication & authorization | Route handlers, middleware, services | API handlers, middleware, services; client guards are UI aids only | SAST + server authorization tests |
| Data flows to dangerous sinks | SQL queries, command execution, template output | `innerHTML`/DOM sinks, unsafe URLs, API inputs to backend | Semgrep/CodeQL per language/rules |
| Secrets & configuration | Templates/configs and backend | Frontend bundles, build variables, backend | Dedicated secret scanning + SAST |
| API contracts & validation | Forms/controllers, backend validation | Typed API clients and backend validation | Review + integration tests |

With **Semgrep**, matching rules catch risky code patterns in templates, server handlers, or frontend JS. With **CodeQL**, data-flow queries trace paths from sources to dangerous sinks across supported languages. Results still depend on rule/query suites, language analysis, and build setup.

**Conceptual SPA vs. MPA code review example:** client code passing URL or API data into **innerHTML** signals a need to inspect input handling and DOM context. In an MPA, a server using an unescaped render helper signals a need to inspect HTML responses. SAST can flag both, yet runtime behavior and active protections must be verified to assess real risk.

**Do not assume SAST catches every BOLA flaw.** SAST may flag handlers reading an ID without a known guard pattern, yet resource ownership and business rules generally need A/B account tests against the running system.

## 10. Alert Triage: Distinguishing Coverage Gaps from False Positives

### 10.1. Common Cases

**Case A: ZAP "discovers" hundreds of SPA routes, all returning index.html.** This may result from fallback routing. Check whether real APIs were called, login succeeded, and business responses appeared. Never count every fallback route as an API security check.

**Case B: ZAP reports a missing security header on a response.** Identify whether the header applies to HTML documents, JSON APIs, or static assets; inspect the exact response and security policy. Never apply one rule blindly across all response types without context.

**Case C: DAST finds no CSRF on an SPA.** Check whether APIs use auto-sent cookies, header tokens, SameSite, Origin/CSRF token validation, and state-changing operations. Scanner silence is insufficient proof.

**Case D: Semgrep/CodeQL flags DOM XSS.** Trace whether the input is user-controllable, reaches a real sink, is escaped/sanitized by a library, and is reachable on the page. Alerts may be true positives, false positives, or require deeper verification.

**Case E: SPA returns 403 when A requests B's invoice.** This verifies **that specific request** was denied; still verify sibling action, export, batch API, or GraphQL mutation endpoints enforce the same policy.

**Case F: ZAP AJAX Spider misses a profile-update button.** Perhaps the button appears only with specific data, the session expired, or the crawler stalled in a wizard. That is a **coverage gap**, not a false positive; add scripted navigation.

### 10.2. Verification and Classification Workflow

1. **Identify finding:** rule ID, tool/version, commit, URL, route, API operation, and scan timestamp.
2. **Inspect evidence:** SAST path/source/sink; DAST request, response, cookies/headers, and confidence.
3. **Confirm context:** authenticated or not, active role, deployed build, valid sample data?
4. **Assess trigger conditions:** is the code path/DOM sink/endpoint reachable, and which controls are active?
5. **Reproduce on staging:** synthetic data, controlled tests, never scanning or mutating unauthorized systems.
6. **Classify:** true positive, false positive, insufficient data, not applicable, or documented risk acceptance.
7. **Fix and regress:** update server policies, encoding, configs, and tests; re-run SAST/DAST and archive new evidence.

A **false positive** is an alert not reflecting a real vulnerability under actual conditions; a **false negative** is a real bug missed by checks. **Lack of coverage** means the path/operation was never tested—report it separately rather than guessing false negative.

## 11. Integrating MPA and SPA Checks into CI/CD

An effective pipeline checks code on PRs, checks running builds on staging, and verifies authorization with context-aware tests.

~~~mermaid
flowchart TB
    A["Pull request: frontend + backend"] --> B["Build, unit/integration tests"]
    B --> C["SAST: Semgrep / CodeQL"]
    C --> D{"Meets SAST policy?"}
    D -- "No" --> E["Triage, fix, rerun"]
    E --> A
    D -- "Yes" --> F["Deploy candidate to staging"]
    F --> G["DAST: ZAP baseline/passive"]
    G --> H["Architecture-specific discovery"]
    H --> I["MPA: links/forms/redirects"]
    H --> J["SPA: browser/AJAX Spider/API import"]
    I --> K["Auth + permission-matrix API tests"]
    J --> K
    K --> L{"Sufficient coverage and release criteria met?"}
    L -- "No" --> E
    L -- "Yes" --> M["Approve / release"]
~~~

| Stage | MPA | SPA | Check Criteria |
|---|---|---|---|
| Pull request | Scan templates/controllers/server code | Scan frontend JS/TS and backend APIs | Rules match languages; SAST completes cleanly |
| Build/test | Test rendering, form validation, sessions | Test router, API client, API authz, DOM rendering | Negative tests for permissions and inputs |
| Staging deploy | Verify forms, HTML, redirects, cookies | Verify index shell, JS loading, APIs, deep-link routes | Both connect to real staging backends |
| Passive DAST | Spider pages and responses | Browser crawl/AJAX Spider, API import, inspect Fetch/XHR | Separate valid business responses from 401s |
| Controlled DAST | Targeted form/input points | API operations, GraphQL, stateful flows | Strictly within approved scope |
| Pre-release gate | Verified findings and critical route coverage | Verified findings and operation/role coverage | Report incomplete scans, untriaged alerts, and coverage gaps separately |

**When configuring CI/CD:**

- Scope hosts, API gateways, ports, environments, and test accounts explicitly; **never** let crawlers wander to external services.
- Track HTML document paths and API endpoints **separately**, preventing SPA fallbacks from inflating perceived route coverage.
- For SPAs requiring login, prepare role-specific test accounts and state initialization so protected APIs get scanned.
- Manage secrets via CI secret stores; never log tokens/cookies in reports or public logs.
- Separate frequent passive scans from active scans requiring controlled scope, rate limits, and test data.
- Fail the pipeline when **critical authorization tests fail** or confirmed findings breach policy thresholds; mark scan errors as **incomplete/error**, never "passed".
- Archive scan artifacts, commit SHA, rule/tool versions, and counts of actually tested operations to spot coverage drift.

### Small-Team Practice Workflow

Suppose a team builds invoice viewing on both frontends for the same business requirement. Follow these steps:

1. **Build inventory:** MPA: HTML links/forms; SPA: routes + API/GraphQL operations, WebSockets if present.
2. **Prepare A/B:** two test accounts, matching invoices, and an agreed permission matrix.
3. **Run SAST:** scan relevant server and frontend code; review alerts for queries, HTML handling, hardcoded secrets, and authorization paths.
4. **Run passive DAST on staging:** capture header, cookie, endpoint, and response evidence with ZAP.
5. **Expand discovery:** MPA via links/forms/redirects; SPA via JS-capable browser, AJAX Spider, OpenAPI import, and stateful interactions.
6. **Test authorization:** send valid and unauthorized requests to every key endpoint, including downloads and mutating operations with synthetic records.
7. **Compare coverage:** list unobserved operations, 401s, missing roles, or missing prerequisite data.
8. **Triage and fix:** link findings to requests/responses, code, patches, and regression tests.

**Practice completion criteria:** identify at least one test focus unique to each architecture; demonstrate live observation of key SPA APIs; run A/B permission checks; separate automated alerts from confirmed flaws; and document coverage gaps.

## 12. Misconceptions to Avoid

| Claim | Accurate Assessment |
|---|---|
| "An SPA has only one page, so its attack surface is smaller than an MPA." | One HTML shell can drive dozens of APIs, operations, and states; measure by behavior. |
| "Scanning `/app` covers the SPA." | Must execute JS, capture API traffic, discover routes, and test roles/operations. |
| "Hiding `/admin` routes on the client protects admin APIs." | Authorization must be enforced server-side for every operation. |
| "MPAs lack APIs; SPAs always use cross-origin APIs." | MPAs can use AJAX/APIs; SPAs can call same-origin APIs and use SSR/hydration. |
| "Only MPAs suffer from CSRF because SPAs use JavaScript." | CSRF depends on auto-sent browser credentials and state changes, not architecture labels. |
| "CORS protects data even without API permission checks." | CORS governs browser response reads; the server must still authenticate and authorize. |
| "ZAP reported zero bugs, so the SPA is secure." | Must know how many APIs, roles, stateful flows, and checks actually ran. |
| "Running Semgrep/CodeQL makes ZAP unnecessary." | SAST inspects code, DAST inspects runtime behavior; each catches blind spots of the other. |
| "Modern frontend frameworks prevent all XSS automatically." | Default escaping helps, yet custom HTML APIs, libraries, and URL/DOM handling still need testing. |

## 13. Self-Assessment Questions

**Question 1.** An SPA returns **index.html** for **/app/profile**, **/app/orders**, and **/app/admin**. The scanner reports visiting all three URLs with zero alerts. How many APIs were tested?

**Suggested Answer:** Indeterminate. Check Network logs and observed API operations, session state, requests/responses, and per-feature tests. The crawler may simply have fetched the same HTML shell three times.

**Question 2.** An MPA renders order details at **GET /orders/42** and an SPA fetches JSON at **GET /api/orders/42**. What mandatory requirement do both share?

**Suggested Answer:** Both HTML and API endpoints require authentication, session/user object-level authorization, output field filtering, and policy-compliant caching. UI or client-router guards are insufficient.

**Question 3.** An SPA uses HttpOnly cookies and JavaScript sends **POST /api/profile**. Since it is an SPA, can CSRF testing be skipped?

**Suggested Answer:** No. Browsers may auto-send cookies on certain requests; test CSRF based on server authentication, cross-site conditions, SameSite, CSRF tokens/Origin checks, and action impact.

**Question 4.** ZAP shows most SPA requests returning **302 /login**. What is a sound conclusion?

**Suggested Answer:** Coverage of authenticated APIs is **insufficient**; configure test accounts/contexts and verify session handling. Never treat this as a complete system scan.

**Question 5.** When do you need both Semgrep/CodeQL and ZAP?

**Suggested Answer:** Whenever you have source code and a test deployment: SAST catches risks in code paths early; ZAP and API tests verify responses, deployment config, and runtime authorization flows. Combining both fits DevSecOps.

## References

- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — methodologies for authentication, authorization, input validation, client-side, and API testing.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — BOLA, BFLA, and API risks.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — spider, AJAX Spider, authentication, contexts, passive and active scans.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — contextual escaping/sanitization and DOM sinks.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html) — CSRF by cookie and auth mechanism.
- [MDN Web Docs — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy) and [CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — browser origin security model.
- [Semgrep Docs](https://semgrep.dev/docs/) and [CodeQL Docs](https://codeql.github.com/docs/) — SAST, rules/queries, and alert triage.

**Takeaway:** MPAs generally expose functionality through **HTML, links, forms, and server routes**, whereas SPAs expose additional behavior through **JavaScript, APIs, and browser state**. Never measure test quality by crawled page count; correlate **operations, permissions, state, and evidence**. SAST surfaces risks in code; DAST and contextual tests verify the live system actually handles requests securely.
