# Limiting Group Counts and Handling the Remainder Intentionally

> **Chapter:** Tables and Lists  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. This lesson focuses on deciding **how many groups to display in a Table/Bar chart/Bar gauge**, **which metric to rank by**, **how to handle omitted groups**, and how to preserve accurate totals, ratios, and incident context across Explore, panels, variables, and transformations.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why a thousand-row table helps on-call engineers less than a **purpose-built Top N table**.
2. Distinguish **UI-only row limits**, **query/backend Top N filtering**, and **rolling the remainder into Other**.
3. Pick ranking criteria matched to the investigation question: traffic, absolute errors, error rate, latency, or resource consumption.
4. Compute **Other = Total − sum of Top N groups** accurately for **appropriately additive quantities**, without misapplying it to percentiles, ratios, or distinct counts.
5. Write PromQL **topk()**, **bottomk()**, **sum by()**, and a dedicated query for the remainder; explain the difference between instant and range queries.
6. Use Grafana Table, Bar gauge, or Bar chart with **Sort**, **Limit**, **Reduce**, **Organize fields**, and appropriate transformations without confusing display limits with source data.
7. Analyze how **ties**, group labels, vanishing series, cardinality, query steps, and dashboard variables affect results.
8. Verify with Explore and total queries before relying on Top N tables during incidents; know how to drill down into groups sitting inside Other.
9. Apply equivalent principles to LogQL in Loki and trace searches in Tempo while recognizing each signal's specific constraints.

**Guiding question:** “Which **groups** does the viewer need to see, why were they selected, and **are hidden groups still accounted for accurately and reachable for investigation**?”

## 2. The Problem: Too Many Groups, Too Little Signal

An operational dashboard may span hundreds of services, routes, regions, instances, clusters, namespaces, or error types. An unbounded table listing everything suffers from several problems:

- Viewers scroll excessively to spot the highest-impact group.
- Low-traffic rows consume more screen space than user-impacting failures.
- Query, processing, and rendering costs rise with large group/series counts.
- Newly deployed groups get lost inside a massive list.
- Tables sorted alphabetically or by timestamp obscure priority order.
- Showing Top N without mentioning the remainder misleads viewers into thinking Top N is **the entire system**.

Limiting groups is an **information design decision**, not merely a display setting. A panel titled **"Top 5 routes by traffic in last 5m"** answers a different question than **"Top 5 routes by 5xx errors in 1h"**.

### 2.1. Illustrative Dataset

Over a 5-minute window, the checkout system records requests and 5xx errors:

| Normalized route | Total requests | 5xx errors | Error rate |
|---|---:|---:|---:|
| /checkout | 420 | 2 | 0.48% |
| /products | 250 | 5 | 2.00% |
| /search | 130 | 0 | 0.00% |
| /cart | 90 | 9 | 10.00% |
| /login | 60 | 3 | 5.00% |
| /payment | 30 | 6 | 20.00% |
| /health | 20 | 3 | 15.00% |
| **Total** | **1,000** | **28** | **2.80%** |

Selecting **Top 5 by total requests** displays `/checkout`, `/products`, `/search`, `/cart`, and `/login`:

- Top 5 sum: **950 requests**, **19 errors**.
- Remainder: **50 requests**, **9 errors** from `/payment` and `/health`.
- **Other accounts for 5% of traffic yet 32.14% of all errors** system-wide.
- Top 5 error rate computed accurately from totals: **19/950 = 2%**.
- Other error rate: **9/50 = 18%**, dramatically higher.
- Overall error rate: **28/1,000 = 2.8%**.

**Looking only at Top 5 traffic and dropping Other misses two high-error-rate routes and hides 9 out of 28 errors.** That is why handling the remainder must align with the **investigation objective**, not just how many rows fit neatly on screen.

## 3. Three Independent Decisions When Limiting Groups

### 3.1. Choosing Rank Order: Top by What Criterion?

"Top" requires a complete definition:

| Goal | Ranking criterion | Risk if mischosen |
|---|---|---|
| Find high-load areas | Request count or requests/s | Misses low-traffic routes with high error rates |
| Find largest error contributors | 5xx count or errors/s | Misses slowness that does not trigger errors |
| Find high-error-rate routes | Errors / requests, with minimum traffic threshold | A route with 1 failing request hits 100% and tops the list |
| Find latency bottlenecks | Properly computed p95/p99 per group | Percentiles are noisy at low request volume |
| Find heavy CPU instances | CPU utilization or usage via right metric | Ranking raw usage ignores core counts/limits |
| Find nearly full resources | Lowest free bytes (Bottom N) | Top of free bytes selects nodes with tons of free space |
| Find concentrated error logs | Error log count/rate by service/namespace | Log entries do not equate 1:1 with failed requests |

State **metric**, **calculation window**, **environment**, and **tie-breaking rule**.

### 3.2. Choosing N: How Many Groups to Display?

No single N suits every dashboard. Start around **5 or 10** for an overview panel, then tune for:

- Panel size, viewing device, and time allowed for triage.
- Actual group count and distribution concentration.
- Coverage of Top N relative to Total.
- Risk of low-traffic yet critical groups.
- Ease of drilling down into hidden groups.
- Query/backend cost and auditability needs.

**N does not replace coverage.** Top 5 might cover 99% of requests in System A, yet only 20% in System B. In System B, Other is massive and showing just five groups is rarely enough.

### 3.3. Choosing How to Handle Omitted Groups

Three valid approaches depending on the question:

1. **Display an accurately computed `Other` group:** suits total requests, total errors, byte volumes, etc. when quantities are additive.
2. **Hide while documenting coverage:** e.g., "Top 10 covers 84% of traffic; 16% unshown", paired with an Explore link to view everything.
3. **Do not truncate:** in deep-dive analysis tables or when every group matters; manage readability via filters, pagination, or drill-down.

Never force the remainder into a plausible-looking "Other" row when quantities **cannot be added or require weighting**.

## 4. What Is a Group? Define Labels Before Counting

In Prometheus, a "group" is defined by a label set. For HTTP requests, that could be **service**, **route**, **status_code**, **region**, or a combination.

Example:

~~~promql
sum by (route) (
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

This query assumes counter metric **http_requests_total** with labels **service**, **environment**, and **route**. Names/labels are illustrative; verify real instrumentation in Explore.

Here, each **route** forms one requests/second series. Labels omitted from **by (route)** are aggregated across matching series. Consequently:

- Multiple instances serving one route combine into that route.
- To split by region, use **sum by (region, route)**; now a "group" is a **(region, route) pair**, no longer route alone.
- Accidentally keeping **instance** or **pod** causes Top 5 to pick five pods instead of five routes.
- Raw URLs like `/users/123` and `/users/456` explode cardinality. Normalize to **route templates** like `/users/{id}` in instrumentation where possible.

**Wrong group definition yields wrong Top N even when formulas and UI settings are right.**

### 4.1. Do Not Equate "Other" with "Unknown"

- **Other:** valid groups **not selected into Top N**.
- **Unknown / missing label:** records lacking a classification label, with empty strings, or mislabeled.

These are distinct concepts. If `route` is missing on 20% of requests, "Unknown route" should surface separately to flag broken instrumentation rather than hiding label-quality defects inside Other silently.

## 5. Three Ways to Limit in Grafana

### 5.1. Limiting in the Query / Backend

The backend returns only selected groups. In Prometheus, for example, **topk()**:

~~~promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{
      service="checkout", environment="prod"
    }[5m])
  )
)
~~~

Pros:

- Reduces series **returned per evaluation**, depending on query mode and backend.
- Documents ranking criterion directly in the expression.
- Reusable in Explore or other panels.

Cons:

- Omitted groups are absent from the panel's input data.
- Given only Top N, Grafana transformations **cannot recover dropped values**.
- Top N in a Range query can shift at every step, spawning many series across the overall window.
- Top N over a semantically flawed calculation remains wrong.

### 5.2. Limiting via Transformations or Visualization

Some Grafana versions provide **Sort by**, **Limit**, **Filter data by values**, **Reduce**, and **Organize fields**, with exact names/locations depending on version. You can:

1. Query a table or full set of group series.
2. Sort by the ranking numeric field.
3. Keep **N rows** in order.
4. Hide secondary columns, format units, and add data links.

Pros: convenient for multi-field tables without rewriting expressions.

Cons:

- **UI limiting does not necessarily reduce backend query load**, since all rows may still be fetched.
- Ordering Reduce/Sort/Limit wrongly can turn "Top 10" into the first ten rows alphabetically rather than the ten largest values.
- Row limiting neither creates `Other`, checks Total, nor protects SLI validity.
- Some transformations act **per frame** rather than across the whole datasource; inspect outputs carefully.

### 5.3. Pagination, Table Scrolling, and Real Limits

**Pagination or scrolling** only controls how many rows appear on screen at once. It **is not equivalent** to Top N filtering or cutting backend query volume.

| Technique | Fewer rows on screen? | Backend may still return all groups? | Auto-generates Other? |
|---|---|---|---|
| Query `topk(5, ...)` | Yes | Backend still evaluates inputs before picking Top | No |
| Transform Sort + Limit | Yes | Yes, filtering happens post-query | No |
| Table pagination | Yes per page | Yes | No |
| Hiding series/fields from view | Yes | Yes | No |
| `topk` query + separate Total/Other queries | Yes | Depends on expressions | Can display accurately computed Other |

**Never** claim a panel is "query-optimized" just because pagination was enabled; measure query duration, series count, and response size from the datasource.

## 6. PromQL Top N: `topk()`, `bottomk()`, and Ranking

### 6.1. `topk` Selects High-Value Groups

Expression:

~~~promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{
      service="checkout", environment="prod"
    }[5m])
  )
)
~~~

At a single **evaluation timestamp**:

1. **rate** estimates requests/second from counters over a 5m window.
2. **sum by (route)** aggregates traffic across instances per route.
3. **topk(5, ...)** selects the five highest-valued routes.

Suitable for a **"Top 5 routes by request/s at end time"** table when run as **Instant**. Include columns/titles stating unit **requests/s**, evaluation time, and service/environment filters.

### 6.2. `bottomk` Selects Lowest-Value Groups

Example finding five instances with the least free filesystem space, assuming metric exists:

~~~promql
bottomk(
  5,
  node_filesystem_avail_bytes{
    mountpoint="/",
    fstype!="tmpfs"
  }
)
~~~

This is illustrative only and omits multi-filesystem nuances, device labels, or overlay mounts. In real environments, filter exact mountpoints, filesystems, instances, and groups before ranking.

**Bottom N does not mean "worst" without direction context.** For error rate, highest is usually bad; for free space, lowest is usually bad.

### 6.3. Tie Risks and Unstable Ordering

When multiple groups share equal values around the Top N boundary:

- Which groups get picked can shift with samples, labels, and backend execution.
- Do not assign priority meaning to tie-breaking order.
- In some tables, adding a secondary sort by **route/service** makes display deterministic without changing backend Top N selection.
- For critical decisions, note how many groups tie near the boundary and consider showing more rows or fixed category rules.

Never invent root-cause stories for minor rank swaps caused by measurement noise.

### 6.4. Instant and Range Have Different Semantics

**Instant query** runs `topk` at one timestamp T: yielding at most N series at that moment.

**Range query** evaluates `topk` at **every step T**. Top 5 at 10:00 can differ from Top 5 at 10:15, so across the entire Time series panel **more than five lines** can appear (the union of groups that entered Top 5 at any point). Individual lines may break into segments where a group dipped out of Top 5.

If your goal is **"the top 5 routes over an entire hour, then view the history of those exact 5 routes"**, running `topk` per step **does not guarantee a fixed 5-route list**. Select the route list over the full span first, then feed that fixed list into the historical query via query/variable design, recording rules, or two-step workflows depending on backend/Grafana support.

**Label clearly:** "Top 5 at each point in time" differs from "History of the top 5 routes over the whole hour".

## 7. Exact `Other` for Additive Quantities

### 7.1. Core Formula

Given an **exhaustive, non-overlapping** partition and an **additive** quantity:

\[
\text{Other}=\text{Total}-\sum_{g \in \mathrm{TopN}} \text{Value}(g)
\]

Units and windows for **Total**, **TopN**, and **Other** must match:

- All are **requests/s over 5m rate** for the same service/env.
- Or all are **request counts over the same 5-minute window**.
- Never subtract request count from request rate.
- Never take regional Total minus global Top N.
- Never subtract production from staging Top N.

### 7.2. Query A — Top 5 Requests/s by Route

~~~promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{
      service="checkout", environment="prod"
    }[5m])
  )
)
~~~

Use for Table or Bar gauge. In Instant mode, returns Top 5 routes at evaluation time with value unit **requests/s**.

### 7.3. Query B — Total Requests/s Across All Routes

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Total query applies no Top N cutoff. Records missing a `route` label remain inside Total whenever the metric selector matches; decide separately how to surface unlabeled groups.

### 7.4. Query C — The `Other` Remainder

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
-
sum(
  topk(
    5,
    sum by (route) (
      rate(http_requests_total{
        service="checkout", environment="prod"
      }[5m])
    )
  )
)
~~~

This subtracts **the sum of the top 5 routes** from **the overall total** over the same window at the same timestamp. As an Instant query, it returns a single scalar/series **without a route label**; set its display name or legend to **Other** in Grafana.

**Simple, auditable layout:** show Query A in Table/Bar gauge and two small Stat panels for **Total** (Query B) and **Other** (Query C). If merging five routes + Other into one Table, normalize columns/group names via transformations carefully first. Never assume Query C automatically carries `route="Other"`.

### 7.5. Missing Data and Negative Values

For non-negative data with identical scope, timestamp, and formula, Other theoretically lies between **0 and Total**. If you observe:

- **Negative Other:** mismatched query/labels/window, double-counting, differing N across subqueries, vector matching bugs, or math errors. Tiny negative values (e.g., `-1e-12`) can stem from floating-point rounding; verify before clamping.
- **Other larger than Total:** Top N mismatch, different sources, or calculation bug.
- **Missing Other:** one side lacks series; do not coerce to 0 without verifying source and scope.
- **Total equals 0:** no basis to divide coverage ratios; distinguish valid zero traffic from missing data.

If clamping floating-point noise, document the rule explicitly; never clamp negative bugs to 0 just to hide broken logic.

## 8. Which Quantities Can Roll Up into `Other`?

Subtraction works only for **additive quantities**, **disjoint groups**, and consistent definitions.

| Quantity | Can compute Other by subtraction? | Condition or explanation |
|---|---|---|
| Total requests by route | **Yes** | Each request belongs to one route group; same window |
| 5xx errors by route | **Yes** | Error numerator grouped under same definition |
| Request rate (requests/s) | **Yes** | Same rate window and evaluation timestamp |
| Bytes transferred by service | **Yes, if additive** | No double-counting across layers |
| Total CPU usage by container | **Conditionally** | Verify unit, entity, and additivity rules |
| Error ratio (%) | **No direct subtraction** | Needs separate error numerator and request denominator |
| p95/p99 latency | **No** | Percentiles are non-additive; requires distribution data |
| Mean latency | **No direct subtraction** | Needs total latency sum and request count for weighted mean |
| Distinct users | **Generally no** | One user can hit multiple groups; requires set semantics |
| Sampled trace count | **Conditionally** | Can sum observed traces, but cannot infer total real requests |
| Error log count by service | **Conditionally** | Counts log entries, not HTTP errors |
| Rows displayed in Table | **No** | UI may have filtered, limited, or paginated rows |

### 8.1. Never Compute "Other p95" by Subtracting Percentiles

Suppose Top 5 has p95 latency 700 ms and overall has p95 800 ms. You **cannot** say Other p95 is 100 ms. Percentiles characterize distributions, not sums.

To get Other's p95 by route, **filter to the routes in Other** and compute the quantile over **that subset's latency distribution**, e.g., aggregating matching histogram buckets before calling `histogram_quantile`. Subtracting p95s or averaging per-route p95s is wrong.

### 8.2. Other Error Ratio Uses Separate Numerator and Denominator

When Top N is picked by traffic, compute:

\[
\text{OtherErrorRate}
=
\frac{\text{TotalErrors}-\text{TopErrors}}
     {\text{TotalRequests}-\text{TopRequests}}
\]

Here **TopErrors** must sum errors for **the exact same routes selected into Top N traffic**, not a separate Top N chosen by error count. Mixing two different group sets yields a number that is not the error rate of Other.

Using the table in Section 2:

- Top 5 traffic: 950 requests, 19 errors.
- Other: 1,000 − 950 = **50 requests**; 28 − 19 = **9 errors**.
- Other error ratio = 9/50 = **18%**.
- Total error ratio = 28/1,000 = **2.8%**.

Never compute **2.8% − 2% = 0.8%** and call it Other's error rate. Ratios cannot be added or subtracted like counts.

### 8.3. Top N by Errors vs. Top N by Traffic

If Top N is selected by 5xx errors:

- Top N may include low-traffic routes with many errors.
- Other must be computed relative to **that error-ranked Top N set**.
- To show traffic and error ratio alongside those routes, keep **the exact same selected routes** rather than running independent Top N queries per column and joining by row position.

**Rule:** Each table needs one **selected group set**, one **ranking criterion**, and all extra metrics computed **over that same group set**.

## 9. Top N Table and `Other` Row in Grafana

### 9.1. Desired Table Model

Example table for Top 5 by traffic:

| Group | Requests/5m | 5xx errors/5m | Error rate | Notes |
|---|---:|---:|---:|---|
| /checkout | 420 | 2 | 0.48% | Top traffic |
| /products | 250 | 5 | 2.00% | Top traffic |
| /search | 130 | 0 | 0.00% | Top traffic |
| /cart | 90 | 9 | 10.00% | Top traffic |
| /login | 60 | 3 | 5.00% | Top traffic |
| **Other (2 routes)** | **50** | **9** | **18.00%** | Not a single route |
| **Total** | **1,000** | **28** | **2.80%** | All routes |

These figures illustrate table organization only, not live Prometheus results. When measured via **rate()** and **increase()**, values may be floats due to Prometheus estimation/extrapolation on counters; do not assume integers.

### 9.2. Meaningful Transformation Sequence

If building a Table from multiple queries using transformations:

~~~text
Prometheus queries (by route, matching time range)
      ↓
Select fields / Reduce to one value per route if needed
      ↓
Join on route label, never by row position
      ↓
Calculate field: error ratio = errors / requests
      ↓
Sort by chosen ranking criterion
      ↓
Keep Top N
      ↓
Append independently computed, properly defined Other/Total
      ↓
Organize fields, Unit, thresholds, Data links
~~~

This sequence is a **conceptual processing pipeline**; not all Grafana versions have a built-in "Append Other" transformation. In many setups, computing Other in backend/separate queries and placing side-by-side panels is **clearer and easier to audit** than complex transformation chains.

**Warning:** computing a total via **Reduce after already applying Limit N rows** only sums Top N, never the full Total. Accurate Other requires keeping an **untruncated Total query**.

### 9.3. Sorting Must Use Numeric Fields

A Table showing `"100 ms"`, `"20 ms"`, `"9 ms"` must sort on **numeric fields**, not formatted text strings, because string sorting scrambles order. Use Grafana **Unit** formatting post-query rather than converting numbers to text in queries.

When sorting by error ratio, display **request count** alongside it so viewers catch 100%-error single-request routes.

### 9.4. Never Confuse the `Other` Row with a Real Telemetry Label

A dashboard-synthesized **Other** row does not mean an application instrumented `route="Other"`. It is a **presentation-level aggregate group**.

Document in the panel description:

> Other = routes outside the Top 5 by requests/5m at evaluation time; error rate is computed from total errors and total requests of that remainder set.

This stops responders from searching logs for a nonexistent `"Other"` route.

## 10. Limiting Groups via Dashboard Variables

Variables like **service**, **environment**, **region**, **cluster**, or **route** let users narrow query scope before ranking. Changing variables can completely alter Top N.

For example:

- **Top 5 checkout routes in prod** differ from **Top 5 checkout routes in staging**.
- **Top 5 routes globally** differ from **Top 5 routes in region A**.
- Selecting **All** may evaluate Top 5 across every service or return thousands of series depending on the expression.
- Multi-value variables interpolate into filter expressions; verify the actual executed query in Query Inspector/Explore.

### 10.1. Put Scope Right in the Title and Description

Instead of **"Top 5"**, write:

- **"Top 5 routes by RPS — checkout, prod, 5m"**
- **"Top 10 namespaces by error log count — 1h"**
- **"5 nodes with least free disk — cluster A"**

If a filter alters the definition of "Total", ensure **Other and Total queries apply the exact same filter**.

### 10.2. "All" Selection Does Not Mean "All Groups Are Shown"

If a user picks **All services** on a panel running `topk(5, ...)`, output still contains only five leaders **from the full selection**. Viewers may mistake "All" for "every service is visible." Clarify this via title, coverage callout, or an Explore link.

## 11. Time, Ranking Churn, and Evaluation Window

### 11.1. Point-in-Time Ranking vs. Full-Window Ranking

In Prometheus, `topk(5, sum by(route)(rate(...[5m])))`:

- In **Instant** mode: ranks by 5m rate at one timestamp T.
- In **Range** mode: re-ranks **at every step T**; the list shifts over time.

If you want **"Top 5 routes with the most total requests over 24h"**, consider evaluating `increase(counter[24h])` at the end timestamp, picking Top N, and then querying history for those fixed routes. Keeping a fixed route list across a range depends on backend, query design, and Grafana capabilities.

Instant query picking over a 24h span:

~~~promql
topk(
  5,
  sum by (route) (
    increase(http_requests_total{
      service="checkout", environment="prod"
    }[24h])
  )
)
~~~

This estimates counter growth over the 24 hours before evaluation time. Changing the dashboard time range leaves **`[24h]` fixed** unless you intentionally use macros and verify semantics.

### 11.2. Query Step Affects Visible Lines and Spikes

If a Range query uses a 5-minute step, a 30-second route spike may miss every evaluation step and never appear in Top N. Using a 15-second step captures it if raw scrapes are frequent enough and the window does not smooth out the spike.

Do not confuse:

- **Scrape interval:** how often Prometheus collects samples.
- **Range query step:** spacing between `topk` evaluation points.
- **Rate window `[5m]`:** lookback span estimating requests/s at each point.
- **Refresh interval:** how often the browser re-runs dashboard queries.

### 11.3. Churn After Deployments

A newly deployed route can enter Top N and push an older route out, even when total traffic stays flat. That is **ranking churn**, not necessarily missing data.

To investigate:

1. Check whether Total and Other shifted abnormally.
2. Inspect old/new route labels; did the new service version rename routes?
3. Inspect the same time range in Explore instead of relying only on current Top N.
4. Pin critical services/routes in a fixed table to track pre- vs. post-deploy behavior.
5. Never assume a route leaving Top N stopped serving traffic.

## 12. Data Quality and Cardinality

### 12.1. Rapidly Changing Groups May Indicate Instrumentation Bugs

Common mistakes:

- Putting **raw URL paths** with user IDs in labels instead of route templates.
- Putting **request_id**, **trace_id**, session IDs, emails, or timestamps into metric labels.
- Changing label schemas across versions so one route splits into multiple names.
- Missing **route** or **environment** labels on some instances, creating blank/unknown groups.
- Inconsistent label naming across multiple backends.

How to spot it:

- Series count explodes without corresponding traffic growth.
- Top N fills with nearly identical labels differing only by IDs.
- Other remains huge even after increasing N.
- Multi-query joins drop rows or fail due to mismatched labels.

**Limiting displayed rows never fixes source cardinality.** Sustainable fixes require fixing instrumentation, standardizing schemas, bounding dynamic labels, and grouping by stable dimensions.

### 12.2. Missing Data and Zero Values

For a route with zero requests in a window:

- If the counter series still exists with enough samples, rate can evaluate to **0**.
- If the series never existed or went stale, queries return **No data**, not 0.
- If a route had traffic yet no 5xx counter series ever appeared, `errors / total` may drop the route; check schema and valid zero handling.
- Rows dropped by `topk`/limits differ from routes absent in the datasource.

Never silently fill all No data with 0 before ranking, as it masks telemetry outages.

## 13. Logs in Loki: Which Groups to Top and What Are the Limits?

With Loki, distinguish **grouped log entry summaries** from **raw log lists**.

### 13.1. Top Services by Error Log Count

Suppose Loki has stream labels `service_name`, `env` and JSON logs with field `level`:

~~~logql
topk(
  5,
  sum by (service_name) (
    count_over_time(
      {env="prod", service_name=~".+"}
      | json
      | level="error"
      [5m]
    )
  )
)
~~~

Illustrative example. It counts **error log lines ingested in a 5-minute window** and picks the top five services. Never call this "failed requests" since one request can emit multiple logs.

As with metrics:

- For **Other error log count**, compute **total log count − Top N log count over the same set**.
- For **request error rate**, do not substitute log counts for request counters without verified correlation.
- Streams lacking `service_name` are excluded by `service_name=~".+"`; document why and whether they still appear in Total.

### 13.2. Log Line Limits Differ from Top N Services

When viewing raw logs in Explore:

- **Limit** caps how many log lines return/render in the range.
- Seeing 1,000 lines does not mean only 1,000 logs occurred in that period.
- Newest-first vs. oldest-first ordering determines what lands on page 1.
- For totals or Top services, run an accurate **metric query**, never count UI rows.
- Loki backends enforce query timeouts, line limits, retention, and tenant rules.

Log line limits manage raw event volume; Top N services manage **aggregated groups**. Do not confuse them.

### 13.3. Keep the Path from Aggregate to Raw Logs

If a Table puts `checkout` first in error logs:

1. Note service, env, and query time window.
2. Open Explore Loki with matching filters and window.
3. Inspect messages, error types, or correlation IDs.
4. If `trace_id` exists, follow the data link to Tempo where configured and authorized.
5. Cross-check failed request metrics rather than treating log volume as business impact.

If a service sits inside Other, provide a way to drop Top N or open the full list to investigate it.

## 14. Traces in Tempo: Search Result Limits Are Not `Other`

Tempo stores traces/spans; a TraceQL search might look like:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Tempo and Grafana let you search by service, time, duration, attributes, and cap returned traces. However:

- **Limit = 100 traces** does not mean **Top 100 slowest traces across the whole system**.
- A truncated trace list does not have an **Other** bucket of "unseen traces."
- Sampling drops traces for many requests; never estimate total request volume from trace search hits.
- Compatible TraceQL metrics/metrics-generator outputs are separate aggregate queries—verify version and semantics.

To investigate effectively:

1. Use Prometheus metrics to identify the service and anomaly window.
2. Open Tempo with matching time range and filters.
3. Inspect failing/slow traces, not merely the first page.
4. Check sampling, retention, and search limits if expected traces are missing.
5. When summarizing latency by service, never compute "Other p95" by subtracting individual p95s.

**Each data source has its own limit semantics.** Never copy metrics Top N habits straight to trace searches without checking data types.

## 15. Presentation Strategies So `Other` Doesn't Become a Blind Spot

### 15.1. Surface Coverage

Helpful companion metrics:

| Indicator | Formula | Purpose |
|---|---|---|
| **Coverage** | TopN / Total | Shows what share of traffic is visible |
| **Other share** | Other / Total | Shows how much data is collapsed |
| **Other error share** | OtherErrors / TotalErrors | Shows how many errors sit outside Top N |
| **Other error ratio** | OtherErrors / OtherRequests | Flags whether hidden groups have high error rates |
| **Total** | Unbounded sum | Baseline so small groups are not forgotten |

In Section 2's example:

- Top 5 coverage = 950/1,000 = **95% of requests**.
- Other traffic share = 5%.
- Other error share = 9/28 ≈ **32.14%**.
- Other error ratio = 18%.

95% traffic coverage sounds high, yet **32.14% Other error share** proves hidden groups matter. Coverage criteria should reflect **the risk you need to catch**, not traffic share alone.

### 15.2. Enable Drill-Down from `Other`

An `Other` row is unhelpful if responders cannot see inside it. Design:

- A data link to **Explore with the same datasource/time range**, dropping the Top N limit.
- A detail dashboard with service/region filters and a complete group table.
- A **Bottom/Next N** table when inspecting tail groups.
- A dedicated panel for **critical services/routes even when outside Top N**.
- Clear notes stating what Other holds, which criterion chose Top N, and how variable changes affect scope.

Never create a fake `route="Other"` data link when the backend lacks that label; links must query **real groups** or open the full list.

### 15.3. Never Hide SLO-Critical Groups

If a low-traffic payment route drives revenue directly, pin it permanently regardless of whether it makes Top 5 by RPS.

A strong dashboard layout:

- **Pinned KPIs:** `/payment`, `/checkout`, and core SLOs.
- **Dynamic Top N:** routes by error count or request rate.
- **Other + coverage:** aggregate remainder and share.
- **Full Explore:** lookup across all routes during incidents.

Thus Top N aids triage without becoming the sole decider of what gets monitored.

## 16. Guide to Building an Intentional Top N Panel

### 16.1. Step 1 — Define Question and Entities

Target goal: **“Top 5 routes by requests/second in checkout prod at end time, plus remaining traffic outside them.”**

Document:

- Metric: HTTP counter-based request rate.
- Group: normalized route template, not raw path with IDs.
- Environment: prod; service: checkout.
- Window: 5m rate.
- Query mode: Instant for current ranking.
- N: 5.
- Other: total traffic minus Top 5 traffic at the same timestamp.

### 16.2. Step 2 — Verify Metric and Labels in Explore

Assuming instrumentation matches the example:

~~~promql
sum by (route) (
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Check route count, labels, values, unit, time range, and target scrapes. If empty, debug metric name, environment label, route label, scrape health, and data timestamps before building the panel.

### 16.3. Step 3 — Build Query A (Top 5)

Use Section 7.2's expression in a Table or Bar gauge.

- Set **Sort descending** by requests/s if needed.
- Display the `route` label.
- Title: "Top 5 routes by RPS (5m) — checkout/prod".
- Do not pick unit "requests" if the query yields **requests/s**.
- Do not assume five routes always exist; fewer than five is normal.

### 16.4. Step 4 — Build Query B (Total) and Query C (Other)

Use Sections 7.3 and 7.4. Set display names:

- **Total requests/s**.
- **Other requests/s — outside Top 5**.

If merging into one Table via transformations, check schema/labels and ensure Other displays clearly as an **aggregate row**, not a real route.

### 16.5. Step 5 — Add a Reconciliation Check

At the same evaluation timestamp:

\[
\text{Total} \approx \text{TopN Sum} + \text{Other}
\]

The approximate sign accounts for minor floating-point rounding or slight timestamp skews across queries. Investigate significant mismatches instead of marking checks "passed."

### 16.6. Step 6 — Check Whether `Other` Demands Attention

Using available metrics, consider also displaying:

- Other share = Other / Total when Total > 0.
- Error rates of Top N and Other computed from matching numerators/denominators.
- Critical routes outside Top N.

If Other share grows or Other's error rate spikes, open the detail dashboard/Explore, raise N carefully, or add pinned groups.

### 16.7. Step 7 — Test Across Variables and Time Windows

Vary:

1. Environment (lab/staging/prod if permitted), noting differences.
2. Region or service.
3. N from 5 to 10 if parameterized via variable and backend expression supports it.
4. Time range and Instant vs. Range mode.
5. Groups with missing labels.
6. Zero traffic, missing series, and backend error scenarios.

After each change, verify in Query Inspector that Total and Other still share identical filters/time ranges.

## 17. Grafana Verification Lab

### 17.1. Starting Assumptions

Assume Grafana connects to a Prometheus datasource with at least one collected metric. Many labs may only have Prometheus's own **`up`** scrape metric; you can practice `topk` syntax over jobs/instances without business routes to build checkout's Other example.

If route counters are absent:

- Use real existing labels/metrics for query/sort/limit exercises.
- Compute example tables manually to understand Other.
- Note **"checkout ingestion unverified"** rather than fabricating data.
- Do not inject fake production metrics or alter pipelines outside lab scope.

### 17.2. Part A — List All Groups

Open Explore, select Prometheus, and run a multi-series query known to exist:

~~~promql
sum by (job) (up)
~~~

Here `sum by(job)(up)` returns the count of successfully scraped targets per job at evaluation time; it is not request count. Use it purely to practice grouping and ranking. If real route metrics exist, use Section 16.2's query.

Record group count and labels. Never use `up` to conclude checkout business quality.

### 17.3. Part B — Select Top 3 Groups

~~~promql
topk(3, sum by (job) (up))
~~~

Select Instant to inspect current Top 3 groups. Compare against the unbounded query; explain why fewer groups appear and why **`topk()` does not create an Other group**.

If fewer than three jobs exist, fewer than three results is expected. When jobs tie, check tie behavior and sort order.

### 17.4. Part C — Simple `Other` Using `up`

To practice subtraction over the exact same group set:

~~~promql
sum(up)
-
sum(
  topk(3, sum by (job) (up))
)
~~~

Here, Other is **the count of successfully scraped targets belonging to jobs outside the Top 3** at evaluation time. It does not represent job count or request count and does not mean "healthy service" in general; use solely to practice additive subtraction.

Record Total, Sum Top3, and Other. Verify Total = Sum Top3 + Other with valid data.

### 17.5. Part D — Sort, Limit, and Display in Table

Create a Table from multi-group data:

1. Query all groups.
2. Inspect frames and fields.
3. Sort descending by numeric field.
4. Test displaying only three rows via transformation or version-supported option.
5. Compare against backend **`topk(3)`**.
6. Inspect Query Inspector and returned series count to separate UI limit from query reduction.

If your Grafana version lacks a **Limit transformation**, do not install plugins arbitrarily; note the version constraint and use PromQL `topk`.

### 17.6. Part E — Analyze the Checkout Example

Using the Section 2 table:

- Select Top 5 by requests.
- Compute Top 5, Other, and Total requests and errors.
- Compute Other error rate.
- Compare Top 5 by requests against Top 5 by errors.
- Explain why `/payment` hides in a traffic table yet matters critically to operations.

**Reference check:** Top 5 = 950 requests and 19 errors; Other = 50 requests and 9 errors; Other error ratio 18%; Total error ratio 2.8%.

### 17.7. Part F — Observe Ranking Churn

If your environment has fluctuating traffic:

1. Run Top N as Instant and record the route list.
2. Run the same expression as Range over 30 minutes.
3. Count total distinct series appearing across the range.
4. Identify routes that entered Top N only temporarily.
5. Explain why Time series shows more than N lines despite `topk(N)`.

If lab traffic is static, use theoretical walkthroughs and note "ranking churn not observed" instead of artificially breaking things.

### 17.8. Results Recording Table

| Check | Result to record | Criterion |
|---|---|---|
| Initial groups | Group count, labels, query | Matches group definition |
| Top N | N, criterion, list/values | Ordered with unit |
| Total | Unbounded query | Matching scope and window |
| Other | Total − Top N | Not unexpectedly negative, accurately described |
| Coverage | Top N / Total | Meaningful when Total > 0 |
| UI Limit | Displayed rows vs. backend series | Pagination/limit not confused with `topk` |
| Ranking churn | Series count across range | Understands per-step `topk` |
| Drill down | Link or detail query | Hidden groups remain inspectable |
| Missing data | How panel renders absence | No data not blindly turned into 0 |

**Completion criterion:** Learner demonstrates Top N selects by a single defined criterion, Other is computed from the exact matching population/scope, and omitted groups remain reachable via query/drill-down.

## 18. Case Study: Incident in a Group Excluded from Top Traffic

Suppose checkout's dashboard shows only Top 5 routes by traffic. A payment route **`/payment`** handles only 3% of requests and sits in Other, yet suffers a 20% error rate.

~~~mermaid
flowchart TD
    A["Dashboard: Top 5 traffic"] --> B["Other is only 5% of traffic"]
    B --> C{"How many errors and what error rate in Other?"}
    C -->|High| D["Open unbounded table / Explore"]
    C -->|Unknown| E["Compute OtherErrors / OtherRequests"]
    E --> D
    D --> F["Spot /payment and /health"]
    F --> G["Compare absolute errors, traffic, and error rate"]
    G --> H["Open Loki by route/service/time"]
    H --> I["Open matching trace in Tempo if available"]
    I --> J["Assess cause, impact, and action"]
~~~

### 18.1. What Happens If `Other` Is Omitted?

A **Top 5 error ratio of 2%** Stat panel makes operations think checkout errors are mild, while **Total error ratio is 2.8%** and **Other error ratio is 18%**. Responders lose visibility into low-traffic, high-failure routes.

### 18.2. Improving the Design

- **Top traffic** table shows where request volume concentrates.
- **Top absolute errors** table highlights where the most errors occur.
- A pinned **critical routes** list ensures `/payment` never vanishes.
- An **Other traffic + Other error ratio** panel alerts visually when tail risk spikes.
- Data link to Explore avoids fake `route="Other"` and instead queries all routes in scope.

**Note:** At low traffic, error ratio is noisy; always inspect request count, window, and business impact before concluding.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | How to check and fix |
|---|---|---|
| Top N lacks ranking criterion | Viewers do not know what priority the table reflects | Put metric, window, and unit in title |
| Sorting formatted text values | `100, 20, 9` sorts wrongly | Sort numeric fields before unit formatting |
| Limiting before computing Total | Total sums only visible rows | Compute Total via an unbounded query |
| Computing `Other = Total − TopN` with mismatched filters | Negative/wrong remainder | Align service/env/time/labels |
| Subtracting two ratios to get Other ratio | Mathematically invalid | Compute separate numerator and denominator |
| Subtracting p95/p99 to get Other percentile | Statistically meaningless | Filter Other subset and compute from histogram |
| Top N by traffic joined with Top N by errors | Merges two mismatched group sets | Pick group set once; compute all columns for that set |
| Treating Other as real `route="Other"` label | Data link finds nothing | Label Other as synthetic aggregate and link to full query |
| Running `topk` in Range assuming fixed N lines | Top N changes at every timestamp | Distinguish point-in-time T vs. full-window ranking |
| Ties around rank N | Selected groups flicker across refreshes | Note ties, add deterministic display/investigation rules |
| Top error ratio on tiny traffic | Single failing request hits 100% | Add count column or minimum traffic condition |
| Raw URLs with IDs in route labels | Cardinality explosion, huge Other | Normalize to route templates |
| Hiding missing labels inside Other | Masks instrumentation errors | Track Unknown separately |
| Using Table pagination to claim lightweight queries | Backend may still return all rows | Measure in Inspector; optimize source query |
| Assuming Loki line limit is Top N services | Under-counts logs | Separate raw lines from aggregated metric queries |
| Assuming Tempo search limit creates Other | Misreads trace coverage | Check sampling/search/retention |
| Treating absent series as 0 | Hides source outages | Distinguish No data, 0, and stale |
| Viewing only Top traffic during error triage | Misses low-traffic failing routes | Add Top errors, critical routes, and Other |
| Other grows silently with no alert | Masks shifting long-tail distribution | Surface coverage and inspect breakdown |

## 20. Self-Assessment Exercises

### Exercise A — Compute Top N and `Other`

Using Section 2's table, select **Top 5 by request count**.

1. Name the five selected routes.
2. Sum Top 5 requests.
3. Sum Top 5 errors.
4. Compute Other requests and errors.
5. Compute error rates for Other and the entire system.
6. Explain why Other's error rate does not equal Total ratio minus Top ratio.

**Answer:** Top 5: `/checkout`, `/products`, `/search`, `/cart`, `/login`; 950 requests; 19 errors; Other: 50 requests / 9 errors, 18%; system-wide 2.8%. Ratios must be computed from numerators/denominators of the exact group set.

### Exercise B — Pick the Right Criterion

For each goal, select Top N/Bottom N, criterion, and companion checks:

1. Find the route affecting the most requests when 5xx spikes.
2. Find the route with the highest 5xx rate while avoiding low-traffic noise.
3. Find the node with the least free disk space.
4. Find the namespace emitting the most error logs.
5. Monitor a critical payment endpoint despite low traffic.

**Hints:** (1) Top errors/s; (2) Top error ratio with minimum requests and counts; (3) Bottom free bytes; (4) Top error log count noting logs ≠ requests; (5) pinned critical route alongside Top N.

### Exercise C — Debug Negative `Other`

A panel reports Total RPS = 100, Top 5 sum = 115, Other = -15.

List at least five hypotheses to investigate, such as mismatched query filters, mismatched time ranges/evaluation timestamps, grouping double-counts, unit mismatches, broken transform joins, duplicated regions/instances, or backend data skew.

Explain why you must not clamp with **`max(Other, 0)`** before finding the root cause.

### Exercise D — Top N Shifting Over Time

Why can a Range query chart with **`topk(5, ...)`** display eight lines? Explain per-step ranking vs. selecting five fixed routes for the whole hour. Propose a design for "view the history of the five routes with the highest total requests in 1 hour".

### Exercise E — Percentile of `Other`

System-wide p95 latency = 800 ms; Top N p95 = 700 ms.

1. Can you say Other p95 = 100 ms?
2. Given classic histogram buckets broken down by route, how do you compute Other p95?
3. Why must you isolate the excluded routes before aggregating buckets?

**Guidance:** Never subtract percentiles. Identify/filter the Other route set, aggregate its histogram buckets, then compute `histogram_quantile` cleanly with consistent window/data semantics.

### Exercise F — Build an Auditable Top N Dashboard

Create a Table/Bar gauge containing:

- Top 5 by request rate;
- a Total Stat;
- an Other Stat;
- coverage % when Total > 0;
- a description explaining Other holds groups outside Top 5 at evaluation time.

Record exact PromQL, datasource UID, environment, time range, query mode, step/window, and a `Total ≈ Top5 + Other` check.

### Exercise G — Limited in Grafana or Backend?

A Table pulls 20,000 rows from SQL or a Prometheus-compatible backend. A user turns on pagination at 20 rows per page.

- Can you say the backend returned only 20 rows?
- Can you say the table shows the Top 20?
- At which layer must you design to cut query load while preserving Other?
- What evidence in Query Inspector proves the query changed?

### Exercise H — From Table to Logs and Traces

In a Top errors dashboard, `checkout` spikes at 14:20. Describe opening Loki logs by service/time, grabbing a `trace_id` if present, and opening Tempo. If the service sits inside Other, how must the investigation path adapt?

**General passing criterion:** every answer specifies which metric selected the groups, what remains hidden, whether the metric is additive, and where evidence can be verified.

## 21. Table/Top N Panel Acceptance Checklist

- [ ] Operational question and ranking criterion defined.
- [ ] Groups clearly keyed by label/field without noisy high cardinality.
- [ ] N fits screen space, distribution, and group criticality.
- [ ] Service/env/region, calculation window, and unit clearly stated.
- [ ] Top N applied on properly calculated **numeric values**.
- [ ] Multi-series/field data grouped and joined by labels, never row position.
- [ ] Distinguished query `topk` from UI Sort/Limit and Table pagination.
- [ ] Total computed over unbounded dataset, not post-Limit data.
- [ ] Other handled intentionally: computed accurately, hidden with coverage note, or full table retained.
- [ ] Other subtraction used only for disjoint groups and additive metrics.
- [ ] Never subtracted ratios, percentiles, or distinct counts to fake Other.
- [ ] Errors, requests, and ratios columns share **the exact same Top N group set**.
- [ ] Coverage/Other share shown alongside long-tail risk checks.
- [ ] Unknown/missing labels tracked separately.
- [ ] Accounted for ranking churn when using `topk` in Range queries.
- [ ] Query step, scrape, and rate window do not miss important spikes.
- [ ] Minimum traffic evaluated when ranking by error rate.
- [ ] Missing data/No data never defaulted to 0.
- [ ] Explore/drill-down path exists for omitted groups.
- [ ] Reconciled `Total ≈ TopN + Other` on the same datasource and timestamp.
- [ ] Logs/Traces limits scoped using Loki/Tempo's native semantics.
- [ ] Security and data access permissions preserved in data links.
- [ ] Title, description, and thresholds prevent reading "Top N = everything."

## 22. Key Takeaways

**Limiting groups is a question-design decision, not merely a UI choice.** Pick **Top/Bottom on the right metric**, size **N by coverage**, and handle omitted groups intentionally.

For additive counts or rates such as requests or errors, compute **Other = Total − TopN sum** when every query shares identical scope and evaluation time. For **error ratios**, compute separately from errors and requests; for **p95/p99** and non-additive statistics, never add or subtract pre-aggregated numbers.

A strong table always clarifies **which groups are ranked**, **where the rest went**, **how viewers dig into them**, and **whether the full system is faithfully represented**. In Grafana, verify through Explore, Query Inspector, total reconciliation, and linked Loki/Tempo evidence before basing incident decisions on Top N views.
