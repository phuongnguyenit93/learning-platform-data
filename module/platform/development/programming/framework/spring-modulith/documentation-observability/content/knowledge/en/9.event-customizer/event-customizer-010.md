# Evaluating the Cost of Adding Business Tags

## 1. Context: One Small Tag Can Create Many Time Series

In a Spring Boot application structured with **Spring Modulith**, an application module such as `orders` may publish events like `OrderPlaced`, `OrderCancelled`, and `OrderPaid`. **Spring Modulith Event Metrics** lets you track event publishing activity via Micrometer. For operational analysis, teams often want to enrich metrics with business details—such as **order channel** (`WEB`, `MOBILE`, `PARTNER`) or **market** (`VN`, `TH`, `SG`, `OTHER`).

The added detail answers sharper questions: did `OrderPlaced` traffic from the `MOBILE` channel drop after a deployment? However, every new tag can also sharply increase the number of **time series** your metrics system must store, index, scrape, and query. In particular, attaching `orderId` or `customerId` to metrics makes costs scale with transaction volume rather than the number of business categories.

In the **Event customizer** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`, this lesson guides you through weighing **analytical value versus operational cost** before adding business tags to event metrics. It is part of the broader goal: combining the module graph, Actuator, event metrics, tracing, and context propagation to verify modular architecture while the system runs.

After completing this lesson, you should be able to:

- Distinguish a metric tag from an event payload and a trace attribute.
- Estimate the added time series and metric samples when introducing one or more tags.
- Pick suitable business fields to customize with `ModulithEventMetricsCustomizer`.
- Verify real results via Actuator/Prometheus while avoiding double-counting counters.
- Propose log/trace/business-query alternatives when a tag's cardinality is too high.

## 2. What Data Does an Event Customizer Actually Change?

Spring Modulith includes instrumentation for domain event publication. In versions supporting this event metrics model, the two key counter forms are:

| Meter | Meaning | Documented Default Metadata |
| --- | --- | --- |
| `module.events.published` | Aggregate counter for domain event publications | `module.identifier`, `module.name`, `module.event.type` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Individual counter for a single event type of a module | `module.identifier`, `module.name`; tags can be added via event customizer |

`module.event.type` distinguishes the **event type**. `module.identifier` identifies the **module originating the recorded activity**, and `module.name` helps display the module name. These analytical dimensions are already provided. Never add a new tag merely to duplicate information already present under another name.

Example for the `OrderPlaced` event:

```text
Aggregate counter:
  name = module.events.published
  module.identifier = orders
  module.name = Orders
  module.event.type = OrderPlaced

Individual counter for the event:
  name = module.events.published.orders.OrderPlaced
  module.identifier = orders
  module.name = Orders
  sales.channel = MOBILE          # illustrative added tag
```

Counter names and values in this example illustrate **how to read the data**, not a dump from a live app. Actual metric names exported to Prometheus may be normalized differently from Micrometer names. When using the `ModulithEventMetricsCustomizer` API, check the documentation for your **exact version**: the customizer targets metrics for specific event types—do not assume every added tag automatically appears on the aggregate counter.

### 2.1. Metric Tags Differ from Trace Attributes and Event Payloads

| Data Location | Purpose | Example | Cost Characteristics |
| --- | --- | --- | --- |
| **Metric label/tag** | Aggregate and filter continuous measurement series | `sales.channel=MOBILE` | Each label combination can spawn a separate time series |
| **Span attribute** | Investigate a specific operation in a trace | `order.id` when policy permits | Cost scales with retained, stored, and indexed spans |
| **Structured log field** | Look up a specific execution | `orderId` or `eventId` | Cost scales with log volume and indexed fields |
| **Event payload** | Carry business contract data for consumers | `OrderPlaced(orderId, channel)` | Processing/transport/storage cost, independent of metric label choices |
| **Business table** | Query/reconcile transactions | Order database record | Database storage and business query cost |

A field present in an event payload **should not automatically become a metric tag**. Having `orderId` inside a Java record does not make `orderId` cardinality-safe. Traces and logs also carry their own costs and data-protection rules, yet are usually far better suited than metrics for looking up individual orders.

## 3. Cardinality Is the First Yardstick

**Cardinality of a tag** is the number of distinct values that tag can take. For metrics, you must care about the **combined cardinality** of the entire tag set on a meter, plus infrastructure dimensions such as `instance`, `job`, `pod`, or deployment environment.

Examples:

| Candidate Tag | Sample Values | Expected Cardinality | Initial Assessment |
| --- | --- | ---: | --- |
| `sales.channel` | `WEB`, `MOBILE`, `PARTNER` | 3 | Usually suitable if tied to a clear analytical question |
| `market` | `VN`, `TH`, `SG`, `OTHER` | 4 | Potentially suitable; check if an equivalent label already exists |
| `fulfillment.mode` | `DELIVERY`, `PICKUP` | 2 | Potentially suitable for relevant events |
| `customer.tier` | `FREE`, `STANDARD`, `PREMIUM` | 3 | Weigh privacy and actual necessity |
| `tenant.id` | Thousands or tens of thousands of tenants | Very large | Usually unsuitable as a default metric label |
| `order.id` | One value per most orders | Nearly unbounded | Unsuitable |
| `customer.email` | Personal identifier, highly variable | Very large | Unsuitable for both cardinality and data protection |
| `error.message` | May embed dynamic arguments and IDs | Hard to bound | Unsuitable; use a bounded error category if needed |

A tag with cardinality 3 is not guaranteed to be cheap in every scenario. If a metric already has multiple dimensions with many combinations, multiplying by three can still break your budget. Conversely, a tag with 20 values where only a few combinations ever occur can cost less than the **upper-bound estimate**. Therefore, estimate **actual active series**, rather than judging each tag in isolation.

### 3.1. Estimation Formula

For a set of series with **n label dimensions**, an approximate upper bound is:

\[
S_{\max} = \prod_{i=1}^{n} C_i
\]

Where `C_i` is the value count of the `i`-th label. For event metrics, a quick estimate is:

\[
S_{\max} \approx N_{\mathrm{event\ type}}\times
N_{\mathrm{channel}}\times N_{\mathrm{market}}\times
N_{\mathrm{instance}}
\]

**This is an upper bound, not the exact number of time series guaranteed to appear.** Dimensions are not always independent: some event types occur only in one market; an individual event counter is only registered once that tag combination occurs; some instances never handle that event. Actual counts depend on how the system creates/retains meters, process lifecycles, and traffic. When using `module.identifier` and event type, do not multiply total modules by total event types if each event type belongs to only one module—that produces an overly inflated estimate.

## 4. Quantitative Example: From Dozens to Millions of Potential Series

Suppose an application has **12 valid module–event type pairs** and **6 instances** emitting metrics. Consider one event counter family tagged with business attributes per combination, ignoring other infrastructure dimensions for now.

| Option | Max Combinations | Relative to Baseline |
| --- | ---: | ---: |
| Module–event type and instance only | 12 × 6 = **72** | 1× |
| Add `sales.channel` (3 values) | 12 × 6 × 3 = **216** | 3× |
| Add `market` (4 values) | 12 × 6 × 3 × 4 = **864** | 12× |
| Add `tenant.id` (20,000 values) | 12 × 6 × 3 × 4 × 20,000 = **17,280,000** | 240,000× |

This model is only for **hypothetical sizing**, not a prediction that Spring Modulith will always allocate all 17,280,000 series. In reality many combinations never arise, yet `tenant.id` or `order.id` remains a severe hazard because the value set grows endlessly with customers or orders.

**Account for scraped sample volume as well.** At a 30-second scrape interval, each continuously active series exported on every scrape can generate:

\[
N_{\mathrm{samples/day/series}} = 86\,400 / 30 = 2\,880
\]

Assuming all series remain active throughout the day:

| Option | Series | Samples/Day | Samples over 7 Days |
| --- | ---: | ---: | ---: |
| Baseline | 72 | 207,360 | 1,451,520 |
| Add `sales.channel` | 216 | 622,080 | 4,354,560 |
| Add `sales.channel` and `market` | 864 | 2,488,320 | 17,418,240 |

These numbers are **not yet disk footprint or billing cost**. Real costs also depend on compression, retention, remote write, backend indexing, scrape success rate, per-series activity, and governance factors. Still, the math demonstrates how a seemingly tiny tag can substantially multiply ingestion rate and stored series.

### 4.1. Why Event Throughput Does Not Equal Cardinality

If one million `OrderPlaced` events in a day all use the same `sales.channel=WEB` on one instance, the counter **increments one million times**, yet typically remains **one series** for that label combination. That differs starkly from a unique `order.id`: every publication can register a brand-new label combination, pushing series counts up with transaction volume.

In other words, **throughput** answers "how many publications occurred?"; **cardinality** answers "how many distinct measurement series must be managed?". Both metrics matter, but they cannot be conflated.

## 5. What Costs Actually Arise

| Category | Why a New Tag Impacts It | Signal to Measure |
| --- | --- | --- |
| **Application memory** | Micrometer registry holds registered meters/series and metadata | Meter count, heap usage, GC pause times |
| **Scrape and network transfer** | Every series adds samples and bytes per scrape | `/actuator/prometheus` payload size, scrape duration, network |
| **Ingestion/backend** | Backend must ingest and process extra samples | Ingest rate, active series, rejected samples |
| **Storage/retention** | More series and samples require storage capacity | Storage growth, retention cost |
| **Indexing and queries** | Filters/group-by clauses scan more labels and combinations | Query latency, query CPU, query memory |
| **Remote write** | Metrics forwarded to external backends also scale with samples | Queue backlog, remote write bandwidth |
| **Dashboard operations** | New labels need matching queries, panels, and alerts | Understandability, query stability, alert noise |
| **Data governance** | IDs/sensitive data can accidentally enter labels | Schema reviews, PII audits, access policies |

Do not estimate only backend storage costs while ignoring **Java process memory**. If every `orderId` creates a new `Counter`, meter count inside the application's own Micrometer registry grows over uptime, putting pressure on heap and metric export.

Conversely, simply increasing the **scrape interval** does not eliminate cardinality risk: it reduces samples over time, yet **does not reduce the number of series existing in the registry/backend**. Increasing scrape intervals also loses time granularity in dashboards. Always fix the tag schema first rather than using scrape intervals to shed load.

## 6. Asking the Analytical Question Before Adding a Tag

A business tag should be approved based on **a real question users need answered**, such as:

> "Within 30 minutes after deploying the new app release, did the `OrderPlaced` publication rate from the `MOBILE` channel drop unusually compared to `WEB`?"

To answer that, a three-value `sales.channel` tag can be very valuable. However, if the question is "was order 8e12… processed successfully?", adding `orderId` to a metric counter is the wrong tool. That case requires querying order records, logs/traces by correlation ID, and event processing state.

Pre-code evaluation template:

| Criterion | Review Question | Example Answer for `sales.channel` |
| --- | --- | --- |
| **Purpose** | What decision or alert does this tag drive? | Analyze event publication ratios by channel |
| **Value source** | Where does it come from and is it normalized? | `SalesChannel` enum inside the event payload |
| **Value bounds** | Is the value set finite and controlled? | `WEB`, `MOBILE`, `PARTNER` |
| **Multiplication with existing labels** | How much could series count grow? | Roughly 3× for affected series |
| **Sensitive data** | Does it contain personal identifiers or secrets? | No |
| **Stability** | If enums or product names change, will queries break? | Requires review when renaming or adding channels |
| **Alternative** | Can existing business data answer this? | Yes, though metrics reveal trends quickly |
| **Budget** | Does it exceed active series / ingest limits? | Measure empirically in staging |

There is no single cardinality threshold "safe for every application." A 2,000-series cap for event metrics might be an illustrative budget for Team A, while Team B runs at a different scale. What matters is **defining your own system's budget, measuring a baseline, and verifying the impact after changes**.

## 7. Customizing Tags via `ModulithEventMetricsCustomizer`

Suppose the domain event needs order-channel categorization. Define `SalesChannel.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public enum SalesChannel {
    WEB, MOBILE, PARTNER
}
```

And `OrderPlaced.java` in the same package:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, SalesChannel channel) { }
```

The two `public` types live in two separate Java files inside the `orders` module's public package so other modules can reference the event contract when needed.

Spring Modulith provides `ModulithEventMetricsCustomizer` for customizing counters per event type (exact API must match your running version):

```java
package com.example.shop.config;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
class EventMetricCustomization {

    @Bean
    ModulithEventMetricsCustomizer eventMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tag(
                "sales.channel", event.channel().name()
            )
        );
    }
}
```

Meaning of the snippet:

1. The rule targets **`OrderPlaced`**, rather than every event type in the application.
2. `sales.channel` comes from a normalized enum, keeping the value set small and predictable.
3. Customizing via `Counter.Builder` introduces **a new metric dimension**; cardinality cost should be evaluated beforehand.
4. Customizing an individual counter does not automatically attach the tag to every other `module.events.published` metric or every trace span.

This code uses the API signature from Spring Modulith lines supporting `ModulithEventMetricsCustomizer`; artifact packaging has evolved across releases. When using a release with `spring-modulith-observability-api`, place the API artifact on the **compile classpath** and the matching observability runtime module on runtime so counters are created. The project should manage Spring Modulith versions through a BOM/configuration compatible with Spring Boot.

### 7.1. Why Not Add `orderId`?

The following example is an **anti-pattern**, shown only to recognize a design flaw:

```java
// Do not use this in production metrics.
metrics.customize(OrderPlaced.class,
    (event, builder) -> builder.tag("order.id", event.orderId().toString())
);
```

Each order has a nearly unique UUID; meter/series counts can scale with order volume. That value can also expose customer behavior when joined with other datasets. Keep `orderId` in the business flow and properly access-controlled log/trace correlation—never turn it into a counter tag.

### 7.2. When Business Data Is Missing or Invalid

A tag requires a **stable value set** and explicit normalization logic. If `channel` could be `null`, never call `event.channel().name()` directly and risk an exception during instrumentation. Normalize it to `UNKNOWN`:

```java
private static String channelTag(OrderPlaced event) {
    return event.channel() == null
        ? "UNKNOWN"
        : event.channel().name();
}
```

In practice, place the helper in an appropriate class and call `builder.tag("sales.channel", channelTag(event))`. `UNKNOWN` must also be part of the approved value set. Avoid building tags by concatenating raw user-input strings; input data can be unbounded, inconsistently cased, or contain sensitive information.

## 8. Evaluating Non-Producer Data Separately

An event being **published** is different from an event being **successfully processed by listeners**. Therefore, do not attach `listener.outcome=SUCCESS` to a publish counter and treat it as a consumer result; at the moment the producer publishes, listeners may not even have run yet.

```mermaid
flowchart LR
    O[orders publishes OrderPlaced] --> P[Published counter + sales.channel]
    O --> E[Event publication]
    E --> I[inventory listener]
    E --> N[notifications listener]
    I --> S1{success / failure}
    N --> S2{success / failure}
```

Different questions require different data sources:

| Question | Appropriate Source |
| --- | --- |
| How many times/minute is `OrderPlaced` published per channel? | Event publication counter and `sales.channel` if configured |
| How long does the `inventory` listener take to reserve stock? | Timer/observation on the listener or corresponding span |
| Which publications have not completed processing? | Event Publication Registry when appropriate persistence is integrated |
| Why did processing fail for a specific `orderId`? | Logs, traces, correlation, and business records |
| Which module owns an API and which modules may depend on it? | `ApplicationModules`, module graph, `verify()` |

Adding `sales.channel` can help correlate traffic with errors, yet **never turns a publish counter into a listener error counter**. Also, multiple listeners on the same event can create multiple separate publication records; never subtract completed listeners from publications without aligning counting units.

## 9. Calculating a Budget Before Deployment

A simple sizing template:

```text
Scope: Per-event-type event publication counter
Module-event type pairs:         12
Max instances:                   6
Existing labels:                 module ID, event type, instance
Proposed labels:                 sales.channel (3), market (4)
Upper-bound series count:        12 x 6 x 3 x 4 = 864
Scrape interval:                 30 seconds
Upper-bound samples/day:         864 x 2,880 = 2,488,320
Illustrative budget:             2,000 series for event metrics group
Example budget conclusion:       864 < 2,000; measure empirically before approval
```

These numbers assume stable event types and module mappings, a single infrastructure instance dimension, and every combination registered. In real systems, `job`, `environment`, clusters, replicas, and other metrics share the budget. Always **measure a real baseline** rather than trusting paper math alone.

For backends billed or limited by **active series**, agree on the "active" window; series that stopped emitting may still occupy index/retention space for some time. Exact storage cannot be deduced solely from series count and scrape interval, because compression and pricing models vary by platform.

### 9.1. Estimating Impact with Multiple Tag Groups

Adding a 3-value `sales.channel` tag and a 4-value `market` tag can create **at most 12 combinations** compared to having neither. When different teams own different metrics, calculate separately and sum into the service-wide budget—never blindly multiply every metric by every label. `sales.channel` only makes sense on commerce-related events; applying it unnecessarily to infrastructure events inflates data without adding analytical value.

### 9.2. Acceptable Growth Depends on Analytical Value

A tag can be worth a 3× series increase if channel-based dashboards/alerts genuinely catch incidents or guide decisions. Conversely, a 2-value tag that nobody uses adds pure maintenance overhead. Base the decision on **measurable benefit**, **budget**, **schema stability**, and **alternatives**, never on a single cardinality number alone.

## 10. Measuring Real Impact with Actuator and Prometheus

After deploying to a test environment, query management endpoints according to your app's security configuration. Dev example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus,modulith
```

When the Micrometer Prometheus registry is present, check exposition:

```bash
curl -sS http://localhost:8080/actuator/prometheus \
  | grep 'module_events_published'
```

Actual names after Micrometer-to-Prometheus conversion may differ from this example, so inspect real output instead of hardcoding. Observe series of the **per-event** counter affected by the customizer and verify `sales_channel` values normalized from the Micrometer `sales.channel` tag.

To inspect Micrometer meters and registered tags:

```bash
curl -sS http://localhost:8080/actuator/metrics | jq .
```

Example of querying the individual event meter (adjust the name based on your live list):

```bash
curl -sS \
  'http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced' \
  | jq .
```

If `sales.channel` is missing from `availableTags`, check the API version, compile/runtime dependencies, whether the customizer bean loaded, whether the event class is instrumented, and the actual meter name. `GET /actuator/modulith` exposes **module metadata**, not series counts or tag cost reports. Do not confuse the module-structure endpoint with the metrics endpoint.

### 10.1. Sample PromQL to Measure Time Series Count

Assuming the backend holds Micrometer series normalized with names starting with `module_events_published`, you can inspect:

```promql
# Current series visible to the query in that metric group
count({__name__=~"module_events_published.*"})
```

And break down by module:

```promql
count by (module_identifier) (
  {__name__=~"module_events_published.*"}
)
```

These two queries are **inspection samples** and may count both aggregate and individual counters, so they do not directly equal "the customizer's added cost." When comparing before/after, use **the exact same metric set, scrape config, instance count**, and workload. Also monitor system metrics such as head series, ingested samples, scrape duration, and query latency in your backend.

To view event rate by channel once the individual meter name and `sales_channel` label are confirmed:

```promql
sum by (sales_channel) (
  rate(module_events_published_orders_OrderPlaced_total[5m])
)
```

`module_events_published_orders_OrderPlaced_total` is **assumed for the example**. Micrometer may convert names differently in your backend; copy the exact series name from `/actuator/prometheus` before putting it into Grafana. Remember `rate` measures publications per second, **not successful listener executions**.

### 10.2. Before-and-After Measurement Checklist

| Metric | Before Change | After Change | Conclusion Needed |
| --- | --- | --- | --- |
| Active series in event metrics group | Measure under same workload | Remeasure | How many series were actually added? |
| Prometheus response payload size | Measure bytes | Remeasure | Did scrape size grow noticeably? |
| Scrape duration and scrape errors | Measure at same interval | Remeasure | Did it affect collection? |
| Application heap/GC | Measure baseline | Remeasure | Did the registry increase memory pressure? |
| Ingestion/remote write backlog | Measure baseline | Remeasure | Can the backend sustain the new load? |
| Dashboard/query latency | Run reference queries | Run same queries | Did queries slow down? |
| Distinct `sales.channel` values | Absent or baseline | Observe values | Any anomalies outside the enum? |

Run measurements after generating sufficient traffic for every expected tag combination; testing only a few `WEB` events underestimates the impact when `MOBILE` and `PARTNER` arrive in production.

## 11. Designing Dashboards So New Tags Deliver Value

A business tag is only worth keeping if it reveals shifts that aggregate metrics hide. For instance, app-wide `OrderPlaced` remains steady at 1,000 events/minute, while the split shifts from `WEB=700`, `MOBILE=250`, `PARTNER=50` to `WEB=950`, `MOBILE=0`, `PARTNER=50`. The overall counter barely moves, whereas `sales.channel` immediately exposes that the `MOBILE` channel went down.

A useful dashboard can show:

1. `OrderPlaced` publish rate by `sales.channel`, with total and per-channel lines.
2. Share of each channel over a time window, handling zero denominators safely.
3. Cross-references against HTTP traffic, event listener duration/errors, and pending publications from appropriate data sources.
4. Links from panels to traces/logs scoped by service, module, and time range; use correlation IDs when investigating a single transaction.

Avoid firing alerts merely because one channel has low volume on a holiday or off-peak hours. When versions change, new channels launch, or enums are renamed, update dashboards and alerts deliberately. Label changes do not automatically mean a channel is broken.

## 12. Choosing Logs, Traces, or Metric Tags?

| Practical Need | Recommended Choice | Why? |
| --- | --- | --- |
| Track `OrderPlaced` rates across 3 channels | Metric tag `sales.channel` | Small value set, easy to aggregate over time |
| Trace a specific order | Access-controlled logs/traces with `orderId` | Dynamic IDs do not belong in counter labels |
| Check slow or failing event consumers | Timers/observations and publication status | Publish counters do not describe listener execution |
| Reconcile daily order counts by market | Business records or data reports | Metrics can lose data on restarts or failed scrapes |
| Find which module threw an error at runtime | Spans with `module.identifier`, module graph/Actuator | Event tags only categorize publications |
| Filter across tens of thousands of tenants | Analytics datastore with proper indexing/retention | Tenant metric labels risk series explosion |

Traces are sampled so they do not guarantee capturing every event; logs can carry high retention/indexing costs; business tables require heavier queries. Therefore, replacing a metric tag with another signal **does not mean zero cost**—it means picking the tool suited to the requirement and data characteristics.

## 13. Integrating Tag Review into the Architecture Workflow

Adding a business tag should be treated as changing an **observability contract**, affecting modules, dashboards, and runtime operations:

```mermaid
flowchart TD
    A[Define analytical question] --> B[Inspect event contract and owning module]
    B --> C[Evaluate cardinality and sensitive data]
    C --> D{Within budget?}
    D -->|No| E[Use logs / traces / business queries or reduce tag dimensions]
    D -->|Yes| F[Implement EventMetricsCustomizer]
    F --> G[Run test traffic and measure real metrics]
    G --> H{Series / scrape / heap within budget?}
    H -->|No| E
    H -->|Yes| I[Review and update dashboards / alerts]
```

When working with Spring Modulith, keep module and event type names consistent with **`ApplicationModules`**, the module graph generated by `Documenter`, and Actuator metadata from the same version. For example, `orders` publishes `OrderPlaced` and `notifications` listens to it: in the graph, a listener edge may point from `notifications` to `orders` because the listener module depends on the event contract; at runtime, the event flows from producer to consumer. Never alter module labels or event type tags just to "flip arrow directions" on a dashboard.

Spring Modulith spans may carry `module.identifier`, `module.name`, `module.method`, and `module.invocation-type` at instrumented module entry points. They provide visibility when a module executes. When listeners run asynchronously, verify context propagation and correlation separately; **the `sales.channel` tag on a producer counter neither propagates trace context nor confirms listener outcomes**.

## 14. Practice Exercise: Approving or Rejecting a Business Tag

**Scenario:** `shop-app` has modules `orders`, `inventory`, and `notifications`. The team proposes adding two tags to the `OrderPlaced` counter: `sales.channel` with 3 values and `order.id` as each order's UUID. You are reviewing the instrumentation change.

### 14.1. Execution Steps

| Step | Task | Completion Criterion |
| --- | --- | --- |
| 1 | Confirm which module owns `OrderPlaced` via module graph/Actuator | Correctly identify module and event contract |
| 2 | List existing metric labels and infrastructure dimensions | Baseline series count and scrape interval recorded |
| 3 | Estimate growth with `sales.channel` = 3 | Max series calculation with explicit assumptions |
| 4 | Estimate `order.id` using real order volume | Identify per-transaction series explosion risk |
| 5 | Customize `OrderPlaced` individual counter with `sales.channel` only | Exclude UUIDs from metric labels |
| 6 | Run traffic covering all 3 channels in staging | Valid tag and values observed on the meter |
| 7 | Measure active series, scrape, heap, and query performance | Before/after comparison data collected |
| 8 | Create a publish-rate panel by channel | Answers the stated business question |
| 9 | Induce a controlled listener failure | Distinguish publish metrics from consumer state |
| 10 | Document decision in PR and observability docs | Rationale for approving/rejecting each tag recorded |

### 14.2. Illustrative Review Outcome

```text
Tag: sales.channel
  Values: WEB, MOBILE, PARTNER
  Purpose: detect shifts in OrderPlaced rate by channel
  Estimated cost: at most 3x multiplier on affected series
  Decision: CONDITIONALLY APPROVED after staging measurement within budget

Tag: order.id
  Values: nearly unique UUID per order
  Purpose: look up a specific transaction
  Estimated cost: scales with order volume, very high cardinality
  Decision: REJECTED as metric label; use correlation in logs/traces
```

### 14.3. Self-Check Questions

1. **Does a counter incrementing one million times mean there are one million time series?** No. As long as the tag combination stays unchanged, a counter can increment endlessly on a single series.
2. **At most how much does a 3-value `sales.channel` tag multiply series on the same counter group when other dimensions stay fixed?** At most roughly 3× if all combinations appear; in practice often less.
3. **Why is `order.id` dangerous even if the system only has one `orders` module?** Because distinct ID values grow with every transaction, continuously spawning new series.
4. **Is a low-cardinality tag always cheap?** No. Total combinations with existing labels, instances, retention, and backend pricing determine real impact.
5. **Can `module.events.published` be used as the count of listeners that succeeded?** No. Publication and listener completion are two separate phases.
6. **What should be measured after adding a customizer?** Meter/active series counts, scrape duration, payload size, heap/GC, ingestion, and live queries; confirm the tag sits on the right counter.
7. **Can changing the scrape interval from 30 to 60 seconds solve cardinality?** It only reduces samples over time; it does not reduce existing active series.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding transaction IDs to `Counter.Builder.tag` | Series explosion plus memory and storage pressure | Use only small-value labels; keep IDs in logs/traces |
| Multiplying only the new tag's cardinality while ignoring `instance` | Underestimating actual cost | Include existing infrastructure dimensions and check active series |
| Multiplying all modules × all event types when each event belongs to one module | Overly broad upper-bound estimate | Count actual module–event type pairs |
| Assuming the customizer tags every meter | Dashboards filter aggregate counters and miss the tag | Verify the exact individual counter the customizer modifies |
| Summing aggregate and per-event counters | Double-counting publications | Pick one representation per measurement |
| Using `event.type` instead of `module.event.type` without checking | Empty queries or wrong grouping | Inspect `availableTags` and actual metric names |
| Putting `listener.outcome` on publish metrics to count consumer errors | Misleading report on processing state | Instrument listeners or use the publication registry |
| Passing raw user-supplied strings | Uncontrolled cardinality and dirty data | Normalize to enum/buckets/`UNKNOWN` |
| Measuring only on one instance or one event type | Underestimating production impact | Test with representative traffic and replica counts |
| Renaming a tag without updating dashboards | Old queries go blank after deploy | Version and govern metric schemas as contracts |

## 16. Key Takeaway

**Adding business tags to Spring Modulith event metrics is a trade-off between analytical power and infrastructure cost.** `ModulithEventMetricsCustomizer` lets you enrich per-event-type counters with helpful labels, yet every tag combination can spawn additional time series. Good candidates are enums or bounded categories tied to clear operational questions; IDs like `orderId`, large-scale `tenantId`, emails, or dynamic error messages do not belong in metric labels.

Before approving a tag, **define the question → count value bounds → compute combinations with existing labels and instances → check against budget → measure in staging → verify dashboards post-deploy**. Clearly separate publication metrics from listener completion; use traces, logs, and the Event Publication Registry to investigate individual executions, and use the module graph with Actuator to verify module boundaries in the running application.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): event metrics, `ModulithEventMetricsCustomizer`, module spans, and Actuator.
- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners, Event Publication Registry, and event processing.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): meters, tags, and metrics measurement.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): metric labels and time series.
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): using `rate` and `increase` with counters.
