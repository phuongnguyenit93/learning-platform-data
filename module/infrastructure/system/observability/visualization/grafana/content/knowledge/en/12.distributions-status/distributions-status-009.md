# Handling Null, Unknown, and Missing-Data Gaps

## Learning Objectives

After completing this lesson, learners can:

- Distinguish **value 0**, **null**, **NaN**, **absent series**, **No data**, and **gaps** in query results and Grafana panels.
- Explain why **failing to observe a state** differs from **observing a failure state**, especially with Prometheus `up` metrics.
- Choose how to display gaps, connect null values, and map state labels in **State timeline**, **Status history**, **Time series**, **Stat**, and **Table** as appropriate.
- Use PromQL to verify data collection, sample completeness, and absence of a known signal set.
- Avoid zero-filling or holding stale values that cause dashboards to report false conclusions; distinguish unknown values from failure cases in Loki and Tempo.
- Design verification and **No Data / Error** handling for dashboards and alerting to support system incident investigations.

## 1. When Data Is Missing, What Actually Happened?

In observability systems, Grafana displays metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Each signal type has its own granularity, retention limits, and collection mechanism. Therefore, a chart with missing data does not automatically answer **whether the service is healthy or experiencing an outage**.

Suppose a panel tracks scrape status for the checkout service:

| Timestamp | Raw observed value | Valid conclusion |
| --- | --- | --- |
| 14:00 | `up = 1` | Prometheus scraped the target successfully at that check |
| 14:02 | `up = 0` | One target scrape failed |
| 14:04 | No matching sample | Scrape status at this timestamp is unknown from the result |
| 14:06 | `up = 1` | Scrape succeeded again in observed data |

If you bridge two green segments across 14:04 and hide the missing-sample gap, viewers may think the system was measured continuously. Conversely, if you **replace null with 0**, viewers may think Prometheus observed a failed scrape when no such evidence existed.

**Most important rule:** An **unknown** value is information about **observability limits**, not a measured health state. Panel design must preserve that distinction.

## 2. Vocabulary to Avoid Confusing States

| Phenomenon | Meaning at the data layer | Example | Do not automatically infer |
| --- | --- | --- | --- |
| **Value 0** | Numeric value equal to 0, with metric-defined semantics | `up = 0` | Every metric equal to 0 means Down |
| **Value 1** | Numeric value equal to 1 | `up = 1` | Application definitely serves business traffic normally |
| **Null** | Field/point is present without a usable value | A Table cell is null | This is definitely an application bug |
| **NaN** | Undefined numeric result per math semantics | Arithmetic operation yielding NaN | Every NaN is a broken exporter |
| **+Inf / -Inf** | Infinite values appearing in math/inputs | Special division result | This is 0 or null |
| **Absent series** | Query returns no series for expected label set | `up{instance="api-2"}` vanished | That target's value is 0 |
| **No data** | Panel or query received no renderable data in context | Time window has zero results | System is healthy or broken |
| **Gap** | A time span lacks plottable values or shows a visual break | Time series line breaks | Service was down for that exact span |
| **Query error** | Query failed to execute or backend errored | HTTP 403, timeout, syntax error | Result is equivalent to normal No data |

**Null and No data differ.** A Table with three rows where one cell is null is different from a query returning **0 rows**. A Special value mapping for null applies to an existing null field; it **does not synthesize rows or time series** when the backend returns nothing.

**Gap and null also differ.** A broken line on a chart can stem from nulls in a data frame, missing samples in a response, filtered results, rendering settings, or time limits. Inspect the request/response to identify the cause.

### 2.1. Three Layers to Separate

~~~mermaid
flowchart TD
    A["Are app and collector emitting data?"] --> B["Did backend store samples, logs, traces?"]
    B --> C["Did query target right source, labels, and time range?"]
    C --> D["Which data frame did Grafana receive?"]
    D --> E["Panel handles null, gap, value mapping"]
    E --> F["On-call engineer sees state"]
    F --> G["Verify via Explore and other signals"]
~~~

A gray cell in State timeline can be a **presentation artifact** at layer E, not an explicit “UNKNOWN” state emitted by the application at layer A. Trace back to the raw data layer before concluding.

## 3. Choose the State Model Before Choosing Colors

Suppose an application exposes a documented metric `checkout_dependency_state`:

| App-emitted code | Operational state |
| --- | --- |
| `0` | Healthy |
| `1` | Degraded |
| `2` | Outage |

Here `0` means **Healthy**, unlike Prometheus `up = 0` which means **Scrape failed**. Therefore never copy Value mappings between two metrics merely because both use integers 0/1/2.

Proposed display model for the operational metric:

| Input data | Label seen by on-call | Meaning |
| --- | --- | --- |
| 0 | Healthy | State reported by application |
| 1 | Degraded | State reported by application |
| 2 | Outage | State reported by application |
| Null | Unknown | Null point/field present without valid state value |
| No series | Missing data | No observation evidence for the entity |
| Query error | Query failed | Investigate data source, permissions, network, or backend |

Display labels on the last two rows may look similar, yet **causes and remediation differ**. Do not turn all of them into “Outage” or all into “Healthy”.

### 3.1. UNKNOWN Can Be a Real State or an Observation Failure

An application may actively emit code `3 = UNKNOWN` when it cannot determine a dependency's status. In that case, `3` is a **real value** and Value mapping can render it as “Unknown (reported by app)”.

By contrast, if the application stops emitting metrics, the dashboard does not receive `3`; that is **absence of data**. Do not render both cases with the exact same message when operations needs to tell app logic issues apart from telemetry loss.

### 3.2. Representing Uncertainty Responsibly

Recommendations:

- **Measured state exists:** show meaningful label and conventional color.
- **Missing data:** use neutral color or mark “Unverified” / “Telemetry lost”, matching evidence.
- **Query error:** display query error or observability quality indicator, never treating it as app state.
- **Out-of-contract value:** display raw value or “Unrecognized state code” and flag rule updates needed.

Green must never appear simply because a null was coerced to 0 in a metric where 0 means “Healthy”.

## 4. State Timeline and Status History: States Over Time

These two visualizations are especially helpful when you need to know **which state an entity held during each time slice**. For example:

- One row for `dependency="payment"`, one row for `dependency="inventory"`.
- Colors represent healthy, degraded, outage, or unknown states.
- Horizontal axis shows observation timestamps.

### 4.1. State Timeline: Emphasizing State Segments

State timeline typically renders consecutive states as colored bands. Some versions support options like **Merge equal consecutive values**, **Show values**, **Row height**, and null/segment connection handling.

Key point to grasp: **a colored band does not automatically prove the state was measured continuously every millisecond**. Bands are usually inferred from sampled timestamp values or interval structures returned by the query. Data granularity and connection settings dictate how precise any claim can be.

Example operational state sequence:

~~~text
14:00  0  Healthy
14:01  0  Healthy
14:02  1  Degraded
14:03  1  Degraded
14:04  null  Unknown
14:05  null  Unknown
14:06  0  Healthy
~~~

A semantically sound display lets on-call engineers see the **missing-data segment at 14:04–14:05**, rather than painting solid “Degraded” or “Healthy” across it without noting interpolation.

### 4.2. Status History: Preserving Per-Timestamp Value Traces

Status history works well when wanting to see **state cells/samples along the time axis** instead of merging into long bands. When inspecting a `0 → 1 → 0` sequence and spotting exactly where samples dropped, per-timestamp cells are convenient.

Still, do not assume Status history always displays every single scrape accurately. Output remains governed by **query step**, aggregation, retention, query output, and Grafana version settings.

### 4.3. Choosing Between the Two Visualizations

| Question | View to consider | What must be verified |
| --- | --- | --- |
| During which period did the dependency stay degraded? | State timeline | Connection, merge rules, and duration semantics |
| What state existed at each sampling timestamp? | Status history | Data granularity and gaps |
| How many state transitions occurred in 1 hour? | Query/logic counting transitions or event data | Were transitions sampled completely? |
| At what exact time did the incident occur? | State timeline + Explore/logs/traces | Timezone, timestamps, sample interval |
| Why is a row completely blank? | Explore, check labels, query, and permissions | Are any series returned? |

**Do not infer transition counts solely from colored segment counts** when dropped samples or coarse query steps may exist.

## 5. Connect Null Values: Bridge or Preserve Gaps?

In supported visualizations, Grafana provides **Connect null values** or equivalent null/gap settings. For Time series, familiar choices include **Never**, **Always**, and **Threshold**; exact capabilities and menu locations differ across versions/visualizations.

| Setting | Common interpretation | Appropriate when | Risk |
| --- | --- | --- | --- |
| **Never** | Does not bridge across detected null gaps | Want on-call engineers to clearly see lost data | Sparse but valid data can look broken |
| **Always** | Bridges across null values | Want continuous trend lines when gaps are understood | Hides uncertainty or collection outages |
| **Threshold** | Connects only if gap falls within a configured time limit | Tolerating brief sample drops without hiding long outages | Threshold must match scrape interval and investigation goals |

Suppose a temperature metric arrives every 15 seconds and drops one single sample. Bridging a tiny gap helps read the **approximate trend**. Yet for **Up/Down status**, bridging an unknown interval in green tricks viewers into thinking health was verified continuously.

**Recommendation:** For health or incident-investigation panels, prioritize keeping missing-data gaps visible. Connect gaps only with technical justification, documented limits, and a clear indicator that data was once absent.

### 5.1. Connecting Nulls Does Not Fabricate Real Samples

Depending on rendering, Grafana may join visible points with straight lines or extend state bands; that is purely a **visual** change. Never infer the backend actually measured values between two points.

If a query already interpolated or filled values before reaching the panel, Connect null values may **have no gaps left to see**. Then inspect the query or transformations rather than just tweaking panel settings.

### 5.2. Merge Equal Consecutive Values Is Not Missing-Data Filling

Merging identical consecutive states keeps State timeline compact. It must never become an excuse to ignore null intervals. Check two aspects separately:

1. **Known** samples with the same state may be merged visually.
2. An interval **without evidence** does not automatically inherit the preceding or following sample's state.

If merge/connect settings blur those two aspects together, adjust settings or add a dedicated telemetry-quality panel.

### 5.3. Query Resolution Determines Whether Gaps Show

Prometheus scrapes every 15 seconds, while Grafana may pick a 1-minute query step for a narrow 24-hour panel. A 30-second outage might stay invisible because:

- PromQL evaluation timestamps miss the missing-sample region.
- Range functions still compute from remaining samples in the window.
- Prometheus applies staleness/lookback rules when evaluating instant vectors.
- The visualization downsamples density or connects points.

Never treat “no visible gap” as proof every sample arrived. To inspect short gaps, zoom in closely and inspect **actual sample frequency**.

## 6. Other Grafana Options Affecting How States Read

### 6.1. Value Mappings and Special Values

Under **Value mappings**, depending on Grafana version, mapping types include **Value**, **Range**, **Regex**, and **Special**. Example setup:

~~~text
0    -> "Healthy"
1    -> "Degraded"
2    -> "Outage"
null -> "Unknown"
~~~

This is an illustrative config for `checkout_dependency_state` per confirmed semantics. **Do not apply this table to Prometheus `up`**, because `up=0` means scrape failed.

A **Special mapping for Null** changes the text/color of null values received by the panel. It **does not create samples**, cannot turn an empty query into labeled series, and does not catch query errors.

### 6.2. No Value in Standard Options

Depending on visualization and version, **No value** configures fallback text when a field has nothing to show. Helpful in Stat/Table, yet:

- Does not explain why data is missing.
- Does not create a row for a target missing from the query.
- Does not replace **No Data** policies on alert rules.
- Must never replace missing values with “OK” or “No errors” without evidence.

Use “No data yet”, “Unknown”, or a context-accurate neutral label. Test both **null inside a field** and **response with zero series**.

### 6.3. Display Mode and Colors

State timeline, Status history, Table, or Stat can color via **value mappings**, **thresholds**, or **field overrides** when supported. Verify evaluation order and rendering in your running version.

A solid panel never relies solely on color:

| State | Suggested label | Suggested color |
| --- | --- | --- |
| Measured healthy | Healthy | Green |
| Measured degraded | Degraded | Yellow/orange |
| Measured outage | Outage | Red |
| Indeterminate | Unknown / Missing data | Gray/neutral |
| Query error | Data query error | Distinct cue, not implying app failure |

**Color is neither an authorization gate nor an alerting engine.** A red cell sends no alert; a green cell guarantees no successful user traffic.

## 7. Prometheus: Distinguishing Scrape Failure from Vanished Series

### 7.1. What Does Metric `up` Measure?

The query:

~~~promql
up{job="checkout"}
~~~

typically returns:

- **1:** the target scrape succeeded.
- **0:** the target scrape failed, while the target remains monitored and Prometheus recorded the failure sample.
- **No series:** no match at query time; caused by wrong labels, target removed from discovery, expired retention, wrong scope, or a large gap.

Never equate “no series” with **`up=0`**. When a target leaves service discovery, Prometheus handles staleness; shortly thereafter, instant vector queries stop returning that series. On-call teams need an **expected target list** or inventory source to detect vanished targets.

### 7.2. Checking a Target's 0/1 History

~~~promql
up{job="checkout", instance="api-1:9090"}
~~~

Use a **range query** in Explore to see the sequence over time. In State timeline/Status history, map:

~~~text
1 -> "Scrape OK"
0 -> "Scrape failed"
null -> "No sample"
~~~

When plotting states, check query step and gap handling. If the panel draws green across a period when the target stopped reporting, compare the raw query, Grafana rendering, and target data.

### 7.3. Counting Samples Received in a Window

~~~promql
count_over_time(
  up{job="checkout", instance="api-1:9090"}[5m]
)
~~~

This counts **the number of `up` samples present in a 5-minute window**. With a 15-second scrape interval, you expect roughly 20 samples in 5 minutes during steady collection, though exact counts vary with window edges, alignment, config, and backend state.

**Check limitation:** `up=0` is still a sample and gets counted. Hence `count_over_time` checks **sample presence**, not **successful scrapes**. A series with 20 samples all equal to 0 still has count 20.

To detect whether any scrape failed in the window:

~~~promql
min_over_time(
  up{job="checkout", instance="api-1:9090"}[5m]
)
~~~

If the window contains a `0` sample, min equals 0. If only `1` samples exist, min equals 1. If **no samples exist**, the query returns **no series**—never infer 1.

### 7.4. Detecting Absence of a Metric Set

~~~promql
absent_over_time(
  up{job="checkout"}[5m]
)
~~~

This returns a vector with value 1 if **zero samples** match the selector over the entire 5 minutes; if any matching sample exists, it returns an empty vector. This tests the **entire selector**, not generating a `1` per **missing individual instance** while sibling instances remain up.

For example, if 9 of 10 instances remain, `absent_over_time(up{job="checkout"}[5m])` will not report the 10th missing instance separately. Checking each expected instance requires an inventory mechanism or explicit per-instance selectors with clear semantics.

**Note:** Zero samples for 5 minutes does not mean the service was down all 5 minutes; it measures **observability** of the selector.

### 7.5. Checking Sample Freshness While Series Still Exist

Where appropriate, inspect seconds elapsed since the timestamp of the latest sample PromQL currently sees:

~~~promql
time() - timestamp(
  up{job="checkout"}
)
~~~

When the series is present, the result is in **seconds**. Once a series becomes stale and vanishes from instant queries, this calculation also **returns nothing**. It is not an inventory mechanism and does not replace backend health checks.

## 8. Why PromQL Can Make Gaps Hard to Spot

### 8.1. Range Functions Look Back Over a History Window

Suppose Prometheus receives a sample every 15 seconds. A query:

~~~promql
avg_over_time(
  checkout_dependency_latency_seconds{dependency="payment"}[5m]
)
~~~

is evaluated across multiple timestamps. Each point averages **remaining samples inside the preceding 5 minutes**. Even if several samples drop briefly, the function still returns an average from remaining samples in the window.

This **does not mean dropped samples were resolved**. To monitor telemetry quality, track sample counts or ingest lag separately rather than trusting smoothed series alone.

### 8.2. Be Careful with `or vector(0)`

A commonly misleading trick is:

~~~promql
some_metric{service="checkout"} or vector(0)
~~~

This injects a **constant 0 series** when `or` finds no match, yet that is **not a real 0 sample from the vanished target**. Moreover, constant `vector(0)` lacks the labels of every instance/route you wanted to track.

If 0 means “healthy” in the metric, zero-filling completely hides lost telemetry. Even if 0 means “error”, this still conflates **unobserved** with **observed failure**.

Use zero-filling/fallback only when business semantics allow it and expected entities are verified. On health dashboards, prefer preserving an **unknown** state or displaying a separate data-quality indicator.

### 8.3. Nulls Appearing After Transformations

Suppose query A returns request count by route and query B returns HTTP 5xx by route. In a Table using **Join by field** on `route`, a route present only in A may receive null in column B depending on join mode.

Never assume by default:

~~~text
http_5xx_count = null -> 0 errors
~~~

because null can arise from **no 5xx series yet**, ingestion failure, label mismatch, mismatched time ranges, or wrong join key. Before filling 0, confirm query semantics for zero-error cases and verify source, labels, scope, and timing match.

If a transformation already filled gaps before State timeline receives the frame, toggling Connect null values **cannot restore the original absence**.

## 9. Loki and Tempo: Missing Data Does Not Equal No Incidents

### 9.1. Loki: Zero Log Lines Does Not Prove System Health

In Loki Explore, a query:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

can return 0 lines because:

- No real timeouts happened in that interval.
- The application does not log that exact phrasing.
- The log agent or pipeline is dropping data.
- Stream labels, environment, or tenant mismatch.
- The search range lies outside retention.
- Read permissions or connectivity failed.

To **verify whether the agent is ingesting logs**, use a **heartbeat log** or a confirmed periodic technical signal rather than waiting for `timeout` errors that should not occur when healthy.

Illustrative LogQL counting heartbeat lines over 5 minutes:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="production"} |= "HEARTBEAT" [5m]
  )
)
~~~

The output counts **matching log lines** in the window, not scrape frequency or application health. If the query returns no series, distinguish that from a **series with value 0**. Heartbeats help only if a heartbeat convention actually exists.

### 9.2. Tempo: Missing Traces Can Be Caused by Sampling

In Tempo Explore, operators search checkout traces:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Seeing zero traces does not prove zero requests or zero incidents. Common causes include **sampling**, broken context propagation, collector outages, wrong tenant, no traces in time range, retention limits, or mismatched resource attributes.

Verify using a **known retained trace ID** if available, and cross-check logs/metrics at the same timestamp. With traces, data consists of timestamped event/span objects; Time series “connect null values” **does not apply directly** to a list of trace IDs.

### 9.3. Do Not Lump Three Kinds of “Not Found” Together

| Query | What an empty result can mean | Corroborating evidence needed |
| --- | --- | --- |
| PromQL `up` | Series not returned at a timestamp | Target inventory, scrape state, query, and labels |
| LogQL searching `timeout` | No logs matched keyword in range | Ingest status, sample/heartbeat logs, and scope |
| TraceQL searching service | No traces found in scope | Sampling, known trace ID, collector, and tenant |

Multi-signal investigation not only finds app root causes, it separates **real outages** from **loss of observability**.

## 10. Dashboard “No Data” Differs from Backend Errors or Data Loss

When a panel shows only **No data**, check in this order:

1. **Right source?** Data source UID, plugin type, URL, organization, tenant, and environment.
2. **Query succeeded?** Any 401/403, timeout, DNS, TLS, or syntax errors?
3. **Series with nulls?** Or completely empty response?
4. **Right time range?** Data too old, past retention, or timezone mismatch?
5. **Wrong filters or variables?** Service, namespace, cluster, instance, route.
6. **Transformations dropping fields/series?** Join, Reduce, Filter fields, Regex rename.
7. **How does the visualization render gaps?** Connect null values, No value, value mappings, and overrides.
8. **Ingest health?** Scrape interval, collector, log pipeline, trace sampling, and remote write.

A query can succeed at HTTP level and still return empty results. Conversely, a permission error is an execution failure and must never render as “0 errors”.

### 10.1. Query Inspector and Explore

When diagnosing, open the panel's **Query inspector** if supported by your version/plugin. Compare request and response:

- Query after interpolating variables and macros.
- From/to, query step, Min interval, and range-vector window.
- Actual labels/fields and returned series count.
- Presence of nulls, NaN, missing points, or completely empty response.
- Backend errors or query limits.

Run the exact same query in Explore with **matching data source UID, time range, and filters**. If the two views differ, inspect transformations and gap rendering rather than blaming an inconsistent backend.

### 10.2. Time Range and Resolution

Viewing **Last 7 days** causes Grafana to pick a larger query step than **Last 15 minutes**. A short sample gap can disappear in a coarse chart or rolling average.

In Prometheus, distinguish:

- **Scrape interval:** how often Prometheus collects real samples.
- **Query step:** spacing between range-query evaluation timestamps.
- **Range-vector window:** historical span inspected by `rate`, `min_over_time`, etc. at each point.
- **Refresh interval:** how often Grafana re-runs the query.

Adjusting panel width/Max data points **does not make Prometheus re-scrape historical data at higher granularity**.

## 11. Alerting on Missing Data: Do Not Replace Alert Rules with Panel Colors

Grafana Alerting provides mechanisms to handle **No Data** or **Error** results on compatible alert rules; exact state names, options, and routing vary by version/configuration.

When designing alerts, distinguish:

| Situation | Example | Design direction |
| --- | --- | --- |
| **Measured incident** | `up = 0` or error ratio breaches threshold with valid samples | Alert on explicit health/SLO condition |
| **Missing telemetry** | No samples from an expected target | Independent observability, inventory, or absence alert |
| **Query execution error** | Backend timeout, expired credentials | Alert rule error policy and data source monitoring |
| **No valid requests** | Error ratio denominator is 0 | Handle per SLI definition; avoid defaulting to healthy |
| **Logs/traces collection failure** | Missing heartbeat or stalled exporter | Monitor pipeline and ingest/collector metrics |

**A `null → "Unknown"` Value mapping on Stat** is UI formatting. It **does not become an alert rule** and does not ensure alerts fire when telemetry drops.

### 11.1. Avoiding False Alerts on Expected Gaps

A nightly batch job will not emit active metrics every minute. Setting an alert “absent 5m = app failure” without checking schedule and metric type triggers noisy false positives.

Conversely, if a target must emit heartbeats every 15 seconds, 5 minutes without samples is strong evidence of an **observability gap**, even before isolating app vs. pipeline cause.

Define **expected frequency**, **evaluation window**, **expected targets**, and **No Data action** explicitly.

## 12. Investigation Scenario: A Dependency Loses Data Mid-Incident

**Illustrative context:** a production dashboard has a State timeline for three checkout dependencies. At 14:00, payment and inventory are healthy; after a deploy, payment status shows a gap.

| Timestamp | payment | inventory | Note |
| --- | --- | --- | --- |
| 14:00 | 0 – Healthy | 0 – Healthy | Status data present |
| 14:03 | 1 – Degraded | 0 – Healthy | Payment metric reports degraded |
| 14:05 | No sample | 0 – Healthy | Payment data-loss gap |
| 14:07 | No sample | 0 – Healthy | Payment status indeterminate |
| 14:09 | 2 – Outage | 0 – Healthy | Payment metric reports outage |
| 14:12 | 0 – Healthy | 0 – Healthy | Recovery sample recorded |

This is **hypothetical** learning data, not evidence from a real incident.

### Step 1 — Preserve the Unknown Interval

If the panel bridged “Degraded” from 14:03 to 14:09, check Connect null values, Merge equal consecutive values, and query output. Make clear that **14:05–14:07 lacked payment status data**, without guessing whether it stayed degraded or turned healthy.

### Step 2 — Inspect the Source Metric

In Prometheus Explore, look up:

~~~promql
checkout_dependency_state{
  dependency="payment",
  environment="production"
}
~~~

Check target/instance labels, sample timestamps, series presence, and calculations/queries dropping points. If the app exports via Prometheus scrape, inspect `up` on the relevant target to separate scrape failure from filtered-out series.

### Step 3 — Check Related Errors

Query checkout HTTP 5xx/s and p95 latency in the same window. If business metrics continued arriving while only the state metric vanished, suspect instrumentation or metric renaming; gather further evidence before concluding.

### Step 4 — Open Logs and Traces

In Loki, search logs around the deploy and payment dependency errors. If a trace ID exists, open Tempo to inspect failed/slow payment spans. If traces are absent, check sampling, collector, tenant, and ingestion before assuming no app issues occurred.

### Step 5 — Evidence-Matched Conclusion

An accurate conclusion is: **“The payment state metric recorded degradation at 14:03, lost data during an interval between then and 14:09, and recorded an outage at 14:09; inspect the pipeline and logs to verify the unobserved period.”**

Do not write: **“Payment suffered a continuous outage from 14:03 to 14:09”** when missing samples do not substantiate it.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Mapping null to “Healthy” | Hides missing data | Keep neutral label and inspect ingest |
| Treating `up=0` same as vanished target | Confuses scrape failure with absence | Check instant/range queries and target inventory |
| Setting Connect null values Always on health states | Draws continuously across uncertain gaps | Use controlled Never/Threshold, inspect raw data |
| Merging identical states without checking gaps | Visually stretches state inaccurately | Test intentionally with null data |
| Using `or vector(0)` to turn any absence into 0 | Wrong semantics and drops labels | Design explicit absence checks; audit zero-filling |
| Relying solely on Special Null mapping for empty responses | Panel stays No data or drops entire row | Distinguish null field from absent series |
| Reading low `count_over_time` as app bug | May reflect sparse samples or ingestion | Check scrape interval, `up`, collector errors |
| Assuming `min(up) = 1` means every moment was healthy | Ignores missing samples inside window | Check sample counts and gaps separately |
| Connecting Time series lines after a fill transformation | Hides source sample drops | Inspect data prior to transformations |
| Calling a log gap “zero errors” | Logging may have stalled or filter mismatched | Check heartbeat/ingest and time range |
| Finding no traces and concluding requests didn't happen | Sampling may have dropped traces | Cross-check metrics/logs, test a known trace ID |
| Treating No Data in alerts as OK | Misses telemetry outages | Configure No Data/Error policies by signal type |
| Failing to verify UID and tenant | Misreads staging or unauthorized scope | Verify data source, environment, permissions |
| Wide time range, coarse query step | Short gaps disappear from screen | Zoom in, inspect actual samples |
| Using gray color with no label | On-call cannot tell why state is missing | Add “Unknown” text and document condition |

## 14. Pre-Save Dashboard Configuration Checklist

- [ ] Defined exact meanings of `0`, `1`, `2`, and UNKNOWN codes for the metric in use.
- [ ] Established a convention showing **missing data** distinctly from **measured failure**.
- [ ] Tested states with null fields, NaN, absent series, and completely No Data responses.
- [ ] Applied Value mappings only to matching fields without overriding backend semantics.
- [ ] Checked Connect null values behavior, Threshold bounds, and merging consecutive states if enabled.
- [ ] Viewers can read timestamps, service/dependency labels, environment, and data source from the panel.
- [ ] Cross-checked time range, query step, scrape interval, and raw data in Explore.
- [ ] Avoided auto-filling 0 or holding last value without an explicit data contract.
- [ ] Provided a way to detect absent targets/streams/traces independently of value 0.
- [ ] Configured drilldown paths to Prometheus, Loki, and Tempo when needed.
- [ ] Verified on-call viewer roles, data source UID, and tenant.
- [ ] If alerting is needed, configured and tested alert rules and No Data/Error policies separately.
- [ ] Saved dashboard, reopened it, and verified against a time range with actual missing data.

## 15. Guided Lab Exercise

### Part A — Distinguishing Five State Cases

Given a hypothetical observation sequence:

~~~text
14:00  state=0       (app defines 0 = Healthy)
14:01  state=1       (app defines 1 = Degraded)
14:02  state=null
14:03  no series
14:04  query error
14:05  state=2       (app defines 2 = Down)
~~~

1. Name the states according to the exact meanings of codes 0, 1, and 2.
2. Explain why a Null Value mapping cannot generate a row at 14:03.
3. Contrast 14:02, 14:03, and 14:04 in terms of root-cause investigation.
4. Design matching colors, labels, and Explore pivot paths.
5. For State timeline, choose how to configure Connect null values and explain why.

**Reference check:** 14:02 has a null value, 14:03 returns no series, and 14:04 is an execution error. All three lack operational state evidence, yet their potential causes differ; never force them into Healthy or Down.

### Part B — Prometheus Scrapes and Missing-Data Gaps

A checkout target is expected to scrape every 15 seconds. Write and explain three queries:

~~~promql
up{job="checkout",instance="api-1:9090"}
~~~

~~~promql
count_over_time(up{job="checkout",instance="api-1:9090"}[5m])
~~~

~~~promql
min_over_time(up{job="checkout",instance="api-1:9090"}[5m])
~~~

Answer:

1. Which query shows scrape success/failure at each timestamp?
2. Which query counts **present samples** without distinguishing 0 vs. 1?
3. Which query detects at least one `up=0` in the window, when samples exist?
4. If the entire series vanishes, do all three queries necessarily return 0?
5. Why is an inventory needed to detect when one of ten expected targets vanishes?

### Part C — Configuring and Testing in Grafana

1. Build a State timeline or Status history panel for a real status metric in the lab; if absent, design using sample data and mark unexecuted steps **NOT TESTED**.
2. Configure Value mappings per metric definition and a distinct label for null where supported.
3. Compare visual output with Connect null values set to Never, Always, and Threshold if supported by your version.
4. Change time range from 15 minutes to 24 hours; document differences in resolution and gap visibility.
5. Use Query inspector to examine query, labels, timestamps, and response; distinguish a null field from no series.
6. Design one additional telemetry-quality signal so you do not rely solely on operational state.
7. Open Loki/Tempo at the gap timestamp if data and permissions exist.

### Part D — Alerting

Draft two independent conditions:

1. **Application degraded:** operational state value reports degraded/down within a defined scope.
2. **Telemetry missing:** data stops arriving at the expected cadence for a defined entity or entity set.

Explain why one rule cannot replace the other, and when Grafana Alerting's No Data/Error states require dedicated handling.

### Evaluation Criteria

Learners pass when they accurately explain distinctions among **0 / null / absent / No data / query error**, verify gap-connection effects with real data, avoid zero-filling to mask missing samples, and inspect telemetry quality before concluding service health.

## 16. Key Takeaways

**Unobserved does not mean healthy, nor does it automatically mean an outage.** In Grafana, null is an input value, No data can mean an entire query returned empty, and a gap is how missing data appears along the time axis. Prometheus `up=0` is evidence of a failed scrape; a vanished `up` series is a different condition. Missing logs in Loki and unfound traces in Tempo likewise have their own distinct causes.

When designing State timeline, Status history, or Time series panels, **preserve uncertainty**, configure Value mappings and Connect null values per confirmed semantics, verify resolution, and cross-check in Explore. For alerting, manage **application health**, **telemetry presence**, and **query errors** separately. A trustworthy dashboard shows both what the system measured and what the system **lacks evidence to claim**.
