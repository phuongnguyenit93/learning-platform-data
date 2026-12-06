# RPC timeouts, late replies, and duplicate request processing

## Learning objectives

RabbitMQ supports asynchronous messaging through exchanges, queues, and bindings, yet some systems also use the **RPC (Remote Procedure Call) over message broker** pattern: a client sends a request to a queue, waits for a reply message, and exposes the result like a remote function call. This pattern is useful when request–response semantics are needed over RabbitMQ infrastructure, though it does not turn RabbitMQ into HTTP or create **exactly-once** guarantees.

Within the **RPC and integration patterns** chapter, this lesson addresses three closely linked issues:

1. **RPC timeouts:** the client receives no reply before its deadline, yet cannot be certain whether the server processed the request.
2. **Late replies:** the server sends a reply after the client stopped waiting; the reply may be dropped or routed to an error flow depending on the reply destination type.
3. **Duplicate request processing:** the client retries after a timeout or RabbitMQ redelivers the request, creating the risk of executing a business action multiple times.

After this lesson, you will be able to configure `RabbitTemplate.replyTimeout`, distinguish `replyTo`/`correlationId`/`requestId`, use Direct Reply-To, handle late replies, and build an **idempotent** RPC server with Spring AMQP.

> Examples use **RabbitMQ AMQP 0-9-1** with Spring Boot, `RabbitTemplate`, and `@RabbitListener`. On Spring Boot 3.x and 4.0–4.1, the right starter is `spring-boot-starter-amqp`; starting from Spring Boot 4.2, use `spring-boot-starter-rabbitmq` to continue using RabbitMQ AMQP 0-9-1.

## 1. How does RPC over RabbitMQ actually happen?

Suppose Checkout Service wants to ask Inventory Service to reserve stock. Checkout sends a `ReserveInventory` request, waits for `Reserved` or `Rejected`, and then continues the order workflow.

```mermaid
sequenceDiagram
    autonumber
    participant C as Checkout RPC Client
    participant X as RabbitMQ Exchange
    participant Q as inventory.reserve.rpc.q
    participant S as Inventory RPC Server
    participant R as Reply destination
    C->>X: Request: requestId, replyTo, correlationId
    X->>Q: Route by inventory.reserve
    Q->>S: Deliver request
    S->>S: Check requestId and reserve stock
    S->>R: Reply with correlationId
    R-->>C: Result if client is still waiting
```

| Component | Role | Example |
| --- | --- | --- |
| Request exchange | Receives requests and selects destination queue by routing key | `inventory.rpc`, type `direct` |
| Request queue | Where servers receive requests; multiple server replicas may consume | `inventory.reserve.rpc.q` |
| Request routing key | Routes to the RPC handler | `inventory.reserve` |
| `replyTo` | Address where the server sends responses, usually set by the client | `amq.rabbitmq.reply-to` or a reply queue name |
| `correlationId` | Matches a reply to **the exact waiting call** | ID managed by Spring's RPC template |
| `requestId` (business ID) | Identifies **the same business request** across resends | `reserve:order-1001:item-42` |

Do not conflate the two IDs:

- **Correlation ID** serves transport and reply matching **per call**. A new RPC attempt can receive a new correlation ID even when retrying the same business operation.
- **Business request ID / idempotency key** must **remain unchanged** when retrying the same logical operation. The server uses it to avoid reserving stock, charging money, or creating documents twice.

Spring's `RabbitTemplate` can automatically generate and manage a correlation ID for every `sendAndReceive`/`convertSendAndReceive` call. Applications should not override the default correlation mechanism without a clear reason and thorough testing.

## 2. An RPC timeout is only the client's wait limit

Spring AMQP supports synchronous RPC:

```java
Object reply = rabbitTemplate.convertSendAndReceive(
        "inventory.rpc",
        "inventory.reserve",
        "reserve:order-1001:item-42");

if (reply == null) {
    // No reply before replyTimeout.
    // MUST NOT infer that Inventory did not reserve stock.
}
```

In Spring AMQP, `sendAndReceive`/`convertSendAndReceive` waits **5 seconds** by default and returns `null` if no reply arrives. You can tune `RabbitTemplate.setReplyTimeout(...)` in milliseconds. This timeout lives on the **requester**, not as a command to cancel the request or roll back server work.

### Why doesn't a timeout mean the server didn't process it?

```mermaid
sequenceDiagram
    autonumber
    participant C as Checkout Client
    participant Q as RabbitMQ Queue
    participant S as Inventory Server
    participant DB as Inventory DB
    C->>Q: Request ID=R1001, correlation=C1
    Q->>S: Deliver request
    S->>DB: COMMIT reserve stock R1001
    Note over C: replyTimeout expired
    C->>C: Return UNKNOWN / timeout
    S-->>C: Reply arrives late or is lost on return path
    Note over C,DB: DB may have committed even though client saw timeout
```

Possible causes of a timeout:

- The request sat in the queue too long due to backlog or too few server consumers.
- The server received it but took longer than the deadline to process.
- The server processed and committed successfully, but failed while publishing the reply.
- The reply was published, but the requester disconnected or the reply destination was no longer active.
- The reply lacked the expected correlation ID and could not match any waiting call.
- RabbitMQ connectivity failed, or the message did not route to the request queue properly.

**No response** is an uncertain outcome. Business APIs should return an **UNKNOWN/PENDING** state rather than automatically reporting "operation failed and did not happen," especially for payments, stock fulfillment, balance deductions, or reservations.

### Distinguishing types of deadlines

| Mechanism | What expires? | Cancels server work? |
| --- | --- | --- |
| `RabbitTemplate.replyTimeout` | How long the client waits for a synchronous RPC reply | **No** |
| HTTP/gRPC timeout calling Checkout | How long frontend or API gateway waits for Checkout | **Does not automatically cancel** RPC/server |
| RabbitMQ message TTL | Request sitting in queue expires per TTL rules | Can expire **before delivery**; does not revoke already-started work |
| Application deadline sent in request | Business-meaningful time commitment | Server obeys only if **explicitly coded to check it** |
| Connection/heartbeat timeout | Broker connectivity | Does not prove the business transaction rolled back |

If the client waits 2 seconds while the server takes 5 seconds, a completely healthy system will still produce lots of timeouts. Measure **queue wait time + processing time + reply transit time** before choosing a timeout; do not simply raise numbers to hide backlogs.

## 3. Late replies: correlation protects new calls

Suppose a client makes a first attempt with `correlationId=C1`, times out, and then retries with `correlationId=C2` carrying the same `requestId=R1001`. The reply for `C1` arrives after `C2` has begun.

```mermaid
sequenceDiagram
    autonumber
    participant C as RPC Client
    participant Q as Request Queue
    participant S as RPC Server
    C->>Q: Request R1001 / correlation C1
    Q->>S: Deliver first request
    Note over C: Deadline C1 expires
    C->>Q: Retry R1001 / correlation C2
    S-->>C: Reply C1 arrives late
    Note over C: Do not match C1 to call C2
    Q->>S: Deliver same business request again
    S->>S: Idempotency: return saved result
    S-->>C: Reply C2
```

Spring AMQP `RabbitTemplate` tracks waiting calls by correlation so a late reply from one request is not mistakenly assigned to another. **However, correlation does not stop the server from processing the business logic a second time**; that is the job of the business request ID and idempotency.

### Direct Reply-To: fast, but does not durably store replies

When supported by the broker and no separate reply queue is configured, `RabbitTemplate` typically uses **RabbitMQ Direct Reply-To** automatically. `amq.rabbitmq.reply-to` is not a real queue for storing messages:

- No need to create/delete a reply queue per RPC; lowers metadata overhead.
- Replies are delivered **volatile, at-most-once**; no buffering and no persistence.
- If the requester disconnects or fails to receive the reply, the broker may **drop the reply**.
- Direct Reply-To does not appear as a regular queue in the RabbitMQ Management UI.
- With Direct Reply-To, the server cannot rely on `mandatory` as proof the reply reached the requester: the broker can treat the pseudo-address as routed even after the client leaves.

Therefore, if a reply is lost, the RPC caller needs a way to **query status by request ID** or **retry safely**. Do not use Direct Reply-To when replies strictly must be retained and replayed over hours; consider a real reply queue and durable result storage instead.

### Fixed reply queue: late replies can be investigated

When using a **fixed-name reply queue**, Spring AMQP's `RabbitTemplate` must be wired to a reply listener container. When a reply arrives after timeout, Spring can reject the unmatched reply instead of returning it to a new request. If that reply queue has an appropriate dead-letter exchange, rejected replies **can** be moved to an investigation queue.

Architectural example:

```text
Inventory RPC Server
    |
    | replyTo = checkout.reply.instance-a.q
    v
checkout.reply.instance-a.q   (fixed reply queue)
    |
    | Spring RabbitTemplate no longer has pending correlationId
    v
Reject late reply (do not requeue)
    |
    | If DLX is configured and routes properly
    v
checkout.late-replies.dlq
```

**Never share a fixed reply queue across multiple instances or multiple independent `RabbitTemplate`s**: the broker distributes messages across competing consumers and may deliver a reply to an instance that does not hold the matching correlation. Give each requester instance its own reply queue or design a shared reply dispatcher with explicit routing, storage, and ownership.

**A durable reply queue does not automatically guarantee replies reach the right client.** Inspect message persistence, ACKs, retention, DLX, routing, and reconciliation workflows; if the client timed out and cleared its waiting state, a late reply should still not be treated automatically as the answer to a new request.

## 4. What causes duplicate request processing?

There are at least four scenarios:

1. **Client times out and resends.** The first attempt may have already committed; the retry has a new correlation ID but the same business request ID.
2. **Consumer disconnects before ACK.** RabbitMQ redelivers the request; the server sees the same message again, potentially with a different delivery tag.
3. **Server commits and crashes before replying or ACKing.** After recovery, the request can be processed again.
4. **Multiple clients/workers send the same command.** Two competing calls with the same business ID, caused by concurrent retries or repeated user clicks.

| Scenario | Business Request ID | Correlation ID | Risk |
| --- | --- | --- | --- |
| First RPC attempt | `reserve:O1001:S42` | `C1` | Reserves stock the first time |
| Retry after timeout | **Same `reserve:O1001:S42`** | `C2` | Reserves stock a second time if server is not idempotent |
| Broker redelivery | Same ID in payload/header | May carry original delivery's correlation | Re-writes DB after crash |
| Two **different** user actions | Should have two distinct business IDs | Two distinct correlations | Must not mistakenly deduplicate two valid operations |

**Delivery tag is not an idempotency key.** It only identifies one delivery on a consumer channel. `messageId` and `correlationId` do not make a RabbitMQ classic queue deduplicate messages either. Protection must live in the **business server**.

### What must idempotency achieve?

For request ID `R1001`:

- If not yet processed: execute the side effect **once** and save the corresponding result.
- If currently processing: do not execute the same side effect concurrently again; either wait, return `PENDING`, or apply a clear conflict policy.
- If already succeeded: return the **saved result** to the new caller with the **current RPC attempt's correlation ID**.
- If a deterministic business failure occurred (e.g., out of stock): decide clearly whether to store the failure result so retries do not morph into a different business outcome.
- If a transient error occurred before commit: provide a strategy so retries can succeed without getting stuck in `PENDING` forever.

For two different request IDs with identical payloads, the application should not treat them as the same operation unless the contract explicitly defines which business key identifies an event.

## 5. Complete Spring Boot request/reply example

We build two logical applications: Checkout RPC Client and Inventory RPC Server. Both use Spring AMQP **AMQP 0-9-1** sharing the same request exchange/queue; replies are managed by Spring AMQP.

### 5.1. Dependencies

If the project uses Spring Boot 3.x or 4.0–4.1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

If using Spring Boot 4.2+ and requiring AMQP 0-9-1 `RabbitTemplate`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Let the Spring Boot parent/BOM manage compatible Spring AMQP and RabbitMQ Java Client versions; do not mix versions from guides belonging to different branches.

### 5.2. Request topology

```java
package com.example.rpc;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RpcTopology {
    public static final String EXCHANGE = "inventory.rpc";
    public static final String REQUEST_QUEUE = "inventory.reserve.rpc.q";
    public static final String ROUTING_KEY = "inventory.reserve";

    @Bean
    DirectExchange rpcExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue reserveRequestQueue() {
        return QueueBuilder.durable(REQUEST_QUEUE).build();
    }

    @Bean
    Binding rpcBinding(
            Queue reserveRequestQueue, DirectExchange rpcExchange) {
        return BindingBuilder.bind(reserveRequestQueue)
                .to(rpcExchange).with(ROUTING_KEY);
    }
}
```

This example places topology in a dedicated module for the lab environment. In real microservices, **ownership of the request exchange/queue** must be clear; not every RPC client should have permission to create server queues. These beans are declared by `RabbitAdmin` when configured with sufficient permissions; an existing queue/exchange with conflicting arguments will trigger `PRECONDITION_FAILED`.

### 5.3. Configuring `RabbitTemplate` for the requester

```java
package com.example.rpc;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RpcClientConfiguration {
    @Bean("rpcRabbitTemplate")
    RabbitTemplate rpcRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyTimeout(3_000L); // 3 seconds for the lab
        template.setReplyErrorHandler(error -> {
            // Observe unexpected/late replies on Direct Reply-To.
            // Do not retry or block listener threads from this callback.
            System.err.println("Unmatched/late RPC reply: " + error);
        });
        return template;
    }
}
```

`setReplyErrorHandler` catches errors from the Direct Reply-To listener container (including late replies or missing correlation). This does not guarantee the callback runs for **every** reply lost on the network: Direct Reply-To does not persist replies, so a reply dropped by the broker may never reach the application.

The `3_000 ms` value is just convenient for testing timeouts; production must choose deadlines based on queue wait time, actual processing duration, and caller SLAs.

### 5.4. Client calling RPC and distinguishing timeouts

```java
package com.example.rpc;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class InventoryRpcClient {
    private final RabbitTemplate rpcTemplate;

    public InventoryRpcClient(
            @Qualifier("rpcRabbitTemplate") RabbitTemplate rpcTemplate) {
        this.rpcTemplate = rpcTemplate;
    }

    public RpcCallResult reserveOnce(String requestId, String sku) {
        // requestId is created by Checkout and kept intact across retries.
        // Demo uses plain text; production should use JSON/explicit schema.
        String command = requestId + "|" + sku;

        try {
            Object reply = rpcTemplate.convertSendAndReceive(
                    RpcTopology.EXCHANGE,
                    RpcTopology.ROUTING_KEY,
                    command);

            if (reply == null) {
                return new RpcCallResult(
                        "UNKNOWN_TIMEOUT",
                        requestId,
                        "No reply yet; unknown whether server committed");
            }

            return new RpcCallResult(
                    "REPLIED",
                    requestId,
                    reply.toString());
        }
        catch (AmqpException transportError) {
            return new RpcCallResult(
                    "UNKNOWN_TRANSPORT",
                    requestId,
                    "RPC send/receive error: " + transportError.getMessage());
        }
    }

    public record RpcCallResult(
            String status, String requestId, String detail) {
    }
}
```

Here `UNKNOWN_TIMEOUT` **is not** `REJECTED` or `NOT_RESERVED`. The API layer should communicate the uncertain state clearly (e.g., `PENDING`, a tracking ID for lookup, or HTTP `202 Accepted` in an appropriate design). Never report "stock not reserved" if the server might have reserved it.

The snippet conservatively classifies every `AmqpException` as unknown. In a real application, distinguish configuration/unroutable errors, permission errors, connection errors, and reply conversion errors to decide whether to retry or fix configuration. Without classification, a wrong routing key can cause timeouts and pointless hot retries.

### 5.5. Inventory RPC Server

`@RabbitListener` can return a value; Spring AMQP uses `replyTo` and correlation to send the reply back to the requester following the request/reply pattern:

```java
package com.example.rpc;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryRpcHandler {
    private final InventoryReservationService reservationService;

    public InventoryRpcHandler(
            InventoryReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @RabbitListener(queues = RpcTopology.REQUEST_QUEUE)
    public String reserve(String command) {
        String[] parts = command.split("\\|", 2);
        if (parts.length != 2
                || parts[0].isBlank()
                || parts[1].isBlank()) {
            throw new IllegalArgumentException("Invalid RPC command");
        }

        String requestId = parts[0];
        String sku = parts[1];

        // This method must be idempotent by requestId.
        // If requestId already succeeded, return the saved result.
        return reservationService.reserveOnce(requestId, sku);
    }
}
```

Business service contract:

```java
package com.example.rpc;

public interface InventoryReservationService {
    // If requestId not yet processed: reserve stock and save result.
    // If requestId already completed: return saved result.
    // If request is currently in flight: apply wait/PENDING policy.
    String reserveOnce(String requestId, String sku);
}
```

To run the project, you need a bean implementing `InventoryReservationService` and a suitable data backend. The code intentionally avoids assuming a specific database: **idempotency must be genuinely implemented**, not left as a comment. The examples use `|`-delimited strings for illustration; production should use a JSON/protobuf serializer, schema validation, size limits, and input checks.

If the listener throws an exception instead of returning a String, do not assume the requester automatically receives an "exception reply." Spring AMQP has options to return exceptions, but serializing Java exceptions over the network rarely makes a clean public contract; define explicit error reply schemas and govern consumer error handlers/DLQs instead.

## 6. Implementing real idempotency in Inventory Service

The recommended pattern with a transactional database is an **inbox/request ledger + business state** inside **the same transaction**.

### Reference schema

```sql
CREATE TABLE rpc_request_results (
    request_id VARCHAR(150) PRIMARY KEY,
    request_fingerprint VARCHAR(255) NOT NULL,
    result_status VARCHAR(32) NOT NULL,
    response_body TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE reservations (
    reservation_id VARCHAR(150) PRIMARY KEY,
    request_id VARCHAR(150) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL,
    state VARCHAR(32) NOT NULL
);
```

When handling a `requestId`:

1. Verify **request ID along with the payload fingerprint**. If the same ID arrives with a different payload, report **CONFLICT** rather than returning an old result for a different operation.
2. Claim the request using a **unique constraint** or appropriate transaction lock; never just `SELECT` and `INSERT` without concurrency protection.
3. Reserve stock and store `response_body` in the **same database transaction**. After commit, any retry reads the durable result.
4. If the request is already completed, return the **same business result**; the reply sent for each RPC attempt carries the current attempt's correlation.
5. If the transaction rolls back, do not mark the request as completed. If a request stays `PENDING`, enforce a lease/timeout and reconciliation mechanism to avoid hanging indefinitely.

```text
Pseudo-code (logic, not compilable Java):

handle(requestId, fingerprint, command):
  BEGIN TRANSACTION
    existing = lock_or_insert_request_id(requestId)
    if existing.completed:
        assert existing.fingerprint == fingerprint
        COMMIT
        return existing.saved_response

    result = reserve_inventory_once(command)
    save_result_for_request(requestId, fingerprint, result)
  COMMIT
  return result
```

**Atomicity between the business side effect and the ledger is crucial.** If "processed" is written in transaction A while stock is reserved in transaction B, a crash between the two transactions can drop the business action. If the side effect calls an external API (payments, email), also use a **target-system idempotency key**, outbox, saga, or reconciliation because a single database transaction cannot roll back external calls.

### Why store the reply too?

When stock is reserved on the first attempt and the reply is lost, the caller retries with the same `requestId`. If the server only notices the duplicate ID and "skips without replying," the RPC retry will time out again. The server must **return the stored result** without repeating the side effect.

```text
Attempt C1: reserve(R1001) -> DB commit -> reply lost
Attempt C2: reserve(R1001) -> detected DONE
            -> return saved result with correlation C2
```

This is **idempotent business effect + repeatable response**; it does not mean RabbitMQ delivers exactly one message or the request handler is invoked only once.

## 7. Retry, backoff, and status query strategies

A safe RPC design classifies outcomes:

| Scenario | What is known | Handling approach |
| --- | --- | --- |
| Received `RESERVED` with matching request ID | Server returned a definitive outcome | Continue workflow, persist result |
| Received `REJECTED_OUT_OF_STOCK` | Business rejection with clear result | Do not hot-retry expecting a different answer |
| `replyTimeout`, result `null` | **Unknown** whether server committed | Record `UNKNOWN/PENDING`, query status or retry with same ID if server is idempotent |
| Broker lacks request queue | Routing failed | Fix topology/binding; do not loop endlessly on a bad key |
| Connection dropped mid-call | Request may have reached broker | Controlled retry preserving business ID |
| Unparseable reply or missing correlation | No valid RPC result | Quarantine/metric; inspect contract and correlation |
| Server throws transient exception | Processing may be incomplete; request may requeue | Use retry/DLX/DLQ and ledger; avoid redelivery storms |

### Recommended flow for operations with side effects

```mermaid
flowchart TD
    A["Create stable business requestId"] --> B["Send RPC attempt"]
    B --> C{"Definitive reply<br/>before deadline?"}
    C -->|"Yes"| D["Save result and continue"]
    C -->|"No"| E["UNKNOWN / PENDING"]
    E --> F{"Status query API<br/>by requestId exists?"}
    F -->|"Yes"| G["Query committed outcome"]
    F -->|"No"| H["Retry with backoff<br/>same requestId"]
    G -->|"Not done"| H
    G -->|"Result ready"| D
    H --> B
```

For *non-idempotent* operations like "increment by 1" or "charge once" without an idempotency key, **do not auto-retry merely on timeout**. Add a proper contract, check status, or switch to an asynchronous workflow backed by a persisted task ID.

**Bounded backoff:** if retries are allowed, cap attempt counts, total deadline, and pending calls, and add jitter. Use circuit breakers/bulkheads to avoid worsening broker/server congestion while backlogs grow.

**Tracking late results:** for critical systems, record status by `requestId` in a durable store rather than relying solely on an in-memory synchronous future. Late replies arriving at a dedicated queue can enter a reconciliation pipeline (with deduplication and validation), but must **never automatically complete any other waiting call**.

## 8. Spring AMQP: late replies, reply queues, and error handlers

### Default Direct Reply-To

`RabbitTemplate` supports Direct Reply-To when permitted by the broker. In this mode:

1. The template registers a receiver for the pseudo-address `amq.rabbitmq.reply-to`.
2. The template attaches `replyTo` and proper correlation to the request.
3. The server sends the reply to the `replyTo` address on the request.
4. The template matches the reply to the waiting call.
5. Upon expiration, the pending request is cleaned up; late replies **are not mistakenly delivered** to subsequent calls.

One way to log unexpected replies:

```java
template.setReplyErrorHandler(error -> {
    System.err.println("RPC reply cannot be matched: " + error);
    // Track metrics; do not create a publish/retry loop inside the callback.
});
```

Per Spring AMQP documentation, with `DirectReplyToMessageListenerContainer`, `replyErrorHandler` can be invoked for late replies or replies missing correlation. The error passed to the handler is typically `ListenerExecutionFailedException` containing the failed message for diagnostics. **Do not assume every reply dropped by the broker appears in this callback.**

### Fixed reply queues need their own listener container

If you must use a real reply queue, you can configure a **single-instance** example like this:

```java
package com.example.rpc;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class FixedReplyQueueConfiguration {
    // Each independent instance must have its own reply queue name.
    private static final String REPLY_QUEUE =
            "checkout.rpc.reply.instance-a.q";

    @Bean("fixedReplyRabbitTemplate")
    RabbitTemplate fixedReplyRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyAddress(REPLY_QUEUE);
        template.setReplyTimeout(3_000L);
        return template;
    }

    @Bean
    SimpleMessageListenerContainer fixedReplyListenerContainer(
            ConnectionFactory connectionFactory,
            @Qualifier("fixedReplyRabbitTemplate")
            RabbitTemplate fixedReplyRabbitTemplate) {
        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames(REPLY_QUEUE);
        container.setMessageListener(fixedReplyRabbitTemplate);
        container.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return container;
    }
}
```

**This example assumes the reply queue is already provisioned** with appropriate permissions. It is an **alternative configuration** to Direct Reply-To in section 5, not a requirement to run both templates in one app. `@Qualifier` ensures the listener receives the right bean when multiple `RabbitTemplate` beans exist. To run multiple instances, provision a separate reply queue for each instance and configure `replyAddress`/listeners accordingly; never reuse `"instance-a"` across replicas. Fixed reply queues also need explicit queue/DLX, TTL, retention, and deployment permission governance.

Spring AMQP can **reject late replies** that no longer have matching correlation, and if the reply queue has a DLX, the message can be forwarded to a DLQ for inspection. Some failures can happen before application listener callbacks execute, so run end-to-end tests and monitor broker metrics.

## 9. Distinguishing RPC timeout from publisher confirm, return, and consumer ACK

| Mechanism | Who confirms? | Which question does it answer? | What does it NOT guarantee? |
| --- | --- | --- | --- |
| Publisher confirm | Broker → producer | Did the broker process the request publish under confirm mode? | That the server ran business logic or the reply reached the requester |
| Publisher return + mandatory | Broker → producer | Did the request route into at least one matching queue? | That the consumer processed it successfully |
| Consumer ACK | RPC server → broker | Did the server/container confirm the request delivery? | That the client received the reply and knows the result |
| Reply matching via correlation | RPC requester | Which RPC call does this reply belong to? | Does not stop side effects from executing twice |
| Reply timeout | RPC requester | Has the caller waited past its deadline? | Does not tell you the server definitely did not process it |
| Business request ID + ledger | RPC server/database | Was this same logical request already processed? | Does not automatically guarantee reply delivery or lossless event sourcing |

To detect **unroutable requests** immediately instead of waiting for timeout, Spring AMQP supports `mandatory=true` with publisher returns. With `RabbitTemplate` used for synchronous RPC, configuring returns properly without registering a conflicting `ReturnsCallback` on the same template (per documentation caveats) allows unroutable requests to throw `AmqpMessageReturnedException` rather than waiting to return `null`.

Still, **publisher confirm ACK does not replace an RPC reply**, and **server consumer ACK does not guarantee the requester received the reply**. These are three separate layers of state to monitor independently.

## 10. Testing timeout, late reply, and duplicate scenarios

Use a **lab** RabbitMQ broker and the two logical Spring Boot apps from section 5. Implement an `InventoryReservationService` bean that counts side effects or uses a test database with a unique constraint on `requestId`.

### Lab 1 — Normal RPC

Set `replyTimeout=3 seconds` and have the server execute `reserveOnce` quickly. Send `requestId=R1001`; verify the reply, latency, and DB state.

### Lab 2 — Server slower than deadline

In the lab, simulate the server taking longer than 3 seconds (e.g., sleeping 4 seconds in a test handler) before replying. The client receives `null`/`UNKNOWN_TIMEOUT`, while the DB may still commit. Check logs for the late reply or observe it being dropped; do not assume Direct Reply-To always retains replies for inspection.

### Lab 3 — Retry with the same request ID

After the first timeout, call `reserveOnce("R1001", "SKU-42")` again with **the same request ID**. Test both variants: a server without idempotency and a server with a ledger + unique constraint. Only the latter ensures the side effect is not applied twice.

### Lab 4 — Two competing requests

Two callers send the same `requestId` nearly simultaneously. Verify the unique constraint or locking prevents reserving stock twice. Next test **the same ID with a different SKU** and confirm the server returns `CONFLICT` per contract.

### Lab 5 — Crash after DB commit, before reply

Have the server commit before sending the reply, then intentionally terminate the lab process. When the request is redelivered/retried, the server reads the ledger and returns the saved result without issuing a second reservation.

### Lab 6 — Direct Reply-To vs. fixed reply queue

Run Direct Reply-To and observe late replies; then test a lab-dedicated fixed reply queue with a DLX. Check late-reply detection, DLQ routing, and remember that reply queues must be isolated per client instance.

### Lab 7 — Wrong routing key or missing queue

Publish a request to an unbound routing key. Compare `mandatory=false` with properly enabled returns. Explain why a timeout alone is insufficient to diagnose routing errors.

### Lab 8 — High load and backlog

Send many concurrent requests and increase server processing time to build queue wait. Measure `RPC latency`, timeout count, queue depth, consumer count, unacked count, and retry rate; determine when to switch to an asynchronous job + status polling instead of continually raising timeouts.

### Results summary table

| Scenario | What does the caller receive? | Could the server have committed? | What to protect |
| --- | --- | --- | --- |
| Timely reply | Definitive reply | Yes, per business logic | Validate schema and correlation |
| Reply arrives after timeout | `null` or `UNKNOWN` | **Possibly** | Never infer "not processed"; idempotency |
| Retry with same ID | New reply with new correlation | May have committed on first attempt | Return saved result, no repeat side effect |
| Request redelivery | Caller may be unaware of redelivery | May have committed | Ledger + unique constraint |
| Unroutable request | Timeout or returned exception if returns configured | Normally server never received via that queue | Monitor routing/returns |
| Reply lost on requester disconnect | Timeout/transport failure | May have committed | Status query, safe retry |

## 11. When should you NOT choose RPC over RabbitMQ?

RPC over a broker is a **synchronous pattern layered on messaging infrastructure**. It can fit when the system already relies on the broker and has clear contract/routing reasons, yet it still carries synchronous dependency consequences:

- Checkout cannot proceed until Inventory replies or times out.
- Queue backlogs and server outages prolong waiting times for open requests.
- Late replies and retries increase state complexity.
- The broker adds an operational component without natively providing deadline propagation or distributed cancellation.
- Chaining RPCs synchronously across multiple services multiplies total timeouts and cascading failure risks.

For long-running tasks or critical side effects, a more resilient design is often:

```text
POST /reservations
  -> persist command with stable requestId
  -> return 202 Accepted + operationId
  -> worker processes asynchronously
  -> GET /operations/{operationId} to query status
  -> callback/event on completion if needed
```

This is an asynchronous workflow backed by durable state: caller deadlines are no longer conflated with business completion times. Even so, retries, idempotency, dead-lettering, load limits, and proper broker operations remain essential.

## 12. Production deployment checklist

- [ ] Choose RPC over RabbitMQ for a concrete reason; evaluate REST/gRPC or asynchronous jobs first.
- [ ] Configure `RabbitTemplate.replyTimeout` based on SLA and observed queue wait + processing times.
- [ ] Never interpret timeouts as "the server definitely did not process the request."
- [ ] Separate correlation ID **per attempt** from business request ID **per operation**.
- [ ] Keep the business ID stable across all retries; check payload fingerprint on ID collisions.
- [ ] Server maintains an idempotency ledger, unique constraints, and durable result storage.
- [ ] Never use delivery tags or correlation IDs as business idempotency keys.
- [ ] Design `UNKNOWN/PENDING` states, status lookups, and reconciliation for operations with side effects.
- [ ] Instrument late replies, timeouts, duplicate attempts, server processing latency, queue backlogs, and redeliveries.
- [ ] If using Direct Reply-To, accept at-most-once reply semantics; do not assume replies are durably buffered.
- [ ] If using a fixed reply queue, configure its listener container, per-instance queue name, and DLX/retention as needed.
- [ ] Catch routing failures via mandatory returns where suitable; do not mask them by raising reply timeouts.
- [ ] Bound retries, use backoff/jitter, bulkheads, and alerts when SLAs degrade.
- [ ] Test crashes after DB commit, reply loss, redelivery, and concurrent retries on a lab broker.

## Self-check questions

1. What does `RabbitTemplate.convertSendAndReceive(...)` typically return when `replyTimeout` expires?
2. Why doesn't a client timeout prove Inventory Service did not reserve the stock?
3. What is the difference between `replyTo`, `correlationId`, and `business requestId`?
4. Should late reply `C1` arriving after timeout be assigned to call `C2`? How does Spring AMQP handle correlation?
5. Is Direct Reply-To a durable queue that stores replies waiting for a client to reconnect?
6. Why must the server store the result of a processed request instead of just recording "ID seen" and ignoring retries?
7. When two requests with the same business ID arrive concurrently, why is `SELECT` followed by `INSERT` insufficient to prevent duplicates?
8. Does a RabbitMQ consumer acknowledgement guarantee the requester received the response?
9. Under what conditions can a request routing error be mistaken for a timeout? How can it be detected early?
10. When is a workflow with `operationId` and status polling better than synchronous RPC?

## References

- [Spring AMQP — Request/Reply Messaging: Reply Timeout, Direct Reply-To, Correlation, Late Replies](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [RabbitMQ — Direct Reply-To: at-most-once, volatility and trade-offs](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Remote Procedure Call tutorial with Java](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring Boot — AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
