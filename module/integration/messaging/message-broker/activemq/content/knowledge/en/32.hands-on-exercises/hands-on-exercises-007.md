# Drilling Abrupt Broker Termination and Verifying Recovery and Failover

> **Chapter:** Hands-on Exercises  
> **Scope:** Apache ActiveMQ Classic and Artemis; Java/JMS, persistent messages, transactions, broker restart recovery, and HA failover. This exercise uses a sandbox environment with dedicated data directories. Forced termination commands must only be executed on test brokers.

The goal of this drill is to prove that the system preserves committed messages when a broker stops abruptly, recovers state from its persistent store, and fails workload over to a standby node when an HA topology is configured correctly. Two scenarios must be distinguished:

- **Crash recovery:** the same broker/node restarts and reads back its own journal/store.
- **HA failover:** the active node becomes unavailable; a standby node is activated and clients fail over their connections to that node.

Restart recovery does not prove failover. Having two running broker processes does not prove HA either. Results must be verified using **event IDs, transaction outcomes, queue state, broker roles, client reconnects, and business effects**.

## 1. Learning Outcomes

After this drill, participants must have evidence supporting the following conclusions:

1. **Persistent** messages committed by a producer are recovered after the broker process is killed abruptly and restarted against the exact same data directory.
2. Messages inside an uncommitted JMS transaction are not treated as completed; after disconnection, the transaction is rolled back or its send outcome must be classified as indeterminate.
3. A consumer that received a message without committing/ACKing may receive it again after a crash; the consumer must handle redelivery safely.
4. In a properly configured and synchronized HA pair, the backup can take over when the live node dies; clients reconnect according to the provider's mechanism.
5. No durably confirmed messages are lost within the lab's failure model; never infer exactly-once from queue counts alone.
6. Duplicate deliveries and indeterminate commit outcomes are detected via eventId/inbox without repeating side effects.
7. After failover, the old node restarts in the proper role/topology, without creating two live owners simultaneously using the same store or serving the same workload outside design.

### 1.1. Distinguishing Checkpoints

| Checkpoint | Evidence | What Cannot Be Concluded Yet |
|---|---|---|
| Producer calls send | Application invoked the API | Broker received or durably stored it |
| Producer transaction commit returns successfully | JMS provider confirms the send transaction completed per contract | Consumer received it or business effect committed |
| Broker restart recovery completes | Broker opened the store/journal and is serving | Another broker can take over |
| Backup confirmed ready by HA protocol | Replica/standby caught up per broker state | All unconfirmed messages are protected |
| Client reconnect succeeds | Client obtained a new or provider-recovered session/connection | Pre-outage messages are free of duplicates |
| Consumer commits receive | Broker can finalize delivery per transaction | External DB/API side effects committed |
| Business outcome reconciled | Domain record reached terminal state for eventId | Every message in every queue is correct |

## 2. Crash Recovery vs. HA Failover

~~~mermaid
flowchart TD
    subgraph Recovery["Crash recovery: single node"]
      A["Broker A live"] --> K["Process killed"]
      K --> S["A restarts with same persistent store"]
      S --> R["Journal/store recovery"]
      R --> A2["A resumes serving"]
    end
    subgraph Failover["HA failover: two nodes"]
      L["Live A"] -->|Replication or shared store| B["Backup B"]
      L --> X["A dies abruptly"]
      X --> P["B promoted/activated"]
      P --> C["Client reconnect/failover"]
    end
~~~

**Crash recovery** answers: "Can Broker A recover its own data after its process dies?"  
**HA failover** answers: "When A stops serving, can B take over data/service and can clients continue?"

A **network of brokers** only forwards messages based on topology/demand; it is not automatically HA replication. Two brokers with two separate KahaDB stores and the same queue name do not form an active/standby pair. Never attempt failover by pointing two brokers at the same store directory unless the product's HA mechanism explicitly supports that model.

### 2.1. Failure Models Must Be Documented Explicitly

| Failure | Crash Recovery | HA Failover |
|---|---|---|
| JVM killed, disk intact | Restart same node/store | Backup can take over if HA is synchronized |
| Host lost, volume still accessible | Restart host/node | Shared-store backup can acquire lock and activate |
| Disk/store completely corrupted | Cannot recover from the same store | Replicated backup can help if its copy is consistent and current enough |
| Network partition between live and backup | Node may still be alive but unreachable | Requires quorum/lock/HA protocol to prevent split brain |
| Brief client disconnect | Reconnect/retry per client | Failover URI/topology can switch to backup |
| Consumer dies after DB commit, before JMS ACK | Broker redelivery | Failover can redeliver; inbox/idempotency still needed |

**Do not claim RPO = 0** merely because a backup started. You must know which messages the producer committed, what replication/lock state the backup had, and whether the protocol confirmed synchronization before returning.

## 3. Sandbox Environment Design

Create an isolated lab with two tracks:

- **Track A — single broker:** one Classic or Artemis broker with dedicated persistent storage; drill kill/restart to verify crash recovery.
- **Track B — HA pair:** one Classic shared-store master/slave pair or Artemis shared-store primary/backup pair; drill live-node failure and client failover. Artemis replication is an advanced variant once proper coordination/quorum or a lock manager is in place.

Do not use production data, credentials, or shared storage serving real workloads.

### 3.1. Component Diagram

~~~mermaid
flowchart LR
    P["Test producer"] --> CF["Failover-aware JMS client"]
    CF --> A["Live broker A<br/>persistent store"]
    A <-->|HA replication<br/>or shared-store lock| B["Backup broker B<br/>standby"]
    A --> Q["Durable queue<br/>LAB.RECOVERY"]
    B -. "Takes over when A fails" .-> Q
    Q --> C["Transacted consumer"]
    C --> DB["Test outcome ledger"]
~~~

The logical diagram above covers two different HA modes:

- **Artemis shared-store:** primary and backup share the data directories; backup acquires the lock and loads the store when primary disappears.
- **Artemis replication:** the live broker replicates journal/state to the backup over a replication channel; the backup activates only per the configured coordination/quorum/lock-manager mechanism.
- **Classic shared-store master/slave:** master and slave share a supported persistent store; only the node holding the valid lock becomes master. This is not two independent KahaDB copies.

### 3.2. Preparation and Isolation

- Java runtime and client library matching the broker version.
- Pre-provisioned test queue named **LAB.RECOVERY**.
- Persistent store located on a lab-dedicated volume/data directory.
- HA pair configured with distinct node IDs, connector/listener ports, and credentials.
- Client configured to reconnect via the proper provider HA transport.
- Log file or test database recording eventId, JMSMessageID, send/receive/commit timestamps, and broker endpoint.
- Synchronized clocks across hosts; record timestamps in UTC to correlate broker/client logs.
- Caps on message count/size and disk space; halt the producer if lab thresholds are exceeded.

**Do not use production queues for testing.** The test consumer ACKs messages on commit; browsing with a regular consumer alters queue state. Use management browse or read-only QueueBrowser when inspecting without consuming.

### 3.3. Reconcilable Test Event Set

Each message carries a unique ID, for example:

~~~text
recovery-run = run-2026-11-17-A
eventId = run-2026-11-17-A-000001
eventId = run-2026-11-17-A-000002
...
eventId = run-2026-11-17-A-001000
~~~

Do not just count 1,000 messages. After each scenario, compare **the set of eventIds committed at the producer** against the set committed by the consumer; classify missing, duplicate, pending, expired, and DLQ items. Reuse the exact same eventId when retrying the same logical operation.

## 4. Preparing Brokers and Persistent Queues

### 4.1. ActiveMQ Classic

For Classic, confirm persistence is enabled using KahaDB or a supported persistence adapter. Example fragment in activemq.xml:

~~~xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="recovery-classic"
        persistent="true">

    <persistenceAdapter>
        <kahaDB directory="data/kahadb"/>
    </persistenceAdapter>

    <transportConnectors>
        <transportConnector name="openwire"
                            uri="tcp://0.0.0.0:61616"/>
    </transportConnectors>
</broker>
~~~

This is an illustrative broker configuration fragment; retain other required plugins, policies, system usage settings, and connectors in your lab. Never let two independent broker processes open the same KahaDB directory. For shared-store master/slave, both nodes must be configured with Classic's lock/HA mechanism and access **one supported shared store**.

### 4.2. ActiveMQ Artemis

Artemis stores journal/paging data in each broker's configured directories. Ensure live and backup data directories match the HA policy, and the test queue has proper routing/queue definitions. An anycast queue can be declared in broker.xml:

~~~xml
<addresses>
    <address name="LAB.RECOVERY">
        <anycast>
            <queue name="LAB.RECOVERY"/>
        </anycast>
    </address>
</addresses>
~~~

This is an addresses fragment placed inside the core configuration element of broker.xml. Ensure messages are sent to the exact matching address and queue. **PERSISTENT delivery mode** on the producer and durable queue/address configuration are two distinct requirements: the queue must exist as configured, and messages must be sent persistently for the broker to store them per policy.

### 4.3. Do Not Confuse Persistent Messages with Other Message Types

| Type | Expectation After Broker Restart |
|---|---|
| Committed persistent message in a durable queue | Recovered per persistence store and broker guarantee |
| Non-persistent message | Cannot be relied upon to survive a crash |
| Message in an uncommitted send transaction | Not yet accepted as complete; transaction may roll back |
| Message already ACKed/committed by consumer | Should not reappear as pending |
| Message in a non-durable topic subscription | No guarantee of retention while subscriber is offline |
| Message in a durable subscription | Depends on durable subscription, persistence, and subscription state |

**Never use queue depth alone as proof**: a queue may be empty because messages were ACKed by consumers, expired, moved to DLQ, or routed elsewhere.

## 5. Java/JMS Applications to Produce and Verify Messages

The examples below use the Jakarta JMS API, fitting the Artemis Jakarta client and Jakarta-enabled Classic clients. If using a Classic client generation with javax.jms, update namespaces/imports and dependencies consistently; never mix javax.jms and jakarta.jms in the same application.

### 5.1. Transacted, Persistent Producer

~~~java
package com.example.recovery;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

public final class RecoveryProducer {
    private RecoveryProducer() {}

    public static void sendBatch(
            ConnectionFactory factory,
            String runId,
            int count) throws Exception {

        try (Connection connection = factory.createConnection()) {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);

            try {
                Queue queue = session.createQueue("LAB.RECOVERY");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    for (int i = 1; i <= count; i++) {
                        String eventId = "%s-%06d".formatted(runId, i);
                        TextMessage message = session.createTextMessage(
                            "{\"runId\":\"" + runId
                            + "\",\"sequence\":" + i + "}");

                        message.setStringProperty("eventId", eventId);
                        message.setStringProperty("runId", runId);

                        producer.send(message);
                        System.out.printf(
                            "SENT eventId=%s jmsMessageId=%s%n",
                            eventId, message.getJMSMessageID());
                    }

                    // Record batch as committed only after commit succeeds.
                    session.commit();
                    System.out.printf(
                        "PRODUCER_COMMIT runId=%s count=%d%n",
                        runId, count);
                } catch (Exception failure) {
                    session.rollback();
                    throw failure;
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        }
    }
}
~~~

**Note:** the program creates a single transaction for the whole batch. If sending 1,000 messages and then committing, the batch is the commit unit. For large batches, consider committing in smaller chunks and recording a manifest of committed eventIds; if a batch times out on commit, the outcome is indeterminate to the producer and requires reconciliation/retry with the same eventIds.

In the example, JMSMessageID is logged for troubleshooting; **eventId** is the logical key for comparing across retries/replays. Do not mint a new eventId when merely retrying an indeterminate batch.

### 5.2. Transacted Consumer Logging Redeliveries

~~~java
package com.example.recovery;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

public final class RecoveryConsumer {
    private RecoveryConsumer() {}

    public static void consumeOne(
            ConnectionFactory factory,
            boolean failBeforeCommit) throws Exception {

        try (Connection connection = factory.createConnection()) {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("LAB.RECOVERY");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();
                    Message message = consumer.receive(10_000L);

                    if (message == null) {
                        System.out.println("NO_MESSAGE");
                        session.rollback();
                        return;
                    }

                    String eventId = message.propertyExists("eventId")
                        ? message.getStringProperty("eventId")
                        : "MISSING_EVENT_ID";

                    int deliveryCount = readDeliveryCount(message);

                    System.out.printf(
                        "RECEIVED eventId=%s messageId=%s " +
                        "redelivered=%s deliveryCount=%d%n",
                        eventId,
                        message.getJMSMessageID(),
                        message.getJMSRedelivered(),
                        deliveryCount
                    );

                    if (failBeforeCommit) {
                        // Lab-only simulation of uncommitted processing.
                        session.rollback();
                        System.out.println("ROLLED_BACK_BEFORE_COMMIT");
                        return;
                    }

                    if (message instanceof TextMessage text) {
                        System.out.println("BODY=" + text.getText());
                    }

                    // No DB call in this lab; commit confirms receipt.
                    session.commit();
                    System.out.println("CONSUMER_COMMIT eventId=" + eventId);
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        }
    }

    private static int readDeliveryCount(Message message)
            throws JMSException {
        if (message.propertyExists("JMSXDeliveryCount")) {
            return message.getIntProperty("JMSXDeliveryCount");
        }
        return -1; // Provider does not expose JMSXDeliveryCount.
    }
}
~~~

This example uses explicit rollback in place of a consumer crash; when testing actual process death, kill the consumer process right after the RECEIVED log and before session.commit(). A deliveryCount of -1 indicates the provider did not expose JMSXDeliveryCount; use JMSRedelivered and broker logs to observe redelivery rather than inferring exact counts. When a connection drops abnormally, the broker resolves uncommitted transactions per provider semantics. Delivery counts/headers may differ between Classic and Artemis; compare using eventId and actual logs.

### 5.3. Connection Factory Must Be Configured Per Provider

The two providers differ in factory construction and HA clients. Configure ConnectionFactory via application profiles; do not pass a Classic failover URI to Artemis.

- **Classic:** OpenWire clients use ActiveMQConnectionFactory; shared-store HA can use a Failover Transport URI listing master/slave endpoints.
- **Artemis:** uses the Artemis JMS client's ActiveMQConnectionFactory; HA clients must enable HA support and obtain topology/backup connectors per broker configuration. Static failover URIs and HA discovery must match the version and network layout.

Subsequent sections use the variable name connectionFactory to keep JMS code neutral. The lab must verify that the factory connects to the intended broker, not merely that the constructor throws no exception.


## 6. Track A — Single Broker Killed and Restarted

This scenario verifies **single-node journal recovery**. No HA pair is needed; the persistent store must be preserved across the restart.

### 6.1. Send and Confirm a Batch Before the Crash

1. Start the sandbox broker and wait for listeners to open and store recovery to complete.
2. Confirm queue LAB.RECOVERY exists with queue depth 0.
3. Run RecoveryProducer to send 1,000 messages with a unique runId.
4. Wait for PRODUCER_COMMIT; save a manifest of the 1,000 committed eventIds.
5. Use management browse or queue metrics to verify 1,000 pending messages.
6. Do not start the consumer yet; if the consumer already receives/ACKs them, you lose evidence for testing backlog recovery.

| Field | Sample Value |
|---|---|
| Broker identity | recovery-a |
| Queue | LAB.RECOVERY |
| Producer committed events | 1,000 |
| Queue pending | 1,000 |
| Consumer committed | 0 |
| Persistent store free space | Record actual measurement |
| Last commit timestamp | UTC timestamp |

### 6.2. Abruptly Stop the Broker Process

Use only in the sandbox after verifying the exact PID/container:

~~~bash
# Linux: verify the exact PID of the lab broker before running
kill -KILL <broker-pid>
~~~

~~~powershell
# Windows PowerShell: verify the exact PID of the lab broker process
Stop-Process -Id <broker-pid> -Force
~~~

~~~bash
# Docker: apply only when the lab broker runs in a dedicated container
docker kill --signal=KILL <broker-container>
~~~

Never run these commands in production. Do not delete journals, lock files, paging directories, or data directories after a crash. Never start a second broker process against the same store while the old process might still be shutting down.

Record the process death timestamp, client disconnect, final broker logs, and volume state. **SIGKILL prevents the broker from running shutdown hooks**; this is intentional in the test to force recovery from the persistent store.

### 6.3. Restart the Same Node and Same Store

1. Start the exact same broker instance with the same broker configuration.
2. Verify the process opens the exact persistent data directory used prior to the crash.
3. Watch logs for recovery/journal replay and any store lock, corrupt record, or I/O errors.
4. Wait for transport connectors to open and the broker to report serving status.
5. Inspect queue LAB.RECOVERY via management metrics/browse.
6. Reconcile pending message count against the producer manifest.

**PASS:** all eventIds committed before the crash can still be browsed/consumed; zero journal recovery errors; broker used the right data directory.

**FAIL:** queue is unexpectedly empty, broker initialized a fresh data directory, journal fails to open, or eventIds are missing. Before attempting fixes, stop the broker and preserve a copy of the store/logs for investigation.

### 6.4. Consumer Receives a Message, Then Broker Dies Before Commit

This scenario tests an open receive transaction:

1. Send a dedicated test message with eventId crash-inflight-001.
2. Run RecoveryConsumer and pause/breakpoint **after the RECEIVED log and before session.commit()**.
3. Confirm the message is dispatched/in-flight; no CONSUMER_COMMIT log yet.
4. Kill the broker process with SIGKILL while the consumer still holds the open session transaction.
5. Restart the broker against the same persistent store.
6. Restart the consumer and receive the message with the same eventId.
7. Commit the receive and verify only one terminal outcome exists in the ledger.

To make the pause reproducible, set a breakpoint right before commit in an IDE or add a test-build-only latch/sleep. Never add unbounded sleeps to production listeners.

The message should be redelivered because the receive transaction did not commit. Headers JMSRedelivered/JMSXDeliveryCount help observe this, though they are not the sole proof; eventId and transaction logs are the authoritative reconciliation keys.

### 6.5. Producer Sends Without Committing When Broker Crashes

1. Use a fresh transacted session.
2. Send a small batch with eventIds belonging to a dedicated run.
3. Pause the producer after send and before session.commit().
4. Kill the broker while the transaction is still open; stop the lab producer process so it does not reconnect and resume the old session.
5. Restart the broker and create a new producer session.
6. Verify that eventIds from the uncommitted batch are not counted as accepted/committed.
7. If the producer cannot tell whether a pre-crash commit completed, classify the outcome as **UNKNOWN** and reconcile by eventId before retrying.

Never place an uncommitted batch into the committed manifest. Even a timeout during the commit call itself does not let the producer conclude the transaction definitely failed; retrying with the same eventIds and consumer idempotency protects the indeterminate window.


## 7. Track B1 — ActiveMQ Classic Shared-File-System Master/Slave

Classic supports **Shared File System Master Slave**: multiple broker processes share one persistent store on a shared filesystem; whichever process acquires the exclusive lock becomes master and opens its transport connectors. Slaves wait for the lock. When master dies and the lock is released, a slave acquires the lock and becomes master.

This is **shared storage**, not replication between two independent local KahaDB directories. The storage system must properly support exclusive file locks; never pick an arbitrary NFS mount and assume safe lock semantics.

### 7.1. Two Nodes Sharing One KahaDB Store

Example persistence fragment in both nodes' configurations:

~~~xml
<persistenceAdapter>
    <kahaDB directory="/shared/activemq/recovery-ha/kahadb"/>
</persistenceAdapter>
~~~

- Node A and Node B both point to **the same shared path** on lock-capable storage.
- Each node has transport connectors matching client-reachable hostnames/ports, e.g., A:61616 and B:61617.
- Broker/persistence configurations must be compatible; only the master holds the lock and serves clients.
- If using schedulers, auditing, or data directories outside KahaDB, configure the required data paths per Classic HA guidelines.
- Never allow two processes to write to the store simultaneously; never copy a live KahaDB directory to spin up a standby.

With shared filesystems, test lock behavior when clients/servers/storage drop abruptly. Some filesystems or NFS versions hold stale locks for a long time or lack required semantics; failover will not work if the slave cannot acquire the lock. Test on the exact volume type intended for production.

### 7.2. Classic Client Failover URI

Use ActiveMQ Classic Failover Transport so the client tries master first, then slave:

~~~text
failover:(tcp://classic-a:61616,tcp://classic-b:61617)?randomize=false&initialReconnectDelay=1000&maxReconnectAttempts=-1
~~~

- **randomize=false:** preserves URI order, trying primary first.
- **initialReconnectDelay=1000:** starts reconnecting after 1 second; tune for SLO and startup time.
- **maxReconnectAttempts=-1:** keeps reconnecting indefinitely after an initial connection succeeds; pair with application-level timeouts/alerts so requests do not hang forever.

Do not use Failover Transport as a substitute for an HA store. The URI only helps the client locate the active broker; the shared lock/master-slave election decides which node is permitted to open service.

### 7.3. Classic Failover Drill

1. Start Node A and Node B against the same shared store; wait until A holds the lock and B is slave/waiting.
2. Connect producer/consumer via the failover URI rather than hardcoding a single node.
3. Send a persistent, transacted batch; wait for producer commit to return.
4. Verify A is master, queue pending count matches, and B is standby.
5. Kill process A.
6. Observe B acquire the exclusive lock, load the store, and open its transport connector.
7. Observe client failover reconnecting to B; measure elapsed time from A's death to the first successful send/receive.
8. Reconcile committed eventIds, pending messages, redeliveries, and business outcomes.
9. Restart A; confirm A rejoins as slave and does not claim write access while B holds the lock.
10. Perform failback via supported procedures; never arbitrarily kill the active node to force a role swap.

**PASS:** only one master is active at any time; B serves after A dies; clients reconnect; committed persistent messages are preserved with no duplicate business effects.

### 7.4. Limitations to Record in the Drill Report

- The shared filesystem is a critical HA dependency; unreliable locks mean unsafe failover.
- A network of brokers/store-and-forward does not replace master/slave.
- Shared store protects against broker process/host failures while the volume remains intact; it does not protect against volume deletion or corruption.
- Without failover transport on the client, a broker may recover while the application fails to reconnect.
- Client sends in-flight during failover can have indeterminate outcomes; retries require stable eventIds and idempotency.


## 8. Track B2 — ActiveMQ Artemis Shared-Store HA Pair

Artemis supports HA via **shared store** or **replication**. This lab selects shared store to drill primary/backup clearly: both nodes share all data directories; the backup acquires the journal lock after primary failure, loads the store, and accepts connections.

Shared store encompasses **journal, paging, large messages, and bindings journal**—not just the journal directory. Both brokers must point to the same shared locations. Storage must provide proper locking and I/O semantics; never allow two active brokers to write to the same data directories.

### 8.1. HA Policy on Primary and Backup

Primary broker.xml fragment:

~~~xml
<ha-policy>
    <shared-store>
        <primary/>
    </shared-store>
</ha-policy>
~~~

Backup broker.xml fragment:

~~~xml
<ha-policy>
    <shared-store>
        <backup>
            <allow-failback>true</allow-failback>
        </backup>
    </shared-store>
</ha-policy>
~~~

Nodes need proper cluster configuration and connectors/acceptors to discover topology. Illustrative example with two connectors and a cluster connection:

~~~xml
<connectors>
    <connector name="node-0">tcp://artemis-a:61616</connector>
    <connector name="node-1">tcp://artemis-b:61617</connector>
</connectors>

<cluster-connections>
    <cluster-connection name="ha-cluster">
        <connector-ref>node-0</connector-ref>
        <static-connectors>
            <connector-ref>node-1</connector-ref>
        </static-connectors>
    </cluster-connection>
</cluster-connections>
~~~

On the backup, connector-ref must represent the backup's own endpoint, and static-connectors must point to its peer. Acceptors, connector names, cluster connections, credentials, and shared directories must match the real topology. These are fragments, not a complete standalone broker.xml.

### 8.2. Artemis Client URL with HA Topology

An Artemis Core client can receive primary/backup topology from the cluster. Illustrative URL with two named connectors:

~~~text
(tcp://artemis-a:61616?name=node-0,tcp://artemis-b:61617?name=node-1)?ha=true&reconnectAttempts=-1
~~~

Names in the URL must match the connector names announced by the brokers via cluster connections. For JMS clients, configure the Artemis JMS ConnectionFactory with this HA URL per the client version in use. Do not substitute a Classic Failover Transport URI.

### 8.3. Artemis Failover Drill

1. Start primary and backup with the same shared storage and valid HA policies.
2. Confirm primary is active, and backup is passive and not accepting application traffic.
3. Wait for backup to finish startup/cluster discovery; verify standby state.
4. Connect producer/consumer using the Artemis HA URL.
5. Send and commit a persistent batch; record eventIds/producer transaction.
6. Kill the primary process while messages remain pending in the queue.
7. Wait for backup to acquire the lock, load the shared store, and transition to active.
8. Observe JMS client reconnect, session/consumer recovery, and handling of in-flight transactions per Artemis semantics.
9. Reconcile pending, redelivery, DLQ, eventIds, and business outcomes.
10. Restart the old primary; verify it does not open the same store while backup is active.
11. Test failback per the allow-failback policy; record the second role transition and interruption duration.

**PASS:** backup activates only after primary loses lock/is confirmed failed; clients reconnect; persisted committed messages are recovered; never are two nodes active on the shared store simultaneously.

### 8.4. Artemis Replication Differs from Shared Store

With **replication**, primary and backup use **separate data directories** and synchronize over the network. The backup must finish initial synchronization before becoming eligible to replace the primary. Basic replication configuration specifies primary/backup and group-name, but **do not assume the backup promotes automatically solely upon connection loss**.

In current Artemis releases, replication failover requires an appropriate coordination mechanism such as **quorum voting or a pluggable lock manager** to govern active ownership and prevent split brain. If using quorum voting, configure check-for-active-server/failback properly; if using a lock manager, configure the coordination service per version documentation. Drilling replication is an advanced exercise on its own: test primary loss, network partitions, quorum/lock-manager outages, failback, and latest journal state.

Never mix shared-store fragments with replication fragments. Never point two replication brokers at the same journal directory. If a lab has only two nodes without designed coordination/quorum, practice shared-store HA first rather than enabling naive replication and claiming safe failover.


## 9. Client Failover and Open Transactions

A backup broker may become active while clients still fail if the factory lacks topology awareness, DNS/ports are wrong, reconnect budgets are too short, or the application fails to handle transaction rollbacks after failover.

### 9.1. Classic Failover Transport

Classic clients use Failover Transport to try endpoints from a list. Section 7.2 prioritizes Node A before Node B. The client reconnects automatically when transport breaks, yet that does not mean every in-flight operation succeeded.

When failover happens during send/commit:

- The producer may receive an exception or timeout even if the broker committed before the connection dropped.
- The consumer may receive uncommitted/un-ACKed messages again.
- The session transaction may require rollback and retry by the application.
- If the application retries using a new eventId, a single business action can produce two distinct logical messages.

With Classic, enable client options such as message tracking only after understanding version-specific semantics, memory footprint, and limits. The lab must have **application-level eventId/idempotency** to handle indeterminate outcomes; never treat reconnect as proof that a prior operation succeeded or failed.

### 9.2. Artemis HA Client

Artemis Core/JMS clients receive primary/backup topology and reconnect to the backup on failover. The broker recreates necessary session/consumer state, but does not reconstruct server state for every in-flight operation. Unpersisted message sends/acks may be absent on the backup.

With transacted sessions, if failover occurs after a session has sent/acked messages in the current transaction, the client may mark it rollback-only; a subsequent commit call can throw TransactionRolledBackException. Applications must handle rollback/retry per the API and version in use.

**Specifically:** if failover occurs during the commit call itself, the client may not know whether the commit was processed before the node died. This is an UNKNOWN outcome. Use stable eventIds, transaction retries, and application-level duplicate detection/inbox to protect side effects.

### 9.3. Recording Connection Failures

Attach a JMS ExceptionListener to log disconnects/failovers. This is for observation, not a replacement for retry logic:

~~~java
import jakarta.jms.Connection;
import jakarta.jms.JMSException;

connection.setExceptionListener((JMSException error) -> {
    System.err.printf(
        "JMS_CONNECTION_EXCEPTION errorCode=%s message=%s%n",
        error.getErrorCode(),
        error.getMessage()
    );
});
~~~

Register the listener right after creating the connection and before starting workload. For provider-specific failover, inspect error codes/exception details to distinguish successful reconnect from permanent disconnection. Never log credentials or sensitive payloads.

### 9.4. Safe Transaction Retries

When commit returns an error during a failover window:

1. Mark the transaction attempt as UNKNOWN/ROLLBACK_REQUIRED per exception semantics.
2. Never mint a new eventId for the same logical operation.
3. Create a new session/transaction per provider guidance if the old session is unusable.
4. Retry the same batch/event IDs with producer idempotency or appropriate broker duplicate detection.
5. Consumers use inbox/unique constraints to avoid repeating business effects.
6. Reconcile producer accepted IDs, broker state, and consumer terminal outcomes.

Do not blindly retry every exception forever. Classify transient, auth/config, and permanent errors; apply backoff and time bounds per SLO.

## 10. Measuring RTO, RPO, and Message Outcomes

A drill is only valuable with a timeline and a set of IDs to reconcile. Do not simply write "the broker came back up in a few seconds."

### 10.1. Timestamps to Record

| Milestone | Timestamp | Source |
|---|---|---|
| Last producer commit before failure | T0 | Producer log/manifest |
| Broker process dies | T1 | Process supervisor/container runtime |
| Client detects disconnect | T2 | JMS ExceptionListener/client log |
| Backup becomes active | T3 | Broker HA log/management |
| Client reconnect succeeds | T4 | Client log |
| First send/receive after failover | T5 | Producer/consumer log |
| Queue backlog returns to baseline | T6 | Broker metrics |
| Business outcomes reconciled | T7 | Database/domain ledger |

Measurements:

~~~text
Failure detection time = T3 - T1
Client reconnect time   = T4 - T2
Service interruption    = T5 - T1
Backlog drain time      = T6 - T5
Business recovery time  = T7 - T1
~~~

These are measurements for a single lab run, not broker guarantees. Run multiple times under load on the same topology to build p50/p95/p99 distributions.

### 10.2. Defining RPO in the Lab

From the manifest of eventIds whose producer commit succeeded before T1:

~~~text
committed_before_failure = set of eventIds committed by producer before crash
recovered_after_failover = set of eventIds browsable/consumable after recovery
missing = committed_before_failure - recovered_after_failover
~~~

**RPO message loss count = count of missing eventIds** from the confirmed-committed set, after excluding expiry, DLQ, alternate routing, and previously ACKed messages.

If any commit responses were indeterminate, separate them into an UNKNOWN bucket; do not include them in confirmed committed. With HA replication, outcomes also depend on replication/coordination policy and backup sync timing. With shared store, volume and lock correctness are foundational.

### 10.3. Counting Duplicates and Business Effects

~~~text
delivery_attempts(eventId) = number of times consumer received eventId
business_commits(eventId)  = number of times domain effect was committed
~~~

Expectations for an idempotent command:

- delivery_attempts may be greater than 1 after rollback/failover.
- business_commits must equal 1 for every successfully processed eventId.
- Unprocessed eventIds may remain pending, or sit in DLQ/expired per policy.
- Do not rely solely on JMSMessageID to track producer retries, as each send attempt can generate a different message ID.

If a test has only JMS consumer commits without a database ledger, explicitly note that results verify only broker receive transactions, not external side effects.

## 11. Drill Matrix and PASS/FAIL Criteria

Run each scenario at least three times in the sandbox; between runs use distinct runIds/eventIds and reset queues via a controlled procedure.

| Scenario | Fault Injected | Expected Result | FAIL Condition |
|---|---|---|---|
| Graceful restart | Normal broker stop and start | Store reopens, queue state consistent | Persistent committed IDs lost |
| SIGKILL single broker | Kill process, restart same store | Journal recovery, committed messages intact | New store created or committed IDs missing |
| Crash while consumer in-flight | Kill broker after receive, before JMS commit | Message redelivered | Message disappears despite no commit/ACK |
| Crash with open producer transaction | Kill broker before commit | Uncommitted transaction not counted as accepted | Producer marks uncommitted batch as committed |
| Classic shared-store failover | Kill master A | Slave B acquires lock, client reconnects | Two active masters or B fails to acquire lock |
| Artemis shared-store failover | Kill primary A | Backup B activates, client reconnects | Backup fails to activate or store fails to load |
| Client reconnect timeout | Brief network drop | Client retries within configured budget | Client gives up before backup is ready |
| Failback | Restart old node | Old node rejoins in proper role, no split brain | Old node writes same store while new node is active |
| Redelivery/duplicate | Crash mid-transaction | Duplicates recognized by eventId | Business side effect executes twice |
| Storage pressure | Controlled sandbox disk reduction | Broker reports pressure without corrupting store | Manual store/lock deletion or corruption |

### 11.1. Recovery PASS Criteria

- Broker restarts from the right data directory and completes journal/store recovery.
- Queues/addresses and required message metadata remain intact.
- Committed event IDs are found or accounted for cleanly (ACKed, DLQ, expired).
- No corruption and no two processes writing the same store.
- Broker opens listeners and management endpoints in the proper role.

### 11.2. Failover PASS Criteria

- Backup transitions from passive/standby to active per HA policy.
- Only one node is authorized to serve and own the store per design.
- Clients reconnect automatically or via application contract.
- Producers/consumers resume within the measured interruption window.
- No durably confirmed messages lost under the tested failure model.
- Duplicate deliveries cause zero duplicate business effects.

### 11.3. FAIL Even When Broker Reports Started

The lab still FAILS if the broker starts successfully yet:

- Opened a wrong, empty data directory.
- The test queue exists, but pre-crash committed eventIds are gone.
- Clients only connect to the old node and fail to fail over to backup.
- Backup is active, but producers/consumers cannot reconnect.
- In-flight transactions are mishandled or business side effects duplicate.
- Old primary restarts and creates two active nodes on the same shared store.
- DLQ/expiry counts rise without explanation.


## 12. Creating the Right ConnectionFactory per Provider

The producer/consumer code in section 5 accepts a JMS ConnectionFactory parameter. Applications must build the factory according to the provider and client API namespace in use.

### 12.1. ActiveMQ Classic

~~~java
import jakarta.jms.ConnectionFactory;
import org.apache.activemq.ActiveMQConnectionFactory;

String brokerUrl =
    "failover:(tcp://classic-a:61616,tcp://classic-b:61617)"
    + "?randomize=false&initialReconnectDelay=1000"
    + "&maxReconnectAttempts=-1";

ConnectionFactory connectionFactory =
    new ActiveMQConnectionFactory(brokerUrl);
~~~

The jakarta.jms import applies only to Classic client releases supporting Jakarta. If using a javax.jms Classic client, change the ConnectionFactory import to javax.jms and use the matching dependency. The failover URI must point to nodes of the same logical HA broker; never list two independent brokers with separate KahaDB stores expecting shared message state.

### 12.2. ActiveMQ Artemis

~~~java
import jakarta.jms.ConnectionFactory;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

String brokerUrl =
    "(tcp://artemis-a:61616?name=node-0,"
    + "tcp://artemis-b:61617?name=node-1)"
    + "?ha=true&reconnectAttempts=-1";

ConnectionFactory connectionFactory =
    new ActiveMQConnectionFactory(brokerUrl);
~~~

Connector names in the URL must match the connector topology announced by the brokers. The JMS client artifact must match the application's Jakarta/Java namespace version. If using a different Artemis client version, verify constructors, failover options, and connector topology against that release's documentation.

Artemis currently ships separate clients for JMS 2.0 (javax.jms namespace) and Jakarta Messaging 3.x (jakarta.jms namespace), namely artifacts artemis-jms-client and artemis-jakarta-client. Pick one artifact/API family; never pull both namespaces into the same module just to test a URL.

**Do not use the same URL for Classic and Artemis.** Classic uses the Failover Transport scheme; Artemis uses HA topology/client connector configuration. Both providers have distinct transaction/failover exception semantics.

## 13. Runbook When a Drill Fails

### 13.1. Broker Restarts With an Empty Queue

1. Stop the broker; confirm no other process holds the store open.
2. Compare data directory paths in the configuration before and after the crash.
3. Check filesystem permissions, volume mounts, journal files, and startup logs.
4. Check whether messages were consumer-ACKed, expired, DLQ-routed, or purged before the crash.
5. Compare the eventId manifest with producer commit logs; isolate UNKNOWN batches.
6. Never initialize a new store or delete journals to force startup before preserving existing data.
7. If store corruption occurred, keep a read-only copy and follow the appropriate restore/incident procedure.

### 13.2. Backup Fails to Activate

- Verify HA policy and broker role; a live process does not mean the backup is ready.
- For Classic shared filesystem, check exclusive locks, stale locks, filesystem semantics, and shared volume permissions.
- For Artemis shared store, verify the primary released the lock, the backup points to all shared directories, and the cluster connection discovered the peer.
- For Artemis replication, verify the backup completed initial-sync and coordination/quorum/lock manager are configured; a replication backup does not self-promote merely because it loses sight of the primary.
- Check network partitions, firewalls, DNS, connector names, cluster credentials, and ports.
- Never start another node against a store currently held by an active broker.

### 13.3. Backup Is Active, but Clients Do Not Reconnect

1. Check whether client URIs/factories contain the right backup endpoints/topology.
2. Check DNS/ports/TLS truststores and announced broker connectors.
3. Check reconnectAttempts/startup retry budgets and application timeouts.
4. Inspect JMS ExceptionListener, transport logs, and exception codes.
5. Confirm client namespace/dependencies match the broker.
6. Run a fresh producer/consumer test through the same factory after reconnecting.

### 13.4. Messages Redelivered or Duplicated After Failover

- Group delivery attempts using eventId.
- Determine whether any producer commit response was UNKNOWN.
- Determine whether the consumer committed its DB before JMS ACK.
- Check inbox/unique constraints and downstream idempotency keys.
- Never purge messages or reset delivery counters to clear a dashboard.
- Replay the same eventId if it is still the same business action; mint a new eventId only for a new command/event.

### 13.5. Failback Assumes the Wrong Role

Wait for the active backup to stabilize and confirm client traffic has recovered before starting the old node. Read role/lock/synchronization logs. With Artemis replication, the old primary must resynchronize its journal and fail back per policy; do not let it activate independently on stale data. With Classic shared store, the old node may rejoin only after the lock is released properly. Never force failback by killing the currently serving node.

## 14. Extended Drills

### Lab C — Failover During Continuous Producer Sending

1. Run a producer sending small batches continuously, each with a stable eventId.
2. Record batches committed before failover and batches with UNKNOWN outcomes.
3. Kill the live broker while the producer is running.
4. Observe client exceptions/reconnects and time until the first successful send.
5. Reconcile missing/duplicate eventIds; retry UNKNOWN events with the exact same IDs.
6. Verify the consumer inbox or ledger records only one business effect per eventId.

**PASS:** distinguishes throughput interruption, commit uncertainty, and actual message loss.

### Lab D — Failover While Consumer Holds an In-Flight Message

1. Start a transacted consumer with low concurrency for clear observation.
2. Pause at a breakpoint after receive and before commit.
3. Kill the live broker.
4. Wait for backup activation and client reconnect.
5. Verify the message is redelivered or the transaction rolls back per provider semantics.
6. Commit the redelivered message and reconcile eventId/business effect.

**PASS:** zero loss of un-ACKed messages and zero duplicate side effects.

### Lab E — Network Partition Between Live and Backup

Run only in a sandbox where network connectivity can be cleanly restored:

1. Start from a healthy HA pair with backup ready.
2. Block replication/cluster/lock traffic in a controlled manner.
3. Observe roles, health, and broker logs on both nodes.
4. Send no further business traffic if the topology has not proven fencing/quorum.
5. Restore network connectivity and confirm only one node is active.
6. Reconcile eventIds before resuming the producer.

**PASS:** explains split-brain risk and the role of shared locks/quorum/lock managers. Never intentionally partition production filesystems.

### Lab F — Failback and Restoring the Old Node

1. After backup takes over and clients are operating, keep test workload low.
2. Start the old node with matching configuration and proper store/topology.
3. Observe the old node joining as passive/backup or starting synchronization.
4. Wait for the failback policy to switch roles if configured.
5. Record failback duration and client reconnect count.
6. Verify a single active node, consistent queue state, and consistent eventId ledger.

**PASS:** restores the full HA topology, not merely bringing one broker process back up.

## 15. Pre-Completion Drill Checklist

- [ ] Executed kill/restart/failover only in sandbox after verifying exact PIDs/containers.
- [ ] Documented broker product/version, HA policy, client version, and persistence adapter.
- [ ] Provisioned test queue; producer sent persistent messages and committed before crash.
- [ ] eventId manifest distinguishes committed, unknown, pending, consumed, expired, and DLQ.
- [ ] Single-node restart reused the exact persistent store.
- [ ] Consumer in-flight test paused before commit and verified redelivery.
- [ ] Classic shared-store master/slave uses a supported shared filesystem with exclusive locks.
- [ ] Artemis shared-store primary/backup share journal, paging, large messages, and bindings directories.
- [ ] Artemis replication uses coordination/quorum/lock manager; does not assume blind backup self-promotion.
- [ ] Client factory uses the right provider failover URI/topology, credentials, and TLS.
- [ ] Measured T1–T7, RTO, missing committed IDs, duplicate deliveries, and business outcomes.
- [ ] Tested UNKNOWN producer commits, consumer transaction rollbacks, and downstream idempotency.
- [ ] Exactly one node active/owning the store at all times.
- [ ] Old node restarts/fails back per HA policy without seizing write ownership outside design.
- [ ] Prepared runbooks for store recovery, backup activation, client reconnect, duplicates, and failback.
- [ ] Preserved DLQ/journals/locks and counters until all evidence was captured.

**Conclusion:** An abrupt broker termination drill must test two independent capabilities: **crash recovery** restoring a single node's store, and **HA failover** transferring service to a properly prepared backup. ActiveMQ Classic shared-file-system master/slave relies on shared filesystem locks; Artemis shared-store uses primary/backup on shared data directories, while replication requires synchronization and an activation coordination mechanism. Persistent sends must be committed, clients must reconnect using the right topology, in-flight transactions may roll back or yield UNKNOWN outcomes, and consumers must be idempotent by eventId. Mark a drill PASS only when backed by a manifest, timeline, queue/broker evidence, and reconciled business outcomes.

## Technical References

- [ActiveMQ Classic — Shared File System Master Slave](https://activemq.apache.org/components/classic/documentation/shared-file-system-master-slave)
- [ActiveMQ Classic — Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference)
- [ActiveMQ Artemis — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html)
