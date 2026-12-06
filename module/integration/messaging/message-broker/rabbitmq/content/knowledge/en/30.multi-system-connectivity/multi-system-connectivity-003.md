# What Needs Do Exchange Federation and Queue Federation Serve?

## Learning Objectives

In the RabbitMQ module, we have seen producers publish messages to an **exchange**, exchanges route via **bindings/routing keys** to queues, and consumers process and ACK/NACK them. That architecture is usually sufficient within a single cluster on a stable internal network. However, when an enterprise spans multiple data centers, regions, or independent administrative environments, or needs to migrate workloads between two RabbitMQ clusters, merging all brokers into **a single WAN-spanning cluster** can introduce unwanted latency and network partition risk.

The **RabbitMQ Federation plugin** connects **independent** brokers/clusters over AMQP 0-9-1 and forwards messages asynchronously. Federation has two forms serving different goals:

- **Exchange federation:** forwards/copies a message stream from a source exchange to an exchange in one or more target regions, typically driven by target binding demand; suitable for event distribution (*publish/subscribe*).
- **Queue federation:** moves messages between logically paired queues when consumers need work in another region; suitable for load sharing/draining backlog of a **work queue** without intentionally duplicating a job to run multiple times.

After this lesson in the **Multi-System Connectivity** chapter, you will be able to:

1. Accurately describe `upstream`, `downstream`, federation link, upstream parameter, and federation policy.
2. Choose **exchange federation** or **queue federation** based on business needs: whether each region needs **event copies** or multiple regions **share work**.
3. Distinguish federation from RabbitMQ **clustering**, **quorum queues**, **Shovel**, and RabbitMQ Streams replication/replay.
4. Configure both types of federation using `rabbitmq-plugins`, `rabbitmqctl set_parameter`, and `set_policy` on lab brokers.
5. Use Java Client/Spring Boot to publish and consume from the right exchanges/queues without confusing broker configuration with application configuration.
6. Explain reconnects, cross-broker confirmations, duplicates, ordering, TTL, binding propagation, load limits, and risks of combining both federation types.
7. Build a two-cluster lab, failure test matrix, and verification/rollback procedure for federation links.

> **Scope:** AMQP 0-9-1 with the RabbitMQ Federation plugin. Examples use RabbitMQ 4.x syntax (cross-checked against current documentation); features depend on version, plugin, and queue type. Federation **does not automatically create a distributed transaction or exactly-once delivery**. Spring Boot 3.x/4.0–4.1 uses `spring-boot-starter-amqp`; from Spring Boot 4.2+, use `spring-boot-starter-rabbitmq` for Spring AMQP 0-9-1.

## 1. Two Very Different Business Requirements

### Case A — Distributing the Same Event Type to Multiple Systems

Order Service in region **A** emits `order.created.v1`. Billing in A and Analytics in B **both** need to react to this event, with each service maintaining its own queue and processing state.

```mermaid
flowchart LR
    P["Order Service A"] -->|"order.created.v1"| EA{{"orders.events<br/>exchange A"}}
    EA --> QA[("billing.events.q<br/>region A")]
    QA --> CA["Billing A"]
    EA -. "Exchange Federation<br/>copies matching events" .-> EB{{"orders.events<br/>exchange B"}}
    EB --> QB[("analytics.events.q<br/>region B")]
    QB --> CB["Analytics B"]
```

Here, **one logical event** is meant to reach **two independent queues**. Each consumer processes it according to its own domain logic, and one event legitimately yields two deliveries in two regions. You need **exchange federation**.

### Case B — Two Regions Processing a Shared Worklist

Image/video processing or report generation workloads are placed into a queue in region **A**. When A has no idle consumers while region **B** has available workers, we want to move **pending work** to B, **not** intentionally execute the same job in both A and B.

```mermaid
flowchart LR
    PA["Producer A"] --> Q1[("image.jobs.q<br/>region A")]
    Q1 -->|"Queue Federation<br/>only when demand/spare work exists"| Q2[("image.jobs.q<br/>region B")]
    Q2 --> WB["Worker B"]
    Q1 --> WA["Worker A<br/>prioritized when present"]
```

Queue federation models a **logical queue** spanning multiple brokers, where messages can **relocate to reach an active consumer**. *Locality* is prioritized. You need **queue federation**, not exchange federation that would duplicate jobs.

### Quick Selection Table

| What Do You Want? | Right Approach |
| --- | --- |
| Both sites need copies of `OrderCreated` for different purposes | **Exchange federation** |
| Each job should be processed by **one business consumer**, possibly at another site | **Queue federation** + idempotency |
| Transfer backlog along a fixed path regardless of downstream consumer demand | **Shovel** or migration tool |
| Single queue with replicated state and leader election within the **same cluster** | **Quorum queue**, not federation |
| Long-term event log retention requiring offsets/replay | **RabbitMQ Streams** or dedicated event log |
| Transmit events between independent clusters over WAN, tolerating lag and reconnects | **Federation** |

## 2. Federation Does Not Turn Two Brokers into One Cluster

```text
            Cluster A                    Cluster B
    +-------------------+        +-------------------+
    | node A1, A2, A3   |        | node B1, B2, B3   |
    | vhost A           |        | vhost B           |
    | separate metadata |        | separate metadata |
    | separate queues   |        | separate queues   |
    +-------------------+        +-------------------+
              |                           ^
              +------ AMQP 0-9-1 ----------+
                     federation link
```

Two clusters can live in different geographic regions, use separate accounts/vhosts/permissions, have different node counts, and even run different RabbitMQ versions if AMQP-compatible. The Federation plugin **connects** and **transfers messages**, and does **not**:

- Merge into a **single Raft quorum** across two clusters.
- Synchronize all **users, vhosts, ACLs, policies, exchanges, queues, and bindings** like a shared metadata store.
- Turn queue B into a Raft follower of queue A.
- Guarantee replay of all historical messages published before federation was enabled.
- Create atomic transactions across databases, producers, upstream, and downstream.
- Automatically handle schema evolution or business idempotency.

**Why is it WAN-friendly?** Federation uses **asynchronous** AMQP connections, automatically retries reconnecting on link drops, and reduces synchronous coupling between clusters. In return, replication/movement lag, backlogs on both sides, and potential duplicates must be managed. If site A goes down, site B can keep working on **data already in B**, but you cannot assume every new message in A has already reached B.

## 3. Upstream, Downstream, and Federation Link

In a **federation link**:

- **Upstream:** the **source** broker or cluster holding the exchange/queue from which the link receives messages.
- **Downstream:** the **target** broker or cluster running the federation link to upstream.
- **Upstream parameter:** runtime configuration stored on **downstream**, containing the upstream connection URI and link options.
- **Federation policy:** binds that upstream to exchanges or queues matching a regex **on downstream**.
- **Upstream set:** group of multiple upstreams. RabbitMQ provides an implicit set named `all` containing all upstreams in the vhost.

```mermaid
flowchart LR
    A["Broker A<br/>upstream"] -->|"AMQP federation link"| B["Broker B<br/>downstream"]
    C["set_parameter federation-upstream<br/>on B"] -.-> B
    D["set_policy ...<br/>on B"] -.-> B
    E["Apps publish/consume on B"] --> B
```

**Common pitfall:** for B to receive messages from A, **declare the federation upstream and policy on B**, rather than putting an arbitrary policy on A expecting A to push. The link on B initiates the AMQP connection to A. In basic setups, the upstream exchange/queue on A **does not need** to be a federated resource itself.

### Three Configuration Components

| Component | Where It Lives | Example | Function |
| --- | --- | --- | --- |
| `federation-upstream` | Downstream B, per vhost | `source-A` | URI/credentials, reconnect, ACK mode |
| `federation-upstream-set` | Downstream B, per vhost | `region-sources` | Groups multiple upstreams into one set |
| Regular policy | Downstream B, per vhost | `orders-exchange-link` | Attaches upstream to specific exchanges/queues |

A resource generally has only **one effective regular policy** when multiple policies match: the highest-priority policy wins. Therefore, if you need TTL/DLX/queue limits and federation in the **same queue policy**, **merge the definition keys** appropriately rather than expecting two regular policies to stack automatically.

### Minimal Configuration Flow

```text
1. Enable the federation plugin on the downstream cluster.
2. Provision exchanges/queues/bindings on each broker per contract.
3. On downstream: set_parameter federation-upstream <name> <URI>.
4. On downstream: set_policy <pattern> <federation-upstream>.
5. Inspect rabbitmqctl federation_status.
6. Publish/consume through the application and verify real data.
```

## 4. Exchange Federation: Copying Event Streams by Routing

A **federated exchange** on B subscribes to an exchange on A, receives matching messages, and injects them into **exchange B** as if published locally. Each queue on B applies its own bindings.

### How It Works

1. B has exchange `fed.orders.events` and queue `analytics.orders.q` bound with key `order.created.v1`.
2. B has a federation policy on that exchange referencing upstream A.
3. The federation link creates an **internal upstream queue on A**, with bindings derived/aggregated from B.
4. When a producer publishes `order.created.v1` to exchange A, matching copies enter the internal queue.
5. The link consumes from A's internal queue, republishes to exchange B, and downstream queues receive it.
6. With an appropriate ACK mode, the link ACKs the message at A after receiving a publisher confirm from B.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher A
    participant EA as Exchange A
    participant UQ as Internal upstream queue A
    participant F as Federation link B
    participant EB as Exchange B
    participant QB as Analytics queue B
    P->>EA: order.created.v1
    Note over EB,QB: Binding on B: order.created.v1
    EB-->>F: Binding demand synchronized asynchronously
    F-->>UQ: Create/update upstream binding
    EA->>UQ: Match and buffer message for link
    UQ->>F: Deliver
    F->>EB: Republish order.created.v1
    EB->>QB: Route per binding on B
    EB-->>F: Downstream confirm per config
    F-->>UQ: Upstream ACK per ack-mode
```

### What Needs Does Exchange Federation Serve?

**One-to-many regions:** events from Order Service in A need to reach Analytics B, Audit C, and Customer Notification D. Each destination has its own queue, retention, retries, and consumers. One event can be processed **independently at multiple sites** per business goals.

**Selective routing:** exchange federation transmits messages relevant to downstream bindings (synced asynchronously). It does not necessarily copy every upstream event when B has no interested consumer/queue.

**Warm standby:** can sustain a stream of critical events at a standby site. However, proper **schema/data state synchronization** and retention must be designed; federation **does not replicate databases** or deliver RPO=0 on its own.

### Key Limitations

- **Not queue mirroring:** upstream and downstream queues remain independent. Events are **copied** to the downstream exchange; messages in queue A (if routed there) still belong to workflow A.
- **Binding propagation is eventual:** right after adding a binding on B and publishing immediately on A, there is no guarantee the binding has reached the internal queue on A. Wait for links/policies/bindings to stabilize before expecting events to transfer.
- **No historical replay by default:** a message published before the internal upstream queue/binding existed will not magically appear on B.
- **Exchange types:** use the same exchange type on upstream and downstream; mismatched types can yield unpredictable routing.
- **Default exchange** (empty name) and exchanges declared with `internal=true` are not valid targets for exchange federation.
- **Multi-hop/loops:** `max-hops` defaults to `1`; raising it or adding multiple paths can produce duplicate copies downstream, even though federation has loop-limiting controls.
- **Internal upstream queue:** defaults to `classic` queue type, and can use `queue-type=quorum` if supported by the version. Deleting/recreating link resources or changing types without a plan risks losing backlog.

## 5. Queue Federation: Moving Work According to Consumers

**Federated queues** are queues on independent brokers/clusters linked into **one logical work queue**. Unlike exchange federation, the goal is not to copy the entire event stream to every site; the goal is to **move pending work to a site with available processing capacity**.

### How It Works

Suppose A has queue `fed.image.jobs.q` containing E1/E2/E3. B has a queue of the same name and an active consuming worker. A has no active consumer.

```mermaid
sequenceDiagram
    autonumber
    participant PA as Producer A
    participant QA as Queue A
    participant F as Federation link B
    participant QB as Queue B
    participant WB as Worker B
    PA->>QA: Publish jobs E1,E2,E3
    WB->>QB: basic.consume (waiting for work)
    QB-->>F: Local consumer needs messages
    F->>QA: Low-priority consumer requests spare messages
    QA->>F: Delivery of a pending job
    F->>QB: Republish job into queue B
    QB->>WB: Deliver
    WB-->>QB: ACK after processing
    F-->>QA: Upstream ACK per ack-mode
```

A federated queue only pulls messages when **downstream has a consumer needing work**, the local queue is empty, and upstream has **spare messages** not being claimed by local consumers. Federation uses **consumer priorities** to favor processing at the origin site. In standard behavior, if upstream has local consumers actively handling work, forwarding may not occur or may drop sharply.

### What Needs Does Queue Federation Serve?

**Cross-site load sharing:** a system generates jobs across regions, each with workers; when region A lacks workers, excess jobs can move to B.

**Blue–green migration:** create the corresponding queue on the green cluster, use federation to move pending work to match new worker demand, and shift traffic in phases. This is not a database copy tool or an RPO=0 guarantee when shutting down the old cluster.

**Locality-sensitive services:** prioritize workers processing near where jobs originate to save WAN traffic; cross regions only when needed.

### Important Limitations

1. Queue federation **does not propagate bindings** from B to A. Producers at A still need exchanges/bindings routing into queue A; queue B needs valid topology for local publishes.
2. `basic.get` polling on B **does not trigger pulling messages from upstream** when queue B is empty. You need a long-lived registered consumer via `basic.consume` or `@RabbitListener`.
3. Messages can be **reordered** across different paths; global FIFO across sites is not promised.
4. Queue arguments apply **per queue**. `x-max-length`, DLX, and TTL on B do not alter A's configuration.
5. When a message moves from queue A to queue B, **per-queue/per-message TTL may be recalculated/reset** per federation mechanics. Do not use broker TTL as an absolute cross-site business clock.
6. Queue federation **does not handle loops the same way exchange federation does**; in complex multi-directional setups, a message can bounce across queues multiple times.
7. A multi-hop A↔B↔C setup **does not automatically pull** messages from A to C just because C has a consumer; B must also satisfy demand conditions to fetch from A.
8. When consumers in both A and B have capacity, federation is **not a 50/50 fair scheduler**. Local priority and upstream spare-message state govern distribution.

**To be clear:** queue federation does not deliberately duplicate a job to every site like exchange federation. However, **physical messages can still be duplicated due to retries/lost confirms**, so workers must be idempotent by `jobId`.

## 6. Comparison Table: Exchange Federation vs. Queue Federation

| Criterion | Exchange Federation | Queue Federation |
| --- | --- | --- |
| Linked unit | Exchange A → exchange B | Queue A → queue B |
| Business intent | **Copy event stream** so multiple systems receive it | **Move work** to where idle consumers exist |
| Processing model | Pub/sub; destinations process independently | Work queue / competing workers on demand |
| When are messages transferred? | Per downstream routing/bindings while link is active | When downstream has consumer demand and upstream has spare messages |
| Binding demand | **Propagates bindings** asynchronously upstream | **Does not propagate bindings** |
| Data copies across sites | Messages can appear in queues across multiple sites | Does not intentionally replicate for two workers to run the same job |
| Upstream/downstream | Clear source → destination flow direction | Can define bidirectional links; logical peers |
| Reordering | Possible across multiple links/routes/retries | Especially likely when jobs take different paths |
| Network outage | Link reconnects; backlog follows config | Consumer B waits or takes local jobs, stops pulling from A |
| Multi-hop/loop | Has `max-hops`; still can duplicate over multiple paths | No equivalent hop limit to prevent bouncing |
| Typical use case | Events from A needed by Analytics/Audit at B/C | Excess jobs in A needed by workers in B |
| Replaces quorum replication? | **No** | **No** |

### Quick Rule of Thumb

> **Exchange federation:** "Multiple places need to receive **one event**."
>
> **Queue federation:** "One job needs to find **one place to run**."

These two rules are business design guidelines, **not protocol-level exactly-once guarantees**.

## 7. Additional Comparison with Clustering, Quorum Queues, and Shovel

| Technology | Link Layer | Data Model | When to Use? |
| --- | --- | --- | --- |
| RabbitMQ **clustering** | Multiple nodes into **one cluster** | Shared metadata, inter-node comms, queue leaders | Site with reliable network, low RTT |
| **Quorum queue** | Replicas inside a cluster | Raft majority, queue data replicated | Need queue data safety across node failures |
| **Exchange federation** | Two independent brokers/clusters | Copies exchange stream per bindings | Cross-region event distribution |
| **Queue federation** | Two independent brokers/clusters | Moves jobs between queues on consumer demand | Cross-region worker load sharing |
| **Shovel** | Two AMQP endpoints, explicit config | Consumes from source queue, republishes to dest exchange/queue | Controlled transfer, backfill/migration, unidirectional pipeline |
| **RabbitMQ Streams** | Append/offset log and retention | Offset replay, dedicated stream protocol/mechanics | Long-retention event logs with replay |

**Federation ≠ Raft replication.** If cluster B needs node-failure tolerance inside B itself, configure quorum queues/replica placement for B's queues; federation only handles transfer between A and B.

**Queue federation ≠ Shovel:** Shovel moves messages along a configured pipeline **regardless of downstream consumer demand**. Queue federation respects consumer locality and spare capacity, making it better suited when distributing workloads across sites rather than draining all of queue A into B unconditionally.

## 8. Preparing Two Lab Brokers and Enabling the Plugin

This lab uses **two independent RabbitMQ brokers**:

```text
RabbitMQ A: rabbit-a  (upstream)
RabbitMQ B: rabbit-b  (downstream)
AMQP:       port 5672 inside Docker network
Vhost:      / (lab only)

Lab exchange: fed.orders.events
Queue on B:   analytics.orders.q
Queue federation lab (both A/B): fed.image.jobs.q
```

If Docker containers share a network, `rabbit-a`/`rabbit-b` resolve via Docker DNS. With Testcontainers, host ports are mapped **dynamically**: Java tests must use `getHost()`/`getAmqpPort()`, while internal federation URIs can use Docker network DNS aliases. **Do not hardcode host-mapped ports into container→container connections** when using a Docker network.

### Enable the Plugin on Downstream

On RabbitMQ **B** (or every node of cluster B):

```bash
rabbitmq-plugins enable rabbitmq_federation
rabbitmq-plugins enable rabbitmq_federation_management
```

`rabbitmq_federation_management` is only needed if you want the federation admin tab in the Management UI. In a multi-node cluster, the federation plugin must be enabled properly on all nodes. **Upstream A does not need a federation policy** if A only provides source exchanges/queues for B's link.

### Prepare Accounts and Resources

- Create a **dedicated federation user** for the link with minimal AMQP permissions on the exchanges/queues used by the link.
- Create exchanges, queues, and bindings per contract on each broker; do not use admin accounts as runtime credentials.
- In production, use **AMQPS/TLS**, verify certificates/hostnames, restrict network sources, and rotate secrets.
- A and B vhosts/queues/exchanges can differ in name, but **explicit mappings** must be configured; do not expect federation to auto-sync all resources.
- If URIs with passwords are stored in runtime parameters, admin accounts able to read parameters can view URIs containing secrets. Never paste real secrets into examples, shell history, screenshots, or CI logs.

**The following example commands use placeholder values for a lab environment.** Before running, replace `LAB_ONLY_PASSWORD` with a lab credential supplied by your secret store; never copy the string verbatim into production.

## 9. Step-by-Step Exchange Federation Setup

### 9.1. Source and Destination Topology

On **A**, provision exchange `fed.orders.events` of type `topic` (durable). If Billing in A also needs the events, bind Billing's own queue on A.

On **B**, create a **same-named exchange** `fed.orders.events` of type `topic` and queue `analytics.orders.q` with binding key `order.created.v1`.

```text
  A: fed.orders.events(topic)
           |
           | upstream -> internal federation queue
           v
  B: fed.orders.events(topic) -> analytics.orders.q
                              binding: order.created.v1
```

### 9.2. Create the Upstream Parameter on **B**

```bash
# Run on RabbitMQ B, vhost /.
# LAB_ONLY_PASSWORD credential is for test environments only.
rabbitmqctl set_parameter -p / federation-upstream source-A \
  '{"uri":"amqp://fed_link_lab:LAB_ONLY_PASSWORD@rabbit-a:5672/%2F","ack-mode":"on-confirm","reconnect-delay":3}'
```

`uri` points to **A**. `ack-mode=on-confirm` makes the link ACK messages upstream only after receiving publisher confirm downstream; this is the default and the conservative choice for most use cases. `reconnect-delay` is in **seconds**.

### 9.3. Apply the Policy to the **Exchange** on B

```bash
rabbitmqctl set_policy -p / fed-orders-exchange \
  '^fed\.orders\.events$' \
  '{"federation-upstream":"source-A"}' \
  --apply-to exchanges --priority 10

# Verify the policy is attached and the link is active.
rabbitmqctl list_policies -p /
rabbitmqctl list_exchanges -p / name type policy
rabbitmqctl federation_status
```

**Do not use `--apply-to queues`** for exchange federation. If the pattern does not match exchange B or the exchange has not been created yet, **no corresponding link appears**. If another policy matches exchange B with higher priority, the federation policy may not be the effective one.

### 9.4. Create the Binding on B Before Publishing

Because the upstream link receives routing demand from B's bindings **asynchronously**, wait for binding `order.created.v1` to sync before sending test events. Publishing right after declaring a binding creates a race condition; do not conclude the whole link is broken from the outcome of a single early message.

Recommended test sequence:

1. Create/upsert exchange A, exchange B, queue B, and binding B.
2. Wait until `federation_status` reports the link running and routing/binding indicators stabilize.
3. Publish `OrderCreated(eventId=E1)` to **exchange A** with routing key `order.created.v1`.
4. Verify **queue B** receives E1 and consumer B processes it.
5. Publish `order.cancelled.v1` while B **only** has a binding for `order.created.v1`; do not expect B to receive events outside its routing demand.
6. Add binding `order.cancelled.v1` on B, wait for propagation, publish E2, and verify transfer.

**Do not assume replay:** E0 sent before the link/upstream binding was ready may never reach B. If the business requires backfill, maintain an event store/outbox, stream retention, or separate replay pipeline.

## 10. Step-by-Step Queue Federation Setup

This second lab is **independent** of the exchange federation lab. Only link the two `fed.image.jobs.q` queues; do not also apply exchange federation to this job stream, to avoid duplication.

### 10.1. Create Queues on Both A and B

```text
A:
    queue fed.image.jobs.q
    publisher -> default exchange "" + routing key fed.image.jobs.q
    NO consumer A running yet

B:
    queue fed.image.jobs.q
    run consumer B via basic.consume or @RabbitListener
```

Queue federation **does not propagate bindings** from B to A. This example uses the **local default exchange** with the queue name as routing key, so each broker needs a same-named queue for local publishing.

### 10.2. Create the Upstream Parameter and Policy on **B**

```bash
# Run on broker B.
rabbitmqctl set_parameter -p / federation-upstream jobs-from-A \
  '{"uri":"amqp://fed_link_lab:LAB_ONLY_PASSWORD@rabbit-a:5672/%2F","queue":"fed.image.jobs.q","ack-mode":"on-confirm","reconnect-delay":3}'

rabbitmqctl set_policy -p / fed-jobs-queue \
  '^fed\.image\.jobs\.q$' \
  '{"federation-upstream":"jobs-from-A"}' \
  --apply-to queues --priority 10

rabbitmqctl list_policies -p /
rabbitmqctl list_queues -p / name consumers messages_ready policy
rabbitmqctl federation_status
```

`--apply-to queues` makes **queue B** a federated queue. The destination needs a **long-lived registered consumer** to pull work across federation. Do not use `basic.get` polling on an empty queue B and conclude the link is broken: RabbitMQ **does not trigger remote pulls on queue federation** from a `basic.get` call.

### 10.3. Test Consumer Locality

**Case A — no local consumer on A:** publish E1/E2/E3 to queue A, start consumer B. Once the link is ready and B needs work, messages can transfer A → B for worker B to process.

**Case B — active consumer on A:** start consumer A before publishing E4/E5. Queue federation favors local consumers on A, so do not expect a 50/50 split with B. Results depend on backlog/spare capacity and link timing.

**Case C — B uses `basic.get`:** stop consumer B, publish E6 only on A, then call `basic.get` on queue B. Expect no automatic remote fetch from polling; this is an intentional limitation of queue federation.

**Case D — reverse direction:** for A to pull work from B as well, configure an appropriate upstream/policy **on A** pointing to B, then test loops/ordering/TTL/idempotency. A unidirectional B ← A link does not automatically become bidirectional.

## 11. Java Client: Producers and Consumers in the Lab

### 11.1. Publisher Sending to Exchange A

```java
package com.example.federation;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class OrderEventPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbit-a");  // Lab environment DNS
        factory.setPort(5672);
        factory.setVirtualHost("/");
        factory.setUsername("orders_pub");
        factory.setPassword(System.getenv("RABBITMQ_A_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            String eventId = "E1001";
            String payload =
                    "{\"eventId\":\"" + eventId + "\","
                    + "\"eventType\":\"order.created.v1\","
                    + "\"orderId\":\"DH-1001\"}";

            channel.confirmSelect();
            channel.basicPublish(
                    "fed.orders.events",
                    "order.created.v1",
                    true,
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .deliveryMode(2)
                            .build(),
                    payload.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(10_000);
        }
    }
}
```

**Important:** the publisher ACK **at A** confirms broker A processed the publish under publisher-confirm semantics. It **does not** mean the event has transferred to exchange B or been processed by consumer B. For events required to reach B, monitor downstream delivery/processing and reconcile by `eventId`.

The example sets `contentType=application/json`, `messageId=eventId`, and `deliveryMode=2` (persistent). Consumers must still validate JSON schema and eventId; these properties alone do not guarantee downstream delivery or business exactly-once behavior.

### 11.2. Consumer Receiving at Queue B

```java
package com.example.federation;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class AnalyticsConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbit-b");
        factory.setUsername("analytics_consumer");
        factory.setPassword(System.getenv("RABBITMQ_B_PASSWORD"));

        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();
        channel.basicQos(10);

        DeliverCallback onDelivery = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String event = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            try {
                // Persist eventId and side effect in the same DB transaction
                // to avoid duplicate processing after reconnect/federation retries.
                System.out.println("Received from B: " + event);
                channel.basicAck(tag, false);
            }
            catch (Exception failure) {
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume(
                "analytics.orders.q", false, onDelivery,
                consumerTag -> {});
        new CountDownLatch(1).await();
        // Real applications need shutdown hooks / closing channel and connection.
    }
}
```

This is an **illustrative consumer**, not a production template: real code needs JSON parsing/schema validation, inbox/idempotency, retry/DLX, non-leaky logging, and graceful shutdown. `basicAck` must only be sent **after business commit**, while `basicNack(requeue=false)` requires the queue to have a DLX if failed messages are to be retained.

When applied to **queue federation**, the consumer simply registers `basicConsume("fed.image.jobs.q", ...)` on B. Unlike `basicGet`, this informs the broker **a consumer is waiting**, allowing queue federation to request work from upstream.

## 12. Spring Boot / Spring AMQP: Configuring the Application in Its Proper Role

**Federation is a broker configuration**, not a feature automatically enabled by `@RabbitListener`. A Java/Spring application only publishes to exchanges or consumes from queues **on the broker it connects to**; separate federation links handle cross-broker transfer.

### Dependencies

```xml
<!-- Spring Boot 3.x / 4.0 - 4.1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

```xml
<!-- Spring Boot 4.2+: RabbitMQ AMQP 0-9-1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

In each project, select only the starter matching your Spring Boot branch; let the Spring Boot BOM manage Spring AMQP/Java Client versions.

### Analytics Consumer Configuration on B

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:rabbit-b}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:analytics_consumer}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

With `acknowledge-mode: auto`, the Spring container ACKs **after the listener returns cleanly**; do not confuse this with the Java Client's broker-side `autoAck=true`. If the listener throws, retry/requeue/DLX policies must be set explicitly to avoid poison loops.

### Topology B Owned by Downstream Service

```java
package com.example.analytics;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class AnalyticsTopology {
    @Bean
    TopicExchange federatedOrdersExchange() {
        return new TopicExchange("fed.orders.events", true, false);
    }

    @Bean
    Queue analyticsQueue() {
        return QueueBuilder.durable("analytics.orders.q").build();
    }

    @Bean
    Binding analyticsBinding(
            Queue analyticsQueue,
            TopicExchange federatedOrdersExchange) {
        return BindingBuilder.bind(analyticsQueue)
                .to(federatedOrdersExchange)
                .with("order.created.v1");
    }
}
```

Spring's `RabbitAdmin` can auto-declare exchanges/queues/bindings if the service has permissions. If platform/IaC manages exchanges centrally, separate shared exchange provisioning from runtime or grant exact permissions to avoid `ACCESS_REFUSED` at startup.

### Listener B

```java
package com.example.analytics;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AnalyticsOrderListener {
    private final AnalyticsOrderService service;

    public AnalyticsOrderListener(AnalyticsOrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "analytics.orders.q")
    public void onOrderCreated(String payload) {
        // Parse/validate JSON and record idempotency by eventId.
        // Do not ACK before the DB transaction succeeds.
        service.handleOnce(payload);
    }
}
```

`AnalyticsOrderService` is a business bean you implement. Because exchange federation copies an event from A to multiple sites, **the same `eventId` can legitimately appear in multiple queues**, and within **one queue** can also be redelivered on retry. Use a per-consumer/per-domain inbox to prevent duplicate side effects within that consumer.

### Spring Boot Worker B for Queue Federation

For queue federation, the listener subscribes directly to the **queue on B**:

```java
@RabbitListener(queues = "fed.image.jobs.q")
public void handleImageJob(String json) {
    imageJobService.processOnce(json);
}
```

You do not need to declare exchange federation for this listener to work. You must provision queue B and **queue A** (same name or matching upstream `queue` setting), apply the queue federation policy on B, and verify the link is running. Queue federation only lets B pull jobs on demand; it does not replace idempotent processing.

## 13. Federation Link Reliability: ACK Mode, Reconnect, Duplicates

A federation link is itself an **AMQP client**: it consumes from upstream and publishes to downstream. Every consumer/producer failure mode can occur on the link.

| `ack-mode` | When Upstream Is ACKed | Trade-off |
| --- | --- | --- |
| `on-confirm` (**default**) | Only ACKs upstream **after** the downstream broker confirms the publish | Safer under link/network failures; slower, still allows duplicates if confirm is lost |
| `on-publish` | ACKs upstream after sending publish to downstream, without waiting for confirm | Faster, but can lose messages if broker/connection fails |
| `no-ack` | Does not use upstream consumer acknowledgements | Fastest, but higher risk of message loss |

### Why Does `on-confirm` Still Produce Duplicates?

```mermaid
sequenceDiagram
    autonumber
    participant A as Upstream queue A
    participant F as Federation link
    participant B as Downstream broker B
    A->>F: Deliver E42
    F->>B: Publish E42
    B-->>F: Publisher confirm ACK
    F--xA: Upstream ACK lost due to network fault
    Note over A: E42 may be redelivered
    A->>F: Deliver E42 again
    F->>B: Republish E42
    Note over B: Two physical deliveries may exist
```

Hence, `on-confirm` is a sensible choice to reduce message loss during cross-broker failures, **not exactly-once**. Consumers and replay processes must maintain stable **`eventId`/`jobId`** values and be idempotent.

### Reconnects and Backlogs

- `reconnect-delay` controls the wait interval between reconnect attempts (seconds); it is not a federation SLA guarantee.
- `prefetch-count` bounds unACKed deliveries in flight on the link (default per Federation Reference is `1000`); too high a value increases RAM usage and in-flight counts.
- With **exchange federation**, messages waiting in the **internal upstream queue** can survive link outages according to configured queue type/TTL/expiry and resource lifecycle.
- Changing the **internal upstream queue** type from classic to quorum, altering `resource-cleanup-mode`, or deleting a policy/link can impact backlog; do not perform those changes mid-outage without a plan.
- With **queue federation**, initial backlog remains in queue A; B cannot fetch more while the A↔B link is down. Consumer B can still process work already transferred to B earlier.

**Publisher A confirming does not ensure B has received the message**, because confirmations at each hop are independent. If the business requires B to eventually receive every event, maintain a **durable event source** in the application (outbox/event log), reconcile by event ID, and maintain a backfill runbook.

## 14. Routing, Ordering, TTL, and Limitations of Federation

### 14.1. Exchange Federation Does Not Copy Every Event "Unconditionally"

If exchange B only binds `order.created.v1`, the link can optimize upstream to store/forward only events matching that demand. Binding updates are **eventually propagated**: there is no guarantee every event published right when a policy is enabled will reach B.

If the business needs copies of **all** events, explicitly declare the matching binding (e.g., `#` on a topic exchange) and accept the bandwidth, storage, ACL, and sensitive-data review costs. Never default to `#` just for "easy setup" when B only needs one event type.

### 14.2. Queue Federation Can Reorder Messages

Two jobs E1 and E2 published consecutively in A may take different paths: E1 runs locally in A while E2 moves to B. There is no **global** completion order across A/B. If a business key requires ordering:

- Include `aggregateId` and `eventVersion` so consumers detect order.
- Partition processing by key or pin processing of the same aggregate to one site.
- Add checking/buffering/out-of-order handling when needed, rather than hoping federation ensures cross-site FIFO.

### 14.3. TTL and Policies Apply Per Queue

Queue A and queue B can have distinct TTL, DLX, max-length, and overflow policies. When a message **moves via queue federation**, per-message/per-queue TTL may be **reset**. To enforce cross-site business deadlines, include `expiresAtEpochMs` or a validated event timestamp in the payload and check it in the consumer, rather than relying solely on queue TTL.

### 14.4. Do Not Arbitrarily Combine Both Federation Types on the Same Flow

Suppose exchange federation **copies** events from A to B **while** queue federation **moves** messages between receiving queues. An event could first be copied to both sites and then moved again by queue federation, yielding **two copies on the same site** unintentionally.

Do not enable both simultaneously just to "increase reliability." Separate domain events needing fan-out from work queues needing load sharing; if both are ever combined deliberately, draw the full graph, measure duplicates, isolate routing/queue names, and enforce idempotency.

### 14.5. Multi-Hop and Cyclic Topologies

Exchange federation limits hops via `max-hops` (default `1`), yet multiple paths to the same downstream can still cause duplicates. Queue federation has no equivalent loop/hop limit and does not automatically carry messages across multiple hops if intermediate nodes lack consumer demand.

Instead of complex multi-tier federation graphs, prefer **simple** topologies where each link has an owner, purpose, data classification, load limit, and runbook.

## 15. Information Security When Linking Multiple Systems

Federation bridges distinct **trust domains**. A federation user can read messages from upstream and publish downstream, so its permissions must be reviewed like any data-moving service account.

### Minimum Controls

1. Each upstream link uses **dedicated credentials**, scoped to specific vhosts and resources—never administrator or `guest` in production.
2. Use `amqps://` and proper certificate verification, checking approved hostnames and TLS versions/ciphers.
3. Restrict `configure/write/read` strictly to what federation needs to create internal resources and consume/publish as designed. Inspect broker logs on `ACCESS_REFUSED`.
4. Federate only exchanges/queues whose data is authorized to leave for site B; data residency/PII rules may forbid replicating certain events.
5. Never place full credentials in shell history, plaintext IaC, dashboard URLs, or tickets.
6. Store runtime parameters and policies via an appropriately restricted IaC/secrets pipeline.
7. `trust-user-id` defaults to false so upstream-supplied user IDs are not blindly trusted; enable it only after verifying the entire upstream trust chain.
8. Validate schema, size, event type, and message ID at consumers. Federation does not inspect bodies to protect apps from untrusted data.

**Do not grant broad `#`/`.*` topic permissions** just because a link carries multiple routing keys. Design an allowlist of events permitted to cross regions and protect downstream queues against accidental bindings leaking data.

## 16. Monitoring Link Health and Diagnostics

### Downstream CLI

```bash
# Plugin must be enabled and CLI user must have query permissions.
rabbitmqctl federation_status
rabbitmqctl list_parameters -p /
rabbitmqctl list_policies -p /

# Exchange federation:
rabbitmqctl list_exchanges -p / name type policy

# Queue federation:
rabbitmqctl list_queues -p / name consumers messages_ready policy
```

In the Management UI with the federation management plugin enabled, inspect **Admin → Federation Status → Running Links** and **Federation Upstreams**. When a link is not running, check: upstream URI, DNS/port, TLS, vhost, user permissions, whether the source exchange/queue exists, whether the policy actually matches the downstream resource, and whether the plugin is enabled on the node.

### Metrics to Watch

| Metric / Signal | Question to Answer |
| --- | --- |
| Link status / reconnect count | Is the inter-cluster AMQP path stable? |
| Throughput and link latency | How many messages cross each link and at what delay? |
| Internal upstream queue depth (exchange federation) | Is a backlog building at the source during a WAN fault? |
| Queue ready/unacked on A/B | Where is the work sitting, and are consumers processing it? |
| Binding/routing changes | Have newly added downstream bindings propagated yet? |
| Publisher confirm/NACK/return | Are brokers accepting publishes and routing properly? |
| DLQ, expired, rejected messages | Are messages being lost to TTL, overflow, or missing routes? |
| Duplicate eventId/jobId | Are retries/federation transfers causing repeated processing? |
| Oldest pending event / outbox age | Is RPO/lag exceeding SLA while the link is down? |

**Do not watch only "link green."** A running link does not prove exchanges/queues have right bindings, pre-federation messages were backfilled, or consumers processed them cleanly. Publish a **canary event with an eventId** at A and verify receipt/processing at B per the routing contract.

### Typical Configuration Errors

| Symptom | Likely Cause | Remediation |
| --- | --- | --- |
| No federation link appears | Plugin disabled; policy mismatch; missing downstream resource | Check plugin, `set_parameter`, `list_policies`, resource names |
| Link fails to connect upstream | Wrong DNS, port, vhost URI, auth/TLS | Test AMQP connectivity from B's environment to A; check logs and permissions |
| E1 exists on A, B receives nothing | Binding missing or not yet propagated on B; sent before link ready | Check bindings and internal upstream queue; test new event once stable |
| Message arrives at B but not in expected queue | Wrong exchange type/key/binding on B | Check real routing on B, mandatory returns, and queue bindings |
| Queue federation not pulling messages | Consumer B offline, queue B still has work, A has local consumer | Use `basic.consume`; check spare demand; do not use `basic.get` |
| Jobs move back and forth excessively | Multi-way queue federation graph / shifting consumer demand | Simplify topology, monitor movement and duplicates |
| Duplicate messages | Lost confirm/ACK, multi-path federation | Event ID + idempotent processing; never promise exactly-once |
| During WAN fault, B processes old events but gets no new ones | Link dropped, data hasn't reached B | Track backlog, reconnects, SLA, and outbox |
| Increasing `max-hops` causes duplicates | Multiple routes deliver the same event to B | Constrain graph, deduplicate by event ID |
| Queue B expires TTL sooner or later than A | Separate per-queue policies; TTL resets on move | Put deadline in payload, test actual TTL |
| Changing federation upstream policy drops backlog | Internal upstream queue cleaned up/recreated | Review `resource-cleanup-mode`, retention, and migration plan |
| Spring startup fails declaring exchange | Runtime app lacks `configure`; platform owns topology | Separate provisioning from runtime application |

## 17. Runbook When a Federation Link Is Interrupted

### Step 1 — Confirm Scope and Business Impact

- Is link A→B down, or does queue B simply lack consumers?
- For exchange federation, is there backlog in East's internal upstream queue A?
- For queue federation, are unprocessed jobs sitting in A, B, or both?
- Does producer A have an outbox source of truth and confirmed messages?
- Which events have strict business deadlines, and which tolerate delay?

### Step 2 — Do Not Destroy Data While Fixing

- Do not run `clear_policy`/`clear_parameter` before understanding effects on the **internal upstream queue** and backlog.
- Do not delete/redeclare queues just to "reset federation"; pending messages can be lost.
- Do not switch `ack-mode` to `no-ack` to hide timeouts on critical links.
- Do not layer exchange federation onto queues already using queue federation, as that can duplicate jobs.
- Do not change schemas on either side without verifying consumer compatibility.

### Step 3 — Restore Connectivity

1. Check DNS, firewalls, TLS certificates, credentials, and upstream vhost.
2. Check plugins and policies on **downstream**, and account permissions on upstream.
3. Let federation reconnect automatically per `reconnect-delay`; monitor logs/metrics.
4. Confirm the link is running and send a **new** canary message with the right routing key.
5. Monitor backlog drain and prevent retry floods as the WAN comes back.

### Step 4 — Final Reconciliation

- Compare distinct `eventId` counts between source outbox and downstream inbox/store across the fault window.
- If gaps exist, replay/backfill from durable source storage after checking contracts and DLQs.
- If duplicates exist, verify idempotency prevented duplicate side effects.
- Update actual SLO/RPO metrics, postmortem, runbook, and capacity planning.

**Do not treat a successful federation link reconnect as proof no events were lost** if source messages were dropped, expired, unrouted into the internal queue, or deleted by cleanup settings.

## 18. Hands-On Labs Comparing Both Modes

### Lab 1 — Exchange Federation: Events Reach Both Sites

1. Set up independent RabbitMQ A and B without joining a cluster.
2. Create topic exchange `fed.orders.events` on both A and B, queue Billing on A, and queue Analytics on B.
3. Enable the plugin on B, create upstream `source-A`, and apply policy `--apply-to exchanges`.
4. Bind `order.created.v1` on B and wait for propagation.
5. Publish an event with `eventId=E001` to A; assert both Billing A and Analytics B receive it.

**Expected:** both application queues receive copies of the same business event. This is intended business fan-out, not a duplicate side effect within one consumer.

### Lab 2 — Exchange Federation: Selective Binding

1. Bind only `order.created.v1` on B, not `order.cancelled.v1`.
2. Publish a Cancelled event in A; verify B has no demand for this route.
3. Add the Cancelled binding on B, wait for propagation, then publish a new event.
4. Prove the new event reaches B while the older event does not replay retroactively.

### Lab 3 — Queue Federation: Worker B Takes Work from A

1. Create queue `fed.image.jobs.q` on both A and B.
2. Set upstream and policy `--apply-to queues` on B.
3. Stop consumer A and start `basic.consume`/`@RabbitListener` on B.
4. Publish three jobs on A and wait for B to process them.
5. Verify each business `jobId` runs once and backlog on A drains over the link.

### Lab 4 — Queue Federation: Local Consumers Prioritized

1. Start a consumer on A without changing the federation policy.
2. Publish more jobs on A.
3. Observe jobs being handled on A due to locality; do not hard-assert that B must get exactly 50%.
4. Stop consumer A and observe B pulling spare messages when needed.

### Lab 5 — Queue Federation and `basic.get`

1. Stop consumer B so queue B has no active consumer.
2. Send jobs to queue A without sending locally to B.
3. Poll queue B with `basic.get`.
4. Explain why returning empty does not mean federation is broken.

### Lab 6 — A↔B Network Cut and Recovery

1. Use Toxiproxy/firewall rules in the **lab** to cut federation traffic while keeping both brokers alive.
2. Publish new events on A while the link is down; watch source/outbox and internal upstream queue for exchange federation.
3. For queue federation, verify B only handles jobs already stored locally during the cut.
4. Restore the link, watch reconnect and backlog drain; do not assert a fixed timing.

### Lab 7 — Lost ACK and Consumer Idempotency

1. Simulate downstream confirm succeeding while the link disconnects before upstream ACK.
2. Observe the message being redelivered/forwarded again.
3. Use unique `eventId` or `jobId` so no duplicate invoice/job side effect occurs.

### Lab 8 — TTL, Max-Length, and Policy Priority

1. Set different TTL/limits on queues A and B in the lab.
2. With queue federation, move jobs and observe queue-specific TTL behavior.
3. Create two regular policies matching queue B and verify only the highest-priority one applies.
4. Propose a combined policy plus payload-based business deadlines.

### Lab 9 — Avoid Arbitrarily Combining Both Federations

1. On lab brokers, configure exchange federation and queue federation over the same message domain (with test data only).
2. Trace paths and the risk of an event being copied and then moved, giving one site two copies.
3. Redesign into two separate streams: event fan-out and job load-sharing.

### Lab 10 — Blue–Green Migration

1. Cluster A is "blue," B is "green," both holding the logical queue.
2. Configure queue federation in the desired direction while accounting for consumer locality.
3. Shift traffic/workers in stages, monitoring lag/backlog and event IDs.
4. Decommission A only after reconciliation; if all backlog must move regardless of consumer demand, evaluate Shovel instead of queue federation.

### Outcome Matrix

| Scenario | Exchange Federation | Queue Federation |
| --- | --- | --- |
| B has a queue/consumer wanting the event type | Copies matching events to B | Moves jobs when B has waiting consumers and A has spare messages |
| B has no binding/routing demand | May not forward events | Unrelated to binding propagation |
| B calls `basic.get` on empty queue | Reads events already routed to queue B | Does not trigger pulling jobs from A |
| A has many local consumers | Does not block copying events matching B's bindings | Favors A's consumers; B may get no work |
| WAN disconnected | Link drops; backlog depends on internal queue and lifecycle | B processes local jobs, pulls no more from A |
| Inter-broker ACK lost | May resend copy | May move job again |
| Multi-hop and loops | `max-hops` limits; multi-path can still duplicate | No equivalent loop control; keep graph restricted |

## 19. Production Deployment Checklist

- [ ] Problem defined: **copy event** (exchange) or **move job** (queue).
- [ ] Not confusing federation with clustering/quorum replication or exactly-once.
- [ ] Upstream URIs, credentials, TLS, vhosts, and account permissions managed per link.
- [ ] Federation plugin enabled on all required downstream nodes; upstream parameters and policies placed on downstream.
- [ ] `--apply-to exchanges` or `--apply-to queues` matches resource type.
- [ ] Narrow policy regexes and clear priorities; no accidental match across all exchanges/queues.
- [ ] Compatible exchange types; internal upstream queue and binding propagation verified.
- [ ] For queue federation, an **active consumer** exists downstream; never rely on `basic.get` to test remote pulls.
- [ ] No global cross-site ordering assumed; event IDs and versions included when needed.
- [ ] `ack-mode=on-confirm` used when minimizing data loss on links, while accounting for duplicates.
- [ ] Producer publisher confirms/returns, outbox/source replay, and consumer inbox/idempotency implemented.
- [ ] Link status, internal backlog, retries/reconnects, DLQ, and oldest unreceived event age monitored.
- [ ] Per-site queue TTL/limits/DLX checked; explicit business deadlines added if needed.
- [ ] Never delete policies/links or alter internal upstream queue types without assessing backlog/cleanup.
- [ ] Link outages, new routing, duplicates, and blue–green rollback tested across **two real brokers** in a lab.
- [ ] Post-WAN-outage reconciliation, auditing, and cross-region data governance plans established.

## Self-Check Questions

1. What problem does exchange federation solve differently from queue federation?
2. Why can't queue federation guarantee both sites process a copy of the same event?
3. On which broker must the upstream parameter and federation policy be placed so B receives messages from A?
4. When does exchange federation create an internal upstream queue, and how do B's bindings affect it?
5. If you add a binding on B and publish immediately on A, is the event guaranteed to arrive at B? Why?
6. Why is the default exchange not a valid target for exchange federation?
7. Under what conditions does queue federation pull messages from A to B? Does `basic.get` trigger it?
8. When A has local consumers, does queue federation split work 50/50 with B?
9. Why can queue federation reorder messages or reset TTL when moving them between queues?
10. How is `ack-mode=on-confirm` safer than `on-publish`, and why can duplicates still happen?
11. Does a federation link disconnecting and reconnecting guarantee all events reached B?
12. What happens if exchange federation and queue federation are enabled together on the same stream?
13. How does exchange federation's `max-hops` differ from queue federation's loop handling?
14. When you must move all backlog from A to B regardless of whether B has consumers, why might Shovel be preferable?
15. How does a quorum queue inside A differ from a federated queue linking A and B?
16. For critical data, what mechanisms protect against event loss/duplicates beyond federation?

## References

- [RabbitMQ — Federation Plugin: Overview, Setup, Security, Monitoring](https://www.rabbitmq.com/docs/federation)
- [RabbitMQ — Federated Exchanges: Routing, Use Cases, Limitations](https://www.rabbitmq.com/docs/federated-exchanges)
- [RabbitMQ — Federated Queues: Workload Locality, basic.get, TTL and Ordering](https://www.rabbitmq.com/docs/federated-queues)
- [RabbitMQ — Federation Reference: ack-mode, upstreams, max-hops, queue-type](https://www.rabbitmq.com/docs/federation-reference)
- [RabbitMQ — Distributed RabbitMQ: Clustering, Federation, Shovel](https://www.rabbitmq.com/docs/distributed)
- [RabbitMQ — Policies and Priority Rules](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [RabbitMQ — Blue Green Deployment and Migration](https://www.rabbitmq.com/docs/blue-green-deployment)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues and Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — TLS Support for Connections](https://www.rabbitmq.com/docs/ssl)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
