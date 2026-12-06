# Request–Reply with Reply Queue, Correlation ID, and Timeout

> **Chapter:** Integration Patterns  
> **Scope:** Java JMS/Jakarta Messaging on ActiveMQ Classic or Artemis; examples use **Artemis CORE + Jakarta Messaging 3.x**, Java 17+. This lesson focuses on the request–reply path, choosing a reply destination, matching correlation IDs, bounding wait times, and handling late results. Transaction/redelivery topics are covered only at the boundaries relevant to request–reply.

## 1. The problem: sending asynchronously while needing a result

A quoting API receives a `quote(SKU-42, 2)` request and asks the pricing service to calculate the price through the broker. The caller wants the result within **5 seconds**. Unlike fire-and-forget, the caller must prepare a **return path** for the response and know which response belongs to which request.

```mermaid
sequenceDiagram
    participant C as Requester (API)
    participant B as ActiveMQ Broker
    participant S as Responder (Pricing)
    C->>B: Send M1 to rpc.pricing.requests
    Note over C,B: M1.JMSReplyTo = temp.reply.X
    Note over C,B: M1.JMSCorrelationID = req-123
    B->>S: Deliver M1
    S->>S: Calculate quote
    S->>B: Send R1 to temp.reply.X
    Note over S,B: R1.JMSCorrelationID = req-123
    B->>C: Deliver R1
    C->>C: Match req-123, complete the call
```

**Three components that cannot be conflated:**

| Component | Responsibility | Example |
| --- | --- | --- |
| **Request queue** | Routes requests to one of the responders | `rpc.pricing.requests` |
| **Reply destination** (`JMSReplyTo` header on request) | Indicates where the requester wants to receive the answer | A `TemporaryQueue` or `rpc.pricing.replies.api-1` |
| **Correlation ID** (`JMSCorrelationID` header) | Matches a response to the right pending request | `7b4b...`, stable for the request lifecycle |

`JMSReplyTo` does not generate an answer. The broker only **forwards messages**, while the responder must read this header and **actively send a reply**. Similarly, the broker does not automatically ensure a response contains the right correlation ID; that is **a contract between the two applications**.

Fundamentally, request–reply over JMS is still **two asynchronous messages**. Synchronous invocation is built by the application **waiting** on the reply queue.

## 2. Message contract: `JMSReplyTo` and `JMSCorrelationID`

### 2.1. Request created by the requester

```java
// session: jakarta.jms.Session
Queue requestQueue = session.createQueue("rpc.pricing.requests");
TemporaryQueue replyQueue = session.createTemporaryQueue();

String requestId = java.util.UUID.randomUUID().toString();
TextMessage request = session.createTextMessage("SKU-42:2");

request.setJMSReplyTo(replyQueue);
request.setJMSCorrelationID(requestId);
request.setStringProperty("requestId", requestId);
request.setLongProperty("deadlineEpochMs",
        System.currentTimeMillis() + 5_000L);
```

- `JMSReplyTo` is a **`jakarta.jms.Destination`**, not a queue name passed as a `String`. The responder reads `request.getJMSReplyTo()` and sends to that destination object.
- `JMSCorrelationID` is a **JMS header**. The application can set a UUID or structured ID before calling `send`.
- The `requestId` property is application-specific metadata, useful for logging and tracing. Its value can match `JMSCorrelationID`, but establish a convention so the two sources of truth do not diverge.
- The `deadlineEpochMs` property is an example of a **business contract**, not a standard JMS header or a broker mechanism that automatically cancels overdue requests.

### 2.2. Response created by the responder

```java
Destination replyTo = request.getJMSReplyTo();
String requestId = request.getJMSCorrelationID();

if (replyTo == null || requestId == null || requestId.isBlank()) {
    throw new JMSException("Request missing replyTo/correlationId");
}

TextMessage response = session.createTextMessage(
        "{\"sku\":\"SKU-42\",\"totalVnd\":250000}");
response.setJMSCorrelationID(requestId);
response.setJMSType("PriceQuoted");

// Producer created without a pre-bound destination.
MessageProducer replyProducer = session.createProducer(null);
replyProducer.send(replyTo, response,
        DeliveryMode.NON_PERSISTENT, 4, 10_000L);
```

**Pairing rule:** the responder must **copy `request.JMSCorrelationID` to `response.JMSCorrelationID`** under this contract. Do not use `response.JMSMessageID` as the correlation ID, because that is a **new** ID assigned by the provider for the response.

### 2.3. Two common correlation conventions

| Convention | Requester does | Responder does | Trade-off |
| --- | --- | --- | --- |
| **Application-generated ID** (recommended in example) | Generates `requestId` before `send` and sets `JMSCorrelationID` | Copies that ID to the response | Selector can be created before sending; ID stays stable for trace/retry |
| **Request JMSMessageID** | Sends request, then reads `request.getJMSMessageID()` after `send` | Sets `response.JMSCorrelationID = request.JMSMessageID` | Must wait for provider-assigned ID to know correlation; requires coordinating reply consumer/buffering |

The two approaches **must not be mixed**. If the requester waits for an application-generated correlation ID while the responder sets `request.JMSMessageID`, the reply may arrive on the queue yet **never match the selector**.

With application-generated IDs, prefer string UUIDs with bounded length and character set. If building a selector by string concatenation, **never concatenate arbitrary user input** into the expression: quotes can break the selector or alter its condition.

## 3. Temporary or fixed reply queue?

### 3.1. `TemporaryQueue`: convenient for short synchronous requests

```java
TemporaryQueue replyQueue = session.createTemporaryQueue();
MessageConsumer replyConsumer = session.createConsumer(
        replyQueue, "JMSCorrelationID = '" + requestId + "'");
```

Key characteristics:

- A temporary queue is created by **one connection**; the consumer reading that queue must belong to its owning connection. **Other connections can still send** messages to the temporary queue using the `JMSReplyTo` received in the request.
- A temporary queue lives for the lifetime of the owning connection and is deleted when that connection closes; you can call `delete()` once there are no consumers and it is no longer needed.
- It is **not durable storage for replies across restarts** of the requester. If the requester crashes or reconnects with a new connection, the old reply queue is not restored like a fixed queue.
- When traversing bridges/federation/multiple brokers, the responder must be **able to send** to the temporary destination created by the requester. Do not assume a reply-to object from another broker can always cross provider boundaries.
- Creating a temporary queue **per request** is easy to understand, but carries broker resource/management overhead; high-QPS workloads should measure and consider reusing one per connection.

**Recommended order:** create the reply destination and reply consumer **before sending the request**, then `connection.start()` and send. This avoids the case where the responder answers very quickly before the requester is ready to receive. With a reply queue, messages can queue temporarily even before a consumer attaches, but you should avoid relying on timing or creating race conditions.

### 3.2. Fixed queue: long-lived, but requires reply routing

Example:

```text
request queue:  rpc.pricing.requests
reply queue:    rpc.pricing.replies.api-1
requestId:      req-001
selector:       JMSCorrelationID = 'req-001'
```

The advantage is that the reply destination does not disappear with each connection and can be configured as durable. However, **ownership** must be solved:

- If **requesters A and B** both consume from a reply queue **without a selector/dispatcher**, B may receive a reply meant for A and discard it → A times out even though the broker delivered successfully.
- Opening a consumer **with a per-request selector** can work at low load, but consumer/selector counts scale with in-flight requests; concurrency must be capped and cleaned up on timeout.
- For high throughput, use **one long-lived reply consumer** on a per-instance reply queue or a dispatcher that routes by correlation ID to pending futures. Do not create an unbounded number of consumers per HTTP request.
- A shared reply queue across multiple instances is only safe when **partitioning/selectors/ownership** are explicitly designed. An `AUTO_ACKNOWLEDGE` consumer that picks up the wrong response and ignores it drops the response for the real caller.

### Decision table

| Criterion | TemporaryQueue | Fixed queue |
| --- | --- | --- |
| Lifecycle | Tied to owning connection | Exists independently, per provisioning/retention |
| Ease of getting started | Easy for one synchronous request–reply | Requires managing names, consumers, ACLs, and backlog |
| Requester restart | Old reply queue no longer exists | Can retain replies if consumer/state are designed appropriately |
| Concurrent requests | Must manage temp destination and listener counts | Needs multiplexing via correlation ID |
| Broker bridge/multi-hop | Can be hard to route back | Fixed queues are easier to provision/route |
| Risk of late replies | Destination gone; reply may be undeliverable | Replies accumulate backlog without TTL/cleanup |

**Do not choose a fixed reply queue just because it is "more durable"** if the application still waits only in RAM and loses the `requestId → caller` map on restart. To recover workflows after a restart, you must persist both **pending state and results** in a persistent inbox/workflow store.

## 4. Java in practice: requester with temporary reply queue and timeout

The example uses the **Artemis Jakarta client**, Java 17+, and an Artemis broker running at `tcp://localhost:61616`. The `rpc.pricing.requests` queue is pre-provisioned or auto-created by the broker. Requester and responder both follow the **application UUID** convention; the response carries `JMSCorrelationID` equal to the request ID.

Maven dependency, illustrative version (pick a version compatible with your broker/BOM):

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.50.0</version>
</dependency>
```

Example `PriceRequester.java`:

```java
package demo.rpc;

import java.util.UUID;

import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TemporaryQueue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class PriceRequester {
    private static final long WAIT_MS = 5_000L;

    public static void main(String[] args) throws JMSException {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(required("ARTEMIS_URL"));
        Connection connection = factory.createConnection(
                required("ARTEMIS_USER"), required("ARTEMIS_PASSWORD"));

        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue requests = session.createQueue("rpc.pricing.requests");
                TemporaryQueue replies = session.createTemporaryQueue();

                String requestId = UUID.randomUUID().toString();
                // Hex-and-hyphen UUID is safe to embed in a selector.
                String selector = "JMSCorrelationID = '" + requestId + "'";
                MessageConsumer consumer = session.createConsumer(
                        replies, selector);
                MessageProducer producer = session.createProducer(requests);

                try {
                    connection.start(); // Enable receiving replies.

                    long deadline = System.currentTimeMillis() + WAIT_MS;
                    TextMessage request =
                            session.createTextMessage("SKU-42:2");
                    request.setJMSReplyTo(replies);
                    request.setJMSCorrelationID(requestId);
                    request.setStringProperty("requestId", requestId);
                    request.setLongProperty("deadlineEpochMs", deadline);

                    // Broker TTL for the request, not the receive timeout.
                    producer.send(request, DeliveryMode.PERSISTENT, 4,
                            WAIT_MS);

                    long remaining = deadline - System.currentTimeMillis();
                    if (remaining <= 0L) {
                        throw new IllegalStateException(
                                "Deadline elapsed during send");
                    }

                    Message response = consumer.receive(remaining);
                    if (response == null) {
                        throw new IllegalStateException(
                                "Request timed out: " + requestId);
                    }
                    if (!requestId.equals(
                            response.getJMSCorrelationID())) {
                        throw new IllegalStateException(
                                "Unexpected correlation ID");
                    }
                    if (!(response instanceof TextMessage text)) {
                        throw new IllegalStateException(
                                "Expected TextMessage response");
                    }

                    System.out.println("requestId=" + requestId
                            + " reply=" + text.getText());
                } finally {
                    producer.close();
                    consumer.close();
                    // Can delete() once no consumers remain;
                    // closing the connection also deletes temporary destinations.
                    replies.delete();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }
}
```

**Explanation of key lines:**

1. `TemporaryQueue` creates the **reply destination**; do not send requests into it.
2. `JMSReplyTo` set on the request tells the responder where to reply.
3. `JMSCorrelationID` is generated by the requester before `send`, allowing the selector to be created immediately.
4. `MessageConsumer` is registered before sending the request; `connection.start()` enables receiving.
5. `producer.send(..., WAIT_MS)` passes **time-to-live**, whereas `consumer.receive(remaining)` is the **local wait timeout**. They are not the same operation.
6. On timeout, the requester closes its consumer/temporary queue; it **does not send a cancel command** to the responder and does not guarantee the broker cancels a message already delivered.
7. The reply is checked for both `JMSCorrelationID` and message type; do not trust the body alone.

This pattern makes one request per run, so there is no shared mutable `Session` across threads. With concurrent HTTP requests, **never share a single `Session` across threads**; use request-scoped sessions or a dedicated dispatcher with controlled concurrency.

## 5. Java responder: receiving requests, sending replies, and committing JMS

The responder uses **a transacted `Session`** to bind receiving the request and sending the response within **one local JMS transaction**. This provides atomicity **across JMS operations on the same broker/session**; it does not cover databases, HTTP, or external side effects.

File `PriceResponder.java`:

```java
package demo.rpc;

import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.Destination;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class PriceResponder {
    public static void main(String[] args) throws JMSException {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(required("ARTEMIS_URL"));
        Connection connection = factory.createConnection(
                required("ARTEMIS_USER"), required("ARTEMIS_PASSWORD"));

        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue requestQueue =
                        session.createQueue("rpc.pricing.requests");
                MessageConsumer consumer =
                        session.createConsumer(requestQueue);
                MessageProducer replies = session.createProducer(null);

                try {
                    connection.start();
                    while (!Thread.currentThread().isInterrupted()) {
                        Message incoming = consumer.receive(1_000L);
                        if (incoming == null) {
                            continue;
                        }

                        try {
                            if (!(incoming instanceof TextMessage request)) {
                                throw new JMSException("Unexpected body type");
                            }

                            Destination replyTo = request.getJMSReplyTo();
                            String correlationId =
                                    request.getJMSCorrelationID();

                            if (replyTo == null || correlationId == null
                                    || correlationId.isBlank()) {
                                throw new JMSException(
                                        "Missing replyTo/correlationId");
                            }

                            long deadline = incoming.propertyExists(
                                    "deadlineEpochMs")
                                    ? incoming.getLongProperty(
                                            "deadlineEpochMs")
                                    : 0L;

                            // Do not produce a reply for a request past its deadline.
                            // This policy suits read-only pricing, not necessarily
                            // operations with side effects.
                            if (deadline > 0L
                                    && System.currentTimeMillis() > deadline) {
                                session.commit(); // Retire expired request.
                                continue;
                            }

                            String[] fields =
                                    request.getText().split(":", -1);
                            if (fields.length != 2
                                    || !fields[0].matches("[A-Z0-9-]{1,40}")) {
                                throw new JMSException("Invalid SKU format");
                            }
                            int qty = Integer.parseInt(fields[1]);
                            if (qty < 1 || qty > 100) {
                                throw new JMSException("Invalid quantity");
                            }

                            long totalVnd = 125_000L * qty;
                            String json = "{\"sku\":\"" + fields[0]
                                    + "\",\"qty\":" + qty
                                    + ",\"totalVnd\":" + totalVnd + "}";

                            TextMessage reply =
                                    session.createTextMessage(json);
                            reply.setJMSCorrelationID(correlationId);
                            reply.setJMSType("PriceQuoted");
                            reply.setStringProperty(
                                    "requestId", correlationId);

                            // Only send back to the replyTo provided by the request.
                            // In multi-tenant environments, use an allowlist/
                            // authorization to prevent reply-to injection.
                            replies.send(replyTo, reply,
                                    DeliveryMode.NON_PERSISTENT, 4, 10_000L);

                            // Finalize receiving request and sending reply together.
                            session.commit();
                            System.out.println(
                                    "Replied to " + correlationId);
                        } catch (JMSException | RuntimeException failure) {
                            try {
                                session.rollback();
                            } catch (JMSException rollbackFailure) {
                                failure.addSuppressed(rollbackFailure);
                            }
                            System.err.println(
                                    "Request failed: " + failure.getMessage());
                            // Production: bounded retry with backoff, DLQ, or
                            // explicit error reply for non-retryable errors.
                        }
                    }
                } finally {
                    replies.close();
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }
}
```

### Why does a transacted response still not guarantee the caller sees the reply?

`session.commit()` can confirm that **the request is ACKed and the response is sent** on the broker; however, the requester may have:

- Passed its deadline and closed the temporary queue.
- Experienced a network partition and failed to receive the reply.
- Crashed after the reply reached the client but before the API completed the HTTP response.

Therefore, **a JMS transaction cannot guarantee an HTTP caller always receives exactly one response**. It only governs data boundaries inside the JMS session; recovering business effects still requires separate workflow state and idempotency.

**Data error note:** in the example, an invalid request rolls back and may be redelivered. Production should distinguish **errors unfixable by retry** (return an error reply or route to DLQ per policy) from transient errors to avoid poison messages occupying the queue forever.

## 6. Three different timeouts and deadline rules

```text
t0                         t1                         t2
|--- requester wait 5 s ---|
|-------- request TTL 5 s -------->|  (measured at send time)
|---------------- response TTL 10 s if sent ---------------->|
```

These timestamps are illustrative: `request TTL` starts at **send** time and does not necessarily align with the requester's `t0` clock.

| Limit | Configured on | When exceeded | Does **not** mean |
| --- | --- | --- | --- |
| **Receive timeout** | `consumer.receive(5_000)` or `JmsTemplate.receiveTimeout` | Caller stops waiting, gets `null` if no message yet | Broker canceled the request; responder stopped |
| **Request TTL** | `producer.send(..., timeToLive)` | Undelivered message may be expired by broker | Request already being processed by responder is canceled immediately |
| **Reply TTL** | `replyProducer.send(..., timeToLive)` | Reply expires at the broker after the duration | Requester definitely received the answer |
| **Business deadline** | Property such as `deadlineEpochMs`, system clock | Responder can skip unnecessary work | A mandatory JMS standard or automatic cancellation mechanism |

**Relationships to design:** HTTP timeout, JMS receive timeout, request TTL, responder max processing time, reply TTL, and network latency. For instance, if the requester waits 5 seconds while the request TTL is 10 minutes, the broker can still deliver the request to the responder long after the HTTP caller has given up—wasting resources or causing unwanted side effects.

In the sample code, `deadlineEpochMs` is used to **skip stale requests if work has not started**. In distributed systems, clocks between requester and responder can skew; if strict deadlines are required, synchronize clocks and leave a safety margin. A responder that has already started an external operation (payment, email, database) **cannot automatically undo it** simply because the deadline passed.

### Timeout does not mean the business operation failed

```mermaid
sequenceDiagram
    participant C as Requester
    participant B as Broker
    participant S as Responder
    C->>B: Request(req-123), replyTo=temp.X
    B->>S: Request(req-123)
    Note over S: Processing slowly
    Note over C: 5 seconds elapsed
    C-->>C: Timeout; close temp.X
    S->>B: Late Reply(req-123)
    Note over B,S: Reply may be rejected/have no recipient
```

A requester timeout only states **no reply was received in time**. The responder may not have started yet, may be mid-processing, may have committed to the DB, or may have sent a response that got lost. Therefore, the API should not return a definitive message claiming "transaction did not occur" when all it knows is that it timed out.

If this call produces side effects (booking tickets, transferring money), retries must send a **stable `requestId`/idempotencyKey** and the responder must verify whether the effect already happened; if the caller generates a new ID on every retry, duplicate transactions can easily occur.

## 7. Late, lost, and mis-matched replies

### 7.1. Failure windows to know

| Incident | What requester sees | Possible state on broker/responder | Mitigation |
| --- | --- | --- | --- |
| Send fails before broker receives | Exception | Request was not received | Retry per policy with stable `requestId` |
| Send succeeds, responder has not processed yet | Waits then times out | Message still in request queue | Request TTL/deadline and monitoring |
| Responder finished, reply not sent yet | Waits then times out | Business side effect already occurred | Outbox/idempotency at responder if needed |
| Reply sent, requester timed out | Timeout | Reply exists, but requester closed/stopped listening | Reply TTL, cleanup, track late replies |
| Responder crashes between receive and reply send | Timeout or reply after retry | Request may be redelivered | Transacted consume+reply and idempotency |
| Reply consumed by wrong instance B | Requester A times out | One fixed reply queue read by multiple consumers without proper ownership | Per-instance queue, selector, or reply dispatcher |
| Responder copies wrong correlation ID | Timeout | Reply reaches right queue but misses selector | Contract tests, log IDs on both sides |
| Requester reconnects | Timeout or lost pending state | Old `TemporaryQueue` ended its lifecycle | Do not assume temporary replies survive reconnect |

**Notable edge case:** a requester that times out and retries with the **same `requestId`** but a **new** temporary queue can cause the responder to send **two responses to two different reply destinations** from the different attempts. Business identity must be protected at the responder; correlation does not deduplicate requests by itself.

### 7.2. Fixed reply queues and the "reply stealing" risk

A common flawed design:

```text
rpc.replies (one queue)
  ├─ Requester A: consumer without selector
  └─ Requester B: consumer without selector

Reply for A → broker can deliver to B
B sees correlation ID not in its pending requests → discards it
A times out; message was already ACKed and removed from queue
```

Three safer patterns:

1. **A dedicated reply queue per stable instance/worker**: each instance owns its consumer; restarts can reuse the queue and handle stale replies per policy.
2. **A single dispatcher consumer for one reply queue**: the dispatcher reads once, looks up `correlationId → pending future`, completes the matching request, and logs unmatched replies. If the dispatcher is a shared service, it needs a place to store pending state or a way to route to the right requester.
3. **A selector per outstanding request**: create a consumer with `JMSCorrelationID = '<uuid>'` and close immediately after result/timeout. Simple in practice, but costly at high concurrency.

Do not let a consumer receive all replies and **ACK before knowing who is waiting**, unless the system can afford to drop unmatched replies and has business recovery.

## 8. Spring JMS: `JmsTemplate.sendAndReceive` for short-lived calls

When using Spring Boot and `JmsTemplate`, you can avoid manual boilerplate for creating temporary reply queues:

```java
import java.util.UUID;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import org.springframework.jms.core.JmsTemplate;

public final class PricingClient {
    private final JmsTemplate jmsTemplate;

    public PricingClient(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public String quote() throws JMSException {
        String requestId = UUID.randomUUID().toString();

        Message response = jmsTemplate.sendAndReceive(
                "rpc.pricing.requests",
                session -> {
                    TextMessage request =
                            session.createTextMessage("SKU-42:2");
                    request.setJMSCorrelationID(requestId);
                    request.setStringProperty("requestId", requestId);
                    request.setLongProperty("deadlineEpochMs",
                            System.currentTimeMillis() + 5_000L);
                    return request;
                });

        if (response == null) {
            throw new IllegalStateException("Pricing request timed out");
        }
        if (!requestId.equals(response.getJMSCorrelationID())) {
            throw new IllegalStateException("Wrong correlation ID");
        }
        if (!(response instanceof TextMessage text)) {
            throw new IllegalStateException("Expected text response");
        }
        return text.getText();
    }
}
```

When configuring `JmsTemplate` for polling:

```java
jmsTemplate.setReceiveTimeout(5_000L);
```

`sendAndReceive` creates a temporary reply destination for the call and sets `JMSReplyTo` on the message before sending. The responder still must **read `replyTo` and copy the correlation ID**; using `JmsTemplate` does not make the broker correlate replies for you.

**Watch out:**

- `JmsTemplate.receiveTimeout` bounds how long it waits for the response; it **does not automatically set a matching request TTL**. You must explicitly configure time-to-live in the producer policy if you want requests to expire.
- This call is **synchronous and blocks a thread** while waiting; under high HTTP request volumes, limit concurrency and total reply destinations.
- If you need typed DTOs, configure a `MessageConverter` or decode the `TextMessage` at the caller. `sendAndReceive` returns a **raw `Message`**, not an `OrderQuote` Java object.
- For long-running, multi-step workflows or those that must survive restarts, use an async reply consumer + persisted correlation state rather than blocking an HTTP thread on JMS.

## 9. Broker configuration and related access permissions

### 9.1. Artemis anycast request queue

Snippet in Artemis `broker.xml`, inside the `<addresses>` section:

```xml
<addresses>
    <address name="rpc.pricing.requests">
        <anycast>
            <queue name="rpc.pricing.requests" durable="true"/>
        </anycast>
    </address>
</addresses>
```

A request queue uses **anycast** so each request is handled by one responder. The reply destination can be a temporary queue created by the JMS client; if the broker denies dynamic destination creation, request–reply fails when creating the temporary queue even if the request queue already exists.

**Security checks needed:**

- Requester has **send** permission on `rpc.pricing.requests`.
- Requester is permitted to create/read its own temporary reply destination.
- Responder has **consume** permission on the request queue and **send** permission to the required reply destinations.
- If using a fixed reply queue, configure explicit ACLs and ownership conventions.
- `JMSReplyTo` from a message is **sender-supplied input**. Do not grant the responder permission to send to arbitrary sensitive queues when request sources are untrusted; validate destinations and enforce ACLs to prevent **reply-to injection**.

With ActiveMQ Classic, the same Java JMS API can be used, substituting the Classic Jakarta/`javax.jms` client matching your stack and configuring `transportConnector`/destinations/security per Classic. Do not copy Artemis `broker.xml` into Classic `activemq.xml`.

### 9.2. Do not let reply queues turn into unbounded storage

For fixed reply queues, configure TTL, unmatched reply handling, backlog metrics, and cleanup procedures. For temporary queues, limit concurrency and clean up connections/consumers on error. Regardless of queue type, log `requestId`, queue name, and deadline timestamp, but **never log bodies containing PII or tokens**.

## 10. End-to-end verification and fault injection

**Setup:** test Artemis broker, `rpc.pricing.requests` queue, the `PriceResponder` and `PriceRequester` classes, and env vars `ARTEMIS_URL`, `ARTEMIS_USER`, `ARTEMIS_PASSWORD`. Use the matching Artemis Jakarta client; do not share queues with production services.

Example environment variables:

```text
ARTEMIS_URL=tcp://localhost:61616
ARTEMIS_USER=rpc_lab
ARTEMIS_PASSWORD=<environment-provided secret>
```

### Lab A — Happy path

1. Start `PriceResponder` and verify a consumer is listening on `rpc.pricing.requests`.
2. Run `PriceRequester`, observing the request ID and JSON reply within the deadline.
3. Verify `reply.JMSCorrelationID == request.JMSCorrelationID`; confirm the reply arrives on the temporary queue, not the request queue.
4. Stop the requester. Verify the temporary queue is not retained like a fixed durable queue.

### Lab B — Correlation mismatch or missing `replyTo`

1. On the test broker, change the responder to set `reply.setJMSCorrelationID("wrong-id")`.
2. Run the requester; because the selector does not match, the requester times out even though the reply was sent to the temporary queue.
3. Send a request without `JMSReplyTo`; the responder must fail in a controlled manner without guessing a target queue.
4. Restore the valid code and verify infinite dead-letter/retry loops are avoided for invalid requests.

### Lab C — Timeout and late reply

1. Increase responder processing time beyond 5 seconds; the requester must time out.
2. Verify that a timeout does **not** prove the business action never occurred. Once the temporary queue is closed, a late reply may fail to send/deliver.
3. Attach `deadlineEpochMs` and verify whether the responder skips unstarted requests past the deadline.
4. Resend the same `requestId` from a test client and verify idempotency when the responder has side effects.

### Lab D — Multiple requesters, fixed queue

1. Create queue `rpc.pricing.replies.shared` and two requesters A/B both consuming without selectors.
2. Send multiple requests with different `requestId` values; observe replies being mistakenly consumed by the non-owning instance.
3. Replace with **per-correlation-ID selectors** or **separate reply queues per instance**.
4. Inspect total active consumers, queue depth, reply TTL, and cleanup after timeouts.

### Lab E — Transaction boundary

1. Make the responder roll back **before** `session.commit()`, confirming the request can be redelivered and the response is not committed.
2. Crash **after** `session.commit()` but before the requester receives the reply; observe that the requester can time out even though the broker committed JMS.
3. If updating a DB outside JMS, store an idempotency marker keyed by `requestId` so side effects do not repeat on request redelivery or requester retry.

### Expected observation table

| Scenario | Request queue | Reply queue | Requester |
| --- | --- | --- | --- |
| Valid request, fast responder | Message processed/ACKed | Reply has matching correlation ID | Receives result |
| Wrong correlation ID | Request may have been processed | Reply fails selector match | Times out |
| No responder | Backlog until TTL/expiry | No reply | Times out |
| Responder too slow | Request may be delivered | Reply late or destination gone | Times out |
| Fixed queue with wrong competing consumers | Request processed | Reply may be picked up by another consumer | Real caller times out |
| Responder transaction rolls back | Request eligible for redelivery | Reply not committed | Keeps waiting or times out |

## 11. Request–reply implementation checklist

- [ ] Set the right **request queue**, without mixing it up with the reply destination.
- [ ] Request sets `JMSReplyTo` and `JMSCorrelationID`; responder replies to the specified destination and copies the ID.
- [ ] Pick **one** correlation convention (application UUID or request `JMSMessageID`) and do not mix them.
- [ ] Use temporary queues only when losing replies across disconnect/restart is acceptable.
- [ ] Fixed queues have ownership/selectors/dispatchers to prevent consumers from stealing replies.
- [ ] Consumers are created at the right time, cleaned up on timeout, and pending requests are bounded.
- [ ] Set receive timeout, request TTL, reply TTL, and business deadline per SLO; do not conflate them.
- [ ] Understand that **timeout does not cancel business effects** and does not prove request failure.
- [ ] On retry, reuse a stable `requestId` and ensure the responder is idempotent if side effects exist.
- [ ] Responder separates transient errors from invalid requests to avoid poison loops.
- [ ] Enforce ACLs for the request queue and temporary or fixed reply queues; guard against reply-to injection.
- [ ] Monitor p95/p99 latency, timeout rate, unknown replies, backlog, and correlation mismatches.
- [ ] Test responder loss, network partitions, late replies, and crashes around JMS commit.

## References

1. [Jakarta Messaging 3.1 Specification — JMSReplyTo, JMSCorrelationID, and request/reply](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html).
2. [Jakarta Messaging 3.1 — Message API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/message).
3. [Jakarta Messaging 3.1 — TemporaryQueue API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/temporaryqueue).
4. [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html).
5. [Spring Framework — JmsTemplate API](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/jms/core/JmsTemplate.html).
6. [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html).
