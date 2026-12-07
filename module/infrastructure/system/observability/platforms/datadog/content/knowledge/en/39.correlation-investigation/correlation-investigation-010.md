# Recording Queries, Timestamps, and Investigation Data Limitations

An investigator finds a set of failed requests, takes a screenshot of a chart, and sends a “last 15 minutes” link. Two hours later, a colleague opens the link and sees normal data. The original finding was not necessarily wrong; the time window slid onto a different interval. Recording the query, absolute timestamps, data source, and counting method lets the team re-verify the reasoning instead of repeating the entire search.

Investigation note-taking is part of data-driven Datadog usage. It preserves links between questions, queries, observations, and limitations, while enabling smooth handoffs between on-call engineers, application developers, and platform teams. The goal is not logging every click, but retaining enough detail so others understand why a conclusion was reached and what remains unproven.

The running example is `checkout-api` calling `inventory-api` in `prod`, following a report of slow order placement. All timestamps, IDs, and numbers below are constructed illustrations, not evidence from a real system.

## 1. Define What an Investigation Record Must Keep

Each key piece of evidence should connect four parts:

```mermaid
flowchart LR
    Q["Question"] --> S["Source + query + time"]
    S --> O["Observation"]
    O --> L["Limitations and interpretation"]
    L --> N["Current conclusion / next step"]
```

For example, “inventory makes checkout slow” is insufficient for handoff. A record can step further:

| Part | Illustrative content |
| --- | --- |
| Question | In the sample failed request, where did checkout wait? |
| Scope | A trace linked to the order-placement action, env prod |
| Observation | Client span calling inventory takes up most of checkout's handling interval |
| Limitation | No inventory server span present in sample trace |
| Current conclusion | Prioritize inspecting inventory call path; internal slowness mechanism unconfirmed |
| Next step | Find inventory logs or traces using verified context |

This record does more than store a result. It tells the recipient what level the conclusion sits at and which data must be added.

A minimal handoff package typically needs:

- Reported symptom or investigation goal and business scope.
- Organization/site, application or service, env, and relevant slices.
- Absolute time window, timezone, and query execution timestamp.
- Exact queries, data types, and display/aggregation settings.
- A few sample records or traces with identifiers and UI-generated links.
- Observations, hypotheses, confirmed conclusions, and distinct limitations.
- Open questions, next owner/team, and conditions for next verification.

You do not need to save every trial-and-error query. Keep queries that back a major observation, rule out a hypothesis, or explain why scope shifted.

## 2. Record Complete Time Context, Not Just “When Errors Happened”

At least three types of timestamps must be distinguished:

| Timestamp type | Example | What is it used for? |
| --- | --- | --- |
| Event time | Request ended at 07:10:31 UTC | Ordering system progression |
| Data arrival / discovery time | Record appeared after buffer flush | Understanding ingestion delay and differences across reads |
| Investigator action time | Query executed at 07:18 UTC | Recording progression of the investigation |

Do not use discovery time by the investigator as the incident start time without supporting evidence. Similarly, when rollback starts and when traffic recovers are two distinct timestamps.

### 2.1. Save Absolute Windows and Timezones

A clear format:

```text
Date: 2026-11-29
Incident window: 07:05:00Z to 07:20:00Z
Local equivalent: 14:05:00+07:00 to 14:20:00+07:00
Reference timezone: UTC
Prior comparison window: 06:50:00Z to 07:05:00Z
```

Keep one standard format throughout, such as ISO 8601 with `Z` or an offset. You can add local time for quick reading by on-call responders, but never place two timezone-ambiguous notations side by side.

Datadog distinguishes sliding, growing-to-now, and fixed time frames. On dashboards, queries run in UTC while time selection ties to the browser timezone; check display settings when sharing. [Custom Time Frames](https://docs.datadoghq.com/dashboards/guide/custom_time_frames/).

“Past hour” suits live monitoring, yet incident evidence requires the exact start/end bounds used at inspection time. If watching live, record the query execution time and convert critical records to fixed windows before handoff.

### 2.2. Separate the Data Window from When It Was Confirmed

For example, at 07:12 the investigator does not yet see request completion logs; at 07:16 the record appears due to transport delay. Do not edit the old note to pretend “the record was always there.” Append instead:

```text
07:12Z — Q2 returned no completion events in the selected scope.
07:16Z — Re-ran Q2, saw record with event timestamp 07:10:31Z.
Interpretation — Initial result was incomplete due to late-arriving data; delay cause undetermined.
```

This preserves the distinction between system state and the team's state of knowledge.

### 2.3. Record Timestamp Precision

A user saying “around 2 PM” gives only an estimated timestamp. A one-minute rollup graph may only show a shift starting in one bucket, not allowing exact-second claims. Millisecond logs can still suffer clock skew across hosts.

| Evidence | Appropriate notation |
| --- | --- |
| Estimated user report | Around 14:00–14:10, no request ID yet |
| One-minute metric bucket | Started rising in bucket 07:08Z, exact second undetermined |
| Specific event | Event timestamp, source, and ID |
| Operational action | Start/end time logged by orchestration system |

Do not manufacture precision by appending `:00` seconds to every event and treating them as measured timestamps.

## 3. Preserve Queries as Context-Bound Checks

The query string is only part of the scope. Someone can copy the exact string yet select a different event type, index, service operation, or application and get different results.

Template for recording a query:

```text
Reference ID: Q1
Question: Which failed stock-reservation completion events occurred in the incident window?
Product: Logs Explorer
Scope: verified organization/site, env prod, service checkout-api
Time: 2026-11-29 07:05:00Z → 07:20:00Z
Query: env:prod service:checkout-api @event:inventory_reservation_failed
Search source: selected index set in UI
Display: list; sorted ascending by time
Executed at: 2026-11-29 07:24:00Z
Output to record: record count in scope and one inspected sample log
```

`event` in the example is an attribute emitted by the hypothetical app, not a mandatory field on every log. Real index names, record counts, and links must come from the investigated system; never fabricate entries to make templates look complete.

### 3.1. Keep Executed Syntax Exact

Use code blocks to preserve brackets, quotes, and exact attribute names:

```text
env:prod service:checkout-api @request_id:"req-demo-42"
```

In Logs Explorer, reserved attributes and custom attributes are queried differently; full-text and free-text also differ in scope. Therefore save the exact product and executed query, rather than writing “searched timeouts in checkout.” [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

If IDs must be replaced with placeholders in broadly shared docs, state clearly it is a template query and store references to original evidence where access permits. Redacted queries help runbooks yet do not reproduce a specific historical request on their own.

### 3.2. Name Queries by Question

A small numbered query set helps recipients follow the narrowing path:

| ID | Purpose | Illustrative scope |
| --- | --- | --- |
| Q1 | Find error completion events | Checkout service, incident window, specific error event |
| Q2 | Reconstruct one request | Same env/service, sample log ID, drop error-level filter |
| Q3 | Check related dependency | Inventory service, verified ID/context, same time |
| Q4 | Compare normal cohort | Same operation with success outcome, roughly similar conditions |

When changing a query, note what the change means. For instance, removing `status:error` is not arbitrary loosening; it is a deliberate step to see info/warn logs before and after the error. Shifting from one request to the whole service widens the unit of analysis; do not compare record counts from those two queries as the same measurement.

You do not need to keep every typo. An empty query should still be saved if it clarifies a boundary, such as “no dependency logs found using this ID; unconfirmed whether ID propagates to dependency.” That stops the next person from repeating the same test expecting results.

### 3.3. Record Filters Outside the Search Bar

These settings can alter the dataset even with an identical query string:

- Selected application or RUM event type.
- Log index, storage tier, or search source selected in UI.
- Live mode vs stored-data search in the product.
- Span kind, service/resource, primary tag, and APM options.
- Dashboard/notebook template variables and exact chosen values.
- Top N, sort order, group by, and series exclusions on charts.

Only record options actually active on the screen used. Do not add an assumed sampling setting to notes if unverified; write “unconfirmed” and state its impact on reasoning.

## 4. Record Aggregation, Units, and Denominators

A chart titled “latency” is insufficient for comparison. State which metric or source is measured, aggregation, grouping, units, and time rollup.

| Component | Example question to answer |
| --- | --- |
| Observation unit | Requests, spans, log records, sessions, or users? |
| Space aggregation | Sum/avg/max across all instances or per host? |
| Time aggregation | One-minute buckets, five-minute buckets, or full-window value? |
| Statistic | Average, p95, count, or rate? |
| Unit | Milliseconds, seconds, bytes, percent, or requests/second? |
| Denominator | Errors across whole service or order-placement endpoint only? |
| Missing intervals | How missing points are displayed—any fill applied? |

Datadog metric queries have aggregation; rollup determines how points are combined over time and the display interval. A wider window can switch to coarser resolution. Thus save queries alongside aggregation configs rather than keeping only graph shapes. [Rollup in Datadog](https://docs.datadoghq.com/dashboards/functions/rollup/).

### 4.1. Example of Two Correct Rates Answering Different Questions

Suppose in a confirmed window:

```text
Whole service: 10,000 requests, of which 40 failed.
Order-placement endpoint: 100 requests, of which 40 failed.
```

The service-wide rate is 0.4%, while the order-placement endpoint rate is 40%. The record must specify which denominator is used. Saying “40% errors” without endpoint and counting source easily misleads readers into thinking the entire system failed at that level.

Similarly, 40 error logs do not automatically equal 40 failed requests. One retried request can emit multiple logs; another request might not retain logs. When citing counts, state what is counted and conditions preventing it from representing all traffic.

### 4.2. Do Not Compare Different Measurements as One

A trace with an 8-second duration is evidence for a sample execution. Request p95 over ten minutes describes a dataset's distribution. Average CPU across hosts is yet another resource signal. They can support the same investigation, but never relabel them all “latency” and place them side by side as identical quantities.

When comparing before/after, keep the same query, scope, units, and aggregation if evaluating the effect of time. If scope must change to inspect a specific cohort, note the change and do not attribute the new difference solely to time.

APM trace metrics and searchable span sets use different calculation paths. Datadog docs also note sampling in OpenTelemetry SDKs can affect data used for metrics. Never infer traffic denominators solely from found trace counts without knowing the collection pipeline. [Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/).

## 5. Build an Evidence Timeline and Action Timeline

A shared timeline table can include both milestone types, provided a type column distinguishes them. Never let “saw error” be read as “error started.”

| UTC Time | Type | Illustrative content | Evidence | Limitation |
| --- | --- | --- | --- | --- |
| 07:05–07:06 | System observation | Endpoint error rate starts rising in bucket | Graph with recorded query and rollup | Exact first second undetermined |
| 07:08 | Operational action | Rollout started per deployment data | Event/release record | Does not prove rollout caused earlier error rise |
| 07:10:31.890 | System observation | Sample request ended in timeout | Sample log and context | Single request only |
| 07:14 | Investigation action | Q1 run, sample log selected | Query record | Inspection time, not error onset |
| 07:19 | Assessment | Prioritize inspecting inventory | Q2/Q3 and sample trace | Internal cause unconfirmed |
| 07:25 | Operational action | Load-reduction change per procedure | Change ID or actual event | Start time differs from effective time |

These timestamps are intentionally constructed to highlight a constraint: error rate had already risen before the rollout, so temporal proximity alone cannot claim the rollout triggered the errors. When multiple changes happen sequentially, preserve original order instead of noting only the most recent change remembered.

### 5.1. Record Unknown Intervals

Use ranges instead of a single timestamp when evidence does not permit greater precision:

```text
Onset: falls within 07:05–07:06Z per 60-second graph.
First log found: 07:05:42.100Z in current index set.
Unknown: whether earlier unretained errors occurred before that log timestamp.
```

“First log found” differs from “first error occurred.” This distinction is vital when queries filter by service or error type, as other types may appear earlier.

### 5.2. Do Not Force Everything into a Causal Chain

Two logs on two machines with close timestamps do not establish A caused B. Trace context, message IDs, parent-child relations, or known orchestration rules connect progression. Record the linking evidence, not just timestamps.

If clock skew is unverified, flag uncertainty when events sit very close together. Never edit raw timestamps to make a timeline look “tidy”; you can add a normalized-time column or conversion note while preserving source timestamps.

## 6. Save Links, Graphs, and Data Samples in Their Proper Roles

Four formats typically complement one another:

| Format | Value | Limitation |
| --- | --- | --- |
| Link to event/trace or query | Enables drilling in and checking data | Depends on time, permissions, and data still retained |
| Text query with scope | Readable and reconstructible | Results can shift when data arrives late or retention expires |
| Relevant graph image/snapshot | Preserves shape and state at view time | Does not replace queries or granular data |
| Sample notes with IDs and minimal attributes | Preserves cited evidence in arguments | Represents samples only; requires scope and provenance |

Use UI-generated links instead of assembling untested URLs by hand. For traces, Datadog advises opening **Open Full Page** to get a permalink; the header displays ID and timestamp for cross-checking. [Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

After saving, re-open the link and confirm organization, time range, query, events, and key filters. Sharing a link does not alter recipient permissions and does not extend data retention.

### 6.1. Saved Views Are Not Fixed Historical Snapshots

Logs Explorer Saved Views store queries, display settings, and facets to return to a context. Datadog docs note they target live time ranges; fixed time ranges are converted upon saving. Therefore never save just a Saved View name to represent an incident window. [Logs Saved Views](https://docs.datadoghq.com/logs/explorer/saved_views/).

You can use Saved Views as workflow shortcuts, yet investigation records still require absolute timestamps and historical queries. Test real links by re-opening them to see whether time stays fixed or slides.

### 6.2. Notebooks Combine Reasoning with Graphs

Datadog Notebooks support text, code blocks, and graphs for investigations or postmortems. Graphs can use local time or sync to the notebook's global time; check this setting when placing sources side by side. [Datadog Notebooks](https://docs.datadoghq.com/notebooks/).

A clean layout is: question → scope → graph → observation → limitations → sample links. If two graphs use different local time frames, state so before comparing. A notebook holding live graphs still does not become a permanent backup of all underlying records.

## 7. Place Data Limitations Right Next to Results

A generic line like “data may be incomplete” at the bottom of a document is usually too vague. Limitations belong next to the observation they affect and should specify what must not be inferred.

| Limitation type | Example notation | Impact on conclusion |
| --- | --- | --- |
| Sampling | Searchable traces not confirmed as all traffic | Do not infer service error rate from sample trace count |
| Retention/indexing | Searched only retained logs in selected scope | Do not treat empty results as zero logs ever emitted |
| Instrumentation | Client span present, dependency server span absent | Cannot fully explain time inside dependency |
| Access rights | Investigator sees only granted indexes | Data outside current permissions uninspected |
| Parsing | Request ID remains in message text, no attribute | Attribute query has not checked intended set |
| Timing | Clock skew between two machines unconfirmed | Cannot settle ordering of closely spaced events |
| Cardinality/display | Table displays Top N groups | Unshown groups are not excluded |
| Export/download | Keeps only one page or subset of results | Do not call that set all matching records |

### 7.1. Distinguish Generated, Ingested, and Retained Data

For tracing, retention filters choose which ingested data stays searchable; they do not replace ingestion settings. When recording trace search results, confirm searched data scope and applicable retention rules. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

A log having a trace ID with no openable trace may result from the trace not being ingested or not retained. Notes should say “could not open corresponding trace in current scope,” rather than “application did not emit traces” without checking the source.

For logs, indexes have distinct retention and quotas. Record selected indexes and verified retention periods; do not fill in one generic default retention across all sources. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

If policy at incident time is unknown, log it as an open question. Current config does not always prove historical config; raising retention post-incident also cannot recreate data never retained.

### 7.2. Distinguish Live Streams from Historical Data

Live Tail displays logs streaming into Datadog, including unindexed logs, and may sample display under high match volumes. Observations in Live Tail must be logged specifically as streaming observations, not complete historical queries. [Live Tail](https://docs.datadoghq.com/logs/explorer/live_tail/).

Example:

```text
L1 — Live Tail at 07:30–07:32Z showed dependency_timeout events from checkout-api.
Limitation — Not confirmed all events in stream appeared; does not prove 07:10Z data was retained.
```

This proves the current shipping path works for observed samples. It does not disprove a collection gap at 07:10Z.

### 7.3. Record Empty Results as Conditional Checks

Overstated phrasing:

```text
Inventory had no errors.
```

Verifiable phrasing:

```text
Q3 returned zero status:error logs for inventory-api during 07:05–07:20Z
under current index set and permissions. Unconfirmed whether the service logs
error level for this timeout type, and logs outside those indexes were not checked.
```

You do not need to list every theoretical possibility. Record limitations that genuinely remain unchecked and impact the question. Once logging policy and coverage are verified, append that evidence and narrow the limitation accurately.

Datadog cites restriction queries, index permissions, quotas, and timestamps as potential reasons logs do not show up. Use those leads to troubleshoot when needed instead of assuming every empty query is a permissions issue. [Logs Troubleshooting](https://docs.datadoghq.com/logs/troubleshooting/).

### 7.4. Do Not Compare Counts Across Differently Sampled Sources

RUM sessions, APM requests, spans, and log records are different units. Detailed session retention can differ from metrics generated from ingested data; with RUM without Limits, Datadog separates ingestion from indexing. [RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

One session can span many requests and each request many logs. If stating “found 20 sessions and 80 failed requests,” keep both units intact instead of converting to “100 affected people.” Only estimate user scope with an appropriate method and dataset, along with estimation limits.

## 8. Separate Observations, Hypotheses, and Decisions

Notes can contain both data and judgment, provided readers can tell which layer is speaking.

| Entry type | Example | What must accompany |
| --- | --- | --- |
| Observation | Sample trace has two client spans calling inventory | ID/link and scope |
| Inference | Retries contribute to sample request's duration | Timeline and related intervals |
| Hypothesis | Pool waiting may cause inventory to respond slowly | Next check and refuting evidence |
| Decision | Chose to check pool metrics first | Owner and rationale for priority |
| Action | Config change applied | Timestamp and real change record |
| Verification result | Post-change requests show fewer errors in inspected scope | Pre/post queries, time, and limitations |

If a hypothesis is refuted, keep a brief record to prevent repetition. Example: “H1 unsupported: within the same region and operation, old version showed similar latency; pivoting to shared dependency.” Never erase all trace of H1 and let newcomers retry from scratch.

When conclusions change, note timestamps and new evidence. Prior entries can be marked superseded rather than silently rewritten as if the team always knew the final answer. This preserves decision progression and surfaces missing telemetry that slowed investigation.

### Observed Recovery Differs from Confirmed Cause

After an action, error rate may drop at the same time traffic drops or a dependency recovers on its own. Recording “post-change, error rate dropped in this window” is an observation; “change fixed the cause” needs a stronger chain of evidence.

Handoffs must distinguish:

```text
Current status: impact signal dropped per query Q5.
Cause: not yet fully confirmed.
Remaining work: verify waiting mechanism and recurrence conditions.
```

That lets the team close emergency mitigation while keeping necessary causal follow-up alive.

## 9. Reusable Investigation Record Template

The template below is a content structure adaptable to whatever note-taking tool your team uses. It is not an API payload or executable Datadog config.

```text
Investigation title:
  [symptom + service or business flow]

Scope:
  Organization/site:
  Application/service/env:
  Resource, version, region, or instance if identified:

Timing:
  Absolute incident window and timezone:
  Comparison window:
  Note update timestamp:

Primary question:
  [what needs verifying]

Evidence E1:
  Source/product and data type:
  Query and filters outside the search bar:
  Selected time range:
  Aggregation/group by/rollup/unit if applicable:
  Observation:
  Sample links and IDs:
  Limitations affecting observation:

Timeline:
  [timestamp] [type: event/action/assessment] [evidence source]

Hypotheses:
  H1:
  Supporting evidence:
  Check or refuting condition:
  Current status:

Conclusion:
  Confirmed:
  Unconfirmed:
  Scopes not to generalize to:

Handoff:
  Next question/step:
  Owning person or team:
  Data at risk of retention expiry needing procedural handling:
```

A small investigation does not need dozens of irrelevant fields filled out. You can place shared scope at the top and list only differences per evidence item. With multiple services, each service still has its own version and resource; do not let a shared header accidentally apply a frontend version onto the backend.

### Example Short Yet Complete Conclusion

```text
During 07:05–07:20Z, on the order-placement endpoint of checkout-api/prod,
Q1 found a cohort of timeout completion events. E1 is a sample log, E2 is
the linked trace verified by context. The sample request made two attempts
waiting on inventory before failing.

Inventory's server-side progression is unconfirmed as E2 lacks a server span.
Q1 log count must not be used as failed user count. Next step:
inventory owners inspect the matching operation using the recorded context.
```

In real practice, attach queries, timestamps, IDs, and links in E1/E2. The conclusion stays crisp because evidence sits in its dedicated section; recipients are never forced to guess from a screenshot or a lone service name.

## 10. Check the Record Before Handing Off

Perform one re-open check under appropriate mode and permissions to verify readability and traceability. This tests the evidence package, not an endless re-run of the entire investigation.

| Check | Passing sign |
| --- | --- |
| Time | Re-opening preserves recorded incident window; timezone unambiguous |
| Scope | Service/env/application and search sources right |
| Query | Copy-pastes cleanly preserving syntax and custom fields |
| Graph | Includes units, statistics, group by, and rollup details |
| Data samples | Links/IDs resolve to cited records, if still retained |
| Reasoning | Observations and hypotheses separated |
| Limitations | Samples not inflated into totals; empty queries not treated as absolute proof |
| Handoff | Next step and owner clear, beyond just “continue monitoring” |

When recipients cannot open a source due to permissions, keep sharing within organizational policy. Share a minimal appropriate excerpt or ask the owner to inspect that data; never copy entire sensitive logs to a broad-access location just to bypass access controls.

Investigation records usually need only services, timestamps, technical identifiers, and relevant attributes. Never put API keys, tokens, payment payloads, or unrelated personal data into shared examples. If a value must be redacted, note the redaction clearly so readers understand reproducibility limits.

## 11. Exercise: Let Someone Else Re-open the Investigation

Pick practice data or a historical incident you have permission to access. No new fault injection is needed to practice documentation.

1. Pick a narrow question, such as whether a timed-out request retried.
2. Record queries, scope, absolute time range, and execution time.
3. Pick a sample log or trace, keeping ID and UI-generated link.
4. Add a related graph if it clarifies scope; record units and aggregation.
5. Write one observation, one hypothesis, and at least one real remaining limitation.
6. Switch browser/tab or ask a colleague with proper access to re-open using the record.
7. Note what reproduced cleanly and what caused differences.

Try three more situations:

| Situation | What learners should catch |
| --- | --- |
| Link uses last 15 minutes | Sliding window no longer represents the old window |
| Graph and logs use different timezones | Must convert rather than inferring order from ambiguous local hours |
| Query keeps only errors while tracing timeline | Info/warn steps excluded; scope shift must be noted |

If data has already aged out of retention, the goal is not forcing old queries to return hits. Check whether the record still states what was observed, in which source, how, and how conclusions were bounded. This is why written reasoning must accompany links.

## 12. Completion Criteria for Documentation

You are ready to hand off when a reader understands the question, can reconstruct scope while data remains available, can locate cited samples, and knows what remains unconfirmed. A document does not need to be long if core details are clear.

A useful record preserves enough trail to connect queries to observations and observations to decisions. It also preserves limitations when sampling, retention, permissions, or instrumentation prevent a complete answer. That way, the next investigation begins from verified evidence rather than ungrounded confidence.
