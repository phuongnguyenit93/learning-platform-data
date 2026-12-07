# Distinguishing a Logical Request from Retries or Dependency Calls

A single business request can go through multiple network calls before completing. For example, a customer submits an order placement request; the service calls the inventory service, hits a timeout, retries twice, and finally reserves stock successfully. From a business perspective, that is still one order placement request. From an infrastructure perspective, there were three attempts to call inventory.

If you increment a business counter on every dependency call, dashboards will report three order placement requests even though the customer only submitted one intent. Conversely, if you only count once at the business level and ignore dependency calls, operations teams will not see that retries are multiplying load on downstream systems. The right approach is to separate event layers and name metrics according to each layer's semantics.

In module `OBSERVABILITY_INSTRUMENTATION_MICROMETER`, distinguishing logical requests, HTTP deliveries, dependency calls, and retry attempts enables accurate measurement of business demand, dependency reliability, user-experienced latency, and retry-induced cost.

## 1. A single business flow involves multiple call types

Consider a `place-order` request:

1. Client sends an order placement request to the API.
2. Application receives the request and determines it is a new command.
3. Application calls the inventory service to reserve stock.
4. First call times out; application retries.
5. Second call also times out; application retries one last time.
6. Third call succeeds, the order is persisted, and the result is returned.

This flow has several distinct counts:

| Concept | Count in example | What does it measure? |
| --- | ---: | --- |
| HTTP delivery | 1 | One request arrival at the API |
| Logical business command | 1 | One order intent accepted for processing by the system |
| Inventory dependency call | 3 | Three physical calls to the inventory service |
| Retry attempt | 2 | Two additional calls triggered after the first attempt |
| Business outcome | 1 | One final result for the order placement request |

```mermaid
flowchart TD
    A[Client sends place-order] --> B[API receives request]
    B --> C[Idempotency gate]
    C --> D[1 logical command]
    D --> E[Inventory attempt 1]
    E -->|Timeout| F[Retry 1]
    F --> G[Inventory attempt 2]
    G -->|Timeout| H[Retry 2]
    H --> I[Inventory attempt 3]
    I -->|Success| J[Save order]
    J --> K[1 business outcome]
```

Each count answers a different question. No single counter can accurately represent all of them.

## 2. Define the boundary of a logical request

A logical request is the unit of work the business considers a single processing intent. It usually starts when the application accepts a new command and ends when the command reaches a final outcome, such as succeeded, rejected, or failed after exhausting the retry policy.

This boundary must be clearly defined by the business:

- For an order placement API, a new order command can be one logical request.
- For payment processing, an authorize command can be one logical request even if the gateway is called multiple times.
- For a consumer, a business event accepted for processing can be one logical request even if the broker redelivers the message multiple times.
- For a batch, one batch can be one logical request, while each record inside it is a separate business unit if reporting requires counting individual records.

Do not define the boundary solely by how many times a Java method is called. A method can be called repeatedly due to internal retries, a client resending an HTTP request, message broker redelivery, or a workflow calling the same service multiple times.

### Distinguish delivery and intent

A client may resend the same HTTP request because it did not receive a response. At the HTTP layer, those are two deliveries. At the business layer, they can be the same intent if the client sends the same idempotency key and the server performs deduplication.

You cannot determine that two requests share the same intent merely because their bodies match. A customer can legitimately place two identical orders. To collapse resends, the application needs an explicit idempotency contract, such as an `Idempotency-Key` header, along with tenant/operation scoping and a result retention window.

Without an idempotency key or equivalent deduplication mechanism, treat each arriving request as a distinct request at the application boundary. Metrics cannot infer user intent from the payload alone.

## 3. Measure three distinct layers

A clear metrics schema typically has at least three layers:

| Layer | Metric examples | When incremented? |
| --- | --- | --- |
| Delivery / transport | `http.server.requests` | Every HTTP request handled by the server; Spring Boot typically instruments this automatically |
| Logical / business request | `business.order.commands.accepted`, `business.order.command.results` | Once when a new command is accepted; once when a final outcome is reached |
| Dependency call | `dependency.calls`, `dependency.retry.attempts` | Every physical call; retries are recorded separately when actually scheduling the next attempt |

In addition to counters, measure duration at two levels:

- `business.order.processing.duration`: duration of the entire command, including dependency calls and backoff waits between attempts.
- `dependency.call.duration`: duration of each individual dependency call, excluding backoff intervals after the call finishes.

These two timers answer two distinct questions: how long the user waits to complete a logical request, and how long each call to the downstream system takes.

## 4. Place business counters at the command boundary

A business counter should increment once for each new command accepted under idempotency rules. If outcome tracking is needed, record a single outcome when the command completes:

```java
public OrderResult submit(String idempotencyKey, OrderCommand command) {
    return idempotencyService.executeOnce(
            "place-order",
            idempotencyKey,
            () -> processNewCommand(command));
}
```

Here, `executeOnce` is an abstraction provided by the application or an idempotency library. Its contract is to execute the supplier only the first time a key is accepted; repeated requests may receive a cached result or an in-progress status. Atomic, durable deduplication is required if multiple instances can receive the same key.

Processing a new command can record metrics like this:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public OrderResult processNewCommand(OrderCommand command) {
    registry.counter("business.order.commands.accepted").increment();

    Timer.Sample sample = Timer.start(registry);
    String outcome = "error";
    try {
        OrderResult result = performOrder(command);
        outcome = "success";
        return result;
    } catch (BusinessRejectedException ex) {
        outcome = "rejected";
        throw ex;
    } catch (DependencyTimeoutException ex) {
        outcome = "timeout";
        throw ex;
    } finally {
        sample.stop(registry.timer(
                "business.order.processing.duration",
                "outcome", outcome));
        registry.counter(
                "business.order.command.results",
                "outcome", outcome).increment();
    }
}
```

The example assumes `processNewCommand` is called only after the idempotency gate accepts a new command. The `accepted` counter increments once at that boundary. The `command.results` counter increments once for the final outcome, including `rejected`, `timeout`, or `error`.

The name `command.results` is intentional because it counts final outcomes, not just successfully created orders. If you need to count orders actually created, use a separate metric like `business.orders.created` and increment it after the transaction commits or when the order creation event is durably confirmed.

Do not increment `business.orders.created` before transaction commit. If the transaction rolls back, the metric will report an order created even though the data does not exist. For asynchronous processing, a transactional outbox or idempotent event consumer ties the metric to the durably persisted event.

## 5. Measure each dependency call separately

A dependency call is one physical call to another system. If a retry policy calls inventory three times, the dependency counter must increment three times. You can distinguish initial calls from retries using an `attempt_kind` tag with two bounded values:

```java
private <T> T callInventory(Callable<T> operation) throws Exception {
    for (int attempt = 1; ; attempt++) {
        String attemptKind = attempt == 1 ? "initial" : "retry";
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";
        RetryableDependencyException retryable = null;

        try {
            T result = operation.call();
            outcome = "success";
            return result;
        } catch (RetryableDependencyException ex) {
            retryable = ex;
            outcome = ex instanceof DependencyTimeoutException
                    ? "timeout" : "retryable_error";
        } catch (Exception ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(registry.timer(
                    "dependency.call.duration",
                    "dependency", "inventory",
                    "operation", "reserve",
                    "outcome", outcome));

            registry.counter(
                    "dependency.calls",
                    "dependency", "inventory",
                    "operation", "reserve",
                    "attempt_kind", attemptKind,
                    "outcome", outcome).increment();
        }

        if (attempt >= maxAttempts) {
            throw retryable;
        }

        registry.counter(
                "dependency.retry.attempts",
                "dependency", "inventory",
                "operation", "reserve").increment();

        backoff.pause(attempt);
    }
}
```

In this example, `maxAttempts` is the maximum total number of calls, including the initial attempt. `RetryableDependencyException`, `DependencyTimeoutException`, `backoff`, and `registry` are components supplied by the application. Only errors designated as retryable proceed to the next attempt; non-retryable errors are rethrown immediately.

The dependency `Timer.Sample` is stopped in `finally` before waiting for backoff. Therefore `dependency.call.duration` measures each individual network call. The outer `business.order.processing.duration` includes backoff time and other processing, reflecting the command completion time experienced by the user.

`dependency.calls` increments for every actual call. `dependency.retry.attempts` increments when the application decides to schedule another retry attempt. In the three-call example, `dependency.calls` is 3, `dependency.retry.attempts` is 2, and `attempt_kind` has one `initial` and two `retry` observations.

## 6. Do not use attempt sequence numbers as tags

The tag `attempt_kind=initial|retry` has a small, stable set of values. Do not use `attempt=1`, `attempt=2`, `attempt=3` if retry counts can grow based on configuration or conditions. Also do not put idempotency keys, request IDs, order IDs, or exception messages into tags.

Suggested tag schema:

| Metric | Recommended tags | Tags to avoid |
| --- | --- | --- |
| `business.order.command.results` | `outcome=success|rejected|timeout|error` | `order_id`, `idempotency_key` |
| `dependency.calls` | `dependency=inventory`, `operation=reserve`, `attempt_kind=initial|retry`, `outcome=...` | `attempt=1`, `request_id`, full URL |
| `dependency.call.duration` | `dependency`, `operation`, `outcome` | exception message, trace ID |
| `business.order.processing.duration` | `outcome`, `channel` if vocabulary is bounded | customer ID, order ID |

Tags must be normalized before recording. For HTTP clients, use fixed dependency and operation names such as `inventory`/`reserve`; do not use dynamic hosts, URLs with path IDs, or method names generated from input.

## 7. Client retries, message redelivery, and idempotency

Retries do not only occur inside an internal loop. Multiple layers can retry simultaneously:

- Clients resend HTTP requests due to timeouts or dropped responses.
- API gateways or load balancers retry requests.
- Services retry when calling dependencies.
- Message brokers redeliver messages when consumers fail to ack.
- Consumers retry processing messages after transient errors.

When multiple layers retry together, one business intent can generate multiple HTTP deliveries, multiple processing runs, and many dependency calls. Metrics should sit at each boundary to reveal where load originates.

For APIs, `http.server.requests` created by Spring Boot/MVC instrumentation typically counts every request arriving at the server. If a client retries three times, the HTTP metric may increment three times. `business.order.commands.accepted` increments only once if all three deliveries carry the same idempotency key and the idempotency gate returns the cached result for subsequent deliveries.

For message consumers, distinguish `messaging.deliveries` (each broker delivery) from `business.events.processed` (each unique business event successfully processed by event ID). If the broker redelivers the same message, the delivery counter increments, but the business event counter does not increment again once deduplication confirms the event was already processed.

Idempotency must be guaranteed by application persistence and transaction logic. Metrics only observe outcomes; they do not prevent duplicate side effects. For dependency calls with side effects, pass an idempotency key downstream if the API supports it, or design recording/reconciliation steps so retries do not create duplicate side effects.

## 8. Distinguish retries from multiple legitimate dependency calls

Not every dependency call after the first is a retry. An order placement request might call inventory once, pricing once, and payment once. Those are three legitimate dependency calls in one workflow, not two retries.

A retry is defined as repeating the same dependent operation because the previous attempt failed under a retry policy. Calls to different dependencies or different operations should be distinguished with `dependency` and `operation` tags.

For example:

| Logical operation | Dependency | Operation | Call count | Retry count |
| --- | --- | ---: | ---: | ---: |
| `place-order` | `inventory` | `reserve` | 3 | 2 |
| `place-order` | `pricing` | `quote` | 1 | 0 |
| `place-order` | `payment` | `authorize` | 1 | 0 |

If you only count total dependency calls, the workflow has six calls; if you count retries, there are only two. You should not call all six of them six order placement requests.

## 9. Read metrics to find retry cost

With Prometheus, Micrometer counters are typically published with a `_total` suffix. Several queries can be used for analysis:

**Command completion rate by outcome:**

```promql
sum by (outcome) (
  rate(business_order_command_results_total[5m])
)
```

**Dependency call rate by attempt kind:**

```promql
sum by (dependency, attempt_kind) (
  rate(dependency_calls_total[5m])
)
```

**Share of calls that are retries within the selected dependency scope:**

```promql
sum(rate(dependency_calls_total{attempt_kind="retry"}[5m]))
/
sum(rate(dependency_calls_total[5m]))
```

The ratio above describes the proportion of physical calls tagged `attempt_kind=retry`; it is not the logical request failure rate. If the denominator is 0 or there is no data, dashboards should handle no-data properly.

**Average dependency calls per accepted command:**

```promql
sum(rate(dependency_calls_total{dependency="inventory",operation="reserve"}[5m]))
/
sum(rate(business_order_commands_accepted_total[5m]))
```

This query is meaningful only if the numerator and denominator share the same business scope, service, and time window. If a command may skip calling inventory or make multiple inventory operations, interpret this ratio as average usage rather than exact retry count.

**p95 logical request completion time:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(business_order_processing_duration_seconds_bucket[5m])
  )
)
```

**p95 of each individual inventory call:**

```promql
histogram_quantile(
  0.95,
  sum by (le, outcome) (
    rate(dependency_call_duration_seconds_bucket{
      dependency="inventory",
      operation="reserve"
    }[5m])
  )
)
```

If p95 logical duration increases while p95 per-dependency call remains stable, check retry counts, backoff, queuing, or internal processing. If both increase together, the dependency itself may be slowing down directly. Correlate with traces to pinpoint individual spans and wait intervals.

## 10. Measure business events after commit

An accepted command does not guarantee a business event was produced. For example, an order command might be rejected due to out-of-stock or the transaction might roll back. If a metric is meant to represent created orders, increment the counter once the state is durable.

For synchronous transactions, you can use an after-commit callback or an application event published after commit. For event-driven systems, a transactional outbox persists the event in the same business transaction; the consumer increments `business.orders.created` only after processing and deduplicating the event successfully.

Distinguish the metrics:

- `business.order.commands.accepted`: new command received for processing.
- `business.order.command.results`: command reached a final outcome.
- `business.orders.created`: order created and successfully committed.
- `dependency.calls`: number of calls to dependent systems.
- `dependency.retry.attempts`: number of retries actually scheduled.

Metric names must accurately express when and why they increment. Do not use a generic name like `orders.count` for different concepts.

## 11. Test one command with multiple dependency attempts

Unit tests should demonstrate that one logical command can trigger multiple dependency calls yet produce only one business outcome. The example below models a fake inventory client that times out on the first call and succeeds on the second:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class OrderMetricsTest {
    @Test
    void countsOneLogicalResultAndTwoDependencyAttempts() throws Exception {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            AtomicInteger calls = new AtomicInteger();
            InventoryClient inventory = command -> {
                if (calls.incrementAndGet() == 1) {
                    throw new DependencyTimeoutException("temporary timeout");
                }
                return Reservation.accepted();
            };

            OrderService service = new OrderService(registry, inventory, 2);
            service.processNewCommand(new OrderCommand("sku-1"));

            assertThat(registry.get("business.order.command.results")
                    .tag("outcome", "success")
                    .counter()
                    .count()).isEqualTo(1.0);

            assertThat(registry.get("dependency.calls")
                    .tag("dependency", "inventory")
                    .tag("operation", "reserve")
                    .tag("attempt_kind", "initial")
                    .tag("outcome", "timeout")
                    .counter()
                    .count()).isEqualTo(1.0);

            assertThat(registry.get("dependency.calls")
                    .tag("dependency", "inventory")
                    .tag("operation", "reserve")
                    .tag("attempt_kind", "retry")
                    .tag("outcome", "success")
                    .counter()
                    .count()).isEqualTo(1.0);

            assertThat(registry.get("dependency.retry.attempts")
                    .tag("dependency", "inventory")
                    .tag("operation", "reserve")
                    .counter()
                    .count()).isEqualTo(1.0);
        }
    }
}
```

`OrderService`, `InventoryClient`, `Reservation`, `OrderCommand`, and the exception in this example are illustrative types corresponding to the earlier implementation. The test verifies the metrics schema and increment counts; you can add assertions for `business.order.processing.duration` and `dependency.call.duration` if timer verification is needed.

In addition to the test above, cover these cases:

- Dependency succeeds on first attempt: one call, zero retries.
- Dependency fails with a non-retryable error: one call, zero retries.
- `maxAttempts` exhausted: call count equals the limit, retry count equals call count minus one.
- Client resends the same idempotency key: HTTP deliveries increment, but logical command is accepted only once.
- Two different idempotency keys with the same payload: two independent logical commands if the business contract allows.
- Message broker redelivery: delivery count increments, processed events do not increment again after deduplication.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Incrementing business counter inside dependency callback | Retries falsely inflate business request counts | Increment logical counter once at the command boundary |
| Having only a business counter and no attempt counter | Hides repeated calls to dependencies | Measure each physical call and retry separately |
| Merging HTTP delivery with logical intent | Client retries inflate logical request counts | Measure HTTP at transport; use idempotency gate for commands |
| Using identical request bodies to deduplicate | Two legitimate intents can be wrongly collapsed | Use an idempotency key under a clear contract |
| Calling every dependency call a retry | Miscounts distinct workflow steps | Distinguish dependency and operation; retry is repeating the same operation after failure |
| Dependency timer including backoff | Per-call latency is inflated | Stop timer before backoff; logical timer includes backoff |
| Using attempt sequence numbers as tags | Cardinality grows with retry count | Use `attempt_kind=initial|retry` or a separate metric |
| Incrementing business event before transaction commit | Rollbacks still increment the metric | Record after commit or via transactional outbox |
| Retrying side-effecting operations without idempotency | Can create duplicate business side effects | Use idempotency keys/deduplication at dependency or reconciliation processes |
| Putting idempotency key into tags | Creates one series per request | Keep keys in controlled logs/traces, not metric tags |

## 13. Process for designing metrics with retries

When a workflow can retry or call multiple dependencies, follow this order:

1. Define one logical operation in business language and pick start/end points.
2. Identify each HTTP/message delivery and how to deduplicate the same intent.
3. Choose separate metrics for command accepted, command outcome, and committed business event.
4. Record one dependency call per physical call, including both initial calls and retries.
5. Record the retry counter when actually scheduling the next attempt; agree on whether `maxAttempts` means total calls or retry count.
6. Measure an overall logical operation timer and per-dependency attempt timers separately.
7. Use only bounded-value tags such as dependency, operation, outcome, and attempt kind.
8. Test first-attempt success, retry success, exhausted retries, client redelivery, and idempotency replay.
9. Use PromQL to compare business throughput, dependency attempts, retry ratio, and latency at both levels.

A single logical request can generate multiple dependency calls, but those calls do not create additional business intent. By separately measuring transport deliveries, logical commands, business events, and dependency attempts, metrics reveal both true business demand and the technical cost of retries. This helps operations teams spot when the system is handling more work, when a piece of work is taking more attempts, and where extra latency originates.
