# Distinguishing Returned Line Count from Actual Total Events

> **Chapter:** Logs Visualization  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Learning Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

In Grafana Explore, an on-call engineer selects `{service_name="checkout"}` and sees **100 log lines**. Does that mean checkout emitted only 100 events during the selected time range? **Not necessarily.** The query may only return 100 entries due to a line limit; content filters may drop non-matching lines; logs might not be ingested yet, past retention, in another tenant, or split into multiple lines for a single event. One request can also emit multiple log records, whereas one log record can hold a multi-line stack trace.

Four numbers must be distinguished:

1. **Returned log lines/entries:** the records appearing in the query result and visualization.
2. **Processed lines/entries:** the volume Loki had to read/evaluate while executing the query, which can be far larger than the displayed results.
3. **Total entries matching the query:** the records matching selector, pipeline, and time range within the data Loki still retains.
4. **Total actual business events/requests:** the count of operations per business definition; not automatically identical to log line counts.

This lesson guides inspecting **query limits, direction, dedup, LogQL pipelines, `count_over_time`, `rate`, time range, step, labels, tenant, and retention**. Learners will hand-calculate a verification dataset, compare a Log query against a Metric query, inspect stats in Query inspector, and decide when metrics should be used instead of counting log lines.

**Learning Outcomes:** Explain why Explore only displays a subset of logs; distinguish returned entries from matching entries; write LogQL counts over defined windows; avoid summing overlapping time windows; inspect parsers/dedup/line limits; avoid confusing log lines with unique requests; hand off counts with explicit scope, formula, source, and limitations.

## 1. Five Concepts That Must Not Be Used Interchangeably

| Concept | Meaning | Example |
|---|---|---|
| **Log line / log entry** | A log record stored and returned by Loki; usually has timestamp, labels, and line content | A JSON record logging `payment timeout` |
| **Returned entries count** | Number of lines in the response after query execution and result limits | Explore displays 100 lines |
| **Processed entries count** | Data Loki had to scan/evaluate during query execution | Loki processed 80,000 lines to find 100 matching lines |
| **Total entries matching query** | Total records matching selector/pipeline in the query range if counting is not truncated | Metric query counts 4,250 log entries in 15 minutes |
| **Business event** | An application-defined activity: one request, payment, or login attempt | 1,000 requests even if they produce 5,000 log entries |

**One entry does not necessarily equal one event.** One request can emit start, completion, retry, and error logs. If multiline logs are not merged properly, one exception can span multiple entries. Conversely, a single JSON line can describe a batch containing multiple items.

### Quick Example

Suppose over 15 minutes:

- 4,250 checkout log entries match the selector.
- Grafana Explore shows only 100 entries due to **Line limit = 100**.
- Among those 4,250 entries there are 1,000 distinct request IDs; some requests emit multiple logs.
- 12 entries were sent twice due to collector retries (assuming un-deduplicated lab data).

You cannot conclude “checkout had 100 requests”, “there were exactly 4,250 requests”, or “there were 4,262 requests”. The number 100 is the **display/result limit**, 4,250 is the **log entry count matching the query**, and 1,000 is the **hypothetical unique request ID count**. To know business events, a proper definition and identifier are required.

## 2. Path from Log Source to Explore

~~~mermaid
flowchart LR
    A["Application / agent"] --> B["Collection pipeline, multiline, relabel"]
    B --> C["Loki ingest: tenant, labels, timestamp, line"]
    C --> D["LogQL selector + line filters + parsers"]
    D --> E["Loki query execution"]
    E --> F["Query limit / direction / response"]
    F --> G["Grafana Explore / Logs panel"]
    G --> H["Display / dedup / sort / transformations"]
    D --> M["Metric query: count_over_time / rate"]
    M --> N["Series / time buckets / Stat"]
~~~

Each step can change the visible count:

1. **Before ingest:** Agents can drop, sample, parse, or merge multiline logs.
2. **In Loki:** Queries only read matching tenants, labels, and time ranges; data past retention is no longer queryable.
3. **In LogQL:** Selectors, line filters, parsers, and label filters narrow the entry set.
4. **When returning the response:** Query limit and direction determine which entries return.
5. **In Grafana:** Dedup, sort, panel transformations, or display limits can alter how many rows viewers see.
6. **In metric queries:** `count_over_time`/`rate` aggregate entries per window; results are numbers or time series, no longer lists of log lines.

**To know which total you have, state which stage the total comes from.** “Total logs in the system” is too vague without specifying tenant, labels, time range, retention, filters, and entry definition.

## 3. How Do Log Queries and Metric Queries Differ in Loki?

The Grafana Loki data source can run **Log queries** to retrieve entries and **Metric queries** to compute numbers from logs.

| Query Type | Result | Example | Used For |
|---|---|---|---|
| **Log query** | Log entries with timestamp, labels, line | `{service_name="checkout"} |= "error"` | Reading content, investigating individual records |
| **Metric query** | Samples/series from range aggregations or LogQL math | `sum(count_over_time({service_name="checkout"}[5m]))` | Counting entries or computing rates over time |

### A Log Query Is Not a Total Count Report

~~~logql
{service_name="checkout"} |= "error"
~~~

This query only asks Loki to return **entries containing `error`** within the selected time range. Results are affected by line limit, direction, selector, pipeline, tenant, retention, and query permissions.

If Explore displays 100 entries, that is **100 returned entries**, not proof that only 100 entries matched in total.

### A Metric Query Is How You Compute Counts

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}[5m]
  )
)
~~~

The query counts **log entries matching the selector** in a 5-minute window at the evaluation time. If run as **Instant** at the end of the time range, the result is the entry count in the **5 minutes immediately preceding that end time**, not the total for the entire time range if the opened interval is longer than 5 minutes.

To count entries in 15 minutes ending at 10:15, run an Instant evaluation at 10:15 with range selector `[15m]` (if query/retention limits allow), or construct an explicit range/bucket query. Never take a 5-minute window result and call it a “15-minute total”.

## 4. Query Limits: Why Might Explore Show Only a Subset?

Log queries typically have a **limit** on returned entries. Grafana Explore also has a **Max lines/Line limit** option depending on version; the Loki API has a limit parameter capping returned results. Specific limits may be constrained by Loki configuration and Grafana UI settings.

### Example

Suppose:

- Total entries matching the query over 30 minutes: **12,400**.
- Explore requests at most **200** entries.
- Direction: **Backward**.

Results may contain only the **200 most recent entries** in the matching set, depending on the query engine and configuration. Switching direction to Forward may return the **earliest entries**. Neither represents all 12,400 entries.

| Property | Impact |
|---|---|
| **Limit** | Caps returned entries; does not define total existing entries |
| **Direction: Backward** | Prioritizes reading newest-to-oldest within the query scope |
| **Direction: Forward** | Prioritizes reading oldest-to-newest |
| **Time range** | Bounds the data eligible for inspection |
| **Line filters** | Drops non-matching entries before returning results |
| **Tenant / permissions** | Bounds the dataset the user is authorized to query |

### Experiment to Prove the Limit

1. Pick a query with many matching entries over 15 minutes.
2. Note the configured Line limit and Direction.
3. Run the Log query and record how many lines actually display.
4. Raise the limit within allowed bounds; observe whether results increase.
5. Run a Metric query `count_over_time` over the same scope and compare numbers.
6. If the Metric query returns 4,250 while the Log query returns only 200, record **200 returned / 4,250 matching entries** (provided both queries share the exact same selector/pipeline/time range).

**Do not raise the limit to millions just to count.** Returning millions of log lines to the browser wastes resources and solves the wrong problem for statistics.

## 5. Direction and Sorting Can Mislead Your Sense of Time

Explore typically supports ordering logs by time:

- **Backward:** newer records are prioritized.
- **Forward:** older records are prioritized.

Combined with a limit, the two directions can return **two different sets of entries**. This is helpful when inspecting latest logs or reconstructing an older sequence, yet it does not change the total number of entries matching the query.

### Example

In 1 hour there are 10,000 entries containing `timeout`:

| Direction | Limit | Displayed Entries | Proves the Total? |
|---|---:|---|---|
| Backward | 100 | 100 newest entries | No |
| Forward | 100 | 100 oldest entries | No |
| Backward | 1,000 | Up to 1,000 newest entries | No |
| Metric query counting 1h window | Not subject to log-line display limit | A total/series per query | Can count matching entries within query scope |

**Note:** If a user changes time range, direction, or line limit without recording it, before/after screenshots cannot be compared as a total measurement.

## 6. Dedup in Explore Neither Deletes Records Nor Counts Unique Events

Grafana Explore may provide **Deduplication** options to collapse similar log lines in the display, with modes such as:

- **Exact:** collapses identical lines.
- **Numbers:** treats changing numbers as equivalent in certain comparisons.
- **Signature:** collapses by normalized signature/content per UI mechanism.

Exact names and modes vary by version. Dedup makes **reading logs easier**; it does not replace counting in Loki.

### Example

~~~text
10:00:01 checkout timeout request=abc
10:00:02 checkout timeout request=def
10:00:03 checkout timeout request=ghi
~~~

If content is normalized and Dedup groups similar lines, the UI may show **one representative group** with a repeat count or a single merged line. That does not mean Loki stored only one entry, nor does it prove only one request occurred.

### Three Questions to Keep Separate

1. **How many entries did Loki store?** Use a metric query/appropriate ingestion statistics source.
2. **How many entries match the query?** Use a LogQL metric query with the corresponding selector/pipeline/time range.
3. **How many unique messages or unique requests occurred?** Define an event key and a reliable distinct-counting method; UI Dedup does not produce unique business event counts.

**Never write “Dedup showed 1 line so there was only 1 error”** in an incident report. State explicitly that it is **one repeated content group in the UI** if that is what was observed.

## 7. Selector and Pipeline: Which Entry Set Is Being Counted?

LogQL has two key parts:

1. **Stream selector:** selects streams by labels, e.g. `{environment="staging", service_name="checkout"}`.
2. **Pipeline:** filters content, parses labels/fields, filters by values, formats, or unwraps numbers from lines.

Example:

~~~logql
{environment="staging", service_name="checkout"}
  |= "timeout"
  | json
  | __error__ = ""
  | level = "error"
~~~

This query does not count “all checkout events”. It counts/displays **checkout entries in staging whose content contains `timeout`, parse cleanly as JSON, and have field `level=error`**.

### Each Step Changes the Population

| Component | Example | Impact |
|---|---|---|
| Stream selector | `{service_name="checkout"}` | Selects streams carrying matching labels |
| Line filter | `|= "timeout"` | Keeps only lines containing `timeout` |
| Regex line filter | `|~ "5[0-9]{2}"` | Keeps only lines matching regex |
| Parser | `| json`, `| logfmt`, `| regexp` | Extracts fields/labels from content |
| Post-parse label filter | `| level="error"` | Keeps entries with matching field/label `level` |
| Parser error filter | `| __error__=""` | Excludes entries with parse errors per this condition |

**Pipeline order matters.** Parsers running after line filters can reduce the number of lines parsed; filters after parsers can drop entries that fail to parse or lack required fields. Counting at the end only counts **entries surviving the entire pipeline**.

### Counting Matching Entries After the Pipeline

~~~logql
sum(
  count_over_time(
    {environment="staging", service_name="checkout"}
      |= "timeout"
      | json
      | __error__ = ""
      | level = "error"
    [15m]
  )
)
~~~

The result is the total entries matching **both selector and pipeline** in a 15-minute window at the evaluation timestamp. Removing the line filter or level filter may increase the count; the two queries measure **two different populations**.

## 8. Counting Entries with count_over_time

`count_over_time` is a LogQL range aggregation that counts **the number of log entries within the range selector** per stream/label set at each evaluation timestamp.

### Total Checkout Entries in the Last 5 Minutes

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="staging"}[5m]
  )
)
~~~

- `count_over_time(...[5m])`: counts entries in a 5-minute window.
- `sum(...)`: sums results across selected streams into a single total.
- **Instant** query type at the end of the time range: returns entries in the **5 minutes immediately before the evaluation timestamp**.

### Counting by Service

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging"}[5m]
  )
)
~~~

The result is one series per `service_name`, provided that label exists on the streams. To split by `level` when `level` is only a JSON field, parse/extract the field in the metric pipeline or design the selector accordingly; do not assume every parsed field is an indexed stream label.

### Counting Only Error Logs After Parsing JSON

~~~logql
sum(
  count_over_time(
    {environment="staging", service_name="checkout"}
      | json
      | __error__ = ""
      | level = "error"
    [5m]
  )
)
~~~

The count includes only JSON entries that parsed successfully with `level` equal to `error`. If the application emits plain text logs or uses a different key name, the result excludes them. That is the **query definition**, not the total of all business errors.

### Do Not Confuse count_over_time with Request Counts

If one request produces 4 entries matching the selector, `count_over_time` can add 4. This function does not automatically deduplicate by JSON field `request_id`. To count requests, use a properly instrumented request counter metric or a pipeline/data source capable of counting **unique request IDs** under a verified definition.

## 9. rate and count_over_time: Count Differs from Rate

| Function | Meaning | Illustrative Unit |
|---|---|---|
| `count_over_time(log-range)` | Number of entries in the window | entries / window |
| `rate(log-range)` | Rate of recorded entries in the window | entries / second |
| `bytes_over_time(log-range)` | Log bytes in the window | bytes / window |
| `bytes_rate(log-range)` | Log byte rate in the window | bytes / second |

### Example

Suppose checkout has 300 matching entries in 5 minutes:

~~~text
count_over_time = 300 entries / 5 minutes
rate ≈ 300 / 300 = 1 entry/second
~~~

This is an intuitive calculation for synthetic data. LogQL's `rate` returns the per-second rate based on entries in the range; when multiple streams exist, an aggregation such as `sum(rate(...))` is needed for the combined rate.

**Do not label `rate(log-range)` as “requests/s”** if one request can emit multiple log entries. The accurate unit is **log entries/s** (or events/s only if one entry = one event has been proven).

## 10. Range Queries, Instant Queries, and Time Step

LogQL metric queries can be evaluated at **one timestamp** or **multiple timestamps**:

| Mode | Interpretation | Result |
|---|---|---|
| **Instant** | Computes range aggregation at one evaluation timestamp | One number/series for the window immediately before the timestamp |
| **Range** | Repeats calculation at timestamps spaced by query step | A count/rate time series over time |
| **Log query** | Returns entries in the time range | Log list, subject to query limit/direction |

### Per-Minute Counts

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging"}[1m]
  )
)
~~~

Run as a Range query with a 1-minute step, each point represents entries in the **1-minute window ending at that evaluation timestamp**. When window and step are both 1 minute, windows align contiguously on evaluation ticks; inspect actual timestamps and window edges to avoid boundary misunderstandings.

### The Overlapping Windows Trap

If the query is:

~~~logql
sum(count_over_time({service_name="checkout"}[5m]))
~~~

and the Range query evaluates every **1 minute**, consecutive points count 5-minute windows overlapping by 4 minutes:

| Timestamp | Window | Entries |
|---|---|---:|
| 10:05 | 10:00–10:05 | 100 |
| 10:06 | 10:01–10:06 | 120 |
| 10:07 | 10:02–10:07 | 140 |

You must not sum `100 + 120 + 140 = 360` and call it total entries over 7 minutes; many entries appear in multiple windows. Each point is a **rolling count**, not an independent bucket count.

### Choosing for a Specific Question

- “How many log entries in the **last 15 minutes**?” → Instant query at end time, `count_over_time(...[15m])`, properly aggregated.
- “How did entry counts change **per minute**?” → Range query, `[1m]` window, `1m` step; verify alignment.
- “Show the newest log contents” → Log query, with limit/direction documented.
- “Is the log rate rising or falling?” → Metric query `rate(...[5m])`, unit entries/s.

## 11. Hand-Calculating a Verification Dataset

Suppose a lab log dataset is defined as: **one entry = one ingested JSON line**, no multiline splitting, no duplicates, and all within the queried tenant/retention.

### Per-Minute Data

| Minute | Checkout Entries | Payment Entries | Total |
|---|---:|---:|---:|
| 10:00–10:01 | 20 | 10 | 30 |
| 10:01–10:02 | 25 | 12 | 37 |
| 10:02–10:03 | 35 | 18 | 53 |
| 10:03–10:04 | 40 | 20 | 60 |
| 10:04–10:05 | 30 | 15 | 45 |
| **5 minutes** | **150** | **75** | **225** |

If Explore runs a Log query limited to 50 lines, it may display **at most 50 entries** from the matching set, depending on direction. Metric query:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging", service_name=~"checkout|payment"}[5m]
  )
)
~~~

at an Instant evaluation at exactly 10:05 is expected to yield:

| Service | Expected Count |
|---|---:|
| checkout | 150 |
| payment | 75 |
| **Total** | **225** |

### Independent Check

~~~text
Total = 20 + 25 + 35 + 40 + 30
      + 10 + 12 + 18 + 20 + 15
      = 225 log entries

average checkout rate = 150 / 300 = 0.5 entries/s
average payment rate  = 75 / 300 = 0.25 entries/s
average overall rate  = 225 / 300 = 0.75 entries/s
~~~

**Condition for expected values:** The dataset is constructed so exactly 225 entries match the selector and time range, with no out-of-range entries, no drops, and no duplicates. In a real environment, verify actual timestamps and selectors rather than expecting a query to match synthetic numbers.

### When One Request Emits Multiple Logs

Suppose the 225 entries above belong to 80 unique request IDs:

| Metric | Result | Unit |
|---|---:|---|
| Matching entries | 225 | log entries |
| Unique requests | 80 | requests |
| Average entries/request | 225/80 = 2.8125 | entries/request |

`count_over_time` gives **225**, not 80. To prove 80 requests, you need a reliable source/logic for distinct request IDs; never divide 225 by an average multiplier and call it a request count.

## 12. One Entry May Not Equal One Event: Multiline and Duplicates

### Multiline Logs

An exception may be emitted as:

~~~text
2026-12-08T10:02:00Z ERROR payment failed
  at PaymentHandler.process(...)
  at CheckoutService.submit(...)
  caused by: upstream timeout
~~~

If the collector **does not merge multiline logs** and ships each line as a separate entry, a query may count 4 entries for one exception. If the pipeline merges them into a single entry, the count may be 1. Which is right depends on your “event” definition and the agent/collector config **before Loki ingestion**.

Do not hack the query to divide by a fixed stack trace line count; inspect the multiline pipeline, parsers, and ingestion schema.

### Duplicate Ingestion

An agent retrying a payload, two pipelines tailing the same file, or an application logging one event at two layers can create duplicate entries. Loki queries count **the entries stored and returned by the backend**, without automatically proving all are unique business events.

**Check:** collector pipeline, source identity, labels, retry behavior, event IDs, timestamps, and specific HA/dedup mechanisms in use. Do not assume Loki's internal storage replication automatically multiplies counts by replica factor; distinguish **storage/ingest replication** from **duplicate logical writes**.

### Event ID and Request ID

If the application emits `event_id` or `request_id`, you can use it to **spot-check samples and detect duplicates**. However:

- `count_over_time` still counts log entries, not distinct IDs.
- High-cardinality identifiers generally should not become **indexed stream labels** in Loki.
- Identifiers can be stored in structured metadata or log bodies per schema, then queried/investigated in a controlled manner.
- If exact unique counts are needed at scale, use an analytics/aggregation system designed for distinct counting, or a properly instrumented metric counter.

## 13. How Do Parsers, Structured Metadata, and Parse Errors Affect Counts?

LogQL supports parsers such as `json`, `logfmt`, `regexp`, `pattern`, and pipeline filters. Parsers extract fields from the log body to filter/count semantically, yet **parsers do not automatically turn one log line into multiple business events**.

### JSON Example

~~~json
{
  "timestamp": "2026-12-08T10:02:00Z",
  "service": "checkout",
  "level": "error",
  "event": "payment_timeout",
  "request_id": "req-demo-123",
  "duration_ms": 820
}
~~~

LogQL:

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}
      | json
      | __error__ = ""
      | level = "error"
    [5m]
  )
)
~~~

The result counts JSON entries that parse cleanly and have `level` equal to `error`. If the parser hits an invalid line, `__error__` is attached; filtering `__error__=""` excludes entries with parse errors. Having a total **smaller than the initial selector's line count** can be accurate for that pipeline.

### Distinguishing Stream Labels and Parsed Fields

| Data Type | Example | Impact |
|---|---|---|
| **Stream label** | `service_name="checkout"` | Can be used in selectors to pick streams |
| **Parsed field** | JSON `level="error"` after `| json` | Can be used in post-parse pipeline filters |
| **Structured metadata** | `trace_id`, `request_id` stored as metadata per schema | Useful for querying/correlation; not automatically an indexed stream label |
| **Display field** | Column name after a Grafana transformation | Does not necessarily exist in Loki |

If `level` is a JSON field and the query uses selector `{level="error"}`, it may miss data because it is not a stream label. Conversely, using `| json | level="error"` when `level` is already a stream label can be unnecessary and costly parsing.

### Counting Parse Errors Separately

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}
      | json
      | __error__ != ""
    [5m]
  )
)
~~~

This query helps count entries generating parser errors in a specific pipeline, provided your query/version supports the syntax and chosen parser. Verify in Explore before using it as a log-quality KPI.

## 14. Labels, Stream Cardinality, and Scoped Totals

A Loki stream is identified by its **label set**. One service can have multiple streams across clusters, pods, namespaces, or levels. When `count_over_time` returns one series per stream, obtaining a per-service total requires proper aggregation:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging"}[5m]
  )
)
~~~

### Example

| environment | cluster | service | pod | Count |
|---|---|---|---|---:|
| staging | stg-a | checkout | checkout-1 | 50 |
| staging | stg-a | checkout | checkout-2 | 40 |
| staging | stg-a | payment | payment-1 | 25 |

Results:

| Aggregation | checkout | payment |
|---|---:|---:|
| `sum by (service_name)` | 90 | 25 |
| `sum by (service_name,pod)` | checkout-1=50, checkout-2=40 | payment-1=25 |
| `sum(...)` | 115 overall | — |

### Losing Labels Can Distort Scope

- `sum(...)` drops all labels and produces one overall sum.
- `sum by (service_name)` keeps service but merges environment/cluster unless filtered beforehand.
- `sum by (environment,cluster,service_name)` preserves each deployment's scope.
- `sum by (pod)` splits a service into many pieces or creates high cardinality.

Do not call `sum by(service_name)` the “system-wide checkout total” if the query does not explicitly fix environment and tenant.

### High Cardinality

Do not arbitrarily turn `request_id`, `trace_id`, `user_id`, dynamic URLs, or message content into stream labels. Labels with nearly unique values per entry inflate stream count/index overhead and make queries expensive. Keep identifiers in the log body/structured metadata where suitable for drill-down, not as default grouping dimensions on overview dashboards.

## 15. Time Range, Timezone, Retention, and Tenant: Which Total Is Being Computed?

“Total entries in 24 hours” is only meaningful when knowing **which 24 hours**, where the data lives, and who is permitted to query it.

| Configuration | Scope |
|---|---|
| `from=now-15m&to=now` | 15 minutes prior to opening time |
| Absolute range | A fixed historical interval |
| Instant metric query with `[5m]` | 5 minutes preceding the evaluation timestamp |
| Range query with `[5m]` and 1m step | Multiple overlapping 5-minute windows |

If a Log range and an Instant Metric query do not share the same **start/end/evaluation time**, the two results are not a direct comparison.

### Timezone

Loki timestamps represent instants in time; Grafana can display them in browser timezone, UTC, or dashboard timezone. A log at `10:00Z` may display as `17:00` in UTC+7. Record the timezone during manual comparisons rather than converting timestamps mentally.

### Retention

Loki can only return data still within storage/retention and queryable. If asked for a 30-day total when the tenant only retains 7 days, queries cannot reconstruct the expired 23 days. A separate metric counter/recording rule may have different retention from log data; state that difference when comparing.

### Tenant and Permissions

In multi-tenant Loki, identical selectors and time ranges against **different tenants** can return different totals. Grafana datasource/credentials determine the tenant or tenant header per configuration. Testers must document the exact data source UID/tenant scope and never alter headers to bypass permissions.

**Never report a “company-wide total” from a single tenant** without verifying that other tenants do not hold part of the target data.

## 16. Grafana Explore: Inspecting Line Counts and Query Statistics

Explore may display:

- **Log lines:** entries returned in the response.
- **Log volume:** a chart summarizing log counts across time buckets, depending on query/UI.
- **Query inspector / stats:** query execution metadata such as duration, bytes/lines processed, entries returned, or backend statistics if provided.
- **Dedup:** grouping repeated content for easier reading.

### Do Not Confuse Numbers in Query Inspector

Field names vary by Loki/Grafana version, though common concepts include:

| Statistic | Meaning | Does Not Mean |
|---|---|---|
| **Total entries returned** | Number of entries returned by the response | Total of all ingested log entries |
| **Total lines processed** | Number of lines the backend scanned while executing the query | Unique requests/events |
| **Total bytes processed** | Volume of data scanned | Number of bytes currently displayed |
| **Execution time** | Query execution duration | Ingestion latency/end-to-end delay |
| **Queue time** | Wait time in the query path | Business request wait time |
| **Entries displayed** | Lines shown in UI after display limits | Total entries matching selector |

Not every version or query displays all of these fields. **Use actual field names and values from the inspector**, never inventing numbers to complete a report.

### Log Volume Histogram

Log volume shows the **time distribution of logs** for the current query. When reading it:

1. Record the active selector/pipeline and time range.
2. Read the bucket interval/width.
3. Inspect the volume metric query if surfaced by the UI or inspector.
4. Distinguish each bucket's value from the total across the entire range.
5. If points represent rolling windows, do not sum them like independent buckets.

**A tall histogram does not necessarily mean many business events.** It could reflect noisy debug lines, many log entries per request, or repeated stack traces.

### Testing a Query with a Small Limit

Set a low Line limit in Explore to view the 20 newest lines. Then run a Metric query counting 15 minutes. If the Metric query returns a larger number, that can demonstrate the **display limit truncated the results**; ensure selector/pipeline/time range remain identical.

## 17. Table and Stat Panels: Reducers Do Not Turn Truncated Entries into Totals

A Logs panel displays an entry list. Using Table/Transformations, designers can Extract fields from JSON/logfmt, Filter data by values, Group by a field, Reduce to a single value, or Organize fields.

### Common Mistake

Explore Log query returns 100 entries due to Line limit. A panel applies Reduce → Count and Stat displays **100**. A viewer writes “there were 100 errors in 15 minutes”.

What was actually proved is only that **100 entries in the input frame** were returned and counted. If the query was capped, Stat cannot recover entries that were never returned.

### Compute Totals with a Metric Query First

Instead of downloading tens of thousands of log lines and Reducing in the panel, use:

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="staging"}[15m]
  )
)
~~~

Choose **Instant query** at the right end time and display the count in a Stat panel. This is a backend count with an explicit window definition, generally much more efficient than shipping all log lines to the browser.

### When You Need a Table by Service/Level

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="staging"}
      | json
      | __error__ = ""
      | level = "error"
    [5m]
  )
)
~~~

The metric data frame outputs one series per service; use Table/Transformations to format it. Ensure the `service_name` label is preserved in the output and not stripped by field overrides/renames.

## 18. From Log Entries to Business Events: When Must Metrics Be Used?

If the question is “How many **HTTP requests**?”, “How many **successful payments**?”, “How many **login attempts**?”, or “How many **orders created**?”, log lines are only a proxy if instrumentation guarantees **one business event = one entry** with no duplicates or loss.

### Source Selection Table

| Question | Preferred Source | Why |
|---|---|---|
| How many log entries contain timeout? | Loki `count_over_time` | Counts log records matching selector/pipeline |
| Current logs/s rate? | Loki `rate` | Counts entries over a time window |
| How many HTTP requests? | Prometheus request counter/metrics | Instrumented to measure requests regardless of log lines per request |
| How many successful payments? | Business event counter/warehouse with event contract | Ensures event uniqueness and final status |
| How many sampled trace IDs? | Appropriate Tempo search/query | Traces may be sampled and do not represent full traffic |
| How many unique request IDs in logs? | Distinct-capable analytics/aggregation or event-aware pipeline | `count_over_time` does not automatically deduplicate by field |

### Example of One Request Emitting Multiple Log Lines

~~~text
INFO request_started request_id=req-1
INFO inventory_checked request_id=req-1
WARN retrying_payment request_id=req-1
ERROR payment_timeout request_id=req-1
INFO request_completed request_id=req-1
~~~

One request emits **5 log entries**. `count_over_time` with the checkout selector counts 5, whereas Prometheus `http_requests_total` increments by 1 if instrumented once per request.

If the query filters `|= "ERROR"`, it counts 1 entry; that still does not prove 1 failed request if multiple error logs can occur per request or if failures omit that keyword. Define the **event contract** and use the appropriate business metric.

### Do Not Count Uniques by Summing Buckets

One request ID can span multiple minutes. If a dashboard counts entries per minute and sums across an hour, you are summing entries (which may be valid for total log lines), not unique request IDs in the hour. Unique IDs require distinct evaluation over the full interval or a properly instrumented counter/business metric.

## 19. Cardinality and Query Cost: Do Not Fetch Everything Only to Count in the Browser

Log queries with huge limits can scan and transfer massive data, especially with broad selectors and long time ranges. Metric queries with `count_over_time` return smaller numbers/time series, yet the query still has to **read log entries in the window** to compute them.

### Controlling Cost Safely

1. **Choose sufficiently narrow stream labels:** tenant/environment/service/cluster as needed.
2. **Use cheap line filters before parsers** when semantics allow, e.g., `|= "timeout"` before `| json`.
3. **Limit the time range** and pick a window matching the question.
4. **Never group by `request_id`/`trace_id`** on overview dashboards.
5. **Use metric queries** instead of returning tens of thousands of lines to the browser.
6. **Monitor Query inspector:** bytes/lines processed, duration, queue time, entries returned if available.
7. For frequent KPIs, consider **recording/metric pipelines** or application-instrumented metrics rather than repeating heavy log queries.

### Frontend Filters Do Not Reduce Backend Load

Hiding rows via Grafana transformations after Loki has returned data **does not make Loki process less**. To reduce scanned data, narrow the Loki selector/pipeline, shorten the time range, or use an aggregation query.

### Do Not Group by High-Cardinality Labels

Grouping by `service_name` or `level` usually has manageable cardinality; grouping by `request_id`, `trace_id`, or `user_id` can generate millions of series. On overview dashboards, group by stable operational dimensions and reserve identifiers for drill-down.

## 20. Verification Workflow for Any “Total Logs” Number

Before putting a number into an incident report, proceed step by step:

1. **Define the question:** total entries, entries with `level=error`, displayed log lines, or business requests?
2. **Record the scope:** tenant, data source UID, environment, cluster, service, time range, timezone.
3. **Record the query selector:** exact labels used; do not rely on display titles.
4. **Record the pipeline:** line filters, parsers, field filters, `__error__`, `unwrap` if present.
5. **Record Log query limit/direction/dedup:** how many lines returned, what order, whether UI collapsed repeats.
6. **Run a Metric query:** use `count_over_time` with the proper window; Instant at end time if needing a single window total.
7. **If needing a time series:** record step and range selector; check whether windows overlap or leave gaps.
8. **Inspect query stats:** entries returned vs. lines processed/bytes processed if provided by backend.
9. **Hand-check a slice:** compare one minute or one service against a small verified dataset.
10. **Check duplicates/multiline:** inspect collector, request/event IDs, multiline config, and ingest pipeline.
11. **Cross-check business metrics:** if asking about requests/payments, compare with instrumented counters/business sources.
12. **Document limitations:** retention, sampling, ingestion delay, permissions, tenant coverage.
13. **Save evidence:** query, timestamps, expected/observed, inspector stats, and conclusions.

### Recommended Conclusion Phrasing

> “Within the stated tenant and time range, LogQL selector/pipeline X counted N **matching log entries**. Explore displayed M entries due to limit L and direction D. This represents log records, not unique request IDs; request counts were verified separately against metric Y.”

This phrasing clarifies that **M, N, and business count** are three distinct numbers.

## 21. Troubleshooting: When Line Counts and Totals Disagree

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| Explore shows 100 lines while count query is 4,250 | Low line limit | Compare limit and metric count with identical selector/time range |
| Forward and Backward return different lines | Direction picks head/tail of result set | Record direction; do not treat either slice as the total |
| Dedup shows only one log group | UI is collapsing similar content | Disable dedup to inspect entries; count via metric query |
| `count_over_time` exceeds request count | One request generates multiple logs | Cross-check request counter/business metric |
| Count is lower than Log query expectation | Selector/pipeline too narrow, parser error, different time range | Check each pipeline stage and `__error__` |
| Count doubled | Duplicate logical ingestion or query summing multiple sources | Check collector/source identity, labels, query |
| Service total lower than sum of pods | `sum`/`by`/labels or selector incomplete | Inspect stream labels and aggregation |
| Staging count includes production | Missing environment selector or tenant scope | Add selector; verify tenant/data source |
| Per-minute counts summed exceed 1-hour total | Range selector longer than query step, windows overlap | Use non-overlapping windows or Instant over full range |
| Metric query returns a number while Log query shows a subset | Response limit | May be expected; report returned vs. matching |
| Log volume histogram disagrees with Stat | Different bucket interval, query scope, or aggregation | Check volume query/time range/step |
| Table Stat shows 100 after Reduce Count | Input frame was capped by limit | Count using LogQL metric query instead of Reducing returned rows |
| Query stats `lines processed` is huge | Broad selector or expensive parser | Narrow labels/time range, filter before parsing |
| `level="error"` in selector finds nothing | `level` is a JSON field, not a stream label | Use `| json | level="error"` |
| `json` causes count to drop | Parser errors or missing/renamed keys | Check `__error__`, schema, and field names |
| No data even though application logs exist | Wrong tenant/timezone/labels, retention, or permissions | Explore with the right data source and scope |
| One exception counted as multiple entries | Multiline not merged at collector | Inspect multiline pipeline before ingest |
| `count_over_time` does not count unique requests | Function counts entries, not distinct IDs | Use metrics/business events or distinct-capable analytics |
| Range query chart yields huge sum when adding points | Rolling windows overlap | Read each point as its own window; never sum rolling points |
| Older counts are unusually low | Logs expired retention or arrived late | Check retention and ingestion lag |
| Counts changed after deployment | Pipeline labels/parser/collector changed | Compare ingest versions/configs and queries |

**Debugging sequence:** clarify “what is being counted?” → scope/tenant/time → selector → pipeline → query limit/direction → count window/step → dedup/transforms → ingest duplicates/multiline → cross-check business metrics.

## 22. Hands-On Lab: Proving 100 Lines Does Not Mean 100 Events

**Context:** The `Checkout logs` dashboard needs to show recent logs and a Stat for total entries over 15 minutes. The lab provides a Loki data source, sample JSON data, or an equivalent dataset. Do not run broad queries against production just for practice.

### Phase A — Preparation and Definitions

1. Record Grafana version, Loki data source UID, tenant/scope (if provided), time range, and timezone.
2. Verify actual stream labels such as `environment`, `service_name`, and `cluster`.
3. Select a 15-minute window containing checkout data and inspect log lines in Explore.
4. Record Line limit and Direction; toggle Dedup on/off to observe UI differences.
5. Determine whether each log entry in the lab dataset corresponds to one request; if not, document the event contract.

### Phase B — Log Query and Limits

6. Run:

~~~logql
{environment="staging", service_name="checkout"} |= "error"
~~~

7. Set a low Line limit (e.g., 20) and record displayed entries.
8. Increase the limit within lab bounds and note how displayed entries change.
9. Switch Backward to Forward and note the newest vs. oldest entry sets.
10. Enable Dedup (if available in UI) and record displayed lines/groups; explain why this is not a backend count.

### Phase C — Metric Query Counting Entries

11. Run an **Instant query** at the end of the time range:

~~~logql
sum(
  count_over_time(
    {environment="staging", service_name="checkout"} |= "error" [15m]
  )
)
~~~

12. Record the count and compare against the Log query using the exact same selector/pipeline/time range. If the Log query limit was 20 and the count is higher, explicitly report returned vs. matching.
13. Run an additional count query grouped by service or level if supported by the schema; do not assume `level` is a stream label.
14. For JSON logs, parse and filter `level=error`; record entries dropped by the parser/filter.

### Phase D — Testing Range and Overlapping Windows

15. Run `count_over_time(...[5m])` as a Range query with step `1m`.
16. Record three evaluation timestamps and their corresponding 5-minute windows.
17. Demonstrate why summing rolling count values does not yield a 7/15-minute total.
18. Run a `[1m]` window with step `1m` in the lab to inspect per-minute counts; reconcile one bucket against a small dataset.
19. Test `rate(...[5m])` and confirm the unit is log entries/s, not arbitrarily renamed to requests/s.

### Phase E — Cross-Checking Business Figures

20. Using the synthetic dataset: 225 log entries across 80 request IDs; prove `count_over_time` counts entries rather than 80 requests.
21. If a Prometheus request counter exists, compare request counts against log entries over the same population/time range; note instrumentation differences.
22. If `event_id`/`request_id` exists, check duplicate samples without promoting identifiers into high-cardinality stream labels.
23. Check multiline/duplicate ingestion in the lab config or simulated dataset; do not modify production pipelines.

### Phase F — Handoff

24. Build a Logs panel showing recent entries with an explicit limit and a Stat panel using a Metric query counting 15 minutes.
25. Name/describe them to distinguish “Log entries returned” from “Matching log entries / 15m”; never label them “Requests” without proving equivalence.
26. Use Query inspector to record real stats (if provided) and explain why lines processed differs from entries returned.
27. Save the lab dashboard, reload it, and verify query/time/limit remain intact.
28. Record PASS/FAIL conclusions and retention/tenant/ingestion limitations.

### Required Evidence

| Evidence | PASS Criterion |
|---|---|
| Scope | Data source UID, tenant, labels, time range/timezone |
| Log query | Selector/pipeline, limit, and direction |
| Returned lines | Actual displayed entry count, not called the total |
| Metric query | `count_over_time` with matching selector/pipeline/window |
| Window/step | Distinguishes Instant, Range, and overlap |
| Dedup | Explained as presentation only, not deletion or unique count |
| Event contract | Explicitly notes one event can emit multiple log entries |
| Business count | Uses appropriate metrics/event source if request/payment count is needed |
| Query stats | Returned vs. processed/bytes if inspector provides them |
| Missing data | No data/null/retention/tenant properly identified |
| Dashboard | Logs panel and Stat count clearly named |
| Reproducibility | Includes query, expected/observed, and limitations |

## 23. Self-Assessment Questions

1. Does Explore showing 100 lines when Line limit = 100 prove total logs in the time range is 100?
2. Distinguish **entries returned**, **lines processed**, and **entries matching query**.
3. Why can Forward and Backward return two different sets of logs under the same limit?
4. Does Exact/Numbers/Signature Dedup cause Loki to delete data or count unique request IDs?
5. What number does `count_over_time(...[5m])` return at an evaluation timestamp?
6. How do `count_over_time` and `rate` differ in units?
7. Why does a `[5m]` Range query with `1m` step create overlapping windows?
8. How do you obtain total entries over the 15 minutes ending at a selected time?
9. Why might `sum by(service_name)` merge staging and production?
10. If `level` is a JSON field, why might `{level="error"}` be incorrect?
11. How does `__error__=""` affect the set of counted entries?
12. Why might one request produce 5 log lines while a Prometheus request counter increments by only 1?
13. When might a single exception stack trace be counted as multiple entries?
14. Why should `request_id` generally not be a stream label?
15. Does a Log query's line limit automatically truncate a `count_over_time` metric query to the same line count?
16. What information can Query inspector reveal about lines/bytes processed?
17. Why is a Log volume histogram not automatically the count of unique business events?
18. Once Loki logs have expired retention, can you still query the full historical total?
19. Why record tenant/data source UID when reporting a log total?
20. If the question is the number of successful payments, which source is better suited than log lines?
21. Why does Stat Reduce Count over a limited frame fail to prove total entries?
22. How can you reconcile a single minute against sample data without loading thousands of logs?
23. When should `rate(log-range)` be used and how should its unit be set?
24. Why must rolling count points not be summed to compute a full-range total?

## 24. Checklist Before Publishing Log Counts

1. **Name the exact quantity measured:** lines returned, entries matching, log entries/s, or unique business events.
2. **Record query scope:** tenant, data source UID, environment, cluster, service, time range, timezone.
3. **Record selector and pipeline:** line filters, parsers, field filters, `__error__`, `unwrap`.
4. **Record limit/direction:** Explore may return only a subset; note Forward/Backward and line limit.
5. **Check dedup:** UI-grouped lines are not stored record counts.
6. **Use metric queries to count:** `count_over_time` for entries in a window, `rate` for entries/s.
7. **Choose the right query type:** Instant for a single window at end time, Range for stepped trends.
8. **Never sum overlapping windows:** `[5m]` every `1m` produces rolling counts.
9. **Scoped aggregation:** preserve environment/cluster/service when needed; never group by high-cardinality IDs.
10. **Define the event contract:** one request can emit multiple logs; multiline can split one event into many entries.
11. **Check duplicates and ingestion:** collector retries, multiple sources, drops, parsing, and retention.
12. **Cross-check business metrics:** use Prometheus/business counters for request/payment counts.
13. **Read Query inspector:** distinguish entries returned, lines processed, bytes processed, and execution time.
14. **Distinguish No data from zero:** empty query, parser errors, retention, or permissions do not mean zero errors.
15. **Protect labels/IDs:** avoid placing PII/secrets in dashboards, screenshots, or improper stream labels.
16. **Measure performance:** narrow selectors/time ranges, filter before parsing, use metric queries instead of pulling all lines.
17. **Label panels clearly:** “Log entries / 15m” is not “Requests / 15m” without proven equivalence.
18. **Save reproduction evidence:** query, expected/observed, timestamps, inspector stats, and data limitations.

**Takeaway:** The line count you see in Grafana is **the number of entries returned and displayed under specific query conditions**. To find matching log entries in a window, use a **LogQL metric query such as `count_over_time`** with explicitly defined selector, pipeline, time range, and aggregation. To find request or business event counts, use an **event contract or metric counter** demonstrating that mapping. Do not let line limits, dedup, rolling windows, multiline splitting, or duplicate ingestion turn a displayed number into a false conclusion about the system.

### Official References

- [Grafana Loki — Log queries and query limits](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Loki — Metric queries: count_over_time, rate, bytes_rate](https://grafana.com/docs/loki/latest/query/metric_queries/).
- [Grafana Loki — LogQL query examples](https://grafana.com/docs/loki/latest/query/query_examples/).
- [Grafana Loki — Labels and cardinality](https://grafana.com/docs/loki/latest/get-started/labels/).
- [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/).
- [Grafana — Explore logs and log volume](https://grafana.com/docs/grafana/latest/visualizations/explore/logs-integration/).
- [Grafana — Explore inspector and query statistics](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/).
- [Grafana Loki — Retention](https://grafana.com/docs/loki/latest/operations/storage/retention/).
