# Building SLIs and SLOs That Reflect Consumer Experience

## 1. The API Returns 200 Fast, Yet Customers Still Cannot Place Orders

An API operations team announces their service achieved **99.99% availability** with application server processing under **100 ms**. Yet integration partners regularly hit this scenario:

```text
POST /v1/orders → gateway returns 202 Accepted after 70 ms
GET  /v1/operations/op_901 → RUNNING
GET  /v1/operations/op_901 → RUNNING
GET  /v1/operations/op_901 → FAILED (no order created)

Server dashboard:
  HTTP 2xx: 100%
  Application p95: 80 ms

Partner experience:
  Order creation failed.
  Had to wait 45 seconds just to learn the order was not created.
```

Another time, the API creates the order successfully, yet the gateway returns `504 Gateway Timeout` because it did not receive the response in time. The client retries with a new idempotency key and creates two orders. Backend dashboards might count both POSTs as two successful requests while users have to cancel duplicate orders.

The problem is not wrong arithmetic on the dashboard. **It measures the wrong things relative to what matters to API users.** An API can be "up" by health checks, high 2xx rates, and low CPU while failing to help consumers complete tasks reliably.

The lesson **"Building SLIs and SLOs That Reflect Consumer Experience"** belongs to the **API Observability and Operations** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The module's goal is designing APIs as **communication contracts between systems**, from request–response, data exchange, and HTTP to errors, versioning, compatibility, security, reliability, and performance. A sound integration contract must state not only "what structure a request has," but also **what level of experience and reliability is measured and operationally committed**.

**After this lesson**, you will be able to:

1. Distinguish **SLI**, **SLO**, **SLA**, diagnostic metrics, and **error budgets**.
2. Translate a consumer journey into concrete **eligible events**, **good events**, **observation windows**, and **measurement boundaries**.
3. Build SLIs for availability, latency, correctness, freshness, and async task outcomes.
4. Classify `4xx`, `5xx`, `429`, timeouts, cancellations, retries, and partial responses without "gaming" numbers.
5. Read and design dashboards, burn-rate alerts, and instrumentation tests across gateways, services, queues, and clients.
6. Use SLOs to prioritize API improvements without confusing **engineering reliability targets** with **legal commitments**.

## 2. Start from the Consumer's Journey, Not from the Server

Suppose three groups integrate with an order platform:

| Consumer | Task to complete | Successful experience | What they experience as failure |
|---|---|---|---|
| Sales application | Create a valid order | One order created with lookup ID within acceptable time | Unclear outcome, duplicate creation, waiting too long |
| Warehouse staff | View list of orders ready to pack | List matches permissions, fresh enough, loads fast | 200 returned yet missing data, wrong warehouse, or stale beyond limits |
| Reconciliation system | Export report for a closed period | Job finishes cleanly, file complete, downloadable before deadline | Fast 202 yet job fails, corrupt file, or wrong figures |

You cannot pick a single generic metric "% of requests returning 2xx" and assume it represents all three equally well.

**The consumer's task** is the primary unit of thought: what outcome does the user or system want to achieve, how do they observe that outcome, and within how much time? Only then choose measurement boundaries and tooling.

### Requirements Discovery Questions

- Is the consumer a browser, mobile app, integration server, or batch worker?
- Do they call a single endpoint or a sequence of operations?
- Do they treat **accepted**, **completed**, **visible result**, or **reconciled** as success?
- Does the contract allow delayed data, partial results, or background processing?
- Can the consumer safely retry, and after a timeout how do they discover the outcome?
- Do all consumer cohorts share identical expectations for hours, quotas, and freshness?
- Does measurement sit at the client, gateway, origin, or downstream system?
- How are caller errors distinguished from provider errors?
- Does correctness need monitoring in addition to timing and status?
- Does each resource group have enough traffic to measure SLOs over the intended window?

### Design Goal

**Choose a small set of SLIs that accurately reflect the failures consumers care about**, then use lower-level metrics to explain causes. CPU, pool connections, GC, queue depth, and microservice 5xx counts are great for diagnosis; they **are not automatically direct SLIs of consumer experience**.

## 3. SLI, SLO, SLA, and Error Budget

| Term | Meaning | Illustrative example |
|---|---|---|
| **SLI — Service Level Indicator** | Quantitative measure of a service quality dimension | Fraction of valid order creations completing within 5 seconds |
| **SLO — Service Level Objective** | Internal or published target for an SLI over a time window | At least 99.9% of eligible order intents achieve a good outcome over 30 days |
| **SLA — Service Level Agreement** | Agreement that may carry contractual/financial remedies if unmet | Service delivery clauses, scope, exclusions, and liabilities |
| **Error budget** | Tolerated "unhealthy" level under a ratio-based SLO in the measurement window | For a 99.9% SLO, budget is 0.1% of eligible events |

### 3.1. An SLI Is Not a Target

An SLI might report:

```text
Over 30 days:
  Eligible order intents = 1,000,000
  Intents completed correctly within 5 s = 998,800

SLI = 998,800 / 1,000,000 = 99.88%
```

A target **SLO ≥ 99.9%** would be missed, because 1,200 bad intents exceed the budget of 1,000 intents. The figure 99.88% by itself says neither good nor bad without an SLO, eligibility definition, and business value.

### 3.2. Do Not Equate SLO with SLA

SLOs are typically engineering tools for prioritizing reliability and balancing release velocity. SLAs can specify measurement methods, exclusion windows, credits, and dispute resolution. **An internal 99.9% SLO does not automatically become a 99.9% legal SLA.**

### 3.3. Error Budgets Are Not Permission to Intentionally Cause Outages

Remaining budget does not mean a team can carelessly cause incidents or ignore security. It is a risk-governance signal: whether to prioritize stability work or continue shipping changes with proper safeguards. **Data leaks or monetary errors** may require urgent action even when request-success SLIs remain high.

## 4. Ratio-Based SLI Formula Using Eligible Events

For a ratio-based SLI:

\[
\mathrm{SLI} =
\frac{\text{good events in the eligible set}}
{\text{total eligible events}}
\]

Two concepts must be defined before writing PromQL:

- **Eligible event:** an event within the committed service scope and behavior to include in the denominator.
- **Good event:** an eligible event satisfying all published success criteria.

Example for authorized order-list GETs:

```text
Eligible:
  GET /v1/orders?status=READY
  sent through a supported public gateway,
  with valid credentials and schema-valid request,
  within the measurement window.

Good:
  Returns contract-valid response,
  correct tenant and projection,
  result available within ≤ 500 ms at the gateway/client boundary.

Bad:
  Provider error, timeout, contract-violating body,
  or > 500 ms even with HTTP 200.
```

### 4.1. Why Write the Denominator Explicitly?

Counting only `200` and `500` can accidentally:

- Miss gateway timeouts because requests never reach the application server.
- Omit client aborts/cancellations even when caused by server slowness.
- Include malicious/invalid requests in the denominator, skewing the SLO.
- Exclude all `429`s, even when the provider blocks **valid requests under quota**.
- Count one intent retried five times as five failures when the consumer ultimately succeeded, or conversely count only the winning retry and ignore earlier failures.
- Ignore zero-request hours, making a totally disconnected system appear "error-free."

**The denominator is part of the SLI contract.** Changing the eligibility definition can swing metrics sharply even while system behavior is unchanged.

## 5. Defining the Event: Request, Attempt, Intent, or Task Completion?

One business workflow can generate multiple HTTP calls:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant G as API Gateway
    participant A as Order API
    participant W as Async Worker
    C->>G: POST /orders, intent K
    G->>A: Forward request
    A-->>G: 202 + operationId
    G-->>C: 202 Accepted
    C->>G: GET /operations/op_901
    G-->>C: 200 RUNNING
    W->>A: Commit order / mark success
    C->>G: GET /operations/op_901
    G-->>C: 200 SUCCEEDED
```

You can measure four distinct units:

| Measurement unit | Question it answers |
|---|---|
| **HTTP request attempt** | How did each transmission to the gateway fare? |
| **Consumer intent** | Did one order-creation intent, across retries, ultimately finish accurately? |
| **Operation/job** | Did the async task finish before its deadline? |
| **Full consumer journey** | Did the integrator receive and make use of the final outcome? |

An HTTP-attempt SLI fits gateway/API operations well. An intent/job SLI aligns closer to task experience. **Never mix attempts and intents inside the same ratio**; identify intents properly to avoid double-counting.

### 5.1. Why Retries Distort Request Success Ratios

```text
Intent 901:
  Attempt 1 → 504
  Attempt 2 → 504
  Attempt 3 → 201 Created

By attempt:
  good requests = 1 / 3

By business intent:
  successful intent = 1 / 1,
  yet latency and user experience may already be poor.
```

Both metrics have value when clearly named. Do not use intent success to hide retry storms; do not use attempt error ratios as proof that all consumer intents failed.

### 5.2. Intent Identities Must Be Access-Controlled

`Idempotency-Key` or `clientRequestId` can correlate attempts, yet never put raw tokens, user IDs, order IDs, or intent IDs into high-cardinality **metric labels**. Keep them in controlled logs/traces and use **aggregated counters** for SLIs.

## 6. Measurement Boundaries: Where Do We Capture What Consumers Actually Experience?

```mermaid
flowchart LR
    C[Consumer application] --> E[Public edge / CDN]
    E --> G[Gateway]
    G --> A[API service]
    A --> D[(Database / Cache)]
    A --> Q[Async queue / worker]
    Q --> P[External partner]
    E -. request outcome .-> M[SLI metrics]
    C -. real-user observation .-> M
    Q -. terminal job outcome .-> M
    A -. traces and diagnostics .-> M
```

**Server-side latency** may measure only from handler entry to returning the response. Consumers also experience:

- DNS and network connections; TLS handshakes when needed.
- CDN/gateway, WAF, proxies, and queuing.
- Retries, backoff, and dropped responses.
- JSON download/decompression and parsing.
- Operation/webhook waiting times.
- Stale data, missing permissions, or wrong content.

### 6.1. Do Not Use One Measurement Point for Every Question

| Measurement point | Useful when | Limitations |
|---|---|---|
| **Application handler** | Finding slow DB/CPU/serializers | Misses edge, network, and client faults |
| **Gateway/edge** | Counting errors/timing at public server boundary | Misses wider network and client parsing |
| **Client SDK/RUM** | Measuring consumer-side experience | Sampling bias, missing data on offline/crash |
| **Synthetic probe** | Testing a standard task on schedule, even at zero traffic | Does not represent all consumers, regions, payloads |
| **Worker/job ledger** | Measuring end-to-end completion of background jobs | Does not directly measure file download or UI display |

**An SLO can set its measurement boundary at the gateway**, complemented by client/job SLIs. Never label metrics "user-perceived latency" when measuring only the application handler.

### 6.2. Gateway Errors Must Be Counted

If the gateway returns `502`/`503`/`504` before a request reaches the handler, dashboards built solely on handler metrics **miss errors consumers are seeing**. Measure from the public boundary or supplement with gateway metrics without double-counting.

### 6.3. Zero Requests Does Not Mean Healthy

If the API is completely unreachable, handler success/error counters may **stay at zero**. Use synthetic probes and telemetry pipeline health monitoring to detect outages or lost measurement data.

## 7. Choosing an SLI Set Representing Qualities Users Care About

Useful indicator groups:

| SLI type | Illustrative good event | Example failures to catch |
|---|---|---|
| **Availability / successful service** | Valid request receives usable response | 5xx, timeouts, unreachable |
| **Latency** | Valid request resolved within threshold | 200 taking 8 seconds |
| **Correctness** | Returns right resource, amounts, permissions, and semantics | 200 with another tenant's data |
| **Freshness** | Read data no staler than allowed bound | Read model lags 15 min when ≤ 30 s required |
| **Completeness** | Result contains all required parts | Composite 200 missing order lines |
| **Durability / async completion** | Intent commits and is queryable; job finishes by deadline | 202 yet job lost or failed |
| **Notification delivery** | Essential webhook reaches consumer within expected time | Producer commits yet webhook stalls |

You need not set SLOs for every metric. A small API can start with **availability, latency, and correctness guardrails**, adding freshness/async SLIs as use cases demand.

### Diagnostic Metrics Differ from Experience SLIs

- CPU utilization, heap, GC pauses.
- DB connection pools, slow query counts.
- Queue depth, retry attempts, lock waits.
- Cache hit ratio and cache evictions.
- Pod counts, replication lag.
- HTTP traffic volume and bytes.

They explain **why** an SLI degraded; yet a 95% cache hit ratio does not by itself prove clients are satisfied.

## 8. Availability: "Serving the Task" Differs from "Returning 2xx"

Simple definition:

\[
\mathrm{AvailabilitySLI} =
\frac{\text{eligible requests receiving a usable outcome}}
{\text{eligible requests}}
\]

Yet "usable outcome" must follow the operation's contract, **not always 2xx**.

### 8.1. A 404 Can Be a Valid Result

`GET /v1/orders/ord_does_not_exist` returning a well-structured, fast `404` when the resource genuinely does not exist can be the **contract-correct response** for a lookup, not a service outage.

In a synthetic probe looking up a resource known to exist, that same `404` is a **bad event**. Task context defines expectations.

### 8.2. A 200 Can Be a Bad Event

`GET /v1/stock` returns `200`, yet the body shows negative inventory due to a calculation bug. A "non-5xx success" metric counts it as success while business correctness fails.

### 8.3. A 202 Has No Business Outcome Yet

`202 Accepted` says the server accepted the request for further processing, **not guaranteeing background work finished**. It can be a good event for an **acceptance SLI**, yet insufficient for a **job completion SLI**.

### 8.4. Avoid Unconditionally "Excluding All 4xx"

Illustrative interpretation table:

| Outcome | Is it a provider failure in SLI? | Questions to evaluate |
|---|---|---|
| `200/201/204` | Usually good if body/semantics right | Did the actual task complete? |
| `202` | Good for acceptance if contract specifies async | Did the job ultimately succeed? |
| `304` | Possibly good for valid conditional GET | Does client hold valid cached copy and still have permission? |
| `400/422` | Usually not provider fault when caller sent invalid input | Did the server wrongly reject valid requests? |
| `401/403` | Usually not provider fault if genuinely unauthorized | Authn/authz outage or misconfig rejecting valid callers? |
| `404` | Can be right result for arbitrary lookup | Should the resource exist; any drift or outage? |
| `409/412` | Can be valid conflict | Concurrency handled right or spurious server conflicts? |
| `429` | Depends on quota and trigger conditions | Legitimate under-quota traffic throttled due to overload? |
| `500/502/503/504` | Usually bad for eligible traffic | From service, gateway, or upstream? |
| Timeout/reset/no response | Usually bad for eligible attempt | Did caller intentionally cancel? |

**Rules based solely on status class are usually too coarse.** Define eligibility and outcomes per endpoint/task, alongside stable error codes or metadata for classification.

## 9. 4xx: Client Error, Expected Policy, or Provider Fault?

If all `4xx` are excluded from the denominator, a team could accidentally "improve availability" by returning `403` to large numbers of valid requests.

### 9.1. Caller Sends Invalid Input

Example:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"quantity":-3}
```

The server returns `422` per contract. This can be excluded from the **eligible valid-request availability SLI** by definition, while still tracking the **4xx rate** as a developer-experience and documentation-quality signal.

### 9.2. Service Rejects Valid Requests

If a user has permission and sends a valid request yet a permission service outage causes `403`, that is a **provider-caused failure**. Never classify it as a caller error just because the status starts with 4xx.

### 9.3. Expected 429 vs. Abnormal 429

Suppose a contract grants a client 100 requests/minute:

- Client sends 500 requests/minute: `429` per quota is a **policy-enforced response**, not a platform availability failure within committed capacity.
- Client sends 50 requests/minute yet the gateway overloads and returns `429`: that is a **bad event** because the request fell within committed capacity.

Distinguishing them requires trusted gateway admission/quota outcome labels and rate-limit contracts, **not status codes alone**. Never tighten quotas in production just to shrink the denominator and beautify numbers.

### 9.4. Cancellations and 499 (Not a Standard HTTP Code)

Some proxies use **499** to mark client-closed connections. This is a product-specific code, **not a standard HTTP status**. A client may cancel because the user navigated away; yet it may also cancel because the request stalled for 30 seconds. Excluding every 499 from SLIs can hide severe latency or poor experiences.

Distinguish valid cancellations, consumer deadlines, and downstream timeouts using privacy-bounded telemetry.

## 10. Latency: Measure to Usable Results, Not Just Response Headers

A latency SLI can be defined as:

\[
\mathrm{FastRequestSLI}_{500ms} =
\frac{\text{eligible requests returning right outcome within } \le 500\,ms}
{\text{eligible requests}}
\]

The condition **right and fast** is vital. Measuring only duration under 500 ms while counting 20 ms error responses makes a "fail-fast" broken service look great.

### 10.1. Different Timestamps

```text
t0: client initiates request
t1: gateway receives
t2: application handler starts
t3: handler builds result
t4: gateway finishes sending response
t5: client receives full body
t6: client parses JSON and can act
```

Intervals:

- `t3 - t2`: handler processing.
- `t4 - t1`: from gateway receipt to completing response at measurement boundary.
- `t5 - t0`: client request duration, including network and body delivery.
- `t6 - t0`: time until client holds usable data.
- For async jobs: `job_terminal_time - intent_created_time` is a separate metric.

Choose a consistent measurement boundary; avoid naming a metric `api_latency_seconds` without knowing whether it stops at first byte or last byte.

### 10.2. Percentiles vs. Percentage Below Threshold

`p95 latency = 400 ms` means that in the measured distribution, roughly 95% of observations do not exceed that mark. It **does not state** whether those observations were business-correct.

An SLO such as:

> At least 99% of eligible requests produce the right outcome and complete within 500 ms over a 30-day window.

is a **good-event ratio** and pairs easily with an error budget. Percentiles remain helpful for dashboards and diagnostics, yet **never average per-instance p95s** to deduce system-wide p95.

### 10.3. Long-Tailed Distributions

If 99% of requests are fast while 1% take 30 seconds, averages mask a terrible experience for one segment. Monitor p50/p95/p99 alongside threshold exceedance rates; separate endpoints with starkly different workloads rather than blending all endpoints into one p95 curve.

### 10.4. Response Size Affects Latency Too

A `GET /orders` returning 20 summaries may be fast, while another endpoint downloading a 100 MB file should not share the same 500 ms threshold. Split SLIs by **user journey/operation class**, with clear payload bounds and matching completion points.

## 11. Async Tasks: Measure Acceptance and Completion Separately

For `POST /v1/report-exports`, there are two moments:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json

{"operationId":"op_901","state":"QUEUED"}
```

and later:

```json
{
  "operationId": "op_901",
  "state": "SUCCEEDED",
  "downloadUrl": "/v1/report-exports/exp_901/content"
}
```

An **acceptance SLI** might measure:

```text
Good: eligible POST accepted validly,
      provides queryable operationId/Location,
      and HTTP responds within ≤ 500 ms.

Bad: POST times out or response lacks tracking info.
```

A separate **completion SLI**:

```text
Eligible: valid export jobs that were accepted.

Good: job reaches SUCCEEDED before 10 minutes
      and result file exists, is readable,
      matches format and data scope.

Bad: FAILED, lost job, unreadable file,
     or deadline expired before finishing.
```

### 11.1. Count by Job, Not by Polling Call

One job may be polled 100 times while still being one task. Counting 100 `200 RUNNING` GETs as 100 successes distorts completion SLIs. Use `operationId` to attach final outcomes and timestamps.

### 11.2. Deadlines and Job Classes

A 500-row export and a 10-million-row export have different time targets. If both are supported, define job classes, size limits, and success criteria; do not set one unrealistic threshold and exclude large jobs from reports **only after they fail**.

### 11.3. Avoid "Disappearing from the Denominator"

If only completed jobs are counted, jobs stuck forever without a terminal event vanish from metrics. Eligible accepted jobs **must turn bad once past their deadline** or follow rules for incomplete observation time. Handle **right-censoring** at window ends: newly accepted jobs that have not reached their deadline should not arbitrarily be marked success or failure.

## 12. Correctness: A Schema-Valid Response Does Not Guarantee Helping the Consumer

An API may return `200` in 100 ms yet:

- Return prices in the wrong currency/unit.
- Return another tenant's data.
- Fail to apply filters accurately.
- Return duplicate or skipped items on the next page.
- Report a task `SUCCEEDED` without creating the output.
- Create two orders on a POST retry.
- Serve permission-revoked records from cache.

These are **correctness failures**, not HTTP-status availability failures.

### 12.1. Correctness SLIs Need Trustworthy Oracles

To measure "% correct responses," independent verification is required:

- **Synthetic tests with fixtures** having deterministic expected outcomes.
- **Reconciliation** between outputs and authoritative ledgers.
- **Sampling audits** with controlled permissions and data access.
- **Business invariant checks**, e.g., totals/currencies, uniqueness, no overselling.
- **Cross-tenant negative probes** in safe environments.
- **Categorized consumer-reported invalid outcomes** verified against sources, never treating reports blindly as absolute truth.

Do not count "schema validation PASS" as a general correctness SLI; schemas do not prove amounts or permissions are accurate.

### 12.2. Rare Yet High-Severity Errors

A data exposure or miscalculated money error might affect only a few requests in a million. It still demands **security/integrity guardrails and dedicated incident workflows**, never averaged away against 10 ms latency wins in an overall success rate.

### 12.3. Correctness Metrics Rarely Have a Full Denominator

If only 1,000 requests out of 1 million are audited, you are measuring **sampled correctness**, not 100% verified traffic. State sampling methods, coverage, bias, and confidence; mark "insufficient evidence" when data is lacking instead of filling in 100%.

## 13. Freshness: Accurate Data That Is Too Old Still Delivers a Bad Experience

A warehouse dashboard displays pack-ready orders from a lagging read model. Returning `200` fast with a 15-minute-old list can cause staff to pack cancelled or already-shipped orders.

A freshness SLI:

\[
\mathrm{FreshSLI} =
\frac{\text{eligible reads with data lag within limit}}
{\text{eligible reads}}
\]

Measuring this requires defining the **source timestamp** and **read timestamp**. Example:

```json
{
  "warehouseId": "wh_9",
  "asOf": "2026-11-27T08:59:55Z",
  "generatedAt": "2026-11-27T09:00:00Z",
  "items": [{"id":"ord_401","status":"READY"}]
}
```

Here `asOf` is the source/read-model watermark, while `generatedAt` is response creation time—**not automatically proving all items come from the same snapshot**. Composite multi-source responses may need separate timestamps per section.

### 13.1. Replication Lag Is Not Always Consumer-Observed Lag

Average 2-second replica lag may look fine while certain warehouse partitions lag by 2 minutes. A consumer-focused freshness SLI must reflect **reads actually returning data**, not merely DB-wide replication lag metrics.

### 13.2. Do Not Treat Stale Information as Authority for Commands

A UI may tolerate a read model lagging by seconds, yet on `POST /orders/{id}/start-packing`, the authoritative service must check current version, state, and permissions. Read freshness targets never replace write concurrency control.

## 14. Partial Results and Completeness: 200 Is Not Enough to Call Good

An endpoint aggregates order, payment status, and warehouse info. If Warehouse Service times out, it might return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orders": [{"id":"ord_401","status":"READY"}],
  "warehouse": null,
  "meta": {
    "completeness": "PARTIAL",
    "unavailableSections": ["warehouse"]
  }
}
```

This is an **illustrative JSON contract**, not a default HTTP interpretation of partial success. An API may return `200` with explicit completeness metadata or reject the whole request; choose according to task semantics.

If the consumer only needs order IDs to render a list, the result above may still be **usable**. If it needs warehouse data to dispatch shipping, it is a **bad event**.

### Defining Quality by Task

| Task | Can partial count as good? | Condition |
|---|---|---|
| List orders to find order ID | Possibly, if missing fields are optional | Consumer knows which section is missing and does not misinterpret |
| Calculate shipping fee | No, if warehouse/tariff missing | Never default a fake fee |
| Executive dashboard | Possibly, labeled "incomplete data" | Contract does not treat missing KPIs as exact totals |
| Confirm payment | No, if authoritative outcome missing | Must reconcile; never assume success |

Never use `206 Partial Content` to represent "JSON missing business sections"; `206` carries HTTP byte-range semantics. `207 Multi-Status` belongs to WebDAV and is not automatically required for composite APIs.

## 15. Defining Concrete SLOs per Consumer Journey

A good SLO states **population, measurement, good criteria, denominator, window, target, and exclusions** explicitly.

| Consumer journey | Suggested SLI | Illustrative SLO |
|---|---|---|
| Read warehouse order queue | Eligible list requests returning authorized, complete data within ≤ 500 ms at gateway | ≥ 99.0% over 30 days |
| Look up order by known ID | Valid lookups returning accurate representation or semantic error within ≤ 300 ms | ≥ 99.5% over 30 days |
| Synchronous order creation | Eligible create intents committing once with lookup result ≤ 5 s | ≥ 99.9% over 30 days |
| Create export job | Eligible submissions receiving durable operation ID ≤ 1 s | ≥ 99.9% over 30 days |
| Export completion | Eligible jobs producing valid file ≤ 10 min | ≥ 99.0% over 30 days |
| Order change sync | Eligible updates visible in change feed within 30 s | ≥ 99.5% over 30 days |
| Essential event webhook | Eligible events reaching consumer endpoint before agreed deadline | Depends on network/client responsibility; boundary clearly defined |

**All targets are hypothetical for learning design**, not mandatory standards. Pick targets from user needs, current baselines, budgets, and technical capabilities rather than copying table numbers straight into production.

### 15.1. Avoid Collapsing Everything into One Number

If order creation is fast and accurate yet webhooks fail, an overall "POST 2xx" SLI masks the downstream outage. For independent quality dimensions, maintain **a small set of related SLIs** or a strict compound good-event definition (accurate *and* fast), rather than arbitrary weighted averages like 50% latency + 50% availability.

### 15.2. Set Targets by User Action, Not Just Endpoint

One user journey may span GET catalog, POST order, poll operation, and receive webhook. A **"checkout completed"** SLO can be measured via a business intent ledger or client telemetry, while endpoint SLIs help localize faults. Both layers complement each other.

## 16. Measurement Windows: 5 Minutes, 7 Days, or 30 Days?

A success rate without a time window is hard to interpret:

```text
Over 5 minutes:     100 / 100 good requests = 100%
Over 24 hours:    9,700 / 10,000 good = 97%
Over 30 days:   299,000 / 300,000 good ≈ 99.667%
```

Same service, different windows yield different views.

**Rolling windows** like the trailing 30 days reflect recent incidents and avoid calendar resets, though past incidents affect the SLO until bad events age out. **Calendar windows** like UTC months align well with periodic reporting, yet reset sharply with tiny sample counts early in the period.

Define:

- Lookback interval (rolling 7/28/30 days or calendar month).
- Timezone and timestamp rules for requests/jobs spanning window boundaries.
- How jobs still awaiting deadlines at window close are counted.
- **Pre-agreed** maintenance exclusions, never added retroactively after an outage.
- Included regions, consumers, and environments.
- Versioned SLO definitions when windows or eligibility change.

**Changing the measurement window changes results even when the system is unchanged.** Never compare two figures as the same metric if definitions shifted.

## 17. Error Budgets: Translating Targets into Allowed Unhealthy Volume

For an event-ratio SLO:

\[
\mathrm{AllowedBadEvents} = N \times (1-T)
\]

Where `N` is eligible events and `T` is the target ratio.

Example:

```text
SLO: 99.9% over rolling 30 days
Eligible order intents: 1,000,000
Allowed bad: 1,000,000 × (1 - 0.999) = 1,000
Actual bad: 1,200
Budget consumed: 120%
Over budget: 200 bad intents
```

### 17.1. Request Budgets Differ from Time-Based Downtime

If an SLO measures **24/7 time availability** over 30 days, 0.1% of 30 × 24 × 60 minutes equals **43.2 minutes**. Yet if the SLO measures **request ratio**, 0.1% is a fraction of bad requests, **which cannot automatically convert to 43.2 minutes of outage**. One minute during peak traffic impacts far more users than an hour with zero traffic.

### 17.2. Budgets Are Not Licenses to Break Things

A team with plenty of budget left must still fix security incidents, wrong billing, or unauthorized data returns. Error budgets govern reliability-vs.-velocity trade-offs, never excusing contract breaches.

### 17.3. Do Not Average Three Different Risk Types Together

Slow catalog reads, failed checkouts, and leaked personal data are not equivalent. Pair journey SLOs with **security/integrity guardrails** governed by separate incident processes.

## 18. Burn Rate: Detecting Budget Consumption Speed

**Burn rate** compares the current bad-event fraction against the error ratio permitted by the SLO:

\[
\mathrm{BurnRate} =
\frac{\mathrm{ObservedBadFraction}}{1-\mathrm{SLOTarget}}
\]

With a 99.9% SLO:

```text
Allowed bad fraction = 0.1% = 0.001
Observed bad in recent 1h = 0.6% = 0.006
Burn rate = 0.006 / 0.001 = 6
```

A burn rate of `6` means errors during that window are occurring at six times the sustainable average allowed by the target. It **does not mean 600% of total budget is already spent**, because duration and traffic distribution matter.

### Why Use Multi-Window Alerts?

Short windows like 5 minutes catch new outages quickly yet are noisy with small samples. Long windows like 1 hour reduce noise yet alert slower. A multi-window policy might require:

```text
Fast burn for a rolling-30-day 99.9% request SLO:
  error ratio in 1h > 14.4 × 0.001
  AND error ratio in 5m > 14.4 × 0.001

Slow burn:
  pairs of longer windows, such as 6h and 30m,
  with lower thresholds chosen for the workload.
```

**Thresholds are engineering examples, not mandatory defaults for every API.** An endpoint receiving a few requests per hour requires different monitoring and alerting from a system serving millions of requests/minute.

### Zero Traffic Differs from Zero Errors

If there are no eligible events, the ratio is undefined. Never auto-display 100% good. Add synthetic probes, heartbeat/telemetry health checks, and alerts detecting unexpected drops to zero traffic.

## 19. What Should a Complete SLO Definition Look Like?

Illustrative **application-defined** specification, not a built-in Prometheus/OpenAPI schema:

```yaml
id: warehouse-queue-read-v1
owner: warehouse-api-team
consumer_journey: render_packable_orders
event_kind: http_request_attempt
measurement_boundary: public_api_gateway
scope:
  route: GET /v1/warehouse-work-queue
  environment: production
  supported_regions: all_published_regions
eligible:
  authenticated: true
  valid_input: true
  within_contract_quota: true
good:
  response_contract_valid: true
  response_complete_for_task: true
  duration_ms_lte: 500
target: 0.99
window:
  kind: rolling
  length_days: 30
reporting:
  minimum_eligible_events: 1000
  no_data_state: insufficient_observations
diagnostics:
  - gateway_http_status
  - upstream_error_rate
  - request_duration_histogram
```

It specifies scope, boundary, denominator, good conditions, target, and data sufficiency.

**Not every gateway knows whether responses actually match tenant isolation or money calculations.** Where correctness can only be verified via probes/audits, separate **online HTTP SLIs** from **correctness guardrails**, documenting coverage and cadence. Never label all traffic "correct" if only status and latency were checked.

### Versioning SLO Definitions

Changing how `429` or `404` is classified, or shifting latency end-points from response headers to full body receipt, changes the SLI itself. Store `slo_definition_version`, document changes, and avoid assuming pre/post charts share identical semantics.

## 20. Metrics, Logs, and Traces Support One Another

Three main observability sources:

| Source | Role | Limitations |
|---|---|---|
| **Metrics** | Aggregated counters and histograms for SLIs/alerts | Little per-request detail when labels are properly bounded |
| **Logs** | Outcomes, error codes, and investigation context | PII risks and high costs if logging raw bodies |
| **Distributed traces** | Paths through gateway, services, DBs, queues, upstreams | Sampling may not represent full traffic |

For broad traffic SLIs, counters at the right boundary generally beat **counting over sampled traces**.

### Metric Examples

```text
api_sli_events_total{
  journey="warehouse_queue_read",
  result="good"
}

api_sli_events_total{
  journey="warehouse_queue_read",
  result="bad"
}

api_http_request_duration_seconds_bucket{
  route="/v1/warehouse-work-queue",
  method="GET",
  le="0.5"
}

api_job_sli_decisions_total{
  job_class="small_export",
  result="good"
}
```

These names are **lesson-defined instrumentation**, not built into frameworks. `api_sli_events_total` increments only for eligible attempts once outcomes are classified; ineligible requests are tracked in separate metrics.

### 20.1. One Event Must Be Counted Only Once

Never sum counters from both gateway and origin to count the same public request. Specify `boundary=public_gateway` and define **which point holds authority for classifying good/bad**. If metrics emit at both start and end, prevent double-counting.

### 20.2. Labels Must Maintain Controlled Cardinality

Use finite route templates, methods, regions, journeys, release tiers, and results. Never use raw user IDs, very high-cardinality tenant IDs, order IDs, request IDs, idempotency keys, emails, tokens, or URLs with secret queries as labels.

Traces/logs can hold correlation IDs under security policies, **never raw credentials or PII**.

## 21. PromQL: SLI from Good Events and Eligible Events

Assuming only eligible requests enter `api_sli_events_total` with `result` equal to `good` or `bad`:

```promql
sum(
  increase(
    api_sli_events_total{
      journey="warehouse_queue_read",
      result="good"
    }[30d]
  )
)
/
sum(
  increase(
    api_sli_events_total{
      journey="warehouse_queue_read"
    }[30d]
  )
)
```

Denominator count:

```promql
sum(
  increase(
    api_sli_events_total{
      journey="warehouse_queue_read"
    }[30d]
  )
)
```

### 21.1. Avoiding Misleading Measurements at Zero Traffic

If the denominator is zero, the ratio is **undefined**, not 100%. Display `No data` or `Insufficient traffic` per policy and run a separate synthetic availability probe.

### 21.2. Limits of Prometheus Counters

`increase`/`rate` handle counter resets and extrapolate across samples. Results do not replace exact transactional event ledgers. Check 30-day retention, scrape gaps, label changes, duplicate exporters, and metric ingestion delays.

For SLIs counting jobs and deduplicating by intent, durable ledgers/warehouses may be needed alongside metrics.

### 21.3. Never Turn an Event-Based SLI into a Time-Based SLI

The query above counts requests, not minutes online. If nobody calls for 30 minutes, it cannot automatically tell whether the endpoint was available during those 30 minutes.

## 22. PromQL: p95 for Diagnosis, Good Ratio for Commitments

A histogram at the public gateway:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      api_http_request_duration_seconds_bucket{
        route="/v1/warehouse-work-queue",
        method="GET"
      }[5m]
    )
  )
)
```

This is a **Prometheus classic histogram** example. Native histograms use different syntax/aggregation. Bucket-based p95 is an approximation dependent on bucket resolution.

### 22.1. Why Do Buckets Need to Match SLO Thresholds?

If the SLO states ≤ 500 ms, you need an `le="0.5"` bucket or an instrumented good-event condition evaluated at completion. If a histogram has only 0.1, 1.0, and 10.0 second buckets, you cannot accurately count requests ≤ 0.5 seconds from those buckets.

### 22.2. Do Not Average Pod p95s

```text
p95 pod A = 100 ms
p95 pod B = 900 ms

(100 + 900) / 2 = 500 ms
→ NOT the system-wide p95.
```

Merge **distributions** before computing quantiles or measure good-event ratios directly. A fast 500 error cannot count as a good latency event under an SLO requiring "correct response within deadline."

### 22.3. Distinguishing First-Byte from Last-Byte Measurement

A streaming or large-file endpoint may send response headers quickly yet take long to deliver the body. If consumers need the entire file before acting, time-to-first-byte misrepresents their experience. Pick the right endpoint class and published measurement end-point.

## 23. Prometheus Multi-Window Burn-Rate Alerts

An alert example for a 99.9% SLO:

```yaml
groups:
  - name: consumer-api-slo
    rules:
      - alert: WarehouseQueueErrorBudgetFastBurn
        expr: |
          (
            sum(rate(api_sli_events_total{
              journey="warehouse_queue_read",
              result="bad"
            }[1h]))
            /
            sum(rate(api_sli_events_total{
              journey="warehouse_queue_read"
            }[1h]))
          ) > (14.4 * 0.001)
          and
          (
            sum(rate(api_sli_events_total{
              journey="warehouse_queue_read",
              result="bad"
            }[5m]))
            /
            sum(rate(api_sli_events_total{
              journey="warehouse_queue_read"
            }[5m]))
          ) > (14.4 * 0.001)
        for: 2m
        labels:
          severity: page
        annotations:
          summary: "Warehouse queue consumer SLO burn is high"
```

**This is an illustrative rule, not a universal production config.** Ensure exact metric semantics, complete data, minimum-event thresholds for low traffic, and no-data alerts. The alert above does not tell whether the fault sits in the gateway, auth, DB, or network; dashboards/runbooks must support investigation.

### 23.1. Do Not Keep Paging for Past Errors Just Because the Monthly SLO Is Still Missed

A rolling 30-day SLO can remain below target after an incident ends. Use **burn rate** to page on active budget consumption; use budget reports for improvement priorities and release reviews.

## 24. Segmenting So Large Groups Do Not Mask Heavily Impacted Consumers

An overall success ratio can hide a small group:

```text
Consumer group A:
  999,000 requests, 99.99% good

Consumer group B:
    1,000 requests, 60% good

Overall:
  nearly 99.95% good, while group B suffers severely.
```

Useful slices:

- Journey: create order, list orders, export.
- Region/edge POP.
- Client class or SDK version.
- Priority tiers with separate agreements.
- Read/write and sync/async.
- Error source: gateway, policy, storage, partner.

Use guardrails/synthetic probes for low-traffic regions or customer groups, while **avoiding per-user/per-order metric labels**. Choose operationally meaningful slices within cardinality bounds.

### Overall Rates Can Look Good While Risk Is Unacceptable

One tenant experiencing a 100% outage for 5 minutes while others run smoothly barely moves an overall SLO. Maintain scoped alerts or incident classifications so localized impact is not overlooked.

## 25. Low Traffic: One Bad Event Can Drop an SLO Sharply

An endpoint receives 10 requests/day, or 300 requests/30 days. With a 99.9% target:

```text
Allowed bad = 300 × 0.001 = 0.3 events

1 bad event:
  success = 299 / 300 ≈ 99.667%
  under SLO target 99.9%.
```

Consider:

- Does the target fit the task?
- Can synthetic traffic catch failures when nobody is calling?
- Should scheduled runs/jobs be measured instead of raw HTTP attempts?
- Are samples large enough to separate real signal from tiny variance?
- Is a different window needed, rather than lowering targets after incidents?

**Two successful attempts do not prove high reliability.** Record data coverage and never treat zero traffic as 100%.

## 26. Synthetic Probes, Client Telemetry, and Real-User Monitoring

| Measurement point | Benefits | Limitations |
|---|---|---|
| Synthetic HTTP GET | Detects unreachability even at zero traffic | Covers only defined paths/regions |
| Synthetic business journey | Verifies create→poll→result and data correctness | Causes side effects; needs fixtures/cleanup |
| Client SDK telemetry | Sees retries, deadlines, parsing | Not sent by all partners; sampling bias |
| Browser/mobile RUM | Measures real network and behavior | Ad blockers/offline/crashes drop metrics |
| Gateway metrics | Full coverage of requests entering edge | Misses full journey or pre-gateway network |
| Job ledger/reconciliation | Measures terminal outcomes for intents | Needs durable state storage and deadline policies |

Synthetic probes issuing POSTs or payments must use **test tenants, idempotency keys, cleanup, and simulated dependencies per policy**, causing zero side effects on real customers.

### Do Not Treat Reporting Clients as All Consumers

An SDK that reports telemetry only after a successful response misses crashes and offline failures. Client-side SLIs must state collection/sampling rules, lost observations, and representativeness. **Separate user-perceived SLIs from provider-attributed SLIs** when external network errors occur, rather than silently dropping all network failures.

## 27. Distributed Tracing Explains Why an SLI Dropped

A request taking 2.4 seconds:

```text
Gateway queueing          250 ms
Order API logic           150 ms
Inventory DB               40 ms
Payment upstream        1,800 ms
Serialization              30 ms
Other/network          remaining
```

Spans can **overlap**, so never blindly add durations to compute end-to-end latency. Inspect the critical path, retries, and upstreams.

W3C Trace Context `traceparent`/`tracestate` correlates calls, **not authorization proof**; never trust caller-sent trace IDs as tenant authentication.

Safe trace fields include operation name, route template, status, downstream service, region, deployment version, and access-controlled correlation IDs. Avoid recording raw tokens, cookies, URLs with secrets, or request/response bodies with PII.

### Sampling Caveat

If only 1% of traces are stored, or tail-based sampling retains mostly error traces, success ratios inside the trace store **do not represent total traffic**. SLIs must use full metrics/ledgers or proven estimators, never raw sampled trace counts directly as denominators.

## 28. Structured Logging and Measurement Health

An illustrative log:

```json
{
  "timestamp": "2026-11-27T09:00:00Z",
  "requestId": "req_example_901",
  "operation": "POST /v1/orders",
  "apiVersion": "v1",
  "httpStatus": 504,
  "durationMs": 2480,
  "outcomeClass": "PROVIDER_TIMEOUT",
  "sliEligibility": "ELIGIBLE",
  "sliResult": "BAD",
  "region": "example-region"
}
```

No raw payloads, bearer tokens, cookies, card data, addresses, or signed URLs needed. Use Request IDs in access-controlled logs/traces, never as high-cardinality metric labels.

### Reasons Metrics Can Be Wrong

- Gateway drops metrics under overload.
- Collector/scraper stops ingesting data.
- Route labels change across releases.
- Counters increment only on success paths, missing exceptions.
- Workers crash before recording terminal status.
- New region deployed without exporters.
- Pending jobs dropped from samples after passing deadlines.
- RUM fails to transmit poor experiences.

Monitor **ingestion lag, missing series, exporter health, synthetic heartbeats, counter resets, and unclassified outcomes**. Broken monitoring must never display as the API meeting its SLO.

## 29. Using SLOs to Govern Releases and Incident Response

A useful SLO drives **action when met or missed**, not merely a percentage chart.

```mermaid
flowchart TD
    A[Observe SLI and error budget] --> B{Consumers harmed / fast burn?}
    B -- Yes --> C[On-call: mitigate impact first]
    C --> D[Rollback / feature gate / restore dependency]
    D --> E[Verify journey recovers]
    E --> F[Root-cause analysis and add regression tests]
    B -- No --> G{Sufficient budget remaining per policy?}
    G -- No --> H[Prioritize reliability work / lower release risk]
    G -- Yes --> I[Continue releasing with canary guardrails]
    H --> A
    I --> A
    F --> A
```

### 29.1. Error Budget Policies Must Be Agreed Organization-Wide

An illustrative policy:

- **Fast burn impacting order creation:** page on-call and evaluate rollback/feature flags.
- **Very low remaining budget:** consider deferring high-risk changes, prioritizing fixes for recurring causes.
- **Remaining budget yet correctness/security incident:** handle per severity without delaying under general SLO excuses.
- **Canary rollout:** compare candidate SLIs against baseline per consumer segment while watching guardrails.
- **Post-incident:** update runbooks, tests, SLI assumptions, and ways to shorten detection/recovery time.

There is no mandatory rule "zero budget freezes all deploys." Policies should reflect customer risk, recoverability, and operational accountability.

### 29.2. Alerts Must Connect to Specific Decisions

A valuable alert states:

1. Which consumer journey is impacted.
2. SLO target, recent bad rate, and alert window duration.
3. Affected regions/client cohorts.
4. Matching dashboard and trace filters without exposing PII.
5. Localization clues: gateway, auth, DB, cache, queue, external service.
6. Impact-reducing actions **that preserve correctness**.
7. Owner/on-call/escalation.
8. How to verify recovery via **consumer experience**, not merely green health checks.

### 29.3. SLOs and Release Guardrails Differ

A deployment raising p95 by 30% over 10 minutes may not yet breach a 30-day SLO; the canary should still pause if clear signals show tail latency/error rates degrading. Conversely, a month with a low SLO from an older incident should not automatically block a release that actually improves the system. Pair **short-window canary criteria** with **long-window budget policies**.

## 30. Testing Measurement Systems Like Testing an API Contract

Telemetry drives decisions. If metrics are wired incorrectly, dashboards can read 99.99% while customers suffer outages.

### 30.1. Testing Each Classification Case

| Input / outcome | Expected in illustrative HTTP-attempt SLI |
|---|---|
| Valid GET, 200 right body, 100 ms | Eligible, good |
| Valid GET, 200 right body, 800 ms; target 500 ms | Eligible, bad |
| Valid GET, 500 in 10 ms | Eligible, bad |
| Valid GET, 504 from gateway | Eligible, bad, even if handler never saw it |
| Wrong-type request, 422 valid validator | Outside valid-request eligible set; track 4xx separately |
| GET missing ID, 404 per contract | Classified by lookup type and resource expectation |
| Valid under-quota request gets 429 due to platform overload | Eligible, bad |
| Over-published-quota request gets 429 | Policy outcome; eligibility per contract |
| Client closes connection when leaving screen | Needs cancellation policy; do not drop all blindly |
| Browser loses network before reaching gateway | Unseen by gateway; client/synthetic has separate signals |
| 202 creates job yet job FAILS | Acceptance may be good; completion must be bad |
| 200 partial response missing required section | Bad per completion/correctness SLI |
| 304 with valid cached copy and permissions | Can be good for conditional GET |
| 304 when caller lost permissions | Security/contract failure despite fast response |

**Never assume a status is always good or bad across all tasks.** Test fixtures must know whether the request is valid, the caller is authorized, the workflow type, and the expected output.

### 30.2. Testing Counter and Histogram Logic

- Each finished eligible attempt contributes **exactly one event** to good or bad.
- Invalid attempts do not sneak into the denominator via another code path.
- Counters increment on exceptions/gateway rejections too, not only handler returns.
- Retried responses count as **multiple attempts**, yet only one intent in intent SLIs.
- Duration histograms record accurate seconds/ms units and start/stop boundaries.
- Route template labels generate no high-cardinality paths/raw IDs.
- Metric versions/labels stay consistent across rolling deployments.
- When collectors fail, the system emits missing-data warnings/health signals.
- Workers/jobs are classified once at terminal state, not counted as both FAILED and SUCCEEDED across retries.
- Canary/synthetic traffic is separated so it does not skew production user SLIs.

### 30.3. Testing What Counters Cannot Prove

Cross-tenant leaks, wrong monetary totals, lost orders, or duplicate charges require **contract/security/invariant tests**, reconciliation, and dedicated incident monitoring. Gateway `result="good"` counters based on status cannot verify business correctness on their own.

## 31. Background Job SLIs Must Handle Cohorts and Deadlines

A common bug is counting only finished jobs:

```text
During the day:
  95 jobs SUCCEEDED
   5 jobs FAILED
  20 jobs RUNNING stuck forever

If counting only terminal jobs:
  95 / (95 + 5) = 95%

Yet 20 stuck jobs vanished from the denominator.
```

For completion-before-deadline requirements, define **cohorts**:

> Each eligible job accepted during a chosen interval is scored once after its individual deadline expires: good if before deadline it SUCCEEDED and produced usable output; bad if FAILED or lacking accurate output before deadline.

### 31.1. Jobs Not Yet Due Must Not Be Arbitrarily Classified

Suppose the deadline is 10 minutes and the measurement window closes at 12:00:

- Job accepted at 11:20, still unfinished at 12:00 → bad.
- Job accepted at 11:55, still RUNNING at 12:00 → **insufficient time to judge**, needs pending/cohort lag or wait until 12:05.
- Job accepted at 11:20, succeeded at 11:35 → bad for an SLO ≤ 10 minutes, even though it eventually succeeded.
- Job accepted at 11:55, succeeded at 12:03 → good when scored after 12:05, if output file is valid.

Dashboards do not have to wait a whole day to render, yet they must avoid prematurely marking fresh jobs as successes or dropping them from denominators.

### 31.2. When Publishing "Completion Within X"

Define:

- Start time: when the valid request was **durably accepted** or when the worker began?
- End time: when the job wrote `SUCCEEDED` or when the file became **downloadable**?
- How retries/cancellations count: one intent or multiple executions?
- Do large and small jobs share a class?
- How are output checksums/row counts/snapshots verified?
- If downstream upload stalls or notifications drop, is the task complete?
- Is operation/resource retention long enough for consumers to retrieve results?

### 31.3. Never Use Polling HTTP 200 as Job Success

`GET /operations/{id}` returning `200 RUNNING` is a good **status lookup** response, yet background work is unfinished. Keep these as two distinct SLIs when measuring both poll endpoint availability and job completion.

## 32. Webhooks and Dependency on External Consumers

A producer may commit:

> At least 99.9% of critical events are **delivered to the registered endpoint** within 60 seconds, per webhook delivery success criteria.

Yet clarify that **downstream endpoints are operated by the consumer** and recognize how far the producer can observe results.

| Milestone | Measurable by producer? | Means consumer business task completed? |
|---|---|---|
| Event written to outbox | Yes | Not yet |
| Webhook enqueued | Yes | Not yet |
| HTTP request to consumer returns 2xx | Yes, as delivery observation | Uncertain if consumer processed business logic |
| Consumer saves event to durable inbox | Only if contract defines clear ACK semantics | Closer, yet side effects still uncertain |
| Consumer completes business work | Usually needs callback/ack or separate reconciliation | Yes, per outcome contract |

### 32.1. 2xx Acknowledgment Is Not End-to-End Business Success

A webhook receiver might return 200 immediately upon queuing an event while its worker fails later. The producer cannot measure consumer-side **business completion** without additional feedback/contracts.

### 32.2. Consumer-Caused Failures Still Affect Experience

A partner's webhook endpoint returning 503 may sit outside the producer's control to fix, yet the event still failed timely delivery. Keep two views:

- **Delivery experience SLI:** what the consumer actually experienced.
- **Provider-attributed SLI:** only failures within defined provider responsibility.

If excluding external failures from provider SLOs, classify from verifiable evidence rather than dropping all external-endpoint 5xx without disclosure.

### 32.3. Count Attempts and Events Separately

A webhook retried 10 times is still **one event needing delivery**. Measuring successful attempts / total attempts makes heavily retried events look tiny; counting only final success hides slowness. Use event identity, delivery deadlines, and deduplication to measure properly.

## 33. Security, Personal Data, and Fairness Are Independent Guardrails

A good SLI cannot be treated as proof an API protects privacy.

A 70 ms, HTTP 200, schema-valid response returning Tenant A's information to Tenant B is a **security incident**, never a good event just because it was fast and 2xx.

### 33.1. Controls That Must Accompany SLOs

- Check object-level and field-level authorization across all paths, including cache hits/batches/includes.
- Track denied request rates without turning every `403` into a provider fault.
- Audit sensitive actions per data classification.
- Ensure metrics never contain tokens, raw user IDs, or PII as labels.
- Check logs/traces and dashboards for retention, access control, and redaction.
- Monitor request payloads and response sizes to prevent resource abuse.
- Never beautify latency by rejecting valid traffic from a tenant group.
- Maintain synthetic cross-tenant negative tests and dedicated incident policies for data exposure.

### 33.2. Fairness Across High-Volume and Low-Volume Consumers

A volume-weighted SLI can be dominated by large consumers. If contracts promise service levels by tenant class or region, inspect those cohorts separately. Never "optimize SLOs" by serving big tenants well while neglecting low-volume cohorts.

### 33.3. Consumer Data Rights in Telemetry

Client SDKs may collect request timing, status, environment, and version, yet must not collect tokens, customer names, or transaction details outside permitted purposes/bases. Publish appropriate data/telemetry policies when SDKs share logs back with producers.

## 34. Scenario: Calculating SLI/SLO from Simulated Real Data

A `GET /v1/warehouse-work-queue` API is measured from the public gateway with target:

> At least **99.5% of eligible requests** receive a contract-valid response and finish within **500 ms**, over a rolling 30 days.

Over 30 days there are **100,000 eligible requests**, partitioned into **mutually exclusive** groups:

| Outcome group | Events | Quality |
|---|---:|---|
| Valid response, ≤ 500 ms | 99,180 | Good |
| Provider-side 5xx/timeout | 300 | Bad |
| Misapplied 429 on valid under-quota requests | 100 | Bad |
| 2xx valid response yet > 500 ms | 400 | Bad |
| Fast 2xx yet body missing required field | 20 | Bad |
| **Total** | **100,000** |  |

Additionally, 3,000 requests from invalid callers received contract-valid `400`/`422`; under the approved SLI definition, **they are excluded from the 100,000 denominator** and tracked in a separate metric.

### 34.1. Calculating the Ratio

\[
\mathrm{SLI}=\frac{99{,}180}{100{,}000}=99.18\%
\]

Target is 99.5%, so:

```text
Allowed bad = 100,000 × (1 - 0.995) = 500
Observed bad = 300 + 100 + 400 + 20 = 820
Budget consumed = 820 / 500 = 164%
Exceeded by = 320 bad requests
```

**Conclusion: SLO missed**, even though server `2xx rate` reports higher because it ignores slow 2xx or missing-field responses as experience failures.

### 34.2. Why Not Sum Errors When They Overlap?

In this example, rows were declared **mutually exclusive**. In real environments, a 500 response might also take 3 seconds. Adding "5xx count" and "slow count" without clear boundaries double-counts the same event.

**Each eligible event must receive a single good/bad verdict for good-event ratios**; error categories can be multi-labeled for diagnosis, yet total bad events must be a **union**, not a sum of overlapping sets.

### 34.3. Adding Slices

Suppose most of the 400 slow responses came from Region B. Overall SLI catches the miss, while slicing by region isolates it and stops high volume in Region A from hiding B's outage. Do not infer root cause from a slice alone; verify with traces and dependency metrics.

## 35. Writing Contract Tests for SLI Instrumentation

A test harness can send traffic with known outcomes and cross-check **SLO counters** against actual responses. This catches metric paths that drop exceptions or double-count.

### 35.1. A Deterministic Test Scenario

```text
Given:
  synthetic test tenant, 10 valid GETs, max latency 500 ms

Outcomes induced:
  6 correct responses under threshold
  2 responses HTTP 200 yet take 800 ms
  1 gateway 504 before origin handler runs
  1 response HTTP 200 under threshold yet missing required field

Expected:
  eligible SLI decisions = 10
  good = 6
  bad = 4
  SLI = 60%

Additionally:
  2 invalid GETs produce correct 400 validation errors
  and do NOT appear in this valid-request SLI denominator.
```

Run tests with controlled clocks/fault injection rather than flaky `sleep` calls for 800 ms. Use test-harness-controlled timestamps or server test clocks.

### 35.2. Verifying Metrics at the Right Measurement Point

1. Check raw HTTP responses through the gateway.
2. Check `good`/`bad` counters increment as expected after letting the telemetry pipeline flush.
3. Verify the API handler does not emit duplicate events alongside the gateway.
4. Verify route labels stay fixed, with no IDs/PII.
5. Verify no-data/telemetry-errors are never recorded as good.
6. Verify label/definition consistency across two-version deployments.
7. For job SLIs, verify deadline expiry and once-only terminal events per cohort.

### 35.3. Client Retries and High Cardinality

Send three HTTP attempts using the same `Idempotency-Key`: HTTP SLIs can record three outcomes while **business intent SLIs record one**. Never make the key itself a metric label; the test harness can use IDs inside an authorized ledger/trace to verify results.

## 36. SLI/SLO Quality Test Matrix

| Scenario | What to verify |
|---|---|
| 200 right body yet slow | Bad for good-and-fast SLO |
| 200 wrong-schema body | Status 200 alone not treated as good |
| 200 with another tenant's data | Security incident despite fast response |
| 202 job later FAILS | Acceptance and completion separated |
| 202 job stuck past deadline | Bad after deadline; not lost from denominator |
| GET operation 200 RUNNING | Good for status lookup, not yet good job completion |
| HTTP 304 with valid permissions | Valid conditional response, classified per contract |
| 304 after caller lost permissions | Authorization/contract failure |
| Valid 400 invalid input | Not attributed as provider failure if excluded by definition |
| 403 from authz service outage | Scored as provider-caused failure |
| 404 on missing resource | Good/bad per lookup scenario |
| 429 exceeding contract quota | Policy outcome; separate metrics |
| 429 from gateway overload under quota | Bad if eligible request |
| 499 from client cancellation | Classified per cancellation policy, not dropping all 499s |
| Gateway 502/503/504 | SLI catches fault even if handler missed it |
| Client loses network before gateway | Client/synthetic SLI catches it; gateway SLI does not measure it |
| One intent retried 5 times | HTTP attempts and business intents counted separately |
| Same-key retry creates 2 resources | Correctness failure despite 2xx responses |
| Partial JSON missing required part | Bad per task semantics |
| Stale read-model data | Freshness SLI has oracle/timestamp |
| Histogram lacks bucket at 500 ms | Cannot claim accurate measurement at threshold |
| Averaging two pods' p95s | Detects wrong aggregation method |
| Telemetry collector off | No-data warning, never shows 100% |
| Storing only sampled error traces | Not used as representative denominator |
| Region B failing badly while A fine | Dashboard slice/guardrails detect it |
| One day with zero traffic | Handled via synthetic probes/coverage |
| Slow file download completion | SLI picks last byte/usable outcome per task |
| Tenant permissions change between GET and retry | No data leaked from ledger/cache |
| Rolling vs. calendar 30-day window | Definition versioned and auditable |
| Unknown error code/server version | Outcome classification does not default to good |
| Canary increases 429s on valid customers | Guardrail/rollout policy catches it |
| SLI event emitted twice | Total eligible count not doubled |

## 37. Case Exercise: "Green API" Yet Partners Keep Complaining

A team operates an order-integration platform:

- Server dashboard shows `99.99% HTTP 2xx` and `p95=80ms`.
- Gateway returns 504 on some requests that never reach the handler.
- `POST /orders` returns `202` fast, yet 3% of jobs fail 15 minutes later.
- SDK auto-retries with a new idempotency key, creating occasional duplicate orders.
- Gateway returns 429 on quota breaches, yet also returns 429 when backend overloads below quota.
- Some GET orders return `200` with lists 10 minutes stale; UI needs freshness ≤ 30 seconds.
- RUM reports only successful requests.
- Traces use tail-based sampling retaining mostly failed requests.
- Asia group sends 100,000 requests/day; Europe sends only 200 requests/day and is failing 50%.
- Metrics come only from application handlers, not CDN/gateway.
- On-call has high-CPU alerts yet no user-experience alerts.
- The team wants to publish "SLO = 99.99%" based solely on internal 2xx numbers.

### Practice Questions

1. Pick three **consumer journeys** to measure separately, each with explicit success criteria.
2. Define eligible/good/bad for `POST /orders` for HTTP acceptance and for job completion.
3. Why cannot a `202` count as final successful order creation?
4. Why does handler `p95=80ms` fail to represent client experience?
5. On what basis should the two kinds of `429` be classified differently?
6. Pick the right SLI for data freshness; which timestamps must be observed?
7. How do you avoid counting one business intent as five tasks due to retries?
8. With Europe at only 200 requests/day, how do you get reliable signals while preventing overall traffic from masking its failures?
9. What issues arise from using tail-sampled traces or success-only RUM as denominators?
10. Propose the necessary gateway/worker/consumer metrics.
11. Design a 30-day SLO and an actionable fast-burn alert.
12. Write eight test cases proving telemetry accuracy on gateway 504, 202→FAILED, 429, retries, stale reads, and collector outages.
13. If a consumer times out while the server committed, how should correctness SLIs reconcile?
14. When must a severe incident be opened even without breaching the overall SLO?

### Suggested Solutions

- **(1)** E.g., list orders, create order intent, export/async completion; each task has its own threshold and oracle.
- **(2)** Acceptance means a durable operation ID returned; completion means the order committed once before deadline and is queryable.
- **(3)** 202 means intake only; a job ledger/terminal outcome is needed.
- **(4)** Handler excludes edge, network, retries, parsing, workers, and polling.
- **(5)** Published quota policy and valid requests within supported limits; never classify by status alone.
- **(6)** Authoritative update timestamp and data watermark/`asOf`, scoped to partitions measured.
- **(7)** Use trusted intent ID/idempotency scope for job SLIs, tracking attempts separately.
- **(8)** Per-region slices, synthetic journeys, minimum-sample awareness, and incident guardrails.
- **(9)** Sampling bias makes them unrepresentative of all traffic and may omit failures completely.
- **(10)** Edge counters/histograms, job terminal outcomes/age, retries, gateway 5xx, freshness, authz, telemetry health.
- **(11)** Target/owner/window/eligibility and burn-rate alerts with runbooks.
- **(12)** Reproducible tests for HTTP status/body, outcome classification, denominators, and job verdicts.
- **(13)** Use business ledger/correlation IDs to confirm one intent, not counting POST timeouts as definitive business failures.
- **(14)** Data exposure, double charges, or wrong amounts demand severe handling outside overall percentages.

**Extension exercise:** Using Section 34's data, recalculate the SLI if the 400 slow requests become fast while the 20 wrong-schema responses remain. Determine how much budget is "recovered" in the window under the new counts, and explain why **improving latency does not fix correctness or security bugs**.

## 38. Checklist Before Publishing an API SLO

- [ ] Inventory of consumer journeys and tasks actually needing support.
- [ ] Defined SLI, SLO, SLA, and error budget without conflating them.
- [ ] Each SLO has an owner, window, boundary, unit, target, and definition version.
- [ ] Eligible events clearly explained; denominators are never altered post-incident to look pretty.
- [ ] Good events require **accurate outcome within deadline** when consumers expect both.
- [ ] Separated HTTP attempts, business intents, and async jobs.
- [ ] 202 acceptance is never counted in place of terminal completion.
- [ ] Job SLIs properly handle deadlines, cohorts, pending work, and stuck jobs.
- [ ] 4xx, 429, 404, 304, 499/cancellations classified in contract context.
- [ ] Gateway errors observed, not just application handlers.
- [ ] Client/synthetic SLIs supplement where network/offline drops prevent edges from seeing faults.
- [ ] Latency boundaries explicit: handler, edge, last byte, or usable result.
- [ ] Histogram buckets match thresholds; pod p95s are never averaged.
- [ ] Correctness/freshness/completeness have real oracles or guardrails, never assumed from 2xx.
- [ ] Privacy/integrity incidents follow incident policies independent of error budgets.
- [ ] Error budgets calculated as event-based or time-based per exact definition.
- [ ] Fast/slow burn alerts have windows and thresholds suited to traffic.
- [ ] Zero traffic, low traffic, and telemetry outages have explicit states.
- [ ] SLI metrics record good/bad exactly once with finite labels.
- [ ] Logs/traces exclude credentials/PII and enforce access controls/retention.
- [ ] Tail-sampled traces are never used as traffic-wide statistics.
- [ ] Segmentation by journey, region, and consumer class prevents masking small groups.
- [ ] Synthetic tests run in sandboxes/test tenants with zero real side effects.
- [ ] Contract tests verify numerators/denominators against known outcomes.
- [ ] Release canaries pair short-window guardrails with rolling-window budgets.
- [ ] Every alert links to dashboards, owner, runbook, escalation, and mitigation actions.
- [ ] Post-incident reviews cover error semantics, regression tests, and measurement checks.
- [ ] Thresholds are backed by actual needs and load evidence, never copied blindly from examples.

## 39. Key Takeaways

**SLIs and SLOs reflect consumer experience only when defined around consumer tasks, rather than server metrics alone.** HTTP `200` does not prove data is right, `202` does not prove a task finished, and a fast handler p95 misses gateways, retries, networks, polling, and downstreams. Start with the question: **what result does the consumer receive, is it right, and how fast?**

**A meaningful SLI explicitly defines event unit, eligibility, good criteria, and measurement scope.** Separate request attempts from intents/jobs; do not exclude all `4xx` and `429` unconditionally, do not treat 0 traffic as 100% availability, and never use sampled traces or success-only RUM as denominators. For async data, use cohorts, deadlines, and single verdicts. For correctness and freshness, use trustworthy verification beyond status codes.

**SLOs help only when tied to operational action.** Use error budgets and burn rates to detect reliability loss speed, alert close to user experience, protect small consumer cohorts, and integrate with canaries, rollbacks, and runbooks. Simultaneously safeguard sensitive data in metrics/logs/traces; a security or integrity incident can never be "offset" by fast 2xx requests.

In the `INTEGRATION_API_FUNDAMENTALS` module, sound SLIs/SLOs turn promises of the **HTTP and data integration contract** into expectations that can be measured, tested, observed, and improved—even across retries, partial data, background jobs, and failures invisible on application server dashboards.

**Further reading references:**

- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): choosing SLIs, SLOs, and error budgets around user goals.
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): practical guidance on good events, thresholds, and windows.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): burn-rate alerts and multi-window concepts.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): consistent attributes across HTTP, RPC, and observability layers.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, and handling counters/histograms.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): correlating distributed traces via `traceparent` and `tracestate`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status meanings, responses, and conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache freshness, stale behavior, and validators.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured HTTP errors aiding contract-based outcome classification.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): describing operations, requests, responses, statuses, schemas, and error contracts.
