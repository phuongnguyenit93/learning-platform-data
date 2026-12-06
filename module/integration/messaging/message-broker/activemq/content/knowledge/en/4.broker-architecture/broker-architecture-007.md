# Distinguishing Consumer Scaling, Broker Scaling, and Data Redundancy

> **Chapter:** Broker Architecture  
> **Scope:** Apache ActiveMQ Classic, Apache ActiveMQ Artemis, and Java/JMS systems handling asynchronous messaging.  
> **Objective:** Choose the right solution when you need to increase processing capacity, increase message ingestion/routing/storage capacity, or protect service availability and data against failures.

## 1. Three Problems Frequently Conflated

An ordering system receives 800 events/second from multiple applications. Consumers take 40 ms on average per event; the queue grows continuously. The operations team considers:

1. Adding Java consumer instances.
2. Running another ActiveMQ broker and forming a cluster/network.
3. Adding a standby broker with a data replica.

All three may add more processes, yet they solve **three distinct bottlenecks**:

| Problem | Direct goal | Unit scaled | Example | What it does NOT automatically provide |
| --- | --- | --- | --- | --- |
| **Consumer scaling** | Increase **business processing** speed for messages already received by the broker | Workers, threads, or consumer instances | Scaling from 4 to 16 workers reading the same queue | More broker journal IOPS/CPU/write capacity; data replication for fault tolerance |
| **Broker scaling** | Increase capacity to **accept, store, route, and deliver messages** | Multiple **active** brokers sharing load | Two active Artemis nodes with queues/addresses distributed across load | Recovery of a failed node's data; speeding up bottlenecked Java handlers |
| **Data and broker redundancy** (*high availability / disaster recovery*) | Reduce downtime and/or data loss when a node, disk, or zone fails | Standby copies, shared store, replication, backups, failover mechanisms | Artemis primary–backup where backup takes over when primary fails | Doubling normal throughput when the backup sits idle |

**Decision rule:** look at the **actual bottleneck** and the **failure scenario to survive**, not merely whether a solution adds “more machines.”

### 1.1. Looking at the Message Path

```mermaid
flowchart LR
    P[Producer / event source] --> B[Broker: accept, store, route, dispatch]
    B --> Q[(Queue / subscription)]
    Q --> C1[Consumer 1]
    Q --> C2[Consumer 2]
    Q --> CN[Consumer N]
    C1 --> D[(Target service / DB)]
    C2 --> D
    CN --> D
```

There are three resource groups:

- **Consumer:** processing CPU, threads, DB connections, external API call duration, commit/ack rate.
- **Broker:** sockets, routing CPU, memory, page/cache, journal/IOPS, network, and destination count.
- **Data/availability:** whether messages are durably persisted, which failure domain holds the copy, whether a standby broker can take over, and whether clients can reconnect and process safely.

The following sections separate how to scale each group.

## 2. Consumer Scaling: Speeding Up Processing on a Single Queue

### 2.1. Competing Consumers on a Queue

Two consumers reading **one queue** normally compete for messages; the broker delivers each dispatch to **one** consumer on that queue. As you add workers, independent messages can be processed in parallel:

```mermaid
flowchart TD
    Q[(Queue: orders.tasks)]
    Q --> W1[Worker A]
    Q --> W2[Worker B]
    Q --> W3[Worker C]
    Q --> W4[Worker D]
    W1 --> DB[(Order DB)]
    W2 --> DB
    W3 --> DB
    W4 --> DB
```

This is the standard mechanism to scale queue processing in both **ActiveMQ Classic** and **Artemis**. You do not create a new queue for each replica. If every worker reads a topic with its own subscription instead, the same message may be delivered to **every** worker—completely different from competing consumers.

For topics that must deliver **one copy per business group** while sharing load inside each group, Artemis offers shared subscriptions/JMS shared consumers or equivalent subscription queues; Classic commonly uses Virtual Topics + one dedicated queue per group. API details vary by version, but the **scaling principle** stays the same: replicas must share one consumer group, rather than each replica owning its own stream copy.

### 2.2. Estimating the Required Number of Consumers

Notation:

- \(\lambda\): queue arrival rate (messages/second).
- \(t\): average processing time of one consumer per message (seconds), including external calls and commits if any.
- \(N\): number of truly parallel processing consumers.
- \(u\): target utilization per consumer, e.g., \(0.70\) to leave headroom for traffic fluctuations.

If a consumer processes sequentially, the **theoretical capacity** per consumer is roughly \(1/t\). To keep up steadily with ingress while keeping headroom:

\[
N \ge \left\lceil \frac{\lambda \times t}{u} \right\rceil
\]

For example, \(\lambda=800\) messages/s, \(t=0.040\) s, and \(u=0.70\):

\[
N \ge \left\lceil \frac{800 \times 0.040}{0.70} \right\rceil
= \lceil 45.71\rceil
= 46
\]

With **20** consumers, target capacity is roughly:

\[
\mu \approx \frac{20 \times 0.70}{0.040}=350\ \text{messages/s}
\]

While enough messages exist to consume, the backlog grows by roughly \(\lambda-\mu=450\) messages/s; after 10 minutes it can grow by about **270,000 messages**. This is strictly an **estimation model**; measure real processing times (including p95/p99), bursts, transactions, lock contention, and downstream rate limits.

**Key limitation:** the formula assumes \(N\) workers genuinely run in parallel and the broker can feed them fast enough. If a target DB only allows 25 concurrent transactions, adding 100 consumers can worsen latency.

### 2.3. Factors That Prevent Linear Consumer Scaling

| Mechanism / bottleneck | Symptom | Mitigation |
| --- | --- | --- |
| **Slow broker dispatch** | Workers sit idle despite deep queue | Check broker I/O/CPU, paging, prefetch, and flow control |
| **Target DB/API saturated** | More consumers spike p95 processing latency | Cap concurrency, batch appropriately, optimize queries, or scale downstream |
| **Ordering requirements** | A stream of messages cannot run concurrently | Group by business key and parallelize **across** groups |
| **`JMSXGroupID` / exclusive consumer** | Many workers running, yet only a few stay busy | Check active group count and group-pinning behavior |
| **Prefetch / consumer window** | One worker hoards unacked messages while others starve | Tune prefetch (Classic) or consumer window/flow control (Artemis) per version and workload |
| **Large transactions, frequent rollbacks** | Low throughput, rising redelivery | Keep transactions small, make handlers idempotent, classify errors, tune retry/DLQ |
| **Too many connections/contexts** | Broker exhausts sockets/heap, GC spikes | Bound and reuse resources per app lifecycle; bind each session/context to one thread |

With JMS sessions, spawning multiple threads does **not** permit sharing one `JMSContext` or `Session` across all threads. Give each worker its own context/session (or use a managed container/pool), avoiding concurrent receive/ack calls on a single session.

### 2.4. Java Example: Increasing Workers on **One Queue**

The example below uses the Artemis JMS client in the **`jakarta.jms` namespace**. Start a test broker listening on `tcp://localhost:61616`, with queue auto-create enabled or the queue pre-created. Include the `artemis-jakarta-client` dependency matching your project's Artemis version. Each worker owns **one dedicated transacted `JMSContext`**, consumes from the **same queue**, and commits only after successful processing.

```java
import jakarta.jms.*;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.*;

public final class CompetingConsumersDemo {
    private static final int WORKERS = 4;
    private static final int MESSAGES = 12;

    private static void process(TextMessage message) throws JMSException {
        // Replace with business processing idempotent on eventId.
        String eventId = message.getStringProperty("eventId");
        System.out.printf("%s processed %s%n",
                Thread.currentThread().getName(), eventId);
    }

    public static void main(String[] args) throws Exception {
        String url = args.length > 0
                ? args[0]
                : "tcp://localhost:61616";
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);
        String runId = UUID.randomUUID().toString();
        String queueName = "probe.worker.scale." + runId;

        // Seed 12 messages into a dedicated queue for this test run.
        try (JMSContext publisher = factory.createContext()) {
            Queue queue = publisher.createQueue(queueName);
            JMSProducer producer = publisher.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);

            for (int i = 0; i < MESSAGES; i++) {
                TextMessage message =
                        publisher.createTextMessage("order-" + i);
                message.setStringProperty("eventId", runId + "-" + i);
                producer.send(queue, message);
            }
        }

        CountDownLatch completed = new CountDownLatch(MESSAGES);
        ExecutorService pool = Executors.newFixedThreadPool(WORKERS);
        List<Future<?>> tasks = new ArrayList<>();

        try {
            for (int i = 0; i < WORKERS; i++) {
                tasks.add(pool.submit(() -> {
                    // Never share a JMSContext across workers.
                    try (JMSContext context = factory.createContext(
                            JMSContext.SESSION_TRANSACTED)) {
                        Queue queue = context.createQueue(queueName);
                        JMSConsumer consumer = context.createConsumer(queue);

                        while (completed.getCount() > 0
                                && !Thread.currentThread().isInterrupted()) {
                            Message message = consumer.receive(500);
                            if (message == null) continue;

                            try {
                                if (!(message instanceof TextMessage)) {
                                    throw new IllegalStateException(
                                            "Payload is not a TextMessage");
                                }
                                process((TextMessage) message);
                                context.commit(); // Acknowledge after processing.
                                completed.countDown();
                            } catch (Exception ex) {
                                context.rollback(); // Allow redelivery.
                                throw ex;
                            }
                        }
                    }
                    return null;
                }));
            }

            for (Future<?> task : tasks) {
                task.get(30, TimeUnit.SECONDS);
            }
            if (completed.getCount() != 0) {
                throw new IllegalStateException(
                        "Remaining " + completed.getCount() + " messages");
            }
            System.out.println("Processed all " + MESSAGES + " messages");
        } finally {
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

**What to observe properly:** total messages committed by the **group** is 12; there is no requirement that all four workers receive exactly three each, as scheduling or prefetch may distribute unevenly. When repeating the test, vary `WORKERS` from 1 to 4 and measure total duration and CPU across **consumers, broker, and DB**. The queue uses a unique name to avoid stale data; clean up test destinations afterward using broker management tools.

In production, error handling needs bounded retries, redelivery/DLQ policies, and idempotency checks. A JMS transaction **does not automatically span** business database transactions; if the DB commits and JMS commit fails, the message can return and duplicate side effects.

## 3. Broker Scaling: Increasing Capacity to Accept, Store, and Route Messages

### 3.1. When Does a Single Broker Become the Bottleneck?

Typical signs:

- Producers are blocked by producer flow control, or persistent send latencies rise.
- Journal/disk IOPS, fsync, paging, or network saturates while consumers still have free capacity.
- Large counts of destinations, connections, or in-flight messages drive up broker CPU/heap/GC.
- Queues keep growing even with enough fast workers to consume them.
- Workload isolation is needed: payments should not suffer because of high-volume analytics traffic.

Adding **active** brokers can expand capacity, but effectiveness depends on **how messages are distributed**. Running two brokers while every producer and consumer still points to broker A adds zero practical capacity from B.

### 3.2. Four Common Layouts

| Layout | Mechanism | Actual effect | What to verify |
| --- | --- | --- | --- |
| **Workload split by broker** | Group A queues/topics on broker 1, group B on broker 2; producers pick the right endpoint | Isolates journals, CPU, and faults by business domain | Router/service discovery, destination mapping, workload migration |
| **Multiple active brokers in an Artemis cluster** | `cluster-connection` shares topology/binding info and can route/redistribute messages between nodes | Distributes messages/destinations and consumers across brokers | `address`, routing type, local/remote queue bindings, load-balancing policy, rebalance/redistribution |
| **Classic Network of Brokers** | Network connectors forward messages across brokers based on subscription/consumer demand | Interconnects brokers and distributes consumers/workload per network design | Network TTL, demand forwarding, selectors, subscription advisories, loops/duplicates |
| **Multiple primaries, each with a backup** | Multiple active brokers share load; paired backups protect each primary | Combines **broker scaling** and **HA** | HA pair bindings, capacity of each backup, client failover, journal placement |

Two critical points not to miss:

1. **An Artemis cluster does not create a single global journal.** Nodes exchange topology/bindings and forward messages per configuration; each message lives on a specific node/queue rather than automatically replicating to every node. **`cluster-connection` is not `ha-policy`.**
2. **Classic Network of Brokers is not automatic HA replication.** Forwarding across the network is demand-driven routing, not a synchronous backup copy of the source broker's message store.

### 3.3. Illustration of a Multi-Node Active Cluster

```mermaid
flowchart TB
    P[Producers] --> LB[Client routing / endpoints]
    LB --> A[Broker A: active]
    LB --> B[Broker B: active]
    A <-->|cluster routing / bindings| B
    A --> QA[(Queue / journal A)]
    B --> QB[(Queue / journal B)]
    QA --> WA[Consumers A]
    QB --> WB[Consumers B]
```

The link between brokers A and B does not represent full data replication. In Artemis, configure `message-load-balancing` and `redistribution` to suit your needs; per-broker queues and consumer demand govern where messages live. Never assume “two brokers = double throughput”: shared bottlenecks can remain in storage, connection gateways, network links, routing, or the target DB.

**Capacity example:** if one node sustains 500 messages/s, two evenly loaded nodes *can* approach 1,000 messages/s. If the entire hot destination remains on node A, the system stays near 500 messages/s. Always test under realistic distributions, persistent messages, and failure tests.

### 3.4. Ordering and Moving Messages Between Brokers

Scaling out brokers makes ordering harder:

- Messages traversing multiple producers/routes/queues may lose **global ordering**.
- Adding brokers, redistribution, failover, or redelivery can make observed order differ from send order.
- If you only need **per-order** ordering, route consistently by `orderId`/group and avoid concurrent processing for the same key.
- If you need strict total order on a single stream, parallelization and scale-out are constrained; state this trade-off explicitly before choosing a topology.

Never substitute node count for an ordering contract. Test with multiple producers, failover, and redeliveries—not just sequential sends in a single process.

## 4. Broker and Data Redundancy: Protecting Against Failures

### 4.1. Three Terms to Keep Distinct

- **Durable/persistent message:** the broker persists messages per delivery mode and configuration. `PERSISTENT` messages aim to survive a broker restart under the JMS contract; yet data on a **single disk** remains at risk if the disk or machine fails.
- **High availability (HA):** a standby component can continue service when the primary broker goes down. Requires **sufficiently fresh data**, role coordination, and client reconnect/failover.
- **Disaster recovery (DR):** recovery from large-domain failures (loss of an entire cluster, storage array, network zone, or site); usually needs replication/backups to another failure domain and rehearsed recovery procedures.

Operational objectives:

| Objective | Meaning | Example target |
| --- | --- | --- |
| **RTO** (*Recovery Time Objective*) | Maximum tolerable outage duration before service resumes | 30 seconds for consumers to reconnect |
| **RPO** (*Recovery Point Objective*) | Maximum acceptable window of recent data loss at failure | 0 **durably confirmed** messages, if actually guaranteed and tested |
| **Data durability** | Do messages and ack/transaction state survive the defined failure type? | Process crash differs from total disk loss |
| **Failover consistency** | Can primary and backup both accept writes simultaneously? | Requires split-brain/fencing protection |

Never claim RPO=0 just because a UI says “replication enabled”: verify when the broker confirms sends, whether the journal is flushed, whether replication is synchronous or asynchronous per configuration, and whether a network split could produce two primaries.

### 4.2. Common Redundancy Topologies

**A. Single broker, local persistence**

```text
Producer --> Broker A --> Journal on disk A --> Consumer
```

Can recover across process restarts if storage remains intact; losing the host or disk can lose both service and data. Persistence contributes to durability, **but is not redundancy**.

**B. Primary–backup using shared store**

```text
Producer/Consumer --> Primary (active)
                          |
                    Shared journal  <--- Backup (standby)
```

Primary and backup access a shared durable store, typically requiring compatible storage and locking/leader coordination. When the primary fails, the backup takes over the journal. **Shared storage can become a single point of failure** if not independently protected; compute HA does not equal storage HA.

**C. Primary–backup using replication**

```text
                   replicated journal/state
Primary (active) ---------------------------> Backup (standby)
      |                                         |
 local journal                             local journal
```

Both nodes have separate local storage; the standby synchronizes state according to the product's protocol and configuration. Explicitly design when the backup may promote to primary, when clients receive send confirmations, how broken replication links are handled, how the old node rejoins, and split-brain prevention.

**D. Multi-primary cluster + HA per primary**

```mermaid
flowchart TB
    Clients[Producers / Consumers] --> A[Primary A active]
    Clients --> B[Primary B active]
    A <-->|cluster routing| B
    A --> JA[(Journal A)]
    B --> JB[(Journal B)]
    A -. HA replication .-> AB[Backup A standby]
    B -. HA replication .-> BB[Backup B standby]
    AB --> JAB[(Backup journal A)]
    BB --> JBB[(Backup journal B)]
```

This combines **two independent goals**: A and B both serve normal traffic, while backups A/B take over on failure. Depending on actual setup, shared-store can replace replication. Only *active* brokers share normal capacity; dedicated standby backups do not contribute to everyday throughput.

### 4.3. How Do Classic and Artemis Mechanisms Differ?

| Aspect | ActiveMQ Classic | ActiveMQ Artemis |
| --- | --- | --- |
| Scaling across brokers | **Network of Brokers**, network connectors, virtual destinations, or manual workload partitioning | **Cluster connections**, topology/bindings, routing/redistribution; or manual workload partitioning |
| Redundancy | **Master/slave** configurations per version, e.g., shared file system or JDBC store; check supported store types and modes for the exact release | **Primary–backup HA**, commonly via **shared-store** or **replication** |
| Message store | E.g., **KahaDB** or JDBC persistence adapter per config | Journal/paging/bindings on node storage; replication or shared-store governed by HA policy |
| Client failover | E.g., Classic **failover transport**; check client URL, retries, transactions | Artemis clients have topology/reconnect/failover; configure locator/connection factory and test on target version |
| What NOT to assume | Having a network connector **does not** mean the original message is backed up | Having a cluster-connection **does not** mean the journal is replicated |

Classic and Artemis have distinct versions, storage engines, transports, and HA options; configurations from one line cannot be copied directly to the other. In particular, older Classic HA models vary in support status by release; always read the official documentation for the **exact broker version in production**.

### 4.4. Even With Backups, Verify Application Behavior

A failure between steps can leave an ambiguous state:

```text
1. Producer sends message M
2. Broker writes M / replicates to backup
3. Primary loses connection before producer receives reply
4. Client reconnects unsure whether M was accepted
5. Application retries M -> potential duplicate message
```

Similarly, a consumer may have written to the DB before the broker recorded JMS ack/commit. After failover, the message is redelivered. Therefore:

- Producers attach a stable **business event ID** per event; retries keep the same ID.
- Consumers are **idempotent**: check processed IDs via unique constraints or an inbox table.
- Ack/commit only after processing succeeds; understand transaction boundaries between JMS and DB.
- Monitor redeliveries, DLQs, duplicates, and messages **in-flight** during disconnects.
- Test failover actively **while sending persistent messages** and **mid-commit**—not only when the broker is idle.

HA keeps the service running and improves data survival odds, yet does not automatically turn standard queue/JMS messaging into “exactly-once business processing.”

## 5. Choosing a Solution by Observed Symptoms

### 5.1. Quick Diagnostic Table

| Symptom | Verification measurement | Preferred solution |
| --- | --- | --- |
| Queue depth grows, worker CPU high, broker disk/CPU have headroom | Processing time, busy workers, dequeue vs. enqueue rate | **Add/tune consumers**, optimize handlers |
| Queue depth grows, workers idle, broker I/O or CPU high | Journal latency, paging, enqueue/dispatch latency, producer blocked | Tune broker/storage; if one node is insufficient, **spread load across multiple brokers** |
| One “hot” workload impacts all destinations | Per-broker CPU/heap/journal, queue hot spots | **Isolate workloads/destinations** onto separate brokers or explicitly routed clusters |
| Broker restart causes multi-minute downtime | Client-measured RTO, reconnect, journal recovery | **HA primary–backup** and improve client failover |
| Disk failure could lose critical messages | Storage layout, retention, replication level, restore tests | **Data redundancy** in a separate failure domain, test RPO |
| Entire site outage stops service | Failure scope, cross-site replication, site-switch runbook | **Multi-region/site DR** with producer/consumer recovery strategy |
| Duplicate messages after network glitches | ID logs, producer retries, consumer redeliveries, commit state | **Idempotency/transactions**; adding brokers will not fix the root cause |

### 5.2. Short Decision Tree

```mermaid
flowchart TD
    A{What is the main issue?}
    A -->|Processing cannot keep up| C{Is Consumer/DB the bottleneck?}
    C -->|Yes| CS[Scale consumers / optimize handlers & DB]
    C -->|No, broker is busy| BS[Scale broker / storage / routing]
    A -->|Outages or data loss| F{Which failure domain to survive?}
    F -->|Process / node| HA[HA primary-backup + failover]
    F -->|Disk / site| DR[Replication / shared-storage HA / DR]
    A -->|Both throughput and fault tolerance| BOTH[Multiple active primaries, each with its own HA]
```

Do not wait until a broker “dies” to design HA; fault tolerance is engineered upfront from **RTO/RPO goals** and message-stream criticality.

## 6. Measuring so You Do Not Scale the Wrong Layer

### 6.1. Signals to Sample Together

| Group | Metrics | Interpretation |
| --- | --- | --- |
| **Ingress** | Enqueue rate, publish/send latency, producer blocked time | Demand and pressure placed on the broker |
| **Consumer** | Dequeue/ack rate, processing duration p50/p95/p99, busy workers, DB/API errors | Business processing capacity |
| **Backlog** | Queue message count, oldest message age, unacknowledged/delivering count | Catch-up ability and delay risk |
| **Broker** | CPU, heap/GC, memory/page usage, disk usage/IOPS, journal sync latency, connection count | Routing/storage limits |
| **Reliability** | Replication/backup health, failover count/duration, reconnect failures, measured RPO/RTO | Actual fault tolerance |
| **Processing quality** | Redelivery count, DLQ depth, duplicate rate, transaction rollbacks | Errors that aggregate throughput can hide |

Avoid looking solely at **queue depth**: a queue can stay near 0 because **producers are throttled**, even though the system fails to keep up with demand. Conversely, high queue depth during a short burst is not automatically an incident if consumers can drain the backlog before SLA limits.

### 6.2. Two Simple Yet Useful Formulas

**Backlog rate of change** (estimated over a steady interval):

\[
\frac{\Delta Q}{\Delta t} \approx \lambda - \mu
\]

where \(\mu\) is the rate of **successful processing and ack/commit**. If \(\lambda > \mu\) persists, backlog grows; adding brokers without raising consumer \(\mu\) will not clear accumulated work.

**Time to drain backlog** once ingress returns to normal, when \(\mu > \lambda\):

\[
T_{\text{drain}} \approx \frac{Q_0}{\mu-\lambda}
\]

For example, a backlog of 36,000 messages, new ingress of 400 messages/s, and steady consumer throughput of 500 messages/s requires roughly **360 seconds (6 minutes)** to clear, excluding load spikes or retries. This is a workload calculation, not a default broker SLA.

### 6.3. Controlled Experiments

Run at least four rounds in an environment matching production persistence, security, producer confirmations, and message sizes:

1. **Baseline:** one active broker, fixed consumers; measure sends, processing, backlog, and resources.
2. **Scale consumers:** keep broker topology fixed, raise consumers 1 → 2 → 4 → 8; find where throughput stops scaling linearly and pinpoint the bottleneck.
3. **Scale brokers:** keep total workers and traffic fixed, genuinely distribute load across two active brokers; check for hotspots and inter-broker traffic.
4. **Failover/DR:** under live load, cleanly stop the primary or simulate node/storage failure; measure client reconnects, missing/duplicate IDs, backlog, and recovery duration.

Never use a single test that only checks “messages arrived at a consumer” to claim both **scalability** and **data durability**. Failover tests must reconcile the producer's **set of IDs** against successful processing records and DLQ/backlog state.

## 7. Design Example: Needing Both Scale and HA

Suppose a system has two streams:

- **Payments:** 100–200 messages/s, zero missed messages allowed, minimize duplicate side effects, low RTO.
- **Analytics:** 1,500–3,000 messages/s, large payloads, higher processing delay acceptable.

Reference design:

```mermaid
flowchart LR
    PayP[Payment producer] --> PayA[Broker P active]
    PayA --> PayQ[(payments queue)]
    PayQ --> P1[Payment worker 1]
    PayQ --> P2[Payment worker 2]
    PayA -. HA replicate .-> PayB[Broker P backup]

    AnaP[Analytics producer] --> AnaA[Broker A active]
    AnaA --> AnaQ[(analytics queue)]
    AnaQ --> A1[Analytics workers]
    AnaA -. HA replicate .-> AnaB[Broker A backup]
```

Here:

- **Consumer scaling:** increase payment workers when the payment DB permits; increase analytics workers when backlog grows and the warehouse still has capacity.
- **Broker scaling / isolation:** separate payments and analytics onto distinct active brokers to prevent journal/CPU/flow-control contention; if analytics grows further, shard analytics across more active primaries.
- **HA:** each primary has its own backup, replication/storage strategy, and client failover settings; standbys do not count toward daily capacity.
- **Business recovery:** use event IDs, idempotent handlers, transactions, and redelivery/DLQ to keep outcomes accurate during broker role transitions.

**Do not blindly deploy this entire topology.** If one broker still has headroom and meets RTO/RPO, one broker plus backup may be more appropriate; if the payment DB is the bottleneck, adding brokers will not raise payment throughput.

## 8. Failures to Simulate to Validate the Architecture

| Scenario | What to measure | Passing sign |
| --- | --- | --- |
| Sudden 3x spike in producer rate | Enqueue latency, queue age, flow control, time to drain | System throttles gracefully and recovers within SLA |
| Kill 1/4 of consumers | Throughput, backlog, redelivery, redistribution to remaining workers | Zero loss of committed messages; surviving workers continue |
| Active broker runs out of disk/IOPS | Producer timeout/flow control, journal latency, alerts | Detected before disk fills; no false durable confirmations |
| Network partition between cluster nodes | Routing/redistribution, per-node queue state | Does not assume cluster heals all partitions automatically; clear state and runbook |
| Kill primary mid-persistent-send | Failover time, missing/duplicate IDs, publisher retries | Meets agreed RTO/RPO; duplicates handled safely |
| Lose replication link | Backup status, promotion eligibility, split-brain | At most one primary accepts writes; clear alerts |
| Lose site storage/data | Restore duration, backup freshness, site-switch procedure | Meets DR targets verified by actual drill |

In production, destructive testing requires an approved rehearsal plan, rollback procedures, and an authorized maintenance window. For learning, start in a lab environment using a known set of message IDs.

## 9. Misconceptions to Avoid

**“Adding consumers always scales throughput linearly.”** False when the broker, DB, network, prefetch, or ordering constraints become the limit. You may only add connections and redeliveries.

**“I have two brokers in a cluster, so data always has two copies.”** False: cluster routing does not necessarily replicate journals. Inspect exact HA/storage settings and verify where data lives.

**“One primary and one backup doubles capacity.”** False when the backup merely waits to take over. Normal throughput is mainly determined by **active primaries**.

**“PERSISTENT messages cannot be lost under any failure.”** False if the sole storage is destroyed, durability settings fall short, or send/commit states were in-doubt during a crash. Define failure domains, storage, replication, and confirmation points.

**“Failover will never redeliver a message.”** False: producers/consumers can lose responses right at a network failure. Redeliveries and duplicate sends must be handled in the business layer.

**“ActiveMQ Classic and Artemis can share cluster/HA configs.”** False: the two products have separate routing architectures, stores, and HA mechanisms. Consult documentation for the exact **product version**, broker, and client before modifying config.

## 10. Architectural Decision Checklist

- [ ] Define SLAs: throughput, p95/p99 latency, max backlog age, RTO, RPO.
- [ ] Distinguish **handler**, **broker**, and **availability/storage** bottlenecks using metrics.
- [ ] Decide queue vs. topic subscription so consumer replicas either **share work** or **each receive a copy**.
- [ ] Measure capacity under realistic load: persistent messages, payload sizes, transactions, and DB rate limits.
- [ ] If scaling consumers: give each worker its own session/context; tune prefetch, ordering, message groups, acks, retries, and idempotency.
- [ ] If scaling brokers: prove routing genuinely uses multiple active nodes; inspect hotspots, inter-broker links, and journal ownership.
- [ ] If HA is required: specify primary–backup, shared-store/replication, backup health, client failover, fencing/quorum, and storage failure domains.
- [ ] If DR is required: drill full node/site loss and measure actual RTO/RPO; backups must not exist only “on paper.”
- [ ] Test failover during active in-flight producer sends, JMS transactions, and DB side effects; reconcile message IDs, backlog, and DLQ.
- [ ] Consult guides for the exact version of **ActiveMQ Classic or Artemis**; never equate clustering with replication or HA.

## 11. Applied Exercises

1. **Queue has 50,000 messages, broker CPU 15%, disk 20%, two consumers at CPU 95%.** Do you scale brokers or consumers first? Which metrics prove the right choice?
2. **Queue has 50,000 messages, eight consumers idle, high journal latency.** Why might adding more consumers make things worse? What is a sound measurement and broker-scaling plan?
3. **An Artemis cluster has three active nodes but no HA configured.** One node loses its entire disk: can messages still stored on that node be recovered reliably from the other two? Why?
4. **A primary–backup pair shares the same storage.** Does it survive losing a broker process? Does it automatically survive corruption of the shared storage?
5. **Consumer committed the DB, and the primary crashed before JMS commit.** What can happen during failover? What mechanisms protect business correctness?
6. **Strict per-`orderId` ordering is required.** How do you raise concurrency while keeping order within a single order? What limits will you hit?

**Guided answers:** (1) prioritize consumers and measure dequeue/handler throughput; (2) the broker is I/O-bottlenecked—inspect journal/paging then partition load; (3) no—clustering does not automatically replicate journals; (4) survives process/compute failure per failover conditions, does not replace storage HA; (5) messages may redeliver, requiring idempotency/inbox/appropriate transactions; (6) partition/group by orderId to parallelize across groups, accepting limits from hot groups.

## 12. Version-Specific Reference Documentation

- [ActiveMQ Classic — Networks of Brokers](https://activemq.apache.org/components/classic/documentation/networks-of-brokers): network connectors, routing, and consumer demand.
- [ActiveMQ Classic — Master Slave](https://activemq.apache.org/components/classic/documentation/masterslave): Classic broker/store redundancy models and configuration prerequisites.
- [ActiveMQ Classic — What is the Prefetch Limit For?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): Classic consumer dispatch/prefetch.
- [ActiveMQ Artemis — Clusters](https://artemis.apache.org/components/artemis/documentation/latest/clusters.html): `cluster-connection`, message load balancing, and redistribution.
- [ActiveMQ Artemis — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): primary–backup HA, replication, shared-store, coordination, and client failover.
- [ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, queues, and routing types in Artemis.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): delivery, session, transaction, and acknowledgment contracts; verify against the API edition your application uses.

> **Technical takeaway:** **Consumers** process messages faster; **active brokers** carry more ingestion/storage/routing load; **data redundancy and HA** keep services alive across failures. A sound architecture can combine all three, but each layer requires its own metrics and tests to prove effectiveness.
