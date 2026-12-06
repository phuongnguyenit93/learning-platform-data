# Artemis Message Redistribution When Consumers Relocate

> **Chapter:** Multi-Broker Connections  
> **Scope:** The **message redistribution** mechanism in an Apache ActiveMQ Artemis cluster when a queue on an old node still holds backlog while matching consumers have moved to another node. This lesson dives into `redistribution-delay`, cluster `message-load-balancing`, two-broker configuration, verification via Java/Jakarta JMS, and controlling redelivery/idempotency. **Do not equate redistribution with broker HA replication, JMS client failover, or initial routing of a new message.**

## 1. Problem: Backlog on B, Worker Already Moved to A

A two-node Artemis cluster stores jobs for a background processing service:

- **Broker B**, Core/JMS listener port `61617`, holds persistent messages in queue `lab.redistribute`.
- **Broker A**, port `61616`, has a queue with the same name and routing type, initially with no backlog.
- The worker that previously processed jobs on B has shut down; the new worker connects only to A.

~~~mermaid
flowchart LR
    P["Producer sends to B"] --> QB["B: queue lab.redistribute\nJ1...J20 pending"]
    OLD["Consumer B closed"] -. "consumerCount B = 0" .-> QB
    QB -->|"Cluster redistribution"| QA["A: queue lab.redistribute"]
    QA --> NEW["Consumer A receiving"]
~~~

Without an appropriate transfer mechanism, queue B can continue holding backlog while consumer A sits idle. **Message redistribution** lets the broker holding messages move **unfinished backlog** to another broker that has a matching queue/consumer.

This is **not** a mechanism that automatically migrates a Java process from B to A. The client disconnects and reconnects to A; the cluster observes **remote consumer demand** and broker B transfers pending messages if redistribution conditions are met.

### 1.1. Practical Scope of Guarantees

Redistribution does not mean "every message immediately chases the consumer":

- The cluster connection must recognize the remote queue/consumer properly.
- The source queue must have no matching local consumers per broker rules.
- `redistribution-delay` must allow transfer; `-1` disables it.
- Messages already dispatched/in-flight to consumer B are not recalled until the connection/session resolves or rolls back.
- Selectors, grouping, filters, routing types, `message-load-balancing` mode, and topology all affect behavior.
- New messages sent after A already has a consumer may **route directly to A**, never undergoing redistribution.

**Outcome to prove**: a `jobId` enqueued on B **before A had a consumer** is subsequently processed successfully by consumer A when B has no local consumer.

## 2. Distinguishing Redistribution from Routing, Failover, and Replication

| Mechanism | Trigger Condition | What Changes | Meaning |
|---|---|---|---|
| **Initial message routing** | Producer sends a new message | Picks local or remote queue per load-balancing mode | Does not require pre-existing backlog |
| **Redistribution** | Source queue has backlog, lacks local demand; remote node has matching consumer | Moves **messages already stored in the queue** to the remote queue | Prevents stranding when consumers change nodes |
| **Client reconnect/failover** | JMS/transport link drops or client restarts | Changes **where the client connects** | Does not automatically move existing backlog |
| **HA replication/shared-store failover** | Primary broker fails, backup takes over | Transfers authority over state/storage per HA policy | Protects availability/durability against broker failure |
| **Scale-down** | Node stops via broker shutdown procedure | Transfers state/messages per scale-down mechanism | Not the same trigger as redistribution |

Here **both A and B remain running**, each with independent storage. Only the consumer location changes. If B dies and its journal/storage becomes inaccessible, redistribution **cannot replace HA/backups** to recover unavailable bodies.

### 2.1. Why `ON_DEMAND` Routing Is Not Enough for Older Messages

A verifiable timeline:

~~~text
T0  A and B both have queue lab.redistribute, no consumers yet.
T1  Producer connects directly to B and commits J1...J20.
    -> Queue B holds backlog: no remote consumer demand exists.
T2  Worker B receives/commits J1 and J2, then closes.
    -> Queue B retains J3...J20; consumerCount(B) = 0.
T3  Worker A connects to queue lab.redistribute on A.
    -> B learns A has remote consumer demand.
T4  Once delay and routing conditions are met, backlog redistributes.
T5  Worker A commits J3...J20.
~~~

If A is started **before T1**, new messages may be **initially forwarded** from B to A via `ON_DEMAND`. Seeing A receive messages then does **not** prove redistribution.

## 3. Required Conditions on Source and Destination

| Condition | Why Important? | How to Verify |
|---|---|---|
| A and B share cluster topology | B must know the remote binding on A | Cluster links, clean topology/logs |
| Cluster connection covers the address | If filtered out of the cluster, no path exists | Check cluster connection prefix/filter |
| Matching queue logic/routing | Remote queue must accept messages under compatible routing | Both have anycast queue `lab.redistribute` |
| B holds committed backlog | Without pending messages there is nothing to move | `messageCount(B)>0` before A gets a consumer |
| B has no remaining local consumer | Redistribution avoids stealing work from active consumer B | `consumerCount(B)=0` |
| A has a matching consumer | Somewhere needing the waiting messages | `consumerCount(A)>0` |
| B's address setting enables redistribution | `-1` means disabled | Effective `redistribution-delay` on B |
| Compatible cluster load-balancing mode | `OFF` blocks forwarding/redistribution | Lab uses `ON_DEMAND` |
| B/A can exchange cluster messages | Cluster auth or connector failures block remote demand | Cluster logs/JMX, test cluster reachability |
| No blocking special configuration | Selectors, `JMSXGroupID`, exclusive/last-value/non-destructive have specific semantics | Start with a plain queue, no selector |

**Common mistake:** `redistribution-delay` lives inside **address-settings**, so it must match the **address name**, not the consumer, broker, or JMS connection name. For `lab.redistribute`, use an exact match to scope the lab's impact.

### 3.1. Redistribution Does Not Preempt In-Flight Messages

A message may already be:

- Dispatched/prefetched to client B without yet being processed by the app.
- Received by app B without yet calling `acknowledge()` or `session.commit()`.
- Committed in the database while the broker has not yet received the JMS ACK.

If B closes/disconnects, Artemis handles un-ACKed deliveries per rollback/redelivery; the message returns to pending if still valid. **Only then** can it become eligible for transfer to A.

~~~mermaid
stateDiagram-v2
    [*] --> PendingB: send/commit to B
    PendingB --> InflightB: dispatch B
    InflightB --> Completed: ACK/commit B
    InflightB --> PendingB: rollback/lost connection
    PendingB --> Waiting: no local consumer, remote A demand
    Waiting --> PendingA: redistribution
    PendingA --> InflightA: dispatch A
    InflightA --> Completed: ACK/commit A
    InflightA --> PendingA: rollback/reconnect
~~~

This diagram is a **conceptual model**, not Artemis's exact internal state names or transaction internals. Do not infer from it that the consumer's database commits atomically with the JMS transaction.

### 3.2. A "Hung" Consumer Can Still Hold Local Demand

If `consumerCount(B)>0` because worker B is hung on a SQL lock or processing a very long job, Artemis can still treat B as having local demand. Setting `redistribution-delay=0` does not resolve a **consumer that has not actually closed**.

Inspect consumer count, delivering count, prefetch/credits, processing duration, and broker connection failure detection; never assume "the app was scaled down" guarantees the local queue consumer is gone.

## 4. `message-load-balancing` Governs How the Cluster Moves Messages

In Artemis, `cluster-connection` has `message-load-balancing`. Its value controls how messages route across queues on multiple nodes, so distinguish it from `redistribution-delay`.

| Mode | Core Behavior | Relevance to Consumer Relocation |
|---|---|---|
| `ON_DEMAND` | Forwards **new messages** to another node when matching consumer demand exists | Lab choice: illustrates both demand-based initial routing and backlog redistribution |
| `STRICT` | Balances forwarding across matching nodes/queues per cluster policy, even when demand differs from `ON_DEMAND` | Does not automatically mean every worker receives quickly; backlog can sit on consumerless nodes |
| `OFF` | Disables standard cluster load-balancing message forwarding | Do not rely on this when expecting automatic backlog transfer across cluster |
| `OFF_WITH_REDISTRIBUTION` | Keeps initial routing like `OFF` while allowing **redistribution** when remote consumers appear | Useful to keep new messages on the ingress node while freeing stranded backlog; check **supported Artemis version** |

**`ON_DEMAND` ≠ redistribution.** New messages can travel B→A via `ON_DEMAND` immediately upon send, whereas messages previously enqueued on B still require redistribution to move.

**`OFF_WITH_REDISTRIBUTION` ≠ `ON_DEMAND`.** Use it when you want to restrict forwarding upon initial arrival while letting a queue without local consumers shed backlog to nodes with demand. Check release notes and runtime version before using this mode name on older systems.

A cluster connection can include:

~~~xml
<message-load-balancing>ON_DEMAND</message-load-balancing>
~~~

To switch to `OFF_WITH_REDISTRIBUTION`, apply it across **all relevant cluster connections** on a supported version, restart/reload per procedure, and test both **new** messages and messages **already sitting in the queue**. Do not update only one node if peer nodes carry conflicting policies.

## 5. `redistribution-delay`: How Long After Local Consumers Disappear?

Artemis provides `redistribution-delay` inside `<address-setting>`, measured in **milliseconds**.

~~~xml
<!-- Fragment inside <address-settings> of Artemis broker.xml -->
<address-setting match="lab.redistribute">
  <redistribution-delay>3000</redistribution-delay>
</address-setting>
~~~

Common settings:

| Value | Meaning | Trade-Off |
|---|---|---|
| `-1` | Disables automatic redistribution under this policy | Backlog can stay on the old node until a local consumer returns |
| `0` | Allows redistribution immediately once conditions hold | Low latency, but prone to ping-ponging when consumers flap |
| `3000` | 3-second delay per Artemis mechanism | Avoids premature moves during brief reconnects |
| `30000` | 30-second delay | Reduces thrashing risk, though jobs wait longer on remote nodes |

**This is not TTL, `redelivery-delay`, or `scheduled-delivery-delay`.** `redistribution-delay` controls when a broker can consider moving backlog **when a queue has no local consumers**. Redelivery delay controls retries after rollback; the two timers can interact, yet do not replace one another.

Across many Artemis versions, the default `redistribution-delay` is **`-1` (disabled)**; verify effective address settings for your version/deployment. Never assume redistribution is automatically active just because two brokers connected.

### 5.1. Do Not Define Strict SLAs Using Delay Alone

With `redistribution-delay=3000`, never promise "consumer A will receive the message exactly 3 seconds after A connects." Actual latency also depends on:

- When queue B lost its last consumer; the timer may start **before** A appears.
- Cluster propagation so B sees A's binding/consumer demand.
- Message eligibility to transfer and effects of transactions/selectors/groups.
- Backlog size, cluster bridge throughput, page store, disk, and network.
- Whether consumer A has credits and actually processes/commits.

**Accurate testing** requires logging timestamps for `consumerCount(B)=0`, `consumerCount(A)>0`, first old job received, and final job completed.

### 5.2. Match by Address, Not FQQN, for Policy

A lab queue can be described as:

~~~text
Address: lab.redistribute
Queue:   lab.redistribute
FQQN:    lab.redistribute::lab.redistribute
~~~

Policy `match="lab.redistribute"` targets the **address** name. Do not use `lab.redistribute::lab.redistribute` as a default address-settings pattern. Using wildcard `match="#"` can affect many other addresses; stick to **exact match** in the lab.

In production, match rules can inherit from broader patterns, so inspect the **effective policy** rather than trusting a single line of XML.

## 6. Configuring Two Artemis Brokers for Live Verification

Two Artemis instances run on the **same lab machine**, each with its **own data directory**. Client/Core ports:

| Broker | Netty/Core Acceptor | Connector Used by Peer to Reach It |
|---|---|---|
| A | `127.0.0.1:61616` | `node-a` |
| B | `127.0.0.1:61617` | `node-b` |

The examples below are **fragments of `<core>` in `etc/broker.xml`**. If your file already has `<connectors>`/`<acceptors>`/`<cluster-connections>`, **merge child elements into existing sections** rather than creating duplicate sections. Element order and remaining elements must conform to the exact Artemis version's schema.

### 6.1. Broker A — Local Connector A, Remote Connector B

~~~xml
<!-- BROKER A: merge into matching sections of <core> -->
<connectors>
  <connector name="node-a">tcp://127.0.0.1:61616</connector>
  <connector name="node-b">tcp://127.0.0.1:61617</connector>
</connectors>

<acceptors>
  <acceptor name="core">tcp://0.0.0.0:61616?protocols=CORE</acceptor>
</acceptors>

<cluster-connections>
  <cluster-connection name="lab-cluster">
    <connector-ref>node-a</connector-ref>
    <retry-interval>500</retry-interval>
    <message-load-balancing>ON_DEMAND</message-load-balancing>
    <max-hops>1</max-hops>
    <static-connectors>
      <connector-ref>node-b</connector-ref>
    </static-connectors>
  </cluster-connection>
</cluster-connections>
~~~

`connector-ref=node-a` is **node A's** connector, advertised as its cluster address. In `static-connectors`, A points to **B**.

### 6.2. Broker B — Local Connector B, Remote Connector A

~~~xml
<!-- BROKER B: merge into matching sections of <core> -->
<connectors>
  <connector name="node-a">tcp://127.0.0.1:61616</connector>
  <connector name="node-b">tcp://127.0.0.1:61617</connector>
</connectors>

<acceptors>
  <acceptor name="core">tcp://0.0.0.0:61617?protocols=CORE</acceptor>
</acceptors>

<cluster-connections>
  <cluster-connection name="lab-cluster">
    <connector-ref>node-b</connector-ref>
    <retry-interval>500</retry-interval>
    <message-load-balancing>ON_DEMAND</message-load-balancing>
    <max-hops>1</max-hops>
    <static-connectors>
      <connector-ref>node-a</connector-ref>
    </static-connectors>
  </cluster-connection>
</cluster-connections>
~~~

`connector-ref=node-b` is **B's** connector; B uses `static-connectors` to connect to A. In a two-node lab, `max-hops=1` is the simple choice for single-hop forwarding.

**Requirements beyond these fragments:**

- Each broker must have **separate persistent journal/bindings/paging/large-message directories**; two active nodes must never write to the same journal.
- Both brokers need compatible cluster credentials/security/roles per version; never commit real passwords to Git.
- Brokers A/B need **distinct node identities** persisted in their respective data directories.
- If your existing `broker.xml` defines an `<address>` filter on `cluster-connection`, make sure it **covers `lab.redistribute`**. The sample omits the filter so it does not block the lab.
- Running two brokers on the same host also requires separating other ports (web console, management, extra acceptors), not just the two Core ports above.
- `127.0.0.1` works only when brokers A and B share the same host/network namespace. Under Docker/Kubernetes, use hostnames/DNS actually reachable **from the peer broker**, never localhost across containers.
- If brokers use TLS on cluster connectors, configure CA, SAN, cluster user/roles, and certificates accordingly; this example isolates redistribution mechanics over Core TCP in a sandbox.

### 6.3. Identical Queue and Delay on Both Nodes

Each broker needs a same-named anycast queue to hold backlog:

~~~xml
<!-- In <addresses> on both A and B -->
<address name="lab.redistribute">
  <anycast>
    <queue name="lab.redistribute" durable="true"/>
  </anycast>
</address>
~~~

And address setting:

~~~xml
<!-- In <address-settings> on both A and B -->
<address-setting match="lab.redistribute">
  <redistribution-delay>3000</redistribution-delay>
</address-setting>
~~~

**Why on both A and B?** In the lab, B is the source transferring to A. In production, consumers can relocate in reverse; configuring the policy on both lets A redistribute as well if it ends up with backlog and zero local consumers.

When a cluster has multiple anycast queues on the same address, distinguish **routing among queues** from **redistributing backlog already inside a queue**. This lab intentionally uses one identically named queue per node rather than worker-specific queues.

## 7. Proving the Cluster Link Works Before Sending a Batch

Having both brokers running **is not enough**. Run a precheck via web console/JMX/management API for your Artemis version:

1. Cluster topology on both A and B shows **two nodes**, with connections not repeatedly retrying auth/transport.
2. Both A/B have address `lab.redistribute` with durable anycast queue `lab.redistribute`.
3. Ensure the application user has send/receive permissions and the cluster user has internal permissions to exchange bindings/forwarding.
4. Before testing, ensure zero consumers and zero leftover backlog on A/B.
5. Initially send to B with no consumer on A; **queue B** must increase `messageCount`.
6. Once worker B closes, **`consumerCount(B)=0`**; wait for any in-flight messages from the old worker to resolve.
7. Once worker A connects, **`consumerCount(A)>0`**; subsequently A's logs show `eventId`s from the batch sent in step 5.

Management metric names vary by Artemis version. Key concepts to watch include **message count/pending**, **delivering count**, **consumer count**, **messages added/acknowledged**, and cluster connection status.

Note: queue A may not retain messages long enough for the console to show rising pending counts, because consumer A receives/commits right away. **Logging `batchId`, `jobId`, and ACK counts** in Java is more reliable than a queue depth snapshot. Never conclude redistribution merely because total `messagesAdded` rose: you must also prove the messages were **enqueued on B before A had demand**.
## 8. Java Jakarta JMS: Create Batch on B, Consume Part on B and the Rest on A

The lab uses **Java 17+**, compatible Artemis broker/client versions, and Maven artifact `org.apache.activemq:artemis-jakarta-client`. JMS classes belong to `jakarta.jms`; do **not** use `javax.jms` from ActiveMQ Classic 5.x.

Example Maven dependency if your project lacks an Artemis BOM:

~~~xml
<properties>
  <!-- Real illustrative version; replace with a version tested
       compatible with your broker/JDK. -->
  <artemis.version>2.37.0</artemis.version>
</properties>
<dependencies>
  <dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>${artemis.version}</version>
  </dependency>
</dependencies>
~~~

This is a **Maven fragment**, not a complete `pom.xml`. Do not assume the example version is the latest; production should pin versions via BOM/lockfiles and integration-test against the running broker version.

Both programs take a port argument to **force selection of endpoint A or B for the initial connection**. To keep the lab repeatable, verify in the broker console that the connection actually attached its consumer to the intended node; custom client topology/load balancing or failover URLs might pick another node.

### 8.1. Producer: Send Persistent Batch to B, Commit Before Consumer A Exists

File `ClusterBatchSender.java`:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Queue;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ClusterBatchSender {
    private static final String QUEUE = "lab.redistribute";

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Missing env " + name);
        }
        return value;
    }

    public static void main(String[] args) {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: ClusterBatchSender <port> <batchId> <count>");
        }

        int port = Integer.parseInt(args[0]);
        String batchId = args[1];
        int count = Integer.parseInt(args[2]);
        if (port < 1 || port > 65535 || count < 1
                || !batchId.matches("[A-Za-z0-9_-]{1,50}")) {
            throw new IllegalArgumentException("Invalid arguments");
        }

        String url = "tcp://127.0.0.1:" + port;
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(
                requiredEnv("JMS_USER"),
                requiredEnv("JMS_PASSWORD"),
                JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue(QUEUE);
            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(0L);

            try {
                for (int i = 1; i <= count; i++) {
                    String jobId = batchId + "-" + i;
                    producer.setProperty("batchId", batchId)
                            .setProperty("jobId", jobId)
                            .setProperty("sequence", i);

                    // Small body to avoid paging/large-message effects in lab.
                    producer.send(queue, "JOB:" + jobId);
                }

                context.commit();
                System.out.println("COMMIT_CONFIRMED brokerPort="
                        + port + " batch=" + batchId + " count=" + count);
            } catch (RuntimeException error) {
                // If commit response is lost, outcome may be UNKNOWN.
                // Client rollback does not prove the broker did not commit.
                try {
                    context.rollback();
                } catch (RuntimeException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
~~~

**Why use transactions:**

- `SESSION_TRANSACTED` groups the batch into a JMS send transaction.
- `COMMIT_CONFIRMED` prints only after `context.commit()` succeeds.
- `DeliveryMode.PERSISTENT` and a durable queue test backlog retention across restarts under the appropriate failure model; this lesson **does not itself verify HA durability**.
- Stable `jobId` and `batchId` allow reconciling every job **regardless of forwarding/redelivery**.
- Passwords come from environment variables in the lab, **never** logged or passed as CLI args. Production should use rotatable secret sources and process lifecycle management.
- If the producer loses the commit response, a retry can create two messages carrying the same `jobId`; rely on idempotency, not just `JMSMessageID`.

### 8.2. Consumer: Log Node, `jobId`, and Commit Each Message

File `ClusterBatchReceiver.java`:

~~~java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ClusterBatchReceiver {
    private static final String QUEUE = "lab.redistribute";

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Missing env " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: ClusterBatchReceiver <port> <batchId> <maxCount>");
        }

        int port = Integer.parseInt(args[0]);
        String expectedBatch = args[1];
        int maxCount = Integer.parseInt(args[2]);
        if (port < 1 || port > 65535 || maxCount < 1
                || !expectedBatch.matches("[A-Za-z0-9_-]{1,50}")) {
            throw new IllegalArgumentException("Invalid arguments");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://127.0.0.1:" + port);

        try (JMSContext context = factory.createContext(
                requiredEnv("JMS_USER"),
                requiredEnv("JMS_PASSWORD"),
                JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue(QUEUE);
            JMSConsumer consumer = context.createConsumer(queue);
            context.start();

            int committed = 0;
            while (committed < maxCount) {
                Message message = consumer.receive(30_000L);
                if (message == null) {
                    System.out.println("RECEIVE_TIMEOUT port=" + port
                            + " committed=" + committed);
                    break;
                }

                try {
                    String batchId =
                            message.getStringProperty("batchId");
                    String jobId =
                            message.getStringProperty("jobId");
                    int sequence =
                            message.getIntProperty("sequence");

                    if (!expectedBatch.equals(batchId)
                            || jobId == null
                            || !(message instanceof TextMessage)) {
                        // Lab requires a clean queue with no other batches.
                        context.rollback();
                        throw new IllegalStateException(
                                "Unexpected message on lab queue");
                    }

                    String body = ((TextMessage) message).getText();
                    System.out.printf(
                            "RECEIVED port=%d batch=%s job=%s "
                            + "seq=%d redelivered=%s jmsId=%s body=%s%n",
                            port, batchId, jobId, sequence,
                            message.getJMSRedelivered(),
                            message.getJMSMessageID(), body);

                    // Demo logs only. Production: commit DB+inbox before JMS.
                    context.commit();
                    committed++;
                    System.out.println("ACK_COMMITTED port="
                            + port + " jobId=" + jobId);
                } catch (Exception processingFailure) {
                    try {
                        context.rollback();
                    } catch (RuntimeException rollbackFailure) {
                        processingFailure.addSuppressed(rollbackFailure);
                    }
                    throw processingFailure;
                }
            }

            System.out.println("DONE port=" + port
                    + " committed=" + committed);
        }
    }
}
~~~

**Points to read carefully:**

1. Each process has its own `JMSContext`/consumer; sharing a **JMS Queue** name does not mean consumer A gets a duplicate copy of a job already committed by B.
2. The consumer commits immediately after logging each message. In applications with SQL/service calls, do **not** treat logging as a durable side effect; implement inbox/idempotency and ACK after processing.
3. `JMSRedelivered` helps observe redeliveries, **not prove a message underwent cluster redistribution**; use timelines and broker queue metrics.
4. The code throws an error on an unexpected batch; run on a **dedicated, clean queue** so you do not loop-rollback jobs from another batch.
5. Stopping B via process exit after `maxCount=2` closes the consumer; verify `consumerCount(B)=0` to confirm B truly has no local demand left.
6. `JMSContext` manages one transacted session; its methods are used sequentially within the process—do not share one context across parallel worker threads.

## 9. Lab Procedure: Proving Backlog J3...J20 Moves B→A

Set environment variables `JMS_USER` and `JMS_PASSWORD` to a lab user with proper permissions. After building with Maven and preparing the classpath, the following are **sample commands assuming `CLASSPATH` is set**:

~~~bash
# 1. Both A and B are running, queues on both nodes clean.
# Do not run consumer A when publishing.
java -cp "$CLASSPATH" ClusterBatchSender 61617 RUN001 20

# 2. Let B process only two messages and then close its consumer completely.
java -cp "$CLASSPATH" ClusterBatchReceiver 61617 RUN001 2

# 3. Confirm broker B has no remaining consumer. Then open A.
java -cp "$CLASSPATH" ClusterBatchReceiver 61616 RUN001 18
~~~

In PowerShell or Windows CMD, classpath/env syntax differs from Bash above; use IDE/Maven Exec on Windows. Never pass passwords in command-line args.

### 9.1. Mandatory Milestones to Record

| Milestone | B | A | What to Record |
|---|---|---|---|
| Before publish | Queue empty, consumers 0 | Queue empty, consumers 0 | Both broker instances and cluster link healthy |
| After `RUN001 20` | 20 messages pending, absent other consumers/initial routing | No messages received | Proof the batch **is on B** |
| After receiver B takes 2 | 18 messages remaining for delivery; consumers back to 0 | No consumer | `ACK_COMMITTED` logs for J1/J2 on B |
| Open receiver A | B sees remote demand across cluster | `consumerCount(A)=1` | Timestamp when A begins waiting |
| After redistribution | Pending on B drops as forwarded/ACKed | A receives J3...J20 | Logs of the 18 previously sent job IDs |
| After completion | No remaining pending for `RUN001` | All 18 ACKed | Total 20 unique `jobId`s processed |

**A queue count at one instant is a snapshot that changes rapidly while consumers receive.** If you never captured backlog on B before A opened, the experiment **did not distinguish** initial forwarding from redistribution.

Do not assume messages always arrive or complete in ascending `sequence` order. Because of clustering, prefetch, rerouting, and transactions, use `sequence` only to **verify set completeness**, not to claim strict FIFO.

### 9.2. Verifying by Toggling Redistribution On and Off

Run two independent trials on a clean queue (or separate lab batches/instances):

- **Run 1:** `redistribution-delay=-1` on B. With no consumer on B, A cannot receive the J3...J20 backlog from B via redistribution. Verify brokers still hold a cluster link and queue B retains pending messages.
- **Run 2:** `redistribution-delay=3000` on B (and similarly on A). With the same producer/consumer sequence, A progressively receives the backlog from B once eligible.

Modifying `broker.xml` requires reload/restart as supported by your version; verify the **effective policy** actually applied afterward. **Do not change config mid-run while `RUN001` is still unprocessed** if you want clean, interpretable experiments.

### 9.3. Reverse Direction Test A→B

After completing the first batch, swap roles:

1. Producer sends a new batch to A **while B has no consumer**.
2. Let consumer A process a few jobs and exit.
3. Open consumer B and reconcile the previously sent `jobId`s received on B.

Bidirectional testing verifies connectors, cluster credentials, `address-settings`, and queue configs on **both nodes**, avoiding silent one-way forwarding gaps.
## 10. Tricky Cases: `consumerCount`, Selectors, Prefetch, and Grouping

A connected cluster with `redistribution-delay=3000` where A still receives no backlog **is not necessarily** an Artemis bug. Isolate each hypothesis.

### 10.1. B Still Has a Local Consumer

A worker may be **stuck in application code** while its JMS connection stays alive. Management still reports `consumerCount(B)=1`. Thus the condition of zero local consumers to trigger redistribution may not be met.

Remediation: inspect instances/processes, session/consumer lifecycles, graceful shutdown, and broker connection failure detection. Never assume raising/lowering `redistribution-delay` pulls messages from an old consumer that is still connected.

### 10.2. Messages Are In-Flight on B

Prefetch/consumer-window buffering can put B's messages in **delivering** state, un-ACKed, even if the worker has not called `receive()` for every message yet. Once the client closes, un-ACKed messages must return to broker-managed pending state per rollback/reconnect semantics before becoming eligible for transfer.

Therefore inspect simultaneously:

~~~text
B.messageCount
B.deliveringCount
B.consumerCount
A.consumerCount
application-logs: jobId, ACK_COMMITTED, connection close
~~~

Never look solely at `messageCount(B)`; part of the backlog may be **in-flight**, not gone.

### 10.3. Incompatible Selectors, Filters, and Routing

Suppose A's consumer uses a selector:

~~~java
// Only messages with property "kind=pdf" satisfy the selector.
JMSConsumer consumer =
        context.createConsumer(queue, "kind = 'pdf'");
~~~

Meanwhile older messages on B lack property `kind`, or have `kind='csv'`. A **is not an eligible consumer** for those messages; do not assume matching cluster demand merely from `consumerCount(A)>0`.

Similarly, verify queue filters, anycast/multicast routing types, queue names, and actual FQQNs. A subscription on **another topic** does not generate demand for this queue.

**The baseline lab intentionally omits selectors.** To test selectors, add properties to the producer accordingly and record filtering behavior.

### 10.4. `JMSXGroupID` and Business-Key Ordering

When an application sets:

~~~java
message.setStringProperty("JMSXGroupID", accountId);
~~~

Artemis supports message grouping, and behavior when consumers leave a node can depend on group ownership/group handlers, cluster topology, and version. Test:

- Do messages in the same group still respect business ordering boundaries after moving?
- If an un-ACKed message is redelivered, does the new consumer duplicate side effects?
- Does a hot group pin backlog to a single consumer/node?
- Does changing or resetting the group owner during failover alter completion order unexpectedly?

**Do not use redistribution as a cluster-wide FIFO guarantee.** It solves finding an active consumer for stranded backlog, not every `orderId` ordering requirement.

### 10.5. Consumer on A Stops Right After B Starts Transferring

If A gets a consumer and disconnects right away, B may not finish transferring backlog, and messages moved to A become consumerless backlog in turn. With `redistribution-delay=0` on both nodes, workloads can bounce back and forth if consumers flap.

This is **thrashing**: rising cluster traffic and journal/disk work without advancing business completion. A small positive delay and worker placement stability usually beat setting 0 everywhere.

## 11. Redistribution Does Not Eliminate Redelivery and Duplicates

### 11.1. Crash After Database Commit Before JMS Commit

Job `RUN001-7` on B is received by consumer B:

~~~text
B sends job RUN001-7 to Worker-B
Worker-B COMMITs database invoice/report result
Worker-B crashes before JMS ACK/commit
B returns unacknowledged delivery to pending state
Consumer-B no longer exists
A has remote consumer -> B redistributes job to A
Worker-A receives RUN001-7
~~~

If Worker-A executes the side effect again without checking, the same job can produce **two invoices/reports**. Redistribution is not end-to-end exactly-once.

How to protect:

1. Producer generates and preserves a **fixed business `jobId`** across all retries.
2. Consumer records an **idempotency inbox** with unique key `(consumerName, jobId)`.
3. Write the business side effect and inbox row in the **same database transaction** if sharing one DB.
4. Commit the JMS session/ACK only after the DB commit succeeds.
5. Upon redelivery to A, the consumer sees the inbox row already exists → skips the side effect, yet still ACKs/commits JMS.

PostgreSQL example:

~~~sql
CREATE TABLE processed_jobs (
    consumer_name TEXT NOT NULL,
    job_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, job_id)
);

BEGIN;
INSERT INTO processed_jobs (consumer_name, job_id)
VALUES ('billing-workers', 'RUN001-7')
ON CONFLICT DO NOTHING
RETURNING job_id;

-- In application code: execute business mutation only if
-- the INSERT above actually returned a new row.
-- INSERT INTO invoices (...);

COMMIT;
~~~

**Never execute business mutations unconditionally** after `ON CONFLICT DO NOTHING`. The conditional boundary must be enforced in code/SQL.

If the side effect calls an external API outside the database (email/payment/object storage), you need a provider idempotency key or workflow state machine. A local inbox does not make external API calls atomic with the DB.

### 11.2. Unknown Producer Commit and Cluster Redistribution

If a producer sends a batch to B and loses the `commit()` response, the client does not know whether B committed. Retrying the same batch can create **two JMS messages for the same `jobId`**, both of which can be routed/redistributed across the cluster.

Use a **transactional outbox** holding `jobId`/payload alongside consumer idempotency; never use `JMSMessageID` as a business key, because resends usually assign new JMS IDs.

### 11.3. `JMSRedelivered` Does Not Indicate "Redistributed"

`JMSRedelivered=true` means the provider considers the message redelivered, not an immutable trace that "B moved the message to A." A message can redistribute without `JMSRedelivered=true`, or be redelivered **on the same broker B** without redistribution.

To prove the path, combine:

- Producer logs confirming the batch was enqueued on B while A had no consumer.
- Queue B holding backlog at that time.
- Queue B losing local demand while A gains remote demand.
- Established cluster connection.
- Consumer A logs receiving the exact old `jobId`s.
- Pending/delivering/ACK counts reconciled on both nodes.

## 12. Tuning: Choose Delay Based on Consumer Churn, Not Guesswork

Two opposing forces:

- **Delay too low:** brief consumer reconnects trigger cluster transfers, raising traffic and risking thrashing during autoscaling/rebalancing swings.
- **Delay too high:** consumers moved to A while B's backlog waits idly, increasing `oldestPendingAge` and breaching job deadlines.

Evidence-based selection:

1. Collect normal consumer B reconnect times (e.g., p95/p99 deploy downtime distribution).
2. Collect max backlog wait SLAs and post-transfer processing capacity.
3. Choose a delay long enough to ride out **brief** disconnects without violating SLOs.
4. Test scale-down/scale-up, worker rolling restarts, and network blips in the lab.
5. Measure **time from `consumerCount(B)=0` to first old job received on A**, plus **full backlog drain time**.
6. Observe cluster bridge message counts, network/disk utilization, and redeliveries/duplicates.
7. When changing `redistribution-delay`, reload/restart per your version and verify the effective setting.

Illustrative targets:

| Workload Characteristic | Delay Direction |
|---|---|
| Worker B typically reconnects in 1–2 seconds | A positive delay like 3–5 seconds can avoid premature moves |
| Workers truly shift zones for several minutes | No need to wait excessively before letting A process |
| Latency-sensitive messages | Test lower delays and keep worker topology steadier |
| Streaming / large backlog workloads | Measure cluster traffic, batch transfer, and disk pressure before lowering delay |
| Strict per-business-key ordering required | Consider grouping/partitioning; do not rely on delay for ordering |

Numbers are discussion examples, **not Artemis defaults or SLA guarantees**.

### 12.1. Redistribution Does Not Increase Total System Capacity

If B holds 20,000 waiting jobs and worker A processes only 10 jobs/s, moving the backlog to A **will not** finish it instantly. If producers keep sending 30 jobs/s, backlog still grows.

Distinguish:

- **Queue redistribution latency:** how long old messages take to move to a node with consumers.
- **Processing latency:** how long the consumer takes to finish the business action.
- **Backlog drain time:** how long to clear the accumulated batch.

Monitor all three; speeding up message forwarding cannot substitute for scaling consumers/databases.

## 13. Diagnostic Matrix When Redistribution Does Not Happen

| Observation | Possible Cause | Verification / Action |
|---|---|---|
| B has 18 pending, A has consumer, **cluster link down** | Connector host/port, auth, TLS, network | Fix cluster link; do not just lower delay |
| Link healthy, B local `consumerCount > 0` | Old worker not closed or zombie connection | Close/drain consumer B; watch in-flight |
| Link healthy, B consumer=0, A consumer=0 | Consumer A not started or connected to wrong node | Check endpoints/connections and consumer management |
| Link healthy, A `consumerCount > 0`, wrong selector | Remote demand does not match messages | Test without selector, then add intentional filter |
| B has pending, cluster address filter mismatches | Cluster connection does not forward that address | Inspect `<address>` prefix and bindings |
| B policy still `redistribution-delay=-1` | Redistribution not enabled or config not reloaded | Fix exact address setting, restart/reload per version |
| Cluster uses `OFF` | Forwarding/redistribution disabled | Use `ON_DEMAND` or compatible mode supported by version |
| Queues A/B differ in routing type or queue name | No matching remote binding | Provision matching anycast queue on both nodes |
| B messages delivering/in-flight | B client prefetch or unresolved transaction | Wait/close valid B consumer; check delivering count |
| A receives a few jobs then stops | Worker exception, DB bottleneck, ACK/rollback | Check error logs, delivering queue, retry/DLQ |
| A receives unexpected `jobId`s | Dirty queue, old batch, or new producer routed directly | Use unique `batchId`; separate producer/consumer windows |
| Messages bounce rapidly A↔B | Flapping consumers, delay too low | Reduce churn, use positive delay, observe topology |
| Queue B drops to 0, A logs nothing | Expiry/purge/DLQ, selector, consumed elsewhere | Audit ACK/expiry/DLQ and all consumers |
| Broker failover loses backlog | HA/persistence failure, not redistribution itself | Investigate journal/replication/backup per failure model |

**Always reconcile messages by business `jobId`**, rather than comparing before/after queue counts and assuming every message arrived.

## 14. Fault Injection to Distinguish Mechanisms Cleanly

### Test A — `ON_DEMAND` Routes New Messages Only

1. Open consumer A from the start.
2. Send a new batch to B.
3. Observe many messages appearing on A immediately.
4. Confirm B **never held that batch as pending backlog before A opened**.

**Conclusion:** this can be **initial forwarding**, insufficient to prove redistribution.

### Test B — B Holds Backlog Before Consumer A Appears

1. Send a batch while neither node has a consumer.
2. Capture queue counts on B.
3. Let B consume 2 jobs, then exit.
4. A subscribes; watch the old backlog move B→A.

**Conclusion:** isolates the backlog transfer path, matching this lesson's goal.

### Test C — `redistribution-delay=-1`

1. Use a fresh batch and clean queues.
2. Disable redistribution on B's address and verify the policy applied.
3. Repeat B holding backlog and A appearing.
4. Verify B keeps pending messages instead of A receiving via redistribution.

**Conclusion:** an active cluster link does not imply redistribution is enabled.

### Test D — B Still Has a Local Consumer While A Is Idle

1. Keep worker B connected while simulating slow processing.
2. Open worker A.
3. Measure `consumerCount`/`deliveringCount` on B and queue lag.
4. Close B cleanly and compare behavior.

**Conclusion:** must inspect exact source consumer state.

### Test E — Kill Worker B After DB Commit Before JMS Commit

1. Persist `jobId` and business side effect in one DB transaction.
2. Kill worker B before JMS commit.
3. Open A; observe redelivery/redistribution per policy.
4. Verify inbox prevents duplicate side effects.

**Conclusion:** message relocation does not guarantee exactly-once business processing.

### Test F — Cluster Link Interrupted

1. While B holds backlog, block the A↔B cluster link **only in an isolated lab**.
2. A has a consumer, yet B cannot forward.
3. Restore the link and observe topology and backlog drain.
4. Ensure no split-brain/other HA components are impacted.

**Conclusion:** redistribution requires a healthy cluster connection; it is not a store-and-transfer mechanism when a peer is permanently gone.

## 15. Reasoning Exercises with Answers

### A. Messages on B, A Has a Consumer; Why Have They Not Moved?

B still shows `consumerCount=1` and `deliveringCount=50`, even though operations thought worker B was scaled to 0.

**Answer:** a local consumer may still exist or hold in-flight deliveries; redistribution conditions are not met. Inspect connections/sessions and graceful shutdown instead of blindly lowering delay.

### B. Why Is Looking Only at A's Receive Log Insufficient?

The producer sent J1..J20 **after A opened a consumer** with `ON_DEMAND`.

**Answer:** messages may have been initially routed straight to A. To prove redistribution, observe J1..J20 pending **on B before A subscribed**.

### C. How to Keep Messages Local on Send, Yet Allow Backlog Transfer When Workers Move?

**Answer:** Evaluate `OFF_WITH_REDISTRIBUTION` if your Artemis version supports it; configure delay and test behavior. `ON_DEMAND` allows forwarding new messages on remote demand, not strictly matching "move old backlog only."

### D. B `messageCount` Drops Yet A `messageCount` Stays 0; Were Messages Lost?

**Answer:** Insufficient evidence. Consumer A may receive/ACK fast enough that backlog never builds on A. Reconcile `jobId`s in A's logs, messages acknowledged, delivering counts, and DLQ/expiry.

### E. B Worker Committed DB Before Crashing Prior to ACK; Can Redistributing to A Reprocess It?

**Answer:** Yes. Redistribution and redelivery do not span JMS and DB transactions. Use unique `jobId`/inbox and ACK after business commit.

### F. Does a 3,000 ms Delay Guarantee Jobs Arrive at A Exactly 3 Seconds After A Connects?

**Answer:** No. The timer ties to having zero local consumers and is subject to cluster topology propagation, in-flight resolution, transfer time, consumer credits, and load.

### G. Two-Broker Cluster with Independent Storage: B Loses Disk Permanently; Can Redistribution Recover B's Messages?

**Answer:** No. Redistribution needs B or message state to remain accessible. Disk loss requires HA replication/shared store/backups/DR, not consumer relocation.

## 16. Production Pre-Flight Checklist Before Enabling Redistribution

- [ ] Clearly defined the goal as **moving stranded backlog**, not initial routing or HA failover?
- [ ] Both nodes have healthy cluster topology/connectors and security?
- [ ] Cluster connection covers the target address, with sensible `max-hops`/routing?
- [ ] Queues across nodes share compatible names, routing types, and filters, proactively provisioned?
- [ ] Checked effective `redistribution-delay` on the backlog-holding node, not just XML text?
- [ ] `message-load-balancing` mode matches requirements and is supported by the running version?
- [ ] Checked `consumerCount` and `deliveringCount` on the source node before expecting redistribution?
- [ ] Tested plain queues before adding selectors/grouping?
- [ ] Have `jobId`/`batchId` logs proving messages sat pending on source before target consumer opened?
- [ ] Measured time to first redistributed delivery and backlog drain time, not just cluster port ping?
- [ ] Tested consumer churn, broker restarts, cluster link drops, and A→B reverse flow?
- [ ] Implemented idempotency/inbox, unknown JMS commit/redelivery handling, and DLQ?
- [ ] Monitoring covers queue age, pending/delivering, cluster link status, retries, and disk/network usage?
- [ ] Delay chosen from reconnect distributions and SLOs; not blindly set to 0 everywhere?
- [ ] Rollback plan ready if cluster traffic/latency spikes after enabling redistribution?

## 17. Conclusion

In an ActiveMQ Artemis cluster, **message redistribution** addresses the situation where **messages already reside in a queue on broker B while matching consumers have moved to broker A**. B can transfer remaining pending backlog across the cluster once it has no local consumers, A has remote consumer demand, and policy allows. This mechanism **moves waiting messages**—it does not relocate consumer JVMs, perform HA replication, or handle initial routing of new messages.

Two parameters must be read together: **`message-load-balancing`** on the cluster connection and **`redistribution-delay`** on address settings. `ON_DEMAND` is suitable for learning the mechanism, while `OFF_WITH_REDISTRIBUTION` is worth considering to curb new-message forwarding while rescuing stranded backlog (where supported by version). Negative delays disable it, zero triggers early, and positive delays dampen flapping when consumers oscillate.

Finally, **prove it with timelines and `jobId`s**: backlog existed on B before A had consumers, B dropped to zero local consumers, A received and committed the exact old jobs. Whenever workers perform side effects, protect correctness with **stable `jobId`s, inbox/idempotency, explicit transaction/ACK boundaries, and redelivery/DLQ observability**. Only then does redistribution improve continuity without turning consumer relocation into duplicate processing or runaway backlogs.
