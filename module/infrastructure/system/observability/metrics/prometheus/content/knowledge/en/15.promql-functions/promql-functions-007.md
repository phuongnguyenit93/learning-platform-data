# absent and absent_over_time to detect missing data

## 1. Why query for the **absence** of data?

In Prometheus, a metric with a value of **0** and a metric **absent from query results** are two different situations. The distinction is especially critical for operational alerting:

- An exporter scraped successfully can emit the gauge `queue_depth=0`. That is **present data**, showing an empty queue.
- A target with `up=0` means Prometheus **still knows the target**, but the most recent scrape failed.
- If a target is dropped from discovery, relabeled, deleted, or never scraped, the `up{...}` selector may return **no samples at all**. In that case `up == 0` will not necessarily catch the issue.
- For batch jobs, no new run may be an operational failure, yet if the **exporter or Pushgateway keeps serving the old metric value**, absence-detection functions alone will not suffice to detect a missed schedule.

PromQL provides two functions to check for **no matching series**:

1. `absent(v)`: checks an **instant vector** at the evaluation timestamp.
2. `absent_over_time(v[range])`: checks a **range vector** over a time window.

This lesson belongs to the **PromQL Functions** chapter in the `OBSERVABILITY_METRICS_PROMETHEUS` module. This skill ties together time series, scraping, discovery/relabeling, label design, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality concerns.

### Learning outcomes

After this lesson, you will be able to:

1. Interpret the exact data types, syntax, and outputs of `absent()` and `absent_over_time()`.
2. Distinguish `up=0`, a sample valued at 0, an **empty instant vector**, and a **range vector containing no samples**.
3. Understand the limits of lookback delta, staleness markers, and selection intervals.
4. Write alerts for **losing an entire job**, **losing a critical metric**, and **missing data continuously for N minutes**.
5. Explain why an `absent()` query cannot automatically detect a single missing replica while sibling replicas remain active.
6. Use expected-target lists or metric inventories to detect **individual** missing targets.
7. Avoid false alerts from selector bugs, startup time, label changes, retention, or intentional shutdowns.

## 2. Example data: scrape failure differs from missing target

Suppose the `checkout` service has three expected instances:

~~~text
Expected instances:
  checkout-a:9100
  checkout-b:9100
  checkout-c:9100
~~~

At 10:00, Prometheus actually holds these samples:

~~~text
up{job="checkout",instance="checkout-a:9100"} 1
up{job="checkout",instance="checkout-b:9100"} 0
~~~

Reading the state accurately:

| Instance | Current `up` series? | Value | Interpretation |
| --- | --- | ---: | --- |
| `checkout-a:9100` | Yes | 1 | Scrape succeeded |
| `checkout-b:9100` | Yes | 0 | Target known, but scrape failed |
| `checkout-c:9100` | No | — | No matching series at this timestamp |

We **cannot immediately conclude** c stopped running. Perhaps c was removed from Kubernetes, dropped by relabeling, the job was renamed, the query uses the wrong label, scraping never started, or the data became stale.

### 2.1. Baseline queries

~~~promql
# Targets observed by Prometheus at evaluation time.
up{job="checkout"}

# Keep only targets whose most recent scrape failed.
up{job="checkout"} == 0

# Try finding target c with an explicit selector.
up{job="checkout",instance="checkout-c:9100"}
~~~

Given the example dataset:

- The first query returns a=1, b=0.
- The second returns **b=0**, because standard comparisons **filter out series failing the condition**.
- The third returns an **empty instant vector**.

To ask "is there no series at all for target c?", you must test **presence**, not just compare values.

## 3. `absent()`: detecting an empty instant vector

### 3.1. Syntax

~~~promql
absent(v instant-vector)
~~~

`absent()` takes an **instant vector** and returns:

- **An empty vector** if the argument contains **at least one sample**.
- **An instant vector containing a single sample with value 1** if the argument **contains no samples**.

Key point: the result contains either **one sample equal to 1** or **no samples**. The function does **not** return "a 0/1 flag per input series" like the `bool` comparison modifier.

### 3.2. Example of a completely absent metric

~~~promql
absent(nonexistent_metric{job="checkout"})
~~~

When no matching sample exists, the result looks like:

~~~text
{job="checkout"} 1
~~~

Prometheus can infer the `job="checkout"` label from the equality matcher in the selector. It does not automatically reconstruct historical instances that existed in the past.

For a metric that currently has data:

~~~promql
absent(up{job="checkout"})
~~~

Because a and b still appear, the result is:

~~~text
<empty instant vector>
~~~

**Exact meaning:** you cannot say the entire checkout job disappeared while at least one `up` sample for that job remains present.

### 3.3. Checking a specific target

~~~promql
absent(up{job="checkout",instance="checkout-c:9100"})
~~~

With the example in section 2, the result is:

~~~text
{job="checkout",instance="checkout-c:9100"} 1
~~~

Because the selector uses exact string equality matchers, Prometheus infers both `job` and `instance` for the result sample. If target c reappears, the function returns an **empty vector**, even if `up=0`.

This is sensible design: `absent()` only asks **is a sample present?**, not **did the scrape succeed?**.

### 3.4. A value of 0 is not treated as absent

~~~promql
absent(up{job="checkout",instance="checkout-b:9100"})
~~~

Because b has the sample `up=0`, the result remains:

~~~text
<empty instant vector>
~~~

Remember:

- `up == 0`: checks for **value 0** among present targets.
- `absent(up)`: checks for **zero samples** matching the selector.
- Two distinct problems, usually needing separate alerts.

### 3.5. Independent of sample value

For instance, metric `queue_depth` has:

~~~text
queue_depth{service="checkout"} 0
~~~

~~~promql
absent(queue_depth{service="checkout"})
~~~

returns an empty vector, because a sample is present even though its value is **0**.

Likewise, if a sample is negative, huge, or `NaN` while present as a valid instant-vector element, `absent()` does not treat that value as "no data". Checking values is the job of other expressions.

## 4. `absent_over_time()`: detecting zero samples over an entire window

### 4.1. Syntax

~~~promql
absent_over_time(v range-vector)
~~~

Example:

~~~promql
absent_over_time(up{job="checkout"}[10m])
~~~

Returns:

- **An empty vector** if the input range vector contains **at least one sample** from at least one matching series in the window.
- **An instant vector with one sample valued at 1** if **no samples at all** exist across the selected window.

Samples are read via a *range selector* like `[10m]`. The function does not count how many samples exist or inspect internal 0/1 values; it only asks **does the window contain any sample?**

### 4.2. Comparing with `absent()` at the same timestamp

Suppose evaluation time is **10:00**, target `checkout-c` had its last sample at **09:53** (7 minutes prior) with no newer samples, default lookback delta is 5 minutes, and no data exists after 09:53.

| Expression | Result at 10:00 | Why |
| --- | --- | --- |
| `up{instance="checkout-c:9100"}` | No sample | The 09:53 sample is beyond the 5-minute lookback |
| `absent(up{instance="checkout-c:9100"})` | One sample 1 | Instant vector is empty |
| `absent_over_time(up{instance="checkout-c:9100"}[10m])` | Empty vector | The 09:53 sample **is still inside the 09:50–10:00 window** |
| `absent_over_time(up{instance="checkout-c:9100"}[5m])` | One sample 1 | Zero samples inside the 09:55–10:00 window |

This illustrates the case without staleness markers affecting instant lookup; in practice see section 7 as well.

**Meaning:** `absent_over_time()` answers a stricter question: "Over this entire recent span, were there any samples at all?", instead of checking a single **point**.

### 4.3. Choosing an appropriate range

~~~promql
# No samples in the past 2 minutes.
absent_over_time(my_heartbeat_metric[2m])

# No samples in the past 15 minutes.
absent_over_time(my_heartbeat_metric[15m])

# No samples in the past 1 hour.
absent_over_time(my_heartbeat_metric[1h])
~~~

A longer window requires **a longer gap of missing data** before returning sample 1, assuming steady prior data.

Do not pick a window shorter than or too tight around the scrape interval:

- With a 60-second scrape interval, `[30s]` can routinely contain no sample during a normal evaluation step.
- With a 15-second scrape interval and occasional late scrapes, `[1m]` handles drift better than `[15s]`.
- With remote write or querying a remote backend, ingestion lag shifts when data becomes readable relative to when it was scraped.

The right window depends on **maximum tolerable delay, scrape period, jitter, failure modes, and data source**, rather than one universal number for every job.

## 5. Direct comparison of the two functions

| Property | `absent(v)` | `absent_over_time(v[W])` |
| --- | --- | --- |
| Input type | Instant vector | Range vector |
| Question scope | Is there a sample at evaluation time? | Was there any sample inside window W? |
| Result when samples exist | Empty vector | Empty vector |
| Result when no samples exist | One sample with value 1 | One sample with value 1 |
| Depends on instant selector lookback? | Yes, for normal selectors | Range selector reads samples directly in window W |
| Detects metric value equal to 0? | No | No |
| Detects individual missing instance while others live? | No | No |
| Suited for | Complete metric/job disappearance at a point | Zero samples for N minutes |
| Example | `absent(up{job="checkout"})` | `absent_over_time(up{job="checkout"}[10m])` |

### 5.1. Three states to distinguish

Consider the specific selector `up{job="checkout",instance="checkout-c:9100"}`:

1. **Sample 1 exists**: `up==1` is true, `up==0` is false; neither absent function triggers, provided samples exist in the window.
2. **Sample 0 exists**: `up==0` is true; `absent(up)` still does not trigger and `absent_over_time` still does not trigger.
3. **No sample exists**: `up==0` usually returns nothing; `absent(up)` can return 1; `absent_over_time(up[10m])` returns 1 **only if no sample appeared for 10 full minutes**.

### 5.2. Decision flowchart

~~~mermaid
flowchart TD
    A["What do you need to detect?"] --> B{"Target in Prometheus but scrape failing?"}
    B -->|"Yes"| C["up == 0"]
    B -->|"No / need to detect missing data"| D{"Need to check current instant?"}
    D -->|"Yes"| E["absent(metric{...})"]
    D -->|"No, need entire span W"| F["absent_over_time(metric{...}[W])"]
    E --> G["Returns 1 if input vector is empty"]
    F --> H["Returns 1 if zero samples in W"]
    G --> I["Verify selector, owner, and expected entity count"]
    H --> I
~~~

This flowchart only selects the check type; operationally you must know **whether a metric is required to exist** before turning it into an alert.

## 6. Output labels: Prometheus infers only partial information

### 6.1. Output does not necessarily carry every desired label

When no input samples exist, `absent()` and `absent_over_time()` attempt to **infer labels from the selector**. With exact string matchers:

~~~promql
absent(up{job="checkout",namespace="production"})
~~~

the result when missing can carry:

~~~text
{job="checkout",namespace="production"} 1
~~~

Yet with a regex matcher:

~~~promql
absent(up{job=~"checkout|payment"})
~~~

if no series match, the function cannot know **which of the two jobs** to alert on. It returns only **one generic sample** (without splitting into two samples for `checkout` and `payment`).

Similarly:

~~~promql
absent(up{job="checkout",instance=~"checkout-.*"})
~~~

does not emit one sample per instance that could match the regex. It has no **inventory source** to know which instances ought to exist.

### 6.2. Expression structure affects label inference

Example:

~~~promql
# Exact matcher; can infer job.
absent(up{job="checkout"})

# Aggregated expression; loses matcher details to infer labels.
absent(sum(up{job="checkout"}))
~~~

When the argument goes through an aggregation like `sum(...)`, the output label set of `absent()` can be **an empty label set**, even if the inner expression had `job="checkout"`.

Do not write alert annotations referencing `{{ $labels.job }}` without checking **actual labels on the output vector**. For alerts tied to a fixed job, add static identifiers in the alerting rule's `labels:` block:

~~~yaml
labels:
  service: checkout
  severity: warning
~~~

Never rely on regex selectors expecting Prometheus to enumerate entities you never supplied.

### 6.3. "One alert per group" cannot be solved automatically with absent

Suppose three services exist: `checkout`, `payment`, `search`:

~~~promql
absent(up{job=~"checkout|payment|search"})
~~~

If checkout and payment still have at least one sample while search vanishes, the overall selector remains **non-empty**. `absent(...)` returns **empty**, completely missing the lost search service.

To detect each group individually:

- Write dedicated alerts with explicit selectors per required service.
- Or maintain an **inventory/expected metric** listing identities that must exist.
- Or compare expected replica counts against observed targets/metrics with properly designed matching labels.

## 7. Lookback delta, staleness, and scrape interval

### 7.1. Why can a metric "disappear"?

An instant vector selector like:

~~~promql
my_metric{job="checkout"}
~~~

typically selects the newest sample within the **lookback delta** preceding evaluation time. By default on Prometheus Server this is around **5 minutes**, configurable.

If no new sample arrives in that span, the series stops appearing to instant selectors, even while TSDB still holds older samples.

Furthermore, Prometheus records **staleness markers** when a target or series stops being exposed. These markers stop instant selectors from treating an old sample as current.

**Consequence:** `absent(metric)` can fire **before** a long window loses all samples, while `absent_over_time(metric[30m])` remains silent as long as historical samples sit in the 30-minute window.

### 7.2. Range selectors and staleness markers

Range vector selectors read samples **within the specified window**; stale markers are not treated as ordinary data samples by range functions. If samples existed before target loss within `[10m]`, `absent_over_time(metric[10m])` stays empty until the final sample ages out of the window.

That does not contradict `absent(metric)` already seeing an empty instant vector.

### 7.3. Choosing windows for alerts

Assume a 15-second scrape interval and 30-second rule evaluation interval. Two ways express "no data for long enough":

**Option A — instant check with `for`:**

~~~yaml
- alert: CheckoutNoMetricNow
  expr: absent(up{job="checkout"})
  for: 10m
~~~

Here `absent(...)` must continuously return a sample across **10 minutes of consecutive evaluations** (barring `keep_firing_for`, restarts, missed evaluations, etc., depending on rule engine settings).

**Option B — historical window check:**

~~~yaml
- alert: CheckoutNoMetricForTenMinutes
  expr: absent_over_time(up{job="checkout"}[10m])
~~~

The function starts returning 1 only when **zero samples exist in the 10-minute window** at evaluation time. Adding `for: 10m` is unnecessary just to achieve a minimum ten-minute absence window.

If you combine both:

~~~yaml
- alert: CheckoutNoMetricLonger
  expr: absent_over_time(up{job="checkout"}[10m])
  for: 10m
~~~

then the alert requires **an empty 10-minute sample window**, and then that condition must hold for **another 10 minutes of evaluation**. Starting from steady data, time from final sample to firing approaches 20 minutes plus evaluation alignment delay. Sometimes intentional, this is often a mistake.

Both patterns depend on Prometheus operations, evaluation timing, and alert rules. Choose based on exact goals rather than assuming `absent_over_time[10m]` is always better than `absent(...) for:10m`.

## 8. Writing alerting rules for missing data

### 8.1. Detecting an entire checkout job disappearing

~~~yaml
groups:
  - name: checkout-presence
    interval: 30s
    rules:
      - alert: CheckoutScrapeTargetsMissing
        expr: |
          absent(up{job="checkout"})
        for: 5m
        labels:
          severity: critical
          service: checkout
        annotations:
          summary: "No checkout targets remaining in Prometheus"
          description: "No up{job=\"checkout\"} found continuously for 5 minutes."
~~~

This alert checks whether **the entire job has zero `up` series left**. It does **not** detect one out of ten replicas disappearing while nine survive.

This fits when a service must always have **at least one target**. For a service required to run 10 replicas, add checks on **expected target count** instead of treating `absent(up{job="checkout"})` as sufficient.

### 8.2. Detecting zero samples for 15 minutes

~~~yaml
groups:
  - name: checkout-data-window
    interval: 1m
    rules:
      - alert: CheckoutMetricAbsentFor15Minutes
        expr: |
          absent_over_time(
            http_server_requests_seconds_count{job="checkout"}[15m]
          )
        labels:
          severity: warning
          service: checkout
        annotations:
          summary: "No HTTP request metric samples in 15 minutes"
          description: "Zero samples seen for http_server_requests_seconds_count in 15 minutes."
~~~

Limitation: `http_server_requests_seconds_count` may only exist after instrumentation creates the meter; if an app **has received zero requests**, it may not create the series yet even while healthy. If you only need to verify the exporter is alive, monitor `up` or a **regularly emitted** heartbeat rather than assuming HTTP counts always exist.

### 8.3. Checking both scrape failures and missing targets

~~~yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Scrape failed on {{ $labels.instance }}"

      - alert: CheckoutAllTargetsMissing
        expr: absent(up{job="checkout"})
        for: 5m
        labels:
          severity: critical
          service: checkout
        annotations:
          summary: "No checkout targets found"

      - alert: CheckoutUpMetricAbsentOverTime
        expr: absent_over_time(up{job="checkout"}[15m])
        labels:
          severity: critical
          service: checkout
        annotations:
          summary: "No checkout up data in 15 minutes"
~~~

The last two alerts can **fire together** once the job has been missing long enough. That is a choice about severity and operations; configure grouping/inhibition in Alertmanager to prevent noisy duplicate notifications.

**Do not use:**

~~~yaml
# Wrong if intending to alert only on down targets:
- alert: ScrapeFailedWrong
  expr: up{job="checkout"} == bool 0
~~~

With `bool`, healthy targets still return a sample valued at 0, and Prometheus alerting fires based on **presence of vector elements**, never treating 0 as "inactive". Use `up == 0` to filter failing targets.

### 8.4. Checking rule syntax and status

After updating a rules file:

~~~bash
promtool check rules /etc/prometheus/rules/checkout.yml
~~~

This checks rule syntax and structure; it **does not** verify selectors match data, windows make sense, or business logic requires the metric.

In the Prometheus UI, check **Rules**, **Alerts**, Pending/Firing/Inactive states, and expression output in **Table** view. Verify how Alertmanager grouping, silencing, and inhibition handle the resulting labels.

## 9. Detecting individual vanished targets using inventory/expected metrics

### 9.1. Why can't `absent()` infer individual Pods?

Suppose a, b, and c are expected. While a and b still emit `up`:

~~~promql
absent(up{job="checkout"})
~~~

returns an empty vector. Nothing in the expression tells Prometheus that **instance c is mandatory**.

If the instance list is static, you could declare separate alerts:

~~~promql
absent(up{job="checkout",instance="checkout-c:9100"})
~~~

Yet when Kubernetes creates Pods with dynamic names/IPs, hardcoding instances is unsustainable.

### 9.2. Using an inventory source as the expected list

Suppose you have an **inventory-emitted** metric:

~~~text
expected_scrape_target{job="checkout",instance="checkout-a:9100"} 1
expected_scrape_target{job="checkout",instance="checkout-b:9100"} 1
expected_scrape_target{job="checkout",instance="checkout-c:9100"} 1
~~~

Meanwhile `up` has only a and b. Then:

~~~promql
expected_scrape_target{job="checkout"} == 1
unless on(job, instance)
up{job="checkout"}
~~~

Result:

~~~text
expected_scrape_target{job="checkout",instance="checkout-c:9100"} 1
~~~

This uses the **`unless` set operator** to keep left-side samples lacking a matching right-side partner.

**Distinguishing states:**

- `up=0`: the right-side series exists, so `unless` **does not mark it missing**. Keep a separate `up == 0` alert.
- Missing c: no matching `up` series exists, so c stays in the output.
- If `expected_scrape_target` itself disappears, `unless` **cannot know c should exist**. Monitor the inventory source too.

`expected_scrape_target` here is a **hypothetical metric**, not auto-generated by Prometheus. On Kubernetes, you can derive logic from kube-state-metrics (such as desired/available replicas), provided labels are normalized and you remember **desired replicas** need not equal scrape target count 1:1 (one Pod may run multiple exporters/ports; one job may target multiple ports per Pod).

### 9.3. Comparing target count against expected replicas

If you have a stable metric expressing expected target count per `service`:

~~~text
service_scrape_targets_expected{service="checkout",namespace="production"} 3
~~~

and `up` carries the same labels:

~~~promql
service_scrape_targets_expected{service="checkout"}
>
on(service, namespace)
(
  count by (service, namespace) (
    up{service="checkout"}
  )
)
~~~

This keeps services where expected target count exceeds observed targets **when both sides have data to match**.

**Pitfall:** if the right-side count **has zero samples** because all `up` series vanished, the comparison does not synthesize a 0 automatically. Pair it with an inventory pattern covering count=0 with matching labels or a separate whole-job absence alert. Example:

~~~promql
service_scrape_targets_expected{service="checkout"} > 0
unless on(service, namespace)
count by (service, namespace) (up{service="checkout"})
~~~

The `unless` clause specifically catches **no count series existing** for that service. Combine it with the count comparison above to cover both cases.

Do not mechanically append `or vector(0)` in **multi-service** setups, because a bare `vector(0)` **lacks `service/namespace` labels** to match each group.

## 10. **Non-existent** data differs from **unchanged** data

### 10.1. Counter not incrementing due to zero requests

Suppose an app keeps exposing:

~~~text
http_requests_total{service="checkout"} 2000
~~~

on every scrape, with zero new requests for 30 minutes; every sample remains 2000.

~~~promql
absent_over_time(http_requests_total{service="checkout"}[30m])
~~~

returns an empty vector because **plenty of samples exist**, even though the counter value never changed.

To monitor "was there at least one request in 30 minutes?", express it via counter increase:

~~~promql
increase(http_requests_total{service="checkout"}[30m]) == 0
~~~

or across multiple replicas:

~~~promql
sum by (service) (
  increase(http_requests_total{service="checkout"}[30m])
) == 0
~~~

These formulas are meaningful **only when enough samples exist** in the window to compute increase and business logic expects continuous traffic. If the metric disappears completely, the result does not become 0; check missing samples **separately**.

If the system emits series only after the first request, "no samples" can be normal before a route is hit. Define the **instrumentation contract** clearly before setting up alerts.

### 10.2. Pushgateway keeps getting scraped for stale metrics

A batch job pushes a snapshot to Pushgateway at 02:00, then **never runs again**. Pushgateway keeps returning that same snapshot on every subsequent scrape.

~~~promql
absent_over_time(batch_last_run_success{job="nightly_job"}[24h])
~~~

stays empty indefinitely because Prometheus **keeps receiving samples** from Pushgateway, even though the value is stale in **business semantics**.

To catch missed scheduled runs, inspect the push timestamp or completion timestamp:

~~~promql
time() - push_time_seconds{job="nightly_job"} > 27 * 3600
~~~

or:

~~~promql
time() - batch_last_run_timestamp_seconds{job="nightly_job"} > 27 * 3600
~~~

When the group vanishes completely, maintain an absence alert separately:

~~~promql
absent(push_time_seconds{job="nightly_job"})
~~~

**Conclusion:** `absent_over_time` does not measure "how long since a metric's value changed". It only knows **whether any sample existed in the window**.

### 10.3. Heartbeat metrics and reliability

A reliable Prometheus heartbeat requires a clear contract:

- Targets are scraped steadily or pushers update business timestamps accurately.
- Workload identity labels remain stable, avoiding per-request IDs.
- You know precisely when the metric must appear and the expected cadence.
- You know whether the exporter caches old values.

If an exporter always returns `heartbeat 1` even when business processing hangs, `absent_over_time(heartbeat[5m])` **cannot detect** the stall. You need a heartbeat timestamp actually updated by the monitored workflow.

## 11. Using `offset` and `@` to investigate historical gaps

Both absent functions work with time modifiers to investigate past incidents.

### 11.1. Checking missing data one hour ago

~~~promql
absent(up{job="checkout"} offset 1h)
~~~

At evaluation time T, this asks whether instant selector `up{job="checkout"}` **at T − 1 hour** was empty.

To inspect the entire 10-minute window **ending one hour ago**:

~~~promql
absent_over_time(up{job="checkout"}[10m] offset 1h)
~~~

This asks a historical question distinct from "are samples missing in the current 10 minutes".

### 11.2. Pinning a Unix timestamp

~~~promql
absent(up{job="checkout"} @ 1704067200)

absent_over_time(
  up{job="checkout"}[10m] @ 1704067200
)
~~~

`1704067200` corresponds to **2024-01-01 00:00:00 UTC**. Use this to reproduce an incident in historical data **if TSDB retention still covers that timestamp**.

Notes:

- `@`/`offset` goes on the **selector** (or range selector) inside the absent call, not arbitrarily after the function call.
- `@` takes **Unix seconds**, not epoch milliseconds.
- `absent_over_time(metric[10m] @ timestamp)` inspects the **window ending at timestamp**, not a single isolated sample.
- If querying beyond retention, the function may return 1 even though the system **had data back then** that has since expired. Never interpret expired TSDB retention as proof a service was down.

### 11.3. Investigating a timeline with staleness

To find intervals where zero samples arrived over the preceding 10 minutes at each step, run a range query:

~~~promql
absent_over_time(up{job="checkout"}[10m])
~~~

across several hours in Prometheus UI/Grafana. Points returning **1** mark evaluation steps whose window held no matching sample.

Still, in multi-target jobs, **even one target** having samples prevents the overall expression from reporting "another target vanished". For per-entity timelines, use specific selectors or an inventory source.

## 12. Optimizing cardinality and query cost

### 12.1. `absent` queries do not increase scraped time series

`absent()` and `absent_over_time()` compute **results at query time**; they do not force exporters to emit extra data and do not persist new series in TSDB simply by running queries.

However:

- Saving results via a **recording rule** creates new persisted time series under the recording rule name.
- Broad matchers scanning large series sets for absence still inspect index/series entries and consume resources.
- Long range selectors over high-cardinality matches pull larger sample spans.
- Maintaining thousands of per-Pod manual absent alerts creates operational and label overhead; avoid generating per-dynamic-Pod rules manually when inventory approaches work better.

### 12.2. Choosing selectors that are both accurate and durable

~~~promql
# Targets a specific job:
absent(up{job="checkout"})

# Adds namespace only when that label truly exists on up:
absent(up{job="checkout",namespace="production"})
~~~

If you assume `namespace` was relabeled from Kubernetes yet `up` lacks that label, the second query **always returns 1** even while the job runs fine.

Always inspect:

~~~promql
up{job="checkout"}
~~~

first in **Table** view to confirm actual labels before writing absent selectors. Avoid copying labels blindly from unrelated dashboards without verifying real schemas.

### 12.3. Avoid overly dynamic labels for presence checks

Fragile example:

~~~promql
absent(up{job="checkout",pod="checkout-6bb4fdc7d5-g9abc"})
~~~

Pods rotate during normal rollouts, changing the `pod` label. The old alert then fires for a Pod that was **cleanly replaced**, not a service outage.

When checking for **at least one service instance**, stick to stable labels like `job`, `service`, and `namespace`. When checking for **all N replicas**, compare observed targets against orchestrator desired counts or a reliable inventory instead of hardcoding Pod names.

## 13. Behavior in alerting rules, Grafana, and charts

### 13.1. Absent functions return 1 or empty, never 0

For:

~~~promql
absent(up{job="checkout"})
~~~

when the metric exists, it returns an **empty vector**, not `0`.

When the metric is absent, it returns a single sample equal to **1**.

This fits Prometheus alerting rules cleanly: sample 1 drives the alert through pending/firing per `for`; an empty expression clears the alert condition.

### 13.2. Why does Grafana display "No data"?

Dashboards show **No data** when the vector is empty; that is **normal** for `absent()` when target data exists.

If you want a panel showing a **0/1 flag** instead of "No data", you can use a fallback for **a global single-status check**:

~~~promql
absent(up{job="checkout"}) or vector(0)
~~~

Meaning:

- When zero `up{job="checkout"}` exist: left side returns 1, fallback is unused.
- When at least one `up` sample exists: left side is empty, `vector(0)` emits 0.

**Label caveat:** sample 1 may carry `job="checkout"`, whereas sample 0 from `vector(0)` **carries no job label**. This breaks panels expecting **consistent label sets** across both states for legends/series. Design consistent labels or handle No-data rendering in the panel configuration rather than assuming fallback vectors preserve labels.

### 13.3. Distinguishing No data from datasource errors

An absent query returning no samples differs from Prometheus query API errors, timeouts, or Grafana datasource connection failures. Distinguish:

1. **Expression succeeds and returns empty vector**: often the healthy state for `absent()`.
2. **Query API errors or fails to execute**: cannot infer whether metrics are present or absent.
3. **Prometheus completely down**: recording/alerting rules inside that Prometheus instance cannot evaluate. Use cross-monitoring (HA Prometheus, external monitoring) for the monitoring layer itself.

Thus an `absent(up)` alert inside Prometheus **cannot reliably detect that Prometheus itself went offline**.

## 14. Common mistakes and fixes

| Symptom | Possible cause | Check / resolution |
| --- | --- | --- |
| `absent(up{job="checkout"})` misses a lost Pod | Other Pods still emit `up` | Use inventory/expected replicas; don't treat job-wide absent as per-Pod alert |
| `up == 0` stays silent when whole job vanishes | No samples exist to compare | Use `absent(up{job="checkout"})` or `absent_over_time(...)` |
| `absent(metric)` returns 1 while app runs | Wrong metric name, matcher, or metric never initialized | Inspect `/metrics`, Targets, and actual labels |
| `absent_over_time(metric[10m])` doesn't fire immediately on loss | 10m window still holds historical samples | Expected behavior; tune window/threshold |
| `absent_over_time(metric[30s])` false-alarms | 60s scrape interval or jitter | Widen window beyond scrape interval + latency |
| `absent(metric)` and `absent_over_time(metric[10m])` disagree | Instant selector hits lookback/staleness; range selector sees history | Check last sample timestamp and lookback rules |
| Counter stopped rising yet absent doesn't fire | Exporter keeps publishing steady sample | Use `increase()`/`changes()` appropriately; don't use absent for value stagnation |
| Batch missed schedule yet `absent_over_time` silent | Pushgateway retains and serves old snapshot | Check `time()-push_time_seconds` or business timestamp |
| Fires right during new job rollout | Metric hasn't emitted first sample | Add grace/init periods and expectation gating |
| Old alert reports missing Pod after clean rollout | Hardcoded old Pod name/IP in selector | Use service-level inventory or desired replica count |
| Absent output missing `instance` label | Cannot infer from regex or aggregated expression | Use exact matchers or inventory; set static alert labels |
| `absent(sum(metric))` lacks expected labels | Aggregation strips label structure | Check output vector, declare static labels on alert |
| `or vector(0)` drops labels in healthy state | Fallback vector is unlabeled | Standardize labels or configure panel No-data handling |
| `absent(metric @ timestamp)` returns 1 far in past | Data aged past retention | Verify backend retention before concluding downtime |
| `absent_over_time(...) for:10m` delays nearly 20m | Adds `for` after 10m empty window | Define exact total alerting delay desired |
| No alerts fire when Prometheus goes down | Local rule engine stopped evaluating | Use external/HA monitoring for Prometheus itself |
| Regex selector hides missing service | One healthy service keeps selector non-empty | Use expected inventory or separate per-service rules |

## 15. Practice lab: verifying each state

### 15.1. Assumed environment

Suppose an observability setup has:

~~~text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0

up{job="payment",instance="p1"} 1

queue_depth{job="checkout"} 0
~~~

There are no series for `up{job="search"}`. Checkout instance `c` is expected to exist yet does not appear in `up`.

**Step 1 — Find targets failing scrapes.**

~~~promql
up{job="checkout"} == 0
~~~

Expect only `instance="b"` with value 0.

**Step 2 — Find a completely missing job.**

~~~promql
absent(up{job="search"})
~~~

Expect one sample valued 1 with `job="search"`.

**Step 3 — Explain why checkout is not considered completely missing.**

~~~promql
absent(up{job="checkout"})
~~~

Expect empty vector because a and b have samples.

**Step 4 — Check specific instance c.**

~~~promql
absent(up{job="checkout",instance="c"})
~~~

Expect one sample valued 1 with `job="checkout",instance="c"`.

**Step 5 — Check queue valued at 0.**

~~~promql
absent(queue_depth{job="checkout"})
~~~

Expect empty vector because `queue_depth=0` is still a present sample.

**Step 6 — Compare over time.**

If instance c had its last sample 7 minutes ago:

~~~promql
absent(up{job="checkout",instance="c"})

absent_over_time(up{job="checkout",instance="c"}[10m])
~~~

With 5-minute lookback and 10-minute window, the first returns 1 while the second stays empty. Once the last sample leaves the 10-minute window, both return 1.

**Step 7 — Build a graph.**

Create a Grafana panel for:

~~~promql
absent_over_time(up{job="search"}[5m])
~~~

Pick a time range spanning a period where job search had samples and then vanished. Observe the evaluation steps returning 1, comparing against `up{job="search"}` and scrape history.

**Step 8 — Write an alert.**

Create an alert for a required job `search` using `absent(up{job="search"})` with `for: 5m`. Ensure the alert carries `service="search"` if output lacks needed labels, plus a runbook covering namespace, discovery, relabeling, and Targets.

## 16. Review questions with answers

**Q1.** What does `absent(up{job="checkout"})` return when three targets have `up` values 1, 0, 1?

*Answer:* **Empty vector**; matching `up` samples exist regardless of whether values are 0 or 1.

**Q2.** When can `absent(up{job="checkout"})` return a sample of 1?

*Answer:* When the instant vector `up{job="checkout"}` **contains zero samples** at evaluation time.

**Q3.** What is the key difference between `absent()` and `absent_over_time()`?

*Answer:* `absent()` inspects an **instant vector** at one timestamp; `absent_over_time()` inspects a **range vector** over a window. Both return 1 when empty and an empty vector when samples exist.

**Q4.** A metric continuously reports 0. Will `absent_over_time(metric[1h])` return 1?

*Answer:* **No**, as long as samples exist in the one-hour window. The function does not care what numeric values the samples hold.

**Q5.** Job checkout has 10 Pods; 9 still emit metrics and one vanished from discovery. Does `absent(up{job="checkout"})` alert?

*Answer:* **No**, because the selector still matches samples. You need an inventory/expected replicas metric or per-Pod selectors to catch individual missing targets.

**Q6.** Is `absent_over_time(pushgateway_job_result[24h])` sufficient to catch a batch job failing to run for a day?

*Answer:* Usually **not enough**, because Pushgateway keeps serving the stale snapshot on every scrape. Compare the push/run timestamp against expected schedule.

**Q7.** Why can `absent(metric) or vector(0)` make chart legends shift?

*Answer:* `absent(metric)` infers labels from the selector, while `vector(0)` has no labels; the two states do not share the same label set.

**Q8.** With a 60-second scrape interval, can `absent_over_time(up[30s])` false-alarm despite steady scrapes?

*Answer:* Yes. At certain evaluation steps a 30-second window falls between scrapes and holds zero samples. Pick a window larger than scrape interval plus jitter.

**Q9.** An alert uses `absent_over_time(metric[10m])` and `for:10m`. When does it fire?

*Answer:* Only after **a 10-minute window becomes empty**, and that empty-window condition stays true across evaluations for **another 10 minutes**. It does not fire immediately after 10 minutes without data.

**Q10.** An absent query in 2024 returns 1, while Prometheus retains only 15 days. Can you conclude the metric didn't exist in 2024?

*Answer:* **No**. Data may simply have expired past retention. Lack of currently stored data does not prove historical non-existence.

## 17. Operational checklist

- [ ] Clarified whether monitoring **values**, **instant presence**, or **windowed presence**.
- [ ] For scrape failures use `up == 0`; for whole-job loss use `absent(up{job="..."})`.
- [ ] For sustained sample absence over an interval use `absent_over_time(metric[W])`.
- [ ] Verified metric names and label matchers on `up{...}` before writing `absent()`.
- [ ] Do not mistake value 0 for missing data.
- [ ] Do not treat absence of optional/lazy metrics as operational incidents.
- [ ] Picked windows longer than scrape interval, accounting for jitter and ingest latency.
- [ ] Understood lookback delta and staleness can make `absent()` differ from `absent_over_time()`.
- [ ] Avoided blindly stacking `for` onto long absent windows.
- [ ] Remember `absent()` and `absent_over_time()` return a single 1 or empty vector, never an automatic per-instance list.
- [ ] Used expected inventory/replicas to catch single missing targets while siblings survive.
- [ ] Missing-data alerts include owner, namespace/service scope, and runbook.
- [ ] Accounted for newly launched jobs and retired jobs to avoid false alarms.
- [ ] For Pushgateway/batch jobs, checked business timestamps rather than mere sample existence.
- [ ] Monitored Prometheus and remote backends externally or via HA.
- [ ] Tested expressions in Table view and cross-checked Targets, Service Discovery, and exporters.
- [ ] Validated with `promtool check rules` and controlled alert testing.
- [ ] Evaluated cardinality and selector breadth when running long range queries.

**Key takeaway:** `absent()` asks **"is there any sample right now?"**, while `absent_over_time()` asks **"was there any sample across this entire window?"**. When the input is empty, both return one sample equal to 1; when samples exist, both return an empty vector. These are **data-presence checks**, not checks for zero values, counter stagnation, or business success. To alert accurately, always pair results with expected target scale, metric lifecycle, scrape windows, and monitoring-pipeline health.

## References

- [Prometheus — PromQL functions: absent and absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL basics: instant vectors, range vectors, lookback, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL operators: and, or, unless, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Alerting rules and for](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus — When to use Pushgateway](https://prometheus.io/docs/practices/pushing/)
