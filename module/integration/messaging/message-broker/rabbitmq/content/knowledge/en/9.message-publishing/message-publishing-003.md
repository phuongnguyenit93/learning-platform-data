# Publishing to a Non-Existent Exchange and Its Consequences on the Channel

> **Chapter:** Message Publishing  
> **Lesson:** Publishing to a Non-Existent Exchange and Its Consequences on the Channel  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ; exchanges, queues, bindings, routing, Java and Spring AMQP publishers/consumers, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Explain what happens when a publisher calls `basic.publish` to **an exchange that does not exist in the connected vhost**.
2. Distinguish protocol error `404 NOT_FOUND` that **closes the channel** from an **unroutable message** when the exchange exists but has no matching queue.
3. Register a `ShutdownListener`, analyze `ShutdownSignalException`, and explain why `basicPublish` can return even when the publish fails.
4. Avoid reusing a channel closed by the broker; know when to create a **new channel** on an open connection.
5. Practice with the RabbitMQ Java Client, comparing `channel.close(404)` with `basic.return(NO_ROUTE)`, and observe via UI/CLI/API.
6. Design error handling compatible with publisher confirms, retries/idempotency, Spring AMQP, and topology deployment processes.

**Acceptance criteria:** the publisher intentionally sends to an undeclared random exchange name; observes a `404` channel shutdown while the connection remains open; attempts to send again on the closed channel and gets rejected; creates another channel for a valid publish. Control case: an existing exchange whose routing key matches no binding triggers `basic.return` if `mandatory=true`, **not a channel close**.

## 2. An exchange is a resource that must exist at publish time

In AMQP 0-9-1, a publisher does not send directly to a queue in a regular `basic.publish` call: the publisher sends to an **exchange**, and the exchange uses its type and bindings to route messages to queues.

```mermaid
flowchart LR
    P["Java / Spring Publisher"] -->|"basic.publish(exchange, routingKey)"| X{"Exchange"}
    X -->|"Bindings and routing rules"| Q[("Queue")]
    Q --> C["Consumer"]
```

Example:

```java
channel.basicPublish(
        "orders.events",    // exchange name
        "orders.created",   // routing key
        properties,
        jsonPayload
);
```

`orders.events` is an exchange inside the connection's **vhost**; `orders.created` is just a routing key. A `direct` exchange requires an exact match with the binding key; `topic` allows `*` and `#` wildcards in bindings; `fanout` ignores the routing key. The broker **does not need to open the JSON payload** to find a queue.

### 2.1 Do not confuse this with the default exchange

RabbitMQ has the default exchange named with the empty string `""`. It is a special direct exchange that already exists in the vhost. Normally, every queue is automatically bound to the default exchange by its queue name; therefore:

```java
channel.basicPublish("", "invoice.queue", null, body);
```

This command publishes to an **existing exchange**. If `invoice.queue` does not exist, the message may be **unroutable**; that is **not** a "non-existent exchange" error. This lesson intentionally uses a **non-empty, undeclared exchange name** to reproduce the error under study.

### 2.2 Four scenarios to distinguish

| Scenario | Does the exchange exist? | Does routing have a target? | Outcome |
|---|:---:|:---:|---|
| Publish to undeclared `absent.exchange` | **No** | Cannot evaluate bindings | Broker sends `channel.close` with reply code **`404 NOT_FOUND`**. |
| Publish to existing `orders.events`, but key matches no queue | Yes | No | **Unroutable**; may receive `basic.return` if `mandatory=true` and no alternate route exists. |
| Publish to exchange and key matches binding | Yes | Yes | Message is routed to destination queues per exchange type. |
| Publish to default exchange `""` with routing key of non-existent queue | Yes | No | Unroutable; not a missing-exchange error. |

**Decisive point:** the missing-exchange error occurs **before** the stage that determines destination queues for the publish. The broker closes the channel because the publisher referenced a non-existent resource. There is no "staging buffer" on the exchange waiting for an exchange/queue to be created later.

## 3. Sequence when publishing to a non-existent exchange

Suppose a connection is open, channel #1 is active, and no exchange named `lab.missing.abc123` has ever been created. The publisher sends:

```java
channel.basicPublish(
        "lab.missing.abc123",
        "some.key",
        true,
        null,
        "hello".getBytes(StandardCharsets.UTF_8)
);
```

The broker does not find an exchange with this name in the vhost. RabbitMQ sends a **`channel.close`** frame with **`404 NOT_FOUND`**. The Java Client records the shutdown; the channel object becomes **unusable**.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant CH as Channel #1
    participant R as RabbitMQ
    P->>CH: basicPublish("lab.missing.abc123", key, body)
    CH->>R: basic.publish + content frames
    R-->>CH: channel.close(404 NOT_FOUND)
    CH-->>P: ShutdownListener / ShutdownSignalException
    Note over P,R: Channel #1 CLOSED; connection may stay OPEN
    P->>R: Open Channel #2 on the live connection
    P->>R: Declare proper exchange + queue + binding
    P->>R: Publish anew with confirm
```

### 3.1 Consequences for each object

| Object | Typical consequence |
|---|---|
| **Message being published to missing exchange** | Cannot be routed through a non-existent exchange; there is no automatic replay mechanism. |
| **Offending channel** | Closed by broker; `channel.isOpen()` becomes `false`. Subsequent calls may throw `AlreadyClosedException`. |
| **Owning connection** | May remain **open**; other channels can continue working normally. |
| **Other channels** | Do not close automatically just because channel #1 hit `404`; only affected if a separate connection error occurs. |
| **Outstanding publishes on same channel** | Outcomes of unconfirmed publishes must be evaluated based on confirmed state and retry policy, rather than assuming all failed together. |
| **Automatic recovery** | Recovering a lost connection does not fix a channel-level protocol error caused by a missing exchange. |

### 3.2 Why can `basicPublish` return before the error arrives?

AMQP `basic.publish` has no synchronous RPC "publish-ok" response right at the call site. In the RabbitMQ Java Client, the call can write frames to the socket and **return** before the broker reads the exchange name and sends `channel.close`.

```java
channel.basicPublish("lab.exchange.does.not.exist", "key", null, body);
System.out.println("sent"); // DOES NOT prove the broker accepted it.
```

You may see `sent` on the console and **afterwards** see the shutdown callback. Another run might throw an exception right on the publish call or on the next call using the channel, depending on timing. The broker rule remains: **non-existent exchange → channel-level exception and channel closed**.

Therefore, never treat "the Java method did not throw an exception" as a reliable measure of publish success.

### 3.3 Should you retry on the same old channel?

**No.** A closed AMQP channel is a resource whose lifecycle has ended. There is no API to "reopen that exact channel" to fix a `404` error. If the connection is still active:

1. Identify the actual exchange name/vhost needed.
2. Ensure the exchange is declared with the right type/attributes by the topology owner.
3. Create a **new channel** from the live connection.
4. Publish on the new channel with confirms and proper retry handling.

Do not repeatedly call `basicPublish` on a `Channel` already closed by the broker. That will only keep throwing client errors such as `AlreadyClosedException`.

## 4. Reading the cause with `ShutdownListener`

The RabbitMQ Java Client provides listeners for both connections and channels:

```java
channel.addShutdownListener(signal -> {
    System.err.println("[CHANNEL SHUTDOWN] " + signal);
    System.err.println("hard=" + signal.isHardError());
    System.err.println(
            "byApplication=" + signal.isInitiatedByApplication());

    Object reason = signal.getReason();
    if (reason instanceof AMQP.Channel.Close close) {
        System.err.println("code=" + close.getReplyCode());
        System.err.println("text=" + close.getReplyText());
    }
});

connection.addShutdownListener(signal ->
        System.err.println("[CONNECTION SHUTDOWN] " + signal));
```

For publishing to a missing exchange, illustrative log output:

```text
[CHANNEL SHUTDOWN]
hard=false
byApplication=false
code=404
text=NOT_FOUND - no exchange 'lab.missing.abc123' in vhost '/'
```

Reply text and log ordering may vary depending on broker version and callback timing.

| Property | Meaning |
|---|---|
| `ShutdownSignalException.isHardError() == false` | **Channel**-level shutdown, not connection-level. "Hard" refers to scope, not severity. |
| `isInitiatedByApplication() == false` | Not an intentional `channel.close()` call from the application. |
| `getReason() instanceof AMQP.Channel.Close` | Close reason per AMQP protocol; inspect `getReplyCode()` and `getReplyText()`. |
| `404 NOT_FOUND` | Referenced resource does not exist. Cross-check the publish operation and reply text to confirm it is specifically a missing exchange. |
| `channel.isOpen()` / `connection.isOpen()` | The two states can be `false` and `true` respectively. |

Not seeing the connection listener report a shutdown **does not** mean the application had no errors: a channel can die individually.

### 4.1 Similar errors that are not the same

| Reply code | Illustrative circumstance | Primary handling |
|---|---|---|
| `404 NOT_FOUND` | Publishing to an undeclared exchange; passive declare of missing resource | Verify name, vhost, and topology; create a new channel after error. |
| `406 PRECONDITION_FAILED` | Declaring an exchange with the same name but different type; queue with incompatible attributes | Fix topology contract; do not retry on closed channel. |
| `403 ACCESS_REFUSED` | User lacks required permission on resource/vhost | Fix permissions; do not reconnect infinitely. |
| `320 CONNECTION_FORCED` | Broker/admin forcefully closed the connection | Check broker logs and reconnect policy. |
| TCP/heartbeat error | Link dropped without a full AMQP close frame | Connection recovery and check unconfirmed publishes. |

Do not rely on the number `404` alone to conclude an exchange is missing: also check the exchange name, vhost, and the method being executed.

## 5. How does a missing exchange differ from an unroutable message?

### 5.1 Case A: exchange does not exist

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(exchange="missing", mandatory=true)
    R-->>P: channel.close(404 NOT_FOUND)
    Note over P,R: Channel closed; not basic.return
```

The `mandatory=true` flag **does not** make the broker auto-create the exchange; nor does it turn `channel.close(404)` into a `basic.return` event.

### 5.2 Case B: exchange exists, no matching binding

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(exchange="existing", key="unmatched", mandatory=true)
    R-->>P: basic.return(312 NO_ROUTE)
    opt Publisher confirms enabled
        R-->>P: publisher confirm ACK may still be sent
    end
    Note over P,R: Channel remains open
```

| Signal | Missing exchange | Existing exchange, unroutable |
|---|---|---|
| Exchange resource | **Does not exist** | **Exists** |
| Key frame | `channel.close` | `basic.return` if mandatory and no alternate route |
| Illustrative code | `404 NOT_FOUND` | `312 NO_ROUTE` |
| Channel | Closes | Stays open in normal behavior |
| `mandatory=true` | Does not fix error | Helps detect unroutable |
| Fix | Declare/use right exchange and **create a new channel** | Fix binding/routing key/queue or configure alternate exchange |
| Does broker replay old messages? | No | No |

**Publisher confirms** do not auto-create exchanges or bindings. With a missing exchange, do not assume you will receive a confirm NACK in the same way as other errors: the critical result is **the channel is closed**. Unconfirmed publishes must be evaluated per message.

**Alternate exchange:** if an AE is configured on the main exchange and the AE routes to a queue, the `basic.return` result can differ because an alternate route exists. In the lab below, **no AE is declared** so `NO_ROUTE` can be observed clearly.

**First-part takeaway:** classify errors by *whether the exchange exists*, *whether the channel closed*, and *which AMQP frame the broker sent*, not merely by whether a message appeared in a queue.

## 6. Complete Java lab: observe channel close, then publish on a new channel

This exercise uses RabbitMQ Java Client 5.x, JDK 17+, and Maven. Two modes:

- **`missing`:** publish to an **undeclared** exchange with a random name, wait for `404`, try using the old channel, then create a new channel for a valid publish.
- **`unroutable`:** publish to a **declared** exchange with a routing key that has no binding, verify `basic.return` and that the channel stays open.

**Prerequisites:** a lab RabbitMQ on `127.0.0.1:5672` or an endpoint you control, a user with appropriate `configure`/`write`/`read` permissions on the vhost. Use only queues/exchanges prefixed with `lab.publish.`; do not run against production resources.

### 6.1 Project structure and dependencies

```text
rabbitmq-missing-exchange-lab/
├── pom.xml
└── src/main/java/demo/MissingExchangeLab.java
```

Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-missing-exchange-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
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
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The example uses `amqp-client` 5.25.0 to illustrate the API. Real applications should use a managed dependency version checked for compatibility with the RabbitMQ broker.

### 6.2 Source code `MissingExchangeLab.java`

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.AlreadyClosedException;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class MissingExchangeLab {

    private static final String EXISTING_EXCHANGE =
            "lab.publish.valid.exchange";
    private static final String VALID_QUEUE =
            "lab.publish.valid.queue";
    private static final String VALID_KEY =
            "lab.publish.ok";

    static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    static ConnectionFactory newFactory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(
                Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));
        factory.setRequestedHeartbeat(30);

        // Illustrative only: channel 404 error
        // is not "auto-fixed" by connection recovery.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        return factory;
    }

    static byte[] json(String eventId) {
        String body = """
                {"eventId":"%s",
                 "eventType":"lab.message.sent",
                 "schemaVersion":1}
                """.formatted(eventId);
        return body.getBytes(StandardCharsets.UTF_8);
    }

    static AMQP.BasicProperties properties(String eventId) {
        return new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2)
                .messageId(eventId)
                .build();
    }

    static void logShutdown(ShutdownSignalException signal) {
        System.err.println("hard=" + signal.isHardError()
                + ", byApplication="
                + signal.isInitiatedByApplication());

        Object reason = signal.getReason();
        if (reason instanceof AMQP.Channel.Close close) {
            System.err.println("Channel.Close code="
                    + close.getReplyCode()
                    + ", text=" + close.getReplyText());
        } else if (reason instanceof AMQP.Connection.Close close) {
            System.err.println("Connection.Close code="
                    + close.getReplyCode()
                    + ", text=" + close.getReplyText());
        } else {
            System.err.println("reason=" + reason);
        }
    }

    // Lab use only. New resources have dedicated prefixes.
    static void setupValidTopology(Channel channel) throws IOException {
        channel.exchangeDeclare(
                EXISTING_EXCHANGE,
                BuiltinExchangeType.DIRECT,
                true
        );
        channel.queueDeclare(
                VALID_QUEUE, true, false, false, null);
        channel.queueBind(
                VALID_QUEUE, EXISTING_EXCHANGE, VALID_KEY);
    }

    static void runMissing(Connection connection) throws Exception {
        String missingExchange = "lab.missing."
                + UUID.randomUUID().toString().replace("-", "");

        Channel broken = connection.createChannel();
        CountDownLatch shutdown = new CountDownLatch(1);

        broken.addShutdownListener(signal -> {
            System.err.println("[CHANNEL SHUTDOWN]");
            logShutdown(signal);
            shutdown.countDown();
        });

        System.out.println(
                "Publishing to absent exchange " + missingExchange);

        try {
            broken.basicPublish(
                    missingExchange,
                    "lab.key",
                    true, // mandatory does not save a missing exchange
                    properties("evt-missing-1"),
                    json("evt-missing-1")
            );
            System.out.println(
                    "basicPublish returned; not a broker confirmation");
        } catch (IOException | AlreadyClosedException error) {
            System.out.println(
                    "Publish call failed: " + error.getMessage());
        }

        if (!shutdown.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "No channel shutdown observed; inspect broker logs");
        }

        System.out.println("Broken channel open? " + broken.isOpen());
        System.out.println("Connection open? " + connection.isOpen());

        // Demonstrate that a closed channel cannot be reused.
        try {
            broken.basicPublish(
                    "", VALID_QUEUE, null, json("evt-second"));
            System.out.println(
                    "Unexpected: closed channel accepted publish");
        } catch (IOException | AlreadyClosedException expected) {
            System.out.println(
                    "Expected error on closed channel: "
                            + expected.getClass().getSimpleName());
        }

        // Proper recovery scope: create a NEW channel on the open
        // connection and declare proper exchange/queue/binding.
        try (Channel healthy = connection.createChannel()) {
            setupValidTopology(healthy);
            healthy.confirmSelect();

            String eventId = UUID.randomUUID().toString();
            healthy.basicPublish(
                    EXISTING_EXCHANGE,
                    VALID_KEY,
                    true,
                    properties(eventId),
                    json(eventId)
            );
            healthy.waitForConfirmsOrDie(5_000);

            System.out.println(
                    "NEW channel publish confirmed: " + eventId);
            System.out.println(
                    "New channel open? " + healthy.isOpen());
        }
    }

    static void runUnroutable(Connection connection) throws Exception {
        try (Channel channel = connection.createChannel()) {
            setupValidTopology(channel);

            String wrongRoutingKey = "lab.unmatched."
                    + UUID.randomUUID().toString().replace("-", "");

            AtomicBoolean seenReturn = new AtomicBoolean(false);
            CountDownLatch returnLatch = new CountDownLatch(1);

            channel.addReturnListener(reply -> {
                seenReturn.set(true);
                System.out.println("[BASIC.RETURN] code="
                        + reply.getReplyCode()
                        + ", text=" + reply.getReplyText()
                        + ", key=" + reply.getRoutingKey());
                returnLatch.countDown();
            });

            channel.addShutdownListener(signal -> {
                System.err.println("[UNEXPECTED CHANNEL SHUTDOWN]");
                logShutdown(signal);
            });

            channel.confirmSelect();
            String eventId = UUID.randomUUID().toString();
            channel.basicPublish(
                    EXISTING_EXCHANGE,
                    wrongRoutingKey,
                    true,
                    properties(eventId),
                    json(eventId)
            );

            channel.waitForConfirmsOrDie(5_000);
            returnLatch.await(3, TimeUnit.SECONDS);

            System.out.println("Return seen? " + seenReturn.get());
            System.out.println(
                    "Confirm received, but no queue matched this key");
            System.out.println("Channel open? " + channel.isOpen());
            System.out.println(
                    "Connection open? " + connection.isOpen());
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1
                || (!args[0].equals("missing")
                && !args[0].equals("unroutable"))) {
            System.out.println(
                    "Usage: MissingExchangeLab missing|unroutable");
            return;
        }

        try (Connection connection =
                     newFactory().newConnection("missing-exchange-lab")) {
            connection.addShutdownListener(signal ->
                    System.out.println(
                            "[CONNECTION SHUTDOWN] "
                                    + signal.getMessage()));

            if (args[0].equals("missing")) {
                runMissing(connection);
            } else {
                runUnroutable(connection);
            }
        }
    }
}
```

### 6.3 Things to observe in the code

- `missingExchange` is randomly generated. **There is no `exchangeDeclare`** for this name, so the broker reports a missing exchange in a normal lab environment.
- `broken.addShutdownListener` is registered **before publishing**. `CountDownLatch` waits for the asynchronous callback rather than guessing with a sleep.
- `isHardError=false`, `AMQP.Channel.Close` with `404`, and `broken.isOpen=false` confirm a **channel-level protocol exception**.
- `connection.isOpen` can remain `true` even though the channel just closed, so there is no need to close the entire connection to recover from an individual channel error.
- Attempting a second publish on `broken` is rejected; the old channel does not self-revive.
- `healthy` is a **new** channel. The program declares a real `direct` exchange, durable queue, and binding; then enables publisher confirms and sends a message with `messageId`.
- `runUnroutable` uses an existing exchange; the randomly generated routing key does not match the `lab.publish.ok` binding, so `mandatory=true` asks the broker to emit `basic.return` in the demo topology.
- `waitForConfirmsOrDie` does not replace `basic.return`. An unroutable publish can still get a confirm ACK.

**Illustration limit:** the code processes one publish at a time on a channel; applications with many publishers/outstanding messages must correlate confirms/returns by **publish sequence number and message ID**. Avoid sharing a single `AtomicBoolean` across concurrent publishes.

### 6.4 Account configuration and running

The example defaults to connecting to `127.0.0.1:5672`, vhost `/`, with user `guest`. User `guest` is usually restricted to loopback logins; for remote brokers, use a dedicated account.

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

In production applications, use a secret manager, TLS, and least-privilege accounts rather than passwords in source code.

From the directory containing `pom.xml`, run:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.MissingExchangeLab -Dexec.args=missing

mvn -q compile exec:java -Dexec.mainClass=demo.MissingExchangeLab -Dexec.args=unroutable
```

On PowerShell, quote the Maven arguments:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.MissingExchangeLab" "-Dexec.args=missing"

mvn -q compile exec:java "-Dexec.mainClass=demo.MissingExchangeLab" "-Dexec.args=unroutable"
```

### 6.5 Expected output for both modes

**Mode `missing`** — illustrative log, stdout/stderr ordering may differ:

```text
Publishing to absent exchange lab.missing.f47c...
basicPublish returned; not a broker confirmation
[CHANNEL SHUTDOWN]
hard=false, byApplication=false
Channel.Close code=404, text=NOT_FOUND - no exchange ...
Broken channel open? false
Connection open? true
Expected error on closed channel: AlreadyClosedException
NEW channel publish confirmed: d68e...
New channel open? true
```

**Mode `unroutable`** — no alternate exchange/binding receives the random key:

```text
[BASIC.RETURN] code=312, text=NO_ROUTE, key=lab.unmatched.5e2c...
Return seen? true
Confirm received, but no queue matched this key
Channel open? true
Connection open? true
```

`312 NO_ROUTE` from **`basic.return`** is a different outcome from `404 NOT_FOUND` from **`channel.close`**. Do not lump both into the same "publish failed" bucket without preserving the cause.

### 6.6 If you receive `406` when running `setupValidTopology`

This indicates `lab.publish.valid.exchange` or `lab.publish.valid.queue` may already exist with **incompatible attributes**. Do not automatically delete existing resources. Change both lab names to a distinct set in code (and the routing key if needed), or coordinate with the topology owner. Re-run on a new channel after fixing the cause.

**Lab takeaway:** you can demonstrate the consequence of a missing exchange using only the Java client and callbacks, without restarting the broker, deleting production queues, or interfering with cluster state.

## 7. Observing via Management UI, CLI, and HTTP API

### 7.1 What can the Management UI show?

If the RabbitMQ Management Plugin is enabled, open `http://127.0.0.1:15672` and select the right vhost:

- **Exchanges:** the `lab.missing.<uuid>` exchange generated in the error branch **does not appear**, because the code never declared it.
- **Exchanges:** `lab.publish.valid.exchange` appears after the demo creates the topology, type **direct**, durable.
- **Queues and Streams:** queue `lab.publish.valid.queue` has a binding from the valid exchange with routing key `lab.publish.ok`. After a successful publish on the new channel, if the queue was previously empty with no consumer, you can see `Ready=1, Unacked=0`.
- **Connections/Channels:** while the app remains open, the connection may still show even though the channel that hit `404` has disappeared from the channels list.

**Do not rely solely on the UI:** a channel can disappear for many other reasons (client-initiated close, network fault, channel protocol error). Only the `ShutdownListener` log with reply code identifies the exact cause.

Additionally, the Management UI typically offers a publish action on **an existing exchange's page**. If you navigate directly to the URL of a non-existent exchange and get an HTTP 404, that is **not** evidence of AMQP `channel.close(404)`. To observe the error in this lesson, you must issue an **AMQP `basic.publish`** command like the Java snippet.

### 7.2 CLI on the RabbitMQ node

```bash
rabbitmqctl list_exchanges -p / name type durable

rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

If the broker is in a Docker container named `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p / name type durable

docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

Note: `list_exchanges` and `list_queues` have **different column structures**. After running `missing` successfully, look for `lab.publish.valid.exchange` in the exchange list and `lab.publish.valid.queue` in the queue list; `lab.missing.<uuid>` will not be in the exchange list.

If the queue already had old lab data or an active consumer, the Ready count may differ from 1. Do not purge data just because metrics do not match expectations; check publish history, consumers, and vhost first.

### 7.3 Management HTTP API

Example reading an exchange and queue via the HTTP API on Management port `15672`. Vhost `/` is URL-encoded as `%2F` in the path:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/exchanges/%2F/lab.publish.valid.exchange"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.publish.valid.queue"
```

An HTTP `404` when GETting metadata for a non-existent exchange is just a **Management HTTP API response code**, not the AMQP frame received by the Java publisher. Similarly, `401` or `403` from the API can indicate authentication/authorization issues rather than the exchange vanishing on its own.

**Do not put passwords in URLs, logs, or command lines saved in shell history.** Use a properly scoped lab account and HTTPS/VPN/allowlists when accessing outside localhost.

### 7.4 Broker logs and app logs

When investigating, correlate information from:

| Source | Useful data fields |
|---|---|
| App publisher | Exchange name, routing key, vhost, message ID, confirm status, shutdown signal |
| `ShutdownSignalException` | `isHardError`, `isInitiatedByApplication`, `replyCode`, `replyText` |
| Broker log | Protocol exception, client connection, vhost, missing exchange name |
| Management UI/API | Whether exchange exists, type and bindings, channel/connection count |
| Queue metrics | Ready, Unacked, consumer count, publish/deliver/ack rates |
| Monitoring | Rate of `404` channel closes, `NO_ROUTE` returns, outstanding confirms |

## 8. Real-world causes of a non-existent exchange

| Cause | Signs | How to check/fix |
|---|---|---|
| **Misspelled exchange name** | Producer uses `order.event` instead of `orders.events` | Use contracts/constants, review config, test exchange names. |
| **Wrong vhost** | Exchange exists in `/staging` vhost, but client connects to `/` | Cross-check `ConnectionFactory.setVirtualHost`, URL, permissions, and UI. |
| **Topology deployment incomplete** | New producer version runs before exchange creation step | Create exchanges/bindings before enabling publish, add readiness checks. |
| **Exchange deleted while app is running** | Earlier publishes worked fine; after a change, `404` starts appearing | Audit admin/IaC actions and restore via topology owner. |
| **Spring RabbitAdmin did not declare** | Exchange bean missing, admin did not run, or lacks permissions | Verify bean/declaration lifecycle, account, and logs. |
| **Exchange renamed during migration** | New producer uses `events.v2` before `events.v2` is created on broker | Ordered rollout and topology verification per environment. |
| **Prior exchange declaration failed** | Logs show `406 PRECONDITION_FAILED` or `403 ACCESS_REFUSED` | Fix type/arguments or permissions, then create another channel to retry. |
| **Wrong cluster/environment endpoint** | Exchange is in cluster A, but app points to cluster B | Cross-check host/port, TLS, vhost, and permissions; never test against production. |

### 8.1 Is `exchangeDeclarePassive` a safe check?

The Java Client supports passive declaration:

```java
channel.exchangeDeclarePassive("orders.events");
```

If the exchange **exists**, the broker confirms without creating anything. If the exchange **does not exist**, `exchangeDeclarePassive` itself triggers `404 NOT_FOUND` and closes **the channel used for the check**.

Therefore:

- When using passive preflight checks, consider **a dedicated channel for checking**, not sharing the publisher channel with outstanding messages.
- Do not rely on a preflight check to assume a subsequent publish is guaranteed safe: the exchange could be deleted **between check and publish** (race condition).
- Producers still need to handle asynchronous channel shutdowns in practice; preflight does not replace confirms, returns, and retry policies.

### 8.2 Is missing permission the same as a missing exchange?

No. A user lacking `write` permission on an exchange will encounter **ACCESS_REFUSED** or corresponding rejection behavior. That is an **authorization** problem, not always `404`. Read the reply code and broker logs, fix permissions per vhost/resource; repeated reconnecting or renaming the exchange will not solve a permission error.

## 9. Proper recovery after a channel shutdown

### 9.1 Decision tree

```mermaid
flowchart TD
    A["Publish error / Channel shutdown"] --> B{"AMQP Channel.Close 404\nafter publishing to missing exchange?"}
    B -->|"No"| X["Classify other error: connection,\npermission, topology, runtime"]
    B -->|"Yes"| C["Stop using the old channel"]
    C --> D{"Cause of missing exchange?"}
    D -->|"Wrong name/vhost"| E["Fix configuration or contract"]
    D -->|"Topology not deployed yet"| F["Owner bootstrap/IaC declares properly"]
    D -->|"Deleted unintentionally"| G["Investigate and restore in controlled manner"]
    E --> H["Create a NEW channel"]
    F --> H
    G --> H
    H --> I["Verify exchange + binding + permissions"]
    I --> J["Publish with confirms/returns,\nidempotent retry if needed"]
```

### 9.2 Handling steps in the application

1. **Stop using the failed channel:** keep the shutdown signal for analysis. Do not return a broken channel to a shared pool.
2. **Distinguish scope:** if the connection is still open, open a new channel from it; if the connection also closed, delegate connection recovery to a clearly responsible layer.
3. **Fix the actual root cause:** typo, wrong vhost, undeclared or deleted topology, missing permissions.
4. **Respect topology ownership:** do not automatically create arbitrary exchanges if architecture assigns management to IaC/RabbitAdmin/bootstrapping.
5. **Verify exchange type/attributes**, queues/bindings, and vhost namespace; avoid using an exchange of the right name but wrong type.
6. **Republish on the new channel** per retry policy, using confirms and `mandatory` when destination-queue visibility is needed.
7. **Track unconfirmed messages:** do not lose data in the outbox, nor blindly resend messages that already received positive confirms.
8. **Backoff and retry limits:** static configuration errors must not create reconnect/channel-create loops running thousands of times per second.

### 9.3 Does automatic recovery help?

The RabbitMQ Java Client has automatic **connection recovery** and topology recovery to handle certain network or connection failures. However, publishing to a non-existent exchange is a **channel-level protocol exception** while the connection may remain healthy:

- Automatic connection recovery does not auto-recover a channel closed due to `404`.
- The broker does not auto-create the missing exchange.
- If a framework manages the connection/channel pool, let the framework manage lifecycle, but fix topology before retrying messages.

### 9.4 Which messages need to be resent?

| State | Handling direction |
|---|---|
| Publish to missing exchange clearly hit `404` | Message **was not routed through that exchange** on that attempt. Only resend after fixing topology on a new channel. |
| Other publishes already got **confirm ACK** | Do not retry blindly; combine with return/route checks and app contract. |
| Other publishes still **unconfirmed** when channel closed | Outcome may be unknown; use stable event ID, keep outstanding records, policy-based retry, and consumer idempotency. |
| Confirm timeout or connection lost during send | Do not conclude with certainty that the message was lost; avoid resending with a new ID. |
| Consumer committed but lost connection before ACK | Message may be redelivered; consumer needs idempotency by `eventId`/`messageId`. |

For high reliability requirements, use a **transactional outbox**: persist the event to emit in the same DB transaction, then let a worker publish with confirms; on failure, the outbox retains state for retries. Consumers must still tolerate duplicate messages.

## 10. Spring AMQP: how do equivalent errors surface?

In Spring Boot, `RabbitTemplate` and `CachingConnectionFactory` typically own channel lifecycles. How exceptions/callbacks are exposed may differ from raw Java Client, but RabbitMQ **does not change protocol rules**: publishing to a non-existent exchange causes `channel.close(404)`.

### 10.1 Publisher sending to a configured exchange

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public SpringOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send() {
        String json = """
                {"eventId":"evt-1001",
                 "eventType":"order.created","schemaVersion":1}
                """;

        MessageProperties properties = new MessageProperties();
        properties.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding("UTF-8");
        properties.setMessageId("evt-1001");

        rabbitTemplate.send(
                "orders.events",  // must exist in vhost
                "order.created",
                new Message(
                        json.getBytes(StandardCharsets.UTF_8),
                        properties));
    }
}
```

If `orders.events` does not exist, the broker may close the channel after the client sends the command. `send()` returning without seeing an exception **does not** prove publish success. Configure publisher confirms/returns properly and monitor channel errors in logs/metrics.

### 10.2 Confirm callback and returns callback

Conceptual configuration snippet:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

CachingConnectionFactory factory =
        new CachingConnectionFactory("127.0.0.1");
factory.setUsername("lab-admin");
factory.setPassword(System.getenv("RABBITMQ_PASS"));

factory.setPublisherConfirmType(
        CachingConnectionFactory.ConfirmType.CORRELATED);
factory.setPublisherReturns(true);

RabbitTemplate template = new RabbitTemplate(factory);
template.setMandatory(true);

template.setReturnsCallback(returned ->
        System.err.println("Unroutable routingKey: "
                + returned.getRoutingKey()));

template.setConfirmCallback((correlation, ack, cause) ->
        System.out.println(
                "Publisher confirm ack=" + ack
                        + ", cause=" + cause));
```

In real applications, register callbacks/`CorrelationData` in managed bean/connection factory configurations, handle timeouts, and correlate outcomes per publish. Do not hardcode credentials, and do not use a single callback to deduce full end-to-end status.

**Two limitations to remember:**

- `ReturnsCallback` signals **unroutable messages** on a valid exchange (subject to mandatory and alternate exchange). It **does not replace** monitoring `channel.close(404)`.
- `ConfirmCallback` concerns broker confirmation, **not consumer ACK** or downstream transaction commits.

### 10.3 `RabbitAdmin` can auto-declare exchanges

If the application registers a topology bean such as:

```java
@Bean
public TopicExchange orderEventsExchange() {
    return new TopicExchange("orders.events", true, false);
}
```

and `RabbitAdmin` is properly configured, Spring can auto-declare the exchange upon connecting. However, the presence of the bean in source code **does not automatically guarantee the exchange is declared in every environment**: it also depends on bean loading, `RabbitAdmin` lifecycle, `configure` permissions, deployment ordering, and broker health.

In multi-service systems, specify clearly **who owns topology declarations** (IaC, bootstrap job, or Spring Admin), then deploy exchanges/queues/bindings before producers start publishing. Do not rely on another app "having happened to create" the exchange in development.

### 10.4 Do not use Spring to mask configuration errors

When a `404` channel close occurs:

- Log exchange, vhost, deployment config, and message ID.
- Stop tight retries; inspect topology and permissions.
- Do not instantiate hundreds of `CachingConnectionFactory`/`RabbitTemplate` instances.
- Use retry templates/advice with backoff for transient errors and clear stop conditions.
- Maintain replay/outbox capability and check consumer deduplication.

## 11. Testing and monitoring before deployment

### 11.1 Integration test checklist

| Item | Expectation |
|---|---|
| Missing exchange | Channel receives `404 NOT_FOUND` shutdown. |
| Connection | Remains open if there is no separate connection error. |
| Old channel | No longer used for further publishing. |
| New channel | Can be created after fixing the root cause. |
| Exchange type | Declared with right `direct`/`topic`/`fanout` per contract. |
| Binding | Appropriate destination queue exists for valid publishes. |
| Unroutable | With `mandatory=true` and no AE, receives `basic.return` while channel stays open. |
| Publisher confirm | Tracked separately from returns and shutdowns. |
| Retry | Stable event ID, backoff, no infinite loops on broken channels. |
| Spring AMQP | Verify `RabbitAdmin`/topology lifecycle, publisher callbacks, connection factory state. |
| Observability | Logs/metrics distinguish `404 channel close` from `NO_ROUTE basic.return`. |
| Security | Right vhost, least-privilege account, no secrets in logs. |

### 11.2 Recommended observability metrics

- `rabbitmq_publisher_channel_shutdown_total`, grouped by error code `404`/`406`/`403` and service.
- Count of `NO_ROUTE` publisher returns and count of outstanding confirms.
- Confirm ACK/NACK/timeout rates and latency.
- Exchange existence/deployment checks, publish failures per release.
- Queue Ready/Unacked, consumer count, DLQ depth, and message latency.
- Spikes in channel creations/closes (sign of a retry loop).
- Broker memory/disk alarms and connection/blocking signals under high load.

Do not place routing keys containing PII, passwords, or sensitive raw payloads into high-cardinality metric labels. Use bounded labels and place event IDs in traces under proper retention rules.

### 11.3 If multiple publishers report `404` simultaneously

1. Identify the exchange/vhost and first occurrence timestamp.
2. Check recent deployments or migrations for exchange name changes.
3. Verify the exchange actually exists with the right type, bindings, and permissions.
4. Throttle retries/channel churn to avoid overloading the broker.
5. Restore topology via its owner and test a single publish with confirms/returns.
6. Reconcile the outbox and unconfirmed events; replay with idempotency.
7. Watch subscriber queues actually receiving events after the fix.

## 12. Common misconceptions

| Misconception | Why it is wrong | Correct approach |
|---|---|---|
| "`basicPublish` threw no error, so it succeeded." | Publish is asynchronous; the broker may close the channel afterward. | Track shutdowns and confirms. |
| "Enabling `mandatory` makes the broker create missing exchanges." | Mandatory only assists unroutable routing, never declaring exchanges. | Ensure the exchange exists before publishing. |
| "Missing exchange and missing binding are the same error." | One causes `channel.close(404)`, the other can cause `basic.return(NO_ROUTE)`. | Distinguish by AMQP frame and channel state. |
| "Every publish error is fixed by reconnecting the whole connection." | Channel-level exceptions may be unrelated to connection health. | Replace the channel, fix topology. |
| "Retrying on the old channel is enough." | The channel is permanently closed by lifecycle. | Create a new channel. |
| "Automatic recovery fixes missing exchanges." | Connection recovery does not provision new out-of-contract topology. | Bootstrap/declare proper resources. |
| "Redeclaring an exchange with any type is fine." | Incompatible types can trigger `406` and close the channel. | Keep type/arguments faithful to contract. |
| "HTTP 404 from Management API is AMQP `404`." | Different protocols and operations. | Read the shutdown reason at the Java publisher. |
| "Creating the exchange after the error replays old messages." | Non-existent exchanges have no backlog. | Republish from outbox/source after fixing. |
| "Confirm ACK is consumer ACK." | One is from broker, one is from consumer; different layers. | Design confirms, consumer acks, and idempotency together. |
| "Confirm timeout definitely means message lost." | Outcome may be unknown. | Retry with stable message ID and consumer deduplication. |

## 13. Practical exercises and acceptance

### Exercise A — Record both types of responses

On a lab broker, run `MissingExchangeLab missing` and `MissingExchangeLab unroutable`, and fill in:

| Observation | Missing exchange | Existing-but-unroutable |
|---|---|---|
| Exchange existed before publish? | No | Yes |
| `Channel.Close 404`? | Yes | Not from unmatched routing key |
| `basic.return NO_ROUTE`? | Not the primary signal | Yes when mandatory and no AE |
| Channel still open? | No | Yes |
| Connection still open? | Possibly yes | Possibly yes |
| Message in matching-key queue? | No via missing exchange | No via wrong key |
| Fix direction | Declare/use right exchange + new channel | Fix binding/key or AE |

### Exercise B — Two channels on one connection

Write a program creating two channels on the same connection:

```java
try (Connection connection = factory.newConnection()) {
    Channel first = connection.createChannel();
    Channel second = connection.createChannel();

    // first publishes to missing exchange → first gets 404 and closes.
    // second uses valid exchange → can still publish.
}
```

Explain why the error on `first` does not necessarily affect `second`. Include connection and channel shutdown listener logs for practical verification.

### Exercise C — Wrong vhost

In two lab vhosts `/lab-a` and `/lab-b` (if granted permissions), declare an exchange only in `/lab-a`, then configure the publisher to use `/lab-b` and publish to the same exchange name.

**Prediction:** the exchange exists in the UI under `/lab-a`, yet the publisher targeting `/lab-b` still gets `404 NOT_FOUND`; exchange names are scoped per **vhost**, not shared across vhosts.

Do not create/delete production vhosts for this exercise.

### Report template

```text
Execution date:
Broker / vhost:
Non-existent exchange:
Valid exchange:
Routing key:
Channel before publish:
Shutdown signal:
  isHardError:
  isInitiatedByApplication:
  replyCode:
  replyText:
Connection still open after 404?:
Next call on old channel:
Can the new channel publish?:
Publisher confirm:
Basic.return code/text:
Ready / Unacked / Total on lab queue:
Management UI / CLI / log evidence:
Conclusion PASS / FAIL:
```

## 14. Knowledge self-check

1. Is publishing to a non-existent exchange a channel-level or connection-level error?
2. What reply code does the broker typically return?
3. Why can the connection stay open when the channel has closed?
4. Why does `basicPublish` sometimes return before shutdown occurs?
5. Can `basicPublish` be called again on a channel that received `404`?
6. Does an exchange declared **after** a failed publish automatically receive old messages?
7. Does `mandatory=true` help detect a missing exchange or an unroutable message?
8. How do `basic.return(NO_ROUTE)` and `channel.close(NOT_FOUND)` differ?
9. What does confirm ACK in an unroutable case prove, and what does it not prove?
10. Why should automatic connection recovery not be treated as a cure-all for channel errors?
11. What consequence can `exchangeDeclarePassive` on a missing exchange cause?
12. Why must you check **vhost** in addition to exchange name?
13. Declaring an exchange with the same name but a different type can cause which error code?
14. How should unconfirmed publish states be handled when a channel dies?
15. Which Spring AMQP component can auto-declare exchanges from topology beans?
16. When a consumer receives an already-processed event after a retry, what is used to prevent duplicate side effects?
17. Why do RabbitMQ quorum queues or clustering not turn a missing-exchange error into a missing-binding error?
18. Which fields should be logged to investigate a `404` error without exposing sensitive information?

**Suggested answers:** (1) Channel. (2) `404 NOT_FOUND`. (3) AMQP multiplexes multiple channels over one connection, and channel errors are scoped individually. (4) Publish is sent asynchronously; the broker responds with an error afterward. (5) No. (6) No. (7) Unroutable on a valid exchange. (8) Return signals unrouted; channel close is a protocol exception. (9) Broker handled the publish, does not guarantee queue/consumer receipt. (10) Connection recovery does not fix wrong topology. (11) `404` and closes the checking channel. (12) Exchanges are partitioned by vhost. (13) `406 PRECONDITION_FAILED`. (14) Retain message ID, track confirms, and retry with idempotency. (15) `RabbitAdmin`. (16) Event ID and transactional/idempotent inbox. (17) Exchange existence is a routing prerequisite before queues. (18) Exchange, vhost, sanitized valid routing key, replyCode, application version, timestamp, message ID.

## 15. References

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — publishing, channel-level protocol exceptions, shutdown listeners, and automatic recovery.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges) — exchange lifecycle, exchange types, bindings, and alternate exchanges.
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — publisher, exchange, routing, and queues.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — publisher confirms, outstanding messages, and consumer ACKs.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — channel/connection errors, retries, and delivery guarantees.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue metrics, connections/channels, and operations.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control) — vhosts, user permissions, and security.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, `RabbitAdmin`, confirms/returns, and connection factory.

> **Remember:** **publishing to a non-existent exchange → RabbitMQ sends `channel.close(404 NOT_FOUND)` and the old channel cannot be reused**. Do not confuse this with an existing exchange that is **unroutable**, where `basic.return(NO_ROUTE)` can report no destination queue while the channel stays open. Fix the topology/vhost and **create a new channel**, then publish with confirms/returns and controlled retries/idempotency.
