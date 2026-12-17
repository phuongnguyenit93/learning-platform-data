# Identifying Endpoints Not Visible in Normal Navigation

## Learning Objectives

After this lesson, you will be able to:

- Explain why an HTTP/API endpoint can exist and function even without links to it in menus, HTML anchors, or screens users normally visit.
- Combine multiple evidence sources to build an endpoint inventory: **routes in source code**, **OpenAPI** specs, gateway configs, observed traffic, and DAST discovery results.
- Distinguish an **undiscovered endpoint**, **confirmed existing endpoint**, **authorized-access endpoint**, and **security-risk endpoint**.
- Organize discovery by **host, path, method, environment, role, and version**, maintaining authorized boundaries and avoiding data-modifying actions.
- Cross-check Semgrep/CodeQL with OWASP ZAP, verify responses, and report coverage gaps in CI/CD.

## 1. What Are Endpoints Not Visible in Normal Navigation?

In the **Attack Surface Discovery** chapter of the **DEVSECOPS_SAST_DAST** module, the goal is to identify application interfaces that accept inputs or return data so you can decide how to test them with **SAST** and **DAST**. "Not visible in normal navigation" means the endpoint is not exposed through the links or interactions a tester or bot happened to traverse—it **does not mean the endpoint is secret, unauthorized, or vulnerable**.

For example, an order management site might only display links to:

~~~text
/
├── /products
├── /cart
└── /orders
~~~

Yet the application also has APIs and processing paths:

~~~text
GET    /api/products
GET    /api/orders/{orderId}
POST   /api/orders
GET    /api/reports/export
POST   /api/integrations/callback
GET    /actuator/health
~~~

Not every endpoint has an HTML link tag. Some are called by JavaScript when a user clicks a button, some are reserved for admins, and some run via webhooks, background schedules, or integrated systems. A crawler following links only from the home page can miss all of them.

**Core point:** "not visible in the menu" is an observation about **discoverability**. To assess security, you must further verify whether the endpoint is deployed, who is authorized to call it, what it returns for each role, and whether it lies within the approved testing scope.

### 1.1. Identifying Endpoints Properly

A single URL string should not be treated as a complete inventory entry. For web/APIs, a useful test target typically includes:

| Attribute | Example | Why Is It Important? |
|---|---|---|
| Scheme, host, port | https://app-staging.example.test:443 | Distinguishes environments, virtual hosts, and authorized boundaries |
| Base path + route | /api/orders/{orderId} | Groups dynamic resources under one route |
| HTTP method | GET, POST, PATCH | Same path can carry different permissions and impacts |
| Role or identity | ANON, MEMBER, ADMIN | Endpoints may appear depending on login session |
| Deployment version | image digest, commit SHA | A route may exist in main branch code without being on staging yet |
| Evidence source | Controller, OpenAPI, request logs, ZAP | Avoids inferring "real" from a single source |
| Action permission | Observe only, safe GET, POST test with synthetic data | Prevents turning discovery into unplanned mutations |

For example, GET /api/orders/{id} as MEMBER and the same route as ANON are **two different permission cases**; POST /api/orders creates data and must not be sent automatically just because GET /api/orders is allowed.

## 2. Common Reasons Endpoints Do Not Appear in the UI

| Case | Example | Reliable Way to Identify |
|---|---|---|
| API called invisibly by JavaScript | GET /api/profile when profile screen loads | Observe browser Network tab or ZAP traffic |
| Route only active after login | /api/orders, /api/me | Use test account with right role; check session validity |
| Role-gated features | /api/admin/reports | Cross-check routes, security policy, and role matrix |
| Webhooks / callbacks | POST /api/integrations/callback | From integration contracts, controllers, or API gateway |
| Endpoints used only by mobile clients | /api/mobile/sync | Inspect client code/API contracts authorized for testing |
| APIs without HTML links | /api/v2/export | Read specs or route configs instead of relying on HTML crawlers |
| Legacy routes still deployed | /api/v1/orders | Compare running version with gateway config and release history |
| Error/health/metrics endpoints | /health, /actuator/health | Check exposure and access controls; never assume all ops endpoints are public |
| Configured or dynamically built route names | Feature-flagged routes, gateway rewrites | Inspect applied runtime configuration |
| File/API discovery endpoints | /.well-known/..., /openapi.json if enabled | Read only authorized resources; specs may differ from reality |

**A path hidden from menus is not access control.** Authorization must be enforced at the backend, gateway, or appropriate protection layer. A user can call an API using another HTTP client even if the corresponding button does not appear in the UI.

Conversely, a route found in code does not mean it is deployed: it may sit behind a feature flag, belong to another profile, be blocked by the gateway, be superseded by another version, or exist only in test/development.

## 3. Limitations of Link-Only Discovery

A traditional spider typically starts from one or more seed URLs, parses responses for links or forms, and keeps visiting discovered URLs. This is useful yet depends on **starting points, content types, login state, and rendering mechanisms**.

Typical gaps:

1. **SPAs and JavaScript:** UI fetches data via fetch/XHR on interaction; fetching initial HTML alone may never trigger those requests.
2. **State preconditions:** an "Export report" button appears only when data, feature flags, or permissions are present.
3. **Unlinked routes:** webhooks, task callbacks, mobile-only or internal endpoints.
4. **Methods beyond GET:** a link to `/orders` does not reveal POST, PUT, PATCH, or DELETE on related routes.
5. **Auth and sessions:** when a session expires, the crawler may see only `/login` or a 200 SPA shell.
6. **Multi-host APIs:** a web app at `app.example.test` may call APIs at `api.example.test`; the API host must be explicitly included in scope.
7. **Intentional discovery restrictions:** `robots.txt`, crawler settings, or excluded paths may prevent a URL from being visited.

This gives rise to two concepts:

- **Observed surface:** endpoints/methods seen in actual requests within a specific context.
- **Declared or implemented surface:** routes present in source, specs, or configs that must be verified against the deployment.

The task of discovery is to reconcile these two sets under control, never assuming the first set is complete.

## 4. Evidence Sources for Identifying Endpoints

### 4.1. Discovery Source Matrix

| Source | What Does It Provide? | Benefit | Limitation |
|---|---|---|---|
| Controllers/routes in code | Path templates, methods, handlers | Sees routes absent from UI | May belong to undeployed profiles/branches |
| OpenAPI specification | Paths, methods, parameters, auth schemas | Easy to catalog and import into DAST tools | May miss routes or misdescribe running build |
| API gateway/reverse proxy | Hosts, base paths, rewrites, policies | Shows external paths into services | Does not guarantee handler exists or responds validly |
| Network tab / proxy traffic | Actual URLs, methods, requests/responses | Confirms requests were sent in a usage flow | Depends on executed actions and roles |
| Application logs/tracing | Called routes, statuses, handling services | Can reveal flows absent from UI | Depends on log completeness; must protect sensitive data |
| JavaScript client code | URL strings, API clients, fetch/axios calls | Suggests routes lacking HTML links | Could be mocks, dead code, runtime variables, or other environments |
| Spider/ZAP results | URLs actually discovered or visited | Reflects the scanner's perspective | Misses roles, interactions, non-crawlable APIs |
| Service/deployment inventory | Services and APIs per environment | Cross-checks versions and owners | Does not replace per-endpoint verification |

A URL appearing in a JavaScript bundle is only a **candidate**: it could be a test URL, deprecated feature, third-party endpoint, or unused constant. Do not call it an active endpoint without verification.

### 4.2. Combining Multiple Sources

~~~mermaid
flowchart TD
    A[Controllers and routes in source] --> U[Candidate inventory]
    B[OpenAPI / integration contracts] --> U
    C[Gateway / deployment configs] --> U
    D[UI traffic / API clients / logs] --> U
    U --> V[Reconcile host, method, role, revision]
    V --> P{Target in scope and authorized?}
    P -->|Yes| T[Verify safely on staging]
    P -->|No / unclear| H[Mark out of scope or blocked]
    T --> R[Endpoint inventory and evidence]
~~~

Distinguish **source candidate**, **deployed candidate**, **runtime confirmed**, **in scope**, and **out of scope**. For instance, a third-party webhook may appear in a controller yet be configured strictly for a private network; without network access authorization, its status must be **BLOCKED**, not "does not exist".

## 5. Reading Routes from Source Code: Java/Spring Example

Suppose an application has a controller:

~~~java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    @GetMapping
    List<ReportSummary> listReports() {
        return reportService.list();
    }

    @GetMapping("/{id}")
    ReportDto getReport(@PathVariable UUID id) {
        return reportService.get(id);
    }

    @PostMapping("/export")
    ExportJob createExport(@RequestBody ExportRequest request) {
        return reportService.requestExport(request);
    }
}
~~~

From code, there are at least three **route templates** to examine:

| Method | Route Template | Characteristics |
|---|---|---|
| GET | /api/reports | List retrieval |
| GET | /api/reports/{id} | Dynamic object; requires checking authorization by report ID |
| POST | /api/reports/export | Can create jobs/files; impact must be controlled |

If the UI only calls GET /api/reports, a menu-following crawler will miss POST /api/reports/export. Still, to confirm endpoints are active, also check:

- Is the class scanned and registered by Spring in the active profile?
- Does the application have a context path or gateway route rewrite?
- Which roles do security filters require? Are CSRF/tokens or API keys required?
- Does the staging container/commit include this controller?
- Is the handler disabled by a feature flag, or caught by an error handler?

**Do not infer a route is public solely from annotations.** Check `SecurityFilterChain`, method security, gateways, and service/repository permissions. A controller without `@PreAuthorize` may still be protected in another layer; an annotated controller does not yet prove per-object authorization checks.

### 5.1. Distinguishing Route Templates from Concrete Endpoints

Route `/api/reports/{id}` represents many URLs with different IDs. A crawler observing `/api/reports/111` only confirms a request to **one object**. BOLA/IDOR testing requires test data and accounts with clear ownership relationships, e.g., MEMBER_A reading report A and MEMBER_B denied access to report A.

Do not list every ID as a separate API type when measuring **route coverage**; however, when measuring **authorization coverage**, retain distinct objects, roles, and expectations.

### 5.2. Routes in Other Frameworks

The same idea applies across frameworks:

~~~javascript
// Express illustration
app.get("/api/reports", listReports);
app.post("/api/reports/export", createExport);
~~~

~~~python
# Flask illustration
@app.get("/api/reports")
def list_reports():
    return list_reports_for_user()
~~~

SAST can find these declaration patterns, yet you should not simply **grep for `/api/` strings** and consider the inventory complete. Routes can be assembled from parent routers, prefixes, decorators, config variables, or unloaded modules. When static sources cannot resolve the final value, record "route template unresolved" and reconcile at runtime.

## 6. OpenAPI Specifications and API Contracts

OpenAPI typically details **paths, methods, schemas, parameters, and security schemes**, helping identify endpoints lacking HTML links. Abbreviated spec example:

~~~yaml
openapi: 3.0.3
info:
  title: Report API
  version: 1.0.0
paths:
  /api/reports:
    get:
      summary: List reports
      responses:
        "200":
          description: OK
  /api/reports/{id}:
    get:
      summary: Read a report
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: OK
  /api/reports/export:
    post:
      summary: Request an export job
      responses:
        "202":
          description: Accepted
~~~

This file provides a **candidate list** even when the UI lacks an Export button. However:

- The spec may describe future APIs not yet deployed.
- The spec may be outdated and missing runtime routes.
- The `securitySchemes` section does not guarantee the backend enforces permissions properly.
- Server/base URLs in the spec may point to production or out-of-scope systems.
- Path, query, and body parameters are only descriptions; suitable test data must be supplied to send valid requests.

**Safe usage:** verify which version the spec belongs to, replace server URLs with the **approved staging target**, select authorized methods, and use dedicated test accounts. OWASP ZAP can import API specs via appropriate add-ons; before automating, verify the ZAP/add-on version and import settings in use. Importing a spec makes the target list more complete—it **does not mean all endpoints in the spec have been tested**.

### 6.1. Comparing Declared vs. Observed

Suppose OpenAPI lists GET /api/reports, GET /api/reports/{id}, and POST /api/reports/export, while ZAP History contains only GET /api/reports. You can conclude:

> GET /api/reports was observed during the test session; the remaining two routes lack evidence of being accessed.

You cannot conclude "two endpoints do not exist", "two endpoints are vulnerable", or "three endpoints were tested" from that data alone.

## 7. Finding Clues from Browsers and Client Code

### 7.1. Network Traffic Reflects Actual Behavior

When using a test browser routed through ZAP or browser Developer Tools:

1. Log in with the appropriate **test role**.
2. Perform permitted UI actions, such as viewing a list, opening a synthetic record, or applying filters.
3. Inspect fetch/XHR requests: method, host, URL, query, body, and status.
4. Record the route template, role, and triggering feature.
5. Separate requests to your own backend from CDNs, analytics, IdPs, or third-party providers.

An HTML screen can call multiple APIs, an API route can be called from multiple screens, and a request may be served by cache or a service worker. Know your **observation point** so you do not mistake data returned from client cache for an unrequested endpoint.

### 7.2. JavaScript Code and Bundles

Client source might contain:

~~~javascript
const API_BASE = "/api";

export async function loadOrders() {
  return fetch(API_BASE + "/orders");
}

export async function requestExport() {
  return fetch(API_BASE + "/reports/export", { method: "POST" });
}
~~~

Even if the UI hides the Export button for MEMBER, `requestExport` may still exist in the bundle. This is a **clue** for cross-checking routes and policies, not proof that MEMBER can call it successfully. A properly protected API must reject unauthorized requests even when the client knows the URL.

In bundled/minified code, variable names change and paths may be constructed via templates or runtime config; searching API strings does not guarantee completeness. Do not automatically send requests to every URL found in a bundle, especially endpoints calling partner systems or mutating state.

## 8. Discovery via Gateways, Logs, and Deployment Info

### 8.1. Gateways Can Differ from Routes in Source

For example:

~~~text
Public route:  https://app-staging.example.test/service/reports/123
Gateway:       /service/reports/** -> report-service
Backend route: GET /api/reports/{id}
Rewrite:       /service/reports/123 -> /api/reports/123
~~~

An SAST rule sees `/api/reports/{id}`, whereas DAST must send requests to `/service/reports/{id}` on the staging host. Naive string matching will treat them as two separate items or assume the endpoint is undeployed. Maintain a **mapping from public routes to backend routes** along with versions.

### 8.2. Logs and Tracing Support Verification

Access-controlled logs can supply route templates, HTTP methods, statuses, service IDs, trace IDs, and timestamps. If logs show POST /api/reports/export was called, that is runtime evidence **for that corresponding environment and timeframe**. It does not prove the endpoint is currently active or that DAST tested it.

Never use production logs containing cookies, tokens, PII, or sensitive bodies as a publicly shared list. Prefer **normalized route templates and aggregate statistics** when building inventories. If log access is lacking, document the gap rather than requesting out-of-scope access.

## 9. Profiling Endpoints and Verifying Status

A useful practice is managing each route as an evidence-backed record:

~~~yaml
asset_id: REPORT-SERVICE
environment: staging
deployment_revision: "<COMMIT_SHA>"
public_origin: "https://app-staging.example.test"
route_template: "/api/reports/export"
method: POST
sources:
  - "ReportController.createExport"
  - "OpenAPI v1"
observed_in_ui_navigation: false
observed_in_traffic: false
expected_roles:
  - ADMIN
required_test_data: "Synthetic export request"
allowed_operations:
  - "Review source/spec"
  - "Run isolated integration test with test data"
status: CANDIDATE
owner: team-reports
notes: "Do not invoke through an unrestricted spider"
~~~

This is an **illustrative schema**, not a runnable ZAP configuration. The `sources` field must record real evidence in project use. `observed_in_traffic: false` only states **not seen in collected data**, not that the route has never been called.

### 9.1. Four Statuses to Distinguish

| Status | Condition | Appropriate Action |
|---|---|---|
| CANDIDATE | Appears in source, spec, or config but unverified at runtime | Reconcile deployment, route, and scope |
| CONFIRMED | Evidence shows route accepts requests in the recorded environment/role | Record status/body and policy; do not assume secure |
| BLOCKED | Lacks permissions, session, environment, or test data to verify | Assign to owner; do not declare tested |
| OUT_OF_SCOPE | Intentionally excluded with rationale and approver | Do not send requests; keep in boundary catalog if needed |

An isolated **401/403 response does not prove a specific route exists**: a gateway or auth filter may reject requests before route matching. Mark **CONFIRMED** only when evidence shows the route is actually deployed or processed (e.g., route registry, handler logs, or valid responses from an authorized test account). Store authorization test results **separately** from discovery status.

### 9.2. HTTP Signals Insufficient on Their Own

| Observation | What Could It Mean? | Additional Checks Needed |
|---|---|---|
| 200 OK | Real API content or login page / SPA shell | Content-Type, body, session, redirect chain |
| 301/302/307/308 | Valid redirect, login, or gateway rewrite | Location, post-redirect method, destination host |
| 401 Unauthorized | Auth required or invalid token | Test account, challenge, login session |
| 403 Forbidden | Insufficient permissions or WAF/proxy block | Role policy and response source |
| 404 Not Found | Missing route, wrong deployment, or intentionally hidden resource | Cross-check controller, route template, version, and permissions |
| 405 Method Not Allowed | Route may not support the invoked method | Inspect Allow header and actual backend/proxy behavior |
| 429 Too Many Requests | Rate-limited | Scan settings, quota, and timing; avoid speeding up |
| 5xx | Server or intermediary error | Controlled logs, load conditions, authorized requests |

**Do not treat 405 as an invitation to brute-force every method.** Some methods can create transactions, modify, or delete data. Test only methods in the plan with safe data.

## 10. Multi-Source Endpoint Discovery Workflow

### Step 1 — Fix Testing Scope

Confirm hostnames, ports, base paths, environment, schedule, permitted impact levels, prohibited destinations, and approver. If the web frontend calls APIs on another host, obtain separate authorization for the API host. For data-modifying endpoints without permission to **exercise behavior**, start by reading specs/code or setting up isolated integration tests.

### Step 2 — Collect Declared Routes

Gather routes from source code at the commit matching the deployment, OpenAPI specs, gateways, and integration docs. Record method, path template, source location, service owner, and expected authentication/authorization requirements. If the final path is uncertain due to rewrites or profiles, flag it for verification.

### Step 3 — Collect Observed Surface

Use **anonymous** and provisioned test roles to navigate valid UI flows. Record actual requests/responses from ZAP/Network, including host, method, path, role, status, redirects, and timestamps. Import API specs into ZAP when fitting approved config; verify whether the tool actually sent requests to endpoints or merely imported definitions.

### Step 4 — Normalize and Deduplicate

Normalize routes by **method + public origin + base path + route template + deployment revision**. Do not merge GET and POST; do not merge APIs across two hosts; do not equate `/orders/123` with `/orders/{id}` until mapping is confirmed. Keep results separate per role when analyzing permissions.

### Step 5 — Build a Discrepancy List

| Group | Further Investigation |
|---|---|
| In source/spec, absent from traffic | May be UI-hidden route, restricted role, feature flag, callback, or undeployed |
| In traffic, absent from spec | Outdated spec, internal route, gateway rewrite, or different host |
| In UI, absent from current source revision | Check cache, bundles, deployment, and other API services |
| In gateway, no handler in source | Rewrite to another module, disabled route, fallback, or missing code scope |
| In source, returns 404 at runtime | Wrong host/profile, undeployed, disabled route, or policy-driven 404 |

A discrepancy list is a **verification backlog**, not a confirmed vulnerability list.

### Step 6 — Verify Authorized Items

For approved GET/HEAD endpoints, choose safe test data and inspect responses. For POST/PATCH/DELETE, prioritize contract review, unit/integration tests, or isolated environment tests with controlled side effects. If authentication is required, verify role via an identity endpoint such as `GET /api/me` before and during the scan.

### Step 7 — Assess Risks and Gaps

Prioritize routes handling sensitive data, admin tasks, callbacks, or state changes; evaluate permissions and impacts. Tie issues of **missing auth, missing authz, data exposure, or dangerous inputs** to concrete evidence. Separate endpoints that **could not be tested** from endpoints tested with no issues found.

## 11. Combining Semgrep, CodeQL, and ZAP

### 11.1. SAST Helps Find Route Traces

Semgrep can build **structural matching rules** to locate where controllers or API routes are declared. Illustrative Java rule finding handlers using `@GetMapping`:

~~~yaml
rules:
  - id: java-getmapping-inventory-review
    languages: [java]
    severity: INFO
    message: "Review the GET endpoint declared in this controller."
    pattern: |
      @GetMapping(...)
      $RET $METHOD(...) {
        ...
      }
~~~

**Limitation of this example:** the rule captures only one method syntax form. It can miss `@RequestMapping(method=...)`, composed annotations, class-level prefixes, interface mappings, overloads, dynamically built routes, or other frameworks. The rule's goal is **pointing out source locations for review**, not outputting a complete manifest or proving reachability. Use fixtures and test rule syntax validity on your actual Semgrep/language version.

CodeQL can query AST properties, annotations, calls, and inter-procedural relationships depending on available Java/framework models. Both tools can help investigate **the code handling an endpoint**, such as a controller calling a service, fetching by ID, or using sensitive query/command/file APIs.

### 11.2. DAST Verifies Behavior of the Running Build

ZAP can capture proxy traffic, spider, or test endpoints within the provisioned context and permissions. For APIs, importing OpenAPI and sample requests improves coverage over HTML link crawling alone. However:

- Spiders do not automatically know every role, test object, business state, and invocation condition.
- Spec import does not prove requests reached the backend.
- Active scans can affect data; restrict methods and features.
- Requests in ZAP History may be login pages after session expiration or gateway responses.
- Do not enable bulk path brute-forcing / unbounded dictionary discovery without specific scope and authorization.

**Effective combination:** SAST suggests potentially existing routes/handlers; OpenAPI/gateways define contracts and public paths; ZAP verifies a subset of routes on the running build; code review and authorization tests provide impact evidence.

### 11.3. Example of Verifying an In-Scope GET

The example below uses a hypothetical domain solely to illustrate observing the response of an **approved** URL:

~~~bash
curl --silent --show-error --include \
  "https://app-staging.example.test/api/reports"
~~~

Do not automatically follow redirects to other hosts by default. When endpoints require authentication, use secure test-credential provisioning and mask tokens/cookies in all logs. Never use a 200 code alone to mark "tested successfully".

## 12. Discovering an Endpoint Does Not Mean Finding a Vulnerability

### 12.1. Situations Requiring Careful Classification

| Observation | Reasonable Preliminary Conclusion | Should Not Conclude |
|---|---|---|
| /api/admin/export has no button in MEMBER UI | Route may be designed for admin only | "There is a backdoor" |
| Endpoint returns 401 when anonymous | An authentication barrier exists in the tested case | "All authorization is correct" |
| Endpoint returns 200 for logged-in MEMBER | Successful response in that context | "Every MEMBER can view all data" |
| Controller route exists in new commit, staging returns 404 | Route deployment not yet confirmed | "Endpoint does not exist in any environment" |
| Response is login HTML after redirect | Session/crawler may have lost auth | "API returned valid 200 data" |
| /actuator/health is callable | A health endpoint is exposed in the observed scope | "Dangerous info leaked" if only minimal status is shown |
| POST /api/reports/export is in spec | Contract exists for export creation | "Permitted to auto-send POST to production" |

If an endpoint actually returns another account's data when a user lacks permission, that may be **BOLA/IDOR**. You must prove ownership relationship, right test accounts, real response, and policy. Simply finding a URL absent from the menu is not yet a confirmed security finding.

### 12.2. What Should Risk Prioritization Be Based On?

Verification priority is usually higher for:

- Admin, configuration, export, or personal-data routes.
- APIs with write/delete methods or financial impact.
- Webhooks receiving external data or upload/deserialize endpoints.
- Legacy API versions still receiving traffic, as they may lack controls present in newer versions.
- Interfaces requiring complex authentication/authorization or multi-tenancy.

However, **a path name does not determine severity**. An `/admin` endpoint is not necessarily exploitable; an endpoint named `/data` may expose sensitive documents. Assign severity strictly based on impact and evidence.

## 13. Measuring Coverage and Integrating Discovery into CI/CD

### 13.1. Do Not Measure by Crawler URL Count

With an approved route list, you can track:

~~~text
Route discovery coverage =
  Count of in-scope routes + methods with runtime evidence
  / Total confirmed in-scope routes + methods for the deployment

Authorization coverage =
  Count of endpoint + method + role + test-object cases executed with evidence
  / Total approved authorization test cases
~~~

Transparently state **how the denominator is defined**. If the route inventory is incomplete, the coverage metric is incomplete as well. Multiple dynamic URLs for the same route do not equal distinct endpoints; conversely, the same URL with GET/POST or different roles must not be collapsed into one authorization case.

For example, given 12 in-scope route/method pairs, ZAP and API tests have runtime evidence for 8 pairs, two pairs lack the ADMIN role, and two pairs are undeployed on staging:

- Do not report "12/12 tested".
- Confirm whether **10 or 12** is the valid denominator for the **current deployment**, and explain the two undeployed routes.
- For the two role-blocked routes, mark **BLOCKED** with an owner to provision accounts/conditions.
- Within the eight evidenced pairs, distinguish executed requests from **performed security checks**.

### 13.2. Illustrative CI/CD Workflow

~~~mermaid
flowchart TD
    A[Pull request / release] --> B[Collect route inventory from source and spec]
    B --> C[Reconcile routes and gateway with deployment]
    C --> D[Compare added, changed, removed routes]
    D --> E[Deploy staging and fixtures]
    E --> F[DAST and API tests per allowlist/role]
    F --> G[Reconcile actual traffic and expected routes]
    G --> H[Triage: confirmed, blocked, out of scope]
    H --> I[Report coverage and risk review]
~~~

A useful pipeline can:

1. Extract the route list at the exact commit/release and store a versioned manifest.
2. Compare against the previous manifest to detect **new routes or method/policy changes**.
3. Review new routes before adding them to the DAST allowlist, especially data-modifying actions.
4. Run anonymous and authenticated checks with provisioned staging accounts, verifying sessions remain valid.
5. Store actual request coverage by method, path template, role, and status.
6. Report drift between spec/source and runtime; routes lacking data or permissions must be marked blocked.
7. Enforce release-blocking thresholds strictly per **agreed policy**, rather than treating every non-UI route as an error.

### 13.3. Suggested Versioned Inventory Structure

~~~yaml
inventory_id: attack-surface-checkout-staging
revision: "<COMMIT_SHA>"
environment: staging
origin: "https://app-staging.example.test"
routes:
  - method: GET
    path: "/api/reports"
    source: "source+openapi"
    discovered_by: "proxy-history"
    verification: CONFIRMED
    roles_tested: [MEMBER]
  - method: POST
    path: "/api/reports/export"
    source: "source+openapi"
    discovered_by: "source-review"
    verification: BLOCKED
    reason: "Requires isolated test job and admin test identity"
    owner: team-reports
  - method: GET
    path: "/api/reports/{id}"
    source: "openapi"
    verification: CANDIDATE
    reason: "Requires synthetic report object"
~~~

This is an **inventory** example, not a direct ZAP configuration file. Labels in reports must have clear team-defined meanings; never turn a crawler recording a URL into a claim of "secure".

## 14. Hands-On Exercise: Discovering Off-Menu Endpoints

**Context:** A team manages a reporting system on staging. The MEMBER UI only has `/reports` and a view-detail button; the ADMIN role has an export-report feature. The team has source code, an abbreviated OpenAPI file, MEMBER/ADMIN test accounts, and permission for safe GET testing within scope. POST may only be tested via integration tests with synthetic data.

### Initial Data

**Observed requests from UI as MEMBER:**

~~~text
GET /reports                -> 200 HTML
GET /api/reports            -> 200 JSON
GET /api/reports/REPORT-A   -> 200 JSON
~~~

**Controller declarations:**

~~~java
@RequestMapping("/api/reports")
class ReportController {
    @GetMapping
    Object list() { return service.list(); }

    @GetMapping("/{id}")
    Object detail(@PathVariable String id) { return service.detail(id); }

    @PostMapping("/export")
    Object export() { return service.scheduleExport(); }
}
~~~

**OpenAPI additionally lists:**

~~~text
GET  /api/reports
GET  /api/reports/{id}
POST /api/reports/export
GET  /api/v1/reports/archive
~~~

**Gateway config provided by team:** `/api/v1/reports/**` was enabled on an older profile, not yet confirmed active on current staging.

### Tasks

1. Build a summary table of **method + route**, evidence source, and discovery status. Which endpoints do not appear in MEMBER navigation?
2. Distinguish what was **observed**, what is **source/spec-only**, and what **requires version configuration reconciliation**.
3. For `POST /api/reports/export`, design a safe verification within the granted constraints; do not send POST from an unrestricted crawler.
4. Use the ADMIN test account to verify admin features per plan. Describe how to detect an expired session before reading results.
5. List at least two **false positives in discovery conclusions** and two gaps a spider could miss.
6. Propose inventory fields to store in CI so future runs detect added, modified, or removed routes.

### Suggested Answers

| Method + route | Evidence | Reasonable Initial Status |
|---|---|---|
| GET /api/reports | UI traffic, controller, OpenAPI | CONFIRMED for MEMBER on observed staging |
| GET /api/reports/{id} | UI traffic for one ID, controller, OpenAPI | CONFIRMED for REPORT-A; other ID permissions require dedicated tests |
| POST /api/reports/export | Controller, OpenAPI; absent from MEMBER traffic | CANDIDATE; needs approved integration test with right role |
| GET /api/v1/reports/archive | OpenAPI, legacy profile note | CANDIDATE; must verify profile before confirming deployed |

The two items not observed through the MEMBER UI are **POST /api/reports/export** and **GET /api/v1/reports/archive**. Neither is automatically a vulnerability. False-positive examples: treating a 200 HTML login page as an API response, or assuming a route in an old OpenAPI file is active on staging. Gap examples: missing POST because the crawler only follows GET links, and missing ADMIN routes because the MEMBER session lacks permission.

For POST export, prefer an **integration test with synthetic data and observable job conditions**. Before any authenticated check, verify `/api/me` or a reliable identity signal; after session loss, mark subsequent requests as **untested under the intended role**.

### Completion Criteria

- Inventory organized by route template, method, host/environment, role, and evidence source.
- Distinguishes **CANDIDATE / CONFIRMED / BLOCKED / OUT_OF_SCOPE** with rationales for each status.
- Never infers "unprotected" from "no UI link".
- Includes at least one authentication test and one object-level authorization test using synthetic data.
- Reports uncovered gaps and how new routes enter CI/CD testing.

## 15. Checklist Upon Completing Surface Discovery

- [ ] Documented authorized hostname, environment, method, and impact boundaries.
- [ ] Reconciled routes from source, OpenAPI, and gateway config at the exact revision.
- [ ] Captured UI traffic under appropriate test roles with login-state checks.
- [ ] Separated public app URLs from IdPs, CDNs, analytics, and third-party systems.
- [ ] Normalized dynamic routes into templates without losing method and role info.
- [ ] Reviewed routes called only by JavaScript, mobile, webhooks, background jobs, or specific profiles.
- [ ] Verified candidates are deployed before marking runtime confirmed.
- [ ] Inspected redirect chains, bodies, and response sources rather than relying solely on 200/404/405.
- [ ] Built separate plans for impactful POST/PATCH/DELETE and synthetic data.
- [ ] Checked user/tenant/object authorization where required.
- [ ] Recorded routes lacking roles, data, environment, or permissions as blocked.
- [ ] Linked endpoints to owners, commit/image versions, and relevant SAST/DAST rules.
- [ ] Stored coverage, results, and secret-redacted evidence for CI/CD use.

## Summary

An endpoint absent from navigation can be a JavaScript API, role-specific feature, webhook, operational route, legacy version, or unlinked processing path. To discover the surface properly, **reconcile routes across source, OpenAPI, gateways, real traffic, and deployment evidence**, then verify within authorized scope. Discovering a route is only the first step: security also depends on **authentication, resource authorization, inputs, methods, and side effects**. Semgrep/CodeQL locate code structures and flows; OWASP ZAP observes the running application; versioned inventories and role/method coverage bring both into CI/CD without confusing "not seen by crawler" with "endpoint does not exist" or "no vulnerabilities".
