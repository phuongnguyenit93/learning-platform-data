# Spring Integration AMQP Adapters and Gateways for Integration Flows

> **Chapter:** Integration Patterns  
> **Technologies:** Spring AMQP, RabbitMQ, Spring Integration, Java DSL, `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings  
> **Focus:** Using **AMQP channel adapters** to bridge RabbitMQ into one-way processing flows; using **AMQP gateways** when request/reply is needed. Understanding acknowledgement boundaries, retries, publisher confirms, error channels, and reliability limits when composing multi-step integration pipelines.

## 1. When Do `RabbitTemplate` and `@RabbitListener` Start Feeling Awkward?

Suppose an application receives an `order.created` event via RabbitMQ, normalizes the data, validates it, picks a processing route, persists results to a database, and emits `order.accepted` to another exchange. Occasionally it also needs to query a pricing service via request/reply. Two implementation approaches are common:

**Direct Spring AMQP approach**: `@RabbitListener` invokes a service, and the service calls `RabbitTemplate` to publish or do request/reply. This usually has **fewer moving parts, is easier to debug, and fits very well** when there are only a handful of steps.

**Integration flow approach with Spring Integration**: uses `IntegrationFlow`, `MessageChannel`, `Transformer`, `Filter`, `Router`, `Service Activator`, and **AMQP adapters/gateways** to wire steps following Enterprise Integration Patterns. This shines when flows involve multi-branch routing, transformations, splitting/aggregating messages, or bridging across HTTP, files, JMS, and diverse entry/exit points.

```mermaid
flowchart LR
    B["RabbitMQ queue: orders.in"] --> IA["Inbound Channel Adapter"]
    IA --> C1["Spring Integration MessageChannel"]
    C1 --> T["Transform + Validate"]
    T --> R{"Route"}
    R --> S1["Idempotent business service"]
    R --> S2["Reject/Quarantine policy"]
    S1 --> C2["MessageChannel"]
    C2 --> OA["Outbound Channel Adapter"]
    OA --> X["RabbitMQ exchange: orders.events"]
```

Key distinctions to clarify upfront:

- **Spring AMQP (AMQP 0-9-1 stack in the main examples)** provides connections, `RabbitTemplate`, listener containers, exchanges/queues/bindings, confirms, ACK/NACK, and conversion; newer releases also provide a separate AMQP 1.0 stack.
- **Spring Integration** supplies the messaging flow framework and **adapters/gateways built on top of Spring AMQP**. It **does not replace RabbitMQ**, turn every step into a distributed transaction, or magically grant exactly-once semantics.
- **RabbitMQ** still governs routing, persistence/queue types, prefetch, redelivery, DLXs, and broker confirmation behavior.

After this lesson, you can pick the right inbound/outbound endpoint, build a Java DSL flow with concrete topology, implement request/reply, distinguish `errorChannel` from retry/DLQ, and judge whether Spring Integration truly pays its keep in your application.

## 2. Four AMQP Endpoints and How to Read Data Direction

The terms **inbound** and **outbound** are defined from **the Spring Integration application's perspective**, not RabbitMQ's perspective:

| Endpoint | Where does data flow? | Behavior | Choose when |
| --- | --- | --- | --- |
| **Inbound Channel Adapter** | RabbitMQ queue → Spring `MessageChannel` | Receives and forwards messages **one-way** | Consuming events through filters, transformers, routers, and service activators |
| **Outbound Channel Adapter** | Spring `MessageChannel` → RabbitMQ exchange/queue | Publishes messages **one-way** | Emitting events or handing off work to the broker without awaiting a business reply |
| **Inbound Gateway** | RabbitMQ request → Spring flow → RabbitMQ reply | **Two-way**, receives request and returns reply | Application acts as an **RPC server** handling AMQP requests |
| **Outbound Gateway** | Spring flow → RabbitMQ request → Spring flow receives reply | **Two-way**, sends request and awaits reply | Application acts as an **RPC client** |

An **asynchronous outbound gateway** also exists in the AMQP 0-9-1 stack; it uses `AsyncRabbitTemplate`, freeing the sending thread rather than blocking until the remote reply arrives like the synchronous outbound gateway.

### 2.1. Distinguishing AMQP Gateways from `@MessagingGateway`

`@MessagingGateway` is a **Java interface proxy at the boundary between application code ↔ Spring Integration**. It lets code call `quoteClient.quote("5kg")` instead of manually constructing `Message<?>`. That proxy **does not by itself imply** an RPC link to RabbitMQ.

A `@MessagingGateway` method can connect to a `DirectChannel` ending in an **outbound channel adapter**, meaning **there is no business reply**. Conversely, a flow containing `Amqp.outboundGateway(...)` is what actually performs RPC over RabbitMQ. Keep both gateway layers distinct:

```text
Java caller
    |
@MessagingGateway interface     (in-JVM calling interface)
    |
Spring Integration input channel
    |
AMQP outbound gateway           (request/reply over RabbitMQ)
    |
RabbitMQ request queue ---> AMQP inbound gateway on the remote service
                                     |
                                  business
                                     |
                                   reply
```

### 2.2. Quick Selection Rules

- If you only need `@RabbitListener` → call service → `RabbitTemplate.convertAndSend()`, **prefer plain Spring AMQP**.
- If you need multi-step **transform → validate → route → enrich → aggregate → publish** across multiple transports, consider Spring Integration.
- If you need a single direct RPC call, `RabbitTemplate.convertSendAndReceive()` may suffice. If requests or replies traverse EIP channels, use outbound/inbound gateways.
- If the sole goal is higher consumer throughput, tune prefetch/concurrency, batching, and container settings first; **adding Spring Integration does not inherently increase throughput**.

## 3. Dependencies, Versions, and Protocol Scope

For RabbitMQ **AMQP 0-9-1**, you need Spring AMQP and Spring Integration's `spring-integration-amqp` module. Gradle example, assuming dependency versions are managed by a compatible Spring Boot BOM:

```groovy
dependencies {
    // Spring Boot application with AMQP 0-9-1.
    implementation 'org.springframework.boot:spring-boot-starter-integration'
    implementation 'org.springframework.integration:spring-integration-amqp'

    // Add the RabbitMQ/Spring AMQP starter matching your Boot version.
    // For Boot 4.x: spring-boot-starter-rabbitmq;
    // for Boot 3.x: spring-boot-starter-amqp.
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.amqp:spring-rabbit-test'
}
```

**Do not copy this block verbatim for Boot 3.x**: the RabbitMQ starter artifact name changed across Boot lines, and Spring Integration and Spring AMQP versions must stay compatible. On Boot 3.x, swap the RabbitMQ starter as commented and let the active BOM align versions. When using Java DSL in a non-Boot Spring Framework project, include compatible versions of `spring-integration-core`, `spring-integration-amqp`, and `spring-rabbit`.

A lab connection configuration for **AMQP 0-9-1**:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`demo-local-only` is an account **for local test environments only**. In production use TLS/mTLS or proper auth mechanisms, secret injection, dedicated vhosts, and least-privilege resource permissions.

**Protocol note:** `Amqp.inboundAdapter(...)` and `Amqp.outboundGateway(...)` in the main examples belong to Spring Integration **AMQP 0-9-1**. Spring Integration **7.0+** also provides a separate **RabbitMQ AMQP 1.0** stack (`AmqpClient`, `RabbitAmqpTemplate`); never attach a 0-9-1 `CachingConnectionFactory` to a 1.0 client or assume changing the port switches protocols. The additional scope is covered in section 13.

## 4. `Message<?>`, `MessageChannel`, and Synchronous Boundaries

Spring Integration operates on `org.springframework.messaging.Message<?>`: a `payload` plus `headers`. The inbound adapter converts an `org.springframework.amqp.core.Message` (body + AMQP properties) into a Spring Messaging message. The outbound adapter converts back via its converter and header mapper.

Core building blocks:

| Component | Role | Things to watch with RabbitMQ |
| --- | --- | --- |
| `DirectChannel` | Invokes subscribers **synchronously on the sender's thread** | Handler exceptions usually propagate back to the listener container; fits keeping `AUTO` ACK synchronous |
| `ExecutorChannel` | Hands work off to a task executor | Changes thread/transaction boundaries; internal send may finish while business work is still running |
| `QueueChannel` | Buffers messages in-app for polling | **Not a durable RabbitMQ queue by default**; in-memory buffers do not survive crashes |
| `PublishSubscribeChannel` | Dispatches in-JVM to multiple subscribers | Provides no broker routing/persistence and does not replace a fanout exchange |
| `Transformer` | Transforms body/headers | Must preserve contracts, operation IDs, and key correlation IDs |
| `Filter`, `Router` | Drops/routes messages | If a filter silently drops a message, the inbound adapter may consider it handled and ACK |
| `Service Activator` | Calls business logic | Exceptions and transaction commits must align properly with ACK/retry |

**Pitfall:** learners sometimes think adding an `ExecutorChannel` is a safe retry/async trick. With an `AUTO`-ACK inbound adapter, when the flow turns async, completing **the channel send** diverges from completing the business transaction. If the listener ACKs early and the executor crashes, the message is lost from RabbitMQ. To switch threads safely, verify exact adapter/acknowledgement semantics or persist a durable handoff before ACKing.

```mermaid
flowchart TD
    A["AMQP inbound adapter, ACK AUTO"] --> B{"Channel type"}
    B -->|"DirectChannel"| C["Sync transform + service"]
    C --> D["Business commit done / handler returns"]
    D --> E["Container ACK"]
    B -->|"ExecutorChannel"| F["Enqueue internal task"]
    F --> G["Another thread executes later"]
    F --> H["Risk: flow send completes before commit"]
```

## 5. Hands-On Lab: RabbitMQ Topology for an IntegrationFlow

We pick a small contract that **can run standalone in a lab**:

- Direct exchange: `si.orders.events`.
- Input queue: `si.orders.in`, binding key `created`.
- Output verification queue: `si.orders.processed`, binding key `processed`.
- Simple String payload `"op-101|order-42"`, where `op-101` is the `operationId` used for idempotency.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class IntegrationOrdersTopology {
    static final String EXCHANGE = "si.orders.events";
    static final String INPUT = "si.orders.in";
    static final String OUTPUT = "si.orders.processed";

    @Bean
    DirectExchange integrationOrdersExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue integrationOrdersInputQueue() {
        return QueueBuilder.durable(INPUT).build();
    }

    @Bean
    Queue integrationOrdersProcessedQueue() {
        return QueueBuilder.durable(OUTPUT).build();
    }

    @Bean
    Binding createdBinding(DirectExchange integrationOrdersExchange,
            @Qualifier("integrationOrdersInputQueue") Queue queue) {
        return BindingBuilder.bind(queue).to(integrationOrdersExchange)
                .with("created");
    }

    @Bean
    Binding processedBinding(DirectExchange integrationOrdersExchange,
            @Qualifier("integrationOrdersProcessedQueue") Queue queue) {
        return BindingBuilder.bind(queue).to(integrationOrdersExchange)
                .with("processed");
    }
}
```

When Spring Boot configures `RabbitAdmin`, these `DirectExchange`, `Queue`, and `Binding` beans are declared upon connecting. If runtime accounts have restricted `configure` rights, platform teams should **pre-provision** topology rather than letting apps fail trying to self-declare. Durable queues alone do not imply publisher confirms or exactly-once processing.

```mermaid
flowchart LR
    P["RabbitTemplate publishes created"] --> X{"Direct exchange si.orders.events"}
    X -->|"routing key created"| Q1["si.orders.in"]
    Q1 --> IA["Inbound adapter + IntegrationFlow"]
    IA --> OA["Outbound adapter publishes processed"]
    OA --> X
    X -->|"routing key processed"| Q2["si.orders.processed"]
```

## 6. Inbound Channel Adapter: From a Queue Into an EIP Flow

Instead of writing `@RabbitListener` manually, let the inbound adapter own the **listener container** and feed messages into an `IntegrationFlow`. Java DSL example for Spring Integration 6.x/7.x, assuming `IdempotentOrderService` is an application bean:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.amqp.dsl.Amqp;
import org.springframework.integration.dsl.IntegrationFlow;

@Configuration(proxyBeanMethods = false)
public class IncomingOrderFlow {

    @Bean
    IntegrationFlow incomingOrders(ConnectionFactory connectionFactory,
                                   IdempotentOrderService orderService) {
        return IntegrationFlow
                .from(Amqp.inboundAdapter(
                        connectionFactory, IntegrationOrdersTopology.INPUT))
                .transform(String.class, String::trim)
                .filter(String.class, value -> !value.isBlank(),
                        endpoint -> endpoint.throwExceptionOnRejection(true))
                .handle(String.class, (value, headers) -> {
                    // Persist data and inbox/dedupe in the same DB transaction.
                    orderService.processIdempotently(value);
                    return null; // One-way flow: creates no AMQP reply.
                })
                .get();
    }
}
```

This is a **one-way inbound adapter**. Even if the Java handler returned a value, the adapter does not convert it into an RPC reply like an inbound gateway does. If the app needs to emit a follow-up event after processing, build an outbound adapter as in section 7 and send the outcome to its output channel (or connect both endpoints inside one `IntegrationFlow`).

### 6.1. Why Filters Need an Explicit Rejection Policy

`.filter(...)` can silently discard messages when the predicate returns false. From an `AUTO` listener's standpoint, a message dropped by a filter without an exception looks **successfully handled**, so it gets ACKed. In the example, `throwExceptionOnRejection(true)` routes invalid inputs into error/retry handling instead of erasing them silently.

Still, exceptions can requeue continuously unless you configure retry/backoff, `AmqpRejectAndDontRequeueException`, or a DLX. For unfixable poison messages, **classify the error** and route to a DLQ/quarantine instead of letting them loop forever.

### 6.2. Supplying Your Own Listener Container

Spring Integration also supports `AmqpInboundChannelAdapter` backed by an explicitly configured `SimpleMessageListenerContainer`:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.integration.amqp.inbound.AmqpInboundChannelAdapter;
import org.springframework.messaging.MessageChannel;

// Wiring snippet inside @Configuration; do not register alongside the flow above.
SimpleMessageListenerContainer container =
        new SimpleMessageListenerContainer(connectionFactory);
container.setQueueNames("si.orders.in");
container.setAcknowledgeMode(AcknowledgeMode.AUTO);
container.setConcurrentConsumers(2);
container.setPrefetchCount(10);
container.setShutdownTimeout(30_000L);

AmqpInboundChannelAdapter adapter =
        new AmqpInboundChannelAdapter(container);
adapter.setOutputChannel(inputChannel);
// Let Spring manage the lifecycle of both container and adapter.
```

Here `connectionFactory` and `inputChannel` are beans already present in `@Configuration`; this snippet demonstrates **API wiring**, not a complete standalone Java class. **Never** call `container.setMessageListener(...)` yourself before passing the container to the adapter: the adapter attaches its own listener. Once you supply a custom container, you own all container properties rather than setting them on both the adapter/DSL and expecting the framework to reconcile conflicts.

### 6.3. Choosing the Right ACK Mode

| Mode | Meaning for inbound adapters | Risks |
| --- | --- | --- |
| `AUTO` | Container ACKs when the **synchronous flow** finishes normally | Errors swallowed by an error flow, or thread handoffs ACKing before business commit |
| `MANUAL` | Code explicitly calls `basicAck`/`basicNack` using delivery tag and receiving channel | Forgetting to ACK, ACKing before commit, ACKing on a stale channel after reconnect |
| `NONE` | Broker considers delivery complete on send, waiting for no ACK | Worker crash mid-processing can **lose business work** |

In manual mode, the AMQP channel and delivery tag may be passed via headers `amqp_channel` / `amqp_deliveryTag`. Use them only within the exact channel context and verified version; never ship delivery tags across executors or external services and ACK blindly after reconnects.

## 7. Outbound Channel Adapter: From `MessageChannel` Out to RabbitMQ

The outbound side uses `Amqp.outboundAdapter(...)`, a **one-way** endpoint. Example creating a `DirectChannel` bridging to our declared exchange:

```java
import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.amqp.dsl.Amqp;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration(proxyBeanMethods = false)
public class OutgoingOrderFlow {
    @Bean("outgoingOrders")
    MessageChannel outgoingOrders() {
        return new DirectChannel();
    }

    @Bean
    IntegrationFlow outboundProcessedOrders(
            AmqpTemplate amqpTemplate,
            @Qualifier("outgoingOrders") MessageChannel outgoingOrders) {
        return IntegrationFlow.from(outgoingOrders)
                .handle(Amqp.outboundAdapter(amqpTemplate)
                        .exchangeName(IntegrationOrdersTopology.EXCHANGE)
                        .routingKey("processed"))
                .get();
    }
}
```

Application code can send to that channel without calling `RabbitTemplate` directly:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.stereotype.Service;

@Service
public class ProcessedOrderEmitter {
    private final MessageChannel outgoingOrders;

    public ProcessedOrderEmitter(
            @Qualifier("outgoingOrders") MessageChannel outgoingOrders) {
        this.outgoingOrders = outgoingOrders;
    }

    public void emit(String operationId) {
        boolean sent = outgoingOrders.send(
                MessageBuilder.withPayload("processed:" + operationId).build());
        if (!sent) {
            throw new IllegalStateException("MessageChannel did not accept send");
        }
    }
}
```

With `DirectChannel`, `send()` invokes the subscriber on **the same thread**; synchronous outbound errors propagate back. Still, **`send() == true` does not mean a RabbitMQ publisher confirm arrived**, much less that a downstream consumer wrote to its database. To know the broker accepted a publish, configure **publisher confirms**; to catch missing bindings, enable **returns** or other monitoring.

### 7.1. Chaining Inbound and Outbound in One Flow

When business logic genuinely follows **queue → transform → publish to exchange**, you can use a single flow instead of two separate flows:

```java
@Bean
IntegrationFlow orderBridge(ConnectionFactory connectionFactory,
                            AmqpTemplate amqpTemplate,
                            IdempotentOrderService service) {
    return IntegrationFlow
            .from(Amqp.inboundAdapter(connectionFactory, "si.orders.in"))
            .handle(String.class, (payload, headers) -> {
                service.processIdempotently(payload);
                return "processed:" + payload;
            })
            .handle(Amqp.outboundAdapter(amqpTemplate)
                    .exchangeName("si.orders.events")
                    .routingKey("processed"))
            .get();
}
```

This is an **alternative** to section 6's inbound flow—do not register **both** active on `si.orders.in`, or they become **competing consumers**. Using a single synchronous direct flow lets outbound publish failures (when synchronous) affect the inbound ACK, yet **still provides no atomic transaction spanning DB commit, inbound ACK, and outbound broker confirm**. When events must never be lost after DB commit, use a **transactional outbox** and dedicated relay publisher.

### 7.2. Keeping Boundaries Between Business Logic and Transport

In real codebases, keep `IdempotentOrderService` separate from AMQP routing layers. The service receives a validated envelope, runs its transaction, and returns a result. The flow handles mapping and routing—never bury long SQL transactions inside SpEL expressions or unwieldy lambdas. `.handle(...)` steps only wire the service into the flow; durability logic lives in the business layer.

## 8. Request/Reply Gateways: Server and Client Over RabbitMQ

When calling a worker in RPC style, each side plays a distinct role:

```mermaid
sequenceDiagram
    participant A as Application A / @MessagingGateway
    participant OG as Outbound Gateway
    participant Q as RabbitMQ request queue
    participant IG as Inbound Gateway
    participant S as Shipping Quote Service
    A->>OG: quote("weight:5")
    OG->>Q: AMQP request + correlation / replyTo
    Q->>IG: delivery
    IG->>S: Spring Integration request
    S-->>IG: quote result
    IG-->>OG: AMQP reply
    OG-->>A: "quote:5"
```

### 8.1. Service B: Inbound Gateway Is the **Request Receiver**

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.amqp.dsl.Amqp;
import org.springframework.integration.dsl.IntegrationFlow;

@Configuration(proxyBeanMethods = false)
public class QuoteServerIntegration {
    @Bean
    IntegrationFlow quoteServer(ConnectionFactory connectionFactory) {
        return IntegrationFlow
                .from(Amqp.inboundGateway(
                        connectionFactory, "si.quote.requests"))
                .transform(String.class, request -> {
                    if (!request.startsWith("weight:")) {
                        throw new IllegalArgumentException("Bad request");
                    }
                    return "quote:" + request.substring("weight:".length());
                })
                .get();
    }
}
```

`si.quote.requests` must be **declared beforehand** via a `Queue` bean or RabbitMQ management. `Amqp.inboundGateway` receives the request, feeds it into the flow, and awaits the flow's reply payload; it uses `replyTo`/correlation from the AMQP request (or configured fallback reply routing). In production validate schemas, deadlines, and operation IDs to avoid executing twice when callers retry.

### 8.2. Service A: Outbound Gateway Is the **Request Sender**

```java
import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.amqp.dsl.Amqp;
import org.springframework.integration.annotation.IntegrationComponentScan;
import org.springframework.integration.annotation.MessagingGateway;
import org.springframework.integration.dsl.IntegrationFlow;

@Configuration(proxyBeanMethods = false)
@IntegrationComponentScan
public class QuoteClientIntegration {
    @Bean
    IntegrationFlow quoteClient(AmqpTemplate amqpTemplate) {
        return flow -> flow
                .handle(Amqp.outboundGateway(amqpTemplate)
                        .routingKey("si.quote.requests"));
    }
}

@MessagingGateway(defaultRequestChannel = "quoteClient.input")
interface ShippingQuoteClient {
    String quote(String request);
}
```

With no exchange specified, `routingKey("si.quote.requests")` sends via the **default exchange** by queue name. Any service can inject `ShippingQuoteClient` and invoke `quote("weight:5")` once the flow and client initialize. Without `@IntegrationComponentScan` or equivalent registration, Spring will not generate the proxy; never expect interface annotations to work when component scanning is disabled.

**Timeouts live in two distinct places**:

- `RabbitTemplate.replyTimeout` is how long the client **waits for the AMQP reply**. In raw `RabbitTemplate.convertSendAndReceive()`, timeout yields `null`. With **Spring Integration's outbound gateway**, `requiresReply=true` by default turns a missing reply into an exception.
- `replyTimeout` on the **outbound gateway endpoint** governs sending the reply **into the Spring reply channel** if that channel can block—not how long the RabbitMQ service spends processing the request. Likewise, the inbound gateway has its own timeout waiting for a response on its reply channel across thread handoffs.

Therefore, when testing deadline-expired requests, verify **which layer timed out** rather than comparing two identically named properties as if they were the same.

### 8.3. Why RPC Timeouts Can Cause Duplicates

```text
Caller sends op-77 --> Worker receives --> DB commit --> Reply lost
Caller times out (UNKNOWN state)
Caller retries same op-77 --> Worker receives again --> dedupes --> skips 2nd commit
```

Never interpret a "reply timeout" exception as "the server did nothing." For RPCs with side effects (orders, payments), always use durable `operationId`s, idempotent servers, reconciliation, and explicit deadlines. RPC suits fast queries and short coordination; if work takes minutes or callers should decouple, **one-way events/choreography** are usually simpler and more resilient.

### 8.4. When to Use the Async Outbound Gateway

`Amqp.asyncOutboundGateway(asyncRabbitTemplate)` helps when poller/flow threads must not **block waiting for replies**. When a reply arrives, downstream steps resume on the reply-receiving thread. However:

- You must configure `AsyncRabbitTemplate` and a reply listener/container matching your Spring AMQP version.
- Late replies, timeouts, error channels, correlation, and shutdown still need handling.
- "Async" here **does not** mean exactly-once, nor does it guarantee downstream committed.
- Without clear concurrency/latency requirements, the synchronous outbound gateway is simpler.

## 9. `errorChannel`, Retries, and ACK: Error Flows Can Alter Broker Settlement

A flow failure can happen at many points: JSON conversion, filters, transformers, DB writes, outbound publishing, or RPC timeouts. Classify each:

| Error | Desired handling | Typical implementation |
| --- | --- | --- |
| Malformed schema payload | Never retry infinitely; move to quarantine/DLQ with reason | Reject/DLX, recoverer, persist incident metadata |
| Transient DB error | Bounded retry with backoff | Container retry advice or controlled flow retry |
| External dependency timeout | Avoid hot loops; never assume business didn't run | Retry + idempotency + reconciliation |
| Wrong outbound routing key | Detect missing binding | `mandatory` / publisher returns and route checks |
| Missing publisher confirm | Uncertain publish outcome | `CorrelationData`, outbox, idempotent retry |
| Gateway request/reply error | Return contract error reply or reject request | Error flow + correlation; avoid bad ACKs |

### 9.1. Easy Message-Loss Trap: Error Flows Swallowing Exceptions

For an AMQP **inbound channel adapter** using `AcknowledgeMode.AUTO`, if an `errorChannel` is wired, the framework sends an `ErrorMessage` there. **If the error flow handles the error and returns normally**, the container treats the original message as handled and **ACKs it**. Sometimes that is intended (a poison message was durably saved to quarantine), yet it is dangerous if the handler merely logs and returns.

```text
AMQP delivery
    |
Inbound adapter -> transform throws
    |
errorChannel -> logger -> returns normally
    |
Container may ACK original delivery
    |
No retry / no DLQ from original queue
```

For retryable errors, **let the exception propagate back to the container** or use explicit ACK/NACK/manual recovery matching your version's exact semantics. If an error flow persists messages to a DB/quarantine and returns, ACK only after **durable persistence** succeeds. Never create one global `errorChannel` that "logs and swallows everything" across all adapters.

### 9.2. Never Stack Unbounded Retries Across Both Layers

- **Spring Integration flow retry**: retries an integration step/handler in-JVM.
- **Spring AMQP container retry**: retries a delivery before rejecting or invoking a recoverer.
- **RabbitMQ DLX/TTL**: broker-level path for delaying or storing failed messages.

If a flow retries 5 times, the container retries 5 times, and the broker requeues indefinitely, a single poison message can execute dozens of times, spiking DB load and starving healthy consumers. Define a single **retry budget** per error class, log attempt numbers, and route to DLQ/quarantine past the threshold.

### 9.3. Avoid Handing Messages to an Executor and ACKing Before Commit

If an inbound adapter sends into an `ExecutorChannel`, the listener may return the moment the task **is queued on the executor**, not when the DB work finishes. Different Spring Integration/Spring AMQP versions and channel/transaction configs resolve acknowledgements differently; never assume "`AUTO` always waits for the end of the flow across threads." When async execution is needed, the safer common pattern is:

1. Synchronous first handler writes a **durable handoff** (transactional outbox or job record).
2. Adapter/container ACKs once the handoff commits.
3. Background workers process jobs from the durable store idempotently.

Use in-memory queues or task executors as the sole handoff only when the application **tolerates** losing in-flight data on process crash.

## 10. Publisher Confirms, Returns, and Outbound Reliability Boundaries

In Spring AMQP 0-9-1, **publisher confirms** tell you the broker accepted the publish under confirm rules; **publisher returns** notify you that a `mandatory` message could not route to any matching queue. These two signals are **distinct**: the broker can confirm **ACK** on a publish while simultaneously **returning** the message because no binding matched.

```text
Spring Integration outbound adapter
            |
            v
      RabbitTemplate -> RabbitMQ exchange
                           |
                      route to queue?
                       /          \
                      yes         no (mandatory)
                       |           |
                 confirm ACK     basic.return
                                   |
                             confirm ACK can still occur
```

In Spring Boot with `RabbitTemplate`, enable:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

In Spring Integration outbound endpoints, there are two ways to wire confirms:

1. Configure **`confirmCorrelationExpression`, confirm ACK/NACK channels, and a return channel** on the adapter/gateway. This fits when confirms drive downstream flow branches.
2. Since Spring Integration 5.4, attach `CorrelationData` via header `AmqpHeaders.PUBLISH_CONFIRM_CORRELATION` and await or attach callbacks to its future—**do not simultaneously configure** confirm channels from option 1.

Example sending through `outgoingOrders` from section 7:

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.support.MessageBuilder;

// Inside a service/test with injected MessageChannel outgoingOrders.
CorrelationData correlation =
        new CorrelationData(UUID.randomUUID().toString());

boolean acceptedLocally = outgoingOrders.send(
        MessageBuilder.withPayload("processed:op-101")
                .setHeader(AmqpHeaders.PUBLISH_CONFIRM_CORRELATION, correlation)
                .build());
if (!acceptedLocally) {
    throw new IllegalStateException("MessageChannel rejected send");
}

CorrelationData.Confirm confirm = correlation.getFuture()
        .get(10, TimeUnit.SECONDS);
if (!confirm.isAck() || correlation.getReturned() != null) {
    throw new IllegalStateException("Publish nack or unroutable message");
}
```

**Prerequisites:** the `AmqpTemplate` backing the outbound adapter must be a `RabbitTemplate` supporting correlated confirms and returns, with matching connection factory settings enabled. If multiple endpoints need separate callbacks/returns, consider **dedicated templates per endpoint** instead of overwriting callbacks on one shared template. This snippet shows method body logic assuming an injected `outgoingOrders`, not a standalone Java class.

**A confirm timeout does not guarantee publish failure:** the broker may have persisted the message before the connection dropped ahead of the ACK. Retrying can create duplicates; producers should use an outbox with a fixed `operationId`, and consumers must be idempotent. Publisher confirms never replace consumer acknowledgements or business DB commits.

## 11. Header Mapping, Converters, and Correlation Pitfalls

Inbound adapters/gateways convert AMQP messages into Spring Messaging messages. By default, `DefaultAmqpHeaderMapper.inboundMapper()` maps only **standard AMQP properties**; custom application headers may **not appear** in Spring Integration headers unless explicitly mapped.

| Information | How to handle it |
| --- | --- |
| `contentType` and payload type | Use aligned converters across producer and consumer; for JSON configure safe converters—never deserialize arbitrary classes from untrusted data |
| `correlationId` and `replyTo` | Preserve gateway/RPC contracts; never overwrite arbitrarily with another tracking ID |
| `operationId` / `eventId` | Keep in the payload or explicitly mapped headers; use for deduplication |
| Custom `tenantId`, `schemaVersion` | Configure header mapper or mapped request/reply headers if needed; enforce security checks |
| Delivery tag / channel | Use solely for manual ACK within the active inbound context; never forward as business payload |
| Trace context | Use proper propagation/observation and header allowlists; never log secrets |

Never use wildcard `*` to copy **all** custom headers from untrusted sources into other services or queues. They can carry tokens, user details, or sensitive metadata. Map only headers belonging to the explicit message contract.

### 11.1. Durable Message Envelope

Example event JSON (illustrative schema):

```json
{
  "eventId": "evt-101",
  "operationId": "op-101",
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "order-42",
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

Events carry IDs for reconciliation and idempotency, while schema versions enable safe consumer upgrades. Inside transformation flows, **never accidentally mint a new ID** on retries/republishes when business logic needs to recognize the same effect. Keep internal namespaces stable, and avoid stuffing raw customer IDs into high-cardinality metric tags or queue names.

## 12. EIP Patterns That Pair Best with AMQP

Spring Integration shines when composing **independent steps** governed by explicit rules. Yet every pattern carries reliability costs:

| Pattern | Example | Reliability caveat |
| --- | --- | --- |
| **Transformer** | Map AMQP JSON into an internal contract DTO | Conversion failures need clear dead-letter/quarantine paths |
| **Filter** | Skip duplicates, reject invalid events | Distinguish deliberate drops from retryable errors |
| **Router** | Send `order.created` to validation, `order.cancelled` to compensation | Never route on untrusted user headers; guard default routes |
| **Splitter** | Split one batch order into N logical tasks | Assign unique operation IDs per item; never promise per-item ACK for one physical delivery |
| **Aggregator** | Collect N system replies into one outcome | Requires correlation/release strategies, group timeouts, and persistent `MessageStore` to survive restarts |
| **Recipient List / Publish–Subscribe** | Send the same event to multiple business branches | In-process pub/sub is not a fanout exchange and adds no broker durability |
| **Content Enricher** | Fetch extra data from inventory or another service | Timeouts, fallbacks, concurrency caps, and idempotent side effects |
| **Bridge** | RabbitMQ → database/outbox or Kafka/HTTP | Upstream ACK / downstream publish gap still exists; needs replay strategy |

### 12.1. When You Need to Broadcast to Multiple Services

Instead of one inbound adapter reading **one queue** into a `PublishSubscribeChannel` hoping multiple distinct services all receive every event, design **an exchange and separate queues per consumer group**:

```mermaid
flowchart LR
    P["RabbitTemplate"] --> X["fanout/topic exchange"]
    X --> QA["queue: billing"]
    X --> QB["queue: audit"]
    QA --> IA["Billing inbound adapter"]
    QB --> IB["Audit inbound adapter"]
```

On a single queue, multiple adapters or listeners act as **competing consumers** (each delivery normally goes to one consumer in the group), not broadcast. For multi-branch execution **inside one JVM**, `PublishSubscribeChannel` can fit, provided you understand how it handles errors, executors, and ACKs.

### 12.2. Aggregators and Persistent Stores

An `Aggregator` buffers message groups until all expected items arrive. With an in-memory `SimpleMessageStore`, a JVM crash wipes partial groups. For business-critical workflows, use a supported persistent `MessageStore` (JDBC/Redis), `groupTimeout`, release strategies, idempotency, and cleanup. Test missing items, duplicates, out-of-order arrivals, restarts, and downstream handler side effects.

### 12.3. When Should You Skip Spring Integration?

If an app only has one straightforward listener calling a transactional service and one template publish, Java DSL adds channels and adapters without solving any new problem. Never wrap every Java method in an `IntegrationFlow`. Introduce the framework only when it makes flows **clearer to explain, reuse, measure, evolve, and test**—not just because EIP offers many patterns.

## 13. Variants: Polled Adapters, RabbitMQ Streams, and AMQP 1.0

### 13.1. Message-Driven vs. Polled Inbound Adapters

`Amqp.inboundAdapter(...)` is **message-driven** via a listener container. Spring Integration also offers `Amqp.inboundPolledAdapter(...)` / `AmqpMessageSource` to actively poll messages on a `Poller` schedule. Unless scheduled polling is explicitly required, message-driven adapters are simpler and more efficient.

With polled adapters, understand `receive`, poll latency, error handling, ACK/nack, queue capacity, and poller intervals; never switch to polling just to "throttle messages," because RabbitMQ already provides prefetch and consumer flow control.

### 13.2. RabbitMQ Streams

RabbitMQ Streams use an **append-only log** and **offsets/replay** rather than queue-style ACK and deletion. Spring Integration provides dedicated Stream channel adapters built on `spring-rabbit-stream` / the RabbitMQ Stream client. Unless your architecture intentionally uses the native Stream protocol, do not shoehorn Streams into every `IntegrationFlow`. When historical replay or super streams are required, test offsets, retention, partitions, and consumer identity.

### 13.3. RabbitMQ AMQP 1.0 — A Separate Endpoint Family

Starting in **Spring Integration 7.0**, **AMQP 1.0** adapters/gateways sit atop `spring-rabbitmq-client`. Relevant classes/DSL include `AmqpClientMessageProducer`, `AmqpClientMessageHandler`, `AmqpClientInboundGateway`, and `AmqpClient`, backed by `RabbitAmqpTemplate`/`AmqpConnectionFactory`. Java DSL snippet for the **1.0** stack:

```java
// Illustrative AMQP 1.0 snippet; do not mix with a 0-9-1 ConnectionFactory.
@Bean
IntegrationFlow amqp10Receive(AmqpConnectionFactory connectionFactory) {
    return IntegrationFlow
            .from(AmqpClient.inboundChannelAdapter(
                    connectionFactory, "amqp10.orders"))
            .handle(message -> System.out.println(message.getPayload()))
            .get();
}

@Bean
IntegrationFlow amqp10Send(RabbitAmqpTemplate amqpTemplate) {
    return flow -> flow
            .handle(AmqpClient.outboundAdapter(amqpTemplate)
                    .exchange("amqp10.events")
                    .routingKeyExpression("'created'"));
}
```

In Spring Integration 7.x, the imports are `org.springframework.integration.amqp.dsl.AmqpClient`, `org.springframework.integration.dsl.IntegrationFlow`, `org.springframework.amqp.rabbitmq.client.AmqpConnectionFactory`, and `org.springframework.amqp.rabbitmq.client.RabbitAmqpTemplate`—distinct from the `org.springframework.amqp.rabbit.connection.ConnectionFactory` used by classic `Amqp.inboundAdapter(...)`.

The AMQP 1.0 outbound adapter sends **asynchronously**; publish errors should route to an appropriate `errorChannel`, and synchronous handler completion must not be mistaken for broker persistence. Check Spring Integration/Spring AMQP and RabbitMQ broker versions—especially **address v2, settlement, and SASL/TLS**—when switching protocols.

## 14. Designing Tests from Simple Flows to End-to-End Faults

### 14.1. Unit / Component Tests

Never force every test to spin up a broker. Test business handlers, validation, transformations, routing decisions, error classification, and idempotency with unit tests. For `DirectChannel` EIP flows, spin up a focused Spring test context, send `MessageBuilder.withPayload(...).build()` to the input channel, and assert on the output channel or a spy handler.

What **unit tests cannot prove**: exchange existence, binding correctness, broker ACKs, DLXs, networked RPC correlation, or publisher returns.

### 14.2. Integration Tests with a Real RabbitMQ

With Testcontainers or an isolated test broker, deploy the topology from section 5 and verify:

1. `RabbitTemplate.convertAndSend("si.orders.events", "created", "op-101|order-42")` reaches the inbound adapter, and the service persists business state **exactly once**.
2. Sending to `outgoingOrders` delivers `processed:...` to **queue `si.orders.processed`**—do not stop asserting at `MessageChannel.send()`.
3. Publishing with an unbound routing key under `mandatory=true` triggers a **return** (possibly alongside a publisher ACK) rather than hanging on the destination queue.
4. Forcing a transient service error verifies attempt counts, backoff, DLQ behavior, and absence of hot requeue loops.
5. Forcing a conversion/validation error ensures `errorChannel` does not accidentally cause the container to ACK a message meant for the DLQ.
6. Having the outbound gateway call the inbound gateway verifies correlated request/reply; adding deliberate server delay verifies timeouts/late replies cause no duplicate side effects.
7. Stopping the listener container between DB commit and ACK causes redelivery, while the business unique key still commits only once.

Wait with `CountDownLatch`/Awaitility and explicit deadlines rather than `Thread.sleep(300)` hoping timing lines up. Isolate queues/vhosts per suite so tests never compete unexpectedly on shared queues.

### 14.3. Assertion Pattern Based on Business State

```java
// Illustrative integration test body; assumes beans are injected.
rabbitTemplate.convertAndSend(
        "si.orders.events", "created", "op-101|order-42");

await().atMost(java.time.Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(orderRepository.countEffects("op-101")).isEqualTo(1);
        });

// Resend the same operationId to simulate duplicate delivery/publish.
rabbitTemplate.convertAndSend(
        "si.orders.events", "created", "op-101|order-42");

await().atMost(java.time.Duration.ofSeconds(10))
        .untilAsserted(() ->
            assertThat(orderRepository.countDeduplicated("op-101"))
                    .isGreaterThanOrEqualTo(1));

assertThat(orderRepository.countEffects("op-101")).isEqualTo(1);
```

`orderRepository` and its methods are **illustrative business test fixtures**, not built-in Spring AMQP APIs. Real projects back tests with a database and unique constraints inside `IdempotentOrderService`'s transaction. Asserting `verify(handler, times(1))` is insufficient: RabbitMQ can redeliver, and the invariant is **one business effect**, not necessarily one handler call.

### 14.4. Recommended Test Matrix

| Case | One-way adapter | Two-way gateway | What to verify |
| --- | --- | --- | --- |
| Happy path | Publish → queue → flow → output | Request → matching reply | Payload, routing, business commit |
| Wrong route | Publisher return; message misses queue | Unroutable request vs. remote timeout | Return code, error classification |
| Transient DB error | Bounded retries, proper ACK/NACK/DLQ | Failure/reply policy | Zero lost messages, no infinite loops |
| Crash after DB commit before ACK | Redelivery | Caller may time out | Operation ID commits only once |
| Missing header mapping | Custom header vanishes or defaults | Broken correlation/reply mapping | Schema, trace, header allowlist |
| Async channel/worker crash | Possible lost internal handoff | Late reply | Durable handoff or idempotent compensation |
| Shutdown / rolling deploy | Cancel consumer, wait in-flight, requeue unacked | Pending replies may drop | Drain deadline, reconciliation |

## 15. Observing and Operating Integration Flows

A multi-endpoint `IntegrationFlow` needs **stable endpoint IDs** and metrics/traces/logs so you can pinpoint failures at:

- **Broker:** ready/unacked counts, consumer count, queue age, publish/deliver/ack rates, returns/confirms, DLQ.
- **Application:** message rates across input/output channels, transformer/service activator latencies, error channel rates, retry counts, RPC latency/timeouts.
- **Business:** committed operation IDs, skipped duplicates, pending outbox rows, quarantined poison messages.

Never put `customerId`, `messageId`, `correlationId`, or dynamic queue names into **unbounded metric labels**. Keep them in access-controlled logs/traces/audits; restrict metrics to bounded labels (`service`, `flow_id`, `endpoint_type`, `outcome`, `queue_class`). When bridging Spring Integration observation with Spring AMQP tracing, verify version alignment and header mapping so trace context survives across gateways.

### 15.1. Lifecycle and Deployment

- Inbound adapters own listener containers: on shutdown, wait for in-flight handlers to finish or consciously accept redelivery of unacked messages.
- Use `DirectChannel` to keep processing synchronous whenever ACK must follow business commit.
- Never push from an outbound flow into an in-memory `QueueChannel` and consider the message safely "delivered."
- When scaling out multiple pods, inbound adapters/`@RabbitListener`s on the **same queue** act as competing consumers; if fanout is needed, bind separate queues.
- Pre-provision and roll out topology carefully to prevent exchange/queue argument mismatches and `PRECONDITION_FAILED`.
- Never share `RabbitTemplate` callbacks across outbound endpoints without checking for conflicts.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Using `@RabbitListener` requires Spring Integration." | Spring AMQP runs standalone; add Spring Integration only when EIP/flow orchestration helps. |
| "Inbound/outbound are named from RabbitMQ's viewpoint." | Direction is defined relative to the **Spring Integration application**. |
| "`@MessagingGateway` means a remote RPC call is happening." | It is only a Java interface proxy; the **AMQP outbound gateway** performs RPC over RabbitMQ. |
| "Channel adapters always support replies." | Adapters are **one-way**; gateways are **request/reply**. |
| "`MessageChannel.send()` succeeding = broker ACKed." | Send may only confirm local handoff; you still need publisher confirms/returns. |
| "Publisher confirm ACK = message landed in the right queue." | Unroutable mandatory messages can be returned even when the publish gets a confirm ACK. |
| "`errorChannel` just logs the error, so the message will requeue." | An error flow swallowing errors under `AUTO` ACK can cause the container to ACK. |
| "`ExecutorChannel` preserves the same transaction/ACK as `DirectChannel`." | Thread boundaries alter completion semantics; use durable handoffs or verify ACK behavior. |
| "`QueueChannel` is a durable RabbitMQ queue." | In-memory channels have zero broker durability. |
| "`@Transactional` makes inbound ACK + DB commit + outbound publish atomic." | There is no distributed atomicity; use outbox/inbox/idempotency and retries. |
| "Changing port 5672 switches AMQP 0-9-1 to AMQP 1.0." | You must switch client, protocol, and DSL (`AmqpClient` for the 1.0 stack). |

## 17. Architecture Decision Checklist

Before introducing Spring Integration AMQP into production, answer:

1. **Do we truly need a multi-step flow?** Or are `@RabbitListener` + service + `RabbitTemplate` clearer?
2. **Which endpoints are one-way and which are request/reply?** Are we confusing `@MessagingGateway` with an AMQP gateway?
3. **Are topology and permissions explicit?** Are exchanges, queues, bindings, DLXs, vhosts, TLS, and configure/write/read rights controlled?
4. **Where is the ACK boundary?** Could any in-memory `ExecutorChannel`/`QueueChannel` trigger ACK before commit?
5. **Can filters or error flows lose messages?** For retryable errors, do exceptions return to the container and route properly to retries/DLQs?
6. **How are publishes verified?** Do we have correlated confirms, mandatory returns, an outbox, and stable operation IDs?
7. **Are RPC timeouts clear?** Do we distinguish AMQP reply timeouts from internal reply-channel timeouts and `UNKNOWN` states?
8. **Does header mapping drop contract data?** Are custom headers allowlisted, converters aligned, and trace context propagated?
9. **Are scaling and rollouts safe?** Do consumers compete as intended, with graceful drains, retry budgets, DLQs, and idempotency?
10. **Do integration tests assert business outcomes?** Rather than merely asserting send succeeded without exceptions or a subscriber ran once.

**Conclusion:** Spring Integration AMQP offers four integration points—**inbound/outbound channel adapters** and **inbound/outbound gateways**—for connecting RabbitMQ to multi-step `IntegrationFlow`s. Adapters handle **one-way events** and gateways handle **request/reply**; `@MessagingGateway` is simply a convenient caller-facing interface into a flow. When combining `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, keep ACK boundaries, header mapping, retries/DLQs, confirms/returns, and transactions/outboxes crystal clear. **Adopt Spring Integration when EIP orchestration genuinely adds value; otherwise, plain Spring AMQP is leaner and easier to operate.**

### References

- [Spring Integration — AMQP (RabbitMQ) Support](https://docs.spring.io/spring-integration/reference/amqp.html): adapter/gateway suite and `spring-integration-amqp` dependency.
- [Spring Integration — Inbound Channel Adapter](https://docs.spring.io/spring-integration/reference/amqp/inbound-channel-adapter.html): Java DSL, listener containers, ACK modes, and error handling.
- [Spring Integration — Outbound Channel Adapter](https://docs.spring.io/spring-integration/reference/amqp/outbound-channel-adapter.html): `Amqp.outboundAdapter`, exchange/routing, confirms, and returns.
- [Spring Integration — Inbound Gateway](https://docs.spring.io/spring-integration/reference/amqp/inbound-gateway.html): request/reply receiver, `replyTo`, and reply channels.
- [Spring Integration — Outbound Gateway](https://docs.spring.io/spring-integration/reference/amqp/outbound-gateway.html): `Amqp.outboundGateway`, RPC, `requiresReply`, and timeouts.
- [Spring Integration — Asynchronous Outbound Gateway](https://docs.spring.io/spring-integration/reference/amqp/async-outbound-gateway.html): `AsyncRabbitTemplate`, reply processing, and error channels.
- [Spring Integration — Alternative Publisher Confirms and Returns](https://docs.spring.io/spring-integration/reference/amqp/alternative-confirms-returns.html): `AmqpHeaders.PUBLISH_CONFIRM_CORRELATION`.
- [Spring Integration — Inbound Message Conversion](https://docs.spring.io/spring-integration/reference/amqp/conversion-inbound.html): converters, header mapping, and how error channels affect ACKs.
- [Spring Integration — AMQP 1.0 Support](https://docs.spring.io/spring-integration/reference/amqp/amqp-1.0.html): `AmqpClient`/`RabbitAmqpTemplate` and 1.0 endpoints.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, listener containers, confirms, retries, and dead-lettering.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery ACKs, publisher confirms, and reliability boundaries.
