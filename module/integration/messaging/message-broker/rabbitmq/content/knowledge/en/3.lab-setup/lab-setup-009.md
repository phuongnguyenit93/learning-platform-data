# Sending and Receiving Your First Message and Observing Queue Counts

> **Chapter:** Lab Environment  
> **Lab:** Sending and Receiving Your First Message and Observing Queue Counts  
> **Module Scope:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ; practicing exchanges, queues, bindings, routing, sending/receiving via Java or Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and operations.

## 1. Objectives and Deliverables

After this lesson, you will be able to:

1. Create a test queue and send your first message via the **default exchange**.
2. Receive a message using the Management UI or RabbitMQ Java Client, inspecting its payload and metadata.
3. Track the three metrics **Ready**, **Unacked**, and **Total**, explaining why they change during send, delivery, and processing acknowledgement.
4. Practice **manual acknowledgement**: hold an unacked delivery to observe `messages_unacknowledged = 1`, then ACK it so the count drops to 0.
5. Distinguish a message sitting in the queue from a message delivered to a consumer, and understand conditions that can trigger **redelivery**.
6. Record results using the Management UI, HTTP API, or `rabbitmqctl` for cross-verification instead of relying solely on application console logs.

**Acceptance criteria:** start with an empty test queue; observe the sequence `Ready=0, Unacked=0` → `Ready=1, Unacked=0` → `Ready=0, Unacked=1` → `Ready=0, Unacked=0`, while confirming the received payload matches what was sent. These counts represent **current backlog**, not cumulative historical message counts.

## 2. Environment Preparation

This lesson assumes you already have:

- RabbitMQ running with an AMQP 0-9-1 listener available at `127.0.0.1:5672` (or the host/port provided by your environment).
- The Management Plugin enabled and the Management UI accessible at `http://127.0.0.1:15672` (or the corresponding URL).
- An account with **configure**, **write**, and **read** permissions on the test vhost, plus an appropriate tag to open the Management UI.
- If practicing Java: **JDK 17+** and **Maven 3.9+**, with access to download dependencies from your environment's Maven repository.
- If using Docker: know the running container name; examples below use `rabbitmq-lab`.

Examples use the default `/` vhost and queue `lab.first-message.q`. If using a different vhost, update it consistently across the UI, Java, API, and CLI. **Never use a live service's queue name** to test receiving, ACKing, or deleting messages.

### Quick Check Before Starting

On the machine running RabbitMQ:

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -s listeners
```

If the broker runs in Docker:

```bash
docker exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lab rabbitmq-diagnostics -q check_running
docker exec rabbitmq-lab rabbitmq-diagnostics -s listeners
```

Look for the AMQP listener on `5672` and the Management HTTP listener on `15672` (or your configured ports).

**Account note:** RabbitMQ's default `guest` user typically allows loopback connections only. If your lab container was created with `RABBITMQ_DEFAULT_USER=lab-admin`, use that account when signing in to the Management UI and configuring Java. Never use shared admin accounts or production passwords in examples.

## 3. Understanding a Message's Journey

In AMQP 0-9-1, publishers do not place messages directly into a queue. A publisher sends to an **exchange** along with a **routing key**; the exchange routes based on **bindings** into matching queues. A consumer retrieves messages from a queue and, in manual acknowledgement mode, sends an ACK after processing succeeds.

```mermaid
flowchart LR
    P["Publisher\nJava or Management UI"] -->|"basic.publish\nexchange='', routingKey=lab.first-message.q"| E{"Default exchange\ndirect type"}
    E -->|"Auto binding\nkey = queue name"| Q[("lab.first-message.q")]
    Q -->|"basic.get / basic.deliver"| C["Consumer"]
    C -.->|"basic.ack\nafter processing"| Q
```

In this lesson we use the **default exchange**, named with an empty string `""`. RabbitMQ automatically binds every queue to this exchange using the queue's name as the routing key. Thus:

```java
channel.basicPublish("", "lab.first-message.q", null, body);
```

routes the message into `lab.first-message.q` provided the queue exists and publish permissions allow it. Later lessons introduce custom topic/direct/fanout exchanges and multiple bindings.

### Three Metrics to Watch

| UI Metric | Typical Name in HTTP API and CLI | Meaning |
|---|---|---|
| **Ready** | `messages_ready` | Messages ready to be delivered to consumers, not currently awaiting ACK. |
| **Unacked** | `messages_unacknowledged` | Messages delivered to a consumer that has not yet finished ACKing/NACKing them. |
| **Total** | `messages` | Total messages currently tracked in the queue: usually `Ready + Unacked` at the sampling instant. |

Do not confuse **Total** with the all-time cumulative count of published messages. Once a message is ACKed, it leaves the queue and `Total` decreases. Publish/deliver/ack rate charts in the Management UI reflect **rates**, which are separate from backlog counters.

### Expected State Transitions in This Lab

| Moment | Ready | Unacked | Total | Explanation |
|---|---:|---:|---:|---|
| Fresh empty queue | 0 | 0 | 0 | No messages present. |
| 1 message published, no consumer yet | 1 | 0 | 1 | Message is waiting to be consumed. |
| Consumer fetches with `autoAck=false`, before ACK | 0 | 1 | 1 | Message is *in-flight*; processing not yet confirmed. |
| Consumer sends `basic.ack` | 0 | 0 | 0 | Broker releases delivery; message leaves queue. |

This table assumes **only one message**, **no other consumers**, **no TTL/overflow policies**, and observing a single queue. The Management UI and HTTP API refresh stats periodically, so they may lag a couple of seconds behind application actions. Under concurrent load, values can change too fast to observe intermediate states.

## 4. Part A — Sending and Receiving Your First Message in the Management UI

This part requires no Java code. It helps you learn the UI and quickly test a message's path.

### A1. Create a Test Queue

1. Open `http://127.0.0.1:15672` and log in with your lab account.
2. Go to **Queues and Streams** (some UI versions display **Queues**) and click **Add a new queue**.
3. Set **Virtual host** to `/` and **Name** to `lab.first-message.q`.
4. Select **Type: Classic** if offered; set **Durable: true**, **Auto delete: false**, and leave advanced arguments at defaults.
5. Click to create the queue and open its details page.

If a queue with that name already exists, **inspect its settings and existing messages before using it**. To get clean single-message results, use an empty test queue or a different lab queue name consistently across all examples. Never purge/delete a queue holding data you need to keep.

On the new queue page, expect:

```text
Queue: lab.first-message.q
Ready:   0
Unacked: 0
Total:   0
Consumers: 0
```

### A2. Publish One Message

Two common UI paths exist depending on version:

- Go to **Exchanges** → select **(AMQP default)** (empty string `""`) → expand **Publish message**.
- If the queue page offers a direct publish panel, you can use it; the Management UI still routes through the exchange.

Fill in:

| Field | Value |
|---|---|
| Exchange | Default exchange (`""`) |
| Routing key | `lab.first-message.q` |
| Payload | `Hello RabbitMQ! Message 001` |
| Payload encoding | `string` if prompted |
| Delivery mode | `2 / persistent` if offered |
| Other properties/headers | Leave at defaults |

Click **Publish message** once. Once the UI shows success, go to the queue details page and refresh stats.

**Expected observation:** `Ready=1, Unacked=0, Total=1`. On the open queue page, the message rate line may spike briefly and return to 0; that does not mean the waiting message disappeared.

> "Publish succeeded" in the Management UI only describes the send action. To prove the message reached the right queue, inspect the queue state or verify routing/bindings.

### A3. Retrieve the Message from the UI

On the queue page, open **Get messages**. Request **1 message**; here, select **ack** mode (fetch and acknowledge/remove from queue), not requeue, so the message is consumed. Exact labels vary by Management UI version.

Click **Get Message(s)** and verify:

```text
Payload: Hello RabbitMQ! Message 001
Routing key: lab.first-message.q
Exchange: (default exchange, empty name)
```

After fetching with ACK and letting stats refresh, the queue returns to `Ready=0, Unacked=0, Total=0`.

**Key insight:** the UI's "Get messages" action can **fetch and ACK almost instantaneously**, so you rarely catch `Unacked=1`. Part B in Java intentionally pauses before ACKing so you can observe that state. Management HTTP API/UI Get messages is strictly for manual testing, never as a substitute for application consumers under real traffic.

## 5. Part B — Java Client: Send, Receive, and Pause Before ACK

In this part, you write a Java program with two modes:

- `send`: declares the queue if missing, publishes **exactly one** message, and waits for a publisher confirm.
- `receive`: fetches one message via `basicGet(..., false)`, **waits for Enter** while the message remains Unacked, and then sends `basicAck`.

Using a single `basicGet` to illustrate states is an intentional choice for this lab. Continuous-processing applications use `basicConsume` or Spring AMQP's `@RabbitListener` instead of polling with `basicGet`.

### B1. Create a Small Java Project Structure

In a directory of your choice, set up:

```text
rabbitmq-first-message/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── FirstMessageLab.java
```

Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-first-message</artifactId>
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

We use RabbitMQ Java Client 5.x for easy execution on JDK 17. In real projects, use your project-controlled version, verify broker compatibility, and update dependencies per your team's policy.

### B2. Write the Java Program

Contents of `src/main/java/demo/FirstMessageLab.java`:

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class FirstMessageLab {
    private static final String QUEUE = "lab.first-message.q";

    private static String config(String key, String fallback) {
        String value = System.getenv(key);
        return (value == null || value.isBlank()) ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            System.err.println("Usage: FirstMessageLab send|receive");
            System.exit(2);
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(config("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(config("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(config("RABBITMQ_VHOST", "/"));
        factory.setUsername(config("RABBITMQ_USER", "guest"));
        factory.setPassword(config("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Declare queue if missing; name/attributes must match
            // any queue of the same name created in the Management UI.
            channel.queueDeclare(QUEUE, true, false, false, null);

            if ("send".equals(args[0])) {
                sendOne(channel);
            } else {
                receiveOneAndWaitForAck(channel);
            }
        }
    }

    private static void sendOne(Channel channel) throws Exception {
        String text = "Hello RabbitMQ! Message 001";
        byte[] body = text.getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                .contentType("text/plain")
                .contentEncoding("UTF-8")
                .deliveryMode(2) // persistent message
                .messageId(UUID.randomUUID().toString())
                .build();

        channel.confirmSelect();
        channel.basicPublish("", QUEUE, properties, body);
        channel.waitForConfirmsOrDie(5_000);

        System.out.println("Published: " + text);
        System.out.println("Broker confirmed publish. Queue: " + QUEUE);
    }

    private static void receiveOneAndWaitForAck(Channel channel)
            throws Exception {

        // false = manual acknowledgement.
        GetResponse response = channel.basicGet(QUEUE, false);

        if (response == null) {
            System.out.println("Queue empty: nothing to receive.");
            return;
        }

        long tag = response.getEnvelope().getDeliveryTag();
        String text = new String(
                response.getBody(), StandardCharsets.UTF_8);

        System.out.println("Received: " + text);
        System.out.println("Redelivered: " +
                response.getEnvelope().isRedeliver());
        System.out.println("Message currently UNACKED.");
        System.out.println("Observe Ready/Unacked/Total in UI now.");
        System.out.println("Press Enter to ACK the message...");
        System.in.read();

        // ACK on the same channel that received the delivery.
        channel.basicAck(tag, false);
        System.out.println("ACK sent. Message processing complete.");
    }
}
```

**Core calls explained:**

| Method | Purpose in the Lab |
|---|---|
| `queueDeclare(QUEUE, true, false, false, null)` | Declares a durable, non-exclusive, non-auto-delete queue with no custom arguments. |
| `confirmSelect()` | Enables publisher confirms on the sending channel. |
| `basicPublish("", QUEUE, properties, body)` | Sends the message to the default exchange with the queue name as routing key. |
| `waitForConfirmsOrDie(5_000)` | Waits up to 5 seconds for broker publish confirmation; does not mean a consumer processed it. |
| `basicGet(QUEUE, false)` | Fetches **one** message requiring manual ACK; it stays tracked until ACKed/NACKed or redelivered. |
| `getDeliveryTag()` | Retrieves the channel-scoped delivery tag. |
| `basicAck(tag, false)` | Confirms processing of the delivery; the broker removes it from Unacked. |

**Durability note:** a durable queue plus persistent message supports storage under the queue's mechanism; publisher confirms indicate the broker accepted the publish. This lab does not demonstrate hardware/cluster fault tolerance. High availability, quorum queues, and idempotent processing are covered elsewhere.

### B3. Configure Credentials

With a default local RabbitMQ instance, `guest/guest` may work. If you are using a Docker lab with user `lab-admin`, set environment variables before running:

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

Only enter credentials for your local lab account. For long-lived applications, use your environment's secret manager and TLS for remote traffic; never commit passwords into source code.

### B4. Send One Message

From the Maven project directory, open a first terminal and run:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.FirstMessageLab -Dexec.args=send
```

In PowerShell, wrap Maven properties in quotes if the shell parses `=` differently:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.FirstMessageLab" "-Dexec.args=send"
```

Expected output:

```text
Published: Hello RabbitMQ! Message 001
Broker confirmed publish. Queue: lab.first-message.q
```

Go to Management UI → **Queues and Streams** → `lab.first-message.q` and refresh stats. With no competing consumer:

```text
Ready:   1
Unacked: 0
Total:   1
```

If you ran Part A earlier and left the queue empty, you do not need to recreate it. If leftover messages remain, counts will be higher; use a fresh lab queue or clear old test messages appropriately before comparing with the table.

### B5. Receive the Message and Deliberately Delay ACK

Open a **second terminal** in the same Maven directory, keeping the first terminal and Management UI visible. Run:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.FirstMessageLab -Dexec.args=receive
```

Or in PowerShell:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.FirstMessageLab" "-Dexec.args=receive"
```

Expected output:

```text
Received: Hello RabbitMQ! Message 001
Redelivered: false
Message currently UNACKED.
Observe Ready/Unacked/Total in UI now.
Press Enter to ACK the message...
```

**Do not press Enter yet.** The program is holding a delivery fetched with `autoAck=false`. Switch to the Management UI, refresh the queue, and wait for stats to update:

```text
Ready:   0
Unacked: 1
Total:   1
```

At this instant, the message has left the ready pool, yet the broker **still tracks the delivery awaiting ACK**. Processing is not confirmed complete.

If you do not see `Unacked=1`, verify that only one receive session is open, the queue originally held one message, the program is paused at the Enter prompt, and Java's vhost matches the UI.

### B6. ACK and Confirm the Queue Is Empty

Return to the `receive` terminal and press **Enter**. Output:

```text
ACK sent. Message processing complete.
```

Once the UI updates:

```text
Ready:   0
Unacked: 0
Total:   0
```

Run `receive` again on the now-empty queue; it prints:

```text
Queue empty: nothing to receive.
```

This proves the message was retrieved and ACKed. Never rely solely on a program printing "Received" to conclude queue processing is finished.

## 6. Inspecting Without the UI: CLI and HTTP API

The UI is great for learning, whereas the CLI and API are helpful when dashboards lag or for automated evidence collection.

### 6.1 RabbitMQ CLI

On a natively installed node:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

With Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Example output row while Java is waiting to ACK:

```text
name                  messages_ready  messages_unacknowledged  messages  consumers
lab.first-message.q   0               1                        1         0
```

**Why is `consumers=0` even with an Unacked message?** Our Java example calls `basicGet` once and **does not register a long-lived consumer** via `basicConsume`. The message is still delivered and awaiting ACK, but `consumers` counts active subscriptions, not processes that just called `basicGet`.

In Windows PowerShell, run the equivalent single-line command; on native Windows, use `rabbitmqctl.bat` if needed per `PATH`.

### 6.2 Management Plugin HTTP API

The queue lives in vhost `/`. In HTTP API URLs, `/` must be URL-encoded as `%2F`:

```text
GET http://127.0.0.1:15672/api/queues/%2F/lab.first-message.q
```

Example prompting interactively for password:

```bash
curl -i --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.first-message.q"
```

Windows PowerShell:

```powershell
curl.exe -i --user lab-admin "http://127.0.0.1:15672/api/queues/%2F/lab.first-message.q"
```

Replace `lab-admin` with your Management UI user. A successful HTTP response returns `200 OK` and JSON describing the queue, including fields such as:

```json
{
  "name": "lab.first-message.q",
  "vhost": "/",
  "messages_ready": 0,
  "messages_unacknowledged": 1,
  "messages": 1,
  "consumers": 0
}
```

This shows **selected fields of interest**; the real API returns many more depending on configuration and version. API metrics may lag slightly behind the CLI and recent actions. If you get `401`/`403`, check your credentials and permissions rather than mistaking it for an empty queue.

### 6.3 Different Metrics Explained

- **Queue depth (`Ready`):** how many messages are waiting for delivery.
- **In-flight (`Unacked`):** how many deliveries have been sent to consumers but not yet acknowledged.
- **Consumers:** active subscriptions attached to the queue, not necessarily equal to connection count or `basicGet` calls.
- **Publish/Deliver/Ack rates:** messages per second over a sampling window, distinct from current state counters.
- **Publisher confirm:** broker confirmation to the publisher that a publish was accepted; **not** a consumer acknowledgement.

## 7. Experimenting with Redelivery When Unacked

This experiment demonstrates why real applications must be idempotent.

1. Ensure the queue is empty. Run `send` to publish one message.
2. Run `receive` and observe `Ready=0, Unacked=1`; **do not press Enter**.
3. Terminate the consumer process holding the message (e.g., Ctrl+C in that terminal), closing its connection/channel before ACKing.
4. Wait for the broker to detect the closed connection/channel; for an unacked delivery, RabbitMQ can **requeue the message**. With no other consumer connected, the queue returns to `Ready=1, Unacked=0`.
5. Run `receive` again. You may see `Redelivered: true`; then press Enter to ACK and bring counts back to 0.

**Note:** the `redelivered` flag is a hint that the broker delivered the message again, not a unique identifier catching every business-level duplicate. When the broker redelivers a message to the same or another consumer, side effects like DB writes, emails, or balance deductions can run twice unless the application implements deduplication.

**If Ctrl+C does not restore `Ready=1` immediately:** the client/connection may not have closed cleanly yet or the broker has not detected it; check the connections list and refresh the queue after a moment. Never click "Purge" to work around this, because purging deletes ready messages in the queue.

## 8. Troubleshooting "Why Don't the Counts Match Expectations?"

| Symptom | Likely Cause | How to Verify |
|---|---|---|
| Publish logs success, yet `Ready=0` | Another consumer consumed it immediately; inspecting wrong queue/vhost; unrouted message on a custom exchange. | Check `Unacked` and `Total`, inspect bindings, vhost, and active consumers; check confirms/returns where applicable. |
| `Ready` jumped by 2 instead of 1 | Clicked Publish twice or ran `send` twice. | Review action history and current queue; use a fresh lab queue to start from 0. |
| `Unacked=0` right after receiving | UI Get messages auto-ACKed; Java `receive` already got Enter; or client used `autoAck=true`. | Check receive mode and pause at the Enter prompt in Java. |
| `Total` doesn't return to 0 after ACK | More messages remain, ACK failed, or UI stats are lagging. | Compare CLI/API, check error logs, wait one refresh cycle. |
| `receive` prints "Queue empty" | Queue is empty or publisher sent to a different queue/vhost. | Verify `RABBITMQ_VHOST`, queue name, routing key, and `messages_ready`. |
| Channel throws `PRECONDITION_FAILED` on `queueDeclare` | Queue with same name exists with different durability, auto-delete, or arguments. | Compare queue attributes in UI and code; pick another lab queue or match attributes. |
| Java throws `ACCESS_REFUSED` / `NOT_ALLOWED` | Wrong user/pass, missing vhost permissions, or using `guest` from a disallowed connection. | Check credentials, vhost permissions, and loopback restrictions. |
| Java throws `Connection refused` | Wrong host/port, listener down, or Docker AMQP port unpublished. | Check `rabbitmq-diagnostics -s listeners` and Docker port mappings. |
| Message returns to Ready after killing consumer | Unacked delivery; broker requeues when connection/channel closes. | Expected manual-ACK behavior; applications must handle redelivery. |
| Queue and rates don't update immediately | Management UI aggregates stats periodically. | Refresh UI, compare with CLI/API, and avoid jumping to conclusions from one snapshot. |

A queue shared by multiple concurrent consumers no longer guarantees observing each step cleanly as in the table. To reproduce step-by-step, use a **dedicated lab queue** with no other consumers attached.

## 9. Connection to Spring AMQP and Production Architecture

The Java program above demonstrates protocol operations directly. In Spring Boot, `RabbitTemplate.convertAndSend(...)` acts as publisher, and `@RabbitListener` typically receives messages via a listener container.

```java
// Conceptual example: RabbitTemplate configured with right connection/vhost.
rabbitTemplate.convertAndSend("", "lab.first-message.q",
                              "Hello RabbitMQ from Spring");
```

```java
// Conceptual example: queue exists and listener container is enabled.
@RabbitListener(queues = "lab.first-message.q")
public void receive(String payload) {
    System.out.println("Received: " + payload);
}
```

With Spring AMQP's default managed listener, the framework sends the ACK after the callback returns according to the configured acknowledge mode. To observe `Unacked` in Spring, you must simulate ongoing processing or configure manual ack appropriately; **do not try to apply the Java `basicGet` Enter pause pattern directly onto `@RabbitListener`**.

Building from this lab toward multiple publishers, consumers, or nodes, consider:

- **Publisher confirms and returns:** a confirmed publish alone does not guarantee consumer processing; with custom exchanges/bindings, monitor unroutable messages.
- **Manual acknowledgement and idempotency:** messages can be redelivered if connections drop before ACK, especially for critical business operations.
- **Prefetch and load limiting:** high Unacked counts can indicate slow consumers or high prefetch; queue metrics reflect both Ready backlog and In-flight work.
- **Retries and DLX:** avoid infinite requeue loops; use bounded retries and dead-letter queues where appropriate.
- **Quorum queues:** provide HA via replication, though Ready/Unacked/ACK concepts still apply; this lab does not measure cluster fault tolerance.
- **Security and observability:** use dedicated accounts with least privilege, TLS for remote traffic, and metrics/alerts on backlog, processing rates, connections/channels, and resource alarms.

## 10. Acceptance Checklist and Results Sheet

Fill in results **after performing each step hands-on**:

| Check Step | Required Evidence | Result |
|---|---|---|
| RabbitMQ and Management UI running | AMQP listener, HTTP listener, and UI are accessible | PASS / FAIL |
| Queue in right vhost, initially empty | `lab.first-message.q` — Ready 0, Unacked 0, Total 0 | PASS / FAIL |
| Send one message | Publish succeeds; Ready 1, Unacked 0, Total 1 | PASS / FAIL |
| Receive before ACK | Terminal shows payload, paused before Enter; Ready 0, Unacked 1, Total 1 | PASS / FAIL |
| ACK after processing | After Enter: Ready 0, Unacked 0, Total 0 | PASS / FAIL |
| Cross-check metrics | Read queue at least once via UI, CLI, or HTTP API | PASS / FAIL |
| Understand UI GET behavior | Explain why receiving via UI may skip visible Unacked | PASS / FAIL |
| (Optional) Redelivery | Describe result when killing consumer before ACK | PASS / SKIP / FAIL |

Record template:

```text
Execution date:
Environment: Native / Docker / VM
RabbitMQ node:
Vhost:
Queue:
Publisher: Management UI / Java
Sent payload:
After queue creation: Ready=..., Unacked=..., Total=...
After publish:        Ready=..., Unacked=..., Total=...
Before ACK:           Ready=..., Unacked=..., Total=...
After ACK:            Ready=..., Unacked=..., Total=...
Metric source: Management UI / rabbitmqctl / HTTP API
Conclusion: PASS / FAIL
Error notes (if any):
```

## 11. Knowledge Self-Check

1. With the default exchange, why does routing key `lab.first-message.q` route a message to the queue of that name?
2. When `Ready=0, Unacked=1, Total=1`, has a consumer received a message? Is processing guaranteed complete?
3. Why is `Total` not the historical count of every message ever published?
4. When an ACK succeeds, how do the three metrics change assuming no other messages exist?
5. Why does `consumers` stay at 0 when Java uses `basicGet`?
6. A consumer writes to the DB then crashes before ACKing: what business risk arises on redelivery?
7. If a publish receives a publisher confirm ACK, does that confirm a consumer received or ACKed the message?
8. If two concurrent consumers share a queue, will the four-step state table always be observable step-by-step?
9. Is Management UI Get messages suitable for a worker processing thousands of messages per second?
10. When using Spring AMQP `@RabbitListener`, what determines when the broker receives the ACK?

**Answer hints:** (1) Default exchange has an automatic binding matching queue names. (2) Received, not yet ACKed, so completion isn't confirmed. (3) It measures current Ready backlog plus In-flight messages. (4) All three drop to 0. (5) `basicGet` is a one-off fetch, not a long-lived consumer subscription. (6) Duplicate processing; requires idempotency. (7) No; confirms and consumer ACKs are separate responsibilities. (8) No, states shift according to concurrent worker scheduling. (9) No; use `basicConsume` or a Spring listener. (10) The listener container's acknowledge mode and handler callback outcome.

## 12. References

- [RabbitMQ AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — exchanges, queues, bindings, default exchange, and routing keys.
- [RabbitMQ Java Tutorial — Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java) — sending/receiving your first message with Java.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — connections, channels, consumers, and publishers.
- [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — manual ACK, redelivery, and publisher confirms.
- [RabbitMQ Management Plugin](https://www.rabbitmq.com/docs/management) — monitoring queues and metrics in the web UI.
- [RabbitMQ HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference) — GET queue details.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, `RabbitListener`, and acknowledge modes.

> **After this lab:** you have observed a message's lifecycle across Ready → Unacked → ACKed. This forms the foundation for designing reliable consumers, setting prefetch limits, handling retries/dead-lettering, and reading metrics when operating RabbitMQ with Java or Spring AMQP.
