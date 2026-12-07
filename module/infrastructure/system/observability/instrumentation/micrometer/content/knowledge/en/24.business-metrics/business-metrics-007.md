# Determining Outcomes After Transaction Completion and Avoiding False Success Metrics

Business metrics help observe business outcomes such as orders created, payments approved, transactions declined, or reports issued. For these numbers to be meaningful, the application must define the exact moment an outcome is considered complete. If a Counter increments before the transaction commits, dashboards can report success for a transaction that is subsequently rolled back.

The core principle is to measure the actual business event that occurred. For operations protected by a transaction, record the success outcome only after commit. Attempts, accepted requests, validation errors, technical errors, and completed outcomes need separate semantics. A metric named orders.created must reflect orders actually created, not how many times a user clicked a button or how many times a service began processing.

## 1. Clearly define a business outcome

Before creating a meter, write a definition for the event to measure. The definition should answer:

- Which business event occurred?
- What condition proves the event completed?
- At what moment can the system assert the result?
- Should a retried request count as a new outcome?
- Which intermediate states need separate measurement?

Example with an order placement workflow:

| Event | Meaning | Suggested metric |
|---|---|---|
| User sends request | One attempt to create an order | orders.create.attempts |
| System accepts for processing | Request has been received | orders.create.accepted |
| Order creation transaction commits | Order was successfully created | orders.created |
| Validation rejects | Data fails rule checks | orders.create.rejected |
| Processing fails before commit | Operation did not complete due to error | orders.create.failures |

These metrics answer different questions. Do not collapse all of them into a single Counter named orders.created, because doing so inflates success counts and makes it impossible to distinguish business rejections from technical errors.

Event definitions must match business language. For instance, "payment authorized" does not necessarily mean "payment captured", and "order accepted" does not mean "order fulfilled". Pick names that accurately reflect the state the system has confirmed.

## 2. Do not increment Counter before knowing the transaction succeeded

A common mistake is incrementing a Counter right inside a @Transactional method after calling repository.save():

~~~java
@Transactional
public Order createOrder(CreateOrder command) {
    Order order = repository.save(toOrder(command));

    // Unsafe: transaction can still roll back after this line.
    ordersCreated.increment();

    return order;
}
~~~

Repository.save() often only stages changes in the persistence context. Writing to the database and committing the transaction can happen after the method returns, inside the transaction interceptor. If a subsequent operation throws an exception or commit fails, the data rolls back while the in-process Counter has already incremented.

Example:

~~~text
1. createOrder() starts
2. repository.save() puts Order into persistence context
3. orders.created increments to 1
4. audit write operation fails
5. transaction rolls back
6. database has no new Order, Counter remains incremented
~~~

The dashboard now shows a successful order even though the database saved no such order. The metric recorded an event that never occurred.

For a Counter describing post-commit outcomes, place the increment after the commit boundary or emit a domain event processed only after commit.

## 3. Use TransactionalEventListener with AFTER_COMMIT

Spring provides @TransactionalEventListener to handle events according to transaction phases. For business outcomes valid only after commit, use TransactionPhase.AFTER_COMMIT.

The order service publishes an event inside the transaction:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    public OrderService(
            OrderRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public Order createOrder(CreateOrder command) {
        Order order = repository.save(toOrder(command));

        events.publishEvent(
            new OrderCreated(order.getSalesChannel())
        );

        return order;
    }
}
~~~

The event is published while the transaction is still running. The listener is invoked only in the AFTER_COMMIT phase:

The example assumes createOrder always creates a new order. If the service supports idempotency and may return an existing order, publish OrderCreated only in the branch that actually creates a new one; do not re-emit the event when returning a cached result for a retried request.

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderBusinessMetrics {
    private final MeterRegistry registry;

    public OrderBusinessMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCreated(OrderCreated event) {
        Counter.builder("orders.created")
            .description("Number of orders created and committed")
            .tag("channel", event.channel().metricValue())
            .register(registry)
            .increment();
    }
}
~~~

If the transaction commits, the listener runs and the Counter increments. If the transaction rolls back, the AFTER_COMMIT listener does not run, so the Counter does not increment.

By default, a transactional event listener requires an active transaction. If an event is published outside a transaction, the listener does not run while fallbackExecution remains false. Enable fallbackExecution only when the business genuinely intends to handle events not bound to a transaction; do not enable it merely "to be safe."

Example using an enum for channel so the tag has a bounded set of values:

~~~java
public enum SalesChannel {
    WEB("web"),
    MOBILE("mobile"),
    PARTNER("partner");

    private final String metricValue;

    SalesChannel(String metricValue) {
        this.metricValue = metricValue;
    }

    public String metricValue() {
        return metricValue;
    }
}

public record OrderCreated(SalesChannel channel) {}
~~~

Do not put order ID, customer ID, or URL into tags. Those values identify individual transactions and can cause very high cardinality.

## 4. Register Counter once and use stable tags

In the example above, the registry is looked up whenever the listener runs. With a small, fixed tag set, you can pre-create the Counters in the constructor to ensure a clear metric schema:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

import java.util.EnumMap;
import java.util.Map;

@Component
public class OrderBusinessMetrics {
    private final Map<SalesChannel, Counter> createdByChannel;

    public OrderBusinessMetrics(MeterRegistry registry) {
        Map<SalesChannel, Counter> counters =
            new EnumMap<>(SalesChannel.class);

        for (SalesChannel channel : SalesChannel.values()) {
            counters.put(
                channel,
                Counter.builder("orders.created")
                    .description("Number of orders created and committed")
                    .tag("channel", channel.metricValue())
                    .register(registry)
            );
        }

        this.createdByChannel = Map.copyOf(counters);
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCreated(OrderCreated event) {
        createdByChannel.get(event.channel()).increment();
    }
}
~~~

Each channel gets a registered meter identity. When an event arrives, the listener simply updates the corresponding Counter. The number of time series is bounded by the number of enum values.

If channel comes from a free-form request field, map it to an enum or an allowed group of values before publishing the event. Do not use raw request strings as tags. Normalizing at the source both limits cardinality and ensures metrics reflect the business groupings dashboards actually need.

## 5. Distinguish AFTER_COMMIT from other transaction phases

Spring's transactional event listener supports different phases. Choose the phase according to the event's meaning:

| Phase | Timing | Example usage |
|---|---|---|
| BEFORE_COMMIT | Right before transaction commit | Checks or preparation work that must complete before commit |
| AFTER_COMMIT | After successful commit | Counting outcomes successfully persisted |
| AFTER_ROLLBACK | After transaction rollback | Observing rolled-back transactions |
| AFTER_COMPLETION | After transaction ends, regardless of commit or rollback | Cleanup or handling depending on completion |

For the orders.created Counter, AFTER_COMMIT is the right choice because the metric describes committed outcomes.

If you need to measure rolled-back transactions, use a listener at AFTER_ROLLBACK and a separate metric such as orders.create.rollbacks. Do not increment orders.created in AFTER_COMPLETION because that phase also runs on rollback.

Do not use BEFORE_COMMIT to assert that data was persisted successfully. Commit can still fail after pre-commit callbacks run.

## 6. Separate attempts, accepted, completed, and failures

An asynchronous workflow often has multiple states. For example, an API accepts a report export request and returns HTTP 202:

~~~text
Request arrives
    |
    v
Increment report.export.attempts
    |
    +---- validation error ------> report.export.rejected
    |
    v
Job enqueued successfully
    |
    v
Increment report.export.accepted
    |
    v
Worker starts
    |
    v
Generate report
    |
    +---- error -----------------> report.export.failures
    |
    v
Report saved completely
    |
    v
Increment report.export.completed
~~~

HTTP 202 only states that the request was accepted for asynchronous processing. It does not prove the report has finished generating. If you increment report.export.completed when returning 202, the metric reports success before the worker even executes the job.

You can define separate Counters:

~~~java
Counter attempts = registry.counter("report.export.attempts");
Counter accepted = registry.counter("report.export.accepted");
Counter completed = registry.counter("report.export.completed");
Counter failures = registry.counter("report.export.failures");
Counter rejected = registry.counter("report.export.rejected");
~~~

Increment each Counter at the exact transition:

- attempts: when the system begins processing a request.
- accepted: when the queue or workflow engine confirms receipt of the job.
- completed: when the final output is confirmed and persisted successfully.
- failures: when the job terminates with a technical or processing error per the chosen definition.
- rejected: when business rules reject the request before acceptance.

If failures need breakdown by group, use a bounded tag such as dependency, timeout, validation, or internal. Do not use exception messages as tags.

## 7. Retries and idempotency: one outcome is not multiple attempts

A request can be resent due to timeout, dropped connection, or the client missing the response. If the server already committed the order but the response was lost, the client may retry with the same idempotency key.

Example:

~~~text
Attempt 1: request processed -> order committed -> response lost
Attempt 2: client retries with same idempotency key
       -> server finds existing result
       -> returns prior order
~~~

If both attempts increment orders.created, dashboards will count two orders while the database holds only one.

Separate the two concepts:

- A request or attempt can be counted each time the system receives work.
- A business outcome is counted only when a new transition actually occurs.

When handling idempotency, emit OrderCreated only if the transaction genuinely created a new result. If the request is a replay of an already committed outcome, return the prior result without emitting a new business event.

If events travel through a message broker, a consumer can receive the same message again. Deduplicate by event ID or an equivalent idempotent mechanism before incrementing the business counter. Do not assume exactly-once delivery simply because the producer sent once.

## 8. Post-commit events and transactional outbox

@TransactionalEventListener runs inside the application's process. It suits ancillary work that does not require independent durability, such as updating a local Counter after commit.

However, there is a small window between database commit and listener completion. If the process crashes abruptly in that window, the callback may not run or metrics may not yet be scraped. In-process events are not a durable queue.

When business events must be delivered to another system with high reliability, consider a transactional outbox:

~~~text
Single database transaction
    |
    +--> INSERT Order
    |
    +--> INSERT OutboxEvent(OrderCreated)
    |
    v
COMMIT
    |
    v
Outbox publisher reads unsent events
    |
    v
Message broker
    |
    v
Idempotent consumer processing
    |
    v
Business metrics / downstream workflow
~~~

Order and OutboxEvent are written in the same transaction. On rollback, neither exists. On commit, the publisher can resend the event until acknowledged per system policy.

An outbox typically provides at-least-once delivery, so the consumer must still handle duplicates. Once the consumer processes a unique event by event ID, it updates business metrics or aggregate state.

You do not need an outbox solely to increment a Counter in the same process if slight discrepancies are acceptable. Use an outbox when business events must be reliably propagated to other systems or when workflows must recover from crashes.

## 9. Metrics are not a business ledger

A Micrometer Counter is a count over the registry/process lifetime. It can reset on application restart, lose increments if the process stops before a scrape, or miss events if the export backend experiences issues.

Therefore:

- Use Counters to observe trends, throughput, error rates, and operational alerts.
- Use the database, ledger, or event store as the authoritative data source for transaction counts and revenue.
- Use reconciliation queries or reports to confirm financial figures.
- Use an outbox and idempotent consumers when durable event streams are required.

For example, Prometheus orders.created_total can be lower than the order count in the database due to process restarts or scrape gaps. This is not necessarily a business bug. Metrics serve observability, not official financial reporting or authoritative transaction records.

When comparing numbers, match the time range, instance scope, and semantics of each source. Do not treat a Counter's current value as the all-time total number of orders.

## 10. Test commit and rollback

The most important test is verifying that the Counter increments only when the transaction commits. You can use TransactionTemplate to control transaction outcomes:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class OrderBusinessMetricsTest {

    @Autowired
    ApplicationEventPublisher events;

    @Autowired
    MeterRegistry registry;

    @Autowired
    PlatformTransactionManager transactionManager;

    @Test
    void incrementsOnlyAfterCommit() {
        TransactionTemplate tx =
            new TransactionTemplate(transactionManager);

        Counter created = registry.get("orders.created")
            .tag("channel", "web")
            .counter();

        double before = created.count();

        tx.execute(status -> {
            events.publishEvent(new OrderCreated(SalesChannel.WEB));
            return null;
        });

        assertEquals(before + 1.0, created.count());
    }

    @Test
    void doesNotIncrementAfterRollback() {
        TransactionTemplate tx =
            new TransactionTemplate(transactionManager);

        Counter created = registry.get("orders.created")
            .tag("channel", "web")
            .counter();

        double before = created.count();

        tx.execute(status -> {
            events.publishEvent(new OrderCreated(SalesChannel.WEB));
            status.setRollbackOnly();
            return null;
        });

        assertEquals(before, created.count());
    }
}
~~~

This test assumes OrderBusinessMetrics and its Counters are created in the Spring context, TransactionManager is active, and events are published inside a transaction. In the commit test, the AFTER_COMMIT listener runs. In the rollback test, the listener does not run and the Counter stays unchanged.

Add tests for these additional scenarios:

- Event published without an active transaction when default fallbackExecution is disabled.
- Retried request with the same idempotency key does not emit a second business event.
- Validation rejection increments rejected without incrementing created.
- Error before commit does not increment created.
- Concurrent committed transactions do not drop increments.
- The channel tag always belongs to the allowed value set.

## 11. Handle errors in post-commit listeners

An AFTER_COMMIT listener runs after the data has already committed. If the listener throws an exception, the transaction cannot roll back the committed data. Depending on how the exception propagates through transaction synchronization and the caller, the request might receive an error even though the order was saved successfully.

This is dangerous if the client interprets the error response as a failed transaction and retries. Therefore, metric listeners should be short, have minimal dependencies, and avoid performing operations that can fail.

For incrementing a Counter in the local registry, keep logic simple and make no database or network calls. If a listener must send messages, call external services, or perform fallible work, use an outbox or durable retry mechanism rather than putting all that work inside an AFTER_COMMIT callback.

Do not catch and silently swallow every exception if that hides serious bugs. Define appropriate logging, retry, or alerting behavior while ensuring auxiliary errors do not mislead callers about committed transaction state.

## 12. Common mistakes

- **Incrementing Counter right after repository.save():** save does not mean the transaction has committed.
- **Using one metric for both attempts and successes:** inflates success figures.
- **Incrementing Counter before validation:** rejected requests get counted as successes.
- **Counting every retry as a business outcome:** one transaction can be counted multiple times.
- **Using HTTP 200 or 202 as proof of completion:** response status does not necessarily match final business state.
- **Using AFTER_COMPLETION to count successes:** this phase also runs after rollback.
- **Enabling fallbackExecution carelessly:** events outside transactions can be processed without a commit boundary.
- **Assuming in-process events are durable:** a process crash can lose callbacks or unscraped metrics.
- **Using metrics as a ledger:** Counters can reset or drop samples and do not guarantee reconciliation.
- **Putting IDs or exception messages into tags:** increases cardinality and may expose sensitive data.
- **Putting network logic inside an AFTER_COMMIT listener:** auxiliary errors can mislead callers about committed outcomes.
- **Not testing rollbacks:** easy to miss Counters incrementing erroneously when transactions fail.

## 13. Business outcome definition checklist

- [ ] Define the exact business event counted as a success.
- [ ] Separate attempt, accepted, completed, rejected, and failure.
- [ ] Increment the success Counter only after transaction commit.
- [ ] Use AFTER_COMMIT for events requiring commit confirmation.
- [ ] Do not use AFTER_COMPLETION in place of AFTER_COMMIT.
- [ ] Keep default fallbackExecution if events must be tied to transactions.
- [ ] Emit events only when a new business state transition occurs.
- [ ] Handle retries via idempotency keys or event IDs.
- [ ] Use bounded-value tags normalized at the source.
- [ ] Keep metric listeners short and free of network dependencies.
- [ ] Use a transactional outbox when durable events to other systems are required.
- [ ] Use the database/ledger as the official source of truth for reconciliation.
- [ ] Test commit, rollback, retry, and rejection paths.
- [ ] Treat Counters as operational signals, not a ledger.

A business metric is meaningful only when incremented at the exact moment the business outcome is confirmed. For transactional operations, publishing a domain event inside the transaction and handling it with AFTER_COMMIT prevents recording success for rolled-back data. Separate attempts, accepted, completed, and failures; combine idempotency, bounded tags, and authoritative data sources so dashboards accurately reflect activity without turning metrics into a transaction ledger.
