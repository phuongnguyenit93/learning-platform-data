# Artemis Address Full Policies: PAGE, BLOCK, FAIL, and DROP

> **Chapter:** Flow Control  
> **Scope:** Apache ActiveMQ **Artemis**: how the broker handles messages sent to an **address that has reached its capacity threshold** via `address-full-policy`. This lesson focuses on `PAGE`, `BLOCK`, `FAIL`, `DROP`, trigger conditions, consequences for Java/JMS producers, message durability, and broker verification; do not equate these mechanisms with ActiveMQ Classic flow control.

## 1. When Producers Outpace Consumers, the Broker Must Choose a Behavior

Suppose a producer sends 500 messages/second to the anycast address `lab.flow.orders`, while consumers process only 100 messages/second. The backlog grows, and messages along with queue management structures consume more memory. Without a safeguard, the broker can run out of heap or resources before consumers catch up.

Artemis lets you set an **address full policy** to decide what happens when message space used by an address reaches the applicable threshold. The four options reflect four different ways of accepting risk:

- **`PAGE`:** writes messages out to a **paging store on disk** to reduce memory pressure; the backlog can continue growing on disk.
- **`BLOCK`:** applies **backpressure** to producers; send operations can block or slow down until space becomes available.
- **`FAIL`:** **rejects** new messages past the threshold so senders receive errors according to the protocol/acknowledgment mode.
- **`DROP`:** **discards** new messages past the threshold; sends may appear to succeed even though messages are never routed to the queue.

```mermaid
flowchart TD
    P["Producer sends to address"] --> M{"Is address full<br/>per applicable threshold?"}
    M -->|"No"| N["Normal routing<br/>to queue bindings"]
    M -->|"Yes"| S{"address-full-policy"}
    S -->|"PAGE"| A["Store overflow messages<br/>in paging store"]
    S -->|"BLOCK"| B["Apply backpressure<br/>wait for free space"]
    S -->|"FAIL"| C["Reject send<br/>return error"]
    S -->|"DROP"| D["Discard message<br/>do not deliver to queue"]
    A --> Q["Consumers keep draining backlog"]
    B --> R["Producer resumes when<br/>resources are freed"]
```

**Important:** the word *full* here refers mainly to the **message-size threshold configured for the address**, not that the storage partition is 100% out of disk space. With `PAGE`, remaining free disk can still be used; thus PAGE protects the heap better, yet **does not** guarantee infinite capacity.

### 1.1. Four Questions to Decide Before Picking a Policy

| Business Question | If the Answer Is… | Option to Consider |
|---|---|---|
| Is higher backlog processing latency acceptable? | Yes, prioritize retaining events | `PAGE` with managed disk space and retention |
| Can producers slow down/wait during downstream congestion? | Yes, producers have suitable deadlines | `BLOCK` with timeouts and capacity planning |
| Does the app need clear confirmation of rejection to retry? | Yes, want **fail fast** | `FAIL`; producer must handle exceptions and durable retries |
| Can events be dropped under high load? | Only for telemetry/best-effort | `DROP` after measuring loss and getting explicit sign-off |

Never pick `DROP` for payments, orders, or events requiring **no missed deliveries**. Nor should you pick `BLOCK` for HTTP threads without designing timeouts, thread caps, and backpressure handling.

## 2. Address Full Differs from Queue Full, Disk Full, and Producer Window

Artemis routes messages to an **address**; an address can bind one or more queues with `ANYCAST`/`MULTICAST`. `address-full-policy` lives in **address settings**, governing how the broker admits and manages messages for an address—not as a toggle on individual `MessageConsumer` instances.

Limits commonly confused:

| Limit / Mechanism | Where Applied? | Meaning |
|---|---|---|
| `max-size-bytes` | `address-setting` | Address message-memory threshold triggering full behavior; **not a disk quota** |
| `page-size-bytes` | `address-setting` | Target size of a single page file when paging; not total space usable |
| `address-full-policy` | `address-setting` | Rule (`PAGE`, `BLOCK`, `FAIL`, or `DROP`) when address is full |
| `global-max-size` | Broker-level | Total message memory threshold across the broker; can trigger paging/flow control on addresses |
| Producer credits/window | Artemis Core client/transport | Throttles messages/buffers in transit; **does not replace** address-full policy |
| JVM heap/GC | Broker process | Can still exhaust from other components; setting `max-size-bytes` does not insure against every OOM |
| Disk usage/paging storage | Broker filesystem/volume | PAGE requires adequate space and I/O; disk-full uses a separate protection mechanism from address-full |

**Accounted per address, not reasoned per single message.** The broker can slightly exceed the threshold due to large messages, concurrent/batch deliveries, and stats update timing. `max-size-bytes=65536` does not mean the 65,537th byte is instantaneously blocked with absolute precision.

**MULTICAST case:** the same address can route messages to multiple subscription queues. One slow consumer can retain backlog, page files, or cursor state longer even if other subscribers process fast. To debug full policies, inspect **both the address and all queue bindings**; checking only a fast consumer's queue leads to wrong conclusions.

### 2.1. Lab `broker.xml` Configuration

Assume an Artemis broker with native JMS endpoint `tcp://localhost:61616` and a lab account with `send`/`consume` permissions. We use an **ANYCAST address** with a single same-named queue to eliminate routing noise.

Add the following inside the **existing** `<addresses>` block under `<core>` in `broker.xml`:

```xml
<address name="lab.flow.orders">
    <anycast>
        <queue name="lab.flow.orders"/>
    </anycast>
</address>
```

Add the following inside the **existing** `<address-settings>` block (if a matching pattern already exists, edit the existing setting instead of duplicating it):

```xml
<address-setting match="lab.flow.orders">
    <max-size-bytes>65536</max-size-bytes>
    <page-size-bytes>16384</page-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
</address-setting>
```

Explanation: `65536` bytes ≈ 64 KiB is a **tiny threshold meant solely to build pressure quickly in the lab**; `16384` bytes ≈ 16 KiB is the target page file size. In production, sizes must be chosen based on ingress/egress rates, queue count, message sizes, memory, disk throughput, and SLAs. Never copy these two values as production recommendations.

**Switching among the four policies:** change only the **single line** `<address-full-policy>PAGE</address-full-policy>` to `BLOCK`, `FAIL`, or `DROP` on the **lab broker**, then apply the config per your runtime/version procedure. Some changes reload dynamically while others require a restart; always verify the **effective policy** via management/logs/tests. Never assume editing a host file updates a container automatically.

For fair comparison tests, clean **only the lab queue/address data** and verify paging state before each run; **never** delete the page directory while the broker is running, and never wipe stores belonging to other addresses. The simplest approach is a dedicated test instance or resetting a lab broker from an empty snapshot.

## 3. PAGE: Offloading Backlog to the Paging Store to Relieve Memory Pressure

`PAGE` fits when you **do not want to reject messages solely because the backlog uses too much memory**, and are willing to keep pending data in the paging store at the cost of I/O, disk space, and backlog drain time.

Once the applicable threshold is exceeded, Artemis begins **paging**: messages/necessary representations are written to the address's page files. The broker maintains queue cursors to track which messages each queue has consumed. As consumers catch up, pages no longer needed by any queue can be cleaned up by the broker.

```mermaid
flowchart LR
    P["Producer"] --> A["Address lab.flow.orders"]
    A --> Q["Queue / cursor"]
    A --> PG["Paging store<br/>page files on disk"]
    PG --> Q
    Q --> C["Consumer"]
    C --> ACK["Commit/ACK"]
    ACK -. "Cursor advances, eligible pages cleaned" .-> PG
```

### 3.1. PAGE Does **Not** Drop Messages Immediately When Full, Subject to Conditions

- The broker still requires **disk capacity**; page files can grow continuously if ingress exceeds egress for hours.
- `PERSISTENT` messages and broker persistence/journal govern survival across restarts/crashes. **Paging to disk does not automatically turn a `NON_PERSISTENT` message into a durably guaranteed event.**
- `TTL`/expiry, transactions, and ACKs still govern message lifecycles. Paging is not a permanent archive of ACKed history.
- During paging, page reads/writes, caching, cursors, and disk latency add overhead; consumers may see higher latency on deep backlogs.
- A slow subscriber on the same multicast address can delay page file reclamation. When page files do not shrink, inspect **every queue/subscription**, not just the one you are watching.

### 3.2. Common Mistake: `max-size-bytes` Is Not a Disk Quota

Suppose a producer sends 10,000 messages of ~4 KiB each while `max-size-bytes=64 KiB`. Under `PAGE`, messages beyond the threshold **are not automatically dropped at 64 KiB**; the broker can write most of the backlog to the paging store. Data can occupy tens of MiB on disk, excluding journal/metadata and other overhead.

To stop paging from filling the disk, combine **storage-level monitoring/limits** with page capacity policies supported by your **Artemis version**. Some versions support page limits and actions when the page store fills up; those are **separate mechanisms from `address-full-policy`**. Never invent the claim that `max-size-bytes` caps disk usage.

### 3.3. When Is PAGE Appropriate vs. Inappropriate?

| Scenario | Assessment |
|---|---|
| Consumers pause briefly; adequate disk reserve exists | Usually suitable for absorbing bursts without halting producers immediately |
| Producers outpace consumers **continuously** | Only postpones the problem; must scale consumers or throttle ingress, or disk will fill |
| Multiple durable topic subscriptions; one subscriber very slow | PAGE works, but requires planning page retention and monitoring every queue |
| Lowest latency is a hard requirement under all conditions | Paging I/O can add latency variance; measure rather than blindly enabling PAGE |
| Disk nearly full or non-persistent volume | Do not rely on PAGE for data preservation |

## 4. BLOCK: Pushing Pressure Back from Broker to Producer

With `address-full-policy=BLOCK`, Artemis tries to **prevent producers from pushing more messages into a full address** until pressure subsides. Once consumers ACK/commit and resources are reclaimed, sending can resume. This is **backpressure**, not unlimited application retries.

```mermaid
sequenceDiagram
    participant P as Java producer
    participant B as Artemis broker
    participant C as Queue consumer
    P->>B: Send new message
    Note over B: Address reaches full threshold, policy BLOCK
    Note over P,B: Send may wait or be delayed
    C->>B: Receive + commit/ACK older messages
    Note over B: Capacity becomes available again
    B-->>P: Resume sending / confirmation
```

### 4.1. Broker-Side BLOCK Does Not Guarantee Every Java `send()` Blocks Immediately

Artemis native clients maintain producer credits/buffers and confirmation wait options. A message may already sit in a **client buffer** when the Java method returns while the broker is applying backpressure. Therefore, to measure producer latency accurately, check **client settings and confirmation mode**.

With the Artemis JMS client and persistent messages, a factory can be configured as:

```java
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");
factory.setBlockOnDurableSend(true);
// Combine with producer DeliveryMode.PERSISTENT and authenticated connection.
```

`setBlockOnDurableSend(true)` is an Artemis-specific option instructing the client to wait for server confirmation on durable sends. This makes backpressure clearer in experiments; other scenarios, versions, and protocols still require verification. **Do not** treat this flag as a guarantee that a consumer processed the message.

### 4.2. BLOCK Can Exhaust HTTP Thread Pools

Consider an order-creation REST endpoint whose request threads call `producer.send` and wait for queue space. If consumers stop, 200 concurrent requests can hang in `send`, exhausting servlet worker threads and dragging down unrelated endpoints.

A safer design includes an **overall deadline**, bounded in-flight requests/sends, circuit breakers, clear overload responses, and durable local staging if needed. Never enable BLOCK and assume the entire "producer → HTTP client → database" chain magically receives appropriate timeouts.

If the goal is *fail fast*, `FAIL` may fit better when the app logs errors and retries. If the goal is *accept without rejecting while storing backlog on disk*, `PAGE` may fit better when storage is managed.

### 4.3. What Releases BLOCK?

Having a consumer connected is not enough. Consumers must **make real progress**: receive, finish work, and ACK/commit; if they pull many messages and leave them delivering without ACKs, the broker can stay under pressure. Check queue ready, delivering, messages acknowledged, memory usage, and producer latency. Without consumers—or when all consumers roll back continuously—BLOCK can persist until pressure is resolved.

**Lab safety warning:** never run an unbounded BLOCK send against a production broker. Use a dedicated lab process, a separate terminal to drain the queue, and operational timeouts/interrupts. Never "fix" a blocked send by deleting journals or purging unapproved data.

## 5. FAIL: Explicitly Signaling That New Messages Are Rejected

With `FAIL`, once an address reaches its threshold, the broker **rejects new messages** rather than paging or waiting for free space. Sending applications can receive a corresponding exception/error. In JMS with synchronous producers configured to wait for broker responses, errors usually surface at `send(...)`; with transport buffering, async APIs, or transactions, errors may surface in callbacks/`commit()` or subsequent steps.

**FAIL is not DLQ.** A DLQ is for messages already accepted by the broker whose processing/redelivery failed per policy; a message rejected by FAIL **never entered the queue as a pending message**, so do not expect it in the DLQ.

Producers must:

1. Distinguish **address full (capacity)** from auth, invalid payload, timeout, and connection-loss errors.
2. Never assume a failed `send()` means the broker definitely never received any copy during transport failures; design retries with a **stable `eventId`** and idempotency.
3. Use backoff/jitter retries or a durable outbox for reliable event publishing; never hot-loop immediate retries, which worsen address congestion.
4. Cap retry attempts, measure error rates, and alert; without durable retry state, the app can lose events on process crashes.

`FAIL` works well when downstream producers **can react explicitly to overload**: returning 429/503 upstream, holding work in an outbox, or routing to a backpressure-tolerant channel.

## 6. DROP: Intentionally Accepting Loss of New Messages

With `DROP`, when an address is full, the broker can **discard new messages** instead of enqueuing them or returning full errors to producers. A producer observing `send` return normally **has no proof the queue accepted the message**.

```text
Producer: send(eventId=E-9001) -> no error seen
Broker:   address full, policy DROP -> message not routed to queue
Consumer: never receives E-9001
```

On a lab queue **with no consumers** receiving N sends, pending messages can be fewer than N once DROP engages. Do not expect it to stop at an exact message number: message metadata, batching, client buffers, and accounting thresholds shift the cutoff point.

`DROP` makes sense only when there is an **explicit product decision allowing data loss**, such as replaceable telemetry, aggregatable metrics, or best-effort data where speed outweighs completeness. Never use DROP for billing, financial transactions, orders, or auditable events.

**DROP is not sampling:** the broker does not guarantee a representative sample distribution. It drops messages arriving while full, which can bias heavily toward load spikes. If deterministic/random sampling is needed, implement sampling in the application or a dedicated pipeline.

### 6.1. Comparing the Four Policies at the Same Threshold

| Criterion | `PAGE` | `BLOCK` | `FAIL` | `DROP` |
|---|---|---|---|---|
| New message when address full | Routed to paging path | Waits/throttles producer | Rejected with error | Discarded |
| Signal to producer | Sends keep succeeding; monitor paging | Rising latency/backpressure | Clear error if client awaits feedback | May give no loss indication |
| Primary risk | Full disk, I/O, growing backlog | Exhausted producer threads/timeouts | Retry storm on blind app retries | Silent data loss |
| Pre-existing messages | Remain per lifecycle/policy | Not deleted by BLOCK | Not deleted by FAIL | Not deleted by DROP |
| App requirements | Capacity planning, lag/disk alerts | Deadlines, flow control, backpressure handling | Durable retries, error classification | Loss tolerance, loss-tracking telemetry |
| Best-fit scenario | Bursts bufferable on disk | Sender can be slowed down | Explicit rejection required | Best-effort where events can be dropped |

## 7. Java/JMS Lab: Generating Pressure and Proving Each Policy's Behavior

The goal of this lab is **not just reading config, but observing actual outcomes**:

- No consumers running while the producer sends fast enough to exceed `max-size-bytes`.
- Sending `PERSISTENT` messages with the native Artemis client configured to wait for broker confirmation to minimize buffering noise.
- Tagging `runId` and `sequence` to reconcile total sent, queue-accepted, and consumed messages.
- After each policy change, test on a **clean lab** broker/queue and inspect server metrics before starting consumers.

### 7.1. Maven Project

Example uses JDK 17, Jakarta Messaging (`jakarta.jms`), and a compatible Artemis client. Version `2.38.0` simply pins the dependency in the example; real environments must select mutually tested client/server versions.

Create `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>artemis-address-full-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <artemis.version>2.38.0</artemis.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>${artemis.version}</version>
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
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

### 7.2. Single Program for Both Sending and Draining

Create `src/main/java/AddressFullProbe.java`:

```java
import jakarta.jms.BytesMessage;
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Arrays;
import java.util.concurrent.TimeUnit;

public final class AddressFullProbe {
    private static final String ADDRESS = "lab.flow.orders";

    public static void main(String[] args) throws Exception {
        boolean isSend = args.length == 4 && "send".equals(args[0]);
        boolean isDrain = args.length == 2 && "drain".equals(args[0]);
        if (!isSend && !isDrain) {
            throw new IllegalArgumentException(
                "Usage: send <runId> <count> <bodyBytes> | drain <maxCount>");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String user = System.getenv().getOrDefault("BROKER_USER", "lab");
        String password = System.getenv("BROKER_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Set BROKER_PASSWORD");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        // Helps client observe durable send confirmation from server.
        factory.setBlockOnDurableSend(true);

        Connection connection = factory.createConnection(user, password);
        try {
            if (isSend) {
                int count = Integer.parseInt(args[2]);
                int bytes = Integer.parseInt(args[3]);
                if (count < 1 || count > 10000 ||
                        bytes < 1 || bytes > 1048576) {
                    throw new IllegalArgumentException(
                        "count in 1..10000; bodyBytes in 1..1048576");
                }
                sendBatch(connection, args[1], count, bytes);
            } else {
                int limit = Integer.parseInt(args[1]);
                if (limit < 1 || limit > 10000) {
                    throw new IllegalArgumentException("maxCount in 1..10000");
                }
                drain(connection, limit);
            }
        } finally {
            connection.close();
            factory.close();
        }
    }

    private static void sendBatch(Connection connection, String runId,
                                  int count, int bodyBytes)
            throws JMSException {
        Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue destination = session.createQueue(ADDRESS);
            MessageProducer producer = session.createProducer(destination);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                producer.setTimeToLive(0L);
                byte[] payload = new byte[bodyBytes];
                Arrays.fill(payload, (byte) 0x41); // 'A'

                for (int i = 1; i <= count; i++) {
                    BytesMessage message = session.createBytesMessage();
                    message.writeBytes(payload);
                    message.setStringProperty("runId", runId);
                    message.setIntProperty("sequence", i);

                    long started = System.nanoTime();
                    try {
                        producer.send(message);
                    } catch (JMSException failure) {
                        System.err.printf(
                            "SEND_ERROR runId=%s seq=%d type=%s detail=%s%n",
                            runId, i, failure.getClass().getSimpleName(),
                            failure.getMessage());
                        throw failure;
                    }
                    long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - started);
                    if (i == 1 || i % 10 == 0 || i == count) {
                        System.out.printf(
                            "SEND_CALL_RETURNED runId=%s seq=%d callMs=%d%n",
                            runId, i, elapsedMs);
                    }
                }
            } finally {
                producer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void drain(Connection connection, int maxCount)
            throws JMSException {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(ADDRESS);
            MessageConsumer consumer = session.createConsumer(queue);
            try {
                connection.start();
                int processed = 0;
                while (processed < maxCount) {
                    Message message = consumer.receive(2000L);
                    if (message == null) {
                        break;
                    }
                    // Lab: commit immediately; production commits only when
                    // business processing succeeds with idempotency.
                    session.commit();
                    processed++;
                    if (processed <= 5 || processed % 10 == 0) {
                        System.out.printf(
                            "DRAINED runId=%s seq=%d count=%d%n",
                            message.getStringProperty("runId"),
                            message.getIntProperty("sequence"),
                            processed);
                    }
                }
                System.out.println("DRAIN_TOTAL=" + processed);
            } finally {
                consumer.close();
            }
        } finally {
            session.close();
        }
    }
}
```

**Why print `SEND_CALL_RETURNED` instead of `PERSISTED`?** To avoid overclaiming about the data. Java `send` returns according to provider/settings; policies, protocols, disk, and transactions still govern whether a message truly enters the backlog and survives failures. With `DROP` in particular, the app may see no exception even when messages are never routed.

**Why does `drain` commit immediately?** This is a test to relieve queue pressure; it **does not simulate business processing**. Running `drain` confirms messages as consumed, so use only the lab queue and never run this command on a production backlog.

### 7.3. Preparing Run Commands

On Bash/WSL:

```bash
export BROKER_URL='tcp://localhost:61616'
export BROKER_USER='lab'
export BROKER_PASSWORD='replace-with-your-lab-password'

# One test send run on an empty lab queue:
mvn -q compile exec:java \
  -Dexec.mainClass=AddressFullProbe \
  -Dexec.args="send page-01 200 4096"

# Run only when you want to consume the lab backlog:
mvn -q compile exec:java \
  -Dexec.mainClass=AddressFullProbe \
  -Dexec.args="drain 200"
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://localhost:61616'
$env:BROKER_USER = 'lab'
$env:BROKER_PASSWORD = 'replace-with-your-lab-password'

mvn -q compile exec:java -Dexec.mainClass=AddressFullProbe -Dexec.args="send page-01 200 4096"
mvn -q compile exec:java -Dexec.mainClass=AddressFullProbe -Dexec.args="drain 200"
```

**Note before testing BLOCK:** `send ... 200 4096` can leave the process waiting once the address is full. Run the producer in **Terminal A**, and proactively open **Terminal B** to run `drain 200` to relieve pressure; do not mistake a silent waiting process for completion. Use an isolated lab environment; without a consumer/drain path, sending can stall for a long time.

### 7.4. Four Verification Scenarios

| Effective Policy | Action on Initially Empty Lab Queue | Producer Observation | Broker Observation |
|---|---|---|---|
| **PAGE** | No consumer; send 200 × 4096 bytes | `send` keeps completing if disk/resources suffice | Address enters paging state; page files may appear/grow; queue holds backlog |
| **BLOCK** | No consumer; send 200 × 4096 bytes, then drain from Terminal B | Sends slow/stall at some `send`; resume when consumer commits | Address usage climbs then drops; queue receives released messages allowing sends to resume |
| **FAIL** | No consumer; send 200 × 4096 bytes | `SEND_ERROR`/`JMSException` once full, on feedback-waiting send path | Rejected messages do not enter queue; earlier messages remain |
| **DROP** | No consumer; send 200 × 4096 bytes | Many or all calls may return without exception | Messages stored in queue are **fewer** than send count once drop engages |

These are **qualitative outcomes**, without claiming an exact message count per policy. Message overhead, byte accounting, batching, global policies, transport, and broker version all influence the exact full point. If a test does not behave as expected, verify that the address setting applied properly, the queue was clean, no global limit triggered first, no other consumer was draining, and which policy is active.

#### PAGE Case: Observing Paging and Draining Backlog

1. Choose `PAGE`; verify paging storage has room and the policy is loaded.
2. Run `send page-01 200 4096` with no consumers.
3. In the Artemis console/JMX/management API, inspect **paging** status, page file count, address memory usage, and message count for `lab.flow.orders`.
4. Run `drain 200` and watch the backlog drop, cursors advance, and page files gradually get reclaimed once no queue needs them.
5. If page files do not shrink, check for other queues/subscriptions, pending ACK/delivering messages, or ongoing cleanup tasks; **never delete files manually**.

#### BLOCK Case: Proving Backpressure

1. Choose `BLOCK` and start with a clean lab broker/queue.
2. Terminal A: `send block-01 200 4096`. Record the last printed `seq` and per-send duration.
3. Once the producer stalls, Terminal B: run `drain 200`; if `drain` exits early while the publisher still has items, run it again to clear the backlog.
4. The producer should resume printing `SEND_CALL_RETURNED` once queue usage drops; compare latency before and after full.
5. If the producer still makes no progress, check delivering-but-unACKed messages, global limits, disk-full state, and connection state rather than rushing to delete messages.

#### FAIL Case: Errors Must Be Handled by the Application

1. Choose `FAIL`; keep consumers off.
2. Run `send fail-01 200 4096`.
3. With the producer configured to await broker confirmation, expect `JMSException` once sending exceeds the threshold. Record the failed `seq`, error message, and broker message count.
4. Verify messages sent **before** the error remain in the queue; rejected messages are not in the DLQ.
5. Design publishers with an outbox/backoff retry using a stable ID for unconfirmed `seq` values; avoid a `catch → resend immediately` loop.

#### DROP Case: Detecting "Silent False Success"

1. Choose `DROP`; verify the test queue is empty and producers are not blocked by other limits.
2. Run `send drop-01 200 4096`; record total `send` calls that returned.
3. Use an Artemis queue browser/management tool to inspect remaining `runId`/`sequence` properties; identify missing sequences.
4. Do not run `drain` before browsing if you need evidence of dropped sequences.
5. Explain why `send()` returning cannot serve as a reliable delivery guarantee under this policy.

### 7.5. Properly Classifying Test Errors

**`JMSException` does not automatically mean `FAIL` triggered.** It can also result from bad credentials, network loss, a missing queue, journal errors, or server rejections when disk nears capacity. Cross-check broker logs, error codes/exceptions, and address state. Likewise, a hanging `send` does not prove `BLOCK`: the broker could be down, the network unreachable, the connection pool exhausted, or a transaction waiting.

Tests generating many messages can leave backlogs and paging files behind. Afterward, use `drain` strictly on the lab queue and observe broker page cleanup, or reset the **lab instance** via controlled stop/backup/cleanup procedures; never run `docker volume rm` or delete journals on a broker holding data you need to keep.

## 8. Watching Three Things Properly: Memory, Paging/Storage, and Producer Signals

A system can be paging successfully yet running out of disk, or below its address threshold yet stalled by global resources. Thus **looking only at queue length is never enough**.

| Observation Group | Metrics / State to Check in Artemis Management (Names Vary by Version) | Interpretation |
|---|---|---|
| **Address** | Address size/memory usage, paging flag, page count, queue bindings | Is threshold reached, is PAGE active, which queues hold backlog |
| **Queue** | Message count/ready, delivering count, consumer count, messages added/acknowledged | Does ingress exceed processing, do ACKs free resources |
| **Paging store** | Page file size/count, disk I/O, page read/write latency | Is PAGE shifting pressure from RAM to disk |
| **Broker-wide** | Global memory usage, JVM heap/GC, paging directory disk usage, storage limits | Bottleneck may lie outside a single address |
| **Producer** | `send` p50/p95/p99 latency, success/failure counts, pending/in-flight, timeouts, callback errors | Distinguishes BLOCK, FAIL, transport, and client buffers |
| **Consumer** | Commit/ACK throughput, processing latency, rollbacks/redeliveries, DLQ/expiry | Confirms backlog can genuinely drain |
| **Business** | Events published, events reaching queue, events processed, missing sequence/event IDs | Essential when using DROP or retries that create duplicates |

### 8.1. Diagnosing When the Broker Suddenly Slows Down

```mermaid
flowchart TD
    A["Producer send latency rises / errors"] --> B{"Address usage near threshold?"}
    B -->|"No"| C["Check global memory, disk,<br/>network, auth, broker health"]
    B -->|"Yes"| D{"Which policy applies?"}
    D -->|"BLOCK"| E["Measure blocked producers,<br/>consumer ACK throughput"]
    D -->|"PAGE"| F["Measure page files, disk I/O,<br/>consumer lag, disk headroom"]
    D -->|"FAIL"| G["Inspect broker rejections,<br/>producer retry/outbox"]
    D -->|"DROP"| H["Reconcile event IDs,<br/>count missing messages"]
```

#### Recommended Alerts and Actions

- **PAGE:** alert on page storage growth rate and **time remaining until volume exhaustion**, not just total bytes. You may need to add capacity, scale consumers, throttle producers, or isolate slow subscribers. Never delete page files actively used by the broker.
- **BLOCK:** alert on waiting threads/sends, p99 send latency, and in-flight HTTP requests. If the broker cannot relieve pressure, throttle ingress instead of opening unbounded producers.
- **FAIL:** alert on rejection rates and outbox/retry lag. Retries must use backoff/jitter and durability; treat it as recoverable overload rather than logging "event sent" and ignoring errors.
- **DROP:** alert based on reconciling **producer event IDs/counters against queue/consumer counters**. Send-exception counters alone can read zero even while data is discarded.

**Do not equate ready queue count with total backlog:** delivering, scheduled/redelivery, or paged messages may be displayed differently depending on management tools. When page count is high while ready count looks small, inspect cursors, queue bindings, ACKs, and metric consistency before assuming data was lost.

## 9. When Multiple Settings Interact: Commonly Misdiagnosed Issues

### 9.1. Global Memory Limits Can Trigger Pressure Before Address Thresholds

If a broker hosts multiple addresses, `global-max-size` can create aggregate pressure **before** `lab.flow.orders` hits its own `max-size-bytes`. When test results diverge from the table, inspect global usage and other addresses holding messages. Avoid comparing policies on a broker carrying non-lab traffic.

### 9.2. Disk Full Is a Different Failure from Address Full

PAGE can keep writing page files until disk safeguards or storage limits intervene. When disk hits its threshold, the broker may block/reject operations or raise other errors depending on configuration. **Do not claim PAGE guarantees sends always succeed.** A tight disk can also affect journals/transactions across the whole broker, not just the paging address.

### 9.3. Send Return/Callback and Transaction Commit Are Different Milestones

With asynchronous sending and client buffering, API calls can return **before the broker finishes admitting the message**; errors may arrive later. With `SESSION_TRANSACTED` producers, `send` outcomes also depend on `commit()`. That is why the comparison table in this lesson uses **non-transacted, persistent producers awaiting durable confirmation** to keep broker reactions observable.

Do not assume `DROP` throws `JMSException`, nor assume `FAIL` always surfaces on the exact same Java line across every protocol/provider. When using AMQP/OpenWire/STOMP or other client versions, verify **how errors/backpressure propagate back to the client**; the address policy on the broker stays central, yet the API surface can differ.

### 9.4. A Broker Can Have Multiple Queues on One Address

With multicast or multiple bindings, a message creates more than one unit of work, and ACK rates differ across queues. One offline subscriber can prolong paging, impacting producers and healthy online subscribers alike. Never size address-full settings around the fastest consumer's throughput; account for the slowest subscriber and intentional cleanup of stale subscriptions.

### 9.5. Switching Policies on an Address with an Existing Backlog

Changing from PAGE to BLOCK/FAIL/DROP **does not automatically wipe** already-accepted messages, though it alters handling of **new messages** and paging data reclamation. If a paged backlog exists, do not assume paging files vanish instantly on policy change. Test in a staging replica or scheduled change window while monitoring backpressure, page cursors, and recovery.

## 10. Design Decisions Based on Business Goals

| Flow Type | Priority | Policy to Consider | Mandatory Additional Safeguards |
|---|---|---|---|
| Payments, orders requiring every message preserved | Zero lost events; latency tolerable | `PAGE` with sufficient disk/persistence; or `BLOCK/FAIL` if upstream/outbox handles it well | Stable event IDs, idempotency, disk/paging alerts, durable retries |
| Front-end services requiring fast timeouts | Must not hold HTTP requests indefinitely | `FAIL` if feedback/outbox recording exists | Quotas, retry backoff, circuit breakers, 429/503 or pending status |
| Rate-controllable batch producers | Can wait for consumers to catch up | `BLOCK` | Reasonable deadlines, bounded concurrency, latency monitoring |
| Bursty event ingestion with reliable storage | Absorb bursts without immediately failing producers | `PAGE` | Disk capacity, I/O, and backlog drain time |
| Best-effort reproducible telemetry | Speed prioritized over completeness | `DROP` only if explicitly permitted | Loss metrics, upstream sampling, data quality flags |

### 10.1. Brief Comparison with ActiveMQ Classic

**Artemis `address-full-policy` is not an attribute used directly in ActiveMQ Classic.** Classic has its own `systemUsage`, `memoryUsage`, `storeUsage`, `tempUsage`, and `producerFlowControl`/destination policies. While both brokers support backpressure, their configuration and semantics differ.

Example **Classic** configuration (illustrating only one aspect of flow control, not a full equivalent to Artemis's four policies):

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue=">" producerFlowControl="true"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

When migrating Classic → Artemis, translate **functional requirements** (block, reject, page, allow loss) and test matrices—**do not copy setting names**. Classic's `producerFlowControl=true` is not Artemis `PAGE`; Classic's `storeUsage` is not Artemis `max-size-bytes`.

## 11. Practice Exercises with Verification Criteria

1. **PAGE and disk headroom:** select `PAGE` and send 200 messages of 4 KiB to an empty lab queue. Record page file count and disk usage before/after sending, then drain. Why does `max-size-bytes=64 KiB` not cap total disk usage at 64 KiB?
2. **BLOCK and drain:** select `BLOCK`, run producer in Terminal A and consumer in Terminal B. Measure p95 `send` latency before and after the consumer commits. Explain why `consumer.connect()` without ACKs does not necessarily relieve pressure.
3. **FAIL and durable retry:** select `FAIL`. When the producer gets `JMSException` due to full address, design an outbox retaining event IDs with exponential backoff retries. How do you distinguish capacity errors from auth/connection errors?
4. **DROP and sequence reconciliation:** select `DROP` and save `runId`/`sequence` across 200 sends. Browse the queue via management (without ACKing) and identify missing sequences. Why do `send` return counts fail to reflect actually stored messages?
5. **Slow multicast:** simulate an address with two subscription queues and pause one consumer. Watch paging while the remaining consumer finishes everything. Why can page files be retained for a long time?
6. **Global threshold:** configure a lab broker with two addresses receiving load simultaneously; vary `global-max-size` within test bounds. Why can address-full policies behave differently from an isolated single-address run?
7. **Production sizing:** ingress 5,000 messages/second, normal consumer processing 4,500/second, average message 2 KiB. Compute payload backlog growth at **roughly 1,000 KiB/s**, excluding metadata/copies/journals. For a 30-minute outage, estimate accumulated payload and propose PAGE/BLOCK/FAIL along with alerts/storage reserves; explain why this figure must not be treated as exact physical file size.

### Lab Acceptance Checklist

- [ ] Can distinguish address memory threshold, page file size, global memory limit, and disk capacity.
- [ ] Can explain each policy (`PAGE`, `BLOCK`, `FAIL`, `DROP`) and its business risks.
- [ ] Know how to configure `<address-setting>` in Artemis `broker.xml` and verify the effective setting.
- [ ] Have test results sending `PERSISTENT` messages, measuring latency/exceptions, and observing queue/paging metrics for each policy.
- [ ] Do not equate `send()` returning with consumer receipt or guaranteed storage under `DROP`.
- [ ] Can design producer and broker safeguards: timeouts, backpressure, durable retries, idempotency, and disk alarms.
- [ ] Can distinguish Artemis address-full mechanics from ActiveMQ Classic producer flow control.

**Conclusion:** `PAGE` shifts backlogs to disk without removing resource limits; `BLOCK` requires senders to tolerate backpressure; `FAIL` rejects explicitly so apps can react; `DROP` intentionally trades away completeness. Sound engineering is not picking a single value in `broker.xml`—it requires aligning **business goals, producer feedback paths, capacity limits, and end-to-end verification**.
