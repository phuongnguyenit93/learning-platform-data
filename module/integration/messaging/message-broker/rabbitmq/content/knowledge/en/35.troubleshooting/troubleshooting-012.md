# DLX Not Receiving Data and Tracing the Dead-Lettering Path in RabbitMQ

In an order-processing system, a Java producer publishes `orders.created` events to queue `orders.process`. When processing fails, the consumer logs an exception yet `orders.dlq` remains empty. Operators confirm the exchange `orders.dlx` exists and blame a RabbitMQ dead-lettering bug. **That conclusion lacks evidence**: the message might have been `requeue=true`, ACKed before the error, queued without an effective DLX policy, misrouted due to a mismatched binding key, waiting behind an unexpired TTL, or routed to an unavailable target queue.

This lesson belongs to the **Troubleshooting** chapter of the RabbitMQ module for AMQP 0-9-1 systems using Java Client or Spring AMQP. We will trace the **entire path from dead-letter trigger to destination queue**, separate configuration bugs from broker delivery semantics, inspect `x-death`, use CLI/Management API diagnostics, and build deterministic labs with tracked message IDs. Examples align with RabbitMQ **4.4** semantics; always confirm your exact deployed version and queue type before modifying production.

> **Investigation principle:** An empty DLQ never proves a message was never dead-lettered. Verify sequentially: **trigger → effective DLX configuration → exchange existence → routing key/bindings → target queue availability → durability/confirmation → consumer or TTL on the DLQ**.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. List the exact conditions causing RabbitMQ to send a message to a dead-letter exchange.
2. Distinguish `basic.ack`, `basic.reject`, `basic.nack(requeue=true/false)`, channel closures, and consumer exceptions.
3. Determine whether a queue inherits DLX settings from a **policy**, **queue declaration `x-arguments`**, or an operator policy.
4. Audit vhost, exchange type, routing key, binding key, target queue, and user permissions in order.
5. Explain why a DLQ stays empty even when the DLX exchange exists.
6. Diagnose delayed TTL dead-lettering caused by head-of-line queuing, and separate **message TTL** from **queue TTL**.
7. Read `x-death` and `x-first-death-*`/`x-last-death-*` to identify the origin queue and dead-letter reason.
8. Analyze quorum queue `delivery-limit`, at-most-once, and at-least-once dead-lettering.
9. Build a Java Client lab provisioning topology, publishing persistent messages with confirms, issuing `basicNack(false, false)`, and inspecting the DLQ.
10. Configure Spring AMQP so exceptions genuinely trigger **reject without requeue** instead of infinite retries/requeues.
11. Separate broker DLX forwarding from application-level republish/recoverers.
12. Design safe runbooks, metrics, verification checklists, and fault tests.

## 2. Data-Flow Map: A DLX Is Not a Queue

```mermaid
flowchart LR
    P["Java/Spring Publisher"] -->|basic.publish| X{{"orders.events<br/>direct/topic exchange"}}
    X -->|binding orders.created| Q[("orders.process<br/>source queue")]
    Q --> C["Consumer"]
    C -->|"success + basic.ack"| OK["Business done"]
    C -->|"basic.reject / basic.nack<br/>requeue=false"| D{{"orders.dlx<br/>DL exchange"}}
    Q -. "TTL expired, maxlen, quorum delivery_limit" .-> D
    D -->|"binding dead.orders"| DLQ[("orders.dlq<br/>target queue")]
    C -->|"basic.nack(requeue=true)"| Q
    DLQ --> W["DLQ inspector / recovery worker"]
```

**A DLX (Dead Letter Exchange) is an ordinary exchange**—`direct`, `topic`, `fanout`, or `headers`. A DLQ (Dead Letter Queue) is simply a **queue bound** to it. Exchanges store nothing; they only route to matching bindings. Creating a DLX without a **bound destination queue** accomplishes nothing.

| Component | Example | Role and Diagnostic Question |
| --- | --- | --- |
| Source queue | `orders.process` | Did the message actually reach it? In which vhost? |
| DLX name | `orders.dlx` | What is the **source queue's** effective `dead-letter-exchange`? |
| Exchange type | `direct` | Which exchange type governs routing key matching? |
| Dead-letter routing key | `dead.orders` | Does the queue set `dead-letter-routing-key` or preserve the original key? |
| DLQ binding | `orders.dlx → orders.dlq`, key `dead.orders` | Does the binding match the dead-lettered routing key? |
| Target queue | `orders.dlq` | Does it exist, hold quorum, have capacity, and stay unconsumed? |
| Source client | `orders-worker` | Did the consumer ACK, NACK with `requeue=false`, or merely throw? |

**Namespace rule:** Broker dead-lettering requires the source queue and DLX to share **the same virtual host**. You cannot point a queue in vhost `orders` to a same-named exchange in `/`—cross-vhost transfers require Shovel, Federation, or an application bridge.

## 3. Four Dead-Letter Conditions—and What Does Not Trigger DLX

Per RabbitMQ 4.4, a queued message enters dead-lettering only when:

| Trigger | Actual Condition | `x-death.reason` Value |
| --- | --- | --- |
| Consumer reject | `basic.reject(deliveryTag, requeue=false)` or `basic.nack(deliveryTag, multiple, requeue=false)` | `rejected` |
| Message TTL | Message expires via `x-message-ttl`/policy or per-message `expiration` | `expired` |
| Queue max length | Message dropped because queue hit `max-length`/`max-length-bytes` under eligible overflow rules | `maxlen` |
| Quorum delivery limit | Quorum queue message exceeds redelivery `delivery-limit` | `delivery_limit` |

**Never assume DLX fires on these actions:**

- `basic.ack`: consumer confirmed delivery; broker drops it **without dead-lettering**.
- `basic.nack(requeue=true)` or `basic.reject(requeue=true)`: returns message to the **same queue**, never to DLX.
- Consumer crash / channel closure with unacked work: broker **requeues**, never dead-letters purely from disconnects.
- Java throwing a `RuntimeException`: RabbitMQ **cannot observe app exceptions**; frameworks/clients must transmit NACK/reject properly.
- Deleting the **entire queue** via `x-expires` or `queue.delete`: messages inside are **not individually dead-lettered** on queue removal.
- Publisher sends an unroutable message missing the source queue: it **never entered the source queue** to become dead-lettered.
- A DLQ consumer already ACKed the message: an empty DLQ today **does not mean it never arrived**.

RabbitMQ 4.x quorum queues also implement native delayed retries—never confuse requeuing retries with DLX forwarding. Reference: <https://www.rabbitmq.com/docs/dlx>.

### 3.1. Java AMQP 0-9-1 ACK/NACK Reference

| Consumer Command | Outcome for Message | Triggers Dead-Letter Event? |
| --- | --- | --- |
| `basicAck(tag, false)` | Settles and removes delivery | **No** |
| `basicNack(tag, false, true)` | Requeues back to source queue | **No** (causes redelivery) |
| `basicNack(tag, false, false)` | Rejects without requeue | **Yes**, if DLX configured (otherwise dropped) |
| `basicReject(tag, false)` | Rejects single delivery without requeue | **Yes**, if DLX configured |
| `basicReject(tag, true)` | Requeues delivery | **No** |
| `basicNack(tag, true, false)` | Rejects all unacked tags `<= tag` | **Can push multiple messages to DLX** |
| Channel/connection close unacked | Requeues unacked deliveries | **Not inherently** |

**Warning:** `multiple=true` does not mean "retry multiple times"—it sweeps **every unacked tag `<= tag`** on that channel. Calling `basicNack(tag, true, false)` mistakenly sends batches straight to the DLQ.

### 3.2. DLX Is Not an Application Retry Recoverer

A listener might catch an exception, **ACK** the original message, and publish another event itself—emitting zero broker dead-letter events or `x-death` headers. Conversely, Spring AMQP's `RepublishMessageRecoverer` sends a **fresh message** via `RabbitTemplate` to an error exchange—an **application-level republish** lacking broker `x-death`. Always verify **who published** the message into the DLQ.

## 4. Decision Tree for Diagnosing an Empty DLQ

```mermaid
flowchart TD
    S["DLQ has no data"] --> A{"Did the message actually<br/>enter the source queue?"}
    A -->|"No"| B["Check publisher confirms/returns,<br/>source bindings, and vhost"]
    A -->|"Yes"| C{"Did a dead-letter trigger<br/>actually fire?"}
    C -->|"No"| D["ACKed? requeue=true?<br/>TTL stuck behind head? Queue TTL?"]
    C -->|"Yes"| E{"Does source queue have effective<br/>dead-letter-exchange?"}
    E -->|"No"| F["Pattern mismatch, x-args override,<br/>wrong vhost/priority"]
    E -->|"Yes"| G{"Does DL exchange exist<br/>with right type?"}
    G -->|"No"| H["Fix topology cleanly;<br/>at-most-once may have dropped"]
    G -->|"Yes"| I{"Does routing key match<br/>binding to DLQ?"}
    I -->|"No"| J["Check original vs. explicit DL key<br/>and direct/topic matching"]
    I -->|"Yes"| K{"Is target queue available,<br/>unfilled, and unconsumed?"}
    K -->|"No"| L["Check depth, consumers, limits,<br/>quorum status, and DLQ TTL"]
    K -->|"Yes"| M["Cross-check x-death, metrics,<br/>event IDs, and DL strategy"]
```

**Recommended sequence:** inspect **live state first** via read-only CLI/UI before publishing a synthetic probe into a lab vhost. Never broaden production policies, purge queues, or stop live consumers just to "watch the DLQ fill up."

## 5. Initial Publish Path vs. Dead-Letter Path

```text
Initial publish:
  producer -> orders.events (key orders.created)
           -> source queue orders.process

Broker dead-lettering:
  source queue orders.process -> orders.dlx (key dead.orders)
                              -> queue orders.dlq
```

These are **two separate exchange routings**. Receiving a publisher confirm on initial send only confirms initial queue/exchange acceptance—never that future dead-lettering will reach the DLQ. Initial `mandatory=true` also **never carries over** to internal dead-letter republishes.

If code publishes via the **default exchange** (`basicPublish("", "orders.process", ...)`), the message's routing key is `orders.process`. If the source queue **omits `dead-letter-routing-key`**, the broker keeps routing key `orders.process` when forwarding to the DLX, missing a DLQ bound on `dead.orders`.

### 5.1. Common Binding Mismatch Example

| Component | Configured Value | Result |
| --- | --- | --- |
| Source queue DLX | `orders.dlx` | Valid if exchange exists when dead-lettered |
| Source queue DL routing key | *Unset* | Retains original key `orders.created` |
| DLX type | `direct` | Requires **exact** match |
| DLQ binding | `dead.orders` | **Misses** `orders.created` |
| DLQ depth | 0 | Cannot conclude broker failed to reject |

**Smallest fix:** either (A) set `dead-letter-routing-key=dead.orders` on the source queue policy, or (B) update the DLQ binding to match `orders.created`. Pick one matching your contract after checking other keys—never change both arbitrarily.

### 5.2. Fanout, Topic, and Headers Exchanges

- `fanout` ignores routing keys when routing, yet still demands valid bindings, matching vhost, and available target queues.
- `direct` checks exact equality (`dead.order` ≠ `dead.orders`).
- `topic` matches dot-delimited words with `*` (one word) and `#` (zero or more words); `dead.orders` matches `dead.*` but not `dead.order.#`.
- `headers` evaluates binding arguments/header types rather than routing keys.
- If a message carries multiple routing keys via `CC`/extensions, **omitting `dead-letter-routing-key`** preserves them, whereas an explicit DL routing key overrides them per rules.

Set an explicit `dead-letter-routing-key` whenever the DLX path should stay decoupled from producer keys, and prefer named DLX exchanges over default-exchange tricks.

## 6. Inspecting Effective DLX: Policies, `x-arguments`, and Precedence

Classic trap: ops creates policy `dead-letter-exchange=orders.dlx` and sees it in the policy list, yet **the source queue never picks it up**—due to a wrong regex pattern, higher-priority competing policy, wrong vhost, or hardcoded `x-dead-letter-exchange` arguments on the queue.

### 6.1. Read-Only CLI Inspection

```bash
# Run with read-only permissions on LAB or authorized production.
# Replace vhost with the real service vhost; never default blindly to /.
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p orders_lab \
  name type durable arguments policy operator_policy \
  messages_ready messages_unacknowledged consumers

# Inspect policies in that vhost:
rabbitmqctl list_policies -p orders_lab
rabbitmqctl list_operator_policies -p orders_lab

# Inspect exchanges and bindings in the SAME vhost:
rabbitmqctl list_exchanges -p orders_lab name type durable
rabbitmqctl list_bindings -p orders_lab \
  source_name destination_name destination_kind routing_key arguments
```

Illustrative output:

```text
source queue:
 name              arguments                    policy
 orders.process    []                           ORDER_DLX

policy ORDER_DLX:
 pattern: ^orders[.]process$
 definition: {"dead-letter-exchange":"orders.dlx",
              "dead-letter-routing-key":"dead.orders"}

bindings:
 orders.dlx -> orders.dlq (queue), routing_key: dead.orders
```

**Illustrative only**—column formatting varies by RabbitMQ version. Check the effective policy name reported in `list_queues`, then inspect `list_policies` or Management API to verify **effective configuration**.

### 6.2. Proper Policy Syntax

In a **lab** with vhost `orders_lab`, queue `orders.process`, and DLX `orders.dlx`:

```bash
rabbitmqctl set_policy -p orders_lab \
  ORDER_DLX '^orders[.]process$' \
  '{"dead-letter-exchange":"orders.dlx", "dead-letter-routing-key":"dead.orders"}' \
  --apply-to queues --priority 20

# After authorized change, VERIFY it took effect:
rabbitmqctl list_policies -p orders_lab
rabbitmqctl list_queues -p orders_lab name arguments policy
```

**Never run `set_policy` in production unreviewed:** it mutates broker state across every queue matching the regex. Always inspect existing policies for TTL, length limits, and quorum strategies first. **Each queue receives at most one matching user policy**—applying a higher-priority policy containing only DLX keys silently **wipes TTL/max-length keys** from the old policy!

### 6.3. Precedence Table

| DLX Source | Example | Precedence Behavior |
| --- | --- | --- |
| Queue `x-dead-letter-exchange` | Hardcoded `legacy.dlx` in Java | Normally **overrides** the same key in user policies |
| User policy | `dead-letter-exchange=orders.dlx` | Applies to matching queues unless overridden |
| Higher-priority policy | Pattern `^orders[.].*$`, priority 30 | Wins over priority 20 policy |
| No effective DLX key | Queue matches nothing | Rejected/expired messages may be **discarded** |

RabbitMQ recommends **policies over hardcoded `x-arguments`** because policies update dynamically without queue migrations. Never delete a live queue full of messages just to "make a new policy apply"—audit precedence and migrate safely.

### 6.4. Why Management UI Mentions DLX Yet Nothing Works

Separate these fields in the UI:

- **Arguments:** immutable client-declared `x-dead-letter-exchange`.
- **Policy:** matched by name, regex, and priority.
- **Effective policy/arguments:** combined live configuration.
- **Whether the DLX exchange actually exists:** setting a policy string never creates the exchange.
- **Exact vhost and queue type** (classic vs. quorum).

When UI contradicts GitOps YAML, trust **read-only broker CLI output** to spot overrides.

## 7. The DLX Exchange Must Exist with Matching Bindings

RabbitMQ lets you declare a queue naming a **nonexistent** DLX exchange, yet at dead-letter time **the exchange must exist in the same vhost**. Under default at-most-once dead-lettering, a missing exchange **drops messages** instead of buffering them.

Check three independent facts:

1. Does `orders.dlx` appear in `list_exchanges -p orders_lab`?
2. Is its **type** right? (`direct` ≠ `topic`; exchanges cannot be redeclared in place with a different type.)
3. Does a binding `orders.dlx → orders.dlq` match the exact routing key/header arguments?

### 7.1. Look Beyond the Target Queue Name

```text
DLX exchange type = direct
DL routing key     = dead.orders

Binding A: orders.dlx --dead.orders--> orders.dlq    => match
Binding B: orders.dlx --orders.created--> orders.dlq => no match
Binding C: orders.dlx --dead.*--> orders.dlq         => no match
                (direct exchanges ignore wildcards)
```

Switching to a `topic` exchange enables `dead.*` wildcards, provided no app relies on strict `direct` matching. Exchange types are immutable once declared.

### 7.2. Default Exchange as DLX

You can set DLX to the **default exchange** `""` if the dead-letter routing key matches the **target queue name**. Because the default exchange routes every queue by name, keeping the original routing key can accidentally **route dead letters right back into the source queue**. RabbitMQ detects dead-letter cycles and drops messages if **zero rejections** appear across the loop.

For clear observability, create an explicit named DLX (`orders.dlx`) and `dead-letter-routing-key` instead of relying on the default exchange.

## 8. When the Target DLQ Exists Yet **Cannot Accept Messages**

If bindings match yet the DLQ stays empty, verify:

| Scenario | Symptom | How to Check |
| --- | --- | --- |
| DLQ does not exist | DLX finds zero bound queues | `list_queues`, `list_bindings`, deploy logs |
| DLQ sits in another vhost | UI shows same-named queue in wrong vhost | Check vhost selector, `-p orders_lab` |
| DLQ hit length limits | `max-length`/`max-length-bytes`, `overflow=reject-publish` | Queue arguments + policies, publish NACKs |
| Quorum DLQ lost majority | Nodes/Pods running yet target lacks quorum/leader | `rabbitmq-queues quorum_status`, cluster status |
| Active consumer drains DLQ | Messages arrive and get ACKed instantly | `consumers`, ACK rate, app logs |
| DLQ TTL or purge | Messages arrive then expire or get purged | DLQ policies, `x-death`, audit logs |
| Auto-delete / exclusive DLQ | Target vanished on owner disconnect | Check `durable`/`exclusive`/`auto_delete` |
| Non-durable DLQ / transient msg | Lost across broker restart | Queue durability + message delivery mode |
| Multi-target fanout | One queue accepts while another rejects | Check each destination's health/confirms |

On a quorum source with `dead-letter-strategy=at-least-once`, the broker **retains dead-lettered messages on the source** while targets fail to confirm—so an empty DLQ **does not imply data loss**. Under `at-most-once`, missing routes or down targets drop messages.

### 8.1. Queue Depth Hides Traffic Velocity

`messages_ready=0` only says nothing awaits delivery right now; messages in `messages_unacknowledged` or already ACKed by a DLQ worker won't show up in `ready`. When a DLQ worker runs nonstop, inspect **enqueue/deliver/ack rates**, event IDs, and audit logs.

**Never run `queue.purge` or pause production consumers to "gather proof"** if doing so hurts live traffic. Spin up an isolated lab queue with a synthetic event ID instead.

## 9. Checking Permissions: Who Can Declare a DLX?

When a client declares a queue with `x-dead-letter-exchange`, RabbitMQ docs require the user to hold:

- `configure` on the declared queue;
- `read` on the source queue;
- `write` on the named dead-letter exchange.

These permissions are checked **at queue declaration time**, not solely when messages dead-letter. Thus `403 ACCESS_REFUSED` at startup often stems from **declaring the queue with DLX arguments** rather than runtime delivery rejection.

Example:

```text
user: orders_consumer
vhost: orders_lab
configure = ^orders[.]process$
read      = ^orders[.]process$
write     = ^orders[.]dlx$
```

That user can declare the DLX-linked queue, while **still lacking publish permission on `orders.events`**. In production, restrict declarations to a **topology deployer**, giving runtime consumers strictly `read` access to preserve least privilege.

### 9.1. Why `ACCESS_REFUSED` Still Fires When Policies Are Used

If runtime apps actively declare queues with `x-dead-letter-exchange`, missing `configure/read/write` fails immediately. When policies supply DLXs instead of hardcoded `x-arguments`, never blindly hand out `.*` wildcards—check:

- Is the app issuing `queue.declare` with `x-dead-letter-exchange`?
- Did `ACCESS_REFUSED` occur on `queue.declare`, publish, or consume?
- Are DLXs managed via **app `x-arguments`** or **operator policies**?
- Does the runtime user actually need `configure` access, or just consume access?

**Never assume** internal broker dead-lettering re-checks original publisher credentials. Focus on **declaration-time authorization**, topology correctness, and republish durability. Reference: <https://www.rabbitmq.com/docs/dlx>.

## 10. TTL: Why Expired Messages Haven't Reached the DLX Yet

TTL sparks frequent false alarms because RabbitMQ distinguishes **message TTL**, **per-message expiration**, and **queue TTL**:

| Setting | Scope | Example | Triggers DLX? |
| --- | --- | --- | --- |
| Policy `message-ttl` | Messages inside queue | `60000` ms | Yes, once expired and processed |
| Queue argument `x-message-ttl` | Messages inside queue | `x-message-ttl=60000` | Yes, as above |
| Publish property `expiration` | Single message | `"60000"` (ms string) | Yes, as above |
| Queue arg `x-expires` / policy `expires` | **Entire queue** when unused | `3600000` ms | **Does NOT** dead-letter deleted queue contents |

When both queue-level and per-message TTL apply, the **shorter** limit governs. AMQP 0-9-1 `expiration` is a **string of milliseconds**, never an absolute timestamp.

### 10.1. Head-of-Line Blocking Delays Per-Message TTL

For per-message TTL on classic queues, RabbitMQ generally checks expiration only when messages **reach the head of the queue** (or on specific events like policy changes):

```text
orders.retry queue:
  head: Event A, TTL = 120s, just enqueued
        Event B, TTL = 10s, waiting for 20s

B is already past its TTL clock.
Yet B may not dead-letter until A leaves the head of the queue.
```

RabbitMQ **never delivers** an expired message to a consumer once noticed, though `messages_ready` and DLQ arrival lag behind wall clocks. **Never declare TTL broken just because B isn't in the DLQ at second 10.0.** Factor head-of-line behavior into consumerless TTL delay queues.

### 10.2. Don't Test TTL on a Queue with Live Consumers

If a consumer fetches and ACKs a message before expiration, **zero expiration dead-lettering occurs**. Test in a lab using a **dedicated consumerless queue** with short `message-ttl` and tracked IDs rather than injecting expiring test events into live queues.

### 10.3. Target DLQ TTL Matters Too

If the DLQ sets a tiny 100 ms TTL policy, messages land in the DLQ and **expire instantly**, leaving Management UI reading 0. Inspect **both source and target policies**. Also check that the DLQ doesn't accidentally point its own DLX back at the source queue, creating an unintended loop.

## 11. Queue Length, Overflow, and `maxlen`

When a queue reaches `max-length` or `max-length-bytes`, **behavior depends on `overflow`**. Never assume overflowing always dead-letters the **newly published message**.

| `overflow` | Core Behavior | Which Message Is Affected? | Notes |
| --- | --- | --- | --- |
| `drop-head` (default with limits) | Drops oldest queued messages to make room | Oldest messages; dead-letters with `reason=maxlen` if DLX exists | Standard source of `maxlen` deaths |
| `reject-publish` | Rejects new publishes into full queue | New publish rejected (publisher receives NACK if confirmed) | Does **not** dead-letter rejected new publishes |
| `reject-publish-dlx` | Rejects and dead-letters new publishes | New publish on classic queues | **Not supported on quorum queues** |

Multi-queue routing adds nuance: a single `basic.publish` fanning out to multiple queues may receive a NACK because one full `reject-publish` queue refused it, **while sibling queues still accepted their copies**. Never equate a publisher NACK with "zero queues received it."

### 11.1. Mismatched Expectations Example

```text
orders.process max-length=2
overflow=reject-publish

Queue holds A, B.
Publisher sends C.

Result: C is rejected (publisher receives NACK);
C does NOT automatically enter orders.dlq.
```

Check **effective overflow** before debugging DLXs. To catch `drop-head` evictions, verify DLX routing; to preserve rejected new publishes, build **publisher retry/outbox logic** or compatible queue-type policies instead of expecting `reject-publish` to populate DLQs.

### 11.2. Quorum Queues Count Pending Dead Letters Against Length Limits

On classic queues, Ready messages count toward length limits. On quorum queues, **delayed messages and pending `at-least-once` dead-lettered items** also count. When a quorum source queue stalls against a blocked DLX target, retained dead letters can fill the source limit and reject new publishes even while `messages_ready` looks small.

Reference: <https://www.rabbitmq.com/docs/maxlength>.

## 12. Reading `x-death` to Reconstruct a Message's Journey

RabbitMQ attaches metadata whenever broker dead-lettering runs. In **AMQP 0-9-1**, the `x-death` header is an array of tables **aggregated per `{queue, reason}` pair**, ordered most-recent first:

| `x-death` Field | Meaning | How to Use It |
| --- | --- | --- |
| `queue` | Queue where dead-lettering fired | Identifies actual origin queue |
| `reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` | Pinpoints trigger |
| `count` | Dead-letter occurrences for **that queue/reason pair** | Not a global retry count across queues |
| `time` | Timestamp of first occurrence for that pair | Timeline correlation |
| `exchange` | Exchange before that dead-letter event | Original routing verification |
| `routing-keys` | Routing keys prior to dead-lettering | Routing history |
| `original-expiration` | Initial `expiration` property if present | Reveals TTL stripped during dead-lettering |

RabbitMQ 4.4 also adds:

- `x-first-death-queue`, `x-first-death-reason`, `x-first-death-exchange` — captures the initial dead-letter event and stays intact across hops.
- `x-last-death-queue`, `x-last-death-reason`, `x-last-death-exchange` — captures the latest dead-letter event.

Under **AMQP 1.0**, equivalent data sits in the `x-opt-deaths` message annotation rather than AMQP 0-9-1 `x-death` headers—check protocols when comparing heterogeneous clients.

### 12.1. Sample Analysis

```text
Received at orders.dlq
messageId = order-evt-382

x-first-death-queue: orders.process
x-first-death-reason: rejected
x-last-death-queue: orders.retry.5s
x-last-death-reason: expired

x-death:
  - queue: orders.retry.5s
    reason: expired
    count: 2
    exchange: orders.retry.exchange
  - queue: orders.process
    reason: rejected
    count: 2
    exchange: orders.events
```

This **illustrative fixture** shows rejections on `orders.process` followed by TTL expirations in `orders.retry.5s`. Never sum both `count`s and claim the listener NACKed four times—two events were TTL expirations, not handler rejections.

### 12.2. When `x-death` Is Missing

At least four possibilities:

1. The message **bypassed** broker dead-lettering—an app published it straight to the DLQ.
2. `RepublishMessageRecoverer` or custom code republished it with custom headers.
3. A protocol gateway/bridge stripped or transformed headers.
4. You are inspecting a **different message** carrying identical JSON payload under a different `eventId`.

Never rely on matching JSON bodies as identity proof—track **stable `eventId`/`messageId`** values alongside origin publish metadata, broker death counts, and business commits.

### 12.3. `x-death` Is Not a Complete Retry Audit Trail

`basic.nack(requeue=true)` returns messages directly without dead-lettering, so `x-death.count` never increments on redelivery. Quorum queues track `x-delivery-count` separately from `x-death.count`. Reliable attempt tracking combines broker headers, application retry ledgers, and inbox/outbox state.

**Important:** `x-death` is broker-managed—never forge or edit `x-death` from producers in production, as modern RabbitMQ enforces internal validation and metadata rules that forged headers can break.

## 13. DLX Cycles and Retry Loops: Messages Vanishing After Looping Back

A delayed-retry cycle:

```mermaid
flowchart LR
    MAIN[("orders.process")] -->|"reject false"| DLX{{"dead exchange"}}
    DLX --> RETRY[("orders.retry.5s<br/>TTL = 5000 ms")]
    RETRY -->|"expired"| BACK{{"orders.events"}}
    BACK --> MAIN
```

This loop can be **intentional** for delayed retries, yet careless default-exchange or routing-key setups can construct loops **containing zero consumer rejections** (e.g., a queue dead-lettering straight back into itself via TTL). RabbitMQ runs **dead-letter cycle detection**, dropping messages caught in pure non-rejected loops to prevent runaway cycles.

### 13.1. Why Messages Never Reach the Final DLQ

If messages cycle `source → retry TTL → source` while consumers call `nack(requeue=true)`, they never enter the terminal quarantine DLQ. Enforce an attempt cap and reject without requeuing into the final DLQ once exhausted—or use quorum native delayed retries.

In RabbitMQ 4.4, **native delayed retries on quorum queues** are recommended over multi-queue TTL cycles for transient failures, eliminating republishes and isolating retries from terminal DLQs. Still, **never swap production topologies mid-incident** without testing compatibility.

### 13.2. Never Treat `x-death.count` as a Global Retry Counter

`x-death` aggregates strictly per `{queue, reason}` pair, bypassing direct requeues and varying across multi-queue paths. For a "max 5 attempts" SLA, define explicitly whether an attempt counts handler invocations or dead-letter hops and track it deterministically.

## 14. Quorum Queues: `delivery-limit` Is Separate from DLX Policies

Quorum queues provide **poison message handling**: once redeliveries cross a ceiling, the broker **dead-letters** the message with `reason=delivery_limit` if a valid DLX exists—or **drops** it if no DLX is configured.

### 14.1. Conditions Triggering Delivery Limit

- The quorum queue defines `delivery-limit` via policy or arguments.
- Consumers requeue (`basic.reject(requeue=true)`) or disconnect unacked, forcing redeliveries.
- Exceeding the cap exits normal retries via DLX or drop.

RabbitMQ 4.0+ sets a **default `delivery-limit` of 20** on quorum queues under documented rules (upgraded 3.x clusters or custom policies may differ—never hardcode 20 as universal truth).

### 14.2. Empty DLQ While Messages Simply Requeue

Calling `basicNack(tag, false, true)` twice never routes to DLX on the second failure. Classic queues lack quorum delivery limits by default, and on RabbitMQ 4.3+ quorum queues `basic.nack(requeue=true)` does not advance `x-delivery-count`. Check queue type, `x-delivery-count`, and policies instead of guessing attempt numbers.

### 14.3. Safety Checks Around Delivery Limits

Evaluate traffic and transient outages before lowering limits:

- A **node outage** can redeliver large unacked batches at once.
- Huge `prefetch` values paired with pod crashes push messages past limits simultaneously.
- A misbound DLX turns poison handling into **data drops**.
- Whenever tuning limits, check DLQ capacity, consumer groups, idempotency, and alerts.

**Separate "poison payloads" from "30-second DB outages."** Healthy events pushed into a DLQ by an infrastructure blip belong in controlled post-recovery replay.

## 15. Quorum `at-most-once` vs. `at-least-once` Dead-Lettering

This distinction is vital when the dead-letter source is a **quorum queue**.

### 15.1. Default `at-most-once` Strategy

By default (`at-most-once`), internal dead-letter republishes to the DLX **do not wait for destination confirms**. The source queue removes the message before target acceptance finishes—meaning missing exchanges, bad bindings, down targets, or minority quorum DLQs **lose messages**.

**A publisher confirm ACK on initial enqueue guarantees nothing about subsequent dead-letter delivery.**

### 15.2. `at-least-once` on Quorum Queues

Quorum queues can run an **internal dead-letter consumer**. The source retains dead-lettered messages until target republishes receive **publisher confirms**. If the DLX is missing, unroutable, down, or rejecting publishes, the internal worker **retries**.

```mermaid
sequenceDiagram
  participant Q as Source quorum queue
  participant W as Internal DL worker
  participant X as Dead-letter exchange
  participant D as Target DLQ
  Q->>W: Dead-letter message E1
  Note over Q: Retain E1 until confirmed
  W->>X: Republish E1
  X->>D: Route E1
  D-->>W: Target confirm / publisher ACK
  W-->>Q: Mark dead-letter completed
  Note over Q: Remove retained E1
```

**Configuration prerequisites per RabbitMQ 4.4 docs:**

1. **Source** must be a quorum queue.
2. `dead-letter-strategy` = `at-least-once`.
3. `overflow` = `reject-publish` (**never** `drop-head`).
4. Valid `dead-letter-exchange` (optional `dead-letter-routing-key`).
5. `stream_queue` feature flag enabled if required by version/cluster.
6. Targets can be classic, quorum, or stream queues—**every routed target must support confirms**.

### 15.3. Sample Policy Strictly for Quorum Sources

```bash
# Strictly on LAB vhost containing orders.process.qq
rabbitmqctl set_policy -p orders_lab QQ_SAFE_DLX \
  '^orders[.]process[.]qq$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders",
    "dead-letter-strategy":"at-least-once",
    "overflow":"reject-publish",
    "max-length":100000}' \
  --apply-to quorum_queues --priority 30
```

This is a **sample policy**: size max-length, disk/CPU/RAM, group size, arguments, and existing policies carefully. Setting `dead-letter-strategy` while leaving `drop-head` violates prerequisites—per docs, failing prerequisites **silently falls back to `at-most-once`**.

### 15.4. Why Safer `at-least-once` Can Still Leave the DLQ Empty

Under **`at-least-once`**:

- Missing DLX exchange: messages stay **retained at the source** rather than reaching DLQ.
- Mismatched routing key: the DL worker fails to confirm target delivery and keeps retrying.
- Down/minority target queue: source keeps holding the message.
- Retries during partial fan-out failures can deliver **duplicates to healthy targets**.
- Pending dead letters **count against source queue length limits**, potentially blocking new publishes despite low `messages_ready`.

This is not a bug—it is the **cost of zero silent drops prior to target confirmation**. Monitor pending DL counts, queue limits, and target health.

### 15.5. Switching Strategies Live Can Drop Pending Messages

Per RabbitMQ docs, switching from `at-least-once` back to `at-most-once`, or flipping `overflow` from `reject-publish` to `drop-head`, **can delete pending dead-lettered messages awaiting target confirmation**.

**Never tweak these policy keys mid-incident just to "drain the source queue fast"** without owner approval and `eventId` reconciliation. Likewise, never slash `max-length` or disk caps blindly while dead letters stay retained.

### 15.6. Durability When Reaching Target

At-least-once protects **transfer from source to target**; if the target is a classic queue expected to survive restarts, it must be **durable** and the message must be **persistent**. Quorum sources persist even transient messages on disk, yet dead-lettering **preserves original delivery mode**—never assume transient payloads magically turn persistent upon arriving in a classic DLQ.

Reference: <https://www.rabbitmq.com/docs/quorum-queues>.

## 16. Java Client Lab: Reproducing End-to-End Broker Dead-Lettering

This baseline probe targets a **classic source queue** on an **isolated lab vhost** `orders_lab`. It declares matching source exchange, DLX, source queue, DLQ, and typed bindings, publishes a persistent message with confirms, calls `basicNack(false, false)` on source, and verifies DLQ arrival plus `x-death`.

**Why bypass Spring initially?** Raw Java Client strips out framework error handlers and retry interceptors, isolating **broker configuration**. If Java Client passes while Spring leaves the DLQ empty, focus straight on **application ACK/requeue/retry behavior**.

### 16.1. Account and Vhost Setup

Use a **lab** account holding `configure/write/read` permissions **strictly on the test vhost**. In real systems separate topology deployers from runtime apps; this lab grants full permissions on one user solely for clarity—**not a production least-privilege template**.

```bash
# Add rabbitmq Java client dependency to your learning project:
# Maven coordinate: com.rabbitmq:amqp-client
#
# Never touch production queues; the app creates unique lab names per run.
export RABBITMQ_LAB_USER='lab_admin'
export RABBITMQ_LAB_PASSWORD='REPLACE_WITH_LAB_SECRET'
```

### 16.2. `DeadLetterProbe.java`

```java
package example.rabbitmq.troubleshooting;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DeadLetterProbe {

    private static String env(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");  // Lab broker, never production
        factory.setPort(5672);
        factory.setVirtualHost("orders_lab");
        factory.setUsername(env("RABBITMQ_LAB_USER"));
        factory.setPassword(env("RABBITMQ_LAB_PASSWORD"));
        factory.setConnectionTimeout(5_000);

        String runId = UUID.randomUUID().toString().substring(0, 8);
        String prefix = "lab.dlx." + runId;
        String sourceExchange = prefix + ".events";
        String sourceQueue = prefix + ".source";
        String dlx = prefix + ".dead";
        String dlq = prefix + ".dlq";
        String eventId = prefix + ".event-001";
        System.out.println("LAB_SOURCE=" + sourceQueue
                + " DLX=" + dlx + " DLQ=" + dlq);

        try (Connection connection =
                     factory.newConnection("dlx-lab-" + runId);
             Channel channel = connection.createChannel()) {

            // Step 1: declare source + target topology in the SAME vhost.
            channel.exchangeDeclare(sourceExchange, "direct", true);
            channel.exchangeDeclare(dlx, "direct", true);
            channel.queueDeclare(
                    dlq, true, false, false,
                    Map.of("x-queue-type", "classic"));
            channel.queueBind(dlq, dlx, "dead.test");

            Map<String, Object> sourceArguments = Map.of(
                    "x-queue-type", "classic",
                    "x-dead-letter-exchange", dlx,
                    "x-dead-letter-routing-key", "dead.test");
            channel.queueDeclare(
                    sourceQueue, true, false, false, sourceArguments);
            channel.queueBind(sourceQueue, sourceExchange, "test.created");

            // Step 2: publish persistent and await broker confirm.
            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener((code, message, exchange,
                    routingKey, properties, bytes) -> returned.set(true));

            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .build();

            channel.basicPublish(
                    sourceExchange, "test.created", true, properties, body);
            channel.waitForConfirmsOrDie(5_000);
            if (returned.get()) {
                throw new IllegalStateException(
                        "Source message returned: verify source binding");
            }
            System.out.println("PUBLISHED_CONFIRMED=" + eventId);

            // Step 3: basic.get (MANUAL ACK) then reject without requeue.
            GetResponse source = channel.basicGet(sourceQueue, false);
            if (source == null) {
                throw new IllegalStateException("Source queue empty");
            }
            if (!eventId.equals(source.getProps().getMessageId())) {
                // Never delete unrelated messages in lab.
                channel.basicNack(
                        source.getEnvelope().getDeliveryTag(), false, true);
                throw new IllegalStateException("Unexpected source event");
            }
            channel.basicNack(
                    source.getEnvelope().getDeliveryTag(), false, false);
            System.out.println("SOURCE_NACK_REQUEUE_FALSE=" + eventId);

            // Step 4: poll DLQ since dead-lettering is async relative to NACK.
            long deadline = System.currentTimeMillis() + 10_000;
            GetResponse dead = null;
            while (System.currentTimeMillis() < deadline) {
                dead = channel.basicGet(dlq, false);
                if (dead != null) {
                    break;
                }
                Thread.sleep(100);
            }
            if (dead == null) {
                throw new IllegalStateException(
                        "DLQ empty; check DLX/binding/trigger/availability");
            }

            long tag = dead.getEnvelope().getDeliveryTag();
            String receivedId = dead.getProps().getMessageId();
            if (!eventId.equals(receivedId)) {
                channel.basicNack(tag, false, true);
                throw new IllegalStateException("Unexpected DLQ event");
            }

            Map<String, Object> headers = dead.getProps().getHeaders();
            if (headers == null || headers.get("x-death") == null) {
                channel.basicNack(tag, false, true);
                throw new IllegalStateException(
                        "No broker x-death header on DLQ message");
            }
            System.out.println("DLQ_RECEIVED=" + receivedId);
            System.out.println("X_DEATH=" + headers.get("x-death"));

            // LAB ONLY: ACK test message after verification.
            channel.basicAck(tag, false);
            System.out.println("LAB_PASS=" + runId);
        }
    }
}
```

**Copy/paste notes:** Targets Java 17, `com.rabbitmq:amqp-client`, and an existing `orders_lab` vhost. Ensure JSON quote escaping stays single `\"` rather than double-escaped on IDE paste, and run with `amqp-client` compiled onto the classpath.

### 16.3. Expected Output

```text
PUBLISHED_CONFIRMED=lab.dlx.ab12cd34.event-001
SOURCE_NACK_REQUEUE_FALSE=lab.dlx.ab12cd34.event-001
DLQ_RECEIVED=lab.dlx.ab12cd34.event-001
X_DEATH=[{queue=lab.dlx.ab12cd34.source, reason=rejected, count=1, ...}]
LAB_PASS=ab12cd34
```

Output is **illustrative** with dynamic run IDs. If `LAB_PASS` doesn't appear, never wipe queues with purge/delete—use the logged prefix names to inspect `list_queues`, `list_exchanges`, `list_bindings`, and queue arguments. Remember **some failures surface asynchronously via channel shutdown**, so check server logs if no synchronous exception throws.

### 16.4. Cleanup and Data Isolation

The test allocates **unique per-run names** without auto-deleting queues/exchanges so evidence survives failures. Once done, have the lab owner clean up **only resources prefixed `lab.dlx.<runId>`**—never run wildcard purges/deletes on shared or prod vhosts.

**Limitations:** Tests one classic source and one target; does not test quorum `at-least-once`, multi-target fan-outs, node crashes, topic ACLs, Spring containers, DB commits, or DLQ retention. Later exercises isolate those variables individually.

## 17. Broker DLX vs. Spring AMQP Listener Retries

If the Java Client probe passes yet a Spring `@RabbitListener` throws exceptions without populating the DLQ, inspect **listener container ACK/requeue strategies**.

### 17.1. Spring Defaults Often Requeue Listener Exceptions

In Spring AMQP 3.x, containers default to **rejecting and requeuing** failed deliveries:

```mermaid
sequenceDiagram
    participant Q as Source queue
    participant L as Spring @RabbitListener
    participant D as DLX
    Q->>L: Delivery E1
    L-->>Q: exception → reject/requeue=true
    Q->>L: Redelivery E1
    Note over D: No dead-lettering because requeue=true
```

This is one of the top reasons DLQs stay empty. Throwing a Java `RuntimeException` never implies `requeue=false`; **Spring listener containers, error handlers, retry interceptors, and queue types** decide the outcome.

### 17.2. Lab Spring Boot Configuration

```yaml
spring:
  rabbitmq:
    host: rabbitmq.lab.internal
    port: 5672
    virtual-host: orders_lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 20
```

**Critical warning:** Spring `acknowledge-mode: auto` **differs** from Java Client `autoAck=true`. Spring `AUTO` lets the container settle ACK/NACK post-execution, whereas Java `autoAck=true` settles immediately on dispatch—making dead-lettering on handler failures impossible.

Setting `default-requeue-rejected: false` directs unhandled listener failures to **reject without requeue**, dead-lettering via a valid DLX. Because setting it globally sends even transient DB blips straight to DLQs, production setups pair **bounded backoff retries and exception classification** ahead of terminal rejection.

### 17.3. Explicitly Rejecting Without Requeue by Error Type

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @RabbitListener(queues = "orders.process")
    public void consume(String json) {
        if (json == null || !json.contains("eventId")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid order event format");
        }

        // Production business logic needs transactions, idempotency,
        // and bounded retries for transient errors.
        processBusinessTransaction(json);
    }

    private void processBusinessTransaction(String json) {
        // Educational placeholder: invoke real business service here.
    }
}
```

`AmqpRejectAndDontRequeueException` instructs the container to **reject without requeuing** regardless of `defaultRequeueRejected`. Still, if app code **swallows exceptions** or a custom `ErrorHandler` returns silently, the container ACKs instead of dead-lettering.

### 17.4. Watch Out for Errors **Before** Entering the Listener

With JSON converters or DTO validation, messages fail **prior to invoking `consume`**. Spring AMQP defaults to `ConditionalRejectingErrorHandler`, rejecting fatal conversion/argument mismatches without requeue **even when default requeue is true**. Hence:

- Missing listener logs do not mean zero errors—check container/error-handler logs.
- If the converter rejects without requeue yet the DLQ stays empty, audit **broker DLX topology**.
- If a custom error handler swallows exceptions, the container ACKs instead of dead-lettering.
- If a retry interceptor runs locally and settles via **republish recoverer**, that bypasses broker DLX.

Reference: <https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html>.

### 17.5. `RepublishMessageRecoverer` ≠ Broker DLX

`RepublishMessageRecoverer` sends exhausted messages directly to an error exchange via `RabbitTemplate`:

| Aspect | Broker DLX | Spring `RepublishMessageRecoverer` |
| --- | --- | --- |
| Who publishes to error exchange? | RabbitMQ broker | Spring application |
| Trigger | NACK/reject `requeue=false`, TTL, maxlen, delivery limit | Exhausted retry / recoverer policy |
| Auto-generated `x-death`? | **Yes** on broker dead-lettering | No by default on fresh app republish |
| Error metadata | `x-death` and death headers | `x-exception-message`/stacktrace or recoverer headers |
| Internal confirms? | Default `at-most-once` or quorum `at-least-once` | Follows `RabbitTemplate`/Recoverer confirm config |

If using a recoverer, inspect the **recoverer's target exchange, routing key, and publish confirms** rather than the source queue's DLX policy. Avoid mixing broker DLX and app republishing simultaneously without clear ownership to prevent duplicate routing.

### 17.6. Manual ACK in Spring

Under `AcknowledgeMode.MANUAL`, listener code calls `Channel.basicAck`/`basicNack` explicitly:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import java.io.IOException;

@RabbitListener(queues = "orders.process",
                ackMode = "MANUAL")
public void consumeRaw(Message message, Channel channel)
        throws IOException {

    long tag = message.getMessageProperties().getDeliveryTag();
    try {
        validateAndCommit(message);          // business success
        channel.basicAck(tag, false);
    } catch (PermanentBusinessException ex) {
        channel.basicNack(tag, false, false); // dead-letter if DLX exists
    } catch (TransientBusinessException ex) {
        channel.basicNack(tag, false, true);  // requeue, NOT DLX
    }
}
```

This snippet **illustrates the pattern** (`validateAndCommit`, `PermanentBusinessException`, and `TransientBusinessException` are custom app classes). Production requires handling `basicAck`/`basicNack` I/O failures, preventing double ACKs, capping requeues, and idempotency.

## 18. Gathering Evidence: Inspect Source, DLX, and DLQ Together

Reading `orders.dlq messages_ready = 0` proves almost nothing. Collect synchronized data across **the same time window** and **same virtual host**:

| Component | Metrics / Properties | Diagnostic Question |
| --- | --- | --- |
| Publisher | Sends, confirm ACK/NACKs, returns, `messageId` | Did the message reach the source queue? |
| Source queue | `messages_ready`, `messages_unacknowledged`, consumers, type | Are consumers ACKing or requeuing? |
| Source config | `arguments`, `policy`, `operator_policy` | What are the effective DLX and DL routing key? |
| Source rates | Ingress/deliver/ACK/redeliver/dead-letter rates | At what rate do triggers fire? |
| DL exchange | Type, bindings, routed/unroutable counts | Did routing match the right key? |
| Target DLQ | `messages_ready`, `messages_unacknowledged`, consumers | Do messages enter and get consumed immediately? |
| Quorum source | Member status, `dead-letter-strategy`, pending DL count | Are at-least-once workers waiting for confirms? |
| Target quorum | Member health, leader, limits | Can target accept and confirm republishes? |
| Spring app | Listener exceptions, requeue settings, retry recoverers | Which ACK/NACK frame reached the broker? |
| Broker logs | Routing/DLX/target errors, resource alarms | Did operational errors fail dead-lettering? |

### 18.1. Quick Read-Only CLI Checks

```bash
# Replace orders_lab and queue names for your target environment.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
rabbitmqctl list_queues -p orders_lab \
  name type durable arguments policy operator_policy \
  messages_ready messages_unacknowledged consumers
rabbitmqctl list_exchanges -p orders_lab name type durable
rabbitmqctl list_bindings -p orders_lab \
  source_name destination_name destination_kind routing_key arguments
rabbitmqctl list_policies -p orders_lab
rabbitmqctl list_operator_policies -p orders_lab

# If source or target are quorum queues:
rabbitmq-queues quorum_status --vhost orders_lab orders.process.qq
rabbitmq-queues quorum_status --vhost orders_lab orders.dlq.qq
```

**Never run `rabbitmqctl list_queues -p /` and extrapolate to `orders_lab`.** Vhosts isolate resources and ACLs completely. If CLI fails on Erlang cookie or node connectivity errors, diagnose CLI access rather than assuming Java DLXs broke.

### 18.2. Management UI and HTTP API

In Management UI (with authorized access):

1. Select the exact **vhost**.
2. Open the source queue: verify type, arguments, policies, Ready/Unacked, deliver/ACK/redeliver rates.
3. Open exchange `orders.dlx`: check type, queue bindings, and routing stats.
4. Open the DLQ: inspect consumers, ingress/egress, depth, and effective limits.
5. Compare **aligned time windows** rather than unrelated pre/post-restart snapshots.

Authorized read-only HTTP API endpoints (keep passwords out of URLs/logs):

```text
GET /api/queues/{vhost}/{queue}
GET /api/exchanges/{vhost}/{exchange}
GET /api/bindings/{vhost}
GET /api/policies/{vhost}
```

URL-encode path segments (`/` → `%2F`). Response fields (`arguments`, `policy`, `operator_policy`, `messages_ready`, `messages_unacknowledged`, rates) vary by version/plugin—never read disabled or `null` rate fields as 0.

### 18.3. Prometheus and Grafana

With `rabbitmq_prometheus` enabled, brokers expose `:15692/metrics` alongside selective `/metrics/detailed` endpoints (watch cardinality; check live `/metrics` names per version rather than guessing).

Recommended panels:

- Source: published/delivered/ACKed/redelivered rates and queue depth.
- DLX: dead-letter throughput / routed vs. unroutable counts where exported.
- DLQ: ingress, Ready/Unacked, consumer ACKs, oldest event age via app metrics.
- Quorum: leadership/members and pending/retained dead letters where supported.
- Broker: disk/memory alarms, blocked publishers, replication health.
- Business: failed, rejected, recovered, replayed, and deduplicated `eventId`s.

**Mind counter math:** one message dead-lettered into **two bound target queues** increments two queue copies from one source dead-letter event. Never subtract `DLQ enqueue total - source reject total` and yell "data loss" without accounting for fan-outs, duplicates, and consumer retries.

### 18.4. Blind Spots of Queue Depth Alone

Under `at-most-once` DLXs, failed routes drop messages silently leaving **both queues at depth 0**. Under `at-least-once` quorum queues, pending dead letters remain retained invisibly in source until target confirms arrive. Proving zero lost logical events requires **`eventId` audits**, publisher confirms, and DLQ receipts/metrics.

## 19. Symptom → Cause → Minimal Action Reference

| Symptom | Likely Cause | Evidence to Check | Priority Action |
| --- | --- | --- | --- |
| Listener logs exception, DLQ empty | Spring default `requeue=true` | Container ACK/NACK behavior, redelivery count | Bounded retry or reject `requeue=false` post-classification |
| Both source and DLQ empty | Consumer ACKed or at-most-once DL drop | App commit/ACK logs, broker routing | Reconcile `eventId`s before concluding |
| Message stuck `unacked` on source | Handler still running or skipping ACK | `messages_unacknowledged`, thread dumps | Troubleshoot consumer; don't touch DLX |
| Message stays Ready on source | Unconsumed, unexpired TTL, or head-of-line blocked | Ready, oldest age, TTL rules | Check triggers and queue head |
| Policy visible yet queue lacks DLX | Regex miss, higher priority, `x-args` override | `list_queues` args/policy, `list_policies` | Adjust effective configuration cleanly |
| DLX exchange missing | Never created or deleted | `list_exchanges`, broker logs | Provision topology carefully |
| Direct DLX has binding yet DLQ empty | Wrong key or reversed binding | `list_bindings` and effective DL key | Fix binding or `dead-letter-routing-key` |
| DLQ sees ingress yet Ready stays 0 | Fast DLQ consumer draining it | Consumer count/ACKs, inbox audit | Not lost—verify DLQ consumer receipts |
| Short DLQ TTL | Expiring right after landing in DLQ | DLQ policy, `x-death`, message age | Review retention and DLQ's own DLX |
| Source max-length hits publisher NACK | `overflow=reject-publish` | Effective overflow, confirms | Handle publisher retry/backpressure; won't hit DLQ |
| Classic queue limit pushes old items to DLQ | `drop-head` | `reason=maxlen` | Size limits and retention |
| Quorum `at-least-once` source, empty DLQ | Target unavailable or unroutable | Quorum status, pending DL worker, logs | Fix target while preserving source policy/data |
| Switching `overflow` loses pending DL items | `at-least-once` fallback | Policy diff + target confirms | Treat as data-loss incident; reconcile IDs |
| Duplicate copies in DLQ | At-least-once retry or fan-out | Event IDs, `x-death`, target state | Enforce idempotent DLQ handling |
| Retry queue stalls returning to source | Head-of-line TTL or wrong DLX routing | Retry queue + bindings | Check keys, TTL, queue head |
| Messages bounce back to source endlessly | Dead-letter cycle / missing retry cap | `x-death`/logs, redeliveries | Add bounded retries and terminal quarantine |
| Quorum poison never reaches DLQ | Missing DLX or bad route at `delivery-limit` | Policy, queue type, `x-delivery-count` | Restore valid DLX + audit |
| Queue vanishes on TTL, DLQ empty | `x-expires` applies to the queue itself | Queue config/lifecycle | Do not expect queue TTL to dead-letter items |
| `queue.declare 403 ACCESS_REFUSED` | User lacks `configure`/`read`/`write` DLX perms | Broker channel error | Separate topology deployer; least privilege |
| `PRECONDITION_FAILED` adding `x-DLX` | Existing queue has conflicting args | Declared vs. existing args | Use policies or safe migration—never delete queue |
| Confirm ACK OK, DLX later loses message | Confirms cover initial publish; DLX defaults `at-most-once` | Source confirm logs, DL strategy | Use quorum `at-least-once` + audit for critical flows |

### 19.1. Never Diagnose from One Signal Alone

An app log claiming `basic.nack invoked` proves nothing if the channel dropped before sending `requeue=false`. Similarly, an empty queue post-deploy could mean **ACKed, expired, dead-lettered, purged, or never published**.

**Core verification chain:** Was the source `eventId` published and confirmed? Did a broker trigger fire? Is source DLX config effective? Did the exchange route it? Did the DLQ/audit log record receipt? Link the whole chain before stating a root cause.

## 20. Risk-Ordered Production Diagnostic Runbook

### Phase A — Contain and Stop Further Harm

1. Log UTC time, affected vhost/queues/exchanges, RabbitMQ version, queue types, and incident owner.
2. Identify producer/consumer instances and check for retry storms or message drops.
3. If **data loss** is suspected, **never** flip `dead-letter-strategy`/`overflow`, purge queues, delete policies, or drop connections recklessly.
4. Alert business owners if DLQs safeguard payments or critical order workflows.
5. Preserve independent outbox/audit event IDs and diagnostic logs.

### Phase B — Collect Read-Only Evidence

1. Verify initial publish path: source exchange, bindings, publisher confirms/returns.
2. Identify the trigger: reject `requeue=false`, TTL expiry, `maxlen`, or quorum delivery limit.
3. Read **effective queue DLX policies and arguments**, matching vhost and priorities.
4. Verify DLX exchange existence, type, bindings, and routing keys.
5. Inspect DLQ health: existence, target quorum, limits, active consumers, and TTL.
6. Correlate broker logs/metrics, app ACK/NACK/retry logs, and `eventId`s.

### Phase C — Branch by Where Messages Currently Reside

| Suspected Location | Meaning | Interim Decision |
| --- | --- | --- |
| Source Ready/Unacked | Still recoverable; broker hasn't dead-lettered yet | Preserve source; fix consumers/triggers |
| Pending in `at-least-once` quorum source | Broker retains awaiting target confirm | Fix target topology/quorum; keep strategy intact |
| DLQ Ready/Unacked | DLX path works | Inspect DLQ consumers or retention |
| Consumer inbox / DB | Business processed cleanly; DLQ legitimately empty | Do not blindly replay |
| Gone everywhere under `at-most-once` | Possibly lost along broken DLX route | Recover via publisher outbox/replay journal |
| Never confirmed into source | Queue never received message to dead-letter | Troubleshoot initial publish path |

### Phase D — Minimal Approved Changes

- Missing DLX exchange: deploy in **the exact same vhost** with approved type/durability.
- Wrong binding/key: fix routing cleanly, checking impact on sibling consumers.
- Policy pattern/priority miss: adjust pattern/priority while **preserving all other policy keys**.
- Conflicting hardcoded `x-DLX`: plan a zero-loss queue migration instead of deleting populated queues.
- Infinite Spring requeue: enforce exception classification and **bounded attempts**; verify in staging.
- Unavailable quorum target: restore members/majority rather than forcing minority recovery.
- Fast DLQ consumer: improve audit logs, retention, and alerts instead of pausing live consumers solely to see non-zero depth.

### Phase E — Post-Change Verification

1. Use a **tracked test `eventId` on an isolated queue** or an approved replay.
2. Trigger dead-lettering intentionally and verify `reason` and route.
3. Confirm target receipt carrying the stable `eventId` and `x-death` (for broker DLX).
4. Test **negative cases**: `requeue=true` skips DLX, ACK skips DLX.
5. Watch source/target rates, duplicate IDs, DLQ consumers, alarms, and pending DL counts.
6. Verify backlog/oldest age and business recovery SLOs—never stop at "policy updated."
7. Record audit trail: change applied, rationale, any exposure window, and approver.

### 20.1. Stop Conditions — Never Try These Blindly

- **Never** `queue.purge` source or DLQ to "start fresh" while real work remains.
- **Never** `queue.delete` and redeclare `x-arguments` just to add DLX without migration.
- **Never** downgrade quorum `at-least-once` → `at-most-once` or `overflow=drop-head` to "drain fast."
- **Never** disable publisher confirms or manual ACKs to speed up tests.
- **Never** replay entire DLQs back into source without idempotency and attempt limits.
- **Never** widen a DLX policy pattern to `.*` across a whole production vhost for one queue.
- **Never** claim zero data loss based solely on `messages_ready=0`.

If evidence points to `at-most-once` drops, **replay from source outbox/event journals** using stable IDs after filtering out already-committed events.

## 21. Guided Hands-On Exercises

**Prerequisites:** Execute strictly on an **isolated lab/staging** RabbitMQ broker with dedicated vhost `orders_lab` and lab-prefixed resources. Requires Java 17+, `com.rabbitmq:amqp-client`, lab admin permissions, and metrics visibility. Never inject real PII or purge queues holding live data; log **expected vs. observed**, versions, queue types, and event IDs per run.

### Lab A — End-to-End Dead-Letter Verification

1. Run `DeadLetterProbe` (Section 16) creating uniquely named source and DLQ resources.
2. Verify source arguments show `x-dead-letter-exchange` and `x-dead-letter-routing-key`.
3. Publish a persistent message and await publisher confirm.
4. Issue `basicNack(deliveryTag, false, false)` against the source delivery.
5. Verify target receipt with matching `messageId`, `x-death.reason=rejected`, and source queue name in `x-death.queue`.
6. Measure elapsed time from NACK to DLQ arrival.

**Pass:** Identical ID confirmed at source publish and DLQ receipt without relying on "queue depth moved."

### Lab B — Routing Key Mismatch on a Direct DLX

1. Create direct exchange `lab.dead.direct`, source queue `lab.dead.source`, and DLQ `lab.dead.target`.
2. Set `dead-letter-routing-key=dead.orders` on source.
3. Bind DLQ with the **wrong key** `orders.dead`.
4. Publish an ID-tagged message and reject `requeue=false`.
5. Confirm DLQ stays empty under `at-most-once` and inspect routing evidence.
6. Fix the **binding** to `dead.orders`, publish a **new event ID**, and reject.
7. Compare both IDs: confirm fixing the binding **does not recover** the earlier dropped message.

**Pass:** Explains why a DLX can exist with an empty DLQ and why fixing bindings doesn't resurrect `at-most-once` drops.

### Lab C — Policy Pattern Misses and `x-arguments` Overrides

1. Create a fresh source queue declaring `x-dead-letter-exchange=lab.old.dlx`.
2. Apply a matching user policy setting `dead-letter-exchange=lab.new.dlx`.
3. Inspect **effective** DLX via `arguments`, `policy`, and Management API.
4. Reject `requeue=false` and observe which exchange receives the message.
5. Explain why user policies cannot override identical keys set in `x-arguments`.
6. On a **second queue omitting hardcoded `x-DLX`**, verify the policy applies dynamically.

**Pass:** Never tries deleting data-bearing queues just because policy files look right.

### Lab D — `basic.nack(requeue=true)` Generates Zero `x-death`

1. Use a source queue with verified DLX.
2. Publish a test message and fetch via `basicGet(..., false)`.
3. Call `basicNack(tag, false, true)`.
4. Verify the message returns to source without entering the DLQ.
5. On next fetch call `basicNack(tag, false, false)` and confirm DLQ shows `reason=rejected`.
6. Compare `x-delivery-count` vs. `x-death` if source is a quorum queue.

**Pass:** Separates **redelivery** from **dead-lettering**, never treating `x-death.count` as total attempt count.

### Lab E — Message TTL vs. Queue TTL

1. Create a consumerless source queue with a 2,000 ms message-TTL policy and valid DLX.
2. Publish a test event without consuming or ACKing.
3. Verify DLQ receives `x-death.reason=expired`.
4. Create a **separate** queue with `x-expires` and leave it idle until deleted.
5. Prove queue expiry **does not dead-letter messages** inside the deleted queue.
6. Enqueue a short per-message TTL item behind a long-TTL head message to witness **head-of-line delay**.

**Pass:** Distinguishes message expiry from queue deletion.

### Lab F — Classic `max-length` and `overflow`

1. Create a **fresh classic queue** with `max-length=2`, `overflow=drop-head`, and valid DLX.
2. Publish A, B, C with confirms and no consumers.
3. Verify A moves to the DLQ with `reason=maxlen`.
4. Create another queue using `overflow=reject-publish` with the same limit.
5. Publish A, B, C; confirm C gets confirm-NACKed **without** entering the DLQ automatically.
6. Contrast with `reject-publish-dlx` (available strictly on **classic queues**).

**Pass:** Never claims overflow is broken merely because rejected new publishes skip the DLQ.

### Lab G — Quorum `delivery-limit` and Dead-Lettering

1. Build a lab cluster supporting a quorum source queue.
2. Set a low `delivery-limit` **strictly on the test queue** with a verified DLX/target.
3. Publish an ID-tagged message and run bounded manual-ACK reject-requeues (`basicReject(tag, true)`).
4. Verify once the limit exceeds, the message routes to DLX with `reason=delivery_limit`.
5. Compare `x-delivery-count` against observed handler runs.
6. Verify missing DLXs cause poison payloads to drop at limit.

**Pass:** Understands delivery limit ≠ listener retry interceptor and differs from classic queues.

### Lab H — Quorum `at-least-once` During Target Unavailability

1. Provision a 3-member source quorum queue and a **lab** DLQ with intact bindings.
2. Enable `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and required flags.
3. Temporarily make the **target unavailable** non-destructively (e.g., stopping members of an isolated target quorum queue in the lab).
4. Reject a message from source; verify **source retains pending dead letter** while target remains empty.
5. Restore target availability and let the internal DL worker retry; verify the ID arrives in DLQ.
6. Inspect duplicate delivery handling confirming why DLQ consumers need idempotency.
7. **Never** flip back to `at-most-once` mid-pending or retained data drops.

**Pass:** Distinguishes "DLQ empty during safe retries" from "`at-most-once` dropped the message."

### Lab I — Spring Boot Exception Requeuing

1. Wire lab source/DLX/DLQ with a Spring `@RabbitListener`.
2. Leave `default-requeue-rejected=true` and throw a controlled exception.
3. Watch redeliveries spin on source with zero DLQ growth.
4. Add bounded retries throwing `AmqpRejectAndDontRequeueException` on exhaustion.
5. Verify DLQ receives the message with `x-death.reason=rejected`.
6. Compare with `RepublishMessageRecoverer` headers vs. broker `x-death`.

**Pass:** Isolates listener ACK/requeue control rather than blaming broker DLXs.

### Lab J — Active DLQ Consumer Consuming Fast

1. Build a DLQ listener writing **`eventId` to a test inbox table** and ACKing post-commit.
2. Publish/reject test messages from source.
3. Watch DLQ Ready stay 0 while the inbox logs every ID and DLQ ingress/ACK metrics rise.
4. Pause **solely the authorized lab consumer**, publish/reject another test message, and confirm DLQ Ready climbs.
5. Resume the lab consumer and reconcile logical event IDs without injecting fake duplicates.

**Pass:** Recognizes Ready=0 can simply indicate a healthy fast DLQ consumer.

### 21.1. Sample Observation Log Table

| Run | Trigger | Effective DLX / Key | Expected | Actual / Evidence |
| --- | --- | --- | --- | --- |
| DLX-A | Reject `false` | `lab.dead` / `dead.test` | DLQ receives, `reason=rejected` | (fill after run) |
| DLX-B | Reject `false` + bad key | Direct DLX / key miss | DLQ empty, `at-most-once` drop risk | (fill) |
| DLX-C | Policy vs. `x-args` | `x-DLX` overrides same key | Routes via `x-DLX` | (fill) |
| DLX-D | Requeue `true` | Valid DLX, non-DL trigger | Redelivers on source | (fill) |
| DLX-E | Message TTL | `message-ttl=2000` | `reason=expired` | (fill) |
| DLX-F | Classic `drop-head` | `max-length=2` | `reason=maxlen` | (fill) |
| DLX-G | Quorum `delivery-limit` | Valid DLX | `reason=delivery_limit` | (fill) |
| DLX-H | Quorum `at-least-once` | Target down then restored | Pending → DLQ receipt | (fill) |
| DLX-I | Spring retry | Requeue `true` then reject `false` | No DLX → enters DLX | (fill) |
| DLX-J | DLQ worker | DLQ ingress + consumer ACK | Ready=0 yet ID in inbox | (fill) |

**"Expected" represents theoretical behavior only.** Never mark PASS without live broker verification, and always note version-specific deviations.

## 22. Configuration Templates to Verify Pre-Deployment

### 22.1. Production-Like Policy for a Classic Source

```bash
# Illustrative only on lab vhost matching exact queue name.
rabbitmqctl set_policy -p orders_lab \
  ORDERS_FAILURE_DLX '^orders[.]process$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders"}' \
  --apply-to classic_queues --priority 20
```

This policy **only directs dead letters**—it defines no retry schedules, creates no exchanges/queues/bindings, and provides **no `at-least-once` guarantee**. Always deploy matching topology:

```text
exchange orders.dlx (direct, durable)
queue orders.dlq (durable, appropriate retention policy)
binding orders.dlx --dead.orders--> orders.dlq
source queue orders.process (durable, proper queue type)
```

### 22.2. Durable Dead-Lettering on a Quorum Source

```bash
rabbitmqctl set_policy -p orders_lab \
  ORDERS_QQ_SAFE '^orders[.]process[.]qq$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"dead.orders",
    "dead-letter-strategy":"at-least-once",
    "overflow":"reject-publish",
    "max-length":100000}' \
  --apply-to quorum_queues --priority 30
```

`100000` is **not** a universal production recommendation—size limits around event rates, payload sizes, replication overhead, retention, DLQ capacity, broker alarms, DL worker CPU/RAM, and target fault tolerance.

### 22.3. When to Declare Queues with `x-arguments` in Java

```java
Map<String, Object> arguments = Map.of(
    "x-dead-letter-exchange", "orders.dlx",
    "x-dead-letter-routing-key", "dead.orders"
);
channel.queueDeclare(
    "orders.process", true, false, false, arguments);
```

Valid when **creating brand-new queues** or matching existing declarations identically. RabbitMQ favors policies because editing hardcoded `x-dead-letter-exchange` on an existing queue raises `PRECONDITION_FAILED` on conflict. Never delete live queues to swap arguments without a migration plan preserving messages.

### 22.4. Dedicated DLQ Ownership and Retention

DLQs are **quarantines** for failed data, never infinite dumps:

- Who holds permission to **read/ack/purge/replay** the DLQ?
- Are TTL, max-length, disk budgets, and retention alerts set?
- Do business audit IDs and root failure reasons accompany parked events?
- Does replay enforce **idempotency** and attempt caps?
- Could broken routing bounce DLQ items back to source endlessly?
- Are target quorum/region failures handled cleanly?

**Never grant `.* .* .*` to every service** just to simplify DLX setup. Separate topology deployers from runtime apps and audit permissions via `rabbitmqctl list_user_permissions`.

## 23. Incident Handover Checklist: "DLX Not Receiving Messages"

| Category | Minimum Evidence Required to Close Incident |
| --- | --- |
| Scope | Vhost, source queue, queue type, target DLQ, broker version |
| Initial publish | Source exchange, routing key, confirm ACK/NACK/returns, event IDs |
| Trigger | Confirmed `requeue=false` reject, TTL expiry, `maxlen`, or delivery limit |
| Source config | `arguments` + effective user/operator policies, priorities, overrides |
| DLX | Exchange exists in same vhost with right type |
| Binding | Keys/headers/fanout route properly to target queue |
| Target | DLQ exists, durable/quorum healthy, limits, TTL/consumers checked |
| Permissions | Least-privilege topology/declare ACLs verified |
| Strategy | Classic/quorum, `at-most-once` vs. `at-least-once` |
| Durability | Persistent delivery mode, durable target, healthy quorum members |
| DL event audit | Source and DLQ/inbox `eventId`s, `x-death.reason`/`queue` |
| Loss assessment | Unrecoverable IDs vs. pending/source-replayable IDs documented |
| Spring behavior | ACK/NACK, requeue settings, converter error handler, retry/recoverers |
| RTO | Elapsed time from onset to restored flow |
| Backlog | Source/DLQ depths and oldest age back within SLO |
| Regression tests | Positive triggers + negative ACK/requeue cases pass |
| IaC drift | Policies, topology, and credentials updated in source of truth |
| Security | Zero leaked secrets; no unapproved purges or rewrites |
| Ownership | Change approver, runbook, follow-up owner, and deadlines recorded |

### 23.1. Sample Root-Cause Report

```text
Incident: DLX routing failure
UTC start: 2026-11-28T08:00:00Z
RabbitMQ node/version: rabbit@rmq1 / 4.4.x
Vhost: orders_lab
Source: orders.process (classic)
Trigger: basic.nack(requeue=false), reason=rejected
Effective DLX: orders.dlx (direct)
Effective DL routing key: orders.created
Observed DLQ binding: orders.dlx --dead.orders--> orders.dlq
Root cause: direct exchange routing key mismatch

Before mitigation:
  at-most-once strategy: yes
  accepted message IDs potentially affected: [audit reference]
  DLQ receipt IDs: [audit reference]
Mitigation:
  approved binding/policy fix, no queue purge
  test eventId dr-001 routed to DLQ
  x-death reason/queue validated
Result:
  RabbitMQ route restored
  backlog/business status verified
  data loss still subject to independent reconciliation
Action:
  CI topology/ACL test and dead-letter canary
```

This is a **hypothetical template**, not a real incident log; replace `[audit reference]` with internal links once verified. Never announce "zero data loss" solely because a new test event arrived in the DLQ—reconcile **every event affected prior to the fix**.

## 24. Common Misconceptions

### 24.1. "Throwing an exception makes RabbitMQ push to DLX"

False. RabbitMQ only speaks ACK/NACK/REJECT and queue expiry/limits. Java/Spring must translate exceptions into `requeue=false`; `requeue=true` simply loops back to source.

### 24.2. "Creating the DLX exchange is enough"

False. You need effective source queue config, matching vhost, matching binding, available target queue, and an actual dead-letter trigger.

### 24.3. "Creating a policy overrides all `x-arguments`"

False. Client-declared `x-dead-letter-exchange` normally **takes precedence** over the same key in user policies, and higher-priority policies win over lower ones.

### 24.4. "An empty DLQ proves nothing ever arrived there"

False. A DLQ worker may have ACKed it, DLQ TTL may have expired it, or `at-most-once` routing may have dropped it. Check ingress/ACK/`eventId` trails.

### 24.5. "Queue TTL equals message TTL"

False. `x-expires` deletes an idle queue as a whole without dead-lettering individual messages inside it.

### 24.6. "A 5-second TTL guarantees DLQ arrival at second 5"

False. Per-message TTL suffers head-of-line delays behind longer-lived head items, and active consumers can fetch/ACK messages before expiry.

### 24.7. "Publisher confirm ACK guarantees safe dead-lettering"

False. Confirms cover **initial publish** only; internal dead-lettering defaults to `at-most-once` unless configured for quorum `at-least-once`.

### 24.8. "`at-least-once` means zero duplicates in the DLQ"

False. Internal retries across partial fan-outs or uncertain confirms can emit duplicates—DLQ consumers still need `eventId` idempotency.

### 24.9. "Setting `at-least-once` alone suffices without `overflow` settings"

False. Quorum `at-least-once` strictly requires `overflow=reject-publish`. Leaving `drop-head` breaks preconditions, and reverting settings mid-incident drops retained dead letters.

### 24.10. "`x-death.count` counts total consumer executions"

False. `x-death` tracks dead-letter events per `{queue, reason}` pair; `basic.nack(requeue=true)` adds zero entries, while multi-hop DLQ messages aggregate multiple pairs.

### 24.11. "Setting `max-length` pushes overflowed new publishes to DLQ"

False by default. `drop-head` evicts oldest items; `reject-publish` NACKs new publishes without dead-lettering; only classic `reject-publish-dlx` dead-letters newly rejected items.

### 24.12. "Redeclaring a queue updates `x-DLX` safely"

False. Altered `x-arguments` trigger `406 PRECONDITION_FAILED` on existing queues; prefer policies or controlled data-preserving migrations.

### 24.13. "TTL retry topologies cannot lose messages"

False. Dead-letter cycles, broken routes, or `at-most-once` transfers can all drop messages. Prefer native quorum delayed retries where supported, or test bounded TTL topologies end-to-end.

### 24.14. "A majority quorum source keeps targets safe automatically"

False. Source durability protects the queue before dead-lettering, while target classic queues could be non-durable or target quorum queues could lose majority. Verify **both source and target durability/availability**.

## 25. Self-Check Questions

1. Is a DLX a queue or an exchange? Does it store messages itself?
2. What are the four conditions under which RabbitMQ 4.4 dead-letters a message?
3. Does `basicAck` send a message to the DLX?
4. How do `basicNack(tag, false, true)` and `basicNack(tag, false, false)` differ?
5. Does a Java listener throwing an exception guarantee RabbitMQ receives `requeue=false`?
6. Does closing a channel with unacked deliveries always dead-letter them?
7. Why does deleting a queue via `x-expires` fail to dead-letter every queued message?
8. A source queue matches a DLX policy yet declares a different `x-dead-letter-exchange` in queue arguments. Which usually wins?
9. When two policies match one queue, how does priority decide?
10. Why can adding a new high-priority DLX policy accidentally strip old TTL/max-length settings?
11. Can a source queue in `orders_lab` reference a DLX exchange in `/` directly?
12. A direct DLX binds `dead.orders`, and a message dead-letters with key `orders.created`. What happens?
13. When `dead-letter-routing-key` is omitted, which routing key(s) does RabbitMQ use?
14. How do `fanout`, `direct`, and `topic` behave differently when routing dead letters?
15. Why can `orders.dlx` exist while the DLQ receives zero messages?
16. Can an expired per-message-TTL message stall behind an unexpired message?
17. How do `x-message-ttl` and `expiration` differ?
18. If a consumer ACKs before expiration, does `expired` still trigger?
19. Does `x-expires` govern the queue or messages? What happens to data inside?
20. Under `overflow=drop-head`, are old messages or new publishes dropped on full queues?
21. Under `overflow=reject-publish`, what signal does a publisher with confirms receive?
22. Does quorum queues support `reject-publish-dlx`?
23. What does `x-death.reason=maxlen` indicate?
24. Is `x-death` an AMQP 0-9-1 header or an AMQP 1.0 annotation? What is its AMQP 1.0 equivalent?
25. Why doesn't `x-death.count` always equal listener invocation count?
26. Are `x-first-death-queue` and `x-last-death-queue` always identical in a retry loop?
27. How does quorum `delivery-limit` differ from rejecting with `requeue=false` on try one?
28. Without a DLX, what happens when a message exceeds quorum `delivery-limit`?
29. Why can quorum `at-most-once` lose messages when a DLX is missing?
30. What prerequisites are required for quorum `at-least-once` dead-lettering?
31. Why does `overflow=drop-head` break `at-least-once` guarantees?
32. When a target quorum DLQ loses majority, what does an `at-least-once` source quorum queue do with pending dead letters?
33. Why can `at-least-once` produce duplicates in the target DLQ?
34. What specific risk occurs when switching `at-least-once` to `at-most-once` mid-incident?
35. Will transient messages sent through a durable quorum source survive restarts once they land in a non-durable classic DLQ?
36. Why can a throwing Spring `@RabbitListener` keep redelivering forever instead of entering the DLQ?
37. How does Spring `acknowledge-mode=AUTO` differ from Java Client `autoAck=true`?
38. Which container decision does `AmqpRejectAndDontRequeueException` change?
39. Does `RepublishMessageRecoverer` automatically create `x-death`? Why or why not?
40. After fixing a DLX policy, what proof is needed before declaring full recovery with zero data loss?

## References

- [RabbitMQ 4.4 — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): four triggers, DLX policies/x-args, routing, cycles, internal confirm semantics, and `x-death`.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue TTL, per-message expiration, and head-of-line behavior.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, `overflow`, reject vs. dead-letter.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `delivery-limit`, `at-least-once` dead lettering, DL worker retries, failure boundaries.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): pattern matching, priorities, operator policies, precedence over `x-arguments`.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout/headers and binding routing rules.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`/`basic.nack`, confirms, and publish outcomes.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): configure/read/write checks on queue declarations with DLX.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel exceptions such as `403 ACCESS_REFUSED` and `406 PRECONDITION_FAILED`.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue, exchange, and node metrics and logs.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): exporters and detailed metrics.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): resource namespaces and permissions.
- [RabbitMQ — rabbitmqctl CLI](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues`, `list_exchanges`, `list_bindings`, `list_policies`, `set_policy`.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `basicReject`, `basicNack`, queue declarations, publisher confirms.
- [Spring AMQP — Resilience and Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): requeue policies, `AmqpRejectAndDontRequeueException`, retries.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler` and fatal conversion failures.
- [Spring AMQP — Receiving Messages / Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `@RabbitListener`, containers, acknowledgements.

**Takeaway:** When **a DLX receives no data**, never rush to alter policies or delete queues. First verify messages entered the source queue and **hit one of the four triggers**; then inspect **effective DLX config, vhost, exchange, routing key, bindings, and target availability**. Read `x-death` by `eventId` to trace real history, separate `nack(requeue=true)` from `false`, and remember **quorum `at-least-once`** retains messages on the source while targets stay unavailable. Declare success only after probing a **single `eventId` end-to-end (`source → DLX → DLQ`)** without loosening ACLs or losing backlogs, paired with proper replay/reconciliation.
