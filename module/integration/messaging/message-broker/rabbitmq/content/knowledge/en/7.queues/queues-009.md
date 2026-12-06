# Conditional Queue Deletion and Purging Waiting Messages

> **Chapter:** Queues  
> **Lesson:** Conditional queue deletion and purging waiting messages  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ; using exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Objectives and Safety Preconditions

After this lesson, learners will be able to:

1. Distinguish **purging a queue** (deleting waiting messages) from **deleting a queue** (removing the queue resource and associated messages).
2. Understand the meaning of both queue-deletion conditions—**`ifUnused`** and **`ifEmpty`**—including what happens when a condition is not met.
3. Explain why purge normally affects only **Ready** messages and does not revoke **Unacked** deliveries.
4. Perform these operations via RabbitMQ Java Client, Management UI, CLI, or Management HTTP API on a **dedicated lab queue**.
5. Read `queue.purge-ok`, `queue.delete-ok`, `PRECONDITION_FAILED` errors, and tell when a channel has been closed.
6. Build safe cleanup procedures in environments with concurrent publishers/consumers; know when to pause, inspect, preserve data, or use a DLQ instead of deleting.
7. Relate behavior to Spring AMQP, publisher confirms, ACK/requeue, quorum queues, monitoring, permissions, and clusters.

**Acceptance criteria:** demonstrate two scenarios on a test queue: (a) conditional deletion is rejected while the queue is non-empty, then succeeds once no messages or consumers remain; (b) purge deletes Ready messages without deleting deliveries already sent to a consumer and not yet ACKed. Destructive actions must run only on the learner-controlled **`lab.queue.cleanup.009.q`** resource.

> **Warning:** `purge` and `delete` have no undo. Never run example commands on production queues, shared queues, DLQs awaiting investigation, or queues holding unprocessed data. Before executing, verify **vhost, queue name, owner, and whether messages must be preserved**.

## 2. Two Easily Confused Operations: Purge and Delete

In AMQP 0-9-1, a queue is where RabbitMQ holds messages routed from exchanges. Messages are normally in one of two states:

- **Ready:** still awaiting delivery to a consumer.
- **Unacked:** already delivered to a consumer via `basic.consume` or `basic.get` in manual acknowledgement mode, while the broker has not yet received a final ACK/NACK.

**Purge** removes **waiting** messages from the queue while **keeping the queue**, its name, properties, and bindings intact. **Delete** deletes the queue itself along with remaining messages and subscriptions attached to it.

| Criterion | `queue.purge` | `queue.delete` |
|---|---|---|
| Queue resource after operation | **Still exists** | **No longer exists** if successful |
| Ready messages | Deleted at the moment broker processes purge | Gone along with the queue |
| Unacked messages | **Not directly purged** | Queue is deleted; cannot ACK to keep delivery in a deleted queue |
| Consumer subscriptions | Remain registered if channel/queue stays active | No queue left to subscribe to; consumers may receive server cancellation |
| Exchange → queue bindings | Preserved | Deleted with the queue |
| Durable, TTL, DLX, type config | Preserved | Deleted with the queue |
| Can specify `ifUnused`/`ifEmpty` conditions? | **No** in standard `queue.purge` API | **Yes** in `queue.delete` |
| Automatically dead-letters removed messages? | **No** | **No** |
| Is it a command to move messages to DLQ? | **No** | **No** |
| Suitable for | Clearing **undelivered** messages on a test queue | Removing unused queue resources with proper guards |

```mermaid
flowchart TB
    E["Exchange"] -->|"Binding"| Q[("Queue: lab.queue.cleanup.009.q")]
    Q --> R["Ready: 3 messages"]
    Q --> U["Unacked: 1 delivery"]
    R -->|"queue.purge"| DROP["Deletes 3 Ready\nQueue still exists"]
    U -.->|"Purge does not directly delete"| KEEP["Delivery stays Unacked"]
    Q -->|"queue.delete succeeds"| DEL["Queue and bindings deleted\nConsumer loses subscription"]
```

A queue declared with `durable=true` is **not** protected against purge/delete by an authorized user. Durability governs survival across restarts, not preventing intentional administrative operations.

### 2.1 Related Lifecycle Model

```mermaid
stateDiagram-v2
    [*] --> Ready: Routed publish
    Ready --> Unacked: Consumer receives with manual ACK
    Unacked --> Gone: basic.ack
    Unacked --> Ready: NACK requeue=true or channel/connection lost
    Ready --> Gone: queue.purge
    Ready --> Gone: queue.delete
    Unacked --> Gone: queue.delete
    Ready --> DeadLetter: TTL or reject/overflow with DLX
    Unacked --> DeadLetter: NACK/Reject requeue=false with DLX
    DeadLetter --> [*]
    Gone --> [*]
```

This diagram is conceptual: dead-lettering is a separate mechanism depending on DLX/bindings and forwarding guarantees. **Purging or deleting a queue is not a trigger to automatically move all messages to a DLX.**

## 3. Conditional Deletion with `ifUnused` and `ifEmpty`

RabbitMQ AMQP 0-9-1 supports:

```java
channel.queueDelete(queueName, ifUnused, ifEmpty);
```

This **asks the broker to delete only if the checked conditions hold**, useful when cleaning up resources or preventing accidental deletion of active queues. Understand the exact meanings:

- **`ifUnused=true`:** deletes the queue only when **no consumer subscriptions** are using the queue at the broker's check time. Zero consumers **does not** mean the queue has no messages, no publishers, or no services needing it later.
- **`ifEmpty=true`:** deletes the queue only when **no messages remain according to the broker's queue-empty check**. Do not treat `Ready=0` in the UI as proof the queue is safe to delete: Unacked messages, delayed stats, or concurrent publishers may exist.
- **Both `true`:** requires the queue to have no consumers and be empty when the command executes. This is the safer default for **cleaning up lab queues**.
- **Both `false`:** requests deletion without either guardrail; very dangerous for queues still in use.

### 3.1 Decision Table

| Queue Has Messages? | Has Consumer Subscriptions? | `ifUnused=true, ifEmpty=true` | Reason |
|---|---|---|---|
| No | No | **Can delete** | Both conditions hold at broker evaluation time |
| Yes | No | **Rejected** | Fails `ifEmpty` |
| No | Yes | **Rejected** | Fails `ifUnused` |
| Yes | Yes | **Rejected** | Neither condition met |

**Why say "can delete" instead of "always deletes"?** The queue must exist, the caller must have permission, the channel must stay open, and no concurrent change can violate the condition. How the broker evaluates in-flight messages and stats snapshots should not be inferred from a single `messages_ready` number in the UI.

### 3.2 Error When Conditions Are Not Met

When sending a guarded `queue.delete` and the queue fails `ifUnused`/`ifEmpty`, the broker typically returns a **channel exception** with AMQP code `406 PRECONDITION_FAILED`. The channel executing the command is closed; **the connection can stay open**.

```text
Client: queue.delete(name="lab.queue.cleanup.009.q",
                     ifUnused=true, ifEmpty=true)
Broker: queue still has messages or consumers
Broker: channel.close(406 PRECONDITION_FAILED)
Client: related ShutdownSignalException / IOException
```

Similarly, operating on a nonexistent queue can return `404 NOT_FOUND` and close the channel. **Do not keep using a channel closed by the broker.** To retry after fixing conditions, create a **new channel** (or run a fresh command/process).

### 3.3 Can You Call `queueDeclarePassive` to "Lock" the Condition?

No. `queueDeclarePassive` verifies queue existence and returns some metrics, yet **does not** create a transaction guarding the check-then-delete sequence. For example:

```text
T1: App checks: queue Ready=0
T2: Publisher sends a new message
T3: App sends queue.delete
```

Between T1 and T3, state can already change. Guarded delete lets the **broker evaluate conditions atomically at execution time**, yet does not replace a maintenance workflow: stop publishers, stop consumers, settle Unacked messages, verify backlogs, and confirm queue ownership.

### 3.4 "Unused" Does Not Mean "Nobody Is Publishing"

Publishers do not necessarily register subscriptions on a queue. Publishers send to an **exchange**, which routes to queues via bindings. Thus, a queue can have **0 consumers** while continuously receiving messages from publishers. `ifUnused=true` alone does not prevent deleting such a queue. For safety, combine `ifEmpty` and coordinate stopping publishers or rerouting traffic before removing the queue.

## 4. Which Exact Messages Does Purge Remove?

`channel.queuePurge(queueName)` asks the broker to delete **waiting (Ready) messages** in the queue at the moment purge is processed.

**Do not** expect purge to delete deliveries already handed to consumers that are currently **Unacked**. Consumers can ACK them after finishing, or a closed connection can cause them to be requeued and reappear in Ready.

Example:

| Time | Ready | Unacked | Total | Interpretation |
|---|---:|---:|---:|---|
| Publish 3 messages, no consumer | 3 | 0 | 3 | Three waiting messages |
| Consumer receives 1, not yet ACKed | 2 | 1 | 3 | One in-flight delivery |
| Call purge | 0 | 1 | 1 | Two Ready messages deleted; one Unacked message still exists |
| Consumer ACKs last message | 0 | 0 | 0 | Queue is empty yet **still exists** |
| Or consumer loses connection before ACK | May return to 1 | May drop to 0 | 1 | Unacked delivery is requeued after broker detects connection close |

This table assumes no other publishers, TTL, overflow, or consumers alter the queue. Management UI polls periodically, so stats updates can lag.

### 4.1 What Does `PurgeOk.getMessageCount()` Report?

The Java client receives `AMQP.Queue.PurgeOk`:

```java
AMQP.Queue.PurgeOk result = channel.queuePurge("lab.queue.cleanup.009.q");
System.out.println("Purged Ready messages: " + result.getMessageCount());
```

This count is **the number of messages the broker reported purging**, not total historical publishes and not previously ACKed messages. It is a point-in-time result snapshot; publishers/consumers can still alter the queue afterward.

### 4.2 Why Can Ready Increase Right After Purging?

A common case:

1. Consumer A received message M and left it **Unacked**.
2. Operator purges the queue: all current Ready messages are deleted.
3. A's connection closes before ACK.
4. RabbitMQ requeues M. `Ready` rises again.

This **does not mean purge failed**; purge did not target M while it was Unacked. To ensure no stale deliveries remain, design a workflow to stop consumers and settle **ACK or requeue** before cleaning up the queue. Never kill production consumers recklessly just to alter dashboard numbers.

### 4.3 Purge Is Not Dead-Lettering and Preserves No History

- Purge **does not** trigger DLX for deleted messages.
- Purge does not back up message payloads.
- Purge does not delete the queue, exchanges, or bindings.
- Purge does not stop publishers from sending more messages afterward.
- Purge is not a retry or backoff management mechanism.

To investigate failing messages, use a DLQ/quarantine, controlled replay, or export valid data before deciding to delete. Never use purge to "fix" queue congestion caused by a slow consumer without addressing the root cause.

## 5. Safe Operational Sequence Before Destructive Actions

For critical queues, treat purge/delete as an **operational change**, not a harmless cleanup button.

### 5.1 Recommended Procedure

1. **Identify target:** which queue, which vhost, who owns it, why delete it, and whether remaining messages have business value.
2. **Assess impact:** which services publish/consume, which bindings exist, whether it is a quorum queue, whether DLX/TTL/retention apply, and consumer idempotency.
3. **Plan preservation:** capture evidence/backups as needed; confirm the queue holds no critical messages; define rollback/migration if topology must be rebuilt.
4. **Stop new message inflow:** coordinate stopping publishers, changing routing, or draining traffic operationally; avoid deleting a queue while producers keep publishing to it.
5. **Stop/drain consumers safely:** wait for in-flight processing and ACKs, or accept requeues during shutdown, then reconcile `Ready`/`Unacked` and consumer counts.
6. **Operate with guards:** when deleting, prefer `ifUnused=true` and `ifEmpty=true`; if rejected, investigate why rather than immediately dropping guards.
7. **Execute with least privilege and log:** record operator, change ticket, timestamp, vhost, queue, conditions used, and affected message count.
8. **Post-check verification:** if purged, queue and bindings still exist; if deleted, queue is gone; check publisher returns/connection errors and expected topology consistency.
9. **Monitor afterward:** watch backlogs, DLQs, publish confirms/returns, errors, alarms, and whether an application automatically redeclares the deleted queue.

### 5.2 Cases Where You Should Not Purge/Delete Immediately

- Queue holds **unprocessed payment/order events** or mandatory tasks.
- Queue has many `Unacked` deliveries with unclear consumer transaction state.
- DLQ still holds untriaged messages.
- Another application might redeclare and recreate the queue after deletion.
- Quorum queue is experiencing quorum/replica issues and operators have not assessed HA impact.
- Publishers run continuously without an agreed routing cutover plan.
- Vhost/owner is unknown, approval is missing, or post-verification plan is absent.

**Decision rule:** when the goal is "stop consumers," do not use `queue.delete`; when the goal is "handle poison messages," do not use `queue.purge`; when the goal is "decommission an end-of-life queue," use guarded delete after settling data and topology.

## 6. Practice Using the Management UI

**Lab environment:** RabbitMQ with Management Plugin enabled, e.g., UI at `http://127.0.0.1:15672`; use test vhost `/` and queue **`lab.queue.cleanup.009.q`**. Requires an account with suitable permissions. UI layout may vary slightly by version.

### 6.1 Prepare the Queue

1. Log in to the Management UI and select **Queues and Streams** or **Queues**.
2. Create `lab.queue.cleanup.009.q` if it does not exist, using **Classic**, **Durable**, non-exclusive, non-auto-delete. Avoid creating it if that name collides with a queue holding data to keep.
3. If reusing a lab queue from earlier, inspect **Ready**, **Unacked**, **Consumers**, and owner; never purge blindly assuming it is empty.
4. Publish three messages via the **default exchange** (`""`) with routing key equal to the queue name. Sample payloads: `M1`, `M2`, `M3`.
5. Ensure no other consumers are reading. Once stats update, expect `Ready=3, Unacked=0, Total=3`.

### 6.2 Observe Purge

1. Open the queue page and locate **Purge messages** or the equivalent purge action.
2. Double-check the queue name and vhost before confirming.
3. Execute only after verifying the three messages are disposable test data.
4. After purging, observe `Ready=0, Unacked=0, Total=0`.
5. Verify the queue **still exists** and the automatic default exchange binding for its name remains.

### 6.3 Observe Queue Deletion

1. On the empty queue page, verify **Consumers=0**.
2. If the UI shows `if-unused`/`if-empty` options, enable both before deleting. If the UI lacks explicit guards, use Java/CLI/HTTP API below.
3. Confirm deletion of the dedicated lab queue. Afterward, the queue disappears from the list.
4. Publishing to the default exchange with the old routing key after deletion is an **unroutable** publish, not buffered in the exchange waiting for the queue to be recreated.

> **Never perform deletions in the Management UI without clearly identifying the vhost and queue.** Test guarded commands in the lab if you want to see the broker safely reject deletion.

## 7. Practice Using the RabbitMQ CLI

Run these commands **on the RabbitMQ node** or via `docker exec` inside the container. Vhost `/` is the lab vhost; substitute consistently if using another vhost.

### 7.1 Inspect Before Operating

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

With Docker container named `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

Right after publishing three messages with no consumer, sample output:

```text
name                     messages_ready messages_unacknowledged messages consumers durable
lab.queue.cleanup.009.q  3              0                       3        0         true
```

### 7.2 Try Conditional Deletion

```bash
rabbitmqctl delete_queue -p / --if-unused --if-empty lab.queue.cleanup.009.q
```

While the queue still has messages, the broker rejects the operation per the condition; the CLI returns an error instead of deleting the queue. If your CLI version orders flags differently, check `rabbitmqctl help delete_queue` on **your exact running version** before executing.

### 7.3 Purge Then Delete

After confirming no consumers are processing and Ready data may be discarded:

```bash
rabbitmqctl purge_queue -p / lab.queue.cleanup.009.q
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
rabbitmqctl delete_queue -p / --if-unused --if-empty lab.queue.cleanup.009.q
```

**Do not misinterpret:** purge only deletes waiting messages; if Unacked messages or consumers remain after purging, the guarded delete will still fail. That is a **helpful safety guardrail**, not a reason to rerun delete without guards.

### 7.4 In PowerShell / Windows

If RabbitMQ runs natively on Windows, use `rabbitmqctl.bat` per your PATH, and write commands on a **single line**; the `\` line continuations from Bash examples do not work the same way in PowerShell. With Docker Desktop, run `docker exec rabbitmq-lab rabbitmqctl ...` on one line.

## 8. Practice Using the Management HTTP API

The Management Plugin exposes an authenticated admin API. For vhost `/`, encode it as `%2F` in URLs. Examples below assume HTTP port `15672` and lab account `lab-admin`; adapt to your environment.

### 8.1 Inspect the Queue (Read-Only, Non-Destructive)

```bash
curl -i --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.queue.cleanup.009.q"
```

A successful JSON response typically contains `name`, `vhost`, `messages_ready`, `messages_unacknowledged`, `messages`, `consumers`, `durable`, `arguments`, and queue type info. `401`/`403` indicates authentication/permission issues, not an empty queue. `404` may mean the queue does not exist or the path is wrong; verify vhost/encoding before concluding.

### 8.2 Purge Waiting Messages

Endpoint:

```text
DELETE /api/queues/{vhost}/{name}/contents
```

Example strictly for the lab queue:

```bash
curl -i --user lab-admin -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.queue.cleanup.009.q/contents"
```

This is a **destructive command**: never send HTTP DELETE to this endpoint without verifying queue name, owner, and content disposability. Afterward, call GET to confirm `Ready` dropped and the queue still exists.

### 8.3 Delete Queue with Guards

Endpoint:

```text
DELETE /api/queues/{vhost}/{name}?if-unused=true&if-empty=true
```

Example:

```bash
curl -i --user lab-admin -X DELETE \
  "http://127.0.0.1:15672/api/queues/%2F/lab.queue.cleanup.009.q?if-unused=true&if-empty=true"
```

**Always enclose the entire URL in double quotes** so `&` is not interpreted by the shell as starting another command. When conditions fail, the API returns an error HTTP status; read the response body and check queue state rather than assuming every non-2xx response means "deleted."

In PowerShell, use `curl.exe` (instead of Windows PowerShell's `curl` alias); for example:

```powershell
curl.exe -i --user lab-admin -X DELETE "http://127.0.0.1:15672/api/queues/%2F/lab.queue.cleanup.009.q?if-unused=true&if-empty=true"
```

**Security note:** `curl --user lab-admin` prompts interactively for the password if you omit it from the flag. Avoid putting passwords in URLs, shell history, or logs; place the Management API behind HTTPS/VPN/IP allowlists for remote access.

## 9. Complete Java Lab: Purge and Guarded Delete

The following example reproduces Ready/Unacked, purge, and delete using RabbitMQ Java Client. Modes are separated into **independent runs** so that when `queue.delete` fails and the broker closes the channel, the program does not try to keep using that closed channel.

### 9.1 Project Structure

```text
rabbitmq-queue-cleanup/
├── pom.xml
└── src/main/java/demo/QueueCleanupLab.java
```

`pom.xml` (JDK 17+, Maven 3.9+):

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-queue-cleanup</artifactId>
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

Use dependency versions managed by your project and verify broker compatibility in real deployments; the example illustrates Java Client 5.x.

### 9.2 `QueueCleanupLab.java`

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class QueueCleanupLab {

    // Hardcode a LAB queue to avoid passing a production name
    // by mistake on CLI. If name collides with active resource: DO NOT run.
    private static final String QUEUE = "lab.queue.cleanup.009.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));
        return factory;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            usage();
            return;
        }

        String mode = args[0];
        if (!mode.equals("prepare")
                && !mode.equals("inspect")
                && !mode.equals("hold-consumer")
                && !mode.equals("purge")
                && !mode.equals("delete-guarded")) {
            usage();
            return;
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (mode) {
                case "prepare" -> prepare(channel);
                case "inspect" -> inspect(channel);
                case "hold-consumer" -> holdConsumer(channel);
                case "purge" -> purgeReady(channel);
                case "delete-guarded" -> deleteGuarded(channel);
                default -> throw new IllegalStateException(mode);
            }
        }
    }

    private static void usage() {
        System.out.println(
                "Usage: QueueCleanupLab " +
                "prepare|inspect|hold-consumer|purge|delete-guarded");
    }

    private static void prepare(Channel channel) throws Exception {
        // Durable queue; non-exclusive; non-auto-delete.
        AMQP.Queue.DeclareOk declared =
                channel.queueDeclare(QUEUE, true, false, false, null);

        // Extra lab guard, NOT an atomic check:
        // messageCount only reflects info available at declare time.
        if (declared.getMessageCount() != 0
                || declared.getConsumerCount() != 0) {
            throw new IllegalStateException(
                    "Queue has existing Ready messages/consumers. "
                    + "Do not overwrite shared lab state.");
        }

        channel.confirmSelect();

        for (int i = 1; i <= 3; i++) {
            String body = "Lab cleanup message M" + i;
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .messageId(UUID.randomUUID().toString())
                            .build();

            channel.basicPublish(
                    "", QUEUE, props,
                    body.getBytes(StandardCharsets.UTF_8));
        }

        channel.waitForConfirmsOrDie(5000);
        System.out.println("Published 3 lab messages to " + QUEUE);
    }

    private static void inspect(Channel channel) throws IOException {
        // Passive declare is read-only; missing queue -> 404,
        // channel closes. Do not use result as a race lock.
        AMQP.Queue.DeclareOk info = channel.queueDeclarePassive(QUEUE);
        System.out.println("Queue: " + info.getQueue());
        System.out.println("Ready (declared message count): "
                + info.getMessageCount());
        System.out.println("Registered consumers: "
                + info.getConsumerCount());
        System.out.println("For Unacked/Total use UI, CLI, or HTTP API.");
    }

    private static void purgeReady(Channel channel) throws IOException {
        AMQP.Queue.PurgeOk result = channel.queuePurge(QUEUE);
        System.out.println(
                "Purged Ready messages: " + result.getMessageCount());
        System.out.println("Queue remains declared: " + QUEUE);
    }

    private static void deleteGuarded(Channel channel) {
        try {
            // Delete only if queue has no consumers and is empty.
            AMQP.Queue.DeleteOk result =
                    channel.queueDelete(QUEUE, true, true);
            System.out.println(
                    "Deleted queue; reported messages: "
                            + result.getMessageCount());
        } catch (IOException failure) {
            System.err.println(
                    "Guarded delete failed (expected if not empty/unused): "
                            + failure.getMessage());
            System.err.println(
                    "Channel may now be closed. Use a NEW channel/run.");
        }
    }

    private static void holdConsumer(Channel channel) throws Exception {
        channel.basicQos(1);

        // Intentionally skip ACK to observe Unacked. Lab only,
        // never use this pattern in production.
        String consumerTag = channel.basicConsume(
                QUEUE,
                false,
                (tag, delivery) -> {
                    String body = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);
                    System.out.println(
                            "Received but NOT ACKed: " + body);
                    System.out.println(
                            "Delivery tag: "
                                    + delivery.getEnvelope().getDeliveryTag());
                },
                tag -> System.out.println("Consumer cancelled: " + tag)
        );

        System.out.println("Consumer active: " + consumerTag);
        System.out.println(
                "Inspect Ready/Unacked. Press Enter to close connection...");
        System.in.read();

        // No ACK: when channel/connection closes, broker can
        // requeue Unacked delivery.
        channel.basicCancel(consumerTag);
    }
}
```

**Notable points in the code:**

- `prepare` uses only the fixed lab queue, declares it durable, and sends 3 persistent messages with publisher confirms. The `getMessageCount()/getConsumerCount()` check is a **lab helper guard**, not an atomic check before mutation; never rely on it to clean up production queues.
- `inspect` uses `queueDeclarePassive`. If the queue was already deleted, the broker can return `404 NOT_FOUND` and close the channel; start a fresh run to continue.
- `purge` receives `PurgeOk.getMessageCount()` as the message count purged at execution time.
- `delete-guarded` calls `queueDelete(QUEUE, true, true)`. When conditions fail, the `406` exception makes the channel unusable.
- `hold-consumer` holds an active subscription and intentionally **does not ACK**. `basicQos(1)` limits it to holding one unacked delivery for illustration. When the program closes its connection, the broker can requeue that message.
- A deleted queue can be redeclared by another app; **do not** interpret "delete succeeded" as guaranteeing the queue will never exist again.

### 9.3 Account Configuration

The example defaults to `127.0.0.1:5672`, vhost `/`, user `guest`/password `guest`. Use that default only with a permitted loopback broker; RabbitMQ's `guest` account is normally restricted to the loopback interface.

If using a Docker lab with account `lab-admin`, export the corresponding environment variables. On Bash:

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

On PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

In real applications, never store secrets in source code; use TLS and a secret manager per environment policy.

### 9.4 Testing `ifEmpty`

Run from the directory containing `pom.xml`:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=prepare
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=inspect
```

Check Ready in Management UI/CLI: expect **3**, Unacked **0**, Consumers **0**.

Attempt a guarded delete while the queue is non-empty:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=delete-guarded
```

Expected: broker **rejects** and the queue remains. You can observe `406 PRECONDITION_FAILED`; because the channel closes on error, the next command opens a fresh connection/channel.

### 9.5 Purging and Deleting the Queue Once Eligible

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=purge
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=inspect
mvn -q compile exec:java -Dexec.mainClass=demo.QueueCleanupLab -Dexec.args=delete-guarded
```

With no other publishers/consumers:

- `purge` reports **3 Ready messages** purged.
- `inspect` after purge reports Ready **0**, consumers **0**.
- `delete-guarded` succeeds; the queue **no longer exists**.
- Running `inspect` after delete fails passive declare because the queue is gone. This is expected, not a sign that purge failed.

**PowerShell:** when using Maven with `exec-maven-plugin`, quote the properties:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueCleanupLab" "-Dexec.args=prepare"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueCleanupLab" "-Dexec.args=delete-guarded"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueCleanupLab" "-Dexec.args=purge"
```

### 9.6 Advanced Lab: Purge Does Not Delete Unacked

Recreate the queue after deletion, then follow:

1. Run `prepare`: queue has 3 Ready messages.
2. In **terminal A**, run `hold-consumer` and **do not press Enter**. One message is delivered without ACK; expect `Ready=2, Unacked=1, Consumers=1`.
3. In **terminal B**, run `purge`. The broker deletes **2 Ready messages**. Queue has `Ready=0, Unacked=1`.
4. In terminal B, try `delete-guarded`: the queue still has a consumer, so `ifUnused` fails and the operation is rejected.
5. Return to terminal A and press Enter to close the subscription/connection. The Unacked message can be **requeued**: `Ready=1, Unacked=0, Consumers=0`.
6. Run `purge` again on the test queue to clear the remaining Ready message, then `delete-guarded`. With no new message flow, the queue is deleted.
7. Cross-check UI, CLI, or HTTP API to record each milestone.

```text
After prepare:
    Ready=3, Unacked=0, Consumers=0
After hold-consumer:
    Ready=2, Unacked=1, Consumers=1
After purge:
    Ready=0, Unacked=1, Consumers=1
After closing consumer connection:
    Ready=1, Unacked=0, Consumers=0   (after broker requeues)
After final purge:
    Ready=0, Unacked=0, Consumers=0
After delete-guarded:
    Queue no longer exists
```

**Note:** if `hold-consumer` cannot read stdin under your Maven terminal setup, run from an interactive terminal supporting stdin or adjust the example to use an appropriate wait mechanism. Timing for broker connection-loss detection and UI refresh can vary. Do not assume an operation failed from a single refresh.

## 10. Spring AMQP: Using `AmqpAdmin` Within Proper Scope

Spring AMQP offers queue management APIs via `AmqpAdmin`/`RabbitAdmin`. The following example acts strictly on a test queue:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.stereotype.Service;

@Service
public class LabQueueMaintenance {
    private static final String LAB_QUEUE =
            "lab.queue.cleanup.009.q";

    private final AmqpAdmin admin;

    public LabQueueMaintenance(AmqpAdmin admin) {
        this.admin = admin;
    }

    public void purgeLabReadyMessages() {
        // Warning: deletes waiting messages, not DLX.
        admin.purgeQueue(LAB_QUEUE, false);
    }

    public void deleteOnlyWhenEmptyAndUnused() {
        // Do not use unguarded deleteQueue(name) overload.
        admin.deleteQueue(LAB_QUEUE, true, true);
    }
}
```

**Important caveats:**

- Check the API signature for your Spring AMQP version; in `deleteQueue(queueName, unused, empty)`, the two booleans correspond to **unused** and **empty** conditions.
- `purgeQueue` is no substitute for waiting for consumers or verifying data disposability.
- If a queue is defined as a `@Bean Queue` and auto-declared by `RabbitAdmin`, a startup/reconnect event can cause the queue to be **redeclared**. Deletion must therefore be coordinated with application lifecycle/topology ownership, not just one API call.
- Inside `@RabbitListener`, never arbitrarily purge the queue the listener is processing. The listener container manages ACK/retry/recovery; queue maintenance belongs at the operational layer.
- When managing queues via **policies**, do not confuse updating a TTL/DLX policy with purge/delete; they are distinct operations with different data consequences.

### 10.1 Why Not Purge Immediately When a Listener Hits a Poison Message?

When a consumer encounters malformed JSON or a business error:

1. Classify the error as permanent vs. transient.
2. For permanent failures, reject/NACK with `requeue=false` to dead-letter **if** a DLX is configured with a valid route.
3. For transient errors, use bounded retries with backoff and idempotency.
4. Log correlation/event ID and failure reason, keeping data per retention for investigation.
5. Never purge a queue holding good messages just because of one bad message.

**Purge bulk-deletes Ready messages**, not a targeted API to "skip one bad message"; **delete** destroys the queue and subscriptions altogether.

## 11. Interaction with ACK, Retry, Dead-Lettering, and Confirms

### 11.1 Consumer ACK and Unacked Messages

With `autoAck=false`, consumers receive deliveries with a tag:

```java
channel.basicAck(deliveryTag, false);
```

Once the broker processes ACK, the delivery leaves the queue. With `basicNack(deliveryTag, false, true)`, the message returns to the queue; with `basicNack(deliveryTag, false, false)`, it can go to the DLX if configured. **Purge never performs any ACK/NACK on behalf of consumers.**

### 11.2 When Deleting a Queue, What Happens to In-Flight Deliveries?

Deleting a queue is not a way to "confirm all messages were processed." A consumer holding a delivery whose queue gets deleted can have its subscription cancelled by the server, experience channel/connection lifecycle changes, or see subsequent ACKs fail to produce the desired effect. **Do not delete a queue while work is still being processed** if preserving business consistency is the goal.

Hence `ifUnused=true` is a key guardrail, yet you must also verify in-flight deliveries and connection shutdown timing rather than assuming a snapshot showing `consumer count=0` means all states are safely settled.

### 11.3 Publisher Confirms and a Deleted Queue

Publishers typically send to an **exchange** with a routing key. If a bound queue was deleted, subsequent publishes may have no matching destination. With `mandatory=true`, the publisher can receive `basic.return` if the message routes to zero queues; the broker may still send a **publisher confirm ACK** because the publish was processed.

What to do when retiring a queue:

- Switch publishers to the new topology or stop sending before deleting the old queue.
- Use `mandatory`/returns and confirms properly to detect unroutable messages.
- Do not treat confirm ACK as proof a consumer received the message.
- When publishes were unconfirmed before a connection error, treat outcome as unknown and retry idempotently.

### 11.4 Dead-Lettering vs. Purge/Delete

| Event | Forwards to DLX via Dead-Letter Mechanism? |
|---|---|
| Consumer reject/NACK with `requeue=false` | Possibly, if valid DLX exists |
| Message TTL expired | Possibly, if valid DLX exists |
| Queue overflow under dead-letter-supporting mode | Possibly, depending on policy/queue type |
| Quorum queue exceeds delivery limit | Possibly, if valid DLX exists |
| **Queue purge** | **No** |
| **Queue delete** | **No** |
| Consumer ACK succeeds | No, message was processed |

If you must retire a queue holding business data, build a **drain/migration plan** or process messages first at consumers; do not treat purge/delete as a safe transfer to a DLQ.

## 12. Quorum Queues, Clustering, and Topology Changes

Queues in RabbitMQ can be classic or quorum. Both purge and delete must be understood in light of **queue type** and node/cluster conditions, and you should **never** assume:

- Durable or quorum queues block deletion by an authorized user.
- Deleting a queue on one node leaves cluster replicas retaining full messages for recovery.
- Purge is a zero-cost operation with no load impact on huge queues.
- Checking one node's status tells you all consumers/queues across the cluster have stopped.

**Quorum queues** replicate data via consensus, have a leader/replicas, and require quorum for certain operations. When removing a quorum queue, verify replica/quorum health, recovery, backups, and ownership, and understand delete removes the **logical resource**, not just one node's memory cache.

In operational systems, topology is often provisioned by applications, IaC, or deployment scripts. If an operator manually deletes a queue while an app still runs `queueDeclare` on reconnect, the queue can **reappear**. That is an ownership/deployment issue, not a broken delete command.

### 12.1 Impact on Consumer Groups / Competing Consumers

If a queue has 5 consumers reading together, `ifUnused=true` normally blocks deletion while subscriptions remain active. However, a queue with **0 active consumers** can still be an important queue buffering tasks while a service is offline. Therefore, "unused" cannot replace checking ownership and data.

### 12.2 Capacity Impact When Purging Huge Queues

Purging a massive backlog can generate heavy I/O and affect other workloads; completion time depends on queue type, load, broker version, and environment. In production systems:

- Schedule a maintenance window if needed.
- Restrict permissions to run destructive commands.
- Watch queue metrics, memory/disk, and node alarms.
- Do not repeatedly purge to hide growing backlogs caused by consumers falling behind.
- If periodic retention is needed, consider TTL/length limits with explicit data policies instead of blind purge schedules.

## 13. Access Control, Auditing, and Security

Viewing queues, purging, and deleting all require authentication, proper RabbitMQ permissions, and can be scoped per vhost. For operators:

- Use dedicated least-privilege accounts; never share admin passwords across all services.
- Restrict Management UI and API access behind HTTPS/VPN/allowlists.
- Never leak secrets in URLs, shell history, or logs.
- Log vhost, queue name, action, `ifUnused`/`ifEmpty` flags, purged count, timestamp, outcome, and operator identity per audit policy.
- For regulated data, ensure deletion/retention meets compliance workflows, not merely API calls.
- Monitor for **unexpected purge/delete actions** in live environments; they can cause work loss and service disruption.

**Data minimization:** before copying payloads for investigation, confirm you are not inadvertently storing payment details, personal data, API keys, or sensitive values in logs/reports.

## 14. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Purge succeeded yet messages remain | Unacked deliveries, new publishes, or requeues after purge | Check Ready/Unacked, consumer connections, publish rate; coordinate draining before cleanup |
| Guarded delete returns `406 PRECONDITION_FAILED` | Queue fails `ifEmpty` or `ifUnused` | Check consumer count/Ready/Unacked and stop flows properly; **do not immediately drop guards** |
| Next call on channel fails with `AlreadyClosedException` | Broker closed the channel after `406`/`404` | Open a new channel after fixing the root cause |
| After purge, consumer reports receiving an old message | Delivery was Unacked before purge or received just prior | Not necessarily a purge failure; distinguish delivery time from purge time |
| Deleted queue reappears shortly afterward | Spring `RabbitAdmin`/IaC/app auto-redeclared it | Check topology owner and auto-declaration config |
| Queue has zero consumers yet still fails delete | Remaining messages or another unmet condition | Inspect both Ready/Unacked and broker reply; do not judge from `Consumers=0` alone |
| HTTP API returns `401`/`403` | Bad credentials or insufficient permissions | Check vhost, user tags/permissions, and HTTPS/proxy |
| HTTP API returns `404` | Wrong vhost/queue, encoding error, or already deleted | Check `%2F`, queue name, and status in UI/CLI |
| After delete, publisher still reports "sent" | Unroutable publish or return listener not tracked | Enable mandatory/return listener and confirms; inspect exchanges/bindings |
| Deleted messages not visible in DLQ | Purge/delete does not trigger DLX | Use retry/DLX to move messages rather than bulk deleting |
| Purge runs slowly or spikes broker load | Massive backlog, disk I/O, and cluster activity | Plan maintenance window, monitor metrics, consider retention policies |
| Queue is empty yet system reports incomplete work | Consumer ACK/transaction and queue state are not atomic | Reconcile business state, transaction logs/outbox, and idempotency rather than trusting queue depth |

## 15. Lab Acceptance Checklist and Report

Record **actual** outcomes after running the commands:

| Milestone | Expectation Without Competing Traffic | PASS / FAIL |
|---|---|---|
| W1. Test queue freshly created | Queue exists, right vhost, durable properties, no stale data | |
| W2. After `prepare` | Ready 3, Unacked 0, Consumers 0 | |
| W3. Try guarded delete on non-empty queue | Broker rejects; queue still exists | |
| W4. After `purge` | Ready 0; queue and binding still exist | |
| W5. Delete with `ifUnused=true` + `ifEmpty=true` | Succeeds when unused and empty | |
| W6. Recreate and run `hold-consumer` | Ready 2, Unacked 1, Consumers 1 | |
| W7. Purge while consumer holds delivery | Ready 0, Unacked 1 | |
| W8. Try guarded delete while consumer active | Rejected because queue is in use | |
| W9. Close consumer then inspect | Unacked message can requeue to Ready | |
| W10. Clean lab queue and delete again | Queue gone from list; other queues unaffected | |

Report template:

```text
Execution time:
Environment: Native / Docker / VM
RabbitMQ node / version:
Vhost:
Queue: lab.queue.cleanup.009.q
Owner:
Operation:
  Before: Ready=..., Unacked=..., Total=..., Consumers=...
  Conditions: ifUnused=..., ifEmpty=...
  Command/API:
  Result: Success / Rejected / Error
  Purged count (if applicable):
  After: Ready=..., Unacked=..., Total=..., Consumers=...
  Queue still exists?: Yes / No
Evidence from UI/CLI/API:
Impact on publishers/consumers:
Conclusion: PASS / FAIL
Notes:
```

**Passing criteria:** accurately describe purge vs. delete, explain both guards, observe broker rejection when conditions fail, demonstrate Unacked messages are not directly purged, and use only the isolated test queue.

## 16. Self-Check Questions

1. Which messages does purge delete, and does the queue remain?
2. Are delivered but unacked messages directly purged? What happens if the consumer closes after purge?
3. What do the two parameters of `channel.queueDelete(queue, true, true)` mean?
4. Does `ifUnused=true` prevent deleting a queue receiving continuous publishes with zero consumers?
5. When conditional delete is rejected with `406`, can you keep using the same channel?
6. Why is `messages_ready=0` in the UI insufficient to conclude a queue is safe to delete?
7. Does `queuePurge` forward messages to a dead-letter exchange?
8. How does deleting a queue differ from `basicReject(requeue=false)` in message handling?
9. Why might a queue reappear after an operator successfully deleted it?
10. With 3 Ready and 1 Unacked, how many Ready/Unacked remain after purge in the simple example?
11. If publishers keep sending after purge, what happens?
12. Why should you not immediately drop both guards just because the first delete failed?
13. Which HTTP API endpoint purges and which deletes conditionally?
14. Why use a dedicated lab queue instead of testing on a real DLQ?
15. In Spring AMQP, which layer should own queue lifecycle alongside `@RabbitListener` and `RabbitAdmin`?
16. When operating a quorum queue in a cluster, why is delete not merely clearing temporary memory on one node?

**Suggested answers:** (1) Ready; queue remains. (2) No; after the consumer disconnects, the delivery can requeue. (3) Delete only if no consumers and empty. (4) No; publishers are not consumers. (5) No, the broker closed the channel. (6) Unacked deliveries, UI stats lag, and publisher/consumer races exist. (7) No. (8) Reject can trigger DLX; delete destroys the queue resource. (9) Auto-declaration / topology owner. (10) 0 Ready, 1 Unacked. (11) While the queue exists, it keeps receiving new messages. (12) Guards catch unsafe states. (13) DELETE `/contents` and DELETE queue with `if-unused`/`if-empty` query params. (14) Avoid losing uninvestigated data. (15) Topology governance coordinated with listener containers. (16) Logical queue has consensus replication and business-valuable data, not a single-node cache.

## 17. References

- [RabbitMQ Queues](https://www.rabbitmq.com/docs/queues) — queue lifecycle, purge/delete, and queue properties.
- [RabbitMQ AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — exchanges, queues, bindings, and routing.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `Channel.queuePurge`, `queueDelete`, publishers/consumers, and channel lifecycle.
- [RabbitMQ HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference) — APIs for inspecting, purging, and conditionally deleting queues.
- [RabbitMQ CLI — rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8) — `list_queues`, `purge_queue`, and `delete_queue`.
- [RabbitMQ Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — Ready/Unacked, ACK, requeue, and publish confirms.
- [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — actual dead-letter triggers and DLX setup.
- [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — durability, replication, leader/quorum, and delivery limits.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `AmqpAdmin`, `RabbitAdmin`, topology declarations, and listener containers.

> **Takeaway:** **`purge` deletes Ready messages while keeping the queue**; **`delete` removes the queue resource**. **`ifUnused`** and **`ifEmpty`** are safety guardrails on deletion, not replacements for inspecting data, coordinating publishers/consumers, and verifying topology ownership. When the goal is preserving or handling failed messages, use draining, retries, DLX, and reconciliation—**never** use purge/delete as a business-processing mechanism.
