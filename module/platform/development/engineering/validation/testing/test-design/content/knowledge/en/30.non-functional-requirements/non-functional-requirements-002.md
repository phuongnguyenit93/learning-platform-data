# Designing Workloads for Latency, Throughput, and Resource Utilization

Performance testing is meaningful only when the workload represents how the system will be used. A figure like 500 requests per second does not fully describe load without knowing which requests are sent, what data sizes look like, at what pace users arrive, how many concurrent operations run, and how long the test lasts. The same throughput can produce very different latency and resource consumption depending on operation mix, cache hits, payload sizes, database queries, and retry behavior.

A **workload** is the model of work a system must process over a period of time. Workload design must specify the volume and types of operations, arrival timing distribution, concurrency levels, input data, system state, and client behaviors. Tests then measure latency, throughput, error rate, and resource utilization to evaluate whether the system meets non-functional requirements.

Within **VALIDATION_TESTING_TEST_DESIGN**, the objective is to convert performance requirements into test cases with inputs, expected results, and traceability. This lesson focuses on modeling workloads to measure three closely related result groups: latency, throughput, and resource utilization.

## 1. Starting from Non-Functional Requirements

Before generating load, convert qualitative requirements into measurable criteria. Statements such as "the API must be fast," "the system handles many users," or "must not consume too much CPU" are insufficient as oracles.

A performance requirement should specify:

- Actions or endpoints in scope.
- Types of users or clients generating load.
- Mix of operations and data.
- Expected and peak load levels.
- Duration for which load must be sustained.
- Metrics to measure and calculation methods.
- Acceptance thresholds.
- Environmental conditions and initial state.
- Permitted error rates or resource limits.

An example requirement can be written as:

> With a workload consisting of 70% list read queries, 20% detail views, and 10% profile updates, at a steady arrival rate of 300 requests/second for 30 minutes, p95 latency of successful requests must not exceed 400 ms, error rate must stay below 0.5%, and application cluster CPU must not stay continuously above 80%.

This is an illustrative example. Actual thresholds must come from SLOs, product requirements, infrastructure capacity, and service owner decisions.

### 1.1. Distinguishing Goals, Load, and Limits

| Component | Question | Example |
|---|---|---|
| SLI | What is measured? | p95 latency, goodput, error rate |
| SLO or acceptance criteria | What level counts as passing? | p95 under 400 ms |
| Workload | What work must the system process? | 70% read list, 20% detail, 10% update |
| Load profile | How does load change over time? | Ramp-up then hold 300 requests/second |
| Resource budget | How many resources may be used? | Average CPU, memory, and connection pools |
| Test environment | Under what conditions is it measured? | Instance count, database config, cache state |

Do not rely on a single metric to represent all requirements. Low latency with a single concurrent request does not prove the system meets target load. High throughput with a surging error rate is not a good result either.

### 1.2. Setting Measurement Boundaries

Specify where latency starts and ends:

- Client sends request until full response is received.
- Gateway receives request until response is returned.
- Service begins processing until completion.
- Individual dependency call.
- Multi-API or message-based workflow.

These scopes are not interchangeable. Client-side latency reflects end-to-end experience, while server-side latency helps isolate time spent inside the application. Retain correlation IDs or trace IDs to link both perspectives.

## 2. Three Primary Metric Groups

### 2.1. Latency

Latency is the time an operation takes from a defined start point to a defined end point. For APIs, latency is typically measured from when the client begins sending a request to when the client finishes receiving the response.

Latency can include:

- Wait time in client or connection pools.
- DNS, TCP connection, and TLS if within measurement scope.
- Time through gateways or load balancers.
- Queue wait time.
- Application processing time.
- Cache, database, or external service query time.
- Time transmitting the response back to the client.

Do not measure only internal processing time when the goal is end-to-end user experience.

### 2.2. Throughput

Throughput is the amount of work processed per unit of time. Clarify whether measuring requests sent, requests accepted, requests completed, or valid business operations succeeded.

Common measures:

- Offered request rate: rate at which clients attempt to send requests.
- Accepted rate: rate at which the system accepts requests.
- Completed throughput: rate at which requests finish.
- Goodput: rate of valid completed operations per business criteria.

If clients send 1,000 requests/second but the system completes only 700 requests/second, do not report throughput as 1,000 requests/second.

### 2.3. Resource Utilization

Resource utilization describes resource usage during workload execution.

Commonly measured resources:

- CPU utilization and CPU throttling.
- Memory resident set, heap, allocation rate, and garbage collection.
- Disk I/O, IOPS, throughput, and queue depth.
- Network bandwidth, packet rate, retransmissions, and connection counts.
- Database connections, active queries, lock waits, and buffer/cache.
- Threads, workers, event loops, and task counts.
- Queue depth, consumer lag, and wait time.
- File descriptors, sockets, and connection pools.

High utilization does not automatically mean the system is failing. Correlate it with latency, throughput, error rate, and operational limits. 90% CPU can still be fine if latency meets SLOs without throttling; conversely, low CPU with high latency may indicate blocking on queues, locks, or dependencies.

## 3. Workload Modeling

A workload must describe both the content of work and how work arrives at the system.

A basic model includes:

1. Operation mix: proportions of each operation type.
2. Arrival pattern: the cadence at which requests arrive.
3. Concurrency: how many operations are active simultaneously.
4. Payload profile: data sizes and characteristics.
5. User behavior: think time, sessions, and action sequences.
6. Data state: database size, cache state, and data distribution.
7. Duration: ramp-up, steady-state, and ramp-down durations.
8. Environment: machine, instance, network, and dependency configurations.

### 3.1. Operation Mix

A system typically handles multiple request types with different processing costs. Workloads should model proportions based on business usage.

Example for an order management application:

| Operation | Share | Cost Characteristics |
|---|---:|---|
| GET order list | 50% | Reads multiple rows, pagination |
| GET order detail | 25% | Reads order and relations |
| POST create order | 10% | Validates, writes to database, emits events |
| PATCH update status | 10% | Writes data and audit records |
| GET report | 5% | Aggregate queries, potentially CPU or I/O heavy |

Benchmarking only simple GETs and concluding the entire system handles the load yields unrepresentative results.

### 3.2. Operation Mix May Vary Over Time

Operation ratios can shift by time of day or event:

- Business hours: heavy lookup operations.
- End of day: heavy reporting.
- Start of day: heavy logins and synchronization.
- Flash sales: heavy reservation and payment requests.
- Post-incident periods: heavy status lookups and retries.

Multiple workload profiles can be designed rather than forcing all behavior into a single average mix.

### 3.3. Payload Profile

Payload size affects networking, parsing, allocation, serialization, and databases.

Describe:

- Request and response sizes.
- Number of fields or items in collections.
- Ratios of empty, small, medium, and large data payloads.
- Upload/download file sizes.
- String lengths and JSON nesting depth.
- Number of relations to load or update.
- Ratio of hot records to distributed records.

A workload using only small payloads can miss memory pressure or request body size limits.

## 4. Arrival Rate and Concurrency

These two concepts are related but distinct.

- Arrival rate is the rate at which new requests arrive at the system.
- Concurrency is the number of requests currently being processed or in flight in the system at a given moment.

If latency rises while arrival rate remains constant, the number of waiting or in-flight requests typically increases. Conversely, if a test fixes the number of virtual users, arrival rate may drop when latency increases.

### 4.1. Closed Workload Model

In a closed model, each virtual user sends a request, waits for a response, pauses for think time, and then sends the next request.

Example:

~~~text
User 1: request -> wait response -> think 2s -> request
User 2: request -> wait response -> think 2s -> request
User 3: request -> wait response -> think 2s -> request
~~~

When the server slows down, users complete requests more slowly and the rate of new requests automatically decreases. This model suits sequential interactive user behavior, but can mask a system's inability to sustain a fixed arrival rate.

### 4.2. Open Workload Model

In an open model, requests arrive according to an arrival schedule independent of prior request completion times.

Example:

~~~text
0 ms:    request A
10 ms:   request B
20 ms:   request C
30 ms:   request D
...
~~~

If the system slows down, requests continue arriving on schedule. Queues and concurrency grow, revealing the capacity to sustain incoming load or the overload point.

This model fits scenarios where arrival rates are driven externally, such as independent users, webhooks, events, or producers.

### 4.3. Choosing a Model by Objective

| Objective | Typically Suitable Model | Rationale |
|---|---|---|
| Simulating sequential user interactions | Closed | Think time depends on responses |
| Testing an API against target arrival rate | Open | Arrival pace does not slow when server lags |
| Measuring consumer load from a message broker | Open or arrival replay | Producers emit messages independently |
| Testing interactive session-based systems | Closed or hybrid | Involves think time and action chains |
| Finding the saturation point | Open ramping arrival rate | Observes queue, latency, and goodput as load rises |

A hybrid workload can model user sessions at a high level and request arrival rates at the service layer. What matters is explicitly documenting the model and load generation method.

### 4.4. Little's Law

Little's Law relates the average number of items in a system, throughput, and average residence time:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items in the system.
- \(\lambda\): average throughput, in items per second.
- \(W\): average time a work item spends in the system, in seconds.

For example, if a system completes an average of 200 requests/second and each request stays in the system an average of 0.25 seconds, the average number of requests in the system is about 50:

\[
L = 200 \times 0.25 = 50
\]

This is an average relationship under steady-state conditions with a consistent scope definition. Do not use it to derive p95 concurrency or accurately predict behavior when queues are growing out of control.

## 5. Latency Distribution and Percentiles

Latency is not a single value. Each request takes a different duration, so examine the distribution.

Common statistics:

- Mean: arithmetic average.
- Median or p50: 50% of requests have latency no greater than this value.
- p90: 90% of requests have latency no greater than this value.
- p95: 95% of requests have latency no greater than this value.
- p99: 99% of requests have latency no greater than this value.
- Maximum: highest latency observed in the sample.

### 5.1. Why Mean Is Insufficient

Suppose there are 100 requests:

- 95 requests complete in 100 ms.
- 5 requests complete in 2,000 ms.

Mean latency is:

\[
\frac{95 \times 100 + 5 \times 2000}{100} = 195\text{ ms}
\]

A mean of 195 ms hides the fact that 5% of requests took up to 2 seconds. Median remains near 100 ms. p95 or p99 exposes tail latency.

### 5.2. Percentiles Are Distribution Thresholds

If p95 = 400 ms, approximately 95% of observations have latency not exceeding 400 ms under the chosen percentile calculation method. The remaining ~5% can be higher.

A percentile does not mean every request must fall below the threshold. SLOs must specify the measurement window and how errors, timeouts, and canceled requests are handled.

### 5.3. Selecting Percentiles by Experience and Risk

| Metric | Used to Observe |
|---|---|
| p50 | Typical experience at the center of the distribution |
| p90 | Moderate slow tail |
| p95 | Tail latency for most users |
| p99 | Rare but impactful slow requests |
| Maximum | Outliers and extreme events in the sample |

Do not pick a percentile simply because a benchmark tool provides it by default. Choose based on business impact and request counts in the measurement window.

### 5.4. Percentiles Depend on Sample Size

In a test with very few requests, p99 is unstable and may sit close to the maximum. Sufficient observations are needed for reliable tail latency evaluation. Reports should state request count, measurement duration, and percentile method.

### 5.5. Histograms Beat Averages for Distribution Analysis

Latency histograms store request counts across time buckets. Histograms can approximate percentiles and compare distributions across phases.

When aggregating across multiple instances, do not average individual percentiles and call that the system-wide percentile. Aggregate histograms or appropriate observation data across instances instead.

## 6. Coordinated Omission and Load Generation

A benchmark can underestimate tail latency if the generator sends the next request only after the previous one completes.

This phenomenon is commonly called coordinated omission: when the system slows down, the load generator itself reduces its sending rate, so periods where the system should have received new requests are not fully recorded.

### 6.1. Example

Suppose a test aims to send one request every 100 ms. The server stalls for 2 seconds.

- An open-loop generator continues scheduling requests during those 2 seconds.
- A closed-loop generator has only one waiting request; it does not send subsequent requests until the current one finishes.

Closed-loop results can miss much of the waiting time new users would actually experience.

### 6.2. Mitigating Measurement Bias

- Use open workloads when testing fixed arrival rates.
- Record both scheduled send time and actual send time.
- Monitor whether the generator has sufficient CPU and network capacity to emit load.
- Record delayed, skipped, or unsent requests.
- Use tools with well-understood coordinated omission correction if applicable.
- Report offered load and achieved load separately.

Do not blindly apply latency compensation. Understand from which timestamp the tool measures and whether requests were genuinely sent on schedule.

## 7. Throughput, Goodput, and Error Rate

Throughput should be measured alongside business outcomes. A system can increase completed request counts by returning errors quickly, which does not mean it completes more useful work.

### 7.1. Distinguishing Rates

| Metric | Interpretation |
|---|---|
| Offered rate | Requests per second the generator intends to send |
| Sent rate | Requests per second actually sent |
| Accepted rate | Requests accepted by the system |
| Completion rate | Requests finished per second, including successes and errors per definition |
| Success throughput | Requests completed successfully per second |
| Goodput | Valid business operations completed per second |

For example, an order creation request returning HTTP 200 while missing order line items should not count toward successful goodput if business criteria require completeness.

### 7.2. Error Rate

Error rate can be calculated as:

\[
\text{Error rate} =
\frac{\text{Failed requests}}{\text{Total completed or evaluated requests}}
\times 100\%
\]

Define the denominator. Some reports count timeouts and cancellations as errors; others classify them separately. Requests dropped by the generator should not silently disappear from offered load reporting.

### 7.3. Throughput Can Drop Under Increasing Load

As a system approaches saturation:

- Queues grow.
- Threads or connections are held longer.
- Lock contention rises.
- Garbage collection or I/O slows down.
- Timeouts and retries add extra load.

Useful throughput may plateau or drop even as offered rate rises. This is a key signal for identifying capacity limits.

## 8. Resource Utilization and Saturation

Utilization indicates how much of a resource is in use; saturation indicates work waiting because the resource cannot keep up. These two concepts are related but distinct.

Examples:

- High CPU utilization with growing run queues: CPU may be a bottleneck.
- Low CPU while connection pools stay exhausted: requests are waiting for connections.
- Memory steadily growing over hours: possible leak or unbounded cache.
- Moderate disk utilization with rising I/O latency: storage may be slow.
- Low network bandwidth with high retransmissions: possible packet loss or congestion.
- Low worker utilization with growing queue depth: workers may be blocked on a dependency.

### 8.1. CPU

Measure:

- CPU utilization per instance and cluster-wide.
- CPU throttling when running in containers.
- Run queue or runnable thread count.
- User CPU and system CPU.
- CPU by service or process.

Combine CPU with latency and throughput. High CPU accompanied by proportional throughput gains can indicate efficient use; sustained high CPU without rising goodput signals saturation or wasted processing.

### 8.2. Memory and Garbage Collection

Measure:

- RSS or working set.
- Heap used and heap committed.
- Allocation rate.
- Garbage collection frequency and pause times.
- Object retention or cache size.
- OOMs, swapping, or memory pressure.

Workloads must run long enough to observe memory trends. Short tests may miss gradual leaks or periodic GC pauses.

### 8.3. Disk and Storage

Measure:

- Read/write throughput.
- IOPS.
- I/O latency.
- Queue depth.
- Disk space and file growth rate.
- Temporary files and log volume.

A workload writing many small records behaves differently from one writing a few large files. Payload profiles and operation mixes must reflect that.

### 8.4. Network

Measure:

- Inbound and outbound bandwidth.
- Connection counts.
- Connection establishment rate.
- Retransmissions and packet loss.
- TLS handshake time if in scope.
- Response size and request size.

The generator itself can become a network bottleneck. Monitor generator machines too so generator limits are not mistaken for system limits.

### 8.5. Database and Connection Pools

Measure:

- Active, idle, and waiting connections.
- Connection acquisition latency.
- Query latency by query group.
- Lock waits and deadlocks.
- Transaction duration.
- Buffer/cache hit ratios.
- Replication lag if applicable.
- Database CPU, memory, and I/O.

If the application waits to acquire a connection, server-side handler latency may not have started or may exclude that wait. Distinguish client latency, pool wait, and query execution.

### 8.6. Queues and Workers

Measure:

- Queue depth.
- Oldest message age.
- Consumer lag.
- Active/idle workers.
- Processing duration.
- Retry counts and dead-letter counts.
- Wait time from enqueue to start of processing.

If producer throughput exceeds consumer throughput over an extended period, backlog grows. A system might not return errors yet while already failing business deadlines.

## 9. Bottlenecks and Saturation Points

A bottleneck is the component limiting the speed or processing capacity of the overall system. The saturation point is the load region where additional offered load no longer yields proportional goodput, often accompanied by rising latency or error rates.

### 9.1. Common Signals

| Observation | Potentially Related Bottleneck |
|---|---|
| High CPU, growing run queue, flat goodput | CPU or lock contention |
| Rising pool wait, DB connections at limit | Connection pool or database capacity |
| Rising query latency, high DB I/O | Database storage or query plans |
| Continuously rising queue depth | Consumer capacity or downstream dependency |
| Gradually rising memory, long GC pauses | Allocation pressure, cache, or leak |
| Rising network retransmissions | Network path or peer |
| Low CPU, high latency, blocked threads | Dependency wait, locks, or pool |
| Rising 429/503 errors | Rate limits or capacity protection |

These are diagnostic hypotheses, not conclusions. Traces and component-level metrics are needed to confirm.

### 9.2. Finding Bottlenecks via Controlled Load Stepping

Step offered load upward in stages:

1. Low baseline.
2. Expected load level.
3. Higher load level.
4. Near-limit level.
5. Beyond-limit level if environment permits.

At each step, record latency distribution, goodput, error rate, resource utilization, and saturation signals. If goodput plateaus while latency climbs rapidly, the system may have hit a bottleneck.

### 9.3. Do Not Watch CPU Alone

CPU is easily visible, yet it is not always the limiting factor. A service can use minimal CPU while blocked on database locks, pools, rate limits, or networking. Analysis must combine metrics and traces.

## 10. Types of Workload Tests

Each workload test answers a distinct question.

| Test Type | Objective | Load Characteristics |
|---|---|---|
| Baseline | Measure behavior at low load as comparison reference | Small, steady load |
| Load test | Verify requirements at expected load | Representative workload held long enough |
| Stress test | Find limits and degradation patterns | Load pushed beyond target levels |
| Spike test | Observe reaction to sudden load bursts | Rapid rise, rapid drop, or brief hold |
| Soak / endurance test | Detect leaks and long-term degradation | Steady load over extended periods |
| Capacity test | Determine processing capacity under defined criteria | Controlled stepping up to thresholds |
| Scalability test | Measure capacity change when adding resources | Compare multiple configurations |
| Volume test | Test large data volumes | Large datasets with realistic queries and updates |

Do not call every test sending many requests a load test. State clearly what question the test is designed to answer.

## 11. Designing Load Profiles Over Time

A test should have defined phases:

1. Setup and system readiness verification.
2. Warm-up.
3. Ramp-up.
4. Steady state.
5. Ramp-down.
6. Cool-down and final result collection.

### 11.1. Warm-Up

Warm-up allows the system to stabilize caches, JIT, connection pools, database buffers, or initialization mechanisms. Do not mix warm-up figures into steady-state results when measuring steady-state performance.

Warm-up can also be a requirement itself if real users commonly hit the system right after deployment or scaling from zero. In that case, run a separate cold-start test.

### 11.2. Ramp-Up

Ramp-up increases load gradually to avoid unintended spikes. Example:

| Phase | Offered Rate |
|---|---:|
| Minutes 0–2 | 50 requests/second |
| Minutes 2–4 | 100 requests/second |
| Minutes 4–6 | 200 requests/second |
| Minutes 6–8 | 300 requests/second |

This is an example. Each step needs enough duration to measure a meaningful state.

### 11.3. Steady State

Steady state is the phase maintaining a relatively stable workload to measure SLOs and resource usage. Specify:

- Target offered rate or concurrency.
- Duration.
- Warm-up interval excluded from reports.
- Early stop conditions when the system becomes unsafe.
- Metrics and sampling intervals.

### 11.4. Ramp-Down

Ramp-down reduces load in a controlled manner. This phase helps observe queue draining, worker shutdown, connection release, and recovery time. Do not terminate the test immediately when stopping requests if a backlog remains.

## 12. Workloads Representative of Users

Workloads should model user behavior, not just endpoints.

Example shopping session:

1. View catalog.
2. Search products.
3. View details.
4. Add to cart.
5. Update quantity.
6. Create order.
7. Check order status.

Steps may include think time and branching probabilities. Some users only browse; some complete purchases. If every virtual user runs the exact same sequence, the workload may be unrepresentative.

### 12.1. Session Mix

| Session | Assumed Share | Action Sequence |
|---|---:|---|
| Browse only | 55% | Catalog, search, details |
| Cart activity | 25% | Browse, add to cart, update cart |
| Purchase | 15% | Browse, cart, checkout, create order |
| Order tracking | 5% | Login, check order status |

Shares should come from analytics or product-owner-confirmed assumptions. Do not use arbitrary percentages and claim they represent production traffic.

### 12.2. Think Time

Think time is the time a user waits or thinks between actions. It can be modeled as a distribution rather than a fixed constant.

Examples:

- Fast: 1–3 seconds.
- Typical: 3–10 seconds.
- Long: 10–30 seconds.

These ranges are illustrative. Actual data can come from analytics or user studies. Think time lowers request rate in closed models and alters concurrency.

### 12.3. User Data and Cache Locality

If all virtual users access the same record, cache hit rates can be artificially high. If every request uses purely random data, cache hit rates can be unrealistically low.

Workloads should specify:

- User and session counts.
- User distribution across tenants.
- Hot data access ratio.
- Cold data access ratio.
- Key distribution following Zipf or another realistic distribution if justified.
- Expected cache hit ratio.

Do not use a single fixed key across all requests if simulating distributed access.

## 13. Data Workloads and System State

Performance results depend heavily on the dataset. A database with a few hundred rows behaves very differently from one with tens of millions of rows.

Describe the dataset:

- Total record count.
- Table and index sizes.
- Number of tenants or partitions.
- Record distribution over time.
- Active/archived record ratio.
- Cardinality of filter fields.
- Join and relationship proportions.
- Number of hot records.
- Cached data ratio.

### 13.1. Small vs. Large Datasets

| Dataset | What It Can Detect | What It Can Miss |
|---|---|---|
| Small | Functional bugs, simple baselines | Large indexes, partitions, storage pressure |
| Production-like | More realistic query plans and cache behavior | Certain extreme-scale or rare cases |
| Large synthetic | Capacity and volume behavior | Data distributions differing from production |

Datasets must be sufficiently representative and comply with data policies. Do not copy production personal data into test environments without proper authorization and protection.

### 13.2. Data Skew

Data skew occurs when certain keys or partitions receive most requests. It can create hotspots even when overall load is modest.

For example, 30% of requests target one large tenant or one popular SKU. Tests must include hotspot workloads if the product exhibits that pattern.

### 13.3. Read/Write Ratio

The read/write ratio affects locks, cache invalidation, replication, and I/O.

Examples:

- 90% read / 10% write.
- 70% read / 30% write.
- 50% read / 50% write.

Do not change this ratio without documenting it in the test definition. Two workloads both at 200 requests/second with different write ratios can produce vastly different resource profiles.

## 14. Load Levels, Concurrency, and Virtual User Counts

Virtual user count is not throughput. One user may send many requests per second or very few depending on think time and latency.

In a closed model, an approximate relationship is:

\[
\text{Throughput} \approx
\frac{\text{Concurrent users}}
{\text{Response time} + \text{Think time}}
\]

Example with 100 users, average response time 0.5 seconds, and think time 1.5 seconds:

\[
\text{Throughput} \approx \frac{100}{0.5+1.5}=50
\]

Approximately 50 iterations/second under the simplified model. One iteration may contain multiple requests, so request throughput also depends on requests per iteration.

This is an approximation, not a substitute for actual measurement. When response time changes, a closed model automatically alters its sending rate.

### 14.1. Do Not Derive User Counts from Request Rate Without Behavior Data

To translate 300 requests/second into virtual users, you need:

- How many requests each user makes per iteration.
- Think time.
- Response time.
- Session mix.
- Active user ratio.

If data is missing, state assumptions clearly rather than presenting an overly precise-looking user count.

### 14.2. Concurrent Requests Differ from Concurrent Users

One user can issue multiple requests in parallel. One request can spawn multiple internal calls or fan out to dependencies. Distinguish:

- Concurrent sessions.
- Concurrent client requests.
- In-flight server requests.
- Active worker tasks.
- Database connections.
- Concurrent dependency calls.

These counts can differ significantly.

## 15. Combining Latency, Throughput, and Resource Utilization

All three metric groups must be read together.

| Latency | Goodput | Resources | Possible Interpretation |
|---|---|---|---|
| Low | Scales with load | Headroom remains | System is handling load well |
| Slight rise | Increasing | Utilization rising | Load increasing without saturation |
| Rapid rise | Plateaus | CPU or I/O near limit | Likely reached a bottleneck |
| Rapid rise | Drops | Queues and errors rising | Saturation or overload |
| High | Low | Low CPU | Dependency wait, locks, pools, or network |
| Low | High | Memory rising steadily | Possible leak or unbounded cache growth |
| Low p50, high p99 | Stable | GC pauses or queue spikes | Tail latency driven by intermittent events |

Never diagnose a bottleneck from a single snapshot. Examine time series and correlations across metrics.

## 16. Designing Test Profiles

Maintain multiple profiles to answer different questions.

### 16.1. Profile A: Normal Daily Load

Objective: verify SLOs under representative conditions.

- Operation mix based on analytics.
- Typical daytime arrival patterns.
- Production-like dataset.
- Explicit warm-up and steady state.
- Measure p50, p95, p99, goodput, error rate, and resources.

### 16.2. Profile B: Peak Hours

Objective: verify capacity under elevated traffic.

- Increase arrival rate via ramp-up.
- Increase share of order creation or popular queries if justified.
- Use appropriate data skew and cache locality.
- Monitor queues, pool waits, and saturation.

### 16.3. Profile C: Spike

Objective: check reaction to sudden traffic surges.

- Jump rapidly from baseline to peak.
- Hold load for a defined period.
- Drop load and observe recovery.
- Measure backlog drain time and latency recovery.

### 16.4. Profile D: Soak

Objective: detect degradation over time.

- Maintain steady workload for an extended duration.
- Track memory, file handles, connection pools, queues, and GC.
- Compare start, middle, and end metrics.
- Check error accumulation and resource leaks.

### 16.5. Profile E: Stress

Objective: find limits and degradation behavior.

- Step load upward past targets.
- Observe goodput plateaus, latency tails, and errors.
- Verify overload protection, rate limits, and graceful degradation.
- Stop at guardrails to protect the environment.

## 17. Defining Stop Conditions and Guardrails

Stress or spike tests can cause overload. Test plans must define stop conditions in advance.

Example guardrails:

- Error rate exceeds threshold over a sustained interval.
- p99 latency exceeds safety limit.
- Database connection pool is exhausted.
- Memory approaches container limits.
- Disk space drops below safety threshold.
- Queue backlog exceeds recoverable bounds.
- External dependencies begin rate-limiting or returning errors.

Guardrails need an assigned owner and a mechanism to halt the generator. Do not let a test run indefinitely merely to find a breaking point.

## 18. Measuring Latency Accurately

### 18.1. Use Appropriate Clocks

Measuring durations within the same process should use a monotonic clock to prevent system clock adjustments from distorting elapsed times. When correlating events across machines, use synchronized traces or timestamps and understand clock skew.

### 18.2. Separate Client-Side and Server-Side

Record:

- Client start.
- Request sent.
- Gateway received.
- Service started.
- Dependency started/finished.
- Service finished.
- Response received.

These milestones break latency down into network, queue, application, and dependency time.

### 18.3. Timeouts Must Be Included in Results

Timed-out requests must not be excluded from latency reports. They are meaningful outcomes. Timeout counts and timeout rates can be reported separately, but never compute p95 solely over fast successful requests and conclude performance is good.

### 18.4. Canceled Requests

Cancellations can originate from the client or the system. Classify:

- Client canceled because the user navigated away.
- Generator canceled due to deadline.
- Server canceled due to overload or shutdown.
- Dependency timeout leading to workflow cancellation.

Classification aids understanding of error rates and latency distributions.

## 19. Validating the Load Generator

The load generator itself can become a bottleneck or emit load differently than expected.

Monitor:

- Generator CPU and memory.
- Network utilization.
- Socket and file descriptor counts.
- Scheduled, sent, and completed request counts.
- Scheduler lag.
- Connection reuse and TLS behavior.
- DNS caching.
- Internal generator queues.

If the generator fails to produce the target load, the test does not prove the server withstood that load.

### 19.1. Distributed Load Generation

When multiple generators are required:

- Partition each node's load share clearly.
- Synchronize clocks and configurations.
- Avoid nodes sharing an unintended bottleneck.
- Aggregate histograms properly.
- Collect errors and scheduler lag from every node.
- Record script versions and seeds.

Do not simply average per-node p95s to compute a global p95.

## 20. Controlling Environment and Reproducibility

Benchmark results are comparable only when generating conditions are known.

Record:

- Application version and commit.
- Instance, CPU, memory, and autoscaling configuration.
- Database version, schema, and indexes.
- Cache state.
- Dataset size and seed.
- Network topology.
- Dependency versions and quotas.
- Load generator version and script revision.
- Operation mix and arrival schedule.
- Warm-up, ramp-up, steady state, and ramp-down.
- Test execution time and background activities.

If autoscaling is enabled, record instance counts over time. If warm/cold cache states differ between two runs, latency comparisons may be unfair.

## 21. Designing Workload Test Cases

A workload test case should include:

| Field | Content |
|---|---|
| Test ID | Identifier |
| Requirement ID | Source non-functional requirement |
| Risk | Consequence if unmet |
| Target service | Service or endpoint |
| Operation mix | Ratio of each operation |
| Arrival model | Open, closed, or hybrid |
| Arrival rate | Requests or iterations per second |
| Concurrency | Target in-flight requests or users |
| Payload profile | Data sizes and distribution |
| Dataset | Size, skew, and cache state |
| Duration | Warm-up, ramp-up, steady state, ramp-down |
| Expected latency | Percentiles and thresholds |
| Expected throughput | Goodput or success throughput |
| Expected resources | CPU, memory, pools, queues, and limits |
| Error budget | Permitted error rate |
| Guardrails | Stop conditions |
| Evidence | Histograms, metrics, traces, and logs |
| Environment | Versions and configuration |

### 21.1. Sample Test Case: Steady API Load

| Field | Content |
|---|---|
| Test ID | TC-NFR-LOAD-001 |
| Requirement | REQ-API-LATENCY-01 |
| Objective | Verify latency and goodput under normal daily load |
| Workload | 70% list, 20% detail, 10% update |
| Arrival model | Open |
| Offered rate | 300 requests/second |
| Duration | 5-minute warm-up, 30-minute steady state |
| Payload | Small/medium/large distribution per agreed profile |
| Dataset | Production-like dataset with hot keys |
| Expected latency | p95 does not exceed 400 ms |
| Expected throughput | Goodput meets approved threshold |
| Expected resources | CPU does not remain above budget; memory stable |
| Error criteria | Error rate below 0.5% |
| Oracle | Histograms, success count, resource metrics, and traces |

### 21.2. Sample Test Case: Finding Saturation Point

| Field | Content |
|---|---|
| Test ID | TC-NFR-STRESS-002 |
| Requirement | REQ-SERVICE-CAPACITY-02 |
| Objective | Identify region where goodput plateaus and latency climbs rapidly |
| Workload | Peak-hour operation mix |
| Arrival model | Open |
| Load steps | Step arrival rate upward by defined increments |
| Duration | Hold each step long enough to measure |
| Expected | Identify maximum load still meeting SLOs |
| Guardrail | Stop on error, memory, or queue limit breach |
| Oracle | Goodput, p95/p99, error rate, CPU, memory, queues, and DB |

### 21.3. Sample Test Case: Soak and Resource Leak

| Field | Content |
|---|---|
| Test ID | TC-NFR-SOAK-003 |
| Requirement | REQ-SERVICE-STABILITY-03 |
| Objective | Detect resource degradation over time |
| Workload | Steady operation mix |
| Arrival model | Per production profile |
| Duration | E.g., 8 hours or approved duration |
| Expected latency | Percentiles do not degrade past threshold |
| Expected throughput | Goodput stays steady |
| Expected resources | Memory, connections, and handles do not grow unboundedly |
| Oracle | Time-series metrics, histograms, pool stats, and error logs |

## 22. Result Analysis and Diagnosis

When a test fails, investigate in order:

1. Verify the generator emitted the exact intended workload.
2. Verify data and environment match the profile.
3. Identify when latency started climbing.
4. Compare offered rate, completed throughput, and goodput.
5. Inspect error rates, timeouts, and retries.
6. Correlate CPU, memory, I/O, network, pools, and queues.
7. Use traces to pinpoint where time was spent.
8. Check autoscaling, throttling, and dependency limits.
9. Re-run the same profile after making changes.

### 22.1. Analysis Example

Scenario:

- Offered rate rises from 200 to 400 requests/second.
- Goodput rises to 300 and then stays nearly flat.
- p95 climbs from 250 ms to 1.2 seconds.
- Application CPU is only around 45%.
- Connection pool shows many waiting requests.
- Active database connections hit their limit.

Initial hypothesis: connection limits or database capacity may be the bottleneck. Inspect pool wait times, query durations, and database metrics to confirm. Adding application CPU alone may not resolve the issue.

### 22.2. Before-and-After Comparisons

When evaluating optimizations:

- Use the same workload revision.
- Use the same dataset or seed.
- Keep generator and environment configurations equivalent.
- Run adequate warm-up and steady state.
- Compare histograms, goodput, errors, and resource time series.
- Repeat runs to assess variance.

Do not pick a single best run when other runs are unstable.

## 23. Reporting Workload Results

A report may include:

### Workload Definition

- Test objective.
- Operation mix.
- Arrival model and rate.
- Concurrency.
- Payload and dataset.
- Duration of each phase.

### Environment

- Application version.
- Infrastructure configuration.
- Databases and dependencies.
- Generator nodes.

### Results

- Offered, sent, accepted, and completed rates.
- Goodput.
- p50, p90, p95, p99, and maximum latency.
- Error, timeout, and cancellation rates.
- CPU, memory, GC, disk, network, pools, and queues.
- Observed saturation point or limits.

### Interpretation

- Which criteria passed or failed.
- Time intervals where degradation occurred.
- Confirmed bottlenecks and unconfirmed hypotheses.
- Measurement risks and limitations.
- Next tests or changes.

### Traceability

~~~text
REQ-NFR-API-01
  -> SLO: p95 <= 400 ms at target workload
  -> Workload: 70/20/10 operation mix, 300 req/s
  -> Test: TC-NFR-LOAD-001
  -> Evidence: latency histogram, goodput, resource metrics
  -> Result: PASS / FAIL with run identifier
~~~

## 24. Common Mistakes

- **Recording only virtual user counts:** fails to describe arrival rate and behavior.
- **Failing to distinguish open and closed models:** can mask overload.
- **Reporting only mean latency:** misses tail latency.
- **Excluding timed-out requests from results:** makes figures look artificially good.
- **Measuring only server CPU:** misses pools, databases, queues, and networking.
- **Testing a single endpoint:** workload fails to represent the operation mix.
- **Using only small payloads:** misses memory and serialization costs.
- **Oversimplified tiny datasets:** query and cache behavior differs from reality.
- **One key for every user:** creates unrealistic cache locality.
- **Not monitoring the generator:** mistakes generator limits for server limits.
- **Skipping warm-up or mixing warm-up into steady state:** makes results hard to compare.
- **Running too briefly:** misses leaks and long-term degradation.
- **Omitting guardrails:** stress tests can damage environments.
- **Averaging per-node percentiles:** produces invalid aggregate statistics.
- **Failing to record versions and configurations:** makes benchmarks non-reproducible.
- **Optimizing only throughput:** ignores latency and error rates.
- **Confusing high utilization with bottlenecks:** overlooks saturation and queues.

## 25. Workload Review Checklist

| Group | Question |
|---|---|
| Requirement | Are latency, throughput, error, and resource thresholds clear? |
| Scope | Measuring client-side, server-side, or workflow? |
| Operation mix | Are operation types representative? |
| Arrival | Open, closed, or hybrid? Why chosen? |
| Rate | Are offered rate and achieved rate separated? |
| Concurrency | Measuring concurrent users, requests, workers, or connections? |
| Think time | Do session behaviors include realistic think time? |
| Payload | Are data size distributions and structures included? |
| Dataset | Are size, skew, and cache state appropriate? |
| Duration | Are warm-up, ramp-up, steady state, and ramp-down defined? |
| Latency | Are p50, p95, p99, and timeouts captured? |
| Throughput | Is success throughput or goodput captured? |
| Resources | Are CPU, memory, I/O, network, pools, and queues tracked? |
| Generator | Does the generator have capacity to emit the load? |
| Guardrails | Are stop conditions clearly defined? |
| Environment | Are versions and configurations recorded? |
| Evidence | Can histograms, metrics, traces, and logs be correlated? |
| Traceability | Does the test link requirements, risks, and SLOs? |

## 26. Practical Workflow

When designing workloads for latency, throughput, and resource utilization:

1. Read non-functional requirements and identify SLIs, SLOs, or acceptance criteria.
2. Identify in-scope services, endpoints, or workflows.
3. Gather operation mixes and user behaviors from grounded sources.
4. Choose open, closed, or hybrid workload models.
5. Define arrival rates, concurrency, think time, and session mixes.
6. Specify payload profiles, dataset sizes, data skew, and cache states.
7. Design warm-up, ramp-up, steady state, and ramp-down.
8. Select latency percentiles, goodput, error rates, and resource metrics.
9. Verify the generator can emit the load and log scheduled loads.
10. Set guardrails and stop conditions.
11. Run baseline, load, stress, spike, or soak tests matching the questions to answer.
12. Correlate latency, throughput, resources, and saturation on a shared timeline.
13. Use traces and metrics to confirm bottlenecks.
14. Save environments, script revisions, seeds, and results for reproducibility.
15. Link workloads, test cases, and evidence to requirements and risks.

A well-designed workload captures realistic work, request arrival rhythms, concurrency levels, and the data the system must process. Latency shows how long each operation waits; throughput shows how much work the system completes; resource utilization and saturation show where capacity is consumed and where limits lie. Measuring all three groups under the same reproducible workload allows teams to determine at what load the system meets SLOs, how it degrades under overload, and which components need improvement.
