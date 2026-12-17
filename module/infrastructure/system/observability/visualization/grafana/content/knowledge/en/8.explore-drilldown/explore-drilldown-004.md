# Using Query History and Preserving Investigation Context

## 1. During incident investigation, even a valid query can mislead

Suppose at 14:10 an on-call operator sees the HTTP 5xx error rate for the `checkout` service spike. They open **Explore** in Grafana, try a PromQL query, switch to Loki to inspect timeouts, and follow a `trace_id` into Tempo. An hour later, a colleague takes over and wants to reproduce what was just checked.

If the first responder only messages “I saw errors in Grafana,” the colleague does not know:

- **Which data source** was queried: Prometheus production or staging, Loki on which cluster, which Tempo instance?
- **The actual time window** of the incident: 14:00–14:20, or “last 20 minutes” evaluated when reading the message?
- **What labels and filters** were applied: `service=checkout`, `environment=prod`, `route=/checkout`, or all routes?
- **Which query revision** produced the result: after adding the `timeout` filter, or before it?
- **Which trace** was involved: which log line and trace ID, and are they still accessible within retention?
- **Which observation is evidence**, and which part is still a hypothesis to test?

**Query history** in Grafana Explore helps you revisit queries you previously ran. However, query history is only **one piece** of investigation context. For an investigation to be reproducible, you must document the source, time range, query conditions, results, signal links, and next decisions.

This lesson sits in the **Explore and Drilldown** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module uses Grafana to design dashboards that query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources—combining Explore, panels, variables, transformations, signal correlations, permissions, and provisioning in incident analysis workflows.

After this lesson, learners can use query history to resume an investigation, re-run a query under the right time range and source, pivot from metrics to logs/traces without losing context, share evidence safely, and distinguish query storage/recovery mechanisms in Grafana.

> **Principle:** Query, time range, data source, and filter scope together form **investigation context**. Copying the query string alone is rarely enough for someone else to obtain equivalent results.

## 2. What do Query history, Explore, and Drilldown serve?

**Explore** is an interactive workspace to test, refine, and execute queries while forming questions. Dashboards provide pre-designed views for recurring monitoring; Explore fits when narrowing a hypothesis: from an elevated error rate down to the relevant service, route, logs, and traces.

**Query history** lets you review previously executed queries in Explore, when supported and enabled in your Grafana environment. The UI may let you view past queries, load them back into the editor, search/filter, or star important queries. **Exact item names, locations, storage behavior, and actions depend on Grafana version, configuration, and permissions.**

**Drilldown** describes moving from an overview toward a narrower target. Depending on version and plugins, users may use data links, dashboard links, Explore, Metrics/Logs/Traces Drilldown experiences, or dedicated views. The destination must always retain enough context to continue the investigation.

| Mechanism | When to use | Context typically needed |
|---|---|---|
| **Dashboard** | Tracking SLIs/SLOs and spotting anomalies | Dashboard UID, time range, variables, panel |
| **Explore query editor** | Testing hypotheses or quickly changing filters | Data source, query, time range, query options |
| **Query history** | Reopening a previously executed query | Query and whatever metadata your version saves; always re-verify time range |
| **Data link / dashboard link** | Pivoting from a chart to a detailed view | Entity labels, time range, selected fields |
| **Loki logs** | Inspecting specific events | Timestamp, stream labels, message, `trace_id` if present |
| **Tempo trace** | Inspecting a single request's path | Trace ID, spans, service attributes, durations |
| **Incident note / runbook** | Handover, audit, and reproduction | Query, source, absolute timestamps, results, hypotheses |

### 2.1. Query history differs from dashboard version history

Three types of “history” are frequently confused:

- **Query history:** records queries executed in Explore according to system capabilities.
- **Dashboard version history:** tracks saved dashboard revisions and configuration changes when supported/enabled.
- **Browser history:** logs visited URLs; it may omit full Explore state, queries, or permissions, and is not an operational evidence log.

A query appearing in Query history **does not prove a dashboard was saved**, nor does it guarantee the query will keep working in the future. Metrics may be renamed, older data may expire past retention, or permissions and data sources may change.

### 2.2. What does preserving context look like?

A colleague who was not on the shift should still be able to answer:

1. When did the first symptom appear and who was impacted?
2. Which queries were run, against which data sources and filters?
3. Why are the results trustworthy: are the metric name, denominator, labels, time window, and units right?
4. Which logs/traces support or refute the hypothesis?
5. What is the tentative conclusion and the next verification step?

If any item is unclear, add it to the investigation notes or a working link.

## 3. Four core components of query context

A PromQL expression like `sum(rate(http_requests_total[5m]))` states how to compute a value, but **does not tell you** all conditions behind the output. Document at least these four components:

| Component | Example for checkout | Risk if omitted |
|---|---|---|
| **Data source** | Prometheus production, Loki production, Tempo production; UID if needed | Same query syntax runs against the wrong backend |
| **Time range and timezone** | 2026-12-08 06:50–07:20 UTC, displayed as 13:50–14:20 UTC+7 | “Last 30m” slides away when reopened later |
| **Filter conditions/semantics** | `service=checkout`, `environment=prod`, `route=/checkout`, HTTP 5xx | Cluster-wide numbers attributed to one service or vice versa |
| **Results and evidence** | Error rate rose; timeout logs; related trace ID | Unable to separate observation from hypothesis |

When collaborating across teams, also record organization/folder or a test account with access, **source dashboard/panel name and UID**, query options like step/interval, and sampling or retention status if they affect results.

### 3.1. Use absolute timestamps for handover

Example: at 14:20, the team looks at a dashboard set to `Last 30 minutes`, covering 13:50–14:20. By 15:00, someone clicking `Last 30 minutes` again sees **14:30–15:00**, missing the incident entirely.

Switch the investigation window to **absolute From/To** before recording evidence or sharing reproduction links. Watch dashboard and account timezones: 14:00 in Vietnam differs from 14:00 UTC. Record **UTC or ISO 8601 timestamps with offset**, alongside local display time.

Example timestamp block for a runbook:

```text
Incident window:
  local: 2026-12-08 13:50–14:20 (Asia/Ho_Chi_Minh, UTC+07:00)
  UTC:   2026-12-08T06:50:00Z → 2026-12-08T07:20:00Z
Environment: prod
Service: checkout
```

These timestamps are **illustrative**, not from a confirmed live incident.

### 3.2. Define the measurement and filter conditions

For example, “error rate 3%” must clearly answer:

- Are errors **HTTP 5xx**, HTTP 4xx, business errors, or counts of log lines containing `error`?
- Do numerator and denominator cover the exact same service, route, environment, and time window?
- Is the figure a 5-minute average, a percentile, or an instant value?
- How is zero traffic represented?

During an investigation, silently changing a filter invites contradictory conclusions: the error rate of `POST /checkout` is not the error rate of **the entire checkout API**.

## 4. Working with Query history in Explore

### 4.1. Building a reusable query history

A safe practical workflow:

1. Open **Explore** in Grafana and pick the target data source, e.g., Prometheus production.
2. Select a relative time range for live monitoring, or an absolute range when reproducing a known timestamp.
3. Enter the first query, run it, and inspect results. Briefly note the query's purpose.
4. Change one element, such as adding `service="checkout"`, and re-run.
5. If supported, open **Query history** (or the equivalent panel in your version) to view past runs.
6. Select a relevant query, load it back into the editor, or re-run using available controls. Verify **data source, time range, and variables** before comparing outputs.
7. If your version lets you star/bookmark important queries, use it; still record evidence in your team's handover location.

**Do not assume** Query history is always enabled, looks identical, or keeps the same retention policy across deployments. Some environments enforce specific permission/retention policies or do not persist queries long-term. When Query history is unavailable, saving queries, absolute timestamps, and sources in incident notes is a reliable alternative.

### 4.2. Revisiting an old query: what to check before clicking Run

Suppose you pull up:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

Before re-running, verify:

| Check | Question |
|---|---|
| **Data source** | Is this the exact Prometheus production source used previously? |
| **Time range** | Are you looking at the incident window, or accidentally on current “Last 15 minutes”? |
| **Labels** | Does the query already filter environment, cluster, and route? |
| **Query options** | Could step, resolution, or `rate()` window alter the numbers? |
| **Underlying data** | Are metrics still within retention, and do metric/label names still match? |
| **Security** | Could the query/logs accidentally expose sensitive information when shared? |

Query history may store **the query text**, without necessarily storing **a complete snapshot of results, time range, variables, or plugin settings**. Always inspect what the UI actually restores.

### 4.3. When should you star or bookmark an important query?

During an incident, many queries are purely exploratory. Queries worth keeping typically:

- Have a clear scope and verifiable output.
- Reflect a key SLI: request rate, error rate, p95 latency.
- Pinpoint a concrete finding, e.g., errors isolated to `route="/checkout"`.
- Act as a stepping stone to the next signal, e.g., a LogQL query for timeouts or TraceQL for slow spans.
- Can be re-run cleanly thanks to documented data source, time range, and metric/label names.

Do not turn Query history into an unstructured log dump; curate queries that genuinely support your reasoning chain.

## 5. Practical example: restoring a hypothesis from Prometheus

**Illustrative scenario:** at 14:10, checkout sees an elevated 5xx error rate. The team needs to determine when the issue started, whether traffic was affected, and whether payment is involved. Prometheus, Loki, and Tempo are configured in Grafana.

Examples use the placeholder metric `http_requests_total` and labels `service`, `environment`, `status`. Names may differ in your lab; verify them in Explore before copying.

### 5.1. Query M1 — checkout throughput

In Explore, select Prometheus production and the explicitly recorded time range 13:50–14:20:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

The output is **requests/s**. If RPS stays steady while p95 and error rate climb, the data suggests the problem is not simply traffic growth; it is not yet enough to prove root cause.

### 5.2. Query M2 — HTTP 5xx percentage

```promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Because of `* 100`, the unit should be **Percent (0–100)**. During investigation, record **observed values by timestamp**, filter scope, and denominator state. Zero traffic or missing error series can make the result absent/undefined; do not force it to “0% errors” without checking.

To compare before and after 14:00, **keep the exact M2 definition** and move the time window, rather than changing both formula and time range at once and claiming recovery.

### 5.3. Query M3 — which route concentrates the errors?

```promql
100 *
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

This query requires a consistent `route` label. It returns error percentage per route where matching series exist, not absolute error counts. A route with tiny traffic can show volatile percentages; always cross-check traffic volume or sample counts.

**How to use Query history:** after running M1, M2, and M3, open query history to jump back to M2 if M3 reveals missing or noisy route labels. When re-running, confirm data source and time range remain unchanged. In incident notes, give queries clear labels like “M2 — checkout 5xx (%) — prod — 13:50–14:20.”

### 5.4. Do not revise conclusions solely because a re-run looks different

If 20 minutes later you re-run M2 with `Last 30 minutes`, the chart will differ because the window slid forward. That is **not evidence** that the earlier M2 was wrong. To re-evaluate a hypothesis, run it over the exact same time range and account for retention or late-arriving data.

In observability backends, metrics can arrive late or be compacted/downsampled over time; historical queries may shift slightly when re-executed. Note meaningful differences rather than expecting bit-identical points forever.

## 6. Drilling down to Loki: preserving labels and time

Once error metrics spike around 14:05, the question shifts from “how many failed requests?” to **“What events occurred in the same window?”**.

### 6.1. Filter logs by matching service/environment

Select the Loki data source, keep the **same absolute window** 13:50–14:20, and try:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

This finds log lines matching those stream labels that contain `timeout`. If the app uses `app` instead of `service`, use Loki's real label. **Never assume Prometheus labels exist verbatim in Loki.**

For JSON logs, fields can be parsed at query time:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

This assumes logs are valid JSON with a `level` field. That filters a parsed field, meaning `level` is not necessarily an indexed Loki stream label.

### 6.2. Recording context for a key log line

A log entry might look like:

```json
{
  "timestamp": "2026-12-08T07:05:42.100Z",
  "service": "checkout",
  "environment": "prod",
  "level": "error",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

This is an **illustrative example**, not a real event. For others to verify it, record the timestamp, Loki source, filter, and `trace_id` if permitted. Pasting only “timeout” without service and time makes the evidence hard to reuse.

Seeing many identical log lines does not mean each line equals one failed request. Log volume reflects logging verbosity, batch ingestion, and exception handling.

### 6.3. When to open Logs Drilldown vs. Explore

In environments providing **Logs Drilldown** or an equivalent view, learners can inspect log labels and fields visually. **Explore** excels when writing LogQL and verifying exact selectors.

Regardless of UI, preserve the same **source, environment, service, time range, and key fields**. Feature names and navigation buttons depend on Grafana version and installed plugins.

## 7. From Loki to Tempo: preserving the right trace ID

If a log carries a valid `trace_id` and Tempo stored the corresponding trace, you can open the trace to inspect the request's execution path.

Two ways to start:

1. **Open directly by trace ID** when Grafana has a configured data link/derived field and the user has permissions.
2. **Search using TraceQL** in Explore when your Tempo source and version support it.

Example TraceQL searching for checkout spans exceeding 500 ms:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

This query targets **matching spans/traces**, not a p95 calculation across all traffic. It may return empty if tracing is incomplete, sampling dropped the request, or data expired past retention. Never conclude “no slow transactions occurred” just because a TraceQL search returns nothing.

### 7.1. Conditions for log → trace links to work

- The app or logging pipeline writes `trace_id` (and sometimes `span_id`) in the right format.
- In Loki, Grafana has field extraction configured and linked to the right Tempo data source.
- The trace still exists within retention and the viewer has lookup permissions.
- When opening the link, verify **the displayed trace ID matches the trace ID in the log**.
- Cross-check trace and log timestamps; offsets can arise from clock skew, ingest delay, or sampling.

**A trace is evidence for one request or set of spans**, and does not prove all traffic is failing. After seeing a slow `payment` span, return to payment metrics and related logs to gauge broader impact.

### 7.2. Distinguishing “trace not found” from “trace never existed”

A log having a `trace_id` that Tempo cannot find may result from: wrong Tempo data source, trace never delivered to Tempo, sampling, retention, insufficient permissions, or malformed ID formatting. Check each layer before concluding instrumentation is broken.

## 8. Data links and carrying context across sources

Not everyone starts in Explore and types queries from scratch. A well-designed dashboard lets users **pivot from an anomalous panel into Explore with the right filters and time range**, then continue into logs and traces.

```mermaid
flowchart LR
    A["Metrics dashboard<br/>Checkout 5xx rising"] -->|"service, environment, time"| B["Explore Prometheus<br/>Confirm trend"]
    B -->|"filters and time"| C["Explore Loki<br/>Find timeouts"]
    C -->|"trace_id"| D["Explore Tempo<br/>Inspect trace waterfall"]
    D -->|"Evidence + hypotheses"| E["Incident note<br/>Reproduce and hand over"]
```

### 8.1. Fields worth passing

| From source panel/log | Destination | Must preserve |
|---|---|---|
| Metrics by `service` | Loki Explore | Service name, environment, time range |
| Metrics by `route` | Detail dashboard | Normalized route, service, and time |
| Timeout log | Tempo Explore | Exact Trace ID, data source, and permissions |
| Trace with slow span | Related Metrics/Logs | Service name, span attributes, and event time |
| Dashboard with variables | Another dashboard | Corresponding variable mapping; never assume identical names |

**Watch out for panels with time overrides:** a dashboard's time range is not necessarily the range used by a panel that configures Relative time or Time shift. A link passing only the dashboard time picker may send viewers to Loki in **the wrong window**. Check actual From/To on the target page and adjust the data link or investigation guide if needed.

### 8.2. A link to the right page can still carry the wrong context

Suppose a panel displays last week's errors using `Time shift = 1w`. A data link opens Loki Explore but defaults to the current “Last 15m.” The viewer sees no last-week logs and could draw the wrong conclusion.

Verify links against these checks:

1. Does it open the intended data source/organization?
2. Are service and environment preserved or mapped accurately?
3. Does From/To reflect **the actual data timestamp**?
4. Are variables URL-encoded and interpolated properly in the target context?
5. Does the target user have permissions to run the query or view the trace?

## 9. Reproducing queries after dashboards or variables change

Explore does not exist in isolation from operational config. Provisioned dashboards can be renamed, `$service` can take different values, data source UIDs can change, and query history may only retain a query string from an earlier version.

### 9.1. A query with variables may not be enough to reproduce

Suppose a query once used:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

For someone else to re-run it, they need to know:

- Was `$environment` set to `prod` or `staging`?
- Did `$service` select `checkout` or all services?
- What regex did interpolation produce?
- What interval/scrape interval did `$__rate_interval` resolve to?
- Is the selected data source the same as during the investigation?

For key evidence, save the **interpolated query or fixed verification query**, along with variable values. Never save only unexpanded variable syntax assuming it will produce the same result later.

### 9.2. Configuration changes should not erase the reasoning chain

When dashboards, panels, or data sources are managed via **provisioning**, changes in source files can overwrite UI edits. A query sitting in Explore is not guaranteed to be part of a managed dashboard. When a query proves repeatedly valuable, the team can decide to add the panel, data link, or description to the dashboard source through their review process, then re-verify results and permissions.

Query history supports **exploration and repeating actions**. Dashboards and incident docs support **sharing and persisting results**. Connect the two without confusing them.

## 10. Sharing investigations: URLs, queries, and sensitive data

Depending on version, Explore may provide **Share**, **Copy link**, or open-from-dashboard URLs carrying query and time range state. Such links bring colleagues close to your working state, but always check **what they actually encode**: data source, query, time range, view mode, labels, and other options.

Do not treat a URL as an **immutable snapshot** of data. Queries re-execute against live backend state and remain subject to retention, permissions, data source updates, and plugin versions. A valid URL may still fail if the recipient lacks permissions.

**Safe sharing practices:**

- Share links only with authorized people; avoid posting URLs containing sensitive queries/logs in public channels.
- Check whether URLs or query strings expose emails, tokens, customer IDs, personal data, or sensitive operational details.
- Use **absolute timestamps** for historical investigations; state timezone in notes.
- Include a **one-sentence interpretation**: “M2 confirms checkout 5xx rose during 13:50–14:20; M3 suggests `/checkout` is affected.”
- Never embed credentials in queries or URLs; rely on system-managed authentication.
- If evidence must outlive backend retention, use your team's approved archival/snapshot and screenshot procedures.

## 11. Handover note template: preserving investigation context

A short, structured record transfers an on-call shift far more reliably than scattered chat messages.

```text
Case: checkout-5xx-lab (illustrative)
Time window: 2026-12-08T06:50:00Z to 2026-12-08T07:20:00Z
Display timezone: Asia/Ho_Chi_Minh (UTC+07:00)
Organization: [active organization/workspace]
Dashboard/panel: Checkout Overview / Error Rate (UID if applicable)
Metric source: Prometheus production
Log source: Loki production
Trace source: Tempo production

M1: request rate, service=checkout, environment=prod
M2: HTTP 5xx percent, same filters; query and unit recorded
M3: grouped by route (if metric carries route label)
L1: Loki selector service=checkout, environment=prod, contains "timeout"
T1: trace_id from log L1; opened/failed to open and reason

Observations:
- Anomaly started near [verified timestamp]
- Error rate reached [measured value], RPS [observed behavior]
- Timeout logs appeared at [timestamp], trace [shareable ID]

Hypotheses:
- Slow payment dependency is a hypothesis, not yet confirmed root cause

Next checks:
- Cross-check payment metrics and traces
- Check recent deploy/config changes near anomaly start
- Verify how many requests are impacted

Links:
- [Explore/dashboard links verified for permissions, time range, and filters]
```

Values in this template are **illustrative**. During practice, fill in only genuinely observed results and cite sources; never report a trace ID if instrumentation is absent or retention has expired.

### 11.1. Tagging conclusions by certainty level

| Level | Example | How to document |
|---|---|---|
| **Observation** | Panel shows HTTP 5xx rose for 10 minutes | Record query, source, time range, values |
| **Correlation** | Timeout logs appear during the same 5xx spike | Record filters and timestamps; do not claim causation |
| **Hypothesis** | Payment may be slowing down checkout | List supporting evidence and follow-up checks |
| **Verified conclusion** | A config bug was reproduced and fixed | Document before/after verification and result boundaries |

Query history helps retrace verification steps, but cannot by itself distinguish a disproven hypothesis from a valid one. Investigation notes must state that explicitly.

## 12. Step-by-step practice: using history to continue an incident

**Objective:** after practicing, learners can return to a past query, restore the exact time range, pivot from metrics to logs/traces, and hand over complete context.

**Lab prerequisites:** Grafana with Explore and at least one queryable Prometheus data source. If Loki/Tempo exist, complete those steps too. You may use your lab's actual services/metrics; `checkout` and `http_requests_total` are illustrative.

### Step 1 — Pick a window and define scope

Select a time range containing metrics in Explore. Record **absolute From/To** and timezone, Prometheus data source name/UID, and real `service` and `environment`.

### Step 2 — Run two queries then retrieve from history

Run M1 (RPS) and M2 (HTTP 5xx %) from Section 5. Observe outputs. Open **Query history** if available, find M1, and load/run it in the editor. Confirm it points to the same source, keeps the same time range, and returns sensible data.

**Expected result:** learners identify which query is M1 vs. M2, what quantities they measure, and why both share the same filters.

### Step 3 — Narrow with a meaningful label

If the metric has `route`, run M3 to spot high-error routes. If `route` is absent or sparse, document that limitation instead of inventing data. If errors concentrate somewhere, record peak time and scope.

### Step 4 — Pivot to Loki (if available)

Open Explore with Loki production, use the exact same absolute window, and filter by `service` and `environment` as in Section 6. Pick a relevant log line and note its timestamp, a non-sensitive snippet of the message, and `trace_id` if present.

**Expected result:** learners avoid equating timeout log counts with HTTP error rate and explain why the time range must stay aligned.

### Step 5 — Open Tempo (if available)

If the log has a trace ID and Tempo is queryable, look up the trace by ID or search by attributes. Inspect span order and durations. If no traces exist, record “no trace data available for verification” with the observed reason; never fabricate results.

### Step 6 — Reproduce after shifting time range

Temporarily switch Explore to “Last 15 minutes” and re-run M1 or M2; notice results can differ because the window moved. Then **return to the original absolute range** and re-run. Compare semantics and numbers; note if retention or ingestion shifted values.

### Step 7 — Write a handover note and test links

Write notes following Section 11 including queries, data sources, absolute range, labels, observations, and hypotheses. If Copy link/Share is available, test opening it with an appropriately permissioned account or context. Confirm the link lands on the right source, filters, and time range.

### Step 8 — Record exercise status

| Step | Required evidence | Assessment |
|---|---|---|
| Query M1/M2 | Queries, units, time range, data source | PASS / FAIL |
| Query history | Found and reopened query; or noted feature unavailable | PASS / N/A / FAIL |
| Time reproduction | Consistent before/after absolute From/To | PASS / FAIL |
| Loki logs | Selector, timestamp, matching log if integrated | PASS / N/A / FAIL |
| Tempo trace | Trace ID and waterfall if integrated | PASS / N/A / FAIL |
| Context preservation on drilldown | Correct source, labels, time range, permissions | PASS / N/A / FAIL |
| Handover | Includes observations, hypotheses, limits, next steps | PASS / FAIL |

**Completion criterion:** explain why a historical query **does not automatically carry full context**, re-run it on the exact source and time range, and document an investigation trail a colleague can continue. Never mark PASS for unavailable integrations; mark N/A with reason.

## 13. Common mistakes when using history and drilldown

| Symptom | Possible cause | How to check |
|---|---|---|
| Reopened old query shows no spike | Currently set to “Last 15m” instead of incident time | Switch to the recorded absolute From/To |
| Query history lacks the query | Feature disabled, different config/permissions, history retention expired | Check available features; fall back to incident notes |
| Identical query syntax yields different numbers | Different data source, labels, time range, step, ingest/retention | Compare data and options per source |
| Loki has no logs despite metric errors | Wrong labels, overly narrow substring filter, logs not ingested or expired | Try a broader controlled selector, check pipeline |
| Many timeout logs but low HTTP 5xx | One request can emit many logs; timeouts do not always return 5xx | Distinguish units and error definitions |
| Log has `trace_id` but trace won't open | Wrong Tempo source/field link, sampling, missing permission, expired retention | Check ID, mapping, source, and time range |
| Clicking link from time-shifted panel opens current logs | Link passes dashboard time picker instead of effective time | Check source data timestamp and Explore From/To |
| Colleague opens URL but sees another dashboard | Different organization/permissions or data sources | Record UID, source, check permissions and scope |
| Query uses `$service` and colleague gets different output | Different variable selection or interpolation | Record variable values or interpolated query |
| Query history treated as immutable evidence | History stores query text while backend data changed | Record values/absolute timestamps using proper archival process |
| Found one slow trace and concluded all requests are slow | Trace represents one sampled request; sampling can bias results | Cross-check against aggregate metrics |
| Sharing link leaks sensitive data | Query/URL/logs contain unredacted IDs or payloads | Restrict access, scrub sensitive data, use approved channels |

## 14. Context-preservation checklist for every investigation

Before handing off a shift or closing an Explore session, confirm:

1. **Time:** are absolute From/To and timezone documented?
2. **Sources:** are exact Prometheus/Loki/Tempo sources and organization recorded?
3. **Filters:** are service, environment, cluster, route, and variables explicit?
4. **Queries:** did you save the queries **that actually produced evidence**, rather than only a screenshot?
5. **Units:** are error rate, request rate, log count, and latency clearly distinguished?
6. **Data state:** are `No data`, nulls, missing data, or expired retention accurately described?
7. **Links:** when pivoting from metrics to logs and traces, are timestamps and entities preserved?
8. **Traces:** does the trace ID correspond directly to the log/request and is it accessible?
9. **Notes:** are observations, hypotheses, and conclusions clearly separated?
10. **Handover:** can someone else open the query and verify findings without asking the previous on-call?
11. **Security:** are links, queries, logs, and screenshots scrubbed of secrets and shared only with authorized people?
12. **Maintenance:** if a finding recurs, have you considered promoting it to a managed panel/data link via dashboard/provisioning workflows?

## 15. Summary

**Query history in Explore** helps retrieve and reuse queries you already ran. Yet an old query does not automatically preserve the **data source, time range, timezone, variables, labels, results, and permissions** of the investigation moment. For reproducible analysis, treat those pieces as **an inseparable context bundle**.

When checkout shows errors, the right workflow is **dashboard metrics → verify with PromQL in Explore → inspect Loki logs at the exact timestamp → open Tempo trace by ID → document evidence and hypotheses**. Preserving context across every screen transition turns drilldown from random clicking into an investigation that can be shared, verified, and continued cleanly across on-call shifts.
