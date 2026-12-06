# Experimenting with Direct, Fanout, Topic Exchanges and Verifying Bindings in RabbitMQ

## Objectives and Practice Deliverables

This comprehensive hands-on exercise walks you from **declaring exchanges, queues, and bindings** to **publishing, receiving, and verifying messages** in RabbitMQ. Rather than only reading definitions, a Java program will set up three routing models inside the same lab vhost, send test payloads, verify **exactly which queues receive which messages**, and cross-check via the CLI and Management UI.

This lesson belongs to the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, **Comprehensive Hands-On Practice** chapter. It applies core asynchronous messaging concepts in RabbitMQ: exchanges/queues/bindings/routing, RabbitMQ Java Client, publisher confirms, consumer acknowledgements, and safe operations. The Spring AMQP section at the end shows how to transition from the lab to real applications.

**After completing this lab, you will be able to:**

1. Spin up an isolated RabbitMQ lab with Docker or use a dedicated staging vhost.
2. Run three experiments: `direct` matching exact routing keys; `fanout` broadcasting to all bound queues; `topic` matching `*` and `#` patterns.
3. Prove for yourself that **routing keys differ from binding keys** and **multiple bindings to the same queue do not cause that queue to receive multiple copies of the same publish**.
4. Use `rabbitmqctl list_exchanges`, `list_queues`, `list_bindings`, the Management UI, and the HTTP API to verify topology.
5. Distinguish an **unrouted** message (`basic.return` when `mandatory=true`) from a **publisher confirm ACK**.
6. Understand why the program uses `basicGet(autoAck=false)` and `basicAck` **strictly for testing**, whereas production apps should use consumer subscriptions and idempotency.

> **Safety Boundary:** Run only on a **dedicated lab container/vhost**, never a production vhost. Examples intentionally create exchanges, queues, bindings, and send messages. There are no queue purge/delete operations in the code to avoid accidental data loss; use an isolated container without production data volumes.

## 1. Key Concepts to Recall Before Running

AMQP 0-9-1 model:

```mermaid
flowchart LR
    P["Java / Spring AMQP Publisher"] -->|"exchange + routing key"| X["Exchange"]
    X -->|"binding key A"| QA["Queue A"]
    X -->|"binding key B"| QB["Queue B"]
    QA --> CA["Consumer A"]
    QB --> CB["Consumer B"]
```

An exchange accepts publications and consults **binding rules** to determine which queues receive the message. A publisher does **not** address a queue directly when using a custom exchange.

| Component | Example | Role |
| --- | --- | --- |
| Exchange | `hp002.direct` | Entry point for publications; performs routing by exchange type |
| Queue | `hp002.d.error` | Holds messages for consumers |
| Binding | `(hp002.direct, hp002.d.error, "error")` | Exchange → queue relationship and match criteria |
| Routing key | `"error"` | Value attached by the publisher for **a single** `basic.publish` |
| Binding key | `"error"` or `"orders.*"` | Value registered when calling `queueBind` |
| Vhost | `routing_lab` | Namespace: exchanges and queues belong to this vhost |
| Consumer ACK | `basicAck(deliveryTag, false)` | Confirms **received delivery**; distinct from publisher confirm |

### 1.1. Three Exchange Types to Verify

| Type | Routing condition | Example binding key | Result for publish key `orders.created` |
| --- | --- | --- | --- |
| **direct** | Routing key **exactly equals** binding key | `orders.created` | Match |
| **fanout** | Ignores routing key/binding key | `""` or `ignored` | All bound queues receive it |
| **topic** | Matches **dot-delimited words** | `orders.*` | Match because `*` is one word |
| **topic** | `#` is **0 or more** words | `orders.#` | Match; also matches `orders` and `orders.eu.created` |

Keep especially in mind:

- `*` (asterisk) in a topic binding **matches exactly one** word: `orders.*` matches `orders.created` but **does not match** `orders` or `orders.eu.created`.
- `#` (hash) in a topic binding **matches zero or more** words: `orders.#` matches `orders`, `orders.created`, and `orders.eu.created`.
- These wildcards only carry **special meaning in topic binding keys**, not as general wildcard syntax on direct exchanges.
- Fanout ignores both routing key **and** binding key; however, a queue must still **have a binding** to the fanout exchange to receive messages.
- A single publication can route to **multiple queues**, but if **one queue has two bindings that both match**, that queue receives only **one** copy of that publication.
- An exchange **with no matching queue/binding** can process a publication **without placing the message in any queue**; check `mandatory/basic.return` when routing must be guaranteed.

### 1.2. The Default Exchange Does Not Replace Custom Direct Exchanges

RabbitMQ always provides the **default exchange**, whose AMQP name is the empty string `""`. Every queue is automatically bound to the default exchange with a binding key equal to its queue name:

```java
channel.basicPublish("", "hp002.d.error", null, body);
```

This is a special case. In this lab we use a **custom direct exchange** `hp002.direct` with binding key `"error"`, because we want to observe the relationship between exchanges, bindings, and routing keys. Do not confuse `queue name` with `exchange name`, or pass `"amq.default"` instead of `""` when publishing.

## 2. Preparing the Lab Environment

### 2.1. Minimum Requirements

- Docker Desktop or Docker Engine capable of running `docker run`.
- JDK 17 or higher and Maven 3.9+ or an equivalent build tool.
- A browser to inspect RabbitMQ Management UI at `http://localhost:15672`.
- Permission to bind ports 5672/15672; if occupied, pick different host ports and adjust `RABBITMQ_HOST`/client port accordingly.
- Never connect to production queues or use real passwords in the lab.

This exercise uses the `rabbitmq:4-management` Docker image, which includes the Management UI. No volume is mounted so lab data is discarded when the container is removed; this is **intentional** for isolation.

### 2.2. Create the RabbitMQ Container

Single-line command for a terminal with Docker:

```bash
docker run --rm -d --name rmq-routing-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=routing_lab rabbitmq:4-management
```

**Note:** `lab_only_123` is a demo password **strictly for local lab containers** and is shown in the command so the exercise is reproducible; never use it in production, on public-networked containers, or in repositories containing secrets. Ports are bound to `127.0.0.1` to prevent public exposure from the host.

Wait for the container to start and verify:

```bash
docker ps --filter name=rmq-routing-lab

# If an error is returned because the broker has not finished starting, check logs and retry.
docker exec rmq-routing-lab rabbitmq-diagnostics -q ping

# Verify the vhost was created
docker exec rmq-routing-lab rabbitmqctl list_vhosts
```

Expect to see vhost `routing_lab`. Log in to the UI:

```text
URL:      http://localhost:15672
Username: lab_user
Password: lab_only_123
Vhost:    routing_lab
```

**Do not use `guest/guest`** in this exercise; we created a dedicated user and vhost.

### 2.3. If Host Ports Are Already Occupied

For example, AMQP host port 5673 and UI host port 15673:

```bash
docker run --rm -d --name rmq-routing-lab -p 127.0.0.1:5673:5672 -p 127.0.0.1:15673:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=routing_lab rabbitmq:4-management
```

In that case, set `RABBITMQ_PORT=5673` for Java and open `http://localhost:15673` in the browser. Do not run two Docker commands concurrently with the same container name. If not using Docker, provision an equivalent lab broker with the vhost, user permissions, and credentials provided separately.

## 3. Topology Design and Expected Result Tables

Inside the same vhost `routing_lab`, build **3 exchanges** and **7 queues** with explicit names.

### 3.1. Direct: Exact Match and Multiple Queues Sharing a Binding Key

```mermaid
flowchart LR
    P["Publisher"] -->|"error / warn / info"| X["hp002.direct"]
    X -->|"error"| E["hp002.d.error"]
    X -->|"error"| A["hp002.d.audit"]
    X -->|"warn"| A
```

| Message ID | Routing key | Queue `d.error` | Queue `d.audit` | Returned? |
| --- | --- | --- | --- | --- |
| **D-01** | `error` | 1 copy | 1 copy | No |
| **D-02** | `warn` | 0 | 1 copy | No |
| **D-03** | `info` | 0 | 0 | **Yes**, `NO_ROUTE` if mandatory |

**Totals:** `d.error = 1`, `d.audit = 2`. Having binding key `error` on two separate queues causes **the same** publish to enter both. This is **not** round-robin across queues.

### 3.2. Fanout: All Queues Receive, Regardless of Key

```mermaid
flowchart LR
    P["Publisher"] -->|"anything / empty string"| X["hp002.fanout"]
    X -->|"empty binding key"| A["hp002.f.app"]
    X -->|"binding key ignored"| B["hp002.f.ops"]
```

| Message ID | Routing key on publish | `f.app` | `f.ops` |
| --- | --- | --- | --- |
| **F-01** | `anything` | 1 copy | 1 copy |
| **F-02** | `""` | 1 copy | 1 copy |

**Totals:** each queue holds `2` messages. Fanout **does not** match binding keys; however, missing `queueBind` prevents that queue from receiving anything.

### 3.3. Topic: `*`, `#`, and Overlapping Bindings

```mermaid
flowchart LR
    P["Publisher"] -->|"orders.created / ... "| X["hp002.topic"]
    X -->|"orders.*"| S["hp002.t.one"]
    X -->|"orders.#"| H["hp002.t.all"]
    X -->|"orders.*"| A["hp002.t.audit"]
    X -->|"orders.created"| A
```

In the initial phase, the patterns are:

- `t.one`: `orders.*`, strictly one word after `orders`.
- `t.all`: `orders.#`, zero or more words after `orders`.
- `t.audit`: **two bindings** `orders.*` and `orders.created`. For message `orders.created`, **both bindings match, yet `t.audit` receives only one copy**.

| Message ID | Routing key | `t.one` | `t.all` | `t.audit` |
| --- | --- | --- | --- | --- |
| **T-01** | `orders.created` | 1 | 1 | **1** (even though 2 bindings match) |
| **T-02** | `orders.cancelled` | 1 | 1 | 1 |
| **T-03** | `orders.eu.created` | 0 | 1 | 0 |
| **T-04** | `orders` | 0 | 1 | 0 |
| **T-05** | `payments.created` | 0 | 0 | 0, **NO_ROUTE** |

Next, we **unbind** `orders.*` from `t.audit` and publish:

| Message ID | Routing key | `t.one` | `t.all` | `t.audit` |
| --- | --- | --- | --- | --- |
| **T-06** | `orders.cancelled` | 1 | 1 | 0 |
| **T-07** | `orders.created` | 1 | 1 | 1 (via the remaining binding) |

**End-of-experiment totals:** `t.one = 4`, `t.all = 6`, `t.audit = 3`. Copy counts are **per queue**, not per matching binding.

## 4. Initialize the Java Maven Project

This exercise uses a minimal project:

```text
rabbitmq-routing-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── vn/
                └── example/
                    └── RoutingLab.java
```

You can use an IDE to create the files and paste the contents below. These are **code examples for self-directed practice**; the lesson authoring process only writes this Markdown file and does not auto-create Maven files in your workspace.

### 4.1. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>rabbitmq-routing-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.37.0</version>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-simple</artifactId>
            <version>2.0.17</version>
            <scope>runtime</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The Java Client version here is a published example; when deploying real applications, review your dependency BOM, security advisories, and runtime compatibility. **Do not** copy lesson dependency versions into production without checking.

### 4.2. How to Run from the Terminal

Bash:

```bash
export RABBITMQ_PASSWORD=lab_only_123
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672

mvn -q compile exec:java -Dexec.mainClass=vn.example.RoutingLab
```

Windows PowerShell:

```powershell
$env:RABBITMQ_PASSWORD = "lab_only_123"
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
mvn -q compile exec:java -Dexec.mainClass=vn.example.RoutingLab
```

The program has two modes:

- **Default:** publishes, verifies message bodies in the expected queues, and **manually ACKs** so queues return to empty.
- **`--keep`:** publishes and verifies **message counts in each queue** **without consuming**, allowing you to inspect messages via the UI or CLI after the program exits.

**Run each mode only against an empty lab vhost**, because the program **does not purge**. Re-running on non-empty queues fails the count assertions to avoid silently wiping prior data.

## 5. Java Code: Creating Topology, Publishing, and Verifying All Bindings

Create `src/main/java/vn/example/RoutingLab.java`:

```java
package vn.example;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

public final class RoutingLab {
    private static final String D = "hp002.direct";
    private static final String F = "hp002.fanout";
    private static final String T = "hp002.topic";

    private static final String D_ERROR = "hp002.d.error";
    private static final String D_AUDIT = "hp002.d.audit";
    private static final String F_APP = "hp002.f.app";
    private static final String F_OPS = "hp002.f.ops";
    private static final String T_ONE = "hp002.t.one";
    private static final String T_ALL = "hp002.t.all";
    private static final String T_AUDIT = "hp002.t.audit";

    private RoutingLab() {}

    public static void main(String[] args) throws Exception {
        boolean keep = Arrays.asList(args).contains("--keep");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException(
                "Missing RABBITMQ_PASSWORD for lab vhost");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost("routing_lab");
        factory.setUsername("lab_user");
        factory.setPassword(password);

        try (Connection connection = factory.newConnection("hp002-routing-lab");
             Channel channel = connection.createChannel()) {
            // Only one thread runs sequentially on this channel.
            channel.confirmSelect();

            ArrayBlockingQueue<String> returns = new ArrayBlockingQueue<>(10);
            channel.addReturnListener(
                (replyCode, replyText, exchange, routingKey, props, body) -> {
                    String id = new String(body, StandardCharsets.UTF_8);
                    String summary = id + ":" + replyCode + ":" + replyText;
                    returns.offer(summary);
                    System.out.println("RETURN " + summary);
                });

            declareTopology(channel);

            // --- A. Direct: exact match by binding key ---
            publish(channel, D, "error", "D-01");
            publish(channel, D, "warn", "D-02");
            publish(channel, D, "info", "D-03");
            expectReturn(returns, "D-03");

            // --- B. Fanout: routing key ignored ---
            publish(channel, F, "anything", "F-01");
            publish(channel, F, "", "F-02");

            // --- C. Topic: wildcards, overlapping bindings ---
            publish(channel, T, "orders.created", "T-01");
            publish(channel, T, "orders.cancelled", "T-02");
            publish(channel, T, "orders.eu.created", "T-03");
            publish(channel, T, "orders", "T-04");
            publish(channel, T, "payments.created", "T-05");
            expectReturn(returns, "T-05");

            // T-01 matches 2 bindings of T_AUDIT, yet only 1 copy arrives.
            require(count(channel, T_AUDIT) == 2,
                "Topic audit must have 2 messages before unbind");

            // Remove exactly one binding without deleting the queue.
            channel.queueUnbind(T_AUDIT, T, "orders.*");
            publish(channel, T, "orders.cancelled", "T-06");
            publish(channel, T, "orders.created", "T-07");

            // Verify all message sets against the expected table.
            verify(channel, D_ERROR, keep, "D-01");
            verify(channel, D_AUDIT, keep, "D-01", "D-02");

            verify(channel, F_APP, keep, "F-01", "F-02");
            verify(channel, F_OPS, keep, "F-01", "F-02");

            verify(channel, T_ONE, keep,
                "T-01", "T-02", "T-06", "T-07");
            verify(channel, T_ALL, keep,
                "T-01", "T-02", "T-03", "T-04", "T-06", "T-07");
            verify(channel, T_AUDIT, keep,
                "T-01", "T-02", "T-07");

            require(returns.isEmpty(),
                "No basic.return expected other than D-03 and T-05");

            System.out.println();
            System.out.println("PASS: 7 queues, 3 exchanges, 2 NO_ROUTE.");
            System.out.println(keep
                ? "Kept messages for inspection in Management UI."
                : "Sent basicAck for all test messages.");
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void declareTopology(Channel channel) throws Exception {
        channel.exchangeDeclare(D, BuiltinExchangeType.DIRECT, false);
        channel.exchangeDeclare(F, BuiltinExchangeType.FANOUT, false);
        channel.exchangeDeclare(T, BuiltinExchangeType.TOPIC, false);

        for (String queue : List.of(
                D_ERROR, D_AUDIT, F_APP, F_OPS,
                T_ONE, T_ALL, T_AUDIT)) {
            // Non-durable queues; DO NOT delete existing data with purge.
            channel.queueDeclare(queue, false, false, false, null);
            require(count(channel, queue) == 0,
                queue + " must be empty before running");
        }

        // Direct: multiple queues can share routing key "error".
        channel.queueBind(D_ERROR, D, "error");
        channel.queueBind(D_AUDIT, D, "error");
        channel.queueBind(D_AUDIT, D, "warn");

        // Fanout: different binding keys are all ignored.
        channel.queueBind(F_APP, F, "");
        channel.queueBind(F_OPS, F, "ignored");

        // Topic: * is 1 word, # is 0 or more words.
        channel.queueBind(T_ONE, T, "orders.*");
        channel.queueBind(T_ALL, T, "orders.#");
        channel.queueBind(T_AUDIT, T, "orders.*");
        channel.queueBind(T_AUDIT, T, "orders.created");
    }

    private static void publish(
            Channel channel, String exchange, String key, String id)
            throws Exception {

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .contentType("text/plain")
            .deliveryMode(1)  // transient, routing lab only
            .messageId(id)
            .build();

        // mandatory=true => unroutable messages return via basic.return.
        channel.basicPublish(
            exchange, key, true, props,
            id.getBytes(StandardCharsets.UTF_8));

        // Broker processed publication; does not imply a queue received it.
        channel.waitForConfirmsOrDie(10_000);
    }

    private static void expectReturn(
            ArrayBlockingQueue<String> returns, String id)
            throws InterruptedException {
        String returned = returns.poll(5, TimeUnit.SECONDS);
        require(returned != null
                && returned.startsWith(id + ":312:"),
            "Expected basic.return 312 NO_ROUTE for " + id
                + ", got: " + returned);
    }

    private static int count(Channel channel, String queue)
            throws Exception {
        // This is READY count only, excluding unacknowledged.
        return channel.queueDeclarePassive(queue).getMessageCount();
    }

    private static void verify(
            Channel channel, String queue, boolean keep, String... expected)
            throws Exception {
        require(count(channel, queue) == expected.length,
            queue + " READY count must be " + expected.length
                + ", actual=" + count(channel, queue));

        if (!keep) {
            List<String> actual = new ArrayList<>();
            for (int i = 0; i < expected.length; i++) {
                GetResponse response = channel.basicGet(queue, false);
                require(response != null,
                    queue + " missing message #" + (i + 1));

                actual.add(new String(
                    response.getBody(), StandardCharsets.UTF_8));

                // Same channel, exact deliveryTag; acknowledge each message.
                channel.basicAck(
                    response.getEnvelope().getDeliveryTag(), false);
            }

            require(Objects.equals(actual, List.of(expected)),
                queue + " expected=" + List.of(expected)
                    + ", actual=" + actual);
            require(count(channel, queue) == 0,
                queue + " must be empty after basicAck");
        }

        System.out.printf("PASS %-17s count=%d%s%n",
            queue, expected.length, keep ? " (kept)" : " (acked)");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException("ASSERT FAILED: " + message);
        }
    }
}
```

### 5.1. Why Is the Example Written This Way?

- **One connection/channel per run:** avoids opening a connection/channel per message; avoids concurrent publishing on a shared channel.
- **Distinct names for the three exchange types:** avoids `406 PRECONDITION_FAILED` from redeclaring the same name with a different type.
- **No queue purging:** if the lab already holds messages, the program fails rather than deleting data from an unknown source.
- **No unbounded `basicConsume`:** `basicGet` is used here to assert **deterministic values**; it is not a recommendation for polling in production services.
- **Manual consumer ACK:** `basicGet(queue, false)` returns an unacknowledged delivery, and `basicAck` marks it processed.
- **Publisher confirms:** `waitForConfirmsOrDie` tells us the broker processed the publication; it does not prove a matching queue existed. Hence `mandatory + basic.return` is also required.
- **`ArrayBlockingQueue` for returns:** client callbacks can execute asynchronously; waiting for a return by message ID with a 5-second timeout is safer than reading an unsynchronized variable.
- **Counts verified per queue:** one message matching 2 bindings **still produces one** message in that queue.

**Lab assumptions:** The code assumes no other publisher/consumer touches these queues during the run and the lab vhost starts without stale data. The 5/10-second waits are test timeouts only. If the broker is overloaded or has network errors, distinguish timeouts from routing bugs rather than treating every timeout as proof of misrouting.

### 5.2. Expected Console Output

Example in default mode:

```text
RETURN D-03:312:NO_ROUTE
RETURN T-05:312:NO_ROUTE
PASS hp002.d.error     count=1 (acked)
PASS hp002.d.audit     count=2 (acked)
PASS hp002.f.app       count=2 (acked)
PASS hp002.f.ops       count=2 (acked)
PASS hp002.t.one       count=4 (acked)
PASS hp002.t.all       count=6 (acked)
PASS hp002.t.audit     count=3 (acked)

PASS: 7 queues, 3 exchanges, 2 NO_ROUTE.
Sent basicAck for all test messages.
```

The `RETURN` lines may interleave differently because callbacks run asynchronously, but **both message IDs and reply code 312** must match. If `count` checks fail, verify whether an old queue exists or holds leftover messages from a previous `--keep` run.

## 6. Cross-Checking Results with the RabbitMQ CLI

To inspect lab resources:

```bash
# The three exchanges of the lab
docker exec rmq-routing-lab rabbitmqctl -p routing_lab \
  list_exchanges name type durable

# Seven queues and ready/unacked message counts
docker exec rmq-routing-lab rabbitmqctl -p routing_lab \
  list_queues name type messages_ready messages_unacknowledged consumers

# All bindings: source exchange, target queue, and binding key
docker exec rmq-routing-lab rabbitmqctl -p routing_lab \
  list_bindings source_name destination_name destination_kind routing_key
```

If running CLI commands in Windows PowerShell, put **each command on a single line** without Bash `\` continuations:

```powershell
docker exec rmq-routing-lab rabbitmqctl -p routing_lab list_exchanges name type durable
docker exec rmq-routing-lab rabbitmqctl -p routing_lab list_queues name type messages_ready messages_unacknowledged consumers
docker exec rmq-routing-lab rabbitmqctl -p routing_lab list_bindings source_name destination_name destination_kind routing_key
```

### 6.1. What to Look For in the Output

**Exchange inventory:**

```text
hp002.direct     direct     false
hp002.fanout     fanout     false
hp002.topic      topic      false
```

In addition to these three, built-in `amq.*` exchanges and the default exchange (empty name) are present. Do not delete system exchanges.

**Binding inventory after the program runs:**

| Source exchange | Destination queue | Routing/binding key |
| --- | --- | --- |
| `hp002.direct` | `hp002.d.error` | `error` |
| `hp002.direct` | `hp002.d.audit` | `error` |
| `hp002.direct` | `hp002.d.audit` | `warn` |
| `hp002.fanout` | `hp002.f.app` | `""` |
| `hp002.fanout` | `hp002.f.ops` | `ignored` |
| `hp002.topic` | `hp002.t.one` | `orders.*` |
| `hp002.topic` | `hp002.t.all` | `orders.#` |
| `hp002.topic` | `hp002.t.audit` | `orders.created` |

**Important:** Binding `(hp002.topic, hp002.t.audit, orders.*)` **was unbound** in code; that is the **expected** result. Beyond these bindings, every queue also has an implicit binding to the default exchange (RabbitMQ may display these in the listing).

### 6.2. READY Count Differs from UNACKED Count

After **default** mode, all lab queues show `messages_ready=0` because the code called `basicGet` + `basicAck`.

After **`--keep` on a clean lab**, expect:

| Queue | Ready | Unacked |
| --- | ---: | ---: |
| `hp002.d.error` | 1 | 0 |
| `hp002.d.audit` | 2 | 0 |
| `hp002.f.app` | 2 | 0 |
| `hp002.f.ops` | 2 | 0 |
| `hp002.t.one` | 4 | 0 |
| `hp002.t.all` | 6 | 0 |
| `hp002.t.audit` | 3 | 0 |

A total of `20` queue-message copies are retained from the routed publishes—why does this differ from **10 sent event IDs**? We actually published **3 direct + 2 fanout + 7 topic = 12 messages**, of which **2 were unroutable**, leaving **10 routed publications** that produced **20 queue-message copies** across 7 queues. This clearly illustrates why **exchange publish rate differs from total queue ingress** under fanout and multi-binding topologies.

### 6.3. Counting the Exact Number of Copies

```text
Direct: D-01 -> 2 queues; D-02 -> 1; D-03 -> 0  => 3 copies
Fanout: F-01 -> 2; F-02 -> 2                     => 4 copies
Topic : T-01 -> 3; T-02 -> 3; T-03 -> 1
        T-04 -> 1; T-05 -> 0; T-06 -> 2
        T-07 -> 3                                => 13 copies

Total queue-message copies = 3 + 4 + 13 = 20
```

**Careful:** Topic `T-02` is sent **before** unbinding, so `t.audit` receives a copy. `T-06` is sent **after** unbinding, so `t.audit` does not receive it. Many online examples only analyze wildcards while overlooking the **timing of binding changes**.

## 7. Observing in Management UI and HTTP API

Open `http://localhost:15672` and select vhost `routing_lab`.

**Exchanges tab:** locate `hp002.direct`, `hp002.fanout`, `hp002.topic`. Open each exchange to inspect its type and which queues its bindings target.

**Queues and Streams tab:** locate the seven queues starting with `hp002. ...`. If running `--keep`, select a queue and check its ready message count. Using **Get messages** in the UI can mutate message state; use it only in the lab and choose requeue mode if you want to keep the message for further inspection.

**Connections/Channels tab:** while the Java program is running, you can spot the connection named `hp002-routing-lab` in client metadata. After the program exits, the connection closes via `try-with-resources`; do not mistake its absence afterward for an error.

### 7.1. Read-Only APIs for Inspecting Bindings

The RabbitMQ Management API defaults to `http://localhost:15672` in the lab. Examples:

```http
GET /api/exchanges/routing_lab/hp002.direct
GET /api/exchanges/routing_lab/hp002.direct/bindings/source
GET /api/exchanges/routing_lab/hp002.fanout/bindings/source
GET /api/exchanges/routing_lab/hp002.topic/bindings/source
GET /api/queues/routing_lab/hp002.t.audit
```

These endpoints return resource/binding metadata without publishing or deleting messages. Appropriate authentication is required; access via the UI or a dedicated API tool, and never copy lab credentials into production scripts.

### 7.2. If You Want to Observe Binding Changes Step by Step

The Java program above runs quickly, so the UI usually shows only the **final topology**. To inspect state **before and after unbind** yourself:

1. Set a Java breakpoint right before `channel.queueUnbind(T_AUDIT, T, "orders.*")`.
2. Open Management UI → Exchanges → `hp002.topic` → Bindings; confirm `t.audit` has **two** binding keys.
3. Verify queue `hp002.t.audit` currently holds **2** messages (T-01 and T-02).
4. Step over `queueUnbind(...)` and refresh the UI: the `orders.*` binding disappears while `orders.created` remains.
5. Resume so T-06/T-07 are published; afterward the queue gains only T-07 and does not receive T-06.

This demonstrates **time-dependent topology changes** rather than inspecting only the end state.

## 8. Extended Experiments: Modifying Bindings and Predicting Outcomes

Before editing code, fill in your own predicted result table for each scenario below.

### 8.1. Direct: Adding Another Queue to a Routing Key

If you add:

```java
channel.queueBind(D_ERROR, D, "warn");
```

after setup and **before** publishing D-02, where does D-02 go?

> **Answer:** Both `hp002.d.error` and `hp002.d.audit`, because both queues are bound with `warn`. Direct exchanges do not restrict "one routing key to one queue."

### 8.2. Fanout: Removing a Queue's Binding

Suppose before sending F-02, you call:

```java
channel.queueUnbind(F_OPS, F, "ignored");
```

Where does F-02 go?

> **Answer:** Only `hp002.f.app`. Fanout ignores routing keys, **yet still requires a binding to exist**. Without a binding, the queue does not participate in the fanout.

### 8.3. Topic: `*` vs. `#`

Given queue A bound to `orders.*` and queue B bound to `orders.#`:

| Routing key | Queue A | Queue B |
| --- | --- | --- |
| `orders` | No | Yes |
| `orders.created` | Yes | Yes |
| `orders.eu.created` | No | Yes |
| `orders.created.eu` | No | Yes |
| `orders..created` | Invalid per key conventions | Avoid empty segments and test against exact version semantics |
| `payments.created` | No | No |

Do not use routing keys containing empty segments or violating naming contracts to infer wildcard behavior, as applications may handle them unexpectedly. Design an explicit key schema such as `domain.action` or `domain.region.action`.

### 8.4. Topic: One Queue with Two Matching Bindings

```java
channel.queueBind(T_AUDIT, T, "orders.created");
channel.queueBind(T_AUDIT, T, "orders.*");
```

Publish once with key `orders.created` and body `"E-1"`. How many copies arrive in `T_AUDIT`?

> **Answer:** **One copy**. RabbitMQ guarantees a single publication **is not delivered multiple times to the same queue merely because multiple bindings match**. However, if the publisher executes two separate `basicPublish` calls with the same payload, those are **two** publications, which can create duplicate business events requiring consumer idempotency.

### 8.5. What If You Use One Queue Instead of Multiple Queues?

When two consumers both call `basicConsume` on **the same queue**, they **compete for deliveries**; each message is normally delivered to one consumer at a time (with possible redelivery on NACK/lost ACK). That is **competing consumers**, unlike fanout across multiple queues.

```text
Fanout -> Queue A -> Consumer A
       -> Queue B -> Consumer B
  => Each queue gets its own copy.

Direct -> Queue A -> Consumer A1
                  -> Consumer A2
  => Consumers split deliveries from Queue A.
```

**Remember:** exchanges decide **destination queues**; the broker/queue and consumer concurrency decide **which consumer gets the delivery**.

## 9. From Java Client to Spring AMQP

In Spring Boot, you can declare exchanges/queues/bindings as `@Bean`s so `RabbitAdmin` manages topology at startup; publishers use `RabbitTemplate` and consumers use `@RabbitListener`. Do not declare queues/exchanges/bindings per HTTP request.

### 9.1. Example of the Three Exchange Types as Spring Beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RoutingTopologyConfig {
    @Bean
    DirectExchange directExchange() {
        return new DirectExchange("hp002.direct", false, false);
    }

    @Bean
    FanoutExchange fanoutExchange() {
        return new FanoutExchange("hp002.fanout", false, false);
    }

    @Bean
    TopicExchange topicExchange() {
        return new TopicExchange("hp002.topic", false, false);
    }

    @Bean
    Queue directErrorQueue() {
        return new Queue("hp002.d.error", false);
    }

    @Bean
    Queue directAuditQueue() {
        return new Queue("hp002.d.audit", false);
    }

    @Bean
    Binding bindDirectError(
            DirectExchange directExchange, Queue directErrorQueue) {
        return BindingBuilder.bind(directErrorQueue)
            .to(directExchange).with("error");
    }

    @Bean
    Binding bindDirectAudit(
            DirectExchange directExchange, Queue directAuditQueue) {
        return BindingBuilder.bind(directAuditQueue)
            .to(directExchange).with("error");
    }

    @Bean
    Binding bindDirectWarn(
            DirectExchange directExchange, Queue directAuditQueue) {
        return BindingBuilder.bind(directAuditQueue)
            .to(directExchange).with("warn");
    }

    // Similarly: define f.app/f.ops and t.one/t.all/t.audit,
    // and declare bindings per the table in Section 3.
}
```

This is a **fragment** illustrating how Spring models topology and **does not yet include all seven queues**. To run the full equivalent of the Java lab, add the remaining beans, set explicit bean names/qualifiers when multiple Queues/Exchanges exist, and prevent two applications from auto-declaring conflicting arguments.

### 9.2. Publishing with `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class LabPublisher {
    private final RabbitTemplate template;

    LabPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void sendDirectError(String id) {
        template.convertAndSend("hp002.direct", "error", id);
    }

    void sendFanout(String id) {
        template.convertAndSend("hp002.fanout", "ignored.key", id);
    }

    void sendTopic(String id) {
        template.convertAndSend("hp002.topic", "orders.created", id);
    }
}
```

**Overload note:** `convertAndSend(exchange, routingKey, message)` takes **three arguments**, where the first is the exchange. The two-argument overload `convertAndSend(routingKey, message)` uses the default exchange, not the custom exchange under test.

In high-reliability applications: enable publisher confirms, mandatory returns, manual ACK, and idempotency. `RabbitTemplate.convertAndSend` returning normally does not prove the message reached the right queue.

### 9.3. Manual ACK Consumer Example

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public class LabConsumer {
    @RabbitListener(queues = "hp002.d.error")
    public void receive(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        // Lab: log only. Production: transaction + eventId dedup.
        System.out.println(new String(message.getBody()));
        channel.basicAck(tag, false);
    }
}
```

The listener must be registered in the Spring context with the container configured for `acknowledge-mode: manual`. In real code, specify `StandardCharsets.UTF_8` and ACK only after the business transaction succeeds. On errors, pick an appropriate NACK/DLX/retry strategy; never requeue poison messages indefinitely.

## 10. Publisher Confirm, Mandatory Return, and Reliability Scope

This lab does **not only** publish and count queue items; it also inspects **two distinct signals**.

### 10.1. Publisher Confirm

```text
Publisher -- basic.publish --> Exchange --> Queues
Publisher <-- basic.ack (confirm) -- Broker
```

When `channel.confirmSelect()` is enabled, RabbitMQ emits confirm ACK/NACK for publications. Confirm is not consumer ACK. With transient messages in non-durable queues in this lab, confirm indicates the broker processed the publication under those semantics—it is **not** a guarantee that the message survives a broker restart.

### 10.2. Mandatory Return

```text
Publisher -- basic.publish(mandatory=true) --> Exchange
            (no matching queue)
Publisher <-- basic.return(312 NO_ROUTE) ----- Broker
Publisher <-- publisher confirm ACK ---------- Broker
```

For an **unroutable** publication, the broker may send confirm ACK after determining there is no destination; therefore **confirm ACK alone does not prove a queue received the message**. The `basic.return` callback is how you detect this when `mandatory=true`. RabbitMQ sends the return before the confirm for that publication at the protocol level; the Java example uses a queue to await the callback for clear verification.

### 10.3. When the Exchange Does Not Exist

This is **not NO_ROUTE**:

```text
Publish exchange = hp002.missing
Broker: 404 NOT_FOUND - no exchange in vhost routing_lab
Broker: channel.close
```

Do not add this case directly inside the main `publish` flow because the closed channel would prevent subsequent assertions from running. Test it separately on a **fresh probing channel** in the lab after finishing the three main experiments.

### 10.4. Comparing Guarantee Levels

| Situation | Signal | What is known for sure |
| --- | --- | --- |
| `basic.publish` returns normally | Client-side API call completed | Does not prove the broker received it |
| Confirm ACK + not returned | Broker accepted responsibility for publish per queue semantics | Does not prove consumer business commit |
| `basic.return NO_ROUTE` | No matching destination route under mandatory rules | Event cannot be treated as delivered to a queue |
| Consumer `basicAck` after processing | Broker removes delivery from unACKed state | Still requires DB transaction/idempotency for side effects |
| Confirm lost on network error | Result may be **UNKNOWN** | Replaying may create duplicates, so use a stable event ID |

In production, use **durable exchanges/queues, persistent messages, publisher confirms, consumer manual ACKs, an outbox, and idempotent handlers** when durability is required. This routing experiment intentionally uses **non-durable/transient** settings for simplicity.

## 11. Common Errors and Diagnostic Runbook

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| `ACCESS_REFUSED` on declare | User lacks `configure`/`write`/`read` in vhost | Check permissions; use exact lab vhost/user |
| `404 NOT_FOUND - no exchange` | Publisher misspelled exchange name or missed declare | `list_exchanges`, fix name; failed channel must be recreated |
| `406 PRECONDITION_FAILED` | Redeclared existing exchange/queue with different type or flags | Never redeclare same name with different type; reset lab or use versioned name |
| Unexpected `NO_ROUTE` | Missing binding, wrong routing key, or wrong vhost | `list_bindings`, compare exact/pattern keys |
| Fanout reaches only one queue | Second queue unbound or binding was removed | `list_bindings`, add proper binding |
| Topic `orders` misses `orders.*` | `*` requires exactly one word | Use `orders.#` to match zero or more words |
| Topic queue gets one copy despite two matching bindings | This is **correct** behavior | One publication → at most one copy per queue |
| Second `--keep` run fails count check | Old messages remain in queue; code does not purge | Use a fresh lab container/queue prefix; do not delete data indiscriminately |
| Java receives `Connection refused` | Docker not ready yet or wrong host port | `docker ps`, `rabbitmq-diagnostics ping`, check port mapping |
| UI cannot connect | Port 15672 closed or wrong credentials/vhost | `docker logs`, port mapping, user tags |
| Confirm timeout | Slow broker/IO/network or broken connection | Check logs/alarms; do not assume wrong routing key immediately |
| After default mode queue has `ready=0` | Program `basicAck`ed all messages | Run `--keep` on an empty lab vhost to inspect |
| Spring fails to create bindings | RabbitAdmin did not run or Queue/Exchange beans missing | Verify bean graph and startup logs |
| Same message reaches two **queues** | Exchange routed across both bindings | Queue-level pub/sub fan-out, not a duplicate inside one queue |

### 11.1. Checklist When Assertions Fail

1. **Stop re-sending blindly**; record which queue failed and expected vs. actual counts.
2. Check whether the program ran with `--keep` or default mode; prior runs may have left backlog.
3. Cross-check `list_exchanges` and `list_bindings` in the **exact `routing_lab` vhost**.
4. Check queue ready/unacked; if another consumer drained messages, lab isolation was broken.
5. Inspect `basic.return`: were only D-03 and T-05 returned?
6. Compare the timing of `queueUnbind` against publishing T-06/T-07.
7. If `404/406` occurred, **the channel is closed**—do not reuse the same channel object.
8. On network timeouts, collect logs before rerunning; never use an infinite retry loop to hide warnings.

## 12. Verifiable Variation Exercises

### Exercise 1 — Direct: Two Routing Keys, Three Queues

Create an additional queue `hp002.d.critical` with two bindings `error` and `fatal` to `hp002.direct`. Send:

```text
D-10 / error
D-11 / fatal
D-12 / info
```

**Task:** Tabulate which queue receives which event; enable `mandatory` to verify D-12. Question: Does D-10 enter both `d.error` and `d.critical`?

**Suggested answer:** Yes; `d.error` is bound to `error` and `d.critical` is also bound to `error`. D-11 enters `d.critical`; D-12 triggers `NO_ROUTE` if no queue is bound to `info`. If `d.audit` from the main exercise is still bound to `error`, it also receives D-10.

### Exercise 2 — Fanout and Late Subscriber

Send F-10 to `hp002.fanout` while only `f.app` is bound. Then bind `f.ops` and send F-11.

**Answer:** `f.app` receives F-10 and F-11; `f.ops` receives only F-11. Fanout **does not replay** messages published before the binding existed.

### Exercise 3 — Topic with Multi-Level Routing Keys

Bindings:

```text
Q1: orders.*
Q2: orders.#
Q3: *.created
Q4: #
```

Routing keys:

```text
orders.created
orders.eu.created
payments.created
orders
```

| Key | Q1 | Q2 | Q3 | Q4 |
| --- | --- | --- | --- | --- |
| `orders.created` | Yes | Yes | Yes | Yes |
| `orders.eu.created` | No | Yes | No | Yes |
| `payments.created` | No | No | Yes | Yes |
| `orders` | No | Yes | No | Yes |

**Extension task:** Create a queue with both `orders.*` and `orders.created` bindings, publish `orders.created` once, and verify the queue increments by 1.

### Exercise 4 — Binding Change Mid-Batch

A publisher sends:

```text
10 messages key=orders.created
unbind "orders.*" from queue Q
10 messages key=orders.cancelled
```

Q retains binding `orders.created`. How many messages can Q be expected to receive?

**Answer:** Q receives the first 10 messages and none of the second 10, provided the unbind was confirmed by the broker **before** publishing the second batch and no other matching bindings exist. Changing bindings while concurrent publishers are active in production can introduce races; use a cutover protocol rather than relying on single-channel sequential lab timing.

### Exercise 5 — Distinguishing Duplicate Events from Multiple Matching Bindings

A publisher calls `basicPublish` twice with the **same event ID** to `hp002.topic`, key `orders.created`. Queue `t.audit` has two matching bindings.

**Answer:** `t.audit` receives **2 messages** from **two** independent publications, not 4. If the consumer performs business side effects, it needs idempotency by event ID. Do not assume RabbitMQ automatically deduplicates two publishes with the same body.

## 13. Finishing the Lab and Cleaning Up Resources

In default mode, queues are empty, yet **exchanges/queues/bindings** persist because `autoDelete=false`. `--keep` intentionally leaves messages for inspection.

To reset the lab cleanly, targeting **only this dedicated container** after confirming no important data or volume exists:

```bash
# Deletes only the lab container with no mounted volume.
docker rm -f rmq-routing-lab
```

**This command deletes the entire lab broker container, not just the three exchanges.** Check container names, volumes, and data before running; never apply blindly to production RabbitMQ or containers shared with others.

If you want to keep the container and recreate `hp002.*` resources cleanly:

- Use the Management UI scoped to **the exact `routing_lab` vhost** to inspect and delete individual resources with owner approval.
- Never bulk-delete using a broad regex or delete a vhost containing other queues.
- Never use `purge` to hide test failures when you do not know who owns the messages.
- After confirming messages are no longer needed, you may intentionally create a **new lab vhost** for retesting.

## 14. End-of-Lesson Self-Check Questions

**Question 1.** Can a direct exchange send one publication to two queues?

> **Yes.** If both queues have binding keys equal to the publication's routing key.

**Question 2.** Does a fanout exchange care whether the routing key is `"error"` or `"info"`?

> **No.** It sends one copy to every bound destination queue regardless of routing key.

**Question 3.** With topic exchanges, does `orders.*` match `orders.eu.created`?

> **No.** `*` matches strictly one word; `orders.#` is needed to match a variable number of words after `orders`.

**Question 4.** Does `orders.#` match the key `orders` itself?

> **Yes.** `#` matches zero or more words.

**Question 5.** One queue has two bindings matching the same publication. How many copies does it receive?

> **One copy.** Publishing twice with the same body constitutes two separate publications.

**Question 6.** Why did D-03 and T-05 receive publisher confirm ACKs yet leave no messages in any queue?

> Because the exchange processed the publication, but no destination matched. `mandatory=true` enables receiving `basic.return(312 NO_ROUTE)`.

**Question 7.** What does `basicGet(queue, false)` require?

> The consumer must send `basicAck`/`basicNack` after receiving the delivery; if the channel closes before ACK, RabbitMQ may requeue the message.

**Question 8.** After `queueUnbind(T_AUDIT, T, "orders.*")`, does `orders.created` still reach `t.audit`?

> **Yes**, because the `orders.created` binding still exists.

**Question 9.** Should `queueDeclare` or `exchangeDeclare` be called on every `basicPublish` in production?

> **No.** Manage topology at startup/provisioning; the data-plane hot path should only publish and confirm.

**Question 10.** Why must the lab run in a dedicated vhost?

> To avoid colliding with real exchanges/queues, declaration equivalence errors, retry/DLX interference, or accidentally deleting production data.

## References

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct, fanout, topic, default exchange, and bindings.
- [RabbitMQ — Java Tutorial 3: Publish/Subscribe](https://www.rabbitmq.com/tutorials/tutorial-three-java): fanout exchange, server-named queues, and broadcast.
- [RabbitMQ — Java Tutorial 4: Routing](https://www.rabbitmq.com/tutorials/tutorial-four-java): direct exchange, multiple bindings, and routing keys.
- [RabbitMQ — Java Tutorial 5: Topics](https://www.rabbitmq.com/tutorials/tutorial-five-java): `*`, `#`, and multiple matching bindings.
- [RabbitMQ — AMQP 0-9-1 Conformance](https://www.rabbitmq.com/docs/specification): preventing duplicate delivery of the same publication into a single queue via multiple bindings.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `exchangeDeclare`, `queueBind`, `queueUnbind`, `basicGet`, manual ACK, and thread safety.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, mandatory returns before confirm, and consumer acknowledgements.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher confirms, routing safety, duplicates, and retries.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI, port 15672 API, and inspecting queues/exchanges.
- [RabbitMQ — Download](https://www.rabbitmq.com/docs/download): `rabbitmq:4-management` Docker image for hands-on labs.
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declarable exchanges, queues, bindings, and RabbitAdmin.

**Takeaway:** **direct matches exact keys**, **fanout sends to every bound queue**, and **topic uses `*` for one word and `#` for zero or more words**. An exchange can route one publication to multiple queues; multiple matching bindings **never cause the same queue to receive two copies**. Combine **topology inspection + message body/count verification + publisher confirm + mandatory return** to prove routing correctness rather than trusting a single "sent" log line.
