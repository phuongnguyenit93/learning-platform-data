# Tracking Clients Exceeding Quotas or Calling Expensive Endpoints

An API may look healthy on average while a single client, tenant, or integration consumes the majority of its resources. One API key repeatedly calling an export endpoint, one tenant submitting massive batches, one worker looping expensive search queries, or a handful of requests triggering heavy downstream fan-out can spike CPU, database connections, queues, and operational costs. Looking only at total requests per second makes it hard to identify who is generating the load, which endpoint is expensive, and what action to take.

Tracking clients exceeding quotas or calling expensive endpoints combines **usage metering, resource-cost telemetry, rate-limit decisions, and per-actor/per-endpoint alerting**. The goal is to catch abnormal consumption early, protect availability and fairness across clients, and avoid blocking legitimate users sharing an IP or experiencing seasonal traffic spikes.

Within `SECURITY_API_SECURITY`, monitoring must be tied to endpoints, objects, and business workflows. A simple `GET` request and a heavy report-generation request do not share the same cost; tenants carry distinct quotas; API keys represent integrations; and individual users can generate load across multiple endpoints. Measure usage in appropriate units and bind metrics to authenticated identities rather than treating all requests equally.

## 1. Why Monitor Quotas and Expensive Endpoints?

Monitoring answers key questions:

- Which client or tenant is consuming the largest share of the request budget?
- Which endpoints carry high CPU, database, storage, or downstream costs?
- Is a client exceeding its quota due to legitimate traffic growth, a retry loop, or abuse?
- Which limit rejected the request: user, API key, tenant, endpoint, IP, or global capacity?
- Is a client calling expensive endpoints significantly more than its own baseline?
- Does the system still have enough workers, connections, queue space, and budget to serve other clients?
- When a quota is exceeded, do responses match the contract and include proper retry guidance?

Not every quota breach is an attack. Quotas are designed to reject excess requests once a client exhausts its budget. What warrants alerting are harmful patterns: repeated breaches, abnormal cost spikes, skewed load distribution, retry storms, multiple keys created to evade limits, or a single endpoint degrading the service.

### 1.1. Distinguishing Quota Enforcement from Incidents

| Situation | Meaning | Monitoring response |
|---|---|---|
| One client hits its contractual quota | Limits are functioning properly | Record usage and return `429` per contract; typically no on-call page needed |
| Multiple clients hit quotas due to traffic growth | Could be a legitimate peak or insufficient capacity | Inspect baselines, capacity, and error rates |
| One client repeatedly hits quota after receiving `429` | Possible retry loop or intentional load generation | Alert per client, inspect retry behavior, apply appropriate policy |
| An expensive endpoint's cost/request jumps sharply | Possible bad query plan, large payloads, or abuse | Investigate endpoint, request patterns, and downstream services |
| One tenant dominates workers/queues | Noisy-neighbor risk | Check tenant budgets, concurrency, and fairness |
| Rate limiter or metering store fails | System loses reliable measurement/enforcement | Infrastructure alert; apply emergency caps or fail-safe per policy |

## 2. Identifying Clients and Quota Scopes Reliably

To know who is consuming resources, distinguish identity types. Never rely solely on a self-reported `clientId` sent in the request.

| Identity/signal | Represents | Role in metering |
|---|---|---|
| API key ID | An authenticated credential or integration | Tracks key-level usage and quota |
| OAuth client ID | Authorized application or workload | Tracks service/application traffic |
| User/principal ID | Authenticated individual user | Account-level limits and behavior tracking |
| Tenant/account ID | Customer or organization | Aggregate quotas, fairness, and customer-level cost |
| Service account / workload ID | Internal service | Service-to-service quotas and budgets |
| Session ID | Active session | Detects intra-session bursts and retries |
| IP address | Observed network egress point | Secondary signal for anonymous traffic and bursts |
| Endpoint/action | Invoked functionality | Allocates cost by business operation |

After authentication, obtain API key ID, client ID, principal, and tenant from the verified security context or server-side mapping. Never trust `X-Client-Id`, `X-Tenant-Id`, `userId`, or `plan` supplied in headers or bodies if callers can forge them.

### 2.1. Combining Multiple Dimensions

A single request can be measured at multiple scopes:

```text
tenant:T15
  client:reporting-integration
    api_key:key-42
      principal:user-91
        endpoint:POST /v1/reports/export
          action:export-large-report
```

Each layer protects a different objective:

- Per-user catches a single user generating bursts.
- Per-key/per-client bounds misbehaving integrations.
- Per-tenant prevents splitting traffic across keys or users to bypass total quotas.
- Per-endpoint reflects different costs across operations.
- Global capacity protects the entire service as infrastructure nears saturation.
- IP acts as an aggregate signal useful pre-authentication, though multiple users may share one IP via NAT/CGNAT/VPN.

Never auto-block everyone behind an IP solely because aggregate traffic is high. On shared networks, prioritize principal/client/tenant quotas and use IP as a burst signal rather than treating an IP as a single user.

### 2.2. Key Rotation and Identity Continuity

During API key rotation, both old and new key IDs will appear. Decide whether quotas belong to the credential or the integration. If quotas belong to the integration, map both old and new keys to the same client identity during the overlap window so rotation does not double the budget. If quotas are strictly per-key, document that clearly and prevent creating new keys to evade tenant limits.

Never write API key secrets to logs or metrics. Use only non-secret key IDs or credential IDs with appropriate access controls.

## 3. Distinguishing Quota, Rate Limit, Concurrency, and Budget

Limits commonly grouped under “quota” actually measure different things:

| Mechanism | Measures | Example |
|---|---|---|
| Rate limit | Requests per time interval | 120 requests/minute/client |
| Quota | Total usage over a billing/time cycle | 50,000 cost units/month/tenant |
| Concurrency limit | Operations executing simultaneously | Max 3 concurrent export jobs/client |
| Resource budget | Permitted cost or resource consumption | 10,000 CPU-ms or 2 GB exported data/day |
| Payload/query limit | Input size or complexity | Max 1 MB body, max query depth 8 |
| Queue budget | Pending jobs/messages | Max 100 pending jobs/tenant |

Rate limits do not replace long-term quotas. A client can stay below its per-minute rate limit while consuming millions of cost units over a month. Conversely, a brief burst may trip a rate limit while monthly quota remains. Concurrency limits protect workers and connection pools during long-running operations; quotas alone do not prevent many heavy jobs from running simultaneously.

## 4. Identifying Expensive Endpoints with a Cost Model

Never assume every HTTP request costs the same. An endpoint can be very expensive even at low request rates.

### 4.1. Cost Drivers

- Application CPU and processing time.
- Database query count, rows scanned/written, and lock duration.
- Downstream calls, fan-out, and retries.
- Number of objects or records serialized.
- Response payload size and network egress.
- File upload/download volume, decompression, and parsing work.
- GraphQL query pagination, depth, or complexity.
- Report/export jobs and worker occupancy time.
- External provider fees such as SMS, email, OCR, AI, or payment lookups.
- Storage, queue retention, and asynchronous processing overhead.

Examples:

| Endpoint | Relative cost | Why |
|---|---|---|
| `GET /v1/profile` | Low | Reads a single small record, short response |
| `GET /v1/orders?pageSize=20` | Medium | Paginated query with mapping |
| `POST /v1/reports/export` | High | Reads many records, aggregates, generates file |
| `POST /v1/search/advanced` | Variable | Complex queries, filters, and joins vary by input |
| `POST /v1/documents/ocr` | High | Upload, parsing, OCR, and provider charges |
| `POST /v1/ai/summarize` | Highly variable | Token/input lengths and model pricing vary |

### 4.2. Assigning Cost Units per Endpoint/Action

You can define an internal cost unit to measure relative budget consumption. Illustrative example:

| Action | Reference cost units |
|---|---:|
| Read profile | 1 |
| Read small list page | 2 |
| Advanced search | 5–20 |
| Export large report | 50–500 |
| OCR a document | 100–1,000 |

These figures are illustrative, not universal standards. Calibrate cost units using profiling, load testing, query plans, and real provider bills. Where cost depends on inputs, estimate cost dynamically from rows, pages, tokens, file sizes, or query complexity instead of using a static weight.

### 4.3. Estimate Upfront and Reconcile Afterward

For expensive operations, estimate cost before execution to verify budget availability, then measure and reconcile actual cost upon completion:

1. Validate the request and enforce input bounds.
2. Estimate cost from validated size/complexity.
3. Atomically reserve cost units in the quota store.
4. Execute the operation under CPU/time/row/byte limits.
5. Record actual cost and settle the reservation.
6. Refund unused reservation units if policy permits.
7. If the operation fails, apply explicit quota-refund rules and audit.

Never reserve quota after starting execution, as concurrent requests could all observe remaining quota and exceed the total budget. Reservations must be idempotent by operation ID so retries do not double-charge.

### 4.4. Cost Estimates Do Not Replace Hard Limits

An estimate can be wrong, or underlying data can change during execution. Still enforce runtime hard limits: timeouts, max rows, max bytes, max tokens, max pages, concurrency caps, and cancellation. If actual cost exceeds the budget, terminate safely or offload to a separately quotaed job; never let an underestimate turn into unbounded execution.

## 5. Designing Telemetry for Usage and Resource Cost

Monitoring should combine metrics, structured logs, traces, and a usage ledger, each answering different questions:

| Telemetry | Answers | Examples |
|---|---|---|
| Metrics | Trends, ratios, saturation, alerts | Request rate, cost units/sec, p95 latency, quota rejections |
| Structured logs | Who called, which operation, why rejected | Client ID, tenant ID, route, decision reason, operation ID |
| Distributed traces | Which dependency consumed time/cost | DB span, downstream call, export worker span |
| Usage ledger | Total usage for quota/billing reconciliation | Operation ID, meter type, units, period, adjustments |
| Audit events | Policy/credential changes and admin actions | Quota updates, key rotations, manual overrides |

Do not cram every identifier into metric labels. Metrics require low, stable cardinality; logs and usage ledgers are far better suited for querying individual clients or operations.

## 6. Metrics to Collect

### 6.1. Request Volume and Outcome

```text
api_requests_total{route, method, status_class, client_tier}
api_request_duration_seconds_bucket{route, method}
api_request_body_bytes_bucket{route}
api_response_body_bytes_bucket{route}
```

`route` should be the route template like `/v1/orders/{orderId}`, never a raw path containing IDs. `status_class` can be `2xx`, `4xx`, `5xx`; `client_tier` is a stable group like `free`, `standard`, `enterprise`, not an arbitrary client ID.

Track request rate, error rate, p50/p95/p99 latency, request/response sizes, and concurrency by endpoint. High request count alone is not necessarily a problem; inspect error rates, costs, and saturation.

### 6.2. Quota Decisions and Usage

```text
api_quota_decisions_total{scope_type, decision, reason, route}
api_cost_units_total{route, client_tier}
api_quota_reservations_total{scope_type, outcome}
api_quota_reservation_units_total{route, outcome}
api_inflight_operations{route, client_tier}
```

`scope_type` can be `user`, `api_key`, `tenant`, `endpoint`, or `global`; `decision` can be `allow`, `throttle`, `reject`; `reason` should be a stable code such as `rate_limit`, `monthly_quota`, `concurrency`, or `cost_budget`. Do not add raw user/tenant/key IDs as labels when cardinality is large or dynamic.

### 6.3. Resource Saturation

For expensive endpoints, also measure:

- CPU time or worker processing time.
- Database query count, duration, and rows scanned/returned where safe to measure.
- Downstream request count, duration, retries, and errors.
- Queue depth, oldest job age, and worker utilization.
- Connection pool usage, lock waits, and timeouts.
- Bytes read/written, file size, and decompressed size.
- AI/OCR token usage or provider billing units where permitted.

Do not instrument every micro-detail on every request if overhead is high. Focus on indicators reflecting bottlenecks tied to routes and operations.

## 7. Avoiding High Cardinality and Data Leaks in Metrics

A common mistake is emitting metric labels like:

```text
api_requests_total{user_id="...", tenant_id="...", api_key="...", url="..."}
```

When every user, tenant, key, or URL creates a separate time series, cardinality explodes, exhausting RAM/storage and degrading the monitoring backend. URLs can also leak IDs, emails, query tokens, or personal data.

Principles:

- Restrict labels to small, stable sets: route template, method, status class, client tier, region, service.
- Never use API key secrets, access tokens, emails, raw IPs, object IDs, or raw URLs as labels.
- Keep detailed client/tenant IDs in structured logs, usage ledgers, or access-controlled analytics systems.
- To find top clients, query log analytics or an aggregation store rather than creating unbounded labels.
- Pseudonymize IDs when needed to reduce identity exposure; note that pseudonymized IDs still carry high cardinality.
- Enforce length limits and normalize any client-supplied fields before logging.

Never hash a user ID assuming it lowers metric cardinality. Hashing obscures the value but still creates one time series per user.

## 8. Structured Logging to Investigate Quota Breaches

Logs need sufficient context to identify who called, which endpoint, what it cost, and what decision was made. An event log might look like:

```json
{
  "timestamp": "2026-11-18T12:30:15.123Z",
  "event": "api.quota.decision",
  "requestId": "req-01J...",
  "operationId": "op-01J...",
  "route": "/v1/reports/export",
  "method": "POST",
  "clientId": "client-42",
  "apiKeyId": "key-17",
  "tenantId": "tenant-15",
  "principalId": "user-91",
  "quotaScope": "tenant",
  "decision": "reject",
  "reason": "cost_budget_exceeded",
  "estimatedCostUnits": 400,
  "remainingUnits": 120,
  "httpStatus": 429
}
```

This is an example internal log structure. IDs must come from the verified security context; never log secrets or tokens. Assess whether tenant/user IDs constitute personal or sensitive data in your environment and apply appropriate pseudonymization, access control, and retention.

### 8.1. Do Not Log Raw Requests to Debug Cost

Never log entire request bodies, Authorization headers, Cookies, API keys, signed URLs, or file contents just to investigate cost. Instead, log normalized attributes such as page size, filter count, query complexity score, file size bucket, token count, or operation type.

### 8.2. Attach Correlation and Operation IDs

A request may spawn an async job whose worker calls downstream services and emits events. Use `requestId`, `operationId`, `traceId`, and `causationId` appropriately to link the execution chain. Correlation IDs are not credentials and must never be used as proof of authorization.

## 9. Distributed Tracing for Expensive Endpoints

Metrics show an endpoint is slow or costly; traces pinpoint which stage drives the cost. A trace for an export job might look like:

```text
HTTP POST /v1/reports/export
  ├─ authentication / authorization
  ├─ quota estimate + reservation
  ├─ database query (multiple pages)
  ├─ aggregation / serialization
  ├─ object storage upload
  └─ usage settlement + audit
```

Instrument spans for major steps, recording duration, outcome, and safe size/unit counts. Never put tokens, raw queries, PII, or file contents into span attributes. Sampling must retain enough failed/expensive traces—using tail-based sampling on latency or cost—so rare, very expensive operations are not dropped by random head sampling.

For async jobs, propagate trace context through the queue per your chosen standard and create a new span in the worker. Never treat trace context as identity or permission. Tracing aids debugging, while authorization must rely on verified credentials and context.

## 10. Monitoring Quota Utilization and Overages

Quotas can span multiple cycles and scopes. Measure:

- Current usage and limit.
- Utilization ratio: `used / limit`.
- Remaining units.
- Recent consumption burn rate.
- Forecasted exhaustion time at the current rate.
- Reservation, settlement, and adjustment counts.
- Rejected requests by scope and reason.

Example:

```text
tenant T15 monthly budget: 80,000 units
used:                       72,000 units
utilization:                    90%
recent burn rate:             4,000 units/hour
estimated remaining time:       2 hours
```

This is an illustrative example. Forecasting is only meaningful when sufficient data exists in the cycle and usage is not erratic. Do not alert on-call solely because a tenant is approaching its contractual limit if usage is normal; send usage notifications or warn the owner instead.

### 10.1. Counting Usage Accurately Under Retries

If a request times out after the operation commits, the client may retry. Link metering to an operation ID or idempotency key to avoid double-charging the same logical action when the contract dictates single billing. If each attempt genuinely consumes infrastructure resources, track attempt cost and billable operation cost as two separate meters.

Keep these distinct:

- Request attempts: every HTTP/RPC invocation.
- Accepted operations: operations accepted for processing.
- Completed operations: operations finished.
- Resource cost: actual CPU/DB/bytes/provider consumption.
- Billable units: contractual quota or billing units.

Do not overload one counter for all concepts. A request rejected early still consumes minor gateway CPU, but does not consume the same business quota as a completed export.

## 11. Detecting Expensive Endpoints and Abnormal Behavior

Combine baselines, cost models, and security signals.

### 11.1. Abnormal Request Rates

Compare per-client/per-tenant request rates against historical baselines and quotas. A client jumping from 10 to 500 requests/minute warrants attention even before hitting hard caps. Conversely, a large client may legitimately sustain thousands of requests/minute.

### 11.2. Increasing Cost per Request

Track average and percentile cost per route and client tier. If cost/request jumps on the same endpoint, check for:

- Degraded query plans or missing indexes.
- Large page sizes, filters, or complex queries.
- Increased downstream fan-out.
- Retries inside the service mesh or client.
- Large payloads or decompression overhead.
- A tenant running reports over an unusually large dataset.

### 11.3. High Denial Ratios and Retry Loops

A client repeatedly receiving `429` yet continuing to send requests may have broken retry logic or be intentionally generating load. Track the rejection ratio over total requests, retries ignoring `Retry-After`, and repeated calls with the same operation ID. Occasional `429`s are not incidents; sustained high ratios or escalating retries merit alerting.

### 11.4. Noisy Neighbors

Monitor each tenant's share of total cost, workers, and queue depth. If one tenant monopolizes workers or DB connections, other tenants suffer slowdowns even if no individual tenant exceeds its quota. Enforce per-tenant concurrency, queue partitioning/fair scheduling, and budgets to contain noisy neighbors.

### 11.5. Distributed Abuse

Attackers may rotate through multiple API keys or accounts to evade per-key quotas. Track totals across the tenant, integration owner, target resources, and operation patterns. Do not rely solely on IP, since many legitimate users share NATs/CGNATs.

## 12. Alert Design: Right Level and Right Owner

Do not page on-call for every quota rejection. Alerts must reflect system or customer impact.

### 12.1. Alert Categories

| Category | Example conditions | Target recipient |
|---|---|---|
| Usage warning | Tenant approaching budget based on burn rate | Customer success/owner or automated usage alert |
| Client abuse suspicion | High denial ratio, relentless retries, or abnormal cost surge from a client | API security / on-call per severity |
| Endpoint saturation | p95/p99 latency, queue depth, or DB pool above baseline | Service owner / on-call |
| Global capacity risk | Widespread timeouts/5xx across routes, worker/connection exhaustion | Incident / on-call |
| Metering/limiter failure | Unable to record usage or limiter store unavailable | Platform/SRE and security |
| Policy drift | Quotas altered unexpectedly or enforcement disabled | Security / platform owner |

### 12.2. Thresholds and Baselines

Calibrate thresholds to:

- Client contractual quotas and plans.
- Hourly, daily, and seasonal baselines.
- Endpoint cost units.
- Number of affected clients or tenants.
- Duration the threshold is breached.
- Resource saturation levels.
- Rejection ratios and retry behavior.

Use tiered thresholds: warnings as utilization nears limits; critical alerts when the system saturates or clear abuse occurs. No single percentage or requests/minute fits every service. Derive thresholds from production data, load tests, and error budgets.

### 12.3. Avoiding Alert Fatigue

- Group alerts by client, tenant, or endpoint within a time window.
- Use `for` durations to filter harmless micro-spikes.
- Suppress child alerts when a global root-cause incident is already active.
- Deduplicate by operation, actor, and reason.
- Route usage warnings to business owners instead of paging engineering on-call.
- Auto-close or resolve once usage normalizes.
- Include runbook and dashboard links in every alert.

## 13. Prometheus and PromQL Examples

Ensure metrics use bounded-cardinality labels. Examples:

```text
api_requests_total{
  route="/v1/reports/export",
  method="POST",
  status_class="4xx",
  client_tier="standard"
}

api_cost_units_total{
  route="/v1/reports/export",
  client_tier="standard"
}

api_quota_decisions_total{
  scope_type="tenant",
  decision="reject",
  reason="cost_budget",
  route="/v1/reports/export"
}
```

Request rate by route:

```promql
sum by (route) (
  rate(api_requests_total[5m])
)
```

Cost unit rate by route:

```promql
sum by (route) (
  rate(api_cost_units_total[5m])
)
```

Quota rejection ratio by route:

```promql
sum by (route) (
  rate(api_quota_decisions_total{decision="reject"}[5m])
)
/
clamp_min(
  sum by (route) (rate(api_quota_decisions_total[5m])),
  1
)
```

Example alert for cost rate exceeding a configured baseline:

```yaml
groups:
  - name: api-cost
    rules:
      - alert: ApiEndpointCostRateHigh
        expr: sum by (route) (rate(api_cost_units_total[5m])) > 100
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: API endpoint cost rate is unusually high
          description: Review route cost, request mix and downstream usage.
```

The `100` threshold and `10m` window are illustrative only. Production alerts need per-route baselines/thresholds aligned with plans and capacity; never copy a generic number across endpoints. If `api_quota_decisions_total` does not increment on allowed requests, use a separate denominator metric or a request counter with clear semantics.

Do not create a `client_id` label across millions of clients just to write per-client alerts. Query your usage ledger or log analytics to identify top clients, then generate bounded alert events or aggregated metrics for flagged clients.

## 14. Dashboards for API Security and Cost

An effective dashboard uses multiple layers:

### 14.1. Service Overview

- Request rate, error rate, and p50/p95/p99 latency.
- CPU, memory, connection pool, and worker utilization.
- Queue depth, oldest job age, and downstream health.
- Total and per-route cost unit rates.
- Throttled/rejected request counts and reasons.

### 14.2. By Endpoint

- Route template, method, and client tier.
- Request volume and success/denial/error rates.
- Cost units/request and total cost.
- DB query duration/rows, downstream calls, and response bytes.
- Concurrency, queue wait, and worker time.
- Endpoints rising in cost relative to baseline.

### 14.3. By Client/Tenant

- Top clients/tenants by request volume.
- Top clients/tenants by cost units.
- Quota utilization and burn rates.
- Quota breaches, retries after `429`, and denial ratios.
- Usage breakdown by endpoint.
- Key rotation, credential status, and client tier.

Pull client/tenant details from access-controlled log/usage analytics. Dashboards must not expose secrets or unnecessary personal data. Where pseudonymous IDs are used, restrict drill-downs to authorized roles.

### 14.4. Fairness and Noisy Neighbor Tracking

- Top tenants' share of CPU, workers, and queues.
- Queue wait times by tenant tier.
- Running and pending jobs by tenant.
- Timeout/429 rates experienced by other tenants when one tenant surges.
- Gap between actual consumption and allocated budgets.

## 15. Integrating Monitoring with Rate Limiting and Quota Enforcement

Monitoring observes; the rate limiter and quota engine enforce. Both components must share semantics, though enforcement must never depend on dashboards to protect the system.

### 15.1. Decision Events

Each quota decision can emit an internal event containing:

```text
request_id
operation_id
principal_id / client_id / tenant_id (verified context)
route_template / action
scope_type
decision: allow | throttle | reject
reason_code
estimated_units
reserved_units
remaining_units
window_start / window_end
policy_version
```

This event supports auditing and analytics. Avoid logging tokens/secrets and restrict access to identifying fields. If decision events are emitted asynchronously, ensure telemetry does not stall requests; however, usage ledgers for quotas and billing require dedicated durability and consistency semantics.

### 15.2. Atomic Quota Accounting

Under concurrent requests sharing a quota, non-atomic check-then-increment logic allows limit bypasses:

```text
if used + cost <= limit:
    used = used + cost
    allow
```

Two workers can simultaneously read `used=90`, `limit=100`, `cost=8` and both allow the request. Use atomic reservations via database transactions, compare-and-set, Redis Lua scripts, or equivalent primitives. Ensure timeouts/retries with the same operation ID never reserve twice.

### 15.3. Handling Metering and Quota Store Failures

If the quota store becomes unavailable, failing open could let expensive endpoints consume unbounded resources. Consider local emergency caps, short-TTL cached budgets, or rejecting high-cost actions until recovery. Fail-open vs. fail-closed policies depend on risk and availability needs and must be designed, tested, and monitored upfront.

Never use a metrics store as the source of truth for quotas if metrics rely on sampling, eventual aggregation, or short retention. Enforcement requires storage with suitable atomicity and durability; monitoring metrics can be aggregated downstream.

## 16. Responses When Clients Exceed Quotas

For rate limits or temporary quotas, HTTP `429 Too Many Requests` is standard. Include `Retry-After` when you know when the client should retry:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 60
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.com/problems/quota-exceeded",
  "title": "Usage limit exceeded",
  "status": 429,
  "detail": "The current request budget is exhausted. Try again later.",
  "code": "QUOTA_EXCEEDED",
  "traceId": "01J..."
}
```

Avoid returning granular usage internals, internal limits, or another tenant's quota information. If your contract publishes quota headers (such as remaining/reset), follow documented standards and policies. Never expose abuse-detection thresholds or risk scores.

### 16.1. Separating Quotas from Service Overload

- `429` indicates the caller exceeded a rate or quota policy.
- `503 Service Unavailable` applies when the service is temporarily unable to handle requests due to capacity or dependency failures.
- `413 Content Too Large` applies when a request body exceeds size limits.
- `408` or gateway/client timeouts carry distinct semantics; do not use them to mask quota decisions.

Never return `429` for generic server errors, as clients will alter retry behavior inappropriately. Likewise, never return `503` for a contractually rate-limited client if the system is serving other clients normally.

## 17. Runbook for Quota Breaches or Expensive Endpoints

Every alert should map to a concrete investigation workflow:

1. **Identify scope:** service, route, method, client, tenant, timeframe, and policy version.
2. **Assess impact:** latency, 5xx rates, queues, DB pool, CPU, downstream costs, and number of affected tenants.
3. **Verify identity:** confirm whether client/key/tenant came from verified security context or caller-supplied metadata.
4. **Classify pattern:** legitimate peak, retry loop, client bug, expensive query, intentional abuse, or capacity bottleneck.
5. **Inspect quota decisions:** which scope tripped, which requests were allowed/rejected, and whether reservations double-counted.
6. **Limit blast radius:** apply targeted per-client/per-tenant/per-action throttling, concurrency caps, or pause heavy jobs per policy.
7. **Protect other customers:** verify fairness, queue isolation, and global capacity.
8. **Contact owner:** share request/operation IDs and guidance to fix retries or queries for legitimate integrations.
9. **Recover and reconcile:** verify reservations, actual costs, job states, and billing/usage ledgers.
10. **Prevent recurrence:** refine cost models, query limits, alert thresholds, SDK retry defaults, or quota policies.

Never immediately block an entire IP when a single client exceeds quota, especially if the IP may belong to a shared NAT/CGNAT/VPN. Target the verified actor or action first. During volumetric attacks threatening infrastructure, edge protections may enforce broader limits under incident policy with explicit TTLs and collateral-impact monitoring.

## 18. Testing Monitoring, Metering, and Quotas

Do not only test that the rate limiter returns `429`. Verify accurate usage recording, timely alerting, and tenant budget isolation.

| Scenario | Expected result |
|---|---|
| Normal quota usage | Usage counter/ledger increments under the right scope |
| Per-key quota exceeded | Only that key/integration is limited per policy |
| Multiple keys under one tenant | Tenant aggregate quota still prevents key-splitting evasion |
| Multiple users sharing an IP/NAT | Principal/tenant quotas remain isolated without blocking the whole group |
| Expensive endpoint with small/large inputs | Cost estimates and actual metering reflect the difference |
| Retried request with same operation ID | Reservations/usage are not double-counted beyond defined semantics |
| Concurrent requests hitting quota | Atomic reservation prevents race-condition overages |
| Quota store timeout | Emergency policy engages; no unbounded budget opens |
| Export job exceeds concurrency | New jobs are rejected/queued per contract; active workers remain protected |
| Overly complex query | Complexity/row/time limits safely terminate the request |
| Noisy neighbor tenant | Fair scheduling / concurrency caps protect other tenants |
| Cost spikes despite low request rate | Cost alert catches the expensive endpoint |
| Client retries relentlessly after `429` | Denial ratio / retry alert catches the pattern |
| High-cardinality client IDs | Metrics cardinality remains bounded |
| Logs contain synthetic API key/token | Secret sentinels never appear in logs |
| Usage ledger diverges from metrics | Reconciliation detects and classifies the discrepancy |
| Client rotates API key | Usage continuity follows integration/tenant policy |
| Brief threshold spike | Does not page noisily without meeting persistence criteria |

### 18.1. Load Testing by Cost, Not Just Request Rate

Generate workloads with similar request counts but vastly different costs: many small GETs vs. one large export; simple queries vs. complex queries; small files vs. large files; short AI inputs vs. long inputs. Verify cost units, concurrency limits, and alerts accurately reflect actual resource draw.

### 18.2. Testing Tenant Fairness

Have one tenant generate heavy load while another sends normal traffic. Confirm the heavy tenant is throttled within its budget while the other tenant maintains latency and availability within SLOs. Inspect queues, connection pools, and workers—not just HTTP status codes.

### 18.3. End-to-End Alert Testing

Inject synthetic usage breaching thresholds in a test environment and confirm alerts fire with the right routing, severity, context, and runbooks. Verify deduplication, auto-resolution, suppression, and that no secrets or PII appear in alert payloads.

## 19. Common Implementation Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Counting all requests equally | Expensive endpoints are underestimated | Assign cost units by route/action and input |
| Monitoring only total RPS | Cannot identify which client/tenant drives load | Multi-dimensional metering and usage ledger |
| Trusting caller-supplied client ID | Attribution and quotas can be spoofed | Derive identity from authenticated context |
| Enforcing quotas only per API key | Attackers create multiple keys to evade total limits | Enforce tenant-wide aggregate budgets |
| Enforcing quotas only per IP | NAT/CGNAT penalizes unrelated users | Limit by principal/client/tenant; use IP as a signal |
| Non-atomic check-then-increment | Concurrent requests exceed quotas | Atomic reservations and idempotency |
| Accounting usage only after execution | Resources are already consumed before rejection | Reserve upfront, settle afterward |
| Using metrics as the quota source | Sampling/eventual aggregation causes drift | Dedicated quota store / ledger |
| Putting raw client IDs in metric labels | Cardinality and storage explode | Low-cardinality labels plus log analytics |
| Alerting on every `429` | Alert fatigue | Alert on sustained patterns and impact |
| Monitoring only request counts | Low-volume expensive requests slip by | Track cost, concurrency, rows, bytes, downstream metrics |
| Non-idempotent retries | Double charging or duplicate jobs | Stable operation IDs and idempotency |
| Missing runbooks | Alerts fail to drive consistent remediation | Define owner, scope, actions, and rollback clearly |

## 20. Quota and Expensive Endpoint Monitoring Checklist

- [ ] Client, key, user, and tenant identities are extracted from verified security contexts.
- [ ] Quotas are separated from rate limits, concurrency caps, and resource budgets.
- [ ] Cost models cover expensive endpoints and input-driven cost variance.
- [ ] Cost is estimated/reserved before expensive operations and settled afterward.
- [ ] Reservations and metering enforce proper atomicity and idempotency.
- [ ] Metrics cover request rates, latency, errors, cost units, quota decisions, and saturation.
- [ ] Route labels use route templates; all metric labels remain low-cardinality.
- [ ] Tokens, API key secrets, raw bodies, signed URLs, and unnecessary PII are excluded from logs.
- [ ] Structured logs, traces, usage ledgers, and audits serve distinct, clear roles.
- [ ] Dashboards display service, endpoint, client/tenant usage, and fairness views.
- [ ] Alerts distinguish usage warnings, client abuse, endpoint saturation, global capacity, and limiter failures.
- [ ] Thresholds reflect quotas, baselines, costs, and impact; never alert on every `429`.
- [ ] `429`, `503`, and `413` responses follow proper HTTP semantics and include `Retry-After` when applicable.
- [ ] Runbooks cover investigating clients, tenants, endpoints, retries, and costs.
- [ ] Tests cover NAT/shared IPs, multi-key tenants, concurrency races, endpoint cost, and end-to-end alerts.
- [ ] Reconciliation runs between usage ledgers, reservations, actual costs, and metrics.
- [ ] Emergency policies exist for quota store or metering outages.
- [ ] Fairness mechanisms prevent any single tenant from monopolizing workers, queues, or connections.

Effective quota monitoring simultaneously answers “who is calling,” “what operation are they invoking,” and “how many resources does each operation consume.” When identities are verified, costs are modeled per endpoint/action, quotas are reserved atomically, and telemetry is cleanly layered across metrics, logs, traces, and usage ledgers, operations teams can spot quota overages or expensive endpoints before they degrade the entire platform. Alerts should focus on sustained patterns and real impact, while enforcement targets the appropriate principal, tenant, or action to protect capacity without causing collateral disruption to legitimate users.
