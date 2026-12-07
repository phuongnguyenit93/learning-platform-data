# Tracking query metrics, normalized queries, and query samples

A database runs thousands of query executions, yet the Query Metrics table shows only query groups. A group with low average latency still tops total execution time. A very slow sample can appear while its metrics chart is blank.

These situations are not necessarily collection bugs. They usually arise because different data types describe different objects and scopes.

This lesson belongs to the **Databases** section of the Datadog curriculum. You will use query metrics to locate notable workloads, normalized queries to track the same query structure, and query samples to inspect execution evidence. The goal is evidence-based performance investigation, connecting with infrastructure metrics, logs, or APM when needed.

## 1. Learning objectives

After this lesson, you can:

- Distinguish a single execution, a normalized query, and a query sample.
- Read call counts, average latency, total time, and time share in proper context.
- Scope instance, database, user, and time range before ranking queries.
- Use `query_signature` to track a query group throughout an investigation.
- Explain why samples are not a complete record of every execution.
- Distinguish workload changes, latency changes, and collection-coverage changes.
- Write a report sufficient for a teammate to verify your conclusions.

Examples use PostgreSQL and synthetic data. Field names, available data, and collection mechanics may vary by engine, hosting, Agent version, and DBM configuration. Product details were verified as of 29/11/2026.

## 2. Three entities you must distinguish

| Entity | Meaning | Example |
|---|---|---|
| Execution | One time the database processes a statement | Request A calls the query looking up order 4101 |
| Normalized query | Group representing query structure after normalization | Order lookups by ID are grouped under one pattern |
| Query sample | Recorded observation of an execution activity at collection time | A snapshot of a query running during an incident |

Query metrics are aggregated performance data by query group and supported context dimensions. They do not mean each row on screen represents a single run.

A sample is not the normalized query itself either. Many samples can relate to one group; a group might have no sample in the window you are viewing.

Mental diagram:

```mermaid
flowchart LR
    A[Many executions] --> B[Normalization and group identification]
    B --> C[Query metrics by group and context]

    A --> D[Execution activity collection mechanism]
    D --> E[Query samples]

    C --> F[Select group to investigate]
    F --> E
    E --> G[Inspect timestamp and concrete evidence]
```

The two branches are related, yet they are not the same list of data presented in two ways.

## 3. Normalized query: preserve structure, remove parameter differences

Suppose an application runs these statements:

```sql
SELECT status, total_amount
FROM orders
WHERE order_id = 4101;

SELECT status, total_amount
FROM orders
WHERE order_id = 4102;
```

In intent and structure, both look up an order by ID. An illustrative normalized representation is:

```sql
SELECT status, total_amount
FROM orders
WHERE order_id = ?;
```

The `?` represents a replaced parameter in this example. This is not a requirement to change SQL syntax in the application.

By default, DBM normalizes and obfuscates parameter values in SQL text and plans before sending from the Agent. Capturing actual parameter values is a separate option with specific support scope, not the default for every database. [Capturing SQL Query Parameter Values](https://docs.datadoghq.com/database_monitoring/guide/parameterized_queries/).

### 3.1. Why group queries?

If each order ID were treated as a completely separate query, it would be hard to answer "is the order-lookup pattern being called more often or running slower?"

Grouping queries lets you track one application behavior over time even as input values change.

For example:

| Time | Business activity | What to monitor |
|---|---|---|
| Before rollout | One order lookup per request | Execution count of the pattern |
| After rollout | Repeated order lookups within one request | Increase in call count for the same pattern |
| As data grows | Same pattern reading more rows | Changes in duration and row counts |

### 3.2. Same pattern does not mean same cost

Two runs of the same normalized query can differ in:

- Amount of data examined.
- Cache state.
- Resource contention at runtime.
- Data distribution for given parameters.
- Execution plan or runtime conditions.
- Executing instance and database.

Therefore, a single average latency does not represent every execution. A group with a low average can still contain outliers that matter to users.

### 3.3. Query signature is the identifier for investigation

Datadog uses `query_signature` as the identifier of a normalized query. When filtering for a specific query, use the signature or **Filter to This Query**; do not rely solely on the `query` tag, because query text in tags can be truncated. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Illustrative filter in Query Metrics:

```text
query_signature:<SIGNATURE_COPIED_FROM_DATADOG>
```

Replace the placeholder with a value copied from real data. Do not hash SQL text yourself in a script and assume it matches the product's signature.

Do not use a signature alone to conclude two data points belong to the same database instance either. One pattern can run across multiple instances.

## 4. Keep instance scope paired with the signature

Before comparing performance, record at least:

```text
Engine/source:
Environment:
Database instance:
Database or schema if applicable:
User or client if needed:
Query signature:
Time range:
Time zone:
```

In the DBM API model, `query_signature` identifies the query group and `database_instance` links metrics and samples with the instance. These two keys play distinct roles when the same pattern runs on multiple hosts. [Building applications with the DBM API](https://docs.datadoghq.com/database_monitoring/guide/build_apps_with_dbm_api/).

### 4.1. An example of accidental mixing

Suppose the same order-lookup pattern runs on:

- Instance A: production, large data volume.
- Instance B: staging, small data volume.

If you combine both and inspect overall latency, the result can shift simply because staging traffic rose. Nothing changed in production queries, yet the combined chart looks different.

Start from production and the specific instance under investigation. Expand scope only after understanding each part.

### 4.2. Hostname, endpoint, and instance are not always synonymous

Depending on architecture, an endpoint can represent a proxy layer, a cluster, or a specific instance. Investigation notes should state where the collection endpoint actually points.

Do not arbitrarily rename identities just to make two charts "match names." Misidentification can merge distinct workloads or split one instance into multiple entities.

Preserve business tags like `env` or `team` while keeping required source identifiers intact.

## 5. Query metrics: read each metric by question

In Query Metrics, columns such as Requests, Average latency, Total time, and Percent time offer different views. Additional columns depend on the engine; use column descriptions to confirm what you are viewing. [Datadog Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/#exploring-the-metrics).

| Metric or view | Primary question | Pitfall to avoid |
|---|---|---|
| Execution count | How many times was the pattern called in scope? | Database call counts are not HTTP request counts |
| Execution rate | How frequently is the pattern called? | Do not directly compare a rate with a total count |
| Average latency | How long does one execution take on average? | Does not represent every run or tail latency |
| Total time | What is cumulative execution time? | Do not equate with CPU time |
| Percent time | What share of time in the computed scope does this pattern take? | Do not call it percent CPU |
| Rows/query or equivalent | How much data is affected or returned per run? | Do not assume identical semantics across engines |

### 5.1. Total time versus wall-clock time

Suppose two queries run concurrently for 5 wall-clock seconds. If each executes for 5 seconds, their cumulative time is 10 seconds.

Thus, query total time exceeding the window duration does not prove data is wrong. Operations can overlap.

Likewise, a query can spend time in states other than CPU, such as waiting on resources depending on engine and metric. "Accounts for 60% of total time" does not mean "uses 60% of CPU."

### 5.2. Rising call counts versus rising latency

Over the same hypothetical 10-minute window:

| Period | Executions | Average latency | Cumulative time |
|---|---:|---:|---:|
| Before | 10,000 | 10 ms | 100 seconds |
| After | 30,000 | 10 ms | 300 seconds |

The pattern generates three times the cumulative time because it is called more often. There is no evidence that each execution slowed down.

Another situation:

| Period | Executions | Average latency | Cumulative time |
|---|---:|---:|---:|
| Before | 10,000 | 10 ms | 100 seconds |
| After | 10,000 | 30 ms | 300 seconds |

Total time also tripled, yet the arithmetic cause lies in per-execution duration. Investigation should shift toward execution behavior and related conditions.

This is synthetic complete data. In real systems, verify figures are aggregated over the same dataset before applying calculations.

## 6. Slow queries, expensive queries, and frequent queries

Suppose three patterns have the following hypothetical data in the same interval:

| Pattern | Executions | Average latency | Cumulative time |
|---|---:|---:|---:|
| Look up order status | 20,000 | 8 ms | 160 seconds |
| End-of-shift report | 10 | 2,000 ms | 20 seconds |
| Aggregate by customer | 500 | 100 ms | 50 seconds |

If sorted solely by latency, the report ranks first. If the goal is reducing total workload, the status lookup pattern may be the worthwhile place to start.

However, the pattern with the highest total time does not always need fixing first. A slow report may directly time out a critical job, while a frequent lookup might be operating as designed.

Before choosing, write down the goal:

- Reduce latency of a specific endpoint.
- Reduce unnecessary calls.
- Reduce peak-hour load.
- Investigate an outlier.
- Identify waits or blocking.
- Compare before and after a rollout.

A ranking table helps prioritize investigation; it does not make the optimization decision by itself.

### 6.1. Percent time depends on the denominator

Suppose pattern A always generates 50 seconds of execution time in two periods:

```text
Period 1:
  A = 50 seconds
  Total in scope = 100 seconds
  A share = 50%

Period 2:
  A = 50 seconds
  Total in scope = 200 seconds
  A share = 25%
```

Its share dropped, yet A did not get faster. Other workload increased.

Therefore, review share alongside absolute values, call counts, and latency. Do not declare an optimization successful merely because a query dropped in rank.

## 7. Aggregate accurately when instances carry unequal loads

Suppose the same normalized query runs on two instances in one window:

| Instance | Executions | Average latency | Cumulative time |
|---|---:|---:|---:|
| A | 9,000 | 10 ms | 90 seconds |
| B | 1,000 | 100 ms | 100 seconds |

The unweighted mean of the two latencies is 55 ms. That is not the average latency per execution.

Given complete data over the same scope:

```text
Execution-weighted average
  = (90,000 ms + 100,000 ms) / (9,000 + 1,000)
  = 19 ms
```

Even 19 ms can hide the problem at B. Instance B handles only 10% of runs, yet each run is much slower.

Proper workflow:

1. Look overall to spot a change.
2. Break down by instance or relevant dimension.
3. Compare counts, latency, and total time.
4. Pick the anomalous instance.
5. Find samples and context for that instance.

Do not average percentiles across multiple groups and call that a system-wide percentile.

### 7.1. Check units before writing formulas

In the PostgreSQL integration, `postgresql.queries.count` describes execution counts and `postgresql.queries.time` describes cumulative execution time across dimensions such as signature, database, and user; documentation shows the time unit is nanoseconds. [Postgres Data Collected](https://docs.datadoghq.com/integrations/postgres/#data-collected).

If building a custom widget, ensure:

- Both sources share the same filters.
- Same grouping dimensions.
- Same time window and aggregation matching the metric type.
- Units are converted explicitly.
- Division by zero or missing data is handled.

The "total time divided by total runs" formula is an arithmetic relationship. Syntax and product aggregation must be chosen properly; do not copy a formula into a widget without validating results.

## 8. Query samples: evidence of observed activity

Query Samples display snapshots of running or recently completed queries according to supported data. A sample can show source, host, client, database, user, or plan when available. It is not guaranteed to represent every execution. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

When opening a sample, read in order:

1. Which engine and instance does the sample belong to?
2. Does the observation timestamp fall within the incident?
3. Do signature and statement match the pattern under investigation?
4. What do the duration/time fields represent?
5. What state, waits, client, or extra details are present?
6. Can it be linked with metrics of the same scope?
7. Is a plan or trace available?

Do not assume every field is always present on every engine.

### 8.1. An illustrative sampling timeline

Suppose purely for illustration an observer looks at 0, 1, and 2 seconds:

```text
Time:             0s         1s         2s
Observations:     |          |          |

Long query:         [--------------------]
Short query:            []
```

A long query can overlap multiple observation points, while a short query can finish between two ticks.

This is not a fixed interval description for every DBM integration. It illustrates why activity snapshots carry observation bias: long-lived queries have more chances of being seen.

Do not take "80% of samples belong to query A" and conclude "80% of all executions are A" without statistical backing and suitable collection mechanics.

### 8.2. Sample duration requires context

A snapshot of a running query may reflect elapsed time at the moment of observation. A completion record may have different semantics depending on the source.

Therefore, verify the record type and field description before treating that duration as the final total runtime of an execution.

Seeing two similar-looking samples is also not enough to count them as two independent business transactions. Understand the source and available execution identifiers.

### 8.3. Query samples differ from query completions

Some engines have additional mechanisms to capture completions. For instance, SQL Server documentation describes query completion/error capture via Extended Events, with its own prerequisites and filters. That is supplemental data requiring configuration, not a reason to treat every sample as a complete completion log. [SQL Server Query Completion and Error Capture](https://docs.datadoghq.com/database_monitoring/guide/sql_extended_events/).

For ClickHouse Cloud, documentation also separates live query samples and completed query records. Support, version, and release status must be checked separately. [Database Monitoring for ClickHouse Cloud](https://docs.datadoghq.com/database_monitoring/setup_clickhouse/cloud/).

This lesson uses a general method to read data. When switching engines, keep the analytical questions while re-checking how data is produced.

## 9. Relationship between query metrics and samples

An investigation workflow typically runs as:

```text
Query Metrics
  -> pick pattern and instance
  -> check trend in incident window
  -> open samples in same scope
  -> inspect specific evidence
  -> return to metrics to assess impact
```

You can also start from a very slow sample and look up metrics to see whether the pattern causes frequent issues.

### 9.1. Sample exists without dedicated metrics

The Data Collected docs describe per-query metrics for the top 200 normalized queries by total time per host per collection interval, defaulting to 10 seconds. The top set can rotate; queries outside the top appear under Other Queries. Samples use a different selection mechanism and can exist when a pattern lacks individual metrics. [Which Queries Are Tracked](https://docs.datadoghq.com/database_monitoring/data_collected/#which-queries-are-tracked).

In sample details, the metrics chart can be blank if the query does not belong to the tracked per-query metrics set. That alone does not prove the sample is invalid. [Sample Details](https://docs.datadoghq.com/database_monitoring/query_samples/#sample-details).

For example:

- An uncommon query suddenly slows down briefly.
- Collection catches one sample.
- Total contribution was not prominent enough to earn individual metrics in the selected set.

You have evidence from that sample, even without a complete metrics time series for the pattern at all times.

### 9.2. Metrics exist without expected samples

A pattern can be called often with very short per-run durations and rarely hit sampling points.

Other possibilities to check:

- Sample filters do not match.
- Samples fall outside the viewed window.
- That data type has passed retention.
- Collection mechanism or options differ from expectations.
- Collection or intake errors along part of the pipeline.

Do not immediately increase sampling before ruling out simple scope and timing causes.

### 9.3. Do not treat top queries as a list of all SQL

A query not appearing does not prove it never ran. Performance tables have their own goals and collection limits.

If the goal is complete auditing, design an appropriate audit mechanism. Do not turn a sampling system into proof of "no activity" merely by expanding the search time window.

## 10. Investigation workflow in Datadog

The steps below are an investigation method. Tab names or button placements can change across UI versions.

### Step 1: Lock scope first

Open Database Monitoring and Query Metrics. Select the engine/source and narrow to the relevant environment, instance, or cluster.

Use an absolute time range, such as 10:00 to 10:15, when coordinating with others. Record the time zone.

Do not start with every database in the organization and assume the top-listed query relates to the incident.

### Step 2: Sort according to goal

- Want to reduce total workload: check total time or share alongside absolute figures.
- Want to find queries slow on average: check average latency.
- Want to find abnormally frequent patterns: check count/rate.
- Want to investigate outliers: switch to samples and appropriate context.

Use multiple columns to avoid deciding on a single indicator.

### Step 3: Preserve query identity

Open query details, grab the signature, and confirm the normalized statement. Keep instance filters intact when switching across tabs or screens.

If a pattern runs on multiple hosts, split by host/instance before concluding blast radius.

### Step 4: Compare before and after

Pick two meaningful windows:

| Aspect | Before window | After window |
|---|---|---|
| Duration | Same length or normalized appropriately | Same principle |
| Resource | Same set of instances being evaluated | Note any changes |
| Workload | Record reference request count or activity | Record corresponding level |
| Collection | Known Agent and config | Note restarts or changes |
| Release | Previous running version | New version |

If using windows of unequal length, do not compare raw counts while ignoring that difference. If workload mix changed, identical request volume still does not guarantee equivalent database load.

### Step 5: Find samples inside the anomalous interval

Filter source, instance, time, and query using product-provided context. Open a few relevant samples rather than arbitrarily picking the single longest sample of the whole day.

Record which fields are actually present. If a plan or trace is absent, keep the status as "data unavailable" and note the next step.

### Step 6: Check other hypotheses

Combine:

- Host/cloud metrics for resources.
- Integration metrics for connections, activity, or replication.
- Waits/blocking per engine capabilities.
- Logs for related errors and events.
- APM for application requests and calls.

Signals must share scope and timeframe. Coincidence in time is a clue, not proof of causation.

## 11. Reading samples alongside plans and APM

### 11.1. Explain plans are supplemental evidence

Plans help raise questions about data access, joins, filters, or row estimates. Not every sample has a plan and not every plan displays the same metrics.

Keep these principles:

- Cost is not milliseconds.
- Do not compare costs across engines as the same performance unit.
- A scan alone does not prove a missing index.
- An index appearing in a plan does not prove a query is optimal.
- Seeing no sample use an index is not enough to conclude that index can be dropped.

Before changing a query or index, evaluate broader workloads and read/write impacts in an appropriate environment.

### 11.2. APM correlation must be set up

DBM and APM correlate according to supported engines, SDKs, drivers, and propagation modes. If a sample links to a trace collected by APM, the UI can take you to that request context. Do not assume every query sample has a trace. [Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

A suitable sequence is:

```text
Load-generating pattern
  -> affected instance
  -> sample at incident time
  -> related trace if available
  -> endpoint/job and application version
```

If traces are missing, you can still investigate DBM within database data boundaries. Do not enable another feature just to fill every box in a report.

### 11.3. Do not subtract latencies from different sets to blame the network

An APM database span of 200 ms and a DBM average latency of 40 ms may not measure the same run, same set, or same operational boundaries.

Do not call the 160 ms difference definitely network latency. First verify semantics, correlation, and which intervals instrumentation covers.

## 12. When numbers are missing or differ from expectations

### 12.1. Hold investigation variables steady

Pick one signature, one instance, and one time window. If you keep changing all three, you cannot tell changing data from changing query behavior.

Then classify:

| Symptom | What to check |
|---|---|
| No DBM data | Agent, DBM config, permissions, source, and intake path |
| System metrics exist, query metrics missing | Database-side DBM prerequisites and check |
| Only one pattern missing | Scope, top set, stats source, actual workload |
| Sample exists but chart is blank | Did the pattern get dedicated query metrics in that interval? |
| Query metrics exist, no samples | Sampling, timing, filters, and samples path |
| Truncated statement | Text length limits and source config per engine |
| Multiple databases merged | Are tags or identity overriding dimensions? |
| Gaps after restart | Collection status and source statistics |
| Differs from native stats | Cumulative/delta, window, units, and query set |

### 12.2. Start with check status

For PostgreSQL, troubleshooting docs advise checking Agent status, configuration errors, and individual collection sections for query metrics/query samples. Having system metrics does not prove the DBM check is collecting properly. [Troubleshooting DBM for Postgres](https://docs.datadoghq.com/database_monitoring/setup_postgres/troubleshooting/).

You can use status commands matching your Agent installation. Read only the relevant sections; avoid putting credentials or sensitive content from diagnostic logs into shared reports.

When the Agent collects yet Datadog shows no data, check connectivity to the DBM intake endpoints for your site. Do not test only a general metrics endpoint and assume every DBM path is open. [Troubleshooting Database Monitoring](https://docs.datadoghq.com/database_monitoring/troubleshooting/).

### 12.3. Comparing against source statistics requires matching semantics

In PostgreSQL, `pg_stat_statements` tracks stats by dimensions like database ID, user ID, and query ID; it is not simply one row per text string. This source has its own counters and statistics management rules. [PostgreSQL 18: pg_stat_statements](https://www.postgresql.org/docs/18/pgstatstatements.html).

If permitted in a lab environment, an illustrative read query is:

```sql
SELECT dbid,
       userid,
       queryid,
       calls,
       total_exec_time
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 5;
```

This result is not a default "top 5 in the last 15 minutes" report. Numbers reflect statistics history at the source. To compare a window, you must understand deltas, resets, and version-specific scope.

Do not assume an engine's `queryid` is the same value as Datadog's `query_signature`. Use tool-provided mapping and context rather than joining by guessing two hashes match.

Do not reset statistics just to make data look convenient for a test. Resetting can erase context relied upon by database operators.

## 13. From investigation to dashboards and alerts

A useful dashboard should maintain two levels:

| Level | Content |
|---|---|
| Overall workload | Activity, resources, call counts, and cumulative time |
| Tracked patterns | Signature, instance, trends, and link to samples |

Do not turn every signature into a separate widget. Choose patterns with operational justification and list an owner.

When query text changes structure after a release, group identity can change. A monitor hardcoded to an old signature must be reviewed during rollout; do not assume disappearing data means the query was optimized.

### 13.1. Choose conditions by data type

DBM monitors can track data like query samples or explain plans, for scenarios such as waiting queries or duration exceeding a threshold. Query metrics can also be used via corresponding metric capabilities. [Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/).

You must know whether the monitor is counting:

- Metrics of execution counts.
- Observed samples.
- Events or records of a selected type.

A sample-based condition does not automatically become "every slow request is counted."

### 13.2. Missing data needs realistic expectations

A pattern that runs nightly should not be expected to report continuously during the day.

Separate two questions:

1. Is an important query behaving abnormally?
2. Is the collection pipeline still healthy?

Combine Agent status, check errors, and expected healthy sources with performance monitors. Do not use the absence of a rare sample as your only health check.

## 14. Practice scenario: query load increases after a rollout

Suppose an order-checking endpoint increases in total database time after a release.

### 14.1. First observation

In two hypothetical windows of equal length on the same instance:

| Period | Calls to pattern A | Average latency | Total time |
|---|---:|---:|---:|
| Before | 6,000 | 10 ms | 60 seconds |
| After | 18,000 | 10 ms | 180 seconds |

The team does not conclude the query got slower. Data suggests the pattern is being called more often.

They inspect application traffic. If request volume grew only slightly, they need to investigate database calls per request or job.

### 14.2. Using samples and APM

Samples confirm the query, instance, and client involved. Where correlation exists, APM shows an application version executing the query repeatedly during processing.

Evidence to save includes:

- Signature and normalized statement.
- Both time windows.
- Related instance, database, and user.
- Call counts, latency, and total time.
- Samples or traces proving the call path.
- Release version and rollout timestamp.

### 14.3. Evaluating after the fix

After fixing the calling pattern, the team checks:

- Business results remain correct.
- Calls per request decreased.
- Total time decreased under comparable load.
- No other pattern increased abnormally.
- User error rate or latency did not worsen.
- Collection continues working with known configuration.

A query dropping out of the top list is not enough to prove success. The query may have changed signature, workload may have shifted elsewhere, or the collection pipeline may have failed.

### 14.4. Another outcome leads to a different investigation

If calls stay flat while latency jumps, the team prioritizes samples from the slow period, waits/blocking, plans, and resources.

If only one instance is slow, they keep scope there instead of modifying the query system-wide immediately.

The same pattern may warrant multiple hypotheses. DBM's goal is to narrow down evidence, not replace root-cause verification.

## 15. Lab exercise and completion criteria

### Task

Pick a database with DBM configured in a lab environment, or use synthetic data if no environment is available.

1. Record engine, instance, environment, and time window.
2. Select a pattern that has data.
3. Capture the normalized statement and signature from Datadog.
4. Record call counts, latency, and total time according to column meanings.
5. Explain why you prioritized that pattern.
6. Split by instance or relevant dimension if multiple sources exist.
7. Find samples in the same scope.
8. Record what one sample includes and what is missing.
9. Check plan or APM if features and data are available.
10. Compare an appropriate before/after window.
11. State at least one alternative hypothesis that could explain the data.
12. Record the next verification step and owner.

Do not generate heavy load, enable raw parameter capture, or alter a production database just to finish the lab.

### Report template

```text
Operational question:
Engine and version:
Database instance:
Database/user/scope:
Time range and time zone:
Query signature:
Normalized statement:
Call count or rate:
Latency and statistic type:
Total time:
Share and denominator scope:
Inspected sample:
Sample timestamp and context:
Related plan or APM:
Collection/sampling limits:
What has evidence:
What remains a hypothesis:
Next verification step:
Owner:
```

### Completion criteria

You complete the lab when you:

- Do not confuse a pattern with a single execution.
- Use signature alongside instance and time to maintain context.
- Distinguish higher call volume from higher per-call duration.
- Do not average averages when load differs across groups.
- Do not treat sample counts as complete execution counts.
- Can explain cases with a sample yet no individual metrics.
- Do not call total time or percent time CPU usage.
- Record conclusions and limits clearly enough for a colleague to verify.

With this approach, query metrics surface trends, normalized queries keep the object of analysis consistent, and query samples supply concrete evidence toward root cause.
