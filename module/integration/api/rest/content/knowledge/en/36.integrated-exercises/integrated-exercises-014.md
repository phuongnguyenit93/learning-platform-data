# Finalizing Documentation, Dashboards, Runbooks, and Evolution Plans

A **working** REST API is not yet **ready for handover and operations**. Frontend teams integrating with it need request/response contracts, pagination rules, retry guidance, and error meanings. When p95 latency spikes, on-call engineers need dashboards and alerts to pinpoint the bottleneck. When the database stalls or JWT signing keys rotate, responders need actionable runbooks rather than tracking down the code's author. When changing schemas or retiring old endpoints, developers need an evolution plan so active clients do not break.

This is an **integrated exercise** in module `INTEGRATION_API_REST`: designing REST APIs around resources, URIs, HTTP methods/status codes, pagination, caching, idempotency, OpenAPI, authentication/authorization, error handling, and testing in Java/Spring or an equivalent stack. You take an already-built API and finalize **four cohesive operational artifacts**: integrator documentation, observability dashboards, recovery runbooks, and a safe API evolution plan.

> **Success criterion:** Someone who did not write the API can read the docs to call it correctly; an on-call engineer unfamiliar with code internals can triage an incident; and legacy clients do not suddenly break during API upgrades.

The service names, URLs, data, and SLO targets here are **exercise assumptions**, not descriptions of a real production system or universal targets. You may substitute equivalent technology for Java/Spring as long as you prove the same contract and test evidence.

## 1. Problem Statement and System Context

### 1.1. Hypothetical System: Commerce Orders API

You are on the team owning `orders-api`. The service runs multiple instances behind an API Gateway, persists transactional data in PostgreSQL, optionally uses Redis for caching/rate limiting, and uses a message broker for asynchronous fulfillment. It calls `inventory-api` and `payment-api` over HTTP.

~~~mermaid
flowchart LR
    Client[Web / Mobile / Partner] --> GW[API Gateway]
    GW --> ORD[orders-api / Spring Boot]
    ORD --> DB[(PostgreSQL)]
    ORD --> CACHE[(Redis optional)]
    ORD --> INV[inventory-api]
    ORD --> PAY[payment-api]
    ORD --> OUT[(Outbox table)]
    OUT --> PUB[Outbox publisher]
    PUB --> MQ[(Message broker)]
    MQ --> W[Fulfillment worker]
    GW -. request metrics .-> OBS[Metrics / logs / traces]
    ORD -. telemetry .-> OBS
    W -. telemetry .-> OBS
~~~

The hypothetical system exposes these endpoints:

| Resource / action | Method and URI | Meaning |
| --- | --- | --- |
| Order list | `GET /v1/orders?limit=20&after=...` | Cursor-paginated list returning only authorized data |
| Order details | `GET /v1/orders/{id}` | Returns persisted order and status |
| Async order creation | `POST /v1/orders` | Accepts command, returns `202 Accepted` and operation monitor |
| Track command | `GET /v1/operations/{operationId}` | `PENDING`/`RUNNING`/`SUCCEEDED`/`FAILED` |
| Order cancellation request | `POST /v1/orders/{id}/cancellation-requests` | Creates cancellation request per business policy |
| Readiness / liveness | `GET /readyz`, `GET /livez` | For orchestrator health probes, not business APIs |

**Business invariants:** every order belongs to a tenant; users only read/modify authorized objects; one `Idempotency-Key` never creates two orders; if a worker already charged payment and then timed out, retries must never charge again. Operation resources must outlive disconnects so clients can query outcomes. `202` proves **durable acceptance**, not completion.

### 1.2. Problems to Solve

In the hypothetical current state:

1. OpenAPI lacks error examples, mixes `date-time` and ID formats, and omits cursor lifetime.
2. Frontend teams are unsure when to retry POST, risking duplicate orders or double charges.
3. Dashboards only show CPU, memory, and request counts—missing **SLO success rate**, p95/p99, dependency errors, queue lag, and stuck operations.
4. When `GET /v1/orders` returns `503`, on-call cannot tell whether the fault is at the gateway, connection pool, DB, or downstream timeout.
5. An upcoming change migrates list responses from `page/size` to cursors and adds a new status enum, with no transition policy for older clients.

This exercise does not ask you to rebuild the entire platform. You must **deliver verifiable artifacts and evidence** so others can inspect, deploy, and operate the API safely.

## 2. Four Mandatory Deliverables and Definition of Done

| Deliverable | Required documents / artifacts | Acceptance evidence |
| --- | --- | --- |
| **A. API documentation** | OpenAPI 3.1, Getting Started, authentication, pagination, errors, async/idempotency, cookbook, changelog | Spec lints/validates cleanly, contract tests pass, runnable `curl` examples |
| **B. Dashboard + alerts** | RED/SLI dashboard, dependency/queue panels, per-version breakdowns, error-budget/symptom alerts | Snapshots/metrics exports, metric queries, alert test, trace links |
| **C. Runbook** | At least 3 scenarios: 5xx/DB, 401/JWKS, backlog/202; triage, mitigation, rollback, comms | Tabletop/fault-injection drill, decision log, recovery timings |
| **D. Evolution plan** | Compatibility matrix, versioning/deprecation plan, canary rollout, migration/rollback, client notice | OpenAPI diff, old-client test, rollback strategy, release checklist |

**Minimum Definition of Done:** someone else can reproduce at least one happy path and three error paths from the docs; the dashboard surfaces an injected fault; the runbook includes executable steps and recovery verification; and the evolution plan identifies breaking-change risks while proving legacy clients keep working during transition.

To organize your submission, you may use this **suggested layout** (creating these exact files is optional):

~~~text
submission/
  api/
    openapi.yaml
    getting-started.md
    conventions.md
    error-catalog.md
    changelog.md
  observability/
    dashboard.json
    alerts.yaml
    evidence.md
  operations/
    runbook-orders.md
    incident-exercise.md
  evolution/
    compatibility-matrix.md
    rollout-plan.md
    client-notice.md
  tests/
    contract-results.md
    resilience-results.md
~~~

Never submit vague boilerplate like "check logs," "watch CPU," or "ensure backward compatibility." Every section must state **definitions, accountable roles, concrete actions, and pass/rollback criteria**.

## 3. Deliverable A — Complete Documentation for Integrators

### 3.1. Getting Started Guide

A new integrator should read in sequence:

1. **Base URL and environments:** e.g., `https://api.example.com/v1`, which issuer/audience staging vs. production uses; never embed real tokens or credentials.
2. **Authentication:** OAuth 2.0 access tokens via `Authorization: Bearer`, scopes `orders.read`/`orders.write`; distinguish `401` from `403`; warn against passing ID tokens instead of access tokens.
3. **Requests/responses:** JSON, `Content-Type`/`Accept`, HTTP codes, extracting request ID/trace ID, RFC 3339 UTC timestamps, string identifiers, money in minor units.
4. **Lists:** opaque cursor, `limit` default 20 max 100, deterministic sort `createdAt DESC, id DESC`, `nextCursor: null` at the end.
5. **Mutations:** mandatory `Idempotency-Key` on order-creation POSTs; scoped by tenant+operation, retry same payload; `202` returns monitor URI requiring backed-off polling.
6. **Errors:** Problem Details `application/problem+json` with `type`/`title`/`status`/`code`; `Retry-After` on `429`/`503` when provided.
7. **Permissions & limits:** access restricted to authorized resources, page limits, quotas, and CORS/CSRF rules matching the auth model.

Example order-creation request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 898cde2e-2f16-43ac-92c4-98d6634e7e00

{
  "items": [
    {"sku": "BOOK-42", "quantity": 2}
  ],
  "deliveryAddressId": "addr-12"
}
~~~

When the server commits the operation/outbox while work continues asynchronously:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op-603
Retry-After: 2
Cache-Control: no-store

{
  "id": "op-603",
  "state": "PENDING",
  "pollAfterSeconds": 2,
  "links": {"self": "/v1/operations/op-603"}
}
~~~

Once the worker finishes:

~~~http
GET /v1/operations/op-603 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "op-603",
  "state": "SUCCEEDED",
  "result": {
    "resourceType": "order",
    "id": "ord-603",
    "url": "/v1/orders/ord-603"
  }
}
~~~

**Crucial documentation note:** GET operation returns `200` even when `state=FAILED`, because `200` only means *reading the status* succeeded; clients **must inspect `state`** for the business outcome. If a `202` response is lost on the wire after server commit, clients retry with **the same idempotency key and payload** to retrieve the operation instead of blindly issuing a new command.

### 3.2. Client-Facing Status and Error Code Table

| HTTP | Scenario | Example `code` | What the client should do |
| --- | --- | --- | --- |
| `400` | Broken JSON or mistyped parameter | `INVALID_JSON` | Fix request syntax/types |
| `401` | Missing/expired/invalid access token | `INVALID_ACCESS_TOKEN` | Obtain valid token; bounded retry |
| `403` | Missing scope or object permission | `INSUFFICIENT_SCOPE` | Do not retry infinitely; request appropriate access |
| `404` | Order missing or hidden by authorization | `RESOURCE_NOT_FOUND` | Do not infer existence of other objects |
| `409` | Reused idempotency key with different payload; state conflict | `IDEMPOTENCY_CONFLICT` | Never reuse key for a different command |
| `422` | Schema valid yet values violate rules | `VALIDATION_FAILED` | Fix fields per `violations` |
| `429` | Quota/throttle exceeded | `RATE_LIMITED` | Wait `Retry-After` + jitter; avoid retry storms |
| `503` | Service/dependency temporarily unavailable | `DEPENDENCY_UNAVAILABLE` | Bounded retry respecting idempotency |

RFC 9457 error example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/validation",
  "title": "Invalid input data",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be greater than 0."
    }
  ]
}
~~~

Ensure body `status` matches the **HTTP status**, noting that `code` and `violations` are API extensions. Messages must never leak bearer tokens, raw SQL/stack traces, tenant info, or unauthorized data. `401` Bearer failures must emit a `WWW-Authenticate` challenge alongside Problem Details JSON.

### 3.3. OpenAPI 3.1: Testable Contract Excerpt

This is a **compact, self-contained OpenAPI snippet** illustrating `POST`, operation monitor, security, schemas, and core errors. Full submissions must also document `GET /v1/orders`, `GET /v1/orders/{id}`, all responses, and tests verifying parity with the implementation.

~~~yaml
openapi: 3.1.0
info:
  title: Commerce Orders API
  version: 1.0.0
servers:
  - url: https://api.example.com
security:
  - bearerAuth: []
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Accept asynchronous order creation command
      description: |
        Requires Idempotency-Key for every logical command.
        Returns 202 after durably persisting operation and outbox.
        Does not guarantee the order is already confirmed.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '202':
          description: Command accepted, not yet complete
          headers:
            Location:
              description: URI to operation monitor
              schema: {type: string}
            Retry-After:
              description: Suggested seconds before next poll
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '409':
          description: Idempotency conflict or business conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '422':
          description: Invalid data
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
  /v1/operations/{operationId}:
    get:
      operationId: getOperation
      summary: Read command progress
      parameters:
        - name: operationId
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Operation resource exists and caller may view it
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '404':
          description: Not found or outside caller's visible scope
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [items, deliveryAddressId]
      properties:
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            additionalProperties: false
            required: [sku, quantity]
            properties:
              sku: {type: string, minLength: 1, maxLength: 64}
              quantity: {type: integer, minimum: 1, maximum: 1000}
        deliveryAddressId: {type: string, minLength: 1}
    Operation:
      type: object
      required: [id, state]
      properties:
        id: {type: string}
        state:
          type: string
          enum: [PENDING, RUNNING, RETRYING, SUCCEEDED, FAILED]
        pollAfterSeconds: {type: integer, minimum: 1}
        result:
          type: object
          properties:
            resourceType: {type: string}
            id: {type: string}
            url: {type: string}
        links:
          type: object
          properties:
            self: {type: string}
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
~~~

In the OpenAPI spec above, `type: http` / `scheme: bearer` describes HTTP Bearer transport; **it does not enforce JWT issuer, audience, or scope validation**. The resource server must validate signatures/claims and policies; complete submissions should document scopes in prose and/or an OAuth2 security scheme matching real flows. Clarify that `Operation.result` appears only on success, detailing the `state`–`result`–`error` relationship. Because this snippet omits full error cases intentionally, **do not treat it as a production-complete OpenAPI spec**.

### 3.4. Technical Conventions to Document Beyond Schemas

For lists, standardize one contract:

~~~http
GET /v1/orders?limit=20&status=CONFIRMED HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "data": [
    {
      "id": "ord-603",
      "createdAt": "2026-11-18T09:15:30.123Z",
      "status": "CONFIRMED",
      "totalMinorUnits": 350000,
      "currency": "VND"
    }
  ],
  "hasNext": false,
  "nextCursor": null
}
~~~

- **Pagination:** `limit` default 20, max 100; `after` is an integrity-checked opaque token bound to tenant/filter/sort that clients must not edit. The final page returns `data: []` if empty and `nextCursor: null`—never HTTP `404` for an empty page.
- **Sorting:** `createdAt DESC, id DESC` with deterministic tiebreaker. Cursors do not guarantee a snapshot under concurrent mutations; document eventual consistency and filter behavior.
- **Dates/times:** `createdAt` is an RFC 3339 UTC string with `Z` and millisecond precision; `deliveryDate` is a calendar date `YYYY-MM-DD`, never coerced to `00:00 UTC`.
- **Numbers:** IDs are strings even if DB uses `BIGINT`; money uses `totalMinorUnits` paired with `currency`, specifying JavaScript-safe ranges and avoiding `double` arithmetic.
- **Null vs. omitted:** `note: null` means no note if schema marks it nullable. For `PATCH application/merge-patch+json`, *omitted key* preserves value while `null` removes the member per RFC 7396. Distinguish from JSON Patch and PUT.
- **Concurrency:** `ETag`/`If-Match` and `412 Precondition Failed` on updates needing lost-update protection; read caches document staleness commitments.
- **Retries:** `429`/`503` emit `Retry-After` when helpful; clients use backoff+jitter, retry budgets, and idempotency; `202` must not trigger immediate POST retries.

### 3.5. CLI Guide for Integrators

Sample `curl` commands use **test tokens** from environment variables—never hardcode real tokens in docs:

~~~bash
# ACCESS_TOKEN is a valid test token obtained from a secret manager.
curl --fail-with-body -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Accept: application/json" \
  "https://api.example.com/v1/orders?limit=20"

curl -i -X POST "https://api.example.com/v1/orders" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: test-order-603-v1" \
  -d '{"items":[{"sku":"BOOK-42","quantity":2}],"deliveryAddressId":"addr-12"}'
~~~

These samples work only once test APIs, permissions, and fixtures are provisioned; **never run POST against production without permission to create real orders**. Never instruct integrators to run `curl -v` and paste raw output containing `Authorization` headers into public issues. Examples should include expected requests/responses, common errors, and how to confirm operation state.

### 3.6. Testing Documentation, Not Just "Reading That It Looks Right"

Submissions must include these checks:

1. **Syntax/lint:** valid OpenAPI, all `$ref`s resolve, unique `operationId`s, consistent schemas/statuses.
2. **Contract:** validate docs examples against schemas; verify real `202` responses include `Location` and operation body; `application/problem+json` body `status` matches HTTP status.
3. **Security:** `401` missing token, `403` missing scope, `403`/`404` on cross-tenant access, zero owner/token leaks.
4. **Async:** repeated POST with same key/payload does not create two orders; same key/different payload returns `409`; worker failures produce clear operation error states.
5. **Usability:** another person uses Getting Started to call the test API without asking the author; record any guesswork and fix it.

A syntactically valid OpenAPI file is never enough. **Implementation and gateway** must emit the documented HTTP statuses, content types, CORS, auth, and schemas. Any discrepancy must be resolved by fixing the code or updating docs via **deliberate approved review**—never silently "adjust docs to match a bug."

## 4. Deliverable B — Dashboards That Prove Service Quality

A dashboard showing only CPU, memory, and total `200`s cannot diagnose an API. Start from the product questions to answer, then pick **SLIs (Service Level Indicators)** and supporting metrics. Dashboards should drill down from client impact to dependencies rather than forcing responders through 12 tabs to detect an incident.

### 4.1. Defining SLIs/SLOs Before Building Charts

Illustrative **SLOs** for `GET /v1/orders`:

| SLI / SLO | Description | Illustrative target |
| --- | --- | --- |
| **Availability SLI** | Ratio of **eligible** requests served successfully per policy | 99.9% over a 30-day window |
| **Latency SLI** | Ratio of eligible GETs completing within 500 ms, measured at ingress/gateway or server by fixed rule | 99% over 30 days |
| **Correctness** | Responses match tenant/schema and never create two orders for one logical command | Zero invariant violations tolerated |
| **Async completion** | Ratio of accepted operations reaching a terminal state within 60 seconds | 99% over 30 days |
| **Read projection** | Lag from event commit until projection is queryable | p99 below chosen threshold, tracked separately |

**Never blindly merge distinct SLIs into one number.** HTTP GET availability differs from operation completion rate: an API can keep returning valid `202`s while workers stall completely. High-severity failures like unauthorized access or double charges matter deeply even at tiny rates; averages alone conceal them.

The definition of **eligible requests** must live in dashboard docs and metric tests:

- Valid `2xx`/`3xx` responses count as `good` when meeting published criteria.
- System `5xx` and gateway `503`/`504` count as `bad`; measure at ingress/gateway as well, since failed requests may never reach app pods.
- Client `4xx` errors (e.g., `400`/`401`/`403`/`404`) are normally **excluded from availability** or tracked separately. However, `429` due to insufficient system capacity/quotas may count as `bad` or get its own SLI per product commitment. **Never automatically exclude `429` just to make SLOs look green.**
- Client-aborted requests, readiness probes, and internal traffic need explicit rules; never mix probes into user SLIs.
- When a route receives zero traffic in a window, record **insufficient data** rather than defaulting to 100% or 0% availability.

For a 99.9% 30-day availability SLO, the error budget is **0.1% of total eligible requests**. At uniform traffic, that corresponds to roughly **43 minutes 12 seconds** per 30 days; the time conversion is intuition only, since a request-based SLI consumes budget by **request count**. During traffic spikes, request-based budgets burn faster than minutes might suggest.

### 4.2. Required Dashboard Layout

<table>
<tr><th>Row / panel</th><th>Question</th><th>Required data</th></tr>
<tr><td>**Customer health**</td><td>Is the API healthy or burning SLO?</td><td>Traffic, availability, 5xx/429, latency p50/p95/p99, remaining error budget</td></tr>
<tr><td>**By route &amp; release**</td><td>Is only one endpoint or new version failing?</td><td>Route template, method, status class, deployment version/zone</td></tr>
<tr><td>**Dependencies**</td><td>Is slowness in app, DB, or downstream?</td><td>HTTP client duration/errors, DB pool active/pending/timeouts, query latency, retries/breakers</td></tr>
<tr><td>**Async workflow**</td><td>Do 202s reach terminal states?</td><td>Pending/running/stuck operations, completion latency, outbox age, queue lag, DLQ, retries</td></tr>
<tr><td>**Infrastructure / rollout**</td><td>Are pods lost or is a rollout failing?</td><td>Ready pods, restarts, CPU/heap/GC, thread pools, version, canary vs. baseline</td></tr>
<tr><td>**Deep investigation**</td><td>Which traces/logs explain p99?</td><td>Trace exemplars, request/trace IDs, sampled error/slow traces, runbook links</td></tr>
</table>

**Watch cardinality:** use route templates like `http.route=/v1/orders/{id}`, never concrete paths containing order IDs. Never put emails, access tokens, idempotency keys, customer IDs, or trace IDs into metric labels. Trace IDs belong in access-controlled logs and tracing backends.

### 4.3. Measuring with Spring Boot and Micrometer

With Spring Boot Actuator, HTTP server metrics typically emit via `http.server.requests`; exact Prometheus series names, tags, and histograms depend on Spring/Micrometer/registry versions. **Inspect the actual scraped metrics** rather than blindly pasting PromQL and assuming series names match.

Example enabling HTTP server histograms where supported:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
    tags:
      application: orders-api
~~~

`/actuator/prometheus` should only be scraped internally by Prometheus—**never exposed publicly on the Internet**. Spring/Micrometer may tag route templates as `uri` or use another metric name depending on registry. When adopting OpenTelemetry semantic conventions, `http.server.request.duration` exports with different names/units; keep dashboard mappings explicit and verify dashboards after instrumentation upgrades.

**Illustrative PromQL** for Micrometer Prometheus histogram `http_server_requests_seconds_bucket` with tag `uri`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",
      uri="/v1/orders"
    }[5m])
  )
)
~~~

When series units are seconds, 500 ms is `0.5`, not `500`. Aggregating histograms with `histogram_quantile` requires identical bucket boundaries and yields bucket-approximated quantiles. **Never average per-pod p95s**, as the mean of percentiles does not equal the global percentile across requests.

Example 5xx ratio per route:

~~~promql
sum(rate(http_server_requests_seconds_count{
  application="orders-api", uri="/v1/orders", status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api", uri="/v1/orders"
  }[5m])),
  0.000001
)
~~~

This is the **5xx ratio over all traffic on that route**, **not automatically the defined availability SLI**, because the denominator still includes unclassified `4xx` requests. Use this panel for triage without mislabeling it "Availability SLO" unless paired with eligibility filtering.

### 4.4. Explicit SLI Metrics Instead of Guessing from Status Codes

An auditable approach emits a custom counter from the gateway/app with two low-cardinality boolean tags:

~~~text
api_sli_requests_total{
  service="orders-api",
  route="/v1/orders",
  eligible="true",
  good="true"
}

api_sli_requests_total{
  service="orders-api",
  route="/v1/orders",
  eligible="true",
  good="false"
}
~~~

**This is a custom application metric you implement**, not a built-in Spring metric. Classification should happen at an observation point that sees ingress/gateway failures as well, not only requests reaching controllers; if combining multiple sources, prevent **double-counting** a request across gateway and app. Test `eligible/good` rules as part of your operational contract.

Five-minute good-request ratio:

~~~promql
sum(rate(api_sli_requests_total{
  service="orders-api", route="/v1/orders",
  eligible="true", good="true"
}[5m]))
/
clamp_min(
  sum(rate(api_sli_requests_total{
    service="orders-api", route="/v1/orders",
    eligible="true"
  }[5m])),
  0.000001
)
~~~

When traffic is zero, `clamp_min` prevents division by zero, yet **a zero result must not be interpreted as an outage**; dashboards and alerts must check minimum request volume or display "no data." Computing rolling 30-day SLOs requires proper metric retention and recording rules—never take a few 5-minute graph points as a 30-day figure.

### 4.5. Alerting on Symptoms and Error Budgets, Not Just CPU

Example alerts requiring runbooks:

| Alert | Suggested condition | Action |
| --- | --- | --- |
| **High error budget burn** | Elevated burn rate across both short and long windows with sufficient traffic | Page on-call, open dashboard/traces |
| **Latency SLO breach** | Ratio of GETs > 500 ms exceeds latency budget | Check DB/pools/downstreams and recent releases |
| **No healthy endpoints** | Ready pods drop to 0 | Check readiness, rollout, DB connectivity |
| **Queue age high** | Oldest event age exceeds threshold while API keeps returning 202 | Inspect consumers, DLQ, outbox publisher |
| **Operations stuck** | Many PENDING/RUNNING operations past deadline | Reconcile, inspect retry budget and workflow state |
| **JWT validation errors spike** | Surge in `401 invalid_token` by region or key rotation | Check issuer/JWKS/audience/clock skew |
| **Rate-limit spike** | `429` surge alongside traffic/retry spike | Check quotas, retry storms, client rollouts |

For a 99.9% availability SLO, **burn rate** equals `bad/eligible` ratio divided by `0.001`. A multi-window alert might require burn rate > **14.4x** over both 1-hour and 5-minute windows plus a minimum request threshold. This is an **illustrative SRE policy** to calibrate against your product, traffic, routing, and alert tolerance.

Model recording-rule alert assuming `api_sli_error_ratio_1h` and `api_sli_error_ratio_5m` are emitted per eligibility policy:

~~~yaml
groups:
  - name: orders-api-slo
    rules:
      - alert: OrdersAvailabilityFastBurn
        expr: |
          (api_sli_error_ratio_1h{service="orders-api"} / 0.001 > 14.4)
          and
          (api_sli_error_ratio_5m{service="orders-api"} / 0.001 > 14.4)
          and
          (api_sli_eligible_requests_5m{service="orders-api"} >= 100)
        for: 2m
        labels:
          severity: page
        annotations:
          summary: "Orders API is burning error budget rapidly"
          runbook: "https://docs.example.com/runbooks/orders-api"
~~~

**The alert above is a model configuration only**: the three series `api_sli_error_ratio_1h`, `api_sli_error_ratio_5m`, and `api_sli_eligible_requests_5m` **must be defined and recorded first** or the alert will never fire. All formulas and labels must match actual system SLIs. Never build an alert solely on container CPU > 80% for 2 minutes and call it an "API outage."

### 4.6. Dashboard Submissions Must Answer a Concrete Scenario

Hypothetical scenario: a new release pushes p95 `POST /v1/orders` from 250 ms to 1.2 seconds. Using the dashboard, an on-call responder must be able to determine:

1. Did traffic surge, or did only p95 jump right after deployment?
2. Did 5xx/429 increase? How much error budget remains?
3. Is only the canary version affected, or the baseline version too?
4. Is the delay in HTTP server spans, Inventory HTTP client calls, DB queries, or **waiting for the connection pool**?
5. Are accepted operations reaching terminal states on time, or is queue age rising?
6. Can you jump from an anomalous latency point directly to a matching trace/log?

**Required evidence:** export or screenshot the dashboard, panel queries, meter/label definitions, a selected trace, before/after incident data, and written conclusions. Without live monitoring infra, you may use synthetic data **explicitly labeled as simulated** alongside real queries and calculations; never pass simulated numbers off as real benchmarks.

## 5. Deliverable C — Runbooks: From Alert to Recovery

A **runbook** is a conditional operational procedure, not a contextless list of commands. Responders need to know **which symptom triggers it**, **what NOT to do**, **what evidence confirms root cause**, **which mitigations are permitted**, and **when to roll back or escalate**. Every step should link directly to dashboards and API docs.

### 5.1. Minimal Runbook Template

~~~text
Runbook ID: ORD-API-001
Service: orders-api
Owner: <team/role name>
On-call: <rotation source; never hardcode personal phone numbers>
Severity criteria: <SEV1/SEV2/SEV3 definitions>
Last verified: <date of latest drill>
Links: <dashboard> / <trace search> / <deploy> / <API docs>

Trigger:
  - Alert / condition / time window
  - Affected SLI or customer behavior

First 5 minutes:
  - Verify alert has real traffic, not missing telemetry
  - Identify region, version, route, and status
  - Separate ingress/gateway from application/downstream
  - Decide severity and coordinate responders

Diagnosis:
  - Hypothesis A -> verification command/query -> how to read output
  - Hypothesis B -> verification command/query -> how to read output

Mitigation:
  - Lowest-risk permitted action
  - Prerequisites, impact, approver if required
  - Rollback / failover / degradation options

Verification:
  - How do requests/SLIs/queues/traces show recovery?
  - Did side effects stop, or were HTTP errors merely masked?

Communication and follow-up:
  - Internal/external updates per scope
  - Timeline, evidence-backed root cause, action items, regression tests
~~~

Never put passwords, JWT keys, personal data, or unreviewed database-mutating commands in public runbooks. Links to secret managers, dashboards, and incident tools must enforce their own **access controls**.

### 5.2. Runbook A: `503`/`504` or High p95 When PostgreSQL/Pool Fails

**Illustrative trigger:** over 5 minutes, `GET /v1/orders` 5xx rate spikes while `db.connection.pending`/pool timeouts rise or p95 breaches SLO. Gateways can return `503` when zero pods are ready; the app can also return `503` when DB connections cannot be acquired. Never assume every `503` is a DB outage.

**Step 1 — Confirm scope and error origin.**

~~~bash
# Read-only commands using illustrative namespace and service names.
kubectl -n commerce get deploy orders-api
kubectl -n commerce get pods -l app=orders-api -o wide
kubectl -n commerce get endpointslices -l kubernetes.io/service-name=orders-api
kubectl -n commerce rollout status deploy/orders-api

# Fetch time-bounded logs only, masking secrets per operational policy.
kubectl -n commerce logs deploy/orders-api --since=10m --tail=200
~~~

Run these commands **only on authorized clusters**; namespace, label, and deployment names are examples. Never use `kubectl logs` to paste customer data or tokens into insecure channels. If the Service has no endpoints, inspect readiness, rollout, and selectors before blaming the DB.

**Step 2 — Cross-check metrics and traces.**

| Evidence | Interpretation | Hypothesis |
| --- | --- | --- |
| Ready pods dropped from 3 to 0 | Gateway has no upstream; `/readyz` returns 503 | Readiness policy or broken rollout |
| Pool pending-acquire and timeouts rising | App waiting for connections before querying | Pool exhaustion/leak/slow query |
| SQL execution time / lock waits rising | DB busy or transactions holding locks | Query plan, contention, migration |
| Inventory HTTP client slow | Orders DB may not be the bottleneck | Dependency / HTTP pool / retries |
| Only the new version shows 5xx | New config/query broke behavior | Canary rollback candidate |

**Step 3 — Conditional mitigations:**

- If **only the new release** fails and the old version is healthy, **halt canary or roll back** per approval process; verify migration/schema compatibility and confirm the old app can read rows written by the new version.
- If a new N+1 query overloads the DB, throttle expensive traffic or disable the feature via a tested feature flag; roll back code if data permits.
- If a retry storm is occurring, curb concurrent retries using timeouts/deadlines, circuit breakers, and admission control—rather than raising `maxPoolSize` on every pod and starving the DB further.
- If failing over to read-only/fallback mode, identify **which routes stay consistent and properly authorized**. Never serve stale data for transfers/cancellations and call it recovered.

**Do NOT** restart all pods blindly or truncate the outbox table to "clear backlog" without analysis and change approval. Do not raise timeouts indefinitely to keep server threads waiting; that worsens pool exhaustion.

**Step 4 — Verify recovery:** p95/p99, 5xx, and pending pool acquires drop; `GET` returns accurate tenant data; readiness stabilizes; operations accepted after the fix finish normally; DLQ stops growing. Observe across a sufficient window rather than trusting the first 30 seconds after a restart.

### 5.3. Runbook B: `401` Spike After JWT Key Rotation

**Trigger:** after the IdP publishes a new signing key, requests to `GET /v1/orders` fail with `401`, concentrated in one region/version or on tokens carrying the new `kid`.

**Triage:**

1. Inspect `WWW-Authenticate` and safe error codes from the resource server, separating `invalid_token` from `insufficient_scope`.
2. Check configured trusted issuer and audience. **Never use an ID token** instead of an access token when testing.
3. Verify egress/DNS/TLS to JWKS/IdP, cache refresh, presence of the matching `kid`, clock skew, and allowed algorithms.
4. Compare across pods/regions, rollout versions, and key update timestamps.
5. Use authorized test tokens only; never paste customer tokens into public web JWT decoders.

**Mitigation:** restore JWKS connectivity, refresh caches/decoders via supported mechanisms, fix misconfigured issuer/audience, or roll back an incompatible config change. **Never** disable signature verification, skip `exp` checks, or accept arbitrary issuers just to drive `401`s to zero.

**Verification:** valid tokens signed with either the still-valid old key or the new key succeed during the rotation overlap window per policy; forged-signature/wrong-issuer/wrong-audience tokens still return **`401`**; valid tokens lacking `orders.read` still return **`403`**. Monitor `401` rates and JWKS refresh logs rather than testing only a single high-privilege token.

### 5.4. Runbook C: HTTP `202`s "Succeed" While Orders Never Finish

**Trigger:** `POST /v1/orders` returns `202` normally, yet overdue `PENDING/RUNNING` operations, `outbox oldest age`, or queue lag climb; customers see prolonged "Processing" states.

~~~mermaid
flowchart LR
    POST[202 Accepted] --> OUT[Operation + Outbox]
    OUT --> PUB[Publisher]
    PUB --> Q[Broker queue]
    Q --> W[Worker]
    W --> PAY[Payment / Inventory]
    PAY --> TERM[SUCCEEDED/FAILED]
    OUT -. backlog .-> DIAG[Dashboard / runbook]
    Q -. queue age .-> DIAG
    W -. retry / DLQ .-> DIAG
~~~

**Questions to answer in order:**

1. Were `Operation` and `outbox` committed in the same transaction before returning `202`? If not, work is being lost, not merely delayed.
2. Is the outbox publisher running, encountering send errors, or stuck in infinite retries?
3. Does the broker have active partitions/consumers? Check queue age, in-flight counts, DLQ, and delivery rate.
4. Are workers blocked on Payment timeouts, DB locks, or overly long retry/backoff?
5. Is the operation state machine stuck due to expired leases, duplicate events, or rejected state updates?

**Safe mitigations:** temporarily throttle incoming commands via admission control/`429`/`503` with `Retry-After`, scale consumers if downstreams can handle it, restart/repair the publisher, or replay **idempotent** events through a reconciliation procedure. Never replay payment side effects without verifying whether a prior charge occurred. Never mass-flip `PENDING` to `FAILED` when downstream outcomes are still ambiguous.

**Verification:** old backlog shrinks steadily, event age drops, operations reach terminal states, zero duplicate orders/charges appear, and completion rates recover within SLO. Communicate status to clients based on the operation resource; **client polling timeouts never mean the job failed**.

### 5.5. Runbook D (Extension): `429` Spikes and Client Retry Storms

When dashboards show `429` spikes, separate **per-tenant quotas** from **global capacity protection**. Inspect request rates, affected keys/tenants (via access-controlled logs, never dynamic metric labels), `Retry-After`, retry counts, circuit breakers, and recent client releases. Clients immediately retrying POST with new keys create extra work instead of recovering.

Adjust quotas only with evidence and change approval. Remediation typically involves **backoff + jitter, capped retry budgets, fixed idempotency keys per logical command**, and shedding overload. Afterward confirm `429` drops **without driving `5xx` up**; raising quotas only to overload the DB is not a win.

### 5.6. Mandatory Tabletop / Fault-Injection Drills

Pick **at least two** scenarios from A/B/C/D and run a controlled simulation:

| Simulated time | Facilitator injects | Practice team must do |
| --- | --- | --- |
| T+0 | Alert on p95/5xx or queue age | Identify severity, SLI, and blast radius |
| T+5 min | Dashboard shows errors on new version and rising DB pool pending | Formulate two hypotheses and verification queries |
| T+10 min | Traces show 600 ms pool wait vs. 30 ms SQL | Pick the right mitigation, avoiding pointless "add DB index" |
| T+15 min | Feature toggle or canary rollback improves latency | Verify response contract and error budget |
| T+30 min | Lessons on retry budgets and canary guardrails | Write timeline, root cause, and owned action items |

Timestamps are **drill pacing**, not a promise that real incidents resolve in 30 minutes. Never break production just to "collect evidence"; use staging, simulated metrics, or bounded, approved fault injection with rollback.

**Post-drill report template:**

~~~text
Scenario ID: OPS-EX-02
Impact: GET /v1/orders p95 > SLO, 5xx rising on canary release
Evidence: request rate, version panel, pool pending, trace sample
Root cause (proven): HTTP client connection pool exhausted
Contributing factors: unbounded retries, overly long timeouts
Mitigation: halt canary / reduce retries per policy
Verified by: p95, 5xx, pool pending, canary vs. baseline
Customer data impact: <yes/no/unknown>
Action items: <task, owner, deadline, evidence>
~~~

**Separate facts from hypotheses.** Seeing an 800 ms client span does not prove the Inventory server spent 800 ms processing; compare server spans, pool waits, and network time. If sampling omitted traces, state the observability gap rather than inventing a cause.

## 6. Deliverable D — API Evolution Plan Without Breaking Clients

APIs evolve: new filters, different pagination, schema fixes, and auth upgrades. A **technically valid server change** can still break existing clients when they deserialize JSON, store cursors, retry mutations, or branch on status codes. An evolution plan must answer: **what changes, who is affected, how drift is detected, in what order it rolls out, and how it rolls back?**

### 6.1. Change Compatibility Classification

| Planned change | Risk level | Required action |
| --- | --- | --- |
| Add **optional field** to response | Usually compatible if clients ignore unknown fields | Test strict decoders and legacy contracts |
| Add **required** field to request | **Breaking** for existing clients | Keep optional/defaulted or create a new contract |
| Change JSON ID from number → string | **Breaking** data type change | Versioning / migration / SDK update |
| Replace `page/size` with `after/limit` on same URI | **Breaking** semantics | Run endpoints in parallel or bump API version |
| Change default list sort order | Potentially **breaking** ordering/bookmarks | Preserve legacy behavior or new version |
| Add new order status enum `AWAITING_REVIEW` | Potentially breaking for exhaustive-enum clients | Check SDKs, define unknown/fallback handling, notify |
| Change status `400` → `422` | Potentially breaking client error handling | Contract diff and migration guide |
| Turn required nullable field into omitted field | **Breaking** shape/null semantics | Document version and test JSON serialization |
| Require new `orders.write` scope on previously open endpoint | **Breaking** authorization change | Auth/consent plan and partner notice |
| Add caching introducing stale reads | Potentially breaking consistency semantics | Publish cache/freshness guarantees and test read-your-writes |
| Remove `/v1/orders/export` endpoint | **Breaking** | Deprecation policy, replacement, usage telemetry |
| Enforce new size cap of 100 where previously unbounded | Potentially breaking large requests | Notify, migrate clients, monitor `422`/`429` |

Claiming "adding response fields is always backward-compatible" is an overstatement: many Java clients use strict deserializers or generated SDKs whose enums reject new values. Always **run consumer contract tests against real supported clients**, not theoretical rules alone.

### 6.2. Concrete Evolution Problem: Offset to Cursor Pagination

Current endpoint:

~~~http
GET /v1/orders?page=0&size=20 HTTP/1.1
~~~

Target endpoint:

~~~http
GET /v1/orders?limit=20&after=<opaque-cursor> HTTP/1.1
~~~

**Do not** silently repurpose `page=0` to mean "first cursor" or drop `totalCount` unannounced, as old clients will break. Two options:

**Option A — Run side-by-side within the same version with distinct contracts:**

- Keep legacy `page/size` untouched for existing clients with identical sort/defaults.
- Add `/v1/orders:search` or another **clearly separate operation/path** for cursors, or `paginationMode=cursor` with a distinct schema when tooling/docs/clients support it.
- Explicitly forbid mixing modes: `page` paired with `after` returns `400`/`422` instead of guessing intent.
- Add telemetry tracking how much traffic still uses offset, especially deep `page` values.

**Option B — Introduce `/v2/orders`:**

- `/v1/orders` maintains the old contract for the support window.
- `/v2/orders` uses cursors, updated representations, and updated SDKs.
- Provide migration guides, end-to-end tests for both old and new clients, and explicit deprecation/retirement policies.

Choose based on scope of change and integrator agreements. You don't need a new major version for every optional field, yet changing pagination models and response shapes usually warrants one.

### 6.3. Contract Versioning and Migration Without Deployment Locks

An **expand → migrate → contract** workflow fits when clients and services deploy independently:

~~~mermaid
flowchart LR
    A[Expand: server supports v1 and v2] --> B[Publish docs + SDK + contract tests]
    B --> C[Canary clients/v2 route]
    C --> D[Observe usage, SLO, errors]
    D --> E{Passes guardrails?}
    E -- No --> R[Rollback canary / feature flag]
    E -- Yes --> F[Migrate clients by cohort]
    F --> G[Confirm v1 usage drops below threshold]
    G --> H[Contract: sunset v1 per policy]
~~~

**Expand:** update database schemas and servers so both v1 and v2 read/write safely. In DB migrations, add new columns/read paths before dropping old ones, and verify compatibility across old and new app versions during rolling deploys. If dual-writing, establish reconciliation and divergence detection; dual-writes are not automatically cross-system atomic.

**Migrate:** publish migration guides, SDK examples, and changelogs; enable canaries for rollback-capable clients; monitor v2 adoption, 4xx/5xx/p95, idempotency conflicts, invalid cursors, and remaining v1 callers.

**Contract:** retire v1 only once published exit criteria are met with proper approvals—never just because "the team thinks nobody uses it." If external callers still send traffic, decide whether to extend support, return deprecation notices, or provide safe transition shims.

### 6.4. Deprecation Notification Mechanisms

In docs and changelogs, specify **announcement date, support policy, deadline, and replacement path**. Use HTTP `Deprecation` and `Sunset` headers where applicable alongside migration docs. Illustrative example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Tue, 30 Mar 2027 00:00:00 GMT
Link: <https://docs.example.com/api/migrate-v2>; rel="deprecation"
~~~

This is a **header-format example to verify against your stack's standards and tooling**, not a real deadline. `Deprecation` states the interface is or will be deprecated per the published schedule; `Sunset` states the planned retirement timestamp. The two dates **differ**; document them alongside support policies and keep them consistent with partner notices. Headers never replace emails, changelogs, or migration guides for clients that don't inspect response headers.

An integrator notice should contain:

~~~text
Subject: Migration schedule from Orders API v1 pagination to v2
Change: v1 uses page/size; v2 uses limit/after (opaque cursor).
Why: eliminate deep-page cost, stabilize navigation under sort orders.
Affected: clients calling GET orders list and SDKs with old response schema.
Action: update SDK, read links/nextCursor, never construct cursors manually.
Compatibility: v1 remains supported until the announced date.
Testing: staging endpoint and attached contract scenarios.
Timeline: <start date>, <canary date>, <end-of-support date>.
Contact: <official integration support channel>.
Rollback: clients can revert to v1 during the support window.
~~~

**Never choose a v1 retirement date shorter than partner support agreements.** The T0+30/T0+60 timeline below is an academic simulation; real timelines depend on usage, SLAs, legal/contractual notices, and client capacity.

### 6.5. Rollout Guardrails and Rollback Rules

| Stage | Illustrative traffic share | Mandatory checks | Stop condition |
| --- | --- | --- | --- |
| **Baseline** | 100% v1 | Record request rate, p95/p99, 5xx/429, invalid cursors (if any), operation completion | Missing baseline telemetry or existing SLO breach |
| **Internal** | Test clients only | Contract/schema/security, migrations, load tests, replay requests | Violates v2 spec or leaks tenant data |
| **Canary 1** | 1–5% selected cohort | Compare v2 against control group, traces, errors, DB load | 5xx/p95 exceeds approved guardrails |
| **Canary 2** | 10–25% | Client diversity, cursor expiry, v1 backward compat, async correctness | Abnormal 409/422 spike or duplicate orders |
| **Rollout** | Gradually 50% → 100% v2-capable clients | SLOs, error budget, queues, logs, v1/v2 usage | Any data-safety or authorization violation |
| **Retire** | v1 usage below published threshold | Notices sent, support window elapsed, v2 canary healthy | Critical clients still pinned to v1 or missing approvals |

These percentages are **examples**, not mechanical rules. Quantify rollback triggers relative to **baseline** and SLOs: e.g., canary 5xx multiple times higher than control with sufficient traffic, p95 breaching limits across consecutive intervals, rising 429s or DB load, fast error-budget burn, or any BOLA/duplicate charge. For security or data-integrity bugs, **never wait for statistical significance**.

Rollback is not always just `kubectl rollout undo`:

- Can the old version read data/schemas written by the new version?
- Have irreversible migrations, new event schemas, or external side effects already occurred?
- Can the old version consume newly queued messages?
- Should you toggle a feature flag or v2 routing rather than immediately rolling back the DB?
- Does erroneously written data need reconciliation or compensation after rollback?

When an **irreversible** migration is involved, explicitly document alternative fallbacks (forward-fix, controlled restore, traffic splitting) instead of claiming "undoing deployment is enough."

### 6.6. Illustrative Timeline with Evidence at Each Milestone

| Milestone | Work to complete | Evidence |
| --- | --- | --- |
| **T0** | Approve RFC/ADR, review contract diff, classify breaking changes | Design decision record, OpenAPI v1/v2 |
| **T0 + 1 week** | Server supports both v1/v2; metrics and tracing distinguish versions | Contract + security + performance tests |
| **T0 + 2 weeks** | Docs/SDK/staging live; test with internal clients | Getting Started guide, SDK test report |
| **T0 + 30 days** | Enrolled partner canary; gather feedback | Cohort comparison dashboard, integration issues |
| **T0 + 60 days** | Expand rollout, track v1/v2 usage, send deprecation reminders | Usage report, release/incident review |
| **T0 + 90 days or later per contract** | Propose v1 sunset only when exit criteria met | Approvals, migrated client share, support records |

This timeline is a **planning exercise** and does not replace real release policies. Every milestone needs owners, dependencies, rollback steps, and **no-go criteria**.

## 7. Integrating the Four Deliverables into the Test and Release Pipeline

Documentation stays valuable only when kept accurate across changes. The exercise asks you to design a pipeline catching **contract drift**, authorization bugs, N+1/performance regressions, missing telemetry, and breaking changes—without forcing every pull request to run multi-hour load tests.

### 7.1. Layering Checks by Cost and Purpose

| CI/CD stage | Checks | When to run |
| --- | --- | --- |
| **Fast static** | OpenAPI lint, `$ref` resolution, schema compilation, docs links/examples, secret scan | Every pull request |
| **Unit / MockMvc** | JSON validation, HTTP statuses/Problem Details, idempotency adapter, authorization matchers, ETag/`If-Match` | Every pull request |
| **Integration** | PostgreSQL unique constraints, transaction+outbox, tenant filtering, worker retries, schema migrations | Pull request/merge; isolated data |
| **Contract** | Provider/consumer OpenAPI, legacy SDKs, async monitor semantics, backward-compatibility diff | Pull request/merge and pre-release |
| **Perf / resilience** | N+1 query counts, latency under representative load, timeouts/429/503, fault injection | Per release or hot-path changes |
| **Canary deploy** | Live SLO metrics, trace continuity, readiness/drain, operation completion, 401/403 policy | Staging/production rollouts |
| **Post-release** | Error budget, canary vs. baseline, client adoption, rollback guardrails | Across approved observation window |

Never treat `MockMvc.with(jwt())` as proof of JWT signature verification: it usually **bypasses the real JWT decoder** and tests only downstream authorization. Never treat a mocked database as proof that transaction + outbox survives crashes. Never take a single trace as proof of p95 latency. **Keep every piece of evidence matched to its layer.**

### 7.2. Cross-Deliverable Mandatory Test Matrix

| Scenario | Contract / API docs | Dashboard | Runbook | Evolution |
| --- | --- | --- | --- | --- |
| Valid POST returns 202 | `Location` and operation schema | Accepted rate + completion latency | Monitor unfinished jobs | v1/v2 preserve idempotency semantics |
| Duplicate POST same key, same body | Same operation, no second order | Duplicate/replayed command metric | Never blindly replay payments | Legacy clients retry safely |
| Duplicate POST same key, different body | `409` + Problem Details | Safe error-code count | Check client SDK bug | Error codes stay stable |
| Cross-tenant GET | `404`/`403` per policy | Denial count without leaking IDs | Investigate BOLA | Never relax permissions on query changes |
| Wrong-audience JWT | `401` + Bearer challenge | JWT invalid reason by region | JWKS/issuer/audience runbook | Auth rollouts keep validators intact |
| DB pool exhaustion | `503`/`504` or contract timeout | p95, pool pending, 5xx | Diagnose pool vs. SQL | Canary gate/rollback |
| Worker killed after external call | Clear operation state, no double charge | Queue age/retries/terminal states | Idempotent reconciliation | Compatible message schemas |
| v1 pagination hits legacy client | v1 response keeps shape/sort | v1 usage and error rate | Partner support | Sunset only after evidence |
| Tampered v2 cursor | `400` + error code, zero data leak | Invalid cursor rate | Identify abuse vs. config bug | Cursors never trust client-edited content |

### 7.3. Example HTTP Contract Test

With Spring Boot 3.x, JUnit 5, and MockMvc, this asserts that **`202` exposes the monitor URI and valid state body** (assuming test setup provides a mock service and authorized principal):

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@Test
void acceptedCommandExposesDurableMonitorContract() throws Exception {
    // Mock OrderCommandService returns Operation("op-603", "PENDING", ...).
    // This verifies HTTP shape; durability is tested separately with a real DB.
    mockMvc.perform(post("/v1/orders")
            .with(jwt()
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.write"))
                .jwt(token -> token.claim("tenant_id", "tenant-a")))
            .header("Idempotency-Key", "test-order-603-v1")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "items": [{"sku":"BOOK-42","quantity":2}],
                  "deliveryAddressId":"addr-12"
                }
                """))
        .andExpect(status().isAccepted())
        .andExpect(header().string(
            "Location", "/v1/operations/op-603"))
        .andExpect(jsonPath("$.state").value("PENDING"))
        .andExpect(jsonPath("$.links.self")
            .value("/v1/operations/op-603"));
}
~~~

If the contract issues UUID operation IDs, adjust sample values accordingly; never hardcode `op-603` in production. For your exercise, **execute tests** with proper fixtures/mocks/mappers, plus integration tests for **transactions and outbox**. Record real PASS/FAIL evidence—never write "tests pass" without running them.

### 7.4. Documentation Testing Tools and Version Recording

Pick an OpenAPI linter and a request/response validator supporting OpenAPI 3.1; crucially, record **tool versions, configurations, exact commands, and exit codes**. Document Java/Spring Boot, database, test SDK/client, OpenAPI, and dashboard exporter versions in the handover package so others can reproduce results.

Never claim "automated schema validation" if your pipeline only checks YAML syntax. Meaningful contract testing verifies **request/response schemas, HTTP statuses, content types, and actual behavior**. Likewise, dashboard verification must confirm metrics actually exist and alerts actually fire in simulated or test scenarios.

## 8. Dependency-Ordered Exercise Execution Plan

This is the **recommended execution sequence**, not a time estimate or automated promise:

~~~mermaid
flowchart TD
    START[Lock baseline API + permissions] --> DOC[Write docs + OpenAPI]
    DOC --> CONTRACT[Contract tests and runnable examples]
    START --> METRICS[Define SLIs/SLOs and add instrumentation]
    METRICS --> DASH[Dashboard + alerts]
    CONTRACT --> RUN[Runbooks by failure modes]
    DASH --> RUN
    RUN --> DRILL[Incident drill + update runbook]
    CONTRACT --> EVOL[Contract diff + migration plan]
    DASH --> EVOL
    DRILL --> EVIDENCE[Evidence + acceptance]
    EVOL --> EVIDENCE
~~~

**Round 1 — Baseline:** inventory endpoints, principal/tenant policies, active schemas, sample requests/responses, current client versions, HTTP metrics, and deployment status. Without a baseline, you cannot tell if a migration introduced a regression.

**Round 2 — Documentation:** write the integration guide and OpenAPI, have someone else call the test API, note missing details, and refine based on feedback and automated tests. Use synthetic data only—never copy real tokens or customer data.

**Round 3 — Observability:** define SLIs and eligibility first, build dashboards and alerts from verifiable metrics, and run a failure simulation to observe charts react. Audit route labels/cardinality and telemetry security.

**Round 4 — Operations:** conduct a controlled tabletop/fault-injection drill. Spell out each diagnostic step and "if A then B" rule, add rollback/escalation/verification, then test whether someone else can execute the runbook unassisted.

**Round 5 — Evolution:** pick at least one breaking change, build the impact matrix and versioning/deprecation roadmap, run a contract diff, and test both old and new clients on staging. Document canary guardrails and fallbacks for irreversible migrations.

**Round 6 — Evidence:** compile the self-review report, artifact links, real test outputs, open risks with severity and owners, and a release/no-release decision.

## 9. Acceptance Report Template and Rubric

### 9.1. Peer-Review Checklist

| Item | Pass when |
| --- | --- |
| API Reference | Every endpoint documents method/URI/security/request/response/status and error examples |
| Contract consistency | OpenAPI matches live responses without null/time/money/ID contradictions |
| Pagination | Clients know default/max/sort, cursor expiry, and final-page behavior |
| Auth and BOLA | `401`/`403`/`404` follow policy; zero cross-tenant resource access |
| Async semantics | `202`, monitor, retry/idempotency, and failure states are unambiguous |
| Dashboard | Shows SLIs/SLOs, traffic, 5xx/429, p95/p99, dependencies, and queues |
| Observability quality | Metric labels stay low-cardinality; traces/logs contain zero PII/tokens |
| Alerts | Every alert has trigger, threshold, no-data policy, runbook link, and test |
| Runbook | Covers triggers, diagnosis, mitigation, escalation, rollback, and verification |
| Drill | Includes execution evidence, timeline, findings/fixes, and improvements |
| Evolution | Includes compatibility matrix, migration/deprecation, and canary/rollback |
| Client safety | v1/v2 clients tested per support policy |
| Evidence | Test outputs, dashboard snapshots, and drill records are real, with simulations clearly labeled |

### 9.2. Suggested Grading Scale (100 Points)

| Group | Max points | Evaluation criteria |
| --- | ---: | --- |
| **A. Docs and OpenAPI** | 25 | Complete contract, accurate examples, errors/auth/pagination/async verified by tests |
| **B. Dashboard, SLIs/SLOs, and alerts** | 25 | Clear SLIs, actionable panels, real metrics, tested alerts |
| **C. Runbooks and drills** | 25 | Evidence-driven diagnosis, safe mitigation/rollback, post-drill review |
| **D. Evolution plan** | 20 | Breaking-change classification, cohort rollout, client compatibility, fallbacks |
| **E. Evidence / handoff** | 5 | Artifact links, versions, test run results, owners, open risks |
| **Total** | **100** | Evaluated on reproducibility and trustworthiness, not prose volume |

**Automatic failure regardless of score:** cross-tenant data leaks, tokens/PII stored in docs/dashboards/logs, architecturally disabling auth/CSRF to pass tests, retries causing double charges, claiming unrun tests passed, or migration plans lacking incompatible-data fallbacks.

### 9.3. Final Report Template

~~~text
Project: Commerce Orders API
Revision / commit: <hash or release tag>
Environment: <local/staging>

Artifacts:
  OpenAPI + Getting Started: <link>
  Error/Conventions docs: <link>
  Dashboard + alert definition: <link>
  Runbook + drill evidence: <link>
  Evolution plan + client notice: <link>

Tests and evidence:
  OpenAPI lint: PASS/FAIL/NOT_RUN + output
  Contract tests: PASS/FAIL/NOT_RUN + output
  Security/BOLA tests: PASS/FAIL/NOT_RUN + output
  Idempotency/outbox tests: PASS/FAIL/NOT_RUN + output
  Dashboard alert simulation: PASS/FAIL/NOT_RUN + evidence
  Tabletop/fault injection: PASS/FAIL/NOT_RUN + timeline
  Client v1 compatibility: PASS/FAIL/NOT_RUN + version

SLO baseline:
  Time window: <UTC interval>
  Eligible request count: <measured>
  Availability, latency, async completion: <measured>
  Trace coverage / telemetry gaps: <measured or unknown>

Open issues:
  <risk, severity, owner, decision deadline>

Decision:
  READY / NOT_READY / READY_WITH_APPROVED_RISK
  Reviewer: <role>
  Approval/rollback link: <link>
~~~

`NOT_RUN` is valid when an environment lacks support, provided you document the limitation and impact on the release decision; **never turn `NOT_RUN` into `PASS`**. The goal is not faking green panels with dummy data, but producing trustworthy evidence for release decisions.

## 10. Self-Check Questions and Advanced Exercises

**Exercise 1 — Complete the documentation.** Extending the Orders API example, add cursor-based `GET /v1/orders` and `GET /v1/orders/{id}` to OpenAPI 3.1. Write a table for `401/403/404/429/503`, ETag/`If-Match` semantics, UTC timestamps, amount/currency, nullable fields, cursor expiry, and `curl` examples testing `202` followed by `GET` operation.

**Exercise 2 — Build an SLO dashboard.** Design a dashboard with request rate, 5xx/429 ratio, 99.9% availability SLI, p95/p99 latency, queue age, operation completion, and DB pool panels. Using a **labeled simulated** metric set, define error-budget burn and low-traffic/no-data alert behavior.

**Exercise 3 — Incident drill.** The API returns `202` normally, yet operations never reach `SUCCEEDED`. Walk the runbook through outbox → publisher → broker → worker → payment, naming the metrics to check at each hop and how to recover **without double-charging**.

**Exercise 4 — Diagnose root cause from traces.** The Inventory HTTP client span takes 850 ms while the Inventory server span takes only 60 ms and Orders DB queries take 25 ms. The dashboard shows rising HTTP client pool pending acquires. Propose a diagnosis, mitigation, recovery KPIs, and a runbook update preventing wasted "add DB index" efforts.

**Exercise 5 — v1 → v2 evolution.** A partner depends on `page/size`, `totalCount`, and an enum limited to `PENDING`/`CONFIRMED`. Design v2 cursors, enum expansion handling, and deprecation notices. List v1 guarantees to preserve during support, legacy SDK contract tests, canary guardrails, and rollbacks if some clients fail to upgrade.

**Exercise 6 — Security testing in releases.** A JWT issuer/audience change causes `401`s to spike after canary; a developer suggests dropping audience validation to move faster. Write the rejection argument, a runbook for checking keys/issuer/audience/clocks, and "resume rollout" criteria proving forged/wrong-audience tokens remain rejected.

**Exercise 7 — Handoff to someone outside the team.** Give the four artifacts to a teammate and run a 15-minute drill asking: "How do clients retry POST?", "Why does a 202 not have an order yet?", "Which dashboard shows stuck workers?", "Who approves rollback?", and "Until when are v1 clients supported?" Record any questions the docs failed to answer and patch your submission.

### Answer Guide and Key Points

- **Exercise 1:** the API reference must be self-contained with staging-runnable examples; `202` provides a monitor, terminal operations separate business success from failure, and `401` emits a Bearer challenge.
- **Exercise 2:** availability SLI specifies clear `eligible`/`good` sets rather than silently substituting raw all-traffic 5xx ratio; valid histograms, no-data handling, and runbook-linked alerts.
- **Exercise 3:** inspect operation/outbox commits, event age, publisher, broker, consumer, retries/DLQ, and reconciliation; never replay payments whose outcomes remain unverified.
- **Exercise 4:** an 850 ms client span does not prove 850 ms of server work; suspect HTTP pool waits/connections/TLS/retries and confirm via metrics and traces.
- **Exercise 5:** never drop `page/size` immediately; new enum values can break strict SDKs, so run client compatibility tests, cohort canaries, and approved deprecation schedules.
- **Exercise 6:** dropping audience validation lets tokens meant for other services be misused; fix trust/JWKS/configs at the right source and re-run negative tests afterward.
- **Exercise 7:** handoff succeeds when others find answers **directly from artifacts and evidence** without relying on the author's memory.

## Conclusion

A mature REST API goes beyond accurate resources, URIs, and status codes: it provides **contracts others can integrate against**, **measurable signals to pinpoint incidents**, **safe recovery procedures**, and **an evolution path respecting existing clients**. All four deliverables cross-reference one another: documented error codes appear in dashboards; alerts open matching runbooks; runbooks rely on real traces and metrics; and canary/rollback plans rely on SLOs and contract tests.

If there is one principle to uphold at handover, it is this: **every promise in the docs has matching API behavior, every alert has a concrete procedure, and every risky change has both verification and a recovery path.**
