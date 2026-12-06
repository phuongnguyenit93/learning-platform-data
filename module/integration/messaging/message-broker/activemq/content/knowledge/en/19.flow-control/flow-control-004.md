# Cursor Memory and Per-Destination Limits on Classic

> **Chapter:** Flow Control  
> **Scope:** Apache ActiveMQ **Classic** with Java/JMS. This lesson explains how the broker holds backlogs via **message cursors**, why per-queue/topic **memoryLimit** does not mean a message count limit, and when producers actually hit flow control. The configurations below use **Classic `activemq.xml`**, not **Artemis `broker.xml`**.

A queue receives 20,000 messages while consumers process only 300 messages/second. On the console, **QueueSize** grows rapidly, while broker memory does not necessarily rise proportionally. The reason is that ActiveMQ Classic does not require keeping the entire backlog as Java objects on the heap: a **message cursor** manages the set of messages ready for dispatch and can rely on the persistent store or temporary storage.

On the other hand, setting **memoryLimit="1048576"** on a queue does **not** mean the queue accepts at most 1 MiB of payload. It is a **broker memory budget** used to manage destination/cursor state, influenced by cursor policy, prefetch, and message storage. Treating it as a storage quota or hard message-count limit leads to misconfigured producer flow control, under-provisioned disk, or futilely lowering prefetch when the real cause is full storage.

The goal of this lesson is to **read the three limit layers correctly, choose cursors intentionally, and verify with real backlogs**.

## 1. Three Layers to Distinguish Before Editing Configs

| Layer | Config Example / Mechanism | What Does It Govern? | What Does It NOT Guarantee? |
|---|---|---|---|
| **Destination memory budget** | **policyEntry.memoryLimit** | Amount of memory accounted to a destination/usage hierarchy | Not a limit on total message bytes stored in the queue |
| **Cursor policy** | **storeCursor**, **vmQueueCursor**, **fileQueueCursor** | How pending messages are retained/accessed from memory, message store, or temporary files | Does not replace persistence, ACK, or transactions |
| **Broker-wide usage limits** | **systemUsage.memoryUsage**, **storeUsage**, **tempUsage** | Broker budgets for memory, persistent store, and temporary store | Not a dedicated fixed quota per individual queue |

Beyond these three layers are **producerFlowControl**, **prefetch**, **consumer speed**, **KahaDB disk I/O**, and actual disk limits. They interact but are not interchangeable.

### 1.1. Four States of a Message

~~~mermaid
flowchart LR
    P["Producer"] --> B["Classic queue"]
    B --> C["Pending message cursor"]
    C --> D["Dispatch to consumer / prefetch"]
    D --> A["Consumer ACK / commit"]
    C --- M["Broker RAM"]
    C --- S["Persistent message store"]
    C --- T["Temporary store"]
~~~

**Pending**: messages not yet acknowledged by a consumer, waiting for dispatch or processing by the broker.

**Cursor**: the mechanism the broker uses to access, order, and serve messages awaiting dispatch. It does not necessarily hold full message bodies in RAM.

**Dispatched/in-flight**: messages transferred to a client/buffer, though the application may not have finished processing them yet.

**Acknowledged**: the broker has received completion confirmation per JMS ACK/transaction; queue references are released per storage mechanics.

Never conclude from **QueueSize** or **MemoryPercentUsage** alone that messages have been processed. Monitor **Pending/QueueSize, InFlightCount, EnqueueCount, DequeueCount**, and application metrics together.

## 2. What Problem Does Cursor Memory Solve?

ActiveMQ Classic must reconcile two conflicting demands:

1. Deliver messages quickly to consumers when they can receive them.
2. Avoid holding a destination's entire backlog in the JVM heap when producers outpace consumers.

**PendingMessageCursor** is the internal mechanism responsible for managing undispatched messages waiting to be sent to consumers. Choosing a cursor type strongly impacts the memory needed for backlogs and how the broker uses stores.

### 2.1. VM Cursor: Memory-First, Limited Backlog Scalability

**VM queue cursor** holds pending messages in memory according to its cursor strategy. Illustrative config:

~~~xml
<policyEntry queue="LAB.FLOW.VM"
             memoryLimit="1048576"
             producerFlowControl="true">
    <pendingQueuePolicy>
        <vmQueueCursor/>
    </pendingQueuePolicy>
</policyEntry>
~~~

**Advantages:** suited for lab environments or tightly bounded backlogs, with a simple access path for pending messages.

**Limitations:** if producers outpace consumers and the cursor/memory hits its threshold, producers can hit flow control, rising latency, or timeouts. Do not use VM cursor as the default answer for queues with sustained large backlogs, especially when holding many persistent messages.

**Important distinction:** VM cursor describes how the broker keeps **pending message references/data for dispatch**. It does not turn a **NON_PERSISTENT** message into a durable one, nor does it eliminate the role of the message store for persistent messages. Exact behavior also depends on broker/client version.

### 2.2. Store Cursor: Reading from the Message Store Instead of Keeping Everything in Heap

**Store-based queue cursor** relies on the persistent message store to page through durable messages once the backlog exceeds the cached portion. This is generally appropriate for persistent queues with large pending backlogs.

~~~xml
<policyEntry queue="LAB.FLOW.STORE"
             memoryLimit="1048576"
             producerFlowControl="true">
    <pendingQueuePolicy>
        <storeCursor/>
    </pendingQueuePolicy>
</policyEntry>
~~~

A simplified model:

~~~text
Producer → Persistent queue → KahaDB message store
                               |
                   Store-backed pending cursor
                               |
                     buffered/dispatched on demand
                               |
                           Consumer
~~~

**Crucial takeaway:** the queue can grow **QueueSize far beyond the number of messages whose bodies fit in 1 MiB of RAM**, because the message store holds the durable data. **`memoryLimit` does not become a byte limit on the entire backlog**.

You cannot assume every message lives "only in KahaDB"; how the cursor handles **NON_PERSISTENT** messages can involve temporary store/memory depending on policy. Store cursor **does not mean** the broker will never block producers: `storeUsage`, `tempUsage`, disk, or global broker limits can still be reached.

### 2.3. File Cursor: Pending Messages Can Use Temporary Files

Classic also provides file-backed cursors, often important for **non-persistent pending backlogs** and topic subscriptions. Example on a lab queue:

~~~xml
<policyEntry queue="LAB.FLOW.FILE"
             memoryLimit="1048576"
             producerFlowControl="true">
    <pendingQueuePolicy>
        <fileQueueCursor/>
    </pendingQueuePolicy>
</policyEntry>
~~~

The file cursor can spill pending data/references to the **temporary store** when RAM pressure must be reduced. Therefore, you must monitor **`tempUsage`**, not just `memoryUsage`.

**Do not equate file cursor with durable journaling.** Temporary files exist to manage backlogs; they do not provide survival across broker restarts like **DeliveryMode.PERSISTENT** and the persistent message store do.

### 2.4. Cursor Selection Comparison Table

| Criterion | VM Queue Cursor | Store Queue Cursor | File Queue Cursor |
|---|---|---|---|
| Backing storage for pending data | JVM memory | Persistent message store, with cache/buffer | Memory and temporary file store |
| Sustained backlog growth | Easily causes memory pressure/flow control | Usually suitable for persistent queues | Reduces heap pressure at the cost of temp disk I/O |
| When to consider | Labs, small/controlled backlogs | Persistent queues with potentially large backlogs | Non-persistent pending scenarios or file-backed cursor needs |
| Resources to monitor | Destination/broker memory | Memory + store usage + journal I/O | Memory + temp usage + disk I/O |
| Determines message durability? | **No** | **No**—governed by delivery mode/commit/persistence | **No** |
| Automatically fixes slow consumers? | **No** | **No** | **No** |

**There is no "best" cursor for every workload.** Measure with the same message size, delivery mode, consumer prefetch, queue count, and backlog profile. Store-based cursor is usually a better baseline for long-lived persistent queues, though it does not make producers or consumers inherently faster.

## 3. memoryLimit: Destination Memory Budget, Not a Storage Quota

In Classic's **destinationPolicy**, the **memoryLimit** attribute configures the memory a queue or topic is allowed to use in the usage hierarchy. Values are in **bytes** when specified as an integer.

~~~xml
<policyEntry queue="LAB.FLOW.STORE"
             memoryLimit="1048576"
             producerFlowControl="true"
             cursorMemoryHighWaterMark="70">
    <pendingQueuePolicy>
        <storeCursor/>
    </pendingQueuePolicy>
</policyEntry>
~~~

Here:

- **memoryLimit="1048576"** equals roughly **1 MiB** in the example.
- **cursorMemoryHighWaterMark="70"** sets the cursor-related memory threshold at **70% of the destination budget** to control caching/spilling to store where supported by the cursor. **It is not a threshold limiting the queue to 0.7 MiB of messages on disk**.
- **producerFlowControl="true"** allows the broker to enforce producer throttling when resource usage conditions require it.

**The high-water mark is not a byte-exact switch.** Destination accounting, object sizes, message references, dispatches, and broker version all affect observed numbers. Use it only to explain **pending cursor memory management strategy**, not to calculate exact message counts by dividing `memoryLimit / payloadSize`.

### 3.1. Backlog Calculation Example to See the Limits

Suppose:

- Producer: **1,000 messages/second**.
- Consumer: **700 messages/second**.
- Average message payload: **8 KiB**, excluding broker metadata.
- Duration of imbalance: **120 seconds**.

~~~text
Net backlog growth = 1,000 - 700 = 300 messages/second
Pending growth ≈ 300 × 120 = 36,000 messages
Payload backlog ≈ 36,000 × 8 KiB ≈ 281.25 MiB
~~~

A **memoryLimit=4 MiB** does not in principle stop the queue from accumulating ~281 MiB of messages if the persistent store and policy permit it. It limits the **destination/cursor memory** used to coordinate pending messages, while durable data can reside on disk.

Hence capacity planning must account for **message size, backlog duration, store overhead, retention, DLQs, and disk throughput**. Do not set `memoryLimit` thinking "the queue holds at most 4 MiB of data."

### 3.2. Limits Are Not Hard-Guaranteed to the Single Byte

Destination memory accounting is an internal resource-governance mechanism, not a hard cap on total process RSS:

- Heap is also used by connections, threads, transport buffers, management, GC, and embedded apps.
- Message dispatch/prefetch can keep data in client buffers without reflecting one-to-one in queue pending metrics.
- A message larger than the threshold can temporarily push usage over the mark while the broker applies policy.
- Memory usage values track internal references and structures, not an exact measurement of OS heap usage.

Monitor **JMX destination `MemoryPercentUsage`**, **broker `MemoryPercentUsage`**, **JVM heap/GC**, and **`StorePercentUsage`/`TempPercentUsage`** together.

## 4. Broker-Wide systemUsage: Memory, Store, and Temp

**systemUsage** defines broker-wide resource thresholds in Classic. It is distinct from per-destination **memoryLimit**.

~~~xml
<!-- Fragment inside <broker> of activemq.xml -->
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage limit="67108864"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="1073741824"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="268435456"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
~~~

Corresponding lab values:

| Usage | Example Limit | What It Monitors |
|---|---:|---|
| **Broker memoryUsage** | 64 MiB | JVM/usage percentage shared across destinations |
| **Broker storeUsage** | 1 GiB | Persistent store such as KahaDB, durable messages |
| **Broker tempUsage** | 256 MiB | Pending data/file cursor/temp store depending on config |

These are **policy limits**, not guarantees that the broker always has that exact disk capacity available. The real disk may be smaller, shared, or run out of inodes. If limits exceed volume capacity, the broker can still hit I/O errors when disk fills up.

### 4.1. How Do the Three Limit Layers Interact?

~~~mermaid
flowchart TD
    P["Producer sends message"] --> C{"Destination cursor/memory"}
    C -->|Budget available| D["Cache/dispatch per cursor policy"]
    C -->|Memory pressure| E{"Cursor supports store/temp?"}
    E -->|Yes| F["Use persistent/temporary store"]
    E -->|Insufficient| B["Producer flow control / wait / error"]
    F --> G{"StoreUsage/TempUsage has space?"}
    G -->|Yes| D
    G -->|Full| B
    D --> H["Consumer receives and ACKs"]
~~~

This is an **explanatory model**, not a claim that internal steps in every Classic version execute in this exact sequence.

**Key operational reality:** hitting a queue's `memoryLimit` **does not force** producers to stop immediately if the cursor can fall back on the store per policy. Conversely, the broker can block producers when **`storeUsage`/`tempUsage`** hits its cap, even if the JVM heap still has plenty of free space.

### 4.2. Sum(memoryLimit) Is Not Pre-Allocated RAM

If you have 100 queues, each with `memoryLimit=10 MiB`, the broker does not allocate 1,000 MiB of heap at startup. It is a per-destination cap enforced as resources are used. Yet you cannot assume that configuration is safe with a broker `memoryUsage=128 MiB`: many active queues simultaneously can compete for memory, causing memory pressure and flow control.

**Design principle:** set destination limits to **somewhat isolate hot queues**, then size broker-wide limits based on heap, traffic, and destination count. Validate under concurrent workloads rather than benchmarking one queue and scaling linearly.

## 5. Practical Classic Configuration for Three Queues

Suppose you want to compare:

- **LAB.FLOW.STORE:** persistent queue, store-backed cursor.
- **LAB.FLOW.VM:** test queue using VM cursor to observe memory pressure.
- **LAB.FLOW.FILE:** test queue for file cursor/temporary store.

The elements below are **fragments for Apache ActiveMQ Classic `activemq.xml`**. Place them inside `<broker>` using the appropriate Classic namespace, in the right **`destinationPolicy`** and **`systemUsage`** sections; if those elements already exist in the file, **add entries** rather than inserting duplicate structures.

~~~xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="LAB.FLOW.STORE"
                         memoryLimit="1048576"
                         cursorMemoryHighWaterMark="70"
                         producerFlowControl="true">
                <pendingQueuePolicy>
                    <storeCursor/>
                </pendingQueuePolicy>
            </policyEntry>

            <policyEntry queue="LAB.FLOW.VM"
                         memoryLimit="1048576"
                         producerFlowControl="true">
                <pendingQueuePolicy>
                    <vmQueueCursor/>
                </pendingQueuePolicy>
            </policyEntry>

            <policyEntry queue="LAB.FLOW.FILE"
                         memoryLimit="1048576"
                         producerFlowControl="true">
                <pendingQueuePolicy>
                    <fileQueueCursor/>
                </pendingQueuePolicy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
~~~

**Proper scoping:** only three fixed queue names are matched; avoid using **`queue=">"`** across all of production just for a lab. The **`>`** wildcard in Classic matches multiple destination segments; do not confuse it with Artemis's **`#`** in `address-settings`.

### 5.1. Minimal Lab Broker Configuration for Storage and Listener

~~~xml
<!-- Illustrative elements inside the corresponding Classic broker -->
<persistenceAdapter>
    <kahaDB directory="data/kahadb"/>
</persistenceAdapter>

<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage limit="67108864"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="1073741824"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="268435456"/>
        </tempUsage>
    </systemUsage>
</systemUsage>

<transportConnectors>
    <transportConnector name="openwire"
                        uri="tcp://127.0.0.1:61616"/>
</transportConnectors>
~~~

**Do not treat these fragments as Artemis `broker.xml`.** ActiveMQ Classic has a different broker model, `policyEntry`, KahaDB, and cursors. In real environments, add security, broker name, directory, and lifecycle settings per your deployment.

Some Classic configs already contain multiple `policyEntry` elements. When wildcard policies overlap, check the **effective policy** of the tested destination instead of guessing from XML order. After changes, confirm the broker reloaded/restarted and is reading the right config file.

### 5.2. Should `memoryLimit` Be Used as a Hard Backlog Quota?

No. If business rules require **a queue to hold no more than N pending messages**, or **message age not to exceed T**, design explicit policies/monitoring and admission/backpressure mechanisms. **`memoryLimit` is a memory budget**, not a message count cap. Do not use TTL or DLQ to simulate a memory cap because it drops or diverts messages over time.

A persistent queue with a store cursor can accumulate a backlog far larger than `memoryLimit`, as long as storage capacity allows. That is an **intentional feature** for absorbing slow consumers, though you still need alerts on backlog age and disk capacity.

## 6. producerFlowControl: When Producers Must Wait

With **`producerFlowControl=true`**, the Classic broker can apply producer throttling to avoid accepting data beyond appropriate resources. Observable effects include:

- **Increased send/commit latency** when the broker is under pressure.
- Producers **blocking** until resources are freed.
- Producers seeing **timeouts / `ResourceAllocationException` / connection errors** depending on client, timeout, and broker state.
- Store/temp nearing capacity triggering flow control even when destination memory usage is not high.

### 6.1. Flow Control Is Not an ACK

A producer's **successful send/commit** reports delivery to the broker per session and delivery mode; it does not mean a consumer processed and ACKed the message. Conversely, a producer blocked by flow control does not necessarily mean its queue lacks consumers: other queues may be consuming the shared broker store/temp limit.

**Watch out for application-level deadlocks:**

~~~text
Thread A:
  producer.send() waits for broker to free memory/store
  → same thread never reaches consume/ACK code
  → pressure never drops
~~~

For workloads where producers and consumers cooperate, never design a flow where **consumers run only after a producer finishes sending an unbounded batch**. If sends can block, use controlled concurrency, timeouts, and safe shutdown.

### 6.2. Do Not Disable Flow Control as a "Performance Fix"

~~~xml
<policyEntry queue="LAB.FLOW.STORE"
             memoryLimit="1048576"
             producerFlowControl="false"/>
~~~

The snippet above illustrates only the **`false`** syntax, **not a production recommendation**. Disabling flow control shifts pressure to **memory, temporary store, persistent store, or producer-side buffering**, depending on cursor and delivery mode; it does not make slow consumers any faster.

Real fixes lie in **consumer throughput, prefetch, batching, store capacity, message size, producer count limits, rate limits, and cursor selection**. If you deliberately alter `producerFlowControl`, re-measure behavior when memory/store/temp fill up and verify message durability.

## 7. Prefetch and Cursor: Two Non-Interchangeable Layers

**Classic prefetch** determines how many messages the broker can pre-dispatch to a consumer. **Cursor** determines how the broker manages the pending backlog awaiting dispatch. Adjusting prefetch prevents slow consumers from holding too many in-flight messages, yet **it does not solve a queue backlog** when producer > consumer.

~~~text
Persistent queue:
    10,000 pending in store/cursor
       |
       | dispatched to consumer per prefetch=20
       v
    Consumer buffer: up to ~20 pre-dispatched
       |
       v
    Application processes and ACKs
~~~

Values are **illustrative only**; actual in-flight counts depend on ACK, dispatch, network, and provider policies.

### 7.1. Configuring Prefetch on the Classic Java Client

~~~java
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

// Affects only clients/consumers using this ConnectionFactory.
factory.getPrefetchPolicy().setQueuePrefetch(20);
~~~

**`queuePrefetch=20`** is not a 20-message `memoryLimit` for the broker. A queue can still hold millions of pending messages in the store while dispatching only small groups to consumers.

Excessively large prefetch with slow consumers increases in-flight counts and skews load balancing across competing consumers. Excessively small prefetch can hurt throughput due to frequent dispatch/ACK round trips. Measure **`InFlightCount`, consumer rate, ACK latency, and fairness** rather than guessing a number.

### 7.2. Topics and Subscriptions Are Not Simply Pending Queues

For **non-durable topic subscribers**, Classic uses separate pending subscriber cursor policies, such as **`pendingSubscriberPolicy`**; for **durable subscribers**, store-backed cursors and durable backlog mechanics differ.

Example of configuring a file-backed pending subscriber cursor for a test topic:

~~~xml
<policyEntry topic="LAB.EVENTS.>"
             memoryLimit="2097152"
             producerFlowControl="true">
    <pendingSubscriberPolicy>
        <fileCursor/>
    </pendingSubscriberPolicy>
</policyEntry>
~~~

Verify the broker version and the effective policy for the specific subscriber. Never apply **`pendingQueuePolicy`** to a topic assuming every non-durable/durable subscriber uses the same cursor as an ANYCAST queue.

Topic-specific pending message limits or slow consumer policies can determine whether messages are retained for a subscriber. They do not replace `memoryLimit`; in particular, never test a message-dropping policy on a production topic just to avoid memory pressure.

## 8. Java/JMS Lab: Fast Producer and Slow Consumer

The lab is designed **without assuming sending many messages will always block**. Instead, it lets you observe:

- Backlogs growing rapidly in a persistent queue using **`storeCursor`** without destination memory usage scaling linearly with total payload.
- **`vmQueueCursor`** producing memory pressure/flow control sooner.
- Prefetch affecting **`InFlightCount`** and consumption speed, not limiting total pending messages.
- Broker **`storeUsage`/`tempUsage`** acting as independent bottlenecks.

### 8.1. Preparation

1. Use a **lab ActiveMQ Classic broker**, not Artemis. Apply the policies from Section 5; ensure KahaDB, `systemUsage`, and the OpenWire port are genuinely active.
2. Use a JDK and **`org.apache.activemq:activemq-client`** library compatible with the **`javax.jms`** API shown. If using a Classic Jakarta client or another API version, update imports and dependencies consistently.
3. Ensure **`LAB.FLOW.STORE`**, **`LAB.FLOW.VM`**, and **`LAB.FLOW.FILE`** contain only test data and have no unintended consumers.
4. Set **`MQ_URL`**, **`MQ_USER`**, and **`MQ_PASSWORD`** for your environment. The URL **`tcp://127.0.0.1:61616`** only works if that listener is open. Never hardcode production credentials.
5. Open JMX/console and watch **`QueueSize`, `MemoryPercentUsage`, `EnqueueCount`, `DequeueCount`, `InFlightCount`** alongside broker store/temp percentages.
6. Ensure sufficient disk space; never use this test to fill a real disk. Start with 100–400 messages and scale incrementally.

### 8.2. Classic-Compatible JMS 1.1 Send/Receive Program

Modes: **`send STORE 400`**, **`send VM 400`**, **`send FILE 400`**, or **`consume STORE`**, **`consume VM`**, **`consume FILE`**.

~~~java
import java.util.Arrays;

import javax.jms.BytesMessage;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicCursorLab {
    private static final int PAYLOAD_BYTES = 16 * 1024;

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: send|consume STORE|VM|FILE");
        }

        String destination = selectQueue(args[1]);
        String url = required("MQ_URL");
        String user = required("MQ_USER");
        String pass = required("MQ_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(url);

        // Classic-specific client configuration.
        factory.getPrefetchPolicy().setQueuePrefetch(20);

        // Cap send wait time in the lab to avoid hanging indefinitely
        // if the broker applies flow control. Verify API for your version.
        factory.setSendTimeout(5000);

        Connection connection = factory.createConnection(user, pass);
        try {
            connection.start();

            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(destination);
                if ("send".equals(args[0])) {
                    sendBatch(session, queue, 400);
                } else if ("consume".equals(args[0])) {
                    consumeSlow(session, queue);
                } else {
                    throw new IllegalArgumentException(
                        "Expected send or consume");
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void sendBatch(
            Session session, Queue queue, int count) throws Exception {

        MessageProducer producer = session.createProducer(queue);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            byte[] bytes = new byte[PAYLOAD_BYTES];
            Arrays.fill(bytes, (byte) 65);

            for (int i = 0; i < count; i++) {
                BytesMessage message = session.createBytesMessage();
                message.writeBytes(bytes);
                message.setIntProperty("labSequence", i);
                message.setStringProperty(
                    "labRun", "cursor-baseline");

                producer.send(message);

                // Small batches to observe commits and QueueSize.
                if ((i + 1) % 20 == 0) {
                    session.commit();
                    System.out.println(
                        "Committed messages=" + (i + 1));
                }
            }
        } catch (Exception error) {
            // Uncommitted sends in the current transaction are
            // rolled back; previously committed batches remain.
            session.rollback();
            throw error;
        } finally {
            producer.close();
        }
    }

    private static void consumeSlow(
            Session session, Queue queue) throws Exception {

        MessageConsumer consumer = session.createConsumer(queue);
        try {
            int count = 0;
            while (true) {
                Message message = consumer.receive(1500);
                if (message == null) {
                    break;
                }

                // Simulates a slow consumer without calling a real DB.
                Thread.sleep(200);
                session.commit();
                count++;

                if (count % 20 == 0) {
                    System.out.println(
                        "Committed receives=" + count);
                }
            }
            System.out.println("Total received=" + count);
        } catch (Exception error) {
            session.rollback();
            throw error;
        } finally {
            consumer.close();
        }
    }

    private static String selectQueue(String name) {
        switch (name) {
            case "STORE": return "LAB.FLOW.STORE";
            case "VM": return "LAB.FLOW.VM";
            case "FILE": return "LAB.FLOW.FILE";
            default:
                throw new IllegalArgumentException(
                    "Use STORE, VM or FILE");
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                "Missing env: " + key);
        }
        return value;
    }
}
~~~

**Limitations of the Example:**

- **Transacted sessions** group sends for commit and ACK each receive on commit. They do **not** guarantee exactly-once business logic if a consumer crashes. Here we only measure cursor mechanics.
- **`setSendTimeout(5000)`** is a Classic client setting used to prevent the lab from hanging forever. If the broker stays under flow control, the program may throw an exception; that is an **observation to record**, not proof the policy is wrong.
- **`PERSISTENT`** messages with FileCursor/VM cursor still depend on the **persistent store** for durability; cursor names do not change delivery mode.
- Total payload `400 × 16 KiB ≈ 6.25 MiB`, excluding JMS/broker overhead. This exceeds the example 1 MiB `memoryLimit`, yet **store cursor can hold the backlog on disk**.
- Do not run multiple concurrent producers or use production queues before completing the single-stream baseline.

### 8.3. Lab A — Observing `storeCursor`

1. Confirm **`LAB.FLOW.STORE`** is empty and policy uses **`storeCursor`** with `memoryLimit=1 MiB`.
2. With no consumer running, run **`send STORE`** to send 400 persistent `BytesMessage`s.
3. Record **commits**, `QueueSize`, `MemoryPercentUsage`, `StorePercentUsage`, and KahaDB size.
4. Start **`consume STORE`**; observe `QueueSize` drop, `DequeueCount` rise, and in-flight match prefetch.
5. Wait for the broker to stabilize; check whether memory usage drops/reclaims, but **do not expect KahaDB files to be deleted immediately** when the queue empties.

**Expectation:** the queue can hold several MiB of backlog despite **`memoryLimit=1 MiB`**, showing that **memory budget differs from persistent backlog capacity**. If the producer blocks, check **`storeUsage`, broker-wide `memoryUsage`, effective policy, and disk** before assuming store cursor is broken.

### 8.4. Lab B — Comparing with `vmQueueCursor`

1. Confirm **`LAB.FLOW.VM`** is empty, with the same `memoryLimit` and `producerFlowControl` as queue STORE.
2. With no consumer running, run **`send VM`**.
3. Measure how many batches commit before any blocking/timeout (if observed), `memoryPercentUsage`, and send latency.
4. Run **`consume VM`** in another process to relieve pressure and watch whether the producer resumes.
5. Compare against `storeCursor` on the same broker, payload, and producer count.

**Expectation:** VM cursor highlights the cost of keeping pending data in memory, so memory pressure can appear much sooner. **Do not promise 1 MiB will block after exactly 64 messages**: metadata, cursor cache, dispatch, and usage accounting shift the threshold.

**Safety:** If the producer times out, do not loop retries infinitely; stop, record state, and drain the lab queue. Previously committed batches do not vanish when a later batch fails.

### 8.5. Lab C — File Cursor and Temp Usage

1. Confirm **`LAB.FLOW.FILE`** uses `fileQueueCursor`.
2. Send a similar backlog; track both **`TempPercentUsage`** and `MemoryPercentUsage`.
3. You may run a variant using **`NON_PERSISTENT`** in a sandbox to highlight the temporary store; when changing delivery mode, remember durability guarantees no longer match the persistent test.
4. Drain the queue and watch temp store cleanup across the broker lifecycle.

**Expectation:** a file-backed cursor can use temporary storage when RAM pressure rises. Never infer from "temporary files exist" that messages will survive a broker restart.

### 8.6. Results Recording Table

| Test | Sent / Committed | Peak QueueSize | MemoryPercentUsage | StorePercentUsage | TempPercentUsage | Block / Timeout | ACKs |
|---|---:|---:|---:|---:|---:|---|---:|
| Store cursor, persistent | Record actual | Record actual | Record actual | Record actual | Record actual | Yes/No | Record actual |
| VM cursor, persistent | Record actual | Record actual | Record actual | Record actual | Record actual | Yes/No | Record actual |
| File cursor, persistent | Record actual | Record actual | Record actual | Record actual | Record actual | Yes/No | Record actual |
| File cursor, non-persistent | Record actual | Record actual | Record actual | Record actual | Record actual | Yes/No | Record actual |

Never fill in fabricated numbers and call them benchmark results. In the lab, every comparison must keep the **same broker/version, storage, payload, prefetch, commit batch size, and initial state**.

## 9. JMX Observation: Measure the Destination Before Tuning Policy

Classic exposes destination and broker metrics via JMX/console. For example, a queue's ObjectName may look like:

~~~text
org.apache.activemq:type=Broker,
brokerName=<broker-name>,
destinationType=Queue,
destinationName=LAB.FLOW.STORE
~~~

Broker name and ObjectName escaping depend on your actual configuration. Open JConsole/Hawtio/Classic web console or an existing admin tool; do not hardcode the example ObjectName if `brokerName` differs.

### 9.1. Sufficient Metrics to Explain Cursor Pressure

| JMX / Metric | Question to Answer | Common Misinterpretation |
|---|---|---|
| **QueueSize** | How many messages remain pending in the queue per broker metrics? | Assuming it is the count of failed messages |
| **EnqueueCount / DequeueCount** | Cumulative messages in and out per counters | Assuming their difference always equals instantaneous QueueSize in every case |
| **InFlightCount** | How many dispatched messages remain unACKed? | Treating every in-flight message as actively burning consumer CPU |
| **MemoryPercentUsage** (queue) | What percentage of the destination's budget is used? | Treating it as the percentage of total backlog sitting in RAM |
| **MemoryLimit** (queue) | What is the effective memory budget? | Treating it as the queue's disk quota |
| **Broker MemoryPercentUsage** | Are multiple destinations jointly causing memory pressure? | Inspecting one queue and concluding the broker is healthy |
| **StorePercentUsage** | Is the persistent store nearing its policy limit? | Looking only at Java heap and ignoring disk |
| **TempPercentUsage** | Is the temporary store being consumed? | Confusing it with the durable message journal |
| **ConsumerCount / ProducerCount** | Are enough consumers connected and how many producers drive load? | Assuming consumer presence equals adequate throughput |

Exact attribute names can vary by MBean, Classic version, and destination type. Observe **trends over time**, not just a single snapshot.

### 9.2. Typical Signatures

**QueueSize rising, MemoryPercentUsage low/stable, StorePercentUsage rising:** the store cursor is helping the broker keep a durable backlog outside the memory cache. This may be normal behavior, though disk capacity and message age become risks.

**QueueSize rising, MemoryPercentUsage near threshold, send latency rising:** inspect VM cursor/high watermark, producer flow control, and whether consumers are ACKing fast enough.

**Broker TempPercentUsage high while storeUsage is low:** inspect pending file cursors and non-persistent backlogs, or other operations using temporary storage.

**QueueSize low yet InFlightCount high and consumers slow:** messages may already be prefetched/dispatched without ACKs; lowering queue `memoryLimit` does not directly stop clients from holding messages too long.

**Journal/KahaDB still large after draining:** file pooling/reuse and journal cleanup have their own cycles. Never delete store files directly just to make metrics look clean.

## 10. Root-Cause Incident Analysis Instead of Symptom Chasing

### 10.1. Producer Sends Hang During Peak Hours

**Distinguish among:**

1. Did the queue's `MemoryPercentUsage` reach its threshold?
2. Is broker-wide `MemoryPercentUsage` near its limit?
3. Did `StorePercentUsage` or `TempPercentUsage` hit its limit?
4. Is disk full or I/O latency spiking?
5. Are consumers stopped, ACKing slowly, or using too high a prefetch?
6. Is a transaction batch too large, or is one thread both sending and waiting on consumers?

**Remediation:** if slow consumers are the cause, scale processing capacity or throttle producer rate; if store/temp is full, address capacity/backlog; if VM cursor causes memory pressure, consider an appropriate store/file cursor. **Never disable `producerFlowControl` before another bounding mechanism is in place.**

### 10.2. Broker Heap Rises While QueueSize Barely Changes

Possible reasons:

- Large prefetched/in-flight message volumes.
- Many active destinations or connections.
- Producer/client batching, large message bodies, or temporary objects.
- Differences between broker memory accounting and JVM GC metrics.
- A slow topic subscriber or a different cursor policy on another queue.

**Investigation:** inspect heap/GC, `InFlightCount`, destination count, per-destination memory, client prefetch, and thread dumps under control. Do not blame the first queue cursor you happen to look at.

### 10.3. Store Cursor Causes Rapid Disk Growth

Store cursor spares the broker from holding the entire persistent backlog in heap, yet **it does not eliminate storage costs**. If producers outpace consumers over long periods, the backlog still grows and KahaDB can hit `storeUsage`/disk limits.

**Investigation:** `enqueue rate − dequeue rate`, queue age, oldest message age, store I/O, free disk, journal cleanup, and retention procedures. You may need rate limiting, properly designed extra consumers, or business payload/capacity adjustments.

### 10.4. Non-Persistent Messages Lost After Restart with File Cursor

This is not automatically a bug: **`NON_PERSISTENT`** messages are not promised to survive broker restarts like **`PERSISTENT`** messages. File cursors/temporary stores do not create durability on their own.

If a workload requires surviving broker restarts, design around **`PERSISTENT` delivery, durable storage, ACK/transactions, and broker HA/backups**, not just changing cursor policy.

### 10.5. Changing memoryLimit Shows No Effect

Check:

- Is the broker actually reading the edited `activemq.xml`?
- Does the destination **match the intended `policyEntry`**, or is another wildcard/policy overriding it?
- Was the change reloaded/restarted per supported version behavior?
- Which cursor is the queue using; is the backlog in KahaDB or memory?
- Is the broker blocked by **`storeUsage`/`tempUsage`** instead of `memoryLimit`?
- Is client prefetch still too high?
- Is JMX inspecting the right broker and queue rather than another environment's namespace?

Never conclude a policy is broken just because a queue still accepts more than 1 MiB of messages after setting `memoryLimit=1 MiB`.

## 11. Controlled Rollout to Production

A sound change process:

1. **Measure baseline:** queue name, current cursor policy, `memoryLimit`, broker `systemUsage`, backlog, peak producer rate, consumer ACK rate, p95/p99 send latency, and disk capacity.
2. **Classify workload:** persistent/non-persistent, queue/topic, durable subscribers, payload size, tolerated latency, retention/backlog.
3. **Select cursor:** store-backed for persistent queues with large backlogs; consider VM for small backlogs; file-backed for appropriate pending temp data. Do not force every queue onto a single policy.
4. **Size `memoryLimit` from real budgets:** heap and concurrent destinations, not a wish to cap message counts.
5. **Configure `producerFlowControl`:** enable protection as needed; define client timeouts, retry/backoff, and behavior when the broker stops accepting.
6. **Verify usage limits:** `memoryUsage`, `storeUsage`, `tempUsage`, free disk, and storage latency.
7. **Run a canary:** apply policy to a specific namespace first using a test queue or workload subset; measure send latency, ACK/consumer behavior, and queue age.
8. **Test failure modes:** consumer outage, broker restart, near-full disk in lab, producer timeouts, batch rollbacks, and reconnects.
9. **Roll out + monitor:** verify effective policy, `memoryPercentUsage`, queue age, store/temp growth, producer timeouts, and DLQs.
10. **Intentional rollback:** restore old policies via proper broker procedures; never delete backlogs or message stores to "return to a clean state."

### 11.1. Condensed Decision Matrix

| Workload | Configuration to Validate | What NOT to Do |
|---|---|---|
| Persistent queue, consumers may go offline for hours | Store cursor + bounded memory budget + store capacity/monitoring | Treat `memoryLimit` as a backlog cap |
| Temporary non-persistent backlog, loss on restart acceptable | File cursor or suitable policy + temp capacity | Call temp store durable |
| Lab queue with small backlog | VM cursor to compare memory pressure behavior | Extrapolate that lab directly to all of production |
| Topic with slow subscribers | Appropriate pending subscriber policy + durable/non-durable assessment | Use `pendingQueuePolicy` for every subscription |
| Producers with strict latency requirements | Timeouts/backoff, rate limiting, flow-control SLOs | Disable flow control and push OOM onto the broker |
| Many concurrent queues | Per-destination `memoryLimit` + broker `memoryUsage` + full workload test | Sum `memoryLimit` values as pre-allocated memory |

## 12. End-of-Lesson Exercises

### Exercise A — Explain a Queue Exceeding `memoryLimit`

A persistent queue has `memoryLimit=2 MiB` and `storeCursor`, yet the dashboard reports **`QueueSize=100,000 messages`** with 4 KiB average payload.

**Task:** explain why there is no contradiction; identify which resource risks exhausting first; propose metrics to watch. **Key answer:** `memoryLimit` is a memory budget, while the store holds durable backlogs; watch `storeUsage`, disk, queue age, and consumer rate.

### Exercise B — Producer Blocks While Heap Is Free

A broker shows `MemoryPercentUsage=40%`, `StorePercentUsage=100%`, and producer sends are waiting.

**Task:** explain how this points to the **`storeUsage` limit** rather than queue `memoryLimit`. Propose ways to handle backlog/capacity without blindly disabling `producerFlowControl`.

### Exercise C — VM Cursor vs. Store Cursor in the Same Broker

Run **`LAB.FLOW.VM`** and **`LAB.FLOW.STORE`** with identical payload, `memoryLimit`, and delivery mode; record commit counts, memory usage, send latency, and `QueueSize`.

**Task:** explain differences via **pending cursor policy** without predicting exact results from config alone. Base conclusions on actual measurements.

### Exercise D — Excessive Consumer Prefetch

Two competing consumers: worker A is very slow, worker B is fast. High prefetch makes A hold many dispatched messages.

**Task:** try lowering `queuePrefetch` from 100 to 20 in the lab; record `InFlightCount` and throughput for both workers. Distinguish prefetch from pending cursor memory and state the throughput/fairness trade-off.

### Exercise E — Slow Non-Durable Topic Subscriber

A non-durable topic subscriber builds a large backlog; broker memory/temp usage rises.

**Task:** explain why you must inspect **`pendingSubscriberPolicy`** instead of only **`pendingQueuePolicy`**, and why you must not automatically move messages to a persistent store to turn non-durable into durable.

### Exercise F — Choosing `memoryLimit` Across Many Queues

There are 80 queues, each with `memoryLimit=8 MiB`, while broker `systemUsage.memoryUsage` is only 128 MiB. At peak, 30 queues build backlogs simultaneously.

**Task:** explain that these are **usage-time** limits rather than reservations; benchmark concurrent workloads, identify hot queues, and inspect total memory usage plus store/temp capacity.

### Final Checklist

- [ ] Distinguish **destination `memoryLimit`**, **cursor policy**, and **broker `systemUsage`**.
- [ ] Explain why `memoryLimit` **is not** a message count limit or total backlog byte cap.
- [ ] Know the roles and limits of **`vmQueueCursor`**, **`storeCursor`**, and **`fileQueueCursor`**.
- [ ] Understand **`cursorMemoryHighWaterMark`** manages cursor memory, not disk quotas.
- [ ] Distinguish **persistent store** from **temporary store** and **`DeliveryMode.PERSISTENT`**.
- [ ] Know `producerFlowControl` can engage under **memory/store/temp** pressure.
- [ ] Know **prefetch** throttles pre-dispatched messages and does not replace pending cursors.
- [ ] Configure `policyEntry` for specific queue names in **Classic `activemq.xml`**.
- [ ] Monitor **`QueueSize`, `EnqueueCount`, `DequeueCount`, `InFlightCount`, `MemoryPercentUsage`, `StorePercentUsage`, `TempPercentUsage`**.
- [ ] Have controlled tests for slow consumers, fast producers, timeouts, and queue draining.
- [ ] Never disable flow control or delete KahaDB/temp files to mask an uninvestigated symptom.
- [ ] Remember that **Artemis uses address paging/consumer windows and a different `broker.xml` model**—never copy Classic policies to Artemis.

**Conclusion:** In **ActiveMQ Classic**, the **cursor** governs how the broker manages pending messages for dispatch without forcing the entire backlog into the heap. **Per-destination `memoryLimit`** caps memory budgets, **`systemUsage`** caps shared broker resources, and **`producerFlowControl`** responds to pressure per policy. Proper optimization does not mean blindly shrinking `memoryLimit`—it means **choosing cursors based on persistence and backlog, measuring memory–store–temp together, understanding prefetch, and verifying producer timeouts and consumer ACKs under real load**.
