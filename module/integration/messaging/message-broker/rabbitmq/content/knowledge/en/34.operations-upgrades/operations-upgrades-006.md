# Draining Connections, Stopping Nodes, and Planned Maintenance

> **Chapter:** Operations and Upgrades  
> **Scope:** RabbitMQ AMQP 0-9-1, classic/quorum queues, streams, Spring AMQP/Java, multi-node clusters, and Kubernetes deployments. This lesson focuses on maintaining **one node at a time**; RabbitMQ version changes must follow a separate upgrade matrix.  
> **Principle:** Commands in this lesson that can drop connections or stop nodes are **runbook templates for test/approved environments only**. Never execute them directly on production/shared brokers without a change ticket, backup, and verified safety gates.

## 1. Context: can you maintain a node while applications keep running?

A system has three RabbitMQ nodes: `rabbit@rmq-a`, `rabbit@rmq-b`, and `rabbit@rmq-c`. Producers publish `orders.created` to a topic exchange, routing messages to a three-replica quorum queue. Java/Spring AMQP consumers receive messages, write to the DB, then ACK. Operations needs to rotate TLS certificates and restart `rmq-b`.

If you run `systemctl stop rabbitmq-server` immediately on `rmq-b`:

- TCP/AMQP connections attached to that node are severed.
- Unconfirmed publishes enter an uncertain state: the broker may or may not have accepted them.
- UnACKed consumer deliveries may be requeued and redelivered once connections/channels drop.
- If `rmq-b` was a quorum leader, a leader election can spike p99 and cause a brief pause.
- If a quorum queue already had only two online replicas because `rmq-c` failed, stopping `rmq-b` loses majority and makes the queue unavailable.
- If applications know only hostname `rmq-b`, they will not fail over to surviving nodes even while the cluster stays healthy.

The goal of **planned maintenance** is not "zero TCP connections ever drop", rather:

1. Know exact allowed impacts and duration limits.
2. Ensure queues/streams retain sufficient quorum and the cluster has capacity while one node is temporarily offline.
3. Stop routing **new connections** to the node about to undergo maintenance.
4. Transfer transferable leadership responsibilities safely.
5. Let applications reconnect to peer nodes, recover consumers, and handle ambiguous publishes.
6. Stop the node only after safety gates pass.
7. Bring the node back, verify cluster, replicas, traffic, backlog, and SLOs.
8. Establish clear **abort gates** and rollback plans.

**Learning outcome:** You will be able to write and execute in a lab a drain–shutdown–restart–verify runbook, distinguish `suspend_listeners` from `rabbitmq-upgrade drain`, understand `check_if_node_is_quorum_critical`, safeguard publisher confirms and consumer ACKs, and handle Kubernetes Operator scenarios.

## 2. Drain does not mean "empty all messages from queues"

The word *drain* is easily misunderstood. In RabbitMQ, distinguish at least four distinct operations:

| Concept | What it actually does | What it does **not** guarantee |
| --- | --- | --- |
| **Drain node/maintenance mode** | Stops accepting new client connections, closes existing connections, attempts to transfer leadership off the node, marks maintenance | Does not wait for all consumers to finish; does not zero queue depth; does not back up messages |
| **Suspend listeners** | Pauses accepting new client connections on the node | Does not close open connections; does not transfer leaders; does not reduce `messages_unacked` |
| **Drain backlog** | Consumers keep reading/ACKing to reduce queued messages | Does not take a node out of service; may be unnecessary when queues are replicated |
| **Application graceful shutdown** | Stops accepting new tasks, completes or safely handles in-flight business work | Does not replace broker checks for quorum, disk, or replica readiness |

**Key point:** `rabbitmq-upgrade drain` **actively closes all existing client connections** on the target node per RabbitMQ maintenance mode. It does not wait for every application to finish ACKing like an HTTP server waiting for in-flight requests. Therefore, publishers/consumers must still tolerate connection drops, redeliveries, and retries.

### 2.1. One right question per layer

```mermaid
flowchart TD
    Change["Maintain node B"] --> CL["Cluster: enough quorum for N-1?"]
    Change --> RT["Routing/LB: new connections avoid B?"]
    Change --> CA["Clients: reconnect/confirm/ACK safe?"]
    Change --> CP["Capacity: A + C handle peak?"]
    Change --> OB["Observability: metrics + rollback ready?"]
    CL --> Gate{"All gates pass?"}
    RT --> Gate
    CA --> Gate
    CP --> Gate
    OB --> Gate
    Gate -->|"No"| Abort["Stop; resolve blockers first"]
    Gate -->|"Yes"| Drain["Drain node B"]
    Drain --> Stop["Shutdown/restart node B"]
    Stop --> Verify["Verify health + message flow"]
```

Do not substitute "total CPU is only 20%" for a quorum gate, or "Load balancer health is green" for a connection gate: each check measures a different layer.

## 3. Mandatory preconditions before taking a node out of service

### 3.1. Identify the maintenance target clearly

Record in the change ticket:

- Exact Erlang node name (`rabbit@rmq-b` or longname with FQDN); do not infer from DNS aliases.
- RabbitMQ/Erlang versions, installation method (`systemd`, container, Cluster Operator), PVC/data directory, and restart mechanism.
- Expected maintenance duration; maintenance mode is intended for short windows, not leaving nodes "drained" indefinitely.
- Queue types and stream replicas residing on the node; owners and criticality.
- Vhosts, publisher/consumer apps, host lists/LBs, and connections pinned to the node.
- SLOs: acceptable outage window, RPO/RTO, backlog drain, p99 latency, degraded throughput.
- Verified backup/restore suitable for the maintenance/upgrade method; approver and rollback criteria.

**Topology definitions backup is not message data backup.** When changing disks, volumes, OS images, or RabbitMQ versions, prepare data backups per queue type and official procedure. Never treat quorum replication as a backup against accidental deletion.

### 3.2. Health and quorum

Before maintaining `rmq-b`, on the target node or an authorized CLI host:

```bash
# Commands below are read-only; node name is a LAB example.
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-diagnostics -n rabbit@rmq-b status
rabbitmq-diagnostics -n rabbit@rmq-b check_running
rabbitmq-diagnostics -n rabbit@rmq-b check_local_alarms
rabbitmq-diagnostics -n rabbit@rmq-b check_if_node_is_quorum_critical

# If quorum queues are adding replicas:
rabbitmq-diagnostics -n rabbit@rmq-b \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync
```

**Critical warning:** `check_if_node_is_quorum_critical` returns a **nonzero exit code** if stopping the target node would cause any quorum queues, streams, or internal components to lose quorum. When it fails, **DO NOT** stop the node, even if drain itself would execute. Wait for replicas to recover/sync or reschedule the maintenance window.

**Majority example:** a 3-member quorum group needs at least 2 online. If `rmq-a`, `rmq-b`, and `rmq-c` are all healthy, pausing one node leaves majority. If `rmq-c` is already offline, stopping `rmq-b` leaves one member and breaks quorum. Yet **counting cluster nodes alone is not enough**: replica membership per queue may not span all three nodes evenly.

### 3.3. Replica and cluster checks beyond the single diagnostic

Also check:

- No network partitions, memory/disk alarms, or abnormal disk latency spikes.
- No ongoing initial quorum replica synchronization (command above).
- Valid queue/stream leaders and members, with zero unavailable queues.
- Remaining nodes A/C have enough CPU, network, disk, and connection capacity while B is down; once B leaves rotation, connections shift to A/C.
- Publisher confirms and consumer ACKs are flowing; no DLQ or retry/poison-message hot loops.
- Applications configure multiple AMQP endpoints or an LB routing to **surviving nodes**.
- No concurrent maintenance elsewhere reduces quorum or inter-node infrastructure.

**If any gate fails, halt the procedure.** Never run `rabbitmqctl reset`, `forget_cluster_node`, or delete data directories to "force past" a quorum check.

## 4. Related commands: similar names, different effects

| Command | Primary effect | When to use |
| --- | --- | --- |
| `rabbitmqctl suspend_listeners` | Stops accepting **new connections**; keeps existing ones intact | Gradually shifting client/LB traffic ahead of maintenance |
| `rabbitmqctl resume_listeners` | Resumes accepting new client connections | Canceling suspend or reopening the node |
| `rabbitmq-upgrade drain` | Enters maintenance mode; blocks listeners, closes connections, tries transferring quorum leaders, marks maintenance | Preparing a node right before shutdown |
| `rabbitmq-upgrade revive` | Exits maintenance mode **before restart** and cancels plan | Rolling back drain if maintenance is aborted |
| `rabbitmq-diagnostics check_if_node_is_quorum_critical` | Health check predicting whether stopping the node breaks quorum | Mandatory pre-stop gate |
| `rabbitmq-upgrade await_online_quorum_plus_one` | **Waits** until quorum/stream online members allow safely stopping target | preStop automation; do not bypass if slow |
| `rabbitmqctl stop_app` | Stops **RabbitMQ application**, keeping Erlang VM running | Admin tasks requiring app stop; not equivalent to host shutdown |
| `rabbitmqctl start_app` | Starts RabbitMQ application inside running Erlang VM | Recovering after `stop_app` |
| `rabbitmqctl shutdown` | Stops **node and Erlang runtime** | Controlled host/container shutdown per procedure |
| `systemctl stop rabbitmq-server` | Stops service via systemd; RabbitMQ process exits | When service is systemd-managed |
| `rabbitmq-queues rebalance all` | Rebalances **queue/stream leaders** after topology changes | Post-maintenance/upgrade when needed and evaluated |

Available commands vary by RabbitMQ version. Check `rabbitmqctl help <command>`, `rabbitmq-upgrade help`, or man pages for **the running version** when drafting change tickets.

### 4.1. Why `suspend_listeners` is not a drain

```bash
# LAB: stop accepting new client connections on node B.
rabbitmqctl -n rabbit@rmq-b suspend_listeners

# To cancel suspend before draining:
rabbitmqctl -n rabbit@rmq-b resume_listeners
```

RabbitMQ does not close **existing** TCP connections when you only suspend listeners. Producers can continue sending to B over open connections. Suspend is useful alongside LB endpoint rotation to let apps cycle connections naturally, yet **does not** prove the node has zero client traffic or has transferred leaders.

### 4.2. Why not use `stop_app` instead of `drain`?

`stop_app` halts the RabbitMQ application on the node, severing traffic and forcing leadership elections **without executing maintenance-mode handoffs**. It is not a planned rolling-maintenance "drain" tool. `reset` carries destructive local data/metadata semantics; never run it outside an explicitly approved recovery playbook.

### 4.3. Drain is not removing a cluster member

Maintenance mode **does not remove the node from the cluster**, delete queue replicas, "migrate" classic queues to peer nodes, or rebalance all queue members. It cleanly stops serving clients on that node and transfers what RabbitMQ can safely transfer.

`rabbitmqctl forget_cluster_node` is a **cluster membership management** operation, not a short-term maintenance command. Never run it to "tidy the cluster" during a routine node restart.

## 5. Availability guarantees depend on queue type

| Type | When node B stops | Required condition |
| --- | --- | --- |
| **Classic queue (RabbitMQ 4.x)** | Classic queues live on one node with **no** automatic HA replicas; if the owning node goes down, the queue can become unavailable | Classify queues and consider migrating to quorum/streams per use case; do not promise zero downtime |
| **Quorum queue** | Can elect a new leader and keep serving if a member majority remains online | Verify every quorum queue has N-1 quorum, synced followers, and adequate disk/network |
| **Stream** | Has its own leaders/replicas and offset/retention semantics; brief node loss can trigger election/reconnect/lag | Verify stream status/replica quorum and client stream recovery |
| **Single-node broker** | Stopping the node = full service outage; `drain` cannot conjure HA from nothing | Schedule downtime, pause producers/consumers, take backups |
| **3-replica queue already missing one follower** | Loses quorum if stopping another critical member | Block via quorum-critical check rather than just counting cluster nodes |

With single-node classic queues, RabbitMQ 4.x **has no legacy classic mirrored queues**. Never promise "a three-node cluster keeps every classic queue up during node maintenance". Low-impact maintenance requires choosing the right queue type upfront.

### 5.1. Quorum check is necessary, not sufficient

`check_if_node_is_quorum_critical` succeeding means losing the node will not cost checked components their majority **at check time**. It does not guarantee:

- Surviving nodes have enough CPU/disk/network capacity.
- Consumers/publishers will reconnect cleanly.
- Zero brief leader-election timeouts.
- Zero application-level duplicate messages/retries.
- No sibling node fails between check and shutdown.
- Availability of classic queues.

Always pair health checks with business-level smoke tests and monitoring during maintenance.

## 6. Manual runbook template for a 3-node cluster

Assumptions: three **lab** nodes, three-replica quorum queues, AMQP clients configured with at least two endpoints or a smart LB, change approved. Target is node B.

**Phase 0 — Preparation and GO confirmation:**

1. Capture baseline metrics for at least 15–30 minutes pre-change: publish confirmed/s, consumer ACK/s, Ready/Unacked, redelivery/s, p95/p99, quorum leaders, alarms, and client connections.
2. Confirm backups/recovery runbook, versions, and disk/memory headroom.
3. Confirm A/C hold sufficient capacity in N-1 mode with zero concurrent planned maintenance.
4. On B, run quorum-critical and initial-sync checks and verify exit codes.
5. Confirm apps implement reconnect/retry/idempotency; announce window and rollback owner.

```bash
# READ ONLY — run with authorized CLI identity from an approved host.
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-diagnostics -n rabbit@rmq-b check_if_node_is_quorum_critical
rabbitmq-diagnostics -n rabbit@rmq-b \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync

# If any check FAILS: STOP; DO NOT drain/shutdown.
```

**Phase 1 — Put node B into maintenance:**

```bash
# Connection-impacting: LAB ONLY, after change approval.
rabbitmq-upgrade -n rabbit@rmq-b drain

# Verify B entered maintenance and cluster retains quorum:
rabbitmqctl -n rabbit@rmq-b status
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a check_running
```

Post-drain expectations:

- B stops accepting new client connections and closes existing ones.
- Apps reconnect to A/C; if they fail to, **do not** proceed to shutdown—evaluate rollback.
- Quorum leaders on B are transferred where safe and feasible.
- B continues running Erlang/RabbitMQ in maintenance mode.
- Queue Ready/Unacked, publisher confirms, and consumer success may wobble briefly; monitor against SLO budgets.

**Phase 2 — Post-drain GO/ABORT decision:**

Do not shut down if any of the following happen:

- A quorum queue/stream loses majority or a partition appears.
- Publishers fail to reconnect, or pending confirms and timeouts exceed budget.
- Consumers fail to recover/ACK, causing severe drop in business success.
- Nodes A/C trigger memory/disk alarms or CPU/IOPS saturation.
- Critical classic queues cannot recover as designed.

To abort maintenance before stopping node B:

```bash
# Use ONLY while B is still running in maintenance mode.
rabbitmq-upgrade -n rabbit@rmq-b revive
rabbitmqctl -n rabbit@rmq-b status
```

**Revive does not restore closed TCP connections.** Applications must still reconnect. If connections failed or messages were in-flight, reconcile business event IDs; never equate rollback with pre-drain state.

**Phase 3 — Shutdown/restart node B:**

On systems running RabbitMQ under systemd:

```bash
# On host B ITSELF, after GO gate and with appropriate OS privileges.
sudo systemctl stop rabbitmq-server
# Perform approved maintenance: cert rotation, OS patches, config...
sudo systemctl start rabbitmq-server
```

When using the CLI instead of a service manager, `rabbitmqctl shutdown` stops the node/runtime from that host/container. **Never stop via systemd while also trying to reset the node**, and never run `rabbitmqctl stop_app` and forget to restart the runtime.

**Phase 4 — Node B returns and verification:**

```bash
# Read-only commands from authorized node/CLI:
rabbitmqctl -n rabbit@rmq-b status
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-b check_running
rabbitmq-diagnostics -n rabbit@rmq-b check_local_alarms
rabbitmq-diagnostics -n rabbit@rmq-b \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync
```

Wait for B to join the cluster, replicas to catch up, and business metrics to return to baseline. **A node restart automatically clears maintenance mode**; you do not need `revive` after a clean restart. Re-enable B in the LB/endpoints only after health/smoke tests pass.

**Phase 5 — Close the change:**

- Verify all quorum/stream replicas across the actual queue list, not just `cluster_status`.
- Send a test message with publisher confirms and consumer ACK across critical routes.
- Reconcile ready/unacked, duplicates, DLQ, publish/ACK rates, processing p99, and business success.
- If leaders are skewed, evaluate `rabbitmq-queues rebalance all` during an appropriate window; it **does not** alter membership yet can trigger leader moves/brief latency spikes.
- Write the report: before/after metrics, reconnect time, SLA impact, related incidents, config changes, and follow-up tasks.

**Repeat on A/C only after B has fully recovered**, never "all three nodes in parallel to save time".

## 7. Draining listeners, load balancers, and shifting client connections

A RabbitMQ cluster typically uses one of two connection patterns:

1. **Client host list:** `rmq-a:5672,rmq-b:5672,rmq-c:5672`, where the client picks/rotates nodes when opening connections.
2. **TCP Load Balancer:** Clients connect to one DNS/VIP, and the proxy picks an available backend node.

Both patterns must be tested for **server-initiated connection closure**, because client libraries cannot migrate an active TCP socket to another broker—they must **open a new connection**.

### 7.1. Why drain endpoints at both LB and broker?

Suppose the LB keeps picking B right after the operator puts B into maintenance; clients can enter a loop:

```text
Client -> LB -> B (listener suspended)
      -> TCP connect fails
      -> retry -> LB -> B
      -> connect fails ...
```

Therefore, behind an LB:

1. Verify LB health checks/target draining align with the actual AMQP listener/protocol, not just HTTP Management UI.
2. Mark B **ineligible for new connections** in the LB per LB procedures. For active TCP connections, verify the proxy's draining/timeout semantics.
3. Verify clients can still open connections to A/C using valid vhosts/credentials.
4. Execute `rabbitmq-upgrade drain` on B once quorum/capacity gates pass.
5. Confirm zero active client connections remain on B and no retry storms occur.

**Do not confuse states:** removing B from LB rotation does not cut existing connections on B; `rabbitmqctl suspend_listeners` does not close existing connections either. Only `rabbitmq-upgrade drain` actively closes client connections under maintenance semantics.

### 7.2. TCP LBs must handle recovery properly

- Health checks may report a backend "alive" even before the RabbitMQ application is ready to serve AMQP queues.
- The LB must stop routing to suspended listeners promptly.
- TCP idle timeouts must align with AMQP heartbeats and job durations.
- When B returns, do not force all clients onto B simultaneously; without new connections, distribution may remain skewed temporarily.
- Never rely on DNS TTL to force open TCP connections to move immediately; DNS only affects fresh lookups/connections.

### 7.3. Measuring actual connections

```bash
# READ ONLY, illustrative on a test cluster.
rabbitmqctl -n rabbit@rmq-a list_connections \
  name peer_host peer_port state user vhost

rabbitmqctl -n rabbit@rmq-b list_connections \
  name peer_host peer_port state user vhost

rabbitmqctl -n rabbit@rmq-c list_connections \
  name peer_host peer_port state user vhost
```

Monitor **connection open/close rates**, app reconnect attempts, timeouts, pending publisher confirms, and consumer counts—not merely current connection count. When using Management HTTP API `/api/connections`, protect endpoints with network ACLs/TLS because usernames, vhosts, and peer addresses can be sensitive.

## 8. In-flight messages and ambiguous states on connection close

Maintenance mode looks like an **intentional connection drop** from an AMQP client's viewpoint. Typical effects:

| Subject | When connection drops | Application must |
| --- | --- | --- |
| Publish without confirm yet | Unclear whether broker persisted/routed it | Retry with **the same business event ID**, bounded outbox; tolerate AMQP duplicates |
| Publish already confirmed ACK | Broker accepted responsibility per queue type/persistence | Do not republish solely because connection closed afterward; reconcile business outcome |
| `mandatory` publish returned | Could not route to any queue | Handle returned event, fix binding/key; do not treat confirm ACK as routed |
| Consumer delivery unACKed | Broker requeues when channel/connection closes | Another consumer may receive it; process idempotently |
| Consumer committed DB yet ACK never reached broker | Message may redeliver | Inbox/unique constraint prevents applying side effects twice |
| Consumer ACK processed by broker | Delivery confirmed complete | Track business metrics and database commits |
| Auto-delete/exclusive queue | May be deleted once connection/consumer vanishes | Never use temporary queues for data needing restart survival |
| Channel delivery tag | Tag bound to old channel becomes invalid | Never ACK an old tag on a new channel |
| Quorum leader moved | Brief pause in deliveries/confirms | Reconnect, retry sensibly, track p99 and idempotency |

**Correct consumer order:** commit business transaction/idempotent record → ACK. If an app ACKs before commit and crashes, the broker may drop the delivery with zero DB record. If it commits before ACK, **duplicate deliveries** can occur, requiring event IDs/inboxes.

### 8.1. Timeline for an ambiguous publisher confirm

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ node B
    participant Q as Quorum queue
    P->>B: basic.publish(eventId=evt-42)
    B->>Q: Route and replicate
    Q-->>B: Quorum accepted
    Note over B,P: Drain B closes TCP connection
    B--xP: Confirm ACK may never reach client
    Note over P: Publish outcome unconfirmed on app side
    P->>B: Reconnect via node A/C
    P->>Q: Retry eventId=evt-42
    Note over Q: Two messages with same eventId may exist
```

This diagram illustrates *one failure mode*, not a claim that every drain loses confirms. A publish may already be safely replicated in quorum yet the client misses the ACK if the socket closes right at that moment.

**Solution:** Transactional outbox keeps a stable event ID, publisher callbacks record confirms, uncertain events retry with backoff and bounded outstanding limits, and consumers dedupe by `eventId` in a transaction.

### 8.2. Timeline for consumer ACK after DB commit

```mermaid
sequenceDiagram
    participant C as Consumer 1
    participant DB as Business DB
    participant B as RabbitMQ
    participant C2 as Consumer 2
    B->>C: deliver(evt-42, tag=12)
    C->>DB: Process and COMMIT(evt-42)
    DB-->>C: Commit success
    Note over C,B: Node drain/connection loss
    C--xB: basic.ack(tag=12) lost
    B->>C2: redeliver(evt-42)
    C2->>DB: INSERT inbox(eventId=evt-42)
    DB-->>C2: already exists: skip side effect
    C2->>B: ACK new tag on new channel
```

**Never reuse an old delivery tag on a new channel.** RabbitMQ delivery tags are *channel-scoped*. ACKing a dead channel's tag on a fresh channel raises `PRECONDITION_FAILED - unknown delivery tag`.

## 9. Spring AMQP applications: configuring to survive maintenance

With **Spring Boot 3.5 + Spring AMQP/RabbitMQ AMQP 0-9-1**, use Spring's `CachingConnectionFactory`, a list of multiple broker endpoints, recoverable listener containers, and publisher confirms.

### 9.1. Example `application.yml`

```yaml
spring:
  rabbitmq:
    addresses: "rmq-a.internal.example:5672,rmq-b.internal.example:5672,rmq-c.internal.example:5672"
    virtual-host: orders
    username: orders-app
    password: PLACEHOLDER_USE_SECRET_MANAGER
    requested-heartbeat: 20s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
      retry:
        enabled: false
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
```

**Explanation:**

- `addresses`: node list for **creating new connections**; does not mean the app connects to all nodes simultaneously or migrates existing connections seamlessly.
- `requested-heartbeat`: dead-peer detection mechanism; 20 seconds is an **illustrative value to tune** for network/GC, not mandatory for every environment.
- `publisher-confirm-type: correlated`: lets producers track async publish outcomes via `CorrelationData`.
- `mandatory: true` and `publisher-returns: true`: detects unroutable publishes even when confirm ACK succeeds.
- `template.retry.enabled: false` in the example avoids **automatic retries decoupled from an idempotent outbox**. If enabling retries in production, control duplicates and bound attempts.
- `acknowledge-mode: auto` means **the container sends consumer ACK after the listener returns normally**, not protocol `autoAck=true`.
- `prefetch=20`, `concurrency=2` are lab baselines only; tune after measuring DB/API capacity.
- `default-requeue-rejected: false` causes exceptions to reject without requeue and **drop messages if no DLX exists**. Use only with properly configured DLX/retry/DLQ or when business permits drops.
- `PLACEHOLDER_USE_SECRET_MANAGER` is not a real password; production must inject via Secret/Vault over TLS.

**Do not enable two overlapping recovery mechanisms:** Spring AMQP manages connection/channel/listener recovery itself and typically disables the underlying RabbitMQ Java client auto-recovery to avoid conflicts. Never call `com.rabbitmq.client.ConnectionFactory#setAutomaticRecoveryEnabled(true)` on a Spring-managed factory without understanding the consequences.

### 9.2. Spring picks another node on reconnect

Using `addresses` with `CachingConnectionFactory`, Spring opens new connections to an endpoint in the list. Recent Spring AMQP releases default to shuffling addresses (check your version/`AddressShuffleMode`). Key conditions:

1. DNS/TCP from the Pod reaches **at least one surviving node**.
2. Credentials hold valid permissions on the same vhost across the cluster.
3. Listener containers can reopen channels, re-register consumers, and restore prefetch.
4. RabbitMQ queues/leaders remain available; cluster quorum was not lost.
5. Producer logic handles confirmed/unconfirmed publishes cleanly.
6. Consumer business transactions are idempotent upon redelivery.

**Do not rely on OS default TCP keepalives** for fast failure detection everywhere. RabbitMQ heartbeats detect dead connections, though setting them too low can trigger false positives under brief network congestion or GC pauses.

## 10. Spring AMQP publisher confirms and outbox example during drain

Scenario: a producer calls `RabbitTemplate` to send `orders.created`. When maintenance mode closes the connection between publish and confirm, the business transaction must never lose the event.

### 10.1. Demo publisher with CorrelationData

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate template;
    private final OutboxService outbox;

    public OrdersPublisher(RabbitTemplate template, OutboxService outbox) {
        this.template = template;
        this.outbox = outbox;
    }

    public void attemptPublish(OutboxEvent event) {
        // Event ID created/committed earlier; stays unchanged across retries.
        CorrelationData data = new CorrelationData(event.id());
        try {
            data.getFuture().whenComplete((confirm, error) -> {
                if (error != null || confirm == null || !confirm.isAck()) {
                    outbox.markRetryable(event.id(), "confirm-not-ack");
                    return;
                }
                if (data.getReturned() != null) {
                    outbox.markRetryable(event.id(), "unroutable");
                    return;
                }
                outbox.markConfirmed(event.id());
            });

            template.convertAndSend(
                "orders.events",
                "orders.created",
                event.payload(),
                message -> {
                    message.getMessageProperties()
                           .setMessageId(event.id());
                    return message;
                },
                data);
        } catch (RuntimeException publishFailure) {
            outbox.markRetryable(event.id(), "send-exception");
        }
    }
}
```

`OutboxEvent` and `OutboxService` are **application-defined interfaces/records**, not built-in Spring APIs. `markConfirmed` must commit an idempotent transaction; `markRetryable` must guard against late callbacks overwriting confirmed state. A separate worker polls pending outbox rows and retries with backoff, bounded outstanding counts, future timeouts, and locking against concurrent workers.

**Do not treat this as a "production-ready outbox"**: the snippet omits DB transactions, distributed locks/leases, future timeouts, outbox dead-lettering, publisher-return policies, app shutdown handling, and event sourcing. It merely illustrates keeping a **stable event ID** across node drains.

### 10.2. Suggested outbox state table

| State | Meaning | Action |
| --- | --- | --- |
| `PENDING` | Event committed to outbox, not necessarily published | Send when broker is available |
| `IN_FLIGHT` | Publish attempted, awaiting confirm | Bounded timeout; never keep stuck forever |
| `CONFIRMED` | Confirm ACK received, no return | Do not auto-resend |
| `RETRYABLE` | NACK, return, exception, or expired unknown outcome | Retry with backoff using **same eventId** |
| `FAILED_REVIEW` | Retries exceeded policy | Investigate/manual workflow; never delete silently |

When confirms time out, **state is ambiguous**: resending can produce duplicate messages. At-least-once delivery plus consumer idempotency preserves correct business effects.

### 10.3. Publisher returns differ from NACKs

With `mandatory=true`, if an exchange cannot route a message to any queue, the broker may send `basic.return` and still confirm ACK the publish. Therefore callbacks must check both confirm and returned states; never mark routed successfully solely on confirm ACK.

## 11. Spring listeners and idempotency during node maintenance

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final OrderProcessingService service;

    public OrdersConsumer(OrderProcessingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void consume(String payload) {
        // 1. Parse eventId, validate schema.
        // 2. Within the same DB transaction:
        //    - INSERT into inbox with unique(eventId)
        //    - If already present, skip business side effects
        //    - If new, apply business logic and COMMIT.
        service.processAndCommitIdempotently(payload);

        // 3. Spring AcknowledgeMode.AUTO ACKs when listener returns normally.
        //    So return only after the business commit finishes.
    }
}
```

`OrderProcessingService` is an application-defined business service. When node B drains after DB commit yet before the broker receives ACK, another consumer may receive the same event. The inbox unique constraint skips duplicate side effects and ACKs the new delivery.

**If the listener throws an exception:**

- `AcknowledgeMode.AUTO` sends negative acknowledgement/reject according to container settings, retry interceptors, and exception type.
- Never configure infinite `requeue=true` for poison messages. Design backoff, bounded retries, and proper DLX/DLQ.
- On quorum queues, delivery attempt limits and `basic.nack` vs. `basic.reject` semantics changed in RabbitMQ 4.3; check your actual release when relying on delivery limits.
- Never "fix an incident" by switching to no-ack for higher throughput: if consumers crash, the broker stops tracking unfinished deliveries.

### 11.1. Recovery differs from preserving exactly-once delivery

During maintenance, listener containers may log connection errors, spin up fresh consumers, and process the **same event ID** multiple times. That **does not mean messages were erroneously duplicated** if idempotency is missing.

Responsibilities:

- **Broker:** serve persisted messages, requeue unacked on connection loss, elect quorum leaders when majority holds.
- **Client:** reconnect, reopen channels, consume/retry, settle pending confirms.
- **Application:** transactional/idempotent business effects, bounded retries, and error observability.
- **Operations:** verify N-1 workload capacity, quorum health, and single-node-at-a-time maintenance.

## 12. Raw RabbitMQ Java Client: differs from Spring-managed recovery

If an application uses the **RabbitMQ Java Client directly** (without Spring AMQP), the Java client supports automatic connection/topology recovery when configured properly.

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;
import com.rabbitmq.client.Address;

public final class RabbitClientBootstrap {
    public static Connection connect() throws Exception {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setUsername("orders-app");
        cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        cf.setVirtualHost("orders");
        cf.setRequestedHeartbeat(20);
        cf.setConnectionTimeout(5000);

        // For raw Java client ONLY; do not mix with Spring recovery.
        cf.setAutomaticRecoveryEnabled(true);
        cf.setTopologyRecoveryEnabled(true);

        return cf.newConnection(List.of(
            new Address("rmq-a.internal.example", 5672),
            new Address("rmq-b.internal.example", 5672),
            new Address("rmq-c.internal.example", 5672)
        ));
    }
}
```

This example uses plain AMQP to illustrate host lists; **production requires TLS** and protecting passwords from environments/logs. `List.of(...)` requires Java 9+, matching Java 17+ in modern Java/Spring Boot stacks.

**Caution:** Automatic recovery primarily restores connections/channels/topology/consumers. It **does not safely replay unconfirmed publishes automatically**, rebuild business transactions, or allow ACKing delivery tags from dead channels. Applications still need confirm tracking, outboxes, deduplication, and shutdown handling.

### 12.1. Never let two systems manage one ConnectionFactory

| Application | Who manages recovery? |
| --- | --- |
| Spring AMQP `CachingConnectionFactory`, `RabbitTemplate`, `@RabbitListener` | **Spring AMQP** connection and listener infrastructure |
| Direct Java client `com.rabbitmq.client.ConnectionFactory` | Java client automatic recovery if enabled and used properly |
| One `ConnectionFactory` bean wired with both Java recovery and Spring recovery | Prone to conflicting lifecycles, channel re-declarations, and duplicate consumers; avoid |

Whichever client architecture you choose, measure **connection recovery time** and post-recovery message flow in tests—not merely TCP reconnect success.

## 13. Maintenance on Kubernetes with the RabbitMQ Cluster Operator

When RabbitMQ runs via the **RabbitMQ Cluster Kubernetes Operator**, many shutdown and rolling-update behaviors are encapsulated inside StatefulSets, lifecycle hooks, PVCs, readiness checks, and controllers. Never copy `systemctl` runbooks verbatim into Pods or kill containers arbitrarily.

### 13.1. Kubernetes is not just "stopping a process"

```mermaid
flowchart TD
    PR["Review RabbitmqCluster change"] --> OP["Cluster Operator reconciles StatefulSet"]
    OP --> K8s["Kubernetes rolling updates one Pod"]
    K8s --> PRE["preStop: await online quorum + one"]
    PRE --> TERM["Pod shuts down within grace period"]
    TERM --> NEW["Pod returns with same PVC and identity"]
    NEW --> SYNC["Raft/stream replicas catch up"]
    SYNC --> GATE{"Quorum/health + traffic OK?"}
    GATE -->|"Yes"| NEXT["Proceed to next Pod"]
    GATE -->|"No"| PAUSE["Pause rollout, investigate/rollback"]
```

Per RabbitMQ Cluster Operator docs, the `preStop` lifecycle hook uses `rabbitmq-upgrade await_online_quorum_plus_one` to wait until sufficient quorum exists to safely stop the target node. **That does not guarantee Kubernetes preStop automatically calls `rabbitmq-upgrade drain` across all versions.** Inspect the actual hook in your running StatefulSet/release before relying on maintenance mode.

In rolling upgrades, Kubernetes StatefulSets cycle one Pod at a time. Yet **one Pod at a time** is only safe if every quorum queue/stream retains majority and the cluster has degraded capacity. StatefulSet ready replica counts cannot replace business SLOs.

### 13.2. Termination grace period is a safety budget

The RabbitMQ Cluster Operator exposes `spec.terminationGracePeriodSeconds`. Operator docs note a long default (`604800` seconds in documented releases) so lifecycle hooks have ample time to wait for quorum safety; this is not suggesting a week of downtime, rather avoiding force-kills while quorum recovers.

**Illustrative manifest snippet**—never overwrite a production `RabbitmqCluster`:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: rabbit-lab
  namespace: messaging-lab
spec:
  replicas: 3
  terminationGracePeriodSeconds: 604800
  # Production also defines image, persistence, resources, affinity, TLS...
```

**Do not blindly set it to 30–60 seconds** just to "speed up" rolling updates. If `preStop` is waiting for quorum recovery, expiring the grace period can kill the Pod unsafely. Conversely, a Pod lingering in `Terminating` may signal **a real blocker**, not a bug to bypass by stripping finalizers or force-deleting.

### 13.3. Inspection commands with Cluster Operator

```bash
# Read-only: replace with actual RabbitmqCluster namespace.
kubectl -n messaging-lab get rabbitmqcluster rabbit-lab -o yaml
kubectl -n messaging-lab get pods -o wide
kubectl -n messaging-lab get statefulsets
kubectl -n messaging-lab get poddisruptionbudgets
kubectl -n messaging-lab describe pod rabbit-lab-server-1
```

`rabbit-lab-server-1` is an **example Pod name**; real names depend on the release. Run `kubectl get pods` first. Inspect conditions, events, container lifecycle, and labels/PDBs; never trust Pod `Running` while RabbitMQ application/quorum are unready.

**PDB/eviction:** Check PodDisruptionBudgets and how workloads evict during planned node maintenance. PDBs block voluntary evictions when too few Pods are available, yet **cannot block force deletes, kernel panics, or host failures**. Never run `kubectl drain --disable-eviction` or `kubectl delete pod --force --grace-period=0` to shortcut quorum safety.

### 13.4. Maintaining underlying Kubernetes/host nodes

When maintaining a **Kubernetes worker node** (not the RabbitMQ process):

1. List all RabbitMQ Pods on that K8s worker node plus co-located apps.
2. Check node affinity/anti-affinity, zone placement, PVC detach/attach, storage topology, and PDBs.
3. Inspect queue members hosted on that worker; stopping one K8s worker can affect **multiple RabbitMQ Pods** if placement is flawed.
4. Coordinate with Cluster Operator and evict gracefully without force kills.
5. Wait for the RabbitMQ Pod to reschedule onto a valid node keeping its PVC and identity, and for quorum followers to catch up.
6. Advance to the next worker node only after cluster health and business SLOs pass.

**Never delete PVCs/data directories** during a restart/rolling update. In RabbitMQ, node identity, Erlang cookie, persisted metadata, and quorum logs are bound directly to rejoin capability; storage replacement needs a separate plan, not treating Pod restarts as queue migration.

### 13.5. Handling a Pod stuck in Terminating

| Symptom | Investigation direction |
| --- | --- |
| `preStop` waiting long | `await_online_quorum_plus_one` blocked by insufficient quorum; locate missing replica/node |
| Readiness fails post-restart | RabbitMQ app/plugin/TLS/network/config/secret or disk/metadata sync |
| Pod Pending | PVC/affinity/scheduler/zone capacity |
| Container CrashLoopBackOff | RabbitMQ config/erlang cookie/volume/quorum logs; inspect logs |
| PDB disallows eviction | Insufficient available Pods; recover/adjust maintenance plan |
| Cluster nodes present yet queue unavailable | Check queue-specific quorum/leader, not just `kubectl get pod` |
| Service endpoints still point to stopping Pod | Readiness/EndpointSlice/LB caching and reconnect paths |

Never use `force delete` as a first step. If an operator must intervene outside normal flow in an emergency, follow a separate break-glass runbook with data impact assessment.

## 14. Shutdown-and-restart vs. removing a node from the cluster

Node maintenance can take several forms:

1. **Brief restart:** rotating certs or configs, stopping and starting the **exact same node**, same data directory, same identity.
2. **Upgrade:** changing RabbitMQ/Erlang/OCI image along a **supported upgrade path**, checking feature flags, backups, and release notes.
3. **Host/volume replacement:** migrating a node with the same or new identity, impacting cluster membership and data; requires a dedicated storage plan.
4. **Permanent decommission:** removing a node from the cluster, migrating queue replica/stream members, resizing the cluster, and deleting resources per dedicated runbook.

**`rabbitmq-upgrade drain` is for temporary node maintenance**, not permanent node removal. Never call `forget_cluster_node` in a short maintenance window if the node is coming back.

### 14.1. Do not confuse `shutdown` with `stop_app`

| State | Erlang runtime | RabbitMQ application | Can serve AMQP? |
| --- | --- | --- | --- |
| Normal node | Running | Running | Yes, if listeners/health are good |
| After `suspend_listeners` | Running | Running | Existing connections still work; rejects new ones |
| After `drain` | Running | Running in maintenance | Does not serve normal client traffic |
| After `stop_app` | Running | Stopped | No |
| After `rabbitmqctl shutdown` | Stopped | Stopped | No |
| After systemd `stop` | Stopped | Stopped | No |

**Safety note:** Never run `rabbitmqctl reset` just to restart the app. `reset` is a special operation that wipes local state/metadata and does not belong in planned maintenance.

### 14.2. Avoid unsupported RabbitMQ binary rollbacks

RabbitMQ does not support **direct downgrades** of a data directory the way forward upgrades work. If a version change hits an error, you cannot simply run the older binary on the upgraded node. Rollback plans require compatible snapshot restores or switching to a blue-green cluster; consult release notes/upgrade strategies for your exact version.

For **same-version restarts**, rollback may mean restoring compatible certs/configs and restarting, still verifying quorum and message data. For **upgrades**, rollback planning is more involved and must be ready upfront.

## 15. Monitoring throughout the maintenance window

Build a dashboard filterable by `node`, `vhost`, `queue`, and `application`. Measure the same timestamps/windows before, during, and after.

| Metric | Why it matters | Example alert condition |
| --- | --- | --- |
| Cluster running nodes / partitions | Detects missing nodes/split-brain | Unplanned node down or partition |
| Node B maintenance status | Verifies `drain`/`revive`/restart | Node remains in maintenance past window |
| Quorum/stream leaders + online members | Verifies per-queue/stream availability | Majority lost or replicas not synced |
| Connections per node | Verifies clients left B and reconnected to A/C | B not draining, or reconnect storm |
| Publish confirmed/s | Producers continue feeding broker | Rate below baseline/SLO |
| Pending confirms, NACK/return, timeouts | Detects ambiguous publishes or broken routing | Prolonged pending, NACK/return spike |
| Consumer count and ACK/s | Consumer registration and progress | Missing consumers or ACK/s drop |
| Ready, Unacked, and oldest message age | Backlog/processing congestion | Queue depth/age over budget |
| Redelivery/s and dedup/s | Impact of closing connections/in-flight ACKs | Sustained spike or failed app side effects |
| End-to-end p95/p99 and business success/s | True user SLO | p99 over limit or transactions drop |
| CPU/memory/disk alarms on A/C | N-1 capacity headroom | Peer nodes blocked/alarmed |
| Quorum sync lag and disk writes | Replica catch-up after B returns | Sync stalled |

**Never alert with one uniform threshold across all queues.** Batch queues may stay idle for hours; critical payment queues have very different SLOs from analytics. During maintenance windows, tune notification routing without silencing quorum-loss, full-disk, or business-loss alerts.

### 15.1. Management UI/API and CLI

```bash
# Quick read-only quorum/cluster checks.
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a check_local_alarms
rabbitmq-diagnostics -n rabbit@rmq-b status

# Inspect main queue and dead-letter queue in test vhost.
rabbitmqctl -n rabbit@rmq-a list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# For a specific quorum queue:
rabbitmq-queues -n rabbit@rmq-a quorum_status -p orders orders.work
```

`rabbitmq-queues quorum_status` takes a queue name and may accept `-p` depending on version; check the running tool's help. For streams, use `rabbitmq-streams stream_status` with appropriate vhost/name.

**HTTP API:** `GET /api/overview`, `GET /api/nodes`, `GET /api/queues/{vhost}/{name}`. Never expose Management API URLs/credentials in public dashboards. Distinguish counts from rates: `messages_ready` is a gauge, while `message_stats.ack_details.rate` is an estimated rate over the Management statistics interval.

### 15.2. Prometheus: counters and gauges keep their semantics during maintenance

Example with `rabbitmq_prometheus` detailed endpoint having `queue_delivery_metrics` and `queue_coarse_metrics` enabled:

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

Never run `rate(messages_ready[5m])`: `ready` is a gauge. Inspect labels/scope across nodes; cluster-wide metrics emitted per node must not be unconditionally `sum`med. While node B shuts down, `up=0` is **expected** during the planned window; what matters is preserving quorum, active producer/consumer service, and zero unexpected peer outages.

### 15.3. Do not hide timeouts and duplicates when aggregating SLOs

During maintenance, application metrics should capture:

- Business events generated, confirmed, and committed to DB.
- Publish retries due to unknown outcomes, and events deduplicated cleanly.
- Latency p95/p99 **including timeout handling**; measuring completed events alone makes p99 look artificially good.
- Time from B entering maintenance until the last consumer reconnects, and until backlog returns to pre-change levels.
- Downstream DB impact (connection surges, query queueing) as consumers pile onto A/C.

**Good completion signal:** business metrics recover and stay stable across multiple scrape intervals, not just Pod/Node `Running`.

## 16. Common failure scenarios and mitigations

| Symptom | Hypothesis | Sensible action |
| --- | --- | --- |
| `check_if_node_is_quorum_critical` fails | A quorum/stream lacks redundant members | **Do not stop**; recover follower/node, verify sync |
| `await_online_quorum_plus_one` waits long | Cluster lacks margin to lose target node | Do not force-kill; investigate replicas/partitions |
| After `rabbitmq-upgrade drain`, clients fail to reconnect | App knows only one hostname or LB still picks B | Fix `addresses`/LB, test reconnect, consider `revive` |
| After `drain`, business ACKs drop | Broken consumer recovery or overloaded DB/API | Check listeners/DB and prefetch |
| Quorum queue unavailable after restart | Replicas/leaders still catching up, cluster error/partition | `quorum_status`, logs, disk, membership |
| Publisher confirm timeouts rise | Node handoff, overloaded A/C disk/IOPS/network, or LB issue | Throttle publishers, backpressure/outbox, check resources |
| Prolonged redelivery spike | Unacked requeues or poison retry loop | Inbox/dedup, bounded retries, DLQ, exception handling |
| Classic queue absent on A/C | Queue lived on B with no HA replicas | Adjust SLO, wait for B, plan queue-type migration |
| B remains in maintenance after abort | Neither `revive`d nor restarted | While B runs, run `rabbitmq-upgrade revive` and verify |
| Node B fails to rejoin cluster post-restart | Erlang cookie/nodename/DNS/TLS/data dir, version mismatch | Check logs, compatibility, secrets/PVC; **no blind reset** |
| A/C hit CPU/disk alarms while B drained | Insufficient N-1 capacity | Abort, `revive`, or shed load cleanly |
| `PRECONDITION_FAILED unknown delivery tag` | Code ACKs old channel's tag after reconnect | ACK new delivery's tag on new channel; never reuse |
| Kubernetes Pod stuck Terminating | `preStop` waiting on quorum safety | Wait/restore quorum; do not force delete |
| LB marks B ready despite suspended listeners | Health check does not reflect AMQP readiness | Fix health/target group logic |
| Skewed leader placement post-maintenance | Leader elections and reconnects shifted distribution | Check balance first; consider `rabbitmq-queues rebalance all` |

**Note:** Producer retries with the same event ID can legitimately put two physical messages into RabbitMQ; this is why consumers must be idempotent. Never delete DLQs or purge backlogs to "prettify reports" before reconciling events.

## 17. Phase-by-phase abort gates and rollback

Rollback must be defined **before** changing anything, not mid-incident.

| Phase | If an error occurs | Rollback / handling |
| --- | --- | --- |
| Before suspend/drain | Quorum critical, memory/disk alarms, low capacity | Postpone change; do not touch node |
| After `suspend_listeners` | LB/app retrying errors while old connections linger | `resume_listeners` if not yet in maintenance |
| After `drain`, before shutdown | Clients fail to reconnect, p99/ACK breaches SLO | `rabbitmq-upgrade revive` on B and fix LB/app |
| During shutdown/restart | Node fails to start | Do not stop other nodes; check config/TLS/disk, recover per runbook |
| Post-restart, B not caught up | Replicas lagging/missing quorum | Keep B monitored; do not continue rolling |
| Post-version upgrade | Mixed-version compatibility or feature flag error | Pause rollout; never downgrade data dir; use upgrade/restore/blue-green plan |
| Node up, business still failing | Routing/permissions/app recovery broken | Reconcile events/DB/DLQ, keep rollback window open |

**`revive` is not a "full undo"**: old TCP connections were closed, consumer deliveries may have redelivered, and publisher retries may have created duplicates. Never claim `RPO=0`/"zero impact" merely because connection counts returned to normal.

### 17.1. Risk of concurrent maintenance windows

Suppose A/B/C host a 3-replica quorum:

- B is drained; A and C serve traffic.
- Another team shuts down A for OS patching before B returns.
- Only C stays online, losing majority → queue stops serving.

**Operational policy needs cluster/failure-domain maintenance locks**, not just per-hostname locks. Anyone executing changes must see active maintenance across the cluster and per-queue quorum state.

## 18. Seven lab exercises on a test cluster

**Mandatory rule:** Use only a RabbitMQ test cluster you own—never run drains, node shutdowns, or chaos in production or shared clusters. Before the labs, provision a simple topology with a three-replica quorum queue, confirming publisher, ACK-after-commit consumer, and consistent event IDs. Collect before/after metrics for every exercise.

### Lab A — `suspend_listeners` is not drain

1. Prepare three lab RabbitMQ nodes with an AMQP client holding an open connection to B.
2. Record connections per node and publish confirmed/s.
3. Run `rabbitmqctl -n rabbit@rmq-b suspend_listeners` once authorized.
4. Confirm **the existing connection still sends/receives** on B while new connections to B fail.
5. Run `rabbitmqctl -n rabbit@rmq-b resume_listeners` and verify new connections succeed.
6. Explain why suspending listeners alone does not prove B has zero client traffic.

**Pass:** Distinguish "blocking new connections" from "closing existing connections".

### Lab B — Quorum-critical check blocks unsafe maintenance

1. On lab cluster A/B/C with a three-member quorum queue, inspect quorum and leader.
2. Intentionally take one **lab** follower offline per isolated test playbook, leaving two members online.
3. On one surviving node, run `check_if_node_is_quorum_critical`.
4. Confirm the check returns nonzero and **halt draining/shutting down** that node.
5. Restart the follower, wait for replica sync, and re-run the check.
6. Explain why "`cluster_status` shows two nodes running" does not guarantee tolerating another node stop.

**Pass:** Understand majority by **per-quorum-queue/stream membership**; never override `preStop` just because it waits.

### Lab C — Drain node B and verify reconnection

1. Verify the app configures host list A/B/C or a healthy LB.
2. Record connections, publishers, consumers, and queue Ready/Unacked.
3. Run quorum checks first, then `rabbitmq-upgrade -n rabbit@rmq-b drain`.
4. Observe B rejecting new connections, clients reconnecting to A/C, and leaders moving off B where possible.
5. Send an event with publisher confirm and consumer ACK via the test app.
6. If simulating an error before restarting B, run `rabbitmq-upgrade -n rabbit@rmq-b revive`.
7. Verify `revive` does not "reconnect" closed TCP sockets; clients must reconnect themselves.

**Pass:** Accept success only when AMQP message flow continues within SLO budgets.

### Lab D — Ambiguous publisher confirm on connection loss

1. In the lab, create a fixed `eventId` and a `PENDING` outbox record.
2. Have the publisher send a persistent message with correlated confirms.
3. Drain the connected node right during in-flight publishes via a controlled test mechanism.
4. For events without confirms, republish with the **same event ID** and log retry count.
5. Have the consumer store an inbox unique key; apply at most one side effect across duplicate deliveries.
6. Reconcile created events, received confirms, DB commits, and dedup counts.

**Pass:** Explain why a confirm timeout cannot distinguish "never published" from "published yet ACK lost".

### Lab E — Consumer commit followed by lost ACK

1. Build a lab listener reading messages and writing to DB with a unique `eventId`.
2. Let the listener commit cleanly, then simulate connection loss before ACK (controllable via manual ACK in a **dedicated test**).
3. Observe redelivery upon reconnect.
4. The consumer sees the inbox duplicate, skips the second side effect, and ACKs with the **new delivery tag**.
5. Verify `business success count` equals one even as broker delivery count rises.

**Pass:** Separate at-least-once delivery from exactly-once business effects via idempotent processing.

### Lab F — Planned shutdown/restart on systemd

1. Prepare a lab change ticket: backup, health, metric baseline, A/C headroom.
2. Run quorum-critical and initial replica sync checks.
3. Drain B, verify clients reconnect and cluster retains quorum.
4. On host B, run `sudo systemctl stop rabbitmq-server`, make a harmless simulated config edit, then `sudo systemctl start rabbitmq-server`.
5. Check `rabbitmqctl status`, `cluster_status`, alarms, and replica catch-up.
6. Run a publisher confirms + consumer ACK smoke test; observe redeliveries and DLQ.
7. Advance to another node only after B recovers completely.

**Pass:** Produce a before/after report including outage duration, p99, and uncertain event count.

### Lab G — Kubernetes `preStop` and PDB

1. On a **lab** RabbitMQ Cluster Operator deployment, inspect `RabbitmqCluster.spec.terminationGracePeriodSeconds` and the actual StatefulSet `preStop` lifecycle hook.
2. Check Pod placement, PDBs, and queue quorum health pre-test.
3. Trigger a rolling restart **via a Cluster Operator-supported mechanism**; never edit Operator-owned StatefulSets directly.
4. Observe `await_online_quorum_plus_one`, termination, Pod readiness, PVC identity, and queue replica sync.
5. Intentionally leave one Pod down in the lab and observe blocking (never force-delete when quorum is short).
6. Verify business traffic and alarms once the new Pod returns.

**Pass:** Explain why "Pod Running" does not prove RabbitMQ/queues are ready, and why grace periods must accommodate quorum checks.

## 19. Three analysis cases and go/no-go decisions

### Case 1 — Node B is ready for maintenance, yet the app knows only B

**Facts:** A/B/C healthy, quorum checks PASS. 90% of producer connections sit on B. App configures only `spring.rabbitmq.host: rmq-b` with no LB.

**Question:** Can you drain B?

**Answer:** Not yet. Draining B closes connections and the app has no fallback endpoint to reconnect to. Roll out `addresses` or an LB first, test real failover with confirm/timeout monitoring and outbox, then reschedule B.

**Lesson:** Quorum availability and client reachability are **two independent requirements**.

### Case 2 — One quorum follower is already offline

**Facts:** B/C online, A offline due to storage error; a three-replica quorum queue has members A/B/C. Operators plan to patch B.

**Question:** Since `cluster_status` shows two nodes online and the queue is still serving, can you drain B?

**Answer:** No. Stopping B leaves only C, breaking majority. Running `check_if_node_is_quorum_critical` on B blocks it. Recover A/the replica or pick a different plan evaluating full majority first.

**Lesson:** "Two nodes online" serving right now does not mean the queue can **safely lose one more node**.

### Case 3 — Drain succeeded, yet business p99 multiplied

**Facts:** B entered maintenance and client connections moved to A/C. Quorum still holds and publisher confirm ACKs arrive, yet DB success/s drops, consumer unacked climbs, and processing p99 jumps from 100 ms to 3 seconds.

**Question:** Can you shut down B since RabbitMQ metrics still look "healthy"?

**Answer:** **ABORT** per SLO; do not shut down B without explicit degraded-service approval. Inspect consumer reconnects, threads, DB connections, prefetch, A/C disk/CPU, and network. While B has not restarted, run `revive`, rebalance load, and fix the capacity bottleneck.

**Lesson:** Broker quorum healthy **does not** prove application SLOs are healthy.

## 20. Practical pre–during–post maintenance checklist

### 20.1. Before stopping the node

- [ ] Change ticket, owner, maintenance window, rollback contact, and user impact budget established.
- [ ] Verified target node identity, RabbitMQ/Erlang version, deployment method, and data directory/PVC.
- [ ] Backup/recovery plan ready; quorum replication is not treated as protection against operator mistakes.
- [ ] No overlapping maintenance in the same cluster/failure domain.
- [ ] `cluster_status`/node alarms/partitions OK, zero anomalous nodes/queues.
- [ ] `check_if_node_is_quorum_critical` passes for target node.
- [ ] No ongoing initial quorum replica sync or stream replica quorum blockers.
- [ ] A/C hold enough CPU, disk, network, and connection capacity while B is out.
- [ ] Producers and consumers configure multiple hosts/LB with working heartbeats/reconnect.
- [ ] Publishers use confirms/returns/outbox as needed; consumers ACK after commit and are idempotent.
- [ ] DLQ/retry policies and classic queues have appropriate maintenance plans.
- [ ] Before/after dashboards and smoke-test scripts prepared.

### 20.2. Post-drain and pre-shutdown

- [ ] Node B reports maintenance mode and accepts zero new client traffic.
- [ ] Old connections on B closed or in expected state per command semantics.
- [ ] Applications reconnected to A/C without a retry storm.
- [ ] Quorum/stream queues stay online; leaders transferred where feasible.
- [ ] Publisher confirms/returns, business success/s, and consumer ACK/s remain within budget.
- [ ] Ready/Unacked, DLQ, redelivery spikes, and processing p99 controlled.
- [ ] Nodes A/C show zero memory/disk alarms or severe resource bottlenecks.
- [ ] Explicit GO decision recorded; if FAIL, run `revive` before shutdown.

### 20.3. Post-restart, before closing the change

- [ ] B booted, rejoined the cluster, and maintenance mode auto-cleared.
- [ ] Quorum/stream replicas caught up; zero network partitions/alarms.
- [ ] Clients can reconnect to B via LB/host list.
- [ ] Zero unexpected loss of confirmed events; event IDs reconciled.
- [ ] Consumer ACKs and publisher confirms work; business success/s recovered.
- [ ] Backlog returned to baseline or draining per plan; DLQ not growing uncontrolled.
- [ ] p95/p99 latency within SLO across multiple measurement windows.
- [ ] Leader placement checked; rebalanced under a separate change if needed.
- [ ] Report archives executed commands, timestamps, exit codes, dashboard snapshots, incidents, and follow-ups.

## 21. Self-check questions

1. What actions does `rabbitmq-upgrade drain` perform on a node?
2. How does `rabbitmqctl suspend_listeners` differ from `drain`?
3. After `suspend_listeners`, can existing TCP connections still publish messages?
4. Does draining a node automatically wait for all consumers to finish ACKing and Ready=0?
5. Does drain migrate every classic queue to another node? Why or why not?
6. When must `rabbitmq-diagnostics check_if_node_is_quorum_critical` be run?
7. With a 3-member quorum queue currently at 2 online, is it safe to stop another member?
8. Can a 3-node cluster host a queue's quorum members on only 2 nodes? What must you check?
9. What is `rabbitmq-upgrade await_online_quorum_plus_one` used for?
10. Why must you never force-kill a Pod while `preStop` awaits quorum?
11. After `rabbitmq-upgrade drain`, what happens to existing client connections?
12. Why can a client configured with a single hostname still fail even when the cluster has quorum?
13. What must LB health checks watch for when a node suspends listeners or enters maintenance?
14. When is `rabbitmq-upgrade revive` used? Must it be run after a node restarts?
15. Does `revive` restore old TCP connections and in-flight publisher confirms?
16. How do `rabbitmqctl stop_app` and `rabbitmqctl shutdown` differ?
17. Why does `rabbitmqctl reset` not belong in routine maintenance?
18. When is `rabbitmq-queues rebalance all` appropriate and what does it change?
19. If a publisher loses connection before confirm ACK, can it be sure the message was not published?
20. Why do publisher retries require keeping the same event ID plus consumer idempotency?
21. Does publisher confirm ACK guarantee the consumer committed to the DB?
22. What happens when a consumer commits DB yet loses its ACK during a drain?
23. Why must delivery tags from an old channel never be ACKed on a new channel?
24. How does Spring `AcknowledgeMode.AUTO` differ from AMQP no-ack?
25. Why should Spring AMQP and RabbitMQ Java client automatic recovery not be enabled on top of each other?
26. Does a RabbitMQ classic queue on node B automatically have HA when B stops?
27. Is having a majority of quorum queue replicas online enough to prove business SLOs are met?
28. How do RabbitMQ streams differ from regular queues when assessing failover/lag?
29. Why do memory/disk alarms on A/C matter when B is drained?
30. In Kubernetes, who normally owns RabbitMQ's StatefulSet and `preStop` hook?
31. Which quorum safety check does the RabbitMQ Cluster Operator `preStop` use?
32. Why can an overly short `terminationGracePeriodSeconds` be dangerous?
33. Does a PDB block all force-deletes and host crashes?
34. Why must PVC and node identity be preserved during Pod rolling restarts?
35. Does `kubectl get pods` showing Running guarantee all queues have majority?
36. Which metrics reflect producer/consumer reconnection and message recovery?
37. Why can a dashboard checking only Ready=0 miss high Unacked counts?
38. Why might p99 rise even while quorum remains healthy?
39. How does rolling back after `suspend_listeners` differ from after `drain`?
40. Why can a revived node still cause duplicate deliveries?
41. If node B fails to rejoin the cluster, should you stop A next to stay on schedule?
42. Which command checks initial quorum replica synchronization?
43. When must short-term node maintenance be kept separate from decommissioning a cluster member?
44. During a RabbitMQ upgrade, can you run the older binary directly against an upgraded data directory?
45. What criteria must pass before closing a change ticket?

## 22. References

- [RabbitMQ — Upgrading RabbitMQ / Maintenance Mode](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — Rolling (in-place) Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade)
- [RabbitMQ — rabbitmq-upgrade CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-upgrade.8)
- [RabbitMQ — rabbitmqctl CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Networking / Suspending Client Listeners](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — RabbitMQ Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Heartbeats and TCP Keepalives](https://www.rabbitmq.com/docs/heartbeats)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — Listener Container Recovery](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Disruptions and PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
