# JMSMessageID, JMSCorrelationID, JMSReplyTo, and Business Identifiers

> **Chapter:** Message Design  
> **Scope:** Designing identity, request–reply correlation, and deduplication when using Java/JMS with Apache ActiveMQ Classic or ActiveMQ Artemis.

In asynchronous applications, the same payment request may go through multiple sends, multiple consumer deliveries, and multiple reconnects. Choosing the wrong ID creates subtle bugs: a consumer treats a retry as a new payment command; a requester fails to match an arriving reply; or a reply is sent to a temporary queue that has already vanished.

This lesson clearly distinguishes **the provider-assigned message ID**, **the ID linking request and reply**, **the reply destination**, and **the business operation ID**. Each has a different lifecycle, uniqueness scope, and usage pattern. These differences matter more than UUID generation syntax.

## 1. Four pieces of information with distinct roles

| Information | Who assigns it? | Question it answers | Suitable for business deduplication? |
|---|---|---|---|
| **JMSMessageID** | JMS provider when sending a message | Which message is this within a provider send/path? | **No**, if a producer resends using a new message |
| **JMSCorrelationID** | Typically set by the application | Which request or workflow does this message belong to? | Only if the contract defines it as the ID of a single logical operation |
| **JMSReplyTo** | Requester sets a JMS Destination | Where should the result be returned? | **No**, this is a target address |
| **commandId/eventId/paymentAttemptId** | Business application | Which logical task/event is this, regardless of send count? | **Yes**, provided scope and ID generation rules are sound |

The three fields **JMSMessageID**, **JMSCorrelationID**, and **JMSReplyTo** are **JMS headers**. Business IDs usually live in a **schema-defined body** and can be mirrored in **JMS properties** when consumers, selectors, or telemetry need to read them. Never use a single generic name like "messageId" to refer to both the broker ID and the payment command ID.

### 1.1. Example: the same command sent twice

~~~text
Logical request: process payment attempt pay-try-7f3 for order OD-1042

Send attempt A:
  JMSMessageID     ID:provider-001
  JMSCorrelationID req-8bd9
  commandId        cmd-4c91
  paymentAttemptId pay-try-7f3

Send attempt B after producer timeout and retry:
  JMSMessageID     ID:provider-002
  JMSCorrelationID req-8bd9
  commandId        cmd-4c91
  paymentAttemptId pay-try-7f3
~~~

**Different `JMSMessageID` values do not mean two valid payments.** The consumer must rely on **commandId/paymentAttemptId** and persisted state to guarantee a single business effect, even when the broker sees two messages.

## 2. JMSMessageID: provider-managed send identifier

The JMS provider assigns **JMSMessageID** while the producer sends the message, unless ID generation is disabled via a provider-supported option. Values typically start with **ID:**. This is an opaque string to the application: do not parse it for timestamps, broker names, or send ordering.

~~~mermaid
sequenceDiagram
    participant P as Java Producer
    participant B as JMS Provider / Broker
    P->>P: createTextMessage(...)
    Note over P: No message ID for this send yet
    P->>B: send(destination, message)
    B->>B: Assign provider JMSMessageID
    B-->>P: Send completes
    P->>P: message.getJMSMessageID()
~~~

**Consequences:**

1. Read **getJMSMessageID() after send**; never build a business ID from a value not yet assigned by the provider.
2. In a transacted session, **send completion does not mean the transaction has committed**. Do not treat a populated ID as proof the message is durably stored and consumed.
3. A **new send** can receive a **new ID**, even if the body and `commandId` are identical to the previous send.
4. Broker **redelivery of a retained message** usually keeps that message's ID, but that does not cover producer resends or bridges creating new messages.
5. Headers may be altered across bridges, protocol conversions, or different providers; when identity must cross boundaries, send a **stable business ID**.
6. Do not use `JMSMessageID` as a chronological sort key. If events must be applied in version order, use **aggregateVersion/sequence** from the business contract.

### 2.1. Sending a message and reading the ID after send

JMS 2.x example with the Artemis client compatible with **javax.jms**:

~~~java
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSContext;
import javax.jms.Queue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ProviderMessageIdExample {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ActiveMQConnectionFactory(
            System.getenv("MQ_URL"));

        try (JMSContext ctx = factory.createContext(
                 System.getenv("MQ_USER"),
                 System.getenv("MQ_PASSWORD"),
                 JMSContext.SESSION_TRANSACTED)) {

            Queue queue = ctx.createQueue("billing.payment.commands.v1");
            TextMessage message = ctx.createTextMessage(
                "{\"type\":\"ChargePayment\",\"orderId\":\"OD-1042\"}");

            message.setStringProperty("commandId", "cmd-4c91");

            ctx.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(queue, message);

            // The provider has assigned the JMSMessageID for this send.
            System.out.println("Provider ID=" + message.getJMSMessageID());
            ctx.commit(); // Complete the JMS transaction.
        }
    }
}
~~~

**Lab prerequisites:** an Artemis broker with queue **billing.payment.commands.v1** (or valid auto-create configuration), an account with send permission, and **org.apache.activemq:artemis-jms-client** compatible with the broker, Java, and **javax.jms** API. If using **jakarta.jms**, pick the appropriate Jakarta client and update all imports. Calling **createQueue()** in Java only creates a Destination handle; it does not prove the physical queue exists.

### 2.2. When IDs are not generated

JMS offers options such as **JMSProducer.setDisableMessageID(true)** to hint that the provider may skip generating IDs for optimization. Providers may honor or ignore this hint depending on API and implementation.

If an application uses a request–reply style where replies correlate via the request's **JMSMessageID**, it must ensure ID generation is enabled, the value is populated after send, and it is preserved across every hop. **Never assume the ID is always non-null under all optimization settings or forwarding protocols.**

### 2.3. Distinguishing redelivery from producer resend

| Scenario | JMSMessageID | commandId/eventId |
|---|---|---|
| Consumer rolls back and broker redelivers retained message | Usually the original message's ID | Unchanged |
| Producer initiates a new send after timeout | Usually gets a new ID | **Must stay the same** if it is still the same task/event |
| Bridge creates a new message on another provider | May differ by bridge/protocol | Must be passed explicitly in the contract |
| Responder creates a reply message | Reply gets its own ID | May copy `requestId` and related business IDs |

**JMSRedelivered** and **JMSXDeliveryCount** are solely delivery signals and depend on provider capabilities. They do not prove whether two messages from **two sends** share the same business effect.

## 3. JMSCorrelationID: linking request–reply and workflows

**JMSCorrelationID** is an application-settable header used to link related messages. A typical use case: the requester sets an ID on the request; the responder copies that ID onto the reply; the requester receives the reply and matches the ID.

~~~text
Request:
  JMSMessageID       ID:req-send-981
  JMSCorrelationID   req-8bd9
  JMSReplyTo         reply-queue

Reply:
  JMSMessageID       ID:reply-send-224
  JMSCorrelationID   req-8bd9
  JMSReplyTo         null
~~~

It is completely normal that **the reply's `JMSMessageID` does not equal the request's `JMSMessageID`**. They are two independent messages. The requester matches them via **JMSCorrelationID per contract**.

### 3.1. Two valid correlation conventions

**Convention A — requester generates the ID before send:**

~~~text
requestId = UUID generated and persisted by application
request.setJMSCorrelationID(requestId)
send(request)
reply.setJMSCorrelationID(request.getJMSCorrelationID())
requester looks for reply with JMSCorrelationID == requestId
~~~

Advantage: the ID is known **before sending**, making it easy to save request/outbox state and reuse across retries. This is usually the better choice for asynchronous integrations that must survive restarts.

**Convention B — reply correlates using the request's `JMSMessageID`:**

~~~text
send(request)
sentId = request.getJMSMessageID()
reply.setJMSCorrelationID(request.getJMSMessageID())
requester looks for reply with JMSCorrelationID == sentId
~~~

Convention B appears in traditional JMS request–reply designs. Drawback: the requester only learns the ID after send, and a new send may get a different provider ID. It also depends on Message ID generation not being disabled and surviving intermediaries.

**Each integration must agree on a single convention.** If the requester uses Convention A while the responder uses B, messages may still be sent and received without ever matching the waiting session.

### 3.2. When to use which ID

- For **requestId**, use an ASCII/UUID string unique enough within tracked requests.
- For **workflowCorrelationId**, keep it stable across multiple steps of the same process.
- For **causationId**, store the ID of the logical message or event that triggered the current step.
- For **commandId**, use the key of a specific business command; one workflow can have multiple distinct commands.
- For **eventId**, give each logical event a stable ID even when replayed.

`JMSCorrelationID` **does not automatically become a deduplication key**. If a saga issues three commands—**reserve-stock**, **authorize-payment**, **ship-order**—all three may share `workflowCorrelationId`, yet each command must still be processed individually.

### 3.3. Formatting considerations

Using string application IDs such as UUIDs makes exchange across Classic, Artemis, JSON APIs, and logs straightforward. JMS also has a byte-array correlation ID API in certain cases; support and mapping can vary by provider. Do not rely on binary formats unless all parties agree.

Never place passwords, tokens, card details, or customer emails in a correlation ID. Headers can end up in dashboards, metrics, traces, and DLQs.

## 4. JMSReplyTo: destination for returning results

**JMSReplyTo** holds a **Destination** object: a Queue, Topic, TemporaryQueue, or TemporaryTopic depending on the scenario. The requester sets it before send; the responder reads it and **actively sends** a reply. The broker does not generate replies on the application's behalf.

~~~mermaid
sequenceDiagram
    participant R as Requester
    participant B as ActiveMQ
    participant S as Responder
    R->>B: Create reply destination / consumer
    R->>B: Send request (correlationId=req-8bd9, replyTo=Q)
    B->>S: Deliver request
    S->>S: Process business logic
    S->>B: Send reply to Q (correlationId=req-8bd9)
    S->>B: Ack/commit request
    B->>R: Deliver reply
    R->>R: Match correlationId
~~~

Do not equate **a populated `JMSReplyTo`** with a consumer being online or a reply being guaranteed to arrive. The responder must still check destination validity, send permissions, reply deadlines, and disconnect scenarios.

### 4.1. TemporaryQueue vs. fixed queue

| Requirement | **TemporaryQueue** | **Fixed reply queue** |
|---|---|---|
| Waiting briefly for response while requester stays online | Suitable | Suitable |
| Reply may arrive after requester restarts | Not suitable | Can be designed for long retention |
| Lifecycle | Bound to the connection that created it | Managed independently of connections |
| Sending from another connection | Possible if destination is still valid and ACL permits | Yes |
| Receiving replies | Bound to the connection that created the temporary destination | Governed by permissions and consumer/subscription model |
| Managing multiple requests | Can isolate via temporary destinations | Needs correlation selector or dispatcher |
| Recovery and backlog | Do not use for critical late-arriving results | Needs durability, TTL, retention, and owner policies |

A temporary destination typically has its lifecycle tied to a **connection**; closing the connection ends the ability to receive replies on it. A reply arriving after the connection closes must be treated as an **unknown outcome on the requester side**, never assumed to be a business failure.

### 4.2. Security risks

A producer could set **JMSReplyTo** to a destination it is not legitimately permitted to receive from. A responder must not blindly send sensitive data to any arbitrary address supplied in a request. You need:

- Restricted **send/consume** permissions per application or tenant.
- Governed reply namespaces validated against the contract.
- Authentication of the request principal and verification of the intended recipient.
- Sensible reply TTL and payload size limits.
- Avoiding exposure of payment/PII data in shared reply queues.

If `replyTo` is missing, the responder must classify it per contract: the request could be a valid **one-way command**, or a malformed request–reply missing metadata that must be rejected/quarantined. Never write reply-sending logic without a null check.

## 5. Choosing business IDs at the right scope

| Business ID | Example | Meaning | Common mistake |
|---|---|---|---|
| **orderId** | OD-1042 | An order | Using it as a dedup key for all payments on that order |
| **commandId** | cmd-4c91 | One specific logical command | Regenerating a new ID on every retry |
| **eventId** | evt-3b17 | One logical event | Substituting `JMSMessageID` when replaying from an outbox |
| **paymentAttemptId** | pay-try-7f3 | One business-defined payment attempt | Creating a new attempt when the network times out with unknown result |
| **requestId** | req-8bd9 | One request awaiting a reply | Using it to identify an entire multi-step saga |
| **workflowCorrelationId** | checkout-7e82 | A process spanning multiple commands/events | Deduplicating every message in the workflow as duplicates |
| **causationId** | evt-previous-09 | Message/event that caused the next step | Equating it with the current `eventId` |
| **traceId** | OpenTelemetry trace ID | Connects spans/logs | Treating it as an idempotency key |

Example checkout flow:

~~~text
workflowCorrelationId = checkout-7e82

  commandId = reserve-stock-a10       (Inventory Service)
  commandId = authorize-payment-b11   (Payment Service)
  commandId = create-shipment-c12     (Shipping Service)
~~~

All belong to one workflow, yet they are **three distinct tasks**. A single saga ID cannot tell you which step the business domain has already processed.

### 5.1. A concrete message contract

~~~json
{
  "schemaVersion": 1,
  "type": "ChargePayment",
  "commandId": "cmd-4c91",
  "orderId": "OD-1042",
  "paymentAttemptId": "pay-try-7f3",
  "amountMinor": 259000,
  "currency": "VND",
  "occurredAt": "2026-11-17T07:45:00Z",
  "workflowCorrelationId": "checkout-7e82",
  "causationId": "evt-order-confirmed-09"
}
~~~

Properties needed for lookup/selectors can be mirrored:

~~~java
message.setStringProperty("commandId", "cmd-4c91");
message.setStringProperty("orderId", "OD-1042");
message.setStringProperty("workflowCorrelationId", "checkout-7e82");
message.setIntProperty("schemaVersion", 1);
message.setJMSCorrelationID("req-8bd9");
~~~

Do not automatically copy the entire body into message properties. Mirror only necessary fields and ensure **properties match the body**; if `commandId` differs between property and body, the consumer must treat that as a contract error and handle it safely.

### 5.2. Rules for generating IDs before publishing

1. Logical task IDs must be generated at the **request ingress boundary** or initial business transaction, before the outbox publisher begins retrying.
2. If publishing fails ambiguously, replay the **same `commandId`/`eventId`**; do not generate a new ID per send attempt.
3. If a user explicitly initiates a new action under business rules, a new ID may be warranted even if `orderId` stays the same.
4. When calling a payment provider supporting idempotency keys, pass a stable key derived from **paymentAttemptId** and do not change it across retries of the same attempt.
5. Across bridges or wire protocol changes, carry business IDs as contract data; do not rely solely on `JMSMessageID`.

## 6. Java/JMS request–reply lab with Artemis

The lab uses **JMS 2.x**, the **javax.jms** namespace, and a compatible **org.apache.activemq:artemis-jms-client**. If your project uses **jakarta.jms**, update all API imports and the Jakarta client to match your version.

**Setup:** running Artemis broker; ANYCAST queue **billing.payment.commands.v1** provisioned or permitted to auto-create; application has send/consume permissions on the queue and permission to create temporary reply destinations; **MQ_URL**, **MQ_USER**, **MQ_PASSWORD** set. The example URI **tcp://localhost:61616** only works when the matching acceptor is active.

Lab contract:

- The requester generates **requestId** before send and sets **JMSCorrelationID=requestId** and **commandId=requestId** to keep the example simple.
- The requester creates a **TemporaryQueue** and sets it on **JMSReplyTo**.
- The responder reads `JMSReplyTo`, copies **JMSCorrelationID** to the reply, sends the reply, and commits JMS.
- The requester accepts only replies with a matching correlation ID. **No real payment gateway or database is used in the lab.**

### 6.1. Requester

~~~java
import java.util.UUID;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TemporaryQueue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class PaymentRequester {
    public static void main(String[] args) throws Exception {
        String url = required("MQ_URL");
        String user = required("MQ_USER");
        String password = required("MQ_PASSWORD");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);
        String requestId = UUID.randomUUID().toString();

        try (JMSContext ctx = factory.createContext(
                 user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue commands = ctx.createQueue("billing.payment.commands.v1");
            TemporaryQueue replyQueue = ctx.createTemporaryQueue();
            JMSConsumer replies = ctx.createConsumer(replyQueue);
            try {
                ctx.start();
                TextMessage request = ctx.createTextMessage(
                    "{\"type\":\"ChargePayment\","
                    + "\"orderId\":\"OD-1042\","
                    + "\"amountMinor\":259000,"
                    + "\"currency\":\"VND\"}");

                request.setJMSCorrelationID(requestId);
                request.setStringProperty("commandId", requestId);
                request.setJMSReplyTo(replyQueue);

                ctx.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .send(commands, request);

                // Provider ID can only be read after send.
                System.out.println("requestId=" + requestId);
                System.out.println("JMSMessageID="
                    + request.getJMSMessageID());

                Message reply = replies.receive(15000);
                if (reply == null) {
                    System.out.println(
                        "Reply timeout; outcome UNKNOWN. requestId="
                        + requestId);
                    return;
                }
                if (!requestId.equals(reply.getJMSCorrelationID())) {
                    throw new IllegalStateException(
                        "Reply has wrong correlation ID");
                }
                if (!(reply instanceof TextMessage)) {
                    throw new IllegalStateException(
                        "Unexpected reply type");
                }

                System.out.println("Reply payload="
                    + ((TextMessage) reply).getText());
                System.out.println("Reply JMSMessageID="
                    + reply.getJMSMessageID());
            } finally {
                replies.close();
                replyQueue.delete();
            }
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing env: " + key);
        }
        return value;
    }
}
~~~

The code illustrates Convention A: the application's **requestId is known before send**, and the reply preserves that correlation. A `TemporaryQueue` ends its lifecycle when the connection closes; **delete()** in `finally` only reclaims the temporary destination and does not delete the payment queue.

**On timeout, the requester does not know for sure whether the operation completed.** The demo only prints a message; production systems must persist `requestId`/`commandId` durably before sending, provide an API or query to look up the outcome, and never generate a new `paymentAttemptId` merely because a reply was not seen.

### 6.2. Responder

~~~java
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.Destination;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class PaymentResponder {
    public static void main(String[] args) throws Exception {
        String url = required("MQ_URL");
        String user = required("MQ_USER");
        String password = required("MQ_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        try (JMSContext ctx = factory.createContext(
                 user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue commands = ctx.createQueue("billing.payment.commands.v1");
            JMSConsumer requests = ctx.createConsumer(commands);
            try {
                ctx.start();
                Message request = requests.receive(10000);
                if (request == null) {
                    System.out.println("No request");
                    return;
                }

                try {
                    Destination replyTo = request.getJMSReplyTo();
                    String requestId = request.getJMSCorrelationID();
                    String commandId =
                        request.getStringProperty("commandId");

                    if (replyTo == null || requestId == null
                            || !requestId.equals(commandId)) {
                        throw new IllegalArgumentException(
                            "Invalid reply metadata");
                    }
                    if (!(request instanceof TextMessage)) {
                        throw new IllegalArgumentException(
                            "Unexpected request message type");
                    }

                    // LAB ONLY: simulate result, no DB/payment API.
                    TextMessage reply = ctx.createTextMessage(
                        "{\"status\":\"ACCEPTED\","
                        + "\"orderId\":\"OD-1042\"}");

                    reply.setJMSCorrelationID(requestId);
                    reply.setStringProperty("commandId", commandId);

                    ctx.createProducer()
                       .setDeliveryMode(DeliveryMode.NON_PERSISTENT)
                       .setTimeToLive(15000)
                       .send(replyTo, reply);

                    // Receiving request and sending reply belong to the JMS transaction.
                    ctx.commit();
                    System.out.println("requestId=" + requestId);
                    System.out.println("Request JMSMessageID="
                        + request.getJMSMessageID());
                    System.out.println("Reply JMSMessageID="
                        + reply.getJMSMessageID());
                } catch (Exception error) {
                    ctx.rollback(); // Request can be redelivered.
                    throw error;
                }
            } finally {
                requests.close();
            }
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing env: " + key);
        }
        return value;
    }
}
~~~

**Read this example within its boundaries:** the responder uses a **transacted `JMSContext`** to receive the request and send the reply inside the same messaging transaction. **A JMS transaction does not span PostgreSQL or an external payment API.** If the responder updates a database, it needs business deduplication and appropriate transaction coordination. **NON_PERSISTENT** replies suit temporary destinations and short-lived labs; replies that must survive restarts require durable queues/retention and matching delivery modes.

### 6.3. Running and verifying

Start **PaymentResponder** first, then **PaymentRequester** before the responder's 10-second wait expires. The requester waits up to 15 seconds for a reply.

~~~text
Expected output:
  Request JMSMessageID = ID:...          (provider-assigned)
  Reply JMSMessageID   = ID:...          (a different message)
  Request JMSCorrelationID = requestId
  Reply JMSCorrelationID   = requestId
  Requester receives {"status":"ACCEPTED", ...}
~~~

Failure tests:

1. Run the requester while the responder is stopped; after timeout, the temporary reply queue is reclaimed when the requester closes its connection.
2. Start the responder afterward; sending to an expired `replyTo` can fail and roll back the JMS transaction. You need a retry/DLQ policy or response timeout handling rather than retrying forever against a gone destination.
3. Use a **fixed reply queue** to test late replies or persistence across reconnects; ensure proper ACLs, TTL, persistence, and consumers.
4. Send two distinct requests and make the responder reply out of order; correlate by correlation ID, never by arrival order.
5. Perform two sends with the same `commandId`; observe different provider IDs while the application deduplicates via `commandId`.

## 7. Shared reply queues: selector or dispatcher

When using a **fixed reply queue** across many concurrent requests, you need a mechanism to route results by correlation ID.

### 7.1. JMS message selector

JMS allows filtering by **JMSCorrelationID**:

~~~java
String requestId = "req-8bd9";
// Example using only application-generated IDs in a safe format.
String selector = "JMSCorrelationID = '" + requestId + "'";
JMSConsumer consumer = context.createConsumer(replyQueue, selector);
~~~

Selectors only read supported headers/properties and **do not parse JSON bodies**. Never concatenate unvalidated input into a selector because quotes or special characters can cause syntax errors or alter filter conditions. Use application-generated UUIDs, enforce strict formatting, or escape properly per selector syntax.

**Cost:** thousands of concurrent requests can create thousands of short-lived consumers/selectors. Measure CPU, metadata, broker dispatch, and cleanup before choosing this pattern.

### 7.2. A reply dispatcher using a correlation map

~~~mermaid
flowchart LR
    Q["Fixed reply queue"] --> C["Reply Dispatcher"]
    C --> M["requestId → waiter / result"]
    M --> R1["Request A"]
    M --> R2["Request B"]
~~~

One consumer reads replies, matches **JMSCorrelationID**, and resolves a promise/future or updates a database.

- An **in-memory map** is lost on process crash; suitable only when losing waiters is acceptable and another result-lookup path exists.
- A **shared database result store** allows multiple replicas to read results and recover request state, provided the result is persisted before acking the reply.
- A **late** reply can still update state even if the initial HTTP request timed out.
- **Duplicate** replies must be idempotent by `requestId` and reply result version.
- If multiple dispatchers read from the same queue, a reply can land on a different replica from the original requester; the system needs shared state or explicit routing.

**JMSReplyTo** only provides the return address. Matching replies to the right waiter is the application's responsibility.

## 8. Three failure windows and detection strategies

### 8.1. Producer sent, but commit response was lost

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    P->>B: send(commandId=cmd-4c91)
    B->>B: Store message A
    Note over P,B: Network timeout before response
    P->>B: resend(commandId=cmd-4c91)
    B->>B: Store message B
    B->>C: Deliver A, B
    C->>C: Dedupe by cmd-4c91
~~~

The two messages can have **different `JMSMessageID`s**; the producer must keep **commandId** stable across resends. With a transactional outbox, generate the ID before inserting into the outbox and have the publisher reuse the ID from that record.

### 8.2. Consumer commits database before JMS ack

~~~text
1. Receive commandId=cmd-4c91
2. Database commits business outcome successfully
3. Process crashes before JMS ack/commit
4. Broker redelivers message
5. Consumer looks up cmd-4c91: already processed → skip side effect
6. Ack/commit JMS, completing delivery
~~~

Using a business ID handles both **producer resends** and **consumer redeliveries**. **JMSRedelivered** helps with debugging, but does not replace idempotency.

### 8.3. Requester times out while payment completes

~~~text
Requester sends req-8bd9, JMSReplyTo = TemporaryQueue
Responder completes payment, but reply is delayed
Requester times out and closes connection
TemporaryQueue is no longer valid
Requester misses reply even though payment succeeded
~~~

Never treat **timeout = failure**. Query state using **paymentAttemptId/commandId** and support a **RECONCILING** state when the outcome is unknown. If an external payment provider supports idempotency keys, keep the same key across retries to avoid double-charging.

## 9. Inbox-based idempotency: never use JMSMessageID as the key

A deduplication table keyed by business ID can use PostgreSQL:

~~~sql
CREATE TABLE processed_commands (
    consumer_name TEXT NOT NULL,
    command_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    result_json JSONB,
    PRIMARY KEY (consumer_name, command_id)
);
~~~

Business flow:

~~~text
BEGIN DATABASE TRANSACTION
  INSERT INTO processed_commands(consumer_name, command_id)
  VALUES ('payment-worker', commandId)
  ON CONFLICT DO NOTHING
  RETURNING command_id

  If insert succeeded:
      perform business update / store result
  If commandId already existed:
      fetch previously processed result
COMMIT DATABASE TRANSACTION

ACK / COMMIT JMS RECEIVE
~~~

All updates to **processed_commands** and business changes in the database must share the **same transaction**; if business logic rolls back, the deduplication marker must roll back too. The unique constraint handles two duplicate messages arriving concurrently; the application must handle the case where the first transaction is still in progress or the result is not ready yet.

**If the consumer calls an API outside the database**, the SQL transaction does not cover that side effect. Use the downstream API's idempotency key when supported, record results, and reconcile unknown states. For payments, never charge again with a fresh attempt ID merely because a JMS ack was lost.

### 9.1. Choosing the unique key scope

~~~text
(consumer_name, commandId)
(tenant_id, paymentAttemptId)
(consumer_group, eventId)
~~~

Scope must come from business logic. **`UNIQUE(orderId)`** is too coarse if an order can legitimately have multiple payments. **`UNIQUE(JMSMessageID)`** is too narrow if a producer can resend the same command as a new message. Using **workflowCorrelationId** to deduplicate an entire saga is also wrong because a workflow has multiple independent steps.

## 10. Logging and tracing with the right ID types

To diagnose duplicate messages or lost replies, logs should contain both provider IDs and business IDs:

~~~json
{
  "event": "payment-command-consumed",
  "jmsMessageId": "ID:provider-001",
  "jmsCorrelationId": "req-8bd9",
  "commandId": "cmd-4c91",
  "paymentAttemptId": "pay-try-7f3",
  "orderId": "OD-1042",
  "workflowCorrelationId": "checkout-7e82",
  "consumer": "payment-worker",
  "redelivered": true,
  "deliveryCount": 2,
  "result": "already-processed"
}
~~~

This example only illustrates log structure. Providers may populate **JMSXDeliveryCount** and **JMSRedelivered** according to their delivery behavior; do not treat a specific count as a universal definition of all retry forms.

Query keys serve different purposes:

| Query key | Used for |
|---|---|
| **JMSMessageID** | Tracing a specific message at the broker, DLQ, and particular delivery |
| **commandId/eventId** | Grouping all sends/deliveries of the same logical operation or event |
| **JMSCorrelationID/requestId** | Matching requests and replies and investigating timeouts |
| **workflowCorrelationId** | Inspecting a multi-step journey |
| **traceId/spanId** | Investigating spans and logs in observability tools; never for dedup |

With OpenTelemetry, you can propagate **traceparent** via a message property per the appropriate instrumentation standard. **JMSCorrelationID is not automatically `traceparent`**, and a single workflow can span multiple traces. Never store personal data, passwords, or tokens inside IDs just for search convenience.

## 11. ActiveMQ Classic, Artemis, and protocol conversions

JMS defines general semantics for headers, but across Classic/Artemis or bridges, you must test actual compatibility.

| Case | What to verify |
|---|---|
| **Classic + OpenWire JMS client** | Request/reply headers, permission to create `TemporaryQueue`, queue/topic mapping, and client version |
| **Artemis + Core JMS client** | Address/queue routing type, temporary destinations, send/consume permissions, and transactions |
| **AMQP/STOMP/bridge** | Whether correlation ID, reply-to, message ID, and properties are preserved or transformed |
| **Multi-broker forwarding** | Whether temporary reply destinations route back to the requester and whether provider IDs change |
| **Fixed reply queue** | ACLs, persistence, retention, selector/dispatcher, and permissions across replicas |
| **Failover/reconnect** | How the requester recovers correlation state and whether old temporary reply queues stay valid |
| **javax.jms / jakarta.jms** | Matching dependency versions; never mix the two namespaces |

**JMSReplyTo is a `Destination` object** tied to the respective client/provider. Do not assume you can forward a `Destination` created by Classic straight into Artemis via a bridge, or from Core to STOMP, and preserve routing semantics. For cross-protocol integrations, put **string business IDs and correlation keys** in the contract and design explicit reply routing for the topology.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Deduplicating by `JMSMessageID` | Producer resends get new IDs and cause duplicate processing | Use a stable `commandId`/`eventId` |
| Generating a new `commandId` per retry | Loses ability to recognize the same operation | Generate and persist the ID at the business boundary |
| Requester uses app `requestId`, responder uses provider message ID | Reply arrives but never matches the waiter | Agree on a single correlation convention |
| Reading `JMSMessageID` before send | Current send's ID is not available yet | Read after send, or use an application `requestId` |
| Replying to `JMSReplyTo` without validation | May send to wrong or expired destination | Validate contract, ACL, expiry, and error policy |
| Using `TemporaryQueue` for results arriving hours later | Reply is lost when requester connection closes | Use a durable reply queue and persisted state |
| Treating timeout as payment failure | Can charge the customer twice | Query/reconcile using the old attempt ID |
| Using `workflowCorrelationId` as dedup key for all messages | Wrongly drops subsequent steps in the same saga | Deduplicate by each step's `commandId` |
| Acking JMS before business state is durable | Crash loses side effects or results | Commit business state before ACK, with idempotency |
| Assuming JMS transactions span external APIs | Leaves failure windows across systems | Use outbox/inbox, idempotency keys, and reconciliation |

## 13. Practical exercises with passing criteria

### Lab A — Message ID and correlation ID

Run both programs from Section 6. Record the provider IDs of the request and reply and compare with `requestId`. Verify the reply preserves **JMSCorrelationID=requestId**, even though the two messages have different `JMSMessageID` values.

**Pass:** able to explain why the requester does not need the reply's `JMSMessageID` to match the result.

### Lab B — Producer resend and consumer redelivery

Send **two new messages** with the same `commandId` and record both `JMSMessageID`s. Then roll back one message so the broker redelivers it and observe **JMSRedelivered**.

**Pass:** both duplication paths are caught via `commandId`, independent of the redelivery flag or provider ID.

### Lab C — Late-arriving reply

Send a request with a `TemporaryQueue`, let the requester time out and close its connection, then run the responder. Compare against using a **provisioned fixed reply queue** and persistent replies with appropriate retention.

**Pass:** clearly separates **business outcome** from **reply delivery capability**; never concludes timeout means payment failed.

### Lab D — Out-of-order replies

Send requests A and B, intentionally processing B before A. Use a **JMSCorrelationID** selector or a dispatcher routing results by `requestId`.

**Pass:** each reply is matched to the right request regardless of consumer completion order.

### Lab E — Broken correlation contract

Have the requester expect correlation by **app `requestId`**, while the responder intentionally correlates by **request `JMSMessageID`**. Observe the mismatch, then fix both to follow one convention.

**Pass:** identifies the bug at the correlation contract layer rather than blaming the broker for dropping replies.

### Lab F — Lost ACK after database commit

Consumer writes the deduplication marker and business result in the same database transaction, then crashes before JMS ACK. The broker redelivers the message; the consumer recognizes the existing `commandId`, skips the side effect, and ACKs.

**Pass:** two deliveries result in **one business effect**, verified in database records.

## 14. Pre-deployment checklist

- [ ] Clearly separated **JMSMessageID**, **JMSCorrelationID**, **JMSReplyTo**, and business IDs in the contract.
- [ ] **commandId/eventId/paymentAttemptId** is generated and persisted before publish; kept unchanged across retries or outbox replays.
- [ ] Single correlation convention selected for request–reply; both sides follow it.
- [ ] Reply destination designed: temporary vs. fixed, TTL, ACLs, retention, timeout, and cleanup.
- [ ] Requester verifies correlation ID and handles duplicate/late/out-of-order replies.
- [ ] Timeouts do not imply command failure; status lookup via business ID is in place.
- [ ] Consumer implements appropriately scoped idempotency inside the database transaction.
- [ ] When calling external APIs, idempotency keys and reconciliation are used where supported.
- [ ] `JMSMessageID` or delivery count is never used as a business dedup key.
- [ ] Logs capture provider ID, business ID, correlation ID, destination, and execution outcome.
- [ ] No tokens/PII placed in header IDs or JMS properties.
- [ ] Header and `ReplyTo` mapping tested across Classic/Artemis, AMQP/STOMP, or bridges if applicable.
- [ ] Tested resends, rollbacks, timeouts, lost ACKs, and expired reply queues.

**Key takeaway:** **JMSMessageID** identifies a provider-managed message; **JMSCorrelationID** links related messages; **JMSReplyTo** specifies the return channel; **business IDs** determine which operation must execute with once-only business effect. Designing all four cleanly enables ActiveMQ Classic and Artemis to support request–reply, retries, and redelivery while keeping uncertain outcomes reconcilable.
