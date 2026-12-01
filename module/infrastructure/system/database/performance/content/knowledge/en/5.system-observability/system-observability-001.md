# Collecting Slow Query Logs and Query Pattern Statistics

To optimize database performance, you first need to know which queries are running, how often they run, which resources they consume, and under what conditions they are slow. A query with a very long execution time that runs only once a week may have less impact than a query that takes a few milliseconds but is called tens of thousands of times per minute. Conversely, a group of queries with a good average time can still produce very high p99 latency for some users.

In the **System Observability** chapter, this lesson walks through collecting slow query logs and query pattern statistics. This is part of the performance optimization methodology in the **DATABASE_PERFORMANCE** module, where tuning decisions must be based on workload measurements, execution plans, statistics, and data access mechanisms. Logs let you inspect individual problematic executions; aggregated statistics help identify query groups that consume a large share of time or resources across the overall workload.

The goal is not to collect as many logs as possible. The goal is to produce reliable observability data to pinpoint the right query groups to investigate, correlate them with system load and resources, and then verify changes with before-and-after measurements.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish slow query logs from aggregated query pattern statistics and understand the complementary role of each source.
- Set appropriate slow query logging thresholds aligned with latency targets and system load.
- Explain query fingerprints or digests and how SQL statements with the same structure are grouped together.
- Collect metrics such as call counts, total time, mean time, rows read/returned, I/O, and temporary data.
- Identify per-execution slow queries, high cumulative resource-consuming queries, and queries with parameter-dependent latency anomalies.
- Correlate query data with metrics, traces, execution plans, and workload context.
- Design a safe pipeline for collecting, protecting, storing, and analyzing observability data.

## 1. Which Signals Does Database Performance Observability Need?

Observability is the ability to understand the internal state of a system through the data it emits. For databases, three signal groups are commonly used: logs, metrics, and traces.

| Signal | Question Answered | Example |
|---|---|---|
| Logs | Which specific event occurred? | An SQL statement ran for 2.4 seconds, deadlock error, timeout |
| Metrics | How are the system and query groups behaving over time? | Call counts, total time, CPU, buffer reads, connections |
| Traces | Which components does an application request pass through and where is time spent? | API waiting on pool 80 ms, DB query 40 ms, serialize 10 ms |

These three signal types complement each other. The slow query log shows an individual execution that exceeded a threshold. Query pattern statistics show which SQL pattern consumes the most total time. Traces show whether DBMS time is the main contributor to the latency experienced by users.

For example, an API takes 900 ms. A trace shows the application waited 650 ms for the connection pool, the DBMS executed the SQL in 120 ms, and the remainder was spent on networking and result processing. Looking only at the slow query log might reveal no queries exceeding a 200 ms threshold, while users still perceive the API as very slow. Therefore, the scope of each measurement must be clearly defined.

### 1.1. Slow Query Logs

The slow query log records executions that meet configured conditions, usually based on execution duration or additional criteria such as the number of rows examined. A log entry may contain the SQL statement, duration, user, database, client, rows read or returned, and session information.

Logs are useful for:

- Finding executions that exceed a threshold.
- Comparing individual executions of the same SQL pattern.
- Viewing statements and parameters in their specific context if logging policies permit.
- Detecting anomalous queries, errors, timeouts, or sudden changes.
- Taking a specific execution as a lead to inspect its execution plan and related data.

Slow logs are typically event-level data. If you set the threshold too high, you may miss queries that run frequently yet are moderately slow. If you set it too low, log volume can surge and the act of writing logs itself becomes a significant part of the load.

### 1.2. Query Pattern Statistics

Query pattern statistics group multiple SQL statements with the same structure into one bucket. Literal values are typically normalized or replaced with parameter placeholders so statements like the following are treated as the same pattern:

~~~sql
SELECT status FROM orders WHERE order_id = 1001;
SELECT status FROM orders WHERE order_id = 1002;
SELECT status FROM orders WHERE order_id = 1003;
~~~

The normalized pattern can be represented as:

~~~sql
SELECT status FROM orders WHERE order_id = ?;
~~~

Depending on the DBMS, this mechanism is called a query fingerprint, query ID, or digest. A statistics group typically includes call count, total time, mean time, rows read/returned, temporary table usage counts, or I/O counters.

Statistics help answer:

- Which SQL pattern runs most frequently?
- Which pattern accounts for the largest total DBMS time?
- Which pattern reads far more rows than it returns?
- Which pattern generates heavy temporary data or buffer reads?
- Which pattern has increasing mean or max time over time?

Aggregated statistics usually do not retain full details of individual executions. Some systems only provide mean and maximum values, without p95/p99 per query digest. When percentiles are needed, you need event-level logs, tracing, or a metrics system with histograms.

### 1.3. Why Do You Need Both?

Slow logs and query statistics can yield different priority rankings.

- A reporting query running once for 15 seconds may stand out clearly in the slow log yet contribute little to the total daily time.
- A lookup query taking 4 ms but running 50,000 times can dominate total time even though it rarely appears in the slow log.
- An SQL pattern with a 5 ms mean time that occasionally takes 2 seconds can be masked by the average.

Therefore, use slow logs to find long-tail executions and use pattern statistics to prioritize by total impact.

## 2. Understanding Slow Query Logging Thresholds

### 2.1. Duration Thresholds

The slow query threshold is the duration at or above which an execution is written to the log. The threshold should be based on service objectives, typical latency, workload type, and log processing capacity.

Illustrative examples:

- An interactive lookup API has a p95 target under 100 ms. A 500 ms threshold may miss many queries that already visibly hurt user experience.
- A reporting task has a completion target of 30 seconds. A 100 ms threshold may generate too many unnecessary logs.
- A group of background batch queries may need a separate threshold or be observed via per-job metrics.

There is no single threshold value that fits every system. Start from latency targets and baselines, then adjust according to log rate, generated data volume, and investigation capacity.

### 2.2. Thresholds Are Not SLAs

A query not appearing in the slow log does not mean it always meets its SLA. If the threshold is set to 500 ms, every 300 ms execution will not be logged under that duration condition. Similarly, a query may take 20 ms inside the DBMS while the request is still slow due to pool wait, networking, or client-side data processing.

Use different thresholds for different purposes:

- Slow log threshold to record executions that need inspection.
- Latency histograms to track p50/p95/p99.
- Service alerts to detect SLO violations.
- Resource thresholds to detect CPU, I/O, memory, or connection saturation.

### 2.3. Sampled Logging and Sampling

Some DBMSs support probabilistic logging or sample-rate limits alongside duration thresholds. Sampling helps reduce log volume under high load, but can miss rare events. When using sampling, explicitly record the sampling rate and do not interpret the count of captured log entries as the true total execution count without adjustment.

A common approach is to keep aggregated statistics running continuously while enabling the slow log at a meaningful threshold. During an incident investigation, you can temporarily lower the threshold or increase sampling for a bounded time window, then return the configuration to the established operational setting.

## 3. Choosing What Information to Record in the Slow Query Log

A useful log entry needs enough data to answer who ran it, where it ran, which query pattern it was, when it happened, and how long it took. Depending on the DBMS, fields may include:

| Field | Purpose |
|---|---|
| Timestamp | Identify when it occurred and correlate with load spikes |
| Database/schema | Identify the data scope |
| User/role | Identify the executing account |
| Application name/client | Distinguish which service or job issued the SQL |
| Session/process ID | Correlate events within the same session |
| Query ID/digest | Group executions of the same pattern |
| Duration/elapsed time | Evaluate execution duration |
| Rows examined/read | Estimate the amount of data the DBMS had to inspect |
| Rows returned/sent | Know the volume of result data |
| Lock/wait information | Identify wait times if provided by the DBMS |
| Error/SQL state | Analyze errors and retries |
| Plan identifier | Correlate with the execution plan if supported by the system |

Not every DBMS logs all of the fields above. Some fields are computed at the application tier, while others only appear in statistical analysis tools. Do not assume a universal log format across all products.

### 3.1. Distinguishing Execution Time and Response Time

Elapsed time inside the DBMS may include resource wait times tracked by the DBMS, but usually excludes the time the application spent waiting for a connection pool slot before sending the SQL. It can also differ from the time it takes the client to finish reading the results.

During an investigation, verify:

- Does the clock start when the application calls the driver, when the DBMS receives the statement, or when execution begins?
- Does the clock stop when the DBMS finishes, when the first row is sent, or when the client reads the entire result?
- Is parse/plan time included in the measurement?
- Is lock wait time included in elapsed time?
- Is a slow client consuming data slowly and causing backpressure on the DBMS?

Different definitions lead to invalid comparisons. Document the measurement scope clearly in dashboards and runbooks.

### 3.2. SQL Statements and Parameters

Logs can record normalized SQL statements or actual statements. Actual statements help reproduce issues, but literal values may contain emails, phone numbers, tokens, payment data, or personal information. Some DBMSs or drivers also provide options to log bind parameter values.

Before enabling parameter logging, identify what sensitive data may appear and review your organization's retention policies. Prefer fingerprints and anonymized or bucketed parameters when sufficient for investigation. Never put passwords, tokens, or customer data into dashboards and tickets.

## 4. Grouping SQL Statements by Query Fingerprint or Digest

### 4.1. Normalizing SQL Statements

A query fingerprint represents the structure of a statement rather than individual literal values. For example:

~~~sql
SELECT * FROM users WHERE email = 'a@example.test';
SELECT * FROM users WHERE email = 'b@example.test';
~~~

Can be grouped into the same pattern:

~~~sql
SELECT * FROM users WHERE email = ?;
~~~

Depending on the parser, normalization may handle literals, whitespace, formatting, comments, or syntactic constructs. Fingerprinting is not always perfect: two SQL statements with different semantics or plans may be grouped together, while two similar statements may receive different IDs across DBMS versions.

### 4.2. Benefits of Pattern-Based Statistics

Grouping avoids having to read millions of individual log lines. Instead of inspecting each `order_id`, operators can see which key-based order lookup pattern ran 800,000 times, how much total time it took, and how many pages it read.

A conceptual statistics table might look like this:

| Fingerprint | Calls | Total time | Mean time | Rows examined | Rows returned |
|---|---:|---:|---:|---:|---:|
| Q1: key lookup | 800,000 | 3,200 s | 4 ms | 800,000 | 800,000 |
| Q2: customer history | 40,000 | 8,000 s | 200 ms | 18 million | 2 million |
| Q3: summary report | 120 | 1,800 s | 15 s | 90 million | 60,000 |

The figures above are illustrative only. They show that Q2 has the highest total time even though its mean time is lower than Q3; Q1 runs very frequently and still needs monitoring. Rows examined being much larger than rows returned may suggest excessive reading, though you must inspect the execution plan and query semantics before drawing conclusions.

### 4.3. Query IDs Can Change

Some systems generate query IDs from internal structures, parser versions, schemas, or other metadata. A query ID can change after an upgrade, a query structure change, or a configuration change. When storing long-term data, also keep the normalized query text, database/schema, application name, and DBMS version so entries remain reconcilable.

Do not use a query ID as a permanent business identifier. It is a grouping key useful only within the scope of the mechanism and version that generated it.

### 4.4. One Fingerprint Can Hide Parameter Differences

The same SQL pattern can run fast for a customer with 5 orders and slowly for a customer with 5 million orders. Aggregated statistics can make the average look normal while one parameter bucket experiences very high latency.

When skew analysis is needed, store or sample anonymized parameter characteristics such as:

- Selectivity bucket: very small, medium, very large.
- Time-range size.
- Tenant or partition bucket, if it does not reveal identity.
- Estimated row count or actual row count.
- Plan ID or distinct plan indicators.

The goal is to keep enough information to distinguish behavior without storing personal data or secret values.

## 5. Collecting Query Pattern Statistics

Pattern statistics are typically cumulative counters starting from DBMS startup, the last reset, or the time the statistics module was enabled. You must know the lifecycle of the metrics before comparing them.

Common metrics:

| Metric | Meaning | Usage |
|---|---|---|
| Calls/count | Number of executions | Find high-frequency queries |
| Total execution time | Total time across executions | Find groups consuming the most time |
| Mean/average time | Average time per execution | Compare typical cost |
| Min/max time | Minimum/maximum time | Spot variability, though max is easily skewed by outliers |
| Rows examined/read | Number of rows inspected or read | Find read-heavy queries |
| Rows returned/sent | Number of rows returned | Compare rows read against result size |
| Shared buffer hits/reads | Page accesses served from cache or read into buffers | Evaluate memory pressure and I/O |
| Temp reads/writes | Temporary data reads/writes | Detect sort/hash spills |
| Sort rows / temp tables | Sorting work or temporary tables | Find queries doing heavy intermediate processing |
| Errors/retries | Errors and retry attempts | Detect instability or contention |

Field names and definitions vary across DBMSs. For example, MySQL's rows examined is not necessarily an exact equivalent of actual rows in a PostgreSQL execution plan. Read the documentation for the deployed version and keep interpretations consistent.

### 5.1. Calls, Total Time, and Mean Time

If a pattern has 100,000 calls and a 3 ms mean time, cumulative execution time is roughly 300 seconds over the measurement window. Another pattern running 10 times at 10 seconds each totals 100 seconds. The first pattern may be the higher optimization priority if total resource consumption is the main criterion.

Basic formulas:

~~~text
total execution time ≈ calls × mean execution time
mean execution time ≈ total execution time / calls
~~~

If the DBMS provides total time directly, use that figure instead of computing it from a rounded mean. For parallel queries or overlapping executions, total query time is not wall-clock uptime of the system; it is the accumulated execution time as defined by the DBMS.

### 5.2. Averages Cannot Replace Percentiles

Mean time helps compare average cost, but it does not show latency distribution. A group with 99 executions at 2 ms and one execution at 2 seconds has a mean of about 22 ms; that number reveals neither the experience of most users nor the worst-case latency.

To track tail latency, use histograms or event-level telemetry at the application/DBMS layer when available. When a DBMS only provides min, max, and mean per digest, do not infer p95/p99 from those fields.

### 5.3. Cumulative Counters and Interval Measurements

If a total time counter currently reads 10,000 seconds, that number may have accumulated over many days. To know the consumption rate over the last 5 minutes, take two snapshots and compute the difference:

~~~text
delta_calls = calls_snapshot_2 - calls_snapshot_1
delta_time  = total_time_snapshot_2 - total_time_snapshot_1
interval_mean = delta_time / delta_calls
~~~

Compute `interval_mean` only when `delta_calls` is greater than 0. If the DBMS resets statistics, restarts, or drops objects during the measurement interval, differences can become negative or incomparable. Dashboards should mark reset timestamps and valid intervals.

### 5.4. Reading Many Rows While Returning Few

A query pattern may read 200,000 rows yet return only 5 rows. This suggests inspecting filter predicates, index access, statistics, and the execution plan. For aggregations, this ratio may be normal; distinguish query types before judging.

## 6. PostgreSQL Example: Slow Statement Log and pg_stat_statements

The examples in this section are for PostgreSQL. Parameter names, privileges, and certain statistics columns may differ by version. Check the documentation for the exact running version before applying configuration changes.

### 6.1. Logging Statements Exceeding a Threshold

An example configuration in postgresql.conf:

~~~conf
# Log statements whose execution time exceeds 250 ms.
log_min_duration_statement = 250ms

# Add context to correlate logs with sessions and applications.
log_line_prefix = '%m [%p] db=%d user=%u app=%a '

# Sampling log options available in some PostgreSQL versions.
# Check feature support and configuration units for your version.
# log_min_duration_sample = 500ms
# log_statement_sample_rate = 0.1
~~~

After changing settings, some parameters require a configuration reload, while others may require a restart. Check `pg_settings` and your environment's configuration deployment procedure. Do not assume every change takes effect immediately.

You can check the currently effective values:

~~~sql
SELECT name, setting, unit, source, pending_restart
FROM pg_settings
WHERE name IN (
  'log_min_duration_statement',
  'log_line_prefix',
  'log_min_duration_sample',
  'log_statement_sample_rate'
)
ORDER BY name;
~~~

If your version does not support a parameter in the list, the query may not return a row for it or the configuration may be invalid depending on how it is referenced. Only configure parameters supported by the version in use.

### 6.2. Collecting Statistics by Query ID

`pg_stat_statements` is a PostgreSQL extension that provides aggregated statistics for executed statements. The extension must be added to `shared_preload_libraries` and installed in the database following version-specific instructions. Preload changes typically require a DBMS restart; do not modify them ad hoc during peak hours without an operational plan.

An illustrative query on modern versions:

~~~sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_read,
    temp_blks_written,
    query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Timing columns such as `total_exec_time` and `mean_exec_time` may have different names in older versions. Some columns or statistical behaviors also depend on the extension version. Confirm the actual view schema before adding the query to a dashboard.

How to interpret:

- calls: number of times the query pattern was executed.
- total_exec_time: accumulated total execution time.
- mean_exec_time: average execution time.
- rows: accumulated result row count as recorded by the extension.
- shared_blks_hit: number of times blocks were found in shared buffers.
- shared_blks_read: number of blocks that had to be read into shared buffers.
- temp_blks_read and temp_blks_written: temporary block read/write activity.

`shared_blks_read` does not necessarily mean every block had to be read from a physical device; the operating system or storage layer may have its own cache. Cross-check against system I/O metrics.

### 6.3. Computing Metrics Over an Interval

You can take periodic snapshots and calculate deltas in your metrics collection system. If querying twice directly, preserve the same statistics identifiers and handle resets. Do not clear statistics merely to make a dashboard easier to read, because resetting destroys baselines and disrupts ongoing investigations.

For example, view the reset timestamp and statistics state:

~~~sql
SELECT stats_reset
FROM pg_stat_statements_info;
~~~

The info view and column names may vary by version. Record the reset timestamp alongside the snapshot collection timestamp.

### 6.4. Correlating with Execution Plans

After identifying a query ID with high total time or high block reads, take the normalized SQL and select representative parameters to inspect the execution plan. In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` actually executes the query; use it only when the execution and resulting load are acceptable. For write statements, it can modify data. Use a test environment or an appropriate safe approach before running it.

## 7. MySQL Example: Slow Query Log and Performance Schema

The following examples are for MySQL. Versions, privileges, and configuration methods may vary; verify in your deployed environment.

### 7.1. Enabling the Slow Query Log

An example configuration in the MySQL configuration file:

~~~ini
[mysqld]
slow_query_log = ON
long_query_time = 0.25
log_output = FILE
min_examined_row_limit = 100
~~~

`long_query_time` is typically measured in seconds. In this example, a statement must exceed 0.25 seconds and examine at least 100 rows to satisfy both conditions. Appropriate values depend on the workload. You can use `SHOW VARIABLES` to check active settings:

~~~sql
SHOW VARIABLES
WHERE Variable_name IN (
  'slow_query_log',
  'long_query_time',
  'log_output',
  'min_examined_row_limit'
);
~~~

Some environments enable logging via administrative statements instead of configuration files. Follow your organization's configuration change procedures and administrative privileges.

The `log_queries_not_using_indexes` option can produce very large log volumes, because some queries legitimately scan small tables or read most of a table. Do not enable this option mechanically; if used for investigation, time-box it and monitor log disk usage.

### 7.2. Viewing Statistics by Digest

MySQL Performance Schema includes tables that aggregate statements by digest. An illustrative query:

~~~sql
SELECT
    SCHEMA_NAME,
    DIGEST,
    DIGEST_TEXT,
    COUNT_STAR,
    ROUND(SUM_TIMER_WAIT / 1000000000, 2) AS total_ms,
    ROUND(AVG_TIMER_WAIT / 1000000000, 2) AS avg_ms,
    ROUND(MAX_TIMER_WAIT / 1000000000, 2) AS max_ms,
    SUM_ROWS_EXAMINED,
    SUM_ROWS_SENT,
    SUM_CREATED_TMP_DISK_TABLES,
    SUM_SORT_ROWS
FROM performance_schema.events_statements_summary_by_digest
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
~~~

In MySQL Performance Schema, timers are typically expressed in picoseconds; dividing by 1,000,000,000 converts picoseconds to milliseconds. Verify field definitions for your specific version.

Key fields:

- DIGEST and DIGEST_TEXT: identifier and normalized text of the query pattern.
- COUNT_STAR: aggregated number of executions.
- SUM_TIMER_WAIT: total wait/execution time measured by the Performance Schema timer.
- AVG_TIMER_WAIT, MAX_TIMER_WAIT: average and maximum time.
- SUM_ROWS_EXAMINED, SUM_ROWS_SENT: number of rows examined and sent.
- SUM_CREATED_TMP_DISK_TABLES: number of on-disk temporary tables created.
- SUM_SORT_ROWS: number of rows processed in sort operations according to statistics.

Table and field names may vary across versions or Performance Schema configurations. If the table has no data, verify that the required consumers/instruments are enabled and that the digest storage limit is adequate.

### 7.3. Resets and Statistics Lifecycle

Summary tables may be reset when the DBMS restarts or when an administrator performs a truncate/reset operation according to Performance Schema mechanisms. Before resetting, export a snapshot if history needs to be preserved. Do not compare two intervals if one had an unmarked reset.

## 8. Analyzing Data: Finding Queries to Prioritize

Once you have slow logs and query statistics, do not rank only by the longest duration. Use multiple perspectives.

### 8.1. Top by Total Time

Total time finds SQL patterns consuming the most DBMS time over the measurement interval. It is well suited for prioritizing query groups with high cumulative impact.

A pattern running very frequently for just a few milliseconds each time can still rank at the top. Optimizing this pattern can yield substantial overall gains.

### 8.2. Top by Mean or Max Time

Mean time helps find patterns with high per-execution cost. Max time can point to an anomalous execution, though it is very sensitive to outliers. Open the corresponding slow log or trace to inspect timestamp, parameters, plan, and load.

Do not infer p95 from max or mean. If percentiles are needed, use histograms or per-execution data.

### 8.3. Top by Rows Examined/Read and Excessive Read Ratios

A query pattern may read 200,000 rows yet return only 5 rows. This suggests examining filter predicates and access paths. For aggregations, this ratio may be normal; distinguish query types before judging.

### 8.4. Top by I/O and Temporary Data

Block reads, temp reads/writes, temporary tables, and sort rows can indicate queries putting pressure on buffers or storage. When temporary data is large, inspect the execution plan for sort/hash operations, input row counts, and allocated memory.

### 8.5. Top by Call Count

High-frequency queries generate repeated overhead and can drive CPU, connection, or round-trip load. A fast query appearing millions of times may be worth optimizing through batching, application caching, or reducing call counts.

### 8.6. Breakdown by Application and Database

The same fingerprint may be called by multiple services or jobs. Break down statistics by application name, database/schema, role, or endpoint if the data source supports it. This helps identify which caller generates the load and avoids fixing the wrong caller.

## 9. Operational Workflow for Collection and Analysis

### Step 1: Define the Question to Answer

For example: "Which SQL pattern consumed the most DBMS time in the last 15 minutes?" or "Are the high-p99 executions of the lookup API caused by DB queries or pool wait?" Specific questions help select the right data sources.

### Step 2: Record a Baseline

Before changing logging configuration, record:

- DBMS version and current configuration.
- Connection counts and concurrency levels.
- CPU, memory, I/O, cache, and wait events.
- Application-tier latency and throughput metrics.
- Current query digest statistics and reset timestamp.
- Log volume, generation rate, and retention policy.

### Step 3: Configure Thresholds and Log Fields

Choose thresholds based on SLOs, baselines, and log ingestion capacity. Include session and application identifiers to correlate events. Check whether changes require a reload or restart and record when the configuration took effect.

### Step 4: Verify Data Is Actually Collected

Run a test query whose duration exceeds the threshold in an appropriate environment. Verify that logs contain timestamp, database, application, duration, and query text/fingerprint as expected. Verify that query statistics increment calls and time accordingly.

### Step 5: Collect Periodic Snapshots

Collect statistics on a steady cadence, such as every minute or every five minutes depending on load and collection infrastructure. Store timestamps, reset timestamps, and necessary counters. Compute interval deltas to avoid mistaking long-accumulated totals for current load.

### Step 6: Rank Query Groups

Review top total time, calls, mean/max time, rows examined, buffer/I/O, and temp activity. Combine with slow logs to inspect specific executions. Filter by database, application, or business domain when needed.

### Step 7: Pick Representative Samples and Inspect Plans

Select representative executions, including common parameters and skewed parameters. Inspect estimated rows, actual rows, access paths, joins, sorts, I/O, and waits. If the execution plan changes by parameter, keep each variant for analysis.

### Step 8: Propose a Change and Re-measure

Change only one factor backed by a clear hypothesis—such as adjusting an index, rewriting SQL, updating statistics, or reducing call count. Re-measure under the same workload, parameters, and concurrency. Compare percentile latencies, throughput, resources, and effects on other query groups.

### Step 9: Tune Logging and Retention Back

After the investigation, return thresholds and sampling to appropriate operational settings. Rotate logs, enforce retention limits, control access permissions, and verify sensitive data is handled per policy.

## 10. Correlating Slow Queries with Metrics and Traces

A log can tell you an SQL statement took 800 ms, but finding the root cause requires system context from the same timestamp.

Metrics to cross-check:

- DBMS CPU utilization and CPU time.
- Memory pressure, buffer cache hits/reads, and temporary memory.
- Storage latency, IOPS, throughput, and queue depth.
- Active/idle/waiting connection counts.
- Lock waits, deadlocks, and transaction duration.
- WAL/transaction log writes, flush latency, and replication lag.
- Application throughput and latency.

Traces connect a request ID or trace ID from the API to the database call. Not every DBMS logs trace IDs in the slow log; the application can attach an application name, session attribute, or comment via an appropriate mechanism. Avoid placing sensitive data in SQL comments. Adding a correlation ID must be tested because it can affect query fingerprinting if comments are not stripped during normalization.

For example, at 10:05, API p99 jumps from 120 ms to 1.2 seconds. The slow log shows a query digest increasing from 30 ms to 700 ms. Concurrent metrics show rising storage latency and high queue depth. This is evidence supporting the hypothesis that I/O is the cause. If CPU is high and actual rows jumped suddenly, the investigation path will differ. Inspect concurrent data rather than concluding from a single isolated metric.

## 11. Controlling Cost and Risk When Logging

Logging also consumes resources. Recording every SQL statement with full parameters can increase I/O, CPU, storage usage, and log processing cost. Before enabling verbose settings, consider:

- Expected percentage of queries exceeding the threshold and log volume.
- Overhead of generating, formatting, and writing logs.
- Impact of sampling and the risk of missing rare events.
- Rotation, retention, and log compression policies.
- Log read permissions and dashboard access controls.
- Encryption in transit and at rest for observability data.
- Anonymizing or scrubbing sensitive parameters.
- Time synchronization across applications, DBMS, and collectors.
- Risk of dropped logs, ingest lag, or statistics resets.

Do not leave full-statement logging enabled on high-load systems for extended periods without measuring overhead and disk capacity. During incident investigations, if you need to raise log verbosity, set a clear time window and exit condition.

### 11.1. Protecting Sensitive Data

SQL logs can contain literals, personal data, credentials, or payload contents. Apply these principles:

- Collect only the fields you need.
- Prefer query fingerprints and bucketed/anonymized parameters.
- Restrict log read access by role.
- Set appropriate retention and purge expired data per policy.
- Do not send raw logs containing customer data into unapproved communication channels.
- Check proxy, driver, and APM logs because they may store parameters independently of the DBMS.

Masking parameters in the slow log does not guarantee other layers are not recording them. Review the entire observability data pipeline.

### 11.2. Time Synchronization and Data Quality

If application and DBMS clocks drift, events may be misaligned with metrics or traces. Synchronize clocks using standard infrastructure mechanisms, keep timezones consistent, and store timestamps with timezone offsets or in UTC.

If a collector is interrupted, counters reset, or log rotation drops files, dashboards can show gaps or false spikes. Observability systems should track collector health, last received timestamp, and alert on ingest loss.

## 12. Common Mistakes When Reading Slow Logs and Query Statistics

**Optimizing only the single slowest query.** A rarely executed query may have less impact than a frequently executed pattern that dominates total time.

**Using only mean time.** Averages hide tail latency. Use histograms, slow logs, or traces to examine anomalous executions.

**Assuming all SQL statements with the same fingerprint have the same performance.** Parameter skew, different plans, and cache state can give the same pattern multiple behaviors.

**Treating high rows examined as always a bug.** Aggregation queries may legitimately need to read many rows. Consider the workload type and business goal.

**Comparing cumulative counters while forgetting resets.** Numbers may have accumulated since DBMS startup or the last reset. Compute deltas over a defined time window.

**Setting the slow log threshold too high.** Moderately slow queries running continuously may never appear.

**Setting the threshold too low and logging every statement.** Log volume and overhead can grow to the point of degrading the system.

**Treating EXPLAIN ANALYZE as read-only inspection.** This command executes the query. Understand its impact, especially for write statements or heavy queries.

**Failing to correlate logs with applications.** Missing application name, session, or trace context makes it hard to identify which service generates the load.

**Overlooking sensitive data.** SQL literals and bind parameters can expose information that should not be stored or shared.

## 13. Investigation Example: Order Lookup API Latency Increase

An API fetching order status by `order_id` sees its p95 jump from 40 ms to 350 ms. The operations team collects slow query logs with a 200 ms threshold and fingerprint statistics in 5-minute intervals.

Hypothetical results:

| Metric | Before incident | During incident |
|---|---:|---:|
| Calls/5 minutes | 60,000 | 61,000 |
| Mean DB time | 3 ms | 4 ms |
| Max DB time | 45 ms | 320 ms |
| Buffer reads/5 minutes | 8,000 | 150,000 |
| API p95 | 40 ms | 350 ms |
| Storage read latency | 2 ms | 35 ms |

The statistics show call count was nearly unchanged and mean time rose only slightly, while max time, buffer reads, storage latency, and API p95 all increased. The slow log supplies the specific executions exceeding 200 ms. Traces help confirm whether the added latency occurred inside the DB call or in the pool/client.

Hypotheses to verify may include the working set being evicted from cache, another scan workload competing for storage, data changes increasing the number of pages needed, or storage infrastructure degradation. Inspect execution plans, buffer metrics, and concurrent workloads. From this table alone, you cannot yet conclude the final root cause.

After identifying the cause and applying a controlled change, re-run the same parameter distribution and concurrency level. Check p95/p99, total time, buffer reads, storage latency, and other workloads. Do not declare success just because a single run appears faster.

## 14. Collection and Analysis Implementation Checklist

- [ ] Have observability goals and relevant SLOs been defined?
- [ ] Have baselines, DBMS version, and statistics reset timestamps been recorded?
- [ ] Have slow log thresholds appropriate for the workload been selected?
- [ ] Have required log fields to correlate query, database, user, and application been identified?
- [ ] Has query fingerprint/digest grouping been verified as accurate?
- [ ] Are calls, total time, mean/max, rows read/returned, and I/O being collected?
- [ ] Are interval deltas computed and counter resets detected?
- [ ] Are slow logs used to find anomalous runs and statistics used to rank total impact?
- [ ] Have representative parameters, skew, and execution plan variants been examined?
- [ ] Have concurrent metrics, wait events, and traces been cross-checked?
- [ ] Have overhead, sampling, log rotation, and retention been evaluated?
- [ ] Have access permissions and sensitive data in logs been controlled?
- [ ] Has an equivalent workload been re-measured after changes?

## Conclusion

Slow query logs and query pattern statistics are two essential observability sources that answer different questions. The slow log records executions exceeding configured conditions for detailed inspection; query fingerprints or digests group executions of the same structure to measure frequency, total time, average time, rows read, and I/O activity. Combining both helps uncover both high tail-latency queries and query groups creating large cumulative load.

For data to be meaningful, select appropriate thresholds, understand counter lifecycles, distinguish mean from percentiles, preserve application identifiers, and correlate logs with metrics, traces, and execution plans. Collection must be controlled for overhead, retention, and sensitive data. Once a query pattern needing improvement is identified, make a hypothesis-driven change and re-measure on a representative workload to prove the result.
