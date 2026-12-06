# Identifying Bottlenecks and Capacity Limits of Each Component

A service can run smoothly at low load yet become slow, reject requests, or turn unstable when traffic grows. The root cause does not necessarily sit in the first component receiving requests. The API may have spare CPU while the database exhausts connections; workers may look healthy while queues grow continuously; the application may process quickly yet hit external vendor quotas. Therefore, capacity assessment must trace the entire path of work and identify which component limits the end-to-end journey rate.

In an Operational Readiness Review (ORR), teams must demonstrate that the service can serve expected load at acceptable latency and error rates, retain reserve capacity when load spikes or partial capacity is lost, and detect saturation before hitting failure. The assessment must pinpoint per-component limits, measurement conditions, current bottlenecks, mitigations, and monitoring owners.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, capacity and performance are evaluated alongside user journeys, SLIs/SLOs, dependencies, alerting, and incident response. The goal is not achieving a headline requests/second number in an isolated test, but establishing the load level the service can sustainably support under defined production conditions.

## 1. Distinguishing Load, Capacity, and Bottlenecks

Three terms must be used consistently:

- **Load (workload):** the amount of work the system must process over a period, along with its characteristics. Load can be described via requests/second, transactions/second, messages/second, concurrent users, payload sizes, or read/write ratios.
- **Capacity:** the amount of work a component or entire service can handle under defined conditions while meeting quality objectives.
- **Bottleneck:** the component or constraint limiting end-to-end capacity, causing other parts to wait, grow backlogs, increase latency, or reject work.

Capacity is not a condition-independent constant. It shifts with request size, read/write ratio, query complexity, cache hit ratio, replica count, connection pool settings, deployment region, quotas, and latency targets. When reporting "the service handles 1,000 requests/second," specify which requests, for how long, on what configuration, and at what latency and error rates.

**Throughput** is the amount of work completed per unit time. **Latency** is the time from work start to result. **Concurrency** is the number of work items actively processing or waiting simultaneously. A high-throughput system with excessive latency can still fail user experience expectations.

Bottlenecks typically fall into one of these categories:

- Saturated resources: CPU, memory, disk I/O, network, or connections.
- Concurrency limits: thread pools, worker pools, connection pools, semaphores, or max active requests.
- Growing queues: message brokers, task queues, executor queues, or internal buffers.
- Service limits: quotas, rate limits, max connections, or vendor caps.
- Sequential paths: a slow step or mandatory dependency on the critical path.
- Contention: locks, hot keys, skewed partitions, competing queries, or shared resource contention.

## 2. Starting from Journeys and Workload Models

Do not begin by bumping CPU or pod counts. First understand the actual work the system must handle.

### Describing the Workload

For each critical journey or capability, record:

| Attribute | Question | Example |
|---|---|---|
| Arrival rate | How many requests or transactions arrive per second/minute? | 300 order creations/second during peak hour |
| Burst | How sharply does traffic spike and for how long? | Traffic triples for 2 minutes |
| Concurrency | How many requests, sessions, or jobs run simultaneously? | 1,200 active requests |
| Size | What are average and upper-percentile request, response, message, or file sizes? | Average payload 20 KB, high percentile 200 KB |
| Work mix | What are read/write ratios, endpoint types, and complexity? | 70% reads, 30% writes |
| Fan-out | How many queries or dependency calls does one request trigger? | One request calls 3 services and runs 5 queries |
| Processing time | What are average and high-percentile processing durations? | p50 80 ms, p95 450 ms |
| Seasonality | Are there hourly, daily, seasonal, or campaign peaks? | Strong surge at month-end |
| Growth | How does load grow with users, data, or new features? | Transactions forecast to grow 30% per quarter |

Distinguish arrival rate from completion rate. Whenever requests arrive faster than processing capacity over a sustained interval, backlog grows. Queues may let the system return short-term successes, but this state cannot hold indefinitely.

### Choosing Meaningful Load Scenarios

A sound workload model should include:

- Normal load to establish baselines.
- Regular high load to validate peak-hour operations.
- Short-term peaks to test bursts and absorption.
- Stepwise ramp-up load to find where saturation begins.
- Sustained load to uncover memory leaks, queue buildup, connection leaks, and time-based degradation.
- Partial capacity-loss load to verify headroom and failover.
- Realistic business mix rather than repeating one lightweight endpoint.

Never use a single scenario to represent every journey. A cache-read endpoint can achieve very high throughput without reflecting an order-creation flow involving database writes, payment calls, and event publishing.

## 3. Tracing the Processing Chain to Find End-to-End Limits

Map the path of one unit of work from ingress to completion. Mark sequential steps, parallel branches, queuing points, and every external dependency.

Example order creation flow:

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway / Load balancer"]
    G --> A["Order API"]
    A --> D["Order database"]
    A --> Q["Message broker"]
    Q --> W["Order worker"]
    W --> P["Payment provider"]
    W --> D
    W --> N["Notification service"]
    D -. "Connection / IOPS" .-> DBM["Database capacity"]
    Q -. "Queue depth / lag" .-> QM["Broker capacity"]
    P -. "Quota / latency" .-> PM["Provider limit"]
~~~

At each step, ask:

1. At what rate does work arrive at this component?
2. How much work per second can this component handle under target conditions?
3. How much CPU, RAM, I/O, connections, or dependency calls does each unit of work require?
4. Are there hard limits such as quotas, max connections, thread counts, or partition counts?
5. When overloaded, is work queued, retried, rejected, or dropped?
6. What signal indicates this component is nearing saturation?
7. Can capacity scale independently, or must upstream/downstream components scale together?

Bottlenecks shift. Scaling API replicas can turn the database into the new limit. Optimizing the database can make the payment provider's quota the bottleneck. Re-measure the entire chain after every capacity change.

## 4. Reading Throughput, Latency, and Concurrency Metrics

### Throughput

Measure completed work, not just accepted requests. For asynchronous systems, separate:

- Requests accepted.
- Messages written to the broker.
- Messages picked up by consumers.
- Work processed successfully.
- Final business outcome confirmed.

If an API returns `202` after enqueuing, API throughput does not reflect business completion throughput. Queues can grow continuously while the API keeps reporting success.

### Latency

Measure latency distributions using p50, p90, p95, p99, or percentiles aligned with SLOs. Averages can hide a very slow tail. For multi-step journeys, measure both end-to-end time and per-hop durations.

Distinguish:

- **Service time:** time the component actively spends processing work.
- **Queue wait time:** time work spends waiting to be processed.
- **End-to-end latency:** total time the user waits for a result, including network, queuing, processing, and dependencies.

Near saturation, queue wait time can climb sharply even when service time barely changes.

### Concurrency and Little's Law

In a steady-state system, Little's Law relates average work in the system, completion rate, and residence time:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of work items in the system, including processing and waiting.
- \(\lambda\) is average throughput, in work items/second.
- \(W\) is average time a work item stays in the system, in seconds.

For example, if a system completes 100 requests/second and each request stays in the system an average of 0.2 seconds, average active or waiting requests are roughly 20. If latency climbs to 1 second while throughput remains 100 requests/second, average concurrency jumps to around 100—increasing required memory, connections, and threads.

Little's Law applies to stable systems with metrics measured over the same scope; do not use it to claim a system with unboundedly growing queues is stable.

## 5. Recognizing Resource Saturation

A component can begin degrading well before metrics hit 100%. Track utilization, wait queues, and completion times together.

### CPU

CPU saturation can appear as:

- Sustained high CPU utilization.
- Rising run queue or throttling.
- Request latency climbing without matching throughput gains.
- Heavy GC, serialization, compression, or compute-intensive code.
- Containers throttled by CPU quotas even while host nodes have spare CPU.

Distinguish process, container, and node CPU. In containers, CPU throttling can spike latency even when average CPU charts stay below 100%. Inspect throttled time, allocated cores, and CPU limits.

### Memory and Garbage Collection

Signs include:

- Continuously rising heap or working set.
- High allocation rate, longer GC pauses, or rising CPU spent on GC.
- Containers nearing memory limits and getting OOMKilled.
- Unbounded cache or object pool growth.
- Unexpected native memory, thread stack, or off-heap buffer usage.

Do not inspect only runtime heap. Container memory also includes native allocations, direct buffers, sidecars, and page cache depending on platform. Soak load helps expose leaks or structures growing over time.

### Disk and Storage I/O

Monitor:

- Read/write IOPS and throughput.
- I/O latency and queue depth.
- Storage capacity, growth rate, and time remaining until full.
- WAL/log writes, checkpoints, compaction, and background maintenance.
- Burst credits or volume tier performance caps where applicable.

Disks can be nowhere near full yet completely I/O saturated. A database with low CPU still stalls if storage latency or `fsync` wait is high.

### Network

Check:

- Bandwidth and packet rate.
- Retransmissions, packet loss, resets, and connection timeouts.
- NAT ports or conntrack tables.
- TLS handshake rates and encryption overhead.
- Inter-zone network latency or latency between app and database.
- Bandwidth caps on nodes, pods, interfaces, or network services.

Large payloads or heavy multi-service fan-out can turn the network into a bottleneck before CPU.

## 6. Recognizing Concurrency and Pool Limits

Many systems cap concurrent work to protect resources. Too small a pool queues requests despite low CPU; too large a pool overloads connections or increases contention.

| Component | Common Limits | Signals to Inspect |
|---|---|---|
| Web server | Max requests, accept queue, worker threads | Active requests, pending requests, rejected connections |
| Thread pool/executor | Worker count and queue capacity | Active threads, queue depth, task wait, rejected tasks |
| Database connection pool | Max connections, min idle, acquisition timeout | Active/idle connections, pending borrowers, wait time |
| HTTP client pool | Max connections, per-host limit, pending acquires | Leased connections, pending, timeouts, and reuse |
| Worker pool | Concurrent consumers or workers | Active workers, processing time, backlog, and errors |
| Semaphore/rate limiter | Allowed operations or rate | Wait/reject counts, permit usage, rate-limit responses |
| File descriptors | Process or container limits | Open descriptors, failed accepts/opens |

### Connection Pools Cannot Grow Arbitrarily

If each API replica has a max connection pool of 50 and 10 replicas run, total connections can reach 500—before counting workers, jobs, and admin tools. The database must tolerate this total plus memory and processing overhead per connection.

Scaling replicas without adjusting pool sizes can push total connections past database limits. Sum across all workloads, environments, and concurrent rollout surges. Pool caps must balance parallelism against real database capacity.

## 7. Checking Databases and Data Stores

Databases are frequent bottlenecks because requests share read/write state, contend on locks, and draw from shared connection pools.

Signal groups to inspect:

- Query throughput by operation type and table.
- Query latency p95/p99, slow queries, and execution plans.
- Active connections, idle connections, connection waits, and timeouts.
- Lock waits, deadlocks, transaction durations, and long-running transactions.
- CPU, memory, cache hit ratios, buffer reads, and storage I/O.
- Replication lag, WAL/binlog, checkpoints, vacuum/compaction, and background tasks.
- Data growth, index sizes, partition skew, and hot rows/keys.

A slow query may stem from missing indexes, poor execution plans, data skew, locks, or storage. Adding connections can worsen performance if the database is already CPU or I/O saturated.

### Measuring Database Cost per Transaction

Determine how many queries each request or transaction generates, their types, and write counts. If a request averages 4 queries, 100 requests/second generates ~400 queries/second—excluding retries, background jobs, and other tasks.

Measure by business journey. A single endpoint may look light, while a composite flow running sequential queries can drive high latency and database load.

### Inspecting Read Replicas

Read replicas boost read capacity, provided replication lag and consistency requirements are evaluated. Do not route read-your-own-writes flows to replicas unless the application tolerates stale reads. Balance read traffic so one replica does not run hot or take heavier queries than peers.

## 8. Checking Queues, Workers, and Asynchronous Processing

Queues absorb bursts and decouple intake from execution, but they do not create infinite processing capacity. If average arrival rate stays above completion rate, backlog grows.

Monitor:

- Message arrival rate and completion rate.
- Queue depth and oldest message age.
- Consumer lag, active workers, and processing time.
- Retry counts, redeliveries, dead-letter queues, and poison messages.
- Message sizes, partition counts, and key distribution.
- End-to-end time from enqueue to business completion.

For instance, a queue receives 800 messages/second while workers complete 600 messages/second; backlog grows ~200 messages/second during that period. Adding workers helps if workers are the limit and databases/providers have spare capacity; if downstream dependencies are saturated, adding consumers worsens outages.

Define policies for:

- Max concurrent messages in flight.
- Backpressure when backlogs or dependencies breach thresholds.
- Retries with backoff, jitter, and caps.
- Dead-letter handling and safe replay procedures.
- Idempotency for duplicate message handling.
- Prioritizing critical work and capping wait times.
- Alerting on message age and backlog growth rate, not queue depth alone.

## 9. Checking External Dependencies and Quotas

Services can be constrained by partner APIs, payment providers, email gateways, identity providers, or shared platforms.

For each dependency, record:

- Quotas per second, minute, day, or tenant.
- Burst limits and how the vendor meters requests.
- Allowed concurrent connections or requests.
- Normal-condition latency and error rates.
- Timeouts, retries, backoff, and rate-limit error codes.
- How remaining quota or usage is observed.
- Options for batching, caching, degrading, or async processing.
- Quota increase support, approval lead time, and contact owners.

Never assume quotas can be raised instantly on demand. If a dependency cap sits below internal component capacity, that dependency dictates service-wide capacity. Factor retries into outbound call counts; retry storms burn through quotas rapidly.

## 10. Determining End-to-End Service Capacity

For a sequential flow where every request traverses mandatory components, end-to-end capacity is bounded by the component with the lowest sustainable capacity once normalized to the same unit of work. This is a baseline view; fan-out, parallelism, batching, caching, and branch ratios must be calculated separately.

Illustrative example:

| Component | Measured Capacity Under Target Conditions | Normalized to Order Creations/Second |
|---|---:|---:|
| 4 Order API replicas | 80 requests/second per replica | 320 |
| PostgreSQL | 500 queries/second; avg 2.5 queries/request | 200 |
| Order worker | 150 orders/second | 150 |
| Payment provider | 120 calls/second allocated to this flow | 120 |

Here, the payment provider has the lowest limit, so end-to-end capacity cannot exceed 120 orders/second if every order calls the provider once. If the organization reserves 25% headroom below that quota, operational targets cap this flow around 90 orders/second. This is an illustrative calculation; real assessments must include retries, batching, transactions skipping payment, shared quotas, and burst policies.

### Normalizing by Fan-Out and Branch Ratios

If one request calls a dependency multiple times, convert dependency capacity back to inbound requests. For instance, if each request averages 3 calls to Search API and Search API sustains 900 calls/second, the equivalent limit is ~300 inbound requests/second before accounting for other flows sharing Search API.

If only 40% of requests take a branch, scale that branch's capacity proportionally. Conversely, if one request generates multiple messages or queries, apply the corresponding multiplier.

### Do Not Sum Capacities of Sequential Steps

If an API handles 300 requests/second and the database handles 200 equivalent requests/second, the whole system cannot handle 500 requests/second. Mandatory serial steps are governed by the lowest step. For parallel branches, evaluate per-branch capacity and combined wait time.

### Distinguishing Nominal vs. Operational Capacity

Nominal capacity may be a configured cap or short benchmark figure. Operational capacity must satisfy:

- Expected load and work mix.
- Latency and error-rate SLOs.
- Sustained load, not just multi-second bursts.
- Headroom to absorb variance.
- Loss of a replica, node, or zone as required.
- Concurrent background tasks such as backups, compaction, reports, and rotation.

## 11. Headroom and Capacity Under Degradation

Headroom is spare capacity above expected or current load. Never run every component right at its ceiling if the system must absorb bursts, growth, or partial failures.

A simple formulation:

\[
\text{Headroom} = \text{Sustainable capacity} - \text{Expected peak load}
\]

This can be expressed as a percentage of sustainable capacity. State the denominator and measurement conditions clearly to avoid confusing "20% spare CPU" with "20% spare transaction capacity."

Evaluate at least these scenarios:

- Normal peak load.
- Bursts exceeding forecasts over a defined window.
- Loss of a replica or node.
- Loss of a zone or partial dependency.
- Rolling deployments where old and new versions coexist.
- Background tasks overlapping with peak hours.
- Cache cold start or cache outage.

For instance, if three replicas each sustain 100 requests/second, nominal total is 300. If the system must survive losing one replica while still serving a 180 requests/second peak, the remaining two replicas must handle at least that load while meeting SLOs. Never commit nominal three-replica totals for failover scenarios.

Determine headroom per component. An API may have spare CPU while the database has zero spare connections; cluster-wide CPU may look low while one queue partition runs hot. Cluster averages can hide localized constraints.

## 12. Scaling and Autoscaling

### Vertical Scaling

Increasing CPU, RAM, IOPS, or network capacity on a single instance. This can be straightforward and effective for hard-to-distribute workloads, though bounded by hardware ceilings, cost, and resize lead times. Larger instances can also become concentrated points of failure.

### Horizontal Scaling

Adding instances, pods, or workers to spread work. Works well for partitionable, stateless, or shared-state workloads. However, scaling out does not cure every bottleneck:

- Shared databases or dependencies can overload.
- Total connection pools grow with replica counts.
- Hot partitions or hot keys still bottleneck a single shard.
- Adding workers can force queue consumers to contend on the database.
- Startup and warm-up can create temporary load spikes.

### Autoscaling

Autoscalers typically trigger on CPU, memory, request rate, queue depth, or custom metrics. Pick signals reflecting the actual constraint:

- CPU works when CPU is the bottleneck.
- Queue age or lag suits asynchronous workers.
- Concurrent requests can suit servers running long requests.
- Custom metrics can capture business throughput or saturation.

Verify:

- Scale-up delay and startup time for new instances.
- Cooldown, stabilization windows, and scale-down behavior.
- Min/max replicas and infrastructure quotas.
- Cache warm-up, connection pools, and readiness.
- Impact on databases, brokers, and dependencies as replicas grow.
- Behavior when metrics are unavailable or telemetry lags.

Autoscaling cannot react instantly to every burst. Maintain sufficient baseline capacity for normal load alongside burst absorption, backpressure, or load shedding during scale-out lag.

## 13. Protecting the System Under Overload

A ready system knows how to safely reject or defer work when demand outstrips capacity. Continuing to accept every request lets queues and connections grow until the entire service collapses.

Common safeguards:

- **Admission control:** accept only work that can be processed or queued within limits.
- **Rate limiting:** cap request rates by client, tenant, route, or operation type.
- **Backpressure:** slow upstream callers or signal producers to throttle when downstream falls behind.
- **Load shedding:** intentionally reject low-priority features to preserve resources for core flows.
- **Bulkheads:** isolate pools or resource budgets between work classes so one branch cannot starve others.
- **Queue bounds:** cap backlog size or age and define overflow behavior.
- **Timeouts and cancellation:** free resources when results are no longer useful.
- **Graceful degradation:** disable or defer auxiliary features while preserving primary outcomes.

Never retry endlessly during overload. Retries require caps, backoff, jitter, and idempotency. If a caller's deadline has already passed, continuing to process wastes resources for zero value.

For financially or data-critical transactions, load shedding must preserve correctness. Rejecting requests before accepting a transaction is usually safer than accepting and dropping state mid-flight.

## 14. Measurement-Driven Bottleneck Discovery Workflow

A repeatable workflow:

1. **Select a journey:** identify the business flow and end outcome to measure.
2. **Describe the workload:** specify arrival rate, bursts, concurrency, payloads, fan-out, and read/write mix.
3. **Map dependencies:** list mandatory components, pools, queues, quotas, and limits.
4. **Set targets:** define required throughput, latency, error rates, queue age, and SLOs.
5. **Measure baseline:** run normal load, collecting per-component and end-to-end metrics.
6. **Ramp load under control:** raise arrival rate or concurrency gradually to pinpoint where latency/errors spike.
7. **Identify saturation:** cross-check CPU, memory, I/O, connection waits, queue lag, locks, and quotas.
8. **Test hypotheses:** change one variable under control—e.g., an index, pool size, or worker count—and re-measure.
9. **Test sustained load and partial failure:** hold load long enough, drop a target, or slow a dependency in a safe environment.
10. **Document capacity and limits:** record measurement conditions, bottlenecks, headroom, risks, and mitigations.

When testing, change only one primary variable group per iteration whenever possible. Changing replicas, pool sizes, and cache sizes simultaneously makes it hard to isolate what drove the result. Record app version, config, dataset, instance types, replica counts, cache state, and test timestamps.

## 15. Designing Capacity and Performance Tests

### Load Test

Simulates expected load over a window while measuring throughput, latency, error rates, and resource consumption. Scenarios should match realistic journey ratios and datasets.

### Stress Test

Pushes load past expectations to find limits and observe degradation behavior. Reveals when rejections start, queues climb, latency breaks SLOs, or instances restart.

### Spike Test

Creates sudden jumps to evaluate burst absorption, autoscaling, and queues. Measures scale-up delay and recovery time back to steady state.

### Soak Test

Sustains load over long durations to catch memory leaks, connection leaks, queue buildup, log growth, and performance decay.

### Failover/Capacity Test

Simulates partial capacity loss to confirm remaining components carry load—e.g., removing a replica, node, or zone per plan and observing SLOs.

### Measurement Quality Controls

- Use load generators with ample capacity so they never bottleneck results.
- Check network paths between generators and the system.
- Avoid warm-cache-only runs if production sees cold keys or large datasets.
- Use test datasets with realistic distributions and sizes.
- Separate test harness, client, or environment errors from system defects.
- Collect per-component metrics and request correlation traces.
- Repeat runs to understand variance rather than cherry-picking the best run.
- Enforce abort criteria if tests threaten shared environments.

## 16. Example: Finding Bottlenecks in the Order Flow

Suppose a team tests a service with an Order API, PostgreSQL, broker, workers, and a payment provider. The test target is sustaining 90 orders/second for 30 minutes with confirmation p95 under the service-owner-approved SLO and zero unbounded backlog growth.

Hypothetical findings:

| Component | Observation Under Rising Load | Assessment |
|---|---|---|
| Order API | 55% CPU, stable internal p95, low request queue | Not the primary constraint |
| PostgreSQL | Rising connection waits, high lock waits, sharp jump in p95 query latency | Signs of connection/transaction saturation |
| Broker | Stable message publishing, queue depth rises slightly then drains | Has headroom in this scenario |
| Worker | Active workers near max, processing time rises with payment latency | Impacted by dependency |
| Payment provider | Rising p95 latency and rate-limit responses appear | External limit to factor into capacity |

The team should not merely scale Order API replicas because API CPU is unsaturated and extra replicas would raise total PostgreSQL connections. Hypotheses to check include query plans, indexes, transaction durations, total pool sizes, and payment provider quotas.

Suppose isolated measurement shows PostgreSQL handles 500 queries/second on the target query mix, averaging 2.5 queries per order—roughly 200 orders/second equivalent capacity. The payment provider caps this account at 120 calls/second, workers handle 150 orders/second, and the API handles 320 orders/second. The theoretical flow ceiling is 120 orders/second before accounting for headroom and shared workloads.

If the organization sets an operational target of 90 orders/second to preserve margin below quota, the team must verify retries will not push calls past the cap, other flows do not over-consume shared quota, and workers maintain throughput. If the payment provider slows down, queue age alerts must fire before orders miss business deadlines; runbooks must explain holding pending state and reconciliation.

After optimizing queries and shortening transactions, re-test the entire journey. If the bottleneck shifts to the payment provider, update the capacity report with the new constraint and corresponding controls.

## 17. Observing Capacity in Production

Capacity tests are point-in-time snapshots. Production needs metrics to catch rising load, shrinking headroom, and shifting bottlenecks.

| Layer | Signals | Operational Questions |
|---|---|---|
| Journey | Completed throughput, p95/p99, error rate, rejection rate | Are users still able to complete tasks? |
| API | Request rate, active requests, queue wait, CPU throttling, memory | Is the API still handling incoming load? |
| Runtime | Thread pools, GC pauses, heap, restarts, rejected tasks | Is the runtime saturated or leaking? |
| Database | Query latency, connection wait, locks, IOPS, storage growth | Is the database constrained on queries, connections, or I/O? |
| Broker/worker | Arrival/completion rate, queue age, consumer lag, retries | Is asynchronous work accumulating? |
| Network | Bandwidth, retransmissions, connection errors, TLS handshakes | Are network links or connection limits causing slowdowns? |
| Dependencies | Latency, quota usage, 429/rate limits, timeouts | Do external dependencies still have sufficient capacity? |
| Autoscaling | Replica counts, pending pods, scale events, startup times | Is the system scaling fast enough on the right signals? |
| Capacity forecast | Peak trends, growth rate, remaining storage/quota | When do we need to expand or redesign? |

Dashboards should allow filtering by route, tenant, region, version, and work class where meaningful. Cluster-wide averages can mask a hot pod, an overloaded shard, or a tenant consuming most of the quota.

### Early Alerting

Design alerts to prompt action before SLOs are breached:

- Queue age or consumer lag exceeding thresholds for a sustained window.
- Continuously rising connection acquisition waits or pending pool counts.
- Rising CPU throttling, memory pressure, or OOM risk.
- Rising database lock waits, query latency, or storage I/O.
- Dependency quotas nearing limits or rate-limit responses appearing.
- Rejection and retry rates climbing together.
- Healthy target counts dropping and shrinking headroom below thresholds.
- Projected storage or quota exhaustion before the next provisioning cycle.

Every alert needs an owner, severity, threshold, window, runbook, and clear action. Avoid alerting solely on high CPU if high CPU is normal while throughput and SLOs hold; conversely, never ignore queue age just because CPU looks low.

## 18. Capacity Planning and Growth Forecasting

Capacity planning combines historical telemetry, product roadmaps, and growth assumptions to determine when additional capacity or architectural changes are required.

A forecast should state:

- Current baseline and observed peaks.
- Growth rates for users, requests, data, and background workloads.
- Seasonality, campaigns, special dates, or burst-prone events.
- Product changes increasing fan-out, payload sizes, or write ratios.
- Infrastructure, vendor, and storage quotas plus upgrade lead times.
- Lead time to procure/provision resources or approve quota increases.
- Target headroom and action-triggering thresholds.
- Forecast review date and owner.

Avoid mechanical linear extrapolation when usage shifts around thresholds, campaigns, or pricing models. Prepare multiple scenarios such as base, high growth, and surge; document assumptions for each.

For storage, estimate data growth rates, retention, index overhead, replicas, and backups. For quotas, include traffic from batches, retries, other environments, or multiple services sharing an account.

## 19. Documentation and Evidence Required for the ORR

The capacity and performance section of service documentation should cover:

| Document | Content to Demonstrate |
|---|---|
| Workload model | Arrival rates, bursts, concurrency, payloads, fan-out, and business mix |
| Dependency map | Mandatory components, quotas, pools, queues, and owners |
| Capacity baseline | Configuration, throughput, latency, error rates, and resources under test conditions |
| Bottleneck analysis | Bottlenecks, saturation evidence, and normalized end-to-end limits |
| Capacity targets | Agreed normal, peak, burst, and headroom targets |
| Test plans/results | Load, stress, spike, soak, failover tests, and stop conditions |
| Scaling policy | Vertical/horizontal scaling, autoscaling signals, min/max, and cooldowns |
| Overload policy | Rate limits, backpressure, queue bounds, load shedding, and degradation |
| Quota inventory | Dependency limits, utilization, owners, and quota-increase procedures |
| Observability | Dashboards, alerts, per-component and per-journey metrics |
| Capacity forecast | Growth, expansion timing, lead times, and assumptions |
| Runbooks | Handling saturation, queue backlogs, quota exhaustion, and capacity loss |
| Ownership | Service, platform, data, vendor teams, and on-call schedules |

Every test result must record app version, config, replica count, resource types, test data, duration, load generator tool, and execution date. Never state capacity as a number detached from its conditions.

## 20. Readiness Checklist

| Question | Acceptable Condition |
|---|---|
| Does the workload reflect real journeys? | Includes arrival rate, bursts, concurrency, payloads, and fan-out |
| Are dependencies and limits mapped? | Lists owners, pools, queues, quotas, and component capacities |
| Are throughput and latency measured properly? | Captures completion rate, p95/p99, queue wait, and end-to-end latency |
| Are current bottlenecks backed by evidence? | Saturation, wait, queue, or quota metrics pinpoint the limiting component |
| Is end-to-end capacity normalized? | Accounts for fan-out, branch ratios, retries, and shared dependencies |
| Is headroom sufficient for peaks and capacity loss? | Peak and relevant replica/node/zone-loss scenarios tested |
| Does autoscaling react in time? | Scale-up delay, warm-up, max replicas, and dependency impact measured |
| Is overload handled safely? | Admission control, backpressure, bounded queues, and load shedding exist |
| Are tests aligned with risk? | Load, stress, spike, soak, and failover evidence matches risk |
| Is saturation observable in production? | Dashboards, alerts, owners, and runbooks are in place |
| Does growth forecasting have an owner? | Assumptions, quotas, lead times, and review cadence documented |

If capacity holds only in short tests, queues grow continuously, dependencies sit at quota limits, or the system fails required partial-capacity-loss scenarios, this readiness area lacks sufficient evidence. Residual risks require an owner, mitigation plan, deadline, and authorized decision-maker.

## 21. Common Mistakes

**Watching only API CPU.** Bottlenecks often live in databases, queues, connection pools, or external dependencies. Monitor the entire work path.

**Using accepted requests as throughput.** An API returning success upon enqueue does not prove workers completed business processing. Measure completion rates and queue age.

**Measuring only averages.** Average latency or CPU hides p99 spikes, hot pods, or skewed partitions. Inspect percentiles and per-component distributions.

**Scaling replicas without accounting for connections.** Scaling the API can exhaust database connections. Sum pools across all replicas, workers, and background tasks.

**Adding workers when dependencies are saturated.** More workers pile pressure onto databases or vendors. Measure downstream limits before raising concurrency.

**Treating queues as extra capacity.** Queues only defer work. If arrival rate exceeds completion rate over time, backlogs and message age climb.

**Running only short load tests.** Short tests miss memory leaks, connection leaks, compaction, and queue accumulation. Include soak tests per risk.

**Skipping partial capacity-loss tests.** A system with enough capacity across all replicas can overload immediately after one node failure. Measure headroom under degraded scenarios.

**Trusting autoscaling to handle every burst.** Scale-up has lag and quotas. Maintain baselines, queue bounds, rate limits, and load shedding.

**Omitting retries from quotas.** Multi-layer retries multiply calls and fuel retry storms. Enforce deadlines, backoff, jitter, and idempotency.

**Reporting capacity without test conditions.** Numbers detached from workload, configuration, latency, and duration cannot guide planning or ORR decisions.

## 22. Completion Criteria for Bottleneck and Capacity Limit Assessment

This assessment step can be considered complete when:

- Workloads for critical journeys are described by arrival rate, bursts, concurrency, payloads, and fan-out.
- Processing paths and dependencies for each journey are mapped.
- Completed throughput, latency percentiles, queue waits, and concurrency are measured over the same scope.
- CPU, memory, I/O, network, pool, queue, database, and quota limits have been checked.
- Current bottlenecks have evidence and are normalized to end-to-end capacity.
- Capacity targets and headroom are defined for peak, burst, and required capacity-loss scenarios.
- Autoscaling, backpressure, rate limits, load shedding, and graceful degradation behave predictably.
- Risk-appropriate test results and measurement conditions are archived.
- Dashboards, alerts, runbooks, owners, and growth forecasts are established.
- Unresolved risks have mitigations, deadlines, and authorized risk acceptance.

Once the team can explain which component limits journey speed, under what conditions that limit was measured, how much headroom remains, and how the system responds past that limit, capacity assessment provides a solid foundation for production decisions in the ORR.
