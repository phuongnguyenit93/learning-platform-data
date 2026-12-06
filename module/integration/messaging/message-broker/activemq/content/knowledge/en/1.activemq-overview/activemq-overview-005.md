# Distinguishing Commands, Events, and Request–Reply Data in ActiveMQ

> **Lesson Scope:** Apache ActiveMQ Classic and ActiveMQ Artemis; designing asynchronous interactions with queues, topics, routing, and JMS. The focus is on **message semantics**: commands, events, and request–reply. Java examples use **Jakarta Messaging/JMS with ActiveMQ Artemis**; the design principles also apply to ActiveMQ Classic.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Look at a business requirement and identify whether it is a **command**, an **event**, or a **data query with a reply**.
2. Explain why commands usually use queues; events usually need topics or multiple subscriptions; and request–reply needs a reply address and correlation ID.
3. Design message contracts, identifiers, correlation IDs, idempotency keys, acknowledgments, and error handling for each type.
4. Describe how ActiveMQ Classic and Artemis represent these patterns, including Artemis's **anycast/multicast**.
5. Build basic JMS producers/consumers and avoid misconceptions about timeouts, duplicate sends, transactions, redelivery, and DLQs.

**End-to-end problem:** An e-commerce system has Order, Payment, Inventory, and Notification services. When a customer confirms an order, the system needs to request payment capture, notify relevant services once funds are captured, and let the UI query payment status.

## 2. First: Business Semantics Differ from the Transport Channel

A message broker receives messages from producers and delivers them to consumers based on addresses and routing policies. However, the broker **does not automatically infer** a message's business semantics merely from being in a queue or topic.

- **Command:** “Please perform action X.” The sender wants one responsible party to handle it.
- **Event:** “X has happened.” The publisher announces a fact so interested parties can react independently.
- **Request–reply:** “Please return information/results for this request.” The sender must match a reply to a prior request. This is an **exchange pattern**, which may carry a read-only query or a command expecting a result.

Examples:

| Message | How to Read It | Nature |
|---|---|---|
| `CapturePayment` | “Capture funds for payment P” | Command |
| `PaymentCaptured` | “Payment P was captured successfully” | Event |
| `GetPaymentStatus` | “What is the status of payment P?” | Query request |
| `PaymentStatusResult` | “Payment P is in status CAPTURED” | Data reply |
| `CapturePayment` with `replyTo` | “Capture funds, then report the result to me” | **Command** using request–reply pattern |

A common pitfall: returning a reply does not turn a command into an event. Likewise, an event with a large JSON payload containing many fields is still an **event**, not “request–reply data”. Classification depends on the **sender's intent and the receiver's commitment**, not on JSON syntax, headers, or destination names.

### 2.1. What Do Queues and Topics Convey?

- **Queue / point-to-point:** Each message is typically delivered to **one consumer** among those reading that queue; multiple consumers share load. On consumer error, the broker may redeliver per delivery policy.
- **Topic / publish–subscribe:** One publish can be received by multiple **independent subscriptions**. Each subscription has its own processing progress, acknowledgment state, and backlog if configured durably.
- **JMS** provides APIs for messages, producers, consumers, destinations, sessions/contexts, acknowledgments, transactions, `JMSReplyTo`, and `JMSCorrelationID`. JMS is an interface; storage, routing, redelivery, and DLQ details remain governed by the broker and its configuration.

In **ActiveMQ Classic**, JMS queues and topics are the two familiar destination types; consumers compete on queues, while independent subscribers listen to topics. In **ActiveMQ Artemis**, an **address** can route **anycast** (delivering messages to one suitable queue, typically for work queues) or **multicast** (forwarding to multiple queues/subscriptions bound to the address). A JMS Queue usually maps to anycast usage; a JMS Topic usually maps to multicast. Always check broker configuration, because one address name can support multiple routing types and destination auto-creation is not always enabled.

> **Design rule:** Choose command/event/request–reply by semantics first, then pick queues/topics, subscriptions, and routing to achieve the desired delivery behavior.

## 3. Command: Requesting One Responsible Party to Act

A **command** expresses intent to change state or perform a task. Names should be imperative: `ReserveInventory`, `CapturePayment`, `SendReceipt`, `GenerateInvoice`.

### 3.1. Characteristics

- **Has a behavioral owner:** The Payment service is responsible for executing `CapturePayment`; the sender must never assume processing succeeded immediately after sending the message.
- **Single logical execution:** With a queue and multiple workers, each message is dispatched to one worker at a time; however, errors and redelivery can cause **one command to be attempted multiple times**.
- **Can be rejected:** A command can fail due to business rules (card declined), missing data, or infrastructure errors. Business failures should yield an explicit status/outcome; transient failures can be retried.
- **Requires idempotency:** Receiving `CapturePayment` twice with the same `commandId` must never charge the customer twice.
- **Can be fully asynchronous:** The sender places the command into a queue and tracks the result via events or later queries; it does not have to wait for an immediate reply.

Sensible example:

```text
Order Service ── CapturePayment ──> queue: payments.capture.commands
                                            │
                                   Payment Worker A/B
                                            │
                               business outcome inside Payment
```

The queue has two workers A/B to share load; **that does not mean both A and B should capture the payment**. If a command must go separately to multiple independent units, issue distinct commands for each unit or emit an event so they decide their own work.

### 3.2. Sample Command Contract

```json
{
  "messageId": "msg-cmd-1001",
  "commandId": "capture-pay-1001",
  "type": "CapturePayment",
  "schemaVersion": 1,
  "correlationId": "checkout-7001",
  "causationId": "order-confirmed-7001",
  "sentAt": "2026-11-17T07:00:00Z",
  "payload": {
    "paymentId": "pay-7001",
    "orderId": "ord-7001",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

Field meanings:

- `commandId` is the **business idempotency key**. A retried command must keep this exact identifier.
- `messageId` identifies a specific message/contract transmission. Do not rely solely on broker-assigned message IDs for business deduplication.
- `correlationId` ties together steps of the same checkout flow; `causationId` points to the action/event that directly triggered the command.
- `schemaVersion` helps consumers manage compatibility as payloads evolve.
- `amountMinor` (the smallest currency unit in the data model) avoids floating-point rounding errors; define conventions clearly per currency.

**Do not** embed bank card numbers, secret tokens, or unnecessary personal data in payloads and logs.

### 3.3. Acknowledgment Does Not Equal Business Success

Broker acknowledgment usually confirms **the message was received/handled at the delivery session level**, not “the user paid successfully”. The service must durably record the business outcome before completing message acknowledgment/commit.

If a consumer crashes between calling the payment gateway and acking, the broker may redeliver. The payment system must pass an idempotency key to the payment adapter/gateway (if the API supports it) and persist processing status keyed by `commandId`. That is how you prevent “double charging” in production.

## 4. Event: Publishing a Fact That Happened

An **event** describes a confirmed state change: `OrderPlaced`, `PaymentCaptured`, `InventoryReserved`, `PaymentCaptureFailed`. Events are typically named in the **past tense**, stating facts rather than commanding subscribers.

### 4.1. Characteristics

- **Producer does not need to know all subscribers:** Payment publishes `PaymentCaptured`, while Inventory, Shipping, Reporting, and Notification react as needed.
- **One event can trigger multiple independent reactions:** Scheduling delivery, sending an invoice, updating analytics. Parties do not need to finish simultaneously.
- **Events should be immutable facts:** Never edit `PaymentCaptured` after publishing. If a refund happens, emit `PaymentRefunded` or an appropriate event rather than “canceling” the old event by mutating its payload.
- **Delivery to every subscriber is not guaranteed without proper subscription setup:** Non-durable topic subscriptions can miss messages while offline. Surviving downtime requires properly configured durable subscriptions/queues, messages still within retention, and supportive broker policy.

Example:

```text
Payment Service
      │ PaymentCaptured
      ▼
topic: payments.events
      ├── durable subscription fulfillment  ──> Fulfillment
      ├── durable subscription notification ──> Notification
      └── durable subscription analytics    ──> Analytics
```

Each subscription is a **separate** receiving stream: slow Fulfillment processing should not directly block Notification, though backlog, broker resources, and dispatch policies still need monitoring.

### 4.2. Sample Event Contract

```json
{
  "eventId": "evt-pay-7001-captured-v1",
  "eventType": "PaymentCaptured",
  "schemaVersion": 1,
  "aggregateId": "pay-7001",
  "aggregateVersion": 4,
  "correlationId": "checkout-7001",
  "causationId": "capture-pay-1001",
  "occurredAt": "2026-11-17T07:00:03Z",
  "payload": {
    "paymentId": "pay-7001",
    "orderId": "ord-7001",
    "capturedAmountMinor": 125000,
    "currency": "VND"
  }
}
```

`eventId` lets each subscriber deduplicate independently; `aggregateId` and `aggregateVersion` help detect ordering issues or stale updates for the same entity. An event may include data needed by subscribers, but should not mirror entire database tables. If large data is needed, consider referencing an authorized source with clear data lifecycles.

**An event named like a command is a modeling smell.** For instance, `SendWelcomeEmailEvent` dictates an action to one specific recipient; if the goal is assigning work to Notification Service, `SendWelcomeEmail` is a more sensible command. If the fact is that a user registered, emit `UserRegistered` and let Notification decide its own email policy.

### 4.3. Can a Queue Be Used for Events?

Yes. In Artemis, events published to a multicast address flow into **subscription queues**; each consumer reads from its subscription's queue. An event pipeline with a single subscriber can also use a queue if ownership and retention are clearly managed. Thus “event = topic” is a **common implementation pattern**, not an immutable semantic definition.

## 5. Request–Reply: Requesting Data or Results and Matching Replies

**Request–reply** is a two-way exchange pattern: the requester sends a message specifying where to reply; the responder sends back a corresponding message. This can be:

1. **Read-only query:** `GetPaymentStatus` → `PaymentStatusResult`.
2. **Command with fast result:** `ValidateCoupon` or `CapturePayment` → confirmation result, depending on business needs.
3. **Long-running task:** consider returning `Accepted`/`jobId` early, then delivering progress via events and/or queries instead of blocking a request for too long.

Example:

```text
Web/API ── GetPaymentStatus ──> queue: payments.status.requests
          correlationId=R1
          replyTo=temporary-reply-queue
                                          Payment Query Worker
Web/API <── PaymentStatusResult <──────────┘
          correlationId=R1
```

### 5.1. Three Details You Must Not Overlook

- **`JMSReplyTo`:** destination address where the receiver should send the reply. This can be a temporary queue for short-lived requests or a dedicated managed reply queue for long-lived clients.
- **`JMSCorrelationID`:** identifier used to match replies to requests. Simplest is for the client to generate a UUID per request and have the server **copy that exact ID** onto the reply. Another convention uses the request's `JMSMessageID`; both sides must agree on a single convention.
- **Timeouts and late replies:** if the wait times out, the client only knows **it has not received a result yet**, not that the server never processed the request. Decide how to retry, check status, and discard late replies.

**Temporary queues** are normally tied to the requester's connection; if the requester disconnects, late replies may have nowhere to land. Do not choose a temporary queue to receive results of tasks lasting minutes or hours.

### 5.2. Replies Need a Contract Too

```json
{
  "requestId": "req-status-9001",
  "type": "GetPaymentStatus",
  "schemaVersion": 1,
  "payload": {
    "paymentId": "pay-7001"
  }
}
```

```json
{
  "requestId": "req-status-9001",
  "type": "PaymentStatusResult",
  "schemaVersion": 1,
  "ok": true,
  "payload": {
    "paymentId": "pay-7001",
    "status": "CAPTURED",
    "lastUpdatedAt": "2026-11-17T07:00:03Z"
  }
}
```

`requestId` in the payload serves business tracing; `JMSCorrelationID` in the JMS header pairs transport messages. Both can hold the same value if the contract specifies so. For errors, return stable error codes like `PAYMENT_NOT_FOUND` or `VALIDATION_FAILED`; never return stack traces or sensitive internal details to callers.

### 5.3. Why Not Use Request–Reply for Everything?

Request–reply over a broker still creates **temporal coupling**: the caller must wait for a fast enough responder. If the responder slows down, backlogs grow, timeouts trigger, and callers may retry while earlier work is still running. Use asynchronous events when multiple systems simply need final outcomes; use request–reply when the caller truly needs data or a result within a committed SLA.

## 6. Comparison Table: Which Pattern Should You Choose?

| Criterion | Command | Event | Request–Reply |
|---|---|---|---|
| Intent | Request work to be done | Announce something happened | Ask for data or a result |
| Typical name | `ReserveInventory` | `InventoryReserved` | `GetInventory` → `InventoryResult` |
| Ownership | One service responsible for the action | Publisher confirms the fact; multiple optional subscribers | One responder or responder group per request |
| Typical destination | Load-sharing queue | Topic/multicast + durable subscriptions | Request queue + reply destination |
| Expected outcome | Business completion or rejection, often via event/status | No reply required back to producer | Reply matched via correlation ID |
| Common failures | Repeated execution causing duplicate side effects | Missed events, duplicates, out-of-order delivery | Timeouts, late replies, mismatched correlation |
| Safeguards | Idempotency, ack/transaction, redelivery policy | Durable subscriptions, inbox dedup, versioned schema | Timeouts, request ID, correlation, safe retry handling |

**Quick decision scenarios:**

- “Ask Warehouse to reserve 3 items”: `ReserveInventory` → **command**.
- “Warehouse reserved 3 items”: `InventoryReserved` → **event**.
- “How many units of SKU A are left in stock?”: `GetAvailableStock` → **request–reply/query**.
- “Create an invoice and tell me the invoice ID”: inherently a **command**; if immediate, pair with **request–reply**, if slow, emit an `InvoiceCreated` event carrying the invoice ID.
- “When an order is placed, services decide their own follow-up actions”: `OrderPlaced` → **event**.

## 7. Designing a Complete Payment Flow

```mermaid
flowchart LR
    O["Order Service"] -->|"<b>Command</b><br/>CapturePayment"| Q[("Queue<br/>payments.capture.commands")]
    Q --> P["Payment Service"]
    P --> DB[("Payment DB")]
    P -->|"<b>Event</b><br/>PaymentCaptured"| T{{"Topic / multicast<br/>payments.events"}}
    T --> F["Fulfillment subscriber"]
    T --> N["Notification subscriber"]
    T --> A["Analytics subscriber"]
    UI["Web/API"] -->|"<b>Query</b><br/>GetPaymentStatus"| R[("Queue<br/>payments.status.requests")]
    R --> PQ["Payment Query Service"]
    PQ -->|"<b>Reply</b><br/>PaymentStatusResult"| UI
```

Recommended flow:

1. Order Service creates `CapturePayment` with an immutable `commandId` and sends it to the command queue. Its business record should only mark `PAYMENT_PENDING`, not already paid.
2. Payment Service receives the command, checks idempotency, interacts with the payment gateway, and stores the status plus intended event. It acks only once the designed durability point is reached.
3. Payment Service emits `PaymentCaptured` after the state is saved. Use a **transactional outbox** if you must prevent losing events between DB commit and broker send.
4. Fulfillment, Notification, and Analytics each have their own subscriber. Each records processed `eventId`s when deduplication is needed and manages its own retries/poison messages.
5. Web/API queries `GetPaymentStatus` when displaying status, with timeout and correlation ID. If the query fails, the UI must not conclude the transaction never ran; it can show an indeterminate status and retry.

On business failure, Payment Service records `DECLINED` and emits an event like `PaymentCaptureDeclined` (if part of the contract), rather than letting the broker keep retrying an unrecoverable business rejection. On transient infrastructure failure, it can roll back the message for controlled redelivery.

### 7.1. Who Is the Source of Truth?

- **Payment DB** is the source of truth for payment outcomes.
- **Events** record confirmed, meaningful facts so other services can update local copies.
- **Query replies** answer status at processing time; they do not guarantee every other service has finished updating.
- **The broker** delivers/stores messages per configuration; it does not replace business transactions or dedicated databases.

## 8. Hands-On Java JMS with ActiveMQ Artemis

The examples below use **Jakarta Messaging** (`jakarta.jms.*`) and the Artemis client (`org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`). Pick an `artemis-jakarta-client` version compatible with your broker environment. If your project uses **ActiveMQ Classic** with legacy JMS, packages are typically `javax.jms.*` with a different connection factory implementation; **never mix `javax.jms` and `jakarta.jms` in the same example**.

Assumes a running Artemis broker allowing client connections with the needed destinations configured (or appropriate auto-create enabled). Set `BROKER_URL`, `BROKER_USER`, and `BROKER_PASSWORD` environment variables for real config; the default `tcp://localhost:61616` is only for testing in trusted environments. Never hardcode credentials in source code.

### 8.1. Producer Sending a Command to a Queue

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class CapturePaymentProducer {
    public static void main(String[] args) throws JMSException {
        String url = System.getenv().getOrDefault(
            "BROKER_URL", "tcp://localhost:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(url, user, password);

        try (JMSContext context =
                 factory.createContext(Session.AUTO_ACKNOWLEDGE)) {
            Queue commands =
                context.createQueue("payments.capture.commands");

            String commandId = UUID.randomUUID().toString();
            TextMessage message = context.createTextMessage(
                "{\"commandId\":\"" + commandId + "\"," +
                "\"type\":\"CapturePayment\"," +
                "\"paymentId\":\"pay-7001\"," +
                "\"amountMinor\":125000,\"currency\":\"VND\"}");

            message.setStringProperty("messageType", "command");
            message.setStringProperty("schemaVersion", "1");
            message.setJMSCorrelationID("checkout-7001");

            context.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(commands, message);

            System.out.println("Sent commandId=" + commandId);
        }
    }
}
```

`DeliveryMode.PERSISTENT` asks the broker to persist the message according to broker mechanisms and settings; it **does not** guarantee business side effects execute exactly once. On ambiguous send failures, retries must **keep the same `commandId`**; generating a new UUID on every retry breaks deduplication.

### 8.2. Consumer Processing a Command in a JMS Transaction

```java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class CapturePaymentConsumer {
    public static void main(String[] args) {
        String url = System.getenv().getOrDefault(
            "BROKER_URL", "tcp://localhost:61616");
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(
                url,
                System.getenv("BROKER_USER"),
                System.getenv("BROKER_PASSWORD"));

        try (JMSContext context =
                 factory.createContext(Session.SESSION_TRANSACTED)) {
            Queue commands =
                context.createQueue("payments.capture.commands");
            JMSConsumer consumer = context.createConsumer(commands);

            while (!Thread.currentThread().isInterrupted()) {
                Message incoming = consumer.receive(1000);
                if (incoming == null) {
                    continue;
                }

                try {
                    if (!(incoming instanceof TextMessage)) {
                        throw new IllegalArgumentException(
                            "Expected TextMessage");
                    }

                    String body = ((TextMessage) incoming).getText();

                    // Illustration: replace with real business logic featuring
                    // idempotency checks + durable DB writes.
                    handleCommandIdempotently(body);

                    context.commit(); // Complete message consumption
                } catch (Exception failure) {
                    context.rollback(); // Allow broker to redeliver
                    System.err.println(failure.getMessage());
                }
            }
        }
    }

    private static void handleCommandIdempotently(String body) {
        // Demo to observe messages; NOT a real payment
        // idempotency implementation.
        System.out.println("Received: " + body);
    }
}
```

In `SESSION_TRANSACTED` mode, `commit()` and `rollback()` control the session's **JMS transaction**. The sample code does not yet implement DB/idempotency; replace `handleCommandIdempotently` with real deduplicated business handling before production use.

**Important limitation:** a JMS transaction and a SQL database transaction **do not automatically form a single atomic transaction**. If the DB write succeeds and the process crashes before JMS commit, the message may be redelivered. Use **inbox/idempotency** on the consumer; if you both mutate the DB and emit events, use an **outbox** to avoid losing events. Never claim “exactly once” merely because `SESSION_TRANSACTED` is used.

### 8.3. Producer Publishing an Event to a Topic

Once the result is confirmed and emitting an event is permitted (for instance after outbox recording), publish to the topic:

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

// Example placed inside a publishEvent(...) method
ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory(url, user, password);

try (JMSContext context = factory.createContext()) {
    Topic topic = context.createTopic("payments.events");
    context.createProducer()
        .setDeliveryMode(DeliveryMode.PERSISTENT)
        .send(topic,
            "{\"eventId\":\"evt-pay-7001-captured-v1\"," +
            "\"eventType\":\"PaymentCaptured\"," +
            "\"paymentId\":\"pay-7001\"}");
}
```

This is a **fragment**: `url`, `user`, and `password` are supplied by the caller. Each interested service must establish an appropriate subscription. Never rely on a standard non-durable topic consumer to hold events while offline.

### 8.4. Request–Reply with Temporary Queue and Correlation ID

Requester side:

```java
import jakarta.jms.*;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

// Fragment: url, user, and password are configured from the environment.
ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory(url, user, password);

try (JMSContext context = factory.createContext()) {
    Queue requestQueue =
        context.createQueue("payments.status.requests");
    TemporaryQueue replyQueue = context.createTemporaryQueue();
    JMSConsumer replies = context.createConsumer(replyQueue);

    String correlationId = UUID.randomUUID().toString();
    TextMessage request = context.createTextMessage(
        "{\"type\":\"GetPaymentStatus\",\"paymentId\":\"pay-7001\"}");
    request.setJMSReplyTo(replyQueue);
    request.setJMSCorrelationID(correlationId);

    context.createProducer().send(requestQueue, request);

    Message reply = replies.receive(3000);
    if (reply == null) {
        throw new IllegalStateException("Request timed out");
    }
    if (!correlationId.equals(reply.getJMSCorrelationID())) {
        throw new IllegalStateException("Unexpected correlation ID");
    }
    System.out.println(((TextMessage) reply).getText());
}
```

Responder side (fragment inside a request-receiving loop, using existing `context` and `request`):

```java
Destination replyTo = request.getJMSReplyTo();
String correlationId = request.getJMSCorrelationID();

if (replyTo != null && correlationId != null) {
    TextMessage response = context.createTextMessage(
        "{\"type\":\"PaymentStatusResult\"," +
        "\"status\":\"CAPTURED\"}");

    response.setJMSCorrelationID(correlationId);
    context.createProducer().send(replyTo, response);
}
```

The responder must fetch the **actual** status from the data source rather than the hardcoded `CAPTURED` in the illustration. For concurrent requests sharing a reply queue, use a correlation-ID dispatcher/map and handle late replies, rather than sequential `receive()` calls on one consumer. All reply destinations must also be governed by broker authorization; never blindly trust destinations supplied by unauthenticated clients.

## 9. Delivery Guarantees: Ack, Transaction, Redelivery, and DLQ

Message semantic choices must pair with failure design. Commands, events, and request–reply can all experience disconnects, timeouts, duplicate consumption, and unexpected ordering.

| Mechanism | What It Helps Achieve | What It Does **Not** Guarantee on Its Own |
|---|---|---|
| Persistent delivery | Broker can retain messages across crashes per persistence config | Business side effects execute only once |
| Acknowledgment | Broker knows when delivery can be finalized | Business success if acked too early |
| JMS local transaction | Commit/rollback JMS operations inside the session/context | Automatic atomic commit with external databases |
| Redelivery | Gives consumers another chance on transient failures | Infinite retries or absence of duplicate side effects |
| DLQ (dead-letter queue) | Isolates poison messages after set attempt limits/rules | Automatic root-cause repair or safe automatic replay |
| Durable topic subscription | Retains backlog for properly configured subscribers | Infinite retention regardless of TTL, quotas, or purge rules |

### 9.1. Recommended Failure-Handling Procedure

1. **Transient errors** (network, intermittent dependency): rollback/nack per API and broker settings; use delay/backoff and cap delivery attempts to prevent hot loops.
2. **Valid business errors** (`INSUFFICIENT_STOCK`, `CARD_DECLINED`): record the rejection status and emit an appropriate business event/result; do not keep retrying the same input as a transient failure.
3. **Poison messages** (bad schema, unparseable data): log error details, route to DLQ per configuration, and alert operators. When replaying, preserve deduplication IDs and fix the root cause.
4. **Consumer crashes after side effect but before ack**: redelivery may happen. Use an inbox table with a unique key on (`consumerName`, `messageId/eventId/commandId`) or equivalent idempotency mechanism.
5. **Producer disconnects after sending**: delivery outcome may be unknown. Retry with the same business ID; never treat a retry as a brand-new request by default.

In ActiveMQ Classic and Artemis, DLQ names, redelivery delays, attempt limits, TTL, expiry, and dead-letter addresses/policies **depend on configuration**. Never rely on defaults without inspecting your environment. Monitor queue depth, oldest message age, redelivery counts, DLQ growth, active consumer count, and processing latency.

### 9.2. Outbox and Inbox for Consistency

**Outbox** pattern:

```text
BEGIN DATABASE TRANSACTION
  update Payment = CAPTURED
  insert outbox(eventId="evt-...", type="PaymentCaptured", payload=...)
COMMIT DATABASE

Outbox Publisher:
  read unpublished outbox records
  publish event to broker
  mark sent / save checkpoint
```

If the publisher crashes after publishing but before marking sent, the event may be republished. Therefore each subscriber needs **inbox/dedup** keyed by `eventId`. Outbox mitigates *DB committed but event never sent*; inbox mitigates *same event processed multiple times*. The two patterns complement each other without turning distributed components into a single shared transaction.

### 9.3. Ordering and Parallelism

A queue with multiple consumers optimizes throughput but does not preserve **processing completion order** across workers by default. If business logic requires `PaymentAuthorized` before `PaymentCaptured` for the same `paymentId`, consider keeping dependent steps with the same owner, using version/sequence numbers to reject stale events, or using **message grouping** such as `JMSXGroupID` when supported by broker/client and verified under failover. Never rely on event-emitting machine timestamps for absolute ordering.

## 10. Security and Operations by Message Type

**Security:** Enable authentication for producers/consumers; grant least-privilege per destination (producers only send to required queues/topics, consumers only read permitted subscriptions). Use TLS over untrusted networks; protect credentials via secret management. Control message size limits, quotas, TTL, and permissions to create queues/topics/temporary queues. Never store sensitive data in payloads, headers, logs, or DLQs without protection policies.

**Observability:** Include `commandId`, `eventId`, `requestId`, `correlationId`, `causationId`, destination, attempt count, and processing status in structured logs/tracing; avoid logging secrets. Track separately:

- **Command:** command queue depth, enqueue-to-commit duration, business rejection count, retries, and DLQ.
- **Event:** **per-subscription** latency, lag, duplicate-handled count, and out-of-order count.
- **Request–reply:** timeout rate, percentile latency, late replies, pending request count, and reply queue usage.

**Schema evolution:** Add fields in backward-compatible ways, considering optional fields and versions. Consumers should inspect event/command type and version; never silently treat unrecognized payloads as success. When changing major business behavior, introduce a new contract version or perform a controlled producer/consumer rollout.

**Startup and recovery:** Before going live in production, rehearse consumer restarts, broker restarts, network drops, duplicate producer sends, out-of-order events, DLQ replays, and requester timeouts occurring after server completion.

## 11. Common Anti-Patterns and Fixes

| Error-Prone Design | Problem | Fix |
|---|---|---|
| Publishing `ChargeCustomer` to a topic so every subscriber “receives the command” | Multiple parties may trigger the same side effect | One command queue owned by Payment Service |
| Publishing `PaymentCaptured` to one shared work queue for both Inventory and Notification | Only one side receives each event | Topic/multicast with separate subscriptions per party |
| Treating `send()` success as “order is paid” | Sending to the broker differs from business execution | Wait for committed event/status |
| Generating a new commandId on every `CapturePayment` retry | Cannot recognize duplicate requests | Preserve the business idempotency key |
| Using non-durable topic subscriptions for mandatory auditing | Offline subscribers can lose events | Durable subscriptions, retention, and backlog monitoring |
| Request timeout ⇒ resend charge command as a brand-new transaction | Previous operation may already have succeeded | Query status + retry with idempotency key |
| Sending events right before DB commit | Consumers see unconfirmed facts | Transactional outbox |
| ACKing before DB write finishes | Crash loses required work | Commit data/idempotency before proper ack |
| Unlimited redelivery for all errors | Poison messages stall the queue | Classify errors, backoff, DLQ, and replay procedure |
| Letting any client create/send to any destination | Risk of spoofed events and snooped replies | AuthN/AuthZ per producer/consumer and destination |

## 12. Self-Verifiable Hands-On Exercises

Use a test Artemis broker, three mock services, and the broker's queue/topic inspection tool:

1. **Command:** run two `CapturePaymentConsumer` instances listening on `payments.capture.commands`; send one command. Verify one instance receives the message, then simulate an error before commit to observe redelivery. Add idempotency storage so the same `commandId` never triggers duplicate side effects.
2. **Event:** create two independent subscribers on `payments.events`, such as `fulfillment` and `notification`. Publish `PaymentCaptured`; verify each receives its own copy. Take one subscriber offline, publish an event, and restart it to verify durable subscription settings.
3. **Request–reply:** send `GetPaymentStatus` with `JMSReplyTo` and `JMSCorrelationID`. Intentionally delay the responder past timeout: verify the caller does not treat timeout as `NOT_FOUND`.
4. **DLQ:** send a message with an invalid schema and configure finite redelivery; observe the DLQ, error cause, and test replay after fixing the consumer.
5. **Observability:** collect queue depth, redelivery count, latency, and correlation IDs in logs; pinpoint bottlenecks when a consumer slows down.

**Completion criteria:** You can explain why a message is a command, event, or query based on **business semantics**; the destination fits the number of intended recipients; each failure path has timeout, retry, idempotency, and monitoring coverage; and after a broker/consumer restart, outcomes can be verified against durable data.

## 13. Self-Check Questions

**Question 1.** One service emits `OrderPlaced`, and 3 services need it to perform different tasks. Is using one shared queue right?

**Answer:** No, not if all 3 must learn about the event, because consumers on the same queue compete with each other. Use a topic/multicast with independent subscriptions, or an equivalent fan-out setup.

**Question 2.** A client sends `CapturePayment`, and 3 seconds later request–reply times out. May it create a new `CapturePayment` with a new ID?

**Answer:** You cannot conclude the previous command failed solely from a timeout. Query status by `paymentId`/`commandId`, and if retrying, keep the idempotency key to avoid double charging.

**Question 3.** A consumer uses `SESSION_TRANSACTED`, updates SQL successfully, then crashes before JMS commit. Can the message arrive again?

**Answer:** Yes. A JMS transaction does not automatically commit atomically with SQL. The consumer needs idempotency/inbox or deliberate distributed transaction design; outbox supports reliable event emission.

**Question 4.** A `PaymentCaptured` event contains `amountMinor` and `currency`. Does that make it “reply data”?

**Answer:** No. Those fields are the payload of a fact that occurred. A reply is a message returned for a specific request, typically linked via `JMSCorrelationID`.

**Question 5.** Is using a topic enough to guarantee every service receives events when offline?

**Answer:** Not enough. You must verify durable subscriptions, message TTL, broker persistence, resource quotas, and retention/recovery policies.

## 14. Takeaways

- **Command** is a request to perform a task, with one responsible owner, usually sent to a queue and guarded against duplicate side effects.
- **Event** is a fact that happened, usually fanned out via topic/multicast to multiple independent subscriptions; subscribers handle their own processing and deduplication.
- **Request–reply** is an exchange expecting an answer matched via `replyTo` and correlation ID; the request itself may be a query or a command.
- **Queues/topics are routing mechanisms**, not definitions of message semantics. ActiveMQ Classic uses queue/topic destinations; Artemis also models address + anycast/multicast + queue/subscription.
- Reliability comes from **business and operational design together**: persistence, acknowledgment, transactions, outbox/inbox, redelivery/DLQ, timeouts, security, and system observability.
