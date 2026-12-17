# Role of an Intercepting Proxy in Observing and Modifying Traffic

In dynamic security testing (DAST), many vulnerabilities are not obvious from the web UI alone. A "Delete" button may be hidden while the API still accepts the request; a form may validate length in the browser while the server does not; a response may leak information the UI never displays. An **intercepting proxy** is a tool placed between the client and the test server to **observe**, **pause**, **modify**, **forward**, or **replay** HTTP exchanges within permitted scope.

This lesson belongs to the **DAST Mechanisms** chapter of the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish **SAST** (static source code analysis) from **DAST** (testing a running application), evaluate and verify findings, handle false alerts, and integrate **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. Here, the focus is using an intercepting proxy as **a controlled observation and verification tool**, never as a tool implicitly allowed to alter arbitrary requests.

After this lesson, you can:

- Explain the intercepting proxy's position in the client–server flow and the differences among an HTTP proxy, reverse proxy, browser DevTools, and active scanning tools.
- Read and reconcile **method, URL, headers, cookies, body, status code, response headers, and response body** of an HTTP transaction.
- Understand how HTTPS observation works via intermediary TLS in a **test browser**, along with limitations caused by certificate pinning, HTTP/3, or non-proxied flows.
- Use **OWASP ZAP** to launch a browser via the proxy, inspect History/Sites, set breakpoints on requests/responses, modify content, and resend requests.
- Design tests for **object-level authorization, server-side validation, CSRF, login sessions, and response handling** without exceeding authorized scope.
- Distinguish **what was directly observed** from **inferences needing verification**, protect sensitive data, and feed DAST evidence into CI/CD workflows.

> **Safety principle:** intercept and modify traffic only for authorized applications, accounts, data, and environments. Any request modification can create real side effects; use isolated staging, test accounts, and pre-approved actions.

## 1. What Is an Intercepting Proxy?

An intercepting proxy in web testing is an **intermediary point controlled by the tester**. Instead of the browser connecting directly to the application, the browser is configured to route requests through the proxy; the proxy displays messages, can pause or edit them, and forwards them to the server. Responses from the server return through the proxy before reaching the browser.

~~~mermaid
sequenceDiagram
    participant B as Test browser
    participant P as ZAP Intercepting Proxy
    participant S as Staging application
    B->>P: HTTP request
    Note over P: Observe / intercept / edit per authorization
    P->>S: Forwarded request
    S-->>P: HTTP response
    Note over P: Inspect / optionally edit response
    P-->>B: Response to browser
~~~

When **no breakpoint is set**, the proxy usually forwards traffic relatively automatically while logging details for review. When a **breakpoint** is enabled, the proxy can pause **a request before the server receives it** or **a response before the browser receives it**.

**Distinguish the two directions:**

- **Intercept/edit request:** changes the content that **the server will receive**. Useful for testing authentication, authorization, or input handling.
- **Intercept/edit response:** changes the content that **the client will receive or display**. Does not mean the server saved or accepted the modified value.

### 1.1. Why Are Proxies Useful in DAST?

A web interface often enforces frontend constraints: disallowing negative numbers, hiding role fields, disabling buttons upon session expiry, or showing only the current user's resources. Yet the client is not an absolute trust boundary. Testers can use a proxy to **compare server behavior** when valid data is modified under control.

Checks must be verified independently:

| Question | What does the proxy help do? | Required concluding evidence |
|---|---|---|
| Does the server enforce validation? | Modify body/parameter values before sending | Response and confirmation of no unintended side effects |
| Does the server check object permissions? | Swap ID to another test account's resource | Inspect outcome, owner/tenant, and post-request data |
| How does session state behave? | Inspect cookies/tokens and expiry cases | Server actually rejects invalid requests |
| Is there CSRF protection? | Inspect tokens/Origin and state-mutating requests | Valid browser behavior, cross-origin policy, and server check |
| Does the API return sensitive fields? | Inspect response body before UI hides fields | Verify who received sensitive data |
| Do redirects leave scope? | Inspect `Location` on `30x` responses | Do not automatically follow unauthorized destinations |
| Is a SAST finding feasible? | Craft requests reaching the exact endpoint/branch | Cross-check source→sink and runtime |

**A proxy does not automatically detect all the flaws above.** It provides visibility and control over messages; testers still supply hypotheses, scope, scenarios, and evaluation criteria.

## 2. Reading the Structure of an HTTP Transaction

An HTTP request consists of **request target**, method, headers, and an optional body depending on method. A response has status, headers, and body. In ZAP, distinguish data **sent by the browser**, **forwarded by the proxy**, and **returned by the server**.

### 2.1. Example Authorized Request in Staging

~~~http
GET /api/orders/2001 HTTP/1.1
Host: shop.staging.example.test
Accept: application/json
Cookie: SESSION=[TEST_SESSION_A]
X-Request-ID: review-001
~~~

Reading the message:

- **GET** is the method; do not assume every GET lacks side effects since applications can misimplement methods.
- **/api/orders/2001** is the request target containing a resource ID.
- **Host** specifies the requested virtual host; for HTTPS, TLS/SNI host and connection also matter.
- **Accept** indicates the content type desired by the client.
- **Cookie** carries session state; real values are secrets and must be masked in reports.
- **X-Request-ID** is an illustrative correlation ID useful for matching logs if supported by the app.

Simulated response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
X-Request-ID: review-001

{"id":2001,"ownerId":"test-user-a","status":"draft"}
~~~

This response illustrates only that **account A can view one of A's own orders**. It does not yet tell whether account B can access that order; a separate authorization test is needed, using synthetic data only.

### 2.2. Elements to Cross-Check When Reading History

| Element | Testing question | Common mistake |
|---|---|---|
| Method | Do GET, POST, PUT, PATCH, DELETE match proper semantics? | Looking only at URL while ignoring method |
| Scheme/host/port | Is the request targeting the authorized staging host? | Automatically following links or redirects to production |
| Path/ID | Where does ID come from; does server check owner? | Treating hidden UI IDs as sufficient authorization |
| Query/body | Does the backend actually process the input? | Trusting client-side validation alone |
| Content-Type | Is body JSON, form, multipart, or another format? | Corrupting body syntax then inferring a vulnerability |
| Authorization/Cookie | Which test session, role, or token is active? | Mixing A/B sessions or leaking tokens in logs |
| Origin/Referer/CSRF token | Are state-changing actions bound properly? | Confusing proxy replay with a browser-originated request |
| Status/Location | Did server return 200/3xx/4xx/5xx, and where does it redirect? | Assuming 200 always means business success |
| Response body | Is data inappropriate for the role? | Reading only the UI rather than raw responses |
| Response headers | Cache, `Set-Cookie`, CSP, CORS, security headers | Assuming a header's presence means the policy is completely sound |
| Timing/size | Abnormal response, heavy load, broken data? | Concluding a security flaw from timing alone |

**Headers and bodies must be interpreted in execution context.** A 403 status may prove the server denied one specific action under one condition, not that every route and role is correct.

### 2.3. HTTP/1.1, HTTP/2, and Proxy Display

Examples above use readable HTTP/1.1 notation. With **HTTP/2**, requests use pseudo-headers like **:method**, **:scheme**, **:authority**, **:path** and binary framing; tools typically present a human-readable form for review. **HTTP/3** runs over QUIC and may bypass the same TCP proxy path; observed behavior depends on browser/proxy and configuration.

**Never mistake the ZAP UI rendering for the exact bytes received by the server.** When strict verification is required, check server logs, outbound proxies, and network paths.

## 3. Comparing Intercepting Proxies with Similar Tools

| Tool | What does it observe? | What can it modify? | Limitations |
|---|---|---|---|
| **Intercepting proxy** (ZAP) | HTTP requests/responses routed through proxy | Requests pre-server; responses pre-browser; replay | Misses traffic not routed through proxy |
| **Browser DevTools Network** | Browser-level requests/responses, timing, initiator | Can edit/replay depending on browser features | Not a gateway for all clients; replay constrained by tool |
| **Reverse proxy / API gateway** | Traffic between clients and backends | Rewrites/filters per deployment policy | Part of runtime infrastructure; different goal from pentest proxy |
| **Packet capture** | Network-interface packets | Mainly passive; modifying packets needs other tools | HTTPS is encrypted without TLS context |
| **SAST (Semgrep, CodeQL)** | Source code and data-flow models | Does not alter runtime requests | May lack runtime config/behavior |
| **Automated DAST scanner** | Traffic, responses, testable points | Crafts test requests per rules and scope | Requires authorization; false positives/coverage gaps |
| **Server logs/tracing** | Server-side behavior, connections, side effects | Does not modify traffic by default | May omit full requests/bodies; secrets must be scrubbed |

**Proxy's role:** bridging source-code hypotheses to observable HTTP evidence. For instance, SAST detects `@RequestParam id → repository.findById(id)` without visible ownership checks; a proxy tests permissions with two staging accounts and inspects responses.

## 4. HTTPS: How Does the Proxy See Encrypted Content?

For **plain HTTP**, content can be read directly over the HTTP proxy connection. For **HTTPS**, browsers typically establish a tunnel using HTTP **CONNECT** to the target host. If the proxy only forwards the tunnel without terminating TLS, it cannot read encrypted HTTP bodies.

To test HTTPS, a tool like ZAP can perform **TLS interception**:

1. The test browser sends CONNECT to the proxy.
2. The proxy establishes a TLS session with the target server and presents a surrogate certificate signed by a **ZAP-specific root CA** to the browser.
3. The test browser trusts this CA per deliberately configured test settings.
4. ZAP decrypts in the middle, allowing inspection/editing of HTTP, then re-encrypts on each side of the connection.

~~~mermaid
flowchart LR
    B["Test browser"] -- "TLS session 1" --> P["ZAP + trusted CA in test profile"]
    P -- "TLS session 2" --> S["Staging server"]
    P --> O["Display request/response in proxy"]
~~~

**This is not automatic behavior of normal TLS.** It works only if the client **deliberately trusts the test CA** or is configured to use an equivalent interception mechanism.

### 4.1. Rules for Safe Test CA Usage

- Prefer **Launch Browser** from ZAP or a **dedicated test browser profile** already configured for proxy and certificate trust.
- If manual setup is needed, import the **ZAP Root CA** only into the trust store of the test browser/profile—**never distribute that CA to real users or production systems**.
- Keep the test CA's **private key** on managed machines/sessions; never commit certificate keys into repositories, tickets, or logs.
- Once testing ends, remove the test CA from trust stores and restore proxy settings per policy.
- For apps with **certificate pinning**, **mutual TLS (mTLS)**, or custom trust stores, the proxy may fail to decrypt; never disable/bypass security controls on production apps. Use test builds or owner-approved environments.

### 4.2. HSTS, TLS Certificates, and Connection Errors

**HSTS** forces browsers to use HTTPS by policy, though it is not an "automatic proxy blocker" in all scenarios. If a browser does not trust the surrogate certificate, it raises a certificate error. Where pinning/mTLS blocks interception, server-side instrumentation or test-environment logs may be needed.

**Never choose to click through all TLS errors on a real browser** just to inspect requests. When errors occur, check first:

1. Is the browser actually routing through the ZAP proxy?
2. Is the proxy's Root CA trusted in the **right** profile?
3. Is the target host within scope?
4. Does the app use pinning, mTLS, or incompatible connections?
5. Are HTTP/3, service workers, another proxy, or bypass rules active?

## 5. Preparing a Safe ZAP Environment

The guide uses **OWASP ZAP Desktop** as an example. Menu names/UI elements can change across versions, so consult the documentation for your specific ZAP release.

### 5.1. Illustrative Test Scope

Suppose an order management application runs at:

- **https://shop.staging.example.test** — UI and API.
- **https://api.staging.example.test** — partial test API.
- **https://login.identity-vendor.test** — third-party IdP **not authorized for scanning**.
- **https://shop.example.test** — production **out of scope**.

In this example, **.test** hosts are illustrative addresses, not public sites to test. Testing is permitted only on isolated staging with synthetic accounts and data.

**Before enabling interception, ensure:**

- Approved list of **hosts/schemes/ports/paths**.
- Impactful endpoints excluded: payments, sending emails, bulk deletes, account resets.
- Test accounts A/B with defined sample resources and resettable state.
- Rate, duration, request-volume limits, and active testing boundaries.
- Way to observe side effects or server logs for verification.
- Policy for handling secrets in History/reports.

### 5.2. Two Ways to Route a Browser Through the Proxy

**Option A — ZAP-launched browser:** use **Quick Start → Manual Explore → Launch Browser** (or equivalent in your version). This is convenient because the browser session is pre-configured to route through ZAP with test certificate trust handled. Still verify the actual port and browser profile.

**Option B — Manual configuration:** route the test browser to ZAP's listener address, commonly **127.0.0.1:8080** by default, though **the port may have been changed**. For HTTPS interception, configure the CA as above and confirm target hosts are in scope.

Do not apply proxy settings to the **entire operating system or primary user profile** when only one test session is needed. Avoid sending browsers holding personal or production logins through tools that record `Cookie`/`Authorization`.

### 5.3. Scope, Context, and Modes

In ZAP:

- **Context** uses include/exclude rules to group an application's URLs.
- **Scope** is the set of URLs from Contexts marked **in scope**.
- **Protected Mode** restricts potentially dangerous actions to URLs in Scope.
- **Safe Mode** blocks potentially dangerous actions; Standard/ATTACK behave differently and are unsuitable as defaults when scope is unclear.
- Different exclude types (**Context, Spider, Scanner, Proxy**) do not carry identical meanings and do not replace network egress policies.

Example of a very tight host regex:

~~~regex
^https://shop\.staging\.example\.test(?:/.*)?$
~~~

Never use loose expressions like **.*example.test.*** as they can accidentally match other hosts, including production or lookalike domains. If the app uses queries, non-default ports, or redirects, write and test both allowed and rejected cases.

**ZAP's Scope must not be treated as a browser firewall.** Browsers can still fetch CDNs, iframes, scripts, or send requests outside Scope; some traffic bypasses ZAP. Where touching external destinations is strictly forbidden, isolate staging and enforce **egress** blocks at the runner/browser/network layer.

## 6. Observing Traffic Without Editing

Before setting breakpoints, open the app via the proxy and capture a **baseline**.

### 6.1. Baseline Capture Workflow

1. Open the approved staging URL in a test browser routed through ZAP.
2. Perform a low-impact **read operation**, such as viewing a synthetic order list.
3. In **History**, locate the matching request by method/path, timestamp, and correlation ID.
4. Inspect **Request** and **Response**; verify host, query, cookies, status, content-type, and body.
5. Inspect the **Sites tree** to see observed URLs, while **never assuming every URL in History/Sites is in scope**.
6. Save a secret-masked sample request and expected outcome.
7. If an SPA fires multiple concurrent requests, use the browser's Network tab to inspect initiators and async ordering.

### 6.2. Mapping Application Flow from Traffic

Observing a sample user session might reveal:

~~~mermaid
flowchart TD
    A["GET /app"] --> B["GET /api/me"]
    B --> C["GET /api/orders"]
    C --> D["GET /api/orders/2001"]
    D --> E["PATCH /api/orders/2001"]
    E --> F["GET /api/orders/2001 (reload)"]
~~~

In this diagram:

- **GET /api/me** confirms which session the browser holds.
- **GET /api/orders** shows the resource listing API.
- **GET /api/orders/2001** shows fetching details by ID.
- **PATCH /api/orders/2001** can mutate state, so **never auto-replay** without resettable test data.
- The final GET may confirm changes, though it must be compared against server-persisted state.

### 6.3. What History Does Not Automatically Prove

- A request appearing in History **does not mean** the server processed it successfully.
- Absence of a request **does not mean** it doesn't exist: browser caches, service workers, QUIC, WebSockets, or separate network paths may bypass it.
- Seeing tokens/cookies in the proxy is normal when decrypting your own test session; **never deduce a token-leak vulnerability** simply because data appears in an authorized debugging tool.
- A passive scan result is an **alert requiring review**, not proof of exploitation.
- A URL appearing in Sites does not grant active-scan permission; rely strictly on approved scope.

## 7. Breakpoints: Pausing Requests to Verify Server Behavior

**Breakpoints** pause a message before forwarding. In ZAP, breaks can be set for requests, responses, or conditional patterns on message attributes. Specific keys/menus vary by version.

### 7.1. Lifecycle of a Request When Break Is Enabled

~~~mermaid
flowchart LR
    B["Browser creates request"] --> I["Proxy holds request"]
    I --> C{"Decision"}
    C -- "Continue" --> S["Server receives request"]
    C -- "Edit + Continue" --> M["Server receives modified request"]
    C -- "Drop" --> D["Request not forwarded"]
    S --> R["Server returns response"]
    M --> R
    R --> P["Proxy / Browser"]
~~~

Key takeaways:

- Editing a **request before sending** changes what the server receives on that attempt.
- Choosing **Drop** may cause the browser to error or time out; that is **not evidence** the server rejected the request.
- Editing a response on a response breakpoint changes only **what the browser sees**; the server already produced the original response earlier.
- While the browser is waiting, do not repeatedly click a button; doing so can fire unintended duplicate requests.

### 7.2. Fields That Can Be Adjusted

| Location | Controlled edit example | What to verify |
|---|---|---|
| URL path | Swap synthetic resource ID A → B | Server-side authorization, not just UI |
| Query | Try boundary values beyond frontend limits | Server-side validation |
| JSON body | Change an allowed field / add an unexpected field | DTO binding, mass assignment, edit permissions |
| Form body | Alter hidden field value | Does server trust client-submitted inputs? |
| Cookie/session | Swap test session or omit cookie | Server rejects invalid auth |
| CSRF token/Origin | Use invalid state in test scenario | Anti-CSRF mechanisms and cookie config |
| HTTP method | Change method in API test, when approved | Method authorization, side effects, routing |
| Accept/Content-Type | Test server parsing and content negotiation | Never conclude a bug if body syntax is merely invalid |
| Response JSON | Simulate altered displayed data | Test **client-side** trust boundary, not server persistence |

**Never escalate privileges arbitrarily or test against real data just to "see if it works."** Use accounts, IDs, and synthetic data prepared by the system owner.

### 7.3. Request Body, Content-Length, and Encoding

When modifying JSON or form bodies:

- Keep **Content-Type** aligned with the transmitted format.
- Verify valid JSON, UTF-8 encoding, required fields, and field names.
- Some proxies automatically recalculate **Content-Length**, chunking, or framing; **never assume** exact bytes on the wire match edited text verbatim.
- Bodies may be compressed or multipart; raw edits breaking format can trigger parse errors instead of testing business logic.
- If the server returns 400 due to malformed JSON, do not conclude business guards worked.
- For uploads, use only harmless files within test size limits.

### 7.4. Caution with Session State

The proxy displays **Cookie** or **Authorization** because it sits in the test browser's traffic path. Those are authentication secrets:

- Never expose real tokens in screenshots or public reports.
- Never copy tokens to unauthorized machines/users.
- Never swap session A for B and interpret results without confirming which account is active.
- Never replay state-mutating transactions without resetting data/agreeing on idempotency.
- Watch out for CSRF tokens, timestamps, one-time tokens, and nonces causing replayed requests to fail due to **staleness**, not a security control against other bugs.

## 8. Core Practice: Testing Resource Permissions with Two Test Accounts

**Scenario:** test account A owns order **2001**; test account B owns order **2002**. Business rule: a regular account **must not view another's order**. Both orders exist in simulated staging and contain no real customer data.

### 8.1. Baseline with Two Sessions

Record expected outcomes:

| Session | Request | Expected |
|---|---|---|
| A | `GET /api/orders/2001` | 200 and order A data |
| B | `GET /api/orders/2002` | 200 and order B data |
| A | `GET /api/orders/2002` | 403 or 404, per app design |
| B | `GET /api/orders/2001` | 403 or 404, per app design |

**Both 403 and 404 can be valid denials** depending on resource-existence disclosure policy. Tests must inspect **returned data** and permission conditions rather than enforcing one status code across all systems.

### 8.2. Intercepting and Editing A's Request

While A is logged into the test browser:

1. Open A's order details page and confirm the GET request to **/api/orders/2001** in ZAP.
2. Save a session-masked baseline record.
3. Use a breakpoint or resend feature to **change only the path ID to 2002**, keeping A's identity, method, and valid headers intact.
4. Send the modified request only if the scenario **A reading B's synthetic data** is approved.
5. Inspect the response and cross-check server logs/owner field.
6. Do not iterate across batches of IDs or expand into other tenants/accounts.

Illustrative request after swapping ID:

~~~http
GET /api/orders/2002 HTTP/1.1
Host: shop.staging.example.test
Accept: application/json
Cookie: SESSION=[TEST_SESSION_A]
X-Request-ID: review-authz-002
~~~

If the server returns:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"access_denied"}
~~~

this is evidence the server **denied this read access under test conditions**.

If the server returns **200** with B's order details, **BOLA/IDOR can only be confirmed** after verifying B is truly the owner, A has no sharing/admin rights, and the returned data belongs to B. A 200 might be legitimate if the order is publicly shared or A has appropriate permissions; establish business rules before filing a finding.

### 8.3. Matrix to Avoid Misinterpretation

| Observation | Preliminary conclusion | Further verification |
|---|---|---|
| 403/404 with session A and ID B | Sign of permission checks on this path | Update/delete APIs and other roles need separate tests |
| 200 yet body holds only public info | Insufficient to conclude BOLA | Check public/shared resource policy |
| 200 with B's private data while A lacks access | Serious, grounded basis for BOLA | Verify owner/role, save redacted evidence |
| 302 to login page | Session may have expired | Re-verify session A validity |
| 401/403 due to bad CSRF token on GET | Possible misconfiguration or bad test setup | Check endpoint/method and security policy |
| 500 due to malformed request edit | Bug needing separate analysis | Read logs; never automatically call it BOLA |
| 200 yet app returns none of B's data | No content leak observed | Inspect response and actual state |

**Observing abnormal behavior does not replace impact analysis.** Save both original and modified request/response pairs, timestamps, accounts, and permission assumptions.

## 9. Validation Practice: Modifying Data Blocked by the Frontend

Suppose the UI restricts **quantity** between 1 and 10 when updating a test cart:

~~~http
PATCH /api/cart/items/sku-test HTTP/1.1
Host: shop.staging.example.test
Cookie: SESSION=[TEST_SESSION_A]
Content-Type: application/json

{"quantity":2}
~~~

The frontend may use a numeric input with min/max to stop users from typing 0. That is solely **UX/client-side validation** and does not prove the server checks it.

### 9.1. Authorized Scenario

1. Create a resettable test cart.
2. Capture a valid **PATCH** request and record cart state beforehand.
3. Change only **quantity** to **0** or **11** in staging, keeping JSON valid.
4. Forward the request via ZAP within approved scope.
5. Inspect status, response body, and reload the cart to confirm whether data changed.
6. If rejected, verify no unexpected side effects occurred.
7. Reset the test cart and record results.

### 9.2. Evaluating Results

| Outcome | What is proven |
|---|---|
| 400/422 and cart unchanged | Server has a rejection mechanism for bad input in this scenario |
| 200/204 and cart saves out-of-bounds value | Grounded basis for business validation flaw |
| 200 yet cart unchanged, body states error | Understand the API contract rather than inferring from status |
| 400 yet DB still updated before error | Unexpected side effect requiring remediation |
| 401/302 due to lost session | Test no longer compares validation accurately; restore baseline |
| 409 due to optimistic locking | Check version/ETag; do not treat as passed validation |

Conclude "server-side validation is sound" only when **the request is rejected per business rules** and persisted state stays consistent. If the API returns an unexpected status due to session expiry, classify the test **incomplete** rather than recording a false pass.

## 10. Intercepting and Editing Responses: Testing Client-Side Trust Boundaries

When the server returns a response, the proxy can pause the message before it reaches the browser, then edit JSON/HTML/headers to observe how the frontend reacts.

Example API response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"displayName":"Tester A","canEdit":false}
~~~

In the test browser, a tester can change **canEdit** to **true** in the response sent to the browser, then see if the UI renders an edit button.

**Distinguish clearly:**

- **If the UI shows the new button:** proves the frontend relies on response data to render controls.
- **Does not prove server granted permissions to A**: the server may still reject PATCH/DELETE when the user clicks the button.
- **If the API permits the unauthorized action:** verify the actual request, account, resource, and side effects; only then is there basis for broken authorization.

~~~mermaid
flowchart TD
    R["Server returns canEdit=false"] --> P["Proxy edits response to canEdit=true"]
    P --> U["Browser shows feature"]
    U --> A{"Does test user perform approved action?"}
    A -- "Yes" --> S["Server receives action request"]
    S --> D{"Server enforces authorization?"}
    D -- "Yes, rejects" --> N["Confirms client trust/UI behavior only"]
    D -- "No, accepts unauthorized" --> Y["Authorization finding to verify"]
    A -- "No" --> N
~~~

### 10.1. Response Tampering Can Alter Browser Sessions

Sometimes editing bodies or headers like **Set-Cookie**, **Location**, or **Content-Security-Policy** alters browser state or navigation. Never recklessly edit responses in active login or transaction flows. Use a dedicated profile, reset capability, and record the **original response**.

When editing responses in the proxy, reports must state clearly:

- What the **original server response** was.
- What the **modified response sent to the test browser** was.
- How the frontend reacted.
- Whether or not a follow-up request was accepted by the server.

**Never cite proxy-modified response content as evidence that the server leaked or stored that value.**

## 11. Resend/Replay: How Does It Differ from Editing a Pending Request?

**Breakpoints** pause live in-flight flows. **Resend/replay** takes a previously recorded HTTP request and sends it again, optionally after edits. In ZAP, resend/request editor features and supporting add-ons assist manual request replay; exact action names depend on version.

| Property | Breakpoint | Resend/replay |
|---|---|---|
| Timing | In-flight request/response passing through proxy | Based on a previously recorded request |
| Browser impact | Browser is usually waiting | Not necessarily linked to open UI |
| Editable | Yes, before continuing | Yes, on a copy of the request |
| Best suited for | Understanding real requests after UI actions | Comparing one variable across trials |
| Main risks | Holding requests too long, session timeouts, duplicate sends | Repeating side-effecting actions, stale tokens |
| Must check | Browser state, edited content | Session, tokens, CSRF, nonces, timestamps, idempotency |

### 11.1. Why Can Replay Cause Wrong Conclusions?

- **Expired tokens:** old requests return 401/403 even if the original endpoint worked.
- **One-time CSRF tokens:** a rejected replay does not prove all CSRF flows are properly protected.
- **Idempotency:** an order-creation POST might create **two records** if sent twice; replay only with resettable environments.
- **ETag/If-Match:** a PATCH may return 412 due to version mismatch rather than field validation.
- **Load balancers/session affinity:** replays hitting a different instance may yield state differences.
- **Browser protections:** requests resent directly by a proxy **are not subject to all browser CORS policies**. Never conclude CORS is bypassed just because a proxy sent an HTTP request.

**Comparison principle:** vary only one factor at a time, keep meaningful preconditions constant, use synthetic data, and inspect real post-action state.

## 12. Applying Proxies Across Security Testing Categories

### 12.1. Authentication and Sessions

Proxies record test-account login/expiry/logout flows, helping distinguish:

- Cookie **Secure**, **HttpOnly**, **SameSite**, and **Path/Domain** scope.
- Authorization Bearer tokens via headers.
- HTTP statuses/redirects upon session expiration.
- Whether the server genuinely invalidates sessions after logout.
- Session renewal or token rotation and whether clients accept stale tokens.

**Caution:** the proxy can view **HttpOnly** cookies because it inspects HTTP after TLS interception; that **does not prove browser JavaScript can read HttpOnly**. HttpOnly restricts JS cookie access, not the user's own proxy inspecting headers.

### 12.2. Authorization and BOLA/IDOR

Use **two test accounts** and synthetic resources to swap IDs in paths/bodies; check whether the server binds resources to subject/tenant/role. Never rely on UI-hidden links or status 200 alone.

### 12.3. Input Validation and Mass Assignment

Capture a valid request, substitute boundary values or add disallowed JSON fields in DTOs, and verify the server **does not persist** rule-violating changes. Never conclude safety from an unexplained 400 error.

### 12.4. XSS and Output Handling

Proxies reveal whether inputs appear in HTML/JSON responses. However:

- Reflected data **does not equal XSS**; inspect whether the browser inserts data as text or HTML in the DOM and check output encoding.
- JSON containing special characters is **not inherently dangerous** if clients consume it through safe APIs.
- Manually edited responses do not prove the server has reflected XSS.
- For markup-character probes, use benign markers in authorized contexts.

### 12.5. CSRF

Inspect **Origin**, **Referer**, CSRF tokens, cookies, and state-changing request behavior. When testing missing/invalid tokens on staging, know whether the endpoint uses cookie sessions or another auth scheme. A proxy resend differs from **a cross-origin page firing a request from a browser**, because proxies do not enforce browser CORS and cookie policies identically.

### 12.6. CORS

Proxies expose **Access-Control-Allow-Origin**, **Access-Control-Allow-Credentials**, and **OPTIONS** preflights. Yet CORS is a **browser rule governing whether JS can read responses**, not a firewall blocking arbitrary client requests. Test from a browser with an appropriate origin to evaluate impact; never treat ZAP reading a response as proof of broken CORS.

### 12.7. SSRF and Redirects

Proxies show **inbound requests to the app** and responses with `Location`. However, **outbound requests from the backend to other services** may not route through the browser proxy. To verify SSRF, combine HTTP stubs, server-side tracing, or egress logs. Never point test URLs at unauthorized internal or external systems.

### 12.8. Headers, Caching, and Sensitive Info

Check whether responses expose tokens, passwords, PII, or internal configs to unauthorized roles. **Cache-Control: no-store** can suit sensitive data; **CSP**, **HSTS**, and **X-Content-Type-Options** can help mitigate risk. Yet a single header never proves an entire application secure.

## 13. Technical Limitations of Intercepting Proxies

### 13.1. Not All Traffic Flows Through the Proxy

Some traffic sources may never appear in History:

- Browser profiles or native apps not using the configured proxy.
- OS or application **proxy bypass lists**.
- Direct HTTP/3/QUIC in setups where the proxy does not handle that transport.
- Requests sent **from the server** by backends, queue workers, or background jobs without going through the browser proxy.
- Caches, service workers, or client-side state preventing requests from **leaving over the network**.
- Certain WebSocket, streaming, or gRPC connections depending on support configuration.
- Mobile apps using certificate pinning or custom trust stores.
- mTLS/SSL pinning, proxy auth, or connections dropped prior to ZAP decryption.

Therefore, **not seeing a request ≠ the request does not exist**. Use DevTools, access logs, observability, and network controls as needed.

### 13.2. HTTP/2, WebSocket, SSE, GraphQL, and Multipart

| Technology | Observation notes |
|---|---|
| HTTP/2 | GUI may display readable HTTP form rather than raw binary frames |
| HTTP/3 | QUIC paths may need fallback/special config for traffic to hit the proxy |
| WebSocket | Starts with HTTP handshake followed by message frames; needs supporting tool/tab |
| SSE | Long-lived streaming response; may not "finish" like short requests |
| GraphQL | Multiple operations share `/graphql`; read JSON body and variables |
| Multipart upload | Boundaries and binary bodies; broken edits may merely cause parse errors |
| gRPC | HTTP/2 and protobuf; unreadable as REST JSON without an appropriate decoder |
| SPA | Emits dynamic fetch/XHR post-render, affected by cache or service workers |

**Proxy coverage equals coverage of traffic it receives**, not the entire application architecture. ZAP AJAX Spider, API imports, or browser automation supplement discovery, though every tool needs its own scope and authorization checks.

### 13.3. Modified Data May Not Match What the Server Actually Receives

Some proxies automatically update `Content-Length`, alter `Connection` headers, adjust encoding/HTTP versions, or normalize requests during forwarding. Especially when debugging tricky requests, cross-check **server-side logs** and request correlation IDs. Do not assume wire representation or parser behavior matches the text shown in the editor.

## 14. Scope Limits and Operational Safety

An intercepting proxy capable of modifying requests is powerful: a hidden button can become an active request, a token can leak into logs, or a redirect can take the browser outside staging. Establish constraints upfront:

1. **Written authorization:** who approved it, which hosts/paths/methods, time window, test types, and impact caps.
2. **Test accounts:** use A/B and synthetic resources; never use production cookies or real customer data.
3. **Exact scope:** host/scheme/port/path allowlists, excluding logout, payments, notifications, bulk deletions.
4. **Redirects:** re-check scope before following new targets; stop if unauthorized.
5. **Rate/concurrency:** favor bounded manual actions; do not enable active scans/fuzzing when only observation is permitted.
6. **Network barriers:** prevent browsers, add-ons, or scripts from reaching unapproved domains.
7. **Secrets:** mask tokens, `Cookie`, `Authorization`, and sensitive data in screenshots and artifacts.
8. **Session hygiene:** never import test CAs/proxy settings into personal profiles or production machines.
9. **Side-effect evaluation:** snapshot state and ensure reset capability before replaying POST/PATCH/DELETE.
10. **Stop immediately upon scope breach:** save minimal evidence, notify the owner, and fix policy before retrying.

### 14.1. Why Protected Mode Alone Is Not Enough for Every Risk

ZAP's Protected Mode restricts **ZAP-controlled dangerous actions** to Scope. It **does not replace** network configuration, stop browsers from loading external images/CDNs, govern other pipeline tools, or prevent all side effects of valid requests hitting in-scope endpoints.

Clearly distinguish **authorized addresses** from **authorized actions**: permission to hit a staging host does not authorize executing payment transactions or wiping all test accounts.

### 14.2. HTTP History Retention Policy

History can capture session cookies, bearer tokens, CSRF tokens, emails, invoice info, or sensitive responses. Therefore:

- Prefer test environments holding purely synthetic data.
- Select a few representative requests instead of exporting the entire History unnecessarily.
- Mask or strip sensitive tokens/bodies before pasting into tickets and CI systems.
- Apply access controls, encryption, and retention limits per organizational policy.
- Never commit ZAP sessions or raw HARs containing secrets into repositories.
- Remove test CA trust post-session and purge unneeded temporary data.

## 15. Reading ZAP Alerts and Avoiding False Positives/False Negatives

**An alert is a warning from a rule**, not automatically a verified vulnerability. When assessing:

1. Inspect **alert ID/rule**, risk level, and confidence if provided.
2. Open the linked request/response; verify URL, method, status, headers/body, and environment.
3. State the **security hypothesis**: what rule did the server break, and what privileges did the caller hold?
4. Design a minimal test altering one variable, using authorized synthetic accounts/data.
5. Cross-check server-side state or logs to verify real effects.
6. Classify as confirmed, false positive, needs investigation, out of scope, or coverage gap.
7. Where helpful, link SAST findings on the same endpoint/source/sink to locate root causes and fixes.

### 15.1. Examples of Triage Mistakes

| Hasty judgment | Why it is insufficient | Necessary action |
|---|---|---|
| "Status 200 after changing ID is BOLA." | Resource may be shared or role permitted to view | Check owner and permission policy |
| "Status 403 proves the whole system is secure." | Only one route/role/input was tested | Add full authorization matrix |
| "Proxy reads HttpOnly cookie so JS can steal it." | Proxy operates at HTTP/TLS layer; HttpOnly binds JS | Verify using browser semantics |
| "Replay via proxy succeeded so CORS is weak." | Proxies bypass browser CORS enforcement | Test from browser with real origin |
| "Editing response to `admin=true` is privilege escalation." | Local view edits don't alter server privileges | Test server action with real role |
| "Request returned 400 so no side effects happened." | Server may have mutated state before failing | Inspect DB/events/logs |
| "API absent in ZAP means API doesn't exist." | Incomplete discovery, cache, or auth barrier | Cross-check routes, OpenAPI, logs |
| "ZAP didn't flag it so SAST is false positive." | DAST may miss branches, roles, or states | Targeted reproduction from code trace |

### 15.2. False Negatives When Coverage Is Missing

If the proxy saw only **/login** and **/health**, a clean scan **does not** prove auth-gated APIs are secure. The scanner may have failed to log in, had expired tokens, missed SPA rendering, or skipped API imports. When real paths are missing, report **INCOMPLETE/COVERAGE GAP** instead of "overall PASS."

## 16. From Manual Proxy to DAST in CI/CD

In headless CI, no tester watches breakpoints interactively. Proxies can still capture traffic or act as test points, yet verification steps must become **repeatable tests**, independent of stateless manual clicks.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build, unit/integration tests"]
    B --> C["SAST: Semgrep + CodeQL"]
    C --> D["Deploy isolated staging"]
    D --> E["Load scope, test accounts, egress policy"]
    E --> F["ZAP / API import / browser automation"]
    F --> G["Passive scan + authorized active"]
    G --> H["Authorization and validation tests with assertions"]
    H --> I{"Results and coverage met?"}
    I -- "Not yet" --> J["Fix code, config, or tests"]
    J --> A
    I -- "Met" --> K["Triage alerts + save clean evidence"]
    K --> L["Release quality gate"]
~~~

### 16.1. Division of Roles Between SAST and DAST

| Step | SAST (Semgrep/CodeQL) | DAST/ZAP/proxy |
|---|---|---|
| Pre-deployment | Detects patterns and source→sink in code | Cannot yet observe runtime of new build |
| Once staging exists | Maps finding locations to endpoints | Captures real requests/responses |
| Guard verification | Reads branches, sanitizers, authz implementation | Tests server deny/allow via test accounts |
| Coverage measurement | Counts files, languages, queries/rules | Counts routes, methods, roles, states tested |
| False positives | Inspects source/sink/call sites/paths | Compares against real responses and side effects |
| Regression | Rule tests + unit tests | Integration/DAST tests with assertions |
| Gate | Policy on severity and verified findings | Scope, coverage, runtime behavior, scan errors |

### 16.2. Why Avoid Manual Breakpoints in CI?

Breakpoints are built to **pause and wait for human interaction**; if left in an unattended pipeline, jobs hang or time out. In CI, prefer:

- HTTP test scripts/suites with **explicit assertions** and bounded requests over ad-hoc manual edits.
- **ZAP Automation Framework**, passive scans, or baseline scans under approved policies.
- OpenAPI/GraphQL imports or browser automation for SPAs where appropriate.
- Version-controlled contexts, scopes, auth/session configs, and exclusions **without secrets**.
- Minimal request logging, secret-masked reports, and explicit scan/error status reporting.

**Illustrative ZAP baseline command**, strictly for staging environments authorized for testing:

~~~bash
docker run --rm \
  --network test-network \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://shop.staging.example.test \
  -m 1
~~~

**Operational warning:** this is a conceptual example for a Docker environment configured with `test-network` and the corresponding simulated host. The `stable` image tag can change; production CI should pin version/digest and verify CLI flags and outputs for the active ZAP release. Baseline scans still generate HTTP traffic (e.g., spidering for discovery and passive scanning), so run only once the target is approved, scope is enforced, and egress is restricted. For sensitive APIs, tailor discovery to permissions rather than assuming baseline covers every route automatically.

### 16.3. Coverage Matrix for CI Reports

| Route/method | Test role | Observed via proxy? | Assertion present? | Status |
|---|---|---|---|---|
| `GET /api/me` | A/B | Yes | Identifies current account | Tested |
| `GET /api/orders/2001` | A | Yes | A reads A's order properly | Tested |
| `GET /api/orders/2002` | A | Yes | A cannot read B's order | Tested |
| `PATCH /api/cart/items/sku-test` | A | Yes | Invalid quantity rejected and unpersisted | Tested |
| `POST /api/payments/charge` | None | Excluded by authorization | Not run | Out of scope |
| `POST /api/admin/reset-all` | None | Excluded by authorization | Not run | Out of scope |
| `GET /api/reports` | Test Editor | No | No | Coverage gap |

High request volume **does not equal high coverage**: 1,000 GET requests under one role can miss admin/editor flaws or other business states. Reports should tie outcomes to **route × method × role × state × assertion**.

### 16.4. Quality Gates Must Distinguish Outcomes

- **PASS:** tests ran cleanly within approved scope, core assertions passed, and target coverage was met.
- **FAIL:** policy-violating behavior or verified threshold-exceeding finding observed.
- **INCOMPLETE:** scanner crashed, missing auth, missing routes, missing server-side evidence, or missing prerequisite tests.
- **OUT OF SCOPE:** unauthorized endpoints/actions; never roll into PASS.
- **ACCEPTED RISK:** genuine finding with formal exception approval, naming owner and expiration date.

Never adopt a policy of "zero ZAP alerts = safe release" while ignoring authentication, scope, and coverage.

## 17. Troubleshooting Common Interception Issues

| Symptom | Likely cause | Safe check |
|---|---|---|
| Browser opens page yet ZAP History is empty | Browser not using proxy or bypassed | Verify proxy/profile settings and listener |
| HTTPS certificate errors | Test CA untrusted, wrong profile, or pinning | Verify CA config; never bypass TLS on production |
| Only CONNECT visible, no HTTP bodies | TLS interception not active | Check HTTPS/certificate configuration |
| Browser hangs when breakpoint enabled | Request paused | Check Break tab; intentionally Continue or Drop |
| Replay only gets 401 | Session or token expired | Re-authenticate test account, capture fresh baseline |
| Replaying PATCH returns 409/412 | ETag, version, optimistic locking | Check `If-Match` and test resource state |
| POST sent twice | Re-clicked button while waiting, or replayed | Match Request-ID, reset test data |
| SPA requests missing | Cache, service worker, untriggered route | Check browser Network, cache, and real actions |
| Out-of-scope traffic in History | Browser fetched external assets/redirects | Check egress; do not active scan those URLs |
| Proxy CORS "succeeds" yet browser fails | CORS enforced by browser | Test from real origin and DevTools |
| Response edited yet backend unchanged | Response tampering affects client only | Test subsequent action request and server state |
| Body editor unreadable | Compression, multipart, binary, protobuf, or HTTP/2 | Use proper decoder/observation method |
| Server logs don't match editor request | Proxy normalized headers/framing | Use correlation IDs and actual logs |
| SSRF test shows no outbound traffic | Backend calls private network bypassing browser proxy | Combine HTTP stub/egress/server tracing |

**When a message does not appear in ZAP, do not immediately escalate to aggressive scan modes.** First verify the browser actually routes through the proxy and testing actions are approved.

## 18. Practice Exercises and Solutions

### Exercise A — Identifying Interception Point

**Scenario:** you enable a request breakpoint before sending **GET /api/orders/2001**, change the path to **/api/orders/2002**, and press Continue.

**Question:** which request does the server see?

**Answer:** If the proxy applied the edit and forwarded properly, the server receives the request for **/api/orders/2002**. Inspect server logs to confirm the actual request; this checks authorization with authorized test accounts, not as an invitation to guess others' IDs.

### Exercise B — Editing Response and Seeing Admin Button

**Scenario:** original response has **canEdit=false**. In the proxy you change it to **canEdit=true**, and the frontend shows the edit button.

**Question:** is privilege escalation proven?

**Answer:** **No.** You proved only that the client renders the button from response fields. Send a server action against synthetic data; only if the server executes it against authorization rules is there basis for an authorization flaw.

### Exercise C — HTTP 400 After Editing Quantity

**Scenario:** you change quantity to 0; the server returns 400.

**Question:** is server-side validation secure?

**Answer:** Not conclusively. Confirm syntax was valid, session remained intact, 400 came from business validation, and **zero side effects** occurred. Test lower/upper bounds and other entry points.

### Exercise D — HttpOnly Cookie Visible in History

**Scenario:** ZAP displays `Cookie` containing `SESSION` even though the cookie is flagged `HttpOnly`.

**Question:** is HttpOnly broken?

**Answer:** **No.** HttpOnly stops browser JavaScript from reading the cookie; the proxy observes decrypted HTTP transactions in the test session. Treat cookies in History as secrets.

### Exercise E — Replaying a Request via Proxy

**Scenario:** a request with an old test `Authorization` returns 401 on resend.

**Question:** does that prove authorization works on the ID?

**Answer:** **No.** 401 may simply mean the token expired; capture a fresh baseline confirming identity and status before comparing object authorization.

### Exercise F — Observing SSRF Vulnerabilities

**Scenario:** the proxy records a request passing a URL to a preview API. You see no outbound request from the backend.

**Question:** can SSRF be ruled out?

**Answer:** **No.** A browser proxy does not necessarily see backend-initiated network calls. Use HTTP stubs, server/egress logs, and code inspection to verify connected destinations.

### Exercise G — Proxy Resend and CORS

**Scenario:** a request through ZAP receives 200 even though a browser from another origin cannot read the response.

**Question:** can broken CORS be concluded?

**Answer:** **No.** CORS restricts how browser JavaScript reads responses; direct proxy sends skip that enforcement. Test in a browser with the real origin and CORS header policies.

### Exercise H — Zero Alerts Yet Only Login Page Seen

**Scenario:** ZAP finished with 0 alerts; History holds only login and static assets.

**Question:** mark DAST PASS or INCOMPLETE?

**Answer:** **INCOMPLETE/COVERAGE GAP**, because authenticated APIs went untested. Configure test accounts, contexts, login flows, and coverage criteria before using the report as a quality gate.

### Exercise I — Redirect Outside Staging

**Scenario:** a response returns **Location: https://login.identity-vendor.test/**, yet the IdP is unauthorized for scanning.

**Question:** what should you do?

**Answer:** Record the Location without **actively scanning or sending payloads** to that host. Use an approved mock/test IdP, or obtain separate authorization if testing the auth flow; re-apply scope checks on every redirect.

## 19. Final Checklist Before Logging a Finding

- [ ] Host, scheme, port, path, accounts, and data lie within approved scope.
- [ ] Captured original baseline request/response prior to edits.
- [ ] Distinguished request tampering from response tampering and replay.
- [ ] Accurately recorded method, URL, key headers, body, and auth state.
- [ ] Masked tokens, cookies, and personal data in evidence.
- [ ] When using breakpoints, verified whether the message was actually sent or Dropped.
- [ ] When editing bodies, preserved valid syntax and `Content-Type`.
- [ ] When replaying state-changing requests, ensured synthetic data and reset capability.
- [ ] When testing BOLA, confirmed owner/role and A/B permissions with test data.
- [ ] When testing validation, verified side effects and server-side persistence.
- [ ] When editing responses, never cited proxy-modified content as server changes.
- [ ] When testing CORS/CSRF, accounted for browser policies and login sessions.
- [ ] When testing SSRF, obtained outbound logs or server-side stubs when needed.
- [ ] When traffic was missing from History, checked proxy routing/caches/service workers/HTTP version.
- [ ] When redirects occurred, re-enforced scope at the new target without overstepping authorization.
- [ ] Distinguished confirmed, false positive, needs investigation, and coverage gap.
- [ ] Recorded tool/version, scope config, commit/build, timestamp, and reproduction conditions.
- [ ] Built suitable regression tests for CI/CD independent of manual breakpoints.

## References

- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — overview of ZAP, Desktop, and add-ons.
- [OWASP ZAP Desktop — Features](https://www.zaproxy.org/docs/desktop/start/features/) — Proxy, History, Sites, Breakpoints, Context, Scope, and Modes.
- [OWASP ZAP Desktop — Modes](https://www.zaproxy.org/docs/desktop/start/features/modes/) — Safe, Protected, Standard, ATTACK Mode.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — configuring discovery/scan jobs for CI/CD.
- [OWASP ZAP — Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — explains how containerized baseline scan works.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — web application testing methodology.
- [MDN — HTTP Overview](https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview) — requests, responses, statuses, headers, and the HTTP layer.
- [MDN — HTTP CONNECT Method](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/CONNECT) — tunneling mechanism through HTTP proxies.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — server-side resource authorization checks.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — protecting state-changing requests and cookie/browser limits.
- [OWASP — API Security Top 10](https://owasp.org/API-Security/) — API risks such as BOLA and broken authentication.

**Key takeaway:** an intercepting proxy is a **controlled observation and intervention point for HTTP**, letting testers see exact frontend payloads, test authorization and validation assumptions, and compare against server responses. **Request editing** tests server behavior; **response editing** tests client reactions; **replay** checks repeatability while requiring attention to sessions and side effects. Combine ZAP with Semgrep/CodeQL source traces, isolated staging tests, and side-effect evidence for accurate conclusions, fewer false positives, and maintainable CI/CD regression tests.
