# Sending to a Fixed Destination vs. a Runtime-Determined Destination

> **Chapter:** Producer  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Java/JMS with ActiveMQ Classic and ActiveMQ Artemis.  
> **Focus:** How a producer selects the target destination for a message, when `Destination` binding occurs, differences between the classic JMS API and JMS 2.0/Jakarta Messaging, along with hands-on practice sending to an Artemis queue/topic.

## 1. The problem: should one producer always send to one destination, or choose per event?

Suppose an order service emits three types of tasks:

- `orders`: puts an order processing request into queue `lab.producer.orders`.
- `email`: puts an email sending request into queue `lab.producer.email`.
- `events`: publishes `OrderCreated` to topic `lab.producer.events` so subscriptions receive it independently.

There are two different design needs:

1. A dedicated component sends **all** messages to the same queue; for example, `OrderCommandPublisher` always sends to `lab.producer.orders`.
2. A component receives a business classification result and selects the **destination for each message at send time**; for example, `RoutingPublisher` sends an order to the processing queue, a task to the email queue, and an event to a topic.

The decision point lies in **whether the created `MessageProducer` is bound to a destination or not**. Passing a destination name as a string at runtime does not automatically make it an existing destination on the broker. JMS needs to create/obtain the appropriate `Queue` or `Topic` object, and the broker still needs proper routing and access permissions.

### Learning outcomes

After this lesson, you can:

1. Use `Session.createProducer(destination)` to send to a fixed destination with `producer.send(message)`.
2. Use `Session.createProducer(null)` to create an **unidentified/anonymous producer**, then choose the destination on each `producer.send(destination, message)` call.
3. Understand why `JMSContext.createProducer()` returns a `JMSProducer` with a `send(destination, ...)` API and has no "bind destination" step when creating the producer.
4. Choose between a queue and a topic appropriately for the business semantics when the destination is determined at runtime; verify the corresponding routing type on Artemis.
5. Use allowlists, transactions, idempotency, and operational observability to avoid sending to the wrong destination or creating too many dynamic queues.

## 2. Two MessageProducer styles in the traditional JMS API

JMS 1.1 and its equivalent interfaces in Jakarta Messaging still provide producer creation via `Session`:

~~~java
Queue orders = session.createQueue("lab.producer.orders");

// Producer with destination fixed at creation time.
MessageProducer fixed = session.createProducer(orders);
fixed.send(message);

// Producer without a bound destination at creation time.
MessageProducer dynamic = session.createProducer(null);
dynamic.send(orders, message);

Queue email = session.createQueue("lab.producer.email");
dynamic.send(email, anotherMessage);
~~~

These two sending styles differ in **method signature** and **when the destination is chosen**, not in separate broker types or transport protocols.

| Criterion | Producer with a fixed destination | Producer without a bound destination at creation |
|---|---|---|
| Creation | `session.createProducer(destination)` | `session.createProducer(null)` |
| Matching send call | `producer.send(message)` | `producer.send(destination, message)` |
| When is the destination chosen? | At producer creation | On each `send` call |
| Can the destination change between two `send` calls? | No, by the bound producer contract | Yes, provided the destination is valid and allowed |
| `producer.getDestination()` | Returns the bound destination | Returns `null` |
| Best suited for | One publisher, one fixed queue/topic | Routers, gateways, workflows dispatching to several allowed destinations |
| Configuration risk | Sending all messages to one wrong destination | Routing to the wrong destination among many, proliferating queues/topics if uncontrolled |

**API rule:** With a bound producer, use `send(message)`; with an anonymous producer, use `send(destination, message)`. Do not mix the two call styles on the same producer and rely on provider-specific behavior. Specifically, `send(message)` on a producer with no default destination and `send(destination, message)` on a bound producer are not valid use cases under the JMS contract. Specific exception types may vary across JMS APIs and providers; avoid creating invalid situations in the first place.

~~~mermaid
flowchart LR
    S[Session] --> F[createProducer queue A]
    F --> F1[send message 1]
    F --> F2[send message 2]
    F1 --> QA[(Queue A)]
    F2 --> QA
    S --> U[createProducer null]
    U --> U1[send Queue A message]
    U --> U2[send Queue B message]
    U --> U3[send Topic C message]
    U1 --> QA
    U2 --> QB[(Queue B)]
    U3 --> TC[(Topic C)]
~~~

### Do not confuse "fixed destination" with a hardcoded name

A fixed destination can be loaded from **configuration** or a **JNDI administered object**, and does not have to be hardcoded:

~~~java
// ordersQueue is injected or looked up from configuration/JNDI.
MessageProducer producer = session.createProducer(ordersQueue);
producer.send(orderMessage);
~~~

Conversely, a runtime-determined destination does not mean external users are allowed to input arbitrary queue/topic names. A safe router can choose among three preconfigured destinations; deciding **which route** to take happens at runtime, while the set of routes remains controlled by the application.

### Session, connection, and producer resources

- Both producer types belong to the **Session** where they were created and use that session's connection.
- Sending messages **does not require** calling `connection.start()`; `start()` primarily controls delivering messages to consumers.
- A regular `Session` **must not be shared concurrently across multiple threads**. Use a session/producer with an appropriate lifecycle, or use a framework-managed connection/session pool.
- Do not create a new connection and session for **every message** if the only requirement is switching destinations; an anonymous producer can send consecutively to multiple destinations.
- Close the producer, session, and connection after use. A closed producer cannot send further messages.

## 3. Destination selection in JMS 2.0/Jakarta Messaging

The simplified `JMSContext` / `JMSProducer` API uses a different form:

~~~java
try (JMSContext context = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {

    Queue orders = context.createQueue("lab.producer.orders");
    Queue email = context.createQueue("lab.producer.email");

    JMSProducer sender = context.createProducer()
        .setDeliveryMode(DeliveryMode.PERSISTENT);

    sender.send(orders, context.createTextMessage("OrderReceived"));
    sender.send(email, context.createTextMessage("SendConfirmation"));

    context.commit();
}
~~~

Here, `context.createProducer()` **does not accept** a destination, and `JMSProducer.send(...)` **accepts** a destination on each send. That does not force an application to be a "dynamic router"; a component can always pass the same `orders` variable to keep a fixed logical target.

| API | Bind destination at producer creation | Send to a destination each time |
|---|---|---|
| `Session / MessageProducer` | `session.createProducer(queue)` | `session.createProducer(null)` then `send(queue, message)` |
| `JMSContext / JMSProducer` | No `createProducer(destination)` overload | `context.createProducer().send(queue, message)` |

**Purpose of the API difference:** When reading code across two projects, do not conclude that "`JMSProducer` is always a business-dynamic producer" simply because `send` takes the destination. The actual routing nature depends on application intent: passing a configured constant or computing the destination from the processing context.

If the program uses ActiveMQ Classic, choose the matching client library and compatible JMS namespace. The implementation examples below intentionally use the **Artemis Jakarta JMS client**; `Session` / `MessageProducer` interfaces follow JMS semantics, but `javax.jms` and `jakarta.jms` dependencies must not be mixed arbitrarily.

## 4. Is a destination created on the broker immediately when calling createQueue/createTopic?

You should not assume so.

~~~java
Queue q = session.createQueue("lab.producer.orders");
Topic t = session.createTopic("lab.producer.events");
~~~

These two calls create **Destination objects for the application to use**. Whether the broker auto-creates the address/queue, rejects a nonexistent name, or maps the destination according to its own rules depends on the **provider, protocol, and broker configuration**. A `Queue` object can exist validly in the JVM even if the broker has not been configured to route messages into the corresponding queue.

With Artemis, keep in mind:

- **JMS Queue** typically uses **anycast** routing to the appropriate queue.
- **JMS Topic** typically uses **multicast** routing to subscription queues.
- `auto-create-addresses` and `auto-create-queues` can cause the broker to auto-generate resources during operations. That is **not a Java Queue creation feature** and should not be relied on as a default operational policy for every environment.
- Destinations with the same name but different `Queue`/`Topic` types can apply different routing.
- **A topic does not automatically retain copies of messages for a subscriber that does not yet exist.** To verify topic delivery, a subscription or multicast queue must be created **before publishing**.

Destinations should be defined on the broker side or provisioned through a controlled mechanism, after which the application selects a **logical route**. The lab below uses two anycast queues and one multicast topic declared explicitly so it does not depend on auto-create.

## 5. Artemis configuration for three test destinations

Assume an ActiveMQ Artemis instance runs locally via the Core acceptor at `tcp://127.0.0.1:61616`. In `ARTEMIS_INSTANCE/etc/broker.xml`, locate the existing `<addresses>` section and add the following addresses **only if they do not already exist**:

~~~xml
<address name="lab.producer.orders">
    <anycast>
        <queue name="lab.producer.orders">
            <durable>true</durable>
        </queue>
    </anycast>
</address>

<address name="lab.producer.email">
    <anycast>
        <queue name="lab.producer.email">
            <durable>true</durable>
        </queue>
    </anycast>
</address>

<address name="lab.producer.events">
    <multicast>
        <queue name="lab.producer.audit">
            <durable>true</durable>
        </queue>
    </multicast>
</address>
~~~

**Design explanation:**

- `lab.producer.orders` is an anycast address with a queue of the same name for order-processing commands.
- `lab.producer.email` is another anycast queue with an independent backlog.
- `lab.producer.events` is a multicast address. The `lab.producer.audit` queue is predefined to retain **one copy** of each event published to that topic. Without a matching subscription queue, topic messages may not be retained.
- All three destinations exist by configuration; at runtime, the producer only **selects** a destination rather than generating unbounded queue names.

This is a snippet **inside `<addresses>`**, not a complete `broker.xml` file. Do not add a second `<addresses>` section, replace the XML root, or delete broker settings generated by the instance. Stop/restart the broker in the lab environment to ensure the configuration is loaded.

If the broker has authorization enabled, the producer application needs `send` permission on the addresses above. Example permissions for role `producer-lab` inside the existing `<security-settings>` section:

~~~xml
<security-setting match="lab.producer.#">
    <permission type="send" roles="producer-lab"/>
    <permission type="consume" roles="producer-lab"/>
</security-setting>
~~~

In the lab, `consume` can also be granted to the same account for verification, but real applications should separate producer and consumer roles according to the principle of least privilege. Ensure the role exists in the instance's authentication mechanism. The `security-setting` configuration illustrates send/receive permissions; administrative permissions and auto-creating/deleting queues have separate controls.

### If migrating the same code to ActiveMQ Classic

The `Session.createProducer(destination)`, `createProducer(null)`, and `MessageProducer.send(destination, message)` APIs remain JMS concepts, but **do not copy Artemis `broker.xml` to Classic**. ActiveMQ Classic has different destination/policy configuration (for example `activemq.xml`), client factories, and JMS versions. The comparison in this lesson is at the **JMS producer contract** level; addresses/anycast/multicast are Artemis-specific mechanisms.

## 6. Hands-on Java: fixed producer and runtime destination-selecting producer

### 6.1. Prerequisites and dependencies

The example uses Java 17, the Artemis Jakarta JMS client, a running broker, and queues/topics declared as in Section 5. Connection credentials are passed through environment variables `ARTEMIS_USER` and `ARTEMIS_PASSWORD`; do not hardcode passwords in source code.

In the standalone lab project's `pom.xml`, specify a concrete client version verified compatible with your broker:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.33.0</artemis.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

`2.33.0` is an example version illustrating Maven configuration; when deploying, check JDK requirements, API namespace, and compatibility with your actual broker version. If your project uses `javax.jms`, choose the appropriate Artemis client artifact line rather than mechanically swapping imports.

### 6.2. Source code for three modes

Class `ProducerDestinationLab` supports three execution modes:

- `fixed`: sends one message to queue `lab.producer.orders` using a **fixed-destination producer**.
- `dynamic orders|email|events`: accepts a **logical route** at runtime, then sends one message using an **anonymous producer**.
- `batch`: reuses **one anonymous producer** to send three consecutive messages to two queues and one topic, then commits within the same JMS session transaction.

~~~java
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.Destination;
import jakarta.jms.JMSException;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class ProducerDestinationLab {

    private static final String BROKER_URL = "tcp://127.0.0.1:61616";

    public static void main(String[] args) throws Exception {
        if (!validArgs(args)) {
            printUsage();
            return;
        }

        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(BROKER_URL);
        Connection connection = factory.createConnection(user, password);

        try {
            // One JMS transaction for all sends in each run.
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);

            try {
                switch (args[0]) {
                    case "fixed" -> sendFixed(session);
                    case "dynamic" -> sendDynamic(session, args[1]);
                    case "batch" -> sendBatch(session);
                    default -> throw new IllegalArgumentException(
                        "Invalid mode: " + args[0]);
                }

                // Only here are messages committed to the JMS transaction.
                session.commit();
                System.out.println("JMS transaction COMMITTED.");
            } catch (JMSException | RuntimeException failure) {
                try {
                    session.rollback();
                } catch (JMSException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    // Bound producer: only send(message) is needed.
    private static void sendFixed(Session session) throws JMSException {
        Queue orders = session.createQueue("lab.producer.orders");
        MessageProducer producer = session.createProducer(orders);

        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            System.out.println("Fixed destination: "
                + producer.getDestination());

            TextMessage message = newMessage(session, "orders");
            producer.send(message);

            logSent("fixed/orders", message);
        } finally {
            producer.close();
        }
    }

    // Anonymous producer: choose destination at send time.
    private static void sendDynamic(
        Session session, String route) throws JMSException {

        Destination destination = resolveRoute(session, route);
        MessageProducer producer = session.createProducer(null);

        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            System.out.println("Anonymous destination: "
                + producer.getDestination()); // null

            TextMessage message = newMessage(session, route);
            producer.send(destination, message);

            logSent("dynamic/" + route, message);
        } finally {
            producer.close();
        }
    }

    // One anonymous producer can send across multiple destinations.
    private static void sendBatch(Session session) throws JMSException {
        MessageProducer producer = session.createProducer(null);

        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            for (String route : new String[]{"orders", "email", "events"}) {
                Destination destination = resolveRoute(session, route);
                TextMessage message = newMessage(session, route);
                producer.send(destination, message);
                logSent("batch/" + route, message);
            }
        } finally {
            producer.close();
        }
    }

    // Allow only system-defined routes.
    // Never accept arbitrary destination names from an HTTP request.
    private static Destination resolveRoute(
        Session session, String route) throws JMSException {

        return switch (route) {
            case "orders" -> session.createQueue("lab.producer.orders");
            case "email" -> session.createQueue("lab.producer.email");
            case "events" -> session.createTopic("lab.producer.events");
            default -> throw new IllegalArgumentException(
                "Disallowed route: " + route);
        };
    }

    private static TextMessage newMessage(
        Session session, String route) throws JMSException {

        String eventId = UUID.randomUUID().toString();

        TextMessage message = session.createTextMessage(
            "{\"schemaVersion\":1,\"eventId\":\"" + eventId
            + "\",\"route\":\"" + route + "\"}");

        message.setStringProperty("eventId", eventId);
        message.setStringProperty("logicalRoute", route);
        message.setStringProperty("schemaVersion", "1");

        return message;
    }

    private static void logSent(
        String route, TextMessage message) throws JMSException {

        System.out.println(route
            + " eventId=" + message.getStringProperty("eventId")
            + " JMSMessageID=" + message.getJMSMessageID());
    }

    private static boolean validArgs(String[] args) {
        if (args.length == 1) {
            return "fixed".equals(args[0]) || "batch".equals(args[0]);
        }
        if (args.length == 2 && "dynamic".equals(args[0])) {
            return "orders".equals(args[1])
                || "email".equals(args[1])
                || "events".equals(args[1]);
        }
        return false;
    }

    private static void printUsage() {
        System.out.println("ProducerDestinationLab fixed");
        System.out.println(
            "ProducerDestinationLab dynamic <orders|email|events>");
        System.out.println("ProducerDestinationLab batch");
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env var " + key);
        }
        return value;
    }
}
~~~

**Key points in the code:**

- `sendFixed()` creates the producer with `createProducer(orders)`, so the valid call is `producer.send(message)`.
- `sendDynamic()` and `sendBatch()` create the producer with `createProducer(null)`, then call `send(destination, message)`.
- `resolveRoute()` maps only **three allowed logical routes**; this is where destination selection happens **at runtime**.
- `createQueue(...)` and `createTopic(...)` are not used as proof that the broker has provisioned the destination; the three addresses/queues in the lab are predeclared.
- `connection.start()` is not needed for sending messages only. When writing a verification consumer, the connection must be started if using the traditional Session/MessageConsumer API.
- `DeliveryMode.PERSISTENT` is configured on the producer; durable storage still depends on persistence, journal, and actual broker behavior.
- `logSent` runs **before** `session.commit()`, so a "send" line does not prove the message is durably stored. Only report `COMMITTED` when commit returns successfully.
- In `batch` mode, sends on the same transacted session belong to **one JMS transaction**. That is not an atomic transaction across JMS and the application's database.

### Transaction boundaries and uncertain failure outcomes

If `session.commit()` throws an exception due to a connection drop, the application may **not know for sure** whether the broker committed or not. You cannot mechanically conclude "if Java caught an exception, no message exists." Retries must use a **stable business identifier** for the same task.

For example, `newMessage()` generates a UUID per run for observation, which suits a lab. In production, `eventId` or `commandId` must be tied to a business/outbox record and **reused on retry**. If a network error occurs and you resend with a new UUID, the consumer cannot easily detect that it is the same business operation. The case where a message has been processed but the consumer has not yet ACKed also requires consumer-side idempotency.

## 7. Verification using queue depth and a consumer

Start with all three queues empty before testing:

- Queue `lab.producer.orders`: 0.
- Queue `lab.producer.email`: 0.
- Queue `lab.producer.audit` (multicast queue of topic `lab.producer.events`): 0.

After running the application in each mode in the exact order below, check the queue counts in the Artemis Console or administrative tools:

| Run | Target destination | Orders queue | Email queue | Audit queue |
|---|---|---:|---:|---:|
| Initial | None sent | 0 | 0 | 0 |
| `fixed` | Queue `orders` | 1 | 0 | 0 |
| `dynamic email` | Queue `email` | 1 | 1 | 0 |
| `dynamic events` | Topic `events`, routed to audit queue | 1 | 1 | 1 |
| `batch` | Queue `orders`, queue `email`, topic `events` | 2 | 2 | 2 |

The table assumes **no other consumers**, no pre-existing messages, no message expiration, and all transactions commit successfully. For publishing to a topic, the audit queue must exist before publishing; without any queue/subscription, you cannot confirm that the message was retained for later inspection.

### Short verification snippet with JMSContext

After completing the send sequence, use the following code in a separate Java program or test method to read one message from any queue. For example, reading queue `lab.producer.orders`:

~~~java
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class VerifyOrderQueue {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        if (user == null || user.isBlank()
            || password == null || password.isBlank()) {
            throw new IllegalStateException(
                "Missing ARTEMIS_USER or ARTEMIS_PASSWORD");
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

        try (JMSContext ctx = factory.createContext(
            user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue orders = ctx.createQueue("lab.producer.orders");
            Message message = ctx.createConsumer(orders).receive(3000);

            if (message == null) {
                System.out.println("No message received within 3 seconds.");
                return;
            }
            if (!(message instanceof TextMessage)) {
                ctx.rollback();
                throw new IllegalArgumentException(
                    "Lab only handles TextMessage.");
            }

            TextMessage text = (TextMessage) message;
            System.out.println("Body: " + text.getText());
            System.out.println("eventId: "
                + text.getStringProperty("eventId"));
            System.out.println("logicalRoute: "
                + text.getStringProperty("logicalRoute"));

            // Lab only logs; production must run business logic
            // and idempotency before commit.
            ctx.commit();
        }
    }
}
~~~

The program above reads **one** message, so the Orders queue decreases by 1 if the commit succeeds. You can replace `orders` with `lab.producer.email` to verify the email flow, or use Artemis **FQQN** syntax to read the declared multicast queue:

~~~java
Queue audit = ctx.createQueue(
    "lab.producer.events::lab.producer.audit");
~~~

FQQN is the Artemis `address::queue` syntax, suitable when directly accessing a physical queue underneath a multicast address. This is an Artemis-specific feature, not a portable queue naming convention across all JMS providers.

## 8. Runtime decisions that must be controlled

### 8.1. Route by business logic, never accept arbitrary broker names

Do not write code like:

~~~java
// Do not do this: queue name depends directly on external input.
Queue unsafe = session.createQueue(request.getDestinationName());
producer.send(unsafe, message);
~~~

If the broker has auto-create enabled, a user or buggy client can create many arbitrary destinations, consuming memory/disk and fragmenting data. Even with auto-create disabled, the system risks sending to the wrong valid route.

Instead, map logical routes through controlled configuration:

~~~java
Destination destination = switch (logicalRoute) {
    case "orders" -> session.createQueue("lab.producer.orders");
    case "email" -> session.createQueue("lab.producer.email");
    case "events" -> session.createTopic("lab.producer.events");
    default -> throw new IllegalArgumentException("Unsupported route");
};
anonymousProducer.send(destination, message);
~~~

You can place these three names into configuration/secret-managed deployment rather than hardcoding them in code, but **you still need an allowlist** and a change-review mechanism for routes. Never turn unvalidated user input into a queue/topic name or an unchecked tenant name.

### 8.2. Queue vs. Topic is a business-meaningful decision

If a message is sent to queue `lab.producer.orders`, multiple consumers compete to process **one copy**. If sent to topic `lab.producer.events`, a single message can be replicated to multiple corresponding subscription queues. An anonymous producer can send to both destination types, but **it does not change the semantics** of queues and topics.

For example:

| Logical route | JMS destination type | Goal | Consequence when consumers are offline |
|---|---|---|---|
| `orders` | Queue | One worker picks up the order-preparation task | Persistent messages can wait in the queue as configured |
| `email` | Queue | One worker handles sending the email | Persistent messages can wait in the queue as configured |
| `events` | Topic | Multiple subscriber groups receive the event | Only matching durable subscriptions/queues retain messages for offline subscribers |

When a runtime route changes from `orders` to `events`, the sender has changed the **delivery contract**, not just a destination string. Therefore, routing must be an intentional decision at the business level.

### 8.3. Destinations are tied to a provider and context

A `Destination` can be created by a provider, looked up via JNDI, or supplied by application configuration. Avoid arbitrarily passing a destination object belonging to another provider into an Artemis session and assuming compatibility. In multi-broker systems, select the **ConnectionFactory/Session** corresponding to the target broker and translate the logical route into that provider's destination.

If destinations must be created dynamically per tenant (such as `orders.<tenantId>`), carefully evaluate address/queue counts, quotas, permissions, TTL, cleanup, and destination creation privileges before adopting it. Sometimes **a single queue using `tenantId` as a property** or message grouping is more suitable than thousands of dynamically created queues.

## 9. Performance: should you create one producer per destination?

There is no single answer valid for every broker and client, but there are clear operational choices:

| Context | Reasonable choice |
|---|---|
| Service sends only to one queue | Bound-destination producer; simple call style, easy to observe |
| Service sends to a few stable destinations | One fixed producer per target **or** one reused anonymous producer; benchmark on real config |
| Gateway with many different routes | Anonymous producer + resolver/allowlist + resource limits |
| Application using `JMSContext` | Use `JMSProducer.send(destination, ...)`; reuse context/producer per framework lifecycle |
| Multiple threads publishing concurrently | Manage multiple valid sessions/contexts or a pool; **never share a non-thread-safe Session** |
| Very large number of per-tenant queues | Revisit routing model, auto-create, quotas, and queue lifecycle; avoid unbounded destination creation |

Do not assume an anonymous producer is always slower than a bound producer, or always more resource-efficient: this depends on how the provider implements producer caching, authentication, send, and flow control. **Connection/session initialization time, message size, persistence, transactions, network latency, and backlog** usually matter far more than choosing between the two `send` overloads.

For a producer sending thousands of messages, measure:

- Throughput (messages/second) and send/commit confirmation latency.
- Routing/authorization errors per logical route.
- Time the producer is blocked by flow control when a queue/address is full.
- Backlog depth per queue, and DLQ/expired message counts.
- Discrepancy between **successful sends** and **completed business operations** at the consumer.

Both producer types are subject to persistent delivery, expiration/TTL, and priority rules per configuration; choosing dynamic destinations does not automatically change consumer redelivery/DLQ policies.

## 10. Common errors and how to verify them

| Symptom | Possible cause | Resolution |
|---|---|---|
| `send(message)` fails when producer was created with `createProducer(null)` | Producer has no default destination | Use `send(destination, message)` |
| Passing a destination parameter to a bound producer throws an error | Wrong overload used on a fixed-destination producer | Call `send(message)` or create an anonymous producer |
| Java creates `Queue` fine, but messages never arrive | Broker lacks the queue/auto-create is off; wrong routing type; wrong name | Inspect `broker.xml`, console, actual addresses and queues |
| Sending to a topic shows no messages in the audit queue | Queue/subscription did not exist at publish time; wrong type sent | Pre-create the multicast queue, verify route, and retry |
| `JMSSecurityException` or authorization failure | Producer lacks permission to send to the new address | Check roles and `security-settings` |
| Enabling dynamic routing causes strange queues to appear | Destination name taken directly from input with auto-create enabled | Enforce allowlists, quotas, and provisioning policies |
| Logs show send succeeded, yet messages are missing later | Transaction uncommitted, rolled back, failed right at commit, or TTL/expiry | Measure commit outcome and check errors/expiry; retry with stable `eventId` |
| Message goes to the right queue, but is processed twice | Redelivery or producer retry during uncertain commit | Idempotent consumer, stable `eventId`, and delivery-count monitoring |
| Running two producers sharing one `Session` across threads errors out | `Session` is not thread-safe | Use separate sessions/pool; avoid direct sharing |
| Changing destination name drops events | New route has no subscriber/queue or different semantics | Verify migration, pre-create subscriptions, drain old backlog |

### Intentional failure tests

1. Use `session.createProducer(null)` and call `send(message)` to observe the API rejecting a call with no default destination; handle the exception in a separate lab run.
2. Send to an unprovisioned destination in Artemis with auto-create **disabled per lab config**: observe the specific error or routing outcome, then declare the destination properly and retry.
3. Send a message to a topic before any subscription exists, then create the subscription afterward: verify whether the old message can be received. Do not treat `producer.send()` succeeding as proof that a subscriber retained a copy.
4. Intentionally test a role that only has `send` permission on `orders` and try sending to `email`: verify the per-route authorization error.
5. Roll back the `batch` transaction before committing: confirm that no new messages are committed to any of the three destinations in that transaction.

Run failure tests on a local broker, with disposable queues containing no real data.

## 11. Extended hands-on exercises

### Exercise 1 — Keep runtime routing with configured destinations

Move the three queue/topic names out of `resolveRoute()` into configuration loaded at startup. When running `dynamic email`, the producer must pick the email destination from an allowlist **without** accepting arbitrary destination strings directly. Verify that routes absent from configuration are rejected before calling the broker.

### Exercise 2 — One transaction sending multiple message types

In `batch` mode, add a shared `correlationId` across all three messages while keeping a distinct `eventId` per message. Explain the two design options: one business event broadcast to multiple targets with the **same `eventId`** for cross-group idempotency, or three separate commands with three distinct IDs linked by the same `correlationId`. Evaluate your answer against the business contract, not just UUID generation mechanics.

### Exercise 3 — Migrating from a fixed producer to a dynamic router

A system currently sends email by binding a `MessageProducer` to `email.queue.v1`. When adding support for `email.queue.v2` during migration, design two approaches:

1. Maintain two fixed producers and choose the producer based on recipient version.
2. Use one anonymous producer and select the destination via an allowlist.

Compare permission setup, backlog observability, rollback handling, and old-queue cleanup. Do not publish to both queues simultaneously if doing so unintentionally sends the same email twice.

### Self-check questions

1. How do `session.createProducer(orders)` and `session.createProducer(null)` differ, and which `send` overload does each use?
2. Can `createQueue("unknown.name")` be called in Java even if the broker does not yet have that queue? What determines the outcome of sending?
3. Why does `JMSProducer.send(destination, message)` not imply that an application is necessarily doing dynamic routing?
4. In a JMS transaction, `producer.send(...)` has returned, but `session.commit()` has not run yet. Can the message be considered committed?
5. Why does a successful send to a topic not prove that a subscriber created afterward will receive the old message?
6. Why is an HTTP parameter containing a destination name a major risk if the broker has auto-create enabled?
7. In the `batch` mode example, three messages are sent through one producer to three destinations: which parts belong to the same JMS transaction, and which parts do **not** belong to that transaction?
8. If a consumer reads a message from the `orders` queue and sees `logicalRoute=email`, what should you check first?

**Suggested answers:** (1) Bind at creation vs. pass destination at send; (2) client object can be created, broker decides routing/auto-create; (3) the same fixed destination can be passed every time; (4) no; (5) topics do not store history for nonexistent subscribers unless a matching subscription queue already existed; (6) unintended resource creation and incorrect permissions/routing; (7) JMS sends/commit belong to one session transaction, external DB/HTTP updates do not automatically participate; (8) resolver logic, queue/topic mapping, and properties written on the message.

## 12. Key implementation takeaways

**A fixed-destination producer** keeps code explicit when a component always sends to one queue/topic. **An unbound producer at creation** lets you pick the target on each send call, which is useful for business-driven routing but must be governed by logical routes and allowlists. In JMS 2.0/Jakarta Messaging, `JMSProducer` always accepts the destination in `send(...)`; whether usage is fixed or dynamic is an application choice.

When running on ActiveMQ Artemis, verify **addresses, queues, anycast/multicast, security, and auto-create** before comparing results; a client-side `Destination` object does not guarantee the broker has a place to store the message. When moving between ActiveMQ Classic and Artemis, preserve the JMS contract while verifying destination/routing configuration and client compatibility. Every send must define clear `send`/`commit` boundaries, handle uncertain outcomes, and use a business-stable `eventId` for safe retries.

**Primary references:** Jakarta Messaging API `Session`, `MessageProducer`, `JMSContext`, and `JMSProducer` at [Jakarta Messaging](https://jakarta.ee/specifications/messaging/); address/anycast/multicast model and auto-create in [Apache ActiveMQ Artemis Documentation](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html).
