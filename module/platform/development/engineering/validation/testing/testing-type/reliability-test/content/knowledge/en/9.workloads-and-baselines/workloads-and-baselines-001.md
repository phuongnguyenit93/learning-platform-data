# Selecting Operation and Data Mixes Based on Usage Needs

A reliability test is only valuable when its load and data represent how the system is actually used. If a test merely sends one repeated request type against a few identical records, the results can differ significantly from reality: cache hit rates may be abnormally high, queries may never encounter challenging data distributions, queues may lack diverse event types, and write streams may not contend for resources. Conversely, generating random load without a usage model also makes it difficult to explain why results change.

Selecting operation and data mixes means building a workload model that describes what users or calling systems do, at what frequency, on which types of data, and with what traffic rhythm. This model must reflect critical business flows, read/write distributions, data sizes and diversity, concentration on specific keys, as well as variations over time.

In reliability testing, a representative workload is the foundation for measuring baselines, running long-duration load tests, inducing overload, fault injection, failover, and recovery. The same fault can have very different impacts depending on whether the system is read-heavy, write-heavy, processing batches, or serving a group of tenants with large datasets. This lesson guides how to select grounded operation and data mixes, turn them into reproducible test profiles, and verify that measurement results accurately reflect usage needs.

## 1. What Is a Workload and Why Model It?

A workload is the set of activities a system must handle over a period of time. A useful workload describes at least four aspects:

- **Operation types:** reading, searching, creating, updating, deleting, paying, exporting reports, producing, or consuming events.
- **Ratios and frequencies:** what percentage of traffic each operation accounts for, and how many operations occur per second or per minute.
- **Load shape:** steady, ramping, spiky, seasonal, scheduled, or having idle intervals.
- **Data:** size, distribution, cardinality, key hotness, relationships between records, and the proportion of active data.

A workload is not merely a requests-per-second number. Two systems both receiving 500 requests/second can have very different characteristics if one primarily reads from cache while the other frequently writes to a database, publishes messages, and executes transactions with side effects.

A workload model helps answer:

1. Which operations determine end-to-end user experience and SLIs?
2. What is the share of each operation in normal traffic?
3. Which types of data are accessed frequently or cause contention?
4. How does traffic vary over time and across user groups?
5. When errors occur, which operations are retried, delayed, skipped, or switched to degraded mode?
6. After recovery, how much backlog work and data reconciliation must the system process?

## 2. Starting from User Journeys and Business Flows

Do not choose an operation mix solely from an endpoint list. Start from user journeys or business flows and then identify the technical operations that compose those journeys.

For example, a purchasing journey might include:

~~~mermaid
flowchart LR
    A[Browse catalog] --> B[Search products]
    B --> C[View details]
    C --> D[Add to cart]
    D --> E[Check inventory]
    E --> F[Checkout]
    F --> G[Create order]
    G --> H[Track order]
    G --> I[Emit post-processing event]
~~~

A user may browse the catalog and search multiple times before checking out once. Therefore, the request ratio at the gateway does not necessarily equal the business journey ratio. Distinguish between:

- **User journey:** the sequence of actions a user performs to achieve a goal.
- **Business transaction:** a business unit that must complete accurately, such as a checkout.
- **Request/attempt:** a technical call; one transaction may generate multiple requests and retries.
- **Background event:** work triggered after the primary operation, such as sending notifications or updating projections.

For each journey, record the starting step, final outcome, mandatory dependencies, side effects, and associated SLIs. Only then determine which operations should be included in the workload generator.

### 2.1. Prioritizing Flows by Impact

Not every endpoint has the same level of importance. They can be categorized as follows:

| Flow Group | Examples | Reason for Representation |
|---|---|---|
| Core | Login, order creation, payment, data writes | Directly impacts business objectives |
| High-frequency | List reads, search, detail views | Accounts for most of the load and affects capacity |
| Background tasks | Synchronization, notifications, event processing | Creates queues, lag, and recovery demands |
| Heavy tasks | Reports, exports, aggregation queries | Can consume CPU, memory, I/O, and connections |
| Administrative | Configuration updates, account management | Low traffic volume but potentially wide impact |

Low-frequency flows may still require testing if failures cause severe consequences. Share in the workload does not equate to risk criticality.

## 3. Selecting the Operation Mix

An operation mix is the relative proportion among operation types in a workload. For a request-based profile, the sum of ratios across operation groups typically equals 100%.

Illustrative example for an e-commerce API:

| Operation Type | Request Share | Role |
|---|---:|---|
| Browse lists and details | 45% | Frequent data reads |
| Search and filter | 20% | Conditional queries |
| Read cart and order status | 15% | User-specific data reads |
| Update cart or profile | 10% | Data writes |
| Create checkout | 5% | Critical business transaction |
| Reports or aggregation tasks | 5% | Heavy read load or background processing |
| **Total** | **100%** | |

These ratios are only an example to illustrate how to structure the table. Real workloads must be based on logs, analytics, traces, product metrics, or agreed-upon demand forecasts.

### 3.1. Calculating Ratios from Usage Data

Given operation counts by type over a time window, the ratio of operation \(i\) is calculated as:

\[
\text{Mix}_i =
\frac{\text{count of operation type }i}
{\text{total eligible operations}}
\times 100\%
\]

For example, in one hour there are 36,000 read requests, 12,000 search requests, and 12,000 write requests. The total is 60,000 requests; the corresponding operation mix is 60%, 20%, and 20%.

When calculating the mix, clearly specify whether the data includes retries, health checks, bots, synthetic probes, and internal traffic. If the goal is to simulate user load, infrastructure requests can be separated out. If the goal is to test real load on dependencies, retries and background calls must be accounted for in the component profile.

### 3.2. Distinguishing Request Ratios from Transaction Ratios

A checkout may call inventory, payment, order, and outbox. Counting each call as an equal peer operation will inflate the apparent frequency of the business transaction in the operation mix. Maintain two tables:

- **Journey/transaction mix:** proportion of user journeys or business transactions.
- **Request/operation mix:** proportion of technical calls generated by those journeys.

For example, 5% of journeys are checkouts, yet each checkout generates an average of 4 internal requests. Load on checkout dependencies can account for more than 5% of total requests.

### 3.3. Do Not Group Operations with Different Characteristics

Two GET endpoints can have vastly different costs. Reading a single record by primary key usually differs from full-text search, multi-condition filtering, or generating a report. Split groups by processing characteristics whenever that affects CPU, I/O, cache, locks, or latency.

Conversely, there is no need to create a separate group for every URL if they share the same behavior and cost. The goal is an operation mix detailed enough to explain the load, yet not so complex that it becomes unmanageable.

## 4. Selecting Load Rate and Shape

The operation mix describes traffic composition; workload shape describes how traffic changes over time.

Common shapes:

| Load Shape | Description | Purpose |
|---|---|---|
| Steady | Stable traffic over an interval | Measure baseline and sustained capacity |
| Ramp-up | Gradual increase in steps or slope | Find the point where degradation begins |
| Spike | Sudden surge over a short duration | Test burst absorption capability |
| Burst-and-recover | Load surge followed by drop to baseline | Measure backlog and recovery time |
| Soak | Maintain representative load for a long duration | Detect leaks and cumulative degradation |
| Seasonal/periodic | Traffic varying by hour, day, or cycle | Simulate real-world usage rhythms |
| Stress | Controlled increase beyond expected levels | Find limits and behavior under overload |

A system may meet its SLO under steady load yet fail to recover well after a spike. A system may handle a spike yet exhibit steadily rising memory during a soak test. Therefore, separate profiles are needed for each question.

### 4.1. Arrival Rate and Concurrency

Arrival rate is the rate at which new work begins, such as 200 transactions/second. Concurrency is the number of tasks currently in progress simultaneously. The two quantities are related but not identical.

In a stable system, Little's Law can be used to estimate the number of tasks in flight:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of tasks in the system.
- \(\lambda\) is the average arrival rate.
- \(W\) is the average time a task spends in the system.

For example, if there are 100 requests/second and the average processing time is 0.2 seconds, the average number of requests in the system is approximately 20. When latency rises to 2 seconds while the arrival rate remains unchanged, the number of waiting or processing requests can rise to around 200. This is why a slow dependency can cause pools and memory to grow rapidly.

### 4.2. Closed Model vs. Open Model

- **Closed workload:** a fixed number of virtual users or workers sends the next request after the previous one completes, possibly with think time. When the system slows down, the request emission rate drops automatically.
- **Open workload:** requests are issued according to a defined arrival rate schedule, largely independent of previous response times. When the system slows down, incoming load continues following the profile.

A closed model is suitable when simulating a user group with a relatively fixed number of sessions. An open model is suitable when testing the system against a steady external arrival rate, such as webhooks or events from another system.

Using a closed model for a scenario where real arrival rates do not drop when the server slows down can cause the test to underestimate overload severity. Using an open model when the generator lacks capacity to emit the load will cause the actual arrival rate to fall short of the target. Measure both offered load and achieved load.

### 4.3. Think Time and Pacing

Think time simulates pauses between user actions. Pacing regulates when operation loops begin. Omitting think time can turn a user journey into a continuous API loop, creating unrealistic load.

Do not set a fixed think time for every operation if real users exhibit varied distributions. Distributions or per-journey profiles may be used, provided seeds or random generation rules are recorded for reproducibility.

## 5. Selecting Data Mix Based on Realistic Distributions

The data mix describes the types, sizes, and distributions of data accessed by the workload. A dataset with only a few records or identical records rarely represents production.

Dimensions to consider:

- **Data size:** record count, table size, object or payload size.
- **Cardinality:** number of distinct values of an attribute or key.
- **Distribution:** uniform, skewed, grouped, or per-tenant data.
- **Working set:** the portion of data frequently accessed during the observation window.
- **Hot keys:** a subset of keys or entities receiving a disproportionate share of accesses.
- **Relationships:** foreign keys, child records per parent record, and linkage.
- **Data age:** new, old, expired, or frequently changing data.
- **Payload size:** small, medium, large, and boundary cases.

For example, an application has 1 million accounts, yet 10% of accounts generate 80% of traffic. If a test selects accounts uniformly, it may miss hot keys and contention. If it uses only one account, the results exaggerate concentration. Model skew based on actual metrics or an explicitly stated hypothesis.

### 5.1. Working Set and Cache

The working set is the subset of data likely to be accessed within a time interval. If the working set is much smaller than the cache, the hit ratio can be very high. If the working set exceeds cache size or shifts continuously, cache misses rise and database load increases.

A workload may require multiple profiles:

- Small working set with repeated access to test cache hits.
- Working set larger than cache to test misses and eviction.
- Continuously shifting hot data to test invalidation.
- Skewed distribution to test hot keys and cache stampedes.

Hit ratio must be interpreted alongside freshness. A high cache hit ratio that returns stale data beyond acceptable bounds is not a good result.

### 5.2. Cardinality and Indexes

Queries on a field with few distinct values can behave differently from queries on a field with millions of unique values. Cardinality affects indexes, partitioning, selectivity, and query plans.

When selecting the data mix, generate sufficiently diverse data to test:

- Unique keys and valid duplicate keys.
- Distributions of common and rare values.
- Records with many child relationships.
- Nullable or optional fields per contract.
- Payloads of varying sizes.
- Queries returning few results and many results.

### 5.3. Hot Keys and Tenant Skew

Hot keys occur when a few keys receive the majority of reads or updates. This can cause lock contention, partition skew, cache hotspots, or a single consumer processing too many messages.

Tenant skew occurs when tenants differ in size or traffic volume. Testing only an average tenant may fail to uncover issues caused by large tenants or tenants with distinct bursts.

Tenants can be tiered into small, medium, and large groups, with appropriate weights assigned. Do not include real tenant IDs or personally identifiable data in fixtures unless strictly necessary.

## 6. Combining Operation Mix and Data Mix

Operation mix and data mix must be designed together. A read operation may access hot or cold data; a write operation may update a single record or an entity with many relationships.

Illustrative profile example:

| Operation | Operation Share | Related Data Mix | What to Observe |
|---|---:|---|---|
| List reads | 35% | Multiple users, pagination, old and new data | Cache, indexes, latency |
| Search | 20% | High cardinality, common and rare keywords | Query plan, CPU, p95/p99 |
| View details | 20% | Hot entities and rarely accessed entities | Cache hotspot, read replicas |
| Update profile/cart | 10% | Updates on shared keys and distributed keys | Locks, write latency, conflicts |
| Create order | 10% | Multiple items, varied inventory, idempotency keys | Transactions, dependencies, side effects |
| Reports | 5% | Large datasets, varied time ranges | I/O, memory, query duration |
| **Total** | **100%** | | |

The ratios in this table are illustrative, not a standard for every application. Adjust them according to usage data. A reliability test can use a normal operation mix to measure impact, then create another profile with more writes or large tenants to examine specific risks.

## 7. Building a Reproducible Workload Profile

A workload profile must be described clearly enough for someone else to rerun it and interpret the results. Recommended fields:

| Field | Content |
|---|---|
| Profile ID | Workload name or version identifier |
| Purpose | Baseline, capacity, soak, overload, fault injection, or recovery |
| User journeys | Journeys and weights |
| Operation mix | Ratio of each operation and counting unit |
| Arrival pattern | Steady, ramp, spike, periodic, or burst |
| Target rate | Requests/second or transactions/second |
| Concurrency | Number of concurrent users/workers if using a closed model |
| Think time | Pause duration or distribution |
| Data volume | Record count, storage volume, and payload sizes |
| Data distribution | Hot keys, tenant skew, cardinality, and working set |
| State behavior | Read/write ratio, updates, retries, and side effects |
| Duration | Warm-up, measurement, and post-check durations |
| Random seed | Seed or random data generation rules |
| Environment | Application version, dependencies, topology, and configuration |
| Success criteria | SLI/SLO, latency, queue, resource, and data checks |

Illustrative YAML example:

~~~yaml
profile:
  id: checkout-mixed-workload-v1
  purpose: reliability-baseline
  arrival:
    model: open
    target_transactions_per_second: 120
    shape: steady
  operations:
    - name: browse
      ratio: 0.40
    - name: search
      ratio: 0.20
    - name: view_order
      ratio: 0.15
    - name: update_cart
      ratio: 0.10
    - name: checkout
      ratio: 0.10
    - name: report
      ratio: 0.05
  data:
    entity_count: 500000
    working_set_ratio: 0.20
    hot_key_ratio: 0.05
    tenant_sizes: [small, medium, large]
    payload_classes: [small, medium, large]
  duration:
    warmup: 5m
    measurement: 30m
    post_check: 10m
~~~

This is an illustrative structure, not a mandatory schema for any specific tool. Replace the numbers with grounded data and adjust them to match the capacity of the test environment.

### 7.1. Checking Profile Consistency

Before running:

- The sum of operation ratios must equal 1 or 100% by convention.
- The target rate unit must clearly specify requests or transactions.
- Data fixtures must contain all record types required by the operations.
- Write operations must have reset rules or fresh data to avoid exhausting fixtures.
- The profile must not generate load exceeding the capacity of the load generator itself.
- Random seeds and dataset versions must be saved.

## 8. Selecting Data for Read Operations

Read workloads must reflect cache hit/miss ratios, data concentration, and query complexity.

A read profile can be partitioned into:

- Frequent reads of hot data.
- Reads of cold or rarely accessed data.
- List reads with shallow and deep pagination.
- Searches using common and rare keywords.
- Filter queries with high and low selectivity.
- Reads of data with many relationships or large payloads.

Do not always read the same ID, because caching can keep that record in memory and mask true query costs. Nor should IDs be chosen completely uniformly if production exhibits clear hot-key distributions. Construct a mixed distribution—such as focusing most accesses on a small group of keys while distributing the rest—grounded in usage metrics.

For pagination, test both initial pages and deep pages. Deep-page queries may have to skip many records or use different execution plans, increasing latency and I/O.

## 9. Selecting Data for Write Operations

Write operations can trigger locks, index updates, log growth, replication traffic, and emitted messages. The data mix should cover:

- Writing to distinct keys to measure overall throughput.
- Multiple workers updating the same entity to test contention.
- Writing to both large and small tenants.
- Varying payload sizes.
- Transactions involving multiple related records.
- Retries with the same idempotency key and retries with a new key.
- Transactions aborted or failing at different points.

If every write request creates new data, the database may grow continuously throughout the test. Specify fixture counts, data generation rates, cleanup procedures, and storage limits. For soak tests, account for data growth during the run so that test-induced disk full conditions are not mistaken for unexpected bugs.

### 9.1. Idempotency and Duplicate Data

When testing retries, use IDs and idempotency keys to identify a logical operation. Include cases for:

- Same key, same payload: outcome must remain consistent with the contract.
- Same key, different payload: must be handled according to defined conflict rules.
- New key: creates a new logical transaction.
- Timeout after commit: client polls or retries without creating duplicate side effects.

Do not delete duplicate records before inspection; they may serve as evidence of a defect. Record IDs, timestamps, and request/attempt relationships for reconciliation.

## 10. Dataset Size and Data Lifecycle

The dataset must be large enough to produce behavior close to the target system. However, a large record count does not automatically make a workload more realistic. Consider:

- Overall size of tables or object stores.
- Working set size.
- Number of partitions or shards.
- Index size and fragmentation level.
- Proportions of new, old, and expired data.
- Proportion of records with child relationships.
- Data growth rate during the test.

A database with 10 million records where the test accesses only 100 records may mostly measure caching of a small working set. If production has a working set larger than memory, generate an appropriate dataset and access distribution.

For time-series or time-bound data, create multiple age brackets: newly created, near expiration, old, and historical data. This helps verify time-based partitioning, retention, TTL, and range queries.

### 10.1. Data Lifecycle

Clearly define when data is created, read, updated, expired, and deleted. For example, events have a 7-day retention; sessions have a 30-minute TTL; orders are retained long-term. A long-running workload should generate data following its lifecycle to verify cleanup and growth, rather than appending indefinitely without deletion.

If the test deletes data, use reproducible fixtures and verify deletion scope. Do not use real data or shared resources if cleanup could affect others.

## 11. Generating Safe and Reconcilable Test Data

Test data must be realistic enough in structure and distribution without containing real personal information. Synthetic data or data anonymized through an approved process may be used.

Principles:

- Generate unique IDs for experiments, tenants, transactions, and events.
- Maintain foreign-key relationships and business invariants.
- Record seeds and fixture versions.
- Do not include secrets, tokens, or sensitive data in payloads/logs.
- Isolate data across parallel workers.
- Maintain a manifest to track which datasets were created.
- Establish a cleanup procedure after saving evidence.

With synthetic data, avoid overly uniform distributions if production exhibits skew. Group-based distributions can be generated, provided parameters and seeds are saved for reproducibility. Do not reuse a few identical records for all requests if the goal is to measure indexing, caching, or contention.

## 12. Workloads by Reliability Testing Objective

An operation mix can vary depending on the hypothesis being tested. A single profile does not have to fit every test.

| Objective | What the Workload Should Emphasize | Data Mix Considerations |
|---|---|---|
| Baseline | Operation ratios close to normal usage | Representative dataset, working set, and tenants |
| Capacity | Gradually increasing arrival rate and concurrency | Hot keys, heavy queries, large payloads |
| Soak | Stable load over a long duration | Data growing per lifecycle, TTL, and retention |
| Overload | Bursts or arrival rates exceeding capacity | Concurrent writes, queues, hot keys, large payloads |
| Dependency fault | Keep business mix while a dependency is slow/failing | Entities requiring that dependency and transactions with side effects |
| Failover | Ongoing read/write load during switchover | Committed data, indeterminate-outcome transactions, sequences |
| Recovery | New traffic plus backlog or replay | Old/new events, duplicates, data requiring reconciliation |

### 12.1. Baseline

A baseline needs a representative operation mix and data mix, with load stable enough to measure error rates, latency, queues, and resources. Save the profile, dataset version, and environment alongside the results. Baselines are only comparable across runs if equivalent conditions are maintained or differences are explicitly documented.

### 12.2. Soak Test

A soak test must sustain the workload long enough to observe trends. Monitor data growth, memory, connections, file descriptors, queue age, retries, and disk. If a profile only reads a small static dataset, it may miss issues arising from data growth or cache churn.

### 12.3. Overload

Overload tests should increase load in controlled steps. The proportion of writes, heavy searches, or hot-key requests can be increased to identify saturation sources. Record offered rate, achieved rate, rejected rate, latency, and queues. After reducing load, continue running a recovery profile to measure backlog draining capability.

### 12.4. Fault Injection and Failover

Maintain a workload with sufficiently significant transactions to observe side effects and data integrity. When a dependency fails, record request/transaction IDs and states before, during, and after the fault. For database failover, the workload must include both reads and writes; sending only health checks does not prove that transactions can actually continue.

### 12.5. Recovery

A recovery profile must simulate new traffic alongside backlogged work. Stopping producers while consumers recover can cause the test to overestimate queue draining capacity. Define the new arrival rate, initial backlog, processing rate, and completion deadline.

## 13. Avoiding Load Generator Skew

The load generator is itself part of the measurement apparatus. If the generator's CPU or network hits its limit, achieved load will fall below target and the system under test may appear healthier than it actually is.

Monitor:

- Generator CPU, memory, network, and worker count.
- Offered request rate versus achieved request rate.
- Unsent or dropped requests.
- Connection reuse and socket limits.
- Payload generation and response processing times.
- Coordinated omission in latency measurement.

Coordinated omission occurs when a generator sends the next request only after the previous request finishes, causing system slowdowns to reduce the number of samples sent on schedule. Resulting latency measurements may underestimate the impact on a slowing system. Select an open/closed model according to the objective, verify load generation capacity, and use appropriate latency measurement tools.

Do not treat the configured target rate as the actual load. Reports must record both offered load and achieved load. If the two values diverge significantly, investigate the generator or connection limits before drawing conclusions about the service.

## 14. Verifying Operation Mix and Data Mix Before Running

Before the main test, execute a short run to verify:

1. Each operation type is emitted at its intended ratio.
2. The sum of operation mix ratios equals 100% in the chosen unit.
3. Journeys generate the expected number of internal requests.
4. The dataset has the declared record counts and distributions.
5. Actual hot keys, tenant skew, payload sizes, and working set closely match the profile.
6. Write operations do not unexpectedly exhaust fixtures.
7. IDs and correlation allow linking requests, transactions, events, and data.
8. The load generator achieves the offered rate without saturation.
9. Metrics accurately record operation names, outcomes, and latencies.
10. Cleanup or reset can return the environment to a deterministic state.

Export an actual distribution report after warm-up. For example, if the profile sets 10% checkout yet only achieves 2%, the cause might be insufficient inventory in fixtures, a throttled generator, or incomplete preceding steps in the journey. Do not start reliability measurements until the root cause is known.

## 15. Analyzing Results by Operation and Data Segment

Aggregate metrics can mask an affected subgroup of operations. Reports should segment by:

- Operation or journey.
- Read/write and query type.
- Tenant size or user group.
- Hot keys vs. cold keys.
- Payload class.
- Region, instance, or dependency.
- Application version.
- Baseline, impact, mitigation, and recovery phases.

For example, overall p95 may still pass because 80% of requests are fast cache reads, while 10% of write operations are timing out. Or the overall error rate is low, yet every checkout for large tenants fails. Segmentation reveals risks that aggregate numbers conceal.

Do not segment metrics by arbitrary individual IDs if doing so creates high cardinality. Use bounded groups such as operation, tenant tier, payload class, or region. Specific IDs are better suited for controlled logs and traces.

## 16. Complete Example: Workload for Checkout and Order Lookup

Suppose an application has key journeys: browse products, search, create checkout, and look up orders. The team needs to establish a baseline and then test a slow payment provider and a stopped consumer.

### 16.1. Illustrative Operation Mix

| Journey | Journey Share | Primary Operations |
|---|---:|---|
| Browse products | 45% | Catalog and detail reads |
| Search | 25% | Search, filter, and pagination |
| Order lookup | 20% | Status and history reads |
| Checkout | 10% | Inventory check, payment, and order creation |
| **Total** | **100%** | |

Journeys may generate multiple requests. The profile must describe expected call counts and latency/retry distributions for each dependency. Do not use journey ratios as request ratios without conversion.

### 16.2. Illustrative Data Mix

- 500,000 products, of which a small subset is accessed frequently.
- 100,000 test accounts, divided into small, medium, and large tenant groups.
- Carts containing 1–10 items, with some larger payload cases.
- Orders with varied statuses and event histories.
- Inventory including well-stocked, low-stock, and out-of-stock products.
- A subset of transactions targeting the same hot keys to test contention.

These quantities are examples. When applying them, adjust to match the actual scale and distribution of the system.

### 16.3. Test Profiles

| Profile | Change from Baseline | Objective |
|---|---|---|
| Baseline | Representative mix, steady arrival rate | Record SLIs, latency, queues, and resources |
| Write-heavy | Increase checkout/update ratio | Test locks, database, and side effects |
| Hot-key | Concentrate a share of updates on hot keys | Test contention and partition skew |
| Payment fault | Keep mix, slow down payment | Measure impact, timeouts, pending state, and retries |
| Consumer recovery | Stop consumer, continue bounded event publishing, then restart | Measure backlog and convergence time |

### 16.4. Evidence to Retain

- Profile ID, seed, dataset version, and actual operation ratios.
- Offered rate, achieved rate, concurrency, and think time.
- Error rate and p50/p95/p99 by journey.
- Queue depth, oldest age, ingress/completion, and dead-letter counts.
- CPU, memory, pool wait, database latency, and dependency latency.
- Transaction IDs, idempotency keys, event IDs, and final states.
- Timeline of fault, impact, mitigation, service restored, and recovery complete.
- Post-recovery reconciliation results.

## 17. Workload Profile Template and Checklist

Before running, complete a brief specification:

| Item | Question to Answer |
|---|---|
| Objective | Measuring baseline, capacity, soak, overload, fault, or recovery? |
| Journey mix | What is the ratio of each business journey? |
| Operation mix | How are logical request or attempt ratios calculated? |
| Arrival | Open or closed model, target rate, and shape? |
| Concurrency | Number of concurrent sessions or workers? |
| Think time | Pause interval between operations? |
| Data volume | How many records and total storage size? |
| Distribution | Working set, hot keys, cardinality, tenant skew, and payloads? |
| State | Read/write ratio, retries, side effects, and data growth? |
| Duration | Warm-up, measurement, and post-check windows? |
| Reproducibility | Seed, version, configuration, and environment ID? |
| Acceptance | SLI/SLO, queue, resource, and data integrity criteria? |

Checklist:

- [ ] Operation mix is derived from journeys or grounded usage data.
- [ ] Journey, transaction, request, and attempt ratios are separated.
- [ ] Operation group ratios sum accurately per the chosen unit.
- [ ] Operations with different costs are grouped appropriately.
- [ ] Arrival rate, concurrency, think time, and workload shape are defined.
- [ ] Open/closed model is selected to match the behavior being simulated.
- [ ] Data mix has appropriate size, cardinality, working set, and skew.
- [ ] Hot keys, large tenants, and large payloads are included if they belong to risks under test.
- [ ] Data has consistent IDs, seeds, versions, and business relationships.
- [ ] Write rate, retries, side effects, and data growth are accounted for.
- [ ] Load generator has sufficient capacity and records offered/achieved rates.
- [ ] Results can be segmented by operation and data group.
- [ ] Separate profiles exist for baseline, soak, overload, fault, and recovery when needed.
- [ ] Pass criteria, reconciliation, and cleanup are defined in advance.

Selecting the right operation and data mixes ensures the workload reflects how the system is used while exposing risks that simple repeated-request tests overlook. The operation mix specifies what the system does; the data mix specifies which data those operations act upon; and the arrival pattern specifies the rhythm at which they arrive. When all three parts are well-defined and reproducible, baselines and fault experiments become comparable, and conclusions about reliability rest on a much stronger foundation.
