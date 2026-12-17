# How Late-Arriving Data and the `now` Bound Affect Charts

## Lesson Objectives

A Grafana dashboard monitors the `checkout-api` error rate. At 10:05, the panel shows no errors between 10:02 and 10:04. By 10:09, querying the exact same Prometheus/Loki sources reveals multiple samples or log lines timestamped **10:03**. That is not necessarily a rendering bug: the events occurred earlier but **arrived at the queryable backend late**, filling in past history on refresh.

Conversely, a panel configured to end at `now-5m` looks steadier yet **hides the most recent five minutes**. To investigate accurately, operators must understand the interplay among **event timestamps**, **collection/ingestion timestamps**, **the `now` anchor**, and **the time bounds sent to data sources**.

This lesson belongs to the **Time and Resolution** chapter of the Grafana module, where learners build dashboards, panels, Explore workflows, variables, transformations, and metrics–logs–traces links across Prometheus, Loki, Tempo, and compatible sources.

After this lesson, you can:

1. Distinguish **event time, scrape/collection time, ingestion time, query/evaluation time**, and **render time**.
2. Explain why late-arriving data causes **missing trailing points, gaps, or changing history upon refresh**.
3. Understand `now`, `now-15m`, `now-1h`, absolute time ranges, refresh, timezones, **Now delay**, **Relative time**, and **Time shift**.
4. Choose sensible windows and resolution for PromQL, LogQL, TraceQL, and SQL under pipeline latency.
5. Distinguish **ingestion lag**, **delayed scrapes**, **clock skew**, **time range mistakes**, **missing samples**, **panel bugs**, and **sampling/retention**.
6. Design panels and alerts that surface **data freshness** without disguising incomplete trailing windows.

> **Principle:** The timestamp plotted on the X-axis is not necessarily when Grafana received the point. `now` only anchors relative time queries; it never guarantees every backend has finished receiving data up to that instant.

---

## 1. Six Timestamps You Must Keep Separate

An observability signal passes through multiple stages:

| Concept | Meaning | Example | Note |
| --- | --- | --- | --- |
| **Event time** | When the event actually happened in the source system | HTTP request failed at **10:02:10** | May rely on host/service clock; affected by clock skew |
| **Sample / scrape time** | When a collector sampled or timestamped a metric | Prometheus scraped at **10:02:15** | For standard Prometheus metrics, sample timestamp is scrape time—not each individual request’s event time |
| **Collection / receive time** | When an agent/collector read or accepted the payload | Log shipper tailed log at **10:04:00** | Can lag due to buffering, retries, queues, or network |
| **Ingestion / indexing time** | When the backend accepted and made the data queryable | Loki made log queryable at **10:06:20** | Receive time and queryable time may still differ |
| **Query / evaluation time** | When the backend ran the query across from/to and steps | Grafana sent query at **10:07:00** | Query execution time says nothing about when returned records occurred |
| **Render time** | When Grafana/browser finished drawing the panel | Panel painted at **10:07:01** | Affected by refresh, network, transformations, browser |

These timestamps sit close together in healthy pipelines, yet **they are not identical**. Not every data source records all six timestamps; when only event timestamps exist, be careful estimating ingestion lag.

### Simple Signal Flow

```mermaid
flowchart LR
    A["Event / span / log<br/>event time"] --> B["Exporter / Collector<br/>scrape or receive"]
    B --> C["Queue / network<br/>buffer / retry"]
    C --> D["Prometheus / Loki / Tempo<br/>storage and query"]
    E["Grafana dashboard<br/>now, from, to, refresh"] -->|Query| D
    D -->|Timestamped samples| F["Panel<br/>time axis"]
```

**Notes by signal:**

- **Prometheus metrics:** Counters reflect requests occurring between scrapes; Prometheus attaches scrape time, while remote-write paths typically preserve original sample timestamps during forwarding. If remote-write stalls, older timestamps appear later at the destination backend.
- **Loki logs:** Log timestamps are usually parsed from log lines or assigned by collectors; logs can arrive late carrying old timestamps. Acceptance depends on Loki’s out-of-order and age limits.
- **Tempo traces:** Spans carry start/end timestamps; spans arriving slowly can leave searches near `now` temporarily incomplete. Sampling and retention are distinct reasons for missing traces beyond “arriving late.”
- **SQL / Cloud:** Tables often separate `event_time` and `ingested_at`, while CloudWatch / Azure Monitor / Google Cloud Monitoring aggregate and publish metrics on periodic schedules.

## 2. How Late-Arriving Data Changes Charts

### 2.1. Example: Events from 10:03 Reach Backend at 10:07

Assume all times share **UTC+7**, records preserve accurate event times, and the backend accepts late entries within policy limits.

| Wall time | Action | When a user queries at that time |
| --- | --- | --- |
| **10:03** | 40 timeout logs emitted, timestamped 10:03 | Invisible if the agent hasn’t shipped them yet |
| **10:05** | Dashboard queries `10:00 → now` | Sees only ingested logs; minute 10:03 may look empty |
| **10:07** | Collector flushes 40 old logs; Loki accepts them | Once indexed, minute 10:03 gains the logs |
| **10:08** | Dashboard refreshes the same historical span covering 10:03 | Panel **jumps upward at 10:03**, even though real time is 10:08 |

This is **event-time backfill**: points populate at their original timestamps once the storage engine ingests delayed payloads.

If the collector instead **stamps receive time** rather than keeping event time, those 40 logs cluster near **10:07**. Both charts are “faithful” to their respective pipelines yet answer different questions: **when did the event occur**, versus **when did the collector receive it**.

### 2.2. Visualizing an Incomplete Trailing Edge

```text
Event time:          10:00  10:01  10:02  10:03  10:04  10:05  10:06
                     |------|------|------|------|------|------|
Query at 10:06:      ██████ ██████ ██████ █░░░░░ ░░░░░░ ░░░░░░ ░░░░░░
Query at 10:10:      ██████ ██████ ██████ ██████ ██████ ██████ █░░░░░

█ data queryable as assumed; ░ data still missing/in flight
```

This is a conceptual model, **not a Grafana-specific latency curve or SLA**. Real lag fluctuates with traffic and pipeline health.

### 2.3. “Missing Data” Does Not Mean “Zero”

When inspecting the trailing edge of a chart, distinguish:

- **Explicit `0` point:** backend actually returned value 0 for the query.
- **No samples / series / rows:** query found nothing—due to pipeline lag, labels, scrape failure, retention, sampling, or time range.
- **Temporarily incomplete count:** partial records arrived; counts/rates read lower than they will after backfill.
- **Hidden data:** panel transformations, field overrides, Null-value rules, or visualization settings hid returned points.

Coercing gaps to `0` misleads operators into thinking “zero failed requests” when the truth is “error logs haven’t arrived yet.”

### 2.4. Common Causes of Delay

| Layer | Examples causing lag | Typical clues |
| --- | --- | --- |
| Application | Batched log flushes, async logging queues | Logs arrive in delayed bursts |
| Collector | Large buffers, retries from backpressure/429s, stalled file tailer | Growing queue/backlog, stale last-successful-send |
| Network | Packet loss, DNS/TLS issues, slow cross-region links | Retries/timeouts, multiple streams lagging together |
| Backend | Throttling, ingestion limits, indexing/query visibility delay | Collector succeeds, yet queries lag |
| Prometheus scrape | Slow targets, scrape timeouts, delayed service discovery | Missing samples, unstable target health |
| Remote write | Queue backlog forwarding to long-term metric store | Source Prometheus is fresher than destination store |
| Cloud monitoring | Publisher aggregates by period before exposing metrics | Latest bucket near `now` stays incomplete |
| Host clocks | NTP / clock drift, wrong timezone parsing | Timestamps land in the future or hours in the past |

Diagnosis must identify **which layer is lagging**, rather than blaming Grafana for every gap.

---

## 3. What Is `now` Really in Grafana?

### 3.1. Dynamic Anchor vs. Fixed Bounds

Grafana’s time picker typically supports:

- **Relative:** `now-15m` to `now`, `now-1h` to `now`, `now-7d` to `now`.
- **Absolute:** e.g., 10:00:00 to 10:30:00 on 2026-12-08 in the active timezone.

`now` is the **relative reference instant** evaluated when Grafana builds a query, subject to dashboard settings. `now-15m → now` advances on every refresh. Absolute ranges keep fixed endpoints, making them ideal for reproducing past incidents.

| Viewed at | Selected relative range | Effective timeframe (without delay) |
| --- | --- | --- |
| 10:05 | `now-15m → now` | 09:50 → 10:05 |
| 10:10 | `now-15m → now` | 09:55 → 10:10 |
| 10:10 | Absolute 09:50 → 10:05 | Still 09:50 → 10:05 |

Timestamps are rounded to minutes here, ignoring few-second jitter from request creation. **The exact same query on a relative range yields different results depending on when you open the panel**, even with zero backfill.

### 3.2. Refresh Interval Is Only the Query Re-Run Schedule

Auto-refresh every **30 seconds** prompts Grafana to submit new queries periodically; it **never** forces Prometheus/Loki/Tempo to ingest faster and **never** alters event timestamps.

Distinguish:

| Setting | Primary effect |
| --- | --- |
| **Time range** | Span of timestamps queried |
| **Now delay** | Shifts the relative `now` anchor backward to avoid incomplete trailing data |
| **Refresh interval** | How often queries re-run |
| **Min interval / step** | Query/sampling resolution floor where supported by plugin |
| **Scrape interval** | Cadence at which Prometheus polls targets |
| **Backend ingestion latency** | Delay until emitted events become queryable |

Setting a 5-second refresh cannot make cloud metrics publish faster than a 5-minute cycle. Overly frequent refreshes merely multiply query load during incidents.

### 3.3. Timezone Never Changes the Underlying Instant

`2026-12-08T03:03:00Z` and `10:03:00` in UTC+7 denote **the exact same instant**. Grafana renders axes in the dashboard/browser timezone; changing timezone changes **displayed clock labels**, not underlying data instants.

However, misconfigured source timezone parsing creates real shifts: an app logs “10:03” in UTC+7 while a parser treats it as UTC, pushing logs 7 hours off. Never use **Now delay** to paper over timezone parsing bugs or host clock skew.

Calendar rounding expressions like `now/d` are affected by timezone/calendar context; inspect actual computed request bounds whenever dashboards rely on day/week expressions.

---

## 4. Using `Now delay` When Data Needs Time to Settle

### 4.1. Purpose

In Grafana versions that support it, **Now delay** usually sits under **Dashboard settings → Time options** (or equivalent). It adjusts relative expressions referencing `now`, shifting the displayed window backward far enough to accommodate known pipeline latency.

Suppose wall clock is **10:12**, dashboard uses `now-30m → now`, and **Now delay = 4m**:

| Config | Effective From | Effective To |
| --- | --- | --- |
| No delay | 09:42 | 10:12 |
| 4m Now delay | 09:38 | 10:08 |

Conceptual calculation:

```text
actual_now    = 10:12
effective_now = 10:12 - 4 minutes = 10:08
from = effective_now - 30 minutes = 09:38
to   = effective_now = 10:08
```

In this straightforward case, **both endpoints of the relative range shift earlier**, preserving the 30-minute width. Always verify actual requests when panel overrides, time shifts, absolute ranges, or calendar rounding (`now/d`) are present. Dashboards in absolute mode do not suddenly change hours because of a relative Now delay setting.

### 4.2. What Does `Now delay` Solve?

Suppose a transaction aggregation pipeline normally finishes within **3 minutes**. Plotting right up to `now` makes the 10:11 bucket look artificially low at 10:12. A tailored Now delay keeps charts focused on **likely settled buckets**, avoiding false trailing drop-offs.

Still, Now delay:

- **Does not speed up ingestion**.
- **Does not rewrite event timestamps**.
- **Does not guarantee** all records arrived when lag spikes, drops happen, or retries stretch out.
- **Does not rescue** records rejected by the backend as too old / out-of-order.
- **Does not automatically adjust** Prometheus alert rules or external evaluators; check where alerts evaluate.

On **near-real-time** incident dashboards, a fixed 5-minute delay hides the newest 5 minutes of an outage. A cleaner operational pattern **separates near-real-time triage panels from settled reporting panels** and labels expected lag visibly.

### 4.3. Pick Delays from Real Measurements

Do not pick 5 minutes arbitrarily just to make charts look neat. Where reliable timestamps exist, estimate:

\[
L_{\mathrm{ingest}} = t_{\mathrm{queryable}} - t_{\mathrm{event}}
\]

Here `t_queryable` is when records become queryable, not merely when an agent read them. Observed lag encompasses collection, network, queuing, processing, and indexing.

Example daily lag summary:

| Dataset | p50 lag | p95 lag | p99 lag | Investigation note |
| --- | --- | --- | --- | --- |
| Application logs | 10 s | 45 s | 120 s | Occasional retries up to 2 minutes |
| Reporting table | 70 s | 180 s | 300 s | Slow batches up to 5 minutes |
| Managed cloud metrics | 90 s | 240 s | 420 s | Publishing periods and delays vary |

**These figures are illustrative**, not SLAs for Grafana, Loki, or cloud providers. For stable reporting, pick a delay covering most normal lag plus headroom; for real-time alerting, prioritize early detection and monitor missing data separately.

Never crank Now delay way up to mask a broken pipeline. If p99 lag climbs from 2 minutes to 20 minutes, fix the pipeline and monitor freshness instead of hiding 20 minutes of reality.

---

## 5. Comparing `Now delay`, `Relative time`, `Time shift`, and `offset`

These features all touch the time axis, yet **they behave differently**.

| Feature | Typical effect | Example | Caution |
| --- | --- | --- | --- |
| **Dashboard Now delay** | Shifts relative `now` anchor earlier | `now-1h → now` with 4m delay | Hides newest data if used on live triage dashboards |
| **Panel Relative time** | Gives one panel a custom relative span | 6h dashboard, “last 30m” panel | Generally applies only under relative dashboard ranges; check behavior in absolute mode |
| **Panel Time shift** | Shifts a panel’s query window into the past | View same hour yesterday with 1d shift | Must label clearly as past comparison, not live metrics |
| **PromQL `offset`** | Reads historical samples while evaluating on the current axis | `rate(metric[5m] offset 1h)` | Values represent past data; misleading without clear titles/legends |
| **Switching to absolute range** | Locks fixed From/To endpoints | 10:00 → 10:30 | Great for reproduction; stops advancing with wall time |
| **Transformations** | Reshapes/joins data frames for display | Join series by timestamp | Cannot fix ingestion lag or missing backend history |

PromQL example:

```promql
sum(
  rate(http_requests_total{job="checkout-api"}[5m] offset 1h)
)
```

This pulls samples from **one hour earlier** at each evaluation timestamp. It is a query-language comparison—it neither shifts the entire dashboard an hour back nor fixes ingestion lag.

**To handle incomplete trailing buckets:** confirm real lag, bucket/step alignment, and range first; consider Now delay when pipeline lag is steady. Use `offset` when intentionally comparing against historical baselines or matching specific query semantics.

---

## 6. How Resolution Can Obscure Late-Data Issues

### 6.1. Four Time Spans Not to Mix

| Name | Meaning | Example |
| --- | --- | --- |
| **Scrape interval** | Collector metric polling cadence | Prometheus scrapes every 30 s |
| **Query step / Min interval** | Spacing between range query evaluation timestamps | Every 60 s |
| **Range window** | Historical span inspected by functions like `rate` per evaluation | `rate(counter[5m])` |
| **Aggregation bucket** | Grouping bin for events/logs/SQL rows | `count_over_time(...[5m])` or SQL group by 1m |

On a 24-hour dashboard in a 600 px panel, Grafana picks a coarse step to limit plotted points. A 20-second error burst gets **smoothed away**, which is a resolution/aggregation artifact—**not ingestion lag**.

### 6.2. Why Does the Trailing Edge Often Dip?

Three distinct causes produce low trailing values:

1. **Incomplete bucket:** at 10:02:20, the 10:02–10:03 bucket is only 20/60 seconds full, so counts appear artificially low.
2. **Late-arriving data:** 10:01 events sit in a queue and haven’t reached storage at 10:02.
3. **Sample-starved range function:** `rate(...[1m])` on a 60-second scrape lacks two samples and returns no data.

With `rate(counter[5m])`, each point estimates **rate across a trailing 5-minute lookback**, not “requests inside an exact 5-minute calendar bucket ending right now.” Align panel labels with actual query math.

### 6.3. Prometheus: Checking the Latest Sample and Freshness

Suppose `checkout-api` exposes `up` scraped by Prometheus:

```promql
up{job="checkout-api"}
```

While the series exists, this expression returns **the age of the latest sample relative to evaluation time**, in seconds:

```promql
time() - timestamp(up{job="checkout-api"})
```

A value of 70 means evaluation time sits ~70 seconds past `up`’s sample timestamp. However:

- **It is not a direct ingestion lag metric**; it reflects the timestamp of the sample selected by PromQL, affected by scrape cadence, lookback, and backend behavior.
- `up=0` records a failed scrape sample, whereas disappearing targets can drop the series entirely.
- Once samples age past Prometheus’s lookback window, the expression **returns nothing** instead of a huge age number.
- Pair this with **scrape target health**, `scrape_duration_seconds`, `scrape_samples_scraped`, and remote-write/receiver metrics where available.
- Time range and Instant mode affect `time()` and `timestamp(...)`; inspect actual requests.

### 6.4. PromQL Rate Interval Is Not Ingestion Delay

In Grafana’s Prometheus data source, `$__rate_interval` is derived from interval and scrape settings to keep `rate()` safe. It prevents overly narrow calculation windows, yet **cannot drain a backed-up remote-write queue**.

Example:

```promql
sum(
  rate(http_requests_total{
    job="checkout-api",status=~"5.."
  }[$__rate_interval])
)
```

If the panel’s right edge is empty:

1. Check the **interpolated query** and effective range in Query inspector.
2. Check actual scrape cadence, target health, sample timestamps, and backend status.
3. If remote-write to another store lags, compare **source Prometheus** against the destination backend if permitted.
4. Check time range/step, labels, and metric counts.
5. Never widen `$__rate_interval` and pretend ingestion lag is fixed.

---

## 7. How Metrics, Logs, Traces, and SQL Exhibit Late Data Differently

### 7.1. Metrics: Conditional Backfill, Not Always Guaranteed

Prometheus normally timestamps metrics at scrape time. When a destination backend receives delayed remote-write samples preserving original timestamps, historical queries **can** fill in. Still:

- Backends impose limits on **out-of-order samples**, maximum sample age, and retention.
- Gaps from missed scrapes never magically reappear on refresh.
- Missing targets or dropped exporter metrics produce true gaps distinct from remote-write lag.
- Downsampling or recording rules can cause queries at different resolutions to diverge temporarily.

Never promise “just wait and every missing point will show up.” Check **receiver accepted/rejected sample metrics**, out-of-order policies, and backend retention.

### 7.2. Loki: Log Timestamp vs. Search Availability Time

Example application log:

```json
{
  "time": "2026-12-08T10:03:20+07:00",
  "level": "error",
  "service": "checkout-api",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

The collector parses `time` as the log timestamp. If pushed to Loki at 10:07, querying around 10:03 reveals it **after** ingestion/indexing catches up:

```logql
{service="checkout-api"} |= "payment timeout"
```

Counting logs per 5-minute window:

```logql
sum(
  count_over_time(
    {service="checkout-api"} |= "payment timeout" [5m]
  )
)
```

Counts can climb once delayed logs ingest. Yet if Loki rejects logs as too old or outside its out-of-order window, the chart will never backfill later.

**Important:** `count_over_time` counts **log lines**, not failed requests. Batching, log sampling, rate limiting, and dropped lines still keep counts below reality. Example labels like `service` only exist if your pipeline promotes them as stream labels.

### 7.3. Tempo: Traces May Temporarily Lack Spans

A 10:03 request spans `checkout-api`, `payments-service`, and `database`. If one service’s collector ships spans slower than others, searches or trace lookups right near `now` can initially show partial traces.

Check:

- Is `trace_id` valid and propagated across services?
- Are span `start_time` and `end_time` coherent with host clocks?
- Have all spans exported/ingested yet, or were some sampled/dropped?
- Does the search range span the full trace?
- Did retention expire or do tenant/permission mismatches block lookup?

A missing trace **does not prove** the request never ran. A trace with late-arriving spans **does not change when the request occurred**. Use span timestamps to place events on the timeline, and note sampling/coverage caveats.

### 7.4. SQL: Grouping by Event Time vs. Ingestion Time

Suppose a PostgreSQL reporting table `payment_events` stores:

- `event_time`: when the transaction actually failed.
- `ingested_at`: when reporting received and inserted the row.
- `status`: event outcome.

Illustrative rows:

| event_time | ingested_at | status |
| --- | --- | --- |
| 10:03:10 | 10:03:12 | failed |
| 10:03:25 | 10:06:50 | failed |
| 10:03:40 | 10:07:05 | failed |

At 10:05, querying by `event_time` sees only **one** 10:03 row. After 10:07, the identical query returns **three** rows due to backfill.

Querying by event time to see when failures occurred:

```sql
SELECT
  $__timeGroupAlias(event_time, '1m'),
  COUNT(*) AS failed_events
FROM payment_events
WHERE $__timeFilter(event_time)
  AND status = 'failed'
GROUP BY 1
ORDER BY 1;
```

Grouping by `ingested_at` instead asks **“how many rows were ingested per minute?”**—useful for pipeline health, not business failure timing. Keep both panels side by side with explicit titles and purposes.

When both timestamps are reliable, estimate per-record lag:

```sql
SELECT
  event_time AS time,
  EXTRACT(EPOCH FROM (ingested_at - event_time)) AS ingestion_lag_seconds
FROM payment_events
WHERE $__timeFilter(event_time)
  AND ingested_at IS NOT NULL
ORDER BY event_time;
```

This syntax targets PostgreSQL; run exploratory queries against read replicas / reporting DBs with proper limits on large tables. Negative values signal clock skew or mismatched timestamp semantics; large values reflect full upstream lag, not database write speed alone.

### 7.5. Cloud Metrics and Ingestion Delay

CloudWatch, Azure Monitor, and Google Cloud Monitoring introduce factors such as:

- Period, alignment, and aggregation rules enforced by the cloud provider.
- Delay between service measurement and queryable API publication.
- Resource, region/account/project, namespace, metric type, and dimensions.
- Metric semantics: gauge, count, distribution, cumulative, or rate.

Never assume “resource has zero errors” just because the newest minute looks blank. Check **publication lag, period alignment, and ingestion status** per source, especially alongside near-real-time Prometheus panels.

---

## 8. Query Inspector and Explore: Isolating Late-Data Bugs

When a panel’s right edge is blank, keep **the exact same query and time range** and inspect layer by layer. Use **Inspect → Query / Query inspector** to view real requests/responses, and test fixed windows in **Explore**.

### Step-by-Step Workflow

**Step 1 — Lock down time context.** Record:

- **Wall-clock now** at observation time.
- Selected time range (e.g., `now-30m → now`).
- Effective `from/to` in the request, checking for **Now delay, Relative time, or Time shift**.
- Dashboard and data source timezones.
- Auto-refresh state and last refresh timestamp.

**Step 2 — Inspect the actual response.** Inspector Data/JSON/Query distinguishes:

- **Errors:** HTTP status, permissions, timeouts, parse or plugin errors.
- **No series/rows:** wrong labels, data not ingested yet, or absent events.
- **Series with stale timestamps:** high last-sample age; nothing fresh yet.
- **Data present yet panel blank:** inspect transformations, field types, visibility, and visualization options.

**Step 3 — Lock an absolute range.** Pick e.g. `10:00–10:05` and record sample counts at 10:06. Refresh at 10:11 over **that exact same absolute range**.

- If record counts **grow at the same historical timestamps**, you have evidence of backfill / late ingestion.
- If counts stay unchanged, lag isn’t proven—sources may not have emitted, records may have been dropped, retention expired, or arrivals haven’t finished yet.
- With sliding relative ranges, you cannot easily separate **backfill** from **shifting window bounds**.

**Step 4 — Compare event time vs. ingest time.** If the source stores `event_time` and `ingested_at`, compare them. Otherwise inspect collector queues/backlogs, last-successful-send, scrape health, or receiver metrics. Never equate `now - event_time` with ingest lag if an old record was emitted early and delayed elsewhere or re-imported.

**Step 5 — Check resolution.** In Prometheus check step, `$__interval`, `$__rate_interval`, scrape interval, and lookback. In Loki check query type, line limits/direction, and timestamp parsing. In Tempo check search range, sampling, and spans. In SQL/cloud check time columns and publication cadence.

**Step 6 — Verify changes.** If adding Now delay, document which dashboards/panels use it, verify new request bounds, and ensure near-real-time alerting dashboards aren’t blinded.

### Quick Triage Table

| Symptom | Hypothesis | Verification check |
| --- | --- | --- |
| Chart tail always misses ~3m, then fills in later | Steady pipeline lag | Lock absolute range across two refreshes; check ingest timestamps/backlog |
| Points suddenly appear 5m back on refresh | Late records preserving event timestamps | Check source timestamps and ingestion/receiver logs |
| Latest point shows 0 while target/up samples vanish | Null-to-zero rule hides missing telemetry | Check raw response and scrape health |
| Series missing despite active remote write | Receiver rejecting out-of-order/too-old, quota, or label mismatch | Check accepted/rejected metrics, backend logs, labels |
| Tempo lacks traces for newest minutes | Export/ingest/search lag, sampling, or propagation | Check collector queue, trace ID, sampling, tenant, retention |
| All logs shifted by exactly 7 hours | Wrong timezone parsing | Compare ISO timestamps, source timezone, and UTC |
| Cloud metrics routinely miss latest 5 minutes | Publication / aggregation delay | Check provider docs/metric period and cloud console |
| One panel lags behind live sibling panels | Panel Relative time/Time shift or slower source cadence | Check panel overrides, Query inspector from/to, data source |

---

## 9. Designing Dashboards That Show Reality Without Hiding Gaps

### 9.1. Two Views for Two Purposes

An operational dashboard can separate:

| Group | Time range / handling | Purpose | Clear label |
| --- | --- | --- | --- |
| **Near real time** | `now-30m → now`, appropriate refresh | Early detection; accepts incomplete tail | “Near real-time — latest minute may lag” |
| **Settled / finalized** | `now-35m → now-5m` or relative range with Now delay | Reliable comparisons on completed buckets | “Delayed 5m for pipeline settlement” |
| **Freshness** | Gauge/Stat for sample age or ingest lag | Spot pipeline slowdowns immediately | “Newest sample age (s)” or “p95 ingest lag (s)” |
| **Ingestion health** | Collector/receiver backlog, dropped samples, errors | Separate zero events from lost data | “Queue backlog”, “receiver rejected” |

**Put effective timing in titles/descriptions**, so a 5-minute-delayed panel is never mislabeled “Live error rate.”

### 9.2. Communicating Incomplete Windows Clearly

Practical conventions:

- State in panel descriptions: `“Typical ingestion lag is 2–4 minutes; trailing edge values may update on refresh.”`
- Place a freshness panel beside SLI panels so viewers judge trailing-minute reliability immediately.
- Use annotations for deploys, collector outages, backlogs, or pipeline incidents to separate system failures from observability failures.
- Avoid converting null / No data into zero unless completeness is guaranteed.
- When comparing two periods, use **absolute ranges** or clearly documented time shifts in legends.
- Across mixed backends, document each source’s lag separately; **never assume Prometheus, Loki, and Tempo share identical freshness**.

### 9.3. Do Not Equate `Now delay` with Alerting Behavior

Dashboard Now delay governs how **dashboards resolve relative time anchors** where supported. Alert rules follow their own evaluation intervals and queries inside Grafana Alerting or Prometheus. Adding a dashboard Now delay **does not automatically shift alert evaluators back**.

For lag-sensitive alerts:

1. Verify the exact **rule query** and evaluation timing.
2. Separate **No Data** state handling from numeric 0.
3. For batch-delayed sources, consider adjusting rule query/evaluation ranges or time offsets where supported and documented.
4. Balance **detection speed** against **false alarms from incomplete buckets**.
5. Alert on **freshness / ingestion failure** directly rather than stretching wait timers to hide missing data.

### 9.4. Variables, Transformations, and Data Links

- **Variables:** when selecting `environment=prod`, ensure every data source targets production. One panel pointing to staging Loki makes investigators think “production logs are lagging.”
- **Transformations:** joining frames by timestamp yields nulls when sources have differing cadences or late arrivals. Never treat an empty join as proof zero events happened.
- **Data links:** jumping from a 10:03 metric spike to logs/traces should pass a **padded range** covering event and trace spans, while keeping ingest lag in mind. Explore may open the exact incident window and still see nothing until ingestion finishes.
- **Provisioning:** manage dashboard time settings, panel overrides, query options, and descriptions consistently in version-controlled provisioning rather than letting environments drift arbitrarily.

---

## 10. Practice Lab: Investigating “Unusually Few Errors in the Last 5 Minutes”

### Hypothetical Scenario

A payment application uses:

- Prometheus scraping every **30 seconds**, querying HTTP 5xx rate from `http_requests_total`.
- Loki receiving `payment timeout` logs via a collector with buffering/retries; typical lag is 2–4 minutes.
- Tempo collecting traces with sampling and possible span export delay.
- Dashboard set to `now-30m → now`, 30-second auto-refresh.

At **10:12**, the 5-minute log-count panel reads near zero while Prometheus error rate climbs. By **10:17**, Loki displays logs timestamped 10:09–10:12.

### Part A — Inspect Without Losing Context

1. Record **time range, timezone, refresh, data source UID, labels, and query refId**.
2. Open the Logs panel or Explore and run:

```logql
{service="checkout-api"} |= "payment timeout"
```

3. Check per-line timestamps—never confuse event timestamp with dashboard viewing clock.
4. Switch to **absolute 10:08–10:12**; record log count visible at 10:12. At 10:17, refresh that exact same absolute range and compare.
5. If counts grow within the fixed historical range and labels, you proved **historical data arrived late**. Inspect collector queues/backlogs and timestamping to pinpoint the bottleneck.

### Part B — Verify Prometheus Independently

In Explore, test:

```promql
sum(
  rate(http_requests_total{
    job="checkout-api",status=~"5.."
  }[$__rate_interval])
)
```

Inspect expanded `$__rate_interval`, scrape interval/step, returned series, and newest sample timestamp. Compare with collector/remote-write metrics if accessible.

**Do not use Prometheus error rate to predict exact missing log counts**: one failed request can emit multiple logs or none, and separate pipelines carry distinct timestamping behaviors.

### Part C — Testing `Now delay` for Settled Reporting

Suppose measurements show Loki p95 ingestion lag around 3 minutes and p99 around 5 minutes (hypothetical figures). For a reporting dashboard, test **Now delay = 5m**.

At `now = 10:12` with `now-30m → now`, effective bounds are roughly:

```text
Without delay: 09:42 → 10:12
With 5m delay: 09:37 → 10:07
```

Verify via Query inspector that from/to shifted as intended. The 10:07 endpoint is likelier to have settled, though **still not 100% guaranteed** during severe lag spikes.

On triage dashboards, retain live panels ending at `now` alongside freshness indicators so new outages aren’t hidden. When combining Prometheus and Loki, never quietly imply both share equal lag.

### Part D — Incident Summary

Write a concise conclusion covering:

- **Symptom:** Trailing log panel read artificially low while metric error rate rose.
- **Evidence:** Re-querying the identical absolute range 5 minutes later surfaced backfilled logs carrying original event timestamps.
- **Hypothesis:** Collector buffer/retry backlog or ingestion/indexing lag.
- **Further checks:** Queue age/backlog, accepted/rejected logs, ingestion timeline, host clocks, labels.
- **UI remediation:** Freshness panel + clearly labeled Now delay on settled reporting views.
- **System remediation:** Fix pipeline bottlenecks if lag violates SLOs; Now delay never replaces fixing ingestion.

---

## 11. Common Pitfalls in Reasoning

| Hasty conclusion | Why it is wrong or unproven | Right approach |
| --- | --- | --- |
| “History changed on refresh, so Grafana is buggy.” | Data ingested late with original event timestamps | Compare fixed absolute ranges and ingest timestamps |
| “No data equals 0 errors.” | No data can mean missing samples, pipeline failure, or bad query | Separate empty responses from numeric 0 samples |
| “5s auto-refresh makes logs arrive faster.” | Refresh never speeds up collectors or backends | Measure ingestion lag and clear pipeline backlogs |
| “Setting a 10m Now delay solves the issue.” | Delay only hides recent minutes and blinds triage | Pair live dashboards, freshness metrics, and pipeline fixes |
| “30s scrape guarantees the latest point is ≤30s old.” | Failed scrapes, remote-write lag, or lookback intervene | Check last sample age and target/receiver health |
| “Log at 10:07 proves the error happened at 10:07.” | 10:07 may be collector receive time, not event time | Check log timestamp parsing and event fields |
| “Tempo found no fresh trace, so no request ran.” | Sampling, propagation, and ingest lag hide traces | Correlate metrics, logs, trace IDs, and pipeline health |
| “Panels with the same time range have equal completeness.” | Each backend has its own publishing/ingestion cadence | Display per-source freshness and check time alignment |
| “Dashboard Now delay automatically shifts all alerts.” | Alerting evaluates queries independently | Inspect alert evaluator configurations directly |

---

## 12. Self-Check Questions

**Question 1 — Understanding `now`.** At 15:20, a dashboard selects `now-1h → now`. Ten minutes later, Grafana refreshes. How do the two from/to pairs differ without Now delay? What if the range were absolute 14:20–15:20?

**Question 2 — Calculating `Now delay`.** At 10:12, a dashboard uses `now-30m → now` and 4m Now delay. Compute effective from/to.

**Question 3 — Backfill.** At 10:05, an absolute log query over 10:00–10:04 returns 5 error lines. At 10:09, the identical query returns 40 error lines, mostly timestamped 10:03. What is the safest conclusion, and what still needs checking?

**Question 4 — Scrape vs. ingest.** Prometheus scrapes every 60 seconds. `rate(http_requests_total[30s])` returns no data. Should you conclude remote-write ingestion is lagging?

**Question 5 — SQL event time.** A row has `event_time = 10:01` and `ingested_at = 10:05`. Which minute bucket holds it when grouping by `event_time` vs. `ingested_at`? Which fits a dashboard tracking when business errors actually happened?

**Question 6 — Two dashboards.** A near-real-time triage dashboard and an end-of-day report query the same Loki source, which normally lags by 3 minutes. Should both set a 5m Now delay? Why or why not?

**Question 7 — Measuring freshness.** `time() - timestamp(up)` returns 50. Can you conclude “Loki is lagging by 50 seconds”?

**Question 8 — Traces.** A `trace_id` does not appear in Tempo immediately after an error, yet shows up minutes later. Name three groups of causes/conditions to verify.

### Reference Answers

1. At 15:20, relative bounds are 14:20–15:20; at 15:30 they become 14:30–15:30. Absolute 14:20–15:20 remains fixed unless modified by other configs.
2. `effective_now = 10:08`; from = **09:38**, to = **10:08**.
3. Data **became queryable later at historical timestamps** inside the same range. Likely late ingestion/backfill; verify event/ingest timestamps, collector/receiver health, backend status, and unchanged labels/tenants.
4. **No.** `rate` normally requires ≥2 samples; a 30s window is shorter than a 60s scrape interval. Fix query/rate interval or scrape config—no evidence yet of slow remote write.
5. Grouped by event time: **10:01**; grouped by ingestion time: **10:05**. Choose `event_time` to reflect when failures occurred, while noting trailing incomplete-data caveats.
6. Not by default. Live dashboards need early detection (keep `now` with freshness indicators); reporting dashboards can shift 5 minutes back with explicit lag labels after checking p95/p99 lag.
7. No. That expression reads the sample timestamp of **Prometheus `up`**, not Loki ingestion lag.
8. Check export/collector queues and ingestion/search lag, sampling/dropped spans, trace context/ID propagation, and tenant/time range/retention. Finding a trace later does not guarantee every span arrived.

---

## 13. Pre-Publish Dashboard Checklist

- [ ] Know whether source timestamps reflect **event, scrape, receive, or ingestion time**.
- [ ] Document **data freshness** and late-data behavior per backend.
- [ ] Verified behavior of `now`, absolute/relative ranges, timezone, and dashboard/panel overrides.
- [ ] Refresh interval matches source cadence without adding wasteful load.
- [ ] Checked Query inspector for actual from/to, interval/step, query mode, and responses.
- [ ] Separated **no data**, **numeric 0**, **incomplete buckets**, and **ingestion delay**.
- [ ] Rate intervals, histograms, and log aggregations use sensible calculation windows.
- [ ] If using Now delay, clearly noted shifted bounds and impact on detection speed.
- [ ] Included signals for **last sample age, queues/backlogs, and dropped/rejected records** where supported.
- [ ] Never assumed logs, traces, metrics, SQL, and cloud panels share identical lag or timestamp semantics.
- [ ] Verified transformations and links do not hide time discrepancies.
- [ ] Verified alert rules independently with explicit No Data and lag handling policies.

## 14. Key Takeaways and Further Reading

Late-arriving data mostly confuses viewers at **the trailing edge of charts** or makes **past history change on refresh**. `now` in Grafana anchors relative query ranges; **Now delay** shifts that anchor earlier when waiting for settled data, trading away real-time visibility. Reliable investigation starts by verifying **event time, ingestion lag, effective from/to, scrape/step/range windows, and raw responses** before altering panels.

These principles apply across Prometheus, Loki, Tempo, SQL, and cloud sources; verify timestamp conventions and late-arrival acceptance rules per source, and never use dashboard tweaks to mask a pipeline dropping data.

Official references:

- [Grafana — Set dashboard time range](https://grafana.com/docs/grafana/latest/dashboards/use-dashboards/#set-dashboard-time-range)
- [Grafana — Configure dashboard time settings](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/modify-dashboard-settings/)
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
