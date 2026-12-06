# Verifying Data Safety Through Controlled Node-Stop Testing

A RabbitMQ system using **quorum queues** is expected to keep operating when a node disconnects or stops abruptly. Yet saying "the queue has three replicas so no messages are lost" remains an operational assumption until the team **stops the target node, measures outcomes, and reconciles data**. Quorum queues use Raft to replicate committed changes across a majority of members, yet publishers can still miss confirms, consumers can still receive redeliveries, and business workflows can still emit duplicate side effects if application code handles failovers poorly.

For example: three nodes `rmq-a`, `rmq-b`, and `rmq-c` host quorum queue `qa.orders.qq` with its leader on A. A producer sends 1,000 order events carrying unique `eventId`s; a consumer inserts rows into a database. Just as the producer sends the 600th event, an operator stops node A. After B/C elect a new leader, clients reconnect and finish consuming. **Declaring "safe" must never rely merely on the RabbitMQ dashboard turning green again**: you must verify whether event 600 received confirm, whether retries produced duplicates, whether all 1,000 `eventId`s resolved cleanly, and exactly how many business side effects committed.

This lesson belongs to the **Quorum queue** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, aimed at building asynchronous messaging systems with RabbitMQ, exchanges, queues, bindings, and routing using Java Client or Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, load limiting, security, and cluster operations. The topic focuses on **designing and running controlled fault-injection labs**, verifying safety with auditable evidence, and writing runbooks so operations never trigger cascading quorum losses.

> **Safety boundary:** every node stop, network isolation, volume wipe, or quorum-loss test in this lesson applies strictly to **isolated test environments** with synthetic data, formal authorization, and tested recovery plans. Never inject faults in production or shared clusters. On production, perform only approved maintenance backed by quorum-critical checks, backups, and SLO monitoring.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **RabbitMQ cluster node**, **quorum queue member**, **leader**, **follower**, **quorum majority**, **publisher confirm**, and **consumer acknowledgement**.
2. Compute failure budgets for 1-, 3-, and 5-member groups; judge when stopping one node retains safety versus breaks queue majority.
3. Plan experiments covering **preflight, baseline, fault injection, observation, recovery, reconciliation, and cleanup**.
4. Build an **event tracking ledger (`eventId`)** proving zero lost business obligations and zero duplicate side effects regardless of redelivery counts.
5. Test stopping a **follower** separately from the **leader**, analyzing graceful stop / maintenance drain versus sudden crashes.
6. Run an isolated lab scenario of **majority loss** and explain why minority nodes refuse normal publishes and ACKs.
7. Classify send outcomes into **ACK, NACK, RETURNED, and `UNKNOWN`**, using outboxes and idempotency to bridge lost-confirm windows.
8. Verify **consumer ACK post-DB commit**, redeliveries, duplicates, and sequence gates when strict business order applies.
9. Operate RabbitMQ CLI/Management, Java Client and Spring AMQP examples, PASS/FAIL rubrics, and incident runbooks when tests diverge from expectations.

## 2. Define "Safety" Before Measuring

An HA test requires evaluating at least **four distinct dimensions**:

| Dimension | Core question | Required evidence |
| --- | --- | --- |
| **Raft safety** | Were any committed entries lost, or did two conflicting committed histories form post-failover? | Quorum membership/leader, confirm ledger, reconciled event IDs |
| **Message durability** | When losing up to the allowed fault count, do confirmed messages stay recoverable and readable? | Recorded publisher confirms, queue/consumer resolution, TTL/no purge |
| **Availability / RTO** | How long did queue ingress/delivery stall, and when did service resume? | Failover timeline, producer/consumer reconnect logs, SLO |
| **Business correctness** | Did every event finish cleanly without lost work or duplicate side effects? | Producer outbox + processed-event DB + business transaction audit |

**Quorum queues never promise exactly-once delivery.** They supply queue consensus/replication; a producer missing an ACK can resend a committed event, and a consumer losing an ACK can reprocess a committed DB record. Without application deduplication, business state corrupts even while Raft works flawlessly.

### Suggested Verification Contract

Before injecting faults, specify:

- **Producer source of truth:** every `eventId` committed into the database/outbox prior to or during the test.
- **Publisher success:** an attempt receiving confirm ACK **without `basic.return`** when `mandatory=true`.
- **Publisher `UNKNOWN`:** timeout, connection/channel closure, or dropped confirm; **never** proves the broker never received the message.
- **Consumer completion:** committed business transaction or processed-event marker—not merely printing "received" in listener logs.
- **Errored terminal events:** any intentionally unprocessable event must land in a **verified quarantine/DLQ** reconciled separately.
- **Tolerance bounds:** zero unexplained missing `eventId`s, zero duplicate side effects, zero out-of-order violations; recovery time and tail latency matching lab SLOs.

A system can **pass safety yet fail availability** (e.g., pausing cleanly on lost majority), or **restore availability yet fail business correctness** (e.g., double billing across redeliveries). Never collapse these dimensions into one blanket "PASS."

## 3. Verify Quorum Before Choosing a Node to Stop

Every quorum queue holds its own Raft member group. For `N` members:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

\[
\operatorname{maxUnavailable}(N)
=N-\operatorname{majority}(N)
\]

| Queue's *own* members | Majority needed | Members stoppable while keeping majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

A 5-node RabbitMQ cluster **does not give every quorum queue 5 members**. A queue might live only on A/B/C; nodes D and E belong to the cluster yet **hold zero votes** in that queue's leader elections.

### Preflight Math for a Candidate Target Node

For every queue Q holding a member on the candidate node:

```text
members(Q)          = {A,B,C}
reachableOnline(Q)  = {A,B,C}
candidateStopNode   = A
afterStopOnline(Q)  = {B,C}
majority(Q)         = 2

If count(afterStopOnline) >= majority(Q):
    Test can preserve quorum (pending disk/network/resource checks).
Otherwise:
    Stopping the node strips Q of majority; DO NOT treat this as
    a "single node loss keeps queue HA" test.
```

Crucially, **online** means Raft members are **mutually reachable and healthy**, not merely OS processes staying up. Network partitions can split majority/minority while all three containers show `Running`.

### Illustrative Topology Diagram

```mermaid
flowchart TB
    SOURCE[("Producer outbox / event IDs")] --> EX["qa.events exchange"]
    EX --> Q[("qa.orders.qq / quorum 3 members")]
    subgraph CLUSTER["Lab RabbitMQ cluster"]
        A["Node A / queue leader"]
        B["Node B / follower"]
        C["Node C / follower"]
        A <-->|"Raft log"| B
        A <-->|"Raft log"| C
    end
    Q -.-> A
    Q -.-> B
    Q -.-> C
    Q --> CON["Consumer manual ACK"]
    CON --> DB[("Business DB + processed-event ledger")]
    DB --> AUDIT["Reconciliation: expected IDs vs applied IDs"]
    SOURCE --> AUDIT
```

Conceptually these are two layers: one logical queue **replicated across A/B/C**, rather than a standalone queue sitting outside the cluster. Both producers and consumers can connect through non-leader nodes while RabbitMQ forwards operations internally to the leader.

## 4. Repeatable Test Plan

Write a **test manifest** before running any fault tools:

| Field | Lab example | Reason |
| --- | --- | --- |
| Environment | `rmq-quorum-chaos-lab` | Never mistake for production |
| RabbitMQ release | Pinned patch release noted at runtime | Align CLI and semantics |
| Node names | `rabbit@rmq-a`, `rabbit@rmq-b`, `rabbit@rmq-c` | Stop exact intended node |
| Vhost | `/qa-quorum` | Isolate test data |
| Queue | `qa.orders.qq`, quorum, group size 3 | Lock fault-injection target |
| Exchange/routing | `qa.events` / `orders.created` | Ensure zero unintended drops |
| Publisher | Java Client or Spring AMQP, confirms + returns | Acceptance proof |
| Consumer | Manual ACK after DB commit | Completion proof |
| Event cohort | `runId` + 1,000 event IDs | Reconcile independent of queue depth |
| Fault target | Current leader or follower verified **right before injection** | Never guess stale roles |
| Fault mode | Graceful stop / abrupt crash / network partition | Isolate mechanism |
| Stop condition | Unexpected majority loss, confirm latency spike, data anomaly | Abort before damage spreads |
| Recovery owner | Operator authorized to restart nodes and check Raft state | Clear accountability |
| Allowed recovery | Restart the **exact** stopped node, restore network | Never wipe/delete queues to turn UI green |
| Observation window | From baseline until after outbox and consumers finish draining | Avoid premature verdicts |

### Define Acceptance Criteria Before Running

Illustrative lab targets (**not generic RabbitMQ SLOs**):

| Criterion | Test target |
| --- | --- |
| 1,000 unique committed producer event IDs | Exactly 1,000 IDs in source |
| Lost business obligations | **0** post-recovery and reconciliation |
| Duplicate business side effects | **0** despite duplicate deliveries |
| Publisher `UNKNOWN` events | Allowed >0 mid-fault; **100% must resolve** |
| Queue retains majority in 1-node fault tests | **Yes** |
| Queue halts minority writes in dedicated minority test | **Yes** |
| RTO from fault injection to resumed business processing | Within pre-declared lab target |
| Zero destructive wipes against real customer data | **Mandatory** |

**Never test quorum loss by stopping two nodes in production.** This lesson includes a minority scenario strictly for learning Raft in a dedicated lab where the operator controls full recovery.

## 5. Timestamps and Telemetry Required

Every **test run** needs a unique `runId` tracking key milestones:

```text
T0   Healthy baseline: leader/members, connections, queue depth
T1   Start producer cohort (durable outbox)
T2   Start/verify consumer processing
T3   Fault injected: stop one follower or leader
T4   Failure detected / initial UNKNOWN confirms
T5   New leader elected (when needed and majority remains)
T6   Producers and consumers reconnect or recover
T7   Source publishers finish confirming/reconciling all event IDs
T8   Consumer DB settles terminal outcome for all expected event IDs
T9   Stopped node restarted and followers catch up
T10  Collect evidence; clean up isolated lab resources
```

If `T4` and `T5` are hard to pinpoint, record **log/metric observations with clock sources and error margins**—never invent numbers. Across multi-host T3/T5 timelines, **sync clocks via NTP** so skewed clocks do not make elections look backwards in time.

### Dual Perspective: Publisher and Consumer

```mermaid
sequenceDiagram
    participant O as Producer outbox
    participant A as Queue leader A
    participant B as Follower B
    participant C as Follower C
    participant S as Idempotent subscriber
    O->>A: Publish E600, mandatory + confirms
    A->>B: Append/replicate E600
    Note over A: Operator stops A before confirm reaches client
    A--xO: Confirm may get lost
    Note over B,C: B+C hold 2/3, elect new leader
    O->>B: Retry E600 same eventId (new attempt)
    B->>C: Raft append/replicate
    B-->>O: Publisher confirm ACK
    B->>S: Deliver E600 / possible duplicate
    S->>S: DB commit if eventId unprocessed
    S-->>B: Consumer basic.ack after commit
```

Lacking confirm, you can neither declare the first E600 attempt **definitely committed** nor **definitely dropped**—that is **`UNKNOWN`**. Even once retries confirm cleanly, downstream must deduplicate by `eventId`.

## 6. Lab Environment Setup and Baseline Evidence

This assumes a **pre-provisioned lab cluster** using RabbitMQ Cluster Operator, VMs, or containers with dedicated persistent volumes. Cluster joining, Erlang cookies, DNS, credentials, TLS, and admin access follow your environment rules; **three standalone brokers sharing identical queue names do not form a cluster**.

### Minimum Prerequisites

| Component | Lab requirement |
| --- | --- |
| RabbitMQ | Three healthy nodes in **the same cluster**; exact patch release logged in manifest |
| Failure domains | Nodes hold separate volumes, avoiding shared process/volume conflicts |
| Queue | Quorum type, **3 live members**, online leader |
| Publisher | Multi-endpoint failover support; confirms, returns, persistent delivery |
| Consumer | Manual ACK **after** DB transaction, ID dedup |
| Source ledger | Database/outbox holding all expected event IDs |
| Sink ledger | Separate DB or app schema with unique constraint on `eventId` |
| Fault control | Permission to stop/restart **lab nodes** only, never production |
| Observability | RabbitMQ CLI/Management, logs, producer/consumer metrics |
| Recovery | Lab snapshot/backup, named owner, verified restart capability |

Running all three containers on one **laptop** and disk proves survival against **stopping one RabbitMQ process/container**, **never whole-host, storage-zone, or AZ failures**. State that boundary in reports.

### Read-Only RabbitMQ CLI Preflight

```bash
# Run on a lab node or via RabbitMQ CLI targeting the right lab node;
# substitute environment-specific vhost/queue/node names.
rabbitmqctl cluster_status
rabbitmq-diagnostics status

# Check type, members, leader, and online replica counts.
rabbitmq-queues quorum_status --vhost /qa-quorum "qa.orders.qq"
rabbitmqctl list_queues -p /qa-quorum \
  name type leader members online \
  messages_ready messages_unacknowledged

# Check whether stopping the host running this command costs
# any quorum queue/stream its majority.
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

RabbitMQ versions differ slightly on `--vhost` flags, `leader/members/online` columns, and member formatting. Consult `rabbitmq-queues help quorum_status` and `rabbitmqctl help list_queues` **against your running broker** if errors occur; never mistake a failed CLI check for a healthy queue. Commands above are read-only.

**Run the quorum-critical check targeting the node you plan to stop.** Running it on A before stopping C proves nothing about C.

### Before Every Fault Injection

1. Confirm **isolated lab context**, right cluster, vhost, and synthetic-only payloads.
2. List every impacted quorum queue; one node hosts **many queues** with distinct member sets.
3. Read `quorum_status` **right before stopping**: leadership may have shifted earlier.
4. For every queue, compute `onlineMembersAfterStop` vs. `majority` rather than counting cluster nodes.
5. Verify no node is already down, partitioned, lagging irreversibly, or under dangerous alarms.
6. Lock cohort `runId`, expected `eventId` total, baseline DB snapshots/checksums, and producer attempt logs.
7. Set explicit abort conditions and time limits with instant rollback/restart ready.
8. Confirm clients target multiple endpoints and avoid infinite hot retry loops.

### Prevent Running Tests on Production by Mistake

In Docker examples, container names look like `lab-rmq-a`, `lab-rmq-b`, `lab-rmq-c`. **Never** source production node names from shared environment scripts without echoing and confirming targets explicitly beforehand. Node-stop commands live strictly under **lab-only fault injection**, never inside production workflows.

## 7. Declaring Test Topology

On a **ready three-node** lab cluster:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;

import java.util.Map;

public final class QuorumSafetyLabTopology {
    public static void declare(Channel ch) throws java.io.IOException {
        ch.exchangeDeclare(
                "qa.events", BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(
                "qa.dead", BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare("qa.dead.qq", true, false, false,
                Map.of("x-queue-type", "quorum"));
        ch.queueBind("qa.dead.qq", "qa.dead", "failed");

        ch.queueDeclare("qa.orders.qq", true, false, false,
                Map.of(
                        "x-queue-type", "quorum",
                        "x-quorum-initial-group-size", 3,
                        "x-dead-letter-exchange", "qa.dead",
                        "x-dead-letter-routing-key", "failed"));
        ch.queueBind(
                "qa.orders.qq", "qa.events", "orders.created");
    }
}
```

**Notes:**

- `durable=true`, `x-queue-type=quorum`, and initial group size take effect only on **new queue creation**. Redeclaring an existing classic queue fails with `PRECONDITION_FAILED`.
- `x-quorum-initial-group-size=3` does not guarantee three live replicas if the cluster lacked nodes at declaration time—verify via `quorum_status`.
- The DLX here tests negative-ACK branches; **default dead-lettering is at-most-once**, never a guarantee every rejected item enters `qa.dead.qq`. Main safety tests should use **valid payloads and avoid TTL/overflow/delete/purge** so policy drops never muddy results.
- For production, vet [quorum at-least-once dead-lettering](https://www.rabbitmq.com/docs/quorum-queues) prerequisites (`dead-letter-strategy`, `overflow`, target health) rather than blindly toggling live policies.
- `qa.dead.qq` has its own group size and placement; inspect **DLQ membership too**, not just the work queue.

### Never Treat Queue Depth as Source of Truth

A queue can show `messages_ready=0` when:

- Consumers validly processed and ACKed all items.
- Consumers hold deliveries **unacknowledged**.
- Messages expired by TTL, dead-lettered/dropped, purged, or deleted outside contract.
- `UNKNOWN` events never reached the broker.
- Fast consumers/replays fluctuate Ready between scrapes.

Reconcile truth strictly through **ID ledgers and business transactions**.

## 8. Design the Reconciliation Ledger Before Fault Injection

Reconciling by unique IDs decouples correctness from physical delivery counts under **at-least-once** duplicates:

```text
P = set of (runId, eventId) COMMITTED to source outbox
A = set of eventIds with >=1 confirmed + routed publish attempt
U = set of eventIds with unresolved UNKNOWN publish attempts
B = set of eventIds with committed business effect in subscriber DB
Q = set of eventIds durably quarantined with owner/replay path

End-of-test invariant after drain completes:
  Every eventId in P belongs to B or Q (per lab contract).
  Business side effects per (subscriber, eventId) <= 1.
  Zero eventIds marked CONFIRMED solely from timeout/UNKNOWN.
  Zero eventIds vanished from P on producer crash.
```

Note `A` is incomplete mid-failure: a message might have **committed on the quorum queue** without delivering its confirm. After retry it lands in `B` even though attempt 1 read `UNKNOWN`. **Never treat `P - A` as direct proof of lost messages**.

### Lab PostgreSQL Schema

```sql
CREATE TABLE lab_source_events (
    run_id         UUID NOT NULL,
    event_id       UUID NOT NULL,
    payload_hash   TEXT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    publish_state  TEXT NOT NULL DEFAULT 'PENDING',
    PRIMARY KEY (run_id, event_id)
);

CREATE TABLE lab_publish_attempts (
    attempt_id       UUID PRIMARY KEY,
    run_id           UUID NOT NULL,
    event_id         UUID NOT NULL,
    attempt_number   INTEGER NOT NULL,
    result           TEXT NOT NULL, -- ACK, NACK, RETURNED, UNKNOWN
    started_at       TIMESTAMPTZ NOT NULL,
    completed_at     TIMESTAMPTZ,
    node_endpoint    TEXT,
    error_class      TEXT,
    UNIQUE (run_id, event_id, attempt_number)
);

CREATE TABLE lab_processed_events (
    subscriber       TEXT NOT NULL,
    run_id           UUID NOT NULL,
    event_id         UUID NOT NULL,
    payload_hash     TEXT NOT NULL,
    processed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, run_id, event_id)
);

CREATE TABLE lab_business_effects (
    subscriber       TEXT NOT NULL,
    run_id           UUID NOT NULL,
    event_id         UUID NOT NULL,
    effect_counter   INTEGER NOT NULL,
    committed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, run_id, event_id)
);
```

This schema illustrates a **test PostgreSQL setup**, not a production payments ledger. `payload_hash` can hash canonicalized JSON or raw bytes consistently across producer and consumer. Avoid placing tokens or sensitive inputs in test data.

**Crucial rule:** the test cohort (e.g., 1,000 events) must **commit into the source table upfront** or inside the same transaction as outbox creation. If a producer crashes before writing the source row, that item never entered `P` and cannot count as a lost committed obligation.

### SQL Finding Unprocessed Event IDs

```sql
-- :run_id bound via JDBC/prepared statement (never string concatenation).
SELECT src.event_id, src.publish_state, src.created_at
FROM lab_source_events AS src
LEFT JOIN lab_processed_events AS dst
  ON dst.run_id = src.run_id
 AND dst.event_id = src.event_id
 AND dst.subscriber = 'order-projection'
WHERE src.run_id = :run_id
  AND dst.event_id IS NULL
ORDER BY src.created_at, src.event_id;
```

An empty result **after consumers drain** with zero quarantines demonstrates complete cohort processing. If 10 IDs appear while the queue lacks quorum, that shows **unfinished work**, not permanent loss—prove loss only after auditing outbox, pending retries/DLQ, queue lifecycle, logs, retention, and recovery timelines.

### SQL Checking Side-Effect Multiplicity

```sql
-- With PRIMARY KEY (subscriber,runId,eventId) on lab_business_effects,
-- max one row exists per event, yet verify effect_counter never incremented twice.
SELECT event_id, effect_counter
FROM lab_business_effects
WHERE run_id = :run_id
  AND subscriber = 'order-projection'
  AND effect_counter <> 1;

SELECT count(*) AS expected
FROM lab_source_events
WHERE run_id = :run_id;

SELECT count(*) AS applied
FROM lab_processed_events
WHERE run_id = :run_id
  AND subscriber = 'order-projection';
```

**DB tables do not guard external side effects** (emails, HTTP payment calls). To test external APIs, pair a **mock downstream enforcing idempotency keys** and its own ledger; never hit real payment/SMS providers during fault injection.

## 9. Matrix of Isolated Scenarios to Execute

| Test | Injection | Queue majority (Q=3) | Expected RabbitMQ behavior | Expected app behavior |
| --- | --- | --- | --- | --- |
| T0 | None | 3/3 | Stable baseline | Full cohort applied, 0 duplicates |
| T1 | **Graceful stop follower** | 2/3 | Leader stays, queue continues | Confirms proceed, consumers progress |
| T2 | **Graceful stop leader** | 2/3 | Raft election/transfer; brief pause | Retry `UNKNOWN`, reconnect, idempotency |
| T3 | **Abrupt leader crash** (lab) | 2/3 | Election/catch-up; timings differ from graceful | Ledger handles `UNKNOWN`, 0 lost obligations |
| T4 | **Client-connected node stops** while leader stays elsewhere | 2/3 | Queue remains healthy | Verifies client TCP recovery |
| T5 | **Second member stops** (isolated lab) | 1/3 | No majority; stops new commits safely | Outbox holds pending; never ACK blindly |
| T6 | **2+1 partition** (isolated lab) | 2-side keeps quorum | Majority elects leader; minority blocked | Route clients cleanly; reconcile |
| T7 | **Restore follower** | 3/3 after catch-up | Replicas re-sync | Ready to conclude maintenance window |
| T8 | **Kill consumer post-DB commit before ACK** | Quorum healthy | Broker redelivers | Business side effect runs once |

**T1–T8 are independent runs separated by full recovery/reset**, never a single reckless chain killing node after node. Never inject a new fault while a queue remains degraded from the prior test.

## 10. T1 — Controlled Stop of a Follower

**Precondition right before test:** queue `qa.orders.qq` has 3/3 members A/B/C online, leader A, followers B/C. Operator selects **C as follower** strictly after inspecting live `quorum_status`, **never blindly by hostname**.

### Before Stopping

1. Check whether C hosts or **leads any other critical quorum queues** (follower on Q can still be leader elsewhere).
2. Confirm stopping C preserves majority across **every quorum queue in scope**.
3. Run a 100-event synthetic baseline capturing confirm p95/p99 and completion.
4. Start the 1,000-event cohort backed by persistent outbox retries.
5. Verify **zero concurrent stops on A or B**.

### Stop C — Strictly on an Isolated Lab Container

```bash
# Only after verifying this container is follower C of the test queue.
# Never run against production nodes.
docker stop --time=20 lab-rmq-c

# Inspect leader, followers, and online members from a live node:
docker exec lab-rmq-a rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq
docker exec lab-rmq-a rabbitmqctl cluster_status
```

`docker stop` sends a graceful shutdown signal rather than simulating sudden disk destruction. Where Systemd/Kubernetes/Operators manage brokers, invoke the **lab's** corresponding maintenance mechanism rather than mixing Docker commands into production runbooks.

### What to Observe

- A usually stays leader; **losing follower C triggers no mandatory election**.
- A+B=2/3 preserves majority, letting publishers confirm normally if healthy.
- Redundancy margin is now 0; losing A or B next breaks quorum.
- Publishers or consumers connected originally to C **still lose TCP connections** and must reconnect even though leader A remained up.
- Latency/throughput can shift due to replication/flow control—fewer online replicas is not automatically faster.

### Recovery and Verification

```bash
# In the lab cluster, restart the exact stopped node.
docker start lab-rmq-c

# Once rejoined:
docker exec lab-rmq-a rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq
docker exec lab-rmq-a rabbitmqctl cluster_status
```

**Never end the test merely because the container shows `Running`.** Verify C is online in **queue membership** and caught up to restore failure margin, clients reconnected, and `P` reconciles cleanly against `B/Q`.

### PASS Criteria for T1

1. Queue preserved majority while C stayed stopped.
2. Zero source-committed obligations lost beyond reconciliation.
3. Consumers triggered zero duplicate business effects when connections to C dropped.
4. Once C recovered, membership/replication normalized without force-resetting anything.

**If leadership shifted off A unexpectedly mid-test**, document why; it is no longer a clean "follower-only stop keeping leadership fixed" trial.

## 11. T2 — Stopping the Leader and Measuring Re-Election

**Mandatory preconditions:** Q(A/B/C)=3/3 online, A truly holds leadership, B/C healthy. Re-run `quorum_status` **right before fault injection** in case leadership migrated earlier.

### Graceful Stop vs. Maintenance Drain

Keep two cases clearly distinct:

- **Graceful stop without proactive drain:** leadership is lost abruptly to peers, forcing followers to detect absence and hold an election—measuring unplanned process-stop downtime.
- **Planned maintenance with `rabbitmq-upgrade drain`:** RabbitMQ proactively shifts leaders away and blocks new connections/leadership **before** shutting down—testing **planned disruption minimization**, not sudden leader loss.

If your goal is testing **unexpected leader election**, **skip `drain` beforehand**, or drain will evacuate leadership off A before you ever stop it.

### Stopping the Leader in Lab

```bash
# Lab only, after verifying A currently leads the queue.
docker stop --time=20 lab-rmq-a

# Query a surviving node; never run CLI against stopped A.
docker exec lab-rmq-b rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq
docker exec lab-rmq-b rabbitmqctl cluster_status
```

### Expectations

1. While the leader is gone, in-flight publishes lack immediate confirmation.
2. B/C=2/3 majority elects **either B or C**—never guarantee which one wins upfront.
3. Publishers and consumers reconnect or pause until queue operations resume; record real timestamps/gaps.
4. Events carrying **valid confirm ACKs** are not lost merely because A stopped while Raft majority and storage remain healthy.
5. In-flight events without confirm ACKs might have committed or not: flag **`UNKNOWN`** and retry **the same `eventId`** from outbox.
6. Consumer ACKs lost mid-transition trigger redeliveries; processed-event ledgers prevent duplicate side effects.

### Restarting the Old Leader

```bash
docker start lab-rmq-a
docker exec lab-rmq-b rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq
```

**Do not expect A to reclaim leadership automatically.** The active Raft term keeps B or C as leader while A rejoins as a follower. Success means healthy membership, resumed traffic, and reconciled IDs—not forcing leadership back to A.

### Measuring Recovery Time

```text
faultInjectedAt = timestamp leader stop took effect
firstSuccessfulConfirmedAt = timestamp producer saw valid confirm ACK again
firstBusinessAppliedAt = timestamp subscriber committed first post-fault event

publisherRecovery = firstSuccessfulConfirmedAt - faultInjectedAt
businessRecovery  = firstBusinessAppliedAt - faultInjectedAt
```

**These two numbers differ.** Publishers can recover while consumers lag or downstream DBs stall. Report p95/p99 confirms, `UNKNOWN` counts, and total T3→cohort-drain duration, never merely "election took X ms."

## 12. T3 — Simulating an Abrupt Leader Crash

To test ungraceful failure separate from graceful shutdown, **strictly inside an isolated lab**, terminate the process without drain/cleanup opportunity:

```bash
# STRICTLY LAB CLUSTER ONLY on verified leader node.
# Send SIGKILL for instant process/container termination.
docker kill --signal=SIGKILL lab-rmq-a

# Inspect queue from a surviving node:
docker exec lab-rmq-b rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq

# Once evidence is collected, restart the same container:
docker start lab-rmq-a
```

This tests a **process/container crash**—not disk loss, volume corruption, full-AZ failure, or network drop. Test those failure modes separately if required by your SLA.

### Why Crash Testing Matters

`docker stop` lets the process flush and close cleanly; `docker kill --signal=SIGKILL` cuts it off mid-instruction. Observable differences appear in:

- Time until peer failure detectors notice the vanished leader.
- In-flight publish attempts and lost confirmations.
- Abruptly severed consumer TCP sockets/channels.
- Raft log replay upon restarting the crashed node.
- Catch-up time required before A restores full redundancy.

**Never declare "1 packet lost" or "0 loss" solely from app stdout logs.** Cross-reference publisher confirms, outbox ledgers, subscriber DBs, queue lifecycle, and TTL/DLX policies.

### Forbidden Post-Crash Actions

- Never delete A's Docker volume for a "clean restart"—that turns it into a different **data-loss test**.
- Never delete/redeclare the queue to clear dashboards quickly.
- Never run `force_boot`/`reset`/`forget_cluster_node` while legitimate members remain recoverable.
- Never inject a second crash before B/C stabilize and A finishes catching up.

## 13. T4 — Stopping a Client-Connected Node While Queue Leadership Stays Up

Connect the producer initially to **follower C** while leader A runs safely elsewhere, then stop C:

```text
T0: Producer TCP -> C, queue Q leader on A
T1: Producer sends E100..E200 via C
T2: C dies; producer TCP drops
T3: Queue Q retains A+B majority; A stays leader
T4: Producer reconnects via A or B
T5: Outstanding attempts through C may go UNKNOWN;
    retry same event ID from outbox
```

This proves: **a healthy Raft queue does not guarantee healthy client sockets**. Testing only "leader A down" misses producers accidentally hardcoded to `rmq-c:5672` lacking multi-node recovery.

### Questions to Answer

- Do Java Client / Spring AMQP configs provide **multiple endpoints** or an HA service endpoint?
- Do DNS/load balancers steer new connections away from dead C?
- Are client automatic recovery and retry backoff enabled?
- Does the app avoid misclassifying `UNKNOWN` confirms as definitive NACKs?
- Do consumer connections recovering off C re-register subscriptions and manual ACK modes cleanly?
- Post-recovery, does the processed-event ledger block all duplicates?

## 14. T5 — Majority Loss: Testing Minority Safety Behavior

This test runs **strictly on an isolated fault-injection cluster**, never as an HA check permitted in production.

Suppose Q holds members A/B/C=3, majority=2:

```mermaid
flowchart LR
    A["A stopped"] -.-> Q[("Quorum queue Q")]
    B["B stopped"] -.-> Q
    C["C still up: 1/3"] --> Q
    Q --> REJECT["Lacks majority to commit state changes"]
    OUTBOX[("Producer outbox holds pending")] --> BACKOFF["Rate-limited retry after quorum restores"]
    BACKOFF --> Q
```

### Isolated Lab Procedure

1. Capture baseline with A/B/C online and a small reconciled cohort.
2. Stop A and verify B+C=2/3 retains majority.
3. **Run quorum-critical check** on B before stopping B: confirm it flags **unsafe** for Q.
4. Strictly within an **authorized minority chaos scenario**, stop B as well; C remains 1/3.
5. Send a small **synthetic** batch via C and observe timeouts / lack of valid confirm ACKs during testing; **avoid hot retry loops**.
6. Verify Q refuses to safely confirm new state changes without majority.
7. Restart one original member holding intact data, restoring 2/3, and await election/catch-up.
8. Let the producer retry unconfirmed events using identical event IDs.
9. Reconcile producer/consumer ledgers confirming zero conflicting committed histories.
10. Restart the final member and verify 3/3 health before closing.

**Never report "quorum queue lacked availability here" as a bug.** Refusing writes without majority is Raft's **intentional safety behavior**. What you validate is **whether the application retains all business obligations and recovers once majority returns**.

### Send States Under Missing Quorum

Never mark every timeout as "definitely FAILED": attempts dispatched right before majority vanished may have committed or not (`UNKNOWN`). At 1/3, a live TCP connection to C proves nothing about commits. Recover via outbox retries + idempotency.

### Stop at Pre-Declared Limits

Once quorum drops, do not blast 10,000 req/s just to watch timeouts. Fire a small bounded synthetic probe, log failure behavior, and **prioritize restoring majority**. Huge unconfirmed piles only complicate reconciliation without proving anything extra about safety.

## 15. T6 — 2+1 Network Partition

Unlike process stops, during a network partition A, B, and C stay running yet **cannot exchange Raft packets**.

```text
Quorum queue: A/B/C, majority=2
Partition I:  A      (1/3, minority)
Partition II: B + C  (2/3, majority)

A: keeps AMQP ports and TCP sockets open,
   yet cannot safely continue committing Q.

B/C: communicate with majority, elect a leader,
     and continue serving Q.
```

To simulate, use **reversible chaos networking tooling** or isolated lab network namespaces filtering traffic solely between lab RabbitMQ nodes. Never deploy firewall/route drops on production or shared networks just to watch Raft split.

### Pass Criteria

- Only the majority side commits queue state transitions via consensus.
- Minority side never independently confirms conflicting message histories.
- Clients reconnect onto majority nodes once endpoints steer them cleanly.
- Once networking heals, queue membership, leadership, and logs re-converge.
- Events hitting the partition window record `UNKNOWN` and reconcile properly.

**Document scope limits:** when all nodes sit on one virtual network/host, synthetic firewall rules validate partition rules only—not real AZ outages, WAN links, or BGP flaps.

## 16. Planned Maintenance Differs from Fault Injection

When **upgrading nodes sequentially** rather than testing crash elections, prefer graceful disruption-minimizing tooling:

```bash
# Check quorum health on the node entering maintenance:
rabbitmq-diagnostics check_if_node_is_quorum_critical
rabbitmqctl cluster_status

# Only once maintenance is approved and health checks PASS:
rabbitmq-upgrade drain

# After drain, stop/upgrade/restart the node per infra runbook;
# never mistake "drain" for "the node already stopped."

# If cancelling maintenance before restarting, consult:
rabbitmq-upgrade revive
```

`rabbitmq-upgrade drain` is a **planned maintenance operation**: it blocks new client connections, sheds existing ones, migrates queue leaders off the node where feasible, and blocks re-election onto the node per release mechanics. It adds zero replicas and **cannot rescue queues already lacking quorum**.

### Why Check Between Every Single Node?

```text
Pre-upgrade:
  Q: A+B+C healthy, majority=2

After A stops:
  Q: B+C=2/3 -> queue runs with zero fault margin left

When A first reads "Running" yet its replica still catches up,
  do NOT assume B is safe to stop.

Plan maintenance on B strictly AFTER A restores
  membership and replication health.
```

Some releases provide `rabbitmq-upgrade await_online_quorum_plus_one` to block until safe margin returns; check help/docs for your release. **Never override non-zero exit codes from quorum-critical checks** merely to keep CI/CD pipelines moving.

## 17. Java Client: Producer Probe with Publisher Confirms and `UNKNOWN`

For fault testing, producers must persist each `eventId` in a source outbox/registry **before publishing**, tracking attempt state, endpoint, and timestamps per attempt. Never loop `publish(UUID.randomUUID())` as a "retry"—rotating IDs destroys reconciliation.

### Defining One Publish Attempt's Outcome

```java
public enum PublishResult {
    CONFIRMED_AND_ROUTED,
    NACKED,
    RETURNED,
    UNKNOWN
}
```

**Reconnecting never transforms a prior `UNKNOWN` outcome into `NACK`.** Since the message may already have committed before confirms dropped, correctness demands **retrying the same `eventId` from an outbox into idempotent consumers**.

### Program Sending One Synthetic Event (Java 17+)

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ReturnListener;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumFailoverPublisherProbe {
    public enum Result {
        CONFIRMED_AND_ROUTED, NACKED, RETURNED, UNKNOWN
    }

    public record Event(UUID runId, UUID eventId, byte[] payload) {}

    public static Result sendOne(Channel channel, Event event) {
        // LAB CONTRACT: strictly 1 outstanding publish per channel.
        // Never share this channel concurrently across threads.
        AtomicBoolean returned = new AtomicBoolean(false);
        ReturnListener returnListener =
                (code, reason, exchange, key, properties, bytes) ->
                        returned.set(true);

        channel.addReturnListener(returnListener);
        try {
            channel.confirmSelect();
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(event.eventId().toString())
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2) // Persistent
                            .headers(Map.of(
                                    "runId", event.runId().toString()))
                            .build();

            channel.basicPublish(
                    "qa.events",
                    "orders.created",
                    true, // mandatory: detect unroutable.
                    properties,
                    event.payload());

            boolean ack = channel.waitForConfirms(10_000L);
            if (returned.get()) {
                return Result.RETURNED;
            }
            return ack ? Result.CONFIRMED_AND_ROUTED
                       : Result.NACKED;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return Result.UNKNOWN;
        } catch (IOException | TimeoutException failure) {
            // Broker may have committed even though confirm was lost.
            return Result.UNKNOWN;
        } finally {
            channel.removeReturnListener(returnListener);
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setRequestedHeartbeat(20);
        factory.setConnectionTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        List<Address> endpoints = List.of(
                new Address("lab-rmq-a", 5672),
                new Address("lab-rmq-b", 5672),
                new Address("lab-rmq-c", 5672));

        // LAB ONLY: real cohorts must originate from committed outbox rows,
        // never fresh random IDs generated on each retry.
        UUID runId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        byte[] body = ("{\"eventId\":\"" + eventId
                + "\",\"runId\":\"" + runId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        // Production: persist (runId,eventId,hash,payload) in DB first!
        Event event = new Event(runId, eventId, body);

        try (Connection connection = factory.newConnection(endpoints);
             Channel channel = connection.createChannel()) {
            Result result = sendOne(channel, event);
            System.out.println("eventId=" + eventId
                    + ", outcome=" + result);
            // Production: record result in durable attempts table;
            // on UNKNOWN retry same eventId after reconnection.
        }
    }
}
```

This snippet deliberately sends **one message on the channel** so the `AtomicBoolean` return flag cannot miscorrelate. High-throughput async publishers must correlate **publish sequence number ↔ event ID ↔ returns/multiple confirm flags**, never one global return boolean.

### Limits of the Java Probe

- `main` only **demonstrates the publish API**; it does not install RabbitMQ, persist outboxes, or drive restart retries.
- Never share a `confirmSelect()` channel across multiple publishing threads.
- `mandatory=true` detects exchanges matching **zero queues** at publish time; it never proves routing hit **the exact right business queue** if a stray binding matches.
- `waitForConfirms` reflects **broker publish settlement**, not consumer DB commit.
- Brokers dispatch `basic.return` before the matching publisher confirm on unroutable publishes; handle callback ordering and per-channel correlation cleanly.
- Exceptions thrown before bytes hit the wire differ from post-send failures; for any attempt that may have left the client, **treat exceptions conservatively as `UNKNOWN`**.
- Hostnames and ports are **lab placeholders**. TLS setups require hostname verification, trusted certificates, and credentials from secret managers.

### Executing the 1,000-ID Cohort Properly

A proper test relay should:

1. Commit `runId` and all 1,000 source events into the DB in controlled transactions.
2. Select pending events lacking terminal publish states and send across configured channels/lanes.
3. Insert one `lab_publish_attempts` record per attempt; if writing attempt state fails, keep the source pending for reconciliation.
4. On `CONFIRMED_AND_ROUTED` → update source publish state once recorded cleanly in DB.
5. On `NACKED`/`RETURNED` → never mark confirmed; fix topology/capacity and retry within budget.
6. On `UNKNOWN` → **preserve source row**; post-reconnect, retry **exact same event ID and payload hash** (possibly adding a duplicate physical message).
7. Rate-limit replays to avoid hammering recovering queues.
8. Wait until the consumer ledger resolves the full source cohort before tallying loss or duplicates.

If a test relay resending `UNKNOWN` events injects **some duplicate deliveries**, RabbitMQ is functioning normally. **Duplicate business effects must stay 0** thanks to idempotent consumers.

## 18. Java Client: Consumer Manual ACK After Commit

Here `IdempotentProbeStore` must deliver **all-or-nothing** semantics:

```java
public interface IdempotentProbeStore {
    /**
     * Single transaction inside subscriber DB:
     * - If (subscriber,runId,eventId) absent:
     *   insert processed_event + business effect.
     * - If present: verify payload hash matches and no-op.
     * Return strictly after DB transaction COMMITS.
     */
    void applyCommitted(
            String subscriber, String runId,
            String eventId, byte[] payload) throws Exception;
}
```

Consumer:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

public final class QuorumProbeConsumer {
    public static void subscribe(
            Channel channel,
            IdempotentProbeStore store) throws java.io.IOException {

        // Prefetch caps unacked deliveries, NOT a retry delay.
        channel.basicQos(1);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();
            Object runIdValue = delivery.getProperties().getHeaders()
                    .get("runId");
            String runId = String.valueOf(runIdValue);

            if (eventId == null || runIdValue == null) {
                // Poison payload; DLX must be provisioned
                // and tested before using reject(requeue=false).
                channel.basicReject(tag, false);
                return;
            }

            try {
                store.applyCommitted(
                        "order-projection", runId,
                        eventId, delivery.getBody());
            } catch (Exception databaseFailure) {
                // Never ACK a failed DB transaction.
                // Pause this consumer; supervisor must close/recreate
                // channel and apply bounded recovery.
                channel.basicCancel(consumerTag);
                System.err.println(
                        "Paused on DB failure, eventId=" + eventId);
                return; // Delivery remains unacked until recovery.
            }

            // ACK outside business catch: an ACK failing after COMMIT
            // has UNKNOWN outcome. Never follow it with blind NACK.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
                "qa.orders.qq", false, callback, ignored -> {});
    }
}
```

**This demonstrates the ACK boundary only, not complete recovery plumbing.** Canceling via `basicCancel` on DB outage still requires a **supervisor to close/recreate the channel or recover per policy** so unacked messages eventually redeliver—never abandon unacked channels indefinitely. Monitor both `messages_unacknowledged` and message age.

For permanent payload errors, `basicReject(...,false)` is safe only once a DLX/quarantine target is **provisioned and tested** (remember default DLX can be at-most-once). Without a vetted DLX, pause or write durable quarantine records instead of silently dropping messages.

### Consumers Can See Duplicates Even When Queues Lose Nothing

```text
T0  Broker delivers E30 to consumer.
T1  Consumer commits business effect E30 in DB.
T2  Consumer sends basic.ack(E30).
T3  Connection closes during leader/client-node failure.
T4  ACK outcome unknown; RabbitMQ redelivers E30.
T5  Consumer checks processed_events(eventId=E30).
T6  Already applied -> no-op transaction -> ACKs new delivery.

Business effect count(E30) = 1, even if deliveries(E30) >= 2.
```

Never reuse an old delivery tag on a fresh channel after reconnecting. Delivery tags belong strictly to the current channel; always ACK the **live delivery tag** and reconcile business work via `eventId`.

## 19. PostgreSQL: Transaction Guarding Against Double Side Effects

A clean lab pattern keeps **a shared unique constraint across the processed ledger and business effect inside one DB transaction**:

```sql
BEGIN;

-- Parameterized statement; :subscriber/:run_id/:event_id/:hash
-- bound safely by application code, never concatenated.
INSERT INTO lab_processed_events (
    subscriber, run_id, event_id, payload_hash)
VALUES (:subscriber, :run_id, :event_id, :hash)
ON CONFLICT (subscriber,run_id,event_id) DO NOTHING;

-- Strictly if INSERT returned 1 row:
INSERT INTO lab_business_effects (
    subscriber, run_id, event_id, effect_counter)
VALUES (:subscriber, :run_id, :event_id, 1);

-- If INSERT inserted 0 rows: check payload_hash matches existing row
-- and existing business state; DO NOT apply side effect again.

COMMIT;
```

In Java/Spring code, check the **inserted row count** rather than unconditionally executing side effects after `ON CONFLICT`. If an identical `eventId` carries a different `payload_hash`, flag an integrity quarantine alert instead of quietly ignoring it.

### Why Share One Transaction?

If an app commits `processed_events` first and crashes **before** committing the business effect in a second transaction, redeliveries skip it as "already seen," dropping real business work. Both writes must **commit or roll back together**.

In real systems, if side effects invoke external HTTP gateways or emails, DB unique keys alone **cannot prevent double HTTP calls**. Use provider-accepted idempotency keys or a consumer outbox + reconciliation loop.

## 20. Spring AMQP: Application Configuration for Failover Testing

A Spring Boot application configures multiple broker endpoints, correlated confirms/returns, and manual acknowledgement. Verify exact keys on your Spring Boot / Spring AMQP release before copying:

```yaml
spring:
  rabbitmq:
    addresses: lab-rmq-a:5672,lab-rmq-b:5672,lab-rmq-c:5672
    requested-heartbeat: 20s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
```

**Key details:**

- `addresses` lists candidate RabbitMQ endpoints for failover connections—it does not open **parallel connections to every node at once** or pick queue leaders.
- If Spring connects to node C and C dies, the client opens a new connection while queue Q stays up via A+B.
- `publisher-confirm-type: correlated` correlates confirms back to publish attempts.
- `publisher-returns` + `mandatory` catches unroutable publishes.
- `acknowledge-mode: manual` puts ACK/NACK directly in listener code. **Spring `AUTO` does not mean AMQP `autoAck=true`**.
- `prefetch=1` bounds unacked items per consumer; it brings **no** exactly-once or retry-delay guarantees.
- Producer outbox/retry must live in app state; AMQP client recovery never resolves lost in-flight confirms.

### Spring Topology in a Dedicated Lab Context

This uses queue `spring.qa.orders.qq` to **avoid conflicting redeclarations** against Java lab queue `qa.orders.qq`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SpringQuorumFaultLabTopology {
    @Bean
    DirectExchange springQaEvents() {
        return new DirectExchange("spring.qa.events", true, false);
    }

    @Bean
    Queue springQaQuorum() {
        return QueueBuilder.durable("spring.qa.orders.qq")
                .quorum()
                .deadLetterExchange("spring.qa.dead")
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    DirectExchange springQaDeadExchange() {
        return new DirectExchange("spring.qa.dead", true, false);
    }

    @Bean
    Queue springQaDeadQueue() {
        return QueueBuilder.durable("spring.qa.dead.qq")
                .quorum()
                .build();
    }

    @Bean
    Binding springQaBinding(
            @Qualifier("springQaEvents") DirectExchange exchange,
            @Qualifier("springQaQuorum") Queue queue) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("orders.created");
    }

    @Bean
    Binding springQaDeadBinding(
            @Qualifier("springQaDeadExchange") DirectExchange exchange,
            @Qualifier("springQaDeadQueue") Queue queue) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("failed");
    }
}
```

On a three-node cluster, RabbitMQ defaults to three members if ready—**run `quorum_status` to confirm actual membership** instead of trusting `.quorum()` blindly for replica count and failure-domain spread. Ensure producer/consumer snippets below target the **same vhost and `spring.qa.orders.qq`**.

### Spring Publisher with `CorrelationData`

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

@Service
public final class SpringFaultProbeSender {
    public enum Outcome { CONFIRMED, NACKED, RETURNED, UNKNOWN }

    private final RabbitTemplate template;

    public SpringFaultProbeSender(RabbitTemplate template) {
        this.template = template;
    }

    public Outcome sendOne(UUID runId, UUID eventId, String jsonBody) {
        CorrelationData correlation =
                new CorrelationData(eventId.toString());
        try {
            template.convertAndSend(
                    "spring.qa.events",
                    "orders.created",
                    jsonBody.getBytes(StandardCharsets.UTF_8),
                    msg -> {
                        msg.getMessageProperties().setMessageId(
                                eventId.toString());
                        msg.getMessageProperties().setContentType(
                                "application/json");
                        msg.getMessageProperties().setDeliveryMode(
                                MessageDeliveryMode.PERSISTENT);
                        msg.getMessageProperties().setHeader(
                                "runId", runId.toString());
                        return msg;
                    },
                    correlation);

            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(10, TimeUnit.SECONDS);
            if (correlation.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return confirm.isAck() ? Outcome.CONFIRMED
                                   : Outcome.NACKED;

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return Outcome.UNKNOWN;
        } catch (Exception couldBeSent) {
            // Timeout, connection loss, or uncertain publish.
            // Production must classify pre-publish validation separately.
            return Outcome.UNKNOWN;
        }
    }
}
```

**Never assume `convertAndSend` returning cleanly equals confirmed.** Only `CorrelationData` confirm results and returns authorize marking a publish succeeded. `CorrelationData.getReturned()` requires Spring AMQP correlated returns configured properly. On timeouts/disconnects, **`UNKNOWN` is not definitively `FAILED`**, so retry from outbox preserving `eventId`.

### Spring Transaction and Manual ACK

Service recording a processed event inside a PostgreSQL transaction:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

@Service
public final class LabIdempotentSink {
    private final JdbcTemplate jdbc;

    public LabIdempotentSink(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(UUID runId, UUID eventId, byte[] body) {
        final String subscriber = "order-projection";
        String hash = sha256(body);

        int inserted = jdbc.update(
                "INSERT INTO lab_processed_events " +
                "(subscriber,run_id,event_id,payload_hash) " +
                "VALUES (?,?,?,?) " +
                "ON CONFLICT (subscriber,run_id,event_id) DO NOTHING",
                subscriber, runId, eventId, hash);

        if (inserted == 1) {
            int affected = jdbc.update(
                    "INSERT INTO lab_business_effects " +
                    "(subscriber,run_id,event_id,effect_counter) " +
                    "VALUES (?,?,?,1)",
                    subscriber, runId, eventId);
            if (affected != 1) {
                throw new IllegalStateException(
                        "Business effect insert failed");
            }
        } else {
            String previousHash = jdbc.queryForObject(
                    "SELECT payload_hash FROM lab_processed_events " +
                    "WHERE subscriber=? AND run_id=? AND event_id=?",
                    String.class, subscriber, runId, eventId);
            if (!hash.equals(previousHash)) {
                throw new IllegalStateException(
                        "Duplicate eventId with different payload");
            }
            // Verified duplicate: do not repeat business effect.
        }
    }

    private static String sha256(byte[] body) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(body);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
```

Uses Java 17+ (`HexFormat`) and PostgreSQL. Both INSERTs share **one transaction** so failing the business write rolls back the processed marker. Matching `eventId` with mismatched payload hash is an **integrity error**, never to be silently ACKed or re-applied.

Listener:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.util.UUID;

@Component
public final class SpringQuorumFaultProbeListener {
    private final LabIdempotentSink sink;

    public SpringQuorumFaultProbeListener(LabIdempotentSink sink) {
        this.sink = sink;
    }

    @RabbitListener(
            queues = "spring.qa.orders.qq",
            ackMode = "MANUAL",
            concurrency = "1")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String rawEventId = message.getMessageProperties().getMessageId();
        Object rawRunId = message.getMessageProperties()
                .getHeaders().get("runId");

        // Schema validation/poison policy must be defined in production.
        UUID eventId = UUID.fromString(rawEventId);
        UUID runId = UUID.fromString(String.valueOf(rawRunId));

        // @Transactional method returns only after commit.
        sink.applyOnce(runId, eventId, message.getBody());

        // If ACK fails here after DB commit, redelivery is safe.
        channel.basicAck(tag, false);
    }
}
```

**Limitations of the sample listener:** if schema checks or DB calls throw exceptions, manual ACK is skipped, leaving the **container's error handler and requeue setting** to decide reject/requeue/unacked retention. Production listeners require **error classification, bounded retries, verified DLX/quarantine, or paused lanes**—never deploy this bare sketch with hot invalid-payload requeues.

### Avoid Spring `@Transactional` Proxy Pitfalls

`@Transactional` only wraps calls routed through the Spring proxy and matching transaction manager. Never place `applyOnce` and `@RabbitListener` in the same bean calling **`this.applyOnce()`** directly, which bypasses proxies. Test rollbacks deliberately by failing the business insert and verifying the processed marker rolls back cleanly too.

### Note on Multi-Pod Deployments

`concurrency="1"` limits consumers per container instance. Across **three pods**, three competing consumers share the queue—fine for **`eventId` dedup tests**, yet able to reorder **business event processing**. Enforce strict per-aggregate ordering via key routing, ordered lanes/SAC, or subscriber sequence gates; Raft leaders never enforce business commit ordering across parallel consumers.

## 21. Measuring Safety: Count IDs, Not Messages

Reports claiming only "`messages_ready=0`, cluster 3/3 online" are **insufficient**. Collect at minimum:

| Metric / proof | Source | Meaning |
| --- | --- | --- |
| `source_committed_events` | Outbox DB | Total event IDs obligated to send |
| `publisher_attempts_total` | Producer | Physical publish attempts executed |
| `publisher_confirmed_unique_events` | Confirm ledger | Distinct event IDs ACKed + routed at least once |
| `publisher_unknown_attempts_total` | Producer | Uncertain attempts from timeouts/failover |
| `publisher_returned_total` | Returns | Unroutable publish attempts |
| `publisher_confirm_latency_seconds` | Producer | p50/p95/p99 and election spikes |
| `consumer_deliveries_total` | Consumer | Physical deliveries (may exceed unique event IDs) |
| `consumer_redeliveries_total` | Consumer | Deliveries flagged `redelivered=true` (subset of duplicates) |
| `consumer_processed_unique_events` | Consumer DB | Unique business IDs committed |
| `consumer_verified_duplicates_total` | Consumer DB | Duplicates safely no-oped |
| `consumer_conflicting_event_id_total` | Consumer DB | Matching ID with conflicting hash (investigate!) |
| `consumer_invalid_business_commit_total` | Audit | Invalid business mutations (target 0) |
| `quorum_queue_online_members` | RabbitMQ | Does majority hold? |
| `quorum_queue_leader_changes` | RabbitMQ / logs | Leader election frequency |
| `replica_catchup_age_seconds` | Monitoring if available | Whether recovered replicas still lag |
| `outbox_oldest_pending_age_seconds` | Producer DB | Oldest unconfirmed obligation |
| `lab_reconciliation_missing_unique` | Reconciliation | Source IDs lacking terminal sink outcome |

Metric names above suggest **application instrumentation**; RabbitMQ exporters expose release-specific schemas. Keep high-cardinality `eventId`/`runId` values out of Prometheus labels, querying detail from access-controlled DBs/traces instead.

### Two Core Ratios

**Business completion ratio** once recovered:

\[
\operatorname{completionRatio}
=\frac{|\text{unique event IDs with committed business effect}|}
{|\text{source committed event IDs}|}
\]

With zero intentional quarantined poison messages post-drain, target is **1.0** (100%). Any events validly routed to **durable quarantine per contract** must be tracked separately rather than inflating completion ratios.

**Duplicate business effect count:**

\[
\operatorname{duplicateEffects}
=\sum_{\text{eventId}}\max(0,\operatorname{effectCount}(\text{eventId})-1)
\]

Target is **0**. Twenty duplicate deliveries with `duplicateEffects=0` cleanly proves at-least-once + idempotency. Never demand `deliveries = uniqueEvents`.

### Accurately Stating RTO and RPO

- **Queue RTO:** downtime from when queue ops stall until queue ops succeed again.
- **Application RTO:** time from fault injection until both producers **and** subscribers finish resuming obligations (often longer than Raft election).
- **Confirmed-event RPO:** whether any message carrying publisher confirm ACK vanished despite remaining within test quorum/storage/retention limits.
- **`UNKNOWN`-event RPO:** unmeasurable from confirms alone; outbox/reconciliation proves obligations survived.
- **End-to-end business RPO:** final outcome coverage across all source-committed IDs including consumer effects.

Never claim "absolute RPO=0" just because stopping one leader preserved a cohort. That proves **one specific failure model** (stopping a single container/process in a 3-member group keeping majority)—not losing an entire AZ, all disks, or destructive operator errors.

## 22. PASS, FAIL, and INCONCLUSIVE Criteria

Every test report must allow **three states**, resisting pressure to label incomplete runs `PASS`:

| Status | Conditions |
| --- | --- |
| **PASS** | Correct fault injected into verified role, quorum/elections matched theory, source–sink IDs reconciled fully, 0 duplicate business effects, recovery/latency within lab bounds, clean restoration |
| **FAIL** | Lost confirmed obligation unrecoverably within fault model, duplicate side effects, unexpected quorum loss on single-node stop, failed recovery, or breached pre-set SLO/timeouts |
| **INCONCLUSIVE** | Missing proof of pre-stop leader/members, incomplete source ID ledger, missing logs/confirm correlation, wrong role injected, or test halted mid-drain/reconciliation |

### Mandatory Requirements for PASS

1. **Fault isolation:** only designated lab nodes/lanes touched; zero cross-environment spillover.
2. **Quorum:** for T1/T2/T3/T4, queue retained **≥2/3 members** and elected valid leader; for T5/T6, minority committed nothing.
3. **Publisher:** every event hit a valid publish state or reconciled via retry; zero `UNKNOWN`s falsely marked confirmed.
4. **Subscriber:** every source event reached a terminal outcome; duplicates caught with zero extra side effects.
5. **Durability:** zero confirmed losses from replication bugs inside failure budgets; any TTL/DLX/retention drops separated cleanly.
6. **Recovery:** nodes returned and followers caught up without destructive resets/deletes.
7. **Observability:** timeline, `quorum_status`, producer attempts, subscriber ledger, and SQL reconciliations corroborate cleanly.
8. **SLO:** pre-declared lab RTO/tail-latency bounds met (or violations flagged explicitly).

### Conditions Disqualifying PASS

- Test claims "leader down" after operator ran `drain` moving leadership away prior to stop.
- Relying solely on `messages_ready=0` with no producer ID ledger.
- Producer swallows `UNKNOWN` without retrying; missing subscriber outcomes get ignored under "RabbitMQ looks green."
- Consumer lacks idempotency yet counts distinct database rows masking repeated updates.
- Stopping follower C silently broke quorum for a second critical queue omitted from the report.
- Declaring recovery complete from container status `Running` without checking Raft catch-up.
- Running quorum-loss tests over live customer data or without tested recovery paths.

## 23. Runbooks When Experiments Fail or Produce Surprises

### A. Stopping a Follower Also Halted Publishing

1. Inspect `quorum_status` for **actual queue members**—did the queue truly start with 3/3 online?
2. Verify whether the "follower" had quietly become leader via an earlier election.
3. Count mutually reachable members of **this queue**, checking partitions, disk alarms, and memory alarms.
4. Verify producers weren't pinned solely to the **stopped node** lacking alternative endpoints.
5. Inspect surviving broker logs and Raft replication errors.
6. If stopping that node left 1/3, **preflight failed**: restart immediately and halt further fault injections.
7. Never run `reset`, `forget_cluster_node`, or `queueDelete` to turn dashboards green.
8. Post-recovery, reconcile event IDs and log root cause (member count, client config, network).

### B. Leader Died Yet Peers Failed to Elect a Replacement

1. Verify B and C truly belong to **queue Q's member set**, not just any two cluster nodes.
2. Check election/term/network/disk logs plus `quorum_status` from a reachable node.
3. Check for a **B↔C network partition** or an uninitialized follower missing log data.
4. Check for cluster resource alarms, disk saturation, or CPU overload.
5. Restore the old leader or heal networking cleanly without wiping disks.
6. Keep producer outboxes intact; never ACK/advance source rows mid-outage.
7. If majority cannot return, escalate to version-specific DR with owner sign-off—**never blindly paste copy-paste force commands**.
8. Mark the test `FAIL`/`INCONCLUSIVE` rather than rewriting hypotheses after the fact.

### C. Publisher Confirm ACKs Dropped and `UNKNOWN` Surged

1. Correlate `eventId` and `attemptId` timestamps against leader elections.
2. Check client endpoints, reconnects, and confirm timeouts without blasting tight retry loops mid-election.
3. Confirm **source outboxes stayed intact** and nothing labeled `UNKNOWN` as `DELIVERED`.
4. Post-recovery, retry same `eventId` with exponential backoff/jitter and capped in-flight counts.
5. Inspect return listeners to separate **unroutable** failures from ACKs; check exchanges/bindings/vhosts.
6. Check consumer DBs for events already applied prior to retry.
7. If confirmed publishes still fail business completion, investigate consumers, DBs, and DLXs rather than blaming broker replication.

### D. Consumer Produced Duplicate Side Effects

1. Pause/cap lab consumers immediately to halt amplification.
2. Inspect `eventId` and `lab_processed_events` transactions: is the unique key active, and do marker + effect share **one transaction**?
3. Check for ACKing **before DB commit**, non-idempotent external HTTP calls, or fire-and-forget `@Async` handlers.
4. Verify whether lost ACKs across node/client disconnects triggered redelivery (**expected behavior**, not a Raft bug).
5. Reconcile business state; mark an **application FAIL** and add transactional idempotency / consumer outbox before retesting.

### E. Node Restarted Yet Member Stays Offline

1. Check RabbitMQ process/cluster membership separately from per-queue membership.
2. Verify persistent disks/volumes mounted cleanly without regenerating cluster/node identities.
3. Verify nodenames, Erlang cookies, DNS, TLS, and inter-member routes.
4. Inspect Raft recovery logs, disk I/O, catch-up lag, and alarms.
5. Never stop another member until full failure margin returns.
6. On permanent disk loss, run version-matched **membership replacement** while surviving peers keep majority—never wipe the cluster.

### F. Reconciliation Finds Missing Event IDs

1. Verify consumers/retries/quarantine finished draining within SLOs before calling anything lost.
2. Check source outbox: did the `eventId` truly commit with a valid hash and attempt log?
3. Inspect publish attempt history (`ACK`, `RETURNED`, `NACK`, `UNKNOWN`)—never rely on vague "sent" statuses.
4. Check work queue, DLQ, dead-letter routes, TTLs, overflow caps, delivery limits, purges, and deletes.
5. Check subscriber processed ledgers and DBs—events may have **committed with lost ACKs**.
6. If present in a durable outbox, **replay the exact `eventId`** boundedly into idempotent consumers.
7. If source outbox data itself vanished, preserve forensics, declare a data-loss incident, and invoke RPO recovery plans.
8. Never "fix" reconciliation reports by inserting fake processed markers into the DB.

## 24. Misleading Signals That Produce False Conclusions

| Observation | Wrong conclusion | Accurate interpretation |
| --- | --- | --- |
| `Ready=0` on queue | Zero messages lost | May sit unacked, completed, DLXed/dropped, or unrouted |
| Confirm timeout | Broker dropped message | Outcome `UNKNOWN` |
| Confirm ACK | Consumer committed DB | Broker publish acceptance only |
| Follower stopped and leader stayed | Invalid/useless test | Validates uninterrupted quorum availability |
| Leader stopped without app errors | Zero interruption occurred | Retries may have hidden latency spikes and duplicates |
| Node `Running` post-restart | Follower already caught up | Must inspect live queue member and replication state |
| Deliveries > unique events | Broker replication corrupted data | Redeliveries and `UNKNOWN` retries validly repeat deliveries |
| 3-member quorum queue | Survives any 1-AZ failure | Requires 3 separate failure domains / proper placement |
| Healthy 5-node cluster | Every queue survives 2 faults | Many queues only hold 3 members |
| Using `docker stop` | Tested sudden disk destruction | Only tested graceful process/container stop keeping volumes |
| Running `drain` before stopping | Tested sudden leader crash | Pre-migrated leadership; tests planned maintenance instead |
| T1 passed | System survives all faults | Proves T1's specific failure model only |
| DLQ exists | Rejected items never get lost | Dead-lettering depends on strategy and target health |
| SAC enabled | Exactly-once business execution | Still demands idempotency and version gates |
| Unlimited tight requeues | Stronger reliability | Triggers hot loops and resource exhaustion |

## 25. Lab Exercises and Recording Template

Labs below **never modify production queues**. Run sequentially, restoring cluster health completely between runs.

### Lab A — Fault-Free Baseline

Stand up lab cluster A/B/C, a 3-member quorum queue, and consumers. Publish 1,000 synthetic source-committed `eventId`s. Record `P`, publisher confirms, and subscriber DB `B`; prove `P = B`, `duplicateEffects = 0`, and full members in `quorum_status`.

### Lab B — Follower Stop

Verify the current follower role right before stopping. Run lab-only `docker stop` on that node. Keep producers active measuring confirm p99 and consumer completion. Restart the node and verify catch-up plus restored majority.

### Lab C — Leader Graceful Stop

Confirm the current leader. Stop gracefully **without running `drain` beforehand**. Measure confirm downtime gaps and leader election; prove all 1,000 source IDs reach applied DB state or intentional quarantine. Restart the old node without forcing leadership failback.

### Lab D — Abrupt Leader Crash

On an isolated lab cluster, send `docker kill --signal=SIGKILL` to the active leader. Contrast against Lab C on `UNKNOWN` counts, reconnect delays, p95/p99 confirms, redeliveries, and catch-up—leaving volumes intact.

### Lab E — Stopping a Follower Hosting Client Connections

Keep leader A healthy while pinning initial producer sockets onto follower C. Stop C. Verify Q keeps A+B majority while TCP clients fail over to A/B and in-flight attempts hit `UNKNOWN`. Do not misattribute endpoint disconnects to lost Raft consensus.

### Lab F — Losing 2/3 Majority (Isolated Lab)

Take down two out of three members in a dedicated chaos cluster. Run `check_if_node_is_quorum_critical` right before stopping the second node to observe the unsafe warning. Prove the minority refuses to confirm state transitions, retain source outboxes, and restore a node to regain majority.

### Lab G — 2+1 Network Partition

Keep all three processes running while isolating A from B/C via lab firewall rules. Observe B/C elect a leader while A confirms zero new writes safely. Heal networking and reconcile the full cohort.

### Lab H — Confirm `UNKNOWN` and Duplicate Publishing

Create a publish race around E17 failing the leader right before confirm delivery. On `UNKNOWN`, retry **the same `eventId`**, observe potential multiple deliveries, and prove a single committed business effect.

### Lab I — Consumer Commits DB Before ACK and Drops Connection

Commit E42's business effect and intentionally close the channel/connection **before broker ACK settles**. Restart the consumer, watch redelivery, and verify unique ledger keeps `effectCount = 1`.

### Lab J — Omitting Idempotency to Reveal App Bugs

Strictly on a **dummy-data lab DB**, write an anti-pattern consumer incrementing `effectCounter` unconditionally per delivery while dropping ACKs. Compare against atomic `processed_events + business_effects`, marking the anti-pattern `FAIL` without touching real services.

### Lab K — Resource Alarms During Failover

Apply bounded synthetic load monitoring broker disk/RAM in the lab. Fail the leader while publish pressure mounts, recording confirm latency and `connection.blocked`. Halt at resource thresholds; verify backpressure/backoff vs. hot loops.

### Lab L — Before a Recovering Replica Catches Up

Stop follower C, send another cohort, then start C. Observe C catching up; **never stop A or B** until health checks pass. Contrast container `Running` state against real replication progress.

### Lab M — Independent DLQ / Quorum Target Availability

Send a controlled failing event to a DLX-configured queue. Verify DLQ membership/target health separately, contrasting default at-most-once dead-lettering against quorum at-least-once prerequisites.

### Lab N — Planned Drain vs. Unplanned Crash

Compare two lab trials: (1) `rabbitmq-upgrade drain` before stop, vs. (2) abrupt leader crash. Record leadership shift timing, client reconnects, duplicates, and `UNKNOWN`s to distinguish the two scenarios cleanly.

### Lab O — Five-Node Cluster Where Queue Has Three Members

Run a 5-node cluster with `qa.orders.qq` holding three actual members. Prove fault tolerance depends on those three **queue members** rather than all five cluster nodes. Never stop two members together outside an isolated lab.

### Lab P — Cohort-Level Test Report

From any fault run, output a report holding `runId`, source IDs, confirmed attempts, `UNKNOWN`s, returns/NACKs, duplicate deliveries, terminal IDs, business effect counts, queue leader timeline, and RTO. Score `PASS` only when all evidence aligns; missing telemetry mandates **`INCONCLUSIVE`**.

### Sample Run Report Template

```text
RUN_ID:                     <uuid>
CLUSTER_RELEASE:            <exact RabbitMQ patch version>
VHOST/QUEUE:                /qa-quorum / qa.orders.qq
QUEUE_MEMBERS_BEFORE:       [rabbit@A, rabbit@B, rabbit@C]
QUEUE_LEADER_BEFORE:        rabbit@A
FAULT_MODE:                 leader abrupt process crash (LAB ONLY)
FAULT_TARGET:               rabbit@A (verified at T3)
QUORUM_AFTER_FAULT:         2/3 -> maintained
NEW_LEADER:                 rabbit@B
SOURCE_COMMITTED_IDS:       1000
PUBLISH_ATTEMPTS:           1021
PUBLISH_UNKNOWN:            21
CONFIRMED_UNIQUE_IDS:       1000
BUSINESS_APPLIED_IDS:       1000
QUARANTINED_IDS:            0
DUPLICATE_DELIVERIES:       17
DUPLICATE_BUSINESS_EFFECTS: 0
UNEXPLAINED_MISSING_IDS:    0
PUBLISHER_RECOVERY_MS:      <measured>
BUSINESS_RECOVERY_MS:       <measured>
REPLICA_CATCHUP:            verified after restart
TEST_RESULT:                PASS / FAIL / INCONCLUSIVE
EVIDENCE:                   logs, timelines, SQL outputs, quorum_status
```

Figures above are **synthetic placeholders demonstrating report structure**, not results executed by this document. Notably, 21 `UNKNOWN` attempts and 17 duplicate deliveries can be completely valid under at-least-once—what counts is **zero duplicate business effects and full obligation resolution**.

## 26. Checklist Before, During, and After Fault Injection

### Before Stopping a Node

- [ ] Verified **isolated lab** and exact target node/vhost/queue; zero customer data.
- [ ] Obtained change permission and assigned rollback/restart owner.
- [ ] Logged RabbitMQ release, cluster nodes, queue members, and live leader.
- [ ] Verified the queue retains majority after stopping **one** node.
- [ ] Checked whether the target node impacts any other quorum queues.
- [ ] Ran quorum-critical check on the exact target node pre-stop (excluding approved minority drills).
- [ ] Verified source outbox and sink DB track an **`eventId` ledger**.
- [ ] Enabled publisher confirms + returns, post-commit ACKs, and idempotency.
- [ ] Captured baseline confirm latency, redeliveries, backlog, and business completion.
- [ ] Published failure model, abort conditions, RTO/RPO goals, and rate limits.
- [ ] Confirmed node/volume recovery tools require zero force-resets.

### While Node Is Down

- [ ] Logged exact fault-injection timestamp.
- [ ] Polled `quorum_status` from a **live node**.
- [ ] Tracked leader elections, inter-node reachability, and majority status.
- [ ] Logged publisher NACK/RETURNED/`UNKNOWN` separately.
- [ ] Tracked consumer reconnects, ACK errors, unacked counts, and redeliveries.
- [ ] Avoided tight hot retry loops during elections or lost quorum.
- [ ] Executed zero purges, queue deletes, volume wipes, or cluster resets.
- [ ] Aborted and restored cleanly if stop conditions triggered.

### After Recovery

- [ ] Node rejoined the cluster cleanly with original identity and volume.
- [ ] Verified live quorum queue membership and active leader.
- [ ] Verified replicas caught up rather than trusting `Running` container status.
- [ ] Publishers resumed receiving valid routed confirm ACKs.
- [ ] Consumers finished expected cohort with zero duplicate side effects.
- [ ] Retried/reconciled `UNKNOWN` attempts using identical `eventId`.
- [ ] SQL source–sink reconciliation shows zero unexplained missing IDs.
- [ ] p95/p99 latency, backlogs, and completion returned to baseline.
- [ ] Produced PASS/FAIL/INCONCLUSIVE report backed by timelines and evidence.
- [ ] Cleaned up remaining lab resources only after verifying zero needed records remain.

This checklist is **an educational training aid**—never a substitute for enterprise risk assessments, backups, authorization, policies, and SLAs during live production maintenance.

## 27. Self-Check Questions

1. Why is "three-node cluster so zero messages can be lost" insufficient proof of data safety?
2. How do Raft safety, durability, availability, and business correctness differ?
3. How many reachable members does a 3-member quorum queue require for majority?
4. Does a 5-node cluster guarantee every quorum queue survives two node failures?
5. Why must you check the **actual leader right before** fault injection?
6. What difference in leader elections arises between stopping a follower vs. stopping a leader?
7. If a client connects to follower C while leader A stays up, how does stopping C affect the client?
8. Why does an open TCP connection to a minority node fail to prove message commits?
9. In partition `A | B+C`, which side holds authority to commit queue changes?
10. When 1/3 members remain, is RabbitMQ refusing writes a safety bug?
11. Why never test majority loss by stopping two production nodes?
12. On which node must `rabbitmq-diagnostics check_if_node_is_quorum_critical` run?
13. If a restarted node shows container `Running` while still catching up, is stopping the next node safe?
14. How does planned `rabbitmq-upgrade drain` differ from an abrupt process crash?
15. Why does running `drain` prior to stopping the leader invalidate an unexpected leader-failure test?
16. Do `docker stop --time=20` and `docker kill --signal=SIGKILL` simulate identical failures?
17. Why do neither of those commands test **full AZ outages or permanent disk destruction**?
18. Does a publish attempt timing out mid-election classify as ACK, NACK, or `UNKNOWN`?
19. Why must retries after `UNKNOWN` preserve the same `eventId`?
20. What do `mandatory=true` and `basic.return` add beyond publisher confirms?
21. Does a publisher confirm ACK prove the consumer committed its business effect?
22. When a confirm ACK gets lost, could RabbitMQ already have accepted the message?
23. When a consumer commits DB yet loses its ACK, why can the message redeliver?
24. How does a transactional processed-event ledger stop second business effects?
25. Why is writing processed markers and business effects in two separate transactions flawed?
26. When side effects charge external APIs outside the DB, do DB unique keys alone suffice?
27. Across sets P, A, U, B, and Q, which denote source obligations vs. terminal business outcomes?
28. Why isn't `P - A` the set of lost events when `UNKNOWN` confirms occur?
29. If `messages_ready=0` while `messages_unacknowledged>0`, has the queue drained?
30. Why must tests know queue TTL, `delivery-limit`, overflow, and DLX settings?
31. Does doubling physical deliveries imply doubling business effects?
32. How does calculating `duplicateEffects` differ from counting `redelivered=true`?
33. When must a test be marked **INCONCLUSIVE** instead of PASS?
34. Why inspect actual queue members on both the work queue and the DLQ?
35. Does `x-quorum-initial-group-size=3` in code prove three live replicas exist?
36. Why don't multiple Java Client endpoints mean simultaneous open links to every node?
37. Post-recovery, should a consumer ACK an old delivery tag from the prior channel?
38. With 1,000 committed producer events, 1,021 attempts, 17 duplicate deliveries, and 1,000 distinct business effects, can the run pass?
39. How do queue RTO and business RTO differ?
40. Does passing one leader-failure lab prove safety across every failure mode?
41. Is it a failure if the restarted old leader remains a follower?
42. If reconciliation spots missing event IDs, in what sequence should you audit source/attempts/queues/DLQs/consumers?
43. Why avoid deleting queues or wiping volumes while trying to restore quorum?
44. What evidence belongs in a fault-injection report so QA/Prime teams can verify results?

## 28. Official References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft architecture, majority, membership, leader recovery, replication, poison handling, and quorum at-least-once dead-lettering.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publish outcomes across network/queue faults, confirms, redelivery, and idempotency needs.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.nack`, delivery tags, confirms, and mandatory returns.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirms, publish retries, backpressure, and handling unmatched/returned messages.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): node identities, cluster health, membership, and inter-node networking.
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions): partitions and how queue types behave on minority sides.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): rolling upgrades, readiness gates, quorum-critical checks, and maintenance drain.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, membership changes, and leader rebalance.
- [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): health checks, cluster/node diagnostics, and quorum-critical checks.
- [RabbitMQ — rabbitmq-upgrade CLI](https://www.rabbitmq.com/docs/man/rabbitmq-upgrade.8): `drain`, `revive`, and maintenance tooling.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX routing, default at-most-once limits, and safety caveats.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue metrics, node/cluster metrics, Management/Prometheus, and resource alarms.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): automatic recovery, channel lifecycles, address lists, publish/consume patterns.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, confirm futures, returns, and send APIs.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): ACK modes, error handling, concurrency, and recovery.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): atomicity across business state mutations and processed-event markers.

References guide test execution against your **running RabbitMQ and Spring AMQP versions**. CLI flags, Management JSON fields, policy behaviors, and Spring properties evolve across releases; record **exact versions** before certifying results.

## 29. Key Takeaways

**Verifying quorum queue data safety is a data-reconciliation exercise, not merely watching node health lights.** Raft protects committed logs while majority holds. In a 3-member group, stopping **one follower** keeps the leader and 2/3 quorum; stopping **the leader** forces peers to elect a replacement; stopping **two members** leaves 1/3 and stops normal commits safely. Live nodes elsewhere in a cluster never prove every queue retains quorum, because **each queue holds its own membership**.

**During failovers, both producers and consumers can lose visibility into the last send or ACK.** Publisher confirm timeouts signify **`UNKNOWN`**, never proof of loss or receipt; retry the same `eventId` from a durable outbox tolerating duplicate deliveries. Consumers must **commit idempotent DB transactions prior to ACK**; if ACKs drop and deliveries repeat, side effects run once.

**Controlled tests require six disciplined phases:** preflight quorum and failure budgets; baseline plus event ID ledger; role-verified fault injection inside an isolated lab; measuring elections, reconnects, confirms, and deliveries; clean node/replica recovery; and reconciling **source IDs against terminal business outcomes**. Distinguish `drain` from crashes, container stops from disk loss, and queue recovery from business recovery; never stop additional nodes until quorum fully heals and never run destructive resets to force dashboards green.

Declare **PASS** strictly when all evidence aligns: **zero unrecoverable lost source obligations, zero duplicate business effects, restored quorum, all `UNKNOWN`s resolved, and lab SLOs met**. Whenever telemetry, ID ledgers, or role verification fall short, score **`INCONCLUSIVE`** rather than making unproven HA claims.
