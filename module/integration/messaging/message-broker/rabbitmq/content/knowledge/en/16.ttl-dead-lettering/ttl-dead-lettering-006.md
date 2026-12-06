# Configuring DLX via Policy or Optional Arguments

> **Chapter:** TTL and dead lettering  
> **Lesson:** Configuring DLX via Policy or Optional Arguments  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, routing, and messaging mechanics via Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Objectives and Problem to Solve

A consumer receives an `order.created` message, finds the payload violates the schema, and calls `basic.reject(tag, false)`. If the source queue has no dead-letter configuration or the broker fails to route the rejected message, the data can be discarded without operations having a copy to inspect. RabbitMQ provides a **Dead Letter Exchange (DLX)** to republish dead messages from a **source queue** to another exchange, typically bound to a **Dead Letter Queue (DLQ)**.

The central question of this lesson: **Should DLX be specified via a RabbitMQ policy or via optional arguments when declaring the queue? Where must configuration live so failed messages actually reach the DLQ?**

After this lesson, you will be able to:

1. Distinguish **source queue**, **DLX (exchange)**, **DLQ (queue)**, routing key, and binding.
2. State the causes of dead-lettering: consumer reject/NACK without requeue; message TTL expiration; queue length overflow; and quorum delivery limit.
3. Configure `dead-letter-exchange` / `dead-letter-routing-key` using a RabbitMQ **policy**, with proper regex, priority, and vhost.
4. Configure `x-dead-letter-exchange` / `x-dead-letter-routing-key` using **optional queue arguments** in Java Client or Spring AMQP.
5. Explain **precedence: client x-arguments beat regular policies** when both set a DLX key, and why hardcoding is hard to change once a queue exists.
6. Verify **configure/read/write** permissions, exchanges, and bindings **in the same vhost**, avoiding missing DLX, unroutable dead letters, and loops.
7. Distinguish message TTL (`message-ttl`, `x-message-ttl`, `expiration`) from queue TTL (`expires`, `x-expires`).
8. Read `x-death` and first/last death headers to trace error origins.
9. Understand default dead-letter reliability and the prerequisites to enable **at-least-once dead-lettering** on quorum source queues.
10. Practice with Java 17, Spring AMQP, Management UI/CLI/HTTP API; observe the DLQ after reject and TTL, then choose a safe deployment policy.

**Lab acceptance criteria:** create one direct DLX, one DLQ, and three independent source queues: a queue receiving DLX via policy; a queue receiving DLX via x-arguments; and a queue receiving TTL+DLX via policy. Publish messages with event IDs, reject without requeue or wait for message TTL to expire. Read messages from the DLQ and verify `x-death.reason` is `rejected` or `expired`. Never delete or purge production queues.

> **Principle:** A DLX is an **exchange**, not a special queue type; RabbitMQ does not automatically create a DLQ or binding merely because you set `dead-letter-exchange`. To prevent message loss, complete the full topology, permissions, monitoring, and DLQ handling process.

## 2. Dead-Letter Flow Diagram

```mermaid
flowchart LR
    P["Publisher"] -->|"orders.created"| E{"business.events"}
    E --> Q[("orders.work.q\nsource queue")]
    Q -->|"delivery"| C["Consumer"]
    C -->|"basic.reject(tag,false)"| Q
    Q -->|"dead-letter republish\nroutingKey=failed"| X{"orders.dlx\ndirect exchange"}
    X -->|"binding failed"| D[("orders.dead.q\nDLQ")]
    D -->|"manual inspect / controlled redrive"| O["Operator or DLQ worker"]
```

1. The publisher sends to a business exchange, and the message routes to the source queue.
2. The consumer receives the delivery under an acknowledgement mode; when unprocessable, it decides to ACK, retry, or reject.
3. On a dead-letter condition, the **source queue** republishes via the configured DLX.
4. **The DLX routes using the routing key**, bindings, and exchange type so the message enters the target queue.
5. The target DLQ is a standard queue requiring its own lifecycle, retention, alerts, permissions, and consumer/redrive procedure.

| Term | Definition | What Needs Configuring? |
|---|---|---|
| Source queue | Queue where messages are consumed and may die. | DLX policy/arguments; TTL, queue limits, or consumer ACK handling. |
| DLX | Exchange used when the broker republishes dead messages. | Declare exchange, type/durability, and matching vhost. |
| DLQ | Queue receiving messages after DLX routing. | Declare target, bind to DLX; retention and monitoring. |
| Dead-letter routing key | Key used when republishing to the DLX. | Optional in policy/argument; if omitted, uses original routing key(s). |
| Retry queue | Queue used to delay retries (not necessarily the final DLQ). | TTL + DLX back to source or native delayed retry depending on queue type. |
| Publisher outbox | Stores events not yet confirmed by the broker. | Application component, not automatically replaced by a DLX. |

### 2.1 DLX Is Attached to the Source Queue, Not the DLQ

```mermaid
flowchart TB
    S[("SOURCE queue\npolicy: dead-letter-exchange=orders.dlx")] -->|"dead-letter"| X{"orders.dlx"}
    X -->|"binding failed"| D[("DLQ\norders.dead.q")]
```

**Correct:** the policy/x-arguments live on the **source queue**. **Wrong:** declaring a queue named `orders.dead.q` and expecting every rejected message across the vhost to route there automatically. RabbitMQ cannot know which DLQ you want without source configuration and target bindings.

## 3. Which Events Trigger Dead Letters?

| Trigger | AMQP / Condition | Common `x-death.reason` | Explanation |
|---|---|---|---|
| Reject without requeue | `channel.basicReject(tag, false)` | `rejected` | Source queue forwards message via DLX if configured. |
| NACK without requeue | `channel.basicNack(tag, false, false)` | `rejected` | The two `false` args are `multiple` and `requeue`. |
| **Message** expiration | `message-ttl`/`x-message-ttl`/`expiration` | `expired` | Message with TTL expired while queued. |
| Evicted by length limit | `max-length`, `max-length-bytes`, and matching overflow | `maxlen` | Message evicted/dead-lettered per queue type policy. |
| Exceeded quorum delivery limit | `delivery-limit` on a quorum queue | `delivery_limit` | Repeated failed deliveries exceeded the cap. |

**Actions that do NOT automatically trigger DLX:**

- `basicAck(tag,false)`: ACKed, so it leaves the queue normally.
- `basicNack(tag,false,true)`: **requeued**, not immediately dead-lettered.
- Publisher sends to a nonexistent exchange: the channel can close with `404 NOT_FOUND` before the message ever reaches a source queue.
- Publisher sends to an exchange with no matching binding: no source queue exists to dead-letter; use `mandatory/basic.return` or an alternate exchange.
- **Queue** hits its `expires`/`x-expires` lease and is deleted: RabbitMQ **does not dead-letter** messages remaining inside.
- `queue.purge`: deletes Ready messages, **not** a dead-letter trigger.
- Consumer drops connection while unacked: the broker normally requeues the delivery rather than moving it straight to a DLQ (unless separate rules apply later).

### 3.1 Choosing ACK, NACK, or DLQ

```mermaid
flowchart TD
    A["Receive delivery\nmanual ack"] --> B{"How to handle?"}
    B -->|"COMMIT succeeded"| K["basicAck(tag,false)"]
    B -->|"Transient, needs retry"| R["Retry with backoff\nor basicNack(...,true)"]
    B -->|"Permanent / invalid"| N["basicReject(tag,false)"]
    N --> X{"Source has DLX\nand DLX routes to DLQ?"}
    X -->|"Yes"| D[("DLQ")]
    X -->|"No"| L["Message may be lost"]
```

**Note:** looping `basicNack(...,requeue=true)` when the DB is down can trigger a redelivery storm. A DLX does not automatically add delay, retry limits, or fix payload errors; you must design retries, alerts, and quarantine.

## 4. Policy or Optional Arguments?

| Criterion | **RabbitMQ Policy** | **Optional Queue Arguments** |
|---|---|---|
| Keys | `dead-letter-exchange`, `dead-letter-routing-key` | `x-dead-letter-exchange`, `x-dead-letter-routing-key` |
| Location | Server-side RabbitMQ policy in a vhost, applied by pattern. | AMQP `queue.declare` in client/Java/Spring. |
| Changing on an existing queue | Can update policy dynamically. | Hardcoded args may require creating a new queue / migration to change. |
| Scope | Multiple queues by regex, `--apply-to queues`. | Configured per individual queue declaration. |
| Management | Admin CLI/UI/HTTP API, ideal for IaC/operational rollout. | Tied to application releases, hard to adjust in emergencies. |
| When both set the same DLX key | **Loses to client x-argument**. | **Beats regular policy**. |
| Risks | Overly broad regex, wrong vhost, other policy priority. | Redeclaring inequivalent arguments → `406 PRECONDITION_FAILED`. |
| When to choose | Production, many queues, routing tuned operationally. | Labs, fixed topologies, declaring brand-new queues. |

RabbitMQ documentation recommends preferring **policies** over hardcoded x-arguments for DLX. Remember **only one regular policy is chosen** per queue at a time: never put TTL in one policy and DLX in another matching the same pattern expecting RabbitMQ to merge all definitions.

### 4.1 Key Namespace Rule

**Correct when setting a policy:**

```json
{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}
```

**Correct when declaring a queue:**

```java
Map<String, Object> args = Map.of(
    "x-dead-letter-exchange", "lab.dlx.006.exchange",
    "x-dead-letter-routing-key", "failed"
);
```

Never add an `x-` prefix to **policy keys**, or omit the `x-` prefix in **optional queue arguments**.

## 5. Configuring DLX via Policy

### 5.1 Topology for the Lab Section

```text
RabbitMQ test vhost: /
DLX: lab.dlx.006.exchange             (direct, durable)
Binding key: failed
DLQ: lab.dlx.006.dead.q               (durable)
Source 1: lab.dlx.006.policy.q         (DLX via policy)
Source 2: lab.dlx.006.arguments.q      (DLX via x-arguments)
Source 3: lab.dlx.006.ttl.q            (TTL and DLX via policy)
```

First create the **DLX, target queue, and binding**, then the source queues, and finally apply policies. RabbitMQ allows a queue to reference a DLX that **does not yet exist** at declaration time, yet if the DLX is still missing **at dead-letter time**, messages can be lost.

### 5.2 Policy Assigning DLX + Routing Key to Source

On a RabbitMQ node where you have admin access to the **test vhost**, run in Bash:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-source \
  '^lab\.dlx\.006\.policy\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5
```

- `-p /`: vhost `/`; adjust when deploying to another vhost.
- `lab-dlx-006-source`: dedicated lab policy name.
- Regex `^lab\.dlx\.006\.policy\.q$` matches **only that one source queue**, leaving other queues untouched.
- `dead-letter-exchange` is an **exchange name in the same vhost**, not a queue name.
- `dead-letter-routing-key=failed` must match the target DLQ's binding.
- `--priority 5` is the **regular policy priority**, not message priority.
- `--apply-to queues`: restricts the policy to queues (not exchanges).

**This only sets the policy.** It does not declare `lab.dlx.006.exchange`, create the DLQ, or create the binding; provision the topology beforehand.

### 5.3 Policy Combining Message TTL and DLX

```bash
rabbitmqctl set_policy -p / lab-dlx-006-ttl \
  '^lab\.dlx\.006\.ttl\.q$' \
  '{"message-ttl":2000,"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5
```

TTL `2000` is in **milliseconds**. When a message sits unconsumed past its lifetime in the queue, it is dead-lettered. Actual observed arrival can lag past 2,000 ms due to TTL scanning, scheduling, and queue type.

Place **both TTL and DLX in the single selected policy** rather than using two regular policies with overlapping regexes where only half the config takes effect.

### 5.4 PowerShell

PowerShell 5.1 JSON quoting differs from Bash. To avoid line-continuation pitfalls, keep each command on a single line:

```powershell
rabbitmqctl.bat set_policy -p / lab-dlx-006-source '^lab\.dlx\.006\.policy\.q$' "{""dead-letter-exchange"":""lab.dlx.006.exchange"",""dead-letter-routing-key"":""failed""}" --apply-to queues --priority 5

rabbitmqctl.bat set_policy -p / lab-dlx-006-ttl '^lab\.dlx\.006\.ttl\.q$' "{""message-ttl"":2000,""dead-letter-exchange"":""lab.dlx.006.exchange"",""dead-letter-routing-key"":""failed""}" --apply-to queues --priority 5
```

If the CLI is unavailable locally, use Management UI / HTTP API with granted credentials. **Never** run commands on a production vhost just to test the lesson.

### 5.5 Inspecting Policies and Verifying Effectiveness

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /
rabbitmqctl list_queues -p / \
  name type arguments policy operator_policy \
  messages_ready messages_unacknowledged consumers
```

In Management UI → **Admin → Policies**, inspect the pattern, definition, and policy priority. Under **Queues and Streams → source queue**, check current policy and arguments. If the policy is not applied, verify vhost, regex, regular policy priority, and hardcoded x-arguments.

### 5.6 Updating and Rolling Back a Policy

Suppose operations wants to change the binding from `failed` to `failed.v2`:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-source \
  '^lab\.dlx\.006\.policy\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed.v2"}' \
  --apply-to queues --priority 5
```

**Create the `failed.v2` binding first.** Without the binding, at-most-once dead-lettering can lose messages. The new policy governs **dead-letter events after it takes effect**; it does not automatically migrate messages from the old DLQ to the new one.

Only when finishing the lab and allowed to clean up lab policies:

```bash
rabbitmqctl clear_policy -p / lab-dlx-006-source
rabbitmqctl clear_policy -p / lab-dlx-006-ttl
```

Clearing a policy **does not** delete the DLX, queues, bindings, or already-forwarded messages. If unprocessed messages remain, keep the topology until reconciled.

## 6. Configuring DLX via Queue Optional Arguments

Java Client lets you pass x-arguments in `queueDeclare`:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import java.util.Map;

// Provision DLX, DLQ, and binding first:
channel.exchangeDeclare(
    "lab.dlx.006.exchange", BuiltinExchangeType.DIRECT, true);
channel.queueDeclare(
    "lab.dlx.006.dead.q", true, false, false, null);
channel.queueBind(
    "lab.dlx.006.dead.q", "lab.dlx.006.exchange", "failed");

// Arguments go on the SOURCE, not the target DLQ:
Map<String, Object> args = Map.of(
    "x-queue-type", "classic",
    "x-dead-letter-exchange", "lab.dlx.006.exchange",
    "x-dead-letter-routing-key", "failed"
);
channel.queueDeclare(
    "lab.dlx.006.arguments.q",
    true, false, false, args);
```

### 6.1 Omitting an Explicit Dead-Letter Routing Key

When `x-dead-letter-exchange` is set without `x-dead-letter-routing-key`, RabbitMQ uses the **original routing key(s)** when republishing. With a direct DLX bound only on `failed`, a message originally published with key `orders.created` **will not reach the DLQ**.

Thus a "DLX name only" config can work with topic/fanout exchanges or topologies bound by original keys, yet **does not** work with a lab direct exchange bound solely to `failed`.

### 6.2 Hardcoding Can Cause `406 PRECONDITION_FAILED`

If a queue was declared with `x-dead-letter-routing-key=failed`, and a later app release redeclares the same queue with `failed.v2`, the broker can treat the arguments as **inequivalent** and close the channel with `406`. Never delete a queue holding live orders to fix this. Use policies from the outset if dynamic DLX changes are needed, or plan a controlled new-queue cutover.

### 6.3 Source Queue vs. DLQ

```mermaid
flowchart LR
    S[("arguments.q\nx-dead-letter-exchange=lab.dlx.006.exchange")] -->|"dead-letter"| X{"lab.dlx.006.exchange"}
    X -->|"binding failed"| D[("dead.q\nneeds no x-dead-letter-exchange")]
```

A DLQ **does not need `x-dead-letter-exchange` to receive** messages. If you do configure a DLX on a DLQ, verify there are no loops, clear stop conditions, and a retry budget.

## 7. Precedence, Policy Priority, and Operator Policies

### 7.1 Client Arguments Beat Regular Policies

Suppose the source queue has:

```java
Map<String,Object> args = Map.of(
    "x-dead-letter-exchange", "lab.dlx.006.exchange.A",
    "x-dead-letter-routing-key", "failed.a"
);
```

and a regular policy sets:

```json
{
  "dead-letter-exchange": "lab.dlx.006.exchange.B",
  "dead-letter-routing-key": "failed.b"
}
```

**DLX A and routing key `failed.a` take precedence over B/`failed.b`** because they were hardcoded in client arguments. Updating the regular policy cannot override those keys.

If only one key was hardcoded (e.g., exchange A), the other key can still come from the policy (e.g., routing key `failed`). Inspect **effective configuration per key** rather than checking only the policy name.

### 7.2 Only One Regular Policy Is Selected

If a TTL policy and a DLX policy both match a queue with different priorities, normally only the highest-priority policy applies to the queue. To apply both TTL and DLX, combine their definitions into **one policy** or use non-overlapping patterns.

`--priority` on `set_policy` has nothing to do with AMQP message priority; it solely tells RabbitMQ which policy wins when multiple regular policies match.

### 7.3 Operator Policies and Numeric Guardrails

Operator policies can enforce resource guardrails on supported keys (typically numeric TTL/queue length). When a numeric key is capped by an operator policy, the smaller value usually takes effect per guardrail rules. **Do not assume** every string key—especially DLX exchange names—can be overridden by an operator policy the same way numeric keys are. Check the supported policy keys for your RabbitMQ version and queue type.

**Recommendation:** if operations needs to change the DLX, never hardcode `x-dead-letter-*` in the application.

## 8. Vhost, Permissions, Routing, and Silent Failures

### 8.1 DLX Is Always in the Same Vhost

`dead-letter-exchange` is an **exchange name within the same virtual host** as the source queue, not a URL, filesystem path, or queue name in another vhost. Cross-vhost or cross-cluster forwarding requires a dedicated bridge/relay, Federation, or Shovel.

### 8.2 Permissions When Declaring a Source With DLX

At queue declaration time, RabbitMQ requires (in addition to configure permission on the source):

- **read** on the source queue;
- **write** on the dead-letter exchange.

Creating exchanges, queues, target bindings, and calling Management API endpoints require their own permissions. If a principal lacks proper permissions, never "fix" it in production by granting wildcard `.*` to every user.

### 8.3 Missing Exchanges, Bindings, and Targets

| Symptom | Why Does It Happen? | Resolution |
|---|---|---|
| Consumer rejects yet DLQ stays empty | Source has no DLX, policy doesn't match, or x-args override it. | Inspect effective source policy/arguments. |
| DLX exchange does not exist at dead-letter time | At-most-once dead-lettering can lose messages. | Pre-provision DLX; check vhost/name. |
| DLX exists yet no binding matches | Message is unroutable after dead-letter republish. | Bind DLQ with the right key or adjust routing rules. |
| Original routing key differs from `failed` | No explicit dead-letter key set while direct DLX binds `failed`. | Set `dead-letter-routing-key` or bind the original key. |
| Target queue full / rejects publish | Dead-letter republish is rejected by target. | Monitor DLQ capacity; consider quorum at-least-once. |
| DLQ consumer already processed and ACKed | DLQ Ready=0 doesn't mean no dead letters occurred. | Check consumer logs, metrics, and event IDs. |
| Policy created in wrong vhost | Queues in another vhost do not receive the policy. | Verify `-p`, regex, and object names. |
| Source x-arguments beat policy | Changing policy does not change DLX. | Use a new queue / migration to drop hardcoding. |
| Permission error | Missing configure/read/write or admin rights. | Apply least-privilege permissions and test declarations. |

### 8.4 Dead-Letter Loops

If a DLX sends messages back to a queue that already dead-lettered them with no stop condition, the system can loop. RabbitMQ detects dead-letter cycles and may drop messages when **there are no rejections throughout the cycle**; however, never rely on this mechanism as a retry budget.

**Separate retries** (transient errors, with delay/backoff and caps) from **quarantine** (permanent errors, held in DLQ until manual remediation). In particular, if a quorum source queue supports native delayed retry on your broker version, consider it over building complex TTL+DLX loops.

## 9. TTL and DLX: Distinguishing Message Expiration From Queue Expiration

### 9.1 Message TTL via Policy

```bash
rabbitmqctl set_policy -p / lab-dlx-006-ttl \
  '^lab\.dlx\.006\.ttl\.q$' \
  '{"message-ttl":2000,"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues
```

`message-ttl` is in **milliseconds** and sets the maximum time a message may sit in the queue awaiting delivery. On the lab queue with one message at the head and no consumer, after roughly 2 seconds it can dead-letter with `x-death.reason=expired`.

**Do not** expect dead-lettering at millisecond 2,000 sharp; queue scanning depends on semantics/implementation and Management metrics update periodically.

### 9.2 Message TTL via x-Argument

```java
Map<String, Object> args = Map.of(
    "x-message-ttl", 2000,
    "x-dead-letter-exchange", "lab.dlx.006.exchange",
    "x-dead-letter-routing-key", "failed"
);
channel.queueDeclare(
    "lab.dlx.006.ttl-argument-example.q",
    true, false, false, args);
```

This is a **separate illustrative queue**, not the `ttl.q` in the main lab. Hardcoded TTL shares the same lifecycle drawbacks as hardcoded DLX arguments; prefer policies when TTL needs dynamic adjustment across queues.

### 9.3 Per-Message Expiration From Publisher

```java
AMQP.BasicProperties p = new AMQP.BasicProperties.Builder()
    .messageId("evt-expire-001")
    .deliveryMode(2)
    .expiration("1500") // millisecond numeric string
    .build();
```

If the queue has a 2,000 ms TTL while the message has `expiration="1500"`, RabbitMQ enforces the **lower effective threshold**. `expiration` is a millisecond numeric string, **not an ISO timestamp**.

**A single message published to two queues** can expire in queue A yet remain in queue B (because each queue has its own TTL). Dead-lettering in A does not remove B's copy.

### 9.4 `expires`/`x-expires` Is Queue TTL, Not Message TTL

```bash
# Example on a separate lab TEMPORARY QUEUE; DO NOT use as retry delay:
rabbitmqctl set_policy -p / lab-dlx-006-unused-lease \
  '^lab\.dlx\.006\.temporary\.q$' \
  '{"expires":60000}' --apply-to queues
```

When a queue goes unused for `expires` and is deleted, messages remaining inside **are not automatically dead-lettered**. Never confuse this with `message-ttl`: message TTL is a dead-letter trigger; queue TTL is **not**.

### 9.5 Retroactive TTL and Messages Behind the Head

When a new TTL is applied to a queue already holding messages, some may already be past TTL; the broker marks them expired per queue-type semantics and removes/dead-letters them under appropriate scan conditions. Specifically with per-message TTL, an expired message sitting behind an unexpired message may **not be cleaned up immediately**, even though it will never be delivered to consumers past expiry.

In RabbitMQ 4.3+, quorum queues have per-priority expiration handling; classic priority queues have different expired-message cleanup behavior. Never judge a TTL policy broken from a single snapshot of Ready count.

## 10. Dead-Letter Metadata: `x-death`, Reasons, and History

RabbitMQ adds dead-letter metadata to the message. In AMQP 0-9-1, `x-death` holds an array of entries; entries are compacted per **(queue, reason)** pair so history does not grow unboundedly. The most recent/updated entry usually appears first.

Condensed example when a consumer rejects `evt-bad-001` from source `lab.dlx.006.policy.q`:

```text
messageId: evt-bad-001
headers:
  x-first-death-queue: lab.dlx.006.policy.q
  x-first-death-reason: rejected
  x-first-death-exchange: ""
  x-last-death-queue: lab.dlx.006.policy.q
  x-last-death-reason: rejected
  x-last-death-exchange: ""
  x-death:
    - queue: lab.dlx.006.policy.q
      reason: rejected
      count: 1
      exchange: ""
      routing-keys: [lab.dlx.006.policy.q]
```

This is an **explanatory view** from a message published via the default exchange, not an exact RabbitMQ Java Client JSON API payload. In Java, `getProps().getHeaders().get("x-death")` returns AMQP table/list objects; you can print `toString()` to inspect or parse per library/version.

### 10.1 Fields Worth Reading

| Field | Meaning |
|---|---|
| `queue` in `x-death` | Source queue where dead-lettering occurred. |
| `reason` | `rejected`, `expired`, `maxlen`, `delivery_limit`. |
| `count` | Number of dead-letterings compacted for this `queue + reason` pair. |
| `exchange` | Exchange of the publish prior to dead-lettering for that entry. |
| `routing-keys` | Routing keys prior to dead-lettering for that entry. |
| `original-expiration` (if present) | Original message TTL property prior to that dead-lettering. |
| `x-first-death-*` | Details of the first death; unchanged by later deaths. |
| `x-last-death-*` | Details of the most recent death where supported. |

**Note:** the broker can strip the AMQP `expiration` property on dead-lettering to avoid immediate expiration across subsequent target queues. So when `expiration` is absent on the DLQ copy, check `x-death.original-expiration` and source queue TTL policies.

### 10.2 What Cannot Be Inferred From `x-death` Alone

- Do not treat `x-death.count` as how many times a consumer attempted processing in every case. Immediate requeueing via `basicNack(...,true)` does not create an `x-death` entry.
- Do not use `x-death` as a business ID. Publisher retries can create **two independent messages** with the same event ID and separate histories.
- Do not take one `x-death.reason` from source A and assume every queue experienced the same cause.
- Do not treat existing `x-death` headers as proof an operator approved replay.
- When redriving, keep `eventId` and validate event meaning, schema version, and **application** attempt count to avoid duplicate effects or hot loops.

### 10.3 Why Store Error Context and Bodies Separately?

RabbitMQ DLX explains **how a message left the source queue**, but does not store Java stack traces, DB exceptions, schema validation details, downstream request IDs, or operator decisions. Consumers should record **sanitized error metadata** via tracing/logs or a dedicated business structure, avoiding keeping PII/secrets long-term in DLQs.

For example, when a consumer rejects invalid JSON schema, `reason=rejected` does not say which field was missing; you need application logs or structured errors correlated by `eventId`, not headers alone.

## 11. Dead-Lettering Reliability and Quorum Queues

### 11.1 Default DLX Has No Atomic Transaction Between Two Queues

According to RabbitMQ documentation, dead-lettering normally republishes **without internal publisher confirms**; the source can discard the message before the target queue proves receipt. If the DLX exchange does not exist, the target queue lacks a binding, a quorum target lost majority, or the target queue is full and rejects, messages can be lost in transit.

Therefore:

- DLX **does not guarantee end-to-end exactly-once**.
- A durable source queue + persistent messages **are not enough** to guarantee the DLQ received the message.
- Valid exchange names and bindings are **necessary prerequisites**, not replacements for monitoring and transfer safeguards.
- A publisher confirm ACK on the initial publish **is not** confirmation of future dead-letter transfer.

### 11.2 Quorum Source Has `at-least-once` Dead-Lettering When Properly Configured

Quorum queues support a safer dead-letter strategy in which an internal dead-letter worker retains the message on the source until target queues confirm receipt (internal publisher confirms).

Illustrative policy on a separate **quorum source queue**:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-quorum \
  '^lab\.dlx\.006\.quorum\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed","dead-letter-strategy":"at-least-once","overflow":"reject-publish","max-length":10000}' \
  --apply-to quorum_queues
```

Prerequisites per RabbitMQ documentation:

1. **Source is a quorum queue** (not classic).
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`; **`drop-head` is incompatible** and can fall back to at-most-once.
4. Valid `dead-letter-exchange`, routing/bindings, and target queue able to confirm.
5. The `stream_queue` feature flag must be enabled on versions requiring it; verify RabbitMQ version and feature flags beforehand.
6. `max-length` or `max-length-bytes` recommended to cap retained dead letters when targets are unavailable.

**Note:** CLI `--apply-to quorum_queues` must be supported by your broker version; otherwise consult your version's policy CLI documentation before applying.

### 11.3 Why Doesn't At-Least-Once Mean Exactly-Once?

The quorum source's internal worker keeps the message until targets confirm. If a transfer reached a target yet the confirmation was lost, the worker can **republish**, creating duplicates in the DLQ. DLQ consumers need **idempotency** and events with stable `eventId`.

If a source DLX routes to **multiple target queues**, one target losing quorum or rejecting keeps the message pending longer; RabbitMQ can retry and another target that already received it may see duplicates.

### 11.4 Risk of Changing Strategy or Overflow While Pending

Switching `dead-letter-strategy` from `at-least-once` to `at-most-once`, or indirectly changing `overflow` from `reject-publish` to `drop-head` while dead-letter messages await target confirmation, **can delete retained messages**. That is a **data-integrity-impacting change** requiring a change/rollback plan and backlog check first.

### 11.5 DLQ Still Needs Capacity and Retention

At-least-once transfer retains messages in the source, counting against quorum queue resource limits and consuming CPU/RAM/disk; if the target is full/down, the source can block on dead-letter backlogs. Never put an overly low `reject-publish` limit on the DLQ without alerts and capacity planning.

**Quorum queues also do not support `reject-publish-dlx` overflow**; do not confuse it with `dead-letter-strategy=at-least-once`. The two serve different purposes.

### 11.6 Dead-Letter Cycles vs. Native Delayed Retry

A classic familiar pattern:

```mermaid
flowchart LR
    S[("source work queue")] -->|"reject requeue=false"| X{"retry DLX"}
    X --> R[("retry delay queue\nmessage-ttl=5000")]
    R -->|"expired"| RX{"return DLX"}
    RX --> S
```

This illustrates the pattern, yet requires **retry budgets, idempotency, a terminal DLQ**, and avoiding infinite cycles. On quorum versions supporting **native delayed retry**, that is often simpler and safer than TTL+DLX loops when applicable. Do not build a retry loop directly into the basic DLX lab — the lab here focuses on policy vs. x-arguments configuration and observing death reasons.

## 12. Lab Architecture: Three Source Queues, One DLQ

The Java program below creates:

```mermaid
flowchart TB
    P["Java publisher\npublisher confirms"] --> A[("lab.dlx.006.policy.q\nDLX via regular policy")]
    P --> B[("lab.dlx.006.arguments.q\nDLX via x-arguments")]
    P --> T[("lab.dlx.006.ttl.q\nmessage-ttl + DLX via policy")]
    A -->|"reject=false"| X{"lab.dlx.006.exchange\ndirect"}
    B -->|"reject=false"| X
    T -->|"expired"| X
    X -->|"key=failed"| D[("lab.dlx.006.dead.q\nDLQ")]
    D --> O["Read-and-ACK lab\nx-death inspection"]
```

| Queue | DLX Configuration | Lab Trigger | Result |
|---|---|---|---|
| `policy.q` | Policy `lab-dlx-006-source` | `basicReject(tag,false)` | Enters DLQ, `reason=rejected`. |
| `arguments.q` | Queue arguments `x-dead-letter-*` | `basicReject(tag,false)` | Enters DLQ, `reason=rejected`. |
| `ttl.q` | Policy `lab-dlx-006-ttl` with 2,000 ms TTL + DLX | No consumer, wait for TTL | Enters DLQ, `reason=expired`. |
| `dead.q` | Standard queue bound to DLX | Receives dead letters | Can hold copies from all three sources. |

**Lab safety rule:** never use production queues, and never purge/delete shared resources. If re-running while sources or DLQ still hold messages from a prior round, absolute counts will differ; check **message IDs and increments** instead of expecting the DLQ count to be exactly 1.

## 13. Java 17/Maven Lab: Topology and Publisher

### 13.1 Prerequisites

- RabbitMQ AMQP listener running on `127.0.0.1:5672` or a test broker you own.
- Java 17+, Maven 3.9+; RabbitMQ user with configure/read/write permissions on the test vhost.
- Admin privileges to run `set_policy` in the lab vhost.
- No other consumers reading `lab.dlx.006.*` during testing.
- Management Plugin (typically port `15672`) if inspecting via UI/HTTP API.
- Synthetic event IDs only; no real PII, credentials, or payment data.

If testing on a shared broker, use a **dedicated test vhost** and avoid altering teammates' queue policies. Lab sources are **classic durable queues** for easy reproducibility; do not use this lab to simulate default quorum at-least-once behavior.

### 13.2 Project Structure

```text
rabbitmq-dlx-config-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── DlxPolicyLab.java
```

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-dlx-config-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Dependency versions are illustrative for API syntax. Real projects use dependency management/BOMs and verify security compatibility with the deployed broker. This lab does not execute a live build inside the authored module.

### 13.3 Program Command Set

| Mode | Action |
|---|---|
| `setup` | Declares DLX, DLQ, binding, and three source queues; does not set policies itself since policies are an admin task. |
| `send <alias> <eventId>` | Publishes a synthetic JSON message to the source queue and awaits publisher confirm. |
| `send-expire policy <eventId>` | Sends to the policy queue with `expiration="1500"`; demonstrates per-message TTL. |
| `reject <policy\|arguments>` | Fetches one delivery manually and calls `basicReject(tag,false)`. |
| `requeue <policy\|arguments>` | Fetches one delivery and calls `basicNack(tag,false,true)`; does **not** dead-letter immediately. |
| `inspect` | Passive-declares source/DLQ, prints Ready and consumer subscription counts. |
| `read-dlq` | Fetches **one** DLQ message, prints body/`x-death`, and ACKs; **removes the delivery**. |

**Required setup order:** run Java `setup` first; run CLI policies `lab-dlx-006-source` and `lab-dlx-006-ttl` afterward; **verify policies are effective**; only then run publish/reject/TTL. Never use `send` to "test" before bindings and policies are in place.

### 13.4 Java Code Part 1 — Class Declaration and Topology

Save the three Java code blocks in Sections 13.4–13.6 **sequentially into one file** `src/main/java/demo/DlxPolicyLab.java`. The first block opens the class; the last block closes it.

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DlxPolicyLab {

    private static final String PREFIX = "lab.dlx.006.";
    private static final String DLX = PREFIX + "exchange";
    private static final String DLQ = PREFIX + "dead.q";
    private static final String DEAD_KEY = "failed";

    private static final String POLICY = PREFIX + "policy.q";
    private static final String ARGUMENTS = PREFIX + "arguments.q";
    private static final String TTL = PREFIX + "ttl.q";

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);

        // Lab: open a fresh connection per run.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static String sourceName(String alias) {
        return switch (alias) {
            case "policy" -> POLICY;
            case "arguments" -> ARGUMENTS;
            case "ttl" -> TTL;
            default -> throw new IllegalArgumentException(
                    "Unknown source alias: " + alias);
        };
    }

    private static void setup(Channel channel)
            throws Exception {

        // Create target exchange and target queue first.
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(
                DLQ, true, false, false, null);
        channel.queueBind(DLQ, DLX, DEAD_KEY);

        // Source 1: NO x-dead-letter-*
        // so a regular policy can supply the DLX.
        channel.queueDeclare(
                POLICY, true, false, false,
                Map.of("x-queue-type", "classic"));

        // Source 2: DLX HARD-CODED in queue arguments.
        channel.queueDeclare(
                ARGUMENTS, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-dead-letter-exchange", DLX,
                        "x-dead-letter-routing-key", DEAD_KEY
                ));

        // Source 3: DO NOT hardcode DLX or TTL;
        // policy lab-dlx-006-ttl supplies both.
        channel.queueDeclare(
                TTL, true, false, false,
                Map.of("x-queue-type", "classic"));

        System.out.println(
                "Declared DLX, DLQ, binding and source queues.");
        System.out.println(
                "NEXT: set source/TTL policies via rabbitmqctl.");
    }

    private static void validateEventId(String eventId) {
        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    "Event ID must be 1..100 safe chars");
        }
    }

    private static AMQP.BasicProperties properties(
            String eventId, String expiration) {

        AMQP.BasicProperties.Builder builder =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .deliveryMode(2)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .type("lab.dead-letter-test");

        if (expiration != null) {
            builder.expiration(expiration);
        }
        return builder.build();
    }

    private static String body(
            String alias, String eventId) {

        // Both alias and event ID are controlled and validated.
        return """
                {"eventId":"%s","kind":"dead-letter-test",
                 "sourceAlias":"%s"}
                """.formatted(eventId, alias).trim();
    }
```

**Why do `policy.q` and `ttl.q` omit `x-dead-letter-*`?** If you hardcode them at declaration time, subsequent policies cannot override them. This lesson explicitly separates the effects of **policies** and **arguments**.

### 13.5 Java Code Part 2 — Publisher Confirms and Consumer Reject

```java
    private static void publishOne(
            Connection connection,
            String alias,
            String eventId,
            boolean expirePerMessage)
            throws Exception {

        validateEventId(eventId);

        String queue = sourceName(alias);
        String expiration = expirePerMessage ? "1500" : null;

        try (Channel channel = connection.createChannel()) {
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);

            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN messageId="
                        + message.getProperties().getMessageId()
                        + " reason=" + message.getReplyText());
            });

            channel.basicPublish(
                    "", // default exchange
                    queue,
                    true, // mandatory
                    properties(eventId, expiration),
                    body(alias, eventId)
                            .getBytes(StandardCharsets.UTF_8));

            try {
                boolean ack = channel.waitForConfirms(5_000);

                if (!ack) {
                    System.out.println(
                            "PUBLISHER NACK; do not mark success.");
                } else if (returned.get()) {
                    System.out.println(
                            "UNROUTABLE; check queue name/vhost.");
                } else {
                    System.out.println(
                            "PUBLISH CONFIRMED eventId="
                            + eventId
                            + ", source=" + queue
                            + ", expiration=" + expiration);
                }

            } catch (TimeoutException unknown) {
                System.out.println(
                        "PUBLISH UNKNOWN (confirm timeout) "
                        + eventId
                        + "; do not assume broker lost it.");
            }
        }
    }

    private static void takeOne(
            Channel channel, String alias, boolean requeue)
            throws Exception {

        if (alias.equals("ttl")) {
            throw new IllegalArgumentException(
                    "Use policy or arguments alias "
                    + "for reject/requeue demo");
        }

        String queue = sourceName(alias);
        GetResponse delivery = channel.basicGet(queue, false);

        if (delivery == null) {
            System.out.println(
                    queue + ": no Ready message");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        String eventId = delivery.getProps().getMessageId();

        System.out.println(
                "Delivery eventId=" + eventId
                + ", tag=" + tag
                + ", redelivered="
                + delivery.getEnvelope().isRedeliver());

        if (requeue) {
            // Does not trigger DLX immediately: returns to source queue.
            channel.basicNack(tag, false, true);
            System.out.println(
                    "NACK requeue=true (no DLX now).");
        } else {
            // If source has a valid DLX, broker republishes to DLX.
            channel.basicReject(tag, false);
            System.out.println(
                    "REJECT requeue=false (expect DLQ).");
        }
    }

    private static void inspect(Channel channel)
            throws Exception {

        String[] names = {
                POLICY, ARGUMENTS, TTL, DLQ
        };

        for (String name : names) {
            AMQP.Queue.DeclareOk q =
                    channel.queueDeclarePassive(name);

            System.out.printf(
                    "%s Ready=%d Consumers=%d%n",
                    name,
                    q.getMessageCount(),
                    q.getConsumerCount());
        }

        System.out.println(
                "Ready is not Total. Check Management UI/CLI "
                + "for Unacked, policies, arguments and DLX.");
    }
```

**Signal meanings:**

- `confirm ACK` confirms the publish into the source; it **does not** prove the message later dead-lettered or reached the DLQ.
- `basic.return` only reports unroutable initial publishes when `mandatory=true`, **not** guarantees about internal DLX republishing.
- `basicReject(tag,false)` tells the broker **not to requeue**. The source queue applies its DLX/route from policy or arguments.
- `basicNack(tag,false,true)` only requeues; calling it repeatedly can cause a redelivery hot loop rather than backoff retry.
- `timeout` waiting for publisher confirm yields **UNKNOWN**; the lab just logs it. Production must persist the event ID/payload in a publisher outbox and retry safely.

### 13.6 Java Code Part 3 — Reading DLQ and Command-Line Entrypoint

```java
    private static void readOneDlq(Channel channel)
            throws Exception {

        // Side effect: ACKs and removes 1 message from the DLQ.
        GetResponse delivery = channel.basicGet(DLQ, false);

        if (delivery == null) {
            System.out.println("DLQ has no Ready message");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        AMQP.BasicProperties props = delivery.getProps();

        String body = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

        System.out.println("DLQ messageId=" + props.getMessageId());
        System.out.println("DLQ body=" + body);

        Map<String, Object> headers = props.getHeaders();
        if (headers != null) {
            System.out.println(
                    "x-death=" + headers.get("x-death"));
            System.out.println(
                    "x-first-death-queue="
                    + headers.get("x-first-death-queue"));
            System.out.println(
                    "x-first-death-reason="
                    + headers.get("x-first-death-reason"));
            System.out.println(
                    "x-last-death-reason="
                    + headers.get("x-last-death-reason"));
        }

        // ACK after printing info and inspecting manually.
        channel.basicAck(tag, false);
        System.out.println(
                "ACKed one LAB DLQ delivery (destructive).");
    }

    private static void usage() {
        System.out.println("""
                Usage:
                  DlxPolicyLab setup
                  DlxPolicyLab send policy|arguments|ttl <eventId>
                  DlxPolicyLab send-expire policy <eventId>
                  DlxPolicyLab reject policy|arguments
                  DlxPolicyLab requeue policy|arguments
                  DlxPolicyLab inspect
                  DlxPolicyLab read-dlq
                """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length < 1 || args.length > 3) {
            usage();
            return;
        }

        String mode = args[0];

        boolean isPublish =
                mode.equals("send")
                || mode.equals("send-expire");
        boolean isTake =
                mode.equals("reject")
                || mode.equals("requeue");

        if ((isPublish && args.length != 3)
                || (isTake && args.length != 2)
                || (!isPublish && !isTake && args.length != 1)) {
            usage();
            return;
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (mode) {
                case "setup" -> setup(channel);

                case "send" ->
                        publishOne(
                                connection, args[1], args[2], false);

                case "send-expire" -> {
                    if (!args[1].equals("policy")) {
                        throw new IllegalArgumentException(
                                "send-expire: policy only");
                    }
                    publishOne(
                            connection, args[1], args[2], true);
                }

                case "reject" ->
                        takeOne(channel, args[1], false);

                case "requeue" ->
                        takeOne(channel, args[1], true);

                case "inspect" -> inspect(channel);
                case "read-dlq" -> readOneDlq(channel);

                default -> usage();
            }
        }
    }
}
```

**Limitation:** the program does not create/administer policies from Java; hence `setup` must be followed by **`set_policy` commands**. It also lacks a business database, outbox/inbox, retry budget, or production DLQ worker. The goal is solely to verify topology, policy vs. queue arguments, and dead-letter headers.

## 14. Running the Lab and Expected Results

### 14.1 Connection Configuration

By default the program connects to `127.0.0.1:5672`, vhost `/`, user `guest`. RabbitMQ's `guest` user typically only connects over loopback. For a test environment:

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

In real systems, use a secrets manager, TLS, and least privilege. Never commit passwords into code or log raw messages containing customer data.

### 14.2 Set Up Topology Before Applying Policies

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=setup
```

Expected:

```text
Declared DLX, DLQ, binding and source queues.
NEXT: set source/TTL policies via rabbitmqctl.
```

Check Management UI: queues `policy.q`, `arguments.q`, `ttl.q`, and `dead.q` exist, and exchange `lab.dlx.006.exchange` has binding key `failed` to the DLQ.

### 14.3 Apply Exactly Two Policies

Run on the broker node in the **right test vhost**:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-source \
  '^lab\.dlx\.006\.policy\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5

rabbitmqctl set_policy -p / lab-dlx-006-ttl \
  '^lab\.dlx\.006\.ttl\.q$' \
  '{"message-ttl":2000,"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5
```

**Do not apply** a policy to `arguments.q`; that queue uses client x-arguments to prove declaration-level configuration. Never use pattern `.*` to apply DLX lazily across every queue.

### 14.4 Test A — Source DLX via Policy

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send policy evt-policy-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="reject policy"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=inspect
```

Expected (assuming the lab source starts empty, no competing consumers, and valid policy/binding):

```text
PUBLISH CONFIRMED eventId=evt-policy-001
REJECT requeue=false (expect DLQ)
lab.dlx.006.policy.q Ready=0
lab.dlx.006.dead.q Ready increments by 1
```

Open the DLQ and verify `x-death.reason=rejected` and `x-first-death-queue=lab.dlx.006.policy.q`.

### 14.5 Test B — Source DLX via x-Arguments

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send arguments evt-args-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="reject arguments"
```

`arguments.q` carries `x-dead-letter-exchange` and `x-dead-letter-routing-key` in queue arguments and **needs no regular DLX policy**. When rejected, the DLQ gains another message with `reason=rejected`. This proves both configuration approaches deliver to the DLQ when topology is valid.

### 14.6 Test C — Message TTL via Policy

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send ttl evt-ttl-001"

# After sending, wait past TTL=2000ms before inspecting:
sleep 3

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=inspect
```

On Windows PowerShell, replace `sleep 3` with `Start-Sleep -Seconds 3`.

With no other consumer and the message at the head, source `ttl.q` drops the expired message; the DLQ gains another message with `x-death.reason=expired`. To prove origin, inspect `x-first-death-queue=lab.dlx.006.ttl.q`.

### 14.7 Test D — Per-Message Expiration

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send-expire policy evt-per-message-001"

sleep 3

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=inspect
```

The message carries `expiration="1500"` while source `policy.q` gets its DLX from policy. After expiry, the DLQ increments; `x-death` can show `original-expiration`, while the original `expiration` property may be stripped by the broker upon dead-lettering.

### 14.8 Test E — Requeue Does Not Automatically Dead-Letter

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="send policy evt-requeue-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="requeue policy"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=inspect
```

The source queue keeps `Ready=1` after requeue; the DLQ **does not grow merely from `basicNack(...,true)`**. Then, if you want to finish the scenario via DLX:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args="reject policy"
```

The message dead-letters when rejected without requeue. **Never** build an infinite requeue loop on production queues.

### 14.9 Reading the DLQ: Has Side Effects

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.DlxPolicyLab \
  -Dexec.args=read-dlq
```

Each invocation **reads and ACKs one message** from the DLQ. If you ran Tests A/B/C/D earlier, the DLQ holds several messages; run repeatedly as needed, **only on lab queues**. Before running `read-dlq`, capture any numbers or UI screenshots you want, because ACKing removes the message from the queue.

Illustrative output:

```text
DLQ messageId=evt-policy-001
DLQ body={"eventId":"evt-policy-001", ...}
x-death=[{queue=lab.dlx.006.policy.q, reason=rejected, count=1, ...}]
x-first-death-queue=lab.dlx.006.policy.q
x-first-death-reason=rejected
ACKed one LAB DLQ delivery (destructive).
```

Actual output of AMQP table objects may format differently from this illustration; do not mechanically assert on the entire `toString()`. Verify `messageId`, source queue, and `reason`.

### 14.10 PowerShell Lab Commands

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=send policy evt-policy-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=reject policy"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=send arguments evt-args-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=reject arguments"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=send ttl evt-ttl-001"

Start-Sleep -Seconds 3

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=inspect"

mvn -q compile exec:java "-Dexec.mainClass=demo.DlxPolicyLab" "-Dexec.args=read-dlq"
```

### 14.11 Acceptance Table

| Scenario | Where Source DLX Comes From | Action | Source Afterward | Expected DLQ |
|---|---|---|---|---|
| A: policy | Policy `dead-letter-*` | `basicReject(false)` | Message removed | Message with `reason=rejected`. |
| B: arguments | `x-dead-letter-*` | `basicReject(false)` | Message removed | Message with `reason=rejected`. |
| C: queue TTL | Policy TTL + DLX | Wait 2 s TTL, no consumer | Message expired | Message with `reason=expired`. |
| D: per-message TTL | Policy DLX, message `expiration="1500"` | Wait 1.5 s TTL | Message expired | Message with `reason=expired`. |
| E: requeue | Policy DLX | `basicNack(...,true)` | Returns to Ready (unless redelivered) | No immediate increase. |

All results above assume policies are applied properly, no competing consumers exist, no other policies/operators conflict, and DLX/DLQ/bindings work. **Do not expect DLQ Ready to equal an exact absolute count** if multiple scenarios were run. Verify `messageId` and per-test increments.

## 15. Spring AMQP: Two Ways to Declare and Manual Acknowledgement

Spring AMQP can declare exchanges, bindings, and queues via `RabbitAdmin` / Spring Boot auto-declaration. **Policies should still be managed outside the application** when dynamic DLX changes are desired; Spring does not create a RabbitMQ policy simply from a `Queue` bean lacking DLX arguments.

### 15.1 Creating DLX, DLQ, and Two Source Queues in Spring

A **separate** configuration to avoid colliding with the Java lab's resources:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SpringDlxTopology {

    static final String DLX = "lab.dlx.006.spring.exchange";
    static final String DLQ = "lab.dlx.006.spring.dead.q";
    static final String POLICY_SOURCE =
            "lab.dlx.006.spring.policy.q";
    static final String ARG_SOURCE =
            "lab.dlx.006.spring.arguments.q";

    @Bean
    DirectExchange springDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue springDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding springDlqBinding(
            Queue springDlq,
            DirectExchange springDlx) {
        return BindingBuilder
                .bind(springDlq)
                .to(springDlx)
                .with("failed");
    }

    @Bean
    Queue springPolicySource() {
        // No x-dead-letter-*.
        // DLX is supplied by a server-side RabbitMQ policy.
        return QueueBuilder.durable(POLICY_SOURCE).build();
    }

    @Bean
    Queue springArgumentsSource() {
        // Use only when fixing DLX at declaration time.
        return QueueBuilder.durable(ARG_SOURCE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("failed")
                .build();
    }
}
```

**Spring configuration note:** if the broker already has `Queue` beans of the same name with different arguments or queue type, auto-redeclaration can cause the broker to close the channel with `406 PRECONDITION_FAILED`. Let infrastructure provisioning own names/arguments and control application startup order.

### 15.2 Applying Policy to the Spring Source Without DLX Arguments

In the lab vhost:

```bash
rabbitmqctl set_policy -p / lab-dlx-006-spring \
  '^lab\.dlx\.006\.spring\.policy\.q$' \
  '{"dead-letter-exchange":"lab.dlx.006.spring.exchange","dead-letter-routing-key":"failed"}' \
  --apply-to queues --priority 5
```

Spring's `springPolicySource()` has no hardcoded DLX, so the policy decides the DLX. Spring's `springArgumentsSource()` already has `x-dead-letter-*`, so a new regular policy will not override those values.

### 15.3 MANUAL Listener: ACK on Success, Reject on Bad Data

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class DlxListenerConfig {

    @Bean("manualDlxFactory")
    SimpleRabbitListenerContainerFactory manualDlxFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(5);
        return f;
    }
}

@Component
class DlxConsumer {

    private final TransactionalEventService service;

    DlxConsumer(TransactionalEventService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.dlx.006.spring.policy.q",
            containerFactory = "manualDlxFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Separate service; transaction/inbox must COMMIT
            // before returning successfully.
            service.processOnce(message.getBody());
            channel.basicAck(tag, false);

        } catch (IllegalArgumentException invalidPayload) {
            // Permanent contract error -> source DLX.
            channel.basicReject(tag, false);
        }
    }
}
```

`TransactionalEventService` is an application service with **no implementation included in this example**. Production must explicitly handle transient DB errors, timeouts, and HTTP side effects using a transactional inbox/idempotency. This snippet intentionally avoids NACKing with requeue on DB errors to stress that retries need backoff and policies; Spring container error handlers behave according to configuration and must be tested.

**Do not confuse:** Spring `AcknowledgeMode.AUTO` lets the container ACK **after the listener returns successfully** per config; Java Client `autoAck=true` means no-ack at the broker. Neither replaces durable business commits and consumer idempotency.

### 15.4 Spring Publisher and Confirms

`RabbitTemplate.send(...)` merely sends a message; it does not prove the broker confirmed it, that a DLX will apply, or that the DLQ received it. For critical workloads, enable correlated publisher confirms, returns, stable event IDs, and a transactional outbox.

Spring Boot YAML example:

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab-admin
    password: SECRET_ENV_PLACEHOLDER
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`SECRET_ENV_PLACEHOLDER` is a placeholder string; real applications pull passwords from environment variables or a secrets manager (e.g., `RABBITMQ_PASS`). Never commit credentials into source code. A publisher confirm ACK for a message entering the **source** is not proof that a dead message was forwarded through the **DLX**; those are two distinct stages.

## 16. Inspecting via Management UI, CLI, and HTTP API

### 16.1 Management UI

Open **Queues and Streams** in the RabbitMQ Management UI, choose the right vhost, and inspect the source queues and DLQ in turn:

| What to Observe | Meaning |
|---|---|
| Source queue arguments | `arguments.q` has `x-dead-letter-exchange`/`x-dead-letter-routing-key`; `policy.q` does not. |
| Policy / operator policy | Have `policy.q`/`ttl.q` picked up their matching regular policies? |
| Exchange bindings | Does direct DLX `lab.dlx.006.exchange` bind `failed` to the DLQ? |
| Source Ready / Unacked | Messages waiting or held by consumers awaiting ACK. |
| DLQ Ready / Unacked | Messages routed to the DLQ or currently held by a DLQ consumer. |
| Publish/Deliver/Ack/Dead-letter rates | Correlate ingress, processing, dead-lettering, and redrive. |
| Quorum source leader/replicas | When testing quorum at-least-once, verify target confirmations/retries and resource limits. |
| Queue TTL | Does `ttl.q` show effective `message-ttl=2000`? |
| Message detail / headers | `x-death` and `x-first-death-*`; inspect with an appropriate tool/consumer. |

**Do not use `Consumers=0` to prove no one consumed from the queue.** The Java lab uses `basic.get`, which registers no long-lived subscription; a DLQ can be read and ACKed while consumer count stays 0.

### 16.2 RabbitMQ CLI

```bash
rabbitmqctl list_policies -p /
rabbitmqctl list_operator_policies -p /

rabbitmqctl list_queues -p / \
  name type arguments policy operator_policy \
  messages_ready messages_unacknowledged messages consumers

rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

Some CLI column names depend on broker version. Use `rabbitmqctl help list_queues` and Management UI if your version differs on listed fields.

### 16.3 Management HTTP API: Reading Queues and Policies

Vhost `/` must be URL-encoded as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.dlx.006.policy.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.dlx.006.arguments.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.dlx.006.dead.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/policies/%2F"
```

Illustrative trimmed response for the source configured via arguments:

```json
{
  "name": "lab.dlx.006.arguments.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 0,
  "messages_unacknowledged": 0,
  "arguments": {
    "x-queue-type": "classic",
    "x-dead-letter-exchange": "lab.dlx.006.exchange",
    "x-dead-letter-routing-key": "failed"
  }
}
```

Real responses include many more fields; the values above illustrate a queue after messages were processed and no backlog remains.

### 16.4 HTTP API: Creating/Updating a Policy in a Controlled Way

In a test environment with an admin-privileged user, RabbitMQ HTTP API lets you `PUT` a policy:

```bash
curl --user lab-admin \
  -X PUT \
  -H "content-type: application/json" \
  --data '{"pattern":"^lab\\.dlx\\.006\\.policy\\.q$","definition":{"dead-letter-exchange":"lab.dlx.006.exchange","dead-letter-routing-key":"failed"},"priority":5,"apply-to":"queues"}' \
  "http://127.0.0.1:15672/api/policies/%2F/lab-dlx-006-source"
```

**JSON regex:** inside a JSON body, `\` must be escaped as `\\`, so `^lab\\.dlx\\.006\\.policy\\.q$` in JSON parses to regex `^lab\.dlx\.006\.policy\.q$`. In the shell CLI in Section 5, passing the regex in single quotes escapes differently from a JSON string in an HTTP body.

**You do not need to call the HTTP API if you already set the policy via CLI.** Those are two interfaces for managing the same resource, not two stacked policy layers.

### 16.5 Four Evidence Sources When the DLQ Does Not Grow

1. **Source queue effective settings:** `arguments`, `policy`, vhost, routing key, and operator restrictions.
2. **Topology:** exchange existence, type, bindings, target queue, and target availability.
3. **Actual trigger:** did the consumer call `basicReject(...,false)` or merely requeue? Has **message** TTL elapsed? Is a consumer reading messages before TTL?
4. **Broker/target outcomes:** DLQ Ready/Unacked, dead-letter rates, broker logs, quorum source at-most/at-least-once state, and target confirm capability.

A screenshot showing `DLQ Ready=0` **is insufficient** to conclude the DLX is broken. Messages might have entered and been ACKed by a DLQ consumer, expired under TTL, or been evicted by a DLQ policy.

## 17. Operations: Alerting, Retries, Redrives, and Safe Changes

### 17.1 Separating Transient Errors From Poison Messages

| Error Type | Suggested Action | What to Avoid |
|---|---|---|
| Schema/contract-invalid payload | Reject without requeue → quarantine in DLQ, investigate, fix producer/contract. | Hot requeueing forever when data cannot self-heal. |
| Transient DB deadlock/timeout | Retry with backoff and limit; optionally use retry queue or quorum delayed retry. | Repeated `basicNack(...,true)` with zero delay. |
| Payment API timeout with uncertain outcome | Query status / handle timeout using a **fixed idempotency key**. | Issuing a new charge with a fresh event ID. |
| Delivery exceeds quorum delivery limit | DLX/quarantine; analyze consumer failure or poison data. | Replaying right away without fixing root cause. |
| Target DLQ full or unavailable | Shed load, increase capacity/recover; monitor retained messages if quorum at-least-once. | Unplanned deletion of source/target queues or strategy changes. |
| Misconfigured binding/permission | Fix topology and permissions before bulk dead-lettering continues. | Blindly renaming the DLX and stranding messages. |

### 17.2 Redriving Must Preserve Business Identity

When an operator decides to move messages from the DLQ back to the source:

1. **Classify** by reason (`rejected`, `expired`, `maxlen`, `delivery_limit`) and business error logs.
2. Fix the bug, schema, topology, or capacity first; never redrive while the root failure persists.
3. Keep a **stable, valid event ID and payload**; verify schema version, retry budget, and business deadline.
4. Use a tool/worker enforcing quotas, publisher confirms, and mandatory returns; never do "get from DLQ → publish to source → ACK DLQ" without handling `UNKNOWN` publish results.
5. **ACK the DLQ only after durable handoff proof**; if the publish reached the source yet the confirm was lost, duplicates can appear and consumers must be idempotent.
6. Check the consumer inbox / business DB before repeating side effects.
7. Audit-log the operator, counts of succeeded/failed/UNKNOWN redrives, retention, and rate limits.

**Never rely solely on `x-death.count` as a retry counter** in every scenario; apps can retry outside DLX or publishers can submit fresh messages.

### 17.3 Minimum Alerts

| Metric / Alert | Why Monitor It |
|---|---|
| `dlq_ready_total` and `dlq_oldest_age_seconds` | Failed messages are piling up and aging past handling limits. |
| `dead_letter_rate_by_reason` | Abnormal spikes in `rejected`/`expired`/`maxlen`/`delivery_limit`. |
| `source_requeue_rate` | Detects retry loops. |
| `quorum_dead_letter_pending_total` | At-least-once transfer retaining messages at source awaiting target confirms. |
| `dlx_publish_failure_total` or broker log alerts | Missing exchange, missing binding, unavailable/rejecting target. |
| `publisher_confirm_nack_total` / `confirm_timeout_total` | Problems on initial publish/replay, distinct from consumer ACK. |
| `consumer_duplicate_event_total` | Duplicates from redrive, publisher retry, or consumer redelivery. |
| `source_oldest_ready_age_seconds` | Source backlog even while DLQ has not grown. |
| `dlq_disk_usage_bytes` and retention budget | Dead letters can hold large or sensitive payloads for days. |

Metric names are **suggested dashboard/exporter conventions**, not guaranteed exact built-in names across every RabbitMQ version. For event IDs, use structured logs/tracing instead of turning every ID into a high-cardinality metric label.

### 17.4 Change Plan: Migrating From x-Arguments to Policies

If a production source queue hardcodes `x-dead-letter-exchange=old.dlx`, **changing a regular policy** to `new.dlx` **will not override** the argument. A workable plan:

1. Inventory queue names, bindings, arguments, policies, vhost, Ready/Unacked/Total counts, and DLQ state.
2. Provision a **new queue** without hardcoded DLX; create the new DLX and target bindings beforehand.
3. Apply a narrow **regular policy** to the new queue; test reject/TTL with synthetic messages and verify `x-death`.
4. Coordinate producer routing and consumer subscription cutover to prevent publish loss; use outbox/idempotency if dual-publishing.
5. Drain and reconcile the old queue per business rules; never purge/delete while unfinished tasks remain.
6. Prepare a routing rollback if policy matching or bindings fail, keeping both queues alive long enough.
7. Only after stabilization, clean up the old topology under change approval.

**Never delete a queue holding production messages merely to redeclare it with a new DLX.**

### 17.5 Security and Retention

DLQs typically hold **failed** data, risking longer exposure of PII/secrets than normal queues. Enforce per-vhost least privilege, encrypted connections (TLS), log sanitization, intentional retention limits, and audited redrive tools. Never grant wildcard write-DLX/read-source permissions to every user just to silence `ACCESS_REFUSED` errors.

## 18. Quick Diagnostic Table

| Symptom | Analysis | Remediation |
|---|---|---|
| Source rejects yet DLQ Ready=0 | Source lacks DLX, wrong key, target unbound, or DLQ consumer ACKed. | Compare effective source settings, bindings, and logs. |
| Policy exists yet queue still uses old DLX | Client hardcoded `x-dead-letter-exchange`. | Migrate away from hardcoding; regular policy won't override. |
| Policy applied yet TTL doesn't work | Higher-priority policy matched; TTL missing from winning policy. | Combine TTL+DLX; check priority/pattern. |
| DLQ empty despite DLX existing | No binding matching original/explicit routing key. | Check direct/topic bindings and vhost. |
| `406 PRECONDITION_FAILED` on redeclaring source | Queue arguments are inequivalent. | Use a new queue or policy for future topologies; never delete data. |
| `403 ACCESS_REFUSED` on declaring queue | Missing configure/read on source or write on DLX. | Check RabbitMQ permissions in the vhost. |
| Message TTL elapsed yet Ready hasn't dropped | TTL scanning / queue head / metric lag. | Wait and observe; verify no consumers/Unacked. |
| Messages left queue via `expires` yet DLQ didn't grow | Queue TTL does not dead-letter messages on queue deletion. | Use message TTL, not queue TTL. |
| `basicNack(tag,false,true)` yet DLQ doesn't grow | `requeue=true` does not dead-letter. | Use reject/NACK with `requeue=false` to quarantine. |
| DLQ reason is `maxlen` | Queue length overflow, not schema failure. | Check max-length, overflow, and capacity. |
| Quorum DLQ not receiving while source holds dead letters | At-least-once waiting on target confirm/route. | Restore target/exchange; monitor retained backlog. |
| Switching quorum `overflow=drop-head` loses pending messages | Breaks at-least-once prerequisite. | Follow a change plan; never switch while pending remain. |
| DLQ has two messages with same `eventId` | Publisher retry, quorum transfer retry, or replay. | Consumer inbox/idempotency; correlate `x-death` and logs. |
| Full DLQ slows new publishes on quorum source | Target rejects and retained dead letters count toward source limits. | Manage DLQ capacity/retention, shed load, recover workers. |
| DLQ holds sensitive data | Long retention and broad access. | Purge/mask per policy, enforce least privilege, audit. |

## 19. Applied Exercises and Verification Form

### Exercise A — Both Policy and Optional Arguments Must Reach the DLQ

Using the Java lab:

1. Create topology via `setup`.
2. Apply the two policies to `policy.q` and `ttl.q`.
3. Publish `evt-homework-policy-001` to `policy.q`, reject without requeue.
4. Publish `evt-homework-args-001` to `arguments.q`, reject without requeue.
5. Inspect headers of both messages in the DLQ.
6. Prove one source gets its DLX from regular policy and the other from x-arguments, while both route through the exchange via binding key `failed`.

**PASS:** explain why the two key namespaces cannot be swapped and confirm both show `x-death.reason=rejected`.

### Exercise B — Message TTL vs. Queue Expiration

1. Publish `evt-homework-ttl-001` to `ttl.q`.
2. Wait ~3 seconds with no source consumer.
3. Observe DLQ incrementing with `reason=expired`.
4. Contrast `message-ttl` against `x-expires`/`expires`.
5. If a consumer consumes and ACKs `ttl.q` before expiration, explain why the DLQ may never receive the message.

**PASS:** never state that an expired queue lease automatically dead-letters remaining messages inside the queue.

### Exercise C — Precedence Between Policy and Queue Arguments

Suppose a source queue declares:

```java
Map<String, Object> args = Map.of(
    "x-dead-letter-exchange", "old.dlx",
    "x-dead-letter-routing-key", "old.failed"
);
```

A new regular policy sets:

```json
{
  "dead-letter-exchange": "new.dlx",
  "dead-letter-routing-key": "new.failed"
}
```

Tasks:

1. Determine the effective DLX/routing key when both are set.
2. Explain why updating the policy does not change the result.
3. Propose a migration to a new source queue without hardcoded DLX while **never deleting production backlogs**.
4. List metrics/reconciliation checks required during cutover.

**PASS:** clearly state client x-arguments beat regular policies and changes require a proper migration/lifecycle plan.

### Exercise D — Missing Binding and Same-Vhost Requirement

A source has `dead-letter-exchange=orders.dlx` and explicit key `failed`. The exchange exists, yet the DLQ only has binding `invalid`.

1. Will `basicReject(requeue=false)` reach the target?
2. Does the original publish's confirm ACK tell you whether the DLQ received it?
3. How do you fix the binding?
4. Can you specify `dead-letter-exchange=other-vhost/orders.dlx`?
5. State the required configure/read/write permissions.

**PASS:** recognize that DLX does not route on mismatched keys and must reside in the same virtual host.

### Exercise E — Quorum At-Least-Once

A quorum source queue uses `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and routes via DLX to a quorum target that lost majority.

Tasks:

1. Explain why dead letters can stay retained at the source.
2. Why do retained messages still count against queue limits and require capacity?
3. List prerequisites for enabling at-least-once.
4. What can happen if `overflow` is switched to `drop-head` while messages are retained?
5. If the target received a message yet the confirmation was lost, can duplicates occur?
6. Why is consumer idempotency still required?

**PASS:** never claim at-least-once = exactly-once, and never alter strategies without a plan.

### Exercise F — Designing Bounded Retries

A consumer sends emails; the external provider times out 5 times in a row. Ops proposes:

```text
work.q --reject--> retry.dlx --> retry.q --TTL--> return.dlx --> work.q
                                   |
                             after N attempts
                                   |
                                final.dlq
```

Design:

- Retry budget, backoff, and business deadline.
- Conditions moving to `final.dlq` without infinite looping.
- Fixed event ID and operation ID tracking to prevent duplicate emails.
- How `x-death` and application retry counters should be used.
- Alerts if DLX/bindings vanish or the DLQ fills up.
- How to redrive once fixed.
- If the source is a quorum queue supporting native delayed retry, compare why that might be preferable.

**PASS:** separate transient retries from permanent quarantine; never loop `basicNack(...,true)` infinitely or claim exactly-once solely from having a DLQ.

### Exercise G — Production DLX Replacement Plan

A source queue holds 800,000 Ready messages, 20,000 Unacked, and hardcodes `x-dead-letter-exchange=old.dlx`. Product wants to move to `new.dlx`.

Tasks:

1. Explain why redeclaring the same queue with new x-arguments shouldn't be attempted directly.
2. Write a new-topology checklist: DLX, target queue, binding, permissions, policy regex, operator policy.
3. Propose a producer/consumer cutover managing in-flight state and event IDs.
4. Propose rollback and lost/duplicate reconciliation.
5. Explain why purging the old queue during peak hours is unacceptable.

**PASS:** controlled migration rather than setting a policy assuming it overrides client x-arguments.

### Lab Verification Report Template

```text
Timestamp:
RabbitMQ broker/version/node/vhost:
User and permissions (no passwords):
Source queue name/type:
Source arguments:
Regular policy name/pattern/definition/priority:
Operator policy active?:
Effective DLX:
Effective dead-letter-routing-key:
DLX exchange type/durability:
Target DLQ and binding key:
Trigger: rejected / expired / maxlen / delivery_limit:
Publisher event ID/message ID:
Publisher confirm ACK/NACK/UNKNOWN:
Consumer action: ACK / NACK(requeue true/false) / reject(false):
Before: source Ready/Unacked/Total, DLQ Ready/Unacked/Total:
After: source Ready/Unacked/Total, DLQ Ready/Unacked/Total:
x-death reason/queue/count:
x-first-death-queue/reason:
Broker errors/logs:
Redrive/retry policy:
Uncertain/open issues:
UI/CLI/HTTP API evidence:
Conclusion PASS/FAIL:
```

## 20. Self-Check Questions

1. Is a DLX an exchange or a queue?
2. Must a DLQ be a special RabbitMQ queue type?
3. Is dead-letter exchange configured on the source queue or the target DLQ?
4. What common triggers cause a source queue to dead-letter a message?
5. Does `basicAck(tag,false)` trigger dead-lettering?
6. Does `basicReject(tag,false)` send a message to the DLX when the source is configured and routed properly?
7. Does `basicNack(tag,false,true)` dead-letter immediately?
8. Does a policy use `dead-letter-exchange` or `x-dead-letter-exchange`?
9. Do queue args use `dead-letter-routing-key` or `x-dead-letter-routing-key`?
10. If both policy and x-arguments set a DLX, which wins?
11. Why does RabbitMQ recommend using policies for DLX?
12. Do regular policies with overlapping patterns automatically merge all definitions?
13. Must a policy be placed in the matching vhost?
14. Can a DLX value reference an exchange in another vhost?
15. Must a DLX exchange exist before declaring the source queue?
16. Must a DLX exchange exist when a message actually dead-letters?
17. If a direct DLX has no matching binding key, what can happen?
18. If `dead-letter-routing-key` is omitted, which key does RabbitMQ use?
19. When declaring a source queue with a DLX, which permissions besides `configure` does the user need?
20. Modifying hardcoded x-arguments on an existing queue can cause which AMQP error?
21. What unit is `message-ttl` in?
22. Is per-message TTL `expiration` a number or a string in the AMQP property?
23. If both per-message TTL and queue TTL apply, which threshold takes effect?
24. Does `x-expires` move messages from a deleted queue into a DLQ?
25. What does `x-death.reason=rejected` indicate?
26. What does `x-death.reason=expired` indicate?
27. How do `x-death.reason=maxlen` and `delivery_limit` differ?
28. Does `x-death.count` always equal how many times consumers processed a message?
29. Does the initial publish's confirm ACK prove the DLQ received the message?
30. Does default dead-letter transfer guarantee zero loss when the target queue is unavailable?
31. Which keys must a quorum source set for at-least-once dead-lettering?
32. Why can quorum at-least-once still create duplicates?
33. What risk arises if `overflow` is changed to `drop-head` while at-least-once messages are pending?
34. Does a `reject-publish` queue automatically dead-letter every rejected new publish?
35. Is `reject-publish-dlx` supported on quorum queues?
36. If a DLQ consumer ACKs successfully so `Ready=0`, does that mean the DLQ never held any messages?
37. What should you do before redriving a permanently failed message?
38. Why must redrives keep the event ID and require a consumer inbox?
39. Can a message dead-letter multiple times, and does `x-death` compact history?
40. Which signs help detect that a DLX policy was not applied properly?

**Suggested answers:** (1) Exchange. (2) No. (3) Source. (4) Reject/NACK `requeue=false`, message TTL, length overflow, and quorum delivery limit. (5) No. (6) Yes, when topology/forwarding semantics are valid. (7) No, requeues. (8) `dead-letter-exchange`. (9) `x-dead-letter-routing-key`. (10) Client x-arguments. (11) Easy dynamic updates without redeclaring/deleting queues. (12) No, one regular policy is picked by priority. (13) Yes. (14) No, DLX must be in the same vhost. (15) Not strictly required at declaration, though best created first. (16) Yes, so at-most-once dead-lettering won't lose messages. (17) Message can fail to reach the DLQ. (18) Original routing key(s). (19) Read on source and write on DLX. (20) `406 PRECONDITION_FAILED`. (21) Milliseconds. (22) String representing milliseconds. (23) Smaller threshold. (24) No. (25) Rejected/NACKed without requeue. (26) Message expired. (27) Exceeded count/byte cap vs. exceeded failed deliveries on quorum. (28) No. (29) No. (30) No. (31) Quorum source, `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, DLX; feature flag/quorum prerequisites. (32) Target received yet confirm lost, causing retry. (33) Unconfirmed retained dead letters can be lost. (34) No. (35) No. (36) No. (37) Fix root cause, classify, check policies/permissions. (38) Prevent duplicate side effects. (39) Yes, by queue+reason. (40) Wrong vhost/pattern, policy priority, client x-args overriding, missing exchange/binding; inspect via UI/CLI/API.

## 21. References

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — triggers, policies vs. optional arguments, precedence, permissions, routing keys, cycle detection, and `x-death`.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies) — priority, regex matching, definitions, and operator policies.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — declarations, x-arguments, property equivalence, and vhosts.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl) — message TTL vs. queue TTL, `expiration` property, and retroactive TTL.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength) — length overflow and dead-letter triggers.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — quorum delivery limit, at-least-once dead-lettering, retained messages, overflow, and caveats.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — consumer ACK/NACK and publisher confirms as separate mechanisms.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `queueDeclare`, message properties, `basicReject`/`basicNack`.
- [RabbitMQ — Management](https://www.rabbitmq.com/docs/management) — HTTP API, Management UI, policy/queue observation.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue metrics, logs, alarms, and operational diagnostics.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `QueueBuilder`, `RabbitAdmin`, `RabbitTemplate`, manual acknowledgement, and listener configuration.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — preserving events durably when publisher outcomes are uncertain.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — handling duplicates during redrive/retry.

> **Key takeaway:** **Configure DLX on the source queue**, using **policy keys `dead-letter-exchange`/`dead-letter-routing-key`** whenever operational changes are expected; use **x-arguments `x-dead-letter-*`** only when you own new/immutable queues. Client x-arguments **beat regular policies** for the same DLX key. A DLX must be an exchange in the same vhost with valid bindings to the DLQ and proper permissions; **not every dead-letter transfer is guaranteed to succeed**. On quorum sources, at-least-once dead-lettering requires `overflow=reject-publish` and additional prerequisites, and can still produce duplicates. Verify via effective policies, routing, `x-death`, metrics, and business event IDs rather than merely counting messages in the DLQ.
