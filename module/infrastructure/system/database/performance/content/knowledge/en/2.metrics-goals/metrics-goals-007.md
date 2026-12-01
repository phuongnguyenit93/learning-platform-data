# Establishing Service Level Objectives (SLOs) and Latency Budgets for Databases

## Why Does a Database Need Its Own SLO?

A database can stay online, accept connections, and raise zero critical errors while the application relying on it becomes so slow that users cannot continue their work. Conversely, an individual query might take several seconds with negligible impact if it is an overnight reporting job. Consequently, monitoring only CPU, disk space, or process status is insufficient for assessing service quality.

A Service Level Objective (SLO) translates quality expectations into a measurable target over a defined time window. For databases, an SLO typically specifies the rate of successfully completed operations, latency for read or write operations, and sometimes availability or data freshness. SLOs help operations teams answer three questions: which operations matter to users, what level of slowness is acceptable, and when performance work must take priority.

A latency budget is the maximum share of time allocated to a single component out of total processing time. The database is usually just one leg of a request's path: the application acquires a connection, sends a statement, waits on locks, executes the query plan, receives data, and continues processing. Without dedicating a clear budget to this leg, a single query can consume nearly the entire time allowance of the whole request.

SLOs and latency budgets are part of service performance management. They guide measurement, metric selection, execution plan inspection, statistics analysis, SQL and index tuning, identifying transaction contention, diagnosing I/O or memory bottlenecks, and verifying post-change outcomes.

## Distinguishing SLA, SLO, and SLI

These three terms are related yet serve distinct purposes:

| Term | Meaning | Database Example |
|---|---|---|
| SLI (Service Level Indicator) | A metric reflecting actual service quality | Percentage of read queries completing in 80 ms or less |
| SLO (Service Level Objective) | The target to achieve for an SLI over a time window | At least 99% of eligible read operations complete within 80 ms over 28 days |
| SLA (Service Level Agreement) | A formal commitment to customers or stakeholders, often with consequences upon breach | Contractual availability commitment and credit/remedy mechanism if missed |

An SLO is an internal operational target or an agreed target across teams. An SLA is a binding commitment to service consumers. Do not automatically treat every SLO as an SLA.

A good SLI must clearly define the measured event, unit, data source, scope, and time window. For instance, "the database must be fast" is not an SLI; "the proportion of online read requests completing within 80 ms, measured from when the data access layer sends the command until full results are received" is an actionable definition.

## Choosing SLIs That Reflect Real Experience

### Latency

Latency is the time an operation takes to complete. Never rely solely on average time (mean). If 99 queries take 10 ms and one query takes 2 seconds, the average can still look fine while a real user waits far too long. Observe the latency distribution, especially percentiles:

- p50 is the latency within which half of operations complete.
- p95 is the threshold not exceeded by 95% of operations.
- p99 helps expose the slow tail, often tied to contention, skewed data queries, I/O, or queuing.

Percentiles must be computed from histograms or sufficiently granular observations. Never average per-server p95 values to derive a cluster-wide p95; that aggregation does not represent the true distribution. With histograms, merge buckets first and then compute percentiles over the combined data.

To verify an SLO like "99% of operations take no more than 80 ms," measure the fraction of events within the threshold directly. p95 is useful for dashboards and diagnostics, yet p95 alone does not prove a 99% target is met.

### Success Rate and Availability

An operation returning a valid result within the allowed time counts as good. Connection errors, execution errors, cancellations due to timeouts, or failures to acquire a connection from the pool must normally be counted as bad events if they impact user requests. Do not exclude timeouts from the denominator simply because they lack a completion duration; doing so makes the metric look artificially healthy.

You can define two separate SLIs:

1. **Success rate:** successfully completed operations divided by total eligible operations.
2. **Latency compliance rate:** operations completed within the chosen threshold divided by total eligible operations.

Or define a single "good" event combining both conditions: the operation must succeed and complete below the threshold. Either way, explicitly document how timeouts, client-initiated cancellations, retries, and application-side errors are counted so teams do not interpret them differently.

### Supporting Metrics to Explain Root Causes

The following metrics should not replace user-experience SLIs, yet they help explain why an SLO was breached:

- Connection pool wait time and count of requests waiting for a connection.
- Lock wait time, deadlocks, open transaction count, and transaction duration.
- SQL execution time, rows read/returned, table scans, and disk page reads.
- Storage IOPS, throughput, read/write latency, and I/O queue depth.
- Working memory, cache hit ratio, memory pressure, and disk spill activity.
- CPU, active sessions, queues, retry counts, and timeout rate.

Low CPU does not mean the database is free of bottlenecks: sessions may be waiting on locks or I/O. A high cache hit ratio does not prove every query is fast either. Always correlate metrics with operation types and request timestamps.

## Defining SLO Scope

Do not lump all queries into a single SLO. Interactive screen-serving reads, order writes, aggregate reports, and maintenance jobs have different requirements. Grouping them together lets high-volume fast queries mask a slow critical query group.

Group workloads by characteristics and criticality, for example:

| Workload Group | Examples | Suitable SLIs |
|---|---|---|
| Interactive reads | Profile lookup, list browsing, status check | Read completion rate under threshold; p95/p99 |
| Transactional writes | Order creation, balance update, payment confirmation | Write success rate and commit latency |
| Background queries | Synchronization, queue processing, data aggregation | Completion duration, throughput, queue lag |
| Analytical reports | Daily reports or multi-table queries | Completion duration by priority tier, impact on online traffic |

SLO scope must specify the cluster or service, operation types, tenant or partition if applicable, measurement start and end points, evaluation window, and exclusions. Only exclude events genuinely outside the service's responsibility and agreed upon in advance; never alter exclusion rules retroactively after an incident.

In particular, distinguish **database server-side latency** from **application-observed latency**. Application-side duration can include pool wait, network, driver overhead, statement transmission, lock waits, execution, result streaming, and deserialization. A database SLO may track server-side execution time, while the latency budget for a data call in the application must account for all waits along that path.

## Setting Evidence-Based Targets

A useful target must be ambitious enough to drive improvement while remaining grounded in real needs and operational capabilities. Build targets using the following process:

1. **Identify experiences to protect.** Find operations whose latency directly governs screen, transaction, or API response times.
2. **Measure current baseline.** Collect data representative of peak hours, end-of-day runs, closing cycles, and traffic bursts. Observe at least one meaningful load cycle; if the system has seasonality, observe long enough not to miss patterns.
3. **Choose meaningful thresholds.** Base them on end-to-end system response times, user expectations, timeout limits, and business needs. Do not pick a threshold merely because current numbers already hit it easily.
4. **Select target percentages and windows.** For example, 99% over 28 days or 99.9% over 30 days. Longer windows evaluate stability; shorter windows help catch recent regressions.
5. **Verify feasibility.** Cross-check against current distributions, forecasted traffic, headroom, hardware limits, and optimization cost.
6. **Agree on measurement and ownership.** Document telemetry sources, SLI calculation queries, owners, and actions when error budgets burn rapidly.

An illustrative starter target set for a transactional system might be:

- Interactive reads: at least 99% of read operations succeed within 80 ms over a 28-day window.
- Transactional writes: at least 99% of write operations commit successfully within 150 ms over a 28-day window.
- Availability: at least 99.95% of eligible requests receive a successful response within the specified timeout.

These are purely illustrative examples showing phrasing. Thresholds like 80 ms, 150 ms, and target percentages are not universal standards across all DBMSs or applications. Calibrate them to your workload, deployment topology, dataset size, and service expectations.

## Allocating the Latency Budget

### From API Target to Database Allocation

Suppose an API must respond within 400 ms at p95. The team can establish an engineering budget along the processing path as follows:

| Path Component | Illustrative Budget |
|---|---:|
| Application processing | 90 ms |
| Database calls | 180 ms |
| Other dependent services | 70 ms |
| Buffer for variance and uncategorized overhead | 60 ms |
| **Total** | **400 ms** |

Within the 180 ms allocated to database calls, the team can break it down further:

| Data Call Component | Illustrative Budget |
|---|---:|
| Connection pool wait | 20 ms |
| Network and driver | 15 ms |
| Lock or transaction wait | 25 ms |
| Statement execution | 100 ms |
| Result transfer and reading | 20 ms |
| **Total** | **180 ms** |

These figures serve as design budgets to coordinate work, not a statistical proof that adding each leg's p95 equals the overall API p95. The percentile of a sum of durations depends on individual distributions and correlations between stages; per-component p95 values cannot be mechanically summed to infer overall request p95. Measure both end-to-end latency and individual spans, then validate under realistic load.

Budgets require headroom. If every component is permitted to consume its entire allocation in every situation, a minor load uptick can push the whole system past its goal. Headroom also absorbs network jitter, background job schedules, and shifts in data distribution.

### Setting Thresholds by Operation Type

A primary-key lookup returning one row may have a very tight budget. A multi-condition search, paginated listing, or aggregation query may require a different threshold. Never set one overly broad timeout and treat it as an SLO.

Maintain a budget table organized by query fingerprint or business group:

| Operation Group | Threshold to Monitor | Diagnostic Question |
|---|---|---|
| Primary-key read | Low, steady threshold | Is it using the right index and fetching only the expected row count? |
| Paginated list read | Threshold scaled by page size | Is it scanning or sorting too many rows? |
| Single-record write | Commit threshold | Is it waiting on locks, constraints, or synchronous I/O? |
| Multi-record update | Threshold scaled by batch size | Is the transaction holding locks too long or creating write bursts? |
| Aggregate report | Scheduled completion target | Is it competing for resources with interactive traffic? |

If an API makes multiple sequential database calls, the API's total DB budget must cover every call along the critical path. If calls run in parallel, critical-path duration typically governs wait time, yet you must still account for the aggregate load they place on the database.

### Timeouts, Retries, and Budgets

A timeout is the wait limit for a single operation; an SLO is a quality target across a set of operations over a time window. Timeouts that are too long hold connections and resources during overload. Timeouts that are too short cancel valid operations during minor traffic spikes.

Align timeouts with the call's budget and the remaining time of the parent request. Propagating deadlines from the API layer down to the data access layer prevents a query from continuing to run after the user has already timed out. When retrying, cap attempts, apply backoff with jitter where appropriate, and ensure operations are safely idempotent. Retries must not amplify load into an overload loop; every retry attempt also consumes the original request's latency budget.

## Measuring and Implementing SLIs

### Recording Histograms with Controlled Grouping

Record latency histograms by operation type or normalized query group. Avoid tagging metrics with raw SQL text, parameter values, user IDs, or transaction IDs: high-cardinality labels inflate monitoring costs and risk exposing sensitive data. Use controlled query fingerprints, operation names, or business groups instead.

The example below illustrates computing the fraction of read operations completing within 80 ms from a Prometheus histogram. Adjust metric names and labels to match your actual system:

```promql
sum(rate(db_operation_duration_seconds_bucket{
  workload="interactive_read",
  le="0.08"
}[5m]))
/
sum(rate(db_operation_duration_seconds_count{
  workload="interactive_read"
}[5m]))
```

The resulting value is the proportion of operations falling in the bucket at or below 0.08 seconds over the sampling range. To evaluate a 28-day SLO, compute the ratio over total events across the full window or use a storage/query backend supporting long windows; never take a simple average of 5-minute ratios if traffic varies significantly across intervals.

To observe p95, you can use:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(db_operation_duration_seconds_bucket{
      workload="interactive_read"
    }[5m])
  )
)
```

The `_count` metric must count the exact same set of eligible operations as the histogram. If timeouts or errors are excluded from the duration histogram, record them separately and ensure the SLI formula includes them in the denominator per documented rules. For a combined success-and-latency SLI, the numerator includes only operations that both succeeded and met the latency threshold.

### Combining Application and Database Metrics

Application telemetry shows how long users actually waited. Distributed traces can separate connection pool waits, SQL calls, and dependent services. Database server metrics isolate execution time, lock waits, I/O, cache behavior, and resource utilization. Combining these sources pinpoints where budget is being spent.

For each critical operation group, capture at minimum:

- Total operations and counts of successes, timeouts, and errors.
- Latency histogram, compliance rate within threshold, p50, p95, and p99.
- Pool wait time, lock wait time, and execution time if measurable separately.
- Traffic volume, rows read/returned, and fingerprints of top time-consuming queries.
- Deployment markers, configuration changes, schema migrations, and background job runs.

There is no need to store full parameterized SQL statements for every execution. Favor aggregated stats, fingerprints, and controlled trace sampling; protect credentials and sensitive business data in logs.

## Error Budgets and Alerting

If an SLO requires 99% good events over 28 days, the remaining 1% is the error budget. With 1,000,000 eligible operations in that window, the budget allows 10,000 operations to miss the criteria. If the SLO is 99.9%, the budget shrinks to 1,000 operations. Error budgets help teams quantify risk and decide whether to ship feature changes or dedicate engineering time to reliability.

Budget burn rate matters more than a single isolated alert. A few abnormally slow minutes might not breach the monthly SLO yet, but if the budget consumption rate far exceeds the sustainable pace, the team needs to investigate early. Alert on burn rate across multiple windows: short windows detect active severe incidents, while long windows prevent overreacting to brief blips.

For example, if a 99% SLO allows 1% bad events, a burn rate of 5 means bad events are occurring at 5 times the average rate sustainable for the budget. Tune thresholds and alert durations to traffic volume, criticality, and on-call responsiveness. Under low traffic, a handful of errors can make percentages swing wildly; inspect both absolute counts and percentages.

When the error budget nears exhaustion, teams can pause risky releases, throttle background jobs, restrict expensive queries, or prioritize root-cause fixes. When ample budget remains, teams can spend part of it on controlled changes aimed at improving features or performance. Decisions should rest on real service impact, not just a single color on a dashboard.

## Using SLOs to Investigate and Improve Performance

When an SLI breaches its threshold, identify the affected operation group, time window, and consumed budget component before changing configurations.

1. **Check the blast radius.** Determine whether reads or writes are affected, cluster-wide or a single node, all tenants or one data slice, peak hours only or continuously.
2. **Break down wait time.** Compare pool wait, network, locks, execution, and result transfer. If pool wait is high, blindly raising max connections can overload the database further.
3. **Locate top contributing queries.** Use fingerprint statistics to find queries with high total time, high frequency, or anomalous latency. High total time may stem from high call volume; high per-call latency points toward plan or data issues.
4. **Inspect execution plans.** Check scan types, join order, row estimates, sorts, spills, and index usage. Use appropriate statistics to spot misestimates. When running `EXPLAIN ANALYZE`, remember the query actually executes; exercise special caution with writes or queries with side effects.
5. **Check contention and resources.** Cross-reference lock waits, deadlocks, transaction duration, I/O latency, cache misses, memory pressure, and CPU. A query with a great plan can still be slow if blocked by another transaction or storage device.
6. **Make hypothesis-driven changes.** Specify which change is expected to reduce which time component—for example, adding a suitable index to reduce rows read, rewriting SQL predicates to avoid broad scans, shortening lock hold times, or separating reporting jobs from interactive load.
7. **Re-measure under equivalent conditions.** Compare the same operation group, threshold, traffic, and representative window. Track p95/p99, compliance rate, errors, CPU, I/O, memory, and write impact. Improvement in one metric must not come at the cost of severe regression in another.

SLOs tell you whether the service meets expectations; they do not automatically point to the cause. To fix the right issue, connect targets with query statistics, execution plans, data access mechanisms, and resource states at the exact time the issue occurred.

## End-to-End Example: Order Lookup API

An order lookup API has a p95 response target of 400 ms. Through distributed traces, the team notices database call p95 rose from 90 ms to 230 ms, while application processing and downstream services stayed nearly flat. The interactive read SLO requires 99% of operations to complete within 80 ms at the data layer, so the error budget begins burning.

The team checks per-fingerprint histograms and discovers an order-list query with sharply elevated p99 latency. Its execution plan shows the query scanning many rows and then sorting before returning a small page. Estimated row counts diverge widely from actual rows. The team reviews filter predicates and sort order, adjusts a composite index to match the query pattern, and updates table statistics as required by the DBMS.

After the change, the team re-runs representative load and observes:

| Metric | Before Tuning | After Tuning |
|---|---:|---:|
| Data call p50 | 35 ms | 22 ms |
| Data call p95 | 230 ms | 68 ms |
| Data call p99 | 620 ms | 145 ms |
| Operations within 80 ms | 94.2% | 99.3% |
| Average CPU | 48% | 51% |

These figures merely illustrate the evaluation approach. The team must still inspect write latency, index maintenance cost, storage footprint, peak-hour latency, and impact on other queries. Only when SLIs are measured over a sufficiently representative window and side effects stay within limits is the change considered a reliable service improvement.

## Common Pitfalls

- **Looking only at averages:** conceals the slow tail and impacted critical operations.
- **Using one target for all workloads:** lets fast queries mask slow ones or judges background jobs unfairly.
- **Measuring only the server while ignoring the application:** misses pool wait, network, driver overhead, and result transfer.
- **Excluding timeouts from the denominator:** manufactures a falsely healthy SLI right when the service is failing.
- **Summing per-stage p95 values:** produces a statistically invalid number; measure end-to-end and use component budgets as design tools.
- **Setting timeouts equal to the SLO:** confuses a per-call cutoff with an aggregate compliance ratio over an event set.
- **Optimizing one query without checking overall load:** new indexes, retries, or larger pools can improve one group while increasing write overhead, I/O, or contention elsewhere.
- **Failing to re-measure after changes:** leaves the team unsure whether the gain is real, sustainable, or introduced regressions.

## Checklist for Establishing Database SLOs

- [ ] Identified user-critical operations and workload groups.
- [ ] Defined SLIs, start/end boundaries, denominators, and timeout/error counting rules.
- [ ] Collected histograms and traffic volumes under representative conditions.
- [ ] Selected evidence-based latency thresholds, target percentages, and evaluation windows.
- [ ] Allocated budget across pool wait, network, lock wait, execution, and result transfer.
- [ ] Aligned timeouts/deadlines and retry policies with the budget.
- [ ] Tracked error budgets, burn rates, and diagnostic root-cause metrics.
- [ ] Linked SLIs to query statistics, execution plans, I/O, memory, and transaction contention.
- [ ] Re-measured after every change and checked impact on other workload groups.

A well-crafted SLO creates a shared language across application developers, DBAs, and operations. Once targets, measurement methods, and latency budgets are aligned, teams can prioritize optimizations by service impact, verify results quantitatively, and detect early when performance begins drifting away from expectations.
