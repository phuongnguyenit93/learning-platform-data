# Cross-Checking Default Changes in Containers, Prefetch, and Error Handling

Upgrading **Spring AMQP** can leave an application compiling and connecting to RabbitMQ normally while **changing message consumption behavior**: unacked deliveries climb, listeners run on different thread types, batching/retries behave differently than before, or failed messages move to dead-lettering instead of being requeued. The most dangerous changes never show up in business code: they come from **listener container defaults**, **framework version**, **Spring Boot auto-configuration**, and sometimes **the RabbitMQ broker itself**.

This lesson belongs to the **Upgrades and Compatibility** chapter of the **SPRING_AMQP** module, covering RabbitMQ integration with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, delivery confirmations, retries, dead-lettering, transactions, and system observability. The focus is not "how to bump the version so it compiles", but **cross-checking the message-processing contract before and after an upgrade**.

After this lesson, you will be able to:

- Establish a **baseline of current behavior** before updating Spring AMQP/Spring Boot and the RabbitMQ Java client.
- Distinguish `SimpleMessageListenerContainer` (SMLC) from `DirectMessageListenerContainer` (DMLC), as well as properties that **cannot be mapped 1:1**.
- Understand the historic shift of **default prefetch from 1 to 250 starting in Spring AMQP 2.0** and its impact on memory, fairness, ordering, ACKs, and redelivery.
- Evaluate `AcknowledgeMode.AUTO`, `MANUAL`, `NONE`, `defaultRequeueRejected`, `ConditionalRejectingErrorHandler`, `x-death`, conversion errors, and async listeners.
- Write **integration tests against a real RabbitMQ broker** to catch behavioral changes before rollout.
- Build an evidence-based **compatibility matrix** and rollback runbook rather than relying on assumptions from a different version's documentation.

> **Scope:** Primary configuration examples use Java 17+, Spring Boot 3.x, and Spring AMQP 3.2.x. The lesson also highlights historical milestones from 1.x/2.x and key areas to address when moving to Spring AMQP 4.x. Use a Spring Boot-managed BOM or a vendor-supported dependency combination; **never mix 3.x and 4.x artifacts by intuition**. Examples are not build/QA outputs; compilation and testing against your target version must occur during implementation and verification.

## 1. "Default Values" Come from Four Different Layers

Never ask broadly "What is Spring AMQP's default?" without specifying **version and configuration location**.

```text
                          @RabbitListener method
                                   |
                         Annotation overrides
                         id, ackMode, concurrency,
                         autoStartup, containerFactory
                                   |
                                   v
                  RabbitListenerContainerFactory bean
                           Simple or Direct
                                   |
                      Spring Boot auto-configuration
                        / user-defined @Bean
                                   |
                   Framework container class defaults
                                   |
                        RabbitMQ Java client
                                   |
                         RabbitMQ broker
                 queue type, prefetch semantics, DLX,
                    delivery limit, permissions
```

**Four layers to inspect:**

1. **Spring AMQP framework:** Container classes define default prefetch, error handlers, recovery, shutdown, and supported properties.
2. **Spring Boot:** Auto-configuration selects the container type, binds `spring.rabbitmq.listener.*` keys, and may apply beans/customizers. Do not assume Boot auto-config automatically applies in full to an application-defined custom factory.
3. **Application:** `@RabbitListener` can override the factory via `containerFactory`, `ackMode`, `autoStartup`, or `concurrency`; a `BeanPostProcessor`/`ContainerCustomizer` can also alter effective settings.
4. **Broker:** RabbitMQ enforces how prefetch applies to consumers, requeuing, dead-lettering, and quorum queue policies. Upgrading the broker is a separate axis of change from upgrading Spring AMQP.

Therefore, **a configuration key absent from YAML does not prove its effective value is an immutable constant across releases**.

### 1.1. The Real Contract to Protect

A "consumer contract" is more than a method signature:

| Contract Component | Pre-Upgrade Example | Why Cross-Check? |
|---|---|---|
| Queue and broker/vhost | `orders.work` on vhost `/orders` | Wrong factory/vhost consumes a different queue or fails to consume |
| Container type | SMLC | DMLC has different threading, concurrency, and batching semantics |
| Consumers | One or multiple consumers | Multiple consumers affect ordering, DB load, and fairness |
| Prefetch | 1 or 250 | Bounds unacked/buffered deliveries, memory, and redelivery window |
| ACK mode | `AUTO` | Changes can cause premature ACK, missing ACK, or double ACK |
| Error policy | Requeue transient, reject fatal | Changes can trigger retry loops or drop messages |
| Retry/Recoverer | 3 attempts + DLQ | Differences in attempt counts, backoff, and exhaustion handling |
| Converter | JSON version/mapping | Legacy payloads may fail before the listener is invoked |
| Container lifecycle | Auto startup/recovery | Listener may sit idle while queue ready depth climbs |
| Observed SLOs | Handler p95, ready/unacked, DLQ | Same business code with different throughput/latency |

## 2. Change Milestones by Spring AMQP Version

The following milestones are documented in **Spring AMQP release notes/reference**; they do not mean every project is automatically affected if explicit overrides were already set.

| Milestone | Notable Change | Regression Risk |
|---|---|---|
| **Before 2.0** | Container default prefetch was **1** | Legacy systems may have inadvertently relied on fairness/ordering with only one unacked delivery |
| **2.0** | Default prefetch raised to **250**; `DirectMessageListenerContainer` introduced | Larger buffer/unacked counts, bigger memory/duplicate window; new container option |
| **1.3.2** | `ConditionalRejectingErrorHandler` became the default error handler for fatal pre-listener errors | Message conversion errors are typically rejected without requeue rather than looping forever |
| **2.1** | `ConditionalRejectingErrorHandler` handles fatal messages with `x-death` headers specially, discarding by default to prevent infinite DLQ-TTL loops | DLQ replays must be carefully checked; payloads may not return to the source queue as before |
| **2.1.9** | Fatal pre-listener errors can be rejected/no-requeue by default even with `MANUAL` ACK mode | Messages that previously stayed unacked now take the reject/DLX path |
| **2.2.21 / 2.3.13 / 2.4.1** | For listeners returning async results, the framework automatically selects `MANUAL` when recognizing supported return types | ACK timing shifts from method return to future/Mono completion |
| **3.0.5** | Added Kotlin `suspend` listener support; error handler invoked after async errors under matching conditions | Callback/exception timing differs across versions |
| **4.0** | Moves to Spring Framework 7, adds Jackson 3 support, shifts from Spring Retry to Spring Core Retry in corresponding APIs | Converters, retry advice/imports, and recoverer logic require migration rather than a simple version bump |
| **RabbitMQ 4.0/4.3** | Changes to quorum queue delivery limits and broker requeue counting | Identical listener exceptions result in different redelivery counts/DLQ paths |

**Do not confuse chronological order:** The 1.3.2/2.1 changes are **separate historical milestones**, not changes newly introduced in 2.0. When comparing 2.4 → 3.2, older changes are usually already in the baseline, but still verify because an application may override `errorHandler`/prefetch.

### 2.1. Version Compatibility Is a Matrix, Not a Single Number

Record:

```text
Spring Boot BOM version:
Spring Framework version:
Spring AMQP (spring-rabbit) version:
RabbitMQ Java client version:
RabbitMQ broker version:
Java version:
Container type per listener:
Consumer message converter:
Retry advice / recoverer implementation:
Queue type / policies:
```

A bug appearing when upgrading Spring AMQP without upgrading the broker differs from a bug appearing when simultaneously changing **quorum queue policies**. To isolate root causes, change fewer axes at once and capture an exact baseline.

## 3. SimpleMessageListenerContainer vs. DirectMessageListenerContainer

### 3.1. Two Different Architectures

**SMLC** uses an internal queue and dedicated worker threads:

```text
RabbitMQ
   |
Rabbit Java client thread
   |
   +--> SMLC internal queue
                |
                v
        consumer worker thread
                |
                v
           @RabbitListener
                |
              ACK/NACK
```

**DMLC** invokes the listener on the thread dispatched by the RabbitMQ Java client, avoiding an extra handoff:

```text
RabbitMQ
   |
Rabbit Java client delivery thread
   |
   v
DirectMessageListenerContainer
   |
   v
@RabbitListener
   |
ACK/NACK
```

This impacts executor usage, thread-local context, trace propagation, throughput, shutdown, and buffered message counts. **DMLC is not "SMLC only faster in every case"**; it has a different feature set.

### 3.2. Comparison Table to Prevent Misconfiguration

| Topic | SMLC | DMLC |
|---|---|---|
| Execution path | Client thread → internal queue → consumer thread | Listener runs directly on client-dispatched thread |
| Concurrency controls | `concurrentConsumers` and `maxConcurrentConsumers` | `consumersPerQueue` |
| Auto-scaling consumers | Has scale-up/scale-down via active/idle triggers | No equivalent SMLC auto-scaler; `consumersPerQueue` can be adjusted via management operations |
| Adding/removing queues at runtime | May restart consumers together with the container | Less impact on consumers of unchanged queues |
| `batchSize` | Supported for ACK/transaction batching | No equivalent `batchSize` |
| `consumerBatchEnabled` | Yes | Not the same as SMLC |
| `messagesPerAck` | Not used like DMLC | Yes, batches ACKs in certain non-transacted cases |
| Executor | Dedicated consumer worker threads | Uses RabbitMQ client thread pool; requires appropriate sizing |
| Prefetch | Yes | Yes |
| AUTO/MANUAL ACK | Yes | Yes |
| Error handler, recovery | Yes | Yes, though lifecycle/details differ |
| `missingQueuesFatal` in 3.2 classes | **true** by default in SMLC | **false** by default in DMLC |

**Note:** This table reflects class/library defaults as documented in 3.2. Spring Boot property binding, custom factories, and other versions may override them. Always confirm effective values in an integration test.

### 3.3. @RabbitListener Concurrency Does Not Share the Same Syntax

```java
// SMLC: "2-6" means min/max concurrent consumers.
@RabbitListener(
        queues = "orders.work",
        containerFactory = "ordersSimpleFactory",
        concurrency = "2-6")
public void handleWithSimple(String json) {
    // ...
}

// DMLC: "2" is consumersPerQueue;
// "2-6" syntax is NOT a scale range like in SMLC.
@RabbitListener(
        queues = "orders.audit",
        containerFactory = "auditDirectFactory",
        concurrency = "2")
public void handleWithDirect(String json) {
    // ...
}
```

These two listeners must target **different queues and purposes** if run concurrently; the example only compares syntax and does not imply deploying duplicate logic on both in production.

When changing `spring.rabbitmq.listener.type=simple` to `direct`, a `concurrency=2-6` setting may no longer be appropriate. DMLC typically applies consumer counts **per queue**, so one container listening to three queues with `consumersPerQueue=2` can create **6 consumer registrations**; do not mistake it for two total consumers across the container.

## 4. Spring Boot Auto-Configuration: Default Factory vs. Custom Factory

In Spring Boot integrating with RabbitMQ 0-9-1, if the application does not define its own factory, Boot typically auto-configures **`SimpleRabbitListenerContainerFactory`**. You can switch to direct via `spring.rabbitmq.listener.type`.

### 4.1. Choosing Simple and Locking Values Explicitly

Example `application.yml`; values are **illustrative baselines** and must be benchmarked under real workloads:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
        auto-startup: true
        default-requeue-rejected: false
        missing-queues-fatal: true
        retry:
          enabled: false
```

Setting `default-requeue-rejected=false` is **safe only when bounded retries and an appropriate DLX/quarantine exist**. Do not copy this block blindly into every service, because default business errors could be rejected and **dropped** if a queue lacks dead-letter configuration.

### 4.2. Choosing Direct with Its Dedicated Keys

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        acknowledge-mode: auto
        prefetch: 10
        consumers-per-queue: 2
        auto-startup: true
        default-requeue-rejected: false
        missing-queues-fatal: true
```

When switching types, do not leave `simple`-only keys in YAML expecting Boot to apply them to `direct`. For example, `simple.max-concurrency` **is not** `direct.consumers-per-queue`.

**Attention:** Boot may have its own defaults in certain versions, and `@RabbitListener(containerFactory="...")` can pick a **custom factory**, bypassing Boot's default factory. In many projects, changing `spring.rabbitmq.listener.type` has zero effect on active listeners because the annotation points to a custom bean.

### 4.3. Creating Factories in Java to Avoid Hidden Defaults

```java
@Configuration
@EnableRabbit
public class ListenerFactoryConfig {

    @Bean("ordersSimpleFactory")
    SimpleRabbitListenerContainerFactory ordersSimpleFactory(
            ConnectionFactory cf) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(cf);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        f.setPrefetchCount(10);
        f.setConcurrentConsumers(2);
        f.setMaxConcurrentConsumers(4);
        f.setDefaultRequeueRejected(false);
        f.setMissingQueuesFatal(true);
        f.setAutoStartup(true);
        return f;
    }

    @Bean("auditDirectFactory")
    DirectRabbitListenerContainerFactory auditDirectFactory(
            ConnectionFactory cf) {

        DirectRabbitListenerContainerFactory f =
                new DirectRabbitListenerContainerFactory();
        f.setConnectionFactory(cf);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        f.setPrefetchCount(10);
        f.setConsumersPerQueue(2);
        f.setDefaultRequeueRejected(false);
        f.setMissingQueuesFatal(true);
        f.setAutoStartup(true);
        return f;
    }
}
```

Key imports:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
```

Each listener must reference the right factory. **Do not attach two competing listener types to the same queue just as a "canary" to compare outputs** if ordering or ownership matters; run canary tests using a deliberately isolated queue, replica, or vhost.

**Professional note:** Custom factories do not automatically receive all Spring Boot customizations (observation, converters, retries, container customizers) in every case. If you rely on Boot auto-configuration, use Boot's `SimpleRabbitListenerContainerFactoryConfigurer` or `DirectRabbitListenerContainerFactoryConfigurer` where appropriate, override only the properties needed, and test effective values.

## 5. Default Prefetch: From 1 to 250 and Its Consequences

### 5.1. Prefetch Bounds Unacked Deliveries

`prefetchCount` is the **maximum number of unacknowledged deliveries** RabbitMQ can send to a consumer before waiting for ACKs to grant more. RabbitMQ's `basic.qos` has per-consumer semantics under standard settings; depending on the `globalQos` flag and channel configuration, the scope of the limit may differ.

```text
       Queue orders.work: ready=1000
                    |
                    | basic.deliver
                    v
              Consumer C1
              prefetch=250
          +------------------+
          | 250 deliveries   |  <-- unacked/in-flight
          | may be buffered  |
          | method runs 1    |
          +------------------+

       Ready may drop by 250 before 250 events are committed!
```

**Historical change point:** Before Spring AMQP 2.0, the default prefetch was **1**. Starting in 2.0, the default is **250**. Upgrading without setting an explicit `prefetch` can expand the unacked delivery window by two orders of magnitude. That does not mean the broker always delivers 250; it is an **upper bound** under suitable conditions.

### 5.2. Memory and Latency Shift Toward the Consumer

Suppose 8 consumers each have prefetch 250, with average body size 128 KiB:

\[
8 \times 250 \times 128\ \text{KiB} \approx 250\ \text{MiB}
\]

This is only the **raw payload size potentially in-flight**, excluding Java object overhead, deserialization, thread stacks, buffers, and payload copies. Do not treat this figure as exact heap usage, but it illustrates the risk of raising prefetch on systems handling **large messages**.

Illustrative table:

| Prefetch | Consumers | Max Total Unacked Deliveries | Primary Trade-off |
|---:|---:|---:|---|
| 1 | 8 | 8 | Minimal memory/redelivery window; may underutilize throughput |
| 10 | 8 | 80 | Balanced starting point to test with medium messages |
| 50 | 8 | 400 | Higher pipelining; fairness must be measured |
| 250 | 8 | 2,000 | Fits some fast workloads; high risk with heavy payloads |

**Do not misunderstand:** `messages_ready` dropping as the broker pushes more messages to clients does not mean business lag decreased; messages may simply have shifted into `messages_unacknowledged` or client-side buffers.

### 5.3. Ordering and Fair Dispatch

High prefetch can let one consumer hoard deliveries while a newly started consumer receives no backlog. With multiple consumers, completion order can **differ from publish order** due to varying callback times; `prefetch=1` **does not by itself guarantee global strict ordering** when multiple consumers run concurrently.

For workflows requiring per-order ordering:

- Set `prefetch=1` and a **single consumer** on the queue if strict global ordering is truly mandatory.
- Or partition/route by `aggregateId`, using `aggregateVersion` and optimistic concurrency/version checks.
- Use business event IDs for deduplication during failover or retries.
- Measure throughput/latency after changes, as lowering prefetch can reduce pipeline utilization.

### 5.4. Prefetch Can Be Adjusted by Batch Settings

In **SMLC**, when `batchSize > prefetchCount`, the container may raise effective prefetch to accommodate `batchSize`. In **DMLC**, if `messagesPerAck` exceeds prefetch, effective prefetch may be raised accordingly.

| Configuration | Effect to Measure |
|---|---|
| SMLC `prefetch=5`, `batchSize=20` | Container may raise prefetch to at least 20 |
| DMLC `prefetch=5`, `messagesPerAck=20` | Container may raise prefetch to at least 20 |
| ACK mode `NONE` | Prefetch control loses normal meaning because the broker does not wait for ACKs |
| `globalQos=true` | Prefetch applies per channel instead of per consumer, changing broker/client semantics |

**Upgrade checklist:** Inspect the actual values seen by the broker in consumer details (prefetch, ack required), rather than looking only at `prefetch=5` in YAML.

### 5.5. How Low Should Prefetch Be?

Cases where `1` or a small number should be tested:

- Large message bodies or slow callbacks.
- Consumers using manual ACK that need tight bounds on uncommitted events.
- Workloads needing fairness across consumers or strict ordering.
- Downstream databases/HTTP endpoints with low quotas.
- Frequent connection drops where the redelivery window must stay small.

Cases where prefetch can be raised gradually:

- Very fast handlers with small payloads.
- Significant network RTT compared to processing latency.
- Multiple consumers processing high volume where ACK/CPU are not bottlenecks.
- Heap/latency/duplicate metrics and rollback plans are already in place.

**There is no "universal prefetch for every application".** During version upgrades, the safest approach is to **pin the value already producing desired behavior**, benchmark prefetch changes separately, and only then consider altering production.

## 6. Acknowledge Mode: AUTO, MANUAL, NONE

### 6.1. AUTO Is Not Broker Auto-Ack

| Spring `AcknowledgeMode` | How It Works | Risk If Misunderstood |
|---|---|---|
| `AUTO` | Container ACKs when the listener finishes normally; exceptions follow error/requeue policy | The name `AUTO` does **not** mean the broker auto-ACKs upon delivery |
| `MANUAL` | Application must call `Channel.basicAck/basicNack/basicReject`, aside from special fatal/async container handling | Forgetting ACK leaves unacked stuck; double ACK closes the channel |
| `NONE` | Broker-side auto-ack (no-ack), not waiting for consumer ACKs | A crash between delivery and DB commit can lose messages |

`AUTO` is the container default documented by Spring AMQP. When upgrading, avoid switching to `NONE` to speed up ACKs while ignoring message loss on consumer crashes.

### 6.2. Manual ACK Requires Clear DB Commit Boundaries

```java
@Component
public class ManualOrdersConsumer {

    private final OrderService orderService;

    public ManualOrdersConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
            queues = "orders.manual",
            containerFactory = "manualAckFactory")
    public void onOrder(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Service commits business work and idempotent eventId marker.
            orderService.applyOnce(message.getBody());
        } catch (InvalidOrderEventException invalid) {
            channel.basicReject(tag, false); // DLX / drop per broker
            return;
        } catch (RetryableOrderException temporary) {
            channel.basicNack(tag, false, true); // bounded/policy requeue
            return;
        }

        channel.basicAck(tag, false);
    }
}
```

In the `OrderService` example, `InvalidOrderEventException` and `RetryableOrderException` are application-defined types. They must be explicitly defined and classified in real use. `Channel` is `com.rabbitmq.client.Channel`; `Message` is `org.springframework.amqp.core.Message`.

**Notes:**

- Factory `manualAckFactory` must set `AcknowledgeMode.MANUAL`; never use an `AUTO` factory and manually ACK ad-hoc.
- `basicNack` with `requeue=true` has no built-in backoff; on a poison message it can create a tight loop. Use a retry policy with delay/limits instead of infinite NACKs.
- If the DB commit succeeds but `basicAck` fails due to channel/network loss, the message may redeliver: **idempotency is mandatory**.
- If `basicAck` throws an exception, do not automatically call `basicNack` on a potentially closed channel; let recovery handle channel state.
- Avoid setting `multiple=true` casually when processing concurrently on the same channel, as it may ACK other uncommitted deliveries.

### 6.3. Listeners Returning Asynchronous Results

With `CompletableFuture`, `Mono`, or Kotlin `suspend`, "method returned" does not mean work completed. Spring AMQP has an important milestone: starting in **2.2.21 / 2.3.13 / 2.4.1**, upon detecting a supported async return type, the framework **automatically switches ACK mode to `MANUAL`** to settle upon async completion.

However, when configuring a new system or migrating, **configure `MANUAL` explicitly and test it**; avoid relying implicitly on return-type detection after refactoring.

```java
@Bean("asyncOrdersFactory")
SimpleRabbitListenerContainerFactory asyncOrdersFactory(
        ConnectionFactory cf) {

    SimpleRabbitListenerContainerFactory f =
            new SimpleRabbitListenerContainerFactory();
    f.setConnectionFactory(cf);
    f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    f.setPrefetchCount(8);
    f.setDefaultRequeueRejected(false);
    return f;
}
```

Illustrative async method:

```java
@RabbitListener(
        queues = "orders.async",
        containerFactory = "asyncOrdersFactory")
public CompletableFuture<Void> applyAsync(String json) {
    try {
        return orderService.applyOnceAsync(json);
    } catch (RuntimeException ex) {
        // Must return a failed future so the framework decides ACK/NACK.
        return CompletableFuture.failedFuture(ex);
    }
}
```

Here `orderService.applyOnceAsync` must return a future that **only completes normally after the business effect genuinely commits**, not right after submitting a task to an executor. If `MANUAL` is used with a `void`/synchronous return type, the application must call `basicAck` itself; the example cannot be applied blindly to every listener.

**A subtle bug:** An async method throws **before creating a future**, and application code swallows it or returns a completed future. The container may ACK the message without processing it. Test the error path occurring prior to future creation as well. Starting in Spring AMQP 3.0.5+, documented behavior of `RabbitListenerErrorHandler` for async return types also changed.

## 7. Error Handling: defaultRequeueRejected Does Not Decide Every Exception

### 7.1. Error Decision Tree

```text
Delivery arrives at listener/container
           |
           v
   Did an error occur?
           |
           +--- No ---> ACK per AUTO / MANUAL logic
           |
           +--- Yes
                  |
                  v
        ErrorHandler / Retry Advice
                  |
           +------+------------------------+
           |                               |
  Fatal conversion/validation        Runtime business error
           |                               |
           v                               v
 ConditionalRejectingErrorHandler    retry/advice/recoverer
  may REJECT NO-REQUEUE                    |
           |                       exhausted or no retry
           v                               |
        DLX / drop                         v
                               defaultRequeueRejected / exception
                                            |
                                  +---------+----------+
                                  |                    |
                               requeue              reject
                                  |                    |
                              redeliver             DLX/drop
```

**Important:** `defaultRequeueRejected=true` is only a **fallback rule** when a listener fails and no exception, error handler, or recoverer overrides the behavior. It does not guarantee every failed message will be placed back into the queue.

### 7.2. Default Values Teams Frequently Misread

In Spring AMQP 3.2:

- `AcknowledgeMode.AUTO` is the default.
- `defaultRequeueRejected=true` is the default.
- The default `ErrorHandler` is `ConditionalRejectingErrorHandler`.
- Fatal pre-listener errors such as conversion/validation failures may be **rejected without requeue** even when `defaultRequeueRejected=true`.
- When rejected without requeue, the broker may **dead-letter** the message if the queue has a DLX; if no DLX exists or the target is invalid, the message may be dropped.
- `AmqpRejectAndDontRequeueException` forces no-requeue along the matching error path.
- `ImmediateRequeueAmqpException` can force requeue even when the container default does not requeue.

**Do not test only a generic `RuntimeException`.** Test at least: transient DB errors, unparseable JSON payloads, bean validation failures, and business exceptions explicitly meant to reject.

### 7.3. ConditionalRejectingErrorHandler Fatal Classification

By default, the error handler marks exceptions as fatal such as:

- `org.springframework.amqp.support.converter.MessageConversionException`: converter failure.
- `org.springframework.messaging.converter.MessageConversionException`: method argument conversion failure.
- `MethodArgumentNotValidException`: Bean Validation failure on listener arguments.
- `MethodArgumentTypeMismatchException`: incompatible argument type.
- Certain `NoSuchMethodException` and `ClassCastException` cases added to the fatal strategy starting in Spring AMQP 1.6.3.

These can happen **before the user method starts**. If you only instrument inside business methods, you will miss the timing and errors of these messages; rely on container error logs and DLQ metrics.

Example of a `@RabbitListener` expecting a DTO:

```java
@RabbitListener(queues = "orders.json")
public void consume(OrderCreated event) {
    orderService.applyOnce(event);
}
```

If JSON or type metadata cannot convert to `OrderCreated`, `consume` may **never execute**, yet the error handler still classifies the error as fatal and the broker can reject without requeue.

### 7.4. Handling x-death During DLQ Replay

A legacy pattern:

```text
work queue -> converter error -> DLQ
   ^                          |
   |                          | TTL expires + dead-letters back
   +--------------------------+
```

If the payload is permanently corrupt, the DLQ–TTL cycle can spin forever. Starting in **Spring AMQP 2.1**, `ConditionalRejectingErrorHandler` inspects the `x-death` header when a message triggers a fatal exception and can **log and discard** the message to break the loop. `discardFatalsWithXDeath` controls this behavior; per docs, it prevents loops by default.

**Upgrade risk:** A system relying on continuous DLQ-TTL replay may see messages "vanish from the retry loop" after one round-trip because the error handler intentionally discards fatal `x-death` messages. Do not hastily fix this by enabling unconditional requeuing; classify poison messages, quarantine them durably with separate audit/replay, and define retention requirements.

Starting in **2.1.9**, fatal pre-listener errors are also rejected/no-requeue by default even with `MANUAL` mode, since the listener may never get a chance to ACK/NACK. This changes the set of messages lingering in unacked state compared to older versions.

### 7.5. Custom Fatal Strategy for Business Exceptions

If a business exception is **unrecoverable** (for example `UnsupportedEventSchemaException`), you can extend the fatal strategy:

```java
public final class OrderFatalExceptionStrategy
        extends ConditionalRejectingErrorHandler.DefaultExceptionStrategy {

    @Override
    protected boolean isUserCauseFatal(Throwable cause) {
        return cause instanceof UnsupportedEventSchemaException;
    }
}
```

Wire into the factory:

```java
@Bean("ordersStrictFactory")
SimpleRabbitListenerContainerFactory ordersStrictFactory(
        ConnectionFactory cf) {
    SimpleRabbitListenerContainerFactory f =
            new SimpleRabbitListenerContainerFactory();
    f.setConnectionFactory(cf);
    f.setAcknowledgeMode(AcknowledgeMode.AUTO);
    f.setPrefetchCount(10);
    f.setDefaultRequeueRejected(true);

    f.setErrorHandler(
            new ConditionalRejectingErrorHandler(
                    new OrderFatalExceptionStrategy()));
    return f;
}
```

`UnsupportedEventSchemaException` is application-defined. The custom strategy above must **be tested against wrapped causes** actually thrown by the listener: if exceptions arrive inside unexpected wrappers, review the override. Never mark all `RuntimeException`s as fatal, or transient DB/socket errors will be rejected instead of retried.

**Recommendation:** Prefer explicit error policies split by **transient vs. permanent**. For business errors occurring after conversion, explicitly throwing `AmqpRejectAndDontRequeueException` or using a controlled recoverer is often clearer than an undocumented fatal list.

## 8. Retry Advice, Recoverers, and Major Version 4.x Changes

### 8.1. Listener Retries Differ from Broker Redeliveries

There are three distinct loops:

1. **In-memory retry** inside the listener/advice: re-attempts the same delivery before sending ACK/NACK to the broker.
2. **Broker requeue/redelivery:** NACK/reject with requeue or channel loss makes the broker redeliver; no built-in backoff.
3. **Delayed retry via retry queue/DLX or app republish:** the message moves through another queue or publish attempt with delay, TTL, metrics, and potentially updated `x-death`.

For an upgrade, verify **which loop is responsible**, rather than looking only at total redeliveries.

### 8.2. Spring AMQP 3.2: Retry with Recoverer Example

In the **Spring AMQP 3.2** stack using the Spring Retry API supported in that version:

```java
@Bean("retryOrdersFactory")
SimpleRabbitListenerContainerFactory retryOrdersFactory(
        ConnectionFactory cf) {

    SimpleRabbitListenerContainerFactory f =
            new SimpleRabbitListenerContainerFactory();
    f.setConnectionFactory(cf);
    f.setPrefetchCount(10);
    f.setAcknowledgeMode(AcknowledgeMode.AUTO);

    f.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                    .maxAttempts(3)
                    .backOffOptions(200L, 2.0, 2_000L)
                    .recoverer(new RejectAndDontRequeueRecoverer())
                    .build());

    return f;
}
```

Related imports: `org.springframework.amqp.rabbit.config.RetryInterceptorBuilder`, `org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer`, and the corresponding factory/connection classes.

**Behavior:** Once advice attempts are exhausted, the recoverer can trigger reject without requeue so the broker routes to DLX or drops per queue policy. `maxAttempts(3)` includes the initial attempt, not "3 retries after the initial try". Do not use this configuration when failed messages must be retained on a queue without DLQ/retention.

### 8.3. When Upgrading to Spring AMQP 4.x

Per the **Changes in 4.0 Since 3.2** documentation:

- Spring AMQP 4.0 requires **Spring Framework 7**; upgrade BOM/Boot/Java according to the official compatibility matrix.
- Retry APIs transition from `org.springframework.retry:spring-retry` to **Spring Core Retry** mechanisms, changing certain imports, builders, infrastructure, and recoverers. Do not copy the 3.2 `RetryInterceptorBuilder` snippet verbatim and expect it to compile on 4.x.
- Jackson 3 is added and Jackson 2 converters are deprecated for removal; test JSON type mappings, `__TypeId__` headers, content types, and schemas.
- A dedicated RabbitMQ AMQP 1.0 module arrives in the 4.x line; do not confuse `@AmqpListener` for AMQP 1.0 with `@RabbitListener` for AMQP 0-9-1.

**Migration workflow:** Freeze a baseline table of ACK/retry/DLQ behavior, migrate to the new retry API per official 4.x docs, and re-run **the exact same test vectors**. The goal is preserving business semantics, not necessarily keeping old class names.

## 9. Comparing missingQueuesFatal, autoDeclare, and Startup Behavior

Changing listener container types can also change whether the application **fails fast** or **keeps retrying without a consumer** when a queue does not exist.

In Spring AMQP 3.2, per Javadoc:

| Property | SMLC | DMLC |
|---|---|---|
| `missingQueuesFatal` default | **true** | **false** |
| `autoStartup` | true | true |
| `autoDeclare` | true when a suitable admin exists | true when a suitable admin exists |
| Recovery | Recovery/declare retries per config and context | Monitors consumers/registrations per DMLC mechanism |

**Impact scenario:** After switching to DMLC, the service may report started while continuously trying to re-register consumers because a queue has not been created yet, instead of failing context startup as before. This is **not necessarily a framework bug**; it is a lifecycle/default difference requiring matching readiness checks and alerts.

### 9.1. Configure Explicitly Instead of Relying on Defaults

```java
f.setAutoStartup(true);
f.setMissingQueuesFatal(true); // Fail fast if a critical queue is missing.
f.setContainerCustomizer(container ->
        container.setAutoDeclare(false)); // Topology provisioned by IaC.
```

This illustrates an **operational policy** applied to a Spring AMQP 3.2 factory `f` for pre-provisioned production queues. `setAutoDeclare` is a **listener container** property, so `setContainerCustomizer` is used on the factory to configure it. For temporary/auto-delete queues, `missingQueuesFatal=false` may be needed so the container waits for queue recreation. Do not force one rule on every queue.

**`RabbitAdmin` note:** When `autoDeclare=true` and the container detects missing queues, it can use `RabbitAdmin` to redeclare topology under supported conditions. With multiple admins/connection factories, point to the admin for the right broker/vhost; otherwise unexpected behavior can appear on upgrade.

### 9.2. Watch Out for Mismatched Queue Arguments

An existing classic queue declared by new code with `x-queue-type=quorum` under the same name can trigger `PRECONDITION_FAILED` (inequivalent arguments). Do not dismiss this as a random container startup failure.

Enabling `mismatchedQueuesFatal` catches attribute/argument mismatches early, but does not replace a topology migration. With multiple admins, configure them explicitly. Do not enable `ignoreDeclarationExceptions` or disable checks as a "quick upgrade fix" when data must be preserved.

## 10. Shutdown, Force Stop, and the Duplicate Window

During a rolling rollout, old containers often stop while messages are still in flight. Cross-check:

- `shutdownTimeout`: grace period waiting for workers/callbacks to finish.
- `forceCloseChannel`/force stop options: upon timeout, channels may close and unacked deliveries are redelivered by the broker.
- `prefetchCount`: number of deliveries held unacked.
- SMLC `batchSize` and DMLC `messagesPerAck`: batched ACKs can widen the number of events redelivered after a crash.
- If the listener makes HTTP/DB calls outside a transaction, ensure side effects carry an idempotency key.

```text
Before upgrade rollout:
    pod v1 -> delivery E -> DB COMMIT OK
                     |
                SIGTERM / timeout
                     |
              broker has not received ACK
                     |
After rollout:
    pod v2 -> redelivery E
                     |
            dedup(eventId) -> ACK
```

**Do not immediately call "duplicate after deploy" a RabbitMQ bug.** Redelivery of unacked messages after a channel closes is normal at-least-once behavior. Migration quality depends on consumer idempotency.

In Spring AMQP 4.x, release notes also mention SMLC shutdown changes involving pending replies on `RabbitTemplate` listeners. If your app uses RPC/request-reply over listeners, test shutdown with pending replies rather than testing only fire-and-forget events.

## 11. DB Transactions, ACK/NACK, and Business Errors During Upgrades

Three commit points are commonly separate:

```text
producer publish -> RabbitMQ confirm ACK
                               |
                               v
                         delivery to consumer
                               |
                         @RabbitListener
                               |
                         DB transaction commit
                               |
                         container basic.ack
```

With `AcknowledgeMode.AUTO`, the container ACKs after the listener completes normally; because DB work and AMQP ACK do not share a distributed transaction, a **crash gap** remains. Raising prefetch, switching container types, or altering batch sizes **does not eliminate this gap**.

An idempotent consumer can use:

```sql
CREATE TABLE processed_events (
    consumer_name varchar(100) NOT NULL,
    event_id uuid NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Within the **same DB transaction**:

1. Insert `(consumer_name, event_id)` under a unique constraint.
2. If the insert succeeds, apply the business effect.
3. Commit the DB transaction.
4. Let the listener ACK via `AUTO`, or call `basicAck` explicitly in `MANUAL`.
5. If the message redelivers, the marker prevents repeating the effect.

During upgrades, tests must verify **DB side-effect counts**, not just how many times the listener method ran. Two deliveries can arrive while producing **only one business commit**.

### 11.1. Quorum Queue Delivery Limits Are a Separate Broker Axis

If upgrading the RabbitMQ broker at the same time, especially 4.x releases:

- Default quorum queue delivery limits have changed across RabbitMQ history.
- `delivery-count` tracking for `basic.nack(requeue=true)` differs in RabbitMQ 4.3 compared to 4.2.
- A consumer throwing the exact same exception/requeue as before may enter the DLQ after a different number of cycles.

Accordingly, test suites must record **broker version + queue type + policy**; do not blame Spring AMQP for every retry/DLQ shift. Applications using classic queues need a separate test branch rather than applying quorum queue assumptions everywhere.

## 12. Building a Before/After Compatibility Matrix

Before every upgrade, record the **expected value**, **actual effective value**, and **test evidence**:

| Item | Current Baseline | Desired Target | How to Verify |
|---|---|---|---|
| Spring BOM, AMQP, Java client | Exact deployed versions | Supported versions | Build dependency report, lockfile |
| Broker/queue type | Classic/quorum, RabbitMQ version | Keep or explicit migration | Management/CLI |
| Listener factory | SMLC/DMLC class | Explicitly chosen | Inspect bean/container type |
| Consumer counts | e.g., 2–4 | No unplanned changes | RabbitMQ consumers and logs |
| Prefetch | e.g., 10 | 10 | Broker consumer details/unacked cap |
| ACK mode | AUTO | AUTO | Success/failure/DB commit tests |
| Fatal error handling | `ConditionalRejectingErrorHandler` | Contract preserved | Poison message test |
| Requeue fallback | true/false | Explicit choice | Transient exception test |
| Retry/backoff | 3 attempts, delay | Equivalent logic | Count attempts + timing |
| DLX/DLQ | Specific destination | No lost failed events | DLQ assertions |
| Async ACK | Future completion | No premature ACK | Controllable future test |
| Startup/missing queue | Fail fast or retry | Specified by policy | Absent queue test |
| Shutdown | Graceful and idempotent | No duplicate effects | Termination test |
| Metrics/tracing | Ready, unacked, p95, DLQ | SLO-aligned dashboards | Before/after comparison |

**Do not treat "deploy succeeded" as proof of compatibility.** An app can report `UP` while listeners are not subscribed, or ready counts can drop because messages are rejected rather than committed.

### 12.1. Store Baselines in an Easy-to-Review Format

Example of an intentionally recorded configuration:

```yaml
messaging-contract:
  consumer: orders-projection
  queue: orders.work
  container: simple
  min-consumers: 2
  max-consumers: 4
  prefetch: 10
  ack-mode: AUTO
  transient-error: bounded-retry
  permanent-error: reject-to-dlq
  duplicate-policy: dedup-by-event-id
  expected-startup: fail-if-critical-queue-missing
```

This is a **suggested contract document**, not real Spring Boot properties; do not paste the `messaging-contract` block expecting the framework to read it. Map each decision into `spring.rabbitmq.listener.*` or Java config and verify effective behavior.

## 13. Integration Tests to Lock Behavior Across Upgrades

**Use a real broker** (e.g., RabbitMQ Testcontainers) for ACK/NACK/DLX/prefetch semantics. Mockito works for unit-testing error classification or service idempotency, but cannot verify broker requeuing, `x-death`, queue arguments, or consumer registration.

### 13.1. Minimal Test Fixture

Create an isolated test topology:

```text
direct exchange: it.orders.events
         |
         | routing key "created"
         v
durable queue: it.orders.work
         |
         | reject/no requeue
         v
dead-letter exchange: it.orders.dlx
         |
         v
queue: it.orders.dead
```

Use dedicated queues and consumer IDs per test with no competing consumers, and delete test topology afterward. Never alter a production queue type just to reproduce a bug.

### 13.2. Test Real Prefetch Without Sleeping

1. Configure a listener with `prefetch=1`; have the handler hold a `CountDownLatch` on the first delivery so it **has not ACKed yet**.
2. Publish three events with distinct IDs.
3. While handler #1 is waiting, verify broker `unacked` does not exceed what the consumer can hold and `ready` retains the remaining backlog when only one consumer exists.
4. Release the latch, wait for broker ACKs with `Awaitility`, and assert the handler processed all events.
5. Repeat with `prefetch=10` and measure unacked/ready; do not require `unacked=10` if the broker only has 3 events or callbacks finish too quickly.
6. Record not just queue depth, but also **DB commits**, max in-flight counts, and heap under large payloads.

```java
@Component
public class PrefetchProbeListener {

    private final CountDownLatch release = new CountDownLatch(1);
    private final AtomicInteger calls = new AtomicInteger();

    @RabbitListener(
            queues = "it.orders.work",
            containerFactory = "testPrefetchFactory")
    public void handle(String body) throws InterruptedException {
        calls.incrementAndGet();
        // In the lab, hold the callback incomplete to measure broker unacked.
        if (!release.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Probe timed out");
        }
    }

    public void resume() {
        release.countDown();
    }

    public int callCount() {
        return calls.get();
    }
}
```

This is a **test-only probe**; never ship latches into production. With a single-consumer SMLC, `@RabbitListener` runs sequentially on its worker; with higher prefetch, the broker may deliver additional messages before the current callback finishes. `RabbitAdmin.getQueueProperties` can report ready message counts and consumer counts, while exact unacked counts should be fetched via the Management API/metrics or broker CLI.

### 13.3. Test Fatal Conversion and DLQ

1. Publish a valid JSON payload → listener processes and ACKs normally.
2. Publish malformed JSON with a matching content type so the converter tries to parse → expect a pre-listener error.
3. Verify `ConditionalRejectingErrorHandler` classifies it as fatal and **does not requeue forever**.
4. When a valid DLX and broker policy are configured, verify the message enters the DLQ. Do not merely assert `ready` dropped; it may have been dropped instead of dead-lettered.
5. For payloads carrying `x-death` after returning from dead-lettering, check version-specific fatal discard policies.
6. Log pre-listener execution path, actual listener invocation counts, and dead-letter reason.

### 13.4. Test Transient Business Errors and Retries

1. Have the service throw a transient exception simulating a DB timeout.
2. With `defaultRequeueRejected=true` and no recoverer override, the broker may redeliver; bound the test so it cannot loop indefinitely.
3. With retry advice, verify JVM attempt counts and backoff separately from broker redeliver counts.
4. On exhaustion, assert the recoverer chooses the retry/DLX path defined in the contract.
5. Once the DB recovers, verify the event commits exactly once.
6. Assert reasons/headers rather than fragile exception message strings that change across versions.

### 13.5. Test Async Results and ACK Timing

```text
RabbitMQ delivers event E
          |
          v
listener returns INCOMPLETE CompletableFuture
          |
       unacked = 1
          |
    future completes successfully
          |
          v
       broker ACK
```

For error completions, test according to `defaultRequeueRejected` and exception type; do not assume every async failure is ACKed or routed to DLQ. If a future completes before the DB commits, the test must **fail**, exposing a broken completion boundary in the service.

### 13.6. Test Stop/Start and Missing Queues

- For SMLC/DMLC, verify `RabbitListenerEndpointRegistry` knows the expected listener ID and container class.
- With `autoStartup=false`, broker consumer count for that listener must be 0 before `start()`.
- Missing critical queue: verify **fail fast** or **retry** matches explicit configuration.
- After starting, verify consumer registration and message consumption.
- Graceful stop mid-stream: reconcile unacked/redeliveries and business idempotency after restart.

## 14. Testcontainers/JUnit: Regression Harness

A Java test harness can look like:

```java
@Testcontainers
@SpringBootTest(properties = {
        "spring.rabbitmq.listener.type=simple",
        "spring.rabbitmq.listener.simple.prefetch=1",
        "spring.rabbitmq.listener.simple.acknowledge-mode=auto",
        "spring.rabbitmq.listener.simple.auto-startup=true"
})
class ListenerUpgradeIT {

    @Container
    static RabbitMQContainer rabbit =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:4.1-management"));

    @DynamicPropertySource
    static void rabbitConnection(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                rabbit::getAdminPassword);
    }

    @Autowired RabbitListenerEndpointRegistry listeners;

    @Test
    void selectedContainerIsSimple() {
        MessageListenerContainer c =
                listeners.getListenerContainer("ordersUpgradeTest");

        assertThat(c).isNotNull();
        assertThat(c).isInstanceOf(SimpleMessageListenerContainer.class);
    }
}
```

Required imports to add: `org.junit.jupiter.api.Test`, `org.springframework.boot.test.context.SpringBootTest`, `org.springframework.beans.factory.annotation.Autowired`, `org.springframework.test.context.DynamicPropertySource`, `org.springframework.test.context.DynamicPropertyRegistry`, `org.testcontainers.containers.RabbitMQContainer`, `org.testcontainers.junit.jupiter.Container`, `org.testcontainers.junit.jupiter.Testcontainers`, `org.testcontainers.utility.DockerImageName`, `org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry`, `org.springframework.amqp.rabbit.listener.MessageListenerContainer`, `org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer`, and AssertJ `assertThat`.

**Snippet scope:** This is a skeleton, not a standalone test class with all topology and listener beans. You need a `@RabbitListener(id="ordersUpgradeTest",...)` in the test context, provisioned queues, and post-test cleanup. Spring Boot auto-config only applies to listeners not pointing to a **custom factory**; if using a custom `containerFactory`, assert that custom bean and verify effective prefetch via broker metrics.

With Testcontainers 2.x, packages/container modules may have changed; do not upgrade Testcontainers at the exact same time as Spring AMQP if you are trying to isolate container behavior changes. Use a project-supported version and pin Docker images in CI.

### 14.1. Do Not Write Fragile Timing Assertions

Avoid:

```java
Thread.sleep(500);
assertThat(unacked).isEqualTo(10);
```

Use a `CountDownLatch` while the handler holds, and `Awaitility` to poll broker state within a bounded timeout. Across varying concurrency and thread scheduling, assert **invariants to protect** (e.g., unacked never exceeds prefetch × consumers; unacked messages are not marked processed), rather than demanding identical millisecond snapshots.

## 15. Rollbackable Upgrade Rollout Plan

### Phase A — Inventory and Baseline

1. List listener IDs, queues/vhosts, connection factories, container types, and deployment scope.
2. Record Spring Boot/AMQP/Framework, RabbitMQ Java client, and broker versions; check official support matrices.
3. Capture **effective settings**: prefetch, ACK mode, concurrency, error handler, default requeue, retry advice, converter, and missing-queue behavior.
4. Record at least one week or representative load window: throughput, ready/unacked, redeliveries, DLQ, handler p95/p99, DB error rates, and end-to-end business latency.
5. Collect sample valid events, legacy events, poison payloads, and retry cases replayable in tests.

### Phase B — Separate Changes

1. **Explicitly pin prefetch and ack/error policies on the old version** if you previously relied on defaults.
2. Upgrade only Spring AMQP/Boot on a test branch first; do not change queue types or broker policies yet.
3. Run static checks and **integration tests against real RabbitMQ**.
4. If migrating SMLC → DMLC, treat that as a **separate** change with its own concurrency/batching/recovery table.
5. Only after listener behavior is verified should you benchmark new prefetch and concurrency values.

### Phase C — Canary and Observation

1. Deploy a canary with **isolated queues/test routing** if the workload cannot tolerate competing consumers splitting traffic arbitrarily.
2. Preserve stable event IDs; keep consumers idempotent inside DB transactions.
3. Watch broker consumer counts, ready/unacked, p95/p99, retries, DLQs, memory, and connection/channel errors.
4. Inject small controlled faults: invalid payloads, transient DB failures, connection drops, and SIGTERM mid-handler.
5. Compare committed business data, not just method invocation counts.

### Phase D — Safe Rollback

- Keep a binary/config rollback path, while checking whether **schema/database migrations** are backward compatible.
- Never downgrade mid-way if queues were declared with new arguments the old app does not understand.
- If a bug caused poison messages to be discarded/dropped, rollback **cannot restore lost messages**. Keep separate backups/outboxes/replay ledgers.
- Log `UNKNOWN` event outcomes and redeliveries for post-rollback reconciliation.
- Never purge DLQs/backlogs just to make dashboards look green.
- Upon reverting to the old version, verify idempotency and client connectivity with the current broker.

## 16. Post-Upgrade Regression Diagnostic Dashboard

| Metric | Symptom | Investigation Direction |
|---|---|---|
| `messages_unacknowledged` spikes | Higher prefetch, slow handler, or changed ACK timing | Broker consumer prefetch, handler tracing, ack mode |
| `messages_ready` drops while DB commits do not rise | Messages moved into client buffer/unacked or rejected | Separate ready/unacked from outcomes |
| Consumer count differs from baseline | Switched SMLC ↔ DMLC/concurrency/missing queue | Factory type, `consumersPerQueue`, lifecycle |
| Redeliveries increase | NACK/requeue, channel closes, batch ACK, or lost consumer ACK | Exceptions, recovery logs, prefetch/batching |
| DLQ grows | New fatal handler/recoverer/policy | Conversion logs, `x-death`, `defaultRequeueRejected` |
| DLQ drops unexpectedly while errors continue | Messages may be discarded/dropped instead of quarantined | Fatal `x-death` handling, DLX target |
| Memory/GC rises | 250 prefetch × many consumers × large payloads | Heap, buffers, queues, payload sizes |
| Handler p99 degrades | Higher concurrency/DB contention or client thread starvation | SMLC vs. DMLC thread pools, DB/HTTP |
| Listener reports UP yet consumer count=0 | Different `missingQueuesFatal`/recovery | Queue/vhost, `RabbitAdmin`, logs |
| Unknown publish/consumer duplicates | Failover or ACK gap | Stable event IDs, outbox/processed ledger |

Never use `messages_ready=0` as proof of "zero message loss". It can drop because the broker delivered to clients, ACKed, dead-lettered, or dropped messages. Verify **business commits and DLQ/retry ledgers**.

## 17. Verifiable Upgrade Labs

### Lab 1 — Check Prefetch Milestones by Version

Compare pre-2.0 and 2.0+ Spring AMQP documentation. Leave `prefetch` unconfigured in two test environments and inspect broker consumer prefetch. Then set an explicit `prefetch=1` to prove the newer release can preserve the old behavior.

### Lab 2 — Measure Memory/Unacked When Raising Prefetch

Use a durable queue with large message bodies and a latch-held handler. Test `prefetch=1`, `10`, and `250`, recording unacked, heap/GC, and ready counts. Explain why lower `ready` does not mean lower processing latency.

### Lab 3 — Switch from SMLC to DMLC

Switch container types in a lab, translating `concurrency=2-4` into an intentional `consumersPerQueue`. Observe thread names, consumer counts, runtime queue add/remove behavior, and ACK timing. Check where SMLC `batchSize` does not apply to DMLC.

### Lab 4 — Transient Business Failure

Have a service throw a transient exception before DB commit. With `defaultRequeueRejected=true` and no retry advice, observe requeue behavior. Then add bounded retries + recoverer and compare attempt counts and DLQ routing. Never allow infinite loops on a test broker.

### Lab 5 — Fatal JSON Conversion

Send malformed JSON with a matching content type. Verify the exception fires before the listener, `ConditionalRejectingErrorHandler` rejects without requeuing, and the message reaches the DLQ **when a DLX is provisioned**. Do not merely assert zero listener invocations.

### Lab 6 — DLQ x-death Replay

Use a message dead-lettered by the broker back into a working queue. Verify version-specific fatal `x-death` behavior; it may be discarded to prevent loops. Build a quarantine policy that preserves evidence instead of relying on infinite retries.

### Lab 7 — MANUAL ACK and Async Return

Use an incomplete `CompletableFuture` and observe unacked; complete the future and observe ACK. Fail the future and verify NACK/requeue or reject per error policy. Test an exception thrown before the future is returned.

### Lab 8 — Missing Critical Queue

Point a listener at an unprovisioned queue and run both SMLC and DMLC with default/explicit `missingQueuesFatal`. Compare startup failure vs. recovery loops. Then provision the queue and verify consumer registration.

### Lab 9 — Graceful Shutdown/Redelivery

Stop the container after the handler commits to the DB but before ACK; restart and check duplicate delivery, unique event IDs, and single business effect. Vary prefetch and batch ACK to measure the duplicate window.

### Lab 10 — Spring AMQP 3.2 → 4.x Migration

Build a compatibility matrix across framework/Java/Boot milestones, retry APIs, and converters. Perform a trial upgrade with compatible dependencies. Re-run test vectors for valid, poison, transient, async, missing queue, DLX, and shutdown cases. Record real behavioral differences before canarying.

**Pass criteria:** Feeding the same set of event IDs into both versions must yield the **exact same number of business commits**, the agreed retry/DLQ routing, and zero out-of-policy discards; prefetch/concurrency/threading and recovery must all be measured, never guessed.

## 18. Pre-Production Upgrade Review Checklist

- [ ] Identified exact Boot, Framework, Spring AMQP, client, and broker versions.
- [ ] Distinguished SMLC/DMLC and verified the **effective** container type for each `@RabbitListener`.
- [ ] `prefetchCount` is explicit; not relying on historical 1/250 defaults.
- [ ] SMLC concurrency and DMLC `consumersPerQueue` calculated accurately per queue count.
- [ ] SMLC `batchSize` and DMLC `messagesPerAck` evaluated separately, not "just renamed".
- [ ] ACK mode (AUTO/MANUAL/NONE) locked to transaction boundaries.
- [ ] Async listeners ACK only on future completion; never return a succeeded future before DB commit.
- [ ] `defaultRequeueRejected`, `ConditionalRejectingErrorHandler`, and fatal strategies tested.
- [ ] Fatal conversion, `x-death`, manual fatal, and poison loops have clear handling paths.
- [ ] Bounded retries, backoff, and recoverers do not drop messages out of policy.
- [ ] DLX/DLQ exist with valid permissions/bindings and a replay/audit plan.
- [ ] Missing-queue startup/recovery behavior set explicitly by criticality.
- [ ] Custom listener factories actually receive needed observation, converters, retries, and custom configs.
- [ ] Listener stop/start never duplicates business effects thanks to event ID idempotency.
- [ ] Integration tests run against a real broker for ACK/NACK/requeue/DLX/prefetch.
- [ ] Ready/unacked, consumers, errors, DLQ, and DB commit metrics verified before and after.
- [ ] Canary, rollback, and post-incident event ID reconciliation plans are in place.

## 19. Common Misconceptions

| Misconception | Reality |
|---|---|
| "A version bump only changes APIs; runtime behavior stays identical." | Defaults and lifecycle/exception classification can change. |
| "Spring AMQP prefetch has always been 250." | It was 1 before 2.0, and defaults to 250 starting in 2.0. |
| "Prefetch 250 means 250 listener threads." | It caps unacked deliveries, not thread count. |
| "Queue `ready` dropping proves handlers are fast." | Messages may simply have moved to unacked/client buffers. |
| "SMLC and DMLC only differ in class name." | They differ in threading, concurrency, batching, and runtime queue updates. |
| "SMLC `concurrency=2-6` carries straight over to DMLC." | DMLC uses `consumersPerQueue`, a single integer. |
| "Spring `AUTO` ACK is broker auto-ack." | Spring ACKs after the listener; broker auto-ack corresponds to `NONE`. |
| "With `defaultRequeueRejected=true`, every error requeues." | Fatal error handlers can reject without requeuing. |
| "Manual ACK guarantees the framework never rejects." | Fatal pre-listener errors have exceptions, especially from 2.1.9 onward. |
| "JSON errors always enter the business method so try/catch works." | Conversion can fail before the listener method runs. |
| "With `x-death`, the framework always returns messages to the DLQ." | Fatal `x-death` messages may be discarded to break loops. |
| "In-JVM retry and broker requeue are the same thing." | They differ in attempt counts, redelivery, backoff, and observability. |
| "Spring Boot `type=direct` applies to every custom factory." | Custom factories can bypass Boot default configuration. |
| "Setting prefetch to 1 guarantees global ordering." | Multiple consumers, retries, and concurrent processing still break ordering. |
| "Rolling back the app image restores dropped messages." | You need source data/backups/outbox and a replay process. |

## 20. Self-Check Questions

1. Why must you list **Boot BOM, Spring AMQP, RabbitMQ client, and broker versions** instead of a single version?
2. At what version milestone did default prefetch change from 1 to 250?
3. How do SMLC and DMLC differ in threading and concurrency?
4. Why can DMLC `consumersPerQueue=2` listening to three queues create six consumer registrations?
5. What might falling `messages_ready` and rising `messages_unacknowledged` after an upgrade indicate?
6. How do SMLC `batchSize` and DMLC `messagesPerAck` affect prefetch?
7. Distinguish `AcknowledgeMode.AUTO` from `NONE`.
8. Why is ACK not sent when an async listener returning `CompletableFuture` exits its method?
9. Does `defaultRequeueRejected=true` guarantee malformed JSON messages are requeued?
10. Which error categories does `ConditionalRejectingErrorHandler` commonly classify as fatal?
11. What problem does `discardFatalsWithXDeath` solve, and what operational risk does it carry?
12. How does default `missingQueuesFatal` differ between SMLC and DMLC in 3.2?
13. Why might Spring Boot YAML config fail to apply to a listener using a custom factory?
14. Why must local retry advice be distinguished from broker redelivery?
15. What can change when migrating retry APIs from Spring AMQP 3.2 to 4.0?
16. Why are integration tests against a real RabbitMQ broker necessary during upgrades?
17. Why does message redelivery after container shutdown not by itself prove a broker bug?
18. What evidence actually proves an upgrade did not cause duplicate business processing?

**Suggested Answers:** (1) Different layers have distinct defaults/semantics. (2) Spring AMQP 2.0. (3) SMLC uses internal queues/workers; DMLC uses client threads and `consumersPerQueue`. (4) Two per queue × three queues. (5) More deliveries prefetched without being ACKed/committed yet. (6) The container may raise prefetch to at least the batching value. (7) `AUTO` has the container ACK after callback; `NONE` has the broker not wait for ACK. (8) It must wait for async completion. (9) No; the fatal error handler may reject them. (10) Conversion, validation, mismatch, and certain fatal method errors. (11) Stops DLQ retry loops but may discard messages. (12) SMLC `true`, DMLC `false`. (13) Custom factories may be built/overridden independently. (14) One retries within the same delivery; the other is broker redelivery. (15) Spring Core Retry, Jackson 3, Framework 7. (16) Broker protocol/DLX/prefetch cannot be fully simulated by mocks. (17) Unacked redelivery is standard at-least-once semantics. (18) Unique event IDs and one business commit per event, plus policy-compliant audit/DLQ.

## 21. Summary

When upgrading **Spring AMQP**, three behavioral groups to lock down with contract tests are **container type**, **prefetch/ACK window**, and **error/retry/DLQ handling**. The shift in default prefetch from **1 to 250 in version 2.0** is a classic illustration: business code stays untouched while unacked counts, memory, fairness, ordering, and the duplicate window can change dramatically.

`SimpleMessageListenerContainer` and `DirectMessageListenerContainer` do not share the same threading, concurrency, or batching model. `AcknowledgeMode.AUTO` is not broker auto-ack; `defaultRequeueRejected=true` does not override fatal decisions of `ConditionalRejectingErrorHandler`. Milestones around `x-death`, manual ACK fatals, async listener completion, and Spring Core Retry/Jackson 3 must be checked against **your exact version**.

**Deployment principle:** Never upgrade on hidden defaults. **Pin critical values**, build a compatibility matrix, use a real broker to verify prefetch, ACK/NACK, conversion, retries, DLX, and listener startup/shutdown, and reconcile **business commits + event IDs** before and after canarying.

### Official References

- [Spring AMQP — Changes in 2.0 Since 1.7](https://docs.spring.io/spring-amqp/reference/appendix/previous-whats-new/changes-in-2-0-since-1-7.html): default prefetch 1 → 250, DMLC, and container changes.
- [Spring AMQP 3.2 — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/3.2/amqp/containerAttributes.html): properties table, ACK mode, prefetch, batching, `defaultRequeueRejected`, `missingQueuesFatal`.
- [Spring AMQP 3.2 — Choosing a Container](https://docs.spring.io/spring-amqp/reference/3.2/amqp/receiving-messages/choose-container.html): differences between SMLC and DMLC.
- [Spring AMQP 3.2 — Exception Handling](https://docs.spring.io/spring-amqp/reference/3.2/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal conversion, `x-death`, manual ACK.
- [Spring AMQP 3.2 — Async @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/3.2/amqp/receiving-messages/async-returns.html): ACKs for `CompletableFuture`/`Mono`/`suspend`, version milestones.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC/DMLC concurrency and scaling.
- [Spring AMQP 4.0 — What's New](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html): Framework 7, Spring Core Retry, Jackson 3, and API changes.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Boot auto-config and selecting listener types.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): how RabbitMQ handles `basic.qos` and bounds unacked deliveries.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK/requeue semantics and redelivery.
