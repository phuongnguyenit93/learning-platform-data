# JNDI, Direct Configuration, and Safe Resource Management

> **Chapter:** JMS Programming  
> **Scope:** Java applications communicating with Apache ActiveMQ Classic or Apache Artemis via JMS/Jakarta Messaging. Focuses on supplying `ConnectionFactory`/`Destination`, defining resource ownership, and closing them properly. Java examples use **JDK 17 + `jakarta.jms`**; for ActiveMQ Classic 5.x, use the matching `javax.jms` variant or compatible Jakarta client.

## 1. Three design decisions before writing a producer/consumer

A JMS program may send messages cleanly during quick tests, yet leak connections, fail to release consumers, or point to the wrong broker across environments in long-running deployments. Before calling `createConnection()` or `createContext()`, align on:

| Question | Options | Impact on source code |
|---|---|---|
| Where do `ConnectionFactory` and `Queue`/`Topic` come from? | JNDI, direct instantiation, or container injection | Decouples business code from broker selection and destination names |
| Who owns the resources? | Java SE application or Jakarta EE container | Whoever creates them is responsible for closing, except container-managed resources |
| How long do resources live? | Reused factory, per-task connection/context or managed pool | Never open ad-hoc connections per message; never share `Session` across threads |

**Distinguish two steps:**

- **Looking up/instantiating JMS objects:** returns a client-side `ConnectionFactory` or destination descriptor object.
- **Opening a real connection and exchanging messages:** typically starts when the app calls `createConnection(...)`/`createContext(...)` and subsequently sends/receives. A successful JNDI lookup **does not prove the broker is running**, nor does it guarantee the queue is provisioned on the broker.

## 2. JNDI manages logical names, not a JMS wire protocol

JNDI (`javax.naming`) is Java's naming lookup API. The JMS/Jakarta Messaging specification permits looking up **administered objects** such as `ConnectionFactory`, `Queue`, and `Topic` via JNDI. `javax.naming` remains a Java SE namespace **even when the app uses `jakarta.jms`**; do not change it to `jakarta.naming`.

For example, the application knows only two names:

```text
JNDI name         JMS object                 Actual broker
----------------------------------------------------------------
ConnectionFactory -> JMS ConnectionFactory -> tcp://broker:61616
orders            -> Queue "orders.in"      -> Queue orders.in
```

This lets the same Java code run on dev and staging by swapping name/endpoint config. However, **ActiveMQ Classic and Artemis do not provide a shared remote JNDI registry server**: in a simple Java SE setup, each product provides an `InitialContextFactory` that builds client-side objects from properties. Inside an application server like WildFly, JNDI may be provided by the container itself; use that container's names and configuration mechanisms.

### 2.1. ActiveMQ Classic: `jndi.properties`

Example for a Java SE app with **Classic 6.4.x**. Create `src/main/resources/jndi.properties`:

```properties
java.naming.factory.initial=org.apache.activemq.jndi.ActiveMQInitialContextFactory
java.naming.provider.url=tcp://127.0.0.1:61616

# JNDI name "orders" maps to physical name "orders.in" on the broker.
queue.orders=orders.in

# Topics can be defined similarly:
topic.events=events.changed
```

With this provider, `ConnectionFactory` is the commonly used default JNDI name. `java.naming.provider.url` supplies the factory's connection URI; `queue.orders` defines the **logical name → physical queue name** mapping. The `queue.orders` entry is not a command that immediately creates a queue on the broker.

**Never use `vm://localhost` in a lab connecting to a separate broker process** unless intentionally configuring an embedded broker. Classic's VM transport can spin up/select an in-JVM broker and skew test results.

### 2.2. Artemis: `jndi.properties`

With **Artemis 2.57.0** and the Jakarta client, replace `jndi.properties` entirely with:

```properties
java.naming.factory.initial=org.apache.activemq.artemis.jndi.ActiveMQInitialContextFactory

# Artemis uses prefix connectionFactory.<JNDI-name>=<broker-URI>.
connectionFactory.ConnectionFactory=tcp://127.0.0.1:61616
queue.orders=orders.in
topic.events=events.changed
```

Key difference: Artemis configures the factory URI via `connectionFactory.ConnectionFactory=...`, rather than reading `java.naming.provider.url` like Classic. As with Classic, the `orders` name is a client-side binding, not a naming service running on the broker.

With Artemis, you can look up `dynamicQueues/orders.in` or `dynamicTopics/events.changed` without declaring `queue.orders`/`topic.events`. Classic also supports `dynamicQueues/` and `dynamicTopics/`. Dynamic lookup is handy for experiments, yet production should use **controlled logical names** to avoid typos spawning stray destinations when broker auto-create is enabled.

| Item | Classic Java SE | Artemis Java SE |
|---|---|---|
| InitialContextFactory | `org.apache.activemq.jndi.ActiveMQInitialContextFactory` | `org.apache.activemq.artemis.jndi.ActiveMQInitialContextFactory` |
| Broker endpoint config | `java.naming.provider.url=tcp://...` | `connectionFactory.ConnectionFactory=tcp://...` |
| Queue declaration | `queue.orders=orders.in` | `queue.orders=orders.in` |
| Factory lookup | `context.lookup("ConnectionFactory")` | `context.lookup("ConnectionFactory")` |
| Queue lookup | `context.lookup("orders")` | `context.lookup("orders")` |
| Sample client default protocol | OpenWire | Artemis Core |

**Compatibility note:** Both providers can return `jakarta.jms.ConnectionFactory` in matching releases, yet **that does not let an Artemis Core client connect directly to an OpenWire-only Classic listener**. Align dependency, URI, and broker protocol.

## 3. Java JNDI example with explicit resource closure

The goal is verifying **the exact same Java code** works with either `jndi.properties` above, provided the right client provider is selected. The test sends/receives on lab queue `orders.in` using a unique correlation property to avoid picking up messages from other runs.

### 3.1. Choosing the right dependency

With JDK 17 and `jakarta.jms`, select **one** provider per run:

**Classic 6.4.x — OpenWire:**

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>6.4.0</version>
</dependency>
```

**Artemis 2.57.0 — Core:**

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

Place the matching `jndi.properties` on the **application classpath** (e.g., `src/main/resources` in a Maven project); never merge multiple files with the same name from different libraries/apps and rely on load order. Avoid having both providers resolved simultaneously via classpath collisions; verify via Maven's dependency tree.

### 3.2. `JndiRoundTrip.java`

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import javax.naming.Context;
import javax.naming.InitialContext;
import java.util.UUID;

public final class JndiRoundTrip {
    private JndiRoundTrip() {}

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");

        // InitialContext reads jndi.properties from the classpath.
        Context naming = new InitialContext();
        ConnectionFactory factory = null;
        try {
            factory = (ConnectionFactory) naming.lookup("ConnectionFactory");
            Queue orders = (Queue) naming.lookup("orders");

            String runId = UUID.randomUUID().toString();
            String body = "order-" + runId;

            // Connection, Session, producer, and consumer are all AutoCloseable.
            // They close in reverse order when the try block exits.
            try (Connection connection = factory.createConnection(user, password);
                 Session session =
                     connection.createSession(false, Session.AUTO_ACKNOWLEDGE);
                 MessageProducer producer = session.createProducer(orders);
                 MessageConsumer consumer = session.createConsumer(
                     orders, "labRunId = '" + runId + "'")) {

                TextMessage outgoing = session.createTextMessage(body);
                outgoing.setStringProperty("labRunId", runId);
                producer.send(outgoing);

                // Legacy JMS Connection must start before receive.
                connection.start();
                Message received = consumer.receive(5000L);
                if (!(received instanceof TextMessage textMessage)
                        || !body.equals(textMessage.getText())) {
                    throw new IllegalStateException(
                        "Did not receive expected message within 5 seconds");
                }
                System.out.println("PASS: " + runId);
            }
        } finally {
            // This demo instantiates the JNDI factory client-side, so the app owns
            // that factory; if the provider has close(), release it here.
            try {
                if (factory instanceof AutoCloseable ownedFactory) {
                    ownedFactory.close();
                }
            } finally {
                naming.close();
            }
        }
    }
}
```

**Notable points:**

1. `naming.close()` closes the naming context. `javax.naming.Context` is **not** a JMS object and does not implement `AutoCloseable`; hence the `finally` block.
2. `factory.createConnection(...)` is what actually opens the broker connection and authenticates. `lookup("ConnectionFactory")` can succeed even when the broker is down.
3. `try-with-resources` closes consumer, producer, session, and connection even if receive times out or processing throws an exception. Avoid calling `System.exit(...)` inside this block as it bypasses normal resource closure.
4. `Session` must not be used concurrently by multiple threads. All producer/consumer calls in the example share one session accessed by a single thread.
5. The `labRunId` filter uses an app-generated UUID; when building selectors from external inputs, validate characters/types and avoid naive string concatenation.

**Conditions for the lab to PASS:** broker running at `127.0.0.1:61616` with the matching protocol, account allowed to send/receive, queue `orders.in` declared or broker auto-create enabled. If old messages without the matching `labRunId` remain on the broker, the selector ensures the example ignores them. This test does not verify transactions, redelivery, or DLQ.

## 4. Direct configuration when JNDI is unnecessary

In Java SE—especially simple microservices—it is often easier to build `ConnectionFactory` from app config (URI, credentials, queue name) and **inject the factory via constructor** into business classes. The app then has no dependency on `InitialContext` and `jndi.properties`, while still needing a single consistent place to configure and validate parameters.

### Artemis: application-owned factory

```java
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class DirectArtemis {
    public static void main(String[] args) {
        String url = System.getenv().getOrDefault(
            "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalArgumentException("Missing credentials");
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(url);
        try {
            // Application-created JMSContext is AutoCloseable.
            try (JMSContext context = factory.createContext(user, password)) {
                Queue queue = context.createQueue("orders.in");
                context.createProducer().send(queue, "order-direct");
            }
        } finally {
            // Close the program-created Artemis factory after all
            // JMSContexts created from it have closed.
            factory.close();
        }
    }
}
```

This is a **Jakarta Messaging 3.x/Artemis Core** example. `context.createQueue("orders.in")` creates a **client-side JMS Queue object**; the real broker queue works only if it exists or the broker enables auto-create. Never treat `createQueue` as a safe queue-provisioning step across all environments.

### Classic: same idea, different implementation

With Classic 6.4.x, traditional JMS provider and resource creation looks like:

```java
import jakarta.jms.Connection;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import org.apache.activemq.ActiveMQConnectionFactory;

String uri = "tcp://127.0.0.1:61616";
ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(uri);

try (Connection connection = factory.createConnection(user, password);
     Session session = connection.createSession(
         false, Session.AUTO_ACKNOWLEDGE)) {
    Queue orders = session.createQueue("orders.in");
    try (MessageProducer producer = session.createProducer(orders)) {
        producer.send(session.createTextMessage("order-direct"));
    }
}
```

This is a **snippet inside a method** with `user`/`password` already in scope. `Connection`, `Session`, and `MessageProducer` close via `try-with-resources`. Because this snippet only sends a message, `connection.start()` is unnecessary; if you add `receive()` with the traditional API, you must start the connection.

**You cannot switch brokers merely by changing the URI:** Classic's factory above uses OpenWire, whereas Artemis's factory uses Core. Switching brokers requires picking the matching provider and verifying the protocol enabled on the acceptor/transportConnector.

### When to choose which approach?

| Criterion | JNDI lookup | Direct configuration | Container-managed resource |
|---|---|---|---|
| Source of factory/destination names | `InitialContext` + binding | Properties/env + constructor | JNDI/injection configured by app server |
| Java code coupling | Low provider coupling if using only JMS interfaces | Wiring layer knows concrete provider | Business code has low provider coupling |
| Best suited for | Existing JMS apps, deployments needing swappable bindings | Java SE/microservices, deployment-driven config | Jakarta EE with JCA/pooling/transaction manager |
| Who manages `JMSContext`? | Application if calling `createContext` | Application if calling `createContext` | Container if `@Inject`ing context |
| Main risks | Wrong binding, missing `InitialContextFactory`, mistaking JNDI for a server | Hardcoding URIs/credentials, creating too many factories/connections | Accidentally closing container-managed resources |

The choice is not merely "JNDI or no JNDI." Prefer **the configuration model native to your deployment runtime**, keep business logic on standard JMS interfaces, and centralize provider-specific wiring in one place.

## 5. Resource ownership and lifecycle

An easy rule of thumb: **long-lived factories, processing-scoped sessions/contexts, explicit consumer lifecycles, close from inside out**. Never rely on the Java garbage collector to reclaim broker-side sockets or consumers.

| Resource | How long can it live? | Who closes it? | Notes |
|---|---|---|---|
| `InitialContext` created by app | During lookup phase | App calls `close()` | Can close right after lookup; does not close JMS connections |
| `ConnectionFactory` from JNDI/container | Usually long-term reuse | **Factory owner**; container-managed stays with container | Do not assume the `ConnectionFactory` interface has `close()`; some implementations do |
| Provider factory created with `new` | Usually one configured instance per app | App closes if provider supports it, after contexts/connections finish | Avoid creating a new factory per message |
| `Connection` | Relatively costly; may be pooled/container-managed | App if self-created, or returned to pool per pool contract | `start()` needed before receiving with traditional API |
| `Session` | Scope of one processing thread | Creating app or connection lifecycle | **Never use concurrently** across threads |
| `MessageProducer` / `MessageConsumer` / `QueueBrowser` | Operation scope or long-lived service consumer | App or session/connection lifecycle | Closing consumer unsubscribes reception, preventing broker leaks |
| `JMSContext` from `createContext()` | Task/request scope or a managed consumer loop | App calls `close()`/`try-with-resources` | `JMSContext` combines connection + session and is not thread-safe for concurrent access |
| Container-`@Inject`ed `JMSContext` | Jakarta EE-managed scope | **Container**; app **never calls `close()`** | Container-managed contexts restrict manual commit/rollback/close |
| `Message`, `Queue`, `Topic` objects | Per task | Usually no `close()` needed | `TemporaryQueue`/`TemporaryTopic` have their own lifecycles |

### 5.1. Common mistake with `JMSContext` and threads

`JMSContext` wraps one connection and one logical session. Per Jakarta Messaging 3.1, **a session may be used by only one thread at a time**. Hence the code below is **unsafe** when multiple workers invoke it concurrently:

```java
// Never keep a shared singleton JMSContext and let multiple
// threads call it in parallel:
// private final JMSContext context = factory.createContext();
// pool.submit(() -> context.createProducer().send(queue, payload));
```

Instead, give each task its own session/context, or use a framework-managed connection/session pool:

```java
// Code running in a worker thread; factory is reused.
try (JMSContext context = factory.createContext(user, password)) {
    context.createProducer().send(
        context.createQueue("orders.in"), payload);
}
```

In high-throughput systems, creating a **new connection/context per message** can still be expensive; use a bounded pool that caps session counts and closes/returns resources per contract. A pool does not make `Session` thread-safe; it simply assigns dedicated sessions/contexts to active threads.

### 5.2. Long-running consumers and shutdown

A consumer running as a service does not have to open/close connections on every message. It can hold a connection and session throughout the worker's lifetime. When stopping the service:

1. Stop accepting new work; let active callbacks/transactions finish cleanly.
2. Close consumer/context/connection in the order owned by the framework or application.
3. Shut down threads/executors after processing and resource closure finish.

Avoid calling `connection.close()` or `JMSContext.close()` directly inside `MessageListener.onMessage()`: the specification allows varying behavior and it can block or throw exceptions. Drive shutdown from a lifecycle hook or external management thread.

### 5.3. Jakarta EE and managed objects

In a Jakarta EE container supporting Jakarta Messaging, resources can be configured and injected:

```java
import jakarta.annotation.Resource;
import jakarta.enterprise.context.RequestScoped;
import jakarta.inject.Inject;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;

@RequestScoped
public class OrderPublisher {
    @Resource(lookup = "java:comp/env/jms/Orders")
    private Queue orders;

    // Context created/closed by container per supported scope.
    @Inject
    private JMSContext context;

    public void send(String payload) {
        context.createProducer().send(orders, payload);
    }
}
```

This **illustrates a Jakarta EE runtime with configured JNDI binding** `java:comp/env/jms/Orders` and a suitable default JMS connection factory. In real deployments requiring a specific factory, use injection qualifiers (`@JMSConnectionFactory`) supported by your Jakarta EE version. **Never call `context.close()` on an injected context**, nor manually manage the container pool's lifecycle. A plain Java SE `main()` or standalone Tomcat does not gain a full CDI/JMS container merely by adding these annotations.

## 6. Configuration, credentials, and common errors

**Configuration layering:**

```text
Business code: JMS interfaces + logical name "orders"
       │
       ├── JNDI binding or factory wiring
       │     ├── Broker URI/protocol/failover
       │     └── Physical queue/topic name
       │
       └── Secret provider (never source files)
             └── Username/password or corresponding credentials
```

- Store broker URIs, JNDI names, queue/topic names, and provider choices in reviewed deployment config; **never** embed passwords in `jndi.properties`, source code, or URLs that might be logged.
- Supply credentials via a secret manager, restricted-permission files, or proper container mechanisms. The lab uses `BROKER_PASSWORD` for simplicity; production should provision/rotate credentials and restrict access to process environments.
- Configure timeouts, retry/failover, and pool limits aligned with capacity. Network errors occur during `createConnection`, sends, or receives; **never** treat a JNDI lookup as a broker health check.
- Close resources along every exception branch. For sends whose outcome is unclear after a disconnect, never blindly retry infinitely without idempotency/deduplication.

| Symptom | Cause to check | Remediation |
|---|---|---|
| `NoInitialContextException` / `NamingException` | `jndi.properties` missing from classpath, missing `java.naming.factory.initial` | Check Maven/JAR resources and initial context factory |
| `ClassNotFoundException` for `ActiveMQInitialContextFactory` | Missing matching provider dependency | Check `mvn dependency:tree` and compatible version |
| `NameNotFoundException: orders` | Missing `queue.orders` or wrong lookup name | Reconcile `orders` and `orders.in` names |
| `ClassCastException` between `javax.jms` and `jakarta.jms` | App API namespace mismatches provider | Align all dependencies and imports |
| JNDI lookup PASS, `createConnection` FAIL | Broker down, wrong URI/protocol/TLS/auth | Check sockets, broker logs, credentials, client provider |
| `InvalidDestinationException` on send/receive | Queue missing or broker disallows auto-create | Provision destination or fix mapping/ACLs |
| Broker connection/consumer counts climb per request | Missing `close()`, singleton holding context, misconfigured pool | Use try-with-resources or manage worker lifecycle; check JMX |
| Concurrent session errors | Same `Session`/`JMSContext` shared across threads | Give each thread its own session/context or use a session pool |
| App fails to exit on stop | Unclosed connection/factory/provider threads or executors | Close in order and verify shutdown |

## 7. Lab exercise verifying both wiring styles and lifecycle

Set up a **Classic 6.4.x or Artemis 2.57.0** broker running on `127.0.0.1:61616` with a lab queue `orders.in`; use strictly one provider per run. Run `JndiRoundTrip` with the matching `jndi.properties`, then run the direct-factory example.

| Test | Action | Expected result |
|---|---|---|
| 1. Network-independent lookup | Stop broker and look up factory/destination (without `createConnection`) | Client-side JNDI binding still instantiates; connection step must fail |
| 2. JNDI round trip | Start broker, run `JndiRoundTrip` | Prints `PASS: <uuid>` within 5 seconds without picking up stale messages |
| 3. Direct wiring | Run `DirectArtemis` with same queue and credentials, or Classic direct snippet | Producer sends without `InitialContext` |
| 4. Bad mapping | Change `queue.orders` to an unauthorized/nonexistent name | Lookup may pass yet send/receive gets rejected |
| 5. Network failure | Stop broker while opening connection | Throws exception/timeout; `finally`/`try-with-resources` releases resources |
| 6. Leak check | Run repeatedly, monitor active connections/consumers via broker JMX/metrics | Counts do not grow continuously after runs close |
| 7. Concurrency test | Run multiple workers, each owning its own context/session | No shared-session or cross-thread consumer errors |

**One way to record test runs**: record JDK version, client artifact, broker version, URI, binding names, timestamp, PASS/FAIL result, and connection/consumer counts observed before/after. Never record usernames/passwords or bodies containing real data. If `QueueSize` keeps growing, inspect consumers/selectors and existing messages; never purge business queues just to make a test "green."

### Small extension exercise

Create two configs using the same JNDI name `orders` pointing to `orders.dev` and `orders.staging` on two different test brokers. Run **a single unmodified `JndiRoundTrip.java`**, swapping only classpath `jndi.properties` and the corresponding provider dependency. Afterward, adapt the direct-wiring version to read `BROKER_URL` and `ORDERS_QUEUE` from config. Compare: JNDI decouples logical names; direct wiring reduces naming layers yet demands consistent config organization. In both approaches, the final test must verify connections/consumers close properly.

## Official documentation

1. Apache ActiveMQ Classic — [JNDI Support](https://activemq.apache.org/components/classic/documentation/jndi-support.html): `ActiveMQInitialContextFactory`, `provider.url`, `queue.*`/`topic.*` mappings, and dynamic lookups.
2. Apache Artemis 2.57.0 — [Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): `connectionFactory.<name>`, `queue.<name>`, client-side JNDI, and direct instantiation.
3. Apache Artemis 2.57.0 — [The Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath.html): the two Maven artifacts `artemis-jms-client` and `artemis-jakarta-client`.
4. Jakarta Messaging 3.1 — [JMSContext API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmscontext): `JMSContext` lifecycle and container-managed injection.
5. Jakarta Messaging 3.1 — [Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): AutoCloseable, threading constraints, connection lifecycle, and listeners.
