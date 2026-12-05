# Choosing Polling, Listener, or Request–Reply by Use Case in Spring AMQP

In an asynchronous system built with **RabbitMQ and Spring AMQP**, consuming messages is more than calling a single API. You must decide **who initiates fetching data**, **whether an immediate result is required**, **how processing load fluctuates**, and **how failures are acknowledged, retried, or dead-lettered**.

Suppose an ordering system has three requirements:

1. A report reconciliation job wants to fetch a few messages on a periodic schedule, without keeping a consumer running constantly.
2. A notification service needs to process `order.created` events continuously, without blocking the publisher for a response.
3. A payment service needs to quickly validate an order ID and **receive a result before proceeding**.

Spring AMQP supports three corresponding models: **polling** via `RabbitTemplate.receive(...)` / `receiveAndConvert(...)`, **asynchronous listeners** via `@RabbitListener`, and **request–reply** via `RabbitTemplate.sendAndReceive(...)` / `convertSendAndReceive(...)`.

This lesson belongs to the **Message Consumption** chapter. You will choose models according to business semantics, apply them alongside exchange–queue–binding topologies, and understand the limits of publisher confirms, consumer acknowledgements, retries, dead-lettering, transactions, and observability.

## 1. How Do the Three Models Differ?

```mermaid
flowchart TB
    A["Application needs to receive messages"] --> D{"Primary goal?"}
    D -->|"Process only at scheduled times/cadences"| P["Polling<br/>RabbitTemplate.receive"]
    D -->|"Continuous event processing"| L["Listener<br/>@RabbitListener"]
    D -->|"Must receive result within deadline"| R["Request–reply<br/>convertSendAndReceive"]
    P --> Q1["App actively pulls<br/>from queue"]
    L --> Q2["Broker dispatches to<br/>container consumer"]
    R --> Q3["Send request + wait for reply<br/>with correlation/timeout"]
```

| Criterion | Polling | Asynchronous Listener | Request–Reply |
| --- | --- | --- | --- |
| Who initiates consumption | App calls `receive` | Listener container maintains consumers | Client sends request and waits for reply |
| Result at call time | Message or `null` | Handled via callback/method when message arrives | Reply or wait timeout |
| Typical target latency | Accepts delay until next poll | Low; processed on delivery subject to load | Constrained by request SLA |
| High/continuous load | Often suboptimal, especially positive-timeout polling | Better suited; tune concurrency/prefetch | Can be bounded by concurrent requests and wait times |
| Pace control | Explicit via schedule and call count | Driven by broker, prefetch, consumers, and container | Driven by client call rate and responder speed |
| Response model | No reply by default | No reply by default | Reply correlated to request |
| Error handling | Must explicitly design per receive and processing step | Container supports ACK/NACK, retries, and error handlers | Includes request, responder, reply, and timeout errors |
| Primary use case | Scheduled batches/inspections, low volume | Event-driven processing, work queues | Short RPCs needing an immediate answer |

**Every approach still uses RabbitMQ as the intermediary.** The difference lies in how the application interacts with the queue and how the business contract defines "completion."

### 1.1. Separating three distinct questions

- **Was the message published?** `RabbitTemplate` sends to an exchange; the broker can return a **publisher confirm**.
- **Did the message reach a queue?** The exchange routes via bindings; with `mandatory`, unroutable messages trigger a **publisher return**.
- **Was the message processed?** Depends on the consumer, **ACK/NACK**, business logic, and any reply mechanism.

Never infer all three from a single signal. For example, a confirm ACK **does not prove** the consumer finished; a reply timeout **does not prove** the responder never processed the request.

## 2. Polling: Application Actively Fetches Messages from a Queue

Polling fits scheduled work that does not need a permanent consumer or needs explicit control over when data is pulled. Spring AMQP provides:

```java
Message message = rabbitTemplate.receive("reports.batch");
Object payload = rabbitTemplate.receiveAndConvert("reports.batch");
```

If the queue has no message, these calls **return `null` immediately** by default. Spring also allows specifying a wait timeout:

```java
Message message = rabbitTemplate.receive("reports.batch", 250L);
Object payload = rabbitTemplate.receiveAndConvert("reports.batch", 250L);
```

Here `250L` is **250 milliseconds**. The call can wait up to roughly that duration for a message; if none arrives, it returns `null`. A value of 0 means check immediately, while a negative value can wait unbounded per API semantics; **avoid unbounded waits in threads with SLAs or scheduled tasks**.

### 2.1. Polling does not mean the broker pushes to a listener

```mermaid
sequenceDiagram
    participant S as Scheduled job
    participant T as RabbitTemplate
    participant Q as Queue reports.batch
    S->>T: receiveAndConvert(queue, timeout)
    T->>Q: Fetch one message if available
    alt Message present
        Q-->>T: Message
        T-->>S: Payload
        S->>S: Process and record outcome
    else No message before deadline
        T-->>S: null
    end
    Note over S,Q: Next receive is decided by app schedule
```

**No message** does not mean the broker is broken; an empty queue is often completely normal. Moreover, `receiveAndConvert` can still throw conversion/AMQP exceptions; never swallow all exceptions and pretend the queue is empty.

### 2.2. Scheduled polling example with Spring

The following is a **standalone consumer option** using queue `reports.batch` and `@Scheduled`. In a Spring Boot project, enable scheduling in a configuration class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
public class SchedulingConfig {
}
```

The consumer checks the queue once per second, waiting up to 200 ms per attempt for a message:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ReportPollingWorker {

    private final RabbitTemplate rabbitTemplate;

    public ReportPollingWorker(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Scheduled(fixedDelay = 1000L)
    public void pollOneReport() {
        Object value = rabbitTemplate.receiveAndConvert(
                "reports.batch", 200L);

        if (value == null) {
            // No message within wait window; try again next cycle.
            return;
        }

        if (!(value instanceof String reportId)) {
            throw new IllegalArgumentException(
                    "Unexpected report payload: " + value.getClass());
        }

        // Demo: replace with idempotent processing and
        // outcome persistence/failure recovery.
        System.out.println("Generate report: " + reportId);
    }
}
```

With the default converter and `String` text messages, this example clearly shows polling mechanics. For JSON payloads, configure a matching `MessageConverter` or fetch `Message` to parse and validate yourself.

**Major caveat of this example:** when receiving via the template API and **running business logic afterward**, never assume exceptions from `generateReport(...)` will automatically be NACKed, requeued, or dead-lettered by a listener container. Polling has a different receive/ack lifecycle than `@RabbitListener`. For critical jobs, design appropriate receive/ACK/transaction semantics, persist job state, or choose a listener.

### 2.3. When polling makes sense and when it does not

Polling makes sense when:

- A batch runs on a controlled schedule, such as pulling report-aggregation requests every few minutes.
- Integrating with a legacy system that runs in short cycles rather than keeping a persistent consumer process alive.
- Queue volume is low and polling latency is acceptable.
- An operational tool needs to sample **one** message in a test environment.

Polling is a poor fit when you must continuously process thousands of messages per second, want the fastest broker delivery, or rely on built-in listener container ACK/retry/recovery policies. Non-zero-timeout polling incurs temporary consumer setup overhead per receive and is **usually suboptimal for high load**.

**Never write an unbounded infinite loop** `while(true)` calling `receive` without pacing, wait bounds, or graceful shutdown. It generates heavy empty-poll load and complicates application shutdown.

## 3. Listener: Default Choice for Continuous Event Processing

`@RabbitListener` is the standard API for reacting to events. Spring creates a **listener container** that keeps consumers on the queue and dispatches deliveries to your handler method, eliminating manual polling loops.

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {

    @RabbitListener(queues = "orders.notifications")
    public void onCreated(String orderId) {
        System.out.println("Notify order created: " + orderId);
        // In practice: verify event ID and send notification idempotently.
    }
}
```

This example requires queue `orders.notifications` to exist and be bound to an exchange receiving `order.created`. A listener **does not subscribe directly to an exchange**; it consumes from a queue.

### 3.1. Roles of container, prefetch, and concurrency

```mermaid
flowchart LR
    E["Exchange orders.events"] -->|"order.created"| Q["orders.notifications"]
    Q --> C1["Consumer 1<br/>channel"]
    Q --> C2["Consumer 2<br/>channel"]
    C1 --> B1["Notification handler"]
    C2 --> B2["Notification handler"]
```

Two consumers reading from **one queue** are **competing consumers**: each delivery goes to one consumer rather than being copied to both. If Billing and Notification must both receive an event, they need **two separate queues**, each with its own binding.

In Spring Boot with `SimpleRabbitListenerContainerFactory`, sample config:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
        acknowledge-mode: auto
```

- `concurrency`: initial consumer count; `max-concurrency`: dynamic upper scaling bound per container policy.
- `prefetch`: number of unacknowledged deliveries the broker can dispatch ahead per QoS prefetch; **not the thread count**.
- `acknowledge-mode: auto`: **Spring container** ACKs after successful processing, per listener/error handler behavior. Unlike AMQP `autoAck=true`, where the broker does not wait for consumer ACKs.

Tune these parameters under realistic load alongside handler duration, channel caches, and broker resources. Increasing concurrency does not yield linear throughput if a database or email provider is the bottleneck.

### 3.2. When a listener fails

A listener may:

1. **Succeed:** container sends ACK per configuration.
2. **Hit a transient error:** bounded retry with backoff, followed by ACK/NACK/requeue per policy.
3. **Hit an unprocessable error:** reject/NACK without requeue and route to DLX if the queue has matching dead-letter settings.
4. **Lose connection before ACK:** broker may redeliver to another consumer when eligible.

**Never simply `throw RuntimeException` and assume messages land in a DLQ.** Actual behavior depends on the container retry interceptor, `defaultRequeueRejected`, exception type, queue DLX, and delivery limits.

For consumers with business side effects (sending emails, transferring funds, recording invoices), enforce stable event IDs and **idempotency**. Messages can be reprocessed when publishers retry or deliveries redeliver.

### 3.3. When to choose a listener

Choose a listener when a service must react **as soon as the broker delivers**, traffic is continuous, consumer scaling is needed, and you want container-managed ACK/retry/DLX. It is typically the best fit for domain event handling, background jobs, and async integration.

If an endpoint must return a result to a caller within a tight deadline, a one-way listener **does not satisfy that alone**. Add a request–reply protocol, or design an async API returning `202 Accepted` with a job ID for the caller to query later.

## 4. Request–Reply: When the Caller Needs a Result Within a Deadline

In request–reply, the caller **sends a request** to an exchange and **waits for a correlated reply message**. Spring AMQP provides:

```java
Message reply = rabbitTemplate.sendAndReceive(
        "orders.commands", "order.validate", requestMessage);

Object response = rabbitTemplate.convertSendAndReceive(
        "orders.commands", "order.validate", "ORD-1001");
```

`sendAndReceive` sends/receives `Message` objects, whereas `convertSendAndReceive` applies `MessageConverter` to both request and reply. `RabbitTemplate` manages `reply-to` and **correlation** per configuration.

```mermaid
sequenceDiagram
    participant C as Requester
    participant T as RabbitTemplate
    participant X as RabbitMQ
    participant S as RPC @RabbitListener
    C->>T: convertSendAndReceive(request)
    T->>X: Publish request + replyTo + correlation
    X->>S: Deliver request
    S->>S: Validate business logic
    S-->>X: Publish reply
    X-->>T: Deliver reply with correlation
    T-->>C: Result or null on timeout
```

**Request–reply is RPC over messaging**; it does not turn RabbitMQ into HTTP or create distributed transactions. Clients waiting for replies depend on broker routing time, responder processing time, and reply delivery.

### 4.1. Reply timeout and uncertain outcomes

In `RabbitTemplate`, request–reply methods typically **wait ~5 seconds by default**; change this via `setReplyTimeout(...)` (in milliseconds).

If the timeout expires with no reply, the call usually **returns `null`**. `null` can mean:

- The request never reached the queue due to routing/transport failure.
- The responder was too slow or overloaded.
- The responder finished, yet the reply arrived late, never arrived, or was lost.
- The message failed and was retried/dead-lettered.
- The reply was sent to the wrong address or correlation mismatched.

Thus, **timeout does not equal "business work did not happen."** If a caller retries a request that has side effects, the server must detect duplicates using a **request ID/idempotency key**.

### 4.2. Direct reply-to vs. reply queues

When RabbitMQ supports **Direct Reply-To** and the template uses matching defaults, Spring AMQP uses it for replies instead of declaring a per-request queue, reducing queue declaration overhead.

However, Direct Reply-To has important limits:

- Replies are **not durably persisted** in a standard queue.
- It provides **at-most-once** semantics for replies; if the requester disconnects, the reply can be lost.
- `amq.rabbitmq.reply-to` is a pseudo-queue mechanism; do not expect it to appear like a normal queue in `rabbitmqctl list_queues`.
- Do not use Direct Reply-To if business rules require durable replies retrievable after a caller disconnects.

If a fixed reply queue is needed, design a **reply listener**, correlation, per-requester reply queue names, and lifecycle management so multiple requesters do not compete and steal each other's replies from a shared queue. Fixed setups are more complex and should only be chosen when clearly justified.

### 4.3. When is request–reply appropriate?

Appropriate for **short, bounded** lookups/checks, such as quickly validating an order ID before confirming an action. Poorly suited for long workflows like 20-minute report generation, waiting on slow external vendors, or non-idempotent side effects.

For long operations, **accept commands asynchronously**, store a job ID, and report status via events/DB/APIs. Avoid turning an event-driven pipeline into chained nested RPCs, where each wait compounds latency, cascading timeouts, and connection/channel usage.

## 5. Example Using All Three Models in One Spring AMQP System

To keep boundaries clear, we use **three separate queues**, never reading one queue with three mechanisms simultaneously:

| Model | Exchange | Queue | Routing Key | Role |
| --- | --- | --- | --- | --- |
| Polling | `jobs.events` | `reports.batch` | `report.requested` | Pull report jobs on a cadence |
| Listener | `orders.events` | `orders.notifications` | `order.created` | Send notifications asynchronously |
| Request–reply | `orders.commands` | `orders.validation.rpc` | `order.validate` | Return quick validation result |

**Do not run polling and a listener on the same queue in this example.** Consuming the same queue makes them competing consumers, causing messages to "disappear" from whichever consumer you expected to handle them.

### 5.1. Declaring exchanges, queues, and bindings

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessagingTopology {

    public static final String JOBS_EXCHANGE = "jobs.events";
    public static final String REPORT_QUEUE = "reports.batch";

    public static final String EVENTS_EXCHANGE = "orders.events";
    public static final String NOTIFICATION_QUEUE = "orders.notifications";

    public static final String COMMANDS_EXCHANGE = "orders.commands";
    public static final String RPC_QUEUE = "orders.validation.rpc";

    @Bean
    public Declarables messagingResources() {
        TopicExchange jobs = ExchangeBuilder
                .topicExchange(JOBS_EXCHANGE).durable(true).build();
        Queue reports = QueueBuilder.durable(REPORT_QUEUE).build();
        Binding reportBinding = BindingBuilder.bind(reports)
                .to(jobs).with("report.requested");

        TopicExchange events = ExchangeBuilder
                .topicExchange(EVENTS_EXCHANGE).durable(true).build();
        Queue notifications = QueueBuilder
                .durable(NOTIFICATION_QUEUE).build();
        Binding notificationBinding = BindingBuilder.bind(notifications)
                .to(events).with("order.created");

        DirectExchange commands = ExchangeBuilder
                .directExchange(COMMANDS_EXCHANGE).durable(true).build();
        Queue validation = QueueBuilder.durable(RPC_QUEUE).build();
        Binding validationBinding = BindingBuilder.bind(validation)
                .to(commands).with("order.validate");

        return new Declarables(
                jobs, reports, reportBinding,
                events, notifications, notificationBinding,
                commands, validation, validationBinding);
    }
}
```

`Declarables` groups topology objects so `RabbitAdmin` can declare them. Defining `@Bean`s **does not automatically mean** the broker has the exchanges/queues/bindings; you need `RabbitAdmin` or proper provisioning connected to the **right virtual host** with declare permissions.

### 5.2. Connecting to RabbitMQ

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
```

Vhost `/orders` must exist. In real environments, inject passwords via secrets/environment variables. Concurrency/prefetch values are illustrative and should be tuned to workload and processing characteristics.

### 5.3. Publishing messages to test polling and listener

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public DemoEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void requestReport(String reportId) {
        rabbitTemplate.convertAndSend(
                MessagingTopology.JOBS_EXCHANGE,
                "report.requested",
                reportId);
    }

    public void orderCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                MessagingTopology.EVENTS_EXCHANGE,
                "order.created",
                orderId);
    }
}
```

Calling `requestReport("RPT-001")` routes the message to `reports.batch`, read only when the polling worker calls `receiveAndConvert`. Calling `orderCreated("ORD-1001")` lets the `orders.notifications` listener receive it immediately while active.

### 5.4. RPC responder returning results via @RabbitListener

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderValidationResponder {

    @RabbitListener(queues = MessagingTopology.RPC_QUEUE)
    public String validateOrder(String orderId) {
        // Simple example, not a substitute for real business validation.
        return orderId != null && orderId.startsWith("ORD-")
                ? "VALID"
                : "REJECTED";
    }
}
```

The method returns a `String`. When the request includes `replyTo` set by `RabbitTemplate.convertSendAndReceive`, Spring's listener adapter can **send a reply to that address**. Here **`@SendTo` is unnecessary**, because the reply address travels with the request. `@SendTo` is typically used as a default destination when an inbound message omits `replyTo`.

### 5.5. Requester using RabbitTemplate with explicit timeout

To avoid changing `replyTimeout` for one-way publish/polling flows, we create **two purpose-built templates**. `oneWayRabbitTemplate` is marked `@Primary` so examples injecting `RabbitTemplate` by type get the normal template; the RPC client selects the other bean explicitly via `@Qualifier`. Defining both explicitly also avoids relying on whether Spring Boot auto-creates a default `RabbitTemplate` once application beans are present.

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class RpcTemplateConfiguration {

    @Bean("oneWayRabbitTemplate")
    @Primary
    public RabbitTemplate oneWayRabbitTemplate(
            ConnectionFactory connectionFactory) {
        return new RabbitTemplate(connectionFactory);
    }

    @Bean("validationRpcTemplate")
    public RabbitTemplate validationRpcTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyTimeout(2500L); // 2.5 seconds
        return template;
    }
}
```

Caller:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderValidationClient {

    private final RabbitTemplate rpcTemplate;

    public OrderValidationClient(
            @Qualifier("validationRpcTemplate") RabbitTemplate rpcTemplate) {
        this.rpcTemplate = rpcTemplate;
    }

    public boolean validate(String orderId) {
        Object reply = rpcTemplate.convertSendAndReceive(
                MessagingTopology.COMMANDS_EXCHANGE,
                "order.validate",
                orderId);

        if (reply == null) {
            throw new IllegalStateException(
                    "RPC reply timeout: orderId=" + orderId);
        }

        if (!(reply instanceof String status)) {
            throw new IllegalStateException(
                    "Unexpected RPC reply type");
        }

        return "VALID".equals(status);
    }
}
```

This is a **read/check-only** RPC example with no side effects. It uses the default converter with `String` payloads. For JSON/DTOs, configure converters and explicit type mappings for both request and reply.

**Never interpret `reply == null` as "validation rejected."** It means **no reply arrived before the deadline**; the caller must decide whether to raise an error, retry with the same request ID, or branch to a fallback workflow. In real APIs, distinguish three outcomes—**VALID**, **REJECTED**, and **UNKNOWN/TIMEOUT**—instead of returning a Boolean for everything.

## 6. Choosing a Model for Real-World Requirements

### 6.1. Three illustrative problems

**Problem A – End-of-day reconciliation.** A job runs at 23:00, reads up to a capped number of queued report-aggregation requests, and exits. Polling can fit if volume is small and waiting until run time is acceptable. If jobs run long, involve many workers, and need strict error/requeue semantics, a concurrency-bounded listener or a state-tracked batch system may be safer.

**Problem B – Sending email after order creation.** The ordering service should not wait for email responses. It publishes `order.created` and finishes once publish durability meets system standards; Notification uses `@RabbitListener` to consume and retry independently. This is the right fit for event-driven consumption.

**Problem C – Checking a voucher code before order checkout.** The caller needs a fast answer before continuing. Request–reply over RabbitMQ works if the responder is fast enough, timeout limits are clear, and there are no non-idempotent side effects. If pure synchronous RPC is required and both services already use HTTP/gRPC, compare those options rather than picking AMQP RPC out of habit.

### 6.2. Decision matrix

| Primary Requirement | Polling | Listener | Request–Reply |
| --- | :---: | :---: | :---: |
| Run strictly in app-controlled time windows | **Good** | Possible, requires controlling consumer lifecycle | Not designed for this |
| Continuous low-latency processing | Not preferred | **Good** | Only when a reply is needed |
| Multiple workers load-sharing one queue | Possible, must coordinate manually | **Good** | Responder is typically a listener |
| Caller does not wait for business outcome | Possible | **Good** | Unnecessary overhead |
| Caller must receive result within seconds | Awkward | Requires building reply/status separately | **Good** if workload is bounded |
| Tasks lasting minutes or hours | Possible for manually controlled jobs | **Good** with state tracking | Not preferred |
| Built-in container ACK/retry mechanics | Does not share identical semantics | **Good** | Responder gets listener benefits; caller still manages timeout/reply |
| Durable results after requester goes offline | Requires separate state storage | Event + DB/status service | Direct Reply-To is **unsuitable** |

### 6.3. Combinations often outperform "picking just one"

An architecture can use different models at different boundaries: an API uses request–reply for a quick check; once an order commits, a publisher emits an event for listeners to send emails; an hourly reporting job polls on schedule. Nothing requires using the exact same consumption strategy across every queue.

Crucially, **never accidentally let two models compete on the same queue** when the business expects every group to receive every event. To fan out an event to two independent groups, create **two queues with separate bindings**.

## 7. ACK, Timeouts, Retries, and Dead-Lettering Across Models

| Topic | Polling | Listener | Request–Reply |
| --- | --- | --- | --- |
| **Receiving** | `receive`/`receiveAndConvert` per call | Continuous container `basic.consume` | Responder consumes request, requester receives reply |
| **ACK** | Must understand template/transaction receive/ack semantics; no auto-NACK from external business methods | Governed by `acknowledge-mode` and error handlers | Request ACK depends on responder container; reply has its own lifecycle |
| **Retry** | App or workflow must design it | Retry interceptor, broker redelivery/DLX, and policies | Both request-processing retries and reply-timeout retries |
| **Timeout** | `receiveTimeout`/timeout argument | No per-message wait timeout on caller | `replyTimeout` and overall RPC SLA |
| **Dead-letter** | When broker/consumer rejects or message expires per config; not triggered merely by poll failures | On reject/NACK without requeue or other DLX triggers | Applies to request queue/responder; Direct Reply-To is not a durable reply queue |
| **Duplicate data** | Possible via resend or recovery logic | Possible via redelivery/retry/duplicate publish | Retrying on timeout can send duplicate requests while responder already ran |

### 7.1. A critical polling pitfall

If code does:

```java
String reportId = (String) rabbitTemplate.receiveAndConvert(
        "reports.batch");

if (reportId != null) {
    processExpensiveReport(reportId); // May throw after receive
}
```

**do not assume** an exception in `processExpensiveReport` makes RabbitMQ return that message to the queue to be read again. Verify the exact `receive`/ack/transaction semantics and design a recovery plan; for critical tasks, it is usually better to use a listener that ACKs after processing with retry/DLQ or persist job state in a DB.

### 7.2. RPC timeouts can trigger duplicate side effects

Suppose an RPC **deducts loyalty points**:

1. Client sends request with `requestId=cmd-123`.
2. Responder deducts points and commits to the DB.
3. Reply arrives late or is lost; client times out.
4. Client retries the same business request.
5. If the responder does not check `requestId`, points can be deducted twice.

Thus, request–reply does not grant exactly-once semantics. Fix this with **responder-side idempotency** (checking the command ID inside the same DB transaction), or avoid RPC for side effects and switch to a stateful asynchronous workflow.

### 7.3. Publisher confirms differ from replies

A publisher confirm indicates the broker handled the publish at the AMQP level; a **reply** is a **new message** carrying the responder's result. You can get a publisher confirm ACK yet no reply, or get a reply while still needing to apply business logic to that result.

Consumer ACKs confirm request delivery, not reply transmission. With Direct Reply-To, replies can be lost if the requester goes offline; hence never use a reply timeout as proof of side-effect outcome.

### 7.4. Placing DLX and outbox in the right spots

For event-processing listeners, permanent errors can route via DLX/DLQ when queues and containers are configured properly; transient errors can retry with bounded backoff. For publishers needing guaranteed event emission after DB commit, use a **transactional outbox**, publisher confirms, and consumer idempotency.

A conversion error occurring before `@RabbitListener` is invoked still requires a container error handler; `try/catch` inside the listener method alone does not cover all failures.

## 8. Hands-On Verification on RabbitMQ

### 8.1. Checking topology

After the application connects and `RabbitAdmin` declares resources, inspect the `/orders` vhost:

```bash
rabbitmqctl list_exchanges -p /orders name type durable

rabbitmqctl list_queues -p /orders \
    name messages_ready messages_unacknowledged consumers

rabbitmqctl list_bindings -p /orders \
    source_name destination_name routing_key
```

You should see the three queues, three bindings, and exchanges per `MessagingTopology`. Active continuous consumers can leave `messages_ready=0` right after publish; distinguish a queue drained by consumption/ACK from an unrouted queue.

### 8.2. Test suite scenarios

| Test | How to Run | Expected Outcome |
| --- | --- | --- |
| **Polling empty queue** | Call `receiveAndConvert("reports.batch", 200L)` | Returns `null` after deadline if empty; does not throw "queue empty" |
| **Polling with data** | Publish `report.requested` to `jobs.events`, wait for scheduled job | Job receives `reportId` on the appropriate poll |
| **Listener active** | Publish `order.created` to `orders.events` | `OrderNotificationListener` is invoked |
| **Two consumers on one queue** | Increase listener concurrency | Each delivery goes to one consumer; not duplicated per consumer |
| **RPC succeeds** | Call `validate("ORD-1001")` | Receives `VALID` and returns `true` within deadline |
| **RPC business rejection** | Call `validate("BAD")` | Receives `REJECTED` and returns `false` |
| **RPC timeout** | Stop responder or delay response past 2.5 seconds | `convertSendAndReceive` returns `null`; caller reports unknown status |
| **RPC late reply** | Responder finishes after caller timed out | Do not assume reply is stored for retry pickup; observe late replies and handle retries |
| **Listener failure** | Throw exception in handler with clear retry/DLX policy | Observe ACK/requeue/DLQ; do not extrapolate from a single exception |
| **Unroutable request** | Publish to valid exchange with unbound key | Check returns/mandatory; do not wait indefinitely for reply |

Test on a **test vhost**, especially when pausing consumers or changing bindings. Never test against queues holding real business data by arbitrarily pulling and processing messages.

### 8.3. Metrics to observe

- **Queues:** `messages_ready`, `messages_unacknowledged`, consumer count, publish/deliver/ack rates, and DLQ depth.
- **Polling:** poll frequency, empty-poll ratio, per-receive latency, and post-receive processing errors.
- **Listener:** processing latency, consumer count, prefetch/concurrency, redeliveries, retry counts, and DLX traffic.
- **Request–reply:** in-flight requests, reply latency, timeout rate, late replies, correlation errors, and responder overload rate.
- **Publisher:** confirm ACKs/NACKs, returns, channel/connection failures, and event IDs for end-to-end tracing.

**Correlation IDs, message IDs, routing keys, and vhosts** help stitch events together, but require a consistent contract so tracing never relies on log arrival order.

## 9. Common Design Mistakes

| Mistake | Why It Causes Problems | Fix |
| --- | --- | --- |
| Continuous polling via unthrottled `while(true)` | Wastes polling traffic and resources | Use explicit schedules/cadences; use listeners for high load |
| Polling for work requiring post-DB-commit ACK without checking semantics | May fail to recover after post-receive failures | Use a listener, transactions/idempotency, or explicit job state tracking |
| Letting polling and a listener read the same queue expecting both to see messages | They compete for deliveries | Use separate queues if both groups must receive |
| Setting prefetch/concurrency too high | Inflates unacked counts and RAM/DB pressure | Tune to processing duration and downstream capacity |
| Treating listener return values like HTTP responses for one-way publishers | One-way publishes lack reply-to/correlation | Use request–reply or separate outcome events |
| Using request–reply for tasks taking several minutes | Ties up callers, spikes timeouts and resource usage | Return a job ID/202, process asynchronously, track state |
| Treating RPC timeout as "request never ran" | Responder may have committed while reply was lost | Use idempotency keys, UNKNOWN status, and reconciliation |
| Treating publisher confirm ACK as responder completion | Confirm is a broker signal, not a business reply | Separate publish state from business state |
| Missing DLX/retry policies on listener errors | Risks infinite requeue loops or dropped messages | Configure error classification, retry/backoff/DLX |
| Using a fixed reply queue across multiple requesters without per-requester correlation/consumers | Replies can be stolen by another requester | Use Direct Reply-To or per-requester fixed reply queues with clean mapping |
| Not separating metrics across the three models | Hard to tell if bottleneck is publisher, broker, consumer, or reply | Monitor per flow and per queue |

## 10. Selection Checklist

- [ ] Must the caller **receive a result** before proceeding? If yes, explicitly define wait limits and UNKNOWN outcomes.
- [ ] Can the work run on a schedule with low volume? Consider polling if receive/ACK semantics suffice.
- [ ] Must the work process events continuously? Prefer `@RabbitListener` with a managed container.
- [ ] If using RPC, are responses truly **fast and bounded**? Can Direct Reply-To tolerate lost replies if a requester disconnects?
- [ ] Assign queues/exchanges/bindings per consumer group; never share one queue across subscribers needing independent copies.
- [ ] Size latency, throughput, prefetch, concurrency, connections/channels, and downstream capacity.
- [ ] Distinguish `receiveTimeout` from `replyTimeout` and publisher confirm or network timeouts.
- [ ] Define explicit ACK/NACK, bounded retry, and DLX/DLQ policies for listeners and responders.
- [ ] For polling, verify when messages are acknowledged before placing side effects after receive.
- [ ] Enforce event IDs/request IDs and idempotency whenever publishes/retries/redeliveries can cause duplicates.
- [ ] Add metrics/logs/tracing across publish, queue, handler, timeout, and reply; reconcile business outcomes where needed.
- [ ] Test empty queues, parse errors, consumer crashes, lost/late replies, and broker reconnects before production.

**Key Takeaway:** **Polling** is an active, paced choice suited to low-volume or scheduled tasks; **listeners** are the natural choice for continuous event processing with container-managed ACK/retries and concurrency; **request–reply** targets cases requiring a result within a bounded deadline, while accepting reply timeouts and uncertain outcomes. Regardless of model, Spring AMQP still requires accurate RabbitMQ topology, publisher confirms/returns, consumer ACKs, retries/DLX, idempotency, and observability for reliable asynchronous processing.

### Official References

- [Spring AMQP — Polling Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/polling-consumer.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [Spring AMQP — Reply Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html)
- [Spring AMQP — Listener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
