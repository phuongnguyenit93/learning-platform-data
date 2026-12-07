# Number of Values per Tag and Number of Meter Combinations Created

When designing metrics with Micrometer, the number of individual tags alone does not tell the full data cost. What determines how many meters are created for a metric name is **the number of distinct tag combinations that actually occur**. If a metric has multiple classification dimensions, the maximum number of combinations grows as the product of each dimension's value count.

For example, a metric with 4 `method` values, 5 `route` values, and 3 `status` values can create up to 4 × 5 × 3 = 60 meter identities. Adding a tag with 1,000 values raises the theoretical limit to 60,000. Therefore, tag design must consider both the cardinality of each individual tag and the combinatorial product of all tags on the same metric.

In the OBSERVABILITY_INSTRUMENTATION_MICROMETER module, this section helps you estimate meter and time series counts before implementing instrumentation, select useful classification dimensions, bound value sets, and test cardinality in Java/Spring Boot applications.

## 1. What is the cardinality of a tag?

The cardinality of a tag is the number of distinct values that the tag can take within the scope under consideration. For example, if the `method` tag has values `GET`, `POST`, `PUT`, `DELETE`, its cardinality is 4.

| Tag | Allowed values | Cardinality |
| --- | --- | ---: |
| `method` | GET, POST, PUT, DELETE | 4 |
| `status_class` | 2xx, 3xx, 4xx, 5xx | 4 |
| `result` | success, rejected, error | 3 |
| `channel` | web, mobile, partner, other | 4 |

Cardinality counts distinct values, not how many times the metric is recorded. One million requests all having `method=GET` still contribute only one value to the `method` tag in that dataset.

Cardinality must be calculated after value normalization. If the application receives `WEB`, `web`, `Web` without normalizing them, the system may treat them as three distinct values. If all variants are mapped to `web`, they remain a single value.

## 2. From individual tag cardinality to combination count

Suppose a meter is named `shop.orders.created` and has two tags:

```text
channel = web | mobile | partner
result  = success | rejected | error
```

The `channel` tag has 3 values and the `result` tag has 3 values. If all combinations can occur, the maximum number of meter identities is:

\[
N_{max} = 3 \times 3 = 9
\]

The possible combinations are:

| `channel` | `result` | Identity |
| --- | --- | --- |
| web | success | 1 |
| web | rejected | 2 |
| web | error | 3 |
| mobile | success | 4 |
| mobile | rejected | 5 |
| mobile | error | 6 |
| partner | success | 7 |
| partner | rejected | 8 |
| partner | error | 9 |

Each distinct combination of metric name and tag set corresponds to one identity in `MeterRegistry`. Two registrations with the same name and same tags share the same meter in that registry; changing one tag value creates a different identity.

### 2.1. General formula

For a metric with `k` tags, let `C_i` be the number of allowed values for the `i`-th tag. The maximum number of combinations is:

\[
N_{max} = \prod_{i=1}^{k} C_i = C_1 \times C_2 \times \cdots \times C_k
\]

For example, an HTTP metric with:

| Tag | Assumed cardinality |
| --- | ---: |
| `method` | 4 |
| `route` | 8 |
| `status_class` | 4 |
| `outcome` | 3 |
| **Max combinations** | **4 × 8 × 4 × 3 = 384** |

If `region` with 6 values is added, the new limit is 384 × 6 = 2,304 combinations. A single new classification dimension can multiply the meter count exponentially when multiple dimensions are combined.

### 2.2. Actual combinations may be lower than the limit

The product above is the upper bound when every combination can occur. In a real application, some combinations may be invalid or never happen. For example, one route only supports `GET` while another only supports `POST`; in that case, not every `(route, method)` pair will occur.

Let `N_observed` be the number of combinations actually registered or observed:

\[
0 \leq N_{observed} \leq N_{max}
\]

Do not rely on correlations between tags to set an overly tight budget. Later, business flows may change and introduce combinations that did not previously exist. Use the product of cardinalities as a conservative estimate when designing limits.

### 2.3. Optional tags also create an extra state

If a tag is sometimes absent, count the "tag absent" state as an additional state when estimating. For example, if `region` has 5 values and may be missing at some call sites, it can produce up to 6 states for that dimension: 5 values plus the absent-tag state.

However, for a given metric, keep the key set consistent across call sites. To represent an unknown value, consider a bounded fallback value such as `unknown` and use it consistently. A missing tag, a tag with value `unknown`, and a tag with an empty value can create different identities.

## 3. Distinguishing meter count from backend time series count

The number of tag combinations helps estimate the number of meter identities in a registry. The number of time series stored by the backend can be larger because it also depends on how the registry exports meters and how the monitoring system is configured.

Several factors must be accounted for separately:

- **Multiple metric names:** if a service has multiple metric names, sum the combination counts across each metric name to estimate total meters.
- **Multiple instances:** each scraped instance typically carries target labels such as `instance` or `pod`. The same tag combination across 10 instances can become 10 separate time series in the backend.
- **Histograms:** a timer or distribution summary exporting a histogram can create multiple bucket series along with `_count` and `_sum` series for each tag combination. The exact series count depends on bucket and registry configuration.
- **Percentiles:** some percentile configurations export additional series per percentile. This is extra cost beyond the meter identity count.
- **Common tags:** tags attached at the registry level or added by the scraping infrastructure also split time series in the backend.

For example, if a metric has 384 tag combinations and is scraped from 12 instances, the instance label alone can create up to 384 × 12 = 4,608 base series in the backend. If the metric is a histogram, the actual series count increases further with buckets and accompanying summary series.

Therefore, do not equate `registry.getMeters().size()` with the final time series count in Prometheus or another backend. One measurement in Micrometer can be represented as multiple series when exported.

## 4. Cardinality calculation example in an HTTP API

Suppose an order service measures `http.server.requests` with normalized tags:

| Tag | Value set | Cardinality |
| --- | --- | ---: |
| `method` | GET, POST, PUT, DELETE | 4 |
| `route` | `/orders`, `/orders/{id}`, `/payments`, `/payments/{id}`, `/health`, `other` | 6 |
| `status_class` | 2xx, 3xx, 4xx, 5xx | 4 |
| `outcome` | SUCCESS, CLIENT_ERROR, SERVER_ERROR | 3 |
| **Max combinations** | **4 × 6 × 4 × 3** | **288** |

With 20 instances, the backend could have up to 288 × 20 = 5,760 base series combinations for this metric, before accounting for histograms or other labels.

Suppose the development team adds an `exception` tag with 12 exception types. The upper bound increases to 288 × 12 = 3,456 combinations per instance. If the exception message were used directly instead of a class name or fixed error group, cardinality could effectively become unbounded.

Before adding a tag, ask yourself:

1. Which operational analysis or action does this tag enable?
2. Can all valid values be enumerated completely?
3. What is the maximum number of values in production?
4. Does the tag correlate or overlap in meaning with an existing dimension?
5. Does the product after adding the tag stay within the service's budget?

If the value set cannot be bounded or there is no operational question needing that dimension, do not add the tag.

## 5. Choosing appropriate cardinality for each tag type

Not every tag needs the same limit. Choose value sets based on business semantics and how the data is used.

| Tag group | Examples | Recommended design |
| --- | --- | --- |
| HTTP method | GET, POST, PUT, DELETE | Fixed list of methods; do not accept arbitrary strings. |
| HTTP status | 200, 201, 400, 404, 500 | Group by status class if per-code analysis is not needed. |
| Route | `/orders/{id}` | Route template or registered route name; do not use actual URLs with IDs. |
| Business outcome | success, rejected, error | Enum or application-controlled value list. |
| Sales channel | web, mobile, partner | Explicit configured list and `other` fallback value. |
| Deployment region | ap-southeast, eu-west | Managed list of deployment regions. |
| User/order | user ID, order ID | Do not use as a tag; use logs or traces to investigate individual entities. |
| Free-form content | email, query, exception message | Do not use as a tag. Normalize into finite error groups or event types. |

### 5.1. Grouping values that have too many variants

If status codes have many values but dashboards only need to distinguish success from errors, group them by class:

```java
private String statusClass(int status) {
    if (status >= 200 && status < 300) return "2xx";
    if (status >= 300 && status < 400) return "3xx";
    if (status >= 400 && status < 500) return "4xx";
    if (status >= 500 && status < 600) return "5xx";
    return "other";
}
```

Grouping reduces dozens of status codes down to a handful of meaningful classes. If specific codes need analysis, you can keep a status code tag with a defined finite value set; choose based on the question to answer.

### 5.2. Normalizing input values

For a sales channel tag, normalize free-form input into the allowed value set:

```java
import java.util.Locale;

private String normalizeChannel(String rawChannel) {
    if (rawChannel == null) {
        return "other";
    }

    return switch (rawChannel.trim().toLowerCase(Locale.ROOT)) {
        case "web" -> "web";
        case "mobile" -> "mobile";
        case "partner" -> "partner";
        default -> "other";
    };
}
```

When recording:

```java
registry.counter(
        "shop.orders.created",
        "channel", normalizeChannel(channel)
).increment();
```

Any input outside the list is collapsed into `other`, so the `channel` tag has at most four values. Normalization must be shared everywhere the same metric is registered to avoid one call site producing `WEB` while another produces `web`.

## 6. Calculating a cardinality budget before implementation

A practical approach is to build a table for each key metric before writing instrumentation:

| Metric name | Tag | Expected cardinality | Notes |
| --- | --- | ---: | --- |
| `shop.orders.created` | channel | 4 | web, mobile, partner, other |
| `shop.orders.created` | result | 3 | success, rejected, error |
| `shop.orders.processing` | channel | 4 | Reuse the same channel convention |
| `shop.orders.processing` | result | 3 | Only include if the timer genuinely splits by outcome |

For `shop.orders.created`, the combination limit is 4 × 3 = 12. For `shop.orders.processing`, if using those two dimensions, it is also at most 12. Two metric names create at most 24 meter identities in one registry, assuming all combinations occur.

You can set budgets at multiple levels:

- **Per tag:** limit individual value counts, e.g., `channel` max 4.
- **Per metric:** limit the product of tag combinations, e.g., one metric does not exceed 100 combinations.
- **Per service:** sum the budgets of all metrics, while also accounting for auto-configured library metrics.
- **Backend-wide:** additionally factor in instance count, environments, histogram buckets, and labels added by the scraping system.

Budgets should be grounded in the monitoring system's storage and query capacity, expected instance count, scrape interval, and data retention period. Do not simply set a limit on one tag and ignore the product of all remaining tags.

## 7. Protecting the registry with MeterFilter

Normalizing where tags are created is the primary measure. You can add a `MeterFilter` to cap the number of tag values accepted for meters matching a prefix.

Example configuration capping the `channel` tag of metrics starting with `shop.orders` to at most 4 values:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {
    @Bean
    MeterFilter limitOrderChannelValues() {
        return MeterFilter.maximumAllowableTags(
                "shop.orders",
                "channel",
                4,
                MeterFilter.deny()
        );
    }
}
```

In Spring Boot configurations that support `MeterFilter` beans, this filter is applied to the auto-configured registry. Verify the project's Micrometer/Spring Boot version and how the registry is constructed before applying.

`maximumAllowableTags` limits the number of distinct values for a tag across meters matching the prefix. Once the threshold is exceeded, the filter denies registration of new meters matching the overflow condition. This is a guardrail to curb uncontrolled growth; it does not automatically map unknown values to `other`, nor does it guarantee the total combinations across all tags stay under a specific budget.

For instance, `channel` has at most 4 values, but if the metric also has `route` with 100 values and `result` with 5 values, combinations can still reach 4 × 100 × 5 = 2,000. Combine filters with value-set design and pre-implementation budget calculations.

## 8. Testing combination counts in SimpleMeterRegistry

`SimpleMeterRegistry` lets you verify how many meters are created in a test without needing a backend. The following example registers three distinct combinations for the same metric:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class TagCardinalityTest {
    @Test
    void createsOneMeterForEachDistinctTagCombination() {
        try (var registry = new SimpleMeterRegistry()) {
            registry.counter("shop.orders.created",
                    "channel", "web", "result", "success");
            registry.counter("shop.orders.created",
                    "channel", "web", "result", "error");
            registry.counter("shop.orders.created",
                    "channel", "mobile", "result", "success");

            assertThat(registry.getMeters()).hasSize(3);
        }
    }
}
```

This test verifies that each distinct tag combination creates one meter. Calling `counter()` again with the same name and same tags reuses the existing meter and does not increase the meter count.

You can test the tag-limit filter in a separate test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterTagLimitTest {
    @Test
    void deniesNewChannelValuesAfterLimit() {
        try (var registry = new SimpleMeterRegistry()) {
            registry.config().meterFilter(
                    MeterFilter.maximumAllowableTags(
                            "shop.orders", "channel", 2, MeterFilter.deny()));

            registry.counter("shop.orders.created", "channel", "web");
            registry.counter("shop.orders.created", "channel", "mobile");
            registry.counter("shop.orders.created", "channel", "partner");

            assertThat(registry.getMeters()).hasSize(2);
        }
    }
}
```

Filter tests help catch unexpected changes in value sets. Check filter behavior against the exact Micrometer version your application uses, especially if the registry has customizers or other filters applied concurrently.

Beyond meter counts, directly inspect the created tag sets:

- Are values normalized properly?
- Do `null`, empty strings, or casing variants appear?
- Are ID tags or free-form data being added?
- When adding a new dimension, does the cardinality product exceed the budget?

## 9. Monitoring cardinality after deployment

Pre-deployment estimation avoids high-risk designs, but you must continue observing in production. Value sets can change due to configuration, new routes, partner integrations, or application versions.

Monitor:

1. Registered meter count by metric name.
2. Distinct value count of each critical tag.
3. Actual tag combinations compared to the expected budget.
4. Backend time series count by service, job, and instance.
5. Unusual spikes in series count after a release or configuration change.

When cardinality spikes suddenly, identify which metric name and tag contribute the most combinations. Check whether new values are route templates, exception classes, tenant codes, or free-form data accidentally attached to tags. Then normalize or remove unnecessary dimensions, and review queries and dashboards that depend on that tag.

Do not observe only total time series count. The total can grow because instance count increased, histograms changed, or new metrics were added. Distinguish whether the growth comes from target count, metric names, tag combinations, or histogram-generated series.

## 10. Common mistakes

- **Adding cardinalities instead of multiplying:** with multiple independent tags, maximum combinations equal the product of each tag's value count.
- **Limiting only individual tags:** each dimension may be small, yet the product of many dimensions can still be huge.
- **Using IDs as tags:** every new entity creates a new value, causing cardinality to grow with business data.
- **Relying on current combinations:** combinations that do not occur today may appear after a release or flow change.
- **Not normalizing values:** `web`, `WEB`, and `Web` are counted as separate values.
- **Using full URLs as route:** path variables and query strings make value counts grow per request.
- **Forgetting instance counts:** one combination across many targets creates many time series in the backend.
- **Equating meters with time series:** a histogram timer can export many series for a single meter identity.
- **Relying solely on MeterFilter:** filters cap new values but do not replace low-cardinality tag design and do not automatically group data.

## 11. Checklist before adding a tag

- [ ] Identify the operational question the new tag helps answer.
- [ ] Enumerate the valid value set and maximum cardinality of the tag.
- [ ] Normalize inputs into a finite value set.
- [ ] Calculate the cardinality product across all tags on the metric.
- [ ] Factor in metric name count, instance count, and histogram cost when estimating backend series.
- [ ] Avoid IDs, trace IDs, dynamic URLs, exception messages, and free-form data.
- [ ] Set a cardinality budget per metric and per service.
- [ ] Add tests for meter counts and tag values in `SimpleMeterRegistry`.
- [ ] Consider `MeterFilter` as an additional guardrail.
- [ ] Monitor time series counts after deployment and after every release.

By calculating per-tag cardinality and the combination product, you can predict the cost of an instrumentation design before shipping to production. Each tag should represent a useful analytical dimension, have a well-defined value set, and fit within a combination budget that the monitoring system can operate reliably.