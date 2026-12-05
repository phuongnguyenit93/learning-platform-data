# Stopping Listeners on Fatal Errors by Supported Version

In **Spring AMQP**, a message whose format cannot be converted can cause a consumer to fail repeatedly. Yet what should happen with that "unrecoverable" (*fatal*) failure? Some systems want to **remove the bad message from the main stream** so other messages keep flowing; others prefer to **stop the current listener**, keeping the message in the queue for investigation or another consumer to pick up. The two choices carry very different operational implications.

Specifically, starting in **Spring AMQP 4.1**, `ConditionalRejectingErrorHandler` supports the **`stopListenerOnFatal`** option. When enabled, a fatal-classified error can **stop the listener container and requeue the message**, instead of the conventional path of **rejecting without requeue**. Earlier versions **do not have** this setter; never copy 4.1+ configuration into a project running Spring AMQP 3.x or 4.0.

This lesson belongs to the **Error Handling** chapter of the **SPRING_AMQP** module. We will separate three meanings of "fatal" at the **message**, **consumer**, and **startup** levels, build a `RabbitTemplate`–exchange–queue–binding–`@RabbitListener` example, compare policies across versions, monitor state, and design retries, dead-lettering, acknowledgements, transactions, and observability to run reliable asynchronous systems.

## 1. Three Meanings of "Fatal" to Keep Separate

A log line containing `fatal` does **not automatically** mean the entire application must shut down. In Spring Rabbit, at least three contexts must be distinguished:

| Scope | Example | Decision Maker | Possible Outcomes |
| --- | --- | --- | --- |
| **Fatal during message processing** | Bad JSON, DTO conversion failure, validation failure, custom exception marked unrecoverable | `ConditionalRejectingErrorHandler` + `FatalExceptionStrategy` | Reject without requeue; or **stop listener when `stopListenerOnFatal` is enabled in 4.1+** |
| **Fatal at consumer level** | Cannot register consumer, queue declaration mismatch, or auth error deemed fatal by policy | Listener container, fatal/recovery flags | Consumer/container stops or app fails startup |
| **Fatal at JVM level** | A severe `java.lang.Error` on a container thread | `javaLangErrorHandler` and process policy | May terminate the **entire JVM**, completely different from message errors |

```mermaid
flowchart TD
    P["RabbitMQ delivery"] --> C["Listener container"]
    C --> V{"Where did the error occur?"}
    V -->|"Conversion / business handling"| H["ConditionalRejectingErrorHandler"]
    H --> F{"FatalExceptionStrategy.isFatal?"}
    F -->|"No"| R["Default requeue / retry / error policy"]
    F -->|"Yes, pre-4.1 or option false"| X["Reject without requeue<br/>DLX if configured"]
    F -->|"Yes, Spring AMQP 4.1+<br/>stopListenerOnFatal=true"| S["Stop current listener<br/>Requeue message"]
    V -->|"Consumer startup / queue / auth"| Q["Container fatal/recovery flags"]
    Q --> D["Fail startup, stop, or recovery"]
    V -->|"JVM Error"| E["JavaLangErrorHandler"]
```

In this lesson, **"stopping the listener on fatal errors"** primarily targets the new **`stopListenerOnFatal` branch in Spring AMQP 4.1+**. The other fatal policies are explained so you do not confuse them when reading exceptions or consumer failure events.

## 2. Fatal Message Handling Policy Before and From Spring AMQP 4.1

Spring AMQP commonly wraps listener method errors in `ListenerExecutionFailedException`. By default, `ConditionalRejectingErrorHandler` classifies certain errors unfixable by retry—especially conversion failures happening **before `@RabbitListener` is invoked**.

### 2.1. Traditional Default: Reject Message, Keep Consumer Running

Since Spring AMQP **1.3.2**, the default error handler is `ConditionalRejectingErrorHandler`. For errors determined to be fatal, the handler throws `AmqpRejectAndDontRequeueException`, instructing the container to **reject without requeueing** via the corresponding mechanism. If the queue has a valid DLX and binding, the message can be dead-lettered; otherwise it may be dropped.

Points to remember:

- **A fatal message does not mean a fatal listener** under the traditional policy.
- There is no need to halt the consumer just because one message fails deserialization; other messages can keep processing.
- `defaultRequeueRejected=true` **does not override** `AmqpRejectAndDontRequeueException`.
- Conversion errors typically happen before business code runs, so a `try/catch` inside `@RabbitListener` will not catch them.

### 2.2. New Option in 4.1: `stopListenerOnFatal`

Per [Spring AMQP 4.1 – Exception Handling](https://docs.spring.io/spring-amqp/reference/4.1/amqp/exception-handling.html), the boolean **`stopListenerOnFatal`** option on `ConditionalRejectingErrorHandler` lets the handler throw **`FatalListenerExecutionException`** instead of **`AmqpRejectAndDontRequeueException`**.

When supported by the container and configured properly:

1. The handler receives an exception from the listener/adapter/converter.
2. `FatalExceptionStrategy` classifies the error as fatal.
3. `stopListenerOnFatal=true` selects the **consumer-fatal** error branch.
4. The listener container **stops consuming further**.
5. The offending message is **requeued**, giving another consumer on the queue a chance to pick it up.

**Do not enable `stopListenerOnFatal=true` by default on every queue.** If all replicas run the exact same code and incompatible schema, the message may just hop to another consumer and stop it too. Eventually the system can end up with **zero healthy consumers** while backlog piles up. This is a protection/coordination policy, not an automatic poison-message filter.

### 2.3. Version Compatibility Table

| Spring AMQP Version Line | Relevant Mechanism | Design Conclusion |
| --- | --- | --- |
| Before **1.3.2** | Lacked modern `ConditionalRejectingErrorHandler` default behavior | Handle errors using older APIs; do not assume newer defaults |
| **1.3.2+** | `ConditionalRejectingErrorHandler`: fatal message → reject without requeue | Removes poison messages from the main path so listeners keep running |
| **1.6.3+** | Default fatal list adds `NoSuchMethodException`, `ClassCastException`; supports extending `isUserCauseFatal` | Can include custom business exceptions in fatal policy |
| **2.1+** | `discardFatalsWithXDeath` curbs DLQ → TTL → main queue loops for fatal messages carrying `x-death` | Verify topology and DLQ expectations when messages return |
| **2.1.9+** | `rejectManual` defaults to rejecting certain fatal errors without requeue even in `MANUAL` | Do not assume the method can manually ACK/NACK when pre-call conversion fails |
| **3.x and 4.0** | Above reject/fatal strategies; **does not support `setStopListenerOnFatal` yet** | Intentional pausing requires a separate lifecycle orchestration path |
| **4.1+**, including **4.2** | Adds `setStopListenerOnFatal(true)` to stop listener and requeue on fatal | Enables stop-listener policy, but requires monitoring sibling consumers and backlog |

This table reflects **Spring AMQP API milestones**, not guesses from Spring Boot version numbers. A Spring Boot BOM may manage a specific Spring AMQP version; **check actual resolved dependencies** before using an API. Never bump `spring-rabbit` alone while ignoring compatibility with Spring Framework, Jackson, and the RabbitMQ client.

## 3. Which Errors Does `ConditionalRejectingErrorHandler` Treat as Fatal?

Across the Spring AMQP versions discussed above, the default list commonly includes:

| Error Type (Shortened Packages Noted) | When Does It Occur? | Fixable by Immediate Retry with Same Payload? |
| --- | --- | --- |
| `org.springframework.amqp.support.converter.MessageConversionException` | `MessageConverter` cannot turn body/properties into valid target type | Usually **no** if payload/schema is permanently broken |
| `org.springframework.messaging.converter.MessageConversionException` | Additional conversion for `@RabbitListener` method fails | Usually requires fixing producer/consumer contract |
| `org.springframework.messaging.handler.annotation.support.MethodArgumentNotValidException` | Listener argument fails validation | Usually requires handling bad message or evolving contract |
| `MethodArgumentTypeMismatchException` | Argument type mismatch after conversion | Must fix type mapping/method signature |
| `NoSuchMethodException`, `ClassCastException` | Adapter cannot locate method or cast fails | Usually config/code defect; in default list since 1.6.3 |

**Not every `RuntimeException`, HTTP timeout, or JDBC exception is fatal by default.** For example, a brief database outage can recover; a bounded retry with backoff is far better than halting every consumer immediately.

### 3.1. Adding Application Exceptions Intentionally

In versions offering `ConditionalRejectingErrorHandler.DefaultExceptionStrategy`, you can override `isUserCauseFatal(Throwable)` to extend classification rules. For example, when a payload carries an unsupported schema version, the application can mark a dedicated exception as fatal instead of flagging every `IllegalArgumentException`.

```java
// Place in an application class file.
public class UnsupportedOrderSchemaException extends RuntimeException {
    public UnsupportedOrderSchemaException(String message) {
        super(message);
    }
}
```

Your fatal strategy extension must be wired onto the **exact container factory or listener container**. When multiple `@RabbitListener`s use separate factories, changing factory A's error handler leaves factory B's listeners untouched.

**Warning:** widening the fatal list to "any exception" will stop listeners on transient hiccups or reject messages that could have recovered. Structure your fatal taxonomy into **unfixable data errors**, **configuration defects**, and **transient infrastructure failures**.

## 4. Spring AMQP 4.1+ Example: Stopping the Listener on Fatal Errors

This is the centerpiece example of the lesson. **Use only with Spring AMQP 4.1+**, where `ConditionalRejectingErrorHandler.setStopListenerOnFatal(boolean)` exists. It uses `SimpleRabbitListenerContainerFactory`, `@RabbitListener`, and a custom exception for safe local testing.

### 4.1. Dependency Configuration and Local RabbitMQ

With a compatible Spring Boot parent/BOM:

```xml
<!-- pom.xml -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example `application-local.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
```

These values **assume a test broker with that user/vhost already configured**, not production credentials. Real environments require secrets, TLS, and least-privilege accounts. When the app runs inside another container, `localhost` typically does **not** point to the RabbitMQ container.

### 4.2. Simple Topology to Observe Requeue Impact

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FatalPolicyTopology {
    public static final String EXCHANGE = "orders.fatal.demo";
    public static final String QUEUE = "orders.fatal.queue";
    public static final String ROUTING_KEY = "orders.check";

    @Bean
    DirectExchange fatalDemoExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue fatalDemoQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding fatalDemoBinding(Queue fatalDemoQueue,
                             DirectExchange fatalDemoExchange) {
        return BindingBuilder.bind(fatalDemoQueue)
                .to(fatalDemoExchange)
                .with(ROUTING_KEY);
    }
}
```

The example keeps the queue **without a DLX** so you can easily observe the message being requeued after the listener stops. In production, configure appropriate DLX/DLQ or quarantine policies; never test consumer-halting poison messages on a real business queue.

### 4.3. Factory with `stopListenerOnFatal`

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FatalStopListenerConfiguration {

    @Bean("stopOnFatalRabbitListenerFactory")
    SimpleRabbitListenerContainerFactory stopOnFatalRabbitListenerFactory(
            ConnectionFactory connectionFactory) {

        ConditionalRejectingErrorHandler.DefaultExceptionStrategy strategy =
                new ConditionalRejectingErrorHandler.DefaultExceptionStrategy() {
                    @Override
                    protected boolean isUserCauseFatal(Throwable cause) {
                        return cause instanceof UnsupportedOrderSchemaException;
                    }
                };

        ConditionalRejectingErrorHandler errorHandler =
                new ConditionalRejectingErrorHandler(strategy);

        // Spring AMQP 4.1+ ONLY.
        errorHandler.setStopListenerOnFatal(true);

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setErrorHandler(errorHandler);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        return factory;
    }
}
```

Explanation:

1. `DefaultExceptionStrategy` still applies built-in fatal checks; overriding `isUserCauseFatal` adds `UnsupportedOrderSchemaException`.
2. `setStopListenerOnFatal(true)` takes effect **only when the strategy classifies an error as fatal**; other errors follow normal handling.
3. `setConcurrentConsumers(1)` and `setPrefetchCount(1)` make the lab easy to observe; this is not a default production throughput recommendation.
4. The factory bean is named `stopOnFatalRabbitListenerFactory`. Only listeners pointing to this factory inherit the policy.
5. A manually constructed factory does not automatically inherit every setting from Boot's default factory (converters, retries, acknowledgement, observation, etc.). In production, if you want Boot-configured settings, use the **factory configurer from your Boot version's package** and apply the fatal policy last; this example keeps them separate to avoid Boot-version package coupling.

**Do not try running `setStopListenerOnFatal` on Spring AMQP 3.1/3.2/4.0**: without the API, the project will not compile. If you cannot upgrade yet, see section 6 for alternative bounded pause mechanisms.

### 4.4. Listener Consuming Messages

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderSchemaGuardListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrderSchemaGuardListener.class);

    @RabbitListener(
        id = "orderSchemaGuard",
        queues = FatalPolicyTopology.QUEUE,
        containerFactory = "stopOnFatalRabbitListenerFactory"
    )
    public void consume(String payload) {
        if (payload.startsWith("schema:v99:")) {
            throw new UnsupportedOrderSchemaException(
                    "Schema version is not supported");
        }

        log.info("Accepted order message, chars={}", payload.length());
        // Production: validate payload, DB transaction, and idempotency.
    }
}
```

In this example, invalid payloads are clearly tagged to test the **custom fatal strategy**. In a real system where the listener accepts `byte[]` or a JSON DTO, configure the matching `MessageConverter`; conversion errors can occur **before `consume` runs**.

### 4.5. Publisher Sending Two Test Messages

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderFatalDemoPublisher {
    private final RabbitTemplate template;

    public OrderFatalDemoPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String payload) {
        template.convertAndSend(
                FatalPolicyTopology.EXCHANGE,
                FatalPolicyTopology.ROUTING_KEY,
                payload);
    }
}
```

When testing:

```java
publisher.publish("schema:v1:ORD-1001");
publisher.publish("schema:v99:ORD-1002");
```

This snippet assumes the `publisher` bean is injected in a runner or test. Client publish order **does not guarantee** processing order if multiple consumers, redeliveries, or another topology exist; with one demo consumer and prefetch 1, observations are usually predictable.

Expected outcome after `schema:v99` arrives in **Spring AMQP 4.1+** with the error handler properly wired:

- The exception is flagged fatal.
- The container **stops consuming further**.
- The failing message is **requeued** at the broker; if another consumer listens on the same queue, it may receive it.
- In a single-consumer setup, the queue holds the message in `Ready` state with **zero active consumers** for that listener.
- **Do not expect the message to immediately enter a DLQ** along this stop/requeue branch.

**If another consumer also cannot understand schema v99**, delivering to it triggers the same failure and stops that listener too. This feature suits pausing for investigation or handing off to a genuinely capable consumer; otherwise prefer reject/DLQ/quarantine.

## 5. Monitoring Stopped Listeners and Controlled Recovery

`RabbitListenerEndpointRegistry` looks up the container for a listener with an explicit ID:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class FatalListenerOperations {
    private final RabbitListenerEndpointRegistry registry;

    public FatalListenerOperations(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public boolean isRunning() {
        MessageListenerContainer container =
                registry.getListenerContainer("orderSchemaGuard");
        return container != null && container.isRunning();
    }

    public void restartAfterFix() {
        MessageListenerContainer container =
                registry.getListenerContainer("orderSchemaGuard");
        if (container == null) {
            throw new IllegalStateException("Listener ID not registered");
        }
        if (!container.isRunning()) {
            // Invoke only after root cause is fixed and operations approve.
            container.start();
        }
    }
}
```

Never hook `restartAfterFix()` onto a timer that **blindly restarts** whenever `isRunning=false`: if the payload remains unprocessable, the listener enters an infinite stop/start cycle. Before restarting, verify the **root cause is fixed**, inspect queue state, check other consumers, and plan how to handle or replay the failing message.

### Consumer Events and Container State

In Spring AMQP, `ListenerContainerConsumerFailedEvent` carries `reason`, `fatal`, and `throwable`; it is helpful for correlating consumer incidents with logs and RabbitMQ Management. Example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class FatalConsumerEventLogger {
    private static final Logger log =
            LoggerFactory.getLogger(FatalConsumerEventLogger.class);

    @EventListener
    public void onConsumerFailure(ListenerContainerConsumerFailedEvent event) {
        Throwable error = event.getThrowable();
        log.warn("Consumer failure, fatal={}, reason={}, exceptionType={}",
                event.isFatal(),
                event.getReason(),
                error == null ? "none" : error.getClass().getSimpleName());
    }
}
```

**Do not equate `event.isFatal()` with the return value of `FatalExceptionStrategy.isFatal()`.** One classifies **consumer-level failure**, while the other classifies **message-processing exceptions**. Not every method failure emits a `ListenerContainerConsumerFailedEvent`. Cross-check `isRunning()`, broker consumer counts, logs, and live tests.

When running multiple replicas, **one JVM's** registry only knows about listeners inside that JVM. Stopping `orderSchemaGuard` on pod A **does not stop** the consumer on pod B; aggregate state across all replicas before concluding a queue has no consumers.

## 6. What If You Are on Spring AMQP 3.x or 4.0?

On versions **lacking** `setStopListenerOnFatal`, never try faking the API via reflection or calling `container.stop()` directly from the `ErrorHandler`/consumer thread. Stopping synchronously from the listener thread can block shutdown, disrupt acknowledgements, or deadlock depending on the container.

Better options:

| Goal | Approach on Older Versions | Limitation |
| --- | --- | --- |
| Schema-invalid message, keep consumer running | Default `ConditionalRejectingErrorHandler` + DLX/DLQ | Message is rejected and leaves the main queue |
| Let operators pause a listener after an alert | Emit internal event/metric and **orchestrate stop outside the consumer thread** via registry | Must decide ack/requeue/stop timing; not identical to the 4.1 feature |
| Retry transient errors | Spring Retry advice with max attempts/backoff, or a retry queue | Must design behavior when retries exhaust |
| Let another consumer process it | Route by schema/capability, dedicated queues, or orchestrated handoff | Requeueing alone cannot guarantee another consumer runs compatible code |
| Use native `stopListenerOnFatal` policy | Upgrade to **Spring AMQP 4.1+** via compatible BOM | Requires migration testing and checking runtime prerequisites |

### Example Default Reject Policy in Older Lines

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;

// Snippet inside corresponding @Bean factory, applicable to 3.x lines:
SimpleRabbitListenerContainerFactory factory =
        new SimpleRabbitListenerContainerFactory();
factory.setConnectionFactory(connectionFactory);
factory.setErrorHandler(new ConditionalRejectingErrorHandler());
// No setStopListenerOnFatal() available here.
```

In older lines, `ConditionalRejectingErrorHandler` still classifies fatal errors and **rejects without requeueing** per policy. With a valid DLQ, failing messages move aside for inspection while other traffic continues. That is usually a **sensible default** when every consumer runs the same version.

### Why Can't a `catch` Inside `@RabbitListener` Handle It Automatically?

JSON, validation, or type-conversion errors can happen **before Spring invokes the listener method**. Therefore:

```java
@RabbitListener(queues = "orders.fatal.queue")
public void consume(OrderEvent event) {
    try {
        // CANNOT catch conversion errors occurring before entering this method.
    } catch (RuntimeException ex) {
        // ...
    }
}
```

This snippet merely illustrates the limitation; `OrderEvent` is assumed to be a project DTO. To classify fatal errors right at the conversion layer, **error handlers/`FatalExceptionStrategy`** are the right extension points.

## 7. Other Fatal Policies That Can Stop a Consumer or Container

`stopListenerOnFatal` is not Spring AMQP's only fatal mechanism. When debugging a "self-stopping listener," inspect container attributes too:

| Policy / Attribute | Context | Typical Behavior | Notes |
| --- | --- | --- | --- |
| `missingQueuesFatal` | **None** of the container's configured queues exist on the broker | When `true` (default in SMLC), can **fail application startup** or stop container after retries if queues vanish | Differs from one missing queue among many; `false` usually keeps recovering |
| `mismatchedQueuesFatal` | Queue on broker conflicts with declared properties/arguments | When `true`, **fails startup** or **stops when detected during recovery** | Defaults to `false`; requires appropriate `RabbitAdmin` wiring |
| `possibleAuthenticationFailureFatal` | Java client throws `PossibleAuthenticationFailureException` | When `true`, may fail startup; when `false`, container attempts recovery | Defaults differ between SMLC/DMLC; check your framework version |
| `statefulRetryFatalWithNullMessageId` | Using **stateful retry** on a message missing `messageId` | Defaults to **stopping the consumer** per retry semantics; if `false`, rejects without requeue | Applies only to stateful retry, not every `@RabbitListener` |
| `javaLangErrorHandler` | Container thread catches a **`java.lang.Error`**, not a regular business exception | Current lines default to calling `System.exit(99)` | This is a **process-level policy**; check exact version |
| `stopListenerOnFatal` | `FatalExceptionStrategy` marks a message error fatal | **4.1+**: stops listener and requeues when enabled | Absent in 3.x/4.0; not a startup flag |

### 7.1. `missingQueuesFatal`: Missing Queues at Startup

With `missingQueuesFatal=true` (default in current SMLC configs), if **no queues are available**, listener initialization can fail at startup. If queues are deleted while the container is running, consumers typically retry declaration/restart per retry intervals before the container stops.

With `missingQueuesFatal=false`, the container keeps running **recovery** instead of failing fast, using `recoveryInterval` or backoff. This helps in dev/test when brokers/queues initialize asynchronously, but **can mask topology deployment failures** in production if unalerted.

### 7.2. `mismatchedQueuesFatal`: Inequivalent Queue Declarations

If a queue already exists with different `durable`, `autoDelete`, `x-message-ttl`, type, or arguments, RabbitMQ returns `406 PRECONDITION_FAILED` on inequivalent declarations. `mismatchedQueuesFatal=true` lets the container **fail fast** when Spring/`RabbitAdmin` detects the mismatch. Never fix this by resetting consumers forever; align topology/policies and plan a queue migration.

### 7.3. Authentication Failures and Stateful Retry

`possibleAuthenticationFailureFatal` controls whether startup fails when authentication fails or whether the client keeps retrying. **Never set it to `false` in production to hide invalid usernames/passwords**; retrying bad credentials endlessly generates log noise without recovering.

With **stateful retry**, a message lacking `messageId` cannot generate a stable retry key. Spring AMQP lines supporting `statefulRetryFatalWithNullMessageId` default to treating this as **consumer-fatal**; setting it to `false` rejects without requeue after the retry step rather than halting the consumer. This mechanism is **distinct** from `ConditionalRejectingErrorHandler.stopListenerOnFatal`.

### 7.4. Java `Error` Is Not a `RuntimeException`

`javaLangErrorHandler` targets `java.lang.Error` instances. Per **Spring AMQP 4.2** container documentation, the default calls `System.exit(99)`; older lines (e.g., 2.2.x) had different defaults. Never document in runbooks that **"fatal errors always only stop the listener"**: check the exception type, `JavaLangErrorHandler`, and version. Never swap in a no-op handler just to keep a compromised JVM alive without assessing consequences.

## 8. Decision Matrix: Reject, Stop, Retry, or Fail-Fast?

| Incident | Option to Consider | Why |
| --- | --- | --- |
| One unparseable JSON message while others are valid | **Reject without requeue + DLQ** | Preserves throughput and isolates poison message |
| Producer emits new schema unsupported by current listener, compatible consumer exists | **Stop listener on fatal (4.1+) + requeue**, plus version coordination | Gives compatible consumers a chance without infinite failure on older replica |
| Every consumer runs the same incompatible schema version | **Quarantine/DLQ** or controlled stop; avoid cascading requeue | Requeueing can halt every replica |
| Temporary broker disconnect | **Recovery with backoff** | Not a permanent message-fatal error |
| Production queue missing due to incomplete topology deploy | **Fail-fast or high-severity alert** via `missingQueuesFatal` | Avoids app reporting healthy with zero active consumers |
| Broker queue conflicts with declared arguments | **Fail-fast + fix topology schema** | Retrying cannot fix immutable queue arguments |
| Missing `messageId` during stateful retry | Supply proper event ID or configure null-ID policy deliberately | Prevents surprise halts or unreliable deduplication |
| DB timeout / HTTP 503 | **Bounded retry/backoff**, then DLQ/quarantine | Recoverable; stopping the listener may be excessive |
| JVM `OutOfMemoryError` or similar severe failure | Follow runtime process/JVM policy | Cannot be treated as a normal payload error |

**A sound strategy is not "stop as aggressively as possible."** In message-driven systems, halting a consumer group makes queue `Ready` counts climb toward disk/TTL/overflow limits. If adopting stop-on-fatal, prepare **alerts, runbooks, backlog capacity, and a recovery plan**.

## 9. Hands-On Verification of `stopListenerOnFatal` Locally

### 9.1. Scenario A — Valid Message

1. Run Spring Boot **with Spring AMQP 4.1+** and `stopOnFatalRabbitListenerFactory`.
2. Verify RabbitMQ has exchange `orders.fatal.demo`, queue `orders.fatal.queue`, and binding `orders.check` in the right virtual host.
3. Publish `schema:v1:ORD-1001`.
4. Observe `OrderSchemaGuardListener.consume` runs and `registry.getListenerContainer("orderSchemaGuard").isRunning()` is `true`.
5. Under default AUTO ack, the container ACKs once the handler completes cleanly.

### 9.2. Scenario B — Fatal Unsupported Schema

1. Publish `schema:v99:ORD-1002` with no other consumers on the queue.
2. Observe `UnsupportedOrderSchemaException`, error handler fatal classification, and the **listener stopping**.
3. Verify the queue's consumer count drops on the broker; the message sits in `Ready` after requeue.
4. **Do not call start immediately** before fixing the consumer or draining/routing the offending message.
5. Once schema support or a remediation plan is ready, restart via the registry and verify backlog drains.

**Ensure you tested the actual feature:** If instead of stopping, the message gets rejected to a DLQ while the consumer keeps running, verify that the app truly runs **Spring AMQP 4.1+**, uses the right factory and error handler, and that the strategy marks the exception fatal.

### 9.3. Scenario C — `stopListenerOnFatal` Disabled

In a separate test run, set:

```java
// Spring AMQP 4.1+; restores traditional policy for fatal messages.
errorHandler.setStopListenerOnFatal(false);
```

Resend the same poison message. With the fatal strategy active, the usual result is **reject without requeue**, while the listener continues serving other messages. **Configure DLX/DLQ** if you do not want failing messages dropped. Compare consumer count, `Ready`, `Unacked`, and DLQ depth across both runs.

### 9.4. Scenario D — Two Consumers, One Fatal Message

Run two replicas/containers on the **test queue**, where one supports schema v99 and the other does not. With stop-on-fatal enabled on the older consumer:

1. The message may be delivered to the older consumer and trigger a fatal error.
2. The older consumer stops and the message requeues.
3. The newer consumer can receive and process it cleanly.

This tests **handoff**, not capability-based routing; RabbitMQ does not inherently know which consumer understands a schema. If neither consumer supports it, both can halt and leave the message unprocessed. Inspect `redelivered`, idempotency outcomes, consumer counts, and final state.

### 9.5. Scenario E — Non-Fatal Error

In a test listener, throw a distinct transient error **excluded** from the fatal strategy. Under default config, the container may reject/requeue and the broker may redeliver rapidly, forming a loop. To test safely, configure bounded retries/backoff or a clear test stop condition. Being **non-fatal** does not make infinite retries safe.

## 10. Relationship with Acknowledgements, DLQ, and Retries

```mermaid
flowchart TD
    Q[("Work queue")] --> L["@RabbitListener"]
    L -->|"OK"| ACK["Consumer ACK"]
    L -->|"Fatal + default policy"| R["Reject, requeue=false"]
    R --> DLX{"DLX and binding exist?"}
    DLX -->|"Yes"| DLQ[("DLQ")]
    DLX -->|"No"| DROP["Discard per broker policy"]
    L -->|"Fatal + 4.1 stopListenerOnFatal"| STOP["Stop container<br/>Requeue delivery"]
    STOP --> Q
    L -->|"Transient"| RETRY["Retry + backoff / retry queue"]
    RETRY -->|"Exhausted"| DLX
```

### 10.1. AUTO and MANUAL Acknowledgement

- Under `AcknowledgeMode.AUTO`, the Spring container ACKs when the method completes; on error, the error handler/container policy decides reject/requeue.
- Under `AcknowledgeMode.MANUAL`, listener code settles deliveries; yet **conversion errors can happen before the method**, so since **Spring AMQP 2.1.9**, `ConditionalRejectingErrorHandler` defaults to **rejecting fatals even in MANUAL** via `rejectManual`.
- `stopListenerOnFatal=true` is a **distinct branch** halting the listener and requeueing per 4.1+ mechanics. Do not mechanically combine every policy and assume a message was simultaneously rejected to a DLQ and kept in the main queue.
- Never call `basicAck` manually in AUTO mode or ACK an already-settled delivery; wrong channel/tag usage can trigger `406 PRECONDITION_FAILED`.

### 10.2. A DLQ Does Not Appear Merely from Having an Error Handler

For rejected non-requeued messages to reach a DLQ, a valid **dead-letter exchange** and binding/policy must exist. Quorum queues also impose limits, dead-lettering modes, and delivery limits depending on RabbitMQ version. Even with a DLX, manage DLQ depth, retention, analysis, and controlled replays.

When `stopListenerOnFatal=true` requeues the message, **not seeing it immediately enter the DLQ** matches the stop policy. Check whether another consumer picked it up, queue type, delivery limits, and broker policies before judging what happens across repeated failures.

### 10.3. Fatal Messages and Publisher Confirms Are Independent

`RabbitTemplate.convertAndSend()` can finish publishing and receive a broker publisher ACK **before** the consumer hits a schema error. A failure inside `@RabbitListener` does not retroactively turn a prior publish into a publisher NACK. Producer confirms/returns and consumer ack/reject/requeue are **two separate boundaries**.

If a consumer updates the DB and crashes before ACKing, the message can redeliver even when code is non-fatal. Use a **stable `eventId`, unique constraints, and idempotent handlers**. When both committing to a DB and publishing events, consider a **transactional outbox**, because DB transactions and RabbitMQ consumer ACKs do not form an atomic distributed exactly-once transaction.

## 11. Observability and Alerting: Listener Stops Must Be Visible

When stop-on-fatal is enabled, a stopped consumer is **intentional policy behavior** yet still a **serious operational event**. Monitor:

| Signal | Where to Observe | Meaning |
| --- | --- | --- |
| `getListenerContainer(id).isRunning()` | Spring registry on **each instance** | Is the container lifecycle still running? |
| Queue consumer count | RabbitMQ Management/metrics | Are real consumers registered, including across replicas? |
| `Ready` / `Unacked` | Broker | Are messages waiting or delivered without ACK? |
| Consumer failure events / fatal logs | Spring application | Did the consumer hit a fault or stop by policy? |
| Fatal classification count | Custom metric from error handler/logs | How many messages were classified unrecoverable? |
| Redelivery rate, `redelivered` | Broker and headers | Are messages redelivering to other consumers? |
| DLQ depth / dead-letter reason | RabbitMQ | Were messages removed from the main queue? |
| Publish rate vs. ack rate | Broker | Is the producer still publishing while consumers are stopped? |
| Outbox pending / consumer idempotency | Application/DB | Is business flow advancing and avoiding duplicate effects? |

Do not treat `isRunning=true` as proof the consumer is healthy and connected; the container could be in **recovery**. Conversely, `isRunning=false` could reflect an intentional stop or the fatal policy. Correlate events, logs, broker state, and deployment timelines.

### Runbook When a Listener Stops After a Fatal Error

1. Identify **instance**, listener ID, queue, broker vhost, Spring AMQP version, and active factory.
2. Confirm whether `stopListenerOnFatal` is enabled; inspect the exception type and `FatalExceptionStrategy` path.
3. Inspect queue `Ready`, `Unacked`, active consumer count, DLQ, and redacted message headers.
4. Check whether sibling replicas are still consuming or also stopped; avoid mass-restarting while poison messages sit in the queue.
5. Decide whether to **patch the consumer**, **quarantine the message**, **change routing/schema**, or **hand off to a compatible version**.
6. Restore individual listeners/instances under controlled observation; watch backlog, redeliveries, and new errors.
7. Audit root cause, timestamps, operator, and before/after state; never log payloads containing sensitive data.

Never expose an unauthenticated public `/restart-all-listeners` endpoint. Start/stop operations by ID must require authentication, operational authorization, and review of pending messages first.

## 12. Common Design Mistakes

| Misconception | Consequence | How to Fix |
| --- | --- | --- |
| "Fatal always stops listeners in all Spring AMQP versions." | False: traditional default rejects the message so the container keeps running | Distinguish 4.1+ `stopListenerOnFatal` from default handler |
| "Having `FatalListenerExecutionException` in older releases means `stopListenerOnFatal` exists." | Code fails to compile on 3.x/4.0 | Verify exact **method** API for your version |
| "Requeue guarantees the message finds a healthy consumer." | Sibling consumers may hit the same schema error and stop too | Check capabilities, version routing, and DLQ/quarantine |
| "A fatal `ListenerContainerConsumerFailedEvent` equals the fatal strategy." | Stops wrong listener or fires wrong alerts | Separate consumer failures from message errors |
| "`defaultRequeueRejected=false` stops the listener." | Only changes delivery settlement; not a stop command | Use 4.1+ stop-on-fatal or lifecycle orchestration |
| "Any exception inside a method is fatal." | Transient DB glitches get over-classified | Maintain an exception taxonomy and retry/backoff |
| "Restarting continuously will clear the bad message." | Stop/start loops, higher cost, and growing backlog | Fix schema or quarantine message before restarting |
| "The message entered the DLQ even with stop-on-fatal on." | DLQ stays empty because message requeued | Align policy expectations with broker queue state |
| "Setting `missingQueuesFatal=false` fixes missing queues." | Service runs while consuming nothing | Declare topology properly with readiness/alerts |
| "`javaLangErrorHandler` only stops the consumer." | Current versions may exit the whole process | Check `JavaLangErrorHandler` and version docs |
| "AUTO ACK proves DB committed exactly once." | Redelivery can still cause duplicate side effects | Use proper transactions and idempotency |

## 13. Checklist and Self-Check Questions

Checklist before enabling `stopListenerOnFatal` on a listener:

- [ ] Verified **Spring AMQP 4.1+** and `ConditionalRejectingErrorHandler.setStopListenerOnFatal` API.
- [ ] Understood 3.x/4.0 default behavior: fatal messages reject without requeue rather than stopping the listener.
- [ ] Distinguished message-fatal, consumer-startup fatal, and JVM-level Java `Error`.
- [ ] `FatalExceptionStrategy` classifies errors **intentionally**, not treating every exception as fatal.
- [ ] The factory actually used by `@RabbitListener` has the desired error handler attached.
- [ ] Tested **valid ACK**, **fatal message**, **non-fatal/transient error**, and stop/requeue on an isolated broker.
- [ ] Planned handling when **all replicas fail to support** the message, preventing fleet-wide halts.
- [ ] Know how to observe `RabbitListenerEndpointRegistry`, consumer count, `Ready`/`Unacked`, redeliveries, and DLQ.
- [ ] Established a per-ID restart runbook post-fix with permissions and auditing.
- [ ] Assessed effects of queue TTL, length limits, quorum delivery limits, and DLX policies.
- [ ] Put idempotency, retry/backoff, publisher confirms/returns, and transaction boundaries in place.

Self-check:

1. Prior to Spring AMQP 4.1, what does `ConditionalRejectingErrorHandler` typically do when a message fails deserialization?
2. How does `stopListenerOnFatal=true` change the exception emitted by the handler, and where does the offending message go?
3. Why does `getListenerContainer(id).isRunning()==false` not prove every replica has stopped?
4. What can happen if a schema-unsupported message arrives when stop-on-fatal is enabled across **all** consumers?
5. How do `missingQueuesFatal`, `mismatchedQueuesFatal`, and `statefulRetryFatalWithNullMessageId` differ fundamentally from `stopListenerOnFatal`?
6. Why does a fatal handler not replace publisher confirms, consumer ACKs, or idempotency?
7. If a queue has a DLX yet the message stays in the main queue after a fatal error, which policy should you check first?

## 14. Official Documentation by Version

- [Spring AMQP 4.1 – Exception Handling](https://docs.spring.io/spring-amqp/reference/4.1/amqp/exception-handling.html): introduces **`stopListenerOnFatal`**, `FatalListenerExecutionException`, and fatal classification.
- [Spring AMQP 4.2 – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): current reference on fatal error handling, `discardFatalsWithXDeath`, `rejectManual`, and stop-on-fatal.
- [Spring AMQP 3.1 – Exception Handling](https://docs.spring.io/spring-amqp/reference/3.1/amqp/exception-handling.html): reference for **pre-4.1** behavior.
- [Spring AMQP – Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `missingQueuesFatal`, `mismatchedQueuesFatal`, `possibleAuthenticationFailureFatal`, `statefulRetryFatalWithNullMessageId`, and `javaLangErrorHandler`.
- [Spring AMQP – Resilience, Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): stateful retry and behavior when `messageId` is missing.
- [Spring AMQP – Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): `ListenerContainerConsumerFailedEvent`, consumer recovery, and lifecycle.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): separating publisher and consumer acknowledgements.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering, queue policies, and DLQ operations.

**Key takeaway:** In Spring AMQP, **fatal messages** have long been handled by `ConditionalRejectingErrorHandler` via **reject without requeue** to keep poison messages from spinning endlessly. **Starting in 4.1**, **`stopListenerOnFatal=true`** switches to **stopping the listener and requeueing the message for another consumer**. This is an intentional operational policy that should never be enabled blindly: verify version, factory wiring, sibling consumer compatibility, backlog capacity, DLQs, and restart workflows. Likewise, do not confuse this branch with **startup/consumer** or **JVM** fatal errors, and always protect data with idempotency, proper retries, and broker monitoring.
