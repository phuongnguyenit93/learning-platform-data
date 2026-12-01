# Building Representative Workloads from Business Flows and Real Data

## Learning Objectives

After this lesson, you will be able to:

- Translate business workflows into measurable database transaction groups and operations.
- Describe a workload by operation mix, arrival rate, concurrency level, data characteristics, and temporal variation.
- Generate test datasets reflecting production scale, distributions, and contention levels.
- Select an appropriate load generation model, recognize load-generator biases, and build reproducible scenarios.
- Use the same representative workload to locate bottlenecks and validate database optimization changes.

## 1. What Is a Representative Workload?

A workload is the set of operations a system must process over a time window, together with how those operations arrive, what data they access, and the resource contention among them. For a database, a workload includes read, write, update, and delete queries, multi-statement transactions, and background tasks such as synchronization, aggregation, or data cleanup.

A representative workload simulates the critical characteristics of real operation: business flows, transaction mix, request rate, concurrency level, parameter distribution, data scale and skew, as well as traffic spikes. The goal is to establish conditions close enough to the target environment that measurement results support sound decisions.

Repeatedly running a single simple `SELECT` can help test one specific access path, yet it rarely represents application load. In reality, a single user request may execute multiple queries, update several tables, hold locks throughout a transaction, and contend with other requests. A workload lacking these interactions can yield impressive benchmark numbers while failing to predict production performance.

Within DATABASE_PERFORMANCE, building workloads is the foundation for load measurement, inspecting execution plans, query statistics, and data access mechanisms. Only when measurement inputs closely mirror real operations do we have a reliable basis for evaluating indexes, SQL, transaction contention, I/O, and memory.

## 2. Starting from Business Flows

Do not start by picking random SQL statements from logs. Identify what users and the system are doing, then trace the data operations executed inside each flow.

For example, in an e-commerce system, flows might include:

1. **Browsing and searching products:** reading the catalog, filtering by attributes, sorting, and paginating.
2. **Viewing product details:** reading a single product, price, displayed inventory, and related info.
3. **Managing the shopping cart:** reading the cart, adding or updating item quantities, recalculating totals.
4. **Placing an order:** checking stock, creating the order and order line items, recording payment or status, and updating inventory within appropriate transactions.
5. **Background processing:** publishing events, updating search indexes, aggregating reports, or reconciling records.

Each flow should be described at two levels:

- **Business transaction:** an action meaningful to the user or system, such as `place_order`.
- **Database operations:** the actual SQL statements or statement groups triggered within that transaction, such as reading inventory, inserting the order, inserting line items, and updating stock quantities.

Distinguishing these two levels is vital. A 10% share of order-placement transactions does not mean only 10% of SQL statements are writes. A single order placement can issue many statements and hold locks far longer than viewing product details. When analyzing, track both business transaction ratios and the counts and types of database operations they generate.

### Mapping Business Flows

For each flow, record:

- Transaction start and end conditions.
- Ordered read, write, update, and delete steps.
- Tables or data groups accessed.
- Transaction boundaries, isolation level, and commit timing.
- Input parameters and how they are selected.
- Conditional branches, such as in-stock versus out-of-stock paths.
- Triggered asynchronous tasks and when they execute.

This information helps uncover interactions with heavy performance impact. For example, two checkout flows updating a popular item can contend on the exact same inventory row, whereas two product-detail views are predominantly read-only.

## 3. Describing Workloads Across Key Dimensions

No single number fully describes a load. A workload should be defined across multiple complementary dimensions.

| Workload Dimension | What to Describe | Why It Matters to the Database |
| --- | --- | --- |
| Transaction mix | Proportions of searches, detail reads, writes, checkouts, reports, and background tasks | Determines read/write ratio and which access paths need optimization |
| Arrival rate | Transactions or requests arriving per second over time | Determines processing pressure and queue formation likelihood |
| Concurrency | Simultaneously active transactions and how long each holds resources | Affects locks, connection pools, memory, and contention |
| Data characteristics | Row counts, row sizes, distinct value counts, and data distribution | Affects plan choice, pages read, and index size |
| Parameter distribution | Common, rare, hot, cold values, query ranges, and pagination depth | Determines filter selectivity and access concentration |
| Access patterns | Read/write ordering, lock scope, repetition, and locality | Affects cache, I/O, deadlocks, and lock hold duration |
| Temporal variation | Peak hours, bursts, daily/weekly cycles, and periodic tasks | Helps test peak load and contention between online and background work |

### Transaction Mix and Read/Write Ratio

Estimate proportions by business flow first, then measure how many SQL statements each flow generates to calculate the database operation ratio. For instance, an illustrative profile might consist of 55% search, 25% detail view, 12% cart updates, 6% order placement, and 2% background jobs. These are merely hypothetical numbers to illustrate notation; actual ratios must come from telemetry, normalized logs, or business analysis.

Avoid simply stating `80% read / 20% write` without clarifying classification rules. A read transaction can issue multiple queries; a write transaction can perform both reads and updates. Specify clearly whether ratios are measured per business request, per transaction, or per SQL statement.

### Arrival Rate and Concurrent Load

Arrival rate indicates how many requests begin per unit of time, usually in requests/second or transactions/second. Concurrency indicates how many requests are actively being processed at the same instant. These two quantities are related yet not interchangeable.

By Little's Law, in a steady-state system, the average number of requests inside the system roughly equals the average arrival rate multiplied by the average residence time: `L = λ × W`. For example, if a system receives 100 transactions/second and each spends an average of 0.2 seconds in the system, average active transactions are approximately 20. This is a steady-state average relationship, not an exact formula for predicting behavior during overload or unbounded queue growth.

At the same arrival rate, longer transactions raise active concurrency. As concurrency rises, the database may have to hold more connections, working memory, and locks. Therefore, record both arrival rate and completion duration rather than merely configuring a fixed number of virtual users and assuming the load is accurate.

### Parameter Distribution and Skew

Real-world data is rarely uniformly distributed. Certain customers, products, accounts, or keys are accessed far more frequently than the rest. This is skew and can produce hotspots.

For example, if a workload picks uniformly at random across 1 million products, each product has nearly equal access probability. In reality, a handful of best-selling products may receive most reads and inventory updates. A uniform model misses hot-row contention and yields unrealistically optimistic cache hit results.

Describe at least:

- Access share hitting popular value groups versus rare groups.
- Distribution across tenants, customers, products, or accounts if the system is logically partitioned.
- Proportions of primary-key lookups, range scans, multi-predicate queries, and search queries.
- Distribution of page depth, result sizes, and time ranges.
- Parameter repetition rate and inter-arrival spacing between accesses to the same key.

## 4. Generating Test Data That Mirrors Production Data

A workload is meaningful only when the underlying data is sufficiently representative. The exact same SQL statement behaves completely differently on a 10,000-row table versus a 100-million-row table, on a column with a few distinct values versus millions, or when data clusters in specific ranges.

When building test datasets, consider:

- **Scale:** row counts of large tables, related record counts, and total data size.
- **Cardinality:** distinct value counts of columns frequently used in filters, joins, and groupings.
- **Skew:** proportions of frequent values, rare values, and hot data groups.
- **Correlations:** relationships between columns, such as order statuses correlating with specific time windows or tenants.
- **Relationship ratios:** child rows per parent row, line items per order, transactions per account.
- **Record sizes:** text lengths, payloads, nullable fields, and large values such as JSON or BLOBs.
- **Data age:** ratio of recent to historical records, archived data, and commonly queried time windows.

If generating synthetic data, reproduce distributions and relationships close to the target dataset. Generating independent random numbers per column breaks inter-column correlations and creates combinations that never occur in real business data.

If using a copy of production data, sanitize sensitive information according to environmental policies and replace or anonymize identifiers. After transformation, verify that row counts, foreign-key relationships, value distributions, and critical skew remain preserved. An anonymized dataset that wipes out hot keys or tenant distributions still yields a distorted workload.

### Data Must Be Large Enough Relative to Memory

If the entire test dataset fits in the server's cache, results primarily reflect memory read paths. That may suit a system whose actual working set is small, but it fails to represent a system whose active data exceeds available memory.

Distinguish total data size from the working set — the subset of data accessed frequently over a time window. You can test multiple profiles: working set fitting in memory, working set exceeding cache, and a profile with substantial cold-data access. Each profile answers a distinct performance question.

## 5. Modeling Access Order and Contention

Not only query values matter; access order and timing also affect outcomes. A workload can produce situations such as:

- Multiple transactions reading and then updating the same row.
- Multiple transactions updating different rows on the same page or within the same index.
- A transaction holding locks long while executing multiple steps before committing.
- Reporting queries scanning large datasets concurrently with online write transactions.
- Multiple workers processing the same queue or data partition.

To simulate accurately, reproduce access scopes, transaction hold times, and key-collision rates. A benchmark updating uniformly random keys may fail to generate the contention seen in a system where a few keys are heavily hammered.

Similarly, not all read queries are independent. A business flow may read data and use the result to drive the next statement. Preserving this sequence captures real dependencies and transaction duration. Simply replaying isolated SQL statements strips out transaction semantics, lock ordering, and commit/rollback effects.

## 6. Choosing a Load-Generation Model

Two common modeling approaches exist:

### Closed Workload Model

A fixed number of users or workers send the next request only after the previous one completes, often with added think time. When the system slows down, each worker completes fewer requests, so the arrival rate drops automatically.

This model suits simulating a fixed pool of sequential sessions or users. However, as the system approaches saturation, arrival rate throttles down alongside response time. Results can mask the volume of requests the system would actually face if external callers kept sending load.

### Open Workload Model

Requests are dispatched according to a schedule or target arrival rate, largely independent of how long prior requests take to finish. For example, the load generator attempts to initiate 200 transactions per second even while some transactions are lagging.

This model suits testing capacity against a defined arrival rate and observing queue buildup when the system falls behind. When the server cannot keep up, track queued, schedule-missed, or rejected requests; never report latency solely for requests that actually started.

| Criterion | Closed Model | Open Model |
| --- | --- | --- |
| Request dispatch | Worker waits for previous request to finish before sending next | Dispatched at a target arrival rate or fixed schedule |
| When system slows down | Send rate drops accordingly | Target arrival rate holds until generator or system hits limits |
| Best suited for | Simulating sequential user/session pools | Testing throughput against arrival rates and queue buildup |
| Interpretation risk | May fail to apply enough pressure as latency climbs | Load generator can overload itself; track both scheduled and actual sends |

Dropping or delaying requests that should have been sent while the system slowed down can make measured latency appear artificially lower than reality; in performance testing this pitfall is known as coordinated omission. Use a load generator capable of recording intended schedule times, actual start times, and completion times, or adjust results using established methods.

## 7. Building a Reproducible Workload Profile

A profile should explicitly document configurations and assumptions so others can rerun it. The example below illustrates an e-commerce workload profile; percentages and numbers must be replaced with real measured figures before evaluation.

```yaml
workload: online_store_peak
duration: 30m
arrival_model: open
target_rate_per_second: 200
transaction_mix:
  search_products: 55
  view_product: 25
  update_cart: 12
  place_order: 6
  background_jobs: 2
data_profile:
  products: 1000000
  customers: 250000
  orders: 5000000
  hot_product_share: 0.05
  hot_product_request_share: 0.60
  tenant_distribution: measured
concurrency:
  checkout_overlap: measured
  background_workers: 8
parameters:
  search_term_distribution: measured
  page_depth_distribution: measured
  order_line_count_distribution: measured
warmup: 5m
measurement_window: 20m
```

This profile records duration, dispatch model, arrival rate, flow mix, data scale, hotness, and parameter distributions. `measured` indicates that values must be populated from observed telemetry; it is not a literal setting understood automatically by tools. When translating the profile into a test harness, map these fields to concrete configurations and version-control both scripts and data-generation seeds.

For reproducibility, also record application version, DBMS version, server configuration, connection pool settings, cache state, data size, data-generation seed, and workload version tag. If any factor changes between two runs, document it to explain differences.

## 8. Workflow for Building a Workload from Real Data

1. **Define the measurement goal.** Clarify the question to answer: how many transactions/second can the system sustain, what is checkout p95, or does a new index reduce I/O for search queries?
2. **Collect activity traces.** Gather request metrics, application logs, query statistics, and transaction telemetry over a representative window. Normalize SQL into patterns and strip secrets and PII before analysis.
3. **Group by business flow.** Link requests to generated SQL statements, capturing sequence, call counts, transaction boundaries, and background tasks.
4. **Estimate ratios and arrival rates.** Compute per-flow shares, time distributions, peak hours, and bursts. Separate request ratios from SQL statement ratios.
5. **Analyze parameters and data.** Identify common/rare values, hot keys, cardinality, column correlations, result sizes, and the working set.
6. **Build the test dataset.** Use anonymized production copies or synthetic data preserving required distributions and relationships. Verify scale and distributions before running load.
7. **Select the dispatch model.** Choose closed or open based on target behavior; specify arrival rates, workers, think time, and how delayed or dropped requests are recorded.
8. **Dry-run and validate the load generator.** Ensure generator hosts have spare CPU, memory, and network; verify they hit the target rate and record sufficient samples.
9. **Execute the workload and capture results.** Record throughput, latency, p50/p95/p99, errors, timeouts, connection counts, active transactions, lock waits, CPU, memory, I/O, and query stats.
10. **Calibrate the profile.** Compare run metrics against real-world behavior. If query ratios, parameter distributions, or contention diverge widely, adjust the profile and rerun.

## 9. Reading Results and Validating Workload Representativeness

A workload does not become representative merely because it drives high CPU or hits a target transactions-per-second number. Compare multiple characteristics of the run against the target system.

| Characteristic to Compare | Verification Question |
| --- | --- |
| Flow mix | Do proportions of search, read, write, and background tasks match target operations? |
| Arrival rate | Do requests initiated per second match the profile, including during bursts? |
| Transaction duration | Are step counts, transaction hold times, and wait times comparable? |
| Data distribution | Are cardinality, skew, hot keys, and working set close enough? |
| Error rate | Are business errors, timeouts, deadlocks, and retries captured accurately? |
| Resources | Do CPU, I/O, cache, connections, and queues show expected pressure patterns? |
| Latency | Are p50, p95, p99 distributions per transaction group reasonable relative to baseline? |

Every metric in a test environment need not match production identically; the goal is preserving the traits that govern the question under test. For example, when testing an index choice for one query, other flows may be held steady. Yet when stress-testing whole-system capacity, you must reproduce cross-flow interactions and shared-resource contention.

### Preventing the Load Generator from Becoming the Bottleneck

If the load-generator machine runs out of CPU, ephemeral ports, or fails to open enough connections, actual arrival rate drops below the profile. The database will then appear to have spare capacity even though the generator hit its ceiling.

Monitor generator CPU, memory, network, and queues; track scheduled, dispatched, pending, completed, and failed requests. When needed, distribute load across multiple generators and verify that sharding does not alter parameter distributions or transaction ordering.

## 10. Using the Workload to Validate Database Optimizations

Once you have a stable workload, run the exact same profile before and after every change. Examples:

- **Adding or tuning an index:** check p95/p99 and pages read for the target query group; simultaneously measure write duration, index footprint, and maintenance cost.
- **Rewriting SQL:** compare execution plans, estimated/actual rows, call counts, data read volume, and latency under identical parameter distributions.
- **Reducing contention:** hold arrival rate and hot-key distribution constant, then compare lock waits, deadlocks, transaction duration, and throughput.
- **Tuning memory or cache:** hold working set and hot/cold access ratios steady; observe cache hits, physical I/O, and latency percentiles.
- **Tuning connection pools:** hold the arrival-rate profile constant; monitor connection acquisition waits, active connections, and server load.

Do not change multiple factors at once if your goal is isolating the effect of each change. If simultaneous changes are unavoidable, document them clearly and run targeted follow-ups to separate effects where possible.

Before/after runs must be long enough to collect representative samples, include consistent warm-up phases, and apply comparable load conditions. Compare throughput, errors, timeouts, and non-target transaction groups too, catching cases where speeding up one flow degrades another.

## 11. Common Mistakes

- **Replaying a single SQL statement repeatedly.** This misses transactions, business ordering, contention, and the application's true read/write mix.
- **Sampling parameters uniformly at random.** Real data is skewed; omitting hot keys hides contention and inflates cache effectiveness.
- **Using an overly small dataset.** Everything fitting in cache makes I/O and access plans diverge sharply from production.
- **Configuring only virtual user counts.** That number does not specify actual arrival rate, especially when response times shift.
- **Omitting transactions and think time.** This skews concurrency, lock-holding duration, and connection pool pressure.
- **Conflating business flow ratios with SQL statement ratios.** One transaction can generate many queries; state the denominator clearly.
- **Failing to monitor the load generator.** A saturated generator sends fewer requests to the database than planned.
- **Anonymizing data while destroying distributions.** Altering hot keys, relationships, or cardinality renders the workload unrepresentative.
- **Comparing two runs under mismatched conditions.** Different caches, data, versions, configs, or arrival rates invalidate optimization conclusions.

## 12. Pre-Run Checklist

- [ ] Clearly defined the performance question to answer and the relevant transaction groups.
- [ ] Documented business flows with operation ordering and transaction boundaries.
- [ ] Recorded ratios by business transaction and generated SQL operation counts.
- [ ] Specified arrival rate, concurrency, think time, and temporal variations.
- [ ] Verified dataset scale, cardinality, skew, correlations, and working set.
- [ ] Simulated hot keys and contentious access patterns where critical.
- [ ] Selected an open/closed model matching measurement goals and understood its limits.
- [ ] Confirmed load-generator capacity and dedicated telemetry.
- [ ] Recorded versions, configurations, data seeds, warm-up duration, and measurement window.
- [ ] Captured throughput, latency percentiles, errors, timeouts, and resource metrics for analysis.
- [ ] Ensured the exact same profile can be rerun for before/after optimization comparisons.

## Conclusion

Building a representative workload begins with business flows and ends with a reproducible profile. The profile must capture transaction mix, arrival rate, concurrency, parameter distributions, data scale and skew, access ordering, and temporal variations. Only when these traits match target operations can measurements pinpoint true bottlenecks across SQL, indexes, locks, I/O, memory, and connections. Keep the workload consistent when comparing before and after optimizations, and track latency, throughput, errors, and side-effect costs across all other flows.
