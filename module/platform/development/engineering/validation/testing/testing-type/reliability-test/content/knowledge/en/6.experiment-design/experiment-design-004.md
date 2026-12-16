# Selecting Representative Workloads, Data, and Environmental Conditions

Reliability test results are only valid when the test workload, data, and environment closely reflect how the system is used and operated. A test that runs smoothly with a small number of requests, clean data, and a simulated dependency that always responds quickly does not prove the service will stay stable during peak hours, after months of data growth, or when a network zone degrades. Conversely, if the test load is too far from reality or the environment has non-equivalent configuration, observed failures may not represent production risks.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLI/SLO targets, soak testing, fault injection, failover, and post-incident recovery. Its goal is to establish a rationale for choosing workloads, data, and environmental conditions; document assumptions; and assess whether a test is representative enough to support reliability conclusions.

## 1. Representativeness in Reliability Testing

A test is representative when the factors that materially influence system behavior are simulated or controlled at a level suited to the test objective. You do not necessarily have to replicate all of production. You must identify which factors affect the question under test and ensure they are not omitted.

Three groups of factors to examine:

- **Workload:** who or what generates requests, which operations are performed, frequency, concurrency, ramp timing, and duration.
- **Data:** size, record count, distribution, diversity, hot/cold skew, relationships between records, growth rate, and consistency state.
- **Environmental conditions:** topology, versions, configuration, resource limits, network, dependencies, redundancy mechanisms, observability data, and background processes.

Representativeness is always tied to the objective. If testing a read API's capacity, key distribution and cache hit ratio may matter more than write flows. If testing database recovery, data volume, transaction log size, index complexity, and I/O speed can dictate restore time. If testing zonal failover, network topology, DNS, replica lag, and available capacity in remaining zones are key conditions.

No single workload or environment represents every scenario. A credible test suite typically includes normal baselines, peak load, sustained load, spike load, and risk-selected failure scenarios.

## 2. Starting from Questions and Measurement Objectives

Before selecting data or load tools, write down the specific question the test must answer. For example:

- Under normal workload for 8 hours, do p95 latency and error rate remain within SLO?
- When traffic doubles for 10 minutes, do queues grow unbounded or exhaust connection pools?
- When the payment dependency slows down, does the order-creation flow time out and retry within limits?
- When one zone loses connectivity, do remaining replicas have enough capacity to absorb shifted traffic?
- When restoring a dataset near production scale, do actual RTO/RPO meet targets?

Each question should link to one or more SLIs, such as:

| Property | Measurable SLI | Example Criterion |
|---|---|---|
| Business success | Ratio of transactions completing accurately | No duplicate orders created; no confirmed transactions lost |
| Availability | Ratio of valid requests completed | Meets defined threshold within the measurement window |
| Latency | p50, p95, p99, or percentage of requests under threshold | Does not exceed threshold under target workload |
| Resource stability | CPU, memory, pools, file descriptors, disk | No continuous climb or unexpected limit exhaustion |
| Asynchronous processing | Queue depth, consumer lag, message age | Queues do not grow indefinitely and drain after load drops |
| Recovery | Actual RTO, actual RPO | Within approved targets |

An SLI must define its formula, data source, filters, units, measurement window, and exception handling. For instance, success ratio must include timeouts and overload rejections in the denominator when users sent valid requests. Excluding slow or failed requests from the denominator produces artificially optimistic results.

## 3. Selecting a Representative Workload

Workload describes how load enters the system and how the system is used. Never pick just a single requests/second number. Describe the operation mix, timing distribution, concurrency, retry behavior, duration, and differences across users or tenants.

### 3.1. Defining the Operation Mix

List primary business flows and their relative weights. For an e-commerce platform, a workload might include:

- Catalog browsing and product search.
- Viewing product details and pricing.
- Login, token refresh, and authorization checks.
- Adding items to cart and updating cart.
- Creating orders, reserving inventory, and processing payment.
- Tracking order status and receiving notifications.
- Background jobs such as reconciliation, search indexing, sending emails, and reporting.

An example hypothetical profile might consist of 65% catalog/search reads, 20% detail views, 10% cart operations, and 5% order creation. These ratios are illustrative only; real workloads must come from logs, metrics, product analytics, or validated forecasts.

Request share does not always equal processing load share. One search request may consume far more CPU and I/O than many cache-read requests. One order-creation transaction may trigger multiple internal calls and asynchronous messages. Thus, beyond request ratios, observe resource cost and downstream operations generated per business flow.

### 3.2. Defining Arrival Rates and Concurrency

Two workloads with identical average throughput can trigger different behaviors if requests arrive differently. Distinguish:

- **Open workload:** requests are issued according to a predetermined schedule or arrival rate, independent of whether previous requests have completed. Suitable for simulating independent user traffic and observing queues when the system slows down.
- **Closed workload:** a fixed number of clients/virtual users send the next request after the previous one completes, optionally with think time. When the system slows down, the issued request rate drops automatically. Suitable for modeling a user population with a bounded number of concurrent sessions.

If a closed workload is used to simulate traffic with an independent arrival rate, the tool will throttle itself when the system slows down and mask overload. If an open workload is used without rate caps or backlog monitoring, the load generator itself can destabilize the test environment. Choose the model based on actual behavior and the question under test.

Describe workloads using quantities such as:

- Requests/transactions per second (RPS/TPS) per operation type.
- Concurrent session counts and think times between operations.
- Inter-arrival time distributions, not just averages.
- Payload sizes, batch element counts, and cache hit/miss ratios.
- Retry, timeout, cancellation, and duplicate request rates.
- Ratio of synchronous vs. asynchronous tasks and background processing times.

### 3.3. Simulating Cycles and Load Fluctuations

Real traffic varies by hour, day, campaign, or event. Workloads may include:

| Profile | Objective | How to Simulate |
|---|---|---|
| Baseline | Establish normal behavior | Hold steady load at a representative level |
| Peak | Test peak hours | Ramp to expected high load and sustain long enough |
| Spike | Test response to sudden load surge | Jump rapidly from baseline to peak and drop back |
| Ramp | Identify saturation threshold | Increase load in steps with observation intervals |
| Soak/endurance | Detect cumulative degradation | Hold steady or cyclically varying load over a long period |
| Recovery | Test post-overload recovery | Drop load back to baseline and watch queues, latency, resources |
| Failover load | Test capacity when losing a replica/zone | Sustain target workload while a failure domain is removed |

Do not substitute a brief load spike for a long-running test. Spike tests expose reactions to rapid changes; soak tests expose resource leaks, queue accumulation, or gradual degradation. Both answer different questions.

### 3.4. Incorporating User and Tenant Behavior

Users can execute sequential flows, abandon mid-journey, resubmit requests, or open multiple sessions. Tenants also vary in scale and usage patterns. A workload with one client hitting one endpoint repeatedly may miss resource contention and cross-tenant interference.

Consider:

- Frequent vs. infrequent user cohorts.
- Small tenants, large tenants, and bursty tenants.
- Proportions of new users, existing logged-in sessions, and tokens needing refresh.
- Think times, wait times, cancellations, and retries.
- Background tasks running concurrently with interactive requests.
- Evenly distributed load vs. hot keys, popular products, or heavy customers.

If the goal is to test noisy neighbor effects, intentionally create skewed load for one tenant while maintaining background load on others. Observe whether quotas, rate limits, and bulkheads protect the remaining flows.

## 4. Selecting Representative Data

Data influences execution paths, caches, indexes, locks, storage volume, and recovery time. A dataset that is too small or too clean can produce overly optimistic results.

### 4.1. Record Volume and Size

Choose data scale suited to the test question:

- Record counts and total table/collection storage size.
- Individual record size and small/large payload distribution.
- Number of indexes, partitions, shards, and inter-table relationships.
- Ratio of active data to long-term archived data.
- Volume of logs, snapshots, backups, and transaction logs.

When testing restore time, use a dataset close enough to the scale needing protection. Restoring a database of a few hundred MB does not prove a multi-TB database can recover within RTO. If full production data cannot be used, generate synthetic data with equivalent size, structure, indexes, and key I/O characteristics, and document the differences.

### 4.2. Data Distribution and Skew

Total record count alone is not enough. Key distribution, skew, cardinality, null rates, string lengths, relationship counts, and duplication rates can significantly alter query costs.

For example, if a few products account for most reads, caches may achieve high hit rates. If test data is uniformly distributed while production has a few hot keys, tests will miss hotspots. For multi-tenant systems, test data should reflect scale and usage disparities across tenants.

Characteristics to describe:

- Access frequency distribution by key or tenant.
- Ratio of new/old records and hot/cold data.
- Payload size skew and item counts per transaction.
- Proportions of missing fields, nulls, duplicates, or valid edge-case states.
- Distribution of one-to-many relationships and related record counts.
- Data distribution across partitions, shards, or regions.

### 4.3. Data State and Lifecycle

Certain bugs emerge only in specific data states. For instance, transactions awaiting payment, orders confirmed without emitted messages, messages received but uncommitted, or records undergoing concurrent updates.

Prepare the states required by the scenario:

- Newly created, in-update, completed, and archived records.
- Open transactions or mid-flight multi-step workflows.
- Unacknowledged, acknowledged, or retrying messages.
- Data with referential relationships requiring integrity preservation.
- Records with older versions or legacy schemas requiring compatibility.
- Replicas with lag or data awaiting synchronization.

For consistency and failover tests, generate unique transaction markers and store expected records in an independent reference source. After the test, reconcile confirmed records, incomplete records, messages, and states across services to detect losses, duplicates, or ordering errors.

### 4.4. Historical Data and Growth

A system may perform well on fresh data yet degrade as tables grow, indexes bloat, or log histories lengthen. Soak and maintenance tests should reflect data age, delete/update ratios, growth rates, vacuum/compaction, log rotation, and archiving jobs.

For backup/restore testing, account for data size, transaction log generation rate, compression, encryption, file counts, and transfer speeds. A small backup with few indexes or no historical data can yield a much shorter restore time than what actually needs protection.

### 4.5. Protecting Sensitive Data

Do not copy personal data or production secrets into test environments without justification and proper safeguards. Synthetic or anonymized/pseudonymized data may be used. Ensure data transformations preserve properties required for testing, such as length distributions, foreign key relationships, value ratios, skew, and transaction states.

Anonymization can break representativeness if all values are replaced with fixed-length strings or distributions become uniform. Verify statistical and structural properties after transformation. Never include tokens, passwords, encryption keys, payment details, or operational secrets in fixtures, logs, or reports.

## 5. Representative Environmental Conditions

The test environment does not need to match production in every detail, but it must be equivalent in factors that directly affect conclusions. Every significant difference must be documented.

### 5.1. Topology and Failure Domains

Check instance counts, distribution across zones/regions, load balancers, database topology, replicas, brokers, caches, DNS, and dependencies. If testing zonal failover in a single-zone test environment, results cannot prove behavior under zone loss.

Explicitly record:

- Replica counts and the role of each copy.
- Locations and failure domains of compute, storage, network, and databases.
- Routing, service discovery, and traffic shifting mechanisms.
- Quorum, replication mode, replica lag, and write authority.
- External dependencies and how they are simulated.

### 5.2. Versions and Configuration

Application, runtime, OS, database, broker, driver, library, schema, and configuration versions can all affect outcomes. Record commit/build, image digest or release identifier, dependency versions, and relevant settings.

Parameters to check include timeouts, retries, pool sizes, thread counts, cache sizes, queue limits, rate limits, memory limits, autoscaling thresholds, replication settings, and log levels. A small change in timeout or pool size can drastically alter behavior when a dependency slows down.

If the test environment differs from production, document differences and explain their impact. For instance, a test database with lower IOPS may inflate latency; an instant-response mock service may hide timeouts and network errors; or an environment lacking autoscaling cannot support conclusions about auto-expansion behavior.

### 5.3. Capacity and Resource Limits

Compare CPU, RAM, disk IOPS, storage capacity, network bandwidth, connection quotas, file descriptors, threads, and external service limits. Also inspect load generator limits; load tools can saturate CPU or network before the system under test does.

Do not compare only nominal specifications. Observe actual runtime resource usage, background utilization, container/VM limits, account quotas, and remaining headroom when a replica is lost. If tests run on shared infrastructure with other workloads, uncontrolled background load can cause results to fluctuate.

### 5.4. Network and Dependencies

Latency, jitter, packet loss, DNS TTL, connection limits, proxies, TLS handshakes, and geographic distance can all impact reliability. When dependencies are mocked, specify which behaviors the mock can simulate: latency, timeouts, 5xx errors, connection resets, malformed responses, or throughput limits.

Mocks do not prove availability of the real service. For critical risks, include integration tests or fault injection in an environment with comparable, observable dependencies. Clearly state the mix of real vs. simulated dependencies and any unverified behaviors.

### 5.5. Background Processes and Observability Systems

Production environments routinely run schedulers, backups, compactions, log rotations, batch jobs, consumers, and maintenance tasks alongside user requests. Omitting all background tasks in tests can miss CPU, I/O, lock, and network contention.

Observability systems must also handle metric, log, and trace collection without becoming a bottleneck. Check sampling, cardinality, retention, clock synchronization, and telemetry pipeline capacity. If telemetry drops during an incident, the team may lack evidence to establish impact timing and scope.

## 6. Controlling Variables and Test Validity

A test becomes unreliable when workload, data, and environment change together without documentation. When that happens, the team cannot identify what caused differences in results.

### 6.1. Establishing a Baseline

Before injecting faults or changing load, run a baseline with fixed versions, configuration, data, and environment. Record throughput, latency, error rates, resources, queue depth, cache hit ratio, replica lag, and business SLIs.

A baseline provides the reference to compare an incident's impact. If the baseline itself fluctuates heavily or fails targets, investigate the cause before interpreting fault injection results.

### 6.2. Controlled Changes

When isolating the effect of a factor, vary one primary variable per test where possible. For example, keep workload and data fixed while varying dependency latency; or keep environment and workload fixed while varying dataset size. When combinations of variables must be tested, use a designed test matrix and document how combinations are structured.

Do not change application version, pool size, data, and load rate simultaneously and then conclude a specific change improved reliability. If multiple variables cannot be held fixed, document them as confounders and narrow conclusions accordingly.

### 6.3. Warm-Up, Duration, and Repetitions

Some systems need warm-up for JIT, caches, connection pools, and autoscaling to stabilize. Clearly mark the warm-up period and exclude it from measurement windows if measuring steady state. Conversely, if cold start is the target scenario, measure cold start explicitly.

Duration must suffice to observe the target phenomenon. A spike test may take only a few minutes; a soak test needs longer to expose memory growth, queue accumulation, disk filling, or periodic degradation. Repeating runs helps distinguish random fluctuations, though it does not replace environmental control and root-cause analysis.

For each repetition, preserve or record data seeds, load profiles, versions, configuration, timestamps, and initial states. When using randomization, save the seed to reproduce anomalies.

### 6.4. Avoiding Coordinated Omission and Generator Limits

In some tools, the next request is sent only after the previous request finishes. When the system slows down, fewer requests are generated, causing latency measurements to miss the waiting period for requests that should have arrived on schedule. This phenomenon is commonly known as *coordinated omission*.

For workloads with independent arrival rates, use an open workload model or compensated measurement mechanisms to record latency relative to scheduled send times. Track scheduled, sent, completed, rejected, and missed request counts. Also verify the load generator is not a bottleneck by monitoring its CPU, memory, network, and schedule adherence.

## 7. Building Test Profiles

A test profile should be stored as a reviewable and reusable configuration. The example below illustrates structure only and is not tied to a specific tool:

```yaml
profile: order-service-peak
purpose: verify-order-flow-reliability
duration: 60m
warmup: 10m
arrival_model: open
target_rate:
  search: 1200 rps
  product_detail: 500 rps
  cart_update: 120 rps
  create_order: 30 rps
data:
  order_records: 5000000
  hot_key_share: 0.15
  tenant_distribution: skewed
environment:
  app_replicas: 6
  zones: 3
  database_topology: primary-plus-replicas
  dependency_mode: integrated
observations:
  - request_success_rate
  - latency_p95_p99
  - queue_oldest_message_age
  - database_replica_lag
  - cpu_memory_pool_usage
```

These values illustrate how to describe a profile and are not recommended loads or configurations for a real system. A complete profile should add owner, data sources used to derive load, versions, seeds, data preparation and cleanup steps, stop thresholds, inter-run cooldowns, and dashboard links.

### 7.1. Workload, Data, and Environment Matrix

You do not need to test every possible combination. Select combinations based on risk and objectives. For example:

| Test | Workload | Data | Environment Conditions | Primary Output |
|---|---|---|---|---|
| Baseline | Normal operation mix | Representative dataset, defined cache state | Standard topology | Baseline SLIs, throughput, latency, and resources |
| Peak | Expected peak traffic | Hot keys and tenant skew | Normal capacity | SLO compliance under high load |
| Soak | Steady or daily-cycle load | Aged and growing data | Background processes enabled | Resource leaks, queues, and latency trends |
| Spike | Sudden traffic surge | Hot data and large payloads | Autoscaling on/off per goal | Spike absorption and recovery time |
| Dependency fault | Business workload hitting dependencies | Marked transactions and in-flight states | Dependency slowed or disconnected | Timeouts, retries, fallback, and data impact |
| Failover | Sustained core load | Continuous write transactions | Loss of one instance or zone | SLIs, failover time, replica lag, correctness |
| Restore | Post-recovery verification load | Dataset near protected scale | Isolated restore environment | RTO, RPO, integrity, and business flows |

If the matrix is too large, prioritize combinations likely to alter conclusions: high load with hot keys, failover with an existing backlog, restore with large data, or slow dependencies while pools are near saturation. Document which combinations were not tested.

## 8. Pre-Run Representativeness Checks

Before each test, use this brief checklist:

### Workload

- Is the operation mix grounded in logs, metrics, or business requirements?
- Are arrival rate, concurrency, cycles, and duration suited to the question?
- Are retries, timeouts, cancellations, and background load simulated where needed?
- Does the load generator issue requests on schedule with sufficient capacity?

### Data

- Are record size, count, distribution, skew, and data age appropriate?
- Are transaction states, relational data, and edge cases included?
- Is the dataset reproducible and reconcilable?
- Has sensitive data been handled properly?

### Environment

- Do topology and failure domains support the scenario under test?
- Are versions, configurations, and resource limits recorded?
- Are real vs. mocked dependencies and their differences described?
- Are background processes, monitoring, logs, traces, and time synchronization appropriate?

### Validity

- Are baseline and pass/fail criteria defined before execution?
- Are variable control, warm-up, duration, and repetition count specified?
- Are stop thresholds and environment recovery methods defined?
- Can results be traced back to specific versions, profiles, and datasets?

## 9. Practical Example: Designing Tests for an Order Service

Suppose an ordering service exposes search, cart, order creation, and payment APIs. The goal is to test SLI maintenance during peak hours, detect resource degradation in long-running executions, and verify failover does not lose confirmed transactions.

### 9.1. Choosing the Workload

The team analyzes approved observability data and defines an illustrative profile of 60% search, 25% detail view, 10% cart update, and 5% order creation. They model arrivals using an open workload for search and detail flows, while simulating user sessions for the add-to-cart-then-checkout flow. Reconciliation jobs and message consumers remain running to reflect background load.

The team prepares three load levels: baseline, peak, and spike. For the soak test, they sustain a cyclically varying profile for multiple hours to see whether queues, connection pools, memory, or logs grow continuously. During failover, core transaction load is maintained at a defined level to test remaining replica capacity.

### 9.2. Choosing the Data

The test dataset contains enough products, customers, orders, and history to approximate target scale. Data includes frequently accessed products, multiple tenants of varying sizes, and orders in diverse lifecycle states. Every test transaction carries a unique marker; the marker list and expected results are stored in a separate reference source.

The team uses synthetic data preserving consistent relationships across orders, payments, and messages. Sensitive values are never copied verbatim. Before each run, they record the seed, record counts, hot-key ratio, database size, and cache state.

### 9.3. Choosing the Environment

The test environment matches the target evaluation build in application version, database engine, broker, schema, and timeout/retry settings. Topology spans multiple zones and replicas to support failover testing. Payment dependencies integrate via a sandbox or test service capable of simulating defined latencies and errors; the report explicitly notes which behaviors are simulated versus unverified against the real service.

The team verifies CPU, RAM, IOPS, network, connection quotas, and load generator capacity before starting. Dashboards track SLIs, latency, pools, queues, replica lag, and transaction markers. Machine clocks are synchronized to compare incident and recovery milestones.

### 9.4. Evaluating Results

If baseline passes but peak pushes p99 latency past threshold, the team checks whether the cause is hot keys, database I/O, connection pools, or the load generator. If soak testing shows steady queue growth even though producer and consumer throughput look nearly equal, they check retries, stuck messages, and actual processing rates. If failover preserves request success rates yet loses confirmed transaction markers, the test fails on data correctness despite the service still responding.

Conclusions must state profile, dataset, environment, version, duration, and limitations. For example: "Under the described peak profile, the three-zone environment met SLOs with a skewed 5-million-record dataset. The test did not verify full region loss and used a payment sandbox, so no conclusions are made for those scenarios."

## 10. Common Mistakes

- **Picking only a single RPS figure:** ignores operation mix, concurrency, payloads, retries, and varying processing costs.
- **Using a closed workload for independent arrivals:** slowdowns cause the tool to throttle itself, masking overload.
- **Using datasets that are too small or uniform:** fails to expose hotspots, large indexes, skew, lock contention, or restore times.
- **Mocking every dependency:** simulated responses may not reflect real network behavior, timeouts, throughput limits, and errors.
- **Assuming equal CPU counts mean equivalent environments:** topology, IOPS, network, quotas, runtimes, and background tasks also matter.
- **Ignoring background load:** backups, compaction, consumers, and batch jobs compete with requests for resources.
- **Not checking the load generator:** a saturated generator yields depressed or inaccurate results.
- **Changing multiple variables at once:** prevents attributing which factor caused a change.
- **Failing to save seeds and initial states:** makes bugs hard to reproduce or runs hard to compare.
- **Omitting representativeness limits:** results from a single zone or dataset do not prove resilience against every type of incident.

## 11. Completion Criteria and Reporting

A reviewable, reusable test design should record:

1. Test question, business flows, SLIs/SLOs, and pass/fail criteria.
2. Workload profile: operation mix, arrival rates, concurrency, payloads, retries, cycles, and duration.
3. Dataset: counts, storage size, distribution, skew, states, data age, seeds, and reconciliation methods.
4. Environment: topology, failure domains, versions, configurations, resources, dependencies, and background processes.
5. Differences from production, rationale for acceptance, and impact on conclusions.
6. Baseline, warm-up, variable control method, repetition counts, timestamps, and telemetry sources.
7. Stop thresholds, data cleanup, recovery methods, and responsible owners.
8. Result evidence, untested limitations, deviations, and follow-up actions.

Before concluding, verify the workload ran on schedule, data matched desired states, the environment had no uncontrolled fluctuations, and telemetry sufficed to explain results. Whenever an environmental or data difference could alter behavior, clearly state the exact scope within which conclusions apply.

Selecting representative workloads, data, and environmental conditions ensures reliability testing reflects real-world risks. By clearly specifying load profiles, data structure and state, topology, dependencies, and confounders, teams can reproduce experiments, compare outcomes, and draw well-bounded conclusions on SLIs/SLOs, failover, and recovery capabilities.
