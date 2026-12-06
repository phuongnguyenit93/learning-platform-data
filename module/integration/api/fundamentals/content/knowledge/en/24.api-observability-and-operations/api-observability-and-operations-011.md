# Verifying Contracts During Staged Rollouts and Rollbacks

## 1. Why Does a Zero-Error Deployment Not Guarantee a Successful API Release?

An **Orders API** serves thousands of partner applications. The running version **A** accepts **`POST /v1/orders`** and returns **`201 Created`** along with the new resource. The backend team rolls out version **B** as a canary: initially 5% of requests go to B while 95% stay on A.

Version B still returns HTTP 2xx, yet a seemingly minor change breaks older clients: the **`status`** field gains a new value **`PARTIALLY_FULFILLED`**, while older mobile SDKs recognize only **`CREATED`**, **`CONFIRMED`**, and **`CANCELLED`**. Several clients fail to deserialize responses even though server dashboards show an almost-zero 5xx rate.

Operations hurriedly shifts traffic back to A. Yet A does not understand the new state B already wrote to the database; **rolling back the application** does not automatically transform persisted data back to the old format. Some orders still error when A reads them. The release is considered a failure, even though:

- Health checks stayed green.
- The new deployment never crashed.
- Endpoints returned responses very fast.
- HTTP 5xx rates did not rise noticeably.
- Deployment tooling reported `"rollout successful"` at traffic cutover time.

The problem is that the **communication contract** across provider, consumers, persisted data, and live versions was not fully verified **before, during, and after** the release.

The lesson **"Verifying Contracts During Staged Rollouts and Rollbacks"** belongs to the **API Observability and Operations** chapter of the **`INTEGRATION_API_FUNDAMENTALS`** module. Under the module's goal, an API is treated as a contract between systems, encompassing request–response, exchanged data, HTTP, errors, versioning, compatibility, security, reliability, and performance. This lesson focuses on an operational question: **how do we roll out an API version gradually, detect real contract drift, and preserve a safe rollback path while data and consumers are in motion?**

**After this lesson, learners will be able to:**

1. Distinguish **deploy**, **expose traffic**, **enable behavior**, and **publish contract**.
2. Build compatibility matrices across **old/new clients, providers A/B, payloads, states, and storage**.
3. Design **contract verification gates** for canary, blue-green, rolling updates, shadow traffic, and feature flags.
4. Combine **OpenAPI/schema diffs, provider conformance, and consumer-driven contract verification** with runtime checks.
5. Select **SLIs, guardrails, segmentation, sampling, traces, logs, and metrics** to catch contract bugs without leaking data.
6. Prepare rollbacks across **service code, API contracts, database schemas, message events, caches, and background workers**.
7. Write runbooks following **pause → diagnose → shift traffic → verify → recover data/side effects → resume**.
8. Test failure modes such as **timeout after commit, old clients encountering new enums, non-reversible migrations, and rollbacks while retries are in flight**.

> **Principle:** An API release is safe only when **both the forward path and the rollback path are verified for all consumers still under support**. Binary rollback does not equal contract rollback, business state rollback, or undoing side effects that already happened.

## 2. Which Contracts Must Be Verified in Operations?

An **API contract** is more than OpenAPI YAML. For an operation, consumers may depend on many properties:

| Component | Example | If changed wrongly during rollout |
| --- | --- | --- |
| URI and method | `POST /v1/orders` | 404/405 or wrong behavior |
| Request schema | `externalOrderId`, `items` | Old clients receive 400/422 |
| Response schema | `id`, `status`, `currency` | SDK fails deserialization |
| HTTP semantics | 201 + `Location` on sync create | Clients assume not created or mishandle |
| Error contract | 409/422 Problem Details | Clients retry wrongly or fail to display error |
| Authentication | OAuth scope `orders:create` | Previously valid tokens rejected |
| Authorization | Tenant ownership | Data leak or unexpected 403 |
| Idempotency | Same key and intent prevent duplicates | Duplicate orders/payments on retry |
| Caching | `ETag`, `Cache-Control`, `Vary` | Stale responses or mixed data |
| Pagination | Stable sort/cursor format | Duplicate or skipped items |
| Consistency | Read-after-commit | Clients see contradictory states |
| Async messages | `OrderCreated` event schema | Old workers fail to process |
| Nonfunctional behavior | Latency, quotas, deadlines | Clients time out despite schema-valid response |
| Evolution policy | Enum extensions, deprecation | Unrecognized breaking changes |

**Schema validation** catches many structural errors, yet cannot prove timing, permission, idempotency, or consistency rules. Conversely, measuring p95 latency alone does not prove bodies/schemas are right.

### 2.1. Distinguishing Four Layers of Protection

~~~text
Layer 1 — Specification:
  What is the OpenAPI/schema? Are there breaking changes?

Layer 2 — Implementation:
  Does the real server return the right status, headers, and body?

Layer 3 — Integration:
  Do old/new clients parse, retry, and handle errors properly?

Layer 4 — Operations:
  During 5%→25%→100% traffic and on rollback,
  does behavior stay compatible across all data/replicas/workers?
~~~

Without Layer 4, a contract test suite passing in a clean-room environment can still miss risks when **A and B run simultaneously against shared storage or the same event bus**.

### 2.2. Contracts Are Both Protocol and Lifecycle Commitments

An API can validly change representations in a new **`/v2`** version, yet if **`/v1`** remains under support commitments, having `/v1` traffic accidentally hit B and receive an incompatible response is still a bug. Verify **route/version negotiation** rather than testing only sample responses on the new endpoint.

## 3. Four Distinct States: Deploy, Route, Enable, and Publish

A team can deploy B without sending any requests to B. Or send 1% of requests while the new feature remains disabled. Or enable it internally while public docs still describe A.

| Activity | What changes? | Corresponding risk |
| --- | --- | --- |
| **Deploy** | Binary/container B is running | Migration/startup/worker side effects |
| **Route traffic** | A share of requests goes to B | Clients receive B responses |
| **Enable feature** | B runs the new logic branch | New data/events are created |
| **Publish contract** | Consumers are promised an interface | SDKs/docs and expectations shift |

A safe rollout generally **separates** these activities so teams can stop at crisp boundaries.

### 3.1. Deploying with Zero HTTP Traffic Can Still Cause Side Effects

B might start **schedulers, queue consumers, migrations, or cache warmers** upon startup; thus "0% HTTP traffic to B" **does not guarantee B has not written data**. Lock or coordinate background work per the release plan.

### 3.2. Feature Flags Do Not Replace API Versioning

A flag toggling a new **internal calculation** can switch on/off without altering wire contracts. Yet a flag changing **required request fields, response enums, or error semantics** becomes a breaking change for consumers unaware of that flag. Never use flags as an excuse to bypass versioning/compatibility policies.

### 3.3. Publishing Specs Too Early Can Break Clients

If developer portals/SDKs pull B's OpenAPI spec while production mostly runs A, new clients may send fields/operations A does not understand. Align **spec artifacts, SDKs, and deployment availability** with clear versioning/entitlements.

## 4. The N-1/N/N+1 Compatibility Model

Suppose:

- **P_A:** current provider version.
- **P_B:** new/canary provider version.
- **C_old:** older SDK/client still under support commitments.
- **C_new:** new SDK/client being released.
- **D_old:** legacy data/event format.
- **D_new:** data/events B may produce.

During rollout, multiple versions can coexist simultaneously:

~~~mermaid
flowchart LR
    CO["Old consumer"] --> GW["API Gateway / Router"]
    CN["New consumer"] --> GW
    GW --> PA["Provider A — stable"]
    GW --> PB["Provider B — canary"]
    PA --> DB[("Shared state / database")]
    PB --> DB
    PA --> MQ[("Queue / event stream")]
    PB --> MQ
    MQ --> WA["Old-version worker"]
    MQ --> WB["New-version worker"]
~~~

Minimum compatibility checks must cover **every edge that can actually occur** in the rollout topology, not just `C_new ↔ P_B`.

### 4.1. HTTP Contract Matrix

| Client | Provider A | Provider B | Meaning |
| --- | --- | --- | --- |
| `C_old` | Must keep working | **Must work** if `C_old` traffic reaches B | Backward compatibility |
| `C_new` | **Must work** if `C_new` traffic reaches A | Must work | Forward compatibility for mixed routing |
| `C_old` post-rollback | Must work even on `D_new` already written | No longer hits B, yet B's data remains | Rollback safety |
| `C_new` post-rollback | May fail if relying on B-only features | Works only if still routed to B | Requires version pinning/feature gating |

**Not every cell must be supported in every design.** If `C_new` deterministically routes only to B via tested version/feature negotiation, `C_new ↔ P_A` might be disallowed. Yet you must prove routing, retries, failovers, and rollbacks never accidentally create that pairing.

### 4.2. N-1 Compatibility Is a Policy, Not a Law of Nature

A product may support three generations of mobile clients, five partner generations, or enforce mandatory updates. Never assume every system needs only N-1. Base the matrix on **the actual set of supported clients**, release cadence, and deprecation schedules.

### 4.3. Consumers Are Not Only HTTP Applications

**Async workers, webhook receivers, event subscribers, ETL jobs, and SDKs** are all consumers. A producer rollback can break new consumers; an event emitted by B can reach an old worker after HTTP traffic has shifted back to A.

## 5. Baseline: Capturing the Exact Contract Currently Served

Before rollout, establish an **immutable versioned baseline** for the public contract and committed behavior.

~~~text
release/
  contract_id: orders-api-v1.8
  spec_sha256: <hash-of-approved-openapi>
  server_build: orders-service-A
  supported_clients: partner-sdk-v1.3+, mobile-v4.2+
  schema_migration_state: expand-ready
  event_schema_versions: [1, 2]
  release_notes: approved
~~~

This is an **illustrative manifest**, not a mandatory config format. Hashes pinpoint which spec artifact was approved; never use a mutable `"latest"` URL as your sole baseline.

### 5.1. What Should a Baseline Contain?

- Published OpenAPI/API schema artifact.
- Sample requests/responses and HTTP status/error catalogs.
- Security schemes, scopes, and tenant authorization expectations.
- Supported client SDK versions; consumer contract pacts if used.
- Behavioral tests for retries, idempotency, pagination, concurrency, and timeouts.
- Database/event schema compatibility promises.
- Operational SLOs/SLIs, baseline traffic composition, guardrail thresholds.
- Build/deployment identifier of A and config/flag states.
- Tested rollback procedures and irreversibility conditions.

### 5.2. Do Not Treat All Current Live Traffic as "Correct"

Production might currently harbor a known bug. The baseline is the **promised contract and approved state**, plus documented known deviations; never silently edit the spec to match a bug without reviewing consumer impact.

### 5.3. Snapshots Must Describe Behavior Beyond Schema

OpenAPI diffs can miss changes to default sorting, quotas, `Retry-After`, duplicate semantics, or latency. Add **semantic regression tests** and operational runbooks to the release baseline.

## 6. Designing Contract Verification Gates

A gate is an explicit condition to **proceed**, **hold**, or **roll back**—not merely a human "approve" button.

~~~mermaid
flowchart TD
    S["Spec + code PR"] --> G1{"Spec lint + breaking diff"}
    G1 -->|Fail| STOP["Reject / redesign"]
    G1 -->|Pass| G2{"Provider+consumer tests"}
    G2 -->|Fail| STOP
    G2 -->|Pass| PRE["Deploy B dark / zero-traffic"]
    PRE --> G3{"Smoke + migration/worker gates"}
    G3 -->|Fail| RB["Pause / rollback plan"]
    G3 -->|Pass| C1["Canary 1-5% with guardrails"]
    C1 --> G4{"Contract SLI + error + latency"}
    G4 -->|Fail| RB
    G4 -->|Pass| C2["Controlled traffic ramp"]
    C2 --> G5{"Stable over observation window"}
    G5 -->|Fail| RB
    G5 -->|Pass| ALL["Full rollout + post-release verification"]
~~~

### 6.1. Pre-Merge Gates

- Parse and validate document/spec.
- Lint schemas, naming, security/response descriptions.
- Breaking-change diff against the **published baseline**.
- Examples satisfy schemas; required/nullable/enums have tests.
- Contract owner and consumer reviews for public changes.
- Owned migration/schema/flag/rollback plan.
- Security/privacy changes reviewed.

### 6.2. Pre-Traffic Gates

- Provider tests run against build B (not mocks alone).
- `C_old ↔ P_B` and all supported matrix pairs verified.
- Expand schema migrations completed while A still operates.
- Workers, queue consumers, and event schema registries compatible.
- Feature flags in intended state, not yet emitting data A cannot read.
- Readiness/healthchecks, downstream credentials/capacity verified.
- Canary segmentation and traffic-routing rollback paths ready.

### 6.3. In-Flight Traffic Gates

- Zero **breaking runtime contract violations**.
- No significant rise in **consumer parsing/deserialization errors**.
- 4xx/5xx error rates classified accurately by cause.
- Latency, saturation, retries, and queue lag within budget.
- Zero violations of authorization, data integrity, or idempotency.
- Metrics carry version/route/tenant cohort labels without leaking PII.

### 6.4. Pre-Full-Rollout and Release-Closure Gates

- Representative request counts across critical endpoints.
- High-risk clients/cohorts observed.
- Backward/forward compatibility proven during mixed-version window.
- No unplanned irreversible schema migrations executed.
- Portal-published spec matches live deployment.
- Post-rollout review conducted and **rollback window** defined.

## 7. Staged Release Strategies

### 7.1. Rolling Update

Replaces A instances gradually with B, leaving both A and B live simultaneously. **Testing mixed-version behavior** against shared storage, caches, and queues is mandatory.

Even a stateless API can send an initial request to A and its retry to B, or a GET to B and the next PATCH to A. If contracts between versions are incompatible, rolling updates create hard-to-reproduce bugs.

### 7.2. Blue-Green

Maintains **blue (A)** and **green (B)** environments. Switch routing once green passes gates; roll back by switching back to blue. Yet if both share the same database, event bus, and cache, switching routes **does not revert mutated state**.

If blue and green use separate databases, data synchronization, dual writes, cutover, and consistency become far more complex; never assume "blue-green means zero-risk rollback."

### 7.3. Canary

Routes a small share of traffic to B before ramping up. Example:

~~~yaml
# Vendor-neutral illustrative config; not a valid Kubernetes manifest.
rollout:
  service: orders-api
  stable: A
  canary: B
  steps:
    - weight_percent: 1
      verify: [contract_errors, 5xx, p95_latency]
    - weight_percent: 5
      verify: [consumer_errors, authorization, idempotency]
    - weight_percent: 25
      verify: [latency, capacity, queue_lag]
    - weight_percent: 50
      verify: [full_sli_panel, business_outcomes]
    - weight_percent: 100
      verify: [post_release_monitoring]
  on_fail: stop_and_run_rollback
~~~

Weights 1/5/25/50/100% are examples; choose based on risk, baseline volume, and rollback ability. **No percentage by itself guarantees a safe canary.**

### 7.4. Feature Flags / Progressive Exposure

Uses per-tenant/cohort flags to enable B's behavior for prepared, compatible groups. Avoid using flags to change wire contracts without **version negotiation**. When disabling a flag, ensure data/side effects already written by B remain processable.

### 7.5. Dark Launch / Shadow Traffic

Copies requests to B to inspect behavior **without returning B's responses to clients**. To stay safe, shadow traffic must **cause zero business side effects** or run isolated (no real charges, no emails, no inventory mutations).

Shadowing is useful for comparing **response schemas, latency, and error mapping** on near-real data, yet has limits:

- B's responses can differ due to non-deterministic state/time/IDs.
- Calling live downstreams can incur fees or mutations.
- Personal data must remain protected.
- Does not verify client behavior when actually consuming B's responses.
- Mirroring traffic adds extra resource cost.

### 7.6. Strategies Do Not Replace Contracts

Canaries test **reactions on sampled traffic**; blue-green gives **fast route switching**; feature flags toggle **behavior**; shadowing lets you **observe without serving clients**. None replace **schemas, semantic tests, and backward-compatible data evolution**.

## 8. Canary Cohorts and Non-Uniform Traffic

A 5% request canary often does not represent 5% of **users or partners**. If load balancers pick per request randomly, one tenant can hit both A and B inside the same workflow.

### 8.1. Random-Per-Request vs. Sticky Cohorts

- **Random per request:** exposes mixed-version bugs, yet complicates tracing user journeys and adds noise to error rates.
- **Stable cohort by tenant/client ID:** tests end-to-end experiences for specific groups and toggles cleanly, yet may be biased if the cohort is unrepresentative.
- **Route by API version:** aligns with contracts when version negotiation exists, yet requires verifying failover/retries do not break pinned versions.

Never put raw user IDs, emails, or tokens into metric labels; use **non-identifying cohort IDs** or controlled tags.

### 8.2. Low Traffic Does Not Mean Enough Testing

If a rare endpoint receives one request per hour, a 1% canary barely touches it. Use **synthetic contract probes** and controlled staging replays. Meanwhile, sensitive routes like payments generally demand tighter gates than health endpoints.

### 8.3. Multi-Operation User Journeys

A workflow might run:

~~~text
POST /v1/orders -> GET /v1/orders/{id}
   -> PATCH /v1/orders/{id} -> webhook OrderConfirmed
~~~

If POST hits B while GET/PATCH hit A, new data can trigger failures. Run end-to-end tests across **realistic route combinations** under mixed traffic, not just isolated endpoints on B.

## 9. Orders API Example: Safe Changes vs. Dangerous Changes

Suppose current contract A:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: key-p42

{"externalOrderId":"P-42","items":[{"sku":"sku_1","quantity":2}]}
~~~

Result:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json

{"id":"ord_42","status":"CREATED","items":[{"sku":"sku_1","quantity":2}]}
~~~

B needs to add **`deliveryInstructions`** to display warehouse notes. A relatively safe approach:

- B **still accepts A requests** lacking `deliveryInstructions`.
- B keeps the new field **optional**, preserving meanings of existing fields.
- If responses add an optional field, evaluate clients using strict JSON parsing.
- A can **safely ignore** the new field when reading storage, or storage schemas avoid exposing differences that crash A.
- Establish migration/worker policies before B begins saving or emitting new data.

### 9.1. Breaking Change Example: Required Field

B makes **`deliveryInstructions`** mandatory:

~~~json
{
  "externalOrderId": "P-42",
  "items": [{"sku": "sku_1", "quantity": 2}],
  "deliveryInstructions": "Drop at receiving dock"
}
~~~

Old clients omitting this field get rejected. A canary can spot rising 422s on B, yet if only new partners are in the canary cohort, `C_old` errors remain hidden. **Never treat "request matches the new OpenAPI schema" as proof of backward compatibility.**

### 9.2. Breaking Change Example: Status Code

A returns **`201 Created`**; B changes to **`202 Accepted`** for async execution. This is more than adding a field: old clients may expect `Location` to point to the created resource, whereas B now returns a job status URL. Requires versioning/opt-in, a mapping adapter, or an approved migration.

### 9.3. Breaking Change Example: Enum

A returns only:

~~~json
{"status":"CREATED"}
~~~

B might return:

~~~json
{"status":"PARTIALLY_FULFILLED"}
~~~

A new JSON Schema enum may be valid for B while **an older SDK with a closed enum** fails. Evolvable enums require upfront contract guarantees and client fallbacks; you cannot declare enum expansion universally non-breaking.

### 9.4. Data Compatibility Example During Rollback

If B writes `PARTIALLY_FULFILLED` into the DB and A cannot read it, routing back to A still fails. Pick one of these strategies:

1. **Hold off writing the new state** until the rollback window closes.
2. Upgrade A beforehand to **read and handle safely** the new value without breaking public behavior outside policy.
3. Persist in a compatible intermediate representation and map on read/write.
4. Prepare a verified **data repair/forward-fix** plan with auditing and zero business loss.

Never blindly **revert `PARTIALLY_FULFILLED` back to `CREATED`** if partial fulfillment actually occurred; that corrupts business facts for deployment convenience and risks duplicate shipments.

## 10. Distinguishing Static Contract Tests from Execution Tests

### 10.1. Pre-Deployment OpenAPI Diff

Compare public specs A and B to catch:

| Change | Risk |
| --- | --- |
| Adding a required request property | Old clients lack the field |
| Removing an operation | Old callers get 404/405 |
| Changing type from string to integer | Serialization/SDK breakage |
| Adding a response enum value | Closed-enum clients break |
| Changing 201 to 202 | Workflow and retries differ |
| Changing auth scopes | Old clients lose access |
| Changing error codes/content types | Error handlers break |
| Changing pagination/cursor schemas | Sync skips/duplicates items |
| Removing or changing required response properties | Deserializers fail |

Spec diff tools miss many business semantics. Manually review **default sorting, idempotency, state machines, timeouts, authorization, and side effects** beyond schemas.

### 10.2. Provider Contract Tests Against B

~~~text
Given C_old-compatible create-order request
When routed to provider B
Then 201 + Location + response Order schema A-compatible
     AND business mutation is valid

Given validation error quantity=0
When routed to B
Then expected 4xx + Problem Details as published
     AND no incorrect side effects

Given caller from another tenant
When GET order
Then cannot obtain protected resource/data
~~~

### 10.3. Consumer Verification

Run all still-supported SDK/client versions against B, not just the newest SDK. Provider conformance can PASS OpenAPI B while `C_old` still fails if prior real-world behavior relied on guarantees beyond the spec.

### 10.4. Runtime Contract Assertions

During canaries, measure sampled conformance: **status/Content-Type/missing schema fields**, without logging full PII-bearing bodies. Run checks at gateways/sidecars/test clients depending on architecture, accounting for overhead and schema versions.

### 10.5. Never Substitute Mocks for Real Providers

Mocks generated from spec B return ideal samples, while B's real gateway might return 422 HTML or omit `Location`. Test the **real HTTP path across required layers**.

## 11. Designing API Contract SLIs During Canaries

An SLI (**Service Level Indicator**) measures live behavior. HTTP 5xx rate is a useful SLI, yet cannot determine whether a contract change broke consumers.

### 11.1. SLIs to Separate

| Group | Example | What it detects |
| --- | --- | --- |
| **Provider conformance** | Rate of responses violating schema/status/media type | Provider drifts from public spec |
| **Consumer deserialization** | SDK enum/type parse errors | Old clients cannot read B |
| **Validation errors** | 400/415/422 rate on requests valid under A | Breaking input contract |
| **Authorization** | Segmented 401/403/404 spikes | Scope/tenant policy shifts |
| **Domain conflicts** | Unexpected 409/412 growth | State/precondition drift |
| **Transport/system** | 5xx, connection resets, timeouts | Availability/regressions |
| **Latency** | p50/p95/p99 by operation | Caller deadlines |
| **Retry amplification** | Attempts per logical operation | Idempotency/reliability regressions |
| **Business outcomes** | Order create success/duplicate rates | Wrong side effects |
| **Event consumers** | Deserialization failures, DLQ, lag | Async contract breakage |
| **Data rollback compatibility** | Count of B records A cannot read | Rollback safety |
| **Security** | Denied accesses and suspected cross-tenant exposure | Privacy/authorization regressions |

### 11.2. Use the Right Denominator

Overall 422 rates can rise simply because B happens to receive more pre-existing bad requests. To conclude "B broke the request contract," slice by **operation, client version, tenant cohort, and request shape class** and compare against control A, rather than service-wide totals.

Example:

~~~text
request_contract_rejection_rate(B, POST /orders, old-sdk)
  = old-sdk requests rejected for shape on B
    / total old-sdk POST /orders requests to B

control:
request_contract_rejection_rate(A, POST /orders, old-sdk)
~~~

Compare the two rates only when traffic composition is similar or stratified/adjusted for differences.

### 11.3. Not Every 4xx Is Caused by the Release

- Clients sending malformed JSON normally trigger 400.
- Callers passing invalid quantities normally trigger 422.
- Expired tokens normally trigger 401.
- Concurrent edits on the same order normally trigger 409/412.

Maintain **contract error codes** and context to distinguish **expected rejections** from **new incompatibilities**. Never treat every 4xx as a backend bug or ignore all 4xx when grading a rollout.

### 11.4. Small Denominators and Premature Conclusions

A canary with 20 requests cannot prove a 0.1% bug will not happen. Low-traffic stages may need:

- Longer observation windows.
- Synthetic probes exercising rare operations.
- Offline consumer verification.
- Controlled high-risk cohort selection.
- **Manual gates** when business risk is high and statistics are insufficient.

Never pick percentage/sample thresholds just because they are easy to configure; tie them to **traffic volume, effect size, false-positive/false-negative costs, and SLOs**.

## 12. Versioned Metrics and Query Examples

An illustrative metric set:

~~~text
http_server_requests_total{service="orders",route="/v1/orders",method="POST",status="201",version="A"}
http_server_request_duration_seconds_bucket{route="/v1/orders",version="B",le="0.5"}
api_contract_violation_total{route="/v1/orders",version="B",kind="response_schema"}
api_client_deserialization_error_total{client_family="mobile",client_version="4",provider_version="B"}
api_logical_operation_total{operation="create_order",outcome="committed",version="B"}
api_idempotency_duplicate_total{operation="create_order",version="B"}
api_worker_message_decode_error_total{event="OrderCreated",worker_version="A"}
~~~

These are **hypothetical names and labels**, not default metrics across frameworks. Production instrumentation requires **ownership, cardinality budgets, and privacy reviews**.

### 12.1. Comparing 5xx Rates by Version

Illustrative PromQL query (assuming **`http_server_requests_total`** exists with the labels above):

~~~promql
sum by (version) (
  rate(http_server_requests_total{
    service="orders",
    route="/v1/orders",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (version) (
    rate(http_server_requests_total{
      service="orders",
      route="/v1/orders"
    }[5m])
  ),
  0.000001
)
~~~

Dividing by **`version`** compares B against A, though confidence/sample size and traffic stratification still matter.

### 12.2. Contract Violation Rate by Route/Version

~~~promql
sum by (version, route) (
  rate(api_contract_violation_total{
    kind=~"response_schema|status_not_documented|content_type"
  }[5m])
)
/
clamp_min(
  sum by (version, route) (
    rate(http_server_requests_total{
      service="orders"
    }[5m])
  ),
  0.000001
)
~~~

If sampling validates only 10% of responses, **the denominator must match the actually inspected responses**, or metrics must be interpreted as observation frequencies rather than claiming "fraction of all responses." The formula above illustrates 100% response validation with one violation emitted per policy; do not apply it verbatim to sampled data.

### 12.3. p95 Latency by Version

~~~promql
histogram_quantile(
  0.95,
  sum by (version, le) (
    rate(http_server_request_duration_seconds_bucket{
      service="orders",
      route="/v1/orders"
    }[5m])
  )
)
~~~

p95 is sensitive to request mix; a version receiving heavier requests shows higher p95 even if code is not slower. Compare across **route, method, request size/cost class, and cohort**.

### 12.4. Labels to Avoid

Avoid **`user_id`, `email`, `order_id`, raw `tenant_id`, full request path, `trace_id`, `Idempotency-Key`, bearer tokens** as metric labels. They cause **cardinality explosions** and can leak data. Use bounded route templates, status classes, versions, client families, and cohorts.

### 12.5. Example Thresholds Are Not Industry Standards

A rollout plan might specify:

~~~yaml
# Proposed gate example; calibrate against real baselines and SLOs.
guardrails:
  response_contract_violation:
    max_count: 0
  unauthorized_data_exposure:
    max_count: 0
  canary_5xx_rate:
    relative_increase_vs_control: 0.50
    absolute_increase_fraction: 0.002
  p95_latency:
    max_relative_increase_vs_control: 0.20
  minimum_sample_size_per_critical_route: 100
  on_insufficient_data: pause_for_manual_review
~~~

A contract violation impacting security or data loss must **halt immediately** even before hitting sample minimums; latency/5xx thresholds depend on SLOs and traffic. **Never treat illustrative numbers as default recommendations.**

## 13. Tracing: Following a Request Across A/B and Downstreams

Metrics show trends; **distributed tracing** pinpoints where a failure happened.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Old Client SDK
    participant G as Gateway
    participant B as Orders B canary
    participant DB as Database
    participant W as Worker A
    C->>G: POST /orders (traceparent)
    G->>B: Route canary + trace context
    B->>DB: Commit new order state
    DB-->>B: Committed
    B-->>G: 201 + new JSON status
    G-->>C: 201 response
    Note over C: SDK fails parsing enum
    B-->>W: Async event v2
    Note over W: Worker A fails decoding event
~~~

In server traces, B may report 201 success; the deserialization failure happens **after the client receives the body**. Client-side telemetry/consumer verification is therefore needed alongside server traces.

### 13.1. Useful Span Attributes

- **`service.name`**, **`service.version`**, or deployment revision.
- HTTP method, route template, status code.
- Negotiated API/contract version.
- Feature flag or non-sensitive **cohort ID**.
- Stable operation kind, message schema version.
- Error category **`contract_error` / `auth_error` / `timeout`** instead of raw contents.
- Trace context linking gateway, provider, DB, and workers where permitted.

### 13.2. Correlation IDs Differ from Trace IDs

An API can emit **`X-Request-Id`** so customers can report errors; distributed tracing typically uses **W3C Trace Context `traceparent`** to link spans. Both can work together; do not assume clients understand internal trace IDs unless intentionally published.

### 13.3. When Must Payloads Never Be Logged?

Never log full `Authorization` headers, cookies, credit cards, buyer details/addresses, request bodies, or response bodies into trace attributes by default. When debugging schema mismatches, log sanitized **`operationId`, JSON Pointer path, violation keyword, and schema version**.

### 13.4. One Bug Can Span Multiple Services

If B emits a new event schema that worker A cannot decode, the HTTP API's spans and metrics may still look successful. Extend telemetry **end-to-end through async consumers**, never concluding safety from the initial HTTP trace alone.

## 14. Logs: Aiding Diagnosis Without Creating Security Risk

A structured contract violation log:

~~~json
{
  "event": "api_contract_violation",
  "service": "orders",
  "serviceVersion": "B",
  "contractVersion": "orders-api-v1.8",
  "route": "/v1/orders",
  "method": "POST",
  "responseStatus": 201,
  "violation": "missing_required_response_property",
  "schemaPointer": "#/components/schemas/Order/required",
  "instancePointer": "/createdAt",
  "requestId": "req_demo_42",
  "cohort": "canary-group-1"
}
~~~

This sample log **contains no bodies, tokens, or real customer identifiers**. Identifiers in examples must never be treated as documentation of real system IDs.

### 14.1. Errors Need Machine-Readable Codes

Error groups can include:

- **`REQUEST_SCHEMA_REJECTED`**: invalid input shape.
- **`RESPONSE_SCHEMA_VIOLATION`**: provider returned mismatched output.
- **`UNDOCUMENTED_STATUS`**: status outside the contract.
- **`ERROR_CONTENT_TYPE_MISMATCH`**: wrong 4xx/5xx media type.
- **`CLIENT_DESERIALIZATION_FAILURE`**: SDK failed to parse response.
- **`EVENT_SCHEMA_DECODE_FAILURE`**: worker failed to parse event.
- **`ROLLBACK_READ_INCOMPATIBLE`**: A cannot read data written by B.

This vocabulary is illustrative only; teams need a **versioned catalog and deduplication rules** so metrics stay stable.

### 14.2. What Data Should Be Logged for Investigation?

At minimum:

~~~text
timestamp, service, deployment/version, route, operation ID,
response status, error category, contract version,
request/correlation ID, synthetic/cohort source, severity
~~~

For user data or transaction IDs, store them in dedicated compliant audit systems and reference them under access control; never put them directly into labels/public logs.

### 14.3. Log Volume When a Canary Fails

A response schema bug can emit a log per request. Use sampling/rate limiting or aggregation while keeping accurate counts so logging pipelines do not overload. When sampling, **do not infer exact counts from saved logs** without an independent counter.

## 15. Comparing Canary to Control: Avoiding False Conclusions

A rollout might be halted because B randomly received heavier requests while A got light ones, or because canary sample counts were too small to spot real bugs.

### 15.1. Compare Equivalent Populations

Group by:

- Method and route template.
- Client family/version.
- API contract/feature version.
- Request size/complexity class (without logging payloads).
- Authenticated vs. anonymous traffic where meaningful.
- Routing cohort/region/zone if relevant.
- Sync vs. async execution and data states.

**Never use raw tenants as high-cardinality metric labels**; classify into approved cohorts instead.

### 15.2. Severe Failures Differ from Statistical Noise

One trace/probe showing **`P_B` returned Tenant A's data to Tenant B** is critical evidence requiring an immediate pause. Never wait for p-values or 1,000 samples. Meanwhile, a 5% p95 uptick may warrant closer statistical evaluation before rolling back.

### 15.3. Exogenous Noise

A slow downstream payment provider affects both A and B. Comparing **control A** over the same window separates release bugs from shared outages—though if B calls a new downstream, B carries distinct dependency risk. Always frame conclusions within a causal model, not just two charts side by side.

### 15.4. Canary Success Must Have Testable Meaning

Never define `"no alerts for 10 minutes"` as absolute success. Specify **sufficient requests across which endpoints, which client versions, which semantic probes ran, and zero critical violations**.

## 16. Designing Release Metadata and Linking Artifacts

An illustrative release manifest:

~~~yaml
release:
  service: orders-api
  deployment_id: orders-B-2026-11-27
  image_digest: sha256:<image-digest>
  openapi_contract_id: orders-api-v1.8
  openapi_digest: sha256:<contract-digest>
  compatible_previous_contract: orders-api-v1.7
  database_state: expanded
  event_versions_consumed: [1, 2]
  event_versions_produced: [1]
  flags:
    partial_fulfillment: false
  routing:
    canary_percent: 5
  rollback:
    target_deployment: orders-A-2026-11-20
    target_database_state: expanded
    target_event_versions: [1]
~~~

Distinguish:

- **Contract version**: artifact promised to consumers.
- **Build/deployment version**: executable code.
- **Database migration version**: what storage currently holds.
- **Event schema version**: what messages carry.
- **Feature flags**: which behaviors are turned on.
- **Routing state**: who receives traffic.

**Never infer all versions from a single `"1.8.0"` string.** Multiple builds can implement one public contract, or one build can serve multiple contract versions.

### 16.1. Gates Only Compare Meaningfully When True Versions Are Known

If B runs schema 1.8 while a synthetic probe runs 1.7, a failure must be diagnosed as a **backward-compatibility violation**, never "fixed" by updating the probe to 1.8 to turn the gate green.

### 16.2. Do Not Trust Portal "Latest" URLs

Spec docs at a `latest` URL can update ahead of the backend. Every release/probe must pin **immutable approved spec IDs/hashes** to verify exact commitments at that point in time.

### 16.3. Tracing Releases Across Environments

One build may traverse dev → staging → canary → production with different configs. Identical container images do not guarantee identical behavior when auth, feature flags, DB migrations, CDNs, and event workers differ. Attach **config/feature-state snapshots** (excluding secrets) to release audits.

## 17. API Compatibility While Multiple Versions Run Concurrently

### 17.1. Providers Must Accept Legacy Requests While Legacy Clients Are Supported

Suppose A accepts:

~~~json
{"externalOrderId":"P-42","items":[{"sku":"sku_1","quantity":2}]}
~~~

B requires:

~~~json
{"externalOrderId":"P-42","items":[{"sku":"sku_1","quantity":2}],"warehouseId":"W-1"}
~~~

and marks `warehouseId` required. `C_old`, unaware of the new field, repeatedly hits 422 once B enters canary. For a smooth rollout, **`warehouseId` should stay optional, use a clear server-side default, or use `/v2`/opt-in**, depending on domain semantics.

### 17.2. New Clients May Hit Old Servers

If `C_new` sends **`warehouseId`** to A, A may reject unknown fields. To prevent that, let `C_new` enable the new behavior only when guaranteed to route to B, or use **feature negotiation/capability discovery**, compatibility adapters, and fallbacks. Never think only about B's backward compatibility while forgetting **forward request compatibility** during mixed deployments.

### 17.3. Query Parameters, Sorting, and Cursors

A canary changing default list sorting can produce duplicate or skipped items across pages if page 1 hits A and page 2 hits B. Keep sorting/cursor contracts stable; if cursors encode schema versions, A and B must both decode them while coexisting, or routers must pin the reading session.

### 17.4. Caching and Response Validators

The same `/v1/orders/{id}` URL can be cached by CDNs/browsers. If B alters the representation yet `ETag` or **`Vary`/cache keys** fail to distinguish variants, clients receive incompatible bodies. Route rollbacks do not automatically purge cached B responses. Match `Cache-Control` to data semantics, plan cache purges if needed, and prevent shared caches from leaking tenant data.

### 17.5. Authn/Authz Compatibility

B might add a mandatory scope **`orders:read:v2`**, causing existing tokens to lose access. Canary dashboards will show rising 403s while 5xx stays 0. Review scopes/deprecations, declare security in OpenAPI, and test tenant-level auth before release.

### 17.6. HTTP Preconditions and Retries

If B alters ETag formatting or version semantics, A must safely handle conditional requests carrying validators B issued when clients retry after rollback. A client holding `If-Match` from B may hit A next; if A treats the tag as invalid and performs an unconditional write, concurrency breaks. **Validators are opaque**; servers must enforce preconditions or reject safely, never skipping the check.

## 18. Database Expand–Migrate–Contract to Support Rollbacks

This is one of the most critical parts of staged rollouts. If B immediately demands a new database schema and drops columns A relies on, rolling back to A fails.

### 18.1. Common Safe Ordering

~~~mermaid
flowchart TD
    A["Old DB schema + provider A"] --> E["EXPAND: add compatible storage/read support"]
    E --> R["Deploy A' able to read both old and new shapes"]
    R --> B["Deploy B canary without emitting incompatible new data"]
    B --> M["MIGRATE: backfill, verify, bound new writes"]
    M --> F["Enable B behavior after suitable rollback window"]
    F --> C["CONTRACT: clean up old fields/rules once all consumers upgraded"]
~~~

This model illustrates a common path. Each step must match your specific database, zero-downtime capabilities, indexes, write load, and rollback strategy.

### 18.2. EXPAND: Additive Changes

For instance, A uses **`customer_note`**, and B wants to add **`delivery_instructions`**.

~~~sql
-- PostgreSQL example; evaluate locks/runtime before production.
ALTER TABLE orders
ADD COLUMN delivery_instructions TEXT NULL;
~~~

A usually continues working with an added nullable column. Never assume every `ALTER TABLE` is free or zero-lock; measure real migration risks.

### 18.3. DUAL READ / ADAPTER: Both Formats Handled

During transition:

~~~text
A-compatible reader:
  read legacy note fields
  tolerate expanded schema and unknown optional metadata

B reader:
  prefer delivery_instructions if present
  otherwise map from customer_note when business semantics match
~~~

**Map two fields only when business semantics are genuinely equivalent.** Never coalesce blindly if fields mean different things or if null/empty/missing carry distinct meanings.

### 18.4. MIGRATE: Backfill Without Overloading Production

A large backfill can:

- Lock rows and raise query latency.
- Generate heavy logs/replication lag.
- Contend for resources with the canary.
- Trigger false positives in 5xx/p95.
- Fire event listeners if poorly implemented.

Use batch sizing, retry policies, transaction boundaries, observability, and cutover criteria. Backfills must be **idempotent, resumable**, and safely stoppable.

### 18.5. CONTRACT: Drop Legacy Paths Only When A Rollback Is No Longer Needed

Only after all clients/providers/workers have adapted, the rollback window has closed, and data/usage are audited should old columns/constraints be dropped via their own change process. Dropping columns while A could still be rolled back destroys the safe rollback path.

### 18.6. "Down Migrations" Are Not Always Right

Running reverse migrations can **delete newly created data or break business invariants**. Often the right rollback is **rolling back binaries while keeping the expanded DB**, or performing a controlled **forward-fix**, rather than dropping new schema objects to mimic an old snapshot.

## 19. Data Shape, Enum, and State-Machine Compatibility

A database schema may remain technically readable while domain code A fails to understand new values.

### 19.1. New State Example

~~~text
A states: CREATED -> CONFIRMED -> CANCELLED
B adds:   CREATED -> PARTIALLY_FULFILLED -> CONFIRMED
~~~

If B persists `PARTIALLY_FULFILLED` and traffic rolls back to A, A may:

- Throw an unknown enum exception.
- Mis-map it to `CREATED` and re-run fulfillment.
- Hide the order from UIs.
- Trigger invalid state transitions.
- Emit broken webhooks.

### 19.2. Before Emitting a New State

You must:

1. Deploy an A-compatible reader or feature flag ensuring no new state is written during the rollback window.
2. Test **A reading `D_new`** with fixtures and data migration tests.
3. Check impact on queue workers, reporting, search indexes, and exports.
4. Test mid-workflow rollback recovery.
5. Identify **irreversible points or forward-fix needs** once new states trigger external effects.

### 19.3. Never Revert an Occurred Event to an Old State Just to Swap Code

If an order has already partially shipped, rewriting it to unshipped risks double shipments. **Data correctness outweighs deployment convenience.** Use audit/event history, justified compensation, or upgrade older software to tolerate new states safely.

### 19.4. Feature Flags Should Gate Writers Before Readers

A useful rollout pattern lets all live versions **read** new data formats before enabling B to **write** new data formats. Only then enable writer flags cohort by cohort. This makes rollbacks far more reliable, provided A was deployed with compatible readers first.

## 20. Event Schemas and Workers During Rollouts/Rollbacks

An HTTP contract may stay unchanged while provider B emits an **`OrderConfirmed` event** with a new required field. Worker A consuming that event will fail.

### 20.1. Event-Contract Compatibility

~~~json
{
  "eventType": "OrderConfirmed",
  "eventVersion": 1,
  "eventId": "evt_42",
  "orderId": "ord_42",
  "confirmedAt": "2026-11-27T10:15:30Z"
}
~~~

If B wants to add **`warehouseId`**, consider:

- Adding it as an optional field that old consumers safely ignore.
- Publishing a new event version on a versioned channel/topic or via version negotiation.
- Upgrading consumers before producers emit incompatible events.
- Configuring consumer parsers with appropriate unknown-field tolerance.
- Never changing the meaning of an `eventType` under the same version.

### 20.2. Stopping Producer B Does Not Erase Events B Already Emitted

After rolling back B → A, new events may still sit in:

- Queue partitions.
- Dead-letter queues.
- Retry schedulers.
- Unpublished outboxes.
- External webhook delivery queues.
- Consumer lag backlogs.

**Rollback paths must cover draining, version-aware consumers, dead-letter triage, and deduplication**, not just HTTP routing changes.

### 20.3. Delivery Semantics and Duplicates

Consumers can receive the same event multiple times. During B rollouts and rollbacks, retries and restarts increase duplication risk. Use **`eventId`/idempotent consumers** and proper transactions; schema validation alone does not prevent double processing.

### 20.4. Webhook Receivers Are Public Consumers

Partners receiving webhooks may not yet handle new event version parsers. If the provider enables a new event type/status for a cohort, ensure receivers have opt-in/versioning or fallbacks. Do not rely on "we updated OpenAPI" if event contracts live in separate **AsyncAPI/schema registry/webhook docs**.

### 20.5. Checking Queue Worker Readiness

A deployment of B can emit events while worker A is still live. Gates should test:

~~~text
Given an event produced by B's enabled feature
When worker A (still deployed) consumes it
Then either:
  worker A handles it safely as promised,
  OR routing/partitioning guarantees A never receives it,
  AND rollback plan accounts for queued events already produced.
~~~

## 21. Retries, Idempotency, and Mid-Flight Rollbacks

A client sends POST to B, B commits yet loses the response; the client retries after traffic has already rolled back to A.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant GW as Gateway
    participant B as Provider B
    participant A as Provider A
    participant S as Operation store
    C->>GW: POST /orders, Idempotency-Key=K
    GW->>B: Route canary
    B->>S: Record K + create ord_42 (commit)
    Note over B,C: HTTP response lost
    GW-->>C: Timeout
    Note over GW: Rollback traffic B → A
    C->>GW: Retry POST /orders, Idempotency-Key=K
    GW->>A: Route stable
    A->>S: Lookup K
    S-->>A: Existing operation result ord_42
    A-->>C: Safe duplicate response per contract
~~~

If A and B use **different operation stores, different payload fingerprint algorithms, or different `Idempotency-Key` scopes**, A could create **`ord_43`** despite the same key. That is a contract and side-effect failure, not merely a response schema bug.

### 21.1. Idempotency Behavior Must Be Bidirectionally Compatible

- **Key scope**: scoped by tenant/principal/operation, never colliding unexpectedly.
- **Fingerprint**: equivalent payloads match identically, even with new optional fields.
- **Retention**: intent records live long enough across retry windows and rollbacks.
- **Replay outcome**: A distinguishes completed, in-flight, conflict, and unknown.
- **Storage atomicity**: persisting operation records and business mutations uses consistent mechanisms.
- **Partial completion**: retries after network drops never spawn new side effects.

### 21.2. Do Not Use HTTP 412 Alone to Assume the Prior Request Failed

If B succeeded a PATCH with **`If-Match: "v7"`**, and the client retries to A seeing `v8`, A returns **`412`**. That does not say who created `v8`. Query operation/idempotency records or reconcile by business identifiers rather than blindly retrying with wildcards and overwriting.

### 21.3. Rollbacks Must Preserve Data for Reconciliation

Dropping operation record tables "to match the old version" destroys proof of committed requests. During rollbacks, **preserving dedup state and audit trails** is essential for safety; if impossible, halt writes and investigate instead of continuing automatically.

### 21.4. Partial Rollbacks and Split Brain

While some B pods have not drained or B queue consumers remain active, both A and B can emit side effects. Verify **actual routing weights, active replicas, worker leases/partitions, and in-flight requests**, never trusting a deployment dashboard showing "100% A" blindly.

## 22. Rollback Is Not a Universal Undo Button

Distinguish every target that might need rollback:

| Component | Possible rollback mechanism | Conditions/hazards |
| --- | --- | --- |
| **HTTP routing** | Shift canary weight to 0 | In-flight connections/requests still draining |
| **Application code** | Deploy/re-route to A | A must understand new data |
| **Feature behavior** | Disable flag | Already-written data/events remain |
| **API spec/docs** | Keep public contract aligned with reality | Do not retract promises made to clients hitting B |
| **SDK distribution** | Halt/patch distribution | Cannot immediately recall installed SDKs |
| **Database schema** | Keep expanded schema or planned migration | Dropping columns causes data loss/long locks |
| **Database data** | Audited repair/compensation | Never arbitrarily undo business facts |
| **Cache/CDN** | Purge or bump key/version | B's cached items may persist until TTL |
| **Queues/events** | Keep consumers compatible, drain/replay | Already-published B events cannot be "unpublished" |
| **Webhooks** | Stop new version, send compensation if domain allows | Receivers already acted on side effects |
| **Security config** | Revoke/restore per policy | Never restore compromised credentials |
| **Billing/payments** | Reconcile and compensate via business processes | Never reverse transactions via binary rollback |

### 22.1. When Is Code Rollback Enough?

It suffices only if B:

- Created no new side effects.
- Altered no database/event representations in ways A cannot read.
- Altered no public contracts `C_new` already started depending on.
- Corrupted no stored data and leaked no information.
- Left caches and worker states compatible.

Otherwise, perform a **multi-layer rollback or controlled forward-fix**.

### 22.2. When Must You Choose Forward-Fix?

If B produced irreversible states/events A cannot understand, or rolling back causes **data loss/misinterpretation**, shipping a **`B_hotfix`** that reads/writes safely can beat forcing original A back. Govern this decision via severity, incident commander, and data owner.

**Never run destructive database down-migrations** merely because tooling offers a `down` command. Data safety and business correctness always come first.

### 22.3. Point of No Return Back to A

An illustrative timeline:

~~~text
T0: A active, old DB schema
T1: DB expanded, A still works
T2: B deployed, new feature disabled
T3: B canary, emitting only A-compatible data shapes
T4: B enables PARTIALLY_FULFILLED writes
T5: Unsafe to route back to old A unless A reads D_new
T6: Rolling back B code becomes safe only after upgrading A readers / repairing data
~~~

Document the **rollback safety boundary** in the release plan. Never label a rollout "reversible" past T5 without a verified data plan.

## 23. Pause and Rollback Runbook When Contract Gates Fail

Runbooks must be designed, rehearsed, and assigned **decision makers**. Below is an illustrative sequence, not literal infrastructure commands.

### 23.1. Step 0 — Pre-Release Preparation

~~~text
Owner:
  on-call SRE + API owner + domain/data owner

Record:
  A/B builds, contract digests, DB migration version,
  event schema versions, SDK support matrix,
  current routing weights, feature flags,
  canary guardrails, rollback target, last safe boundary

Verify:
  A can read current and B-produced data allowed by rollout
  B can read A's data
  old clients work against B
  new clients have safe routing/fallback
  worker compatibility and queue policy
~~~

Without proof of rollback safety, **never enable writers emitting new incompatible states**.

### 23.2. Step 1 — Detect and Triage

Separate:

- **Critical:** data leaks, wrong payments/inventory, integrity loss, contract changes breaking most clients.
- **High:** parse failures jumping clearly for a key client cohort; route errors/latencies breaching impactful thresholds.
- **Investigate:** metric noise, insufficient sample size, shared downstream outage needing control comparison.

For critical issues, **halt traffic ramp immediately** and trigger incident response without waiting for more samples.

### 23.3. Step 2 — Freeze Changes to Eliminate Noise

- Halt canary weight increases and automated promotions.
- Pause other rollouts touching the same DB/event contracts if needed.
- Capture config/flag/routing snapshots without logging secrets.
- Check which B workers or migrations ran and whether new states were written.
- Preserve all logs/audits/operation records needed for reconciliation.

### 23.4. Step 3 — Stop Incompatible Side Effects

If the bug involves new B states, consider **disabling the writer flag**, pausing specific queue consumers, or gating the risky operation without dropping messages. **Never blindly shut off all writes** if that causes bigger harm; follow the incident playbook while preserving consistency.

### 23.5. Step 4 — Verify Rollback Preconditions

~~~text
Can A handle DB current schema?        YES / NO / UNKNOWN
Can A read all new persisted states?   YES / NO / UNKNOWN
Can A consume queued B events?         YES / NO / UNKNOWN
Can old SDKs process responses from A? YES / NO / UNKNOWN
Will new SDKs route to unsupported A?  YES / NO / UNKNOWN
Are idempotency records shared?        YES / NO / UNKNOWN
Are background jobs safe on A?         YES / NO / UNKNOWN
Can we preserve audit/PII controls?    YES / NO / UNKNOWN
~~~

If any critical item is **NO/UNKNOWN**, do not assume binary rollback is safe. Plan repairs, compatible readers, isolation, or forward-fixes.

### 23.6. Step 5 — Shift Routing/Roll Back Code per Plan

- Drop canary weight to 0 or switch blue-green back to A.
- Drain/coordinate in-flight requests while preserving idempotency semantics.
- Verify live routing at gateways/meshes/ingresses across all regions.
- Confirm B worker revisions/leases stop emitting out-of-policy new data.
- Never run destructive DB down-migrations automatically without a dedicated plan.

### 23.7. Step 6 — Post-Rollback Verification

Run **minimum viable contract probes**:

~~~text
C_old -> A:
  POST valid request -> expected status/headers/body
  POST invalid request -> expected 4xx/error schema
  GET item -> accurate schema/tenant auth
  retry same Idempotency-Key -> no duplicate
  GET item B created -> A reads or handles safely

Cross-system:
  worker A consumes queued events allowed by contract
  no sensitive data in wrong tenant response
  cache path not returning unapproved B representation
  DB/outbox/payment side effects are reconciled
~~~

A successful rollback must be **proven by observation**, not merely a green deployment badge.

### 23.8. Step 7 — Drain Backlogs and Recover

If B created events/data A cannot process:

- Bound affected records and data types.
- Classify items needing repair, retry, compensation, or manual review.
- Drain queues/DLQs under dedup policies.
- Reconcile business operations and audits.
- Do not resume promotion until root cause is fixed and new tests exist.

### 23.9. Step 8 — Post-Incident Review

Document:

- Contract change and which gate missed it.
- Why canary/SLIs failed to catch it early.
- How many consumer versions/cohorts were affected.
- Data/side effects repaired.
- Real rollback limits and irreversibility boundaries.
- Tests/observability/release process upgrades required.

## 24. Automated Rollback Gates and Scope of Intervention

Neither should every metric auto-rollback nor should every fault wait for humans. Choose by severity and reversibility.

### 24.1. Auto-Stop Promotion

Automating **pausing canary weight promotion** on contract violations, guardrail 5xx/latency breaches, or insufficient samples carries far lower risk than mutating databases.

### 24.2. Auto-Route Rollback

Auto-shifting traffic B → A is safe **only when A is already proven safe against `D_new` and in-flight operations**. If the new feature emits incompatible events/DB states, automated routing back to A can widen the outage.

### 24.3. Human-in-the-Loop for Data/Security Changes

Dropping columns, reverting ledgers, changing auth policies, or compensating payments require authorized humans and evidence. Never build an unconditional `"rollback all"` button that reverts every change blindly.

### 24.4. Decision Matrix

| Situation | Initial reaction | Recovery mechanism |
| --- | --- | --- |
| B 5xx rises, zero new data side effects | Pause, shift back to A if safe | Route rollback + verify |
| B returns bad response schema, old SDK crashes | Stop promotion; identify client cohort | Route rollback if `D_new` compatible, or hotfix |
| B writes enum state A cannot read | Disable writer, isolate affected requests | Compatible reader/forward-fix/repair |
| B creates duplicate payments | Halt dangerous path, investigate | Business compensation and audit |
| B leaks tenant data | Immediate security incident | Containment, access review, cache purge if needed, recovery |
| DB migration breaks A | Do not route blindly back to A | Fix schema/compatible build/data plan |
| Canary sees only 10 requests, zero errors | Do not auto-promote | Add probes/extend observation |
| Shared downstream fails for both A and B | Triage dependency | Capacity/failover, do not blame B |
| Queue lag spikes after B emits new event | Pause event version rollout | Worker compat/consumer upgrade |
| `C_new` sends field A rejects post-rollback | Gate flag/pin route or adapter | Client/provider compatibility handling |

## 25. HTTP Error Contracts During Releases: Error Responses Also Need Verification

A server can keep success responses intact yet alter error responses after deployment.

### 25.1. 400, 415, and 422

- **`400 Bad Request`**: malformed HTTP/JSON syntax per policy.
- **`415 Unsupported Media Type`**: unsupported request `Content-Type`.
- **`422 Unprocessable Content`**: syntactically valid content violating semantics/constraints per published convention.

A framework upgrade can flip 422 to 400 or alter error bodies. That can break clients branching on status/code even when happy-path responses stay identical.

### 25.2. 401/403/404 and Tenant Isolation

Changing auth middleware can reject old tokens with 403 or unintentionally return 404 contrary to policy. Even more importantly, **never let B return another tenant's data**. Never watch only "permission errors dropped"; an unusual drop in 403s can indicate bypassed auth.

### 25.3. 409/412/428 and Concurrency Contracts

If B replaces version guards with unconditional updates, p95 might drop while lost updates appear. Test that stale `If-Match` returns **412** without writing; missing mandatory preconditions return **428**; business conflicts return **409** per contract.

### 25.4. 429/503 and `Retry-After`

When gateway B throttles differently from A, clients receive 429/503 and must back off. Verify **`Retry-After`** if promised and error media types, rather than dismissing all 429s as client bugs.

### 25.5. Problem Details Do Not Automatically Prove Logic Is Right

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "code": "INVALID_QUANTITY"
}
~~~

The body can conform to **RFC 9457** yet still be wrong if requests valid under A are rejected because B raised minimum quantities on its own. Compare **old-contract input compatibility**, not only error schema structure.

## 26. Proactive Canary/Rollback Testing Instead of Waiting for Customer Failures

### 26.1. Synthetic Probes

Run requests with **test principals** in production where policy allows, or in production-like staging:

- GET schemas and headers by version.
- POST test resources in isolated namespaces with stable idempotency keys.
- DELETE/clean up test resources when contracts support it.
- Negative requests: missing required fields, `quantity=0`, invalid tokens, wrong tenant.
- Conditional GET/`If-Match` if supported.
- Rollback-read probes reading records B created in safe test environments.

All synthetic writes must **have zero impact on customer business, billing, notifications, or external outboxes**.

### 26.2. Shadow Response Comparison

Compare A and B responses on safe shadowed requests:

~~~text
normalize(200 A JSON):
  remove generated requestId/clock-only diagnostic fields
  keep domain fields and schema constraints

normalize(200 B JSON):
  use same normalization policy

compare:
  status class/semantics
  required fields/types
  enum compatibility
  error codes
  order sorting/pagination
  security redaction
~~~

**Never normalize away meaningful differences** like `CREATED`/`CONFIRMED`, total amount, currency, tenant ownership, or `Location` semantics. Never trigger real payments from shadow results.

### 26.3. Bounded Request Replay

Traffic replay helps when sample requests are scarce, yet carries privacy/side-effect risks. Replay only **authorized, sanitized, isolated** requests; never use live bearer tokens, unauthorized customer data, or replay mutations into production.

### 26.4. Health Checks Are Only the First Step

Readiness/liveness report whether the service can serve, not response schemas, rollback data compatibility, or client parsers. Maintain **business-level synthetic checks** separate from basic health probes to avoid creating unintended writes.

## 27. Post-100% Rollout Checks and Deprecation

### 27.1. 100% Traffic Does Not End Obligations

After full rollout, you can still see:

- Stale or new cached responses in browsers/CDNs.
- In-flight requests originally routed to A.
- Offline mobile clients submitting late requests.
- Queued/backlogged events under the old schema.
- Webhook retries targeting old-version receivers.
- API clients in regions with slow routing/config propagation.

Continue monitoring **contract SLIs and compatibility** throughout a post-rollout observation window.

### 27.2. When Is Contract Cleanup Appropriate?

Remove old schema/field reading paths only when:

1. No supported consumer still depends on them.
2. Deprecation period has complied with policy.
3. Observability confirms real usage dropped sufficiently without blind spots.
4. Queues, dead-letter queues, scheduled jobs, and backups/replays have handling paths.
5. The rollback target no longer needs to read old schemas.
6. Data retention and audit plans exist.

### 27.3. Never "Retire A" Too Early

Version A may be needed for emergency rollbacks, yet leaving A unpatched for security or out of sync with DB changes makes keeping old A risky too. Maintain a **periodically tested, kept-up-to-date rollback candidate**, not a stale image incompatible with the current DB.

### 27.4. Consumer Adoption Is Not Uniform with Deployment

Rising new client version percentages do not prove every consumer upgraded. Partners run weekly/monthly batch jobs, offline mobile clients, or long-lived embedded SDKs. Rely on **traffic observation + support contracts + consumer inventories**, not merely the last 24 hours of traffic.

## 28. Organization-Wide Release Contract Checklist

Assign clear roles so nothing falls through the cracks:

| Role | Responsibility |
| --- | --- |
| **API/Product owner** | Contract scope, deprecation, consumer impact decisions |
| **Provider engineer** | Implementation conformance, schema evolution, rollback logic |
| **Consumer integration owner** | Verify SDK/client versions and acceptance |
| **Security** | Auth/PII changes, secrets, data isolation |
| **DB/data owner** | Migration compatibility, repair/backup strategy |
| **Platform/SRE** | Progressive routing, SLIs/guardrails, rollback orchestration |
| **Event/worker owner** | Message schemas, queue lag, DLQs, compatible consumers |
| **Incident commander** | Containment/rollback/forward-fix calls during outages |

### 28.1. Required Release Record

~~~text
[ ] Contract artifact ID/hash and previous public baseline
[ ] Provider B build, rollout cohort, feature flag state
[ ] Supported clients and mixed-version test results
[ ] DB expand/migrate/contract plan and rollback-safe boundary
[ ] Event/worker compatibility proof
[ ] Synthetic + canary contract SLI dashboards
[ ] Routing rollback target + auth/caching considerations
[ ] Operation/idempotency data retention plan
[ ] Business data repair / compensation plan if needed
[ ] On-call contacts and severity thresholds
[ ] Post-rollout monitoring period
[ ] Evidence of release/rollback rehearsal
~~~

### 28.2. Rehearse "Rollback Drills" Regularly

Before high-risk production releases, rehearse on production-like staging with realistic traffic/DB/event setups:

- Deploy A and B together.
- Send requests using `C_old` and `C_new`.
- Have B create valid data within rollback plan bounds.
- Shift routing back to A.
- Read newly created data, retry response-lost operations, drain worker backlogs.
- Check caches/auth/error schemas.
- Confirm zero data loss or duplicate side effects.

Never claim rollback is safe solely because a config slider lets you set weight back to 0.

## 29. OpenAPI 3.1 Example and Release Verification Workflow

Part of the Orders API contract might look like:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.8.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderItem:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
    CreateOrder:
      type: object
      required: [externalOrderId, items]
      additionalProperties: false
      properties:
        externalOrderId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderItem'
    Order:
      type: object
      required: [id, status, items]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELLED]
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItem'
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
paths:
  /v1/orders:
    post:
      operationId: createOrder
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
      responses:
        '201':
          description: Created order
          headers:
            Location:
              required: true
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          description: Invalid request syntax
        '401':
          description: Not authenticated
        '403':
          description: Forbidden
        '409':
          description: Business conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '422':
          description: Validation error
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Rate limited
        '503':
          description: Temporarily unavailable
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: An order visible to the caller
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Not authenticated
        '403':
          description: Forbidden
        '404':
          description: Not found
~~~

**Note:** This is an illustrative OpenAPI spec for release A, not every response of a production system. B may add internal behavior, yet **cannot unilaterally change `/v1` promises** while old clients remain supported.

### 29.1. Contract Diff When Adding a Status

A PR for B proposes:

~~~diff
 status:
   type: string
-  enum: [CREATED, CONFIRMED, CANCELLED]
+  enum: [CREATED, PARTIALLY_FULFILLED, CONFIRMED, CANCELLED]
~~~

Diff tools flag the schema difference, yet **reviewers must check which clients use closed enums**, whether fallbacks exist, and whether the new state is allowed on `/v1` or requires opt-in/`/v2`.

### 29.2. Provider Tests on Build B

~~~text
Given OpenAPI A as published contract:
  send valid A requests to B
  verify accepted status/headers/body matching A semantics

Given invalid A request:
  verify B returns documented error and no invalid mutation

Given C_old SDK:
  parse B responses and errors, including every status variant

Given B persisted data:
  A reader can safely handle it during rollback window
~~~

### 29.3. A Tool-Agnostic CI Gate

~~~yaml
# Release pipeline pseudocode, not a real CI manifest.
pipeline:
  source_contract: approved/orders-api-1.8.0
  candidate_build: orders-B
  steps:
    - verify_openapi_document
    - diff_candidate_against_published_contract
    - run_provider_conformance
    - run_old_and_new_consumer_contracts
    - run_authorization_and_idempotency_tests
    - verify_A_reads_B_data_in_allowed_scope
    - verify_A_B_event_worker_compatibility
    - verify_rollback_routing_procedure
    - deploy_B_with_new_writes_disabled
    - run_synthetic_smoke_and_canary_metrics
    - require_approval_before_new_state_writes
  failure_policy:
    stop_promotion: true
    automatic_binary_rollback_only_if_data_safe: true
~~~

Do not assume pseudocode covers all security controls for a specific system. Real pipelines require guardrails, approval permissions, secret management, audits, and tool-specific commands.

### 29.4. Manual Probe Request Sample

In an authorized test environment with explicit canary routing support:

~~~bash
curl -i 'https://api.example.test/v1/orders/ord_42' \
  -H 'Authorization: Bearer <test-access-token>' \
  -H 'Accept: application/json'
~~~

Cross-check:

- Route/method/status against published OpenAPI.
- `ETag`/`Content-Type`/`Order` schema.
- Does the system return tenant-scoped data matching A's logic?
- If diagnostic release headers exist, never rely on them as sole security/routing mechanisms.
- Backend traces which version served the request in **internal metadata** without tokens.

**Never treat one `200` curl response as canary success**; test negative cases, SDK compatibility, and data/event rollback probes too.

## 30. Matrix of 60 Release and Rollback Verification Scenarios

Not all scenarios below run via JSON Schema validators. Many require integration, data migration, client SDK, routing, and on-call workflow testing.

| # | Scenario | Passing criteria |
| --- | --- | --- |
| 1 | Published OpenAPI A and candidate B differ | Breaking diff detected and reviewed |
| 2 | B adds a required request field | Legacy client A still supported or versioned/opt-in |
| 3 | B removes a required response field | Contract gate blocks if breaking clients |
| 4 | B changes quantity from integer to string | Serialization/conformance fails |
| 5 | B adds a new response enum value | `C_old` closed-enum compatibility verified |
| 6 | B changes status 201 to 202 | Workflow review and proper versioning |
| 7 | B returns 201 missing required `Location` | Provider contract fails |
| 8 | B returns 422 HTML instead of promised Problem JSON | Error contract fails |
| 9 | Gateway B alters 429/503 responses | Client error fallback/`Retry-After` accurate |
| 10 | B changes auth scopes for legacy tokens | Security/compatibility gate catches it |
| 11 | B returns Tenant A data to B | Critical stop; security incident |
| 12 | B 403 count drops unusually | Verify authorization was not bypassed |
| 13 | GET from B, subsequent PATCH to A | `ETag`/preconditions handled safely |
| 14 | POST created on B, GET on A | A reads accurate state and schema |
| 15 | POST commits on B yet response lost | Retry via A creates no duplicate |
| 16 | A/B use different `Idempotency-Key` scopes | Conflicts/duplicates blocked |
| 17 | `C_new` sends new optional field to A | Fallback/pinning/compatibility present |
| 18 | A cannot read enum B already wrote | Rollback gate catches before enable |
| 19 | DB expanded with nullable column | A proven to keep working |
| 20 | Migration drops column A needs | Rollback plan blocks destructive step |
| 21 | Backfill runs during canary | Latency/locks/replication lag within budget |
| 22 | Backfill interrupted then resumed | Idempotent/resumable, zero corruption |
| 23 | B wrote data needing repair on rollback | Audited repair/forward-fix plan exists |
| 24 | `A'` readers not fully deployed yet | New B writer remains disabled |
| 25 | B emits v2 event while worker A lives | Decoding/routing compatible |
| 26 | B emits new webhook variant | Old receivers compatible or opt-in |
| 27 | B outbox still holds messages post-rollback | Safe replay/drain |
| 28 | Worker A receives duplicate event | Idempotent consumer, zero double effects |
| 29 | Queue backlog grows post-canary | Lag/DLQ/error metrics within budget |
| 30 | B feature flag off yet queue worker emits events | Incompatible data not emitted |
| 31 | 1% canary has only 10 requests | Auto-promote blocked for lack of evidence |
| 32 | Critical canary route has low traffic | Synthetic probes/consumer tests cover it |
| 33 | Sticky tenant cohort unrepresentative | Bias analyzed, extra cohorts tested |
| 34 | Random per-request splits workflow across A/B | Mixed-version journey passes |
| 35 | B p95 rises due to heavier traffic mix | Compared by route/method/cohort before concluding |
| 36 | B 5xx genuinely rises while A stays steady | Auto-pause/rollback per guardrails |
| 37 | Both A and B hit 5xx from downstream | Diagnosed as common cause |
| 38 | HTTP 200 yet client fails parsing enum | Client-side telemetry catches it |
| 39 | Provider returns invalid schema with 5xx=0 | Contract SLI still alerts |
| 40 | Response validators sample 10% | Denominator/metrics do not misreport |
| 41 | Metric labels contain `orderId`/token | Privacy/cardinality review blocks |
| 42 | Logs record raw PII on schema mismatch | Redaction/tests catch it |
| 43 | Trace loses correlation across gateway | End-to-end diagnostics fixed |
| 44 | Canary shadow hits live payment | Config/tests prevent side effects |
| 45 | Replaying mutations into production | Disallowed; replays isolated |
| 46 | Blue-green rollback shares DB | A compatibility with `D_new` tested |
| 47 | Canary weight at 0 yet B holds in-flight requests | Drained/verified before closing incident |
| 48 | API A rolled back yet worker B still live | Worker/leases/queue states consistent |
| 49 | CDN still caches B representation post-rollback | Purge/validators/version policy accurate |
| 50 | Offline client sends new request post-rollback | Version negotiation/fallback works |
| 51 | `C_new` already used B-only feature | Rollback contract plan avoids stranding clients |
| 52 | 412/428/409 classification changed | Error semantics verified |
| 53 | B returns 201 before DB commit then crashes | Persistence/unknown outcome tested |
| 54 | B rolls back mid-payment processing | Operation state/compensation reconciled |
| 55 | B writes `PARTIALLY_FULFILLED`, A reads | No lost state or double shipments |
| 56 | DB down migration deletes new field | Blocked/requires approval, never auto-dropped |
| 57 | Release docs/spec updated ahead of production | Version-match gate detects mismatch |
| 58 | Emergency hotfix skips full contract tests | Minimum gates/exception audit clear |
| 59 | Full rollout followed by monthly consumers | Post-release/deprecation protection |
| 60 | A/B rollback drill on staging | End-to-end tests and runbook succeed |

### 30.1. Placing Tests at the Right Layer

- **Static contract:** 1–10, 52, 57.
- **Provider/consumer integration:** 11–18, 38–40, 50–51.
- **Data and messaging:** 19–30, 53–56.
- **Operational/observability:** 31–37, 41–49, 58–60.

Grouping helps assign ownership. Several scenarios require schema validation, security, and runtime tests simultaneously.

### 30.2. Tying Tests to Release Gates and Severity

A negative 422 test belongs in CI; verifying A reads B's data must run **before enabling the writer feature**, not only after 100% rollout. Tenant isolation or double-payment bugs escalate immediately; minor p95 upticks are evaluated statistically against baselines.

### 30.3. Never Create Test Data Causing Real Impact

Isolate synthetic orders: zero notifications, zero real charges, zero customer inventory impacts, with contract cleanup. Any personally identifiable data must follow privacy/retention policies.

## 31. Case Study: Green Canary, Red Rollback

### 31.1. Context

An integration platform deploys Orders B via a 10% canary. B adds **`PARTIALLY_FULFILLED`** to the DB and returns it in public responses; A understands only `CREATED`, `CONFIRMED`, and `CANCELLED`. An old mobile SDK uses a strict enum parser; worker A handles `OrderUpdated` webhooks yet does not recognize the new state.

In the first hour:

- B's HTTP 5xx is nearly 0.
- B's p95 rose only slightly.
- On several requests, `C_old` receives the new status and crashes in its deserializer.
- Worker A begins pushing messages into the DLQ.
- B persists dozens of orders with the new state.
- The pipeline auto-marks `"canary PASS"` because it checked only 5xx and p95.

The team ramps to 50%. Consumer errors jump; they shift 100% traffic back to A. Yet A fails reading orders updated by B, causing new 500/409 errors after rollback.

### 31.2. What Went Wrong?

| Decision | Gap |
| --- | --- |
| Measured only 5xx/p95 | Lacked client deserialization SLI |
| `C_old` not tested against new enum | Missing consumer compatibility verification |
| B writer enabled too early | Never verified A reads `D_new` |
| Ignored queue workers A | Missed event contract |
| Treated route rollback as complete rollback | Ignored persisted state/backlog |
| No data repair plan | Hard recovery after `D_new` |
| Treated spec B as immediate replacement for A | Ignored `/v1` commitments |

### 31.3. A Safer Release Path

**Phase 1 — Read before write:** deploy `A'` able to handle `PARTIALLY_FULFILLED` per policy, or build version/feature negotiation shielding old clients from new enums. Update worker readers and test with `D_new` fixtures.

**Phase 2 — Route traffic without enabling new state:** deploy B in canary and run provider+consumer tests. Persist zero records that rollback `A'` cannot read.

**Phase 3 — Enable per cohort:** turn on the new status only for opt-in clients or those with guaranteed fallbacks. Monitor client parse, 4xx, event decode, and business outcome SLIs.

**Phase 4 — Test real rollback:** after creating test orders in the new state, shift routes back to `A'` and verify reads, retries, and worker consumption. Until this passes, block broader enablement.

**Phase 5 — Cleanup:** only after the rollback window expires and zero legacy consumers depend on it should adapters/legacy events be retired.

### 31.4. What If the Failure Already Happened?

- **Stop promotion and disable new-state writers** if it limits blast radius.
- Identify orders B wrote with the new state.
- Never mechanically flip them back to `CREATED`.
- Deploy compatible readers/hotfixes or isolate unsafe read paths.
- Audit payments/shipments/webhooks to prevent double side effects.
- Drain the DLQ using schema-compatible, idempotent consumers.
- Run probes across both old and new orders, plus old SDKs.
- Update runbooks and contract gates so it does not recur.

### 31.5. Applied Questions

1. Why can a canary with zero HTTP 5xx still fail?
2. How does **consumer compatibility** differ from **provider conformance**?
3. When rolling back to A, why does B's data not vanish automatically?
4. What risk do closed enum types increase?
5. Why deploy compatible readers before new writers?
6. When B emits a v2 event, what must happen to worker A's backlog?
7. Why might a new client fail after traffic rolls back to A?
8. Which contract ensures retried POSTs do not duplicate across A and B?
9. What statistical bias can arise when comparing only canary p95 against baseline?
10. When is a forward-fix safer than a binary rollback?
11. Does an OpenAPI diff catch all state machine and domain semantics?
12. Why keep monitoring after reaching 100% rollout?

**Hints:** (1) Client/schema or business failures do not show as 5xx. (2) Old consumers work with B vs. implementation matching spec. (3) Persisted state does not revert with code. (4) Unknown values crash strict parsers. (5) A stays live during the rollback window. (6) Version-aware consumers/draining/DLQ. (7) B-only features; requires version negotiation. (8) Idempotency semantics + shared operation store. (9) Cohort bias/sample size/traffic mix. (10) When rollback loses data/breaks business. (11) No. (12) Late clients/caches/events.

## 32. Operational Checklist Before, During, and After Release

### 32.1. Pre-Deployment

1. **Public contract:** Have baseline OpenAPI/schemas, semantic contracts, and manifest IDs?
2. **Compatibility:** Mapped `C_old`/`C_new ↔ P_A`/`P_B` and all supported data/event variants?
3. **Spec diff:** Reviewed changes to required fields, enums, statuses, errors, and scopes?
4. **Provider tests:** Does B honor both prior and new API contracts per policy?
5. **Consumer tests:** Can old SDK/client versions parse B responses and errors?
6. **DB expand:** Does A still run on the expanded schema and expected `D_new`?
7. **Rollback-safe boundary:** Documented when B can no longer revert to original A?
8. **Event schemas:** Are old workers, queue lag, and DLQs compatible?
9. **Idempotency:** Do retries across A/B share operation keys, fingerprints, and retention?
10. **Auth/caching:** Are scopes, tenant isolation, ETag, CDN, and cache keys accurate?
11. **Flags:** Are new-state writers off until the rollback path is proven safe?
12. **Release artifacts:** Do server, spec, docs, and SDK versions align?
13. **Guardrails:** Are SLIs defined for contracts, client parsing, business, and reliability?
14. **On-call:** Are owners, incident commander, and runbooks approved?
15. **Rehearsal:** Conducted a rollback drill on production-like staging?

### 32.2. During Canary

16. **Routing:** Do live percentages and cohorts match the plan?
17. **Representativeness:** Have risky client versions/routes seen enough requests or probes?
18. **Contract errors:** Zero schema/status/media-type violations beyond policy?
19. **Client telemetry:** No rise in deserialization/retry errors in old cohorts?
20. **Auth:** No false 401/403 spikes or suspicious 403 drops from bypasses?
21. **Business:** Zero duplicate orders/payments and zero invalid state transitions?
22. **Capacity:** 5xx, latency, saturation, and queue lag within budget?
23. **Traces:** End-to-end correlation across gateway, provider, DB, and workers without PII?
24. **Logs/metrics:** Low-cardinality labels; no tokens or sensitive bodies logged?
25. **Data:** Can A and old workers safely handle writes B already produced?
26. **Gates:** Mechanisms pause rollout on insufficient evidence or violations?
27. **Automation:** Auto-rollback operates only within proven reversible bounds?

### 32.3. During Rollback

28. **Containment:** Stopped promotion and new-state writers before impact spread?
29. **Decision:** Decided among binary rollback, feature disable, repair, or forward-fix?
30. **Data safety:** Avoided unreviewed destructive down-migrations?
31. **In-flight:** Properly drained/handled active requests, queues, and webhooks?
32. **Traffic:** Verified routers/meshes/ingresses reverted to A across all regions?
33. **Operation records:** Preserved idempotency/audit trails for reconciliation?
34. **Cache:** Prevented stale B responses from causing errors or tenant leaks?
35. **Probes:** `C_old` and `C_new` per routing policy pass GET, POST, errors, and tenant checks?
36. **Async:** Clear handling path for DLQs, backlogs, and event schemas?
37. **Incident report:** Documented scope of affected records, consumers, and side effects?

### 32.4. Post-Release

38. **Observation window:** Monitored late clients, queues, and caches after 100%?
39. **Deprecation:** Removed backward compatibility only when support commitments allow?
40. **Data cleanup:** Contracted DB schema only after rollback window and audits?
41. **Docs:** Public portal, changelog, and SDKs match live deployment?
42. **Learnings:** Converted mismatches into automated regression tests?
43. **Rollback candidate:** Maintained safe A build as long as needed?
44. **SLOs:** Evaluated latency, reliability, and contract error metrics with evidence?
45. **Ownership:** Assigned who maintains dashboards, probes, and next release plans?

## 33. Key Takeaways

- **A successful deploy does not equal a valid API contract release.** Health checks and 5xx can stay green while old SDKs crash parsing responses or business data breaks.
- **Staged rollouts** must separate deployment, routing, feature enablement, and spec publication, with clear gates and stop points at each stage.
- **Canaries, blue-green, rolling updates, flags, and shadowing** solve different operational problems; none automatically guarantee backward or forward compatibility.
- **The `C_old`/`C_new × P_A`/`P_B × D_old`/`D_new` matrix** must capture every request, data, and event path possible during mixed versions and rollbacks.
- **Contract verification** combines OpenAPI diffs, provider conformance, consumer verification, semantic tests, and runtime observation across real versions and cohorts.
- **Good SLIs go beyond 5xx/p95**: include response schema violations, client deserialization errors, 4xx drift, auth, idempotency, queue DLQ/lag, and business outcomes.
- **Traces and logs** should capture service/contract version, route, error category, and `requestId` while avoiding raw tokens, PII, and high-cardinality labels.
- **Expand–migrate–contract** lets storage evolve while A and B coexist. Never drop columns or emit new enums before rollback-safe readers and plans are verified.
- **Binary rollbacks do not roll back data, events, or side effects.** Emitted webhooks, processed payments, and event backlogs remain after shifting traffic.
- **Idempotency must span A, B, and retry windows**, especially when responses drop after commit and clients retry into the older version.
- **Critical contract/security violations** must halt promotion immediately; auto-rollback is safe only after rollback preconditions are proven.
- **Rollback paths must be tested as thoroughly as forward paths**, covering synthetic probes, compatible readers, in-flight requests, queue workers, caches, and supported client versions.
- **Closing a release does not end responsibility**: late clients, async backlogs, stale caches, and deprecations continue affecting the contract.

**Reference standards:**

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396)
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [OpenTelemetry — Concepts and Semantic Conventions](https://opentelemetry.io/docs/)
- [Prometheus — Querying and PromQL](https://prometheus.io/docs/prometheus/latest/querying/basics/)

An API contract lives not only in an OpenAPI file, but **in every request, response, stored record, emitted message, and active client**. A sound rollout proves not only that version B works when everything goes right, but that **customers, data, and dependent systems stay safe when ramping into B, pausing mid-flight, or rolling back to A**.
