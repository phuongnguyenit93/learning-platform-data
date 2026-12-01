# Collecting Query Workloads and Grouping Queries by Pattern (Query Fingerprint)

To optimize database performance, you first need to know what queries the system is executing, how frequently they occur, and how many resources they consume. A real-world system can generate thousands of different SQL statements sent by applications, ORMs, background jobs, and operational users. Reading individual log lines in isolation makes it difficult for a development team to recognize recurring access patterns and identify which part of the load contributes most to total cost.

Query workload collection is the controlled process of recording database access activities over a representative time period. Then, grouping queries by pattern (query fingerprint) helps identify statements that share the same structure even when parameter values differ. From these groups, you can aggregate execution counts, latency, data read volume, CPU usage, wait time, and error rates to understand workload characteristics before changing SQL, indexes, or configuration.

This content belongs to the **Workload Characteristics** chapter of the DATABASE_PERFORMANCE module. The module trains performance optimization methods based on load measurement, execution plans, statistics, and data access mechanisms; therefore, query data must be collected in a way that can be cross-checked, analyzed, and verified.

## 1. What Does a Query Workload Reflect?

A database workload is the set of read, write, and transaction operations that applications actually send to the DBMS over a period of time. Workloads can vary by hour of day, day of week, business season, data ingestion batches, or anomalous events. A brief observation during off-peak hours may not reflect peak load; a test run with small data also fails to represent production data distribution and concurrency levels.

A useful query workload should indicate at least:

- **Statement or statement pattern:** query structure, operation type, and involved tables or data objects.
- **Frequency:** number of times a pattern is called during the observation window.
- **Time:** total time spent, average time, and latency distribution across executions.
- **Data volume:** number of rows read, rows returned, rows updated or deleted, temporary data volume, and read/write activity.
- **Concurrency:** number of concurrent sessions or transactions, lock wait time, and types of resource waits.
- **Outcome:** counts of successes, errors, timeouts, deadlocks, or cancellations.
- **Context:** application, endpoint, service user, database, schema, transaction type, and time window of occurrence.

Not every collection source provides all of these fields. You can combine DBMS statistics, query logs, application monitoring tools, and traces to add context. Record the source and scope of each metric clearly to avoid comparing quantities measured differently.

## 2. What Is a Query Fingerprint?

A query fingerprint is an identifier representing the structure of a query statement after normalization. SQL statements that share the same structure but differ in literal values or bind parameter values are typically grouped together. Collection tools can produce a normalized SQL string and then compute a hash to use as the grouping key. Some DBMSs refer to this representative identifier as a query digest or statement digest; normalization rules and grouping scope depend on each platform.

For example, an application might generate the following statements:

~~~sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = 101
  AND status = 'PAID';

SELECT order_id, total_amount
FROM orders
WHERE customer_id = 205
  AND status = 'PENDING';

SELECT order_id, total_amount
FROM orders
WHERE customer_id = 876
  AND status = 'PAID';
~~~

If literal values are normalized into parameters, the three statements can be represented by a single pattern:

~~~sql
SELECT order_id, total_amount
FROM orders
WHERE customer_id = ?
  AND status = ?;
~~~

Thus, instead of treating three SQL statements as three independent queries, the analysis team can view them as three executions of the same fingerprint. That group can answer questions such as: how many times is this pattern called, what is its total execution time, does it frequently read many rows, and does it generate lock waits?

### Distinguishing Raw Statements, Normalized Statements, and Fingerprints

| Concept | Meaning | Purpose |
| --- | --- | --- |
| Raw statement | The statement sent to the database, which may contain literals or parameters | Investigating a specific execution and reproducing an issue when permitted |
| Normalized statement | A statement standardized in whitespace, formatting, and literal values according to tool rules | Representing query structure |
| Query fingerprint/digest | An identifier generated from the normalized statement or query structure | Grouping, counting, and aggregating performance metrics |

A fingerprint is not a complete record of a single run. It does not necessarily retain parameter values, timestamps, callers, returned results, or transaction state. That information should be recorded in separate fields when needed and permitted by data policy. Because fingerprints are often generated via hashing, the collection system should retain the normalized statement for inspection; if two distinct patterns accidentally share the same hash, they must not be merged into one group based solely on the hash.

## 3. Normalizing Queries for Accurate Pattern Grouping

Normalization is the step that determines which statements are grouped together. A general workflow may include the following actions:

1. Parse the statement using SQL syntax to identify keywords, object names, operators, expressions, and literal values.
2. Standardize formatting such as whitespace, line breaks, and keyword casing according to consistent rules.
3. Replace literal values such as numbers, strings, or datetimes with placeholders when they merely act as parameters.
4. Preserve meaningful structure such as command type, tables, columns, predicates, joins, sorting, and expression shape.
5. Generate the fingerprint from the normalized representation; store the accompanying normalized statement so groups can be inspected when needed.

For example, the following two statements can usually be grouped under the same pattern:

~~~sql
SELECT * FROM customers WHERE customer_id = 10;
SELECT * FROM customers WHERE customer_id = 20;
~~~

Corresponding normalized pattern:

~~~sql
SELECT * FROM customers WHERE customer_id = ?;
~~~

However, normalization should rely on a syntax parser or the DBMS's native digest mechanism. Replacing strings with simple search patterns can break SQL statements, misidentify literals inside strings, drop meaningful comments, or mishandle platform-specific syntax.

### Avoiding Over-Normalization

Two statements should belong to the same group only when their structures are truly equivalent under the tool's rules. For instance, a query reading a single customer by primary key and a query reading all customers can have vastly different costs, so filter predicates must not be stripped during normalization.

Factors to consider:

- Preserve table names, column names, joins, and meaningful predicate structures. Do not collapse every SELECT statement into a single generic fingerprint.
- Distinguish statement types and query shapes, such as SELECT, INSERT, UPDATE, DELETE, queries with joins, and aggregate queries.
- Consider how IN lists are handled. Some tools normalize value lists into a single form, while others preserve information about element count or parameter structure.
- Pay attention to queries with dynamically generated table or column names. If object names vary by tenant or partitioned table, they can produce many fingerprints even when application logic is similar.
- Check comments injected by ORMs or libraries. Comments containing unique request IDs can make SQL strings differ despite identical structure if the tool does not strip that part.
- Do not arbitrarily drop ORDER BY, LIMIT, pagination conditions, or computed expressions; they can alter data volume and execution cost.

Specific rules differ across DBMSs. When using a platform's built-in digest, read the documentation to understand how literals, comments, parameter lists, schemas, and special statements are handled. Do not assume fingerprints from two different DBMSs can be compared directly.

## 4. Where to Collect Query Data?

There are several sources for building a query workload. Choosing a source depends on the DBMS, observability requirements, required level of detail, and resource budget.

### Built-in DBMS Statistics

Many DBMSs provide statement statistics aggregated by pattern or digest. For example:

- PostgreSQL has the **pg_stat_statements** extension to track SQL statement statistics, with data aggregated by query identifier and corresponding counters.
- MySQL provides tables in **Performance Schema**, including statement statistics by digest.
- Microsoft SQL Server has **Query Store** to store query information, plans, and performance metrics over time intervals.

These are platform-specific examples, not a universal interface across all DBMSs. You must check version, enable/disable configuration, access permissions, statistics reset behavior, retention period, and storage limits. Some statistics retain only aggregated metrics and do not keep every individual execution or full application context.

### Query Logs and Slow Query Logs

Query logs can provide statements, timestamps, execution times, errors, and some session metadata. Slow query logs help focus on executions exceeding a configured duration threshold. However, collecting only slow queries misses very short queries called millions of times; those queries can account for most of the total time spent.

General query logs or modes that log every statement can generate massive log volume and increase I/O, storage, log rotation, and log processing overhead. Enable them only with clear justification, over an appropriate scope and duration; monitor the impact of the collection activity itself.

### Application-Side Tracking and APM

Applications can record database call duration, call count per request, endpoint name, operation type, and trace ID. APM or distributed tracing helps link a query to a user request path, thereby distinguishing pool wait time, network send/receive time, and application processing time.

This source is useful when you need to know which fingerprint maps to which business feature. However, query names generated by ORMs may differ across library versions or configurations. You should also store application metadata and deployment version to explain workload changes after each release.

### Proxies, Gateways, or Dedicated Observability Tools

In some architectures, a database proxy or observability system can collect statements, aggregate digests, and track timing. This source enables centralized observation across multiple services, though it may lack full internal application context or may transform statements before recording them. You must determine whether collection occurs before or after the proxy and whether any direct connections are bypassed.

## 5. Fields to Record per Execution and per Group

For performance analysis, data needs to be sufficient to answer both questions: how much does a single run cost, and how much does the entire query group contribute to the workload?

| Data Field | Recording Level | Meaning |
| --- | --- | --- |
| Fingerprint/digest | Per group | Key for grouping statements with the same pattern |
| Normalized SQL pattern | Per group | Allows humans to inspect query structure |
| Timestamp or time interval | Per execution or time bucket | Identifying peak hours and fluctuations |
| Execution count | Per group and time interval | Measuring frequency |
| Total execution time | Per group and time interval | Estimating cumulative cost |
| Mean, p50, p95, p99, max | Per group and time interval | Understanding latency distribution |
| Rows read and returned | Per execution or aggregated counter | Identifying queries that read many rows but return few |
| CPU, logical/physical reads, I/O | Per execution or group | Analyzing resource consumption |
| Lock wait time and wait type | Per execution or group | Identifying contention |
| Errors, timeouts, deadlocks | Per execution or group | Assessing reliability |
| Database, schema, application, endpoint | Per context | Separating workload by origin |
| Plan ID or plan version | If provided by the DBMS | Detecting execution plan changes |

Not every platform provides percentiles or per-execution metrics. If a source only provides total time and execution count, you can compute the average by dividing total time by execution count, but you cannot accurately infer p95 from the average. To obtain percentiles, you need histograms, per-execution samples, or tools that retain latency distributions.

You should distinguish **cost per execution** from **cumulative cost of the entire group**. A query taking 5 ms but running 200,000 times can consume 1,000 seconds in total. A query taking 2 seconds but running only 2 times has a total time of 4 seconds. The first query group may be a better target for reducing overall load, while the second query still warrants attention if it directly impacts a critical feature.

## 6. Grouping and Ranking the Workload

After collection, executions should be grouped by fingerprint and time interval. A basic report might include:

| Fingerprint | Call Count | Average Time | Total Time | Characteristics |
| --- | ---: | ---: | ---: | --- |
| Q-A | 200,000 | 5 ms | 1,000 s | Short query, very high frequency |
| Q-B | 2,000 | 80 ms | 160 s | Frequent query, moderate latency |
| Q-C | 2 | 2,000 ms | 4 s | Rare query, long duration per run |

The figures above merely illustrate how to rank queries. Total time is the cumulative execution time of runs within the same measurement scope; ensure the statistics source's calculation method is properly understood. If queries run concurrently, cumulative CPU time or elapsed time can exceed the wall-clock duration of the observation window.

You can rank from multiple perspectives:

- **Total time:** find query groups contributing heavily to cumulative execution cost.
- **High latency:** find queries affecting requests with long response times.
- **High frequency:** find queries called repeatedly, even when each run is fast.
- **Heavy data reads:** find queries reading many pages or rows while returning little data.
- **Lock or resource waits:** find groups with high wait times, deadlocks, or timeouts.
- **Error rate:** find patterns with high failure or cancellation counts.

Do not use a single ranking table to decide every optimization. Total time helps prioritize system-wide cost; p95/p99 reflect slow request experience; frequency reveals opportunities to reduce call counts; rows read and wait time point toward root causes. Place each metric in the context of SLAs, business criticality, and load type.

### Time-Based Analysis

A fingerprint may behave normally during off-peak hours but become a bottleneck as load rises. Aggregate across suitable time buckets, such as per minute, per 5 minutes, or per hour depending on the goal. Compare peak hours against normal hours, weekdays against weekends, and before/after a release.

If DBMS statistics are cumulative counters since startup or reset, capture two snapshots and compute the delta over the observation window. Record reset timestamps, restarts, or statistics refreshes; otherwise, delta metrics may become negative or be misinterpreted. Avoid comparing the total time of a group over an entire day against another group collected for only a few minutes.

## 7. Watching for Parameter Skew and Execution Plans

Fingerprints help group query structures, but different parameter values can lead to significantly different data volumes and execution plans.

For example, consider the same query pattern searching orders by status:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE status = ?;
~~~

A common status value might match most of the table, whereas a rare status matches very few rows. The same fingerprint can therefore exhibit vastly different latencies and row read counts. Looking only at averages may cause the analysis team to miss the parameter subset driving most of the latency.

When possible, analyze further along safe dimensions such as:

- Plan ID or execution plan variants.
- Parameter selectivity buckets, such as common, medium, and rare.
- Result size or rows-read ranges.
- Business operation type or calling endpoint.
- Time of day, load level, and concurrent session count.

You do not need to store raw parameter values to create these buckets. You can use classifications, value ranges, or aggregated statistics stripped of sensitive data. For queries with bind parameters, plans may be reused across multiple values; this behavior depends on the DBMS's optimizer mechanism. When parameter skew is suspected, inspect actual plans and data statistics rather than drawing conclusions from the fingerprint alone.

Fingerprints also fail to capture relationships across multiple statements within a transaction. An UPDATE statement may wait on a lock because an earlier statement in the same transaction locked the record or held locks for too long; for example, a `SELECT ... FOR UPDATE` operation can lock rows depending on the DBMS and isolation level. Therefore, when investigating contention, combine fingerprints with transaction IDs, sessions, traces, or appropriate transaction metadata to reconstruct the sequence of operations.

## 8. Protecting Data and Controlling Collection Overhead

Query logs can contain personal data, account details, addresses, identifiers, search terms, or sensitive business data. Recording raw bind parameter values can turn logs into unintended storage for sensitive data.

When designing collection:

- Prefer storing fingerprints and SQL patterns stripped of literals; do not record raw parameter values without an approved need.
- If parameter skew analysis is needed, use anonymized groups or value ranges instead of storing raw values.
- Mask or strip tokens, passwords, access keys, and sensitive data from logs.
- Restrict log and dashboard read permissions by role; audit access where appropriate.
- Establish retention periods, rotation mechanisms, and data deletion policies according to organizational standards.
- Protect collected data in transit and at rest.
- Monitor log volume, CPU, I/O, and latency impact introduced by the observability tooling itself.

Higher levels of detail generally consume more resources and storage. You can keep continuous aggregated statistics enabled while turning on detailed logging or on-demand sampling only during investigation windows. Test collection settings in an appropriate environment and observe their impact before broadening the scope.

## 9. Common Biases When Building a Query Workload

Several mistakes can cause workload analysis results to misrepresent reality:

1. **Collecting only slow queries:** missing fast queries with very high frequency, causing total cost to be underestimated.
2. **Observing for too short a window:** missing peak hours, scheduled jobs, or weekend workloads.
3. **Omitting the time range:** comparing counters collected across different time intervals.
4. **Grouping fingerprints too broadly:** stripping filter predicates or join structures during normalization, merging queries with different costs into one group.
5. **Grouping fingerprints too narrowly:** comments, literals, or dynamic identifiers splitting a single pattern into many groups.
6. **Looking only at averages:** ignoring p95/p99 and parameter skew.
7. **Confusing total time with wall-clock time:** summing execution times of concurrent queries and treating that sum as elapsed system wall-clock time.
8. **Ignoring application context:** not knowing which endpoint, background job, or service originated the query.
9. **Logging sensitive parameters:** creating unnecessary security and privacy risks.
10. **Ignoring collection overhead:** overly detailed logging or tracing increasing load and distorting the workload being measured.

When encountering anomalous numbers, verify the source, normalization rules, time interval, and reset state before drawing conclusions. A fingerprint with zero calls or a sudden drop could mean the application stopped issuing the query, or simply that counters were recently reset or data aged out of the retention window.

## 10. Practical Workflow from Collection to Optimization Prioritization

You can apply the following workflow to build a query workload for performance investigation:

1. **Define the scope:** select the database, service, schema, endpoint, or transaction type to observe; determine peak hours and collection duration.
2. **Choose data sources:** prefer DBMS digest statistics or query store where appropriate; supplement with slow logs, APM, or traces for context.
3. **Configure collection level:** choose sampling intervals, log thresholds, and required fields; verify access permissions, retention, and resource impact.
4. **Normalize and generate fingerprints:** verify that representative raw SQL statements group into the right patterns; check edge cases like literals, comments, IN lists, and dynamic SQL.
5. **Aggregate by time interval:** compute execution counts, total time, latency, rows read, errors, and wait times; record reset timestamps or configuration changes.
6. **Slice by context:** break down by application, endpoint, database, plan ID, or parameter group when evidence warrants it.
7. **Rank the workload:** review total time, p95/p99, frequency, data read volume, errors, and wait times together.
8. **Select patterns to investigate:** inspect execution plans, statistics, and relevant data for priority fingerprints; form testable hypotheses.
9. **Re-measure after changes:** collect again under comparable conditions and compare the same dimensions; verify business results and the load of related queries.

### Example: Selecting Queries to Investigate

An e-commerce service has two prominent fingerprints during a peak hour:

| Pattern | Call Count | Average per Call | Cumulative Total Time |
| --- | ---: | ---: | ---: |
| Find orders by customer | 30,000 | 12 ms | 360 s |
| Aggregate revenue report | 20 | 3,000 ms | 60 s |

The order-lookup pattern has a higher cumulative total time because it is called frequently. The development team can inspect calls per request, index usage, and rows read. The report pattern has higher per-call latency; if this function has a strict SLA, it still requires investigating its aggregation plan, data scope, and run schedule.

Next, the team checks percentiles and wait times for each fingerprint. If the order-lookup query has a high p99 when certain customers have huge order volumes, parameter skew analysis is needed. If the report is slow due to I/O or temporary table creation, inspect its plan and resources. Final prioritization depends on business impact, service objectives, and measurable improvement potential.

## 11. Expected Outputs After Collection

A thorough workload collection pass should produce reusable outputs:

- A catalog of fingerprints with normalized SQL patterns and source descriptions.
- Time-bucketed statistics on frequency, total time, latency percentiles, read/write data volume, errors, and wait times.
- Ranked lists of top fingerprints under each prioritization criterion.
- Information on plan IDs, parameter groups, or transaction context when needed to explain variance.
- Notes on collection scope, data sources, reset timestamps, sampling, and metric limitations.
- Data protection rules, access permissions, and log retention policies.

These outputs establish a baseline for subsequent steps inspecting execution plans, statistics, and data access mechanisms. When changing indexes, SQL, or configuration, you can re-collect over the same scope to determine which fingerprints improved, which groups were affected, and whether cost shifted to another part of the workload.

## 12. Principles to Remember

- Collect workloads over a representative time window and clearly record scope, sources, and measurement timestamps.
- Use query fingerprints to group structurally identical statements while keeping normalized patterns to verify grouping accuracy.
- Choose normalization rules suited to the DBMS; preserve SQL components that affect query shape and cost.
- Evaluate frequency, total time, latency percentiles, data read volume, resources, errors, and wait times together.
- Segment by plan ID, parameter selectivity, or context when a fingerprint exhibits non-uniform behavior.
- Protect parameter values and sensitive data; limit the overhead of observability itself.
- Use collected metrics to form hypotheses, then validate them through execution plans and before/after measurements.

Grouping queries by fingerprint turns scattered SQL statements into an analyzable workload picture. Knowing which patterns appear frequently, which consume the most time, and which trigger resource contention gives the development team a solid basis for choosing the right queries to investigate and consistently evaluating optimization results.
