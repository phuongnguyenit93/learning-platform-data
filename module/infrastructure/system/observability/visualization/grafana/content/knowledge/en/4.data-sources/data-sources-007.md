# Using the Mixed Data Source When One Panel Needs Multiple Backends

An operational chart sometimes needs to place **two signals coming from two different storage backends** side by side. For example, an on-call engineer wants to view on the **same time axis** whether HTTP 5xx counts recorded in **Prometheus** rise simultaneously with error log lines from **Loki**. In Grafana, **Mixed** is a special data source option designed for **one panel containing multiple queries, each using a separate backend**.

This lesson belongs to the **Data Sources** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal correlation, permissions, and provisioning to investigate system incidents. This lesson focuses on using **Mixed** in the right scenarios, from choosing the data source to interpreting two series from different sources.

> **Core takeaway:** Mixed is a **way to configure queries within a panel**, not a new storage backend, and it **does not automatically join, align, transform, or correlate** data. Each query still executes on its chosen source; the panel determines how the results are rendered.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what **Mixed** is and distinguish Mixed from multiple panels on a dashboard or links from metrics to logs/traces.
2. Identify when **two queries from two backends** can be displayed usefully inside the same panel.
3. Build a **Time series panel** containing a **PromQL** query from Prometheus and a **LogQL metric** query from Loki.
4. Check labels, units, time ranges, granularity, missing data, and the limitations of comparing two series.
5. Know when **transformations** are needed, when to switch to **Explore**, and when to use **data links/correlations** to Tempo instead of forcing traces into a time series.
6. Troubleshoot common configuration errors and save a Mixed panel so it reopens intact.

## 2. What Problem Does Mixed Solve?

### 2.1. One Panel, Multiple Queries, Multiple Data Sources

Grafana normally lets one panel hold multiple queries A, B, C... If the panel uses a standard data source, all queries in the panel go to that same source. When **Mixed** is selected, each query row can select its own data source, such as:

- **Query A → Prometheus**: HTTP 5xx requests/second.
- **Query B → Loki**: ERROR log lines/second.
- **Panel → Time series**: displays both series along a shared time axis to observe trends.

~~~mermaid
flowchart LR
    U["User opens Mixed panel"] --> P["Grafana: panel / query editor"]
    P --> A["Query A: PromQL"]
    P --> B["Query B: LogQL metric"]
    A --> M["Prometheus<br/>metrics"]
    B --> L["Loki<br/>logs"]
    M --> RA["Time series: HTTP 5xx/s"]
    L --> RB["Time series: ERROR log lines/s"]
    RA --> V["Time series panel<br/>compare two trends"]
    RB --> V
~~~

Both queries are configured and executed independently according to their backend's capabilities. Grafana displays the results in the same panel if the **returned data types** are compatible with the visualization. Sharing a panel **does not move data from Prometheus into Loki, or vice versa**.

### 2.2. Distinguishing Seemingly Similar Solutions

| Practical need | Suitable approach | Why |
|---|---|---|
| Plot 5xx/s from Prometheus and ERROR logs/s from Loki on the **same chart** | **Mixed**, two metric queries, Time series | Each query selects its own backend; both return numeric time series |
| Place a metrics chart next to a logs list | **Two panels**, each with its own data source | Two visualizations suited to two different data types |
| Open logs at the moment a metric spikes | **Data link / Explore**, optionally with correlations | Detailed investigation preserving time and service context |
| Jump from a log containing a trace ID to a Tempo trace | **Derived field / correlation / data link** as configured | Traces are span structures requiring a dedicated trace view |
| Analyze relationships between two sources with matching keys and granularity | **Mixed + appropriate transformation**, verify joins | Mixed only supplies data; the join logic must be defined explicitly |
| Combine multiple labels/metrics **within the same Prometheus** | Multiple PromQL queries on **Prometheus** | Mixed is unnecessary when all queries use the same backend |
| Large-scale queries or frequent cross-system aggregations | Pre-processing or an appropriate analytics system | In-panel joins have performance and semantic limits |

**Quick selection rule:** Ask, "**Does a viewer need to compare these series on the same axis and in the same context?**" If yes and each series comes from a different backend, Mixed is a good option. If results are text logs and waterfall traces, presenting them in separate panels or Explore is usually clearer.

## 3. Prerequisites and Assumed Data

To practice, you need:

1. A Grafana account with permission to create and save dashboards/panels in the assigned folder.
2. A **Prometheus** data source actively returning metrics.
3. A **Loki** data source actively returning logs.
4. Data in both sources covering the **same time range** under analysis, ideally for the same service or environment.
5. Access permissions for the corresponding data sources. Dashboard edit permission does not automatically guarantee query access to every data source in every Grafana setup.

### 3.1. Metric and Log Assumptions

Examples in this lesson use a hypothetical **checkout** service and two formats:

**Prometheus** has a counter:

~~~text
http_requests_total{service="checkout",status="200"}
http_requests_total{service="checkout",status="500"}
~~~

These lines only illustrate metric names and labels. Real counters might use **http_server_requests_total**, **http_requests_received_total**, **status_code** instead of **status**, or carry extra labels like **env**, **cluster**, **route**.

**Loki** has a log stream labeled **service="checkout"**, with JSON content:

~~~json
{"level":"error","message":"inventory timeout","trace_id":"sample-trace-id"}
~~~

Assume Loki stores this record at the event timestamp and the LogQL **json** parser extracts the **level** field. Actual field names, casing, and labels may differ. Do not put per-request **trace_id** values into high-cardinality stream labels; keep them in the log payload for trace linking.

**Important note:** One HTTP 5xx request can generate multiple ERROR log lines, another 5xx request might emit no log line at all, and an ERROR log line can occur without causing a 5xx response. Therefore, both lines on the chart may trend upward together while **not representing two ways of counting the exact same entity**.

### 3.2. Verify Each Backend Before Choosing Mixed

In Grafana **Explore**, check each source separately:

- **Prometheus:** test **up** or a metric known to exist, then check **http_requests_total** and the exact labels for the service.
- **Loki:** use a stream selector with real labels, such as **{service="checkout"}**, and inspect sample logs to verify JSON structure and the **level** field.
- **Time picker:** set the same time window, e.g., **Last 1 hour**, and confirm both sources have samples in that window.

If a source has no data or actual metric/label names differ from assumptions, **adjust to the actual data** before continuing. Mixed cannot synthesize missing data.

## 4. Hands-On Example: Placing HTTP 5xx Next to ERROR Logs

### 4.1. Questions to Answer

When checkout reports errors, we want to see:

- When did HTTP 5xx errors start increasing?
- Did ERROR log line counts rise at the same time?
- Do the two signals differ in bursts, lag, or miss one side?

We share a **Time series** panel to spot **timing and trends**. To explain individual failures accurately, you still need to open logs, traces, or query by request ID/trace ID.

### 4.2. Query A — Prometheus: HTTP 5xx Rate

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
~~~

**Meaning:** Computes the average per-second rate of increase of the HTTP 5xx counter over a 5-minute window, then sums matching series. The result is **5xx requests/second**.

- The **rate** function suits monotonically increasing **counters** and handles counter resets.
- **status=~"5.."** matches three-digit status codes starting with 5, assuming the label stores strings like **500**, **503**.
- **sum** aggregates across instances/routes/regions within the filter scope. If errors affect only a small subset, build a breakdown query by label separately.

If this metric does not exist yet, you can test any **known valid** Prometheus query to practice selecting backends; however, **comparing error rates** requires an error metric with compatible units.

### 4.3. Query B — Loki: ERROR Log Line Rate

~~~logql
sum(
  rate(
    {service="checkout"}
      | json
      | level="error"
    [5m]
  )
)
~~~

**Meaning:** Selects checkout log streams, parses JSON, keeps logs where **level** equals **error**, computes the **matching log lines/second** rate over 5 minutes, and sums them.

- This is a **LogQL metric query** returning **numeric time series** for a Time series chart, unlike a log query returning individual log lines.
- If logs record **ERROR** instead of **error**, the filter above may match nothing. Adjust the expression to match the real format.
- If logs are not JSON, choose an appropriate parser/filter; for example, for plain-text messages containing **ERROR**, you can use:

~~~logql
sum(
  rate({service="checkout"} |= "ERROR" [5m])
)
~~~

Substring filters and JSON field filters may count different sets of events. Choose one filtering approach consistently based on your system's logging conventions.

### 4.4. What Will the Two Series Represent?

| Query | Source | Result | Original unit | Suggested legend |
|---|---|---|---|---|
| **A** | Prometheus | HTTP 5xx/second over 5m window | request/s | **HTTP 5xx/s** |
| **B** | Loki | ERROR log lines/second over 5m window | log line/s | **ERROR log lines/s** |

Both quantities are **events/second** and can share a neutral axis label like **events/s** if the goal is comparing trends. However, **never** write a legend that misleads readers into thinking log lines/s equals request errors/s. Do not divide one series by the other to compute a "request error ratio", because their denominators and semantics are incompatible.

### 4.5. Notes on Timing and Granularity

Both queries use a **[5m]** window as a common basis for comparison. That does **not** mean they share the same sampling cadence:

- Prometheus depends on scrape intervals and metric write schedules.
- Loki depends on when logs are emitted/pushed, ingestion lag, and how logs are timestamped.
- Grafana issues queries over the time range and resolution determined by panel width, Min interval, and per-source limits.
- One line may start late, miss data points, or update more slowly than the other.

If you replace the Prometheus window with **[$__rate_interval]**, remember Grafana supports that macro for Prometheus queries; do not assume it works verbatim in LogQL. When comparing, document each query's measurement window and actual resolution.

## 5. Steps to Configure Mixed in the Grafana UI

Button labels and menu locations vary by Grafana version; locate actions **by function** if your lab UI uses different names.

### Step 1 — Create or Open the Panel to Combine

1. Open Grafana, go to **Dashboards**, and select an editable practice dashboard or create a new one.
2. Select **Add visualization / Add panel**, or edit an existing panel.
3. Choose the **Time series** visualization to plot numeric series over time.
4. Name the panel, e.g., **Checkout: HTTP 5xx and ERROR logs**.

If an existing panel already has a query you want to preserve, note its data source and query content before switching to Mixed.

### Step 2 — Select the Mixed Data Source

1. In the panel editor, locate the **Data source** selector.
2. Choose the special **Mixed** option (sometimes shown as **-- Mixed --** or under built-in data sources).
3. Once selected, each query row can configure its **own data source**.
4. Confirm Query A now has a data source selector; if the UI requires adding a query first, use **Add query**.

**Common mistake:** Leaving Prometheus selected at the panel level and adding Query B **will not let you pick Loki**. Confirm the panel is in **Mixed** mode and each query row selects its respective backend.

### Step 3 — Configure Query A with Prometheus

1. On **Query A**, select the **Prometheus** data source.
2. Switch to **Code** mode if you want to enter PromQL directly.
3. Paste the query from section 4.2 and run query/refresh preview.
4. Verify the result is a numeric time series with no syntax errors.
5. Set the series/legend name to **HTTP 5xx/s** if the UI supports per-query legends; otherwise, use a display name override or appropriate field name.

In an environment without the sample metric, adjust metric/label names immediately in Query A. Expanding the time range will not help if the metric does not exist.

### Step 4 — Add Query B with Loki

1. Select **Add query** to add **Query B**.
2. On **Query B**, select the **Loki** data source.
3. Switch to LogQL input mode (Code if available) and paste the query from section 4.3.
4. Ensure the query/editor mode is set to **metric / time series** if your UI version distinguishes log queries from metric queries.
5. Run the query and name the series **ERROR log lines/s**.

If Query B returns **plain log lines** instead of **numeric values over time**, convert it into a LogQL metric query using **rate** or **count_over_time** and re-run.

### Step 5 — Inspect the Chart and Standardize Presentation

In the preview, both series A and B should appear when both have data. Check:

| Panel property | Suggested setting | Reason |
|---|---|---|
| Visualization | **Time series** | Compare trends along a time axis |
| Panel title | **Checkout: HTTP 5xx and ERROR logs** | Clearly names both signal types |
| Time range | **Last 1 hour** or covering the incident | Shared time context |
| Query A legend | **HTTP 5xx/s** | Avoids confusion with log line counts |
| Query B legend | **ERROR log lines/s** | Reflects exact unit |
| Unit | **events/s** if appropriate, or a neutral shared unit | Both are rates of different event types |
| Axis | Use matching axes, optionally left/right Y-axes if scales differ by orders of magnitude | Prevents smaller line from being flattened near 0 |
| Missing data | Show gaps/No data clearly rather than converting to 0 | Prevents misleading interpretation |
| Legend | Display at least both series names | Readers see which line belongs to which backend |

If magnitudes differ dramatically, you can use **dual Y-axes** clearly labeled or split into two panels. Dual axes improve readability, yet can make two curves look "correlated" due to independent scaling; never use them as causal proof.

### Step 6 — Apply, Save, and Reopen

1. Click **Apply** (or equivalent) to commit panel edits to the dashboard.
2. Click **Save dashboard** and confirm saving into a valid folder.
3. Navigate away from the dashboard, then reopen it from **Dashboards** or its saved URL.
4. Reload the browser page.
5. Open the panel editor and verify **Query A still points to Prometheus, Query B still points to Loki, and expressions and titles remain intact**.

**Apply** only commits panel edits into the current dashboard session; **Save dashboard** actually persists the dashboard config. Whenever queries, legends, transformations, or data sources change, save again.

## 6. Reading a Mixed Chart Correctly

Suppose the dashboard returns these illustrative values (not real production data):

| Timestamp | Query A: 5xx/s | Query B: ERROR log lines/s | Initial hypothesis |
|---|---:|---:|---|
| 10:00 | 0.02 | 0.01 | Few errors recorded |
| 10:10 | 0.30 | 1.20 | Both signals rise together |
| 10:20 | 0.25 | 0.05 | HTTP errors remain high, ERROR logs drop |
| 10:30 | 0.02 | 0.02 | Both near baseline |

From this you can state: "At one point both 5xx and ERROR logs spiked; afterward the two curves diverged." It is **not enough** to state "each failed request emits four log lines" or "Loki dropped logs" without checking instrumentation, retries, log levels, ingestion timing, and filter labels.

### 6.1. If Both Lines Rise Together

Check deployment markers, traffic volume, dependencies, and specific logs. Coincident timing is a clue to investigate further, **not proof that ERROR logs caused HTTP 5xx**.

### 6.2. If Only 5xx Rises

Possibilities to check: the application does not log those error paths, logs are filtered at a different level, errors originate at the gateway, Loki ingestion is lagging, or the Loki query labels do not match.

### 6.3. If Only ERROR Logs Rise

Possibilities: the application catches errors so requests still return 2xx, background jobs are failing, one request emits many logs, or the query includes unrelated streams. Open **Explore → Loki** to read the log content.

### 6.4. If One Line Shows No Data

Do not jump to "no errors". **No data** can mean no series in the time window, expired retention, wrong filters, query error, or missing permissions. Test the underlying query independently and compare time ranges.

## 7. Mixed and Transformations: What Works and What Are the Limits?

**Mixed brings queries from multiple backends into one panel.** After queries return data, Grafana **transformations** operate on the received data frames. These are two distinct concepts.

### 7.1. When Transformations Are Not Needed

When Query A and B return numeric time series, **Time series** usually plots both directly. Do not force results into a table or join just to place two curves on the same time axis.

Use legends or field overrides to distinguish series names before considering transformations.

### 7.2. When Transformations Help

| Need | Transformation/setting to consider | What to verify |
|---|---|---|
| Rename displayed fields/queries in a Table | **Organize fields**, **Rename**, or display name override | Names do not obscure units |
| Keep only needed fields | **Filter fields by name** | Do not accidentally hide a query needed for comparison |
| Compute from compatible numeric fields | **Add field from calculation** | Compatible units and granularity |
| Combine multiple query outputs into one table | **Join by field**, **Merge** when frame shapes match | Join key, timestamps, and missing rows |
| Reshape data for visualization | Transformation matching each frame | Target visualization understands output shape |

Exact transformation names and data frame handling may differ across Grafana versions/plugins.

### 7.3. Why Time-Based Joins Require Caution

Suppose Prometheus returns samples at **10:00:00, 10:00:15, 10:00:30**, while Loki returns samples at **10:00:05, 10:00:20, 10:00:35**. A join requiring **exact timestamp equality** can produce many empty cells even when both series have data.

Even with identical timestamps, the two series differ semantically:

- Prometheus counts HTTP 5xx requests, potentially with many labels.
- Loki counts ERROR log lines, also potentially with many labels.
- One log line does not map one-to-one to one failed request.

For rigorous statistical comparison, define **time alignment**, label grouping, event definitions, and data limits clearly. Transformations operating on panel results **do not create relational keys or establish causality**.

### 7.4. Do Not Use Mixed to Replace a Cross-Source Analytics System

Calculations over large multi-series volumes typically require normalization in a pipeline or analytics engine built for that purpose. Panel transformations incur processing overhead, depend only on returned query data, and do not necessarily support complex joins.

## 8. Should Tempo Be Added to a Mixed Panel?

Grafana and Tempo can query traces via **TraceQL** in Explore or integrated views. However, **a request's trace** consists of spans, parent–child relationships, and per-span durations; that structure **does not automatically become a numeric time series** to plot alongside Prometheus/Loki in a Time series panel.

Distinguish three needs:

1. **Inspect a specific trace**: open the Tempo trace view from Explore, a data link, an exemplar, or a **trace_id** field in logs.
2. **View aggregated metrics derived from traces**: when your Tempo deployment and version support generating/querying **trace-derived metrics** or TraceQL metrics, consider plotting suitable numeric outputs; verify feature availability and actual return types.
3. **Explore metrics → logs → traces relationships**: design **cross-signal links** sharing service, time range, and trace IDs rather than forcing incompatible data types into one chart.

~~~mermaid
flowchart TD
    A["Mixed panel<br/>5xx/s + ERROR logs/s"] --> B{"Need to know which requests failed?"}
    B -- "No" --> C["Continue monitoring trends"]
    B -- "Yes" --> D["Explore Loki<br/>filter service, time range"]
    D --> E{"Log has trace_id?"}
    E -- "Yes" --> F["Open Tempo trace<br/>inspect spans"]
    E -- "No" --> G["Check log context<br/>or trace sampling"]
    F --> H["Cross-check dependencies / durations"]
    G --> H
~~~

**Summary here:** Mixed works when queries return data **compatible with the visualization**. Using Grafana for all sources does not mean every source returns the same schema.

## 9. Variables, Time Windows, and Performance

### 9.1. Using One Variable Across Multiple Backends

Suppose both Prometheus and Loki have a **service** label with matching values. Create a dashboard variable **service** and use:

**Prometheus:**

~~~promql
sum(
  rate(http_requests_total{
    service=~"$service",
    status=~"5.."
  }[5m])
)
~~~

**Loki:**

~~~logql
sum(
  rate({service=~"$service"} | json | level="error" [5m])
)
~~~

When a variable supports Multi-value or All, the regex matcher **=~** usually fits how Grafana interpolates selection lists in both query languages. Test against real data and verify variable escaping/interpolation. If Prometheus and Loki use different label names (e.g., **app** vs. **service_name**), map each query properly; Mixed **does not normalize labels automatically**.

A variable populated from Prometheus **does not guarantee** every value exists in Loki; having data in only one source is completely normal.

### 9.2. Choosing the Right Window

- **Last 15 minutes** suits near-real-time triage, though slow-ingesting sources may lag.
- **Last 1 hour** reveals trends across a brief incident.
- A fixed window **from before to after the incident** supports before/after evaluation.
- The rate window **[5m]** is the rate calculation interval, not the dashboard's overall time range.

Document both the time range and rate window when others rely on the chart for decisions.

### 9.3. Controlling Query Cost

- Fetch only labels needed for the investigation; use specific Loki stream filters like **service, env, namespace** when available.
- Avoid broad regexes or **Include All** in high-volume log environments.
- Aggregate metrics early when only totals are needed; keep separate breakdown panels when isolating faults.
- Check intervals, time ranges, and query counts before duplicating panels.
- If one query is slow, a Mixed panel can load unevenly; open each query in Explore/Query inspector to pinpoint the slow source.
- Keep query permissions scoped per environment; a Mixed panel cannot bypass source access control.

## 10. Verification and Troubleshooting

### 10.1. Per-Query Diagnostic Checklist

When a panel does not display as expected:

1. Open the **panel editor** and confirm **Mixed** is still selected.
2. Confirm **Query A → Prometheus** and **Query B → Loki**; do not rely solely on query names.
3. Run Query A alone in **Explore Prometheus**.
4. Run Query B alone in **Explore Loki**, starting with the stream selector to verify logs exist and the parser matches.
5. Check both in the same time range and filters.
6. Inspect **Query inspector** or panel error messages to distinguish network errors, syntax errors, and No data.
7. Verify the visualization is **Time series**, the Loki query returns **numeric series**, and no transformation/override hides fields.
8. Fix, **Apply**, **Save dashboard**, then reload the page to verify persistence.

### 10.2. Common Errors Table

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cannot find **Mixed** | Confusing dashboard settings with panel editor, or UI/version differences | Look in the **Data source** selector inside the panel editor |
| Only Prometheus available; cannot pick Loki in Query B | Panel is not in Mixed mode | Select **Mixed**, then choose each query's data source |
| Query A errors | Nonexistent metric/label, invalid PromQL, missing permission | Test in Explore Prometheus and check actual names |
| Query B shows No data | Missing Loki stream, JSON parser mismatch, different level value | Try `{service="checkout"}`, inspect sample logs, fix filter |
| Query B returns text logs instead of numeric line | Using log query instead of LogQL metric query | Use **rate** or **count_over_time** with an appropriate range |
| Both lines rise together yet values differ vastly | Log lines and HTTP 5xx requests are different event types | Label legends/units clearly and read trends, not equal values |
| One line disappears after applying a transformation | Field filter, join lacking common key, or mismatched data types | Temporarily disable transformation and inspect raw frames per query |
| Missing points or time shift between lines | Different intervals, ingestion lag, missing data, clock skew | Check timestamps, rate windows, time range, and ingestion health |
| Loki query too slow | Overly broad stream filter, wide time range, too many series | Narrow labels/time range; tune query and interval |
| Mixed disappears after reopening dashboard | Edits not saved or saved to wrong dashboard | Save after Apply; reopen exact URL/folder and check both sources |
| Only the author sees one line | Differing data source or folder permissions | Verify viewer permissions on both Prometheus and Loki |
| Panel returns data yet is hard to interpret | Missing legends, unclear axes, or ambiguous units | Update title, legends, units, and source notes |

### 10.3. Distinguishing No Data, 0, and Query Error

- **0**: the source returned a series with value 0; zero matching events occurred in the measurement window or the value returned to 0.
- **No data**: the query returned no valid series in the selected context; insufficient basis to claim there are no errors.
- **Query error**: the query failed (syntax, permissions, connection, timeout...), which must be fixed before interpreting numbers.
- **Partial success**: one query returns data while the other errors/returns No data; do not let the visible line mislead viewers into thinking both sources are healthy.

## 11. Operational Scenario: Asynchronous Logs and Metrics

A hypothetical incident starts at **14:05**, right when the checkout app deploys a new version:

| Time window | Prometheus HTTP 5xx/s | Loki ERROR log lines/s | Investigation question |
|---|---:|---:|---|
| 13:50–14:00 | Near 0 | Near 0 | What was the pre-deploy baseline? |
| 14:05–14:10 | Clear spike | Near 0 | Were logs misfiltered, dropped, or failing upstream of the app? |
| 14:10–14:20 | Remains high | Rises sharply | Is there ingestion lag or another change? |
| 14:20–14:30 | Drops | Still elevated | Prolonged retry logs, backlog, or different measurement windows? |

An engineer can step through:

1. **Verify data:** Does Query A truly count only checkout 5xx? Does Query B filter the right service, environment, and level?
2. **Check timing:** Do both series use the same 5-minute rolling window? Does Loki have ingestion lag or non-standard timestamps?
3. **Inspect specific logs:** Search ERROR logs across 14:05–14:20 and check request_id/trace_id if present.
4. **Cross-check traces:** Open Tempo with relevant trace_ids to locate slow/failing spans and check downstream dependencies.
5. **Test hypotheses:** Compare against deployments, logging rules, and request recording; narrow by route/region if needed.
6. **Verify recovery:** After remediation, track both metrics and logs alongside user-facing behavior.

**Never conclude** "rising logs caused 5xx" merely because two curves move close together. Causal conclusions require evidence from request data, traces, code, or controlled tests.

## 12. Reinforcement Exercises

### Exercise A — Create a Minimal Mixed Panel

**Requirements:** On an editable practice dashboard, create **one Time series panel** with:

- Panel-level data source: **Mixed**.
- Query A: **Prometheus**, PromQL measuring 5xx/s.
- Query B: **Loki**, LogQL metric measuring ERROR log lines/s.
- Two clear legends; shared time range; rate window documented in description or notes.
- Panel is **Applied, Saved, and Reopened** with both queries still bound to their two backends.

**Pass Criteria:** Reopening the panel editor shows Query A and B still pointing to the right data sources, valid syntax, and rendering matching the configured sources. If the environment has no error traffic, both curves may stay near 0; distinguish that from No data.

### Exercise B — Changing Filters

If the system has multiple services, test a **service** variable and verify selections apply to **both backends**. Document cases where the two backends use different label names or one source lacks data. Never alter real system labels/metrics just to fit a lab exercise.

### Exercise C — Deciding Whether to Use Mixed

Choose an implementation approach for each situation:

1. Compare request rate from Prometheus with error log rate from Loki in one chart.
2. Show a Loki text log table beside a Prometheus CPU chart.
3. Click from a log with `trace_id` to Tempo to read the request waterfall.
4. Plot p95 latency and error rate both available in the same Prometheus.

**Hints:** (1) Mixed; (2) two panels; (3) data link/correlation to trace view; (4) multiple queries on the same Prometheus source, Mixed not needed.

## 13. Self-Check Questions

**Question 1.** Is Mixed a new data source that stores copies of Prometheus and Loki data?

**Question 2.** Why can a Loki query returning plain log lines usually not be plotted directly as a numeric line in Time series?

**Question 3.** Both HTTP 5xx/s and ERROR log lines/s rise starting at 14:00. Can you compute the exact failed-request ratio by dividing one by the other?

**Question 4.** One query returns data while the other says No data. What factors should you check at minimum?

**Question 5.** When investigating individual Tempo traces, should you force raw traces into the same Mixed Time series panel?

### Suggested Answers

1. **No.** Mixed only lets **each query in a panel choose a separate data source**.
2. Because Time series expects **numeric time series**; use a LogQL metric query such as **rate** to turn log events into a rate over time.
3. **No.** One 5xx request is not identical to one ERROR line; the two event sets differ in multiplicity and filter criteria.
4. Check each query's actual data source, syntax, filter labels, time range, retention, ingestion, access permissions, and Query inspector.
5. **Not necessarily.** Usually open Tempo trace view or Explore from logs/metrics via trace ID; only plot directly when the backend returns numeric results suited to the visualization.

## 14. Pre-Handover Checklist for a Mixed Dashboard

- [ ] I identified why **two series belong in the same panel**.
- [ ] I selected **Mixed** and configured a **separate data source per query**.
- [ ] Both Prometheus and Loki queries run independently in Explore.
- [ ] Both queries return data compatible with **Time series**, including the LogQL metric query.
- [ ] I configured legends distinguishing **HTTP 5xx/s** from **ERROR log lines/s**.
- [ ] I verified time range, rate window, timestamps, and units are meaningful together.
- [ ] I understand Mixed **does not auto-join** and does not prove causation.
- [ ] I distinguish **No data**, **0**, and query errors.
- [ ] I avoided forcing text logs or trace waterfalls into incompatible visualizations.
- [ ] I saved the dashboard, reopened it, and verified Query A/B kept their backends.
- [ ] Intended dashboard users have access permissions to **both sources**.
- [ ] For deeper investigation, I provided context-preserving navigation from metrics to logs and traces.

## 15. Key Takeaways

**Mixed** is best suited when **one panel must run multiple queries across different backends** returning **data types that visualize cleanly together**, such as numeric series from **Prometheus** and LogQL metric series from **Loki**. Select Mixed, assign a data source to each query, test syntax/results independently, align time windows and units, and save the panel in the dashboard.

Placing two curves on one chart helps **spot coincident or diverging trends**, yet does not perform data joins or establish root cause. When the question shifts to **specific logs or a specific Tempo trace**, use Explore and cross-signal links; when complex joins are required, verify keys, granularity, and processing capabilities at the appropriate data layer.
