# Steady-State, Ramp-Up, Spike, and Soak Testing

Database performance testing must simulate how the system is actually used: multiple users sending concurrent requests, realistic data distributions, interleaved read and write queries, connection reuse, and load varying over time. Running a few isolated SQL queries is not enough to conclude that a system can handle production load. Multiple load shapes must be tested to see how the system behaves under steady load, gradually increasing concurrency, sudden traffic surges, and continuous operation over many hours.

Within the scope of DATABASE_PERFORMANCE, testing must connect to load measurement, execution plans, statistics, and data access mechanisms. Each load type uncovers a different class of issues: steady-state reveals sustained capacity and typical latency; ramp-up identifies saturation points; spike testing validates burst absorption and recovery; soak testing detects resource leaks, backlogs, and degradation over time. Results must be compared against application SLOs while observing CPU, memory, I/O, caches, locks, connection pools, logs, and replication.

The goal is to measure sustainable load capacity while meeting latency, throughput, and correctness targets. This lesson covers designing workloads, choosing load-generation models, structuring each test type, collecting metrics across both application and database layers, diagnosing bottlenecks, and producing reproducible reports.

## 1. Objectives of Performance Testing

Performance testing answers concrete operational questions:

- How many transactions per second can the system process at the target latency?
- How do p95 and p99 change as concurrency rises?
- At what load level does throughput plateau or start declining?
- Which resource becomes the bottleneck first: CPU, RAM, storage, buffer cache, or lock contention?
- Does the connection pool supply enough connections without overloading the database?
- Can the system absorb bursts and return to normal state afterward?
- Over several hours of continuous execution, do latency, memory, connections, and queues creep upward?
- Does changing SQL, indexes, or configuration improve the overall workload or only a single query?

A valuable test requires a hypothesis, workload, dataset, pass thresholds, and a metric collection plan. Without pre-defined success criteria, it is easy to cherry-pick a flattering metric after the run and overlook other signs of degradation.

### 1.1. Distinguishing Performance, Load, and Capacity

- **Load:** the amount of work sent to the system over a period of time, such as requests/second, transactions/second, or concurrent users.
- **Latency:** the time required for a request to complete.
- **Throughput:** the number of requests or transactions completed per unit of time.
- **Concurrency:** the number of work items currently being processed or queued at the same moment.
- **Capacity:** the level of load the system can sustain while still meeting latency, error, and resource objectives.
- **Saturation:** the state where one or more resources approach their limit, causing queues and latency to rise sharply.

The number of requests sent does not necessarily equal the number of requests completed. When overloaded, requests may be rejected, time out, or queue up. Always measure both offered load and completed throughput.

### 1.2. Using Percentiles Instead of Only Averages

Average latency can hide a subset of very slow requests. For example, most requests finish in 40 ms while a small fraction is blocked for 2 seconds. The average may still look acceptable while users experience severe delays.

Common percentiles:

- p50: half of requests complete within this duration or faster.
- p95: 95% of requests complete within this duration or faster.
- p99: 99% of requests complete within this duration or faster.

For transactional systems, p95/p99 are usually more important than averages because they reflect tail latency. Track timeouts and incomplete requests as well; measuring latency only on successful requests produces artificially favorable numbers.

## 2. Four Core Load Shapes

| Test Type | Load Shape | Primary Question | Typical Issues Uncovered |
|---|---|---|---|
| Steady-state | Sustain a fixed load level for a defined duration | Does the system maintain SLOs at expected load? | Background resources, latency stability, locks, and pools |
| Ramp / Load | Increase concurrency or arrival rate in steps | Where is the saturation point? | CPU/I/O saturation, queue growth, throughput plateau |
| Spike | Rapid surge from baseline to peak, then drop back | How does the system react and recover after a burst? | Connection storms, cache misses, autoscaling delay, timeouts |
| Soak / Endurance | Sustain representative load for many hours | Does performance degrade over time? | Leaks, memory growth, backlogs, logs, and cleanup issues |

Additional test types such as stress, capacity, and scalability tests combine with these four shapes. Stress tests intentionally exceed limits to observe degradation and recovery behavior; capacity tests find the maximum load that meets SLOs; scalability tests measure how capacity changes when adding CPU, RAM, replicas, or nodes.

## 3. Designing a Representative Workload

Before selecting a tool, describe the workload the database actually receives. A workload consisting solely of primary-key SELECTs does not represent a system with INSERTs, UPDATEs, joins, reports, and multi-step transactions.

### 3.1. Defining the Transaction Mix

An illustrative workload example:

| Operation Type | Assumed Weight | Characteristics |
|---|---:|---|
| Read detail by ID | 45% | Point lookup, requires low latency |
| Search by tenant and time | 20% | Filtering, range scan, and pagination |
| Create order | 15% | Multi-table INSERT and FK/UNIQUE checks |
| Update status | 15% | UPDATE, row lock, and logging |
| Small summary report | 5% | GROUP BY, aggregation, and scanning many rows |

These weights are only examples. Derive real weights from APM, query statistics, sanitized logs, or business models. Do not invent arbitrary weights and treat them as production workload.

### 3.2. Open and Closed Workload Models

There are two common ways to generate load:

- **Closed workload model:** fixes the number of virtual users or workers. Each worker sends a request, waits for completion, and only then sends the next request. When the system slows down, request generation rate drops automatically.
- **Open workload model:** fixes or controls the request arrival rate over time—e.g., 200 requests/second regardless of whether previous requests have finished. When the system slows down, queued requests can grow.

The closed model fits simulating users who wait for a response before taking their next action. The open model fits testing a system receiving an arrival rate independent of processing time.

If only a closed model is used, an overloaded system reduces offered load because each virtual user waits for responses. This can mask the system's inability to keep up with the request rate upstream clients actually continue sending. Under-measuring latency because the generator stops issuing enough requests while the system slows down is commonly called coordinated omission.

Neither model is universally right. Choose based on real client and upstream behavior, and state the model clearly in reports.

### 3.3. Test Data

Data size and distribution directly affect execution plans, selectivity, caching, and I/O. Prepare data with:

- Row counts close to target scale.
- Key and popular-value distributions similar to production.
- Data skew, large/small tenants, and hot keys.
- Appropriate NULL rates, valid duplicates, statuses, and historical data.
- Realistic row widths, JSON/BLOB, or large columns.
- Realistic ratio of recent data to historical data.
- Realistic FK relationships and join fan-outs.

A test table with only a few thousand rows can cause the optimizer to choose different plans than a table with tens of millions of rows. A uniformly distributed dataset also fails to represent a system where one tenant holds 60% of the data.

### 3.4. Avoiding Data Distortion During Tests

If every test run continuously inserts new orders, tables and indexes grow while the test executes. Subsequent rounds will no longer operate on the same dataset as the first round. Use fixed seed data, controlled resets, or separate data batches per run.

For write workloads, determine:

- Is data rolled back after the test?
- Do test rows and index entries need cleanup?
- Can sequences/identities increment continuously?
- Are triggers, CDC, replication, and auditing active as in production?
- Can data collide between concurrent workers?

Never use unprotected personal or production data in test environments. When production-like data is required, use masking or synthetic data with matching distributions.

## 4. Steady-State Testing

A steady-state test maintains a chosen load level after a warm-up phase. The goal is to confirm the system operates stably under expected conditions.

### 4.1. Structure of a Test Run

A steady-state run typically includes:

1. **Pre-check:** verify database, application, schema, indexes, and monitoring are ready.
2. **Warm-up:** run light load to populate connection pools, caches, and required plans.
3. **Short ramp-up:** climb to target load, avoiding overly abrupt jumps.
4. **Steady window:** hold constant offered load/concurrency long enough for metrics to stabilize.
5. **Cool-down:** reduce load and observe queues, transactions, and I/O returning to normal.
6. **Review:** compare metrics against baseline and SLO thresholds.

Exclude warm-up duration from the steady-state window when measuring steady state. If the goal is to measure behavior immediately after a cold start, run a separate test dedicated to cold-cache behavior.

### 4.2. Choosing Duration

The duration must be sufficient to:

- Observe multiple cycles of the workload.
- Cover all critical queries and transaction types.
- Avoid drawing conclusions from a brief burst.
- Collect enough samples for p95/p99 statistics.

A 10-minute test may suit quick iterations; release validation may require 30–60 minutes or longer depending on the workload. Do not use a single fixed duration for every system.

### 4.3. Pass Criteria

Examples:

- Offered load meets target and completed throughput does not drift downward.
- p95/p99 stay within SLO.
- Error/timeout rates remain below thresholds.
- CPU, memory, IOPS, and storage latency retain headroom.
- No continuously rising lock waits, deadlocks, or pool pending counts.
- No uncontrolled growth in replication lag or logs.

A system may meet p95 for a few minutes yet still be unsustainable if CPU stays pinned at 100%, storage queues grow, or the connection pool has zero headroom. Evaluate both latency and saturation levels.

## 5. Ramp-Up Testing

A ramp/load test incrementally raises concurrency or arrival rate in steps to map the relationship among load, throughput, latency, and resource usage.

### 5.1. Designing Load Steps

Example:

| Phase | Illustrative Offered Load | Hold Duration | Objective |
|---|---:|---:|---|
| A | 50 requests/s | 10 minutes | Baseline under load |
| B | 100 requests/s | 10 minutes | Check linear scaling |
| C | 150 requests/s | 10 minutes | Observe latency and resources |
| D | 200 requests/s | 10 minutes | Detect saturation signs |
| E | 250 requests/s | 5 minutes | Identify beyond-SLO zone if safe |

These numbers are illustrative. In practice, pick step increments based on normal load, expected peak, and safety limits.

### 5.2. Identifying the Saturation Point

At low load, raising offered load usually increases throughput nearly proportionally. When a resource reaches its limit:

- Throughput plateaus or drops.
- Latency climbs rapidly, especially p95/p99.
- Queue depth and pending requests rise.
- CPU, I/O, memory, or worker utilization reaches high levels.
- Errors, timeouts, and retries increase.

Saturation does not necessarily coincide with 100% CPU. Storage IOPS, log flushes, lock contention, connection pools, or worker limits may bottleneck first.

### 5.3. Reading Throughput and Latency Curves

Plot two curves against offered load:

- Completed throughput per second.
- p95 or p99 latency.

In the serviceable range, throughput climbs and latency grows gradually. Near saturation, latency often spikes while throughput barely increases. Pushing load further causes queues to grow exponentially and requests to time out.

Do not define capacity as the highest load ever reached. Define capacity as the load that sustains SLOs while leaving headroom for bursts, batches, failovers, and data skew.

### 5.4. Scalability Testing

Re-run ramp tests after:

- Adding CPU or RAM.
- Increasing IOPS or changing storage tiers.
- Adjusting pool size.
- Adding read replicas.
- Optimizing indexes or SQL.
- Offloading reports to a warehouse.

Compare before/after capacity under identical conditions. If doubling resources yields only a 10% throughput gain, the bottleneck likely lies in locks, serialized sections, network, logging, or an unscaled component.

## 6. Spike Testing

A spike test simulates traffic surging rapidly from baseline to peak, holding briefly, and dropping back down.

### 6.1. Real-World Scenarios

- Flash sales or ticket openings.
- Batch sync jobs starting simultaneously.
- Many clients retrying after a network blip.
- Users logging in en masse at the start of business hours.
- Caches expiring simultaneously.
- A node failover shifting traffic onto remaining nodes.

### 6.2. What to Observe

- Does the pool open too many connections in a short burst?
- Can the database handle a sudden jump in sessions?
- Do cache misses and physical reads spike sharply?
- Does autoscaling react fast enough, or only finish after the burst passes?
- Are queues bounded and are excess requests shed gracefully?
- Do retries amplify load and trigger a retry storm?
- Once the spike ends, do queues and latency return to baseline?

### 6.3. Designing a Spike

An illustrative scenario:

1. Sustain 40 requests/s for 10 minutes.
2. Jump to 300 requests/s over 30 seconds.
3. Hold 300 requests/s for 2 minutes.
4. Drop back to 40 requests/s.
5. Monitor for 10 more minutes to measure recovery time.

Load levels must be grounded in expected peaks or approved test limits. Never jump to an arbitrary load that could destabilize a shared environment.

### 6.4. Recovery Is as Important as Surviving the Spike

A system may survive a spike yet take 20 minutes to drain its backlog. If the SLO requires recovery within 2 minutes, the test still fails.

Measure:

- Time from offered-load drop until pending queues normalize.
- Time until p95/p99 return within SLO.
- Time for replication lag and storage queues to clear.
- Number of failed or retried requests.
- Whether connections or transactions remain stuck open after the spike.

## 7. Soak (Endurance) Testing

A soak test sustains representative load for many hours or days depending on goals. It uncovers issues that rarely surface in short runs.

### 7.1. Commonly Detected Issues

- Connection leaks or unclosed statements/result sets.
- Gradually growing application memory or increasingly frequent garbage collection.
- Long-running transactions and idle-in-transaction sessions.
- Steadily growing queues, retries, or backlogs.
- Expanding temp files, temp tablespaces, or tempdb.
- WAL/redo/binlog, checkpoints, or replication lag falling behind.
- Cache churn as the working set shifts.
- Maintenance jobs, vacuuming, purging, or cleanup failing to finish.
- Index/table growth altering data distributions.
- Scheduled tasks or batches colliding with transactional traffic.

Not every size increase during a soak test is a leak. Test data naturally grows from INSERTs. Distinguish expected growth from unreleased resources or unprocessed backlogs.

### 7.2. Designing a Soak Test

1. Choose load close to expected operating levels, not necessarily peak.
2. Maintain realistic read/write ratios and data distributions.
3. Include periodic tasks such as batches, checkpoints, backups, or materialized view refreshes if they occur in normal operations.
4. Track metrics as time series rather than single full-day averages.
5. Record memory, connections, transaction age, queues, logs, temp space, and replication.
6. Inspect the system after the test ends to confirm resources return to normal.

### 7.3. Reading Trends Over Time

A metric oscillating around a stable band is usually less concerning than one climbing steadily. For example:

- Active connections rising with traffic and dropping after peak hours: likely normal.
- Active connections climbing steadily under constant offered load: possible leak or lengthening usage time.
- Replication lag rising and clearing after a batch: evaluate catch-up capacity.
- WAL/redo growing with write rate and being archived/truncated on schedule: likely normal.
- Temp usage rising and not dropping after queries finish: inspect temp spills, sessions, or cleanup.

Soak tests need baselines at the start, middle, and end; correlate trends with events occurring at those timestamps.

## 8. Test Type Selection Matrix

| Objective | Suitable Test | Key Outputs |
|---|---|---|
| Validate release at normal load | Steady-state | p95/p99, throughput, errors, resources |
| Find maximum load meeting SLO | Ramp/load and capacity | Capacity curve, saturation point, headroom |
| Validate flash sales or bursts | Spike | Peak latency, queues, timeouts, recovery time |
| Detect leaks and long-term degradation | Soak/endurance | Memory, connection, log, and backlog trends |
| Measure impact of added resources | Before/after ramp | Capacity gain and cost trade-off |
| Check cold cache after restart | Dedicated cold-start test | Physical reads, warm-up time, p95/p99 |
| Check concurrent OLTP and reporting | Mixed-workload test | OLTP SLOs, report runtime, I/O, and contention |

A release plan typically combines steady-state and a brief spike. Capacity planning requires ramp tests. Soak tests fit systems with long-lived sessions, connection pools, and scheduled batches.

## 9. Metrics to Collect

### 9.1. At the Application and Load Generator Layers

- Offered request rate and completed throughput.
- p50, p95, p99 latency.
- Error rate, timeouts, retries, and aborted requests.
- Virtual users, concurrency, and queue depth.
- Pool active/idle/pending counts, acquire latency, and usage duration.
- Serialization, network, and non-database processing time.
- Load generator resources: CPU, RAM, network, and open sockets.

The load generator itself can become a bottleneck. If the generator runs out of CPU or cannot issue enough requests, results will understate database capability.

### 9.2. At the Database Layer

- CPU and CPU time by query/workload.
- Memory, buffer pool/cache hit ratio, and evictions.
- Logical reads, physical reads, and rows scanned.
- IOPS, read/write throughput, storage latency, and queue depth.
- WAL/redo/binlog volume, log flush latency, and checkpoints.
- Lock waits, deadlocks, latch waits, and transaction age.
- Session counts, active queries, idle sessions, and idle-in-transaction sessions.
- Sort/hash spills, tempdb, or temporary tablespace usage.
- Replication lag and apply throughput.
- Query plans, estimated rows, actual rows, and plan regressions.

### 9.3. Time Synchronization and Tagging

Synchronize clocks across the load generator, application, database, and monitoring stack. If timestamps drift, determining which metric spiked first becomes very hard.

Tag every test run with:

- Test ID and load shape.
- Application and schema versions.
- Database engine/version and configuration.
- Dataset version or seed.
- Target load level and replica count.
- Start timestamps of warm-up, steady window, spike, and cool-down.

Never include sensitive data or authentication tokens in tags and logs.

## 10. Bottleneck Analysis from Metrics

### 10.1. CPU Saturation

Symptoms:

- Database CPU climbs high and stays pinned.
- Throughput stops scaling with offered load.
- Latency rises alongside CPU utilization.
- High-CPU queries, excessive row scans, or expensive expressions/joins.

Investigation paths:

- Execution plans and actual row counts.
- Indexes, predicates, and selectivity.
- Repeated queries or N+1 patterns.
- Aggregations, sorts, hashes, and parallelism.
- Concurrent reporting workloads.

### 10.2. I/O Saturation

Symptoms:

- Storage latency, queue depth, or IOPS climbs.
- Physical reads/writes increase.
- Queries show read waits or log flush waits.
- CPU may still be moderate while throughput drops.

Investigation paths:

- Full scans and large range scans.
- Indexes or working set exceeding cache.
- Temp spills.
- Concurrent checkpoints, backups, and batches.
- Log volume and log device latency.

### 10.3. Lock Contention

Symptoms:

- Lock waits and deadlocks increase.
- Transaction durations lengthen.
- Multiple sessions wait behind the same blocker.
- Throughput drops even though CPU is not saturated.

Investigation paths:

- Long transactions or idle-in-transaction sessions.
- Inconsistent lock acquisition ordering.
- Hot rows/hot keys.
- Missing indexes widening scan/lock ranges.
- Isolation levels and read/write patterns.

### 10.4. Connection Pool or Worker Limits

Symptoms:

- Active connections near max, pending rising, and high acquire latency.
- High database session counts or many idle sessions.
- Query durations look normal, yet requests wait before SQL even starts.

Investigation paths:

- Connection leaks and usage duration.
- Total pool size across all replicas.
- Thread pools and queue limits.
- Transactions holding connections while calling external services.
- Database worker/session limits.

### 10.5. Memory Pressure and Spills

Symptoms:

- Sort/hash spills increase.
- Temp I/O rises.
- Memory grants wait or get downgraded.
- Cache evictions and physical reads increase.

Investigation paths:

- Working set size.
- Cardinality estimates and execution plans.
- Number of concurrent analytical queries.
- Memory grants/`work_mem` and number of sort/hash operators.
- Buffer pool sizing and memory reserved for the OS.

## 11. Verifying Correctness Under High Load

Performance testing does not measure speed alone. If the application returns fast responses while writing corrupt data, the test fails.

For write workloads, verify:

- Total succeeded transactions match successful responses.
- No duplicates outside business rules.
- Balances, inventory, or statuses never violate invariants.
- Foreign key and unique constraints remain enforced.
- Retries produce no duplicate side effects.
- Rollbacks and timeouts leave no half-finished transactions.
- Post-test data reconciles by ID or checksum.

Use identifiable test data, idempotency keys, and post-condition checks. Do not rely solely on HTTP 200 status codes or issued request counts.

## 12. Example Test Script with k6

k6 can generate HTTP load while the database is observed via separate instrumentation. The example below uses an arrival-rate model to sustain incoming request rates across stages:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    database_workload: {
      executor: 'ramping-arrival-rate',
      startRate: 40,
      timeUnit: '1s',
      preAllocatedVUs: 80,
      maxVUs: 300,
      stages: [
        { target: 40, duration: '5m' },
        { target: 40, duration: '10m' },
        { target: 80, duration: '5m' },
        { target: 80, duration: '10m' },
        { target: 0, duration: '2m' }
      ]
    }
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800']
  }
};

export default function () {
  const id = (__VU % 10000) + 1;
  const response = http.get(__ENV.BASE_URL + '/orders/' + id);

  check(response, {
    'request succeeded': (r) => r.status >= 200 && r.status < 300
  });
}
~~~

This is a template to customize for your test environment's endpoints, data, and authentication. Two stages holding 40 requests/second create steady load after ramp-up; the 80 requests/second stage increases load; the final stage ramps down. To test a spike, replace stages with a very rapid jump and a short hold. To run a soak test, hold a representative arrival rate for many hours.

With the arrival-rate model, if the load generator lacks enough VUs to hit the target rate, k6 may fail to achieve the offered rate. Monitor dropped iterations and generator resources. Script thresholds are illustrative only; real SLOs must be agreed upon and applied per endpoint and workload.

### 12.1. Direct Database Testing

Tools like `pgbench`, `sysbench`, or engine-specific benchmarks test the database below the HTTP layer. They help isolate SQL, storage, or engine effects, though default benchmark workloads may differ from the real application.

Use two layers:

- Database benchmarks to measure a controlled set of operations or queries.
- Application-level load tests to measure the full path including pooling, transactions, serialization, and network.

Do not compare results between two tools if datasets, transaction mixes, concurrency, cache states, and throughput definitions differ.

## 13. Executing a Testing Campaign

1. **Set objectives:** define the questions to answer and SLOs to verify.
2. **Choose load shapes:** steady-state, ramp, spike, soak, or a combination.
3. **Define the workload:** read/write ratio, transactions, queries, arrival rate, and concurrency.
4. **Prepare data:** scale, distribution, skew, tenants, hot keys, and historical records.
5. **Prepare environment:** target-equivalent configuration, resource limits, and capable load generators.
6. **Set up observability:** dashboards, tracing, database statistics, logs, and clock sync.
7. **Run baseline:** measure before changes or at low load.
8. **Execute scripted tests:** record warm-up, ramp, hold, spike, soak, and cool-down phases.
9. **Verify correctness:** reconcile written data, errors, and rollbacks.
10. **Analyze bottlenecks:** correlate latency with CPU, I/O, memory, locks, pools, and execution plans.
11. **Test one controlled change:** index, SQL, pool, resource limit, or architecture change.
12. **Re-run under identical conditions:** preserve dataset, workload, configuration, and measurement methods.
13. **Evaluate trade-offs:** throughput, p95/p99, error rate, resources, and cost.
14. **Archive results:** reports, charts, query plans, configurations, and recommendations.

Change only one primary factor per comparison cycle if you want to isolate what drove an improvement. Changing indexes, pool size, RAM, and queries simultaneously makes attribution impossible.

## 14. Stop Criteria and Test Safety

Every campaign needs explicit stop conditions:

- Error rate or timeouts exceed allowed thresholds.
- p99 breaches limits continuously over a sustained interval.
- CPU, I/O latency, storage queues, or memory pressure exceed safety guardrails.
- Connection pool or database sessions hit limits.
- Replication lag, log backlog, or transaction age grows uncontrollably.
- Load generator or shared environment experiences adverse impact.
- Correctness checks detect corrupted data.

Large load tests should run in dedicated environments or approved windows with guardrails and an accountable owner. If running canary-style tests in production, use small controlled loads with a kill switch and live monitoring. Never trigger unbounded spikes or stress tests on shared systems without protection plans.

After stopping, verify:

- Generators have stopped sending requests.
- In-flight requests and jobs have drained or been canceled.
- No unexpected open transactions remain.
- Connection pools and sessions have normalized.
- Queues and replication backlogs have subsided.
- Test data is cleaned up according to plan.

## 15. Reporting Results

A test report should document:

| Section | Details to Record |
|---|---|
| Objectives | SLOs and test questions |
| Environment | Engine/version, CPU, RAM, storage, network, replicas |
| Application | Version, pool, thread/concurrency settings, timeouts |
| Data | Size, distribution, seed, or snapshot |
| Workload | Operation shares, query mix, arrival rate, and concurrency |
| Load shape | Warm-up, steady, ramp, spike, soak, and durations |
| Results | Offered load, throughput, p50/p95/p99, errors, and timeouts |
| Database | CPU, memory, I/O, cache, locks, logs, temp, and replication |
| Execution plans | Key plans, estimated/actual rows, and plan changes |
| Conclusions | SLO pass/fail, bottlenecks, and safe capacity |
| Limitations | Environment, data, or tooling differences from production |
| Actions | Recommended changes, owners, and follow-up verification runs |

Do not save only dashboard screenshots. Preserve raw data or queryable metric time series, test scripts, parameters, query fingerprints, and execution plans so runs remain reproducible.

## 16. Common Mistakes

- **Running only a single short test:** insufficient samples to evaluate p95/p99 and steady state.
- **Using too small a dataset:** optimizer chooses plans and exhibits cache behavior unlike production.
- **Using only closed workloads:** offered load drops automatically when the server slows, masking overload.
- **Reporting only successful requests:** ignores timeouts and dropped iterations.
- **Not monitoring the load generator:** the generator itself may be the bottleneck.
- **Ramping concurrency too quickly:** prevents identifying the exact load point where degradation starts.
- **Skipping plateau holds:** makes it hard to separate transient bursts from steady-state behavior.
- **Ignoring post-spike recovery:** the system may survive the peak yet fail to drain the backlog in time.
- **Inspecting only overall averages in soak tests:** hides upward trends in memory, connections, or backlogs.
- **Skipping correctness verification:** high throughput with corrupted writes gets falsely marked as success.
- **Changing multiple configurations at once:** makes it impossible to know what caused improvements.
- **Using a fixed CPU threshold as the sole criterion:** overlooks I/O, locks, memory, and tail latency.
- **Not controlling cache state:** comparing a cold-cache run against a warm-cache run yields false conclusions.
- **Omitting versions and datasets:** results cannot be reproduced.
- **Lacking stop criteria:** tests risk disrupting shared environments.

## 17. Load Testing Checklist

- [ ] SLOs and measurement targets defined for transactions, reports, and database.
- [ ] Steady-state, ramp, spike, and soak chosen based on target questions.
- [ ] Open/closed workload model selected and rationale documented.
- [ ] Read/write ratios, transactions, and query mix realistically modeled.
- [ ] Dataset has appropriate scale, distribution, skew, and hot keys.
- [ ] Load generator has enough CPU, RAM, network, and VUs to drive target load.
- [ ] Warm-up included and cold-cache vs. warm-cache tests kept distinct.
- [ ] Offered load, completed throughput, p50/p95/p99, and error rates measured.
- [ ] CPU, memory, I/O, cache, locks, pools, logs, and replication collected.
- [ ] Time-synchronized dashboards/traces and test-run tags configured.
- [ ] Ramp test has sufficient step granularity and hold time to detect saturation.
- [ ] Spike test measures both peak behavior and recovery time.
- [ ] Soak test tracks resource and backlog trends over extended duration.
- [ ] Write correctness and retry/rollback behavior verified.
- [ ] Stop thresholds and post-test cleanup procedures defined.
- [ ] Before/after comparisons run under equivalent conditions.
- [ ] Report includes execution plans, metrics, limitations, and next actions.

Steady-state, ramp-up, spike, and soak testing complement one another. Steady-state validates SLOs at expected load; ramp testing locates saturation points and headroom; spike testing checks burst response and recovery time; soak testing uncovers cumulative degradation. When combined with representative workloads, realistic data, and telemetry across both application and database layers, results clearly reveal how much load the system can sustain and where improvements are needed across resources, SQL, indexes, transactions, or connection coordination.
