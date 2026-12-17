# Handling Duplicate Records, Multiline Logs, and Late-Arriving Data

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **log event**, **log entry**, **physical line**, **stream**, and **line rendered by Grafana**; explain why a single event can appear multiple times or split across multiple lines.
- Identify sources of duplicate records: multiple collectors tailing the same file, retry/forwarding duplicates, applications re-logging, HA replicas, pipeline fan-out, or two data sources feeding the same event into a dashboard.
- Distinguish **display deduplication in Grafana** from **filtering/deduplicating at the collector, ingestion pipeline, or emitter**; understand the limitations of Exact, Numbers, and Signature modes where supported.
- Handle stack traces and multi-line logs via multiline processing at the collector/agent; distinguish merging multiple physical lines into one entry from Grafana wrapping or expanding a single line in the UI.
- Explain **event time**, **ingestion time**, collector-assigned timestamps, clock skew, and the impact of late-arriving data on Loki queries.
- Investigate logs that are delayed, rejected, outside the time range, line-limited, or only visible after a subsequent refresh.
- Write LogQL to filter, parse, and count log lines with accurate semantics; never treat log line counts as unique request counts.
- Build a verification workflow from application → collector → Loki → Grafana Explore/Logs visualization, correlating Prometheus metrics and Tempo traces when evidence exists.
- Design dashboards, alerts, and operational procedures that do not mask issues caused by duplicates, multiline parsing, or late arrival.

## 1. One Log Event Can Be Stored and Displayed in Multiple Ways

When a `checkout` application encounters an error, developers may log:

~~~text
2026-12-08T13:00:00.100+07:00 ERROR payment failed
  at PaymentService.charge(PaymentService.java:42)
  at CheckoutController.submit(CheckoutController.java:81)
Caused by: java.net.SocketTimeoutException: Read timed out
  at ...
~~~

To a human, this is **one error event** with a stack trace. Yet if the collector sends each physical line as an independent log entry, Loki may receive multiple entries:

| Timestamp | Entry Content | May Be Interpreted As |
| --- | --- | --- |
| 13:00:00.100 | ERROR payment failed | First line of the event |
| 13:00:00.101 | at PaymentService.charge... | Next line |
| 13:00:00.102 | at CheckoutController.submit... | Next line |
| 13:00:00.103 | Caused by: ... | Root cause section |
| 13:00:00.104 | at ... | Next line |

Conversely, a single log event can be shipped **twice** when two collectors read the same file. Grafana then displays two identical entries even though the application logged only one event.

To diagnose accurately, distinguish:

- **Event:** something happening in the application, e.g., a failed request.
- **Physical line:** one text line written to a file or stdout.
- **Log entry:** a unit carrying timestamp and content shipped to Loki.
- **Stream:** a set of entries sharing the same Loki label set.
- **Rendered line:** what the Grafana Logs visualization draws in the UI; it may be wrapped, deduplicated, or expanded.

> One displayed line does not always equal one event, one request, or one application write.

## 2. Four Problems to Keep Separate

| Phenomenon | Symptom | Layer Usually Requiring Inspection |
| --- | --- | --- |
| **Duplicates** | Same event appears multiple times | Application, collector, forwarding, ingestion, UI dedup |
| **Multiline logs** | Stack trace split into multiple entries or merged wrongly | Application, runtime, collector pipeline |
| **Late arrival** | Log carries an older timestamp yet is ingested later | Timestamp, buffering, retries, clocks, Loki limits |
| **Missing/delayed display** | Logs absent from panel even though data may exist | Time range, refresh, query limits, sorting, permissions |

These issues can occur together. For example, a sluggish collector can ship a multi-line stack trace late and retry the whole batch, causing the same event to reach Loki both delayed and duplicated.

## 3. Duplicates: One Event, Multiple Entries

Repeated log lines can stem from several causes.

### 3.1. Multiple Collectors Reading the Same Source

Example:

~~~text
Application stdout
    ├── Agent A reads /var/log/checkout/app.log
    └── Agent B also reads /var/log/checkout/app.log
             │
             ▼
          Loki
~~~

If two agents ship the same content with similar timestamps, Loki receives two records. Another case occurs when a log file is mounted into multiple containers/hosts and tailed by multiple collectors simultaneously.

### 3.2. Retries and Forwarding

An agent may retry sending a batch due to timeout or connection interruption. Retry behavior depends on collector, protocol, and backend acknowledgment state. If the sender cannot tell whether the batch was committed, resending can create duplicate entries.

Never assume retries are automatically exactly-once. Check:

- Does the log shipper resend batches after timeouts?
- Did the backend commit the first batch before the connection dropped?
- Are there two forwarding paths from the same source?
- Does a fan-out pipeline both push straight to Loki and route through an aggregator?

### 3.3. Application Logging the Same Error Multiple Times

A single request might retry a dependency and emit:

~~~text
ERROR payment timeout, attempt=1
ERROR payment timeout, attempt=2
ERROR payment timeout, attempt=3
~~~

These three entries represent **three distinct attempts of the same request**. Wiping them out with exact dedup erases vital information about retry counts.

### 3.4. HA Replicas and Multiple Data Sources

Two replicas can emit the same message from two different pods. If labels include `pod`, these are two entries from two separate sources; they may reflect one shared systemic failure, yet they are not ingestion duplication.

Merging logs from two data sources or multiple queries in one dashboard can also cause the same entry to appear twice in the final view even if neither backend stored a duplicate.

## 4. Distinguishing Exact Duplicates from Semantic Duplicates

Two identical-looking lines are not always the same event; two differing lines are not always independent events.

| Log A | Log B | Could It Be a Duplicate? | Reason |
| --- | --- | --- | --- |
| payment failed | payment failed | Yes | Identical content, though check timestamp/source/event ID |
| timeout after 120 ms | timeout after 180 ms | Maybe | Same message pattern with different measurements |
| request_id=abc failed | request_id=xyz failed | Usually no | Two distinct request IDs |
| retry attempt=1 | retry attempt=2 | Usually no | Two meaningful retry attempts |
| Same message, two pods | Same message, two pods | Inconclusive | Two replicas may genuinely hit the error |
| Same trace ID, two spans | Same trace ID, two spans | Not necessarily | One trace normally contains multiple spans |

To identify business duplicates, use a **stable event identifier** or explicit comparison rules rather than relying solely on message strings.

### 4.1. Event IDs Help More Than String Matching

An application can log:

~~~json
{
  "timestamp": "2026-12-08T13:00:00.100+07:00",
  "level": "ERROR",
  "event_id": "evt-7f2a",
  "request_id": "req-91c4",
  "service": "checkout",
  "message": "payment failed"
}
~~~

If two entries share the same `event_id` and source meaning, that is strong evidence of a pipeline duplicate. Still, an event ID is only helpful if:

- It is generated deterministically for the same event across retries.
- It is never reused across distinct events.
- Collectors or parsers do not alter it.
- It is protected as potentially sensitive if tied to requests/users.

### 4.2. Do Not Turn Event IDs into High-Cardinality Labels

In Loki, labels identify streams and affect cardinality/index size. Do not put nearly unique `request_id`, `trace_id`, or `event_id` values into **indexed stream labels** solely to deduplicate.

Typically keep stable labels such as:

~~~text
service_name
environment
cluster
namespace
pod
container
~~~

Dynamic identifiers can live in the **log body**, parsed fields, or **structured metadata** when supported by pipeline and schema. Choose storage based on query needs and organizational data policies.

## 5. Deduplication in Grafana Logs Visualization

Grafana provides deduplication modes in Logs/Explore experiences that support the feature. Common option names:

- **None:** displays entries as returned.
- **Exact:** groups lines with identical content.
- **Numbers:** groups lines sharing structure while ignoring numeric parts per mode rules.
- **Signature:** groups lines considered similar after normalizing variable tokens such as numbers, IP addresses, or identifier-like strings per implementation.

Exact names, placement, detailed behavior, and support vary by Grafana version and data source. Check the description inside your active UI before relying on it in operational dashboards.

### 5.1. Exact Example

~~~text
ERROR payment gateway unavailable
ERROR payment gateway unavailable
~~~

can render as a single group with a repeat count if supported by the dedup mode and visualization. This cuts visual noise when identical lines repeat heavily.

### 5.2. Numbers Example

~~~text
request failed after 120 ms
request failed after 180 ms
request failed after 250 ms
~~~

Numbers mode can treat these lines as one message pattern because only numbers change. However, 120/180/250 ms are critical when investigating latency. Seeing only one representative line can hide variance or spikes.

### 5.3. Signature Example

~~~text
connection from 10.1.2.3 refused
connection from 10.1.2.4 refused
connection from 10.1.3.9 refused
~~~

Signature-style dedup can merge similar lines even when addresses vary per normalization rules. Yet when the IP address identifies **which node or dependency failed**, merging masks the culprit.

### 5.4. UI Dedup Does Not Delete Data in Loki

Deduplication in Grafana mainly alters **how results are displayed/grouped**. It does not:

- Delete duplicate entries stored in Loki.
- Fix a collector shipping logs twice.
- Guarantee an event was ingested only once.
- Collapse multiple retries into one request.
- Make backend Counts/alerts automatically skip duplicates.

If a LogQL query counts log lines, the count still includes all duplicate entries even while the Logs visualization collapses them visually. Inspect query results and panel calculations independently.

### 5.5. Choosing a Mode by Question

| Goal | Starting Choice | Warning |
| --- | --- | --- |
| Cut identical lines in repetitive logs | Exact | Check timestamps/sources/event IDs |
| Spot error patterns with changing numbers | Numbers | Do not overlook meaningful numeric evidence |
| Group errors with varying IPs/IDs | Signature | May merge distinct failing nodes |
| Count retry attempts | No dedup or keep attempt | Merging hides retry counts |
| Count unique failed requests | Use request/event ID and proper counting source | UI dedup is not a distinct count |

## 6. Where Should Deduplication Happen?

Three common processing layers exist, each with distinct benefits and risks.

| Layer | Example | Advantage | Risk |
|---|---|---|---|
| **Source / application** | Idempotency key, avoid double-logging same event | Understands event semantics | Can drop genuine retries if poorly designed |
| **Collector / ingestion** | Avoid double-tailing files, stateful dedup by event ID in pipeline | Cuts duplicates before storage | Requires state/windows, risks false drops or missing retries outside window |
| **Grafana visualization** | Exact/Numbers/Signature | Reduces visual noise, easy to toggle | Does not fix source data or query results |

### 6.1. Fix the Root Cause of Duplicates First

If two agents tail the same file, fix ownership/paths/agent discovery. If a pipeline branches twice to Loki, remove the duplicate route. If the application logs one event repeatedly, determine whether it is a logging bug or operationally meaningful retries.

Never use UI dedup long-term to mask a misconfigured collector.

### 6.2. Collector Dedup Requires Explicit Rules

A stateful deduplicator may require:

- **Key:** event ID, source ID + timestamp + content hash, or another meaningful key.
- **Window:** duration during which two occurrences count as duplicates.
- **Scope:** per host, file, container, tenant, or system-wide.
- **State retention:** how long dedup state is kept.
- **Overflow behavior:** what happens when caches/state fill up.
- **Late arrival:** whether events arriving past the dedup window count as new.

No single key/window suits all logs. Using a naive content hash that ignores request ID or attempt number can mistakenly discard independent retries.

### 6.3. Retries Alone Never Guarantee Exactly-Once

In distributed pipelines, retrying after a timeout risks situations where the sender does not know if the backend already accepted the first batch. Evaluate idempotency/dedup across the entire transport and backend. Never claim exactly-once delivery without verified design, contracts, and testing.

## 7. Multiline: Merging Stack Traces Before Shipping to Loki

A stack trace typically opens with a timestamp/level line followed by lines lacking timestamps. If each line ships separately, the query:

~~~logql
{service_name="checkout"} |= "SocketTimeoutException"
~~~

finds the `Caused by` line, yet loses easy visibility of the opening event line and full context. One solution is a **multiline stage at the collector** merging multiple physical lines into a single log entry.

### 7.1. Firstline Rules

A multiline processor typically needs an expression identifying the **start of a new event**. Example:

~~~regex
^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}
~~~

Intended meaning: a line starting with an ISO-like timestamp begins an event; subsequent lines append to it until the next `firstline` or a flush trigger.

The regex must match your application's actual format. An overly broad or mismatched regex can cause:

- Every line treated as a new event, leaving stack traces split.
- Normal lines merged into the preceding event.
- A malformed timestamp line gluing multiple unrelated events together.

### 7.2. Limit Parameters to Understand

Multiline stages usually provide settings analogous to:

- **`firstline`:** detects the start of an event.
- **`max_wait_time`:** how long to wait for follow-up lines before flushing an open event.
- **`max_lines`:** maximum physical lines combined.
- **`max_bytes` or equivalent cap:** byte limit if supported by the stage/runtime.

Exact parameter names and features depend on the agent/version. Configure bounds so a single event cannot buffer indefinitely or create an oversized entry.

### 7.3. Example Promtail-Style Configuration for Legacy Systems

The snippet below illustrates a multiline pipeline in Promtail syntax:

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - localhost
        labels:
          job: checkout
          service_name: checkout
          __path__: /var/log/checkout/app.log
    pipeline_stages:
      - multiline:
          firstline: '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}'
          max_wait_time: 3s
          max_lines: 128
~~~

This is an illustrative example showing the **position and role** of a multiline stage, not a complete production config. Paths, labels, regexes, and limits must fit your real environment. When maintaining a legacy collector, check support lifecycle and migration plans.

### 7.4. Conceptual Example with Grafana Alloy

In Grafana Alloy's `loki.process` pipeline, a multiline stage can be structured similarly:

~~~hcl
loki.process "checkout" {
  stage.multiline {
    firstline     = "^\\d{4}-\\d{2}-\\d{2}T"
    max_wait_time = "3s"
    max_lines     = 128
  }
}
~~~

This HCL snippet illustrates only the stage; a complete pipeline needs receivers/sources, relabeling, and proper `forward_to`. Check the exact schema for your deployed Alloy version.

### 7.5. Multiline Differs from Line Wrapping in Grafana

| Mechanism | Where It Happens | Effect |
| --- | --- | --- |
| **Multiline processing** | Collector/agent before pushing | Combines multiple physical lines into one log entry |
| **Line wrapping** | Logs visualization in Grafana | Wraps one long entry across visual lines for readability |
| **Expand/collapse entry** | Grafana UI | Expands content inside a displayed entry |
| **Show context** | Explore/Logs experience when supported | Fetches nearby entries for investigation |

Enabling line wrapping **never merges** five separate log entries into one event. Conversely, a multiline collector pushes a single entry containing newline characters; Grafana still relies on wrap/expand so readers can view all of it.

## 8. Broken Multiline Can Destroy Event Boundaries

Suppose `firstline` regex only recognizes ISO timestamps:

~~~regex
^\d{4}-\d{2}-\d{2}T
~~~

Yet the application emits a line starting with:

~~~text
2026/12/08 13:00:00 ERROR payment failed
~~~

The regex fails to recognize the new event boundary. Subsequent lines can pile into an existing buffer until timeout/limit flushes, merging multiple events into a single entry.

### 8.1. Signs of Broken Multiline

- Unusually huge single log entries.
- Content from two separate requests inside the same entry.
- Missing opening timestamp/level lines even though the application logged them.
- Stack traces truncated at `max_lines` or size caps.
- Logs appearing delayed by `max_wait_time` even though written earlier.
- Distinct events sharing the same timestamp because the timestamp stage applied to the merged block.

### 8.2. Testing with Representative Real Data

Take a representative log slice containing:

1. Normal single-line events.
2. Multi-line stack traces.
3. The next event immediately following a stack trace.
4. Events whose opening line deviates from standard format.
5. Events exceeding `max_lines` or expected byte caps.

Inspect collector output before Loki ingestion and query results afterward. Do not test one short stack trace and assume every exception format merges cleanly.

### 8.3. Do Not Merge Every Timestamp-Less Line into One Event

Applications may emit multi-line debug dumps, pretty-printed JSON, SQL queries, or payloads. The `firstline` regex must match actual event starts. If every line lacking a timestamp appends to the previous event, one parser error can glue unrelated events together.

For JSON logs, prefer **one JSON object per line** whenever configurable in the application. Single-line JSON is much easier to parse, stream, and query than multi-line pretty-printed JSON.

## 9. Timestamps: Event Time Differs from Ingestion Time

When a log entry reaches Loki, at least two timestamps matter:

- **Event timestamp / event time:** when the event actually happened according to the app or source.
- **Ingestion/arrival time:** when the collector/backend received or processed the log.

Example:

~~~text
Event occurs:         13:00:00
Collector buffers:    13:00:00 → 13:05:00
Loki receives entry:  13:05:00
Timestamp in log:     13:00:00
~~~

If the pipeline extracts the timestamp from inside the log, Grafana usually positions the entry by **event timestamp**. When an on-call engineer checks Last 5 minutes at 13:05, an entry stamped 13:00 sits right at or outside the window boundary depending on query/range semantics, even though it was just ingested.

### 9.1. Why Do Logs Arrive Late?

- Collector buffering while network/backend is unavailable.
- Batch retries after timeouts.
- Re-reading files after agent restarts or recovered positions.
- Application flushing log buffers late or writing files in batches.
- Host/container clock skew.
- Pipeline parsing timestamps or timezones wrong.
- Async workers emitting events carrying older business timestamps.
- Replaying/backfilling logs after an outage.

### 9.2. Where Are Timestamps Derived From?

A pipeline may use:

1. Timestamp parsed from the payload/log line.
2. Timestamp recorded when the collector read the line.
3. Timestamp supplied by the container/runtime.
4. Fallback timestamp when parsing fails.

Never assume the timestamp visible inside Grafana's message text is the timestamp Loki indexed for queries. Verify the **entry timestamp metadata** and actual timestamp stage configuration.

### 9.3. Timezones and Clock Skew

`2026-12-08T13:00:00+07:00` and `2026-12-08T06:00:00Z` represent the exact same instant. If a parser mishandles timezones or strips offsets, logs shift by hours.

Check:

- Timezone/offset in timestamp format.
- Whether hosts/containers sync clocks (NTP/chrony or equivalent).
- Whether the timestamp parser handles format and sub-second precision cleanly.
- What fallback timestamp applies on parse errors.
- Whether Grafana displays local time or UTC; changing display timezone never alters source timestamps.

## 10. Late-Arriving Data in Loki and Grafana

Loki stores log entries with the timestamps shipped by the pipeline. When an entry arrives after a dashboard has already queried that time window, **the previous query result does not automatically update**. Users must re-run or refresh to see newly ingested entries.

Example:

~~~text
13:00:00  Event occurs
13:00:10  Dashboard queries Last 15 minutes
13:05:00  Entry arrives at Loki with timestamp 13:00:00
13:05:10  Dashboard not refreshed yet → screen still shows old result
13:06:00  Refresh/re-run same time range → entry can appear
~~~

### 10.1. Late Arrival Differs from Wrong Time Range

If a user views Last 5 minutes at 13:06, an entry stamped 13:00 sits outside the range. Even though Loki just ingested it at 13:05, Grafana will not show it because **queries select by entry timestamp**, not arrival time by default.

### 10.2. Loki Has Limits for Old / Out-of-Order Data

Support for out-of-order entries, maximum lookback delay, old-sample limits, and batch handling depends on **Loki version, limit configuration, and tenant**. Excessively old entries may be rejected or handled per system policy.

Do not assume a universal “late window” across clusters. Check:

- Loki distributor/ingester logs and metrics.
- Configured old-log and out-of-order write limits.
- Tenant-specific limits if configured.
- Entry timestamp relative to ingestion time.
- Error responses on batch pushes and collector retry behavior.

### 10.3. Backfill and Replay

When replaying historical logs for investigation, separate **original event timestamps** from replay time. Use appropriate source labels/metadata to flag backfills when needed; avoid overwriting event timestamps with “now” merely to force logs into live dashboards, as that corrupts incident timelines.

## 11. Timestamp Stages and Parse Errors

A collector may parse timestamps from log lines:

~~~text
2026-12-08T13:00:00.100+07:00 ERROR payment failed
~~~

If the parser expects offset-free UTC or another layout, timestamp parsing fails. Fallback behavior depends on the pipeline; logs may still ship with collector read time or follow stage policy.

### 11.1. Cases to Verify

| Input | What to Verify |
| --- | --- |
| ISO 8601 with `Z` | Parser handles UTC accurately |
| ISO 8601 with `+07:00` | Parser preserves offset |
| Timestamp with nanoseconds | Precision and format support |
| Timestamp without timezone | Default timezone convention |
| Empty/malformed timestamp | Fallback behavior or parse error |
| Future timestamp | Acceptance window and source clock |
| Very old timestamp | Accept/reject policy and tenant limits |

### 11.2. Never Treat Message Text as Proof of Timestamp Metadata

A log line may print `13:00:00` while entry metadata carries `13:05` assigned by the collector. Logs visualization displays time from metadata or parsed fields depending on config. Inspect **entry time** and JSON body fields separately.

### 11.3. Parse Errors Can Break Queries and Filters

If JSON timestamp parsing fails in a pipeline, LogQL parsers can attach parse error labels per Loki mechanics. During debugging, inspect error labels such as `__error__` per your LogQL syntax/version; never filter them out upfront when hunting broken parsers.

## 12. LogQL: Checking Duplicates and Multiline

LogQL helps filter streams, match content, and parse fields. It **does not automatically turn an entry set into unique events** without an explicit aggregation or identifier.

### 12.1. Viewing Entries for a Service

~~~logql
{service_name="checkout",environment="production"}
~~~

This query selects log streams by labels. Use it as a baseline before adding content filters or parsers.

### 12.2. Finding Error Logs

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

`|= "ERROR"` filters **log line content** containing `ERROR`. If multiline merged the stack trace into one entry, the opening line or any substring inside the entry matches once; if unmerged, one stack trace can yield many unrelated entries.

### 12.3. Parsing JSON to Inspect Event IDs

~~~logql
{service_name="checkout",environment="production"}
  | json
  | event_id != ""
~~~

This example assumes JSON logs carrying an `event_id` field. The `json` parser extracts fields for pipeline filtering; exact syntax must match your real schema. If `event_id` is inside the body yet parsing did not run or used a different field name, the filter returns empty.

### 12.4. Counting Log Lines by Service

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production",service_name=~"checkout|payment"} |= "ERROR" [5m]
  )
)
~~~

This is the **number of matching log entries in a 5-minute window**, not unique events or failed HTTP requests. If an error was shipped twice, the count doubles.

### 12.5. Inspecting Parser Errors

~~~logql
{service_name="checkout"}
  | json
  | __error__ != ""
~~~

This illustrates finding entries where the JSON parser attached an error label. Verify pipeline error label names and filter behavior against your Loki version. Do not exclude `__error__` before finding why parsing failed.

### 12.6. Queries Do Not Automatically Deduplicate by Event ID

If two entries share the same `event_id`, the query above still returns both entries. Field parsing and filtering do not perform distinct counts. When unique event counts are needed, design dedup at source/pipeline or use an analytics engine supporting distinct operations while keeping duplicate-delivery visibility.

## 13. Why Not Use High-Cardinality Labels to Fix Duplicates?

A seemingly quick fix is making `request_id` or `event_id` a stream label to query individual events. That creates nearly one stream per request.

Consequences:

- Stream counts explode.
- Index and metadata overhead balloon.
- Label-based queries become unwieldy.
- Sensitive identifiers leak via labels/URLs/metrics.
- Dashboard variables listing event IDs become massive.

Instead:

- Keep stable, slow-changing labels like service/environment/cluster/namespace.
- Keep event IDs in the log body or structured metadata where supported.
- Parse event IDs in LogQL when investigating specific samples.
- When ID-based dedup is needed at the collector, keep state at a layer designed for it and document the window explicitly.

**Never add labels solely to make Grafana look up a single event easier.**

## 14. How Does Late-Arriving Data Affect Alerting and SLOs?

Refreshing a dashboard after late logs arrive displays past events at their historical timestamps. That **does not mean an alert fired when the event happened**.

### 14.1. Dashboard Re-Querying vs. Alert Evaluation

- Dashboards query on user interaction/refresh intervals.
- Alert rules evaluate on independent schedules, windows, and state machines.
- An alert evaluated earlier does not automatically re-evaluate retroactively as if late logs had arrived on time.
- Late logs can change historical query outputs when re-run, yet do not generate retroactive notifications.

### 14.2. Pick Observation Windows Accounting for Latency

If pipelines routinely experience ingest lag, a “last 5 minutes error logs” panel may temporarily miss entries. Measure **ingestion lag** and decide:

- Does the dashboard need a safe offset window (e.g., querying up to a couple minutes ago)?
- Should a dedicated panel monitor pipeline lag/collector health?
- Are retried or rejected batches detectable?
- Should SLOs/alerts rely on direct request metrics rather than lagged logs?

Do not arbitrarily widen time ranges to mask a slow pipeline. Longer windows alter count semantics and delay incident detection.

### 14.3. Define SLOs from the Right Source

If an SLO measures successful HTTP request ratio, properly instrumented metric counters usually fit far better than counting ERROR logs. Logs can drop, duplicate, be sampled, or arrive late. Use logs as **investigative evidence**, explicitly noting their limits whenever used for operational metrics.

## 15. Grafana Logs Visualization: Sorting, Expanding, and Limits

The Logs visualization renders entries chronologically and lets users inspect labels, content, timestamps, and details per version capabilities.

### 15.1. Sort Direction

Interfaces typically allow newest-first or oldest-first ordering. When checking for late arrival:

- Confirm sort direction.
- Set a time range wide enough to cover the event timestamp.
- Refresh/re-run the query after the collector finishes shipping.
- Inspect metadata timestamps rather than only time strings inside messages.

Older logs may sit far down the list when sorted chronologically; never conclude they are missing just by glancing at the top of the page.

### 15.2. Line Limits and Query Limits

Panels render a capped number of entries. Limits can sit in the query editor, datasource, Loki API, or UI. When thousands of lines exist, seeing a partial list never proves the backend stored only that many lines.

Check:

- Query limit/line limit.
- Pagination or load-more controls if supported.
- Query range and sort direction.
- Whether multiple streams/labels split paginated responses.

### 15.3. Expand Entry Differs from Collector Multiline

When one entry contains newlines, the UI lets you expand/collapse it. When every stack frame is a separate entry, expanding one entry cannot merge neighboring entries into the same event. Fix the collector pipeline or use context view during investigation.

### 15.4. Show Context

Some Logs/Explore experiences fetch neighboring entries around a log line. Context helps read preceding/following lines, yet never replaces multiline merging at the source and does not prove neighboring entries belong to the same request. Verify stream labels, timestamps, and event IDs.

## 16. Investigation Procedure for Duplicates

When an on-call engineer sees an error repeated 20 times:

1. **Pick a specific sample:** record timestamp, stream labels, message, and event/request ID if available.
2. **Disable UI dedup:** inspect individual entries within authorized scope.
3. **Compare timestamps and labels:** same pod/container/file or different sources?
4. **Compare event IDs:** identical ID or merely identical message?
5. **Check the application:** does it retry and log each attempt?
6. **Check collector topology:** are multiple agents tailing the same file or forwarding via two branches?
7. **Check retries/ingestion:** were batches resent after timeouts/error responses?
8. **Check queries:** is the dashboard merging multiple queries or two datasources?
9. **Re-measure counts:** compare LogQL entry counts against post-dedup UI groups.
10. **Choose where to fix:** app, collector, pipeline, or visualization alone if the goal is cutting noise.

### 16.1. Clues to Distinguish Causes

| Evidence | Stronger Hypothesis |
| --- | --- |
| Identical event ID, timestamp, labels, appearing twice | Forwarding/retry duplicate or replay |
| Same message, different request IDs | Multiple real requests hitting the same message |
| Identical event ID, different labels | Multiple collectors/replicas or fan-out |
| Incrementing attempt numbers | Business retries; should not be collapsed into one |
| One query returns one copy, dashboard shows two | Query merge/transformation/UI or duplicate queries |
| Explore on one datasource returns two copies | Duplicates exist in backend or backend response |

No single clue proves root cause alone; verify against source and pipeline configs.

## 17. Investigation Procedure for Multiline Logs

1. Pick a real, authorized stack trace.
2. Inspect raw output at the source or collector before multiline processing.
3. Identify the event opening line and rules for continuation lines.
4. Test whether `firstline` regex matches all log event types.
5. Check `max_wait_time`, `max_lines`, and byte limits.
6. Confirm the collector runs the intended pipeline on the right source.
7. Push to Loki in a test environment and query by stream labels.
8. Verify whether one entry contains newlines or split independent entries.
9. Test a back-to-back second event to check event boundaries.
10. Test malformed lines, oversized events, and slow continuation lines.
11. Confirm LogQL JSON/regex parsers do not break on the message.
12. Deploy only after confirming two requests never merge into one entry.

### 17.1. Multiline Test Matrix

| Test Case | Expected Outcome |
| --- | --- |
| Single-line event with timestamp | One entry |
| Multi-line stack trace | One entry holding all lines of that event |
| Next event with valid `firstline` | New entry starts cleanly, not glued to previous event |
| Slow continuation line | Merged if within wait window; otherwise handled per flush policy |
| Event exceeding `max_lines` | Deterministic split/flush without unbounded buffering |
| Malformed opening line | Explicit fallback/error metric; no silent mass-merging |
| Multi-line pretty-printed JSON | Handled per designed format or switched to single-line JSON |

## 18. Investigation Procedure for Late-Arriving Data

When an event stamped 13:00 appears in Grafana at 13:05:

1. **Record both timestamps:** event timestamp and collector/backend receipt time if observable.
2. Check host/container timezones and clocks.
3. Check collector buffers, queues, or retries.
4. Inspect batch push responses for rejected/too-old/out-of-order errors.
5. Verify the pipeline timestamp stage parsed the timestamp properly.
6. Re-run the exact LogQL inside an **absolute time range** covering event time.
7. Check query limits, sort direction, and tenant.
8. Refresh the panel/Explore after ingestion completes.
9. Measure ingestion lag across multiple entries rather than a single sample.
10. Assess whether alerts/SLOs are impacted by lag and pick suitable metric sources.

### 18.1. Diagnostic Table

| Observation | Possible Cause | Check |
| --- | --- | --- |
| Log appears only after refresh | Earlier query ran before ingestion | Re-run same absolute range |
| Log shows old timestamp | Event time differs from arrival time | Inspect timestamp metadata |
| Log shifted by hours | Timezone/clock skew/parser | Compare UTC, offset, and NTP |
| Log rejected on push | Too old, out of order, or limits | Distributor/ingester errors, tenant config |
| Log missing from Last 5 minutes | Event time sits outside range | Choose wider time range |
| Log visible in Explore but not panel | Filter, variable, limit, or transformation | Compare interpolated queries |
| Only subset of entries visible | Line/query limit or pagination | Check limits and load more |
| Newer logs sit at bottom | Sort direction | Sort chronologically |

### 18.2. Late Data Can Change Historical Query Results

A LogQL query run at 13:01 may count 5 entries in 13:00–13:01. After 3 late entries stamped inside that window arrive, re-running at 13:06 yields 8.

That is **historical query results changing as late data lands**, not necessarily the underlying metric flipping retroactively. In incident reports, record both query time and ingestion completion time whenever lag matters.

## 19. Correlating Logs with Prometheus Metrics and Tempo Traces

Logs are one pillar of observability; duplicates, multiline splitting, and late arrival directly impact metric and trace correlation.

### 19.1. Metrics Show Where Events Spike

Example PromQL:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

This query shows HTTP 5xx rates by service across evaluation steps. Metrics typically detect anomalies; logs clarify error messages and dependencies.

### 19.2. Loki Provides Log Details

~~~logql
{environment="production",service_name="checkout"} |= "payment failed"
~~~

If an event was sent twice, LogQL returns multiple entries. Cross-check event IDs, timestamps, pods, and request IDs before counting or stating error totals.

### 19.3. Tempo Provides Traces When Stored

~~~traceql
{ resource.service.name = "checkout" }
~~~

If logs carry real trace IDs, open the matching trace via configured Grafana/Tempo mechanisms. One trace has multiple spans; span count does not equal request count. Sampling, retention, and search limits can also hide traces.

### 19.4. Never Equate Log Counts with HTTP Request Counts Mechanically

One request can emit many log lines; one dependency failure can impact many requests; one log entry can be delivered twice. Therefore:

- **HTTP request count/error rate:** prefer properly instrumented metric counters.
- **Log line count:** entries matching LogQL.
- **Distinct request/event count:** requires defined identifiers and deduplication rules.
- **Trace count:** traces returned under search conditions; not automatically total traffic.

## 20. Dashboard Design for Duplicates, Multiline, and Late Arrival

A helpful logs dashboard lets responders tell **whether they are viewing raw or deduplicated logs**, how many results returned, and which timestamp range applies.

### 20.1. Suggested Layout

~~~text
Logs – Checkout production
  Environment | Service | Cluster | Time range

  [Log ingestion lag] [Entries/min] [Parser errors]

  [Logs – raw entries]
  [Logs – deduplicated view (if supported)]

  [Multiline / stack trace details]
  [Related metrics and trace links]
~~~

Summary panels need titles specifying exact units:

- “Log entries/min” rather than “requests/min”.
- “Returned entries” rather than “unique events”.
- “Ingestion lag” computed from two real timestamps.

### 20.2. Never Hide Duplicates Without Keeping an Audit Path

If using UI dedup:

- State the dedup mode in the panel description or title.
- Keep a path to view raw entries.
- Do not cite deduplicated display counts as official totals without verifying counting logic.
- Preserve request/event IDs or labels needed for investigation while avoiding high-cardinality indexed labels.

### 20.3. Multiline Must Preserve Context

Logs panels need adequate width, line wrapping, or expand controls to read stack traces. Still, **never rely on UI wrap** to restore event boundaries lost at the collector. If the pipeline sends lines individually, document how to inspect context or fix the pipeline.

### 20.4. Late Arrival Requires Visibility into Lag

When ingestion lag is frequent, a dedicated pipeline health panel prevents responders from misinterpreting missing logs as zero errors. Use collector/Loki metrics or event/arrival timestamps when provided by the pipeline; never fabricate ingestion lag solely from message text timestamps without an independent arrival timestamp.

## 21. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling Exact dedup and treating displayed count as events | Ignores backend duplicates or real retries | Compare raw query, event IDs, and sources |
| Using Numbers/Signature when latencies/IDs matter | Merges distinct values | Choose mode per goal, inspect raw |
| Two agents tailing the same file | Entries shipped twice | Fix ownership/discovery |
| Confusing business retries with collector duplicates | Loses attempt history | Preserve request ID/attempt and semantics |
| Promoting `request_id` to stream label | Cardinality explodes | Keep in body/structured metadata |
| Omitting multiline stage for stack traces | Each frame becomes a separate entry | Merge at collector before pushing |
| Overly broad `firstline` regex | Glues two events together | Test regex on real logs |
| `max_wait_time` too short | Stack trace split across multiple entries | Measure line gaps and tune |
| `max_wait_time` too long | Opening event lines arrive delayed | Balance latency and completeness |
| `max_lines` too small | Entries get truncated | Set limit for reasonable max event size |
| Turning on line wrap thinking multiline is solved | Entries remain split | Distinguish UI wrap from ingestion stages |
| JSON parser after multiline on non-JSON input | Missing fields or parse errors | Verify raw entry and parser |
| Wrong timezone in timestamp stage | Logs shifted by hours | Check format, offset, clocks |
| Viewing only Last 5 minutes when logs arrive late | Older-stamped events stay hidden | Use absolute range or wider window |
| Assuming refresh auto-fetches older missed logs | Dashboard keeps prior query scope | Re-run same range and check ingest |
| Ignoring Loki rejections/limits | Logs dropped silently | Inspect collector/distributor/ingester logs |
| Using LogQL Count as request count | Wrong semantics from multi-log requests | Use proper metrics or event IDs |
| Collector dedup via naive content hash | Drops valid retries/events | Design business-aware keys and windows |
| Watching only a deduplicated panel | Loses raw evidence | Keep raw view or Explore link |
| Treating trace search count as request count | Sampling/limits skew numbers | Use standard request metrics |
| Omitting query time in incident reports | Historical numbers hard to reproduce | Record event time, ingest time, and query time |

## 22. Guided Practice Lab

**Prerequisites:** Grafana, Loki, and a collector supporting multiline pipelines; Prometheus/Tempo if available. Sample data can be generated in an isolated lab environment. Never put sensitive logs, tokens, or personal data into practice exercises.

### Part A — Identifying Duplicates

1. Emit a synthetic event with a fixed `event_id` twice in the lab environment.
2. Query raw logs with LogQL:

   ~~~logql
   {service_name="checkout",environment="lab"} |= "payment failed"
   ~~~

3. Record raw entry count, timestamps, labels, and event IDs.
4. Enable Exact dedup in Logs/Explore if supported by your version.
5. Compare grouped line count against raw entries.
6. Change content so two entries differ only by millisecond numbers; test Numbers mode.
7. Vary IPs in the message; test Signature mode if supported.
8. Document which details are masked by deduplication.
9. Turn off dedup and confirm raw entries remain intact.

### Part B — Multiline Stack Traces

10. Emit an event containing a timestamped header line and at least three stack trace lines.
11. Query before enabling multiline; record entry count and content.
12. Configure multiline `firstline` matching your lab event format.
13. Ship another event and verify a single entry holds all related lines.
14. Ship two back-to-back events and verify they do not merge together.
15. Test a malformed line and an event exceeding line limits.
16. Inspect `max_wait_time`, `max_lines`, and collector logs.
17. Test line wrapping/expand in Grafana and note the difference from collector multiline.

### Part C — Late-Arriving Data

18. Generate a log event with an event timestamp backdated several minutes and ship it to Loki afterward.
19. Run a Last 5 minutes query before shipping and record results.
20. Ship the entry and confirm collector/backend acceptance.
21. Re-run the exact absolute time range; check whether the entry appears or is rejected per lab config.
22. Test a newer Last 5 minutes range past the event timestamp to see it fall outside the window.
23. Verify timezone/UTC offset and timestamp metadata.
24. If the backend rejects overly old/out-of-order logs, record the response and relevant limit settings; never raise production limits casually.

### Part D — Correlating Metrics and Traces

25. If Prometheus is available, compare HTTP request/error counters against LogQL counts; state clearly that one measures requests while the other measures log lines.
26. If logs have trace IDs, open the matching trace in Tempo.
27. Note that trace search counts can be affected by sampling/retention/limits.

### Acceptance Table

| Check | Evidence Required | Result |
| --- | --- | --- |
| Raw duplicates | Entries and event IDs before dedup | PASS / FAIL / NOT TESTED |
| UI dedup | Exact/Numbers/Signature tested if supported | PASS / FAIL / NOT TESTED |
| UI preserves raw | Raw query still shows all entries | PASS / FAIL / NOT TESTED |
| Multiline | Stack trace merged at clean boundaries | PASS / FAIL / NOT TESTED |
| Event boundary | Consecutive events do not merge wrongly | PASS / FAIL / NOT TESTED |
| Multiline limits | Wait time/lines/size tested on long events | PASS / FAIL / NOT TESTED |
| Late arrival | Event time vs. arrival/query time verified | PASS / FAIL / NOT TESTED |
| Timestamp | Timezone/clock/parser verified | PASS / FAIL / NOT TESTED |
| Loki limits | Rejected/out-of-order behavior identified | PASS / FAIL / NOT TESTED |
| Metrics correlation | Log lines not confused with requests | PASS / FAIL / NOT TESTED |
| Trace correlation | Real Trace ID and Tempo permissions verified | PASS / FAIL / NOT TESTED |

## 23. Self-Assessment Questions

### Question 1

Grafana Logs visualization collapses 10 identical entries into one group. Does Loki still retain all 10 entries?

**Hint:** UI dedup primarily alters presentation; run a raw query to verify backend data.

### Question 2

One request emits three ERROR log lines for three retry attempts. Should Exact dedup collapse them into one entry?

**Hint:** Not by default. Attempt history is operational evidence; if each retry has distinct meaning, preserve them.

### Question 3

Why should request IDs not become stream labels just to deduplicate?

**Hint:** Cardinality explodes, indexing bloats, and identifiers may leak; store them in the body/structured metadata instead.

### Question 4

Does enabling line wrapping in Grafana merge stack frames that were shipped as separate entries?

**Hint:** No. Line wrapping only changes how a single entry renders; multiline merging must happen at the collector/agent before shipping.

### Question 5

An event happened at 13:00 yet reached Loki at 13:05. Why might a Last 5 minutes panel miss it?

**Hint:** Queries usually filter by event timestamp; an event stamped 13:00 sits outside newer windows even if arrival time was 13:05.

### Question 6

Why does a LogQL Count of 300 not prove 300 failed HTTP requests occurred?

**Hint:** One request can produce multiple log entries; duplicates and retries also inflate counts.

### Question 7

When a stack trace accidentally merges two separate requests, what should be inspected?

**Hint:** `firstline` regex, timestamp format, `max_wait_time`, `max_lines`, line ordering, and collector pipeline.

### Question 8

An entry is rejected by Loki because its timestamp is too old. Can enabling dedup in Grafana fix this?

**Hint:** No. Check timestamps, ingestion limits, tenant policies, and collector retries; the UI only displays data that was successfully queried.

## 24. Operational Checklist

- [ ] Distinguished event, physical line, log entry, stream, and rendered line.
- [ ] Verified whether duplicates share an event ID or merely resemble each other in text.
- [ ] Meaningful retry attempts are not collapsed into a single error.
- [ ] Audited agent/collector topology to prevent double-tailing the same source.
- [ ] Verified retry/forwarding behavior and batch ingestion.
- [ ] UI dedup mode is documented; raw entries remain accessible.
- [ ] Exact/Numbers/Signature are not treated as backend dedup or distinct event counts.
- [ ] No request/event/trace IDs added as high-cardinality indexed labels.
- [ ] Multiline `firstline` regex matches actual log formats.
- [ ] `max_wait_time`, `max_lines`, and byte limits tested on long events.
- [ ] Tested boundaries between consecutive events and malformed inputs.
- [ ] Distinguished collector multiline from Grafana line wrapping/expand/context.
- [ ] Event timestamp, ingestion time, and query time recorded separately when needed.
- [ ] Timezones, clock sync, and timestamp parsers verified.
- [ ] Late/out-of-order/old samples tested against real limits and tenant configs.
- [ ] Query limits, line limits, sort direction, and pagination clearly understood.
- [ ] LogQL counts labeled as log entries, not automatically requests.
- [ ] Prometheus metrics and Tempo traces cross-checked with accurate semantics.
- [ ] Dashboard includes ingestion lag/parser error indicators where appropriate.
- [ ] Loki/Grafana permissions and sensitive data protected at the backend.
- [ ] Untested behaviors marked NOT TESTED rather than PASS.

## 25. Takeaways

**Duplicates, multiline logs, and late-arriving data are three distinct challenges, even though all three can cause on-call engineers to misread an incident.** Grafana can visually group similar lines to cut noise, yet UI dedup neither deletes data in Loki nor guarantees how many times an event was ingested. Multiline processing must merge physical lines belonging to one event at the collector before pushing; line wrapping merely makes long lines easier to read. Late arrival requires distinguishing event timestamp, ingestion time, and query time, alongside checking timezones, buffering, retries, and Loki limits.

When log line counts shift unexpectedly, inspect raw entries, event IDs, stream labels, and pipelines before altering panels. When stack traces split, verify `firstline` rules and event boundaries with real data. When logs arrive late, re-run the exact absolute time range and check timestamp metadata. Use Prometheus to measure traffic/errors with metric semantics, Loki to inspect log entries, and Tempo to examine real traces when available; **never turn log line counts, UI display counts, or found traces into unique request counts without explicit definitions and supporting evidence.**
