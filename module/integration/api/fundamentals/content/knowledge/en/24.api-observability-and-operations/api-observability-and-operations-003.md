# Classifying Errors by Endpoint, Caller, and Actionable Cause

## 1. Why Is "The API Has 5% Errors" Not Enough for Operations?

A commerce platform integrates with a shipping service. The overview dashboard reports:

> Over the past 15 minutes, 5% of HTTP requests to the Shipping API returned 4xx or 5xx status codes.

That information fails to answer critical questions:

- **Which endpoint is failing?** Is `POST /v1/shipments` failing when creating shipments, or is `GET /v1/shipments/{id}` merely returning `404` for non-existent IDs?
- **Which caller is affected?** All partners, only one ERP application, or a group of users who just received a new SDK?
- **What type of error is it?** Missing request field, expired token, caller exceeding quota, gateway timeout, or database unable to commit?
- **What action makes sense?** Fix the partner's SDK, help reissue credentials, scale capacity safely, roll back a deployment, or reconcile operations with uncertain outcomes?
- **Is there a business impact?** Were orders lost, duplicate shipments created, data exposed, or was there simply a scan of non-existent URIs?

An aggregated error rate can mask both **a severe incident affecting a low-traffic operation** and **many expected 4xx responses** that do not reflect infrastructure quality.

The lesson **"Classifying Errors by Endpoint, Caller, and Actionable Cause"** belongs to the **API Observability and Operations** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. Within the scope of designing APIs as **communication contracts between systems**, observability is needed not only for request-response and HTTP, but also for error semantics, access permissions, retryability, reliability, and integration impact.

**Goal:** build a classification system that guides operations from **signal → affected cohort → cause hypothesis → verification step → safe action**, while avoiding putting private information into monitoring data.

> **Core principle:** HTTP statuses help group responses, but **are not themselves the root cause**. The same `503` can come from a circuit breaker, an overloaded queue, an unavailable upstream, or a misconfiguration. Root cause must be inferred from evidence; dashboards should not label "database down" solely because `503` was observed.

## 2. Three Primary Classification Axes and Supporting Dimensions

### 2.1. Axis 1: Which Endpoint/Operation Is Affected?

A good unit for tracking an API is not the raw URI, but typically the normalized **HTTP method + route template**:

```text
GET  /v1/shipments/{shipmentId}
POST /v1/shipments
GET  /v1/shipments
PATCH /v1/shipments/{shipmentId}
POST /v1/shipments/{shipmentId}/cancel
GET  /v1/operations/{operationId}
POST /v1/webhooks/carrier-events
```

Do not create a separate metric series per path:

```text
GET /v1/shipments/SHP-9027
GET /v1/shipments/SHP-9028
GET /v1/shipments/SHP-9029
```

Because shipment IDs grow without bound, a label containing raw URIs causes **cardinality explosion**, increasing costs, degrading monitoring performance, and leaking data identifiers. Using the template `/v1/shipments/{shipmentId}` allows comparing the same **operation type**.

More specifically:

| Dimension | Suitable values | What to avoid |
| --- | --- | --- |
| `service` | `shipping-api` | Hostnames with overly granular instance IDs when unnecessary |
| `http.request.method` | `GET`, `POST`, `PATCH` | Inferring the operation solely from the verb |
| `http.route` | `/v1/shipments/{shipmentId}` | Raw URIs containing IDs, queries, tokens |
| `api.operation` (custom) | `createShipment` | Dynamic names per user ID |
| `api.version` | `v1`, `v2` | Granular build hashes as primary dashboard axes unless needed |
| `deployment.environment` | `production`, `staging` | Mixing test-environment errors into production |

Names in the `http.*` group follow common telemetry naming examples; actual implementations must align with the **OpenTelemetry semantic conventions and SDK version in use**, without assuming every system has an identical built-in attribute set. `api.operation` and `api.version` in the table are attributes **defined by the illustrative system**.

### 2.2. Axis 2: Which Caller Is Affected?

An HTTP request may originate from:

- A user's web or mobile application.
- A partner ERP sending requests with a service account.
- An internal service with a workload identity.
- An authorized worker/cron job.
- An unauthenticated request or an endpoint-scanning actor.

**Caller** is not merely a self-declared `User-Agent` or `X-Client-Id` string. When used for permission decisions or investigation, identity must come from **verified context** (e.g., OAuth client ID after token verification, gateway service identity, or mTLS workload identity).

| Attribute | Meaning | Used for |
| --- | --- | --- |
| `caller_type` | `partner`, `internal_service`, `user_app`, `anonymous` | Comparing affected groups |
| `verified_client_group` | Verified/registered client group | Investigating SDK/partner cohorts |
| `auth_failure_class` | `missing`, `expired`, `invalid_signature`... | Pre-authentication failures |
| `sdk_family` / `sdk_major` | Observed SDK from a trustworthy source | Separating post-upgrade regressions |
| `region` | Serving region or deployment region | Finding regional errors |
| `tenant_tier` | Customer plan/tier group if permitted | Estimating impact |

**Do not by default put tenant codes, emails, phone numbers, tokens, API keys, or subject IDs into metric labels.** These values typically have large counts, contain sensitive information, or enable re-identification. For investigating an individual caller, use **access-controlled logs/traces, managed hashes/pseudonyms, or lookups via the identity system** instead of high-granularity metric labels.

When a request **has not passed authentication**, do not attribute it to a partner merely because of an `X-Partner-Id: partner-A` header. Label it `unverified`/`anonymous` until trustworthy evidence exists.

### 2.3. Axis 3: What Is the Actionable Cause?

Do not collapse "cause" and HTTP status into a single field. Classification can be split across layers:

| Layer | Examples | Suggested action |
| --- | --- | --- |
| **Request contract** | Missing required field, wrong type, invalid format | Fix payload, SDK, documentation |
| **Authentication** | Expired token, invalid signature | Renew/configure credentials, check clocks |
| **Authorization** | Missing scope, cross-tenant access | Review permissions; **do not** loosen policy by default |
| **Business rule/state** | Shipment cannot be cancelled because already delivered | Adjust workflow/provide clear messaging |
| **Quota/capacity policy** | Caller exceeds `429` limit | Backoff, quota review, inspect traffic |
| **Service rate/backpressure** | Worker queue full, pool exhausted | Shed load, conditional scaling, capacity |
| **Downstream dependency** | Carrier API timeout or error response | Circuit breaker, valid fallback, contact upstream |
| **Data/storage** | Transaction deadlock, database unavailable | Check DB/pool/locks, safe retry |
| **Deployment/configuration** | Wrong secret, schema migration, route mapping | Rollback/fix config and re-test |
| **Network/protocol** | TLS handshake error, DNS, gateway 502/504 | Check network path and configuration |
| **Unknown/unclassified** | Insufficient data | Collect traces/logs, do not guess root cause |

"Actionable" means the classification is specific enough to point to an **owner or next step**. It does not mean a single label already proves the root cause.

### 2.4. Combining Dimensions Without Causing Cardinality Explosion

An investigation breakdown might look like:

```text
service        = shipping-api
operation      = POST /v1/shipments
caller_group   = partner_erp
status_code    = 503
error_family   = dependency_unavailable
dependency     = carrier_gateway
region         = ap-southeast
release_ring   = canary
```

These are **simulated labels**, not an actual partner identifier. Design a bounded number of values for metrics. If each combination has 1,000 caller IDs, 50,000 resource IDs, 100 routes, and 20 error codes, multiplying dimensions causes series counts to grow nonlinearly.

**Layering principle:** metrics provide an **overview of counts and trends**, logs/traces provide **per-request details** within security bounds, and dedicated business data handles **consequence reconciliation**.

## 3. Do Not Confuse HTTP Status with Business Errors or System Failures

### 3.1. HTTP 2xx Does Not Always Prove a Business Operation Completed

For example, `POST /v1/exports` returns:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731

{"operationId":"OP-731","status":"PENDING"}
```

`202` proves the server **accepted the request as committed**; the export may fail later. If a dashboard only counts HTTP 5xx, a wave of `FAILED` operations may **not appear as errors**.

An API can also return `200` with published *degraded* data:

```json
{
  "shipmentId": "SHP-9027",
  "status": "IN_TRANSIT",
  "eta": {
    "availability": "STALE",
    "value": "2026-11-29T09:00:00Z",
    "asOf": "2026-11-27T07:00:00Z"
  }
}
```

HTTP succeeded, yet **data quality does not meet "fresh" standards**. If consumers rely on ETA for sensitive decisions, monitor **degraded result rate** and `asOf` as well, not status alone.

### 3.2. HTTP 4xx Does Not Mean the System Is Broken

Some 4xx responses are expected behavior:

| Status | Example | Is it an infrastructure error? |
| --- | --- | --- |
| `400 Bad Request` | Malformed JSON syntax | Usually client/request |
| `401 Unauthorized` | Missing or invalid credentials | May be client token; or misconfigured auth rollout |
| `403 Forbidden` | Caller lacks permission on shipment | May be valid policy denial; spike may indicate regression |
| `404 Not Found` | Shipment ID does not exist | May be normal, URL scanning, or missing route |
| `409 Conflict` | Cancelling a delivered parcel | May be intentional business conflict |
| `412 Precondition Failed` | Stale `If-Match` | Proper concurrency guard, though spike may show client conflicts |
| `422 Unprocessable Content` | Data invalid per contract | May be caused by a buggy SDK release |
| `429 Too Many Requests` | Caller exceeds quota | Valid policy enforcement or unexpected quota/capacity bug |

For instance, `GET /v1/shipments/NOT-FOUND` returning `404` can be a valid outcome and should not automatically be added to the **server availability SLI** alongside `503`. However, a **sudden spike in 4xx after a deployment** can still be provider-caused (changed validation/defaults, misrouted paths, new token scopes).

**Classify according to the contract and observed cause, rather than blaming the client just because the code starts with 4.**

### 3.3. HTTP 5xx Does Not Pinpoint Which Component Failed

| Status | HTTP hint | What needs further verification |
| --- | --- | --- |
| `500 Internal Server Error` | Unclassified server error | Code paths, exceptions, transaction state |
| `502 Bad Gateway` | Gateway/proxy received an invalid upstream response | Gateway logs, upstream connectivity, TLS/protocol |
| `503 Service Unavailable` | Service temporarily unavailable | Overload, maintenance, dependency, circuit breaker |
| `504 Gateway Timeout` | Gateway did not receive upstream response in time | Timeout budget, traces, upstream side effects |

A `504` at the gateway **does not prove** the upstream did not process the `POST`. The upstream may have committed and lost the response. Likewise, a `500` from a serialization error after a transaction **can happen after data was written**. Operations should therefore not advise "retry immediately without a key" without knowing the operation's idempotency/reconciliation rules.

### 3.4. Transport Errors May Have No HTTP Status

A request may:

- Fail DNS before connecting.
- Be rejected during the TLS handshake.
- Have its connection reset mid-flight.
- Time out at the client before the server returns a response.
- Be closed by the gateway due to body size or connection policy.

In several cases **there is no HTTP response** to classify as 4xx or 5xx. Track **client-side errors, gateway connection errors, and server traces** separately. Never "invent `HTTP 0`" as a standard HTTP status; if an SDK uses 0 to represent network errors, that is an **SDK convention** and must map cleanly to a `transport_error` class.

### 3.5. One "Error" Can Emit Signals Across Multiple Layers

```mermaid
flowchart LR
    C["Consumer / SDK"] -->|"HTTP or transport"| E["Edge / gateway"]
    E --> A["Shipping API"]
    A --> D[("Database")]
    A --> P["Carrier provider"]
    A --> Q[("Queue / job store")]
    E -. "status 502/504" .-> M["Observability"]
    A -. "HTTP 4xx/5xx" .-> M
    D -. "DB errors" .-> M
    P -. "timeouts" .-> M
    Q -. "queue failures" .-> M
    C -. "client timeout" .-> M
```

An upstream failure can emit error events at the gateway, API, worker, and client for **the same business intent**. Summing every event naively can **overcount affected customers/operations**. Separate measurements across **HTTP attempt**, **logical operation**, and **business outcome**.

## 4. Designing a Multi-Layer Error Taxonomy with Owners and Remediation Paths

### 4.1. Proposed Structure

Instead of a single `error="timeout"` field, use dimensions:

```text
error.family        = dependency | validation | authn | authz | quota |
                      business_conflict | capacity | storage | deployment |
                      transport | unknown
error.code          = CARRIER_TIMEOUT | INVALID_FIELD |
                      TOKEN_EXPIRED | TENANT_FORBIDDEN | ...
failure.layer       = client | edge | api | worker | dependency
dependency.name     = carrier-provider | order-db | job-queue | none
outcome.certainty   = known_rejected | known_succeeded |
                      accepted_pending | unknown
retry.class         = never | conditional | retry_after | safe_idempotent |
                      manual_reconcile
owner.group         = client_integration | api_team | identity_team |
                      carrier_integration | database_team | sre | unknown
```

This is an **illustrative system-defined taxonomy**, not a built-in standard field set in HTTP or OpenTelemetry. Do not make every string above a label on every metric; choose only stable, useful dimensions with controlled cardinality.

### 4.2. Separating Error Class, Cause Hypothesis, and Verified Root Cause

Suppose `POST /v1/shipments` returns `503`, and service logs report:

```text
failure.layer      = api
error.family       = dependency
error.code         = CARRIER_API_UNAVAILABLE
dependency.name    = carrier-provider
suspected_cause    = upstream_timeout
root_cause_status  = not_verified
```

From this we can confirm **the carrier provider did not return a response within this request's deadline**. That is not yet enough to prove the provider is "down"; it could be DNS, gateway, a network partition, or too short a timeout. Open traces, check correlated requests, health metrics, and multi-region status.

A **verified finding** can be recorded after investigation:

```text
incident finding:
  evidence: "TLS handshake failures after certificate rotation"
  confirmed_cause: "trust store not updated for carrier endpoint"
  owner: "carrier-integration"
  action: "restore trusted chain through approved change process"
```

Do not emit a `confirmed_cause` label in real-time response metrics prior to verification. At real-time stages, use **failure classes backed by direct evidence**, then link incident/root-cause records once investigation concludes.

### 4.3. Actionable Classification Table

| Error family | Nearest evidence | Priority action | Initial owner |
| --- | --- | --- | --- |
| `validation` | `INVALID_FIELD`, field path | Compare spec/SDK and PII-redacted sample request | API/consumer integration |
| `authn` | Token expired, invalid issuer/audience | Check clock, issuer, config, rotation | Identity + consumer |
| `authz` | Object/field access denied | Verify policy and assignments; **do not** open permissions blindly | Security/domain |
| `business_conflict` | Invalid state transition | Check workflow, determine if retry is valid | Domain |
| `quota` | `429` under quota policy | Backoff/traffic shaping, review entitlement | API operations |
| `capacity` | Thread/queue/connection saturation | Backpressure, conditional scaling, concurrency limits | SRE/service owner |
| `dependency` | Upstream timeout/5xx | Trace dependency, reduce fan-out, contact partner | Integration owner |
| `storage` | Connection exhausted/deadlock/write failure | Check DB, locks, pools; reconcile commits | Data/SRE |
| `deployment` | Spike right after config/rollout | Compare canary vs. stable, conditional rollback | Release owner |
| `transport` | TLS/DNS/reset, no HTTP status | Inspect edge/network and client path | Network/SRE |
| `unknown` | Insufficient telemetry | Gather evidence, improve instrumentation | API owner |

Owners in the table are **starting points for triage**, not conclusions that that team caused the bug. A wave of `401`s might result from a provider deploying bad config; a `429` might reflect a new quota policy or genuine traffic.

### 4.4. Error Classification Must Be Consistent

A request "missing `warehouseId`" must not return `400 / INVALID_FIELD` in one case and `500 / NULL_POINTER` in another simply because it hit two different server versions. If the error contract requires stable application codes, every layer needs unified mapping/validation. When changing error codes, review **compatibility** with SDKs and consumers.

Application codes need not expose implementation details. For instance, `DEPENDENCY_UNAVAILABLE` can be suitable for callers, whereas `database_pool_exhausted` belongs only in controlled internal telemetry.

## 5. Relationship Between HTTP Error Contracts and Observability Labels

### 5.1. Public Error Codes and Internal Diagnosis Are Not the Same Field

Example error response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 10
X-Request-Id: req-7731

{
  "type": "https://api.example.test/problems/dependency-unavailable",
  "title": "Temporary dependency failure",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE",
  "requestId": "req-7731"
}
```

Here `code` and `requestId` are **illustrative extensions**, not mandatory fields of all Problem Details. The API keeps error codes stable enough for clients to classify, while internal logs can use `failure.layer`, `dependency.name`, and specific timeout types.

Never return:

```json
{
  "status": 503,
  "databasePassword": "secret",
  "internalEndpoint": "jdbc://internal-db:5432",
  "stackTrace": "..."
}
```

The snippet above is an **anti-pattern example**: never expose credentials, internal network topology, or stack traces externally just to aid error analysis.

### 5.2. Status–Code–Action Mapping Table

| HTTP | Example public code | Internal family | What should consumer do? | What should ops check? |
| --- | --- | --- | --- | --- |
| `400` | `INVALID_REQUEST` | validation | Fix request | Field error distribution by SDK cohort |
| `401` | `AUTHENTICATION_REQUIRED` | authn | Issue/refresh credentials properly | Identity provider, clocks, token validation |
| `403` | `ACCESS_DENIED` | authz | Do not blindly retry; check permissions | Object-level policies and rollouts |
| `404` | `SHIPMENT_NOT_FOUND` | not_found | Handle missing resource per contract | Wrong ID, route/tenant mapping |
| `409` | `STATE_CONFLICT` | business_conflict | Read state, adjust workflow | State transitions and ordering |
| `412` | `VERSION_MISMATCH` | concurrency | GET latest version, avoid overwrite | Write conflict rate |
| `422` | `VALIDATION_FAILED` | validation | Fix fields per `violations` | Schema drift / SDK regression |
| `429` | `RATE_LIMITED` | quota | Backoff per policy, `Retry-After` if present | Quotas, client traffic patterns |
| `503` | `DEPENDENCY_UNAVAILABLE` | dependency | Bounded retry if safe; do not assume uncommitted | Downstreams, circuit breakers |
| `504` | `UPSTREAM_TIMEOUT` | transport/dependency | Treat write outcome as uncertain | Gateway, traces, upstream commits |

The statuses and codes in the table are **contract design examples**. Another API may use a different code set and retry policy; the lesson requires **staying consistent with the published contract**, rather than rewriting all error responses to match this table.

### 5.3. Do Not Expose Sensitive Cause Differences Externally

For a resource belonging to another tenant, an API may return `404` instead of `403` under an existence-hiding policy. Internal telemetry may know `authz/object_scope_denied`, yet the error response **must not inadvertently reveal** that another tenant's order/shipment exists.

The same principle applies to authentication: avoid distinguishing invalid vs. expired vs. revoked credentials in excessive detail on endpoints where that information could be abused. Internally, operational labels are still needed under proper access controls.

## 6. Building a Responsibility Map from Request to Business Outcome

### 6.1. An HTTP Operation Can Span Multiple Boundaries

```mermaid
sequenceDiagram
    autonumber
    participant C as Partner ERP
    participant G as API Gateway
    participant S as Shipping API
    participant D as Shipment DB
    participant Q as Durable Queue
    participant W as Carrier Worker
    participant P as Carrier Provider
    C->>G: POST /v1/shipments + Idempotency-Key
    G->>S: Forward (trace context)
    S->>D: Validate, authorize, commit operation/outbox
    D-->>S: COMMIT
    S-->>G: 202 Accepted + operationId
    G-->>C: 202 Accepted
    Q->>W: Deliver job (at least once)
    W->>P: Create shipment
    P-->>W: Timeout / unknown outcome
    W->>D: Record uncertain state; reconcile
    Note over C,P: HTTP 202 may succeed while downstream operation is incomplete
```

Monitoring only gateway `2xx` misses **workers failing after ACK**. Counting all provider timeouts can treat attempts that were retried and later succeeded as **permanent business failures**.

### 6.2. Separating Three Measurement Levels

| Level | Unit | Question |
| --- | --- | --- |
| **HTTP attempt** | One request/response or transport attempt | How many times did clients call the endpoint? How many returned 5xx? |
| **Logical operation** | One unique intent with operation ID/idempotency scope | How many shipment creation commands were accepted and finished? |
| **Business outcome** | Authoritative business result | How many shipments were actually created, duplicated, failed, or awaiting reconciliation? |

One intent can produce 3 HTTP attempts, 1 durable operation, and 1 shipment. During investigation, know **the corresponding denominator** instead of lumping all three into a single error rate.

### 6.3. Causal Correlation Does Not Mean Every ID Is a Metric Label

Identifiers serve different roles:

- **Trace ID:** links spans along the same request path or propagated context flow.
- **Span ID:** identifies a unit of work within a trace.
- **Request ID:** traces an HTTP attempt at the gateway/app.
- **Operation ID:** identifies asynchronous work across queues/workers.
- **Idempotency key:** groups retries of one intent within the committed scope.
- **Business resource ID:** the shipment/order being acted upon.

Detailed identifiers can appear in **protected logs/traces** when truly needed, but should not be **permanent time-series metric labels**. Do not log raw idempotency keys/tokens; use internal IDs linked via an access-controlled system.

### 6.4. When Outcome Is Uncertain, Do Not Automatically Record "FAILED"

For example, a client sends `POST` and the gateway returns `504`. If the Shipping API committed before the gateway timed out, the business operation may still proceed. The right status for investigation is **UNKNOWN_OUTCOME** (in a hypothetical status system), followed by looking up by operation ID/idempotency key and reconciling with the carrier.

A dashboard with only `SUCCESS`/`FAILURE` forces uncertain cases into the wrong bucket. A taxonomy like the following can be used:

```text
KNOWN_SUCCEEDED
KNOWN_REJECTED
ACCEPTED_PENDING
UNKNOWN_OUTCOME
CONFIRMED_FAILED
NEEDS_RECONCILIATION
```

These names are **illustrative internal monitoring states**, not HTTP statuses. Attach timestamps and owners to `UNKNOWN_OUTCOME` so events are not forgotten.

## 7. Structured Logging: Enough Evidence to Investigate Without Exposing Data

### 7.1. Why Free-Form Text Logs Are Hard to Classify

An unhelpful logging style:

```text
Something went wrong.
Shipping failed.
Retry error.
```

These lines lack operation, caller, failure stage, request/trace correlation, and retry result. At high traffic, it is impossible to tell a partner authentication failure apart from a carrier timeout or a database error.

A structured log:

```json
{
  "timestamp": "2026-11-27T09:05:12.387Z",
  "severity": "WARN",
  "service": "shipping-api",
  "environment": "production",
  "httpMethod": "POST",
  "httpRoute": "/v1/shipments",
  "httpStatusCode": 503,
  "requestId": "req-7731",
  "traceId": "3ab4c8e1a0d94e6aab9a448a5e33e991",
  "callerType": "partner",
  "callerGroup": "erp_integrations",
  "errorFamily": "dependency",
  "errorCode": "CARRIER_API_UNAVAILABLE",
  "failureLayer": "dependency",
  "dependencyName": "carrier-provider",
  "outcomeCertainty": "UNKNOWN_OUTCOME",
  "elapsedMs": 4502,
  "retryClass": "manual_reconcile"
}
```

This is an **example-defined schema**, not a mandatory field set for every logging framework. Request/trace ID values only help cross-referencing when **actually generated and propagated properly across services**. Recording `outcomeCertainty=UNKNOWN_OUTCOME` does not assert that all 503 errors have recorded data.

### 7.2. Each Log Should Tie to a Clear Event

It helps to distinguish events:

| Log event | When emitted | Data to include |
| --- | --- | --- |
| `http.request.completed` | Request finishes with a response | Route, status, duration, trace ID |
| `auth.verification.failed` | Credentials cannot be verified | Safe failure class, route, no token logged |
| `validation.failed` | Request violates contract | Safe field **path/code**, do not dump full body |
| `dependency.call.failed` | Upstream call errors | Dependency alias, timeout/transport class, attempt |
| `operation.accepted` | Operation persisted durably | Internal operation ID, state, correlation |
| `operation.outcome.uncertain` | May have committed yet unverified | Recovery queue, owner, last known step |
| `operation.completed` | Worker finishes business work | Terminal outcome and latency |
| `cache.freshness.degraded` | API serves stale fallback per policy | Cache layer, bounded age/age bucket |
| `security.cross_tenant.denied` | Out-of-scope resource access | Policy ID, minimum info needed for investigation |

Not **every request** needs to emit every event; overly dense logging raises costs and noise. Important outcome events can be stored alongside trace sampling/metrics for suitable granularity.

### 7.3. Avoiding Duplicate Logs and Duplicate Alarms

A `carrier-timeout` exception can be logged at the HTTP client, adapter, domain service, middleware, and gateway. If each layer emits an independent "error" log with vague messages, log volume multiplies and investigators struggle to find the original error.

Instead:

- Attach the **same trace context** and an appropriate exception cause chain.
- Set a rule for the **owning layer** of incident logging (e.g., boundary adapter logs failure details; HTTP middleware logs the outcome).
- In other layers, add span events/metadata when new info exists rather than dumping the same stack trace.
- Separate **failed request counts** (metrics) from **ERROR log line counts**.

**Never use ERROR log counts directly as the denominator or count of "failed requests,"** because one attempt can produce 0, 1, or many logs.

### 7.4. Severity Level Is Not Error Classification

A `401` because a user forgot a token may not need an `ERROR` log per request; an abnormal spike of `401`s after rotation can indicate a major outage. Conversely, a security event `cross_tenant_denied` may need controlled audit logging even while the API is working properly.

**Severity depends on operational context**, whereas `error.family` describes the observed nature. Avoid a blanket rule "any 4xx = WARN, any 5xx = ERROR" without considering traffic, risk, and event duplication.

### 7.5. Preventing Data Leaks in the Observability Pipeline

**Never log verbatim:**

- `Authorization`, bearer tokens, cookie/session IDs, API keys, passwords, signing secrets, private keys.
- Raw request/response bodies containing phone numbers, addresses, bank accounts, or sensitive data.
- Full URLs with query parameter tokens or signed download URLs.
- Verbatim webhook signatures without an authorized forensic purpose.
- Caller-supplied headers containing personal data without clear need.

Safeguards:

1. **Allowlist** logged fields; redact early in middleware before exporters.
2. Hash/tokenize identifiers where permitted, with managed salts/rotation/access controls.
3. Apply distinct retention and access controls for metrics, operational logs, audit logs, and forensic evidence.
4. Write tests ensuring serializer failures do not accidentally dump request bodies.
5. Inspect third-party observability vendor pipelines when data crosses trust boundaries.

A **correlation ID** may seem harmless, yet if it can be used to query an entire personal history through an observability UI, query permissions and data linking must be controlled.

## 8. Metrics: Measuring Error Rates with the Right Denominator and Segmentation

### 8.1. Foundational Metrics

An illustrative metric design:

```text
api_http_requests_total{
  service="shipping-api",
  method="POST",
  route="/v1/shipments",
  status_class="5xx",
  caller_group="partner_erp",
  error_family="dependency"
}

api_http_request_duration_seconds_bucket{...}
api_dependency_requests_total{dependency="carrier-provider", outcome="timeout"}
api_operation_outcomes_total{operation="createShipment", outcome="confirmed_failed"}
api_unknown_outcomes{operation="createShipment"}
api_degraded_responses_total{operation="getShipment", reason="stale_eta"}
```

These names are **Prometheus-style examples** to illustrate the approach, not built-in metrics on every platform. With OpenTelemetry metrics, use names, units, and attributes matching the **chosen SDK/conventions version**. For `api_unknown_outcomes`, define it clearly as a gauge of **currently unreconciled operations**, not a counter of occurrences.

### 8.2. Error Rates Must Have Clear Denominators and Scope

If counting HTTP attempts:

\[
\text{5xx rate} =
\frac{\text{HTTP attempts returning 5xx}}{\text{total eligible HTTP attempts}}
\]

For one operation:

\[
\text{5xx rate}_{\mathrm{POST\ /v1/shipments}} =
\frac{\text{POST /v1/shipments returning 5xx}}{\text{all POST /v1/shipments in measurement window}}
\]

Do not blindly sum `4xx + 5xx` and call it "availability error rate." The denominator may need to **exclude synthetic health checks, out-of-SLO requests, and invalid traffic** per published policy. Exclusion rules must be stable and auditable, avoiding "gaming" metrics during outages.

### 8.3. A Simpson's Paradox Example in Error Aggregation

Suppose over 10 minutes:

| Operation | Requests | 5xx | Rate |
| --- | ---: | ---: | ---: |
| `GET /v1/shipments/{id}` | 9,900 | 10 | ~0.10% |
| `POST /v1/shipments` | 100 | 50 | 50% |
| **Total** | **10,000** | **60** | **0.60%** |

The combined **0.60%** rate sounds small, yet **half of shipment creation commands failed**. Alerting only on service-wide totals lets operators miss a severe business incident.

Therefore, dashboards must break down by **route/method**, separate reads/writes, and inspect affected caller cohorts; simultaneously consider **minimum request counts** before drawing conclusions from tiny samples.

### 8.4. Inspecting by Caller Cohort to Spot Concentrated Impact

On the same endpoint:

| Caller cohort | Requests | 4xx validation | 5xx | Indication |
| --- | ---: | ---: | ---: | --- |
| `partner_erp_old_sdk` | 2,000 | 800 | 4 | Old SDK may send invalid field after contract change |
| `partner_erp_new_sdk` | 2,000 | 8 | 4 | Sign that validation affects only old SDK |
| `internal_worker` | 3,000 | 0 | 7 | Little affected by validation |

The initial observation is a **hypothesis**, not root cause: verify against **deploy timestamps, failing field types, contract versions, and request fixtures**, rather than assuming "old SDK is wrong" from one table alone.

### 8.5. Status Code, Error Code, and Dependency Class Should Be Separate Dimensions

A `503` may encompass `CARRIER_API_UNAVAILABLE`, `JOB_QUEUE_SATURATED`, and `SERVICE_MAINTENANCE`. To know what action to take, group by **standardized error code/family** and owner.

Conversely, a token validation error may return `401` at either the edge or the API; grouping solely by layer might make them look like two different bugs. **Using a shared taxonomy mapped across layers** gives visibility across gateway and backend.

### 8.6. Bounding Cardinality and Label Addition Process

Before adding a metric label, ask:

1. Is the value set **finite and controllable**?
2. Is that dimension needed to compute rates/alerts, or only to investigate individual requests?
3. Does it contain PII, tokens, IDs, or URLs?
4. Can it be normalized via route templates/caller groups/error families?
5. Will it multiply series counts when combined with region, release ring, HTTP status, and SDK version?
6. Who owns label changes and ensures dashboards do not break after deployment?

More labels are not always better. **Fewer, trustworthy labels** answer frequent questions; logs/traces serve deep-dive questions.

## 9. Distributed Tracing: Connecting Errors Across Gateway, API, and Dependencies

### 9.1. Traces Show Where a Request Went

A typical trace:

```text
TRACE 3ab4c8...: POST /v1/shipments
├─ gateway inbound                         15 ms
└─ shipping-api request                  4,510 ms
   ├─ auth validation                      11 ms
   ├─ shipment DB read                     40 ms
   ├─ carrier-adapter HTTP call         4,400 ms [timeout]
   └─ map dependency error                 10 ms
```

This is an **illustrative representation**, not real measured data. Inspecting spans pinpoints where the request spent time and which layer recorded a timeout. However, **sampled** traces or broken context propagation can miss spans; a missing span does not mean that step did not happen.

### 9.2. Correlation Over HTTP

Systems can use a propagation standard like `traceparent` when supported, or a request ID generated at ingress:

```http
POST /v1/shipments HTTP/1.1
Host: api.example.test
traceparent: 00-3ab4c8e1a0d94e6aab9a448a5e33e991-12ab34cd56ef7890-01
X-Request-Id: req-7731
Content-Type: application/json
```

These are simulated format strings for learning. **Never assume a trace ID header sent by an Internet caller is trustworthy** for authorization or internal correlation. Ingress must validate format, limit length, apply trace sampling rules, and generate trusted request IDs per policy so attackers cannot flood logs or forge labels.

### 9.3. Async Traces Need Meaningful Links, Not One Giant Request Span

For `POST /v1/exports`:

1. The HTTP server span ends when `202` is returned.
2. The operation is durably persisted with an operation ID.
3. Minutes later, a worker picks up the job and creates new spans.
4. **Trace links** or context propagation per instrumentation model can link the two units of work.

Do not force the HTTP request span to stay open until the worker finishes. A multi-hour HTTP span distorts endpoint latency and wastes telemetry data.

### 9.4. Sampling Must Preserve Important Cases

Head sampling can drop traces of rare failed requests; tail sampling increases retention of error or high-latency traces, at higher resource cost and infrastructure requirements.

Key points:

- **Metrics compute rates over full traffic** or a properly weighted statistical pipeline; never use sampled trace counts as the request denominator without calibration.
- Preserve traceability for critical errors, data integrity incidents, or unknown outcomes via logs/operation audits.
- Do not turn on full sensitive body/header logging just to get richer traces.
- Establish sampling budgets, retention, and access policies by data type.

### 9.5. A Single Trace Does Not Prove a Widespread Outage

A trace showing a carrier timeout forms a hypothesis. To confirm a **systemic incident**, cross-check:

- Are timeout rates rising across multiple requests to the same dependency?
- Is it limited to one region, deployment version, or caller cohort?
- Do edge/network errors correlate?
- Did dependency health/capacity change?
- Did a deploy/config/credential rotation occur right before the spike?

**Metrics show scope, traces show path, logs show detail**, and business records confirm actual consequences.

## 10. Choosing the Right Signals and SLI/SLOs per Operation

### 10.1. Do Not Share One Error Budget Across All Operations

A `GET` displaying shipment status has different properties from a `POST` creating a shipment or a delivery webhook. A design might include:

| Flow | Meaningful SLI | What must not be overlooked |
| --- | --- | --- |
| `GET /v1/shipments/{id}` | Valid requests served successfully within target latency | Permissions, stale responses if freshness required |
| `POST /v1/shipments` | Logical create operations accepted/processed accurately without duplicates | Unknown outcomes, DB postconditions |
| `GET /v1/operations/{id}` | Callers look up accurate status | State regression, cross-tenant data |
| Inbound webhook | Valid deliveries verified and durably received | Duplicate processing, backlog, DLQ |
| Carrier worker | Operations reach terminal results within business deadline | Retries, reconciliation, side effects |

No single SLO figure fits all systems. Targets like **99.9% availability** are meaningful only when denominator, window, error definition, and measurement path are published.

### 10.2. Distinguishing Status-Based Availability from Business-Success SLIs

An illustrative HTTP availability SLI:

\[
\text{Availability SLI}
=
1-\frac{\text{eligible 5xx attempts}}{\text{eligible attempts}}
\]

For asynchronous tasks:

\[
\text{Operation success ratio}
=
\frac{\text{logical operations finally succeeding}}
{\text{operations reaching a terminal result in cohort}}
\]

**Define cohort/time window/censoring**: newly accepted operations that have not yet hit their deadline must not arbitrarily be counted as successes or failures. Add an SLI for **completion rate within X minutes of acceptance** so backlogs are not hidden by counting only finished jobs.

### 10.3. Do Not Count All 4xx as Service Failures, Yet Watch for Spikes

An SLO may treat `400` from malformed requests as **ineligible** and exclude them from the denominator. Yet if after a deploy `400` jumps 50x on previously valid requests, that is still a **provider regression needing action**.

Keep **two separate panels**:

1. Service availability SLI per defined eligibility policy.
2. Contract rejection trends: `400/401/403/409/412/422/429` by operation and caller cohort.

The first action differs—rolling back a validation deploy vs. helping a partner fix their SDK—and evidence guides that choice.

### 10.4. Error Budgets and Burn-Rate Alerts

With an availability SLO over a time window, the **error budget** is the tolerable error volume under that target. Short/long-window burn-rate alerts help detect both rapid outages and slow degradation.

However:

- `eligible requests` definitions must match between SLOs and alerts.
- Low-traffic operations may lack sufficient samples; combine **absolute error counts/severity** or scoped synthetic checks.
- Security or data-loss alerts may require **hard thresholds** rather than waiting for burn rates.
- Do not copy thresholds mechanically from external docs without baselines and business requirements.

### 10.5. Latency and Error Counts Must Be Viewed Together

An endpoint with 99.99% `2xx` yet p99 latency exceeding partner deadlines can become unusable; clients time out before receiving responses even as the server reports success later.

Track **request rate, errors, latency (p50/p95/p99), and saturation** by operation and infrastructure layer. For operations with side effects, add **logical operation state and duplicate/unknown outcomes**. Never let a single service-wide number substitute for these signals.

## 11. Designing an Error Investigation Dashboard Across Three Axes

### 11.1. Layer 1: Overview and Changes Over Time

An operational dashboard can open with:

| Panel | Primary axes | Question |
| --- | --- | --- |
| Total request rate | Service, environment, region | Did traffic rise/drop abnormally? |
| HTTP 5xx ratio and count | Method + route template | Which operation is actually failing? |
| 4xx breakdown | Route + status/error family | Any contract/auth/quota regression? |
| Latency p50/p95/p99 | Route + method | Are clients timing out despite server 2xx? |
| Saturation | Worker pools, queues, DB connections | Is there resource contention? |
| Dependency failures | Dependency alias + timeout/error class | Is a specific upstream unavailable? |
| Business operation outcomes | Operation type + terminal/pending/unknown | Are accepted commands actually completing? |
| Degraded/stale results | Operation + degradation class | How often is the API serving stale data per policy? |

**Do not open dashboards with total stack trace counts.** First see the impact on valid requests and business outcomes, then use logs/traces to investigate.

### 11.2. Layer 2: Drilling Down by Operation

When `POST /v1/shipments` sees rising 503s, sub-panels should show:

- Ratios of `201`/`202`/`400`/`401`/`403`/`409`/`429`/`5xx` before and after the spike.
- Did the error family/code change?
- Error rates in production vs. staging, stable vs. canary.
- p95/p99 latency and request duration relative to timeout budgets.
- Shipment creation request count vs. **logical operations count** (since retries inflate request rate).
- Count of `UNKNOWN_OUTCOME` operations awaiting reconciliation.
- Errors in DB, queues, carrier adapters, and backlog depth.

This reveals whether **only the write endpoint fails** while GETs still work, or the whole system and dependencies are degraded.

### 11.3. Layer 3: Caller Cohort Analysis

Example:

```text
POST /v1/shipments
  - partner_erp_old_sdk: validation 422 rose from 1% -> 35%
  - partner_erp_new_sdk: validation 422 steady at 1%
  - internal_worker: 422 steady at 0%
```

This signal suggests **incompatibility between old clients and the API candidate**. To decide between rollback and partner support:

1. Compare spike timing with API/SDK releases.
2. Inspect `violations.code`, field paths, and schema changes.
3. Replay **old-client request fixtures** against baseline and candidate.
4. If previously contract-valid requests are rejected, treat it as a provider regression; do not blame partners by default.
5. If clients actually send out-of-contract payloads, help fix/guide them without loosening validation in ways that compromise security or business integrity.

Open **partner-specific** details only in authorized investigation tools, without turning every partner ID into a metric label.

### 11.4. Layer 4: A Specific Request/Operation

When investigating one case, look up by **request ID/trace ID/operation ID** through authorized data. A detail view might display:

```text
Request: req-7731
Operation: createShipment
Auth result: VERIFIED, caller cohort=partner_erp
Route: POST /v1/shipments
Gateway: timeout after 5s
Shipping API: DB transaction committed
Outbox: operation OP-731 recorded
Carrier worker: awaiting reconciliation
Consumer observation: 504
Business outcome: UNKNOWN_OUTCOME
Next action: query OP-731 / reconciliation, do not blind retry
```

Do not display `"DB transaction committed"` merely because of an `"executing INSERT"` log. Commit proof must come from trustworthy transaction/outbox/state records or reconciliation queries.

### 11.5. Do Not Mix Overview Panels with Operational Secrets

A product manager dashboard might only need error rates by operation and caller group—no log bodies, account IDs, or internal infrastructure locations. Higher-privileged production investigators can view redacted traces/logs. **Observability data access controls must reflect the sensitivity of each layer.**

## 12. Triage Workflow: From Symptom to Verification

### 12.1. Initial Decision Tree

```mermaid
flowchart TD
    A["Receive alert / consumer error report"] --> B{"HTTP response present?"}
    B -->|"No"| C["Inspect DNS/TLS/client timeout/network/edge"]
    B -->|"Yes"| D{"HTTP class?"}
    D -->|"4xx"| E["Check contract/auth/quota/state by operation and caller"]
    D -->|"5xx"| F["Check gateway/app/dependency, saturation and deploy"]
    D -->|"2xx"| G["Check business terminal outcome, degraded/stale and latency"]
    C --> H["Attach request/trace/operation correlation"]
    E --> H
    F --> H
    G --> H
    H --> I["Compare scope: route, caller, region, version, time"]
    I --> J["Form cause hypothesis from evidence"]
    J --> K{"Risk of data/permission/side-effect impact?"}
    K -->|"Yes"| L["Halt further side effects, preserve evidence, reconcile"]
    K -->|"No"| M["Apply controlled load shedding/fix"]
    L --> N["Verify recovery and record findings"]
    M --> N
```

This tree is only a **starting point**; an incident can have multiple simultaneous causes—for instance, new validation causing retries that clog queues and trigger 503s.

### 12.2. Step 1 — Verify Whether There Is an Incident and Who Is Impacted

Gather:

- Start, peak, and drop times of signals.
- Error rates and counts by route/method, status, and error family.
- Traffic denominator in the same window; watch for low request volumes.
- Affected caller cohorts, SDK/versions, and regions/release rings.
- Recent deploy, config/secret/feature flag changes, or related upstream incidents.

Ask control questions: Are **other endpoints sharing the same dependency** failing? Do **stable and canary** have the same rates? If only canary fails right after rollout, that is strong evidence of a regression, though the exact faulty change still needs confirmation.

### 12.3. Step 2 — Check Evidence Closest to the Cause

Example `POST /v1/shipments` returning 503:

1. Did the gateway receive 503 from the app or generate 503 itself when upstream was unavailable?
2. Did the Shipping API exceed its request deadline, exhaust pools, open a circuit breaker, or hit a carrier adapter error?
3. Do carrier adapter logs show connection timeouts, TLS errors, HTTP 5xx, HTTP 429, or slow body reads?
4. Do dependency metrics correlate with the spike?
5. Did a retry policy change amplify load on the carrier?
6. Did requests commit yet lose their responses, requiring reconciliation?

**Do not change retry/timeout/scaling settings before knowing which mechanism is driving load**, except emergency containment steps to protect data and availability per runbook.

### 12.4. Step 3 — Choose Actions by Consequence

| Evidence | Measures to consider | What not to do |
| --- | --- | --- |
| Old SDK sends field no longer accepted due to provider contract change | Halt breaking rollout or restore compatibility; contact consumers | Blame the SDK when requests comply with the old contract |
| Mass expired tokens after rotation | Check issuer/audience/JWKS cache/clocks and rotation plan | Disable verification or open permissions to clear 401s |
| One caller hitting 429 within quota policy | Guide backoff, inspect traffic/retries, adjust quota via policy | Scale infinitely or disable quotas arbitrarily |
| 503 from full queue | Backpressure, limit new intake, safely scale/recover consumers | Return 202 for jobs not durably persisted |
| Rising carrier timeouts | Check dependency, circuit breakers/retry budgets, contact provider | Retry non-idempotent POST until success |
| DB committed yet gateway timed out | Look up operation/idempotency and reconcile | Claim uncommitted solely because 504 arrived |
| Cross-tenant response from cache | Stop serving bad content, revoke/purge per runbook, handle security incident | "Wait for TTL expiry" while data leaks |
| Rising 404s from odd URI scans | Rate-limit/abuse protection and keep monitoring | Page the whole team as a database outage without evidence |

### 12.5. Step 4 — Verify After Action

After rollback/fix/capacity change:

- Did error rates by **route and caller cohort** truly decrease?
- Are `UNKNOWN_OUTCOME` statuses, backlogs, DLQs, and FAILED operations resolved?
- Are any users/partners still impacted even though overall 5xx returned to normal?
- Are there duplicate side effects, corrupt records, or exposed data needing reconciliation/remediation?
- Does telemetry record the verified cause accurately?
- Which runbooks and contract tests need updates?

**"5xx dropped" does not mean the incident is closed** if operations with uncertain outcomes or bad data remain.

## 13. Scenario A: Sudden 422 Spike in Only One Caller Group

### 13.1. Observed Data

In the 30 minutes after a new API release:

| Segment | Baseline `422` | Candidate `422` | Characteristic |
| --- | ---: | ---: | --- |
| `POST /v1/shipments` + old ERP SDK | 1% | 38% | Missing `warehouseId` |
| `POST /v1/shipments` + new ERP SDK | 1% | 1.2% | Includes `warehouseId` |
| `GET /v1/shipments/{id}` | 0.2% | 0.2% | Unchanged |

Old SDK request under the supported contract:

```json
{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17"
}
```

New provider requires `warehouseId`:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "violations": [
    {"path":"/warehouseId","code":"REQUIRED_FIELD"}
  ]
}
```

### 13.2. Classification

```text
operation         = POST /v1/shipments
caller_group      = partner_erp_old_sdk
http_status       = 422
error_family      = validation
error_code        = REQUIRED_FIELD
suspected_cause   = request_contract_regression
confirmed_cause   = (not yet concluded)
```

If `warehouseId` was optional in the public contract before release and became mandatory in the same version afterward, this may be a **provider breaking change**. Verify with spec revisions, old-client fixtures, and change timestamps. Do not merely order "all partners must upgrade their SDK immediately" when the supported contract does not allow the change.

### 13.3. Actions

1. Stop expanding the canary for the new validation.
2. Run old-client contract tests against the candidate.
3. Determine whether legacy behavior can be maintained **business-safely**; if `warehouseId` cannot be safely inferred, versioning/migration is needed rather than an arbitrary default.
4. Notify affected consumers via registered channels.
5. Monitor `422` by route, caller cohort, and violation code after the fix.

**Lesson:** a spike in `4xx` can be a **provider-induced contract incident**, not "the client sent a bad request" in terms of responsibility.

## 14. Scenario B: One Partner's 429 or Service-Wide 503?

### 14.1. Two Similar-Looking Symptoms

**Case 1:** A partner sends 5,000 requests/minute against a 1,000/minute quota. The API returns `429` for excess requests:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED"
}
```

**Case 2:** Multiple callers receive `503` because the shipment creation queue can no longer accept work:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/service-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "SERVICE_UNAVAILABLE"
}
```

Durations and codes are **examples**, not default retry schedules for real systems.

### 14.2. Diagnostic Matrix

| Signal | Points toward `429` policy | Points toward `503` capacity |
| --- | --- | --- |
| Affected callers | One/a few callers exceeding quota | Many callers, including below quota |
| Metrics | Rate-limit decisions rise per caller cohort | Queue depth/pool saturation rises |
| Status | `429` per policy | `503` as service is unavailable |
| Action | Backoff, quota review, control client retries | Backpressure, drain backlog, capacity/recovery |
| Avoid | Immediate tight-loop retries | ACKing `202` when job is not persisted |

**Do not rely solely on status codes:** Some gateways use different statuses per contract, or `503` may stem from maintenance rather than overload. Cross-check reason codes and saturation/dependency evidence.

### 14.3. Do Not Let Retries Turn One Caller into a DoS Source

An SDK receiving `429` and retrying without backoff drives up quota violations. If the service also retries `503` to the carrier without limits, load cascades. Track:

- Attempts per logical operation.
- Percentage of requests retried and actual delay vs. guidance.
- Queue depth, connection pools, and dependency request rates.
- Operations finally completed vs. still uncertain.

Operationally, a **high retry rate** is a symptom requiring analysis; do not simply raise quotas or scale without examining feedback loops.

## 15. Scenario C: GET 404 Spike—URI Scanning or Broken New Route?

### 15.1. Two Different Possibilities

For example, `404` jumps from 100 to 20,000/hour:

- **Possibility A:** requests hit out-of-contract URIs like `/admin`, `/.git`, `/wp-admin`; unauthenticated sources are scanning the service.
- **Possibility B:** an old mobile app calls `GET /v1/shipments/{id}`, yet a new gateway routes only `/v2`; requests **valid under the old contract** receive 404.

Looking only at total 404s cannot distinguish these two cases.

### 15.2. Classifying by Whether a Route Matched

At the gateway/router, record:

```text
route_match = matched | unmatched
http_route  = "/v1/shipments/{shipmentId}" | "_unmatched"
caller_type = verified_partner | anonymous
status     = 404
```

When no route matches, **do not replace `http_route` with the raw path** so you avoid generating metric series for every scanned URL. In protected logs, filtered/truncated paths can be kept when needed for forensics while ensuring no tokens/PII are logged.

### 15.3. Evidence-Based Decisions

| Evidence | Hypothesis | Action |
| --- | --- | --- |
| `_unmatched` 404 rises, anonymous callers, strange paths | Scanner/probing | Abuse protection, monitor |
| `/v1/shipments/{id}` 404 rises for old clients post-deploy | Route/contract regression | Compare routing baseline, rollback/fix compatibility |
| Matched route, valid caller, missing ID | Normal resource not found or data drift | Verify lifecycle/data mapping |
| Matched route, tenant B repeatedly requests tenant A IDs | Possible cross-scope probing | Monitor security, do not leak existence |

**Exclude scanner 404s from the availability SLI of valid operations**, while still monitoring abuse if it consumes capacity or indicates an attack.

## 16. Scenario D: 504 After Commit — HTTP Error, Uncertain Business Outcome

### 16.1. Timeline

```mermaid
sequenceDiagram
    autonumber
    participant C as Partner ERP
    participant G as Gateway
    participant A as Shipping API
    participant D as Shipment DB
    C->>G: POST shipment, idempotency key K
    G->>A: Forward request
    A->>D: Commit shipment SHP-9027
    D-->>A: COMMIT success
    Note over G,A: Gateway deadline expires before response arrives
    G-->>C: 504 Gateway Timeout
    A-->>G: 201 Created (too late)
    C->>G: Retry same intent/key K
    G->>A: Forward retry
    A->>D: Lookup idempotent result
    D-->>A: Existing shipment SHP-9027
    A-->>C: Replay result per contract
```

The final `A-->>C` arrow simply summarizes that the response passes back through the gateway. Exact `504`/`201` behavior depends on deadlines and network timing; the critical point is that **the client saw an error while the server committed**.

### 16.2. Three Non-Matching Counts

```text
HTTP attempts:                    2
HTTP 5xx observed by client:      1
Logical create operations:        1
Shipments successfully created:   1
Duplicate shipments:              0
```

Looking only at HTTP 5xx, a team might conclude "shipment creation failed." Looking only at DB success, a team might ignore the timeout experienced by the client. Monitor **both request reliability and operation correctness**.

### 16.3. Why an Uncertain State Is Needed

If the idempotency result cannot be retrieved due to a DB error, the caller may not know whether the shipment was created. In that case:

- Do not advise the client to submit a new request with a different key right away.
- Record **UNKNOWN_OUTCOME** or an equivalent state.
- Query operations/shipments by business reference once the system recovers.
- Reconcile with the carrier/outbox before confirming final failure.
- Bound and monitor the count of unresolved operations.

A mature observability system shows **which team owns the unknown outcomes list**, not just the 504 count.

## 17. Alerting: Which Signals Should Wake On-Call vs. Stay on Dashboards?

### 17.1. Alert on Impact, Not Every Error Line

A useful alert must include:

- **Measurement condition:** metric, denominator, operation/region/caller cohort, and window.
- **Severity:** impact on customers, data, permissions, or contracts.
- **Owner:** who evaluates it first.
- **Runbook:** initial steps to bound scope and verify hypotheses.
- **Recovery criteria:** conditions to resolve the alert and handle remaining fallout.

Do not configure "page on-call for every HTTP 500" on high-traffic APIs. Conversely, a **cross-tenant data leak** or **duplicate payment** may warrant immediate urgent response **from a single verified occurrence**.

### 17.2. Alert Table by Operation and Consequence

| Signal | Alert type | Conditions to consider | Initial action |
| --- | --- | --- | --- |
| `POST /v1/shipments` 5xx ratio rises | Availability / operations | Sufficient error rate and volume or SLO burn rate exceeded | Triage by route, dependency, deploy |
| 422 rises in old SDK cohort | Contract regression | Spike vs. baseline post-release | Compare schema/SDK fixtures and rollout |
| 401 spikes across callers | Identity/config | Correlated with key rotation/issuer change | Check config, issuer, JWKS, clocks |
| 429 rises for one caller | Traffic management | Sustained quota breach, retry storm | Check backoff, entitlement, notify |
| 503 + queue saturation | Capacity | Queue depth/age exceeds budget | Backpressure, worker recovery |
| Unknown outcomes over threshold or overdue | Data integrity | Operations awaiting reconciliation past deadline | Query source and reconcile |
| Webhook invalid signature spike | Security/integration | Spike by sender/key rotation | Check secret/canonicalization and abuse |
| Webhook processing lag rises | Workflow reliability | Terminal outcomes slower than SLO | Worker/queue/dependency triage |
| Cache stale exceeds allowance | Data freshness | `asOf`/version beyond business freshness bound | Invalidation/revalidation |
| Verified cross-tenant response | Security incident | One verified violation | Containment, incident response |
| Duplicate money/order side effect | Data integrity | One disallowed violation | Halt duplicate processing and reconcile |

Quantitative thresholds (error rates, minutes, queue depth) should be based on **real system traffic, SLOs, and business impact**. There is no universal "5% over 5 minutes" threshold safe for every operation.

### 17.3. Rate-Based Alerts Must Account for Small Samples

Suppose an endpoint has only 2 requests in 10 minutes and 1 errors. The error rate is **50%**, yet its statistical significance differs from 5,000 errors out of 10,000 requests. Therefore:

- Combine **minimum request counts**, error budgets, or absolute error counts.
- Use scoped synthetic probes for very low-traffic operations when appropriate.
- Never suppress a critical security failure just because sample count is small.
- When traffic is 0, do not treat error rate as 0 to declare the endpoint healthy; a separate **absence of expected traffic** alert may be needed.

### 17.4. Illustrative PromQL Query Example

Assuming counter `api_http_requests_total` is deployed with labels `service`, `method`, `route`, `status_class`:

```promql
sum(
  rate(api_http_requests_total{
    service="shipping-api",
    method="POST",
    route="/v1/shipments",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(api_http_requests_total{
    service="shipping-api",
    method="POST",
    route="/v1/shipments"
  }[5m])
)
```

This is an **example of the HTTP 5xx attempts ratio over a 5-minute window**, not a complete SLO query. You must:

- Verify metric/label names match the actual collector.
- Handle zero denominator / no data per alert policy.
- Exclude non-SLI traffic consistently in both numerator and denominator filters.
- If metrics are sampled, **do not assume the rate represents full traffic**.
- Do not add gateway and API layers together as two independent consumer calls.

Example grouped by endpoint:

```promql
sum by (method, route) (
  rate(api_http_requests_total{
    service="shipping-api",
    status_class="5xx"
  }[5m])
)
```

The second query shows **5xx per second by operation**, not a ratio since there is no denominator. Mark this distinction clearly on dashboards so viewers do not misinterpret it.

### 17.5. Alerting on Logical Operations Differs from HTTP Alerts

If the system exposes `api_operation_outcomes_total`, track:

- How many accepted operations fail to reach a terminal state before deadline?
- How many operations fail terminally in the domain?
- How many operations sit in `UNKNOWN_OUTCOME`, and what is the maximum age?
- Are there any verified duplicate side effects?

An API with good HTTP availability yet a **high worker failure rate** must alert via **workflow SLIs**. Do not wait for an HTTP `5xx` to appear when all POST requests return `202`.

## 18. Test Matrix for Instrumentation and Error Classification Logic

### 18.1. Why Does Observability Also Need Contract Tests?

If the API executes properly yet instrumentation is buggy, operations may:

- Miss a 503 on an endpoint.
- Attribute tenant A's errors to tenant B.
- Treat 202 accepted as business success.
- Count three retries as three failed orders.
- Log bearer tokens or PII.
- Generate millions of metric series from path IDs.
- Page the wrong team because a mapper uses status instead of root-cause evidence.

Therefore, the observability test matrix must verify the **telemetry emission path and classification logic**, not just HTTP responses.

### 18.2. Per-Axis Test Matrix

| ID | Scenario | Assertion to verify | Priority |
| --- | --- | --- | --- |
| `OBS-01` | GET matched route with different IDs | Same `http.route` template, no raw ID in metrics | P0 |
| `OBS-02` | POST and GET on same path | Split by HTTP method/operation | P1 |
| `OBS-03` | Unmatched URI returns 404 | `route_match=unmatched`, no unbounded path labels | P0 |
| `OBS-04` | Traffic in staging and production | Metrics do not mix production with staging | P1 |
| `OBS-05` | 201/202/204 across operations | Do not treat all 2xx as business complete | P0 |
| `OBS-06` | Request without token | Caller recorded as anonymous/unverified | P0 |
| `OBS-07` | Self-declared `X-Partner-Id` header with another caller's token | Do not trust unverified caller identity | P0 |
| `OBS-08` | Verified partner in old cohort | Trusted cohort label, no raw tenant ID | P1 |
| `OBS-09` | Recording metric with shipment/order ID | Test rejects raw resource ID as label | P0 |
| `OBS-10` | Request/response contains email, address, token | Logs/traces store no raw secrets/PII outside policy | P0 |
| `OBS-11` | 401 from expired token | `authn` error family, not tagged DB outage | P1 |
| `OBS-12` | 403 per cross-tenant policy | `authz` family, response leaks no existence beyond policy | P0 |
| `OBS-13` | 404 from unmatched route | Distinguished from valid-route resource not found | P1 |
| `OBS-14` | 404 from missing resource | Not treated as transport failure | P1 |
| `OBS-15` | 409 from business state | `business_conflict` family, action not infinite retry | P1 |
| `OBS-16` | 412 from stale ETag | `concurrency` family, state not overwritten | P1 |
| `OBS-17` | 422 from request contract | Appropriate `error.code`/violation type, no body dump | P1 |
| `OBS-18` | 429 from single caller quota | Distinguished from 503 capacity | P1 |
| `OBS-19` | 503 from full worker queue | Records failure layer/capacity matching evidence | P0 |
| `OBS-20` | 503 from carrier dependency timeout | Records dependency family, does not declare carrier down | P1 |
| `OBS-21` | 504 at gateway after app committed POST | HTTP attempt fails, logical outcome unknown/succeeded per evidence | P0 |
| `OBS-22` | DNS/TLS/connection reset | No fake HTTP status treated as standard | P1 |
| `OBS-23` | Single request emits three exception logs | Request counter increments once at owning point | P1 |
| `OBS-24` | Two retries of same idempotency key | HTTP attempts=2, logical operation=1 per policy | P0 |
| `OBS-25` | 202 accepted, worker later FAILS | Both HTTP 2xx and operation failure recorded | P0 |
| `OBS-26` | 202 accepted, worker still pending | Pending operation/age measured, not counted terminal success | P0 |
| `OBS-27` | GET returns valid stale ETA | Degraded metric/freshness flag accurately reflected | P1 |
| `OBS-28` | GET requires fresh yet dependency fails | No fake business success metric emitted | P0 |
| `OBS-29` | Unknown error family | Classified `unknown` with investigation evidence kept | P1 |
| `OBS-30` | Trace loses span due to sampling | Request metrics still reflect unsampled traffic | P1 |
| `OBS-31` | Forged/invalid trace context header | Ingress applies trust policy, creates no unbounded labels | P0 |
| `OBS-32` | Async operation across queue | Has operation ID/correlation or appropriate trace links | P1 |
| `OBS-33` | Cohort has 2 requests and 1 error | Dashboard shows both 50% rate and sample count | P1 |
| `OBS-34` | 0 traffic on normally active operation | No-data/absence handled separately, not "0% error = healthy" | P1 |
| `OBS-35` | 5xx concentrated on rare POST | Route-breakdown dashboard catches it, not masked by GET | P0 |
| `OBS-36` | 422 rises post-canary in one SDK cohort | Alert/triage compares before/after candidate | P1 |
| `OBS-37` | 401 spikes across callers after JWKS rotation | Evidence of identity/config and triage path | P0 |
| `OBS-38` | Duplicate webhook retry | Single logical event not counted as multiple business successes | P0 |
| `OBS-39` | Cross-tenant data leak via cache | Signal, containment, and security incident path triggered | P0 |
| `OBS-40` | Worker creates duplicate payment | Business integrity alert independent of HTTP status | P0 |
| `OBS-41` | API rollout then rollback | Release ring/version metrics support comparison | P1 |
| `OBS-42` | Error path returns Problem Details | Stable public code, internal cause not leaked | P1 |
| `OBS-43` | Many invalid webhook signature requests | Security metrics preserved and secrets not logged | P0 |
| `OBS-44` | `UNKNOWN_OUTCOME` operation past deadline | Alert names owner and reconciliation workflow | P0 |
| `OBS-45` | Error-code mapping change | Contract/consumer tests catch incompatibilities | P1 |
| `OBS-46` | Metrics backend temporarily unavailable | Telemetry failure does not break primary requests or leak data | P1 |
| `OBS-47` | Cardinality rises after adding new label | Metric series budget/limit and alert tested | P1 |
| `OBS-48` | Log retention expires | Audit/forensic policy and deletion complied with | P1 |
| `OBS-49` | Canary has low errors yet security violation | Hard gate stops rollout without waiting for 5xx threshold | P0 |
| `OBS-50` | Data still inconsistent after 5xx drops | Incident stays open until business reconciliation | P0 |

### 18.3. Testing Denominators and Retry Semantics

An integration test intentionally sends:

```text
10 successful GET /v1/shipments/{id}
 2 POST /v1/shipments:
   - Attempt 1: gateway returns 504 after server commit
   - Attempt 2: retry same key, replay response succeeds
 1 unmatched route request returning 404
```

Expectations:

- GET attempts = 10 in group `GET /v1/shipments/{id}`.
- POST attempts = 2 in group `POST /v1/shipments`; 5xx observed HTTP attempts = 1 if the first request is recorded accurately at the gateway measurement point.
- Logical shipment creations = 1; duplicate creations = 0.
- Unmatched 404 does not increment the matched GET shipment detail request count.
- No metric label contains shipment ID, full path, or idempotency key.
- If the operation is still unreconciled at observation time, there must be an **unknown outcome** state/metric that changes to terminal only upon evidence.

**Do not require the same request to increment at both gateway and API and then add both counters as two user calls.** Define a **primary measurement point** for the SLI and use other layers as diagnostic signals.

### 18.4. Testing Log Redaction with Safe Fixtures

Using **synthetic test-generated** tokens/secrets, send requests containing marker strings:

```text
Authorization: Bearer TEST_TOKEN_DO_NOT_LOG_7731
X-Api-Key: TEST_API_KEY_DO_NOT_LOG_7731
name: "PERSONAL_DATA_TEST_MARKER_7731"
```

After the test, scan logs/traces/export payloads to confirm sensitive markers **never appear outside permitted redacted cases**. Never use production credentials or real PII as test data. If telemetry leakage is found, treat it as an observability pipeline security bug, not merely a log formatting flaw.

## 19. Gherkin: Testing Error Classification by Operation, Caller, and Consequence

```gherkin
Feature: Classifying and acting on Shipping API errors

  Scenario: Do not create metric series per shipment ID
    Given GET /v1/shipments/SHP-9027 succeeds
    And GET /v1/shipments/SHP-9028 succeeds
    When telemetry is exported from the server
    Then both requests belong to route template /v1/shipments/{shipmentId}
    And no metric label contains a raw shipment ID

  Scenario: Unverified caller cannot self-assign partner name
    Given an HTTP request without a valid token
    And the request self-sends header X-Partner-Id set to partner-A
    When the gateway classifies the caller
    Then the caller is grouped as unverified per policy
    And is not treated as verified partner-A solely due to the header

  Scenario: 422 spikes after contract change
    Given old ERP SDK sends a body valid under the old contract
    And the candidate provider additionally requires warehouseId
    When the request goes through POST /v1/shipments
    Then the response reflects a validation error
    And metrics group by operation and old SDK cohort
    And triage links to the contract change under evaluation

  Scenario: Gateway timeout after POST commits
    Given backend commits shipment for idempotency key K
    And gateway returns 504 due to deadline expiry
    When operations inspects the request and operation
    Then the HTTP attempt is recorded as failed from client observation
    And the business result is not declared failed if already committed
    And retry is handled via idempotency/reconciliation

  Scenario: Export accepted yet worker fails later
    Given POST /v1/exports persisted a durable job and returned 202
    And the worker later finishes with FAILED
    When the dashboard computes results
    Then HTTP accept success and business operation failure are distinguished
    And the failed operation is recorded despite no new HTTP 5xx

  Scenario: Tenant B caller must not receive Tenant A data from cache
    Given tenant A issued GET and the cache holds a private representation
    And tenant B lacks permission to read the same resource
    When tenant B issues GET through edge cache
    Then no tenant A data appears in the response
    And security telemetry is sufficient for investigation under security policy

  Scenario: Do not use total error rate to hide an endpoint outage
    Given GET shipment has many successful requests
    And POST shipment has few requests yet half return 5xx
    When the dashboard displays Shipping API errors
    Then charts break down errors by method and route template
    And operators see the sample count for POST
```

These scenarios are **behavior-level test contracts**. They pass only when a runner implements executable steps, assertions against exporters/logs/DB, and isolated test data.

## 20. Runbook Template for Analyzing an Error Group

### 20.1. What Should a Runbook Answer?

An alert such as "`POST /v1/shipments` 5xx elevated" should link to a document containing:

1. **Signal name/meaning:** does it measure HTTP attempts or logical operations?
2. **Scope and severity:** route, caller cohort, region, SLO, and business impact.
3. **Evidence sources:** dashboards, logs, traces, and authorized DB/queue state queries.
4. **Common hypotheses:** queue full, carrier timeout, deployment config, DB connections.
5. **Safe verification commands/paths:** filtering with standardized tags, not arbitrary data-mutating commands.
6. **Approved mitigations:** rollback, intake throttling, closing feature flags, coordinating dependencies.
7. **What not to do:** retry non-idempotent POSTs, return 202 when jobs are not persisted, disable auth to clear 403s.
8. **Escalation triggers:** suspected data loss/leak, duplicate side effects, large unknown outcomes.
9. **Closure criteria:** errors drop, backlog/unknown outcomes resolved, business outcomes reconciled.

### 20.2. Example Runbook Template

```yaml
runbookId: SHIPPING-CREATE-5XX
title: "POST /v1/shipments - elevated 5xx"
signal:
  metric: "api_http_requests_total"
  service: "shipping-api"
  method: "POST"
  route: "/v1/shipments"
  statusClass: "5xx"
  scope: "eligible production HTTP attempts at trusted gateway"
owner:
  primary: "shipping-api-oncall"
  escalation: "sre-and-carrier-integration"
triage:
  - "Verify request volume, 5xx ratio and start time"
  - "Break down by caller cohort, region and release ring"
  - "Compare 429/503/504 and internal error code"
  - "Inspect traces and dependency timeout metrics"
  - "Check operation UNKNOWN_OUTCOME and queue backlog"
containment:
  - "Use approved rollback/feature-flag process if regression confirmed"
  - "Apply bounded backpressure if queue saturation is confirmed"
  - "Preserve idempotency/reconciliation for write attempts"
doNot:
  - "Do not disable authorization"
  - "Do not blindly replay non-idempotent writes"
  - "Do not ACK an operation not durably accepted"
resolvedWhen:
  - "HTTP error rate and latency recover to agreed baseline"
  - "Pending/unknown outcomes are reconciled or owned"
  - "No unaddressed business data integrity incident remains"
```

This is an **illustrative template**, not an actual runbook configured in any live system. In real use, add dashboard links, tracing tools, real owners, severity levels, production change approval procedures, and agreed SLO thresholds.

### 20.3. Separate Runbooks per Error Family

| Family | First runbook to open | What to avoid |
| --- | --- | --- |
| Validation | Contract/SDK compatibility | Dropping critical validation just to reduce 422s |
| Authentication | Token/JWKS/key rotation | Disabling signature checks |
| Authorization | Resource access policy | Loosening permissions without approval |
| Quota | Traffic/backoff/entitlement | Removing quotas without analyzing abuse |
| Capacity | Queue/DB pools/backpressure | Pushing more load onto a congested downstream |
| Dependency | Upstream status/network/timeout budget | Unbounded retries, ignoring idempotency |
| Business conflict | Domain state machine/reconciliation | Forcing state transitions just to cut 409s |
| Unknown outcome | Idempotency/state lookup/manual reconciliation | Marking FAILED before verifying whether committed |
| Security/privacy | Containment/audit/notification process | Waiting for dashboards to clear on their own |

## 21. Practice Exercise: Investigating Three Simultaneous Error Waves

### 21.1. Context

Shipping API has three client groups:

- **Old ERP:** uses SDK v1, creates shipments via `POST /v1/shipments`.
- **New ERP:** uses SDK v2, also creates shipments via the same operation.
- **Internal worker:** reads shipment info and handles reconciliation.

Between 10:00 and 10:15, operations observes:

| Group | Requests | 4xx | 5xx | Preliminary interpretation |
| --- | ---: | ---: | ---: | --- |
| Old ERP → POST shipments | 1,000 | 430 | 20 | 4xx rate jumped sharply |
| New ERP → POST shipments | 2,000 | 25 | 40 | 5xx rose slightly |
| Worker → GET shipments detail | 20,000 | 90 | 20 | High volume, relatively low errors |
| Anonymous → unmatched URIs | 50,000 | 49,900 | 5 | Signs of scanning |

Additionally:

1. At 09:58 a new build rolled out adding required validation on `warehouseId`.
2. Carrier provider reported rising latency starting at 10:06, causing many timeouts.
3. Shipment creation queue has built a backlog since 10:09.
4. The system has 13 logical operations in `UNKNOWN_OUTCOME`.
5. The overall dashboard across all requests makes it look like "the API only has a tiny 5xx rate."

### 21.2. Learner Tasks

1. Classify each group by **operation + caller cohort + status/error family**.
2. Why does including 50,000 scanner requests in the denominator mask the risk on POST?
3. Which group may be experiencing a **provider-induced breaking change**, and what evidence is needed to conclude it?
4. What data distinguishes 503s from queuing vs. 504s from gateway/carrier timeouts?
5. What process do the 13 `UNKNOWN_OUTCOME`s require before the team can declare the incident over?
6. Why should you not advise the ERP to retry POST with a **new idempotency key** merely because it got a timeout?
7. If `GET` succeeds yet returns an ETA from two hours ago, what indicator is needed beyond HTTP 2xx?
8. How should unauthenticated requests be represented without trusting client-sent partner name headers?
9. Propose three alerts needing on-call response and two signals suited for dashboards/scheduled review.
10. Design one log event and one trace annotation to diagnose carrier timeouts without leaking tokens, PII, or internal secrets.
11. If all 13 operations later turn out to have succeeded in business terms, should the 504 history be deleted from metrics?
12. If rolling back the code drops 422s yet the queue remains backed up and operations remain uncertain, can the incident be closed?
13. How do you distinguish one request attempt retried multiple times from multiple distinct shipment creation intents?
14. When reporting the incident to partners, which error codes/impacts/timestamps should be disclosed, and what internal details should be withheld?
15. Propose two contract/fault-injection tests so similar incidents do not recur.

### 21.3. Suggested Answers

**Questions 1–3:** Group by method/route template and **verified caller cohort**. Scanner traffic does not belong to a valid contract operation evaluated for SLOs. Old ERP's 422 rate suggests breaking validation, though baseline specs, request fixtures, and rollout timing must be checked before assigning blame.

**Questions 4–6:** Inspect edge/app/dependency traces, specific status/exception classes, queue depth, and commit states. Unknown outcomes must be reconciled by operation/idempotency key; an arbitrary new retry can create a second shipment if the first committed.

**Questions 7–10:** Track degraded/stale business observations, `asOf`, and freshness. Unverified callers are labeled anonymous/unverified. Alert by consequence: high POST 5xx, unknown outcomes past deadline, security/data issues. All logs/traces must redact credentials and sensitive identifiers.

**Questions 11–15:** HTTP 504 is **a real observed outcome** and must remain recorded for request reliability even if the business operation later succeeded. Do not close the incident while backlogs/unknown outcomes lack owners and clear statuses. Contract tests should cover old-SDK request compatibility, timeout after commit, and retries with the same idempotency key; fault tests can cover queue saturation and carrier latency.

## 22. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "5% API errors" is self-sufficient for action | Must know operation, caller, failure family, denominator, and consequences |
| "HTTP 4xx is the client's fault, not the server's." | A provider contract change can cause previously valid requests to be rejected |
| "HTTP 5xx proves the database is down." | Must check edge/app/dependency; do not guess root cause |
| "One failed request means one failed operation." | Retries and async flows make HTTP and business outcomes diverge |
| "202 means the work is done." | 202 only means accepted per contract; terminal state lies in the workflow |
| "200 means data is always fresh." | Responses can contain published stale data |
| "504 means the backend did not commit." | Timeouts can happen after commit; idempotency/reconciliation is needed |
| "Retrying POST after 503 is always safe." | Requires knowing idempotency, state, and retry budgets |
| "Error log count equals failed request count." | One request can emit many logs or zero logs |
| "Having a trace ID means all spans are present." | Sampling, context loss, and instrumentation gaps still occur |
| "Rising HTTP 404 means the website is broken." | Could be scanners, missing resources, or a route regression |
| "Route labels should contain full URIs for easy lookup." | Causes high cardinality and PII/token leakage risk |
| "Caller ID from request headers is trustworthy." | Needs verified identity; self-declared headers can be spoofed |
| "Put every tenant ID into metrics for analysis." | Cardinality and privacy issues; drill down via authorized logs |
| "ERROR severity proves an incident exists." | Must evaluate volume, impact, behavior, and other signals |
| "A 50% error alert is always more urgent than 1%." | Denominator and business severity determine urgency |
| "Once 5xx stops, the incident is over." | Backlogs, unknown outcomes, bad data, or leaks may remain |
| "Metrics alone suffice to find root cause." | Need traces, logs, dependency evidence, and reconciliation |
| "Logging full request bodies helps debug every error." | Risks leaking tokens, PII, and inflating costs |
| "Label 'carrier down' upon seeing one timeout." | Can state only the direct failure; root cause needs verification |
| "Adding a new metric carries no risk." | Metric labels, exporter failures, and retention also require testing |
| "If 422s are high, just loosen validation." | Can break contracts/security; must distinguish regressions |

## 23. Operational Checklist: Actionable Error Classification

### 23.1. Designing the Taxonomy and Data

1. **Every HTTP operation has a stable identifier**: method + route template, never raw URI.
2. **Trustworthy caller identity**: grouped from verified credentials, not self-declared headers.
3. **Separate error classes**: validation, authn, authz, business, quota, capacity, dependency, storage, deployment, transport, unknown.
4. **Public error contract and internal error taxonomy** have clear mappings; never leak sensitive details.
5. **Outcome states adequately express uncertain/pending**, without forcing every attempt into success/failure.
6. **Clear measurement units**: HTTP attempts, logical operations, and business outcomes separated.
7. **Metric labels have a budget/cardinality policy**, excluding resource IDs, tokens, or PII.
8. **Retention/access control** designed for logs, traces, metrics, audits, and forensic evidence.

### 23.2. Instrumentation and Verification

9. Gateway and backend have clear **measurement points/owners**, avoiding double-counting attempts.
10. HTTP statuses/error codes are classified consistently across service versions.
11. **Request IDs/trace contexts** are controlled at ingress with valid propagation.
12. Telemetry covers **queues, workers, dependencies, unknown outcomes, and degraded responses** where flows use them.
13. Async tracing uses links/correlation, without stretching HTTP spans inaccurately.
14. Sampling does not distort SLI denominators; critical requests remain investigable.
15. Tests ensure no logging of credentials, sensitive raw bodies, tokens, signing secrets, or PII outside policy.
16. Route normalization and cardinality bounds are tested before rolling out new labels.
17. Rare failures are tested: timeout after commit, non-durable queue, stale cache, webhook replay.
18. Metrics/traces are sufficient to distinguish proxy status from app/dependency outcomes.

### 23.3. Dashboards, Alerts, and Runbooks

19. Dashboards drill down **route → caller cohort → error family → trace/operation**.
20. Error rates always pair with **request count, time window, and eligible denominator**.
21. 4xx errors are grouped by contract/auth/quota/state; not lumped into service availability.
22. Alerts exist for **data integrity/security** independent of 5xx thresholds.
23. SLIs exist for async terminal completion, backlog, and unknown outcome age where needed.
24. Alerts define owner, runbook, threshold, and clear actions/escalation paths.
25. Runbooks require cause verification rather than asserting root cause from HTTP status.
26. **Approved** rollback/feature flag/capacity control mechanisms exist to reduce impact.
27. Post-incident reconciliation workflows exist to handle write commands with uncertain results.
28. Close incidents only once request health **and** remaining business consequences are resolved or owned.

## 24. Summary

**Classifying errors by endpoint, caller, and actionable cause** turns scattered HTTP numbers into useful operational intelligence. A solid API system needs to know **which operation** is affected, **which verified caller group** is impacted, and **which failure layer/error family** has supporting evidence—leading straight to the right owner, tests, runbook, or remediation measure.

Do not infer root cause from HTTP status alone, count logs as failed requests, treat `202` as business success, or conclude a `504` proves a write did not execute. Flows with retries, webhooks, and long-running jobs must distinguish **HTTP attempts, logical operations, terminal outcomes, and uncertain results needing reconciliation**. Caching, stale data, authorization, and consumer versions can also cause wrong API decisions even when the server returns 2xx.

Ultimately, **metrics show scope and trends, traces follow execution paths, logs supply per-request evidence, and business data confirms consequences**. Combining a consistent taxonomy, privacy protection, test matrices, per-operation/caller dashboards, and runbook-backed alerts helps integration teams **detect the right issues, prioritize the right consequences, and restore the exact API contract the parties rely on**.
