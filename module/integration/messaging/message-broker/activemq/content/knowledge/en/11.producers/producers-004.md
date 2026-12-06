# The Boundary Between a Successful Send and Completed Consumer Business Processing

> **Chapter:** Producer  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous messaging with queues/topics, routing, and JMS; hands-on producer/consumer, acknowledgment, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Lesson scope:** Clarify precisely **what operation the producer has completed** when `send()` returns or a JMS transaction commits, and **what cannot yet be claimed** about the consumer or business side effects. Examples run on Artemis with `jakarta.jms`; principles are compared with ActiveMQ Classic where needed.

## 1. What does a successful `send()` call tell you?

An API receives a shipment creation request, sends a `shipping.create` message to ActiveMQ, and returns a result:

~~~java
producer.send(queue, message);
return "Shipment created"; // Overstated claim
~~~

The design flaw here is **equating two different events**:

- **Event A — request sent/accepted:** producer software completes the publish operation per the JMS provider's contract, or commits the message-sending transaction.
- **Event B — business completion:** a consumer has received the request, applied the change to the business system, and the system can prove that outcome.

A does not imply B. The consumer may be offline, the queue may have a backlog, the message may not have reached the consumer yet, a callback may fail, the message may expire, move to a DLQ, or business state may commit while the JMS ACK remains unconfirmed.

For example: during peak traffic, the API creates a shipping request and the broker accepts the message in 15 ms; the worker waits 30 minutes because the carrier API is rate-limited. `send()` returned successfully long ago, yet the shipment does not exist. If the frontend immediately shows **"Shipment created,"** the state shown to the customer does not reflect reality.

**Sound response contract:** `202 Accepted` or status `PENDING` when only the request has been recorded; announce `COMPLETED` only after evidence of actual business completion exists. If an HTTP API returns `201 Created`, make clear **which resource was created** (such as the request record) rather than implicitly promising the background task is finished.

## 2. Confirmation milestones along the path

~~~mermaid
sequenceDiagram
    participant API as Order API / Producer
    participant B as ActiveMQ broker
    participant W as Shipping consumer
    participant DB as Business DB

    API->>B: send shipping.create (eventId=E42)
    Note over API,B: Milestone P: send/producer transaction succeeded
    B-->>API: Confirmation per client/protocol/transaction
    Note over API,W: Consumer may still be offline
    B->>W: Deliver E42
    Note over B,W: Milestone D: message delivered, not yet proven processed
    W->>DB: Write shipment + eventId in DB transaction
    DB-->>W: DB commit succeeded
    Note over W,DB: Milestone B: business side effect DB-committed
    W->>B: JMS ACK/commit
    Note over W,B: Milestone A: broker records delivery completion
    W-->>API: No automatic reply via JMS send
~~~

| Milestone | Observable evidence | What can be claimed | What cannot yet be claimed |
|---|---|---|---|
| **P0 — producer calls `send`** | Method invoked | Application attempted to publish | Whether the broker received it |
| **P1 — `send` returns normally** | No exception from send operation | Send completed per client/provider semantics at that moment | Message was received or processed by a worker |
| **P2 — producer JMS transaction commit returns successfully** | `session.commit()` / `JMSContext.commit()` succeeds | Producer-side JMS transaction was confirmed committed by provider | Consumer completed, consumer DB committed |
| **Q — message entered the right queue** | Queue/binding, enqueue count, or message present in queue | Broker routed/stored the message in the configured destination | Any consumer is receiving or successfully processing it |
| **D — broker delivers message** | Message delivery/in-flight or `receive()` / `onMessage()` | Consumer received a delivery | Business state committed |
| **B — business commit** | DB transaction commit + verified business state read | Business effect in that transaction completed | Broker received ACK; non-DB side effects all completed |
| **A — JMS ACK/commit completes** | Consumer-side commit/ACK and broker state | Broker can mark the delivery processed under JMS | All external systems reached desired state |

**The ordering between B and A must be deliberate:** when using separate DB and JMS transactions, normally **commit DB first, then commit JMS ACK**. The gap between these two milestones creates a window for redelivery. If reversed to ACK before DB commit, a process crash can lose the request even though business work never completed.

A message does not necessarily traverse this entire path: it can expire, fail to route to a queue, roll back repeatedly into a DLQ, or sit for a long time while consumers are offline. Hence `sent` counts cannot serve as `business completed` counts.

### 2.1. Returning from `send()` is not a business ACK

Some libraries or client configurations perform synchronous broker send confirmation; others buffer/send asynchronously or defer durability until transaction commit. What can be claimed **depends on**:

- Sync/async send and client/provider response-waiting policies.
- `DeliveryMode.PERSISTENT` vs. `NON_PERSISTENT`.
- Whether the session is transacted, and whether **commit** has executed.
- Persistence, journal, sync, replication, HA policies, and broker health.
- Existence of the address/queue, routing, security, expiry, and unroutable-message policy.

Do not jump from the word "success" to "durably written across multiple brokers and completed by a worker." Always state **success of which operation**, at **what guarantee level**.

## 3. Three independent transaction layers to distinguish

### 3.1. Producer-side JMS transaction

In a transacted JMS session:

~~~java
producer.send(queue, message); // Enlists send in JMS transaction
session.commit();              // Commits the send transaction
~~~

`send()` returning normally **before** `commit()` is insufficient to claim the message was published as a completed transaction. On `rollback()`, uncommitted sends in that transaction are canceled per the JMS contract. If the network fails at commit time, the client may not know whether the broker committed; retrying can create a second message.

### 3.2. Business database transaction

Order API's DB transaction saves the order; Shipping worker's DB transaction creates the shipment. These two transactions **do not automatically belong to the same transaction as the JMS transaction**, even if executed in the same Java method.

For example:

~~~text
Order API DB COMMIT ----> Producer JMS COMMIT
        ^                         ^
        |                         |
   Separate DB             Separate Broker/JMS
~~~

After DB commit and before JMS commit, the application can crash: the order exists with no shipping request. Conversely, if you publish before DB commit and the DB rolls back, the worker may receive an invalid `orderId`. This is the **dual-write** problem; the standard solution is the **transactional outbox**.

### 3.3. Consumer-side JMS transaction

The consumer receives the message, runs its business handler, and then ACKs in a transacted session:

~~~text
Consumer RECEIVE -> Business DB COMMIT -> JMS ACK COMMIT
                             |                 |
                       business effect    delivery state
~~~

If it crashes after DB commit but before JMS ACK commit, the broker can redeliver. Hence you need an **idempotent consumer** keyed on a stable `eventId` stored/checked inside the same DB transaction as the business effect.

**No single JMS transaction automatically spans DB + broker + carrier API.** XA can coordinate certain compatible resources, but raises integration and operational complexity; never promise exactly-once for side effects outside transactional scope.

## 4. Delivery mode, timeouts, and post-failure ambiguity

### 4.1. `PERSISTENT` is a durable-storage request, not business proof

In JMS:

~~~java
producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.send(message);
~~~

`PERSISTENT` asks the provider to handle the message durably. This helps across broker restarts, yet **reveals nothing** about what a worker did and does not replace broker storage/replication configuration. A non-durable queue, expiry policy, missing route, or total storage loss all affect the outcome.

Verifying broker durability requires **broker restart and recovery tests** tied to specific storage settings. Verifying business completion requires checking **business state**.

### 4.2. "Send exception" does not guarantee the broker never received it

~~~text
Producer                       Broker
   |  send(E42)                  |
   |---------------------------->|
   |                             | Accept/commit E42
   |    commit OK response       |
   X<----------------------------| network drops before client sees reply
   |
   | retry E42 ---> another delivery may occur
~~~

If the client hits a timeout or exception at a network boundary, the outcome can be **unknown**: the broker may have committed, or it may not have. Therefore:

- Do not generate a **new `eventId`** on each retry of the same business request.
- The receiver must deduplicate by `eventId` or a stable business key.
- The producer should use an intermediate state like `UNKNOWN` / `RETRY_PENDING` when evidence is missing, instead of hard-recording "send failed and definitely never reached broker."
- If end-to-end completion proof is needed, build an independent business-state tracking mechanism.

### 4.3. Asynchronous send has multiple kinds of "completion"

JMS 2.0+ provides an asynchronous send API via `JMSProducer.setAsync(CompletionListener)`. The `onCompletion` callback indicates that the **send operation** finished according to the JMS provider, while `onException` reports a failure of that operation. It does **not** indicate the consumer finished, replace transaction commit, or act as a business ACK.

Especially with transacted sessions, distinguish send completion callbacks from **transaction commit**, and avoid manipulating transactions/sessions on the wrong thread from within a callback. In the lab below we use **synchronous transacted sends** so milestones remain clearer.

With **ActiveMQ Classic 5.x**, client options such as `useAsyncSend` or `alwaysSyncSend` also affect when the producer waits on the broker. Those options are Classic client details, **not JMS standard**, and even setting `alwaysSyncSend=true` **does not mean the consumer has finished**. Do not blindly carry Classic options over to the Artemis client.

## 5. Hands-on: observing producer success before the consumer runs

The lab uses **Artemis 2.40.0**, **JDK 17**, **Jakarta Messaging 3.1** API, and an ANYCAST queue `shipping.commands`. You need a running Artemis broker, endpoint `tcp://127.0.0.1:61616` supporting the native Artemis client, and a user with `send` / `consume` permissions.

### 5.1. Broker configuration: route to the right queue

Snippet **placed inside the existing `<addresses>`** of Artemis `broker.xml`:

~~~xml
<address name="shipping.commands">
    <anycast>
        <queue name="shipping.commands" durable="true"/>
    </anycast>
</address>
<address name="DLQ">
    <anycast>
        <queue name="DLQ"/>
    </anycast>
</address>
~~~

If the address/queue already exists, check its binding instead of adding duplicates. In Artemis, producers send to an **address** and queues receive routed messages; in this example, JMS queue name `shipping.commands` maps to the address/queue of the same name.

Snippet **placed inside the existing `<address-settings>`** and merged with any matching rule if present:

~~~xml
<address-setting match="shipping.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
</address-setting>
~~~

This configuration lets you observe that after repeated consumer rollbacks, a message can move to the DLQ. A valid DLQ queue/binding must exist and the policy must be loaded. **Do not confuse DLQ with send failure:** the producer may have committed JMS very early, while DLQ entry happens later after repeated processing failures.

### 5.2. Maven

Structure:

~~~text
producer-boundary-lab/
├── pom.xml
└── src/main/java/lab/BoundaryLab.java
~~~

`pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab</groupId>
    <artifactId>producer-boundary-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.40.0</version>
        </dependency>
        <dependency>
            <groupId>jakarta.jms</groupId>
            <artifactId>jakarta.jms-api</artifactId>
            <version>3.1.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The API and package here are **`jakarta.jms`**. Classic 5.x typically uses `org.apache.activemq:activemq-client` and `javax.jms`; pick the client matching your actual broker and version, and never mix the two namespaces in the same example.

### 5.3. Java send/receive with separate milestone logs

Create `src/main/java/lab/BoundaryLab.java`:

~~~java
package lab;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class BoundaryLab {
    private static final String QUEUE = "shipping.commands";

    private BoundaryLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            throw new IllegalArgumentException(
                    "Usage: send <eventId> <orderId> | receive");
        }

        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);
        switch (args[0]) {
            case "send" -> {
                if (args.length != 3) {
                    throw new IllegalArgumentException(
                            "send requires <eventId> <orderId>");
                }
                send(factory, user, password, args[1], args[2]);
            }
            case "receive" -> receive(factory, user, password);
            default -> throw new IllegalArgumentException("Invalid mode");
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return value;
    }

    private static void send(ConnectionFactory factory,
                             String user, String password,
                             String eventId, String orderId)
            throws Exception {

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue(QUEUE);
            TextMessage message = context.createTextMessage(orderId);
            message.setStringProperty("eventId", eventId);
            message.setStringProperty("schemaVersion", "1");

            context.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .setTimeToLive(0)
                   .send(queue, message);

            System.out.println("SEND_CALLED eventId=" + eventId);
            // Send is inside a JMS transaction; this is the commit milestone.
            context.commit();

            System.out.println("PRODUCER_JMS_COMMITTED eventId=" + eventId);
            System.out.println("JMSMessageID=" + message.getJMSMessageID());
            System.out.println(
                    "UNKNOWN: whether consumer has completed business work");
        }
    }

    private static void receive(ConnectionFactory factory,
                                String user, String password)
            throws Exception {

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            JMSConsumer consumer =
                    context.createConsumer(context.createQueue(QUEUE));

            Message message = consumer.receive(5000);
            if (message == null) {
                System.out.println("NO_DELIVERY_IN_5_SECONDS");
                return;
            }

            try {
                String eventId = message.getStringProperty("eventId");
                String orderId = message.getBody(String.class);
                if (eventId == null || eventId.isBlank()) {
                    throw new IllegalArgumentException("Missing eventId");
                }

                System.out.println("DELIVERED eventId=" + eventId
                        + " orderId=" + orderId);

                if (orderId.startsWith("FAIL:")) {
                    throw new IllegalStateException(
                            "Simulated business handler failure");
                }

                // LAB: simulation only, NO business database write.
                // Production: replace with DB transaction + idempotency.
                System.out.println("BUSINESS_SIMULATED eventId=" + eventId);

                context.commit(); // Consumer JMS ACK commit.
                System.out.println("CONSUMER_JMS_COMMITTED eventId=" + eventId);

            } catch (Exception failure) {
                System.err.println("BUSINESS_ERROR " + failure.getMessage());
                context.rollback(); // Let broker redeliver per policy.
                throw failure;
            }
        }
    }
}
~~~

**Interpreting results honestly:**

- `PRODUCER_JMS_COMMITTED`: the JMS-side send transaction was confirmed by the provider. **There is no automatic notification back to the producer when the consumer completes.**
- `DELIVERED`: the consumer received the message. This is only the delivery milestone.
- `BUSINESS_SIMULATED`: the example code **has no DB**. Never use this log line as proof of production shipment creation.
- `CONSUMER_JMS_COMMITTED`: the consumer committed the JMS transaction corresponding to ACK. In production, complete the DB transaction before this milestone and handle duplicates.
- Provider-generated `JMSMessageID` does not replace a business-generated `eventId` kept stable across retries.
- `JMSContext` in the simplified API auto-starts by default under JMS; the consumer here does not need an explicit `Connection.start()` call as in the classic API.

### 5.4. Running and observing the boundary

In PowerShell:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "lab"
$env:BROKER_PASSWORD = "lab-password"
mvn -q -DskipTests package
~~~

From the Maven directory:

**Step A — run only the producer, without running the consumer:**

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.BoundaryLab" "-Dexec.args=send evt-042 order-042"
~~~

Expected output:

~~~text
SEND_CALLED eventId=evt-042
PRODUCER_JMS_COMMITTED eventId=evt-042
JMSMessageID=ID:...
UNKNOWN: whether consumer has completed business work
~~~

Open the management console and inspect queue `shipping.commands`. If there are no other consumers, the broker allows routing, and the message has not expired, it is waiting in the queue. **The producer is done, yet business processing has not even been attempted.**

**Step B — run the consumer:**

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.BoundaryLab" "-Dexec.args=receive"
~~~

Expected output:

~~~text
DELIVERED eventId=evt-042 orderId=order-042
BUSINESS_SIMULATED eventId=evt-042
CONSUMER_JMS_COMMITTED eventId=evt-042
~~~

Queue depth may return to 0 after ACK, yet **that still does not prove the shipping DB was updated** because the lab only simulates it.

**Step C — consumer failure after a successful send:**

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.BoundaryLab" "-Dexec.args=send evt-043 FAIL:simulated"
mvn -q exec:java "-Dexec.mainClass=lab.BoundaryLab" "-Dexec.args=receive"
~~~

The producer still prints `PRODUCER_JMS_COMMITTED`. The consumer logs an error, calls `rollback()`, and exits with an exception. If you keep receiving and the broker policy is active, the message can be redelivered and then moved to the DLQ after the attempt limit. **Coexistence of send success and business failure** is precisely the outcome to observe.

If prior messages remain in the queue, running `receive` is not guaranteed to pick up `evt-043`; use a clean lab queue or match the event ID and status in the console. Never directly edit user-serving queue data just to reproduce a demo.

## 6. Business-status feedback protocols: how does a producer actually learn completion?

JMS `send()` has no built-in mechanism announcing "consumer committed the business DB." For the producer, API, or frontend to know, **you must design an explicit application contract**.

### 6.1. Option 1 — API returns requestId; client polls status

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Shipping API
    participant DB as Status DB
    participant MQ as ActiveMQ
    participant W as Worker

    U->>A: POST /shipping-requests
    A->>DB: Create PENDING request
    A-->>U: 202 Accepted + requestId
    A->>MQ: Publish via outbox relay
    MQ->>W: Deliver command
    W->>DB: Execute business logic, write COMPLETED
    W->>MQ: ACK after DB commit
    U->>A: GET /shipping-requests/{requestId}
    A->>DB: Read status
    A-->>U: COMPLETED / FAILED / PENDING
~~~

Example statuses:

| Status | Meaning | Required evidence |
|---|---|---|
| `PENDING` | Request recorded, no business result yet | DB transaction creating the request has committed |
| `QUEUED` (optional) | Relay has publish evidence per chosen contract | JMS send/commit and outbox update procedure |
| `PROCESSING` (optional) | Worker started, though it could crash/retry | Time-bounded lease/timestamp; requires reconciliation |
| `COMPLETED` | Business result committed and queryable | Business data and status consistent in DB transaction |
| `FAILED` | System finalized business failure per policy | Error classified, cause/log recorded, appropriate re-drive flow |

`QUEUED` and `PROCESSING` are not mandatory statuses. If used, clarify who updates them and how stale states are handled. Many systems only need `PENDING`, `COMPLETED`, `FAILED`, and a queryable `requestId`.

**This is usually the right pattern for HTTP APIs:** return `202 Accepted` with a `requestId`/status URL instead of blocking on a consumer that may run minutes later.

### 6.2. Option 2 — consumer publishes a separate completion event

The consumer can publish a `shipping.completed` or `shipping.failed` event after writing business state. Interested parties subscribe to this event and match on `correlationId` or `requestId`.

However, publishing the result also faces a **dual write** with updating the business DB. Therefore, write **the business result and the result outbox event in the same DB transaction**, then let a relay publish the result event. Result events can also arrive duplicated or late; consumers receiving results must be idempotent.

### 6.3. Do `JMSReplyTo` and `JMSCorrelationID` solve this automatically?

No. These two fields help **route replies and correlate request–reply**:

- `JMSReplyTo`: destination where the consumer can send a reply.
- `JMSCorrelationID`: ID allowing the client to match a reply to its request.

They **do not force the consumer to reply** and **do not guarantee the reply is sent after DB commit**. If using request–reply for long-running business work, you still need timeouts, correlation, persistent state, idempotency, and handling for lost/duplicate/late replies. For long-running tasks, status polling or completion events are usually clearer than waiting on an immediate JMS reply.

## 7. Transactional outbox: closing the gap between producer DB and JMS

Suppose Order API must both save an order and emit `shipping.create`. If implemented as:

~~~text
BEGIN DB
INSERT orders
COMMIT DB
JMS SEND
~~~

If the process dies after `COMMIT DB` but before `JMS SEND` → the order is created without a shipping command. Reversing the order does not solve it either: JMS publish succeeds, then DB rollback leaves an ungrounded command.

**Transactional outbox** changes the contract: the API commits **order + outbox row** in one DB transaction. A separate relay sends from the outbox to the broker.

~~~mermaid
flowchart LR
    API["Order API"] -->|"Single DB transaction"| DB[("orders + outbox")]
    DB -->|"outbox PENDING"| R["Outbox relay"]
    R -->|"JMS send + commit"| Q[("shipping.commands")]
    Q --> W["Shipping consumer"]
    W -->|"idempotent DB transaction"| S[("shipping + processed_events")]
    S -->|"JMS ACK/commit after DB"| Q
~~~

### 7.1. Minimal PostgreSQL schema example

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    shipping_state VARCHAR(32) NOT NULL DEFAULT 'PENDING'
);

CREATE TABLE outbox (
    event_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL REFERENCES orders(order_id),
    event_type VARCHAR(64) NOT NULL,
    payload TEXT NOT NULL,
    published_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE processed_events (
    event_id VARCHAR(64) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Inside one **DB transaction** of Order API:

~~~sql
BEGIN;

INSERT INTO orders (order_id, shipping_state)
VALUES ('order-042', 'PENDING');

INSERT INTO outbox (event_id, order_id, event_type, payload)
VALUES ('evt-042', 'order-042', 'shipping.create', 'order-042');

COMMIT;
~~~

The relay fetches rows with `published_at IS NULL`, sends a message carrying the **exact persisted `event_id`** via JMS persistent/transacted delivery, and then updates `published_at`. To run multiple relays, use a claim/lease mechanism or proper locking (e.g., `FOR UPDATE SKIP LOCKED` with a clear transaction strategy); never let two relays freely pick up the same row.

### 7.2. After JMS commit, the relay crashes before marking published

~~~text
Relay picks evt-042
   -> JMS send + commit succeeds
   -> Process crashes
   -> published_at is still NULL
   -> Relay restarts and resends evt-042
~~~

Outbox solves **lost events from dual writes**, yet **does not automatically prevent duplicate sends**. Hence the receiver must deduplicate by `eventId`. Using `JMSMessageID` as a deduplication key is unstable when retries create new messages; use the business key persisted in the outbox.

**Note:** mark `published_at` only after receiving publish/commit results per the producer contract. If the broker times out or returns an uncertain state, do not prematurely mark it definitively sent; re-publishing must tolerate duplicates.

## 8. Idempotent consumer: complete business effects before ACK

In the shipping DB, `processed_events(event_id)` and the shipping status update should commit in **the same transaction**. A Java/JDBC snippet illustrates how to apply this, assuming a configured `DataSource`:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ShippingHandler {
    private final DataSource dataSource;

    public ShippingHandler(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void handleIdempotently(String eventId, String orderId)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO processed_events (event_id) "
                        + "VALUES (?) ON CONFLICT DO NOTHING")) {
                    statement.setString(1, eventId);
                    inserted = statement.executeUpdate();
                }

                if (inserted == 1) {
                    try (PreparedStatement statement =
                            connection.prepareStatement(
                                    "UPDATE orders "
                                    + "SET shipping_state = 'READY' "
                                    + "WHERE order_id = ?")) {
                        statement.setString(1, orderId);
                        if (statement.executeUpdate() != 1) {
                            throw new SQLException(
                                    "Order not found " + orderId);
                        }
                    }
                }

                // If inserted == 0: eventId already processed; do not repeat.
                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                connection.rollback();
                throw failure;
            }
        }
    }
}
~~~

This snippet illustrates **idempotency within the same PostgreSQL database** as `orders`. It does not create an actual shipment via an external API, and assumes `order_id` is unique and updating `shipping_state='READY'` is the intended business behavior. For multi-database data or external non-DB side effects, you need workflows/idempotency keys/counterpart outboxes and separate reconciliation.

In the transacted consumer:

~~~java
Message message = consumer.receive(5000);
if (message != null) {
    try {
        String eventId = message.getStringProperty("eventId");
        String orderId = message.getBody(String.class);

        if (eventId == null || eventId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Message missing identifiers");
        }

        handler.handleIdempotently(eventId, orderId); // DB COMMIT inside
        context.commit();                             // JMS ACK COMMIT after
    } catch (Exception failure) {
        context.rollback();
        throw failure;
    }
}
~~~

If the consumer dies **after** DB commit but **before** JMS ACK, redelivery sees that `eventId` already exists and skips updating shipping a second time, then still commits JMS to remove the message from the queue. This achieves **single business effect** within that specific DB transaction even when delivery is at-least-once.

**An ordering caveat:** if business state transitions rely on multiple events for the same `orderId`, `eventId` idempotency alone does not prevent an **older event from overwriting a newer state**. In that case you need aggregate versions/sequences with conditional updates, or appropriate sequential processing.

## 9. Failure table across milestones: what does the producer see, and what might business state be?

| When failure occurs | What producer/relay may see | Where broker/consumer may be | Countermeasure |
|---|---|---|---|
| API DB commits, before JMS send | API already returned order accepted | No command on broker yet | Transactional outbox |
| JMS send in transacted session, before commit | `send()` returned | Send transaction uncommitted; consumer not guaranteed delivery | Treat send as successful only after JMS commit completes |
| Broker commits, response lost | Timeout/exception, unknown outcome | Message may already be in queue | Keep `eventId`, controlled retry, consumer dedup |
| JMS commit succeeds, no consumer | Producer sees commit OK | Message waiting if routed/stored and unexpired | Monitor queue age, consumer count, SLA |
| Broker delivers message, worker not yet finished | Producer gets no automatic update | Message may be in-flight | Track processing status/metrics |
| Worker DB processing fails | Producer send still succeeded | Consumer rollback, redelivery, or DLQ | Retry/DLQ, error classification |
| Worker DB commits, JMS ACK uncommitted | Producer send succeeded | Message may be redelivered | Idempotent consumer |
| Worker ACKs early, DB fails afterward | Producer send succeeded | Broker may have removed message, work lost | Commit business work before ACK |
| Worker finishes, completion reply lost | Producer sees no reply | Business DB may already be `COMPLETED` | Query canonical status, outbox for reply events |
| Message exceeds TTL or unrouted | Producer may see no business error depending on contract | Worker never receives | Routing/expiry/DLQ, monitoring, config tests |

An **observability-safe** design never relies on a single boolean `sent=true`. Clearly defined milestones with timestamps and IDs per step should exist.

## 10. Naming statuses, logs, and metrics to prevent confusion

Do not name a metric `shipping_success` right when the producer sends. Separate them:

| Metric or log | Event counted | Does NOT represent |
|---|---|---|
| `outbox_created_total` | DB committed an outbox record | Broker received it |
| `jms_publish_committed_total` | Producer-side publish transaction succeeded | Consumer processed it |
| `jms_publish_unknown_total` | Uncertain send/commit outcome due to timeout | Broker definitely never received it |
| `queue_depth` / `oldest_message_age` | Current backlog on broker | Overall business outcome |
| `consumer_delivery_total` | Consumer received message delivery | Business commit succeeded |
| `business_committed_total` | Business DB transaction committed | Broker received ACK |
| `jms_consumer_commit_total` | Consumer JMS ACK/transaction commit | All external non-DB systems are in sync |
| `redelivery_total` | Repeated deliveries due to rollback/error/recovery | All messages are poison messages |
| `dlq_message_count` | Messages awaiting handling in DLQ | Producer send failed |

### 10.1. Correlation IDs are the backbone of investigation

Each request should carry:

- `requestId`: public ID for users to query status.
- `eventId`: immutable business ID of the command/event, preserved across retries.
- `orderId`: aggregate or resource key.
- `JMSMessageID`: ID assigned by the JMS provider to a specific sent message, useful for correlating broker logs.
- `traceId`: trace ID for logs/observability if distributed tracing is used.

Meaningful log pattern:

~~~text
2026-11-17T07:00:00Z requestId=req-42 eventId=evt-042 stage=OUTBOX_COMMITTED
2026-11-17T07:00:01Z requestId=req-42 eventId=evt-042 stage=JMS_PUBLISH_COMMITTED
2026-11-17T07:00:02Z requestId=req-42 eventId=evt-042 stage=CONSUMER_DELIVERED attempt=1
2026-11-17T07:00:03Z requestId=req-42 eventId=evt-042 stage=BUSINESS_COMMITTED
2026-11-17T07:00:03Z requestId=req-42 eventId=evt-042 stage=JMS_ACK_COMMITTED
~~~

Timestamps are illustrative. Do not log full payloads if they contain sensitive data. When tracing incidents, **the elapsed intervals between outbox commit, publish commit, business commit, and ACK commit** reveal where the bottleneck sits. If `business_committed` rises while `jms_ack` drops or redeliveries spike, investigate ACK/reconnect errors rather than assuming the business handler did not run.

### 10.2. Producer SLA differs from business SLA

Example of two independent SLOs:

- **Request intake SLO:** 99.9% of requests are accepted by the DB and stored in the outbox within X ms.
- **Shipping completion SLO:** 99% of requests reach `COMPLETED` within Y minutes from request receipt.

Low broker send latency does not prove the shipping SLO is met. If Y is breached, examine queue age, consumer capacity, downstream rate limits, retries, DLQ, payload errors, and partner status.

## 11. Testing the boundary with fault injection

The tests below use a **lab environment**; never shut down a production-serving broker. Do not merely assert `send() == success`; check state at every stage.

### Test A — Producer sends while consumer is not running

1. Stop all consumers of the lab queue.
2. Send a durable message in a transacted JMS session and commit.
3. Verify the queue holds the waiting message while `business_state` is unchanged.
4. Start the consumer, wait for DB commit, and verify status transitions to `COMPLETED`/expected value.
5. Reconcile ACK commit and queue depth.

**Result:** producer success occurs before business completion.

### Test B — Relay crashes after JMS commit

1. Create outbox `evt-201`.
2. Let the relay publish and commit JMS, then simulate a crash **before updating `published_at`**.
3. Restart the relay; it resends the same `evt-201`.
4. Verify the consumer may receive duplicates while the DB applies the business effect **once**.

**Result:** an outbox requires an idempotent consumer; `publish_committed_total` can exceed the count of unique business events.

### Test C — Consumer crashes between DB commit and JMS ACK

1. Send `evt-202`.
2. Let the consumer write `processed_events`, update the DB, and commit.
3. Kill the process before JMS `context.commit()`.
4. Restart the consumer and observe redelivery.
5. Verify the handler skips repeating side effects and still ACKs the message.

**Result:** business commit does not mean broker ACK; duplicate delivery must be handled intentionally.

### Test D — Poison message moves to DLQ

1. Send a message with a permanent schema error.
2. Consumer validates and rolls back.
3. Let the broker retry according to delay/attempt limits.
4. Inspect the DLQ and failure reason, preserving payload/ID for investigation.
5. Re-drive only after a data-repair procedure and idempotency checks are in place.

**Result:** the producer can send successfully while business processing **never completes** without proper intervention.

### Test E — No matching queue/binding

1. In an isolated lab broker, mismatch the address/queue name or disable auto-create per policy.
2. Attempt sending to an address with no matching routing.
3. Observe the **client/provider exception/response** and actual broker message state.
4. Re-enable a valid binding and retry.

**Result:** verify broker routing and no-route policies, not just producer logs. Handling of unroutable messages differs between Artemis/Classic and depends on configuration.

## 12. Questions to answer when reviewing a producer

1. **Which milestone does `send()` success mean?** Non-transacted send completion, transacted JMS commit, broker durable acknowledgment, or just client-side internal buffering? Name the exact API and configuration.
2. **Which queue did the message reach?** Do address, routing type, destination, selectors/expiry, and no-route policies align?
3. **Does the producer have DB data to commit?** If so, is there an outbox or sufficiently reliable transaction coordination?
4. **If a timeout occurs after send/commit, how are retries handled?** Are a stable `eventId` and consumer deduplication in place?
5. **Who owns `COMPLETED` status?** Is there a real business DB record, status endpoint, or completion event, or just a producer log?
6. **When does the consumer ACK?** Is there any risk of ACKing before DB commit or causing duplicate side effects on redelivery?
7. **What if consumers are offline for 30 minutes?** Have TTL, persistence, queue capacity, backlog SLA, retry policies, and DLQ been verified?
8. **Are permanently failed jobs visible?** Through DLQ/alerts/status rather than leaving requests silently stuck in `PENDING`.
9. **Are Classic and Artemis distinguished?** Do redelivery policy names, client sync/async semantics, XML config, JMS namespace, and protocol match the actual broker?
10. **Have critical crash points been tested?** Before send, after broker commit, after business DB commit, and before ACK.

## 13. Conclusions within producer scope

**A successful producer send confirms only a sending-side step per the specific JMS provider/broker contract.** If sending inside a JMS transaction, **producer commit** must also be checked; if sending persistent messages, durability configuration must be understood; if encountering timeouts, uncertain outcomes must be accepted.

**Completed consumer business processing is a separate milestone**, which must be confirmed via DB/business state and reported back through an application-level mechanism—not inferred from `send()`, `JMSMessageID`, queue depth, or ACK alone. A reliable design combines **a producer transactional outbox, stable `eventId`, an idempotent consumer, business commit before JMS ACK, controlled redelivery/DLQ, and queryable status**.
