# Consumers Repeatedly Cancelled or Recovering After Network Loss

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **broker-initiated consumer cancellation** (`basic.cancel`), **connection drops**, **channel closures**, **application-initiated cancellations**, and **post-recovery consumer re-registration**.
2. Diagnose a `connected → consuming → cancelled → reconnecting → consuming` cycle using Java/Spring AMQP logs, broker signals, queue metadata, and network measurements.
3. Identify common root causes: heartbeat false positives, load balancer idle timeouts, DNS/TLS/ACL errors, deleted/`auto-delete`/`exclusive` queues, wrong consumer tags, duplicate topology recovery, quorum leader/majority shifts, ACK timeouts, or channel-level protocol errors.
4. Use **Java Client automatic connection recovery + topology recovery** properly without calling `basicConsume` a second time while the library is auto-recovering.
5. Configure **Spring AMQP listener containers** with proper backoff, lifecycle monitoring, clear separation of missing queues vs. network outages, and error handling free of reconnect storms.
6. Keep data safe across unacked deliveries, publisher confirms, and redeliveries by protecting side effects with idempotency and post-commit ACKs.
7. Build an ordered remediation runbook, bounded lab drills, time-bounded recovery criteria, and a production deployment checklist.

This lesson belongs to the **Troubleshooting** chapter of `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, covering asynchronous messaging systems with exchanges/queues/bindings/routing, Java or Spring AMQP, publisher confirms, consumer acknowledgements, retries/DLX, quorum queues, load limits, security, and cluster operations. It focuses on **consumers repeatedly cancelled or recovering after network loss**.

> **Principle:** Seeing `consumer count` bounce back to its old number **is never enough to claim recovery**. Verify that consumers attach to the **right vhost/queue**, actually receive messages, commit transactions and ACK cleanly, create zero duplicate consumers, drop zero confirmed events, and do not re-enter the same loop minutes later.

## 1. What Does a Recovery Loop Look Like?

Suppose an Inventory service uses an AMQP 0-9-1 consumer to receive `OrderCreated`:

~~~mermaid
sequenceDiagram
    participant C as Java/Spring Consumer
    participant N as LB / Network
    participant B as RabbitMQ
    participant Q as Quorum work queue
    C->>N: TCP + TLS + AMQP connection
    N->>B: Forward connection
    C->>B: basic.consume(queue=orders.work.q)
    B-->>C: basic.consume-ok(tag)
    Q->>C: basic.deliver(eventId=evt-91)
    Note over N: Packet loss / idle timeout
    N--xC: Connection interrupted
    Note over B: Detect missing heartbeat / TCP close
    B->>Q: Return unacked delivery for redelivery
    C->>B: Reconnect / restore channels
    C->>B: Recover topology / basic.consume
    B-->>C: consume-ok (new registration)
    Q->>C: redelivery evt-91
~~~

When disconnects repeat (for example, a proxy closes idle TCP connections every 30s while heartbeat timeout is 60s), you observe:

- Connections, channels, and consumer counts oscillating continuously.
- Many newly issued consumer tags—or duplicate consumer-tag protocol errors.
- Rising redelivery rates as unacked deliveries requeue on every disconnect.
- Consumer logs alternating between `shutdown`, `recovery started`, `recovered`, and `cancelled`.
- DB rows committed while their AMQP ACKs never reached the broker, causing the same `eventId` to redeliver.
- Producers getting blocked/timing out when sharing a connection with consumers or hitting cluster disk/memory alarms.

**Never assume the root cause is the network** just because a disconnect occurred. In a failure chain, duplicate recovery logic, a deleted queue, or wrong-delivery-tag ACKs can **close the connection or channel again** right after networking recovers.

### 1.1. State Diagram to Distinguish Transitions

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> CONSUMING: connection + channel + consume-ok
    CONNECTING --> BACKOFF: TCP/TLS/Auth fail
    BACKOFF --> CONNECTING: bounded retry
    CONSUMING --> CANCELED: server basic.cancel
    CONSUMING --> RECOVERING: TCP/heartbeat connection lost
    CONSUMING --> CHANNEL_ERROR: 404/403/406/unknown tag
    CONSUMING --> STOPPED: client basic.cancel / shutdown
    CANCELED --> RECONCILE: inspect queue/consumer ownership
    RECONCILE --> CONSUMING: controlled registration
    RECOVERING --> CONSUMING: library restores consumers
    RECOVERING --> BACKOFF: broker unavailable
    CHANNEL_ERROR --> INVESTIGATE: fix root cause
    STOPPED --> [*]
    INVESTIGATE --> CONNECTING: after safe remediation
~~~

**Each arrow demands a distinct response.** If automatic connection and topology recovery already re-registered consumers, application code **must never manually re-register the same consumer tag**. If `PRECONDITION_FAILED` closed a channel, connection recovery usually **does not** fire—fix the declaration/ACK bug first.

## 2. Three Distinct Events Often Lumped Together as "Consumer Cancelled"

| Event | AMQP / Java Signal | Effect on Connection / Channel | Effect on Unacked Deliveries |
| --- | --- | --- | --- |
| **Client cancels intentionally** | `channel.basicCancel(tag)`, broker replies `basic.cancel-ok`; `handleCancelOk` callback | Usually remains open | **Does not auto-requeue** in-flight deliveries solely from cancel |
| **Broker cancels consumer** | Asynchronous `basic.cancel` if client supports `consumer_cancel_notify`; `handleCancel` callback | Connection/channel may remain open | Plain cancel does not necessarily requeue in-flight work; depends on cause/queue state |
| **Network/connection drop** | Shutdown signal, socket/heartbeat timeout, recovery listener | Channels on old connection become invalid | Broker normally requeues unacked deliveries once disconnect is detected |
| **Channel protocol error** | `ShutdownSignalException` with code 403/404/406... | Only that channel closes; connection may stay open | Unacked deliveries on that channel return for redelivery |
| **Spring container stop/restart** | Lifecycle/container events | Framework may cancel/close channels | Depends on graceful shutdown and ACK timing |

### 2.1. `basic.cancel` Does Not Equal `basic.nack`

`basic.cancel` terminates a **consumer subscription**, stopping the broker from pushing **new** deliveries to it. Deliveries already in flight still belong to that consumer/channel; cancelling never flips them back to Ready by itself. To return unacked deliveries, settle them with explicit ACK/NACK or close the channel/connection per runbook. Never treat `basic.cancel` as "flush all messages back to the queue."

### 2.2. Consumer Cancel Notification

AMQP 0-9-1 defines the `consumer_cancel_notify` capability: clients advertise it so the broker can push an asynchronous `basic.cancel` when a subscription terminates unexpectedly—such as queue deletion or unavailability. **Modern RabbitMQ Java Client enables this by default**, invoking `handleCancel(consumerTag)` on unexpected broker cancellations.

~~~text
Client basic.cancel  → Broker basic.cancel-ok → handleCancelOk
Broker basic.cancel  → Java Consumer.handleCancel
Network failure      → Connection/Channel shutdown → recovery callbacks
~~~

Never label every `handleCancel` as a "network failure." Queue deletion via automation/TTL or replication leadership changes also triggers cancellations. Conversely, if a connection dies abruptly, a cancel notification **may never arrive** before the socket drops.

### 2.3. RabbitMQ 4.3 Case: Consumer Acknowledgement Timeout

Per RabbitMQ **4.3** documentation, the consumer delivery acknowledgement timeout applies to **quorum queues**; if a consumer holds an unacked delivery past the timeout, the broker may:

- Send `basic.cancel` for AMQP 0-9-1 clients supporting `consumer_cancel_notify`.
- Or close the channel with `PRECONDITION_FAILED` if the capability isn't negotiated.
- Return timed-out deliveries to the queue for redelivery.

**The standard default timeout is 30 minutes**, totally distinct from connection timeouts or TCP heartbeats. Earlier RabbitMQ releases had different rules—always check docs for your exact version. A DB handler hanging for 40 minutes creates **repeated consumer cancellations** even with flawless networking and TLS.

### 2.4. Consumer Tags Identify Subscriptions, Never Event IDs

A consumer tag (such as `inventory-consumer-pod-7#1`) identifies a **consumer registration**, not a business transaction. Prefer broker-generated tags to avoid collisions across reconnects; if assigning explicit debug tags, guarantee uniqueness per consumer, channel, connection, and recovery cycle.

Never use consumer tags as idempotency keys for `OrderCreated`. Messages require stable `messageId`/`eventId` values across redeliveries paired with durable DB deduplication keys.

## 3. Symptom → Top Candidate Root Cause Matrix

| Observed Symptom | Cause to Inspect | Distinguishing Signal |
| --- | --- | --- |
| Periodic reconnects every 2–3 seconds | Heartbeat too low, network jitter, proxy/NAT idle timeout | Close reason, negotiated heartbeat, idle timeout |
| Connection recovers then immediately closes entirely | App calls **manual `basicConsume`** colliding with topology recovery | Consumer tag collision, protocol error, identical tag |
| Connection stays open yet consumer disappears | Broker-initiated cancellation; queue deleted/unavailable | `handleCancel`, queue metadata, broker logs |
| Consumer works briefly after pod start then cancels | `auto-delete`/`exclusive` queue, queue TTL, or process drops queue | Queue flags, owning connection, deletion timestamp |
| `404 NOT_FOUND` on passive declare or consume | Queue deleted, wrong vhost, or never provisioned | Vhost, exact queue name, IaC history |
| `403 ACCESS_REFUSED` | Wrong user, vhost, read, or configure permissions | Broker authN/authZ logs |
| `405 RESOURCE_LOCKED` | Consuming an `exclusive` queue owned by another connection | `exclusive` flag, connection ownership |
| `406 PRECONDITION_FAILED` | Queue argument mismatch, duplicate ACK tag, ACK timeout... | Channel close reason and failing method |
| `ShutdownSignalException` post-TLS update | Invalid CA/hostname/SNI, expired cert, firewall/proxy | TLS handshake and Java truststore logs |
| Consumer keeps hopping nodes after failover | Quorum leader/member instability, cluster partition | `quorum_status`, elections, cluster alarms |
| Zero Java exceptions yet listener count = 0 | Spring container stopped; `missingQueuesFatal`, lifecycle state | Container status, app events, health checks |
| `AutoRecoverConnectionNotCurrentlyOpenException` in Spring | Mixing Java Client auto-recovery with Spring recovery | Underlying client `autoRecoveryEnabled`, `CachingConnectionFactory` |
| Same message delivered multiple times post-reconnect | Unacked during disconnect or lost ACK | `redeliver` flag, `eventId`, durable completion row |
| Consumers open/close sockets nonstop under load | Connection/channel churn, publisher flow block, resource exhaustion | FD/memory/`channel_max`, disk alarms |

**Discipline:** Trace **one complete cycle**: connection established → `consume-ok` → first failing command/event → callbacks → recovery. Never merely grep "reconnecting" and tweak heartbeat without seeing who closed the socket, 403/404/406 errors, or `basic.cancel`.

## 4. Preflight: Gather Evidence Before Editing Anything

### 4.1. Read-Only CLI on RabbitMQ Nodes/Cluster

~~~bash
# Run with status permissions against the identified node.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q status
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics -q check_local_alarms

# Replace /orders with the service's real vhost.
rabbitmqctl list_queues -p /orders \
  name type durable auto_delete exclusive \
  messages_ready messages_unacknowledged consumers
rabbitmqctl list_consumers -p /orders
rabbitmqctl list_connections name user vhost peer_host state channels
rabbitmqctl list_channels connection name consumer_count messages_unacknowledged
~~~

Available columns in `list_queues`/`list_channels` vary by RabbitMQ version; if a column isn't supported, run `rabbitmqctl help <command>` or query the matching HTTP API rather than assuming "the queue doesn't exist."

Inspect **synchronized timestamps** across broker and clients: consumer counts, connection IDs, consumer tags, Ready/Unacked, queue type, and alarms. For quorum queues:

~~~bash
rabbitmq-queues quorum_status -p /orders orders.work.q
~~~

Check majority, leader/follower status, and member placement. A 3-node cluster does not guarantee a quorum queue has 3 active members; a queue might hold majority without full redundancy or lose availability when down to 1 of 3 members.

### 4.2. When Spring Runs on Kubernetes

~~~bash
# Read-only commands in the authorized namespace/deployment.
kubectl get pods -n messaging -l app=inventory -o wide
kubectl describe pod -n messaging <pod-name>
kubectl logs -n messaging <pod-name> --since=30m
kubectl get endpoints -n messaging rabbitmq
~~~

Check pod restarts/`OOMKill`s, node placement, readiness/liveness probes, and rolling deploy events. **Healthy Kubernetes Service Endpoints do not prove AMQP/TLS/credentials work**: consumers must connect from the right network context using valid secrets/vhosts and ACK a test event.

### 4.3. Minimum Structured Log for One Disconnect Cycle

~~~json
{
  "utc": "2026-11-28T08:00:00Z",
  "service": "inventory",
  "connectionName": "inventory-consumer",
  "consumerTag": "inventory-c2",
  "queue": "orders.work.q",
  "vhost": "/orders",
  "event": "consumer_cancelled",
  "reasonClass": "broker_cancel",
  "brokerNode": "rabbit@rmq-b",
  "channelShutdownCode": null,
  "lastBusinessCompletedEventId": "evt-729",
  "redelivered": null
}
~~~

This is a **log template**, not an automatic RabbitMQ export. Timestamps and IDs come from your client/tracing/ledger. Never log AMQP URIs containing passwords, PII-laden bodies, or individual `eventId`s as Prometheus labels (high cardinality).

## 5. Network and Heartbeats: Real Outage or False Positive?

### 5.1. Heartbeat Timeout Is Not the Heartbeat Interval

RabbitMQ AMQP 0-9-1 negotiates a **heartbeat timeout** between broker and client, with the broker defaulting to **60 seconds** unless configured otherwise. Heartbeat frames fire at roughly **half the timeout** whenever regular AMQP traffic is absent. If neither data nor heartbeat frames arrive within the timeout window, the peer declares the connection dead.

~~~mermaid
sequenceDiagram
    participant C as Consumer client
    participant LB as TCP proxy/LB
    participant B as RabbitMQ
    Note over C,B: Negotiated heartbeat timeout = 20 s
    C->>LB: AMQP heartbeat/data ~10 s
    LB->>B: Forward
    B->>LB: AMQP heartbeat/data ~10 s
    LB->>C: Forward
    Note over LB: Packet loss / overloaded node stalls traffic
    Note over C,B: Missed expected activity
    C--xB: Connection considered dead
    C->>B: Recovery attempt after delay
~~~

| Parameter | Definition | Common Trap |
| --- | --- | --- |
| Broker `heartbeat` | Server-proposed timeout in seconds | Not necessarily the final effective value if client proposes lower |
| Java `setRequestedHeartbeat(20)` | Client-proposed timeout, NOT a frame every 20 seconds | Client and server **negotiate**; client value isn't always used |
| Heartbeat interval | Roughly `timeout / 2` | Not configured directly by `setRequestedHeartbeat` |
| Java `setConnectionTimeout(5000)` | TCP handshake timeout in ms | **Not** the heartbeat or recovery interval |
| Java `setNetworkRecoveryInterval(10000)` | Delay between auto-reconnect attempts in ms | Cannot fix firewalls, TLS, or ACLs |
| Proxy idle timeout | How long a proxy keeps quiet TCP sockets open | Must safely exceed actual heartbeat frame intervals |
| TCP keepalive | OS/network stack probe | OS defaults are usually far too slow to replace heartbeats |

**RabbitMQ recommends 5–20 second heartbeat timeouts for most deployments**; values under 5s invite false positives during GC pauses, jitter, or flow control. Still, never set `heartbeat=20` blindly—measure RTT, packet loss, proxy idle limits, and broker load. Some environments choose 30–60s to curb false positives; tuning is always a **detection-latency vs. false-positive trade-off**.

### 5.2. Special Negotiation Rule When Either Side Proposes `0`

RabbitMQ Java/.NET/Erlang clients normally negotiate:

~~~text
Client request != 0 && Server proposal != 0:
    effective timeout = min(client, server)

If one side proposes 0:
    effective timeout = max(client, server)

Heartbeats disable ONLY when BOTH sides propose 0.
~~~

Hence calling `setRequestedHeartbeat(0)` **will not disable heartbeats** if the server still proposes 60s. Disabling heartbeats in production is discouraged; if strictly required, ensure tuned TCP keepalives are verified across the whole network path.

### 5.3. Symptoms of False Positives from Too-Low Timeouts

- Missed-heartbeat logs appear whenever nodes hit GC pauses or CPU throttling.
- Connections recover within seconds without any DNS or credential edits.
- Packet captures/metrics show continuous L3 connectivity, yet peers closed the socket on timeout.
- 1–3s heartbeat configured over a jittery WAN.
- Only certain clients drop while broker nodes stay healthy, especially through the same ingress/LB.

**Always compare logs on both sides before editing heartbeats:** did the broker log "missed heartbeats from client," did the client log "missed heartbeats from server," or did a middlebox send a TCP RST for being idle? Each points to a different layer.

### 5.4. Load Balancers, NAT, Firewalls, and Kubernetes

~~~text
Inventory pod
  → Kubernetes Service / egress NAT
  → L4 TCP Load Balancer
  → RabbitMQ node:5671 (AMQPS)
~~~

Verify across this path:

1. The LB operates as **TCP/TLS passthrough** (or cleanly terminates/re-encrypts TLS as designed), never as an HTTP proxy over AMQP 0-9-1.
2. LB TCP idle timeouts, draining windows, and rollouts never undercut heartbeat traffic intervals.
3. DNS updates, TTLs, and existing connections after failover: **DNS changes never force already-open TCP sockets onto a new node**.
4. Kubernetes NetworkPolicies, security groups, and firewalls permit **reconnect traffic**, not just initial connections.
5. AMQPS verifies CA trust chains, hostnames/SNIs, and cert expiry; new DNS names/IPs must satisfy hostname verification.
6. Target broker nodes have running AMQP listeners and aren't drained or out of service.
7. Reconnects enforce **pod-level delay + jitter**, preventing 500 pods from retrying every 50 ms simultaneously.

Never disable certificate verification (`--insecure` or trust-all `sslSocketFactory`) to "stop reconnect storms." Fix broken CA/SNI/cert rotations cleanly—insecure retries convert an availability bug into a security incident.

### 5.5. Node Heartbeats, Erlang `net_ticktime`, and Client Heartbeats Differ

| Mechanism | Scope | Never Use As Substitute For |
| --- | --- | --- |
| AMQP heartbeat | Consumer TCP connection ↔ RabbitMQ node | Raft membership or inter-node health |
| Erlang `net_ticktime` | Node ↔ node inside cluster | Client TCP idle/heartbeat checks |
| Quorum Raft consensus | Leader/followers of one quorum queue | App TLS or ACL verification |
| Kubernetes liveness/readiness | Pod container health | End-to-end business transaction progress |

A cluster partition can cost a quorum queue its majority and cancel consumers even while client TCP sockets stay open. Conversely, a broken ingress LB disconnects consumers while Raft stays spotless. **Never tune `net_ticktime` to cure a Java Client LB idle timeout.**

## 6. Queue Lifecycles: Why Do Queues Vanish After Reconnect?

### 6.1. Durable, Exclusive, Auto-Delete, and `x-expires`

| Property | Queue Lifetime | Impact When Consumer Reconnects |
| --- | --- | --- |
| `durable=true` | Queue definition survives broker restarts per queue type | Does not automatically imply replication or HA |
| `exclusive=true` | Bound strictly to **declaring connection**; closes/deletes when connection drops | Reconnect opens a new connection, so old queue vanishes |
| `auto-delete=true` | Deletes once the **last registered consumer** disappears | Cancels or disconnects can trigger queue deletion |
| `x-expires` / queue TTL | Deletes queue after sitting unused | Prolonged offline periods erase the queue before recovery |
| `x-queue-type=quorum` | Replicated Raft durable work queue; disallows exclusive/auto-delete | Requires healthy majority and members |
| Server-named queue | Broker generates a fresh random name when declared empty | Never hardcode prior name across reconnects |

**Note:** `auto-delete` deletes the queue when its last consumer leaves—it is **not** message TTL (`x-message-ttl`). `x-expires` deletes the **queue itself** after disuse; message TTL expires **messages** rather than cancelling consumers via queue removal.

### 6.2. Anti-Pattern: Exclusive Queues with Fixed Names

~~~java
// ANTI-PATTERN for multi-pod apps with reconnects:
channel.queueDeclare(
    "order.reply.shared", false, true, true, null);
~~~

Pod A creates the exclusive queue, blocking Pod B with `RESOURCE_LOCKED`. When A disconnects, the broker deletes the queue—or another pod races during cleanup, triggering **404/405/406 errors and recovery storms**.

**Match design to purpose:**

- **Business work queues** for multiple consumers: `durable`, non-exclusive, non-auto-delete (use quorum queues for replicated HA).
- **Ephemeral per-connection reply queues:** `exclusive`, `auto-delete`, **server-named**, never sharing fixed names across pods.
- **Direct Reply-to** or RPC patterns when temporary queues aren't wanted (explicitly accepting reply durability trade-offs).

### 6.3. Server-Named Queues and Topology Recovery

~~~java
// Dedicated temporary reply/test queue: broker assigns random name.
String replyQueue = channel.queueDeclare(
    "", false, true, true, null).getQueue();

// Consume the EXACT returned name on the current connection.
channel.basicConsume(replyQueue, true, replyConsumer);
~~~

Java Client topology recovery tracks server-named queues/renames across reconnects—but strictly for **entities tracked in its topology cache** within documented limits. Never persist `replyQueue` into a config database for reuse across restarts, because the old queue died and recovery issues a different name.

If **RPC replies must survive consumer pod restarts**, ephemeral exclusive/auto-delete queues won't suffice. Build durable response stores, `correlationId`s, timeouts/`UNKNOWN` handling, and clear reconnect semantics instead.

### 6.4. Broker Cancellation on Queue Deletion Even With Healthy Networking

Suppose an operator or IaC script deletes `orders.work.q` mid-flight:

~~~mermaid
sequenceDiagram
    participant O as Provisioner/Operator
    participant B as RabbitMQ
    participant C as Java consumer
    O->>B: queue.delete(orders.work.q)
    B-->>C: basic.cancel (consumer_cancel_notify)
    Note over C: Connection may remain OPEN
    C->>B: queue.declare-passive?
    B-->>C: 404 NOT_FOUND, channel closes
~~~

**Common mistake:** `handleCancel` blindly calls `basicConsume` on the missing queue → infinite 404s and closed channels while a retry timer keeps looping. Proper response:

1. Mark the listener **DEGRADED** / unready per policy.
2. Check queue, vhost, policy, and provisioning ownership, and audit who deleted it.
3. For business queues, **never ad-hoc recreate** with guessed classic/quorum arguments.
4. Re-provision via **authorized IaC/`RabbitAdmin`/provisioner** verifying bindings, type, and quorum members.
5. Once topology is healthy, register the consumer **exactly once** and verify with a test event ID.

For `auto-delete` reply queues, client recovery may auto-redeclare and re-subscribe, **understanding old in-flight replies are gone**. Never promise RPC data safety just because the callback fired again.

## 7. What Java Client Auto-Recovers—and What It Does Not

RabbitMQ Java Client 4.0+ enables **automatic connection recovery** and **topology recovery** by default (present in 5.x as well). Following an I/O, socket, or heartbeat failure, recovery executes:

1. Opens a fresh TCP/TLS/AMQP connection.
2. Restores connection-level listeners.
3. Reopens channels and restores channel listeners.
4. Restores `basic.qos`/prefetch, publisher confirm, and transaction settings.
5. With topology recovery enabled, redeclares cached exchanges/queues/bindings and **re-registers consumers**.

~~~mermaid
flowchart LR
    A["Connection lost"] --> B["Network recovery delay"]
    B --> C{"Reconnect OK?"}
    C -->|No| B
    C -->|Yes| D["Restore channels + QoS"]
    D --> E["Topology recovery"]
    E --> F["Recover consumers"]
    F --> G["Observe consume-ok / event IDs"]
~~~

### 7.1. Failures That Do Not Auto-Recover

| Scenario | Does Java Client Auto-Recover? | Notes |
| --- | --- | --- |
| Unexpected socket close / missed heartbeat **after connecting** | **Yes**, when auto recovery is enabled | Default interval ~5 s |
| **Initial connection** fails in `newConnection` | **No** | App bootstrap needs bounded retry + backoff |
| Channel closed by `404 NOT_FOUND` or `406 PRECONDITION_FAILED` | **Does NOT auto-recover protocol-closed channels** | Fix topology or ACK/protocol error |
| App explicitly calls `connection.close()` or `channel.close()` | Deliberate closes never auto-recover | Never close resources managed for recovery by mistake |
| Broker sends `basic.cancel` while connection stays open | Does not mean connection recovery started | Investigate queue/lifecycle; reconcile via owner |
| Publishes attempted while connection is down/recovering | **NOT buffered or replayed by Java Client** | Use publisher confirms + durable outbox with same `eventId` |

**Critical warning:** automatic connection recovery **does not turn AMQP 0-9-1 publishing into a durable outbox**. `basicPublish` can fail or end `UNKNOWN` during outages; producers must persist events before sending, verify confirms/returns, and retry idempotently.

### 7.2. Double Recovery Sparks Infinite Loops

~~~text
Connection lost
  Java Client reconnects + restores basic.consume(tag="inventory-1")
  Application recovery listener ALSO calls basicConsume(tag="inventory-1")
  Broker sees duplicate consumer tag on recovering connection
  Connection-level protocol error
  Java Client reconnects
  Application again calls basicConsume(...)
  ... loops forever
~~~

The Java Client docs explicitly warn: **never manually re-register consumers when topology recovery is enabled**. Implement manual recovery only with **topology recovery turned off** (or verified failure of auto-recovery) guarded by exclusive single-owner registration.

### 7.3. Pick Exactly One Recovery Owner

| Stack | Who Owns Reconnect / Consumer Recovery? | What Not to Do |
| --- | --- | --- |
| Raw Java Client AMQP 0-9-1 | **Java Client** auto connection/topology recovery | Never add a duplicate `basicConsume` timer |
| Java Client with custom controlled lifecycle | **Application** (disable topology recovery before self-subscribing) | Never run both mechanisms concurrently |
| Spring AMQP | **Spring `ConnectionFactory` / listener container / `RabbitAdmin`** | Never force underlying Java auto-recovery back on |
| Kubernetes Deployment/Operator | Kubernetes manages pods/processes | Never treat pod restarts as fixes for 404 queues or 403 ACLs |

Layered ownership can coexist (Kubernetes manages pods, Spring manages AMQP), yet **never let two owners manage the same consumer registration on one connection**.

## 8. Java Client: Self-Recovering Consumer Logging Proper Callbacks

Example targeting **Java 17, RabbitMQ Java Client 5.x, AMQP 0-9-1**. In the lab, provisioning has already created:

~~~text
Vhost         /orders-lab
Queue         orders.work.q (durable, non-exclusive, non-auto-delete)
Exchange      orders.work.x (direct)
Routing key   orders.work
Consumer role read on orders.work.q
Publisher role write on orders.work.x
Message ID    stable across retries and recovery
~~~

The program **never declares or mutates queue types** under consumer permissions. It registers **one consumer**, letting Java Client auto-recover; broker cancellations log an alert requiring operator/supervisor reconciliation rather than blindly calling `basicConsume`.

### 8.1. Maven Dependencies

~~~xml
<dependencies>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.28.0</version>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.7</version>
  </dependency>
</dependencies>
~~~

Versions above are **illustrative build coordinates**; follow your project BOM and security approvals rather than assuming latest versions. In Spring Boot apps, rely on Boot's BOM instead of overriding `amqp-client` versions manually.

### 8.2. PostgreSQL Schema for Business Completion and Idempotency

~~~sql
-- Pre-provisioned via migration; never CREATE TABLE from consumer runtime.
CREATE TABLE consumer_inbox (
    event_id VARCHAR(128) PRIMARY KEY,
    sha256 VARCHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE orders_applied (
    event_id VARCHAR(128) PRIMARY KEY
        REFERENCES consumer_inbox(event_id),
    outcome VARCHAR(32) NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

This creates a **synthetic side effect** safe for testing rather than real payment/inventory mutations. Both `INSERT`s run inside the **same transaction**; duplicate deliveries skip applying effects twice. External side effects (email/payment gateways) require provider idempotency keys or outbox patterns.

### 8.3. `RecoveringOrdersConsumer.java`

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DefaultConsumer;
import com.rabbitmq.client.Envelope;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RecoveringOrdersConsumer {
    private static final String QUEUE = "orders.work.q";

    static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing environment variable " + name);
        }
        return value;
    }

    static String sha256(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    static void applyOnceInDatabase(
            String eventId, byte[] body) throws Exception {
        // Synthetic DB effect; never touches real payments or inventory.
        String hash = sha256(body);

        try (var db = DriverManager.getConnection(
                required("JDBC_URL"),
                required("JDBC_USER"),
                required("JDBC_PASSWORD"))) {
            db.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement statement =
                         db.prepareStatement("""
                             INSERT INTO consumer_inbox(event_id, sha256)
                             VALUES (?, ?)
                             ON CONFLICT (event_id) DO NOTHING
                             """)) {
                    statement.setString(1, eventId);
                    statement.setString(2, hash);
                    inserted = statement.executeUpdate();
                }

                if (inserted == 1) {
                    try (PreparedStatement statement =
                             db.prepareStatement("""
                                 INSERT INTO orders_applied(event_id, outcome)
                                 VALUES (?, 'APPLIED')
                                 """)) {
                        statement.setString(1, eventId);
                        statement.executeUpdate();
                    }
                } else {
                    // Same eventId with mismatched body signals a contract violation.
                    String priorHash;
                    try (PreparedStatement statement =
                             db.prepareStatement("""
                                 SELECT sha256 FROM consumer_inbox
                                 WHERE event_id = ?
                                 """)) {
                        statement.setString(1, eventId);
                        try (var rows = statement.executeQuery()) {
                            if (!rows.next()) {
                                throw new IllegalStateException(
                                    "Missing dedup row");
                            }
                            priorHash = rows.getString(1);
                        }
                    }
                    if (!hash.equals(priorHash)) {
                        throw new IllegalArgumentException(
                            "Same eventId with different body");
                    }
                }
                db.commit(); // ACK runs ONLY after commit succeeds.
            } catch (Exception ex) {
                db.rollback();
                throw ex;
            }
        }
    }

    static String reason(ShutdownSignalException cause) {
        return cause == null ? "unknown"
            : cause.getMessage();
    }

    public static void main(String[] args) throws Exception {
        String uri = required("RMQ_CONSUMER_AMQP_URI");
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(5_000);
        factory.setRequestedHeartbeat(20);
        factory.setNetworkRecoveryInterval(10_000);

        // SINGLE owner: Java Client handles connection + consumer recovery.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        if (uri.startsWith("amqps://")) {
            factory.enableHostnameVerification();
            // JVM truststore/CA must be securely configured.
        }

        AtomicBoolean consumerRegistered =
            new AtomicBoolean(false);
        CountDownLatch stop = new CountDownLatch(1);
        Runtime.getRuntime().addShutdownHook(
            new Thread(stop::countDown));

        // Initial newConnection failures are NOT auto-recovered;
        // bootstrap/orchestrator must retry with backoff.
        try (Connection connection =
                 factory.newConnection("inventory-consumer-lab");
             Channel channel = connection.createChannel()) {

            connection.addShutdownListener(cause ->
                System.err.printf("%s connection-shutdown %s%n",
                    Instant.now(), reason(cause)));

            channel.addShutdownListener(cause -> {
                consumerRegistered.set(false);
                System.err.printf("%s channel-shutdown %s%n",
                    Instant.now(), reason(cause));
            });

            if (connection instanceof Recoverable recoverable) {
                recoverable.addRecoveryListener(new RecoveryListener() {
                    @Override
                    public void handleRecoveryStarted(
                            Recoverable source) {
                        consumerRegistered.set(false);
                        System.err.println(
                            "RECOVERY_STARTED");
                    }

                    @Override
                    public void handleRecovery(
                            Recoverable source) {
                        // Topology recovery restores basic.consume automatically.
                        // NEVER call channel.basicConsume here.
                        System.err.println(
                            "CONNECTION_RECOVERED");
                    }
                });
            }

            channel.basicQos(20);

            DefaultConsumer consumer = new DefaultConsumer(channel) {
                @Override
                public void handleConsumeOk(String tag) {
                    consumerRegistered.set(true);
                    System.out.println(
                        "CONSUME_OK tag=" + tag);
                }

                @Override
                public void handleCancel(String tag)
                        throws IOException {
                    consumerRegistered.set(false);
                    System.err.println(
                        "BROKER_CANCEL tag=" + tag
                        + " -> investigate queue/timeout/leader");
                    // Do NOT blindly call basicConsume again:
                    // first confirm whether queue exists and is healthy.
                }

                @Override
                public void handleCancelOk(String tag) {
                    consumerRegistered.set(false);
                    System.out.println(
                        "CLIENT_CANCEL_OK tag=" + tag);
                }

                @Override
                public void handleShutdownSignal(
                        String tag,
                        ShutdownSignalException cause) {
                    consumerRegistered.set(false);
                    System.err.println(
                        "CONSUMER_SHUTDOWN tag=" + tag
                        + " reason=" + reason(cause));
                }

                @Override
                public void handleDelivery(
                        String tag,
                        Envelope envelope,
                        AMQP.BasicProperties props,
                        byte[] body) throws IOException {
                    long deliveryTag = envelope.getDeliveryTag();
                    String eventId = props.getMessageId();

                    if (eventId == null || eventId.isBlank()) {
                        // ONLY when DLX/parking is verified.
                        getChannel().basicReject(deliveryTag, false);
                        return;
                    }
                    try {
                        applyOnceInDatabase(eventId, body);
                    } catch (SQLException sqlEx) {
                        // Avoid hot requeues. Quarantine/DLX paths must be
                        // provisioned and verified on the right queue.
                        System.err.println(
                            "DB_ERROR eventId=" + eventId);
                        getChannel().basicReject(deliveryTag, false);
                        return;
                    } catch (Exception ex) {
                        // Never mis-ACK when outcomes are uncertain.
                        System.err.println(
                            "PROCESSING_ERROR eventId=" + eventId
                            + " class=" + ex.getClass().getSimpleName());
                        getChannel().basicReject(deliveryTag, false);
                        return;
                    }
                    // Isolate ACK OUTSIDE processing catch block:
                    // if ACK drops over network, never reject an already-committed
                    // DB delivery; deduplicate by eventId on redelivery.
                    getChannel().basicAck(deliveryTag, false);
                    System.out.println(
                        "BUSINESS_COMMITTED eventId=" + eventId
                        + " redeliver=" + envelope.isRedeliver());
                }
            };

            // Register ONCE at startup; never re-subscribe inside callbacks.
            channel.basicConsume(QUEUE, false, consumer);

            while (stop.getCount() != 0) {
                // Demo health observation: every 5 s.
                if (!consumerRegistered.get()) {
                    System.err.println(
                        "CONSUMER_NOT_READY - inspect broker/client");
                }
                stop.await(5, java.util.concurrent.TimeUnit.SECONDS);
            }
        }
    }
}
~~~

### 8.4. What This Example Covers—and What It Omits

**Included:**

- Exactly **one** `basicConsume` call at startup; Java Client handles post-disconnect recovery.
- Distinct logging for `handleConsumeOk`, broker `handleCancel`, client `handleCancelOk`, consumer shutdown, and connection recovery.
- Proposed heartbeat 20s, reconnect interval 10s, and connection timeout 5s—all **lab starting values requiring measurement**.
- Manual ACK **post-DB commit** alongside durable inbox deduplication blocking duplicate synthetic effects.
- Broker cancel marks health degraded rather than blindly re-registering.

**Still needed for production:**

- Real readiness integration (not `println`) and alerting when a consumer cancels while the socket stays open; `handleCancel` won't self-heal a deleted queue.
- Provisioned/verified DLX/parking and **replay runbooks** via IaC. Note this demo calls `basicReject(..., false)` on DB errors to avoid hot loops—without a DLX that drops messages, so **never run without a verified DLX**, and in production route transient SQL failures through delayed retries with clear ownership.
- In Spring AMQP, **never run this raw Java Client recovery setup alongside a Spring listener container**; Spring owns connection/recovery management.
- When an external deletion triggers cancellation with an open socket, trigger **controlled topology reconciliation** decoupled from connection recovery rather than inside callbacks.
- Never treat `BUSINESS_COMMITTED` log lines alone as permanent proof; reconcile DB ledgers by `eventId` against producer-confirmed IDs during incidents.

### 8.5. Reading Callback Sequences Instead of Counting Raw Exceptions

~~~text
Case A: Genuine network drop, clean auto-recovery
  connection-shutdown
  RECOVERY_STARTED
  CONNECTION_RECOVERED
  CONSUME_OK (topology recovery)
  deliveries resume

Case B: Queue deleted, connection intact
  BROKER_CANCEL
  CONSUMER_NOT_READY
  (no RECOVERY_STARTED)
  → provision topology and re-register in controlled fashion

Case C: Duplicate recovery implementations
  RECOVERY_STARTED
  CONNECTION_RECOVERED / CONSUME_OK
  application manually calls basicConsume with identical tag
  connection/channel protocol error
  RECOVERY_STARTED ...
~~~

Exact callback order and timestamps can vary across threads and abrupt drops. Treat these sequences as **diagnostic patterns** rather than rigid invariants, verifying `reply-code`, registration state, and broker consume confirmation.

## 9. Stopping Recovery Storms: Delays, Jitter, and Rate Budgets

### 9.1. Auto-Recovery Interval vs. Initial Connection Retries

Java Client's `setNetworkRecoveryInterval(10_000)` only applies **after a connection opened and dropped**, not when initial `newConnection` fails. Deploying 200 pods at once:

~~~text
Wrong:
  while(true) {
    try { newConnection(); } catch(...) {}
  }
  → TCP SYN / TLS handshake storm while broker is down

Better:
  bounded bootstrap retries with exponential backoff + jitter
  → alert if deadline exceeded
  → expose unavailable via process readiness
~~~

Backoff formula for bootstrap/reconciliation:

\[
d_n = \min(d_{\max}, d_0 2^{n-1}) \times U(0.8,\;1.2)
\]

where `U(a, b)` adds random multiplicative jitter—for example `d0=2s`, `dmax=30s`, total startup deadline `120s`, failing cleanly so the orchestrator applies its restart policy. **Never** use 0 ms delays between retries.

### 9.2. Keep Health Probes from Sparking Restart Loops

Never write a Kubernetes `livenessProbe` demanding "consumer count > 0 every second" that restarts pods every few seconds during a RabbitMQ failover:

1. Reconnecting requires heartbeat detection + reconnect + topology recovery time.
2. Failing liveness probes kills pods → opening fresh connections and spamming redeliveries.
3. Hundreds of pods restarting simultaneously hammer recovering brokers.

Design cleanly:

- **Liveness:** proves the process isn't deadlocked and its event loop responds.
- **Readiness:** proves connected + consumer registered + queue reachable with sensible grace periods/hysteresis.
- **Startup probe:** allows adequate time after rolling deploys to reach brokers.
- **SLO alerts:** fire when consumers or ACK rates drop for minutes rather than on single scrapes.

Reasonable grace periods must **never** mask permanently cancelled consumers. If `BROKER_CANCEL` persists past its deadline, readiness turns red and pages on-call.

### 9.3. Shared Publisher/Consumer Connections Risk Deadlocks

When RabbitMQ hits memory or disk resource alarms, sharing **one TCP connection** between producers and consumers subjects consumer ACKs to socket flow-control throttling—blocking queue draining and preventing resource recovery.

For critical workloads, configure **separate connections for producers and consumers** so publisher blocks never stall ACKs. In Spring AMQP, enable a dedicated publisher connection factory on `CachingConnectionFactory` and listen for `ConnectionBlockedEvent`/`ConnectionUnblockedEvent`.

Never mistake resource alarms for networking bugs and slash heartbeats. Correlate free disk, memory alarms, `connection.blocked`, and confirm latency in the same time window.

## 10. Spring AMQP: Single Owner for Connections and Listener Recovery

Spring AMQP manages connections, channels, and consumers via `CachingConnectionFactory` and `SimpleMessageListenerContainer`/`DirectMessageListenerContainer`, providing built-in **self-recovery** on disconnects alongside `RabbitAdmin` infrastructure redeclaration.

**Critical rule:** Although raw RabbitMQ Java Client enables auto-recovery by default, **Spring AMQP intentionally disables it** on managed connection factories—never re-enable it to mix two recovery engines. Spring docs warn that dual recovery triggers `AutoRecoverConnectionNotCurrentlyOpenException` and erratic reconnects.

### 10.1. Minimal Boot Configuration

~~~yaml
spring:
  rabbitmq:
    # Host/port/vhost/user/password/TLS supplied via env + secrets.
    requested-heartbeat: 20s
    connection-timeout: 5s
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 50
        missing-queues-fatal: true
~~~

These are **lab starting points**, not universal tuning across networks. If custom `SimpleRabbitListenerContainerFactory` or `DirectRabbitListenerContainerFactory` beans exist, verify **effective factory configuration** because YAML settings may be overridden.

Spring `acknowledge-mode: auto` means **container ACKs after clean listener return**, never AMQP `autoAck=true`. Crashes between DB commit and ACK still trigger redelivery, requiring durable idempotency.

### 10.2. `missingQueuesFatal=true` vs. `false`

| Value | When Configured Queue Is Missing | When to Use |
| --- | --- | --- |
| `true` (usual SMLC default) | Startup/recovery treats missing queues as fatal and stops the container | Business durable work queues must be pre-provisioned; topology errors must page loudly |
| `false` | Container retries passive declares with backoff until queue appears | Async topology provisioning or temporary/auto-delete queues recreated elsewhere |

**Trap:** setting `missingQueuesFatal=false` on a permanently deleted business queue **never recreates the queue**. Pods simply sit Running while spamming "recovering consumers" forever. Pair with readiness/alerts and topology ownership so once IaC recreates the right queue type/bindings, containers reattach cleanly.

Other influential Spring container properties:

| Container Property | Role |
| --- | --- |
| `declarationRetries` | Retry count for passive queue declaration |
| `failedDeclarationRetryInterval` | Wait interval between failed declarations |
| `retryDeclarationInterval` | Interval when retrying **partially missing** queues |
| `recoveryInterval` | Fixed interval for restarting consumers on non-fatal errors |
| `recoveryBackOff` | `BackOff` replacing `recoveryInterval` (mutually exclusive) |
| `mismatchedQueuesFatal` | Enforces queue argument/type checks per container config |
| `possibleAuthenticationFailureFatal` | Fails fast vs. retries certain startup auth errors |
| `autoDeclare`/`rabbitAdmin` | Enables framework infrastructure declaration when authorized |

Never set `possibleAuthenticationFailureFatal=false` to "keep retrying until login works" on expired credentials—it causes auth storms and hides security regressions.

### 10.3. SMLC Factory with Explicit Backoff and Ownership

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.util.backoff.FixedBackOff;

@Configuration(proxyBeanMethods = false)
public class ResilientOrdersListenerConfiguration {
    @Bean("ordersListenerFactory")
    public SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(50);

        // Strictly for pre-provisioned queues required to exist.
        factory.setContainerCustomizer(container -> {
            container.setMissingQueuesFatal(true);
            container.setMismatchedQueuesFatal(true);
            container.setDeclarationRetries(3);
            container.setFailedDeclarationRetryInterval(5_000);

            // Non-fatal reconnects: 5s, bounded attempts for lab.
            // Production may allow unlimited retries with alerts/circuit breakers.
            container.setRecoveryBackOff(
                new FixedBackOff(5_000L, 24L));
        });
        return factory;
    }
}
~~~

**Meaning:** on non-fatal failures, the container retries restarting consumers per `FixedBackOff(5000, 24)`; exhausting the budget requires supervision/alerts instead of silent infinite retries. **Fatal errors** (like a missing queue under `missingQueuesFatal=true`) halt the container sooner without running reconnect backoff forever.

Verify exact method names (`setContainerCustomizer`, `setRecoveryBackOff`, `setMismatchedQueuesFatal`) against your deployed Spring AMQP version. Notice `DirectRabbitListenerContainerFactory` differs from SMLC (using e.g. `monitorInterval`)—never apply SMLC settings to DMLC blindly.

### 10.4. Practical Listener: Commit Then Let Container ACK

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class InventoryOrdersListener {
    private final InventoryWorkService service;

    public InventoryOrdersListener(InventoryWorkService service) {
        this.service = service;
    }

    @RabbitListener(
        queues = "orders.work.q",
        containerFactory = "ordersListenerFactory",
        id = "inventoryOrdersListener")
    public void onEvent(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException(
                "Cannot process event without eventId");
        }

        // Transactional service bean commits before returning.
        service.applyOnce(eventId, message.getBody());
        // Spring AUTO ACKs after clean listener return.
    }
}
~~~

~~~java
public interface InventoryWorkService {
    /**
     * Implementation uses @Transactional; inside ONE transaction:
     * 1. Claim unique eventId via durable constraint;
     * 2. If absent: apply business effect;
     * 3. Commit before returning;
     * 4. If already present: skip duplicate effect.
     */
    void applyOnce(String eventId, byte[] payload);
}
~~~

**Common post-reconnect bug:** a listener calls `executor.submit(...)` and returns right away. Spring AUTO **ACKs before DB work finishes**, losing work if the pod crashes. True async execution needs manual/async ACK lifecycles, channel ownership, timeouts, outbox/inbox, and idempotency—never merely `@Async`.

### 10.5. Observing Spring Consumer Lifecycle Events

Spring publishes diagnostic application events:

- `ListenerContainerConsumerFailedEvent`: carries `reason`, `throwable`, and `fatal` flag distinguishing startup failures from non-fatal recoveries.
- `AsyncConsumerStartedEvent`, `AsyncConsumerRestartedEvent`, `AsyncConsumerStoppedEvent`: container start/restart/stop events (some SMLC-specific).
- `ConsumeOkEvent`: broker confirmed subscription with queue name and consumer tag.
- `MissingQueueEvent`: listener could not find configured queue.
- `ConnectionBlockedEvent`/`ConnectionUnblockedEvent`: broker flow control / resource alarms.

Failure telemetry listener example:

~~~java
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public final class RabbitConsumerLifecycleEvents {
    @EventListener
    public void consumerFailed(
            ListenerContainerConsumerFailedEvent event) {
        System.err.printf(
            "consumer_failed fatal=%s reason=%s error=%s%n",
            event.isFatal(),
            event.getReason(),
            event.getThrowable() == null ? "none"
                : event.getThrowable()
                    .getClass().getSimpleName());
        // Production: low-cardinality counters,
        // alerts, and readiness transitions per policy.
    }
}
~~~

**Never write an event listener calling `container.start()` inside that callback.** Containers manage recovery natively; fatal failures require fixing config, queues, or ACLs—looping restarts inside callbacks triggers CPU/log storms and masks the first causal error.

### 10.6. Spring with Broker-Named (Temporary) Queues

For server-named/`AnonymousQueue` setups, `RabbitAdmin` creates a **new `actualName`** after connection resets; bind the listener container to the **`Queue` bean object** (`container.setQueues(queue)`) rather than a hardcoded string captured from startup:

~~~java
@Bean
public org.springframework.amqp.core.Queue tempReplyQueue() {
    return new org.springframework.amqp.core.Queue(
        "", false, true, true);
}
~~~

Pair `setQueues(tempReplyQueue)` with `missingQueuesFatal(false)` strictly for ephemeral queues designed this way. **Never apply this to durable business queues**, as deleting the queue when the last consumer drops destroys backlogs.

## 11. Quorum Leader Failover, Single Active Consumer, and Cancellations

### 11.1. Quorum Availability ≠ TCP Availability

A consumer TCP socket can stay healthy against RabbitMQ node A while a quorum queue moves leadership to node B—or loses majority when two members go offline:

1. The broker may pause deliveries, recover, or cancel consumers depending on reason/capabilities.
2. Java/Spring may reconnect or re-register consumers.
3. Unacked deliveries on affected channels/connections redeliver.
4. Confirm/delivery latencies rise during elections and catch-up.
5. With majority intact, recovery finishes smoothly; **without majority**, never assume the queue stays operational.

~~~bash
# Read-only commands with appropriate staging/production privileges:
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p /orders orders.work.q
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged consumers
~~~

**Never try curing quorum outages by dialing up Java reconnect frequency:** rapid reconnects against a minority queue waste resources without restoring availability. Restore healthy members, networking, and disk headroom first.

### 11.2. Single Active Consumer (SAC) and Exclusive Consumers

| Mode | Meaning | Failover Behavior |
| --- | --- | --- |
| Normal competing consumers | Multiple consumers share deliveries | When one drops, peers continue |
| `x-single-active-consumer=true` | Broker picks **one active** consumer; others stand by | Standby promotes when active drops; inactive standbys aren't bugs |
| Exclusive consumer | Single consumer holds exclusive read access | Extra consumers get rejected while owner stays alive |
| Exclusive queue | Queue belongs to one connection and deletes on disconnect | Unsuitable for multi-pod durable work queues |

Under SAC, **`consumers > 1` never means `active consumers > 1`**. Seeing "A cancelled, B promoted" reflects healthy SAC failover—monitor delivery/ACK continuity and active consumer flags instead of restarting pods.

With exclusive consumers, never set `concurrency=8` and wonder why 7 subscriptions fail; Spring SMLC exclusive mode generally requires `concurrency=1`.

### 11.3. Do Not Force Failover Cancellations Blindly

Replicated queues may emit cancel notifications depending on client/queue-type failover rules. Avoid mechanically copying legacy arguments like `x-cancel-on-ha-failover` onto 4.x quorum queues. Check exact version support and test leader failovers in staging if apps rely on cancel callbacks.

### 11.4. Distinguishing Real Network Recovery from Deployment Restart Loops

An app closing its connection every time readiness flickers generates "network recovery" logs even over lossless networks. Inspect:

- Pod/container restart counts and JVM uptime.
- Connection `clientProvidedName` shifting per pod UID.
- Broker logs: remote peer closing cleanly vs. missed heartbeats.
- `@RabbitListener` lifecycle events and Spring Context shutdowns.
- Kubernetes `livenessProbe` timeouts, `failureThreshold`, and rolling surge rates.

Keep **connection names stable per service instance** to correlate broker and app logs without using them as business IDs.

## 12. Observability: Separating Connection Churn from Healthy Consumer Recovery

### 12.1. Four Monitoring Layers

~~~mermaid
flowchart LR
    APP["Java/Spring app<br/>cancel/recovery events,<br/>DB commits + retries"] --> OBS["Dashboards & alerts"]
    NET["LB / DNS / TLS<br/>TCP resets, packet loss,<br/>idle timeouts"] --> OBS
    BR["RabbitMQ cluster<br/>consumers, channels,<br/>connections, alarms"] --> OBS
    Q["Queue / business<br/>ready, unacked,<br/>redeliver, ACK, eventId"] --> OBS
~~~

| Layer | Specific Signals | Purpose |
| --- | --- | --- |
| AMQP connection | Connect/disconnect/recovery-start/complete counters, connection age | Detect flapping sockets |
| Consumer lifecycle | `consume-ok`, broker `cancel`, container fail/restart, active subscriptions | Spot short-lived consumers |
| Queue state | Consumers per queue, Ready/Unacked, deliver/ACK/redeliver rates | Confirm work actually moves |
| Network | TCP resets, DNS errors, LB idle drops, RTT/loss, TLS handshake errors | Pinpoint network layer failures |
| Cluster | Quorum leader/members/majority, node restarts, alarms, disk/memory | Distinguish queue failover from networking |
| App business | Durable committed event IDs, duplicate counts, P95/P99 latency | Catch "false green" zero-commit states |
| Security | `ACCESS_REFUSED`, auth errors, cert expiry | Stop pointless reconnect loops on bad creds |

### 12.2. RabbitMQ Prometheus Plugin

~~~bash
# Enable per operational policy with proper permissions.
rabbitmq-plugins enable rabbitmq_prometheus
~~~

RabbitMQ exposes aggregated `/metrics` and filtered `/metrics/detailed`. On large-queue clusters, avoid indiscriminate per-object scraping; verify exact metric names on your target exporter/version.

Queue backlog PromQL:

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders", queue="orders.work.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="/orders", queue="orders.work.q"
}
~~~

ACK rate:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/orders", queue="orders.work.q"
  }[5m])
)
~~~

Redelivery rate:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/orders", queue="orders.work.q"
  }[5m])
)
~~~

**Consumer count** metrics appear in queue coarse or node families depending on scrape setup. Across multi-node clusters, never double-count the same queue gauge across exporter targets, and tag cluster labels so staging never blends into production `/orders/orders.work.q`.

### 12.3. Application-Level Counters

Instrument with **low-cardinality labels**:

~~~text
amqp_connection_recovery_started_total{service="inventory"}
amqp_connection_recovered_total{service="inventory"}
amqp_consumer_cancelled_total{queue="orders.work.q",reason="broker"}
amqp_consumer_failed_total{queue="orders.work.q",fatal="true"}
amqp_consumer_registration_count{queue="orders.work.q"}
orders_business_committed_total{event_type="order.created"}
orders_business_duplicate_total{event_type="order.created"}
~~~

These are **custom application metrics**, not built-in RabbitMQ metrics. Never attach `consumerTag`, `eventId`, or `connectionId` as Prometheus labels; keep IDs in structured logs, traces, and event ledgers.

### 12.4. Detecting "Flapping" over Time Windows

Sample SLO-aligned alert rules:

~~~text
ALERT consumer_flapping:
  Consumer cancellations/restarts >= 6 times in 5 minutes
  AND average active consumer count < target
  AND business completion rate falls behind ingress

ALERT no_progress:
  Queue ready + unacked > 0
  AND ACK rate < 1/s for 5 minutes

ALERT recovery_stalled:
  Time since last consumer cancellation > 2 minutes
  AND zero new consume-ok / durable completions
~~~

**Never page on "one consumer restart"**—brief failover is fine if SLOs hold. Conversely, if a TCP connection stays alive while consumers suffer permanent `basic.cancel`, alerts must watch **consumer registrations and business progress**, not just socket state.

### 12.5. Measuring Recovery Across Milestones

| Milestone | Time Formula | Meaning |
| --- | --- | --- |
| `T_detect` | Link outage onset → client/broker detection | Heartbeat / TCP failure detection |
| `T_reconnect` | Failure detected → AMQP connection reopened | Recovery delay + TCP/TLS/auth |
| `T_resubscribe` | Connection live → `consume-ok` accepted | Channel, topology, and binding recovery |
| `T_first_commit` | Outage onset → first post-recovery DB commit | Ultimate user-visible recovery |

If `T_reconnect` is tiny while `T_resubscribe` drags, inspect topology, ACLs, and duplicate registrations—not raw networking. If both are quick yet `T_first_commit` lags, check DB, prefetch, retry/DLX, and idempotency.

### 12.6. Total Registered Consumers vs. **Active Healthy** Consumers

A queue listing 8 registered consumers does not guarantee 8 working processors:

- Under `x-single-active-consumer=true`, only **one** is active while 7 sit idle.
- Consumers may be subscribed while worker threads or DB pools hang → low ACK/s.
- Consumers hitting errors/requeues produce high deliver rates with zero progress.
- Scrape intervals of several seconds miss rapid cancel/re-register flaps.

Always track **business completion counters, oldest outstanding age**, and per-`eventId` logs rather than declaring recovery from `consumer_count` alone.

## 13. Incident Runbook: Isolate → Recover → Reconcile

~~~mermaid
flowchart TD
    START["Consumer cancelled/recovering repeatedly"] --> S1["R0: Snapshot logs, broker/node/queue state"]
    S1 --> Q{"Connection down or broker basic.cancel?"}
    Q -->|Connection down| NET{"TCP/TLS/heartbeat/LB/alarms?"}
    Q -->|Broker cancel| TOP{"Queue deleted/auto-delete<br/>timeout/quorum failover?"}
    Q -->|Channel error| ERR["Read 403/404/405/406 reason"]
    NET --> FIXNET["Fix network/TLS/LB/backoff"]
    TOP --> FIXTOP["Reconcile topology/timeout/majority"]
    ERR --> FIXAPP["Fix ACL/queue contract/ACK"]
    FIXNET --> OWNER{"Single recovery owner?"}
    FIXTOP --> OWNER
    FIXAPP --> OWNER
    OWNER -->|"No"| DEDUP["Disable duplicate manual subscription"]
    OWNER -->|"Yes"| REC["Controlled restart/recovery"]
    DEDUP --> REC
    REC --> SMOKE["Consume ID + DB commit + ACK"]
    SMOKE --> AUDIT["Reconcile redelivery/outbox IDs<br/>SLOs and resource headroom"]
~~~

### R0 — Capture Symptoms Without Rushing to Restart Cluster

1. Record `incidentId`, UTC timestamp, RabbitMQ version/node/vhost/queue type, and service commit/deploy version.
2. Snapshot connection/channel/consumer states and broker close reasons before altering anything.
3. Log `consumerTag`, `handleCancel` vs. `handleCancelOk`, `ShutdownSignalException` reply codes, and stack traces.
4. Correlate Kubernetes pod restarts/`OOMKill`s, LB logs, TLS cert rotations, and DNS edits.
5. Count **broker-confirmed `eventId`s lacking durable business commits**, including retry/DLQ items.
6. Check disk/memory alarms and quorum majority; never substitute blind node restarts for diagnosis.

### R1 — Contain Damage and Prevent Reconnect Storms

1. If dozens of pods loop connecting to a missing queue or rejected ACL, **temporarily pause or scale down** failing consumers per authorization.
2. Under broker disk/memory pressure, throttle producer ingress via policy while keeping durable outboxes and confirms intact—never silently drop publishes.
3. For invalid TLS/secrets, fix secrets/CA/hostnames cleanly and slow retries instead of brute-forcing logins.
4. For deleted queues, never auto-recreate as classic when quorum is required; let topology owners re-provision properly.
5. For lost quorum majority, restore healthy cluster members/network before scaling consumers.
6. Never purge/delete queues, disable publisher confirms, or enable `autoAck` just to make charts look clean.

### R2 — Branch Root Cause by First Error

| Error / Signature | Mandatory Action |
| --- | --- |
| `missed heartbeats` on peers | Check negotiated heartbeat, RTT, packet loss, GC pauses, LB idle timeouts |
| Immediate TCP RST at LB | Fix LB timeouts, connection draining, and idle windows |
| TLS handshake error post-rotation | Fix truststore/CA/SNI/hostname; never bypass verification |
| `basic.cancel` on deleted queue | Re-provision via IaC; verify vhost, type, queue, bindings |
| `RESOURCE_LOCKED` | Separate exclusive reply-queue owners; drop shared fixed names |
| `ACCESS_REFUSED` | Fix ACLs/vhost/user with least privilege; never grant blanket admin |
| `PRECONDITION_FAILED` on declare | Diff queue args/type; never delete data-bearing queues recklessly |
| `PRECONDITION_FAILED` on ACK timeout/tag | Fix processing duration, ACK lifecycles, and timeouts |
| Java duplicate consumer-tag error | Remove manual re-subscribe while topology auto-recovery is active |
| Spring `AutoRecoverConnectionNotCurrentlyOpenException` | Ensure underlying Java auto-recovery isn't re-enabled |
| Quorum leader/majority unavailable | Inspect `quorum_status`, member placement, and alarms |

### R3 — Controlled Remediation, One Change at a Time

- Enforce **one** recovery owner so two schedulers never subscribe on the same connection.
- Fix root networking, TLS, proxy, topology, or ACL issues.
- Size heartbeats, backoff, and Kubernetes readiness to realistic recovery windows rather than aggressive sub-second timers.
- In Spring, align `missingQueuesFatal`, `recoveryBackOff`, and `RabbitAdmin` ownership; fix definitions in provisioning pipelines.
- Verify consumers handle duplicate `eventId`s idempotently and ACK strictly after durable commits.
- Route permanent failures to DLX/parking instead of hot-requeuing poison pills.

### R4 — Phased Recovery and Progress Verification

1. Start **one canary consumer** on an isolated lab queue or authorized synthetic path.
2. Verify `connection established → consume-ok` with zero cancellations over an observation window.
3. Publish a tracked event ID through the real exchange/binding with confirms and mandatory returns.
4. Confirm consumer receipt and **durable DB commit**.
5. Confirm clean manual/Spring `AUTO` ACK leaving no stuck pending records.
6. Scale concurrency up to load-tested bounds while tracking Ready/Unacked, P95/P99 latency, and DB load.
7. Keep alerts active if recoveries recur; halt rollout immediately if alarms, quorum health, or data integrity degrade.

### R5 — Drain Backlog and Reconcile

Given `B0` incomplete business events, ingress rate `λ`, and unique completion rate `μ_success`:

\[
T_{\mathrm{drain}} \approx
\frac{B_0}{\mu_{\mathrm{success}}-\lambda}
\quad\text{when}\quad \mu_{\mathrm{success}}>\lambda
\]

Example:

~~~text
Outstanding business IDs          120,000
New ingress rate                    400/s
Post-recovery successful commits  1,000/s
Net catch-up                        600/s
Ideal drain time                    200s (3 min 20 s)
~~~

This assumes steady throughput, **ignoring retries, DLX overhead, poison pills, DB locks, and outages**. If `μ_success ≤ λ`, backlogs cannot drain without expanding headroom or curbing ingress.

Post-cutoff reconciliation:

~~~text
Confirmed events = COMPLETED ∪ PENDING ∪ PARKED/TERMINAL

Every confirmed eventId must resolve to an approved outcome.
Every COMMITTED eventId must produce exactly one business side effect.
Every UNKNOWN eventId (lost confirm/ACK) needs an owner and deadline.
~~~

Never treat `messages_ready=0` as completion while Unacked, retry/DLQ queues, or TTL/overflow drops exist. **Publish ACK proves broker acceptance**, never destination DB commit.

### R6 — Preserve Evidence and Prevent Recurrence

- Write a postmortem timeline capturing initial trigger, impact, SLOs, recovered vs. cancelled events.
- Add alerts on consumer cancel/restart flaps, stalled DB commits, lost quorum majority, and disk alarms.
- Update checklists for cert/secret rotations, LB idle timeouts, and Kubernetes readiness/liveness.
- Periodically rehearse network cuts and quorum failovers **in isolated labs**—never kill production nodes ad hoc.
- Document queue owners, types, `exclusive`/`auto-delete` flags, recovery owners, and pending-ID reconciliation SLAs.
- Verify on every deploy that underlying Java auto-recovery stays disabled where Spring owns connections.

## 14. Data Safety When Networking Fails Right on the ACK/Confirm Boundary

### 14.1. Connection Drops Mid-Consumer Processing

~~~mermaid
sequenceDiagram
    participant P as Orders producer/outbox
    participant B as RabbitMQ quorum queue
    participant C as Inventory consumer
    participant DB as Inventory DB
    P->>B: Publish eventId=evt-202
    B-->>P: Publisher confirm ACK
    B->>C: basic.deliver evt-202 (unacked)
    C->>DB: BEGIN, update, COMMIT
    DB-->>C: COMMITTED
    Note over C,B: Connection breaks before basic.ack reaches broker
    B->>B: Requeue unacked delivery
    B->>C: Redeliver evt-202 after reconnect
    C->>DB: Check unique eventId
    DB-->>C: Already committed
    C-->>B: basic.ack
~~~

This is **not a RabbitMQ bug**: brokers lack atomic distributed transactions with app databases, so lost ACKs imply **at-least-once delivery**. Consumers must enforce:

1. Stable `eventId` across retries and redeliveries.
2. Durable inbox unique constraints—never an in-memory `HashSet`.
3. Business writes and inbox claims inside the **same DB transaction** (or external idempotency contracts).
4. Post-commit ACKs; on duplicate `eventId`, ACK cleanly **without repeating side effects**.
5. Clear separation between `PROCESSING_FAILED` and `ACK_OUTCOME_UNKNOWN` after mid-ACK disconnects—never reject on a broken channel.

### 14.2. Delivery Tags Reset on Reconnect

AMQP `deliveryTag`s are **channel-scoped**. Reopening a channel resets tag numbers on the broker. While RabbitMQ Java Client remaps/suppresses stale tags during auto-recovery, applications **must never rely on saved old tags to settle events**.

**Never** persist `deliveryTag` into a DB to `basicAck` post-reconnect. For async work, store `eventId`/business intent, track channel lifecycle cleanly, and ACK strictly on the **live delivery channel**. Old unacked messages redeliver naturally to surviving consumers.

### 14.3. Publisher Auto-Recovery Never Auto-Replays Lost Publishes

When a service also publishes:

~~~text
Orders outbox commit: evt-202
basic.publish evt-202
Connection breaks before confirm ACK arrives
Publish outcome = UNKNOWN

Java Client reconnects
  YET does NOT buffer or replay evt-202 automatically.

Orders outbox relay:
  Retains evt-202 as pending/unknown
  Retries with bounded backoff + publisher confirms + mandatory returns
  Preserves original eventId

Inventory consumer:
  Deduplicates evt-202 if delivered twice.
~~~

An **unroutable publish** can still receive a confirm ACK despite entering zero queues; pair `mandatory=true` with return callbacks. Blocked publisher connections from disk/memory alarms also trigger confirm timeouts—never mistake them for consumer bugs.

### 14.4. Consumer Cancel Does Not Automatically Requeue All In-Flight Items

Calling `channel.basicCancel(tag)` halts new pushes, while **in-flight deliveries still await ACK/NACK** rather than auto-requeuing solely from cancel. By contrast, closing a **channel or connection** on network/protocol faults requeues unacked messages.

Graceful shutdown sequence:

~~~text
Stop accepting NEW deliveries (basic.cancel)
  → wait bounded duration for in-flight work
  → commit DB and ACK on still-open channel
  → close channel/connection

If deadline expires:
  close channel
  → unacked deliveries redeliver later
  → idempotency blocks duplicate business effects
~~~

Never kill connections right after `basicCancel` and assume in-flight items settled cleanly, and never enable `autoAck=true` just to suppress redeliveries.

### 14.5. Retries, DLX, and Poison Messages Post-Recovery

Permanent errors trigger **exceptions → hot requeues**, looping every time connections cycle. Fixing network recovery without fixing poison handling leaves the queue wedged.

| Error Category | Correct Policy | What to Avoid |
| --- | --- | --- |
| Schema/permanent failure | Reject `requeue=false` **once parking/DLX is verified** | Infinite immediate retries |
| Transient DB/API failure | Delayed bounded retry or circuit breaker | Hammering a down DB at 1,000 retries/s |
| DB committed, ACK lost | Deduplicate by durable `eventId`, ACK new delivery | Applying business effects twice |
| Missing/unavailable queue | Re-provision / restore majority before recovering subscriptions | Auto-declaring wrong type and wiping data |
| `UNKNOWN` publisher confirm | Durable outbox + retry with same `eventId` | Minting a new UUID and dropping pending state |

On RabbitMQ 4.3+ quorum queues, remember `basic.nack(requeue=true)` does not increment `x-delivery-count`—never assume `delivery-limit` halts every NACK loop. Likewise, broker timeouts cancelling stalled consumers are **lifecycle bugs**, never solved by slashing delivery limits to dump messages faster into DLQs.

## 15. Consumer Cancellation & Recovery Test Matrix

| ID | Scenario | Lab / Staging Action | Required PASS Evidence |
| --- | --- | --- | --- |
| C01 | Baseline consumer | Register one long-lived consumer | Clean `consume-ok`, receives/commits/ACKs event |
| C02 | Client `basic.cancel` | Cancel consumer deliberately | `handleCancelOk`, connection open, in-flight items retained |
| C03 | Broker cancel via queue delete | Delete active **lab** queue | `handleCancel`, zero new deliveries, health DEGRADED |
| C04 | Queue recreated per contract | Provisioner rebuilds queue + binding | Reconcile creates **one** registration; smoke publish/consume works |
| C05 | Exclusive queue disconnect | Drop owner TCP socket | Old queue deleted; fixed name never reused blindly |
| C06 | Auto-delete last consumer | Cancel last test consumer | Queue deleted per spec; listener doesn't spin infinitely |
| C07 | Server-named reply queue | Drop owner connection and recover | Queue recreated with new cached name; stale name unused |
| C08 | Ultra-low AMQP heartbeat | Set 1–2s heartbeat in **lab** + jitter | Confirms false positives; banned in prod |
| C09 | Network cut post-connect | Sever lab TCP via netem/Toxiproxy | Java Client reconnects and recovers consumer **once** |
| C10 | Initial connect failure | Boot app while lab RabbitMQ is down | Bootstrap backoff handles retries cleanly |
| C11 | LB idle timeout | Set lab proxy idle limit below heartbeat traffic | Reproduces proxy RST; tuning heartbeat/proxy fixes it |
| C12 | Bad TLS cert rotation | Inject invalid CA/hostname in staging | Fails handshake cleanly without bypassing verification |
| C13 | Revoked read ACL | Strip read permission on lab queue | `ACCESS_REFUSED`, zero reconnect storms |
| C14 | Wrong queue name / vhost | Subscribe to nonexistent queue | `NOT_FOUND`, blocks false green, fixes topology |
| C15 | Queue argument mismatch | Redeclare test queue with altered type | `PRECONDITION_FAILED`, zero live data deleted |
| C16 | Duplicate manual recovery | Enable topology recovery + manual `basicConsume` with same tag | Lab exposes loop/tag collision; single owner fixes it |
| C17 | Deliberate channel close | App calls `channel.close()` | Not treated as network auto-recovery |
| C18 | Protocol channel error | Bad/double ACK in lab | Channel closes; connection recovery doesn't auto-heal it |
| C19 | Spring container recovery | Stop/start staging RabbitMQ node | Spring recovers cleanly with Java auto-recovery off |
| C20 | Spring `missingQueuesFatal=true` | Missing durable work queue | Container fails fast without silent hang |
| C21 | Spring `missingQueuesFatal=false` | Delayed temp queue creation | Container backs off and attaches once ready |
| C22 | Spring `mismatchedQueuesFatal` | Mismatched `x-queue-type`/args | Fails fast instead of silently creating classic queue |
| C23 | Spring consumer events | Brief TCP cut | `ListenerContainerConsumerFailedEvent` + `ConsumeOkEvent` logged |
| C24 | Quorum leader failover | Stop 1 member in 3-node staging cluster | Majority intact, consumers resume, zero confirmed IDs lost |
| C25 | Quorum lost majority | Stop 2 of 3 staging members | Gate fails loudly; never reports healthy |
| C26 | SAC standby consumer | 2 registrations under SAC | Only 1 active; standby promotes cleanly |
| C27 | Unacked during disconnect | Drop socket before ACK | Clean redelivery and post-recovery ACK |
| C28 | DB commit before ACK lost | Cut socket between commit and ACK | Duplicate delivery yet **one** business effect |
| C29 | `UNKNOWN` publisher confirm | Cut producer socket before confirm | Outbox retries same `eventId`; consumer deduplicates |
| C30 | Consumer ACK timeout | Block handler past **lab** timeout | Detects broker cancel/channel close per version |
| C31 | Prefetch + mass pod restart | N consumers × prefetch=200, restart lab | Bulk redeliveries reconciled with zero loss |
| C32 | Disk/memory alarm | Trigger isolated lab thresholds | Publishers block; distinguished from consumer network drops |
| C33 | Soak under load | 10-min soak post-fault | Stable consumers, ACK P95 within SLO, no storms |
| C34 | Cleanup and audit | Stop lab, retain incident artifacts | Zero prod data purged; confirmed IDs accounted for |

Cases C03, C08, C09, C12, C13, C15, C16, C18, C24–C25, C30, and C32 run **strictly on isolated lab/staging environments** with strict time/resource caps. Never pull cables, delete queues, or edit production ACLs just to "verify the bug."

### 15.1. Combined Acceptance Criteria

A remediation passes only when **all** hold simultaneously:

1. Zero abnormal consumer cancel/recovery loops across the observation window.
2. Consumer registration count matches concurrency/SAC contracts with zero duplicates.
3. Broker/queue shows right vhost, type, healthy majority, and least-privilege ACLs.
4. Reconnect completes within RTO without reconnect or auth storms.
5. Pre-outage unacked items commit/ACK cleanly or redeliver with idempotent deduplication.
6. Every producer-confirmed `eventId` reaches committed, pending, or terminal status.
7. DLQ/parking does not balloon from schema bugs and is never purged blindly.
8. Zero active disk/memory alarms, blocked connections, or DB saturation.
9. Readiness/alerts track live subscription & commit health—**never** turning green on raw socket connections alone.
10. Quorum/SAC failovers and peak loads pass staging soak tests against SLOs.

## 16. Guided Observable Hands-On Labs

### Lab A — Comparing `basic.cancel` vs. TCP Disconnect

**Goal:** recognize that cancellation differs from connection closure and avoid conflating callbacks.

1. Spin up a **lab** RabbitMQ node with durable/non-exclusive/non-auto-delete `orders.work.q`.
2. Start `RecoveringOrdersConsumer` using Java Client auto-recovery and broker-generated tags.
3. Publish 5 tracked messages with confirms and mandatory routing verification.
4. Record `handleConsumeOk`, consumer tag, connection name, and DB commits.
5. On an **auxiliary lab consumer**, call `channel.basicCancel(tag)`; confirm `handleCancelOk` fires while **the connection remains open**.
6. Check any in-flight unacked items post-cancel—verify they don't magically vanish or auto-requeue solely from cancel.
7. Inject a **network disconnect solely on the auxiliary lab connection**, recording `handleShutdownSignal`/`RecoveryListener` and contrasting with step 5.
8. Post-reconnect, verify `consume-ok` fires once with zero duplicate registrations.

**Pass:** clear timeline separating `CLIENT_CANCEL_OK`, `BROKER_CANCEL` (if triggered), `CONNECTION_SHUTDOWN`, and `RECOVERY_STARTED`.

### Lab B — Double Recovery Bug in Java Client

**Goal:** isolate failures caused by app-side re-registration rather than RabbitMQ failing to recover.

1. In an **isolated lab**, enable `automaticRecoveryEnabled=true` and `topologyRecoveryEnabled=true`.
2. Register the consumer once with a managed or generated tag.
3. Cut TCP cleanly once via authorized fault injection.
4. Watch Java Client reconnect and automatically restore `basicConsume`.
5. Intentionally add a manual recovery callback re-registering the **exact same tag** on the recovering connection to observe the collision (**cap attempts with a timeout**; never loop forever).
6. Record broker channel/connection protocol errors and recovery churn.
7. Remove the duplicate manual `basicConsume` and repeat fault injection.
8. Verify single registration and clean `eventId` processing.

**Pass:** proves duplicate-tag errors erupt **after recovery** due to app logic rather than LB/heartbeats.

### Lab C — Temporary Queue Vanishing on Disconnect

**Goal:** pick proper queue lifecycles.

1. Declare a **server-named**, `exclusive=true`, `auto-delete=true` reply queue.
2. Subscribe to the broker-assigned name.
3. Drop the owner connection in the lab; watch the queue vanish once the broker detects disconnect.
4. Let client topology recovery or Spring `RabbitAdmin` recreate the queue and log the **new actual queue name**.
5. Deliberately query the stale cached name and confirm `404 NOT_FOUND`.
6. Fix references to track the live `Queue` object / `actualName`.
7. Repeat on a durable work queue confirming it **survives** disconnects intact.

**Pass:** explains why temporary reply queues lose outstanding replies and why business queues must never be `exclusive`/`auto-delete`.

### Lab D — Spring AMQP Container Recovery

1. Configure Spring Boot/Spring AMQP with `@RabbitListener` and `ordersListenerFactory`.
2. Use an IaC-provisioned business queue with `missingQueuesFatal=true`.
3. Run the listener and log `ConsumeOkEvent` and DB commits.
4. Briefly bounce the lab RabbitMQ container; log `ListenerContainerConsumerFailedEvent`, `AsyncConsumerRestartedEvent`, and recovery duration.
5. Test `missingQueuesFatal=false` **strictly on an owner-managed temporary queue** created post-startup.
6. Test a missing real business queue under `missingQueuesFatal=false` to observe infinite retries without creating the queue.
7. Confirm underlying Java Client auto-recovery stays disabled under Spring.
8. Verify commit/ACK/idempotency behavior post-redelivery.

**Pass:** zero dual recovery engines, zero false greens, and zero accidentally auto-created classic queues.

### Lab E — Heartbeats and Load Balancers

1. Use a tunable **lab** TCP proxy supporting idle timeouts and packet loss (never prod LBs).
2. Propose a 20s AMQP heartbeat and inspect the negotiated effective timeout.
3. Set proxy idle timeout safely above heartbeat frame intervals and confirm idle connections stay healthy for minutes.
4. Shrink proxy idle timeout **in the lab** below heartbeat intervals; log TCP close reasons and detection latency.
5. Test 1–2s heartbeats with mild jitter to observe false positives (**never** apply in prod).
6. Restore healthy timeouts for a 20–30 min soak verifying zero consumer flapping.
7. Test DNS/TLS hostname checks across node failover without bypassing CA verification.

**Pass:** attributes proxy/heartbeat disconnects via logs/packet evidence rather than guessing.

### Lab F — Quorum Leader Failover and Lost ACKs

1. Build a **true joined 3-node staging cluster**, never 3 standalone containers.
2. Provision a 3-member quorum queue and verify `quorum_status` and majority.
3. Publish 1,000 synthetic events with stable `eventId`s and publisher confirms.
4. Consume idempotently into DB and ACK post-commit.
5. Stop one node/leader **in staging only** mid-flight; measure `T_detect`, `T_reconnect`, `T_resubscribe`, `T_first_commit`.
6. Restore the node and audit follower catch-up, alarms, and committed event IDs.
7. Repeat injecting a fault between DB commit and ACK, proving redelivery causes zero duplicate effects.
8. If testing lost majority, do so strictly in isolated staging without forcing minority writes.

**Pass:** HA failover recovers cleanly with zero lost or duplicated business events.

### Lab G — Connection Blocked by Disk/Memory Alarms

1. Set isolated lab alarm thresholds with bounded disk/message caps.
2. Share **one connection** for publisher + consumer and watch flow control stall consumer ACKs on alarm.
3. Log `ConnectionBlockedEvent`, confirm latency, ACK rates, and backlog.
4. Re-test with **separate publisher and consumer connections**.
5. Compare consumer drain speed while the publisher sits blocked.
6. Restore disk headroom per runbook without zeroing alarms or deleting data files.

**Pass:** separates resource-alarm blocking from network disconnects cleanly.

## 17. Anti-Patterns That Create Infinite Loops

| Anti-Pattern | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| Calling `basicConsume` in `handleRecovery` while topology recovery is active | Duplicate tags/consumers trigger protocol errors → endless reconnects | Let Java Client restore, or disable topology recovery and own it singly |
| `handleCancel` always calls `basicConsume` immediately | Deleted queues spark infinite 404 loops; ownerless races | Mark degraded, reconcile topology, back off, re-register cleanly |
| Fixed-name exclusive queues shared across pods | `RESOURCE_LOCKED` while owner lives; cleanup races | Server-named exclusive for replies; durable shared queues for work |
| Enabling both Spring recovery and Java auto-recovery | Competing recovery engines cause `AutoRecover...` exceptions | Let Spring own connections, listeners, and `RabbitAdmin` |
| 1-second heartbeats over jittery networks | False positives and constant TCP flaps | Size to RTT/loss (typically 5–20s) |
| Disabling TLS hostname checks on bad certs | Masks config bugs and opens security holes | Fix CA/SNI/hostnames properly |
| Aggressive liveness probes restarting pods on queue outages | Restart storms and redelivery floods choke brokers | Graceful readiness + startup grace + container recovery |
| `missingQueuesFatal=false` on permanently deleted business queues | Infinite retry loop; "Running" pods process nothing | Provision properly and alert if unrecoverable |
| Redeclaring classic over an existing quorum queue | `PRECONDITION_FAILED` | Match IaC queue contract; migrate safely |
| Granting admin permissions to fix `ACCESS_REFUSED` | Masks ACL bugs and expands blast radius | Least-privilege read/write/configure permissions |
| ACKing before DB commit or returning early from async listeners | Crashes silently lose events | ACK strictly post-commit with proper async lifecycles |
| Saving `deliveryTag` across reconnects | Stale channel tags fail with unknown tag | Deduplicate via `eventId`; settle current delivery |
| Cranking concurrency/prefetch blindly to recover | Overloads DB/heap and creates huge restart requeues | Scale to measured ACK throughput and capacity |
| Retrying missing queues every 50 ms across all pods | Auth/connection/CPU storms | Bounded backoff + jitter + alerts |
| Treating `consumer_count > 0` as healthy work | Ignores SAC standbys, DB stalls, and poison loops | Monitor DB commit/ACK rates and oldest outstanding age |
| Disabling publisher confirms under load | Hides unknown outcomes and data loss | Outbox, confirms, and mandatory returns |
| Running `purge` to wipe redeliveries/backlogs | Deletes unprocessed business data | Bounded retries, DLQs, and audits |

### 17.1. Fixing a Classic Java Recovery Mistake

Wrong:

~~~java
((Recoverable) connection).addRecoveryListener(
    new RecoveryListener() {
        public void handleRecoveryStarted(Recoverable r) {}

        public void handleRecovery(Recoverable r) {
            // WRONG while topology recovery restores consumers:
            // channel.basicConsume(queue, false, consumer);
        }
    });
~~~

Right:

~~~java
((Recoverable) connection).addRecoveryListener(
    new RecoveryListener() {
        public void handleRecoveryStarted(Recoverable r) {
            markNotReady();
        }

        public void handleRecovery(Recoverable r) {
            // Do NOT call basicConsume; wait for topology recovery.
            recordConnectionRecovered();
        }
    });
~~~

`markNotReady` and `recordConnectionRecovered` are **illustrative app methods**, not RabbitMQ Client APIs. Production readiness must also verify `consume-ok` and real progress before marking green.

### 17.2. Fixing a Spring Consumer Recovery Bug

Wrong:

~~~java
@RabbitListener(queues = "orders.work.q")
public void handler(Message event) {
    executor.submit(() -> businessDb.commit(event));
    // Returns immediately -> Spring AUTO ACKs while DB work may fail!
}
~~~

Right in principle:

~~~java
@RabbitListener(queues = "orders.work.q")
public void handler(Message event) {
    transactionalService.applyOnce(event); // COMMITS before returning
}
~~~

`executor`, `businessDb`, and `transactionalService` illustrate roles; production uses DI, transactional service proxies, and idempotency. Errors must propagate to trigger container retry/DLX rules rather than being swallowed into fake ACKs.

## 18. Production Checklist to Stop Consumer Flapping

### 18.1. Network and RabbitMQ Cluster

- [ ] Documented compatible versions across RabbitMQ, Java Client, and Spring AMQP.
- [ ] AMQP/AMQPS listeners reachable at actual application endpoints, not just broker localhost.
- [ ] Effective heartbeat timeouts verified—neither dangerously low nor disabled without reason.
- [ ] LB/NAT/firewall idle limits and connection draining exceed AMQP heartbeat intervals.
- [ ] TCP keepalives tuned appropriately and never confused with AMQP heartbeats.
- [ ] TLS trust chains, hostnames/SNIs, cert rotations, and secret mounts verified.
- [ ] DNS/failover covers multiple nodes with clear lifecycles for long-lived connections.
- [ ] Quorum majority, disk headroom, memory alarms, and leader placement healthy.
- [ ] Zero excessive connection/channel churn or FD exhaustion.

### 18.2. Queue and Consumer Lifecycles

- [ ] Business queues are durable, non-exclusive, non-auto-delete, with matching types/bindings.
- [ ] Temporary queues use `AnonymousQueue`/server-named patterns without caching stale names across reconnects.
- [ ] Single clear consumer recovery owner: Java topology recovery **or** custom app recovery, never both.
- [ ] Spring apps delegate recovery to `CachingConnectionFactory`/containers without re-enabling Java auto-recovery.
- [ ] `handleCancel`/`handleCancelOk`, channel shutdowns, and connection recoveries logged separately.
- [ ] Missing/mismatched queues, auth failures, and lost quorum majority trip readiness/alerts per policy.
- [ ] `missingQueuesFatal`, `mismatchedQueuesFatal`, `recoveryBackOff`, and `RabbitAdmin` match queue ownership.
- [ ] Consumer tags never collide during recovery and never act as event IDs.
- [ ] Consumer timeouts, prefetch, and graceful shutdown align with P99 latency.
- [ ] Single Active Consumer / exclusive consumers match container concurrency contracts.

### 18.3. Data Safety and Business Integrity

- [ ] Producers use confirms, mandatory returns, and durable outboxes for critical events.
- [ ] Consumers ACK strictly post-commit rather than hiding redeliveries behind `autoAck`.
- [ ] Idempotency keyed on stable `eventId`s in durable storage.
- [ ] `deliveryTag`s never stored or reused across channel/connection recovery.
- [ ] Bounded retries, DLX, and parking handle permanent/transient errors without hot requeues.
- [ ] Every confirmed `eventId` tracks to a terminal or owned pending outcome with a deadline.
- [ ] Canary end-to-end tests verify real URIs, vhosts, ACLs, and routing.
- [ ] Dashboards chart redeliveries, ACKs, consumer registrations, recoveries, and business commit SLOs.
- [ ] Stop conditions, backoff, and jitter protect systems when dependencies stay down.
- [ ] Fault injection stays strictly inside time- and resource-bounded staging/lab clusters.

## 19. Self-Assessment Questions

1. What differentiates `handleCancel` from `handleCancelOk` in RabbitMQ Java Client?
2. When an app calls `basicCancel(tag)`, do unacked deliveries automatically revert to Ready?
3. Does a heartbeat-lost connection always receive `basic.cancel` before closing?
4. Why does `consumer_cancel_notify` matter when a queue is deleted while the connection stays open?
5. Why isn't `consumer count` returning to 4 proof of full recovery?
6. Does `setRequestedHeartbeat(20)` mean sending a frame exactly every 20 seconds? Explain.
7. If the broker proposes 60s and Java Client proposes 20s, what is the negotiated timeout?
8. If one side proposes `0` and the other proposes `60`, are heartbeats disabled?
9. Why do ultra-low heartbeats cause false positives under GC pauses or packet loss?
10. How do LB idle timeouts interact with AMQP heartbeat frames?
11. How do ingress LB TCP drops differ from cluster Erlang `net_ticktime` splits?
12. Why can an `exclusive=true` queue disappear when a consumer reconnects?
13. Is `auto-delete=true` on a queue equivalent to message TTL?
14. When a server-named queue recreates, should you reuse its old name saved in config?
15. Does Java Client automatic recovery activate if initial `newConnection` fails?
16. Why doesn't automatic connection recovery heal a channel closed by `PRECONDITION_FAILED`?
17. What loop forms if `RecoveryListener.handleRecovery` calls `basicConsume` while topology recovery is active?
18. Why should Spring apps let Spring own recovery instead of re-enabling Java Client auto-recovery?
19. Does `missingQueuesFatal=false` fix a permanently deleted business queue?
20. How do `recoveryBackOff` and `recoveryInterval` differ on Spring containers?
21. Which boundaries do `ListenerContainerConsumerFailedEvent` and `ConsumeOkEvent` illuminate?
22. If a quorum queue loses 2 of 3 members, do faster Java reconnects restore majority?
23. Can Single Active Consumer report two registered consumers while only one is active?
24. When a consumer commits DB yet drops its ACK, why can the event redeliver?
25. Why must you never store `deliveryTag` to ACK after reconnecting?
26. Does publisher auto-recovery automatically buffer and replay `basicPublish` calls made while disconnected?
27. Can `messages_ready=0` and `consumer_count > 0` prove business completion?
28. Which metrics separate network flaps, deleted queues, duplicate recovery, and DB bottlenecks?
29. Why can a liveness probe restarting pods every few seconds worsen recovery?
30. In the runbook, when is GO declared vs. NO-GO?

## 20. Official References

Because consumer timeouts, recovery, queue types, and Spring listener containers evolve across versions, always verify documentation matching your exact deployed release:

- [RabbitMQ — Consumer Cancel Notification](https://www.rabbitmq.com/docs/consumer-cancel): `consumer_cancel_notify`, asynchronous broker `basic.cancel`, `handleCancel`, client `basic.cancel-ok`, and replicated queues.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): cancellations, in-flight deliveries, consumer capacity, Single Active Consumer, and acknowledgement timeouts.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `DefaultConsumer` callbacks, automatic connection/topology recovery, consumer tags, recovery listeners, channel errors, and publisher caveats.
- [RabbitMQ — Detecting Dead TCP Connections with Heartbeats and TCP Keepalives](https://www.rabbitmq.com/docs/heartbeats): heartbeat negotiation, timeout vs. frame interval, 5–20s guidance, false positives, load balancers.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection lifecycles, negotiation, recovery, and capabilities.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): TLS/TCP, LB idle limits, TCP keepalive, and Erlang `net_ticktime`.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete/server-named queues, declaration equivalence, and queue TTL.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel close errors, delivery tags, `PRECONDITION_FAILED`, lifecycles.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader/replicas, majority, versioned consumer timeouts, failover, ordering.
- [RabbitMQ — Single Active Consumer](https://www.rabbitmq.com/docs/consumers#single-active-consumer): standbys and failover when active consumer drops.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): post-commit ACK, redeliveries, independent producer/consumer boundaries.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnects, partitions, duplicate deliveries, unknown confirms.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): CA/hostname verification, peer identity, cert rotation.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): vhost/queue permissions, `ACCESS_REFUSED`, least privilege.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, consumers/ready/unacked/ACK/redelivery, scrape costs.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): flow control, resource alarms, blocked publishers, connection behavior.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): long-lived connections, heartbeats, shared connection risks.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, publisher connection isolation, Spring vs. Java auto-recovery.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `missingQueuesFatal`, `recoveryBackOff`, declaration retries, `mismatchedQueuesFatal`, SMLC/DMLC differences.
- [Spring AMQP — Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): auto-delete queues, `RabbitAdmin` redeclaration, listener container lifecycle.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): `ListenerContainerConsumerFailedEvent`, `AsyncConsumerRestartedEvent`, `ConsumeOkEvent`, `MissingQueueEvent`.
- [Spring AMQP — Containers and Broker-Named Queues](https://docs.spring.io/spring-amqp/reference/amqp/containers-and-broker-named-queues.html): `actualName`, `setQueues`, recovery with temporary queues.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, conditional declarations, queue/exchange/binding provisioning.

> **Takeaway:** Whenever consumers repeatedly `cancel` and `recover` after network drops, pinpoint **who closed the consumer, connection, or channel—and why**. `basic.cancel` ends a subscription and differs sharply from TCP/heartbeat drops or channel protocol errors. In Java Client, enforce **a single topology recovery owner** without duplicate `basicConsume` calls; in Spring AMQP, let **listener containers and `RabbitAdmin` own recovery**. Queue lifecycles, quorum majority, heartbeats/TLS/LBs, ACK timeouts, and durable idempotency all demand verification. Real success means **stable consumer registrations + DB commits + right ACKs + reconciled `eventId`s**, never merely a reconnected TCP socket.
