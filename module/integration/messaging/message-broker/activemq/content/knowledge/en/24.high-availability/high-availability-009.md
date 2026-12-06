# Failback, Controlled Restart, and Fault Drills

> **Chapter:** High Availability  
> **Scope:** Operational procedures for **failover**, **failback**, rolling/controlled restarts, and fault drills for **Apache ActiveMQ Classic** and **ActiveMQ Artemis** using queues/topics, JMS, persistent messages, transactions, and redelivery. Focuses on deciding **when role handback is safe**, observing data/client state, PASS/FAIL criteria, and rollback plans. Sample configs target **lab/staging environments** and must be checked against your actual broker version schema and topology before production use.

## 1. Failover Does Not Mean Failback

Suppose an ActiveMQ group has two nodes: `broker-a` serving producers/consumers and `broker-b` on standby. When `broker-a` fails, the system wants `broker-b` to become active to keep processing running. After repairing `broker-a`, **you should not necessarily shift traffic straight back to it immediately**.

| Term | Event | Operational Question to Answer |
|---|---|---|
| **Failover** | Active node becomes unavailable, standby node takes over | Is there exactly **one active**, and are durable messages/transactions still safe? |
| **Failback** | Return active role to original or designated node | Is the old node healthy, data synced, and the handover controlled? |
| **Controlled restart** | Planned stop/start for maintenance, upgrades, or recovery | Is redundancy sufficient, are transactions in-flight, and can we roll back? |
| **Fault drill** | Deliberately simulating failures in lab/staging to measure recovery | Do logs, metrics, and real PASS/FAIL criteria back it up, beyond "services look green"? |
| **Client reconnect** | JMS client reconnects after transport/broker error | How are sessions, transactions, and in-flight messages handled? |

**Client failover** is the JMS client's ability to reconnect. **Broker failover** is another node taking ownership of the served dataset. A `failover:(...)` URI does not build HA, replication, or split-brain protection on the broker side.

```mermaid
flowchart LR
    C["JMS producers / consumers"] -->|"Before failure"| A["Broker A<br/>ACTIVE"]
    B["Broker B<br/>STANDBY"] -.->|"Detects loss of A"| T{"Select valid owner"}
    A -.->|"Stops / fails"| T
    T -->|"Failover"| BA["Broker B<br/>ACTIVE"]
    BA -->|"A returns"| D{"Eligible for<br/>failback?"}
    D -->|"Not yet"| S["A stays STANDBY"]
    D -->|"Prepared"| F["Controlled handover"]
    F --> AA["Broker A<br/>ACTIVE"]
```

**Core takeaway:** a successful role transition must prove **exclusive data ownership**, **state recoverability**, **client reconnection**, and **business tolerance for redelivery/unknown commits**. Pinging a TCP port or checking that a JVM is running **does not prove** those.

### 1.1 RTO, RPO, and Business Impact Are Not the Same Metric

- **RTO (Recovery Time Objective):** maximum acceptable time for messaging service to return to a **servable state**, measured from failure onset per agreed measurement definitions.
- **RPO (Recovery Point Objective):** permitted data loss measured by time window or accepted/committed messages. Clearly define where "message succeeded" occurs: producer `send` return, JMS `Session.commit` return, or source/outbox DB commit.
- **Duplicate/redelivery:** re-processing counts can climb even when RPO=0 in terms of zero lost committed messages. Never infer "exactly-once business execution" from "all messages present".
- **Transaction ambiguity:** a request/commit whose reply is lost may or may not have succeeded; applications need a stable `eventId`, inbox/idempotency, and reconciliation.

Sample lab SLO: "Within 45 seconds of stopping the active, at least one producer can send a new persistent message and a consumer can commit a message; never two brokers concurrently writing to the same store; zero loss of `JMS commit`-confirmed messages within the defined storage/HA assumptions." The 45-second figure is **strictly a test target**, not an ActiveMQ guarantee.

## 2. Safety Prerequisites Before Switching Node Roles

### 2.1 Four Mandatory Invariants

| Invariant | How to Verify | If Violated |
|---|---|---|
| **One owner holds write authority at a time** | Lock/quorum/primary status, broker logs, client endpoints, storage fencing | Halt changes; **split-brain** and store corruption risk |
| **Standby possesses usable state** | Consistent shared-store mount or confirmed replication sync state | Do not force promotion or failback |
| **Uncommitted work handled per JMS semantics** | In-flight, prepared XA, transaction/reconnect logs, redelivery, DB dedupe | Risk of lost effects, duplicates, or in-doubt state |
| **End-to-end traffic genuinely recovers** | Persistent send+commit, consume+commit, queue depth, DLQ, idempotent business logic | Service appears "UP" yet does not serve |

**Split-brain** is when two brokers both believe they are active for the same logical resource in a single-owner topology. Preventing it always takes precedence over shaving a few seconds off RTO. Whenever uncertain whether the old node is isolated from store/clients, **never force the standby active by deleting locks, editing metadata, or disabling quorum**.

### 2.2 GO/NO-GO Criteria for Controlled Failback

Before switching active from B back to A, the coordinator must verify:

1. **A is genuinely healthy:** host, JVM, network, storage, certificates, and broker config fixed; not merely an open TCP port.
2. **B is the sole active:** HA logs/state show no third node accepting writes.
3. **Data is ready:** for shared store, locking/fencing works; for replication, backup/replica has valid sync state.
4. **No conflicting admin work:** snapshots/restores, store schema upgrades, storage mount changes, or pending XA recovery are finished.
5. **Clients have a reconnect path:** accurate broker endpoints, security/TLS, name resolution, and reconnect policy; new broker is not blocked by ACLs.
6. **Business handles retries:** idempotent consumers, producer retries preserve `eventId`, DLQ/monitoring and reconciliation owners ready.
7. **Change window, rollback path, and decision owner exist:** if smoke tests fail, you know which node stays active and when to abort.

`NO-GO` if replication has not caught up, shared filesystem write access is uncontrolled, the TM holds unresolved prepared XA transactions incompatible with the procedure, or dual-owner signs appear. **Failback can wait**; availability does not require rushing ownership back to the original node.

## 3. Classic and Artemis Behave Differently During Failback

### 3.1 ActiveMQ Classic: Shared File System Master/Slave

A common Classic topology places **KahaDB on a shared filesystem with appropriate locking**. Two broker processes point to the **same persistent store**; only the broker holding a valid lock operates as master/active for that store.

```text
            Shared persistent storage
            /srv/activemq-ha/kahadb
                      |
            +---------+---------+
            |                   |
    broker-a (ACTIVE)   broker-b (STANDBY)
    holds store lock    waits for lock
```

**It must be a real shared store**, not two local directories with identical path strings. The shared filesystem must support durable locking with proper semantics—never use an NFS/config lacking lock guarantees or copy files manually between brokers calling it shared-store HA.

A **KahaDB configuration fragment on both nodes** (e.g., Classic 5.x) in `activemq.xml`:

```xml
<!-- Snippet: placed inside existing XBean <broker>, only one persistenceAdapter.
     Directory must be a real shared mount supporting exclusive locks. -->
<persistenceAdapter>
    <kahaDB directory="/srv/activemq-ha/kahadb"/>
</persistenceAdapter>
```

Nodes still need their own broker config for transport connectors/ports, security, broker identity, monitoring, and system limits. Pointing both to the same `directory` **does not prove HA**: test lock acquisition, stop/restart, storage errors, and actual lock protocol behavior.

**Failback characteristic:** once B holds the lock and operates, A returning **does not mean A preempts active authority**. A normally waits; to switch roles cleanly, stop B so it releases the lock properly and verify A acquires the lock and serves. Never delete lock files or run two JVMs concurrently on the same KahaDB to "switch back faster".

### 3.2 Artemis: Shared Store and Replication Follow Different Procedures

Artemis supports different HA modes; failback procedure depends on topology:

| HA Mode | Data Source of Truth | What to Wait For on Failback |
|---|---|---|
| **Shared store** | Primary/backup share durable storage via locking/HA coordination | Active owner releases authority; backup valid; shared storage consistent |
| **Replication** | Primary generates journal state; backup receives copies, needing sync and quorum/failover protocol | Verify replication/catch-up; never let previously failed node run with stale state as standalone primary |
| **Workload-distributing cluster** | Multiple addresses/queues across nodes; may lack a single logical shared store | Never treat clustering/load balancing as automatic HA for an improperly designed queue |

An Artemis 2.x **primary/backup replication** pair uses `<ha-policy>` with matching rules. Older Artemis branches use `master/slave` naming while newer branches use `primary/backup`; **never copy XML across versions without checking your broker's exact schema**. Options like `allow-failback`, checking for an active server, and quorum/lock managers are **ownership transition conditions**, not a "quick switch command".

Conceptual sequence:

```mermaid
sequenceDiagram
    participant A as Artemis primary A
    participant B as Artemis backup B
    participant C as JMS clients
    A->>B: Replicate durable state
    A--xB: A fails / disconnects
    Note over B: Check HA coordination, sync<br/>and activation conditions
    B->>B: Promote if eligible
    C->>B: Reconnect + continue send/receive
    A->>B: A returns
    Note over A,B: Never run two primaries concurrently
    B->>A: Conditional failback / role coordination
    C->>A: Reconnect once roles stabilize
```

**Never equate replication "TCP connected" with "state synchronized".** On Artemis, inspect HA/synchronization status, quorum/voting/locks, and broker logs, especially after network partitions. A two-node pair without adequate split-brain protection is an architectural risk; never "solve" quorum by forcing the backup active at all costs.

### 3.3 Automatic or Manual Failback?

Some Artemis configs enable automatic failback, such as `allow-failback` in supported HA policies/versions. **Do not assume one universal default across every topology/version.** When automatic failback is enabled, measure:

- When A reappears, does B pause serving/sync to hand back the role?
- Does a second wave of client reconnects occur, how long does it take, and what is the latency impact?
- How are in-flight messages, JMS transactions, XA recovery, and subscribers handled?
- Is there a risk of repeated failover–failback (*flapping*) if A is not genuinely stable?

For sensitive workloads, **prefer policies that prevent flapping and confine failback to maintenance windows** where topology/version permits. Document auto-failback clearly in the runbook; never apply manual procedures unknowingly to a pair configured to auto-failback.

## 4. Preparing a Drill with Measurable Value

### 4.1 Fix the "Blast Radius"

In staging you can stop the active process, sever **client** networking to the active, simulate broker-to-broker link loss, or isolate storage paths where fencing exists. Only do so when:

- The lab environment is isolated from production and recoverable.
- Console access exists for **both nodes** and storage/quorum dashboards.
- Broker/client versions, HA policy, destinations, data stores, persistent mode, and transport URIs are recorded.
- Snapshots/backups **consistent across database and broker** exist if restoration is needed.
- Observers track transaction recovery, consumer state, queue depth/DLQ, network, and storage.

**Never break shared storage networking, delete locks, kill both nodes, or induce disk-full in production** just to "prove" HA. A good drill has a **defined blast radius**, stop thresholds, and a recovery plan.

### 4.2 Clocks and Evidence Sources

| Milestone | How to Record | Meaning |
|---|---|---|
| `T0` | Confirmed timestamp of fault injection | Starting point for RTO measurement |
| `T1` | Active loses serving authority / lease or lock | Proves old node ceased writing |
| `T2` | Backup reaches valid active state | Proves broker role transition |
| `T3` | Client producer `Session.commit` succeeds | End-to-end write recovered |
| `T4` | Client consumer `Session.commit` succeeds | End-to-end read/ACK recovered |
| `T5` | State/outbox/DB reconciled clean | Proves business work neither lost nor duplicated |

Measure real RTO by `T3/T4` and servable app state, **not just `T2`**. Use UTC timestamps with hostnames, NTP sync, and trace IDs; for sub-second measurement, avoid comparing unsynchronized clocks across hosts.

### 4.3 Data Mix Needed in a Drill

Send a batch of `PERSISTENT` messages with stable `eventId`s: some consumed/committed, some pending, and some held in-flight when cutting the active. Include at least one of each:

1. JMS producer sent and **committed successfully** before failure.
2. Consumer received message yet **had not committed JMS** when failure struck.
3. Business DB **committed**, yet JMS ACK outcome was unknown.
4. Producer hit **timeout/unknown commit outcome**, keeping the same event ID on retry.
5. Include DLQ/expiry and durable subscriptions where real workloads use them.

A drill without in-flight or active transaction data only proves two brokers can flip states, **without verifying messaging reliability**.

## 5. Classic Shared-Store Runbook: Controlled Switchover and Handback

Assume **A holds the KahaDB lock**, B is started waiting on the lock on the **same shared filesystem**, and transport endpoints are `broker-a:61616` and `broker-b:61616`. This runbook applies only to a **verified shared-store master/slave topology**; never apply it to standalone Classic networks of brokers or two independent KahaDB stores.

### 5.1 Preparation Before Stopping A

1. **Freeze unrelated changes:** halt concurrent deployments, schema migrations, and unnecessary store maintenance jobs.
2. **Capture baseline:** A active, B standby, KahaDB directory on same real mount, only A holds lock; save broker logs and health checks.
3. **Verify B is eligible to take over:** Java, credentials, broker config, network, store access, disk quota, connector availability, and service permissions.
4. **Check pending/in-flight and XA:** drain or throttle producers in a controlled manner if needed; identify open transactions and in-doubt handling plans.
5. **Verify client URIs:** producers and consumers know **both endpoints**; B's DNS/firewall/TLS and certs are healthy.
6. **Define rollback criteria:** max RTO, allowed unknown transactions, queue lag, DLQ, and split-brain thresholds.

Example **ActiveMQ Classic failover transport client** (not broker HA config):

```properties
BROKER_URL=failover:(tcp://broker-a.example:61616,tcp://broker-b.example:61616)?randomize=false&initialReconnectDelay=1000&maxReconnectDelay=30000&useExponentialBackOff=true
```

`initialReconnectDelay`/`maxReconnectDelay` are **test tuning values** in milliseconds. `randomize=false` orders URI attempts when the client looks for a connection; it **does not force broker A to become primary** and does not pull clients stably connected to B back to A when A returns. With TLS, URIs may use `ssl://...` requiring proper truststore/hostname verification. In labs, avoid letting clients retry forever without application SLOs/circuit breakers.

### 5.2 Controlled Switchover A → B

```mermaid
sequenceDiagram
    participant O as Operator
    participant A as Classic broker A
    participant S as Shared KahaDB
    participant B as Classic broker B
    participant C as JMS clients
    O->>A: Graceful stop in maintenance window
    A->>S: Flush, close store, release lock
    A--xC: Transport A closes
    Note over B,S: B waits then acquires exclusive lock
    B->>S: Open store and valid recovery
    B-->>C: Transport B serves
    C->>B: Reconnect / send / consume / commit
    O->>B: Verify role, backlog, DLQ, and smoke test
```

Operate on the **confirmed active broker**, e.g., standard Classic distribution script:

```bash
# Illustrative for maintenance lab only; substitute your system's service manager.
./bin/activemq stop
```

If the broker runs under systemd/Kubernetes/Windows Service, use **your deployment's native stop command** and verify real status; never run arbitrary shell scripts. A `stop` returning exit code 0 **does not prove** the store lock was released.

**After stopping A, in order:**

1. Confirm **A no longer accepts producers/consumers** and its process/service stopped or reached expected state. If only heartbeats dropped while A still holds store write access, **NO-GO** on forcing B.
2. Check broker logs that **B acquired the lock**, recovered KahaDB cleanly, and opened its transport connector. Never manually tamper with lock files.
3. Confirm **no two actives** via logs/state and data source checks, not just TCP ports.
4. Test producer `PERSISTENT` `Session.commit` and consumer `Session.commit` over the failover URI; watch unacknowledged deliveries.
5. Reconcile pre-failure committed `eventId`s against post-switch messages/DB; record RTO/T0–T4, duplicates/redeliveries, and DLQ.

**If B fails to come up:** never rush to let A and B open the store together. Collect storage/permission/lock/recovery errors; restart only one owner after verifying B does not hold the lock and A is safe. Escalate if store ownership cannot be proven.

### 5.3 A Returns: Normally Standby, Not Yet Failback

Once B is stably active, you can bring A back **to wait for the lock** (if shared-store config and infrastructure allow). Verify A does not write to KahaDB while B holds the lock. **That restores standby redundancy, not active ownership back to A.**

If business truly requires A to be active again:

1. Schedule a second maintenance window; verify A is healthy and able to acquire the lock when B releases it.
2. Confirm B is the **sole current owner**, with stable clients and data and no conflicting storage maintenance/backups.
3. Gracefully stop **active B**; verify B releases the lock and stops serving.
4. Wait for **A to acquire the lock and finish KahaDB recovery**, then verify producer/consumer reconnection and JMS commits.
5. Return B as **standby**, confirm single active, and close the change window once metrics stabilize.

**Never declare "failback succeeded" just because A booted while B stayed active.** In Classic shared-store, **lock ownership** is the decisive criterion. Even with A listed first in the failover URI, clients already on B will not automatically leave B while B stays up.

### 5.4 Rollback Plan If Failback Fails

If after stopping B, A cannot serve:

- **Stop A's process if it grabbed the lock yet is unhealthy**, ensuring store ownership is cleanly released.
- Verify B can reacquire the lock and recover state safely.
- Let clients reconnect to B, run smoke tests, and reconcile. Keep A out of rotation until root cause is fixed.
- **Never run two brokers writing to the same store to rescue RTO**; that turns a recoverable outage into data integrity corruption.

## 6. Artemis Runbook: Replication and Failback Conditions

### 6.1 Reference Config Is Only Part of an HA Policy

In Artemis 2.x branches using **`primary/backup`** naming in `broker.xml`, the replication HA policy on the **backup node** may contain:

```xml
<!-- Illustrative snippet of Artemis HA policy structure using primary/backup.
     Use only when your running Artemis schema supports these names. -->
<ha-policy>
    <replication>
        <backup>
            <group-name>orders-ha</group-name>
            <allow-failback>true</allow-failback>
        </backup>
    </replication>
</ha-policy>
```

This is **not a copy-pasteable complete HA config**: you still need a matching policy on the primary, cluster/discovery/connectors config, lock/quorum mechanisms, and proper data/journals. For Artemis versions using `master/slave` or a different lock manager model, **rewrite for the actual schema/version** rather than swapping URLs alone.

**`allow-failback` does not mean "allow two primaries"**; in supported topologies, it governs whether a serving backup yields control when the intended primary returns. Exact behavior, sync timing, and whether failback happens automatically must be checked against your HA policy and version.

### 6.2 Once B Promoted, Never Bring A Up as Primary with Stale Data

In replication:

1. When A fails, verify B is **eligible for activation**, not just seeing A drop TCP. Quorum/coordination/fencing must prove no other active A exists.
2. B takes over, clients reconnect, and the broker handles recovery and in-flight messages per policy.
3. When A returns, confirm **sync/catch-up** and the role A will assume per HA topology. A's old journal copy **must never open as an independent primary** while B serves.
4. If config permits automatic failback, measure the **second role switch** plus client reconnects/transaction rollbacks. If manual control is needed, follow the official procedure for your exact version.
5. Mark PASS only when a single primary serves, the backup role is healthy, and data/client smoke tests pass.

For **Artemis shared-store**, the sequence resembles Classic shared-store conceptually: confirm single owner and lock/HA coordination. However, **never run Classic `./bin/activemq stop` or apply Classic KahaDB/XML** to an Artemis instance.

### 6.3 Explicit NO-GO Conditions

| Condition | Decision |
|---|---|
| Old primary lost connectivity yet is not fenced/confirmed stopped | **NO-GO** for forced promotion |
| Backup replication unsynced or newest data source unclear | **NO-GO** for arbitrary failback/restore |
| Quorum insufficient, backup lacks active authority | **Never disable quorum to try your luck** |
| Broker B stably active, newly recovered A shows flapping signs | **Keep B active**, monitor A first |
| Client cert matches only A, wrong hostname for B | Fix TLS/truststore before switchover |
| Prepared/in-doubt XA transaction lacks an owner | Hand to transaction manager recovery; never force commit/rollback |
| Replication connection just restored, catch-up unproven | Wait for HA/backup synchronization state to pass |

### 6.4 Why "Quick Stop–Start" Restart of a Primary Can Be Dangerous

A single restart can cause two outages: when primary stops, backup promotes; when primary returns, **automatic failback** can trigger another switchover. Under heavy JMS transactions or many clients, "process restart duration" does not represent "application outage duration".

Therefore a **controlled restart** must account for backup state, auto-failback policy, reconnect duration, persistent store recovery, client transaction rollbacks, and DLQs. With storage/replication, **one-sided faults alter data needing synchronization**, so never measure only JVM start time.

## 7. Data Sources and Transactions Across Failover

### 7.1 Four Easily Confused Message States

| Pre-Failure | What Producer/Consumer Sees | Post-Failover |
|---|---|---|
| Producer has not called `Session.commit` | No final publish result yet | Uncommitted messages must not be assumed guaranteed present |
| Producer `Session.commit` returned success | App treats message as finalized in JMS | Verify HA store retains data within designed guarantee scope |
| Producer sent commit yet **lost reply** | **Uncertain** outcome | May or may not have finalized; retry must keep business ID |
| Consumer committed DB yet not JMS commit | DB updated, broker may not have ACK | Message may redeliver; DB must be idempotent |

`PERSISTENT` + proper store/replication prevents message loss within designed scope, **without providing exactly-once business processing**. If a consumer disconnects after DB commit yet before JMS ACK, it or another worker may re-process. Drills must therefore track **`eventId` and business state**, not rely solely on `JMSMessageID` or `JMSRedelivered`.

### 7.2 Old JMS Sessions Are Not New Transactions

When transport reconnects, clients can recreate connections/sessions/consumers, yet must never assume an interrupted JMS transaction automatically commits cleanly post-failover. `JMSException`s and transaction rollbacks during role changes can require apps to **rollback/retry at the transaction boundary**, query business idempotency, and reconcile unknown outcomes.

```text
t0  JMS consumer receives E-17
t1  Database commits E-17
t2  Active broker dies, JMS commit unconfirmed
t3  Backup serves; E-17 may redeliver
t4  Consumer checks processed_events(E-17), skips second business write
t5  JMS commit ACKs E-17 after idempotent detection
```

If the producer also retries after timeout using a **new `eventId`**, the inbox cannot recognize it as the same business action. Generate the business ID at the **source transaction start** and preserve it across all retries and outbox relays.

### 7.3 XA/JTA Requires a Recovery Owner

A `prepare`d yet unresolved XA transaction can retain state in the broker store across failover. Never use "new broker is active, all transactions must have rolled back" to skip XA recovery. Reconcile the transaction coordinator, recovery logs, `Xid`, and database/ActiveMQ XA state.

**Never force rollback/commit on prepared XA** just to make broker metrics "look clean" without business evidence and approval from the global transaction owner.

## 8. Classic Java JMS Lab: Observing Reconnect, Commit, and Redelivery

Lab illustrates the **client side** against an ActiveMQ Classic 5.x pair already configured properly for HA per earlier lessons. Never use this app to build HA topology or replace lock/quorum verification.

**Environment:**

- JDK 17, Gradle 8.x, brokers A and B exposing OpenWire on two app-reachable endpoints.
- Both Classic brokers must **genuinely share a persistent store with valid locking** when verifying shared-store; two independent brokers with same-named queues are **invalid** for data-loss/HA labs.
- Test queue `lab.ha.failback` contains only dummy data, and the account holds create/send/receive permissions.
- Enable monitoring for queue depth, enqueue/dequeue, consumer connections, and active/standby status; have a coordinator ready to stop the target node.

### 8.1 Gradle Structure

```text
classic-ha-probe/
├── settings.gradle
├── build.gradle
└── src/main/java/lab/HaProbe.java
```

`settings.gradle`:

```groovy
rootProject.name = 'classic-ha-probe'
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
    mainClass = 'lab.HaProbe'
}
```

These are **illustrative API version pins**, not assertions of latest or production-approved builds. Check Classic broker/client compatibility, security patches, and JMS namespace if moving to Spring Boot 3/Jakarta.

### 8.2 Java Producer and Consumer Code

Create `src/main/java/lab/HaProbe.java`:

```java
package lab;

import java.time.Instant;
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

public final class HaProbe {
    private static final String QUEUE = "lab.ha.failback";

    private HaProbe() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            usage();
            return;
        }

        String mode = args[0];
        if (!"send".equals(mode) && !"consume".equals(mode)) {
            usage();
            return;
        }

        String identity = args[1];
        if (!identity.matches("[A-Za-z0-9_-]{1,32}")) {
            throw new IllegalArgumentException("Invalid runId/workerId");
        }
        int amount = Integer.parseInt(args[2]);
        if (amount < 0 || amount > 1000
                || ("send".equals(mode) && amount == 0)) {
            throw new IllegalArgumentException(
                    "send count=1..1000; consume max=0..1000");
        }

        String url = env("BROKER_URL",
                "failover:(tcp://127.0.0.1:61616,"
                + "tcp://127.0.0.1:62626)?randomize=false"
                + "&initialReconnectDelay=1000"
                + "&maxReconnectDelay=30000");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // Keep client prefetch small to observe in-flight messages easily.
        ActiveMQPrefetchPolicy prefetch = new ActiveMQPrefetchPolicy();
        prefetch.setQueuePrefetch(1);
        factory.setPrefetchPolicy(prefetch);

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            connection.setExceptionListener(error ->
                    System.err.println(Instant.now()
                            + " JMS exception: "
                            + error.getClass().getSimpleName()));
            connection.start();
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                if ("send".equals(mode)) {
                    sendBatch(session, queue, identity, amount);
                } else {
                    consume(session, queue, identity, amount);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void sendBatch(
            Session session, Queue queue, String runId, int count)
            throws JMSException {
        MessageProducer producer = session.createProducer(queue);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            for (int sequence = 1; sequence <= count; sequence++) {
                String eventId = runId + "-"
                        + String.format("%04d", sequence);
                TextMessage message = session.createTextMessage(
                        "ha-probe:" + eventId);
                message.setStringProperty("eventId", eventId);
                message.setIntProperty("sourceSequence", sequence);
                producer.send(message);
                try {
                    session.commit();
                    System.out.printf(
                            "%s SEND_COMMITTED eventId=%s%n",
                            Instant.now(), eventId);
                } catch (JMSException uncertain) {
                    // Do not assume failed commit => broker never received.
                    System.err.printf(
                            "%s SEND_OUTCOME_UNKNOWN eventId=%s%n",
                            Instant.now(), eventId);
                    throw uncertain;
                }
            }
        } finally {
            producer.close();
        }
    }

    private static void consume(
            Session session, Queue queue, String workerId, int maxCount)
            throws Exception {
        MessageConsumer consumer = session.createConsumer(queue);
        long holdMs = Long.parseLong(env("LAB_HOLD_MS", "1000"));
        if (holdMs < 0 || holdMs > 60000) {
            throw new IllegalArgumentException(
                    "LAB_HOLD_MS must be 0..60000");
        }
        boolean haltBeforeAck = Boolean.parseBoolean(
                env("LAB_HALT_BEFORE_ACK", "false"));
        int committed = 0;
        try {
            System.out.println("LISTENING worker=" + workerId);
            while (maxCount == 0 || committed < maxCount) {
                Message message = consumer.receive(2000);
                if (message == null) {
                    continue;
                }

                String eventId = message.getStringProperty("eventId");
                boolean redelivered = message.getJMSRedelivered();
                int deliveryCount =
                        message.propertyExists("JMSXDeliveryCount")
                        ? message.getIntProperty("JMSXDeliveryCount") : -1;

                System.out.printf(
                        "%s RECEIVE worker=%s eventId=%s"
                        + " redelivered=%s deliveryCount=%d%n",
                        Instant.now(), workerId, eventId,
                        redelivered, deliveryCount);

                // Failure window: received, JMS uncommitted.
                if (haltBeforeAck) {
                    System.err.println(
                            "LAB HALT before JMS commit: " + eventId);
                    Runtime.getRuntime().halt(77);
                }

                try {
                    Thread.sleep(holdMs);
                    // Real apps must commit idempotent DB BEFORE JMS commit.
                    session.commit();
                    committed++;
                    System.out.printf(
                            "%s RECEIVE_COMMITTED worker=%s eventId=%s%n",
                            Instant.now(), workerId, eventId);
                } catch (InterruptedException interrupted) {
                    try {
                        session.rollback();
                    } catch (JMSException ignored) {
                        // Connection may already be lost during rollback.
                    }
                    Thread.currentThread().interrupt();
                    return;
                } catch (JMSException error) {
                    System.err.printf(
                            "%s JMS_COMMIT_UNKNOWN worker=%s eventId=%s%n",
                            Instant.now(), workerId, eventId);
                    // Do not claim ACKed or un-ACKed.
                    try {
                        session.rollback();
                    } catch (JMSException ignored) {
                        // Old session may be invalid post-failover.
                    }
                    throw error;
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
        System.out.println(" send <runId> <count>");
        System.out.println(" consume <workerId> <maxMessages>");
        System.out.println(" maxMessages=0 means receive until stopped");
    }
}
```

**Code scope:** this is a **JMS-level probe** with no business database. `RECEIVE_COMMITTED` only proves the client received the JMS commit result—**not** a single DB write. For real end-to-end verification, add a `processed_events(event_id PRIMARY KEY)` table and execute business/idempotency inside one DB transaction before calling `session.commit()`. If broker failover hits between DB commit and JMS commit, redelivery must detect the already-processed event and skip writing twice.

`Runtime.halt(77)` intentionally terminates the JVM **without running `finally`/shutdown hooks**, strictly to simulate a **lab consumer** crash. Never put this into production apps; never share this flag across workers unless you want them crashing continuously.

### 8.3 Build and Baseline Run

```bash
# After installing Gradle 8.x, inside classic-ha-probe directory.
gradle wrapper --gradle-version 8.10.2
./gradlew installDist
```

On Windows use `.\gradlew.bat installDist`; the generated script resides in `build/install/classic-ha-probe/bin`. Example **Linux/macOS with two lab endpoints**:

```bash
# Terminal 1: consumer, keep running continuously.
./build/install/classic-ha-probe/bin/classic-ha-probe consume W1 0

# Terminal 2: producer, run after W1 connects.
./build/install/classic-ha-probe/bin/classic-ha-probe send runA 20
```

In labs with custom endpoints/credentials, export `BROKER_URL` and `BROKER_USER`/`BROKER_PASSWORD` in the process environment. Never embed credentials in URLs or pass passwords on command lines. In Windows PowerShell set variables via `$env:BROKER_URL = "..."`.

Expected output lines:

```text
2026-... SEND_COMMITTED eventId=runA-0001
2026-... RECEIVE worker=W1 eventId=runA-0001 redelivered=false ...
2026-... RECEIVE_COMMITTED worker=W1 eventId=runA-0001
```

This output only shows **log formatting**, not guaranteed line ordering, timestamps, or redelivery flags across every broker/version. Across multiple terminals, screen print order does not replace source-of-truth event ordering.

### 8.4 Drilling Active Failover with In-Flight Messages

1. Use a clean lab queue, setting `LAB_HOLD_MS=20000` in the consumer terminal to create a processing window. Producer sends a batch `send runB 30`.
2. Right as W1 prints `RECEIVE` for the first message yet **before `RECEIVE_COMMITTED`**, the coordinator **stops/kills the exact staging ACTIVE broker node** per the approved scenario.
3. Observe standby promotion **only after valid ownership**, client reconnect, and in-flight redelivery or exception/transaction rollback.
4. If the probe exits on `JMS_COMMIT_UNKNOWN`, **restart the consumer**. Never mark an event completed just because it printed `RECEIVE`.
5. Once the lab queue drains, reconcile `SEND_COMMITTED eventId`s against consumed/ACKed events; if the producer hit an unknown outcome, inspect the broker separately and dedupe by `eventId`.

**If one node stops yet the standby cannot acquire lock/quorum:** record **FAIL/NO-GO**, collect logs, and halt changes. Never "pass" by disabling safeguards to force the remaining broker's port open.

### 8.5 Drilling Consumer Crash Before ACK Without Killing the Broker

Run the consumer **in the lab** with:

```bash
# Consumer terminal: enable variable only in test shell.
export LAB_HALT_BEFORE_ACK=true
./build/install/classic-ha-probe/bin/classic-ha-probe consume CRASH 1

# Another producer terminal, if test queue is empty:
./build/install/classic-ha-probe/bin/classic-ha-probe send runCrash 1
```

Once `LAB HALT before JMS commit` prints, relaunch the consumer **without the crash variable**:

```bash
unset LAB_HALT_BEFORE_ACK
./build/install/classic-ha-probe/bin/classic-ha-probe consume RECOVER 1
```

Expect the broker to redeliver the uncommitted message upon detecting the dead connection, and `RECOVER` consumer to commit successfully. `JMSRedelivered`/`JMSXDeliveryCount` aid diagnostics yet depend on provider/version—never use them as business dedup. This test simulates **consumer failure**, distinct from **broker failover**; use it to validate client/idempotency independently before combining both faults.

### 8.6 Drilling Failback to the Original Node

After A → B failover:

1. Keep a slow producer sending, still carrying `runId` and logging `SEND_COMMITTED`/`UNKNOWN`.
2. Verify A is healthy and holds no active authority, while B serves normally.
3. Execute the **appropriate failback procedure**: Classic shared store per section 5.3, Artemis per topology/HA policy in section 6.
4. Record a **second interruption/reconnect wave**, never reusing timings from the initial failover.
5. Reconcile `eventId`s, queue size, in-flight, durable subscriptions (if used), DLQ, and business DB state.
6. Confirm the inactive node returned to standby with **never two owners**; only then close the maintenance window.

**Dedicated measurement for failback:** a passing initial failover does not guarantee failback will pass. The original node might retain stale config, stale journals/replicas, bad certificates, or fail to rejoin the HA group.

## 9. Acceptance Criteria: Checking State, Data, and Client Behavior

### 9.1 Mandatory Observation Matrix

| Signal | Pre-Failure | During Failover/Failback | Once Stabilized |
|---|---|---|---|
| Active/standby role | Exactly one active | Transitions explained by lock/quorum | Exactly one active, backup healthy |
| Shared-store owner / replication sync | Valid | No dual concurrent writes; transitions logged | Store/replica eligible for next failover |
| Producer JMS commit latency & errors | Baseline | May spike/unknown outcomes | Returns within SLO |
| Consumer reconnect/ACK | Baseline | May roll back/redeliver | Consuming and committing again |
| Pending + in-flight | Matches workload | May rise temporarily | Recovers or drains to acceptable level |
| Redelivery/DLQ | Baseline | May rise | Does not climb endlessly; handled per procedure |
| DB inbox/outbox | No abnormal gaps | Dedupe/retries active | Zero duplicate side effects |
| XA recovery | No uncontrolled in-doubt | Track remaining branches | Every branch resolved deterministically |
| TLS/ACL on new node | Working | No handshake/authz regressions | Positive/negative tests pass |

Never rely solely on `BrokerService.isStarted`, health endpoints, TCP ports, or `Running` container status as recovery criteria. A broker with an open port that cannot write its store, lacks valid active authority, or fails to ACK messages **fails acceptance criteria**.

### 9.2 Computing RTO and Analyzing RPO

For a single drill, you can define:

```text
T0 = confirmed fault injection timestamp
T3 = first successful producer JMS commit after failure
T4 = first successful consumer JMS commit after failure

RTO for messaging read+write = max(T3, T4) - T0
```

This is a **lab-oriented definition**, not a replacement for full business SLOs. For user-facing services, the true endpoint to measure may be **when business logic reads/writes the database and returns a valid result**, later than `T4`.

To check RPO, retain the `expectedCommittedEvents` set from producer calls **where `Session.commit` returned success prior to the failure**, then reconcile against post-recovery state:

- Events **missing** from the queue that were **not consumed/recorded** require investigation.
- Events already **ACKed/consumed successfully do not belong in the queue**; verify against business records/inbox.
- Messages with **unknown outcomes** when producer lost responses must be tracked separately; never count them automatically as "lost" or "definitely saved".
- Events consumed multiple times producing only one business effect **may align with at-least-once design**.
- RPO validity also rests on shared-storage durability, replication policies, disk flushes, HA fencing, and the stated failure-mode assumptions.

### 9.3 PASS Does Not Mean Merely "Self-Recovered"

A failback case **PASSes** only when simultaneously:

1. No two active nodes are detected writing to the same logical dataset.
2. Coordinators prove the takeover node completed valid recovery/synchronization.
3. Producers and consumers reconnect and `Session.commit` works.
4. Zero committed events lost within the chosen guarantee scope, with unknown outcomes reconciled.
5. Business side effects are not duplicated thanks to idempotency; DLQ/poison messages are not neglected.
6. The remaining node is ready as standby to survive a subsequent failure.
7. RTO/RPO/latency and error budgets meet targets set **before** the test.

If a broker only came back after manual intervention outside the runbook, record **conditional PASS / automation FAIL**, never relaxing criteria post-incident to polish a report.

## 10. Risk-Ordered Fault Drill Matrix

| Code | Fault/Drill | Core Observation | Stop Condition |
|---|---|---|---|
| H1 | Graceful stop active Classic shared store | Lock release, standby acquires lock, client reconnect | B fails to take lock; A retains write access |
| H2 | Active process crash in staging | KahaDB recovery, unacked redelivery, RTO | Split-brain or recovery error |
| H3 | Consumer dies before JMS ACK | Redelivery and dedupe by `eventId` | Handler creates duplicate side effect |
| H4 | Producer loses reply at JMS commit | Unknown outcome, retry with same `eventId` | App declares "lost" without reconciling |
| H5 | Standby restarted while A remains active | A keeps serving, backup returns healthy | A impacted outside SLO |
| H6 | A returns while B is active Classic | A waits for lock/standby, **does not preempt** B | Two actives or A writes wrong store |
| H7 | Controlled failback B → A Classic | B releases lock, A takes over, B standby | Owner/lock indeterminate |
| H8 | Artemis replication: A fails, B promotes | Valid sync/quorum, client reconnect | B promotes lacking fencing conditions |
| H9 | Old Artemis primary returns | Catch-up, `allow-failback` policy, no flapping | A serves stale state |
| H10 | Network partition between nodes | Only one node permitted to write, quorum/fencing | Concurrent writes on both sides |
| H11 | Controlled storage latency/mount fault | Store write blocks, lock timeouts, failover behavior | Corruption or volume loss risk |
| H12 | Prepared XA during node switch | Recovery coordinator, `Xid` remains tracked | Out-of-process forced heuristic commit/rollback |
| H13 | Offline durable topic subscriber & switchover | Backlog matches subscription, reconnect/drain | Unexplained backlog loss |
| H14 | Missing credentials/TLS on switch to B | Connect/authorization on new endpoint | Failover completes yet app cannot send/receive |
| H15 | Back-to-back failover then failback | Two reconnect waves, per-switch RTO, flapping | Exceeds SLO or backup loses sync |

**Execution order:** H1/H3/H5/H6 in lab first; H2/H7 once baselines and rollbacks are verified; partition/storage/quorum scenarios strictly in dedicated staging approved by infrastructure owners. **Never induce network/storage partitions or simulated disk-full in production** to gather metrics.

### 10.1 Handover Drill Log Template

```text
Drill ID / owner / environment:
Broker: Classic or Artemis, version, topology, HA policy:
Client version + URI/protocol + auth/TLS:
Source of truth: shared store / replication / quorum owner:
Pre-fault active / pre-fault standby:
Failure injection (command, T0 timestamp, mechanism):
Owner/fencing evidence:
Standby active timestamp T2:
First successful send commit T3:
First successful receive commit T4:
RTO; RPO assumptions; unknown transaction count:
Expected committed event IDs / observed business outcomes:
In-flight, redelivery, DLQ, XA recovery:
Failback steps; post-failback active / post-failback standby:
PASS/FAIL per criterion:
Rollback executed or not; incident link:
Lessons learned / action owner / due date:
```

**Evidence must be retained long enough** for independent review: broker logs, replication/lock states, queue counters, producer/consumer traces, DB inbox/outbox records, and config diffs. Never store passwords, tokens, PII-bearing message bodies, or private keys in drill reports.

## 11. Quick Diagnostics When Failback Misbehaves

| Symptom | Causes to Distinguish | Priority Action |
|---|---|---|
| A boots yet does not become active | Classic B still holds shared-store lock; Artemis A not in eligible role | Inspect owner/HA state; **never delete locks** |
| B fails to promote | Shared mount error/lock unavailable; replication unsynced/insufficient quorum | Check storage/quorum/recovery logs; do not force takeover |
| Both A and B have open ports | Might not mean both active, yet ownership risk exists | Verify data source and write access; isolate if split-brain |
| Clients still send to B after A returns | Failover transport does not force switch to preferred URI while connection is healthy | Check failback policy and shift traffic deliberately |
| Broker B active yet consumers fail to run | Bad TLS/ACL/destination/credentials; JMS session needs reconnect | Check authN/authZ, client logs, URI, and listener state |
| Producer times out though broker stored message | Commit reply lost during role switch | Reconcile `eventId`, never retry with new ID |
| Duplicate messages after failover | Un-ACKed/uncommitted JMS pre-failure; producer retry | Inbox/idempotency; check delivery count/redelivery |
| High RTO despite B promoting quickly | DNS/TLS reconnect, client backoff, listener startup, DB dependency | Compare T2 vs. T3/T4; optimize client/app path |
| Multiple failbacks within minutes | Original node unhealthy or auto-failback/flapping | Keep stable node active; fix health policy |
| Empty queue yet missing business records | ACK before DB commit, DLQ/expiry, data on other node | Reconcile data source, transactions, and DLQ |
| Unresolved prepared XA after role switch | Recovery manager has not resolved branch | Use transaction manager/`Xid`; never manually roll back |

## 12. Applied Questions and Pre-Maintenance Checklist

### Scenario Questions

1. Classic A/B share a **common KahaDB volume**. A fails, B is active. If A restarts and simply waits for the lock, is that **failback** or standby restoration? When does role handback validly occur?
2. Why doesn't listing `broker-a` before `broker-b` in a `failover:(...)` URI force broker A back to active?
3. Artemis B promoted when A lost connectivity. What evidence of **quorum, fencing, and synchronization** do you need before letting A return?
4. A producer logs `SEND_COMMITTED` for E1 before failure, and a consumer ACKs E1 after failover. Must E1 still sit in the queue to prove RPO=0? Why or why not?
5. A consumer committed DB work for E2 yet died before JMS commit when the active died. What is the main risk, and how much of it does a unique key on `eventId` solve?
6. A drill only checks ping, TCP ports, and `systemctl status`. Which end-to-end recovery requirements remain unverified?
7. Why can automatic failback **increase** client reconnect counts compared to keeping B active until peak hours end?
8. With two nodes lacking strong quorum/witnesses or fencing, why must you never "promote" both sides to primary during a network partition?
9. After a controlled restart, the new broker is active yet clients cannot consume due to ACLs. Distinguish an **HA transition** failure from an **application readiness** failure.
10. A prepared XA branch appears post-failover. Why must the runbook point to the transaction coordinator rather than guessing rollback?

### GO/NO-GO Checklist

- [ ] Topology accurately identified: Classic shared-store vs. Artemis shared-store/replication; never confusing ordinary clustering with HA.
- [ ] Mechanism and evidence exist for **single active owner**, locking/quorum/fencing.
- [ ] Backup is healthy, storage/replication state valid, no stale primary allowed to write.
- [ ] Endpoints/transport/client reconnect policy, TLS/ACLs, and send/receive permissions verified on new node.
- [ ] Explicit definitions for `T0`/`T3`/`T4`, RTO/RPO targets, data evidence, and abort thresholds.
- [ ] Tests cover persistent sends, in-flight receives, unknown commits, and redelivery—not just new messages.
- [ ] Producer retries preserve business `eventId`; consumers enforce DB idempotency/transaction boundaries.
- [ ] Prepared/in-doubt XA has a recovery owner; DLQs/durable topics monitored.
- [ ] Failback plan exists—or explicit decision **not to fail back immediately**—to avoid flapping.
- [ ] Deployment-appropriate commands/service managers, consistent backups, and rollback runbooks exist.
- [ ] Negative tests verify B refuses ownership when ineligible; never disable safeguards for fake PASS rates.
- [ ] Post-maintenance confirms **one active + one standby**, working JMS send/consume/commit, and real business health.

**Conclusion:** **Failover** transfers processing to a standby broker when the active fails; **failback** is an additional role switch, never an automatic side effect of restarting the old node. In **Classic shared-store**, only one broker holds the KahaDB lock, so controlled failback requires the current owner to release the store before the peer takes over. In **Artemis**, requirements differ between shared store and replication: synchronization, quorum/fencing, and version-specific auto-failback policies all matter. A drill only passes when it proves **single ownership, state recovery, end-to-end JMS commits, RTO/RPO, and idempotent business processing**, paired with a safe abort/rollback path if transition prerequisites fail.
