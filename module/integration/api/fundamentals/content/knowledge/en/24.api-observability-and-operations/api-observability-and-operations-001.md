# Distinguishing Logs, Metrics, Traces, and Audit Data

A partner calls `POST /v1/orders` to create an order. Afterward, they report: "I sent a request at 10:15, got a timeout error, and don't know whether the order was created." The operations team must answer several different questions:

- **Why** was the request slow, timed out, or returned `503`?
- **How many** requests failed in the last 5 minutes, and how high is p95 latency climbing?
- Which path did this request take across **the API gateway, Orders service, database, and Payment service**?
- **Who** requested order creation, what business action did the system accept and execute, and did it create a duplicate order or change state without authorization?

No single data type answers all of these well. **Logs**, **metrics**, **traces**, and **audit data (audit trail)** each record part of the truth, but differ in **purpose, format, collection cost, reliability, retention period, access permissions, and level of assurance**.

This lesson belongs to the **API Observability and Operations** chapter in the `INTEGRATION_API_FUNDAMENTALS` module. The module focuses on designing APIs as contracts between systems—from HTTP request-response, data, errors, and versioning to security, reliability, and performance. In that context, observability is not just for debugging: it helps **verify whether the API honors its contract and protects the caller's rights**.

> Convention: Endpoint names, records, retention policies, SLO thresholds, and metrics are **illustrative examples**. They are not universal requirements for every API or substitutes for an organization's security, audit, and legal policies.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **log – metric – distributed trace – audit record** by the questions each addresses.
2. Design **correlation** across HTTP requests, traces, spans, business operations, and audit events without mixing up identifiers.
3. Decide which data fields should appear in logs/traces/metrics and which fields **must not** be recorded.
4. Interpret **rate, latency percentiles, error rate, saturation**, and the limitations of aggregated metrics.
5. Understand trace propagation, sampling, span boundaries, and the trap that **HTTP timeout does not equal business failure**.
6. Design audit data with **actor, action, resource, tenant, outcome, timestamp, integrity**, and appropriate access control.
7. Properly measure a workflow involving **retries, idempotency, queues, asynchronous jobs, and webhooks**.
8. Organize incident lookup, instrumentation testing, retention, and deployment checklists.

## 2. The Four Data Types: Quick Comparison Table

| Type | Typical question | Unit | Strengths | Limitations |
|---|---|---|---|---|
| **Log** | "What error did the service record at this point in time?" | A technical or business event record | Rich contextual detail, aids debugging | High volume, lacks big picture if logs are scattered |
| **Metric** | "How are the 5xx rate and p95 latency trending?" | Measured/aggregated value over time | Dashboards, alerts, trends, SLOs | Loses per-request detail; cardinality must be controlled |
| **Trace** | "Which steps took time in this request?" | A trace composed of multiple spans | Connects flows across services, reveals critical path | Sampling and propagation gaps can leave traces incomplete |
| **Audit data** | "Who/what actor did what, under what permissions, with what result?" | Record of an accountable action | Accountability, investigation, reconciliation, access control | Requires strict completeness/integrity/governance, unlike debug logs |

**All of them may share timestamps, IDs, and overlapping fields**, but that does not make them the same layer of data. A line saying "order created" in a log **does not necessarily** meet audit trail criteria. A trace with 200 spans **does not by itself prove** that only a single payment occurred.

### Example: One Phenomenon, Four Perspectives

- Log: `payment provider returned timeout after 800ms`.
- Metric: `payment_dependency_timeout_total` increased by 120 over 10 minutes.
- Trace: span `POST /provider/capture` lasted 800 ms, accounting for most of the request.
- Audit: `actor=service-order, action=PAYMENT_CAPTURE_REQUESTED, operation=cap_81, outcome=PENDING_RECONCILIATION`.

**Logs provide details, metrics show trends, traces capture technical causality, and audit data establishes business action accountability.**

## 3. A Single Request Can Generate Data Across Multiple Layers

```mermaid
flowchart TD
    C["Partner client"] --> G["API gateway"]
    G --> O["Orders API"]
    O --> DB[("Orders database")]
    O --> P["Payment provider"]
    O --> Q["Outbox / event broker"]
    Q --> W["Webhook worker"]

    G -.-> L["Structured logs"]
    O -.-> L
    P -.-> L
    W -.-> L
    G -.-> M["Metrics / SLI"]
    O -.-> M
    P -.-> M
    G -.-> T["Distributed traces"]
    O -.-> T
    Q -.-> T
    O -.-> A["Durable audit records"]
    DB -.-> A
```

This diagram is conceptual. In actual implementation, writing audit records may occur **within the same transaction as the business change**, or go through an appropriate outbox/event ledger; one should not treat an arrow to an audit store as an unreliable network call and still claim integrity is guaranteed.

### Difference Between Request and Operation

An **HTTP attempt** can be retried, but the same **business operation** may only produce one effect under the idempotency contract. Therefore:

- One operation may appear across **multiple request logs**.
- One operation may be associated with **multiple trace IDs** due to retries or queues.
- Metrics counting **attempts** can be larger than metrics counting **successful business effects**.
- Audit records must reflect the **exact number of business actions**, not add another entry merely because of an HTTP retry.

## 4. What Is a Log?

A **log** is a record of an observable event or state while software is running. Logs are suited to answering concrete questions: *which service received the request, which branch did processing follow, what error was returned, and what anomalies occurred?*

A log can be free-form text:

```text
2026-11-27T10:15:03Z ERROR order creation failed
```

However, in a multi-service API system, **structured logging** is far more useful:

```json
{
  "timestamp":"2026-11-27T10:15:03.321Z",
  "severity":"ERROR",
  "service":"orders-api",
  "environment":"production",
  "event":"payment_dependency_timeout",
  "http":{"method":"POST","route":"/v1/orders","status_code":504},
  "trace_id":"4f3c10ea27b14288bba9610fea0930df",
  "span_id":"2cf6a5d3a947b812",
  "request_id":"req_7e82",
  "operation_id":"create_order_op_81",
  "error":{"code":"PAYMENT_UPSTREAM_TIMEOUT","retryable":false},
  "duration_ms":842
}
```

This is an illustrative record. `retryable:false` here does not mean the operation definitely failed; it can mean **do not automatically retry as a new command while the payment status is uncertain**.

### Advantages of Structured Logs

- Machines can filter by `service`, `event`, `trace_id`, `error.code`.
- Avoids having to parse Vietnamese/English messages to drive alerts.
- Easy to correlate logs with traces and requests.
- Supports schema definition, validation, and field-level redaction.
- Distinguishes HTTP route patterns from concrete URIs.

**Do not put all context into a single free-form `message` string**, especially when errors need to be analyzed by code.

## 5. API Log Fields to Publish Internally

| Field | Purpose | Notes |
|---|---|---|
| `timestamp` | Time the event was observed | RFC 3339 + timezone; clock synchronization |
| `severity` | DEBUG/INFO/WARN/ERROR… | Consistent definitions |
| `service.name` | Emission source | Do not rely solely on ephemeral instance names |
| `deployment.environment` | Production/staging | Distinguish environment errors |
| `event.name` | Stable event type | Better than parsing messages |
| `http.request.method` | Method | Avoid logging request body |
| `http.route` | Route template such as `/orders/{id}` | Do not use paths containing PII as metric labels |
| `http.response.status_code` | HTTP outcome | Not automatically synonymous with business outcome |
| `duration_ms` | Processing time | Clearly document measured boundary |
| `trace_id` / `span_id` | Distributed correlation | Not authentication data |
| `request_id` | Track a single HTTP attempt | Client-supplied headers may be untrusted |
| `operation_id` | Track business intent | Do not use as a public auth token |
| `error.code` | Stable error category | Do not log stack traces that leak secrets |
| `tenant_scope` | Operational isolation | Hash/alias/pseudonymization per policy |

OpenTelemetry field naming conventions or internal conventions can be used; what matters is **consistent semantics and having a schema version**. Accurate field names alone do not turn logs into a trustworthy audit data source.

## 6. Log Levels and Avoiding "Log Everything"

Common levels:

- **DEBUG:** processing branch details, enabled only within limits and with data controls.
- **INFO:** expected operational events such as service startup, request summaries.
- **WARN:** retries, degraded dependencies, handled anomalous input.
- **ERROR:** an operation did not complete along the published technical path.
- **FATAL/CRITICAL:** an unrecoverable condition preventing continued service, depending on convention.

Do not generate an ERROR log for every routine client `404`; this creates noise and cost. Conversely, a `200` containing **per-item business errors** in a batch may require business alerting even with zero 5xx responses.

### Volume and Granularity

If a system handles 50,000 requests/minute, logging full headers/bodies for every request is both expensive and dangerous. Strategies:

- Summary logs per request with **route, status, duration, trace ID**.
- Detailed contextual logs on errors while **redacting secrets/PII**.
- Sampling or lowering log levels on high-volume paths.
- Dynamic log levels with TTL, auditing who changed the configuration.
- Controlled size limits/truncation without breaking JSON.
- Separating sensitive log streams and read permissions.

**Debug logs may be sampled or deleted according to retention. Therefore, do not use debug logs as mandatory audit evidence.**

## 7. Event Logs and Audit Logs Are Not Synonymous

A log line:

```json
{"event":"order_cancelled","orderId":"ord_2048"}
```

may be fine for debugging, but is **insufficient** to answer who cancelled the order, why it was permitted, what the before/after states were, whether the transaction committed, or whether the event was duplicated or missed.

An audit record needs at minimum:

- **Actor:** authenticated user/service, plus acting-on-behalf-of if applicable.
- **Action:** clearly named business action or permission change.
- **Target:** resource type and ID.
- **Scope:** tenant/organization, administrative scope.
- **Outcome:** attempted/denied/committed/failed/unknown per policy.
- **Time:** business-meaningful time and recording time.
- **Correlation:** request/operation/trace ID.
- **Integrity and governance:** storage method, tamper resistance, retention, access, and reconciliation.

**An audit trail must be designed separately as a trustworthy capability**, not merely by enabling INFO-level logging on POST methods.

## 8. What Is a Metric?

A **metric** is an aggregated numerical measurement used to track **rate, latency, errors, load, and saturation over time**.

Example metric lines illustrated in Prometheus exposition format:

```text
# HELP api_http_requests_total Number of HTTP requests observed.
# TYPE api_http_requests_total counter
api_http_requests_total{service="orders-api",route="/v1/orders",method="POST",status_class="2xx"} 213457
api_http_requests_total{service="orders-api",route="/v1/orders",method="POST",status_class="5xx"} 287

# HELP api_inflight_requests Current in-flight requests.
# TYPE api_inflight_requests gauge
api_inflight_requests{service="orders-api"} 18
```

This is an example representation of metric series, not a recommendation to use these exact names/labels; a monitoring system may use another format.

### Commonly Used Metric Types

| Type | Meaning | Examples |
|---|---|---|
| **Counter** | Monotonically increasing total (may reset on process restart) | Requests, retries, errors |
| **Gauge** | Point-in-time value that can go up or down | Queue depth, in-flight operations |
| **Histogram** | Distribution of measurements across buckets | Latency, response bytes, DB query time |
| **Summary/quantile aggregate** | Statistics over a sample set as defined by the exporter | Latency quantiles, system-dependent |

**Do not add raw counter values directly across resets** to compute request rates. Use the observability system's rate/increase functions over an appropriate time window.

## 9. Metric Labels: Few and Stable

Relatively safe dimensions for aggregation:

```text
service=orders-api
environment=production
http.route=/v1/orders/{orderId}
http.method=GET
http.status_class=5xx
api.version=v1
client.tier=standard
```

Dangerous dimensions if used as metric labels:

```text
order_id=ord_2048
request_id=req_7e82
trace_id=4f3c...
idempotency_key=...
user_email=...
raw_url=/orders/ord_2048?token=...
```

Reason: every new value creates another **time series**; high cardinality consumes memory, storage, and query resources. In addition, there is the risk of exposing customer data.

### Cardinality Is Multiplicative

If a metric uses 10 routes, 5 HTTP methods, 6 status groups, and 3 environments, the theoretical number of combinations reaches:

```text
10 × 5 × 6 × 3 = 900 series
```

Adding a unique `request_id` per request can push the series count into the millions. **Do not sacrifice the safety and stability of the metric store just to look up individual requests by label.** Use logs/traces with correlation IDs for that goal.

## 10. From Metrics to SLI, SLO, and Alerts

An **SLI** is an indicator showing the observed service level, and an **SLO** is a target for an SLI over a specific window and set of conditions. For example:

- Availability SLI: fraction of valid requests served successfully as defined.
- Latency SLI: fraction of requests completing under 300 ms, or p95 by workload.
- Correctness SLI: fraction of operations without double effects or incorrect state.
- Freshness SLI: synchronization delay of read models/queues.
- Saturation: in-flight work count, queue lag, DB pool utilization.

### Definition Example

```text
Service: Orders API
Workload: GET /v1/orders/{id}, authenticated clients
Good event: valid request returns correct contract result
            within <= 300ms
Window: rolling 28 days
Objective (example): >= 99.5% good events
```

The target is illustrative only. Counting all client-input `4xx` errors as server downtime can make an availability SLI misleading. However, **not all 4xx can be ignored**: `429` when an API sets quotas too low or auth failures due to a server bug can impact user experience and require a separate SLI.

**Metrics indicate magnitude and trends**, but a falling 5xx metric does not prove every operation executed correctly: an incorrect business effect can occur behind an HTTP 200.

## 11. Histograms and Percentiles: Do Not Measure Only Averages

Two systems with the same 100 ms average latency can deliver very different experiences:

- A: nearly every request takes 100 ms.
- B: most take 20 ms, a few time out at 2 seconds.

Users of B see the application occasionally hang; the average hides it. Therefore, measure **p50, p95, p99**, histograms, and error rates.

### Important Mathematical Caveats

- Percentiles derived from histograms depend on bucket resolution.
- **Do not take the arithmetic mean of per-instance p95s to obtain system-wide p95.** Aggregating requires compatible distributions/histograms.
- p99 with very few samples is noisy; sufficient sample size and an appropriate time window are needed.
- Endpoints with different workloads should not all be lumped into a single p95 that loses signal.
- `client-observed latency` may include network/gateway/SDK retries, while `server duration` measures a different boundary.

For example, **API server latency is 80 ms**, yet the client has to retry twice and total time is 2 seconds. Both measurements are useful, but they answer different questions.

## 12. What Is a Trace?

A **distributed trace** describes a related chain of processing across multiple services and processes. It typically consists of **spans**, each describing an activity with:

- `trace_id`: identifier of the trace.
- `span_id`: identifier of a span.
- Parent/links to express relationships.
- Start/end timestamps, duration, status, attributes.
- Events attached to the span (when appropriate).

Example of one request:

```text
Trace 4f3c10ea27b14288bba9610fea0930df
  Gateway SERVER span                      1,050 ms
    Orders API SERVER span                    970 ms
      Validate & authorize                     12 ms
      DB query                                 28 ms
      Payment provider CLIENT span            820 ms
      DB transaction                           45 ms
      Outbox publish                           10 ms
```

Spans can overlap, so **do not sum the durations of all spans to deduce total latency**. Use the critical path and parent-child relationships.

### What Do Traces Answer Well?

- Which service is the bottleneck?
- Is slowness in the DB, network, payment provider, or queue?
- How many downstream calls does one request generate?
- Do retries at the gateway/SDK create multiple attempts?
- Which processing branches occur when `503` rises?
- What is the difference between a normal request and a slow request?

**Traces do not replace audits**: sampling can drop traces, attributes undergo redaction, and retention may be short.

## 13. Trace Context: Identification and HTTP Propagation

A common mechanism is W3C Trace Context using `traceparent`:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
traceparent: 00-4f3c10ea27b14288bba9610fea0930df-2cf6a5d3a947b812-01

{"cartId":"cart_71"}
```

In `traceparent`, the illustrated components contain version, trace ID, parent span ID, and flags. **Never treat `traceparent` as a credential or proof that the caller has permissions.**

When Orders API calls the Payments service, it can create a child span and propagate context onward. Each hop needs proper propagation/instrumentation; otherwise the trace stops at the gateway.

### Trust Boundary

Trace headers sent by untrusted clients can cause:

- Trace ID collisions or poisoning if unvalidated.
- Abuse via oversized trace baggage/attributes.
- Metadata leakage if externally supplied baggage is accepted verbatim.
- Sampling manipulation if client flags are trusted blindly.

At ingress, **validate, limit, and sanitize trace context**, enforce sampling policy server-side, and never rely on a trace ID to authorize or determine ownership.

## 14. Request ID, Trace ID, Operation ID, and Event ID Are Different

| ID | Scope | Scenario |
|---|---|---|
| `request_id` | One HTTP request/attempt | Retries generate a new request ID |
| `trace_id` | One instrumented execution flow | Connects spans within a trace; retries may have different traces |
| `span_id` | One unit of work | HTTP server span, DB query span |
| `operation_id` | One logical business operation | Retries of the same intent keep operation identity |
| `idempotency_key` | Key preventing reprocessing of identical request semantics | Not by itself a system-wide operation ID |
| `event_id` | One business event occurrence | Webhook retries keep the same event ID |
| `delivery_id` | One delivery/attempt | May differ per webhook send |
| `audit_event_id` | One unique audit record | Used for lookup/reconciliation per policy |

**Do not use a single ID for everything** just for simple correlation. Each ID has its own lifecycle and trust level. Links between IDs can be stored as attributes for multi-step investigation.

### Example: Three Attempts for One Operation

```text
logical create-order operation: op_81
  attempt 1: req_A, trace_X -> timeout
  attempt 2: req_B, trace_Y -> replay in-progress
  attempt 3: req_C, trace_Z -> replay committed order

Business order created: 1
HTTP attempts: 3
Audit record for committed creation: 1 (per policy)
```

In practice, there may be audit records for **rejected/accepted request actions** in addition to a commit record, but **do not count each retry as a separate successful order creation**.

## 15. Trace Sampling and Observation Limits

Capturing a trace on every request is expensive. Approaches:

- **Head sampling:** decides early when the request starts.
- **Tail sampling:** retains traces based on information collected at the end of the flow (requires buffering/coordination).
- **Rule-based sampling:** retains higher rates for errors or critical operations.
- **Adaptive sampling:** adjusts based on traffic/resource budgets.

Core point: **a trace being sampled out does not mean the request never happened**.

### An Investigation Trap

If 1% of traces are stored and you look for a trace for a customer's request and find none, you cannot conclude the client did not call the API. Check request logs/metrics/audit according to appropriate scope and retention.

Tail sampling can also lose data if a collector crashes or buffers fill up. Therefore, **do not use trace sampling as a storage mechanism for mandatory audit evidence**.

## 16. Audit Data Differs in Purpose and Level of Commitment

An **audit trail** serves accountability: **which actor, in which role/permission, acted on which resource, what action was taken, when, with what outcome, and whether the record is trustworthy during an investigation**.

It can be used for:

- Investigating changes to permissions, configuration, or sensitive data.
- Tracing who approved an order, refund, or transaction cancellation.
- Reconciling business events against a ledger/outbox.
- Detecting unauthorized operations.
- Providing internal/partner evidence per agreements and applicable laws.
- Verifying emergency/break-glass operations.

**Audit requirements vary by industry and specific regulations.** One cannot assume "every API must retain audits for 7 years"; retention, viewing permissions, immutability, and evidentiary requirements must follow the organization's applicable laws and policies.

## 17. What Does a Good Audit Record Look Like?

Order cancellation example:

```json
{
  "auditEventId":"aud_5901",
  "eventType":"ORDER_STATUS_CHANGED",
  "recordedAt":"2026-11-27T10:15:04.115Z",
  "occurredAt":"2026-11-27T10:15:04.082Z",
  "actor":{
    "type":"USER",
    "subjectRef":"user-pseudonym-82",
    "actingOnBehalfOf":null
  },
  "action":"orders.cancel",
  "target":{
    "type":"order",
    "resourceRef":"ord_2048",
    "tenantRef":"tenant-alias-A"
  },
  "authorization":{
    "decision":"ALLOW",
    "policyVersion":"policy-17"
  },
  "outcome":"COMMITTED",
  "change":{
    "before":{"status":"confirmed","revision":18},
    "after":{"status":"cancelled","revision":19}
  },
  "correlation":{
    "operationId":"cancel-op-29",
    "requestId":"req_7e82",
    "traceId":"4f3c10ea27b14288bba9610fea0930df"
  }
}
```

This is an **illustrative schema** only. Organizations should consider **not storing full before/after payloads** if they contain PII, passwords, tokens, or restricted data. Instead, **field names, redacted diffs, hashes, references, and actor pseudonyms** can be stored according to audit objectives.

### Timestamps in Audit

- `occurredAt`: when the action took business/commit effect (per contract).
- `recordedAt`: when the system wrote the record into the audit store.
- `receivedAt`: if needed, when the request/event arrived.
- `publishedAt`: if audit events are emitted over a post-commit channel.

These timestamps are not identical and can diverge during queuing or backfills. If an investigation requires strict ordering, timestamps alone may not suffice: appropriate **sequence/version/transaction IDs** are needed.

## 18. Audit: "Attempted" Differs from "Committed"

A request can transition through states:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> DENIED: authorization failed
    RECEIVED --> ACCEPTED: allowed
    ACCEPTED --> COMMITTED: business transaction commit
    ACCEPTED --> FAILED: known failure
    ACCEPTED --> UNKNOWN: external outcome uncertain
    UNKNOWN --> RECONCILED_SUCCESS
    UNKNOWN --> RECONCILED_FAILURE
```

**Do not record an "ORDER_CANCELLED" audit event just because the server began processing** if the transaction later rolls back. You can record **ORDER_CANCEL_REQUESTED**, then **ORDER_CANCEL_COMMITTED** after commit, or design explicit outcome records.

Similarly, when a payment provider times out after accepting a request, the audit record should reflect `UNKNOWN`/`PENDING_RECONCILIATION` rather than declaring "failed" or "paid" without evidence.

### Should Denied Requests Be Audited?

Depending on policy. Sensitive actions such as permission changes, reading restricted data, admin logins, and break-glass actions may require storing **DENIED** events, while avoiding storing raw payloads/PII. Auditing denied attempts and auditing committed changes **have different goals and durability requirements**; define them separately.

## 19. Why Audits Often Need to Be Tied to Transactions

Consider the code:

```typescript
await database.updateOrderStatus(orderId, "cancelled");
await auditService.write("ORDER_CANCELLED");
```

If the application crashes after the first statement, **the order is cancelled without an audit record**. If the order is reversed, "cancelled" could be recorded and then the transaction fails.

For changes requiring complete auditing, **business state + audit/outbox record can be written within the same database transaction**:

```sql
BEGIN;

UPDATE orders
SET status = 'cancelled',
    revision = revision + 1
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND status = 'confirmed'
  AND revision = :expected_revision;

-- Check affected rows and permissions before committing.
INSERT INTO audit_outbox (
  event_id, tenant_id, operation_id, event_type, payload
) VALUES (
  :audit_event_id,
  :verified_tenant_id,
  :operation_id,
  'ORDER_STATUS_CHANGED',
  :redacted_audit_payload
);

COMMIT;
```

This is **sketch SQL**, omitting constraints, affected-row checks, schema, transaction isolation, and the outbox relay process. Key principle: **if the operation commits, the record needed to reconstruct the audit must also commit**, within the same feasible consistency boundary.

Afterward, a relay can send the audit outbox to the audit store using **at-least-once delivery + deduplication by `auditEventId`**. If the relay retries, it must not turn one business change into two audit events meaning "cancelled twice."

## 20. Audit Integrity Is More Than "Disabling Edits in the UI"

For audits to have value, consider:

- **Append-oriented/immutable storage policy**: restrict direct updates/deletes.
- **Least privilege**: the API runtime only has write permissions, not delete/modify history permissions.
- **Independent administration**: separate application operators from audit reviewers when needed.
- **Integrity controls**: checksums/signatures/hash chains/WORM according to risk.
- **Durability and backups**: prevent data loss when storage fails.
- **Completeness and reconciliation**: detect missing records relative to business transactions/ledgers.
- **Retention/disposal**: retain and delete per policy; do not treat immutability as indefinite retention.
- **Access audit**: who reads/exports audit data may itself need auditing.

### Hash Chains: Useful, Not Magic

One design:

```text
recordHash_i = SHA-256(
  canonicalRecord_i || recordHash_(i-1)
)
```

Signatures/hash chains help **detect chain tampering** if there is a **trusted anchor/evidence stored outside the attacker's reach**. If an attacker has permission to rewrite all records and recompute every hash without an external anchor, a bare chain **does not guarantee tamper resistance**.

Key management, trusted timestamps, or external attestation are needed when risk requires it; only claim the level of integrity that has actually been designed and tested.

## 21. Audit Trail, Event Sourcing, and CDC Are Not the Same Thing

| Concept | Primary goal | Notes |
|---|---|---|
| **Audit trail** | Accountability for who did what and the result | Actor/context/permissions/outcome may be mandatory |
| **Domain events** | Communicate business events to consumers | May lack actor/auth context |
| **Event sourcing** | Store state transitions as the source of truth | Does not automatically satisfy all audit requirements |
| **CDC** | Capture data store changes | May not know who acted or business intent |
| **Access logs** | Record access requests | Does not prove state committed |
| **Security logs** | Find signs of attack/anomalous permissions | May be separate from legal/compliance audits |

Infrastructure can be shared, but **do not equate semantics**. A CDC row for `orders.status` does not say who approved cancelling the order. A domain event `order.cancelled` may also lack sufficient evidence regarding the actor, authorization policy, and idempotency outcome.

**Better approach: define audit obligations first, then choose data sources that satisfy them.**

## 22. Putting the Four Data Types Together on a Business Transaction

Suppose a client sends:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-order-81
traceparent: 00-4f3c10ea27b14288bba9610fea0930df-2cf6a5d3a947b812-01

{"cartId":"cart_71"}
```

A successful request can produce data across sources:

| Source | Example record | Meaning |
|---|---|---|
| Log | `order_create_started`, `order_create_finished` with `request_id` | Which branches the handler executed |
| Metric | `api_http_requests_total{route="/v1/orders",status_class="2xx"} += 1` | One HTTP attempt ended in 2xx |
| Trace | Spans for gateway, authorization, DB transaction, outbox | Where latency came from |
| Audit | `ORDER_CREATED` for `op_81`, outcome `COMMITTED` | One actual order creation action |
| Business metric | `orders_created_total += 1` | One business effect recorded |

If the 201 response is lost and the client retries:

- **Request metrics** may count an additional attempt.
- **Logs/traces** may have a new request ID and trace ID.
- **Audit `ORDER_CREATED`** should not appear twice as if two orders were created.
- **Business metrics** should not increment a second time if the request is replayed.
- It must be clear whether the post-retry response replays the old record or returns status per contract.

### Lesson on Counting

"HTTP 201 count" is the number of 201 responses returned, **not necessarily** the number of new orders. When idempotency replay returns 201 again, the same order can contribute to multiple HTTP responses. To measure orders actually created, use **events/ledgers/domain state** as the authoritative source with proper deduplication.

## 23. One Problem: Which Source for Which Question?

| Investigation question | Primary source | Supplementary source |
|---|---|---|
| "When did p99 latency start increasing?" | Metric histogram | Trace samples, deploy logs |
| "Which services did request `req_7e82` pass through?" | Trace by trace ID | Logs by request/correlation |
| "Why did the payment provider return a timeout?" | Span latency + structured logs | Dependency metrics |
| "How many retries occurred?" | Attempt/retry metrics | Logs/traces |
| "When was an order cancelled and by whom?" | Durable audit | Domain DB, request logs |
| "Did anyone try to modify a cross-tenant resource?" | Security/audit denied records per policy | Authorization logs/metrics |
| "Was the order actually cancelled?" | Canonical domain state + committed audit | Outbox events |
| "Was a webhook delivered multiple times?" | Delivery logs/metrics | Event ID + audit of effects |
| "Why did the client receive 429?" | Quota metrics + response log | Gateway trace, tenant budget |
| "Is there proof that 100% of payments were audited?" | Reconciliation between ledger and audit | Audit delivery metrics |
| "Did an actor view private data?" | Access audit per policy | API access logs, authorization decisions |
| "How many customers did an error affect?" | Aggregated metrics + scope-safe metadata | Authorized incident reports |

**Do not use the wrong signal for the right question:** a 2xx chart does not prove 100% of money captures are correct, and an audit record does not show whether a service's p99 is rising.

## 24. Data Safety: What Should Not Be Written to Telemetry?

Observability can become a leak channel if developers log raw requests/responses.

Items generally to avoid logging verbatim:

- `Authorization` bearer tokens, API keys, cookies, session IDs, CSRF tokens.
- Passwords, OTPs, reset tokens, private keys, webhook signing secrets.
- Full payment card/bank details and unnecessary identifying data.
- Addresses, emails, phone numbers, health records, and private data when not needed for operational goals.
- `Idempotency-Key` if it contains business identifiers or sensitive caller-generated data.
- Raw request/response bodies in validation errors of private resources.
- Full URIs containing sensitive query parameters such as `?access_token=...`.
- Raw stack traces exposing internal paths, SQL parameters, or secrets.

**No fixed list is valid for every system.** Whether data may be logged depends on data classification, purpose, consent, and applicable laws/policies.

### Data Minimization Practices

1. Use an **allowlist of fields** to log rather than only blocklisting a few keywords.
2. Replace sensitive resource IDs with **pseudonyms/opaque references** if sufficient.
3. Bound content length and apply redaction before leaving the service.
4. Separate sensitive logs from logs used on broad dashboards.
5. Configure sampling/retention based on need and sensitivity.
6. Test parser/exception middleware errors because they often log raw bodies.
7. Do not grant access to logs/traces/audits to all developers by default.
8. Have mechanisms to detect secrets in the telemetry pipeline.

**Hashing does not automatically render PII harmless**: emails/phones have small value spaces susceptible to dictionary attacks. Evaluate pseudonymization, salts/HMAC, and proper access controls.

## 25. Access Permissions and Retention Differ by Source

An illustrative policy:

| Source | Example retention | Who can view | Purpose |
|---|---|---|---|
| High-volume DEBUG logs | Hours to days | Authorized on-call SRE/dev | Temporary debugging |
| Structured application logs | 14–30 days | Scoped SRE/security | Operational investigation |
| Aggregated metrics | 30–90 days detailed; longer aggregated | Ops, restricted dashboards | Trends/SLOs |
| Sampled traces | 3–14 days | On-call/troubleshooting | Root cause, latency |
| Sensitive audit records | Per legal/policy per category | Compliance/security, designated reviewers | Accountability, reconciliation |
| Audit access logs | Per separate policy | Security/compliance | Who viewed/exported audit records |

**Retention periods are examples only**, not universal recommendations. Audits may require longer retention or earlier deletion depending on purpose/regulations. Conversely, logs containing PII should not be retained indefinitely just for debugging convenience.

### Data Lifecycle

Data must be managed during:

- Ingestion/recording.
- Normalization/sanitization.
- Transit between agents/collectors.
- Storage, indexing, and querying.
- Export to partners, support tools, incident reports.
- Backup, archival, and deletion per retention.
- Exercising access/correction/erasure rights under applicable regulations.

**Observability and audits must not create a shadow copy of sensitive data outside privacy governance.**

## 26. OpenTelemetry Standardizes Telemetry Pipelines, Not Business Semantics

OpenTelemetry is an ecosystem of APIs/SDKs/instrumentation/collectors and conventions for collecting **traces, metrics, and logs**. A conceptual architecture:

```mermaid
flowchart LR
  A["Gateway/Orders/Payments<br/>instrumented services"] --> B["OTel SDK/exporters"]
  B --> C["Collector<br/>batch/redact/filter/route"]
  C --> D["Trace backend"]
  C --> E["Metric backend"]
  C --> F["Log backend"]
  G["Domain transaction"] --> H["Durable audit outbox/store"]
  H --> I["Audit query/control plane"]
```

Collectors can receive, transform, filter, and route data. They **do not automatically solve**:

- Defining `ORDER_CREATED`/`PAYMENT_CAPTURED`.
- Tenant authorization for audit events.
- Audit completeness when a service crashes.
- Idempotency of business effects.
- Retention under legal obligations.
- Deciding the product's "good event" SLI.
- Checking PII across every attribute.

**Instrumentation SDKs are not audit schema design.** Context/formats can be reused, but durability and access permissions must be defined independently.

## 27. Latency Measurement Steps: Choosing the Right Measurement Boundary

An HTTP request can involve:

```text
Client sends request
  -> network + TLS
  -> gateway queue
  -> gateway auth/routing
  -> service handler
  -> DB/PSP dependencies
  -> serialization
  -> gateway response
  -> network to client
Client receives response
```

If `http_server_duration` only measures from handler entry to response, it may exclude gateway queuing and network time. When a client says "it took 5 seconds," server metrics might say "50 ms."

Explaining this requires:

- **Client-observed latency** (including network, retries, parsing if measured).
- **Gateway end-to-end** latency at a defined boundary.
- **Service server span**.
- **Dependency spans**/metrics.
- **Queue wait time** and time in worker.
- **Async job completion time** independent of the time to receive 202.

**Do not add overlapping durations** and do not equate time-to-first-byte with job completion time.

## 28. Span Attributes, Events, and Errors

An example span:

```json
{
  "trace_id":"4f3c10ea27b14288bba9610fea0930df",
  "span_id":"2cf6a5d3a947b812",
  "name":"POST /v1/orders",
  "kind":"SERVER",
  "start_time":"2026-11-27T10:15:03.000Z",
  "end_time":"2026-11-27T10:15:03.940Z",
  "attributes":{
    "http.request.method":"POST",
    "http.route":"/v1/orders",
    "http.response.status_code":202,
    "service.name":"orders-api",
    "api.version":"v1"
  },
  "events":[
    {"name":"idempotency_claim_acquired"},
    {"name":"payment_dependency_timeout"}
  ]
}
```

This is a **conceptual illustration**, not standard OTLP wire format. A span can hold events, status, and links depending on the tracing system; protect attributes from sensitive data and high cardinality.

### How Should Errors Be Represented?

- An HTTP server span can be marked error when a request fails according to the semantic convention in use.
- A client `4xx` is not automatically a server error; instrumentation needs rules.
- A dependency span timeout may error while the root HTTP response is still `202 Accepted`.
- A batch returning `200` may contain per-item errors requiring separate metrics/business outcomes.
- When traces are sampled, **critical metrics/logs must still support operations**.

**Do not infer "span status OK = business committed"** when an API accepts an asynchronous job or merely acknowledges a command.

## 29. Async Jobs: A Single HTTP Trace Does Not Cover the Full Lifecycle

`POST /v1/export-jobs` may return `202` in 20 ms, while the job runs for several minutes.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant Q as Queue
  participant W as Worker
  participant S as Storage
  C->>A: POST export job
  A->>S: Commit job + outbox
  A-->>C: 202 + jobId
  A->>Q: Publish job event
  Q->>W: Deliver work
  W->>S: Update job progress/result
  C->>A: GET job status
  A-->>C: completed / result link
```

Observations that need to be separated:

| Source | What to measure |
|---|---|
| HTTP metric | Job intake requests, status 202, admission duration |
| Queue metric | Backlog, oldest message age, retries/DLQ |
| Worker metric | Jobs running, completed, failed, processing duration |
| Trace | Admission trace, worker trace linked via context/links |
| Log | Job started, step failed, artifact upload errors |
| Audit | Who created/cancelled/downloaded the job, who performed sensitive actions |
| Domain status | `jobId`, progress, final outcome, retention |

**Do not keep a single trace open for hours just to depict a long-running job**; separate traces/spans and span links/correlation IDs can be used. Specific trace structure depends on sampling and instrumentation.

## 30. Queues, Outbox, and Correlation Across Async Boundaries

A queue message should carry **business identifiers** and, when safe, propagation context:

```json
{
  "messageId":"msg_71",
  "eventId":"evt_71",
  "operationId":"create-order-op-81",
  "resourceId":"ord_2048",
  "eventType":"order.created",
  "occurredAt":"2026-11-27T10:15:03.920Z",
  "traceContext":{
    "traceparent":"00-4f3c10ea27b14288bba9610fea0930df-2cf6a5d3a947b812-01"
  }
}
```

This record is illustrative only; sensitive tokens/PII should not be placed on a queue solely for tracing.

### One Event, Multiple Deliveries

```text
Logical event: evt_71
  delivery attempt 1: del_A, trace_T1 -> timeout
  delivery attempt 2: del_B, trace_T2 -> 200 ACK
  delivery attempt 3: (unnecessary once ACKed)
```

- **Delivery metrics** may count 2 attempts.
- **Business event count** counts one event occurrence.
- **Consumer audit** should reflect one business effect once deduplicated.
- **Logs/traces** may have two deliveries with different contexts.
- Use event ID for inbox deduplication; delivery ID for debugging each attempt.

If a webhook consumer returns ACK before committing to its inbox and then crashes, an effect can be lost; if it commits and the ACK is lost, the provider retries and redelivers. **At-least-once delivery requires consumer idempotency.**

## 31. Retries, Idempotency, and Which Metrics to Count

Suppose:

```text
Attempt 1: req_A -> timeout, order committed
Attempt 2: req_B -> replay stored result 201
Attempt 3: req_C -> unnecessary
```

Useful counters:

| Counter | Correct value in example | Notes |
|---|---:|---|
| HTTP attempts | 2 | Includes retries |
| Client retries | 1 | Need to know retry owner |
| Idempotency replay | 1 | Server did not create a new effect |
| Orders created | 1 | Derived from business commit |
| Committed create audit | 1 | Do not count replay as a new creation |
| Timeout responses | Depends on measurement point | Client timeout does not necessarily mean server sent 504 |
| Distinct traces | May be 1 or 2 | Do not use trace count as a request metric |

If an implementation increments `orders_created_total` **in the HTTP handler before commit**, it can count rolled-back operations. Business metrics need a **post-commit recording point** or use a ledger/outbox to emit properly deduplicated counters.

### A Caveat About Metrics and Restarts

Counters can be re-emitted or misread if a service restarts or an exporter retries. For **accurate financial reconciliation**, do not rely solely on metric counters; use the domain ledger/audit/transaction records as the trustworthy data source.

## 32. HTTP Status Codes and Business Outcomes Need Two Perspectives

A response can have `HTTP 200` yet contain:

```json
{
  "results":[
    {"requestId":"a","outcome":"SUCCEEDED","status":200},
    {"requestId":"b","outcome":"FAILED","status":409},
    {"requestId":"c","outcome":"UNKNOWN","status":202}
  ]
}
```

This is an **illustrative batch JSON contract**, not an actual HTTP status per sub-request.

Metric `http.server.requests{status=200}` only says the batch envelope succeeded at the HTTP level. To know business quality, you also need:

```text
batch_items_succeeded_total
batch_items_failed_total
batch_items_unknown_total
batch_partial_result_total
```

Audit `ORDER_CANCELLED` should only be written for items that truly committed. If an `UNKNOWN` item is a refund sent to a PSP, the audit record needs a reconciliation state rather than recording the refund as definitively failed.

**Measurement boundaries must be documented in the metric definition**, so dashboards do not report a 100% success rate when clients receive multiple errors in the body.

## 33. Rate Limiting: 429 Is One Signal, Not Overall System Health

An API receives `429 Too Many Requests` possibly because:

- Caller exceeded published quota.
- Work-unit quota rather than request count.
- Per-tenant concurrency slots exhausted.
- System performing load shedding to protect capacity.

Meanwhile, `503 Service Unavailable` may be caused by a dependency or temporary service overload.

Signals to have:

| Signal | What it measures |
|---|---|
| `api_rate_limit_rejected_total` | Requests blocked by policy |
| `api_work_budget_rejected_total` | Cost exceeded budget |
| `api_inflight_requests` | Actual concurrency |
| `api_queue_wait_seconds` | Wait latency |
| `dependency_error_total` | Downstream failures |
| `retry_attempts_total` | Retry amplification load |
| `client_visible_429_total` | Impact on callers |
| `client_visible_503_total` | Capacity incidents |

Logs/traces help find specific requests; metrics show the 429 rate by **route/tier/version**. Audits are only needed if quota policy changes or administrative actions carry audit significance.

**Do not log raw tokens or another tenant's full quota state in public errors.**

## 34. Security Observability and Audit Are Related Goals, Yet Distinct

When detecting a user attempting to read an order outside their tenant, you need:

- **Authorization decision event**: action, resource scope, actor, DENY, policy/version.
- **Security metric**: `authorization_denied_total` rate by route and low-cardinality reason.
- **Security log**: request context, source, anomaly signals after redaction.
- **Trace**: if sampled, inspect the request path to the policy engine.
- **Audit**: store denied actions to the extent required for investigation/policy.

Do not return a response to the caller containing information like "this order belongs to tenant B" if policy requires hiding existence. **Internal telemetry also requires separated access permissions**: audit records may contain actor/resource pseudonyms, but must not become a tool for viewing customer data without authorization.

### Caution with `403` and `404`

An API may intentionally return `404 RESOURCE_UNAVAILABLE` for an existing object that the caller lacks permission to access. Internal security/audit may still record `DENIED` after checking, but **not everyone reading logs should be allowed to see that the resource exists**.

## 35. Practical Runbook: User Reports "POST Timed Out"

Procedure:

1. **Verify scope:** request ID/operation ID, approximate time, API version, tenant scope; do not ask for access tokens.
2. **Metrics:** check 5xx/504 rates, p95/p99, upstream timeouts, retry attempts, dependency saturation.
3. **Logs:** find the request summary by request ID within the time window/retention.
4. **Traces:** look up the trace ID if retained; inspect gateway, auth, DB commit, downstream calls.
5. **Domain status:** verify whether the order/payment operation actually committed.
6. **Audit:** cross-check committed action, actor, tenant, operation ID, and outcome.
7. **Idempotency:** check replay/mismatch/in-progress using authorized tools.
8. **External provider reconciliation:** if payment outcome is UNKNOWN, wait for reconciliation instead of creating a new capture.
9. **Client support:** guide them to retry with the same key or GET operation status per the API contract.
10. **Post-incident review:** fix technical bugs and add metrics/tests/documentation to prevent recurrence.

**Do not conclude "no order was created" simply because a sampled trace was not found.** And do not access audit data more broadly than needed for the incident.

### Decision Flow When No Trace Exists

```mermaid
flowchart TD
  A["Client reports timeout"] --> B["Search request summary logs"]
  B --> C{"Found matching trace ID?"}
  C -->|Yes| D["Inspect spans/dependencies"]
  C -->|No| E["Trace may be sampled/missing"]
  D --> F["Check canonical domain outcome"]
  E --> F
  F --> G{"Operation committed?"}
  G -->|Yes| H["Return/replay existing result"]
  G -->|No| I["Confirm known failure and recovery"]
  G -->|Uncertain| J["Reconcile external effect; avoid new intent"]
  H --> K["Compare audit and metrics"]
  I --> K
  J --> K
```

## 36. Another Runbook: p99 Latency Increases While 5xx Does Not

Investigation:

- Check latency histograms by endpoint, version, and client tier (low cardinality).
- Check DB pool, queue wait, CPU, memory, GC, and network.
- Find sampled slow traces, compare critical paths before/after deployment.
- Check whether `GET` is slow due to large `OFFSET` pagination or filter/index changes.
- Check whether SDK retries increased client-perceived latency while server latency stayed unchanged.
- Check cache hit rate/freshness and batch fan-out.
- Compare HTTP request count against **item work units**.
- Check feature flag/deployment changes around that time.
- Evaluate error budget/SLO and consider rollback while data remains compatible.

Do not use audit logs to calculate p99; audits are appropriate for configuration/permission query changes or special accountable operations.

## 37. Define Events Consistently Before Drawing Dashboards

If Team A uses `requests_total` to count every HTTP attempt and Team B uses `operations_total` to count business commits, and a dashboard divides/combines the two to infer "success rate," conclusions will be wrong.

Maintain a **metric/log/audit dictionary**:

```text
Metric: api_http_requests_total
Unit: request attempts
Count moment: after response classification
Dimensions: service, http.route, method, status_class, api.version
Exclusions: health checks, if explicitly excluded in SLI

Metric: orders_created_total
Unit: business orders
Count moment: committed creation event (deduplicated)
Scope: tenant class (not raw tenant ID)
Source of truth: canonical domain/outbox
```

Audit dictionary:

```text
Audit event: ORDER_CREATED
Trigger: after successful transaction commit
Actor: authenticated user/service principal
Target: order reference + tenant scope
Outcome: COMMITTED
Correlation: operation ID, request ID, optional trace ID
Dedupe: unique auditEventId / business operation
Retention/access: per approved audit policy
```

**Metric names are not enough**; units, boundaries, exclusions, and ways to avoid double-counting must be defined.

## 38. Logs, Metrics, Traces, and Audits Must Handle Versioning Together

API v1/v2 may return different representations while using the same domain operation. Instrumentation must:

- Tag `api.version` with low cardinality.
- Avoid storing full route paths or PII in metric labels.
- Preserve correlation across API adapters and domain logic.
- Define business effect counts **across versions** per unique operation.
- Audit actor/action/resource by **business semantics**, independent of v1/v2 serializers.
- When an audit schema must change, version it and support reading historical records.
- Reflect changes in error codes/statuses in dashboards and alert policies.
- When v2 creates an async job, distinguish HTTP admission metrics from job completion metrics.

### Hidden Versioning Issue

If a v2 controller returns `202 Accepted` for a job and a shared metric still tags `outcome=success` before completion, the dashboard will report "100% exports succeeded." Separate metrics for **jobs completed/failed** and audits for creation/cancellation/export actions are needed.

## 39. Testing Instrumentation: Do Not Test Only Responses

A test matrix:

| Scenario | Log | Metric | Trace | Audit |
|---|---|---|---|---|
| Valid GET succeeds | Minimal summary | Request success + latency | Request/dependency spans if sampled | Usually no business audit needed, per policy |
| POST create order commits | Correlation log | HTTP + `orders_created` | Spans to DB/outbox | One committed action |
| POST response lost then retried | Two attempts | Retry/replay counts | Two traces or linked spans | No additional committed create |
| POST validation 422 | Input code, no raw body | 4xx class/count | Error context if sampled | Usually no committed audit needed |
| Authz DENY on sensitive resource | Redacted security log | Deny counter | Policy span if sampled | Denied action per policy |
| PSP timeout, outcome unknown | Upstream timeout log | Dependency timeout counter | Slow/failed dependency span | `PENDING_RECONCILIATION` |
| Batch 200 with 1 item failure | Summary + sanitized per-item error | Outer 200 + item fail count | Fan-out spans | Audit only for committed items |
| Webhook retried twice | 2 delivery logs | 2 attempts + 1 logical event | 2 attempt traces | 1 effect if consumer deduplicates |
| Job 202 then completes | Admission/worker logs | HTTP 202 + completed job | Admission + worker traces | Job creation and business impact per policy |
| Collector/tracing backend outage | Instrumentation error counters | Telemetry dropped rate | Spans may be missing | Audit must still be guaranteed per policy |
| Audit outbox relay retry | Relay attempt logs | Delivery retry count | Relay trace | Must not create semantically duplicate events |
| Audit storage failure | Error/alert by sensitivity | Audit backlog/failed counters | Ingestion trace if available | Clear fail-closed/queue/recovery policy |

### Testing Missing Telemetry

Deliberately disconnect the collector/network to verify:

- Can requests still be served?
- To what extent are logs/traces/metrics lost, and is there a dropped metric?
- Do mandatory audits remain durable?
- Does the audit buffer/outbox overflow, what are backlog limits, and how does it recover?
- Does the system falsely report "business committed" when a required audit record was not written?

Never assume **"any telemetry failure should fail-closed."** Logs/tracing may degrade to preserve availability; for sensitive-action audits, fail-closed/queuing behavior is decided by safety objectives and contracts.

## 40. Controlling Missing Data: Absence of a Record Does Not Prove Absence of an Action

Logs/traces may not be found due to:

- Sampling or log level.
- Collector disconnected, queue overloaded.
- Clock skew filtering the wrong time range.
- Retention expired.
- Service crashed before flushing.
- Request routed through an uninstrumented instance.
- Correlation ID lost across a queue/webhook.
- Access permissions disallow viewing the required data.
- Data stored in another environment or region.

For audits **designed to be complete**, a missing record must be investigated via **reconciliation, audit pipeline monitoring, and the domain source of truth**, rather than assuming the action never occurred.

### Completeness Metric

One can reconcile:

```text
Committed orders in canonical ledger during window: 10,000
Distinct ORDER_CREATED committed audit events:       9,999
Gap: 1 operation needs investigation
```

Comparisons must align windows/tenants/event semantics, accounting for delivery lag, deduplication, and late events before concluding data is missing. **Metrics are alert signals; the detailed reconciliation source remains transaction/audit records.**

## 41. Performance and Observability Cost

Instrumentation also consumes resources:

- Log serialization and formatting.
- Exporter batch buffers/memory/network.
- Trace span allocation/sampling.
- Metric label cardinality and histogram buckets.
- Audit writes and outbox relays.
- Log/trace search queries, long retention.
- Alert fatigue from too many meaningless alerts.

### Moderation Principles

1. Do not leave DEBUG full-payload logging enabled in production indefinitely.
2. Prefer necessary structured fields and limit high cardinality.
3. Use purposeful sampling for traces; **do not sample mandatory audits**.
4. Use bounded queues, backpressure, and dropped telemetry counters.
5. Separate audit durability from best-effort trace collectors.
6. Include tracing/metrics overhead in capacity plans and load tests.
7. Measure overhead before/after instrumentation, especially on hot paths.
8. Optimize dashboard queries and storage retention.

**An observability system that helps operations yet causes overload or leaks data is an inadequate design.**

## 42. Privacy by Design in Access Logging

Bad example:

```json
{
  "event":"request",
  "authorization":"Bearer eyJ...",
  "body":{"email":"customer@example.test","cardNumber":"..."},
  "fullUrl":"/v1/orders?access_token=secret"
}
```

Better example:

```json
{
  "event":"request_completed",
  "service":"orders-api",
  "route":"/v1/orders",
  "method":"POST",
  "status_code":201,
  "duration_ms":128,
  "trace_id":"4f3c10ea27b14288bba9610fea0930df",
  "request_id":"req_7e82",
  "client_tier":"partner",
  "error_code":null
}
```

Do not log access tokens, payment numbers, shipping addresses, or emails just for debugging. If an investigation needs to identify a record, use a **controlled reference**, look it up on an appropriately authorized system, and audit the access.

**There is no rule saying "logging every request is legal" in every environment.** Define purpose, data minimization, retention, and access controls.

## 43. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Treating logs = audits | Lacks completeness/integrity/actor | Separate durable audit trail |
| Using metrics to debug a single request ID | No per-request detail | Correlated logs/traces |
| Using traces as proof of payment | Sampling, dropped spans | Domain ledger + audit |
| Counting HTTP 201s as new orders | Idempotency replay double-counts | Committed business operation metric |
| Using raw URLs as metric labels | Cardinality and ID leakage | Route templates |
| Putting `Idempotency-Key` in labels | Cardinality/PII | Low-cardinality reason/action |
| Logging full bodies/headers | Secrets, cost, privacy violations | Allowlist/redaction |
| Using `traceparent` as user identity | Spoofing/correlation poisoning | Independent auth actor |
| Not propagating context across queues | Broken traces | Safe propagation/links |
| Attaching HTTP 202 root to job completed | Wrong SLA for long tasks | Separate job completion metrics |
| Writing "committed" audit before DB commit | False record | Transactional outbox |
| Writing audit via HTTP call after commit | Crash causes missing record | Same transaction/outbox |
| Hash chain without an anchor | Entire chain can be rewritten | Trusted anchor/key governance |
| Sampler drops trace, concluding no request | Wrong conclusion | Cross-check logs/metrics/domain |
| Measuring only avg latency | Hides slow p99 | Histograms and percentiles |
| Averaging per-instance p95s | Distorts system-wide distribution | Merge histograms properly |
| Renaming error codes without updating alerts | Dashboards lose signal | Stable code dictionary/versioning |
| Not separating audit view permissions from logs | Leaks sensitive action/history | RBAC/ABAC, access audit |
| Audits with no retention policy | Over-retention or missing deletion | Obligation-based governance |
| Dropping audits when collector goes down | Loss of evidence | Independent durable audit pipeline |
| Logging every `404` as ERROR and alerting | Noise/alert fatigue | Severity policy + error budgets |

## 44. Case Exercises

Consider an Orders API scenario with `POST /v1/orders`, Orders service, Payment service, DB, and a webhook worker. The system has HTTP request logs, a metric store, sampled traces, and an audit outbox delivering to an audit store.

**Question 1.** Operations wants to see at what hour p95 latency and the `5xx` rate started rising. Which source should they start with?

**Question 2.** A partner provides a `trace_id` and wants to know which services the request passed through. Which source answers best?

**Question 3.** Order `ord_2048` was cancelled without authorization. To know who did it, when, under what permissions, and whether it committed, what is needed?

**Question 4.** A log has the line `"order cancelled"`; can it be treated as sole proof that the transaction committed?

**Question 5.** Metrics count 10,000 `201` responses, of which 500 are idempotency replays. Can we infer 10,000 orders were created?

**Question 6.** A client times out on a POST; no trace is found because head sampling retains only 1%. Can we say the request never reached the API?

**Question 7.** A metric attaches an `order_id` label to every HTTP request. What is the risk?

**Question 8.** Two instances have p95s of 100 ms and 400 ms. Can we take the average 250 ms as the API-wide p95?

**Question 9.** A trace shows Orders API took 900 ms and the Payment span took 820 ms. Can we say payment is the prime suspect for slowness?

**Question 10.** When POST times out after DB commit, the client retries with the same key. How should HTTP attempts metrics and `ORDER_CREATED` audits be counted?

**Question 11.** Can client-sent `traceparent` be used as proof that the caller belongs to tenant A?

**Question 12.** Webhook `evt_71` retries twice due to a lost ACK. How many business events and how many delivery attempts should be counted?

**Question 13.** The service writes an audit event via an HTTP call **after** committing the order. The app crashes between the two calls. What risk arises?

**Question 14.** An audit store only uses a hash chain with no external anchor, and an admin can modify any record. Is it tamper-resistant?

**Question 15.** Audit writes `ORDER_CANCELLED` before the transaction starts, then the transaction rolls back. What error is this?

**Question 16.** `POST /export-jobs` returns 202 in 20 ms; the job runs for 15 minutes. Can the HTTP latency metric represent export completion time?

**Question 17.** The API returns HTTP 200 for a batch with 2 failed items. Does `http_2xx_total` fully measure business success?

**Question 18.** System logs contain Authorization bearer tokens for easy debugging. Should this continue?

**Question 19.** The collector loses connectivity; traces disappear. Can mandatory audits be dropped along with them?

**Question 20.** The audit store and domain ledger differ by one `ORDER_CREATED` record. Should this be ignored because the 2xx metric looks good?

**Question 21.** Can audit logs be used as the sole source for calculating p99 latency?

**Question 22.** The API serves `/v1` and `/v2`, and a logical payment operation is retried across both versions. Where should double business effects be prevented?

**Question 23.** `404` is returned so the caller cannot learn a resource exists. Can telemetry record `DENIED`, and what must be watched?

**Question 24.** A log message has `status=SUCCESS` because the handler sent the request to the PSP, yet the PSP outcome is still UNKNOWN. Is this business success?

**Question 25.** The system does not log every GET to reduce cost. How should it still maintain SLO signals and investigate when needed?

**Question 26.** `requests_total` drops after merging 40 GETs into 1 batch, while DB CPU rises. Can we conclude performance improved?

### Answers and Explanations

1. **Metrics**, specifically request rate/error rate and latency histograms by route/version.
2. **Distributed trace** together with logs bearing the correlation ID; traces may be sampled, so have fallback options.
3. **Audit records** with actor/action/target/outcome/auth policy, reconciled against domain state.
4. **No.** Logs may be written before commit, lost, sampled, or lack integrity; audit/domain commit is needed.
5. **No.** There are replays returning the same result; use committed business order count/deduplicated audits.
6. **No.** A sampled-out trace does not prove a request did not occur; cross-check logs, metrics, and domain/audit.
7. **High cardinality, resource exhaustion, and ID leakage**; use route templates and correlation via logs/traces.
8. **No.** Percentiles do not aggregate by averaging percentiles; merge distributions/histograms properly.
9. **Yes, it is a strong signal**, but inspect the critical path, overlap, queuing, and downstream behavior before confirming root cause.
10. HTTP attempts increase with each send; **committed `ORDER_CREATED` audit** reflects only one order creation.
11. **No.** Trace headers are not identity/permission proof; verified auth tokens/policies are required.
12. **One logical event, two delivery attempts**; the consumer must deduplicate the business effect.
13. **Missing post-commit audit** on crash; write audit/outbox inside the transaction or an equivalent durable mechanism.
14. **Not yet.** An admin can rewrite the chain and recompute hashes; a trusted anchor/key governance/independent verification is needed.
15. **Auditing the wrong outcome**; distinguish attempted vs. committed, emitting the committed event after transaction success.
16. **No.** Admission latency differs from job completion latency; separate worker/job metrics are needed.
17. **No.** Outer HTTP 200 can contain per-item outcomes; per-item success/fail/unknown metrics are needed.
18. **No.** Remove/redact secrets, rotate exposed credentials, and control retention/access.
19. **Should not.** Audits require independent durability per policy; tracing can degrade, but mandatory audits must be protected.
20. **No.** Investigate the reconciliation gap, late events/dedupe/retention, fix the pipeline, and protect completeness.
21. **Not suitable.** Latency histograms/traces/logs with clear boundaries serve p99; audits are for business accountability.
22. **Domain/business operation identity** and unique effects across versions, not just per-endpoint request idempotency.
23. **Possible under security/audit policy**, but telemetry viewing permissions must avoid leaking resource existence.
24. **No.** Sending a request does not equal PSP commit; the outcome may be UNKNOWN and requires reconciliation.
25. **Always collect metrics per policy**, sample traces reasonably, keep error logs, and use controlled dynamic logging.
26. **No.** HTTP count is only one dimension; measure items/s, DB work, p95/p99, and saturation.

## 45. API Observability and Audit System Design Checklist

- [ ] Clearly distinguish **logs, metrics, traces, and audit records** in purpose, reliability, and retention.
- [ ] Each type has a schema/field dictionary and an owner.
- [ ] Structured logs include event name, service, route, status, duration, correlation ID, and error code.
- [ ] Do not log secrets/PII/raw bodies outside permitted purposes; maintain a redaction allowlist.
- [ ] Do not use raw IDs, tokens, or trace IDs as metric labels.
- [ ] Counters/gauges/histograms are used properly; p95 is not aggregated incorrectly.
- [ ] SLIs/SLOs specify numerator/denominator, boundaries, scope, and window.
- [ ] Traces propagate safely across gateways, services, and queue boundaries.
- [ ] Sampling policy is documented internally; never use missing traces as proof a request did not happen.
- [ ] `request_id`, `trace_id`, `span_id`, `operation_id`, `event_id`, and `audit_event_id` are not conflated.
- [ ] HTTP attempt metrics are distinguished from committed business effect metrics.
- [ ] Batch per-item failures and async job outcomes have dedicated metrics.
- [ ] Audits identify actor/action/target/tenant/outcome/`occurredAt`/`recordedAt` and correlation.
- [ ] Committed audit events are not written before commit; use a transactional outbox where appropriate.
- [ ] Audits guarantee durability/completeness per policy and are reconciled with business sources.
- [ ] Audit access is restricted and monitored; immutability does not mean infinite retention.
- [ ] Mechanisms exist to detect tampering/missing records; hash chains use trusted anchors if needed.
- [ ] Access denied events/security logs per policy do not disclose unauthorized resources.
- [ ] Tracing retries/idempotency/webhooks relies on separate logical operation and delivery IDs.
- [ ] Tested for collector outages, missing telemetry, clock skew, queue lag, and audit relay retries.
- [ ] Dashboards cover latency/error/traffic/saturation alongside business reconciliation workflows.
- [ ] Incident runbooks exist for timeouts, p99 spikes, 429/503, double effects, and suspected unauthorized access.
- [ ] Retention, data minimization, backup, deletion, and access control are documented and verified in practice.
- [ ] Instrumentation overhead and cost are checked so as not to overload the system.

**Conclusion:** **Logs, metrics, traces, and audit data are not four names for the same log.** Logs show specific technical events; metrics show trends, SLIs/SLOs, and saturation; traces link execution paths across components; audits provide accountable records of **who did what, under what permissions, and what business outcome occurred**. In API integrations, these sources must be linked via **appropriate identifiers**, without mixing HTTP attempts with business effects, turning sampled traces into complete proof, or treating debug logs as immutable audits. Combining proper instrumentation, data protection, cost bounds, durable audits, and reconciliation allows the system both to operate effectively and to verify the correctness and security of the API contract.
