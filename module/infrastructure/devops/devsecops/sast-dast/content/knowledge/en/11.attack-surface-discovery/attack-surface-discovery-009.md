# Reconciling Endpoint Inventories with Crawler Results

A crawler may report discovering hundreds of URLs yet still miss a critical API. Conversely, an endpoint inventory exported from OpenAPI may list many routes a browser never visits, or contain paths that have been decommissioned. Thus, the question **"how many URLs did the crawler find?"** is insufficient to evaluate an application's testable surface. A far more useful question is: **which endpoints should have been tested, which endpoints actually appeared in traffic, and what does the discrepancy reveal?**

This lesson belongs to the **Attack Surface Discovery** chapter of the **DEVSECOPS_SAST_DAST** module. The module helps distinguish static security analysis (**SAST**) from dynamic security testing (**DAST**), select vulnerability detection methods across source code and running applications, read and verify findings, handle false positives, and integrate **Semgrep**, **CodeQL**, and **OWASP ZAP** into CI/CD. Here, we learn how to **reconcile an endpoint inventory** with **crawler results and observed traffic**, identify discovery gaps, and plan controlled follow-up testing.

After this lesson, you will be able to:

- Distinguish **endpoint inventory**, **crawler discovery**, **observed HTTP traffic**, **exercised endpoint**, **security test coverage**, and **authorized scope**.
- Build a reconcilable endpoint inventory from OpenAPI, routes/controllers, API gateways, operational docs, and business flows.
- Normalize dynamic routes, HTTP methods, hosts, base paths, and API versions; avoid miscounting due to query strings, IDs, redirects, or similar URLs.
- Combine **Traditional Spider**, **AJAX Spider/browser automation**, **API import**, and **manual exploration** in OWASP ZAP to observe different surfaces.
- Produce tables of **inventory-only**, **observed-only**, **matched**, **ambiguous**, **out-of-scope**, and **covered-but-not-validated** entries and analyze root causes.
- Evaluate coverage across **method × route × role × state × assertion**, rather than relying on URL counts alone.
- Establish CI/CD reporting and quality gates distinguishing verified security issues from **coverage gaps** or documentation inconsistencies.

> **Safety principle:** only discover and send requests to authorized hosts, paths, accounts, methods, and environments. A URL appearing in HTML or documentation **does not automatically grant permission** to actively scan that URL. Inventory reconciliation is an analytical step, not a justification to expand DAST scope beyond approval.

## 1. Why Crawlers Cannot Replace an Endpoint Inventory

Imagine an order management app with an SPA frontend at **shop.staging.example.test** and APIs at **api.staging.example.test**. The UI has buttons to list orders, view details, create orders, edit orders, and run admin reports. During a crawl with a standard user account, the crawler may see:

- The home page and product pages.
- The API reading current user info.
- The API listing orders and reading one synthetic order detail.
- One request to an admin API returning **403**.
- One sparsely documented endpoint invoked by a frontend script.

Meanwhile, the backend inventory additionally lists:

- **POST /api/v1/orders** to create an order.
- **PATCH /api/v1/orders/{orderId}** to update an order.
- **GET /api/v1/reports/export** to download large reports, excluded from automated scanning.
- **POST /graphql** with an operation that appears only after interacting with a specific screen.

The crawler failing to discover these operations **does not mean they do not exist**; nor does it mean all of them should be invoked immediately. The tester must reconcile them against scope, roles, business flows, and impact levels.

### 1.1. Six Concepts That Must Not Be Equated

| Term | Question It Answers | What It Does Not Yet Prove |
|---|---|---|
| **Inventory** | Which endpoints are known or expected to exist? | That the endpoint is deployed and reachable in the current build |
| **Discovered by crawler** | Which links/addresses did the tool locate? | That requests succeeded or security was thoroughly checked |
| **Observed traffic** | Which requests/responses actually passed the monitor? | That endpoints were evaluated for right roles, states, and risks |
| **Exercised endpoint** | Under which scenario was an operation invoked? | That security assertions ran or all branches were checked |
| **Security validated** | Was a specific security property tested and verified? | That all security properties of that route are safe |
| **Authorized scope** | Which activities is the testing team permitted to run? | That every endpoint on that hostname may be active-scanned |

A route can be **discovered** without being **exercised**; **exercised** with a **401/403** response without being checked under a valid role; or **validly exercised** without any authorization or injection checks.

### 1.2. Diagram of Evidence Sources

~~~mermaid
flowchart LR
    A["OpenAPI / route code / gateway"] --> I["Endpoint inventory"]
    B["Business / ops sources"] --> I
    C["Traditional / AJAX Spider"] --> O["Observed URLs & HTTP traffic"]
    D["Browser / API import / tests"] --> O
    I --> R["Normalize + reconcile"]
    O --> R
    R --> M["Matched"]
    R --> X["Inventory-only"]
    R --> Y["Observed-only"]
    R --> Z["Ambiguous / scope issues"]
    M --> T["Test matrix: method × role × state"]
    X --> T
    Y --> V["Review contract & ownership"]
    T --> P["DAST coverage + CI/CD report"]
~~~

**Purpose of reconciliation:** determine **what we know**, **what we observed**, **what is missing**, and **what to do next**. Mechanical comparison alone is not enough to conclude vulnerabilities.

## 2. Which Fields Should an Endpoint Inventory Contain?

Do not rely solely on a **URL** column. For REST APIs, a useful unit is an **operation**, typically defined at minimum by **scheme + host + port + HTTP method + route template**. For DAST, also include roles, states, data, and test policies.

| Field | Example | Why Is It Important? |
|---|---|---|
| **environment** | staging | Avoids mixing staging and production endpoints |
| **scheme** | https | HTTP and HTTPS carry different policies |
| **host** | api.staging.example.test | Avoids merging distinct virtual hosts |
| **port** | 443 | A host may expose multiple services |
| **basePath/version** | /api/v1 | Same route on different versions behaves differently |
| **method** | GET / POST / PATCH | Same path can host multiple actions |
| **routeTemplate** | /api/v1/orders/{orderId} | Properly groups dynamic IDs belonging to one operation |
| **operationId** | getOrder | Name linking to OpenAPI/source code |
| **authentication** | session/token | Distinguishes public APIs from authenticated APIs |
| **role/tenant** | reader, admin, owner | Identifies which identities are needed for testing |
| **contentType** | application/json | Distinguishes JSON, forms, multipart, binary |
| **precondition/state** | Draft order exists | Endpoint may operate only when state preconditions hold |
| **effect/risk** | read, create, update, delete | Prevents accidentally calling side-effect operations |
| **testPolicy** | auto, manual-only, excluded | Respects approved permissions |
| **source/provenance** | OpenAPI commit, controller, gateway | Aids investigating discrepancies and metadata reliability |
| **owner/lastVerified** | Orders team, verification date | Assigns accountability for resolving inventory drift |

### 2.1. Routes Differ from Full URLs

Route template **/api/v1/orders/{orderId}** can match concrete URLs:

- **/api/v1/orders/2001**
- **/api/v1/orders/2002**

If every ID is counted as an independent endpoint, a crawler browsing 1,000 orders creates the illusion of high coverage while hitting only **GET /api/v1/orders/{orderId}**.

Conversely, **GET** and **PATCH** on the same route template are **two distinct operations**. Counting solely by path hides untested data-modifying operations.

### 2.2. Not Every Feature Is a Separate REST Route

A complete inventory also covers:

- **GraphQL**: operations/queries/mutations can share **POST /graphql**.
- **WebSocket**: initial connection via handshake endpoint, followed by distinct messages/actions.
- **RPC/gRPC**: services and methods matter more than observed HTML URLs.
- **Form actions / callbacks**: form methods and states matter.
- **File upload/download**: multipart, blobs, content negotiation, and data permissions.
- **Scheduled/batch endpoints**: may lack any browser links.
- **Admin/debug/health/metrics**: may live on different ports/hosts, under separate scope, or be entirely excluded.

For GraphQL, an operation-level inventory needs at least **operationName, type, identity, permissions, and impact**; seeing one request to **/graphql** does not prove all mutations were checked. For WebSockets, counting one handshake does not measure message-type coverage.

## 3. Where to Source the Inventory and How to Handle Conflicting Sources

### 3.1. Common Inventory Sources

| Source | Strengths | Limitations |
|---|---|---|
| **OpenAPI/Swagger** | Provides methods, paths, schemas, responses, security requirements, operationIds | May be outdated, miss internal endpoints or feature flags |
| **Controllers/routers in source** | Finds mappings declared in code | Unknown whether route is deployed/registered at runtime |
| **API gateway/ingress config** | Shows hosts, path prefixes, rewrites, inbound policies | Does not see all endpoints behind the gateway |
| **Service registry/catalog** | Links owners, services, environments | Usually at service level rather than operation level |
| **Postman/API collections** | Contains sample requests, auth, payloads, and workflows | May contain outdated test requests or changed endpoints |
| **Product docs / business flows** | Clarifies features and states needing checks | Rarely lists every exact route |
| **Running app / access logs** | Evidence of real requests at a point in time | Misses uncalled endpoints |
| **Frontend source / route config** | Discovers SPA pages and API URLs used in code | Misses backend-only endpoints |
| **Existing test suites** | Highlights key endpoints and expected behavior | Tests may have uneven coverage or mocks |

For the DevSecOps module, **SAST** helps locate routes/controllers, API calls, and sources/sinks in code, yet cannot guarantee extracting every live operational endpoint. **DAST** verifies callable routes at runtime. Use both complementarily rather than treating any one source as absolute.

### 3.2. Reference Inventories Need Provenance

When OpenAPI records **GET /api/v1/orders/{id}** while the crawler observes **GET /api/v2/orders/2001**, do not silently rename v2 to v1 or dismiss either side immediately. Possible reasons:

- Version v1 was decommissioned, yet the spec was not updated.
- Gateway rewrites paths from `/v2` to `/v1`.
- Frontend calls a new experimental endpoint absent from the spec.
- Different host/base path due to reverse proxy.
- App is running a different build than the commit used to export OpenAPI.
- Request hit a host outside authorized scope.

Each inventory entry must record **whether it came from docs, source, gateway, or runtime**, which **environment and build** it belongs to, and **who has authority to confirm it**.

### 3.3. "Source of Truth" Is an Approved Set, Not a Single File

A practical approach is:

1. Extract routes described in version-controlled OpenAPI specs.
2. Add routes from source/gateways after service owner verification.
3. Attach environment, deployment status, and test policy.
4. Flag legacy endpoints, feature-flagged endpoints, or internal-only endpoints.
5. When runtime diverges, open an **inventory drift** item for the owning team to review.

**Never automatically add newly observed URLs to the scanner's allowlist.** An inventory may contain endpoints **outside active-testing scope** that must remain excluded.

## 4. What Can a Crawler Detect?

A **crawler** discovers URLs, links, or requests by following initial entry points. Depending on crawler type and configuration, it can **parse HTML**, **execute JavaScript in a browser**, **import API specs**, or **record traffic as a tester interacts**.

### 4.1. Distinguishing Mechanisms Commonly Used in ZAP

| Mechanism | Input Source | Good at Detecting | Typical Limitations |
|---|---|---|---|
| **Traditional Spider** | Seed URLs, HTML/links/forms | MPA pages, static links, simple forms | Struggles with dynamic SPA flows and complex state |
| **AJAX Spider/browser-based discovery** | Browser executing JavaScript | SPA routes, post-render requests, client navigation | Needs state, login; timing and JS behavior affect output |
| **Manual Explore via ZAP proxy** | Tester actions | Specific workflows, login-gated roles/states | Depends on user scripts; easy to miss screens |
| **OpenAPI import** | Approved spec file/URL | REST operations without UI links | Only reflects spec descriptions; does not imply all methods ran |
| **GraphQL import/introspection** | Authorized schema/endpoint | Testable types and operations | Schema does not capture authorization/business preconditions |
| **Automated API/integration tests via proxy** | Requests from test suite | Endpoints, roles, and states exercised by tests | Coverage limited by test suite; data may be incomplete |
| **Passive scan on traffic** | Observed requests/responses | Headers, cookies, data exposed in traffic | Does not actively discover or test all operations |
| **Active scan** | Selected valid endpoints | Deeply checks certain vuln classes via test requests | Can mutate state; run strictly per authorization and exclusions |

**Key takeaway:** an **API import** can populate the Sites tree or teach the scanner how to call operations, yet **does not prove operations were executed or security-tested**. Separate "declared" definitions from observed requests/responses.

### 4.2. MPAs and SPAs Create Different Gaps

In **Multi-Page Applications (MPAs)**, the server returns fresh HTML on navigation; Traditional Spider more easily finds links and form actions.

In **SPAs**, the server typically returns one shell HTML page while JavaScript issues **fetch/XHR**, uses client-side routing, and loads components only after user interaction. Traditional Spider may see very few URLs, whereas browser/AJAX Spider or manual tests uncover many APIs.

In **hybrid SSR/hydration** apps, some links appear in server HTML while others appear only after JS runs. Never commit to a single crawler when the real architecture combines multiple models.

### 4.3. Reasons a Crawler Misses Endpoints

- Endpoint never appears in links, forms, sitemaps, or visited routes.
- API is triggered only on **click, scroll, form input, tab switch, or feature flag**.
- Unauthenticated or low-privilege account; API returns **401/403**.
- Expired CSRF tokens, nonces, or sessions; crawler cannot replay the flow.
- Endpoint requires business state (draft order, non-empty cart, verified account).
- Rate limiting, CAPTCHAs, WAFs, or timeouts halt discovery.
- **Robot policies**, exclusions/scope, or crawler depth/duration caps skip URLs.
- Crawler skips POST/PATCH/DELETE as unsafe for automatic request generation.
- GraphQL/WebSocket/gRPC lacks per-operation URLs.
- Requests originate from service workers, cache, browser features, or hard-to-observe async code.
- API sits on a different host/port, unseen by proxy, or authorized yet omitted from Context.
- OpenAPI mismatches the deployed build; crawler sees different path names.

**A missing endpoint is normally a prompt to investigate coverage, not automatic proof of a vulnerability.**

## 5. Safety Boundaries Before Reconciliation

Discovery tools can generate significant request volume. Therefore, even when the lesson's main focus is data analysis, define **scope** before running crawlers or expanding discovery.

Simulated environment example:

- **Allowed:** HTTPS to **shop.staging.example.test** and **api.staging.example.test** along approved paths.
- **Disallowed:** production **shop.example.test**, IdP domain **login.vendor.test** without scan approval, real payment services, and unlisted hosts.
- **Never execute automatically:** payments, email sending, account deletion, bulk data deletion, large data exports.
- **Use strictly:** test accounts and synthetic data, rate/time caps, data recovery plans.

All **.test** hosts in this lesson are illustrative names for simulation, not real targets to scan.

### 5.1. Context, Scope, and Protected Mode

In **OWASP ZAP**:

1. Create a **Context** for the staging app listing included URLs.
2. Add exclusions for prohibited endpoints or actions.
3. Add the Context to **Scope**; creating a Context alone does not put it in scope.
4. Use **Protected Mode** to restrict potentially dangerous ZAP actions strictly to Scope.
5. Verify every redirect and new request; never expand to unauthorized domains.
6. Pair with **egress policies** in the execution environment when strict out-of-scope traffic blocking is required.

**Having a URL in History/Sites does not mean it is authorized for scanning.** A browser may load CDNs or IdPs through the proxy even though those hosts are outside Context. Never blindly add them to the allowlist.

### 5.2. Mind Methods and Impact

An inventory may contain **POST /api/v1/orders**, **PATCH /api/v1/orders/{id}**, and **DELETE** endpoints. Yet an initial crawler task might only permit **GET/HEAD discovery**. Automatically attempting every operation creates side effects or mutates data.

Tag each operation as **auto-discovery**, **manual-test**, **requires-reset**, or **excluded**. Never let coverage percentages pressure a scanner into executing unapproved actions.

## 6. Normalizing Endpoints Before Matching

If you compare inventory entry **GET /api/v1/orders/{id}** against History **GET /api/v1/orders/2001?page=2**, literal string matching reports "no match". Conversely, substring matching on **orders** can mistakenly merge **/api/v1/orders/search**, **/api/v1/orders/{id}**, and **/api/v2/orders/{id}**.

Build a **structured operation key**, typically:

~~~text
(environment, scheme, host, effective_port, method, route_template)
~~~

After matching a route, store separately:

~~~text
role / auth_context / tenant / state / status_code / content_type / observed_at
~~~

### 6.1. Normalization Rules to Apply

| Component | How to Handle | What Not to Do |
|---|---|---|
| **Scheme** | Keep http/https separate | Merge HTTP and HTTPS if permissions forbid |
| **Hostname** | Parse URL and match host exactly; normalize DNS case | Substring check like "example.test" |
| **Port** | Normalize default ports per scheme when appropriate | Collapse unusual ports into 443 |
| **Method** | Canonicalize to GET/POST/... | Merge GET with POST, PATCH, DELETE |
| **Path** | Match route templates respecting segment boundaries | Overly broad regexes or stripping all numbers |
| **Query** | Ignore when identifying REST routes if appropriate, **yet retain for input-variant analysis** | Strip queries and claim all behavior was tested |
| **Fragment** | Not sent in server HTTP requests; SPA routers may use it | Treat every fragment as a REST endpoint |
| **Trailing slash** | Keep separate unless evidence shows router treats identically | Auto-merge and mask redirects/404s |
| **Path case** | Preserve by default | Lowercase paths when backend is case-sensitive |
| **Percent-encoding** | Keep raw and decoded views; decide per actual parser/router | Multi-decode and mis-match routes |
| **Version/base path** | Keep `/v1`, `/v2`, and gateway prefixes separate | Strip versions to artificially boost coverage |

**Never turn normalization into a scope bypass.** Lookalike URLs or hosts with userinfo must be rejected by the URL parser before reconciliation rather than folded into similar routes.

### 6.2. Segment-Aware Route Template Matching

A route **/api/v1/orders/{orderId}** can match:

- **/api/v1/orders/2001**
- **/api/v1/orders/ABC-42**

Yet should not match:

- **/api/v1/orders** (missing ID).
- **/api/v1/orders/2001/items** (extra segment).
- **/api/v2/orders/2001** (different version).
- **/api/v1/orders/search** if the backend actually defines a static route **/api/v1/orders/search** with higher priority.

When multiple templates match one path—such as **/orders/{id}** and **/orders/search**—**prioritize concrete static routes** per actual router behavior, or mark **AMBIGUOUS** for service owner verification. Never assume every slash-free segment is a dynamic ID.

### 6.3. Distinguishing Routes, Operations, and Business Functions

One technical endpoint can serve multiple behaviors:

- **GET /orders/{id}** returns different data by role and owner.
- **POST /graphql** multiplexes dozens of operations with distinct permissions.
- **PATCH /orders/{id}** updates different fields depending on payload and state.
- **GET /reports** may support multiple modes/formats via query parameters.

**Matching a route is only step one**—it does not mean all roles, inputs, and business branches were tested.

## 7. End-to-End Example: Reconciling Ten Operations

Suppose the team confirmed the inventory below. All data is simulated for staging; never send requests outside approved environments.

### 7.1. Reference Inventory

| ID | Method | Host | Route/Operation | Required Role/State | Policy |
|---|---|---|---|---|---|
| I01 | GET | shop.staging.example.test | / | Anonymous | Auto-discovery |
| I02 | GET | shop.staging.example.test | /products | Anonymous | Auto-discovery |
| I03 | GET | api.staging.example.test | /api/v1/me | Reader | Auto-discovery |
| I04 | GET | api.staging.example.test | /api/v1/orders | Reader | Auto-discovery |
| I05 | GET | api.staging.example.test | /api/v1/orders/{orderId} | Owner | Auto-discovery with test data |
| I06 | POST | api.staging.example.test | /api/v1/orders | Reader, valid cart | Manual/integration test |
| I07 | PATCH | api.staging.example.test | /api/v1/orders/{orderId} | Owner, draft order | Manual/integration test |
| I08 | GET | api.staging.example.test | /api/v1/admin/reports | Admin | Role-based auto-discovery |
| I09 | GET | api.staging.example.test | /api/v1/reports/export | Admin | **Excluded** from automated scan |
| I10 | POST | api.staging.example.test | /graphql, operation GetStock | Reader | Controlled API/GraphQL test |

**Note on I09:** the operation is in the inventory yet **excluded from automated scanning** by the system owner. Do not place I09 in the "eligible for automated testing" denominator and demand the crawler visit it.

**Note on I06/I07:** these belong in **approved integration testing** scope once resettable data is prepared; Traditional Spider failing to emit POST/PATCH on its own should not be treated as a crawler failure.

### 7.2. Traffic Recorded from a Crawler/Browser Run with a Reader Account

| ID | Actual Method / URL | Response | Notes |
|---|---|---|---|
| O01 | GET shop.staging.example.test/ | 200 | Home page |
| O02 | GET shop.staging.example.test/products?sort=recent | 200 | Query variant, same products route |
| O03 | GET api.staging.example.test/api/v1/me | 200 | Logged-in reader |
| O04 | GET api.staging.example.test/api/v1/orders?page=1 | 200 | List page |
| O05 | GET api.staging.example.test/api/v1/orders/2001 | 200 | Synthetic order owned by reader |
| O06 | GET api.staging.example.test/api/v1/admin/reports | 403 | Reader lacks admin privilege |
| O07 | GET api.staging.example.test/api/v1/debug/ping | 200 | Missing from current inventory |

Requests O01–O07 are **simulated observed traffic**, not output from a real ZAP run. I06, I07, I09, and I10 did not appear in this crawl.

### 7.3. Matching and Classification

| Inventory ID | Reconciliation Status | Interpretation |
|---|---|---|
| I01 | **MATCHED** | O01 matches exact GET / |
| I02 | **MATCHED** | O02 matches GET /products after separating query |
| I03 | **MATCHED** | O03 matches GET /api/v1/me as reader |
| I04 | **MATCHED** | O04 matches GET /api/v1/orders |
| I05 | **MATCHED** | O05 matches dynamic route `/orders/{orderId}` |
| I06 | **INVENTORY-ONLY** | Order-creation POST not yet executed; needs approved test |
| I07 | **INVENTORY-ONLY** | PATCH requires draft state and resettable data |
| I08 | **MATCHED, ROLE GAP** | O06 returned 403 as reader; admin behavior untested |
| I09 | **EXCLUDED BY POLICY** | Intentionally omitted in this scan run |
| I10 | **INVENTORY-ONLY, API OPERATION GAP** | GraphQL GetStock not yet tested |
| O07 | **OBSERVED-ONLY** | Undocumented debug endpoint; confirm owner/scope |

Total inventoried operations: **10**. Of those, **1 operation is excluded**, leaving **9 operations in scope for the approved testing program** (using appropriate methods for each). **6/9 operations were observed** at the route+method level in the sample data, roughly **66.7% discovery coverage** over this set.

**Yet never report "6/9 operations were security-tested".** I08 returned 403 with an unprivileged role, and I06/I07/I10 lacked appropriate tests. Among the 6 observed operations, 5 received expected reader/anonymous flow responses, yet even those five **do not necessarily have security assertions**. Track separate metrics.

### 7.4. Conclusions from the Reconciliation Table

- **Unmatched does not mean application bug:** I06/I07 simply show create/edit order tests have not yet run.
- **Matched does not mean authorization verified:** I08 was called only by reader; test with an admin test user if authorized.
- **New endpoint signals drift:** O07 may be a leftover debug route, missing spec entry, or wrong environment export. Confirm with the service owner before classifying as a vulnerability.
- **Exclusions are not coverage gaps to "fix" by scanning:** I09 is excluded by policy and must be reported separately.
- **Good coverage ties to security requirements:** each operation must document which tests check authn, authz, validation, injection, or configuration, along with evidence.

## 8. Discrepancy Categories and Appropriate Actions

### 8.1. Inventory-Only: Present in Inventory, Absent in Traffic

**Possible causes:**

- Crawler never triggered the page or action.
- Requires login, different role, tenant, or state.
- Operation unsafe for automated spider invocation.
- API spec out of sync with deployment.
- Route excluded from Context/scope or blocked by gateway.
- Endpoint deprecated or behind a feature flag.

**Actions:**

1. Verify whether the endpoint is deployed in current staging/commit.
2. Check required role/state.
3. Distinguish **testable** vs. **excluded**.
4. If testable, pick supplementary techniques: manual browsing, API import, browser automation, integration tests with resettable data.
5. If undeployed, update the inventory with reason/version.
6. If lacking authorization, log a **coverage gap**—never force requests just to pad numbers.

### 8.2. Observed-Only: Present in Traffic, Absent in Inventory

**Possible causes:**

- Spec omits a newly added route.
- Frontend invokes an undocumented internal API.
- Debug/health endpoint left enabled.
- Gateway rewrite makes observed path differ from origin route.
- Path belongs to another service or out-of-scope host.
- Browser loaded CDN/IdP/analytics rather than an application endpoint.
- Crawler observed an error/redirect to a route outside the approved surface.

**Actions:** record request metadata and provenance, check gateway/source, identify owner and scope, then decide whether to add to inventory, adjust normalization, or keep **out-of-scope**. **Never auto-active-scan** an unknown endpoint solely because it returned 200.

### 8.3. Matched Yet Wrong Role/State

A crawler may hit **GET /admin/reports** as reader and get **403**. Technically the route was observed; from a security standpoint, **admin behavior remains untested**, and even unauthorized-denial behavior may not be thoroughly verified.

Record:

- Was **status=403** from a valid session or an expired token?
- Which roles does this endpoint require?
- Is there an authorized **valid admin** test?
- Is there a **reader denied** test confirming no data leaks?
- Are there tenant/object-level constraints?

**Never turn 403 into "endpoint does not exist", and never treat one 403 call as proof that all authorization is sound.**

### 8.4. Ambiguous: Multiple Routes Could Match

Suppose the inventory has:

- **GET /api/v1/orders/{orderId}**
- **GET /api/v1/orders/search**

History contains **GET /api/v1/orders/search**. If a matcher turns any segment into a placeholder, it may misattribute the request to **{orderId}**.

Prioritize **concrete static routes** per actual router behavior, or emit **AMBIGUOUS** and require verification. An uncertain matcher must never silently pick a winner just to improve metrics.

### 8.5. Out-of-Scope

A link or redirect to production **shop.example.test** must never enter staging scans just to boost coverage. Record **out-of-scope observed/blocked** if boundary enforcement needs evidence, rather than counting it as a missing endpoint in the authorized testing program.

## 9. Hands-On Offline Reconciliation Without Sending Network Requests

To test inventory-to-traffic matching logic, run an **offline** program against synthetic data or sanitized artifacts. Its purpose is demonstrating matching algorithms and classification, **never sending automated HTTP requests**.

### 9.1. Matcher Principles

A clean matcher should:

1. Parse URLs with a standard library rather than substring checks.
2. Accept only scheme/host/port confirmed within comparison scope.
3. Keep methods separate; never convert POST to GET.
4. Separate queries from paths to identify REST routes while preserving queries in evidence.
5. Match route templates segment by segment.
6. If one request matches **multiple** templates, emit **AMBIGUOUS** instead of guessing.
7. Attach response metadata, role, test ID, traffic source, and observation status.
8. Never equate MATCHED with security test PASS.

### 9.2. Illustrative Python Code with Synthetic Data

~~~python
import re
from urllib.parse import urlsplit

# Synthetic inventory records: approved data only.
inventory = [
    ("GET", "shop.staging.example.test", "/products"),
    ("GET", "api.staging.example.test", "/api/v1/orders"),
    ("GET", "api.staging.example.test", "/api/v1/orders/{orderId}"),
    ("POST", "api.staging.example.test", "/api/v1/orders"),
]

# Synthetic traffic, containing no sessions/cookies/tokens.
observed = [
    ("GET", "https://shop.staging.example.test/products?sort=recent"),
    ("GET", "https://api.staging.example.test/api/v1/orders?page=1"),
    ("GET", "https://api.staging.example.test/api/v1/orders/2001"),
    ("GET", "https://api.staging.example.test/api/v1/debug/ping"),
]

allowed_hosts = {
    "shop.staging.example.test",
    "api.staging.example.test",
}

def template_to_regex(template):
    # Do not blindly turn every string into a dynamic ID.
    segments = template.split("/")
    result = []
    for segment in segments:
        if re.fullmatch(r"\{[A-Za-z][A-Za-z0-9_]*\}", segment):
            result.append(r"[^/]+")
        else:
            result.append(re.escape(segment))
    return re.compile("^" + "/".join(result) + "$")

def parse_observed(method, raw_url):
    try:
        url = urlsplit(raw_url)
        port = url.port
    except ValueError:
        return None

    # Example accepts only HTTPS, specific test hosts, and port 443.
    if (url.scheme.lower() != "https"
            or (url.hostname or "").lower() not in allowed_hosts
            or port not in (None, 443)
            or url.username is not None
            or url.password is not None):
        return None

    return (
        method.upper(),
        url.hostname.lower(),
        url.path or "/",
        url.query,
    )

found = set()

for method, raw_url in observed:
    parsed = parse_observed(method, raw_url)
    if parsed is None:
        print("OUT_OF_SCOPE_OR_INVALID:", method, raw_url)
        continue

    actual_method, host, path, query = parsed
    matches = []
    for index, (expected_method, expected_host, template) in enumerate(inventory):
        if (actual_method == expected_method
                and host == expected_host
                and template_to_regex(template).fullmatch(path)):
            matches.append(index)

    if len(matches) == 1:
        found.add(matches[0])
        print("MATCHED:", raw_url, "=>", inventory[matches[0]])
    elif len(matches) > 1:
        print("AMBIGUOUS:", raw_url, matches)
    else:
        print("OBSERVED_ONLY:", method, raw_url)

for index, endpoint in enumerate(inventory):
    if index not in found:
        print("INVENTORY_ONLY:", endpoint)
~~~

**Expected output:** requests to `/products`, `/orders`, and `/orders/2001` match three GET operations; `GET /api/v1/debug/ping` is `OBSERVED_ONLY`; `POST /api/v1/orders` is `INVENTORY_ONLY`.

**Intentional script limitations:**

- Handles only REST routes; unaware of **GraphQL operationName**, WebSocket message types, or preconditions.
- Lacks static-route precedence, version aliases, gateway rewrites, or trailing-slash equivalence rules. Those must be added based on the real router.
- Matches exact hostnames without DNS/IP checks because it **makes no network requests**.
- Does not check roles, authorization, content-type, side effects, or test assertions.
- Does not decode complex URL percent-encoding; keeps raw paths to avoid false matches from forced decoding.
- Counts each operation once regardless of log entry count.

Use this script to **learn reconciliation**, not as an access-blocking policy engine or comprehensive security verification tool.

## 10. How to Record Crawler Results from ZAP

### 10.1. Preparing Provenance Evidence

For reliable comparison, store metadata for each discovery run:

| Information | Why Needed |
|---|---|
| **build/commit** | Know which version was tested |
| **environment/host** | Avoid mixing staging and production |
| **ZAP version + add-ons** | Spider/API import behavior may change |
| **Context/Scope and exclusions** | Explain endpoints disallowed from discovery |
| **crawler type** | Traditional Spider, AJAX Spider, manual browser, API import |
| **seed URLs / API spec version** | Know where the crawler started |
| **auth identity/role** | Explain 401/403 and unseen admin pages |
| **run time/depth/duration** | Explain discovery bounds |
| **HTTP History / request evidence** | Separate "known" URLs from actually sent requests |
| **errors/timeouts** | Assess reliability and incomplete states |
| **coverage assertions** | Whether outcomes were checked or traffic merely seen |

### 10.2. Controlled Manual Workflow

1. Prepare staging, test accounts, and the approved endpoint inventory.
2. Declare the **Context** with exact hosts/paths; verify **Scope**, mode, and exclusions.
3. Visit seed URLs with a test browser through ZAP to record a baseline.
4. Run **Traditional Spider** within authorized limits to collect HTML links.
5. For SPA/hybrid apps, use **AJAX Spider** or scripted browser actions to trigger dynamic APIs.
6. Import owner-provided **OpenAPI/GraphQL schemas** when reconciling unlinked operations.
7. Run separate scenarios for different test roles and preserve role in evidence.
8. Extract real requests/responses from **History** or equivalent artifacts; keep "imported" separate from "observed".
9. Save a secret-sanitized dataset for offline matching.
10. Classify discrepancies and plan follow-up tests without launching unauthorized active scans.

**Avoid using URL counts in the Sites tree as the sole metric.** The tree may include imported, redirected, or static-asset URLs where neither execution nor security checking occurred.

### 10.3. What Does API Import Help With—and What Does It Not?

OpenAPI import is particularly useful when:

- The API has many **POST/PUT/PATCH/DELETE** operations that an HTML crawler should not call blindly.
- The backend has routes unlinked from the frontend.
- Request, response, and method schemas are needed to design tests.
- You want tighter reconciliation between API contracts and real requests.

However, **never assume** that after importing, the scanner successfully called an endpoint. APIs may require auth, valid payloads, existing data, or specific role permissions. Spec-imported entries are **inventory/discovery evidence**; counting as **observed/exercised** requires real requests and outcomes.

## 11. From Discovery Coverage to Security Coverage

A simple metric for operations authorized for testing:

\[
C_{\text{observed}} = \frac{|\text{eligible inventory operations with at least one matching request}|}{|\text{eligible inventory operations}|}
\]

In the Section 7 example, the denominator is **9** and numerator is **6**, since operation I09 is excluded from automated scanning. The result **6/9 ≈ 66.7%** is an **operation-level observation ratio**, **not a 66.7% security rating**.

Additional metrics are needed:

| Metric | Interpretation | Why Keep Separate? |
|---|---|---|
| **Route/operation discovery** | Request or URL operation matches inventory | Does not measure assertions |
| **Method coverage** | Which GET/POST/PATCH/DELETE methods ran | Never collapse methods sharing a path |
| **Authenticated coverage** | Did operations run with appropriate accounts? | 401/403 differs from valid access |
| **Role/tenant coverage** | Were required roles and tenants tested? | BOLA/BFLA flaws can be role-dependent |
| **State/branch coverage** | Were business states triggered? | Many endpoints need preconditions |
| **Security assertion coverage** | Did authorization, validation, injection checks run? | Raw traffic does not verify security |
| **Out-of-scope/excluded count** | Operations disallowed from testing | Never force scanners onto prohibited functions |
| **Observed-only count** | Live endpoints absent from inventory | Drift signal needing investigation |
| **Crawler errors/incomplete** | Timeouts, auth failures, parser errors | Prevents reporting PASS when tools fail |

### 11.1. Security-Aware Matrix Example

| Operation | Role | State | Observed? | Assertion | Result |
|---|---|---|---|---|---|
| GET /api/v1/orders/{id} | Owner | A's order | Yes | A reads A's order properly | PASS for this case |
| GET /api/v1/orders/{id} | Reader A | B's order | Not yet | A cannot read B's data | **GAP** |
| GET /api/v1/admin/reports | Reader | N/A | Yes, 403 | Verify access denial | Initial evidence |
| GET /api/v1/admin/reports | Admin | Admin test account | Not yet | Admin reads authorized data | **GAP** |
| PATCH /api/v1/orders/{id} | Owner | Draft order | Not yet | Valid update succeeds and bad input rejected | **GAP** |
| GET /api/v1/reports/export | Admin | Unauthorized for automation | No | Not executed | **OUT OF SCOPE** |

**"Initial evidence" is not equivalent to "all branches checked".** When describing coverage, state clearly **which test assertions ran** and **which conditions remain missing**.

### 11.2. Post-Reconciliation Statuses

Recommended distinctions:

- **COVERED/VALIDATED:** operation has suitable scenarios and passing assertions.
- **DISCOVERED_ONLY:** request/URL seen, yet necessary tests are missing.
- **AUTH_GAP:** only 401/403 or wrong role observed; valid flow unassessed.
- **STATE_GAP:** missing data/preconditions.
- **INVENTORY_GAP:** operation in inventory yet absent from traffic.
- **DRIFT_OBSERVED_ONLY:** traffic observed yet unknown to inventory.
- **EXCLUDED/OUT_OF_SCOPE:** intentionally untested per authorization; not a scan error.
- **INCOMPLETE:** tool failure or insufficient verification preconditions.
- **FINDING_CONFIRMED:** actual test proved a security requirement violation; distinct from a coverage gap.

## 12. Reconciling Across Multiple Roles, Tenants, and States

### 12.1. Authenticated Crawling Is More Than "Login Succeeded"

A crawler may store a **reader** cookie and see only reader UI. Admin pages not appearing in that session reflect intended design, not evidence of absence in the backend.

To measure meaningful coverage:

1. Identify **test-permitted roles** and matching synthetic accounts.
2. Give each role an isolated browser session and test dataset.
3. Check `/api/me` or equivalent to confirm actual role; never trust profile label names alone.
4. Track test cases per role and tenant.
5. For cross-access A/B checks, use pre-seeded, approved synthetic resources.
6. When lacking admin privileges or auth devices, mark **AUTH_GAP**; never borrow real tokens from other environments.

### 12.2. Workflow State Changes the Effective Surface

Some APIs appear only after a sequence of actions:

~~~mermaid
flowchart LR
    A["Log in with test account"] --> B["Create synthetic cart"]
    B --> C["Add test product"]
    C --> D["Create draft order"]
    D --> E["PATCH draft order"]
    E --> F["Read updated order"]
~~~

If the crawler cannot create a draft order, it has no valid ID for **PATCH /orders/{id}**. Never feed random IDs and count **404** responses as covering order updates.

Separate two testing layers:

- **Discovery:** confirm operations exist in inventory or appeared.
- **Workflow execution/security:** create valid states, invoke allowed operations, and verify assertions.

Create/modify operations require synthetic data, side-effect caps, idempotency, or reset mechanisms; **do not expect Traditional Spider to perform multi-step business workflows itself**.

### 12.3. Role of Data Fixtures

To uncover authorization or input validation flaws, inventories should reference **fixtures**:

| Fixture | Owner | Role | Purpose |
|---|---|---|---|
| order-A1 | test-user-A | reader/owner | A reads A's resource |
| order-B1 | test-user-B | reader/owner | A denied reading B's resource |
| order-DRAFT | test-user-A | owner | PATCH in draft state |
| report-ADMIN | test-admin | admin | Authorized GET report |
| missing-order | none | reader | 404/not found |

Manage real test-environment IDs cleanly; never place real customer info into artifacts.

## 13. Reading 401, 403, 404, Redirects, and Duplicate Requests

### 13.1. HTTP Status Codes Are Signals, Not Security Verdicts

| Result | Possible Meanings | Further Checks Needed |
|---|---|---|
| **200** | Endpoint processed a request successfully | Right role/owner? Body leaks unintended data? |
| **201/204** | Created or processed successfully | Actual side effects and permissions checked? |
| **301/302/307/308** | Redirect | Destination in scope? Followed or halted? |
| **400/422** | Malformed or invalid request | Parser or validator? Any side-effect sink prior to error? |
| **401** | Unauthenticated or invalid session | Session expired or endpoint requires login? |
| **403** | Denied by a condition | Right role? Explicit authorization assertion? |
| **404** | Not found or resource hidden | Route missing or hidden for authorization? |
| **405** | Method unsupported | Route exists yet inventory method is wrong? |
| **429** | Rate limited | Crawler hit cap; reduce load |
| **5xx** | App/infrastructure error | Never automatically a vuln; inspect logs and reproduce safely |

### 13.2. 404 Is Not Absolute Proof of a Wrong Inventory

A backend may return 404 for another user's resource to avoid disclosing its existence. If `/orders/9999` returns 404, it may simply be a non-existent ID rather than proving **GET /orders/{id}** is undeployed.

To verify an endpoint, use an **existing fixture ID and valid role**. When an unprivileged request returns 404, annotate the auth context rather than deleting the route from the inventory.

### 13.3. 405 May Signal a Method Mismatch

If the inventory lists **POST /orders** while the crawler sees only **GET /orders** returning 405, never collapse those two operations into one. Reconcile exact route and method, then verify the API contract against runtime.

### 13.4. Duplicate Requests Do Not Increase Covered Operations

Suppose the crawler sends **GET /products** ten times with different queries. Those may be ten useful input cases, yet for **operation discovery** they still count as **one operation**. Record query variants separately for test coverage without inflating discovered route counts.

## 14. Reconciling and Detecting SPA/GraphQL/WebSocket-Specific Drift

### 14.1. SPA: Browser URLs and APIs Are Separate Inventories

In an SPA, a frontend path like **/orders/2001** may be purely a **client-side route**; the server returns the same HTML shell while the real API is **GET /api/v1/orders/2001**. Thus:

- The **UI route** inventory tracks screens and navigation states.
- The **API operation** inventory tracks backend-handled methods/paths.
- Reconciliation files can store **UI action → API operation** links without merging the two endpoint types into one.

If AJAX Spider sees **/orders/2001** in the browser, it may not have triggered the API request if the SPA used cache or preloaded state. Cross-check **Network/History** to confirm actual HTTP requests.

### 14.2. GraphQL: One Path Does Not Represent Every Operation

Suppose the inventory lists:

~~~text
POST /graphql
  query GetStock
  query GetOrder
  mutation CreateOrder
  mutation CancelOrder
~~~

The crawler observes one **POST /graphql** request with **operationName=GetStock**. Matching solely on method+path falsely claims the entire GraphQL endpoint was "checked". When evaluating coverage:

- Split by **operationName/type** where available.
- For unnamed operations, identify from the parsed query document rather than raw string matching.
- Record roles, variable schemas, states, and authorization.
- Never execute side-effect mutations solely to boost coverage.

**GraphQL introspection/schema import** only lists potentially existing operations; it does not prove resolvers ran with proper data and roles.

### 14.3. WebSockets and Asynchronous Messages

A **GET /ws** handshake or equivalent connection can permit many message types:

~~~text
subscribe:orders
read:order
update:order
admin:statistics
~~~

Observing only the handshake does not prove **update:order** or **admin:statistics** permissions were tested. If WebSockets are in DAST scope, the inventory must separate **message types/actions**, roles/states, and independent checks. Many HTML crawlers neither generate nor decode these frames completely.

## 15. Handling Discrepancies Without Creating False Positives

### 15.1. "Missing Endpoint" Is a Discovery Diagnosis, Not a Security Finding

Suppose **POST /api/v1/orders** appears in OpenAPI yet not in History. Possible explanations:

- Crawler intentionally skipped mutations.
- No valid cart existed.
- Account lacked permission.
- API spec is outdated.
- Route is undeployed.
- Scope was misconfigured.

Determine the cause before assigning a **security severity**. Never emit "SQL injection" or "Broken Access Control" alerts merely because an endpoint was not discovered.

### 15.2. An "Observed-Only Endpoint" Is Not Automatically a Vulnerability

An endpoint **/api/v1/debug/ping** returning 200 could be:

- A legitimate health/debug endpoint missing from the spec.
- An endpoint returning harmless staging-only data.
- A debug route accidentally left in the build.
- An endpoint owned by another service behind the gateway.
- Evidence from browser tests rather than a targeted scanner probe.

Security assessment requires a **threat model** and actual response inspection. Report initially as **inventory drift**, escalating to a security finding only after confirming improper access, data leakage, misconfiguration, or impact.

### 15.3. Triage Classification Matrix

| Observation | Appropriate Initial Label | When Does It Become a Finding? |
|---|---|---|
| Endpoint in spec, unseen by crawler | INVENTORY_ONLY / COVERAGE_GAP | Only when targeted tests uncover a violation |
| GET to admin route returns 403 for reader | MATCHED + AUTH_GAP | When valid-role behavior or denial check violates requirements |
| Unknown route returns 200 | OBSERVED_ONLY / INVENTORY_DRIFT | When response/permissions or functionality have a verified issue |
| PATCH without valid fixture returns 404 | STATE_GAP | Only after testing in the right state produces wrong behavior |
| Route matches multiple templates | AMBIGUOUS | Fix mapping first |
| Redirect goes out of scope | OUT_OF_SCOPE / BLOCKED | Can review open redirect on authorized host without following external target |
| Endpoint skipped because excluded | EXCLUDED | Not a defect needing automated scanning |
| SAST finding on route unseen by crawler | SAST_FINDING + DAST_GAP | Needs code review and authorized testing, never dismiss SAST |

## 16. Actionable Reconciliation Reporting for Dev and Security Teams

A good report answers **which operations are missing**, **why**, **who owns them**, and **what actions are permitted**, rather than dumping two long URL lists.

### 16.1. Suggested Report Structure

~~~text
reconciliation_run:
  environment: staging
  build: commit-hash-placeholder
  inventory_source: openapi + verified routes
  scanner: ZAP + manual browser
  scope: approved hosts, methods and excluded operations
  observed_operations: 6
  eligible_operations: 9
  excluded_operations: 1
  inventory_only_operations: 3
  observed_only_operations: 1
  authorization_gaps: 1
  warning: operation discovery is not security-validation coverage
~~~

This is an **illustrative report for the Section 7 dataset**, not real tool output. In production pipelines, attach config versions, timestamps, roles, route details, and evidence IDs.

### 16.2. Per-Operation Report Row

| Field | Example |
|---|---|
| **operation_key** | GET api.staging.example.test /api/v1/orders/{orderId} |
| **inventory_source** | OpenAPI + controller source |
| **observed_evidence** | O05 / request-ID / timestamp |
| **auth_context** | reader A, owner of order 2001 |
| **match_status** | MATCHED |
| **security_assertions** | A reads A's order |
| **missing_assertions** | A cannot view B's order |
| **risk_if_missing** | BOLA may go undetected |
| **next_action** | Design A/B test on synthetic data |
| **owner** | Orders Team |
| **policy** | Read-only test allowed |

### 16.3. "Done" Criteria for Closing a Coverage Gap

A missing-endpoint issue should only close when one of these documented conditions holds:

1. **Authorized test executed** with appropriate auth/state/role and assertions stored.
2. **Confirmed undeployed** in target build/environment and inventory updated.
3. **Confirmed out-of-scope/excluded** per approved documentation.
4. **Time-bound accepted coverage gap** logged with owner and follow-up plan.
5. **Mapping fixed**, proving an earlier request actually matched the right operation.

Never close with "unsupported by scanner" without documenting an **alternative verification method or remaining scope gap**.

## 17. Integrating Endpoint Reconciliation into CI/CD

A DevSecOps pipeline can pair a version-controlled inventory with DAST observation artifacts to detect **coverage regressions** after changes.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build + unit/integration tests"]
    B --> C["SAST Semgrep / CodeQL"]
    C --> D["Deploy isolated staging"]
    D --> E["Load build-matched inventory + scope"]
    E --> F["ZAP Traditional/AJAX/API import + browser tests"]
    F --> G["Collect real request evidence by role"]
    G --> H["Normalize & reconcile offline"]
    H --> I{"New mismatch or coverage gap?"}
    I -- "Yes" --> J["Owner, policy, and root-cause review"]
    J --> K["Add tests / update inventory / log exception"]
    I -- "No" --> L["Triage findings and store report"]
    K --> L
    L --> M["Release quality gate"]
~~~

### 17.1. Never Use a Single Coverage Number as the Sole Gate

A better gate checks:

- Whether an **inventory matching the build version** exists.
- Whether the crawler/DAST job **completed cleanly** without timeouts or auth failures.
- Whether any **unauthorized out-of-scope active requests** occurred.
- Whether **critical operations** have required role/state test assertions.
- Whether **new undocumented operations** appeared or legacy routes vanished unexpectedly.
- Whether **new coverage gaps** lack owners/plans.
- Whether critical SAST/DAST findings were triaged and resolved per policy.

For example, **never** mandate 100% crawler coverage across all systems, since many write or admin operations **must not be auto-discovered** by spiders. Set targets over the **testing-eligible set** per method, and isolate operations needing manual/integration tests.

### 17.2. Distinguishing Pipeline Statuses

| Status | Meaning | Action |
|---|---|---|
| **PASS** | Job and target assertions passed within approved scope | Store artifacts |
| **FAIL** | Verified security test failed or policy violated | Fix code/config, re-test |
| **INCOMPLETE** | Scanner incomplete, broken auth/state, or missing data | Never treat as PASS |
| **COVERAGE_GAP** | Some operations/roles/states untested | Prioritize review and owner |
| **INVENTORY_DRIFT** | Reality differs from contract/source | Verify and update the right source |
| **EXCLUDED** | Disallowed from automated testing | Keep exclusion, never run out of bounds |
| **ACCEPTED_EXCEPTION** | Approved, time-bound exception | Track next review date |

**Minimum artifacts to retain:** commit, environment, inventory version, spec/source, scope, scanner version, secret-free auth contexts, crawler type, timestamps, operation stats, mismatch list, evidence IDs, role/test assertions, and triage status.

### 17.3. Role of Semgrep and CodeQL

SAST supplements discovery with:

- Routes declared in controllers/routers.
- Backend endpoints containing injection sources/sinks or missing permission checks.
- HTTP clients making requests to external services.
- Code changes adding new operations before OpenAPI is updated.
- Taint paths between inputs and sinks for designing runtime tests.

However, Semgrep or CodeQL **cannot confirm a route is deployed**, and a crawler missing a route **does not prove an SAST finding is a false positive**. When sources disagree, check version, host, feature flags, build, roles, and endpoint mappings.

## 18. Hands-On Exercise: Reading Reconciliation Tables and Deciding Actions

### Exercise A — Route with Dynamic IDs

**Facts:** inventory has **GET /orders/{id}**; History has **GET /orders/2001**, **GET /orders/2002**, **GET /orders/2003**.

**Question:** were three endpoints discovered or one operation?

**Answer:** At the REST operation level, that is **one GET route template** with three data instances. Record three input/state samples separately, without summing them into three independent operations.

### Exercise B — Same Path, Different Method

**Facts:** inventory lists **POST /orders**, History contains only **GET /orders**.

**Question:** does POST count as covered by the crawler?

**Answer:** **No.** Method is part of the operation key. POST remains INVENTORY_ONLY or requires an authorized data-creation test scenario.

### Exercise C — Admin API Receives 403

**Facts:** inventory has **GET /admin/reports** for admin. Reader crawler hits this URL and receives 403.

**Question:** was the route observed? Can admin count as tested?

**Answer:** Route+method **was observed**, yet never executed as a valid admin. Record **MATCHED + AUTH_GAP**, and optionally add an assertion checking reader denial.

### Exercise D — Crawler Finds Undocumented Endpoint

**Facts:** O07 records **GET /api/v1/debug/ping** returning 200; OpenAPI omits it.

**Question:** is this guaranteed to be a vulnerability?

**Answer:** **Not yet.** Record **OBSERVED_ONLY / INVENTORY_DRIFT**, check owner, gateway, and endpoint purpose. Report a security finding only when inappropriate behavior/risk is verified.

### Exercise E — Crawler Does Not Send PATCH

**Facts:** **PATCH /orders/{id}** never appears. The app requires a draft order and the owner prohibits spiders from mutating data.

**Question:** should the spider blast IDs automatically to raise coverage?

**Answer:** **No.** Use a draft fixture and approved integration/manual tests; if lacking permission, mark coverage gap or excluded. Never use missing discovery as an excuse to scan out of bounds.

### Exercise F — Importing OpenAPI Grows the Sites Tree

**Facts:** after OpenAPI import, ZAP displays 40 more operations; History shows no new requests.

**Question:** did "operations exercised" increase?

**Answer:** **No.** Import expands inventory/discovered definitions, not proof operations were invoked or verified. Measure using real requests/responses and assertions.

### Exercise G — SPA Shows No APIs in Traditional Spider

**Facts:** initial HTML has only a root div and script bundle, whereas post-login browser tests show many API fetches.

**Question:** what should be added?

**Answer:** AJAX Spider/browser-based exploration, workflow-guided manual browsing, or API import/tests; still configure auth, context, scope, and measure real requests.

### Exercise H — GraphQL Sharing One Path

**Facts:** inventory has query `GetStock`, query `GetOrder`, mutation `CancelOrder`. History shows only `POST /graphql` calling `GetStock`.

**Question:** is coverage 1/1 endpoint or 1/3 operations?

**Answer:** Both counts serve different purposes. At the **HTTP path** level, one route was seen; at the **GraphQL operation** level, only **1/3** of the catalog was observed. Report metrics clearly and never run unapproved mutations.

### Exercise I — 404 with Non-Existent ID

**Facts:** crawler calls `GET /orders/999999` and gets 404.

**Question:** delete the endpoint from inventory as "non-existent"?

**Answer:** **No.** The ID may not exist or may be hidden by permissions. Use a valid fixture ID and appropriate role to verify route deployment.

### Exercise J — SAST Finding While DAST Misses the Route

**Facts:** CodeQL reports a request flow to an SQL query in a controller; the crawler has not discovered that controller route.

**Question:** can we conclude the CodeQL finding is wrong?

**Answer:** **Not yet.** Check build/deployment, controller mappings, auth/state, and route coverage. Missing DAST evidence is a testing gap, not proof of an SAST false positive.

## 19. Checklist for Endpoint Reconciliation Sessions

- [ ] Inventory records provenance, version, environment, owner, and deployment state.
- [ ] Each operation distinguishes scheme, host, port, method, and route template.
- [ ] APIs unlinked in UI, SPA routes, GraphQL, and WebSockets listed if in scope.
- [ ] Side-effect, manual-only, and excluded operations flagged.
- [ ] ZAP Context/Scope and egress policies match authorized boundaries.
- [ ] Crawler type, seed URLs, auth roles, run duration, and errors documented.
- [ ] Distinguishes **imported/discovered** endpoints from **observed/exercised** requests.
- [ ] URLs normalized via parser rather than substring matching.
- [ ] Methods and version/base paths matched without merging similar-looking URLs.
- [ ] Dynamic routes matched segment-wise; ambiguous cases flagged.
- [ ] Queries, content types, statuses, and auth contexts preserved in evidence for test coverage.
- [ ] Classified inventory-only, observed-only, excluded, ambiguous, and role/state gaps.
- [ ] 401/403/404/405 interpreted per request without prematurely assuming missing routes.
- [ ] Critical endpoints verified with authorized test accounts and fixtures.
- [ ] Authn/authz/validation assertions present or explicitly noted as unchecked.
- [ ] Crawlers prohibited from unapproved mutations, payments, or data deletion.
- [ ] Any new out-of-inventory endpoints routed through owner/scope confirmation before active testing.
- [ ] Excluded endpoints omitted from the automated-testing coverage denominator.
- [ ] Report includes version, evidence IDs, discrepancies, root causes, owners, and next actions.
- [ ] Pipeline distinguishes PASS, FAIL, INCOMPLETE, COVERAGE_GAP, and INVENTORY_DRIFT.

## References

- [OWASP ZAP — Documentation](https://www.zaproxy.org/docs/) — overview of proxy, spider, API import, scope, and DAST capabilities.
- [OWASP ZAP — Traditional Spider](https://www.zaproxy.org/docs/desktop/addons/spider/) — link discovery capabilities and execution limits.
- [OWASP ZAP — AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) — browser- and JavaScript-driven discovery.
- [OWASP ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — importing API definitions for operation discovery.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — structuring test jobs and reporting.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — planning web surface discovery and testing.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — methods, paths, schemas, operationIds, and security requirements.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — access-control, authentication risks, and priority API surfaces.
- [CodeQL Documentation](https://codeql.github.com/docs/) and [Semgrep Documentation](https://semgrep.dev/docs/) — supplementing DAST with source-code evidence and data-flow models.

**Key Takeaway:** an inventory tells you **which operations must be understood and governed**; a crawler tells you **what a tool actually discovered or observed in a given context**. Reconciliation must respect **method, host, route, role, state, and scope**; discrepancies must be classified as discovery gaps, documentation drift, missing authorization, intentional exclusions, or unverified conditions. **Never equate URL counts with security coverage**. Combine OpenAPI, source/SAST, ZAP, and runtime tests, and manage coverage gaps responsibly inside CI/CD.
