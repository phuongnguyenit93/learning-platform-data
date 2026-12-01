# What Execution Plans Do Not Fully Reflect: Network, Queues, and Application Processing

An execution plan reveals the steps a database management system (DBMS) intends to take or has taken to retrieve and modify data: table scans, index scans, joins, sorts, aggregates, filtering, and writes. While this is a vital source of truth when tuning SQL, it describes only one segment of a request's path. A plan with a low estimated cost or a tiny in-DB execution time does not guarantee fast end-user response times.

In a real application, a request may wait in an application server queue, wait to acquire a connection from a pool, traverse the network, wait for the DB to accept it, execute the query, stream results back, be decoded by the database driver, get mapped into objects by an ORM, and finally undergo business processing or rendering. Execution plans do not capture steps outside the database execution boundary. Even certain waits inside the DB must be inspected via wait events, session views, or dedicated telemetry rather than inferred solely from an operator tree.

Within the scope of DATABASE_PERFORMANCE, execution plans must be combined with load measurements, statistics, and data access mechanics. This lesson focuses on three dimensions frequently overlooked when reading execution plans alone: network, queues, and application-side processing. The goal is to locate where time is truly spent, target the right layer for tuning, and verify the end-to-end request after changes.

## 1. Scope of an Execution Plan

An execution plan describes how the query optimizer structures work inside the DBMS. Depending on the engine and collection mode, a plan can show:

- Data access operators such as table scan, index scan, index seek, or bitmap scan.
- Join order, join algorithms, sorts, aggregates, filters, and intermediate operators.
- Estimated row counts and sometimes actual row counts.
- Estimated costs, operator execution counts, memory usage, or temporary storage spills.
- Execution timings or per-operator timings in runtime analysis mode, if supported by the tool.

This data answers the question: how did the DBMS choose to execute the SQL statement, and is the internal database work reasonable?

Plans generally do **not** reflect:

- Time a request sits queued in a load balancer, web server, or application worker pool before calling the DB.
- Time spent waiting to acquire an available connection from a connection pool.
- Network latency between application and DB, round-trip counts, packet loss, and retransmissions.
- TCP/TLS handshake or authentication overhead if the application opens fresh connections.
- Time spent by the driver sending parameters, fetching result batches, decoding wire formats, and converting types into language structures.
- Time spent by an ORM instantiating objects, wiring associations, firing hooks, or triggering lazy loading.
- Time spent serializing JSON, calling downstream services, applying business rules, rendering UI, or writing logs.
- Time a query waits in internal DB admission queues prior to starting execution, if the plan does not break out that wait separately.

Plans also do not always yield a single timing number directly comparable across engines. Some tools display relative estimated cost rather than milliseconds. Others report per-operator runtime timings whose definitions may include or exclude different wait types. Consult your DBMS documentation and distinguish clearly among estimated cost, operator time, statement elapsed time, and application-side duration.

### Timing Boundaries to Distinguish

| Metric | Scope | Question It Answers |
|---|---|---|
| Request elapsed time | From when the app receives the request until the response completes | How long did the user wait? |
| Application queue wait | Time waiting for an application worker or runtime thread | Does the app have enough workers to handle load? |
| Connection pool wait | Time waiting to borrow a DB connection | Is the pool saturated or are connections held too long? |
| DB client call elapsed | From driver query invocation until completion per driver semantics | How long did the entire DB client call take? |
| DB statement execution | Time the DBMS spent processing the statement per DB metrics | How long did the SQL itself take inside the DB? |
| Result fetch/transfer | Time retrieving all result rows from the DB across the network | How large is the payload or how slow is transfer? |
| Application processing | Decoding, object mapping, computation, and serialization | How long did the app spend after receiving results? |

These spans can overlap or be defined differently across drivers. For instance, one driver API includes fetch time inside query execution time; another tracks execute and fetch separately. Confirm exact start and end boundaries before comparing measurements.

## 2. Network: Latency, Throughput, and Round Trips

Connections between application and DB traverse loopback interfaces, local networks, cloud subnets, VPNs, or multiple proxy hops. Network latency can become a substantial share of response time, particularly when the application issues many sequential calls.

### RTT and Sequential Round-Trip Overhead

RTT (round-trip time) is the duration for a packet to travel to the destination and return an acknowledgment. When each operation awaits the previous response before issuing the next request, every round trip adds a portion of RTT to total completion time.

For example, suppose an endpoint issues 40 sequential queries, each taking about 3 ms inside the DB over a link with a 12 ms RTT. Ignoring all other overhead, the minimum elapsed floor is already roughly:

```text
40 × (12 ms + 3 ms) = 600 ms
```

Meanwhile, an isolated execution plan shows only 3 ms. Consolidating those calls into one query or batch can slash sequential round trips dramatically. This is a classic culprit behind ORM N+1 query patterns.

Do not apply this multiplication mechanically to every connection. Certain protocols pipeline commands, drivers may read asynchronously, and DB processing can overlap with network streaming. Even so, whenever steps are sequentially dependent, RTT imposes a hard latency floor.

### Throughput and Result Size

Throughput measures how much data transfers per unit of time. A query returning few rows is typically RTT-bound; a query returning hundreds of thousands of rows can become bandwidth-bound, limited by socket reads, decoding, and client consumption speed.

As a rough estimate, if a result payload is 80 MiB and effective throughput is 40 MiB/s, ideal transfer alone takes around 2 seconds. In practice, protocol framing, TLS overhead, packet segmentation, congestion, fetch batching, decoding, and application consumption rate add further delay.

Execution plans report estimated or actual row counts emitted by operators, yet rarely show exact wire bytes transmitted to the client. Row width, character encoding, data types, `NULL`s, protocol framing, and compression all affect actual wire size.

### Network Metrics to Measure

| Metric | Meaning | When It Matters |
|---|---|---|
| RTT | Round-trip latency between app and DB | Many sequential queries or cross-region links |
| Throughput | Data volume transferred per second | Large query results or bulk data transfers |
| Packet loss | Dropped packets | Degrades throughput and spikes tail latency |
| TCP retransmission | Packets resent after loss or timeout | Signals link, NIC, or network path issues |
| Connection setup time | TCP/TLS setup and auth duration | Application opens new connections too frequently |
| Socket send/receive queue | Bytes queued awaiting send or read | One endpoint produces or consumes data slowly |
| TLS handshake/CPU | Handshake and encryption overhead | Short-lived connections, churn, or heavy TLS traffic |

Collect these metrics from both endpoints or network telemetry whenever possible. Rising retransmission counters on the DB host do not prove the DB host caused packet loss; the fault may lie at the client, switch, firewall, proxy, or intermediate link.

### Reducing Network Overhead

Commonly effective measures include:

1. Use connection pools to reuse connections, avoiding TCP/TLS handshakes and authentication per query.
2. Reduce round trips by consolidating queries, batching operations, or performing appropriate aggregations inside the DB.
3. Return only columns and rows the application genuinely needs; avoid fetching entire tables to filter client-side.
4. Use pagination or cursors/streaming for large result sets.
5. Co-locate application and DB closely on the network where architecture and availability requirements allow.
6. Investigate retransmissions, packet drops, bandwidth throttling, and TLS setup overhead when telemetry flags them.

Do not push every piece of application logic into the DB purely to trim network bytes if doing so makes SQL unmaintainable or shifts heavy CPU onto the database tier unnecessarily. Place processing based on total cost and architectural boundaries.

## 3. Queues: Waiting Before Query Execution Starts

A request can wait in multiple queues before an execution plan even begins running: web server request queues, worker pools, connection pools, DB connection admission queues, internal DB schedulers, lock queues, and storage I/O queues.

Looking solely at an execution plan may show a query running fast once started while hiding all the time it spent waiting beforehand.

### Common Queueing Layers

| Queue | Where It Lives | Metrics to Monitor |
|---|---|---|
| Request queue | Load balancer, web server, API gateway | Queue depth, oldest request age, rejected requests |
| Worker/thread pool | Application runtime | Active/idle workers, task queue depth, scheduling delay |
| Connection pool | Driver or DB access library | Active/idle connections, pending acquires, acquire wait |
| DB admission/connection | DB engine or DB proxy | Connection backlog, active sessions, max connection limits |
| Lock/latch wait | Inside the DB | Blocking sessions, lock wait duration, deadlocks |
| Storage I/O queue | Kernel, block device, or storage service | Queue depth, I/O latency, IOPS |
| Socket queue | TCP stacks at both ends | Send/receive queues, retransmits, socket buffer pressure |

A single request can traverse several queues in series. Measure wait time at each tier instead of lumping everything together as "the DB is slow."

### Little's Law and Concurrency

In steady state, Little's Law relates average concurrency in a system, arrival rate, and average residence time:

```text
L = λ × W
```

Where:

- `L` is the average number of active requests inside the system.
- `λ` is the average arrival rate.
- `W` is the average time from request arrival to departure.

For instance, if an application receives 100 requests/second and each request averages 0.2 seconds, average active concurrency is roughly 20. If latency rises to 1 second while arrival rate remains 100 requests/second, average active requests climb to roughly 100.

Little's Law applies to averages in steady state over a consistent measurement boundary. It does not directly predict p95/p99 percentiles or transient bursts building a backlog. However, it explains why rising response times drive up concurrent active requests under constant arrival rates.

When a pool or resource nears saturation, queue depths grow steeply. Adding more DB connections in that state merely increases sessions competing for CPU, memory, locks, and I/O without raising throughput. Identify true capacity limits and apply admission control or backpressure instead of blindly raising connection limits.

### Connection Pool Waits

Connection pools cap concurrent DB connections to protect the database and avoid connection setup overhead. When all connections are checked out, incoming requests queue up.

Metrics to monitor:

- Max pool size, active, idle, and pending acquire counts.
- Connection acquire wait time at p50/p95/p99.
- Connection hold duration per request.
- Connection acquire timeout rate.
- Connections held abnormally long or leaked without being returned.
- Active queries per connection and open transaction duration.

High pool waits can occur even when DB CPU is low. Causes include holding DB connections across external HTTP calls, opening transactions too early, failing to close cursors/result sets, undersized pools, or long-running DB queries occupying slots.

Increase pool size only after verifying DB capacity and headroom. If 30 connections already saturate DB I/O, raising the pool to 100 merely creates extra contention and deeper internal queues.

## 4. Application Processing After the DB Returns Results

Once the DB finishes executing a query, the application may still perform substantial work before completing the response. Execution plans do not capture these steps.

### Drivers and Result Fetching

Database drivers may fetch rows in batches, buffer the entire result set eagerly, or expose a cursor/stream. Fetch size affects round-trip counts, client memory consumption, and time to the final row.

- Too small a fetch size triggers excessive network round trips.
- Too large a fetch size consumes heavy RAM, increases GC pressure, and delays processing.
- Eagerly buffering full results delays incremental processing and risks memory pressure.
- Streaming supports incremental processing, though cursor and connection lifetimes must be managed carefully because long-lived cursors hold DB resources.

When instrumenting, separate execute time from fetch time if the driver exposes both. For async APIs, distinguish command dispatch, metadata receipt, first-row receipt, and final-row receipt.

### ORMs and Object Mapping

ORMs instantiate objects per row, wire entity graphs, check identity maps, trigger lazy loading, and run lifecycle hooks. On large result sets, object allocation and relationship hydration can take longer than DB query execution itself.

The N+1 query pattern is a classic example: one query loads a list of parent records, and each parent record triggers a child lookup query. Every individual query's execution plan may look pristine with fast index seeks and tiny row counts, yet total DB calls and network round trips cripple the request.

Remediation approaches include:

- Using eager loading, joins, or batch fetching appropriately to cut DB call counts.
- Projecting only required fields into lightweight DTOs.
- Avoiding loading large associations unused by the caller.
- Applying pagination instead of materializing unbounded datasets.
- Inspecting SQL logs and query counts per HTTP request.

Overly broad joins can also multiply duplicate parent rows that the ORM must deduplicate or reassemble into an object graph. Evaluate query consolidation alongside payload size and mapping cost.

### Business Logic, Serialization, and Rendering

The application layer may compute metrics, check authorization, convert currencies, aggregate records, serialize JSON, compress payloads, or call downstream services. Client-side code may parse payloads, sort lists, mount UI components, and render views.

Useful metrics to capture:

| Stage | Metrics |
|---|---|
| App worker | Queue wait, scheduling delay, worker utilization |
| Driver | Execute time, fetch time, rows fetched, bytes received |
| ORM | Query count, mapping duration, objects allocated |
| Runtime | CPU time, allocation rate, GC pauses, heap usage |
| Business logic | Per-step execution time, downstream service call counts |
| Response | Serialization time, response bytes, compression time |
| Client | Parse time, render time, long tasks, and UI errors |

If DB queries return rapidly yet API responses remain slow, inspect payload size, allocations, GC pauses, and serialization before modifying execution plans.

## 5. Why DB Time and Application Time Diverge

Suppose an endpoint takes 900 ms from incoming request to completed response. Instrumentation breaks it down as:

| Component | Duration |
|---|---:|
| Application worker queue wait | 80 ms |
| Connection pool wait | 250 ms |
| DB statement execution | 20 ms |
| Result fetch and network transfer | 180 ms |
| ORM mapping and business logic | 220 ms |
| Response serialization | 90 ms |
| Other overhead and measurement gap | 60 ms |
| **Total** | **900 ms** |

In this breakdown, the execution plan shows the SQL statement running in 20 ms. Optimizing an operator from 20 ms down to 10 ms saves only 10 ms out of 900 ms. If pool wait dominates, address connection hold duration or concurrency. If object mapping dominates, reduce object counts or payload width.

The numbers above are hypothetical to illustrate time decomposition. In live systems, stages can overlap asynchronously; individual spans do not always sum neatly to exact request duration. Identify parent/child span relationships to avoid double-counting nested spans.

## 6. Tracing End-to-End Across a Request

To pinpoint where time goes, use distributed tracing or correlated logs carrying a shared correlation ID across layers.

A trace hierarchy might look like:

```text
HTTP request
  ├─ application queue
  ├─ worker execution
  ├─ acquire DB connection
  ├─ DB client call
  │    ├─ send command
  │    ├─ DB statement
  │    └─ fetch result
  ├─ ORM mapping
  ├─ business logic
  ├─ downstream service call
  └─ response serialization
```

Each span should record start/end timestamps, status/errors, and attributes for grouping. OpenTelemetry or equivalent tracing frameworks work well here. Propagate trace context across service boundaries so spans link cleanly.

### Instrumentation Principles

1. Measure total request time at the application boundary using a monotonic clock within the process.
2. Track queue wait and worker processing separately.
3. Measure connection acquisition time, connection hold duration, and transaction duration.
4. Separate execute and fetch spans where supported by the driver.
5. Attach a normalized query fingerprint or operation name instead of raw SQL containing sensitive data.
6. Record rows fetched and bytes received when available.
7. Instrument ORM mapping, business logic, downstream calls, and serialization.
8. Use sensible trace sampling to avoid introducing excessive overhead.
9. Account for clock skew across hosts when correlating distributed logs; rely on per-process monotonic clocks for span durations.

Never log passwords, tokens, personal data, or sensitive literal parameters in traces. Normalize SQL statements and redact literals according to your security policy.

## 7. Distinguishing In-DB Waits from External Waits

Execution plans may omit or obscure certain wait times. Combine them with DBMS diagnostic views:

- Session/activity views showing active, idle, or waiting sessions.
- Wait events or wait statistics identifying which resource class sessions wait on, depending on the DBMS.
- Blocking sessions and lock graphs exposing lock chains.
- Query statistics showing execution counts, total time, average time, and row totals.
- Connection/admission metrics revealing session limits or admission queues.

Distinguish three categories:

1. **DB execution work:** CPU, I/O, joins, sorts, aggregates, and data access operators.
2. **DB internal waits:** locks, latches, buffer waits, log flushes, parallel workers, or internal resource waits.
3. **External waits:** application pool waits, network transit, worker queues, driver fetching, ORM mapping, and response serialization.

A DB session waiting on a lock still spends time inside the DB, yet that time is not the cost of a scan or join operator. A request stuck waiting on a connection pool does not even have an active DB query running yet. Avoid attributing pre-DB or post-DB time to the execution plan.

## 8. Diagnostic Workflow When the Plan Looks Good Yet the Request Is Slow

Trace the request path from the outside in:

1. **Verify the symptom.** Record endpoint, request type, p50/p95/p99 latency, timeouts, and incident timestamps.
2. **Check request queues.** Determine whether requests wait for workers or thread pools before starting.
3. **Check connection pools.** Measure pending acquires, acquire latency, active/idle counts, and connection hold times.
4. **Measure the DB client call.** Separate command dispatch, statement execution, and result fetching if supported.
5. **Cross-check the DB.** Inspect execution plans, query statistics, actual vs. estimated rows, wait events, lock waits, and I/O.
6. **Inspect the network.** Check RTT, retransmissions, packet loss, throughput, new connection rates, and payload sizes.
7. **Measure application processing.** Inspect ORM mapping, query counts, CPU, allocations, GC pauses, business logic, and serialization.
8. **Compare fast vs. slow requests.** Compare traces on the same endpoint with masked parameters under similar workloads to spot which span diverges.
9. **Formulate a testable hypothesis.** E.g., pool waits spike because transactions hold connections open during external API calls.
10. **Change one factor and re-measure.** Hold load, dataset, and cache state comparable; measure both DB metrics and end-to-end request latency.

If instrumentation is missing, add minimal targeted spans to separate stages. Avoid changing indexes, resizing pools, and tweaking fetch sizes simultaneously, or you will not know which change drove the outcome.

## 9. Three Real-World Scenarios

### Scenario A: Fast Plan Yet Slow API Due to N+1 Queries

A screen loads 100 orders. The main query takes 5 ms; each order then fetches customer details in a 2 ms query. Every individual plan shows a clean index seek and tiny row counts.

Yet the application makes 101 sequential DB calls. With an 8 ms network RTT, round-trip latency dwarfs operator cost. Tracing reveals high DB call counts and high cumulative fetch time.

Using joins, eager loading, or batch fetching slashes DB calls. After changing, check returned row counts, payload bytes, and ORM mapping time; an overly wide join can trade N+1 calls for an inflated result set.

### Scenario B: Fast DB Statement Yet Requests Stall on Pool Waits

During peak traffic, DB telemetry shows a median statement time of 12 ms with spare CPU capacity. Yet API p95 latency spikes to 700 ms. Pool metrics show 100% active connections, growing pending acquires, and a 400 ms p95 acquire wait.

Traces reveal threads opening a DB transaction, keeping the connection checked out, and calling an external payment gateway over the network. That external network call does not belong inside the DB transaction, yet it pins the connection.

Shorten the transaction by fetching needed state and committing/closing before calling the external service, or tune concurrency after validating DB headroom. Preserve business invariants and failure handling across steps; never split a transaction casually when atomicity is required.

### Scenario C: Large DB Result Set Causing Slow Application Processing

A reporting query uses sensible index scans and aggregations, returning 250,000 rows. The DB statement finishes in 300 ms, while result fetching takes 1.8 seconds, ORM mapping adds 900 ms, and JSON serialization takes 600 ms.

The execution plan does not reveal wire bytes transferred, fetch round trips, parsing speed, or object instantiation overhead. Options include pagination, trimming columns, aggregating in the DB, streaming file exports, or moving the report to an asynchronous background job.

When tuning, measure time to first row, time to last row, peak memory, GC pauses, bytes transmitted, and serialization time. If the business requires the full dataset, streaming lowers peak memory, though cursors and connections must be managed carefully.

## 10. Designing Before/After Measurements

A sound benchmark answers two questions simultaneously: did the DB do less work, and did users receive faster responses?

| Category | Before/After Metrics |
|---|---|
| Request | p50, p95, p99 latency, throughput, error/timeout rates |
| App queue | Queue depth, queue wait, worker utilization |
| Connection pool | Active/idle, pending acquires, acquire latency, hold duration |
| DB | Statement elapsed, query count, rows, CPU, I/O, wait events, lock waits |
| Network | RTT, bytes transferred, throughput, retransmits, packet drops |
| Driver/fetch | Execute time, fetch time, fetch count, rows/bytes received |
| Application | ORM mapping, business processing, CPU, allocations, GC, serialization |
| Correctness | Data accuracy, ordering, pagination, transaction semantics, error handling |

Keep workloads identical or repeatable. If user volume, dataset size, cache state, or network latency shifts between runs, measurements may no longer reflect the SQL change.

Inspect percentiles rather than averages alone. A connection pool can exhibit low mean wait time while a subset of requests stalls badly. A query can average fast DB times while certain parameters pull huge datasets. Grouping by query fingerprint and request class prevents masking tail anomalies.

## 11. Choosing Where to Optimize

| Evidence | Layer to Investigate First | Candidate Remedies to Test |
|---|---|---|
| Slow DB statement, high actual rows, or poor plan | SQL, statistics, and DB | Rewrite SQL, refresh statistics, design suitable indexes |
| Fast DB statement yet slow pool acquisition | Application and pool | Shorten connection hold times, tighten transactions, tune concurrency |
| Many small queries with high RTT | App–DB communication | Batching, joins, eager loading, fewer round trips |
| High fetch time with large row/byte counts | Payload and network | Column/row filtering, pagination, cursors, or streaming |
| DB finishes fast yet ORM mapping is slow | Application tier | Projections/DTOs, smaller object graphs, avoid lazy loading |
| Slow serialization or UI rendering | API/client | Smaller payloads, pagination, appropriate compression, async processing |
| High wait events / lock waits | DB transaction behavior | Shorten transactions, reduce contention, consistent lock ordering |
| Deep request queues while DB sits idle | Workers / app admission | Tune worker counts, queue limits, and admission control |

Do not optimize whichever layer happens to have the easiest metric to read. Prioritize the component consuming the largest share of latency or driving tail spikes, while checking knock-on effects on neighboring layers.

## 12. Checklist When Execution Plans Do Not Explain Latency

- [ ] Are start and end boundaries clearly defined for both app and DB timings?
- [ ] Are requests waiting for application workers or request queues?
- [ ] Does the connection pool show pending acquires or elevated acquire waits?
- [ ] How many DB calls does one request issue, and is there an N+1 pattern?
- [ ] Did RTT, retransmissions, packet loss, or new connection rates shift?
- [ ] Does the query return excessive rows or bytes?
- [ ] Is the driver spending time on fetching, decoding, or type conversion?
- [ ] Is the ORM instantiating too many objects or lazy-loading associations?
- [ ] Did application CPU, allocations, GC pauses, or serialization times increase?
- [ ] Are there DB wait events, lock waits, or internal queues hidden from the plan?
- [ ] Do all spans share a reliable correlation ID and trustworthy timestamps?
- [ ] Did you re-measure end-to-end latency and verify correctness after tuning?

## 13. Decision-Making Principles

Execution plans explain work inside the database, yet user-perceived performance reflects the entire journey from request arrival to response delivery. Networking adds round-trip and payload-transfer overhead; queues stall requests before the DB even begins; drivers, ORMs, and application logic spend extra time after the DB completes.

When a plan looks healthy yet requests stay slow, decompose latency across every stage and link measurements using traces or correlation IDs. Correlate application, connection pool, DB, network, and OS metrics over the same window. Only after pinpointing the dominant cost component can teams select the right intervention.

After tuning, verify response times, throughput, queue depths, DB call counts, payload sizes, and resource usage. A meaningful optimization improves end-to-end experience, preserves data correctness, and avoids pushing the bottleneck onto another tier.
