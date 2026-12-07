# Choosing Tags by Analytical Question and Responsible Team

Tags determine how a metric can be grouped, filtered, and compared. A metric counting requests can answer many different questions depending on its tags: which route the request came from, which HTTP method was used, whether it succeeded or failed, or which service it belongs to. If tags are chosen arbitrarily, dashboards struggle to answer operational questions and the number of time series can grow rapidly.

Tag design should start from the questions that operators or product teams need to answer. Then identify the analytical dimensions actually needed, their valid value domains, data sources, and the team responsible for maintaining each dimension. This approach keeps metric semantics stable throughout the service lifecycle.

## 1. Which analytical questions do tags answer?

In Micrometer, a meter is typically identified by its name, meter type, and tag set. The same metric name with different tag combinations creates separate meters. When exported to Prometheus, each metric name and label-value combination corresponds to a time series.

For example, the **orders.completed** metric can be grouped by **channel**:

| Metric | Tag | Question it can answer |
| --- | --- | --- |
| orders.completed | channel=web | How many orders completed via web? |
| orders.completed | channel=mobile | How many orders completed via mobile app? |
| orders.completed | channel=partner | How many orders did the partner channel contribute? |

A tag is useful when it creates an actionable perspective. For instance, distinguishing `channel` helps the product team compare channels; distinguishing `outcome` helps the operations team detect errors; distinguishing `region` can help isolate incidents by deployment region.

A tag without a specific question usually only increases the number of time series and adds confusing filter options. Before adding a tag, state the question in a clear sentence, for example:

- How does the checkout failure rate vary by sales channel?
- Which API's p95 latency is increasing?
- Which queue is frequently exceeding its threshold?
- Which service or deployment region are errors concentrated in?
- Which team is responsible for handling alerts for this metric?

If no one needs to analyze or act on a data dimension, consider keeping that dimension in logs, traces, or a metadata catalog instead of turning it into a metrics tag.

## 2. Turning questions into tag dimensions

A question usually contains a measurement and a few grouping dimensions. Separate them before writing code:

| Question | Measurement | Potential tag dimensions | Design notes |
| --- | --- | --- | --- |
| How many failed requests per API? | Request count or error rate | route, method, status | Use route templates and a bounded set of statuses. |
| Which channel is checkout failing on? | Checkout count or failure rate | channel, outcome | Use an enum or managed channel catalog. |
| Which API is slow? | Request Timer | route, optionally method | Avoid raw URLs with IDs or query strings. |
| Which queue is backing up? | Queue length Gauge | queue or queue_group | Use only pre-configured queue names. |
| Which region does the incident belong to? | Error Counter or Timer | region, service | Use only stable region codes and service names. |
| Who receives the alert? | Not necessarily a measurement | Owner metadata; optionally add team if needed | Do not add a team tag just to store a contact directory if querying by team is not needed. |

It is unnecessary to put every dimension on every metric. For example, if a payment metric only needs to compare results by payment method, `channel` and `outcome` may suffice. Adding `region`, `service`, `host`, `version`, `customer`, and other dimensions simply because they are available makes the metric hard to manage.

A helpful rule of thumb is to choose the smallest set of dimensions that still answers the operational question. If a dimension is only meaningful for a specific metric, scope it to that metric rather than making it an application-wide common tag.

## 3. Choosing a bounded value domain

Safe tags for metrics typically have a small, stable, and enumerable set of values. This is an essential property for controlling cardinality.

Examples of good value domains:

- method: GET, POST, PUT, DELETE.
- outcome: success, failure, timeout.
- channel: web, mobile, partner.
- region: ap-southeast-1, ap-northeast-1, if that is the managed list of deployment regions.
- payment_method: card, bank_transfer, wallet.
- status: HTTP status code classes or standardized status codes.

Examples of high-risk values:

- user_id, customer_id, order_id, request_id, or session_id.
- Email, phone number, address, token, or search queries.
- Full URLs containing UUIDs, dynamic slugs, query strings, or resource IDs.
- Exception messages, SQL statements, or free-form error strings.
- Pod/container names or hostnames that change continuously during autoscaling, if the analytical question does not require per-instance granularity.

For HTTP routes, use a route template like **/orders/{id}** or a stable operation name instead of **/orders/829471**. For errors, use an error group or standardized error code instead of messages containing variable data.

If you need to investigate a specific request or order, logs and traces are more suitable than metrics. Metrics support aggregation and comparison at scale; logs/traces can retain detailed identifiers under appropriate retention and access control policies.

## 4. Estimating cardinality before adding a tag

Cardinality is the number of label-value combinations that form time series for a metric. If a metric has tag dimensions with varying numbers of values, the maximum number of combinations can grow according to the product of each dimension's value count.

For example, a request metric has:

- 5 HTTP methods;
- 8 status groups;
- 40 route templates;
- 3 regions.

The theoretical maximum number of combinations is:

\[
5 \times 8 \times 40 \times 3 = 4{,}800
\]

This is the upper bound based on the product of value domains; the actual number of series depends on which combinations actually occur. If you add `user_id` with 100,000 values, the upper bound can jump to hundreds of millions of combinations. Multiple metrics carrying those same dimensions will significantly increase memory, storage, scrape, and query costs.

When estimating cardinality, account for all of the following:

1. The number of valid values for each tag.
2. The number of combinations that can occur in practice.
3. The number of metrics sharing those tags.
4. The number of instances or targets being scraped.
5. Histogram buckets if the metric is a Timer or DistributionSummary exported as a histogram.

Histograms create additional series for buckets, so a Timer with a histogram can cost many more series than a simple counter. When evaluating the cardinality budget, do not just count the number of meters in code.

There is no single cardinality threshold that fits every system. Agree on a budget with the operations team based on the capacity of Prometheus or the backend in use, scrape interval, target count, retention, and query volume. When a tag can grow unboundedly over time, remove it or replace it with standardized value groups.

## 5. Assigning ownership to each tag

Tags reflect concepts of a business domain or an infrastructure layer. Without a responsible team, tag definitions easily drift arbitrarily: multiple names for the same meaning, multiple spellings for the same tag, or new values added without cardinality evaluation.

Ownership should be assigned according to the source of truth for the data dimension:

| Tag category | Primary responsible team | Responsibilities |
| --- | --- | --- |
| route, method, status | Service/API owning team | Maintain route templates, method conventions, and status grouping. |
| channel, payment_method, outcome | Business team owning the flow | Define business semantics and the catalog of valid values. |
| region, cluster, environment | Platform/SRE or infrastructure team | Standardize environment codes and deployment regions. |
| queue, consumer_group | Team owning the pipeline or background worker service | Manage queue names, consumer groups, and configuration lifecycle. |
| team or owner_team | Service catalog/observability governance team | Maintain the mapping between services and responsible teams. |

The owner is responsible for deciding semantics and value domains; the team implementing instrumentation is responsible for following the tag contract; the platform/observability team is responsible for setting cardinality rules, auditing, and providing shared guidelines.

### Does the owner always need to be a tag?

Not always. If the sole purpose is to know who maintains a service, an owner field in the service catalog or alert metadata is usually more appropriate. That way, team reorganizations do not spawn a wave of new time series.

Only add `team` as a tag when operators genuinely need to filter, group, or compare metrics by team and the list of teams is bounded. Values must come from an official catalog, not arbitrary free-form strings in configuration. Keep in mind that changing an owner can alter the label set and create new series.

## 6. Creating a tag contract before writing instrumentation

A concise tag contract should include these fields:

| Field | Meaning |
| --- | --- |
| Metric | Meter name to which the tag applies. |
| Tag key | Analytical dimension name, following consistent naming conventions. |
| Question | Reason this data dimension is needed. |
| Owner | Team that decides semantics and value domain. |
| Source | Where values come from, e.g., business enum, route template, or deployment config. |
| Allowed values | List or rule constraining values. |
| Cardinality estimate | Expected value count and impact on series count. |
| Data classification | Confirmation that it contains no personal data, secrets, or sensitive identifiers. |
| Change policy | How values are added, renamed, or deprecated. |

Example contract for a checkout metric:

| Attribute | Value |
| --- | --- |
| Metric | checkout.completed |
| Question | Which channel has an abnormal drop in completed checkouts? |
| Metric owner | Checkout team |
| Tag channel | web, mobile, partner |
| Tag channel owner | Product/Checkout team |
| Tag outcome | success, failure |
| Tag outcome owner | Checkout team |
| Estimated cardinality | 3 × 2 = 6 combinations per service/instance label set |
| Source | Enum and mapping in business code |
| Sensitive data | Contains no user ID or order ID |

This contract helps reviewers verify whether a new tag is truly necessary, who has authority to change the catalog, and what impact the change has on the metrics backend.

## 7. Standardizing tag names and values

Tags need consistent naming and representation across services. Some practical rules:

- Use short, descriptive names with consistent spelling, e.g., `payment_method` rather than one service using `payType` and another using `paymentType`.
- Pick one casing convention for values, e.g., `web`, `mobile`, `partner`; avoid mixing `WEB` and `Web`.
- Use standard codes for `region`, `environment`, or `status` instead of display names that may vary by language.
- Normalize unknown values to a finite value like `unknown` when meaningful; do not generate new values from raw input content.
- Do not put empty strings, stringified `null`, or raw error values into tags.
- Keep tag semantics stable; if the meaning changes, consider a new metric name or key and plan a migration.

Do not create generic tags just because services share a field name. For example, `type` is too vague; `payment_method`, `queue_type`, or `request_outcome` help readers clearly understand the data domain.

## 8. Example of controlled tag implementation in Micrometer

Suppose the Checkout team needs to answer: how do completed and failed checkouts vary by channel? Map the input data to an enum with a finite set of values before registering the meter.

~~~java
public enum CheckoutChannel {
    WEB("web"),
    MOBILE("mobile"),
    PARTNER("partner");

    private final String tagValue;

    CheckoutChannel(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }
}
~~~

The meter can be registered as follows:

~~~java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {

    private final Map<CheckoutChannel, Counter> completedByChannel;

    public CheckoutMetrics(MeterRegistry registry) {
        Map<CheckoutChannel, Counter> counters = new EnumMap<>(CheckoutChannel.class);
        for (CheckoutChannel channel : CheckoutChannel.values()) {
            Counter counter = Counter.builder("checkout.completed")
                    .description("Number of completed checkouts")
                    .tag("channel", channel.tagValue())
                    .register(registry);
            counters.put(channel, counter);
        }
        this.completedByChannel = Collections.unmodifiableMap(counters);
    }

    public void recordCompleted(CheckoutChannel channel) {
        completedByChannel.get(channel).increment();
    }
}
~~~

The example pre-registers one Counter for each enum value and holds them in an EnumMap. When processing a checkout, the code simply looks up the pre-created meter and increments the counter. The number of meters is bounded by the three values of `CheckoutChannel`; the name and tag do not depend on free-form request data.

If you need to distinguish outcomes, you can add `outcome` with a fixed value domain. Only add this dimension if dashboards or alerts genuinely need to analyze `success` and `failure` separately.

## 9. Enforcing limits at the registry layer

The tag contract and mapping in code are the first layer of control. You can add a `MeterFilter` as a guardrail to deny meters when a tag exceeds the allowed number of values.

Spring configuration example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> metricsFilter() {
        return registry -> registry.config().meterFilter(
                MeterFilter.maximumAllowableTags(
                        "checkout.completed",
                        "channel",
                        3,
                        MeterFilter.deny()
                )
        );
    }
}
~~~

The example uses Spring Boot Actuator's `MeterRegistryCustomizer` to install a filter on the registry. The filter above limits the number of `channel` values for meters whose names start with `checkout.completed`. Once the limit is exceeded, the final filter denies new meters.

A filter limit is a guardrail, not a substitute for tag design. If the filter denies a meter, data for that combination will not be recorded as expected; therefore, monitor logs/diagnostics and fix the source generating unexpected values. Choose thresholds based on the tag contract and verify filter behavior with the Micrometer version in use.

## 10. Reviewing tag changes as contract changes

Adding, renaming, or removing a tag changes time series and can affect dashboards, alerts, recording rules, and queries owned by other teams. Before merging an instrumentation change, reviewers should verify:

1. What specific analytical question does the new tag solve?
2. Does the tag have a finite value set and a reliable data source?
3. Which team owns the semantics and value domain?
4. What is the estimated cardinality per metric, target, and histogram?
5. Is there any risk of including personal identifiers, secrets, or free-form data?
6. Do existing dashboards, alerts, and queries need to be updated?
7. If values or semantics change, what is the migration path and when will the old tag be retired?

For shared tags like `service`, `environment`, or `region`, the platform/observability team should publish conventions and automated checks so services do not invent variants. For business tags, the domain owner team should approve the catalog and semantics.

Do not silently change tag spelling or meaning. If `channel` needs to change from web/mobile to another catalog, determine the impact on historical charts and before/after comparison queries. A new label set is generally treated by the backend as a new series; historical data from the old series is not automatically transferred to the new series.

## 11. Anti-patterns to avoid

| Anti-pattern | Problem | Alternative |
| --- | --- | --- |
| user_id or order_id as a tag | Cardinality grows roughly with the number of entities. | Use logs/traces for identifier lookups; keep only aggregated groups in metrics. |
| Full URL as a tag | Every ID or query string creates a new value. | Use a route template or operation name. |
| Exception message as a tag | Error content is free-form and may contain sensitive data. | Normalize to a finite `error_type` or `error_code`. |
| Pod name as a tag on every metric | Pods churn on rollouts/autoscaling, causing series churn. | Only use instance-level labels when the question requires per-instance diagnosis; otherwise group by service/cluster. |
| Free-form team string in config | Multiple spellings for the same team, changing with org structure. | Use a service catalog as the owner source; only emit the tag when querying requires it and use an official catalog. |
| Adding every common tag to every meter | Increases dimensionality and clutters dashboards. | Apply tags per specific question and metric. |
| Using the same `type` key for multiple meanings | Readers do not know which data domain is being represented. | Use specific keys like `payment_method`, `queue_type`. |

## 12. Practical workflow for choosing tags

A short workflow that can be applied during code review:

1. **Write the question:** state what dashboard users or on-call operators need to know.
2. **Choose the measurement:** determine whether Counter, Gauge, Timer, or DistributionSummary is appropriate.
3. **Select analytical dimensions:** keep only the tags genuinely required to answer the question.
4. **Define the value domain:** list the enum, route template, or bounded configuration catalog.
5. **Assign an owner:** identify the team owning semantics, data source, and catalog changes.
6. **Estimate cardinality:** compute the combination count and factor in targets, metrics, and histograms.
7. **Check for sensitive data:** exclude personal identifiers, secrets, and free-form strings.
8. **Implement and observe:** add the meter, inspect generated series, and monitor backend impact.
9. **Manage changes:** update dashboards, alerts, catalogs, and documentation when the tag contract changes.

Good tag design enables metrics to answer operational questions consistently while keeping time series counts within the capacity the monitoring system can serve. Every data dimension needs a clear rationale, an explicit value domain, and a team responsible for maintaining it.