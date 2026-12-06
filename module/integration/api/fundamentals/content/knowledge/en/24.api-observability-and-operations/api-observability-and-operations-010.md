# Designing Alerts and Support Information for Integration Incidents

At 10:15, a partner's ERP system calls `POST /v1/orders`. After 8 seconds, the client reports a timeout; the partner does not know whether the order was created. Two minutes later, several other customers start seeing `503` and `429`. Operations receives multiple alerts for CPU, queues, gateway errors, and latency, yet does not know which alert matters most, who owns handling it, or what information to ask the partner for **without exposing access tokens or user data**.

This shows that **observability does not automatically turn into incident response capability**. Logs, metrics, traces, and audits provide visibility into the system; handling integration incidents effectively requires **meaningful alerting rules, clear ownership assignments, diagnostic context, runbooks, communication channels, and caller-facing support guidance**.

This lesson belongs to the **API Observability and Operations** chapter in the `INTEGRATION_API_FUNDAMENTALS` module. The module's scope is building foundations for designing APIs as communication contracts between systems: request-response, data, HTTP, errors, versioning, compatibility, alongside security, reliability, and performance considerations. Therefore, alerting and incident support must tie directly to **the contract consumers observe**, not merely the state of a single server.

> Endpoints, thresholds, dates/times, team names, minutes, alert labels, and severity levels in this lesson are **illustrative learning examples**. Real SLOs, SLAs, response times, and data usage permissions must be approved by the organization per service and contract.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **monitoring signals**, **actionable alerts**, **incidents**, **support cases**, and **audit records**.
2. Design API alerts based on **user impact, SLIs/SLOs, error rates, latency, saturation, and business outcomes** instead of CPU alone.
3. Properly evaluate `4xx`, `429`, `5xx`, timeouts, retries, idempotency, async jobs, queues, and webhooks.
4. Define severity, ownership, on-call, escalation, deduplication, and anti-alert-fatigue policies.
5. Standardize **alert payloads** and **support bundles** with just enough context to investigate, without secrets, PII, or other tenants' data.
6. Write runbooks for integration failures with **uncertain business outcomes**, avoiding retries that cause extra side effects.
7. Coordinate incident response, partner communication, status updates, post-incident reviews, and contract changes.
8. Test alerts with fault injection and measure operational effectiveness post-incident.

## 2. Five Concepts That Must Be Distinguished

| Concept | Nature | Example |
|---|---|---|
| **Signal** | Measurement/event indicating state | `api_http_requests_total`, request log, trace |
| **Alert** | Detected condition requiring a clear level of action | Sustained server error rate rapidly burning error budget |
| **Incident** | Service-impacting situation requiring coordinated response | Widespread order creation POST failures |
| **Support case** | Investigation or guidance request for a specific caller | Partner asks why `req_71` timed out |
| **Audit record** | Accountable trace with policy-defined integrity | Who changed quotas, revoked tokens, or issued refunds |

**Not every alert is an incident**, and not every support ticket warrants a system-wide alert. A single caller sending an invalid request and getting `422` may need integration guidance; if many valid clients suddenly start getting `422` right after a deployment, that can be a severe regression.

### Alerts Do Not Replace Business Evidence

A "payment timeout" alert does not mean "payment failed." Timeout only indicates **no result arrived in time**; the PSP may have already recorded the transaction. Before retrying an operation with side effects, inspect **`Idempotency-Key`, operation status, business identity, and reconciliation paths** per contract.

## 3. From Signals to Action: The Operational Flow

```mermaid
flowchart TD
    A["API gateway / service / DB / queue"] --> B["Logs, metrics, traces, audit"]
    B --> C["SLI / alerting rules"]
    C --> D{"Actionable impact?"}
    D -->|No| E["Dashboard, trend, ticket, or periodic review"]
    D -->|Yes| F["Group / dedupe / severity / routing"]
    F --> G["On-call + runbook + dashboard"]
    G --> H["Triage, mitigate impact, investigate"]
    H --> I["Update partners / status"]
    I --> J["Verify recovery and reconcile"]
    J --> K["Post-incident review + improvements"]
```

Key points:

- **Collecting telemetry ≠ firing alerts**: not every ERROR log should wake on-call.
- **Firing alerts ≠ resolving incidents**: alerts need owners, evidence, playbooks, and actions.
- **HTTP recovery ≠ business correctness restored**: after 5xx drops, UNKNOWN payments or undelivered webhooks may still remain.
- **Incident closed ≠ no communication needed**: depending on impact, publish outcomes and conduct post-incident reviews.

## 4. Criteria of a Useful Alert

An alert should satisfy as many of these criteria as possible:

1. **Recipient can act**: identifies an owner or coordinating team.
2. **Reflects customer impact**: e.g., valid order creation errors, not merely rising CPU.
3. **Carries diagnostic context**: service, environment, route, version, time, threshold, dashboard, runbook.
4. **Low noise**: sufficient windows and filtering, avoiding thousands of pages for one root cause.
5. **Matches urgency**: immediate page for outages, ticket for business-hours items.
6. **Has recovery criteria**: when the alert transitions to resolved.
7. **Access-controlled**: never puts PII, tokens, or raw request bodies into paging channels.
8. **Tested**: verifies rules actually catch simulated outages.
9. **Owned**: an owner maintains thresholds, runbooks, and escalations.
10. **Has a feedback loop**: measures false positives, missed incidents, and time-to-action.

An alert saying only `"ERROR count > 100"` without service, baseline traffic, impact, or action is usually a **raw signal**, not good alert design.

## 5. Four Layers of API Signals to Combine

| Layer | Question | Example signals |
|---|---|---|
| **Request experience** | Do callers get valid, timely results? | Success/error rates, p95/p99 latency, `429`, `503` |
| **Dependency/health** | Which component is bottlenecked or failing? | DB pool, queue lag, PSP timeouts, DNS/TLS failures |
| **Business correctness** | Are business effects right and unique? | Committed captures, duplicate prevention, reconcile backlog |
| **Security and policy** | Are there unauthorized accesses or anomalous changes? | Authz denial spikes, scope errors, access policy changes |

**Pages should generally tie to direct customer impact or imminent risk**; resource metrics like CPU, heap, or thread counts help diagnose root cause and can drive predictive alerts when reaching dangerous thresholds.

### Conditional Application of the "Golden Signals"

A common framework is **latency, traffic, errors, saturation**. Yet APIs with side effects must add **business correctness, freshness, recovery backlogs, and security incidents**. For example, returning `200` while issuing two refunds for one intent is a critical failure even with a 0% error rate.

## 6. Classifying HTTP Results Before Alerting

Never treat all `4xx` as provider failures:

| Response | Common explanation | Operational handling |
|---|---|---|
| `400/422` invalid input | Caller violated schema/validation | Docs, SDK tests, ticket if single client |
| `401` | Token missing/expired/wrong audience | Separate client config from auth outage |
| `403` | Caller lacks permissions | Monitor policies and security, do not auto-retry |
| `404` | Resource missing or hidden | Do not leak existence; watch spikes post-rollout |
| `409` | Business conflict or idempotency in-progress | Classify via machine code |
| `412` | Stale `If-Match`/revision | Client needs reload/concurrency resolution |
| `429` | Caller quota or capacity/load shedding | Scope, `Retry-After`, fairness, backpressure |
| `500` | Server error, bug or unknown outcome | Alert by impact and error code |
| `502/503/504` | Dependency/gateway/availability issues | Monitor, retry policies, and blast radius |

A single `404` can be normal; **a sudden `404` spike across all clients after a router deploy** signals a regression. `401`s rising as tokens expire periodically may not warrant paging; `401`s spiking across all OAuth clients after rotating signing keys can be an outage.

### `429` Does Not Always Mean "Server Error"

- One customer exceeds valid quota → support/quota dashboard.
- All small customers suddenly get `429` from a limiter bug → incident.
- Global load shedding producing widespread `429`/`503` → capacity incident.
- SDK retries ignoring `Retry-After` → guide client, stop retry storm.

**Alerts must distinguish routine policy denials from degraded capacity for valid requests.**

## 7. Alert on Symptoms Before Alerting on Root-Cause Hypotheses

Example:

```text
Symptom:
  valid POST /v1/orders 5xx and timeouts rising,
  multiple tenants impacted.

Possible causes:
  DB connection pool exhausted
  PSP latency increased
  Recent deployment regression
  Retry amplification
  API gateway routing failure
```

Use **symptom-based alerts** to trigger response, paired with **dependency alerts** adding context. Paging only on `CPU > 90%` lets DNS failures, corrupted configs, deadlocks, or bad API contracts fail customers while CPU stays low.

Conversely, a 10-second DB CPU spike that causes no user impact and recovers on its own can be logged as a trend rather than paging multiple responders.

## 8. Defining API SLIs Around the Contract

An SLI measures service quality; accurate alerting requires specifying:

- **Population**: which requests are counted?
- **Good event**: which conditions qualify as good?
- **Bad event**: which conditions represent provider failures or missed experience?
- **Time window**: over what interval is it measured?
- **Boundary**: gateway, server, client, or job completion?
- **Scope**: which routes, API versions, tiers, tenant groups, or regions?
- **Exclusions**: health checks, malformed test requests, internal synthetic traffic, if any.

Example SLI for order reads:

```text
Operation: GET /v1/orders/{id}
Population: authenticated, syntactically valid requests
Good: response respects permissions and contract, completes <= 300ms
Window: rolling 28 days
Target (example): 99.5% good
```

This target is **illustrative**, not a universal SLA. A `403` when a caller lacks permissions **can be the contract-correct response**, not a service error; yet a bug returning `403` to an authorized caller is still a bad experience. Status code metrics alone do not fully measure business correctness.

### Separate SLIs

- **HTTP availability**: valid requests receive appropriate responses.
- **Latency**: completes within budget per workload.
- **Business correctness**: right outcomes, no double charges, no wrong-tenant data.
- **Async completion**: jobs/webhooks complete within expectations.
- **Freshness/lag**: queues, read models, and reconciliation.
- **Security**: preventing unauthorized access, policy violation signals.

## 9. Error Budgets and Burn Rates: Avoiding Pages from Random Error Blips

Suppose a 30-day success SLO is **99.9%** for a defined request set. The error budget fraction is:

\[
1-0.999=0.001
\]

If during a short window the bad-event fraction is `0.005` (0.5%), the burn rate is roughly:

\[
\text{burn rate}=\frac{0.005}{0.001}=5
\]

Meaning the system **consumes budget about 5 times faster than the steady-state rate allocated over the window**, not that "5% of requests failed" or "the entire budget is already gone."

### When Designing Alerts

- **Fast burn**: high errors over a short time → usually requires paging.
- **Slow burn**: lower errors sustained over longer time → ticket/early investigation.
- Combine **long and short windows** to suppress single-spike noise while catching persistent outages.
- Require **minimum traffic** or confidence gating so one failure out of a few requests is not mistaken for a mass outage.
- Never pick a single traffic-independent `5xx/min` threshold for every endpoint.
- Account for **low-traffic, high-risk operations**: one duplicate refund can warrant paging even before SLO rates look bad.

**Formulas illustrate burn-rate math**, not the only formula for all objectives; SLOs vary across latency, availability, jobs, and data correctness.

## 10. Example Tiered Alert Design

| Alert | Illustrative condition | Handling level | Action |
|---|---|---|---|
| Public Orders API error-budget fast burn | Bad requests on SLI exceed fast-burn threshold across short and long windows | Page on-call | Assess impact, rollback/mitigate |
| API latency slow burn | p95 or good-event latency SLI degrades persistently | Ticket or page by impact | Inspect traces, capacity |
| Duplicate committed payment effect | Evidence same capture operation committed twice | Immediate business/security page | Halt new processing, reconcile |
| Global 429 anomaly | Many valid tenants abnormally quota-rejected | Page if widespread | Check quota service/limiter |
| Single client exceeds quota | One client repeatedly hits 429 | Support ticket / self-service | Guide backoff or quota |
| Webhook DLQ age exceeded | Event deliveries overdue past commitments | Page or ticket per SLA | Inspect endpoints/subscribers |
| Async jobs stuck | Jobs fail to progress past published deadline | Page if broad; ticket if single job | Workers/queues/runbook |
| Critical audit pipeline backlog | Outbox exceeds durable threshold or data-loss risk | Page security/ops | Preserve integrity, containment |
| Docs/schema drift | Sandbox/contract tests mismatch production | Release blocker/ticket | Fix docs/implementation |

**A paging alert must identify someone who can actually reduce impact.** For instance, a single webhook subscriber failing may be caused by the partner's endpoint being down; the API team can monitor/retry, yet cannot fix the partner's server.

## 11. PromQL Examples for Observing HTTP Errors

Suppose the system exposes counter `api_http_requests_total` with low-cardinality labels `service`, `route`, `status_class`. 5xx ratio over 5 minutes:

```promql
sum(rate(api_http_requests_total{
  service="orders-api",
  route="/v1/orders",
  status_class="5xx"
}[5m]))
/
clamp_min(
  sum(rate(api_http_requests_total{
    service="orders-api",
    route="/v1/orders"
  }[5m])),
  1e-9
)
```

This is an **illustrative example**. Real setups must align event populations, exclude health/synthetic traffic outside SLIs, enforce traffic gating, and also evaluate `429`, correctness, latency, and batch item statuses. `clamp_min` only guards against division by zero; **do not let tiny traffic samples turn into paging signals**.

### Traffic-Volume Guard Example

```promql
(
  sum(rate(api_http_requests_total{
    service="orders-api",route="/v1/orders",status_class="5xx"
  }[10m]))
  /
  clamp_min(
    sum(rate(api_http_requests_total{
      service="orders-api",route="/v1/orders"
    }[10m])),1e-9)
) > 0.05
and
sum(increase(api_http_requests_total{
  service="orders-api",route="/v1/orders"
}[10m])) > 500
```

Conditions >5% across >500 attempts/10 minutes are **illustrative only**, not a universal production rule for every endpoint. A low-traffic payment flow with wrong monetary amounts needs its own rule.

## 12. Histograms and Percentiles for Detecting Latency

Suppose the exporter emits histogram `api_http_request_duration_seconds_bucket`. p95 over 10 minutes:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(api_http_request_duration_seconds_bucket{
      service="orders-api",
      route="/v1/orders"
    }[10m])
  )
)
```

Notes:

- Bucket boundaries must align with latency objectives.
- Aggregate compatible histograms; **never average per-instance p95s**.
- Do not watch only p95 when a small group suffers terrible p99.
- Separate server, gateway, client-observed, and end-to-end job completion latency.
- Verify route/version labels on histograms so distinct workloads do not mix.
- An API returning `202` in 10 ms while the job fails 20 minutes later is never job success.

### Alerting on Saturation

Rising DB connection wait or queue lag can forewarn latency failures. Yet **saturation alone does not always equal impact**; use it as a predictive/triage signal alongside SLIs.

## 13. Defining Alert Severity by Impact

A reference matrix:

| Level | Illustrative impact | Response |
|---|---|---|
| **SEV1** | Widespread loss of ordering/charging, risk of duplicate charges, or critical data leak | Immediate coordination, security/business engaged, communicate per policy |
| **SEV2** | Critical API degraded persistently across tenants, job backlog threatens commitments | Page owner, incident commander if needed |
| **SEV3** | Subset of customers/partners impacted, safe workaround exists | Prioritize support, controlled escalation |
| **SEV4** | Early warning, minor degradation, within commitments | Ticket/business-hours review |

These levels are **examples only**. Organizations may use P0–P4 or other names; define consistently by **blast radius, business breakage, data loss, security risk, duration, and recoverability**.

### Never Assign Severity from HTTP Status Alone

- A `500` on a rarely used experimental endpoint may matter far less than a `200` issuing a double refund.
- Mass `401`s after a signing-key rotation can be an outage despite being 4xx.
- A valid `429` for a quota-exceeding caller is not necessarily an incident.
- Undelivered webhooks violating SLAs can be severe even while POST APIs stay 2xx.

## 14. Firing, Recovery, and Anti-Flapping Conditions

A rule may need:

- **Evaluation interval**: calculation cadence.
- **Lookback window**: sampling duration.
- **For/persistence**: how long the breach must persist before firing.
- **Severity and routing**: accountable responders.
- **Recovery threshold**: when resolved, including hysteresis if appropriate.
- **Grouping labels**: group instances sharing the same cause.
- **Inhibition/dependency**: suppress downstream alerts once upstream outage is confirmed.
- **Silence/maintenance**: scope, owner, TTL, and reason.

Conceptual rule example:

```yaml
alert: OrdersHighErrorRate
scope: production/orders-api
query: valid_request_bad_fraction_over_10m
fire_when:
  fraction_gt: 0.05
  requests_in_window_gt: 500
  persists_for: 5m
resolve_when:
  fraction_lt: 0.02
  persists_for: 10m
routing:
  owner: api-oncall
  severity: SEV2
  runbook: https://runbooks.example.test/orders-errors
```

**The YAML above is policy pseudocode**, not runnable Prometheus/Alertmanager syntax. Hysteresis separates resolve from fire thresholds to avoid **flapping**, yet must never mask genuine ongoing outages.

## 15. Alert Fatigue: More Alerts Do Not Improve Incident Response

One DB outage can trigger:

```text
DB connection pool saturation
  -> Orders API 503
  -> Payment orchestration retrying
  -> Gateway timeout
  -> Webhook queue lag
  -> Multiple partner support tickets
```

Paging multiple teams independently without correlation wastes time investigating in silos and can even cause **everyone to retry/test, creating fresh side effects**.

Noise-reduction techniques:

1. **Group** alerts by related service, environment, and symptom/root cause.
2. **Deduplicate** multiple instances of the same rule.
3. **Inhibit** downstream alerts when an upstream cause is confirmed, without suppressing critical business correctness/security signals.
4. Set **`for` windows** to filter non-impacting transient blips.
5. Enforce approved, auto-expiring **maintenance windows**.
6. Route non-urgent conditions to **tickets**.
7. Embed **runbook links** and direct evidence in alerts.
8. Post-incident, review **non-actionable pages, missed detections, and false positives**.
9. Avoid per-`tenant_id`/per-`request_id` alerts that create cardinality and noise.
10. Preserve original evidence even after alerts are grouped.

**Never silence all alerts for a service during an incident**: you might miss a double charge or data leak unrelated to the latency issue.

## 16. Routing, Ownership, and Escalation

An accurate alert is still useless if nobody takes ownership.

A minimal routing model:

```text
API external availability -> API on-call (primary)
DB saturation            -> Database platform (secondary)
Auth/token incident      -> Identity + API on-call
Cross-tenant data leak   -> Security incident response
Payment outcome UNKNOWN  -> Payments operations + reconciliation
Partner-specific webhook -> Integration support + partner owner
Audit pipeline critical  -> Audit/security operations
```

### Every Rule Needs Metadata

| Attribute | Role |
|---|---|
| Owner team | Maintains the rule/SLI |
| Primary on-call | Receives the alert first |
| Secondary escalation | Receives if primary does not acknowledge |
| Runbook | Safe steps and checks |
| Dashboard | Symptoms and blast radius |
| Dependency map | Teams needing coordination |
| Severity policy | Determines page vs. ticket |
| Maintenance policy | Conditions allowing silences |
| Contact channel | Incident channel, ticket queue, pager |
| Last test/review date | Confirms rule still works |

**Escalation is more than "pinging more people."** Define actions on unacknowledged pages, incident commanders for multi-team outages, decision authority, and handoffs when primaries are unavailable.

## 17. Sample Alert Payload: Diagnostic Enough, Zero Data Leaks

```json
{
  "alertId":"alert_orders_api_errors_20261127",
  "name":"OrdersApiFastErrorBudgetBurn",
  "status":"firing",
  "severity":"SEV2",
  "service":"orders-api",
  "environment":"production",
  "apiVersion":"v1",
  "route":"/v1/orders",
  "window":"10m",
  "observedBadFraction":0.087,
  "thresholdBadFraction":0.05,
  "requestCount":18420,
  "firstObservedAt":"2026-11-27T10:10:00Z",
  "owner":"api-oncall",
  "runbookUrl":"https://runbooks.example.test/orders-errors",
  "dashboardUrl":"https://observability.example.test/d/orders-api",
  "incidentKey":"orders-api:production:availability"
}
```

Numbers and URLs are hypothetical. Payloads **must not contain**:

- Bearer tokens, API keys, cookies, webhook signing secrets.
- User emails, phone numbers, or addresses.
- Raw request bodies or payment cards.
- Full `Idempotency-Key`s/cursors.
- Full URLs containing sensitive query parameters.
- Tenant names or ID lists outside what recipients are authorized to see.

Provide **links to access-controlled dashboards** rather than embedding confidential data in SMS/pagers/emails.

## 18. Correlation IDs Needed for Support Handling

Effective triage typically uses these IDs:

| Identifier | Meaning | Who can receive it? |
|---|---|---|
| `request_id` | One HTTP attempt | Usually returnable to callers per policy |
| `trace_id` | Tracing flow across services | Can serve as reference; **not a credential** |
| `operation_id` | One logical business operation | Only actors authorized for the operation |
| `order_id` | Business resource | Must check permissions before disclosing |
| `idempotency_key` | Caller-created key for retries | Do not put in public logs/tickets |
| `event_id` | One business event occurrence | Scoped by subscription/tenant |
| `delivery_id` | One webhook delivery attempt | For the right subscriber when permitted |
| `audit_event_id` | One audit record | Usually internal-only with RBAC |

**Never treat `request_id` as proof the caller owns an order.** When receiving a ticket, authenticate client/tenant identity through a valid support channel before using IDs to look up related data.

## 19. Request IDs and Trace Context Should Exist from Request Start

Illustrative request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: <stable-client-key>
traceparent: 00-4f3c10ea27b14288bba9610fea0930df-2cf6a5d3a947b812-01

{"cartId":"cart_71"}
```

Illustrative error response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 15
X-Request-Id: req_7e82
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/service-unavailable",
  "title":"Service temporarily unavailable",
  "status":503,
  "code":"SERVICE_UNAVAILABLE",
  "requestId":"req_7e82"
}
```

`X-Request-Id` is an **illustrative convention header**, not a mandatory HTTP header. Servers should issue or normalize request IDs at trust boundaries, avoiding unconditionally trusting caller-supplied IDs. `traceparent` is also **not authentication proof** and needs validation, baggage limits, and proper sampling policies.

### Guidance for Callers Opening Support Cases

"Provide **timestamp with timezone, endpoint/method, HTTP status, machine error code, request ID, and impact scope**; never send tokens, card details, passwords, or payloads containing personal data."

When domain details must be checked, support agents must **verify tenant/actor permissions** before using operation/resource identifiers.

## 20. Minimal "Support Bundle" for API Incidents

Rather than asking customers for screenshots or full HTTP payloads, publish a **short, safe, verifiable support template**.

| Field | Example | Why needed |
|---|---|---|
| Environment | `production` / `sandbox` | Avoid looking in wrong cluster |
| Time window | `2026-11-27 10:15–10:25 UTC` | Align telemetry, account for clock skew |
| API version | `v1` | Relates to routing/contract |
| Route + method | `POST /v1/orders` | Locate SLI and runbook |
| HTTP status / error code | `503 SERVICE_UNAVAILABLE` | Classify recovery |
| Request ID | `req_7e82` | Trace a single HTTP attempt |
| Trace ID (if any) | `4f3c...` | Distributed tracing if retained |
| Operation ID (if any) | `op_81` | Reconcile logical operation |
| Impact scope | 32/100 calls failing | Estimate blast radius |
| Started when? | Post-release/unknown | Correlate changes |
| Retry/SDK behavior | 3 attempts, backoff, same key | Prevent double effects |
| Expected/observed | Expected 201, got timeout | Identify contract gap |
| Client identity | Authenticated via support portal | Safely scope lookup |

**Never include** Bearer tokens, cookies, raw idempotency keys, client secrets, card numbers, PII-bearing request bodies, or unauthorized ID lists in tickets.

### Partner Support Submission Template

```text
Environment: production
API version: v1
Method/route: POST /v1/orders
Time window: 2026-11-27 10:15:00–10:17:00 UTC
Request ID(s): req_7e82, req_7e83
Error: 503 SERVICE_UNAVAILABLE; one attempt timed out client-side
Retry behavior: two attempts, same logical operation and stable key
Observed impact: roughly 12% of create-order attempts failed
Expected behavior: order created once, 201 response
Outcome currently known: UNKNOWN; no new intent created yet
Support account: identified through authenticated support portal
Sensitive content: omitted
```

Support docs must state **which secure channels to submit through**, log/trace retention durations, and how to recover when callers lack a request ID. When replying, support must verify permissions before disclosing order/operation status.

## 21. Auto-Generating Support References from Responses Without Extracting Secrets

A response can return a request ID and stable error code:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req_8d12

{
  "type":"https://api.example.test/problems/rate-limit",
  "title":"Rate limit exceeded",
  "status":429,
  "code":"REQUEST_RATE_LIMITED",
  "requestId":"req_8d12"
}
```

Client SDKs can collect non-sensitive metadata for users to copy into support cases:

```typescript
type SupportReference = {
  route: string;
  method: string;
  apiVersion: string;
  occurredAt: string;
  requestId: string | null;
  statusCode: number;
  errorCode: string | null;
};

function buildSupportReference(args: {
  routeTemplate: string;
  method: string;
  apiVersion: string;
  response: Response;
  parsedProblem?: { code?: string };
}): SupportReference {
  return {
    route: args.routeTemplate, // Do not use raw URL/query containing PII.
    method: args.method,
    apiVersion: args.apiVersion,
    occurredAt: new Date().toISOString(),
    requestId: args.response.headers.get("X-Request-Id"),
    statusCode: args.response.status,
    errorCode: args.parsedProblem?.code ?? null
  };
}
```

This illustrative code extracts only the **route template**, omitting request bodies and secrets. Real implementations must validate inputs, bound/normalize fields, and **never auto-upload support bundles externally** without proper permissions/consent.

## 22. Request Logs, Traces, Audits: Which to Check When?

On-call might receive a ticket with only a `request_id`. Lookup sequence:

1. **Request summary log**: service, API version, status, duration, error code, verified tenant scope.
2. **Trace ID** from the request log: if retained and sampled, inspect gateway→service→dependencies.
3. **Metrics** in that time window: is this an isolated fault or widespread outage?
4. **Business operation state**: did the request commit, was there an idempotency replay?
5. **Audit/outbox**: for sensitive actions, verify actor/action/outcome and completeness.
6. **External systems**: for payments/webhooks, check provider/consumer state within authorized channels.

**Absence of a trace does not prove a request did not occur.** Traces can be dropped by sampling, collector outages, retention, or broken propagation. **Absence of logs also cannot confirm a business effect did not happen.** For exact reconciliation, use domain ledgers/statuses and appropriate audits.

### IDs Do Not Replace One Another

- `request_id` tracks one HTTP attempt.
- `trace_id` tracks trace/spans, which can differ across retries/queues.
- `operation_id` tracks business intent.
- `idempotency_key` binds retries of equivalent semantics, never an access token.
- `event_id` tracks a business event.
- `delivery_id` tracks each webhook attempt.
- `audit_event_id` tracks an audit record.

A client retrying 3 times may have **3 request IDs**, yet only **1 business operation** committed.

## 23. Runbook: Partner Reports "POST Timed Out, Don't Know If Created"

**Goal:** determine outcome without creating extra business effects.

```mermaid
flowchart TD
    A["Client POST timeout"] --> B["Verify caller + time + request/operation IDs"]
    B --> C["Check logs/traces and request outcome"]
    C --> D{"Domain operation status"}
    D -->|COMMITTED| E["Return existing resource/status"]
    D -->|IN_PROGRESS| F["Poll/wait per contract"]
    D -->|KNOWN_FAILED| G["Return error code and remediation"]
    D -->|UNKNOWN| H["Reconcile PSP/DB/outbox"]
    H --> I{"External outcome confirmed?"}
    I -->|Effect exists| E
    I -->|No effect, with proof| G
    I -->|Still uncertain| J["Keep UNKNOWN; do not submit new intent"]
```

### Safe Steps

1. **Authenticate** the partner and tenant; gather time range with timezone.
2. Find `request_id` in logs; look up `trace_id` if present.
3. Query the idempotency store under the **exact scope** (tenant + client + operation + key); never print raw keys in tickets.
4. Check canonical order/payment status and ledger.
5. If PSP timed out, use **provider references and reconciliation**; never assume timeout means failed.
6. If the operation committed, return resource/operation status **to an authorized caller**.
7. If still processing, guide polling or retrying with **the same key/request semantics** per policy.
8. If the key expired past retention, verify business uniqueness and check ledgers before submitting anew.
9. Record final outcome, attempts, impact, and recovery evidence.

**Never** advise callers to "resend with a new `Idempotency-Key`" just because of a timeout. That risks double captures or duplicate orders.

## 24. Runbook: Multiple Customers Hit 503, 504, or Rising Latency

Triage in order:

1. Bound **impact**: route, API version, valid-request failure rate, tenants/tiers/regions, start time.
2. Check SLI/error-budget burn and error counts; verify sufficient traffic volume.
3. Check deployments/configs/feature flags/quota changes around onset.
4. Inspect gateway errors, upstream resets, DNS/TLS, connection pools, DB saturation, PSP latency.
5. Find representative traces: fast/successful vs. slow/failing, downstream spans.
6. Check **retry amplification** from SDKs/gateways/services and circuit breakers.
7. Apply reversible mitigations: shed heavy queries/batches, roll back deployments **if data-compatible**, scale/bulkhead within capacity.
8. Verify post-mitigation: 5xx, p95/p99, queue backlogs, job completions, business correctness.
9. Publish status updates matching impact scope and safe retry guidance.
10. Reconcile any `UNKNOWN` operations generated during the outage.

### Avoid a Harmful Recovery Step

Raising retry attempts to 10 to "power through 503s" hits an overloaded downstream with **an even bigger storm**. Mitigation generally needs **load shedding, backoff, jitter, retry budgets, and admission control**, not more retries.

### Rollback Is More Than Switching Routes

If a new release wrote enums/schema formats that the old version cannot read, a **traffic rollback** may break against already-written state. Runbooks must flag data risks, migrations, and decision owners.

## 25. Runbook: API 429s Spike — Misbehaving Caller or Broken Limiter?

Steps:

1. Classify `429` by `error.code`: caller quota, per-request work cap, job concurrency, or global shedding.
2. Inspect limiter scope: client, tenant, version, region, resource cost.
3. Compare traffic **before and after retries**, SDK versions, and request bursts.
4. Verify the server emits `Retry-After` per policy and whether clients honor it.
5. Check whether one customer exceeded quota or many valid customers are blocked simultaneously.
6. Check recent config deploys changing windows/token buckets or cache/routing bugs miscounting quotas.
7. If client-driven, guide backoff/queuing/smaller batches and approve quota increases formally if warranted.
8. If provider-driven, fix limiter/config, assess blast radius, and avoid "turning off all protection" and overloading the system.
9. Record any docs/SDK/test updates needed if behavior changed.

**Hard limits differ from rate quotas:** if `limit=500` exceeds `max=100`, the client must shrink page size; waiting out `Retry-After` will not make that request valid.

## 26. Runbook: Abnormal Surge in Authorization Errors

A `401/403` spike can stem from:

- Expired tokens or broken token refresh flows.
- Out-of-sync signing key/JWKS rotation.
- Gateway changed audience/issuer validation.
- New scope mappings/policy versions unexpectedly tightening access.
- Client configs sending wrong credentials.
- Attacks: credential stuffing, resource enumeration, BOLA attempts.

Triage:

1. Determine scope: single client or all clients, which endpoints or tenant groups.
2. Check auth service health, signing keys, clock skew, issuer/audience.
3. Review recent policy deployments and scope/role changes.
4. Inspect security metrics/denied audits within permissions, **without exposing resource existence**.
5. If a bug, safely roll back policy after security review; if valid denials, guide granting proper scopes.
6. If compromise is suspected, escalate to a security incident and rotate/revoke credentials per procedure.

**Never enable "allow all" to restore 2xx.** Fixing authorization safely takes priority, even if it disrupts consumers previously relying on buggy permissive behavior.

## 27. Runbook: Delayed Webhooks, Duplicate Deliveries, or Growing DLQ

Webhooks can deliver **at least once**, requiring consumer deduplication.

Observability sources:

| Source | Signals |
|---|---|
| Queue metrics | Oldest pending age, backlog size |
| Delivery metrics | Attempts, success/failure, retry delays, DLQ |
| Delivery logs | Event ID, delivery ID, target subscription alias, HTTP status |
| Traces | Relay→subscriber, timeouts/TLS/DNS |
| Business/audit | Logical events and committed effects |
| Subscription config | URL, signing key version, event schema version |

### Investigation

1. Identify **authorized affected subscribers/tenants** and event types.
2. Classify failures: endpoint 5xx, TLS, DNS, 429, signature/schema 4xx, timeouts.
3. Check retry schedules, `Retry-After` if supported by contract, retention, and DLQ policies.
4. Never duplicate logical events on delivery retries; keep `event_id` stable per contract.
5. Re-drive DLQ once the consumer fixed its bug and **idempotent processing** is confirmed.
6. Do not replay the entire backlog in one burst beyond load limits; prioritize oldest within SLA bounds.
7. Give subscribers authorized event/delivery references without sending full sensitive payloads over support channels.
8. Confirm **final business effects**, not merely HTTP ACKs.

**Webhook ACKs** do not prove the subscriber committed the business effect if consumers ACK prior to durable inbox persistence. Subscriber contracts and reconciliation are required.

## 28. Runbook: Slow Async Tasks or "Lost Results"

A `POST /v1/export-jobs` returning `202` fast does not mean the job finished. Alerts should watch:

- Job intake rate (`202`).
- `queued`, `running` counts, and backlog age.
- Job execution duration and completion SLI.
- `failed`, `cancelled`, `unknown`, or stuck states.
- Artifact readiness/expiry and download permissions.
- Worker restarts, queue visibility timeouts, outbox lag.
- Completion webhook delivery if applicable.

### Processing Sequence

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    C->>A: POST export-job
    A->>S: Commit job + outbox
    A-->>C: 202 + jobId + Location
    A->>Q: Publish work
    Q->>W: Deliver job
    W->>S: Update status and artifact
    C->>A: GET job status
    A-->>C: completed / failed / running
```

If a job takes 40 minutes against a 5-minute contractual promise, alert on the **job completion SLI**, not just HTTP latency. Upon recovery, verify older jobs still honor promised status/result URIs and artifact retention.

## 29. Runbook: Suspected Double Business Effect

This incident is usually far more severe than many routine `5xx` errors.

Payment capture example:

```text
Logical payment intent: pi_2048
Capture operation: cap_2048_1
Request attempts: req_A, req_B, req_C
Idempotency-Key: kept confidential in store, never printed on pager
Observed PSP charges: requires reconciliation
Business ledger: source of truth per policy
```

Procedure:

1. Engage payments/security/finance teams per severity.
2. **Containment:** pause the workflow causing double effects safely; never delete ledger rows.
3. Authenticate identity/scope, then inspect operations, audits, and PSP references.
4. Separate **multiple HTTP responses/retries** from **multiple committed captures**.
5. If a duplicate effect occurred, remediate via **business/PSP refund/void workflows**, not by "rolling back" via route switches.
6. Document precisely what is confirmed vs. unconfirmed.
7. Reconcile all operations across the affected window.
8. Strengthen idempotency/unique constraints, fault-injection tests, and runbooks.

**Never rely on `http_201_total` to determine how many times money was charged.** Under idempotency contracts, replays can return `201` again without creating new effects.

## 30. Runbook: Data Leak or Audit Gap Detected

Signs requiring special escalation:

- Cross-tenant resource exposure.
- Shared cache/CDN serving unauthorized representations.
- API logs containing tokens/cards/PII.
- Authz policy bypass.
- Audit outbox missing records or failing reconciliation with business ledgers.
- Admins altering retention or deleting evidence against policy.

Principles:

1. **Prioritize containment and evidence preservation**; do not delete telemetry before proper authorization.
2. Never paste leaked data contents into broad channels.
3. Restrict log/audit view permissions and enforce security/compliance policies.
4. Reconcile business records against audits, accounting for delivery lag and deduplication.
5. Distinguish "missing trace" (sampling) from "missing mandatory audit" (potentially critical).
6. Fulfill notification obligations per policy and applicable regulations, avoiding guessing legal deadlines.
7. Maintain accountability over decision makers and action timestamps.

**Never use API compatibility as an excuse to delay patching critical authorization bugs.** Insecure behavior is not a commitment worth keeping.

## 31. Choosing the Right Communication Channel for an Incident

| Channel | When to use | Content to include |
|---|---|---|
| Pager/on-call | Immediate action required | Severity, symptom, owner, runbook, dashboard |
| Internal incident channel | Multi-team coordination | Timeline, hypotheses, actions, owners |
| Support ticket | Single partner or non-urgent issue | Request refs, scope, troubleshooting |
| Status page | Broad public service impact | Affected services/capabilities, status updates |
| Partner email/webhook | Contractual notices or direct impact | Scope, safe workarounds, guidance |
| Security/compliance channel | Data and permission incidents | Evidence protection, restricted distribution |
| Post-incident review | Learning and prevention | Timeline, causes, impact, action items |

Never blindly put **tenant IDs, emails, order IDs, raw URLs, or payloads** onto public status pages. Public communications must be vetted and state **what is confirmed**, without speculating on root causes.

## 32. Roles During a Major Incident

A multi-team incident needs clear roles:

- **Incident commander:** coordinates priorities, assesses severity, assigns work, sets communication cadence.
- **Technical lead / subject-matter owner:** technical triage, mitigation, and verifying fixes.
- **Communications lead:** posts status/partner updates using verified facts.
- **Scribe/timeline owner:** records decisions, changes, timestamps, and actors.
- **Security/compliance owner:** engaged when sensitive data or special policies apply.
- **Partner support lead:** guides clients/partners, verifies permissions, gathers safe details.

In smaller incidents, one person may wear multiple hats, yet **who holds decision authority** must stay clear. Never let a support agent issue refunds or grant scopes ad hoc just to close a ticket without authorization.

## 33. Update Cadence and What May Be Disclosed

During prolonged incidents, update on a **cadence set by severity/policy** rather than waiting for partners to ask repeatedly.

A good update separates:

- **Confirmed:** which services/operations are impacted, since when (per available evidence).
- **Investigating:** causes or scope not yet backed by sufficient evidence.
- **Actions taken:** safe mitigations applied and observed effects.
- **Current guidance:** wait/retry per `Retry-After`, poll jobs, **do not create new payment intents** when outcomes are unknown.
- **Next update:** per published status schedule.
- **Support channel:** where to send sanitized request IDs/operation IDs.

**Never promise a recovery ETA without solid basis.** Publish the next scheduled status update time instead, without promising the outage will end by then.

### Example Status Notice

```text
Status: Investigating
Affected service: Orders API - order creation and status lookup
First observed: 2026-11-27 10:10 UTC
Confirmed impact: Elevated 503/timeout rate on a subset of valid requests
Root cause: Under investigation
Caller guidance:
  - Respect Retry-After and retry budgets
  - For timed-out order creation requests, keep the same Idempotency-Key
  - Poll operation status; do not submit new intents while outcome is uncertain
Next update: Via status page/support channel per published schedule
```

This is a **content template**, not a real incident record.

## 34. When Declaring Recovery, What Needs Verification?

An incident must not close the moment 5xx counters drop to 0.

Recovery checklist:

- Availability/latency SLIs remain stable over an appropriate observation window.
- Quotas/429s and retries return to baseline with no remaining amplification.
- DB/queue/worker saturation returns to safe levels.
- Job backlog/oldest age is draining and finishing within contractual bounds.
- Webhook DLQ processed per plan with zero duplicate business effects.
- `UNKNOWN` payment/order outcomes reconciled or assigned owners/tracking plans.
- No remaining error spikes in SDK/client-observed latency.
- Affected tenants/regions confirmed per appropriate scope.
- Telemetry/audit pipelines are no longer losing mandatory data.
- Temporary mitigations have owners and removal plans without causing new regressions.
- Status/support channels updated accurately.

**HTTP recovery does not mean all long-running workflows have recovered.** Communicate clearly: "Request intake has stabilized; backlog reconciliation continues" rather than declaring everything finished prematurely.

## 35. Post-Incident Reviews Must Connect to API Contracts

A good post-incident report includes:

1. **User/partner impact:** routes/operations, % requests, operation counts, duration, regions.
2. **Timeline:** detection, acknowledgment, mitigation, recovery, reconciliation, communications.
3. **Detection gaps:** alerts firing too late, wrong owner, or noisy.
4. **Technical and organizational factors:** timeouts, retries, quotas, deploys, dependencies, ownership.
5. **Business correctness:** any double effects, missed events, or audit gaps?
6. **What worked/failed:** runbooks, client docs, trace/log correlations.
7. **Action items:** owners, deadlines, verification tests, alert updates.
8. **Communication improvements:** status updates, partner coordination.
9. **Policy/contract changes:** updates needed to timeouts, retries, scopes, or version docs.
10. **Follow-up validation:** fault injection and testing new alerts.

Never write simply `"root cause: missing retries"`; retries might actually have amplified the outage. Describe the **causal chain**, supporting evidence, and changes reducing recurrence probability or impact.

## 36. Preventing Support Data from Becoming a Leak Channel

Support bundles, incident channels, and dashboards must follow:

- **Least privilege**: support sees only data for authorized tenants/cases.
- **Data minimization**: collect only fields needed for diagnosis.
- **Redaction**: strip tokens, cookies, bodies, signing secrets, cards/PII.
- **Retention**: ticket attachments/log exports have bounded lifespans.
- **Access auditing**: track who views/exports sensitive data.
- **Separate scopes**: technical log access does not grant audit/ledger access.
- **Correlate safely**: reference IDs look up state post-authentication, never acting as bearer credentials.
- **External reporting**: share only authorized impact scopes, avoiding other customers' information.

If a support portal allows querying `operation_id`, **it must authenticate the actor/tenant** before returning state. Never build support endpoints along the lines of "anyone holding the ID can view any operation."

## 37. Measuring Alerting and Support Effectiveness

Alongside API metrics, measure operational processes:

| Metric | Meaning | Watch out for |
|---|---|---|
| **Time to detect** | From impact onset to detection | Start time may be estimated |
| **Time to acknowledge** | From alert firing to on-call ACK | Not the same as starting mitigation |
| **Time to mitigate** | Until impact drops markedly | Distinct from full recovery |
| **Time to restore** | Until service meets recovery criteria | Define boundary clearly |
| **Time to reconcile** | Until `UNKNOWN` outcomes are resolved | Often longer than availability restore |
| **Actionable page rate** | Fraction of pages truly requiring action | Needs clear review criteria |
| **False-positive/false-negative** | Spurious alerts vs. missed incidents | Cannot measure from alerting system alone |
| **Alert-to-ticket routing accuracy** | Sent to the right owner? | Ownership maps shift with org changes |
| **Partner support resolution time** | Ticket resolution duration | Do not equate with outage severity |
| **Runbook success/coverage** | Did runbooks lead cleanly to diagnosis/mitigation? | Test periodically |
| **Customer-visible impact** | Operations/tenants actually affected | Never put raw tenant ID in metric labels |

Never optimize solely for **"fewer pages."** Turning off alerts cuts pages while increasing **missed incidents**. Balance noise against sensitivity, especially for monetary correctness and security alerts.

## 38. Summary Table: Detect Right, Handle Right

| Incident | Priority alert | Support info | First runbook |
|---|---|---|---|
| Widespread GET 5xx | Error-budget burn/availability | Route, version, request IDs, time | Dependency & deploy triage |
| p99 spikes while 5xx stays low | Latency SLI + saturation | Client vs. server observed latency | Slow traces/DB/queues |
| POST timeout with UNKNOWN outcome | Unknown-outcome backlog + dependency | Operation ID, stable-key handling | Idempotency/reconciliation |
| One client continuous 429 | Non-page support/quota ticket | Rate scope, `Retry-After`, SDK attempts | Quota & client backoff |
| Global limiter wrongly returning 429 | Multi-tenant error/429 anomaly | Affected routes/versions | Rate limiter incident |
| Mass 401/403 spike | Auth availability/policy anomaly | Non-sensitive client ref, error code | Identity & policy triage |
| Delayed webhooks | Oldest pending age/DLQ | Event/delivery IDs post-auth | Subscriber/replay runbook |
| Export jobs not finishing | Job completion SLI | Job ID, status, creation time | Workers/queues/storage |
| Two captures for one intent | Business uniqueness violation | Scoped operation references | Containment/finance reconcile |
| Cross-tenant data visibility | Security incident | Minimal, via secure channel | Containment & audit |
| Missing audit records | Audit completeness/backlog | Internal audit IDs, timeline | Outbox/ledger reconciliation |

**Practical takeaway:** an alert is useful only if opening it immediately tells the responder **the impact scope, where to inspect evidence, whom to involve, and which actions are safe**. Support info must suffice to verify facts without turning operations into an unauthorized data access path.

## 39. Managing Alerts as Versioned Configuration

Alerts must not be clicked together manually only to disappear or drift when admins switch teams. Each rule should record:

- Name and description of **detection goal**, SLI, or symptom.
- Query, thresholds, lookback, persistence, firing and resolved conditions.
- Severity, owner, primary/secondary on-call.
- Grouping, deduplication, inhibition, and silence policies.
- Runbook, dashboard, escalation, contact paths.
- Label scope and sensitive-data limits.
- Change history, reviewer, last test date.

### Prometheus-Style Rule Example

```yaml
groups:
  - name: example-orders-api
    rules:
      - alert: OrdersHigh5xxFraction
        expr: |
          (
            sum(rate(api_http_requests_total{
              service="orders-api",
              route="/v1/orders",
              status_class="5xx"
            }[10m]))
            /
            clamp_min(
              sum(rate(api_http_requests_total{
                service="orders-api",
                route="/v1/orders"
              }[10m])),
              1e-9
            )
          ) > 0.05
          and
          sum(increase(api_http_requests_total{
            service="orders-api",
            route="/v1/orders"
          }[10m])) > 500
        for: 5m
        labels:
          severity: page
          owner: api-oncall
        annotations:
          summary: Elevated Orders API 5xx fraction
          runbook: https://runbooks.example.test/orders-errors
          dashboard: https://observability.example.test/d/orders-api
```

This is an **illustrative example**, not a production-ready rule: verify labels, SLI population, sample traffic, missing-data behavior, quotas, rolling windows, and service-appropriate thresholds. If metrics cease existing, an expression returning no data can **fail to fire**; monitor telemetry pipeline health separately.

## 40. Testing Alerts with Simulated Incidents

| Scenario | Expected signal | What to verify |
|---|---|---|
| Sustained valid create-order 5xx spike | Availability/error-budget alert | Right rule fires, right team paged |
| Short self-healing 5xx blip | Does not falsely page per policy | Suppresses noise without hiding real outages |
| Latency rises from DB pool exhaustion | Latency/saturation | Dashboards/traces isolate bottleneck |
| Gateway wrongly returns 404 to all callers | Availability/4xx anomaly | Not missed by watching only 5xx |
| Global limiter wrongly returns 429 | Quota anomaly | Distinguished from single caller over quota |
| Valid client hits 401 misconfiguration | Auth anomaly or support ticket | Properly scoped, no user data exposed |
| PSP timeout after commit | Unknown-outcome + dependency | Runbook avoids creating new keys |
| Idempotency store race | Duplicate-effect alert | Relies on domain ledger, not HTTP counts |
| Webhook receiver stops ACKing | Queue oldest age/DLQ | No double effects on re-drive |
| Export worker crashes | Job completion SLI | HTTP 202 does not hide failed jobs |
| Audit outbox relay breaks | Audit backlog/integrity | Preserves completeness, escalates |
| Collector disconnects | Telemetry health alert | Missing data not mistaken for healthy service |
| Primary alert receiver fails | Escalation test | Secondary receives page |
| Silence expires on TTL | Auto-recheck or expiration | Never silences alerts indefinitely |

Test in safe/sandbox environments. **Never trigger double charges on real customers** to test alerts; use synthetic PSPs, test tenants, or fault injection with zero external effect.

### An Alert Is Ready Only When

```text
Detection: fires under simulated conditions
Routing: reaches right owner, primary and secondary
Payload: includes value, threshold, time, route, runbook, dashboard
Privacy: contains no tokens/PII/idempotency keys
Response: runbook leads to the right verification steps
Recovery: resolves cleanly past published thresholds
Noise: transients do not trigger unnecessary pages
```

## 41. Supporting Callers Reporting Only "It Errored Yesterday"

When no request ID is available:

1. Authenticate the reporter via the support portal and identify client/tenant.
2. Collect time window with timezone, route, version, SDK version, and error/status if known.
3. Use **metrics** to bracket widespread outage timing.
4. Filter **request logs** within authorized scope, avoiding uncontrolled system-wide searches.
5. Check representative traces if within retention and sampled.
6. With an operation reference, cross-check canonical state/audits.
7. Note confidence level and evidence limits; never assert an action did not occur solely because logs expired.

**Never ask callers to send Bearer tokens to reproduce errors.** Use appropriate sandbox credentials and never share another customer's data as support examples.

## 42. Contract/Versioning-Related Incidents

Some errors hit only older SDK or app versions:

- Strict decoders fail on a new enum value.
- API v1 mistakenly gets a v2 representation due to gateway routing.
- v1 cursors break when the server changes default sorting.
- `Content-Type` headers or error bodies change unannounced.
- Rate limits, max body sizes, or timeouts change at the gateway.
- Auth scopes or token audiences change, giving old clients `403/401`.
- POST switches from sync `201` to async `202` while old clients assume immediate completion.

Support bundles for these cases should capture:

| Field | Why needed |
|---|---|
| Requested API version | Which contract the client asked for |
| Resolved API version | Which contract the server served |
| SDK/client version | Strict decoder/retry behavior |
| `Accept` and `Content-Type` | Content negotiation |
| HTTP status + error code | Error-handling logic |
| Deployment/release window | Pinpoint change time |
| Client cohort (authorized) | Canary rollout |
| Request/trace reference | Correlation |

When remediating, honor **supported v1 semantics** rather than using v2's release as an excuse for breaking v1. At the same time, never roll back security patches just to restore unsafe behavior.

## 43. Retry Storms: Integration Errors Can Amplify Outages

Suppose a client retries 3 times, the gateway retries 2 times, and the service calls PSP 3 times. Under nested retries, one logical request can trigger up to:

```text
3 × 2 × 3 = 18 downstream attempts
```

Actual limits and timing depend on implementation. Alerts should watch:

- Retry attempts and retries-to-business-operation ratio.
- Upstream `429/503/504` and `Retry-After`.
- Queue wait, in-flight operations, saturation.
- PSP timeouts and `UNKNOWN` reconciliation backlogs.
- Idempotency replays/mismatches.
- Committed business effects, **never conflated with HTTP attempts**.

Mitigations typically involve **load shedding, concurrency caps, retry budgets, and jitter/backoff**, not infinite retries. Clearly instruct partners when they may retry with the same key vs. check status first.

## 44. Preventing False Alerts in Special Flows

| Flow | Trap | Fix |
|---|---|---|
| Bulk API returns HTTP 200 with failed items | 2xx treated as all succeeded | Item-level outcome metrics |
| POST creates async job returning 202 | "Job succeeded" counted early | Job completion SLI |
| Payment retry replays 201 | Double-counting creates/captures | Business commit metrics |
| Webhook redelivered | Counting attempts as new events | Logical event vs. delivery ID |
| Client legitimately rate-limited | Treating every 429 as an outage | Quota scope/caller-tier classification |
| 404 masking unauthorized resource | Treating every 404 as genuinely absent | Scoped internal auth decision |
| Audit relay lagging | Missing record = no action | Ledger/audit reconciliation |
| Traces sampled at 1% | Missing trace = request never arrived | Request logs/metrics/domain status |

**Metric dictionaries** must specify whether units are "attempt," "item," "job," "event occurrence," or "committed effect" so on-call responders do not misread dashboards.

## 45. Case Exercises

Suppose Orders API has `POST /v1/orders`, `GET /v1/orders`, export jobs, webhooks, and an external payment provider. Metrics, logs, sampled traces, and a durable audit outbox exist.

**Question 1.** An alert says only `"CPU >90% for 15 seconds"` with no customer impact. Is it good enough to page immediately?

**Question 2.** POST 5xx climbs from 0.1% to 8% over 10 minutes across multiple tenants. What should the alert payload contain?

**Question 3.** One client has 100 requests and a single 503 error. Does that automatically imply a SEV1 outage?

**Question 4.** Why are error-budget burn rates more helpful than counting raw 5xx?

**Question 5.** A payment capture commits twice while HTTP 2xx looks normal. Is an alert needed?

**Question 6.** A single partner receives 429s after exceeding its valid quota. Should the whole engineering team be paged?

**Question 7.** A broken router sends 404 to every caller. What happens if alerts watch only 5xx?

**Question 8.** An alert sends raw `Authorization` and `Idempotency-Key` to the pager. Is this safe?

**Question 9.** A partner reports a timeout without a request ID. How does support investigate?

**Question 10.** Why cannot `request_id` replace `operation_id`?

**Question 11.** A create-order operation is retried three times yet creates one order. How should HTTP attempt metrics and business effect metrics differ?

**Question 12.** The PSP times out after accepting a capture. Can we immediately tell the caller "payment failed, submit a new intent"?

**Question 13.** No `ORDER_CREATED` audit appears after a POST timeout. Does that prove no order was created?

**Question 14.** A webhook subscriber returns 5xx for 30 minutes and the DLQ grows. What should be monitored?

**Question 15.** A webhook delivers twice with the same event ID. What must the consumer do?

**Question 16.** An export job POST returns 202 in 20 ms; the job runs 40 minutes instead of the promised 5 minutes. Is the API healthy?

**Question 17.** `403` errors rise after fixing a cross-tenant authorization bug. Should we re-open the vulnerability to stop the alerts?

**Question 18.** A DB outage fires 60 pages across six services. How do we reduce noise?

**Question 19.** An admin silences all alerts for 30 days with no owner. What is the problem?

**Question 20.** 5xx errors vanish, yet hundreds of payment outcomes stay `UNKNOWN`. Is the incident finished?

**Question 21.** A partner attaches a screenshot containing a token. What should support do?

**Question 22.** A metric uses `order_id` as a label. What is the risk?

**Question 23.** Two instances have p95s of 100 ms and 500 ms. Is their 300 ms average the API-wide p95?

**Question 24.** Primary on-call fails to acknowledge an alert. What is needed?

**Question 25.** The metrics backend loses connectivity and error charts go blank. Can we conclude the service recovered?

**Question 26.** v2 changes POST from 201 to a 202 job, while existing alerts treat every 2xx as order completed. What is wrong?

### Answers and Explanations

1. **Insufficient.** CPU is a resource signal; alerts need customer impact, owner, runbook, SLI, and policy-defined urgency.
2. **Route/version/env, error fraction and request count, window, threshold, first observed, severity, owner, dashboard, runbook**, with zero secrets.
3. **Not by default.** Needs volume, duration, SLO, criticality, and blast radius.
4. **Links directly to budget burn rate over time**, though traffic gating is still needed to avoid paging on tiny samples.
5. **Yes; critical.** Business correctness alerts are independent of HTTP status.
6. **Not necessarily.** Usually handled via support/quota guidance; page only if a broken limiter impacts broad traffic.
7. **Incident missed.** Valid-request availability and contextual 4xx anomaly detection are required.
8. **No.** Redact secrets, use scoped references and role-restricted dashboards.
9. Authenticate client via support portal, collect time/route/status/version, then query metrics, logs, and domain state within permissions.
10. Request ID is a single HTTP attempt; operation ID is a **logical business intent** spanning multiple retries.
11. HTTP attempt count = 3, committed order count/audit = 1; replays must be distinguished.
12. **No.** `UNKNOWN` requires reconciliation, never blind submission of a new intent.
13. **No.** Audit lag/gaps, trace sampling, or log retention may apply; verify domain ledgers and audit pipelines.
14. Oldest pending age, delivery attempts/errors, retries/DLQ, subscription scope, retention.
15. Durable inbox/deduplication by logical event ID so only one business effect occurs.
16. **No.** HTTP admission is fast while the job completion SLI fails.
17. **No.** Keep security intact, classify alerts properly, and help clients fix valid permissions.
18. Controlled alert grouping/deduplication/inhibition and owner routing; never mask security/business correctness signals.
19. Silences without TTL/reviews hide real incidents; require reasons, owners, and expirations.
20. **Incomplete.** Availability recovered yet reconciliation obligations and risks remain.
21. Secure and handle the file per policy, consider revoking/rotating the token, and request a redacted bundle.
22. High cardinality, storage costs, and leaking resource IDs.
23. **No.** Percentiles must aggregate via compatible distributions/histograms, never by averaging percentiles.
24. Secondary escalation, timeouts, and on-call coordination rules.
25. **No.** Missing telemetry does not mean zero incidents; monitor collector/metrics backend health.
26. `202` means accepted only; a job completion/business effect SLI is needed.

## 46. Checklist Before Enabling API Alerts

- [ ] Every alert states **symptom, impact, owner, and action**.
- [ ] SLIs/SLOs specify population, good/bad events, window, boundary, and scope.
- [ ] Alerts cover availability, latency, saturation, error-budget burn, and correctness.
- [ ] Distinguishes caller 4xx, valid quota 429s, limiter bugs, and 5xx/timeouts.
- [ ] Alerts exist for double business effects and `UNKNOWN` outcomes where domain requires.
- [ ] Job completion, queue oldest age, webhook DLQ, and reconciliation backlogs monitored.
- [ ] Thresholds enforce minimum traffic, multi-window/hysteresis, or equivalent policies.
- [ ] Payloads state service, route/version, env, time, observed value, threshold, and dashboard.
- [ ] Clear owner, primary/secondary on-call, severity, runbook, and escalation.
- [ ] Grouping/dedup/inhibition/silence TTL prevent alert fatigue.
- [ ] Zero tokens, PII, raw request bodies, raw URLs, or idempotency keys in pagers.
- [ ] Request/trace/operation/event/delivery/audit IDs correlated properly with distinct meanings.
- [ ] Support bundles/portals authenticate tenants and minimize data.
- [ ] Runbooks block **retrying with new keys** when write outcomes are `UNKNOWN`.
- [ ] Runbooks exist for 429, 503/504, auth, webhooks, jobs, double effects, and data leaks.
- [ ] Alert rules/configs are versioned/owned and tested via fault injection.
- [ ] Tested dropped alerts, unacknowledged pages, collector outages, and silence policies.
- [ ] Incidents have verified update channels and avoid ungrounded ETAs.
- [ ] Recovery verification covers HTTP SLIs plus jobs, webhooks, and business reconciliation.
- [ ] Post-incident reviews include timelines, detection gaps, action owners, and tests.
- [ ] Retention, privacy, audit completeness, and access control enforced.

## 47. Checklist When Handling an Integration Support Ticket

- [ ] Authenticate the contact and client/tenant per support policy.
- [ ] Collect env, method, route template, API version, time window with timezone.
- [ ] Collect HTTP status, machine error code, and appropriate request/operation references.
- [ ] Never collect Bearer tokens, passwords, secrets, raw `Idempotency-Key`s, or unnecessary PII.
- [ ] Query request logs, sampled traces, metrics, and domain/audits within permissions.
- [ ] Distinguish a single HTTP attempt from a business outcome.
- [ ] On POST timeout: check idempotency/operation status and reconcile with PSP before retrying.
- [ ] On 429: distinguish quota vs. hard limit; guide `Retry-After`/backoff.
- [ ] On webhooks/jobs: check queues, statuses, TTLs, and replay idempotency.
- [ ] Never disclose existence of resources outside caller permissions.
- [ ] Record what is verified, what remains uncertain, and next steps.
- [ ] Escalate per severity/security policy; never grant permissions or issue refunds without authorization.
- [ ] Turn lessons learned into docs/SDK/alert/runbook improvements when needed.

**Conclusion:** Even systems rich in metrics and logs can respond slowly to outages if alerts lack impact context, accountable owners, or action guidance. Good API alerting must **reflect actual caller experience and business outcomes**, separate HTTP faults from side effects, and cut noise via SLIs/SLOs, grouping, and escalation. Support information must include **timestamps, route/version, machine codes, and correlation IDs** while excluding credentials and unauthorized data. Runbooks must tie together metrics, logs, traces, audits, and canonical operation state—especially for retries, idempotency, webhooks, async jobs, and `UNKNOWN` outcomes. Only when alerts are testable, support is evidence-backed, and incident communications are transparent can an API operate as **a reliable integration contract**.
