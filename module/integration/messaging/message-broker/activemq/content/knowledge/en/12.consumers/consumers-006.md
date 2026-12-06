# Exclusive Consumer, Consumer Priority, and Broker-Level Limits

> **Chapter:** Consumer  
> **Scope:** Message distribution on **one queue** with multiple consumers, focusing on **exclusive consumer**, **consumer priority**, failover, and limitations of **Apache ActiveMQ Classic** vs. **ActiveMQ Artemis**. Java examples use **ActiveMQ Classic 5.x / `javax.jms` / OpenWire**; Artemis configuration is kept separate to avoid mixing the two implementations.

## 1. Scenario: Needing a Primary Worker and a Standby Worker

Suppose an invoicing service has three worker instances running. Operations wants **worker A to take the work**, with worker B taking over only when A stops. With standard *competing consumers*, the broker can split messages across multiple workers. Two common dispatch-control mechanisms in the ActiveMQ ecosystem are:

- **Exclusive consumer:** at any given time, the broker selects one active consumer to **dispatch** queue messages under exclusive rules; other consumers act as standbys ready to take over.
- **Consumer priority:** the broker **prefers** higher-priority consumers when dispatching; lower-priority consumers can still receive messages under certain conditions, especially when higher-priority consumers cannot accept more or messages were already pre-allocated.

These two mechanisms serve different operational goals. **Exclusive** fits when you want a single active consumer at a time; **priority** fits when you want to favor a primary worker group while allowing fallback workers when the primary group lacks capacity.

```mermaid
flowchart LR
    P["Producer"] --> Q[("Queue: billing.jobs")]
    Q -->|"Exclusive: current owner"| A["Consumer A — active"]
    Q -.->|"Standby, waiting for takeover"| B["Consumer B"]
    Q -.->|"Standby"| C["Consumer C"]
    A -.->|"Disconnects"| F["Broker elects new consumer"]
    F --> B
```

**Critical limitation:** being the *active dispatch owner* **does not mean** the consumer holds a safe distributed lock on a database or external resource. On network glitches, the old worker can keep executing tasks it already received while the new worker begins receiving redelivered messages from the broker. Therefore, you still need idempotency, data constraints, or **fencing tokens** if an operation strictly requires only one writer at a time.

### Objectives After This Article

1. Distinguish **exclusive consumer** from **consumer priority**, **JMS message priority**, and **message groups**.
2. Use **ActiveMQ Classic** destination options to create two exclusive workers or two workers with different priorities.
3. Explain why prefetch, in-flight messages, ACK/commit, network faults, and failover make observed behavior differ from naive expectations.
4. Read **Artemis exclusive queue** configurations without mistakenly applying Classic syntax.
5. Design takeover tests, measure recovery latency, avoid duplicate processing, and recognize each broker's limits.

## 2. Four Easily Confused Concepts

| Mechanism | Target being controlled | Primary effect | What is **not** guaranteed |
|---|---|---|---|
| **Exclusive consumer** | Which consumer receives messages from **the same queue** | Concentrates dispatch on one active consumer; provides standby | Does not ensure only one process system-wide executes business logic; does not eliminate duplicates |
| **Consumer priority** | Priority order **among consumers** | Dispatch favors higher-priority consumers | Not a fixed-ratio load balancer; not strict active/standby |
| **JMS message priority** | Priority **among messages** (JMS 0 to 9) | Broker may select higher-priority messages first | Does not decide which consumer is favored; does not guarantee completion order |
| **Message group (`JMSXGroupID`)** | Affinity of **messages in the same group** | Keeps a group pinned to a consumer, aiding keyed processing | Does not make the whole queue exclusive; creates no lock or multi-message transaction |

For example, you might configure:

```java
// MESSAGE priority: set on producer, standard JMS API.
producer.setPriority(8);

// Classic consumer priority: ActiveMQ Classic-SPECIFIC option.
Queue preferredQueue = session.createQueue(
        "billing.jobs?consumer.priority=10");
```

The values `8` and `10` do not mean the same thing. **JMS message priority** spans 0–9, whereas **Classic consumer priority** is a consumer-side property with an implementation-defined range and handling. Do not add "message priority + consumer priority" assuming the broker dispatches by that sum.

### 2.1 "One Consumer" Refers to Dispatch, Not Business Completion

```mermaid
sequenceDiagram
    participant B as Broker
    participant A as Consumer A
    participant C as Consumer B
    participant DB as Database
    B->>A: Dispatch job-42 (A is exclusive owner)
    A->>DB: Write business state for job-42
    DB-->>A: Commit succeeds
    Note over A,B: Connection drops before JMS ACK/commit
    B->>C: Redeliver job-42 after failover
    C->>DB: Attempt to reprocess job-42
    Note over DB,C: Unique eventId / idempotency blocks duplicate write
    C->>B: ACK/commit
```

The broker may dispatch a message to **one consumer at a time**, yet business logic can still re-run when ACK status is uncertain. If the producer also retries, **two message copies with the same eventId** but different `JMSMessageID`s can appear. Thus, protect at the **business key**, not by treating exclusive as an exactly-once mechanism.

## 3. ActiveMQ Classic: How Is an Exclusive Consumer Selected?

### 3.1 Enabling Exclusive on the Consumer Side

ActiveMQ Classic supports **destination options** on the queue used by the consumer:

```java
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import org.apache.activemq.command.ActiveMQQueue;

// Apply the option only on the consumer's destination.
Queue queue = new ActiveMQQueue(
        "lab.exclusive.jobs?consumer.exclusive=true");
MessageConsumer consumer = session.createConsumer(queue);
```

Producers send to the **physical queue name**, without attaching consumer options:

```java
Queue sendQueue = session.createQueue("lab.exclusive.jobs");
producer.send(sendQueue, message);
```

When multiple exclusive consumers register on the queue on **the same Classic broker**, the broker elects one preferred consumer as active according to its dispatch logic; the other exclusive consumers stay in standby. When the current owner disconnects or is removed by the broker, the broker can elect a remaining consumer to continue receiving.

**Do not assume** the broker immediately transfers every message or that calling stop guarantees instant standby takeover. Disconnect detection, redelivery of unACKed messages, prefetch, and transport latency all affect takeover. For messages already processed in the DB whose ACK was lost, the new consumer must tolerate duplicate delivery.

### 3.2 Is Exclusive Configured on the Queue or on the Consumer?

In Classic, this is a **consumer-level option**, allowing only configured clients to request exclusive behavior. The state tracks **who is registered and whom the broker dispatches to**, not an independent singleton lock like a database lock record.

On a live queue, avoid arbitrarily mixing exclusive and normal consumers: behavior must be checked per version and connection/dispatch timing, especially if messages are already **in-flight** before the exclusive consumer arrives. For verifiable active/standby design, use a dedicated queue, have the entire worker group follow the **same exclusive policy**, and run disconnect tests.

**Scope condition:** this mechanism coordinates consumers seeing **the same queue entity on the same broker**. In a network of brokers or multiple independent queues sharing a name, never assume one consumer is the global owner across the cluster. You must analyze topology, forwarding, HA, and how messages traverse each broker.

### 3.3 When Is Exclusive Useful?

- Processing a sequential stream of tasks needing no consumer-level parallelism, while keeping a **standby worker** pre-connected.
- Legacy systems struggling with concurrent execution that want to reduce operational contention.
- Migration phases when swapping an active worker without prolonged service interruption.

**Not the default choice** for high-volume workloads: exclusive caps throughput at the capacity of one active consumer. If you need high throughput and only require ordering **per order/account**, evaluate **message grouping**, multiple queues/partitions, or version checks instead of funneling all work through a single consumer.

## 4. ActiveMQ Classic: Consumer Priority Is Dispatch Preference

### 4.1 Configuring Priority

ActiveMQ Classic lets you set priority on the consumer destination:

```java
// Primary consumer with high priority.
Queue high = new ActiveMQQueue(
        "lab.priority.jobs?consumer.priority=10");
MessageConsumer mainWorker = session.createConsumer(high);

// Backup consumer with low priority.
Queue low = new ActiveMQQueue(
        "lab.priority.jobs?consumer.priority=-10");
MessageConsumer fallbackWorker = backupSession.createConsumer(low);
```

Here `session` and `backupSession` are **two independent JMS sessions**; in real apps, prefer running each worker in its own process so a single process crash doesn't take down both primary and backup. Default Classic consumer priority is typically **0** when unspecified. Use small test values like `10` and `-10`; do not assume larger numbers yield higher throughput or unbounded priority.

**Expected behavior:** the broker favors higher-priority consumers in dispatch; lower-priority consumers can receive when higher-priority ones are unavailable or unable to accept more. However, this is **relative dispatch preference**, not a guarantee that low-priority consumers **never** receive messages while high-priority ones remain connected.

### 4.2 Why Can Lower-Priority Consumers Still Receive?

Typical causes:

1. **Arrival order:** the lower-priority worker registered before the higher-priority one, so it already received/prefetched messages.
2. **Capacity of high-priority worker:** when the high-priority consumer is busy, out of credits, or its buffer is full, the broker may assign work to another consumer per dispatch logic.
3. **Prefetch/in-flight:** messages already dispatched to low-priority do not automatically "migrate" to high-priority just because high-priority connected.
4. **ACK/transaction:** messages awaiting commit may be redelivered after rollback/disconnect; redelivery and completion order do not necessarily follow initial priority order.
5. **Multiple queues/brokers:** "high priority" only applies within the scope where the dispatcher compares consumers actively competing on the same queue.

**Starvation:** if high-priority can always absorb the full workload, low-priority may wait indefinitely without receiving messages. That may be intentional for active/backup setups, but unsuitable when aiming to share load across two worker pools.

### 4.3 Prefetch Changes Observations

In Classic, **queue prefetch** sets how many messages the broker can push ahead for the client to buffer. With high prefetch, a slow worker can hold many unprocessed messages while others sit idle. When verifying priority or exclusive behavior, set a small prefetch to simplify analysis:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(url);
ActiveMQPrefetchPolicy prefetch = new ActiveMQPrefetchPolicy();
prefetch.setQueuePrefetch(1);
factory.setPrefetchPolicy(prefetch);
```

**Lowering prefetch to 1** makes pre-buffering effects easier to observe; this is a **Classic client factory** setting, not a message size limit or a generic Artemis setting. The trade-off can be reduced throughput under high network latency. `prefetch=1` **does not** guarantee round-robin, fairness, or global exclusivity.

## 5. Java JMS Lab on Classic: Comparing Exclusive and Priority

Goal: run **two consumer processes** on the same queue and observe differences between the two modes. Uses ActiveMQ Classic 5.x, JDK 17, Gradle 8.x, OpenWire at `tcp://127.0.0.1:61616`. Broker credentials come from environment variables if set. This hands-on uses the **`javax.jms`** namespace of the Classic 5.x client; do not apply verbatim to the Artemis Jakarta client.

### 5.1 Create the Gradle Project

```text
classic-consumer-routing/
├── settings.gradle
├── build.gradle
└── src/main/java/lab/ConsumerRoutingLab.java
```

`settings.gradle`:

```groovy
rootProject.name = 'classic-consumer-routing'
```

`build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.activemq:activemq-client:5.18.3'
    runtimeOnly 'org.slf4j:slf4j-simple:1.7.36'
}

application {
    mainClass = 'lab.ConsumerRoutingLab'
}
```

**Note:** versions in this lab are illustrative API milestones, not assertions of the latest or production-ready releases. For real usage, review compatibility and security patches for ActiveMQ Classic, Java, client libraries, and logging.

### 5.2 Complete Java Code

Create `src/main/java/lab/ConsumerRoutingLab.java`:

```java
package lab;

import java.util.Locale;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;
import org.apache.activemq.command.ActiveMQQueue;

public final class ConsumerRoutingLab {
    private static final String EXCLUSIVE_QUEUE = "lab.exclusive.jobs";
    private static final String PRIORITY_QUEUE = "lab.priority.jobs";

    private ConsumerRoutingLab() { }

    public static void main(String[] args) throws Exception {
        if (args.length < 3 || args.length > 4) {
            usage();
            return;
        }
        String operation = args[0].toLowerCase(Locale.ROOT);
        String strategy = args[1].toLowerCase(Locale.ROOT);
        if (!("send".equals(operation) || "work".equals(operation))
                || !("exclusive".equals(strategy)
                || "priority".equals(strategy))) {
            usage();
            return;
        }
        String queueName = "exclusive".equals(strategy)
                ? EXCLUSIVE_QUEUE : PRIORITY_QUEUE;

        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // Low prefetch for clear observation when testing two consumers.
        ActiveMQPrefetchPolicy policy = new ActiveMQPrefetchPolicy();
        policy.setQueuePrefetch(1);
        factory.setPrefetchPolicy(policy);

        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                if ("send".equals(operation)) {
                    if (args.length != 3) {
                        usage();
                        return;
                    }
                    int count = Integer.parseInt(args[2]);
                    if (count < 1 || count > 1000) {
                        throw new IllegalArgumentException(
                                "count must be 1..1000");
                    }
                    Queue sendQueue = session.createQueue(queueName);
                    send(session, sendQueue, count);
                } else {
                    String workerId = args[2];
                    if (!workerId.matches("[A-Za-z0-9_-]{1,32}")) {
                        throw new IllegalArgumentException("Invalid workerId");
                    }
                    if ("exclusive".equals(strategy) && args.length != 3) {
                        usage();
                        return;
                    }
                    int priority = 0;
                    if ("priority".equals(strategy)) {
                        if (args.length != 4) {
                            usage();
                            return;
                        }
                        priority = Integer.parseInt(args[3]);
                        if (priority < -100 || priority > 100) {
                            throw new IllegalArgumentException(
                                    "lab priority must be -100..100");
                        }
                    }

                    String consumerOptions = "exclusive".equals(strategy)
                            ? "?consumer.exclusive=true"
                            : "?consumer.priority=" + priority;
                    Queue receiveQueue = new ActiveMQQueue(
                            queueName + consumerOptions);
                    connection.start();
                    work(session, receiveQueue, workerId);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void send(Session session, Queue queue, int count)
            throws JMSException {
        MessageProducer producer = session.createProducer(queue);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            for (int i = 1; i <= count; i++) {
                String jobId = String.format("job-%03d", i);
                TextMessage msg = session.createTextMessage(
                        "Generate invoice " + jobId);
                msg.setStringProperty("jobId", jobId);
                producer.send(msg);
            }
            session.commit();
            System.out.println("SENT " + count + " jobs");
        } finally {
            producer.close();
        }
    }

    private static void work(Session session, Queue queue, String workerId)
            throws Exception {
        MessageConsumer consumer = session.createConsumer(queue);
        long processingMs = Long.parseLong(env("LAB_PROCESS_MS", "1000"));
        if (processingMs < 0 || processingMs > 60000) {
            throw new IllegalArgumentException(
                    "LAB_PROCESS_MS must be 0..60000");
        }
        System.out.println(workerId + " listening on " + queue);
        try {
            while (true) {
                Message msg = consumer.receive(5000);
                if (msg == null) {
                    continue;
                }
                String jobId = msg.getStringProperty("jobId");
                try {
                    System.out.println(workerId + " PROCESSING " + jobId
                            + " redelivered=" + msg.getJMSRedelivered());
                    // Replace with idempotent business logic in real apps.
                    Thread.sleep(processingMs);
                    session.commit();
                    System.out.println(workerId + " COMMITTED " + jobId);
                } catch (InterruptedException e) {
                    session.rollback();
                    Thread.currentThread().interrupt();
                    return;
                } catch (Exception e) {
                    session.rollback();
                    System.err.println(workerId + " FAILED " + jobId
                            + ": " + e.getMessage());
                }
            }
        } finally {
            consumer.close();
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void usage() {
        System.out.println("Usage:");
        System.out.println(" send exclusive <count>");
        System.out.println(" work exclusive <workerId>");
        System.out.println(" send priority <count>");
        System.out.println(" work priority <workerId> <consumerPriority>");
    }
}
```

Each `work` command runs in a separate JVM, holding its own `Session` and consumer. `SESSION_TRANSACTED` requires committing **after processing** to acknowledge the message. In this example, processing is just `Thread.sleep`: a `COMMITTED` log proves the JMS transaction committed per API, **not** that an invoice was safely written to a database. The producer creates the queue **without consumer options**, and the two strategies use **two separate queues** to keep prior runs from polluting data.

### 5.3 Build and Launch

From the project directory, generate the Gradle Wrapper if needed:

```bash
gradle wrapper --gradle-version 8.10.2
gradle installDist
```

On Windows PowerShell use `.\gradlew.bat installDist`, and on Linux/macOS use `./gradlew installDist` once the wrapper exists. `installDist` generates an application launcher with dependencies, letting you run two independent JVMs without spinning up multiple Gradle daemons during testing.

**Linux/macOS — exclusive experiment (three terminals):**

```bash
# Terminal A: consumer A
./build/install/classic-consumer-routing/bin/classic-consumer-routing work exclusive A

# Terminal B: consumer B
./build/install/classic-consumer-routing/bin/classic-consumer-routing work exclusive B

# Terminal C: producer (after both workers connect)
./build/install/classic-consumer-routing/bin/classic-consumer-routing send exclusive 12
```

**Windows PowerShell — corresponding commands:**

```powershell
# Terminal A
.\build\install\classic-consumer-routing\bin\classic-consumer-routing.bat work exclusive A
# Terminal B
.\build\install\classic-consumer-routing\bin\classic-consumer-routing.bat work exclusive B
# Terminal C
.\build\install\classic-consumer-routing\bin\classic-consumer-routing.bat send exclusive 12
```

A **possible** observed result:

```text
Terminal A: A PROCESSING job-001 ...; A COMMITTED job-001; ...
Terminal B: B listening on lab.exclusive.jobs?consumer.exclusive=true
```

When both consumers are exclusive on **one broker**, only one consumer normally receives new messages; the other waits. Whether A or B becomes active depends on connection/dispatch timing and broker mechanics, not alphabetical order of `workerId`. Use an empty test queue or fresh name to avoid in-flight messages from prior runs.

**Takeover experiment:** while the active consumer is in `PROCESSING` before committing, kill that exact process to simulate connection loss; observe the standby worker picking up new messages and potential redelivery of the in-flight message. Wait for the broker to detect the dropped connection—do not assume instant failover. Never run this test on a production queue.

### 5.4 Consumer Priority Experiment

**Linux/macOS:**

```bash
# Terminal A: high-priority worker
./build/install/classic-consumer-routing/bin/classic-consumer-routing work priority PRIMARY 10

# Terminal B: low-priority worker
./build/install/classic-consumer-routing/bin/classic-consumer-routing work priority BACKUP -10

# Terminal C
./build/install/classic-consumer-routing/bin/classic-consumer-routing send priority 30
```

**Windows PowerShell:**

```powershell
.\build\install\classic-consumer-routing\bin\classic-consumer-routing.bat work priority PRIMARY 10
.\build\install\classic-consumer-routing\bin\classic-consumer-routing.bat work priority BACKUP -10
.\build\install\classic-consumer-routing\bin\classic-consumer-routing.bat send priority 30
```

Expectation: `PRIMARY` is favored in dispatch, though you must not assume a strict rule that "30/30 jobs must belong to PRIMARY". Experiment further by increasing `LAB_PROCESS_MS` for PRIMARY from 1,000 to 5,000 while keeping BACKUP fast, then send a new batch on an empty queue: how much BACKUP receives can shift depending on PRIMARY's capacity, prefetch, and broker priority handling.

To set environment variables **per terminal**:

```powershell
# PowerShell, set before running one worker
$env:LAB_PROCESS_MS = "5000"
```

```bash
# Bash/Zsh
export LAB_PROCESS_MS=5000
```

**Test note:** sending a batch creates enough queue backlog to observe; sending messages one by one far apart can yield different output. Inspect **broker statistics** (queue size, consumer count, dispatched/in-flight, dequeue count) alongside `PROCESSING`/`COMMITTED` logs rather than drawing conclusions from one log alone.

## 6. Artemis: Exclusive Queue Is a Queue Attribute

**Artemis does not use the same configuration mechanism as Classic.** In Artemis, a queue itself can be declared **exclusive**. On an exclusive queue, the broker picks one consumer to dispatch from that queue; other consumers wait to take over if the owning consumer disconnects or is no longer selected. This is Artemis's characteristic **queue-level** expression.

Example **`broker.xml`** fragment:

```xml
<!-- Add to existing <addresses>, do not create duplicate address/queue. -->
<address name="lab.artemis.exclusive">
    <anycast>
        <queue name="lab.artemis.exclusive"
               durable="true"
               exclusive="true"/>
    </anycast>
</address>
```

In Artemis, do not misread this as "enabling exclusive for the whole address": an address can hold multiple queues, and exclusive is a **property of the specific queue**. A topic/subscription with multiple subscription queues will not turn into "one subscriber for the entire topic" just because one underlying queue is marked exclusive.

Some **address settings** in Artemis versions support default queue attributes for newly created queues; however, exact syntax (XML schema, auto-create, and management APIs) must be verified against your version. **Do not** pass Classic's `consumer.exclusive=true` option to Artemis JMS expecting equivalent behavior. On a running broker, inspect the queue via the management console/API to verify the exclusive flag **actually took effect**; editing XML without reloading/restarting may not apply it.

### 6.1 Consumer Priority in Artemis: Same Idea, Different Config

Artemis also has a **consumer priority** concept to prefer dispatching to certain consumers. However, **how the property is declared** varies by protocol and client (Core/JMS/AMQP...), as well as client/broker version. Classic's `consumer.priority=10` destination option is an **ActiveMQ Classic** mechanism—**not a standard JMS option and not portable** to Artemis.

Before deploying consumer priority to Artemis production, verify on your exact protocol:

1. Client creates the consumer with the priority attribute supported by your **Artemis client/protocol version**; confirm the broker actually receives the value.
2. Inspect consumer/queue details in the management API/console rather than assuming success just because the client didn't throw.
3. Create high- and low-priority consumers on the **same physical queue**; send messages after both have registered.
4. Test with the high-priority consumer fast/slow, disconnecting, and under backlog; record dispatch/in-flight and ACK counts.
5. Verify interactions with **exclusive queues**, consumer window/credits, and HA before combining them.

**Never assume** an Artemis consumer supports Classic's exact `consumer.priority` option string or priority range; if switching brokers, **write integration tests against the target broker** and configure according to your running version's documentation.

### 6.2 Configuration Scope Comparison Table

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Exclusive | Typically enabled via `consumer.exclusive=true` option on Classic consumer destination | **Exclusive queue**, e.g., `<queue exclusive="true">` in `broker.xml` |
| Priority | Classic consumer option `consumer.priority=10` | Consumer priority mechanism with API/protocol-specific configuration; verify per client/version |
| Dispatch buffer | ActiveMQ Classic client **Prefetch** | Artemis **Consumer window/credits** and flow control |
| Queue model | Classic JMS Queue destination | Artemis **address + ANYCAST queue** |
| Failover | Depends on client transport, broker topology, destination state | Depends on HA topology, session reconnect, and queue state |
| Portability | Client options are outside JMS standard | Exclusive queue/priority cannot be inferred directly from Classic config |

## 7. Failover, Ordering, and Guarantee Boundaries

### 7.1 Failover Preserves Messages, Not Owners

A concrete timeline:

```text
t0: A is active consumer; B is standby.
t1: Broker delivers job-007 to A.
t2: A updates the database, then loses connection before ACK.
t3: Broker detects A is unavailable, elects B.
t4: Broker redelivers job-007 to B.
t5: B checks processed_jobs for job-007 and skips the already-committed side effect.
t6: B ACKs/commits JMS to complete processing.
```

Steps `t2..t4` may not be instantaneous, especially during TCP half-open states, broker failover, or network partitions. **An exclusive consumer does not fence process A at the database**: A can keep executing even after the broker transfers delivery ownership to B. If you must guarantee only the current owner can write, use **leases + fencing tokens validated by the database/storage**, or transactions/unique constraints matching business requirements.

### 7.2 Never Promise Global FIFO Based on Exclusive Alone

Exclusive restricts how many consumers receive new messages from the same queue, which can **reduce** out-of-order processing compared to multiple competing consumers. However:

- Different producers can interleave messages; the broker does not automatically establish total business order across all producers.
- Message priority, scheduled delivery, expiration, selectors, rollback/redelivery, and prefetch can alter observed ordering.
- When an active consumer dies, redelivered messages can reappear after other messages were already processed or dispatched.
- If a worker offloads received items into a parallel thread pool, **completion order** can still invert.

If ordering is required **per customer/order** across many independent customers, consider `JMSXGroupID` or key-partitioned queues combined with storage sequence/version checks. A single exclusive consumer for an entire queue can become an unnecessary bottleneck.

### 7.3 ACK and Transactions Decide Where Duplicates Can Occur

| Mode | What the application controls | Failover limitation |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | JMS provider ACKs per receive/listener semantics. | Successful receive does not mean DB committed; subsequent failure can drop business work. |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()`. | ACK can cover multiple messages received on the same session; watch out when handling independently. |
| `SESSION_TRANSACTED` | `session.commit()`/`rollback()` confirms or releases messages in the JMS transaction for redelivery. | Does not automatically include the DB transaction; failure between the two commits can still cause duplicates. |

For workflows with side effects, the pragmatic design is usually **at-least-once + idempotency**: store `jobId/eventId` in a unique-key table within the same DB transaction as the business mutation, then ACK/commit JMS once data is safe. If JMS commit fails, redelivery simply detects the already-processed message and re-acknowledges.

## 8. Limits Across Multiple Brokers, Networks, and Client Protocols

### 8.1 Classic Network of Brokers Does Not Create a Global Exclusive Owner

Suppose two brokers A and B are linked by a **network connector**, both having destination queue `billing.jobs`. One exclusive consumer connects to broker A, another to broker B. **You cannot rely on identical queue names to claim only one consumer is active system-wide.** Brokers, network subscriptions, forwarding, demand routing, and failover can make messages/consumers visible in different scopes.

Architectural limits requiring topology verification:

| Goal | What must be verified |
|---|---|
| Only one active consumer on a queue | Consumers actually register on **the exact same physical queue** of the coordinating broker |
| Active/backup when a broker dies | Whether broker HA/failover transport migrates subscriptions/state; how duplicates/in-flight are handled |
| No duplicate processing across two sites | Storage-level idempotency/fencing, not just consumer options |
| Order preserved per entity | Application-level grouping/versioning; network dispatch can reorder |

An **Artemis HA cluster** also requires analyzing queue scope, replication/shared store, message redistribution, and per-queue exclusive policies. Two distinct queues on two nodes **do not merge into one global exclusive queue** merely by sharing a logical name.

### 8.2 The JMS API Does Not Standardize Exclusive or Consumer Priority

In `javax.jms` or `jakarta.jms`, `MessageConsumer` has no standard `setExclusive(true)` or `setPriority(...)` method to instruct the broker on owner election. The options shown here belong to ActiveMQ implementations; clients using AMQP, STOMP, MQTT, or bridges may lack support, use different syntax, or have different semantics.

Before migrating consumers from Classic to Artemis or from JMS to another protocol, verify:

1. How **queue/address routing** is configured.
2. How **exclusive** and **priority** are declared for that protocol/client.
3. Prefetch/credits/window, reconnect, redelivery, and ACK behavior.
4. Broker behavior when two consumers register, when the active consumer crashes, and when the broker restarts.
5. Exact metric/log/management APIs proving who is active and how many messages are in-flight.

### 8.3 Exclusive Is Not an Authorization Control

Even with an exclusive worker, the broker still needs:

- **Authentication/authorization:** workers may only consume from their designated queues, and producers may only send where permitted.
- **TLS/secret management:** avoid sharing credentials across all workers or exposing passwords in URIs/logs.
- **Rate/size/backlog limits:** exclusive can accumulate a large backlog if the active worker slows down.
- **Alerts and DLQ:** a poison message causing an exclusive worker to roll back repeatedly can block the entire stream.

Destination access control and database write permissions are **two separate security boundaries**. Consumer priority also grants no extra read/consume rights; a low-priority authorized client remains governed by ACLs.

## 9. Observability and Repeatable Testing

### 9.1 Metrics to Collect

| Metric | Meaning in this context |
|---|---|
| `consumerCount` | How many consumers are registered on the queue; **does not mean all are receiving dispatches** |
| `enqueueCount` / `dequeueCount` | Message volume entering and completing per broker semantics |
| `queueSize` | Pending backlog; steady growth warns active consumer lacks capacity or is stuck |
| `dispatch/inflight` | Messages delivered but not yet ACKed, critical during takeover |
| `redeliveryCount` / DLQ | Surfaces redelivered messages, business errors, or misconfigured retry policies |
| Time from **failure detection → takeover → first ACK** | Measures real recovery latency, not just standby log startup |
| Per-worker distribution | Verifies exclusive (one active) and priority (preference, not absolute) |

Metric names vary across Classic, Artemis, JMX, web consoles, and exporters. Include `jobId`, worker ID, timestamp, and `JMSRedelivered` in logs while restricting logging of PII-bearing payloads.

### 9.2 Test Matrix

| Test | Setup | Expected / what to observe |
|---|---|---|
| E1 | 2 Classic consumers both `exclusive=true`, both online before sending | Most/all new messages go to one active consumer under normal conditions |
| E2 | Kill the active exclusive consumer **before commit** | Standby takes over after broker detects loss; in-flight messages may redeliver |
| E3 | Active processes slowly while remaining online | Standby normally does not share work just because active is slow; backlog may grow |
| P1 | Consumer priorities `10` and `-10` on the same queue | High is favored in dispatch; result need not be 100% high |
| P2 | Low already received messages before high connects | Low's in-flight messages do not automatically move back to high |
| P3 | High is busy/slow, low is ready | Observe when low receives work and effects of prefetch/ACK |
| F1 | Active consumer writes DB without ACKing, then crashes | Redelivery and idempotency protect side effects |
| F2 | Broker restart or client failover | Check new owner, remaining messages, recovery duration, duplicates |
| A1 | Artemis queue with `exclusive="true"`, two consumers on same queue | One consumer works, other stands by; verify management state |
| N1 | Two networked/clustered brokers, consumers on different nodes | Do not assume global exclusivity without proving topology |

**Test preparation:** use a **dedicated empty lab queue** and idempotent test fixtures; document broker/client versions, policies, prefetch/window, message counts, worker join order, ACK state, and failover method. Never alter a production queue to test takeover.

## 10. Choosing a Mechanism by Requirement

| Requirement | Choice | Operational note |
|---|---|---|
| One primary worker, one standby; want only one receiver on a Classic queue at a time | **Classic exclusive consumer** | Measure failover latency; duplicates can still happen |
| Primary worker favored, fallback allowed when primary lacks capacity | **Classic consumer priority** | Can cause starvation or uneven fairness |
| One physical Artemis queue dispatching to one consumer at a time | **Artemis exclusive queue** | Confirm `exclusive=true` on the created queue |
| Need ordering **per `orderId`**, many orders processed concurrently | **Message groups + versioning** | Avoid queue-wide exclusive bottlenecks |
| Need 10 workers sharing load evenly and scaling throughput | Standard competing consumers | High exclusive/priority settings can defeat load sharing |
| Never allow two concurrent writers to an external resource | **DB lock/fencing/unique constraint** as needed | Exclusive is not a distributed lock |
| Two brokers across two sites with consumers needing active/standby | **Specific HA/topology design + app deduplication** | Never assume exclusivity across brokers |

### Self-Check Questions

1. Why doesn't `consumer.exclusive=true` automatically guarantee "issue invoice only once", especially if a worker crashes after DB commit and before JMS ACK?
2. In Classic, what is the difference between `producer.setPriority(8)` and `consumer.priority=10`?
3. Two workers with priorities `10` and `-10` are connected, yet the low-priority worker still processes some jobs. Give at least three valid reasons.
4. A queue has one slow exclusive active consumer and backlog grows. Why might adding five standby exclusive consumers fail to shrink the backlog?
5. An Artemis address has two queues; both queues are exclusive. Can two consumers be active simultaneously? Why?
6. Two queues share a logical name on two networked brokers. What must you verify before claiming only one active owner exists system-wide?
7. When migrating from Classic JMS to Artemis JMS, which assumptions about destination options, prefetch, consumer priority, and management state must change?
8. To preserve ordering per `orderId` while still running multiple workers in parallel, how would you combine message groups with version/idempotency checks?

**Conclusion:** Both **exclusive consumer** and **consumer priority** control **broker dispatch decisions**, for different purposes: exclusive establishes one active queue owner at a time, while priority favors certain consumers without guaranteeing strict load balancing or absolute failover. ActiveMQ Classic configures them via destination options like `consumer.exclusive=true` and `consumer.priority=10`; Artemis provides **exclusive queues** and consumer priority with API/protocol-dependent declarations. Picking an owner does not automatically solve **ACKs, duplicates, business ordering, external locks, or cluster-wide HA**. Reliable designs measure takeover, manage in-flight messages, and enforce idempotency/fencing directly at business data storage.
