# Defining Recovery Objectives (RTO), Data Loss (RPO), and Failure Domains

> **Chapter:** High Availability  
> **Context:** ActiveMQ Classic and ActiveMQ Artemis provide durable queues/topics for Java/JMS applications. This lesson focuses on **setting verifiable recovery objectives**, **defining what constitutes data loss**, and **identifying failure domains** before choosing an HA model. The configurations are solely for illustrating architectural choices and testing methods, not parameter sets to apply verbatim to production.

## 1. "A Broker with a Backup" Is Not Yet a High Availability Objective

A payment system sends `PaymentRequested` commands to the `payments.commands` queue. If ActiveMQ loses connectivity for 40 seconds and then comes back up, the questions are not just "is the backup broker up?" but include:

- Can the API accept new payment commands?
- Are the commands **whose commit was confirmed to the producer** before the incident still present?
- Can the consumer reconnect, process commands, and confirm business transactions?
- Might some commands be redelivered or processed more than once?
- Does a failure of a broker, host, disk, network, or an entire deployment zone cause **both nodes** to go down together?

Three quantities must be specified (two recovery objectives and the failure domain):

| Concept | Measurable Question | Example Objective |
|---|---|---|
| **RTO — Recovery Time Objective** | After an incident, **what is the maximum time** within which the critical business function must recover? | No more than **120 seconds** when a single broker host fails |
| **RPO — Recovery Point Objective** | Upon recovery, what is the maximum amount of **data already successfully accepted by the system** whose loss is tolerated? | **RPO = 0** for persistent messages confirmed by a JMS transaction commit, within the scope of a single-node failure with an intact store |
| **Failure domain** | Which components can **fail simultaneously from the same root cause**? | Two brokers on different VMs that share a single non-HA database still share the DB failure domain |

**RTO is not an automatic guarantee of a failover configuration. RPO is not a single `true/false` option in the broker.** These are end-to-end acceptance criteria for the entire system, tied to an agreed fault model.

### 1.1. Choose the Service Boundary Before Setting Numbers

An application has at least three different levels of "recovery":

```text
Broker process starts
       ↓
JMS client connects and can send/receive
       ↓
Business handler successfully processes/commits a real command
       ↓
Old backlog is drained or queue age returns to SLO
```

If the contract says **"payments resume operating within 120 seconds"**, RTO should stop at **a new business transaction completing successfully**, not when the TCP port begins listening. Draining the backlog can have **a separate target**.

Example of a clearly defined SLO:

> For a **single broker host crash**, with the persistent store and business database intact, the system must resume successfully processing a new `PaymentRequested` command within **120 seconds**; zero loss of messages whose commit was confirmed to the producer; old backlog must return to an acceptable queue age within **10 minutes**.

These are three **different** metrics: business RTO, message store RPO, and backlog drain target.

## 2. Defining RTO: Pick Measurable Start and End Timestamps

Let:

- `t_failure`: the timestamp when **loss of functionality** begins according to the published SLI.
- `t_recovered`: the timestamp when that functionality **recovers according to the acceptance criteria**, not merely "process running".

Then:

\[
RTO_{\mathrm{observed}}=t_{\mathrm{recovered}}-t_{\mathrm{failure}}
\]

The **objective** is `RTO_target`; the drill result is `RTO_observed`. Passing one test does not prove that every future incident will fall within RTO.

### 2.1. Example of Measuring Time Components

```mermaid
flowchart LR
    F["14:00:00<br/>Broker failure"] --> D["14:00:12<br/>Detection"]
    D --> P["14:00:40<br/>Backup promoted to active"]
    P --> C["14:00:57<br/>Client reconnect"]
    C --> S["14:01:20<br/>First business commit"]
```

In the example:

| Phase | Duration | Potential Controlling Factors |
|---|---:|---|
| Failure detection | 12 seconds | TCP timeout, heartbeat, health check |
| Promote/switch active | 28 seconds | Election, journal recovery, lock, quorum |
| Client reconnect | 17 seconds | DNS/VIP, transport retry, authentication |
| Handler succeeds | 23 seconds | Consumer restart, DB, backlog, application |
| **Observed business RTO** | **80 seconds** | From `14:00:00` to `14:01:20` |

This sum is only exact because the milestones are drawn **non-overlapping**. In a real system, backup promotion and client reconnect can happen concurrently; measure using end-to-end timestamps, **do not mechanically add** independent metrics from dashboards.

### 2.2. Broker RTO and Business RTO Must Not Be Swapped

```text
14:00:40  backup becomes active      -> broker activation metric
14:00:57  producer can send again    -> messaging availability metric
14:01:20  one business commit OK     -> business RTO
14:09:00  backlog back within SLO    -> backlog recovery metric
```

A design with a "5-second broker failover" can still **miss a 2-minute RTO** if the client retries slowly, the consumer takes a long time to restart, or the downstream DB becomes overloaded.

### 2.3. RTO Must Specify Fault-Scope Conditions

Writing `RTO ≤ 2 minutes` without stating **which failure** is unverifiable. Tie the objective to a specific set of incidents, for example:

- Sudden crash of one broker JVM/container.
- Shutdown/failure of one host in an active/backup pair.
- Failure of one network interface while other network paths remain intact.
- **Does not** automatically include losing the entire shared database, losing an entire availability zone, or accidental data deletion.

Out-of-scope incidents must have **separate disaster recovery objectives**, not be hidden behind a claim of "having two brokers".

## 3. RPO: Define Which Data Counts as "Accepted"

RPO is the amount of data that may be lost after recovery, usually expressed as a **time window**. For messaging, measure both **the data-loss time window** and **the number of confirmed events that cannot be recovered**.

Message classification:

| State Before Incident | Counts as "Successfully Accepted by the System"? | Interpretation |
|---|---|---|
| Producer created `Message` object but has not called `send()` | **No** | Has not left the application |
| Producer called `send()` but transaction has not committed | **Not considered committed** | Broker may not yet hold a durable record |
| `send()/Session.commit()` outcome unknown due to connection drop | **Indeterminate** | Do not conclude data was lost or succeeded |
| Persistent message confirmed by broker per contract | **Yes**, if the send/commit operation was confirmed successful | This is the dataset to reconcile after recovery |
| Broker delivered message but consumer has not ACKed/committed | Still a delivery that may be redelivered | Do not automatically treat as lost message |
| Consumer DB committed but JMS ACK uncertain | May be redelivered | Primarily a **duplicate effect** risk, not broker RPO |

**RPO = 0 does not mean "the consumer receives only once".** Duplicates and data loss are two distinct risks; a system can lose zero messages while still delivering messages multiple times.

### 3.1. Event-Ledger-Based RPO

In a test, the producer confirms successful commits for business events with sequence numbers:

```text
Confirmed by producer:
1001, 1002, 1003, 1004, 1005

Recovered and readable after outage:
1001, 1002, 1003
```

Events `1004` and `1005` were confirmed before the incident but are no longer present in the recovered data source; **RPO=0 has been violated** under the accepted-event definition. Trace by business `eventId` and determine why they are missing; do not use `JMSMessageID` as a sequence number.

If 1004/1005 **were never confirmed as committed to the client** and were only in-flight, this incident produces an **indeterminate outcome**, and must not be counted as "two confirmed events lost" without evidence. The producer needs idempotent retry and state reconciliation.

### 3.2. Time-Based RPO Has an Important Limitation

Suppose the latest event confirmed by the producer was at `14:00:04`, while the latest recovered record exists from `14:00:01`. The data-loss window at the **tail of history** can be reported as roughly **3 seconds**, **if** you have verified there are no scattered missing events in the middle.

Looking only at "the timestamp of the last event" can miss **gaps in the middle**:

```text
Recovered: 1001, 1002, 1004, 1005
Missing:   1003
```

Time-based RPO looking at the newest event appears to be 0, yet in reality **event 1003 is lost**. Therefore, messaging tests should keep a **set of confirmed IDs**, compare against recovered IDs, and check for gaps and counts. Node clocks must be synchronized when computing time intervals.

### 3.3. When Can RPO = 0 Be Targeted?

Only set an `RPO=0` target once **failure boundaries and durability conditions** are explicit:

- Producer uses `DeliveryMode.PERSISTENT` and observes a **successful commit result**.
- Broker actually has persistence enabled, writing to a suitable durable store.
- Committed data does not depend solely on the host lost in the fault model.
- If using replication, verify **when the broker sends the producer ACK relative to when the replica is sufficiently durable**; the word "replicated" alone does not prove zero loss of confirmed messages.
- Replication/backup and storage do not fail beyond the committed fault model.
- No administrator deleted the queue, nor did TTL/expiry or a business rule intentionally drop messages before measurement began.

In a **shared-store pair with an intact store**, losing one broker process typically allows recovery of committed messages. However, if **the shared store itself fails**, this objective may no longer hold; that is a different failure domain.

## 4. Failure Domains: Identify What Is Truly Independent

A **failure domain** is a set of components that can stop or lose correctness simultaneously due to a single common cause. Two components on two separate machines **do not necessarily** belong to two independent failure domains.

```mermaid
flowchart TB
    CL["Java producers / consumers"] --> LB["Client routing / network / DNS"]
    LB --> A["Broker A - host A"]
    LB --> B["Broker B - host B"]
    A --> ST[("Shared message store / DB")]
    B --> ST
    A --> SEC["Shared identity / secrets"]
    B --> SEC
    ST --> DISK["Storage, network, replication, backup"]
```

If host A fails, B can take over. But if `ST` or the network to `ST` fails, **both A and B** can lose the ability to serve persistent messages. That is a **single point of failure** despite having two brokers.

### 4.1. Practical Failure Domain Matrix

| Failure Domain | Representative Incident | Does Broker HA Solve It Directly? | What Must Be Added |
|---|---|---|---|
| **Process/JVM** | Broker crash, OOM, deadlock | Potentially, with a ready backup | Health checks, restart, takeover |
| **Host/VM** | OS kernel panic, machine death | Potentially, if backup is on another host | Anti-affinity, independent infrastructure |
| **Persistent store** | Disk array, SAN/NFS, JDBC DB loss | **No** if both brokers share a non-HA store | Storage/DB HA, restore strategy |
| **Network** | Switch/router failure, network partition | Not by default | Redundant network paths, fencing/quorum |
| **Availability zone** | Loss of entire zone | Only if broker **and required data** reside outside failed zone | Multi-AZ, independent replication/backup |
| **Identity/secrets/TLS** | Expired secret, bad CA/cert, IAM outage | Usually no: both brokers can fail simultaneously | Controlled rotation, health checks |
| **Deployment/config** | Bad release rolled out to both | No | Canary, rollback, config testing |
| **Client/API** | Producer/consumer fails to reconnect or hangs | Broker HA cannot fix client code | Failover URI, timeouts, circuit breaker |
| **Business DB** | Consumer database down | Broker can still accept messages, but business work cannot complete | DB HA, idempotency, queue lag policy |
| **Human error** | Accidental queue deletion, retention change, store wipe | Replication can propagate bad actions | Backup/PITR, change approval, audit |

Critical design exercise: **draw the entire data path and every shared dependency**, not just two boxes labeled "broker A/B".

### 4.2. Hard-to-Spot Common-Mode Failures

Two brokers on different hosts can still share:

- A single NFS datastore or PostgreSQL primary.
- A single machine rack/zone, power source, or switch.
- An expiring certificate store and a simultaneous deployment policy.
- A single DNS zone or a misconfigured load balancer health check.
- An automation script that stops both instances.
- A consumer database that becomes a bottleneck for all streams.

"Deploying two brokers" only reduces the failure probability of **each individual broker**; it does not automatically eliminate risks from these shared dependencies.

### 4.3. Distinguishing Fail-Stop Failures from Network Partitions

- **Fail-stop:** the active node dies completely and no longer writes to the store. Backup takeover is relatively straightforward to reason about.
- **Network partition:** the active node is still running, but part of the network cannot reach it; the backup cannot tell for sure whether the active node is dead or merely isolated.

If both believe they are active and both write, there is a risk of **split-brain**. With a shared store, **locking/fencing** must guarantee a single writer; with replication, quorum/voting or a trusted arbiter may be required. **Two nodes alone usually lack enough information to distinguish a node failure from a network failure.**

## 5. Comparing HA Approaches for ActiveMQ Classic and Artemis

| Architecture | Where Does Data Live? | RPO Considerations | RTO Driven By | Prominent Failure Domains |
|---|---|---|---|---|
| **Classic shared JDBC store (active/standby)** | Brokers share one JDBC database | Can be 0 for durable commits when **DB store remains intact** | DB lock release/takeover, startup, client reconnect | DB, DB connectivity, lock service |
| **Classic shared file-store (active/standby)** | Two brokers share a supported file store | Can be 0 when shared store is safe and intact | File lock, mount/storage recovery, client reconnect | Shared storage/NFS/SAN |
| **Artemis shared-store primary/backup** | Shared journal/bindings/paging/large-message storage | Depends on durability and availability of shared store | Store lock, backup activation, consumer recovery | Shared filesystem or storage |
| **Artemis replicated primary/backup** | Each broker has its own store, synced over network | Depends on checkpoint/replication semantics and commit ACK timing | Backup synchronization, election/quorum, reconnect | Replication link, both hosts, quorum/fencing |
| **Brokers across two regions with async DR** | Data replicated asynchronously across regions | Usually **cannot assume RPO=0 by default** | Region routing, replication lag, recovery operation | Region failure, WAN, lag |

**The HA mode name alone is insufficient to deduce RTO/RPO.** You must verify ack/commit conditions, failure detection time, journal recovery, replica state, quorum/fencing, and client reconnect on the **actual deployed version**.

### 5.1. ActiveMQ Classic: A Shared JDBC Store Does Not Mean the DB Is HA

Example **illustrative configuration snippet** in Classic broker `activemq.xml` when two brokers share a JDBC store (Spring DataSource `sharedDataSource` properly declared in environment config):

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="payments-classic"
        persistent="true">

  <persistenceAdapter>
    <jdbcPersistenceAdapter
        dataSource="#sharedDataSource"
        useDatabaseLock="true"
        createTablesOnStartup="false"/>
  </persistenceAdapter>

  <transportConnectors>
    <transportConnector name="openwire"
                        uri="tcp://0.0.0.0:61616"/>
  </transportConnectors>
</broker>
```

Each broker process has its own endpoint (host A or B); both point to the **exact same pre-bootstrapped database/schema**. This is an **HA configuration fragment**, not a complete `activemq.xml`; the system requires Security, DataSource, usage/transport, lock strategy, and version-appropriate settings.

**Minimum requirements to reason about RPO:**

1. Configure `persistent=true` and a durable JDBC store.
2. `useDatabaseLock=true` (or equivalent verified locking mechanism) prevents two brokers from acting as dual writers on the same store.
3. The DB must survive a **broker host** failure; if the primary DB also dies, you are outside the same fault model.
4. PostgreSQL/MySQL replication and failover can impact transaction durability; do not treat "DB primary has a replica" as proof of RPO=0.
5. The backup broker must actually acquire the lock and recover state before accepting traffic.

**Point of caution:** if you switch to separate local KahaDB stores on the two nodes while still treating it as shared-store HA, the backup will not automatically have messages written on the active node. ActiveMQ Classic has different HA patterns across versions; do not swap the storage mechanism while keeping the same RPO assumptions.

### 5.2. Classic Client: Failover URI Helps Reconnect, Does Not Solve Data Persistence

For Classic OpenWire clients:

```text
failover:(tcp://classic-a.internal:61616,tcp://classic-b.internal:61616)?randomize=false&initialReconnectDelay=1000&maxReconnectDelay=30000&maxReconnectAttempts=-1
```

This example allows the client to retry when an endpoint fails; it does **not** make two brokers HA if the store/locking is not designed properly. `maxReconnectAttempts=-1` enables continuous retries per the client's semantics, but:

- An HTTP request must **not** wait indefinitely just because the transport is retrying.
- `send()` or `Session.commit()` may block, and the commit outcome may be uncertain when a connection drops.
- Producer logic must have a stable business `eventId` to reconcile on retry.
- If placing the URI inside an XML attribute, `&` characters must be escaped as `&amp;`; in `application.yml` or a Java String, keep `&` as-is.

RTO also depends on the application **actually reconnecting, recreating consumers, and resuming processing**, not just the failover transport staying alive.

### 5.3. Artemis: Shared-Store and Replicated Store Are Two Different Models

In Artemis, how primary/backup is organized depends on the HA policy and broker version. Example **minimal structure** of shared-store in `broker.xml` for versions using `primary/backup` naming:

Primary broker:

```xml
<ha-policy>
  <shared-store>
    <primary/>
  </shared-store>
</ha-policy>
```

Backup broker:

```xml
<ha-policy>
  <shared-store>
    <backup/>
  </shared-store>
</ha-policy>
```

This is **not** a self-sufficient `broker.xml` to run: both brokers must properly configure paths for **journal, bindings, paging, large messages** on the same Artemis-supported shared storage, connectors/acceptors, file/lock permissions, and version-compatible HA settings. Do not copy these two snippets and use **two different local disks** expecting the backup to have the data.

With **replication**, each node has its own store and the primary must transmit the necessary state to the backup. When verifying RPO, analyze:

- Is the backup **synchronized** and eligible for failover, or still undergoing initial synchronization?
- Does the producer ACK occur before or after the necessary persistence operations are durable on the replica?
- If the replication link breaks, which node is allowed to continue as primary?
- Is there a quorum/voting/fencing mechanism to prevent improper promotion?
- Does restart/failback expose stale data?

Do not blindly apply the same "RPO=0" assumption to **every replication mode/version/failure**. Only testing loss of the primary **right around commit time** provides valid evidence.

### 5.4. Client Protocol Affects the RTO Portion

Classic clients speaking OpenWire have the `failover:(...)` syntax shown above; Artemis native JMS/Core, AMQP, and OpenWire have **differences in topology awareness, reconnect, and session recovery**. Therefore:

- Use the client/protocol suited to the broker.
- Verify whether consumers are recreated, subscriptions remain intact, and destination bindings recover.
- Do not directly port all Classic Failover Transport options to Artemis native or AMQP 1.0.
- For load balancers/VIPs, health checks must target the **active/ready broker**, not merely a process with an open port.

**Client HA can be the RTO bottleneck** even when broker failover succeeds.

## 6. Fault-Domain Mapping: From System Diagram to Commitments

A practical design table should clearly record:

| Component | Where Is It Placed? | Shared Dependencies | Failure Domains to Survive |
|---|---|---|---|
| Classic A | VM-A, zone-1 | DB `amq-store`, IAM, network | Process/host A |
| Classic B | VM-B, zone-2 | **Same DB `amq-store`** | Process/host B |
| PostgreSQL store | DB primary in zone-1 | Disk, network, replication | Not guaranteed to survive loss of zone-1 |
| Java API | 3 replicas, multiple hosts | Broker endpoint, auth, DNS | Single API pod |
| Billing consumer | 4 replicas | Broker + billing DB | Single worker instance |
| Billing DB | Primary + standby | Replication/failover policy | Needs separate verification |

**Immediate finding:** if the broker database only exists in zone-1, a broker pair placed across two zones **does not yet meet** the objective of surviving complete loss of zone-1. Change the DB/store architecture or **narrow the commitment scope**; do not write a multi-zone SLA simply because broker B is in zone-2.

### 6.1. Use a Simple FMEA Table

```text
Failure mode        = shared DB primary down
Affected paths      = broker A and B cannot persist messages
Detection           = JDBC errors, failed commit, lock lost
Recovery mechanism  = DB failover and JDBC reconnect
RTO owner           = DB failover + broker recovery + client retry
RPO risk            = asynchronous DB replica missing committed writes
Mitigation          = configured durability/replication, restore test
Acceptance evidence = committed event ledger vs recovered queue
```

If there is no **actual recovery mechanism** for a failure mode, do not assign seemingly precise RTO/RPO numbers by guesswork.

## 7. Setting Objectives by Priority Tier and Failure Scenario

Not every queue needs RPO=0 and RTO=60 seconds. Classify based on data recoverability/reproducibility:

| Stream | Data-Loss Impact | Example Target RPO | Example Target RTO | Complementary Mechanisms |
|---|---|---|---|---|
| Payment commands confirmed by API | High, cannot be dropped | **0 confirmed events** under single broker host fault model | ≤ 120s business | Persistent store, producer idempotency key, inbox |
| Search index update events replayable from DB | Reproducible | Can tolerate a loss window if reliable replay exists | ≤ 15 minutes | Rebuild/replay from source of truth |
| Non-critical metrics/telemetry | Partial loss tolerated | Per telemetry data budget | Per observability budget | Sampling, store-and-forward |
| Batch reconciliation | Re-runnable from source | Per source data durability | ≤ a few hours | Checkpoints, replay, audit |

These numbers are **examples of target-setting**, not default ActiveMQ capabilities. Product, SRE, and data owners must approve them based on business impact, infrastructure cost, recoverability, and real operational time.

### 7.1. A Sufficiently Clear RTO/RPO Contract

```text
Service: payment-command-messaging
In-scope incidents:
  - Sudden crash of one active broker JVM/VM
  - Shared store, billing DB, and remaining network zone intact
Objectives:
  - Business RTO <= 120 s
  - RPO = 0 messages confirmed by producer JMS commit
  - Backlog age p95 returns to <= 30 s within 10 minutes
Recovery criteria:
  - API publishes a new event, broker durably accepts it
  - Consumer processes event and commits business DB
  - Zero missing confirmed event IDs
  - Duplicates handled idempotently
Out of scope for this commitment:
  - Loss of entire shared database or entire region
  - Administrator data deletion, application-level corruption
```

Listing **exclusions** is not shirking responsibility: it helps build **corresponding test suites** and clarifies where separate DR investment is required.

## 8. Java JMS: Producing Evidence to Test RTO and RPO

Measure using business messages with `runId` and `sequence`; **do not** infer from `JMSMessageID` or `JMSTimestamp` that a message was accepted and remains intact. The example uses **ActiveMQ Classic client 5.x**, OpenWire; it can connect to Artemis if that broker has a **compatible OpenWire acceptor** enabled.

### 8.1. Maven Dependency

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

Uses `javax.jms` matching the chosen Classic 5.x client. If the project uses Spring Boot 3.x/`jakarta.jms`, replace with a Jakarta-compatible client — **do not** mix package namespaces. The version is a pinned example, not the latest release.

### 8.2. Program `HaRtoRpoProbe.java`

Run the two modes at different times: `produce` sends persistent messages and prints evidence after `Session.commit()`; `drain` receives messages for a `runId` after the broker recovers.

```java
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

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

public final class HaRtoRpoProbe {
    private static final String QUEUE = "ha.rto-rpo.probe";

    public static void main(String[] args) throws Exception {
        if (args.length < 3) {
            throw new IllegalArgumentException(
                "Usage: produce|drain <run-uuid> <count> [broker-uri]");
        }

        String mode = args[0];
        UUID runId = UUID.fromString(args[1]);
        int count = Integer.parseInt(args[2]);
        if (count <= 0 || (!mode.equals("produce")
                && !mode.equals("drain"))) {
            throw new IllegalArgumentException("Invalid mode/count");
        }

        String uri = args.length > 3 ? args[3]
            : "tcp://localhost:61616";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(uri);

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        Connection connection = user == null || user.isEmpty()
            ? factory.createConnection()
            : factory.createConnection(user, password);

        try {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                if (mode.equals("produce")) {
                    produce(session, queue, runId, count);
                } else {
                    connection.start();
                    drain(session, queue, runId, count);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void produce(
            Session session, Queue queue, UUID runId, int count)
            throws JMSException {

        MessageProducer producer = session.createProducer(queue);
        try {
            for (int i = 1; i <= count; i++) {
                String eventId = runId + ":" + i;

                TextMessage message =
                        session.createTextMessage("event:" + eventId);
                message.setStringProperty("runId", runId.toString());
                message.setStringProperty("eventId", eventId);
                message.setIntProperty("sequence", i);

                try {
                    producer.send(message,
                        DeliveryMode.PERSISTENT, 4, 0L);
                    session.commit();

                    // Print CONFIRMED only after commit returns successfully.
                    System.out.printf(
                        "%s CONFIRMED seq=%d eventId=%s%n",
                        Instant.now(), i, eventId);
                } catch (JMSException failure) {
                    try {
                        session.rollback();
                    } catch (JMSException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }

                    // Do not guess commit outcome on network failure.
                    System.err.println("UNKNOWN/FAILED seq=" + i);
                    throw failure;
                }
            }
        } finally {
            producer.close();
        }
    }

    private static void drain(
            Session session, Queue queue, UUID runId, int maxMessages)
            throws JMSException {

        String selector = "runId = '" + runId + "'";
        MessageConsumer consumer =
                session.createConsumer(queue, selector);
        Set<Integer> observed = new HashSet<>();

        try {
            for (int n = 0; n < maxMessages; n++) {
                Message message = consumer.receive(5000L);
                if (message == null) {
                    System.out.println("NO_MORE_MESSAGES");
                    break;
                }

                try {
                    int seq = message.getIntProperty("sequence");
                    String eventId = message.getStringProperty("eventId");

                    if (!((runId + ":" + seq).equals(eventId))) {
                        throw new IllegalStateException(
                                "Corrupt event identity");
                    }

                    // Probe checks delivery only; does not write to business DB.
                    session.commit();
                    boolean first = observed.add(seq);

                    System.out.printf(
                        "%s CONSUMED seq=%d eventId=%s duplicate=%s%n",
                        Instant.now(), seq, eventId, !first);
                } catch (JMSException | RuntimeException failure) {
                    try {
                        session.rollback();
                    } catch (JMSException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                    throw failure;
                }
            }

            System.out.println(
                "UNIQUE_SEQUENCES=" + observed.size());
        } finally {
            consumer.close();
        }
    }
}
```

**Exact scope explanation of the code:**

- `UUID.fromString` normalizes `runId` before interpolating it into the selector, preventing arbitrary input injection into the selector.
- Producer uses **a JMS transacted session**, sends persistent messages, and calls `commit()` **per message**, keeping the confirmed boundary clear.
- If `commit()` throws an exception, the outcome may be **uncertain**. The `UNKNOWN/FAILED` line must not be treated as proof that the message was lost.
- `drain` commits after each delivery and records received `sequence` numbers; messages with the same sequence appearing multiple times are flagged as duplicate within a drain run.
- The program does **not** provide an external durable ledger, does not manage log loss at crash time, and does not verify business DB transactions. It is a **hands-on probe**, not an absolute RPO-proving system in production.
- `maxMessages` only caps the number of receive iterations; if there are many duplicates, multiple drain passes may be needed. For a clean durability verification test with no other consumers prior to failover, expected message count equals the confirmed count.
- Messages in the test queue have TTL equal to 0. After the test, clean up resources in a controlled manner; do not use production queues.

### 8.3. Scenario A: Verifying Durability Across Broker Restart

1. Generate a new `runId`; ensure queue `ha.rto-rpo.probe` has no other consumers reading messages of this runId.
2. Run `produce` mode with e.g. 100 events; retain the `CONFIRMED` log in a reliable location.
3. Wait for the producer to finish, then **kill the active broker**; the backup (if any) takes over, or restart the broker on the **exact same old store**.
4. Once the broker is ready, run `drain` mode with the **same runId**.
5. Compare the **set of confirmed eventIds** with the **set of consumed eventIds**. If every confirmed ID is recovered, `lostConfirmed=0` for this trial.
6. Inspect duplicates, `UNKNOWN/FAILED` attempts, and remaining messages, avoiding equating them with loss.
7. Repeat across the fault scenarios defined in the fault injection matrix; **a single PASS is just one test observation**.

Example commands (after compiling and preparing the classpath):

```bash
# Producer sends before killing the broker.
java -cp "target/classes:target/dependency/*" \
  HaRtoRpoProbe produce \
  11111111-1111-1111-1111-111111111111 100 \
  tcp://broker-a:61616

# After restart/takeover, drain the events for that runId.
java -cp "target/classes:target/dependency/*" \
  HaRtoRpoProbe drain \
  11111111-1111-1111-1111-111111111111 100 \
  tcp://broker-b:61616
```

On Windows, the classpath separator is `;` instead of `:`. The example assumes dependency JARs are already in `target/dependency`; this guide **does not run Maven/build/tests**. Hostnames, ports, and backup must be actual endpoints used in your test environment.

### 8.4. Scenario B: Verifying RTO Under Active Traffic

Scenario A measures **RPO after broker loss** well, but does not fully measure **business RTO** because the producer stopped before the failure. For RTO, a dedicated harness is needed:

- A producer steadily emits new commands and records the timestamp as each commit is confirmed.
- A consumer/business test worker records the timestamp when each new event is processed and **DB-committed** successfully.
- At exact time `t_failure`, the fault injector kills the active broker.
- Observe backup activation, client reconnect, and the timestamp of the **first successful business processing after the failure** (`t_recovered`).
- Compare `t_recovered-t_failure` against target RTO.

If using a failover URI, the producer can continue in the same process after failover, though in-flight send/commit operations may block. Set **separate test and request deadlines**; do not let indefinite retries mask failures. Producers still being able to send does not mean consumers have fully recovered.

**To measure true RPO:** the confirmed ID ledger must be durable, not merely a local log that could be lost when killing the same host. Ideally, run the harness **outside the failure domain** under test and write confirmations to an independent observability system; treat "commit succeeded but log not yet written" as **unknown**, and do not conclude data loss without sufficient reconciliation.

## 9. Designing Failure Experiments: Testing the Right Failure Domain

| Fault Injection | Scope to Isolate | What to Measure for RTO | What to Reconcile for RPO |
|---|---|---|---|
| **Kill active broker JVM** | Broker process, store intact | Promotion, reconnect, first business success | All confirmed persistent event IDs remain present |
| **Power off active host** | Host/VM, backup on different host | Time until backup active and consumer ready | Store/replica retains committed messages |
| **Cut one broker network path** | Single link/NIC only | Client timeout, reconnection | No split-brain and no loss of confirmed messages |
| **Cut Artemis replication link** | Replication path only | Policy after sync loss, recovery availability | What risk if ACK occurred while replica was out of sync? |
| **Cut JDBC/shared store** | DB or shared storage | Both brokers may become unresponsive | Do not claim RPO=0 if store fails |
| **Lose one AZ** | Entire zone A | Can services in zone B still process? | Do store and quorum retain confirmed data? |
| **DB failover** | Persistence database or business DB | DB + broker/client recovery time | Does DB replication lose ACKed transactions? |
| **DNS/VIP misroute** | Client ingress | Does client reach the actual active node? | Are messages sent to the wrong endpoint processed? |
| **Expired certificate** | Shared configuration | Do both brokers/clients go down together? | Primarily a common-mode outage, not RPO |
| **Bad rolling deployment** | Release/config | Does it auto-rollback and resume serving? | Were store/destination/retention misconfigured? |
| **Producer commit during failover** | Uncertain outcome boundary | Commit latency/wait duration | Reconcile UNKNOWN vs confirmed, measure duplicates |
| **Consumer DB commit before JMS ACK** | Two separate transactions | Handler resumes after restart | Measure duplicate side effects, do not equate with message loss |

**Safety rule:** only perform fault injection in authorized test/staging environments with a recovery plan. For storage failover, network partitions, or host shutdowns, prepare a rollback/restore path; never test recklessly on a system handling real money.

### 9.1. Multi-Layer Log Reconciliation

Each test run should capture:

```text
testRunId
faultType
tFailure
tDetection
tBackupActive
tClientReconnected
tFirstProducerCommitAfterFailure
tFirstBusinessCommitAfterFailure
tBacklogRecovered
confirmedEventIds
recoveredEventIds
unknownCommitAttempts
duplicateEventIds
missingConfirmedEventIds
brokerVersion
clientProtocol
haPolicy
storageDurabilityMode
faultDomainScope
```

Without sets of confirmed/recovered event IDs, claiming "RPO=0" is usually just guessing from queue counts. Without a business commit timestamp, claiming "RTO=30 seconds" usually only reflects process restart speed.

## 10. RTO/RPO and Factors That Easily Mislead Measurement

### 10.1. Producer Retry: Missing or Duplicate?

A connection drop right during send can produce three cases:

1. Broker has not written the message; producer retry with the same `eventId` is required.
2. Broker wrote and confirmed it, producer knows it succeeded — no retry.
3. Broker wrote it, but the confirmation reply was lost; producer **does not know**, so retry may create a duplicate.

In case 3, **message store RPO can still be 0** even though the business event was sent twice. The consumer must implement idempotency by `eventId` to avoid duplicate side effects. Do not use "message count after recovery > number of API send calls" to conclude HA failed; reconcile confirmations and retries.

### 10.2. Consumer Redelivery Does Not Equal Data Loss

If a consumer updates the DB but has not yet sent the JMS ACK, broker failover may redeliver the message. Delivering the message again is the goal of at-least-once delivery; business data loss occurs when the handler **ACKs before committing the side effect** or when logic wrongly discards the message.

Set **two separate measurements**:

- **Store RPO:** whether confirmed persistent messages remain deliverable.
- **Business correctness:** whether side effects are lost or duplicated.

### 10.3. Queue Backlog After Failover

If the backup becomes active in 15 seconds, but consumers take 5 minutes to drain the backlog:

- **RTO for new processing capacity** may pass if new business commands succeed within the target.
- **Latency SLO for older messages** may still be severely violated.
- A separate target is needed for **backlog age/drain**; do not substitute the broker failover metric.

### 10.4. Expired and Purged Events

If messages have a short TTL, are moved to DLQ, or are purged by policy, RPO reconciliation must classify them accurately. **A message that expired per contract** cannot simply be counted as lost-on-crash; however, the business still needs to know why the message was not processed.

When testing RPO, it is best to use a dedicated queue and **TTL=0** for test messages, with no competing consumers outside the probe.

### 10.5. Planned Failover Differs from Unplanned Outage

A planned active switchover can wait for draining, quiesce producers, or synchronize state before shutdown. This is usually much cleaner than `kill -9`, sudden host loss, or a network split.

RTO/RPO reports must distinguish **planned switch**, **abrupt fail-stop**, and **partition**, rather than using the clean results of a graceful switchover to represent all failures.

## 11. Short Runbook When an Active Broker Fails

**Before an incident**, have ready:

- List of broker endpoints, active/backup roles, and store/replication locations.
- Health checks distinguishing process running from active/ready to send.
- Alert thresholds for queue age, backlog, store/disk, and client reconnection.
- Procedure to verify **no two active writers**.
- List of critical producers/consumers and owners of the business DB.
- Tools to query/reconcile confirmed `eventId` values without writing to broker internals.

**When an incident occurs:**

1. Record the start time of functionality loss `t_failure` and impact scope.
2. Identify whether it is a process fault, host fault, store outage, or partition; **do not promote blindly** if there is a split-brain risk.
3. Inspect store/quorum/locks and which node holds the active role.
4. Check producer/consumer reconnection and `send()/commit()` errors.
5. Send a valid probe and observe a successful **business commit**.
6. Record `t_recovered`, compute `RTO_observed`; continue monitoring the backlog.
7. Reconcile confirmed IDs against recovered/processed IDs to count losses, duplicates, and unknowns.
8. If confirmed events are missing, **do not try to mask it with uncontrolled replay**; isolate the data source, verify the version/store, and perform an audited recovery.
9. Write a postmortem: which component/shared dependency broke the objective, and whether fault-domain architecture needs fixing or only timeout tuning.

### 11.1. Checklist Before Declaring "HA Passed"

- [ ] RTO is measured from **loss of service** to **business success**, not just broker startup.
- [ ] RPO defines **committed/confirmed events** and reconciles event ID sets.
- [ ] Fault model explicitly documents: broker process, host, storage, network, zone, region.
- [ ] Fencing/quorum or shared-store locking prevents split-brain.
- [ ] **Storage/DB** HA is evaluated separately from broker HA.
- [ ] Client reconnect/failover URI, auth/TLS, and session recovery have been tested.
- [ ] Producer handles unknown commit outcomes with a stable business ID.
- [ ] Consumer tolerates redelivery via idempotency.
- [ ] Separate targets exist for backlog drain and message age.
- [ ] Multiple fault-injection runs have been executed right around send/commit boundaries.
- [ ] Rollback, restore, backup, and post-failover data verification procedures exist.
- [ ] Production targets are not based solely on a single planned failover test.

## 12. Practice Exercises

1. Broker A and B are on different VMs, but both use a single PostgreSQL primary with no standby. Which failure domain remains a single point of failure? Is a target of surviving an entire AZ loss valid?
2. From `14:00:00` to `14:01:20`, no transactions succeed. The backup became active at `14:00:40`. What is the observed business RTO, and why is it not 40 seconds?
3. Producer confirms commit for E1–E100; after recovery only E1–E98 are readable. Assuming no TTL/consumer/retention removed them, was RPO=0 achieved? What must you prove?
4. A `Session.commit()` call throws an exception during broker failover. Should that message immediately be counted as "confirmed but lost"? What status classification is appropriate?
5. Two Artemis replication nodes are on two hosts with only those two nodes as arbiters. If connectivity between them is lost while both remain alive, what risk must be controlled?
6. Client uses Classic Failover Transport; backup becomes active in 15 seconds, yet the API takes 4 minutes to complete a new command. Which layer is dominating RTO?
7. A system uses a persistent queue, but the consumer commits the database before JMS ACK. Failover causes an event to be redelivered. Is this an RPO violation or does it require a business idempotency mechanism?
8. You choose RTO ≤ 2 minutes and RPO=0 for payment commands under a single broker host failure. Describe three fault-injection cases, the timestamps to measure, and the ID sets to reconcile.
9. Classic's shared store is replicated **asynchronously** to a DB in another region. Can RPO=0 be promised for a full region loss? What conditions are required to make such a commitment?
10. Propose a separate SLA table for three streams: zero-loss payments, rebuildable search index updates, and sampleable telemetry.

## 13. References

- [ActiveMQ Classic — High Availability](https://activemq.apache.org/components/classic/documentation/high-availability): Classic HA options and storage conditions.
- [ActiveMQ Classic — JDBC Master Slave](https://activemq.apache.org/components/classic/documentation/jdbc-master-slave): shared JDBC store and database locking.
- [ActiveMQ Classic — Shared File System Master Slave](https://activemq.apache.org/components/classic/documentation/shared-file-system-master-slave): shared file store.
- [ActiveMQ Classic — Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): failover URI and Classic client reconnect behavior.
- [ActiveMQ Artemis — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): shared-store, replication, primary/backup, and HA mechanisms.
- [ActiveMQ Artemis — Client Reconnection and Session Reattachment](https://artemis.apache.org/components/artemis/documentation/latest/client-reconnection.html): Artemis client reconnection and reattachment concerns.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): persistent delivery, transactions, and acknowledgment semantics.

**Remember:** High availability must be designed around **business RTO**, **RPO of confirmed messages**, and **truly independent failure domains**. A broker pair is insufficient if both share a store/network/secret that can fail together; fast failover is insufficient if consumers have not yet committed business work; replication is insufficient to claim RPO=0 without verifying **when data is confirmed and the replica's state**. Set targets per fault model, run fault injection, measure timestamps, and reconcile business event IDs — only then declare the system HA-ready.
