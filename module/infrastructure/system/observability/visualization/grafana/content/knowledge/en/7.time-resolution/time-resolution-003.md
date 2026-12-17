# Tuning Auto-Refresh to Match Actual Data Freshness

## 1. Lesson Objectives

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners build Grafana dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources. Those dashboards can leverage Explore, panels, variables, transformations, and cross-signal links for incident investigation. Within the **Time and Resolution** chapter, a key operational decision is **setting the auto-refresh interval according to how fast new data actually becomes queryable**, rather than defaulting to the fastest possible refresh.

A dashboard open with `Refresh = 5s` **does not mean** underlying numbers update every 5 seconds. If Prometheus scrapes every 30 seconds, metrics travel via remote-write with another 45 seconds of lag, and a panel uses cached results for 30 seconds, most refreshes simply return stale samples. Conversely, setting `Refresh = 10m` on an incident-response dashboard where operators must react within tens of seconds delays awareness even when data has already arrived.

After completing this lesson, you can:

1. Distinguish **collection cadence, ingestion lag, sample age/freshness, query step, calculation window, and refresh interval**.
2. Estimate freshness per data source empirically, instead of guessing from “whether the chart looks like it’s moving.”
3. Choose an appropriate auto-refresh interval for Prometheus, Loki, and Tempo dashboards based on **operational need, observed lag, and query cost**.
4. Know when to end a **time range in the past** (such as `now-2m`) to avoid misreading late-arriving data.
5. Verify your choices with Explore/Inspect, timestamps, and real numbers; distinguish dashboard auto-refresh from **Grafana-managed alerting**.

> Grafana UI layout, available refresh intervals, and minimum allowed intervals vary by version and administrative policy. Feature names in this lesson are used by meaning; only choose refresh intervals permitted by your Grafana instance.

## 2. Six Time Concepts to Separate

To answer “when does new data appear on the dashboard?”, first recognize that each stage has its own clock:

| Concept | Description | Example |
| --- | --- | --- |
| **Sample or event generation cadence** | How often the application emits metrics, writes logs, or creates spans | Requests arrive anytime; a worker updates a gauge per event |
| **Collection cadence (scrape/poll)** | Collector/backend polls targets periodically | Prometheus scrapes a target every 30s |
| **Pipeline / ingestion lag** | Time from measurement or event occurrence until the backend makes it queryable | Remote-write, queues, batch exports, indexing add 20–90s delay |
| **Query step / resolution** | Spacing between timestamps evaluated by the backend for a range query | Prometheus range query step of 15s, 1m, or 5m |
| **Calculation window (range window)** | Historical span of samples used to compute one point, e.g., `rate(...[5m])` | A rate value at 12:10 uses samples from the prior 5 minutes |
| **Auto-refresh interval** | How often an open, active dashboard requests fresh query results | Browser triggers a refresh every 30s or 1m |

**Freshness** can be understood as **the gap between the current time and the newest queryable timestamp of a relevant measurement**. However, a recently scraped sample does not imply new business activity occurred: an `http_requests_total` counter continues being scraped when traffic is idle, and logs may be absent simply because no events happened.

Three key takeaways:

- **Scraping more often does not guarantee faster ingestion:** data can still sit in queues or take time to reach the backend.
- **Refreshing more often does not make sources emit new samples:** the same set of points gets queried repeatedly, spending resources without adding information.
- **Shrinking query step cannot invent real detail absent from source data:** a series sampled every 60 seconds does not gain true second-by-second variation if you lower step to 1 second.

### 2.1. Timeline of a Sample

Suppose a metric is measured at 12:00:00, scraped by Prometheus at 12:00:20, and made queryable after remote-write/indexing at 12:01:05. The browser auto-refreshes at 12:01:00 and then 12:01:30:

```mermaid
flowchart LR
    A["Measured in app at 12:00:00"] --> B["Prometheus scrape at 12:00:20"]
    B --> C["Queryable in backend at 12:01:05"]
    C --> D["Grafana fetches sample at 12:01:30"]
```

At 12:01:00, even though the dashboard refreshed, the backend did not yet hold that sample. Only at 12:01:30 does the dashboard see it. **Event time**, **backend availability time**, and **dashboard render time** are three distinct timestamps. Changing Refresh from 30s to 5s only reduces waiting *after* the backend has the data; it does not eliminate the preceding 65s delay.

## 3. Data Freshness Is Not the Same as Current Time on the X-Axis

A Time series panel may extend its X-axis right up to “Now” while the actual latest point sits several minutes behind. Grafana can draw an axis spanning unpopulated time or connect across gaps; a continuous line does not prove fresh points have arrived.

Separate three clocks:

| Clock | What do you learn? | What can you NOT infer? |
| --- | --- | --- |
| **Event time** | When the application recorded the request, log, span, or observation | That the data was ingested into the backend at that exact moment |
| **Sample / scrape time** | When the backend/collector polled the metric, or the timestamp stored for the sample | That the counter changed right then or a user just transacted |
| **Ingest / availability time** | When the backend received, indexed, or made the data queryable | That the event itself occurred at ingest time |

If a log has `event_time = 14:00:00` but only appears in Loki at 14:02:00, querying at 14:01 may miss it even though the time filter already includes 14:00. When a query range ends at `now` and logs arrive late, values read near the right edge of the chart can change on subsequent refreshes.

**Freshness also differs by signal:** Prometheus usually follows a scrape cadence; Loki receives logs in bursts and batches; Tempo has its own export/indexing delay, sampling, and retention. Do not assume one “fresh” threshold covers all three without measuring.

## 4. Estimating Freshness for Prometheus

### 4.1. Start from Scrape Interval and Pipeline

For Prometheus metrics, check:

- Actual **scrape interval** of the job/target, not only the global default. Individual jobs can have different settings.
- **Scrape stability:** is the target dropping samples, flapping, or seeing scrape durations close to timeout?
- **Storage/query path:** does Grafana query Prometheus directly or go through remote-write, long-term storage, a proxy, or cache?
- **Queryable lag:** how soon do new samples appear in the configured Grafana data source, especially during peak load?

In Explore with Prometheus, you can check the age of the newest sample for a target exposing `up`:

```promql
time() - timestamp(up{job="api"})
```

This query runs as **Instant** to return sample age in **seconds**, assuming the target has label `job="api"`. In PromQL, `timestamp()` reads the timestamp of the current sample; `time()` is the evaluation timestamp. Inspect individual labels/instances so one fast target does not mask a lagging one. This is a **sample-age indicator**, not a direct measurement of total end-to-end business delay.

Caveats to remember:

- If a series **has no sample within the lookback window** or is stale, the query may **return no series** rather than a large age number. Also check for `No data` and target health.
- If a remote backend preserves original Prometheus timestamps, sample age can reflect both scrape cadence and transfer lag; behavior depends on the backend.
- Machine clocks must be synchronized. Clock skew can make sample age negative or misleading.
- `up=1` only means the scrape succeeded—it **does not guarantee** the app API is serving users well; a flat counter can be completely valid when traffic is zero.

You can place a small **sample age** panel and a scrape-health panel alongside traffic/error-rate panels when investigating delayed data. Use them strictly as diagnostics after understanding labels and backend behavior.

### 4.2. Do Not Confuse `$__interval`, `$__rate_interval`, and Refresh

In a Prometheus range query:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

- **`$__rate_interval`** helps choose a `rate` calculation window suited to the scrape interval and query resolution Grafana knows about; it is **not** the auto-refresh interval.
- **`$__interval`** relates to spacing between points based on time range, max data points, and panel width; check query options and data source limits.
- **Refresh = 30s** means the dashboard asks for updates periodically, not that points on the chart must sit 30s apart.
- **Min interval**, **Min step**, or equivalent options (if provided by the data source/panel) constrain query resolution; setting them too small does not improve true freshness.

When picking a rate window, ensure enough samples exist for a stable rate. If scraping every 30s, do not pick a 5s window and expect meaningful `rate()` output; scrapes with jitter or missing samples need an adequate window. Choosing interval and rate window is a **data-calculation decision**, separate from UI refresh cadence.

## 5. Measuring Ingest Lag for Logs and Traces

### 5.1. Loki: Late Logs vs. Quiet Periods

Logs carry application event timestamps and storage/indexing receive timestamps. If your pipeline records both `event_time` and `ingested_at` in payloads or metadata, you can compute **ingestion lag = ingested_at - event_time** per event and observe p50/p95/p99. Not every Loki deployment stores `ingested_at`; where missing, capture timestamps in the pipeline or run controlled end-to-end probes.

In **Explore**, filter by service and time range, and inspect the latest timestamp of logs *expected to occur frequently*. For example, the LogQL below only filters logs from a stream carrying `service_name`:

```logql
{service_name="checkout"} |= "payment"
```

If no new lines appear, perhaps no `payment` events occurred. Do not treat “newest log is 10 minutes old” as a broken pipeline when the service simply had no transactions. To monitor freshness continuously, use a periodic **heartbeat log** or synthetic probe event, within logging cost and retention policies.

### 5.2. Tempo: Trace Completion Delay and Searchability

A trace spanning multiple spans may finish only after the request completes; collectors batch/export, backends ingest/index, and sampling can drop some traces altogether. Thus, opening Explore and not finding a freshly triggered trace **does not automatically prove the trace was lost or the service never handled the request**.

When measuring trace availability for investigation, use a test transaction with a known timestamp/trace ID and known sampling rule; measure **the time from transaction completion until the trace can be queried or opened**. Measure multiple runs to see the lag distribution, especially under high pipeline load.

You can use metrics generated from spans (if configured) to monitor latency/error rate; that is a **separate metrics pipeline** with its own latency. Do not treat a metrics panel’s refresh interval as proof that Tempo trace search is up to date for the same timestamp.

### 5.3. Example: Measuring Ingest Lag with SQL Event Data

If a pipeline writes both `event_time` and `ingested_at` to an illustrative PostgreSQL table `observed_events`, an exploratory query for p95 lag (in seconds) is:

```sql
SELECT
  percentile_cont(0.95) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (ingested_at - event_time))
  ) AS p95_ingest_lag_seconds
FROM observed_events
WHERE ingested_at >= NOW() - INTERVAL '1 hour'
  AND event_time IS NOT NULL
  AND ingested_at IS NOT NULL;
```

This assumes timestamps share a coherent time system and synchronized clocks. Inspect negative or anomalous values caused by clock skew, bulk backfills, or re-imported historical records. **P95** is a statistical percentile, not a guarantee that every event arrives within that bound; for severe incidents, check tail lag and worst-case spikes.

## 6. From Measured Freshness to an Auto-Refresh Interval

There is no single formula for every dashboard. Start from three inputs:

1. **Useful source update cadence (`F`):** roughly how often does the backend gain meaningful new data? If samples arrive every 30s but remote-write adds batch delay, observe when new samples *become queryable*.
2. **End-to-end lag (`L`):** how late do samples typically arrive, and what is the tail lag? Base this on real environment observations, not just adding theoretical config numbers.
3. **Reaction target (`D`):** how fast must operators notice changes once data is ready, and how much query load can the data source sustain?

Let **`R`** be the dashboard refresh interval. For general monitoring dashboards, a good starting point is an `R` **on the same order as the arrival cadence of new queryable data**. For critical live-investigation dashboards, an `R` shorter than the data cadence may be justified to minimize waiting once a sample lands, provided actual benefit and load are verified. For hourly/daily SLA reports, a minute-level or manual refresh is often plenty.

Illustrative guidelines (**hypothetical** numbers, not Grafana defaults):

| Source characteristics and need | Starting refresh to try | Why, and what to verify |
| --- | --- | --- |
| Prometheus 15s scrape, near-instant ingest, on-call dashboard | 15–30s | New samples appear steadily; check query duration and cost |
| Prometheus 30s scrape, remote-write lag varies 20–90s | 30–60s | A 5s refresh mostly repeats stale queries; monitor sample age and tail lag |
| Loki batches logs every 1–2m; used for incident investigation | 1–2 minutes or manual refresh in Explore | Absence between batches does not mean zero logs; verify ingest lag |
| Tempo trace search settles after 30–90s | 1 minute or on-demand querying | Goal is finding complete traces; check sampling and search lag |
| Cost / historical reporting dashboard updated hourly | 15–60 minutes or manual | More frequent queries bring no new insight |
| Mixed incident dashboard (Prometheus + Loki + Tempo) | Match refresh to the primary signal being watched; split panels/dashboards if needed | Three data sources have different freshness and query costs |

These are **experimental starting points**—tune them based on panel count, concurrent viewers, query limits, UI memory/responsiveness, and real reaction requirements. Grafana or organization admins may also restrict selectable refresh intervals.

### 6.1. Estimating “Time to See a Change”

For a given event, the delay from occurrence to appearing on a panel can be approximated as:

**Observed delay ≈ time until queryable + wait for next refresh + query/render duration.**

If a dashboard refreshes cleanly every `R` seconds, waiting for the next refresh adds up to nearly `R` in ideal conditions, averaging about `R/2` for events arriving uniformly across the cycle. This is only an **approximation**, excluding caching, query errors, browser throttling, sampling, and late-arriving data.

Thus, lowering `R` from 60s to 10s reduces the refresh wait from up to ~60s down to 10s, **but cannot shorten a 120s ingestion lag**. If the incident-detection target is under 30s while data only becomes queryable after 2 minutes, fix the pipeline and alerting mechanism; tuning UI refresh alone cannot meet the target.

## 7. Why Overly Fast Refresh Wastes Resources

Every refresh can trigger queries across multiple panels, data sources, variables, and transformations. Not every refresh sends identical backend requests thanks to caching, concurrency limits, or plugin optimizations, yet request count and potential load still climb as `R` shrinks.

Simple illustrative model assuming **12 panels**, **one query each**, and no caching:

| Refresh | Refreshes per minute | Approximate queries per minute |
| --- | ---: | ---: |
| 5s | 12 | 144 |
| 10s | 6 | 72 |
| 30s | 2 | 24 |
| 1m | 1 | 12 |

Moving from 5s to 1m reduces projected query volume **12-fold** in this model. With multiple viewers keeping the dashboard open, the backend faces concurrent query streams. Actual load depends on caching, plugins, query latency, collapsed panels, active browser tabs, variable rules, and more.

Consequences of mismatched refresh rates:

- **Data source overload:** PromQL scanning high-cardinality series; Loki scanning wide log ranges; expensive Tempo searches.
- **Query contention:** overlapping refreshes fire before prior queries finish, raising latency or causing timeouts/throttling.
- **Unreadable UI:** lines jitter as rolling windows slide and queries re-run before humans finish reading; tables reorder too rapidly.
- **Cost:** higher query and compute consumption, especially on backends billed by scanned volume or compute.
- **Low efficiency:** when new samples have not yet been ingested, rapid refreshes simply fetch old data or cached responses.

**You do not need the slowest possible refresh either.** When rapid detection is required and the pipeline genuinely delivers fresh data, short refreshes help. The decision balances **detection latency** against **signal quality and system capacity**.

## 8. Time Controls in Grafana: Role of Each Setting

In a Grafana dashboard, the time-control bar typically exposes **time range**, **Refresh/Auto refresh**, and sometimes dashboard- or panel-level options. Distinguish:

| Control | Effect | Should NOT be confused with |
| --- | --- | --- |
| **Time range** e.g., `Last 15 minutes` | Selects the queried and displayed time span | Refresh interval |
| **Auto refresh** = `30s` | Requests periodic dashboard updates during active viewing | Forcing the data source to write samples every 30s |
| **Refresh now** | Triggers an immediate query run at click time | Guaranteeing fresh data exists |
| **Panel time override** (if set) | Lets one panel use a relative range different from the dashboard | Changing data source ingestion cadence |
| **Max data points / Min interval / query step** | Affects point count and query resolution | Dashboard refresh speed |
| **Rate window** e.g., `[5m]` | Historical sample span used to calculate a rate value | Ingestion delay or refresh rate |
| **Query cache/TTL** (if enabled) | May return stored results during validity period | Guaranteeing brand-new data on every refresh |

Available refresh intervals and minimum values are governed by Grafana/admin settings; never assume every user can pick 1s, 5s, or arbitrary values. To change the dashboard default, an authorized editor sets it and clicks **Save dashboard**, or updates the provisioning/Git source if managed as code. Changing refresh while in View mode may only affect your viewing session without updating the shared definition.

### 8.1. Dashboard Refresh vs. Dashboard Variables

A dashboard variable can be configured to **refresh on dashboard load** or **on time range change**, depending on variable type and version. Do not assume every auto-refresh reloads variable dropdown lists. If switching services/namespaces shows stale variable options, inspect the variable’s refresh setting and metadata query rather than shortening dashboard auto-refresh.

### 8.2. Browser State Affects Auto-Refresh

Auto-refresh belongs to the active browser session. If a browser tab is backgrounded, the machine sleeps, the network drops, or the user closes the page, UI refreshes can be throttled or paused by the browser and Grafana. **Never rely on browser auto-refresh to execute critical periodic jobs or evaluate alerts when nobody has the dashboard open.**

## 9. Late-Arriving Data: Ending the Time Range in the Past

Some pipelines have long-tail processing times. If metrics, logs, or traces typically stabilize only after 1–2 minutes, the trailing edge near `now` can temporarily read low or appear empty. One way to display **settled data** is to shift the range end backward, for example **`To: now-2m`**.

Suppose a user wants **15 minutes of completed data**, lagging current time by 2 minutes. They can set:

```text
From: now-17m
To:   now-2m
```

This window is still **15 minutes** wide, merely shifted 2 minutes into the past. Keeping `From: now-15m` while changing `To: now-2m` yields **13 minutes**, not 15.

Pros: gives data a chance to finish ingesting, reducing false conclusions from incomplete trailing buckets. Cons: the dashboard **deliberately hides the latest two minutes**, making it unsuitable when operators need immediate incident detection.

Some Grafana versions provide a **Now delay** option in dashboard time settings; if unavailable or undesired, relative expressions like `now-…` in the time picker express it directly. Verify exact behavior in the live UI and clearly label **“Data ends at T-2m”** so viewers do not mistake it for live real-time data.

### 9.1. Do Not Shift Time Back to Hide Collection Failures

If sample age suddenly jumps from 30s to 10m, changing `To: now-10m` might make charts look tidy while **hiding a broken pipeline**. Before applying a display delay, separate **normal pipeline lag** from **abnormal data loss**, and maintain independent freshness/ingestion-health panels or alerts where needed.

A clean design often separates:

- **Near-real-time operational dashboard:** accepts that the rightmost point may be incomplete, shows sample age/ingest lag clearly, and uses an appropriate refresh.
- **Settled analytical dashboard:** shifts the window slightly earlier so aggregate numbers are more reliable.

## 10. Avoid Confusing Auto-Refresh with Grafana-Managed Alerting

A dashboard only auto-refreshes when an active viewer session is open; **Grafana-managed alert rules** are evaluated on the backend according to their own **evaluation interval and schedule**, even with no browser open. For alert-capable data sources, alert evaluation is never controlled by a UI page’s refresh interval.

| Mechanism | Schedule | Role |
| --- | --- | --- |
| Dashboard auto-refresh | Controlled by viewing session / dashboard settings and browser | Enables **humans** to watch trends and investigate |
| Grafana-managed alert evaluation | Controlled by backend evaluation group/rule settings | Evaluates conditions and fires notifications per rule |
| Prometheus recording/alert rules (if used) | Controlled by Prometheus evaluation interval | Precomputes metrics or evaluates alerts inside Prometheus |
| Scrape / ingest | Controlled by sources, collectors, pipelines | Determines what data exists to be queried |

If an alert seems “late,” inspect the rule’s evaluation interval, `for`/pending duration, query, data lag, data source, notification pipeline, and actual schedule. Changing dashboard refresh from 1m to 5s **does not make an alert evaluate 12 times faster**.

Conversely, a 5m dashboard refresh does not mean alerts only check every 5m. Both mechanisms serve different purposes, though they should align on **SLI definitions, data freshness expectations, and no-data handling**.

## 11. Relationship Among Refresh, Resolution, and Time Range

On a 1,000-pixel-wide screen, a panel viewing `Last 24 hours` requests points spaced several minutes apart, while the same panel on `Last 30 minutes` requests much finer spacing. Grafana computes step/interval from **time range, point limits, and data source constraints**, not from refresh rate.

Consider three cases:

- **30s scrape; 10s refresh; 2m query step:** the dashboard re-queries every 10s, yet results remain spaced at 2m steps; points may shift slightly due to rolling windows and aggregation, but the chart cannot preserve every 30s fluctuation faithfully.
- **60s scrape; 5s refresh; 5s query step:** densely spaced evaluation timestamps reuse the latest sample or recompute over unchanged data; a smoother/denser curve does not prove the source generates new samples every 5s.
- **Loki log bursts:** a 30s refresh may show a burst of new logs followed by several unchanged refreshes; that can be completely normal. Only suspect lag when expected new events are missing.

To inspect a short spike, **narrow the time range** and inspect step, query windows, and raw source data—do not merely increase refresh frequency. If historical data has been downsampled or expired across retention tiers, Grafana cannot restore fine-grained samples no longer present in the backend.

## 12. Workflow for Tuning Refresh on a Real Dashboard

Practice on an **editable** dashboard or a lab copy. The steps below apply to a Prometheus dashboard extending into Loki/Tempo.

### Step 1: State the Operational Goal

Clarify the dashboard’s purpose: on-call triage, deployment watch, incident investigation, or historical reporting. Define an **acceptable viewing delay**, e.g., “on-call must see ingested metrics within 30s after the backend receives them.” This is a UI target, distinct from collection/ingestion latency.

### Step 2: Measure Source Cadence and Lag

Verify Prometheus’s actual scrape interval, newest sample timestamp in Explore, and sample age via `time() - timestamp(up{...})` where applicable. For Loki/Tempo, use a test event or trace with a known emission timestamp to measure when it becomes queryable. Collect multiple timing samples, especially under peak load; record **p50, p95, and worst-case lag** where data permits.

Hypothetical team measurements:

| Characteristic | Hypothetical observation |
| --- | --- |
| API scrape interval | 30s |
| Metrics sample age at Grafana’s data source | Usually 40–80s |
| Log ingestion lag | Mostly 1–2 minutes |
| Tempo trace search lag | Usually 30–90s |
| Incident investigation need | See fresh metrics quickly; logs/traces can tolerate slightly more lag |

### Step 3: Set a Baseline

In the **dashboard time picker**, choose e.g. `Last 30 minutes`, then try **Refresh** = `30s` or `1m` for the hypothetical system above. Keep service/environment filters constant when comparing refresh rates. If complete data is needed for reporting comparisons, test a range delayed by 2 minutes; for near-real-time monitoring, keep `now` and surface lag indicators.

Do not change refresh, step, time range, and query all at once, or you won’t know which variable caused the observed change.

### Step 4: Observe Several Cycles

Open Explore/Inspect and watch the latest timestamp/value, query errors, query duration, series count, and cache behavior if visible. Note **which refreshes actually yield new samples**, rather than watching the spinner spin. Comparing 5s vs. 30s: how much sooner does truly new information arrive, and is it worth the query cost?

If a panel runs multiple queries or heavy transformations, measure render lag too; do not mistake slow UI rendering for scrape delay.

### Step 5: Check Trailing Points and Empty Data

In a range ending at `now`, check whether the final point is missing or artificially low due to late arrivals. Compare against a range ending at `now-2m` when pipelines routinely lag. Treat **No data** differently from **zero**; never pad missing intervals with zero just to make lines look continuous.

### Step 6: Check Load and Limits

Watch query duration, backend throttling/timeouts, panel count, and concurrent viewers. If lowering refresh from 1m to 10s fails to meaningfully surface new samples earlier, step back to the more economical cadence. For multi-signal dashboards, consider **separating live-monitoring dashboards from heavy log/trace investigation dashboards** so one fast refresh does not hammer expensive queries.

### Step 7: Save and Re-Verify

Once satisfied, save the dashboard in Grafana if permitted, or update the **provisioning/Git source** if managed as code. Reload and verify time range, refresh, panel overrides, and Explore links. Document **expected data lag** and refresh interval in the dashboard description so users know the data’s boundaries.

## 13. Case Study: Dashboard Polling Every 5 Seconds While Numbers Change Every Minute

A payment service has a 12-panel Grafana dashboard: RPS, error rate, p95 latency, worker queue, several log panels, and a trace search table. Grafana is set to `Refresh = 5s`. Prometheus scrapes every 60s; metrics are forwarded to a storage backend with ~30–75s end-to-end delay; logs and traces usually become searchable after 1–2 minutes.

Reviewing a 10-minute period, the ops team sees many refreshes **producing no new samples**, while the backend repeatedly executes expensive queries. They form two hypotheses: refresh is way faster than data arrival, and points near “now” are incomplete.

A structured remediation:

1. **Verify freshness:** measure newest sample timestamps at the actual Grafana data source during peak load, plus actual lag for logs/traces. Do not look only at scrape interval.
2. **Test Refresh = 1m:** fits a pipeline producing new metrics roughly once per minute; compare new-sample visibility latency and query load against Refresh = 5s.
3. **Handle late-arriving data:** for reports needing completeness, test ending at `now-2m`; for live monitoring, keep `now` but add a sample-age/ingest-lag indicator.
4. **Split goals:** keep critical metric panels on the on-call dashboard; move expensive log/trace queries to an investigation dashboard or on-demand Explore with matching links and time ranges.
5. **Verify results:** confirm RPS/error-rate/p95 still surface incidents as needed while backend query load drops sharply. If alerting under 1 minute is required while metrics arrive >1 minute late, improve the pipeline and alert rules rather than promising impossible SLA targets from UI refresh.

**Lesson learned:** 5s is the **UI update request cadence**, not the **backend data arrival cadence**. Increasing refresh rate only helps when it reduces wait time for genuinely new data at an acceptable cost.

## 14. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| “With a 30s scrape, 1s refresh gives near-realtime” | Many duplicate queries with zero new samples | Measure availability lag, then match refresh to operational need |
| Equating `Refresh` with `$__interval` or `$__rate_interval` | Changing refresh thinking resolution or rate window changed | Separate query calculation parameters from UI polling schedule |
| Using `up=1` as proof the app just handled transactions | Misinterprets business freshness | Check traffic metrics or heartbeat events where appropriate |
| No logs for 1 minute → concluding pipeline is broken | Service may simply have emitted no logs | Use controlled test events or expected heartbeat cadence |
| New trace not visible → concluding trace was dropped | Sampling, batching, or search lag may be responsible | Check trace ID, retention, sampling, and ingestion |
| Setting Refresh = 5s across 20 heavy panels at peak load | High backend load, timeouts, or throttling | Estimate query cadence and measure actual cost |
| Shifting back to `now-5m` to hide gaps | Masks current data loss near now | Monitor freshness/no-data independently |
| Setting `To: now-2m` while keeping `From: now-15m` and calling it “15m” | Effective window shrinks to 13 minutes | Shift both endpoints: `now-17m` to `now-2m` |
| Thinking closing a dashboard keeps browser auto-refresh evaluating alerts | Confuses UI schedule with backend evaluation | Configure and verify dedicated alert rules |
| Fast refresh still shows old numbers due to caching | Misdiagnoses pipeline outage or refresh failure | Check cache TTL, query response metadata, and source timestamps |
| Filling missing data with zero | Masks scrape gaps and pipeline failures | Distinguish 0, null, stale, and No data |
| Changing refresh, query step, and time range simultaneously | Impossible to tell which change had an effect | Test one variable deliberately at a time |

## 15. Checklist and Practice Exercises

Before finalizing auto-refresh on a Grafana dashboard, verify:

- [ ] You know the **monitoring goal** and maximum acceptable display delay.
- [ ] You know or measured **scrape/event cadence** and **ingestion lag** for each primary data source.
- [ ] You distinguish **sample time, event time, queryable time, step, and rate window**.
- [ ] You checked the **newest sample timestamp** in Explore/Inspect rather than trusting the Refresh setting alone.
- [ ] You accounted for **panel count, concurrent viewers, query duration, cache, retention, and cost**.
- [ ] You checked **no-data** behavior and incomplete buckets near `now`; only use Now delay intentionally.
- [ ] You kept **alert evaluation schedules** separate from dashboard auto-refresh.
- [ ] You re-verified after saving, including provisioned or permission-controlled dashboards.

**Exercise 1 — Choosing refresh cadence:** A system scrapes Prometheus every 30s with typical sample age 45–90s; Loki logs have 80s median ingest lag; Tempo traces become searchable after 30–120s. The dashboard has 16 panels and 8 on-call engineers keep it open concurrently. Propose a starting refresh, explain how to measure the practical difference between `15s`, `30s`, and `1m`, and state when to split off heavy log/trace panels. Explain why checking scrape interval alone is insufficient.

**Exercise 2 — Time window math:** A dashboard must display **exactly 20 minutes of data ending 3 minutes ago**. Write the appropriate `From` and `To` expressions, and explain what period viewers are intentionally excluding. Hint: `From: now-23m`, `To: now-3m`.

**Exercise 3 — Detecting pipeline lag:** During a shift, a panel reports zero errors for 4 straight minutes, yet sample age climbs from 30s to 6m. List at least three diagnostic checks on the data source/pipeline, explain why you cannot yet conclude error rate is 0, and state whether lowering Refresh from 1m to 5s fixes the issue.

**Key takeaway:** choose auto-refresh based on **when data actually becomes queryable, human reaction requirements, and system cost**. Auto-refresh only updates *the viewer’s screen*; it does not generate new data, fix lagging pipelines, or replace alerting.
