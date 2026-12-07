# Combining Metrics, Logs, Traces, and SLOs in the Same Context

A rising error chart shows something is abnormal. Logs help read detailed events; traces show execution paths and dependencies; SLOs place an incident against service targets. A dashboard's value comes from signals referring to the exact same system, scope, and time.

Placing four widgets side by side does not create that link automatically. One widget might look at production while another includes staging; error count might count log lines while traffic counts requests; an SLO might keep a 30-day window while charts are zoomed to 15 minutes.

This lesson builds a design for an investigative dashboard on a lab checkout flow, with paths from overview to specific logs/traces and evidence recorded in a Notebook.

## 1. Define the Context to Preserve Throughout

Context consists of multiple components:

```text
Application/service and owner
Environment and journey/endpoint scope
Timeframe, timezone, and widget synchronization
Version/region/host or group under investigation
Definitions of traffic, errors, latency, and SLO
Data sources, sampling, indexing, and retention
Drill-down path from numbers to events/requests
```

Example lab dashboard contract:

| Component | Illustrative convention |
|---|---|
| Service | `checkout-api` |
| Default environment | `lab` |
| Journey | `journey:checkout` |
| Primary question | Is the flow failing or slow, what is the scope, and what is the SLO impact? |
| Initial investigation window | Last 1 hour, then switch to fixed range during analysis |
| SLO | Availability by eligible requests, long-term window explicitly noted |
| Owner | Team responsible for checkout |

`journey` is a custom example tag that must actually be emitted on relevant sources. Do not assume Datadog attaches it automatically from the dashboard title.

### Role of Each Signal

| Signal | Suitable question | Limitation |
|---|---|---|
| Metrics | How many, how fast/slow, which group is anomalous? | Aggregations do not hold the full story of each request |
| Logs | What specific events/errors did the app record? | One request may emit multiple logs or retain none |
| Traces | Which components did the request traverse and where is time/error? | Finding examples depends on instrumentation and retention |
| SLO | Within which window does the service meet agreed targets? | Results depend on good/total definitions or selected monitors |

Dashboards should guide viewers through these questions sequentially, not merely display every available source. Datadog widgets support multiple data sources and visualizations by purpose. [Dashboard widgets](https://docs.datadoghq.com/dashboards/widgets/).

## 2. Standardize Tags and Reconcile Schemas First

`env`, `service`, and `version` under Unified Service Tagging form the foundation for connecting metrics, logs, and traces in the same scope. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

A mapping table is required:

| Concept | Metrics | Logs | Traces | SLO |
|---|---|---|---|---|
| Environment | Tag `env` | Reserved field/tag per pipeline | Service/span tags | Scope in SLI or source monitor |
| Service | Tag `service` | `service` matching app name | Instrumented service | Matching service in definition |
| Version | Tag if metric has this dimension | Logged/remapped release | Service/span version | Filterable only if data/SLO type supports it |
| Journey/endpoint | Bounded metric tag | Appropriate attribute/tag | Resource or matching custom attribute | Request set/monitor group matching contract |
| Host/region | Actual existing tags | Parsed fields/tags | Attributes present in source | Do not assume SLO metadata equals telemetry scope |

Not every tag on raw spans exists on APM trace metrics. Not every log attribute uses the same syntax as metric tags. When schemas differ, configure intentional mapping/filters and document them rather than creating one catch-all variable that only works on some widgets.

### Same Word, Different Meaning Is Still Wrong Context

`service=checkout` in logs and `service=checkout-api` in metrics can be naming drift. `env=prod` and `env=production` can split data into two groups. If they name two different systems, do not merge them just to make a widget show data.

Pick a lab request and compare its identity across relevant metrics, parsed logs, and traces. If pipeline or instrumentation changes are needed, address that at the data source; dashboard queries should not mask missing standardization with confusing filters.

### Add Request-Level Correlation When Needed

Trace/span IDs written by logging integrations or log injection connect logs to request traces. Ensure fields are propagated, parsed, and recognized properly by the SDK/pipeline rather than appearing only as a string inside a message. [Correlate logs and traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Do not use business user IDs as metric tags or substitute them for trace IDs to fake correlation. Request IDs help lookups, but they do not automatically construct parent-child span relationships.

## 3. Arrange the Dashboard by Investigation Questions

A suggested layout:

```text
Header: owner, scope, filter variables, and definition notes

Row 1: SLO/long window | Total traffic | Error ratio | Latency
Row 2: Traffic and errors over time | Latency by appropriate group
Row 3: Related logs | Slow/error traces and dependencies
Row 4: Deploys/events, runbook, and Notebook links
```

This is a learning structure, not a built-in Datadog dashboard. Choose widgets corresponding to real data:

| Item | Suggested widget/data source |
|---|---|
| Traffic, errors, latency | Timeseries/Query Value using appropriate metric types |
| Error messages | Log list or table within selected scope |
| Slow/error traces | Suitable APM widget and path to Trace Explorer |
| SLO | SLO widget or SLO List depending on purpose |
| Context and definitions | Notes & Links |
| Deploys and changes | Events/overlays or corresponding investigation links |

Timeseries supports metrics, log events, and indexed spans; each source retains its own query semantics and dataset. [Timeseries widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

Keep traffic and error ratio next to each other so viewers know whether errors rose because volume increased or because the failure rate worsened. Keep units and aggregations clearly labeled; never leave a latency chart unclear on whether it shows average or p95.

If multiple signals have very different units, use time-synchronized widgets instead of stacking everything onto one axis that makes shapes look correlated. Lines rising together are a clue, not proof of causation.

## 4. Template Variables Must Actually Filter the Right Widgets

Create variables matching required tags/facets, for example:

| Variable name | Tag/attribute | Lab default |
|---|---|---|
| `env` | `env` | `lab` |
| `service` | `service` | `checkout-api` |
| `version` if needed | `version` | `*` |
| `region` if present on target sources | `region` | `*` |

Do not add variables just to make the header look complete. Every variable must be verified against the widgets it is expected to control.

Datadog distinguishes the full variable from its value portion. For a variable `env` bound to tag `env` with `lab` selected, `$env` represents `env:lab`, while `$env.value` is `lab`. Choose syntax by context to avoid creating `env:env:lab`. [Template variable syntax](https://docs.datadoghq.com/dashboards/template_variables/).

In the query editor, use the suggested variable in the right filter/group field. If the same variable does not fit a source's schema, use intentional mapping or document that the widget keeps its own scope.

### Verify Using a Choice with Different Results

Switch `env` from lab to another environment with data, then open each widget's query. Confirm the variable is actually in the filter and data changes to the right scope. Do not assume the entire dashboard is synchronized just because the dropdown text changed.

A widget showing no data after filtering may reflect a missing tag, uningested/unindexed data, retention, permissions, or no traffic in that scope. Do not turn empty results into 0 or widen to `*` across all sources just to hide a context bug.

## 5. Design Metrics and Denominators for the Same Request Set

The metric names below are custom lab metrics, not Datadog defaults:

| Lab metric | Contract |
|---|---|
| `lab.checkout.requests` | Counts eligible HTTP checkout responses |
| `lab.checkout.bad` | Counts 5xx responses within that exact eligible set |
| `lab.checkout.good` | Counts non-5xx responses in the same set |
| `lab.checkout.duration` | Duration distribution of the defined set, unit milliseconds |

Each eligible response belongs to good or bad exactly once. The illustrative SLO here measures HTTP availability per this contract, not business transaction success rate. For example, 4xx may count as good under this HTTP contract while still representing an incomplete checkout from a product view.

Record source limitations: response counters do not automatically cover failures occurring before a response exists. If the goal requires measuring those cases too, pick an appropriate source/definition instead of assuming the counter set represents everything.

### Example Queries Before Adding Variables

```text
Total:
sum:lab.checkout.requests{env:lab,service:checkout-api,journey:checkout}.as_count()

Bad:
sum:lab.checkout.bad{env:lab,service:checkout-api,journey:checkout}.as_count()

Good:
sum:lab.checkout.good{env:lab,service:checkout-api,journey:checkout}.as_count()
```

These queries assume the matching metric types and tags have been submitted. When using `env` and `service` variables per the config above, the example scope becomes:

```text
sum:lab.checkout.requests{$env,$service,journey:checkout}.as_count()
```

Read the expanded query to verify the actual filter, especially when selecting multiple values or `*`. Do not manually prepend a prefix again to a variable that already includes key:value.

### Error Ratio and Total Must Use the Same Aggregation

Let query `a` be bad count and `b` be total count. A per-bucket formula can be:

```text
100 * a / b
```

For a window-wide Query Value, you need the ratio of total bad over total requests in the window, not a simple average of per-host or per-minute ratios. A low-traffic host should not carry equal weight with a host serving most requests when the question is the error rate of the whole flow.

When total is 0 or data is missing, report that state/limitation accurately. Do not force missing values to 0% errors just to keep widgets green; "no measurement yet" differs from "measured with zero errors."

### Latency Must Have Consistent Meaning

If `lab.checkout.duration` is a distribution with appropriate percentile aggregations enabled, p95 can be queried in the matching scope:

```text
p95:lab.checkout.duration{$env,$service,journey:checkout}
```

Set a clear title and unit, such as "Checkout HTTP duration p95 (ms)." Do not switch the display unit to seconds while readers still assume raw values are ms; nor average per-host p95 values to call it service-wide p95.

If the source metric is an average or lacks percentile aggregation, choose another valid measurement. Prepending `p95` to an arbitrary metric does not create a distribution that the data never collected.

## 6. Logs and Traces Provide Examples, Not Equivalent Counters

Create a logs widget scoped to the service/journey and an APM widget to inspect failed/slow requests. Use each source's query editor; confirm fields are parsed/indexed and keep filters aligned with the chosen context.

An expanded lab search scope might be:

```text
env:lab service:checkout-api journey:checkout
```

Error logs can add `status:error` if the pipeline maps log levels properly. For APM, choose error/latency conditions using fields actually supported by that source, rather than copying a log query with custom attributes and assuming identical results.

### Error Logs Do Not Equal Failed Requests

One request may log on retry, log a dependency error, and log a handler error, producing three error lines for a single failure. Other requests may not log or may be excluded from indexing.

Therefore, do not divide error log line counts by request metric counts and call it request error rate, unless a mapping contract and data source prove that calculation is valid.

Traces also have multiple spans per request. An errored dependency span may be retried successfully so the root request still succeeds. Counting all error spans answers a different question than counting failed requests.

### Understand Trace Metrics vs. Indexed Spans

Datadog APM trace metrics and the set of spans retained for search have different coverage. Native trace metrics are typically computed from instrumented traffic at the metrics layer; SDK/OTel sampling or specific ingestion paths can cause coverage differences. [Trace metrics and sampling](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/).

An APM widget querying indexed spans is subject to source retention/sampling. Span-based custom metrics rely on ingested data per their configuration. Pick the right source for throughput/error ratio, then use retained traces to drill into relevant examples. [Metrics from ingested spans](https://docs.datadoghq.com/tracing/trace_pipeline/generate_metrics/).

Not seeing a trace for a correlated log does not prove the application generated a bad ID. The trace may no longer be retained or may fall outside viewable permissions/time range. Document the limitation before modifying instrumentation.

### Do Not Turn Side-by-Side Placement into an Implicit Join

Metrics, log aggregates, and trace examples can share context without having a one-to-one relationship. If using graph editor join features, verify matching keys, uniqueness, and result cardinality. A one-to-many join can multiply rows/values and skew aggregations.

Use data preview to inspect structure and matching fields before relying on join results. You do not need to join every source into one table if synchronized widgets and context links already serve the goal. [Widget data preview and joins](https://docs.datadoghq.com/dashboards/widgets/configuration/#data-preview).

## 7. Synchronize Time and Surface Exceptions

Widgets serving the same question should share the same timeframe or explain clearly why they differ. Global Time synchronizes widgets configured to use it; a widget keeping local time may still show a different range. [Dashboard time configuration](https://docs.datadoghq.com/dashboards/widgets/configuration/#global-time-selector).

When investigating an incident, switch from "Past 1 hour" to a fixed range and record the timezone. Sending a "Past 1 hour" link for someone to open two hours later shows them different data despite identical filters.

Example lab range:

```text
Start: 2026-11-29 09:40 +07:00
End:   2026-11-29 10:10 +07:00
Scope: env:lab, service:checkout-api, journey:checkout
```

These are illustrative timestamps. With real data, use the times of the scenario under analysis and cross-check UTC/local when reading logs or events.

### Same Window Still Has Latency and Aggregation Differences

Metrics have rollups, logs/traces have ingest/index latency, and the final bucket may be incomplete. Minor discrepancies at the latest edge are not enough to conclude a source is broken.

Check event timestamps against ingest time, clock synchronization, and units. Widget labels should indicate total/rate/percentile; two graphs sharing a time axis but using different aggregations can still answer different questions.

### SLOs Keep Their Own Target Window When Needed

A 30-day SLO and a 15-minute error ratio are complementary perspectives. They do not need the same window to be in the same context. What is mandatory is that readers know the service scope, SLI type, and window in use.

A short incident can spike error ratio while the long-term SLO remains near target. Conversely, a service just recovering does not mean the long-term error budget is immediately restored.

## 8. Configure SLOs with Proper Definitions and Scope

With the lab metric-based contract:

```text
Good events = sum of lab.checkout.good within SLO scope/window
Total events = sum of lab.checkout.requests within same scope/window
Availability SLI = Good events / Total events
Illustrative target = 99.9% over 30 days
```

Metric-based SLOs use a good/total event ratio. Numerator and denominator sources and filters must align with the service definition; do not pull numerator from logs and denominator from request metrics merely because both display on a dashboard. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

At a hypothetical snapshot with 100,000 eligible responses and 40 bad responses, SLI is 99.96%. Against a 99.9% target, bad events consumed 40% of the budget corresponding to that denominator at that snapshot. This is not a fixed quota of "always 60 error requests remaining," because rolling windows and future traffic will change the numbers.

### Distinguish Three SLO-Related Filtering Methods

| Action | What to understand |
|---|---|
| Filter SLO List by tags | Selects SLO objects with matching metadata |
| Filter SLO widget telemetry when supported | Computes display scope from corresponding SLI data |
| Edit base SLO definition | Changes the actual contract/queries/monitors used by the SLO |

SLO List selects SLOs by tags; it does not rewrite their numerators/denominators. [SLO List widget](https://docs.datadoghq.com/dashboards/widgets/slo_list/).

The SLO widget currently supports tag/template filters for metric-based and Time Slice SLOs. Check the SLO type and actual available tags; do not mechanically apply metric-query filtering to monitor-based SLOs. [SLO widget filtering](https://docs.datadoghq.com/dashboards/widgets/slo/).

Additional filters on a metric-based SLO widget scope the visualization without changing the underlying SLO definition. If a dashboard zooms into a version/region, note explicitly that you are viewing a slice, especially when the original SLO measures the whole service. [Scope metric-based SLO queries](https://docs.datadoghq.com/dashboards/guide/slo_graph_query/).

For monitor-based SLOs, check the actual source monitors/groups and how their states are interpreted. Selecting a tag on a dashboard does not prove a monitor or SLO's query/evaluation changed to match that tag.

## 9. Build Drill-Down Paths That Preserve Filters and Time

A useful dashboard does not stop at signaling a spike. Viewers need to open logs/traces in the exact scope without re-typing every tag and accidentally resetting to "Past 15 minutes."

Default context links can carry filters, template variables, clicked series groups, and time context when supported by the source/widget. For timeseries, default links may focus on the clicked point's bucket; for other widgets, scope may be the whole widget window. [Context links](https://docs.datadoghq.com/dashboards/guide/context-links/).

Use default links to Logs/APM first if they meet the need. If a custom link is required, take the target URL from the UI on the same site/account and replace variable parts using the widget's variable picker.

### Example Logical Setup for a Link to Logs

```text
Target: Log Explorer of the active Datadog site
Intended query:
  {{$env}} {{$service}} journey:checkout
Start range:
  {{timestamp_start}}
End range:
  {{timestamp_end}}
```

This is a breakdown of parts to attach to the proper URL/query parameters, not a complete URL. Use a real target URL copied from the UI and verify parameter names/runtime rendering in the editor.

| Context link variable | Meaning |
|---|---|
| `{{$env}}` | Env filter already including key:value |
| `{{$env.value}}` | Env value only, when the target URL expects a raw value |
| `{{timestamp_start}}`, `{{timestamp_end}}` | Widget time bounds per context link mechanics |
| Query/group variable from picker | Group clicked by user, if the widget query has grouping |

Context link syntax differs from using `$env` directly in metric queries. Do not mix the two forms and expect the link to render properly. Datadog handles URL encoding for context links; inspect the resulting URL/query after opening to avoid losing filters or time. [Context link variables and encoding](https://docs.datadoghq.com/dashboards/guide/context-links/#context-links-variables).

If a widget groups by `version` or host, a custom link using only header variables can drop the specific clicked series. Add appropriate group context via the helper and verify the target query. Keep a separate overview link if users need to return to the whole service.

### Verify Links as Part of the Dashboard

Test links with a different environment, a specific group, and a fixed timeframe. On the target page, check expanded filters, start/end, and timezone; confirm data belongs to the expected group.

Do not treat "Log Explorer opened" as sufficient. A link opening the right page while dropping `service`, or switching from lab to all environments, can cause investigators to correlate the wrong events.

For runbooks/docs, the Notes & Links widget can present scope and links. Variables in this widget have their own syntax and limits; use the right link type instead of expecting identical behavior across all widgets. [Notes and Links widget](https://docs.datadoghq.com/dashboards/widgets/note/).

## 10. A Cross-Source Investigation Walkthrough

Hypothetical scenario: checkout error ratio rises around 10:00 in the lab environment. The dashboard has traffic, latency, logs, traces, and SLO configured as above.

### Step 1: Lock Down the Signal Scope

Pick a fixed range containing the onset and before/after context, keeping `env=lab`, `service=checkout-api`, `journey=checkout`. Check which scope widgets use and whether the latest bucket has complete data.

Compare traffic against the bad/total ratio. If bad count rises with traffic while ratio stays roughly flat, that differs from a regression driving the bad ratio sharply up. Also inspect latency distribution to see whether requests slowed before failing.

### Step 2: Identify the Divergent Group

Split by version/region/resource if metrics and sources carry those dimensions. Do not group by host in metrics and compare against logs lacking that host/tag while calling them the same group.

If a new version is concentrated in one region, investigate both factors rather than blaming the version immediately. If a group has very small volume, note the sample limitation.

### Step 3: Open Logs and Traces for the Same Window

From the error point or relevant widget, follow the context link. Read a correlated error log and open the trace if retained and permitted.

For example, suppose logs report a database connection timeout while the corresponding trace shows an elongated database span. That is stronger evidence than two charts rising together. Next inspect dependency metrics and other requests to gauge scope.

Do not treat a single random stack trace near the timestamp as the cause of all failed requests. Request-level correlation and recurring patterns across multiple valid examples strengthen hypotheses.

### Step 4: Place Within SLO and System Changes

Read the SLO for its stated window and inspect the error budget. An SLO still meeting target does not mean a short spike needs no attention; it only describes that contract/window.

Cross-check deployments/events to see what changed near onset. Temporal correlation is a reason to investigate, not enough to call a deploy the root cause. Record what needs verification, such as whether only the new version is affected or old versions show the same error.

### Step 5: Record What Is Known and Unclear

A good note takes the form:

```text
Observed: bad/total ratio increased within locked scope.
Evidence: metric queries, logs with request context, related dependency traces.
Scope: groups with matching data in the fixed range.
Hypothesis: dependency timeout or release-related change.
Unconfirmed: impact outside checked groups and root cause.
Next step: verify dependency/config and validate per lab workflow.
```

Do not let a dashboard turn a hypothesis into a conclusion merely because widgets sit next to one another.

## 11. Move Context into a Notebook

Dashboards suit continuous observation and navigation. Notebooks suit storing questions, queries, evidence, timelines, and findings of an investigation.

You can save a graph to a Notebook from a widget, then add explanatory prose. Recheck scope and time of the graph after moving it; do not assume all filters transferred into shared controls. [Widget sharing and Notebook export](https://docs.datadoghq.com/dashboards/widgets/configuration/).

Suggested Notebook outline:

```text
1. Question and impact to check
2. Scope: service/env/journey/groups and timeframe/timezone
3. Metrics: queries, units, aggregations, and notes
4. Logs/traces: correlated examples, links, and retained data limits
5. SLO: definition, window, and status/budget in selected scope
6. Deploys/events and hypotheses
7. Supporting/refuting evidence
8. Actions, owner, and open items
```

Notebooks have global time while graphs can keep local time. Analysis cells also have template-variable support limits; review each graph/cell when shared context is required. [Notebook time controls](https://docs.datadoghq.com/notebooks/), [Analysis time and publishing behavior](https://docs.datadoghq.com/notebooks/advanced_analysis/).

### Save Fixed Timeframes for Evidence

Use a fixed range when others need to inspect the exact same event later. Save queries/filters and timezone in text so readers understand even when graphs can no longer query raw data.

Notebooks support snapshots for graphs with fixed time ranges. Snapshots preserve the view without retaining all underlying raw logs/traces for re-querying; editing graphs can update snapshots per Notebook behavior. Do not substitute images for documented correlation evidence. [Notebook graph snapshots](https://docs.datadoghq.com/notebooks/#graph-snapshots).

If data has passed retention or readers lack permissions, note it explicitly. A Notebook with nice graphs whose log/trace links no longer work needs written evidence descriptions and corresponding limitations.

## 12. Check Common Context Drift Points

| Symptom | Check |
|---|---|
| Changed env but one widget did not update | Is the variable actually in that widget's query? |
| More error logs than failed requests | Multiple logs per request, retries, or different indexed scope? |
| Trace count smaller than throughput metric | Instrumentation, sampling, retention, and span vs. request units? |
| Latency differs across two widgets | Average vs. p95, units, population, rollup, and time range? |
| SLO still healthy during short error spike | Long-term window, target, and good/total definitions? |
| SLO List changed but status ignores filter | Filtering SLO metadata or telemetry query of supported SLO types? |
| Link opens right page with weird data | Target query, group, start/end, timezone, and site/account? |
| Notebook differs from dashboard | Different graph time/filters, or variables not carried over as expected? |
| Empty widget or others cannot view it | Data in scope, tags/schema, permissions, and retention? |

When fixing issues, keep a fixed-scope/time example for comparison. Do not strip filters or bulk-fill zeros just to make every widget show numbers; that can destroy the dashboard's investigative value.

## 13. Exercise: Build a Dashboard with an Investigation Path

Use a lab service with data you are permitted to view. Metric names in this lesson apply only if the lab created that exact contract; if using real APM metrics, pick real operations and tags and update definitions accordingly.

### A. Write the Contract and Pick Sources

Record service/env/journey, eligible events, good/bad, and latency unit/type. Identify metrics for ratios/throughput, logs for details, APM for sample requests, and a matching real SLO.

If a source lacks tags/correlation, note the gap and address it at the source first or limit dashboard scope. Do not add fake widgets or mock numbers to an operational dashboard to mask missing data.

### B. Build a Minimal Layout

Add traffic, error ratio, latency, logs, APM, and SLO widgets. Document owner, units, aggregations, SLO window, and contract via Notes & Links. Configure env/service variables; add version/region only if meaningful on the target widgets.

Pick one window with traffic and one window/environment with little or no traffic to observe empty-data behavior. Distinguish zero traffic from unsubmitted/unretained data.

### C. Verify Filters and Time

Change each variable and inspect expanded queries. Check the SLO too: is the widget filtering telemetry or just selecting objects, does it match the contract's service/env, and what window is presented?

Set a fixed range and compare all local/global time settings. Note intentional exceptions, such as a 30-day SLO sitting next to a 30-minute graph.

### D. Test the Path to Logs and Traces

Select a lab request with a known error or latency. From the dashboard, follow links to logs/traces, inspect target context, and test log-to-trace correlation if supported.

There is no need to cause errors in production. If the lab has no arranged error requests, use a successful example to verify link paths and record that failure paths remain unverified.

### E. Save an Investigation Notebook

Transfer necessary graphs to a Notebook, preserve the fixed range, and add a narrative: observations, queries, evidence, hypotheses, and limitations. Reopen under the permissions of the group that will use it to verify handoff.

Your final exercise record should contain:

```text
Dashboard/Notebook and owner:
Standard scope and schema mapping:
Variables and verified widgets:
Time ranges, timezone, and exceptions:
Metrics contract, units, numerator/denominator:
Logs/traces coverage and correlation:
SLO type, definition/window, and visualization scope:
Tested context links:
Fixed-range evidence:
Missing data/permissions/retention notes:
```

The exercise succeeds when the learner picks a scope, understands the metrics/SLO numbers, and navigates to related logs/traces without losing filters or time. When context is preserved this clearly, dashboards and Notebooks turn high-level symptoms into evidence-backed, handoff-ready investigations.
