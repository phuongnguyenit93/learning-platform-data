# ES|QL, Processing Pipelines, and Source-Filter-Aggregate Commands

Elasticsearch Query Language (ES|QL) is Elasticsearch's pipeline-based query language. A query starts with a source command to retrieve data, then chains processing commands using the pipe character (`|`). Each command receives the result table from the previous step and filters rows, computes columns, renames fields, enriches, or aggregates data. The final output is a table suited for investigation, reporting, and visualization.

ES|QL is useful when you need to analyze logs, metrics, events, or business data without downloading all documents to an application for processing. This lesson focuses on three foundational command groups: **data sources** with `FROM` and `ROW`, **filtering and transformation** with `WHERE`, `EVAL`, `KEEP`, `DROP`, `RENAME`, and **aggregation** with `STATS` alongside `COUNT`, `SUM`, `AVG`, and `PERCENTILE`. String parsing, enrichment, join, and result-limiting commands are introduced to complete practical pipelines.

ES|QL debuted in Elasticsearch 8.11 as a Technical Preview and reached Generally Available (GA) status in 8.14. The language, commands, and functions continue to expand across releases. When deploying to a specific cluster, consult the documentation for that exact version rather than assuming every command in current docs is available on older clusters.

## 1. How ES|QL Works as a Pipeline

A query has the structure:

~~~text
query-directive
source-command
| processing-command-1
| processing-command-2
~~~

- **Query directive** is optional, used to configure query settings such as time zone.
- **Source command** is required and produces the input table.
- **Processing command** takes the current table and modifies rows, columns, or values.
- **Pipe** passes the output of the preceding command to the next command.

Example:

~~~esql
FROM sample_data
| WHERE response >= 500
| KEEP @timestamp, client_ip, response, message
| SORT @timestamp DESC
| LIMIT 20
~~~

The query fetches documents from the index, keeps rows with `response` 500 or higher, selects four needed columns, sorts newest first, and returns at most 20 rows.

Command order expresses logical meaning. `LIMIT` before `STATS` causes the aggregation to see only the limited rows; `LIMIT` after `STATS` only limits the number of returned groups. Elasticsearch has an optimizer that pushes certain filters or projections closer to the data source, but you should not rely on the optimizer to change pipeline semantics.

## 2. Preparing Practice Data

The examples use a log dataset structured close to Elastic Common Schema (ECS). Assume the index pattern is `logs-*` with the following fields:

| Field | Illustrative Mapping Type | Meaning |
|---|---|---|
| @timestamp | date | Timestamp when the event occurred |
| service.name | keyword | Service name |
| event.dataset | keyword | Data group |
| event.duration | long | Processing duration, nanoseconds per ECS |
| http.response.status_code | integer | HTTP status code |
| client.ip | ip | Client IP address |
| user.name | keyword | User account |
| message | text | Analyzed log content |

When querying multiple indices, the same field should share the same mapping type across all indices. If a field has different types across indices, cast it explicitly before use. ES|QL also requires an appropriate `_source` configuration; indices with `_source` completely disabled are not supported by ES|QL.

## 3. Source Commands: Selecting Input Data

### 3.1. FROM: Reading Indices, Data Streams, Aliases, or Views

`FROM` is the most common source command. It accepts index names, data streams, aliases, or views; wildcards and date math are supported. Each row in the resulting table corresponds to a document, and each column corresponds to a field.

~~~esql
FROM logs-*
~~~

The query reads indices matching the `logs-*` pattern. If the system partitions logs daily, the pattern can match multiple indices such as `logs-2026.11.28` and `logs-2026.11.29`.

Supported metadata fields can also be retrieved:

~~~esql
FROM logs-* METADATA _id, _index
| KEEP _index, _id, @timestamp, service.name, message
| LIMIT 10
~~~

`METADATA` lets you retrieve fields such as `_id` or `_index`. Request only metadata you genuinely need because each extra column increases the amount of data transferred and displayed.

`FROM` can also read multiple sources or use subqueries to process each source separately before combining results. That is an advanced topic; for basic pipelines, start with a clear index pattern.

### 3.2. ROW: Creating a Small Table from Values

`ROW` creates a single row with inline-declared columns. This command is useful for testing expressions, checking functions, or reproducing scenarios without needing an index.

~~~esql
ROW service = "checkout", status = 503, duration_ms = 812.5
~~~

You can create multiple values in a column:

~~~esql
ROW service = "checkout", tags = ["prod", "payments", "critical"]
| MV_EXPAND tags
~~~

`ROW` does not read documents from Elasticsearch; it generates input data directly within the query.

### 3.3. Other Source Commands

Besides `FROM` and `ROW`, ES|QL offers specialized source commands such as `SHOW`, `TS`, and `PROMQL`. `SHOW` inspects certain system information; `TS` and `PROMQL` query time-series data with specialized semantics. When working with standard log or document indices, `FROM` is the most suitable starting point.

## 4. WHERE: Filtering Rows by Condition

`WHERE` keeps only rows for which the condition expression evaluates to `TRUE`. Rows evaluating to `FALSE` or `NULL` are discarded.

### 4.1. Filtering by Value

~~~esql
FROM logs-*
| WHERE service.name == "checkout"
  AND http.response.status_code >= 500
~~~

You can combine `AND`, `OR`, `NOT`, numeric comparisons, string comparisons, the `IN` operator, and function expressions.

~~~esql
FROM logs-*
| WHERE http.response.status_code IN (400, 401, 403, 404, 500, 503)
| KEEP @timestamp, service.name, http.response.status_code, message
| SORT @timestamp DESC
| LIMIT 100
~~~

### 4.2. Filtering by Time

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 hour
  AND @timestamp < NOW()
| KEEP @timestamp, service.name, message
| SORT @timestamp DESC
| LIMIT 100
~~~

`NOW()` returns the current timestamp. It can be combined with time spans such as `seconds`, `minutes`, `hours`, or `days` to build relative time windows. If reports use a business time zone, specify the time zone explicitly rather than assuming displayed values are in local time.

### 4.3. Full-Text Search with MATCH

`WHERE` can use `MATCH` to search content in `text` fields:

~~~esql
FROM logs-*
| WHERE MATCH(message, "connection timeout")
  AND @timestamp >= NOW() - 1 hour
| KEEP @timestamp, service.name, message
| SORT @timestamp DESC
| LIMIT 50
~~~

`MATCH` performs full-text matching similar to a `match` query in Query DSL. For phrase search, you can use `MATCH_PHRASE`. `LIKE` is suited for simple pattern matching, but does not replace full-text search: `LIKE` matches patterns on raw values and has different semantics from an analyzer.

For searches on indexed fields, `MATCH` and certain full-text functions must be placed in a `WHERE` immediately after `FROM` or close enough that the optimizer can push them down to the index query phase. Placing `STATS` or a table-altering command before it may render full-text search on indexed fields invalid. Place full-text filters early in the pipeline.

### 4.4. NULL and Exclusion Conditions

ES|QL uses three-valued logic: `TRUE`, `FALSE`, and `NULL`. `NULL` can appear when a document lacks a field, a field has a `null` value, or a field is unmapped in some indices.

~~~esql
FROM logs-*
| WHERE user.name IS NULL
| KEEP @timestamp, service.name, user.name, message
| LIMIT 20
~~~

The condition `WHERE user.name != "anonymous"` also excludes rows where `user.name` is `NULL`. If you want to keep rows missing `user.name`, write it explicitly:

~~~esql
FROM logs-*
| WHERE user.name != "anonymous" OR user.name IS NULL
~~~

Use `IS NULL` and `IS NOT NULL` to check for missing values. You can use `COALESCE` to replace `NULL` with a default value:

~~~esql
FROM logs-*
| EVAL actor = COALESCE(user.name, "unknown")
| KEEP @timestamp, actor, service.name
| LIMIT 20
~~~

## 5. EVAL: Creating and Transforming Columns

`EVAL` adds one or more columns computed from literals, fields, operators, or functions. This is the primary command for normalizing data directly inside a query.

~~~esql
FROM logs-*
| EVAL duration_ms = event.duration / 1000000.0
| KEEP @timestamp, service.name, event.duration, duration_ms
| LIMIT 20
~~~

Per ECS, `event.duration` is recorded in nanoseconds; dividing by one million converts it to milliseconds. Using the floating-point literal `1000000.0` ensures the division preserves fractional precision.

Multiple columns can be created in a single command:

~~~esql
FROM logs-*
| EVAL duration_ms = event.duration / 1000000.0,
       is_error = http.response.status_code >= 500,
       status_family = http.response.status_code / 100
| KEEP @timestamp, service.name, duration_ms, is_error, status_family
| LIMIT 20
~~~

Expressions within the same `EVAL` command can reference columns defined earlier in that command. If a new column name matches an existing column, the old column is replaced. Choose clear names to avoid accidentally overwriting source fields.

### 5.1. Type Casting

Use casts or type-conversion functions to normalize data:

~~~esql
ROW raw_status = "503", raw_duration = "812.5"
| EVAL status_code = TO_INTEGER(raw_status),
       duration_ms = TO_DOUBLE(raw_duration)
| KEEP status_code, duration_ms
~~~

You can use the `::TYPE` cast operator when the target type is known:

~~~esql
ROW raw_status = "503"
| EVAL status_code = raw_status::INTEGER
~~~

Type conversion can fail if the data is malformed. When reading heterogeneous data, check for `NULL` or warnings and handle them with appropriate conversion functions.

## 6. KEEP, DROP, and RENAME: Shaping the Result Table

### 6.1. KEEP: Retaining Only Needed Columns

~~~esql
FROM logs-*
| KEEP @timestamp, service.name, http.response.status_code, message
~~~

`KEEP` controls output columns and their order. Wildcards can select groups of fields, but in reports or public APIs, prefer an explicit field list.

### 6.2. DROP: Removing Columns

~~~esql
FROM logs-*
| DROP message, user.name
| LIMIT 20
~~~

`DROP` is useful when a source has many fields but some are unnecessary for subsequent steps. If a wildcard matches no fields, the query may error depending on the `unmapped_fields` configuration.

### 6.3. RENAME: Renaming Columns

~~~esql
FROM logs-*
| RENAME service.name AS service
| RENAME http.response.status_code AS status
| KEEP @timestamp, service, status, message
| LIMIT 20
~~~

Renaming makes tables easier to read, especially when source data uses nested ECS field names. If the new name already exists, the target column may be overwritten; avoid unintentional name collisions.

## 7. SORT and LIMIT: Ordering and Limiting Results

`SORT` orders rows by one or more expressions:

~~~esql
FROM logs-*
| SORT @timestamp DESC, service.name ASC
| LIMIT 100
~~~

By default, `NULL` is considered greater than other values: in ascending sort, `NULL` appears last; in descending sort, `NULL` appears first. You can specify `NULLS FIRST` or `NULLS LAST`.

`LIMIT` bounds the number of output rows:

~~~esql
FROM logs-*
| WHERE http.response.status_code >= 500
| SORT event.duration DESC
| LIMIT 10
~~~

This pattern finds the 10 error requests with the highest duration. `SORT` must precede `LIMIT` if the goal is to get the top 10 by that criterion. Placing `LIMIT` before `SORT` will sort only an already-truncated subset and may produce different results.

Under current default settings, ES|QL returns up to 1,000 rows without an explicit `LIMIT`. `LIMIT` can raise the returned row count up to 10,000 by default; cluster settings can adjust these thresholds. This is a limit on returned rows, not on processed documents. A `STATS` query can still read and aggregate the entire dataset before returning the grouped results.

## 8. STATS: Aggregating Data

`STATS` is the core command for turning a document table into a summary table. It can compute multiple aggregates in a single pass and optionally group by one or more `BY` expressions.

### 8.1. Aggregating the Entire Dataset

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 hour
| STATS requests = COUNT(*),
        avg_duration = AVG(event.duration),
        max_duration = MAX(event.duration)
~~~

Without `BY`, `STATS` returns a single row containing aggregates over all input data. `COUNT(*)` counts rows; `COUNT(field)` counts present values of the field. `SUM` totals numeric values; `AVG` computes the mean; `MIN` and `MAX` return the minimum/maximum values.

### 8.2. Grouping with BY

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 hour
| STATS requests = COUNT(*),
        avg_duration_ms = AVG(event.duration) / 1000000.0
  BY service.name
| SORT requests DESC
| LIMIT 20
~~~

Each `service.name` forms a group. The result has one row per service with its corresponding aggregates. Fields not included in the grouping expressions or aggregates are no longer in the table after `STATS`.

You can group by multiple fields:

~~~esql
FROM logs-*
| STATS requests = COUNT(*)
  BY service.name, http.response.status_code
| SORT service.name, http.response.status_code
~~~

Grouping by multiple fields increases group count according to the number of value combinations. With high-cardinality fields, large numbers of groups can consume significant memory and processing time.

### 8.3. Conditional Aggregates

`STATS` lets you attach a separate `WHERE` to each aggregate. This is useful when multiple metrics are needed from the same dataset:

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 day
| STATS total = COUNT(*),
        server_errors = COUNT(*) WHERE http.response.status_code >= 500,
        client_errors = COUNT(*) WHERE http.response.status_code >= 400
  BY service.name
| EVAL server_error_rate = ROUND(server_errors * 100.0 / total, 2)
| SORT server_error_rate DESC
~~~

A `WHERE` before `STATS` filters input rows for all aggregates and determines which groups appear. A `WHERE` attached to a single aggregate filters only the rows used for that aggregate; it does not filter other aggregates and does not exclude groups from the output. These two forms have different semantics.

### 8.4. Commonly Used Aggregate Functions

| Function | Meaning | Notes |
|---|---|---|
| COUNT(*) | Count rows | Suitable for counting documents |
| COUNT(field) | Count present values | Ignores NULL |
| SUM(field) | Sum of numeric values | Requires numeric field |
| AVG(field) | Average | Ignores NULL |
| MIN / MAX | Minimum / maximum value | Supports compatible types |
| MEDIAN(field) | Median | Less sensitive to outliers than average |
| PERCENTILE(field, n) | nth percentile | E.g., n=95 to compute p95 |
| COUNT_DISTINCT(field) | Estimated distinct value count | Uses an approximate algorithm, not an exact count |
| VALUES(field) | Set of unique values | Returns multivalue; order is not guaranteed |
| TOP(field, n) | Top values | Useful for top-value analysis |
| STD_DEV / VARIANCE | Standard deviation / variance | Measures dispersion |
| WEIGHTED_AVG | Weighted average | Requires specifying appropriate value and weight |

`COUNT_DISTINCT` is an approximate count based on HyperLogLog++. If a report requires exact counts under a business SLA, do not blindly treat `COUNT_DISTINCT` as an exact count.

`VALUES` returns deduplicated values without guaranteeing order. If you need sorted multivalues, use an appropriate multivalue function such as `MV_SORT`.

### 8.5. Grouping by Time Intervals or Buckets

You can group by time buckets to build hourly or daily reports:

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 1 day
| STATS requests = COUNT(*)
  BY hour = BUCKET(@timestamp, 1 hour), service.name
| SORT hour
~~~

`BUCKET` creates intervals of the chosen size aligned to the epoch. When you need time buckets aligned to calendar boundaries, use `TBUCKET`. Also check the `time_zone` directive of your version when reports require business time zones. Do not infer time zones implicitly from timestamp strings; date data is typically stored and processed in UTC.

## 9. Distinguishing WHERE Before STATS vs. WHERE Inside STATS

This is a common source of reporting discrepancies.

**Filtering before aggregation:**

~~~esql
FROM logs-*
| WHERE http.response.status_code >= 500
| STATS errors = COUNT(*) BY service.name
~~~

The result includes only services that have at least one 500+ error row.

**Filtering a specific aggregate:**

~~~esql
FROM logs-*
| STATS total = COUNT(*),
        errors = COUNT(*) WHERE http.response.status_code >= 500
  BY service.name
~~~

The result still includes services with successful requests and zero errors; the `errors` aggregate for that group is 0. Use the second approach when you need error rates over total requests.

## 10. DISSECT and GROK: Extracting Data from Strings

Legacy logs sometimes pack multiple attributes into a single `message` field. `DISSECT` and `GROK` extract strings into columns for filtering or aggregation.

### 10.1. DISSECT with Delimiters

`DISSECT` uses delimiter patterns to split consistently structured strings:

~~~esql
ROW message = "ERROR payment-api connection-timeout"
| DISSECT message "%{level} %{service} %{detail}"
| KEEP level, service, detail
~~~

`DISSECT` fits well when log formats have clear, stable delimiters. Created columns are typically `keyword`; use type-conversion functions if dates, numbers, or other types are needed.

### 10.2. GROK with Patterns

`GROK` uses regular-expression-based patterns and built-in pattern libraries:

~~~esql
ROW message = "ERROR payment-api connection-timeout"
| GROK message "%{LOGLEVEL:level} %{NOTSPACE:service} %{GREEDYDATA:detail}"
| KEEP level, service, detail
~~~

`GROK` fits when strings have more complex formats or variable components. Test patterns on representative data samples and monitor warnings when strings fail to match. `GROK` in ES|QL has specific limitations compared to the Grok processor in ingest pipelines; for instance, it does not support arbitrary custom pattern definitions or multiple fallback patterns in the same command.

If data has a stable structure and is queried frequently, consider parsing at ingest time to avoid repeating string parsing in every query.

## 11. ENRICH and LOOKUP JOIN: Adding Reference Data

Analysis often requires joining logs with master data such as service owner, product name, region, or IP classification. ES|QL supports two common approaches: `ENRICH` and `LOOKUP JOIN`.

### 11.1. ENRICH with Policies

`ENRICH` uses a pre-created and executed enrich policy. For example, index `service-catalog` has `service_id`, `team`, and `tier`. Create the policy:

~~~http
PUT _enrich/policy/service-owner-policy
{
  "match": {
    "indices": "service-catalog",
    "match_field": "service_id",
    "enrich_fields": ["team", "tier"]
  }
}
~~~

Execute the policy to build the enrich index:

~~~http
POST _enrich/policy/service-owner-policy/_execute
~~~

Then use it in a pipeline:

~~~esql
FROM app_logs
| ENRICH service-owner-policy ON service_id WITH team, tier
| KEEP @timestamp, service_id, team, tier, message
| LIMIT 100
~~~

`ENRICH` is suitable when reference data changes infrequently and the policy-preparation step is acceptable. When multiple records match, enriched data can be placed into multivalue columns rather than multiplying rows like an SQL join.

### 11.2. LOOKUP JOIN with a Lookup Index

`LOOKUP JOIN` uses an index configured in `lookup` mode. Example creating `host_inventory`:

~~~http
PUT host_inventory
{
  "settings": {
    "index": {
      "mode": "lookup"
    }
  },
  "mappings": {
    "properties": {
      "host.name": { "type": "keyword" },
      "team": { "type": "keyword" },
      "environment": { "type": "keyword" }
    }
  }
}
~~~

Join metric data with the lookup table:

~~~esql
FROM system_metrics
| LOOKUP JOIN host_inventory ON host.name
| KEEP @timestamp, host.name, team, environment, cpu.usage
| LIMIT 100
~~~

`LOOKUP JOIN` behaves closely to a `LEFT JOIN`: input rows are preserved if no matching record is found, with added columns set to `NULL`. If multiple lookup documents match a single row, the result produces one row per match. Therefore, ensure lookup keys are unique if business logic expects at most one reference record per event.

### 11.3. Choosing ENRICH or LOOKUP JOIN

| Criterion | ENRICH | LOOKUP JOIN |
|---|---|---|
| Reference data | Typically changes infrequently | Can change frequently |
| Preparation | Must create and execute an enrich policy | Requires an index in `lookup` mode |
| Multiple-match result | Can combine into multivalues | Produces multiple rows |
| Join key | Follows the defined policy | Can use one or more supported conditions |
| Best fit | Repeated enrichment against stable reference sets | Flexible lookup close to an SQL join |

`LOOKUP JOIN` has version-specific limitations. For instance, cross-cluster lookup support and certain join syntaxes were added in newer releases; lookup indices also have mode and structural requirements. Check documentation for your exact version before designing pipelines that depend on new features.

In Elastic Stack 9.0–9.1, `LOOKUP JOIN` is limited to a single match field and a single concrete index; wildcards are not yet supported. Lookup via Cross-Cluster Search is only available starting in 9.2.0. An index in `lookup` mode is also limited to one primary shard. These limitations may change in newer versions.

## 12. MV_EXPAND: Expanding Multi-Valued Fields

A field can contain multiple values. `MV_EXPAND` creates one row per value in the specified column while repeating the other columns.

~~~esql
ROW service = "checkout", tags = ["prod", "payments", "critical"]
| MV_EXPAND tags
| KEEP service, tags
| SORT tags
~~~

The result has three rows, corresponding to the three tags. This command is useful when you want to filter or aggregate by individual elements of a multivalue field.

`MV_EXPAND` changes the row count and does not guarantee preserving the order from an earlier `SORT`. If deterministic ordering is needed, re-apply `SORT` after `MV_EXPAND`. Some functions support only single values; when applied to a multivalue field, the result can be `NULL`. Use `MV_MIN`, `MV_MAX`, `MV_SUM`, `MV_FIRST`, `MV_LAST`, or `MV_SORT` when you need to process the entire value set without expanding into multiple rows.

## 13. A Complete Pipeline: Error Statistics by Service

Suppose the operations team needs a report for the last 24 hours showing total requests, 5xx errors, error rate, and p95 latency by service.

~~~esql
FROM logs-*
| WHERE @timestamp >= NOW() - 24 hours
| EVAL duration_ms = event.duration / 1000000.0
| STATS
    total_requests = COUNT(*),
    server_errors = COUNT(*) WHERE http.response.status_code >= 500,
    p95_duration_ms = PERCENTILE(duration_ms, 95),
    avg_duration_ms = AVG(duration_ms)
  BY service.name
| EVAL error_rate_pct = ROUND(server_errors * 100.0 / total_requests, 2),
       p95_duration_ms = ROUND(p95_duration_ms, 2),
       avg_duration_ms = ROUND(avg_duration_ms, 2)
| SORT error_rate_pct DESC, total_requests DESC
| LIMIT 50
~~~

Reading the pipeline step by step:

1. `FROM` selects all log indices matching the pattern.
2. `WHERE` restricts documents to the past 24 hours.
3. `EVAL` converts duration from nanoseconds to milliseconds.
4. `STATS` computes total requests, 5xx errors, p95, and average per service.
5. `EVAL` calculates error rate and rounds the metrics.
6. `SORT` ranks services with higher error rates first; on ties, services with more requests come first.
7. `LIMIT` returns at most 50 services.

This pipeline illustrates a summary report. It does not replace dashboards or alert rules when continuous monitoring is needed; in production, define time windows, late data handling, time zones, `NULL` handling, and alert thresholds per SLAs.

## 14. Calling ES|QL via the REST API

ES|QL can be executed through the `POST /_query` endpoint. Example querying error logs:

~~~http
POST /_query?format=json
{
  "query": "FROM logs-* | WHERE http.response.status_code >= 500 | KEEP @timestamp, service.name, http.response.status_code, message | SORT @timestamp DESC | LIMIT 20"
}
~~~

You can choose `json`, `csv`, `tsv`, or `txt` formats depending on how the application consumes results. JSON returns column metadata and data rows; tabular formats are convenient for report exports or quick inspection.

The account calling the API requires the `read` index privilege on the queried index, data stream, alias, or view. The `monitor_esql` cluster privilege only allows inspecting running queries; it does not grant permission to execute queries or retrieve async results.

### 14.1. Asynchronous Queries

For long queries or large datasets, you can use the async query API (added in Elasticsearch 8.13):

~~~http
POST /_query/async
{
  "query": "FROM logs-* | WHERE @timestamp >= NOW() - 7 days | STATS requests = COUNT(*) BY service.name | SORT requests DESC",
  "wait_for_completion_timeout": "2s"
}
~~~

If the query does not finish within the timeout, the response returns a query ID so the client can check results later:

~~~http
GET /_query/async/<query_id>
~~~

When results are no longer needed, delete the async query via the corresponding API to free resources held for it. The async API suits long analytical workloads, but still requires timeouts, access controls, and resource-limiting policies.

## 15. SET Directive and unmapped_fields

`SET` is an optional directive to adjust the behavior of a query. Example setting time zone:

~~~esql
SET time_zone = "Asia/Ho_Chi_Minh";
FROM logs-*
| WHERE @timestamp >= NOW() - 1 day
| STATS requests = COUNT(*) BY service.name
~~~

Settings in `SET` take higher precedence than request-body settings and cluster defaults. Only use settings supported by your current version's documentation.

When querying multiple indices with inconsistent mappings, a field may not exist in the mapping of some indices. `SET unmapped_fields` lets you choose how to handle this:

- `DEFAULT`: default behavior; a completely unmapped field can cause the query to fail.
- `NULLIFY`: treat unmapped fields as `NULL`.
- `LOAD`: read values from `_source` for unmapped fields, at higher cost than mapped fields.

Do not use `LOAD` to mask prolonged mapping drift. Standardize mappings across indices or data streams; use `NULLIFY`/`LOAD` only when you understand the type and performance consequences.

## 16. Common Limitations and Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Unknown column or unmapped field | Field missing from the queried index's mapping | Check mapping; consider `SET unmapped_fields` if appropriate for business logic |
| Type conflict | Same field has different types across indices | Cast to a common type or standardize mappings |
| WHERE does not find text as expected | Used comparison/`LIKE` instead of full-text search | Use `MATCH` or `MATCH_PHRASE` on `text` fields |
| Full-text query throws validation error | `MATCH` on indexed field placed after `STATS` or a pipeline-breaking command | Move full-text `WHERE` closer to `FROM` |
| Aggregate returns NULL | Missing field, `NULL`, or function does not support multivalues | Check `IS NULL`, `COALESCE`, and `MV_*` functions |
| Missing results after LIMIT | `LIMIT` placed before `SORT`/`STATS` or default result truncation | Fix `LIMIT` placement and check result truncation |
| Query returns fewer rows than expected | Default ES|QL returns at most 1,000 rows | Use explicit `LIMIT`; check max result truncation setting |
| LOOKUP JOIN fails to run | Lookup index not set to `lookup` mode or incompatible key field | Check index mode, mapping, and version |
| Results after MV_EXPAND out of order | `MV_EXPAND` does not preserve earlier sort order | Re-apply `SORT` after `MV_EXPAND` |
| GROK/DISSECT fails to extract all columns | Input string differs from pattern | Inspect real data, test pattern on representative samples, and check warnings |
| Query rejected with permission error | User/API key lacks `read` index privilege | Grant least-privilege read access for queried indices |

## 17. Optimizing ES|QL Pipelines

Several principles keep queries readable and reduce cost:

1. **Choose a narrow source:** use an appropriate index pattern, alias, or data stream; avoid wildcards covering all history if only a specific time range is needed.
2. **Filter early:** place `WHERE` conditions applicable to indexed fields close to `FROM`. This reduces the number of rows passing through subsequent steps.
3. **Full-text search early:** place `MATCH` and `MATCH_PHRASE` on indexed fields close to `FROM` to leverage the inverted index.
4. **Keep only needed fields:** use `KEEP` to make displayed data clear and avoid transferring large unnecessary columns.
5. **Compute purposefully:** use `EVAL` only to create columns needed for filtering, grouping, or reporting; avoid repeating heavy expressions.
6. **Aggregate before exporting:** if only KPIs are needed, use `STATS` instead of returning hundreds of thousands of documents to the application.
7. **Control cardinality:** grouping by fields with too many unique values creates many groups and increases memory consumption.
8. **Be cautious with enrichment:** filter data before `ENRICH`/`LOOKUP JOIN` whenever possible; limit enriched fields.
9. **Place LIMIT properly:** put `SORT` then `LIMIT` for top-N; do not limit input before `STATS` if the goal is aggregating the entire dataset.
10. **Measure on realistic workloads:** compare latency, row counts, memory pressure, and query warnings on data sized close to production.

Limiting returned rows does not mean limiting scanned documents. For example, `FROM logs-* | STATS COUNT(*)` can still process every matching document before returning one row. Optimization must focus on source, filters, cardinality, data types, and transformations—not just lowering `LIMIT`.

## 18. Practice Roadmap

Complete the following exercises in a test environment containing log data:

**Exercise 1 — Reading a source and selecting columns**

~~~esql
FROM logs-*
| KEEP @timestamp, service.name, message
| SORT @timestamp DESC
| LIMIT 20
~~~

Task: identify which indices are queried and explain what each row in the result represents.

**Exercise 2 — Filtering error events**

~~~esql
FROM logs-*
| WHERE http.response.status_code >= 500
  AND @timestamp >= NOW() - 1 hour
| KEEP @timestamp, service.name, http.response.status_code, message
| SORT @timestamp DESC
| LIMIT 100
~~~

Task: change the time window and compare the number of rows.

**Exercise 3 — Computing duration**

~~~esql
FROM logs-*
| EVAL duration_ms = event.duration / 1000000.0
| KEEP service.name, event.duration, duration_ms
| LIMIT 20
~~~

Task: explain the unit of `event.duration` and verify the converted values.

**Exercise 4 — Aggregating by service**

~~~esql
FROM logs-*
| STATS requests = COUNT(*),
        avg_duration = AVG(event.duration)
  BY service.name
| SORT requests DESC
| LIMIT 20
~~~

Task: add p95 duration and explain the difference between average and percentile.

**Exercise 5 — Calculating error rate**

~~~esql
FROM logs-*
| STATS total = COUNT(*),
        errors = COUNT(*) WHERE http.response.status_code >= 500
  BY service.name
| EVAL error_rate = ROUND(errors * 100.0 / total, 2)
| SORT error_rate DESC
~~~

Task: explain why `WHERE` inside `COUNT` differs from `WHERE` before `STATS`.

**Exercise 6 — Parsing messages**

~~~esql
ROW message = "ERROR payment-api connection-timeout"
| DISSECT message "%{level} %{service} %{detail}"
| KEEP level, service, detail
~~~

Task: change the input string and observe what happens when the pattern does not match.

**Exercise 7 — Enrichment**

Create an enrich policy `service-owner-policy`, execute the policy, and use `ENRICH` to add `team` and `tier` to logs. Verify that the resulting columns can be used in `WHERE` or `STATS`.

**Exercise 8 — Handling multivalues**

~~~esql
ROW service = "checkout", tags = ["prod", "payments", "critical"]
| MV_EXPAND tags
| STATS tag_count = COUNT(*) BY tags
| SORT tag_count DESC
~~~

Task: explain why a single input row produces multiple rows after `MV_EXPAND`.

## 19. Query Writing Checklist

- [ ] Selected the right index, data stream, alias, or view.
- [ ] Confirmed field mappings and data types.
- [ ] Applied accurate time bounds and business filters.
- [ ] Used `MATCH` for full-text search on `text` fields.
- [ ] Defined clear behavior for `NULL` and multivalue fields.
- [ ] Distinguished input filters from per-aggregate filters.
- [ ] Checked cardinality of grouping keys.
- [ ] Placed `SORT` before `LIMIT` when retrieving top-N.
- [ ] Checked result truncation limits.
- [ ] Verified `read` index privileges and async privileges if used.
- [ ] Checked version support before using new commands or functions.
- [ ] Benchmarked queries on workloads close to production.

## 20. Conclusion

ES|QL turns an Elasticsearch query into a pipeline that can be read and verified step by step. `FROM` selects data; `WHERE` filters rows; `EVAL` computes values; `KEEP`, `DROP`, and `RENAME` shape columns; `STATS` groups and aggregates; `SORT` and `LIMIT` determine order and output size. Commands like `DISSECT`, `GROK`, `ENRICH`, `LOOKUP JOIN`, and `MV_EXPAND` extend in-query data processing capabilities.

When building a pipeline, start with the data source and filter conditions, verify the meaning of each step, and only then aggregate and limit results. Properly understanding `NULL`, mappings, multivalues, cardinality, and version limits helps produce accurate reports and avoid unexpectedly expensive queries.

## Official References

- [ES|QL reference](https://www.elastic.co/docs/reference/query-languages/esql)
- [Basic ES|QL syntax](https://www.elastic.co/docs/reference/query-languages/esql/esql-syntax)
- [Source commands](https://www.elastic.co/docs/reference/query-languages/esql/commands/source-commands)
- [FROM command](https://www.elastic.co/docs/reference/query-languages/esql/commands/from)
- [WHERE command](https://www.elastic.co/docs/reference/query-languages/esql/commands/where)
- [EVAL command](https://www.elastic.co/docs/reference/query-languages/esql/commands/eval)
- [STATS command](https://www.elastic.co/docs/reference/query-languages/esql/commands/stats-by)
- [Aggregation functions](https://www.elastic.co/docs/reference/query-languages/esql/functions-operators/aggregation-functions)
- [DISSECT command](https://www.elastic.co/docs/reference/query-languages/esql/commands/dissect)
- [GROK command](https://www.elastic.co/docs/reference/query-languages/esql/commands/grok)
- [ENRICH command](https://www.elastic.co/docs/reference/query-languages/esql/commands/enrich)
- [LOOKUP JOIN command](https://www.elastic.co/docs/reference/query-languages/esql/commands/lookup-join)
- [MV_EXPAND command](https://www.elastic.co/docs/reference/query-languages/esql/commands/mv_expand)
- [Working with NULL values](https://www.elastic.co/docs/reference/query-languages/esql/esql-null-values)
- [ES|QL limitations](https://www.elastic.co/docs/reference/query-languages/esql/limitations)
- [Use the ES|QL REST API](https://www.elastic.co/docs/reference/query-languages/esql/esql-rest)
- [Run an ES|QL query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-esql-query)
- [Run an async ES|QL query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-esql-async-query)
