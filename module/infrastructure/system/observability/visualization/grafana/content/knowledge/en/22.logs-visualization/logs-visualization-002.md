# Distinguishing Source Label Filtering from Log Content or Field Filtering in Grafana

## 1. Why Distinguish Three Ways of Filtering Logs?

When investigating the `checkout` service, an on-call engineer opens Grafana Explore with Loki to find timeout errors in production. There are at least three distinct questions:

1. **Which service/environment do the logs belong to?** — selecting the right group of log streams using **stream labels** such as `service_name`, `environment`, and `cluster`.
2. **What content does the log line contain?** — searching for the string `timeout` or a text pattern inside the **raw log line**.
3. **What value does a data field inside the log have?** — parsing JSON/logfmt to filter `level="error"`, `status_code >= 500`, or `duration > 1s`.

These three filtering methods are not equivalent. Using one in the wrong place can cause the query to return no results, scan too much data, or return a set of logs with the wrong meaning. For example, placing `level="error"` inside the stream selector only works if `level` is actually a **stream label**; if `level` only resides inside the JSON message, you must parse first and then filter the field.

This lesson belongs to the **Logs Visualization** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **stream selector** from **line filter** and **parsed-field filter** in LogQL.
2. Understand that stream labels identify log streams and enable index-based selection; know why high label cardinality is costly.
3. Correctly use `=`, `!=`, `=~`, and `!~` in stream selectors; distinguish them from `|=`, `!=`, `|~`, and `!~` in line filtering.
4. Filter raw content with literal strings/regexes, then parse JSON, logfmt, regexp, or pattern to filter meaningful fields.
5. Order pipeline stages sensibly to narrow data early, reduce parser cost, and avoid dropping important logs.
6. Distinguish **stream labels**, **parsed labels**, **structured metadata**, and displayed fields in Grafana.
7. Use Grafana Explore, Label browser, Logs view, variables, and Query inspector to inspect the interpolated query.
8. Diagnose No data, parse errors, field name mismatches, case sensitivity, and incorrect selectors.

> **Rule of thumb:** Stream selector answers **“which stream to select?”**; line filter answers **“what content does the log line contain/not contain?”**; parser and parsed-field filter answer **“what value does a field inside the log line have?”**. Choose the right layer before writing LogQL.

## 2. The Log Data Model in Loki

Loki does not organize data like a relational database where every JSON field is indexed. A log entry typically consists of:

- **Timestamp:** the time the log was recorded/ingested into the system according to the pipeline.
- **Log line:** the line content, which may be text, JSON, logfmt, or another format.
- **Stream labels:** the set of labels attached to the stream; the label combination identifies a stream and is used by Loki for indexing/data selection.
- **Structured metadata** (if enabled in the deployment and supported by the source): metadata attached to an entry without being a conventionally indexed stream label.

For example, two log lines can belong to the same stream:

```json
{"timestamp":"2026-12-08T03:10:00Z","level":"info","status_code":200,"message":"request completed","duration":"32ms"}
{"timestamp":"2026-12-08T03:10:02Z","level":"error","status_code":503,"message":"payment upstream timeout","duration":"1.25s"}
```

And the stream labels attached to them might be:

```text
service_name="checkout"
environment="prod"
cluster="cluster-a"
namespace="commerce"
```

In this example, `service_name`, `environment`, `cluster`, and `namespace` are **stream labels**; `level`, `status_code`, `message`, and `duration` are **fields inside the JSON log line**. If the ingestion pipeline does not explicitly promote `level` into a stream label, the selector `{level="error"}` will not select logs based on that JSON key.

### 2.1. Three Filtering Layers on the Same Line

```mermaid
flowchart TD
    A[Loki log data]
    B[Stream labels<br/>service, environment, cluster]
    C[Raw log line<br/>JSON / logfmt / text]
    D[Stream selector<br/>{service_name="checkout"}]
    E[Line filter<br/>|= "timeout"]
    F[Parser<br/>| json]
    G[Parsed field filter<br/>| level="error"<br/>| status_code >= 500]
    H[Matching log entries]
    A --> B --> D
    A --> C --> E --> F --> G
    D --> E
    G --> H
```

In practice, LogQL processes the selector to identify streams first, then runs the pipeline over the selected entries. The diagram illustrates **logical roles**, not the full internal details of the query engine.

### 2.2. Quick Comparison Table

| Layer | Data Evaluated | Example | Is It a Stream Index Label? |
|---|---|---|---|
| **Stream selector** | Labels attached to the log stream | `{service_name="checkout", environment="prod"}` | Yes, for configured/indexed stream labels |
| **Line filter** | Raw content of the log line | Filter raw lines containing `timeout` | No |
| **Parsed-field filter** | Fields extracted by a parser from the line | Parse JSON then filter `status_code >= 500` | No; fields are created by the parser in the pipeline |
| **Structured metadata filter** | Metadata attached to the entry per Loki config | Depends on version/schema and query method | Not a conventional stream index label |

## 3. Stream Labels: Selecting the Right Group of Log Streams

### 3.1. Stream Selector Starts a LogQL Query

A LogQL log query typically begins with a **stream selector** in curly braces:

```logql
{service_name="checkout", environment="prod"}
```

The query selects log streams matching both labels. Common matchers:

| Matcher | Meaning | Example |
|---|---|---|
| `=` | Exact match | `service_name="checkout"` |
| `!=` | Exact non-match | `environment!="staging"` |
| `=~` | Regular expression match | `service_name=~"checkout|payment"` |
| `!~` | Negative regular expression match | `cluster!~"dev-.*"` |

Multiple matchers can be combined:

```logql
{service_name="checkout", environment="prod", cluster=~"cluster-a|cluster-b"}
```

This filters by **stream labels**, without reading JSON content. If the log line contains `"environment":"prod"` but the stream lacks the `environment` label, this matcher does not automatically read JSON to find the value.

### 3.2. Selectors Must Not Be Left Arbitrarily Empty

Loki requires a stream selector to have at least one qualifying matcher to avoid selecting all streams. A matcher using only a regex matching every value or an expression that can match the empty string is not a safe way to narrow data. When starting a query, choose a label with a sensible value set such as `service_name`, `namespace`, or `environment`.

Example:

```logql
{service_name=~".+"}
```

This selector requires `service_name` to be non-empty, yet it can still select **a very large number of streams**. It should not be used as the default selector for a broad production query without a valid reason and a tight time range.

### 3.3. Choosing Labels with Reasonable Cardinality

**Cardinality** is the number of distinct values and label-value combinations forming streams. Adding a label whose value is nearly unique per log entry causes the stream count to explode, making indexing, memory, and ingestion/query operations expensive.

| Attribute | Suitable as a Stream Label? | Reason |
|---|---|---|
| `service_name` | Usually suitable | Finite number of services, filtered frequently |
| `environment` | Usually suitable | Small value set: prod/staging/dev |
| `cluster` | Usually suitable | Manageable set of clusters |
| `namespace` | Usually suitable | Useful for workload partitioning |
| `region` | Depends on system | Usually a finite number of regions |
| `level` | Depends on workload/schema | Small value set, but only attach if ingestion and query patterns warrant it |
| `pod` | Requires consideration | High pod churn can create many streams |
| `request_id` | No | Nearly unique per request |
| `trace_id` | No | Very high cardinality; suited for fields/structured metadata |
| `user_id` | No | High cardinality and potentially sensitive |
| Raw URL with ID | No | Many values and easily inflates cardinality |

There is no single cardinality threshold that fits every Loki deployment. Decisions should be based on stream count, ingestion rate, storage/index schema, workload, and the system's operational guidelines.

### 3.4. Why You Should Not Promote Every JSON Key to a Label

Suppose each request logs JSON:

```json
{"service":"checkout","request_id":"req-10001","trace_id":"4a7d1c9b","user_id":"u-827","status_code":503}
```

If `request_id`, `trace_id`, and `user_id` are turned into stream labels, nearly every request creates a distinct label combination. Loki would have to manage an enormous number of streams. Instead:

- Keep `service`, `environment`, and `cluster` as labels where appropriate;
- Keep `request_id`, `trace_id`, and `user_id` inside the log line or structured metadata per policy;
- Use parsers/field filters to locate specific IDs during investigation;
- Only promote a field to a label after evaluating cardinality and query benefits.

## 4. Line Filters: Filtering Raw Log Line Content

### 4.1. Literal String Search

The `|=` operator filters lines containing a string:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

This query selects checkout/prod streams first, then keeps lines containing the literal string `timeout`. It **does not require a JSON parser** and does not inspect a separate `message` field.

Literal line filters are typically case-sensitive. If a log writes `Timeout` or `TIMEOUT`, `|= "timeout"` may not match. Use a case-insensitive regex when appropriate:

```logql
{service_name="checkout", environment="prod"} |~ "(?i)timeout"
```

### 4.2. Literal String Exclusion

The `!=` operator in a line filter pipeline excludes lines containing a string:

```logql
{service_name="checkout", environment="prod"} != "health check"
```

This is a **line filter**, distinct from `environment!="staging"` inside a stream selector. The operator's position determines what data is evaluated:

- Inside `{...}`: compares **stream labels**.
- After the selector, in the pipeline: compares the **raw log line**.

### 4.3. Regex Line Filters

`|~` keeps lines matching a regular expression:

```logql
{service_name="checkout"} |~ "(?i)timeout|deadline exceeded|connection reset"
```

`!~` excludes lines matching a regular expression:

```logql
{service_name="checkout"} !~ "(?i)health|heartbeat"
```

Regexes are powerful but can consume more CPU than simple literal strings, especially across broad stream scopes or wide time ranges. When searching for a single fixed string, prefer `|=` or `!=` if it meets your requirement.

### 4.4. Line Filters Do Not Understand JSON Structure

Consider two lines:

```json
{"level":"error","message":"request failed"}
{"level":"info","message":"the word error appears in documentation"}
```

The query:

```logql
{service_name="checkout"} |= "error"
```

can return **both lines**, because the string `error` appears in the content. If the requirement is **field `level` equals exactly `error`**, you must parse:

```logql
{service_name="checkout"} | json | level="error"
```

This is the core difference between **finding a word in a line** and **filtering by a data field**.

## 5. Parsed-Field Filters: Filtering Fields After Parsing

### 5.1. Parse JSON Then Filter Fields

Suppose a log line is:

```json
{"level":"error","status_code":503,"duration":"1.25s","message":"payment upstream timeout","trace_id":"4a7d1c9be60f4ab2bf627e931eab17d0"}
```

Query:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
  | status_code >= 500
  | duration > 1s
```

This pipeline:

1. Selects checkout/prod streams;
2. Parses JSON fields;
3. Keeps only entries with `level` equal to `error`;
4. Keeps `status_code` 500 or higher;
5. Keeps duration greater than 1 second.

Here `level`, `status_code`, and `duration` are **temporary labels/fields extracted in the pipeline**, not automatically indexed stream labels. They can be used to filter entries after the parser, but should not be placed in the selector before `| json` unless ingestion actually creates stream labels with those same names.

### 5.2. String and Numeric Comparisons

After a parser, the filter type depends on the field value and LogQL syntax:

```logql
{service_name="checkout"} | json | level="error"
```

Exact string comparison for `level`.

```logql
{service_name="checkout"} | json | status_code >= 500
```

Numeric comparison when `status_code` parses into an appropriate numeric value.

```logql
{service_name="checkout"} | json | duration > 1s
```

Duration comparison if the parser extracts a duration value supported by LogQL. If the log stores `duration_ms` as a millisecond number, compare against a numeric threshold in the same domain, e.g. `duration_ms > 1000`. **Do not compare 1.25 (seconds) against 1000 (milliseconds)** without conversion.

### 5.3. Logfmt Parser

For logfmt-formatted logs:

```text
ts=2026-12-08T03:10:02Z level=error service=checkout status=503 duration=1.25s msg="payment upstream timeout"
```

You can use:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | level="error"
  | status >= 500
  | duration > 1s
```

`logfmt` extracts key/value pairs from the line; subsequent filters operate on the parsed fields. If ingestion already turned `level` into a stream label, you can filter it in the selector; otherwise, a parser is required.

### 5.4. Nested JSON Keys or Special Field Names

JSON may contain:

```json
{
  "service": "checkout",
  "http": {
    "status_code": 503,
    "route": "/api/payments"
  },
  "duration_ms": 1250
}
```

Parsers may normalize or generate field names for nested/special keys according to Loki's rules. Do not guess the post-parse field name. In Grafana Explore, inspect **detected fields/parsed labels** or test a small query, then use the exact extracted name.

If the schema changes across application versions, part of the logs might lack `http.status_code` or use another key. Queries must handle differences intentionally instead of assuming every line contains every field.

## 6. Common Parsers and When to Use Them

| Parser | Suitable Input | Use When | Things to Watch Out For |
|---|---|---|---|
| `json` | JSON object in the log line | Application emits structured JSON logs | Nested keys, string/number types, parse errors |
| `logfmt` | Key=value | Logfmt-formatted logs | Quoting, spaces, missing keys |
| `regexp` | Text matching a regex pattern | Legacy logs or custom formats | Requires named captures; complex regexes are costly |
| `pattern` | Lines with a stable structure | Access logs or text logs with fixed parts | Pattern must match real structure; use wildcards intentionally |

### 6.1. Regexp Parser with Named Captures

Example hypothetical access log:

```text
2026-12-08T03:10:02Z POST /api/payments 503 1.25s
```

You can extract fields with the regexp parser:

```logql
{service_name="checkout"}
  | regexp "^(?P<ts>\\S+) (?P<method>\\S+) (?P<path>\\S+) (?P<status>[0-9]{3}) (?P<duration>\\S+)$"
  | status >= 500
```

Named captures `method`, `path`, `status`, and `duration` are created from the line. The expression must match the **actual format**; if access logs include quotes, IPv6, query strings, or differing whitespace, adjust and test accordingly.

### 6.2. Pattern Parser

For text log lines with a fixed structure, `pattern` can be easier to read than regex:

```logql
{service_name="checkout"}
  | pattern "<_> <method> <path> <status> <duration>"
  | status >= 500
```

The pattern above is **illustrative** for a line containing timestamp, method, path, status, and duration. `<_>` skips a segment. Match the exact field count and delimiters of real logs; do not use this pattern for JSON or logfmt.

### 6.3. Parsers Do Not Modify Stored Logs

Parsers extract fields for filtering/display inside a query; they do not change the log line content stored in Loki. If a parser does not match, the line may still exist while the expected field does not appear or triggers a parse error. **Do not treat a missing field as proof that the original content lacked the data.**

## 7. Structured Metadata: Additional Fields Without Being Stream Labels

Some Loki setups support **structured metadata** to store metadata alongside a log entry without turning every value into a stream label. For example, trace ID, pod ID, or other metadata can be attached via this mechanism depending on schema, version, and ingestion pipeline.

Key points to remember:

- Structured metadata is **not** a stream label indexed in the conventional way.
- Some versions/configurations allow querying metadata like fields/labels inside a LogQL pipeline.
- Do not assume every Loki deployment supports the same ingestion method, field names, or metadata query syntax.
- Using structured metadata to store high-cardinality context can be more suitable than creating per-value stream labels, though volume, policy, and queryability must still be evaluated.

If you need to filter `trace_id`, first determine where it lives:

1. **In raw JSON:** use `| json` then filter the field;
2. **In structured metadata:** use the filter mechanism supported by your version/schema;
3. **As a stream label:** you can use the selector, but evaluate cardinality and index impact.

Do not write `{trace_id="..."}` simply because you see `trace_id` in the log line; the selector only evaluates **stream labels**.

## 8. Pipeline Ordering: Filter Early, Parse When Needed

### 8.1. A Clear and Efficient Pipeline

Normally, the order should be:

1. **Stream selector** narrow enough;
2. Simple literal **line filter** if applicable;
3. **Parser** matching the format;
4. **Parsed-field filters**;
5. Format/unwrap/aggregate stages if the goal requires them.

Example:

```logql
{service_name="checkout", environment="prod"}
  |= "payment"
  |= "timeout"
  | json
  | level="error"
  | status_code >= 500
```

Filtering raw lines containing `payment` and `timeout` before parsing JSON reduces the number of entries the parser must process, provided those strings actually appear in the log line.

### 8.2. Avoid Parsing Everything Before Narrowing

The query:

```logql
{service_name=~".+"}
  | json
  | level="error"
  | message=~".*timeout.*"
```

can evaluate a huge stream scope and parse many lines. When the environment/service is known, narrow the selector and time range first:

```logql
{service_name="checkout", environment="prod"}
  |= "timeout"
  | json
  | level="error"
```

However, do not add a line filter if the target message **does not necessarily appear verbatim** in the raw line. Optimization must not alter the intended results.

### 8.3. Line Filter Before Parser Is Not an Absolute Rule

If the target value is a JSON field that is escaped, normalized, or formatted in multiple ways, a raw literal filter might miss it. For example, to find `status_code >= 500`, filtering for `"status_code":5` can miss whitespace differences, field ordering, or alternative formats. In that case, parsing JSON and then filtering the field is more accurate despite the parser cost.

**Prioritize correctness before optimization.** Then measure query cost and choose narrowing steps that do not drop data.

## 9. Confusing Syntax: Same Symbols in Different Positions

| Position | Operator | Example | Object Compared |
|---|---|---|---|
| Selector `{...}` | `=` | `{environment="prod"}` | Stream label |
| Selector `{...}` | `!=` | `{environment!="dev"}` | Stream label |
| Selector `{...}` | `=~` | `{service_name=~"checkout|payment"}` | Stream label via regex |
| Selector `{...}` | `!~` | `{cluster!~"dev-.*"}` | Stream label via negated regex |
| Pipeline line filter | Literal matcher | Filter lines containing `timeout` | Raw log line |
| Pipeline line filter | Regex matcher | Filter lines by regex pattern | Raw log line |
| Parsed-label filter | Field equality | After JSON parser: `level="error"` | Post-parser field |
| Parsed-label filter | Numeric/duration comparison | After JSON parser: `status_code >= 500` | Applicable numeric/duration field |

Common pitfall:

```logql
{level="error"}
```

is only valid if `level` is a **stream label**. If `level` is only inside JSON:

```logql
{service_name="checkout"} | json | level="error"
```

is the proper way to filter the JSON field. Using the right field name at the wrong layer is still an incorrect query.

## 10. Grafana Explore: Finding Labels, Content, and Parsed Fields

### 10.1. Starting with a Loki Data Source

1. Open **Explore** in Grafana.
2. Select the right **Loki data source** and organization/tenant per permissions.
3. Choose a sufficiently narrow time range for investigation; for historical incidents, prefer a confirmed absolute range.
4. Open **Label browser/Builder** (UI names vary by version) to inspect stream labels and selectable real values.
5. Choose the appropriate `service_name`/`environment`/`cluster`; run the selector query first.
6. Switch to Logs view and inspect raw lines.
7. Add line filter `|= "timeout"` or regex when needed.
8. If filtering by `level`/`status_code`/`duration`, add a parser and inspect **detected/parsed fields**.
9. Add field filters after the parser and compare results against raw logs.
10. Use **Query inspector** to view the actual interpolated query, errors, timing, and returned data as supported by your version.

### 10.2. Label Browser Is Not a List of Every JSON Field

The Label browser primarily helps discover **stream labels** that Loki's index can enumerate. It does not necessarily list every JSON key or every structured metadata field.

In Logs view, seeing a `level` field under detected fields **does not mean** it is a stream label. To verify:

- Test `{level="error"}` in a narrow query and check the source/schema; if invalid, do not continue relying on it.
- Try `| json | level="error"` if the field resides in JSON.
- Check ingestion configuration and the label browser to determine whether a field is attached as a stream label.

### 10.3. Logs View and Table View

Logs view suits reading individual lines, timestamps, severity, and content. Table view/field columns can help display parsed fields such as `status_code`, `duration`, and `trace_id` in columns, depending on visualization and version.

Do not confuse a column displayed by Grafana from a parser with an indexed label in Loki. A column in Table only proves **the query result contains that field**, not that it can be used in the stream selector.

## 11. Grafana Variables and Multi-Value

Dashboards often define `service`, `environment`, or `cluster` variables for panel reuse.

### 11.1. Variables Bound to Stream Labels

Example dashboard variables:

```text
service: checkout, payment, catalog
environment: prod, staging
```

If actual labels in Loki are `service_name` and `environment`, the query can be:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  |= "timeout"
```

`:regex` is a **Grafana variable interpolation** formatter, not a LogQL operator. It interpolates multiple values as regex. Use it only when variable values and regex escaping are appropriate.

If a variable only selects a single value and an exact match is desired, you can use `=` with the corresponding verified interpolation. Do not use `=` with a multi-value string like `checkout|payment` expecting the selector to treat it as OR.

### 11.2. Variables Filtering Parsed Fields

Suppose `level` is a JSON field, not a stream label:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"}
  | json
  | level=~"${level:regex}"
```

The selector narrows service/environment first. The parser extracts `level`; the final filter uses the `level` variable to filter the **parsed field**.

### 11.3. Include All and Custom All Value

If `service` has an All option, interpolation can produce a regex wildcard or custom value. Inspect the query after interpolation; do not assume literal `All` is a service name or that `.*` always fits every matcher. Broad selectors can select huge volumes of data.

### 11.4. Preventing Variables from Breaking Regex or Queries

Service values with special characters, dots, hyphens, or parentheses must be properly escaped for regex. When using a variable in a **literal line filter**, do not assume the regex formatter is suitable. When using it in a parsed-field string comparison, verify quoting and actual values.

Do not let users enter arbitrary LogQL fragments into a variable and concatenate them directly into a query without control; doing so can create overly broad, resource-heavy queries or exceed the intended scope. Data source and tenant permissions must still be enforced at the backend.

## 12. Parsed-Field Filtering Differs from Searching Strings in Content

Consider three log lines:

```json
{"level":"error","message":"payment timeout","status_code":503}
{"level":"info","message":"the word error appears in a guide","status_code":200}
{"level":"error","message":"payment rejected","status_code":402}
```

The following queries return different result sets:

**A. Searching for literal `error` anywhere:**

```logql
{service_name="checkout"} |= "error"
```

May return lines 1, 2, and 3, because all three contain the word `error` somewhere in the JSON.

**B. Filtering field `level` equal to `error`:**

```logql
{service_name="checkout"} | json | level="error"
```

Returns lines 1 and 3; line 2 is excluded because `level="info"`.

**C. HTTP 5xx errors only:**

```logql
{service_name="checkout"} | json | status_code >= 500
```

Returns only line 1; line 3 is HTTP 402, even though `level` is still error.

**D. Only 5xx errors mentioning timeout:**

```logql
{service_name="checkout"} |= "timeout" | json | level="error" | status_code >= 500
```

Returns only line 1. This combines a **raw line filter** with **parsed field filters**.

## 13. Checking Parse Errors and Heterogeneous Fields

### 13.1. Invalid JSON

A log stream might contain:

```text
{"level":"error","status_code":503,"message":"timeout"}
not-json: upstream failed
{"level":"info","status_code":200,"message":"ok"}
```

`| json` cannot parse every line in the stream. When the parser fails, Loki can attach an internal error label such as `__error__` to the entry. Behavior and details can depend on the parser/version.

Workflow:

1. Run a query with a narrow selector and `| json` to observe lines with parse errors.
2. Check whether the log producer emits mixed formats or a recent deploy changed the schema.
3. If you need to keep only successfully parsed entries, filter on `__error__` per your version's syntax/behavior, for example:

```logql
{service_name="checkout"} | json | __error__=""
```

4. Do not filter out parser errors right away if the goal is to detect broken log formats; doing so can hide an ingestion/application logging issue.

### 13.2. Missing Fields or Type Changes

Some logs have `status_code` as a number, others as a string, or lack the field entirely. Some lines use `duration_ms`, while others use `duration`. In such cases:

- Numeric filters may not apply as expected across all lines;
- A missing field does not mean value 0;
- The parser may generate an error label or omit creating the field;
- The query may return fewer lines when a field filter is applied.

Verify schema versions and standardize logging at the application/collector if possible. Do not turn missing fields into 0 on a dashboard if 0 has no business meaning.

### 13.3. Special JSON Keys

Keys such as `http.status_code`, `http-status`, or keys with spaces may have their names normalized when the parser creates labels. Alias/access representation depends on the LogQL parser and version. Use Explore to check the actual field name, or standardize field names on the producer side to query-friendly keys like `http_status_code`.

## 14. Structured Metadata and Ingestion Pipeline

### 14.1. Choosing Where to Store Fields by Usage

| Data Type | Typical Suitable Location | Reason |
|---|---|---|
| service/environment/cluster | Stream labels | Filtered frequently, manageable cardinality |
| level | Stream label or JSON/metadata depending on workload | Small value set; decide per ingestion/index strategy |
| status_code | JSON field or metadata | Used for analysis/filtering, avoids extra streams if unneeded |
| duration | JSON field/structured metadata | Needs numeric/duration filtering and statistics |
| trace_id/request_id | JSON field or structured metadata | High cardinality, used for drilldown |
| user/customer identifier | Policy-controlled field | Sensitive and high cardinality |

There is no single configuration for every organization. You must balance **fast filtering, cardinality, storage cost, privacy, and operations**.

### 14.2. The Ingestion Pipeline Shapes Stream Labels

Promtail/Alloy/agent/collector or other pipelines can:

- Attach stream labels from resource attributes;
- Parse JSON/logfmt before writing;
- Promote specific fields into labels;
- Route other metadata into structured metadata;
- Drop or normalize sensitive fields.

Therefore, the same JSON log passing through two different ingestion environments can produce **different stream labels and parsed fields**. Inspect actual data in Loki rather than assuming JSON content automatically becomes labels.

### 14.3. Cardinality Is an Ingestion Decision, Not Just a Grafana Concern

A query with `{service_name="checkout"}` may be fast because the label is indexed. Yet if ingestion creates millions of streams keyed by `trace_id`, even when dashboards do not use that label, the system still pays the cost of the ingestion schema. **Editing queries in Grafana does not fix cardinality created at ingestion.**

Before adding a new label, evaluate the number of values and stream combinations, test in a controlled environment, and monitor Loki metrics/limits and operational procedures.

## 15. Query Performance: Select Streams First, Filter Lines and Parse After

### 15.1. A Good Order for a Timeout Query

```logql
{service_name="checkout", environment="prod", cluster="cluster-a"}
  |= "timeout"
  | json
  | level="error"
  | status_code >= 500
```

Reasons:

- The selector picks appropriately scoped streams from the index;
- The literal filter quickly discards lines without `timeout`;
- The parser only processes the remaining lines;
- Parsed field filters apply exact business logic.

### 15.2. Time Range Matters as Much as the Selector

A reasonable selector with a 30-day time range can scan massive log volumes. When investigating:

1. Pick a short initial time range around the alert;
2. Select service/environment/cluster;
3. Run the selector first to confirm data exists;
4. Add literal filters or parsed field filters;
5. Expand the time range if evidence shows it is needed.

### 15.3. Regexes and Parsers Have a Cost

- Use literal `|=` whenever possible;
- Avoid overly complex regexes across millions of entries;
- Do not parse JSON if a simple substring search suffices;
- Do not use broad selectors like `service_name=~".+"` when the service is already known;
- Do not fetch all logs and then filter with Grafana transformations; filter in the LogQL query if the goal is to reduce returned data;
- Check query stats/inspector and Loki limits per version capabilities.

### 15.4. Filter Early Without Dropping Results

If a query requires `status_code >= 500`, a line filter `|= "500"` can speed things up, yet it can **miss**:

- JSON without spaces or with different escaping;
- Another field containing 500 when status is not 500;
- Statuses 502/503/504 not matching the literal string `"500"`;
- Different log formats.

Optimization must rely on a **confirmed log format** and be cross-checked against the exact query.

## 16. From Log Queries to Metric Queries: Do Not Confuse Result Types

A log query returns **entries**; a metric query from logs returns **series/aggregated numbers per window**. Both can share the same selector and line filters, but the output differs.

### 16.1. Counting Log Lines with Timeout over 5 Minutes

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The result is the **number of matching log lines** in a 5-minute window at the evaluation timestamp. It does not automatically equal the number of timed-out requests: one request can emit multiple lines, emit zero lines, or logs can be sampled/dropped.

### 16.2. Filter Fields Then Aggregate

With JSON logs containing `status_code`:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="prod"}
      | json
      | status_code >= 500 [5m]
  )
)
```

This counts **log entries with parsed status_code >= 500** as supported by LogQL/version. Check query parsing, field types, and results on sample data; do not assume one entry equals one request.

### 16.3. Using unwrap for Numeric Fields

To compute distributions/statistics from a parsed numeric field, LogQL provides `unwrap` and range aggregations in applicable contexts. Conceptual example:

```logql
quantile_over_time(
  0.95,
  {service_name="checkout", environment="prod"}
    | json
    | unwrap duration_seconds [5m]
)
```

Use this only when `duration_seconds` is truly a numeric field measured in **seconds**, log lines have consistent data, and the query syntax is supported by your version. The result is an **estimated quantile of the selected log entries**, not automatically the p95 latency of all HTTP requests if the logs do not represent the full population.

## 17. Combining Grafana Variables, Transformations, and Dashboards

### 17.1. Variables Must Reflect Actual Labels

A dashboard may show `Checkout API` as a display label while the actual value is `checkout`. Queries must use the **value** matching the Loki label. If the actual label is `app` rather than `service_name`, the selector must follow the real schema.

### 17.2. Transformations Do Not Replace Filtering in Loki

If a panel receives 100,000 log entries and uses a transformation to filter rows where `level=error`, the data still had to be queried/transferred before the transformation ran. If the goal is to reduce scanning/response size, filter right inside LogQL:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
```

Transformations suit **formatting/joining small results** or presentation calculations, and should not be the first filtering layer for large log volumes.

### 17.3. Table View with Parsed Fields

A Logs panel or Table can display `timestamp`, `level`, `status_code`, `duration`, and `trace_id` fields. When configuring overrides/links:

- Verify field names after parsers and transformations;
- Do not call `trace_id` an indexed label if it is only a field;
- Set the Unit for `duration` matching the raw domain;
- If linking from `trace_id` to Tempo, verify the ID is real and the source/tenant matches;
- Do not place PII/secrets in tooltips or links.

## 18. Pivoting from Loki to Prometheus and Tempo

A timeout log line can contain `service`, `route`, `status_code`, and `trace_id`. This provides useful context for finding metrics and traces.

### 18.1. Metrics for Trends, Logs for Events

- **Prometheus:** 5xx ratio, requests/s, p95 histogram, CPU/memory;
- **Loki:** individual log lines, messages, stack traces, request context;
- **Tempo:** traces and spans of a request with an exported trace ID.

Counting `timeout` logs does not inherently equal total HTTP 5xx metrics. One request can produce multiple logs; a log may not correspond to a request; instrumentation and sampling may leave gaps.

### 18.2. LogQL to Find Timeout Logs and Extract Trace IDs

```logql
{service_name="checkout", environment="prod"}
  |= "timeout"
  | json
  | level="error"
  | status_code >= 500
```

If `trace_id` is a JSON field, inspect the actual value in the results and use the configured Data link/derived field/correlation to open Tempo. You do not need to make trace ID a stream label merely to create a link.

### 18.3. Tempo TraceQL Is Not a Log Field Filter

Example TraceQL finding traces for a service:

```traceql
{ resource.service.name = "checkout" }
```

This queries **trace attributes**, not LogQL, and does not automatically read JSON fields from Loki. To open a specific trace, a valid trace ID and Tempo/plugin-supported linking are required.

### 18.4. Multi-Signal Investigation Workflow

```mermaid
flowchart TD
    A[Alert/panel: 5xx ratio increases]
    B[Prometheus Explore<br/>check ratio and throughput]
    C[Loki selector<br/>service + environment]
    D[Line filter<br/>timeout]
    E[JSON parser<br/>level/status_code/trace_id]
    F[Parsed field filters<br/>error + status >= 500]
    G{Valid trace_id present?}
    H[Tempo Trace view<br/>request and dependency spans]
    I[Cross-check results<br/>do not confuse log count with request count]
    A --> B --> C --> D --> E --> F --> G
    G -->|Yes, trace exists and authorized| H --> I
    G -->|No| I
```

## 19. Security, Permissions, and Sensitive Data

### 19.1. Selectors Are Not Authorization Boundaries

`{environment="prod"}` is only a query filter. Users neither gain nor lose production permissions just by editing a matcher. **Tenant isolation, data source permissions, and backend authorization** must be enforced independently.

### 19.2. Avoid Putting Sensitive Information into Labels

Do not use `email`, `user_id`, `session_id`, `authorization`, or raw request URLs as stream labels. They both create high cardinality and expose sensitive details. If an ID must be investigated, keep it in a field/structured metadata per policy and allow queries only for authorized users.

### 19.3. Log Content Is Untrusted

Log lines can contain client/user-supplied text. Do not use such fields as uncontrolled host URLs or free-form query fragments in Data links. Avoid displaying tokens, cookies, passwords, PII, or sensitive payloads in Logs panels, Tables, tooltips, and shared links.

### 19.4. Hiding Fields on a Panel Does Not Protect Backend Data

Grafana transformations or field overrides that hide `user_id` do not guarantee the value is absent from the query response/Inspect/export. Data must be sanitized at ingestion/source, with RBAC/tenant permissions enforced at the backend.

## 20. Common Errors and How to Fix Them

| Symptom | Common Cause | How to Check/Fix |
|---|---|---|
| `{level="error"}` returns no logs even though JSON has level error | `level` is not a stream label | Select by service, then parse JSON and filter field `level="error"` |
| Line filter for `error` returns too many lines | The word error appears anywhere in the raw line | Parse JSON and filter the `level` field |
| Query `status_code >= 500` errors or fails to match | Not parsed yet, missing field, or wrong type | Add JSON parser before filtering `status_code >= 500` |
| Broad and slow selector | Overly broad label regex or missing time scope | Choose service/environment/cluster, narrow range |
| Parser runs slowly | Parsing too many entries before filtering | Use valid selectors and literal line filters before parser |
| Cannot find uppercase timeout | Literal line filters are case-sensitive | Use regex `(?i)timeout` if needed |
| JSON field name differs from expectation | Nested key/field normalization/schema mismatch | Inspect parsed fields, standardize producer |
| Logfmt field missing | Line is not logfmt or bad quoting | Inspect raw line and parser |
| Some lines disappear after parser filter | Missing field/parse error/mixed formats | Observe raw lines and `__error__` |
| Query misses some 503 statuses | Used raw literal `"500"` instead of numeric field | Parse then use `status_code >= 500` |
| `trace_id` cannot be filtered in selector | Trace ID is only a JSON field/structured metadata | Parse/filter field or use supported metadata syntax |
| Multi-value service does not work | Used `=` with a list or wrong formatter | Inspect query interpolation, use proper regex matcher |
| Logs panel returns No data | Wrong datasource/tenant/time/labels/permissions or ingest | Check each layer; do not interpret as zero errors |
| Table field link picks wrong value | Confused raw value with parsed field/label | Verify output frame and data link context |
| Loki query counts 100 timeouts while Prometheus shows 60 errors | Multiple logs per request, different populations, or sampling | Do not treat log lines as request counts |
| Hidden field still visible in Inspect | Only hidden via visualization | Protect at source/tenant/RBAC |

### 20.1. Debugging Workflow When a Query Returns No Data

```mermaid
flowchart TD
    A[LogQL returns No data]
    B{Datasource, tenant,<br/>time range correct?}
    C[Check Loki source, permissions,<br/>absolute/relative time]
    D{Does stream selector<br/>pick real streams?}
    E[Check Label browser,<br/>label names/values and cardinality]
    F{Does line filter match<br/>raw log lines?}
    G[Try removing line filter,<br/>check case and regex]
    H{Does parser extract<br/>expected fields?}
    I[Check JSON/logfmt/regexp,<br/>schema and __error__]
    J[Check parsed field filter,<br/>types and values]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
```

Testing step by step identifies which filtering layer eliminates the entries. Do not change selector, parser, and filters all at once, as that makes the cause hard to isolate.

## 21. Lab Exercise: Finding Checkout Errors Using Three Filtering Layers

**Hypothetical scenario:** the production checkout app writes JSON logs to Loki. Stream labels include `service_name`, `environment`, and `cluster`. Log lines contain `level`, `status_code`, `duration`, `message`, and occasionally `trace_id`. The data below is for learning purposes, not production logs.

### Sample Dataset

```json
{"level":"info","status_code":200,"duration":"32ms","message":"request completed"}
{"level":"error","status_code":503,"duration":"1.25s","message":"payment upstream timeout","trace_id":"4a7d1c9be60f4ab2bf627e931eab17d0"}
{"level":"info","status_code":200,"duration":"45ms","message":"the word error appears in help text"}
{"level":"error","status_code":402,"duration":"120ms","message":"payment declined"}
{"level":"error","status_code":504,"duration":"2.4s","message":"gateway deadline exceeded"}
```

All lines belong to the hypothetical stream:

```text
{service_name="checkout", environment="prod", cluster="cluster-a"}
```

### Part A — Using Only the Stream Selector

1. Open Explore, choose the Loki datasource and the time range containing the dataset.
2. Run `{service_name="checkout", environment="prod"}`.
3. Try adding `cluster="cluster-a"`.
4. Change to `environment="staging"` and explain why the query returns no results.
5. Try `service_name=~"checkout|payment"` and compare the stream count against the exact selector.

### Part B — Filtering Raw Line Content

6. Add `|= "timeout"`; record which lines are returned.
7. Try `|= "error"`; explain why the `level=info` line containing the word error in its message still appears.
8. Try `|~ "(?i)timeout|deadline exceeded"`.
9. Try `!= "health check"` and explain why this is a raw line filter, not a label matcher.
10. Compare the selector-only query with the line-filtered query to understand how the entry set shrinks.

### Part C — Parsing JSON and Filtering Fields

11. Add `| json`; inspect extracted fields.
12. Use `| level="error"`; compare results against `|= "error"`.
13. Use `| status_code >= 500`; identify the 503 and 504 lines.
14. Use `| duration > 1s` if supported by the parser/field type; check 1.25s and 2.4s.
15. Combine selector + raw filter `|= "payment"` + parser + field filters.
16. Try `{level="error"}`; explain why it cannot replace a parser if `level` is not a stream label.

### Part D — Understanding Schema, Metadata, and Performance

17. Add a non-JSON line to the stream, run `| json`, and observe the parse error.
18. Check `__error__` per version capabilities; distinguish a parser error from No data.
19. Determine whether `trace_id` is a JSON field, structured metadata, or stream label in your practice environment; do not assume.
20. Compare a narrow selector against `{service_name=~".+"}` over a wide time range; check query stats/cost per system capabilities.
21. Switch the `service` variable between checkout/payment; inspect the query after interpolation.
22. Test Include All and Multi-value, confirming it does not pass literal `All` or broken regex.

### Part E — Linking Multi-Signal Investigation

23. From a log with `trace_id`, open Tempo Trace view via the configured link if the trace exists and your account has permission.
24. Open Prometheus Explore with the same service/environment/time range; compare HTTP 5xx ratio and throughput.
25. Note clearly that **timeout log line count** differs from **failed HTTP request count**; do not add or directly compare them if the populations differ.
26. Write a brief note covering selector, line filter, parser, field filters, time range, results, and data limitations.

### Passing Criteria

| Competency | Evidence Required |
|---|---|
| Stream selector | Select accurate service/environment/cluster from real labels |
| Line filter | Match literal/regex properly on raw content |
| Parsed fields | Parse JSON then filter level/status/duration |
| Layer distinction | Explain why parsed fields do not automatically become stream labels |
| Pipeline order | Narrow selector and apply appropriate filters before parser |
| Cardinality | Avoid making `trace_id`/`request_id` stream labels unnecessarily |
| Grafana Explore | Use Label browser, Logs view, Inspect/Query inspector |
| Schema/error | Recognize missing fields, parse errors, No data |
| Multi-signal | Correlate logs with Prometheus/Tempo using real context |
| Security | Do not expose PII/secrets; backend still enforces permissions |

## 22. Self-Check Questions

1. What data does the stream selector `{service_name="checkout"}` filter?
2. If `level` is only inside the JSON line, why does `{level="error"}` miss the intent?
3. What is the difference between `|= "error"` and `| json | level="error"`?
4. How does `!=` inside `{environment!="dev"}` differ from `!= "health"` after the selector?
5. When should `|~` be used instead of `|=`?
6. Why can `{service_name=~".+"}` be expensive even though it has a matcher?
7. Why should `trace_id` or `request_id` not be used as stream labels?
8. After `| json`, does the `status_code` field automatically become an indexed stream label?
9. To filter HTTP statuses 500 and above, why is a parsed numeric filter usually clearer than line filter `|= "500"`?
10. Why place selectors and line filters before parsers when doing so does not drop results?
11. When might a raw line filter before a parser miss logs?
12. Does the Label browser display every JSON key?
13. How does structured metadata differ from stream labels?
14. Why might `level="error"` be a parsed field in one Loki setup and a stream label in another?
15. Does No data necessarily mean there are no errors in the application?
16. If `duration` is `1250` milliseconds, is `duration > 1s` valid if the field is only numeric milliseconds?
17. Does LogQL `count_over_time` count log lines or HTTP requests?
18. Why do Grafana transformations not necessarily reduce the data volume Loki has to scan?
19. If a JSON line fails to parse, should `__error__` be filtered out immediately?
20. Why check field names after transformations before creating a Data link?

**Hints:** (1) streams with the `service_name` label; (2) selectors do not parse JSON; (3) raw substring vs. field value; (4) label vs. raw line; (5) when regex is needed; (6) selects too many streams; (7) high cardinality; (8) no; (9) avoids accidental matches in other fields/formats; (10) reduces entries processed by the parser; (11) formatting/escaping/field-order differences; (12) no; (13) entry metadata is not an indexed stream label; (14) different ingestion schemas; (15) no; (16) no, compare against 1250 or convert to seconds; (17) log lines; (18) transformations run after the query; (19) not when investigating parse errors; (20) output field names can change.

## 23. Takeaways

**Distinguishing source label filtering from content or field filtering** is essential for writing accurate LogQL and controlling query cost. The **stream selector** inside `{...}` selects streams using indexed labels like service, environment, and cluster. **Line filters** `|=`, `!=`, `|~`, and `!~` evaluate the raw log line by literal or regex. **Parsed-field filters** only have meaning after a parser such as `| json`, `| logfmt`, `| regexp`, or `| pattern`; extracted fields do not automatically become stream labels. Choose a sufficiently narrow selector, filter content when semantically safe, parse when field semantics are required, and then check field names/types and parse errors in Explore. Keep label cardinality low and avoid turning trace/request/user IDs into stream labels just for search convenience; use structured metadata or fields per supported schema. Finally, distinguish log lines from requests/metrics/traces, and preserve accurate time ranges and access controls. A good query does not merely return results: **it must select the right streams, filter with accurate semantics, and allow an on-call engineer to verify every step**.
