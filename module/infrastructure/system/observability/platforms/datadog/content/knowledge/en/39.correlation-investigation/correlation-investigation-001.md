# Standardizing Time and Scope Before Comparing Signals

An error rate chart spiking at 09:05, a few timeout logs at 02:05, and a slow trace in another region can lead a team to tell the wrong story about an incident. The first two timestamps may be the exact same instant in two different timezones; the remaining trace may belong to an unrelated set of requests. Before looking for correlation, you need to know when each source is referring to, which entity it covers, and how it measures it.

This lesson belongs to the **Correlation and Investigation** chapter and guides you through standardizing context when using Datadog to compare metrics, logs, APM traces, and change markers. All illustrated services, data, and timestamps are constructed for the lab. The lesson does not change account timezones, adjust clocks, edit log pipelines, or modify real collection configurations.

## 1. Comparison Starts with a Context Contract

A small profile helps investigators keep the same question while switching across multiple views:

```text
Question:
In which scope did checkout timeouts increase and which signals are related?

Absolute time range:
2026-11-29T09:00:00+07:00 to 2026-11-29T09:15:00+07:00

UTC equivalent:
2026-11-29T02:00:00Z to 2026-11-29T02:15:00Z

Scope:
service checkout-lab, env prod, region lab-a
Version / endpoint / request group: specify if needed

Observation unit:
Request, log event, span, host sample, or transaction?

Aggregation method:
Count/rate/average/percentile, bucket, and group-by.

Limitations:
Sampling, delayed ingestion, missing data, retention, and viewing permissions.
```

This is a contract constructed for the lesson, not an API schema or a single native Datadog field.

The three sources do not necessarily have identical counts. The first goal is to understand where they can be compared and where they differ.

```mermaid
flowchart LR
    A["Investigation question"] --> B["Time and timestamp"]
    B --> C["Entity scope"]
    C --> D["Unit and aggregation"]
    D --> E["Coverage and missing data"]
    E --> F["Comparison with clear boundaries"]
```

If a layer is not yet clear, keep it as a limitation to verify. Do not fill gaps with assumptions just to make chart lines look aligned.

## 2. Distinguish Event Time, Ingestion Time, and Display Time

| Concept | Meaning | Lab example |
|---|---|---|
| Event time | Timestamp when the event occurred according to the source | Application logs a timeout at 09:04:20 +07:00 |
| Ingestion time | Timestamp when the collection system received the data | Log arrives at the ingestion endpoint later |
| Official timestamp | Timestamp used by the query source to place the event on the time axis | May be selected from a parsed timestamp attribute |
| Display time | How the UI represents an instant in a timezone | 09:04:20 +07:00 or 02:04:20Z |

A log generated at 09:04 but sent at 09:07 may appear in different positions depending on which timestamp is actually used. Seeing it at 09:07 does not prove the error started at 09:07.

Datadog provides the Log Date Remapper to select an attribute as the official timestamp. If there is no suitable source timestamp or corresponding configuration, the ingestion time may be used. [Log Date Remapper Documentation](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/)

You need to check the official timestamp on the specific event along with the raw timestamp in the message/attributes. A field named `event_time` being present does not by itself prove it is controlling the time picker.

An event–ingestion difference may reflect buffering, connectivity, processing, or the source clock. Do not call the difference between the two timestamps “exact network transfer latency” if both clocks have not been verified.

## 3. Standardize Timestamp Formatting Without Changing the Instant

A format containing date, time, and offset helps make communication unambiguous. RFC 3339 describes timestamps relative to UTC, where `Z` represents UTC. [RFC 3339: Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339)

Example of the same instant:

```text
2026-11-29T09:05:00+07:00
2026-11-29T02:05:00Z
```

Do not add 7 hours to a timestamp that already contains `+07:00` to “convert it to Vietnam time.” Changing the representation preserves the instant; misinterpreting a string without an offset is a separate problem.

The string `2026-11-29 09:05:00` does not indicate a timezone. You need the source or logging contract to determine it, rather than defaulting it to UTC or the viewer's local time.

Distinguish named timezones from offsets:

- `+07:00` is the specific offset at the recorded timestamp.
- A regional timezone has historical rules and may observe daylight saving time.
- “Yesterday” or “start of day” depends on the timezone and calendar, not just absolute hours.

When comparing business days across multiple regions, record both the UTC instant and the applicable calendar rule. Do not assume a calendar day everywhere always corresponds to the same set of UTC hours.

## 4. Verify the Time Picker and Actual Time Range of Each Widget

Datadog distinguishes sliding, growing, and fixed time ranges. Sliding shifts both ends over time; fixed keeps both ends anchored. The time frame is selected in the browser timezone within the dashboard context, while queries execute in UTC. [Custom Time Frames Documentation](https://docs.datadoghq.com/dashboards/guide/custom_time_frames/)

Two people both saying “past 15 minutes” while opening views 10 minutes apart are looking at two different intervals. When investigating an event that already occurred, use an absolute time range and record both the date and timezone.

Profile example:

```text
Insufficient for handoff:
Past 15 minutes when viewing the dashboard.

Clearer:
2026-11-29 02:00:00Z–02:15:00Z.
View read at 02:20:00Z.
Filters and buckets included.
```

Dashboard global time only synchronizes widgets using the Global Time option. A widget with a local timeframe may display a different range according to its configuration. [Global time selector Documentation](https://docs.datadoghq.com/dashboards/widgets/configuration/#global-time-selector)

Therefore, before comparing two widgets, inspect their query/time settings. Being on the same dashboard is not enough to prove they share the same time range.

If using timeshift or a “compared to last week” chart, specify which series was shifted and which calendar anchor is used as the baseline. Do not present a time-shifted series as an event occurring concurrently.

## 5. Choose Window Boundaries and Watch for Boundary Data

The lab uses an internal convention:

```text
[t0, t1): counts events starting at t0, excludes events at exactly t1.
```

This is a convention for illustrative calculations, not a claim that all Datadog UI/APIs use identical boundary inclusion. When querying in practice, check how the tool handles timestamps and buckets at boundaries.

If combining two windows 09:00–09:05 and 09:05–09:10, an event at exactly 09:05 should not be double-counted in a custom sum. If both windows are inclusive, handle the overlap.

For spans or transactions crossing boundaries, ask which condition includes them in the set: start time, end time, or an aggregated metric within the interval? A trace starting before the window but ending in error inside the window may not match the counting behavior of a request-completion log.

Choose a broad context window to observe progression, then a well-defined analysis window to compute rates. Keep the two purposes separate:

| Window | Purpose |
|---|---|
| Before/after context | Observe baseline, changes, and delayed effects |
| Fixed analysis | Calculate metrics with a clear denominator and scope |
| Near-real-time check window | Observe recent response, watching for incomplete data |

Do not continuously shift boundaries to get a nicer correlation without documenting it. Every range change must be tied to a question and new evidence.

## 6. A Correct Timezone Does Not Prove the Source Clock Is Accurate

Two hosts both using UTC can still have clock skew. A host with the right timezone but running 60 seconds fast can make log ordering look wrong compared to another source.

Distinguish between:

| Issue | What to check |
|---|---|
| Different timezone display | Preferences, browser, and timestamp offset |
| Incorrect time string parsing | Format, source timezone, unit, and official date |
| Source clock skew | Time synchronization, offset, and source health |
| Late-arriving data | Buffer/queue/network and ingestion pipeline |
| Large buckets | Resolution and how points are plotted on the graph |

The Datadog NTP integration reports the offset between the reference clock and the local clock via the `ntp.offset` metric. The integration measures/reports; it does not replace the operating system's clock synchronization mechanism. [NTP integration Documentation](https://docs.datadoghq.com/integrations/ntp/)

If evidence shows a host was 60 seconds fast during a specific interval, you can annotate that in the analysis timeline. Do not modify raw timestamps or subtract 60 seconds uniformly across all history without knowing how stable the offset was.

Log A being 20 milliseconds earlier than B does not prove A caused B if clock precision or error margin exceeds that difference. Use trace relationships, IDs, and application mechanics to support ordering where appropriate, while preserving limitations.

## 7. Parsing a Timestamp and Setting the Official Date Are Two Different Steps

A parser may extract a time attribute without changing the official timestamp. Datadog documentation notes that a Grok date matcher parses the value, while a Log Date Remapper sets the appropriate official date. [Parsing dates Documentation](https://docs.datadoghq.com/logs/log_configuration/parsing/#parsing-dates)

Lab log example:

```json
{
  "event_time": "2026-11-29T09:04:20+07:00",
  "service": "checkout-lab",
  "message": "Lab: request timed out"
}
```

Looking only at `event_time` in the JSON is not enough. Check the official timestamp shown on the log and the time picker range.

If the message only says `09:04:20`, you must add the date and timezone from a reliable source before normalizing. An inappropriate year/date inference rule can place the log on the wrong day.

Editing a processing pipeline only affects new logs according to documentation; it does not automatically rewrite all previously ingested logs. Therefore, after any change, record the effective timestamp to understand the two data eras. [Logs Not Showing the Expected Timestamp Documentation](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/)

In this reading exercise, only inspect samples and document a plan. Actually editing parsers, preprocessing, or date remappers requires permissions and verification on representative logs, preserving the data needed for auditability.
## 8. Normalize Buckets and Resolution Before Reading Ordering

A point on a timeseries is typically an aggregation result over an interval, not an event happening at the exact cursor position.

Datadog metric queries have time aggregation; rollup selects the aggregator and aggregation interval under supported conditions. Wider viewing windows can lead to coarser rollups to limit the number of points. [Rollup Documentation](https://docs.datadoghq.com/dashboards/functions/rollup/)

Lab example:

| Source | Viewed resolution | What is known |
|---|---|---|
| Timeout metric | Sum every 60 seconds | How many occurred in the bucket |
| Log event | Millisecond timestamp per source | Official timestamp of a specific event |
| CPU graph | Average every 5 minutes | Average level over a longer interval |
| Deployment marker | A timestamp sent by a source | Marker meaning depends on the deployment source |

Do not conclude CPU rose 30 seconds before timeouts from two graphs where one uses 5-minute buckets. Move to an appropriate resolution or state that ordering cannot be determined at that granularity.

On the same data, `avg`, `max`, and `sum` say different things:

- Average can smooth out a short spike.
- Max preserves the peak observed in the bucket but does not tell how long it lasted.
- Sum only makes sense when summing an appropriate quantity and reporting method.

For example, a custom gauge for queue depth should not be summed over time and called “total queued requests.” You need a separate measurement model for total requests or wait time.

Distribution metrics have their own aggregation semantics and do not use rollup aggregators like ordinary metrics. Do not copy-paste a function chain from a gauge onto a latency distribution without checking semantics. [Rollup and distribution Documentation](https://docs.datadoghq.com/dashboards/functions/rollup/)

Timeseries can mark the last incomplete bucket as partial data. When comparing points near the present, check this status before calling a drop a recovery. [Timeseries Widget Documentation](https://docs.datadoghq.com/dashboards/widgets/timeseries/)

## 9. Read Units and Metric Types Instead of Just Looking at Shapes

Two lines both at value 100 are not necessarily comparable: one may be requests/second while the other is requests/minute or bytes.

| Quantity | Unit to record | Common confusion |
|---|---|---|
| Epoch timestamp | Seconds/milliseconds or schema-required unit | Off by a factor of 1,000 causing wrong timestamp |
| Duration | Seconds, ms, µs, or ns | Reading 0.2 seconds as 0.2 ms |
| Request rate | Requests/second | Comparing directly to a bucket count |
| Count | Count within defined interval | Summing cumulative counters as deltas |
| CPU | Fraction, percent, or CPU time per metric | Assuming all sources normalize the same way |
| Memory | Bytes, MB/GiB depending on config | Confusing units or dividing by wrong container count |

Metric type affects display and transformation. Datadog has COUNT, RATE, GAUGE, and DISTRIBUTION with corresponding rules; read the metric's metadata before applying modifiers. [Metrics Types Documentation](https://docs.datadoghq.com/metrics/types/)

For compatible count/rate metrics, `.as_count()` expresses the count per rollup interval while `.as_rate()` expresses the per-second rate. Do not use the two expressions interchangeably while omitting units. [Metric Type Modifiers Documentation](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

If 120 requests occur evenly over one minute, the count in that minute is 120, and the average rate is 2 requests/second. Do not report 120 requests/second from the same data.

A widget can override the display unit; that does not replace properly assigning units to the source data. Check metadata and the query, not just custom-written titles. [Unit override Documentation](https://docs.datadoghq.com/dashboards/widgets/configuration/#unit-override)

## 10. Define Entity Scope Alongside Time

A constructed scope:

```text
Service: checkout-lab
Environment: prod
Region: lab-a
Version: release-lab-b or stated set of versions
Endpoint / resource: order creation
Entity: requests on the path under investigation
Data type: metric / log / span / event
Intentional exclusions: health checks or synthetic traffic if aligned with the question
```

Do not exclude traffic just because it makes the chart look messy. Every exclusion needs a reason and must align with the question.

Common scope errors:

| Comparison | Why not equivalent |
|---|---|
| Prod logs vs metrics across all environments | Staging/dev data included in denominator |
| Errors in one region vs global requests | Rate does not reflect the affected population |
| CPU of one host vs service-wide latency | Need to know whether that host served the relevant requests |
| Version B traces vs logs across all versions | May mix in errors from an older release |
| Checkout endpoint vs latency of all endpoints | Request mix differs |
| Browser errors vs backend request errors | Unit and error location differ |
| Team tag vs service identity | Ownership does not mean the same workload |

Unified Service Tagging uses `env`, `service`, and `version` to help connect telemetry. However, tags must be reported accurately and have consistent meaning across every source. [Unified Service Tagging Documentation](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

One service can have multiple instances and versions running simultaneously. One host can run multiple services. Choose the unit based on the question, without switching back and forth between host and service without explanation.

Do not attach checkout's version to every dependency in a trace. When investigating a cross-service request, preserve each span's own context and the relationships between them.

## 11. Translate Shared Scope into Source-Specific Queries

Shared scope is intent; the actual query must match each source's schema. Attribute, tag, and resource names are not always identical.

Hypothetical lab example assuming tags `service`, `env`, and `region` exist across all three sources:

```text
Illustrative Logs / APM scope:
service:checkout-lab env:prod region:lab-a
```

If the log's region resides in a different custom attribute, use that field. Do not copy the exact query to a source lacking a region tag and then treat zero results as “no impact.”

Custom-built metric `lab.checkout.requests` assuming it is designed as an appropriate count/rate and carries those tags:

```text
sum:lab.checkout.requests{service:checkout-lab,env:prod,region:lab-a}.as_count()
```

This is a teaching metric name and query, not available out-of-the-box in every Datadog organization. Endpoint/version aggregation should be added only when the metric actually has those dimensions.

Lab mapping table:

| Meaning | Metrics source | Logs source | Spans source |
|---|---|---|---|
| Service | Verified tag | Reserved service or remapped source | Span service |
| Environment | Verified tag | Actual tag/attribute | Actual env |
| Region | Use only if metric has tag | Actual tag/attribute | Span tag if present |
| Version | Present on designed series | Present if log is properly enriched | Version of service emitting span |
| Endpoint | Supported tag/resource | Route per log schema | Actual resource/route |

The table describes what to verify; it does not enforce a single attribute path.

Dashboard template variables only affect widgets/queries where they are applied. Selecting `env=prod` at the top of a dashboard is not enough to prove every widget uses that filter. [Template Variables Documentation](https://docs.datadoghq.com/dashboards/template_variables/)

Re-read the rendered query and check a known event/series. If a required filter cannot be applied because the data lacks that dimension, document that the source cannot express the same scope rather than silently dropping the filter.

## 12. Requests, Log Events, Spans, and Transactions Are Different Units

One request can produce multiple logs and multiple spans. One user action can produce multiple requests due to retries. A timed-out request can still leave completed backend work behind.

Constructed example:

```text
1 order creation action
  -> 2 HTTP requests due to client retry
  -> multiple spans across checkout, payment, and database
  -> 6 log events across components
```

Do not sum 6 logs into 6 failing users. Do not sum spans from checkout, payment, and database and call that total incoming requests to the system.

Before reconciling counts, write down clearly:

- What does one record represent?
- Can there be multiple records for the same business unit?
- Are there retries, fan-out, or background work?
- Is there an ID allowing joining/deduplication aligned with the goal?
- Do the sources share the same definition of “error”?

An `ERROR` log may record an internal error that was successfully retried; an HTTP 200 response can also contain a failed business outcome. Do not use identically named statuses to infer identical impact.

If you need order counts, use a business source with the proper definition and permissions. Metrics/logs/traces can explain mechanisms, but do not automatically replace a transaction ledger.

Do not put request IDs or user-identifying data into metric tags just to perform joins. Choose the appropriate storage for detail and respect cardinality/cost limits.

## 13. Check Coverage, Sampling, and Retention

Two sources with the same time range and tags can still cover two different populations.

Datadog trace metrics are typically computed independently of trace ingestion sampling in supported setups, though exceptions exist such as sampling upstream of metric computation, including certain OpenTelemetry or X-Ray configurations. You must verify the actual data pipeline. [Trace Metrics and Sampling Documentation](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

Do not treat the number of spans found in an explorer as total production requests just because they share `service/env`. Indexed/retained data can differ from the dataset used to compute APM metrics.

With OpenTelemetry, where trace metrics are generated relative to sampling affects coverage. Documentation recommends placing `span_metrics` before sampling to cover spans received by the collector; a gateway receiving already-sampled data may still miss traffic. [OpenTelemetry Trace Metrics Documentation](https://docs.datadoghq.com/opentelemetry/integrations/trace_metrics/)

Checks by source:

| Source | What you need to know |
|---|---|
| Metrics | Which series are sent, reporting interval, tags, and calculation |
| Logs | Is the needed subset fully sent/parsed/indexed? |
| Traces/spans | Sampling/retention pipeline and retained scope |
| Events | Are any sources missing or sending late? |
| Infrastructure | Were hosts/containers mapped to the service when the event occurred? |

Missing data can be caused by a wrong filter, inactive source, viewing permissions, retention, sampling, or genuinely zero occurrences. Keep “not observed” distinct from “confirmed zero.”

When investigating historical data, check retention before concluding an error did not exist. A link no longer returning samples after some time does not erase an event that was previously verified.

## 14. Standardize Rate and Percentile Calculations

Numerator and denominator must share the same scope, unit, and window. For compatible counts, a window-wide rate usually requires total errors divided by total requests, rather than unconditionally averaging smaller bucket rates.

Constructed example:

| Bucket | Errors | Requests | Rate |
|---|---:|---:|---:|
| 1 | 1 | 10 | 10% |
| 2 | 9 | 990 | ~0.91% |
| Whole window | 10 | 1,000 | 1% |

The simple average of the two rates is about 5.45%, which does not equal the rate across 1,000 requests. If the goal is the request error rate over the whole window, use the proper calculation and state the denominator.

Do not substitute log count for the denominator when the numerator is failed requests. Do not use service-wide requests if the numerator belongs only to a selected endpoint or version.

For latency, per-host p95 cannot be arbitrarily averaged to produce service p95. You need a distribution source and proper aggregation. Likewise, summing span p95s does not yield end-to-end request p95.

A server-side latency metric, a root trace duration, and user wait time in the browser can have different boundaries. Record start/end points or measurement layers instead of comparing numbers in ms as if they measured the same quantity.

When the denominator is 0 or not yet adequately verified, the rate is undefined under that calculation. Do not fill in 0% error to represent an interval with no requests or missing data.
## 15. Late-Arriving Data and Continuous Lines Need Explanation

A fixed time window does not guarantee all data had arrived at query time. A reading taken at 02:10:05Z may differ from a later reading if sources were still sending data belonging to that window.

The record should keep both timestamps:

```text
Event interval being analyzed:
02:00:00Z–02:10:00Z.

Data reading timestamp:
02:12:00Z.

Source condition:
Evidence present/absent of buffering or delayed ingestion.
```

Do not wait a fixed arbitrary number of minutes and call every source “complete.” Choose a verification method based on the collection pipeline and observed delay; if unknown, record the limitation.

A continuous graph line also does not prove every point is a real sample. Datadog has interpolation and `.fill()` to control how gaps between points are filled depending on metric/query. [Interpolation and Fill Modifier Documentation](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/)

Keep these distinct:

| Appearance | What must not be inferred |
|---|---|
| Flat horizontal line | Source definitely sent the exact same value consistently |
| No points | Quantity is definitely 0 |
| Fill zero | Confirmed zero errors or zero traffic |
| Fill last | Current value definitely still equals last observation |
| Smoothing | Real spike does not exist |
| Timeshift making two lines align | Causality is proven |

If fill, smoothing, or timeshift is needed for analysis, document the function and purpose. Do not hide them when handing off a transformed chart.

When suspecting a delayed source, compare sample logs/metrics/events against source timestamps and the collection path. Delay can be variable; do not uniformly shift every point by 2 minutes just because one log arrived 2 minutes late.

## 16. Workflow for Comparing Multiple Signals in Datadog

The suggested workflow below can be used when opening dashboards, Logs Explorer, APM, or a Notebook in an authorized environment.

### 16.1. Lock Down the Question and Context

Write a specific sentence: “In prod, region lab-a, did the order creation endpoint see increased timeouts during 02:00–02:10Z, and which sources help explain it?” Avoid starting with “how does everything correlate?”.

Choose a before/after context window large enough to see baseline and change. Then lock the window used for calculations, noting the purpose of each range.

### 16.2. Lock Down Timestamps and Timezones

Open a sample record in each source. Check the official timestamp, raw timestamp, display timezone, units, and what was recorded at that moment.

If the timestamp source is unclear or clocks have issues, record the limitation before building an ordering. An alert firing after an event does not mean the condition only began when the alert fired.

### 16.3. Translate Scope to Each Source

Apply service/env/region/version/endpoint according to each schema. Re-read the query in every view and confirm the source has the required dimensions.

If a source only has host metrics, map hosts/containers/pods to the workload at that exact point in time. Do not use a current mapping for a historical incident if instances have changed.

### 16.4. Lock Down Aggregation and Coverage

Record units, count/rate/gauge/distribution, buckets, group-by, percentiles, sampling, and retention. Check whether data at the end of the window is partial or from a delayed source.

Do not force every source into the same chart type if doing so loses meaning. You can use counts for an overview and events/traces to explain a specific sample.

### 16.5. Compare and Retain Limitations

Place observations on the same timeline after standardization. State what matches, what does not match, and hypotheses to test.

```text
Observation:
Error metric increased within the defined scope.
A sample log/trace for the same request shows wait time.

Limitation:
Sample trace does not represent all requests; source clock needs further verification.

Hypothesis:
There may be a bottleneck in the observed wait path.

Next step:
Gather evidence on mechanism and an appropriate comparison cohort.
```

Matching time and scope enables meaningful comparison; it does not prove causation by itself. Multiple signals may reflect a single common cause or load effects.

### 16.6. Save Evidence for Others to Re-verify

Save queries, absolute time ranges, timezone, aggregation methods, and key results. If recording in a Notebook, check both local/global timeframes and filters inside each graph.

A dynamic link does not preserve numbers forever. If snapshots or exports are needed per organizational policy, record creation time and scope; do not treat a screenshot as a substitute for measurement definitions.

The lesson does not require creating artifacts in a real account. A draft containing the contract and lab evidence is sufficient to practice handoff.

## 17. Exercise: Three Sources That Appear Out of Sync

The exercise uses date 2026-11-29 and timezone +07:00. No pipeline edits or API calls are needed.

### 17.1. Question and Input Data

Question: “Did production checkout in region lab-a see an error increase during 09:00–09:10 +07:00?”

Provided data:

| Lab source | Initial state |
|---|---|
| Metric | Checkout prod, region lab-a, displayed in UTC, 60-second buckets |
| Another dashboard | Past 15 minutes, one widget uses its own local time range |
| Logs | Queries all environments and regions, profile displays +07:00 |
| APM samples | 12 spans retained in query set, 3 errors |
| Host CPU | One host runs both checkout and a background worker |

First, list at least three reasons you must not overlay the graphs and conclude CPU caused the errors. Point out mismatched time, scope, units, and workload mapping.

### 17.2. Standardize Time

Window to hand off:

```text
Local:
2026-11-29T09:00:00+07:00–2026-11-29T09:10:00+07:00.

UTC:
2026-11-29T02:00:00Z–2026-11-29T02:10:00Z.
```

Check which widgets use global vs local ranges. Do not just change the shared time picker and assume you are done.

Sample log:

```text
event_time in message: 2026-11-29T09:04:58+07:00.
Ingestion timestamp recorded in lab profile: 2026-11-29T02:06:20Z.
Official timestamp in lab source: currently following ingestion timestamp.
```

Learners must explain that the event per the message is 02:04:58Z, while official placement is at 02:06:20Z. The two timestamps differ by 82 seconds in the record, but the entire difference must not be called network transit time if clocks have not been verified.

At 02:05:30Z this log was not yet at the receiver. Not seeing it then does not disprove that the error had already occurred.

Do not modify the official timestamp of historical data to finish the exercise. Record the current state, explain the limitation, and suggest checking source/parse configuration if needed.

### 17.3. Standardize Scope

Filter logs to the right service/env/region when corresponding attributes exist. If logs lack region, record that the source cannot fully express the scope; an evidence-backed mapping or another source is needed.

For CPU, you need to know which checkout requests the host served in the window and whether other workloads consumed resources. Do not attribute all host CPU to checkout just because the host runs checkout.

For spans, preserve service/span role and sampling/retention source. Do not take a dependency's version as the entry service's version.

### 17.4. Compare Counts in the Right Units

After verifying scope, suppose the lab data reports:

```text
Request metric:
1,200 requests and 60 errors in the selected window.

Logs:
20 error log events found in the verifiable scope.

APM samples:
12 spans retained in the viewed set, including 3 error spans.
```

The request-based metric rate is 60/1,200 = 5%. Do not call 20 logs “20 failed requests” or 3/12 = 25% “the error rate of all production.”

Write what can be concluded:

```text
The metric within the verified set records 5% request errors.
Logs and spans provide explanatory samples, but their counts do not share the same unit/coverage.
There is no basis to convert the three counts into one combined total or a single rate.
```

If the metric itself was also computed after sampling in the lab configuration, learners must revise the coverage description and restrict conclusions. Do not keep an “all traffic” assumption when pipeline facts do not support it.

### 17.5. Check Buckets and Near-Present Sources

Suppose CPU uses a 5-minute average while the error metric uses a 1-minute count. Explain why a short CPU spike may be smoothed out and why second-level ordering cannot be inferred from these two series.

Suppose the last bucket is incomplete and logs are still arriving late. Record the reading time, the incomplete part, and how you plan to re-verify. Do not round missing data to 0 just to draw a tidy chart.

### 17.6. Deliverables

Prepare a brief containing:

- Absolute range in UTC and the required timezone.
- Description of event/official/ingestion timestamps of the sample log.
- Scope and queries/mappings for each source.
- Units, aggregation, buckets, and coverage.
- Conclusions that can be drawn and open questions.
- A next verification step aimed at finding the mechanism, not just making graphs align.

A satisfactory brief tells the reader why the numbers differ and which parts remain usable for continuing the investigation.

## 18. Common Mistakes

| Mistake | Appropriate handling |
|---|---|
| Two timestamps with different hours must be different times | Check offsets and convert to the same instant |
| Both in UTC means source clocks are synchronized | Check clock offset and time-sync sources separately |
| Parsed timestamp is already the official timestamp | Check preprocessing/remapper and specific events |
| Whenever a log appears is when the error occurred | Distinguish event, ingestion, and read times |
| Past 15 minutes is always the same window | Use absolute timestamps for handoffs |
| Every widget follows the top time picker | Check Global Time and local ranges |
| Displayed bucket is a single event at that exact timestamp | Read interval and aggregator |
| Two smooth lines rising together prove ordering | Check resolution, fill/smoothing, and clocks |
| Same service tag means same request set | Check env, region, version, endpoint, and source |
| Metric has every tag that spans have | Verify which dimensions actually exist on the metric |
| Log count equals request count | Record unit and possibility of multiple records per action |
| Indexed span count is all traffic | Verify sampling/retention and where metrics are computed |
| Mean of rates equals overall rate | Use numerator/denominator weighting aligned with the question |
| Average of p95s equals service p95 | Use distribution sources and proper aggregation |
| No Data means no errors | Check coverage, retention, permissions, and ingestion |
| Fill zero proves value is 0 | Preserve distinction between real data and display rendering |
| Same time and scope proves causation | Continue checking mechanisms and alternative hypotheses |

When results do not match, do not favor a source just because it gives an easier-to-read number. Ask what each source measures and how far it has been normalized.

## 19. Comparison Brief Template and Completion Criteria

Constructed template:

```text
Investigation question:
Feature / service / environment / location:
Version / endpoint / entity group:

Context window:
Calculation window:
UTC and offset/timezone used for display:
Boundary convention for calculations:
Data reading timestamp:

For each source:
- Name and data type.
- How event/official/ingestion timestamps are interpreted.
- Clock, parsing, time units, and precision.
- Query / filters / scope mapping.
- Record unit and error definition.
- Count/rate/gauge/distribution, aggregation, and group-by.
- Bucket, fill/smoothing/timeshift if any.
- Sampling, coverage, retention, permissions, and late-arriving data.
- Results, links, and limitations.

Numerator / denominator for each rate:
What shares the same scope:
What is not yet equivalent:
Confirmed observations:
Hypotheses to test:
Next evidence, owner, and review milestone:
```

Learners complete this lesson when they can bring sources onto a consistently understood timeline and scope while preserving differences in units and coverage. For the lab example, they must be able to explain that 09:04:58 +07:00 equals 02:04:58Z, why a late-arriving log is not a new event, and why 20 log events or 12 sampled spans do not replace the request denominator.

Standardization is not meant to force every source into producing the exact same number. It helps clarify where signals support one another, where differences come from, and which conclusions have enough foundation to continue investigating the system.
