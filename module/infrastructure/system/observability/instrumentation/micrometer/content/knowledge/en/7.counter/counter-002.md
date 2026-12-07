# Incrementing by One Unit or a Meaningful Positive Amount

A Counter is a meter used to count cumulative events over time. Each time an event is recorded, the application increments the Counter by one unit or by a positive amount corresponding to the number of events. For example, one successfully created order increments the Counter by one; an import batch of 25 valid records can increment the Counter by 25 if the metric counts the number of records.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, Counter is one of the foundational meter types alongside Gauge, Timer, and Distribution Summary. When using a Counter, it is necessary to define exactly which event is counted, when it is recorded, what a single increment means, and the unit of the increment amount. These decisions help measurements accurately reflect business activity and remain reliably interpretable in monitoring systems.

## 1. Counter Semantics

A Counter represents a monotonically increasing cumulative value throughout the meter's lifecycle. An application can increment by one unit using increment() or by a positive amount using increment(amount).

Example:

~~~java
Counter requests = registry.counter("checkout.requests");

requests.increment();       // Increment by one request
requests.increment(5.0);    // Increment by five more requests
~~~

After the two statements above, the Counter's cumulative value increases by six. A Counter's value must not be decremented to represent current state. In Micrometer, the argument to increment(amount) must be positive. If no event needs to be recorded, do not call increment; do not pass 0 or a negative number to represent no change or a count decrease.

Counters are suitable for events that can be accumulated:

- Number of orders created.
- Number of successful or failed payments.
- Number of messages processed.
- Number of bytes or records processed, if each increment has a consistent unit.
- Number of times a business operation is executed.

A Counter is not suitable for representing the number of currently open connections, in-flight requests, or items currently in a queue, because those values can increase and decrease. Use a Gauge for current state and a Counter for events that have occurred.

## 2. Incrementing by One Unit When an Event Occurs

For single events, the most common usage is to call increment() exactly once at the moment the event is confirmed.

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final Counter ordersCreated;

    public OrderService(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("orders.created")
                .description("Number of orders successfully created")
                .baseUnit("orders")
                .register(registry);
    }

    public void createOrder(Order order) {
        orderRepository.save(order);
        ordersCreated.increment();
    }
}
~~~

The code snippet illustrates the idea: after saving the order successfully, the Counter increments by one. In a real application, orderRepository needs to be injected and transactions must be designed so that the recording time matches the business outcome. If saving the order can still roll back after the method returns, instrumentation must be placed at the appropriate success-confirmation boundary, such as after the transaction commits or via a confirmed business event.

Metric names should describe the event that occurred, such as orders.created or payments.completed. The description explains the specific meaning of the count. If a Counter measures orders, the base unit can be orders; if it measures messages, use messages. Do not mix multiple types of quantities into the same Counter.

You can obtain a Counter via the convenience API:

~~~java
Counter ordersCreated = registry.counter("orders.created");
~~~

Or use the builder when a description, base unit, and tags are needed:

~~~java
Counter ordersCreated = Counter.builder("orders.created")
        .description("Number of successfully created orders")
        .baseUnit("orders")
        .tag("channel", "web")
        .register(registry);
~~~

Meters should be registered once during component initialization and reused. There is no need to recreate and re-register a Counter on every request. The registry manages meters by name and tag set; reusing the same meter avoids unnecessary repeated registrations.

## 3. Incrementing by a Positive Amount for Data Batches

increment(amount) is useful when a single operation represents multiple events of the same type. For example, a batch import has 25 valid records and the metric needs to count the total number of imported records:

~~~java
int importedCount = batchResult.successfulRecords();

if (importedCount > 0) {
    importedRecords.increment(importedCount);
}
~~~

The guard condition ensures only positive amounts are passed. If the batch is empty, no records are recorded so the Counter remains unchanged.

You must decide whether the metric counts **batch processing runs** or **records in a batch**. These are two different quantities:

~~~java
// Count each time a batch is processed successfully.
processedBatches.increment();

// Count the total number of valid records in the batch.
if (successfulRecords > 0) {
    processedRecords.increment(successfulRecords);
}
~~~

If a batch consists of 25 records, the batch Counter increases by one while the record Counter increases by 25. Write metric names and descriptions to clearly reflect this unit so dashboards do not misinterpret them.

The increment amount must have a consistent meaning. Do not use the same Counter to increment by batch count at one time and by record count at another. If you need to track both, register two separate meters.

## 4. Incrementing Only at the Right Business Moment

A Counter reflects the event recorded by the instrumentation code. Therefore, where increment is called determines whether the data is meaningful.

Example of recording payment outcomes:

~~~java
public PaymentResult pay(PaymentRequest request) {
    try {
        PaymentResult result = paymentGateway.charge(request);
        paymentsSucceeded.increment();
        return result;
    } catch (PaymentException ex) {
        paymentsFailed.increment();
        throw ex;
    }
}
~~~

Here, two Counters represent two distinct outcomes. Only when the payment gateway returns successfully does the success Counter increment; when a PaymentException occurs, the failure Counter increments. In a real system, it is necessary to clearly define which errors count as business failures and how to handle timeouts when the outcome from an external system is undetermined.

Some common discrepancies:

- Incrementing a Counter before the operation completes, causing the success count to include failed operations.
- Calling increment in both the service and an event listener for the same event, causing double counting.
- Retrying an operation without distinguishing attempt count from completed business count.
- Incrementing a Counter when receiving a request, then naming the metric as if the request succeeded.

Name the metric after the event actually being measured. For example, requests.received counts received requests; payment.attempts counts payment attempts; payments.completed counts completed payments. If you want to measure both attempts and final outcomes, use separate Counters and an outcome tag with a bounded set of values.

A Counter does not automatically deduplicate events. If the same message is redelivered multiple times and the consumer reprocesses it, each increment call will be counted. For a metric to reflect unique business operations, the application needs idempotency mechanisms or must emit the event after confirming the business operation is recorded once. Do not put orderId or messageId into tags to try to deduplicate; these IDs cause high cardinality.

## 5. Categorizing Counters with Controlled Tags

A Counter can be split into time series by tags. Example of counting payment outcomes:

~~~java
Counter success = Counter.builder("payments.completed")
        .description("Completed payments")
        .tag("outcome", "success")
        .register(registry);

Counter failure = Counter.builder("payments.completed")
        .description("Completed payments")
        .tag("outcome", "failure")
        .register(registry);
~~~

Both meters share the same name but have different outcome values, allowing the backend to distinguish successful and failed payments. In real-world designs, meters can be created via a factory or helper to avoid code duplication.

Suitable tags for Counters usually have a small set of values, such as:

- outcome: success, failure.
- channel: web, mobile, partner.
- payment_method: card, bank_transfer, wallet.
- message_type: order_created, order_cancelled.

Avoid using userId, orderId, email, requestId, sessionId, or messageId as tags. Every new value can create a new time series. A Counter with an uncontrolled number of tags can rapidly increase memory, storage, and query costs.

If you want to distinguish by service, environment, and deployment region, use common tags provided by application configuration. Keep tag keys and value sets consistent across instances so data can be aggregated properly.

## 6. Counters and Interpretation Over Time

A Counter's value is the cumulative total over the meter's lifecycle. When an application restarts, the Counter in the new process usually starts over from 0. Therefore, you should not look at the raw value of a single instance and conclude that it is the permanent total number of events for the entire system.

In Prometheus, a Counter is usually exported with a metric name having the _total suffix according to the registry's naming convention. For example, the meter orders.created may appear as orders_created_total. Verify the actual name on the endpoint instead of manually adding the suffix to the meter name.

To calculate the event rate, use rate() over a time window:

~~~promql
sum(rate(orders_created_total[5m]))
~~~

The query above sums the per-second order creation rate across time series over the last five minutes. You can group by tags to compare services or environments:

~~~promql
sum by (service, environment) (
  rate(orders_created_total[5m])
)
~~~

To estimate the total increase in events over a time interval, use increase():

~~~promql
sum(increase(orders_created_total[1h]))
~~~

rate() and increase() handle Counter resets on process restarts better than manually taking the difference of two raw values. The query window needs enough scrape samples to produce stable results. For operational dashboards, choose a window appropriate for the scrape interval and traffic volatility.

A Counter is a cumulative count, whereas rate is an event rate over a time interval. Dashboards should clearly state the unit: orders per second, messages per minute, or total payments in one hour. Avoid labeling a rate query as "current request count" because those are two different concepts.

## 7. Distinguishing Counter from Gauge

| Criterion | Counter | Gauge |
|---|---|---|
| Quantity | Cumulative events | State or value at read time |
| Direction of change | Only increases | Can increase or decrease |
| Example | Total orders created | Number of orders waiting to be processed |
| Common queries | rate(), increase() | Current value, max_over_time(), avg_over_time() as needed |
| When to use | When an event occurs | When observing the current level |

For example, each time a message is processed, increment the processedMessages Counter. To track the number of messages waiting in a queue, use a Gauge that reads the queue depth. If the queue drops from 100 to 20, the Gauge must reflect the decrease; a Counter cannot represent this state by decrementing.

## 8. Testing a Counter

You can use SimpleMeterRegistry in unit tests to verify increment counts without connecting to Prometheus or an external backend:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderCounterTest {

    @Test
    void incrementsByOneAndByPositiveAmount() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter counter = Counter.builder("orders.created")
                .baseUnit("orders")
                .register(registry);

        assertThat(counter.count()).isZero();

        counter.increment();
        assertThat(counter.count()).isEqualTo(1.0);

        counter.increment(3.0);
        assertThat(counter.count()).isEqualTo(4.0);

        registry.close();
    }
}
~~~

This test verifies that both ways of incrementing produce the expected cumulative value. You can add tests for empty batches to ensure the code does not call increment(0), and business tests to verify that only successful outcomes increment the success Counter.

In concurrent code, reuse the Counter managed by the registry rather than maintaining an unsynchronized count variable yourself. Micrometer registry implementations are designed to record meters in multithreaded environments; however, business logic must still avoid recording the same event twice.

Unit tests with SimpleMeterRegistry only test in-memory instrumentation logic. To verify the pipeline, inspect the export endpoint, scrape status, or export logs, and then query the data in the backend.

## 9. Questions to Answer When Designing a Counter

Before adding a Counter, determine:

1. **Which event is being counted?** A received request, an attempt, or a completed business operation?
2. **When is it considered to have occurred?** Upon receiving the message, upon finishing processing, or after the transaction commits?
3. **How much does a single increment represent?** One event, one batch, or the number of records in a batch?
4. **Is the increment amount always positive and in the same unit?** If there are no events, skip the increment; if the value needs to decrease, use a Gauge.
5. **Which tags are needed for categorization?** Only choose dimensions with a bounded value set and a clear query purpose.
6. **What should the dashboard display?** Cumulative total, per-second rate, or event count over a time interval?

When the event, timing, and increment unit are clearly defined, a Counter provides meaningful cumulative metrics. Micrometer helps the application record events via increment() or increment(amount); the monitoring system can use rate and increase to interpret rates or event counts over time, while controlled tags keep the data easy to query and operate.
