# Load Generator Limits and Avoiding Misattributed Bottlenecks

## Why Must We Verify Load Generator Capacity?

Performance tests typically rely on one or more load generators to send requests to an application or database, then measure throughput, latency, error rates, and resource utilization. Results accurately reflect the capacity of the system under test only when the load generator can produce the workload on schedule and record full response times.

A load generator is itself a software system with limits. CPU, memory, garbage collection, thread pools, event loops, network interfaces, socket counts, ephemeral TCP ports, DNS, TLS, connection pools, and result logging can all become bottlenecks. When a generator saturates, it may send fewer requests than planned, send requests late, queue on the client side, or omit part of the wait time. Observed throughput can look low and latency can be mismeasured. Testing teams may mistakenly conclude that the database has hit its ceiling when the load generator is actually the component falling behind.

In database performance optimization, this distortion is particularly dangerous. For instance, the goal is to measure 8,000 queries/second, yet the generator can only produce 3,500 queries/second because its CPU hits 100%. The database still has spare CPU, I/O, and connection capacity. The 3,500 queries/second figure is not the database's limit; it is merely the limit of the current test setup.

Distinguish three capacities:
- **Target load:** the amount of requests or transactions the scenario intends to issue.
- **Offered load:** the amount of requests actually submitted into the system over time.
- **Achieved throughput:** the amount of requests the system successfully completes per unit of time.

These three values can diverge when the generator, network, or target system saturates. Measure and report them separately. This lesson guides you through identifying generator limits, choosing load models, avoiding coordinated omission, distributing load across multiple machines, and verifying that latency/throughput metrics are trustworthy.

## Load Models Determine How Results Are Interpreted

### Closed Workload Model

In a closed model, a fixed number of virtual users or workers repeat a cycle:

1. Send a request.
2. Wait for the response to finish.
3. Sleep for think time if configured in the scenario.
4. Send the next request.

The number of active threads stays relatively fixed. When the system slows down, each worker spends more time waiting for responses, so the request submission rate drops automatically. This model fits questions like: "With 200 concurrent sessions, what response time and throughput do users observe?"

The closed model reflects a client population with bounded concurrency. However, when the server slows down, offered load drops along with it. It does not sustain a fixed arrival rate while the system is overloaded. If a closed model is used to simulate a continuous incoming event stream, results may underestimate the latency the system will suffer when requests keep arriving.

### Open Workload Model

In an open model, requests are scheduled at an arrival rate independent of how long previous requests take to finish. For instance, the scenario targets 2,000 requests/second for 10 minutes whether responses take 10 ms or 2 seconds.

This model suits workloads whose event arrival rate is largely independent of the system's instantaneous processing capacity, such as:
- Event queues or message consumers ingesting continuous data.
- APIs receiving traffic from many independent users.
- Scheduled batch ingestion.
- An integration system sending requests at a fixed cadence.

When the server slows down, pending requests can pile up at the generator or in intermediate layers. The tool must make clear whether requests were dispatched on schedule, delayed, dropped, or bunched into a later wave. If the generator lacks capacity to keep the schedule, even an open model on that setup ceases to produce the designed offered load.

### Choosing a Model Based on the Test Question

| Question | Suitable Starting Model | What to Monitor |
|---|---|---|
| 100 sessions interacting continuously like users | Closed | Concurrency, think time, per-iteration latency |
| System ingests 1,500 events/second | Open | Scheduled arrivals, actual starts, backlog, drops |
| Finding maximum throughput ceiling | Controlled ramp, optionally both | Offered load, achieved throughput, latency, and errors |
| Evaluating behavior under overload | Open or controlled arrival-rate workload | Queue growth, rejections, timeouts, recovery |
| Comparing connection pool configurations | Model replicating application concurrency | Acquisition wait, active sessions, DB capacity |

No single model is best for every test. The model must match the real-world behavior being simulated. State the model explicitly in reports because results from closed and open workloads cannot be compared directly when conditions differ.

## Coordinated Omission and Underestimated Latency

### The Phenomenon

Coordinated omission happens when a load generator records latency only for requests it actually sends, while ignoring or undercounting intervals where requests should have been dispatched per schedule but were delayed because the generator or system was busy.

A simple example: a generator is configured to send one request every 10 ms. One request takes 1 full second to finish. If the generator has only a single sequential worker that waits for the response before sending the next request, it skips roughly 99 scheduled requests during that second. The histogram records only the sent request and shows far fewer slow samples than a true periodic workload would experience.

When the server experiences a pause, GC, I/O stall, or overload, intervals without newly dispatched requests can disappear from measurements. The histogram then fails to capture the experience of a steady arrival stream.

### Impact

- Tail latency p95/p99 can appear lower than reality.
- Latency sample counts shrink during the exact moments the system is slowest.
- Offered load drops with response time, masking overload conditions.
- Comparing two configurations can mislead if one causes more stalls than the other.
- Operations teams may conclude the system meets its SLO even though a fixed arrival-rate workload would accumulate a backlog.

### How to Avoid It

- Pick an open model when the business workload has an arrival rate independent of response time.
- Use tools supporting scheduled dispatch and record scheduled time, actual start time, and completion time.
- Include pre-dispatch wait time before the request is actually sent if the tool supports it.
- Track expected requests, started requests, completed requests, dropped requests, and backlogs.
- Use histograms with enough resolution for tail latency instead of reporting only averages.
- Verify whether the tool applies coordinated-omission correction and understand how that correction works.
- Do not rely on correction as a substitute for a sufficiently capable generator; unsent data still cannot fully represent real load.

Some benchmark tools offer scheduled-dispatch modes or coordinated-omission correction. Option names and semantics vary. Read the tool documentation, save the test configuration, and state clearly whether correction was enabled or disabled.

## Common Bottlenecks in Load Generators

### CPU and Thread Scheduling

Generator CPU can saturate from building requests, serializing payloads, TLS encryption, parsing responses, logging, or computing test data. When CPU is exhausted, workers are not scheduled on time. Requests start late even while the server sits idle.

Symptoms:
- Generator CPU stays near 100% on one or more cores.
- Run queues or context switches rise.
- Actual request starts lag behind scheduled arrivals.
- Thread pools show many pending tasks.
- Client-side latency climbs without a matching rise in server-side execution time.

Check CPU usage per process and per core, not just machine-wide averages. A single-threaded event loop can saturate one core while total machine CPU sits at 25%.

### Garbage Collection and Memory Pressure

Generators allocating many request/response objects, retaining payloads, or buffering results too long suffer high allocation rates and GC pauses. If the test logs entire response bodies or stores every latency sample in a massive structure, instrumentation itself slows the generator down.

Symptoms:
- GC pauses coincide with delayed request starts.
- Heap grows steadily or full GCs occur frequently.
- High allocation rates.
- CPU spikes during GC activity.
- Client latency spikes without corresponding database waits.

Use bounded memory, reuse buffers where appropriate, retain only essential data, and flush histograms periodically. Do not disable GC to make numbers look prettier; test heap and GC configurations realistic for actual operation.

### Thread Pools, Event Loops, and Synchronization

A thread-per-request generator can run out of threads or stack memory. An asynchronous generator can bottleneck on its event loop, heavy callbacks, or internal queues. Synchronous logging, shared locks, or contended data structures can also block requests.

Monitor:
- Active threads, queued tasks, and rejected tasks.
- Event-loop utilization and callback durations.
- Lock contention inside the generator itself.
- In-flight requests and requests waiting to be sent.
- Active connections versus client pool limits.

Do not blindly increase thread counts. Too many threads increase context switching, memory usage, and contention. Diagnose whether workers are blocked on network, CPU, locks, or connection waits.

### Network Interfaces and Links

A generator can exhaust bandwidth or packet processing capacity before the database does. Large responses trigger this limit much sooner than small requests. NIC throughput, packet rate, retransmissions, dropped packets, socket buffers, and network paths all matter.

Symptoms:
- Network TX/RX approaches NIC limits.
- Retransmissions or packet drops climb.
- TCP send/receive queues build up.
- Clients see high latency while server execution time stays steady.
- Adding more generators on the same network segment does not raise throughput.

Measure both directions. For queries returning many rows, server-to-client traffic can dwarf request payloads. Account for response bytes and returned row counts in the workload.

### Sockets and Ephemeral TCP Ports

If a generator continuously opens and closes physical connections, it consumes large numbers of sockets and ephemeral TCP ports. Closed connections linger in TIME_WAIT for a period. At high connection-creation rates, the generator can hit ephemeral port exhaustion or suffer TCP handshake overhead.

Symptoms:
- Socket counts surge sharply.
- Many connections in TIME_WAIT or abnormal states.
- Connect timeouts or address/port exhaustion errors.
- High connection creation rate while request throughput stalls.
- The database sees far more short-lived connections than expected.

Use connection reuse whenever production uses pooling. If the goal is to test connect/disconnect overhead, create a dedicated test and label it explicitly as a new-connection workload. Do not mix both objectives in one result without separating them.

### TLS, DNS, and Authentication

TLS handshakes, certificate validation, DNS lookups, and authentication consume CPU and round trips. If every request opens a fresh connection, this overhead can dominate measurements. If production reuses long-lived connections, the generator should simulate that behavior.

Measure separately:
- DNS resolution time.
- TCP connect time.
- TLS handshake time.
- Authentication/session initialization.
- Connection pool acquisition.
- Request execution and response reading.

If a hostname resolves to multiple addresses or load balancers distribute unevenly, generators may hit different connection paths. Check DNS caching and endpoint resolution to ensure the test matches expected behavior.

### Logging and Metric Collection

Synchronous per-request logging can turn into an I/O bottleneck. Logging large response bodies, stack traces, or ultra-high-cardinality metric labels consumes CPU and memory. If logs are written to the same disk or shared network storage as the test database, measurements can be skewed.

Use aggregated histograms/counters, controlled sampling, and batched metric exports. Record enough data for analysis without making measurement heavier than the workload under test.

## Distinguishing Generator Bottlenecks from Database Bottlenecks

### Do Not Rely on a Single Metric

High generator CPU alone does not prove the generator is the bottleneck if the server is also saturated. Conversely, low database CPU does not prove the database has spare capacity if the workload is bound by locks, I/O, connection pools, or network.

Observe both sides on the same timeline:
- Generator: CPU, memory, GC, threads/event loop, connection pool, scheduled arrivals, actual starts, pending queues, dropped requests, network, and logging.
- Application: request queues, worker threads, connection acquisition, application CPU, serialization, retries, and timeouts.
- Database: active sessions, query throughput, CPU, I/O latency, lock waits, buffers/caches, temp usage, log flushes, connection counts, and query execution times.
- Network: throughput, round-trip time, retransmissions, packet drops, and queueing along relevant hops.

Synchronize clocks across machines to correlate events. Clock skew misaligns when the generator sent a request versus when the database logged the query. Use NTP or an appropriate sync mechanism, and prefer trace IDs and per-process monotonic timestamps for internal durations.

### Diagnostic Symptom Matrix

| Observation | Candidate Cause to Check |
|---|---|
| High generator CPU, rising scheduled arrivals, lagging actual starts; low DB CPU | Generator CPU or scheduler limitation |
| Generator GC pauses align with send stalls; no matching DB spike | Heap/GC pressure on generator |
| Generator network TX/RX near limit with large responses | NIC or network link bottleneck |
| Generator connection pool pending grows while DB session count stays low | Client pool or app-layer connection limit |
| High DB CPU, many active queries, generator has headroom | Database compute or query plans |
| DB I/O latency and read/write queues climb | Database storage/I/O subsystem |
| Lock waits climb while DB CPU stays moderate | Transaction contention or hot rows |
| High client latency, low server query duration, rising network metrics | Network, result fetching, or client processing |
| Offered load on schedule, DB throughput flat, queues and latency grow | Server-side saturation or downstream limit |
| Throughput jumps when adding generators without changing DB config | Previous generator was the bottleneck |

This matrix guides investigation rather than providing automatic conclusions. Inspect metrics alongside execution plans of representative queries.

### Breaking Down Request Time

A database request may comprise:

~~~text
client_elapsed =
    generator_queue_wait
  + client_connection_acquire
  + network_connect_or_round_trip
  + application_or_driver_work
  + database_server_work
  + result_transfer_and_fetch
  + client_result_processing
~~~

Components can overlap, especially when drivers use asynchronous I/O, streaming, or pipelining. Do not sum durations that already overlap. The goal is to define start/end boundaries for each metric and pinpoint which segment grows abnormally.

If database query statistics report low server elapsed time while client latency is high, examine pool waits, network round trips, fetching, response processing, and generator queues. If clients start requests on schedule while server elapsed time climbs, inspect execution plans, waits, locks, CPU, and database I/O.

### Separating Queues Across Layers

A system can accumulate queues at multiple layers:
- Load generator queue prior to dispatch.
- Client connection pool queue.
- Web server or application worker queue.
- Database connection/session queue.
- Lock waits or I/O queues inside the database.
- Network buffers/queues.
- Consumer or downstream service queues.

Measuring only end-to-end latency blends all of them into one number. Instrument each queue or use distributed tracing to find where wait time accumulates.

## Verifying Generator Capacity

### Testing Against a Lightweight Endpoint or Sink

Before benchmarking the database, verify the generator can sustain the target rate against a lightweight endpoint, mock server, or controlled sink. That endpoint must have minimal processing cost and enough capacity not to become a new bottleneck.

Measure:
- How many requests/second the generator emits with small responses.
- How many responses/second it processes at payload sizes matching the real workload.
- CPU, GC, network, and thread utilization at target load.
- Whether scheduled arrivals actually start on time.
- Whether histograms and metric exporters add noticeable overhead.

A sink endpoint validates baseline dispatch capacity only; it does not simulate JDBC, TLS, large responses, or database data overhead. Still calibrate afterward along a path close to the real workload.

### Stepping Load Up Incrementally

Run stepped load tiers such as 10%, 25%, 50%, 75%, 100%, and 125% of target. Hold each tier long enough to observe steady state and record:
- Target arrival rate.
- Actual request start rate.
- Completion throughput.
- Queue depth and dropped/rejected requests.
- Generator CPU, GC, network, and connection metrics.
- Database CPU, I/O, locks, sessions, and query latency.

If actual start rate begins lagging behind target before the database saturates, the generator or network path is the bottleneck. Do not blindly push concurrency higher; add generators, optimize the client, or adjust load generation and re-measure.

### Generator Headroom

The generator should retain spare resource headroom at target load to absorb bursts and variance. No single universal CPU or memory threshold fits all tools, yet if the generator repeatedly hits CPU, NIC, thread-pool, or event-loop limits, the test is no longer trustworthy.

Start by keeping generator CPU well below saturation, ensuring no long GC pauses overlap load dispatch, keeping network utilization below practical limits, and confirming queues do not grow steadily. Determine exact headroom thresholds through experimentation and environment characteristics.

Do not inspect only overall averages. One saturated core, one blocked event loop, or one overloaded NIC RX queue can delay requests while host-wide metrics look low.

### Scaling Across Multiple Generators

When one machine lacks capacity, distribute load across multiple independent machines. Total offered load equals the sum of load the generators actually emit—not the sum of configured targets.

For example, three generators each configured for 2,000 requests/second do not prove the system received 6,000 requests/second. Measure actual starts and completions per host, detect slow or disconnected nodes, and aggregate histograms properly.

When scaling out:
- Partition workloads and test data so all generators do not hit the same hot key unless production behaves that way.
- Deploy identical script versions, datasets, and required configurations.
- Synchronize clocks and tag metrics with a generator ID.
- Monitor each machine individually to catch early saturation on a single node.
- Avoid all nodes initializing TLS or connections simultaneously in an unrealistic connection storm.
- Aggregate histograms from buckets/counts or mergeable percentile structures—never average individual p95 values.
- Sum errors, timeouts, drops, and backlogs across all machines.

If every generator uses the same random seed, they may emit identical key sequences and inadvertently induce hot-key contention. Use distinct seeds or deliberately partition keys depending on test objectives.

## Workload Must Reflect How the Application Uses the Database

### Request Rate and Think Time

In a closed model, concurrency and think time govern arrival rate. A pool of 100 virtual users with 50 ms response time and 150 ms think time yields roughly:

~~~text
throughput ~= users / (response_time + think_time)
            ~= 100 / (0.05 + 0.15)
            ~= 500 requests/second
~~~

This is a steady-state estimate assuming each user has only one in-flight request at a time and durations are in seconds. When response time rises, closed-model throughput drops if user count and think time stay fixed.

In an open model, arrival rate is configured independently. If the system completes requests slower than arrivals, backlogs grow. Determine whether the tool uses unbounded queues, bounded queues, drops, or scheduled delays—each alters results.

### Data Distribution and Locality

A generator can accidentally produce a workload far easier or far harder on caches than production:
- Repeatedly querying the exact same few keys keeps the buffer cache artificially hot and concentrates lock contention.
- Sequential key generation alters index locality compared to random distributions.
- Using only small tenants ignores large tenants and skew.
- Querying exclusively brand-new records keeps caches cold throughout the test.
- Reading a single table when production joins multiple tables.
- Failing to mirror realistic read/write ratios or transaction sizes.

Match key, tenant, temporal, status, and query-mix distributions to the target workload. If testing worst-case behavior, build a separate scenario and label it explicitly as a stress or skew test.

### Connection Reuse and Transaction Duration

If production uses a connection pool, the generator should reuse connections accordingly. Opening a new connection per request turns a query benchmark into a TCP/TLS/auth and connection-churn test.

Simulate:
- Concurrent clients/sessions.
- Pool size and acquisition timeouts.
- Transaction duration and statements per transaction.
- Auto-commit versus multi-step transactions.
- Commit/rollback ratios.
- Prepared statements and parameter distributions.
- Fetch sizes and returned payload volumes.

A generator with a much larger pool than production can hide application connection-acquisition bottlenecks. An abnormally small pool creates artificial client-side bottlenecks. Document the configuration and goal of each test.

## Designing a Reliable Test

### Warm-Up, Ramp-Up, Steady State, and Cooldown

A scenario typically breaks down into:
1. **Warm-up:** initialize connections, warm JIT/caches, and stabilize components.
2. **Ramp-up:** increase load gradually to avoid unintended connection storms or spikes.
3. **Steady state:** hold target load long enough to measure throughput, latency, and resources.
4. **Cooldown:** reduce load cleanly and verify backlogs, queues, connections, and resources recover.

Exclude warm-up from steady-state statistics when measuring steady state. Conversely, do not omit cold-start measurement if cold start is part of product requirements; report cold-start runs separately.

### Repeatability and Comparison

Re-run with identical data, configuration, versions, workload, and environment. Track run-to-run variance. Never compare a cold-cache run against a warm-cache run and attribute the entire gap to a code change.

When comparing two versions:
- Keep generator count and configuration identical.
- Keep target arrival rate or concurrency model identical.
- Keep data and key distributions identical.
- Keep warm-up/steady-state durations identical.
- Monitor resources on both generator and database.
- Log deploys, background jobs, checkpoints, backups, and any events that could interfere.

### Histograms and Tail Latency

Averages hide slow requests. Use histograms to compute p50, p90, p95, p99, and p99.9 when needed. Note:
- Never average percentiles across generators.
- Merge histograms using buckets/counts or proper mergeable summaries.
- Enforce consistent units and time windows.
- Record sample counts to confirm percentiles have adequate sample size.
- Track timeouts and dropped requests separately; they must never vanish from latency reporting.
- Never strip outliers without an explicit rule and documented rationale.

If a request times out after 5 seconds, record it as a timeout/error and include it in error rates; do not simply discard it from histograms to make p99 look better.

### Defining Test Success

A test passes only when all criteria hold simultaneously:
- Actual offered load meets target during steady state.
- Generators retain headroom without unintended continuous queue growth.
- Error/timeout/drop rates remain within bounds.
- Successful throughput meets requirements.
- p95/p99 satisfy SLOs.
- Database and application stay within resource limits without degrading other workloads.
- Metrics sufficiently explain where latency arises.

If generators fail to achieve target offered load, mark the result **inconclusive / generator-limited** rather than reporting that the database hit capacity.

## Example: Generator Saturates Before the Database

A team wants to test a reporting API reading from PostgreSQL at 5,000 requests/second. The scenario runs one generator with 300 virtual users, where each request reads 200 rows and parses a JSON response.

Initial results:
- Target arrival rate: 5,000 requests/second.
- Actual request starts: hovering around 2,700 requests/second.
- Successful throughput: roughly 2,650 requests/second.
- Client p99: 900 ms.
- Generator CPU: one core at 100%, rising event-loop delay.
- Database CPU: 42%, steady storage latency, active sessions below pool limits.
- Server-side query p95: 35 ms.

Looking only at successful throughput, the team might think the database caps out around 2,650 requests/second. However, target and actual starts diverged sharply, and server-side query duration was far below client latency.

Inspecting the generator revealed synchronous JSON parsing callbacks running on the event loop, blocking the loop from dispatching new requests on time. After offloading heavy response handling to proper worker threads and splitting load across two generators, actual starts reached target. Database CPU and I/O then rose, lock waits appeared, and server throughput leveled off at a sustainable ceiling below target. Only then did the data become valid for diagnosing database capacity.

Lessons from this example:
1. Target load does not prove offered load reached the server.
2. Client p99 includes time at the generator, network, and server.
3. Low server query duration paired with high generator event-loop delay points toward client investigation.
4. After fixing the generator, re-run the baseline because the true bottleneck may shift.
5. Never draw database capacity conclusions from runs where the generator lacked capacity.

Numbers above illustrate the diagnostic logic. In real environments, correlate traces, request counters, and synchronized metrics across every layer.

## Load Generator Calibration Process

1. **Define targets:** throughput, concurrency, arrival rate, latency SLOs, transaction mix, and response sizes.
2. **Choose workload model:** closed or open matching the system behavior under simulation.
3. **Verify scripts:** ensure payloads, parameter distributions, think time, transactions, and connection reuse make sense.
4. **Run generator without database bottleneck:** use a sink or lightweight endpoint to measure emission and response-handling capacity.
5. **Step load up incrementally:** monitor target, actual starts, completions, queues, and drops.
6. **Monitor generator resources:** per-core CPU, GC, heap, threads/event loop, sockets, NIC, DNS/TLS, and logging.
7. **Test realistic response sizes:** large responses saturate clients far sooner than small responses.
8. **Add generators as needed:** distribute load, confirm each machine retains headroom, and verify aggregate offered load meets target.
9. **Run against the real database:** monitor generator, application, network, and database concurrently.
10. **Decompose latency:** separate generator queues, pool waits, network, server execution, fetching, and client processing.
11. **Repeat the test:** hold conditions identical to verify stability.
12. **Label the outcome:** server-limited, generator-limited, network-limited, client-pool-limited, or inconclusive if evidence is insufficient.

## Questions to Answer Before Publishing Results

### Did Offered Load Actually Reach Target?

Compare scheduled arrivals with actual request starts. If the tool does not export scheduled counts, use an equivalent metric or independent counter. Completion throughput cannot substitute for offered load because requests may be queued or dropped.

### Does the Generator Still Have Headroom?

Check per-core CPU, GC pauses, event-loop delay, thread queues, memory, NIC, and sockets. Do not inspect only host-wide average CPU. One saturated resource can throttle the entire generator.

### Were Requests Delayed or Omitted from Statistics?

Check dropped/rejected requests, schedule lag, queue depth, timeouts, and retries. Confirm whether the tool handles coordinated omission or applies correction. Never exclude timeouts from error rates.

### Where Is Latency Measured?

Confirm whether timers start before or after acquiring a connection, before or after sending the request, and stop at first byte or full response read. Client elapsed time and database server execution time cover different scopes.

### Is the Database Truly the Bottleneck?

Cross-check throughput, CPU, I/O latency, lock waits, active sessions, connection queues, execution plans, and wait events. If the database is not saturated while the generator fails to emit target load, you cannot conclude database capacity limits yet.

### Is the Workload Representative?

Check read/write ratios, transaction sizes, query mix, data skew, cache warmth, response sizes, connection reuse, and concurrency. An overly simple scenario can make the database look faster than reality; a scenario creating unintentional hot keys can make it look artificially slow.

## Common Mistakes

- **Reporting target rate as achieved throughput:** target is just configuration; measure actual starts and completions.
- **Treating all client latency as database time:** client time includes queues, pooling, network, fetching, and response handling.
- **Using closed models to draw conclusions about fixed arrival rates:** slow responses automatically throttle issuance.
- **Ignoring coordinated omission:** periods where scheduled requests should have arrived but were not sent disappear from histograms.
- **Checking only total generator CPU:** a single core or event loop can saturate first.
- **Calibrating with tiny responses for large-response workloads:** network and parsing costs are not comparable.
- **Opening TCP/TLS connections per request when production pools connections:** accidentally benchmarks connection churn.
- **Increasing thread counts endlessly:** context switching and memory pressure worsen generator performance.
- **Logging every request synchronously:** instrumentation becomes the bottleneck.
- **Checking only average latency:** p95/p99 and timeouts may be terrible.
- **Averaging p95 across multiple generators:** percentiles cannot be combined by averaging percentiles.
- **Skipping backlog and dropped-request metrics:** numbers ignore unprocessed load.
- **Using identical random seeds across all generators:** can create abnormal key distributions and hot-key contention.
- **Failing to synchronize clocks:** makes matching requests to traces and database metrics difficult.
- **Concluding the database hit capacity when the generator fell short:** that run is generator-limited.
- **Not re-running after fixing the generator:** the real bottleneck may only appear once offered load reaches target.

## Load Generator Evaluation Checklist

- [ ] Clearly distinguished target load, offered load, and achieved throughput.
- [ ] Selected appropriate closed/open workload model.
- [ ] Verified scheduled arrivals against actual request starts.
- [ ] Checked how the tool handles coordinated omission and documented any correction.
- [ ] Measured per-core generator CPU, GC, heap, and event-loop/thread utilization.
- [ ] Monitored connection pools, sockets, ephemeral ports, and connection creation rates.
- [ ] Measured NIC throughput, packet loss, retransmissions, and network latency.
- [ ] Checked overhead of TLS, DNS, serialization, response parsing, and logging.
- [ ] Recorded pending queues, schedule lag, drops, timeouts, and retries.
- [ ] Verified representative response sizes, data distributions, and query mix.
- [ ] Correlated generator metrics with application and database metrics over the same timeline.
- [ ] Used histograms to evaluate p95/p99 and properly merged data across multiple generators.
- [ ] Executed controlled ramp-up, steady-state, cooldown, and repeated runs.
- [ ] Confirmed generator headroom at published load levels.
- [ ] Marked results generator-limited/inconclusive whenever generator capacity fell short.

## Conclusion

The load generator is part of the test system and can become the bottleneck before the application or database does. When generator CPU, event loops, GC, thread pools, network, sockets, TLS, or logging hit limits, offered load drops below target. Client latency can also include wait times inside the generator and intermediate layers, so it cannot be treated as pure database execution time.

Choose the right workload model, measure scheduled arrivals alongside actual starts, monitor queues and drops, check for coordinated omission, and calibrate generators using workloads with realistic response sizes. During benchmarks, correlate generator, application, network, and database resources over the same time window. Only when generators sustain target offered load with spare headroom and complete telemetry can throughput and tail latency be used to evaluate the limits of the database system.