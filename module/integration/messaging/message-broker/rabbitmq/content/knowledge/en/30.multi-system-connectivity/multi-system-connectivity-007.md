# Acknowledgements, Reconnects, and Duplicate Risk in Cross-Cluster Transfers

> **Chapter:** Multi-System Connectivity  
> **Scope:** RabbitMQ when forwarding messages between two virtual hosts, two brokers, or two independent clusters—especially with **Shovel**, **Federation**, and Java/Spring AMQP bridges. Focuses on the ordering of **source consumer acknowledgements**, **destination publisher confirms**, **reconnect** behavior, loss/duplicate boundaries, idempotency, monitoring, and fault injection practice.

## 1. The Problem: How Safe Is a Message Moving from Cluster A to Cluster B?

An enterprise has two data centers:

- **Cluster A (source):** the ordering app publishes `order.created` to `orders.outbox.q`.
- **Cluster B (destination):** the reconciliation app processes data from `orders.incoming.q`.
- A relay component consumes messages from A and sends them to B over AMQP connections.

```mermaid
flowchart LR
    P[Order Service] --> EA{Cluster A exchange}
    EA --> QA[(orders.outbox.q)]
    QA -->|consume + manual ACK| SH[Shovel / bridge]
    SH -->|republish + confirm| QB[(Cluster B orders.incoming.q)]
    QB --> C[Reconciliation consumer]
    C --> DB[(Business database)]
```

The path looks simple: *read from A → write to B → delete from A*. Yet when the network drops **at any point**, the relay must answer:

1. Read from A, not yet sent to B: should A be ACKed?
2. Called publish API to B, confirm not yet received: do we know whether B stored the message?
3. B confirmed, but source ACK to A was lost: will A redeliver the same message?
4. When the bridge reconnects, does it automatically resume in-flight messages?
5. If consumer on B committed to the database and then lost its ACK, will the same event run again?
6. If both A and B briefly hold copies of the same logical event during transition, does that mean the system "lost data"?

**Key upfront conclusion:** across two independent brokers/clusters, ordering consumer ACKs and publisher confirms properly builds a pipeline with **lower data-loss risk, typically targeting at-least-once**, yet **does not create an atomic end-to-end exactly-once transaction**. Duplicates are an expected possibility and must be planned for.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **source ACK**, **destination publisher confirm**, **mandatory return**, and **destination consumer business ACK**.
2. Accurately explain the three Shovel modes `on-confirm`, `on-publish`, and `no-ack`.
3. Analyze crash/reconnect windows that cause message loss or duplication.
4. State differences between Shovel, exchange federation, and queue federation when transferring messages over a WAN.
5. Configure a Dynamic Shovel with reconnects, bounded in-flight messages, and proper destination topology.
6. Design idempotent Java/Spring AMQP consumers using a stable event ID across redeliveries.
7. Plan cutovers, dual-writes, backpressure, monitoring, and reconciliation for cross-cluster transfers.
8. Write test scenarios for network cuts, broker restarts, lost confirms, lost ACKs, and unroutable destination queues.

## 2. Four Confirmation Milestones That Must Be Separated

In a two-cluster transfer pipeline, there are at least four independent milestones:

| Milestone | Sent By | What It Confirms | What It Does Not Prove |
| --- | --- | --- | --- |
| **Producer → A ACK** | Cluster A to original publisher | A took responsibility for the publish per queue mechanics | Message reached B |
| **Bridge source ACK** | Bridge → A | Delivery on A is considered handled by broker A | B processed the business event |
| **Destination publisher confirm** | Cluster B → bridge | B accepted the publish at destination | Consumer B committed DB |
| **Consumer ACK on B** | Business consumer → B | Delivery on B was ACKed | External side effects were exactly-once |

Even a **publisher confirm ACK** from B does not guarantee the message entered **the intended queue**. If published to an exchange with no matching binding, the broker can confirm the publish while the message routes nowhere. You must account for `mandatory=true`/`basic.return` or use a verified destination topology.

```mermaid
sequenceDiagram
    participant P as Producer
    participant A as Cluster A / source queue
    participant S as Shovel
    participant B as Cluster B / destination queue
    participant C as Destination consumer
    participant DB as Business DB
    P->>A: basic.publish eventId=evt-42
    A-->>P: publisher confirm ACK (A)
    A->>S: basic.deliver evt-42
    S->>B: basic.publish evt-42
    B-->>S: publisher confirm ACK (B)
    S-->>A: basic.ack source delivery
    B->>C: basic.deliver evt-42
    C->>DB: applyOnce(evt-42)
    DB-->>C: COMMIT
    C-->>B: basic.ack destination delivery
```

The ACK to A should only happen **after** B's confirm if the goal is not removing the message from source before destination accepts it. Even in that order, a critical duplicate window remains between `confirm(B)` and `ack(A)`.

### Correlation ID, Message ID, and Delivery Tag

- **`eventId` / idempotency key:** identifies the **logical business event**, created by the producer and kept identical across retries and clusters.
- **AMQP `messageId`:** message property suitable for carrying the event ID if the contract specifies it.
- **`CorrelationData` or confirm sequence number:** tracks **a single publish attempt**; not a business ID.
- **AMQP `correlationId`:** typically for request/reply correlation; does not prove safe message transfer.
- **`deliveryTag`:** meaningful only on the **consumer channel that emitted the delivery**; never copy a tag from A to B or use it as a deduplication ID.
- **`redelivered`:** hint that the broker may be redelivering a delivery, not a unique identifier and unable to catch duplicates caused by a bridge republishing.

## 3. Why Is There No Atomic ACK Between Two Clusters?

For true broker-level *move exactly once*, the bridge would need an atomic distributed transaction:

```text
COMMIT(
    broker B accepts message
    AND
    broker A removes source delivery
)
```

Shovel/Federation use **independent AMQP connections**. Usually there is no transaction coordinator spanning both B's commit and A's ACK. You can only choose **execution order** and **recovery strategy**:

- **ACK A first, then send to B:** fewer duplicates on the happy path, high message-loss risk if the bridge dies after ACK.
- **Send to B, wait for B confirm, then ACK A:** protects against failures sending to B, yet the bridge can die **after B confirms and before A is ACKed** → A redelivers → B gets two copies.
- **Wait for neither ACK nor confirm:** higher throughput potential, no proof to safeguard messages.

```mermaid
flowchart TD
    D[Receive from source A] --> PB[Publish to destination B]
    PB --> CF{Destination confirm?}
    CF -->|ACK| R{Routed and accepted?}
    R -->|Yes| AA[ACK source A]
    R -->|No/returned| RS[Do not ACK source; investigate route]
    CF -->|NACK / timeout / disconnect| RE[Source remains unacked or requeued]
    AA --> DONE[Logical transfer attempt complete]
    RE --> DUP[Reconnect + retry may duplicate]
    AA -.->|ACK lost after B confirm| DUP
```

**No ordering eliminates both loss and duplicates simultaneously** without an extra transaction protocol and a source of truth for reconciliation. Therefore, the practical model is **at-least-once transfer + idempotent processing**.

## 4. What Are Shovel and Federation, and How Do They Differ from a Cluster?

RabbitMQ provides multiple connectivity mechanisms:

| Mechanism | Message Flow | Characteristics | Cautions |
| --- | --- | --- | --- |
| **RabbitMQ cluster** | Nodes in one cluster, shared metadata | Uses Erlang distribution; queue replication by queue type | Do not treat independent WAN sites as one cluster just to sync messages |
| **Shovel** | Consumes from source, republishes to destination | Intentional transfer, usually unidirectional, explicit ACK/confirm | Handle duplicates in the confirm/ACK window |
| **Exchange Federation** | Flows from upstream exchange per downstream routing/binding demand | Distributes events/pub-sub across sites | Multiple copies/paths possible; not "move queue" |
| **Queue Federation** | Moves messages between federated queues based on consumer demand | Forms a distributed logical work queue; pulls when upstream lacks suitable local consumers | Not synchronous message replication; ordering and multiple paths require review |
| **Custom Java bridge** | Consumes/republishes via AMQP clients | Full control of transform, validate, audit, routing | You own ACK/confirm/reconnect and fault recovery |
| **Application dual-publish** | Producer sends directly to A and B | Designed cutover/active-active | Two independent publishes; partial success and duplicates must be solved |

**Shovel** is usually simplest to reason about for *moving messages from queue A to queue B*. **Exchange Federation** fits cross-site event distribution, while **Queue Federation** optimizes tapping message backlogs where consumers sit across sites. Never assume federation gives an exact synchronous mirror or standby failover copy of a queue.

### Federation Also Connects and Reconnects

Federation links use AMQP connections between clusters. When a link drops, it normally retries per the upstream's `reconnect-delay`. After repeated consecutive failures or topology changes, a link may stop and require status monitoring.

With queue federation, message movement depends on **consumer demand**, not merely messages existing on A. Never cite "queue B is empty" as proof of "lost messages" without verifying that queue federation transfer conditions were met.

## 5. Three Shovel ACK Modes and Their Consequences

AMQP 0-9-1 Dynamic Shovel configures `ack-mode`. Supported RabbitMQ values:

| `ack-mode` | When Source A Is ACKed | Safe on B Failure? | Can Duplicates Happen? | When to Use |
| --- | --- | --- | --- | --- |
| **`on-confirm`** (default) | After destination B publisher confirm | Best of the three against network/broker faults | **Yes**; B confirms but ACK to A is lost | Critical data, cross-cluster message transfers |
| **`on-publish`** | After publishing to B, **before confirm arrives** | Can lose messages if publish was not persisted by B | Possible | Only when data-loss risk is explicitly accepted |
| **`no-ack`** | Source consumer uses auto-acknowledgements upon delivery | Can lose messages immediately if bridge dies before forwarding | Possible | Non-critical/loss-tolerant streams |

With `on-confirm`, RabbitMQ documents that Shovel ACKs the source **after the destination confirms**. It handles network/broker faults better than the other two modes, at the cost of higher latency and more pending messages.

**Choosing `on-confirm` does not mean exactly-once.** Source ACK and destination confirm do not form a cross-cluster transaction. Outcomes also depend on topology, TTL/overflow policies, queue persistence/replication, and correct consumer behavior on B.

### Source ACK Is a Consumer Acknowledgement

In Shovel's context, `ack-mode` **is not the ACK configuration of the business consumer on B**. The source ACK only tells broker A to drop or complete **the delivery Shovel received**. Once B receives the message, consumer B can still fail, NACK/requeue, dead-letter, or ACK independently.

### Never Use `no-ack` to Mask a Slow Destination

When the WAN is slow, switching `on-confirm` to `no-ack` makes source ready counts drop rapidly and dashboards look "caught up." Yet messages already ACKed on A **may not have safely arrived on B**. Never trade data durability just to shrink queue depth.

## 6. The Duplicate Window: B Confirms, Source ACK Is Lost

This is the foundational *at-least-once* scenario.

```mermaid
sequenceDiagram
    participant A as Cluster A
    participant S as Shovel
    participant B as Cluster B
    A->>S: Deliver evt-900 (unacked)
    S->>B: Republish evt-900
    B-->>S: Confirm ACK
    Note over S,A: Shovel crashes before ACKing A
    S-xA: Source basic.ack never arrives
    Note over A: Delivery remains unacked until channel closes
    A->>S: Redeliver evt-900 after reconnect
    S->>B: Republish evt-900 again
    B-->>S: Confirm ACK
    S-->>A: Source ACK
    Note over B: Two physical messages, one logical eventId
```

**Observed sequence:**

1. A delivers `evt-900` and marks it `unacked` for the Shovel consumer.
2. Shovel publishes `evt-900` to B.
3. B processes the publish and sends a publisher confirm ACK.
4. Shovel loses its process, drops its connection, or its ACK to A is lost.
5. A never receives the final ACK. Once the old channel/connection closes, A makes the message available for redelivery.
6. Shovel reconnects, fetches `evt-900`, and publishes it again.
7. B may now hold **two physical messages with the same event ID**, or consumer B already processed the first copy and receives the second.

You cannot fix this by raising `reconnect-delay` or turning up publisher confirms: the confirm itself proves the destination succeeded, yet source ACK remains a separate operation. Business protection requires **idempotency**, not promising "no duplicates."

### Duplicates Do Not Mean `eventId` Changes

A **logical event ID** must stay identical across:

- Initial producer retries.
- Shovel/bridge republishes.
- Multiple reconnects.
- Consumer B retries.
- Version/schema transformations representing the same logical event.

Never use `deliveryTag`, channel number, session ID, or a per-publish fresh UUID as a deduplication key. Those identifiers change right when you need to recognize a duplicate.

## 7. Data-Loss Windows When ACKing Too Early

Contrast with the case above:

```text
T0 A delivers evt-901 to Shovel.
T1 Shovel uses on-publish; sends basic.publish towards B.
T2 Shovel ACKs A (B has not confirmed).
T3 WAN connection breaks before B accepts/persists publish.
T4 A has deleted/acked source delivery.
T5 B never had a durable copy of evt-901.
=> evt-901 can be lost.
```

With `no-ack`, the risk window widens further: A can treat the delivery as finished **the moment Shovel receives it**, even before Shovel publishes to B.

Never claim `on-confirm` "guarantees zero loss in all situations." If B accepts the publish but queue B has TTL/overflow that drops the message, or the publish fails to route to any intended queue, or B suffers node losses exceeding its replica guarantees, the message may still be absent when business logic looks for it. You must **define the fault model and retention contract**.

## 8. What Changes on Reconnect?

Shovel holds connections to both source and destination. When either drops, it reconnects; `reconnect-delay` sets the wait interval (seconds) before reconnecting, defaulting to roughly 1 second in current Shovel documentation.

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running: Source + destination connections ready
    Running --> Reconnecting: Connection / broker fault
    Reconnecting --> Running: Authentication + topology + links recovered
    Reconnecting --> Terminated: Nonrecoverable issue / stopped
    Terminated --> [*]
```

Scenarios to distinguish:

- **Source A disconnect:** unacked deliveries on channel A become eligible for redelivery when the connection closes.
- **Destination B disconnect:** sent-but-unconfirmed publishes are **in-doubt**. Never treat them as definitely failed; if B persisted them while the confirm was lost, reconnecting can create duplicates.
- **Shovel process crash:** in-memory bridge state vanishes, while A can redeliver unacked messages; never rely on a volatile map to prevent duplicates.
- **Shovel-hosting node dies:** in a cluster, Shovel can restart on another node per plugin behavior; verify in practice.
- **Topology disappears:** missing queue/exchange, wrong permissions, invalid URI; endless reconnects will not fix misconfiguration.
- **Expired credentials/bad certificates:** TCP may connect while AMQP/TLS handshakes still fail.

### Reconnect Delay Is Not Business Retry

`reconnect-delay` tunes **connection re-establishment cadence**, not TTL, DLQ, or per-event retry budgets. A link retrying every 1 second during a long outage floods logs and IdP/network load. Across many links, adjust delays, enforce retry budgets elsewhere, and monitor reconnect counts; never set delay to 0 thinking it means instant retry, as some Shovel modes interpret **0 as do not reconnect**.

### Multiple Source/Destination Endpoints

Shovel accepts **lists of URIs** for source and destination; on reconnect, it selects an endpoint per plugin logic (do not assume strict round-robin or automatic selection of the healthiest node). Listing URIs from **cluster A** does not merge anything into a new cluster: endpoints in one list must belong to the same cluster sharing compatible topology, vhosts, and permissions.

If broker A loses one node while a queue has quorum, reconnecting to another node can succeed; however, that **does not guarantee the queue still has majority**. Inspect quorum membership for that specific queue.

## 9. Dynamic Shovel: Safe Configuration for a Two-Cluster Lab

Test model with two independent clusters and two precreated queues:

```text
Cluster A:
  virtual host: orders_src
  queue:        it.transfer.source.q
  messageId:    same business eventId across retries

Cluster B:
  virtual host: orders_dst
  queue:        it.transfer.destination.q
  type:         quorum or durable classic according to contract

Bridge:
  Shovel named: it-orders-cross-cluster
  ack-mode:     on-confirm
  reconnect-delay: 5
  src-prefetch-count: 20
```

Enable the required plugins on the Shovel-hosting cluster (not necessarily on both endpoint clusters if they only serve AMQP):

```bash
# Run only on lab RabbitMQ with approved permissions.
rabbitmq-plugins enable rabbitmq_shovel
rabbitmq-plugins enable rabbitmq_shovel_management

# Inspect Shovel status once configured.
rabbitmqctl shovel_status --formatter=pretty_table
```

**Dynamic Shovel** is created with runtime parameter `shovel` using `rabbitmqctl set_parameter`, `rabbitmqadmin`, or the Management HTTP API. Example JSON definition for an AMQP 0-9-1 dynamic shovel:

```json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://source-broker.example.net/orders_src",
  "src-queue": "it.transfer.source.q",
  "src-predeclared": true,

  "dest-protocol": "amqp091",
  "dest-uri": "amqps://target-broker.example.net/orders_dst",
  "dest-queue": "it.transfer.destination.q",
  "dest-predeclared": true,

  "ack-mode": "on-confirm",
  "reconnect-delay": 5,
  "src-prefetch-count": 20,
  "dest-add-forward-headers": true
}
```

**This is sample config JSON**, lacking complete auth/TLS settings; the URIs above illustrate host/vhost structure only. Provide credentials via a secret manager or securely managed runtime parameters per your infrastructure. If AMQP URIs carry credentials, those URIs can appear in definitions, management UIs, and backups; restrict access, scrub logs, and never commit plaintext URIs to Git.

### Why Use `src-predeclared` and `dest-predeclared`?

If a queue is missing at an endpoint, Shovel can declare it by default, creating a **classic durable queue** when no arguments are supplied instead of the quorum queue the architecture requires. In labs and production setups where the platform owns topology, enabling predeclared and **provisioning queues ahead of time** prevents silent mismatches. Setting predeclared can also make the link wait until topology is ready.

Verify queue type, durability, bindings, and vhost **on both A and B**. Never rely on Shovel reporting `running` to assume queue B has its designed replication setup.

### Creating the Runtime Parameter

With `rabbitmqctl set_parameter`, the fourth argument is the JSON object. In real deployments, tooling generates it safely; adjust paths and endpoints to your lab:

```bash
# Illustrative syntax run inside Shovel's hosting vhost.
# Never pass users/passwords directly on command lines or shell history.
rabbitmqctl -p orders_src set_parameter shovel it-orders-cross-cluster \
  '{"src-protocol":"amqp091","src-uri":"amqps://source-broker.example.net/orders_src","src-queue":"it.transfer.source.q","src-predeclared":true,"dest-protocol":"amqp091","dest-uri":"amqps://target-broker.example.net/orders_dst","dest-queue":"it.transfer.destination.q","dest-predeclared":true,"ack-mode":"on-confirm","reconnect-delay":5,"src-prefetch-count":20}'
```

In practice, ensure Shovel has auth/TLS trust for both endpoints via secret-backed configuration matching your RabbitMQ version. Because this snippet omits credentials, it **cannot authenticate** against normal secured remote brokers; it is a **schema/flag template**, not an immediately runnable deployment.

To avoid shell-quoting pitfalls, production automation usually calls the Management HTTP API:

```text
PUT /api/parameters/shovel/{vhost}/{name}
Content-Type: application/json

{
  "value": {
    "src-protocol": "amqp091",
    "src-uri": "amqps://source-broker.example.net/orders_src",
    "src-queue": "it.transfer.source.q",
    "src-predeclared": true,
    "dest-protocol": "amqp091",
    "dest-uri": "amqps://target-broker.example.net/orders_dst",
    "dest-queue": "it.transfer.destination.q",
    "dest-predeclared": true,
    "ack-mode": "on-confirm",
    "reconnect-delay": 5,
    "src-prefetch-count": 20
  }
}
```

The API endpoint requires sufficient admin credentials, TLS transport, and access auditing. When a vhost contains `/`, URL-encode the path segment properly. Never call the Management API from application consumers with overly broad credentials.

## 10. Durability Prerequisites: Both Sides Must Support the Guarantee

`on-confirm` only means something when both ends uphold durability assumptions.

**At source A:**

- Queue holding messages was created with the right type/durability/quorum per contract.
- Initial producers use persistent messages and publisher confirms as required.
- UnACKed messages are not discarded by TTL, max-length, overflow, or purge/delete operations while waiting for network recovery.
- If falling back to classic queues, account for single-node failure risk.
- When the bridge source consumer disconnects, the broker can redeliver unacked deliveries if the queue still holds them.

**At destination B:**

- Queues/exchanges/bindings actually exist in the exact `vhost`.
- If publishing to an exchange, verify routing (`mandatory`/returns or topology contract) rather than mistaking confirm for queue receipt.
- Quorum queue type/replicas satisfy the fault model, not just having three nodes in cluster B.
- TTL/overflow/dead-letter policies do not silently discard messages that must be kept.
- Consumer B never ACKs before committing business state.

### Destination Confirm Does Not Keep Messages Forever

Publisher confirm signals that B accepted the publish under current semantics; if an operator later deletes the queue, TTL expires, disk loss exceeds replica tolerance, or consumers mishandle errors, prior ACKs provide no insurance. Tie guarantees to concrete **storage, retention, replication, and runbooks**.

## 11. Comparing Critical Failure Windows

| Failure Timing | State of Source A | State of Destination B | Risk | Correct Behavior |
| --- | --- | --- | --- | --- |
| Before Shovel receives message | Ready on A | Not present | Transfer delay | Reconnect and keep consuming |
| After source delivery, before publish to B | Unacked on A | Not present | Redelivery after connection close | **Do not ACK A** |
| After publish to B, before confirm | Unacked on A | **Unknown** whether received | Duplicate if retried | `IN_DOUBT`, retry with same ID |
| After B confirm, before ACK A | Unacked on A | Confirmed by B | **Duplicate when A redelivers** | Idempotent B |
| After ACK A succeeds | Removed from A's queue | Confirmed on B | B becomes primary store | Protect B/consumers |
| After B delivery, before DB COMMIT | Unacked on B | DB has no effect yet | Consumer redelivery | Retry and guard poison messages |
| After DB COMMIT, before ACK B | Unacked on B | DB committed | **Duplicate processing** | Unique `eventId`/transaction |
| `no-ack` bridge dies before publish B | A may have removed message | Not on B | **Loss** | Do not use for critical data |
| Unroutable publish to B followed by ACK A | Removed from A | No queue received it | **Loss** | Detect returns and do not ACK A |
| TTL or overflow on A/B | Depends on policy | Depends on policy | Discarded per contract | Separate retention from transfer safety |

A **failure window** can arise from many triggers: process crash, network partition, firewall drop, TLS renewal, node failover, persistence latency, or channel exceptions. Test along timelines rather than just killing a broker and glancing at queue depth.

## 12. Federation: Reconnects and Duplicates per Model

### 12.1. Exchange Federation

Exchange federation distributes a message stream from an upstream exchange to a downstream exchange when bindings/routing match. Downstream can feed multiple consumers or local queues:

```mermaid
flowchart LR
    P[Publisher Site A] --> UA{Upstream exchange A}
    UA --> LA[(Local A queue)]
    UA --> FL[Federation link]
    FL --> DA{Downstream exchange B}
    DA --> LB[(Queue B1)]
    DA --> LC[(Queue B2)]
```

**Avoid calling this:** "moving a message out of queue A to queue B." An event can be **distributed** to multiple places for pub/sub. If multiple federation paths exist or dual-publish runs concurrently, **the same logical event** can reach a destination via multiple paths.

Federated exchanges track forwarding/hops and prevent certain loops via federation metadata, yet **this is not business deduplication** when producers send duplicates or topologies have overlapping routes. Never drop consumer idempotency assuming federation "blocks loops."

### 12.2. Queue Federation

Federated queues differ from Shovel:

- Move messages between queues when local consumer demand and upstream conditions align—not unconditionally.
- Not a service replicating every message onto both queues simultaneously.
- Can alter ordering: messages taking different paths need not be consumed in original publish order.
- Per-queue policies/TTL belong to each queue; when a message moves, TTL and retention follow per-queue semantics.
- Combining **federated queues and federated exchanges** carelessly can create multiple copies of the same message at one site.

Therefore, **never treat an empty queue B** as proof of a broken link if consumer demand never triggered a transfer. When testing, establish **sufficient demand for queue federation to pull messages**.

### 12.3. Federation Reconnects

Federation upstreams configure `reconnect-delay`. Links attempt recovery when connectivity drops, though not every error self-heals. If the upstream queue/exchange disappears, policies stop matching, or links fail too frequently, inspect logs and link status, fix config, or intervene operationally.

If a queue federation link runs on the node holding the downstream queue leader and leadership moves, the link can be recreated on the new leader node. That is why you must monitor **queue leadership and link state**, not just open TCP ports.

## 13. Custom Java Bridge: Safe ACK Ordering

When filtering, reformatting, signing, or auditing during cross-cluster transfer, you can write a custom Java bridge. Core logic must follow this order:

```text
1. Consume message from A, manualAck = false
2. Preserve stable event ID and relevant message properties
3. Publish to B with persistent delivery when required
4. Wait for publisher confirm and validate routing
5. Only then basicAck(source deliveryTag)
6. On error/timeout: do not Ack A; recover connections and retry
```

Below is a **single-read RabbitMQ Java client study example**. It uses `basicGet` to keep ACK/confirm ordering easy to read; **never use `basicGet` polling for a high-throughput production bridge**. Real systems should use `basicConsume`, bounded prefetch, asynchronous publisher confirms, and a recovery state machine.

```java
package com.example.bridge;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.concurrent.atomic.AtomicBoolean;

public final class OneMessageBridge {

    public static void transferOne(
            String sourceUri, String sourceQueue,
            String destinationUri, String destinationQueue) throws Exception {

        ConnectionFactory srcFactory = new ConnectionFactory();
        srcFactory.setUri(sourceUri);
        ConnectionFactory dstFactory = new ConnectionFactory();
        dstFactory.setUri(destinationUri);

        // Production: AMQPS, CA/hostname verification, and secure secrets.
        try (Connection srcConn = srcFactory.newConnection("bridge-source");
             Connection dstConn = dstFactory.newConnection("bridge-dest");
             Channel src = srcConn.createChannel();
             Channel dst = dstConn.createChannel()) {

            // Both queues must be pre-provisioned and verified.
            GetResponse item = src.basicGet(sourceQueue, false); // manual ACK
            if (item == null) {
                return;
            }

            long tag = item.getEnvelope().getDeliveryTag();
            AMQP.BasicProperties props = item.getProps();
            AtomicBoolean returned = new AtomicBoolean(false);

            // Only one in-flight publish on destination channel in this example.
            dst.addReturnListener(ret -> returned.set(true));
            dst.confirmSelect();

            try {
                // Default exchange: routingKey = destination queue name.
                dst.basicPublish(
                        "", destinationQueue, true, props, item.getBody());
                dst.waitForConfirmsOrDie(5_000L);

                if (returned.get()) {
                    throw new IllegalStateException(
                            "Destination publish was returned/unroutable");
                }

                // Only ACK source after B confirmed and routing succeeded.
                src.basicAck(tag, false);
            } catch (Exception uncertain) {
                // DO NOT ACK source. Closing channel/connection exits try,
                // leaving unacked delivery eligible for redelivery on A.
                // If B received it but confirm/ACK was lost, DUPLICATE may occur.
                throw uncertain;
            }
        }
    }
}
```

**Important conditions for this snippet:**

- `sourceUri`/`destinationUri` must come from secret-backed configuration with real TLS and hostname verification; the demo provides no trust stores/certs itself.
- One `Channel` is used by a single publisher here to avoid thread-safety bugs when scaling.
- `basicGet(..., false)` means **no auto-ack**. If the connection drops before `basicAck`, A can redeliver.
- Publishing via the default exchange to an existing destination queue uses `mandatory=true` to catch unroutables. Always check `basic.return`.
- `waitForConfirmsOrDie` applies only to B's publisher confirm. On timeout, **there is no definitive proof** whether the publish persisted.
- `AMQP.BasicProperties` preserves `messageId` if already set on A; production needs standardized `deliveryMode`, `headers`, schema/content type, and tracing per contract.
- The code omits reconnects, transactions, metrics, DLQ, backoff, load balancing, and graceful shutdown; it is an **ACK-boundary analysis sample**, not a production-ready bridge.

### Be Careful with Automatic Connection Recovery

The RabbitMQ Java client can recover connections and topology after certain failures. However, **never assume unconfirmed publishes are safely replayed automatically by the client** after recovery. In-flight messages usually require a durable source (queue A/outbox) and application retry logic.

After reconnect, delivery tags on **new channels** differ from before; never use an old tag to ACK after recovery. Only ACK a delivery on the exact source channel that received it.

## 14. Spring AMQP at Destination: Idempotent Consumer

From consumer B's perspective, duplicates can arise from:

1. Shovel confirming B while source ACK to A is lost.
2. Producer A publishing twice due to a missing confirm on A.
3. Consumer B committing its DB before losing its ACK on B.
4. Dual-write or replay during migration.
5. Two federation paths bringing the same event to one queue.

Hence consumers need a **stable business event ID**, a unique constraint, and an enclosing transaction.

### Illustrative PostgreSQL Table

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

This table must share the **same transaction** as business tables so two workers cannot both apply side effects for one event.

### Example Spring Listener

```java
package com.example.bridge.consumer;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class IncomingOrderListener {

    private final OrderEventService orderEventService;

    public IncomingOrderListener(OrderEventService orderEventService) {
        this.orderEventService = orderEventService;
    }

    // The app's listener container must be configured with MANUAL ack.
    @RabbitListener(queues = "it.transfer.destination.q")
    public void handle(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Contract violation: requires explicit reject/DLQ policy.
            channel.basicReject(tag, false);
            return;
        }

        // applyOnce commits atomically; duplicates are detected and skipped.
        orderEventService.applyOnce(eventId, message.getBody());

        // Even when duplicate was seen, ACK the valid delivery on B.
        channel.basicAck(tag, false);
    }
}
```

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
```

This example shows only the **happy path** and contract-error `basicReject(false)`. When `applyOnce` throws an exception, configure listener container recovery policies (NACK/requeue, bounded retry + DLQ) and never ACK failed deliveries. Avoid throwing after already calling `basicReject` on the same tag to prevent double settlement; align error handlers and listener config accordingly.

Service transaction sketch:

```java
@Transactional
public void applyOnce(String eventId, byte[] payload) {
    int inserted = jdbcTemplate.update(
        "INSERT INTO processed_events (consumer_name, event_id) " +
        "VALUES (?, ?) ON CONFLICT DO NOTHING",
        "orders-destination", eventId);

    if (inserted == 0) {
        // Logical event already processed in a prior delivery.
        return;
    }

    orderRepository.applyBusinessChange(payload);
    // Both marker insert and business update must commit in the same transaction.
}
```

`@Transactional`, `jdbcTemplate`, and `orderRepository` are project-supplied beans sharing the same datasource and transaction manager. If processing calls an external payment API, a DB transaction does not make external API calls exactly-once; use an idempotency key at the external endpoint or outbox/saga.

### Why Is Checking `redelivered` Alone Insufficient?

A duplicate republished to B by Shovel looks to broker B like a **brand-new message**, with `redelivered=false`. Relying only on `messageProperties.isRedelivered()` for deduplication misses cross-cluster duplicates. Deduplication keys must be based on business event/operation IDs, never transport flags.

## 15. Metadata, Headers, and Cross-Cluster Consistency

Bridges/Shovels can preserve or alter message properties, headers, and routing. Define the contract explicitly:

| Metadata | Meaning | How to Handle |
| --- | --- | --- |
| `messageId` | Event/business ID if defined by contract | Preserve across transfers and retries |
| `correlationId` | RPC/request trace, if any | Keep within request scope; never replace event ID |
| `contentType`/`contentEncoding` | How to decode the body | Preserve exact serialization metadata |
| `headers.traceparent` | Distributed tracing | Create a bridge span and link the trace |
| `timestamp` | Message creation time | Do not treat transfer timestamp as business timestamp |
| `deliveryMode` | Persistence hint for classic queues/AMQP | Maintain per contract and queue type |
| `x-death` or redelivery metadata | Broker-local dead-letter/attempt history | Do not use as global deduplication key |
| `x-shovelled` | Shovel metadata when forward headers enabled | Useful for diagnostics, not cryptographic proof of origin |

You can enable `dest-add-forward-headers` on Shovel to add transfer trace metadata. Never put **credentials or PII** in headers; headers end up in DLQs, logs, and traces.

### Schema Evolution

Cluster A may run an older app version than B. A JSON message received on B that fails deserialization triggers retries/DLQs. Enforce schema versioning and backward/forward compatibility; **a successful reconnect does not imply compatible deserialization contracts**.

When transforming formats in a bridge, the idempotency key must represent the **logical event across transformations**. Never hash raw JSON bodies blindly: changing field ordering, timestamps, or headers changes hashes for the same logical event.

## 16. Ordering: Order Across a WAN Cannot Be Assumed

A single source queue can maintain a degree of ordering under specific consumer, prefetch, and redelivery conditions. Across two clusters, ordering can break due to:

- Multiple competing Shovels/bridge instances.
- Multiple connections/channels and asynchronous confirm callbacks.
- Retries of older messages interleaving with newer ones.
- Queue federation moving messages on demand along different paths.
- Multiple concurrent consumers at the destination.
- DLQ/retry cycles re-injecting messages out of initial order.

Example:

```text
A publishes: order-42.version=1, then order-42.version=2
Bridge publishes v1 to B, confirm is lost; v1 redelivered later
Bridge publishes v2 to B, B consumer applies v2 first
Bridge retries v1, B sees v1 after v2
```

Idempotency **blocks duplicates** but **does not automatically block stale version regressions**. If the business needs per-entity ordering, use:

- `aggregateId` and `sequence/version`.
- Conditional updates: apply only if `newVersion > storedVersion`.
- Partitioning/routing by aggregate to reduce contention.
- Per-key serialization at the consumer when needed.
- Defined handling for gaps/missing versions and replays.
- Never promising global cross-cluster ordering under parallelism/recovery.

### SQL Illustration Preventing Version Regression

```sql
UPDATE order_projection
SET status = :new_status,
    version = :new_version
WHERE order_id = :order_id
  AND version < :new_version;
```

This is only a compare-and-set guard; if **every intermediate event** must be applied in sequence rather than just the latest state, implement a sequence/gap buffer and transactional state machine.

## 17. Prefetch, Backpressure, and Throughput

Shovel exposes `src-prefetch-count` to limit how many **unACKed source messages** the link keeps in flight. Current documentation lists a default around 1000 for AMQP 0-9-1 Shovels, though not every workload should leave that default untouched.

When B is slow or WAN RTT is high:

- `on-confirm` holds more deliveries unacked on A while waiting for B's confirms.
- Too low a `prefetch` caps throughput, yet keeps memory predictable.
- Too high a `prefetch` builds a large unacked backlog; if Shovel dies, many messages redeliver and trigger a duplicate burst.
- Destination queues remain subject to memory/disk alarms, `max-length`/overflow, and consumer capacity.
- Adding more bridge instances raises throughput, yet increases concurrent in-flight messages, breaks ordering, and increases pressure on B.

A qualitative estimate using Little's Law:

```text
in_flight_needed ≈ throughput_target_per_second × average_ack_latency_seconds

Example:
250 messages/s × 0.2 s = 50 messages in-flight
```

This is an **initial estimate**, not a universal tuning rule. Account for p95/p99 latency, burst sizes, message sizes, available memory, and confirm batching to size prefetch.

### Reconnect Storms

When WAN connectivity returns after a 30-minute outage, hundreds of links reconnecting and draining backlogs simultaneously can overload B:

1. Shovels open source/destination connections all at once.
2. Bursts of TLS/auth requests hit IdP/brokers.
3. Large prefetch pulls thousands of messages into unacked state.
4. B spikes memory/disk I/O and triggers flow control.
5. Confirm latency climbs, keeping source messages locked longer.
6. Links time out and reconnect in another wave, worsening the storm.

Design bounded concurrency, prefetch, transfer rates, backlog budgets, and alerts. In custom bridges, use jittered exponential backoff and bounded workers. For Shovel, tune supported plugin knobs and infrastructure traffic management; never assume Shovel provides complete application admission control.

## 18. TTL, Overflow, DLX, and Data Retention Across Two Clusters

When messages cross clusters, **each queue enforces its own retention rules**. Scenarios:

- A has a 24-hour message TTL; a 26-hour WAN outage expires messages before Shovel can transfer them.
- B has `max-length` with `drop-head` overflow; Shovel still sees valid confirms for new publishes while older backlog is evicted per policy.
- B has a DLX with a wrong exchange/binding; rejected messages never land in the expected DLQ.
- Quorum queue dead-lettering offers different strategies with varying guarantees depending on version/policy.
- B's retry path generates multiple physical deliveries of the same logical event, impacting SLAs.

**Transfer guarantees** do not replace **message retention guarantees**. Explicitly document **RPO/RTO**, TTL, DLQ retention, `max-length`, overflow, quorum replication, and operational schedules.

### Do Not Let the DLQ Become an "Infinite Dumping Ground"

If B fails to parse 1% of events while Shovel pushes 100,000 events/minute, the DLQ explodes rapidly. Alert on DLQ ingress rate and message age, build deduplicated replay runbooks, enforce retention policies, and avoid unbounded auto-replay loops causing retry storms.

## 19. Cutover, Migration, and Dual-Write Between Clusters

Moving a system from A to B requires an explicit cutover strategy.

### 19.1. Single Migration Path via Shovel

```text
T0  Producers write only to A
T1  Shovel A -> B enabled with on-confirm
T2  B consumers process and deduplicate
T3  Reconcile A backlog, in-flight, B/DLQ, and business ledger
T4  Pause new writes to A or switch producers in a controlled manner
T5  Wait until all required data is reconciled
T6  Disable Shovel when no longer needed
```

Note that `ready=0` on A is **not sufficient** if Shovel holds many `unacked` messages or B still has backlog/DLQ. Declare completion only when all target event IDs are reconciled per business contract.

### 19.2. Dual-Publishing to A and B

If a producer publishes the same event to both clusters:

```mermaid
flowchart TB
    P[Order Service] -->|publish eventId evt-200| A[(Cluster A)]
    P -->|publish same eventId evt-200| B[(Cluster B)]
    A -->|optional Shovel| B
    B --> C[Idempotent Consumer]
```

B can receive the event via **two paths**: directly from the producer and via Shovel. Whenever both paths exist, duplicates are not a "rare network fluke"; they are an **expected** consequence of the topology. Enforce a cutover window, routing switch, and idempotency.

Two independent publishes cannot become an atomic dual-write simply by awaiting two confirms. When one confirms and the other times out, the producer must record **partial success / in-doubt** and reconcile. A transactional outbox + dispatcher or durable event log helps retry with the same logical ID.

### 19.3. Active-Active Must Prevent Loops

Setting up Shovel A→B and B→A on the same queues creates a **loop**: messages cross to B, bounce back to A, and repeat. Without routing/deduplication guards, one event multiplies indefinitely.

For federation, understand that loop semantics differ between exchange and queue federation; **do not** apply Shovel's unidirectional rules blindly to all of federation. When building multi-region active-active systems, define event ownership, origin cluster IDs, hop/routing rules, and conflict-resolution strategies.

## 20. From Source ACK to Business Correctness: Event Ledger and Reconciliation

Maintain a durable ledger recording IDs to transfer and their statuses:

| Field | Meaning |
| --- | --- |
| `event_id` | Stable logical key |
| `origin_cluster` | A or site originating the event |
| `source_published_at` | When producer sent to A |
| `source_confirmed_at` | When A confirmed publish |
| `destination_observed_at` | When B or consumer B saw the event |
| `destination_processed_at` | When B committed business state |
| `destination_attempt_count` | Times logical event was observed on B |
| `schema_version` | Contract processed by consumer B |
| `transfer_run_id` | Migration/cutover run ID for audit |
| `last_outcome` | ACK, duplicate, DLQ, pending, in-doubt, etc. |

Distinguish the **original producer's** ledger from the **bridge's** and **consumer B's**. The Shovel plugin does not create a business database ledger; integration teams correlate producer outboxes, consumer `processed_events`, and queue/broker metrics.

### Defining a Sensible "Zero Message Loss" Criterion

Let `C` be the set of event IDs confirmed by A within the migration scope (and not intentionally evicted by retention policy prior to cutover). Once the system settles:

```text
For every id in C:
  id was committed cleanly by consumer B
  OR still resides on a valid durable path awaiting processing:
       A source queue / A unacked / B destination queue /
       B retry queue / B DLQ

Does not require exactly one physical delivery.
Requires at most one business effect per id/operation.
```

**Never use** `source_ready=0` as the sole criterion. Messages may sit unacked or in a DLQ; a message may be ACKed on A before consumer B succeeds. Nor should `IN_DOUBT` attempts immediately be counted as permanently lost.

### Auditability During Migration

Reports should at minimum count logical IDs across:

- Source confirmed; source ready/unacked.
- Destination observed and business committed.
- Destination duplicate detections.
- Destination retry/DLQ.
- In-doubt attempts/connection gaps.
- Unreconciled IDs and their causes.
- Intentional data retention/TTL or policy discards.

## 21. Monitoring Links and Message Flows

### Shovel Status

RabbitMQ exports Shovel status via:

```bash
rabbitmqctl shovel_status --formatter=pretty_table

# With shovel management plugin:
# GET /api/shovels
```

Primary states include `starting`, `running`, `terminated`, along with state-transition timestamps. **`running` means only that the transport link is active**; it does not prove consumer B is committing or that no duplicates exist.

### Federation Status

```bash
# Available only when the federation plugin is enabled.
rabbitmqctl federation_status

# On the node hosting the link, inspect link state and errors.
# Management and federation management plugins aid observation.
```

Federation status on one node may not reflect the whole cluster; on failover, check where the link restarted. Under policy matching conflicts, wrong upstream sets, or permission errors, link status may not match expectations.

### Recommended Metrics

| Metric / Observation | Question Answered |
| --- | --- |
| Link state and reconnect count | Is it flapping repeatedly? |
| WAN latency / TLS handshake failures | Why are confirms slow or connections failing? |
| Source `ready`/`unacked` | Is backlog waiting, or is Shovel holding many deliveries? |
| Destination `ready`/`unacked` | Does B have sufficient consumer capacity? |
| Publisher confirms/returns | Is destination accepting and routing transfers? |
| Business completion rate | Is consumer B actually processing work? |
| Duplicate event ID rate | Is there an ACK gap, dual-publish, or replay? |
| Retry/DLQ depth and age | How long have failed messages been sitting? |
| Oldest unprocessed event age | Are cross-site SLOs being breached? |
| Connection/channel exceptions | Any auth/TLS/quorum/network faults? |
| Cluster quorum members | Do queues on A/B retain majority on node loss? |
| Shovel/Federation config drift | Were `ack-mode`/policies/target URIs altered outside review? |

Metric names in the table are **descriptive concepts** to map onto RabbitMQ Management/Prometheus, Spring Micrometer, and custom instrumentation. Do not assume exporters provide those exact literal names.

### Useful Alerts

- Shovel `terminated` or not `running` outside maintenance windows.
- Rapid reconnect loops or rising exception rates.
- Source oldest message age exceeding cross-region SLO.
- Destination consumer ACK rate dropping while transfers continue.
- Sudden spike in duplicate rate after reconnect/cutover.
- Destination queue unroutable or TTL/overflow policies dropping messages.
- Critical quorum queue losing majority on A or B.
- Successful transfer rate dropping even though TCP ports remain open on both ends.

## 22. Security for Cross-Cluster Connections

Because Shovel and Federation act as **AMQP clients**, they need credentials and permissions on source and destination. Linking two data centers extends the trust boundary:

1. Use **AMQPS/TLS** with proper CA and hostname verification.
2. Assign **dedicated users** for links, distinct from regular producer/consumer accounts.
3. Restrict `read` to source queues and `write` to destination exchanges/queues per topology.
4. Grant `configure` only if the link truly must declare topology; prefer predeclared queues and a separate provisioning identity.
5. Use dedicated vhosts with clear owners and quotas; never grant full admin rights to a link.
6. Store URI credentials/tokens in a secret store and restrict access to definitions/runtime parameters.
7. Test credential rotation with reconnects; never rotate mid-cutover without a plan.
8. Restrict network sources and Management API exposure; never expose port 15672/AMQP ports unchecked.
9. When using short-lived OAuth access tokens, verify link token renewal/reconnect behavior on your exact version.
10. Audit changes to `ack-mode`: switching from `on-confirm` to `no-ack` changes **data-durability guarantees**, not minor tuning.

**Never** place real passwords into Git examples, shell history, logs, traces, or tickets. When endpoints carry credentials in URIs, exported definitions and the Management UI become sensitive surfaces requiring secret-level protection.

## 23. Controlled Fault Testing: Outcome Matrix

Run all tests below on **two lab clusters** or approved test vhosts—never induce outages on production.

| Scenario | Fault Injection | Required Observation | Expected Outcome |
| --- | --- | --- | --- |
| Happy path | No faults | Source ACK follows destination confirm | Every logical ID processed by B |
| A disconnects before source delivery | Stop A before consume | Source ready rises | Do not declare loss; transfer resumes |
| Shovel crashes before publish B | Kill bridge after get | Source unacked/redelivery | Message transfers after reconnect |
| B disconnects before confirm | Kill B/WAN during publish | Attempt in-doubt | No premature source ACK under `on-confirm` |
| Crash after B confirm, before A ACK | Fault hook/barrier | Two deliveries may appear at B | Idempotency keeps single business effect |
| Using `on-publish`, kill B | ACK A before confirm | B may not persist message | Demonstrates data-loss risk |
| Using `no-ack`, kill bridge | Auto-acked source delivery | B may miss message | Proves unsafe for critical data |
| Wrong destination routing | Delete test binding or dest queue | Returned/unroutable or link fault | Do not ACK source when transfer unsafe |
| Expired credential/bad TLS | Rotate lab token/cert | Reconnect fails | Alerts fire; recovers once fixed |
| Source quorum loses majority | Stop majority test replicas | Source delivery halts | Do not equate open TCP with healthy queue |
| Destination quorum loses majority | Stop lab replicas | Confirms slow/fail | A holds unacked under `on-confirm` |
| B consumer crashes after DB COMMIT | Kill before ACK | Duplicate delivery | Single business effect |
| Dual-publish + Shovel | Publish same event to A and B | Duplicates reach B via two paths | Deduplicated by ID |
| WAN outage exceeds A's TTL | Cut link long enough | A expires by policy | Distinguish retention loss from bridge bug |
| Link reconnect storm | Restart brokers/links repeatedly | Connection churn/prefetch | Backpressure and alerts engage |

**Never insist "every publish must confirm immediately during faults"**: during lost quorum or disconnects, timeouts are expected. Tests must classify `IN_DOUBT` outcomes and reconcile after recovery.

## 24. Designing Deterministic Fault Injection for the ACK Gap

To reproduce duplicates reliably, do not rely on random `Thread.sleep` timings before killing processes. Use a test hook/barrier or controllable harness pausing the bridge at the exact moment:

```mermaid
sequenceDiagram
    participant T as Test Orchestrator
    participant A as Source A
    participant X as Controlled Bridge
    participant B as Destination B
    participant DB as Dedup DB
    A->>X: Deliver evt-777
    X->>B: Publish evt-777
    B-->>X: Confirm ACK
    X-->>T: Barrier: dest confirmed, src not ACKed
    T->>X: Kill/close connection now
    A->>X: Redeliver evt-777 on reconnect
    X->>B: Publish evt-777 again
    B->>DB: applyOnce(evt-777)
    DB-->>B: Only one business effect
```

With the native Shovel plugin, injecting an internal barrier precisely between confirm and ACK is not an official API. Use a **test-only custom bridge** with an ACK-path hook or controlled channel/connection drop simulation. Never claim a test reproduced the exact ACK gap solely by guessing from log timestamps.

### Pseudocode Test with Ledger

```java
@Test
void duplicateAfterAckGapDoesNotDuplicateBusinessEffect() {
    String eventId = "evt-777";

    source.publishAndAwaitConfirm(eventId);
    bridge.waitUntilDestinationConfirmed(eventId);

    // Test-only control: close source connection BEFORE source ACK.
    bridge.killBeforeSourceAck(eventId);
    bridge.restartAndAwaitRedelivery(eventId);

    destination.awaitBusinessProcessed(eventId);

    assertEquals(1, database.countBusinessEffects(eventId));
    assertTrue(destination.deliveryAttempts(eventId) >= 1);
    // If test hook guarantees true ACK gap, assert duplicate attempts.
}
```

Components `source`, `bridge`, `destination`, and `database` belong to **custom test infrastructure**; this is pseudocode illustrating assertions, not a standalone compilable test. Tests should capture barrier/log evidence proving B confirmed before A ACKed.

### Proper Pass/Fail Criteria

- **PASS (safety):** B confirmed, A never ACKed early, all logical IDs reconciled after recovery.
- **PASS (idempotency):** despite duplicate deliveries, DB records one business effect per event.
- **INCONCLUSIVE:** fault missed the target window; destination confirm or source ACK sequence not observed.
- **FAIL:** confirmed logical ID lost outside retention contract; premature source ACK caused missing destination data; duplicate produced double business side effects.

## 25. Connecting Clusters During Migration from Old to New

A migration plan often combines Shovel, parallel consumers, and a rollback window:

| Phase | Action | Gate to Next Phase |
| --- | --- | --- |
| Preparation | Provision B topology, users, TLS, consumers | Quorum/permissions/schema validated |
| Enable Shovel | `on-confirm`, bounded prefetch | Link running, routing accurate, confirms observed |
| Data sync | Move backlog A → B | Ledger IDs reconciled |
| Shadow/validation | B runs test/validation path | Zero duplicate side effects |
| Producer cutover | Stop/switch write target carefully | No unplanned parallel write streams |
| Drain source | Wait for ready/unacked plus backlog/TTL/DLQ | Zero unresolved IDs |
| Hold rollback window | Evaluate cutover; retain copies/backups per policy | SLOs/health and audit met |
| Decommission | Stop link, revoke rights, clean approved resources | Never delete queues still holding messages |

### If Rolling Back to A Is Required

Never blindly enable Shovel B→A across the whole queue without ownership and loop-prevention rules. Once B has processed some events, reverse-replaying can introduce duplicates on A. Define source of truth and reconciliation strategy, keep idempotency keys, and prevent symmetric Shovels from looping infinitely.

### "Transfer Done" Must Be Based on Event IDs

Two queues can both report `messages_ready=0` while:

- The bridge still holds `unacked` messages.
- Messages moved into DLQ/retry.
- Consumer B ACKed early before committing the database.
- A never issued publisher confirms for some events.
- Duplicates were absorbed by idempotency.

Only close the migration once **every logical event targeted for transfer is reconciled**.

## 26. Runbook When a Cross-Cluster Link Fails

### Step 1 — Determine Scope

- Which Shovel/Federation link, source/destination URIs, and vhosts are involved?
- Does the link report `running`, `starting`, or `terminated`?
- Is one link down, or the entire WAN/site?
- Were there recent releases, TLS cert/credential rotations, or policy/queue migrations?
- What is the status of producer confirms on A/B and consumer ACKs on B?

### Step 2 — Inspect Both Ends

```bash
# In RabbitMQ environments with admin authorization.
rabbitmqctl shovel_status --formatter=pretty_table
rabbitmqctl federation_status

# For critical quorum queues:
rabbitmq-queues quorum_status -p orders_src it.transfer.source.q
# Run the corresponding command on cluster B / vhost orders_dst:
rabbitmq-queues quorum_status -p orders_dst it.transfer.destination.q
```

Never run `quorum_status` on the wrong cluster and assume the destination queue is healthy. Check DNS, AMQPS TLS, auth, permissions, source consumer counts, source unacked, destination routing, and Management plugin status.

### Step 3 — Assess the ACK Gap

1. Check which `ack-mode` the link uses.
2. With `on-confirm`, rising source unacked during a WAN outage can reflect normal data protection.
3. With `on-publish`/`no-ack`, assess whether messages were deleted from A before B confirmed.
4. If duplicates appear after reconnect, **never purge** the queue to "fix counts"; verify consumer B's idempotency.
5. If B lacks bindings, inspect publisher returns/routes and never mark transfers succeeded based only on publish API calls.

### Step 4 — Recover

- Fix network/DNS/TLS/permissions/topology, changing one variable at a time.
- Ensure source and destination queues have the right types/retention.
- Let plugin mechanisms restore the link; monitor reconnects, flow control, and latency.
- Drain backlogs under bounded rate/prefetch.
- Do not restart multiple quorum nodes simultaneously to "fix a link" if the cluster currently holds majority.
- Use idempotency and outboxes/ledgers to replay `IN_DOUBT` or orphaned events.

### Step 5 — Reconcile and Close

- Count logical IDs slated for transfer vs. IDs committed on B.
- Check source ready/unacked and destination ready/unacked/retry/DLQ.
- Classify blocked duplicates and events missing outcomes.
- Report downtime, throughput, confirm p95/p99, and reconnect counts.
- Log configuration changes, incident ID, and prevention recommendations.
- Close the incident only when business SLOs recover, not merely when TCP opens on both sides.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `on-confirm` as exactly-once | Duplicates after B confirms but A ACK is lost | Idempotency by event ID |
| Picking `no-ack` because queue A drains fast | Message loss when bridge dies mid-flight | Use `on-confirm` for critical data |
| Picking `on-publish` for speed without risk review | Source ACK before destination confirm | Accept intentionally or redesign |
| Treating confirm B as consumer B completion | Closing migrations prematurely | Verify business commit, ACK, and DLQ |
| Assuming `RabbitTemplate.convertAndSend` return means publish succeeded | Unknown whether broker B accepted it | Correlated publisher confirms |
| Monitoring only source `ready` count | Misses unacked, DLQ, destination backlog | Track multi-state counts and event ledger |
| Retrying with a new message ID / event ID | Breaks deduplication | Keep business ID stable |
| Using `deliveryTag` or `redelivered` to dedup | Misses duplicates from bridge republishes | Unique event ID |
| Assuming Java auto-recovery safely replays all publishes | Leaves in-flight publishes `IN_DOUBT` | Explicit recovery policy/ledger/outbox |
| Raising prefetch without bounds | Unacked bursts and memory pressure | Tune by throughput/latency |
| Letting Shovel auto-declare destination queues | Creates classic queue instead of quorum | Predeclare topology, validate |
| Trusting Shovel `running` means data safety | Misrouting or stuck consumer B | Confirm/return + E2E metrics |
| Treating queue federation as synchronous cross-cluster mirror | Queue B stays empty despite active link | Understand demand-driven transfer |
| Mixing exchange federation and queue federation carelessly | Unintended multiple copies | Separate topology/ownership |
| Setting up bidirectional Shovels on same queues | Message loops and amplification | Unidirectional design/cutover rules |
| Setting TTL shorter than WAN outage budget | Messages expire before transfer | Retention capacity planning |
| Ignoring `mandatory`/unroutables | Source ACKed even though B had no queue | Verify routing and returns |
| Putting URI credentials into Git/logs | Secret leakage | Secret injection and scrubbed definitions |
| Skipping TLS hostname verification | Vulnerable to broker impersonation | AMQPS with CA/hostname verification |
| Deleting/purging queue A before reconciliation | Loses ability to retry/reconcile | Drain by logical IDs |
| Not checking queue quorum on both sites | "Cluster up" while queue is unwritable | Check membership per queue |
| Confusing duplicate deliveries with duplicate business effects | Wrong reports or missing dedup | Track both attempts and DB effects |
| Post-outage reconnect storms | Overloads B, triggers continuous flapping | Cap links, prefetch, rate, and retries |
| Not testing the B-confirm-to-A-ACK fault window | Misses primary duplicate window | Deterministic barrier/kill hooks |

## 28. Comprehensive Hands-On Lab

**Scenario:** transfer 5,000 `orders.created` events from Cluster A to Cluster B via Shovel. Goal: exercise `on-confirm`, verify the duplicate window, prevent double processing, and produce a reconciliation report.

### Part A — Setup

1. Provision two separate test RabbitMQ clusters (or two vhosts on one broker solely to learn mechanics, **never** mistaking it for WAN/failover testing).
2. Declare `it.transfer.source.q` on A and `it.transfer.destination.q` on B; document queue type, durable/quorum, TTL/DLX.
3. Create dedicated users/vhosts, enable TLS, and restrict permissions.
4. Write a producer setting `messageId=eventId` with publisher confirms on A.
5. Build consumer B recording `processed_events` unique(`eventId`) alongside business effects in one transaction.

### Part B — Shovel Happy Path

1. Enable `rabbitmq_shovel` and `rabbitmq_shovel_management`.
2. Create dynamic Shovel with `ack-mode=on-confirm`, `reconnect-delay=5`, and `src-prefetch-count=20`.
3. Publish a batch of 5,000 logical IDs to A, recording the confirmed ID set.
4. Watch source `ready/unacked`, destination `ready/unacked`, link status, and business commits.
5. Wait with a bounded deadline; reconcile processed IDs on B and any DLQ entries.

### Part C — WAN Disconnect

1. Cut A↔B connectivity in the lab while keeping broker storage intact.
2. Observe Shovel reconnect attempts and source unacked/ready counts.
3. During the fault, continue publishing a small controlled load.
4. Restore WAN; measure reconnect time and backlog drain rate.
5. Reconcile confirmed logical IDs and duplicates.

### Part D — Duplicate Window

1. Use a test-only bridge or fault injection that pauses **after confirm B, before ACK A**.
2. Send `evt-777`; confirm B acknowledged the first copy.
3. Kill the bridge/source connection before the source ACK.
4. Restart the bridge so A redelivers.
5. Assert **duplicate deliveries/republishes may occur**, yet DB shows one business effect.
6. Do not use `redelivered` on B as the deduplication key.

### Part E — Comparing ACK Modes

1. On a separate test dataset, try `on-publish` or `no-ack`.
2. Inject a crash before destination confirm/acceptance.
3. Observe cases where A ACKed yet B lacks the message.
4. Document this as **data-loss risk** in the fault model; never use these modes on critical pipelines without review.
5. Restore `on-confirm` and verify settings via Management/CLI.

### Part F — Cutover and Report

1. Shift producers from A to B under a transparent freeze/dual-write window plan.
2. Measure source ready/unacked, destination backlog, confirmed IDs, processed IDs, DLQ, and duplicate counts.
3. Stop Shovel only after reconciliation; never purge A prematurely.
4. Write a summary table covering safety, availability, data retention, and business correctness.
5. Document reconnect, credential rotation, and alerting runbooks.

### Pass Criteria

- Accurately explains **ACK A after confirm B** under `on-confirm`.
- Identifies the duplicate window that confirms alone cannot eliminate.
- Consumer B uses stable IDs and transactions to commit business effects once.
- Unroutable destination cases are never marked transferred successfully.
- Reconnects maintain bounded load with active monitoring/alerts.
- Reconciliation covers ready, unacked, retry/DLQ, and business state.
- Never calls every timeout "lost message."
- Distinguishes Shovel, exchange federation, queue federation, and intra-cluster replication.

## 29. Self-Check Questions

1. In cross-cluster transfers, how do source consumer ACK and destination publisher confirm differ?
2. Why is `on-confirm` safer than `on-publish` when prioritizing message retention?
3. Why does `on-confirm` still allow duplicates?
4. When B has confirmed but A has not yet received ACK, what happens if Shovel dies?
5. At what point can `no-ack` lose data?
6. Is source queue `messages_ready=0` enough to prove transfer completion?
7. Why does a publisher confirm ACK not prove a binding routed the message to the right queue?
8. When a publish attempt to B times out, is the right status "lost" or "in-doubt"?
9. What does `reconnect-delay` control, and what does it **not** solve?
10. Why does a list of source/destination URIs not guarantee a quorum queue retains majority?
11. When is Shovel a better fit than exchange federation?
12. Does queue federation move every message even when the destination site has no consumer demand?
13. Can `redelivered` on B catch every duplicate?
14. What roles do `eventId`, `messageId`, and `deliveryTag` play in deduplication?
15. Why does Java client automatic recovery not guarantee completely safe publish retries?
16. How does an oversized prefetch over a slow WAN affect source `unacked`?
17. During cluster migration, what happens if dual-publish and Shovel stay active together?
18. Why can configuring bidirectional Shovels create a message loop?
19. Does idempotency guarantee processing order between updates v1 and v2 of an order?
20. If TTL expires on A before the WAN recovers, is that a replication bug or a retention setting?
21. Which metrics/alerts detect repeated Shovel reconnect loops?
22. When should tests use barrier/hooks instead of random sleeps?
23. How do you prove B produced only one **business effect** even when two physical messages arrived?
24. By what reconciliation criteria is a transfer considered complete?

## 30. Summary Takeaways

When RabbitMQ transfers messages **between two independent clusters**, separate **destination publisher confirms**, **source consumer ACKs**, and **destination consumer business ACKs**. Use `Shovel ack-mode=on-confirm` for reliability-sensitive flows: ACK A only after B confirms. Still, **confirm B and ACK A are non-atomic**, so if the connection drops in between, A can redeliver and B receives a duplicate.

`on-publish` and especially `no-ack` accept message-loss risks. Reconnects restore transport connectivity without knowing whether every in-doubt attempt committed; classify `IN_DOUBT` explicitly, preserve stable logical event IDs, and build **idempotent** consumers. Federation also uses connections and follows different semantics from Shovel: exchange federation distributes events, while queue federation shifts work by consumer demand rather than mirroring queues synchronously.

A safe cross-cluster pipeline within defined limits requires **proper topology, fitting queue persistence/quorum, TLS, bounded prefetch, monitoring, retry/DLQ, idempotency, and a reconciliation ledger**. Never treat an open TCP port, a `running` Shovel, or source queue `ready=0` as proof the workflow finished. Conclude only from event ID sets, message states, and real business SLOs.

## Official References

- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic)
- [RabbitMQ — Configuring Static Shovels](https://www.rabbitmq.com/docs/shovel-static)
- [RabbitMQ — Exchange and Queue Federation](https://www.rabbitmq.com/docs/federation)
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues)
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges)
- [RabbitMQ — Distributed RabbitMQ](https://www.rabbitmq.com/docs/distributed)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ Java Client Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — AMQP (RabbitMQ)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
