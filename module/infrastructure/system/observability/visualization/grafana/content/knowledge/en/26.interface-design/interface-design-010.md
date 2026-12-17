# Using Text and Guidance to Handle Panels With No Data

In Grafana, **a panel with no data** does not automatically mean **the application is healthy**, nor does it always mean **the application is broken**. The exact same blank space can stem from zero traffic, a broken query, mismatched filters, a disconnected datasource, stalled telemetry ingestion, missing permissions, sampling, or retention expiry. Without clear guidance, on-call engineers easily jump to wrong conclusions mid-incident.

This lesson belongs to the **Interface Design** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to diagnose incidents. The focus here is **supporting text (Text panels, descriptions, titles, links, annotations) and actionable guidance** when panels show empty states.

> **Principle:** A good empty state answers three questions: **what is missing, why might it be missing, and what to do next**. Never turn No data into 0/OK just to keep the dashboard green.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **zero**, **null**, **No data**, **Error**, **Loading**, **Stale**, and **Not applicable**.
2. Explain when an empty panel is a valid observation vs. lost observability.
3. Write concise, contextual microcopy without asserting unproven root causes.
4. Configure Text panels, panel descriptions, value mappings, and runbook links.
5. Understand that Markdown Text panels are normally static and do not automatically detect No data in other panels.
6. Audit time ranges, variables, queries, transformations, visualizations, and access permissions.
7. Use Prometheus to distinguish 0, missing series, and scrape failures.
8. Use Loki/Tempo to diagnose absent logs/traces, sampling, and retention.
9. Separate **service health** from **telemetry health**.
10. Design No data experiences addressing accessibility, security, RBAC, and provisioning.
11. Test scenarios covering absent telemetry, zero traffic, and query errors.
12. Build troubleshooting workflows, acceptance criteria, and handover checklists.

## 2. What Does “No Data” Actually Mean?

Distinguish **underlying data** from **panel presentation**. Two blank panels can have entirely different causes.

| State | Definition | Example | Recommended Text |
|---|---|---|---|
| **Valid zero value** | Measured value equals 0 | Queue length = 0 | “No pending messages” |
| **Null/gap** | Series has missing samples or null fields | Intermittent scraping | “Missing samples in this window” |
| **No data / empty result** | Query returned zero matching series/rows | Service label mismatch | “No matching data found” |
| **Query/datasource error** | Query failed to execute cleanly | Timeout, syntax error, 403 | “Unable to load data from source” |
| **Loading** | Query still executing | Panel querying backend | “Loading data…” |
| **Stale/outdated** | Old samples exist, no longer updating | Exporter stopped sending | “Data may be outdated” |
| **Not applicable** | Metric meaningless for this workload | Service has no queue | “Not applicable to this service” |
| **Unknown** | Insufficient evidence for healthy/failing | Missing both app metrics and probes | “Unknown — check data source” |

**Zero** is a valid observation; **No data** is missing results; **Error** is execution failure. **Stale** reflects past data that stopped updating. Never collapse them into one state.

### 2.1. Genuine Zero Traffic

A nightly batch job may receive zero requests during the day. If the request counter series still exists and `rate()` computes 0, that can be a valid observation. Guidance:

> “Zero requests recorded in 5 minutes. May be normal for scheduled workloads; verify against run schedule.”

Never claim a service is broken solely because traffic is zero.

### 2.2. Missing Metric Series

A newly deployed service might lack a scrape target or use different labels than the query expects. Grafana receives no series, leaving no basis to claim RPS equals 0. Guidance:

> “No metric found for selected service/time range. Verify labels, scrape health, and metric name in Explore.”

### 2.3. Backend Error

A Prometheus timeout, wrong Loki tenant, or Tempo query error is an **Error**, not a valid zero or No data. Guide users to Query inspector, permission checks, and datasource health.

### 2.4. Lost Observability Is a Separate Incident

An application can continue serving traffic even after its exporter crashes. Ingress metrics still show traffic while app RPS goes blank. Converting null to 0 masks telemetry loss. For critical services, display **scrape health, freshness, or heartbeats** alongside health metrics.

## 3. Finding Root Cause Layer by Layer

```mermaid
flowchart TD
    A["Panel has no data"] --> B{"Did the query report an error?"}
    B -->|Yes| C["Datasource / query / permissions / timeout"]
    B -->|No| D{"Did the query return series or rows?"}
    D -->|No| E["Time range / labels / ingest / retention"]
    D -->|Yes| F{"Does the frame contain valid values?"}
    F -->|No| G["Null / stale / transform / field type"]
    F -->|Yes| H["Visualization / reduce / mappings"]
    C --> I["Explore + Query inspector + Inspect Data"]
    E --> I
    G --> I
    H --> I
```

Inspect in order:

1. **Instrumentation:** are SDKs, apps, or exporters emitting metrics/logs/traces?
2. **Pipeline:** Prometheus scrape, Alloy/OTel Collector, relabeling, remote write, sampling/drops.
3. **Backend:** Prometheus/Mimir, Loki, Tempo; connectivity, retention, tenant, permissions, query limits.
4. **Query:** metric name, LogQL/TraceQL, label matchers, time range, rate interval, aggregation.
5. **Data frames & transformations:** field names/types, filters, joins, reductions, field selection.
6. **Visualization:** panel type, reduction, null/no-value settings.
7. **UX:** title, unit, color, description, and troubleshooting guidance.

Never patch an ingestion failure with a value mapping; never blame the backend if a panel transformation filtered out every row.

## 4. Writing Helpful Empty-State Messages

### 4.1. Three-Part Formula

A clear message covers:

1. **What is certain:** “No results returned for `service=checkout` in the last 15 minutes.”
2. **Reasonable possibilities:** “There may be zero requests, mismatched filters, or stopped metric ingestion.”
3. **Action:** “Open Explore, check scrape health, or cross-check upstream gateway metrics.”

Without definitive evidence, write “may” or “check” rather than “caused by X”. Never accuse the user of making a mistake unless the UI explicitly confirms it.

### 4.2. Scenario-Specific Microcopy

| Scenario | Concise Message | Action |
|---|---|---|
| Zero traffic with active telemetry | “No requests recorded in selected window” | Check job schedule and gateway traffic |
| Missing metric series | “No matching metric series found” | Verify service label and scrape targets |
| Query error | “Unable to load data from source” | Query inspector, datasource/permissions |
| No logs | “No logs match current filters” | Open Explore, widen time range/filters |
| No traces | “No traces match search criteria” | Check TraceQL, sampling, retention |
| Stale data | “Latest sample may be outdated” | Check exporter, collector |
| Missing permissions | “Access to data source denied” | Contact owner/admin |
| Not applicable | “Metric not applicable to this workload” | Inspect alternate metrics |
| Valid zero | “Queue currently has zero pending items” | No action if expected |

Do not reuse one generic “No data” template for every signal. Zero ERROR logs can be completely healthy; zero heartbeats on a continuous-heartbeat service can signal an outage.

### 4.3. Guidance Must Be Actionable

Weak message: “Check your configuration.”

Strong message: “Open **Explore → Prometheus**, run `up{job="checkout"}`, verify the `job` label against target discovery, and check the latest scrape timestamp.”

Specify where to check, what to look for, who owns the system, and fallback steps when lacking permissions. Telling users “Contact admin” without naming a channel or owner wastes incident time.

### 4.4. Layering Message Length

- **Inside chart or Stat:** brief status label, not a runbook.
- **Inside panel description:** 2–5 sentences covering metric scope, 0/No data rules, and link.
- **Inside shared Text panel:** 3–5 step checklist and links.
- **Inside runbook:** decision trees, exact commands/queries, owner, escalation, and caveats.

Keep wording intelligible for screen readers and monochrome views. Avoid green/red-only symbols, obscure jargon, and hover-only tooltips hidden on small screens.

## 5. Text Panels, Descriptions, and Links

Grafana's **Text visualization** suits Markdown, short docs, and links. Use it to explain **how to read the dashboard** and **how to handle blank panels**.

### 5.1. Creating a Text Panel

General UI workflow (menu labels vary by version):

1. Open dashboard with Edit permission.
2. Add panel/visualization, select **Text**.
3. Title it “If a panel has no data”.
4. Choose Markdown or your version's supported text mode.
5. Write troubleshooting steps and diagnostic links.
6. Place near Overview or right above the metric group needing context.
7. Save, reload, and verify under Viewer permissions.

You do not need a duplicate Text panel beside every chart. One shared guide paired with per-panel descriptions is usually cleaner.

### 5.2. Markdown Template for a Text Panel

```markdown
### If a panel has no data

1. Check **Time range** and **Environment / Service** filters.
2. Open **Explore** from the panel to inspect query and raw data.
3. For metrics: check metric name, scrape target health, and freshness.
4. For logs/traces: check filters, retention, and sampling.

**Remember:** 0 ≠ No data ≠ Query error.

[Service Runbook](https://example.invalid/runbooks/checkout)
[Observability Glossary](https://example.invalid/docs/observability)
```

`.invalid` domains are illustrative placeholders; replace with real vetted URLs and verify Viewer access before publishing.

### 5.3. Limitation: Text Panels Are Normally Static

In standard Grafana, Markdown Text panels **do not automatically inspect another Time series panel's No data state** to dynamically appear or hide. Never promise “Text automatically appears when charts go blank” unless a custom solution is implemented and verified on your version.

Instead:
- Keep “If data is missing” guidance permanently visible yet compact.
- Use **panel descriptions** for panel-specific context.
- Use a **Stat panel backed by a scrape/freshness query** when dynamic status indicators are needed.
- If considering query-driven text plugins, audit capabilities, security, edition/version compatibility, and permissions before depending on them.

### 5.4. Choosing the Right Text Tool

| Component | Best For | Limitation |
|---|---|---|
| Text panel | Shared guidance, legends, runbook links | Usually static and uses canvas space |
| Panel description | Metric contract, No data causes, units | Viewers often need to open info icon |
| Title | Operational question, metric, scope | Cannot hold long procedures |
| Dashboard link | Runbooks and investigation dashboards | URLs, variables, and RBAC must align |
| Data link | Passing field/series values to drill down | Requires data points and accurate interpolation |
| Annotations | Deploy/incident markers along time axis | Does not replace queries or prove causality |

### 5.5. Markdown/HTML Security

Text panels offer Markdown/HTML modes depending on Grafana version and server config. Grafana applies HTML sanitization to mitigate XSS. Never ask administrators to disable server-wide sanitization just to embed scripts or iframes in a panel. Keep tokens, credentials, request payloads, personal emails, and sensitive data out of Markdown and link query parameters.

## 6. Putting Text in the Right Place

A well-structured dashboard presents primary status first, followed by reasons and next steps.

### 6.1. Three Information Layers

- **Overview tier:** RPS, errors, latency, freshness, plus one concise guidance Text panel.
- **Panel tier:** title, unit, description, and metric-specific troubleshooting link.
- **Runbook tier:** decision tree, commands/queries, owner, escalation, and caveats.

```text
┌─────────────────────────────────────────────────────────┐
│ Checkout / production               Time: Last 1 hour   │
├─────────────────────────────────────────────────────────┤
│ RPS         Error %      p95 latency     Data freshness │
│ 120         0.4%         280 ms          Reporting      │
├─────────────────────────────────────────────────────────┤
│ If panel is blank: verify time range/filters & Explore. │
│ [Investigation Guide] [Runbook] [Data Sources]          │
├─────────────────────────────────────────────────────────┤
│ Traffic by route           Errors by route              │
├─────────────────────────────────────────────────────────┤
│ Latency                    Logs / traces drill-down     │
└─────────────────────────────────────────────────────────┘
```

Numbers in this sketch illustrate layout only, not verified production values.

### 6.2. Messages Must Match Failure Scope

If only the Logs panel returns empty, do not show a banner saying “Entire dashboard has no data”. Scope levels:
- Entire dashboard: widespread source loss or overly restrictive shared filters.
- One section: one failing datasource or subsystem.
- One panel: specific query/field returned nothing.

### 6.3. Match Emphasis to Actual Risk

- Informational: batch job idle outside schedule.
- Needs check: new metric not yet scraping post-deploy.
- Warning: heartbeat/scrape missing for several minutes.
- Error: query timeout / permission denied.

Never turn every No data into a bright red alarm; never paint missing telemetry green OK either.

## 7. No Value, Value Mappings, Thresholds, and Overrides

Grafana lets you format fields, map values, set units, and add thresholds. However, **formatting never changes underlying data truth**.

### 7.1. “No Value” Does Not Fix Broken Queries

In panels supporting Standard options, **No value** lets you set replacement text when a field lacks a value, such as “No sample”. It **does not make the datasource return series**, does not fix query errors, and may not replace panel-level empty frames when a query returns zero frames. Exact behavior depends on visualization and version.

Verification steps:
1. Open panel Edit.
2. Check Standard options / No value where supported.
3. Set semantically accurate text such as “No sample”.
4. Test both a **null field inside an existing frame** and a **query returning 0 frames**.
5. Verify after Save/reload; never assume both cases render identically.

### 7.2. Value Mappings Are for Meaningful Values

Example Stat displaying scrape status `up`:
- Value `1`: “Scrape OK”.
- Value `0`: “Scrape failed”.
- No value: “Unknown / No sample”.

This represents **scrape health**, not application availability. Scrape OK does not prove API endpoints succeed; scrape failed does not automatically prove the service crashed.

Another mapping example for queue length `0`: “Queue empty”. Never apply this mapping to No data; missing queue measurements do not mean the queue is empty.

### 7.3. Thresholds and Colors

- Base thresholds on metric meaning, not aesthetics.
- Never color No data green without evidence.
- When a status panel returns 0/1/2 under custom rules, document all three codes.
- Pair colors with clear text and icons for colorblind accessibility.
- Preview panels across light/dark themes and multiple sizes.

### 7.4. Field Overrides Do Not Cure Missing Data

Overrides help assign display names, units, decimals, and colors to specific series. Yet if the query lacks a field, overrides cannot invent one. With multi-series panels, verify override matchers hit exact names/labels. Never hide a missing field via legend tweaks.

### 7.5. Null Handling in Time Series

Time series panels let you connect nulls or render gaps. Connecting across nulls smooths trends yet hides scrape outages. Connect only when justified and interpolation semantics stay valid. For critical intermittent gaps, render gaps explicitly or pair with a freshness panel so telemetry loss stands out.

## 8. Distinguishing Zero, Missing Series, and Scrape Failure in Prometheus

### 8.1. Request Rate: Zero vs. Empty Vector

Suppose an app emits Counter `http_requests_total` with labels `service` and `environment`:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
```

Three outcomes:
1. **RPS = 0:** counter series exists with enough samples and zero increase over the window.
2. **No result:** missing series, insufficient samples for `rate()`, stale target, or wrong filter.
3. **Query error:** invalid expression or backend failure.

An unincremented counter only confirms *requests counted by that metric* stayed flat. It does not by itself prove whether endpoints are reachable.

### 8.2. Checking Scrapes with `up`

Prometheus emits `up` for scrape targets:

```promql
up{job="checkout"}
```

- `1`: latest scrape succeeded.
- `0`: latest scrape failed while target remains configured.
- **No series:** target undiscovered, selector mismatch, or series stale/absent in query range.

**Scrape OK differs from application OK.** An exporter can serve `/metrics` cleanly while business HTTP handlers fail.

### 8.3. Detecting Missing Samples Over a Window

```promql
absent_over_time(
  up{job="checkout"}[10m]
)
```

Returns a vector with value 1 **if no matching samples exist** in 10 minutes; if samples exist, returns empty.

Caveats:
- `up=0` is still a sample; it does not trigger `absent_over_time`.
- If three targets share one job and one disappears while two remain, a job-wide query may not report absent.
- Detecting individual missing targets requires expected target inventory/metadata; queries on live series alone cannot know label values that never existed.

Example checking app metric absence:

```promql
absent_over_time(
  http_requests_total{
    service="checkout",
    environment="production"
  }[10m]
)
```

A result of 1 confirms **missing telemetry samples**, not that the application is down.

### 8.4. Checking Freshness

While a series still exists:

```promql
time() - timestamp(
  up{job="checkout"}
)
```

Returns seconds elapsed since the selected sample's timestamp. Once a series goes fully stale, this expression may also return empty; combine with inventory/absence checks for missing targets. Never rely solely on a freshness metric hosted inside the same disconnected backend.

### 8.5. Avoid Unconditional Zero-Filling

Anti-pattern:

```promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
) or vector(0)
```

`or vector(0)` turns empty results into 0. While occasionally justified for reporting counters contracted as “absent = zero events”, on health dashboards it masks **lost scrapes/ingestion** as “zero traffic”.

Prefer:
- Dedicated traffic panel.
- Dedicated scrape/freshness panel.
- Leaving No data/Unknown when source is missing.
- Zero-filling only with verified source health and explicit contract rules.

### 8.6. Rate Window and Sample Count

For Counters, `rate()` needs multiple samples in a window. A range shorter than the scrape interval can return empty even when the metric emits. Grafana supports `$__rate_interval`:

```promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
```

Pick windows suited to scrape interval, traffic, and alert sensitivity. Long windows smooth noise yet flatten short spikes.

Counting scrape samples:

```promql
count_over_time(up{job="checkout"}[10m])
```

This counts **scrape samples**, not requests.

## 9. When a Logs Panel Shows No Logs from Loki

Loki searches log streams by labels and entries within the time range. **Zero log lines** does not prove zero requests or zero errors.

### 9.1. Widen Filters Systematically

```logql
{service_name="checkout", environment="production"}
|= "ERROR"
```

If empty:
1. Drop `|= "ERROR"` to look for any logs at all.
2. Confirm exact `service_name` and `environment` label names in Loki.
3. Expand the time range to a window known to have logs.
4. Inspect Alloy/collector/log shipper, tenant, and retention.
5. Check RBAC/permissions and Query inspector.
6. If raw query returns rows yet panel stays blank, check transformations and field selection.

### 9.2. Log Count Is Not Failed Requests by Default

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
    |= "ERROR" [5m]
  )
)
```

This counts **log events** in the window, not failed requests. A single request may write many ERROR lines or none. For request availability, rely on HTTP/app Counters with clear SLI definitions.

With JSON logs:

```logql
{service_name="checkout", environment="production"}
| json
| level="ERROR"
```

Verify `level` field and `ERROR` value match emitted logs, the parser runs cleanly, and labels align.

### 9.3. Empty vs. Error

A stream may not exist in the selected window or those labels may never have existed. Both return empty results. Yet if Loki returns timeout, auth/tenant, or syntax errors, display **Query error** clearly—never say “no logs”. Point users to Explore, Label browser, and wider time ranges before concluding.

## 10. When a Traces Panel Finds No Traces from Tempo

Traces reflect instrumented requests **retained after sampling**. Having RPS metrics does not guarantee a trace exists for any specific request.

### 10.1. Start with a Simple TraceQL Query

```traceql
{ resource.service.name = "checkout" }
```

Once results appear, layer operation, duration, and status filters incrementally. If empty, verify resource service name, time range, ingest delay, tenant/permissions, sampling, and retention.

### 10.2. Why Traces May Be Missing

- Application lacks SDK instrumentation or trace context propagation.
- Head/tail sampling drops most requests.
- Collector dropped spans or Tempo ingestion failed.
- Metric `service` label differs from trace `resource.service.name`.
- Query limit, time range, filter, or retention mismatch.

Appropriate message:

> “No matching traces found. Try simplifying the service filter, widening the time range, and checking sampling/Tempo ingestion if metrics still show traffic.”

### 10.3. Service Graph Needs Additional Metrics

Service Graph views usually require trace-derived metrics generated by Tempo metrics-generator or Alloy/Collector, written to a Prometheus-compatible backend, and linked in the Tempo datasource config. Working trace search **does not prove** service graph metrics exist. Never interpret a blank graph as zero dependencies.

### 10.4. Same Incident, Three Distinct Empty Signals

| Signal | When Panel Is Empty | Never Conclude |
|---|---|---|
| Metrics | Lost scrape/series, missing samples, or tight filter | “Traffic is definitely 0” |
| Logs | No events, log drops, or filter mismatch | “Service has zero errors” |
| Traces | Sampling, instrumentation, ingest, or retention | “Request never happened” |
| Service Graph | Topology metrics ungenerated or mislinked | “Service calls no dependencies” |

In every case, state which **evidence is absent** rather than pasting one generic phrase across every source.

## 11. Separating Service Health from Telemetry Health

Every critical dashboard must answer **two separate questions**:

1. Is the service meeting its SLOs with acceptable error and latency?
2. Is telemetry collection and querying delivering trustworthy data?

| Service Metrics | Telemetry Metrics | Safe Interpretation |
|---|---|---|
| RED good | Scrape/ingest good | Evidence service is healthy within measured scope |
| RED bad | Scrape/ingest good | Evidence users are impacted |
| RED empty | Scrape/ingest failing | Cannot evaluate service; check independent sources |
| RED empty | Scrape good | Possibly zero traffic, renamed metric, or unemitted metric |
| Logs empty | HTTP metrics report errors | Check logging pipeline; do not dismiss metrics |
| Traces empty | HTTP metrics show traffic | Check sampling, propagation, and Tempo retention |

### 11.1. What Telemetry Health Panels Should Show

- **Prometheus:** `up`, freshness, scrape failures, expected target coverage.
- **Collector/Alloy:** queue/backpressure, dropped telemetry, exporter errors if instrumented.
- **Loki:** log shipper health, ingestion/rejections, log gap periods.
- **Tempo:** trace ingestion, processor/generator health, sampling config.
- **Backend:** query failures and latency, via backend self-metrics or synthetic checks.

Crucially, if the metrics backend goes down, a freshness panel querying that same backend also fails. A dashboard cannot prove availability of a dead datasource solely by querying that datasource; provide independent fallbacks such as gateway metrics, synthetic probes, or status pages.

### 11.2. Healthy, Degraded, Unknown, and Not Applicable

An effective status legend defines:
- **OK:** fresh valid samples meeting targets.
- **Degraded:** measured values breaching warnings or missing partial targets.
- **Critical:** measured values confirming severe breaches.
- **Unknown:** missing samples prevent evaluation.
- **Not applicable:** metric does not apply to this workload.

Never map Unknown to OK. When aggregating across services, document the rule: must all be OK, partial failure, or weighted average? Never sum OK counts to hide one critical missing instance.

### 11.3. Defining Meaningful Freshness Bounds

Freshness thresholds must align with:
- Scrape interval (e.g., 15s vs. 60s).
- Typical ingestion lag.
- Workload event cadence (batch jobs may emit hourly).
- Dashboard time window.
- Retention and query lookback.

If error logs only emit when errors occur, 10 minutes without logs is not stale data. If heartbeats promise every minute, 10 minutes silent is significant. Never apply one stale threshold across every signal.

## 12. Live Investigation Workflow Inside Grafana

When someone reports “blank panel”, investigate real data before touching UI styling.

### 12.1. Step 1 — Verify Scope

Record:
- Dashboard UID/name, panel ID/title.
- Absolute time range with timezone.
- Environment, service, region, cluster, and route variables.
- Datasource name/UID and tenant if applicable.
- Screenshot or verbatim error text, scrubbed of sensitive data.

Next, widen the time range to a window known to contain data; check whether the panel carries a custom relative time override.

### 12.2. Step 2 — Inspect the Actual Query

Open panel **Inspect → Query** or **Query inspector** per Grafana version and permissions. Check:
- Interpolated query after variables resolve.
- Selected datasource.
- Response status and backend errors.
- Query duration and returned series/frame count.
- Time range, interval/step, rate window.

If PromQL shows `service=~""` or a nonexistent label, fix variable selection. If backend returns 403, do not mistake it for zero traffic.

### 12.3. Step 3 — Compare Query Against Pre-Transform Data

Open **Inspect → Data** where supported and verify:
- Are frames or rows returned?
- Is the time field typed as time?
- Are value fields typed properly as numbers/strings?
- Do multiple frames carry mismatched schemas?
- Did a Filter/Join/Reduce transformation drop every row?
- Did field overrides or selection hide the series?

If raw data holds values yet the panel renders blank, do not blame the collector—audit visualization type and transformation chain.

### 12.4. Step 4 — Open Explore

Run the query in Explore with identical datasource and time range. Try:
1. Removing filters one by one.
2. Running a minimal metric/log stream selector.
3. Inspecting raw labels/attributes.
4. Widening the time window.
5. Checking raw records/samples before aggregation.
6. Cross-checking an independent source.

In multi-tenant environments, another user running Explore may hold different permissions. Compare only after aligning permissions and tenants.

### 12.5. Step 5 — Write a Measured Conclusion

Example conclusion:

> “Prometheus query succeeded yet returned zero samples for `http_requests_total` on service checkout over 10 minutes. Scrape target still reports `up=1`. Zero traffic is unconfirmed; next step is checking instrumentation and cross-checking gateway request counters.”

This separates **verified facts** (empty query, `up=1`) from **hypotheses** (instrumentation/traffic). Never assert unproven root causes.

## 13. Variables, Time Range, and Action Links

### 13.1. Variable Mismatches Are a Top Cause of No Data

Dashboards using `$service`, `$environment`, or `$cluster` return No data when:
- Selected value disappeared after deployment.
- Variable options are stale or chained variables broke.
- Multi-value variables sit inside equality (`=`) matchers.
- Label names differ between Prometheus, Loki, and Tempo.
- All regex value mismatches expectations.

PromQL example with Multi-value variable:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

When single-select is enforced and exact matches are guaranteed, `service="$service"` can work. Never mix styles without checking Preview values and interpolated queries.

### 13.2. Never Assume Cross-Signal Label Names Match

| Concept | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | `service` | Possibly `service_name` | `resource.service.name` |
| Environment | `environment` | Possibly `env` | Resource attribute |
| Cluster | `cluster` | `cluster` if set by pipeline | Resource attribute |
| Trace ID | Rarely a metric label | Log field if instrumented | Trace attribute |

Use standardized datasource/correlation mappings. Never copy Prometheus matchers directly into LogQL/TraceQL unverified.

### 13.3. Links Preserve Filters and Time Range

Example URL to a service detail dashboard:

```text
/d/service-detail-uid/service-details?var-service=${service:percentencode}&var-environment=${environment:percentencode}&from=${__from}&to=${__to}
```

This is an **example only**; replace UID and slug with real dashboard identifiers. Verify time range carries over, special characters URL-encode safely, and viewers hold access to the target. For row/field Data links, pick built-in field variables from the UI and preview the generated URL rather than assuming a `service` field always exists.

### 13.4. Links When Field Data Is Absent

Important catch: **Data links bound to series/rows have nothing clickable when a panel returns 0 rows**. Therefore, No data troubleshooting needs **always-visible dashboard links or Text panel links**. Never depend solely on clicking a chart point when the chart itself may be empty.

### 13.5. Links to Explore and Runbooks

Use action-descriptive link names:
- “Open metric in Explore”.
- “Check scrape target health”.
- “Open logs for this service”.
- “View traces for same time range”.
- “Open missing-telemetry runbook”.

Avoid vague “Click here” links. Account for Viewer permissions when users lack Settings/Connections access: guide them to contact the owning team rather than telling them to reconfigure datasources.

## 14. Short Runbook Linked to Blank Panels

Structure runbooks along observation → hypothesis → check → action → escalation.

### 14.1. Runbook Template

```markdown
# Panel [name] has no data

**Scope:** Dashboard, panel, datasource, service, and time range.
**Expectation:** Should this metric/log/trace always emit?
**Symptom:** Zero / No data / Query error / Stale.

1. Verify time range and variables.
2. Open Query inspector; record query and errors.
3. Run query in Explore.
4. Check scrape/ingest/retention and independent sources.
5. If lacking permissions, contact owner instead of editing configs.

**Do not assume:** No data does not default to 0 or OK.
**Owner:** [responsible team]
**Escalation:** [verified channel/contact]
```

Fill all bracketed placeholders before publishing. Never ship fake contact channels that send on-call to the wrong team.

### 14.2. Troubleshooting Decision Tree

```mermaid
flowchart TD
  A["Panel empty"] --> B{"Query error?"}
  B -->|Yes| C["Inspect Query inspector / permissions / backend"]
  B -->|No| D{"Series/rows visible in Explore?"}
  D -->|Yes| E["Check frame, transforms, fields, panel type"]
  D -->|No| F{"Signs telemetry is sending?"}
  F -->|No/unclear| G["Check collector, scrape, ingestion, inventory"]
  F -->|Yes| H["Check time range, labels, sampling, retention"]
  C --> I["Document evidence and escalate"]
  E --> I
  G --> I
  H --> I
```

### 14.3. Every Step Must Define Verifiable Outcomes

Instead of “Check scrape”, write “In Explore, run `up{job="checkout"}`: 1 = scrape succeeded, 0 = scrape failed, no series = verify discovery/time range; if expected targets are missing, inspect target management.”

Instead of “Check logs”, write “Drop severity filter, keep service/environment, widen by 30 minutes; if still empty, check log shipper and tenant.”

Instead of “Check traces”, write “Filter `resource.service.name`, widen time range; check sampling and Tempo retention before concluding zero requests.”

## 15. Accessibility, RBAC, and Provisioning

### 15.1. Accessibility

- State status in words; never rely solely on red/green or icons.
- Maintain contrast across light/dark modes.
- Use question-based titles: “Why is checkout RPS empty?” beats “Data”.
- Keep heading/link hierarchy clean inside Text panels.
- Avoid walls of prose or unlabeled links.
- Test on small screens and zoomed browsers.

### 15.2. Viewing Permissions Differ from Remediation Permissions

Viewers may read dashboards without permission to edit datasources, open Explore in restricted setups, or query other tenants. Provide two branches in guidance:
1. **Viewers with query rights:** open Explore/Query inspector and inspect raw data.
2. **Viewers without query rights:** capture dashboard, panel, time range, and allowed error text; contact owner/ops team.

Never instruct users to bypass RBAC or copy credentials to “fix” No data.

### 15.3. Text/Links Must Never Store Secrets

Never place API keys, bearer tokens, private credentialed datasource URLs, user emails, PII, or sensitive trace payloads in Text panels, dashboard JSON, link URLs, or screenshots. Keep Markdown/HTML sanitization intact. Link internal docs using authorized URLs.

### 15.4. Provisioning and Source of Truth

When dashboards provision from JSON/Terraform/API:
- Store Text panel content and descriptions in the source of truth.
- Verify provisioning sync does not overwrite UI tweaks.
- Keep dashboard UIDs and folder permissions stable.
- Deploy to staging/test before production.
- Reload dashboards and verify text, links, variables, and panel mappings.
- Keep edits scoped to authorized workflow files rather than modifying unrelated JSON artifacts directly.

### 15.5. Version/Edition Differences

Text visualization, field mappings, UI menus, RBAC, and Alerting vary across Grafana releases, OSS/Cloud/Enterprise, and datasource plugins. Teach **principles and verification points** rather than hardcoding static UI clicks.

## 16. Alerting on No Data/Error Differs from Panel Text

**Dashboard Text panels** help active viewers understand and handle blank panels. **Grafana Alerting** evaluates queries/expressions on schedules and routes notifications. Adding a Text panel never triggers alerts or pages anyone.

### 16.1. Defining Policies for No Data and Error

Grafana-managed alert rules handle three distinct outcomes:
- Valid query returning samples to evaluate thresholds.
- Valid query returning **No Data**.
- Query hitting **Error** or timeout.

Exact mapping of No Data/Error to alert state and notifications depends on Grafana version and rule settings. When configuring:
1. Determine whether the metric must always emit.
2. Decide whether scheduled No Data is expected or indicates pipeline failure.
3. Ensure query errors never silently resolve as Normal/OK.
4. Attach owner, severity, contact point, runbook, and context labels.
5. Test scrape loss, backend timeout, and low-traffic services in staging.
6. Avoid noisy alerts on batch jobs that legitimately go silent.

### 16.2. Never Equate Zero Traffic with No Data

A continuous public API may need alerts on sudden zero requests. The exact same rule causes false positives on nightly batch jobs. To detect unreachable services, rely on synthetic probes, gateway metrics, or clearly defined availability SLIs. `up=0` proves scrape failure only.

### 16.3. When the Backend Fails, Alert Queries Can Fail Too

If an alert queries the very datasource experiencing an outage, it may transition to Error/No Data. Design independent monitoring for backend/notification health proportional to criticality. You cannot prove a backend is healthy using a query inside that dead backend alone.

### 16.4. Text Supplements Alerts, Never Replaces Notifications

Text panels should link to “No Data Runbook”, “Status Definitions”, and service ownership pages. Yet nobody looking away from Grafana sees a Text panel; paging and escalation belong to Alerting and operational workflows.

## 17. Quick Troubleshooting Matrix

| Symptom | Possible Cause | Inspection Step |
|---|---|---|
| RPS = 0, `up=1` | Zero traffic or stalled counter | Cross-check gateway / alternate counter |
| RPS No data, `up=1` | Wrong metric/labels/time range or instrumentation | Run minimal selector in Explore |
| RPS No data, `up=0` | Scrape failure | Inspect target/exporter |
| RPS No data, `up` also missing | Broken target discovery/labels or datasource | Check expected inventory |
| Series has gaps | Uneven scrape/ingest, null/step | Inspect Data, timestamps |
| Stat shows dash | Null, reduce, No value, or empty frames | Test null field vs. empty query separately |
| Text panel always visible | Markdown Text is static | Keep instructions compact and always ready |
| Text skips HTML | Sanitization or mode | Stick to safe Markdown |
| Value mapping ignores No data | No field exists to map | Check whether query returned frames |
| Time series bridges scrape outage | Connect nulls / interpolation | Render gaps or show freshness |
| Table blank while Explore has rows | Bad Join/Filter/Reduce | Inspect each transformation step |
| Loki blank, HTTP metrics healthy | No logs, filter/shipper/retention | Remove severity filter |
| LogQL parser returns zero rows | Field/JSON schema mismatch | Inspect raw log lines |
| Tempo blank, RPS rising | Sampling, tracing, ingest, retention | Run minimal service query |
| Service Graph blank, traces exist | Missing graph metrics/datasource link | Check generator and metrics backend |
| Only new service blank | Label rename/instrumentation | Check actual service identity |
| Viewer sees No data, Editor sees data | RBAC/tenant mismatch | Audit permissions |
| Last 5m blank, Last 1h has data | Coarse scrape, scheduled job, insufficient rate samples | Check time range/window |
| Query timeout on long range | Too many series / heavy query | Narrow labels/time, optimize |
| All tiles green during datasource outage | Misconfigured zero-fill / No value | Remove fallbacks hiding missing data |
| Hourly job constantly flagged Stale | Freshness limit ignores workload cadence | Match schedule/heartbeat cadence |
| Guidance link fails to open | Wrong UID/URL/permissions | Test as Viewer |

### 17.1. Rapid Diagnosis Workflow

1. Record absolute time range, service, environment, and panel name.
2. Separate No Data from query error.
3. Open Explore with a minimal selector.
4. Confirm datasource, tenant, label names, and time range.
5. Check scrape/freshness or logs/traces pipelines.
6. If Explore shows data while panel stays empty, audit transformations and visualization.
7. Record evidence, hypothesis, owner, and next step.

### 17.2. UI “Fixes” That Mask Incidents

- Forcing No data to 0 without source verification.
- Coloring all empty values green.
- Connecting nulls continuously across scrape outages.
- Switching range to Last 24h solely to grab one stale sample.
- Dropping environment filters and accidentally mixing production with staging.
- Disabling HTML sanitization to run scripts.
- Granting broad Admin rights to Viewers just to read one datasource.

An honest dashboard beats an artificially green one every time.

## 18. Case Study: Three Checkout Panels Go Blank After Deploy

Suppose dashboard `checkout / production` shows:

| Observation | Value |
|---|---|
| Application RPS | No data in Last 15m |
| HTTP error percentage | No data |
| p95 latency | No data |
| Gateway request rate (independent source) | 145 req/s |
| Grafana Query inspector | Query succeeded with empty result |
| Text panel content | “Verify service labels and scrape health before assuming zero traffic” |

Values are **hypothetical training scenario data**, not live production metrics.

### 18.1. Correct Investigation Sequence

1. Capture absolute time range, service, and environment.
2. Open RPS Query inspector; confirm empty response rather than 403/timeout.
3. Run metric selector in Explore, dropping route/method filters.
4. Query `up{job="checkout"}`; suppose it returns 1 (scrape succeeds).
5. Query live labels; suppose the new `service` label is `checkout-api`, no longer `checkout`.
6. Confirm dashboard variable is sending `service=checkout`.
7. Cross-check gateway 145 req/s and deployment annotation.
8. Update metric contract/variable mapping carefully; never widen query blindly to all services.
9. Reload and confirm RPS, errors, and latency return within the same scope.
10. Update runbook and post-deploy label-rename checks.

### 18.2. Measured Conclusion

> “RED panels returned empty because queries still filtered `service=checkout` while new series emit `checkout-api`. Prometheus scrapes succeed and the gateway still serves requests. This is a dashboard or instrumentation scope/naming mismatch; there is no evidence the application stopped serving requests.”

This conclusion rests strictly on evidence—unlike “Checkout down”, which data contradicts.

### 18.3. If Evidence Differed

- `up=0`: inspect target, exporter, and scraping.
- Missing `up`: inspect service discovery/inventory/labels and datasource.
- Gateway also shows zero RPS: verify another independent source before concluding zero traffic.
- Query returns 403: debug permissions/tenant rather than metric names.
- Explore shows rows while panel stays blank: inspect frames, transforms, field types, and reductions.
- Tempo empty while metrics show traffic: debug sampling/propagation/retention separately.

### 18.4. Role of Text Guidance

The Text panel did not auto-detect the label rename. It prevented on-call from **misreading a blank chart**, prompting them to open Explore and check independent sources. A well-placed note cuts time to diagnosis even without replacing telemetry.

## 19. Lab: Designing Production-Ready Empty States

### 19.1. Preparation

Needed:
- Grafana with a dashboard containing at least one Time series/Stat and one Text panel.
- Prometheus datasource with a Counter or Gauge metric.
- Edit access on a test dashboard or sandbox copy.
- Loki/Tempo if practicing multi-signal; otherwise mark those sections **NOT TESTED**.
- Never alter production alert policies, permissions, or ingestion pipelines in labs without approval.

### 19.2. Part A — Create Shared Guidance Block

1. Create or duplicate a test dashboard.
2. Add a Text visualization in Markdown mode.
3. Title it “If a panel has no data” with three steps: verify time range, variables, Explore.
4. Add a placeholder runbook link in sandbox, then replace with an approved internal page.
5. Save dashboard and reload.
6. Confirm Text panel renders legibly on small screens.
7. Open as Viewer to verify links are not unexpectedly blocked.

### 19.3. Part B — Distinguish Zero from Missing

1. In Explore, run a query for an active metric returning valid 0; save evidence.
2. Write a query with a label value guaranteed absent in the test dataset.
3. Observe panel rendering when query returns an empty vector.
4. Compare against valid 0.
5. Test Standard options **No value** where supported.
6. Test whether it applies to both null fields inside a frame and 0-frame queries.
7. Never force either case to “OK”.
8. Record exact display behavior for your Grafana version.

### 19.4. Part C — Verify Scrape Health

1. Query `up` with a real Prometheus target label.
2. Explain values 1, 0, and missing series.
3. Test `absent_over_time(up{job="example"}[10m])` with a valid test job name.
4. Note explicitly that `absent_over_time` returning 1 means missing samples, not service down.
5. Check time range and target inventory if available.
6. Never disable production scrapes to simulate missing data.

### 19.5. Part D — Audit Transformations

1. Take a Table/Stat panel with working query data.
2. On the test dashboard, add a filter transformation dropping rows matching a specific value.
3. Observe the panel going blank even though Explore shows data.
4. Open Inspect Data and inspect frames, fields, and transform order.
5. Remove or adjust the filter so data returns.
6. Document this as a presentation/transform error, not an ingest outage.

### 19.6. Part E — Loki/Tempo (If Available)

With Loki:
1. Run a simple log stream selector.
2. Add an ERROR filter and observe empty rows if none match.
3. Drop filter, widen time range, inspect live labels.
4. Separate zero matching logs from query errors.

With Tempo:
1. Run TraceQL for a verified service.
2. Narrow and widen the time range.
3. Add duration/status filters, then strip them back.
4. Document sampling/retention caveats rather than inferring zero requests.

### 19.7. Part F — Links and Permissions

1. Add a dashboard link from the Text panel.
2. Pass service/environment/time range if applicable.
3. Test a service name containing dashes, spaces, or special characters to check URL encoding.
4. Confirm Viewer opens destination dashboard and underlying datasources.
5. Where Viewer lacks rights, add an owner-contact escalation path.
6. Save/reload; if provisioned, verify source-of-truth and readback.

### 19.8. Part G — Edge-Case Testing

| Test | Expected Outcome |
|---|---|
| Valid zero value | Shows 0 or meaningful zero state, not No data |
| Null field inside populated frame | No value/mapping renders per panel behavior |
| Query returns empty vector | Guidance refuses to mark OK |
| Query syntax error | Shows/explains Error, never says zero traffic |
| Overly short rate window | Check sample count and scrape interval |
| Multi-value variable | Interpolated query matches properly |
| Zero logs under filter | Drop filter and inspect raw stream |
| Unsampled traces | Check sampling/retention, never claim zero requests |
| Transformation drops all rows | Caught in Inspect Data |
| Viewer denied target access | Link/permissions fixed or escalation path provided |
| Sanitized HTML | Accept safe Markdown, never disable sanitization |
| Stale metric | Freshness/absence caught or marked Unknown |

### 19.9. Evidence Handover

Lab deliverables should include:
- Dashboard with Text panel and at least two metric panels.
- Panel descriptions defining metrics and No data behavior.
- Working runbook/Explore links.
- Captures or notes for four states: zero, missing, error, stale (or marked untested).
- Table of tested queries/filters and outcomes.
- Viewer-role verification or marked NOT TESTED.
- Open action items pending owner/permission changes if needed.

## 20. Acceptance Criteria

| ID | Pass Condition |
|---|---|
| **AC-01** | Accurately distinguishes 0, null, No data, Error, Stale, and N/A |
| **AC-02** | Text panel states what is certain, possibilities, and next steps |
| **AC-03** | Never claims Text panels auto-hide/show based on other queries |
| **AC-04** | Panel description defines metric/unit/scope and No data meaning |
| **AC-05** | Value mappings never turn missing series into OK |
| **AC-06** | Time series never silently bridges critical telemetry gaps |
| **AC-07** | Variables/time range and Explore verification steps are clear |
| **AC-08** | Query inspector and Inspect Data used to isolate layers |
| **AC-09** | `up` understood as scrape health, not SLO |
| **AC-10** | `absent_over_time` understood as missing samples |
| **AC-11** | `or vector(0)` not used to mask telemetry loss |
| **AC-12** | Loki empty results distinguished from query errors |
| **AC-13** | Tempo empty results explained alongside sampling and retention |
| **AC-14** | Empty Service Graph not assumed to mean zero dependencies |
| **AC-15** | Dashboard links work even without clickable field data |
| **AC-16** | Links pass service/time range and were tested as Viewer |
| **AC-17** | Permissions, sanitization, and zero secrets/PII verified |
| **AC-18** | Provisioning source-of-truth/readback verified where applicable |
| **AC-19** | Alerting No Data/Error has explicit policies rather than defaulting OK |
| **AC-20** | Lab records evidence and marks unrun steps NOT TESTED |

## 21. Pre-Publish Dashboard Checklist

### 21.1. Data Semantics

- [ ] Dashboard separates zero, No data, error, and stale.
- [ ] No data is never auto-converted to 0/OK.
- [ ] “Not applicable” is kept distinct from “missing telemetry”.
- [ ] Service/environment/time range labels stay consistent.
- [ ] `up` metric explained accurately as scrape health.
- [ ] Critical targets have a way to verify against expected inventory.
- [ ] Freshness thresholds match scrape intervals and workloads.
- [ ] Log silence and trace sampling are not treated as healthy evidence.

### 21.2. Text and UX

- [ ] Text panel concisely guides handling of blank charts.
- [ ] Messages state verified facts before hypotheses.
- [ ] Direct action paths exist: Explore, Query inspector, runbook, or owner.
- [ ] Wording avoids asserting unproven root causes.
- [ ] Panel descriptions state metric name, unit, scope, and caveats.
- [ ] Text panels do not promise unsupported auto-visibility from other queries.
- [ ] Zero displays as a valid observation.
- [ ] Unknown states are never colored green as OK.
- [ ] Null connection never hides critical gaps.
- [ ] Guidance reads cleanly on screen readers, light/dark themes, and mobile.

### 21.3. Links and Governance

- [ ] Links do not depend solely on rows/points when panels can be empty.
- [ ] Dashboard/runbook links point to real addresses, not placeholders.
- [ ] Variables and time ranges propagate properly during investigation.
- [ ] Viewers have required access or a clear escalation path.
- [ ] Zero tokens, secrets, PII, or unsafe HTML in text/URLs.
- [ ] Provisioning source-of-truth stores accurate text/descriptions.
- [ ] Tested Save/reload and Viewer-role rendering.
- [ ] Alerting No Data/Error policies configured separately where applicable.
- [ ] Each check carries explicit PASS/FAIL/NOT TESTED evidence.

## 22. Self-Check Questions

1. Why cannot No data automatically mean the service is healthy?
2. How does zero differ from null and No data?
3. Can a query error happen even while the backend holds valid data?
4. When is “no logs” an expected result?
5. In what ways can sampling leave a trace query empty?
6. When does a Text panel suit better than a panel description?
7. Does a Markdown Text panel automatically know when a Time series goes No data?
8. Why should guidance have three parts: facts, possibilities, actions?
9. Why is “Check configuration” poor guidance?
10. Roughly how many main steps belong in an empty-state message?
11. Why avoid green thresholds for missing data?
12. How does No value differ from value mappings?
13. When a query returns 0 frames, does a value mapping have a field to act on?
14. How can Connect nulls mislead about telemetry?
15. Why can a Table panel go blank due to a transformation?
16. Which error classes do Query inspector and Inspect Data help separate?
17. What does `up=1` tell you, and what does it leave unproven?
18. When `up=0` still emits samples, does `absent_over_time(up[10m])` report missing?
19. How can one missing target among several in the same job get hidden?
20. Why can `or vector(0)` make a dashboard falsely appear healthy?
21. Why can `rate()` return nothing when the time range is too short?
22. In what order should an empty Loki query be investigated?
23. Why doesn't counting ERROR logs equal counting failed requests?
24. When Tempo has traces yet Service Graph is blank, what could cause it?
25. How do service health and telemetry health differ?
26. Why isn't monitoring backend health solely from that backend independent enough?
27. Why do we need always-visible links when panels lack clickable points?
28. How can Multi-value variables break queries?
29. Why preserve time range when opening an investigation dashboard?
30. When a Viewer lacks Explore access, how should guidance adapt?
31. Why shouldn't HTML sanitization be disabled just for interactivity?
32. How do No Data and Error in Grafana Alerting differ from a Text panel?
33. Which fields belong in a runbook template?
34. For checkout after a deploy renamed its service label, what evidence is needed?
35. What determines whether a dashboard handles empty states safely before publishing?

## Key Takeaways

**An empty panel is not an application verdict.** It is a symptom spanning multiple layers: telemetry emission, pipeline, backend, query, data frames, transformations, visualization, and permissions. **Zero**, **No data**, **Error**, **Stale**, and **Not applicable** are separate states requiring separate wording.

**Text panels and panel descriptions** hold context, definitions, links, and runbooks. In standard Grafana, Markdown Text panels do not automatically detect query status on other panels. To surface dynamic state, write queries with clear semantics such as scrape/freshness checks and configure dedicated No Data/Error policies in Alerting.

**During investigation**, start with time range/variables, inspect Query inspector/Explore, compare pre-transform data against transformations, and cross-check independent sources. In Prometheus, separate `up=0`, absent `up`, and zero traffic rate. In Loki, verify labels/pipelines; in Tempo, account for sampling, propagation, and retention. Never use `or vector(0)` or value mappings to conceal lost telemetry.

**A helpful empty state** states verified facts, plausible causes, and next actions; provides always-visible links; fits Viewer permissions; protects security; and passes verification. Handling empty states well is core trustworthy dashboard engineering, not cosmetic decoration.

## References

- [Grafana Docs — Text visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/text/): Text panels, Markdown, and display limits.
- [Grafana Docs — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/): units, display names, no value, and field formatting.
- [Grafana Docs — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): data links, variables, and drilldown setup.
- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): filters, joins, and transformations affecting displayed data.
- [Grafana Docs — Explore](https://grafana.com/docs/grafana/latest/explore/): querying raw data when panels fail to render as expected.
- [Grafana Docs — No Data and Error alert states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/): handling No Data/Error in Grafana-managed alerts.
- [Grafana Docs — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/): dashboard/data source source-of-truth and declarative deployment.
- [Prometheus Docs — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `timestamp`, `absent_over_time`, `count_over_time`.
- [Prometheus Docs — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, and selectors.
- [Grafana Loki Docs — LogQL](https://grafana.com/docs/loki/latest/query/): filtering log streams, parsers, and metric queries from logs.
- [Grafana Tempo Docs — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): trace query conditions and dataset limits.
