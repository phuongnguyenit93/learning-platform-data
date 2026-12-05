# Migrating Future APIs, Callbacks, and Asynchronous Return Types

## 1. Why Spring AMQP Upgrades Easily Break Asynchronous Behavior

In the **SPRING_AMQP** module, applications use `RabbitTemplate` to publish, `@RabbitListener` to consume, exchanges/queues/bindings for routing, publisher confirms to track broker acceptance, and consumer ACKs to confirm delivery processing. When upgrading Java, Spring Framework, Spring Boot, or Spring AMQP, legacy code based on **`Future`, `ListenableFuture`, and callbacks** may need to migrate to **`CompletableFuture` / `CompletionStage`**, or change listener return types.

The issue is not just renaming interfaces. A small change can alter **ACK timing**, **exception paths**, **timeouts**, or **success semantics**.

For example, a producer logs:

```text
Order event published successfully
```

but that log line can appear at three different points in time:

1. After `RabbitTemplate.send(...)` **returns**.
2. After the broker sends a **publisher confirm ACK**.
3. After the consumer **commits business work** and ACKs the delivery.

Only (2) is a publisher confirm result, while (3) belongs to the consumer flow; they must not be substituted for one another. With RPC, a future receiving a **reply message** is a fourth milestone: receiving a reply does not prove other side effects succeeded unless the responder's contract defines it that way.

This lesson belongs to the **Upgrades and Compatibility** chapter of the **SPRING_AMQP** module and focuses on **migrating Future APIs, callbacks, and asynchronous return types** while preserving reliable processing contracts.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `java.util.concurrent.Future`, Spring `ListenableFuture`, Java `CompletableFuture`, `CompletionStage`, and Reactor `Mono`.
2. Migrate `addCallback` callbacks to `whenComplete`, `handle`, `thenCompose`, and `exceptionally` with exact semantics.
3. Migrate publish confirmation paths to `CorrelationData.getFuture()` and separate **ACK/NACK/returned/timeout**.
4. Upgrade request/reply clients using `AsyncRabbitTemplate` without turning async handling into blocking calls.
5. Migrate synchronous listeners or legacy future types to `@RabbitListener` returning `CompletableFuture` compatible with your Spring AMQP version.
6. Safely preserve **consumer ACK/NACK, transactions, idempotency, prefetch, and retry** when work completes on another thread.
7. Test controllable futures, failure/timeout/cancellation cases, and verify consumer ACKs against a real RabbitMQ broker.
8. Build a step-by-step migration plan for dependencies, source code, configuration, runtime, and rollback.

## 2. First: Which Flow's Future Are You Using?

In Spring AMQP there are **three independent asynchronous flows** that often coexist in one application:

```mermaid
flowchart TD
    P["Order publisher"]
    T["RabbitTemplate + CorrelationData"]
    B["RabbitMQ broker"]
    C["Order @RabbitListener"]
    DB["Business DB"]
    RPC["AsyncRabbitTemplate RPC caller"]
    RR["@RabbitListener RPC responder"]
    P --> T --> B --> C --> DB
    B -. "publisher confirm Future<br/>broker accepted?" .-> T
    RPC --> B --> RR
    RR --> B
    B -. "reply Future<br/>response received?" .-> RPC
    C -. "listener return Future<br/>business finished?" .-> DB
```

| Future or Callback | Where Created | When Completed | Does **Not** Prove |
|---|---|---|---|
| **Publisher confirm future** via `CorrelationData` | Producer when calling RabbitTemplate | Broker confirms ACK/NACK or errors/times out per handling mechanism | Consumer received or DB committed |
| **Request/reply future** via `AsyncRabbitTemplate` | RPC caller | Reply received and converted, or error/timeout | All system side effects completed, unless committed by responder |
| **Async listener return** from `@RabbitListener` | Consumer listener method | Work represented by the returned future succeeded or failed | Publisher received confirm/return; fire-and-forget jobs outside the future |

The most important distinction: **a `CompletableFuture` only represents the work bound to it**. Never treat every future as proof that "the message completed end-to-end".

## 3. Java Types to Understand Before Migrating

### 3.1. Basic Future

`java.util.concurrent.Future<T>` provides these operations:

```java
T get() throws InterruptedException, ExecutionException;
T get(long timeout, TimeUnit unit)
        throws InterruptedException, ExecutionException, TimeoutException;
boolean isDone();
boolean cancel(boolean mayInterruptIfRunning);
```

Limitations:

- `get()` **blocks the thread**.
- The interface does not define a rich callback/composition pipeline.
- `isDone()` indicates the future has reached a terminal state, **without distinguishing success from failure**.
- `cancel(...)` does not mean cancelling a network publish or rolling back a DB transaction.

### 3.2. Spring ListenableFuture

In older Spring applications, `org.springframework.util.concurrent.ListenableFuture<T>` supports registering callbacks:

```java
future.addCallback(
        value -> handleSuccess(value),
        error -> handleFailure(error));
```

This is a **Spring-specific** type (not Guava's `com.google.common.util.concurrent.ListenableFuture`). Spring Framework has shifted focus to `CompletableFuture`/`CompletionStage`; in newer framework lines, `ListenableFuture` APIs may be deprecated or unsupported in corresponding libraries.

**Do not search/copy guides merely by the name "ListenableFuture" while ignoring package and version**. Check whether the current method actually returns `ListenableFuture`, `CompletableFuture`, or one of their subclasses.

### 3.3. CompletableFuture and CompletionStage

`CompletableFuture<T>` is a Java class that can complete with a value, complete exceptionally, or be cancelled. It implements `CompletionStage<T>`, allowing pipeline composition:

```java
CompletableFuture<String> f = new CompletableFuture<>();

f.thenApply(String::trim)
 .thenCompose(this::loadFromDatabaseAsync)
 .whenComplete((value, error) -> recordOutcome(value, error));
```

Key differences:

- `thenApply` transforms a value **synchronously on a stage**.
- `thenCompose` chains a function returning a **new stage**, avoiding `CompletableFuture<CompletableFuture<T>>`.
- `whenComplete` observes success/failure and generally **preserves** the outcome unless the callback throws a new exception.
- `handle` receives both value and error, **transforming** the outcome into a new value.
- `exceptionally` is a fallback for the error branch; if it returns a valid value, downstream stages may treat it as **success**.
- `thenApplyAsync`/`thenComposeAsync`/`whenCompleteAsync` specify asynchronous execution and can accept a dedicated `Executor`.
- `join()` and `get()` are still **blocking** even though the object is a `CompletableFuture`.

`CompletionStage<T>` works well as a **public API contract** when callers only need composition without permission to call `complete(...)` or `cancel(...)`. However, some framework APIs—especially listener adapters—may require the **concrete return type** `CompletableFuture<?>`. When using annotations, prioritize the actual contract of the running version.

### 3.4. Reactor Mono

`reactor.core.publisher.Mono<T>` is a Publisher type commonly used in reactive applications. In Spring AMQP lines supporting async listener returns, `Mono<?>` can be used. However:

- `Mono` has subscription, lazy/eager, and cancellation semantics **different** from an already-started `CompletableFuture`.
- Converting a `CompletableFuture` to a `Mono` does not automatically turn a blocking `RabbitTemplate` into a nonblocking one.
- You must verify the Spring AMQP version, Reactor dependency, and listener adapter contract before using it.
- Do not rewrite an entire codebase in Reactor just to change a return type when the existing system uses Java `CompletableFuture` cleanly and clearly.

## 4. Map APIs by Version, Not by Memory

An upgrade can simultaneously change:

- Java language/runtime;
- Spring Boot BOM;
- Spring Framework core;
- `spring-amqp` / `spring-rabbit`;
- RabbitMQ Java Client;
- Micrometer/Observation, Reactor, and test libraries.

### 4.1. Common Transitions

| Area | Common Legacy Code | Recommended Migration Direction |
|---|---|---|
| Spring future callback | `ListenableFuture.addCallback(success, failure)` | `CompletableFuture.whenComplete(...)` or `handle(...)` |
| Shared callback attachment | `SuccessCallback`/`FailureCallback` | `CompletionStage` composition, strongly typed outcome mapping |
| Publish confirms | Template-level `RabbitTemplate.ConfirmCallback` | `CorrelationData.getFuture()` per publish; keep shared callback if needed |
| Async request/reply | `AsyncRabbitTemplate` returning version-specific RabbitFuture | Handle via `CompletableFuture`-compatible API with clear deadlines |
| Async listener | `ListenableFuture<?>` in legacy Spring AMQP code | `CompletableFuture<?>` or type supported by the new version's adapter |
| Reactor adaptation | Manual callbacks | `Mono.fromFuture(...)`/`fromCompletionStage(...)` when semantics match |
| Async tests | `get()` + `Thread.sleep` | Controllable `CompletableFuture` + bounded timeout; integration tests for broker ACK |
| Failure logging | Error callback only logs | Propagate/surface errors via `CompletionStage` and retry/outbox policy |

**Do not treat the table as a guarantee that every API exists in every release.** For example, `@RabbitListener` support for async return types has expanded across Spring AMQP releases; `ListenableFuture` in legacy code may no longer be valid after a major version upgrade. Use the **Javadoc pinned by your BOM** and a compilation test for each signature, rather than guessing that an overload in a new version matches the old one 100%.

### 4.2. Verify the Build Before Editing Code

For a Spring Boot Maven project:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

`spring-amqp` and `spring-rabbit` dependencies should be managed by **one compatible BOM**. When migrating:

1. Record the **current versions** of Spring Boot, Framework, Spring AMQP, RabbitMQ Java Client, and Java.
2. Check release notes / migration guides for the specific upgrade path.
3. Check the dependency tree for **two Spring AMQP versions** coexisting via transitive dependencies.
4. Cross-check imports of `Future`, `ListenableFuture`, `CompletableFuture`, `CorrelationData`, and `AsyncRabbitTemplate`.
5. Compile and run tests on a dedicated upgrade branch per plan; do not change production before testing.
6. If crossing multiple major versions, split dependency upgrades and API refactors into rollbackable steps.

**Examples in this lesson** use the **Spring AMQP 3.x / Spring Boot 3.x** API style for AMQP 0-9-1 with widely used stable methods. For Spring AMQP 4.x, cross-check the Java baseline, dependencies, and actual APIs before copying.

## 5. Migrating addCallback to whenComplete/handle

### 5.1. Legacy Code

Suppose `ListenableFuture<Quote>` returns a price quote result:

```java
// Illustrative legacy API style:
ListenableFuture<Quote> future = oldQuoteClient.request(quoteId);

future.addCallback(
        quote -> {
            metrics.success();
            sendToCaller(quote);
        },
        error -> {
            metrics.failure();
            sendErrorToCaller(error);
        });
```

When changing the return type to `CompletableFuture<Quote>`, `addCallback(...)` with that signature is no longer available.

### 5.2. Using whenComplete to Observe Without Changing the Outcome

```java
CompletableFuture<Quote> future =
        newQuoteClient.request(quoteId);

CompletableFuture<Quote> observed =
        future.whenComplete((quote, error) -> {
            if (error == null) {
                metrics.success();
            } else {
                metrics.failure();
            }
        });

return observed;
```

Difference from a log-only callback: `observed` remains a future that **succeeds or fails** according to the upstream outcome (unless the observer throws a new exception). The caller still receives the error. Do not do the following if the caller needs to know about failures:

```java
// Anti-pattern: swallowing errors and treating the message as successful.
return future.exceptionally(error -> {
    log.warn("Request failed", error);
    return null;
});
```

Calling `exceptionally(... -> null)` can turn a failure into a **normal completion** with `null`. In an async listener, this is dangerous because the framework may assume the work **succeeded**, leading to premature ACK of an unprocessed message.

### 5.3. Using handle to Transform the Result into an Outcome Type

```java
public record Outcome<T>(
        boolean success, T value, String errorCode) {

    static <T> Outcome<T> ok(T value) {
        return new Outcome<>(true, value, null);
    }

    static <T> Outcome<T> failure(String code) {
        return new Outcome<>(false, null, code);
    }
}

CompletionStage<Outcome<Quote>> outcome =
        quoteFuture.handle((quote, error) -> {
            if (error != null) {
                return Outcome.<Quote>failure("QUOTE_FAILED");
            }
            return Outcome.ok(quote);
        });
```

This pattern fits when the **public contract** is to return an outcome object instead of throwing. However, if the callback is tied to consumer ACK, decide whether `outcome.failure` is a valid response or whether the future must stay **exceptionally completed**; never convert an error into a value and assume the listener will still NACK.

### 5.4. thenApply vs. thenCompose

```java
CompletableFuture<Order> orderFuture = loadOrderAsync(orderId);

// Synchronous mapping:
CompletableFuture<String> id =
        orderFuture.thenApply(Order::id);

// Composing into another async API:
CompletableFuture<Receipt> receipt =
        orderFuture.thenCompose(this::chargeAsync);
```

Common mistake:

```java
CompletableFuture<CompletableFuture<Receipt>> nested =
        orderFuture.thenApply(this::chargeAsync);
```

If a listener or service returns the **outer future** that completes too early without flattening, it may acknowledge delivery while the inner payment future is still running. Use `thenCompose` to return **a single stage reflecting all side effects that must finish**.

## 6. Publisher Confirms: Shared Callback vs. Per-Publish Future

### 6.1. Legacy RabbitTemplate ConfirmCallback

Many applications use a shared callback:

```java
rabbitTemplate.setConfirmCallback(
        (correlationData, ack, cause) -> {
            if (ack) {
                log.info("Broker confirmed publish");
            } else {
                log.warn("Broker NACK: {}", cause);
            }
        });
```

This callback receives template-level publisher confirms. When many requests publish concurrently, **you cannot use a global `lastAck` variable** to determine the result of a single event. For correlation, attach an ID to `CorrelationData` and store pending state properly.

`RabbitTemplate` also provides `ReturnsCallback` to receive unroutable messages when `mandatory` and publisher returns are properly configured. Using a callback or a future does not make **confirm ACK automatically mean successful routing**.

### 6.2. Configuring Broker Confirms and Returns

Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This is the **RabbitMQ AMQP 0-9-1** configuration path under `spring.rabbitmq.*`, not RabbitMQ Streams or generic AMQP 1.0. Exact configuration also depends on the Spring Boot version and topology.

- `publisher-confirm-type: correlated`: enables correlated confirms.
- `publisher-returns: true`: enables support for returned/unroutable messages.
- `template.mandatory: true`: requests returning unroutable messages per broker semantics, except where alternate exchanges/routes apply.
- Do not set `publisher-confirm-type: simple` and expect every `CorrelationData.getFuture()` to behave like correlated confirms.

### 6.3. Getting CompletableFuture from CorrelationData

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

enum PublishOutcome {
    CONFIRMED_NOT_RETURNED,
    UNROUTABLE_RETURNED,
    BROKER_NACK,
    CONFIRM_ERROR,
    SEND_ERROR
}

@Service
public class FutureOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public FutureOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CompletionStage<PublishOutcome> publish(
            String eventId, String payloadJson) {

        String attemptId = eventId + ":" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(attemptId);

        CompletableFuture<PublishOutcome> observed =
                correlation.getFuture().handle((confirm, error) -> {
                    if (error != null || confirm == null) {
                        return PublishOutcome.CONFIRM_ERROR;
                    }
                    if (!confirm.isAck()) {
                        return PublishOutcome.BROKER_NACK;
                    }

                    ReturnedMessage returned = correlation.getReturned();
                    if (returned != null) {
                        return PublishOutcome.UNROUTABLE_RETURNED;
                    }

                    return PublishOutcome.CONFIRMED_NOT_RETURNED;
                });

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("UTF-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        Message message = new Message(
                payloadJson.getBytes(StandardCharsets.UTF_8), props);

        try {
            rabbitTemplate.send(
                    "orders.events", "order.created",
                    message, correlation);
        } catch (AmqpException ex) {
            return CompletableFuture.completedFuture(
                    PublishOutcome.SEND_ERROR);
        }

        return observed;
    }
}
```

**Contract of the example:**

- `eventId` is the stable ID of the **business event**; `attemptId` distinguishes publish attempts to correlate confirms.
- `send(...)` returns `void`, while `correlation.getFuture()` is the **broker confirm** signal; never treat `send(...)` returning as end-to-end success.
- `getReturned()` is checked after the confirm future completes. With correlated returns in Spring AMQP, the framework coordinates return/confirm so the returned message is available before the confirm future completes per the corresponding contract.
- `CONFIRMED_NOT_RETURNED` must not be called "CONSUMED" or "DELIVERED". The broker may route to another queue or have no consumers.
- If `send` throws synchronously, the example returns `SEND_ERROR` for the caller to handle; **do not assume the broker never received it** if the failure occurred at a network boundary.
- `observed` still lacks a **timeout**; if the broker/client never completes the confirm, the future can remain pending. Production needs deadlines, persisted pending state, recovery/outbox, and alerts.

In a real application, replace returning a simple enum with a status object containing **attempt ID, timestamp, error, and destination**. Do not swallow exceptions without persisting or propagating status to the component responsible for retry.

### 6.4. Adding a Deadline Does Not Change the Publish Result on the Broker

A transformed stage can have a deadline:

```java
CompletableFuture<PublishOutcome> bounded =
        correlation.getFuture()
                .handle((confirm, error) -> mapConfirm(confirm, error))
                .completeOnTimeout(
                        PublishOutcome.CONFIRM_ERROR,
                        5, java.util.concurrent.TimeUnit.SECONDS);
```

This snippet only illustrates **timeouts on a mapped stage**, with `mapConfirm` as a user-defined helper. Upon expiration, `bounded` may complete with an unknown outcome; **it does not cancel the `basic.publish` already sent to the broker**. In production, use a distinct `UNKNOWN_TIMEOUT` outcome and reconcile against outbox/broker/consumer state before resending.

Specifically: `orTimeout(...)` and `completeOnTimeout(...)` **mutate the CompletableFuture they are called on**, rather than always creating an independent new future. Do not invoke them arbitrarily directly on `CorrelationData.getFuture()` when other components still need to observe the raw broker confirm; apply deadlines on a **derived stage**, or build a wrapper with its own scheduler.

### 6.5. Confirm ACK Can Coexist with Return

```text
Exchange exists.
Routing key matches no binding.
Publisher mandatory=true.
Broker basic.return: NO_ROUTE.
Broker publisher confirm: ACK.
```

The two signals **do not contradict each other**: the broker processed the publish, but no target route matched. If you migrate `ConfirmCallback` to `whenComplete(confirm)` while **forgetting `ReturnsCallback`/`getReturned()`**, new code can falsely mark an unroutable event as "sent to queue".

### 6.6. What Not to Do When Migrating Confirms

- Do not call `setConfirmCallback(...)` **inside each HTTP request**; the callback is a `RabbitTemplate`-level configuration and can overwrite across requests.
- Do not create a `CompletableFuture<Boolean>` and call `complete(true)` right after `convertAndSend`; that only measures synchronous call completion.
- Do not use `confirm.isAck()` as proof of consumer ACK or DB commit.
- Do not use `exceptionally(error -> null)` to turn confirm failures into success.
- Do not retain millions of pending futures in RAM without timeouts/backpressure.
- Do not retry with a new event ID after a timeout; consumers must be idempotent on the **business eventId**.

## 7. Migrating Callbacks/Observers Without Losing Errors

`CompletableFuture` has several methods that sound similar, but their semantics differ:

| Method | When Does It Run? | Resulting Stage | Best Used For |
|---|---|---|---|
| `thenApply` | Upstream succeeds | Mapped value; upstream error propagates | Converting replies, enriching results |
| `thenCompose` | Upstream succeeds | Flattened async stage | Chaining DB/async APIs along true completion |
| `thenAccept` | Upstream succeeds | `CompletionStage<Void>` | Side effect that must finish as a step |
| `whenComplete` | Success **or** error | Preserves original result/error unless observer throws | Metrics, logging |
| `handle` | Success **or** error | Can convert even errors into values | Normalizing outcomes |
| `exceptionally` | On error | Fallback success or new throw | Intentional recovery |
| `whenCompleteAsync` | Success/error, observer runs on executor | Preserves outcome/error per semantics | Slow observer needing thread isolation |
| `allOf` | When all futures complete | `CompletableFuture<Void>`, fails if any fails | Fan-out then wait for all |
| `anyOf` | When one future completes | Future of whichever completed first | Hedging/winner when business allows |

### 7.1. An Observer Can Accidentally Break the Pipeline

```java
CompletableFuture<Receipt> observed =
        chargeFuture.whenComplete((receipt, error) -> {
            metrics.counter("charge.completed").increment();
            auditLogger.write(receipt, error); // May throw an exception.
        });
```

If `auditLogger.write(...)` throws, the `observed` stage can complete exceptionally even though the charge succeeded. That **can cause an unnecessary charge retry** if an adapter relies on `observed` to decide ACK.

Solution: observers that must not alter the outcome should have their own exception boundary, or emit logs/metrics via a controlled nonblocking API:

```java
CompletableFuture<Receipt> observed =
        chargeFuture.whenComplete((receipt, error) -> {
            try {
                metrics.counter("charge.completed").increment();
                auditLogger.writeSafe(receipt, error);
            } catch (RuntimeException observerError) {
                // Log observer error separately; do not alter business outcome.
            }
        });
```

This is an example of an **isolation policy** for observability, not a suggestion to ignore mandatory legal audit errors. If auditing **is a mandatory part of the transaction**, it must live inside the business future/transaction and failures must follow the business path, not a "best effort" observer.

### 7.2. A Properly Bounded Chain

```java
CompletionStage<Receipt> result =
        validateAsync(command)
            .thenCompose(this::reserveStockAsync)
            .thenCompose(this::chargeAsync)
            .thenCompose(this::commitOrderAsync);
```

This future only completes when **the entire chain** completes. Do not write:

```java
CompletableFuture<Void> wrong =
        CompletableFuture.runAsync(() -> {
            reserveStockAsync(command); // Created future and dropped it.
            chargeAsync(command);       // Created future and dropped it.
        }, executor);
```

`wrong` can complete immediately after launching the two calls, causing the listener to ACK before side effects occur. In Spring AMQP, async return design **must** bind all work that determines whether the message has been processed.

## 8. AsyncRabbitTemplate: Request/Reply Future vs. Publisher Confirm Future

### 8.1. Request/Reply Scenario

An application sends a quote request to `quotes.requests` and waits for the worker to return a reply:

```mermaid
sequenceDiagram
    autonumber
    participant C as Quote caller
    participant AT as AsyncRabbitTemplate
    participant Q as RabbitMQ
    participant W as Quote worker
    C->>AT: convertSendAndReceive(request)
    AT->>Q: Publish RPC request
    Q->>W: Deliver request
    W->>W: Compute quote
    W->>Q: Publish reply + correlation
    Q->>AT: Deliver reply
    AT-->>C: Complete reply Future
```

`AsyncRabbitTemplate` manages correlation/request-reply and returns a future for the **reply**. Do not confuse it with `CorrelationData.getFuture()`, which confirms that the broker **accepted the publish**.

### 8.2. CompletableFuture-Style Usage

Assuming an `AsyncRabbitTemplate` bean is properly configured for the project's Spring AMQP version and reply mechanism:

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.amqp.rabbit.AsyncRabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AsyncQuoteClient {
    private final AsyncRabbitTemplate asyncTemplate;

    public AsyncQuoteClient(AsyncRabbitTemplate asyncTemplate) {
        this.asyncTemplate = asyncTemplate;
    }

    public CompletableFuture<String> requestQuote(
            String productId) {

        // The converter and responder in this example are assumed
        // to return String to match the cast below.
        var rpcFuture = asyncTemplate.convertSendAndReceive(
                "quotes.exchange",
                "quote.request",
                productId);

        return rpcFuture.thenApply(reply -> (String) reply);
    }
}
```

This is a **usage pattern**: `var` allows using the actual return subtype (such as `RabbitConverterFuture`) in a version with a `CompletableFuture`-compatible API. If the converter returns a Map/DTO instead of a String, this cast will fail; configure converters, reply DTOs, and type conversion APIs to match your version.

To run in production, the application must:

- Configure the `AsyncRabbitTemplate` bean and reply container/direct-reply-to using a supported mechanism.
- Ensure the RPC responder sends replies using `replyTo`/`correlationId`.
- Choose compatible converters on both sides.
- Set a reply timeout and bound outstanding requests.
- Have matching queues/exchanges/bindings and permissions.

**Do not construct an `AsyncRabbitTemplate` bean by guessing constructors from examples of a different major version**. Check the Javadoc from your active BOM; request/reply containers, direct reply-to, and template lifecycle must match.

### 8.3. Migrating RPC ListenableFuture Callbacks

Legacy style:

```java
// Illustrates legacy API with ListenableFuture-compatible reply.
var future = asyncTemplate.convertSendAndReceive(
        "quotes.exchange", "quote.request", request);

future.addCallback(
        reply -> onReply(reply),
        error -> onTimeoutOrFailure(error));
```

Modern style:

```java
var future = asyncTemplate.convertSendAndReceive(
        "quotes.exchange", "quote.request", request);

future.whenComplete((reply, error) -> {
    if (error != null) {
        onTimeoutOrFailure(error);
    } else {
        onReply(reply);
    }
});
```

The legacy snippet illustrates **the style for versions with `addCallback`**; newer versions no longer have that method. Do not write code calling both `addCallback` and `whenComplete` on a future type where the method does not exist.

### 8.4. RPC Timeout vs. Confirm Timeout

- **Confirm timeout:** the broker has not confirmed the publish at the publisher boundary.
- **RPC reply timeout:** the caller has not received a response from the responder, even though the request may already have been delivered by the broker and the responder may have executed side effects.
- **Business deadline:** the workflow has expired by business rules; does not always mean the broker discarded the message.

If an RPC times out after the responder has committed but before the reply reaches the caller, retrying the request may **re-execute business logic**. For commands with side effects, use an **idempotency key**/inbox or limit request-reply to idempotent queries.

### 8.5. Cancellation Does Not Roll Back Broker Side Effects

`future.cancel(true)` or an HTTP client disconnect **does not retract a message already published to RabbitMQ**. Cancelling the future on the caller side stops the code from waiting for a reply, but the broker/responder may still process it. Never use cancellation as a guarantee that "the order was not created".

If a caller needs to cancel a business action, define an explicit **CancelCommand** with state/versioning and authorization, and handle race conditions when the original command has already committed.

## 9. @RabbitListener Returning CompletableFuture: When Does ACK Happen?

This is the **riskiest part during an upgrade**. With synchronous listeners, many applications use `AcknowledgeMode.AUTO`:

```java
@RabbitListener(queues = "orders.work")
public void handle(OrderCommand command) {
    orderService.applyOnceAndCommit(command);
    // Container AUTO typically ACKs after the method returns normally.
}
```

When switching to asynchronous processing, the code below is **wrong**:

```java
@RabbitListener(queues = "orders.work")
public void broken(OrderCommand command) {
    orderService.applyAsync(command); // Does not return the future.
    // void method returns early -> may ACK while work is still running.
}
```

The right way is to return a future **representing all the work**:

```java
@RabbitListener(queues = "orders.work")
public CompletableFuture<Void> handle(OrderCommand command) {
    return orderService.applyAsync(command);
}
```

In Spring AMQP versions **that support async listener return types**, the framework defers ACK/NACK until the future completes. Configuration, auto-setting `MANUAL` rules, and supported return types vary across releases; always **check the documentation of the exact Spring AMQP version you are using**. Do not assume every Spring AMQP 2.x version handles `CompletableFuture<?>` identically to Spring AMQP 3.x.

### 9.1. Manual Acknowledge Mode and Who Sends the ACK?

With an asynchronous return, the framework needs to hold the delivery until the future finishes. An explicit configuration:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncListenerConfig {

    @Bean("asyncOrderListenerFactory")
    SimpleRabbitListenerContainerFactory asyncOrderListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);

        return factory;
    }
}
```

**Note without contradiction:** in the async listener code in this lesson, `MANUAL` is the **container mode that allows the adapter to defer ACK**, while **the framework performs acknowledgment based on the future's outcome** for supported return types. Do not both return a `CompletableFuture` for framework ACK/NACK and manually call `Channel.basicAck` on the same delivery unless your API/version allows it and it is intentionally designed; double ACKs can cause channel errors.

For listeners that manually ACK via `Channel`, that is a **different** contract: the application must manage every success/failure branch and settlement timing. Do not mix the two models.

### 9.2. Transactions Must Live Inside the Awaited Flow

If work runs on another executor, `@Transactional` on the listener method does not automatically propagate the transaction to the new thread. Spring transactions are typically bound to the invocation thread/context.

Example cleanly separating two beans:

```java
public record OrderCommand(
        String eventId, String orderId, String action) {
}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransactionalOrderWorker {

    @Transactional
    public void applyOnceAndCommit(OrderCommand command) {
        // 1. Check idempotency key inside the same transaction.
        // 2. Validate business state/version.
        // 3. Write to database or outbox.
        // When the method finishes, the transaction proxy commits or throws.
    }
}
```

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

import org.springframework.stereotype.Service;

@Service
public class AsyncOrderService {
    private final TransactionalOrderWorker worker;
    private final Executor orderExecutor;

    public AsyncOrderService(
            TransactionalOrderWorker worker,
            Executor orderExecutor) {
        this.worker = worker;
        this.orderExecutor = orderExecutor;
    }

    public CompletableFuture<Void> applyAsync(OrderCommand command) {
        return CompletableFuture.runAsync(
                () -> worker.applyOnceAndCommit(command),
                orderExecutor);
    }
}
```

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AsyncOrderListener {
    private final AsyncOrderService service;

    public AsyncOrderListener(AsyncOrderService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "asyncOrderWorker",
            queues = "orders.work",
            containerFactory = "asyncOrderListenerFactory")
    public CompletableFuture<Void> onOrder(OrderCommand command) {
        return service.applyAsync(command);
    }
}
```

This is a **skeleton**: `orderExecutor` must be a concurrency-bounded bean with lifecycle management; `OrderCommand` needs a converter/validation matching the payload. `TransactionalOrderWorker` is a separate bean so `@Transactional` is invoked through the Spring proxy, avoiding self-invocation bugs.

**Do not use an unbounded `ForkJoinPool.commonPool()`** for thousands of potentially blocking DB/network tasks. The executor should have queue capacity, a rejection policy, and concurrency limits aligned with the DB pool. When task submission is rejected, the listener must complete exceptionally/throw so the broker has a retry path instead of a false ACK.

### 9.3. When the Future Succeeds

```text
Broker deliver
  -> listener returns an incomplete CompletableFuture
  -> executor processes / DB commits
  -> CompletableFuture completes normally
  -> adapter/container settles delivery per contract
```

If the worker sees that the event ID was already processed, it can finish normally **after verifying idempotency**, allowing the listener to ACK the duplicate safely without repeating side effects.

### 9.4. When the Future Fails

```text
Broker deliver
  -> listener returns CompletableFuture
  -> DB timeout / exception
  -> CompletableFuture completes exceptionally
  -> adapter/container handles negative outcome
  -> broker redelivery or DLQ per error policy
```

Transient errors can be retried, while poison messages should not requeue forever. Configuration of `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, retry interceptors/recoverers, DLX, and listener error handlers remains critical.

Do not write:

```java
@RabbitListener(queues = "orders.work",
        containerFactory = "asyncOrderListenerFactory")
public CompletableFuture<Void> unsafe(OrderCommand command) {
    return service.applyAsync(command)
            .exceptionally(error -> {
                log.error("DB failed", error);
                return null; // BUG: turns failure into normal completion.
            });
}
```

This is a dangerous migration bug: DB errors can be swallowed, causing the listener adapter to see a successful future and ACK even though the transaction never committed.

### 9.5. @SendTo and Async Replies

If the listener is also a **request/reply responder**:

```java
@RabbitListener(queues = "quotes.requests")
@SendTo
public CompletableFuture<QuoteReply> calculate(QuoteRequest request) {
    return quoteService.calculateAsync(request);
}
```

This illustrates the pattern: return a future holding the reply; the adapter can only send the reply once the future completes and the `replyTo`/`@SendTo` contract is valid. Verify the `@SendTo` import from Spring Messaging, exact return type, and converter against your version/framework configuration.

Whether an error should return a failure reply or NACK the original request is a **business decision**, not automatically the same behavior. Do not silently convert exceptions into a "null reply" to ACK a command when the responder fails.

## 10. CompletableFuture Already Completed Before the Listener Returns

A listener can return:

```java
return CompletableFuture.completedFuture(null);
```

This is appropriate **only when** the business work has genuinely completed synchronously beforehand. If you return a completed future just to "satisfy the API signature" while spawning a separate background job, the container will see completion too early.

Similarly:

```java
CompletableFuture<Void> future = new CompletableFuture<>();
executor.execute(() -> expensiveBusinessWork(command));

future.complete(null); // Wrong: did not wait for expensiveBusinessWork.
return future;
```

A better approach:

```java
return CompletableFuture.runAsync(
        () -> expensiveBusinessWork(command),
        executor);
```

Return **the exact stage genuinely tied to business completion**. For multi-step operations, use `thenCompose` or `allOf` deliberately, paying attention to ordering and transactions across steps.

## 11. Futures, Callbacks, and Timeouts: Four Distinct States

When an async call "has no response", classify it as follows:

| State | Future | Do We Know the Message Was Processed? | Action |
|---|---|---|---|
| Pending | Not yet complete | Not yet | Monitor deadline, pending count, metrics |
| Normal completion | Has a value | Only per that future's contract | Map outcome and proceed to next step |
| Exceptional completion | Has an error | Side effects might still have occurred | Error classification, retry/reconcile |
| Timeout | Caller timed out waiting | **Uncertain** whether broker/responder/DB finished | Mark UNKNOWN, check state |
| Cancellation | Caller stopped waiting | Does not roll back publish/side effects | If business cancel is needed, send explicit cancel command |

### 11.1. get(timeout) Does Not Make a Flow Asynchronous

```java
Quote quote = quoteFuture.get(5, TimeUnit.SECONDS);
```

`get` still blocks **the current thread** for up to 5 seconds. If called on a request thread or `@RabbitListener` thread, it can reduce throughput, hold prefetch/unacked slots, and create cross-queue wait loops.

When the public API is async, prefer returning `CompletionStage`:

```java
public CompletionStage<Quote> request(String productId) {
    return asyncQuoteClient.requestQuote(productId)
            .thenApply(this::validateQuote);
}
```

If a boundary forces blocking (e.g., a one-off CLI job), use a bounded timeout, handle `InterruptedException` properly, and avoid blocking the thread pool that runs callbacks of the awaited future itself.

### 11.2. Timeout Is Not a Definitive Publish Failure

With publish confirms, a timeout can occur **after the broker has persisted the message but before the ACK reaches the producer**. Blindly resending can create duplicates. Solutions:

- Use a stable **eventId** across attempts.
- Store an outbox row and publish attempt state.
- Only mark the outbox done upon appropriate confirmation evidence.
- For UNKNOWN results, retry idempotently by design.
- Consumers must check for duplicates inside a transaction.
- Measure stale/pending futures to detect connection and broker issues.

### 11.3. Do Not Lose the Root Cause When Unwrapping

`CompletableFuture` can wrap errors in `CompletionException`; `Future.get()` can wrap them in `ExecutionException`. When logging/classifying, unwrap the cause chain cleanly:

```java
static Throwable rootCause(Throwable error) {
    Throwable current = error;
    while (current.getCause() != null
            && (current instanceof
                    java.util.concurrent.CompletionException
                || current instanceof
                    java.util.concurrent.ExecutionException)) {
        current = current.getCause();
    }
    return current;
}
```

Do not strip stack traces/causes and replace everything with `IllegalStateException("Failed")`; doing so makes it hard to distinguish conversion, timeout, auth, DB, or broker errors. However, do not log raw payloads or credentials if an exception contains sensitive data.

## 12. Threading: Where Do Callbacks Run?

A subtle shift when moving from framework callbacks to Java `CompletableFuture` is **which thread executes continuations**.

- `whenComplete(...)` may run on the thread completing the future, or immediately on the registering thread if the future is already completed; never assume it always runs on the HTTP request thread.
- `whenCompleteAsync(...)`/`thenApplyAsync(...)` may run on the common pool if no executor is provided. For DB/API tasks, the common pool is not a safe default.
- `@Transactional`, MDC logging context, security context, and tracing scopes **do not automatically propagate** across threads.
- A long-running callback on the client's confirm thread can delay processing other confirmations if you block for too long.

### 12.1. Use an Explicit Executor for Business Continuations

```java
CompletionStage<Receipt> receipt =
        paymentFuture.thenComposeAsync(
                this::writeLedgerAsync, businessExecutor);
```

`businessExecutor` must be a managed executor with bounded workers/queue capacity, graceful shutdown, and metrics. With Reactor, use an appropriate scheduler and verify context propagation similarly.

**Do not call `Thread.sleep` or blocking DB queries inside a publisher confirm callback**. Ideally, perform a lightweight state update or enqueue a backpressure-bounded task so the connection/callback thread is released promptly.

### 12.2. Context Propagation Does Not Happen Automatically

For example:

```text
HTTP thread:
  traceId = abc
  tenant = tenant-1
  SecurityContext initialized

CompletableFuture continuation:
  Different thread
  traceId may be missing
  SecurityContext may be missing
```

If downstream code needs tenant or authorization info, **do not** rely solely on accidentally inherited thread-local context. Pass trusted identity via parameters/context and use Micrometer Context Propagation or a tested framework mechanism to transfer trace/security context when appropriate.

Do not copy entire security tokens into message headers or logs just to keep correlation; apply data minimization and authorization at the consumer.

## 13. Backpressure: Going Async Does Not Mean Unlimited Load

A broken migration:

```java
for (OrderEvent event : millionsOfEvents) {
    publisher.publish(event.id(), event.json());
    // No waiting, no bound on in-flight futures.
}
```

The producer can create millions of futures, payload buffers, correlation states, and socket writes while the broker/DB cannot keep up.

### 13.1. Bounding Pending Confirms

Concept:

```java
Semaphore inFlight = new Semaphore(200);

// Reserve capacity before publishing.
inFlight.acquire();
try {
    CompletionStage<PublishOutcome> stage =
            publisher.publish(eventId, payloadJson);

    stage.whenComplete((outcome, error) -> {
        try {
            recordPublishOutcome(outcome, error);
        } finally {
            inFlight.release();
        }
    });
} catch (RuntimeException ex) {
    inFlight.release();
    throw ex;
}
```

This is a **conceptual throttling pattern**. Threads hitting `InterruptedException` on `acquire()` must handle interruption per contract. In production, timeouts, shutdown, callbacks that never fire, or failures in `recordPublishOutcome` must be handled so permits never leak; consider a bounded dispatcher/outbox relay, pending state storage, and a dedicated scheduler. Do not use this snippet verbatim without analyzing every completion path.

### 13.2. Async Listeners Are Still Bounded by Prefetch

If there are 4 consumers with prefetch 10, the broker can grant a window of about 40 unacked deliveries to that pod. With an async `@RabbitListener`, a delivery whose future has not completed still holds a pending ACK.

If DB futures stall, `unacked` can stay high even though the listener method returned. **Do not raise prefetch indefinitely to mask handler latency**; bound the executor queue, DB pool, and number of concurrent async tasks.

### 13.3. Batches and Fan-Out

If one event creates two publish futures to two exchanges:

```java
CompletionStage<PublishOutcome> billing =
        publisher.publish(eventId, billingJson);
CompletionStage<PublishOutcome> risk =
        riskPublisher.publish(eventId, riskJson);
```

Do not use `billing` completion to mark the **entire event** as sent to both destinations. Track results **per destination**; with `allOf`/`thenCombine`, inspect each branch's outcome, including returns/NACKs/timeouts. Two broker publishes are not an atomic transaction. When reliability is required, use a **per-destination transactional outbox** and idempotent consumers.

## 14. Error Compatibility When Moving a Listener from Sync to Async

| Before Migration | Broken Post-Migration | Consequence |
|---|---|---|
| Sync listener throws on DB failure | Future `exceptionally(error -> null)` | Framework may ACK the error |
| DB commit on listener thread | Runs `supplyAsync` while `@Transactional` is only on the listener | Transaction does not apply to execution thread |
| ACK after sync callback | `void` listener calls async method and returns | Premature ACK |
| Consumer prefetch 10 | Async tasks on unbounded executor queue | Heap/threads/DB pool exhausted |
| Retry interceptor handles sync throw | Async future fails on another thread | Retry/error policy may differ; must test |
| `@SendTo` sync reply | Future completes but reply object fails conversion | RPC caller times out or reply fails |
| One event per transaction | Async fan-out of two independent DB ops | Atomicity is lost |
| Metrics callback only logs | `whenComplete` throws exception | Result future can be turned into failure |

### 14.1. How Should Listener Exceptions Be Classified?

Distinguish between:

- **Permanent input error:** malformed JSON, unsupported schema/version, unrecoverable business validation failure; reject without requeue and route to DLQ.
- **Transient infrastructure error:** DB timeout, API 503, broker reconnect; bounded retry with backoff.
- **Unknown outcome:** remote side effect may have occurred before timeout; check state by idempotency key before retrying.
- **Duplicate event:** business state already committed earlier; treat as success and ACK.
- **Programming error:** Java bug/NPE; alert + DLQ/quarantine after retry policy, no infinite hot-loop.

An exceptionally completed future must be handled properly by the adapter/container and error policy. **Do not assume every exception requeues or every exception goes to the DLQ by default**, since `defaultRequeueRejected`, retry advice/recoverers, and DLX can alter the path.

### 14.2. Retrying Is Not "Re-Running the Old Future"

Once a future has completed exceptionally, calling `future.get()`/`whenComplete` again **does not re-run the work from scratch**. Retrying requires creating **a new attempt** (per policy) via the send/process function, using a stable event ID and attempt limit.

Similarly, `CompletableFuture.exceptionallyCompose` (if supported by your Java version) helps compose a fallback stage, but does not inherently know whether a message should be retried. A retry policy needs attempt counts, timeout/backoff, error classification, idempotency, and observability.

## 15. Compatibility Checklist: Legacy to Modern Spring AMQP

### 15.1. Audit Call Sites

Search in **your project code** for these patterns:

```text
ListenableFuture
addCallback(
SuccessCallback
FailureCallback
AsyncRabbitTemplate
RabbitConverterFuture
RabbitMessageFuture
CorrelationData.getFuture()
ConfirmCallback
ReturnsCallback
@RabbitListener
CompletableFuture
Mono
Future.get(
Thread.sleep(
@SendTo
AcknowledgeMode.MANUAL
Channel.basicAck(
```

This is a **self-audit checklist for your project**, not an instruction for workers to expand scope and read unrelated repositories/files. In training pipelines, the list helps learners know what to search when accessing their own code.

### 15.2. Change Review Matrix

| Item | Migration Question |
|---|---|
| Dependency | Has the Spring Boot BOM locked compatible Spring AMQP modules? |
| JDK | Does the Java baseline support the `CompletableFuture` methods in use? |
| Import | Is `ListenableFuture` Spring or Guava? What type does the new method return? |
| Callback | Does success/failure mapping preserve original business logic? |
| Confirm | Are correlated confirms and per-publish correlation used? |
| Return | Is mandatory return detection preserved when switching callbacks to futures? |
| Timeout | Is timeout classified as `UNKNOWN` rather than `FAILED_NOT_SENT`? |
| RPC | Does the future return a **reply** or a publisher confirm? Are reply converters compatible? |
| Async listener | Does the adapter support `CompletableFuture`/`Mono` in this version? |
| Ack mode | Framework or application ACK? Is there any double ACK or premature ACK? |
| Exception | Do failed futures propagate to listener error handling? |
| Transaction | Does DB commit occur on the right thread/proxy/transaction? |
| Executor | Does it have a bounded queue, graceful shutdown, and metrics? |
| Observability | Are attempt ID and business event ID separated? |
| Integration | Have confirm/return/reply/consumer ACK been tested against a real broker? |
| Rollback | Can code/DB schema/queue contracts roll back during the transition? |

### 15.3. Do Not Change Everything at Once

A low-risk plan:

1. **Baseline:** measure producer confirms, consumer ACKs, reply timeouts, redeliveries, DLQs, DB commits, and SLOs.
2. **Compatibility layer:** wrap legacy async APIs behind an application-owned interface (e.g., `CompletionStage<PublishOutcome>`) instead of coupling services to framework subtypes.
3. **Adapter implementation:** migrate publisher confirm code separately first, keeping exchanges/queues/bindings/contracts unchanged.
4. **RPC migration:** migrate request/reply futures with tests for timeouts, reply conversion, and correlation.
5. **Listener migration:** switch slow-I/O listeners to `CompletableFuture` where supported, safeguarding ACKs and transactions.
6. **Bounded concurrency:** size executors, prefetch, error policies, and DB pools to real capacity.
7. **Integration:** test unroutable returns, broker NACK/connection loss, reply timeouts, consumer crashes before ACK, and duplicates.
8. **Canary:** deploy to a few instances; compare metrics and business state against baseline.
9. **Ramp:** increase traffic while monitoring DLQ/redeliveries/pending futures and p95/p99 latency.
10. **Rollback readiness:** save prior configs and contracts; preserve a return path if issues occur.

## 16. Writing Abstractions to Reduce Coupling to Future Types

Instead of passing `CorrelationData` or `RabbitConverterFuture` directly across business service layers, define a dedicated port:

```java
import java.util.concurrent.CompletionStage;

public interface BusinessEventPublisher {

    CompletionStage<PublishReceipt> publish(
            BusinessEvent event);
}
```

```java
public record PublishReceipt(
        String eventId,
        String destination,
        PublishStatus status,
        String detail) {
}

public enum PublishStatus {
    CONFIRMED,
    UNROUTABLE,
    NACKED,
    UNKNOWN
}

public record BusinessEvent(
        String eventId, String type, String json) {
}
```

A `RabbitTemplate` adapter implements the port:

```text
Application service
   -> BusinessEventPublisher (CompletionStage<PublishReceipt>)
   -> RabbitTemplate adapter
   -> CorrelationData / publisher confirms / returns
```

When upgrading Spring AMQP, update the adapter and its tests without forcing the entire domain to handle `CorrelationData`, `ReturnedMessage`, or `RabbitConverterFuture`. The domain uses clear outcomes to decide outbox retries, while the transport adapter owns the mapping.

**Do not hide `UNKNOWN`:** if the port returns a boolean `true/false`, it becomes very hard to distinguish returns, broker NACKs, synchronous exceptions, and timeouts. Use an enum plus safe metadata to support incident reconciliation.

## 17. Testing Migrations with Controllable CompletableFutures

### 17.1. Unit Testing Publisher Confirms Without a Broker

Mockito can capture `CorrelationData` and **manually complete the future** in a test. This verifies application outcome mapping, not actual broker confirms.

Assuming `FutureOrderPublisher` from Section 6:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

class FutureOrderPublisherTest {

    @Test
    void mapsPublisherAckToConfirmedButNotConsumed() {
        RabbitTemplate template = mock(RabbitTemplate.class);
        FutureOrderPublisher publisher =
                new FutureOrderPublisher(template);

        var stage = publisher.publish("evt-1", "{\"id\":\"evt-1\"}");
        var result = stage.toCompletableFuture();

        ArgumentCaptor<CorrelationData> captor =
                ArgumentCaptor.forClass(CorrelationData.class);

        verify(template).send(
                eq("orders.events"),
                eq("order.created"),
                any(Message.class),
                captor.capture());

        assertFalse(result.isDone());

        CorrelationData correlation = captor.getValue();
        correlation.getFuture().complete(
                new CorrelationData.Confirm(true, null));

        assertEquals(PublishOutcome.CONFIRMED_NOT_RETURNED,
                result.join());
    }

    @Test
    void mapsPublisherNackToFailure() {
        RabbitTemplate template = mock(RabbitTemplate.class);
        FutureOrderPublisher publisher =
                new FutureOrderPublisher(template);

        var result = publisher.publish("evt-2", "{}")
                .toCompletableFuture();

        ArgumentCaptor<CorrelationData> captor =
                ArgumentCaptor.forClass(CorrelationData.class);

        verify(template).send(
                eq("orders.events"),
                eq("order.created"),
                any(Message.class),
                captor.capture());

        captor.getValue().getFuture().complete(
                new CorrelationData.Confirm(false, "test nack"));

        assertEquals(PublishOutcome.BROKER_NACK, result.join());
    }
}
```

In a unit test, `RabbitTemplate` is mocked so `send` sends nothing over the network; the future only completes when the test explicitly calls `complete(...)`. If the `CorrelationData.Confirm`/`getFuture()` API differs on your target version, update per that version's Javadoc.

### 17.2. Testing That Callbacks Do Not Lose Exceptions

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import org.junit.jupiter.api.Test;

class CallbackMigrationTest {

    @Test
    void whenCompleteDoesNotSwallowError() {
        CompletableFuture<String> source = new CompletableFuture<>();

        CompletableFuture<String> observed =
                source.whenComplete((result, error) -> {
                    // Record metrics/logs only; do not recover the error.
                });

        source.completeExceptionally(
                new IllegalStateException("db unavailable"));

        assertThrows(CompletionException.class, observed::join);
    }

    @Test
    void exceptionallyCanTurnFailureIntoSuccess() {
        CompletableFuture<Void> failed =
                CompletableFuture.failedFuture(
                        new IllegalStateException("db unavailable"));

        CompletableFuture<Void> mistakenlyRecovered =
                failed.exceptionally(error -> null);

        assertDoesNotThrow(mistakenlyRecovered::join);

        // Illustrates the risk: the future has become a normal completion.
    }
}
```

This is a **unit test for Java Future semantics**; it does not prove RabbitMQ ACKed/NACKed anything. However, it catches a critical regression early when replacing callbacks/error handling.

### 17.3. Testing That Async Listeners Return the Right Future

Example mocking the service to return a controllable future:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.Test;

class AsyncOrderListenerUnitTest {

    @Test
    void listenerReturnsTheActualBusinessFuture() {
        AsyncOrderService service = mock(AsyncOrderService.class);
        AsyncOrderListener listener = new AsyncOrderListener(service);
        OrderCommand command =
                new OrderCommand("evt-3", "order-1", "CREATE");

        CompletableFuture<Void> pending = new CompletableFuture<>();
        when(service.applyAsync(command)).thenReturn(pending);

        CompletableFuture<Void> returned = listener.onOrder(command);

        assertSame(pending, returned);
        assertFalse(returned.isDone());

        pending.complete(null);
        assertTrue(returned.isDone());
    }
}
```

A unit test only proves that the listener **returns the right stage**. To verify **that ACK waits for future completion** and negative outcomes are handled properly, you must run an integration test with the listener container and a real RabbitMQ broker.

## 18. Integration Tests: Verifying ACK Does Not Happen Early

A real RabbitMQ test should use a listener/callback with controllable completion:

```mermaid
sequenceDiagram
    autonumber
    participant T as Test thread
    participant Q as RabbitMQ queue
    participant L as Async @RabbitListener
    participant F as Controllable Future
    T->>Q: Publish eventId=evt-100
    Q->>L: Deliver
    L->>F: Return pending future
    Note over Q,L: Delivery is still not settled successfully
    T->>Q: Query unacked/consumer state
    T->>F: complete(null)
    F-->>L: Normal completion
    L-->>Q: ACK via framework/adapter
    T->>Q: Assert unacked decreased
```

A test plan:

1. Use a dedicated test broker, real exchange/queue/binding, `prefetch=1`, and a single consumer for clear reasoning.
2. Publish an event with a unique `eventId`.
3. Have the listener return an incomplete `CompletableFuture<Void>`.
4. Wait until **delivery has occurred** using a latch/metrics; assert `unacked=1` and DB has not committed.
5. Complete the future normally **after** creating the business result; wait for broker ACK and verify `unacked=0`.
6. Repeat with `completeExceptionally(...)`; verify reject/requeue/DLQ per policy.
7. Kill the consumer between DB commit and ACK; restart and verify idempotency prevents duplicate side effects.
8. Test shutdown/scale-in while a future is pending to verify redelivery, timeouts, and cleanup.
9. Test future timeout and connection loss so UNKNOWN is not conflated with failed-not-sent.
10. Cross-check RabbitMQ metrics/consumer logs and DB state instead of looking at a single snapshot.

`TestRabbitTemplate` can invoke listeners directly without a broker, but **does not simulate real exchanges/bindings/confirms/consumer ACKs**. Testing ACK timing and DLQ behavior requires integration tests.

### 18.1. Do Not Use Thread.sleep as an Oracle

```java
Thread.sleep(300);
assertEquals(1, queueUnacked);
```

This is flaky under slow CI, varying broker/network speeds, or timing differences. Use Awaitility or bounded-timeout polling, and ensure the queue is cleaned up after tests so other suites are unaffected.

### 18.2. Data to Preserve When Comparing Old and New Versions

- Publish attempts, confirmed ACK/NACK, returns, and timeout counts.
- RPC requests, replies, reply timeouts, and late replies.
- Listener delivery/ACK/requeue/DLQ counts and duplicate rates.
- DB unique commit counts and transaction failures.
- Time from event creation to business commit at p50/p95/p99.
- Pending future counts, executor queue depth, and rejected tasks.
- Connection/channel counts, consumer readiness, and resource alarms.

If the new version has fewer error logs while DLQ depth rises, that is not an improvement; errors may simply be routed differently or swallowed in a stage.

## 19. Request/Reply, @RabbitListener, Publisher Confirms: Decision Table

| Scenario | Primary API | Appropriate Async Type | Success Condition |
|---|---|---|---|
| Producer only fires send | `RabbitTemplate.send` | No reply future needed | Does not throw synchronously; **not** yet broker-guaranteed |
| Producer needs broker confirmation | `CorrelationData.getFuture()` | `CompletableFuture<Confirm>` and outcome mapping | Confirm ACK and return checked |
| Producer must be sure it reached a queue | Confirm + mandatory returns + topology contract | `CompletionStage<PublishReceipt>` | ACK and not returned **plus** topology/observability checks |
| RPC caller awaits responder result | `AsyncRabbitTemplate` | Version-appropriate / `CompletableFuture`-compatible reply future | Reply received with matching correlation and contract |
| Consumer processes synchronously | `@RabbitListener void/DTO` | Not needed | Method finishes after DB commit |
| Consumer processes asynchronously | `@RabbitListener CompletableFuture<?>` | Future representing all business work | Future completes normally after commit |
| Consumer replies asynchronously | `@RabbitListener` + `@SendTo` or reply-to header | Future holding the reply | Business work + reply contract complete properly |
| Consumer manually ACKs | `AcknowledgeMode.MANUAL` + `Channel` | App-owned settlement | Proper ACK/NACK per delivery; no double ACK |
| Reactive consumer | `Mono<?>` if supported by version | Reactor type | Publisher completion/failure handled by adapter |

**Remember:** "received a reply" differs from "broker confirmed publish", and "listener future succeeded" differs from "consumer ACK observed by broker" if a failure window remains between the two points.

## 20. Anti-Patterns to Check in Migrated Code

### Anti-Pattern 1 — Blocking to Avoid Changing Public APIs

```java
public Quote quote(String productId) {
    return asyncClient.requestQuote(productId).join();
}
```

This is a **blocking** boundary. It may be acceptable in a synchronous batch job with timeouts/concurrency bounds, but should not be called an async migration. On listener or Netty request threads, it can degrade throughput or cause deadlocks.

### Anti-Pattern 2 — Calling whenComplete and Returning the Wrong Source Stage

```java
CompletableFuture<Void> business = applyAsync(command);

business.whenComplete((v, e) -> updateMandatoryAudit(e));

// If audit is a mandatory part of the work,
// returning business does not wait for the audit stage to finish.
return business;
```

If `updateMandatoryAudit` must finish before ACK, return the derived stage `business.whenComplete(...)` or an appropriate `thenCompose`/transactional outbox. If auditing is only best-effort observability, keep the side effect isolated and catch exceptions as shown in Section 7.

### Anti-Pattern 3 — Completing Immediately After Scheduling

```java
CompletableFuture<Void> result = new CompletableFuture<>();
executor.execute(() -> process(command));
result.complete(null); // Future succeeds before process finishes.
return result;
```

This creates a **premature ACK** path in an async listener.

### Anti-Pattern 4 — Exceptional Fallback Returning null

```java
return process(command).exceptionally(error -> null);
```

If failure requires NACK/retry, this code turns errors into success.

### Anti-Pattern 5 — Retrying the Future Object Instead of the Operation

```java
for (int attempt = 0; attempt < 3; attempt++) {
    try { return failedFuture.join(); }
    catch (Exception ex) { /* loop */ }
}
```

Re-joining the same failed future will not re-run the operation. Retrying must **invoke a new operation/future** with backoff, deadlines, and idempotency.

### Anti-Pattern 6 — Unbounded In-Flight Work

```java
events.forEach(e -> templatePublisher.publish(e));
```

When the publisher slows down, futures/payloads can grow without bound. Use a bounded dispatcher/outbox relay.

### Anti-Pattern 7 — Completing the Future on Publisher Confirm and Deleting the Entire Workflow Outbox

One publish confirm does not prove the consumer processed the event or that other destinations received it. An outbox can mark **publish confirmed for a destination** per contract, while the business saga still tracks its own state.

### Anti-Pattern 8 — Confusing Rabbit ACK with HTTP 202

An HTTP API returning `202 Accepted` may only mean the request was accepted into a queue. It does not replace publisher confirms or consumer DB commits. Define SLAs clearly and return a correlation ID for status queries.

## 21. Version- and Contract-Driven Rollout Plan

### 21.1. Pre-Upgrade Baseline

Record a sheet with these fields:

```text
Runtime:
  Java:
  Spring Boot:
  Spring Framework:
  Spring AMQP:
  RabbitMQ Java Client:
  RabbitMQ Server:
  Reactor (if any):

APIs:
  ListenableFuture call sites:
  CompletableFuture call sites:
  AsyncRabbitTemplate usages:
  ConfirmCallback / ReturnsCallback:
  @RabbitListener async methods:
  ack mode / retry policy:
  RPC reply timeout:

Measurements:
  Publish ACK / NACK / returned / timeout rates:
  Listener ACK / requeue / DLQ:
  Unique business commits:
  DB transaction p99:
  Pending future count:
```

Only change dependencies and code after capturing the baseline. If the application lacks observability, add metrics in an **independent** step first so regressions can be isolated.

### 21.2. Staging Upgrade

- Compile and unit-test all new future signatures.
- Test `CorrelationData.getFuture()` with controllable futures and a real RabbitMQ broker.
- Test unroutable returns with `mandatory=true`.
- Test successful RPC, RPC timeout, late reply, and responder exceptions.
- Test async listener success/exception and ACK timing with a real RabbitMQ broker.
- Test redelivery after a crash between DB commit and ACK.
- Test context propagation, executor saturation, and graceful shutdown.
- Test routing across existing exchanges/queues/bindings unchanged by the refactor.

### 21.3. Production Canary

Limit to a subset of pods/traffic or a separate queue if supported by the architecture. Watch:

- Unexpected publisher returns or confirm timeouts.
- Growing pending/in-flight futures.
- Listener `unacked` not draining.
- Increasing retry/DLQ/duplicate rates.
- Dropping DB applied-event rates.
- RPC replies timing out while requests still arrive.
- Rising CPU/threads/executor queues from blocking callbacks.

If those metrics exceed thresholds, roll back version/traffic per runbook, but never purge queues or change event IDs. A rollback can cause old and new event/schema versions to run concurrently, requiring backward/forward message schema compatibility.

## 22. Hands-On Exercises

### Exercise 1 — Identify the Exact Future Type

Given a sample codebase containing `Future`, Spring `ListenableFuture`, and `CompletableFuture`, build a table of imports, return types, and where each future actually completes. Distinguish Spring `ListenableFuture` from Guava `ListenableFuture`.

**Outcome:** do not migrate solely by search-and-replacing method names.

### Exercise 2 — From addCallback to whenComplete

Write two unit tests: callback invoked on success and on exception. Ensure the future derived from `whenComplete` still fails when upstream fails.

**Outcome:** errors are not swallowed.

### Exercise 3 — whenComplete vs. handle vs. exceptionally

Create `CompletableFuture.failedFuture(new IllegalStateException(...))`. Observe the results of all three operators. Demonstrate how `exceptionally(error -> null)` turns a failed future into a normal completion.

**Outcome:** articulate the risk of premature ACK in listeners.

### Exercise 4 — thenApply and thenCompose

Use two mock operations `loadOrderAsync` and `chargeAsync`. Compare the return types of `thenApply(chargeAsync)` and `thenCompose(chargeAsync)`.

**Outcome:** the final future only completes once charging finishes.

### Exercise 5 — CorrelationData Publisher Confirm

Create `FutureOrderPublisher` and use Mockito to capture `CorrelationData`. Complete the future with ACK and NACK, asserting the outcome for each case.

**Outcome:** do not use `RabbitTemplate.send` returning as broker success.

### Exercise 6 — Confirm ACK Yet Returned

Provision a direct exchange/queue/binding in a test RabbitMQ instance with mandatory/returns enabled. Publish with a mismatched routing key. Observe confirm ACK and the returned message on `CorrelationData`.

**Outcome:** distinguish confirmed from routed.

### Exercise 7 — Publish Timeout as UNKNOWN

Simulate confirm delayed beyond the deadline. Ensure publish state **is not marked definitively unsent**; retry with the same event ID and verify consumer idempotency.

**Outcome:** no duplicate side effects under network failure.

### Exercise 8 — AsyncRabbitTemplate Reply

Create an RPC responder returning a String/DTO with a matching converter and call it using `AsyncRabbitTemplate` request/reply futures. Test successful reply, timeout, and responder error.

**Outcome:** distinguish the reply future from the publisher confirm future.

### Exercise 9 — Fire-and-Forget void Listener

Write a `void` listener that calls an async method and returns. Record listener return time, business commit time, and broker ACK time in an integration test.

**Outcome:** reproduce the risk of ACK before commit.

### Exercise 10 — Listener Returning CompletableFuture

Change the listener from Exercise 9 to return a `CompletableFuture<Void>` supported by your adapter version. Keep the future pending for several seconds and observe `unacked`; complete it after DB commit.

**Outcome:** ACK occurs upon future completion, not when the listener method returns.

### Exercise 11 — Failed Future and Retry/DLQ

Make the async listener future complete exceptionally for a DB timeout and then for an unrecoverable schema error. Verify bounded retries, backoff, DLQ routing, and no accidental success ACK.

**Outcome:** errors are classified properly without infinite requeuing.

### Exercise 12 — @Transactional and Async Threads

Put `@Transactional` on a listener method and run DB updates via `runAsync`; observe transaction boundaries. Move the business logic to a separate `TransactionalOrderWorker` bean proxied by Spring.

**Outcome:** commits happen on the execution thread inside the proper transaction, and the future does not succeed before commit.

### Exercise 13 — Bounding Executors and Pending Futures

Simulate slow broker confirmations and event bursts. Compare heap/pending futures before and after using a bounded dispatcher; test exceptions/cancellations/timeouts to verify permits do not leak.

**Outcome:** async does not mean unlimited concurrency.

### Exercise 14 — Async RPC Cancellation

Cancel a request/reply future on the caller after the request is published. Observe that the responder may still process it. Design an idempotency key or formal cancel command.

**Outcome:** cancelling a future does not roll back the broker.

### Exercise 15 — Metrics and Thread Context

Attach a trace/event ID on the request thread and use `thenComposeAsync` on a dedicated executor. Verify trace context is not preserved automatically, and apply context propagation properly. Do not use event ID as a Prometheus label.

**Outcome:** traces propagate across threads without causing high cardinality.

### Exercise 16 — Canaries and Rollback

Create a migration checklist from `ListenableFuture`/`ConfirmCallback` to `CompletableFuture`/`CorrelationData` and async listeners, specifying three metrics to monitor, one rollback condition, and one mandatory duplicate test.

**Outcome:** a **verifiable** and **reversible** upgrade plan, not just a clean compile.

## 23. Self-Check Questions

1. How do `java.util.concurrent.Future` and `CompletableFuture` differ in composition capabilities?
2. Which package distinguishes Spring `ListenableFuture` from Guava `ListenableFuture`?
3. Why can you not replace `addCallback` with `whenComplete` without checking how exceptions are handled?
4. How do `whenComplete`, `handle`, and `exceptionally` affect the outcome?
5. How do `thenApply` and `thenCompose` differ when a callback returns a new future?
6. At what boundary does `CorrelationData`'s publisher confirm future complete?
7. How does `CorrelationData.getReturned()` differ in meaning from `confirm.isAck()`?
8. Why can a publisher confirm ACK appear alongside an unroutable return?
9. Does a timeout waiting for confirm prove the message never reached the broker?
10. Why is the `AsyncRabbitTemplate.convertSendAndReceive` future not a consumer ACK?
11. Does an RPC reply timeout guarantee the responder has not processed the command?
12. Does cancelling an RPC future automatically cancel the message in RabbitMQ?
13. If `@RabbitListener void` calls an async method and returns, when can ACK occur?
14. When a listener returns `CompletableFuture<Void>`, when does the adapter learn the business outcome?
15. Why should you not call `basicAck` manually again when the framework manages ACKs via async return?
16. Does `@Transactional` on the listener thread automatically apply to a future running on a worker thread?
17. Why is `exceptionally(error -> null)` dangerous for ACK/NACK?
18. Once a future has completed exceptionally, does calling `get()` again retry the operation?
19. Is `CompletableFuture.join()` nonblocking?
20. How can a `whenComplete` callback that throws an error affect the derived future?
21. What problems can raising async concurrency and prefetch together cause for the DB?
22. Why must you separate business event IDs from publish attempt IDs?
23. Can you use Mockito alone to prove consumer ACK happens after future completion?
24. What real-broker test is most critical before shipping a new async listener to production?
25. Why must future completion never be assumed to mean end-to-end exactly-once delivery?

## Key Takeaways

- **There is no single "RabbitMQ future":** publisher confirms, RPC replies, and async listener returns have **different success boundaries**.
- When migrating `ListenableFuture.addCallback` to `CompletableFuture`, choose `whenComplete`/`handle`/`thenCompose` by semantics; avoid `exceptionally(error -> null)` turning errors into success.
- For **`RabbitTemplate` publisher confirms**, use `CorrelationData.getFuture()` and check both `confirm.isAck()` and `getReturned()`; ACK only means the broker confirmed receipt, not that the queue/consumer/DB finished.
- For **`AsyncRabbitTemplate`**, the future typically represents the **RPC reply**; caller timeout/cancel does not roll back side effects on the responder.
- For **`@RabbitListener` returning `CompletableFuture`**, the future must represent **all work through DB commit**; configure manual ACK semantics per your exact adapter version and avoid double ACKs.
- **Executors, transactions, context propagation, timeouts, and in-flight limits** are part of the migration, not "later optimizations".
- **Redelivery can occur in the crash window between DB commit and ACK**; stable event IDs, outbox/inbox, idempotency, and bounded retry/DLQ remain essential.
- Safe upgrades require **BOM-aligned compilation, controllable-future unit tests, broker integration tests, canary metrics, and a rollback plan**.

## References

- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — RabbitTemplate, Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [Spring AMQP — Async Consumer and Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html)
- [Spring Framework — Asynchronous Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Java SE — CompletableFuture API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Direct Reply-to](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
