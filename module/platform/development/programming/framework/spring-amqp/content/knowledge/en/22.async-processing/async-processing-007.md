# Kotlin suspend Listeners When Using Kotlin

> **Chapter:** Asynchronous Processing  
> **Module:** SPRING_AMQP — integrating RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; controlling delivery, retries, dead-lettering, transactions, and observability.  
> **Scope:** Applications using Kotlin and Spring AMQP **AMQP 0.9.1** with RabbitMQ. This lesson focuses on the `suspend @RabbitListener` lifecycle; do not confuse it with asynchronous message publishing from producers.

## 1. What Will You Be Able to Do After This Lesson?

1. Determine when to declare `suspend fun` for `@RabbitListener` and check required versions and dependencies.
2. Explain broker delivery, coroutine suspension/resumption, `MANUAL` acknowledgement, and when Spring AMQP sends ack/nack.
3. Configure exchanges, queues, dead-lettering, and an illustrative Kotlin listener handling asynchronous I/O.
4. Classify errors to avoid requeue loops, preserve idempotency, and control prefetch/concurrency.
5. Identify common pitfalls when combining coroutines with `RabbitTemplate`, blocking libraries, `@Transactional`, timeouts, and shutdown.
6. Test success, failure, redelivery, DLQ, duplicate, and long-running scenarios.

### Real-World Scenario

A Kotlin service receives `ReserveStock` when a user places an order. To complete, the consumer must check inventory via an internal API and update data. When using coroutine-style asynchronous I/O calls, a listener like:

```kotlin
@RabbitListener(queues = ["stock.reserve.q"], ackMode = "MANUAL")
suspend fun onReserve(message: Message) {
    val request = decodeAndValidate(message)
    reservationService.reserve(request)  // suspends while waiting for I/O
} // completes normally -> adapter handles ack
```

can wait on I/O without holding a thread blocked for the entire wait time. However, **suspension does not replace RabbitMQ acknowledgement, retries, or duplicate protection**. Those mechanisms still must be designed.

## 2. Distinguishing "Asynchronous Messages" and "Suspend Listeners"

RabbitMQ inherently distributes messages asynchronously across services. Spring AMQP, meanwhile, has two processing styles at the application layer:

| Aspect | Regular `fun onMessage(...)` | `suspend fun onMessage(...)` |
|---|---|---|
| Definition | Synchronous Kotlin function | Kotlin function that can suspend and resume |
| Waiting on I/O | Blocking calls normally hold the thread | **Truly suspending** calls can yield the thread |
| When delivery finishes | Container handles per configured `AUTO`/`MANUAL` | For async listeners, Spring AMQP handles the coroutine result and acks/nacks on completion |
| Exceptions | Thrown directly from handler invocation | May occur after a `suspend` point and propagate through the async result |
| Message ordering | Depends on queue, consumers, prefetch, and processing | Still depends on those factors; `suspend` does not guarantee FIFO |
| Context propagation | Thread-local may fit synchronous flows | Coroutines can resume on a different thread; context must be managed explicitly |

`suspend` is a capability of a **Kotlin function**. It does not magically make JDBC calls, `RabbitTemplate.convertAndSend()`, or `Thread.sleep()` non-blocking. Only genuinely suspending/non-blocking APIs (or properly offloaded blocking segments) yield thread-saving benefits.

### 2.1. Lifecycle of a Delivery

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Listener container
    participant K as Kotlin coroutine
    participant S as Service / I-O
    R->>C: Deliver message
    C->>K: Invoke suspend @RabbitListener
    K->>S: Call suspend function
    Note over K,S: Coroutine can suspend without holding a thread waiting on I/O
    S-->>K: Complete or fail
    alt Coroutine completes successfully
        K-->>C: Completion success
        C->>R: basicAck
    else Coroutine completes with exception
        K-->>C: Completion failure
        C->>R: basicReject/basicNack (per policy)
    end
```

This is a flow **managed by Spring AMQP's adapter/container** for async listeners. You do not need to manually call `channel.basicAck()` inside a `suspend @RabbitListener` under this model. If you both ack manually and let the framework ack when the coroutine completes, you risk **duplicate acking on the delivery tag** and closing the channel.

**Two milestones must be kept separate:** Spring AMQP completes the consumer handler and sends ack to the broker; whether the broker receives the ack is still subject to connection health. If a DB update committed and the connection dropped before ack, RabbitMQ may redeliver the same message. Therefore, idempotency is always required.

## 3. Checking Versions and Dependencies Before Writing `suspend`

Per Spring AMQP documentation, Kotlin `suspend` support on `@RabbitListener`/`@RabbitHandler` starts in **Spring AMQP 3.0.5** on the 3.x branch; the 2.4.x maintenance branch backported it starting in **2.4.16**. On newer branches, check the corresponding documentation and ensure all required dependencies are present.

| Component | Requirement / purpose |
|---|---|
| Kotlin compiler and coroutine library | To declare/run `suspend` functions, `delay`, `coroutineScope`, etc. |
| Spring AMQP supporting suspend listeners | For example, Spring AMQP 3.0.5+ on 3.0, or 2.4.16+ on 2.4. |
| `org.jetbrains.kotlinx:kotlinx-coroutines-reactor` | **Required on the classpath** for Spring AMQP's Kotlin suspend listener invocation mechanism. |
| `spring-rabbit` and `@RabbitListener` container | RabbitMQ integration over AMQP 0.9.1. |
| Message converter | Choose how to handle String, raw `Message`, or JSON-to-DTO conversion; not every converter handles Kotlin types by default. |

Example dependencies for **Spring Boot 3.x** with Gradle Kotlin DSL; exact versions are managed by your project's Spring Boot BOM/plugin:

```kotlin
// build.gradle.kts — dependencies excerpt
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.jetbrains.kotlin:kotlin-reflect")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-reactor")

    // The example below decodes JSON manually with Jackson.
    implementation("com.fasterxml.jackson.module:jackson-module-kotlin")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.amqp:spring-rabbit-test")
}
```

If using **Spring Boot 4.x**, note that the starters were split: RabbitMQ AMQP 0.9.1 integration uses `spring-boot-starter-rabbitmq` per Boot 4.x documentation; `spring-boot-starter-amqp` there serves generic AMQP 1.0. Do not mix dependencies and APIs of the two protocols. The code examples in this lesson follow Spring AMQP/RabbitMQ 0.9.1 APIs.

**Signs of missing dependencies:** The application may fail to initialize the listener or report that it cannot invoke the Kotlin suspend function form properly. When investigating, inspect the dependency tree and the exact `spring-rabbit` version at runtime; adding only `kotlinx-coroutines-core` does not satisfy the `kotlinx-coroutines-reactor` requirement.

## 4. End-to-End Example: Queue Receiving Stock Reservation Requests

We build the flow:

```mermaid
flowchart LR
    P[Producer: RabbitTemplate] -->|routing key: reserve| X[stock.work.x]
    X --> Q[stock.reserve.q]
    Q --> L[Kotlin suspend @RabbitListener]
    L -->|success, ack| A[Done]
    L -->|failure, requeue=false| DX[stock.dead.x]
    DX --> D[stock.reserve.dlq]
```

### 4.1. Declaring Exchange, Queue, and Binding

```kotlin
import org.springframework.amqp.core.BindingBuilder
import org.springframework.amqp.core.Declarables
import org.springframework.amqp.core.DirectExchange
import org.springframework.amqp.core.QueueBuilder
import org.springframework.context.annotation.Bean
import org.springframework.context.annotation.Configuration

object StockAmqp {
    const val WORK_EXCHANGE = "stock.work.x"
    const val WORK_QUEUE = "stock.reserve.q"
    const val WORK_KEY = "reserve"
    const val DEAD_EXCHANGE = "stock.dead.x"
    const val DEAD_QUEUE = "stock.reserve.dlq"
    const val DEAD_KEY = "failed"
}

@Configuration
class StockRabbitConfiguration {
    @Bean
    fun stockTopology(): Declarables {
        val workX = DirectExchange(StockAmqp.WORK_EXCHANGE, true, false)
        val deadX = DirectExchange(StockAmqp.DEAD_EXCHANGE, true, false)
        val workQ = QueueBuilder.durable(StockAmqp.WORK_QUEUE)
            .deadLetterExchange(StockAmqp.DEAD_EXCHANGE)
            .deadLetterRoutingKey(StockAmqp.DEAD_KEY)
            .build()
        val deadQ = QueueBuilder.durable(StockAmqp.DEAD_QUEUE).build()

        return Declarables(
            workX,
            deadX,
            workQ,
            deadQ,
            BindingBuilder.bind(workQ).to(workX).with(StockAmqp.WORK_KEY),
            BindingBuilder.bind(deadQ).to(deadX).with(StockAmqp.DEAD_KEY)
        )
    }
}
```

Here, when RabbitMQ receives a reject/nack with `requeue=false` from the source queue, the broker can send the message to the DLX and route it to the DLQ via the binding. To guarantee the right path, verify **queue arguments, exchange, and binding** alike. In practice, RabbitMQ policies can manage DLX instead of hardcoding queue arguments; policies are easier to adjust in operations.

### 4.2. Configuring the Listener and Basic Retry Policy

```yaml
# application.yml — Spring Boot 3.x, simple container
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      simple:
        concurrency: 2
        prefetch: 8
        default-requeue-rejected: false
```

- `concurrency: 2`: two concurrent consumers on the simple container in the example.
- `prefetch: 8`: limits how many unacked deliveries each consumer is granted under RabbitMQ's prefetch rules. This helps bound tasks awaiting I/O; tune according to workload.
- `default-requeue-rejected: false`: when the handler fails and no exception forces requeue, the container rejects the message without immediate requeue. The configured DLQ receives failed messages instead of a hot loop.
- `ackMode = "MANUAL"` is placed directly on the annotation below to highlight the **async return type** rule. On supported versions, Spring AMQP also detects the async handler and switches acknowledgement mode accordingly; declaring it explicitly helps readers see the requirement.

This is a minimal policy for the lesson: no direct retries. In production, apply bounded retries with backoff, then route to a DLQ or quarantine. If the system uses `DirectRabbitListenerContainerFactory` or a custom factory bean, place configuration properties on the corresponding factory.

### 4.3. Message and Suspending Kotlin Service

Illustrative payload:

```json
{
  "eventId": "evt-reserve-1001",
  "orderId": "order-1001",
  "sku": "SKU-42",
  "quantity": 2
}
```

```kotlin
// ReserveStock.kt
data class ReserveStock(
    val eventId: String,
    val orderId: String,
    val sku: String,
    val quantity: Int
)
```

```kotlin
// ReservationService.kt — simulates async I/O only to test the listener
import kotlinx.coroutines.delay
import org.springframework.stereotype.Service

@Service
class ReservationService {
    suspend fun reserve(event: ReserveStock) {
        delay(150) // Simulates waiting on I/O without blocking a thread.
        println("DEMO reserved sku=${event.sku} order=${event.orderId}")
    }
}
```

**Important:** `delay(150)` is only for observing coroutines; the demo snippet **does not actually reserve inventory** and has no transaction/idempotency yet. When replacing it with a real API or DB, consider the message processed successfully only after the required business state change is confirmed.

### 4.4. Kotlin Listener Using Raw `Message` and Manual JSON Decoding

```kotlin
// ReserveStockListener.kt
import com.fasterxml.jackson.core.JsonProcessingException
import com.fasterxml.jackson.databind.ObjectMapper
import org.springframework.amqp.core.Message
import org.springframework.amqp.rabbit.annotation.RabbitListener
import org.springframework.amqp.rabbit.support.AmqpRejectAndDontRequeueException
import org.springframework.stereotype.Component

@Component
class ReserveStockListener(
    private val mapper: ObjectMapper,
    private val reservationService: ReservationService
) {
    @RabbitListener(
        queues = [StockAmqp.WORK_QUEUE],
        ackMode = "MANUAL"
    )
    suspend fun onReserve(raw: Message) {
        val event = try {
            mapper.readValue(raw.body, ReserveStock::class.java)
        } catch (ex: JsonProcessingException) {
            throw AmqpRejectAndDontRequeueException(
                "Invalid ReserveStock JSON", ex
            )
        }

        if (event.eventId.isBlank() || event.orderId.isBlank() ||
            event.sku.isBlank() || event.quantity <= 0) {
            throw AmqpRejectAndDontRequeueException(
                "Invalid ReserveStock business fields"
            )
        }

        // Wait for service completion; let exceptions propagate to the container.
        reservationService.reserve(event)
    }
}
```

Explanation:

1. `raw: Message` is the **Spring AMQP** message (`org.springframework.amqp.core.Message`); the code does not depend on which JSON converter the container configures.
2. `mapper.readValue(...)` runs synchronously and suits small JSON payloads; if payloads are large or require long blocking operations, account for processing resources.
3. Validation errors throw `AmqpRejectAndDontRequeueException` so malformed messages are not requeued. With the declared DLX, RabbitMQ can move them to the DLQ.
4. `reservationService.reserve(event)` is a `suspend` function; when it completes normally, the adapter performs ack. If it throws an exception, the adapter/container completes exceptionally and handles nack/reject per policy.
5. There is no `Channel.basicAck()`, `Channel.basicNack()`, or `runBlocking {}` inside the listener. If choosing to manage ack manually via the RabbitMQ channel, design a dedicated mechanism and avoid having both the framework and application ack the same delivery.

**Note on JSON converters:** If you change the parameter from `Message` to `ReserveStock`, configure a suitable `MessageConverter` (such as a Jackson JSON converter) and ensure the producer sets content type/type metadata properly. Adding `suspend` does not fix payload conversion errors.

### 4.5. Producer: Sending Messages with `RabbitTemplate`

```kotlin
// ReserveStockProducer.kt
import com.fasterxml.jackson.databind.ObjectMapper
import org.springframework.amqp.rabbit.core.RabbitTemplate
import org.springframework.stereotype.Component

@Component
class ReserveStockProducer(
    private val rabbitTemplate: RabbitTemplate,
    private val mapper: ObjectMapper
) {
    fun publish(event: ReserveStock) {
        val json = mapper.writeValueAsString(event)
        rabbitTemplate.convertAndSend(
            StockAmqp.WORK_EXCHANGE,
            StockAmqp.WORK_KEY,
            json
        )
    }
}
```

`convertAndSend` here is a **synchronous** `RabbitTemplate` API, even though RabbitMQ delivers the message to the consumer at a later time. Calling it from a `suspend fun` does not make publishing non-blocking either. In production, producers need publisher confirms/returns, message durability evaluation, and an outbox design if consistency with DB transactions is required.

### 4.6. Running and Observing

To run the example, you need RabbitMQ running on `localhost:5672`, a Spring Boot application configured with Kotlin/Jackson, an `ObjectMapper` bean, and the topology created as above. Once the app starts, use the producer to send a valid `ReserveStock`.

1. Check the Management UI to verify exchange `stock.work.x` is bound to `stock.reserve.q` with routing key `reserve`.
2. Send a valid payload and watch for the `DEMO reserved...` line. The message will not stay unacked long after the coroutine completes and Spring AMQP sends ack.
3. Send malformed JSON or `quantity=-1`; watch `stock.reserve.dlq` grow if DLX/binding are working.
4. Replace `delay(150)` with `delay(5_000)` in a test environment and inspect the unacked metric while the coroutine has not finished.
5. When the RabbitMQ connection is interrupted mid-processing, redelivery may occur; avoid judging purely by log print counts.

## 5. Who Sends the Ack When a Listener Is `suspend fun`?

Spring AMQP treats a Kotlin suspend listener as an async handler: execution outcome is tied to coroutine completion time. The official *Asynchronous @RabbitListener Return Types* documentation requires `AcknowledgeMode.MANUAL` mechanics for async handlers so the container does not ack before work finishes.

**Common misunderstanding:** `MANUAL` in the context of an **async annotated listener** is the container's acknowledgement mode. The framework manages ack/nack based on the async result; you do not call RabbitMQ's `Channel.basicAck()` yourself at the end of `suspend fun`. With synchronous manual listeners not going through the async completion adapter, `MANUAL` normally means the application must ack itself.

| Listener outcome | How container handles received completion | What else to check |
|---|---|---|
| Completes normally | Ack delivery | Were required business side effects committed before completion? |
| Throws `AmqpRejectAndDontRequeueException` | Reject/nack without requeue | Does the queue have proper DLX/binding? |
| Throws regular exception, `defaultRequeueRejected=false` | Reject/nack without requeue | Routes to DLQ; are retries with backoff needed beforehand? |
| Throws regular exception, `defaultRequeueRejected=true` (default) | May requeue | Risk of poison messages redelivered repeatedly. |
| Throws `ImmediateRequeueException` | Forces requeue, even if default is false | Use only when requeue is truly desired; guard against hot loops. |
| Cancelled, app stopped, or channel lost before ack | May redeliver once broker sees delivery unacked | Consumer must be idempotent; never assume processing count equals one. |

**Do not swallow exceptions to "log and ignore"**:

```kotlin
// WRONG if the goal is DLQ or retry when business logic fails:
@RabbitListener(queues = ["stock.reserve.q"], ackMode = "MANUAL")
suspend fun wrongListener(raw: Message) {
    try {
        callExternalService(raw)
    } catch (ex: Exception) {
        logger.error("Failed", ex)
        // Returns normally -> framework may ack the failed message!
    }
}
```

`callExternalService` and `logger` above are purely for illustrating the coding mistake. If you want errors handled by the container, **rethrow the exception**, or translate it into a meaningful business exception. In particular, never catch `CancellationException` and silently return normally; cancellation is the coroutine stop signal and must propagate.

### 5.1. Why Not Call `basicAck` Yourself After a `suspend` Point?

RabbitMQ's `Channel` and delivery tag are bound to the connection/channel that received the message. A coroutine can resume on a different thread; manual channel operations at the wrong time or concurrently with the adapter callback easily cause races, duplicate acks, and protocol errors. The safe path for this lesson is letting Spring AMQP control acknowledgement on completion. If manual acking is genuinely required, select a dedicated handler/callback design, verify version and container type, and never mix the two management styles.

## 6. Using Coroutines Properly in Services

### 6.1. `delay` vs. `Thread.sleep`

```kotlin
import kotlinx.coroutines.delay

suspend fun nonBlockingWait() {
    delay(1_000)        // suspends, can yield the thread to other tasks
}

suspend fun blockingWait() {
    Thread.sleep(1_000) // blocks the thread for one second, despite the suspend keyword
}
```

Having `suspend` on the declaration is not enough. Effectiveness depends on the implementation of underlying calls. For instance, `WebClient` with coroutine extensions can wait on HTTP asynchronously; `RestTemplate` and traditional JDBC/JPA are typically blocking.

### 6.2. Use Coroutine-Capable Clients Whenever Possible

If your project uses Spring WebFlux and coroutine extensions, a service can call APIs like this:

```kotlin
import org.springframework.stereotype.Service
import org.springframework.web.reactive.function.client.WebClient
import org.springframework.web.reactive.function.client.awaitBody

data class StockResponse(val available: Boolean)

@Service
class StockGateway(private val webClient: WebClient) {
    suspend fun isAvailable(sku: String): Boolean {
        val response: StockResponse = webClient.get()
            .uri("/stock/{sku}", sku)
            .retrieve()
            .awaitBody()
        return response.available
    }
}
```

This example needs `spring-boot-starter-webflux` (or compatible Spring WebFlux) and a configured `WebClient` bean with a base URL; `awaitBody` uses coroutine interop. In production, configure timeouts, handle HTTP statuses, and cap concurrent requests; **return `available=true` only after API confirmation**. Do not treat this example as an atomic reservation guarantee.

### 6.3. When You Must Use Blocking Libraries

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun readLegacyRepository(orderId: String): OrderEntity =
    withContext(Dispatchers.IO) {
        legacyJpaRepository.findById(orderId)
            .orElseThrow { IllegalArgumentException("Unknown order") }
    }
```

`OrderEntity` and `legacyJpaRepository` are assumed types from a JPA-based system. `Dispatchers.IO` moves the blocking segment off the coroutine thread, yet **does not turn JDBC into non-blocking I/O**. You still need connection pool limits, concurrency bounds, and timeouts. Use a dedicated/bounded thread pool if the system runs many long blocking tasks.

Do not assume JDBC/JPA `ThreadLocal` transactions automatically travel across dispatcher switches. For imperative transactions, keep DB operations requiring atomicity inside an appropriate **synchronous** transactional service method; for reactive transactions, use the corresponding reactive transaction manager/context. Do not annotate an arbitrary `suspend fun` with `@Transactional` assuming all HTTP calls + JDBC operations form one distributed transaction.

### 6.4. Structured Concurrency: Ack Only After Child Tasks Complete

```kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope

suspend fun validateBeforeReservation(
    event: ReserveStock,
    customerGateway: CustomerGateway,
    stockGateway: StockGateway
): Boolean = coroutineScope {
    val customerActive = async {
        customerGateway.isActive(event.orderId)
    }
    val stockAvailable = async {
        stockGateway.isAvailable(event.sku)
    }

    customerActive.await() && stockAvailable.await()
}
```

`CustomerGateway` is an assumed interface with `suspend fun isActive(...): Boolean`. `coroutineScope` waits for child coroutines to finish; unhandled exceptions propagate to the listener and lead to appropriate ack/nack. Run only **independent** tasks in parallel; if business order matters, keep calls sequential.

**Avoid detached coroutines**:

```kotlin
// WRONG: listener returns before business processing finishes.
@RabbitListener(queues = ["stock.reserve.q"], ackMode = "MANUAL")
suspend fun detachedListener(raw: Message) {
    GlobalScope.launch {
        performReservation(raw) // may fail after message is already acked
    }
}
```

`GlobalScope.launch` here intentionally illustrates an anti-pattern, not a recommendation. A detached coroutine is not awaited by the listener, so completion does not reflect processing outcome. If independent long-running work is needed, use a **durable job**: record the task transactionally, ack the message after saving the request succeeds, and let a separate worker process it with status tracking, retries, and idempotency.

## 7. Retries, Dead-Lettering, and Timeouts with Suspend Listeners

### 7.1. Avoid Hot Requeues When Downstream Fails

Suppose the inventory API returns `503 Service Unavailable` for 10 minutes. If the listener throws an exception and the container defaults to `defaultRequeueRejected=true`, the message can be redelivered immediately, saturating consumers and firing thousands of failing requests. There are three directions:

| Error type | Suggested handling | Example |
|---|---|---|
| Invalid payload, missing required data | `AmqpRejectAndDontRequeueException` to move to DLQ/quarantine | `quantity <= 0` |
| Transient error | Bounded retries + backoff; DLQ after threshold | HTTP 503, connection timeout |
| Business error no longer valid | Do not auto-replay | Order already cancelled |

You can design a retry queue using TTL + DLX for delay, with a counter/budget, returning to the work exchange. Each attempt needs a limit, audit trail, and stop policy. Never create an infinite `work → retry → work` loop.

**AOP/retry note:** Synchronous retry interceptors or annotations may observe only the call returning the async result rather than waiting for the coroutine to finish; verify that your chosen retry mechanism **supports async/suspend completion**. Do not assume synchronous `@Retryable` covers exceptions thrown after `suspend`. An easily observable alternative is message/broker-level retry with explicit state.

### 7.2. Task Timeouts

```kotlin
import kotlinx.coroutines.withTimeout

suspend fun reserveWithDeadline(
    service: ReservationService,
    event: ReserveStock
) {
    withTimeout(3_000) {
        service.reserve(event)
    }
}
```

`withTimeout` cancels the coroutine via cooperative cancellation if it exceeds 3 seconds; it does not guarantee interrupting blocking calls that do not support cancellation. Timeout is a **failure signal**, not proof that external side effects did not occur. You need idempotency keys and post-timeout reconciliation.

Also distinguish application deadlines from RabbitMQ **delivery acknowledgment timeouts**: if a handler holds a message unacked for too long, the broker can close the channel and messages can be redelivered. For tasks genuinely taking minutes or hours, consider persisting a durable job and acking, instead of holding a delivery unacked for the job's entire lifetime.

### 7.3. Spring AMQP Error Handlers and Suspend Exceptions

On supported versions, `RabbitListenerErrorHandler` can be configured to receive errors after an async/suspend handler fails. Distinguish it from the container error handler, and understand exception-processing order when deciding requeue. Never write an error handler that always returns a normal success value when the requirement is to move failed messages to a DLQ; that can turn failures into successful completions.

## 8. Idempotency, Ordering, and Transactions

### 8.1. Why Suspend Does Not Solve Duplicate Messages

This sequence can happen:

1. Consumer calls an API and records the stock reservation successfully.
2. Coroutine finishes, Spring AMQP prepares to send `basicAck`.
3. Connection to RabbitMQ drops before the broker receives the ack.
4. RabbitMQ redelivers the same message after detecting the unacked delivery.

If the consumer deducts inventory a second time, state becomes corrupted. The solution is attaching a stable `eventId`, processing idempotently, and recording state within the same transaction whenever possible.

```sql
-- PostgreSQL reference model, must run in the same business transaction.
CREATE TABLE consumed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Inside the transaction, try recording eventId before updating inventory:
INSERT INTO consumed_events(event_id)
VALUES (:eventId)
ON CONFLICT DO NOTHING;

-- If insert affects 1 row: update inventory in the same transaction.
-- If insert affects 0 rows: event already processed, skip side effect.
-- Ack RabbitMQ only after the transaction commits successfully.
```

This pattern applies when the marker and business data mutations live in the **same database**. If calling external systems, use idempotency keys on the receiving API, outbox/inbox tables, or reconciliation workflows; a DB transaction cannot make HTTP side effects atomic.

### 8.2. Message Ordering Is Not Automatically Preserved

With `concurrency: 2` and `prefetch: 8`, messages for the same order can overlap and finish in a different order than they entered the queue. Coroutine suspension can widen processing-time differences further.

If business logic requires sequential processing, consider one consumer/low prefetch, routing by aggregate key to appropriate queues/partitions, or optimistic locking/version checks in the DB. Merely setting `concurrency: 1` does not guarantee strict ordering across all redeliveries, retries, and multiple producers.

### 8.3. Transactions and Ack Boundaries

A `suspend` call can switch threads, whereas JDBC/JPA transaction managers typically rely on thread-bound context. Check transaction documentation for your exact stack before combining `@Transactional` with suspending services; avoid holding a JDBC transaction open while a coroutine waits long on a remote API.

Common design:

- In a short DB transaction, verify idempotency and update state; commit.
- Consider the handler successful only after required transactions have completed.
- When publishing new messages on DB changes, consider a **transactional outbox** to avoid the "DB commit succeeded but publish failed" window.
- With external APIs, use idempotency/compensation and state tracking; never assume one transaction spans RabbitMQ + HTTP + database.

## 9. Resource Tuning and Observability

### 9.1. Prefetch and Concurrency Still Matter

For a listener waiting 300 ms on HTTP, adding consumers can boost throughput, yet concurrent downstream requests also rise. `suspend` reduces wasted threads waiting on I/O; **it does not make CPU, memory, or connection pools infinite**.

| Control knob | What happens when increased | Risks to monitor |
|---|---|---|
| `concurrency` | More consumers process concurrently | More connections, parallel execution, out-of-order completion |
| `prefetch` | Broker delivers more unacked messages | More work buffered in memory, unacked count rises |
| Concurrent HTTP requests | Increases downstream utilization | HTTP 429/503, timeouts, queueing |
| Dispatcher/connection pool | Allows more blocking tasks | Higher DB pressure, thread/connection exhaustion |
| Timeout and retry budget | Affects duration of each delivery | Retry storms or holding unacked too long |

Do not optimize solely for throughput. Monitor p95/p99 latency, unacked counts, nack/DLQ rates, retry rates, and queue dwell time.

### 9.2. Logging and Tracing

Include `eventId`, `correlationId`, and `orderId` in structured logs (masking sensitive fields). With coroutines, do not rely solely on `ThreadLocal MDC` without proper context propagation; when needed, use `MDCContext` from `kotlinx-coroutines-slf4j` or observability integrations supporting propagation.

Dashboard signals to include:

- Queue depth: `messages_ready` and `messages_unacknowledged`.
- Consumer ack/nack, redelivery, dead-letter, and retry rates.
- Handler execution time (including suspend time), exception rate, timeouts, and cancellations.
- Duplicates blocked by idempotency.
- Downstream API load and connection pool utilization.

Connect Spring observability (Micrometer/Observation if configured) with RabbitMQ Management/Prometheus; exact metric names vary by version, so do not assume all metrics above already exist. Avoid using `eventId` as a metric label due to extreme cardinality.

### 9.3. Shutdown and Redelivery Possibility

During new deployments, in-flight coroutines may be cancelled, listener containers stopped, or channels closed. The broker will redeliver unacked messages. Pick appropriate shutdown timeouts, avoid accepting too much extra work near the end of process lifetime, and rely on idempotency on restart. Never use a "processing started" flag in place of committed transaction state.

## 10. Common Implementation Pitfalls

| Symptom | Likely cause | How to check/fix |
|---|---|---|
| `suspend @RabbitListener` not invoked properly | Older Spring AMQP or missing `kotlinx-coroutines-reactor` | Check runtime version and dependency tree |
| Message acked before API completes | Detached `GlobalScope.launch`/`CompletableFuture`, or catching exception and returning | Keep work in structured coroutines and await completion |
| Delivery tag errors / closed channel | Both calling `basicAck` manually and letting adapter ack | Pick one consistent acknowledgement mechanism |
| Uncontrolled DLQ growth | JSON errors, consumer bugs, or dependency timeouts | Classify reasons, inspect logs and retry policies |
| Hot requeue loop | Default `defaultRequeueRejected=true` and missing backoff | Cap retries, add delay queue/DLQ, avoid immediate requeue |
| CPU/threads still high | Blocking JDBC/HTTP or `Thread.sleep` inside `suspend` | Use suspending clients or bounded offloading |
| Duplicate processing | Lost ack after commit, restarts, replays | Deduplicate by business `eventId`, transactions/outbox |
| Lost log/transaction context | Coroutine resumed on another thread | Propagate context properly, keep transaction boundaries clear |
| Throughput drops despite coroutines | Imbalanced prefetch/consumers, overloaded downstream | Measure throughput, unacked, timeouts, and cap concurrency |
| Errors only surface after suspend point | Retry/error handler not tracking async completion | Verify async/suspend support in version and config |

## 11. Practice and Self-Assessment

### Lab 1 — Verify Timely Ack

Create the listener from section 4, change `delay(150)` to `delay(4_000)`, and publish one message. Observe `messages_unacknowledged` while the coroutine has not finished. Once the delay ends, verify the message is acked and does not appear in the DLQ. Test with an invalid payload and verify it lands in the DLQ via `AmqpRejectAndDontRequeueException` and the proper binding.

**Expectation:** No ack before listener logic finishes; errors are not masked by a `catch` returning normally.

### Lab 2 — Evaluate Timeout Errors

Replace the service with a suspending client calling a simulated `503` API. Test with `default-requeue-rejected=false` and compare against enabling `true` in a test environment. Observe redelivery rate, unacked count, DLQ, and API load. Propose a retry policy with max attempts, backoff, stop threshold, and DLQ rules.

**Expectation:** Explain why `ImmediateRequeueException` or default requeue easily creates loops; never design infinite retries.

### Lab 3 — Verify Idempotency

Have the consumer record `eventId` in the database within the same transaction as inventory processing. Publish two messages with the same `eventId`; RabbitMQ `messageId` values may differ. Verify the business side effect happens exactly once. Simulate losing the RabbitMQ connection right before ack and observe redelivery.

**Expectation:** Delivery count may exceed one, yet the business side effect executes only once.

### Suggested Test Suite

| Scenario | Required observation |
|---|---|
| Valid JSON, service completes | Handler finishes, delivery acked |
| Invalid JSON / negative quantity | Message moves to DLQ, no requeue loop |
| Service throws exception after `delay` | Failed completion still caught by container and nacked/rejected |
| Service cancelled | Cancellation not swallowed or acked as success |
| Repeated publish of same `eventId` | Idempotency blocks duplicate side effects |
| API slower than deadline | Timeout, consistent failure policy, do not assume side effects didn't happen |
| Consumer restarts before ack | Message can redeliver; business state remains consistent |
| Changing prefetch/concurrency | Measure unacked, latency, throughput, and downstream health |

### Self-Check Questions

1. Why can't you say "because the function has `suspend`, all I/O inside is non-blocking"?
2. When declaring `ackMode = "MANUAL"` on a suspend listener, who sends `basicAck` after the coroutine completes?
3. If an exception is caught and only logged, what happens to the message?
4. When the service has committed to the DB but RabbitMQ has not received the ack, what mechanism does the system need?
5. Does `RabbitTemplate.convertAndSend()` automatically become non-blocking if called from a `suspend fun`?
6. Why shouldn't you use `GlobalScope.launch` inside a listener to speed things up without waiting?
7. If consumers handle hundreds of messages concurrently while an external API allows only 20 connections, which limits need adjustment?

## 12. Key Takeaways and References

`suspend @RabbitListener` is a useful option when a project **already uses Kotlin** and has coroutine-capable I/O calls. Spring AMQP manages acknowledgement based on asynchronous completion; implementers must pay attention to dependencies, `MANUAL` ack, exception propagation, prefetch, and retry/DLQ policies. Coroutine completion only reflects handler execution outcome; building a reliable system also requires idempotency, transaction control, and business state tracking.

Official documentation:

- Spring AMQP — *Asynchronous @RabbitListener Return Types*: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html
- Spring AMQP — *Annotation-driven Listener Endpoints*: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html
- Spring AMQP — *Message Listener Container Configuration*: https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html
- Spring Boot — *AMQP* (see the RabbitMQ AMQP 0.9.1 section for your Boot version): https://docs.spring.io/spring-boot/reference/messaging/amqp.html
- Kotlin — *Coroutines guide*: https://kotlinlang.org/docs/coroutines-guide.html
- RabbitMQ — *Consumer Acknowledgements and Publisher Confirms*: https://www.rabbitmq.com/docs/confirms
