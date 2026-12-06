# MessageProducer, MessageConsumer, and Destination in JMS

> **Chapter:** JMS Programming  
> **Scope:** How a Java application uses the three core JMS objects to send and receive messages with Apache ActiveMQ Classic or Artemis. Focuses on the API, when to create and close resources, the meaning of queue/topic, send/receive options, and how to verify them. Main examples use ActiveMQ Classic 5.x with `javax.jms`; the comparison section uses Artemis and `jakarta.jms`.

## 1. Big picture: three roles, one communication path

Suppose the order service wants to send an invoice-processing request asynchronously instead of calling the invoice service directly over HTTP. It sends a message to the queue `orders.invoice.work`, and workers pull tasks from that queue.

In JMS, the three objects have distinct roles:

| Object | Role | Example |
|---|---|---|
| `Destination` | Represents the **logical destination** to which messages are sent or from which a consumer subscribes | `Queue orders.invoice.work`, `Topic orders.events` |
| `MessageProducer` | Created from a `Session` to **send** messages to a destination | Sends a `TextMessage` containing `orderId=O-1001` |
| `MessageConsumer` | Created from a `Session` to **receive** messages from a destination | Worker receives, processes, and acknowledges the message |

Producers and consumers **do not call each other directly**. The broker receives and routes messages based on the destination; when consumers are offline or multiple consumers exist, the broker and subscription/queue configuration decide how messages are retained and distributed.

~~~mermaid
flowchart LR
    S["Order Service"] --> P["MessageProducer"]
    P --> D["Destination: queue orders.invoice.work"]
    D --> B["ActiveMQ broker"]
    B --> C1["MessageConsumer A"]
    B --> C2["MessageConsumer B"]
    C1 --> I["Invoice Service"]
    C2 --> I
~~~

With a **queue**, A and B compete for work: one successful delivery goes to one consumer, rather than automatically broadcasting a copy to both. With a **topic**, each matching subscription can receive a copy of the same message.

**Learning outcome:** you need to know how to create the three objects properly, write producers/consumers that close resources safely, and explain scenarios such as "sent successfully yet nobody receives," "consumer receives a message again," "topic misses events while offline," and "selector does not match."

## 2. Where do the three objects sit in the JMS lifecycle?

These objects are not instantiated directly with `new MessageProducer(...)` or `new MessageConsumer(...)`. In the traditional JMS API, the ownership hierarchy is usually:

~~~mermaid
flowchart TD
    CF["ConnectionFactory"] --> CO["Connection"]
    CO --> SE["Session"]
    SE --> DE["Destination: Queue / Topic / Temporary..."]
    SE --> PR["MessageProducer"]
    SE --> CU["MessageConsumer"]
    PR -->|send| DE
    DE -->|receive| CU
~~~

A common sequence:

1. Create a `ConnectionFactory` matching the broker and protocol.
2. Create a `Connection` to the broker from the factory.
3. Create a `Session` from the connection with the desired transaction/acknowledgment mode.
4. Obtain a `Destination` object with a predefined name from the session.
5. Create a `MessageProducer` or `MessageConsumer` bound to that destination.
6. The producer sends; the consumer starts receiving after `connection.start()`.
7. Acknowledge/commit per the JMS contract, then close consumer, producer, session, and connection.

Example of creating these objects in ActiveMQ Classic:

~~~java
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");

Connection connection = factory.createConnection("app", "lab-secret");
Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);

Queue orders = session.createQueue("orders.invoice.work");
MessageProducer producer = session.createProducer(orders);
MessageConsumer consumer = session.createConsumer(orders);
~~~

This is an illustrative snippet, omitting `try/finally` and `connection.start()`. Full examples later clarify how resources are cleaned up.

**Distinguish client-side object creation from broker resource provisioning:** calling `session.createQueue("orders.invoice.work")` creates a **JMS Queue object to reference the name**. Whether the broker auto-creates a physical queue or rejects a nonexistent destination depends on the provider and configuration. Never assume calling `createQueue()` has already provisioned a durable queue on the server.

### 2.1. What does `Session` do?

`Session` is the context for sending/receiving messages, defines how acknowledgment and transactions behave, and creates producers, consumers, and messages. In JMS 1.1, **a session is a sequential context and must not be used concurrently from arbitrary threads**. Multi-worker applications typically allocate a dedicated session per worker or delegate concurrency management to a listener container/framework.

Commonly seen modes:

| Creating session | Meaning |
|---|---|
| `createSession(false, Session.AUTO_ACKNOWLEDGE)` | Non-transacted session; provider handles ACK per AUTO rules |
| `createSession(false, Session.CLIENT_ACKNOWLEDGE)` | Application explicitly calls `Message.acknowledge()` |
| `createSession(true, Session.SESSION_TRANSACTED)` | Send/receive belong to a local JMS transaction; use `commit()` or `rollback()` |

In a transacted session, the ACK mode argument does not govern actual acknowledgment; the transaction is the completion boundary. `SESSION_TRANSACTED` **does not automatically fold a database SQL transaction** into the same transaction as JMS.

## 3. `Destination`: destination name, destination type, and scope

### 3.1. `Queue` and `Topic`

`Destination` is the base interface; the two commonly used subinterfaces are `Queue` and `Topic`:

~~~java
Queue workQueue = session.createQueue("orders.invoice.work");
Topic orderEvents = session.createTopic("orders.events");
~~~

Names like `orders.invoice.work` or `orders.events` are **logical names** of the destination per the provider. When two programs want to communicate, they must agree on both the **type** and **name** of the destination.

| Criterion | JMS Queue | JMS Topic |
|---|---|---|
| Receiving model | Consumers on the same queue compete to process | Multiple subscriptions can each receive their own copy |
| Two workers reading together | One message is completed by one consumer on the queue | If each worker has its own subscription, each subscription receives matching messages |
| Consumer not yet active | Valid messages can wait in the queue | An absent non-durable subscriber typically has no backlog |
| Wanting to receive after being offline | Use a queue with suitable persistence/TTL | Register a durable subscription before publishing, or a declared queue subscription structure |
| Use case | Jobs, tasks needing one worker group to process | Events broadcast to Billing, Email, Analytics |

Two destinations sharing the same name string but having different types **are not interchangeable**. `Queue orders.events` and `Topic orders.events` have different semantics. In Artemis, how queues/topics map onto the address/queue/routing-type model must also be configured properly.

### 3.2. Destination is not the message content

Destination answers **"where to send/read?"**; the message answers **"what data is carried?"**. With JMS, a producer can create:

~~~java
TextMessage message = session.createTextMessage("orderId=O-1001");
message.setStringProperty("eventType", "InvoiceRequested");
message.setStringProperty("eventId", "E-1001");
~~~

The destination can be `orders.invoice.work` while `eventType` is a **message property**. Do not use `setStringProperty` as a substitute for choosing the right queue/topic, and do not assume the queue name automatically dictates the body format. Using JSON, Avro, Protobuf, or plain text is a separate payload contract between the two services.

### 3.3. `TemporaryQueue`, `TemporaryTopic`, and `JMSReplyTo`

JMS also provides temporary destinations, commonly used for the request/reply pattern:

~~~java
TemporaryQueue replyQueue = session.createTemporaryQueue();
Queue requestQueue = session.createQueue("pricing.requests");

TextMessage request = session.createTextMessage("sku=BK-01");
request.setJMSReplyTo(replyQueue);
request.setJMSCorrelationID("req-1001");
~~~

The producer sends the request to `pricing.requests`, and the processing worker reads `request.getJMSReplyTo()` as the target for the reply. Typically, only the client that created the temporary queue has permission to consume from it; other clients can send replies if the broker/protocol/ACL permits. Temporary destinations have a lifecycle tied to the connection that created them, so do not use them for long-term backlog storage. In request/reply, timeouts and correlation IDs are needed to match responses to the right requests.

### 3.4. Client objects and provisioning

Two operational models are common:

- **Pre-provisioned:** admins or deployment scripts create queues/topics/addresses with routing, permissions, and policies; applications only reference them by name.
- **Auto-create:** the provider/broker is allowed to create resources automatically when a client sends/receives; convenient for labs but easy to spawn stray queues from typos.

For example, a consumer uses `session.createQueue("orders.invoice.wrok")` (typo `work` as `wrok`). If the broker auto-creates queues, the application can wait forever on the wrong queue. In Artemis, check `auto-create-queues`, `auto-create-addresses`, and JMS mappings; in Classic, check the destination-creation/authorization behavior of the deployed version.

## 4. `MessageProducer`: sending messages with an explicit contract

### 4.1. Bound producer vs. unbound producer

There are two usage styles in JMS 1.1:

~~~java
// Producer bound to one destination; suitable for a fixed flow.
Queue work = session.createQueue("orders.invoice.work");
MessageProducer bound = session.createProducer(work);
bound.send(session.createTextMessage("orderId=O-1001"));

// Unbound producer; each send must supply a Destination.
MessageProducer unbound = session.createProducer(null);
unbound.send(
        session.createQueue("orders.audit"),
        session.createTextMessage("orderId=O-1001; state=CREATED"));
~~~

Using `createProducer(destination)` keeps code simpler and reduces the risk of sending to the wrong stream when a producer serves only one destination. Use `createProducer(null)` when you need to send to multiple destinations through one producer and the provider/API supports it.

In this example, **both producers must be closed** after use. Creating a producer does not spawn a separate background thread that sends messages automatically; sending happens when `send(...)` is called.

### 4.2. Messages created in the same session

Available message types include `TextMessage`, `BytesMessage`, `MapMessage`, `ObjectMessage`, and `StreamMessage`. In cross-language integration, text/bytes with a clear schema are generally much more interoperable than an `ObjectMessage` carrying Java serialization.

~~~java
TextMessage order = session.createTextMessage(
        "{\"eventId\":\"E-1001\",\"orderId\":\"O-1001\"}");
order.setStringProperty("eventType", "InvoiceRequested");
order.setStringProperty("schemaVersion", "1");
order.setJMSCorrelationID("trace-2026-1001");

producer.send(order);
~~~

A producer can set application properties/headers before sending. The provider typically populates headers such as `JMSMessageID`, `JMSTimestamp`, `JMSExpiration`, and `JMSDestination` per send semantics. Do not rely solely on parsing the body string to determine event type when the system already has an explicit property/schema.

### 4.3. Delivery mode, priority, and TTL

JMS provides commonly used send options:

~~~java
producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.setPriority(4);
producer.setTimeToLive(5 * 60_000L); // 5 minutes, in milliseconds
producer.send(order);
~~~

| Option | Meaning | What must **not** be inferred |
|---|---|---|
| `PERSISTENT` | Requests the broker to use appropriate persistent storage semantics | Does not mean the consumer has already written to its database |
| `NON_PERSISTENT` | Accepts weaker persistence guarantees upon broker failure | Does not guarantee message loss on every clean restart |
| Priority `0..9` | JMS priority level; `4` is a common default | Does not guarantee global ordering with multiple consumers and retries |
| TTL > 0 | Message expires after the configured duration | Not a delay before the message becomes deliverable |
| TTL = 0 | Producer imposes no expiration | Does not mean the broker must keep the message forever regardless of policy/admin |

Per-message send overloads are also available on a bound producer:

~~~java
producer.send(order, DeliveryMode.PERSISTENT, 7, 30_000L);
~~~

Choose values based on business needs. For example, `InvoiceRequested` needs persistence and a TTL long enough to ride out outages; real-time dashboard display events can have a shorter TTL.

**A successful producer send does not mean the consumer succeeded in processing.** It only indicates the send operation completed according to the producer/provider contract and current transaction state. With a transacted session, `session.commit()` is required before considering the send transaction complete.

### 4.4. Failure between send and commit

If the application receives no response due to a connection drop right during send, the producer **cannot know for sure** whether the broker received the message. Retrying the send can produce duplicates. Therefore, business messages should carry a stable `eventId` so consumers can apply idempotency instead of relying solely on the provider-generated `JMSMessageID` assigned per send attempt.

## 5. `MessageConsumer`: receiving, filtering, and acknowledging messages

### 5.1. Synchronous receiving

Create a consumer from a destination:

~~~java
Queue work = session.createQueue("orders.invoice.work");
MessageConsumer consumer = session.createConsumer(work);

connection.start();              // Start delivery to the consumer.
Message message = consumer.receive(10_000L); // Wait up to 10 seconds.
if (message == null) {
    System.out.println("No matching message within 10 seconds");
}
~~~

Three ways to receive in the traditional JMS API:

| Call | Behavior | When to use |
|---|---|---|
| `receive()` | Waits until a message arrives, closed/interrupted, or an error occurs | Dedicated consumer with explicitly managed lifecycle |
| `receive(timeout)` | Waits up to the timeout; returns `null` if time expires | Bounded polling for tests or clean shutdown |
| `receiveNoWait()` | Non-blocking check | Need an immediate single poll |

With `receive(timeout)`, `null` **does not prove the queue is permanently empty**. There might be no message matching the selector, the consumer might not be started, the broker might not have delivered yet, or messages might currently be in-flight with another consumer.

**In JMS 1.1, call `connection.start()` so the consumer starts receiving.** A send-only producer usually does not need `start()`, but a consumer does. This is a classic mistake when running two separate Java programs.

### 5.2. Message selector

A consumer can filter messages by properties/headers using JMS selector expression syntax (similar to a SQL-92 subset):

~~~java
MessageConsumer invoiceConsumer = session.createConsumer(
        session.createQueue("orders.work"),
        "eventType = 'InvoiceRequested' AND region = 'VN'");
~~~

The producer must set the corresponding properties:

~~~java
TextMessage message = session.createTextMessage("orderId=O-1001");
message.setStringProperty("eventType", "InvoiceRequested");
message.setStringProperty("region", "VN");
producer.send(message);
~~~

Notes:

- Selectors evaluate **properties/headers**, and do not automatically parse a JSON body.
- Data types matter: numeric and string properties cannot be compared casually as identical strings.
- Two processing branches on the **same queue** are not like two independent topic subscriptions; a message belongs to that queue only once, and dispatch depends on which consumer has a matching selector.
- A selector does not make the broker rename destinations or move messages to another queue.
- If a selector does not match, `receive()` can keep waiting even while the queue holds messages meant for other consumers.

### 5.3. Asynchronous receiving via `MessageListener`

Besides polling, traditional JMS offers a callback:

~~~java
MessageConsumer consumer = session.createConsumer(
        session.createQueue("orders.invoice.work"));

consumer.setMessageListener(message -> {
    try {
        if (!(message instanceof TextMessage)) {
            throw new IllegalArgumentException("Unexpected type");
        }
        String payload = ((TextMessage) message).getText();
        processInvoice(payload);
    } catch (JMSException e) {
        throw new RuntimeException(e);
    }
});

connection.start();
~~~

Here `processInvoice` is an application-defined business method; the snippet assumes `Connection` and `Session` already exist. You must **keep the connection/session/consumer open** while callbacks are expected. If the setup method immediately closes the session after registering the listener, the listener stops functioning.

For production, manage listeners with a container or framework that provides explicit configuration for concurrency, transactions, exceptions, redelivery, and shutdown. **Do not assume throwing a RuntimeException from `onMessage` guarantees every provider always retries identically.** To control ACK boundaries, pick the right transaction mode and test against your actual broker/client.

### 5.4. ACK does not mean exactly-once processing

Three common choices:

- `AUTO_ACKNOWLEDGE`: auto-acknowledged per JMS rules. Easy for simple examples.
- `CLIENT_ACKNOWLEDGE`: app calls `message.acknowledge()` after processing. Under JMS, ACK **covers all messages consumed in the same session since the previous acknowledgment**; do not interpret it as per-message independent ACK in a session receiving concurrently.
- **Transacted session**: `session.commit()` acknowledges receives (and sends in the transaction), while `rollback()` allows uncompleted messages to be redelivered.

If a consumer writes an invoice to the database and crashes before ACK, the message may be redelivered and create a duplicate invoice unless the code is idempotent. A unique constraint on `eventId` or `orderId` in the database is far more practical than expecting a message to arrive strictly once.

## 6. Complete example with ActiveMQ Classic 5.x and JMS 1.1

For API consistency, the two programs below use:

- ActiveMQ Classic 5.x and Maven artifact `org.apache.activemq:activemq-client` providing a compatible `javax.jms` API.
- A lab broker running at `tcp://localhost:61616` permitting account `app` to send/receive. Do not use the sample password `lab-secret` in production source.
- Java 8+ for straightforward code.
- Two separate class files `ClassicOrderProducer.java` and `ClassicOrderConsumer.java`.

Do not mix `javax.jms` from the Classic 5.x example with `jakarta.jms` from the Artemis section in the same source file. Other Classic/client versions may use different dependencies or namespaces; verify the exact broker/client pair.

### 6.1. Producer sending messages to a Queue or Topic

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Destination;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicOrderProducer {
    public static void main(String[] args) throws JMSException {
        boolean topicMode = args.length > 0 && "topic".equals(args[0]);
        String destinationName = topicMode
                ? "orders.events"
                : "orders.invoice.work";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Destination destination = topicMode
                        ? session.createTopic(destinationName)
                        : session.createQueue(destinationName);

                MessageProducer producer = session.createProducer(destination);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    producer.setPriority(4);
                    producer.setTimeToLive(5 * 60_000L);

                    TextMessage message = session.createTextMessage(
                            "{\"eventId\":\"E-1001\",\"orderId\":\"O-1001\"}");
                    message.setStringProperty("eventType", "InvoiceRequested");
                    message.setStringProperty("eventId", "E-1001");

                    producer.send(message);
                    System.out.println("Sent to "
                            + (topicMode ? "Topic " : "Queue ")
                            + destinationName);
                    System.out.println("JMSMessageID="
                            + message.getJMSMessageID());
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
~~~

**Points to verify:** the producer creates the right destination type; `TextMessage` is created from the session; send properties are set before `send`; the program does not call `connection.start()` because it does not receive messages. `try/finally` is used because `javax.jms.Connection`/`Session` in JMS 1.1 do not extend `AutoCloseable`.

Run the program in default mode to send to a **Queue**; pass the `topic` argument to send to a **Topic**. Each run sends a message with the same `eventId=E-1001` for easy observation, whereas in a real application every new event needs a fresh event ID, and retrying an old event must keep the same ID.

### 6.2. Synchronous consumer with selector and post-processing ACK

~~~java
import javax.jms.Connection;
import javax.jms.Destination;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicOrderConsumer {

    public static void main(String[] args) throws Exception {
        boolean topicMode = args.length > 0 && "topic".equals(args[0]);
        String destinationName = topicMode
                ? "orders.events"
                : "orders.invoice.work";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            Session session = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);
            try {
                Destination destination = topicMode
                        ? session.createTopic(destinationName)
                        : session.createQueue(destinationName);

                MessageConsumer consumer = session.createConsumer(
                        destination, "eventType = 'InvoiceRequested'");
                try {
                    connection.start(); // Consumer now starts receiving deliveries.
                    Message message = consumer.receive(10_000L);

                    if (message == null) {
                        System.out.println("No matching message in 10 seconds");
                        return;
                    }

                    if (!(message instanceof TextMessage)) {
                        session.recover();
                        throw new IllegalStateException(
                                "Expected TextMessage, got "
                                + message.getClass().getName());
                    }

                    try {
                        String payload = ((TextMessage) message).getText();
                        String eventId =
                                message.getStringProperty("eventId");

                        persistInvoiceOnce(eventId, payload);
                        message.acknowledge(); // Only after business processing succeeds
                        System.out.println("ACK " + eventId);
                    } catch (Exception error) {
                        // Not ACKed yet; request delivery recovery in session.
                        session.recover();
                        throw error;
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void persistInvoiceOnce(
            String eventId, String payload) {
        // Illustration: production writes to database with unique key eventId.
        System.out.println("Processing " + eventId + ": " + payload);
    }
}
~~~

In the code above, `persistInvoiceOnce` only prints to the console; the method name states the **contract to implement**, not an actual deduplication mechanism. Production must persist processing state with a unique constraint/transaction in a database or equivalent.

Technical highlights:

1. `MessageConsumer` is created from the same `Session` as `Destination`.
2. `connection.start()` happens **before `receive()`**.
3. The selector accepts only messages with `eventType = 'InvoiceRequested'`.
4. If processing succeeds, the consumer calls `acknowledge()`; if it fails, `session.recover()` asks the non-transacted session to redeliver un-ACKed messages per JMS rules.
5. The program receives **one message and exits**, suitable for a demo; a production worker needs a continuous receive loop/framework-managed lifecycle.
6. Receiving a single message on this session makes the session-scoped ACK easy to observe; with multiple messages or multiple consumers sharing a session, the ACK scope is broader.

Do not put an infinite retry loop directly inside the handler. Redelivery limits, delays, DLQ, and replay procedures must be designed on the broker/client with error observability and deduplication keys.

### 6.3. Run order to avoid confusing Queue and Topic

**Testing Queue:**

1. Run `ClassicOrderProducer` first to send to `orders.invoice.work`.
2. Run `ClassicOrderConsumer` afterward.
3. If the broker allows the queue to exist and the PERSISTENT message is still valid, the consumer receives and ACKs the message.
4. Run two more consumer instances reading the same queue, then send multiple events with different IDs to observe work sharing.

**Testing Topic:**

1. Run `ClassicOrderConsumer topic` **first**, while it waits in `receive(10_000)`.
2. Run `ClassicOrderProducer topic` during that window.
3. Repeat with two topic consumers online simultaneously to observe that each matching non-durable subscription can receive a copy.
4. Try sending **before starting** a topic consumer: a non-durable consumer created after publish does not automatically receive past history.

If a subscriber must still receive topic events while offline, you need a **durable subscription**, with a stable identity created **before** the producer publishes messages that need to be retained. That differs from merely setting `DeliveryMode.PERSISTENT` on the producer.

## 7. Durable topic consumer and the difference between consumer and subscription

A `MessageConsumer` on a topic normally represents an active non-durable subscription. In JMS 1.1, a durable subscription is created through a dedicated API:

~~~java
Connection connection = factory.createConnection("app", "lab-secret");
try {
    connection.setClientID("billing-service");

    Session session = connection.createSession(
            false, Session.CLIENT_ACKNOWLEDGE);
    try {
        Topic topic = session.createTopic("orders.events");
        MessageConsumer consumer =
                session.createDurableSubscriber(topic, "billing-events");
        try {
            connection.start();
            Message message = consumer.receive(10_000L);
            if (message != null) {
                process(message);
                message.acknowledge();
            }
        } finally {
            consumer.close();
        }
    } finally {
        session.close();
    }
} finally {
    connection.close();
}
~~~

This snippet illustrates code inside an environment that has `factory` and `process(Message)`; those symbols must be defined in an actual program. Conditions to remember:

- `clientID` and subscription name identify the durable subscription in the traditional JMS model. **They must stay stable** across connections.
- Closing `consumer` and `connection` **does not cancel** the durable subscription. The broker can continue retaining matching messages while offline.
- `session.unsubscribe("billing-events")` is an intentional action to remove the subscription, executed when the subscription is inactive and per JMS/provider rules. It can discard any unconsumed backlog.
- A single traditional durable subscription **is not** an arbitrary option for multiple concurrent connections with the same `clientID`. To load-balance within one subscriber group, choose shared subscriptions (where supported by API/provider) or a dedicated queue group.
- TTL, selectors, message persistence, and resource policies still affect a durable subscription's backlog.

The earlier main code used a queue to avoid managing subscription identities. This example simply clarifies that **a MessageConsumer is an active reading session; a durable subscription is a receiving entitlement that persists across closures of that reading session**.

## 8. Comparing JMS 1.1 and the modern API when using Artemis

In the Classic 5.x code above, interfaces live in `javax.jms`:

~~~text
ConnectionFactory -> Connection -> Session
Session.createProducer(...) -> MessageProducer
Session.createConsumer(...) -> MessageConsumer
~~~

In applications using Jakarta Messaging (such as Jakarta JMS on Artemis), there is also the simplified `JMSContext` API:

~~~text
ConnectionFactory.createContext(...) -> JMSContext
JMSContext.createProducer()         -> JMSProducer
JMSContext.createConsumer(...)      -> JMSConsumer
~~~

**`JMSProducer` and `JMSConsumer` are not simply renamed versions of `MessageProducer` and `MessageConsumer`.** They are the convenience API layer of JMS 2.0/Jakarta Messaging; do not take `MessageProducer.send(Message)` calls verbatim and swap in the new type without checking overloads.

Artemis example using `org.apache.activemq:artemis-jakarta-client` and `jakarta.jms`, with queue `orders.invoice.work` already declared or permitted by the broker to auto-create:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisJmsContextExample {
    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(
                        "tcp://localhost:61616", "app", "lab-secret");

        try (JMSContext sender =
                     factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue queue = sender.createQueue("orders.invoice.work");

            JMSProducer producer = sender.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(5 * 60_000L)
                    .setProperty("eventType", "InvoiceRequested")
                    .setProperty("eventId", "E-2001");

            producer.send(queue, "orderId=O-2001");
        }

        try (JMSContext receiver =
                     factory.createContext(JMSContext.CLIENT_ACKNOWLEDGE)) {
            Queue queue = receiver.createQueue("orders.invoice.work");
            JMSConsumer consumer = receiver.createConsumer(
                    queue, "eventType = 'InvoiceRequested'");

            Message message = consumer.receive(10_000L);
            if (message instanceof TextMessage) {
                String payload = ((TextMessage) message).getText();
                System.out.println("Received " + payload);
                message.acknowledge();
            }
        }
    }
}
~~~

`JMSContext` implements `AutoCloseable`, allowing `try-with-resources`. Notes:

- `JMSContext` by default supports auto-start when creating a consumer per the API; the example uses that standard behavior, differing from explicit `Connection.start()` in JMS 1.1.
- In this single-program example, sender and receiver are two separate contexts to clearly show the send/receive phases; real systems have two independent services/processes.
- Choose namespaces and artifacts matching the broker/framework: `javax.jms.*` and `jakarta.jms.*` are different API types.
- Artemis uses **address/routing type/queue** at its core; a JMS queue typically maps via an anycast queue, and a JMS topic via multicast/subscriptions. Do not assume a client-specified name creates the right routing if the broker is not configured for it.
- Never hard-code credentials in production. Retrieve secrets via a secure environment mechanism.

## 9. Common errors when pairing Producer, Consumer, and Destination

| Symptom | Common cause | How to verify or fix |
|---|---|---|
| Producer sends successfully yet consumer receives nothing | Wrong queue/topic name, consumer reading wrong broker/port | Log full `Destination` type and name, inspect console/management |
| Queue has messages yet `receive()` waits forever | Missing `connection.start()`, mismatched selector, or message is in-flight | Start connection, temporarily remove selector in lab, check consumers/in-flight |
| Topic consumer created after publish misses old messages | Non-durable subscription did not exist at publish time | Start subscriber beforehand, or use a durable subscription for that purpose |
| Two instances both receive every message | Each instance opens a separate topic subscription instead of sharing a queue | Use a queue for competing consumers, or an appropriate shared subscription |
| Worker processes one order twice | Crash after DB commit before ACK; rollback/reconnect | Use eventId idempotency and check delivery count |
| ACK affects more messages than intended | Multiple receives on one `CLIENT_ACKNOWLEDGE` session | Use one session per worker/processing unit and understand ACK scope |
| Error running Classic example on Artemis client | Mixing `javax.jms` and `jakarta.jms` or wrong provider | Select API/dependency matching broker and version |
| App sends successfully yet broker lacks expected queue | Client `Queue` object does not equal provisioning | Check auto-create, ACLs, and physical address/queue |
| Asynchronous consumer stops right after startup | Connection/session/consumer closed when method returns | Keep lifecycle managed by service/container |
| Messages vanish from backlog | Already ACKed, TTL expired, delete/expiry/DLQ policy, or wrong subscription | Read metrics and message details for the exact queue/subscription |
| Producer times out when backlog grows | Flow control, broker resource exhaustion, or connection loss | Measure producer latency, queue lag, disk/memory, and related policies |

Do not try to "fix" every case by increasing the `receive()` timeout. First confirm whether the client is reading the **right destination** and has an **appropriate subscription**, then investigate transport, acknowledgment, and broker health.

## 10. Practice exercises with answers

### Exercise A — Queue and Topic sharing the same name

A producer program calls:

~~~java
Destination d = session.createTopic("orders.events");
MessageProducer producer = session.createProducer(d);
producer.send(session.createTextMessage("O-1001"));
~~~

Another consumer uses:

~~~java
Destination d = session.createQueue("orders.events");
MessageConsumer consumer = session.createConsumer(d);
~~~

**Question:** Since both programs use the same string `orders.events`, is the consumer guaranteed to receive the message?

**Answer:** **No.** The producer sends to a JMS **Topic**, whereas the consumer reads from a JMS **Queue**. The broker and provider may create/map two different resource types. Fix by agreeing on both the destination type and name, then verifying broker routing.

### Exercise B — Choosing the right way to create a producer

An application sends the same `TextMessage` to two destinations:

~~~text
orders.invoice.work
orders.audit
~~~

There are two options:

~~~java
MessageProducer p1 =
        session.createProducer(session.createQueue("orders.invoice.work"));

MessageProducer p2 = session.createProducer(null);
~~~

**Question:** Which option requires providing a destination on every send call?

**Answer:** `p2`. It is an unbound producer, so it uses `p2.send(destination, message)`. `p1` is bound to queue `orders.invoice.work` and normally uses `p1.send(message)`. Both must be closed after use.

### Exercise C — Why does `receive(3000)` return `null`?

A consumer created on `orders.invoice.work` has the selector:

~~~java
"eventType = 'InvoiceRequested'"
~~~

The producer sends a message with:

~~~java
message.setStringProperty("eventType", "InvoiceCompleted");
~~~

**Answer:** The message does not match the selector, so the consumer waits until the timeout and receives `null`. Check the property on the message and the selector expression. A timeout does not prove the queue is empty; other messages may simply match a different consumer.

### Exercise D — Topic startup order

A non-durable topic consumer is initialized at 10:05, while the producer published an event at 10:00. The message was sent as `PERSISTENT` with a one-hour TTL.

**Question:** Will the new consumer automatically receive the 10:00 event?

**Answer:** **No.** The non-durable subscription did not exist at publish time; `PERSISTENT` does not turn a later subscriber into a historical archive. You must create a durable subscription before publish time if you want messages retained while offline (still subject to TTL/policies).

### Exercise E — ACK after database write

A consumer reads `InvoiceRequested(E-1001)`:

~~~text
Receive E-1001
-> INSERT invoice into database (COMMIT succeeded)
-> application crashes before message.acknowledge()
~~~

**Question:** On restart, can the broker redeliver E-1001? How do you avoid creating two invoices?

**Answer:** **Yes, it can be redelivered** because the message was not acknowledged. Use `eventId=E-1001` as a unique key in the database or an inbox processing-status table; upon redelivery, the consumer must detect it was already processed and safely ACK. Do not expect idempotency from `MessageConsumer` alone.

### Exercise F — Fixing a consumer that never receives

Given:

~~~java
Connection c = factory.createConnection();
Session s = c.createSession(false, Session.AUTO_ACKNOWLEDGE);
MessageConsumer mc =
        s.createConsumer(s.createQueue("orders.invoice.work"));
Message m = mc.receive();
~~~

**Prominent bug:** `c.start()` was not called before `receive()`. You need to add `c.start()`, manage timeouts/shutdown, and close resources in `finally`. Also check credentials, permissions, broker address, and whether messages exist.

## 11. Checklist before using a JMS client in an application

- **Destination:** Have producer and consumer agreed on `Queue` vs. `Topic`, the exact name, and broker endpoint?
- **Provisioning:** Are broker resources pre-created or is auto-create controlled?
- **Sending:** Are delivery mode, TTL, priority configured per requirements, with a stable event ID?
- **Receiving:** Has the connection started/consumer been set up, with selectors matching properties and message types?
- **Concurrency:** Does each parallel worker have its own session/context without invalid session sharing?
- **ACK:** Does ACK/commit occur after appropriate business processing, and is session scope understood?
- **Retry:** Does the consumer have rollback/recover strategies, DLQ, delays, and poison-message handling?
- **Idempotency:** Is there a unique key/inbox to handle duplicates during crashes or failover?
- **Lifecycle:** Are producer, consumer, session, and connection closed at the right time without dropping active callback connections?
- **Observability:** Are message ID/event ID, destination name, send/receive timestamps, selector, and redelivery count logged?
- **Compatibility:** Are client version, broker, JMS namespace `javax`/`jakarta`, and protocol aligned?
- **Security:** Is the connection authenticated, send/consume permissions scoped properly, and secrets kept out of source code?

## 12. Key takeaways

`Destination` specifies **the destination's name and type**; `MessageProducer` **creates and sends messages** to that destination; `MessageConsumer` **subscribes to and receives messages** from that destination. Both producer and consumer are created within a `Session`, and are governed by connection lifecycle, selectors, acknowledgment, and transactions.

In ActiveMQ Classic 5.x, this trio is commonly used via `javax.jms` with `Connection → Session → MessageProducer/MessageConsumer`. Artemis supports the corresponding JMS contract and offers the modern `JMSContext/JMSProducer/JMSConsumer` API via `jakarta.jms`, though mapping onto addresses/queues and provisioning must still be verified.

A correct JMS client must answer three practical questions: **which exact destination is it sent to, which consumer is allowed to receive it, and when is the broker considered to have completed its delivery responsibility?** Clear answers to those three questions form the foundation of reliable Java producers and consumers.
