# Combining Mandatory Returns with Confirms to Detect Misrouting in RabbitMQ

## 1. The Problem: Publisher Receives ACK Yet the Business Queue Stays Empty

An order service publishes an `OrderCreated` event to RabbitMQ:

```text
Exchange:     orders.events (direct)
Routing key:  orders.created
Target queue: orders.notifications.q
```

The publisher enables **publisher confirms** and receives `basic.ack`. The service logs "Published successfully." However, a configuration typo left the exchange binding as `order.created` (missing the `s`), so the queue receives nothing. Why did **the broker still ACK**?

Because there are **two distinct questions**:

1. **Did the broker process the publish and confirm responsibility under publisher confirm semantics?** That is the scope of `basic.ack`/`basic.nack` in **publisher confirms**.
2. **Was the message routed to at least one queue?** That is what **`mandatory=true` + `basic.return`** detects when no valid route exists.

Checking only publisher confirms can miss **unroutable** messages. Listening only for returns lacks confirmation of whether the broker ACKed or NACKed the publish. You must combine **two independent yet time-ordered signals**, while remembering that neither **confirms the consumer completed business processing**.

### Learning Objectives

After this lesson, you can:

1. Explain the distinct roles of `mandatory`, `basic.return`, and publisher confirm `ack` and `nack`.
2. Predict publish outcomes across bindings, exchanges, alternate exchanges, and queue types.
3. Understand the **return-before-confirm** ordering of an unroutable message when using mandatory and confirms.
4. Build a state machine distinguishing `ROUTED_AND_CONFIRMED`, `UNROUTABLE`, `NACKED`, and `UNKNOWN`.
5. Practice with Java RabbitMQ Client and Spring AMQP using correlation IDs, `multiple` handling, returns, and timeouts.
6. Design testing, monitoring, retry/outbox, security, and operations to avoid falsely claiming a message reached the intended service.

## 2. From Publisher to Queue: At Least Two Checkpoints

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant X as Exchange
    participant Q as Queue
    participant C as Consumer
    P->>X: basic.publish(exchange, routingKey, mandatory=true)
    alt Matching binding
        X->>Q: Route message
        X-->>P: Publisher confirm basic.ack
        Q->>C: Deliver message
        C-->>Q: Consumer basic.ack after processing
    else No destination queue
        X-->>P: basic.return(NO_ROUTE)
        X-->>P: Publisher confirm basic.ack (can still ACK)
    end
```

The diagram simplifies the message path and omits that publisher confirms may be delayed by persistence or replication. `basic.return` applies to messages that **cannot be routed to any queue** under `mandatory` semantics; publisher confirms report publish processing outcomes and are **not synonymous** with consumer acknowledgements.

### 2.1. Terms That Must Never Be Conflated

| Term | Belongs To | Meaning | Does Not Guarantee |
|---|---|---|---|
| `routingKey` | Publish call | Key used for exchange routing | That payload matches business tenant/event |
| Binding key | Broker topology | Rule linking exchange to queue | That queue is healthy or consumer finished |
| `mandatory` | Per-publish flag | Requests broker return message if it reaches no queue | That broker will hold or retry message until a route appears |
| `basic.return` | Broker → publisher | Reports unroutable message with reason/message | Whether publish attempt was confirmed/NACKed |
| Publisher `basic.ack` | Broker → publisher with confirms on | Broker confirms publish per relevant semantics | Destination queue exists without checking returns; consumer committed |
| Publisher `basic.nack` | Broker → publisher with confirms on | Broker did not confirm attempt succeeded | That message definitely never appeared anywhere |
| Consumer `basic.ack` | Consumer → broker | Consumer confirms delivery processed per app contract | Publisher knows business committed without another channel |

**A message can be routed to multiple queues** (e.g., via topic/fanout or multiple matching bindings). With `mandatory`, **as long as at least one destination queue receives it via routing**, the broker does not return the whole message just because one expected business queue lacks a binding. This is a critical limit: `mandatory` detects **zero routes**, not **every kind of misrouting**.

## 3. How Do the Mandatory Flag and `basic.return` Work?

### 3.1. The `mandatory` Flag on Publish

In RabbitMQ Java Client:

```java
channel.basicPublish(
    "orders.events",       // exchange must exist
    "orders.created",      // routing key
    true,                  // mandatory = true
    properties,
    body
);
```

When `mandatory=true` and no queue is routed from the exchange (including any alternate routing paths), RabbitMQ returns the message to the publisher via `basic.return`. If `mandatory=false`, an unroutable message may be silently dropped **while the publisher confirm still ACKs**.

**The `mandatory` flag does not create queues or bindings**, does not validate expected service names, and does not hold messages waiting for consumers. The publisher must register a return listener or equivalent return callback; otherwise, the application may remain blind to unroutable events at the business layer.

### 3.2. Fields of a Returned Message

The `basic.return` callback typically provides:

| Field | Example | Diagnostic Value |
|---|---|---|
| `replyCode` | `312` | Routing error code; `NO_ROUTE` is typically 312 |
| `replyText` | `NO_ROUTE` | Reason the message could not be routed |
| `exchange` | `orders.events` | Target exchange published to |
| `routingKey` | `orders.cretaed` | Spot typos or binding mismatches |
| `properties` | `messageId`, `correlationId` | Match return back to business event/publish attempt |
| `body` | Original JSON/binary | Content returned by broker; **do not log sensitive data** |

In Java client, `ReturnCallback` handles a `Return` object containing these fields. In Spring AMQP, returned messages can also attach to `CorrelationData` when publisher returns/correlation are properly configured.

### 3.3. A Return Is Not a NACK

A returned message **can still** be confirmed by the broker with a publisher `ack` for the publish attempt. This is a **valid** outcome:

```text
PUBLISH: exchange=orders.events, key=orders.unknown, mandatory=true
RETURN: 312 NO_ROUTE (no destination queue)
CONFIRM: ACK          (broker processed the publish)
```

The application must mark this attempt as **failed to reach a queue** rather than "successfully published to business consumer." A confirm `ACK` does not erase a `basic.return`.

If the broker sends `nack` because it cannot take responsibility for a publish, that is a different failure category. If the publisher loses connection before learning the outcome, that is an **unknown** state requiring reconciliation rather than assuming it was never sent.

## 4. Publisher Confirms: ACK/NACK and Their Scope

### 4.1. Enabling Confirm Mode on a Channel

```java
channel.confirmSelect();
```

Once confirm mode is enabled, the broker can emit `basic.ack` or `basic.nack` for publishes **on that specific channel**. The delivery tag in a publisher confirm is the channel's **publish sequence number**, not a **consumer delivery tag**.

A channel can have many publishes awaiting confirms. The broker can batch confirmations using `multiple=true`:

```text
ack(tag=15, multiple=false) → publish sequence 15 only
ack(tag=20, multiple=true)  → all UNCONFIRMED publishes with seq <= 20
```

When handling confirms asynchronously, clear pending sequences once only; never release just one permit when `multiple=true` or double-release for already settled sequences.

### 4.2. What Confirms Do Not Say

**A publisher confirm `ack` does NOT mean:**

- Queue `orders.notifications.q` definitely received the message.
- The consumer is online.
- The consumer received, processed, or acknowledged the message.
- The consumer's database transaction committed.
- Duplicate messages cannot happen if the publisher retries after a lost confirm.
- The message will live forever: TTL, max length, overflow, consumer ack, DLX, or queue deletion can alter state after confirm.

For messages sent to durable classic queues or quorum queues, broker confirm timing aligns with that queue type's storage semantics, yet **broker confirmation is not a transaction with the business database**. For end-to-end reliability, combine durable topology, appropriate persistent messages/quorums, confirms, consumer ack/idempotency, and an outbox.

## 5. Truth Table: Combining Return with Confirm

Assuming publish to an **existing exchange**, `confirmSelect` enabled, return callback registered, and no other protocol error:

| Mandatory | Destination Queue After Routing? | Return | Possible Confirm | Publisher Conclusion |
|---|---|---|---|---|
| `false` | Yes | No | `ack` | Broker accepted publish; no mandatory routing signal |
| `false` | No | No | **Still may `ack`** | Message may be dropped; confirms alone miss unroutable |
| `true` | Yes | No | `ack` | Broker accepted publish, at least one destination queue matched |
| `true` | No | **Yes** (`NO_ROUTE`) | **Still may `ack`** | **UNROUTABLE**: must handle routing failure |
| `true` | No or other publish error | Depends on case | `nack` | **NACKED**: broker did not confirm publish; reconcile |
| `true` | Unknown | Unknown | Missing due to timeout/disconnect | **UNKNOWN**: cannot assert routed or unrouted |

Every row with `ack` remains subject to queue/broker conditions and post-publish message lifecycle. `ack` never means consumer ACK.

### 5.1. Recommended State Machine for One Publish Attempt

```mermaid
flowchart TD
    P["Publish with mandatory=true<br/>register pending + correlation"] --> W["WAITING_CONFIRM"]
    W -->|"basic.return"| R["Set returned/unroutable=true<br/>still await confirm"]
    W -->|"confirm ACK, no return"| OK["ROUTED_AND_CONFIRMED"]
    R -->|"confirm ACK"| UR["UNROUTABLE_CONFIRMED"]
    W -->|"confirm NACK"| N["NACKED"]
    R -->|"confirm NACK"| N
    W -->|"timeout / disconnect"| U["UNKNOWN"]
    R -->|"timeout / disconnect"| U
```

These states are an **application contract**, not built-in RabbitMQ labels. After a return before confirm, you **already know the message had no destination queue**, though you still await the broker's publish confirmation. Once confirm `ack` arrives, the final outcome remains **unroutable**—never success.

**Mark a publish accepted with a route only when all hold:**

1. The broker returns publisher confirm `ack`.
2. No `basic.return` arrived for that attempt, **with `mandatory` and returns configured properly**.
3. The system accepts "valid route" as **at least one destination queue**, or pairs it with topology/expected-destination verification when stricter guarantees are needed.

If an exchange routes to the **wrong queue**, conditions (1)–(2) still pass. Test bindings, vhost, schemas, tenant authorization, and queue names to catch business-level misrouting.

## 6. When Does a Return Appear, and When Does It Not?

### 6.1. Direct Exchange: Exact Match

Suppose exchange `lab.orders.direct` has one binding:

```text
lab.orders.direct --[orders.created]--> lab.orders.created.q
```

| Routing Key on Publish | Mandatory | Outcome |
|---|---|---|
| `orders.created` | `true` | Routes to `lab.orders.created.q`, no return |
| `orders.cretaed` | `true` | No matching binding, `basic.return` |
| `Orders.created` | `true` | Mismatch due to case sensitivity, `basic.return` |
| `orders.*` | `true` | Mismatch: `*` is not a wildcard in direct exchanges |
| `orders.cretaed` | `false` | Unrouted; no return since mandatory is off |

**Binding keys** are broker configuration; **routing keys** are per-publish arguments. The broker does not inspect `eventType` inside JSON bodies to locate queues.

### 6.2. Topic/Fanout: "Routable" Does Not Mean "Right Service"

With a topic exchange, binding `orders.*` matches `orders.created`, `orders.cancelled`, and any event with one word after `orders.`. If a developer accidentally binds an overly broad `orders.#`, a reporting queue might swallow events meant only for another consumer.

With a fanout exchange, the routing key typically has no effect on routing. As long as one queue is bound, the message is routed; **no `basic.return` will fire** even if the publisher picked the wrong business routing key.

`mandatory` **does not validate target queue lists**; it only reveals when zero queues matched. Requirements like "both billing and audit must receive" require integration tests, topology audits, and potentially separate downstream business acknowledgements.

### 6.3. Alternate Exchanges Change What "Unroutable" Means

RabbitMQ allows configuring an **alternate exchange (AE)** on a primary exchange. Messages matching no binding on the primary exchange are routed through the AE instead:

```mermaid
flowchart LR
    P["Publisher: orders.unknown"] --> X{"Direct exchange<br/>orders.events"}
    X -->|"No primary binding match"| AE{"Alternate exchange<br/>orders.unrouted"}
    AE -->|"routes successfully"| PARK[("orders.unrouted.q")]
    X -->|"valid binding"| NORMAL[("orders.created.q")]
```

If the AE delivers the message to `orders.unrouted.q`, the publish **has a destination queue**, so normally **no `basic.return` is emitted**. Confirm may ACK. Yet the message **never entered the expected business queue**.

This is very useful when intentionally designing a **parking queue** for unmatched messages. However:

- Publishers must realize an AE absorbs routing misses instead of firing `basic.return`.
- Operations must monitor the AE queue and maintain an investigation/replay procedure.
- If the AE itself has no valid route, the message may still be returned when `mandatory` is enabled.
- Never call `basic.return` "dead-lettering": **exchange alternate routing** and **queue dead-lettering** are two distinct mechanisms.

### 6.4. Non-Existent Exchange: Not a Normal `NO_ROUTE`

If a publisher sends to an exchange that **does not exist in the vhost**, the broker can close the channel with `NOT_FOUND`. That is a **protocol/topology error**, not a valid exchange lacking bindings. `mandatory=true` does not turn a missing-exchange error into a guaranteed `basic.return(NO_ROUTE)`.

Likewise, an existing exchange where the user lacks write permissions can trigger `ACCESS_REFUSED`/channel closure or impact the connection. Redeclaring an exchange with a mismatched type causes `PRECONDITION_FAILED`. Always separate protocol errors, permission errors, routing misses, and post-routing drops.

### 6.5. Queue Received It, Then the Message Disappeared

A publisher can get an ACK with no return for a properly routed message, yet afterward:

- A consumer received and ACKed very quickly, leaving `Ready=0`.
- TTL expired before an operator opened the UI.
- Queue max length/overflow dropped or dead-lettered the message.
- A worker ACKed at the wrong time, removing the message without finishing business logic.
- An operator purged or deleted the queue in a lab.

Therefore, **an empty queue after publishing does not prove the message was unroutable**. Inspect publisher returns, exchanges/bindings, deliver/ack rates, queue policies, and logs rather than looking only at `Ready`.

## 7. Event Ordering: Return Before Publisher Confirm

### 7.1. Why Can the Two Signals Be Paired?

RabbitMQ defines frame ordering on the same publish/channel: **if a mandatory message is returned because there is no route, `basic.return` is sent before the corresponding publisher confirm**. Thus, the client can record the returned flag before finalizing the outcome when the confirm arrives.

```mermaid
sequenceDiagram
    autonumber
    participant APP as Publisher app
    participant B as RabbitMQ broker
    APP->>B: basic.publish(seq=51, mandatory=true)
    Note over B: No matching binding
    B-->>APP: basic.return(NO_ROUTE)
    Note over APP: Mark attempt as returned
    B-->>APP: basic.ack(deliveryTag=51)
    Note over APP: Confirm ACK + returned = UNROUTABLE
```

Note that ordering is a **protocol/broker-level guarantee for the corresponding frames**. In multithreaded apps or frameworks with asynchronous callbacks, use thread-safe synchronization rather than interpreting cross-thread logs as an absolute timeline.

### 7.2. `basic.return` Does Not Contain the Publish Sequence Number

This is a major challenge when **sending multiple messages concurrently on the same channel**:

- Publisher confirms carry the **sequence number** (confirm delivery tag).
- `basic.return` carries **properties, body, exchange, and routing key**, but **not the publisher confirm sequence number directly**.

Consequently, you cannot match returns to confirms simply by "counting recent returns" when multiple publishes are outstanding. Practical approach:

1. Assign a **stable `eventId`** for business logic, e.g., `evt-order-1001`.
2. Assign a **unique `publishAttemptId` per publish attempt**, including retries, e.g., a UUID.
3. Before publishing, map `publishSeqNo → PendingAttempt` and `publishAttemptId → PendingAttempt`.
4. Put `publishAttemptId` in a message property preserved on return, such as `correlationId`, while keeping `eventId` in `messageId`.
5. The return callback looks up the attempt by `correlationId` and sets `returned`. The confirm callback looks up by sequence number and settles ACK/NACK.
6. With `multiple=true`, process **all unsettled sequences ≤ tag**, releasing memory/permits once each.

```text
Business event ID: evt-order-1001       (kept across retries)
Publish attempt 1: correlationId=A1    (seq=51 on this channel)
Publish attempt 2: correlationId=A2    (seq=79 on new channel)

Return for A1: lookup by correlationId=A1
Confirm seq=51: lookup pendingBySeq[51]
```

Never reuse one shared `correlationId` across retry attempts of the same `eventId` if multiple attempts can be outstanding concurrently; otherwise you cannot tell which attempt was returned.

### 7.3. A Tightly Defined State Machine

| Incoming Event | Prior State | Correct Handling |
|---|---|---|
| Return for attempt A | `WAITING_CONFIRM` | Set `returned=true`, store reply code/key, **do not release pending confirm yet** |
| Confirm ACK for A | `WAITING_CONFIRM`, not returned | Settle `ROUTED_AND_CONFIRMED` within mandatory/return scope |
| Confirm ACK for A | Already `returned=true` | Settle `UNROUTABLE_CONFIRMED`; never mark success |
| Confirm NACK for A | Any unsettled state | Settle `NACKED`; route to reconcile/retry workflow |
| Timeout or connection closed | No final outcome | Transition to `UNKNOWN`, retire/reconcile old channel generation |
| Return matches no attempt | No matching correlation | Alert on mismatch; never guess target message by callback order |

Remove `PendingAttempt` from the map only upon reaching a final outcome or handing off to a **durable recovery store**. On timeout, freeing RAM **does not mean** the broker missed the message; stop/supervise the channel and reconcile via outbox.

## 8. Java RabbitMQ Client: Minimal Lab with Mandatory + Confirms

This example uses Java 17+ and `com.rabbitmq:amqp-client` (5.x API). The lab broker/vhost must permit declaring exchanges/queues/bindings and publishing. `RABBITMQ_URI` is an environment variable; **never commit passwords to source control**.

The example uses **one publisher thread and one waiting publish at a time**, allowing `waitForConfirmsOrDie` to correlate returns cleanly. One return callback is registered **once** on the channel; each send sets its own `messageId` to look up results.

### 8.1. Complete Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class MandatoryConfirmLab {
    private static final String EXCHANGE = "lab.mandatory.orders.x";
    private static final String QUEUE = "lab.mandatory.orders.q";
    private static final String CORRECT_KEY = "orders.created";

    private static void publishOnce(
        Channel channel,
        String routingKey,
        ConcurrentMap<String, String> returns
    ) throws Exception {
        String eventId = UUID.randomUUID().toString();
        String body = "{\"eventId\":\"" + eventId + "\"}";

        AMQP.BasicProperties properties =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        channel.basicPublish(
            EXCHANGE,
            routingKey,
            true, // mandatory: request basic.return if unroutable
            properties,
            body.getBytes(StandardCharsets.UTF_8)
        );

        // Synchronous per turn: broker may send return before confirm.
        // On NACK/timeout, method throws; do NOT treat as success.
        channel.waitForConfirmsOrDie(5_000);

        String reason = returns.remove(eventId);
        if (reason != null) {
            System.out.printf(
                "UNROUTABLE eventId=%s key=%s reason=%s%n",
                eventId, routingKey, reason
            );
        } else {
            System.out.printf(
                "CONFIRMED_WITH_ROUTE eventId=%s key=%s%n",
                eventId, routingKey
            );
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        ConcurrentMap<String, String> returnedByMessageId =
            new ConcurrentHashMap<>();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                QUEUE, true, false, false, null
            );
            channel.queueBind(QUEUE, EXCHANGE, CORRECT_KEY);

            channel.confirmSelect();
            channel.addReturnListener(returned -> {
                AMQP.BasicProperties p = returned.getProperties();
                String id = p == null ? null : p.getMessageId();
                if (id == null) {
                    System.err.println("Return missing messageId");
                    return;
                }
                returnedByMessageId.put(
                    id,
                    returned.getReplyCode() + " " +
                    returned.getReplyText()
                );
                // Do not log full returned.getBody() or secrets.
            });

            publishOnce(
                channel, "orders.created", returnedByMessageId
            );
            publishOnce(
                channel, "orders.cretaed", returnedByMessageId
            );
        }
    }
}
```

### 8.2. Expected Output

With the declared topology and no alternate exchange:

```text
CONFIRMED_WITH_ROUTE eventId=<UUID-1> key=orders.created
UNROUTABLE eventId=<UUID-2> key=orders.cretaed reason=312 NO_ROUTE
```

In the RabbitMQ Management UI, with no consumers and no TTL/overflow policy, `lab.mandatory.orders.q` receives **one message** (the valid key). The typo message **does not enter the queue**. Both publishes can receive broker publisher confirm ACKs.

**Exact demo limitations:**

- Only **one outstanding publish at a time**, because `waitForConfirmsOrDie` runs right after publishing. For concurrent sends, use the attempt-ID return/confirm correlation in Section 9.
- `messageId` is freshly generated per demo call so returns can look it up; production keeps the original event ID and uses a distinct `correlationId` per attempt.
- `CONFIRMED_WITH_ROUTE` only proves **a queue matched routing**, not that it is the **expected business queue** if topology is wrong.
- On confirm timeout, connection loss, or channel close, the code throws. Never silently retry with a new `eventId` and treat two sends as two independent business events.
- To measure returned messages in an application, **you must register a return listener**; setting `mandatory=true` without a callback is insufficient for error handling workflows.

## 9. Advanced Java Client: Correlating Returns and Confirms Asynchronously

In high-throughput applications, publishing one message and calling `waitForConfirmsOrDie` stalls the pipeline on every message. Instead, use **asynchronous publisher confirms** with a **bounded in-flight window**. The pattern below focuses on **accurate correlation** rather than replacing a full production retry/recovery system.

### 9.1. Two Required Maps

```text
pendingBySeq:
    101 -> Attempt(eventId="evt-1", attemptId="uuid-A", returned=false)
    102 -> Attempt(eventId="evt-2", attemptId="uuid-B", returned=false)

pendingByAttemptId:
    "uuid-A" -> same Attempt object as seq 101
    "uuid-B" -> same Attempt object as seq 102
```

On return:

```text
basic.return(properties.correlationId="uuid-B")
  → pendingByAttemptId["uuid-B"].returned = true
```

On confirm:

```text
basic.ack(deliveryTag=102, multiple=true)
  → settles both pending seq 101 and 102
  → seq 101: ACK + not returned = ROUTED_AND_CONFIRMED
  → seq 102: ACK + returned = UNROUTABLE_CONFIRMED
```

### 9.2. Publish Attempt Tracking Code

The following assumes `Channel` has already called `confirmSelect()` **before** constructing the tracker. **Only one publisher thread uses the channel**; return/confirm callbacks may arrive asynchronously. A `Semaphore` caps pending attempts at 128. Never store large bodies in the pending map.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class AsyncMandatoryTracker {
    private static final String EXCHANGE = "lab.mandatory.orders.x";
    private static final int MAX_PENDING = 128;
    private static final int MAX_BODY_BYTES = 128 * 1024;

    private final Channel channel;
    private final Semaphore slots = new Semaphore(MAX_PENDING);
    private final ConcurrentNavigableMap<Long, Attempt> bySeq =
        new ConcurrentSkipListMap<>();
    private final ConcurrentMap<String, Attempt> byAttemptId =
        new ConcurrentHashMap<>();
    private volatile boolean accepting = true;

    private static final class Attempt {
        final String eventId;      // kept stable across retries
        final String attemptId;    // fresh per send attempt
        volatile boolean returned;
        volatile String returnReason;

        Attempt(String eventId, String attemptId) {
            this.eventId = eventId;
            this.attemptId = attemptId;
        }
    }

    public AsyncMandatoryTracker(Channel channel) throws Exception {
        this.channel = channel;

        channel.addReturnListener(r -> {
            AMQP.BasicProperties properties = r.getProperties();
            String id = properties == null
                ? null : properties.getCorrelationId();
            Attempt attempt =
                id == null ? null : byAttemptId.get(id);
            if (attempt == null) {
                System.err.println(
                    "Unmatched return attempt, must investigate"
                );
                return;
            }
            attempt.returned = true;
            attempt.returnReason =
                r.getReplyCode() + " " + r.getReplyText();
        });

        channel.addConfirmListener(
            (tag, multiple) -> settle(tag, multiple, true),
            (tag, multiple) -> settle(tag, multiple, false)
        );
    }

    private void settle(long tag, boolean multiple, boolean ack) {
        List<Long> sequences = multiple
            ? new ArrayList<>(bySeq.headMap(tag, true).keySet())
            : List.of(tag);

        for (Long seq : sequences) {
            Attempt a = bySeq.remove(seq);
            if (a == null) {
                continue; // Already settled: never release twice
            }
            byAttemptId.remove(a.attemptId, a);
            slots.release();

            String outcome = !ack
                ? "NACKED"
                : a.returned ? "UNROUTABLE" : "ROUTED_CONFIRMED";
            System.out.println(
                "eventId=" + a.eventId +
                " attemptId=" + a.attemptId +
                " result=" + outcome
            );
            // Production: persist outcome to workflow/outbox;
            // keep callbacks fast, no blocking retry here.
        }
    }

    // Call from the single thread owning the publish Channel.
    public void publish(
        String eventId, String routingKey, String json
    ) throws Exception {
        if (!accepting) {
            throw new IllegalStateException("Publisher paused");
        }
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("Message too large");
        }
        if (!slots.tryAcquire(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("In-flight window full");
        }
        if (!accepting) {
            slots.release();
            throw new IllegalStateException("Publisher just paused");
        }

        String attemptId = UUID.randomUUID().toString();
        Attempt a = new Attempt(eventId, attemptId);
        long seq = channel.getNextPublishSeqNo();
        bySeq.put(seq, a);
        byAttemptId.put(attemptId, a);

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .correlationId(attemptId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();
        try {
            channel.basicPublish(
                EXCHANGE, routingKey, true, props, bytes
            );
        } catch (Exception error) {
            // Frame may already have been sent: outcome is UNKNOWN.
            // Stop accepting more and require supervisor to retire
            // old channel generation before opening a new one.
            accepting = false;
            if (bySeq.remove(seq, a)) {
                byAttemptId.remove(attemptId, a);
                slots.release();
            }
            throw error;
        }
    }

    public int pendingCount() {
        return bySeq.size();
    }

    public void stopAccepting() {
        accepting = false;
    }
}
```

### 9.3. Requirements for Using the Async Pattern Correctly

1. Enable confirm mode before creating the tracker:

   ```java
   channel.confirmSelect();
   AsyncMandatoryTracker tracker =
       new AsyncMandatoryTracker(channel);
   tracker.publish(
       "evt-1001", "orders.created",
       "{\"eventId\":\"evt-1001\"}"
   );
   ```

2. **No other thread** may call `basicPublish` on the same channel; sequence numbers and frames must remain consistent.
3. **Register maps before `basicPublish`** so confirms/returns never arrive before the client knows which attempt is waiting.
4. With `multiple=true`, process all pending sequences in the confirmed range. `ConcurrentSkipListMap` preserves order, and `remove` prevents duplicate slot releases.
5. Returned messages are matched via `correlationId=attemptId` echoed back in message properties. `eventId` stays stable across retries; never use sequence numbers as durable IDs across channels.
6. **Timeout/connection loss** does not have full recovery logic inside this sample class. Never continue publishing on a failed channel merely because a permit was released; a supervisor must stop, retire the old generation, record pending attempts as `UNKNOWN`, reconcile the outbox, and only then create a new channel/tracker.
7. A window of 128 bounds **attempt count**, not total bytes if every payload approaches 128 KiB. Production should add a **byte budget**, bounded executor/ingress, and pending-byte metrics.

In practice, keep return and confirm callbacks fast without slow external I/O or blocking retries on RabbitMQ Java Client's dispatch thread. Offload retry workflows to a bounded, durable component.

## 10. Spring AMQP: Using `CorrelationData` for Returns and Confirms

Spring Boot/Spring AMQP supports correlated publish confirms and unroutable message returns. The example targets **modern Spring AMQP where `CorrelationData.getFuture()` returns `CompletableFuture`**; check your project's API if using an older version.

### 10.1. Configure All Three Settings

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

| Setting | Role |
|---|---|
| `publisher-confirm-type: correlated` | Tracks publisher ACK/NACK per `CorrelationData` |
| `publisher-returns: true` | Enables returning unroutable messages |
| `template.mandatory: true` | Instructs the broker to return unroutable mandatory publishes |

Enabling only one or two of the three **is insufficient** for a reliable combined returns + confirms workflow. When `CorrelationData` is passed with send and returns are configured, Spring AMQP provides `getReturned()` to query the matching returned message. In supported versions, the returned message is populated **before the corresponding confirm future completes**, allowing the final callback to classify outcomes accurately.

### 10.2. Topology Configuration for Practice

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MandatoryTopologyConfig {
    @Bean
    public Declarables mandatoryTopology() {
        DirectExchange exchange = new DirectExchange(
            "lab.mandatory.orders.x", true, false
        );
        Queue queue = QueueBuilder
            .durable("lab.mandatory.orders.q").build();

        return new Declarables(
            exchange, queue,
            BindingBuilder.bind(queue).to(exchange)
                .with("orders.created")
        );
    }
}
```

These beans require properly configured `RabbitAdmin`/topology provisioning. Never let an application auto-declare onto an existing exchange with a different type or delete a real queue just to fix `PRECONDITION_FAILED`.

### 10.3. Publisher with Callback Outcome Classification

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class MandatoryOrderPublisher {
    private final RabbitTemplate template;

    public MandatoryOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletableFuture<String> send(
        String eventId, String routingKey, String json
    ) {
        // Attempt ID must differ across every publish/retry.
        CorrelationData data = new CorrelationData(
            UUID.randomUUID().toString()
        );
        CompletableFuture<String> result = new CompletableFuture<>();

        // Register before sending so fast confirms are never missed.
        data.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                result.complete("UNKNOWN");
                return;
            }
            if (!confirm.isAck()) {
                result.complete("NACKED");
                return;
            }
            if (data.getReturned() != null) {
                // Do not log body of returned message.
                result.complete("UNROUTABLE");
                return;
            }
            result.complete("ROUTED_AND_CONFIRMED");
        });

        try {
            template.convertAndSend(
                "lab.mandatory.orders.x",
                routingKey,
                json,
                message -> {
                    var p = message.getMessageProperties();
                    p.setMessageId(eventId);
                    p.setContentType("application/json");
                    p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                data
            );
        } catch (RuntimeException publishError) {
            // Unsure whether frames reached the broker.
            result.complete("UNKNOWN");
        }
        return result;
    }
}
```

Usage:

```java
publisher.send(
    "evt-1001",
    "orders.created",
    "{\"eventId\":\"evt-1001\"}"
).thenAccept(System.out::println);

publisher.send(
    "evt-1002",
    "orders.cretaed",
    "{\"eventId\":\"evt-1002\"}"
).thenAccept(System.out::println);
```

Without an alternate exchange or extra bindings, expected results are `ROUTED_AND_CONFIRMED` for the valid key and `UNROUTABLE` for the typo, even if both receive confirm ACKs. `CorrelationData.id` distinguishes individual attempts, while `MessageProperties.messageId` preserves the business event ID across retries.

**Spring example limitations:**

- `send` returns a `CompletableFuture` and does not block until broker confirmation. The caller must not mark the outbox "sent" right after `send`; finalize only from the future outcome.
- There is no timeout/supervisor and no limit on pending confirm futures. Production needs **bounded in-flight count/bytes**, SLA-aligned timeouts, `UNKNOWN` state, retiring/recovering old generations, and outbox reconciliation.
- When publishing throws an exception, the outcome is recorded as `UNKNOWN` rather than asserting the frame never reached the broker. Never auto-retry immediately with a new ID.
- Spring also offers global return callbacks if global metrics are needed; when using `CorrelationData.getReturned()`, ensure mandatory, returns, and correlation are properly configured and avoid conflicting callback registrations on the same `RabbitTemplate`.
- `ROUTED_AND_CONFIRMED` still **does not confirm the consumer processed it** or that the receiving queue is the intended business queue if bindings are misconfigured.

## 11. Retries, Timeouts, Durability, and Transactional Outbox

### 11.1. Never Treat Timeouts as NACKs

Suppose a publisher sends event `evt-2001`, and the connection drops while the broker is processing:

```mermaid
sequenceDiagram
    autonumber
    participant A as Business service
    participant B as RabbitMQ
    participant Q as Durable queue
    A->>B: Publish evt-2001, mandatory=true
    B->>Q: Enqueued
    B--xA: ACK lost due to connection drop
    Note over A: Unknown whether ACK arrived
    A->>B: Retry evt-2001 after reconnect
    B->>Q: May enqueue another copy with same eventId
    B-->>A: Publisher confirm ACK
```

From the publisher's viewpoint, **timeout or connection shutdown does not prove the message never entered the queue**. The broker may have confirmed while the ACK frame was lost in transit. Retrying with a new `eventId` when the consumer is not idempotent can duplicate business data.

Therefore:

- Keep the **business `eventId` stable** across retries.
- Generate a **new `publishAttemptId`** for correlation on each publish.
- Record attempt state `UNKNOWN` for reconciliation; never assert it was sent or unsent.
- With an outbox, retry from the original record after evaluating state and backoff policy.
- Consumers must deduplicate by `eventId` or an appropriate business key; if IDs are unique only per tenant, include the tenant in the dedup key.

### 11.2. Strategy Per Outcome

| Attempt Outcome | Do | Do Not |
|---|---|---|
| `ROUTED_AND_CONFIRMED` | Mark broker-accepted within checked routing scope; continue tracking consumer if SLA requires | Mark business completed from publisher ACK alone |
| `UNROUTABLE_CONFIRMED` | Alert on routing, verify exchange/key/binding/vhost, fix topology before retrying/replaying | Retry immediately in a loop with the same broken key |
| `NACKED` | Record failure/reconciliation, retry with limits per error and broker health | Assume the broker definitely wrote no copies |
| `UNKNOWN` | Pause or cap retries, recreate channel generation properly, reconcile durable outbox | Treat timeout as "unsent" and emit a new event ID |
| Routed via alternate exchange | Monitor parking queue, report business routing error if applicable | Treat absence of return as reaching business queue |

For critical events, **never use an unbounded RAM-only retry queue**. When the broker slows down, enlarging batches/heaps does not improve business safety; use bounded in-flight counts, byte budgets, admission control, and durable storage like an outbox.

### 11.3. Transactional Outbox Preserves Event Meaning

When an application creates an order in the database and needs to publish an event:

```mermaid
sequenceDiagram
    autonumber
    participant API as Order API
    participant DB as Orders DB + Outbox
    participant D as Outbox dispatcher
    participant MQ as RabbitMQ
    participant C as Consumer
    API->>DB: Commit order + outbox event (one DB transaction)
    D->>DB: Fetch bounded batch of pending events
    D->>MQ: Publish mandatory, correlation attempt ID
    alt Route exists and broker confirms ACK
        MQ-->>D: Confirm ACK, no return
        D->>DB: Mark accepted by broker
    else No route
        MQ-->>D: basic.return(NO_ROUTE)
        MQ-->>D: Confirm ACK
        D->>DB: Mark routing failure for investigation
    end
    MQ->>C: Deliver if destination queue exists
    C->>C: Commit idempotent business logic
    C-->>MQ: Consumer acknowledgement
```

An outbox prevents losing events due to a process crash after DB commit. Still, marking `sent` in the outbox must be based on **broker-confirmed status with no return** (within acceptable routing bounds), never on `basicPublish` or `RabbitTemplate.convertAndSend` returning.

When the requirement is "message entered **the exact right queue**," the outbox dispatcher must pair with **topology contracts** (managed and tested exchanges, bindings, and queues), because absence of return does not reveal the destination queue name. You can separate states into `BROKER_ACCEPTED`, `DELIVERED_TO_BUSINESS`, and `BUSINESS_COMPLETED` if consumers report business callbacks.

### 11.4. Publisher Confirms Differ from Consumer Acknowledgements

A reliable delivery architecture still needs:

1. Exchanges, queues, and bindings in the right vhost with proper permissions.
2. Durable queues and persistent messages for classic queues; or quorum queues with appropriate replication/quorum for node fault tolerance.
3. Publisher **`mandatory` + returns + confirms** to verify broker acceptance and at least one routing path.
4. Consumer manual ack or Spring AUTO ack **after commit**.
5. Idempotency (inbox/unique constraints) to survive publisher retries or consumer redeliveries.
6. Retries with backoff, DLX/DLQ, and alerts when business logic fails.

Do not treat returns and confirms as mutually exclusive alternatives: **they complement each other**.

## 12. Management UI Lab: Reproducing Misrouting Cases

### 12.1. Preparing the Environment

Run on an **isolated lab RabbitMQ** with Management UI (typically `http://localhost:15672` locally when the management plugin is enabled), Java Client/Spring AMQP, and a user with `configure`, `write`, `read` permissions on the same vhost.

**Never delete, purge, or change exchange types in production.** Use dedicated lab exchange/queue names; never send payloads with real customer data or tokens.

In the UI, select the vhost and create:

```text
Exchange:  lab.mandatory.orders.x   type=direct, durable=true
Queue:     lab.mandatory.orders.q   durable=true
Binding:   lab.mandatory.orders.x --[orders.created]-->
           lab.mandatory.orders.q
```

Ensure no consumer is running when observing `Ready` increments; a consumer can ACK immediately and leave the queue empty even when routing works.

### 12.2. Test A — Correct Routing Key, `mandatory=true`

1. Run `MandatoryConfirmLab` or an equivalent publisher with callbacks.
2. Publish a message with `exchange=lab.mandatory.orders.x`, `routingKey=orders.created`, `mandatory=true`.
3. Record `messageId/eventId`, return status, and publisher confirm.
4. Check that `lab.mandatory.orders.q` receives the message, absent consumers/TTL/limits.

**Expected:** No `basic.return`; broker confirms ACK. This indicates a routing path to a queue exists, **not that a consumer processed it**.

### 12.3. Test B — Routing Key Typo, `mandatory=true`

1. Keep the topology unchanged.
2. Publish `orders.cretaed` (intentional typo) with `mandatory=true`.
3. Observe the return callback reporting `312 NO_ROUTE`, exchange, and routing key.
4. Observe that the publisher **can still receive ACK**.
5. The business queue count does not grow from the typo message.

**Expected:** Classified as `UNROUTABLE_CONFIRMED`; never mark as successfully published to the business queue. This is why **return + confirm are used together**.

### 12.4. Test C — Same Typo with `mandatory=false`

1. Send `orders.cretaed` with `mandatory=false` while confirm mode stays on.
2. Observe the return callback and publisher confirm.
3. Check the business queue.

**Expected:** No return, broker may confirm ACK, and the message never enters the queue. This experiment shows **confirm alone fails to detect `NO_ROUTE`**. If using the Management UI "Publish message" button, check exactly which mandatory options your UI version exposes; for rigorous tests, use the Java client or Spring AMQP with callbacks.

### 12.5. Test D — Non-Existent Exchange

On a **separate lab channel**, publish to `lab.mandatory.exchange.not-exist` (undeclared). Observe protocol/channel errors and logs.

**Expected:** `NOT_FOUND` error and the channel may close—**not** a standard `NO_ROUTE` return. Never reuse the closed channel for subsequent publishes; create a new channel after fixing topology.

### 12.6. Test E — Alternate Exchange Present, No Return

Create **two new exchanges** so you do not alter arguments on an existing exchange:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import java.util.Map;

channel.exchangeDeclare(
    "lab.ae.fallback",
    BuiltinExchangeType.FANOUT,
    true
);
channel.queueDeclare(
    "lab.ae.parking.q", true, false, false, null
);
channel.queueBind(
    "lab.ae.parking.q", "lab.ae.fallback", ""
);
channel.exchangeDeclare(
    "lab.ae.primary",
    BuiltinExchangeType.DIRECT,
    true,
    false,
    Map.of("alternate-exchange", "lab.ae.fallback")
);
```

When publishing with a routing key that has no direct binding on `lab.ae.primary`, `mandatory=true`, and confirms:

- The message routes via the AE to `lab.ae.parking.q`.
- Publisher confirm ACKs, with **no `basic.return`** because the AE found a destination queue.
- The message **never reached a direct business queue** since no matching binding existed on the primary exchange.

This is the "**no return, yet wrong business destination**" case. The AE queue needs depth monitoring, error classification, viewing/replay permissions, and retention policies.

### 12.7. Test F — Wrong Binding Yet Still Routed to a Queue

Create an extra queue `lab.mandatory.unexpected.q` and intentionally bind routing key `orders.updated` to it. Publish `orders.updated` with mandatory and confirms while the business requirement expects `orders.audit.q` to receive it.

**Expected:** The broker still has a destination queue so **no return occurs**; confirm ACK still arrives. The result does not indicate "reached audit queue"—only that a route existed. Detecting this requires **topology contract tests** or downstream consumer confirmation.

### 12.8. Lab Verification Summary Table

| Test | Destination Queue? | Mandatory | Return? | Expected Confirm | Assessment |
|---|---|---|---|---|---|
| A: right key | Yes | true | No | ACK | Valid routing path |
| B: typo key | No | true | `NO_ROUTE` | May still ACK | Unroutable |
| C: typo key | No | false | No | May still ACK | Confirms alone insufficient |
| D: exchange missing | N/A | true | Not standard NO_ROUTE | Channel error | Topology error |
| E: AE routes to parking queue | Yes via AE | true | No | ACK | Routed, yet not business queue |
| F: bound to unexpected queue | Yes | true | No | ACK | Wrong business target; mandatory misses it |

Note: RabbitMQ Management UI metrics update periodically, consumers can ACK rapidly, and TTL/queue limits can fluctuate counts. Never rely on `Ready=0` alone as proof of unroutable; always correlate **returns/confirms + topology + deliver/ack metrics**.

## 13. Observability, Alerting, and Diagnosing Routing Failures

### 13.1. Minimum Publisher Metrics

| Proposed Metric | Meaning | Suggested Alert |
|---|---|---|
| `publisher.publish.attempts` | Total publish attempts initiated | Unusual traffic or sudden spike |
| `publisher.confirm.ack` | Count ACKed by broker | Ratio persistently below publish attempts |
| `publisher.confirm.nack` | Count NACKed by broker | Any rise on a previously healthy broker |
| `publisher.return.no_route` | Mandatory messages returned due to no route | **Any new spike** after a topology deploy warrants investigation |
| `publisher.confirm.latency` p50/p95/p99 | Time from publish to broker confirm | Rising p99 indicates queue/quorum/disk/network issues |
| `publisher.pending.count` | Publishes awaiting final outcome | Approaching in-flight window |
| `publisher.pending.bytes` | Bytes awaiting broker confirmation | Approaching memory budget |
| `publisher.confirm.timeout` | Attempts transitioning to `UNKNOWN` | Rising alongside connection churn or alarms |
| `publisher.route.accepted` | ACK with no return, per known route definition | Cross-check against business queue traffic |
| `publisher.route.unroutable` | Return combined with confirm to log routing error | Any unexpected non-zero value |
| `publisher.return.unmatched` | Return failing attempt correlation | Callback/ID bug or misregistration |

These are **recommended application-emitted metric names**, not claims that RabbitMQ exposes all of them out of the box. Never use `eventId` or `attemptId` as time-series labels due to excessive cardinality. Place IDs in structured logs/traces with proper access control, masking, and retention.

### 13.2. From Management UI and Broker

Monitor alongside:

- Exchanges/routing: exchange types, bindings, vhost, publish rates, and returned/unroutable counters if your UI or exporter supports them.
- Queues: `messages_ready`, `messages_unacknowledged`, consumer count, deliver/ack rates, TTL, overflow, DLX, and storage state.
- Connections/channels: reconnects, publisher confirms, channel errors (`NOT_FOUND`, `PRECONDITION_FAILED`, `ACCESS_REFUSED`), and `connection.blocked`.
- Nodes/cluster: disk/memory alarms, network partitions, quorum queue leader/replica health, and confirm latency.
- Alternate exchanges: parking queue depth, oldest message age, replayed count, and post-replay results.

With `mandatory=true`, if application logs show `basic.return` spiking right after deploying a new routing key, prioritize checking **topology migration** (whether bindings were created, right vhost/queue names) before scaling up publisher threads.

### 13.3. Symptom-Based Diagnosis

| Symptom | Likely Suspects to Check | How to Distinguish |
|---|---|---|
| Confirm ACK, no messages in queue | Unroutable without mandatory, fast consumer ACK, TTL/overflow, wrong queue, or AE | Check mandatory/returns, bindings, AE, and deliver/ack metrics |
| Return `312 NO_ROUTE` then confirm ACK | Valid exchange, no matching destination queue | Check routing key, binding key, exchange type, and vhost |
| No return yet business queue empty | Routed to another queue/AE, or already consumed | Check topology contract, AE queue, and consumer deliveries |
| Confirm future never completes | Broker/network/channel issue, callbacks misconfigured | Inspect connections, alarms, timeouts, and pending state |
| NACK despite valid routing | Broker did not confirm publish, possible internal error or storage pressure | Inspect broker logs, queue limits, and node status |
| `NOT_FOUND` and channel closes | Published to non-existent exchange | Provision topology before sending, verify vhost |
| `PRECONDITION_FAILED` on declare | Existing exchange/queue has mismatched properties | Migrate topology rather than redeclaring a different type |
| Return callback matches wrong message | Multiple attempts share `correlationId`, missing ID, or non-thread-safe map | Generate unique attempt IDs, correlate returns by property and confirms by seq |
| Confirm `multiple=true` fails to shrink pending | Code removes only one sequence | Clear all unconfirmed sequences up to the mark |
| Publisher CPU/heap rises on slow broker | Unbounded pending futures/payloads or executor queue | Bounded in-flight count/bytes, backpressure to source |
| Consumer processes duplicates | Publisher retried after lost confirm or consumer redelivery | `eventId`, transactional inbox, ACK after commit |

### 13.4. Minimal Investigation Procedure

When someone reports "publisher logs say sent successfully, yet consumer sees no event," check in order:

1. Do publish attempt logs contain **exchange, routing key, vhost, event ID, and attempt ID**?
2. Did the publisher enable **confirm mode, `mandatory`, and return callbacks**?
3. Was the final outcome `ACK+NO_RETURN`, `ACK+RETURN`, `NACK`, or `UNKNOWN`?
4. Does the exchange exist in the **right vhost**; does the binding key match direct/topic/fanout rules?
5. Is an **alternate exchange** or exchange-to-exchange routing diverting messages elsewhere?
6. Did the business queue receive deliveries and consumers ACK, or did TTL/overflow/DLX trigger?
7. Were there channel errors, permission denials, broker alarms, or quorum leader transitions?
8. If the event is missing from the business database, did the consumer hit processing errors, DLQ, retries, or lack idempotency?

No step can be replaced by "wait a few seconds and look at `Ready`": a queue can be empty even when routing is completely accurate.

## 14. Security, Multi-Tenancy, and Topology Correctness

### 14.1. Mandatory Does Not Authenticate the Sender

A publisher can emit routing key `tenants.acme.orders.created` even though the HTTP request belongs to tenant `nova` if the application concatenates untrusted user input into keys. RabbitMQ **routes by routing key**; it does not inspect JWTs or verify `tenantId` inside JSON bodies.

`mandatory` will not catch this if an `acme` queue exists: the message has a route, does not return, and confirms with ACK. You must:

- Derive tenant identity from a **verified authentication/authorization context**.
- Sanitize tenant keys so users cannot inject `*`/`#` or extra segments affecting wildcards.
- Use vhost/RabbitMQ permissions and **topic permissions** where appropriate to restrict overly broad publish/consume rights.
- Have consumers verify tenant ID, schema, downstream authorization, and tenant data isolation.
- Integration-test bindings and routing keys per each application's contract.

### 14.2. Returned Messages May Contain Sensitive Data

`basic.return` carries the **original body**; if a callback logs `new String(returned.getBody())`, customer data, tokens, or payment details can leak into logs, traces, and SIEMs.

For routing diagnostics:

```text
DO log: attemptId, eventId, exchange, scrubbed routingKey,
        replyCode, replyText, timestamp, correlation trace.

DO NOT log: plaintext passwords, full AMQP URIs, API tokens,
            sensitive message bodies, or unnecessary PII.
```

When messages must be retained for replay, a properly secured/retained **parking queue/alternate exchange** or outbox is safer than holding full returned bodies in uncontrolled heap or logs.

### 14.3. Topology Contracts as an Extra Verification Layer

In deployments with multiple producers and consumers, test before or during rollout:

1. Exchange matches expected name, type, durability, and vhost.
2. Destination queue exists with the right classic/quorum/stream type.
3. Binding keys are exact; topic wildcards are neither too broad nor too narrow.
4. Whether an alternate exchange is intentionally configured and who manages its parking queue.
5. Publishers hold `write` permission; consumers hold `read`; provisioning holds minimal `configure`.
6. Integration tests publish a valid event with a unique ID and verify arrival in **the intended queue**, not merely waiting for confirm ACK.

For systems requiring "events must reach **two queues**," `no return` is **insufficient**. Verify topology and/or capture reception/processing signals from both downstream consumers.

## 15. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Publisher ACK means it entered a queue." | ACK can occur for unroutable messages; `mandatory` + return is needed to detect no destination. |
| "A `basic.return` message always gets `basic.nack`." | Returned messages normally receive confirm **ACK**. |
| "With `mandatory=true`, an unroutable message waits until a binding appears." | The broker returns the message; it does not buffer it waiting for bindings or retries. |
| "Enabling `publisher-returns` is enough." | You also need `mandatory=true` and return handling; full classification also needs correlated confirms. |
| "No return means the message reached queue A." | It may have entered queue B or an alternate exchange. |
| "Confirm ACK means consumer committed." | Consumer acknowledgement is a separate mechanism occurring after delivery. |
| "`basic.return` carries the publish sequence number." | Return carries properties/body/key; correlate via attempt ID, not directly by confirm tag. |
| "`multiple=true` confirms one publish." | Must process all unconfirmed publish sequences ≤ tag on the channel. |
| "Calling `basicPublish` without exception means broker ACKed." | Client call and broker confirm are two separate milestones. |
| "Confirm timeout proves the message never reached the broker." | It may have succeeded while the confirm was lost. |
| "Non-existent exchange emits `NO_ROUTE`." | It typically closes the channel with `NOT_FOUND`, unlike a valid exchange with no bindings. |
| "DLX and alternate exchange are the same." | AE triggers at the exchange when initial routing fails; DLX triggers when a message leaves a queue due to dead-letter conditions. |
| "Quorum queues fix wrong routing keys." | Quorums improve durability/replication, not routing rules. |
| "Using `mandatory` eliminates integration tests." | `mandatory` misses wrong-queue matches, wrong tenants, or missing one of multiple required queues. |

## 16. Self-Assessment Questions and Implementation Checklist

### 16.1. Scenarios

**Q1.** A publisher sends `orders.created` to a direct exchange with binding `orders.created`; mandatory is on, confirm ACKs, and no return occurs. What can be asserted?

**Answer:** The broker accepted the publish under confirms and the message had at least one routing path if returns are properly configured. You cannot assert the consumer processed it or that every expected business queue received it.

**Q2.** A publisher sends `orders.cretaed` with mandatory on, receives `basic.return(312 NO_ROUTE)` and then confirm ACK. Was sending successful?

**Answer:** Not successful toward delivering the message to a queue. This is **UNROUTABLE_CONFIRMED**, even though the broker ACKed publish processing. Investigate/fix the routing key or binding, then perform controlled retry/replay.

**Q3.** A publisher sends the right routing key with `mandatory=false` and receives confirm ACK. Is a queue guaranteed to have received it?

**Answer:** No. The exchange might lack bindings and the broker still ACKs. Enable mandatory + a return callback to catch zero-destination cases.

**Q4.** The primary exchange has an AE to a parking queue. A publisher sends the wrong routing key with mandatory on, sees no return, and gets confirm ACK. Where is the mistake?

**Answer:** Not necessarily a protocol bug. The AE likely routed the message to the parking queue. **No return does not mean the right business queue**; monitor the AE and destination contracts.

**Q5.** A channel sends 20 messages. Confirm `basic.ack(tag=20,multiple=true)` arrives; a return previously flagged attempt seq=17. How do you classify them?

**Answer:** All pending sequences ≤ 20 received confirm ACK. Attempt seq=17 is **UNROUTABLE**; remaining unreturned routed attempts are **ROUTED_AND_CONFIRMED**. Never mark the whole batch successful just because `multiple=true` confirmed.

**Q6.** An application published and lost its connection before receiving confirm. Can it immediately retry with a new `eventId` to avoid duplicates?

**Answer:** No. Keep the business `eventId` **unchanged**, mint a new attempt ID, reconcile the outbox, and rely on consumer idempotency. The broker may already have persisted the first publish.

**Q7.** The publisher sees no returns, yet users say the audit service received nothing. From confirms/returns alone, can you conclude the audit service itself failed?

**Answer:** Not yet. The message might have gone to another queue/AE, already been consumed, expired via TTL, or failed in the consumer. Verify the topology contract and the consumer/business DB path.

**Q8.** Why must you avoid logging full returned message bodies?

**Answer:** `basic.return` can contain personal data, tokens, or transaction details. Logging scrubbed metadata/correlation is enough for most diagnostics; replay payloads belong in a secured store.

### 16.2. Pre-Production Checklist

- [ ] Publisher uses the right **exchange, routing key, and vhost**; topology has integration tests and provisioning processes.
- [ ] **`mandatory=true`** is enabled for every publish needing unroutable detection, with a return listener/callback.
- [ ] **Publisher confirms** are enabled (correlated if async), handling `ack`, `nack`, and `multiple=true`.
- [ ] Returned status is correlated to the **right publish attempt** before evaluating the final confirm result.
- [ ] `ACK + RETURN` is never treated as successful business routing.
- [ ] **Alternate exchanges**, parking queues, and wrong-queue bindings are accounted for.
- [ ] **Stable business event IDs** and **per-retry attempt IDs** exist; sequence numbers are never mixed across channels.
- [ ] Timeouts/connection failures transition to `UNKNOWN` with reconciliation/controlled retries, never blind retries.
- [ ] In-flight count/byte limits and bounded ingress/outbox dispatchers prevent unbounded RAM buffers.
- [ ] Consumers ACK after commit and implement idempotency/inboxes; publisher confirms never replace consumer ACKs.
- [ ] Metrics track returns, confirm ACK/NACK, latency, pending counts, channel errors, DLQ/AE, and queue deliveries.
- [ ] Sensitive returned payloads are never logged and credentials are not leaked; vhost permissions/TLS are enforced.
- [ ] Valid key, typo key, mandatory off, missing exchange, AE, and wrong binding scenarios were tested in an **isolated lab**.

### 16.3. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirmation scope, return-before-confirm ordering, sequence number handling.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): routing, mandatory messages, publishers, and unroutable handling.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, bindings, default exchange, and alternate exchanges.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): connection errors, lost confirms, and retry duplication scenarios.
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, returned messages, and confirms.

**Conclusion:** **`mandatory`/returns answer whether a message routed to any queue; publisher confirms answer how the broker accepted the publish.** A returned message can still arrive alongside a confirm ACK. Therefore, correlate **returns by attempt ID** with **confirms by publish sequence number**, distinguishing `ROUTED_AND_CONFIRMED`, `UNROUTABLE`, `NACKED`, and `UNKNOWN`. Finally, absence of a return only proves a route existed—**never that it reached the right business queue or that the consumer committed**. Combine topology contracts, outbox, idempotency, load limiting, and monitoring to catch misrouting without sacrificing correctness under failure.
