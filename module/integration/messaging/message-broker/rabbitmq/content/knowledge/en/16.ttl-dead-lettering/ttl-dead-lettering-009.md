# Unroutable Messages at the DLX and Risk of Loss

Suppose an order is delivered to a consumer, but processing fails. The application calls `basic.nack(deliveryTag, false, false)` expecting RabbitMQ to move the message into a **dead-letter queue (DLQ)** for investigation. The main queue drops from 10 to 9 messages; the DLQ remains at 0. The consumer NACKed successfully, the publisher previously received a confirm ACK, and the broker reported no obvious error to the producer. **Where did the message go?**

The answer may lie at the **dead-letter exchange (DLX)**: the DLX does not exist, the routing key does not match any binding, there is no target queue, or the target queue cannot accept the message. A message leaving the source queue **does not prove it has been stored in the DLQ**. In particular, RabbitMQ's default dead-letter path can cause a message to be **completely lost** when forwarding fails, whereas a **quorum queue configured with at-least-once dead-lettering** has a mechanism to retain the message at the source until the target confirms.

This lesson belongs to the **TTL and Dead Lettering** chapter in the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. Beyond building asynchronous messaging systems with exchanges, queues, bindings, and Java/Spring AMQP, we connect this topic to publisher confirms, consumer acknowledgements, retries, quorum queues, flow control, security, and cluster operations. The focus is on **detecting, preventing, and recovering unroutable messages at the DLX**, rather than merely showing how to declare a DLQ.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately explain that **dead-lettered messages are republished through an exchange** rather than "moved directly" from one queue to a DLQ.
2. Distinguish between **no DLX configured**, **DLX exists without a matching binding**, **target queue unavailable**, **target queue rejecting messages**, and **messages deleted by policy**.
3. Explain how RabbitMQ selects the **dead-letter routing key**: using the key configured on the source queue or falling back to the original routing key when unconfigured.
4. Distinguish **publisher confirms for the producer's original message** from **internal publisher confirms during dead-lettering**.
5. Understand default **at-most-once** vs. **at-least-once dead-lettering on a source quorum queue**: guarantee scope, configuration requirements, limitations, and duplicate risk.
6. Design DLX–DLQ topologies/policies and test both missing bindings and target quorum loss.
7. Write RabbitMQ Java Client and Spring AMQP examples to reproduce and observe routing failures.
8. Use `x-death`, queue metrics, broker logs, runbooks, and replay/outbox sources to investigate messages that left the source queue without appearing in the DLQ.

## 2. How Does the Dead-Letter Flow Work?

A message can be dead-lettered from a source queue when a consumer rejects with `requeue=false`, when message TTL expires, when a message is evicted due to queue length limits, or when a quorum queue hits its delivery limit under the corresponding semantics. RabbitMQ **republishes** that message to the **DLX** configured on the source queue; the DLX then uses its exchange type, routing key, and bindings to find target queues.

```mermaid
flowchart LR
    P["Producer"] --> EX["orders.events"]
    EX -->|"orders.created"| SOURCE[("orders.work / source queue")]
    SOURCE -->|"TTL expired / reject / maxlen / delivery limit"| DLX["orders.dlx / direct exchange"]
    DLX -->|"orders.failed"| TARGET[("orders.dead / DLQ")]
    DLX -.->|"Unroutable"| DROP["At-most-once: discard risk"]
    SOURCE -.->|"Source quorum + at-least-once"| HOLD["Retain dead-letter pending, retry"]
    HOLD -.-> DLX
```

**A DLX is still an ordinary RabbitMQ exchange**: it can be `direct`, `topic`, `fanout`, or another supported exchange type. A DLQ is merely **a destination queue**, not an inherent property of a DLX. One DLX can route to **multiple queues**, one queue, or **zero queues**.

### Responsibility Boundaries

| Stage | Responsible Component | Primary Evidence | What Remains Uncertain |
| --- | --- | --- | --- |
| Producer emits initial message | Publisher application | Publish attempt, publisher confirms | Whether consumer processed it |
| Primary exchange routes to source | Broker routing | Bindings, source queue | Whether message stays forever |
| Queue decides to dead-letter | Source queue | Reject/expiry/limit, `x-death` if transferred | Whether DLQ received it |
| DLX locates target queue | Exchange type + bindings | Topology and routing key | Whether a matching binding exists |
| Target queue accepts | Target queue/storage | Target ingress / internal confirm if used | Whether business logic processed it |
| Replay / investigation | Admin/consumer application | Event ID, processed events, outbox | Whether duplicates occur |

A publisher confirm ACK on the original message **does not guarantee** future dead-lettering. A consumer NACK with `requeue=false` is likewise **not a receipt confirming successful DLQ storage**.

## 3. Why Does a DLX Fail to Route?

Concrete example:

```text
Primary exchange:  orders.events  (topic)
Source queue:      orders.work

Source queue policy:
  dead-letter-exchange    = orders.dlx
  dead-letter-routing-key = orders.failed

DLX:               orders.dlx  (direct)
Target queue:      orders.dead
Current binding:   orders.dlx --[order.failed]--> orders.dead

When rejecting message:
  dead-letter routing key is "orders.failed"
  but binding is "order.failed"
  => NO MATCHING TARGET QUEUE.
```

A single character difference in the routing key prevents the dead-letter path from reaching `orders.dead`. With a **direct exchange**, the routing key must match exactly. With a **topic exchange**, you must account for `*` and `#` wildcards; with a **fanout exchange**, the routing key is typically ignored for target queue selection.

### Common Causes Table

| Cause | What Might the Broker Do? | How to Detect | Fix |
| --- | --- | --- | --- |
| **DLX not created yet** | Default dead-lettering may discard the message | DLX named in policy missing from `list_exchanges` | Provision the DLX before messages are rejected/expired |
| **DLX exists but no matching binding** | Message is unroutable at the DLX | Compare dead-letter key against all bindings | Add/fix binding, verify target queue |
| **Wrong exchange type** | Intended key mismatches routing semantics | Direct/topic/fanout differs from contract | Fix topology to match actual exchange type |
| **No `dead-letter-routing-key` set** | Broker uses the message's original key | Policy omits key; binding only matches `failed` | Use proper default key or configure explicit DLX key |
| **Source/target vhost mismatch** | DLX cannot route directly across vhosts | Exchange and queue are in different vhosts | Place topology in the same vhost or build a contracted bridge |
| **Target queue deleted** | Binding no longer has a valid target | `list_queues` and `list_bindings` | Provision target queue before traffic |
| **Target quorum queue lost majority** | Topological route exists but target cannot confirm | Quorum health, dead-letter forwarding logs | Restore majority; use at-least-once for critical data |
| **Target reached limit and rejects publish** | Target refuses the message | Queue policy, overflow, broker logs | Free capacity, adjust retention/limits |
| **DLX routes to another unintended queue** | No "NO_ROUTE", yet expected DLQ is empty | Inspect all bindings, alternate exchanges | Test target contract, not just routed queue count |
| **Dead-letter cycle** | Message loops back to source; RabbitMQ may break loop | `x-death`, cyclic topology | Fix retry path, bound retry attempts |

**Unroutable** (no target queue matched) and **unavailable/rejected target** (route exists, but queue does not accept) are distinct failure classes. Both matter for dead-letter safety, yet their investigation and remediation differ.

## 4. Which Dead-Letter Routing Key Does RabbitMQ Use?

The source queue can configure:

- `dead-letter-exchange` in policy or `x-dead-letter-exchange` at queue declaration.
- `dead-letter-routing-key` in policy or `x-dead-letter-routing-key` at queue declaration.

**If an explicit dead-letter routing key is set**, RabbitMQ uses it when republishing the message to the DLX. **If unset**, RabbitMQ uses the message's original routing keys (including other original keys associated with `CC/BCC` distribution under AMQP 0-9-1).

| Message Entered Queue With Key | Configured Dead-Letter Key | Key Used Reaching DLX |
| --- | --- | --- |
| `orders.created` | `orders.failed` | `orders.failed` |
| `orders.created` | None | `orders.created` |
| `payments.failed` | `errors.any` | `errors.any` |
| `inventory.reserved` | None | `inventory.reserved` |

For example, suppose a direct DLX only has a binding for `errors.any`. If the source queue configures no dead-letter routing key and the original message used `orders.created`, the DLX **does not route to the errors queue** even though the DLX, queue, and connection are all valid.

### Do Not Infer Keys from `messageId` or `x-death`

Never write code assuming the DLX automatically changes the routing key to `failed`, `retry`, or the destination queue name. Routing keys must be governed by **topology/policy**. `x-death` indicates dead-letter history, not a new routing directive. `messageId`/`eventId` serve tracking and idempotency; they are not used as routing keys unless the application explicitly publishes with them.

### What If the DLX Has an Alternate Exchange?

A DLX is inherently an exchange; a topology can attach an **alternate exchange** to provide a fallback path for unroutable messages. However:

- You must verify that the fallback route actually leads to a valid queue.
- The fallback path may not be the operational DLQ intended for triage.
- Just because a message can route through an alternate exchange does not prove the **intended target queue** received it.
- Any exchange/binding/alternate-route change must be tested on your running RabbitMQ version.

Giving a DLX a fallback route can reduce discards caused by missing bindings, but it **does not replace** permissions, confirms, retention, and source–target reconciliation.

## 5. No DLX vs. DLX Without Target Queues: Two Different Cases

Both situations yield a similar outcome in default dead-letter mode, yet stem from different root causes:

**A. Source queue has no DLX configured.** When a message is removed due to TTL/reject/limit, there is no dead-letter path; the message can be discarded per queue semantics. Enabling publisher confirms on the original publish changes nothing here.

**B. Source queue has a DLX, but the DLX cannot route.** RabbitMQ republishes internally to the exchange, yet no queue receives it. On the default at-most-once path, the source message may be evicted with no copy in the DLQ.

```mermaid
flowchart TD
    REASON["Message expired or nack(requeue=false)"] --> HAS{"Does source have dead-letter-exchange?"}
    HAS -->|"No"| LOST["Discarded per queue semantics"]
    HAS -->|"Yes"| EXISTS{"Does exchange exist?"}
    EXISTS -->|"No"| DEFAULT["At-most-once: loss risk"]
    EXISTS -->|"Yes"| ROUTE{"Does DLX route to any queue?"}
    ROUTE -->|"No queue"| DEFAULT
    ROUTE -->|"Has queue"| TARGET{"Does target store durably?"}
    TARGET -->|"Yes"| DEAD["Arrives at DLQ/target"]
    TARGET -->|"No"| DEFAULT
    HAS -.->|"Source quorum with valid at-least-once strategy"| SAFE["Internal consumer retains and retries"]
    SAFE -.-> EXISTS
```

This diagram illustrates **default at-most-once** on the loss branches and the **safer option on source quorum queues**. Do not treat the producer's `mandatory=true` flag on the original publish as controlling internal DLX republishing.

## 6. Sequence Matters: Producer ACK, Consumer NACK, DLX Routing

Here is a scenario that easily misleads monitoring systems:

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as RabbitMQ
    participant Q as Source Queue
    participant C as Consumer
    participant X as Direct DLX
    participant D as DLQ
    P->>R: basic.publish(M, mandatory=true)
    R->>Q: Route to orders.work
    R-->>P: Publisher confirm ACK
    Q->>C: basic.deliver(M)
    C-->>Q: basic.nack(tag, multiple=false, requeue=false)
    Q->>X: Internal dead-letter publish key=orders.failed
    Note over X,D: Only order.failed binding exists
    X--xD: No matching target queue
    Note over P,C: Neither publisher ACK nor consumer NACK confirms DLQ receipt
```

### Three Non-Interchangeable Signals

| Signal | Direction | Confirmation Scope |
| --- | --- | --- |
| **Publisher confirm ACK** | RabbitMQ → producer | Initial publish was confirmed by the broker per queue semantics |
| **Consumer NACK, `requeue=false`** | Consumer → RabbitMQ | Consumer rejected a delivery; requests the queue handle it per reject/dead-letter rules |
| **Internal DLX publisher confirm** | Target broker → internal dead-letter worker | Present only in an appropriate safe dead-letter strategy; helps confirm transfer to target |

**There is no `basic.return` automatically sent back to the original publisher simply because a message later becomes unroutable at the DLX.** `basic.return` on the original send (when `mandatory=true`) pertains to **initial routing**. Dead-lettering can happen hours or days later, long after the producer closed its connection.

### Why `messages_ready` Alone Is Insufficient

When a message fails to enter the DLQ, the source queue shrinks because the message was removed, and the target does not grow. Conversely, if the DLQ has a fast auto-ACKing consumer, the target depth may also read 0 even when the message arrived safely. To prove loss, you must **reconcile event IDs and business outcomes**, alongside DLX bindings, broker metrics/logs, and replay sources.

## 7. At-Most-Once Dead-Lettering: A Default Data-Loss Window

According to [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx), default dead-lettering republishes from the source queue **without enabling internal publisher confirms**. The message is removed from the source queue after the forwarding attempt **without waiting for the target to confirm persistence**.

### Example Failure Modes Causing Loss

1. Referenced `dead-letter-exchange` does not exist when the message is dead-lettered.
2. Direct or topic DLX has a mismatched binding, leaving no target queue.
3. Target classic queue resides on a down node.
4. Target quorum queue loses majority and cannot accept writes.
5. Target queue is full and its overflow setting rejects publishes.
6. Network partition or cluster disruption breaks forwarding.

**Default at-most-once DLX is not a two-queue transaction.** It prioritizes not pinning dead letters in the source queue indefinitely to cap resource usage, at the cost of message loss if the destination does not accept them.

### Post-Incident Evidence Table

| Observed Evidence | Valid Conclusion | Further Verification Required |
| --- | --- | --- |
| Producer received confirm ACK | Original publish confirmed by broker | Subsequent routing/expiry/reject/DLX |
| Consumer NACKed without requeue | Delivery rejected as requested | Whether target accepted the message |
| Source ready/unacked decreased | Message left that measured state | Discarded, dead-lettered, ACKed, purged, or consumed? |
| DLQ depth is 0 | No messages queued ready in DLQ at measurement time | DLQ consumer, TTL, purge, wrong DLX binding |
| Broker reports failure to forward dead letters | Issue transferring to DLX/target | Source strategy, majority, queue capacity |
| Outbox still holds event ID | Replay mechanism can be built | Was event processed already? Is business deadline still valid? |

**Claiming "RabbitMQ lost a message" requires evidence**, not just two queue depth numbers.

## 8. What Does Quorum At-Least-Once Dead-Lettering Change?

A **source quorum queue** offers **at-least-once dead-lettering**, allowing the broker to retain dead-lettered messages in the source until an **internal dead-letter consumer** republishes them to target queue(s) and observes the corresponding publisher confirms.

```mermaid
sequenceDiagram
    participant S as Source quorum queue
    participant W as Internal DL worker
    participant X as DLX
    participant T as Target DLQ
    S->>W: Dead-letter M, retain M at source
    W->>X: Publish M to DLX
    X-->>W: Missing binding or target unavailable
    Note over S,W: M is not yet removed from source
    W->>W: Broker-controlled retry
    Note over X: Operator fixes binding
    W->>X: Republish M
    X->>T: Route into DLQ
    T-->>W: Internal publisher confirm
    W-->>S: Confirm transfer succeeded
    Note over S: M can now be released from source
```

Official documentation highlights cases where a dead letter is not yet cleared from the source:

- Configured DLX **does not exist**.
- Message is **unroutable to any queue**.
- Any target queue **does not confirm**: target lacks quorum, is unavailable, or rejects publishes due to length limits.

The broker retries periodically; **duplicates may appear at targets** if a forward outcome is ambiguous, or when multiple targets exist and only one failed to confirm. **At-least-once does not mean exactly-once delivery.** See [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

### Prerequisites for Enabling At-Least-Once

| Prerequisite | Value / Practice | Why |
| --- | --- | --- |
| **Source queue type** | `quorum` | At-least-once dead-lettering is tied to source quorum queues |
| **DLX** | Valid `dead-letter-exchange` | Provides internal republish path |
| **Strategy** | `dead-letter-strategy=at-least-once` | Retains at source and awaits confirms |
| **Overflow** | `overflow=reject-publish` | Incompatible with `drop-head` |
| **Features/release** | Verify support for your RabbitMQ version; older releases required a feature flag | Do not assume identical conditions across clusters |
| **Target** | Clear exchange/bindings/queues; sufficient capacity and majority | Avoid holding pending dead letters indefinitely |
| **Observability** | Pending dead letters, source limits, target availability, logs | Detect stuck retries |

Example **lab** policy for a quorum queue named `orders.work.quorum`:

```bash
rabbitmqctl set_policy -p / orders_safe_dlx \
  '^orders\.work\.quorum$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --apply-to quorum_queues
```

This is a sample policy only: **it does not create exchanges/queues/bindings**, does not convert classic queues to quorum, and does not verify target capacity. Provision the topology first and verify whether the policy actually applies or is overridden by queue `x-arguments`.

### Crucial Trade-Offs of At-Least-Once

- Dead-lettered messages not yet forwarded **still consume source quorum queue resources**.
- During a prolonged DLX outage, the source queue can fill up to its limit and **reject new publishers** (turning silent DLQ loss into observable backpressure).
- The internal dead-letter consumer uses memory/CPU and has bounded prefetch; do not treat it as a zero-cost forwarding channel.
- If the DLX routes to multiple targets, one unconfirming target can keep the message pending and cause retries to duplicate at targets that already confirmed.
- Switching `dead-letter-strategy` from at-least-once to at-most-once, or changing overflow from `reject-publish` to `drop-head`, can **discard unconfirmed pending dead letters**. Never do this in production without evaluating impact and having a recovery plan.
- Broker-side retention **does not solve data loss before initial publish** or consumer ACKs before business commit.

## 9. Choosing a Strategy by Message Criticality

| Scenario | Strategy to Consider | Additional Conditions |
| --- | --- | --- |
| Logs/telemetry where minor loss is tolerable | At-most-once DLX or no DLX per contract | Document retention and acceptable loss level |
| Payment/reconciliation events that cannot be skipped | Source quorum + at-least-once DLX where supported | Outbox/replay, idempotent consumers, metrics, DLQ durability |
| Retrying transient failure messages | Bounded delay/retry design | Avoid infinite dead-letter cycles |
| Unparseable poison messages | Protected quarantine queue | Preserve metadata safely, access control, manual replay |
| DLX with multiple target destinations | Caution regarding at-least-once retry duplicates | Idempotency at each subscriber/target |
| Cluster low on memory/disk | Do not blindly enable at-least-once to "save everything" | Capacity planning, resources, limits, alerts |

**At-least-once dead-lettering does not replace the business event's source of truth.** If the system cannot afford to lose an `order.created`, the producer must persist publish intent in an outbox, the consumer must ACK after commit, and a replay source must exist when queues/clusters fail or are misconfigured.

## 10. Provisioning DLX and DLQ via Policies, Not Just Naming

A simple, testable topology:

```text
orders.events (topic)
  -- orders.created --> orders.work [source queue]

orders.work:
  dead-letter-exchange    = orders.dlx
  dead-letter-routing-key = orders.failed

orders.dlx (direct)
  -- orders.failed --> orders.dead [target DLQ]
```

To deploy:

1. Create the right vhost and permissions for provisioning/deployment accounts.
2. Declare `orders.events` and DLX `orders.dlx` with the proper exchange types.
3. Create source queue `orders.work` and target `orders.dead` with proper type, durability, and limits.
4. Bind source queue on `orders.created`, target queue on `orders.failed`.
5. Apply the DLX policy to the **source queue** (do not put the policy on the target expecting the source to forward).
6. **Read back actual topology**: queue arguments, effective policy, exchange list, binding list.
7. Send a synthetic rejected message; verify `eventId` and `x-death` **in the DLQ**, not merely that source queue depth dropped.

### Policy for Classic or Quorum Sources

Example policy illustrating **default dead-lettering** (without enabling at-least-once):

```bash
rabbitmqctl set_policy -p / orders_dlx \
  '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --apply-to queues
```

**Policies do not create the DLX or DLQ.** In production, manage topology via separate IaC/operator/provisioning code and apply policies in proper deployment order. If the source queue already declared `x-dead-letter-exchange` or `x-dead-letter-routing-key`, those explicit arguments can **override the corresponding policy**, rendering policy changes ineffective as expected.

### Permissions Must Be Considered Upfront

For queues using a DLX, RabbitMQ enforces relevant permissions at queue declaration time; the queue declarer needs configure permission on the queue, read permission on the source queue, and write permission on the DLX per contract. When deploying:

- Do not use broad admin accounts for services merely to avoid errors.
- Configure/verify permission regexes for source queues and DLXs using an appropriate provisioning account.
- Never expose credentials in lesson code or logs.
- Verify the target exchange resides in the **same virtual host** as the source queue; RabbitMQ cannot automatically dead-letter across vhosts.
- After modifying permissions or topology, test the **send–reject–DLQ delivery** flow as a deployment check.

Permission errors during topology declaration and **unroutable errors when a message is dead-lettered** happen at different times. Do not try to fix a missing binding by elevating every permission to `.*`.

## 11. Java Client: Demonstrating a DLX Without a Matching Binding

The following lab program intentionally creates a **mismatched binding** to demonstrate that messages from a classic source queue do not reach the DLQ under default dead-lettering. It then adds the valid binding and tests a second message. Random suffixes on queues/exchanges reduce collisions with prior lab topologies.

Prerequisites: RabbitMQ Java Client, AMQP 0-9-1 broker at `localhost`, an account authorized to create exchanges/queues/bindings, and a permitted **lab vhost**. Never run this example on a broker holding production data.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public final class UnroutableDeadLetterLab {
    private static void sendAndReject(
            Channel ch, String sourceQueue, String eventId) throws Exception {

        byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2)
                .build();

        ch.basicPublish("", sourceQueue, true, props, body);
        ch.waitForConfirmsOrDie(5_000L);

        // Lab has no consumer; actively pull message to NACK.
        GetResponse received = ch.basicGet(sourceQueue, false);
        if (received == null) {
            throw new IllegalStateException("Source queue unexpectedly empty");
        }

        ch.basicNack(
                received.getEnvelope().getDeliveryTag(),
                false,  // NACK one delivery only
                false); // no requeue => dead-letter

        System.out.println("NACKED source eventId=" + eventId);
    }

    private static GetResponse pollDeadQueue(
            Channel ch, String deadQueue) throws Exception {
        for (int i = 0; i < 15; i++) {
            GetResponse response = ch.basicGet(deadQueue, false);
            if (response != null) {
                return response;
            }
            Thread.sleep(200L);
        }
        return null;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String suffix = UUID.randomUUID().toString().substring(0, 8);
        String source = "dlx.lab.source." + suffix;
        String deadQueue = "dlx.lab.dead." + suffix;
        String dlx = "dlx.lab.exchange." + suffix;

        try (Connection connection = factory.newConnection();
             Channel ch = connection.createChannel()) {

            ch.exchangeDeclare(dlx, BuiltinExchangeType.DIRECT, true);
            ch.queueDeclare(deadQueue, true, false, false, null);

            // INTENTIONALLY WRONG binding:
            ch.queueBind(deadQueue, dlx, "orders.faild");

            Map<String, Object> argsMap = new HashMap<>();
            argsMap.put("x-queue-type", "classic");
            argsMap.put("x-dead-letter-exchange", dlx);
            argsMap.put("x-dead-letter-routing-key", "orders.failed");
            ch.queueDeclare(source, true, false, false, argsMap);
            ch.confirmSelect();

            sendAndReject(ch, source, "evt-dlx-missing-route");
            GetResponse missing = pollDeadQueue(ch, deadQueue);
            System.out.println(
                    "First message observed in DLQ? " + (missing != null));

            if (missing != null) {
                // If unexpected data appears, do not leave lab delivery unacked.
                ch.basicAck(
                        missing.getEnvelope().getDeliveryTag(), false);
            }

            // ADD valid binding; FIRST message lost under
            // at-most-once will not automatically return.
            ch.queueBind(deadQueue, dlx, "orders.failed");
            sendAndReject(ch, source, "evt-dlx-correct-route");

            GetResponse routed = pollDeadQueue(ch, deadQueue);
            if (routed != null) {
                System.out.println(
                        "DLQ messageId=" + routed.getProps().getMessageId());
                System.out.println(
                        "x-death=" + routed.getProps().getHeaders()
                                .get("x-death"));
                ch.basicAck(
                        routed.getEnvelope().getDeliveryTag(), false);
            } else {
                System.out.println(
                        "No DLQ message observed; inspect topology/logs");
            }

            // Lab-only cleanup; DO NOT do this in production.
            ch.queueDelete(source);
            ch.queueDelete(deadQueue);
            ch.exchangeDelete(dlx);
        }
    }
}
```

### Expected Results

| Attempt | Dead-Letter Routing Key | DLX Binding | Result per Topology |
| --- | --- | --- | --- |
| Attempt 1 | `orders.failed` | Only `orders.faild` | **Mismatch**; with classic source/default at-most-once, message risks discard |
| Attempt 2 | `orders.failed` | Added `orders.failed` | Routes to `dlx.lab.dead.*`; observe `messageId` and `x-death` |

**Important note on test results:** failing to read a message from the DLQ within 3 seconds **does not by itself prove permanent loss** unless you know the topology, queue processing timing, and related factors. However, in Attempt 1 we **intentionally injected a routing mismatch** on a default at-most-once classic source to demonstrate the loss window.

### Why Use Publisher Confirms for the Initial Publish?

`waitForConfirmsOrDie` verifies that the initial send into the **source queue** was processed by the broker. It does not confirm the broker's subsequent transfer to the DLX after `basicNack`. If a message is discarded during default dead-lettering, the original publisher does not receive a new NACK for a previously confirmed publish.

### Limitations of This Example

- This is a **topology test**, not business consumer logic; `basicGet` is used in the lab and must not be used to drain production messages merely for inspection.
- The code does not implement transactional outbox, late confirms, replay sources, consumer idempotency, or full exception handling.
- It does not compare against **quorum at-least-once**. To test that mode, create a **new** quorum source queue with valid policy/arguments rather than redeclaring the existing classic queue.
- Post-test cleanup deletes the randomly suffixed test resources; if an exception aborts mid-run, clean up leftover lab resources properly.
- Do not rely on `Thread.sleep` timing as an exact guarantee of dead-letter delivery; polling may miss a slow target.

## 12. Java Client: Verifying DLX Existence and Declared Bindings

An application can run a **topology preflight** before opening consumer traffic. The Java Client supports **passive declares** to verify an exchange/queue exists, though **passive declare does not prove bindings are correct**.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class DlxExistenceCheck {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection()) {
            // Use separate channels for each passive declare.
            // When an entity does not exist, the broker closes that channel.
            try (Channel exChannel = connection.createChannel()) {
                exChannel.exchangeDeclarePassive("orders.dlx");
            }
            try (Channel qChannel = connection.createChannel()) {
                qChannel.queueDeclarePassive("orders.dead");
            }
        }
    }
}
```

This snippet throws an exception if the exchange/queue does not exist. **This is not a sufficient check:** you must still verify exchange type, routing keys, **bindings, and target queue receptivity**, ideally with a synthetic end-to-end dead-letter test in an authorized environment.

### Checking Bindings via CLI or API

```bash
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_queues -p / name type durable arguments
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

If `orders.dlx` is a direct exchange, verify the **specific binding `orders.failed` leading to `orders.dead`**. An `orders.created` binding on the same DLX does nothing for messages dead-lettered with key `orders.failed`.

## 13. Spring AMQP: Provisioning DLX and Testing It

The Spring example uses dedicated `dlx.spring.*` names. It is an **independent lab topology** separate from the Java Client code in Section 11. Spring `QueueBuilder` makes declarations readable, though hardcoded queue arguments still pose risks when modifying existing queues.

### 13.1. Spring Topology Beans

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
public class DlxSpringLabTopology {
    @Bean
    DirectExchange dlxLabDirectExchange() {
        return new DirectExchange("dlx.spring.dead", true, false);
    }

    @Bean
    Queue dlxLabSource() {
        return QueueBuilder.durable("dlx.spring.source")
                .deadLetterExchange("dlx.spring.dead")
                .deadLetterRoutingKey("orders.failed")
                .build();
    }

    @Bean
    Queue dlxLabTarget() {
        return QueueBuilder.durable("dlx.spring.parking").build();
    }

    @Bean
    Binding dlxLabBinding(
            @Qualifier("dlxLabTarget") Queue target,
            @Qualifier("dlxLabDirectExchange") DirectExchange dlx) {
        return BindingBuilder.bind(target).to(dlx).with("orders.failed");
    }
}
```

With `RabbitAdmin` configured, these beans can be declared on the broker. A **valid lab topology** includes the source queue with DLX, exchange `dlx.spring.dead`, and the matching `orders.failed` binding. This does not guarantee at-least-once DLX; if the default queue type is classic, dead-lettering still uses default semantics.

To simulate a bad binding, use a **separate** lab vhost/topology and bind `orders.faild` instead of `orders.failed`. Never modify/delete bindings in a production environment holding real events.

### 13.2. Consumer Rejecting Messages for Dead-Lettering

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class RejectionLabListener {

    @RabbitListener(
            queues = "dlx.spring.source",
            ackMode = "MANUAL")
    public void rejectForLab(Message message, Channel channel)
            throws IOException {
        long deliveryTag =
                message.getMessageProperties().getDeliveryTag();

        // Lab only; DO NOT reject every production message.
        channel.basicNack(
                deliveryTag,
                false,  // do not NACK other deliveries
                false); // no requeue => queue dead-letters
    }
}
```

When sending a valid message to `dlx.spring.source`, the lab listener NACKs without requeue and the broker attempts dead-lettering. If the binding matches, `dlx.spring.parking` can receive the message. If the binding is wrong and the source is at-most-once, there is no proof the message reached the target even though the listener NACKed normally.

**Spring `ackMode="MANUAL"`** requires the application to manually ACK/NACK with the right channel and delivery tag. In production, handle error codes, commit business work before ACK, distinguish transient vs. permanent errors, and never reflexively NACK without requeue if the DLX path has not been verified.

### 13.3. Observing Messages Arriving at the DLQ

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DeadLetterObserver {

    @RabbitListener(
            queues = "dlx.spring.parking",
            ackMode = "AUTO")
    public void observe(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        Object deaths = message.getMessageProperties()
                .getHeaders().get("x-death");

        System.out.println("DLQ eventId=" + eventId);
        System.out.println("DLQ x-death=" + deaths);

        // Production must persist investigation/quarantine outcome
        // durably before returning, not just log and ACK.
    }
}
```

This is an illustrative observer: the Spring container in AUTO mode normally ACKs when the listener returns cleanly. Thus, **DLQ depth may stay at 0 while this listener runs**, even as messages arrive and get processed. If you want to inspect the backlog via Management UI in a lab, temporarily disable this observer.

### 13.4. Spring Producer Confirms Do Not Prove Dead-Letter Success

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These settings allow the **producer** to observe confirms/returns for the **initial publish**. They **do not send DLX routing results back to `RabbitTemplate`** hours later when a consumer rejects or TTL expires. To track dead-lettering end-to-end, add metrics/topology tests and **event persistence at the target/quarantine**.

## 14. What Does `x-death` Prove?

When a message is dead-lettered, RabbitMQ adds/updates historical headers:

- `x-death`: list of dead-letter events **compacted by `(queue, reason)` pair**, most recent entry first.
- `x-first-death-queue`, `x-first-death-reason`, `x-first-death-exchange`: details of the first dead-lettering.
- `x-last-death-queue`, `x-last-death-reason`, `x-last-death-exchange`: details of the most recent dead-lettering.
- Fields inside `x-death` may include `count`, `exchange`, `routing-keys`, `time`, and `original-expiration` when per-message expiration was set.

Illustrative representation (not a literal JSON serialization of AMQP tables):

```text
x-first-death-queue  = orders.work
x-first-death-reason = rejected
x-first-death-exchange = orders.events

x-death[0]:
  queue         = orders.work
  reason        = rejected
  count         = 1
  exchange      = orders.events
  routing-keys  = [orders.created]
```

If an observer on `orders.dead` reads a message with `x-death.reason=rejected` and the expected `eventId`, that proves it **reached and was delivered from the target queue**. However:

1. If the message **was lost before reaching the DLQ**, there is no `x-death` record in the DLQ to inspect. **Absence of `x-death` does not prove no error occurred**; the message itself may have disappeared.
2. `x-death.count` **is not the number of times the consumer callback ran**. It is a dead-letter statistic per `(queue, reason)` pair and can be compacted.
3. `reason=expired` differs from `rejected`, `maxlen`, and `delivery_limit`; do not attribute all dead letters to consumer NACKs.
4. `original-expiration` is merely pre-dead-letter TTL metadata; it does not prove the message remains valid for business replay.
5. Do not treat headers carried by an arbitrary message as proof of authorization or business validity; validate schemas, event IDs, and access rights.

### Dead-Lettering Does Not Mean Creating a New Business Event

An `OrderCreated(eventId=evt-123)` event dead-lettered from a source queue to a DLQ remains the **same business event**. `x-death` may change and routing keys may change, yet replays must **preserve a stable event ID** so consumers detect duplicates. If an operator invents a new event ID when replaying an old payload, idempotency breaks and side effects execute twice.

## 15. Queue TTL, Message TTL, Overflow, and Delivery Limit Can Trigger DLX Failures

Reasons a message leaves the source queue are not uniform:

| Event | Common `x-death.reason` at Target | What to Watch Out For |
| --- | --- | --- |
| Consumer `basic.reject`/`basic.nack(requeue=false)` | `rejected` | If target fails, NACK does not prove DLQ receipt |
| Message exceeds `x-message-ttl` or `expiration` property | `expired` | TTL expiry does not guarantee immediate target transfer |
| Queue length overflow evicts message | `maxlen` | Can drop messages right when broker is under load |
| Quorum queue exceeds delivery limit | `delivery_limit` | Poison message / crash loop; needs protected DLQ |
| **Queue deleted due to `x-expires`** | **No** per-message dead-lettering | Queue TTL deletes the entire idle queue without routing messages through DLX |
| Operator `purge` or queue deletion | Not normal dead-lettering | Directly deleted; requires backup/replay if needed |

In particular, **setting a DLX on the source queue does not rescue every form of data loss**. Queue expiration, purge/delete, buggy ACK-before-commit logic, and certain cluster/storage events have separate mechanics.

### TTL and DLX in Retries

TTL-based retries commonly follow this path:

```mermaid
flowchart LR
    A["jobs.work exchange"] --> Q[("jobs.work")]
    Q -->|"reject transient"| REX["jobs.retry.dlx"]
    REX --> RET[("jobs.retry.10s / TTL=10s")]
    RET -->|"expired"| A
    Q -->|"permanent failure"| FEX["jobs.failed.dlx"]
    FEX --> DLQ[("jobs.failed / quarantine")]
```

**If a binding on either DLX is broken**, messages can be lost **at either hop**, not just the final hop. Always test:

- Work → retry queue.
- Retry queue → back to work.
- Work → failed/quarantine queue when retry limit is reached.

Moreover, a V2 message sitting in the retry queue may allow V3 to process earlier; if the business requires strict per-aggregate ordering, enforce version gates/pauses/reconciliation. DLXs do not automatically preserve commit order when messages traverse multiple queues.

### Caution with Dead-Letter Cycles

If exchanges/bindings route messages from a DLX back into the source queue and messages keep getting dead-lettered, a cycle forms. RabbitMQ detects certain cycles lacking rejections and **drops** messages to prevent infinite loops. Never rely on this as a retry policy.

Clearly define a **retry budget**, which errors are retryable, backoff, business deadlines, and final quarantine destinations. When using quorum queues on RabbitMQ releases supporting **native delayed retry**, evaluate that feature instead of a DLX cycle when the main goal is transient retry. See [Dead Letter Exchanges — Delayed Retries](https://www.rabbitmq.com/docs/dlx).

## 16. What If a DLX Has Multiple Target Queues?

For instance, a fanout DLX routes dead-lettered messages to:

```text
orders.dlx (fanout)
  ├── orders.dead.audit
  └── orders.dead.operations
```

With a source quorum queue using at-least-once, the internal consumer must confirm delivery to **all relevant targets**. If Audit received and confirmed, while Operations lacks quorum, transfer is incomplete and the source keeps the dead letter pending. When the internal worker retries, **Audit may receive another copy** of the same event ID.

```mermaid
sequenceDiagram
    participant S as Source quorum queue
    participant W as Internal DL worker
    participant X as Fanout DLX
    participant A as Audit DLQ
    participant B as Operations DLQ
    S->>W: Dead-letter evt-9
    W->>X: Republish evt-9
    X->>A: Route evt-9
    A-->>W: Confirm ACK
    X--xB: Target B lacks quorum
    Note over W: Missing confirms; keep source pending
    W->>X: Retry evt-9
    X->>A: May receive second copy
    X->>B: Once recovered, receives evt-9
    B-->>W: Confirm ACK
    Note over A,B: Each target needs its own idempotency
```

Never assume a dead-letter event appears only once in each DLQ just because the source uses at-least-once. If business logic requires each destination to process once, enforce a per-**subscriber** processed-event key and corresponding transaction.

## 17. Managing State Before and After an Incident

An operational state model helps prevent mislabeling:

```text
Producer/business:
    EVENT_COMMITTED
       -> PUBLISH_ATTEMPT
       -> BROKER_CONFIRMED | NACKED | RETURNED | UNKNOWN

Source queue:
    READY -> DELIVERED_UNACKED
          -> ACKED (business processing completed)
          -> DEAD_LETTER_TRIGGERED

Dead-letter transfer:
    AT_MOST_ONCE:
        DLX_ATTEMPT -> ROUTED/ACCEPTED | UNROUTABLE/LOST_RISK

    QUORUM_AT_LEAST_ONCE:
        DL_PENDING_IN_SOURCE
           -> RETRY_UNTIL_TARGETS_CONFIRMED
           -> TRANSFERRED_TO_TARGET

Target DLQ:
    READY -> INVESTIGATING -> REPLAYED / RESOLVED
```

This is an **observability design model**, not a full state table maintained and exposed by RabbitMQ. With at-most-once, the broker may **retain no record to reconcile after a message is lost**. Thus, serious systems need data from the **producer outbox, event store, subscriber DB**, and audit/metric sources — not just DLQ rows.

### Why Fixing Bindings Post-Incident Does Not Rescue Lost Messages

If a source queue dead-lettered under **at-most-once** and the message did not route to any target queue, adding the right binding afterward **cannot bring back an already discarded message**. You can only:

- Replay from outbox/event log/source of truth if data remains.
- Reconstruct the business event from the source transaction under an approved contract.
- Reconcile so you do not republish events a subscriber already processed.

Conversely, with **source quorum at-least-once**, a message still pending at the source can be forwarded by the internal worker once an operator fixes the binding or recovers the target queue. This is the decisive difference in recoverability when a DLX breaks.

## 18. Monitoring: Finding Signals of DLX Loss and Congestion

| Signal | Source | Question to Answer |
| --- | --- | --- |
| Source queue `messages_ready`/`messages_unacknowledged` | RabbitMQ | Are messages waiting for consumers or ACKs? |
| Source queue type, arguments, applied policy | RabbitMQ | Are DLX and at-least-once actually active? |
| Exchange list + binding list | RabbitMQ | Does the dead-letter routing key match a target queue? |
| Dead-letter rates/reasons if exporter supports | RabbitMQ/Management | Are rejects/expiries/limits spiking? |
| DLQ ingress/ready/unacked | RabbitMQ | Is the DLQ receiving messages, and is a DLQ consumer draining them? |
| Quorum leader/majority availability | RabbitMQ | Can targets confirm receipt? |
| Broker logs of dead-letter forwarding failures | RabbitMQ nodes | Are forwarding errors or target rejections logged? |
| Internal DL pending/retained state if exposed | Broker + reconciliation source | Is at-least-once retaining messages waiting for targets? |
| Source memory/disk alarms, `reject-publish` | RabbitMQ | Are pending dead letters exhausting source resources? |
| Producer outbox/event-store lag | Application | Do we have a replay source for at-most-once losses? |
| Distinct `eventId` at target DLQ and subscriber | Application/DB | How many events actually arrived or processed cleanly? |

Certain metrics like "DLX unroutable message total" or "internal dead-letter pending" **do not share identical names or visibility across all RabbitMQ versions/exporters**. Never assume exact built-in counters exist for every case. Supplement with synthetic checks, log-based alerts, and event ID reconciliation to uncover blind spots.

### Quick Inspection Commands

```bash
# Check exchange type and whether the DLX exists:
rabbitmqctl list_exchanges -p / name type durable

# Inspect source/target queue type, arguments, and backlog:
rabbitmqctl list_queues -p / \
  name type durable arguments messages_ready messages_unacknowledged consumers

# Inspect bindings from DLX to target queues:
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key

# Verify effective policies:
rabbitmqctl list_policies -p /

# Node/cluster health:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Column names and commands may vary by release. Substitute your actual vhost for `/`; ensure account permissions are appropriate. RabbitMQ Management HTTP API or Prometheus can be used if enabled, though never drain production messages with `basicGet` just to inspect them because consuming/ACKing alters state.

### Investigating a "User Reported Missing Event"

Suppose `evt-101` has a publisher confirm ACK, Billing has no DB record, the source queue no longer holds it, and the DLQ is empty:

1. Look up `evt-101` in the **producer DB/outbox** to verify the event was actually committed.
2. Identify the original publish exchange/routing key/vhost.
3. Check source queue type, TTL, overflow, consumer rejects/delivery limits.
4. Determine the **exact timestamp** the message left the source; correlate consumer attempt logs.
5. Inspect the DLX and dead-letter key effective at incident time, not only the policy after a hotfix.
6. Check whether the target existed and held the right binding at that moment.
7. Inspect target consumers/DLQ retention; an empty DLQ might mean it was already consumed.
8. Classify based on evidence as `PROCESSED`, `IN_DLQ`, `DL_PENDING_AT_SOURCE`, `UNROUTABLE_RISK`, `REPLAYABLE`, or `UNRECOVERABLE`.
9. Replay only after verifying idempotency, business deadlines, and side-effect safety.

Never mark an event **LOST** solely because DLQ depth is 0, nor mark it **DELIVERED_TO_DLQ** merely because a consumer NACK appeared.

## 19. Runbook for Resolving Unroutable DLXs

### Phase A — Contain, Prevent Further Loss

1. **Identify source queue name, vhost, queue type, and applied DLX policy.**
2. **Assess strategy:** classic/default at-most-once vs. source quorum at-least-once.
3. If critical messages are repeatedly failing/expiring into a broken DLX, **safely pause new dead-letter generation per workload controls**: pause consumers, throttle input, or adjust schedules. Never ACK and drop work just to make queues look healthy.
4. Check disk/memory, queue limits, quorum majority, and resource alarms before changing policies.
5. Capture topology evidence and event ID/attempt states for reconciliation.

### Phase B — Repair the Route

6. If the DLX is missing, provision the exchange in the **right vhost with the right exchange type**.
7. If the DLX exists without a matching binding, add the exact binding for `dead-letter-routing-key`; if no dedicated key is set, check original routing keys.
8. If the target queue was deleted, recreate it with the **right queue type/durability/arguments** via deployment procedures; never redeclare with mismatched properties.
9. If the target lacks quorum or rejects due to overflow, restore majority / resolve capacity before pushing more messages.
10. Verify permissions and secrets management; never widen vhost permissions to wildcard simply because a routing key wasn't found.

### Phase C — Prove the Forwarding Path Works

11. Send an **isolated synthetic event**, trigger dead-lettering through the exact source queue, verify `eventId` and `x-death.reason` in the target DLQ.
12. With **at-least-once**, monitor internal retries, pending resource consumption, and possible duplicate arrivals at targets.
13. With **at-most-once**, **do not expect previously discarded messages to reappear**. Reconcile from outbox/event store and replay under strict controls.
14. Verify business outcomes, not just message arrival at the target.
15. Unpause gradually, monitoring rates, queue backlogs, dead-letter ingress, errors, and outbox lag.

### Phase D — Prevent Recurrence

16. Add topology verification tests to deployment pipelines, covering deleted bindings and missing DLXs.
17. Enable alerts for DLX forwarding errors, target quorum loss, source pending age, and DLQ backlog thresholds.
18. Define ownership and retention policies for DLQs; protect sensitive data.
19. Gate exchange/binding/policy edits behind change management.
20. Run periodic drills in a lab vhost/cluster without disrupting production quorum or purging live data.

## 20. Common Design Mistakes

| Mistake | Why It Is Dangerous | Right Approach |
| --- | --- | --- |
| "Declaring the DLX name is enough" | DLX might not exist or lack bindings | Provision and test the full exchange–binding–queue chain |
| "DLX automatically routes to a queue with the same name as the exchange" | Exchanges do not match queues by name automatically | Bindings/routing keys are a mandatory contract |
| "Consumer NACK(false) means the DLQ received it" | NACK carries no target confirmation | Verify DLQ arrival and use an appropriate strategy |
| "Publisher confirm ACK covers future DLX transfer too" | Original confirm is independent of later dead-lettering | Track internal transfers/business outcomes separately |
| "If no target queue exists, the broker holds the message" | Default at-most-once may discard it | Use source quorum at-least-once where needed, plus replay sources |
| "Making the DLQ a quorum queue makes transfers safe" | A quorum **target** does not upgrade source strategy | Requires a **source quorum queue** and matching dead-letter strategy |
| "At-least-once means zero duplicates" | Retries and multi-target routing can produce duplicates | Stable `eventId` + idempotent consumer |
| "Switching overflow to `drop-head` does not affect pending DL items" | Can silently degrade from at-least-once to at-most-once and purge pending items | Review policy/capacity before changing |
| "An empty DLQ means nothing ever entered it" | DLQ consumer may ACK rapidly, or TTL/purge deleted items | Reconcile event IDs, logs, and target processing |
| "Use TTL to push all expired messages into the DLQ immediately" | TTL cleanup and dead-lettering can lag; DLX can fail | Enforce business deadlines and monitoring |
| "Generate a new event ID when replaying to be safe" | Consumers cannot detect duplicates | Keep `eventId`, change `attemptId`, store audit trail |
| "Use DLX for infinite retries" | Hot loops, cycles, resource exhaustion, delivery limit hits | Retry budget, backoff, quarantine |

## 21. Fault Injection and Practical Exercises

### Lab A — Direct DLX Without a Matching Binding

Create a classic source queue, direct DLX, DLQ bound to `orders.faild`, yet source dead-letter key `orders.failed`. Publish a synthetic message, then call `basic.nack(..., requeue=false)`; observe source, target, and broker logs. Explain why **fixing the binding afterward** does not recover the message discarded under at-most-once.

### Lab B — DLX Missing at Dead-Letter Time

In a lab vhost only, configure a source queue referencing an **unprovisioned** DLX and let a message expire or get rejected. Observe the difference between a classic/default at-most-once source and a quorum/at-least-once source when creating the DLX afterward. Inspect pending items at source and arrival at target after repairing topology.

### Lab C — Omitting `dead-letter-routing-key`

Create a source queue with a direct DLX but **no** `dead-letter-routing-key`. Publish initially with `orders.created`; bind the DLQ only to `orders.failed`. Observe the result. Add an `orders.created` binding or set an explicit key on a new source queue; compare.

### Lab D — Spring Manual NACK

Deploy `DlxSpringLabTopology` and `RejectionLabListener` in a lab vhost. Send an event with a stable `messageId` and observe target delivery via `DeadLetterObserver`. Then deploy a **separate lab topology** with a mismatched binding; verify source NACK does not guarantee observer receipt.

### Lab E — Source Quorum At-Least-Once Holding Pending Items

Create a source quorum queue with `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and a valid DLX missing a binding. Reject an event. Verify the message **is not considered transferred yet**; add the binding and observe the internal retry delivering to the target. Practice on a lab cluster meeting version/feature requirements.

### Lab F — Target Quorum Losing Majority

In a lab cluster, set up a source quorum at-least-once queue and a target quorum queue. Simulate target unavailability via safe lab-cluster procedures; observe source retaining pending dead letters and broker logs. Restore majority and verify the target receives the event. **Never intentionally break production quorum.**

### Lab G — One DLX, Two Targets

Use a fanout DLX routing to two queues. Make one target unable to confirm in a test environment. Inspect whether the other target receives duplicates while the internal worker retries. Implement unique `(subscriber, eventId)` deduplication in each target's consumer.

### Lab H — Risky Policy Modification

On a lab source quorum queue holding pending dead letters, test the effects of configuring `overflow=drop-head` and strategy fallback per your RabbitMQ version docs. **On synthetic data only**, record pending count and prepare a rollback before modifying policies. Explain why switching from at-least-once to at-most-once can lose pending items.

### Lab I — DLX Retry + TTL

Build `work → retry.10s → work`, then intentionally break the return-path binding. Observe TTL expiration failing to return retry messages to `work`. Repair topology, evaluate forwarding safety based on source queue type, and check for duplicates/gaps before resuming.

### Lab J — Business Event Reconciliation

Generate 100 synthetic events in a producer outbox and intentionally make several unroutable at the DLX. Reconcile event IDs across producer DB, committed subscriber records, target DLQ, and replay paths. Classify them into **PROCESSED, IN_DLQ, DL_PENDING, REPLAYABLE, UNKNOWN, UNRECOVERABLE** instead of marking everything "lost" from DLQ depth alone.

### Lab K — Provisioning Pipeline Verification Test

Write an integration test creating source–DLX–DLQ in a lab vhost, recording the binding key and sending a synthetic rejected message. Make the test PASS only when a target consumer/observer verifies exact `messageId` and `x-death.reason=rejected`, and FAIL if the binding is deleted or key altered. Clean up test resources by unique ID.

### Lab L — DLQ Storage Limits

Drive a target queue close to its `max-length`/byte limit in an isolated environment and observe how a source quorum at-least-once queue handles dead-letter delivery. Measure source memory/disk/backpressure, pending message age, and target retry/duplicate counts. Plan capacity and alerts without using workloads that exhaust production disk.

## 22. Self-Check Questions

1. Is a DLX a queue or an exchange? Does a dead letter always enter a DLQ automatically?
2. For what reasons can a message be dead-lettered?
3. If a source queue references DLX `orders.dlx` that has not been created yet, what can happen under the default strategy?
4. If a direct DLX has binding `orders.failed` while the dead-letter key is `orders.faild`, what happens?
5. If `dead-letter-routing-key` is omitted, which key does RabbitMQ normally use?
6. Why should you never infer the dead-letter key from `messageId` or source queue name?
7. Does `mandatory=true` on the original publish trigger `basic.return` if a message becomes unroutable at the DLX an hour later?
8. Does a producer's publisher confirm ACK verify the message entered the DLQ?
9. Does consumer `basic.nack(requeue=false)` make the broker send a publisher NACK back to the original producer?
10. Does default at-most-once dead-lettering wait for target confirmation?
11. Why can a target quorum queue cause dead-lettering to fail when it lacks majority?
12. To enable at-least-once dead-lettering, which queue type must the **source** queue be?
13. Why is `overflow=reject-publish` an important prerequisite for at-least-once DLX?
14. When the DLX has no binding, how does a source quorum at-least-once queue handle pending dead letters?
15. If a DLX routes to two queues and only one confirms, can duplicates appear at the other target or the already-confirmed target?
16. Why does at-least-once dead-lettering still require idempotency?
17. What can happen if you switch from at-least-once back to at-most-once while dead letters are still pending?
18. What does `x-death` prove, and why cannot it help find messages that never arrived at the target?
19. How does `x-death.reason=expired` differ from `rejected` and `delivery_limit`?
20. Why does `DLQ depth = 0` not prove that no messages ever entered the DLQ?
21. Once a binding is fixed under at-most-once, do previously discarded messages automatically come back?
22. When changing a DLX policy, why must you inspect hardcoded `x-dead-letter-exchange` in queue arguments?
23. Does RabbitMQ automatically dead-letter messages when the **queue itself expires** via `x-expires`?
24. What causes a DLX retry cycle to be intercepted and dropped by the broker?
25. If a critical event is lost during DLX transfer, what source of truth enables replay?
26. Why must the business event ID remain stable while the publish attempt ID changes across retries?
27. When a target reaches its length limit and rejects publishes, how can a source quorum at-least-once queue suffer resource pressure?
28. When measuring end-to-end data loss, why are `source ready` and `DLQ ready` counts alone insufficient?

## 23. References

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers, routing keys, missing DLXs, cycles, internal publisher confirms, and `x-death`.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-least-once dead-lettering, `reject-publish` requirement, unroutable/unconfirmed target behavior, and resource costs.
- [RabbitMQ — At-Least-Once Dead Lettering](https://www.rabbitmq.com/blog/2022/03/29/at-least-once-dead-lettering): design motivation, topology/target failure examples, forwarding safety.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiration, and dead-letter timing.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): overflow and target queue publish rejection.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout routing, bindings, and alternate exchanges.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinction between consumer rejection, producer confirms, and delivery lifecycle.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): metrics, Management, and cluster/queue observability.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java Client, channels, `basicGet`, and ACK/NACK.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms/returns for initial publishing.
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): ACK modes, listener behavior, and manual NACK.

## 24. Remember

**Dead-lettering is an internal republish via an exchange.** If the DLX does not exist, the dead-letter routing key matches no binding, or the target queue cannot confirm receipt, a message leaving the source queue **is not guaranteed to reach the DLQ**. With **default at-most-once dead-lettering**, forwarding can discard messages without sending any additional confirm/NACK to the producer: original publisher confirms and consumer NACKs do not prove target storage.

**A source quorum queue with `dead-letter-strategy=at-least-once` and `overflow=reject-publish`**, when all RabbitMQ version prerequisites are met, uses an internal dead-letter consumer and publisher confirms to **retain messages at the source and retry until targets confirm**. This mitigates loss when a DLX lacks bindings or a target is unavailable, at the cost of memory/storage pressure and **possible duplicates** across one or more targets. Never arbitrarily switch policy back to at-most-once while items remain pending.

To stay safe, **fully provision and test DLX–binding–DLQ**, control permissions, monitor logs/quorum/capacity, inspect `x-death` at the destination, and reconcile against your source-of-truth/outbox using a **stable event ID**. If a message was already discarded before fixing topology, only replay/business reconciliation from an authoritative source can recover it; adding the right binding **does not make lost messages reappear**.
