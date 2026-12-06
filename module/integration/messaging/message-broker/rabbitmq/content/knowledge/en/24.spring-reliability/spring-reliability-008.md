# MessageRecoverer, RejectAndDontRequeueRecoverer, and RepublishMessageRecoverer

In RabbitMQ systems using **Spring AMQP**, a consumer can fail while processing a message: missing required fields, external service errors, database timeouts, or business validation rejections. Retrying once or twice sometimes resolves transient issues, yet **retries cannot continue indefinitely**. Once attempts are exhausted, the application must decide the message's fate.

Spring AMQP provides the **`MessageRecoverer`** interface for that decision step. Two canonical implementations are **`RejectAndDontRequeueRecoverer`**, which asks the container to reject the delivery so the broker handles dead-lettering, and **`RepublishMessageRecoverer`**, which uses an `AmqpTemplate` to publish the failed message to another exchange. While both aim to stop infinite loops, they yield **different ACK flows, routing paths, metadata, and reliability requirements**.

This lesson belongs to the **Reliability in Spring** chapter of the RabbitMQ module. Examples use Spring Boot, Spring AMQP, exchanges, queues, bindings, routing keys, consumer acknowledgements, and dead-letter queues, while connecting to publisher confirms, backoff retries, quorum queues, and operations during broker incidents.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **when `MessageRecoverer.recover(Message, Throwable)` is invoked** in Spring Retry and when the broker receives ACK/NACK.
2. Distinguish listener-level retries from broker redelivery, DLX/TTL retries, and publisher retries.
3. Configure `RejectAndDontRequeueRecoverer` in `RetryInterceptorBuilder` to route failures to a **DLQ via broker DLX**.
4. Configure `RepublishMessageRecoverer` to proactively publish failed messages to an error exchange while preserving the body and attaching diagnostic metadata.
5. State the risk of **ACKing the original after republishing** without publisher confirms; know when `RepublishMessageRecovererWithConfirms` is needed.
6. Apply bounded retries, backoff, and idempotent processing to avoid poison-message loops.
7. Verify results using Spring Boot, RabbitMQ Management, and deliberate failure scenarios.

## 2. Where Does the Recoverer Sit in the Processing Flow?

With `@RabbitListener`, RabbitMQ delivers messages to a **listener container**; a retry interceptor wraps the listener invocation. Each exception thrown by the listener can trigger a re-invocation per policy. **Only when all permitted attempts are exhausted** is the recoverer called.

```mermaid
flowchart TD
    B["RabbitMQ queue"] --> C["Spring AMQP listener container"]
    C --> R["Spring Retry interceptor"]
    R --> H{"@RabbitListener executes"}
    H -->|Success| A["Container ACK delivery"]
    H -->|Failure, retries left| R
    H -->|Exhausted| M["MessageRecoverer.recover"]
    M --> J{"Recovery strategy"}
    J -->|"RejectAndDontRequeueRecoverer"| N["Throws AmqpRejectAndDontRequeueException"]
    N --> D["Container basic.reject/nack, requeue=false"]
    D --> L["Broker dead-letters via DLX if present"]
    J -->|"RepublishMessageRecoverer"| P["App publishes to error exchange"]
    P -->|Recoverer returns normally| A
    J -->|"Default recoverer"| W["Logs warning, treats message as handled"]
    W --> A
```

Three decisions must be kept separate:

| Decision Point | Component | Example |
|---|---|---|
| Retry immediately or not? | Spring Retry, retry interceptor | `maxAttempts(3)` + backoff |
| What after retries are exhausted? | `MessageRecoverer` | Reject without requeue or republish |
| How does the broker settle the delivery? | Listener container ACK/NACK and DLX/queue | ACK original, dead-letter, or requeue |

**`MessageRecoverer` is not a retry mechanism itself.** It does not count failures; it must be attached to a `RetryOperationsInterceptor` or equivalent Spring Retry configuration. Nor should you call `recoverer.recover(...)` manually inside `@RabbitListener` and assume Spring handles all ACK steps automatically.

## 3. The `MessageRecoverer` Interface and Implementations

The interface lives in package `org.springframework.amqp.rabbit.retry`:

```java
@FunctionalInterface
public interface MessageRecoverer {
    void recover(
            org.springframework.amqp.core.Message message,
            Throwable cause);
}
```

`message` is **Spring's AMQP message**, containing the body and `MessageProperties`, not a POJO pre-converted for `@RabbitListener`. `cause` is the final exception that broke retries; in annotation-driven listeners, it may be wrapped in `ListenerExecutionFailedException`.

| Recoverer | When Retries Exhaust | Broker Settlement on Original | Destination of Failed Message |
|---|---|---|---|
| Default retry interceptor recoverer | Logs warning and finishes recovery | Typically ACKs in `AcknowledgeMode.AUTO` | No error copy in DLQ |
| `RejectAndDontRequeueRecoverer` | Throws `AmqpRejectAndDontRequeueException` | NACK/reject with `requeue=false` | **Source queue's DLX**, if configured on broker |
| `RepublishMessageRecoverer` | Publishes message with added error headers, then returns if send call succeeds | ACKs original once recoverer returns | **Error exchange** configured by app |
| `RepublishMessageRecovererWithConfirms` | Republishes and awaits publisher confirm/return per config | ACKs original if recovery step succeeds | Error exchange, with stronger confirmation checks |
| `ImmediateRequeueMessageRecoverer` | Throws `ImmediateRequeueAmqpException` | Requeues delivery | Source queue, may re-appear very quickly |
| Custom `MessageRecoverer` | Defined by you | Depends on whether callback returns or throws | Database, alerting system, error stream, etc. |

**Warning on the default recoverer:** Once retries are exhausted, configurations without an explicit recoverer can **log and consider the message handled**, causing the delivery to be ACKed instead of entering the DLX. This behavior must be chosen explicitly rather than left to defaults.

### When Should `MessageRecoverer` NOT Be Used?

Not every error belongs in a recoverer: broker authentication failures, inability to establish a connection, unroutable publishes, or bad TLS certificates belong to the **connection/publisher layer**. Handle those in the connection factory, publisher confirms/returns, and broker operations. `MessageRecoverer` handles **messages that already reached a consumer and failed listener execution after retries**.

## 4. ACK, NACK, Redelivery, and Recoverer Choices

In this lesson, listeners use **Spring AMQP's `AcknowledgeMode.AUTO`**: the container ACKs when the listener and advice chain complete normally; unhandled errors are rejected/NACKed per configuration. This is **not** `autoAck=true` in the RabbitMQ Java Client (where the broker marks ACK immediately upon delivery).

Suppose queue `orders.work` has a DLX:

1. Broker delivers message `M` to the Spring container.
2. Listener fails processing `M` repeatedly; Spring Retry exhausts attempts.
3. With `RejectAndDontRequeueRecoverer`, the container rejects/NACKs `M` with `requeue=false`.
4. **The broker** dead-letters it to the configured exchange; if the DLX/binding is wrong, the message may be discarded.

Conversely, with `RepublishMessageRecoverer`:

1. Spring Retry exhausts attempts and invokes the recoverer with `M` and the exception.
2. **The application** publishes a new message based on `M` to the error exchange.
3. The recoverer returns without throwing; in `AUTO` mode, the container **ACKs the original delivery**.
4. The broker **does not dead-letter the original**, because the original was ACKed.

```mermaid
sequenceDiagram
    participant Q as Work queue
    participant L as Spring listener + retry
    participant E as Error exchange / error queue
    Q->>L: Delivery M
    L->>L: Processing fails, retries exhausted
    L->>E: Republish M + error headers
    E-->>L: Publish call returns
    L->>Q: ACK original if recovery returns normally
    Note over L,E: New publish needs separate confirmation
```

**Critical distinction:** When republishing, ACKing the original and publishing the error copy are **two separate actions**. If the error publish is accepted at the client layer yet never actually lands in the error queue, ACKing the original risks losing the message. Use publisher confirms/returns to mitigate this risk, and still design idempotency because retries after failures can produce duplicates.

## 5. Bounded Retries and Backoff

Example configuration:

```java
RetryInterceptorBuilder.stateless()
        .maxAttempts(3)
        .backOffOptions(300L, 2.0, 1_200L)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
```

Here:

- `stateless()` keeps all attempts within **a single listener invocation**; fits when transactions start per call and retries can run directly in-process.
- `maxAttempts(3)` means **three total handler runs**: one initial attempt + up to two retries.
- `backOffOptions(300L, 2.0, 1_200L)` sets a 300 ms initial wait, doubling up to 1,200 ms; with three runs there are typically two waits of roughly 300 ms and 600 ms.
- `recoverer(...)` handles the case where all three attempts fail.

**Stateless retry is not broker redelivery** between tries: Spring holds the same delivery and re-invokes the handler. Do not inspect `delivery.getRedelivered()` or broker `x-death` to count internal stateless retries. The broker sees only the final ACK or NACK.

### Stateless or Stateful?

| Criterion | Stateless Retry | Stateful Retry |
|---|---|---|
| Where retries occur | Inside one listener invocation | Retry state stored across deliveries/invocations |
| Ease of configuration | Usually simpler | More complex, requires message identity |
| Outer transaction must roll back per error | Usually unsuitable | Usually more suitable |
| Message identity | No ID needed to persist state | Requires stable `messageId` or `MessageKeyGenerator` |
| Recoverer | Runs once attempts exhaust | Runs once stateful retries exhaust |

If processing runs inside a transaction already started **outside the interceptor**, stateful retry may be required to roll back cleanly at transaction boundaries. Do not switch from stateless to stateful merely because a database exists; check where the transaction begins. Under stateful mode, messages missing `messageId` can trigger fatal/consumer-stop behavior depending on configuration; enforce message identity from the producer onward.

### Selecting Which Errors to Retry

Transient timeouts may merit retries; schema-invalid payloads generally keep failing. Spring Retry can classify exceptions to skip retries on permanent faults; in annotation listeners, business exceptions may be wrapped, so custom `RetryPolicy` rules should consider **traversing causes** to classify accurately.

Never use unbounded immediate retries: a poison message can tie up consumers, spike CPU, bloat logs, and starve valid messages behind it.

## 6. Standalone Example with Spring Boot 3.5 and RabbitMQ

To observe both recoverers in the same environment, we use **two separate work queues**:

```text
Publisher
   |
   v
demo.orders.events (direct)
   +-- routing "reject" --> demo.orders.reject
   |                           |
   |                           +-- NACK/requeue=false -->
   |                               demo.orders.dead (DLX) -->
   |                               demo.orders.reject.dlq
   |
   +-- routing "republish" --> demo.orders.republish
                               |
                               +-- RepublishMessageRecoverer -->
                                   demo.orders.errors (error exchange) -->
                                   demo.orders.republish.errorq
```

Both work queues share the same message format, while failure outcomes follow **two independent paths**. Never share one queue across two handlers, because competing consumers make lab observations non-deterministic.

### 6.1. Starting a Local Broker

```bash
docker run -d --name rabbitmq-recoverer-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

RabbitMQ Management: `http://localhost:15672`, default local broker credentials are `guest/guest`. If those ports are occupied by another RabbitMQ instance, reuse that broker or adjust port mappings.

### 6.2. Dependencies

With **Spring Boot 3.5 and Java 17+**, a Spring Initializr project needs `spring-boot-starter-amqp` and Spring Retry:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>
</dependencies>
```

Let the Spring Boot BOM manage versions; never mix incompatible Spring Rabbit and Spring Retry versions. In **Spring Boot 4.x**, the RabbitMQ AMQP 0-9-1 starter name and configurer package locations change; consult docs for your exact Boot release when porting.

### 6.3. application.yml

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 5
        retry:
          enabled: false  # Retries are declared directly on the factories below.
```

Setting `retry.enabled=false` avoids accidentally stacking **two retry interceptor layers** (one auto-configured by Boot and one added in code). `guest/guest` is strictly for local labs; production requires dedicated users, vhosts, secrets, and TLS as needed.

## 7. Declaring Topology for Both Error Paths

Create `RecovererTopology.java`:

```java
package example.reliability;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RecovererTopology {
    public static final String EVENTS = "demo.orders.events";
    public static final String DEAD = "demo.orders.dead";
    public static final String ERRORS = "demo.orders.errors";

    public static final String REJECT_QUEUE = "demo.orders.reject";
    public static final String REPUBLISH_QUEUE = "demo.orders.republish";
    public static final String REJECT_DLQ = "demo.orders.reject.dlq";
    public static final String REPUBLISH_ERROR_QUEUE =
            "demo.orders.republish.errorq";

    public static final String ERROR_ROUTING_KEY = "republish.failed";

    @Bean
    Declarables recovererTopology() {
        DirectExchange events = new DirectExchange(EVENTS, true, false);
        DirectExchange dead = new DirectExchange(DEAD, true, false);
        DirectExchange errors = new DirectExchange(ERRORS, true, false);

        Queue rejectQueue = QueueBuilder.durable(REJECT_QUEUE)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("reject.failed")
                .build();
        Queue republishQueue = QueueBuilder.durable(REPUBLISH_QUEUE).build();
        Queue rejectDlq = QueueBuilder.durable(REJECT_DLQ).build();
        Queue republishErrorQueue =
                QueueBuilder.durable(REPUBLISH_ERROR_QUEUE).build();

        return new Declarables(
                events, dead, errors,
                rejectQueue, republishQueue,
                rejectDlq, republishErrorQueue,
                BindingBuilder.bind(rejectQueue).to(events).with("reject"),
                BindingBuilder.bind(republishQueue).to(events).with("republish"),
                BindingBuilder.bind(rejectDlq).to(dead).with("reject.failed"),
                BindingBuilder.bind(republishErrorQueue).to(errors)
                        .with(ERROR_ROUTING_KEY)
        );
    }
}
```

Explanation of bindings:

- `demo.orders.reject` carries **`x-dead-letter-exchange`** and **`x-dead-letter-routing-key`**; the broker can push rejected messages into `demo.orders.reject.dlq`.
- `demo.orders.republish` needs no DLX to route errors via `RepublishMessageRecoverer`; the app publishes directly to `demo.orders.errors` with routing key `republish.failed`.
- Resources are declared by `RabbitAdmin` if the application holds permissions. If a queue name already exists with different `x-arguments`, the broker can return `PRECONDITION_FAILED`; use a clean demo broker or versioned names instead of deleting queues holding data.

## 8. `RejectAndDontRequeueRecoverer`: Letting the Broker Dead-Letter

This fits when queues already have a **DLX/DLQ** and you want to leverage broker-side routing and lifecycle policies.

Create `RecovererFactories.java`; in Spring Boot 3.5, import `SimpleRabbitListenerContainerFactoryConfigurer` from package `org.springframework.boot.autoconfigure.amqp`:

```java
package example.reliability;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RecovererFactories {
    @Bean("rejectListenerFactory")
    SimpleRabbitListenerContainerFactory rejectListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(5);
        factory.setDefaultRequeueRejected(false);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(300L, 2.0, 1_200L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());
        return factory;
    }

    @Bean("republishListenerFactory")
    SimpleRabbitListenerContainerFactory republishListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory,
            RabbitTemplate rabbitTemplate) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(5);
        factory.setDefaultRequeueRejected(false);

        RepublishMessageRecoverer recoverer = new RepublishMessageRecoverer(
                rabbitTemplate,
                RecovererTopology.ERRORS,
                RecovererTopology.ERROR_ROUTING_KEY);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(300L, 2.0, 1_200L)
                        .recoverer(recoverer)
                        .build());
        return factory;
    }
}
```

In the first factory, `RejectAndDontRequeueRecoverer` throws `AmqpRejectAndDontRequeueException`. The container observes this special exception and **does not requeue**, even if default policy normally requeues errors. The broker moves it to the DLQ **only if the DLX topology is valid**; without a DLX, the message is dropped after rejection.

`setDefaultRequeueRejected(false)` here serves as a safety net for exceptions escaping outside the interceptor, though `RejectAndDontRequeueRecoverer`'s behavior does not depend on setting it to `false`. If your goal is rejecting after N tries, **never replace the recoverer with `defaultRequeueRejected=false`** and expect three retry attempts to still occur.

### Do Not Confuse Broker DLX with Republishing

`RejectAndDontRequeueRecoverer` **does not call `RabbitTemplate` to send a new message**. It signals failure through the container/broker. Messages appear in the DLQ via **broker dead-letter routing**, may carry `x-death` headers, and do not automatically receive Spring republisher headers like `x-exception-message` or `x-original-exchange`.

With quorum queues, the broker may enforce its own **delivery limit** and dead-letter rules. That is a complementary broker mechanism, not a replacement for choosing retries and recoverers in Spring.

## 9. `RepublishMessageRecoverer`: Sending to an Error Exchange

In the second factory, `RepublishMessageRecoverer` takes `RabbitTemplate`, an error exchange name, and an error routing key:

```java
RepublishMessageRecoverer recoverer = new RepublishMessageRecoverer(
        rabbitTemplate,
        "demo.orders.errors",
        "republish.failed");
```

When attempts are exhausted:

1. It takes the body and `MessageProperties` from the failed delivery.
2. It adds diagnostic headers covering the exception and original route.
3. It calls the template to send to the specified exchange/routing key.
4. If the recoverer call returns without error, the interceptor considers recovery successful; the container **ACKs the original delivery** under `AcknowledgeMode.AUTO`.

Headers added by the recoverer include:

| Header | Meaning | Note |
|---|---|---|
| `x-exception-message` | Final error message | May contain sensitive data; sanitize in logs/workflows |
| `x-original-exchange` | Exchange of original delivery | Useful for identifying initial route |
| `x-original-routingKey` | Routing key of original delivery | Does not necessarily match the new error routing key |
| `x-exception-stacktrace` | Exception stack trace if enabled/supported | Can be very large; default behavior depends on Spring AMQP version |

`RepublishMessageRecoverer` headers **differ from `x-death`** attached by RabbitMQ during broker dead-lettering. In newer Spring AMQP versions, stack traces are not necessarily attached by default; for sensitive or large error payloads, prefer error codes and correlation IDs, limiting stack traces in headers.

### Default Routing Key of `RepublishMessageRecoverer`

Available constructors include:

```java
new RepublishMessageRecoverer(rabbitTemplate);                   // template default
new RepublishMessageRecoverer(rabbitTemplate, "demo.orders.errors");
new RepublishMessageRecoverer(
        rabbitTemplate, "demo.orders.errors", "republish.failed");
```

If **no error routing key is specified**, the recoverer typically prepends **`error.`** to the original routing key—for example, original key `republish` becomes `error.republish`. Consequently, a binding matching only `republish.failed` will **miss** messages if you use the two-argument constructor without adjusting routing keys. In the main example, we explicitly pass `republish.failed` to avoid confusion.

### Message Persistence After Republish

When a Spring consumer receives a delivery, the broker's delivery mode may reside in `receivedDeliveryMode`, leaving `deliveryMode` for a new publish `null`. `RepublishMessageRecoverer` allows setting `MessageDeliveryMode.PERSISTENT` if desired:

```java
import org.springframework.amqp.core.MessageDeliveryMode;

RepublishMessageRecoverer recoverer = new RepublishMessageRecoverer(
        rabbitTemplate, "demo.orders.errors", "republish.failed");
recoverer.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
```

To make error messages survive a broker restart, you need a **durable queue**, **persistent** messages, and suitable broker configuration. A durable queue alone does not make every message inside it persistent.

## 10. Why `RepublishMessageRecoverer` Needs Publisher Confirms

The standard `RepublishMessageRecoverer` simply invokes publish via the template; **the Java call returning does not prove the broker persisted or routed the message to the error queue**. That is the primary hazard when the original message is ACKed immediately afterward.

Example failure scenario:

```text
Message M from work queue
  |
  v
Retries exhausted -> RepublishMessageRecoverer
  |
  +-- Send to error exchange
  |      \-- TCP drops / broker unconfirmed / missing binding
  |
  +-- Recoverer may complete without durable confirmation
  |
  v
Container ACKs original M

Bad outcome: M is gone from the source queue,
and never appears in the error queue.
```

### Upgrading to `RepublishMessageRecovererWithConfirms`

Spring AMQP offers `RepublishMessageRecovererWithConfirms`. This implementation awaits publisher confirms; when configured with the appropriate confirm type, it also detects NACKs and returned messages. Using it requires configuring **`RabbitTemplate` and the connection factory to support confirms/returns**.

Example in Spring Boot 3.5, adding to `application.yml`:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Then **replace the recoverer instantiation** in the republish factory with:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecovererWithConfirms;

RepublishMessageRecovererWithConfirms recoverer =
        new RepublishMessageRecovererWithConfirms(
                rabbitTemplate,
                RecovererTopology.ERRORS,
                RecovererTopology.ERROR_ROUTING_KEY,
                CachingConnectionFactory.ConfirmType.CORRELATED);
recoverer.setConfirmTimeout(10_000L); // 10 seconds
```

When publisher confirmation or a return shows the republish failed, the recoverer throws an exception instead of treating the error as handled. **Prerequisites:** the broker must have the right exchange and binding, and the template must genuinely enable publisher confirms and returns with `mandatory=true` to catch unroutable messages.

**Publisher confirms are not an exactly-once transaction.** If the broker accepted the error message yet the confirm was lost over the network, the application cannot be sure whether publishing succeeded; retrying can create duplicates. Hence error consumers also need idempotency, message ID tracking, and reconciliation.

### Do Not Switch to MANUAL ACK Just for a Recoverer

The retry interceptor and recoverers in this lesson are shown with **`AcknowledgeMode.AUTO`**. Switching to `MANUAL` puts ACK/NACK under application control, requiring careful handling around recoverer invocation to avoid double ACKs or omitted ACKs. Never assume a returning recoverer automatically settles a delivery in MANUAL mode.

## 11. Two `@RabbitListener`s to Run the Lab

Create `OrderRecovererListeners.java`:

```java
package example.reliability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderRecovererListeners {

    @RabbitListener(
            id = "orders-reject-listener",
            queues = RecovererTopology.REJECT_QUEUE,
            containerFactory = "rejectListenerFactory")
    public void rejectPath(String payload) {
        System.out.println("REJECT path receives: " + payload);
        handle(payload);
    }

    @RabbitListener(
            id = "orders-republish-listener",
            queues = RecovererTopology.REPUBLISH_QUEUE,
            containerFactory = "republishListenerFactory")
    public void republishPath(String payload) {
        System.out.println("REPUBLISH path receives: " + payload);
        handle(payload);
    }

    private void handle(String payload) {
        if (payload.startsWith("FAIL:")) {
            throw new IllegalArgumentException(
                    "Invalid order event: " + payload);
        }
        System.out.println("Processed: " + payload);
        // Production: side effects must be idempotent, with error classification.
    }
}
```

For `FAIL:...` messages, each listener throws `IllegalArgumentException` on all three tries. You can watch `REJECT path receives` or `REPUBLISH path receives` print three times, then inspect the error queues.

**Do not send messages without IDs** expecting the framework to deduplicate deliveries automatically. Assign a message ID when publishing and persist idempotency keys in the business store whenever handlers mutate data or call external APIs.

### Test Sender

Create `RecovererLabPublisher.java`, run with the `recoverer-lab` profile:

```java
package example.reliability;

import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("recoverer-lab")
public class RecovererLabPublisher implements ApplicationRunner {
    private final RabbitTemplate template;

    public RecovererLabPublisher(RabbitTemplate template) {
        this.template = template;
    }

    private void send(String routingKey, String payload) {
        template.convertAndSend(
                RecovererTopology.EVENTS,
                routingKey,
                payload,
                (Message message) -> {
                    message.getMessageProperties()
                            .setMessageId(UUID.randomUUID().toString());
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });
        System.out.println("Sent " + routingKey + " -> " + payload);
    }

    @Override
    public void run(ApplicationArguments args) {
        send("reject", "order-101-created");
        send("reject", "FAIL:invalid-currency");
        send("republish", "order-102-created");
        send("republish", "FAIL:missing-customer-id");
    }
}
```

To run the example in a Spring Boot project, place the classes in package `example.reliability` or under the package scanned by `@SpringBootApplication`. Ensure `RabbitAdmin` declares the topology before the sender runs. In this lab, listeners initialize and open a broker connection so topology is normally ready; if using external provisioning, wait until exchanges/queues/bindings exist before publishing.

This sender demonstrates creating messages; production needs publisher confirms and unroutable handling on the initial publish flow just like on the republish branch.

## 12. Expected Outcomes and Verification

With the sample configuration:

| Message | Listener | After Retries | Broker Outcome |
|---|---|---|---|
| `order-101-created` | Reject | Succeeds try 1 | ACK; work queue decreases |
| `FAIL:invalid-currency` | Reject | Fails 3/3 tries | Reject without requeue; broker dead-letters to `demo.orders.reject.dlq` |
| `order-102-created` | Republish | Succeeds try 1 | ACK; work queue decreases |
| `FAIL:missing-customer-id` | Republish | Fails 3/3 tries | Recoverer publishes to `demo.orders.republish.errorq`, then original ACK if recovery returns normally |

In RabbitMQ Management at `http://localhost:15672`, check queue names and `Ready` counts. Inspecting failed messages from the error queues ("Get messages" in the demo environment), observe:

- In `demo.orders.reject.dlq`: broker DLX routing, typically carrying broker-added `x-death` metadata.
- In `demo.orders.republish.errorq`: republished error body plus Spring-added `x-exception-*` and `x-original-*` headers.
- Valid messages do not appear in the error queues.

You can also use the CLI:

```bash
docker exec rabbitmq-recoverer-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

docker exec rabbitmq-recoverer-lab rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Never conclude a message was safely recovered merely because the source queue hit 0. Confirm **the target error queue actually holds the message** and can be read back. The broker can discard messages if the DLX does not exist, lacks bindings, or cannot reach a target queue.

## 13. Practicing Routing Errors and Connection Drops During Recovery

After running the basic demo, try these scenarios strictly on a **test broker**:

### Scenario A — Wrong Error Routing Key

Change the `RepublishMessageRecoverer` constructor to:

```java
new RepublishMessageRecoverer(
        rabbitTemplate,
        RecovererTopology.ERRORS,
        "no.such.binding");
```

If the error exchange is **direct** and has no `no.such.binding` binding, failed messages never reach the error queue. With standard `RepublishMessageRecoverer`, the publish need not raise an application error; once the recoverer returns, the original delivery can still be ACKed.

**Lesson:** verify routing end-to-end and use `mandatory` + publisher returns; in critical flows use a recoverer supporting publisher confirms/returns.

### Scenario B — Stopping the Broker as Recoverer Publishes

Trigger a listener exception and stop the broker right as retries finish; inspect publish/recovery logs. When publishing to the error exchange fails, `RepublishMessageRecovererWithConfirms` can throw an exception. The original delivery may be redelivered by the broker, or rejected/dead-lettered depending on channel state, `defaultRequeueRejected`, and whether the broker already received an ACK/NACK.

**No single-copy guarantee** exists during a network cut. Use idempotent consumers and reconciliation comparing the source queue, error queue, and processing state.

### Scenario C — Forgetting to Declare the DLX

In a clean test environment, omit `deadLetterExchange(...)` on the reject queue and publish a failing message. `RejectAndDontRequeueRecoverer` still triggers reject without requeue, yet the broker has **no dead-letter destination**: the message can be discarded.

**Lesson:** recoverers do not create DLX/DLQ automatically; **topology** must be correct with proper configure/write/read permissions to declare it.

### Scenario D — Persistent Errors Growing Consumer Backlog

Publish 1,000 `FAIL:...` messages. Because each message executes three attempts and two backoff pauses, total processing time increases dramatically. Watch `Ready/Unacked` counts, ACK/NACK rates, DLQ rate, and latency. Tune retry policies per error type rather than scaling consumers indefinitely.

**Tip:** skip or minimize retries for validation errors; retry transient dependency timeouts with backoff; for extended outages switch to delayed retry queues or circuit breakers so consumer threads are not blocked too long.

## 14. Republish vs. Broker-Side DLX

| Aspect | Reject + Broker DLX | Application Republish |
|---|---|---|
| Component sending failed message | RabbitMQ broker | Spring application / `RabbitTemplate` |
| Trigger condition | Broker processes `requeue=false` reject/nack or other dead-letter trigger | Retry exhaustion invokes recoverer |
| Where routing is configured | `x-dead-letter-exchange`, `x-dead-letter-routing-key`, or policy | Error exchange + error routing key in recoverer |
| Error metadata | `x-death`, dead-letter reason, and broker routing history | Spring-added exception cause, original exchange/key headers |
| Sends a new message via publisher path? | Broker forwards via DLX | Yes; requires attention to publisher confirms/returns |
| Is the original ACKed? | **No**, rejected/NACKed | **Yes** after recovery returns normally in `AUTO` |
| Message recovery workflow | Broker-side retry/DLQ workflow | Consumer reading error queue, inspecting, and controlled republishing |

Both strategies can coexist in one system. For example, a critical queue can use `RepublishMessageRecovererWithConfirms` for rich error metadata, while simpler queues use DLX to aggregate failures. However, **never let both handle the same failure along two paths** unintentionally, as that produces duplicates or confusing replay logic.

## 15. Operational Constraints to Keep in Mind

### 15.1. Retry Is Not Equivalent to Exactly-Once

Suppose a listener commits a database update, then fails calling an external system or loses the ACK on the network. RabbitMQ can redeliver the message. Regardless of recoverer choice, you still need an **idempotency key**, unique constraint, transaction/outbox, and business state checks before executing side effects.

```text
Message ID = evt-2397
  |
  +-- Attempt 1: DB updated; ACK not yet received by broker
  |
  +-- Redelivery with same ID
         |
         +-- processed_events already has evt-2397
         +-- Skip already-applied side effect
         +-- ACK current delivery
```

Never use `deliveryTag` as an idempotency key: tags are numbered per channel and reset on reconnect. Use a stable business ID or `messageId` assigned by the producer at creation time.

### 15.2. Characteristics of Different Listener Types

- **Consumer-assembled batch listeners**: recoverers do not always know which item failed; do not blindly apply single-message retry/recoverers. For producer-created batches (one AMQP message holding a batch), the whole message can be recovered together.
- **Manual ACK listeners**: must settle ACK/NACK explicitly; avoid ACKing before recoverer/republish completes.
- **Async/reactive listeners**: ACK timing binds to async completion; check docs for your exact Spring AMQP version.
- **Transactional listeners**: consider rollbacks and stateful retries. Note that database transactions and broker operations do not automatically form one cross-system atomic transaction.

### 15.3. Tracking Attempt Counts

Distinguish three counters:

1. **Spring Retry attempts**: how many times the interceptor called the handler for one message.
2. **RabbitMQ redeliveries**: broker re-delivering after requeue/channel failure.
3. **Broker dead-letter history**: the `x-death` header on broker dead-lettered messages.

Never use `x-death.count` alone to infer Spring stateless retry counts. In RabbitMQ 4.x, the broker does not trust client-supplied `x-*` headers in the legacy way; if building republish-based retry loops, use an explicit counter compatible with your Spring AMQP version, such as `retry_count` in supported versions.

### 15.4. Avoiding Data Leaks in Error Headers

Exception messages and stack traces can contain tokens, emails, PII, sensitive payloads, or database details. Control error queue read permissions, retention, masking, TTL, and replay procedures. Before enabling full stack traces in headers, check AMQP frame size limits and security policies; large headers may be truncated or create unwanted overhead.

## 16. Common Configuration Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| Listener fails three times then message vanishes | No recoverer set; default logs and ACKs | Explicitly configure `RejectAndDontRequeueRecoverer` or a republisher |
| `RejectAndDontRequeueRecoverer` runs yet DLQ stays empty | Work queue lacks DLX or binding | Verify queue arguments/policy, dead exchange, and routing key |
| Error queue has duplicate messages | Failed publish reached broker, confirm lost, app retried | Apply idempotency and verify publisher confirms/returns |
| Republished message never hits error queue | Exchange missing or routing key mismatches binding | Check topology, mandatory returns, RabbitMQ Management |
| Original ACKed yet error copy missing | Republish unconfirmed by broker; plain recoverer returned | Use `RepublishMessageRecovererWithConfirms` and monitor returns/NACKs |
| `maxAttempts(3)` logs three runs | Expected: includes initial run | Do not interpret as three extra retries |
| Spring Retry does not run | Missing `spring-retry` or factory lacks advice chain | Check dependencies, `containerFactory`, and beans |
| Message requeues infinitely | Unbounded retries or using `ImmediateRequeueMessageRecoverer` | Review retry/backoff bounds, use DLQ and alerts |
| Business exception misclassified | Wrapped inside `ListenerExecutionFailedException` | Enable cause traversal when configuring retry policy |
| Two consecutive retry cycles | Both Boot retry properties and custom factory retry configured | Pick one unified retry configuration |
| Channel closed with `unknown delivery tag` | Duplicate manual ACK or wrong channel | ACK/NACK once with the channel's exact delivery tag |
| Manual ACK enabled and `Unacked` climbs | Handler fails to settle delivery on error | Explicitly settle ACK/NACK across both success and recovery paths |
| Work queue drops messages without DLX | Broker received reject `requeue=false` | Provision DLX/DLQ before enabling reject recoverer |
| Large republished payload triggers header/frame error | Error metadata too large | Limit headers, control stack traces, use correlation IDs |
| DLQ full, hard to analyze | No retention/alerts/triage workflow | Add alerts, sensible TTL/retention, and controlled replay |

## 17. Extended Practice: Custom `MessageRecoverer`

If the organization needs metrics or auditing before rejecting, you can wrap a recoverer inside a custom `MessageRecoverer`. The example below **always rejects without requeue** after recording metrics; design metrics using queue name and error type rather than message ID as a label:

```java
import org.springframework.amqp.rabbit.retry.MessageRecoverer;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

MessageRecoverer delegate = new RejectAndDontRequeueRecoverer();

MessageRecoverer measuredRecoverer = (message, cause) -> {
    String id = message.getMessageProperties().getMessageId();
    String reason = cause.getClass().getSimpleName();

    System.err.printf("Retries exhausted; messageId=%s, cause=%s%n",
            id, reason);
    // Production: increment metric counter with bounded labels.
    delegate.recover(message, cause); // Throws exception so container rejects.
};
```

If a custom recoverer **only logs and returns**, Spring considers the message recovered: in `AUTO` mode, the original gets ACKed. Therefore, **never write an empty recovery callback** when messages must be preserved. Every custom recoverer must act decisively: persist to durable storage before returning, or throw an exception recognized by the container to trigger NACK/rollback.

### Design Question

A payment system processes 100,000 messages per hour, where 0.2% fail due to schema-invalid payloads and 1% fail because the payment gateway is temporarily unresponsive. Which retry/recoverer strategy would you select for each group? Hint: **schema errors** have almost no value in retrying, so route them quickly to a DLQ and alert; **transient dependency errors** can undergo short bounded retries, then move to a delayed retry queue or error queue so consumer threads are not held too long.

## 18. Self-Assessment Questions

1. At which stage of `RetryInterceptorBuilder` is `MessageRecoverer.recover(...)` called?
2. Why can configuring retries without an explicit recoverer prevent failed messages from reaching the DLQ?
3. When `RejectAndDontRequeueRecoverer` executes, who publishes the message to the DLX and what conditions must hold?
4. Why can `RepublishMessageRecoverer` ACK the original delivery even if the error queue never received the new copy?
5. What risk does `RepublishMessageRecovererWithConfirms` address, and which duplicate scenarios remain?
6. Does `maxAttempts(3)` mean three retries after the initial attempt, or three total handler invocations?
7. Is broker-generated `x-death` identical to `x-exception-message` added by the Spring republisher?
8. Why is Spring AMQP `AcknowledgeMode.AUTO` not the same as RabbitMQ client `autoAck=true`?
9. If a listener starts a transaction outside the retry interceptor, why might stateful retry be more suitable?
10. If the broker dead-letters yet the DLX has no binding to an error queue, is the message guaranteed to be saved?
11. Does calling `setDefaultRequeueRejected(false)` automatically limit processing to three attempts?
12. How does a message ID help during redelivery and republishing?

**Suggested Answers:** (1) once the retry interceptor exhausts attempts; (2) the default may log and consume the error; (3) the broker dead-letters on reject without requeue, requiring valid DLX/bindings; (4) the plain recoverer typically returns without awaiting confirms; (5) checks confirms/returns, though lost confirmations can still yield duplicates; (6) three total; (7) different origins and purposes; (8) Spring AUTO ACKs after handler completion; (9) rolls back transactions at proper boundaries; (10) no; (11) no, it only controls requeueing on reject; (12) idempotency and tracing across multiple deliveries.

## 19. Key Takeaways

- **`MessageRecoverer`** is the post-exhaustion handler **after Spring Retry runs out of attempts**, not a self-running retry loop.
- **`RejectAndDontRequeueRecoverer`** instructs the container to reject/NACK without requeue; **RabbitMQ DLX** routes failed messages if the topology is configured.
- **`RepublishMessageRecoverer`** publishes failed copies to an app-chosen exchange/routing key with diagnostic metadata; when the recoverer returns normally, **the original delivery is ACKed** in AUTO mode.
- **`RepublishMessageRecovererWithConfirms`** verifies error-publish confirmations and detects unroutable returns under proper config; idempotency and reconciliation are still needed.
- Spring Retry's default recovery can log and ACK; always **choose an explicit recoverer** for critical flows.
- Combine **bounded retries, backoff, error classification, publisher confirms, consumer idempotency, and monitored DLQs** for stable operations.

## References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): recoverers, stateless/stateful retry, dead-lettering, and republishing.
- [Spring AMQP — MessageRecoverer API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/MessageRecoverer.html): callback signature.
- [Spring AMQP — RejectAndDontRequeueRecoverer API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RejectAndDontRequeueRecoverer.html): reject-without-requeue behavior.
- [Spring AMQP — RepublishMessageRecoverer API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RepublishMessageRecoverer.html): constructors, routing, headers, and delivery mode.
- [Spring AMQP — RepublishMessageRecovererWithConfirms API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RepublishMessageRecovererWithConfirms.html): publish confirms and returns.
- [Spring AMQP — Listener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): exceptions, error handlers, and interception scope.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering conditions, bindings, and broker setup.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK and publisher confirms.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): Spring Boot AMQP auto-configuration and connection setup.
