# Calculating Latency and Threshold Compliance Rates Across Appropriate User Groups

A checkout service reports acceptable service-wide p95 latency, yet standard-tier users complain about slow transactions. When the numbers are split apart, premium customers have most requests completing under 300 ms, while guest users frequently exceed the threshold. Both situations can coexist without a service-level dashboard revealing it.

To verify this, you should not attach <code>user_id</code> to metrics or average each pod's p95. Instead, **define valid, stable, low-cardinality user groups**, capture the duration of the right operation type, and compute the **fraction of observations within threshold** for each group. A Prometheus Histogram is better suited than an average-latency Gauge because it preserves distribution information across buckets.

Within the **Operational Queries** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson connects instrumentation, scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB, and Grafana. The goal is to answer operational questions with **properly scoped metrics and the right denominators**, without building an individual-tracking system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **mean latency**, **p95 latency**, and **the ratio of requests meeting the 300 ms threshold**.
2. Design finite, mutually exclusive <code>user_group</code> categories classified application-side from permitted metadata.
3. Compute observation counts, mean latency, and threshold compliance ratios across the **same service, environment, user group, and window**.
4. Write queries for classic histograms using <code>_bucket{le="0.3"}</code>/<code>_count</code> and native histograms using <code>histogram_fraction()</code>.
5. Distinguish a **"fast"** SLI from a **"successful and fast"** SLI, avoiding counting failed requests as successful experiences.
6. Aggregate properly across pods/regions without taking equal-weighted averages of per-pod ratios.
7. Handle low traffic, zero denominators, missing data, missing buckets, user-group taxonomy changes, and Counter resets.
8. Build dashboards, recording/alerting rules, tests, and runbooks with operationally sound thresholds and cardinality.

## 2. Starting With an SLI Contract

Before writing PromQL, agree on **what quantity** the dashboard is measuring:

| Question | Proposed contract | Why be specific? |
|---|---|---|
| What operation is measured? | One **completed checkout operation** | Avoid ambiguity with page views or committed orders |
| When does it start/end? | Starts when operation handling begins on the server, stops on result/exception | Not necessarily end-to-end latency on the user's device |
| Which groups? | <code>guest</code>, <code>standard</code>, <code>premium</code>, <code>unknown</code> | Finite, mutually exclusive set of values |
| Latency threshold? | **No more than 300 ms** (≤0.3 seconds) | Classic histogram must include bucket <code>le="0.3"</code> |
| Evaluation window? | **30-minute rolling**, scraped every 15 seconds (example) | Needs enough observations for a meaningful ratio |
| "Fast" numerator? | Operations completed **≤300 ms** | A fast but failed request still counts if measuring only *latency* |
| Denominator? | **All completed operations with recorded duration** in the same scope | Do not use all HTTP requests from a different metric |
| Illustrative target? | ≥95% of operations completed ≤300 ms per group | Must be approved by the SLO owner before production |

**This contract measures latency only** and does not yet require the operation to succeed. If the real goal is "95% of checkout requests **succeed and are fast**", the numerator must include only operations succeeding within 300 ms, while the denominator still covers all **eligible attempts**. We will build both versions later.

Threshold and group choices must be grounded in product needs, SLAs/SLOs, and operational actions. Never segment by a group just because a label happens to exist on a metric or by guessing user attributes.

## 3. Distinguishing Three Latency Signals

Suppose in 10 minutes there are 1,000 requests, of which 950 complete within 300 ms. Then:

~~~text
300 ms compliance rate = 950 / 1000 = 95%
~~~

This is the **fraction of observations actually within a threshold**, neither mean latency nor an interpolated p95 estimate.

| Quantity | Question answered | Data needed | Notes |
|---|---|---|---|
| **Observation count** | How many operations were measured? | <code>_count</code> | Use <code>increase</code> or <code>rate</code> over window |
| **Mean latency** | On average, how many seconds did each take? | <code>_sum</code> and <code>_count</code> | Total duration rate / total count rate |
| **p95 latency** | Below what mark do ~95% of observations fall? | Classic/native histogram | Estimated from buckets; never inferred from mean |
| **Threshold compliance rate** | What percentage of observations are ≤300 ms? | Bucket at 300 ms and <code>_count</code>, or native histogram | Classic bucket at exact threshold gives direct ratio |

Two systems with the same 150 ms mean can have **very different** 300 ms compliance rates if their latency distributions differ. A tiny number of extremely slow requests can pull the mean way up even when the "≤300 ms" rate stays high. Panels should therefore show **complementary** signals.

## 4. What Does "Appropriate" User Grouping Mean?

In this example, <code>user_group</code> expresses **experience segments tied to how the service operates**, not personal identity:

| Value | Suggested meaning | Valid classification basis |
|---|---|---|
| <code>guest</code> | Operation not bound to an authenticated account | Server-verified session state |
| <code>standard</code> | Account with regular entitlement | Plan tier data from a trusted source |
| <code>premium</code> | Account with premium entitlement | Backend-managed entitlement catalog |
| <code>unknown</code> | Insufficient data to determine group | Controlled fallback option |

Design rules:

1. **Mutually exclusive:** one observation belongs to **one** group only. If <code>premium</code> is also <code>standard</code>, define clear precedence (premium takes priority) and never emit two duration observations.
2. **Exhaustive with fallback:** every eligible observation must take one of the defined values; never drop classification failures from the denominator.
3. **Stable within measurement scope:** resolve the group from trusted context at **one defined boundary** (e.g., when the operation starts) and use it consistently across all meters for that observation.
4. **Operationally meaningful:** if tier does not affect routing, resources, or experience commitments and leads to no concrete action, do not add the label.
5. **No identifying data:** never put <code>user_id</code>, <code>email</code>, <code>phone</code>, <code>session_id</code>, <code>order_id</code>, JWTs, or customer names in labels.
6. **Do not infer sensitive attributes:** avoid grouping by sensitive personal characteristics or easily identifiable traits. If fairness evaluations are needed, conduct them under approved privacy policies, data governance, and statistical methods.

**Do not classify groups in scrape target <code>relabel_configs</code>.** Target relabeling knows pod/service metadata, **not the caller of each individual HTTP request**. Per-request grouping must be instrumented in the application or a processing layer with access to valid request context. Target labels like <code>environment</code> and <code>region</code> can be added at scrape time, but they cannot replace <code>user_group</code>.

### Why not split by individual tenant/customer?

Each distinct label value creates additional time series. With millions of accounts, histograms can explode into millions of bucket time series and leak customer activity via queries. To investigate a specific user, use **logs/traces with appropriate access controls and retention**, never identifiers in Prometheus.

Overly small groups also carry privacy risks: a ratio for a group with only 1–2 users can reveal an individual's behavior. Widely shared dashboards should enforce minimum aggregation thresholds, access controls, retention policies, and taxonomy approval.

## 5. Classic Histograms: Counting with Cumulative Buckets

Suppose the application exposes a histogram metric for checkout:

~~~text
# HELP checkout_request_duration_seconds Time per completed checkout operation.
# TYPE checkout_request_duration_seconds histogram
checkout_request_duration_seconds_bucket{service="checkout",user_group="standard",outcome="success",le="0.1"} 420
checkout_request_duration_seconds_bucket{service="checkout",user_group="standard",outcome="success",le="0.3"} 970
checkout_request_duration_seconds_bucket{service="checkout",user_group="standard",outcome="success",le="1"} 998
checkout_request_duration_seconds_bucket{service="checkout",user_group="standard",outcome="success",le="+Inf"} 1000
checkout_request_duration_seconds_sum{service="checkout",user_group="standard",outcome="success"} 135
checkout_request_duration_seconds_count{service="checkout",user_group="standard",outcome="success"} 1000
~~~

These numbers **only illustrate** the exposition format:

- <code>le="0.3"</code> means duration **less than or equal to 0.3 seconds**.
- Classic buckets are **cumulative**: the 300 ms bucket already includes requests ≤100 ms.
- <code>+Inf</code> already includes every observation (typically matching <code>_count</code>); **do not sum all buckets** to get the denominator.
- <code>_sum=135</code> is 135 seconds of total duration; the **cumulative** mean of this example series is 135/1000 = 135 ms.
- Emitted values are **cumulative Counters** since meter initialization; to ask about "the past 30 minutes," use <code>rate()</code>/<code>increase()</code>.

### Prerequisite: the 300 ms bucket must exist

If the metric **lacks** <code>_bucket{le="0.3"}</code>, a classic query at that threshold **cannot interpolate 300 ms**. It returns missing data for series lacking that bucket. This is especially dangerous when some pods have the 300 ms bucket and others do not: the numerator is **partially missing** while the denominator still counts every pod, making the ratio artificially low or wrong.

Standardize bucket configuration across all replicas and verify on actual endpoints before using classic histogram ratios as SLOs.

## 6. Measurement and Query Flow Diagram

~~~mermaid
flowchart TD
    A["Checkout operation completes<br/>duration, outcome, user_group"] --> B["Micrometer Timer / classic histogram<br/>finite labels"]
    B --> C["Counter _count, _sum, and<br/>_bucket{le=0.3}"]
    C --> D["Prometheus scrape<br/>consistent label set and timestamp"]
    D --> E["TSDB + range selector [30m]"]
    E --> F["rate(_count[30m])<br/>total observations/sec"]
    E --> G["rate(_bucket{le=0.3}[30m])<br/>fast observations/sec"]
    E --> H["rate(_sum[30m])<br/>total duration/sec"]
    F --> I["SLO: fast ratio = G / F"]
    G --> I
    F --> J["Mean latency = H / F"]
    H --> J
    I --> K["Recording / alerting / Grafana"]
    J --> K
~~~

Critical condition: count, sum, and bucket must all describe **the exact same set of eligible operations** and share the same label contract. If one side excludes failed requests while the other does not, the ratio no longer answers the defined question.

## 7. Classic Histogram Formula: Completion Rate Within 300 ms

Assumed metric: <code>checkout_request_duration_seconds</code>. Each series carries <code>service</code>, <code>environment</code>, <code>user_group</code>, <code>instance</code>, and <code>outcome</code>.

~~~promql
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[30m])
)
/
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Reading step by step:

1. <code>rate(bucket{le="0.3"}[30m])</code> estimates **fast observations/second** for **each time series**, handling Counter resets.
2. <code>sum by (service,environment,user_group)</code> sums across pods, routes, and outcomes within the selected scope.
3. <code>rate(_count[30m])</code> estimates **all observations/second** per series.
4. Matching <code>sum by(...)</code> builds a denominator with the **exact same label set** as the numerator.
5. Dividing the two label-aligned vectors yields a **0..1** ratio (given sufficient data, positive denominator, and valid instrumentation).

A result of <code>0.95</code> means **95% of recorded observations completed within at most 300 ms** over the 30-minute window for that group. It does **not** mean 95% of unique users experienced that speed; one user can generate many requests.

### Why apply rate before summing?

Pods can restart at different times. Bucket/count Counters reset when a process restarts. Running <code>rate(...[30m])</code> on each series before <code>sum</code> lets Prometheus detect individual resets. Summing raw counters across pods first can allow another pod's growth to mask a reset.

### Can you use <code>increase</code>?

~~~promql
sum by (service, environment, user_group) (
  increase(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[30m])
)
/
sum by (service, environment, user_group) (
  increase(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Over the same window, `increase` corresponds to `rate` multiplied by the window duration in seconds; the time factor cancels out in the ratio. `rate` is typically easier to reuse in recording rules; `increase` is handy when displaying observation counts in a window.

## 8. Computing Sample Counts, Mean Latency, and Compliance Rate for the Same Group

### Observation increase over 30 minutes

~~~promql
sum by (service, environment, user_group) (
  increase(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

The result is the **estimated operation increase**, which can be a decimal due to Prometheus boundary extrapolation rather than an exact transaction ledger.

### Completion throughput (operations/second)

~~~promql
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

### Properly weighted mean latency (seconds/operation)

~~~promql
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_sum{
    environment="prod"
  }[30m])
)
/
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Sum **duration-rate** and **count-rate** with matching labels **before dividing**. Never use <code>avg by(user_group)(rate(_sum)/rate(_count))</code> to represent the mean of **all operations**, because each pod would then get equal weight regardless of traffic volume.

### p95 latency by group (classic histogram)

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, user_group, le) (
    rate(checkout_request_duration_seconds_bucket{
      environment="prod"
    }[30m])
  )
)
~~~

Keep the <code>le</code> label when aggregating classic buckets. The p95 result is a **bucket-interpolated estimate**, not an exact per-request measurement, and is not equivalent to "rate ≤300 ms" when bucket boundaries differ.

## 9. Hand-Worked Example per User Group

Suppose after applying <code>increase</code> consistently over the same 30-minute window, we have an illustrative dataset:

| Group | Total observations | ≤300 ms | Total duration | Mean | Rate ≤300 ms |
|---|---:|---:|---:|---:|---:|
| guest | 1,000 | 910 | 160 s | 160 ms | 91.0% |
| standard | 1,000 | 980 | 120 s | 120 ms | 98.0% |
| premium | 100 | 99 | 10 s | 100 ms | 99.0% |
| unknown | 20 | 14 | 5 s | 250 ms | 70.0% |

For the <code>guest</code> group:

~~~text
fast_ratio = 910 / 1000 = 0.91 = 91%
mean       = 160 seconds / 1000 operations = 0.160 seconds = 160 ms
~~~

Against an illustrative target of **≥95% within 300 ms**, <code>guest</code> is missing the target while <code>standard</code> and <code>premium</code> pass. Meanwhile, <code>unknown</code> has only 20 observations, so its figures are **unstable** and may include classification errors. Do not make strong decisions or publish small-group figures without controlling sample thresholds and access permissions.

**Interpretation warning:** these ratios measure **observation share**, not unique user share; if one user calls the API 500 times, they contribute 500 observations. If the product needs a "percentage of unique users with a good experience" SLO, design a separate privacy-governed measurement source rather than inferring it directly from request histograms.

## 10. Averaging Pod Means Does Not Give the True Group Mean

The <code>standard</code> group runs on two pods:

| Pod | Observations | Total duration | Pod mean | Requests ≤300 ms |
|---|---:|---:|---:|---:|
| pod-a | 900 | 90 s | 100 ms | 882 |
| pod-b | 100 | 30 s | 300 ms | 98 |

Combined mean:

~~~text
mean_standard = (90 + 30) / (900 + 100)
              = 0.12 seconds = 120 ms

Fast ratio    = (882 + 98) / (900 + 100)
              = 980 / 1000 = 98%
~~~

Wrong:

~~~text
(100 ms + 300 ms) / 2 = 200 ms            # Mean of pods, wrong request mean
(98% + 98%) / 2 = 98%                     # Equal only by coincidence here
~~~

If pod-a had 99% fast and pod-b had 60% fast, averaging the two pod ratios gives **79.5%**, whereas the true group ratio is <code>(0.99×900 + 0.60×100)/1000 = 95.1%</code>. Therefore, even when one dataset happens to match, **never use <code>avg</code> of per-pod ratios as the service-wide ratio**.

Rule: aggregate the **numerator** and **denominator** (with matching labels) first, **and only then divide**. For means, aggregate duration sums and observation counts first.

## 11. "Fast" Differs from "Successful and Fast"

An operation taking 20 ms might fail with an HTTP 500 technical error. Using the ratio of all requests ≤300 ms counts this operation **as fast**. That is fine if the SLI only asks about completion time, but **wrong** if the product goal is "successful responses within threshold."

Example instrumentation with a finite <code>outcome="success|error"</code> label:

~~~promql
# SLI A — FAST rate across all operations, regardless of outcome:
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[30m])
)
/
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

If the SLI contract is **"successful and no slower than 300 ms across all eligible attempts"**:

~~~promql
# SLI B — SUCCESSFUL and fast operations / all eligible operations.
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", outcome="success", le="0.3"
  }[30m])
)
/
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Both expressions share the **same denominator**, so their difference equals requests that were **fast yet unsuccessful**. What constitutes <code>success</code> must be defined by business semantics: HTTP 2xx, committed transaction, gateway approval, or normal return are **not automatically equivalent**.

If you want the ratio of **fast among successful operations**, both numerator and denominator must filter <code>outcome="success"</code>. That is a third metric with a **different denominator** and must not be confused with SLI B. State the choice clearly in panel titles and SLO documentation.

**Principle:** the numerator must be a **subset of the denominator**; never mix route, outcome, or `user_group` filters asymmetrically and claim the ratio represents the reliability of a single cohort.

## 12. User Groups Do Not Replace Other Operational Labels

Depending on requirements, you may need to slice by <code>service</code>, <code>environment</code>, <code>region</code>, <code>route</code>, and <code>user_group</code>:

~~~promql
# Separate SLI per group, by standardized region.
sum by (service, environment, region, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[30m])
)
/
sum by (service, environment, region, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

When you need a cross-region aggregate, remove <code>region</code> from <code>by</code> on **both sides**. Across all routes, each group's ratio also depends on **traffic mix**: premium users might mostly hit lightweight endpoints while guests hit heavier ones. A group-level gap **does not automatically prove** the backend prioritizes one group over another.

To investigate, compare identical <code>route</code> templates, environments, regions, and time ranges; cross-check error rates, traffic, payload classes, retries, and dependencies. Never put raw URL paths containing IDs into labels. Use stable templates such as <code>route="/checkout"</code> or <code>route="/orders/{id}"</code> if provided by instrumentation.

### <code>by</code> and <code>without</code>

<code>sum by(service,user_group)</code> **keeps only** those two labels; it drops <code>environment</code> even though the selector filtered `prod`. <code>sum without(instance)</code> **drops only** `instance` while keeping <code>pod</code>, <code>route</code>, <code>status</code>, and <code>region</code>, which can leave each group split across many series.

Choose explicit <code>by(service,environment,user_group)</code> when you want a stable output contract for Grafana/recording/alerting. Filter labels in the selector, then intentionally specify the retained label set.

## 13. Native Histograms: Computing Ratios with <code>histogram_fraction()</code>

For a native histogram Counter named <code>checkout_request_duration_seconds</code> (not float <code>_bucket</code> series), the appropriate PromQL pattern is:

~~~promql
histogram_fraction(
  0, 0.3,
  sum by (service, environment, user_group) (
    rate(checkout_request_duration_seconds{
      environment="prod"
    }[30m])
  )
)
~~~

Where:

- <code>rate(native_histogram[30m])</code> computes the histogram rate, detecting histogram-specific Counter resets.
- <code>sum by(...)</code> aggregates histograms by user group and service if bucket schemas are compatible; Prometheus reconciles resolutions and can emit warnings on incompatibility.
- <code>histogram_fraction(0,0.3,...)</code> estimates the fraction of observations with duration **between 0 and 0.3 seconds**, assuming non-negative durations.

**Accuracy difference:** native histograms typically do not have an exact 0.3-second bucket boundary; <code>histogram_fraction</code> interpolates and produces an **estimate**, whose accuracy depends on resolution/bucket layout. With a classic histogram having an explicit <code>le="0.3"</code> bucket, the ratio at that boundary is computed directly from the bucket Counter.

### Native histogram mean latency and p95 by group

~~~promql
# Mean latency (seconds/operation) per group.
sum by (service, environment, user_group) (
  histogram_sum(
    rate(checkout_request_duration_seconds{environment="prod"}[30m])
  )
)
/
sum by (service, environment, user_group) (
  histogram_count(
    rate(checkout_request_duration_seconds{environment="prod"}[30m])
  )
)

# p95 latency from aggregated native histogram rate.
histogram_quantile(
  0.95,
  sum by (service, environment, user_group) (
    rate(checkout_request_duration_seconds{environment="prod"}[30m])
  )
)
~~~

Do not write <code>histogram_count(checkout_request_duration_seconds_count)</code> when the source is a classic histogram float Counter. <code>histogram_count</code> operates only on histogram samples, not floats. Likewise, do not combine native and classic representations of the **same observations** in a numerator or denominator, as that double-counts them.

### "Success and fast" ratio with native histograms

If native histograms carry an `outcome` label:

~~~promql
(
  histogram_fraction(
    0, 0.3,
    sum by (service, environment, user_group) (
      rate(checkout_request_duration_seconds{
        environment="prod", outcome="success"
      }[30m])
    )
  )
  *
  sum by (service, environment, user_group) (
    histogram_count(
      rate(checkout_request_duration_seconds{
        environment="prod", outcome="success"
      }[30m])
    )
  )
)
/
sum by (service, environment, user_group) (
  histogram_count(
    rate(checkout_request_duration_seconds{environment="prod"}[30m])
  )
)
~~~

This computes **fast ratio within successes × success share of all attempts**; the success elements must exist with enough observations to compute. The result is an **estimate** because <code>histogram_fraction</code> interpolates. With native histograms, you can multiply fraction by success count-rate and divide by total count-rate as shown, or define recording rules for those components to avoid repeating computations.

## 14. Micrometer Instrumentation with Finite Labels

One approach is adding a **dedicated business Timer** if the checkout operation genuinely differs from the default HTTP server duration metric. Illustrative Java 17+ example using a Spring-managed <code>MeterRegistry</code> and Micrometer:

~~~java
package example.checkout;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.EnumMap;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.Callable;

@Component
public final class CheckoutLatencyMeters {
    public enum UserGroup { GUEST, STANDARD, PREMIUM, UNKNOWN }
    public enum Outcome { SUCCESS, ERROR }

    private final MeterRegistry registry;
    private final Map<UserGroup, Map<Outcome, Timer>> meters =
            new EnumMap<>(UserGroup.class);

    public CheckoutLatencyMeters(MeterRegistry registry) {
        this.registry = registry;
        for (UserGroup group : UserGroup.values()) {
            Map<Outcome, Timer> perOutcome = new EnumMap<>(Outcome.class);
            for (Outcome outcome : Outcome.values()) {
                Timer timer = Timer.builder("checkout.request.duration")
                        .description("Completed checkout operation duration.")
                        .tag("user_group", group.name().toLowerCase(Locale.ROOT))
                        .tag("outcome", outcome.name().toLowerCase(Locale.ROOT))
                        .serviceLevelObjectives(
                                Duration.ofMillis(100),
                                Duration.ofMillis(300),
                                Duration.ofSeconds(1))
                        .minimumExpectedValue(Duration.ofMillis(1))
                        .maximumExpectedValue(Duration.ofSeconds(10))
                        .publishPercentileHistogram()
                        .register(registry);
                perOutcome.put(outcome, timer);
            }
            meters.put(group, perOutcome);
        }
    }

    public <T> T observe(UserGroup group, Callable<T> operation)
            throws Exception {
        UserGroup safeGroup = group == null ? UserGroup.UNKNOWN : group;
        Timer.Sample sample = Timer.start(registry);
        Outcome outcome = Outcome.ERROR;
        try {
            T result = operation.call();
            outcome = Outcome.SUCCESS;
            return result;
        } finally {
            sample.stop(meters.get(safeGroup).get(outcome));
        }
    }
}
~~~

This code pre-registers **4 groups × 2 outcomes = 8 Timers**, rather than registering meters per request ID. <code>serviceLevelObjectives(Duration.ofMillis(300))</code> configures a bucket at **300 ms** matching the classic query <code>le="0.3"</code> when the Prometheus registry exports that bucket. <code>publishPercentileHistogram()</code> adds extra buckets for computing p95/p99 via <code>histogram_quantile</code>; it carries memory and time-series overhead, so enable it only when needed.

**Explicit limitations of this example:**

- <code>Outcome.SUCCESS</code> here only means <code>Callable</code> completed **without throwing an exception**. It **does not mean** payment was approved or HTTP 2xx was returned. If business declined/failed results return normally, define additional outcomes and pick labels according to the contract.
- The Timer stops when <code>Callable</code> returns or throws. If it merely returns a <code>Future</code>, this measures **submission time**, not asynchronous completion; stop the Timer in the completion hook instead.
- A Timer already provides count and sum; do not create another Counter just to count the same attempts.
- If the application already instruments HTTP latency with appropriate labels, **do not duplicate the same measurement** just for a new dashboard. Consider adding finite tags via Observation/MeterFilter mechanisms appropriate to your project version, or define a Timer for a genuinely distinct business step.
- All samples depend on running code and Prometheus scraping; this Java snippet is a learning example and is not claimed to have been tested in the workspace.

## 15. Adding Labels to Metrics Without Causing Cardinality Explosion

Suppose you have 5 services, 20 pods/service, 4 user groups, 2 outcomes, 8 route templates, and 30 bucket boundaries. Counting classic buckets alone:

~~~text
5 services × 20 pods × 4 groups × 2 outcomes × 8 routes × 30 buckets
= 192,000 bucket series (upper-bound estimate from label product)
~~~

That excludes <code>_sum</code>, <code>_count</code>, region, method, environment, and pod churn. Adding <code>user_id</code> with millions of values causes series counts to grow out of control.

Add a dimension only when it enables a **concrete operational action**:

| Dimension | Include in histogram? | Rule |
|---|---|---|
| <code>user_group</code> (4 values) | Maybe | Only when the service contract requires comparing experience across groups |
| <code>outcome</code> (2–4 values) | Yes | Distinguishes "fast" from "successful and fast" |
| <code>route</code> template | Conditionally | Separates flows with distinct semantics/latency; never raw URLs |
| Finite <code>region</code> | When drill-down needed | Should come from standard infrastructure metadata |
| <code>instance</code>, <code>pod</code> | Usually added by scrape | Aggregated at query time for service level; still incurs ingest cost |
| Unbounded <code>plan_id</code>, <code>tenant_id</code> | Avoid | High cardinality, risks exposing customer activity |
| <code>email</code>, <code>user_id</code>, token | **No** | Identifiers/sensitive data, data and cardinality risk |
| Inferred sensitive-trait groups | **No** by default | Handle only via an approved process; never instrument ad hoc |

Track the <code>unknown</code> label to monitor missing classification rates:

~~~promql
sum(
  rate(checkout_request_duration_seconds_count{
    environment="prod", user_group="unknown"
  }[30m])
)
/
sum(
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

If this spikes after a deploy, the classifier or auth context may have changed. Do not exclude <code>unknown</code> from the denominator to make SLO reports look prettier. How `unknown` is treated in official SLOs must be consistently defined, possibly reported separately without dropping observations.

## 16. Minimum Observation Counts and Statistical Risk

The `premium` group has 10 operations, 9 fast, 90% compliance. The `guest` group has 10,000 operations, 9,000 fast, also 90% compliance. Both show **the same 90%** yet have vastly different inferential reliability.

A traffic threshold does not make a ratio more accurate; it simply prevents drawing strong conclusions from too few observations. For a panel or alert, you can require at least 100 observations per 30 minutes:

~~~promql
(
  sum by (service, environment, user_group) (
    rate(checkout_request_duration_seconds_bucket{
      environment="prod", le="0.3"
    }[30m])
  )
  /
  sum by (service, environment, user_group) (
    rate(checkout_request_duration_seconds_count{
      environment="prod"
    }[30m])
  )
)
and on (service, environment, user_group)
(
  sum by (service, environment, user_group) (
    increase(checkout_request_duration_seconds_count{
      environment="prod"
    }[30m])
  ) >= 100
)
~~~

The <code>and</code> operator **filters out groups below the sample threshold**; it does not turn missing-data ratios into 0%. The threshold 100 is an example only. Observation counts from <code>increase</code> are also **Counter estimates** (with extrapolation) and do not replace rigorous statistical testing; if a dashboard informs policy decisions, use proper confidence intervals and sample design outside PromQL.

Do not "compensate" for low-traffic groups by stretching the window indefinitely and ignoring app changes; 24 hours gives more samples while hiding an outage happening in the last 15 minutes.

## 17. Zero Traffic, Missing Buckets, and Scrape Errors Are Not 100% SLO

At least four states must be separated:

1. **No new observations:** count-rate equals 0 while the target is UP; ratio <code>0/0</code> is undefined.
2. **Insufficient raw samples:** newly instrumented or scrape interval too long; <code>rate()</code> may return no series.
3. **Target down/stale:** data lost; cannot claim latency compliance remains healthy.
4. **300 ms bucket absent on some pods:** denominator has data while numerator is missing; the ratio is wrong even though the query still returns a number.

Monitor separately:

~~~promql
# Target present but latest scrape failed.
up{job="checkout"} == 0

# No up series at all for checkout job.
absent(up{job="checkout"})

# Raw histogram count rates to distinguish zero traffic from missing query results.
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_count[30m])
)
~~~

<code>absent(up{job="checkout"})</code> detects **complete absence** of the job, not a single dropped pod in a multi-replica fleet. You need an expected-target inventory or suitable discovery mechanism to catch partial loss.

**Do not use <code>clamp_min(denominator, epsilon)</code> and treat zero-traffic outputs as valid latency ratios.** Clamping can help in alerts with a separate traffic guard, but it does not create missing data and can mask <code>NaN</code>/undefined states.

## 18. Technical Errors and Latency SLIs Can Move in Opposite Directions

For example, after a release:

- Many successful requests previously ran in 500 ms.
- The new release causes some requests to reject immediately in 5 ms.
- The ≤300 ms ratio **increases** due to fast-failing errors.
- Yet actual user experience **gets worse** because the failure rate climbed.

Therefore, a dashboard should simultaneously show:

- **Fast** ratio across all observations.
- **Successful and fast** ratio across all eligible attempts.
- Error rate by outcome/status.
- Observation/traffic counts to contextualize the ratio.
- Mean and p95/p99 latency, if the distribution permits.

Never substitute a <code>latency SLI</code> for an <code>availability SLI</code>; a service returning 500s very quickly is not a reliable service.

## 19. Recording Rules: Storing Summable Components Before Ratios

Suppose the same formula powers dozens of panels and alerting rules. You can record the **rate of threshold-compliant observations** and the **rate of all observations**, rather than only the divided ratio:

~~~yaml
groups:
  - name: checkout-user-group-sli
    interval: 30s
    rules:
      - record: service_user_group:checkout_fast_300ms:rate30m
        expr: |
          sum by (service, environment, user_group) (
            rate(checkout_request_duration_seconds_bucket{
              environment="prod", le="0.3"
            }[30m])
          )

      - record: service_user_group:checkout_observations:rate30m
        expr: |
          sum by (service, environment, user_group) (
            rate(checkout_request_duration_seconds_count{
              environment="prod"
            }[30m])
          )

      - record: service_user_group:checkout_duration:rate30m
        expr: |
          sum by (service, environment, user_group) (
            rate(checkout_request_duration_seconds_sum{
              environment="prod"
            }[30m])
          )
~~~

These are **illustrative recording rule names**; align on your organization's naming convention before shipping. From these recorded rates:

~~~promql
# Ratio of operations ≤300ms.
service_user_group:checkout_fast_300ms:rate30m
/
service_user_group:checkout_observations:rate30m

# Mean latency (seconds) over the exact same 30-minute window.
service_user_group:checkout_duration:rate30m
/
service_user_group:checkout_observations:rate30m
~~~

Advantage: numerator and denominator remain **summable** and can be rolled up further to the service level intentionally. If you only recorded per-group ratios and ran <code>avg</code> on them, you could not reconstruct the properly weighted service-wide ratio when groups differ in traffic.

Limitations: the rule has a **fixed 30-minute** rate window and cannot be switched to a 5-minute rate by changing a range selector on the recorded series; recording rules create **additional series in the TSDB**; labels dropped by <code>by</code> cannot be recovered. If recorded series feed alerts routed by <code>owner_team</code>, retain trusted owner metadata or join against an appropriate catalog.

## 20. Per-user_group SLO Alert With Sample-Size Guard

Example assuming a target of ≥95% operations ≤300 ms, alerting when the ratio drops **below 95%** with at least 100 observations per 30 minutes sustained for 10 minutes:

~~~yaml
groups:
  - name: checkout-user-experience
    rules:
      - alert: CheckoutGroupLatencySloLow
        expr: |
          (
            service_user_group:checkout_fast_300ms:rate30m{
              environment="prod"
            }
            /
            service_user_group:checkout_observations:rate30m{
              environment="prod"
            }
          ) < 0.95
          and on (service, environment, user_group)
          (
            service_user_group:checkout_observations:rate30m{
              environment="prod"
            } * 1800 >= 100
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout ≤300ms rate low for {{ $labels.service }}"
          description: "Group {{ $labels.user_group }}; check traffic, outcomes, region, and dependencies."
~~~

Note: <code>rate30m * 1800</code> is an **estimate of observations in 30 minutes** because 30 minutes = 1,800 seconds; it is not an exact transaction count. The sample-size guard prevents a few requests from flapping the alert.

**This is an exercise threshold, not a drop-in production rule.** Formal SLOs may use error-budget burn rates, short/long window pairs, and different coverage policies. Design explicit policies for low-traffic or insufficient-data groups; if a group has no series, ratio alerts usually **do not fire** rather than automatically reporting missing data.

### Success+fast alert

If the SLO is defined as **successful and fast** rather than merely "fast", build a recorded numerator from <code>bucket{outcome="success",le="0.3"}</code>, keep the denominator over all eligible attempts, and use a distinct rule/alert name. Never silently change the semantics of an existing recording rule that dashboards and alerts already depend on.

## 21. Grafana: Laying Out Dashboards to Prevent Wrong Conclusions

A practical dashboard should pair panels over consistent time ranges:

| Panel | Content | Unit |
|---|---|---|
| 1. Group throughput | <code>sum by(user_group)(rate(_count[5m]))</code> | operations/second |
| 2. ≤300ms ratio | Aggregated <code>rate(_bucket{le="0.3"})/rate(_count)</code> | 0–100% |
| 3. Mean latency | <code>sum(rate(_sum))/sum(rate(_count))</code> | seconds (displayed as ms) |
| 4. p95 latency | <code>histogram_quantile(0.95, sum by(user_group,le)(rate(_bucket)))</code> | seconds |
| 5. Error rate | Error outcome count-rate / total count-rate | 0–100% |
| 6. Observations in window | <code>sum(increase(_count[window]))</code> | operations |
| 7. Unknown taxonomy | <code>unknown</code> count-rate / total count-rate | 0–100% |

In a Grafana Prometheus datasource:

~~~promql
# Time series panel example; Grafana interpolates $__rate_interval.
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[$__rate_interval])
)
/
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[$__rate_interval])
)
~~~

<code>$__rate_interval</code> is a **Grafana variable**, not native PromQL syntax. Outside Grafana, replace it with literals like <code>[5m]</code> or <code>[30m]</code> as appropriate. For formal SLOs requiring a 30-minute window, use a **fixed `[30m]` window** or a well-contracted recording rule instead of letting auto-windows change when zooming.

Use legends like <code>{{service}} / {{user_group}}</code> only when those labels **remain in the output** after <code>by</code>. If you want alerts per region, create per-region panels/drill-downs **preserving valid labels** rather than inferring from region-collapsed series.

### Do not let the time picker alter SLO semantics

Grafana's "Last 24h" controls the query range <code>start/end</code>, not the per-point evaluation window. With <code>[30m]</code>, every point along the 24-hour line is still the ratio of the **30-minute window ending at that point**. Do not sum or average percentages across overlapping windows and call that the exact daily request ratio.

To compute the ratio over the **entire 24 hours**, use `increase` of numerator and denominator over <code>[24h]</code> at **one evaluation timestamp** at the end of the period, or an equivalent histogram source—still verifying sample completeness and lifecycle.

## 22. Segment Experience Differences Do Not Prove Causation

The `guest` group being slower than `premium` can happen because:

- Guests trigger additional risk-verification steps, while premium users mostly call lightweight routes.
- Guests are concentrated in a region affected by network/dependency issues.
- Guest responses have larger payloads or different caching behavior.
- One group experiences more retries or a different exception rate.
- Sample sizes, deployment times, and traffic histories are not comparable.
- The measured endpoint covers **server** time only, while user pain comes from network/client rendering.

Therefore, before concluding that a group is being "prioritized":

1. Confirm exact duration and outcome measurement boundaries.
2. Compare the same route template, time, region, and environment where meaningful.
3. Inspect observation counts and window width; watch out for low-traffic groups.
4. Check errors, timeouts, dependencies, caches, rollouts, and label ownership.
5. Use permitted logs/traces to investigate requests **without putting identities into metrics**.
6. Assess policy/privacy impact before sharing disparities or making decisions from them.

**Per-group ratios are a signal for investigation, not causal proof** about people or application intent.

## 23. Lab A — Inspecting Raw Metrics and the 300 ms Bucket

Assume Prometheus is running at <code>http://localhost:9090</code> and scraping the checkout exporter. If your environment uses another URL/port, substitute accordingly; do not alter production config just to run examples.

### Step 1: check targets

~~~bash
curl -fsS 'http://localhost:9090/-/ready'
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

Under **Status → Targets**, check that the checkout target is active, inspect <code>Last Error</code>, and query <code>up{job="checkout"}</code>. If <code>up=1</code> yet the histogram is missing, instrumentation may be absent, no traffic has arrived yet, or the metric is being filtered.

### Step 2: inspect exposition

~~~bash
# Illustrative endpoint; substitute URL, auth, and network for your environment.
curl -fsS 'http://checkout-app:8080/actuator/prometheus' |
  grep 'checkout_request_duration_seconds'
~~~

Expected for a classic histogram:

~~~text
checkout_request_duration_seconds_bucket{...,user_group="guest",le="0.3"} ...
checkout_request_duration_seconds_bucket{...,user_group="standard",le="0.3"} ...
checkout_request_duration_seconds_bucket{...,user_group="premium",le="0.3"} ...
checkout_request_duration_seconds_count{...,user_group="guest"} ...
checkout_request_duration_seconds_sum{...,user_group="guest"} ...
~~~

The <code>...</code> placeholders above are **illustrative notation only**, not valid exposition lines. If samples are named <code>http_server_requests_seconds_...</code> instead of <code>checkout_request_duration_seconds_...</code>, update queries to the **actual metric name**; do not mix two sources simply because both measure duration.

Confirm <code>le="0.3"</code> exists on **every series contributing to the groups**, and verify <code>unknown</code>, <code>outcome</code>, and `environment` labels.

### Step 3: verify labels and metric types via PromQL

~~~promql
checkout_request_duration_seconds_count{environment="prod"}

checkout_request_duration_seconds_bucket{
  environment="prod", le="0.3"
}

checkout_request_duration_seconds_sum{environment="prod"}
~~~

These expressions inspect **raw Counter values**, not latency compliance rates over a window. If raw values do not appear, troubleshoot instrumentation/scraping before building SLOs.

## 24. Lab B — Hand Calculation vs. PromQL

Using the table in section 9 over the same 30-minute window, compute by hand:

~~~text
guest:    910 / 1000 = 0.91 = 91%
standard: 980 / 1000 = 0.98 = 98%
premium:   99 / 100  = 0.99 = 99%
unknown:   14 / 20   = 0.70 = 70%
~~~

Plug numbers into the cross-pod sum from section 10. For example, standard: 900 and 100 observations; 882 and 98 fast observations. The correct result is:

~~~text
(882 + 98) / (900 + 100) = 0.98
~~~

### Query Prometheus

~~~promql
# First verify observation increase per group.
sum by (service, user_group) (
  increase(checkout_request_duration_seconds_count[30m])
)

# Next verify fast numerator per group.
sum by (service, user_group) (
  increase(checkout_request_duration_seconds_bucket{le="0.3"}[30m])
)

# Finally compute the ratio over the same scope.
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_bucket{le="0.3"}[30m])
)
/
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_count[30m])
)
~~~

In a real environment, **do not expect the exact numbers from the hypothetical table**. The table teaches arithmetic; real time series involve Counter resets, extrapolation, instance churn, scrape gaps, and traffic mix.

### Using HTTP instant query at a shared timestamp

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' --data-urlencode 'query=sum by (service,user_group) (rate(checkout_request_duration_seconds_bucket{environment="prod",le="0.3"}[30m])) / sum by (service,user_group) (rate(checkout_request_duration_seconds_count{environment="prod"}[30m]))'
~~~

The API returns <code>data.result[].metric</code> with labels and <code>value</code> as the ratio at one evaluation timestamp. To compare two queries without time drift, pass the same <code>time</code> parameter in the API or fix a timestamp in the UI.

## 25. Lab C — SLOs, Low Traffic, and Fast Errors

Test three scenarios against controlled staging data:

| Scenario | Count increase | Bucket ≤300 ms increase | Fast ratio | Interpretation |
|---|---:|---:|---:|---|
| 100 fast successes | +100 | +100 | 100% | Both latency and success look good if success contract holds |
| 90 fast successes, 10 errors in 20 ms | +100 | +100 | 100% | **Latency SLI stays 100%**, yet success+fast is only 90% |
| 1 successful 600 ms operation | +1 | +0 | 0% | Sample too small to conclude steady-state SLO violation |

**Practice task:** compare SLI A (fast) against SLI B (successful and fast). In the second scenario, the two numbers must differ; if they do not, verify whether <code>outcome</code> is being recorded properly.

### Effect of window and query step

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' --data-urlencode 'query=sum by (user_group) (rate(checkout_request_duration_seconds_bucket{le="0.3"}[30m])) / sum by (user_group) (rate(checkout_request_duration_seconds_count[30m]))' --data-urlencode 'start=2026-12-06T00:00:00Z' --data-urlencode 'end=2026-12-06T01:00:00Z' --data-urlencode 'step=60s'
~~~

Adjust timestamps to a range where your environment actually has data; this snippet illustrates the API. Over one hour with a 1-minute step, the query returns 61 evaluation timestamps, where **each point is the ratio of a sliding 30-minute window**. Do not take a simple average of those 61 ratios as the exact hourly SLI.

## 26. Diagnostic Runbook When a User Group Shows a Bad Ratio

| Symptom | Possible cause | How to verify |
|---|---|---|
| Guest group unusually low | Guest flow has extra steps or slow dependency | Compare route, outcome, region, and identical time window |
| All groups' compliance climbs while 5xx also climbs | Fast-failing errors make latency SLI look "pretty" | Compute success+fast and error rate |
| <code>_count</code> exists but 0.3 bucket missing | SLO bucket not enabled in Micrometer/exporter | Inspect histogram config and raw exposition |
| Ratio differs across pods | Workload mix, bucket config, scrape gaps | Compare raw <code>_bucket</code>/<code>_count</code> per instance |
| A group vanishes after deploy | Classifier changed taxonomy, missing label, or filter | Check enum mappings, <code>unknown</code>, and instrumentation |
| Premium has only 2 requests, 50% ratio | Very small sample | Use sample-size guard; avoid over-interpreting |
| Ratio is <code>NaN</code> | Denominator is 0 | Display no observations; never auto-convert to 0% |
| Query is empty | Series stale/absent, only one sample, wrong labels | Check target <code>up</code>, raw metrics, and time range |
| Classic 0.3 SLI drops abnormally after rollout | Some pods lack <code>le="0.3"</code> | Check bucket inventory per instance |
| Good mean yet low threshold compliance | Bimodal distribution or many requests just above threshold | Inspect histogram buckets/p95 and request mix |
| Native ratio differs from classic | Interpolation, bucket resolution, migration | Compare schema, extrapolation, and data sources |
| Metrics query slow | Cardinality <code>user_group × route × status × le × pod</code> | Reduce dynamic labels, add recording rules, tune window |
| Alerts missing owner/team | <code>sum by</code> dropped routing labels | Standardize metadata and keep owner in output |
| Small group exposed on shared dashboard | Segment too small/private | Restrict access, merge groups, use appropriate reporting |

### Quick verification sequence

1. **Contract:** which operation is measured, server vs. end-to-end latency, all attempts vs. successes?
2. **Metric type:** classic histogram, native histogram, or summary/Gauge?
3. **Inputs:** do both `_count` and bucket 0.3 exist across all pods with matching labels?
4. **Scraping:** target UP, enough raw samples in window, no timeouts/staleness?
5. **Groups:** finite, non-overlapping groups; is <code>unknown</code> percentage rising?
6. **Numerator/denominator:** matching route/service/environment/user_group, positive denominator, valid bucket subset?
7. **Aggregation:** `rate` per series before `sum`, no averaging of pod ratios?
8. **Correlation:** traffic, errors, p95, cache, dependencies, recent deployments?
9. **Privacy:** does the group have enough observations and appropriate visibility permissions?
10. **Action:** are owner and runbook defined for per-group service degradation?

## 27. Self-Assessment Exercises with Answers

**1.** Classic histogram <code>_bucket{le="0.3"}</code> increases by 950 and <code>_count</code> increases by 1,000 in the same window. What is the fast ratio? **Answer:** 950/1000 = 95%.

**2.** If duration is **exactly** 300 ms, does bucket <code>le="0.3"</code> count the observation? **Yes**, because <code>le</code> means less-than-or-equal.

**3.** Can you compute the ≤300 ms ratio solely from <code>_sum</code>/<code>_count</code>? **No**; you need buckets or a native histogram with distribution data, because mean cannot determine threshold ratios.

**4.** Group A has 9/10 fast requests; Group B has 900/1000 fast requests. Do the equal ratios carry equal inferential confidence? **No**; the sample sizes differ hugely.

**5.** Pod-a is 99% fast across 900 requests; pod-b is 60% fast across 100 requests. Is the overall ratio 79.5%? **No**; the weighted ratio is <code>(891+60)/1000 = 95.1%</code>.

**6.** Why not use <code>avg by(user_group)(ratio_per_pod)</code> for the SLO? **Because** pods carry different traffic volumes; you must sum buckets and counts first, then divide.

**7.** An HTTP 500 takes 10 ms. Is it counted as "fast"? **Yes** if the SLI only measures latency; **no** if the SLI requires successful and fast.

**8.** One client sends 500 fast requests, another sends 1 slow request. Does a grouped histogram tell you the percentage of **unique users** who got fast responses? **No**; histograms count observations, not unique individuals.

**9.** If a classic histogram lacks a 300 ms bucket but has 250 ms and 500 ms, does querying <code>le="0.3"</code> interpolate automatically? **No**; you must configure a bucket at the threshold or use native histograms with a different evaluation method.

**10.** Does a classic histogram ratio need to keep <code>le</code> in <code>sum by</code> when the selector already pins <code>le="0.3"</code>? **No**; you can drop <code>le</code> because every series only has bucket 0.3 left. For <code>histogram_quantile</code> over all buckets, **you must keep <code>le</code>**.

**11.** Does a ratio of 0.99 mean 99 ms latency? **No**; 0.99 is the fraction (99%) of operations meeting the stated threshold, not a time unit.

**12.** Does taking each pod's p95 and running <code>avg</code> give the user_group p95? **No**; aggregate histogram bucket rates by group first, then call <code>histogram_quantile</code>.

**13.** Can <code>increase(_count[30m])</code> return 100.5 observations? **Yes**; it is a Counter estimate with extrapolation from samples.

**14.** If no new requests arrive, is the latency SLI 100%? **Undefined** when the denominator is 0; handle no-traffic and no-data policies separately.

**15.** Is <code>histogram_fraction(0,0.3, rate(native[30m]))</code> always exact? **No**; when 0.3 is not a bucket boundary, native histograms must interpolate.

**16.** Which labels should be avoided? **Answer:** user ID, email, session ID, raw URLs containing IDs, customer names, and sensitive or unbounded labels.

**17.** Does a group disappearing from discovery mean it has no users? **No**; targets or metrics may be lost, or the classifier changed. Check scrape health and inventory.

**18.** Can <code>user_group</code> be added via target relabeling? **No** if it varies per request; target relabeling only knows target-level metadata.

**19.** If Grafana shows Last 24h and the expression uses <code>[30m]</code>, how far back does each point look? **30 minutes**; the time picker controls the horizontal axis span.

**20.** Can "end-to-end latency on the user's device" be concluded from a server Timer? **No**; a server Timer does not measure network or client rendering unless instrumentation explicitly covers them.

## 28. Acceptance Checklist and Official References

| Criterion | Required evidence |
|---|---|
| Contracted SLI | Operation, measurement boundaries, threshold, window, success, denominator clear |
| Group taxonomy | Finite, mutually exclusive groups with <code>unknown</code> and trusted source |
| Personal data | No PII/IDs in labels; dashboard access and small-group thresholds governed |
| Format | Confirmed classic/native histogram or summary, never mixed |
| 300 ms bucket | Classic has <code>le="0.3"</code> on **every relevant series** |
| Count and sum | Describe the exact same eligible observations with consistent units |
| Query order | <code>rate/increase</code> before <code>sum</code> to handle per-pod resets |
| Ratio | Numerator is a subset of denominator, matching group labels, traffic > 0 |
| Mean | Total duration-rate / total count-rate, never average of pod means |
| p95 | Aggregate buckets by <code>le</code> before <code>histogram_quantile</code> |
| Missing/low traffic | No data, zero, and small groups not turned into fake healthy SLOs |
| Alerts | Threshold/`for`/traffic guard approved, independent scrape alerts present |
| Grafana | Units %, seconds/ms, group legend labels correct; SLO window not auto-altered |
| Representativeness | Compare same route, region, and outcome to check traffic mix |
| TSDB | Series count/histogram buckets/cardinality and recording rule cost controlled |
| Rollout | Unit/integration tests, staging readback, rollback plan when changing taxonomy/metrics |

Official documentation:

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic <code>le="0.3"</code>, threshold compliance rates, Apdex, native <code>histogram_fraction</code>, and warnings on missing buckets.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>histogram_fraction</code>, <code>histogram_quantile</code>, <code>histogram_count</code>/<code>histogram_sum</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vector selectors, labels, evaluation timestamps, and staleness.
- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): <code>sum by</code>, <code>without</code>, and vector matching.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): units, metric names, and keeping cardinality bounded.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing query components.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, labels, annotations, and alert behavior.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): native histogram data, resets, and bucket schema reconciliation.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histograms, <code>serviceLevelObjectives</code>, bucket control, and overhead.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timing operations, count/sum, and Timer lifecycle.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): time ranges, query types, and <code>$__rate_interval</code>.

**Conclusion:** To examine **latency and threshold compliance rates across user groups**, you need (1) finite, business-meaningful, non-identifying groups; (2) a histogram measuring the right operation and duration; (3) a numerator of "operations ≤300 ms" from a classic 300 ms bucket or native <code>histogram_fraction</code>; (4) a denominator of all eligible observations with matching labels and window; and (5) properly weighted aggregation of counts/rates **before dividing**. Clearly distinguish "fast" from "successful and fast", guard against low traffic/missing buckets, and never infer causation from group differences alone. Done right, Prometheus, TSDB, Grafana, and recording/alerting rules reliably reflect experience differences while protecting user data.
