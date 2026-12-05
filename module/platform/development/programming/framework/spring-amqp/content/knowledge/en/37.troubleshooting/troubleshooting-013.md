# Quorum Queue Unavailable or Hitting the Delivery Limit

## 1. Identify the Exact Failure Before Intervening

In a system using **Spring AMQP** and **RabbitMQ**, `orders-service` may publish events via `RabbitTemplate` to exchange `orders.events.x`, route them into quorum queue `orders.work.qq`, and process them via `@RabbitListener`. One day, dashboards show two very different symptoms:

- **Symptom A — Queue unavailable:** Publishers miss confirms within their deadline, consumers receive no messages, and broker logs show leader election / quorum errors. The quorum queue lacks a **majority of members** or cannot maintain a leader.
- **Symptom B — Messages vanish after repeated processing failures:** The queue and nodes look healthy, yet an event redelivers repeatedly and lands in the DLQ with reason `delivery_limit`, or is dropped if no matching DLX exists.

Both symptoms can occur together: the broker loses a node, the app reconnects, unacked deliveries get redelivered, and failure counts hit the limit. Therefore you can never look at `messages_ready=0` alone and assume messages succeeded.

**Lesson objectives** in the **Troubleshooting** chapter of `SPRING_AMQP`:

1. Separate quorum/leader loss from routing, connectivity, listener, or consumer backlog issues.
2. Understand quorum queue `delivery-limit`, `x-delivery-count`, and the pivotal change in RabbitMQ **4.3**.
3. Read evidence across the broker, Spring logs, DLQ, and database **without destroying data**.
4. Configure topology, listeners, retries, dead-lettering, and idempotency safely.
5. Follow tiered recovery runbooks and write tests preventing recurrence.

> **Emergency rule:** Never `purge`, delete/recreate queues, run `force_reset`, kick nodes out of the cluster, disable delivery limits, or mass-restart nodes just to turn dashboards green. First determine whether the queue still has quorum, how far the broker confirmed messages, and which side effects already committed.

## 2. Two Foundational Mechanisms: Raft Majority and Poison-Message Protection

A quorum queue is a **durable, replicated** queue powered by the **Raft** consensus algorithm. Each queue has a set of **members** consisting of a leader and followers. State changes coordinate through the leader and must reach a majority to commit. The broker confirms a publish into a quorum queue once the message is safely replicated under quorum rules. Consumer ACKs are separate: they happen after the application processes the delivery.

```mermaid
flowchart LR
    P["RabbitTemplate<br/>publisher"] --> X["orders.events.x<br/>exchange"]
    X --> L["Quorum leader<br/>node A"]
    L --> F1["Follower<br/>node B"]
    L --> F2["Follower<br/>node C"]
    L --> CON["Fulfillment<br/>@RabbitListener"]
    CON --> DB["Database + inbox"]
    DB -->|"commit"| ACK["Consumer ACK"]
    CON -->|"failed delivery<br/>redelivery"| L
    L -->|"delivery limit exceeded"| DLX["Dead-letter exchange"]
    DLX --> DLQ["Parking / DLQ"]
```

### 2.1. When Is a Quorum Queue Available?

Given **N actual members of the queue** (not arbitrary cluster nodes):

\[
\text{majority}(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Queue members | Minimum online members for quorum | Members that can be lost |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

For example, in a three-node cluster A, B, C where `orders.work.qq` has only **one** member on A, healthy nodes B and C **cannot** help the queue survive losing A. A queue with three members across A/B/C tolerates losing one member; losing two members strips quorum and stops the queue from accepting unsafe writes.

**Note:** Temporary leader loss while a majority survives causes a brief pause during leader election. Losing majority differs from a dropped client connection; fixing client networking cannot restore a Raft group lacking quorum.

### 2.2. What Does `delivery-limit` Protect Against?

Quorum queues include **poison-message handling** to prevent the same message from failing and redelivering forever. It does not validate business values, fix malformed JSON, or replace application retry/backoff logic.

- RabbitMQ **4.0 and newer** enforce a default limit of **20** on quorum queues unless configured otherwise.
- RabbitMQ **3.13.x** does not apply a default delivery limit the way 4.x does.
- Configurable via **policy** `delivery-limit` or queue argument `x-delivery-limit`.
- When broker-counted failed deliveries **exceed the limit**, the message is **dead-lettered** if a matching DLX exists; otherwise it can be dropped from the queue with no way to replay from there.
- A value of `-1` disables the limit; **never use it as a knee-jerk fix** because requeue loops can overload the broker.

**Important:** `delivery-limit=5` does not literally mean "the app runs the handler five times and then the broker always moves it to the DLQ." Counting rules changed across RabbitMQ versions, local Spring Retry attempts may not return to the broker, and a delivery might never even reach handler code before a consumer disconnects.

## 3. Quick Diagnostic Flowchart

```mermaid
flowchart TD
    START["Queue error / missing messages reported"] --> Q{"Does quorum queue have<br/>majority and online leader?"}
    Q -->|"No"| MAJ["Halt disruptive changes<br/>Restore members/network/disk"]
    Q -->|"Yes"| PUB{"Publisher confirms<br/>and routing normal?"}
    PUB -->|"No"| ROUTE["Check exchange/binding/vhost<br/>permissions, returns, alarms"]
    PUB -->|"Yes"| CONS{"Active consumers<br/>and deliveries ACKed?"}
    CONS -->|"No"| APP["Check container, prefetch,<br/>exceptions, DB, and ACKs"]
    CONS -->|"Yes"| DLQCHK{"x-death reason<br/>delivery_limit in DLQ?"}
    DLQCHK -->|"Yes"| POISON["Find failure loop and version<br/>Inspect x-delivery-count"]
    DLQCHK -->|"No"| BIZ["Reconcile eventId in outbox/inbox<br/>and business data"]
```

| Signal | Primary hypothesis | Evidence to distinguish |
| --- | --- | --- |
| `quorum_status` shows missing majority | Queue genuinely unavailable | Online members/leader, cluster partitions, logs |
| `cluster_status` healthy yet one queue lacks a leader | Single queue lost its own membership/leader | `rabbitmq-queues quorum_status`, nodes hosting members |
| Queue has quorum, publisher confirms time out | Disk alarm, flow control, overload, network/connection | Node alarms, confirms/NACKs, connection logs, disk |
| Publisher confirm ACK yet consumer sees nothing | Unroutable, wrong vhost, binding/routing key | Mandatory returns, exchange/bindings, queue name |
| Queue `messages_ready` rises, `consumers=0` | Listener stopped or subscribed to wrong queue | `@RabbitListener`, startup logs, auth, container state |
| High `messages_unacknowledged` | Slow/wedged consumer or large prefetch | DB latency, handlers, consumer timeouts |
| Continuous redeliveries, DLQ receives events | Handler errors / bad ACKs or delivery limit | `x-delivery-count`, `x-death`, app exceptions |
| Both queue and DLQ empty while DB lacks results | Cannot deduce cause from queue depth alone | Outbox, publisher confirms/returns, message IDs, audits |

Never diagnose a message solely from `redelivered=true`: that flag shows the broker attempted redelivery before, **not** that an earlier handler committed or even read the payload.

## 4. Gather Evidence Before Changing the System

The commands below are **read-only status queries**; run them on an authorized admin node in the **right cluster and virtual host**. They must not be used to alter broker state:

```bash
# Node details, alarms, version, and general status.
rabbitmqctl status
rabbitmq-diagnostics cluster_status

# Queues and policies in vhost /.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers arguments
rabbitmqctl list_policies -p /

# Specific quorum queue: leader, followers, and member health.
rabbitmq-queues quorum_status -p / orders.work.qq

# Check whether stopping this node would break quorum for any queue?
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

On some RabbitMQ releases, CLI flags/fields differ; consult `--help` for your version if a command fails. When unsure of the vhost, check `spring.rabbitmq.virtual-host` instead of assuming `/` holds every queue.

**Important limitation:** `check_if_node_is_quorum_critical` answers **whether stopping this node would lose quorum**. It **does not replace** inspecting individual `quorum_status` to confirm a queue currently has a leader and majority. A cluster with multiple running nodes still does not guarantee every quorum queue has full replicas.

### 4.1. Minimal Incident Record

| Data point | Example / explanation |
| --- | --- |
| UTC timestamp | Exact time window when failures occurred |
| Cluster/vhost/queue | `cluster-a`, `/`, `orders.work.qq` |
| RabbitMQ version | Critical because delivery-count changed in **4.3** |
| Members/leader | Queue member list and online/offline status |
| Node alarms/partitions | Disk/memory/network partitions, leader elections |
| Queue type/policies | `x-queue-type=quorum`, `delivery-limit`, DLX |
| Spring AMQP version | Do listener errors settle with `basic.reject` or `basic.nack`? |
| `eventId`/`messageId` | Lookup key for one logical event |
| Publisher outcome | Confirm ACK/NACK/timeout and returned/unroutable |
| Consumer outcome | ACK, reject, requeue, exception, crash, DB commit |
| DLQ death reason | `delivery_limit` vs `rejected`/`expired` |

Never log passwords, credentials, payloads with PII, or raw uninspected headers. Use standardized business IDs to correlate producer, broker, consumer, and DB.

## 5. Branch A: Quorum Queue Unavailable

### 5.1. Determine the Scope of Quorum Loss

Suppose a quorum queue has members A, B, C. Node A is offline, B is online, and C is network-partitioned:

```text
Members configured: A, B, C
Online and mutually reachable for queue: B only
Quorum required: 2

Result: No majority to safely commit state transitions.
```

In this state:

- Publishers may time out, receive NACKs, or encounter connection/queue-unavailable errors; **do not assume one fixed outcome** while Raft is electing a leader.
- `RabbitTemplate.send()` returning **does not mean** the broker confirmed the message.
- Consumers cannot expect normal deliveries while the queue lacks a stable leader.
- Data already durably confirmed to the publisher before the outage stays safe provided a majority of replicas/data can be recovered; **unconfirmed** messages remain uncertain.

When quorum is lost, **do not** restart the last healthy node, force a lone follower into leadership via unsupported hacks, or recreate a queue of the same name "to get a fresh queue."

### 5.2. Tiered Safe Recovery Workflow

**P0 — Freeze changes:**

1. Halt rolling upgrades, autoscaling, and unnecessary restarts on surviving members.
2. Enable maintenance/incident gates on critical paths; if using a transactional outbox, hold events for relay instead of blind publish retries.
3. Capture logs, `cluster_status`, `quorum_status`, node alerts, disk headroom, and recent deployment history.
4. Ensure no automation wipes volumes on pod recreation; Raft state lives on persistent storage, not just RAM.

**P1 — Heal the root cause of unavailable members:**

- **Node down / crashed process:** check RabbitMQ/Erlang runtime, startup logs, systemd/Kubernetes events, and disk space.
- **Network partition:** check DNS, inter-node ports/TLS, firewalls, latency/packet loss; never edit membership before understanding the partition.
- **Disk/memory alarms:** resolve resource pressure and restore headroom; flow control stalls publishers even while quorum survives.
- **Botched node upgrade:** verify upgrade path, Erlang/OTP, feature flags, and plugin compatibility; never blindly downgrade brokers.
- **Replica stranded on a decommissioned node:** adjust membership only via **official RabbitMQ procedures** executed by authorized operators.

**P2 — Wait for majority re-establishment and verify:**

1. Restore enough members (or follow an operator/DR-approved recovery path).
2. Confirm the queue has a valid leader, followers caught up, and no lingering partitions/alarms.
3. Have a canary producer publish a distinct event ID, **wait for publisher confirm**, and verify queue/consumer flow.
4. Reconcile pre-incident confirmed event IDs and timed-out publishes (*unknown* state).
5. Ramp traffic gradually, watching confirm p95/p99, backlogs, consumer ACKs, DLQs, and DB business state.

**P3 — If majority cannot be restored:** escalate to cluster admins/DR while preserving storage and evidence. Deleting members, force-booting, or restoring backups risks losing messages and demands formal procedures. No single "magic queue-rescue command" is recommended in this general guide.

### 5.3. A Healthy Cluster Does Not Guarantee Every Queue Is Healthy

A common mistake is seeing three running nodes in `cluster_status` and assuming `orders.work.qq` has three members. Quorum queue membership is managed **per queue**. Adding a new node to a cluster **does not automatically** add replicas to older queues. Check:

```bash
rabbitmq-queues quorum_status -p / orders.work.qq
```

If a queue has only one member and lacks fault tolerance, plan a membership change **after the queue stabilizes** with majority and proper placement—never run `add_member`/`delete_member` reflexively mid-quorum-outage.

### 5.4. Distinguish Similar-Looking Errors

| Error | Why is it NOT quorum loss? | Diagnosis |
| --- | --- | --- |
| `404 NOT_FOUND` on subscribe | Queue missing in vhost / deleted, not Raft minority | Queue name/vhost, `RabbitAdmin` declaration, permissions |
| `406 PRECONDITION_FAILED - inequivalent arg x-queue-type` | App redeclares an existing queue with a different type | `QueueBuilder.quorum()` vs existing queue, policy/arguments |
| `403 ACCESS_REFUSED` | Missing `configure`, `read`, or `write` permission | User/vhost/ACLs; never change queue type for this |
| Unroutable publish | Exchange exists yet binding/routing key misses the queue | `mandatory=true`, returned messages, bindings |
| Queue has quorum yet high lag | Slow consumers, prefetch/DB bottleneck, disk/network pressure | `ready`/`unacked`, processing latency |
| Consumer won't start | Wrong listener factory, missing queue, converter, or connection | Spring logs, container registry, exceptions |
| Node under alarm | Disk/memory limits block publishers even with majority | Alarms, free disk, queue backlogs |

Specifically, **queue type is immutable**: you cannot convert classic to quorum by editing `QueueBuilder.quorum()` and letting `RabbitAdmin` redeclare the same name. Create a new queue and run a reconciled migration without deleting old data.

## 6. Branch B: Messages Hitting `delivery-limit`

### 6.1. A Real-World Scenario

An `OrderCreated` handler throws because a new schema lacks a required field. The Spring listener container repeatedly returns the message to the queue. On a bounded quorum queue, the broker removes the message from the work queue after counted failures:

```mermaid
flowchart LR
    Q["orders.work.qq"] --> C["Consumer attempt"]
    C -->|"success + ACK"| DONE["DB committed"]
    C -->|"failed + requeue"| Q
    Q -->|"delivery limit exceeded"| DLX["orders.dead.x"]
    DLX --> DLQ["orders.dead.q"]
    Q -.->|"no DLX"| LOST["May be dropped"]
```

Unlike quorum loss, here **the queue has a leader and accepts new publishes**. The abnormality lies in consumption, retries, acknowledgements, or repeated app crashes.

A message can leave a work queue because:

1. The handler succeeded, ACKed, and committed to the DB.
2. The message expired via TTL or hit a queue length limit.
3. The consumer rejected with `requeue=false`, sending it to DLQ with reason `rejected`.
4. The quorum queue exceeded `delivery-limit`, sending it to DLQ with reason `delivery_limit` or dropping it.
5. An admin purged/deleted the queue—verify audit logs rather than assuming automatic broker action.

### 6.2. Critical Difference Before and After RabbitMQ 4.3

RabbitMQ **4.3** sharply separates how many times a message **was handed to consumers** from **failed deliveries**:

| AMQP 0-9-1 action | RabbitMQ 4.2 and earlier | RabbitMQ 4.3 and newer |
| --- | --- | --- |
| Consumer `basic.nack(tag, false, true)` | Could increment delivery count under legacy counting | Does **NOT** increment `x-delivery-count` as a failed delivery |
| Consumer `basic.reject(tag, true)` | Counted as failure/redelivery | **Increments** `x-delivery-count` |
| Consumer `basic.reject(tag, false)` | Terminal reject; dead-letters if DLX exists | Terminal reject; dead-letters if DLX exists |
| Consumer crash / connection loss with unacked | Could increment count | **Increments** failed-delivery count |
| Network partition suspecting consumer node down | Counting varied by release | `acquired-count` increments; failed count does not per 4.3 table |
| Consumer timeout without ACK | Counting varied by release | `acquired-count` increments; failed count does not per 4.3 table |

In RabbitMQ **4.3+**, `x-acquired-count` tracks total deliveries assigned to consumers, whereas `x-delivery-count` tracks **failed delivery attempts**. A message acquired by an app that crashes before processing still counts as a failed delivery. Neither equals the exact number of business DB executions.

**Practical consequence:** An app relying on `basic.nack(requeue=true)` expecting the broker to hit the limit and dead-letter can **requeue infinitely** after upgrading to 4.3. To mark an attempt as genuinely **failed** under delivery-limit counting, test settling with `basic.reject(requeue=true)` or appropriate AMQP 1.0 outcomes. Better yet, handle transient failures with **bounded backoff retries** followed by controlled DLQ routing.

Do not ignore **Spring AMQP versions** either: listener containers choose different nack/reject frames depending on ACK mode, batching, and whether the handler injects `Channel`. For example, Spring AMQP 4.0.6 adjusted single-delivery reject vs cumulative nack in certain paths; still, **broker 4.3 counting must be verified against 4.3 semantics**. Never infer counting behavior from one Java property alone.

### 6.3. `x-delivery-count`, `x-acquired-count`, and `x-death`

| Header/field | Where it appears | What it is used for |
| --- | --- | --- |
| `x-delivery-count` | Redelivered messages from a **quorum queue** | Failed delivery count per broker/version rules |
| `x-acquired-count` | RabbitMQ **4.3+** | Times the broker assigned a delivery, even if not counted failed |
| `redelivered` | `MessageProperties` on delivery | Boolean indicating prior delivery |
| `x-death` | **Dead-lettered** messages on the target queue | Death history by queue/reason/count |
| `x-first-death-reason` | Dead-lettered messages | First reason, e.g., `delivery_limit` |
| `x-last-death-reason` | Messages dead-lettered multiple times | Most recent reason |
| `messageId`/`eventId` | Set by producer in properties/body | Forensic lookup and business idempotency key |

`x-death.reason` can be `rejected`, `expired`, `maxlen`, or **`delivery_limit`**. Do not confuse `rejected` (app rejected immediately) with `delivery_limit` (exhausted failed redeliveries). A message traversing multiple DLXs carries multiple `x-death` entries; `x-first-death-reason` is not necessarily the latest reason.

**Security and reliability note:** broker `x-*` headers are broker-managed. Never forge client-side `x-death` headers to drive retries; modern RabbitMQ releases do not trust client-published death history. Use explicit business `retryCount`/schema fields when an application republishes messages itself.

## 7. Check Policies and DLX Before Touching Delivery Limit

### 7.1. Policies vs Queue Arguments

A quorum queue can be declared with:

```java
QueueBuilder.durable("orders.work.qq")
        .quorum()
        .deliveryLimit(5)
        .build();
```

This sets `x-delivery-limit` at declaration time. For operational flexibility, using a **RabbitMQ policy** for `delivery-limit` is often better; when both a policy and a queue argument exist, always **verify the effective configuration** rather than assuming your latest edit overrides everything.

**Lab-only Bash example:**

```bash
# Applies only to this quorum queue in vhost /.
# Ensure the DLX and dead queue are already declared and bound properly.
rabbitmqctl set_policy -p / lab-qq-poison \
  '^lab[.]orders[.]qq$' \
  '{"delivery-limit":5,"dead-letter-exchange":"lab.orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --priority 50 --apply-to "quorum_queues"

# Inspect policies; compare effective policy/arguments in Management UI.
rabbitmqctl list_policies -p /

# Remove only the lab policy if needed:
rabbitmqctl clear_policy -p / lab-qq-poison
```

Quoting is **Bash** syntax; Windows PowerShell/cmd require different JSON escaping. Never apply broad regexes in production, as changing delivery limits across many queues at once can **drop or dead-letter large backlogs simultaneously**. When running `set_policy`, check **priority**, competing policies, and whether the queue already hardcodes `x-delivery-limit`.

Policy updates affect existing quorum queues without redeclaration. However, raising the limit **never resurrects** messages already dead-lettered or dropped earlier. Never jump from 20 to 1,000,000 just to clear alerts: you turn a poison message into a CPU-, disk-, and network-burning loop.

### 7.2. The DLX Must Route to a Real Queue

Having `dead-letter-exchange` configured **without** the matching target exchange/queue/binding will not preserve messages in a parking queue. When a quorum queue hits the limit, messages leave the work queue with no copy landing in the expected DLQ.

For critical events:

- Provision DLX and DLQ **before** enabling the policy.
- Verify exchange type, routing keys, vhost, and publisher/queue permissions.
- Make the DLQ durable with sufficient capacity; publish persistent messages when the DLX path requires durability.
- Monitor DLQs with a dedicated **triage/replay workflow**; a DLQ is not an unmonitored trash bin.
- Verify broker **at-most-once vs at-least-once dead-letter strategy** if transfer safety between the work queue and DLQ is mandatory.

### 7.3. At-Most-Once vs At-Least-Once Dead-Lettering

Quorum queues default to **`at-most-once` dead-lettering**. If the target DLQ is unavailable or the DLX/binding is wrong, messages risk being lost during transfer. RabbitMQ offers a safer **`at-least-once`** mode for dead-lettering from quorum queues, requiring:

1. `dead-letter-strategy=at-least-once`.
2. `overflow=reject-publish` (not the default `drop-head`).
3. Valid `dead-letter-exchange` and target topology.
4. Matching compatibility/feature flags for your RabbitMQ release.

Under `at-least-once`, the source quorum queue **retains dead-lettered messages until the target confirms**; if the target stays down, retained messages continue consuming source disk/resources and can fill the queue. Error retries during transfer can also create **duplicates** at the target. Never enable this in production without verifying capacity, `max-length` policies, target availability, and an idempotent DLQ processor.

**Warning:** Switching from `at-least-once` back to `at-most-once`, or changing `overflow` in a way that breaks prerequisites, can discard messages currently awaiting dead-letter confirmation. This is **not** a harmless toggle.

## 8. Spring AMQP Example: Quorum + Dead-Letter Topology

This example targets Java 17+, Spring Boot/Spring AMQP with `QueueBuilder.quorum()`, using standard Spring AMQP 3.x or 4.x imports. `lab.*` names indicate **test/sandbox use only**.

### 8.1. Explicit Exchange, Queue, and DLQ Declarations

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LabQuorumTopology {

    @Bean
    public Declarables labTopology() {
        DirectExchange events =
                new DirectExchange("lab.orders.x", true, false);
        DirectExchange dead =
                new DirectExchange("lab.orders.dlx", true, false);

        Queue work = QueueBuilder.durable("lab.orders.qq")
                .quorum()
                // Deliberately do NOT set x-delivery-limit:
                // managed via RabbitMQ policy in the lab.
                .build();

        Queue parking = QueueBuilder.durable("lab.orders.dead.q")
                .build();

        return new Declarables(
                events,
                dead,
                work,
                parking,
                BindingBuilder.bind(work)
                        .to(events).with("orders.created"),
                BindingBuilder.bind(parking)
                        .to(dead).with("orders.failed")
        );
    }
}
```

Here **DLX/delivery limit live in policy** (Section 7) rather than hardcoded `x-dead-letter-exchange` on the queue bean. Running the app on a clean broker before applying the policy risks **dropping** rejected messages. Lab setup order: create exchanges/queues/bindings, apply the DLX policy, verify the effective policy, and **only then publish test messages**.

With `RabbitAdmin`, topology declares when the AMQP connection opens. If the queue **already exists as classic**, redeclaring the same name with `.quorum()` triggers `406 PRECONDITION_FAILED`. Never fix this by deleting a production queue; perform a dedicated queue migration.

### 8.2. Spring Boot Configuration for Publisher and Listener

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBIT_USER:guest}
    password: ${RABBIT_PASSWORD:guest}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        acknowledge-mode: manual
```

Setting `prefetch: 1` and one consumer helps the **lab** observe messages one by one without mass unacked requeues on crashes. Do not treat this as optimal throughput tuning for all workloads. In production, size consumers and prefetch for throughput, concurrency, and crash burst tolerance.

**Note:** `acknowledge-mode: manual` means **the application must ACK/reject every delivery**. If a handler logs and returns without ACKing, the message stays unacked until channel closure or timeout—it does not succeed automatically.

## 9. Listener: ACKs, Rejects, and Version-Dependent Delivery Limits

### 9.1. Lab-Only Manual Acknowledgement Example

This uses RabbitMQ Java Client's `Channel` to show exact settlement; `OrderLabHandler` is an illustrative domain contract:

```java
import java.io.IOException;
import com.rabbitmq.client.Channel;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuorumLabListener {
    private static final Logger log =
            LoggerFactory.getLogger(QuorumLabListener.class);

    private final OrderLabHandler handler;

    public QuorumLabListener(OrderLabHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(queues = "lab.orders.qq")
    public void receive(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        Object failures = message.getMessageProperties()
                .getHeaders().get("x-delivery-count");
        Object acquired = message.getMessageProperties()
                .getHeaders().get("x-acquired-count");

        log.info("Lab delivery: messageId={}, failed={}, acquired={}",
                message.getMessageProperties().getMessageId(),
                failures, acquired);

        try {
            // Demo: applyOnce must commit DB + inbox in one transaction.
            handler.applyOnce(message.getBody());
            channel.basicAck(tag, false);
        } catch (InvalidOrderMessageException invalid) {
            // Permanent error: dead-letter IMMEDIATELY (reason rejected).
            channel.basicReject(tag, false);
        } catch (TemporaryOrderFailure temporary) {
            // ONLY for lab demonstration of delivery-limit.
            // RabbitMQ 4.3+: basic.reject(requeue=true) counts as failed delivery.
            channel.basicReject(tag, true);
        } catch (RuntimeException unexpected) {
            log.error("Unexpected lab processing failure", unexpected);
            channel.basicReject(tag, false);
        }
    }
}

interface OrderLabHandler {
    void applyOnce(byte[] payload);
}

class InvalidOrderMessageException extends RuntimeException {}
class TemporaryOrderFailure extends RuntimeException {}
```

**Operational constraints:**

- Manual code must settle **exactly once** per **delivery tag on the channel**. Never let the listener container ACK afterward; use an `AcknowledgeMode.MANUAL` factory.
- `channel.basicReject(tag, true)` here **requeues immediately**, risking tight loops burning CPU, network, and DB. **Never deploy this verbatim in production** for prolonged downstream outages; use broker delayed retries (where supported) or bounded TTL/DLX backoff queues.
- `channel.basicReject(tag, false)` dead-letters immediately when a DLX exists—it **does not wait** for `delivery-limit`. Therefore a DLQ message with reason `rejected` is not evidence the limit was hit.
- When `basicAck`/`basicReject` throws `IOException`, settlement outcome is uncertain. Let container recovery restore the connection and rely on event IDs/idempotency; **never blindly ACK a second time**.
- `OrderLabHandler` must implement schema validation, DB transactions, and inbox checks. For payments, also enforce idempotency keys with external gateways and dedicated reconciliation.

### 9.2. Why Can Spring `AUTO` ACK Create a Different Loop?

With `@RabbitListener` and `AcknowledgeMode.AUTO`, the Spring container ACKs on method completion; on exceptions, default `defaultRequeueRejected` can requeue messages. Developers **do not see** explicit `basicNack`/`basicReject` calls without enabling logs or checking listener container internals for their Spring AMQP version.

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
```

This configuration is for a **different handler variant**: failing deliveries reject **without requeue**, routing poison messages straight to the DLQ instead of looping. It is **not** how to generate five failed deliveries to test `delivery-limit=5`. Never mix `AUTO` config with the manual ACK code in Section 9.1.

Spring AMQP also provides `AmqpRejectAndDontRequeueException` to force no-requeue and `ImmediateRequeueAmqpException` to force requeue. When using Spring Retry advice chains or `RepublishMessageRecoverer`, retries run **inside the JVM** and republish to an error exchange; the broker sees a single delivery rather than each attempt returning to the work queue. Inspect your actual setup before relying on `x-delivery-count` as a business retry counter.

## 10. Idempotency: Prevent Business Errors During Quorum Recovery or Retries

Even when publishers receive confirm ACKs, consumers can commit to the DB and crash before ACKing:

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Quorum queue
    participant C as Consumer
    participant D as Database
    P->>Q: Publish E42
    Q-->>P: Publisher confirm ACK
    Q->>C: Delivery E42
    C->>D: BEGIN + inbox(E42) + side effect
    D-->>C: COMMIT
    Note over C,Q: Consumer crashes before ACK
    Q->>C: Redeliver E42 (count may increment)
    C->>D: inbox E42 already exists -> no-op
    C-->>Q: Consumer ACK
```

In the database:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Pseudocode **inside the same database transaction**:

```text
BEGIN
  INSERT INTO processed_events(event_id)
      VALUES (:eventId) ON CONFLICT DO NOTHING
  IF inserted:
      validate business version
      apply business side effect
COMMIT
ACK delivery
```

If producers omit `messageId`, enforce a durable `eventId` in the JSON body. Never use `deliveryTag`, `x-delivery-count`, or `redelivered` as deduplication keys: they change across redeliveries and do not represent a single logical event.

**Never treat exceeding the delivery limit as proof business processing completely failed.** The DB may have committed on an earlier attempt whose ACK was lost. Before replaying from the DLQ, verify inbox/DB state and external system states such as payment providers.

## 11. First-15-Minute Runbook: Triage and Prevent Data Loss

| Window | If queue lacks quorum | If queue is healthy yet messages hit DLQ / limit |
| --- | --- | --- |
| 0–2 min | Halt upgrades/restarts; do not touch membership | Throttle/stop failing consumers to halt requeue storms |
| 2–5 min | Collect cluster/quorum status, alarms, partitions, node logs | Collect policy/arguments, 4.2 vs 4.3 version, consumer exceptions |
| 5–8 min | Identify lost member cause: process/network/disk | Inspect `x-death.reason`, `x-delivery-count`, DLX bindings |
| 8–12 min | Restore **majority** via operator procedure | Separate schema vs transient errors; inspect ACK/nack/reject mode |
| 12–15 min | Canary confirms/consume and reconcile outbox | Fix root cause, test delayed retry/DLQ, prepare bounded replay |

Minute markers structure an **incident response triage**, not a promise every queue heals in 15 minutes. Without safe evidence, pause and escalate rather than running destructive commands.

### Criteria to Reopen Traffic

- Quorum queue has an active leader/majority, healthy followers, and zero fresh partitions.
- Disk/memory alarms and network stabilized; publish confirm p95/p99 returned to acceptable bounds.
- Consumer defect fixed or verified backoff/parking in place.
- Target DLX/DLQ routes properly with sufficient capacity; no messages left in unknown limbo.
- Canary with a fresh event ID succeeds end-to-end: publish -> queue -> DB -> ACK.
- Event IDs before/after incident reconciled across outbox, inbox, and DLQ; duplicates caused zero repeated side effects.

## 12. Controlled Lab Exercises

### Lab A — Verify Quorum and Member Placement

1. Create a three-node test cluster and declare `lab.orders.qq` with three real members.
2. Run `rabbitmq-queues quorum_status` to record leader, followers, and online members.
3. Publish N messages with unique `messageId`s, **wait for publisher confirms**, and record confirmed IDs.
4. Stop **one node** in the lab: observe leader election and confirm latency; with two members left, the queue must remain operational once settled.
5. In a dedicated authorized lab test, drop majority: observe queue unavailability, client timeouts, and recovery once majority returns.
6. Restore the cluster and reconcile IDs; never assume timed-out publishes "definitely never published."

**Never practice quorum loss on production RabbitMQ.** Never run on a single-node laptop and claim you tested three-node HA.

### Lab B — Hitting `delivery-limit` with a Poison Message

1. Using a RabbitMQ **4.3+** lab, apply `delivery-limit=5` policy and a valid DLX per Section 7.
2. Set `prefetch=1`; run the Section 9.1 `MANUAL` listener throwing `TemporaryOrderFailure` for event ID `lab-poison-1`.
3. Publish **one** persistent `lab-poison-1` message and wait for publisher confirm.
4. Track delivery attempts and `x-delivery-count` / `x-acquired-count` headers.
5. Because code sends `basic.reject(requeue=true)` (counted as failed delivery in 4.3), the broker dead-letters past the threshold; verify the target DLQ and reason **`delivery_limit`**.
6. Verify another valid message still ACKs normally. Never treat one poison message as a reason to delete an entire queue.

### Lab C — Observe `nack` vs `reject` Difference in 4.3

1. Create an isolated lab queue with a bounded limit policy and DLQ.
2. In **lab code only**, swap `channel.basicReject(tag, true)` for `channel.basicNack(tag, false, true)`.
3. On RabbitMQ 4.3+, observe: `x-acquired-count` rises while `x-delivery-count` does not increment per `basic.nack`; the poison event may never trigger the limit as expected.
4. Stop the consumer promptly after observing enough iterations to avoid an unbounded broker loop.
5. Document behavioral differences when upgrading from/across RabbitMQ 4.2 to 4.3 instead of blindly swapping APIs.

### Lab D — Broken DLX

1. In an isolated lab, configure a policy with a misspelled DLX name or mismatched binding.
2. Drive a message to terminal reject or delivery limit.
3. Inspect `orders.work.qq` and the DLQ, comparing **missing DLQ messages** against published event IDs.
4. Fix topology and retest with a **new** event ID; do not expect previously dropped messages to reappear.
5. Write a pre-deploy check catching **missing DLXs** before production rollouts.

### Lab E — Consumer Crash and Prefetch

1. Test `prefetch=1`, then increase to `prefetch=20` in the lab.
2. Crash the consumer while holding multiple unacked deliveries and observe redelivery.
3. Compare `x-delivery-count` increases, the risk of multiple grouped deliveries approaching the limit, and DB state.
4. Configure graceful shutdown, balance prefetch/consumer concurrency, add inbox idempotency, and retest.

## 13. Post-Fix Regression Tests

| Test ID | Input / condition | Expected result |
| --- | --- | --- |
| Q-01 | Three-member cluster, stop one member | Queue recovers and resumes confirms after leader election |
| Q-02 | Lose majority in lab | No fake successful publishes; client classifies timeout/unknown |
| Q-03 | Three-node cluster yet queue has one member | Check catches missing HA instead of claiming "1-node fault tolerance" |
| Q-04 | Publish to unbound exchange | Mandatory return / unroutable recorded |
| Q-05 | Valid quorum queue, Spring consumer on wrong vhost | Diagnoses missing queue/auth rather than blaming Raft |
| D-01 | Handler always rejects/requeues on RabbitMQ 4.3 | Verifies `x-delivery-count` increments on **`basic.reject`** |
| D-02 | Handler requeues with `basic.nack` on RabbitMQ 4.3 | `x-delivery-count` does not increment on plain nack |
| D-03 | Exceed delivery limit + valid DLX | Message enters DLQ with reason `delivery_limit` |
| D-04 | Handler terminal reject | DLQ reason `rejected`, without waiting for delivery limit |
| D-05 | Missing target DLX/binding | Test surfaces drop risk rather than marking success |
| D-06 | Broker 4.2 <-> 4.3 upgrade rehearsal | Compares nack/reject behavior against actual Spring version |
| D-07 | Crash after DB commit before ACK | Redelivers without duplicate side effects |
| D-08 | Large prefetch + consumer crash | Measures redeliveries/limits with zero unexpected data loss |
| D-09 | Apply new policy to existing queue | Effective policy verified; test regex avoids broad unintended match |
| D-10 | DLQ consumer replays old messages | Inbox/DB blocks double charges; schema issues fixed prior to replay |
| D-11 | At-least-once DLX target unavailable | Source retains pending dead-letters; disk headroom and recovery tested |

A unit test checking only `RabbitTemplate.convertAndSend(...)` cannot prove quorum, DLX, or delivery counts. Use a **real RabbitMQ test cluster** for majority/leader tests, and single-node Testcontainers only for targeted tests like conversion and poison handling (never as an HA benchmark).

## 14. Operational Metrics and Alerts

| Layer | Metric/observation to collect | Signal requiring action |
| --- | --- | --- |
| Cluster | Online members/nodes, partitions, alarms | Lost members or approaching majority loss |
| Quorum queue | Leader, online members, replica catch-up | Queue lacks leader/quorum |
| Publish | Confirm ACK/NACK, timeouts, mandatory returns | Outbox growing, unknown/unroutable publishes |
| Consumer | Active count, prefetch, `ready`, `unacked` | Consumers stalled or holding deliveries too long |
| Redelivery | Redelivery rate, `x-delivery-count` distribution | Crash loop / poison message; counts climbing fast |
| DLQ | Dead-letter count, `x-death.reason`, DLQ depth | Abnormal spike in `delivery_limit` or `rejected` |
| Resources | Free disk/alarms, memory, CPU, network, WAL | Quorum slowing down or throttled |
| Business | Inbox duplicates prevented, missing event IDs, order state | Risk of lost or duplicated side effects |

Never place `eventId`, `traceId`, or `messageId` into **low-cardinality metric labels**; they explode series cardinality. Keep them in controlled structured logs/traces while keeping metric labels bounded to queue, vhost, service, outcome, and error class.

### Critical Alerts

- **Quorum-critical node:** stopping one more node would break majority on any critical quorum queue—block rolling maintenance.
- **Leader unavailable / low member count:** investigate immediately even if other publishers still work on other queues.
- **Publisher confirm timeouts or outbox backlog:** never ignore uncertain publish outcomes.
- **Spike in `delivery_limit` dead-letters:** investigate schema bugs or crash loops rather than blindly raising the limit.
- **DLQ backlog or unroutable target:** prevent silent message loss and ensure an owner handles replay.
- **Repeated consumer restarts + high prefetch:** risk of multiple deliveries accruing failures toward the limit together.
- **Rising at-least-once DLX pending:** target is not confirming; source queue may fill and reject new publishes.

## 15. Common Misconceptions

1. **"With three cluster nodes, every quorum queue survives losing one node."** Check **per-queue members**, not just cluster node count.
2. **"An empty queue means everything processed."** Messages may have dropped, dead-lettered, purged, or never routed there.
3. **"Publisher `send()` returned, so the message is safely confirmed."** Wait for publisher confirms/returns and verify destination queues.
4. **"Quorum lost—just delete the queue so `RabbitAdmin` recreates it."** Risks data loss; restore members, networking, or backups via procedure.
5. **"Setting `x-delivery-limit=-1` fixed the poison message."** It only disables the guardrail and invites retry storms.
6. **"Limit 20 means the business method ran exactly 20 times."** The broker counts settlements/disconnects per release rules, not business function calls.
7. **"`basic.nack(requeue=true)` always increments `x-delivery-count`."** False in RabbitMQ 4.3+.
8. **"`basic.reject(requeue=false)` waits for the delivery limit."** It is a terminal reject and dead-letters immediately.
9. **"`x-acquired-count` counts DB transactions executed."** False: it only counts how many times the broker dispatched the delivery.
10. **"Three Spring Retry attempts increment broker delivery count by three."** In-JVM retries occur within one broker delivery.
11. **"Configuring `dead-letter-exchange` guarantees a DLQ."** You also need the exchange, queue, binding, capacity, and matching vhost.
12. **"At-least-once DLX never produces duplicates."** Transfer retries can republish; the target consumer still needs idempotency.
13. **"Raising the delivery limit resurrects dropped messages."** False; replay requires a source of truth or archive.
14. **"`AmqpRejectAndDontRequeueException` increments `x-delivery-count` to the limit."** It rejects without requeue and routes to DLQ immediately.
15. **"Spring's AUTO ACK equals RabbitMQ `autoAck=true`."** `AcknowledgeMode.AUTO` is container ACK after handler success; `NONE` skips client ACKs.
16. **"Increasing prefetch always boosts throughput with no added risk."** High prefetch exposes more unacked deliveries when consumers crash.

## 16. Self-Check Questions

1. Distinguish a quorum queue **lacking majority** from a queue with majority yet **no consumers**.
2. Why does `cluster_status` showing three running nodes not prove every quorum queue has three healthy members?
3. For a three-member quorum queue, what state results from losing one node vs losing two nodes?
4. Why must an application never mark an outbox row as published before receiving a publisher confirm?
5. How did RabbitMQ 4.0 change default delivery limits compared to RabbitMQ 3.13?
6. Why can a consumer using `basic.nack(tag,false,true)` on RabbitMQ 4.3+ never hit the delivery limit?
7. When do you use `basic.reject(tag,true)` vs `basic.reject(tag,false)`? What are the risks of hot requeues?
8. How do `x-delivery-count`, `x-acquired-count`, and `x-death` differ in placement and meaning?
9. If a DLQ message shows `x-first-death-reason=delivery_limit`, what happened on the source quorum queue?
10. With Spring AMQP `defaultRequeueRejected=false`, do listener errors normally reach the DLQ due to `delivery_limit` or `rejected`?
11. Why can't `rabbitmq-diagnostics check_if_node_is_quorum_critical` serve as a complete health check for all queues?
12. Why does raising the policy delivery limit not restore already-dropped events?
13. State the prerequisites for `at-least-once` dead-lettering and why it can fill the source queue if the target goes down.
14. Why do consumers need inbox/idempotency when the DB commits before an ACK is lost?
15. Write a runbook for an incident combining Node C loss and 50 messages hitting the DLQ with reason `delivery_limit`.
16. Design a safe test proving RabbitMQ 4.3 counts `basic.reject` differently from `basic.nack` without impacting production.

**Remember:** When a quorum queue "stops working," inspect **that specific queue's leader and majority first**, before connections, routing, consumers, ACKs, or resource pressure. When messages redeliver repeatedly, inspect **RabbitMQ version, `x-delivery-count`, `x-acquired-count`, `x-death`, and actual settlement frames**: starting in RabbitMQ 4.3, `basic.nack(requeue=true)` no longer increments failed delivery counts. Configure **verifiable DLXs, backoff retries, publisher confirms, and consumer idempotency**; recover lost quorum through safe operational procedures rather than deleting queues or disabling guardrails.

### Official References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft majority, availability, poison-message handling, delivery limits, at-least-once dead-lettering, and 4.3 changes.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): partition diagnosis, leader elections, `quorum_status`, and `check_if_node_is_quorum_critical`.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): `x-death`, `delivery_limit`, dead-letter reasons, and routing.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): policy priority, application, and interaction with queue arguments.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, `basicNack`, `basicReject`, confirms, and uncertain publish outcomes.
- [RabbitMQ — Quorum Queue 4.2 Documentation](https://www.rabbitmq.com/docs/4.2/quorum-queues): pre-4.3 behavior comparison.
- [RabbitMQ — RabbitMQ 4.3 Release](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): `delivery-count` vs `acquired-count` and unlimited returns.
- [Spring AMQP — Resilience and Broker Delivery Limits](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener exceptions, default requeue, recoverers, and broker delivery limits.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, ACK modes, `defaultRequeueRejected`, and shutdown.
- [Spring AMQP — QueueBuilder API](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/core/QueueBuilder.html): `.quorum()`, `.deliveryLimit()`, and queue arguments.
