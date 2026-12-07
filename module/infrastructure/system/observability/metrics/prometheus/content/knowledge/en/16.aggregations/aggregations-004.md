# topk, bottomk, and the Limits of Time-Varying Rankings

## Lesson Objectives

In an observability system with hundreds of hosts, Pods, or services, operators rarely want to view every time series on a single chart. Two familiar questions are:

- **Which machine is consuming the most CPU?**
- **Which filesystem has the lowest available space ratio?**

PromQL provides two aggregation operators well suited for this style of query: `topk(k, v)` selects the elements with the **largest values**; `bottomk(k, v)` selects the elements with the **smallest values** from an instant vector. However, the top group can change between evaluations. Therefore, **`topk(5, ...)` in a range query does not necessarily produce a graph with only five lines**.

This lesson belongs to the **Aggregations** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It connects metric collection via scrape, service discovery, and relabeling with label design, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality optimization. The focus is on **point-in-time ranking semantics**, limitations when rankings shift over time, and choosing queries suited to dashboard or alerting goals.

After this lesson, you will be able to:

1. Write `topk` and `bottomk`, and explain how they **preserve the original labels of the selected elements**.
2. Use `by (...)` and `without (...)` to rank **independently within each group**, and distinguish that from `sum by (...)`.
3. Build Top N queries by **current value**, **Counter rate**, or **normalized ratio**.
4. Analyze a multi-timestamp table and explain why a range query chart shows more than `k` series.
5. Choose between **dynamic per-step Top N** and **fixed Top N selected at the end of or across the range**.
6. Understand the effects of `step`, changing labels, NaN, native histograms, and missing values.
7. Avoid using Top N in ways that silently drop alerts or falsely assume the query reduces ingest cardinality.

## 1. Getting Started: Top N Selects Elements, Not Sums

Suppose at **12:00** there are five workload Gauges:

```text
example_queue_depth{service="checkout",instance="a"} 90
example_queue_depth{service="checkout",instance="b"} 80
example_queue_depth{service="checkout",instance="c"} 70
example_queue_depth{service="checkout",instance="d"} 60
example_queue_depth{service="checkout",instance="e"} 40
```

This is **illustrative** data. The query:

```promql
topk(2, example_queue_depth{service="checkout"})
```

selects the two series with the largest values at this timestamp:

```text
example_queue_depth{service="checkout",instance="a"} 90
example_queue_depth{service="checkout",instance="b"} 80
```

Meanwhile:

```promql
bottomk(2, example_queue_depth{service="checkout"})
```

selects the two smallest series:

```text
example_queue_depth{service="checkout",instance="e"} 40
example_queue_depth{service="checkout",instance="d"} 60
```

**Important:** `topk`/`bottomk` **do not replace** `90` with rank `1` or `80` with rank `2`; they return the **original metric values** of the selected elements. Likewise, they do not sum them into `170` or average them into `85`.

### 1.1. Syntax

```promql
topk(k, instant_vector)
bottomk(k, instant_vector)

# Grouped form
topk by (group_label) (k, instant_vector)
bottomk by (group_label) (k, instant_vector)

# Group by all labels except the listed ones
topk without (excluded_label) (k, instant_vector)
```

In basic examples, `k` is a positive integer specifying how many elements to keep **per group**. If a group has only three valid elements while `k=5`, Prometheus does not synthesize two dummy series: the group simply returns up to three elements. `k=1` selects the single largest/smallest value **along with its original labels**.

### 1.2. Input and Output

| Property | `topk(k, v)` | `bottomk(k, v)` |
|---|---|---|
| Input | An **instant vector** at evaluation time | An **instant vector** |
| Criterion | **Largest** float sample values | **Smallest** float sample values |
| Output | Subset of at most `k` elements/group | Subset of at most `k` elements/group |
| Returned value | Original sample value, **not rank number** | Original sample value |
| Result labels | **Preserves all original labels of each selected series** | **Preserves original labels** |
| Handles Counter resets? | No; it only ranks input values | No |
| Range query | Re-selects members at **each evaluation timestamp** | Same |

Aggregations like `sum`, `avg`, or `count` create new series with reduced label sets based on grouping. `topk` and `bottomk` are special because they **select actual input elements**, so original labels stay intact.

### 1.3. Comparison with `max`, `min`, and `sort`

```promql
max(example_queue_depth{service="checkout"})

topk(1, example_queue_depth{service="checkout"})
```

`max` reports the **highest value** but typically strips the `instance` label of the winning element when aggregating everything. `topk(1, ...)` returns the **selected instance's series**, useful when you must know *which* machine leads.

`sort_desc(vector)` sorts **all** float samples in descending order within an instant query, rather than selecting Top N. If you only want to keep five elements, use `topk(5, v)` instead of `sort_desc(v)` alone.

## 2. Ranking a Computed Vector, Not Just a Raw Metric

The input to `topk` does not have to be a bare metric. It can be any expression producing an **instant vector**, such as `rate()`, a ratio, arithmetic, or `sum by (...)`.

### 2.1. Top 5 Instances by Requests/Second

```promql
topk(
  5,
  sum by (job, instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
```

Read in order:

1. Select `http_requests_total` Counters for job `checkout`.
2. `rate(...[5m])` estimates requests/second for **each series**, handling Counter resets.
3. `sum by (job, instance)` sums dimensions such as `method`, `route`, and `status` into total request rate **per instance**.
4. `topk(5, ...)` picks up to five **instances** with the highest rates **at evaluation time**.

**Do not use**:

```promql
topk(5, http_requests_total{job="checkout"})
```

when trying to find "which instance is receiving the most requests/sec right now". Raw Counter values are **cumulative totals since process start**, so an old instance can rank first even with low current traffic. Moreover, every `instance,method,route,status` combination would compete separately in the ranking if not aggregated first.

### 2.2. Top 5 Filesystems by Utilization Ratio

Node Exporter example:

```promql
topk(
  5,
  1 -
  node_filesystem_avail_bytes{
    job="node-exporter",
    fstype!~"tmpfs|overlay"
  }
  /
  node_filesystem_size_bytes{
    job="node-exporter",
    fstype!~"tmpfs|overlay"
  }
)
```

The expression `1 - avail/size` measures the **unavailable fraction** across matching label sets. `topk` then selects the filesystems with the highest ratios. Labels `device`, `mountpoint`, and `instance` remain intact as long as the division matches by labels.

**Prerequisites:** verify actual metrics and labels, excluding virtual filesystems or duplicate mounts. Ensure the denominator is greater than 0 and both sides genuinely refer to the same filesystem; do not treat this as an exact "used" percentage across all filesystem types. `avail` can differ from `size - used` on certain filesystems due to reserved blocks, snapshots, and quotas.

To find the **five filesystems with the lowest available percentage**, a more direct query is:

```promql
bottomk(
  5,
  node_filesystem_avail_bytes{job="node-exporter"}
  /
  node_filesystem_size_bytes{job="node-exporter"}
)
```

The two forms relate via `1 - x`, provided they use the **exact same valid series set** and handle denominators and mounts properly for the question.

### 2.3. Top 3 Machines with Highest CPU Activity

```promql
topk(
  3,
  sum by (instance) (
    rate(node_cpu_seconds_total{
      job="node-exporter",
      mode!="idle"
    }[5m])
  )
)
```

The result approximates the number of **non-idle CPU cores in use** per second, because all modes and CPUs of an instance are summed. This is **not** a 0–100% percentage normalized by host CPU count. A 64-core machine can outrank a 4-core machine even at a lower relative utilization.

To rank by **busy fraction relative to core count**, compute an appropriate denominator (e.g., measured CPU/core count) before applying `topk`. Choose the right quantity before comparing ranks.

## 3. `by` and `without`: Top N **Within Each Group**

Suppose at 12:00 we have:

| `job` | `instance` | `example_queue_depth` |
|---|---|---:|
| api | api-a | 90 |
| api | api-b | 70 |
| api | api-c | 30 |
| worker | worker-x | 110 |
| worker | worker-y | 50 |
| worker | worker-z | 40 |

### 3.1. Without `by`: Global

```promql
topk(2, example_queue_depth)
```

Selects only the **2 largest elements across the entire input**: `worker-x=110` and `api-a=90`.

### 3.2. With `by(job)`: Two Elements per Job

```promql
topk by (job) (2, example_queue_depth)
```

The result has **4 series**:

| Group | Kept series |
|---|---|
| api | api-a=90; api-b=70 |
| worker | worker-x=110; worker-y=50 |

Similarly:

```promql
bottomk by (job) (2, example_queue_depth)
```

selects the two smallest elements **per job**: `api-c=30`, `api-b=70`; `worker-z=40`, `worker-y=50`.

**Very common misconception:** `topk by (job) (2, v)` **does not** strip the `instance` label from the output like `sum by(job)(v)` does. For `topk`, `by` defines only the **partitioning used for ranking**, while the chosen elements keep all original labels. That is how you know which instance leads within each job.

### 3.3. What Does `without(instance)` Mean?

```promql
topk without (instance) (2, example_queue_depth)
```

Prometheus forms groups by **all remaining labels after removing `instance` from the grouping key**, then takes up to two elements in **each group**. It does **not** remove `instance` from the kept output series.

For instance, if inputs also carry `environment`, `region`, and `route` besides `job` and `instance`, groups are partitioned across all of those labels too. The result is **not necessarily** equal to `topk by(job)`.

### 3.4. How Many Series Can Grouping Return?

Suppose there are 10 jobs, each with at least 5 instances:

```promql
topk by (job) (3, some_metric)
```

can return **30 series at a single timestamp**, because each job is ranked separately. The parameter `3` limits **elements per group**, **not 3 across the whole query**.

To get the Top 3 jobs by **total request rate** instead of the Top 3 instances within each job:

```promql
topk(
  3,
  sum by (job) (
    rate(http_requests_total[5m])
  )
)
```

`sum by(job)` first produces **one value per job**, and then `topk` ranks those jobs. Changing operation order completely changes the question.

## 4. The Most Important Behavior: Rankings Change Over Time

### 4.1. A Multi-Timestamp Table

Suppose five instances emit the same Gauge, observed across three timestamps:

| Instance | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| A | 90 | 20 | 88 |
| B | 80 | 110 | 15 |
| C | 70 | 60 | 100 |
| D | 60 | 100 | 50 |
| E | 40 | 50 | 70 |

With the expression:

```promql
topk(2, example_queue_depth)
```

the result at **each timestamp** is:

| Evaluation timestamp | Top 1 | Top 2 |
|---|---|---|
| 12:00 | A = 90 | B = 80 |
| 12:01 | B = 110 | D = 100 |
| 12:02 | C = 100 | A = 88 |

At **any single timestamp**, there are only **two** elements. Yet the union of instances appearing in the Top 2 across all three timestamps is **A, B, C, D**: **four** distinct time series.

```mermaid
flowchart TB
    Q["query_range: topk(2, metric), step=1m"] --> T0["12:00 → A, B"]
    Q --> T1["12:01 → B, D"]
    Q --> T2["12:02 → C, A"]
    T0 --> U["Union of labels over the range: A, B, C, D"]
    T1 --> U
    T2 --> U
    U --> G["Chart can have 4 lines, each containing only points where it entered Top 2"]
```

This is **correct behavior**, not Prometheus ignoring `k=2`.

### 4.2. Why Can a Range Query Return More Than k Series?

HTTP `/api/v1/query_range` evaluates the expression across a sequence of timestamps:

```text
start, start + step, start + 2*step, ... <= end
```

At **each step**, Prometheus obtains the instant vector and executes `topk(2, ...)` independently. The API merges results by series label set to construct time lines. Whenever Top 2 membership changes between steps, the API keeps every series that ever entered the top group.

For the example above, a point representation looks like:

| Series | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| A | 90 | *(not selected)* | 88 |
| B | 80 | 110 | *(not selected)* |
| C | *(not selected)* | *(not selected)* | 100 |
| D | *(not selected)* | 100 | *(not selected)* |

The "not selected" cells have **no sample returned by `topk` at that step**, even though the underlying metric had valid samples in TSDB. **Do not treat them as 0.** They simply **were not in the Top 2 at that step**.

Whether Grafana connects sparse points of the same series into a continuous line or displays `No value` in a particular way depends on panel configuration; check both panel settings and raw API data to avoid confusion.

### 4.3. `bottomk` Has the Same Time Limitation

On the same data, consider:

```promql
bottomk(2, example_queue_depth)
```

| Evaluation timestamp | Bottom 1 | Bottom 2 |
|---|---|---|
| 12:00 | E = 40 | D = 60 |
| 12:01 | A = 20 | E = 50 |
| 12:02 | B = 15 | D = 50 |

The union of instances appearing in the Bottom 2 is also **four** series: E, D, A, B. Thus, **multiple lines in a range query is not unique to `topk`**; `bottomk` also re-selects members at every step.

### 4.4. What `k` Actually Guarantees

For ungrouped `topk(2, metric)`, at **each evaluation timestamp with enough valid float samples**, Prometheus returns **at most two elements**. It does **not** guarantee:

- That the entire range query has only two series names.
- That those two elements stay on top at **every timestamp** in the range.
- That an element once in the top remains in results at later steps.
- That results between two steps have **stable or identical ordering**.
- That every selected series has continuous data across the whole range.

This limitation is the **semantics** of repeated evaluation; it cannot be fixed merely by tweaking Grafana legend colors.

## 5. Sort Order: Instant Query vs. Range Query

Prometheus documentation specifies:

- In an **instant query**, `topk` returns float samples sorted by **descending value**, and `bottomk` by **ascending value**.
- With `by`/`without`, elements **within each group** are sorted by value; ordering across groups **is not guaranteed**.
- For a **range query**, **value-based sorting does not apply** as in instant queries. A range query has a fixed output order for time series, since no single value ranking holds across all timestamps.

### 5.1. Do Not Read Legend Order as Current Rank

Suppose Grafana displays the legend in order A, B, C, D for a `topk(2, metric)` range query. You cannot conclude A is always first or D is fourth. Legend items may be sorted by Grafana by **name**, **last value**, **mean**, or a panel transform—that is not a general PromQL rule.

To view the **ranking at the current instant**, run an **instant query**:

```promql
topk(5, node_load1{job="node-exporter"})
```

To view **who topped each historical step**, use the corresponding **range query** and expect membership to change.

### 5.2. `sort_desc` Does Not Turn a Range Query into a Fixed Leaderboard

```promql
sort_desc(topk(5, node_load1{job="node-exporter"}))
```

In an instant query, this relates to descending order of current float samples. In a range query, however, `sort_desc` **does not force every timestamp to use the same five series** and does not produce a consistent ranking across time.

For a "Top 5 right now" panel in Grafana, set **Query type: Instant** with an appropriate Table/Stat visualization. For a "How the Top 5 changed" chart, either define **fixed-membership criteria** or accept a changing series set.

## 6. Different Meanings of "Top N Over Time" Are Different Problems

Someone might ask "give me the Top 5 over 24 hours", without specifying which they mean:

| Actual goal | Question | Approach |
|---|---|---|
| **Top N right now** | Five machines with highest req/s at one timestamp | `topk(5, expr)` as an **instant query**. |
| **Dynamic Top N** | At **each minute**, which machines are in Top 5? | `topk(5, expr)` as a **range query**; total series across the range may exceed 5. |
| **Top N at range end** | Pick the top five at `end`, then plot **their full history** | Fix membership with `@ end()` and vector filtering. |
| **Top N by average** | Over 24h, which five machines had the **highest mean value**? | Rank `avg_over_time` over a fixed window, then plot their history. |
| **Top N by peak** | Which five machines hit the **highest maximum** in the range? | Rank `max_over_time` over a fixed window. |
| **Top N by total volume** | Which five services handled the **most total requests** in the range? | Compute `increase` on Counter or equivalent, then `topk`. |

**No single `topk(5, metric)` expression** solves all of the above at once. Your choice of criterion directly determines which items are shown.

## 7. Selecting a **Fixed Group** and Plotting Its History

Use this when the goal is **"show exactly three lines on a 24-hour chart"** rather than seeing who entered Top 3 each minute.

### 7.1. Top 3 at the **End of the Query Range**

Suppose each instance has one `node_load1` series. A regular range query:

```promql
topk(3, node_load1{job="node-exporter"})
```

re-selects the Top 3 at every step, producing more than three lines. To pick the **top three instances at `end`** and plot their history, use:

```promql
node_load1{job="node-exporter"}
and on (job, instance)
topk(
  3,
  node_load1{job="node-exporter"} @ end()
)
```

**How to read this:**

1. The right-hand side `node_load1{...} @ end()` always reads the metric at **the `end` timestamp of the entire range query**.
2. `topk(3, ...)` selects the **same three elements** at every outer evaluation timestamp.
3. `and on(job,instance)` keeps only historical series on the left whose `(job,instance)` pair belongs to the right-hand selection.
4. The **plotted values** come from the left-hand side at **each historical timestamp**, **not** the fixed value at `end`.

In a setup where `(job,instance)` uniquely identifies each series for this query, it plots at most the three selected instances. If `cluster`, `environment`, or other labels also distinguish series, include the appropriate identifying labels in `on(...)` or aggregate first so you do not match multiple series sharing the same instance.

**Limitation:** one of the three instances chosen at `end` may **not have existed** at the start of the history window, may have changed `instance` after a restart, or may have been stale. Its historical line will then have **fewer data points**, not a full 24 hours. Using `@ end()` only fixes **membership**; it does not fabricate samples where none existed.

### 7.2. Top 3 by Average in the Last Hour, Plotting Raw Values

To pick the three hosts with the **highest average load in the last hour of the range query**:

```promql
node_load1{job="node-exporter"}
and on (job, instance)
topk(
  3,
  avg_over_time(
    node_load1{job="node-exporter"}[1h] @ end()
  )
)
```

The right-hand side is computed over a **one-hour window ending at `end`** and remains constant across all outer evaluation steps. The left-hand side still supplies the **raw load history** at each range step.

`avg_over_time()` averages **the samples in the window**, not weighting by irregular durations between scrapes. With regular scrapes this is straightforward; with sparse data or long gaps, consider its meaning and check `count_over_time`.

### 7.3. Top 3 by Highest Peak in 1 Hour

```promql
node_load1{job="node-exporter"}
and on (job, instance)
topk(
  3,
  max_over_time(
    node_load1{job="node-exporter"}[1h] @ end()
  )
)
```

This asks a **very different** question from the average: a host that spiked for just a few minutes may enter the Top 3 by peak without entering the Top 3 by average.

### 7.4. Top N by Average Request Rate Over the View Window

For Counters, compute `rate` **before** averaging over time. To rank **instances by average request rate in the last hour**, use a **subquery**:

```promql
topk(
  3,
  avg_over_time(
    (
      sum by (job, instance) (
        rate(http_requests_total{job="checkout"}[5m])
      )
    )[1h:1m] @ end()
  )
)
```

Here:

- `[5m]` is the window for computing `rate` from raw Counters.
- `[1h:1m]` evaluates the rate expression at 1-minute resolution over a 1-hour window.
- `@ end()` pins the subquery to the **end of the outer query range**.
- `avg_over_time` averages the **computed rate values**.
- `topk(3, ...)` picks three instances by that average rate.

This expression yields the **ranking values** at one point. To plot the historical rate curves of those three selected instances, combine it with the rate expression evaluated at outer steps:

```promql
(
  sum by (job, instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
and on (job, instance)
topk(
  3,
  avg_over_time(
    (
      sum by (job, instance) (
        rate(http_requests_total{job="checkout"}[5m])
      )
    )[1h:1m] @ end()
  )
)
```

This is an **advanced** example: subqueries and multi-level aggregations can be expensive. If used frequently, consider a recording rule for **per-instance request rate** first and rank on the recorded series. Pick a business-meaningful window instead of blindly matching a shifting dashboard duration.

### 7.5. Fixed-Membership Techniques Have a "Lookahead" Consequence

When a range query plots a timestamp **before `end`**, the `@ end()` right-hand side uses results known at the **end of the query range** to pick members. This is intentional for **graphing the history of a group identified later**, but it is **not** proof that a host was already in the Top 3 at that earlier historical time.

For example, host C might spike only at 12:00 at the end of the range, yet appear on the chart starting at 08:00. That means "C belongs to the group chosen at `end`, and here is C's history", **not** "C led the fleet for all 4 hours".

Do not use fixed membership when analyzing **actual Top N at each moment**. In that case, use dynamic Top N and accept changing members.

## 8. Selecting Top N with Dashboard Variables / Two-Step Queries

To control the series list in Grafana without writing long `@ end()` expressions, split it into **two decisions**:

1. Run an **instant query** to find the instance list by a criterion like top average, top peak, or top current.
2. Pass that list as a filter into a **range query** plotting full history, e.g., `instance=~"host-a:9100|host-b:9100|host-c:9100"` (illustrative values).

In Grafana, you can use query variables and interpolation to pick Top N for another panel. Configure the variable to refresh on time range change if selection depends on the dashboard time frame.

**Security/syntax note:** when interpolating label values into regexes, dots, brackets, and special regex characters must be escaped or handled via Grafana's safe formatter/interpolation. Never concatenate arbitrary user strings into `=~` unescaped. A label value `host.example.com:9100` contains dots `.`, which match more broadly than intended if inserted raw into regex.

### 8.1. "Top N by Average" Variable

A reference pattern uses an instant query:

```promql
topk(
  5,
  avg_over_time(node_load1{job="node-exporter"}[24h])
)
```

to extract the five `instance` labels to plot, then feeds them into:

```promql
node_load1{
  job="node-exporter",
  instance=~"host-a:9100|host-b:9100|host-c:9100|host-d:9100|host-e:9100"
}
```

to plot history. This is a **fixed list** illustration; real dashboards should use an evaluated variable with safe substitution rather than manual copy/paste.

Do not wrap the plotting query in `topk(5, ...)` again if your intent is to **keep those exact five instances**, because that would re-select at each step.

## 9. Ties, NaN, Histograms, and Absent Values

### 9.1. Ties at the k Boundary

Suppose:

| Instance | Value |
|---|---:|
| A | 100 |
| B | 70 |
| C | 70 |
| D | 20 |

With `topk(2, metric)`, A is definitely in the highest group; only **one of B or C** can be kept when strictly two elements are chosen. **Do not assume** both B and C are included just because they tie at 70, and **do not rely** on a stable tie-breaking order across steps.

If real data has many series with identical values (e.g., all `up=1`), "Top 3" merely picks **three out of many equal series**, not a meaningful business ranking.

### 9.2. `NaN` and Native Histograms

Per current Prometheus documentation:

- `topk` and `bottomk` operate on **float samples**.
- **Native histogram samples** in the input are **ignored**, emitting an **info annotation** in API contexts that support it.
- `NaN` values are treated as **furthest from the top/bottom group**; never interpret `NaN` as a valid number greater than or less than every number.

If inputs mix float samples and native histograms, fewer elements are eligible for float ranking than the total logical series in the input. For classic bucket histograms, each `_bucket` series is a float Counter, yet taking Top 5 of raw bucket values does **not express highest latency**.

To rank HTTP latency, compute an **appropriate numeric metric** first, such as:

```promql
topk(
  5,
  histogram_quantile(
    0.95,
    sum by (job, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
  )
)
```

This example uses a **classic histogram** and preserves `le` to compute quantiles before ranking by `job`. Results are only meaningful if histogram buckets are well-instrumented, have sufficient data, and are aggregated properly; latency percentiles have their own caveats. Do not apply this exact pattern to **native histograms** without adapting to the real metric format.

### 9.3. Missing Series and Zero Are Different

```promql
bottomk(3, up{job="node-exporter"})
```

If three targets have `up=0`, `bottomk` selects them ahead of `up=1` targets. But if **every target has `up=1`**, `bottomk` still returns three healthy targets because they are the three smallest values present.

Conversely, a target that **vanishes from service discovery** has no current `up` series to select. `bottomk` does not synthesize series for missing targets.

Therefore:

```promql
# Keep only targets currently at up=0, then take up to 3 for quick triage.
bottomk(3, up{job="node-exporter"} == 0)
```

is completely different from `bottomk(3, up{job="node-exporter"})`. And if you need to alert on **all** down targets, never cap the count with `bottomk(3, ...)`; use:

```promql
up{job="node-exporter"} == 0
```

### 9.4. Ranking Negative and Very Low Values

`bottomk` picks the **lowest numeric values**, not necessarily the "worst failure" for every metric. For free bytes, low is bad; for a negative error rate or negative delta, the interpretation differs.

When ranking metrics with different units or hosts of vastly different capacities, **normalize** first: utilization ratio, error fraction, requests/s per capacity, percentage of free space, or properly aggregated latency.

## 10. Step, Scrape Timing, and Shifting Rankings

### 10.1. Range Queries Re-Evaluate Top N at Every Step

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=topk(2, node_load1{job="node-exporter"})' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:10:00Z' \
  --data-urlencode 'step=1m'
```

The client requests evaluations at 12:00, 12:01, ..., 12:10; `topk(2, ...)` runs at **each timestamp**. Each step has at most two ungrouped elements, yet total series over the range can exceed two.

### 10.2. Changing `step` Can Change the Observed Top N Set

If a host spikes CPU briefly during 12:02–12:03 while the client only queries at 12:00 and 12:05, it may **never enter Top N at the sampled range timestamps**, even though raw samples in TSDB recorded the spike.

Lowering `step` from 5 minutes to 30 seconds creates more ranking timestamps, letting a briefly spiking host show up in the result. This does not mean new raw data was collected; it changes the **evaluation grid**.

Conversely, increasing `step` can cause **fewer series to be selected** across the range, with fewer chances to observe rank swaps.

### 10.3. `step` Differs from `[5m]`

```promql
topk(
  5,
  sum by (instance) (
    rate(http_requests_total[5m])
  )
)
```

Suppose scrapes happen every 15 seconds, and the API range query uses `step=1m`:

| Parameter | What it controls |
|---|---|
| `scrape_interval=15s` | How often Prometheus scrapes the underlying Counter. |
| `[5m]` | Raw sample window used to compute **request rate** at each step. |
| `step=1m` | Spacing between repeated evaluations of **rate, sum, and topk**. |
| `k=5` | Number of elements selected **at each step**, not total series across the range. |

Do not try to suppress rank churn by mechanically setting `[5m]` equal to `step`. `rate` needs enough raw samples, whereas `step` governs resolution and query cost.

### 10.4. Longer Windows Smooth Rankings — With Trade-Offs

For example:

```promql
topk(
  3,
  sum by (instance) (rate(http_requests_total[1m]))
)

topk(
  3,
  sum by (instance) (rate(http_requests_total[15m]))
)
```

With dense scrapes, `[1m]` reacts faster to changes, while `[15m]` averages rates and reduces sensitivity to short spikes. Thus the rankings of the two queries **can differ**. A longer window is not always better: it can hide sudden spikes requiring immediate action.

Pick the window based on operational goals, scrape interval, noise level, and historical behavior—not merely to force a dashboard to show five lines.

## 11. `topk` and `bottomk` Are Not Replacements for Incident Alerting

### 11.1. "Top N" Still Returns Results When Everything Is Healthy

```promql
topk(5, http_error_rate_fraction)
```

assuming `http_error_rate_fraction` represents error ratio. Even when **every service has only 0.01% errors**, the expression still returns the top five services. Highest rank **does not imply an SLO breach**.

Similarly:

```promql
bottomk(5, node_filesystem_avail_bytes)
```

still returns five filesystems even if the entire fleet has huge free space. To detect dangerous states, **compare against a threshold**.

### 11.2. Never Cap Incident Count with `bottomk(3, ...)`

An anti-pattern:

```promql
# Alerts on at most 3 low-space filesystems.
bottomk(3, node_filesystem_avail_bytes{job="node-exporter"})
  < 5 * 1024^3
```

If **20 filesystems** drop below the threshold, this query includes **at most 3** in the alert at each evaluation (ungrouped), **missing the other 17**. That cap is desirable for a "Top 3 to inspect first" dashboard, yet usually **wrong** when the goal is alerting on every incident.

An alerting expression covering all of them:

```promql
node_filesystem_avail_bytes{
  job="node-exporter",
  mountpoint="/var"
} < 5 * 1024^3
```

Real alerts may check percentage and combine read-only status or mount types. The core principle: **business conditions drive alerts**, not ranking limits.

### 11.3. Alerting Membership Can "Flap" Across Targets

For example:

```promql
topk(
  3,
  sum by (instance) (rate(http_requests_total[5m]))
) > 1000
```

If many instances exceed 1000 req/s yet only three are selected, the fourth-place instance **is not alerted**, despite breaching the threshold. As ranks shift, a single instance moves in and out of the Top 3, preventing `for: 5m` from staying true continuously and causing flapping alerts.

When the goal is detecting **every overloaded instance**:

```promql
sum by (instance) (
  rate(http_requests_total[5m])
) > 1000
```

Then use Grafana Top N for **visual prioritization**, instead of letting ranking reduce alert coverage.

### 11.4. Distinguish Scrape Errors from Low Values

When an exporter fails to scrape, application metrics may go absent or stale; `bottomk` ranks only **present elements**, without inserting 0 for missing ones. Monitor `up`, service discovery, and expected target counts independently so you never think "only three hosts showed up, so the rest are fine".

## 12. Query Cost and Cardinality

### 12.1. `topk(5, ...)` Does Not Read Only Five Series

To find the five largest elements, Prometheus generally must **discover and evaluate candidates** from the input expression:

```promql
topk(
  5,
  sum by (instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

If `http_requests_total` has millions of raw series, the engine still processes a large candidate set (subject to internal optimizations) before selecting Top 5. Returning only five series **does not mean** the query or TSDB "only uses memory for five series".

`topk` also **does not remove** unselected series from TSDB, does not reduce scrapes, and does not change ingested cardinality.

### 12.2. Practical Ways to Reduce Cost

1. **Filter metric/job/cluster/environment** upfront to exclude irrelevant series.
2. **Aggregate before ranking** when comparing jobs, instances, or services instead of every `route,status` tuple.
3. **Use recording rules** for expensive expressions like multi-dimensional `rate()` and `sum by(instance)`, then rank on the recorded series.
4. **Keep query time range and `step` reasonable**; avoid ultra-fine multi-day range queries when you only need a current snapshot.
5. **Keep labels bounded** (route template, method, status code, service name) instead of request IDs, user IDs, or raw dynamic paths.
6. **Monitor candidate series count**, query result size, and Prometheus resource usage rather than treating Top N as a magic cure for performance issues.

### 12.3. Recording Rule Example for Per-Instance Rate

```yaml
groups:
  - name: api-aggregation.rules
    interval: 1m
    rules:
      - record: instance:http_requests:rate5m
        expr: |
          sum by (job, instance) (
            rate(http_requests_total{job="api"}[5m])
          )
```

With this rule, a dashboard can query:

```promql
topk(5, instance:http_requests:rate5m{job="api"})
```

Rankings can still shift over time: the recording rule **reduces recomputation cost** without **changing `topk`'s range-query semantics**. Recording rules also run on their own evaluation cadence, spacing input samples by `evaluation_interval`/`group.interval`; account for timing semantics when comparing against live expressions.

## 13. Workflow to Validate a Real-World Top N Dashboard

### 13.1. Start from the Business Question

Before writing PromQL, define:

1. **What entity is being ranked?** Instance, Pod, deployment, service, job, cluster, or filesystem?
2. **What quantity is being ranked?** Current Gauge, Counter rate, error ratio, CPU %, p95 latency, or absolute free bytes?
3. **What time criterion?** Value **right now**, value **at each step**, 1-hour average, 24-hour peak, or full-day request volume?
4. **How many (`k`)?** Global or **per group**? With `topk by(job)(5,...)` across 10 jobs, a single timestamp can return 50 series.
5. **How will the result be used?** Triage table, historical chart, capacity planning, or alerts that must cover every target?

"Top 5 busiest CPUs" and "Top 5 highest CPU %" can differ across hosts with different core counts. Likewise, "Top 5 services by **errors/sec**" differs from "Top 5 services by **error %**".

### 13.2. Verify Step by Step in the Prometheus Expression Browser

For a request-rate example, test progressively:

```promql
# 1. Inspect raw Counter and labels
http_requests_total{job="api"}

# 2. Inspect per-series rates
rate(http_requests_total{job="api"}[5m])

# 3. Inspect per-instance sums
sum by (job, instance) (
  rate(http_requests_total{job="api"}[5m])
)

# 4. Rank top 5 instances at a single point in time
topk(5,
  sum by (job, instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

Verify at every step that raw samples are sufficient, selectors are right, and `job,instance` uniquely identifies the entity to compare. If the final query is empty, do not assume `topk` is broken: the cause could be missing metrics, too few samples for `rate`, relabeling changing labels, or too short a window.

### 13.3. Compare Instant vs. Range API

An instant query:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=topk(2, node_load1{job="node-exporter"})' \
  --data-urlencode 'time=2026-12-01T12:05:00Z'
```

A range query with the same expression:

```bash
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=topk(2, node_load1{job="node-exporter"})' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:10:00Z' \
  --data-urlencode 'step=1m'
```

At 12:05, semantically both queries evaluate the same expression over the same data and pick the same Top 2 if parameters match. Yet the range query returns the **history of all selected groups**, so total label sets in the response may exceed two.

Check the **actual timestamps** in the response: if a client aligns `start` differently, there might **not be an exact 12:05 step** to compare.

### 13.4. Check Grafana

In the Grafana Prometheus datasource:

- **Query type: Instant** for rankings **at a single timestamp**, such as Table or Stat panels.
- **Query type: Range** for plotting values over time; `topk` may choose different series at each step.
- **Query Inspector** to inspect `start`, `end`, `step`, and actual returned label sets.
- **Legend/Transformations** to see whether the panel sorts by **series name**, **last value**, **max**, **mean**, or custom settings.
- **Min step/Max data points** to understand why ranking timestamps shift on zoom or refresh.

Grafana may align start/end timestamps to step boundaries. A slight change in start/end can shift `rate` windows and boundary ranks. Never take a series sitting first in the legend as proof that it led across the **entire range**.

### 13.5. Inspect Gaps with Missing Points

When series A has 90 at 12:00, no point at 12:01, and 88 at 12:02, query the metric **without `topk`** at 12:01:

```promql
example_queue_depth{instance="a"}
```

If the raw metric has a point at 12:01 while Top 2 omits A, the gap means A **did not rank high enough** at that step. If the raw metric is also missing, check target scrapes, series staleness, and labels. Those two root causes require different fixes.

## 14. Common Mistakes

| Symptom | Possible reason | Remediation |
|---|---|---|
| `topk(5, metric)` draws 17 lines on graph | Top 5 membership changes across evaluation steps | Accept dynamic Top N or fix membership via end/average/peak. |
| Top 5 table shows multiple rows for one host | Input has extra labels like `method`, `status`, `route` | `sum by(job,instance)` or proper aggregation before `topk`. |
| An old machine always leads Top requests | Ranking raw cumulative Counter values | Apply `rate(counter[5m])` before ranking. |
| `topk by(job)(5,...)` shows >5 results at one timestamp | `k` applies **per job group**, not globally | Drop `by` or aggregate by job before ranking. |
| `topk without(instance)` still returns `instance` label | `without` only defines ranking buckets | Run `sum without(instance)` first if intending to drop `instance`. |
| Legend is not sorted by value at each time | Range queries do not preserve value sort order | Use instant table for current rank, or panel transform per criterion. |
| An instance flickers in and out of Top N | Candidates have close values, noise, or ties | Pick suitable smoothing window, explain dynamic rank, or pin the set. |
| Top N includes normal `up=1` values | Top/bottom always picks `k` elements even when all are healthy | Filter failure condition `up==0` when looking for down targets. |
| `bottomk` misses a vanished target | No current series exists to rank | Monitor inventory, discovery, `up`, and missing data separately. |
| `topk` drops native histograms | Operator ranks float samples only | Convert histogram to an appropriate float metric; check API infos. |
| Top N tie shifts after refresh | Equal values at `k` boundary; no stable secondary sort to rely on | Never rely on tie-boundary membership as unique identity for critical logic. |
| Top busiest CPU differs from Top CPU % | Ranked total busy CPU cores instead of normalized ratio | Pick ranking metric normalized by core count/capacity. |
| Top request-rate alert misses overloaded instances | `topk` truncates series before threshold check | Alert with threshold on **all** instances; use ranking only for dashboard priority. |
| `topk(5, ...)` is still slow | Input scans too many series or heavy subqueries/rates | Filter inputs, use recording rules, improve label cardinality, tune step/range. |

## 15. Practice Exercises: Explaining Point-in-Time Rankings

**Context:** five instances A–E emit a Gauge `demo_load` with these values (theoretical data for practicing PromQL semantics):

| Instance | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| A | 90 | 20 | 88 |
| B | 80 | 110 | 15 |
| C | 70 | 60 | 100 |
| D | 60 | 100 | 50 |
| E | 40 | 50 | 70 |

Assume each row is a time series with its own `instance` label; 12:00, 12:01, and 12:02 are evaluation timestamps with valid values determined by the engine.

### 15.1. Question 1 — Top 2 at Each Timestamp

**Task:** for `topk(2, demo_load)`, list the two selected instances at each timestamp.

**Solution:**

| Timestamp | Top 2 |
|---|---|
| 12:00 | A=90, B=80 |
| 12:01 | B=110, D=100 |
| 12:02 | C=100, A=88 |

**Conclusion:** `topk` is recomputed at every step, rather than pinning A and B from the first step.

### 15.2. Question 2 — Why Does the Graph Have Four Lines?

**Task:** a range query of the same expression with `step=1m` from 12:00 to 12:02 returns which instances over the full range?

**Solution:** the union of the sets in Question 1 is **A, B, C, D**—four series. E never entered the Top 2 so it does not appear. At each timestamp there are only two series, yet across the range there are four label sets.

### 15.3. Question 3 — Bottom 2 at Each Timestamp

**Solution for `bottomk(2, demo_load)`:**

| Timestamp | Bottom 2 |
|---|---|
| 12:00 | E=40, D=60 |
| 12:01 | A=20, E=50 |
| 12:02 | B=15, D=50 |

The union across three timestamps is **E, D, A, B**: also four lines. `bottomk` makes no exception guaranteeing only two series across a range.

### 15.4. Question 4 — Plot Only the Top 2 Group at End

Suppose `end=12:02`. To plot the history of **the two instances leading at the end of the range**, identify the group and its values across all three steps.

**Solution:** the Top 2 at the end are **C and A**. Full history of those two instances:

| Instance | 12:00 | 12:01 | 12:02 |
|---|---:|---:|---:|
| C | 70 | 60 | 100 |
| A | 90 | 20 | 88 |

A suitable formula:

```promql
demo_load
and on(instance)
topk(2, demo_load @ end())
```

In this example, `instance` is the unique identifier. In real environments with cluster/job labels, pick the right matching labels. **Do not** claim C led at 12:00 and 12:01; it was chosen purely for its rank at `end`.

### 15.5. Question 5 — Top 2 by Mean Across Three Timestamps

Compute the simple arithmetic mean of the three table points (illustrative arithmetic, **not** claiming `avg_over_time` always returns these exact values when timestamps/raw samples differ).

```text
A = (90 + 20 + 88)/3 = 66
B = (80 + 110 + 15)/3 ≈ 68.33
C = (70 + 60 + 100)/3 ≈ 76.67
D = (60 + 100 + 50)/3 = 70
E = (40 + 50 + 70)/3 ≈ 53.33
```

**Solution:** the Top 2 by average are **C and D**, not the Top 2 at end **C and A**. A different time criterion produces a different list.

### 15.6. Question 6 — Top 2 by Maximum Value

Maximum values across the three steps:

```text
A=90, B=110, C=100, D=100, E=70
```

**Solution:** B clearly leads, while **C and D tie at 100** on the second-place boundary. `topk(2, ...)` does not guarantee returning all of B, C, and D. If you must **keep all ties**, use custom threshold/ranking logic instead of relying directly on `k`.

### 15.7. Question 7 — Top 2 per Job

Suppose there are two jobs:

```text
job="api":    A=90, B=70, C=30
job="worker": X=110, Y=50, Z=40
```

**Question:** how many series can `topk by(job) (2, demo_load)` return at this step, and with what labels?

**Solution:** **four series**: A, B for `api`; X, Y for `worker`. All series **retain the `instance` label**. If you only want the two largest series globally, use `topk(2, demo_load)` without `by`.

### 15.8. Question 8 — Top 3 Instances by Requests/Second

Metric `http_requests_total` carries labels `job`, `instance`, `method`, `route`, and `status`. Write PromQL to select the three instances in job `checkout` with the highest request rate.

**Solution:**

```promql
topk(
  3,
  sum by (job, instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
```

`rate` must precede `sum` to handle per-series Counter resets. `sum by(job,instance)` produces a comparable value **per instance**. Applying `topk` directly to raw Counters would not rank requests/second.

### 15.9. Question 9 — Filesystem Running Low on Space

One host has 10 GiB free on a 20 GiB filesystem; another has 20 GiB free on a 100 GiB filesystem. With `bottomk(1, node_filesystem_avail_bytes)`, which host is selected? If ranked by **percent free space**, which host is worse?

**Solution:**

- By **absolute free bytes**, 10 GiB is smaller than 20 GiB → picks the first host.
- By **free ratio**, 10/20 = 50%, 20/100 = 20% → the second host has the lower free percentage.

Not every mathematically valid query matches the **business question**. Choose the metric and normalization before calling `bottomk`.

### 15.10. Question 10 — Detecting `up=0`

Five targets have `up` values:

```text
1, 1, 1, 1, 1
```

**Question:** does `bottomk(2, up)` return results? Does it prove any target is down?

**Solution:** it returns any two targets with `up=1` (all tied), so it **does not prove any target is down**. To select down targets, filter `up == 0`; to alert on all down targets, **never cap with `bottomk`**.

### 15.11. Question 11 — An Alert Threshold with Many Breaches

Suppose 12 instances all have `request_rate > 1000`. What happens if the alert rule uses:

```promql
topk(3, request_rate) > 1000
```

**Solution:** at most **three instances** are selected at each step, so the rule **misses the remaining nine**. To catch all breaches, use:

```promql
request_rate > 1000
```

Then build a `topk(3, request_rate)` dashboard to **prioritize investigation**.

### 15.12. Question 12 — Changing `step` from 5m to 30s

A host spikes for only 45 seconds and stays below all others otherwise. What can happen to a `topk(5, metric)` range query when reducing `step`?

**Solution:** a smaller step evaluates at **more timestamps**; the spiking host has a higher chance of entering the Top 5 in the result, increasing total series seen over the range. **Scrape interval does not change**; raw samples still must capture the spike.

### 15.13. Question 13 — Does Top N Reduce TSDB Cardinality?

**Solution:** no. `topk` runs at **query time** and does not stop Prometheus from ingesting unselected series. To lower ingest cardinality, improve instrumentation, labels, and relabeling in the collection pipeline or narrow inputs appropriately.

### 15.14. Hands-On Lab

In a Prometheus environment scraping Node Exporter:

1. Open **Expression Browser** and run `node_load1{job="node-exporter"}` to see how many series each instance exposes.
2. Run `topk(3, node_load1{job="node-exporter"})` as an instant query; record the three instances and values.
3. Run the same expression as a range query over 1–24 hours; check how many distinct `instance` labels appear across the range.
4. Vary `step` (e.g., 30s, 1m, 5m) and compare selected series counts and timestamps. Do not alter production scrape configs for an exercise.
5. Try the **pinned at end** expression from Section 7.1; verify only the end-selected instances have plotted history.
6. Try **Top 3 by last-hour average** from Section 7.2 and compare "top at end" against "top by average".
7. With a real Counter, compare `topk(3, sum by(instance)(rate(metric[5m])))` against `topk(3, metric)` to see the cumulative-Counter ranking bug.
8. When multiple groups exist, test `topk by(job)(2, ...)` and verify whether `k` applies **per group** or globally.

**Completion criteria:** learners can explain why a Top 3 range query can emit more than three lines, select the right dynamic or fixed Top N criterion, avoid mistaking `by` for label stripping, and never let Top N drop incident alerts.

## 16. Summary Checklist

- `topk(k, v)` and `bottomk(k, v)` select the **k largest/smallest float samples** from an instant vector while preserving the **original values and label sets** of each selected element.
- `by(...)`/`without(...)` define **ranking groups**, **not label removal** on selected series. With multiple groups, total results at one timestamp can exceed `k`.
- `topk(5, metric)` in an **instant query** returns up to five elements globally sorted by value; a **range query re-evaluates Top 5 at each step** and can return more than five label sets over the full range.
- Lines missing at certain steps may simply have **fallen out of the Top N**, rather than dropping to 0 or missing scrapes.
- `bottomk` shares the same time-range behavior and does not distinguish **0**, missing series, down targets, or healthy targets on its own.
- For a **fixed group at `end`** to plot history, select with `topk(k, metric @ end())` and filter the left-hand side via `and on(labels)`; this does **not** mean those members led at all historical steps.
- For Top N by **average/peak/total traffic**, choose the window criterion and metric type first, then compute ranking metrics; `avg_over_time`, `max_over_time`, `rate`, and `increase` answer different questions.
- For Counters, **`rate()` before `sum()` before `topk()`** when ranking entity rates. For filesystems/CPU, normalize against capacity or core counts.
- **Ties** at the `k` boundary, `NaN`, native histograms, missing samples, and label changes all affect membership; never depend on tie order for critical decisions.
- **Never use Top N to cap alerts that must cover every breach.** Alert via thresholds across all series; reserve Top N for triage and dashboards.
- `topk` does not delete metrics from TSDB or reduce source scrape/cardinality; filter selectors, refine labels, and tune recording rules and `step` to optimize queries.

## References

- [Prometheus — Query operators / Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): semantics of `topk`, `bottomk`, `by`/`without`, instant/range ordering, NaN, and native histogram samples.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant and range vectors, `step`, `@ start()`/`@ end()`, lookback, and subqueries.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `avg_over_time`, `max_over_time`, `histogram_quantile`, and `sort_desc`.
- [Prometheus — HTTP API / Range queries](https://prometheus.io/docs/prometheus/latest/querying/api/#range-queries): `start`, `end`, `step`, and matrix result format.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Instant vs. Range queries, Query Inspector, step alignment, and result rendering.
- [Robust Perception — Graph Top N time series in Grafana](https://www.robustperception.io/graph-top-n-time-series-in-grafana/): why `topk` range queries return more than N series and how to pick N series and graph their history separately.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing expensive expressions for dashboards.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): stable label design and cardinality control.
