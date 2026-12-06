# Defining Result Scale, Data Size, and Load Characteristics

## 1. Why Measure Scale Before Designing an API Contract?

When two systems integrate via an API, the question "Which orders does the API return?" defines only the **content** of the exchange. To make the contract genuinely deployable, you also need to know: "**how many orders exist, how big is one order, at what cadence do systems call the API, and what happens when demand spikes?**"

For example, a **GET /orders** endpoint returning a list of orders may work fine in testing with 20 records. Yet if production holds 8 million orders and a client requests "fetch all" in one shot, that same endpoint can cause long response times, heavy memory consumption, proxy limit breaches, dropped connections, or disruption to other business flows. Conversely, an API capable of handling thousands of requests per second will not automatically handle a 10 GB report export smoothly.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is treated as a **communication contract between systems**. Thus, result scale, data size, and load characteristics are part of **defining integration requirements and contract scope**, directly affecting request–response design, HTTP, errors, compatibility, security, reliability, and performance.

**After this lesson, learners should be able to:**

1. Distinguish total stored data volume, query-matched record count, and records returned per response.
2. Estimate request/response sizes with explicit units, considering both average and worst-case scenarios.
3. Translate business demand into RPS, peak load, concurrent in-flight requests, bandwidth, and background load.
4. Propose pagination, payload limits, batching, asynchronous exports, and load-control mechanisms.
5. Turn limits and limit-breach behavior into measurable, testable API contract terms.

## 2. Three Question Groups That Must Not Be Merged

| Group | Question to Answer | Typical Metrics | Risk if Ignored |
| --- | --- | --- | --- |
| **Result scale** | How much total data exists? How many records match a query? How many returned at most per call? | Total records, records/query, records/page, page count, growth | Unbounded lists, slow queries, missed or duplicated records during traversal |
| **Data size** | How large is each record and request/response? Are there nested arrays, files, or compression? | Bytes, KiB, MiB, field lengths, item counts, compression ratio | Exceeded body limits, memory exhaustion, slow transfers, buffer overflows |
| **Load characteristics** | How many requests over time, from whom, when do they cluster, are there retries or fan-out? | Requests/s, requests/min, concurrency, bursts, error rate, latency | Peak overload, cascading failures, under-provisioned infrastructure |

A system with **large data volume** does not necessarily have **high RPS**: a data warehouse holds billions of rows yet serves only a handful of reporting queries daily. Conversely, a lookup API over a tiny table can receive tens of thousands of requests per second. Response size is an independent dimension as well: 100 RPS with 10 KiB responses differs dramatically from 100 RPS with 10 MiB responses.

Never pick infrastructure or API limits based solely on a single "number of users" figure.

## 3. Start with Each Integration Flow and API Consumer

Before calculating load, agree on the **unit of work**. One business action does not necessarily equal one HTTP request.

For instance, when a sales system syncs orders to a warehouse, one new order might trigger one HTTP request to the gateway; the gateway in turn calls inventory, pricing, and authorization services. Hence there are two perspectives:

- **Inbound public API load:** actual requests sent by integrators to the HTTP entry point.
- **Internal load:** DB queries, downstream service calls, queue messages, and records processed per request.

One request can amplify into many backend operations. Measuring only gateway RPS can miss bottlenecks in databases or dependencies.

### 3.1. Initial Requirements Survey Sheet

For each integration flow, collect the following and record the data source: production logs, product forecasts, or testing assumptions.

| Dimension | Example Discovery Questions |
| --- | --- |
| Actors | Who calls the API: web, mobile, partners, scheduled sync, batch ETL? How many orgs/tenants? |
| Goal | Read one record, search, update, incremental sync, full data export? |
| Frequency | How many transactions per day? Concentrated in which hours? Scheduled or event-driven? |
| Input scale | Does one request send one object or many? How many fields and nested items per object? |
| Output scale | Returns one resource, one result page, a summary list, or a file? |
| Growth rate | Daily/monthly/annual volume growth? Plans for new tenants, markets, or sales channels? |
| Timing expectations | Do users need immediate answers, accept waiting minutes, or only same-day completion? |
| Reliability | Are duplicate sends possible? Is losing one record acceptable? Is reconciliation needed? |
| Security | Is data sensitive? Are tenant-level authz, export restrictions, and record caps required? |
| Operational constraints | Inter-system bandwidth, upstream quotas, maintenance windows, retry and timeout mechanics? |

When actual numbers are unavailable, mark them as **assumptions** and track them for confirmation. "Roughly 100 requests/second" is insufficient as a commitment without specifying where it is measured, over what window, and for which client cohort.

### 3.2. Building an Operations Catalog

A practical table during requirements alignment meetings:

| Operation | Purpose | Exchange Style | Scale Metrics to Measure |
| --- | --- | --- | --- |
| **GET /orders/{id}** | Look up a single order | Synchronous, single object | Bytes/order, requests/second |
| **GET /orders** | Browse and sync lists | Synchronous, paginated | Total matching records, records/page, page count |
| **POST /orders** | Submit a new order | Synchronous, single object | Bytes/request, peak RPS, retry ratio |
| **POST /order-imports** | Import multiple orders | Batch or asynchronous | Records/batch, bytes/batch, processing duration |
| **POST /order-exports** | Request large data export | Asynchronous | Total bytes, completion time, temporary storage |

These endpoints are **design examples**, not pre-existing APIs. Contract values must reflect the needs and capacities of the actual system.

## 4. Sizing Result Scale Across the Right Layers

### 4.1. Total Records Is Not Records Returned Per Call

Suppose an order database holds **8,000,000 orders**. A query for "orders in the past 24 hours for Store A" matches only **12,000 orders**; the first page returns **100 orders**.

~~~text
Data store:                 8,000,000 orders
  └─ Filter-matched set:       12,000 orders
       └─ Returned page:          100 orders
~~~

These three numbers describe three distinct things:

- **Total records:** drives index size, storage footprint, and maintenance overhead.
- **Matched records:** drives query execution cost and total pages when scanning the full set.
- **Records per response:** directly drives response byte size, serialization time, memory, and network transfer per request.

If a client needs to sync 12,000 orders and the contract caps responses at 100 orders/page, it will take an estimated **120 pages** when the dataset is stable and pages are full. Do not replace pagination with an endpoint returning all 12,000 orders solely to cut request count without weighing payload size and processing time.

### 4.2. Values to Survey

For every list operation, specify:

1. **Typical record count** under common filters.
2. **High percentiles** (e.g., p95/p99 matched records), not just averages.
3. **Reasonable worst cases**: largest tenant, promotional peaks, month-end close, unfiltered queries.
4. **Growth rate** of records and retention/deletion/archival policies.
5. **Detail richness:** how many line items, addresses, statuses, and history entries per order?
6. **Freshness and consistency:** does the client need a point-in-time snapshot, or can data shift between pages?

Data is often skewed: most tenants are small, while a few are huge. Averaging across tenants hides the load of the largest tenant.

### 4.3. Choosing Result Delivery Mechanisms

| Need | Commonly Suitable Form | Contract Terms to State |
| --- | --- | --- |
| Read a single resource | Single-object response | Resource bounds, not-found behavior |
| Small-to-medium lists | Pagination | Default/max `pageSize`, filters, sorting, cursor/offset |
| Continuously mutating lists | Stable-order cursor or snapshot mechanism | Risk of duplicates/omissions on live edits, cursor expiration |
| Incremental change sync | Event cursor, watermark, or rule-bound `updatedSince` | Sync lag, deletions, late-arriving events, ordering |
| Exporting millions of rows | Async export job or dedicated data stream | Job states, file retention TTL, size limits, download authz |
| Submitting many records at once | Batching | Max item count, max bytes, partial vs. atomic processing |

No single pagination style fits every system. **Offset pagination** is simple to use, yet grows expensive at high offsets and easily skips or duplicates rows when data changes. **Cursor pagination** provides a more stable continuation point for syncing, provided cursors are clearly specified (ordering, expiration, filter binding, consistency).

### 4.4. Bounded Pagination Example

~~~http
GET /v1/orders?status=paid&pageSize=100 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "items": [
    {
      "id": "ord_101",
      "status": "paid",
      "totalMinorUnits": "150000"
    },
    {
      "id": "ord_102",
      "status": "paid",
      "totalMinorUnits": "250000"
    }
  ],
  "nextCursor": "opaque-cursor-example",
  "hasMore": true
}
~~~

This is a **shortened illustrative payload**, not a full 100-item response. An example contract might specify **default `pageSize` 50, max 100**. If a client asks for 1,000, the server must enforce a consistent policy: **reject with a parameter error**, or **clamp to 100 and document the clamping behavior**. Never let different server versions handle it differently.

**Total record count** can be expensive to compute on large queries; contracts do not have to require `totalCount`. State explicitly when counts are exact, approximate, or omitted.

## 5. Measuring Payload Size in Bytes

### 5.1. Three Sizes to Distinguish

1. **Logical data size:** number of objects, field lengths, array item counts; used to define domain and data constraints.
2. **Uncompressed JSON size:** serialized body byte count, typically in **UTF-8**, including field names, JSON punctuation, escapes, and values.
3. **Wire transfer size:** compressed body (if used), plus HTTP headers, TLS, framing, and relevant protocol overhead.

For example, Vietnamese strings can occupy more than one byte per character in UTF-8. Therefore, never equate a field's **character count** with **wire bytes**.

### 5.2. Explicit Unit Conventions

| Unit | Value |
| --- | --- |
| 1 byte (B) | 8 bits |
| 1 KiB | 1,024 bytes |
| 1 MiB | 1,048,576 bytes |
| 1 kB | 1,000 bytes |
| 1 MB | 1,000,000 bytes |
| 1 Mbit/s | 1,000,000 bits/second |

Write **MiB** or **MB** unambiguously when setting body limits, logging, and monitoring. The gap between MB and MiB becomes material at large limits.

### 5.3. Measuring Against Representative Data

Never estimate record size simply by summing fixed fields. Each record can contain line-item arrays, long descriptions, extension attributes, metadata, Unicode characters, and optional fields.

Sample across **average, p95, p99, and maximums**. Example:

| Case | Uncompressed JSON Size / Record (Hypothetical) | Implication |
| --- | ---: | --- |
| Order with few line items | 1 KiB | Many common orders |
| Typical order | 3 KiB | Common payload estimate |
| Relatively large order | 8 KiB | Must factor into `pageSize` choice |
| Huge order, many line items | 24 KiB | May require line-item caps or summary responses |

These figures only illustrate the survey method—**they are not measurements from a live system**. If one page holds 100 typical orders, the order objects alone weigh roughly:

~~~text
100 orders/page × 3 KiB/order ≈ 300 KiB
~~~

The actual response also includes the JSON envelope, cursor, and metadata. If all 100 orders are 24 KiB each, the orders alone take **2,400 KiB ≈ 2.34 MiB**. Thus, **capping at 100 records** does not automatically guarantee responses stay under 1 MiB.

### 5.4. Item Caps and Byte Caps Are Separate Policies

A batch import API can enforce both simultaneously:

- **Max 100 orders/batch**.
- **Max 1 MiB uncompressed JSON body**.
- **Max 100 line items/order**, with business-appropriate length limits on descriptive fields.

A request with **20 huge orders** can still exceed 1 MiB. A request with **101 tiny orders** still breaks the 100-order cap. Clients must know both limits; the server must enforce both, rejecting early before consuming heavy resources.

If the API accepts file uploads, separately define **file size**, **request size**, **content types**, **file count**, chunked upload rules, and required scanning/validation.

### 5.5. Compression Cuts Wire Bytes, Not Decompressed Limits

For JSON bodies with repetitive field names, gzip or other supported compression reduces bandwidth. Yet compression ratios depend on content; never rely on a fixed compression multiplier as a size guarantee.

A **2 MiB uncompressed** payload may travel across the wire using fewer bytes; after decompression, the server still has to process **2 MiB** of data. Contracts and infrastructure must distinguish **compressed body** limits from **decompressed body** limits, plus a sensible max decompression ratio to prevent memory/CPU exhaustion payloads.

## 6. Interpreting Load Properly: Averages, Sustained Peaks, and Bursts

### 6.1. Daily Transaction Volume Is Not Per-Second Capacity

A day has 86,400 seconds. If forecasts show **1,200,000 API transactions/day** with one request per transaction, spread evenly across 24 hours that averages:

~~~text
Average RPS = 1,200,000 / 86,400
            ≈ 13.89 requests/second
~~~

However, traffic rarely arrives evenly. Partners may sync hourly on the dot, or stores may flush batches simultaneously at shift end. **13.89 average RPS** reveals nothing about real load during the busiest 5 seconds.

Measure at least:

- **Average:** mean over a defined day/hour interval.
- **Peak sustained:** high load sustained over a window, such as 5 or 15 minutes.
- **Burst:** brief spike lasting seconds; absorption capability may differ from sustained peaks.
- **Seasonality:** top-of-hour, month-end close, holidays, promotional events, new client rollouts.
- **Growth:** growing tenant counts, stores, webhook subscribers, records, and polling rates.

When advertising "500 RPS," state the **time window**, **measurement boundary**, and **breach policy**. A 5-second burst of 500 RPS differs vastly from 500 RPS sustained for an hour.

### 6.2. Reads and Writes Carry Different Costs

Two endpoints at 100 RPS do not necessarily impose equal load:

- **GET /orders/{id}** looking up one order may hit cache and return a few KiB.
- **GET /orders** with complex filters/sorts may scan many rows, read indexes, and return hundreds of KiB.
- **POST /orders** may open DB transactions, call the inventory service, and emit events.
- **POST /order-exports** may kick off a job scanning millions of rows despite a tiny HTTP request body.

Measure **RPS by endpoint and cost tier**, alongside DB rows read/written, CPU time, emitted messages, and downstream utilization.

### 6.3. Fan-Out and Retries Amplify Load

Suppose one external request triggers three internal calls:

~~~text
Partner
   |
   | 100 requests/second
   v
API Gateway
   |
   +--> Order service       100 calls/second
   +--> Inventory service   100 calls/second
   +--> Pricing service     100 calls/second
~~~

If each branch is called once, **100 external RPS translates to 300 internal calls** summed across the three branches. Do not sum branches and claim a single backend takes 300 RPS; measure **per component**.

Retries also inflate load. If **10% of requests in a wave are retried once**, actual call volume rises to roughly **1.1×** the original rate, excluding stacked retry layers. If gateway, SDK, and service each retry independently, amplification can surge dramatically.

### 6.4. Concurrency Does Not Equal RPS

**RPS** is the rate of arriving/processed requests. **Concurrency** is the number of requests actively in flight at a given instant.

In steady state, Little's Law approximates:

~~~text
Average in-flight requests
≈ Throughput (requests/second) × Average time in system (seconds)
~~~

For example, **200 RPS** with an **average 0.25-second processing time** yields roughly **50 concurrent in-flight requests on average**. This is an estimate for a defined measurement scope, not the exact count of TCP connections, threads, or worker slots to allocate.

**Never plug p95 latency in place of average time in this formula** and label the result "average concurrency." The p95 percentile sets UX targets and tracks tail latency; it does not replace expected mean time in Little's Law.

## 7. End-to-End Load Calculation Example for Order Sync

Suppose Party A sends new orders to Party B's API. The team agrees on **planning assumptions**, to be validated later via logs and load tests.

| Input | Assumption |
| --- | ---: |
| Orders sent per day | 1,200,000 |
| External requests per order | 1 |
| Peak multiplier vs. 24-hour average RPS | 20× |
| Typical request body (uncompressed) | 2 KiB |
| Typical response body (uncompressed) | 4 KiB |
| Average processing time at peak load | 0.20 seconds |
| Share of requests retried once in a hypothetical failure scenario | 10% |

### 7.1. Step 1 — Average and Peak RPS

~~~text
Average RPS = 1,200,000 / 86,400 ≈ 13.89
Peak RPS    = 13.89 × 20         ≈ 278
~~~

This estimates **278 req/s peak load** from base traffic. If real logs show nearly all orders arrive inside a 2-hour window, recalculate over that **active window**; the 20× multiplier is strictly an assumption.

### 7.2. Step 2 — Bidirectional Body Bandwidth

At peak, typical total body size per round trip is:

~~~text
2 KiB request + 4 KiB response = 6 KiB/call

278 calls/s × 6 KiB/call ≈ 1,668 KiB/s
                         ≈ 1.63 MiB/s
                         ≈ 13.7 Mbit/s
~~~

This result covers **uncompressed bodies only** at typical sizes, excluding HTTP headers, TLS, framing, retransmissions, compression, inter-service calls, internal requests, or payload variance. It is an **estimation input**, not final network sizing.

If a flow returns **24 KiB responses** instead of 4 KiB, bandwidth at the same RPS jumps sharply even though request count is unchanged. Always test p95/p99 payload sizes too.

### 7.3. Step 3 — Concurrent Requests

~~~text
Average concurrency at peak
≈ 278 requests/second × 0.20 seconds
≈ 55.6 requests
~~~

Take **roughly 56 in-flight requests** as a baseline estimate. When the system slows down, waiting requests climb; sizing must account for backend resources, connection limits, and headroom measured empirically.

### 7.4. Step 4 — Retry Amplification

If **10% of initial requests retry once**:

~~~text
Actual request rate at peak
≈ 278 × (1 + 0.10)
≈ 306 requests/second
~~~

At that point, a rigid **300 RPS quota** could reject the retries, triggering a negative feedback loop. Plan sensible headroom, retries with **exponential backoff + jitter**, retry caps, and idempotency for writes.

Assumptions must also note that **10% applies to original requests with a single retry**. With multiple retries or load-dependent failure rates, you cannot simply multiply by 1.1.

### 7.5. Step 5 — Initial Targets to Verify

From these figures, the team can **propose test targets**, such as:

- Support **350 sustained RPS** for this integration within the defined load profile.
- Allow **short bursts of 500 RPS for up to 5 seconds** if system safety holds.
- Target p95 latency **at or below 500 ms** for single-order writes at target load with realistic payload distributions.
- Test concurrency, DB queries, and dependencies under 10% retries and failure scenarios.
- Enforce explicit body caps and batch ingestion capabilities rather than relying on RPS alone.

The numbers **350, 500, and 500 ms** here are **hypothetical design targets**, not proven infrastructure capacity. They become commitments only after measurement, load testing, SLO sign-off, and resource provisioning.

## 8. Turning Requirements into API Contract Clauses

A useful API contract defines **limits**, **boundary behavior**, and **how clients react when limits are exceeded**, rather than documenting only happy-path endpoints.

### 8.1. Example Publishable Limits Table

The table below is a **hypothetical contract sample** for discussion with integrators:

| Clause | Example Convention | When Limit Exceeded |
| --- | --- | --- |
| List page | `pageSize` default 50, max 100 | Reject out-of-range values with parameter error |
| Request body size | Max 1 MiB **after decompression** | HTTP **413 Content Too Large** |
| List response size | Target ≤ 2 MiB uncompressed at max page | Cap items/fields; use pagination/export streams per published rules |
| Order import batch | Max 100 orders/batch, also ≤ 1 MiB body | Return item-count error or 413 if body too large |
| Per-tenant rate | 350 sustained RPS over defined window | HTTP **429 Too Many Requests** when quota exceeded |
| Per-tenant burst | Max 500 RPS for 5 seconds per published quota rule | HTTP 429; may include **Retry-After** |
| Sync processing time | Target p95 ≤ 500 ms for single-order ops under agreed conditions | Measure and handle slowness via SLO, timeouts, retry policy |
| Large exports | Return **202 Accepted** and `jobId` upon intake | Client polls job status; never hold HTTP open for full export |

**Note:** maximum response bytes are not guaranteed by `pageSize` alone if individual item sizes are unbounded. To enforce a hard cap, bound/control item contents, field selection, or switch result models; otherwise label it a **target**, not a hard rule.

For 350 RPS and 500 RPS, confirm the actual quota algorithm (e.g., token bucket), calculation window, grouping key (tenant/API key), reset timing, response headers, and endpoint weighting. "350 sustained RPS" does not automatically specify implementation details.

### 8.2. What Does an OpenAPI Schema Validate?

Condensed **OpenAPI 3.1** snippet illustrating `pageSize` and batch item caps:

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: Get paginated list of orders
      parameters:
        - name: pageSize
          in: query
          required: false
          description: Default 50, maximum 100.
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 50
        - name: cursor
          in: query
          required: false
          schema:
            type: string
      responses:
        "200":
          description: A page of orders.
          content:
            application/json:
              schema:
                type: object
                required: [items, hasMore]
                properties:
                  items:
                    type: array
                    maxItems: 100
                    items:
                      type: object
                      required: [id]
                      properties:
                        id:
                          type: string
                  hasMore:
                    type: boolean
                  nextCursor:
                    type: string
        "400":
          description: Invalid request parameters.
        "429":
          description: Request rate limit exceeded.
  /v1/order-imports:
    post:
      summary: Submit a batch of orders
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [orders]
              properties:
                orders:
                  type: array
                  minItems: 1
                  maxItems: 100
                  items:
                    type: object
                    required: [id]
                    properties:
                      id:
                        type: string
      responses:
        "202":
          description: Accepted for processing.
        "413":
          description: Body exceeds size limit.
        "429":
          description: Request rate limit exceeded.
~~~

This example is only a **contract excerpt**; a real product must still complete order schemas, authentication, authorization, error bodies, processing flows, and cursor rules.

**Schemas do not automatically verify body byte size** because byte counts depend on serialization/encoding and total items. The **1 MiB decompressed limit**, RPS quotas, timeouts, and SLOs must be published in API behavioral docs, corresponding gateway/backend configs, and operational tests.

### 8.3. Example Response When Quota Is Exceeded

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Tenant request quota exceeded; retry later."
}
~~~

**Retry-After: 3** instructs the caller to wait at least around 3 seconds before retrying; clients should still apply backoff/jitter and never retry indefinitely. Not every 429 includes this header. Details like remaining quota or reset timestamps should be exposed only when accurately measured and reliably provided.

### 8.4. When to Choose 400, 413, 422, 429, or 503?

| Scenario | Common HTTP Status | Notes |
| --- | --- | --- |
| `pageSize` out of range | **400 Bad Request** or standardized validation error | Include offending path/field and valid bounds |
| Valid JSON, but list has too many items | **422 Unprocessable Content** or 400 per contract | Distinguish syntax/type errors from business rule violations if needed |
| Request body too large | **413 Content Too Large** | Server may close/abort reading early; do not promise detailed JSON error parsing |
| Quota/rate limit exceeded | **429 Too Many Requests** | May include `Retry-After` |
| Temporarily unable to process due to overload/maintenance | **503 Service Unavailable** | May include `Retry-After`; avoid retry storms |
| Gateway timed out waiting for upstream | **504 Gateway Timeout** | Never assume upstream did not execute the operation |

Actual status codes depend on where detection occurs and the service's error contract. For writes that might complete despite a client timeout, use **idempotency** or status lookup before retrying.

## 9. Pagination, Incremental Sync, and Large Exports

### 9.1. Pagination Bounds Single Requests, Yet Must Preserve Correctness

Suppose an API supports cursors:

~~~http
GET /v1/orders?pageSize=100&cursor=opaque-token HTTP/1.1
~~~

The contract should clarify:

- Which field provides stable sort order, and what tie-breaker resolves equal values?
- Which filters, tenant, and permissions bind to the cursor? Does it expire?
- When orders are added/edited/deleted between two pages, might the client see duplicates or gaps?
- How to handle expired cursors, page retries, or resuming after disconnects?
- If consistent snapshots are required, does the server create snapshots or does the client pass a consistency watermark?

A 100-record page controls **per-response size**, yet it does not automatically solve **duplicate-free, gap-free traversal** over changing datasets.

### 9.2. Incremental Sync Instead of Full Reloads

If a system only needs changes since the previous sync, evaluate:

- **`updatedSince`/watermarks** with crisp comparison operators and boundaries.
- **Change feeds** or ordered/sequenced events.
- Handling **deleted records** (tombstones or delete events).
- Late-arriving events, clock skew, and duplicate edits.
- Initial **backfill** support and periodic reconciliation mechanisms.

For example, with 8 million records where only 20,000 change daily, incremental syncing slashes volume dramatically. Still, accurate syncing cannot rely solely on naive timestamp comparisons without boundary rules and tie handling for concurrent updates.

### 9.3. Exporting Large Datasets via Asynchronous Jobs

For exporting 5 million orders, a synchronous HTTP call can run far too long. Illustrative async model:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant Q as Job Worker
    C->>A: POST /v1/order-exports (filters)
    A-->>C: 202 Accepted + jobId
    A->>Q: Enqueue job
    loop At published polling cadence
        C->>A: GET /v1/order-exports/{jobId}
        A-->>C: queued / running / completed / failed
    end
    Q-->>A: Output + metadata
    C->>A: Request result download path
    A-->>C: Access-controlled download link
~~~

The contract must define **max size**, file formats, multi-part splitting if needed, retention TTL, job cancellation, retries, checksums or integrity checks, error states, and download authorization. **202 Accepted** confirms only intake for processing—**it does not mean the job has finished**.

If near-real-time data is needed, periodic exports may fall short; evaluate events or change feeds and accept the corresponding latency/complexity trade-offs.

## 10. Reliability Under Load: Timeouts, Retries, and Backpressure

### 10.1. Timeouts Should Match Workload Type

An order lookup should not share the same timeout as a multi-million-row export. Distinguish:

- **Connection timeout:** max time to establish a connection.
- **Request/response timeout:** wait limit for data/completion as defined by client and gateway.
- **Job deadline:** max duration for asynchronous tasks.

If a client sets a 2-second timeout while server p99 is 5 seconds, the client abandons many requests the backend still finishes. Conversely, overly long timeouts tie up resources and grow queues during slowdowns.

### 10.2. Controlled Retries Without Duplicate Side Effects

Retry only under appropriate conditions. For side-effect-free GETs, retries are fairly straightforward; for order-creating POSTs, retrying after a timeout can **create duplicate orders** if the initial attempt succeeded.

A common pattern uses a client-supplied **Idempotency-Key** handled consistently within a published scope and TTL:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 4c69894c-10a2-40d0-90cb-demo-001

{
  "externalOrderId": "partner-A-12345",
  "amountMinorUnits": "125000"
}
~~~

This illustrates the key pattern; real contracts must specify **key retention TTL, how same-key requests are compared, returned statuses, and behavior when payloads differ**. Simply adding the header does not make a server deduplicate automatically.

When retrying, enforce **attempt caps**, **exponential backoff**, **jitter**, honor **Retry-After** where applicable, and **retry budgets** to avoid amplifying overload.

### 10.3. Backpressure: Receivers Need Ways to Say "I'm Full"

If Party A sends 500 orders/s while Party B sustains only 300 orders/s, the queue grows by ~**200 orders/s** absent other controls. Sustaining that for 10 minutes accumulates:

~~~text
(500 - 300) orders/s × 600 s = 120,000 queued orders
~~~

A queue does not create processing capacity; it **decouples send rate from processing rate**, buying time to absorb temporary bursts. Define queue limits, message TTLs, backlog alerts, worker throughput, intake pausing, and recovery procedures.

Another example: with a 50,000-record backlog, once intake drops to 300/s and workers process 450/s, net backlog drain averages **150/s**, giving an ideal drain time of:

~~~text
50,000 / (450 - 300) ≈ 333 seconds ≈ 5.6 minutes
~~~

This assumes steady conditions without retries, failures, dependency bottlenecks, or processing variance.

### 10.4. Tenant Isolation and Business Prioritization

One partner running a huge export can starve resources and slow online checkout payments. You may need per-tenant quotas, endpoint groups, concurrency caps, dedicated queues, and traffic prioritization.

Publish these policies fairly: a single global rate limit lets one heavy tenant consume everyone else's quota. Conversely, overly low uniform caps can block legitimate integration needs.

## 11. Security and Performance Tie Directly to Scale

Scale is not only about speed. It also governs **how much data a party is permitted to access and extract**.

- **Resource- and tenant-level authorization:** 100 records/page does not replace checking permissions on every record. Callers must not reach another tenant's data by swapping cursors or filters.
- **Bounding sensitive data exports:** multi-million-row exports need strict access controls, audit trails, data scoping, expiring download links, and revocation support.
- **Preventing resource-exhaustion requests:** cap body size, JSON nesting depth, array lengths, field lengths, parse timeouts, and decompression expansion.
- **Preventing expensive queries:** filtering/sorting unindexed fields, broad wildcards, or unbounded date ranges can burn CPU/IO even when responses are tiny.
- **Avoid logging full large payloads:** bloats storage costs and risks leaking PII or trade secrets. Log controlled metadata like item count, byte size, latency, error code, and `requestId`.
- **Do not leak other tenants' scale:** `totalCount`, error messages, and stats must respect authorization; never let APIs act as side channels revealing confidential business volume.

If compression is supported, test poorly compressible payloads and extreme decompression expansion. Never skip post-decompression resource checks just because the compressed body looks small.

## 12. Measuring Quality with Appropriate SLIs and SLOs

### 12.1. SLIs Are Measurements; SLOs Are Agreed Targets

An API can track metrics such as:

| SLI | How to Read It | Why It Matters |
| --- | --- | --- |
| **Throughput** | Successful requests/s or business transactions/s | Reveals true processing pace; separates accepted from completed |
| **Latency p50/p95/p99** | Latency percentiles over defined request cohorts | Shows typical speed and slow tails |
| **Success/error rate** | Share of requests completing per status/error group | Tracks availability; distinguishes client 4xx from server 5xx |
| **Payload size p50/p95/p99** | Uncompressed (and compressed if used) request/response bytes | Sizing network, proxies, memory |
| **Concurrent in-flight requests** | Active requests being processed | Shows resource pressure and queuing |
| **Queue depth / age** | Queued jobs and oldest/p95 job age | Exposes hidden backlogs even when HTTP returns 202 fast |
| **DB/downstream latency** | Latency and error rate of dependencies | Finds real bottlenecks when API slows |
| **429 / 413 / timeouts** | Counts and rates of quota, size, and timeout breaches | Signals when contracts lag behind real demand |

Do not lump all requests into one global p95 when endpoints differ drastically in cost. A 5 ms cached read hides a slow export endpoint. Slice metrics by **endpoint, method, tenant/tier, and payload bucket** where sensible, while avoiding high-cardinality metric labels like raw IDs.

### 12.2. Example Conditional SLO

> Over each published evaluation window, for valid **POST /v1/orders** requests with bodies ≤ 1 MiB under contract load limits, target service-side p95 latency ≤ 500 ms and ≥ 99.9% success rate, after explicitly accounting for client/quota errors and scheduled maintenance.

This is only an **SLO skeleton**. Before signing, specify:

- Measured **from client or gateway/server**? Includes network time?
- Is the window minutes, hours, or 30 days? How are low-traffic intervals handled?
- How are 4xx, 429, client-aborted timeouts, 503, and partner errors classified?
- Which workload conditions, payload distributions, and dependency states apply?
- When an SLO breaches, what support/throttling escalation and shared responsibilities trigger?

A bare "p95 < 500 ms" without measurement bounds and load conditions is very hard to verify or uphold as a commitment.

## 13. Scale and Load Testing Plan Before Publishing the API

Build test datasets matching production **distributions**: typical records, long records, deeply nested arrays, multiple tenants, huge result sets, and empty results.

| Test Type | Purpose | Expected Verification |
| --- | --- | --- |
| **Functional boundary** | `pageSize` 1, 50, 100, 101; batch 100/101; body just under/over 1 MiB | Consistent outcomes/errors per contract |
| **Load test** | Sustained target load with representative data | Target RPS, p95/p99, resource usage, and error rates met |
| **Spike test** | Brief burst above normal pace | Absorbed or cleanly rejected without data corruption |
| **Stress test** | Ramp load until limits break | Identify bottlenecks and overload failure mode |
| **Soak test** | Run hours/days within allowed bounds | No resource leaks; backlogs do not grow unbounded |
| **Large result test** | Walk full dataset via cursor while adding/deleting records | Consistent behavior, resumable, clear duplicate/gap behavior |
| **Retry/failure test** | Timeouts, 429, 503, slow upstream, repeated requests | Backoff works, no amplification storms, no duplicate orders |
| **Security/abuse test** | Broad queries, huge decompressed payloads, swapping tenant/cursor | Resource caps and authorization hold firm |
| **Export/import test** | Hundreds of thousands to millions of rows | Trackable jobs, complete output, valid checksums/reconciliation |

When running load tests, specify the **load-generation model**: fixed virtual users vs. fixed arrival rate. With fixed virtual users, RPS drops naturally when the server slows down; looking only at low RPS can falsely imply low load. Monitor issued request rate, completions, queue depth, and latency together.

### 13.1. Concrete Boundary Tests

~~~text
Lists:
- pageSize=1: returns at most 1 item.
- pageSize=100: returns at most 100 items, usable cursor.
- pageSize=101: parameter error per contract.
- Query matching 0 items: empty items array, not mistaken for an error.
- Query matching 1,000,000 items: does not emit one giant response.

Bodies:
- 1 MiB minus 1 byte: processed per schema and limits.
- 1 MiB plus 1 byte: returns 413 per defined body-measurement rules.
- Small compressed body that decompresses over 1 MiB: still rejected.

Load:
- 350 sustained RPS under contract workload: monitor latency, CPU, DB, 5xx.
- 500 RPS burst for 5 seconds: observe quotas, queues, recovery.
- 10% transient errors with one retry: verify backoff and idempotency.
- Reduced downstream capacity: API must shed load, report clear errors, or enqueue jobs.
~~~

For **byte-boundary tests**, construct bodies using generators measuring **actual serialized UTF-8 bytes**, never character estimates. Systems may return 413 before reading the entire body; tests must not always demand detailed JSON error payloads in that scenario.

## 14. Case Study: Integration Requirements Report

**Context:** A retail partner wants to sync product catalogs and orders with a central platform. They operate **2,000 stores**. Each store generates an average of **400 orders/day**; orders are sent within 5 minutes of creation. Typical JSON orders are **3 KiB**, while large orders reach **18 KiB**. Every night the partner wants to export the entire catalog of **3 million products**.

### 14.1. Calculating Initial Figures

~~~text
Orders/day = 2,000 stores × 400 orders
           = 800,000 orders/day

If one order maps to one HTTP request:
24-hour average RPS ≈ 800,000 / 86,400
                    ≈ 9.26 RPS
~~~

**9.26 RPS** is merely an average. Peak cannot be inferred yet without hourly distribution, promotion schedules, and batching behavior. The "send within 5 minutes" rule is a **desired sync latency**, not enough to calculate instantaneous RPS.

If one catalog page holds 100 products, fetching all 3 million products ideally requires:

~~~text
3,000,000 / 100 = 30,000 pages
~~~

Whether 30,000 nightly requests is practical depends on latency, quotas, total volume, and completion windows. Page count alone cannot decide it. The contract should weigh **asynchronous file export** or **incremental sync**, especially when most products do not change daily.

### 14.2. Designer's Task

Produce a **one-page sheet** covering result scale, typical/p99 sizes, average/peak load, sync cadence, target latency, batch/`pageSize`, quotas, retries, errors, exports, authorization, and test criteria. Clearly **separate known figures from figures needing measurement**.

Questions to take back to business and operations:

- Are the 400 orders/store/day spread evenly or concentrated in a few hours?
- Do promotions spike single stores to 50× normal order volume?
- Is 18 KiB a guaranteed hard ceiling or merely the largest sample observed so far?
- Out of 3 million products, what percentage changes daily?
- Does the 5-minute sync target run from order creation until the **partner receives HTTP 202**, or until the target system **finishes processing and makes it queryable**?
- When networks fail, does the partner have replay and reconciliation mechanisms to prevent lost or duplicate orders?

These questions directly determine reliability and API contract scope. **Never lock in RPS, payload limits, or job deadlines while key numbers remain unverified assumptions.**

## 15. Contract Sign-Off Checklist with Integrators

Before approving an API design, verify sequentially:

1. **Clear unit of work per operation:** request, record, event, or job.
2. **Total data scale and result scale:** total records, filter-matched data, max records per response, growth.
3. **Concrete data limits:** request/response bytes, item counts, field lengths, file formats, compression and decompression.
4. **Time-based load profile:** average RPS, sustained peak, burst, clustering windows, and tenant distribution.
5. **Fan-out/retry accounted for:** downstream calls, duplicate write risks, idempotency, and retry budgets.
6. **Large-dataset design:** cursors, batching, incremental sync, async export/import where needed.
7. **Overload controls:** 413, 429, 503, timeouts, `Retry-After`, backpressure, and queue bounds.
8. **Metrics and windows:** latency p50/p95/p99, completion throughput, errors, backlogs, and SLO targets.
9. **Data safety controls:** per-tenant authz, export limits, heavy-query prevention, appropriate logging.
10. **Load testing and operations plan:** representative data, boundary tests, spike/soak, dependency failures, growth tracking.
11. **Assumption owners:** who supplies missing numbers, confirmation deadlines, and triggers to revise the contract.
12. **Limit-change mechanics:** notices, versioning/compatibility, and migration guides if `pageSize`, quotas, or payload caps change.

## 16. Key Takeaways

- **Result scale, payload size, and load characteristics are three independent dimensions**; measure and agree on all three.
- **Daily averages never represent peak load**; examine sustained peaks, bursts, tenant skew, fan-out, and retries.
- **Pagination caps only records per call**, while response byte size depends on per-record size and metadata; therefore enforce both item caps and byte caps.
- **RPS alone is insufficient for sizing**: combine payload sizes, average latency, tail latency, concurrent requests, DB queries, and dependencies.
- **Limits must become testable clauses**: `pageSize`/batch, body size, quotas, breach behavior, timeouts, SLOs, retries, and data reliability.
- **Very large datasets** generally call for incremental sync, resumable pagination, or async export jobs instead of unbounded responses.
- **Security and performance scale together**: query bounds, per-tenant authz, export controls, and resource protection against oversized payloads.

Designing APIs suited to integration needs starts by **quantifying what systems exchange and what cadence they endure**, then choosing request–response models, pagination, limits, and operational controls. When assumptions become explicit contract terms, teams can verify real capacity and evolve APIs without unexpectedly breaking compatibility.