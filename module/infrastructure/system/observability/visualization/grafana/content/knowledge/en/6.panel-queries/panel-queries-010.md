# Using Query Inspector to Verify Actual Requests and Responses

## Lesson objective

You build a Grafana panel with a Prometheus query that looks right, yet the dashboard displays **No data**. In Explore, a nearly identical query returns data. Changing colors, legends, or chart types rarely helps here; what you need to know is **what query Grafana actually sent, to which data source, with what time range and parameters, and what the backend returned**.

**Query inspector** lets you observe that information directly inside Grafana. Within this module on designing dashboards to analyze metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources, Query inspector bridges **query editor → request → response → data frames → transformations → panel**. It is a foundational skill when building panels, using variables, linking signals, working in Explore, or verifying backend connectivity.

After this lesson in the **Panel Queries** chapter, you will:

1. Open Query inspector in both **panels** and **Explore**, knowing when to re-run queries via **Refresh**.
2. Interpret **Query, Stats, Data, JSON, and Error** tabs accurately per context and version.
3. Inspect **data source UID, refId, interpolated expression, time range, interval/step, max data points, query type**, and backend responses.
4. Distinguish a **failed** query, a **succeeded-but-empty** query, data from the **wrong scope**, and a panel **failing to render** despite receiving data.
5. Diagnose PromQL, LogQL, TraceQL, and SQL examples while protecting sensitive details when sharing debug logs/JSON.

> **Core mindset:** Do not read only the expression sitting in the editor box. Cross-check the **actual request** against the **actual response**, and then inspect data after panel processing steps.

---

## 1. Where does Query inspector sit in the data path?

```mermaid
flowchart LR
  A["Dashboard variables<br/>Time range / Query options"] --> B["Query editor<br/>A, B, C"]
  B --> C["Grafana prepares request<br/>interpolates variables & macros"]
  C --> D["Data source / plugin<br/>Prometheus, Loki, Tempo, SQL..."]
  D --> E["Backend returns response<br/>data / metadata / error"]
  E --> F["Grafana data frames<br/>fields and rows"]
  F --> G["Transformations / expressions<br/>if configured"]
  G --> H["Visualization<br/>time series, table, logs..."]
  C -.-> I["Query inspector<br/>Request"]
  E -.-> J["Query inspector<br/>Response"]
  F -.-> K["Inspector<br/>Data / JSON / Stats"]
  G -.-> L["Panel inspect<br/>verify displayed data"]
```

This diagram illustrates **conceptual stages**; inspector layout can vary between Grafana versions and individual plugins.

Query inspector lets you inspect what Grafana **receives from the data source** and what the panel **consumes**. Keep two key limitations in mind:

- Inspector **does not necessarily show the exact final HTTP packet sent by the Grafana server upstream**. Many plugins go through proxies/backends, spawn sub-requests, or invoke proprietary APIs; Inspector typically shows the request/response at Grafana's plugin layer plus plugin-reported metadata.
- Inspector **does not replace** Prometheus/Loki/Tempo server logs, SQL execution plans, cloud API diagnostics, or browser network traces when deeply debugging network faults, caches, or permissions.

### Distinguishing observability debugging tools

| Tool | What it answers | What it does not prove on its own |
|---|---|---|
| **Query editor** | What did the author write, which query type and data source? | What values variables/macros expanded to at runtime |
| **Query inspector → Query** | How Grafana sent/received query payloads at the plugin layer | Every downstream network hop to the database/cloud API |
| **Query inspector → Stats** | Timing stats, query count, rows/frames, or plugin-reported metrics | Pure backend CPU time without dedicated backend metrics |
| **Query inspector → Data/JSON** | Returned query data, fields, labels, timestamps; frame schema | That an empty panel means the backend has zero samples |
| **Panel transformations** | Post-query data reshaping steps | That raw telemetry in Prometheus/Loki/Tempo was altered |
| **Explore** | Run an isolated test query to narrow down bugs | That time range/step/variables exactly match the panel |
| **Backend logs/diagnostics** | Ingestion errors, permissions, sampling, timeouts, query engine | Grafana panel settings or display overrides |

## 2. Opening Query inspector and reading its tabs

### 2.1. Inside a dashboard panel

Depending on version and permissions, there are two common paths:

1. Open the dashboard containing the target panel.
2. Open the **panel menu** (usually via panel title or three-dots icon) and select **Inspect → Query**. In some UIs, this appears under **Inspect** with a Query tab.
3. Alternatively, enter **Edit panel** and click **Query inspector** inside the query editor area.
4. Click **Refresh** inside the inspector to re-send the request and capture a live response.
5. Record data source, final query, time range, errors, sample counts, and raw data, then compare with the panel.

In some setups, inspector access or panel editing may be restricted by role permissions. Navigation paths and tab names vary across Grafana versions and panel types; look for the equivalent **Inspect** or **Query inspector** action.

### 2.2. Inside Explore

1. Open **Explore**.
2. Select the target data source and run the test query.
3. Click **Query inspector**; the UI typically opens an inspector pane below.
4. Inspect tabs and re-run with **Refresh** when testing current conditions.

Explore is especially useful for bypassing a panel's transformations and field overrides to examine pure query output. Still, intentionally reproduce **the exact same data source, tenant, time range, labels, variables, and query options**; changing even one condition can change output.

### 2.3. Common tab meanings

| Tab / section | What to look for | When to use |
|---|---|---|
| **Query** | Request and response, processed query text, timestamps, plugin metadata; includes **Refresh** and copy | To see exact sent request and backend response |
| **Stats** | Query duration, processing duration, query/row counts, and other available stats | When a panel is slow or data volume looks off |
| **Data** | Result tables/series, columns/fields, timestamps, raw or formatted view | When a panel is blank or values/units look wrong |
| **JSON** | Data/frame JSON; Explore may offer sources like **Panel data** or **DataFrame JSON (from query)** | To inspect schema, metadata, labels, and raw values |
| **Error** | Execution error messages; usually appears when an error occurred | When backend/plugin reports an error |
| **Panel error/notice** | Warning/error banner attached to the panel | When panel shows an error icon with unclear cause |

Not every tab or button exists in every version, data source, or context. Some plugins return non-time-series structures, and not all statistics are emitted.

**The Data tab** commonly lets you pick result frames, inspect tabular values, and export CSV. For logs/traces, Explore may allow exporting TXT or JSON in supported formats. **Formatted data** may already apply units/display transforms differing from **raw query results**; during value debugging, inspect raw values first before comparing formatting.

---

## 3. Repeatable request/response inspection workflow

For efficient troubleshooting, always gather the same baseline context before making edits:

### Step 1 — Lock down panel context

Record dashboard/panel name, **data source UID**, absolute from–to timestamps, timezone, selected variables, query refIds (A/B/C), **Instant/Range** mode, Query options like **Min interval, Max data points**, and any **Relative time/Time shift** overrides.

If the panel auto-refreshes, switch to an absolute time range or pause auto-refresh so two checks remain comparable. If a query hits streaming or volatile data, two Refresh runs may differ even with identical configuration.

### Step 2 — Inspect the request prepared by Grafana

Open **Query** and locate fields relevant to the plugin:

- **Target:** data source type/UID, endpoint/account/tenant, or source label if exposed.
- **Query:** PromQL, LogQL, TraceQL, SQL, or builder payload; **interpolated variables** and contextual macros.
- **Time window:** from/to in UTC or epoch timestamps (verify seconds vs. milliseconds).
- **Resolution:** interval, step, intervalMs, maxDataPoints, min step, or equivalent options.
- **Query mode:** instant/range, log lines/metric query, limit/direction, or format if supported.
- **RefId:** A, B, C to pair each request with its response, especially when a panel has multiple queries and expressions.

A single request payload can carry multiple queries. Match by **exact refId**; an error on query B does not mean query A failed.

### Step 3 — Read the response before blaming the panel

Ask in sequence:

1. **Did the request fail?** Are there error codes/messages/notices, auth/permission/network timeouts, or syntax parse errors?
2. **Did the response succeed but return empty?** Are there any frames, series, or rows? Empty is not equivalent to value `0`.
3. **Is data present yet wrong?** Do timestamps fall inside the range, do labels match service/namespace, are numeric/time field types valid, and are units and denominators accurate?
4. **Is data present yet the panel draws nothing?** Check visualization format, transformations, overrides, value mappings, hidden series, axes, and time fields.

### Step 4 — Compare data before and after processing

Use **Data** or **JSON** to inspect each result frame. If raw series have samples while the panel stays blank, check:

- **Transformations:** Filter fields by name, Join by field, Reduce, Organize fields, Convert field type, Group by, and their execution order.
- **Expressions:** An A/B math step may fail to match labels/timestamps and turn into null/No data.
- **Visualization:** Pick Time series when a time field exists, or suitable Table/Logs/Traces; remember Instant queries return a single timestamp.
- **Standard options:** Unit, Decimals, No value mappings, thresholds, colors, and field overrides can mislead viewers even when raw data is sound.

### Step 5 — Change one variable at a time and Refresh

Adjust data source, labels, time range, interval/step, or query expression one at a time; capture the **new request + new response** after each change. Changing multiple settings at once hides which edit fixed the issue.

### Step 6 — Verify on the real dashboard

A query working in **Explore** or **Edit panel** can still behave differently when shrunk on a dashboard: panel width alters interval/sampling; dashboard variables or time overrides may differ. Afterward, return to the dashboard, Refresh, and inspect that exact panel under live dimensions.

---

## 4. Reading a request JSON: illustrative values

A production Prometheus panel query A might look **similar** to the example below. This is **illustrative JSON for learning structure**, not a fixed API schema or a guarantee that every plugin emits identical fields.

Suppose the dashboard shows 10:00–10:30 (UTC+7), i.e., 03:00–03:30 UTC.

```json
{
  "from": "2026-12-08T03:00:00Z",
  "to": "2026-12-08T03:30:00Z",
  "queries": [
    {
      "refId": "A",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-prod"
      },
      "expr": "sum(rate(http_requests_total{job=\"checkout-api\",env=\"prod\",status=~\"5..\"}[4m]))",
      "intervalMs": 30000,
      "maxDataPoints": 600
    }
  ]
}
```

Focus on **field semantics**, rather than memorizing exact property names from a single version:

| Field | Meaning | Verification question |
|---|---|---|
| `datasource.uid` | Queried source | Is it hitting `prom-prod` instead of `prom-staging`? |
| `refId` | Query ID within panel | Am I debugging A or B? |
| `expr` | Actual runtime expression | Did `$job` and `$env` interpolate to expected values? |
| `from`/`to` | Query time window | Does it cover when the incident occurred? |
| `intervalMs` | Sampling interval / panel-driven resolution hint | Is it too small or too large relative to scrape interval? |
| `maxDataPoints` | Suggested/max data points for display (plugin-dependent) | Is the panel downsampling too aggressively? |

**Warning:** `intervalMs` here is not automatically identical to Prometheus `step` in every schema/query; read the exact field emitted by your plugin and consult plugin docs. Nor does `maxDataPoints` guarantee the response returns that exact sample count.

### Reading a data frame response

Simplified response example:

```json
{
  "results": {
    "A": {
      "frames": [
        {
          "schema": {
            "fields": [
              {"name": "Time", "type": "time"},
              {"name": "Value", "type": "number"}
            ]
          },
          "data": {
            "values": [
              [1796698800000, 1796698830000],
              [0.15, 0.24]
            ]
          }
        }
      ]
    }
  }
}
```

In this **illustrative** output, `Time` holds Unix epoch **milliseconds** and `Value` holds error **requests/second** from `rate(...)`. The two points `0.15` and `0.24` do not mean 15% or 24% errors. Computing an **error ratio** requires dividing by total request rate via another query or expression.

Live responses may use different `schema`, `meta`, label, frame name, error message, or JSON structures; read according to your actual data source and Inspector tabs without assuming Loki/Tempo/SQL mimic Prometheus.

---

## 5. Prometheus: macros, step, and No data

### 5.1. The query editor is not always the executed query

Suppose the query editor shows PromQL:

```promql
sum(
  rate(http_requests_total{
    job="$job",
    env="$environment",
    status=~"5.."
  }[$__rate_interval])
)
```

Runtime dashboard variables are:

- `job = checkout-api`.
- `environment = production`.
- Prometheus actually labels series `env="prod"`, **not** `env="production"`.

The interpolated request can contain an expression like:

```promql
sum(
  rate(http_requests_total{
    job="checkout-api",
    env="production",
    status=~"5.."
  }[4m])
)
```

If the request succeeds yet returns **zero series**, test a simpler selector in Explore over the same time range:

```promql
http_requests_total{job="checkout-api"}
```

Then inspect actual labels and check whether `env` holds `prod`. If so, fix the **variable mapping/config** or query label; never tweak Grafana units or colors to cure empty data.

### 5.2. `$__interval` and `$__rate_interval`

Grafana computes `$__interval` from time range, panel width, and query options; it governs **display resolution**, not necessarily Prometheus's actual scrape interval.

`$__rate_interval` is built specifically for Prometheus `rate()` and `increase()`. Under standard plugin configuration, it derives from interval and scrape interval; when scrape interval is configured accurately, it prevents overly short rate windows.

Example:

- Actual scrape runs every **60 seconds**.
- Data source config falsely declares a **15-second** scrape interval.
- Query inspector reveals `$__rate_interval` expanded to `1m`.
- Over many evaluation points, `rate(...[1m])` spans too few samples, producing **No data** or erratic spikes.

Fix **Scrape interval** in the Prometheus data source config to match reality, or configure an appropriate **Min step** per plugin recommendations. Re-open Query inspector to verify the window in the request grew appropriately. Avoid simply bumping `maxDataPoints` hoping `rate` will magically gain samples.

**Note:** Resizing a panel or switching from editor to dashboard view changes `$__interval` and `$__rate_interval`. Verify the **request of the actual panel in its final layout**.

### 5.3. Instant vs. Range

| Query type | Purpose | Common data shape | Misconception |
|---|---|---|---|
| **Instant** | Evaluate at a single timestamp | Vector at one timestamp / table or stat data | Thinking instant queries return a full time trajectory |
| **Range** | Sample across from–to and step | Multi-point time series | Too few steps or wrong range leaves sparse curves |
| **Both** if plugin supports | Emit both result types | Multiple result frames | Failing to distinguish each frame's purpose |

When a Time series panel shows no line, check query type before claiming Prometheus lacks data. An instant query's single point often fits a Stat panel better.

### 5.4. Denominators, labels, and missing series

```promql
100 *
sum(rate(http_requests_total{
  job="checkout-api", status=~"5.."
}[$__rate_interval]))
/
clamp_min(
  sum(rate(http_requests_total{
    job="checkout-api"
  }[$__rate_interval])),
  1e-9
)
```

This represents a **percentage** only when numerator and denominator cover the exact same request set and both carry valid data. Never infer `No data = 0%`: bad selectors or scrape failures can leave both sides empty. Test each term independently via refIds A/B or Explore and inspect each response to find which side is missing.

---

## 6. Loki: log queries, filters, limits, and time

Suppose a dashboard has a Logs panel with:

```logql
{service="checkout-api", environment="prod"} |= "timeout"
```

The panel is blank. Open Query inspector and verify:

1. Data source is indeed **Loki** for the target environment, and the right tenant if multi-tenant.
2. How `$service`/`$environment` interpolated into labels. Loki selects streams via **indexed labels** in the selector; JSON log body fields are not automatically stream labels.
3. Whether from/to covers when errors occurred, and whether timezones/event timestamps match.
4. Whether query type asks for **logs** vs. **metrics**, and whether `limit`, `direction`, or time span truncated results.
5. Whether the response has streams/entries or parser/permission/timeout errors; or whether **raw logs** arrived only to be dropped by post-query transformations/filters.

Incremental troubleshooting sequence:

```logql
{service="checkout-api"}
```

```logql
{service="checkout-api"} |= "timeout"
```

If the first selector has logs while the filtered query is empty, check **log message content**, letter casing, time range, and filters. If the first selector is also empty, check **actual stream labels, ingestion pipeline, tenant, and retention**. Never assume a JSON field `environment` is automatically an indexed label `environment` in Loki.

### Log queries vs. metrics derived from logs

```logql
sum(
  count_over_time(
    {service="checkout-api"} |= "timeout" [5m]
  )
)
```

This returns **counts of log lines containing `timeout` per 5-minute window**, not raw log entries. Query inspector shows a **series**-style response rather than a list of log lines. Using a Logs visualization on a metric query produces incompatible display behavior.

**Do not equate log line counts with failed request counts.** One request may write multiple lines; logging can apply sampling or rate limits; and logs may ingest behind metrics.

---

## 7. Tempo: trace queries and observation limits

Tempo serves distributed tracing data. In Grafana Explore, you can look up traces by **trace ID** or compatible **TraceQL** expressions, depending on UI/plugin and version.

Example finding error spans for a service:

```traceql
{ resource.service.name = "checkout-api" && span:status = error }
```

Practical questions in the inspector:

- Which **Tempo data source** received the query, and is it the right environment/tenant?
- Is the user **fetching a trace by ID** or **searching** via TraceQL? Both have distinct request formats and limits.
- Does query time range cover when the trace happened; do search limits, sampling, or retention cut results?
- Does the response hold trace/span data, an error, or emptiness? If a trace returns, are parent/child spans intact to explain the path?
- If inspector shows data while Trace view stays blank, check format, plugin compatibility, tracing version, and permissions.

In Explore, inspector may offer **Download traces** in supported JSON formats like Jaeger/Zipkin/OTLP depending on output and version. Do not assume exported JSON equals the raw collector ingestion payload.

**Note on representativeness:** Tail or head sampling can exclude specific requests from Tempo. Inspector proves only that the current query **found no matching trace within permitted scope**, not that the request never happened.

---

## 8. SQL and cloud data sources: when requests come from macros or builders

### 8.1. SQL: editor queries containing macros

Suppose a PostgreSQL panel contains:

```sql
SELECT
  $__timeGroupAlias(created_at, '5m'),
  COUNT(*) AS failed_orders
FROM orders
WHERE $__timeFilter(created_at)
  AND status = 'failed'
GROUP BY 1
ORDER BY 1;
```

At runtime, the plugin expands `$__timeFilter` and `$__timeGroupAlias` into driver-specific SQL predicates/expressions and pushes the time span to the database. Query inspector, the Query editor, or Generated SQL preview (where supported) helps you check the **actual executed SQL**.

If the response is empty or errors:

- Verify database/schema/table names, `SELECT` grants, host, and timezone.
- Verify whether `created_at` represents the right event timestamp; asking "when did failures happen?" may require `failed_at`.
- Verify time and numeric field types alongside **Format: Time series**; use Table for raw rows.
- Verify SQL variable interpolation produced valid syntax; Multi-value/All easily produce unexpected clauses.
- Check **rows returned** and execution time if shown; Query inspector does not replace backend `EXPLAIN` to confirm index usage.

### 8.2. CloudWatch / Azure Monitor / Google Cloud Monitoring

Cloud data sources commonly use visual **builders** to construct monitoring API calls. In the inspector, verify the exact configuration dimensions surfaced by the plugin:

| Data source | What to verify | Common mismatch |
|---|---|---|
| **CloudWatch** | AWS account, region, namespace, metric, dimensions, statistic, period | Right metric name yet wrong region/resource or mismatched Sum/Average |
| **Azure Monitor** | Tenant/subscription, resource/workspace, metric/KQL, time range, aggregation | Metric read rights without Log Analytics workspace access |
| **Google Cloud Monitoring** | Project, monitored resource, metric type, labels, alignment/aggregation | Wrong project, resource type, or aligner leaving series empty |

Not every data source exposes the **raw upstream HTTP request** in inspector. When a plugin surfaces only Grafana's structured request and normalized response, cross-check in cloud consoles or backend logs as needed. Watch API quotas, log query costs, publish latency, and access policies.

---

## 9. Distinguishing five problem types with evidence

| Panel symptom | What to look for in Inspector | Next check |
|---|---|---|
| **Connection failure, 401/403, timeout, syntax error** | Query/Error shows error message, status, failing refId | Data source config, credentials, IAM/RBAC, query syntax, network, backend logs |
| **No data, response succeeded but empty** | Right data source, labels, range? Any series/rows in Data/JSON? | Broaden query, verify metric presence/ingestion, retention, sampling |
| **Data exists yet values look wrong** | Raw values, label sets, units, intervals, numerator/denominator | Check query logic, field types, timestamps, and aggregations |
| **Raw data exists yet visualization is blank** | Data/JSON has frames; do transformations/expressions keep rows? | Check format, Time field, overrides, hidden fields, panel type |
| **Slow panel, frequent timeouts** | Stats/time, query count, frame/row counts, request span & resolution | Narrow time range, step, filters, cardinality, backend query profile |

### "No data" is not "no errors"

`No data` can arise when:

- Zero time series match the selector.
- Data source is healthy yet wrong time range, labels, or variables empty the query.
- `rate` sees too few samples because window is shorter than scrape interval.
- Loki/Tempo has not received signals yet, or retention/sampling dropped target records.
- Data frames arrived yet transformations or visualization rules filtered/misread them.

**Numeric `0`** is an observed measurement, wholly distinct from **zero series/rows**. Dashboards should distinguish both states so teams never report "0 errors" when monitoring stopped collecting.

### When query B errors while query A renders normally

A panel may execute A, B, and C together; one failing query raises a warning while another renders. In Query inspector, check the exact **refId**. Before altering the entire data source, identify **which request** failed, which data source it targets, and how expressions/transformations reference it.

---

## 10. Performance: reading Stats without over-inferring

Stats surfaces metrics such as elapsed time, query count, rows/frames, or processed bytes as recorded by Grafana. Still, user-perceived latency spans several segments:

```mermaid
flowchart LR
  A["Frontend sends query"] --> B["Grafana / plugin"]
  B --> C["Network / connection / auth"]
  C --> D["Backend executes query"]
  D --> E["Return & decode payload"]
  E --> F["Transformations / rendering"]
```

Therefore, **total time** observed in Grafana does not equal **pure CPU execution time inside Prometheus, Loki, Tempo, or SQL**. Slowness can stem from network hops, queues, cold caches, bloated payloads, heavy transformations, or a sluggish browser. Query inspector is a triage starting point, not an end-to-end profiler.

### Evidence-based ways to trim query cost

- **Prometheus:** Narrow time span or series count, add selective labels, use clean `sum by`, consider recording rules for repeated expensive queries.
- **Loki:** Use selective stream label selectors, bound time ranges, avoid scanning all streams; tune limit/direction during log search.
- **Tempo:** Tighten service/time filters, pick the right search vs. trace ID lookup method.
- **SQL:** Leverage indexes, time filters, read replicas/reporting tables; check DB execution plans when needed.
- **Cloud:** Trim dimensions, choose sensible periods, track Logs Insights/KQL quotas and costs.
- **Grafana:** Tune Max data points, Min interval, refresh cadence, and transformations to match screen context; verify improvements with a **fresh request/response pair**.

Fewer samples are not automatically better or cheaper in every scenario; verify metric meaning after changing steps or aggregations.

---

## 11. End-to-end case study: panel 5xx says "No data", Explore works

### Context

A production dashboard has a panel **Checkout 5xx rate (requests/s)**. The on-call engineer sees **No data**, whereas running a selector directly in Prometheus shows the counter incrementing.

Panel query editor:

```promql
sum(rate(http_requests_total{
  job="$job",
  env="$environment",
  status=~"5.."
}[$__rate_interval]))
```

Variables:

| Variable | Dashboard value | Actual exporter label |
|---|---|---|
| `$job` | `checkout-api` | `job="checkout-api"` |
| `$environment` | `production` | `env="prod"` |

In addition, Prometheus's actual scrape interval is **60 seconds**, whereas the data source config states **15 seconds**.

### Investigation pass 1 — Interpolated label mismatch

Open **panel → Inspect → Query → Refresh**. Query inspector shows the interpolated query:

```promql
sum(rate(http_requests_total{
  job="checkout-api",
  env="production",
  status=~"5.."
}[1m]))
```

Response returns zero series with no syntax error. Two clues stand out:

- `env="production"` fails to match actual label `env="prod"`.
- `[1m]` window is unsuitable for stable `rate` over data scraped every 60 seconds.

**Fix order:** First fix the `environment` variable mapping so the query receives `prod`, then Refresh and inspect the response. If still empty or unstable, examine the rate window next.

### Investigation pass 2 — Rate window too short

After fixing the label, the request becomes:

```promql
sum(rate(http_requests_total{
  job="checkout-api",
  env="prod",
  status=~"5.."
}[1m]))
```

With 60-second scrapes, an exact 1-minute window frequently lacks two samples for `rate()`, especially with timestamp jitter and gaps. **Test a longer range window** in Explore to confirm:

```promql
sum(rate(http_requests_total{
  job="checkout-api",
  env="prod",
  status=~"5.."
}[5m]))
```

Once fixed `[5m]` returns data, update the **Prometheus Scrape interval** or Min step so `$__rate_interval` computes properly. Keep `$__rate_interval` so the panel adapts cleanly across widths/time ranges instead of hardcoding `[5m]` everywhere.

### Investigation pass 3 — Post-fix verification

1. Reopen the production dashboard at real panel width, pinned to 10:00–10:30.
2. Query inspector confirms `env="prod"` and a rate window suited to the configured scrape interval.
3. **Data/JSON** contains a time series with timestamps and values (e.g., `0.12 requests/s`) or `0` if backend emits zero-valued series.
4. Panel plots the expected curve; Unit is **requests/s**.
5. Cross-check error logs in Loki and traces in Tempo to diagnose the incident—never infer the backend application recovered just because the panel started rendering.

**Dashboard incident summary:** Sent query filtered on the **wrong environment label** and used a **rate interval mismatched** to scrape config. Record both configuration defects explicitly rather than writing "Prometheus had no data".

---

## 12. Reusable debug note template

Use the template below in internal tickets or incident reports. Omit tokens or sensitive response payloads.

| Item | Details to record |
|---|---|
| Panel / dashboard | Name and UID or authorized internal URL |
| Inspection time | UTC timestamp and from/to window |
| Data source | Type/UID, environment, tenant/resource as applicable |
| Query refId | A / B / C |
| Interpolated query | Expression stripped of credentials/PII |
| Query options | Instant/range, interval/step, maxDataPoints, limits |
| Inspector response | Success/empty/error; frame/row/series counts, error summary |
| Raw data vs. panel | Data present pre-transformation? Unit/format mismatch? |
| Hypothesis | Why request/response deviated from expectation |
| Attempted edits | One variable changed at a time |
| Verification result | New request/response and panel state |
| Follow-ups | Instrumentation, retention, permissions, backend logs, query optimization |

### Safe handling when copying inspector output

Query inspector can contain **query text, labels, IDs, hostnames, database/table names, log bodies, traces, and customer data**. Depending on config/plugin, metadata may expose URLs, tokens, or other secrets. **Never assume Copy to clipboard strips secrets automatically.**

Before pasting requests/responses into tickets or chat:

- Strip **Authorization headers, API keys, passwords, cookies, tokens**, and sensitive internal endpoints.
- Redact/hash customer identifiers, order IDs, sensitive trace IDs, and PII-bearing log payloads when unauthorized to share.
- Keep only the **minimal query**, error type, range/step parameters needed to reproduce, and sanitized fields.
- Store in access-controlled locations; avoid posting raw trace JSON or SQL dumps publicly.
- When deep debugging is required, inspect authorized audit/backend logs instead of escalating data source permissions indiscriminately.

---

## 13. Pre-conclusion checklist for broken panels

- [ ] Identified exact **dashboard/panel, data source UID, and query refId**.
- [ ] Recorded **absolute time range, timezone, variables, and panel overrides**.
- [ ] Opened **Query inspector** and clicked **Refresh** for a fresh request/response.
- [ ] Verified **interpolated query**, labels, tenant, query mode, and macros.
- [ ] Verified `$__rate_interval` or `$__interval`, step/min step, and maxDataPoints for Prometheus.
- [ ] Distinguished **error**, **succeeded-but-empty response**, and **present-but-wrong values**.
- [ ] Inspected Data/JSON, timestamps, fields, rows, labels, and units before tweaking visualization.
- [ ] Checked **transformations, expressions, panel type, and field overrides** when raw data existed.
- [ ] Reproduced in Explore under the **exact same** scope and data source where needed.
- [ ] Changed one variable at a time, refreshed, and kept before/after evidence.
- [ ] Redacted sensitive data before copying requests/responses.
- [ ] Re-verified the live dashboard at actual panel width, time range, and environment.

---

## 14. Exercises and answers

### Exercise 1 — Classify the root cause

A panel reports **No data**, Query inspector shows no error, response has 0 frames. Interpolated query is:

```promql
up{job="checkout-api", env="production"}
```

In Explore, `up{job="checkout-api"}` returns series carrying `env="prod"`.

**Question:** Where is the defect? Can you conclude the application is down?

### Exercise 2 — Query runs yet panel is blank

Inspector Data shows `Time` and `Value` fields with 600 rows, yet the panel displays "No data" after adding a **Filter fields by name** transformation.

**Question:** What should you check first? Do you need to fix the data source?

### Exercise 3 — Rate interval

Prometheus scrapes every **60 seconds**, yet Query inspector shows the request using `rate(metric[30s])`.

**Question:** Why does this frequently return no data? Which layer should be fixed?

### Exercise 4 — Loki logs and metrics

Two queries run:

```logql
{service="checkout-api"} |= "timeout"
```

```logql
sum(count_over_time({service="checkout-api"} |= "timeout" [5m]))
```

**Question:** Which returns log lines and which returns a time series? Can both use the exact same panel type and unit?

### Exercise 5 — Where is the bottleneck?

Stats shows the Grafana request took 8 seconds. An operator asserts "Prometheus must have spent 8 seconds computing".

**Question:** Is that conclusion well-founded? List factors contributing to elapsed time.

### Exercise 6 — Protecting debug data

A teammate wants to paste the full Query inspector JSON of payment logs onto a public issue tracker.

**Question:** What must be done before sharing?

### Reference answers

1. **Wrong label value in variable/query**: `production` differs from `prod`. An empty response does not prove the app is down; fix the mapping or selector, then inspect `up` samples and values.
2. Inspect data **before/after transformation** and whether filter rules preserve `Time`/`Value`; temporarily disable the transformation to compare. The source already returned 600 rows, so there is no evidence the data source needs changes.
3. `rate` requires enough samples inside its window; a 30-second window is shorter than a 60-second scrape interval and therefore frequently empty. Check the query and Prometheus data source's Scrape interval / Min step, use `$__rate_interval` properly, and confirm in the post-fix request.
4. The first returns **log entries**; the second returns **log line counts per 5-minute window** as a time series. Match visualization and Unit to data nature; do not treat a time series point as a log line.
5. **No.** The timing can include network, Grafana/plugin overhead, backend queues/query execution, serialization, transfer, and extra processing. Check Prometheus metrics or distributed tracing for true engine time.
6. Redact tokens/headers, sensitive hostnames, order/customer identifiers, and PII-containing log bodies; share only sanitized minimal request/response details in access-controlled channels.

---

## 15. Key takeaways and official documentation

**Query inspector answers "What did Grafana ask for and what did it receive?"** When a panel behaves unexpectedly, follow **context → interpolated request → response → data frames → transformations → visualization**. That discipline prevents blind UI tweaking while the root cause lies in labels, macros, time range, permissions, ingestion, or backend health.

Official documentation for UI and version specifics:

- [Grafana — The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/)
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana — Prometheus template variables and rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/)
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
