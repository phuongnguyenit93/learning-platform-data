# Sharing Queries with Sufficient Time Range and Filters for Reproduction

During on-call operations, one responder might spot a sharp error-rate spike, filter logs by service, and open a related trace in Grafana Explore. Another responder gets a message saying “checkout is failing, check this dashboard,” only to open it and see everything looking normal. The two people are not necessarily looking at the same data: the link may keep a relative **Last 15 minutes**, drop `environment` or `region` filters, point to the wrong data source, or be opened after older data expired past retention.

Therefore, **sharing a reproducible query** means passing enough context for the recipient to know *what was asked of the system, where, over what time range, under which filter conditions, and what the initial outcome was*. A single URL suffices only if it actually encodes all of those details, the recipient holds access permissions, and the data still exists.

This lesson belongs to the **Explore and Drilldown** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources—using Explore, panels, variables, transformations, signal correlations, permissions, and provisioning for incident analysis. This lesson focuses on turning an individual investigation into **verifiable reproduction instructions** for teammates.

After this lesson, you will be able to:

- Distinguish dashboard links, panel links, Explore links, and trace links; know what metadata must accompany each type.
- Share queries with **absolute time ranges**, verified data sources, and confirmed filters.
- Distinguish dashboard variables, query labels, ad hoc filters, and query options that affect outputs.
- Guide recipients from metrics to logs and traces while preserving service, environment, region, and timestamp.
- Write a concise investigation record containing enough evidence for others to re-run queries and understand data limits.
- Diagnose why two people opening the same link see different results.

## 1. What makes a query “reproducible”?

A query is reproducible when recipients can **re-execute it under equivalent conditions** and judge how closely the output matches. That does not mean results stay identical forever: data can arrive late, labels can change, retention can expire, or outputs can shift due to recording rules, sampling, and backend versions. Always record both **context** and **what was observed**.

| Element to share | Example for checkout incident | Risk if missing |
|---|---|---|
| **Target Grafana** | Instance, organization/tenant, or workspace | Recipient opens a different environment |
| **Data source** | Matching Prometheus UID, Loki UID, Tempo UID | Same query syntax reads a different backend |
| **Query** | PromQL/LogQL/TraceQL or trace ID | Exact executed conditions remain unknown |
| **Absolute time range** | 10:12–10:32 UTC on incident date | Relative link drifts to present time |
| **Filters** | `service=checkout`, `environment=prod`, `region=ap-southeast-1`, route | Views wrong request slice or service |
| **Query options** | Instant/Range, step, `rate` window, Max data points if relevant | Changes resolution, calculation window, and numbers |
| **Observed evidence** | Error rate peaked at 8%, timeout logs, sample trace | Nothing to compare against when verifying |
| **Data limits** | Scrape lag, log sampling, trace retention | Misinterpreting missing data |
| **Access permissions** | Dashboard/data sources/tenant rights for recipient | Link opens UI, yet queries get rejected |

For instance, a link keeping `service=checkout` while omitting `environment=prod` might show staging data instead. A query with exact filters using `now-15m` will inspect a totally different window an hour later.

### Handover-ready investigation flow

```mermaid
flowchart TD
    A["Spot anomaly on dashboard"] --> B["Lock time range and filters"]
    B --> C["Open Explore with right data source"]
    C --> D["Record query + query options + result"]
    D --> E["Generate link via Grafana"]
    E --> F["Test link in recipient context"]
    F --> G{"Same data and scope?"}
    G -->|Yes| H["Send link + observation summary + limits"]
    G -->|No| I["Check time, variables, UID, permissions, retention"]
    I --> C
```

Not every incident needs a long report. Still, **anything that alters the queried dataset** must be preserved in the link or stated explicitly in text.

## 2. Picking the right link type for the question you are sharing

Grafana offers several navigation paths. Button labels and URL structures change across versions, so prefer Grafana's built-in **Share/Copy link** actions rather than hand-crafting complex URLs.

| Link type | Best when | What to verify |
|---|---|---|
| **Dashboard link** | Others need the big picture across multiple panels | Dashboard UID, time range, variables, panel overrides |
| **Panel link / data link** | Starting from one metric point or Table row for drilldown | Series/row labels, timestamp, target dashboard/Explore |
| **Explore link** | Re-running a detailed query, tweaking filters, or inspecting raw logs | Data source, query, time range, query type/options |
| **Trace link** | You have a Trace ID and want to inspect the waterfall | Tempo data source, trace ID, retention, permissions, and tenant |
| **Snapshot or screenshot** | Need to capture visual results at a moment in time | Historical evidence only; does not prove live queries update |

A **snapshot** preserves displayed data without needing the original data source online, yet it cannot replace the live query and data source when the goal is **re-execution**. A standalone screenshot likewise hides uncaptured filters or off-screen time ranges.

**Sharing workflow in Explore:** pick the data source, configure time picker and query, verify data, then use **Share** to copy the appropriate link if supported by your version. Test the generated URL in a tab/session matching the recipient's permissions. Explore URL structures have evolved across Grafana versions and can contain encoded query state; avoid hand-assembling state objects without a specific technical reason and testing.

If your deployment enables **short links**, they are instance-managed URL shortcuts per configuration. Short links do not grant data source read access, do not extend retention, and may not be appropriate outside your organization.

## 3. Locking time: relative vs. absolute ranges

This is the most common reason two people see different numbers from the exact same link.

### 3.1. Relative time ranges

For example, `Last 15 minutes` or `now-15m to now` means **15 minutes prior to when the link is opened/evaluated**. Relative links suit live monitoring dashboards, not standalone reproduction of past incidents.

Suppose an alert fires at **10:20 UTC**, and Person A sends a `Last 15 minutes` link at 10:25. Person B opens it at 11:30 and views 11:15–11:30. The query itself stays valid while **the investigated window moved away**.

### 3.2. Absolute time ranges

To reproduce an incident, set **From** and **To** to concrete timestamps, such as:

```text
Incident date: 2026-12-07
Timezone: UTC
From: 2026-12-07 10:12:00 UTC
To:   2026-12-07 10:32:00 UTC
```

These timestamps are illustrative, not live production records. In incident reports, write explicit timezone-aware ISO 8601 strings like `2026-12-07T10:12:00Z` and `2026-12-07T10:32:00Z`. Explicit timezones prevent colleagues in different regions from confusing UTC with local time.

Grafana may encode `from`/`to` in dashboard links and internal state parameters in Explore URLs. Dashboard epoch values typically use **milliseconds**, though you should verify the exact URL emitted by your Grafana version. Never guess Explore URL/JSON syntax from outdated screenshots.

### 3.3. Choosing a window with sufficient context

Do not clip tightly right around the error peak if responders need before/after context. For a 10:20 alert:

- 10:00–10:15: pre-incident baseline.
- 10:15–10:25: anomaly window.
- 10:25–10:40: recovery or continued behavior.

Document both the core window and an **extended window** if recipients need to correlate deployments, config edits, or ingest lag. When pivoting from metrics to raw logs, you can zoom tight around the peak while keeping the original window saved to return to.

### 3.4. Dashboard time is not always panel time

Some panels configure **Relative time**, **Time shift**, or query overrides. Sharing a dashboard showing a unified time picker does not guarantee every panel queried that exact absolute range. When sharing a finding from an overridden panel, explicitly state the range **actually used by that panel/query**.

In addition, queries may reference dynamic macros like `$__range`, `$__interval`, or `$__rate_interval`. Matching From–To alone may still yield slightly different values if panel width, step, and Min interval/scrape settings shift the calculation window. When exact numbers must be verified, record the interpolated query and query options too.

## 4. Sharing filters: variables vs. labels and ad hoc filters

Grafana dashboards often expose dropdowns like `service`, `environment`, `region`, and `route`. Those are **dashboard variables** injected into queries. Labels are attributes stored in backend telemetry, while **ad hoc filters** are extra UI filters supported by compatible plugins/data sources.

### Three filter layers

| Layer | Example | What to share |
|---|---|---|
| Dashboard variable | `$service = checkout`; `$environment = prod` | Variable names and chosen values, including Multi-value/All |
| Query selector/filter | `{service="checkout",environment="prod"}` | Final query or post-interpolation conditions |
| Ad hoc filter / UI condition | `region = ap-southeast-1` | Field name, operator, value, and scope; check if the link preserves it |

Two dashboards displaying the same `service=checkout` dropdown can still query differently if one targets Prometheus label `service` while Loki uses `service_name`. Verify the **actual query**, not just dropdown labels.

Example PromQL selector with variables:

```promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}",
  region=~"${region:regex}"
}
```

For reproduction, recipients need those variables, matching selections, and the same data source. When generating dashboard links, enable options like **Include current template variable values** (depending on link type/version). With multi-select values, inspect how Grafana encodes and interpolates regex matchers.

If **All** is chosen, ask immediately: does All mean **every currently active value**, or a custom regex? Available values change whenever a new region or service spins up. For permanent incident reports, list which groups were active or save the interpolated query at investigation time.

### Data links from a point or row

In Table or Time series panels, a data link can pull labels/fields from **the clicked point** into the target URL. On a row with `service=checkout` and `region=ap-southeast-1`, the link should forward both values plus environment and time range.

Navigation variables exposed by Grafana in data links can include time context or field labels, though **exact syntax depends on link placement and version**. Use the data link editor, inspect the URL preview, and click a real data point to test. Never assume every field exists across every panel type.

**Avoid high-cardinality labels as broad dashboard filters**: trace IDs or request IDs serve to open a single record/trace; filtering metrics by trace ID rarely returns data and risks huge cardinality costs if mis-instrumented.

## 5. Data sources and permissions: same query does not ensure same backend

One Grafana instance might host **Prometheus-Lab**, **Prometheus-Prod**, **Loki-Prod**, and **Tempo-Prod**. Each is an independent data source instance with its own UID, endpoint, authentication, or tenant.

Before sending a link, note:

- **Grafana base URL / organization or workspace:** are recipients in the exact same instance and org?
- **Data source name and UID:** which Prometheus/Loki/Tempo instance is active? Display names can change; UIDs reliably identify configurations.
- **Tenant or cluster:** is isolation enforced via token/header/proxy routing or namespace? Record non-sensitive identifiers only; never send tokens.
- **Recipient permissions:** do they have read rights for the dashboard, folder, and underlying data sources?
- **Retention:** will data in the incident window still exist when the recipient opens the link?

**A link is not an access pass.** Recipients may open a dashboard only to hit query errors from missing data source or tenant permissions. Seeing “No data” can also stem from security policies, so never jump to concluding no errors occurred.

When reporting outside your immediate team or organization, share only authorized details: internal URLs, environment names, log messages, trace attributes, or customer details can be sensitive. Never put credentials, tokens, session cookies, or personal data in URLs, screenshots, or evidence tables. URLs get logged in browser histories, proxy logs, and link-tracking tools.

## 6. Metrics example: packaging a reproducible PromQL query

Suppose you are investigating HTTP 5xx errors in `checkout` in production `ap-southeast-1`. The lab uses illustrative counter `http_requests_total` with labels `service`, `environment`, `region`, `route`, `status`. **These are example names**—replace them with real metrics/labels from your environment.

### 6.1. Query with explicit scope

```promql
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      region="ap-southeast-1",
      status=~"5.."
    }[5m]
  )
)
/
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      region="ap-southeast-1"
    }[5m]
  )
)
```

This returns error ratio by route on a **0.0–1.0** scale. Both numerator and denominator must share identical service/environment/region filters. Panel formatting can use **Percent (0.0–1.0)**; formatting displays numbers nicely without changing the underlying math.

For a recipient to reproduce:

1. Select the exact Prometheus data source UID.
2. Set the recorded absolute time range.
3. Run as a **Range** query for trends over time; note step or query options if comparing point-by-point.
4. Check returned series labels, apply the matching unit, and locate the peak timestamp.
5. If capturing a single point-in-time figure, explicitly specify **Instant** evaluation at that timestamp rather than accidentally relying on Reduce → Last.

Saving the **post-interpolation** query as above frees recipients from recreating your dashboard variables. That is ideal in incident reports, while keeping variables in the live dashboard link for interactive exploration.

### 6.2. When queries use time variables

A dynamic panel might use:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Grafana uses `$__rate_interval` in Prometheus queries to pick a `rate` window matching configured interval/scrape settings. Results viewed on a wider monitor or with different query options **may differ in granularity** even over identical time ranges.

When comparing an exact figure at a specific timestamp:

- Record the time range and chosen point timestamp.
- Record interval/step, the final interpolated `rate` window, and the raw query.
- Explain why a 5-minute or dynamic window was chosen.
- If an SLI requires a fixed window, use `[5m]` or the mandated fixed duration rather than expecting everyone's screen resolution to match.

### 6.3. One wrong filter alters the ratio

Suppose Person A filters `region="ap-southeast-1"`, while Person B omits `region` and queries global production. Both ask “is checkout failing?” yet evaluate **different request populations**. Never use a global aggregate line to dismiss an outage confined to one region.

If the denominator is 0 or data is missing, division can return undefined/NaN or empty series. Never interpret that as “0% errors”; recipients must check traffic and scrape health.

## 7. Logs example: preserving time range, labels, and request context

Suppose a metrics panel flags an error peak around 10:20 UTC. In Explore, pick **Loki-Prod** and run:

```logql
{service_name="checkout", environment="prod", region="ap-southeast-1"}
  |= "timeout"
```

This is a LogQL **log stream query** finding lines containing `timeout` across matching streams. Real labels and logging formats vary; copying queries blindly without checking `service_name` often yields empty results.

### What to share alongside LogQL

- The chosen absolute range, padded by a few minutes around metric peaks for late logs or surrounding events.
- Data source UID/tenant, label names, and verbatim query.
- Any display caps such as line limits, filters, or deduplication; UI outputs may show only a subset.
- A few representative timestamps/messages **scrubbed of sensitive data**.
- A Trace ID if present in logs, plus how to open it in Tempo.

Assuming JSON logs carry `trace_id`, you can refine:

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id = "0123456789abcdef0123456789abcdef"
```

The 32-character Trace ID above is illustrative only. This query works only when logs are valid JSON and the parser extracts `trace_id`. Never promote Trace ID into a high-cardinality stream label just to look up single requests; design instrumentation and metadata indexing thoughtfully.

**Do not infer:** “Zero timeout logs in 10 minutes” means zero HTTP errors. Loki may lag ingestion, the app may not log every failure, pipelines may drop lines, or logs/traces may lack correlation.

### Search results can change after sharing

Even with frozen time ranges and queries, logs can arrive late, expire via retention, or shift after pipeline fixes. Therefore record *sample events*, observed counts, and the query execution timestamp. When strict audit trails are required, use your organization's evidence-archival workflow; an Explore URL is not an immutable store.

## 8. Traces example: prefer a specific Trace ID once found

In Tempo, an illustrative TraceQL query finding traces with spans from checkout:

```traceql
{ resource.service.name = "checkout" }
```

Check TraceQL search and attribute availability against your running Tempo/Grafana versions. Trace search outputs depend on time range, sampling, retention, and search capabilities; zero matching traces does not prove requests never happened.

Once you have a **Trace ID** from logs or exemplars, a link directly to that trace reproduces far more reliably than a broad search query, provided the trace has not expired past retention and the recipient has access.

### Context bundle to attach to a trace

| Field | Purpose |
|---|---|
| Tempo data source UID and tenant | Ensures lookup hits the right backend |
| Trace ID | Opens the exact span tree for one request |
| Trace start time (UTC) and duration | Confirms the request belongs to the incident |
| `service.name` / environment | Aligns with metrics and logs for the right service |
| Slow/errored span, operation name | Explains why this trace was chosen as evidence |
| Known sampling/retention | Documents coverage boundaries and reopenability |

A trace showing `inventory/reserve` taking 2 seconds proves the execution path of **that request**. It is not enough to blame inventory for every checkout failure; cross-check multiple traces, dependency metrics, and matching logs.

### Keeping correlations intact across sources

Label names frequently differ across backends:

| Prometheus | Loki | Tempo |
|---|---|---|
| `service="checkout"` | `service_name="checkout"` | `resource.service.name="checkout"` |
| `environment="prod"` | `environment="prod"` | Environment resource attribute per instrumentation |
| `region="ap-southeast-1"` | `region="ap-southeast-1"` | Region resource/span attribute if present |

Your setup must define explicit mappings. When configuring Loki **derived fields** or Tempo **trace-to-logs/trace-to-metrics**, verify links carry the right data source UID, time variables, and actual attribute names. Never assume labels auto-correlate merely because they look alike in English.

## 9. Building data links so recipients never re-type filters

The less manual re-typing an investigation requires, the lower the risk of filter mistakes. Strong drilldown designs place links directly on problematic panels, series, or table rows.

### 9.1. Dashboard → detail dashboard

From a checkout overview panel, link to a per-route detail dashboard. Configure the link to pass:

- **Current time range**, e.g., via **Include current time range** if supported.
- **Current template variable values**, such as `service=checkout`, `environment=prod`, `region=ap-southeast-1`.
- The clicked series or row's `route` value, if the link extracts labels from the clicked point.

In dashboard URLs, target variables typically appear in the query string as `var-<variable-name>`. Illustrative structure:

```text
https://grafana.example.test/d/checkout-detail/checkout-detail
  ?from=<epoch-ms>&to=<epoch-ms>
  &var-service=checkout
  &var-environment=prod
  &var-region=ap-southeast-1
```

This is a **structural example to read**, not a live URL: line breaks, placeholders, and URL encoding must be handled properly by Grafana. Let Grafana's link editor build and verify the URL rather than pasting this template verbatim.

### 9.2. Metrics → Loki Explore

From an error-rate peak or route row, the ideal link opens Loki Explore over the exact same window with matching `service_name`/`environment`/`region` filters.

Because Explore URLs encode data source, query, and layout state in formats that can evolve, a maintainable workflow is:

1. Build and test the target Loki query in Explore with real data and time range.
2. Use Share to inspect the URL structure Grafana generates.
3. To make links dynamic per row/series, configure link/variable interpolation supported by your version and **verify the final URL**.
4. Click from a real labeled data point and confirm the target receives service, environment, region, and time range.
5. Document any fields that cannot pass automatically so recipients know what to adjust.

Avoid “roughly picking the time range again” during short incidents. Being off by a couple of minutes can cause recipients to miss crucial logs or traces.

### 9.3. Loki → Tempo

When logs include `trace_id`, configure a **derived field/internal link** on the Loki data source to open Tempo; for JSON logs, IDs can come from parsed fields or line matches depending on setup. Verify:

- Is `trace_id` actually instrumented and written to logs?
- Does regex/field extraction capture **only the clean ID** without extra characters?
- Does the Tempo data source UID point to the instance holding those traces?
- Does the link successfully open traces within retention?

A static URL pointing to Tempo without passing the Trace ID fails the goal of drilling down to a specific request.

### 9.4. Tempo → metrics or logs dashboards

Trace views can expose shortcuts to logs/metrics when supported and configured. Navigating between services must keep the right resource name, environment, and span-aligned time window. If a trace from `checkout` calls `inventory`, recipients need to know whether the target dashboard filters **checkout or inventory** to avoid blaming the wrong service.

## 10. Sharing queries while preserving how to read results

Two users running identical PromQL, time ranges, and data sources can still observe different outputs because of **query options** or panel-level processing.

### 10.1. Instant, Range, step, and calculation windows

| Setting | Effect on output | What to record at handover |
|---|---|---|
| **Instant** | Single evaluation at a specific timestamp | Evaluation timestamp and value |
| **Range** | Multiple evaluations spaced by step across From–To | Time range, step/resolution |
| `rate(metric[5m])` | Each point looks back 5 minutes | Window width and scrape cadence |
| `rate(metric[$__rate_interval])` | Window interpolated by Grafana config | Effective rate interval value |
| Panel transformations | Can join/reduce/filter/reshape results | Applied transformations and order |
| Field options | Alters unit or formatting | Unit and key thresholds when interpreting values |

For example, **Mean of per-minute error rate** differs from **total errors divided by total requests over 20 minutes** whenever traffic varies. Sharing “5%” without stating the window, aggregation, and denominator leaves others unable to verify it.

A chart using a 1-minute `rate` window can peak higher than the same data with a 15-minute `rate` window. That is not necessarily a query error; each answers a question at a different timescale.

### 10.2. Transformations and display limits

Suppose a Table panel runs query A for requests/s and query B for errors/s, then applies **Join by field** and **Add field from calculation** to compute an error-rate column. An Explore link carrying only A and B **will not reproduce the computed column** if transformations live solely in the panel.

When the goal is reproducing **a number shown on a panel**, record:

- Query Ref IDs A/B/C and each query's data source.
- Grafana expressions if used, e.g., Math `$B / $A`.
- Transformations used to join, reduce, calculate, sort, or filter.
- Display unit, formatting, and null/No data settings.

If a calculation defines a core SLI, consider computing it directly in the backend query rather than relying purely on presentation logic inside dashboard JSON.

### 10.3. Sampling, retention, and late-arriving data

Metrics scrape periodically; logs may hit line limits in Explore; traces may cover only sampled requests. Re-running an older window can return extra logs/traces if late data lands, or fewer once retention expires. Hence:

**Reproducing a query ≠ guaranteeing immutable results.** When exact comparison matters, record when the query ran (e.g., `2026-12-07T10:40:00Z`) alongside authorized representative values/messages.

## 11. Scenario exercise: handing over a checkout incident

**Illustrative scenario:** at 10:20 UTC on Dec 7, 2026, `checkout` error rate in production `ap-southeast-1` jumped from 0.3% to 8%; p95 latency also climbed. Person A found multiple `inventory timeout` logs and a trace showing an unusually long `inventory/reserve` span. You need to help Person B verify the findings.

### Person A's investigation path

1. Open the checkout health dashboard and **lock** the range `2026-12-07T10:00:00Z` to `2026-12-07T10:40:00Z`.
2. Select `service=checkout`, `environment=prod`, and `region=ap-southeast-1`. Note impacted routes, e.g., `POST /orders` if confirmed by data.
3. Open the error-rate panel in Explore on Prometheus-Prod. Record the interpolated query, Range mode, `rate` window, and step.
4. At the 10:20 peak, open Loki-Prod with the same window (or a reasonable tighter window); record the LogQL and sample timestamps of timeout logs.
5. From a log with a trace ID, open Tempo-Prod; record the Trace ID, start time, slow spans, and dependencies.
6. Copy Grafana-generated links at each step; **re-test opening them** from a session/role matching the recipient's permissions.
7. Send Person B both the links and a short report stating what was observed and what remains unverified.

### What Person B must verify

| Check | Expected outcome |
|---|---|
| Grafana instance and data source UIDs | Match environment used by Person A |
| Time range | Identical absolute From–To and timezone |
| Variables/filters | Service, environment, region, and route intact |
| PromQL | Same metric, numerator/denominator, `rate` window |
| Loki | Queries logs over exact window and stream |
| Tempo | Opens Trace ID if still within retention and permitted |
| Output | Locates same error spike/records or notes exact discrepancies |
| Limits | Accounts for sampling, retention, ingest lag, and permissions |

**An inadequate handover:** “Checkout is failing badly, check the dashboard.” Missing time, source, and filters.

**A reproducible handover:** “Dec 7, 2026, 10:00–10:40 UTC, Prometheus-Prod, `service=checkout`, `environment=prod`, `region=ap-southeast-1`. Query 5xx/total using `rate(...[5m])` by route; peak error ratio ~8% at 10:20. Loki-Prod in the same window shows `inventory timeout` logs; attached trace ID opens in Tempo-Prod showing slow `inventory/reserve` span. Corroborating evidence, root cause not yet confirmed. Attached three verified Grafana links, verbatim queries, and known retention/sampling notes.”

The recipient has everything needed to verify, and can report **specific, explained differences** if underlying data shifted.

## 12. Reproducible query handover template

Use this structure in incident docs, tickets, or authorized internal channels. No separate file is needed during practice; fill it directly in your report.

```text
Finding title:
Observation timestamp (ISO 8601 + timezone):
Grafana instance / organization:
Investigation goal (question to answer):

Absolute time range:
  From:
  To:
  Timezone:

Sources and access:
  Prometheus data source name / UID:
  Loki data source name / UID:
  Tempo data source name / UID:
  Environment / tenant / cluster (no secrets):

Filters / variables:
  service:
  environment:
  region:
  route / operation:
  ad hoc filters, if any:

Queries:
  Verbatim PromQL and Ref ID:
  Verbatim LogQL:
  TraceQL or Trace ID:
  Instant / Range, step, rate window, panel overrides:
  Transformations / expressions affecting values:

Grafana-generated links:
  Dashboard:
  Explore metrics:
  Explore logs:
  Trace:

Observed evidence:
  Query execution timestamp:
  Values / charts / sample logs / related spans:
  Verified facts:
  Hypotheses needing follow-up:

Limitations:
  Sampling / retention / ingest delay:
  Recipient permissions / sensitive data:
  Unverified features or findings:
```

### Why include both links and text queries?

Links quickly restore **the exact UI and state**. Plain-text queries verify filter logic, distinguish interpolated values from template variables, and provide fallback recovery if old links break. A summary of observed values and timestamps helps recipients explain discrepancies caused by retention or late ingestion on re-runs.

**Never put tokens in this template**, and avoid pasting raw logs containing personal data. Even in permissioned ticketing systems, control who can view links and detailed traces per policy.

## 13. Common reproduction mistakes and fixes

| Symptom | Common cause | How to verify |
|---|---|---|
| Person B opens link and sees no spike | Link uses `now-15m`, so window drifted | Switch to recorded absolute From–To of the incident |
| Total errors differ despite same range | Wrong region, route, `All` selection, or environment | Compare interpolated queries and filters |
| Identical PromQL returns different point counts | Different step, Max data points, Min interval, or rate window | Check Query Inspector and query options |
| Explore opens right source yet logs are empty | Wrong `service_name` label, range, ingest lag, retention | Check labels, timestamps, and stream query |
| Dashboard shows ratio yet Explore only shows A/B | Ratio comes from Grafana expression or transformation | Copy Ref IDs, formula, and transforms; or compute at source |
| Trace link fails to open | Wrong UID/tenant/Trace ID, expired retention, missing permissions | Look up ID directly on the right source |
| Link opens a different dashboard | Wrong UID/slug/organization, dashboard modified | Check UID and instance; update link after provisioning |
| Sender sees data, recipient cannot | Data source/folder permissions or different account | Test using recipient's role; never share credentials |
| 10:20 timestamp in logs looks shifted 7 hours | Mixed up UTC and display timezone | Convert to ISO 8601 with explicit offset/UTC |
| Extra logs appear after link was sent | Late ingestion or fresh indexing | Record query execution time and new observations |
| Screenshot shows 0 while query returns No data | Transformation/fill-null or changed time range | Inspect raw data and panel settings |

Never assume “cannot reproduce” means the sender was wrong. Distinguish **query can no longer execute**, **query executes with different output**, and **recipient lacks permissions**. Each calls for a different fix.

## 14. Practice: sending a colleague a verifiable drilldown

### Preparation

Use a Grafana lab with Prometheus; add Loki/Tempo if available. If those sources are missing, complete the metrics portion and explicitly note skipped correlations. Do not trigger production incidents or use real customer data.

### Steps

1. Pick a lab service with live data and a time range containing an observable change.
2. On the dashboard, select an **absolute** time range, service, and environment. If region/route exist, pick one specific slice.
3. Open the panel in Explore and record data source type, UID, verbatim query, Instant/Range, step, and calculation window if relevant.
4. Generate a share link from Explore; reopen it and verify query/time range stay intact. Repeat with a dashboard link passing variables.
5. Intentionally switch the link to a relative range (in the lab) to demonstrate why results shift later.
6. With Loki (if present), build a log query for the same service/time. Record a sample log and target data source.
7. With Tempo (if present and holding a Trace ID), open the trace directly and test derived fields/links. If unavailable, document what instrumentation would be needed rather than inventing a Trace ID.
8. Fill out the handover template in Section 12 and have a peer (or test in an authorized session) reproduce it from the links.
9. Compare queries, filters, outputs, and limits on both sides; document any differences and their causes.
10. Mark **PASS** when the recipient loads matching data and explains the output, **PARTIAL** if only part reproduces, or **BLOCKED** if permissions or expired retention prevent verification.

### Passing standard

Someone else can answer **when the incident was observed, from which data source, using which query and filters, what the expected result is, and how far verification went**. Handover notes must state clearly whenever data is insufficient to conclude, without forcing the recipient to guess the environment or time range.

### Self-check questions

**1. Why is a `Last 15 minutes` link unsuitable as sole evidence for a past incident?**  
Because a relative window moves forward whenever opened. Absolute From–To timestamps are required.

**2. Does the same Grafana link guarantee the recipient sees identical data?**  
No. Permissions, data source UIDs, tenants, retention, sampling, ingest lag, and query options can still change results.

**3. Why is saving the post-interpolation query helpful?**  
It captures exact filters and calculation windows even if dashboard variables change or the original dashboard disappears.

**4. Is forwarding `service` from a metric link to Loki always enough?**  
Not necessarily. Loki may use `service_name`, requiring explicit label mapping alongside environment, time range, and the right data source.

**5. Given a Trace ID that Tempo reports not found, can you conclude the trace was never created?**  
No. The trace may have been sampled out, expired past retention, routed to another tenant, or linked wrongly.

**6. Why record both observed values and the query execution timestamp?**  
Data can arrive late, expire via retention, or shift after reporting; knowing when it ran explains discrepancies on re-execution.

## Key takeaways

**A well-shared query is a link bundled with verifiable context.** Always lock **From–To and timezone**, record **data source/UID, real query, variables, and filters**, verify **step, calculation window, and transformations**, keep the trail from **metrics to logs and traces**, and note **observed facts alongside data limits**. When recipients can open the exact view, re-run the exact question, and explain matches or differences, sharing genuinely advances incident investigation instead of merely forwarding a URL.
