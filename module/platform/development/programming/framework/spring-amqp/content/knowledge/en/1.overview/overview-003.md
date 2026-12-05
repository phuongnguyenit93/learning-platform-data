# Work Queues, Publish–Subscribe, and Request–Reply

In an asynchronous system, "sending a message through RabbitMQ" is always the basic action, yet how you organize **exchanges, queues, bindings, and consumers** determines what actually happens: whether one task is processed by a single worker, an event is delivered to multiple systems, or a call waits for a returned result. These are the three common communication patterns when integrating RabbitMQ via **Spring AMQP** with `RabbitTemplate` and `@RabbitListener`.

After this lesson, you will be able to:

- Distinguish **work queue**, **publish–subscribe**, and **request–reply (RPC)** by purpose and recipient count.
- Design exchanges, queues, and bindings suited to each communication pattern.
- Understand how `RabbitTemplate` sends messages and `@RabbitListener` consumes them in Spring AMQP.
- Identify constraints around processing confirmations, redelivery, timeouts, and fault tolerance.

> These examples use Spring Boot and `spring-boot-starter-amqp`. Payloads use `String` to focus on routing mechanics; in production business implementations, use an explicit schema format (such as JSON), enforce event versioning, and configure an appropriate message converter.

## 1. Shared Foundation: Where Does a Message Go?

With RabbitMQ, producers normally **publish to an exchange**, the exchange uses bindings to route to one or more queues, and the broker delivers messages from each queue to consumers.

```mermaid
flowchart LR
    P[Producer] -->|publish: routing key| X[Exchange]
    X -->|binding| Q1[Queue A]
    X -->|binding| Q2[Queue B]
    Q1 --> C1[Consumer A]
    Q2 --> C2[Consumer B]
```

| Component | Role |
| --- | --- |
| `RabbitTemplate` | Application-side API to publish and, when needed, await a reply. |
| **Exchange** | Receives messages and determines target queues based on exchange type and bindings. |
| **Binding** | Links an exchange to a queue; may contain a routing key or pattern. |
| **Queue** | Holds messages until consumed or evicted according to policy. |
| `@RabbitListener` | Declares a method that receives messages from a queue via a listener container. |

Example using a **direct exchange**: the producer sends with routing key `email.send`; a binding with the same key routes the message into `work.email.q`. With a **fanout exchange**, every bound queue receives a copy regardless of routing key.

The three patterns differ in how queues are arranged, not in requiring three different libraries:

| Criterion | Work Queue | Publish–Subscribe | Request–Reply |
| --- | --- | --- | --- |
| Need | Distribute jobs across workers | Notify multiple parties of the same event | Send a request and obtain a result |
| Typical topology | One queue, competing consumers | One exchange, multiple queues per subscriber | Request queue and reply path |
| Who receives each message? | One consumer at a time within the queue | Once per bound queue; within each queue consumers still compete | One request handler and one reply to the corresponding client |
| Timing relationship | Producer does not wait for worker | Publisher does not wait for subscribers | Client usually waits for reply or timeout |
| Example | Sending emails, generating thumbnails | `OrderCreated` for accounting and notifications | Querying pricing results from another service |

## 2. Work Queue: Sharing Work Across Workers

### 2.1. Mechanism

When multiple `@RabbitListener` instances listen on **one queue**, RabbitMQ distributes messages across those consumers. A message delivered to consumer A will not simultaneously be delivered to B on that delivery. If A fails to acknowledge and its connection drops, the broker can redeliver it to B.

```mermaid
flowchart LR
    P[Job producer] --> X[Direct exchange: work.x]
    X -->|email.send| Q[(work.email.q)]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    Q --> W3[Worker 3]
```

Example: the order service enqueues confirmation email jobs; a pool of workers processes each email. Adding workers increases throughput, but **does not** turn each job into a broadcast delivered to every worker.

### 2.2. Declaring the Topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class WorkQueueConfig {
    @Bean
    DirectExchange workExchange() {
        return new DirectExchange("work.x");
    }

    @Bean
    Queue emailWorkQueue() {
        return QueueBuilder.durable("work.email.q").build();
    }

    @Bean
    Binding emailWorkBinding(
            @Qualifier("emailWorkQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("email.send");
    }
}
```

In a standard Spring Boot application configured with Spring AMQP, `Queue`, `Exchange`, and `Binding` beans can be declared to the broker by `RabbitAdmin` on connection. `durable` keeps the **queue definition** across broker restarts; protecting messages themselves also requires evaluating delivery mode, publisher confirms, queue type, and broker configuration.

### 2.3. Enqueuing and Consuming Jobs

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class EmailJobPublisher {
    private final RabbitTemplate rabbitTemplate;

    EmailJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void enqueueEmail(String emailJobId) {
        rabbitTemplate.convertAndSend("work.x", "email.send", emailJobId);
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class EmailWorker {
    @RabbitListener(queues = "work.email.q", concurrency = "2-5")
    public void sendEmail(String emailJobId) {
        // Look up the job, send the email, and record the result.
        // If an error occurs, throw an exception for the error handler to process.
        System.out.println("Processed email job: " + emailJobId);
    }
}
```

`concurrency = "2-5"` illustrates a listener running 2 to 5 consumers with the **simple listener container**. Separate application instances can also consume from the same queue. Tune concurrency, prefetch, and downstream system limits rather than assuming more consumers is always better.

**Common pitfall:** Spring AMQP's `AUTO` acknowledgement mode means the listener container **automatically sends an ACK after the handler method succeeds**; it does not mean RabbitMQ disables ACKs. If the method throws an exception, reject/requeue/retry behavior depends on listener and error handler configuration. A job may be processed more than once, so side effects like sending emails or charging money need idempotency protection keyed by business ID.

## 3. Publish–Subscribe: Each Party Subscribes to Events

### 3.1. Mechanism

When an order is created, accounting, notification, and analytics systems may all need to know about the `OrderCreated` event. If they all consume from **one queue**, they split the messages and some systems miss events. Each subscriber group needs its **own queue**, bound to the event-emitting exchange.

```mermaid
flowchart LR
    P[Order service] --> F[Fanout exchange: orders.events.x]
    F --> QA[(accounting.orders.q)]
    F --> QN[(notifications.orders.q)]
    QA --> A[Accounting service]
    QN --> N[Notification service]
```

A single publish places a copy of the message into **each bound queue**. When multiple Accounting instances read from `accounting.orders.q`, they still compete to process **the copy in the accounting queue**; Notifications still receives its own copy.

### 3.2. Declaring a Fanout Exchange and Separate Queues

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderEventsConfig {
    @Bean
    FanoutExchange orderEventsExchange() {
        return new FanoutExchange("orders.events.x");
    }

    @Bean
    Queue accountingEventsQueue() {
        return QueueBuilder.durable("accounting.orders.q").build();
    }

    @Bean
    Queue notificationEventsQueue() {
        return QueueBuilder.durable("notifications.orders.q").build();
    }

    @Bean
    Binding accountingBinding(
            @Qualifier("accountingEventsQueue") Queue queue,
            @Qualifier("orderEventsExchange") FanoutExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange);
    }

    @Bean
    Binding notificationBinding(
            @Qualifier("notificationEventsQueue") Queue queue,
            @Qualifier("orderEventsExchange") FanoutExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange);
    }
}
```

The publisher emits the event once; the fanout exchange **ignores the routing key** (the `""` argument below):

```java
rabbitTemplate.convertAndSend(
        "orders.events.x",
        "",
        "{\"type\":\"OrderCreated\",\"orderId\":\"O-17\"}");
```

Two services can have independent listeners:

```java
@RabbitListener(queues = "accounting.orders.q")
public void recordOrder(String eventJson) {
    // Parse the payload and update the accounting ledger.
}

@RabbitListener(queues = "notifications.orders.q")
public void notifyCustomer(String eventJson) {
    // Parse the payload and send the notification.
}
```

In practice, these two methods usually live in **two separate applications**; each service only needs to own its own queue configuration and listener. Placing them together here makes the topology contrast clear.

### 3.3. When to Use a Topic Exchange?

`FanoutExchange` broadcasts to **every bound queue**, regardless of event type. If a subscriber only wants a subset of events, use a `TopicExchange` and binding patterns:

| Published Routing Key | Binding Pattern | Matches? |
| --- | --- | --- |
| `order.created` | `order.*` | Yes |
| `order.cancelled` | `order.*` | Yes |
| `payment.completed` | `order.*` | No |
| `order.created.eu` | `order.#` | Yes |

In topic bindings, `*` matches exactly **one word**, while `#` matches **zero or more words** separated by dots. Whether using fanout or topic, **each subscriber needs its own queue** to receive events independently. RabbitMQ does not retain events for a subscriber whose queue was not bound at publish time, unless another storage or routing mechanism is in place.

## 4. Request–Reply: Ask and Wait for a Result

### 4.1. Mechanism

Sometimes a producer needs a result from a processing service—for example, querying shipping rates before confirming an order. With **request–reply**, the client publishes a request and waits for the server to send back the corresponding reply. On the client side, this operation can look synchronous even though both directions travel over AMQP.

```mermaid
sequenceDiagram
    participant C as Pricing client
    participant X as Request exchange
    participant Q as pricing.rpc.q
    participant S as Pricing server
    C->>X: Request + reply-to + correlation
    X->>Q: Route request
    Q->>S: Deliver request
    S-->>C: Reply via reply-to destination
    Note over C: Correlate reply with request or timeout
```

Two AMQP properties are essential:

- `replyTo`: the address where the server sends the response.
- `correlationId`: an identifier allowing the client to match responses to original requests, especially under concurrent calls.

When using `RabbitTemplate.convertSendAndReceive(...)`, Spring AMQP manages the reply/correlation mechanics for the call. When RabbitMQ supports **Direct Reply-to**, the template commonly uses `amq.rabbitmq.reply-to` to receive responses without creating a dedicated reply queue. Details depend on configuration and versions; do not hard-code this pseudo-queue directly into application topology.

### 4.2. Request Queue and Reply-Producing Server

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PricingRpcConfig {
    @Bean
    DirectExchange pricingRpcExchange() {
        return new DirectExchange("pricing.rpc.x");
    }

    @Bean
    Queue pricingRpcQueue() {
        return QueueBuilder.durable("pricing.rpc.q").build();
    }

    @Bean
    Binding pricingRpcBinding(
            @Qualifier("pricingRpcQueue") Queue queue,
            @Qualifier("pricingRpcExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("pricing.calculate");
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PricingRpcHandler {
    @RabbitListener(queues = "pricing.rpc.q")
    public String calculate(String productCode) {
        // Demo: real business logic would look up data and calculate.
        return productCode + ":100000";
    }
}
```

With a listener that returns a value as shown above, Spring AMQP's infrastructure sends the return value to the request's reply address. In this example, both request and response are `String`, matching the default message converter.

### 4.3. Client Sending Request and Receiving Reply

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class PricingRpcClient {
    private final RabbitTemplate rabbitTemplate;

    PricingRpcClient(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    String calculatePrice(String productCode) {
        Object reply = rabbitTemplate.convertSendAndReceive(
                "pricing.rpc.x", "pricing.calculate", productCode);

        if (!(reply instanceof String result)) {
            throw new IllegalStateException("Did not receive a valid reply");
        }
        return result;
    }
}
```

A reply timeout can be configured in Spring Boot settings:

```yaml
spring:
  rabbitmq:
    template:
      reply-timeout: 3s
```

When the timeout expires, `convertSendAndReceive(...)` may return `null`. **A timeout does not prove the server never processed the request**: the server may have completed the business logic but replied too late, or the reply may have been lost. Therefore, retrying RPC calls risks triggering business operations twice; the server needs idempotency or status lookup by request ID for operations with side effects.

Do not use RPC merely to preserve a synchronous function-call style. If a task runs long or the client does not need an immediate result, push a command onto a work queue and communicate progress or outcomes via events, callbacks, or a status store.

## 5. Reliability Applies to All Three Patterns

Choosing a topology only answers **who receives messages**. It does not yet guarantee that messages will not be lost, duplicated, or processed unsuccessfully. When building reliable Spring AMQP applications, distinguish the following layers:

| Issue | Measure and Limitation |
| --- | --- |
| Broker restart | Durable queues/exchanges and persistent messages help preserve data within broker capabilities; also consider queue type, storage policy, and replication. |
| Publisher wants to know broker received it | Enable **publisher confirms**. Confirms verify broker-side publishing, **not** consumer business processing. |
| Message not routed to any queue | Verify bindings; use `mandatory` + publisher returns or an alternate exchange as needed. A confirm alone does not prove the message reached the intended queue. |
| Worker crashes before ACK | Broker can redeliver unacked messages. Design for **at-least-once** delivery, persist IDs, and make business logic idempotent. |
| Consumer fails continuously | Design bounded retries, backoff, and a dead-letter queue; avoid infinite requeuing causing hot loops. |
| Growing backlog | Monitor ready/unacked counts, consumer count, throughput, and latency; tune prefetch/concurrency based on actual capacity. |
| RPC waiting too long | Set timeouts; distinguish timeouts from failed business results; account for late replies. |

An illustrative configuration for the **simple listener container** when testing a work queue:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 10
        acknowledge-mode: auto
```

`prefetch: 10` limits the number of unacknowledged messages that can be pre-delivered to a consumer as RabbitMQ applies prefetch; it affects load distribution, memory usage, and how long messages sit inside a worker. No single value is optimal for every workload.

**Distinguish three kinds of "confirmation":** publisher confirms from the broker, consumer ACKs to the broker, and business-level success confirmations across services. They address different risks. None of the three patterns in this lesson provides end-to-end **exactly-once** semantics for business operations on its own.

## 6. Scenarios for Choosing a Pattern

Suppose an e-commerce system needs to handle order creation:

1. **Generating an invoice PDF** takes several seconds and can scale with more workers: push the `invoice.generate` command into a **work queue**; workers listen on the queue to share the load.
2. **Order created** needs to notify accounting, inventory, and marketing: publish `OrderCreated` via **publish–subscribe**; each system has its own queue and handles its own errors.
3. **Determining fees right on the checkout screen** requires a result within a short deadline: **request–reply** can be used with an explicit timeout; if the pricing service is slow or unavailable, the application must respond gracefully to the user.

There is no conflict in using all three within the same system: **work queues** to distribute tasks, **publish–subscribe** to distribute events, and **request–reply** for interactions needing direct results.

### Self-Verification Experiments

| Experiment | How to Run | What to Observe |
| --- | --- | --- |
| Load sharing | Run two `EmailWorker` instances and send 10 jobs to one queue | Total processed jobs is 10 assuming no errors/redeliveries; each instance gets a subset, not all 10 each. |
| Event broadcasting | Bind two separate queues to a fanout exchange and publish three events | Each queue holds three message copies if bound before publishing. |
| Offline consumer | Stop one subscriber after its durable queue is created, then publish | Messages accumulate in that subscriber's queue; the other subscriber keeps consuming normally. |
| RPC timeout | Make the handler sleep longer than `reply-timeout` | The client times out even though the server may still finish processing. |
| Reprocessing | Trigger a failure in the worker before ACK and observe retry/requeue policy | The same message can be redelivered; idempotency and retry limits are required. |

### Review Questions

1. Why do two systems reading from the same queue not constitute publish–subscribe?
2. If a fanout exchange has no bound queues at publish time, what happens to the message?
3. Does a successful `@RabbitListener` execution guarantee that the producer knows the business task completed?
4. Why is a timeout in `convertSendAndReceive(...)` insufficient to safely decide to resend a request?
5. When sending `order.created` only to subscribers interested in orders, which exchange and binding would you use?

Understanding the **relationship between exchanges, queues, bindings, and consumers** is the foundation for choosing the right communication pattern. Upcoming topics such as ACKs, publisher confirms, retries, dead-lettering, transactions, and monitoring will add the safeguards needed to operate these patterns in production.
