# Reconciling API Specifications, Live Traffic, and Untested Surfaces

## 1. The Problem: Docs, Traffic, and Scan Results Tell Three Different Stories

A team deploys an e-commerce API to staging. The OpenAPI spec lists six operations, the API gateway dashboard records five request patterns, while the OWASP ZAP report claims only four operations were checked with zero critical alerts. Upon reconciling, the team discovers:

- `POST /api/v1/orders` exists in OpenAPI yet has no test case because it creates orders and calls a simulated payment service.
- Traffic hits `GET /api/v2/products` in gateway logs, yet this operation appears nowhere in official documentation.
- `GET /api/v1/orders` was called by ZAP multiple times yet repeatedly returned `401` due to missing sessions; “saw a request” does not mean logic behind authentication was tested.
- An endpoint declared in OpenAPI was removed from the gateway, while the docs remained unchanged.
- An unknown path returned `200 HTML` due to SPA fallback routing, not a real JSON API.
- Authorization tests exist for Customer A reading A's order, yet no case tests Customer B accessing the same order.

Consequently, **“Has the API been thoroughly tested?”** cannot be answered merely from spider URL counts, OpenAPI operation counts, log counts, or DAST finding counts. It requires a **systematic reconciliation** across data sources, exposing mismatches and especially **what remains untested**.

This lesson belongs to the **API Security** chapter in the **DEVSECOPS_SAST_DAST** module: contrasting **SAST** (source analysis with Semgrep, CodeQL) and **DAST** (live application checks with OWASP ZAP), verifying findings, handling false alerts, and integrating checks into CI/CD. Here, the core skill is turning multiple evidence streams into an **explainable coverage map**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **documented**, **deployed/known**, **observed**, **executed**, **verified**, and **not covered** for APIs.
2. Normalize operations by **environment, public host/base path, HTTP method, and path template** without conflating methods or versions.
3. Reconcile OpenAPI, gateway/service inventories, authorized captured traffic, and test outcomes using independent evidence.
4. Identify **undocumented operations, stale specs, traffic-only APIs, contract-mismatched responses, and untested endpoints**.
5. Measure coverage across operations, parameters, auth, roles/tenants, business states, schemas, failure paths, and rule sets; recognize denominator limits.
6. Design **ZAP DAST and API tests** on staging without unintended side effects, linking results with SAST.
7. Integrate reconciliation into CI/CD, separating scan errors and coverage gaps from verified findings while archiving evidence free of real tokens or PII.

## 2. Four Irreplaceable Information Sources

To reconcile properly, separate at least four distinct data groups:

| Source | Symbol | What it tells us | What you **cannot** conclude from this source alone |
|---|---|---|---|
| **API Specification** (OpenAPI and matching docs) | `D` | Paths/methods/schemas/security **declared** as the contract. | Does not prove routes are running, configured properly, or all endpoints are documented. |
| **Deployment Inventory** (gateway routes, service mappings, deployment registries, route annotations) | `I` | Routes that infrastructure/deployed code **appears to serve**. | Does not prove endpoints are externally reachable, received traffic, or work properly. |
| **Observed Traffic** (gateway/service telemetry, ZAP history, browser/API clients) | `O` | Requests/responses that **actually occurred** at that observation point and time window. | Does not prove absent operations don't exist; does not prove all branches were tested. |
| **Test Evidence** (test matrices, assertions, DAST outcomes, correlated logs) | `T` | Test cases **actually executed** with specific principals, fixtures, expectations, and observations. | Does not automatically cover the entire API or risks outside those cases/rules. |

A helpful fifth source is **SAST/source code**: controllers/routers/GraphQL resolvers reveal operations missed by docs or gateway inventories. Still, **source does not equal deployment**: endpoints may sit behind feature flags, be blocked by gateways, or await staging deploy.

### 2.1. Claims Often Conflated

- **Documented:** operation appears in the spec; may be an untested declaration.
- **Deployed/registered:** routing/config/code artifact indicates the path is deployed; may live strictly on internal networks.
- **Observed:** a matching request appeared at a telemetry point; callers may be unauthenticated or backends unreached.
- **Reached:** request actually entered the intended service/code path, proven via logs or equivalent evidence.
- **Executed test:** test ran; may have failed due to fixtures, timeouts, TLS, or auth.
- **Verified:** test completed and expected/actual were evaluated against appropriate data and policy.
- **Not covered:** insufficient test evidence exists for a stated scope; reason must be recorded.

**An observed request does not equal a verified security test case.** This principle runs throughout the lesson.

### 2.2. Evidence-Joining Diagram

```mermaid
flowchart TD
    D["Versioned OpenAPI/spec"] --> N["Normalize operation key"]
    I["Gateway + service route inventory"] --> N
    O["Sanitized observed traffic"] --> N
    T["Test cases + DAST findings"] --> N
    N --> R["Reconciliation matrix"]
    R --> A["Tested and matched"]
    R --> B["Spec/runtime drift"]
    R --> C["Observed yet undocumented"]
    R --> U["NOT_COVERED / SCAN_ERROR"]
    A --> G["Release evidence"]
    B --> G
    C --> G
    U --> G
```

In practice, some sources are gathered automatically while others need manual review. Never let dashboard filters automatically declare every discrepancy a security vulnerability.

## 3. Choosing the Right Unit for API Reconciliation

Counting bare URLs collapses these two distinct operations into one:

```text
GET  /api/v1/orders
POST /api/v1/orders
```

`GET` reads lists, whereas `POST` creates orders and triggers side effects. Therefore, the **fundamental inventory unit** should be:

`(environment, public_origin, base_path, path_template, http_method)`

Examples:

```text
(staging, https://staging.example.test, /api/v1,
 /orders/{orderId}, GET)

(staging, https://staging.example.test, /api/v1,
 /orders/{orderId}, DELETE)
```

Same path template with different HTTP methods represents two independent operations. Same method/path across different **hosts, environments, or API versions** can likewise be separate operations.

### 3.1. Attributes Accompanying Each Operation

| Attribute | Example | Why needed? |
|---|---|---|
| Operation ID / function name | `getOrder` | Links source/spec/tests, though avoid as sole unique key if duplicated or renamed. |
| Public host, base path, and version | `staging.example.test/api/v1` | Prevents confusing internal routes with client-facing URLs. |
| HTTP method | `GET`, `POST`, `PATCH`, `DELETE` | Separates intent and side effects. |
| Path variables | `orderId` | Requires valid fixtures; never send literal `{orderId}` strings. |
| Query/header/cookie params | `status`, `X-Request-ID` | May trigger distinct logic/validation branches. |
| Request media type/schema | `application/json`, required fields | Invalid inputs yield `400/415` before reaching business logic. |
| Response status/media type/schema | `200 JSON`, `201 JSON`, `204` no body | Confirms contract and catches `200 HTML` misreads. |
| Authentication and scopes | Bearer, `orders.read` | Scanners need matching sessions/tokens and roles. |
| Role/tenant/object ownership | Customer A/B, test admin | Needed to assess BOLA/BFLA beyond reachability. |
| Workflow state | `Draft`, `Paid`, `Cancelled` | Legal operations vary by state. |
| Side-effect class | Read, write, webhook, payment | Governs permitted scan aggressiveness. |
| Owner/build/source | Team Orders, commit, image digest | Assigns accountability and links SAST to runtime. |

You do not need to cram everything into one long key string; use a **stable operation key** paired with a **case matrix** for roles/inputs/states.

### 3.2. REST Does Not Cover Every API

- **GraphQL:** many operations share `POST /graphql`; track `operationName`, query/mutation type, resolvers/fields, roles, and objects.
- **gRPC:** use package/service/method and Protobuf contracts; one generic HTTP endpoint cannot measure method coverage.
- **WebSocket/SSE:** HTTP handshakes or route presence do not prove messages/events were tested.
- **Async/event APIs:** producer/consumer topics, event schemas, and authorization require AsyncAPI or dedicated inventories.
- **Header-based versioning:** APIs may select versions via `Accept` or custom headers instead of `/v1` paths.

Never force every protocol into an OpenAPI path+method table and claim 100% coverage. Document method limits and build protocol-appropriate inventories/test models.

## 4. Preparing Specs to Serve as a Reliable Source `D`

### 4.1. Reading OpenAPI as a Contract

Abbreviated OpenAPI 3.0 excerpt for an example environment:

```yaml
openapi: 3.0.3
info:
  title: Orders API - Training
  version: "1.4.0"
servers:
  - url: https://staging.example.test
paths:
  /api/v1/products:
    get:
      operationId: listProducts
      responses:
        "200":
          description: Public catalog
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  properties:
                    id: {type: string}
  /api/v1/products/{productId}:
    get:
      operationId: getProduct
      parameters:
        - name: productId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: One product
  /api/v1/orders:
    get:
      operationId: listOrders
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Customer's orders
    post:
      operationId: createOrder
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId, quantity]
              properties:
                productId: {type: string}
                quantity: {type: integer, minimum: 1}
      responses:
        "201":
          description: Test order created
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Authorized order detail
    delete:
      operationId: deleteOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string}
      responses:
        "204":
          description: Order deleted
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

This sample defines **six operations** across **three path templates**. The `security` block declares a Bearer requirement yet **does not create or configure tokens for scanners**; `requestBody` describes schema yet does not supply valid product/order IDs.

### 4.2. Pinning Specs to Builds

Record at minimum:

- OpenAPI path/source, commit or artifact digest, spec generation timestamp.
- OAS version and parser support in your import tool.
- `info.version`, while **never treating it alone as proof** of deployment parity.
- Image tag/digest, backend commit, API gateway config version, and feature flags.
- Actual staging `servers`; resolve path/operation-level server overrides cleanly.
- External `$ref` targets: sources, checksums/fetch permissions; ensure parsers resolve the full structure.
- Contract owner and approver for backward-compatibility changes.

**A syntactically valid OpenAPI file is not necessarily business-valid or aligned with the live deploy.**

### 4.3. Separating Spec Location from Runtime URLs

```text
Spec URL:
  https://docs.staging.example.test/openapi.json

Public API:
  https://staging.example.test/api/v1/orders

Internal upstream (diagnostics only when authorized):
  http://orders-service:8080/orders
```

These three URLs serve different purposes. Prevent importers from scanning the documentation host or jumping directly to out-of-scope internal upstreams. Gateway rewrite rules can separate public paths from backend paths; **reconciliation of user-facing APIs should anchor on public entry points**.

## 5. Collecting Live Traffic: Know Where You Are Observing

### 5.1. Available Traffic Sources

| Observation point | What it sees | Limitations |
|---|---|---|
| Browser DevTools/Network | Requests from one user session. | Misses mobile, service-to-service, and other user flows. |
| OWASP ZAP proxy/History | Proxied traffic from browsers and scanners. | Misses unproxied requests; often lacks auth and internal APIs. |
| API gateway/access logs | Requests traversing that gateway: routes/statuses/latencies. | Misses non-gateway traffic; WAF may block before backend. |
| Service traces/logs | Requests reaching the service, route handlers, and results. | May omit fields or miss other instances. |
| APM/metrics aggregates | Endpoint frequencies, errors, latencies by route. | Often sampled; typically lacks detailed principals/parameters. |
| API client test logs | Requests sent by test harnesses, expected/observed. | Covers only scripted scenarios. |
| Service mesh/egress logs | Service-to-service flows per policy. | Difficult to reconstruct logical API operations/response schemas. |

Never capture sensitive production traffic solely for testing exercises. Use **organization-approved aggregate telemetry** to see which APIs carry traffic, while keeping reproduction/active scanning on dedicated staging.

### 5.2. Observation Point Determines Meaning

```mermaid
flowchart LR
    C["Browser / mobile / client"] --> W["CDN / WAF"]
    W --> G["API Gateway"]
    G --> S["Service / worker"]
    S --> D[("Database")]
    C -. "Browser/ZAP history" .-> O1["Observation A"]
    G -. "Gateway log" .-> O2["Observation B"]
    S -. "Service trace" .-> O3["Observation C"]
```

If the gateway returns `403`, that is a **request observed at the gateway**, yet it never reached the service. If the client sees `200` containing SPA fallback HTML, the request never routed to an API. Distinguish:

- **Observed at edge:** request seen at CDN/WAF/gateway.
- **Routed to service:** gateway forwarded to the intended upstream.
- **Handled by operation:** corresponding controller/route handler executed.
- **Validated as a test case:** input, principal, expected, and response evaluated.

### 5.3. Minimal, Safe Traffic Record

Minimize sensitive data right at the source whenever possible:

```json
{
  "environment": "staging",
  "timestamp": "2026-12-07T10:00:00Z",
  "origin": "https://staging.example.test",
  "method": "GET",
  "routeTemplate": "/api/v1/orders/{orderId}",
  "status": 200,
  "responseMediaType": "application/json",
  "principalType": "customer-test",
  "requestId": "stg-req-104",
  "buildId": "orders-demo-17",
  "observationPoint": "api-gateway",
  "backendReached": true
}
```

This is a **sample log**, not a standard gateway format. Never store access tokens, session cookies, secret-bearing query strings, raw request/response bodies, or real PII inside inventories. `principalType` is a minimized test label, not automatic proof of object authorization.

### 5.4. Time Windows and Collection Quality

Reconciliations must pair a **defined observation window** with the matching build:

- 24 hours of staging traffic misses weekly jobs.
- Sampling or log retention drops requests.
- Rollout traffic can mix API v1/v2 concurrently.
- Requests may stem from health checks, bots, synthetic monitors, or test runners.
- Route metrics may misgroup paths when gateways log full paths instead of route templates.
- Feature-flagged capabilities may be enabled only for select users, yielding zero traffic during measurement.

**Zero observed traffic ≠ nonexistent endpoint**, nor does it prove the API has never been called historically.

## 6. Gathering Test Results `T`: Requests Alone Are Not Enough—Assertions Are Required

A log line `GET /api/v1/orders/42 -> 200` does not constitute a verified authorization test. Verification requires:

| Test case component | Example |
|---|---|
| Environment/build | Staging, `orders-demo-17`. |
| Operation | `GET /api/v1/orders/{orderId}`. |
| Principal/role | Test Customer A, scope `orders.read`. |
| Object/tenant | Order `order-A-17` owned by A/Tenant Alpha. |
| State | Order in `PAID` or `DRAFT` per fixture. |
| Input/media type | Valid ID, `Accept: application/json`. |
| Expected | `200` JSON matching contract, containing only A-permitted fields. |
| Observed | Actual response; checked schema/owner and request trace. |
| Side effects | Zero data mutations on safe GET reads. |
| Result | `PASS`/`FAIL`/`NOT_COVERED`/`ERROR` with rationale. |
| Traceability | Case ID, owner, rule/query version, timestamp. |

### 6.1. Four Coverage Levels

1. **Discovered:** operation likely exists per spec/routes/traffic.
2. **Reached:** valid request reached the intended handler.
3. **Exercised:** test with concrete data/role/state ran through the intended path.
4. **Verified:** contract, security policy, and side-effect assertions were evaluated.

Tools frequently claim “visited 200 URLs” while very few reach level 3 or 4.

### 6.2. Positive Controls Prevent False PASSes

When testing BOLA against Customer B's order:

1. B must read **B's own order** in staging to prove the fixture exists.
2. A must read **A's own order** to prove tokens/sessions and routes work.
3. A requests B's order; verify denial follows policy and **discloses zero B data**.
4. If the response is `403` from a WAF ahead of the backend, backend object authorization **may remain untested**.
5. If a mutation is denied, have the owner re-read state to confirm zero side effects occurred.

A test returning `401` because the runner lacked a token cannot prove object authorization works.

## 7. Normalizing Operations Before Comparing

Specs write `/orders/{orderId}`, logs write `/orders/order-A-17`, and gateways write `/orders/:id`. Apply **controlled normalization** to join these representations without erasing meaningful distinctions.

### 7.1. Recommended Rules

1. Compare only records sharing the target **environment and public origin**.
2. Normalize methods to canonical HTTP methods, yet **never** merge `GET` with `HEAD` or `POST` with `PATCH`.
3. Map gateway **base paths and rewrite rules** accurately; never strip `/api/v1` blindly.
4. Match logged paths against **known route templates** from gateways/routers/specs; prefer deterministic mapping over regex guessing.
5. Handle URL decoding/canonicalization per framework, watching encoded `/`s, path separators, trailing slashes, and case sensitivity.
6. Exclude query values from the core operation key; track **parameter coverage** and combinations as separate dimensions.
7. If two route templates match ambiguously, mark **`AMBIGUOUS_ROUTE`** instead of picking blindly.
8. Record mapping sources and confidence for uncertain triages.

### 7.2. Concrete Paths vs. Templates

| Traffic path | Expected template | Notes |
|---|---|---|
| `/api/v1/products/sku-17` | `/api/v1/products/{productId}` | Matches if router confirms dynamic segment. |
| `/api/v1/products/stats` | Static `/stats` or `/{productId}` | Do not force into `{productId}` without knowing router precedence. |
| `/api/v2/products` | `/api/v2/products` | Never merge with `/api/v1/products`. |
| `/api/v1/orders?status=paid` | `/api/v1/orders` | Query `status` is a separate test dimension. |
| `/api/v1/orders/42/items/7` | `/api/v1/orders/{id}/items/{itemId}` | Bind parent–child relationship during tests. |

Paths sharing suffixes do not necessarily share semantics. `/admin/export`, `/public/export`, and `/exports/{id}` must stay distinct.

### 7.3. Non-Trivial Routing Cases

- Path variables constrained by type, regex, or enum.
- Routing by `Accept`/`Content-Type` or version headers.
- GraphQL sharing one URL across many `operationName`s/fields.
- Gateway rewrites differing from service routers.
- Method overrides or middleware rewriting methods.
- Routes toggled by feature flags, roles, or tenants.

When metadata is incomplete, preserve an “unmatched/needs mapping” bucket instead of silently dropping entries from coverage denominators.

## 8. Reconciliation Matrix: A Consistent Example

Use Section 4's six-operation OpenAPI spec as `D`. Suppose gateway inventory (`I`) registers seven routes:

```text
D (OpenAPI, 6 operations):
  GET    /api/v1/products
  GET    /api/v1/products/{productId}
  GET    /api/v1/orders
  POST   /api/v1/orders
  GET    /api/v1/orders/{orderId}
  DELETE /api/v1/orders/{orderId}

I (gateway route inventory, 7 operations):
  GET    /api/v1/products
  GET    /api/v1/products/{productId}
  GET    /api/v1/orders
  POST   /api/v1/orders
  GET    /api/v1/orders/{orderId}
  GET    /api/v2/products
  GET    /api/v1/admin/export
```

`I` shares only **five operations with `D`**: `DELETE` was dropped from the gateway, and two undocumented routes appear. Suppose the staging observation window logs five request patterns (`O`): four v1 operations and one v2. The first four v1 operations have verified test runs (`T`).

### 8.1. Reconciliation Table

| Operation | OpenAPI `D` | Gateway `I` | Traffic `O` | Test `T` | Initial conclusion |
|---|---|---|---|---|---|
| `GET products` | Yes | Yes | Yes | Verified public case | Matches within tested scope. |
| `GET products/{id}` | Yes | Yes | Yes | Verified single fixture | Matches for tested case. |
| `GET orders` | Yes | Yes | Yes | Verified Token A + schema | Reachable; other roles/tenants remain. |
| `POST orders` | Yes | Yes | No | Skipped due to side effects | **`NOT_COVERED`**; do not claim safe. |
| `GET orders/{id}` | Yes | Yes | Yes | Verified A reads A's order | Insufficient for A/B BOLA verdict. |
| `DELETE orders/{id}` | Yes | No | No | No | **`SPEC/DEPLOYMENT DRIFT`**; inspect routing/feature flags. |
| `GET v2 products` | No | Yes | Yes | No security cases | **`OBSERVED_NOT_DOCUMENTED`** and `NOT_COVERED`. |
| `GET admin/export` | No | Yes | No | No | **`REGISTERED_NOT_DOCUMENTED`**; public reachability unknown. |

Here `O` contains **five** operations: `GET products`, `GET product detail`, `GET orders`, `GET order detail`, `GET v2 products`. `T` holds minimal verified evidence for the **first four** operations; even those **do not cover all parameters, roles, objects, or states**.

### 8.2. Key Observations per Row

- **`POST orders`:** zero traffic may simply mean no test placed orders during the window. Plan sandbox + cleanup instead of labeling it “unused” or “tested”.
- **`DELETE orders`:** in `D` yet absent from `I`; could be stale docs, gateway removal, disabled feature flag, or another deployment. Check owner/build before deleting from spec.
- **`GET v2 products`:** receiving gateway traffic, yet unclear whether this public API is official; check owner, version, auth, data exposure, and documentation policy.
- **`GET admin/export`:** registered in inventory with zero observed traffic—**never** conclude it doesn't exist or was deleted. It may be admin-only, internal, or behind a feature flag.
- **`GET orders/{id}`:** A reading A's order verifies only the positive case; BOLA still needs A/B testing with owned fixtures.

### 8.3. Sets and Gaps

Using normalized sets:

- `D ∩ I`: documented and deployment-registered operations.
- `D \ I`: documented yet missing from gateway inventory; triage needed.
- `I \ D`: registered in gateway yet absent from spec; possible undocumented/legacy/admin API.
- `O \ D`: observed in traffic yet undocumented; verify response origin too.
- `D \ T`: documented operations lacking verified test coverage.
- `I \ T`: gateway operations lacking verified test coverage, including undocumented ones.

**Set coverage is not proof of “completely tested”.** Each operation in `T` still requires checking role, input, and state axes.

## 9. Measuring Coverage with Proper Denominators and Layers

### 9.1. Basic Formulas

Using `D = 6`, `I = 7`, `|D ∩ I| = 5`, and `T = 4` (four operations with at least one verified case):

```text
Spec-to-gateway registration coverage:
  |D ∩ I| / |D| = 5/6 ≈ 83.3%

Documented operation test coverage:
  |D ∩ T| / |D| = 4/6 ≈ 66.7%

Gateway-inventory operation test coverage:
  |I ∩ T| / |I| = 4/7 ≈ 57.1%

Observed but undocumented in this sample:
  |O \ D| = 1 operation

Gateway-registered but undocumented in this sample:
  |I \ D| = 2 operations
```

These are **simulated figures** at the **operation level only**. Never call `66.7%` “66.7% application security”; nor use `83.3%` to claim spec schemas/permissions match runtime.

### 9.2. Metrics Not to Conflate

| Metric | Suggested numerator/denominator | Limitation |
|---|---|---|
| **Inventory alignment** | Spec routes matching gateway / spec routes | Gateway may register blocked/inactive routes. |
| **Spec freshness** | Operations verified against current build / total documented | Requires trusted deployment/version tracking. |
| **Observed route coverage** | Routes with traffic / inventory in window | Sensitive to logging/sampling and usage seasonality. |
| **Test operation coverage** | Operations with ≥1 verified case / chosen inventory | Misses multiple roles, parameters, states. |
| **Authentication coverage** | Tested auth modes/roles / required matrix | Role does not equal owner/tenant. |
| **Object authorization coverage** | Verified principal–resource pairs / required pairs | Denominator requires policy/fixture definition. |
| **Parameter/body coverage** | Tested valid/invalid input sets / target combinations | Cannot exhaustively test infinite combinations. |
| **Response contract coverage** | Cases checked for status/media/schema / expected contract cases | Schema match does not equal security safety. |
| **Security rule coverage** | Rules actually executed on valid traffic / target rules | Rule execution != all bugs detected. |
| **Workflow/state coverage** | Business states exercised / priority policy states | States often require multi-step preconditions/side effects. |

If the denominator is unknown (e.g., “all running APIs” lacking a full inventory), report **`unknown/incomplete denominator`** instead of treating ZAP's discovered URLs as the entire system.

### 9.3. Risk-Based Prioritization Rather Than Chasing 100% URLs

Certain endpoints carry higher security stakes:

- Public unauthenticated routes accessing data.
- Account, payment, privilege-transfer, and data import/export APIs.
- Admin or privileged service-to-service APIs.
- New undocumented endpoints or unowned legacy endpoints.
- State-changing/side-effecting operations and nested resource handlers.
- APIs handling personal info or multi-tenant data.

Prioritize coverage by **data sensitivity, privileges, exposure, change frequency, and bug history**, not raw request counts. Operations untested due to side-effect risks must stay **`NOT_COVERED`** with dedicated test plans—never fire active payloads recklessly just to bump percentages.

## 10. Verifying Authentication and Authorization: `200` Is Still Not Enough

### 10.1. Matrices Should Combine Principals and Resources

Example `GET /api/v1/orders/{orderId}`:

| Principal | Object | Expected per illustrative policy |
|---|---|---|
| Anonymous | Order A | Denied; zero data disclosed. |
| Customer A | A's own order | `200` JSON with allowed fields. |
| Customer B | A's order | Denied; zero A data disclosed. |
| Customer A | B's order | Denied; zero B data disclosed. |
| Customer A | Nonexistent ID | Not found per contract. |
| Support-Test | Ticket-authorized order | Only permitted fields/scopes. |
| Wrong-audience token | Order A | Resource server rejects token. |
| Expired token | Order A | Rejected or handled via separate client refresh flow; never bypassed. |

All accounts and orders are **team-managed staging fixtures**. Real policies may include exceptions (shares, support, public resources); never assign findings before verifying policy.

### 10.2. Separating Auth Errors from Nonexistent Endpoints

| Observation | Maximum safe conclusion |
|---|---|
| `401 Unauthorized` | Request unaccepted; likely missing/expired/bad token; post-auth logic untested. |
| `403 Forbidden` | Likely missing permission, WAF/gateway block, or route policy; confirm responding layer. |
| `404 Not Found` | Missing route, missing object, wrong base path, or existence masking. |
| `405 Method Not Allowed` | Disallowed method at entry point; does not prove other methods work. |
| `429 Too Many Requests` | Rate limiting; coverage impacted; do not accelerate to bypass. |
| `200 HTML` | Likely SPA fallback/login; does not prove JSON API exists. |
| `200 JSON` | Response returned; still verify schema, role, owner, and no excess data. |
| `201/204` on mutation | Likely created/deleted resource; check side effects and policy. |

Run **authentication smoke checks** before authenticated DAST; never run scanners with one Admin token everywhere and call it authorization coverage.

## 11. Reconciling Input and Response Contracts

### 11.1. Three Types of Contract Mismatches

1. **Input mismatch:** spec requires `quantity` integer ≥1, yet the API accepts negatives or rejects valid schema-compliant JSON.
2. **Response mismatch:** status, media type, required fields, enums, or schemas diverge from the spec.
3. **Security mismatch:** spec requires Bearer/specific scopes while runtime fails to enforce them or enforces a different policy.

Always test a **valid baseline case first**, then safe anomalous inputs; sending malformed JSON and seeing `400` never proves the operation works for valid requests.

### 11.2. Enum Mismatch Example

```yaml
# Abbreviated OpenAPI schema:
responses:
  "200":
    content:
      application/json:
        schema:
          type: object
          required: [id, status]
          properties:
            id: {type: string}
            status:
              type: string
              enum: [draft, paid, cancelled]
```

Simulated live response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"order-A-17","status":"unknown"}
```

This is a **contract mismatch** if the current contract strictly limits that enum. It is **not automatically a severe vulnerability**; determine whether the spec is stale or implementation is buggy and assess client impact. Conversely, a schema-valid response returning B's order to A is an **authorization failure** and potentially severe.

### 11.3. Do Not Treat Every Undocumented Status as a Security Finding

APIs return `429` for rate limits, `503` for maintenance, `304` for conditional requests, or gateway-generated error bodies. When undocumented in the spec, check:

- Did the contract omit standard statuses/error envelopes?
- Did the request carry valid auth, media type, fixture, and preconditions?
- Is this expected gateway/infra behavior or a backend bug?
- Are sensitive internals leaked, controls bypassed, or side effects triggered?

Separate **spec drift**, **functional bugs**, **security findings**, and **test setup issues** so they reach the right owners.

## 12. Undocumented or “Shadow” APIs

### 12.1. Discovery Requires Multiple Independent Sources

An API can appear in gateway logs yet be absent from OpenAPI because:

- Older clients still hit legacy v1/v2 versions.
- Operational admin routes exist without public spec entries.
- A microservice deployed a new route before spec generation updated.
- Gateway routes were added manually or behind feature flags.
- An internal API leaked onto a public entry point via misrouting.
- Health/metrics endpoints share the host outside product API specs.
- Webhooks, GraphQL, gRPC, or async APIs lack OpenAPI descriptions.

**Never automatically classify every undocumented route as a vulnerability.** Verify ownership, public exposure, authz, data handled, and documentation requirements. A secured health endpoint may legitimately stay out of public OpenAPI; an unauthenticated exposed admin export is high priority.

### 12.2. Why Importing OpenAPI Alone Misses Out-of-Spec APIs

If a scanner imports only `D` and generates requests solely from `D`, it **cannot systematically discover `I \ D`**. You need independent sources:

- Gateway route inventories.
- Source/build route/controller annotations or registries.
- Authorized service discovery/deployment configs.
- Gateway/service traffic telemetry.
- Browser/mobile integration tests (avoiding relying on a single client to represent all).
- Controlled discovery/crawling within approved scope.

Reconciliation must check both **spec → implementation** and **implementation/traffic → spec**.

### 12.3. APIs with Zero Traffic Still Require Explicit Decisions

If `GET /api/v1/admin/export` sits in gateway inventory with zero logged hits:

- It may be invoked rarely by test/admin accounts.
- It may be inactive, flag-disabled, or blocked by auth.
- It may sit on a private listener rather than public ingress.
- Telemetry sampling/retention may have missed it.
- It may be dead code awaiting decommissioning.

Assign **owner + exposure + policy + test plan**, never quietly dropping it from inventory or assuming “unused means safe”.

## 13. Hidden Gaps Inside Polished Reports

DAST reports can display impressive URL charts and minimal alerts while hiding these gaps:

| Gap | Symptom | How to verify |
|---|---|---|
| **Missing authenticated session** | Most responses are `302` login or `401`. | Auth smoke with test account; confirm backend reached. |
| **Missing HTTP methods** | Only `GET` ran; `POST/PATCH/DELETE` skipped. | Method list from spec/inventory plus dedicated safe test plan. |
| **Missing bodies/parameters** | API expects JSON while scanner sends empty queries. | Contract-valid fixtures and parameter matrix. |
| **Missing roles/tenants** | Ran only under one Admin account. | A/B/role/owner matrix and negative cases. |
| **Missing workflow states** | Lacked draft/paid/cancelled fixtures. | State-based tests on synthetic data. |
| **APIs unlinked from HTML** | Spider sees only web pages. | OpenAPI import, API inventory, and scripted traffic. |
| **Gateway/WAF blocking** | `403/429` with zero service traces. | Correlate WAF/gateway/service logs; never bypass illegally. |
| **Async processing** | `202` with delayed worker execution. | Job IDs, queue/worker logs, proper observation windows. |
| **Spec parser failures** | Broken `$ref` silently skips operations. | Parser logs, route count diffs, schema validation. |
| **Unsupported protocols** | GraphQL/mTLS/gRPC/WebSocket mishandled by tool. | Protocol-appropriate harnesses and `NOT_COVERED` reporting. |
| **Missing negative cases** | Tested only `200` with privileged users. | Cross-user probes against owned fixtures. |
| **Hidden side effects** | `PATCH` errors yet DB/queue changed. | Fixture readbacks and audit logs. |

**Coverage completion** must measure against committed objectives, not raw request counts.

## 14. Using OWASP ZAP in the Reconciliation Workflow

### 14.1. Three Distinct Tasks to Separate

1. **OpenAPI import:** feeds documented operations/parameters into the tool. Does not mean they were tested.
2. **Proxied traffic capture/History:** records real browser/API client requests under valid sessions and data.
3. **Passive/active scanning:** runs rules over observed traffic or sends test probes per approved policy.

**ZAP Baseline** spiders pages and runs passive analysis; spiders still **send HTTP requests**. **ZAP API Scan** uses API specs and can run **active scanning**, which is unsafe to run raw against side-effecting endpoints. OpenAPI import, auth, and coverage reporting vary across ZAP versions/add-ons; inspect actual tool/import logs.

### 14.2. Safe Staging Workflow

1. Confirm **public target URL, scope, authorization, test accounts, and load limits**.
2. Fetch/validate OpenAPI matching the build; record imported vs. skipped operation counts.
3. Import definitions into ZAP or drive schema-valid requests via test harnesses.
4. Route browser/API integration tests through the ZAP proxy under **test sessions**; sanitize History credentials.
5. For each operation, verify method/path, request body, status, `Content-Type`, principal, and backend trace.
6. Collect passive alerts per route/response, distinguishing login pages, gateways, and backends.
7. Enable active scans **strictly** on approved, side-effect-classified endpoints after preparing sandboxes/fixtures/rollbacks.
8. Export a map of reached/exercised/verified operations, auth/fixture/role gaps, and triaged findings.
9. Reconcile that map against OpenAPI **and gateway inventories**, not ZAP's Sites list alone.

### 14.3. Reference Baseline Command

```bash
# ONLY on authorized staging after verifying DNS/TLS/scope.
# Baseline can spider/send requests; it is NOT zero-impact.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -r baseline.html \
  -J baseline.json
```

This command illustrates **syntax only**, omitting authentication contexts, exclusions, throttling, safe crawl policies, session handling, and artifact protection. In real CI, **pin verified versions/digests** and ensure zero traffic targets production, out-of-scope IdPs/partners, or side-effecting endpoints. Never run commands without those safeguards.

### 14.4. Reading ZAP Reports Alongside Coverage Metrics

Never look only at severity. Ask:

- How many operations did the tool **import**, and how many were skipped by parser/schema issues?
- Inside History, how many requests carried **valid sessions**?
- How many were answered by the gateway before the service, vs. **reaching handlers**?
- Which HTTP methods and body types actually ran?
- Which passive/active alerts have **verified response evidence**?
- Did all rules finish cleanly without scanner errors/timeouts?
- Were negative cases executed for critical roles, owners, and states?
- Were out-of-spec paths observed independently?

Empty reports caused by connection errors, `401` loops, or import skips **must never be marked security PASS**.

## 15. SAST Completes Inventories and Explains Drift

### 15.1. Finding Routes in Source Does Not Mean They Are Deployed

In Java/Spring, source may define:

```java
@RestController
@RequestMapping("/api/v1/admin")
class AdminExportController {
    @GetMapping("/export")
    public ExportResponse export() {
        return exportService.createReportForCurrentUser();
    }
}
```

This illustrates a path worth inventorying. Seeing `@GetMapping` **does not prove** the endpoint is public, unauthenticated, or active. Gateways may hide the route, feature flags may disable it, and security filters may enforce roles. Reviewers still must verify **authentication, function-level authorization, and object/tenant scope** on export work if deployed.

### 15.2. How Semgrep and CodeQL Assist

| Question | SAST/source analysis | Runtime/DAST |
|---|---|---|
| New controller/route declared? | Finds annotations/router definitions and build paths. | Confirms gateway/service routing and traffic. |
| Endpoint contains risky sinks? | Traces HTTP input to SQL/file/command/logging per models. | Confirms live requests reach matching code paths. |
| Where is object authorization enforced? | Inspects controllers/services/repositories/policy engines. | Tests A/B accounts with fixtures and readbacks. |
| Response DTO leaks sensitive fields? | Checks entity→DTO mapping and serializers. | Observes responses across roles/tenants. |
| SAST flags bug yet DAST gets `403`? | May still be a code bug. | Distinguish WAF/gateway pre-blocks from backend logic. |
| Does OpenAPI match all code routes? | Compares controller/router inventory with generated spec. | Shows which routes register/expose and draw traffic. |

Avoid naive SAST rules like flagging `@GetMapping` and treating every spec-omitted route as a vulnerability. Internal, disabled, or intentionally public routes follow distinct policies.

### 15.3. Linking via Build and Owner

A SAST finding tied to commit `abc123` cannot align cleanly with DAST run against an older image. Record:

- Service build/image digest.
- OpenAPI artifact version.
- Gateway deployment/config revision.
- SAST rule/query versions and scanned source roots.
- DAST/ZAP version, scan context, and test fixture version.
- Operation key, request/trace ID, and owner.

When discrepancies surface, these fields distinguish **real drift** from version mismatches.

## 16. Reconciliation Data Structure: From Multiple Sources to One Table

An internal system can store rows keyed by normalized operation:

```yaml
# Pseudodata: reporting model, NOT ZAP configuration.
operation:
  environment: staging
  origin: https://staging.example.test
  method: GET
  template: /api/v1/orders/{orderId}
  documented:
    present: true
    spec_version: "1.4.0"
  deployed:
    gateway_registered: true
    service_route_confirmed: true
  observed:
    edge_requests_in_window: 28
    service_requests_confirmed: 23
    sample_window: "2026-12-01..2026-12-07"
  test:
    reached: true
    verified_cases:
      - customer-A-own-order
    not_covered:
      - customer-B-request-A-order
      - invalid-scope
  security_findings: []
  owner: team-orders
  classification: PARTIALLY_TESTED
```

**Illustrative synthetic numbers only**, not a rigid schema requirement. Records like this communicate far more accurately than “`GET orders` scanned = yes”, showing **owner A passed** while **negative ownership remains untested**.

### 16.1. Simple Set-Comparison Algorithm

The snippet below operates on **normalized** operation keys without making HTTP calls, illustrating pure set-difference logic:

```javascript
// Offline pseudodata: does not call real applications.
const D = new Set([
  "GET /api/v1/products",
  "GET /api/v1/products/{productId}",
  "GET /api/v1/orders",
  "POST /api/v1/orders",
  "GET /api/v1/orders/{orderId}",
  "DELETE /api/v1/orders/{orderId}"
]);

const I = new Set([
  "GET /api/v1/products",
  "GET /api/v1/products/{productId}",
  "GET /api/v1/orders",
  "POST /api/v1/orders",
  "GET /api/v1/orders/{orderId}",
  "GET /api/v2/products",
  "GET /api/v1/admin/export"
]);

const O = new Set([
  "GET /api/v1/products",
  "GET /api/v1/products/{productId}",
  "GET /api/v1/orders",
  "GET /api/v1/orders/{orderId}",
  "GET /api/v2/products"
]);

const T = new Set([
  "GET /api/v1/products",
  "GET /api/v1/products/{productId}",
  "GET /api/v1/orders",
  "GET /api/v1/orders/{orderId}"
]);

const difference = (left, right) =>
  [...left].filter(operation => !right.has(operation));
const intersect = (left, right) =>
  [...left].filter(operation => right.has(operation));

const report = {
  specMissingFromGateway: difference(D, I),
  gatewayNotDocumented: difference(I, D),
  observedNotDocumented: difference(O, D),
  documentedNotTested: difference(D, T),
  inventoryNotTested: difference(I, T),
  documentedTestCoverage: intersect(D, T).length / D.size
};
console.log(report);
```

**Mandatory limitations:** this compares operation sets only after properly normalizing environment/host/method/path. `T` must hold only operations with **verified cases**, not every URL touched by a scanner. The snippet also ignores roles/owners/parameters and finding severity; real CI tooling needs multi-dimensional models and untrusted-input sanitization.

### 16.2. Preserve Source Lineage

For each operation, store:

- `source_type`: spec, gateway, service, observed traffic, browser test, or DAST.
- `source_version` and timestamp.
- `normalization_rule`/route template mapping and confidence.
- `observation_point` (edge, gateway, service) and sampling details.
- `test_case_id`, expected/observed, and skip rationale.
- `owner`, `risk_class`, and `expiry` for exceptions.

This explains why any operation appears or is absent in reports and tracks deployment drift over time.

## 17. Result Classifications to Avoid False PASSes

| Illustrative status | Meaning | Next step |
|---|---|---|
| `MATCH_VERIFIED` | Test ran and satisfied explicit assertions. | Record covered role/fixture/branch. |
| `DOCUMENTED_NOT_DEPLOYED` | Spec lists operation; deployment inventory does not confirm. | Review builds, feature flags, gateways, and docs. |
| `REGISTERED_NOT_DOCUMENTED` | Gateway/service inventory holds undocumented route. | Check owner, exposure, auth, and missing docs reason. |
| `OBSERVED_NOT_DOCUMENTED` | Live traffic proves out-of-spec operation. | Inspect real route, contract, and shadow API risk. |
| `CONTRACT_MISMATCH` | Valid case input/response deviates from spec. | Triage spec drift vs. implementation bug. |
| `AUTH_NOT_READY` | Tests failed to authenticate cleanly. | Fix test identities/contexts; never mark secure. |
| `TEST_FIXTURE_MISSING` | Lacked valid objects/states. | Provision safe test fixtures first. |
| `NOT_COVERED` | Roles/methods/operations/states/rules insufficiently tested. | Publish reason and remediation plan. |
| `SCAN_ERROR` | Tool, parser, DNS, TLS, or timeout error. | Fix scan environment and rerun. |
| `NEEDS_TRIAGE` | Signal observed yet response origin/side effects unclear. | Gather independent evidence. |
| `VERIFIED_SECURITY_ISSUE` | Proven out-of-policy security behavior. | Assign owner, fix, and add regression. |
| `RISK_ACCEPTED` | Real risk formally approved with conditions/expiry. | Track exception; never relabel FP. |

These labels are **team governance proposals**, not built-in ZAP or OpenAPI enums. An operation can simultaneously be **`REGISTERED_NOT_DOCUMENTED`** and **`NOT_COVERED`**; never force issues into a single label.

### 17.1. Separating False Positives and False Negatives

**False positive (FP)**: a rule/scanner reports a defect refuted by evidence showing behavior complies with policy in tested context—e.g., SAST flags missing auth while middleware enforces object access cleanly as proven by tests.

**False negative (FN)**: a verified defect exists that an in-scope rule/test was expected to catch yet missed—e.g., real BOLA on a nested resource missed by a parent–child ownership test.

**`NOT_COVERED`**: no A/B BOLA case ran, auth failed, or the endpoint went uncalled; this is **not yet a proven FN** without evidence of an actual bug. Keep this distinction clear in KPI reports.

## 18. Integrating Reconciliation into CI/CD

### 18.1. Separating Gates by Pipeline Stage

```mermaid
flowchart TD
    A["Pull request"] --> B["OpenAPI lint + breaking change review"]
    A --> C["Semgrep / CodeQL / route inventory"]
    B --> D["Build image + versioned spec"]
    C --> D
    D --> E["Deploy staging + gateway config"]
    E --> F["Reachability + auth/fixture smoke tests"]
    F --> G["Contract tests + ownership matrix"]
    G --> H["Controlled passive and active ZAP"]
    H --> I["Reconcile D / I / O / T"]
    I --> J{"Coverage and policy met?"}
    J -- "Yes within scope" --> K["Release evidence"]
    J -- "Drift / issue / gap" --> L["Triage, fix, exception, or add tests"]
    L --> A
```

| Stage | Key inputs | Gate/output |
|---|---|---|
| PR | Source, OpenAPI diff, SAST rules | Schema/parser pass, contract edits reviewed, clean source scan. |
| Build | Frontend/backend artifacts, generated specs | Commit/image digest pinned to specs and route inventories. |
| Deploy staging | Gateway, service, test dependencies | Correct origin, TLS, auth, health; deployed build known. |
| Smoke | Test tokens/roles, safe fixtures | Valid operations reached; confirmed not just login redirects. |
| API contract | Valid inputs, response schemas, error cases | Per-case `MATCH`/`MISMATCH` verdicts. |
| Security tests | Owner/tenant/role/state matrices, DAST rules | Verified findings, blocked requests, and evidenced gaps. |
| Reconciliation | `D`, `I`, `O`, `T` pinned to build/time window | Undocumented, obsolete, untested, and scan errors assigned owners. |
| Release | Policy and triaged outcomes | Grounded decision; never exit code alone. |

### 18.2. Risk-Based Release Gate Policies

No single threshold fits every system. Common gates:

- **Block** on verified critical issues, missing object access controls on key APIs, or unexecuted mandatory security suites.
- **Block/hold review** when authenticated scanners repeatedly hit `401`, leaving mandatory endpoints untested.
- **Review and assign owner** for observed public operations lacking specs or tests.
- **Allow conditional exceptions** for side-effecting operations unsuitable for generic active scans when dedicated test suites and explicit risk approvals exist.
- **Never PASS** `SCAN_ERROR`, parser-skipped, or missing-fixture runs.

When retiring or versioning routes, update **OpenAPI, test cases, gateway inventories, dashboards, and runbooks** together—not code alone.

### 18.3. Reconciliation Cadence

- **PR:** spec diffs, endpoint/controller reviews, auth/ownership tests, and SAST.
- **Every staging deploy:** compare route inventories, run smoke/contract checks, and test high-risk cases.
- **Periodic:** compare aggregate telemetry against specs to catch legacy, inactive, and undocumented operations.
- **Pre-release:** freeze build/spec/gateway snapshots and coverage; triage open gaps.
- **Post-incident or bugfix:** add regression cases for the offending operation/role/input and re-verify live runtime.

Daily drift reports work well when source feeds are reliable; when gateway/log sampling fluctuates, report **data confidence** to prevent constant alert fatigue.

## 19. Data Protection and Safety During Collection and Testing

### 19.1. Minimizing Traffic Data

API logs, ZAP History, HARs, and security reports can expose:

- `Authorization`, `Cookie`, `Set-Cookie`, OAuth/OIDC tokens, or API keys.
- PII and business records in paths/queries/bodies/responses.
- Real user/tenant resource IDs.
- Internal upstream addresses, stack traces, or secrets.
- Test payloads risky if logged/rendered improperly.

Therefore:

1. Use **staging accounts, short-lived tokens, and synthetic fixtures**.
2. Prefer **route templates + statuses + methods + request IDs** over raw paths/bodies in inventories.
3. Mask credentials, sensitive queries, and personal data before sharing reports.
4. Keep raw evidence strictly in access-controlled, retention-bounded stores when genuinely needed.
5. Never pull unauthorized production traffic or send sensitive security data to unapproved SaaS collectors.
6. For aggregate telemetry, watch sampling bias and re-identification risks from combined fields.
7. If artifacts accidentally leak active credentials, treat as an incident and rotate/revoke promptly.

### 19.2. Never Chase Coverage with Uncontrolled Active Scans

Endpoints like `POST /orders` or `DELETE /orders/{id}` modify data, trigger payment sandboxes, send emails/SMS, or publish queue events. Without fixtures and rollbacks/cleanup, report **`NOT_COVERED (side effect risk)`**, never “tested by ZAP”.

Test only in authorized environments, bound request rates/concurrency/timeouts, mock external integrations, watch `5xx`/latency/queues, and maintain a **kill switch**. Spiders/crawlers also emit HTTP requests capable of triggering side effects in poorly designed APIs, even though passive rules themselves send no attack payloads.

### 19.3. Avoid Unintended Scope Expansion

- OpenAPI specs may list multiple `servers`, including production or third parties.
- Browser crawls can follow links to IdPs, CDNs, analytics, or partner domains.
- Gateway inventories may list internal admin/metrics routes.
- Kubernetes/service registries may expose private services outside test scope.
- VPN reachability does not authorize scanning an entire subnet.

Use each source strictly to **verify and plan within approved boundaries**. Never probe out-of-scope hosts just to “complete the inventory”.

## 20. Hands-On Scenario: Auditing an API Release

### 20.1. Prompt

Staging build `orders-demo-17` matches Section 8's data. The team receives:

- OpenAPI: **6 operations**.
- Gateway inventory: **7 operations**, two absent from the spec.
- Seven-day gateway traffic: **5 operations**, one only in v2.
- Current test suite: **4 operations with at least one verified case**, missing certain negative roles and one write operation.
- ZAP Baseline report: **0 high alerts**, several `401` and `403` responses in History.

The owner authorizes staging tests with A/B accounts, sandbox payments, and synthetic data; active scans remain prohibited on order deletion and admin export.

### 20.2. Tasks

1. List operations in `D \ I`, `I \ D`, `O \ D`, and `D \ T`.
2. Compute **documented operation test coverage** and **gateway inventory test coverage**.
3. Classify `POST orders` as “nonexistent”, “safe”, “scan error”, or “not covered”? Why?
4. Why does `GET admin/export` with zero traffic still require owner and exposure review?
5. For `GET orders/{id}`, write two authorization test cases using **owned fixtures**.
6. When an unknown route returns `200 HTML`, what evidence tells whether it is an API?
7. A `403` may come from the WAF. Logs from which layers confirm backend object authorization ran?
8. If clients call v2 products while the spec lists only v1, is it automatically a severe security vulnerability?
9. When OpenAPI specifies the wrong status enum, how do you distinguish contract drift from unauthorized data exposure?
10. Design three CI gates: **spec drift**, **authenticated coverage**, and **verified security findings**.

### 20.3. Reference Answers

| Question | Guidance |
|---|---|
| 1 | `D \ I` is `DELETE` order; `I \ D` is `GET v2 products` and `GET admin/export`; `O \ D` is `GET v2 products`; `D \ T` is `POST orders` and `DELETE` order. |
| 2 | `4/6 ≈ 66.7%` and `4/7 ≈ 57.1%` at operation level. |
| 3 | `POST orders` is **`NOT_COVERED` due to side effects**, despite appearing in spec/inventory. |
| 4 | Zero traffic does not prove the route is absent or unexposed; inspect roles, feature flags, logs, and public reachability. |
| 5 | A reads A's order cleanly; A requesting B's order is denied without leaking data. Pair with B reading B's order as a positive control. |
| 6 | Check `Content-Type`/schema/body, route mapping, and service logs; compare with SPA fallback behavior on nonexistent paths. |
| 7 | WAF, gateway, and service traces/request IDs; never count WAF `403` as a passing backend BOLA test. |
| 8 | Initially **spec drift/undocumented operation**; security severity depends on permissions, data, and exposure. |
| 9 | Bad status enum is a contract bug; returning another user's data is a security authorization bug even when schema-valid. |
| 10 | Pipelines must keep **drift / `NOT_COVERED` / `VERIFIED_ISSUE`** separate; tool errors never turn into PASS. |

### 20.4. Advanced Practice

On a team-owned staging environment:

1. Freeze OpenAPI and gateway route inventory snapshots for the same build.
2. Capture a window of authorized browser/API test traffic, stripping credentials and PII.
3. Map live paths to route templates, flagging ambiguous/unknown mappings.
4. Build the `D/I/O/T` matrix, surfacing undocumented or untested operations.
5. Run a positive smoke check for Customer A `GET` order, then negative BOLA on B's object using A's account.
6. For `POST/DELETE`, schedule tests only once sandbox/side-effect policies are ready.
7. Add one schema/role regression assertion and verify the request ID in service logs.
8. Submit a report containing **both findings and coverage gaps**, not merely alert tallies.

The goal is knowing **which operations exist across each source and which security assertions were actually verified**, rather than maximizing request counts.

## 21. Common Misconceptions

**“OpenAPI imported cleanly so the API was scanned.”** False. Importing parses documentation to list operations; it does not prove valid requests actually executed.

**“Gateway route in inventory means the public API is live.”** False. Routes may be private, feature-flagged, denied, or misrouted.

**“Zero traffic this week means the endpoint is dead.”** False. It may be uncalled, sampled out, or used only by specific roles/schedules.

**“Calling a URL once completes a test case.”** False. Requires auth, fixtures, expected/observed assertions, and side-effect readbacks where needed.

**“Counting paths is enough.”** False. `GET/POST/DELETE` on the same path carry completely different risks.

**“Four of six operations tested means 66.7% of bugs were found.”** False. That measures only operation-level coverage over a chosen denominator.

**“HTTP 200 proves an API route exists.”** False. Could be SPA fallback, CDN cache, or mock; verify schema/service evidence.

**“HTTP 403 proves the backend blocks BOLA.”** False. WAFs/gateways can block upfront before object authorization runs.

**“Specs reflect every API, so gateway logs aren't needed.”** False. Out-of-spec endpoints only surface through independent inventories/telemetry.

**“Scanner found zero alerts so the release is safe.”** False. Scanners may lack auth, methods, working parsers, hit rate limits, or skip roles/states.

**“Seeing an extra endpoint in traffic is automatically a vulnerability.”** Not necessarily. Check owner, exposure, auth, policy, and impact.

**“Active-scan every endpoint to reach 100%.”** False. Mutating operations require approval, sandboxes/fixtures, and guardrails; use dedicated tests instead of blanket active scans.

**“Route in source code means production exposes it.”** False. Reconcile against builds, gateways, and feature flags.

**“Untested due to side effects? Drop it from the denominator.”** False. Keep reporting it as `NOT_COVERED` in planned scope; if running an approved subset, explicitly state the denominator and exclusions.

## 22. Checklist Before Publishing API Security Results

| Category | Questions to answer |
|---|---|
| **Spec source** | Spec version/commit, `servers`, `$ref`, and schema validated? |
| **Deployment** | Do gateway configs and service builds match the spec snapshot? |
| **Inventory** | Gathered routes from spec, gateway, and independent sources? |
| **Normalization** | Matched hosts, methods, versions, path templates, and proxy rewrites accurately? |
| **Observation** | Documented log point, time window, sampling, and bot/synthetic traffic? |
| **Tracing** | Separated edge observed from backend reached? |
| **Auth** | Did scanners carry working sessions, tokens, scopes, roles without `401/302` loops? |
| **Fixtures** | Known test objects/tenants/states plus positive controls present? |
| **Operations** | Exact counts for documented/deployed/observed/verified/not covered? |
| **Parameters** | Required fields, path/query/body, media types, and edge cases tested? |
| **Responses** | Statuses, schemas, `Content-Type`, sensitive fields, and errors reconciled? |
| **Authorization** | Tested roles, A/B BOLA, nested resources, and mutation side effects? |
| **Missing APIs** | Flagged documented-not-deployed, registered-not-documented, observed-not-documented? |
| **Unsupported** | Recorded GraphQL, gRPC, WebSocket, async workers, and protocol gaps? |
| **DAST** | Logged ZAP version, import skips, passive/active rules, and proxy/auth errors? |
| **SAST** | Linked Semgrep/CodeQL source roots/query coverage and build IDs to runtime? |
| **Safety** | Scope, test accounts, sandboxes, rate/timeout caps, and kill switches enforced? |
| **Privacy** | Redacted tokens and PII from reports/traffic with bounded retention? |
| **Triage** | Separated drift, FP/FN, `NOT_COVERED`, `SCAN_ERROR`, and `VERIFIED_ISSUE`? |
| **Ownership** | Assigned who fixes spec/code/gateway/tests and who approves release risk? |
| **Regressions** | Added test cases or retest schedules for gaps and findings? |

## 23. Summary

**API security must be evaluated across multiple independent evidence streams:** specs declare **published** operations, deployment inventories reveal routes **registered/available by configuration**, traffic reveals requests **observed at specific points**, and test results prove **behaviors actually verified against policy**. None of these four replaces the others; each carries distinct biases and coverage bounds.

Practical execution follows **sync spec–build–gateway → normalize operations → reconcile D/I/O/T → classify drift → build auth/role/tenant/parameter/state matrix → test safely → triage and report coverage**. Above all, transparently disclose **what went untested**—especially endpoints hitting `401/403`, side-effecting writes, undocumented paths, and dual-principal BOLA checks. Never pass broken scans, and never turn “0 alerts” into “0 vulnerabilities”.

In the **DEVSECOPS_SAST_DAST** module, **Semgrep/CodeQL** add source-code visibility while **OWASP ZAP, contract tests, and API security tests** verify live runtime behavior. When evidence shares matching builds and operation keys, stays sanitized, and feeds CI/CD gates with clear owners, teams catch **overlooked APIs, stale specs, and authorization bugs** without sacrificing operational safety just to inflate request or coverage numbers.
