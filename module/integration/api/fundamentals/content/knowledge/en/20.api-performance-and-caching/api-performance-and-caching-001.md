# Distinguishing Latency, Throughput, Bandwidth, and Cost per Call

> **Chapter:** Performance, Caching, and Resource Utilization  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A learning platform provides APIs to view exam results, request certificate issuance, and export transcripts. The product team wants the API to be "faster," while the operations team sees the system as "overloaded," and finance notices that "each API call is getting expensive." These three statements **do not necessarily describe the same problem**.

Consider four questions:

- How long must a user **wait** to receive a response? That is **latency**.
- How many requests can the system process **per unit of time**? That is **throughput**.
- How much data must the link carry, and how much data can it transmit **per second**? That is **bandwidth** and the actual data transfer rate.
- To serve a single call, how many **resources or how much money**, direct and indirect, must the system consume? That is **cost per call**.

An API can have low latency but small throughput; high throughput while some users experience very slow responses; a wide network link while the database bottlenecks; or low cost per call while total cost is high due to unbounded client retries.

This lesson belongs to `INTEGRATION_API_FUNDAMENTALS`, where an API is treated as a **communication contract between systems**, spanning request–response, data, and HTTP through errors, security, reliability, performance, and compatibility. Understanding these four quantities helps you choose how to design endpoints, caching, load limits, and service quality commitments without sacrificing correctness.

After this lesson, you can:

1. Define and **use the right units** for latency, throughput, bandwidth, and cost per call.
2. Distinguish **request rate**, **successful throughput**, **business-operation throughput**, and **network data rate**.
3. Read p50, p95, and p99 latency; understand why relying solely on the average can hide the worst experiences.
4. Apply the formula relating traffic rate, time, and the number of in-flight requests under steady-state conditions.
5. Estimate the impact of payload size, compression, pagination, caching, fan-out, retries, and queueing.
6. Calculate an example cost per call across compute, database, network, and external services, distinguishing **one attempt** from **one successful business operation**.
7. Design appropriate metrics, load tests, and HTTP contracts for integration APIs, including under overload and when data is cached.
8. Choose optimizations based on the **actual bottleneck**, privacy, data freshness, and consumer needs.

## 1. Four Quantities Answer Four Different Questions

| Quantity | Question | Common Units | Example |
| --- | --- | --- | --- |
| **Latency** | How long does a request take until the client observes the response at a measurement point? | ms, s; p50/p95/p99 | p95 = 420 ms for detail GET. |
| **Throughput** | How many units of work does the system complete within a time interval? | requests/s, operations/s, jobs/min | 800 GET/s completed successfully. |
| **Bandwidth** | How fast can the network channel carry data? | bit/s: Mbps, Gbps | Nominal 100 Mbps link. |
| **Cost per call** | How much cost does each request/operation consume under the measurement model? | money/request, CPU-ms/request, DB reads/request, bytes/request | 0.000045 USD per successful GET in a hypothetical example. |

**There is no absolute good/bad ranking** among the four metrics. An endpoint returning a 5 GB file can have low TTFB yet take minutes to download; a report-generation endpoint can accept a request in 50 ms yet execute a background job for 10 minutes; a cached API can be very fast for 95% of requests yet suffer high latency on a cache miss.

### 1.1. The Same Request Can Be Described by Multiple Metrics

For example, `GET /v1/certificates/cert_123`:
- Client-side response time: **180 ms**.
- Server processing: **55 ms**.
- Response payload: **12 KiB**.
- The system is completing **300 requests/s**.
- Estimated direct cost: **0.00002 USD/request**.

Do not compare 180 ms with 300 requests/s as two ways of measuring the "speed" of the same thing. One quantity is **the duration of a single request**, and the other is **the number of requests per unit of time**.

## 2. Clarify Units of Measurement Before Comparing

A few unit confusions are enough to break capacity design:

| Notation | Meaning | Common Confusion |
| --- | --- | --- |
| `ms` | Millisecond, one-thousandth of a second | 1,000 ms = 1 s. |
| `req/s` or `RPS` | Number of HTTP requests per second | Not synonymous with successful business operations. |
| `QPS` | Queries per second; exact meaning depends on the system | DB QPS does not always equal API RPS. |
| `Mbps` | Megabits per second, usually million bits/s | Not MB/s. |
| `MB/s` | Megabytes per second, 1 MB = 10^6 bytes in decimal | 100 Mbps is only about 12.5 MB/s ideally. |
| `MiB` | Mebibyte, 1 MiB = 2^20 bytes | Different from MB; must state clearly when calculating cost. |
| `USD/request` | Average cost of one HTTP attempt | Not necessarily the cost of one successful business transaction. |
| `USD/GB` | Price per GB transferred/stored per provider | Need to check how the provider defines GB, direction, and tiers. |

When numbers are used in examples, this lesson explicitly marks them as **hypothetical**; rates and timings are not actual quotes or SLOs from any provider.

### 2.1. Bytes and Bits

One byte has 8 bits. Using decimal units:

\[
100\ \mathrm{Mbps} \div 8 = 12.5\ \mathrm{MB/s}
\]

That is the **ideal transmission ceiling before overhead**. Actual application speed is also affected by protocol, TLS, congestion, retransmission, shared links, send/receive limits, and how fast the backend produces data.

## 3. Latency: Where Does Measurement Start and End?

The latency of a request is the time from a defined **start milestone** to a defined **end milestone**. Without specifying both milestones, teams may report "latencies" that cannot be compared.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant N as DNS / Network / TLS
    participant G as Gateway
    participant A as API Service
    participant D as Database
    C->>N: Resolve/connect (if no connection yet)
    N-->>C: Connection ready
    C->>G: Send HTTP request
    G->>A: Route + auth checks
    A->>D: Query
    D-->>A: Query result
    A-->>G: Serialize response
    G-->>C: First response byte
    Note over C: TTFB observed
    G-->>C: Remaining response body
    Note over C: Total response transfer complete
```

### 3.1. Four Common Milestones

- **Connection setup latency:** DNS, TCP, or TLS handshake depending on connection state; may be nearly absent on reused connections.
- **Time to first byte (TTFB):** from when the client starts the request/measurement until the first response byte arrives per tool definition; can include network and server wait.
- **Server-side request duration:** from when the gateway/service receives the request until it finishes processing/writing the response per telemetry milestones; excludes total client-side network time.
- **End-to-end response time:** from when the client starts until it **finishes reading the body**; differs markedly from TTFB when responses are large or streamed.

All are useful, but they answer different questions. Optimizing the server by 10 ms may barely improve total time when a client needs to download hundreds of MB over a slow connection.

### 3.2. An Approximate Decomposition

You can think in terms of a simplified model:

\[
T_{\mathrm{end-to-end}}
\approx T_{\mathrm{setup}} + T_{\mathrm{network}} + T_{\mathrm{gateway}} + T_{\mathrm{queue}} + T_{\mathrm{service}} + T_{\mathrm{transfer}}
\]

This formula is **only a mental model**, not an exact sum for every request: stages can overlap; HTTP/2, HTTP/3, streaming, connection reuse, pipelining, and parallel transfers make them interact. In particular, some tracing spans can overlap, so **never blindly sum the durations of all spans** and treat the result as response time.

### 3.3. Low Latency Does Not Mean the Final Business Outcome Is Done

If `POST /v1/exports` returns `202 Accepted` after 70 ms, the **admission latency** is 70 ms. If the report finishes after 8 minutes, the **business completion latency** is still 8 minutes.

An API must publish both durations separately, rather than advertising "exports complete in 70 ms" just because the 202 response is fast.

## 4. Average Latency, p50, p95, and p99

Percentiles describe the distribution of response times:
- **p50:** roughly 50% of measured requests have latency no greater than this value.
- **p95:** roughly 95% of measured requests have latency no greater than this value.
- **p99:** roughly 99% of measured requests have latency no greater than this value.

The exact calculation depends on the histogram/quantile algorithm and the sample set. When comparing dashboards, you must know whether they share the same **time window, request set, tags, and algorithm**.

### 4.1. Why Averages Easily Hide Tail Latency

Suppose 100 requests:
- 95 requests take **100 ms**;
- 5 requests take **5,000 ms**.

Average:

\[
\bar{T}=\frac{95\times 100+5\times 5,000}{100}=345\ \mathrm{ms}
\]

Even though the average is 345 ms, **5% of requests wait 5 seconds**. An application making 20 sequential API calls can deliver a very poor experience if any call lands in the slow tail.

Do not use a single average number to conclude "the API is fast" when consumers have a 2-second deadline and the tail frequently exceeds it.

### 4.2. p99 Is Not the Maximum Time

If p99 = 1,500 ms, there can still be requests that take much longer. Timed-out requests excluded from a "successful" dataset can make percentiles look better than reality. Track **timeouts, error rate, and canceled requests** separately.

### 4.3. How Should Latency Be Grouped?

Consider grouping by:
- Route template, e.g., `GET /v1/certificates/{id}`, rather than specific IDs;
- Method and operation type;
- Status class (2xx, 4xx, 5xx);
- Cache hit/miss;
- Payload size bucket;
- Network region or deployment zone;
- Client type/plan or tenant tier when permitted and justified;
- Async admission and terminal completion separately.

Do not put access tokens, user IDs, request IDs, or certificate IDs into metric labels, as this causes high cardinality and privacy risks.

## 5. Throughput: Amount of Work Completed per Unit of Time

**Throughput** describes the rate at which a system **completes** a type of work over a measurement window. For example:

\[
\mathrm{Throughput}=
\frac{\text{completed requests in window}}
{\text{measurement duration}}
\]

If 12,000 GETs complete in 60 seconds, throughput is **200 GET/s**.

However, you must distinguish four different numbers:

| Metric | Question | Why It Matters |
| --- | --- | --- |
| **Offered request rate** | How many requests/s are clients sending? | Incoming load may exceed serving capacity. |
| **Completed request rate** | How many requests/s does the server respond to? | May include 401, 429, 500. |
| **Successful throughput / goodput** | How many useful requests succeed/s? | Closer to actual value delivered to consumers. |
| **Business-operation throughput** | How many business transactions complete/s? | One business operation may require multiple HTTP attempts. |

### 5.1. HTTP Throughput Does Not Equal Completed Business Operations

An API `POST /v1/certificate-requests` might accept **400 requests/s** and return 202, while workers only issue **50 certificates/s**. These two numbers reflect **admission throughput** and **completion throughput**. If admission consistently exceeds completion over a sustained period, the backlog grows and wait times lengthen.

### 5.2. Do Not Mix Light and Heavy Routes Together

1,000 cached GET/s may consume far less CPU/DB than 50 export POST/s. Total RPS is a useful metric but can hide bottlenecks. You need workload mix, weighted resource usage, or per-route metrics.

### 5.3. Requests Ending in 429 Are Not Business Capacity

When 1,000 requests/s hit a server and 800 receive `429 Too Many Requests`, a dashboard saying "server responds to 1,000 RPS" does not mean the server successfully processed 1,000 tasks/s. Track **goodput** and rejection rate.

## 6. Throughput Has a Capacity Ceiling, Not Infinite Growth

A server can increase throughput by adding workers or concurrency, but upon hitting a bottleneck, throughput stops scaling while queues and latency rise sharply.

```mermaid
flowchart LR
    C[Clients: offered load] --> Q[Admission / queue]
    Q --> W[API workers]
    W --> D[(Database connections)]
    W --> E[External provider quota]
    D --> O[Successful outcomes]
    E --> O
```

The bottleneck may be:
- CPU or memory;
- Database connection pool;
- Lock/transaction contention;
- Disk I/O;
- External provider QPS limit;
- Network egress;
- Runtime garbage collection;
- Queue/worker capacity;
- Rate-limit or per-tenant quota policy.

When a benchmark shows throughput plateauing, identify **which resource is saturated**, instead of automatically increasing timeouts or adding caching.

### 6.1. Signs of Saturation

Common signs include:
- Increasing queue length / queue wait;
- p95/p99 rising faster than p50;
- CPU, DB connections, or I/O near their limit;
- Increasing 429, 503, timeouts, or retries;
- Successful throughput no longer increasing even as clients send more;
- Prolonged GC pauses / lock waits.

Fast speed under light load does not guarantee the system can withstand peak-hour **bursts**.

## 7. Latency and Throughput Are Related, Not Interchangeable

**Latency** measures the time for a single request; **throughput** measures completed requests per second. They interact through concurrency and resources.

A system can:
- Serve **many concurrent requests** via asynchronous I/O, increasing throughput while single-request latency barely changes.
- Process each request very fast yet allow only one request at a time, yielding low throughput.
- Receive a request rate exceeding capacity, causing latency to grow due to **queueing** without increasing completed throughput.
- Add too many workers, causing contention/overload and **worsening both throughput and latency**.

### 7.1. Little's Law: An Important Relationship

For a **stable** system over an appropriate measurement interval, Little's Law states:

\[
L = \lambda W
\]

Where:
- \(L\): average number of work units **in the system**;
- \(\lambda\): steady-state throughput of that same work type, in requests/s;
- \(W\): average time a request spends in the system, in seconds.

For example, if an API completes an average of **400 requests/s**, and each request spends **0.25 seconds** in the system:

\[
L = 400 \times 0.25 = 100\ \text{requests}
\]

That means on average there are roughly **100 requests waiting or being processed** within the chosen system boundary.

**Crucial condition:** this is an average relationship in a stable system, with the same measurement boundary and the same set of work—not a formula guaranteeing latency when a queue grows unboundedly. Here, \(\lambda\) should not be replaced by the offered rate if the offered rate already exceeds processed throughput.

### 7.2. Latency Rising Due to Queueing Does Not Mean Service Code Got Slower

A request has:
- Handler execution time: 60 ms;
- Connection pool wait time: 800 ms;
- Response write time: 20 ms.

The total is nearly 880 ms, so optimizing handler code from 60 down to 50 ms produces negligible improvement. You need to measure **queue wait and pool saturation**.

## 8. Bandwidth: Network Channel Capacity, Not RPS

**Bandwidth** usually refers to a channel's data-carrying capacity (for example, 100 Mbps). **Data transfer rate** or **network throughput** refers to the actual amount of data transferred per second.

If an API returns a 1 MB body per request and completes 100 GET/s, response bodies alone generate:

\[
100\ \mathrm{req/s}\times 1\ \mathrm{MB/req}
=100\ \mathrm{MB/s}\approx800\ \mathrm{Mbps}
\]

This excludes HTTP headers, TLS, retransmissions, request data, internal hops, and overhead. A 100 Mbps link **cannot carry all of that traffic** under normal conditions. Conversely, if each response is only 1 KiB, 100 GET/s consumes very little bandwidth.

### 8.1. Nominal Bandwidth Is Not Application Speed

Actual speed is bounded by:
- The weakest segment of the end-to-end path;
- Shared bandwidth and congestion;
- RTT, loss, and congestion control mechanisms;
- TCP/TLS/HTTP overhead;
- Send/receive buffer limits;
- How fast the server generates data;
- Geographic location, gateway/CDN, and number of parallel connections.

Do not use datacenter network speed as a download commitment for mobile devices.

### 8.2. Ideal Transfer Time Ceiling

For \(B\) bytes of data and usable bandwidth \(R\) bits/s, the approximate minimum ideal transfer time is:

\[
T_{\mathrm{transfer}} \gtrsim \frac{8B}{R}
\]

If the response body is **1 decimal MB** and the available channel is **100 Mbps**:

\[
T_{\mathrm{transfer}}\gtrsim
\frac{8\times 1,000,000}{100,000,000}
=0.08\ \mathrm{s}=80\ \mathrm{ms}
\]

**80 ms is only the ideal transfer portion**, excluding RTT, server processing, TLS/headers, and channel sharing. If the usable connection is only 10 Mbps, the same payload needs at least **800 ms** to transfer.

### 8.3. High Bandwidth Does Not Cure a Slow Database

A query that takes 2 seconds before any data is ready will still take most of that time even if you upgrade the link from 100 Mbps to 1 Gbps, especially for small responses. Measuring TTFB and payload transfer separately helps distinguish the bottleneck.

## 9. Payload Size Bridges Latency, Bandwidth, and Cost

Request/response size affects:
- Transfer time;
- Billable network/egress volume;
- Serialization/deserialization CPU;
- Memory allocation and garbage collection;
- Cache capacity and hit ratio;
- Mobile client bandwidth;
- Abuse resistance (large payload amplification).

### 9.1. Do Not Return Unnecessary Data

For example, a client only needs the shipment name and status, yet the API sends the entire audit trail:

```json
{
  "shipmentId": "shp_8245",
  "status": "IN_TRANSIT",
  "carrier": "CARRIER_A",
  "internalAuditEvents": [
    {"event": "CREATED", "internalMetadata": "unnecessary-for-client"}
  ]
}
```

If audit events are large and contain sensitive information, the response wastes bandwidth and increases privacy risk. Designing **projection/field selection** enforced by authorization, or a dedicated endpoint for deep details, can reduce cost.

### 9.2. Compression Helps, but Is Not Free

`Content-Encoding: gzip` or other HTTP-negotiated compression formats can reduce body bytes for JSON/text, but:
- Compression/decompression consumes CPU;
- Already compressed files like JPEG/MP4 may not shrink significantly;
- Compressing secrets alongside attacker-controlled data in the same context may require side-channel evaluation;
- Do not enable the highest compression level for every response without benchmarking;
- Clients must handle the content coding returned by the server properly.

Evaluation should measure **CPU-ms**, **bytes transferred**, **p95 latency**, and **cost**—not just compression ratio.

### 9.3. Pagination Shrinks One Response, Not Automatically Total Work

Returning 100 records per page instead of 10,000 records in one response reduces peak memory and TTFB/total transfer of **a single call**, but if the consumer needs all 10,000 records, it may need 100 requests. Total cost may rise due to extra round trips and DB queries.

Choose page size based on workload, query cost, security bounds, retry behavior, and user experience. Do not set `limit=unbounded` to save 100 requests at the cost of an out-of-memory failure.

## 10. Cost per Call: What Is Counted and for Whom?

**Cost per call** is the cost allocated to a single interaction under a measurement model. It is not necessarily the **API selling price**, nor is it necessarily equal to the **marginal cost** of adding one request to the system.

A general model:

\[
C_{\mathrm{call}}
=
C_{\mathrm{compute}}
+
C_{\mathrm{database}}
+
C_{\mathrm{network}}
+
C_{\mathrm{storage}}
+
C_{\mathrm{external}}
+
C_{\mathrm{other}}
\]

Components can include:
- CPU time, reserved memory time, serverless invocations, runtime;
- DB reads/writes, query compute, connections/IOPS, transactions/locks;
- Egress bytes, cross-region data transfer, CDN/bandwidth;
- Object storage, logs/traces, retention;
- Fees for external signing, SMS, payment, or identity providers;
- Queues, caches, monitoring, and shared operational/infrastructure overhead.

**Not every provider bills per request.** An hourly VM has capacity cost even when request volume is low; managed databases have fixed/tiered pricing. When reporting `USD/request`, state clearly **how fixed costs are allocated**.

### 10.1. Three Cost Perspectives to Separate

| Metric | Meaning | When Used |
| --- | --- | --- |
| **Average cost per request** | Total cost attributed to a group of requests / number of requests in that group. | Estimating budget or unit cost by workload. |
| **Marginal cost** | Additional cost of serving one more request under current conditions. | Local optimization decisions, though it can step-jump when more capacity is needed. |
| **Cost per successful business operation** | Total cost of all attempts and work to complete one business operation / number of successful business operations. | Evaluating true economic efficiency, especially with retries/async flows. |

When someone asks "how much does calling the API cost?", you must also distinguish **the provider's internal cost** from **the unit price charged to the consumer**; these two numbers need not be equal.

## 11. Cost Calculation Example for a GET API

Suppose an endpoint returning small data has **hypothetical** costs:

| Line Item | Assumption | Cost for One GET |
| --- | --- | ---: |
| Compute | 0.2 compute-seconds × 0.00002 USD/compute-second | 0.000004 USD |
| Database | 2 read units × 0.0000005 USD/read unit | 0.000001 USD |
| Egress | 0.5 MB × 0.08 USD/GB, using 1 GB = 1,000 MB | 0.000040 USD |
| **Total modeled variable cost** | Excludes fixed cost, logs, storage, and tax | **0.000045 USD** |

For **1,000,000 GETs** with the same profile:

\[
1,000,000 \times 0.000045 = 45\ \mathrm{USD}
\]

This is an **illustrative arithmetic exercise**, not a price quote for any specific cloud provider or service. Unit rates for compute-seconds and read units are hypothetical variables; a real system must substitute measured billing data.

### 11.1. If Body Size Drops from 0.5 MB to 0.1 MB

New egress cost:

\[
0.1/1,000\times 0.08=0.000008\ \mathrm{USD/call}
\]

If compute and DB stay unchanged, the new total variable cost is:

\[
0.000004+0.000001+0.000008
=0.000013\ \mathrm{USD/call}
\]

That is about **13 USD per 1,000,000 GETs**, saving 32 USD in this simplified model.

However, check:
- Does trimming fields cause **extra detail-read requests**?
- Does CPU/DB work for filtering/projection increase?
- Does the client still need all 0.5 MB across five separate calls?
- Do pricing tiers, volume discounts, or cross-region transfers differ from assumptions?

**Reducing bytes per call does not always reduce total workflow cost** if the change forces consumers to make more API calls.

### 11.2. Allocating Fixed Cost

If an API always requires a server cluster costing 1,000 USD/month even under low traffic, dividing **1,000 USD by 1,000 requests** yields 1 USD/request as the **average allocated cost**—it does not mean the 1,001st request adds exactly 1 USD of cost. When traffic crosses capacity thresholds and forces adding nodes, marginal cost can jump in steps.

## 12. One HTTP Call Can Trigger Many Other Calls

For example, a `GET /v1/dashboard` endpoint needs to:
1. Call User Service;
2. Call Course Service;
3. Call Certificate Service;
4. Call Payment Service;
5. Aggregate the data.

One external request can generate **5 internal requests** and multiple DB queries. If each service fans out further, total resource consumption can far exceed gateway RPS.

```mermaid
flowchart TD
    C[1 client request: dashboard] --> A[API Aggregator]
    A --> U[User API]
    A --> K[Course API]
    A --> X[Certificate API]
    A --> P[Payment API]
    U --> DB1[(DB reads)]
    K --> DB2[(DB reads)]
    X --> DB3[(DB reads)]
    P --> DB4[(DB reads)]
```

### 12.1. Fan-out Latency

If the four backend requests run **sequentially**, total time can approach the sum of all four latencies plus overhead. If they run **in parallel**, completion latency is typically dominated by the slowest branch plus coordination/serialization; however, resource and quota costs **do not disappear**.

### 12.2. Where to Cache Fan-out?

Caching the dashboard aggregate can eliminate many downstream calls, but must address:
- Cache keys partitioned by user/tenant/role and query params;
- Freshness per data source;
- Invalidation when permissions are revoked;
- Personal data concerns;
- Cache stampede when many requests miss the same key.

Do not cache an aggregate containing tenant A's data and serve it to tenant B because the cache key only included the `/v1/dashboard` path.

## 13. Trade-offs: Optimizing One Quantity Can Degrade Another

| Change | Potential Benefit | Cost/Risk to Measure |
| --- | --- | --- |
| Increase workers/concurrency | Higher throughput when spare resources exist. | DB contention, queueing, memory, p99 latency. |
| Enable response compression | Fewer bytes, less network transfer and egress cost. | Compression CPU, latency at high load, side-channels if sensitive data is present. |
| Add caching | Lower latency and DB cost on cache hits. | Staleness, invalidation, memory cost, cache stampede, and tenant isolation. |
| Increase page size | Fewer HTTP round trips to fetch full set. | Larger payload/memory/network tail, expensive queries. |
| Decrease page size | Smaller per-page responses, avoids timeouts. | More calls and higher total round-trip cost. |
| Aggressive fast retries | Can mask some transient errors. | Retry storms, higher cost, lower useful throughput. |
| Batch requests | Lower per-item overhead. | Partial failures, batch latency, size limits, and idempotency. |
| Use async jobs | Low admission latency and avoids holding connections. | Queue wait, completion latency, operation/status storage, polling cost. |
| Offload traffic to CDN | Lower origin load and latency on cache hits. | Egress/CDN charges, cache keys, permissions, and invalidation. |
| Add a DB index | Better query latency. | Storage and write amplification, maintenance cost. |

**There is no free optimization.** Before implementing, state the target quantity, correctness/security constraints, and any new costs that may arise.

## 14. Queueing: Why Does p99 Spike Near Saturation?

When incoming requests approach or exceed serving capacity, **queue wait time** typically rises steeply. Intuition:
- The system has a finite number of workers/connections.
- When all workers are busy, new requests must wait.
- Unusually long requests hold resources longer.
- Client retries add further incoming load.
- The longer the queue, the higher the end-to-end latency.

Do not rely on a simple M/M/1 formula to predict every system; request distributions, multiple servers, priorities, batching, timeouts, backpressure, and retries all have an effect. Still, distinguishing **service time** from **queue wait** is fundamental.

### 14.1. A Two-System Example

Suppose A and B both spend 80 ms of CPU/query per unqueued request.

- A receives 50 req/s with real capacity 300 req/s: queues are typically tiny.
- B receives 290 req/s with the same capacity: very close to saturation; a burst can lengthen the queue dramatically.
- Both have similar **service time**, yet B's end-to-end p95/p99 can be much higher.

Increasing client timeouts can make users wait longer and hold slots longer, without increasing service capacity.

### 14.2. Measure Queue Wait Separately from Business Processing

You can instrument spans/metrics such as:

```text
gateway_wait
request_admission
thread_pool_wait
db_connection_wait
db_query
remote_call
serialization
response_write
```

Note that spans can overlap; use tracing to identify the **critical path** rather than summing all durations. If 70% of request time sits in `db_connection_wait`, prioritize investigating the pool/DB workload rather than tuning the JSON serializer.

## 15. Caching Affects Latency, Throughput, Bandwidth, and Cost Simultaneously

A cache hit can:
- Return responses faster by avoiding DB/compute;
- Let the origin serve more GET/s;
- Reduce database queries/costs;
- Yet not necessarily reduce **bandwidth from cache to client** if the payload remains unchanged;
- Even increase total requests if clients poll frequently because responses arrive quickly.

### 15.1. Cache Hit Ratio

A basic metric:

\[
\text{Hit ratio}=
\frac{\text{cache hits}}
{\text{cache lookups}}
\]

If 8,000 out of 10,000 lookups are hits, hit ratio = **80%**. However, request-based hit ratio can hide realities:
- 80% hits are tiny objects;
- 20% misses are very expensive queries;
- Hot keys inflate hits while a few complex queries still dominate DB cost.

Alongside hit ratio, measure **origin offload, saved DB queries, cache bytes, miss latency, and staleness incidents**.

### 15.2. Expected Cost by Hit/Miss

A simplified model:

\[
E[C]=hC_{\mathrm{hit}}+(1-h)C_{\mathrm{miss}}+C_{\mathrm{overhead}}
\]

Where \(h\) is the hit ratio. If \(h=0.8\), hit cost = 1 unit, miss cost = 10 units, and overhead = 0.2 units/call:

\[
E[C]=0.8\times1+0.2\times10+0.2=3
\]

compared to 10 units when always reading the source under this simplified model. However, the formula depends on **cost scope and workload**; invalidation, cache storage, network, and write amplification can make real costs differ.

### 15.3. A Fast Cache Hit with Wrong Data Is a Failure

Never raise hit ratio by dropping:
- Tenant/authorization scope;
- Valid token/session status checks;
- Freshness required for read-your-writes;
- Version/ETag, invalidation, TTL;
- `Vary`, locale, and representation distinctions;
- Cache-control for private data.

**Correctness and data isolation are hard constraints**, not secondary goals to sacrifice for a better p99.

## 16. HTTP Caching: Mechanisms to Understand at Contract Level

Example of a cacheable public data GET:

```http
GET /v1/public/courses/course_123 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Hypothetical response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "course_123-v8"

{
  "courseId": "course_123",
  "title": "API Fundamentals"
}
```

If the resource has not changed, the client/cache can revalidate with:

```http
GET /v1/public/courses/course_123 HTTP/1.1
If-None-Match: "course_123-v8"
Accept: application/json
```

```http
HTTP/1.1 304 Not Modified
ETag: "course_123-v8"
Cache-Control: public, max-age=60
```

### 16.1. Cache Hits and Revalidation Differ

- **Fresh cache hit:** can be served from cache without calling the origin.
- **Revalidation:** sends a conditional GET and receives `304` if unchanged; saves the response body but **still incurs an HTTP exchange**.
- **Cache miss:** must fetch from the data source and typically returns the full response body.
- **Stale response:** cache holds a representation past its freshness lifetime; whether using it is valid depends on directives and the contract.

A `304` does not mean zero latency or zero origin throughput; the server may still process the request and metadata.

### 16.2. Personal Data Needs a Different Policy

Example of GET for a personal certificate:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "certificateId": "cert_8245",
  "status": "ISSUED"
}
```

`private` restricts storage by shared caches, and `no-store` instructs caches not to store the representation per HTTP semantics. Choose directives based on the data, sensitivity, and user experience rather than copying them mechanically across all endpoints. **Never treat an ETag as proof that the caller is authorized to view a resource.**

### 16.3. Cache Stampede

When a hot key expires, thousands of requests simultaneously miss the cache and hit the DB, spiking latency and cost. Techniques like **request coalescing/single-flight**, soft TTLs, and background refresh can reduce stampedes, while still protecting freshness, privacy, and ensuring sensitive permissioned data is never served stale beyond policy.

## 17. Reducing Data via Filtering, Projection, Pagination, and Streaming

A collection API:

```http
GET /v1/certificates?status=ISSUED&limit=50&fields=certificateId,status,issuedAt HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

It can support:
- **Filter:** exclude unneeded records;
- **Projection:** return only fields the consumer is permitted to use;
- **Pagination:** split large sets into bounded responses;
- **Compression:** reduce bytes on the wire;
- **Streaming:** emit data incrementally when results can be processed row-by-row;
- **Async export:** generate an artifact out-of-band when a snapshot or long processing is needed.

### 17.1. Query Optimization Must Happen Early Enough

Do not load 100,000 tenant records into RAM only to filter down to 50 records for the response. When possible, push predicates/filters/projections down to the data source, with verified **tenant scope and authorization**.

```sql
-- Hypothetical SQL: tenantId verified at backend.
SELECT certificate_id, status, issued_at
FROM certificates
WHERE tenant_id = :authorized_tenant
  AND status = 'ISSUED'
ORDER BY issued_at DESC, certificate_id DESC
LIMIT :page_limit_plus_one;
```

Do not assume this SQL alone solves all object-level authorization: complex roles or relationships require corresponding controls. If the query causes full scans or deep offsets, throughput and DB cost can still suffer.

### 17.2. Page Size and Cost per Useful Item

For example:
- 100 requests, each returning 10 items;
- 10 requests, each returning 100 items.

Both return 1,000 items if data is stable, yet have different fixed HTTP/auth/database round-trip costs. Conversely, 100-item pages increase response size and memory. A useful metric is **cost per useful item delivered**, not just cost per HTTP call.

## 18. Batching and Fan-out: Throughput May Rise While Latency Increases

When a consumer needs to look up many objects, it can call:
- 100 separate `GET /items/{id}` calls;
- One `POST /items:batchGet` with 100 IDs, if the contract supports it.

Batching can reduce TLS/HTTP overhead, gateway auth, and round trips, but:
- The backend still has to read 100 objects;
- It can increase **single-batch latency** by waiting for the slowest item;
- Batch size and payload must be bounded;
- Partial success and **per-item authorization** must be defined;
- If a batch spans multiple tenants, data leaks must be prevented;
- Retrying an entire batch after a partial failure can duplicate work.

**Optimize for the right targets:** cost per item, total completion latency, and error semantics. Do not compare one batch request against one GET and declare batching "cheaper."

### 18.1. Bounded Parallelism

A consumer can increase concurrency to reduce wall-clock time when fetching many items, but firing 1,000 parallel requests at a server that handles 100 well can trigger queues, 429s, and retry storms. SDKs should bound concurrency appropriately and respect backpressure.

## 19. Retries Increase Load, Cost, and Can Worsen Overload

A request failing with a timeout might be retried at:
- Client SDK;
- API gateway;
- Service;
- Downstream HTTP client;
- Queue worker.

If each layer retries 3 times for the same error, downstream attempts can multiply dramatically. For instance, with three layers each attempting up to 3 tries, one branch can trigger up to **27 attempts at the deepest layer** in the worst case if retries nest without a shared budget.

### 19.1. Cost per Attempt Differs from Cost per Successful Outcome

Suppose a successful business operation requires an average of **1.4 HTTP attempts** due to retries. If each attempt costs 0.00005 USD excluding other costs:

\[
C_{\mathrm{attempts\ per\ success}}
=1.4\times0.00005
=0.00007\ \mathrm{USD}
\]

Cost per business success exceeds the cost of a single attempt. If retries also duplicate write operations, the cost and consequences can be far worse than a few USD.

### 19.2. What Conditions Make Retries Safe?

- Retry only transient errors per the contract;
- Distinguish `401`, `403`, and validation errors from `429`/`503` and connection drops;
- Enforce a **retry budget**, exponential backoff, and jitter;
- Respect `Retry-After` when valid;
- For writes, use an idempotency key or outcome reconciliation;
- Propagate cancellation/overall deadlines across layers;
- Do not retry aggressively when a dependency is overloaded.

**You do not increase useful throughput by resending identical commands when the outcome is uncertain.** You may only raise offered load and the bill.

## 20. Rate Limiting and Overload Protection

When an API hits capacity, **protecting the system** is sometimes better than trying to process every request.

Key concepts:
- **Rate limit:** number of allowed requests/operations per window, token-bucket rule, or similar mechanism.
- **Concurrency limit:** number of simultaneously executing requests; distinct from req/s.
- **Quota:** total requests/tasks over a period, often tied to a plan/tenant.
- **Load shedding:** rejecting a portion of load to keep the rest stable.
- **Backpressure:** signals/limits causing upstream to slow its sending rate or workload.

### 20.1. When 429, When 503?

For example:
- `429 Too Many Requests`: caller/tenant exceeded its published limit.
- `503 Service Unavailable`: the service is temporarily unable to serve, e.g., overall overload or lost dependency.

The choice depends on real semantics and the contract; not every high-load scenario is a client error. `Retry-After` may be returned when a reasonable wait hint exists. Do not send `202 Accepted` if the backend cannot durably accept the work.

### 20.2. Throughput Limits Must Not Break Tenant Fairness

One tenant running a large batch should not exhaust DB connections and block other tenants from basic reads. Consider per-workload rate/concurrency limits, sensible prioritization, and bounds on heavy tasks. Do not rely solely on clients self-throttling.

### 20.3. Queues Do Not Eliminate Cost

Queues shift when work executes and make admission responses fast, yet **workers still have to do the work**. If admission throughput continuously exceeds completion throughput, backlog and end-to-end latency grow. Measure queue wait and time-to-terminal-status separately.

## 21. Measuring Performance Without Fooling Yourself

A meaningful benchmark result must describe **the workload, environment, and measurement method**.

### 21.1. Fix Control Variables Beforehand

Document clearly:
- Route, method, payload, and size distribution;
- Number of tenants/clients/users and ID randomness;
- Whether login/auth/token validation is real or mocked;
- Cache state: cold, warm, hit ratio;
- DB size and index state;
- Worker count, container/VM size, and resource limits;
- Connection reuse, TLS, and load-generator placement;
- Target offered rate, concurrency, ramp-up, duration;
- Warm-up time and steady-state window;
- Timeouts, error rates, retries, and status classification;
- Cost or resource consumption over the same period.

If you change 5 variables at once, it is hard to know which optimization actually improved the result.

### 21.2. Closed-Loop vs. Open-Loop Load Generation

- **Closed-loop:** a client sends the next request after receiving the previous response or after a delay. When the server slows down, the sending rate drops automatically, which can ease pressure and hide saturation.
- **Open-loop:** the tool schedules requests at an arrival rate largely independent of completion time. This exposes the effect of offered load more clearly, though it must handle in-flight work and avoid saturating the load generator itself.

Neither mode fits every scenario; pick based on real traffic behavior. If a test suffers from **coordinated omission** (skipping wait intervals because the generator pauses sending when the system slows down), the histogram can underestimate tail latency.

### 21.3. Separate Client-Side and Server-Side Telemetry

A client measurement shows 400 ms while the server reports 100 ms. The gap can come from network, connection setup, gateway queueing, response transfer, or where timestamps are taken. Never inspect only a server-side dashboard and dismiss the client's experience.

### 21.4. Stop Benchmarking When Errors Make Results Meaningless

If 70% of requests receive 429/503, advertising "the system serves 2,000 RPS" is meaningless when the goal is 2,000 successful operations per second. Always pair throughput with **success rate**, **latency percentiles**, **resource saturation**, and **error breakdown**.

## 22. Example Load Test Analysis

Suppose during a 60-second test, the system receives:

- **18,000 requests** sent;
- **15,000 2xx responses**;
- **2,000 429 responses**;
- **1,000 5xx responses**;
- The client receives all of these responses within the fixed observation window;
- p50 latency of the 2xx group = **120 ms**;
- p95 latency of the 2xx group = **600 ms**;
- p99 latency of the 2xx group = **1,800 ms**;
- Average 2xx response body = **50 KB**.

Calculations:

\[
\text{Offered rate}=18,000/60=300\ \mathrm{req/s}
\]

\[
\text{Successful throughput}=15,000/60=250\ \mathrm{success/s}
\]

\[
\text{Success rate}=15,000/18,000\approx83.33\%
\]

\[
\text{Average response-body data rate}
=250\times50\ \mathrm{KB/s}
=12.5\ \mathrm{MB/s}
\approx100\ \mathrm{Mbps}
\]

This is only **2xx response bodies** using hypothetical figures, excluding error bodies, HTTP/TLS overhead, upstream requests, or internal traffic. With a 100 Mbps NIC, the system is already near the ideal ceiling for 2xx bodies alone, though actual measurements are needed to confirm whether the bottleneck is network, DB, CPU, or rate limiting.

### 22.1. What Conclusions Are Reasonable?

- The system is **not** achieving 300 successful requests/s, since only 250 succeed/s.
- Some requests are rejected by rate limiting and some hit server errors; investigate separately.
- Tail latency of 1,800 ms may breach some consumers' deadlines even though p50 is only 120 ms.
- Network figures suggest inspecting payload/compression/egress, but **do not yet prove the network is the bottleneck**.
- If 2xx spans multiple endpoints, break them down so aggregate metrics do not hide heavy routes.

### 22.2. Do Not Infer In-Flight Requests from p95 Alone

Little's Law uses **mean latency over the same scope**, not p95 directly. Do not multiply 300 RPS by p95 600 ms and conclude there are always 180 in-flight requests. You need mean latency under steady state, or direct concurrency measurement.

## 23. Setting SLIs and SLOs per Objective

An **SLI** (*Service Level Indicator*) is a quantitative quality metric. An **SLO** (*Service Level Objective*) is a target threshold based on an SLI.

Example **hypothetical** internal contract for `GET /v1/certificates/{id}`:
- Over a 28-day window, **99% of eligible requests** complete successfully within **500 ms end-to-end** under the defined measurement scope.
- **Availability** of the operation per specified status groups meets a separate target.
- Never return cross-tenant data or skip authorization for cache optimization.
- For export jobs, `202` admission within **500 ms** has its own SLO, while terminal completion within **15 minutes** has a separate SLO.

### 23.1. An SLO Is Not a Promise for "Every Request"

A p99 target or 99% within threshold does not mean 100% of requests comply. When presenting to consumers, clarify:
- Time window;
- Request eligibility/exclusions;
- Classification of user/client errors;
- Measurement location/milestones;
- How upstream incidents are counted;
- How breaches are reported/investigated.

### 23.2. Performance Budgets Are Design Tools

You can divide a 500 ms latency target into hypothetical allocations:

| Component | Target Budget |
| --- | ---: |
| Client/gateway/network | 120 ms |
| Authentication/authorization | 40 ms |
| Application/business code | 80 ms |
| Database/cache/dependency | 180 ms |
| Serialize/transfer/safety margin | 80 ms |
| **Total** | **500 ms** |

This is a **planning budget**, not a claim that stages are always sequential or that summing guarantees p99. Its purpose is to force teams to agree on the request path and proactively measure bottlenecks.

## 24. What Performance Information Should an API Contract Publish?

A clear integration contract typically includes:
- Maximum request and response sizes;
- Default/maximum `limit` and cursor/pagination behavior;
- Timeout/retry guidance and idempotency for writes;
- Rate, concurrency, and quota limits where applicable;
- `429`/`503` responses and `Retry-After` where appropriate;
- Cacheability, `Cache-Control`, `ETag`, and data freshness;
- Request/operation IDs to aid investigation;
- Async `202` model when work cannot complete reliably within a request;
- Meaning of operation "success" and post-write consistency;
- Evidence-based expected latency/SLOs when published;
- Selectable/projected fields and supported compression mechanisms.

### 24.1. Do Not Turn Observed Metrics into Uncontrolled Promises

"GET usually takes 100 ms" is an observation; "GET always returns within 100 ms" is a much stronger commitment. When infrastructure involves dependencies, networks, contention, and burst traffic, specify percentiles/windows/conditions instead of an unsubstantiated absolute figure.

### 24.2. OpenAPI Can Document Limits and Errors

Abbreviated OpenAPI 3.1 example:

```yaml
openapi: 3.1.0
info:
  title: Certificate API
  version: 1.0.0
paths:
  /v1/certificates:
    get:
      summary: List authorized certificates
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Paginated list of certificates
          headers:
            ETag:
              schema:
                type: string
        "401":
          description: Missing valid credentials
        "403":
          description: Insufficient permissions
        "429":
          description: Rate limit exceeded
          headers:
            Retry-After:
              schema:
                type: string
        "503":
          description: Temporarily unavailable
```

This is an **abbreviated illustrative** specification; it omits full schemas, authorization schemes, and external SLO documentation. OpenAPI does not enforce p95 or cost per call on its own; limits must be measured and enforced in the implementation.

### 24.3. Rate-Limit Error Response

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
Cache-Control: no-store
X-Request-Id: req_rate_8245

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "code": "RATE_LIMITED",
  "requestId": "req_rate_8245"
}
```

`code` and `requestId` are application contract extensions. Clients should apply a retry budget and backoff; do not assume `Retry-After: 5` guarantees acceptance after 5 seconds if load or quota remains exhausted.

## 25. Security and Privacy When Optimizing Performance

Optimizations can accidentally introduce severe vulnerabilities:
- User A's cached response served to user B.
- Increasing page size leaks unauthorized data because the query only checks scope upfront or drops the tenant filter.
- Projection removes necessary audit/authorization fields.
- Query cache omits tenant/role/locale from the key.
- Bypassing validation/authorization on a "fast path."
- Retrying payment operations without idempotency.
- Using compression on sensitive data in a context vulnerable to side-channels.
- Benchmarks or logs recording raw access tokens/PII.
- Failing to bound payload/query complexity, enabling denial-of-service.

### 25.1. A Wrong Cache Key Can Be "Very Fast and Very Dangerous"

Unsafe:

```text
cacheKey = "GET:/v1/certificates?limit=20"
```

If the endpoint returns certificates per caller, this cache key fails to distinguish principal, tenant, or permissions. When user B hits the same URL, B can see user A's cached data.

A sound design chooses among:
- Never using shared caches for private data;
- Server-side caching keyed/partitioned by verified permissions with invalidation;
- Responding with `Cache-Control: private`/`no-store` per data sensitivity;
- Enforcing authorization checks on cache hits.

**Never trade isolation for cache hit ratio.**

### 25.2. Data Freshness Is Part of Correctness

A public dashboard can tolerate a few seconds of lag, whereas permission revocation or payment balances may require sufficiently fresh authoritative reads. High performance that displays stale decisions contrary to the contract **is not a successful optimization**.

## 26. Decision Model: Optimize by Objective, Not Gut Feeling

When facing a "slow API" complaint, a pragmatic process is:

1. **Identify the user journey.** For example, "open certificate list page" differs from "issue 20,000 certificates."
2. **Define measurement milestones.** Client end-to-end, server latency, queue wait, time-to-first-byte, or completion time?
3. **Measure real workload.** Route mix, payload size, cache hits, traffic bursts, retries.
4. **Read the distribution.** p50/p95/p99, 4xx/5xx, timeouts, and goodput.
5. **Identify the bottleneck.** Network transfer, DB, CPU, downstream quota, or concurrency.
6. **Estimate costs.** Cost per attempt, per useful item, and per successful operation.
7. **Test one measurable hypothesis.** E.g., shrink body from 500 KB to 100 KB.
8. **Verify correctness.** Tenant isolation, cache freshness, idempotency, pagination, and compatibility.
9. **Compare after the change** under the same workload/environment.
10. **Document trade-offs** and monitor regressions via SLIs/SLOs.

Do not deploy a complex cache just because "caching always makes things faster"; the bottleneck may be the client's network path, or the data may not be safely cacheable due to permissions and freshness.

## 27. Choosing Tactics by Bottleneck

| Measured Symptom | Hypothesis to Test | Mitigation Direction | Must Preserve |
| --- | --- | --- | --- |
| High TTFB, high DB query latency | Expensive query/index/locks | Query plan, indexes, filter/projection, pooling | Consistency, tenant scope. |
| Low TTFB, slow body download | Payload/connection bandwidth | Trim fields, compression, pagination, suitable CDN | Schema contract, security. |
| p99 spikes as RPS rises | Queueing/saturation/locks | Load shedding, concurrency control, scale bottleneck | Never return fake success. |
| High completed RPS, low success rate | 429/5xx/retry storm | Adjust quota, backoff, fix dependency | Goodput and idempotency. |
| High CPU with compression enabled | Compression cost | Tune algorithm/level, conditional compression | Reduce bytes without hurting tail excessively. |
| High DB reads for rarely changing resource | Cache misses | Cache with TTL/invalidation and proper keys | Authorization, freshness. |
| Rapidly rising egress bills | Large responses / cross-region | Projection, edge caching, compression, fewer round trips | Required data completeness. |
| Many requests per operation | N+1 calls / polling | Batching, aggregation, conditional GET, webhooks | Partial failures, permissions. |
| Fast async 202, slow job | Worker backlog/provider quota | Scale workers, admission limits, queue prioritization | Clear outcome and durable state. |
| Low cost/request, high total bill | Too many calls or retries | Estimate cost per useful business outcome | Do not break needed features. |

### 27.1. Optimize from the Path to the User

Sometimes a single GET takes only 40 ms, yet a screen makes 30 sequential GETs. Total user-perceived latency can exceed 1 second. Shaving 5 ms off an already fast endpoint helps less than reducing round trips or bounding parallel calls. Measure the **end-to-end user journey**, not an isolated route in a vacuum.

## 28. Practice Exercise: Performance Design for the Certificate API

**Context:** A learning platform has:
- `GET /v1/certificates/{id}`: personal detail data, authentication required;
- `GET /v1/certificates?limit=...`: list of certificates within a tenant;
- `GET /v1/public/courses/{id}`: public course info, changes rarely;
- `POST /v1/certificate-requests`: accepts certificate issuance request, processed in background;
- `GET /v1/certificate-requests/{id}`: job status;
- `GET /v1/reports/{id}/download`: downloads a large authorized report.

**Hypothetical** measurements:

| Endpoint | p50 | p95 | p99 | Avg Response | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| GET certificate detail | 75 ms | 210 ms | 700 ms | 15 KB | Hits DB query. |
| GET certificate list | 180 ms | 900 ms | 2,400 ms | 250 KB | Multiple filters and sorts. |
| GET public course | 45 ms | 90 ms | 150 ms | 35 KB | 90% cache hit. |
| POST certificate request | 90 ms | 180 ms | 300 ms | 1 KB | Returns 202 after durable acceptance. |
| GET operation status | 60 ms | 140 ms | 350 ms | 2 KB | Polled multiple times. |
| GET report download | TTFB 150 ms | Total depends on file/network | No single number | 50 MB | Streaming/download. |

### 28.1. Analysis Tasks

1. Identify where **latency** is high and where **bandwidth** matters; explain why you cannot directly compare GET p99 with file download time.
2. If 1,000 requests/s hit the list GET with an average 250 KB body, estimate **response-body** traffic before compression and overhead in Mbps.
3. If the public course GET has a 90% hit rate and a miss costs 20× a hit, calculate expected cost under the hit/miss model.
4. Given 500 GET/s spending an average of 0.2 s in the system at steady state, calculate average concurrency via Little's Law.
5. If the list response shrinks from 250 KB to 80 KB via projection/compression, predict what improves and what **may not improve**.
6. Outline a test to pinpoint whether DB, network, cache, or gateway queue is the bottleneck for the list GET.
7. Distinguish **202 Accepted RPS** from certificates **successfully issued/s** by workers.
8. Build a hypothetical cost-per-call table covering compute, DB, egress, cache, and external signing; clarify which costs attach to HTTP admission versus terminal business outcome.
9. With 5% of requests retried by clients, clarify cost per successful operation and idempotency.
10. Design tenant-aware caching or choose `no-store` for personal certificates; specify policy on permission revocation.
11. Propose separate SLOs for the list GET and certificate job completion; define how successful requests are counted.
12. Write three test criteria covering payload reduction, 429/backpressure, and zero cross-tenant cache leaks.

### 28.2. Sample Solutions for Self-Check

**Task 2:** If 1,000 requests/s each return 250 decimal KB:

\[
1,000\times250,000\times8=2,000,000,000\ \mathrm{bit/s}
=2,000\ \mathrm{Mbps}
\]

That is **2 Gbps of response body** ideally before overhead. With compression, response mix, or caching in practice, re-measure actual network traffic.

**Task 3:** Hit cost = 1 unit, miss = 20 units, hit ratio = 0.9:

\[
0.9\times1+0.1\times20=2.9\ \text{units/lookup}
\]

This excludes fixed cache and invalidation overhead.

**Task 4:**

\[
L=\lambda W=500\times0.2=100
\]

There are roughly **100 in-flight requests on average** within the measured system boundary at steady state.

**Task 5:** Shrinking the body from 250 KB to 80 KB can help **network transfer time, egress bytes, and serialization**, but does not automatically fix DB scans, query locks, or upstream quotas. If projection triggers extra queries, CPU/DB cost can even increase.

### 28.3. Guided Solution

A well-grounded plan includes:
- Setting a max page size, keyset pagination, and tenant-aligned query indexes for lists;
- Caching public courses where freshness allows, with explicit `ETag`/`Cache-Control`;
- Enforcing authn/authz, conservative cache policies, and avoiding miskeyed shared caches for personal certificate data;
- Compressing suitable representations after evaluating CPU and side-channels;
- Keeping `202` admission fast while monitoring completion latency and job backlog separately;
- Bounding polling with backoff, conditional GETs, or webhooks where appropriate;
- Measuring network bytes, goodput, and error rate before scaling capacity;
- Maintaining a per-**operation** cost table in addition to per-HTTP-call costs.

## 29. Given–When–Then Acceptance Criteria

### AC-01 — Latency Measured at Defined Milestones

```gherkin
Given the API records server-side duration and client end-to-end duration
When a GET returns a response with a large payload
Then the system separates server processing, TTFB, and total response time
And does not publish server duration as the client's full-body download time
```

### AC-02 — p99 Not Replaced by Average

```gherkin
Given a request set containing a small fraction of very slow responses
When a dashboard evaluates GET quality
Then the dashboard includes p50/p95/p99 or an appropriate distribution SLI
And does not conclude the API meets deadlines solely from a low mean latency
```

### AC-03 — Completed Throughput Separated from Offered Load

```gherkin
Given clients send 500 requests/s and the server completes only 350 requests/s
When the system reports throughput
Then offered rate and completed rate are displayed separately
And queued/backlogged requests are not counted as completed work
```

### AC-04 — Goodput Excludes Errors from Successes

```gherkin
Given the API returns 2xx, 429, and 503 during a load test
When calculating successful throughput
Then only outcomes meeting the contract's success definition are counted
And 429/503 responses are reported in the rejection/error breakdown
```

### AC-05 — Bandwidth Measured Consistently in Bytes and Bits

```gherkin
Given the API returns a 1 MB response body over a 100 Mbps link
When reporting ideal transfer time estimates
Then the 8-bits-per-byte conversion is applied consistently
And 100 Mbps is never equated to 100 MB/s
```

### AC-06 — Payload Reduced Without Dropping Required Fields

```gherkin
Given a consumer requests a projection containing only certificateId and status
When the API returns the reduced representation
Then the response contains no unauthorized or unnecessary fields
And preserves required contract fields for the selected projection
And measures bytes transferred before and after the change
```

### AC-07 — Cache Scoped by Tenant Authorization

```gherkin
Given the cache holds a certificate response for tenant A
And a caller in tenant B requests the same path and query
When the API performs a cache lookup
Then the API never returns tenant A's data to caller B
And authorization and cache keys/partitions enforce proper scope
```

### AC-08 — Cache Hit Does Not Break Read-Your-Writes

```gherkin
Given a certificate was just updated and the endpoint promises read-your-writes
And the cache holds an older representation
When the client performs a GET right after the confirmed update
Then the API applies versioning, invalidation, or an appropriately fresh read path per contract
And does not serve stale data violating the guarantee just to boost hit ratio
```

### AC-09 — Cache Stampede Controlled

```gherkin
Given a hot cache key expires during peak traffic
When hundreds of requests look up that key concurrently
Then the system limits or coalesces origin load as designed
And does not bypass authorization or serve stale data outside policy
```

### AC-10 — Queueing Measured Separately

```gherkin
Given p99 rises as concurrent requests increase
When analyzing traces and metrics
Then queue wait, DB connection wait, and service execution are separated
And operators do not assume all latency comes from business code
```

### AC-11 — Little's Law Applied Within Matching Scope

```gherkin
Given a steady-state system with 400 requests/s throughput
And mean time within the same boundary is 0.25 seconds
When estimating average in-system requests
Then the result is approximately 100 requests
And mean latency is not replaced by p95 or by an offered rate exceeding capacity
```

### AC-12 — Retries Do Not Amplify Load Unboundedly

```gherkin
Given a dependency returns 503 for a brief period
When a client attempts to retry
Then the client enforces retry budgets, backoff, and jitter per contract
And does not send unbounded retries that breach quotas or overload queues
```

### AC-13 — Cost per Attempt Differs from Cost per Operation

```gherkin
Given a certificate issuance requires 2 HTTP attempts and 1 provider signing call
When calculating the cost of the completed business operation
Then all attempts and provider calls within the same scope are included
And the cost of a single HTTP attempt is not reported as the full cost per certificate
```

### AC-14 — Admission Latency Does Not Substitute for Completion Latency

```gherkin
Given a POST certificate request returns 202 after 100 ms
And workers finish issuing the certificate after 45 seconds
When the system reports performance
Then admission response latency and business completion latency are reported separately
And 100 ms is not published as the time to issue a certificate
```

### AC-15 — Quota Exceeded Returns Appropriate 429

```gherkin
Given a tenant has exceeded its contractual rate limit
When the tenant sends a new request
Then the API can return 429 with appropriate retry guidance
And does not pretend to succeed or enqueue work past quota
```

### AC-16 — SLO Evaluates Success and Latency Under Stated Load

```gherkin
Given a GET endpoint has a response-time SLO for eligible requests
When running step-up load tests
Then results report latency percentiles, success rate, and offered throughput together
And high throughput is not claimed when most requests fail
```

### AC-17 — Data Rate and Call Count Calculated Separately

```gherkin
Given two workloads share 200 requests/s but have different body sizes
When calculating network load and egress cost
Then the system uses actual bytes transferred for each workload
And does not assume equal bandwidth consumption solely from equal RPS
```

### AC-18 — Batching Preserves Per-Item Authorization

```gherkin
Given a batch request contains certificates from multiple tenants
And the caller only has access to tenant A
When the API optimizes retrieval with a batch query
Then each resource is filtered/authorized appropriately
And tenant B's data is never returned merely to save HTTP round trips
```

### AC-19 — Load Tests Have Reproducible Conditions

```gherkin
Given a team runs a benchmark comparing two API versions
When publishing latency or throughput improvements
Then workload mix, offered load, cache state, resource limits, and environment are disclosed
And measurements taken under differing conditions are not compared as equivalent
```

### AC-20 — Cost Improvements Do Not Break Business Functionality

```gherkin
Given an optimization reduces cost per GET by trimming returned fields
When rolling out the optimization to existing consumers
Then field/default contracts and compatibility are tested
And workflows needing additional data have a valid retrieval path with total cost measured
```

## 30. Common Misconceptions

| Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| "Latency and throughput are both speed, so they are interchangeable." | Misaligned SLOs/benchmarks. | One is time per request; the other is work per second. |
| "100 Mbps bandwidth means 100 MB/s transfer." | 8× capacity estimation error. | Mbps is megabits/s; ideal ceiling is 12.5 MB/s. |
| "Fast first byte means the response finishes downloading quickly." | Large bodies hurt UX. | TTFB and total response time are distinct. |
| "Low p50 means all users see fast responses." | Ignores p99 tail and timeouts. | Track percentiles and errors together. |
| "p99 = maximum time." | Misses worst-case outliers. | A percentile is not a maximum. |
| "High RPS means many business operations succeeded." | 429/500 counted as "throughput." | Separate offered rate, completed throughput, and goodput. |
| "High cache hit ratio guarantees low cost." | Expensive misses, costly invalidation. | Measure saved backend work and workload cost. |
| "Cache hits use no bandwidth." | Caches still send responses to clients. | Caches typically reduce origin load, not client egress. |
| "Shrinking payload 5× shrinks latency 5×." | TTFB/DB time still dominates. | Only byte-dependent transfer/serialization changes. |
| "Adding workers infinitely scales throughput infinitely." | Contention and queue explosion. | Find the actual bottleneck and saturation point. |
| "If average requests are fast, the API handles any burst." | Tail latency and queues blow past deadlines. | Measure peak load, p99, and backpressure. |
| "Little's Law multiplies p95 by RPS." | Incorrect concurrency estimate. | Use steady-state throughput and mean time within the same boundary. |
| "Making every POST async completes business work faster." | Only admission is faster; queues grow. | Measure completion latency and worker capacity. |
| "Retries always improve reliability." | Retry storms and duplicate side effects. | Use budgets, idempotency, and error classification. |
| "Cost/request equals API selling price." | Confuses accounting, billing, and unit economics. | Separate provider cost, price, and business outcome cost. |
| "One gateway request = one DB query." | Misses fan-out and N+1. | Trace downstream calls and resources per operation. |
| "Caching private data on CDN by URL is enough." | Cross-tenant/user data leaks. | Use authorization-aware caching or avoid shared caches. |
| "Pagination always lowers total cost." | Extra requests/round trips. | Evaluate cost per useful item and full workflow. |
| "HTTP 304 means the server does zero work." | Ignores revalidation/metadata cost. | Request and validation still occur; only the body is omitted. |
| "A 30-second benchmark proves production SLOs." | Hides warm-up, cache effects, bursts, and tail. | Run representative tests over sufficient windows under reproducible conditions. |
| "A p99 SLO means 100% of requests stay under threshold." | Over-promising. | Percentile SLOs bind to a window and eligible request set. |
| "Fast paths can skip authorization to cut latency." | Data leaks or privilege escalation. | Correctness and security are non-negotiable constraints. |

## 31. Checklist Before Publishing or Optimizing an API

- [ ] Specific goal identified: latency, successful throughput, bandwidth, cost per call, or business completion.
- [ ] Measurement milestones agreed: client end-to-end, TTFB, server duration, and async completion.
- [ ] Offered rate, completed throughput, goodput, and business operations/s separated.
- [ ] Units ms/s, req/s, Mbps, MB/s, MiB, and USD/request stated explicitly.
- [ ] p50/p95/p99 and timeout/error rates measured on the same workload.
- [ ] Percentiles not substituted for mean latency in Little's Law.
- [ ] Queue wait, connection pools, DB, CPU, I/O, network, and external quotas evaluated.
- [ ] Baseline captured for real traffic, payload sizes, route mix, cache hits, and tenant distribution.
- [ ] Actual network bytes, compression overhead, and egress billing scope identified.
- [ ] Payloads/schemas/projections omit unneeded or unauthorized data.
- [ ] Pagination bounded reasonably; total requests/cost to read full sets accounted for.
- [ ] Cache policies distinguish public, private, and fresh-read-required data.
- [ ] Cache keys properly scoped by identity/tenant/authorization; zero cross-tenant leaks.
- [ ] TTL/invalidation policies, ETag/conditional GET, and stampede protection in place where needed.
- [ ] Cost model covers compute, DB, network, storage, external calls, and shared costs.
- [ ] Average cost, marginal cost, and cost per successful business outcome distinguished.
- [ ] Impact of retries, fan-out, batching, and subrequests accounted for.
- [ ] Retry budgets, backoff, jitter, and idempotency implemented for writes.
- [ ] Rate limits, concurrency limits, and admission controls protect against overload.
- [ ] `429`/`503` and `Retry-After` used semantically without faking success.
- [ ] Async `202` admission and terminal completion tracked with separate metrics/SLOs for background jobs.
- [ ] Benchmarks measure success rate, tail latency, resource saturation, and cost proxies together.
- [ ] Load tests record environment, concurrency, arrival model, warm-up, and cache state.
- [ ] Coordinated omission and client/server telemetry differences checked when relevant.
- [ ] Metric labels exclude user IDs, request IDs, or tokens to avoid cardinality and PII risks.
- [ ] Security and tenant isolation enforced across caches, batches, and fast paths.
- [ ] Changes to limits, cache headers, fields, retry semantics, or response shapes reviewed for compatibility.
- [ ] Acceptance tests cover p99, throughput, bytes, caching, rate limiting, retries, and authorization.
- [ ] Runbook exists for regression investigation: route mix → tail latency → queue → dependency → network → cost.
- [ ] Optimization results verified by **user journey** and total business cost, not just one route's metric.

**Key takeaway:** **latency** is how long a single request takes to produce a response at a measurement point; **throughput** is how much work completes per second; **bandwidth** is a network channel's data-carrying capacity; **cost per call** is the resources/money attributed to one call under a defined model. They are related but **not interchangeable**. Improving an API requires measuring latency distributions, goodput, payloads, queues, caching, retries, and costs on the same workload—then optimizing the true bottleneck while preserving the HTTP contract, correctness, privacy, reliability, and compatibility.
