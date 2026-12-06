# Direct Reply-To and the trade-offs of bypassing standard reply queues

Suppose an order application needs to check a credit limit before confirming an order. Service `orders-api` sends an RPC request over RabbitMQ to `credit-service` and waits a few seconds for an `APPROVED` or `DECLINED` answer. The traditional approach is to create a **reply queue**, put that queue name in the request's `reply-to` property, and have the responder publish the result to that queue. However, when tens of thousands of clients only send a few requests each, creating and deleting reply queues adds metadata churn, queue process management, and broker load.

**RabbitMQ Direct Reply-To** lets a requester receive replies **without declaring a real reply queue**. The responder still publishes through RabbitMQ, but the broker forwards the result directly between AMQP channels/sessions via a special address `amq.rabbitmq.reply-to`. In exchange, replies are **neither buffered nor durably stored**, can be dropped if the requester leaves, and have no consumer acknowledgement for redelivery.

Architectural decision point: **Direct Reply-To reduces reply management overhead; it does not increase RPC reliability.** If losing a reply leads to lost money, duplicate transactions, or unrecoverable results, you must change the application contract or use a **real reply queue with appropriate lifecycle and durability**.

This lesson belongs to the **RPC and integration patterns** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The module focuses on building asynchronous messaging systems with exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load throttling, security, and cluster operations. Here the focus is the difference between requests going through a **standard queue** versus replies traveling via a **queue-less Direct Reply-To address**, along with data safety and operational trade-offs.

> **Version scope:** AMQP 0-9-1 principles and caveats are verified against [RabbitMQ 4.4 — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to) and [Spring AMQP 4.2 — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html) at the time of writing (2026-11-28). RabbitMQ also supports Direct Reply-To for **AMQP 1.0**, but link/session and settlement follow a separate model; the Java/Spring examples in this lesson use **RabbitMQ AMQP 0-9-1**. Verify exact server and library versions before copying.

## 1. Learning objectives

After this lesson, you can:

1. Describe standard request/reply: request queue, reply queue, `replyTo`, and `correlationId`.
2. Explain why Direct Reply-To uses `amq.rabbitmq.reply-to` as a **pseudo-queue** without traditional metadata, queue processes, or buffers.
3. Describe RabbitMQ AMQP 0-9-1 behavior accurately: requester runs `basic.consume` with **noAck=true**, sets `replyTo`, broker rewrites it to `amq.rabbitmq.reply-to.<opaque-suffix>`, and responder publishes to the **default exchange** with the rewritten routing key.
4. State the constraint that the requester must **consume and publish requests on the same connection/channel** when using Java AMQP 0-9-1 directly.
5. Distinguish **at-most-once reply** from **request queue** durability, publisher confirms, and consumer acknowledgements.
6. Explain why a responder publishing with `mandatory=true` **does not guarantee the reply reaches the requester** as of RabbitMQ 4.4.
7. Choose among Direct Reply-To, temporary exclusive queues, per-requester classic reply queues, or durable reply queues based on load and RPO/SLO.
8. Use `RabbitTemplate.convertSendAndReceive`, `replyTimeout`, and `DirectReplyToMessageListenerContainer` mechanics without creating redundant reply listeners.
9. Handle timeouts, late replies, correlation, and retries using a **stable business operation ID** and an idempotent responder.
10. Write sample requester/responder code with the Java client and Spring AMQP, and verify network failures, backlogs, observability, and `replyTo` security.

## 2. Reviewing RPC over a message broker

An RPC "over a broker" has at least two logical paths:

```mermaid
sequenceDiagram
    participant A as Requester / orders-api
    participant Q as RabbitMQ request queue
    participant S as Responder / credit-service
    participant R as Reply path
    A->>Q: Publish request (replyTo, correlationId)
    Q-->>S: Deliver request
    S->>S: Process + business transaction
    S->>R: Publish reply (same correlationId)
    R-->>A: Deliver reply
    A->>A: Correlate and finish RPC
```

**Making an RPC call does not turn RabbitMQ into a synchronous HTTP transport.** Requests and replies travel through the broker, and each side can disconnect, time out, or crash at different times. If the requester times out, the responder **may still be processing or may have already committed**. Retrying without idempotency can execute the business operation twice.

### Four IDs/addresses that must not be conflated

| Field | Who creates it | Purpose | Scope |
| --- | --- | --- | --- |
| `replyTo` / `reply-to` | Requester/client library | Address where the responder must send the reply | Transport routing, not a business ID |
| `correlationId` | Requester or `RabbitTemplate` | Matches a reply to **one pending request attempt** | Request/reply transport correlation |
| `messageId` | Producer or application | Identifies a message instance; can aid tracing | Not automatically a business idempotency key |
| `operationId` / `idempotencyKey` | Application before retries | Identifies **one business operation across attempts** | Business dedup/reconciliation |

In many simple examples, `correlationId` and `operationId` happen to match, but **never treat that as a rule**. When retrying a request after a timeout, you typically need a **new correlation ID for the new attempt**, while keeping the **operation ID unchanged** so the responder recognizes it as the same business command.

## 3. Replies via a standard queue

A traditional requester can:

1. Create an **exclusive auto-delete queue** to receive replies while the process stays alive; or
2. Use **one fixed reply queue per requester instance** reused across multiple RPCs; or
3. Use a **durable/long-lived reply queue** with tracking/correlation if replies must survive disconnects.

```mermaid
flowchart LR
    C["RPC client"] -->|"request"| Q[("rpc.requests / durable queue")]
    Q --> S["RPC service"]
    S -->|"reply"| R[("rpc.reply.client-42 / real queue")]
    R --> C
    META["Queue metadata + queue process + buffering"] -.-> R
```

**Benefits of a real reply queue:** the broker can buffer when the consumer is slow or temporarily disconnected (depending on durability, TTL/overflow, permissions, and replication). Consumers can manually ACK and observe backlog/queue metrics. **Cost:** creating/managing queues, queue metadata, processes, and cluster resources; creating a new queue per request makes this cost especially high.

### Why not create a queue for every request?

Suppose 20,000 concurrent clients each send a small RPC and create a dedicated queue **per request**. RabbitMQ must handle frequent queue declarations/deletions, metadata store updates, tracking, and queue processes even though most reply queues live for only milliseconds or seconds. In a cluster, metadata operations can cost far more than dispatching a small reply.

The middle ground—**one queue per requester instance**—already reduces overhead significantly. Direct Reply-To goes further by removing reply-path queue metadata and processes altogether, **at the cost of losing buffering**.

## 4. Direct Reply-To: no real reply queue

RabbitMQ provides a special address:

```text
amq.rabbitmq.reply-to
```

The requester **consumes from this name** and sets `replyTo=amq.rabbitmq.reply-to` when publishing requests. The broker then generates a routing token of the form:

```text
amq.rabbitmq.reply-to.<opaque-suffix>
```

The responder sees the rewritten token in the request and publishes the reply to the **default exchange `""`**, with the routing key equal to that token. The broker delivers the message directly to the requester's channel; **there is no real queue to declare, store durable replies in, or consume from another process**.

```mermaid
sequenceDiagram
    participant C as Requester AMQP channel
    participant B as RabbitMQ broker
    participant Q as rpc.requests (real queue)
    participant S as Responder
    C->>B: basic.consume("amq.rabbitmq.reply-to", autoAck=true)
    B-->>C: consume-ok
    C->>B: basic.publish(request, replyTo="amq.rabbitmq.reply-to")
    B->>Q: Route request to real queue
    B-->>S: Deliver request with rewritten replyTo=suffix
    S->>B: basic.publish("", rewrittenReplyTo, reply)
    B-->>C: Direct reply on requester channel
    Note over B,C: No real reply queue, no buffering or reply ACK
```

"Direct" **still goes through the RabbitMQ broker**—it is not the responder opening a direct TCP connection to the requester. It is a **RabbitMQ-specific extension**, distinct from a real queue named `amq.rabbitmq.reply-to` and distinct from HTTP's `Reply-To` header.

### Broker implementation: `rabbit_volatile_queue`

RabbitMQ 4.4 documentation notes that Direct Reply-To uses an internal `rabbit_volatile_queue` implementation with these semantics:

- **Non-durable**: replies do not survive broker or requester disconnects like persisted durable messages.
- **Zero-buffer**: there is no reply queue backlog; replies cannot "wait for the consumer to return."
- **At-most-once**: the broker may deliver once or drop; no redelivery guarantee.
- **No queue metadata written** to Khepri and no dedicated queue process.
- **Does not appear** in the RabbitMQ Management queues view or `rabbitmqctl list_queues`.
- Some events are observable via **global Prometheus metrics** labeled `queue_type="rabbit_volatile_queue"`, rather than normal per-reply-queue metrics.

This is the **core trade-off**, not an implementation detail. You reduce reply coordination overhead by **giving up the queuing mechanism that provides buffering and recovery**.

## 5. AMQP 0-9-1: the wire-level flow must be exact

Per [RabbitMQ Direct Reply-To — Usage in AMQP 0.9.1](https://www.rabbitmq.com/docs/direct-reply-to#usage-in-amqp-091), the requester must:

1. Open an AMQP **connection and channel**.
2. Call `basic.consume("amq.rabbitmq.reply-to", autoAck=true)` on that channel.
3. Publish the request from **that exact same connection/channel**, setting `replyTo="amq.rabbitmq.reply-to"`.
4. The responder receives the request from a **real request queue**, reading the rewritten `replyTo` and `correlationId`.
5. The responder publishes the reply via the `default exchange ("")` to the routing key matching the received `replyTo`.
6. The requester receives the delivery via its consumer callback and matches `correlationId` to the waiting request.

**Two easy-to-miss constraints:** the requester must use the **same connection and channel** for `basic.consume` and `basic.publish(request)`; and each channel may have **at most one Direct Reply-To consumer**. RabbitMQ Java client channels are not safe for arbitrary concurrent publishing across threads, so use one channel/lane for single-request demos or let `RabbitTemplate` manage the lifecycle.

### `autoAck=true` on the reply consumer is mandatory

Requests can still be consumed with **manual ACK**, whereas for Direct Reply-To replies **the requester must consume with no-ack**. There is no queue for the broker to keep an "unacked" reply and redeliver if the client dies or rejects. Consequently:

```text
Request queue consumer: basicConsume("rpc.requests", false, ...)
  -> manual ACK after business responsibility.

Direct Reply-To consumer: basicConsume("amq.rabbitmq.reply-to", true, ...)
  -> no ACK/NACK/requeue; at-most-once reply.
```

Do not copy `basicAck(replyDeliveryTag)` into a Direct Reply-To callback. It adds no durability and can trigger a channel error because the broker does not expect ACKs there.

### Do not declare, purge, or delete the Direct Reply-To "queue"

`amq.rabbitmq.reply-to` is a pseudo-queue. Do not declare it via `QueueBuilder.durable("amq.rabbitmq.reply-to")`, do not purge it, do not bind a DLX to it, and do not expect it in queue listings. In particular, **do not inspect `queue.depth` to check whether replies are waiting**: there is no real queue backlog.

## 6. The at-most-once contract for replies

With Direct Reply-To, a reply can be dropped if the requester:

- Closed its connection/channel before the responder published.
- Experienced a network partition, TCP drop, or broker/requester process restart.
- Could not read/consume fast enough relative to incoming replies.
- Timed out or cancelled at the application layer, discarding correlation state.
- Was affected by resource limits, connection churn, or high concurrent request load.

`at-most-once` **does not mean "every call is guaranteed one reply."** It means a reply can be delivered **0 or 1 times via this mechanism**, with no broker redelivery commitment for dropped replies. A request may still be processed multiple times due to retries/redeliveries from the **request queue**, so total reply attempts sent by responders can exceed one. Do not treat these two semantics as contradictory.

### Five failure moments

```mermaid
sequenceDiagram
    participant C as RPC Client
    participant Q as Durable request queue
    participant S as RPC Server
    participant B as Direct reply path
    C->>Q: Request E17
    Q-->>S: Deliver E17
    S->>S: Commit business effect E17
    Note over C: Client timeout, close connection
    S->>B: Reply success to old replyTo
    Note over B: No requester/no buffer -> reply dropped
    C->>Q: Retry E17 with new correlationId
    Q-->>S: Deliver E17 again
    S->>S: Deduplicate business operation E17
    S->>B: New reply
    B-->>C: Reply for new active request
```

**Critical takeaway:** a response timeout **does not mean the operation failed**. If E17 debits funds or creates an order, blind retries can execute the business effect a second time. You need an application-level idempotency key and the ability to query status by operation ID.

### Comparing request safety and reply safety

| Component | Can it be designed to be durable? | When the requester loses its connection |
| --- | --- | --- |
| Classic/quorum durable request queue | Yes, depending on queue type/persistence/confirms/policy | Request may remain or still be processed |
| Responder DB commit | Yes, with durable transactions | Business effect **may have already succeeded** |
| Direct Reply-To response | **No**, no buffer / at-most-once | Reply can be dropped |
| Client pending correlation map | Usually RAM-only | Lost on process restart |
| Application operation ledger | Yes, if DB/idempotency is designed properly | Can safely query status or retry |

Durability of the request queue and DB **does not automatically propagate** to the reply path. A pipeline with "durable request, committed responder" can still leave the caller with **UNKNOWN** when the response is lost.

## 7. Reply `mandatory` does not prove the recipient is alive

In RabbitMQ 4.4, when a responder publishes a reply to routing key `amq.rabbitmq.reply-to.<suffix>` via the default exchange, the broker treats that address as **routable for `mandatory` purposes**; it **does not check whether the requester is still connected at routing time**. Therefore:

```text
Responder:
    basic.publish(exchange="", routingKey=replyTo, mandatory=true)

Broker:
    Does not emit basic.return just because the requester vanished.
    The reply can still be dropped on the direct path.
```

**Do not use "no `basic.return`" or "publisher confirm ACK" as proof that the requester received the reply.** [The RabbitMQ Direct Reply-To 4.4 docs](https://www.rabbitmq.com/docs/direct-reply-to#amqp-091-caveats-and-limitations) state this explicitly. Older releases documented `mandatory` handling differently for this special address; if running an older release, **verify behavior on that exact version** instead of assuming from this article.

### What do the responder's publisher confirms tell you?

A publisher confirm reflects how the broker handled the publish according to the route's message semantics; it **does not replace a client ACK** (Direct Reply-To has no ACK) and does not show that the client read, decoded, or updated business state. With zero-buffer replies:

\[
\text{publish confirm ACK}\ \not\Rightarrow\
\text{reply reached the requester}
\]

Even if the responder publishes the reply and then ACKs the original request queue message, the requester can still time out. Therefore, **business operation status must be stored independently of Direct Reply-To replies** if recovery is needed.

### Where is `mandatory=true` still useful?

It is very useful when **publishing requests to real exchanges/queues** to catch unroutable requests. Do not use `mandatory=true` on the reply path as a delivery check to the requester. Distinguish the two hops:

| Hop | What `mandatory` can detect | What it does NOT detect |
| --- | --- | --- |
| Request → real queue | Exchange routed to no queues | Whether the server executed business logic |
| Reply → Direct Reply-To pseudo target | Does not guarantee the requester is still there in RabbitMQ 4.4 | Whether the reply was received/applied by the consumer |

## 8. When should you use Direct Reply-To?

According to RabbitMQ, Direct Reply-To is especially well suited when:

- Many clients (potentially tens of thousands) make **small, relatively infrequent RPCs per client**.
- Clients connect and disconnect quickly, so creating per-request reply queues causes metadata overhead.
- Replies are small, need low latency, **can be lost, and the requester knows how to time out/retry safely**.
- The business operation is **idempotent** or status can be queried after a timeout.
- Only a short reply is needed to improve UX, rather than a mandatory persisted result record.

Examples:

**Inventory status lookup:** a requester asks "Is SKU A in stock?". A lost reply can be retried or return "temporarily unknown." The server does not mutate stock, so retries are straightforward to keep safe.

**Catalog recommendations:** a fast computed reply with short utility that can be dropped if the client left.

**Transient read permission checks:** provided the policy enforces deadlines and never treats timeouts as "ALLOW."

**Unsuitable** for "funds transferred," "payment charged," or "permanent license issued" if the reply itself is the sole reconciliation record.

## 9. When should you avoid it?

RabbitMQ documentation lists scenarios where Direct Reply-To should be avoided:

1. **At-least-once delivery of replies is required**, even across brief requester disconnects.
2. Replies **must be buffered or persisted** on the broker.
3. A single requester needs **very high reply throughput** (e.g., hundreds+ messages/s) and can occasionally process slowly.
4. Long RPCs where the requester might restart before computation finishes.
5. Replies contain results that have no independent query or replay path.
6. You need reply backlog metrics, TTLs, DLQs, or throttling based on consumer ACKs.

With long-lived clients running many RPCs, **one reusable classic reply queue** can achieve comparable efficiency while offering better buffering and observability. Direct Reply-To **is not automatically faster in every benchmark**; measure under your actual workload, message size, connection churn, and server version.

## 10. Reply-path decision table

| Criterion | Temporary queue per request | Dedicated queue per requester instance | Durable/long-lived reply queue | Direct Reply-To |
| --- | --- | --- | --- | --- |
| Needs a real queue | Yes | Yes | Yes | **No** |
| Metadata create/delete churn | Very high under heavy RPCs | On instance start/stop | Low | **None** |
| Broker reply buffer | Yes while consumer slow and queue alive | Yes within queue lifetime | Yes, per configuration | **No** |
| Survives requester disconnect | Usually no, exclusive queue is deleted | Depends on exclusive/non-exclusive | Possible, with proper durability/consumer identity | **No** |
| Consumer manual ACK replies | Yes | Yes | Yes | **No** |
| Per-queue reply DLQ/TTL/metrics | Possible | Possible | Possible | **No** |
| Single-requester reply throughput | Depends on queue/consumer | Buffered & tunable | Buffered & tunable | Avoid high throughput overwhelming consumer |
| Multi-instance routing risk | Each requester owns its reply queue | Must isolate queues per instance | Must design routing/ownership | Broker token tied to requester channel |
| Best fit | Simple demos/legacy | Long-lived requesters | Critical results with recovery | Many short RPCs accepting timeout/retry |

A **durable reply queue** does not automatically guarantee end-to-end at-least-once delivery if the publisher does not confirm, the consumer uses autoAck, TTL/overflow drops messages, or the caller loses correlation state after a restart. When data safety is required, design **request persistence, reply persistence, correlation registry, retries, TTL/DLX, idempotency, and reconciliation** together.

### Quick decision rule

```mermaid
flowchart TD
    A["Is a lost reply acceptable?"] -->|No| Q["Use a real reply queue + persistence/ACK/recovery"]
    A -->|Yes| B{"High reply throughput to a single requester?"}
    B -->|Yes| Q2["Prefer a buffered queue, benchmark"]
    B -->|No| C{"Very many requesters / high churn?"}
    C -->|Yes| D["Consider Direct Reply-To + timeout + idempotency"]
    C -->|No| E["Compare Direct Reply-To vs reusable reply queue"]
```

Never let a "faster" label override business requirements such as auditing, durability, deadlines, and recovery when a client leaves.

## 11. Spring AMQP may use Direct Reply-To by default

Spring AMQP has supported RabbitMQ Direct Reply-To for a long time. Per [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html):

- If `RabbitTemplate` calls `sendAndReceive`/`convertSendAndReceive` **without configuring a dedicated reply queue**, it checks whether the broker supports Direct Reply-To; if supported, the library normally **uses Direct Reply-To by default**.
- When unsupported, the template can fall back to a **temporary reply queue**.
- Do not declare `Queue("amq.rabbitmq.reply-to")` or attach a `@RabbitListener` to the pseudo-queue.
- Since Spring AMQP 2.0, `DirectReplyToMessageListenerContainer` manages and reuses direct-reply consumers instead of creating/cancelling a separate consumer per RPC.
- `RabbitTemplate` **automatically manages correlation** across concurrent calls.
- Using a **fixed reply queue** is a separate design: you must wire a reply listener container or callback appropriately; a plain `RabbitTemplate` will not automatically consume replies from an arbitrarily named queue.

> **Important lifecycle note:** `DirectReplyToMessageListenerContainer` is an internal mechanism for `RabbitTemplate` RPC replies. Do not confuse it with a business `@RabbitListener` continuously consuming a request queue; nor should you create a consumer on `amq.rabbitmq.reply-to` with Spring Boot `simple.auto-startup` expecting `RabbitTemplate` to synchronize with it.

### Practical selection rules

| RabbitTemplate config | Reply path typically used |
| --- | --- |
| No `replyQueue` / `replyAddress` set, server supports it | Direct Reply-To |
| No `replyQueue` set, server does not support it | Temporary reply queue fallback |
| `setUseTemporaryReplyQueues(true)` | Temporary exclusive/auto-delete queue per request |
| `setReplyAddress("named.reply.queue")` + reply listener wiring | Named/fixed reply queue |
| `setUseDirectReplyToContainer(false)` | Still Direct Reply-To, using legacy per-request consumers; **does not switch to a durable reply queue** |

`setUseTemporaryReplyQueues(true)` is ignored if `replyAddress` is set. `RabbitTemplate`'s decision to use Direct Reply-To is evaluated **on the first request sent**; avoid changing reply mode configuration after the service has processed RPCs and expecting seamless runtime switching.

## 12. Spring Boot: real request queue, virtual reply path

A basic lab configuration:

```yaml
# application-local.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: rpc_local
    password: local-only
    virtual-host: /rpc-lab
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
      reply-timeout: 3s
      retry:
        enabled: false
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2

app:
  rpc:
    request-queue: rpc.credit.requests
```

In Spring Boot AMQP 0-9-1, `spring.rabbitmq.template.reply-timeout` controls **how long the caller waits for a reply from `sendAndReceive`**. It is not the publisher-confirm timeout, HTTP client socket timeout, or maximum responder transaction duration. The YAML values are **lab examples**, not defaults to copy into production.

In staging/prod, use `spring.rabbitmq.addresses`/TLS/secrets/dedicated vhosts; never commit production credentials. `rpc.credit.requests` must be declared and exist in the right vhost with the proper queue type, durability, and replication policy. **You do not provision a new reply queue for Direct Reply-To.**

### Declaring the request queue only in the lab

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile({"local", "test"})
public class LabRpcTopology {

    @Bean
    Queue labRpcRequestQueue() {
        // Real request queue. Do not create a reply pseudo-queue.
        return QueueBuilder.durable("rpc.credit.requests").build();
    }
}
```

This pattern is suitable only when the application has `RabbitAdmin` with sufficient permissions in lab/test. In production, topology is usually provisioned via IaC or the RabbitMQ Operator with a dedicated configuration service account, granting runtime users only publish/consume rights. A durable queue does not replace publisher confirms or idempotency.

## 13. Explicit `RabbitTemplate` configuration

Spring Boot can auto-create `RabbitTemplate`. If you want explicit control over reply mode and timeout, you can define a template bean using Spring AMQP's `ConnectionFactory`:

```java
package example.rpc;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RpcClientConfiguration {

    @Bean("creditRpcTemplate")
    RabbitTemplate creditRpcTemplate(ConnectionFactory factory) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setReplyTimeout(3_000L);
        template.setUseTemporaryReplyQueues(false);
        template.setUseDirectReplyToContainer(true);
        // Do not setReplyQueue or setReplyAddress:
        // when broker supports it -> Direct Reply-To.
        // Do not manually basicConsume the pseudo-queue with @RabbitListener.
        return template;
    }
}
```

**Configuration warning:** when providing a custom `@Bean RabbitTemplate`, verify whether `spring.rabbitmq.template.*` properties normally applied by Boot auto-configuration still take effect; the code above **sets timeout/mode directly**, but does not configure a message converter, observation, `mandatory`, or a reply error handler. In real services, rely on the appropriate `RabbitTemplateConfigurer`/customizer for your Spring Boot release or configure required properties directly, and verify with an integration test. Do not assume all Boot template settings apply automatically to custom beans.

### No need to manually configure `DirectReplyToMessageListenerContainer`

In the default setup, `RabbitTemplate` creates and manages the reply container as needed. While an RPC is waiting, the container holds the channel tied to the call; this impacts **channel pool capacity**. If the application uses `PooledChannelConnectionFactory` or a bounded channel cache checkout limit, **RPC concurrency × timeout** can cause channel starvation even when the broker request queue is not backed up.

Do not call `setUseDirectReplyToContainer(false)` to "increase durability." It only changes how direct reply consumers are managed (old per-request consumer style), typically increasing churn and overhead; replies remain zero-buffer and at-most-once.

## 14. Spring requester: synchronous request–reply with explicit timeout

`RabbitTemplate.convertSendAndReceive` publishes the request, sets up reply-to/correlation, and waits for the result. Example using `SimpleMessageConverter` with a String payload:

```java
package example.rpc;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public final class CreditRpcClient {
    private final RabbitTemplate template;

    public CreditRpcClient(
            @Qualifier("creditRpcTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public enum Outcome {
        ANSWERED, UNKNOWN
    }

    public record Result(Outcome outcome, String reply) {}

    public Result check(String accountId, UUID operationId) {
        // Input validation, authz, body schema and size caps belong
        // outside this minimal transport example.
        String body = "CHECK|" + accountId;

        try {
            Object response = template.convertSendAndReceive(
                    "", "rpc.credit.requests", body,
                    message -> {
                        message.getMessageProperties().setMessageId(
                                UUID.randomUUID().toString());
                        message.getMessageProperties().setHeader(
                                "x-operation-id", operationId.toString());
                        return message;
                    });

            if (response == null) {
                // Timeout != operation failed.
                return new Result(Outcome.UNKNOWN, null);
            }
            if (!(response instanceof String answer)) {
                throw new IllegalStateException(
                        "Unexpected reply type from RPC server");
            }
            return new Result(Outcome.ANSWERED, answer);
        } catch (AmqpException connectivityOrRouteError) {
            // Classify returned/unroutable and other failures in prod.
            // An attempt may have reached broker before disconnect.
            return new Result(Outcome.UNKNOWN, null);
        }
    }
}
```

The example generates a new `messageId` per attempt, while **`operationId` stays the same across retries**. The Spring template can generate the transport `correlationId` automatically to match replies; application code **should not manually set or copy a completed correlation ID onto a new call** unless using the `userCorrelationId` API properly.

### Why is the `UNKNOWN` outcome intentional?

`RabbitTemplate` returns `null` when `replyTimeout` expires (Spring AMQP docs typically default this to 5 seconds if unchanged). At that point:

- The request may not have been routed.
- The request may still be waiting in the queue.
- The responder may still be computing.
- The responder may **have already committed the business effect** and the reply was lost.
- The reply may arrive late after `RabbitTemplate` cleared the correlation state.

**A timeout is not a `DECLINED` business response.** The caller must return a distinct state like `UNKNOWN/PENDING`, or query status by `operationId` before retrying any operation with side effects.

### When the requester gets an unroutable request

Per Spring AMQP Request/Reply docs, when `mandatory=true` is used, the connection factory enables publisher returns, and no conflicting custom callback is registered, `RabbitTemplate` can throw `AmqpMessageReturnedException` for requests routed to no queue. That signals a **routing/configuration failure**, different from a reply timeout. In production, classify it as `UNROUTABLE_REQUEST` rather than lumping all `AmqpException`s into `UNKNOWN`.

The example above catches generic `AmqpException` to illustrate a conservative contract, **not a complete error-classification implementation**; log reason codes and alert on topology issues rather than hot-retrying.

## 15. Spring responder: returning a value makes Spring send the reply

Spring AMQP's `@RabbitListener` supports request/reply: when a method returns a non-`void` value, the adapter sends it to the **request's `replyTo`** (if present) and handles correlation according to Spring conventions. A fixed `@SendTo` is unnecessary for Direct Reply-To because the requester already supplies `replyTo`.

```java
package example.rpc;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

@Component
public final class CreditRpcResponder {
    private final CreditDecisionStore decisions;

    public CreditRpcResponder(CreditDecisionStore decisions) {
        this.decisions = decisions;
    }

    @RabbitListener(queues = "rpc.credit.requests")
    public String handle(Message request) {
        Object rawOperationId =
                request.getMessageProperties()
                       .getHeaders().get("x-operation-id");
        if (!(rawOperationId instanceof String value)) {
            // Production: classify invalid request and use a
            // bounded rejection/quarantine policy.
            throw new IllegalArgumentException(
                    "Missing operation ID");
        }
        UUID operationId = UUID.fromString(value);
        String body = new String(
                request.getBody(), StandardCharsets.UTF_8);

        // evaluateOnce must be idempotent across redelivery/retry;
        // it returns an already-stored decision on duplicates.
        return decisions.evaluateOnce(operationId, body);
    }

    public interface CreditDecisionStore {
        String evaluateOnce(UUID operationId, String requestBody);
    }
}
```

**Important note on the code:** `CreditDecisionStore` is not built into Spring AMQP; the application must implement business validation, DB transactions, an idempotent ledger, and return the stored decision for the same operation ID. A `String` response is illustrative; production should use a versioned schema and a stable status/error model.

When the listener returns a String, the Spring adapter sends the reply to the `replyTo` address. Do not add another `@RabbitListener` reading replies on `amq.rabbitmq.reply-to`. If a request lacks `replyTo`, you need a default `@SendTo` or a one-way design; **do not send responses to an arbitrary unverified queue**.

### Manual ACK or Spring AUTO?

The example uses Spring `AcknowledgeMode.AUTO` for a synchronous responder: the container ACKs **after the handler completes successfully** per framework policy. That does not turn DB commit + reply publish + request ACK into a distributed transaction. If the response is lost after DB commit, the request may be ACKed and the caller times out; if the handler throws an exception, the request may be redelivered. **Operation idempotency remains mandatory.**

For async listeners returning `CompletableFuture`/`Mono`, Spring AMQP has specific ACK rules; use the appropriate container mode/async completion handling, and **never fire-and-forget** a background task and return `void`, which ACKs the request before business processing finishes.

## 16. Transport correlation vs. business idempotency

`RabbitTemplate` typically generates a correlation identifier per synchronous RPC call and cleans up pending state when the reply arrives or times out. When using a fixed reply queue, the responder must copy the request's `correlationId` onto the reply. With Direct Reply-To, Spring handles this detail.

```text
User action: "approve account A"
operationId = O-500                 (same across all attempts)

Attempt #1:
  correlationId = C-1              (only for pending request #1)
  replyTo = amq.rabbitmq.reply-to
  timeout after 3s -> UNKNOWN

Attempt #2:
  correlationId = C-2              (pending request #2)
  replyTo = new current direct target
  same operationId = O-500

Responder:
  if O-500 not processed -> COMMIT once, store result
  if O-500 already processed -> return stored result, no repeat effect
```

**Correlation ID matches results to the right call; operation ID prevents duplicate business effects.** Never assume one mechanism replaces the other. Responders should not invent arbitrary new reply correlation IDs: they must **preserve the request's correlation** on the corresponding reply or let the Spring adapter do so.

### `RabbitTemplate`'s `useChannelForCorrelation`

Since Spring AMQP 2.3.7, `useChannelForCorrelation` is available. When enabled, the framework can use the channel that sent the request to correlate replies, avoiding the need for the responder to copy correlation IDs in certain scenarios. This is a **Spring transport optimization**; it does not remove the need for a business operation ID and does not make Direct Reply-To replies durable.

Do not enable this option just to strip application-level correlation/tracing completely; if clients in multiple languages interact, maintain an explicit protocol contract.

## 17. Timing of reply publish, request ACK, and duplicate windows

A responder cannot make **DB commit**, **reply publish**, and **request ACK** atomic merely by ordering those three calls. For example:

| Order | Failure window | Consequence |
| --- | --- | --- |
| ACK request → DB commit → reply | Crash after ACK before DB | Can **lose business work** |
| DB commit → ACK request → reply | Crash after ACK before reply | Client times out even though DB committed |
| DB commit → reply → ACK request | Crash after reply before ACK | Request redelivered, possibly two replies |
| Reply → DB commit → ACK request | Crash after reply before DB | Client believes success while effect never committed |

A pragmatic order is **idempotent DB commit → attempt reply → ACK request** (or let the Spring adapter manage reply + container ACK per listener contract), paired with an **outbox/operation ledger** if long-lived results are needed. Still, every ordering has Direct Reply-To's `UNKNOWN` window.

**When a request is a command with side effects**, it is even better to split the contract:

```text
1. Client POST command with operationId.
2. Server atomically records accepted command.
3. Immediate RPC returns ACCEPTED / operationId (best-effort).
4. Client can GET /operations/{operationId} or consume durable event later.
5. Business final result stored in durable ledger.
```

If the reply is lost, the client queries status by `operationId` rather than issuing a new business command.

## 18. Java AMQP 0-9-1 Client: single-channel requester

To observe the wire protocol clearly, use `com.rabbitmq.client` without `RabbitTemplate`. The following pattern intentionally keeps only **one outstanding request per channel** and never shares the channel concurrently across application threads:

```java
package example.rpc;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class JavaDirectReplyToRequester {

    public static String callOnce(
            ConnectionFactory factory,
            UUID operationId,
            String requestBody) throws Exception {

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            String correlationId = UUID.randomUUID().toString();
            CompletableFuture<String> pending =
                    new CompletableFuture<>();

            // Consume before publishing; autoAck=true is required.
            String consumerTag = channel.basicConsume(
                    "amq.rabbitmq.reply-to",
                    true,
                    (tag, delivery) -> {
                        String receivedCorrelation =
                                delivery.getProperties()
                                        .getCorrelationId();
                        if (correlationId.equals(receivedCorrelation)) {
                            pending.complete(
                                    new String(delivery.getBody(),
                                            StandardCharsets.UTF_8));
                        } else {
                            // No way to NACK/requeue a direct reply.
                            System.err.println(
                                    "Unexpected RPC reply correlation");
                        }
                    },
                    tag -> {});

            // This return listener detects an unroutable REQUEST,
            // not whether the responder's direct reply arrived.
            channel.addReturnListener(
                    (code, reason, exchange, routingKey,
                     returnedProps, body) -> {
                        if (returnedProps != null
                                && correlationId.equals(
                                        returnedProps.getCorrelationId())) {
                            pending.completeExceptionally(
                                    new IllegalStateException(
                                            "Request unroutable: "
                                            + code + " " + reason));
                        }
                    });

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .replyTo("amq.rabbitmq.reply-to")
                            .correlationId(correlationId)
                            .messageId(UUID.randomUUID().toString())
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .headers(Map.of(
                                    "x-operation-id",
                                    operationId.toString()))
                            .build();

            // SAME channel used for direct-reply-to consume above.
            channel.basicPublish(
                    "", "rpc.credit.requests", true, props,
                    requestBody.getBytes(StandardCharsets.UTF_8));

            try {
                return pending.get(3, TimeUnit.SECONDS);
            } finally {
                channel.basicCancel(consumerTag);
            }
        }
    }
}
```

**Explicit limitations:** `ConnectionFactory` must be configured with host/port/vhost/TLS/secrets; the real request queue must exist. This example creates a connection per RPC to illustrate the same-channel rule, **not as a production pooling pattern**. `basicConsume(...,true)` applies only to the reply; the responder still manually ACKs requests. If `pending.get` times out, the business outcome is **UNKNOWN**, not NACK. The publisher code does not implement a durable outbox or publisher confirms; production needs them to detect and reconcile requests whose publish outcome is unclear.

### Why not consume on channel A and publish requests on channel B?

```java
// ANTI-PATTERN: do NOT use with AMQP 0-9-1 Direct Reply-To.
Channel replyChannel = connection.createChannel();
replyChannel.basicConsume("amq.rabbitmq.reply-to", true,
        (tag, delivery) -> {}, tag -> {});

Channel publishChannel = connection.createChannel();
publishChannel.basicPublish(
        "", "rpc.credit.requests", false,
        new AMQP.BasicProperties.Builder()
                .replyTo("amq.rabbitmq.reply-to").build(),
        "CHECK".getBytes(StandardCharsets.UTF_8));
```

RabbitMQ requires the requester to use **the same connection and channel** so the broker can bind the pseudo target. When one channel handles multiple concurrent RPCs, the application must ensure channel thread safety and maintain a pending correlation map; using `RabbitTemplate` is usually simpler and less error-prone.

## 19. Java responder: replying to the rewritten address

The responder consumes a **real request queue**, reads the broker-rewritten `replyTo` in the form `amq.rabbitmq.reply-to.<opaque-suffix>`, and publishes the reply to the default exchange `""` with that token as the routing key:

```java
package example.rpc;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class JavaDirectReplyToResponder {
    public interface DecisionStore {
        // Idempotent DB commit/lookup before returning.
        String evaluateOnce(UUID operationId, byte[] requestBody)
                throws Exception;
    }

    public static void serve(
            ConnectionFactory factory,
            DecisionStore decisions) throws Exception {
        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.basicQos(1);
            channel.basicConsume(
                    "rpc.credit.requests",
                    false, // manual ACK for REQUESTS
                    (consumerTag, delivery) -> {
                        long tag = delivery.getEnvelope().getDeliveryTag();
                        String replyTo =
                                delivery.getProperties().getReplyTo();
                        String correlationId =
                                delivery.getProperties().getCorrelationId();
                        Object rawOperationId =
                                delivery.getProperties().getHeaders()
                                        .get("x-operation-id");

                        if (replyTo == null
                                || !replyTo.startsWith(
                                    "amq.rabbitmq.reply-to.")
                                || correlationId == null
                                || rawOperationId == null) {
                            // Lab: hold unacked; supervisor must
                            // reject/quarantine with verified DLX.
                            System.err.println("Invalid RPC metadata");
                            return;
                        }

                        try {
                            UUID operationId = UUID.fromString(
                                    String.valueOf(rawOperationId));
                            String answer = decisions.evaluateOnce(
                                    operationId, delivery.getBody());
                            AMQP.BasicProperties replyProperties =
                                new AMQP.BasicProperties.Builder()
                                    .correlationId(correlationId)
                                    .contentType("text/plain")
                                    .contentEncoding("UTF-8")
                                    .build();

                            channel.basicPublish(
                                    "", replyTo, false,
                                    replyProperties,
                                    answer.getBytes(
                                        StandardCharsets.UTF_8));

                            // Not proof requester received reply.
                            channel.basicAck(tag, false);
                        } catch (Exception failure) {
                            // Production: bounded retry/quarantine
                            // and supervised channel recovery.
                            System.err.println(
                                    "RPC request requires recovery");
                        }
                    },
                    tag -> {});

            // Minimal laboratory lifetime only.
            Thread.currentThread().join();
        }
    }
}
```

**Note:** this example is a skeleton demonstrating routing, not a production server. Leaving an invalid/failed message unacked with `prefetch=1` stalls the consumer; you need supervised channel stop/recreate and durable quarantine/DLX for permanent errors. `Thread.currentThread().join()` only keeps the lab program alive; real applications use managed lifecycles and graceful shutdown. The `evaluateOnce → reply publish → ACK request` sequence still has a window for lost replies or uncertain ACKs. Normal return of `basicPublish` **does not prove the requester read the reply**.

### Spring vs. direct Java Client

| Task | Spring RabbitTemplate | Java Client |
| --- | --- | --- |
| Pseudo-queue consumer | Managed by template/direct reply container | Manual `basicConsume(..., true)` |
| Transport correlation | Template tracks pending calls automatically | Manual future/map by ID |
| Same channel constraint | Coordinated by template | Must enforce manually |
| Responder | `@RabbitListener` with return value | `basicConsume` then `basicPublish` |
| Timeout | `replyTimeout` returns `null` | `Future.get(timeout)` |
| Late reply | Framework error handler/logs | Manual unknown-correlation handling |
| ACK request | Per Spring container ACK mode | `basicAck`/`basicNack` |

## 20. Fixed reply queue: buffered, but requires complete design

If replies **must survive disconnects**, choose a real queue like `rpc.reply.orders-api.instance-42`. Spring docs require that when using a fixed reply queue, you **wire the reply listener container to `RabbitTemplate`**:

```java
package example.rpc;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;

@Configuration(proxyBeanMethods = false)
public class FixedReplyQueueExample {
    private static final String REPLY_QUEUE =
            "rpc.reply.orders-api.instance-42";

    @Bean
    Queue ownReplyQueue() {
        // Lab only; production uses controlled topology/IaC.
        return QueueBuilder.durable(REPLY_QUEUE).build();
    }

    @Bean("fixedReplyRabbitTemplate")
    RabbitTemplate fixedReplyRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template =
                new RabbitTemplate(connectionFactory);
        template.setReplyAddress(REPLY_QUEUE);
        template.setReplyTimeout(5_000L);
        return template;
    }

    @Bean
    SimpleMessageListenerContainer fixedReplyListener(
            ConnectionFactory connectionFactory,
            @Qualifier("fixedReplyRabbitTemplate")
            RabbitTemplate replyTemplate) {
        SimpleMessageListenerContainer listener =
                new SimpleMessageListenerContainer(connectionFactory);
        listener.setQueueNames(REPLY_QUEUE);
        listener.setMessageListener(replyTemplate);
        return listener;
    }
}
```

This is a **wiring illustration**, not a complete durable solution. The reply queue must be dedicated **per requester instance** or backed by a reply router/ownership model. If multiple pods share one queue as competing consumers, a reply for pod A can be delivered to pod B, which **does not hold A's pending future**. A durable queue is also insufficient if the responder sends transient replies, publishers do not confirm, or pending correlation maps are lost on requester restart. You also need queue TTL/DLX, a durable operation registry, stale queue cleanup, and a status replay policy.

## 21. Temporary exclusive queue: the middle ground

Spring's `RabbitTemplate.setUseTemporaryReplyQueues(true)` requests creating a **temporary exclusive auto-delete reply queue** for each request. It provides a real queue to receive replies during a short lifetime, but **cannot be expected to retain data after a requester disconnect**.

| Concern | Temporary reply queue | Direct Reply-To |
| --- | --- | --- |
| Metadata/queue process | Yes, created/deleted per request | No |
| Reply buffer | Yes while the queue exists | No |
| Replies survive disconnect | Typically no due to exclusive/auto-delete | No |
| Consumer ACK | Can be configured per queue semantics | Mandatory autoAck |
| Client churn cost | Higher | Low |
| Suitable for | Legacy clients / needing a temporary queue | Large scale, accepting timeouts/retries |

To avoid queue-per-request overhead while still getting buffering, consider **one dedicated reusable reply queue per requester instance**.

## 22. Timeout is a caller-side deadline, not responder cancellation

Example:

```text
T0    Client publish RPC request.
T0+3s Client replyTimeout expired -> returns null / UNKNOWN.
T0+5s Responder completes business work and tries reply.
       Direct reply may be dropped or ignored as late.
```

`replyTimeout` **does not remove the request from the queue**, does not cancel a running DB transaction, does not roll back side effects, and does not ask the responder to stop. Even if the client has already returned HTTP `504 Gateway Timeout`, the responder may still complete the business operation.

### Three distinct deadlines

| Deadline | Who controls it | Meaning |
| --- | --- | --- |
| Caller `replyTimeout` | Client/`RabbitTemplate` | How long to wait for a reply |
| Request TTL | Broker queue policy / message expiration | How long a queued request is retained before delivery |
| Business execution deadline | Responder/DB/downstream HTTP | How long the work itself is allowed to execute/time out |

Setting request TTL=3s does not mean a request **already delivered to a consumer** will automatically stop after 3s. Once taken off the queue, TTL does not equal cancellation. Likewise, Direct Reply-To replies **have no queue TTL** because there is no queue buffer.

### What must a client retry after timeout decide?

1. If the operation is **read-only with no side effects** and the result can be recomputed, controlled retries are usually acceptable.
2. If the operation has side effects, first **query status by operation ID** if an API/ledger exists.
3. If you must still resend, send with the **same business operation ID**, and optionally a **new correlation ID**.
4. The responder must detect the duplicate operation ID and return the **same committed result** or a `PENDING` status.
5. Enforce a retry budget, exponential backoff/jitter, and circuit breakers; do not fire thousands of retries simultaneously while the broker is recovering.

## 23. Late replies, unknown correlation, and orphan results

`RabbitTemplate` holds pending state to correlate replies with requests. Upon timeout, the pending future can be cleared; a reply arriving late no longer has a waiting caller. With Direct Reply-To, late replies **cannot be NACKed/requeued into the pseudo-queue**.

Spring AMQP provides `RabbitTemplate.setReplyErrorHandler(...)` for reply reception errors (such as late replies or missing correlation) when using `DirectReplyToMessageListenerContainer`:

```java
// Example applied while configuring RabbitTemplate.
template.setReplyErrorHandler(error -> {
    // error is Throwable, often ListenerExecutionFailedException.
    // Bounded metrics/log metadata, not raw sensitive reply body.
    System.err.println("RPC reply handler error type: "
            + error.getClass().getSimpleName());
});
```

This is **not a durable inbox**: if the broker dropped the reply because the requester disconnected, this callback **never sees that reply**. Do not treat how often the reply error handler fires as the total count of lost replies.

### `userCorrelationId` and attempt IDs

By default `RabbitTemplate` may generate its own correlation ID, even if the application passes one. If you enable `setUserCorrelationId(true)` to use caller-supplied IDs, you must ensure **no collisions across in-flight attempts**.

```text
Business operationId = O-400        (stable across retries)

Attempt #1:
   correlationId = C-1
   timeout => UNKNOWN

Attempt #2:
   correlationId = C-2
   same operationId = O-400

Responder:
   evaluateOnce(O-400) => first commit or return stored result.
```

If you reuse `O-400` as the correlation ID for two overlapping attempts, a late reply from #1 can be mistaken for #2 in custom correlation logic. **Separating attempt correlation from business deduplication** is much easier to prove correct.

## 24. Idempotent RPC responder: protecting business side effects

Requirements for a responder with side effects:

- A stable `operationId`, unique within the business scope and independent of connection/channel.
- Validate account/resource/tenant identity and caller permissions; never treat an `operationId` alone as an authorization token.
- Store operation ID + request fingerprint/payload hash + status + final decision **durably**.
- If a duplicate operation ID arrives with the same payload: return the **stored result**.
- If a duplicate operation ID arrives with a different payload: report an integrity/conflict error and do not execute another business effect.
- If the request has external side effects (payments, emails): require downstream idempotency keys or a durable outbox/reconciliation.

### Illustrative PostgreSQL transaction

```sql
CREATE TABLE rpc_operations (
    tenant_id       text NOT NULL,
    operation_id    uuid NOT NULL,
    request_hash    text NOT NULL,
    status          text NOT NULL,
    result_json     jsonb,
    completed_at    timestamptz,
    PRIMARY KEY (tenant_id, operation_id)
);

-- Application transaction pseudocode:
BEGIN;

INSERT INTO rpc_operations
    (tenant_id, operation_id, request_hash, status)
VALUES
    (:tenant, :operation_id, :hash, 'IN_PROGRESS')
ON CONFLICT (tenant_id, operation_id) DO NOTHING;

-- IF insert created new row:
--     execute business DB update inside THIS SAME transaction,
--     UPDATE rpc_operations SET status='DONE', result_json=...
-- ELSE:
--     SELECT existing row; verify request_hash;
--     if DONE -> use stored result; if IN_PROGRESS ->
--         return status PENDING / wait within bounded deadline.

COMMIT;
```

**Concurrency note:** real implementations must check the `INSERT` row count, handle concurrent transaction races properly under PostgreSQL isolation/unique indexes, and never repeat side effects if an operation is already `DONE`. If `IN_PROGRESS` is committed beforehand and a worker crashes, you need an explicit leasing/recovery state machine; the transaction pseudocode above is not a full job scheduler.

### The most critical boundary

If the application sets `rpc_operations.status='DONE'` **before** the business effect commits in another transaction, a duplicate request may be skipped even though the business effect **never happened**. Conversely, if an external payment already charged and the app crashes before recording the operation result, you need a **payment-provider idempotency key** and reconciliation. No Direct Reply-To flag solves either of those cases.

## 25. Bounded concurrency, channel pools, and caller-side backpressure

Every waiting RPC consumes resources: pending correlation state, timeout tasks/futures, connection/channel usage, response decoding, and a blocked thread if using synchronous `convertSendAndReceive`.

Per Spring AMQP docs, `DirectReplyToMessageListenerContainer` **holds a channel for the duration of an in-flight exchange**. If you use a `PooledChannelConnectionFactory` or a bounded channel cache checkout limit, high concurrent RPCs can cause **channel starvation** even when the RabbitMQ request queue is healthy.

A Little's Law estimate:

\[
\operatorname{inflightRPCs}
\approx
\operatorname{arrivalRate}\times\operatorname{meanResponseTime}
\]

For example, 500 RPCs/s with a 2 s mean response time:

\[
500\times2=1000\ \text{in-flight RPCs}
\]

If each RPC holds a channel resource temporarily, **a pool of 100 channels cannot sustain 1,000 concurrent calls without waiting or backpressure**, even though Direct Reply-To has no queue metadata.

### Bulkhead design

```text
HTTP/API ingress
    |
    v
Bounded RPC semaphore / rate limiter
    |
    v
RabbitTemplate.convertSendAndReceive(...)
    |
    +--> response -> release permit
    +--> timeout  -> release permit + mark UNKNOWN
    +--> exception-> release permit + classify
```

**Concurrent call limits must enforce acquisition timeouts and release permits in `finally`.** Do not spawn unbounded `CompletableFuture` instances for every request and mistake that for higher throughput. When unable to accept more RPCs, return a controlled overload error or durably persist a command and return `202 Accepted`.

### Synchronous RPC is not "asynchronous magic"

With Java servlet threads, `convertSendAndReceive` blocks the thread while waiting. If 200 HTTP threads all block waiting 10 seconds for replies, a broker outage can exhaust the API's thread pool. You can use `AsyncRabbitTemplate`/async completion where appropriate, but **you still need a concurrency cap and deadline**. Async does not increase broker capacity or reply reliability.

`AsyncRabbitTemplate` returns a `CompletableFuture` for request/reply, and when using Direct Reply-To it also relies on a reply listener container; do not choose it expecting "more reliable ACKs."

## 26. Securing `replyTo` and response payloads

A request arriving at a responder can contain a **caller-supplied** `replyTo`. If a responder blindly publishes secrets to any destination, a malicious client (or compromised account) could abuse the responder as an **open reply relay**.

### Safeguards

1. Use **RabbitMQ vhosts + permissions** to restrict exchanges/queues per service identity.
2. Validate caller authorization and request schema before reading sensitive data.
3. If a service **only supports Direct Reply-To**, validate the `amq.rabbitmq.reply-to.<opaque-suffix>` pattern; disallow arbitrary exchanges/routing keys.
4. If supporting named reply queues, enforce an **allowlist/routing contract**, never letting callers specify an "arbitrary queue" to exfiltrate PII.
5. Never treat `correlationId`, `messageId`, `operationId`, or a `replyTo` token as authentication proof.
6. Use TLS for AMQP connections, least-privilege credentials, and credential rotation.
7. Enforce payload size/schema validation and timeouts/rate limits to prevent RPC abuse as internal DDoS.
8. Never log full reply bodies, raw auth headers, PII, or credentials in error handlers or tracing.
9. Enforce explicit request/reply content types and schema versions, handling deserialization failures safely.

**Distinguish routing contracts from consumer identity:** `replyTo` tells the broker where to route the result within the vhost, not who is authorized to read the data. For confidential data, the responder must authenticate the **requester/tenant context** and enforce data access rules.

### Vhosts and multi-tenancy

A broker-generated Direct Reply-To token does not let a client automatically read queues in another vhost. However, a responder with broad write permissions in a vhost can still be tricked into publishing to unintended destinations if the application blindly trusts `replyTo`. Restrict broker permissions and validate application-level routing.

## 27. Metrics: no reply queue to inspect backlog

Direct Reply-To pseudo-queues **do not appear** in the Management UI queues list or `rabbitmqctl list_queues`. RabbitMQ 4.4 exposes global Prometheus counters, for example:

```text
rabbitmq_global_messages_delivered_total{
  protocol="amqp091",
  queue_type="rabbit_volatile_queue"
}

rabbitmq_global_messages_dead_lettered_maxlen_total{
  queue_type="rabbit_volatile_queue",
  dead_letter_strategy="disabled"
}
```

The counter name `dead_lettered_maxlen_total` looks like a queue max-length metric, yet RabbitMQ documentation uses it to illustrate **dropped Direct Reply-To replies**. Read the labels and version docs carefully; do not misinterpret it as "a real DLQ exists." These counters are **global**, cannot correlate back to individual request IDs, and do not capture all **application timeouts**.

### Application telemetry you must instrument yourself

| Metric | How it is used |
| --- | --- |
| `rpc_requests_submitted_total` | Number of attempts sent to RabbitMQ |
| `rpc_requests_unroutable_total` | Requests failing with `basic.return`/routing error |
| `rpc_replies_received_total` | Replies received and correlated by the caller |
| `rpc_reply_timeout_total` | Caller deadline expirations |
| `rpc_reply_late_or_unmatched_total` | Replies received by the framework that matched no pending call |
| `rpc_pending_requests` | Current in-flight RPC futures/channels |
| `rpc_request_duration_seconds` | p50/p95/p99 caller-to-result latency, including timeouts |
| `rpc_responder_processing_seconds` | Business processing duration at the responder |
| `rpc_operation_deduplicated_total` | Attempts recognized as the same business operation |
| `rpc_operation_unknown_total` | Operations requiring status query/reconciliation |
| `rpc_response_payload_bytes` | Reply size, avoiding large payloads over zero-buffer paths |
| `rpc_request_queue_ready_unacked` | Broker: request backlog, not reply backlog |
| `rpc_retry_attempts_total` | Extra load coming from retries and recovery |

The `rpc_*` names are **suggested instrumentation names**, not built-in RabbitMQ Prometheus metrics. Do not put `operationId`/`correlationId` in high-cardinality metric labels; use audit DBs/tracing with retention instead. Record protocol, RabbitMQ release, connection state, and request/reply types to separate configuration bugs from volatile reply drops.

## 28. Capacity scenario: many replies converging on one requester

Because Direct Reply-To has no reply-side queue buffer, **a requester slow at reading replies** risks dropping results. Simply raising `prefetch` on the request queue does not fix this: `prefetch` on the responder controls inbound request deliveries, **it creates no buffer for direct replies**.

Example:

```text
Requester A:
   1,000 outstanding RPC attempts
   responder replies arrive in short burst
   A has one constrained connection/channel/consumer path

Potential outcomes:
   - pending futures accumulate
   - caller timeouts rise
   - channel pool exhaustion
   - volatile replies dropped if requester cannot receive
```

RabbitMQ recommends **avoiding Direct Reply-To when a single requester needs high reply throughput (hundreds+ replies/s)** and cannot immediately receive/decode them. A real queue can buffer and provide consumer ACK/retry under slowness, though it still requires backlog and disk capacity planning.

### Four budgets to monitor

1. **Requests in flight:** number of pending calls and deadlines.
2. **Channels/connections:** channel pool checkout wait, callbacks, network throughput.
3. **Reply processing:** decoding, JSON parsing, business callback latency.
4. **Server/queue:** request queue ready/unacked counts and responder throughput.

Increasing thread/channel counts without bounding producer request rates just moves the bottleneck to memory or the responder DB. Scaling concurrency must go hand in hand with **bulkheads, timeouts, rate limiting, and overload responses**.

## 29. Runbook: frequent client timeouts

### Diagnostic steps

1. Record correlation/operation IDs, request attempt time, `replyTimeout`, and response size (no PII in logs).
2. Verify **requests routed** to the intended exchange/queue/vhost (publisher returns/confirms).
3. Check `rpc.credit.requests` ready/unacked counts, responder consumer count, and business processing p95/p99.
4. Inspect requester connections/channels for disconnects, timeouts, or channel pool exhaustion.
5. Confirm Direct Reply-To is actually active rather than a fixed reply queue or temporary fallback.
6. Check late/unmatched replies in Spring's `replyErrorHandler` and global `rabbit_volatile_queue` counters if exposed by your version.
7. If the responder already committed, use the **operation ledger** to retrieve the outcome; **do not issue a new operation**.
8. If capacity is lacking, rate-limit requests at the caller or scale responder capacity safely; do not blindly raise timeouts indefinitely.

### Cause matrix

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Request queue ready grows | Slow responder / no consumers | Scale/optimize responder, avoid retry storms |
| Request queue unacked stays high | Slow downstream DB/API | Timeouts, idempotency, bounded work |
| Request queue empty, operation DONE, client times out | Reply dropped/late/connection lost | Query status, retry with same operation ID if needed |
| `basic.return` on request | Wrong exchange/binding/vhost | Fix topology; do not retry misrouted data |
| Client channel pool exhausted | Large RPC concurrency × timeout | Apply bulkhead, size channel capacity appropriately |
| Many unmatched replies | Correlation protocol mismatch/late replies | Verify correlation ID copying and template settings |
| Responder logs reply publish success, client gets nothing | Direct path zero-buffer/disconnect | Expected failure mode; use a real reply queue if unacceptable |
| P99 spikes on single-requester bursts | Direct path has no buffer | Throttle bursts or use a real reply queue |

### Wrong "fixes"

- Never set `replyTimeout=0`/wait forever as a fix: it can exhaust pending calls and channel resources.
- Never increase `spring.rabbitmq.listener.simple.prefetch` indefinitely to "push replies back faster" if the bottleneck is on the requester.
- Never manually declare a queue named `amq.rabbitmq.reply-to` hoping to retain replies.
- Never rely on `mandatory=true` in the responder to claim the requester received the reply.
- Never reset the broker cluster or purge the request queue just because callers timed out.
- Never retry payment commands while changing `operationId` each time.

## 30. Runbook: replies have wrong or missing correlation IDs

**Common causes:** the responder generates a fresh correlation ID, the request uses a mismatched header/property, `RabbitTemplate` `userCorrelationId` settings conflict with assumptions, two attempts reuse the same ID, or a message converter strips properties.

Procedure:

1. Inspect AMQP `correlationId` properties on both request and reply in a **safe trace**.
2. Confirm the responder uses the **request's correlation ID** on the corresponding reply.
3. If Spring `@RabbitListener` returns a value, let the adapter send the reply rather than manually publishing a second reply.
4. Check `setUseChannelForCorrelation(...)` and your Spring version if correlation behaves unexpectedly.
5. Track late/unmatched counts; never let an unknown reply break other pending requests.
6. Separate business operation IDs from attempt correlation IDs.

**Never "fix" this by disabling correlation checks.** Under concurrent RPCs, skipping correlation can return one user's sensitive data to another request.

## 31. Runbook: Direct Reply-To does not "show a queue" in RabbitMQ UI

This is **normal expected behavior**. `amq.rabbitmq.reply-to` is not an ordinary queue, so:

```bash
# Lab operator commands; do not use to modify queues.
rabbitmqctl list_queues -p /rpc-lab name messages_ready consumers

# The pseudo reply target will not appear in this list.
```

To verify Direct Reply-To:

1. Note your RabbitMQ server protocol and Spring AMQP client release.
2. Confirm `RabbitTemplate` has no fixed `replyQueue`/`replyAddress`.
3. Inspect Spring debug logs/metrics for the reply container if needed, without printing secrets.
4. Check RabbitMQ global metrics tagged `queue_type="rabbit_volatile_queue"`.
5. Run a synthetic request/reply and verify successful correlation.

**Do not declare a real queue with the pseudo-address name.** That creates no buffer for Direct Reply-To and can cause errors or mask real issues.

## 32. Runbook: increasing reply reliability when business requirements change

When a product shifts from "ephemeral hint" to "decision must be recoverable after client restart":

1. Clarify **business invariants**: can a reply be lost, how long must the answer remain accessible, and what is the deadline?
2. Add a durable operation result store in the responder; let callers query by `operationId`.
3. If broker-delivered results are still needed, provision a **real reply queue** with per-requester-instance ownership or a centralized reply router.
4. Configure reply message persistence, publisher confirms, and reply consumer manual ACK/idempotency aligned with RPO.
5. Ensure pending correlation/operation state survives requester restarts.
6. Test broker/reply queue disconnects, delayed replies, replay, and TTL/DLX/overflow.
7. Canary-roll out from Direct Reply-To to the fixed reply path while watching latency, queue metadata, and consumer load.
8. Maintain backward compatibility during migrations if legacy clients still use Direct Reply-To.

**Switching to a real reply queue alone** is insufficient for business correctness if the client loses pending correlation state or the server handles duplicate commands unsafely.

## 33. AMQP 0-9-1 and AMQP 1.0: similar name, different APIs

RabbitMQ 4.4 supports Direct Reply-To for both AMQP 0-9-1 and AMQP 1.0, including some cross-protocol scenarios. However, do not copy code directly across protocols:

| Aspect | AMQP 0-9-1 | AMQP 1.0 |
| --- | --- | --- |
| Requester receiving replies | `basic.consume("amq.rabbitmq.reply-to", autoAck=true)` | Attach receiver link with volatile-queue capability |
| Reply address | `amq.rabbitmq.reply-to.<suffix>` after rewrite | Broker returns pseudo-address on attach |
| Requester link scope | Connection + **same channel** | **Same connection/session** hosting the link |
| Settlement | Direct replies are not ACKed | Replies are settled; nowhere to requeue |
| Flow control | Consumer prefetch does not create a reply buffer | Link credit / incoming window can cause replies to drop |
| Spring API in this lesson | `RabbitTemplate` AMQP 0-9-1 | Different AMQP 1.0 client/API |

Do not extrapolate AMQP 1.0 code from `spring.rabbitmq.*` (AMQP 0-9-1) or `com.rabbitmq.client.Channel`. If using RabbitMQ's newer AMQP 1.0 support, read [Usage in AMQP 1.0](https://www.rabbitmq.com/docs/direct-reply-to#usage-in-amqp-10) and implement proper settlement and link credit.

## 34. Measurement limits and how to read SLOs

An RPC caller might record:

```text
submitted_attempts = 10000
received_replies   = 9800
timeouts           = 200
responder_commits  = 9990
```

**These illustrative numbers do not mean the 200 timeouts were 200 business failures.** Reconcile by unique operation IDs:

- Are there operations unrouted or still queued?
- Are there operations that are DONE whose direct replies were dropped?
- Did retries create duplicate attempts for a single business commit?
- Were there response conversion errors or expired deadlines?

KPIs should include **RPC response success rate**, **operation completion rate**, **duplicate business effects**, **timeout/UNKNOWN reconciliation**, and **end-to-end latency**; never use `reply received / requests submitted` as the sole metric.

### Suggested business states

| State | Meaning |
| --- | --- |
| `RECEIVED` | Request sent by caller, broker outcome not yet certain |
| `ACCEPTED` | Responder persisted the operation command |
| `IN_PROGRESS` | Currently processing |
| `DONE` | Business result committed and queryable |
| `FAILED_FINAL` | Permanent business failure recorded |
| `UNKNOWN` | Caller does not know the outcome; needs query/reconciliation |

These states are a **suggested application contract**, not states automatically managed by RabbitMQ. `UNKNOWN` can transition to `DONE` after querying the operation ledger; never automatically transition `UNKNOWN` to `FAILED` just because of a reply timeout.

## 35. Spring AMQP integration testing with Testcontainers

Unit tests mocking `RabbitTemplate` verify arguments passed by the caller, but **do not validate** Direct Reply-To on the broker, message property rewriting, or timeouts/late responses. Integration tests should use a dedicated RabbitMQ container, a real request queue, and a responder returning values.

### Happy-path RPC test

```java
package example.rpc;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@SpringBootTest(classes = RpcDirectReplyToIT.TestApp.class)
class RpcDirectReplyToIT {

    @Container
    static RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4.4-management");

    @DynamicPropertySource
    static void rabbitConnection(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                rabbit::getAdminPassword);
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableRabbit
    static class TestApp {
        @Bean
        Queue rpcRequestQueue() {
            return QueueBuilder.durable(
                    "rpc.lab.requests").build();
        }

        @Bean
        EchoResponder responder() {
            return new EchoResponder();
        }
    }

    static class EchoResponder {
        @RabbitListener(queues = "rpc.lab.requests")
        public String reply(String input) {
            return "ACK:" + input;
        }
    }

    @Autowired RabbitTemplate template;

    @Test
    void receivesDirectReplyWithoutDeclaringReplyQueue() {
        Object response = template.convertSendAndReceive(
                "", "rpc.lab.requests", "E100");
        assertEquals("ACK:E100", response);
    }
}
```

**Limitations:** this test assumes compatible RabbitMQ container and Spring Boot/AMQP dependency versions, a working Docker runtime, Testcontainers credentials, and a `TestApp` without competing RPC listeners. It verifies the request/reply happy path, **not zero-buffer drops under disconnects**, since there is no fault injection. `@DynamicPropertySource` host/port will **not override** a lingering `spring.rabbitmq.addresses` setting at runtime because `addresses` takes precedence over host/port; CI must isolate configuration.

If your environment lacks the `4.4-management` image tag, pin an **approved RabbitMQ release** and note the version in your test report. Never point tests at a staging host when Docker is unavailable.

### Measuring real Direct Reply-To

After the test runs:

1. Verify `rpc.lab.requests` exists and has the expected listener.
2. Observe that **no `amq.rabbitmq.reply-to` queue appears** in the queue list.
3. If the Prometheus plugin is enabled and accessible, inspect `rabbit_volatile_queue` counters.
4. Run a Java Client Direct Reply-To requester like section 18 to verify the same-channel rule at the protocol level.
5. For failure tests, capture timestamps, correlation IDs, and the business operation ledger.

Do not use "there is no reply queue, so the test passed" as the sole assertion; a request might never have been sent or a response might never have returned, and there would still be no reply queue.

### Testing the UNKNOWN outcome after timeout

Build a latched responder: it receives the request and **waits** until the caller's deadline expires; then it commits the business result and sends the reply. Verify:

- `RabbitTemplate` returns `null` on timeout.
- The responder can still commit the operation when the latch is released.
- Querying `operationId` shows `DONE`; resending does not apply the side effect a second time.
- The late reply is not matched to a new pending request simply because the client name matches.
- Check drops/late responses only via metrics and ID logs; if timing prevents capturing the event, mark the test **INCONCLUSIVE** rather than assuming the broker dropped it.

## 36. Scenario-based lab exercises

Each lab uses synthetic events and an isolated broker/vhost; verify the **real request queue**, AMQP 0-9-1 protocol, client/server versions, producer confirm/return policy, and end-to-end operation ledger. Never break a production cluster to test timeouts.

### Lab A — RPC with temporary reply queue

1. Deploy a request queue `rpc.lab.requests` and a requester using an exclusive auto-delete reply queue.
2. Create one queue per request, recording queue creation/deletion overhead and latency.
3. Run N requests with a persistent connection and again with a new connection per call.
4. **PASS:** explain metadata and queue-process overhead rather than measuring only request processing time.

### Lab B — Direct Reply-To happy path

1. Use Java Client `basicConsume("amq.rabbitmq.reply-to",true)`.
2. From the exact same channel, publish a request with `replyTo` and correlation ID.
3. Responder reads rewritten `replyTo`, publishes via default exchange, and copies correlation.
4. **PASS:** caller receives the matching reply with no real reply queue created.

### Lab C — Violating the same-channel rule

1. In an isolated lab, consume the pseudo-queue on channel A.
2. Publish a request on channel B of the same connection.
3. Record channel/protocol behavior, errors, and observed replies (do not assume identical behavior across all versions).
4. Fix by publishing from channel A.
5. **PASS:** state the same-connection/channel constraint and demonstrate it on your running version.

### Lab D — Direct reply requires autoAck

1. Try `basicConsume("amq.rabbitmq.reply-to",false,...)` in the lab.
2. Observe the server/channel error for your RabbitMQ release.
3. Switch to `autoAck=true` and rerun request/reply.
4. **PASS:** explain why there is no broker redelivery or consumer ACK for direct replies.

### Lab E — Pseudo-queue has no metadata

1. Open 100–1,000 synthetic clients within lab limits using Direct Reply-To.
2. Inspect `rabbitmqctl list_queues`/Management queues.
3. Measure global volatile counters instead of queue counts.
4. **PASS:** do not attempt to declare or purge `amq.rabbitmq.reply-to`.

### Lab F — Connection lost while responder is processing

1. Client sends `operationId=O900`; responder pauses at a latch before replying.
2. Client closes its connection/channel.
3. Responder commits the ledger and publishes the reply to the old token.
4. Client reconnects and queries status by `O900`.
5. **PASS:** operation is `DONE` despite lost reply; retry does not repeat side effects.

### Lab G — `mandatory=true` on reply is not delivery proof

1. Enable `mandatory=true` in the responder only in the lab environment.
2. Disconnect the requester before the reply is sent.
3. Record the responder's return listener and publisher confirm for the **exact RabbitMQ patch version**.
4. **PASS:** do not claim the requester received the reply just because `basic.return` did not fire; explain RabbitMQ 4.4 semantics.

### Lab H — Spring `RabbitTemplate` default Direct Reply-To

1. Use `RabbitTemplate.convertSendAndReceive` without setting a fixed reply queue.
2. Provide a `@RabbitListener` responder returning a String.
3. Record `replyTimeout`, correlation, received reply, and queue metadata.
4. **PASS:** no separate reply listener configured on the pseudo-target.

### Lab I — Fallback and temporary queues

1. In a test app, enable `setUseTemporaryReplyQueues(true)` before the first request.
2. Send a synthetic request and observe the temporary reply queue.
3. Run another pass with default Direct Reply-To.
4. Compare queue churn and response latency.
5. **PASS:** distinguish temporary queues from `setUseDirectReplyToContainer(false)` (which is still Direct Reply-To).

### Lab J — Fixed reply queue per requester instance

1. Provision two reply queues `rpc.reply.A` and `rpc.reply.B` in the lab vhost.
2. Give each requester its own `RabbitTemplate.setReplyAddress` and reply listener.
3. Send concurrent requests and verify replies reach the right requester.
4. **PASS:** do not share one queue where competing consumers steal each other's replies.

### Lab K — Shared reply queue anti-pattern

1. In the lab only, configure two requesters A and B with the same fixed reply queue.
2. Send concurrent RPCs; log the correlation IDs of consumed replies.
3. Observe replies being delivered to the wrong consumer.
4. Fix using separate queues or a centralized reply router backed by a durable correlation registry.
5. **PASS:** never claim `correlationId` causes RabbitMQ to route to the right consumer.

### Lab L — Timeout does not mean business failure

1. Have the responder sleep/latch longer than `replyTimeout` in the lab.
2. Requester receives `null`/`UNKNOWN`.
3. Once the responder commits, query the ledger by operation ID.
4. Retry with the same operation ID and a different correlation ID.
5. **PASS:** business side-effect count = 1.

### Lab M — Late reply does not match another attempt

1. Issue attempt #1 with correlation ID C1 and a short timeout.
2. Send attempt #2 with C2 and the same operation ID.
3. Release reply C1 after timeout, followed by reply C2.
4. Observe `replyErrorHandler` and pending correlation state.
5. **PASS:** caller #2 never accepts reply #1 as the fresh result.

### Lab N — Responder crashes between reply and request ACK

1. Use a durable request queue, manual consumer ACK, and a synthetic ledger.
2. Commit the operation, publish the reply, and terminate the responder **before ACKing the request**.
3. Start another responder; the request may be redelivered.
4. Responder deduplicates by operation ID and returns the stored result.
5. **PASS:** physical requests/replies may repeat, while the business effect is applied once.

### Lab O — Channel pool exhaustion under RPC bursts

1. Hold a number of high-latency concurrent RPCs in the lab app.
2. Cap channel pool size and checkout timeout in the test config.
3. Measure pending RPCs, blocked callers, p99, timeouts, and heap.
4. Apply a bounded semaphore/bulkhead and compare.
5. **PASS:** overload is controlled without unbounded accumulation of futures/threads.

### Lab P — Single requester with high reply throughput

1. Send replies to a slow-processing requester with stop conditions.
2. Compare Direct Reply-To against a named classic reply queue.
3. Measure reply success, p99 latency, drops, queue backlog, and consumer lag.
4. **PASS:** choose the reply path based on SLO/throughput and buffering needs rather than peak msg/s alone.

### Lab Q — Authorization and `replyTo` validation

1. Build a responder returning synthetic mock sensitive data.
2. Send an unexpected `replyTo` or a queue outside the allowlist.
3. Verify the input is rejected/quarantined per policy without publishing arbitrarily.
4. **PASS:** never use `correlationId` or `replyTo` as an authentication token.

### Lab R — Rollover when requester loses connection

1. Create N operations with unique IDs and pending correlations.
2. Kill the requester container in the staging lab while N responses are still pending.
3. Restart the requester; measure lost in-memory pending state and ability to query durable operation status.
4. **PASS:** the client does not assume the broker kept direct replies across reconnects.

### Lab S — Observing `rabbit_volatile_queue` metrics

1. Enable the exporter/Prometheus plugin in the lab.
2. Record global delivered/dropped counters if exposed by your release.
3. Generate successful direct replies and controlled disconnect errors.
4. Compare against client timeouts and the operation ledger.
5. **PASS:** do not equate global counters with per-eventId tracking or a per-queue dashboard.

### Lab T — Designing an alternative to synchronous RPC

1. Frame a "ticket booking / payment charge" scenario requiring recovery after 30 minutes.
2. Design a command queue + durable operation store + status query or event-based completion.
3. Compare Direct Reply-To returning only `ACCEPTED` (best-effort) with a durable reply queue.
4. **PASS:** there is a way to learn the operation is `DONE` even if a direct reply is lost; no double charge on retries.

## 37. Post-lab report template

```text
RUN_ID:                       <uuid>
RABBITMQ_RELEASE:             <exact>
SPRING_AMQP_VERSION:          <exact>
PROTOCOL:                     AMQP 0-9-1
REQUEST_QUEUE:                rpc.lab.requests
REPLY_MODE:                   DIRECT_REPLY_TO | TEMP_QUEUE | FIXED_QUEUE
REQUESTER_COUNT:              <measured>
RESPONDER_COUNT:              <measured>
REQUEST_ATTEMPTS:             <measured>
UNIQUE_OPERATION_IDS:         <measured>
CONFIRMED_ROUTED_REQUESTS:    <measured>
REQUEST_RETURNS:              <measured>
REPLIES_RECEIVED:             <measured>
RPC_TIMEOUTS:                 <measured>
LATE_UNMATCHED_REPLIES:       <measured>
VOLATILE_REPLY_DROPS:         <metric if available>
OPERATION_DONE_COUNT:         <measured>
DUPLICATE_BUSINESS_EFFECTS:   <measured>
RPC_P99_DURATION_MS:          <measured>
MAX_PENDING_RPCS:             <measured>
CHANNEL_POOL_WAITS:           <measured>
CLIENT_DISCONNECTS:           <measured>
RESULT:                       PASS | FAIL | INCONCLUSIVE
EVIDENCE:                     logs, tracing, DB, broker metrics
```

**PASS** if the RPC meets the chosen contract: accepting reply loss when Direct Reply-To is used for queries with safe retries/status lookup, or providing a durable reply path when replies must not be lost. **FAIL** if duplicate business effects occur, mandatory operations are lost unrecoverably, or required SLOs are violated. **INCONCLUSIVE** if it is unverified whether the client actually used Direct Reply-To, the operation ID ledger is missing, or the injected failure mode was not confirmed.

## 38. Self-check questions

1. What hops make up a RabbitMQ request/reply exchange, and what is a reply queue normally used for?
2. Why can creating an exclusive queue **per request** cost more metadata work than sending the reply?
3. What is the difference between a reusable per-client reply queue and Direct Reply-To?
4. Is `amq.rabbitmq.reply-to` a real queue that can be declared or made durable?
5. What characteristics does RabbitMQ 4.4 use to describe `rabbit_volatile_queue`?
6. Does "Direct" mean the responder opens a direct TCP connection to the requester?
7. When publishing a request, what value does the requester put in `replyTo`?
8. Why does the responder see `amq.rabbitmq.reply-to.<opaque-suffix>` instead of just the pseudo-queue name?
9. Which exchange and routing key must the responder use to publish the reply in AMQP 0-9-1?
10. Which consumer ACK mode do Direct Reply-To replies use?
11. Why does calling `basicAck` on a Direct Reply-To reply not increase reliability?
12. Which two actions must a requester perform on the **same channel**?
13. How many Direct Reply-To consumers are allowed on a single AMQP channel?
14. Why shouldn't a Java Client `Channel` be used concurrently across arbitrary threads?
15. If the requester disconnects before the responder sends the reply, does the broker retain the response until reconnect?
16. Does `at-most-once reply` guarantee each operation executes exactly once?
17. Do a durable request queue and publisher confirms make direct replies durable?
18. If the responder committed to the DB while the requester timed out, could the business operation have succeeded?
19. How does RabbitMQ 4.4 handle a responder's `mandatory=true` with a Direct Reply-To token?
20. Why does the absence of `basic.return` on a reply not prove the caller received the response?
21. Is a publisher confirm ACK on the reply path equivalent to the client receiving and decoding the reply?
22. In which situations should you avoid Direct Reply-To from the design phase?
23. Why does RabbitMQ recommend avoiding Direct Reply-To for high reply throughput to **a single requester**?
24. Why can a long-lived classic reply queue perform nearly as efficiently as Direct Reply-To for some workloads?
25. When is a temporary exclusive reply queue preferable to Direct Reply-To?
26. Does a temporary exclusive auto-delete queue guarantee replies survive disconnects?
27. If a fixed reply queue is shared by two requester pods, who can receive the wrong reply?
28. Which reply path does Spring `RabbitTemplate` use when the broker supports Direct Reply-To and no reply queue is configured?
29. What overhead does Spring AMQP's `DirectReplyToMessageListenerContainer` reduce?
30. Does `setUseDirectReplyToContainer(false)` switch replies to a durable queue?
31. How does `setUseTemporaryReplyQueues(true)` change the reply path?
32. Why shouldn't you attach a `@RabbitListener` to `amq.rabbitmq.reply-to` when using `RabbitTemplate`?
33. What does `RabbitTemplate.convertSendAndReceive` return when `replyTimeout` expires?
34. Roughly what is the default reply timeout in Spring AMQP documentation?
35. Does `replyTimeout` automatically cancel the responder's DB transaction?
36. Can request TTL automatically roll back a request already received by a consumer?
37. For async RPC in Spring, does `AsyncRabbitTemplate` make replies better buffered or more durable?
38. Why can `DirectReplyToMessageListenerContainer` holding a channel for an in-flight RPC cause pool exhaustion?
39. Using Little's Law, with 500 RPC/s and a 2s mean response time, roughly how many in-flight calls exist?
40. How does `correlationId` differ from `operationId`?
41. When retrying an operation after a timeout, which field should remain stable?
42. Why should you generate a new correlation ID when retrying a request attempt?
43. With `setUserCorrelationId(true)`, what must you watch out for when many requests run concurrently?
44. How does a Spring `@RabbitListener` with a return value choose the reply address when the request has `replyTo`?
45. What consequence can occur if a responder invents a new reply correlation ID?
46. Why is a fixed `@SendTo` unnecessary for Direct Reply-To when the request already carries a valid `replyTo`?
47. Is `RabbitTemplate` returning `null` enough to conclude the operation failed?
48. If a reply arrives after timeout, which hook can Spring invoke to report the error?
49. Why does `setReplyErrorHandler(...)` not replace a durable reply queue?
50. Why can a transaction writing a `processed` marker **before** applying the business effect in another transaction lose business work?
51. For an external payment provider outside the DB, is a unique operation ID in the DB enough to prevent double charges?
52. If a client supplies an arbitrary `replyTo`, how could the responder be abused?
53. Can `correlationId` or a `replyTo` token be used to authenticate a user/tenant?
54. Does Direct Reply-To appear in `rabbitmqctl list_queues` and the Management queues view?
55. Which global metrics help observe delivered/dropped replies for `rabbit_volatile_queue`?
56. Why can't global metrics replace operation ID reconciliation?
57. If the request queue `ready` count grows while clients time out, which side should you investigate first?
58. If the request queue is empty and the operation is `DONE` while the reply timed out, how should it be handled?
59. Does Direct Reply-To for AMQP 1.0 share the same channel/ACK API as AMQP 0-9-1?
60. What conditions are required for a Direct Reply-To test to be **PASS**, and when must it be marked **INCONCLUSIVE**?

## 39. Official references

- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): architecture, motivation, limitations, `rabbit_volatile_queue`, metric counters, and AMQP 0-9-1/AMQP 1.0 requirements.
- [RabbitMQ — Direct Reply-To, AMQP 0.9.1](https://www.rabbitmq.com/docs/direct-reply-to#usage-in-amqp-091): `basic.consume` autoAck, same channel/connection, pseudo-target rewrite, and default exchange.
- [RabbitMQ — Direct Reply-To Caveats](https://www.rabbitmq.com/docs/direct-reply-to#amqp-091-caveats-and-limitations): at-most-once/no buffer, `mandatory` behavior, and one consumer per channel.
- [RabbitMQ — RPC Tutorial 6 (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java): basic request/reply, `replyTo`, correlation ID, client duplicate reply handling, and server restart races.
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts): exchanges, queues, bindings, delivery model, and properties.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK scope, consumer delivery tags, publisher confirms, and guarantee limits.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failures, request retries, duplicate delivery, and idempotency.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete queues, buffering, and queue lifecycle.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): capabilities and trade-offs of classic reply queues.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): isolation/permissions and topology scope.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): `configure/write/read` permissions, principals, and authz.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): Management/Prometheus metrics, global vs. queue-level, memory/network alarms.
- [RabbitMQ Java Client — API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connections/channels, thread safety, automatic recovery, and publisher/consumer code.
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `RabbitTemplate`, `DirectReplyToMessageListenerContainer`, reply timeouts, temporary/fixed queues, correlation, and error handler.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): convert/send/receive, message conversion, publisher returns/confirm integration.
- [Spring AMQP — Reply Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html): `@RabbitListener` return values, `replyTo`, `@SendTo`, and reply correlation.
- [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): async ACK/NACK/completion semantics.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): request consumer ACK/prefetch/retry, contrasting with direct reply noAck.
- [Spring Boot — AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ auto-configuration and `RabbitTemplate`/Listener support.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.template.reply-timeout`, connections, publisher returns, and AMQP 0-9-1 properties.
- [Testcontainers — RabbitMQ](https://java.testcontainers.org/modules/rabbitmq/): ephemeral RabbitMQ broker for integration tests.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): atomic business effects and operation ledgers.

**Version note:** RabbitMQ 4.4 and Spring AMQP 4.2 documentation form the basis of the behaviors presented here; older releases may describe `mandatory` differently or use different client reply container APIs. In design reviews and bug reports, always record the **exact RabbitMQ broker patch version, Java Client/Spring AMQP version, protocol, and network scenario**. When testing reply loss, never extrapolate semantics from documentation of a version you are not running.

## 40. Key takeaways

**Direct Reply-To is a mechanism for returning results without going through a regular reply queue.** Requests can still go into a durable request queue; the AMQP 0-9-1 requester consumes `amq.rabbitmq.reply-to` with `autoAck=true` and publishes requests **on the same channel**, while the broker rewrites `replyTo` to an opaque token. The responder publishes via the default exchange to that token; the broker routes the reply directly between channels without creating queue metadata or a reply buffer.

**Less metadata overhead means accepting a specific kind of data loss.** Direct Reply-To is **non-durable, zero-buffer, and at-most-once**: if the requester disconnects, reads too slowly, or suffers a network drop, replies can be lost. RabbitMQ 4.4 does not guarantee `mandatory=true` returns a reply when the requester vanishes; responder publisher confirms also do not prove the requester read it. Do not look for the pseudo-queue in `list_queues` or configure a DLX on it.

**Timeout means UNKNOWN, not business failure.** The request may have been processed and committed by the responder before the reply was lost. For RPCs with side effects, use a **stable operation ID, idempotent responder, durable result store, and status query/reconciliation**. Correlation ID only matches individual responses to pending calls and does not replace business idempotency. Spring `RabbitTemplate` may use Direct Reply-To automatically and return `null` on `replyTimeout`; that must be classified accurately.

**Choose the reply path by requirements rather than technology buzzwords.** Direct Reply-To suits many short RPCs where lost replies are acceptable and callers can safely retry or query status. If replies must be buffered, survive disconnects, or converge at high throughput on one requester, use a **real reply queue** with appropriate durability, publisher confirms, consumer ACKs, routing ownership, correlation persistence, and queue retention.

Consider an RPC design over RabbitMQ **correct** only when there is sufficient evidence that requests reach the right queue, operations execute once in business terms, timeouts/late replies cause no duplicate side effects, and reply-path data safety matches the published SLO/RPO. A single `convertSendAndReceive` call succeeding on the happy path **does not prove the system recovers properly on disconnect**.
