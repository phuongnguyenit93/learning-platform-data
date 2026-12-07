# Choosing Names, Units, and Tags for a Counter

A Counter is a meter used to count how many times an event occurs or the total amount of a monotonically increasing quantity. A good counter must have clear semantics: a reader looking at its name, description, unit, and tags can understand exactly what is being accumulated, when the accumulation happens, and along which dimensions it can be analyzed.

Counter design does not start by coming up with a plausible-sounding name. First, identify the event being counted, the point where the event is recorded, the operational questions to answer, and the grouping dimensions with controlled value sets. Only then should you choose the meter name, unit, and tags so data remains consistent across application code, backends, and dashboards.

## 1. Defining Exactly What the Counter Counts

A Counter in Micrometer represents a monotonically increasing cumulative value. Each call to increment increases the value by one; it can increase by a positive amount if each recording represents multiple units.

Suitable examples:

- Number of orders successfully created.
- Number of payment attempts.
- Number of rejected requests.
- Total number of bytes sent.
- Number of messages processed.

A Counter is appropriate when the question is "how many times has it occurred?" or "what is the total accumulated amount?". It is not suitable for representing current state that can increase and decrease, such as in-flight requests, open connections, or queue length. Those values usually require a Gauge.

### Choosing the Right Increment Point

A metric name is only meaningful if the increment timing is defined consistently:

| Event to count | Appropriate increment point | What to distinguish |
| --- | --- | --- |
| Order created | After the order creation operation is confirmed successful | Do not increment merely because the request reached the controller if the transaction can still roll back. |
| Payment attempt | When a call to the payment gateway is actually dispatched | A retry is a new attempt and can be counted separately. |
| Payment completed | When the system confirms the payment succeeded | Do not equate with the number of payment attempts. |
| Request rejected | At the decision point where the request is rejected | Agree on whether this includes authentication errors, rate limits, and business validation errors. |
| Message processed | When processing reaches the state defined as complete | Distinguish between message received, processing started, and processing succeeded. |

One request can produce multiple distinct events. For example, a customer pays once, but the system calls the payment gateway three times due to timeouts. If the metric is payment attempts, the count should increase by three; if the metric is payments completed, increment only when the payment completes according to the business definition. Do not use a single generic metric name that blurs these two concepts together.

Counters are typically stored in process memory and can restart when the application restarts. Backends like Prometheus handle counter resets when calculating rate or increase. Therefore, do not use raw Counter values as permanent business cumulative totals; authoritative transaction data must still reside in the business storage system.

## 2. Naming Counters After Events and Quantities

A meter name should describe the quantity or event being counted, remain stable over time, and not contain tag values. With Micrometer, use lowercase names with segments separated by dots. The registry translates names to the target backend's convention.

Examples:

| Micrometer Name | Meaning |
| --- | --- |
| orders.created | Number of orders successfully created. |
| payments.attempted | Number of payment attempts. |
| payments.completed | Number of completed payments. |
| messages.processed | Number of messages processed according to the agreed definition. |
| http.server.rejected | Number of rejected requests. |
| bytes.transmitted | Total number of bytes transmitted. |

The name should answer "what is being counted?" without opening the source code. The description adds specific conditions to prevent differing interpretations.

### Naming Patterns to Avoid

| Unclear or misleading name | Issue | Clearer alternative |
| --- | --- | --- |
| counter1 | Does not express the event. | orders.created |
| total | Does not indicate the total of which quantity. | payments.completed |
| order_counter | Emphasizes implementation rather than meaning. | orders.created |
| orders.created.web | Embeds a grouping value into the name, proliferating metric names. | orders.created with tag channel=web |
| orders.success and orders.failure | Can create two metrics for the same outcome concept. | orders.processed with tag outcome=success/failure, if both outcomes need to be compared together. |
| requests.per.second | Rate is a calculation from a counter over time, not a counted cumulative value. | http.server.requests and query rate() in Prometheus. |

Do not include environment names, pod names, user IDs, or order IDs in meter names. Dimensions needed for analysis should be represented as tags with a controlled value domain.

## 3. Choosing the Appropriate Unit

The unit answers the question "what does each increment represent?". For event-counting Counters, the natural unit is typically the entity or event being counted, such as orders, requests, messages, or attempts. For quantity-accumulating Counters, the unit might be bytes or records.

Micrometer allows declaring a base unit when creating a meter. The base unit helps describe the quantity the meter records; it is semantic metadata, not a rate over time.

Examples:

~~~java
Counter.builder("orders.created")
        .description("Number of orders successfully created")
        .baseUnit("orders")
        .register(registry);
~~~

~~~java
Counter.builder("bytes.transmitted")
        .description("Total number of bytes transmitted")
        .baseUnit("bytes")
        .register(registry);
~~~

For event counters, declaring a base unit can help readers understand the quantity being counted; if project conventions omit units for occurrence counts, describe it clearly in the description. Do not attach time units such as seconds or requests_per_second to a Counter that only counts events. Event rates are computed by dividing the change in the counter by time.

### Units and Rate Calculations

Suppose the Counter orders.created counts the number of orders. Its cumulative value is the number of orders created since the process started. When using Prometheus:

- rate(orders_created_total[5m]) represents the rate of orders per second over a five-minute window.
- increase(orders_created_total[1h]) estimates the number of orders created in one hour.

The rate has the unit "orders per second" even though the Counter's base unit is orders. There is no need to create another Counter named orders.per.second to store the rate. Nor should you change the Counter's base unit to orders/second, because that would misdescribe the recorded data.

For bytes, if each call to increment(bytesSent) adds the bytes just sent, the Counter bytes.transmitted represents total bytes. Bytes per second can be calculated from rate in the backend. If you need the size distribution of individual payloads or transmissions, DistributionSummary is usually more suitable because it preserves distribution information, not just the total amount.

## 4. Choosing Tags Based on Analytical Questions

Tags create filtering and grouping dimensions for a Counter. Only add a tag when there is a specific operational or business question to answer.

Example for orders.created:

| Tag | Sample values | Question it can answer |
| --- | --- | --- |
| channel | web, mobile, partner | Which channel generates the orders? |
| region | ap-southeast-1, ap-northeast-1 | How does order volume vary by deployment region? |
| outcome | success, failure | How are processing outcomes distributed? |

Do not add all of these tags if dashboards do not use them. Each additional tag increases the number of series combinations. Choose the smallest set of dimensions that still answers the questions.

### Prefer Bounded Value Domains

Suitable tags usually come from enums, managed configuration catalogs, or route templates:

- channel: web, mobile, partner.
- outcome: success, failure, rejected.
- payment_method: card, bank_transfer, wallet.
- method: GET, POST, PUT, DELETE.
- status: normalized status code groups.

Avoid high-variance values such as user_id, order_id, request_id, session_id, email, token, exception message, or full URLs containing UUIDs. These values can create a new series for nearly every request or entity, sharply increasing cardinality and potentially exposing sensitive data.

If you need to look up a specific transaction or request, use logs or traces with appropriate access policies. Metrics should remain aggregated groupings.

### Estimating Cardinality

Suppose a Counter has three tags:

- channel has 3 values;
- outcome has 2 values;
- region has 4 values.

The maximum number of tag combinations is:

\[
3 \times 2 \times 4 = 24
\]

This is the maximum per metric before accounting for labels added by infrastructure or the backend. If one tag has 100,000 user IDs, the combination count jumps from 24 to 2,400,000. Therefore, do not use personal identifiers as tags for a Counter.

## 5. Complete Counter Design Example

Suppose the orders team needs to know the number of successfully created orders by channel. The counted event is an order that has been accepted and saved successfully. The channel domain is constrained using an enum.

~~~java
public enum OrderChannel {
    WEB("web"),
    MOBILE("mobile"),
    PARTNER("partner");

    private final String tagValue;

    OrderChannel(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }
}
~~~

Register the Counter once per channel:

~~~java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Map<OrderChannel, Counter> createdByChannel;

    public OrderMetrics(MeterRegistry registry) {
        Map<OrderChannel, Counter> counters = new EnumMap<>(OrderChannel.class);
        for (OrderChannel channel : OrderChannel.values()) {
            Counter counter = Counter.builder("orders.created")
                    .description("Number of orders successfully created")
                    .baseUnit("orders")
                    .tag("channel", channel.tagValue())
                    .register(registry);
            counters.put(channel, counter);
        }
        this.createdByChannel = Collections.unmodifiableMap(counters);
    }

    public void recordCreated(OrderChannel channel) {
        createdByChannel.get(channel).increment();
    }
}
~~~

Application code simply calls recordCreated after an order is created successfully according to the business definition. The Counters are already registered when the bean initializes; each recording only looks up the corresponding meter and increments it. The number of series produced by the channel tag is bounded to the three enum values.

If an operation creates multiple orders at once and each order counts as an event, you can increment by a positive amount:

~~~java
counter.increment(numberOfOrders);
~~~

Only do this when numberOfOrders is the number of orders actually created successfully. Do not pass negative values to decrement the Counter. If you need to update a current count that can rise and fall, use a Gauge.

## 6. Distinguishing Attempts, Successes, and Failures

A Counter name must accurately express the event being counted. For a workflow with multiple states, you can choose one of two design approaches:

**Approach 1: one shared metric with an outcome tag**

~~~java
Counter.builder("payments.processed")
        .description("Number of payment processing outcomes")
        .tag("outcome", "success")
        .register(registry);
~~~

Register meters for the allowed outcome values, such as success, failure, and rejected. This approach is convenient when you need to compare outcomes within the same metric group.

**Approach 2: separate metrics for events with different semantics**

- payments.attempted: each time a payment request is sent to the payment gateway.
- payments.completed: each time the system confirms a payment is complete.
- payments.failed: each time processing ends with an error according to the business definition.

There is no single approach that fits every system. Choose the one that makes queries and dashboards easy to understand. If two metrics represent events that differ in timing and semantics, separate names can be clearer. If they are mutually exclusive outcomes of the same operation and need comparison, an outcome tag may be appropriate.

In particular, do not use success/failure to lump together technical errors, business errors, and timeouts if operations teams need to distinguish them. You can use an error_type tag with a small standardized list, but only when that dimension answers a clear analytical question and cardinality is controlled.

## 7. Verifying Names and Tags in Prometheus

Micrometer uses meter names independent of individual backend naming conventions. When exported to Prometheus, names are usually converted from dot-separated to underscore-separated, and Counters follow the _total suffix convention. For example, orders.created may be exported as orders_created_total.

Always check the application's actual exposition endpoint because normalization can depend on the registry version and configuration.

PromQL example:

~~~promql
sum by (channel) (
  rate(orders_created_total[5m])
)
~~~

This query calculates the per-second order creation rate over a five-minute window and groups by channel.

To view the number of orders created in one hour:

~~~promql
sum by (channel) (
  increase(orders_created_total[1h])
)
~~~

rate and increase are designed for counters and handle counter resets better than manually subtracting two samples. Avoid manual subtraction between two values when processes can restart.

## 8. Testing a Counter

You can use SimpleMeterRegistry to verify Counter semantics without connecting to Prometheus:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderMetricsTest {

    @Test
    void counterCountsCreatedOrdersForTheSelectedChannel() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter counter = Counter.builder("orders.created")
                .description("Number of orders successfully created")
                .baseUnit("orders")
                .tag("channel", "web")
                .register(registry);

        counter.increment();
        counter.increment(2.0);

        assertThat(registry.get("orders.created")
                .tag("channel", "web")
                .counter()
                .count()).isEqualTo(3.0);
    }
}
~~~

In addition to checking the count, verify:

1. The meter name and description accurately convey the event.
2. Tags only accept values from the allowed catalog.
3. An event increments the counter exactly once at the chosen recording point.
4. Retries are counted correctly according to the definition of attempts or completed operations.
5. Meters do not create new tags from IDs, URLs, or free-form input data.
6. Counters are not used to represent state that can decrease.

Unit tests verify instrumentation code behavior. Integration tests can verify that the actual registry exports the exact metric names and labels that Prometheus will scrape.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Metric name does not describe the event | Readers do not know what the metric is counting. | Use stable names like orders.created or payments.attempted. |
| Incrementing the counter before the transaction succeeds | Counts are higher than actual business events. | Increment at the point the event is confirmed per its definition. |
| Merging attempts and successes into one Counter | Cannot distinguish retries from final outcomes. | Create separate metrics or use an outcome tag with clear semantics. |
| Setting the unit to per-second | Confuses a cumulative quantity with a rate. | Counters store totals; use rate() to compute speed. |
| Using IDs as tags | Cardinality grows with the number of entities. | Use bounded value groups; look up details via logs/traces. |
| Putting channel into the metric name | Proliferates metric names and complicates aggregation. | Keep one name and use a channel tag. |
| Using a Counter for open connections | Value cannot decrease accurately with state. | Use a Gauge or a meter suited for current state. |
| Creating meters with free-form tag values per request | Can generate an uncontrolled number of series. | Normalize via an enum and register meters for valid values. |

## 10. Pre-Release Counter Checklist

- [ ] The event or quantity being counted has a clear definition.
- [ ] The Counter increment timing matches the business definition.
- [ ] The meter name describes the event, is stable, and contains no tag values.
- [ ] The description explains the recording conditions.
- [ ] The base unit accurately describes the quantity; no rate is placed in the Counter's unit.
- [ ] Tags correspond to specific analytical questions and have a bounded value set.
- [ ] No IDs, personal data, tokens, or free-form strings appear in tags.
- [ ] Cardinality is estimated based on dimensions and target count.
- [ ] Dashboards use rate or increase when analyzing over time.
- [ ] Tests verify that the Counter increments the right number of times with the right tags.

A Counter is useful when its name, unit, and tags together describe a clear measurement contract. The name states which event is counted, the unit states the accumulated quantity, and the tags provide bounded, intentional dimensions for analysis.
