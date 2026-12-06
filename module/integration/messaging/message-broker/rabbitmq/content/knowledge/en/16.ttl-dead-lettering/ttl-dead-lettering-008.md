# Distinguishing Dead-Letter Queues from the Broker's DLX Feature

**Chapter:** TTL and Dead Lettering  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, routing, Java or Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

An order processing service receives an invalid message. The consumer calls `basicReject(deliveryTag, false)` so it does not continue processing. The operations team sees the name `orders.dlq` in documentation and assumes that "RabbitMQ has a built-in DLQ, so rejecting simply moves the message into it automatically."

In reality, **RabbitMQ does not automatically create a queue named DLQ for every source**. The broker provides **dead-lettering**: a mechanism to **republish** a message from a source queue to a **dead-letter exchange (DLX)** when supported events occur. A **DLX is an exchange**, handling routing like a normal exchange. A **dead-letter queue (DLQ) is an ordinary queue** that we declare, bind, and operate ourselves, chosen as the destination to receive messages through the DLX.

Therefore, the two distinct configurations are:

- `orders.work` has `dead-letter-exchange=orders.dlx`: the **source** queue knows which exchange to send dead messages to.
- `orders.dlq` has a binding to `orders.dlx`: the exchange knows which **target queue** will receive messages with a matching routing key.

Missing any one of these links, rejecting a message **does not guarantee** the message will end up in `orders.dlq`. In particular, default internal dead-lettering **does not enable publisher confirms** between the source queue and the target queue, so under certain failure modes messages can be lost even when the topology is valid. <https://www.rabbitmq.com/docs/dlx>

> **Remember:** **DLX = the broker's routing mechanism via an exchange; DLQ = the storage location for dead-lettered messages awaiting observation/handling.** A DLX is not a queue, and a DLQ is not a special kind of exchange.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **DLX**, **DLQ**, **source queue**, **binding**, **dead-letter routing key**, and **dead-lettering event**.
2. Draw the complete flow: initial publish → source queue → dead-letter → DLX → DLQ.
3. Correctly list the four groups of causes for which RabbitMQ can dead-letter a message, along with cases that do **not** produce a dead letter.
4. Configure a DLX using **policies** or queue `x-arguments`, understanding precedence rules and modification constraints.
5. Distinguish `basic.reject`/`basic.nack` with `requeue=false`, `requeue=true`, and `basic.ack`.
6. Understand how **message** TTL differs from **queue** TTL, and why an expired queue does not automatically move all its contents to a DLQ.
7. Explain that a DLX can route to **0, 1, or multiple queues**, without requiring a single fixed DLQ.
8. Read the `x-death` / `x-first-death-*` / `x-last-death-*` headers and recognize the limitations of using them as a retry counter.
9. Write a Java AMQP 0.9.1 lab demonstrating both `rejected` and `expired` cases going through one DLX into a DLQ.
10. Configure Spring AMQP with a dead-letter topology and a listener that rejects messages safely.
11. Distinguish **default at-most-once** dead-lettering from **at-least-once** on a properly configured source quorum queue.
12. Design retries, parking lots, replay, metrics, and runbooks without creating infinite loops or deleting production data.

## 2. Four Concepts to Separate Clearly

### 2.1. Source Queue — Where the Message Resides When the Failure Occurs

For example: `orders.work` receives events via exchange `orders.events`. The consumer of `orders.work` processes them and ACKs upon success.

The source queue is where **the DLX configuration applied to the message** is determined when the message is dead-lettered. Other queues, even when sharing the same publisher exchange, have independent DLX configurations.

### 2.2. DLX — Dead-Letter Exchange

`orders.dlx` is **an ordinary RabbitMQ exchange**:

- Can be `direct`, `topic`, `fanout`, or another supported exchange type.
- Has a name and resides in the **same virtual host** as the source queue.
- Has bindings to target queues.
- Can route to **multiple queues** if multiple bindings match.
- Does not have consumers registered directly on the exchange; consumers read **queues**.

The name `*.dlx` is only a **naming convention**. An exchange named `parking.events` can still act as a DLX if a source queue points to it.

### 2.3. DLQ — Dead-Letter Queue

`orders.dlq` is an **ordinary destination queue**:

- Declared using `queueDeclare` or an administration tool.
- Has its own attributes: classic/quorum, durable, TTL, max-length, another DLX, policy, retention limits.
- Can be bound to a DLX via a routing key, topic pattern, or fanout.
- A DLQ consumer can triage, inspect, store long-term, fix errors, and then replay.
- **Does not exist automatically merely because the source queue declares `x-dead-letter-exchange`.**

A DLQ can be named `orders.failed`, `orders.parking`, or `audit.poison`. RabbitMQ does not recognize a queue as a "DLQ" by its name; it remains a regular queue and must be configured/monitored like any other queue.

### 2.4. Dead-Lettering Event — The Trigger for Redirection

A message becomes a dead letter due to triggers such as consumer rejection, TTL expiration, queue length overflow, or quorum delivery-limit. The broker attaches origin metadata and then forwards it through the DLX.

This differs from a publisher **explicitly publishing** to `orders.dlq`: direct publishing does not automatically generate `x-death` history the way broker-performed dead-lettering does.

### 2.5. Quick Comparison Table

| Characteristic | DLX | DLQ |
|---|---|---|
| RabbitMQ resource type | **Exchange** | **Queue** |
| Role | Routes dead-lettered messages | Stores and delivers messages for consumer/triage |
| Created via | `exchangeDeclare`, policy pointing to an existing exchange | `queueDeclare` and binding |
| Where configured as target? | `dead-letter-exchange` on the **source queue** | `queueBind` on the **target queue** |
| Has Ready/Unacked messages? | **No**; an exchange does not hold a queue-style backlog | **Yes** |
| Has consumers? | Consumers cannot subscribe to an exchange | Can have a DLQ consumer |
| Can be shared? | One DLX can serve multiple source queues | One DLQ can receive from multiple DLXs/bindings |
| Can one source route to multiple DLQs? | Yes, depending on type and bindings | Each DLQ receives the copy routed to it |
| Automatically guarantees no message loss? | **No** | No; requires durability/retention/safety |
| Is an "auto-created" feature when reject is enabled? | No; requires topology/policy | No; must be declared/bound |

## 3. Flow Diagram: Why Both DLX and DLQ Are Required

```mermaid
flowchart LR
    P["Publisher<br/>OrderCreated"] --> X{"orders.events<br/>normal exchange"}
    X -->|"orders.created"| SRC[("orders.work<br/>source queue")]
    SRC --> C["Consumer<br/>business handler"]
    C -->|"basic.ack"| DONE["Completed"]
    C -->|"basic.reject<br/>requeue=false"| DL{"orders.dlx<br/>DLX (direct exchange)"}
    SRC -.->|"TTL / maxlen / delivery-limit"| DL
    DL -->|"dead.orders"| TARGET[("orders.dlq<br/>normal queue")]
    TARGET --> TRIAGE["DLQ consumer / operator<br/>triage, replay, archive"]
```

**Note:** The arrow from the source queue to the DLX is an **internal republish** operation by the broker, not the client opening a new producer to publish a second time. The DLX then performs **normal routing**.

### 3.1. Normal Path

```text
Publisher → orders.events → orders.work → Consumer → basicAck
```

The message completes normally and does not go through the DLX.

### 3.2. Rejected Without Requeue Path

```text
Publisher → orders.events → orders.work
                                     |
                         Consumer basicReject(tag,false)
                                     |
                                  orders.dlx
                                     |
                         routingKey=dead.orders
                                     |
                                 orders.dlq
```

A message is dead-lettered **only when the source queue has a DLX and a valid route to a destination**. If the DLX is missing or routes to no queue, the message **may be lost/discarded**, rather than automatically held in a "hidden DLQ".

### 3.3. Clearly Separating "Requested Destination" from "Actual Destination"

Example:

```text
orders.work:
  dead-letter-exchange = orders.dlx
  dead-letter-routing-key = dead.orders

orders.dlx:
  type = direct

orders.dlq:
  binding (exchange=orders.dlx, routingKey=dead.orders)
```

It is the final binding that determines whether `orders.dlq` receives the message. If the queue is mistakenly bound to `dead.order` (missing the `s`), the `direct` exchange will **not** route it even though both the DLX and DLQ exist.

## 4. Under What Conditions Does RabbitMQ Dead-Letter a Message?

According to [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx), the main causes include:

| ID | Cause | Specific Condition | `x-death.reason` Value |
|---|---|---|---|
| **D-01** | Consumer rejection | AMQP 0.9.1 `basic.reject(tag,false)` or `basic.nack(tag,multiple,false)` | `rejected` |
| **D-02** | Message expiration | Queue-level message TTL or per-message expiration elapsed while the message is still in the queue | `expired` |
| **D-03** | Queue length exceeded limit | Message dropped due to an applicable queue length limit/overflow | `maxlen` |
| **D-04** | Quorum queue poison message | Message redelivered and failed beyond `delivery-limit` | `delivery_limit` |

**Not all causes behave identically across all queue types/policies.** For example, with `overflow=reject-publish`, the broker rejects **new publishes**, rather than simply treating an existing message as dead-lettered. With `drop-head`, old messages dropped to make room can be dead-lettered according to the DLX.

### 4.1. Consumer Reject vs. Nack: Two APIs, Same Trigger When `requeue=false`

```java
// Reject exactly one delivery and request NOT to return it to the source queue:
channel.basicReject(deliveryTag, false);

// NACK exactly one delivery, NO requeue:
channel.basicNack(deliveryTag, false, false);

// NACK multiple unACKed deliveries <= deliveryTag on the same channel:
channel.basicNack(deliveryTag, true, false);
```

In all three cases, if the source queue has an appropriate DLX, the broker will **dead-letter** the message. The `multiple=true` parameter of `basic.nack` affects **the set of deliveries on the channel**, not the number of queues receiving a copy.

**Does not do so:**

```java
channel.basicAck(deliveryTag, false);  // Normal ACK: NO DLX
channel.basicReject(deliveryTag, true); // Requeue: NOT YET DLX
channel.basicNack(deliveryTag, false, true); // Requeue: NOT YET DLX
```

A message requeued many times may **later** go to the DLX due to a quorum delivery-limit, but that is a separate `delivery_limit` trigger, not because every requeue immediately creates a dead letter.

### 4.2. Message TTL: Expiring Inside the Source Queue

Two common approaches:

```java
// Queue-level message TTL, e.g. 5 seconds.
Map<String, Object> args = Map.of("x-message-ttl", 5_000);
channel.queueDeclare("orders.work", true, false, false, args);
```

```java
// Per-message expiration: value in milliseconds as a STRING.
AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .expiration("5000")
                .build();
```

When a message exceeds its TTL in the queue and is removed according to expiry semantics, RabbitMQ can dead-letter it to the configured DLX.

**Distinction:** Message TTL is not a millisecond-accurate scheduled processing time. Expiration may be processed when the message reaches the head of the queue or during broker housekeeping; do not use TTL+DLX as a precision scheduling clock for financial tasks.

### 4.3. Queue Length Limit

For example, configuring `max-length=100`, `overflow=drop-head`: when a new message arrives and exceeds the limit, the broker can drop the oldest message at the head of the queue and dead-letter it if a DLX is configured.

Conversely, `reject-publish` is a mechanism for rejecting publishes, typically surfacing as a publisher NACK; it is not the case that every rejected publish automatically turns into a DLQ message. When a publish fans out to multiple queues, one queue may reject while another accepts, so retries require idempotency.

### 4.4. Quorum Delivery-Limit

Quorum queues track messages that fail redelivery repeatedly; once the limit is exceeded, the message can be dropped or dead-lettered if a DLX is configured.

Starting in RabbitMQ 4.0, quorum queues have a default delivery limit (defaulting to 20 per current documentation). Starting in RabbitMQ 4.3, `basic.reject(requeue=true)` counts as a failed delivery, whereas `basic.nack(requeue=true)` does **not** increment the failure count under the new semantics; the `x-delivery-count` header differs from `x-acquired-count`. Therefore, do not take "called nack 20 times" as guaranteed proof that a message will go to the DLQ. <https://www.rabbitmq.com/docs/quorum-queues>

## 5. Cases That Do NOT Automatically Create a Dead Letter

| Action / Event | Dead-Lettered? | Notes |
|---|---|---|
| Consumer `basicAck` | **No** | Message completed normally |
| `basicReject(tag,true)` | **Not immediately** | Requeues to the source queue |
| `basicNack(tag,false,true)` | **Not immediately** | Requeues; may hit quorum limit later depending on semantics |
| Consumer loses connection with Unacked delivery | **Not immediately** | Broker may requeue/redeliver |
| Publisher sends to a non-existent exchange | **No** | Channel-level error before the message reaches a source queue |
| Publish to an existing exchange but no route to any queue | **No** | May `basic.return` if mandatory; source queue DLX is unrelated |
| Publisher receives confirm ACK | **No** | Confirms publish only, not consumer failure |
| **Queue** expires due to `x-expires` | **No** | Queue is deleted; messages inside are not dead-lettered |
| Operator deletes a queue containing messages | **No** | Resource/message deletion, not a dead-letter trigger |
| Operator purges a queue | **No** | Purge deletes messages, does not push them to DLX |
| Consumer manually publishes failed message to another queue | **Not broker DLX** | App-level republish does not automatically add `x-death` |
| Message removed by non-policy retention/deletion | Not automatically guaranteed | Must inspect queue type, config, and operations |

**Important:** `x-expires` is **queue TTL** (resource lifecycle), distinct from `x-message-ttl` (message lifetime). RabbitMQ explicitly states: when a **queue expires**, the messages inside the queue are **not dead-lettered**. <https://www.rabbitmq.com/docs/dlx>

## 6. Policies Configure DLX on the Source Queue, Not a "DLQ Mode" Declaration

RabbitMQ supports configuration via **policies** and via **queue optional arguments**.

### 6.1. Production: Prefer Policies

Example **for syntax reference only**, run on a **dedicated lab vhost**, replacing names/patterns per your system:

```bash
rabbitmqctl set_policy -p / order-dead-letter \
  '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"dead.orders"}' \
  --apply-to queues --priority 10
```

Meaning:

- `dead-letter-exchange`: **exchange name**, not queue name.
- `dead-letter-routing-key`: routing key used by the broker when republishing to the DLX.
- Pattern selects the **source queue** to which the policy applies.
- `--apply-to queues` restricts application to queues.
- `--priority 10` helps manage policy selection order when multiple policies match according to RabbitMQ rules.

**Run commands on live systems only after a change approval process.** An uncontrolled `.*` pattern can accidentally change the DLX for every queue in the vhost.

### 6.2. Why Are Policies Better Than Hard-Coded `x-arguments`?

If an application declares:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-dead-letter-exchange", "orders.dlx");
args.put("x-dead-letter-routing-key", "dead.orders");

channel.queueDeclare("orders.work", true, false, false, args);
```

`x-arguments` are typically tied to the queue definition; changing them on a subsequent declaration can trigger `PRECONDITION_FAILED` due to attribute mismatch with the existing queue. Changing many `x-arguments` may require redeploying and migrating/recreating the resource.

Policies are more flexible for changing DLX/routing without forcing code changes across all applications. RabbitMQ **recommends policies** over hardcoded `x-arguments` in production. If **both a policy and queue arguments** declare a DLX, the argument declared at queue creation takes precedence. <https://www.rabbitmq.com/docs/dlx>

### 6.3. Labs May Use `x-arguments` to Remain Self-Contained

The Java lab in Section 12 uses `x-dead-letter-exchange` and `x-dead-letter-routing-key` on **new queues with a random suffix**, because it needs to create an independent topology without modifying vhost policies.

This is a **choice to simplify experimentation**, not a recommendation to hardcode them in every production service.

### 6.4. Access Permissions

When declaring a source queue with a DLX, the user needs appropriate permissions:

- `configure` on the queue being declared;
- `read` on the source queue;
- `write` on the DLX.

Permissions are checked by RabbitMQ according to configuration rules at declaration time. A DLQ triage consumer needs `read` permission on the DLQ; a publisher/replayer needs `write` permission on the corresponding target exchange.

**Do not grant `.*` permissions on all resources/vhosts just to "make DLX work".** Enforce least privilege, isolated vhosts, TLS, secret rotation, and policy change auditing.

## 7. A DLX Can Route to 0, 1, or Multiple DLQs

### 7.1. Zero Target Queues

```text
source queue → orders.dlx (direct)
               routingKey=dead.orders
               no matching binding
               → NO orders.dlq receives the message
```

Under default at-most-once dead-lettering, the message may be dropped because it is unroutable. There is **no** mechanism where "the broker automatically creates a DLQ for `routingKey=dead.orders`".

### 7.2. One Target Queue

```text
orders.dlx direct
  binding key=dead.orders → orders.dlq
```

This is the most common topology for parking/quarantine.

### 7.3. Multiple Target Queues

```mermaid
flowchart LR
    S[("orders.work")] --> DLX{"orders.dlx<br/>fanout"}
    DLX --> Q1[("orders.parking")]
    DLX --> Q2[("orders.audit")]
    DLX --> Q3[("orders.alerts")]
```

With a fanout exchange, a single dead-letter event can route to **multiple target queues**, with each queue receiving a copy. The singular term "dead-letter queue" is a design convention, not a technical constraint.

If one target rejects the publish or is unavailable, delivery guarantees differ between default at-most-once and source quorum at-least-once. Never infer that because one DLQ received a message, all other DLQs also received it.

### 7.4. Default Routing Key vs. Overridden Routing Key

**With `dead-letter-routing-key` configured:**

```text
Original publish:
  exchange=orders.events, routingKey=order.created

Source queue config:
  dead-letter-exchange=orders.dlx
  dead-letter-routing-key=dead.orders

Broker republish:
  exchange=orders.dlx, routingKey=dead.orders
```

**Without `dead-letter-routing-key` configured:** the broker uses the routing keys associated with the publish to the source queue, including the corresponding sender-selected routing mechanisms.

Choosing `direct` and an explicit dead-letter routing key makes the topology easier to read, though a matching binding at the destination is still required.

### 7.5. The Default Exchange Can Also Be Used

The default exchange has the empty string name `""` and automatically routes to a queue by **queue name**. You can configure a DLX pointing to the default exchange (empty exchange name) combined with a dead-letter-routing-key equal to the DLQ name. However:

- It is easy to confuse `""` with "DLX not declared".
- If the original routing key matches the source queue name, the message can loop back to the source queue or form a cycle.
- You need to understand RabbitMQ dead-letter cycle detection; the broker may drop cycles that have no rejections in the loop.

For medium-sized systems or those with many consumers, it is generally **easier to operate** using a clearly named DLX, explicit queue bindings, and a documented topology diagram. <https://www.rabbitmq.com/docs/dlx>

## 8. Message TTL, Queue TTL, and Retry Queues Are Not DLQs

### 8.1. Message TTL

`x-message-ttl` on a source queue or per-message `expiration` defines the maximum lifetime of a **message**. When expired and removed from the source queue, if a DLX is configured, the broker can dead-letter it with `reason=expired`.

```text
orders.retry.wait (queue, x-message-ttl=5000)
   |
   | after message TTL expires
   v
orders.retry.dlx (exchange)
   |
   | binding routingKey=orders.work
   v
orders.work (queue)
```

This is a **retry delay queue**, not necessarily the **final DLQ**. The message passes through a DLX to return to the work queue.

### 8.2. Queue TTL

`x-expires` deletes a queue **when the queue remains unused long enough according to queue expiry semantics**. Deleting the entire queue does not bulk-move the messages inside to a DLQ.

**Note:**

| Configuration | Applies To | On Expiration |
|---|---|---|
| `x-message-ttl: 5000` | Messages sitting in the queue | Can dead-letter each message if configured |
| Per-message `expiration: "5000"` | Specific message | Can dead-letter when expiring in the queue |
| `x-expires: 5000` | Queue lifecycle when unused | Queue is deleted; messages are **not** dead-lettered |
| `x-max-length` | Queue capacity | Drop-head or reject-publish per overflow strategy |
| DLX | Post-trigger routing | **Not** a timer itself |

### 8.3. Per-Message Expiration Is Removed Upon Dead-Lettering

RabbitMQ **strips the original `expiration` property** from a message when dead-lettering so the message does not immediately expire again in the target queue. Information about the original TTL may appear in `x-death.original-expiration` (AMQP 0.9.1).

Therefore, do not assume a message that had `expiration=5000` will continue to expire after 5 seconds inside the DLQ. If the DLQ has its own queue-level TTL, that is an independent rule.

### 8.4. TTL Does Not Guarantee Exact Transfer Timing

An expired message may **temporarily continue occupying queue count/memory** until the broker removes it. Depending on queue type and traversal order, removing expired messages depends on queue position/housekeeping; do not use DLQ arrival time as an exact business timestamp.

### 8.5. Dead-Letter Cycles and Delayed Retry

Historical pattern:

```mermaid
flowchart LR
    WORK[("orders.work")] -->|"nack requeue=false"| RDLX{"retry.dlx"}
    RDLX --> WAIT[("orders.retry.wait<br/>message TTL=5 s")]
    WAIT -->|"expired"| BDLX{"back-to-work.dlx"}
    BDLX --> WORK
```

This pattern is reasonable if you understand the risks:

- Each cycle incurs one or more **internal republishes** and new routing.
- Default **at-most-once** dead-lettering risks losing messages if a target is unavailable.
- It can create an unbounded retry loop without max attempts and a final DLQ.
- It can alter processing order; an older message returns after newer ones.
- Queue-level TTL is not a precision scheduler.

**RabbitMQ 4.3+ introduces native delayed retry for quorum queues**, recommended by the 4.4 documentation for transient retries instead of a DLX+TTL cycle where appropriate. It reduces republishing and several risks of transferring via DLX. You still need retry/poison policies and version verification for your running cluster. <https://www.rabbitmq.com/docs/quorum-queues>

## 9. The `x-death` Header: Proof That the Broker Dead-Lettered a Message

RabbitMQ records dead-letter history in the headers of the republished message.

### 9.1. Metadata Example

A message `E-101` rejected by a consumer from `orders.work` may carry:

```text
messageId: E-101
headers:
  x-first-death-queue:    orders.work
  x-first-death-reason:   rejected
  x-first-death-exchange: orders.events
  x-last-death-queue:     orders.work
  x-last-death-reason:    rejected
  x-last-death-exchange:  orders.events
  x-death:
    - queue: orders.work
      reason: rejected
      count: 1
      exchange: orders.events
      routing-keys: [order.created]
      time: ...
```

This is an **illustrative** representation; the Java client returns an AMQP table with data types different from simple JSON/YAML. Timestamp/header values have specific types and may vary by protocol/version.

### 9.2. Commonly Used Fields

| Field | Meaning |
|---|---|
| `x-death` | Compacted list of dead-letter events |
| `x-death.queue` | Source queue where the message was dead-lettered |
| `x-death.reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `x-death.count` | Count grouped by queue/reason pair |
| `x-death.exchange` | Exchange prior to dead-lettering from that queue |
| `x-death.routing-keys` | Routing keys prior to dead-lettering |
| `x-death.original-expiration` | Original per-message expiration, if present |
| `x-first-death-*` | Origin of the first dead-lettering, preserved afterward |
| `x-last-death-*` | Details of the most recent dead-lettering, updated each time |

The `x-death` list is **ordered from most recent to oldest**, but **compacted by `(queue, reason)` pair** so it does not grow unboundedly. `count` is not "the number of times the consumer handler ran" or "the number of times the publisher published". <https://www.rabbitmq.com/docs/dlx>

### 9.3. Reading `x-death` in Java

```java
Map<String, Object> headers = delivery.getProps().getHeaders();
if (headers != null) {
    Object history = headers.get("x-death");

    if (history instanceof List<?> entries) {
        for (Object row : entries) {
            if (row instanceof Map<?, ?> details) {
                String sourceQueue =
                        String.valueOf(details.get("queue"));
                String reason =
                        String.valueOf(details.get("reason"));
                Object count = details.get("count");

                System.out.printf(
                        "source=%s reason=%s deadLetterCount=%s%n",
                        sourceQueue, reason, count);
            }
        }
    }
}
```

In the Java client, AMQP `longstr` values are not necessarily Java `String` instances; `String.valueOf(...)` is suitable for display in a lab. For strict production parsing, check types according to your client version.

### 9.4. Why `x-death` Is Not a Perfect Retry Counter

- It increments when a message is **actually dead-lettered**, not on every redelivery.
- It is **compacted by queue+reason**, not a per-handler-attempt history.
- When an application constructs a **new message and republishes it**, `x-death` may not exist or no longer represent all attempts.
- Paths from source → retry queue → source can produce multiple distinct entries.
- Headers from external sources should not be trusted as unforgeable proof for security actions.

If strict max retries are required, maintain a stable `eventId` and an **application-controlled attempt counter in durable storage**, or use version-appropriate delivery limit / delayed retry mechanisms to enforce limits.

## 10. Default Dead-Lettering vs. Quorum Queue At-Least-Once

### 10.1. Default Dead-Lettering Can Lose Messages

RabbitMQ explicitly states: the default dead-lettering mechanism **republishes internally without publisher confirms**. The source queue may remove the message after handing it off to the DLX even if the target did not actually receive it under certain failure modes.

```mermaid
sequenceDiagram
    participant S as Source queue
    participant DLX as Dead-letter exchange
    participant T as Target DLQ
    S->>DLX: Republish dead letter
    DLX--xT: Target down / no quorum / reject
    Note over S: Under default strategy, message may<br/>already be removed from source, causing loss
```

**Never claim:** "Because DLX and DLQ are configured, failed messages cannot be lost."

More accurately: "A dead-letter route is configured; delivery safety to the target depends on queue type, strategy, topology, policy, and failure model."

### 10.2. Source Quorum Queue with At-Least-Once Dead-Lettering

RabbitMQ provides an **at-least-once dead-lettering** option for **source quorum queues**. Internally, it retains dead letters in the source until the relevant target queues acknowledge receipt; publisher confirms are used internally. This increases safety when a target is temporarily unavailable. <https://www.rabbitmq.com/docs/quorum-queues>

Configuration requirements per current documentation:

1. Source is a **quorum queue**.
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`, not `drop-head`.
4. Valid `dead-letter-exchange` and routing to target queue(s).
5. Required features/capabilities enabled on the running version; on deployments with the `stream_queue` feature flag, verify flag status.
6. Monitor resources, backlog, and target availability.

Illustrative policy on a lab vhost:

```bash
rabbitmqctl set_policy -p / qq-at-least-once-dlx \
  '^orders\.qq\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"dead.orders","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to quorum_queues --priority 20
```

**Do not apply this to classic queues** expecting quorum-style transfer safety on a classic source. **Do not copy commands to production** without verifying supported syntax/types for your RabbitMQ version, existing policies, and a change plan.

### 10.3. At-Least-Once Can Still Produce Duplicates

If the target received the message but the broker/source did not observe the confirm, the internal mechanism may retry. The target DLQ may then contain **duplicate logical events**.

```text
Source quorum retained E-101
  → DLX → DLQ receives E-101
  → Confirm from target lost
  → Source retries
  → DLQ may receive E-101 again
```

Therefore, DLQ triage/replay still requires `eventId`/idempotency; do not equate "at-least-once = exactly-once".

### 10.4. Consequences When the Target DLQ Lacks Quorum or Is Full

The source quorum queue may hold pending dead letters, consuming:

- Queue resource budget (`max-length`/`max-length-bytes`).
- Memory/work of the internal dead-letter consumer.
- Retry time/bandwidth.
- Capacity to accept new messages when the queue nears full.

If a target does not confirm, the internal dead-letter worker may retry periodically, and **a source queue can become backed up solely by pending dead letters**. This trade-off must be planned for when high reliability is required.

### 10.5. Incorrect Policy Changes Can Delete Pending Dead Letters

RabbitMQ warns that switching strategy from `at-least-once` to `at-most-once`, or changing overflow from `reject-publish` to `drop-head`, can **delete pending dead letters not yet confirmed by all targets**.

This is not a harmless change to "clear a full queue". Backlog and migration/recovery plans must be evaluated before modifying the policy. <https://www.rabbitmq.com/docs/quorum-queues>

### 10.6. Comparison Table

| Mechanism | Source Queue | Source→Target Transfer | Loss Risk When Target Down | Duplicate Risk | Resource Usage |
|---|---|---|---|---|---|
| Default dead-lettering | Classic or quorum | Internal republish without confirms | **Yes** | Possible depending on external retries | Usually lower |
| At-least-once dead-lettering | Properly configured **Quorum** | Retained at source until target confirms | Reduced within supported failure model | **Yes** | Higher, holds pending items |
| App manually publishes to parking then ACKs source | Any if implemented | Client publish + confirms + proper ACK order | Depends on code/failure handling | **Yes** | More complex |
| No DLX and reject no-requeue | Any | No transfer | Message discarded | No target | Low resources, no evidence preserved |

## 11. Good DLQ Design: Parking Lot, Retry Queue, and Audit Queue

### 11.1. Parking DLQ

```text
orders.work
  rejected permanently
      ↓
orders.dlx
      ↓
orders.parking.dlq
      ↓
operator triage / repair / controlled replay
```

Useful for invalid schemas, messages exceeding max attempts, unknown event types, or unrecoverable business errors.

**This does not mean "every message in the DLQ must be replayed".** Some messages should be discarded with an audit trail, some require fixing at the source, and some are toxic and should never be re-executed.

### 11.2. Retry Queue

```text
orders.work
  transient failure → retry exchange
      ↓
orders.retry.5s queue (message TTL)
      ↓
DLX back-to-work → orders.work
```

This is a delay/retry structure. Do not confuse a "retry queue" with a "final parking DLQ": a retry queue is part of the active processing state machine, whereas a parking DLQ is a stopping/triage point.

**RabbitMQ 4.3+ quorum delayed retry** should be evaluated to reduce dead-letter cycles where architecture allows.

### 11.3. Audit DLQ

A queue `orders.audit.dead` receives dead letters for error reporting. If the same event is routed to both parking and audit via fanout, recognize that each queue has its own copy and independent retention policy.

### 11.4. Multi-Tenant Isolation

You can design a shared DLX `dead.events` with DLQs separated by service, tenant, or data classification. However, never accidentally route sensitive tenant A data into a DLQ readable by tenant B operators.

Criteria:

- Vhost/permission boundaries.
- Clear exchange types and binding patterns.
- Payload retention, encryption, and PII redaction.
- Auditing of replay, payload edits, and message deletions.
- Capacity planning per failure source.

## 12. Full Java Lab: Reject and TTL Both Arriving at One DLQ

This lab cleanly demonstrates the distinction between the two resources:

- **One DLX**: direct exchange `lab.dlx.exchange.<runId>`.
- **One DLQ**: queue `lab.dlx.dead.<runId>` bound with **two routing keys** to the DLX.
- **Two source queues**: one receives a consumer reject, one has `x-message-ttl` to expire automatically.
- Publisher confirms are used only for the **initial publish**; they do not prove safe dead-letter transfer in failure modes.
- The reader verifies **two messages in the DLQ**, each with `x-death.reason` equal to `rejected` or `expired`.

### 12.1. Environment

JDK 17+, local RabbitMQ AMQP 0.9.1, Java client 5.x. You can start a **dedicated lab** broker if the ports are free:

```bash
docker run -d --name rabbitmq-dlx-vs-dlq-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Do not run this on a machine where another broker already occupies these ports; do not replace shared service containers/volumes. Sample passwords are for local lab use only; production requires secrets, TLS, and least privilege.

Example Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Each run uses resource names with a UUID suffix to avoid colliding with other test runs.

### 12.2. Actual Lab Topology

```mermaid
flowchart LR
    P["Publisher confirm mode"] --> R[("source.reject")]
    P --> T[("source.ttl<br/>message TTL=1.5s")]
    R -->|"Consumer reject(false)"| E{"lab.dlx.exchange<br/>direct"}
    T -->|"Message expired"| E
    E -->|"dead.reject"| D[("lab.dlx.dead<br/>DLQ")]
    E -->|"dead.expired"| D
    D --> I["Reader verifies x-death"]
```

**Why two source queues?** To clearly record `x-death.queue` and `x-death.reason` for two independent causes, without mixing a rejected message with an expired message in the same queue.

### 12.3. Runnable Java Code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class DlxVersusDlqLab {
    private static final long CONFIRM_TIMEOUT_MS = 10_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);

        String dlx = "lab.dlx.exchange." + runId;
        String dlq = "lab.dlx.dead." + runId;
        String rejectQueue = "lab.dlx.source.reject." + runId;
        String ttlQueue = "lab.dlx.source.ttl." + runId;

        try (Connection connection =
                     factory.newConnection("dlx-vs-dlq-" + runId);
             Channel admin = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel worker = connection.createChannel();
             Channel deadReader = connection.createChannel()) {

            // 1. Declare DLX as an ordinary exchange.
            admin.exchangeDeclare(
                    dlx, BuiltinExchangeType.DIRECT, true);

            // 2. Declare DLQ as an ordinary queue.
            Map<String, Object> dlqArgs = Map.of(
                    "x-queue-type", "classic");

            admin.queueDeclare(
                    dlq, true, false, false, dlqArgs);

            // DLQ must have bindings to receive routing keys.
            admin.queueBind(dlq, dlx, "dead.reject");
            admin.queueBind(dlq, dlx, "dead.expired");

            // 3. Source queue for the consumer reject case.
            Map<String, Object> rejectArgs = new HashMap<>();
            rejectArgs.put("x-queue-type", "classic");
            rejectArgs.put("x-dead-letter-exchange", dlx);
            rejectArgs.put(
                    "x-dead-letter-routing-key", "dead.reject");

            admin.queueDeclare(
                    rejectQueue, true, false, false, rejectArgs);

            // 4. Source queue for the message TTL case.
            Map<String, Object> ttlArgs = new HashMap<>();
            ttlArgs.put("x-queue-type", "classic");
            ttlArgs.put("x-message-ttl", 1_500);
            ttlArgs.put("x-dead-letter-exchange", dlx);
            ttlArgs.put(
                    "x-dead-letter-routing-key", "dead.expired");

            admin.queueDeclare(
                    ttlQueue, true, false, false, ttlArgs);

            // 5. Publisher confirms for the initial publish.
            publisher.confirmSelect();

            publish(publisher, rejectQueue, "E-REJECT");
            publish(publisher, ttlQueue, "E-EXPIRE");
            publisher.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);

            // 6. Consumer gets E-REJECT and rejects without requeue.
            GetResponse rejected =
                    worker.basicGet(rejectQueue, false);
            require(rejected != null,
                    "Expected delivery in rejectQueue");
            require("E-REJECT".equals(
                            rejected.getProps().getMessageId()),
                    "Unexpected reject source message");

            worker.basicReject(
                    rejected.getEnvelope().getDeliveryTag(),
                    false); // Triggers reason=rejected

            // 7. TTL queue has NO consumer. After expiration,
            // broker dead-letters E-EXPIRE with reason=expired.

            Map<String, String> expectedReasons = Map.of(
                    "E-REJECT", "rejected",
                    "E-EXPIRE", "expired");
            Map<String, String> expectedSources = Map.of(
                    "E-REJECT", rejectQueue,
                    "E-EXPIRE", ttlQueue);

            Set<String> seen = new HashSet<>();
            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(12);

            while (seen.size() < 2
                    && System.nanoTime() < deadline) {

                GetResponse dead =
                        deadReader.basicGet(dlq, false);

                if (dead == null) {
                    Thread.sleep(50);
                    continue;
                }

                String eventId = dead.getProps().getMessageId();
                require(expectedReasons.containsKey(eventId),
                        "Unknown dead letter eventId=" + eventId);
                require(seen.add(eventId),
                        "Unexpected duplicate in clean lab=" + eventId);

                Map<?, ?> death = firstDeath(dead);
                String reason =
                        String.valueOf(death.get("reason"));
                String source =
                        String.valueOf(death.get("queue"));

                require(
                        expectedReasons.get(eventId).equals(reason),
                        "Wrong x-death.reason for " + eventId
                                + ": " + reason);
                require(
                        expectedSources.get(eventId).equals(source),
                        "Wrong x-death.queue for " + eventId
                                + ": " + source);

                System.out.println(
                        "DLQ eventId=" + eventId
                                + " source=" + source
                                + " reason=" + reason);

                deadReader.basicAck(
                        dead.getEnvelope().getDeliveryTag(),
                        false);
            }

            require(seen.size() == 2,
                    "Expected 2 dead letters, got " + seen.size());

            // Broker RPC after ACK; checks Ready only,
            // does not replace Unacked/business commit metrics.
            require(
                    admin.queueDeclarePassive(dlq)
                            .getMessageCount() == 0,
                    "DLQ Ready should be zero after ACK");

            System.out.println("PASS: 1 DLX routes 2 reasons"
                    + " into 1 ordinary DLQ");
            System.out.println("Lab resources:");
            System.out.println(" DLX: " + dlx);
            System.out.println(" DLQ: " + dlq);
            System.out.println(" Sources: " + rejectQueue
                    + ", " + ttlQueue);

            // Clean up only the four resources with this runId suffix
            // AFTER verification results are recorded.
        }
    }

    private static void publish(
            Channel channel, String queue, String eventId)
            throws Exception {

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .deliveryMode(2) // Persistent
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .build();

        // Default exchange routes to the queue matching routing key.
        channel.basicPublish(
                "", queue, true, props,
                eventId.getBytes(StandardCharsets.UTF_8));
    }

    private static Map<?, ?> firstDeath(GetResponse delivery) {
        Map<String, Object> headers =
                delivery.getProps().getHeaders();

        require(headers != null, "Missing message headers");
        Object value = headers.get("x-death");

        require(
                value instanceof List<?>,
                "x-death should be an AMQP array/list");

        List<?> history = (List<?>) value;
        require(!history.isEmpty(), "x-death history is empty");

        Object first = history.get(0);
        require(first instanceof Map<?, ?>,
                "x-death element is not an AMQP table");

        return (Map<?, ?>) first;
    }

    private static void require(
            boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

### 12.4. Expected Output

```text
DLQ eventId=E-REJECT source=lab.dlx.source.reject.<id>
    reason=rejected
DLQ eventId=E-EXPIRE source=lab.dlx.source.ttl.<id>
    reason=expired
PASS: 1 DLX routes 2 reasons into 1 ordinary DLQ
Lab resources:
 DLX: lab.dlx.exchange.<id>
 DLQ: lab.dlx.dead.<id>
 Sources: lab.dlx.source.reject.<id>, lab.dlx.source.ttl.<id>
```

The order of the two DLQ lines may vary depending on timing. `E-REJECT` usually arrives before `E-EXPIRE` in the lab, but **do not assert** this order because dead-letter routing and TTL are asynchronous.

### 12.5. Step-by-Step Explanation

| Step | Operation | Why It Proves DLX Differs from DLQ |
|---|---|---|
| 1 | `exchangeDeclare(dlx)` | DLX is an exchange |
| 2 | `queueDeclare(dlq)` | DLQ is an independent queue |
| 3 | `queueBind` two routing keys | Exchange needs bindings to route |
| 4 | `queueDeclare(rejectQueue,... DLX args)` | Source queue selects DLX + key |
| 5 | `queueDeclare(ttlQueue,... x-message-ttl)` | TTL can trigger dead-lettering |
| 6 | `basicReject(tag,false)` | Consumer rejection creates `reason=rejected` |
| 7 | Wait for message TTL to expire | Expiration creates `reason=expired` |
| 8 | `basicGet(dlq)` | Reader consumes from queue, **not** from exchange |
| 9 | Inspect `x-death` | Broker records dead-letter origin |

### 12.6. Limitations of This Lab

- Runs stably on a **single lab broker**, does not simulate quorum failover.
- Uses `x-arguments` because it creates fresh queues; production prefers policies.
- Classic queues and publisher confirms only illustrate reliable initial publishing; they **do not prove** default DLX at-least-once transfer.
- No other consumers or TTL/overflow policies overlap the lab topology.
- Uses `basicGet` to finitely verify two messages, not a high-throughput production worker model.
- Java client must compile with compatible dependencies; code targets Java 17.
- The lab reads and ACKs dead letters, so `DLQ Ready=0` afterward is the **expected result**. If you want to inspect via UI, modify the lab to print headers before ACK and log them, or use a fresh queue for another test run.
- Durable resources remain after the connection closes; delete only resources matching your own `runId`.

## 13. Spring AMQP: DLX Topology and Error-Handling Listener

### 13.1. Java Topology Config for Labs or New Queues

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DeadLetterTopologyConfig {

    @Bean
    Declarables orderDeadLetterTopology() {
        DirectExchange dlx =
                new DirectExchange("orders.dlx", true, false);

        Queue work = QueueBuilder.durable("orders.work")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("dead.orders")
                .build();

        Queue dead = QueueBuilder.durable("orders.dlq")
                .build();

        Binding dlqBinding = BindingBuilder.bind(dead)
                .to(dlx)
                .with("dead.orders");

        return new Declarables(dlx, work, dead, dlqBinding);
    }
}
```

**Key point:** `QueueBuilder.deadLetterExchange(...)` sets a **queue argument on the source queue**; `BindingBuilder.bind(dead).to(dlx)` creates the route to the **DLQ**. They are two separate steps.

**Production warning:** This example uses hard-coded `x-arguments`. If `orders.work` already exists with different DLX attributes, Spring `RabbitAdmin` redeclaration can cause `PRECONDITION_FAILED`. In production, create queues/bindings in a controlled manner and use **broker policies** to attach DLX settings.

### 13.2. Manual ACK and Reject/No-Requeue Decisions

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersManualListener {
    private final OrderService service;

    public OrdersManualListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.work",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Business transaction + idempotency commit inside.
            service.processOnce(message.getBody());

        } catch (InvalidOrderPayloadException invalid) {
            // Permanent error: route to DLX/parking queue.
            channel.basicReject(tag, false);
            return;

        } catch (TemporaryOrderDependencyException temporary) {
            // Only use this path if topology has retry/DLX
            // or a policy ensuring triage, never silent discard.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK after successful business commit.
        channel.basicAck(tag, false);
    }
}
```

`OrderService` and the two business exceptions are **application-implemented classes**, not built-in RabbitMQ library types.

**Clear distinction:** Both `basicReject(false)` and `basicNack(false,false)` dead-letter when the source queue has a DLX. Whether the message goes to a **retry queue** or a **parking DLQ** is a DLX **topology/routing** decision, not a "retry" attribute of `basicNack`.

If there is only a binding from the DLX to `orders.dlq`, both temporary and invalid errors enter parking; messages will not automatically return to the main queue after 5 seconds. Separating temporary from permanent errors requires a distinct strategy: native quorum delayed retry, intentional routing through a retry topology, or application republishing with metadata/confirms.

### 13.3. Spring AUTO Acknowledgement

If the container uses Spring `AcknowledgeMode.AUTO`, the listener does **not** manually call `basicAck`/`basicReject`. You can throw:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "orders.work")
public void handleOrder(String body) {
    if (!isValid(body)) {
        throw new AmqpRejectAndDontRequeueException(
                "Invalid order payload");
    }

    processBusinessOnce(body);
}
```

In Spring AUTO, the container acknowledges when the listener succeeds and can reject without requeue on the appropriate exception. This is generally easier to control than mixing container AUTO mode with manual `Channel.basicAck` calls on the same delivery.

**Do not misunderstand:** Spring AUTO means container-managed ACK after listener execution; it **differs from broker `autoAck=true`** and is not at-most-once by default.

### 13.4. Why an Exception Does Not Always Mean Going to the DLQ

Many Spring listener containers default to `defaultRequeueRejected=true` or depend on configured retry/error-handlers. Throwing an ordinary `RuntimeException` can cause the message to **requeue and loop indefinitely** instead of going to the DLQ.

When designing:

- Classify permanent vs. transient vs. unknown outcomes.
- Configure appropriate error-handlers and retry policies.
- Enforce max retries/delays; avoid hot requeue loops.
- Test that DLX/bindings exist and verify `x-death.reason`.
- Ensure DB commit precedes ACK to avoid task loss, and enforce idempotency on redelivery.

## 14. Is a DLQ an Automatic Retry System?

**No.** A DLQ is typically a holding place for messages needing investigation, not an "immediate retry queue".

| Need | Suitable Topology | Handling Approach |
|---|---|---|
| Unsupported payload schema | Work → DLX → parking DLQ | Triage, fix producer/schema |
| Temporarily unavailable API | Work → retry delay → Work | Bounded retries, backoff, alerts |
| Quorum poison message exceeding delivery limit | Source quorum → DLX → DLQ | Investigate root cause, no hot loops |
| Expired business event | Source → DLX → expiry archive | Audit if needed, do not replay by default |
| Fraud/security event | Source → restricted DLQ | Least privilege, audit, retention |
| Manual operator replay | DLQ consumer → confirmed publish → destination | Idempotency, unchanged `eventId`, audit |

If a DLQ consumer **automatically reads and republishes every message back to the work queue**, it can become an **infinite retry loop**, especially when the error cannot be resolved by retrying.

### 14.1. Safe Replay from a DLQ

A typical workflow includes:

1. Identify `eventId`/`aggregateId`, `x-death.reason`, and history.
2. Determine root cause: producer bug, schema mismatch, target outage, DB deadlock, poison event, permission, or queue policy.
3. Verify the event is still valid under current business state; old events may no longer be appropriate to re-execute.
4. Select explicit destination and `routingKey`; do not guess blindly from `x-death`.
5. Publish using a publisher **with confirms and mandatory routing checks**.
6. Only ACK/delete the message from the DLQ once appropriate republish proof is obtained.
7. Keep `eventId` stable so consumers prevent duplicates; generate a separate `replayAttemptId` and audit record.
8. If the publish ACK is lost, outcome is UNKNOWN: retries may duplicate, so consumers must be idempotent.
9. Check business ordering/versioning if replaying an old event into a queue that already has newer events.
10. Record operator, timestamp, ticket, and replay reason.

**Never purge a DLQ** solely to make queue length return to zero without a proper handling procedure.

### 14.2. Why Application Republishing Differs from DLX

If an application reads from the DLQ and calls `basicPublish`, that is a **new application-initiated publish attempt**. It does not automatically generate a new `x-death` entry because `x-death` is broker metadata attached when **dead-lettering** occurs.

If the app builds a new message from body/properties, it must also decide whether to retain old metadata or move it into separate audit headers. Never equate `x-death.count` with the number of application replays.

## 15. Failure Matrix: Proving the Topology Actually Works

| ID | Condition / Failure | Expected Result | Oracle |
|---|---|---|---|
| **F-00** | `Reject(false)`, direct DLX, valid binding | DLQ receives message | `x-death.reason=rejected`, matching `eventId` |
| **F-01** | Source has DLX, but DLQ not declared/bound | No target queue | Do **not** assume "rejected" means DLQ saved |
| **F-02** | Wrong DLX name or exchange does not exist at dead-letter time | Message may be dropped | Topology alert, routing test |
| **F-03** | Wrong dead-letter routing key | Message does not enter expected DLQ | Inspect binding and DLQ |
| **F-04** | `basicReject(tag,true)` | Requeued to source, not in DLQ yet | Source Unacked/Ready and redelivery |
| **F-05** | `basicAck` | No DLQ | Message completed |
| **F-06** | Per-message TTL expires | Dead-lettered as expired | `x-death.reason=expired` |
| **F-07** | Entire queue `x-expires` | Queue deleted, messages not dead-lettered | Lab resource deletion test |
| **F-08** | `max-length + drop-head` | Oldest message dead-lettered | `x-death.reason=maxlen` |
| **F-09** | `max-length + reject-publish` | New publish rejected | Publisher confirm NACK/flow; not DLQ by default |
| **F-10** | Quorum exceeds delivery-limit | Dead-lettered or discarded | `x-death.reason=delivery_limit` if delivered to DLQ |
| **F-11** | Default dead-letter, target down | Loss risk during transfer | No at-least-once promise |
| **F-12** | Source quorum at-least-once, target down | Source retains pending, retries on recovery | Target eventual receipt; source backlog |
| **F-13** | At-least-once DLX, target confirm lost | Possible duplicate in DLQ | Idempotency by `eventId` |
| **F-14** | Switch `overflow=drop-head` while pending items exist | Pending items may be deleted | Policy change blocked/alerted |
| **F-15** | Fanout DLX to two targets, one target rejects | Partial target success/pending per strategy | Count `eventId` in each DLQ |
| **F-16** | DLX routes in a loop back to source | Dead-letter cycle | Broker cycle detection and no infinite loop |
| **F-17** | Operator replays without confirms | Unknown outcome / loss risk | Confirm-first republish design |
| **F-18** | DLQ `max-length`/TTL too small | Dead letters may be evicted at destination | Retention policy, alerts |
| **F-19** | Consumer schema error, Spring AUTO default requeue | Hot retry instead of DLQ | `AmqpRejectAndDontRequeueException` or error policy |
| **F-20** | Duplicate logical event in DLQ | Possible duplicates from retries | Unique `eventId`/replay idempotency |

### 15.1. Testing "DLX Exists" Is Not Enough

An integration test that only checks `exchangeDeclarePassive("orders.dlx")` without testing the binding to the DLQ **does not prove messages will reach the DLQ**.

At a minimum, you must:

1. Publish a message with a unique `eventId`.
2. Wait for the initial publisher confirm if using confirms.
3. Reject with `requeue=false` at the source.
4. Wait for the exact message to appear in the DLQ.
5. Verify `x-death.queue` and `x-death.reason`.
6. ACK the DLQ message after collecting results.
7. Include negative tests for missing bindings and unavailable targets.

### 15.2. Do Not Evaluate Tests by `Ready=0` Alone

`source Ready=0` can mean:

- Consumer currently holds it Unacked.
- Message was ACKed normally.
- Message expired.
- Message was dead-lettered to the DLQ.
- Message was dropped due to broken topology or queue policy.
- Message was never routed into the source queue.

**The oracle must include message identity + source + reason + target.** If a test pushes from two sources into one DLQ, it must distinguish the corresponding `x-death.queue`.

## 16. Observability and Alerting

### 16.1. Broker Metrics

| Metric / Observation | Question |
|---|---|
| Source `messages_ready` | Is the work queue accumulating backlog? |
| Source `messages_unacknowledged` | Have consumers received messages without ACKing yet? |
| DLQ `messages_ready` | How many dead letters await triage? |
| DLQ `messages_unacknowledged` | Is a triage consumer holding messages? |
| DLQ oldest message age | Are failed events sitting unhandled for too long? |
| Dead-letter reasons | What are the rates of `rejected`, `expired`, `maxlen`, `delivery_limit`? |
| Dead-letter transfer failures | Missing DLX route, target unavailable/rejecting? |
| Quorum source pending dead letters | Is at-least-once transfer backed up? |
| Publisher confirms/returns | Were initial publishes routed/ACKed properly? |
| Queue overflow/disk/memory alarms | Are the DLQ or source approaching limits? |
| Retry/replay attempts | Is there a reprocessing loop or storm? |
| Event idempotency duplicates | Did dead-lettering/replay cause duplicate side effects? |

Exact metric names depend on the RabbitMQ exporter and instrumentation; do not claim every row in the table is a built-in metric name. Avoid using `messageId` as a high-cardinality Prometheus label; put `eventId` in access-controlled logs/traces instead.

### 16.2. Read-Only Commands on a Lab Vhost

```bash
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_queues -p / name type durable messages_ready messages_unacknowledged
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p /
```

Trailing `\` line continuations (if used in Bash) do not apply verbatim in Windows PowerShell. CLI column names can vary across RabbitMQ versions; check `--help` as needed.

**Never use `purge`, `delete`, or `down -v` to "inspect" a DLQ.** Those are data-destructive operations and do not produce dead letters.

### 16.3. Alert by Cause, Not Only by Count

Operational examples:

- Sudden spike in `dead_letter_rejected_rate`: likely a schema/consumer bug.
- Spike in `dead_letter_expired_rate`: producer sending too fast or consumers unable to keep up with TTL.
- Spike in `dead_letter_delivery_limit_rate`: poison retry loop / consumer crash.
- `dlq_oldest_age` breaching SLO: triage backlog.
- Quorum source pending dead letters increasing while DLQ Ready=0: target routing/confirm may be failing.
- One DLX routes to multiple DLQs, yet only one target has the `eventId`: check target availability/overflow and strategy.

### 16.4. Tracing a Single Dead Letter

Logs should include:

```json
{
  "eventId": "E-101",
  "sourceQueue": "orders.work",
  "deadLetterExchange": "orders.dlx",
  "deadLetterRoutingKey": "dead.orders",
  "deadLetterTarget": "orders.dlq",
  "deadLetterReason": "rejected",
  "consumer": "orders-worker",
  "businessErrorCode": "INVALID_SCHEMA",
  "replayAttemptId": null
}
```

Do not log full payloads by default when they contain PII, secrets, or payment data.

## 17. DLQ Security and Data Retention

A DLQ often holds **failed data that the main path could not process**. Sometimes that is the most sensitive data: malformed tokens, invalid request bodies, customer payloads, or poison messages.

Requirements:

- Appropriate dedicated vhosts and user permissions.
- TLS for client/broker, no hardcoded production secrets.
- Intentional DLQ retention (TTL/limits per data policy), recognizing that retention may drop messages.
- Encrypt sensitive data per system regulations.
- Restrict who can use Management UI `Get messages`.
- Audit viewing, downloading, replaying, and purging messages.
- Never route messages across tenants past permission boundaries.
- Data minimization: if long-term auditing is needed, consider storing metadata/hashes instead of full payloads.
- Quotas so mass failures do not exhaust disk and trigger broker alarms.

**A DLQ is not permanent archive storage.** If long-term retention or lossless auditing is required, use a separate durable storage and backup strategy rather than merely `x-message-ttl=-1` or omitting TTL.

## 18. Practice Exercises

### Exercise A — Draw DLX and DLQ

Given:

```text
Queue A: invoices.work
DLX: invoices.failed.exchange (direct)
DLQ: invoices.parking
Dead-letter routing key: invoice.failed
```

Draw at minimum:

1. Publisher exchange → Queue A.
2. Queue A → DLX on reject false.
3. Binding DLX → DLQ with the appropriate routingKey.
4. Normal consumer and DLQ consumer/triage.

**Suggested answer:** DLX is an **exchange**; DLQ is a **queue**; both source config and a binding are needed.

### Exercise B — Identify Triggers

Which cases automatically dead-letter?

1. `basicAck(tag,false)`.
2. `basicReject(tag,false)`.
3. `basicNack(tag,false,true)`.
4. Message exceeds `x-message-ttl`.
5. Queue exceeds `x-expires`.
6. Queue `max-length + drop-head` drops an old message.
7. Quorum message exceeds delivery-limit.
8. Publisher `mandatory=true` receives `basic.return` because no binding exists.

**Answer:** (2), (4), (6), (7) are cases that can trigger dead-lettering if broker/source config allows; (1), (3), (5), (8) do not directly create DLX transfers.

### Exercise C — DLX Exists Without a DLQ

A source queue has `dead-letter-exchange=orders.dlx`. The exchange already exists, but no target queue is bound yet.

1. Does `basicReject(tag,false)` automatically create `orders.dlq`?
2. Is the message guaranteed to stay in the source queue?
3. How do you fix the topology without changing business handler code?
4. What must the test oracle verify?

### Exercise D — TTL and Queue Expiry

A queue has `x-message-ttl=5000` and `x-expires=60000`.

1. When can an unconsumed message be dead-lettered due to TTL?
2. When the entire queue is deleted because it went unused long enough, are remaining messages dead-lettered?
3. Does the original message TTL continue taking effect inside the DLQ after dead-lettering?
4. Can the DLQ define its own TTL, and what is the retention consequence?

### Exercise E — Explaining `x-death`

A message in the DLQ contains:

```text
x-death:
  - queue: orders.retry.wait
    reason: expired
    count: 2
  - queue: orders.work
    reason: rejected
    count: 2
```

Explain:

- How many dead-letter events can be inferred per queue/reason pair?
- Can you infer that the consumer handler ran exactly four times?
- If the application publishes a brand-new message again, is the history always updated automatically like broker DLX?

**Answer:** `count` is compacted by queue/reason; it is not the number of handler runs or application attempts.

### Exercise F — One DLX, Two DLQs

Design a `fanout` DLX routing one dead letter to `parking.dlq` and `audit.dlq`. If the audit target is full and rejects publishes, describe the difference between default at-most-once and source quorum at-least-once regarding partial success, pending items, and duplicates.

### Exercise G — When to Use Policies

A team hardcoded `x-dead-letter-exchange=legacy.dlx` at queue creation and now wants to use `orders.dlx` via policy.

1. If a policy is added, which value takes precedence?
2. Why might redeclaring the same queue with different `x-arguments` fail?
3. What should the migration/config plan look like?
4. Why must you not arbitrarily delete a production queue to change an argument?

### Exercise H — Spring Exception and Requeue

A Spring AUTO listener throws `RuntimeException` on invalid schema. The message keeps redelivering instead of entering the DLQ.

1. Why can this happen?
2. Which part does `AmqpRejectAndDontRequeueException` solve?
3. Besides the exception, what topology configuration is still needed?
4. How should transient retries be designed differently from permanent schema errors?

### Exercise I — Quorum At-Least-Once DLX

A source quorum queue uses `dead-letter-strategy=at-least-once` and `overflow=reject-publish`. The target DLQ lacks an online quorum.

1. Can the source retain pending dead letters?
2. Do they count against queue limits?
3. If the target received the message but the confirm was lost, can duplicates appear?
4. If `overflow=drop-head` is changed while items are pending, what is the risk?
5. Why does the DLQ consumer need idempotency?

### Exercise J — Inspection and Replay

Design a runbook for 100 messages with `reason=rejected` caused by a v2 schema not yet supported by the consumer. Specify how to:

- Identify which schema version failed.
- Fix the consumer/producer at the proper source.
- Verify `eventId` and business state before replay.
- Publish with confirms and mandatory routing checks.
- ACK the DLQ **after** appropriate republish proof.
- Record audit/`replayAttemptId`, idempotency, and per-aggregate ordering.
- Halt the batch if NACK/RETURN occurs or downstream is overloaded.

## 19. Frequently Asked Questions

### 19.1. Is a DLX a queue that stores failed messages?

No. A DLX is an **exchange**: messages are republished through it by the broker and then routed according to bindings. The DLQ is the queue that stores messages.

### 19.2. Can I create a queue named `orders.dlx`?

You can name a queue that way, but a name does not turn it into an exchange. `dead-letter-exchange=orders.dlx` requires an **exchange** with that name. A queue of the same name cannot substitute for an exchange.

### 19.3. Must the queue be named `*.dlq`?

No. `orders.parking` is still a dead-letter destination if bound properly to the DLX. Naming only aids operations and identification.

### 19.4. Can one DLX serve multiple source queues?

Yes. Multiple source queues can use the same exchange; use routing keys, topic patterns, or headers to separate target queues. Inspect `x-death` metadata to know which queue a message came from.

### 19.5. Can one dead letter go to multiple queues?

Yes. Like any exchange, a DLX can fan out to multiple queues according to bindings. Each target has its own retention and availability.

### 19.6. Does rejecting with `requeue=true` put a message into the DLQ?

Not immediately. It returns the message to the source. Later, quorum delivery-limit may trigger the DLX depending on version/policy, but not every requeue creates a dead letter.

### 19.7. Does deleting a queue move messages to the DLQ?

No. Resource deletion/purge and queue expiry are not dead-lettering mechanisms; backup/recovery or separate migration procedures are required.

### 19.8. Does a publisher confirm ACK guarantee a dead letter reached the DLQ?

No. The initial publisher confirm applies only to the **initial publish**. Dead-lettering happens later via a separate internal mechanism with its own safety semantics.

### 19.9. Why is the DLQ empty even though messages were rejected from the work queue?

Check source DLX config, policy overrides, exchange existence, routing key, binding, target type/availability, permissions, queue TTL/overflow, and whether `requeue=false` actually occurred. `DLQ Ready=0` can also happen because a DLQ consumer already read and ACKed the message.

### 19.10. Does quorum at-least-once make the DLQ exactly-once?

No. Internal retries upon ambiguous confirms can create duplicates. Consumer idempotency and stable `eventId` values are still required.

### 19.11. Can a DLQ automatically return messages to the work queue?

Only when an explicit retry topology/policy or application handles it. A standalone DLQ itself has **no "retry back" feature**.

### 19.12. Should a DLX send all failed messages to one shared queue?

Depends on security, retention, and operational capacity. An overly large shared DLQ is hard to categorize, easily mixes sensitive payloads across teams, and becomes a bottleneck. Partition by service/tenant/severity where appropriate.

## 20. Implementation Checklist

- [ ] Clearly defined source queue, DLX **exchange**, DLQ **queue**, and bindings.
- [ ] `dead-letter-exchange` configured on the **source queue**, not confused with the target queue.
- [ ] `dead-letter-routing-key` matches the exchange type/bindings; default behavior when omitted is understood.
- [ ] DLX and DLQ already exist when dead-lettering occurs; monitoring exists for topology drift.
- [ ] Production prefers RabbitMQ policies; precedence with hard-coded `x-arguments` is understood.
- [ ] Existing queues are not redeclared with incompatible arguments expecting automatic broker migration.
- [ ] RabbitMQ user has required configure/read/write permissions without overly broad grants.
- [ ] Consumers distinguish ACK, reject no-requeue, nack, and requeue accurately.
- [ ] Never use infinite `basicNack(requeue=true)` loops on permanently invalid payloads.
- [ ] Message TTL vs. queue TTL is understood; `x-expires` does not dead-letter queue contents.
- [ ] Checked max-length/overflow and target DLQ capacity.
- [ ] Parsed `x-death` and understood `count` is not handler retry count.
- [ ] Alerts configured for reasons `rejected`/`expired`/`maxlen`/`delivery_limit` and DLQ oldest age.
- [ ] Initial publisher confirms are never used to claim DLX transfer succeeded.
- [ ] Where at-least-once transfer is required, evaluated source quorum, strategy, and `reject-publish`.
- [ ] With quorum at-least-once DLX, accounted for pending dead letters consuming resources and producing duplicates.
- [ ] Never switch `at-least-once` → `at-most-once` or `reject-publish` → `drop-head` without assessing pending items.
- [ ] Defined DLQ retention, triage/replay workflow, auditing, and secure access control.
- [ ] Replays preserve stable `eventId`, use publisher confirms, mandatory return checks, and consumer idempotency.
- [ ] Avoided infinite DLX cycles; retry queues have max attempts/backoff.
- [ ] Tested reject false, expired TTL, no-binding, target unavailable, and duplicate scenarios.
- [ ] Labs use isolated queue/exchange suffixes and never purge/delete production resources.
- [ ] No secrets/PII written to logs or high-cardinality metric labels.
- [ ] Backup/DR procedures defined if the DLQ holds evidence needing long-term retention.

## 21. Summary and References

**Six Key Takeaways:**

1. **A DLX is not a DLQ.** A DLX is an ordinary exchange used by the broker to route dead-lettered messages; a DLQ is a destination queue created and bound by the application. Declaring only a DLX **does not automatically create a DLQ**.
2. **Dead-lettering requires a valid trigger:** `reject/nack(requeue=false)`, message TTL, queue length overflow, or quorum delivery-limit. ACKs, normal requeues, and queue expiry **do not automatically send messages to a DLQ**.
3. **Topology and routing determine the outcome:** `dead-letter-exchange` on the source, `dead-letter-routing-key`, and bindings at the target; a DLX can route to 0, 1, or multiple queues.
4. **`x-death` records cause and origin**, but does not equal business handler invocation count; consumers/replays must preserve `eventId` and idempotency.
5. **Default dead-lettering does not guarantee at-least-once forwarding safety.** A source quorum queue can enable at-least-once DLX when configured properly, but pending items, duplicates, backlogs, and policy changes must be managed.
6. **A DLQ is an operational tool, not an automatic retry system.** Distinguish parking, retry delay, and audit queues; implement retention, topology checks, confirmed replays, and incident runbooks.

Official documentation to consult for your exact RabbitMQ and Spring AMQP versions:

1. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX definition, four triggers, policy vs. x-arguments, routing, `x-death`, safety, and dead-letter cycles.
2. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-least-once dead-lettering, delivery-limit, internal confirms, pending retention, and RabbitMQ 4.3+ delayed retry.
3. [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL vs. queue TTL, per-message expiration, and expiry semantics.
4. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `drop-head`/`reject-publish` overflow, max-length, and dead-lettering.
5. [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout routing and the default exchange.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): reject/nack, requeue, delivery tags, publisher confirms.
7. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, retries, duplicates, and at-least-once processing conditions.
8. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel lifecycle, `basicGet`, ack/nack, confirms.
9. [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): vhosts and configure/read/write permissions for queues/exchanges.
10. [Spring AMQP — Declaring Exchanges, Queues and Bindings](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder`, `Declarables`, `RabbitAdmin`, and topology.
11. [Spring AMQP — Listener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `AmqpRejectAndDontRequeueException`, conditional rejection, and DLQs.
12. [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): ACK timing, rollback/requeue, and DB coordination limits.
13. [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): Spring AUTO/MANUAL, requeue/reject, and error policies.

Understanding precisely that **a DLX is the broker's mechanism using an exchange to route** while **a DLQ is the actual queue storing and handling failed messages** prevents the two biggest misconceptions: thinking reject creates storage automatically, and thinking having a DLQ guarantees no message loss. A solid design verifies **triggers, source policies, exchange routing, destination queues, forwarding safety levels, and replay workflows** — rather than relying solely on a queue's name.
