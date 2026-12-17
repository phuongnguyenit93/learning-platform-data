# Application Discovery Through Browsing Traffic and Target Site Map

A DevSecOps team was assigned to review an ordering application running in a staging environment. The tester opened Burp Suite, visited the home page, and saw **Site map** populated with many URL branches. They immediately wrote "discovered the entire application." However, the browsing session was never actually logged in, the order APIs are only invoked after signing into an account, some requests went directly from the browser to another service without passing through the proxy, and the Site map included out-of-scope CDN URLs. The claim "discovered everything" was therefore **unsupported by evidence**.

Attack-surface discovery with Burp Suite is not just opening pages and counting URLs. It is a disciplined workflow of **routing valid traffic through the proxy, inspecting requests and responses in HTTP history, organizing hosts and paths in the Target Site map, constraining scope, and verifying which journeys, roles, and fixtures were genuinely exercised**. The most valuable output is not a pretty URL tree, but a **map with clear provenance and boundaries** that guides the selection of subsequent DAST test cases.

In the **DEVSECOPS_SAST_DAST** module, learners distinguish **SAST** (source-code and dataflow analysis using tools like Semgrep and CodeQL) from **DAST** (observing and testing the behavior of a running application using Burp Suite, OWASP ZAP, and runtime checks). This lesson belongs to the **DAST with Burp Suite** chapter and focuses on **"Application discovery through browsing traffic and target site map."** This skill is foundational for reading and verifying findings, separating false positives from coverage gaps, and designing valid CI/CD checks.

> **Core principle:** a URL appearing in the Site map does not mean it was thoroughly tested; a request in HTTP history does not mean the tester verified the right user or role; and "no alerts" does not mean "no vulnerabilities." Every conclusion must be paired with **target, session, method, response, oracle, and coverage status**.

**Safety boundary:** use only lab/staging environments with explicit testing authorization, test accounts, and synthetic data. Never silently route personal or other users' traffic through the proxy, and never enable automated crawl/audit/scan features against production or out-of-scope hosts. The `example.test` paths and accounts in this lesson are illustrative data. Burp Suite menu names, control placements, and features vary by release and edition; always verify against the UI and license of the environment in use before executing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the path **browser → Burp Proxy → application** and the difference between *passive observation*, *manual browsing discovery*, and *sending active test requests*.
2. Create or launch an appropriate Burp project, inspect the proxy listener, and use **Burp's browser** or configure a dedicated test browser.
3. Read **Proxy → HTTP history**: method, host, path, status, MIME, redirects, request/response, session, and timestamps.
4. Read **Target → Site map**, distinguishing observed URLs, URLs inferred from content, and URLs that have actually been verified.
5. Define and validate **Target scope** and filter in-scope items without turning unauthorized CDN/SSO hosts into scan targets.
6. Build an endpoint inventory by **host, method, normalized path, API version, role/tenant, fixture, response, and evidence ref**.
7. Recognize gaps when the browser only reaches login, cache/service workers serve responses, GraphQL/WebSockets do not appear as REST paths, or application states were never triggered.
8. Recognize the difference between a **true API HTTP 200**, a **200 HTML login page after a redirect**, 401/403 from positive/negative controls, and 404 due to a missing fixture.
9. Protect data inside Burp projects/history, avoiding exposing cookies, tokens, request bodies, or customer data in widely shared reports.
10. Hand off the discovery map into a DAST and CI/CD test plan with explicit coverage criteria, validity status, and boundaries.

## 2. Burp Suite in the SAST/DAST Workflow

### 2.1. What Does Burp See?

Burp Suite includes an intermediary HTTP(S) proxy. A configured browser or HTTP client sends requests through the listener; Burp receives each request, forwards it to the application, and observes the response:

```mermaid
flowchart LR
    C["Test browser / HTTP client"] -->|"HTTP(S) proxy"| B["Burp Proxy listener"]
    B -->|"Forward traffic"| T["Lab/staging application"]
    T -->|"Response"| B
    B -->|"Response"| C
    B -.-> H["Proxy HTTP history"]
    H -.-> M["Target Site map"]
    M -.-> I["Endpoint inventory + coverage"]
```

The flow in the diagram is **observation of traffic passing through the proxy**. Burp does not automatically see all traffic merely by being open alongside a browser. If the browser or client bypasses the proxy, serves from cache, or uses a different network path, History may miss requests.

### 2.2. How Do Burp Proxy, HTTP History, Site Map, and Scope Differ?

| Component | Question Answered | What It Does Not Prove |
|---|---|---|
| **Proxy listener** | Does the client have an intermediary endpoint to send HTTP(S) requests? | That requests actually traversed it and reached the right app |
| **Intercept** | Are requests/responses temporarily held for inspection/editing before forwarding? | That turning Intercept off stops recording history |
| **HTTP history** | Which HTTP messages did Burp observe? | That every role, method, or security hypothesis was tested |
| **Target Site map** | Which hosts/paths and linked content did Burp organize/learn about? | That every node was requested and returned a valid response |
| **Target scope** | Which URLs did the tester mark as belonging to the interest/testing scope? | That legal or operational authorization was granted for every action |
| **Repeater/other testing tools** | Can selected requests be replayed or modified under authorization to test a hypothesis? | That every replay is harmless or permitted |
| **Scanner/crawler** | Can discovery/auditing be expanded according to edition/config? | That automated results cover every business state |

**Edition note:** Burp Suite Community strongly supports manual observation and testing, whereas certain automated crawling, auditing/scanning, centralized management, or pipeline integrations depend on specific editions or products. Do not assume an automated button or API always exists in the version you use, and do not treat having a license as proof that the scanner ran properly.

### 2.3. How SAST and DAST Complement Each Other

| Security Question | SAST (Semgrep/CodeQL) | DAST (Burp/Browser and Test Oracles) |
|---|---|---|
| Does input reach a SQL execution sink? | Traces source → transform → sink paths in code | Checks live endpoint behavior on appropriate build/test data |
| Does the API enforce object/tenant authorization? | Locates relevant code paths/callsites, depending on rules/models | Uses two test users and expected results to prove the invariant |
| Is output potentially vulnerable to XSS? | Locates output/DOM sinks and encoding context | Inspects response/DOM in a test browser and verifies in context |
| Which APIs exist or are invoked? | Source routes may be declared or dynamically registered | HTTP history/Site map reflects observed/discovered traffic |
| Is the tested app the right build? | Analyzes a specific commit/repository | Requires deployment digest/build marker evidence, not just a URL |
| Is a "0 findings" result meaningful? | Only when parsing/extraction/coverage are valid | Only within the traffic, roles, fixtures, and checks actually run |

Never use a single Burp `200` request to dismiss a CodeQL finding on an unvisited route, nor use a SAST warning alone as proof that a runtime behavior is exploitable.

## 3. Environment Preparation and Safety Boundaries

### 3.1. Input Checklist

Before starting, document:

- **Authorized target:** host, scheme, port, API version, paths, and permitted operation types.
- **Deployment:** environment, artifact digest/commit marker, deploy timestamp, health check.
- **Tester:** test identities, access rights, owner contact channel, testing window.
- **Traffic plan:** read-only journeys, positive/negative controls, roles/tenants, test fixtures.
- **Off-limits actions:** real payments, external emails/webhooks, un-rolled-back deletes/role changes, out-of-contract hosts.
- **Recovery capability:** fixture reset, stop criteria on 429/5xx, unhealthy app, or unexpected data mutations.
- **Evidence storage:** project/history in an authorized location, restricted raw data, sanitized summaries, retention period.

**Browsing-based discovery can still mutate state**, such as a "place order" button, a GET logout link, or a GET that mutates state in a poorly designed application. Do not click every button just to fill out the Site map.

### 3.2. Illustrative Lab Topology

| Component | Sample Value | Role |
|---|---|---|
| Lab application | `http://127.0.0.1:3000` | HTTP target |
| Burp proxy listener | `127.0.0.1:8080` | Browser/cURL proxy connection |
| Browser | Burp's browser / dedicated lab profile | Authorized request generator |
| Health API | `GET /health` | Positive control if app exposes the route |
| Data-read API | `GET /api/catalog` | Illustrative read-only endpoint |
| Scope | Lab app loopback host/port only | Ensures external hosts are not scanned |
| Role/test fixtures | Optional in a public demo | Required when testing apps with login |

These addresses apply only if an application is actually listening on 3000 and Burp's listener is on 8080. Burp often defaults to 8080 for its listener, yet you **must read the actual instance configuration** rather than assuming defaults when port conflicts exist. **`127.0.0.1` inside a container refers to that container itself**, not automatically to another host.

### 3.3. Non-Negotiable Scope Rules

1. Permission to **observe a flow** does not automatically authorize **actively scanning** every host appearing in that flow.
2. Third-party IdP/SSO/CDN hosts may appear in History, but require separate scope and permission.
3. An in-scope hostname does not automatically authorize every HTTP method or every business state.
4. Adding a URL to Target scope is a tool configuration, **not a legal authorization contract**.
5. Use a dedicated lab browser; do not configure a system-wide proxy that captures personal traffic.
6. Do not automatically run crawl/audit/Intruder/Repeater with state-changing requests without synthetic data and approval.

### 3.4. Sensitive Data Can Appear Even During Plain Browsing

HTTP history can capture Authorization headers, cookies, reset links, CSRF tokens, request bodies with PII, or responses leaking internal data. Therefore:

- use only test identities and synthetic data;
- never copy raw tokens or cookies into tickets, slides, or broad wikis;
- share summaries with **field/context-aware redaction**, rather than masking just a single header;
- use protected storage with bounded retention;
- stop immediately if the proxy inadvertently captures out-of-scope traffic.

## 4. Initializing Burp and Verifying the Proxy Path

### 4.1. Choosing a Project and Storage Location

Launch the Burp Suite instance authorized by your organization. Depending on edition/version, Burp may offer a **temporary project** or persisted disk projects, alongside project/user configurations. Do not assume every save option exists in every edition.

For short lab sessions, temporary projects minimize data retention needs. For engagements requiring History/Site map review across multiple sessions, the chosen storage location must be **authorized and protected**. A project file can hold raw HTTP requests and test login data; never commit it to a repository or share it via a public link.

### 4.2. Checking the Proxy Listener

In the Burp UI, there is typically a **Proxy → Proxy settings** area (or **Options** in older versions) for listener configuration. Read the actual bind address and port, for example:

```text
Proxy listener: 127.0.0.1:8080
Enabled/Running: yes
Lab target: http://127.0.0.1:3000
HTTP(S) interception: limited to test profile
```

If port 8080 is already used by another app or proxy, choose an approved free port and update the browser/cURL accordingly. Never bind all interfaces or disable firewalls to work around loopback issues.

### 4.3. Using Burp's Browser

A low-friction path is using the built-in **Burp's browser** to route traffic through Burp. It can typically be launched from **Proxy → Intercept** or an equivalent **Open browser** control; placement varies across UI releases.

1. Open the test browser from Burp.
2. Visit an owner-approved read-only lab URL.
3. In Burp, open **Proxy → HTTP history**.
4. Verify the corresponding request method, host, path, status, and response.
5. If History is empty, do not assume the proxy works; verify the exact instance and profile.

Burp's browser simplifies proxy and test-certificate handling compared to manual browser setup. Nonetheless, **you must still verify the request actually landed in HTTP history** and the app returned the right response.

### 4.4. Intercept Off Does Not Mean History Recording Stops

Burp Proxy has an **Intercept on/off** toggle. When enabled, Burp can **hold** requests/responses for inspection or editing before forwarding. That is not required for passive discovery.

For initial browsing journeys, leave **Intercept off** unless editing requests is required; HTTP history will still record HTTP messages passing through the proxy. If the browser spins endlessly, check whether a request is stuck in the intercept queue and forward/drop only as authorized. Do not edit sensitive requests just to explore UI controls.

### 4.5. Manual Browser Configuration When Needed

Inside a dedicated lab browser profile:

```text
HTTP proxy: 127.0.0.1
Port: 8080
HTTPS proxy: matching Burp listener if the browser asks separately
No proxy / bypass: verify the lab host is not bypassed
Browser profile: synthetic test only
```

Some browsers/OSes enforce **localhost/127.0.0.1 bypass rules**; the browser still opens the app, yet Burp sees no traffic. In such environments, use Burp's browser or configure bypass rules solely for the lab profile per policy, rather than casually changing system-wide proxy settings.

### 4.6. HTTPS and the Burp CA

To inspect HTTP content inside HTTPS in a lab, the browser normally must trust the **Burp CA certificate** for that instance. Burp's browser can prepare this automatically; with a manually configured browser, follow Burp's CA export flow (common versions expose `http://burpsuite` when proxied, or a certificate section in Proxy settings) and import it **only into the test profile**.

Do not import an interception CA into the OS-wide trust store unnecessarily, share private keys/CA material externally, or resolve errors by broadly disabling TLS verification. For mTLS, certificate pinning, or mobile apps, not all traffic can be validly intercepted; record a **coverage gap** and use an authorized alternative method.

When a browser proxies HTTPS, the certificate the browser sees is presented by Burp in the lab. **Do not infer from that certificate that the server's direct certificate shares the same properties**; evaluating real TLS configuration requires a separate direct check.

## 5. Verifying the Browser and HTTP Client Actually Route Through Burp

### 5.1. Start with a Read-Only Positive Control

To verify the proxy, pick a read-only endpoint with a known expected output, for example:

```http
GET /health HTTP/1.1
Host: 127.0.0.1:3000
Accept: application/json
```

A health endpoint **is only useful if the lab actually provides one**. Before routing through Burp, check direct access; if the app is down or the route returns 404, do not blame Burp.

Expectation for a lab offering that endpoint:

```text
Client:  Burp's browser, lab profile, or cURL
Target:  http://127.0.0.1:3000/health
Burp:    Proxy → HTTP history shows a fresh GET /health
Status:  200 (if the lab is designed that way)
MIME:    application/json
Body:    expected synthetic health object
```

This is an **illustrative oracle**, not the default response of every application. An HTTP 200 returning login HTML, a fallback HTML shell, or a proxy error page **does not satisfy the JSON oracle**.

### 5.2. Comparing Direct vs. Proxied cURL

If cURL is installed and both processes run on the sample ports, use:

```bash
# Bypass proxy: verify the lab application itself.
curl --noproxy "*" --max-time 10 --include \
  http://127.0.0.1:3000/health

# Through Burp Proxy; --noproxy "" prevents env-based localhost bypass.
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" \
  --max-time 10 \
  --header "X-Lab-Trace: burp-discovery-001" \
  --include \
  http://127.0.0.1:3000/health
```

On Windows PowerShell, invoke `curl.exe` to select the cURL binary rather than the PowerShell alias in some versions:

```powershell
curl.exe --proxy http://127.0.0.1:8080 --noproxy "" --max-time 10 --include http://127.0.0.1:3000/health
```

This command sends a **health-check request**, not an exploit payload. The `X-Lab-Trace` header uses a synthetic marker to correlate History with a specific run. Never put real passwords or tokens on the command line because shell history and process logs may store them.

### 5.3. Four Outcomes to Distinguish

| Direct App | Via Burp | HTTP History | Interpretation |
|---|---|---|---|
| Matches oracle | Matches oracle | Current request present | **Proxy path PASS** for this request |
| Matches oracle | Connection refused | Absent | Listener wrong host/port or not running |
| Matches oracle | Proxy reports upstream failure | Request/error present | Burp→target, DNS/network, or proxy chain error |
| Fails oracle | Fails oracle | Present or absent | Fix/check app before evaluating proxy |
| Matches oracle | Matches oracle | Absent | Wrong Burp instance, bypass, cache, or History filter |

If you only see an old message on the same path, never cite it as evidence of the new run. Match timestamp, request ID, trace marker, and target.

### 5.4. When Should Intercept Be Turned On?

**Intercept off** suits discovery browsing and reading History without interrupting the browser. Enable Intercept only when learning how to inspect/modify an **authorized** request; recognize that requests will pause until forwarded or dropped. In login workflows or state-changing operations, editing HTTP fields without understanding them can break the session or corrupt test data.

### 5.5. Notes on Localhost, Containers, and Service Workers

- Browsers may bypass the proxy when the target is localhost.
- If Burp runs inside a container, Burp's `127.0.0.1` refers to that container. You must identify the network namespace and service address.
- Browser cache or service workers can render pages **without sending a new HTTP request**.
- A backend/CLI script calling APIs directly does not automatically traverse the browser's proxy.
- Burp Proxy does not automatically observe non-HTTP(S) traffic running over other protocols.

When History is empty, fix **the request path** before discussing vulnerability detection.

## 6. Reading Proxy HTTP History Systematically

### 6.1. History Is Evidence of Observed Traffic

Open **Proxy → HTTP history** in Burp. Each entry generally represents an HTTP request/response observed by the proxy; columns, filters, Request/Response tabs, and Inspector vary by release.

Read an entry in sequence:

```text
Request time / run marker
  → Scheme + host + port
  → HTTP method + normalized path + query
  → Request headers/body + content type
  → Response status + headers/body
  → Redirect chain + final resource type
  → Auth identity/role/tenant (if verified)
  → Owner, hypothesis, and evidence reference
```

Having a History entry for a request does not guarantee **the full body was captured**, testing is complete, or the test user held the right role. If a response failed/timed out or TLS interception did not succeed, record the observation status accordingly.

### 6.2. Reading Columns Without Over-Inferring

| Observed Information | Example | Meaning / Limitation |
|---|---|---|
| Host/scheme/port | `http://127.0.0.1:3000` | Destination address called by the client; must compare against scope |
| Method | GET, POST, PUT, DELETE | Determines whether the action can mutate state; matching path alone is insufficient |
| URL/path/query | `/api/orders/ORDER-A?view=summary` | Identifies the specific route/parameters traversed |
| Request Content-Type | `application/json` | Body format; does not prove valid schema |
| Status | 200, 302, 401, 403, 404, 429, 5xx | Must check against expected oracle and redirect chain |
| MIME/response type | JSON, HTML, JS, CSS, image | Useful for filtering noise, does not indicate security coverage |
| Request/response length | Bytes or large payload | Hints at resource type, not full proof |
| Time/duration | Timestamp, latency | Helpful for comparing builds/health; single sample does not prove a bug |
| Notes/comment (if present) | `GET catalog OK` | Tester triage metadata, does not replace raw evidence |

A `404` may be a nonexistent route, wrong fixture, or anti-enumeration hiding behavior. A `403` may be a **passing negative authorization test** or a **failed positive control**. Status code alone is never enough to conclude.

### 6.3. Inspecting Request and Response

To understand an entry, verify:

1. Is the URL an authorized API/route?
2. Do `Accept`, `Content-Type`, and auth context match the flow?
3. Does the body use valid synthetic schema/fixtures?
4. Is the response the expected business data, or login HTML?
5. Is there a redirect to SSO/CDN/another host?
6. Which test user session is the browser currently in?
7. Which fields must be redacted before sharing evidence?

Do not hit replay just to view the Response—History already saved the observed content for many purposes. Replay can trigger side effects; every replay requires scope and a safety plan.

### 6.4. Using Filters to Reduce Noise Without Deleting Data

A home-page journey can emit dozens of requests for CSS, JS, fonts, and images. To focus on APIs, you can typically filter by **scope, MIME, method, status, host, or URL string** depending on the UI. For example:

- show only lab hosts;
- prioritize JSON/XHR/fetch requests;
- temporarily hide images/fonts and static assets;
- locate POST/PUT/PATCH/DELETE calls created during the lab session;
- filter 30x/401/403/429/5xx to check redirects/auth/health.

**Filtering does not mean data was deleted.** When hunting for a missing endpoint, inspect active filters first. Conversely, enabling "show only in-scope items" does not prevent Burp from recording out-of-scope traffic; permissions and data handling must still be enforced.

### 6.5. Tracking Redirect Chains

A protected API might do:

```text
GET /api/orders/ORDER-A
  → 302 Location: /login
GET /login
  → 200 text/html (login page)
```

If you only look at the final HTTP 200, you might wrongly log that the API succeeded. To verify the real API, you need a **positive control** for an authorized user, with matching Content-Type/schema, subject/role/tenant, and fixture.

### 6.6. Grouping Requests Logically, Not by Row Number

A login/catalog/orders journey may contain multiple requests with the same path:

```text
GET  /login                 (anonymous)
POST /login                 (test login; if authorized)
GET  /api/me                (authenticated role A)
GET  /api/catalog           (role A)
GET  /api/orders/ORDER-A    (role A, positive)
GET  /api/orders/ORDER-A    (role B, negative)
```

The last two requests share the same method and path yet **differ in principal/tenant and expected result**. When summarizing, do not collapse them into "tested GET /api/orders/{id} once" and erase the authorization distinction.

### 6.7. History Can Retain Traffic from Earlier Runs

In a saved/reopened project, some requests may come from runs before a new build was deployed. When recording evidence, include **run ID, timestamp, deployment version, and test profile**. Never use an old request from image A to claim the security state of image B.

## 7. Understanding Target Site Map: Discovery Source and Limits

### 7.1. Site Map Differs from HTTP History

In **Target → Site map**, Burp typically organizes hosts and paths as a tree. Depending on tool behavior, nodes can come from **observed HTTP requests**, links/forms/references extracted from responses, or discovery/crawl actions performed. Thus Site map aids **structural orientation**, while History is the primary source for retrieving **specific messages**.

Example target tree:

```text
http://127.0.0.1:3000
├── /
├── /health
├── /catalog
├── /api
│   ├── /catalog
│   ├── /orders
│   │   └── /ORDER-A
│   └── /me
└── /static
    └── /app.js
```

Branch `/api/orders/ORDER-A` might be observed because the browser requested it, whereas another URL might only be referenced inside HTML or JavaScript. Never apply the same **TESTED** label to every node.

### 7.2. Evidence Hierarchy for a URL

| Team-Defined Status | Basis | What Is Still Missing |
|---|---|---|
| **DISCOVERED_REFERENCE** | Link, script, schema, or note suggests the URL | Unconfirmed whether the route exists or was called |
| **OBSERVED_REQUEST** | An HTTP request passed through the proxy | Unknown whether the response matches the oracle |
| **RESPONDED** | A response was recorded | Could be login, 404, error, or wrong build |
| **VALID_POSITIVE_CONTROL** | Right build, role, fixture, schema, and expected response | Security hypotheses not necessarily tested |
| **SECURITY_CHECKED** | A test oracle ran for a specific security invariant | Does not imply other invariants were checked |
| **PARTIAL/NOT_TESTED** | Scope, role, method, or fixture missing/invalid | Needs follow-up or handoff |

This is an **internal classification model**, not a built-in Burp status. Never claim Site map includes a "SECURITY_CHECKED" column in every edition.

### 7.3. Why a URL Tree Cannot Replace a Method Inventory

A REST API may share one path across multiple methods:

```text
GET    /api/orders/{id}   → read order
PATCH  /api/orders/{id}   → update order
DELETE /api/orders/{id}   → delete order
```

Seeing a single `/api/orders/{id}` node does not tell you whether **GET/PATCH/DELETE were tried**, nor for which roles. Site map is a discovery view; an inventory needs **method** as its own dimension.

### 7.4. Priority Evidence When Adding a Site Map Node to a Plan

For each URL/path of interest:

1. Record **discovery source**: History request, link, script, form, schema, tester note.
2. Check whether host/scheme/port belong in scope.
3. Check whether a corresponding request already exists in History.
4. Check whether the response matches the right app build, role, and fixture.
5. Identify HTTP method and parameter/body types.
6. Define the security hypothesis and required test oracle.
7. Assign an owner/evidence ref and log remaining gaps.

Do not send fabricated requests or run an active crawl merely to "fill up" the Site map without authorization and test fixtures.

### 7.5. Site Map Can Contain Out-of-Scope URLs

A real webpage might involve:

```text
app.staging.example.test          ← approved application
identity.example.test             ← test IdP, perhaps for login only
cdn.example.test                  ← JS/image delivery
analytics.third-party.example     ← third party, out of scope
```

This host list is illustrative and confers no authorization. Just because a host appears in Site map or History **does not authorize scanning that host**, especially third parties. Separate **observed traffic**, **in-scope inventory**, and **approved active test targets**.

### 7.6. Choosing Filters to Keep Site Map Useful

Practical options include:

- filtering to in-scope hosts only;
- separating static assets from API/business routes;
- inspecting URLs with notable errors or responses;
- comparing newly appearing paths after each journey;
- logging nodes lacking valid requests/responses.

When filters make the tree look "clean," remember **out-of-scope traffic and missing routes do not disappear from reality**. Document gaps and exceptions in the report.

## 8. Defining Target Scope and Testing It Properly

### 8.1. Scope Reduces Mistakes but Does Not Replace Authorization

Burp includes **Target → Scope** or equivalent scope controls depending on release. You can include/exclude hosts, paths, and URL components using version-specific controls. Never treat scope as an automated legal allowlist; it is **the in-tool representation of an already approved boundary**.

Example lab rule:

```text
Allowed host: 127.0.0.1
Allowed port: 3000
Allowed scheme: http
Allowed actions: manual read-only navigation
Disallowed: external IdP/CDN active testing
Active scan/crawl: not authorized in this exercise
```

In a real staging application, scope must be approved by owners/legal/security governance per organizational policy and backed by suitable network boundaries.

### 8.2. Step-by-Step Scope Setup

1. Obtain the approved list of hosts/paths; do not infer scope from the entire Site map.
2. Under Target, add include rules matching **scheme + host + port + path** per Burp's UI.
3. Add exclusions for impactful URLs or unauthorized hosts/routes.
4. Check hosts/paths with query strings, trailing slashes, mixed case, or alternate ports.
5. Enable "show only in-scope items" during analysis, **without mistaking the filter for a network block**.
6. Test one **included** URL and a few **excluded** URLs by checking scope matching indicators rather than sending unauthorized requests.
7. Record the scope version and reviewer/approver in the session notes.

For example, a URL pattern may match `/api/` while missing `/API/` depending on matching semantics, or accidentally include `/api/admin/delete`. Evaluate paths by privilege and business action, not merely valid regex syntax.

### 8.3. Testing Scope Without Touching Unauthorized Targets

You can use **URL match configuration checks** or inspect in-scope indicators on referenced URLs rather than sending requests to unauthorized hosts. Example check table:

| Illustrative URL | Expected Membership |
|---|---|
| `http://127.0.0.1:3000/health` | IN_SCOPE |
| `http://127.0.0.1:3000/api/catalog` | IN_SCOPE |
| `http://127.0.0.1:3001/health` | OUT_OF_SCOPE if port is not permitted |
| `https://127.0.0.1:3000/health` | OUT_OF_SCOPE if only HTTP is approved |
| `https://idp.example.test/login` | OUT_OF_SCOPE for active testing |

**Observing a login redirect** to an IdP may be needed to understand the flow, yet it does not authorize sending security test payloads to the IdP.

### 8.4. Method, Role, and Business State Still Need Separate Controls

A URL pattern describes only **an address**; it does not ensure:

- the request uses GET rather than POST/DELETE;
- the body contains synthetic data instead of real data;
- which principal holds what permissions;
- whether the action has side effects;
- whether repeated requests are idempotent;
- whether browser auto-followed links or scripts trigger other actions.

Safe scope therefore requires **approved browsing journeys, HTTP method/action allowlists, role/tenant fixtures, throttling, and a stop policy**. In particular, never treat a URL highlighted in Burp as blanket permission for every operation.

### 8.5. Scope When Using SSO and Third-Party Resources

An application may redirect lab users to a test IdP. Categorization:

| Activity | May Be Needed | Condition |
|---|---|---|
| Following redirects to verify login flow | Permitted observation | Protect auth codes/cookies |
| Browsing the app after login | In-scope app | Test identity/role, expected API response |
| Active scanning IdP, CDN, or analytics | Not by default | Separate permission from host owner |
| Saving raw requests/responses from IdP | Minimize strictly | Authorization, redaction, retention per classification |

To avoid capturing unintended traffic, use a **lab browser profile** and run only defined journeys.

## 9. Discovering the Application by Journey and Authentication State

### 9.1. A Route Is More Than a Path

An endpoint can return different results depending on:

- **unauthenticated / authenticated / expired session** state;
- role (customer, support, admin) and tenant;
- API version, `Accept`, and `Content-Type` headers;
- whether fixture data exists;
- whether prior workflow steps completed;
- HTTP method and body;
- the deployed build at the time of access.

Example on the same path `/api/orders/ORDER-A`:

| State | Request | Expected Oracle |
|---|---|---|
| Anonymous | GET synthetic order | 401 or redirect per API contract; no data leak |
| Alice, tenant A, owner | GET Alice's order | 200 JSON containing exact fixture |
| Bob, tenant B | GET Alice's order | Denied and no tenant A data disclosed |
| Alice, session expired | GET order | 401/redirect, **not** counted as a positive test |
| Alice, nonexistent order | GET ID absent from fixture | 404 per contract |

These oracles are illustrative; real applications may return different statuses per policy. Authorization testing must rely on **contracts and data-leakage invariants**, not rigidly assuming one status code.

### 9.2. Designing Reproducible Browsing Journeys

A standard journey for a lab app with login:

```text
Journey J1 — Read owned order
Environment: isolated staging
Build: immutable image digest D_test
Actor: alice-test, tenant A
Fixture: ORDER-A exists, owned by alice-test

1. Open approved login flow (test identity only)
2. Verify GET /api/me → expected subject/role/tenant
3. Navigate to Orders list
4. Open ORDER-A detail
5. Verify GET /api/orders/ORDER-A → expected JSON fixture
6. Record Burp History request IDs, response status, MIME, time
7. Stop; no delete/payment/state-changing actions
```

If the app lacks `/api/me`, use an **equivalent session canary with a clear oracle**. Never mark a route `VALID_POSITIVE_CONTROL` if the request fell back to a login page.

### 9.3. Each Role Needs an Isolated Browser/Session Context

When discovering with Alice and Bob:

- use two test browser profiles or clearly separated session contexts;
- avoid mixing cookies, auth headers, and CSRF tokens;
- label runs/users in **the log** rather than pasting raw tokens;
- verify the canary after every login/logout/role switch;
- verify whether requests in History genuinely came from the recorded principal.

Burp HTTP history records HTTP messages, yet **does not inherently prove which person owns a cookie**. Require evidence from a test identity/canary and fixture rather than trusting profile names.

### 9.4. Positive Control Before Negative Control

Example object-level authorization check:

1. Alice GETs ORDER-A successfully with exact fixture data.
2. Bob GETs ORDER-A and must be denied without returning tenant A data.
3. A GET with an expired token must be distinguished from Bob's test.
4. Record request IDs and expected/actual results for every step.

If step 1 fails because ORDER-A does not exist, there is no basis to claim step 2 tested BOLA/IDOR. If step 2 returns 403 while Bob cannot even log in, the finding may be **AUTH_SETUP_INVALID**, not effective object-level access control.

### 9.5. Manual Browsing by Mission, Not "Click Everything"

One way to plan:

| Journey | Role/Tenant | Action Set | Evidence | Boundary |
|---|---|---|---|---|
| Browse catalog | Guest | GET/read-only | History + valid JSON/HTML | No checkout |
| View own order | Customer A | Test login, GET | Canary + owned fixture | Do not mutate order state |
| View other tenant's order | Customer B | Negative control GET | Denied/no data | Never use real users' IDs |
| View report | Test Support | GET report | Role + data scope | Do not export real data |
| Admin overview | Lab Admin | GET overview | Canary + synthetic fixture | Do not modify permissions |

Each journey yields **a trustworthy group of endpoints**, though it does not mean all security invariants on those endpoints were tested.

### 9.6. When a Session Expires Mid-Journey

If HTTP history shows:

```text
GET /api/me                  → 200 JSON alice-test
GET /api/orders/ORDER-A      → 200 JSON
GET /api/orders/ORDER-B      → 302 /login
GET /login                   → 200 HTML
```

Do not mark ORDER-B as "authenticated endpoint successfully discovered." Mark **PARTIAL_AUTH_COVERAGE**, note when the session expired, fix the refresh/SSO flow, and re-run if authorized.

## 10. Discovering SPAs, APIs, and Indirectly Exposed Surfaces

### 10.1. SPA: The Address Bar URL Is Not the API Request

In a single-page application (SPA), navigating from `/catalog` to `/orders` may only update the browser-side route; data is fetched via `fetch`/XHR to another endpoint. HTTP history may show only:

```text
GET /                        → 200 HTML shell
GET /static/app.js           → 200 JavaScript bundle
GET /api/catalog             → 200 JSON
GET /api/orders?status=open  → 200 JSON
```

Do not list `/orders` in the inventory as an API endpoint just because it appeared in the browser address bar. Conversely, `/api/orders` can be critical even though it never shows up in the address bar.

When browsing an SPA, watch both the **browser Network panel** and **Burp HTTP history** to distinguish client routes, server requests, cached responses, and WebSockets.

### 10.2. JavaScript References Are Leads, Not Traffic

A JS bundle or HTML may contain strings resembling APIs:

```javascript
const API_BASE = "/api";
fetch(API_BASE + "/catalog");
const unusedEndpoint = "/api/admin/legacy-export";
```

A path found in JS might be deprecated, gated behind a feature flag, or require another role/fixture. Classify it as **DISCOVERED_REFERENCE**; do not promote it to **RESPONDED/TESTED**. If verification is needed, place it in an approved backlog with a safe test journey.

### 10.3. OpenAPI/GraphQL Differ from Pure Site Map Paths

OpenAPI can list operations never invoked by the browser; this is a **design/contract catalog**, not DAST output by itself. Compare:

```text
Contract operation:
  GET /api/orders/{orderId}
  POST /api/orders/{orderId}/cancel

Observed in Burp History:
  GET /api/orders/ORDER-A   -> 200 JSON
  POST /api/orders/*/cancel -> NOT_OBSERVED
```

With **GraphQL**, multiple queries and mutations often share a single path such as `POST /graphql`. A single Site map node `/graphql` does not show which operations, arguments, or roles were tested; you must inventory **operationName, operation type, variables, role, and response**.

### 10.4. WebSocket, gRPC, and Async Workers

- **WebSocket:** starts with an HTTP upgrade (`101 Switching Protocols`); subsequent frames are often tracked in a separate view/history rather than standard HTTP rows.
- **Background jobs / webhooks:** `202 Accepted` returns immediately, while real processing runs asynchronously; checking terminal status requires an authorized status check or integration test.
- **Server-to-server / gRPC / queues:** may never pass through a browser HTTP proxy; note these as architectural boundaries and cover them with suitable tests.

### 10.5. Cache, Service Workers, and Hidden Traffic

If the browser Network panel shows a page loaded without a matching entry in Burp HTTP history, possible reasons include:

- browser memory/disk cache (`304 Not Modified` or served from cache);
- service worker serving offline responses;
- proxy bypass for localhost or specific hosts;
- HTTP/3/QUIC or browser behavior differing from proxy expectations;
- History filter hiding the entry.

Do not conclude the route does not exist. Use an **authorized action with an expected network request** to verify, or record **NOT_OBSERVED**. Clear cache/profile data only inside the lab browser, never touching real user data.

### 10.6. API Versions and Reverse Proxies

An application may expose:

```text
GET /api/v1/orders/{id}
GET /api/v2/orders/{id}
GET /internal/orders/{id}
```

These paths may reach different backends/deployments, enforce different auth, or fall under different scopes. The inventory needs **API version and environment**; seeing all three in Site map does not prove all are reachable in the same build or authorized for testing.

## 11. Normalizing an Endpoint Inventory from History and Site Map

### 11.1. Recommended Inventory Unit

A discovery unit can be structured as:

```text
(
  scheme + host + port
  + HTTP method
  + normalized route
  + API version / operation
  + user role + tenant
  + fixture/workflow state
)
```

A **normalized route** groups concrete fixture IDs into a template, e.g., `/api/orders/ORDER-A` → `/api/orders/{id}`. However, retain **specific fixture values and request evidence**, because two objects can differ in ownership and authorization.

### 11.2. Example Endpoint Matrix

| ID | Method & Route | Principal | Observed Result | Coverage Status |
|---|---|---|---|---|
| T-01 | GET `/health` | Guest | 200 JSON expected | VALID_POSITIVE |
| T-02 | GET `/api/catalog` | Guest | 200 JSON expected | VALID_POSITIVE |
| T-03 | GET `/api/orders/{id}` | Alice/A | 200 ORDER-A expected | VALID_POSITIVE |
| T-04 | GET `/api/orders/{id}` | Bob/B | 403/no A data | VALID_NEGATIVE_AUTHZ |
| T-05 | GET `/api/orders/{id}` | Session expired | 302 login | INVALID_FOR_PROTECTED_TEST |
| T-06 | POST `/api/orders/{id}/cancel` | Alice/A | Not sent | NOT_TESTED, state-changing |
| T-07 | GET `/api/admin/overview` | Lab Admin | Missing admin fixture | NOT_TESTED |
| T-08 | POST `/graphql`: GetOrders | Alice/A | Operation unverified | DISCOVERED_REFERENCE |

All entries are illustrative. Status **VALID_POSITIVE** does not automatically mean a security invariant passed; rather, it states the request/business oracle is valid as a baseline for checking. T-04 is a valid negative security test only when paired with positive control T-03 and valid identities/fixtures.

### 11.3. Recommended Metadata Fields per Row

```yaml
# Illustrative internal schema, not a default Burp export.
target_id: "T-03"
environment: "orders-staging-test"
deployed_digest: "<verified-build-reference>"
scheme: "https"
host: "app.staging.example.test"
method: "GET"
normalized_route: "/api/orders/{id}"
api_version: "v1"
role: "customer"
tenant: "tenant-a-test"
fixture_ref: "ORDER-A"
workflow: "view-owned-order"
discovery_source: "BURP_HTTP_HISTORY"
http_request_ref: "<restricted-burp-message-reference>"
response_status: 200
response_type: "application/json"
positive_control: "VALID"
security_test_status: "NOT_YET_TESTED"
reviewer: "<authorized-reviewer>"
```

Values in angle brackets are placeholders. Never record secrets, tokens, raw cookies, or customer data in the inventory. Use an authorized reference to raw evidence alongside a sanitized summary.

### 11.4. One Node Can Have Multiple Discovery Sources

A URL may appear in:

- an HTML link;
- a JavaScript bundle;
- an OpenAPI document;
- Burp HTTP history;
- manual tester notes;
- source route declarations supplied by the SAST team.

Record **all sources** and **the highest level of evidence genuinely reached**; do not infer HTTP testing merely because "multiple sources mention it."

### 11.5. Deduplicating by Root Cause

An API can appear multiple times in History with different query strings:

```text
GET /api/catalog?page=1
GET /api/catalog?page=2
GET /api/catalog?sort=price
```

These can be grouped under normalized route `GET /api/catalog` with a **parameter matrix** (page, sort) and fixtures, without deleting requests needed to distinguish input validation or business logic. Conversely, two requests with the same path under different roles/tenants **are not duplicates for authorization**.

### 11.6. Coverage by Plan, Not by Request Count

If a plan defines 20 target units (method+route+role+fixture) and only 13 pass positive/negative oracles:

```text
Planned targets: 20
Valid tested preconditions: 13
Missing: 7
Observed HTTP messages: 450
Conclusion: 13/20 planned targets had validated preconditions.
Not conclusion: "65% of app is secure".
```

The 450 HTTP messages might be 400 static assets, redirects, or polling calls; they cannot substitute for the 7 missing targets. A critical target like an admin role or password reset carries far higher risk than many public routes.

### 11.7. Categorizing Gaps

| Reason | Suggested Label | Next Step |
|---|---|---|
| URL only referenced in JS/schema | DISCOVERED_NOT_REQUESTED | Design a valid journey |
| Request hit target but returned login | AUTH_COVERAGE_INCOMPLETE | Fix test identity/session |
| Right request but fixture missing | FIXTURE_MISSING | Seed synthetic fixture |
| State-changing method not yet authorized | NOT_AUTHORIZED_FOR_ACTIVE_TEST | Request scope or select alternative test |
| Out-of-scope host | OUT_OF_SCOPE | Do not scan; log observation if permitted |
| Wrong build/deployment | TARGET_BUILD_MISMATCH | Verify artifact then rerun |
| History missing due to bypass/cache | NOT_OBSERVED | Fix proxy path and run positive control |
| Burp scanner absent in edition | TOOL_CAPABILITY_LIMIT | Use manual/tests or appropriate tool |

Labels are **process conventions**, not built-in Burp Suite enums. Assign an owner and due date if a gap affects release criteria.

## 12. From Discovery Map to Security Hypotheses

### 12.1. An Observation Is Not Yet a Vulnerability

Burp History might show:

```http
GET /api/orders/ORDER-A HTTP/1.1
Host: app.staging.example.test
Accept: application/json
```

This is merely a request to an endpoint. To propose a **BOLA/IDOR** hypothesis, you need A/B users, ownership fixtures, and negative test results. To check injection, you need to understand parameters, source/sink paths, and authorized tests. **Merely seeing an ID in a path is insufficient to claim IDOR exists.**

### 12.2. Observation-to-Hypothesis Table

| Burp Observation | Question / Hypothesis | Additional Evidence Needed |
|---|---|---|
| GET object by ID | Object-level authorization or login-only check? | A/B role/tenant fixtures and negative oracle |
| Search parameter | Does input affect queries or HTML output unsafely? | SAST source/sink + safe approved test |
| Login redirects | Are session/cookies protected? | SameSite/Secure/HttpOnly, auth state, browser semantics |
| State-changing POST | Are CSRF, authorization, and business invariants enforced? | Synthetic fixture, authorized token test, postflight |
| API config/CORS | Are allowed origins and credentials accurate? | Origin policy, trusted responses, browser behavior |
| HTML response | Is output encoded for the right context? | Template/DOM source and browser test with oracle |
| Admin path in JS | Does the admin route exist and is it protected? | Scope/role/fixture; request may not have fired yet |

Never send unapproved payloads just because you have a parameter list. Turn an observation into a **test plan** before executing.

### 12.3. False Positives, False Negatives, and Coverage Gaps

- **False positive:** a specific alert disproved by a reviewer because the hypothesis is false in the exact context; requires evidence.
- **False negative:** a confirmed real weakness that a detector was expected to catch within valid scope but missed.
- **Coverage gap:** the scanner or browser never observed the target route, role, or fixture, or never ran the check; one cannot conclude the detector missed a specific finding.

For example, Burp never reaching `/api/admin` because no test account existed is a **coverage gap**, not proof that the admin route is secure or a "false negative" in Burp. Likewise, if a code reviewer finds SQL concatenation while Burp manual traffic only hit login, **never dismiss Semgrep/CodeQL using an empty Burp result**.

### 12.4. Confidence Does Not Equal Severity

A hypothesis may carry **very high impact with weak evidence**, or strong evidence with limited impact. Record severity, confidence, reachability, environment, required privileges, and impacted assets separately.

Site map supports only **surface discovery**. It does not compute vulnerability severity or exploitability, and does not replace code review, contract tests, or security invariants.

### 12.5. Handoff from Burp to SAST and Back

One workflow:

```mermaid
flowchart TD
    A["Burp History + Site map"] --> B["Endpoint inventory / route roles"]
    B --> C["Define security hypothesis + oracle"]
    C --> D["SAST code-flow review (Semgrep / CodeQL)"]
    D --> E["Approved runtime test on verified build"]
    E --> F{"Evidence supports vulnerability?"}
    F -->|"Yes"| G["Finding + remediation + regression"]
    F -->|"No"| H["False positive with proof / not applicable"]
    F -->|"Not enough"| I["NEEDS_REVIEW / COVERAGE_INCOMPLETE"]
```

Both tools are not always needed for every finding, yet combining **source route/taint paths** and **runtime route/role coverage** often fills blind spots on both sides.

## 13. Tools for Investigating an Observed Request

### 13.1. Principle of "Choosing a Trustworthy Request"

Before handing a request to another testing step, pick a message in HTTP history that satisfies:

- right target host and deployed build;
- in-scope method, route, and Content-Type;
- valid response matching the fixture/oracle;
- clear test principal/role when required;
- synthetic data in request/response, with no real secrets;
- origin and timestamp from the current run.

Do not pick a GET merely because it returned 200 if the response was an HTML login page after a redirect.

### 13.2. Repeater for Targeted Verification

Burp typically lets you send a request from HTTP history to **Repeater** to inspect or resend under tester control. A read-only check can be used to:

1. Compare the response when resending the exact lab request.
2. Check an authorized header or content negotiation variant.
3. Verify against the business oracle and deployed build.
4. Keep a reference request/response for review.

**Caution:** resending a request issues **a brand-new HTTP request**, not a replay of viewing History. On POST/PUT/PATCH/DELETE—or even GETs with side effects—replaying can alter state. Never send a request from an old project to production or a live host just because it sits in Repeater.

### 13.3. Distinguishing Inspector from Test Evidence

Inspector panels, request parameter views, or message parsers help inspect structure:

- URL query parameters;
- form/JSON bodies;
- headers/cookies;
- path segments;
- encoded values.

These views aid **reading messages and forming hypotheses**; they do not confirm input validation bypass, missing authorization, or injection flaws. You need test oracles and authorization to move from **observed input** to a **security finding**.

### 13.4. Reusing a Request Does Not Mean Reusing Old Credentials

A request in a Burp project may hold expired cookies/tokens or belong to another test user. For regressions:

- verify user/role/tenant and authorization using an active test identity;
- never reuse someone else's token or stale tokens to bypass auth;
- do not include Authorization headers in broadly shared docs;
- verify positive control results before negative tests;
- document credential/fixture state to avoid false conclusions.

### 13.5. Tiering Methods by Authorization and Edition

A lab app can be explored with a manual browser and Burp Proxy on eligible editions. **Automated crawling/auditing** may exist only in certain editions/products or licensed setups; do not treat them as mandatory steps in this lesson. If a capability is unavailable, record **TOOL_CAPABILITY_LIMIT** rather than fabricating "scan complete."

For broader route discovery, consider API contracts, browser automation tests, code review, and other DAST tools like OWASP ZAP when appropriate and authorized. The goal is **real coverage**, not clicking every button in Burp.

## 14. Manual Discovery vs. Automated Crawling/Auditing

### 14.1. Three Impact Tiers

| Approach | Generates New Requests? | Risks to Control |
|---|---|---|
| **Reading existing HTTP history/Site map** | No, if only viewing captured data | Sensitive data in raw project |
| **Manual browsing by journey** | Yes, sent by browser/client | Navigation, GET side effects, form submissions |
| **Crawler/active audit/replay** | Yes, often high-volume and automated | App load, mutations, auth/session, rate, scope |

Do not call every Burp activity "passive" just because the tester isn't typing attack payloads. **Manual browsing still generates requests** and can cause side effects. Conversely, reading existing responses and classifying routes is not active vulnerability testing.

### 14.2. GO/NO-GO Preconditions Before Automation

A crawl/audit job should only be considered when:

1. **Formal authorization** covers hosts, methods, test types, and window.
2. Target staging matches the right deployment/image digest.
3. App health/readiness baseline passes.
4. Test accounts, roles/tenants, and fixtures are ready.
5. An auth verification canary and positive control exist.
6. URL/method scope and an avoided-actions list are defined.
7. Rate, concurrency, time budget, and an operator on watch are set.
8. A stop policy covers 429, 5xx, queue lag, DB pressure, or side effects.
9. Postflight cleanup/test-data reconciliation exists.
10. Raw traffic/alerts are stored restricted with distinct reporting/status.

If these are unmet, use **bounded manual discovery** and mark unauthorized items `NOT_TESTED`. Never treat missing data as a reason to force risky automation.

### 14.3. Example of a False Sense of Coverage

Burp might display 200 nodes in Site map, yet:

```text
180: static assets or link references
 12: guest pages with HTTP responses
  5: JSON APIs with valid positive oracles
  3: protected routes redirecting to login
```

Never state "tested 200 endpoints." Define **planned targets**, separate static/reference/response/auth validity, and count only units satisfying the test type's criteria.

### 14.4. Repeated Runs Can Pollute Data

If a Burp project is reused long-term or a crawler revisits routes:

- the same path appears multiple times across different builds/sessions;
- fixtures are altered by earlier steps;
- statuses change due to rate limiting;
- auth cookies expire so later hits see only login;
- counts inflate due to polling, tracking assets, or retries.

Attach run metadata and fixture reset procedures per batch. When comparing two runs, do not compare only **total requests or total Site map nodes**.

## 15. Troubleshooting Discovery by Real-World Symptoms

### 15.1. Diagnostic Flow

```mermaid
flowchart TD
    A["Missing route or response"] --> B{"Direct app passes health oracle?"}
    B -->|"No"| C["Fix app/deployment/network"]
    B -->|"Yes"| D{"cURL via Burp listener enters History?"}
    D -->|"No"| E["Proxy port / browser bypass / network namespace"]
    D -->|"Yes"| F{"Browser journey emits expected network request?"}
    F -->|"No"| G["Cache/SPA/client route/profile/filter"]
    F -->|"Yes"| H{"Request matches scope and role/fixture?"}
    H -->|"No"| I["Fix auth/context/scope; mark incomplete"]
    H -->|"Yes"| J["Record valid observation and next test"]
```

Investigate in order—**app → proxy → browser → auth/fixture → security test**—rather than changing multiple variables at once.

### 15.2. Symptom and Action Table

| Symptom | Primary Likelihood | Verification Step |
|---|---|---|
| Browser opens app, Burp HTTP history empty | Loopback bypass or misconfigured proxy | Test proxied cURL, dedicated browser |
| Browser spins, request never finishes | Intercept on is holding requests | Check pending requests / Forward / Drop |
| Browser HTTPS shows certificate warning | Burp CA not trusted in lab profile | Verify instance CA; do not disable TLS verification |
| Burp sees CONNECT without HTTP body | TLS/mTLS/pinning/handshake | Identify layer and coverage limitation |
| Same path appears repeatedly | Polling, redirects, different roles, retries | Group by method+principal+time, do not merge wrongly |
| Home page appears, APIs missing | SPA hasn't fetched yet, cache, missing auth | Walk journey and check browser Network panel |
| Request 302 then 200 HTML | Login redirect followed | Check Location, Content-Type, canary |
| API 401/403 | Wrong auth or working access control | Compare against positive/negative oracles |
| API 404 | Wrong route/API version/fixture or hide-deny policy | Check contract and build |
| Numerous 429/5xx | WAF/rate limit/app degraded | Stop, postflight check, and log incident |
| Strange hosts in Site map | CDN/IdP/external links | Do not active scan; classify out of scope |
| Scope filter makes nodes vanish | Hiding out-of-scope or MIME/status | Check filters before marking NOT_TESTED |
| Static assets dominate view | HTML/JS/images/fonts | Filter for API analysis without deleting evidence |
| Reopened project shows old traffic | Persisted session/project | Separate by run ID/timestamp/build |
| Repeater differs from History | Fresh request; token/fixture/build changed | Check context and logs; do not assume old response still holds |

### 15.3. Errors That Are Not Vulnerabilities

A certificate error from proxy interception, a login redirect when unauthenticated, or a 404 on a missing fixture do not prove a vulnerability. Conversely, an expected 403 on a negative authorization test can be **evidence of a working block**, provided the positive control validated the test setup.

Record **expected vs actual**. Never mechanically score 200 as PASS and every non-200 as FAIL.

### 15.4. When Burp and the Browser Network Panel Disagree

Possibilities:

- service worker caching responses without issuing network requests;
- proxy bypass for a hostname or loopback;
- WebSocket traffic appearing in a separate Burp tab rather than HTTP history depending on version;
- browser extensions generating extra requests;
- HTTP history filters hiding static or out-of-scope items;
- requests blocked by browser CSP/CORS before leaving;
- backend/server-side calls never passing through the browser proxy.

Flag each hypothesis and run a **safe positive control** to verify; never reset all network security settings wholesale.

## 16. Evidence, Data Protection, and Discovery Reporting

### 16.1. Separating Raw History from Sanitized Reports

| Type | Contents | Where Used |
|---|---|---|
| **Burp project / raw messages** | Full requests/responses, cookies, headers, bodies | Restricted evidence store |
| **Endpoint inventory** | Host/method/path/role/fixture/evidence ref/status | DevSecOps, authorized owners |
| **Sanitized summary** | Route groups, findings, gaps, remediation proposals | Access-controlled PR/release dashboard |
| **Decision records** | Reviewer, disposition, confidence, policy gate | Audit/triage workflow |

Never attach an entire Burp project to a ticket or Git repository merely because a reviewer wants proof an API was observed. Provide an **evidence ref** to the original message with proper access control plus a redacted excerpt.

### 16.2. Fields Requiring Protection

- Cookie/Authorization/CSRF tokens;
- OAuth/SSO codes and callback parameters;
- personal data in queries/paths/bodies/responses;
- internal hostnames, feature flags, stack traces, and admin endpoints;
- synthetic IDs that could be mistaken for real user IDs;
- mTLS/client credentials and test user passwords.

Stripping only the Authorization header is insufficient because tokens can live in cookies, queries, JSON bodies, or redirect URLs. **Minimize real data collection upfront** and perform schema/context-aware redaction.

### 16.3. Sanitized Log Sample

```text
Run: BURP-DISCOVERY-001
Method: GET
Route: /api/orders/{id}
Principal: customer-test, tenant-A
Authorization: [REDACTED]
Cookie: [REDACTED]
Response: 200 application/json
Fixture: synthetic ORDER-A
History message ref: restricted://run-001/message-27
Oracle: expected owner=A and required fields present
```

Do not treat the synthetic URI above as a live link; in real environments, references must point to an access-controlled store. Avoid copying live session IDs/states even for internal accounts.

### 16.4. Discovery Run Manifest

```yaml
# Illustrative internal reporting schema, not a default Burp export.
run_id: "BURP-DISCOVERY-001"
tool: "Burp Suite"
edition: "<captured-edition>"
version: "<captured-version>"
source_revision: "<source-commit-if-known>"
deployed_image_digest: "<verified-build>"
environment: "staging-isolated"
scope_ref: "APPROVED-SCOPE-001"
browser_profile: "lab-profile"
proxy_listener: "127.0.0.1:8080"
raw_project_ref: "<restricted-reference-or-NOT_PERSISTED>"
endpoint_inventory_ref: "<approved-inventory>"
roles_tested: ["guest", "customer-test"]
auth_canary: "PASS_OR_NOT_APPLICABLE"
active_scan_executed: false
execution_status: "COMPLETED"
coverage_status: "PARTIAL"
reviewer_ref: "<authorized-reviewer>"
captured_at_utc: "<actual-time>"
```

Record the **actually observed** version and edition rather than guessing from the app name. If a temporary Burp project was not persisted, record `NOT_PERSISTED`; never claim long-term raw project retention exists.

### 16.5. Decision-Maker Summary Block

A discovery report can include:

```text
Scope approved: 1 staging application host, read-only journeys.
Tool: Burp Suite <captured edition/version>.
Positive controls: health PASS, guest catalog PASS.
Protected routes: 3 valid, 2 auth/session incomplete.
Out-of-scope references: identity provider and CDN excluded.
Security testing: discovery/manual observation only.
Vulnerabilities confirmed: not evaluated by this step.
Next: test user/fixture preparation, risk-prioritized security cases.
```

Never write "vulnerabilities=0" when the step only built a Site map without verifying security hypotheses. **Discovery completed within scope** and **security assessment completed** are two distinct states.

### 16.6. Session Wrap-Up and Cleanup Procedure

1. Stop any active/crawl tasks if running and verify they stopped.
2. Reconcile app health and test fixture state.
3. Revoke or expire test sessions/credentials per policy.
4. Store raw project/evidence in a restricted location if permitted.
5. Produce sanitized endpoint inventory and coverage gaps.
6. Close the test browser and restore proxy settings.
7. Remove the interception CA from the test profile if no longer needed.
8. Apply retention/cleanup to caches, copied reports, and backups per policy.

Never assume closing the browser wipes all cookies or artifacts, especially when using a regular browser profile or a persisted project.

## 17. Hands-On Lab: Observing HTTP History and Building a Site Map

### 17.1. Goal and Boundaries

This lab uses a **loopback mock HTTP application**. It has no login, stores no data, and has no payment or deletion features. Goals:

- route browser → Burp proxy listener → HTTP target;
- generate GET requests with different paths and Content-Types;
- observe redirects and JavaScript `fetch` calls;
- inspect requests in Proxy HTTP history and URLs in Target Site map;
- tag URLs as referenced-only, requested, and valid-response;
- configure scope and separate static/HTML/API traffic;
- write a secret-free session record.

**Never run this lab on production**, and do not run Burp Scanner/Intruder/crawler. If you already have an authorized lab with equivalent endpoints, you may skip building the mock.

### 17.2. Building a Read-Only HTTP App with Node.js

On a lab host with Node.js, create `burp-lab.mjs` inside a workspace you own. Sample code:

```javascript
import http from "node:http";

const host = "127.0.0.1";
const port = 3000;

function send(res, status, type, body) {
  res.writeHead(status, {
    "Content-Type": type,
    "Cache-Control": "no-store",
    "X-Lab-Only": "true"
  });
  res.end(body);
}

const server = http.createServer((req, res) => {
  const u = new URL(req.url, "http://" + host + ":" + port);

  // Only GET is supported; no mutation endpoint is provided.
  if (req.method !== "GET") {
    send(res, 405, "application/json", '{"error":"method not allowed"}');
    return;
  }

  if (u.pathname === "/health") {
    send(res, 200, "application/json",
      JSON.stringify({ status: "ok", build: "burp-lab-001" }));
    return;
  }

  if (u.pathname === "/") {
    const html = [
      "<!doctype html><html><head><title>Burp discovery lab</title></head>",
      "<body><h1>Demo catalog</h1>",
      '<a href="/catalog">Catalog</a> | ',
      '<a href="/docs">Documentation</a> | ',
      '<a href="/go">Redirect</a>',
      "</body></html>"
    ].join("");
    send(res, 200, "text/html; charset=utf-8", html);
    return;
  }

  if (u.pathname === "/catalog") {
    const html = [
      "<!doctype html><html><body><h1>Catalog</h1>",
      '<button id="load">Load synthetic catalog</button>',
      '<pre id="result">Not loaded</pre>',
      '<script src="/static/catalog.js"></script>',
      "</body></html>"
    ].join("");
    send(res, 200, "text/html; charset=utf-8", html);
    return;
  }

  if (u.pathname === "/static/catalog.js") {
    const script = [
      'document.getElementById("load").onclick = async () => {',
      '  const r = await fetch("/api/catalog?limit=2");',
      '  document.getElementById("result").textContent = await r.text();',
      '};'
    ].join("\n");
    send(res, 200, "application/javascript; charset=utf-8", script);
    return;
  }

  if (u.pathname === "/api/catalog") {
    const data = {
      items: [
        { id: "ITEM-A", name: "Synthetic notebook" },
        { id: "ITEM-B", name: "Synthetic pen" }
      ],
      limit: u.searchParams.get("limit") || "none"
    };
    send(res, 200, "application/json", JSON.stringify(data));
    return;
  }

  if (u.pathname === "/docs") {
    const html = [
      "<!doctype html><html><body><h1>Lab docs</h1>",
      '<p>This page references but does not request ',
      '<code>/api/unused-example</code>.</p>',
      "</body></html>"
    ].join("");
    send(res, 200, "text/html; charset=utf-8", html);
    return;
  }

  if (u.pathname === "/go") {
    res.writeHead(302, { Location: "/docs", "Cache-Control": "no-store" });
    res.end();
    return;
  }

  send(res, 404, "application/json", '{"error":"not found"}');
});

server.listen(port, host, () => {
  process.stdout.write("Lab listening on http://" + host + ":" + port + "\n");
});
```

This code is solely to **generate read-only traffic**. The `X-Lab-Only` header is an illustrative label, not a security control. The app **has no authentication**, so it cannot be used to draw conclusions about BOLA, session security, or admin privileges. Keep the server on loopback and never expose it to the internet.

### 17.3. Step 1 — Start and Verify Directly

In the lab workspace terminal:

```bash
node burp-lab.mjs
```

In another terminal, test without the proxy:

```bash
curl --noproxy "*" --max-time 10 --include http://127.0.0.1:3000/health
```

If running properly, the response has HTTP 200, JSON Content-Type, and an object like:

```json
{"status":"ok","build":"burp-lab-001"}
```

This is a **target app positive control**, not a Burp test. If the command fails, fix Node or the port first.

### 17.4. Step 2 — Launch Burp and Check the Listener

In Burp Suite:

1. Select a temporary project if persistence is unnecessary.
2. Check the listener address, e.g., `127.0.0.1:8080`.
3. Confirm the listener is active and does not conflict with port 3000.
4. Leave Intercept off while browsing to avoid holding requests unnecessarily.
5. Open Burp's browser or the dedicated test profile.
6. Do not visit out-of-lab hosts in this browser.

Do not turn on crawling or active auditing to speed up this exercise.

### 17.5. Step 3 — Verify cURL Through Burp

```bash
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" \
  --max-time 10 \
  --header "X-Lab-Trace: burp-discovery-lab-001" \
  --include \
  http://127.0.0.1:3000/health
```

In **Proxy → HTTP history**, locate the `GET /health` request with that trace header. Verify:

- method GET, host `127.0.0.1`, port 3000;
- status 200, JSON response, and expected build marker;
- request appeared at the exact current timestamp, not a stale entry;
- if filters hide items, adjust the filter temporarily to verify.

If direct cURL passes while proxied cURL does not appear in History, **the lab is not passed** even if the browser loads the page normally.

### 17.6. Step 4 — Browse the App via Burp's Browser

In the browser launched by Burp:

1. Open `http://127.0.0.1:3000/`.
2. Click **Catalog**, observing GET `/catalog` and `/static/catalog.js`.
3. Click **Load synthetic catalog** to trigger GET `/api/catalog?limit=2`.
4. Open **Documentation** to observe `/docs`.
5. Click **Redirect** to see `/go` return 302 and `/docs` return 200 HTML.
6. Stop; do not send other methods merely to populate the Site map.

Browsers with localhost proxy bypass may omit requests; use Burp's browser or check the test profile's proxy settings. Never use traffic from an unproxied browser as History evidence.

### 17.7. Step 5 — Read HTTP History Message by Message

Expected observation table for the mock:

| Method/Path | Response Type | Purpose |
|---|---|---|
| GET `/health` | 200 JSON | Health positive control |
| GET `/` | 200 HTML | Root navigation |
| GET `/catalog` | 200 HTML | Client page |
| GET `/static/catalog.js` | 200 JavaScript | Script asset |
| GET `/api/catalog?limit=2` | 200 JSON | API triggered by `fetch` |
| GET `/docs` | 200 HTML | Documentation |
| GET `/go` | 302 Location: /docs | Redirect chain |

Request order and frequency may vary due to browser cache and actual navigation. Never fabricate results if a request never appeared.

### 17.8. Step 6 — Compare Site Map Against HTTP History

In **Target → Site map**, identify the host/path tree. Then classify:

```text
GET /health:
  history observed + 200 expected JSON → VALID_POSITIVE

GET /catalog:
  history observed + 200 HTML → OBSERVED_RESPONSE

GET /api/catalog:
  history observed after clicking Load → OBSERVED_API

/api/unused-example:
  text reference in /docs only → DISCOVERED_REFERENCE
  not necessarily a Site map node
  not requested and not tested
```

Key point: a URL **mentioned in a docs page** does not guarantee Burp creates a node for it; link/URL extraction depends on how content is parsed. If `/api/unused-example` is absent from Site map, you can still add it to the **manual reference inventory**, clearly flagged as having no HTTP request. Do not attempt to request that path unnecessarily.

### 17.9. Step 7 — Set Lab Scope

In Target scope, include strictly **HTTP host 127.0.0.1, port 3000**. Verify:

```text
http://127.0.0.1:3000/health     → IN_SCOPE
http://127.0.0.1:3000/catalog    → IN_SCOPE
http://127.0.0.1:3001/health     → OUT_OF_SCOPE
https://idp.example.test/login   → OUT_OF_SCOPE for active testing
```

Out-of-scope URLs are used solely to **test matching/configuration**, never to send requests to unauthorized systems. Scope filters are display/classification controls, insufficient to replace network or action restrictions.

### 17.10. Step 8 — Record the Log and Clean Up

```markdown
# Burp manual discovery — synthetic lab

Run ID: BURP-LAB-001
Operator: <authorized-person>
Tool version/edition: <actual-captured>
Target app: http://127.0.0.1:3000
Proxy listener: 127.0.0.1:8080
Browser: Burp's browser / isolated test profile
Allowed operations: GET navigation only
Scope: lab host/port

Direct app health: PASS / FAIL
Proxied health in Burp HTTP history: PASS / FAIL
JS fetch API observed: YES / NO
Redirect chain observed: YES / NO
Site map matches observed host/path: YES / PARTIAL
Reference-only routes identified: <list>
Raw project retention: TEMPORARY / RESTRICTED
Active scan/crawl: NOT_PERFORMED
Authentication tests: NOT_APPLICABLE (mock is public)
Confirmed vulnerabilities: NOT_ASSESSED
Coverage gaps: <items>
Cleanup: browser closed, proxy restored, app stopped
Final discovery status: COMPLETE_IN_LAB_SCOPE / INCOMPLETE
```

Record **real** values from History; the template alone does not prove the lab ran. Afterward, stop the Node server, close the test browser, and restore proxy settings. If persisting a project, store it only in an authorized location.

### 17.11. Controlled Extension to Staging with Login

Once the public lab passes, an advanced exercise can use an authorized staging environment featuring:

- test users A and B on synthetic tenants;
- health and auth canaries on the right build;
- positive owned resource and negative authorization controls;
- read-only journeys before considering state-changing actions;
- Context/scope/allowlist and fixture cleanup;
- endpoint inventory by method+route+role+tenant;
- restricted raw evidence and sanitized summaries.

**Never carry conclusions from an unauthenticated HTTP mock onto a protected app**, and never use real user cookies to expand coverage.

## 18. Handing Off Burp Discovery into CI/CD and Reproducible Testing

### 18.1. Burp Desktop Discovery Differs from an Automated Pipeline

Manual discovery produces:

- a list of URLs/operations and business journeys;
- sample requests/responses with oracles;
- role/tenant/fixture maps;
- gaps caused by login/permissions/caching/SPAs;
- hypotheses needing SAST/DAST verification.

It does not automatically create a **trustworthy CI gate**. To automate, you must decide **which tool/lane** executes checks, whether your Burp edition/product supports that capability, and how to validate run validity.

Example architecture:

```mermaid
flowchart TD
    A["Burp manual discovery: History/Site map"] --> B["Reviewed route/method/role inventory"]
    B --> C["Security regression specs + test identities/fixtures"]
    C --> D["CI build source commit + immutable artifact"]
    D --> E["Deploy isolated staging"]
    E --> F["Health + auth/fixture/target preflight"]
    F --> G{"Preflight valid?"}
    G -->|"No"| H["INCOMPLETE / diagnostics"]
    G -->|"Yes"| I["Approved test client / DAST checks"]
    I --> J["Raw evidence + status + coverage"]
    J --> K["Trusted security policy evaluation"]
    K --> L["PASS / WARN / BLOCK / INCOMPLETE"]
```

Runtime steps may use **Burp DAST/enterprise integration if the organization holds a license and compatible version**, ZAP Automation Framework, browser/API regression tests, or other tools. Never assume **Burp Suite Community Desktop** provides an automated CLI scanner equivalent to a dedicated DAST engine.

### 18.2. Which Tool Owns Which Layer?

| Layer | Example Tools | Required Evidence |
|---|---|---|
| Source analysis | Semgrep, CodeQL | Commit, rules/query packs, parse/extraction, findings |
| Manual discovery | Burp Proxy/History/Site map | Host, role, method/route, response, and reviewer |
| API/browser contracts | Unit/integration/E2E tests | Fixtures, positive/negative assertions |
| Runtime DAST | ZAP or licensed Burp DAST edition | Right build/auth/route/scan plan, raw report |
| Policy/quality gate | Trusted CI evaluator | Validity, coverage, reason codes, approval |

A CodeQL finding can suggest an endpoint to add to the test plan; conversely, Burp can show a route active in staging that lacks a route model in SAST. The two sources help **uncover blind spots** rather than replacing each other.

### 18.3. Sample Test Plan Derived from Discovery

```yaml
# Internal test-plan data, NOT Burp-native automation YAML.
plan_id: "orders-security-regression-v1"
discovered_via: "BURP-LAB-DISCOVERY-REVIEW"
scope:
  environment: "staging-isolated"
  approved_hosts: ["app.staging.example.test"]
preflight:
  require_deployed_digest: true
  health_canary: "/health"
  auth_canary: "/api/me"
targets:
  - id: "owned-order-positive"
    method: "GET"
    route: "/api/orders/{id}"
    role: "customer-a"
    fixture: "ORDER-A"
    expected_oracle: "200 JSON with owner=A"
  - id: "other-tenant-negative"
    method: "GET"
    route: "/api/orders/{id}"
    role: "customer-b"
    fixture: "ORDER-A"
    expected_oracle: "no tenant-A data"
execution:
  active_attack_scan_enabled: false
  approved_methods: ["GET"]
  stop_on_health_degradation: true
  evidence_classification: "restricted"
```

This is an **internal data model**. It cannot execute merely by dropping it into Burp or ZAP; a test harness/runner must send requests, evaluate assertions, and manage status, cleanup, and permissions. Never use pseudocode configs as proof tests were executed.

### 18.4. Distinguishing Four Pipeline States

```text
Execution:
  DID_RUN / FAILED / TIMEOUT / CANCELLED

Validity:
  VALID / PARTIAL / INVALID_TARGET / AUTH_FAILURE / MISSING_EVIDENCE

Findings:
  alerts + triage classification + confidence

Gate:
  PASS / WARN / BLOCK / INCOMPLETE / APPROVED_EXCEPTION
```

For example, a job may complete and emit zero alerts while the auth canary received login HTML. **Execution=COMPLETED** does not imply **Validity=VALID**; the final gate must report **INCOMPLETE** for protected routes. Never fabricate a report with an empty findings array when the tool failed.

### 18.5. Using the Endpoint Inventory to Track Regressions

Suppose a PR modifies the auth filter on `GET /api/orders/{id}`. A regression plan can include:

1. Semgrep/CodeQL checking the relevant code path (where rules/queries apply).
2. Deploying the exact image from the commit under verification.
3. Testing Alice owning ORDER-A and receiving valid JSON.
4. Testing Bob not owning ORDER-A and seeing no leaked data.
5. Collecting evidence/status/response schema without storing raw tokens publicly.
6. Evaluating policy over **test results and run validity**, not merely alert counts.

If test 3 fails because the fixture is missing, test 4 is insufficient to assert authorization works. The key takeaway from Burp manual discovery is that **you already know which preconditions must be verified**.

### 18.6. Criteria for Importing Burp Results into a Dashboard

- Includes **run ID, target build, scope version, and tool/edition**.
- Explicitly labels manual discovery/HTTP observation—never "vulnerability scan complete" unless an audit ran.
- Provides a normalized inventory with restricted evidence refs.
- Includes statuses **OBSERVED, VALID, NOT_TESTED, OUT_OF_SCOPE, INCOMPLETE**.
- Findings include reviewer/triage and do not infer severity purely from path appearance.
- Does not upload Burp projects/cookies/tokens to broadly readable PR artifacts.
- To verify a fix, re-runs on the **exact fixed build** with the test oracle.

### 18.7. Map Refresh Schedule

Inventories go stale when apps add routes, API versions, roles, tenants, gateway mappings, or SPA feature flags. Review the map whenever:

- OpenAPI/schema/route registrations change;
- a new role, admin journey, or tenant is added;
- login/SSO mechanisms change;
- reverse proxy or service mesh configs change;
- deployments split across multiple backends/builds;
- Burp/browser/automation versions change in ways affecting traffic capture;
- a new finding requires verifying a route.

Never assume a Site map saved last month reflects today's environment. Always cite **source revision/deployment identity and discovery date**.

## 19. Scenario Exercises with Answers

All scenarios below concern only **authorized lab/staging applications**. For each case, identify (a) what was observed, (b) what cannot yet be concluded, (c) the **safe** next verification step, and (d) the proper coverage status.

### Case 1 — Home Page Renders, HTTP History Is Empty

You launch Burp and your regular browser, visit the lab home page, and see HTML, yet Proxy → HTTP history shows no requests.

**Answer:** there is no evidence the browser routed through Burp. Check the listener, browser proxy profile, localhost bypass, cache, and filters; test with `curl --proxy` and a trace marker. Record **NOT_OBSERVED/SETUP_INCOMPLETE** until a fresh History entry appears.

### Case 2 — Intercept Causes the Browser to Hang

Direct cURL to the app succeeds, while the browser through Burp hangs. The Intercept tab is holding a GET request.

**Answer:** check **Intercept on/off**; for observation-only discovery, turn Intercept off or forward authorized requests. History still records traffic when Intercept is off. Do not restart the app or change proxy ports when the cause is a held request.

### Case 3 — Site Map Has Many Nodes Though Browser Only Visited Home

Site map displays 140 nodes, mostly CSS/JS and referenced URLs. The tester reports "tested 140 endpoints."

**Answer:** unsubstantiated. Separate static assets, references, observed HTTP requests, valid positive controls, and security-checked targets; use a method+route+role+fixture matrix. Node count is not a security coverage denominator.

### Case 4 — Same Path, Two HTTP Methods

You see `GET /api/orders/ORDER-A` in History. OpenAPI also lists `DELETE /api/orders/{id}`, though DELETE is not yet approved.

**Answer:** GET may be recorded as OBSERVED/VALID if the oracle passed; DELETE is **DISCOVERED_REFERENCE/NOT_TESTED**—do not send DELETE just to fill out Site map. HTTP method is its own inventory dimension; request authorization and sandbox fixtures if future testing is needed.

### Case 5 — API Returns 200 but Actually Serves Login

Burp records the end of a redirect chain as 200 HTML for the login page; the intended target was Alice's JSON `GET /api/me`.

**Answer:** **AUTH_COVERAGE_INCOMPLETE**, not a positive control PASS. Inspect 302/Location and Content-Type/body, fix the test session/SSO, verify subject/role/tenant, and only then evaluate the route.

### Case 6 — Bob Receives 403 When GETting Alice's Order

Alice successfully GETs ORDER-A. Bob has a valid auth canary for tenant B and GETs the same ID, receiving 403 with no tenant A data.

**Answer:** this is **one evidenced negative authorization control**, provided fixtures and roles are verified. Record request IDs, oracle, build, and testcase; do not extrapolate from one ID that the entire application is BOLA-free.

### Case 7 — Bob Receives 403 but Cannot Log In

Alice GETs ORDER-A successfully. Bob tries GETting the same ID and gets 403, yet Bob's `GET /api/me` also returns 401 due to a bad cookie.

**Answer:** **AUTH_SETUP_INVALID** for Bob. The 403 does not test object-level authorization. Fix Bob's session, verify the canary, and re-run the negative control within scope.

### Case 8 — A Route Appears Only in JavaScript

A JS bundle contains `/api/admin/legacy-export`, yet HTTP history never saw a request to it; the app uses feature flags.

**Answer:** mark **DISCOVERED_REFERENCE**, not OBSERVED/TESTED. Confirm owner/scope, feature flag, and role/test fixture before deciding whether to test. Do not auto-scan the admin endpoint.

### Case 9 — GraphQL Has Only One Path

Burp Site map contains `POST /graphql`. The team claims full GraphQL API discovery because there is only one URL.

**Answer:** incorrect. Inventory **operation name/type, fields/resolvers, roles, variables, fixtures, and response oracles** where authorized; a single path does not represent the attack surface. Mark uninvoked operations `NOT_TESTED`.

### Case 10 — SPA Changes Pages with No New Requests

You navigate inside an SPA from Catalog to Orders. The browser URL changes, yet Burp HTTP history shows no new GET/POST requests.

**Answer:** could be client-side routing, cache/service worker, or no network fetch fired. Inspect browser Network and code/contract, check Burp filters; do not assume the Orders endpoint does not exist or has already been tested.

### Case 11 — Burp Sees Third-Party IdP and CDN

During a login journey, the Sites tree adds an identity provider and a CDN. You consider selecting both as targets for an automated crawler.

**Answer:** never infer permission from History/Site map. Separate **observed traffic** from **approved active target scope**; perform only permitted SSO steps and never crawl or audit unauthorized hosts. Protect auth tokens in History.

### Case 12 — Scope Filter Empties the Site Map

You enable "show only in scope" and Site map goes blank; disabling the filter reveals valid URLs.

**Answer:** check **Target scope rules**, host/scheme/port/path, and filters. Never report "app has no endpoints" based on a misfiltered UI. Also note that filtering is display/classification only—it does not guarantee out-of-scope traffic wasn't captured.

### Case 13 — Last Week's Burp Project Is Reopened

HTTP history holds 200 responses from build A. Today build B was deployed, and you want to reuse those old results to prove build B's fix.

**Answer:** lacks **target build agreement**. Tag the new run with a fresh run ID/timestamp, verify image digest/build marker B, and repeat required positive and security tests. Build A's history is historical evidence only.

### Case 14 — One Host, Two Ports

Scope allows `http://127.0.0.1:3000`, yet Site map also shows `http://127.0.0.1:3001` because the browser loaded another service.

**Answer:** port is part of the target. Only port 3000 is in scope unless the owner explicitly approves 3001. Do not send requests or audit 3001 simply because it shares loopback; verify scope matching rules and handle out-of-scope captured traffic per policy.

### Case 15 — HTTPS Reports Untrusted Certificate

Burp Proxy sees the browser CONNECT to HTTPS lab, yet the browser throws a certificate error. The learner considers disabling OS-wide TLS verification.

**Answer:** configure the **Burp CA solely inside the test browser profile** or use Burp's browser if supported; verify the exact instance. Never disable TLS verification system-wide, and never file a server vulnerability merely because interception trust setup failed.

### Case 16 — Sending a Request to Repeater Mutates State

A POST request creating a synthetic order in History is replayed repeatedly via Repeater even though the original goal was only reading URLs.

**Answer:** this is **active/state-changing replay**, not passive viewing. Stop, check test data/cleanup and scope; replay only with fixtures, owner approval, and clear oracles. Never resend a POST merely to read a Response already saved in History.

### Case 17 — 500 HTTP Requests, Yet Only 4/10 Valid Targets

History holds 500 entries. Out of ten planned API/role targets, only four have valid positive/negative controls; the other six hit login redirects or lack fixtures.

**Answer:** coverage is **4/10 planned target preconditions valid**, not 500 requests or "40% secure." Document the six gaps, owners, and verification plan; do not declare the security scan complete.

### Case 18 — Burp Edition Lacks Automated Scanning

A team uses a Burp edition focused on manual tools yet reports in CI "Burp automated DAST passed" because the project has a Site map.

**Answer:** **TOOL_CAPABILITY/REPORTING_MISMATCH**. A manual Site map is not an automated audit job. Report manual discovery accurately, use an automation-capable edition/product if licensed or build appropriate security regression tests/ZAP plans; never fabricate scanner output.

### Case 19 — SAST Finding Absent in Burp

CodeQL flags a source→SQL sink on an admin route. Burp only browsed the guest catalog, so no request hit the admin route. A developer asks to close the CodeQL finding as a false positive.

**Answer:** Burp has a **coverage gap** on the admin route; that does not refute SAST dataflow. The reviewer must inspect the code/hypothesis and use an authorized role/fixture to build a runtime control if appropriate. Distinguish severity, confidence, and reachability; never treat "not seen in History" as proof of safety.

### Case 20 — Designing an Auditable Discovery Plan

For a lab or staging app you own, complete:

```text
Service/owner, permissions and approved environment:
Tool edition/version, project type and data classification:
Proxy listener host/port, browser profile and CA trust:
Target URL and deployed source/image identity:
Scope include/exclude + method/action restrictions:
Health/direct/proxied positive controls:
Journeys by guest/user/admin role and tenant:
Fixture list, auth canary, positive/negative oracles:
HTTP history evidence refs and status/schema:
Site map nodes: observed vs reference-only:
Endpoint inventory: method/path/version/role/fixture:
Coverage: planned, valid, partial, not tested, out-of-scope:
Static/SPA/GraphQL/WebSocket limitations:
Raw restricted evidence, redaction and retention:
Active scan/crawl approval (or NOT_PERFORMED):
Postflight/cleanup and known risks:
SAST/DAST test handoff, owner and next review:
```

**Passing criterion:** a reviewer can examine the dossier and clearly separate **a suggested URL, a Burp-observed request, a valid business response, and a verified security hypothesis**. No real credentials are exposed and no unauthorized active scans are run.

## 20. Burp Suite Application Discovery Checklist

### Authorization and Target Setup

- [ ] Are target host/scheme/port and operation types approved by the owner?
- [ ] Is work confined to isolated lab/staging rather than unauthorized production?
- [ ] Are the target source/build/deployment digest or build markers known?
- [ ] Are synthetic data and dedicated test accounts used, with no real user cookies?
- [ ] Are health checks, test fixtures, and stop conditions defined if the app degrades?
- [ ] Are payment, email, webhook, delete, or role-change endpoints identified as off-limits?
- [ ] Are IdP/CDN/third-party hosts classified separately?

### Burp Project, Listener, and Browser

- [ ] Are the actual Burp edition/version and usable features confirmed?
- [ ] Was an appropriate project/temporary session created matching retention policy?
- [ ] If persisted, are the project/raw HTTP history stored in an access-controlled location?
- [ ] Is the listener running on the right host/port without colliding with the app port?
- [ ] Are proxy listeners/control APIs protected from unauthorized network exposure?
- [ ] Is Burp's browser or the lab profile configured to route through the Proxy?
- [ ] Are localhost/proxy bypasses or filters verified not to hide History items?
- [ ] Is Intercept not inadvertently holding requests and stalling the browser?
- [ ] For HTTPS, is Burp's CA trusted only in the authorized test profile?
- [ ] Was global TLS verification left enabled rather than disabled to hide warnings?
- [ ] Are loopback host/container/remote network namespaces distinguished?

### Verifying Requests in HTTP History

- [ ] Did the direct app health positive control pass?
- [ ] Did cURL through Burp proxy create a fresh trace marker/History entry?
- [ ] Do captured requests have the right scheme, host, port, method, path, and timestamp?
- [ ] Do responses match expected status, Content-Type, schema, and fixture?
- [ ] Were full redirect chains inspected rather than just the final status?
- [ ] Are login HTML/401/403/404 responses interpreted via positive or negative oracles?
- [ ] Are requests separated across distinct users, roles, and tenants?
- [ ] Are History filters verified not to hide APIs or out-of-scope hosts?
- [ ] Are static assets, client routes, and API requests kept distinct?
- [ ] Were state-changing requests not replayed merely to read data already in History?

### Site Map and Target Scope

- [ ] Was Site map cross-checked against HTTP history rather than merely counting nodes?
- [ ] Are URLs suggested by links/JS/OpenAPI labeled `DISCOVERED_REFERENCE`?
- [ ] Are uninvoked URLs prevented from being labeled `OBSERVED`/`TESTED`?
- [ ] Does each target include method+normalized path+version+role+fixture as appropriate?
- [ ] Were scope include/exclude rules tested with positive and negative URLs?
- [ ] Does scope avoid sweeping in every third-party host observed in browser History?
- [ ] Are alternate ports/protocols and IdP/CDN denied automatic active testing permission?
- [ ] Are action/method restrictions enforced beyond URL scope matching?
- [ ] Are unauthorized state-changing methods marked `NOT_TESTED`?
- [ ] Is Site map tracked per exact project/run and build?

### Authentication, APIs, and Specific Technologies

- [ ] If the app uses auth, does a canary verify subject/role/tenant and JSON?
- [ ] Do positive resource fixtures exist and belong to the right test owner?
- [ ] Do negative authorization requests use another valid principal?
- [ ] Are expired sessions classified properly rather than faking 200 successes?
- [ ] Are SPA client routes distinguished from HTTP API calls?
- [ ] Are uninvoked JavaScript references excluded from runtime coverage counts?
- [ ] Are GraphQL operations/resolvers inventoried beyond just the `/graphql` path?
- [ ] Are untested WebSocket handshakes and messages documented as limitations?
- [ ] Are distinct API versions and gateways/backends kept separate?
- [ ] Do workers/gRPC/queues unsuitable for HTTP proxying have alternative checks?

### Conclusion Integrity

- [ ] Does every endpoint list its discovery source and evidence reference?
- [ ] Are `OBSERVED`, `RESPONDED`, `VALID_POSITIVE`, and `SECURITY_CHECKED` kept distinct?
- [ ] Does coverage use planned targets as denominator rather than request/URL counts?
- [ ] Are routes/methods/roles lacking fixtures or permissions recorded?
- [ ] Do false positives include evidence refuting the hypothesis?
- [ ] Are coverage gaps never mislabeled false negatives or "no vulnerabilities"?
- [ ] Is HTTP 200 login HTML never treated as an API success?
- [ ] Do findings separate severity, confidence, and impact?
- [ ] Is Burp Scanner/auditing never claimed if only manual browsing occurred?
- [ ] Is Site map never cited as proof the entire system was tested?

### Evidence, Safety, and Handoff

- [ ] Are raw Burp projects/messages kept restricted when retained?
- [ ] Do summaries redact cookies, tokens, auth codes, PII, and sensitive URLs?
- [ ] Are run ID, tool edition/version, target build, timestamps, and scope version recorded?
- [ ] Are raw projects kept out of public repos or broadly accessible PR artifacts?
- [ ] Are retention, cleanup, and test-browser proxy/CA restoration completed?
- [ ] Were app health and data fixtures reconciled if actions occurred?
- [ ] Is Burp manual discovery reported accurately without fabricating automated scans?
- [ ] Does the CI/CD test plan define owners, fixtures, oracles, and stop criteria?
- [ ] Are scanner/test failures prevented from turning into `PASS` or "0 findings"?
- [ ] Do remaining gaps/risks have owners and next verification steps?

## 21. Conclusion

**Application discovery through browsing traffic and the target site map** connects understanding business functionality with live HTTP evidence from a running application. With Burp Suite, learners establish a **browser/client → Proxy → right target** path, inspect requests/responses in **Proxy HTTP history**, organize paths in **Target Site map**, and constrain authorized boundaries via **Target scope**. Discovery data is valuable only when tied to a specific session, build, role, fixture, and response oracle.

Distinguish **a suggested URL, an observed request, a valid response, verified test preconditions, and a tested security invariant**. A large Site map, high request volume, or HTTP 200 responses do not demonstrate strong coverage if most traffic consists of static assets, login redirects, or stale builds. In particular, post-login endpoints require **auth canaries and positive/negative controls**; SPAs, GraphQL, and WebSockets require inventory units reflecting actual behavior.

Manual discovery is not active vulnerability scanning. Every form of replay, crawling, or auditing capable of issuing additional requests requires **explicit scope, authorization, synthetic data, impact limits, and stop/cleanup procedures**. Burp projects/history can store credentials and sensitive data; protect raw evidence and share only sanitized summaries.

Finally, a strong discovery map must evolve into a **reproducible endpoint inventory and test plan**: which routes were observed, which roles/fixtures have valid oracles, which hypotheses await verification, and what gaps remain. By pairing that map with **Semgrep/CodeQL** at the source layer and **scoped DAST checks** at runtime, DevSecOps teams select the right test cases and report honest confidence instead of equating "Burp saw a URL" with "the application is secure."
