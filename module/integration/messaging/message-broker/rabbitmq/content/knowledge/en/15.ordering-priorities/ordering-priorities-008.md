# Message Priority and Configuration by Queue Type and RabbitMQ Version

> **Chapter:** Ordering and Priorities  
> **Lesson:** Message Priority and Configuration by Queue Type and RabbitMQ Version  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, routing, and send/receive mechanics via Java or Spring AMQP. Practical coverage includes publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Learning Objectives

An order-processing system receives multiple task types simultaneously: urgent fraud checks, normal order updates, and background analytics. To have urgent tasks **dispatched ahead of** less important queued messages, the publisher can set the AMQP message property `priority`. However, that **does not** automatically guarantee those tasks *finish first*—and how RabbitMQ interprets message priority **varies by queue type and broker version**.

After this lesson, you can:

1. Distinguish **message priority**, **consumer priority**, enqueue order, dispatch order, business ACK/commit order, and SLAs.
2. Configure a **classic priority queue** via `x-max-priority` when declaring the queue; set `BasicProperties.priority` when publishing in Java.
3. Explain why a classic queue ignores priority when `x-max-priority` is omitted, even if the publisher sets priority.
4. Compare quorum queue versions: **no priority before 4.0**, **two normal/high buckets at a 2:1 relative ratio in 4.0–4.2**, **32 strict levels (0–31) in 4.3+**.
5. Understand that `x-max-priority` **does not configure quorum queues**; quorum queues implement version-specific priority natively.
6. Predict how prefetch, competing consumers, in-flight Unacked deliveries, redelivery, TTL, max-length, and dead-lettering affect observed order.
7. Design anti-**starvation** strategies and split high/low queues when dedicated capacity per work class is needed.
8. Practice with Java 17/Maven and Spring AMQP: compare regular classic, classic priority, and quorum queues; verify queue type and broker version.
9. Use Management UI/CLI/API to verify actual configuration and report conditional findings without inferring system-wide FIFO from a single run.
10. Design publisher confirms, manual ACKs, event IDs/idempotency, and retries safely alongside priority queues in clusters.

**Acceptance criteria:** On a **fresh, empty classic queue** with `x-max-priority=4` and **no consumers**, publish `low(1)`, `medium(2)`, `high(4)` sequentially, then read deliveries with one sequential consumer: it normally receives **high → medium → low**. On a classic queue **without** `x-max-priority`, the same three publishes are normally read **low → medium → high**. On quorum queues, conclusions must be **version-labeled**, never blindly transferring classic expectations to quorum.

> **Lesson boundary:** "priority" means **dispatch preference among queued waiting messages**, not an absolute latency deadline, not a promise that a late high-priority message overtakes already-delivered low-priority messages, and not exactly-once business effects.

## 2. Separating Five Concepts Often Lumped Together as "Order"

```mermaid
flowchart LR
    P["Publisher"] -->|"1. Publish order"| E{"Exchange / routing"}
    E -->|"2. Enqueue order"| Q[("RabbitMQ Queue\npriority scheduling")]
    Q -->|"3. Dispatch order"| C1["Consumer A"]
    Q -->|"3. Dispatch order"| C2["Consumer B"]
    C1 -->|"4. Processing / DB commit"| DB[("Business DB")]
    C2 -->|"4. Processing / DB commit"| DB
    C1 -.->|"5. ACK order"| Q
    C2 -.->|"5. ACK order"| Q
```

| Concept | Meaning | What CANNOT Be Inferred |
|---|---|---|
| **Publish order** | Order in which producer calls `basicPublish`. | Business commit order across multiple producers/connections. |
| **Enqueue order** | Order in which the broker places messages into one queue. | That all queues see identical order across multiple publishers/routes. |
| **Dispatch order** | Order in which the broker **delivers** messages from the queue to consumers. | Task completion order at consumers. |
| **Completion/commit order** | Order in which DB/API side effects finish. | That one worker runs faster than another just because of priority. |
| **ACK order** | Order in which the broker receives consumer acknowledgements. | Not always equal to dispatch/commit order, especially with concurrency. |

Message priority can alter **dispatch order** of messages **still Ready**. It does not recall already-sent deliveries, preempt running CPU tasks, or reorder DB transactions.

### 2.1 Priority Is a Message Property, Not a Routing Key

Example payload:

```json
{
  "eventId": "evt-urgent-001",
  "eventType": "risk.review.requested",
  "orderId": "order-1001",
  "schemaVersion": 1
}
```

AMQP properties set by the publisher:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .messageId("evt-urgent-001")
        .contentType("application/json")
        .deliveryMode(2)
        .priority(4)
        .build();
```

- `priority=4` is an AMQP 0-9-1 message property.
- Routing key (e.g., `risk.review`) tells the exchange **which queue(s) receive the message**.
- `x-max-priority` (classic) defines how many **priority levels** the queue tracks for sorting.
- Consumer priority (`x-priority` on a consumer) is separate: it picks **which consumer gets priority for deliveries**, not payload importance.

### 2.2 One Message Can Route to Multiple Queues with Different Behavior

```text
Topic exchange "business.events"
  ├── classic normal queue (no x-max-priority)
  │   → behaves roughly FIFO under normal conditions
  ├── classic priority queue (x-max-priority=4)
  │   → schedules dispatch by message.priority
  └── quorum queue
      → semantics depend on RabbitMQ version
```

**The same publish** with `priority=4` can have **different dispatch orders** across the three queues. Exchanges do not "upgrade priority" by routing key; the **queue implementation** selects the next message.

## 3. Support Matrix by Queue Type and RabbitMQ Version

Always verify the **running broker version** before writing acceptance tests or migration plans.

| Queue Type / RabbitMQ Version | Message Priority | How Enabled | Key Semantics |
|---|---|---|---|
| **Classic**, priority-supporting releases | Yes, property range `0..255` | Queue argument `x-max-priority` positive integer `1..255` | Unset defaults to 0; values above maximum are clamped down to maximum. |
| **Standard Classic** (no `x-max-priority`) | **No prioritization** | No priority scheduling | Publishers may still attach the property, yet the queue ignores it during dispatch. |
| **Quorum before RabbitMQ 4.0** | **No message priorities** | Cannot be enabled via `x-max-priority` | Do not rely on priority for business SLAs. |
| **Quorum RabbitMQ 4.0–4.2** | Two buckets: **normal/high** | Supported automatically, **no** `x-max-priority` needed | Priorities `0..4` (or unset) are normal, `5..255` are high; served at roughly **2 high : 1 normal** ratio when both have backlog. |
| **Quorum from RabbitMQ 4.3+** | **Strict priority, 32 levels (0..31)** | Enabled by default, **no** `x-max-priority` needed | Values above 31 clamp to 31; unset priority defaults to **4**, with exceptions for redelivered/returned messages. |
| **RabbitMQ Streams** | **Not an AMQP priority queue** | Streams have separate ordering/offset/retention semantics | Design stream consumer groups/partitions rather than applying `x-max-priority` or classic dequeue logic. |

**Critical version info:** RabbitMQ **4.3**, released on **2026-04-23**, introduced 32 strict message priority levels for quorum queues. If an app runs on 4.0/4.1/4.2, assuming "quorum has 32 strict levels" is **false** for that node. RabbitMQ 3.13 (or pre-4.0) also lacks 4.x quorum priority behavior.

Version references:

- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority) (current docs).
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) (quorum mechanics).
- [RabbitMQ — 4.3 release announcement, 2026-04-23](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release).
- [RabbitMQ — Quorum Queues 4.1](https://www.rabbitmq.com/docs/4.1/quorum-queues) (two-bucket priority).

**Before upgrading:** upgrading Java/Spring client libraries alone does not change broker semantics. Message priority is executed by the broker and **depends on the queue leader/runtime's broker version**, so inspect cluster/node deployments, compatibility, and actual runtime behavior.

### 3.1 Decision Flowchart

```mermaid
flowchart TD
    A["Need message priority?"] --> B{"Queue type"}
    B -->|"Classic"| C{"Queue declares x-max-priority?"}
    C -->|"No"| D["No prioritization\nFIFO under basic conditions"]
    C -->|"Yes"| E["Classic priority queue\nclamped 0..max"]
    B -->|"Quorum"| V{"RabbitMQ version?"}
    V -->|"Before 4.0"| F["No message priority"]
    V -->|"4.0 - 4.2"| G["2 buckets normal/high\n2:1 fair share"]
    V -->|"4.3+"| H["32 strict levels 0..31\nunset = 4"]
    B -->|"Stream"| I["Offset/partition design\ndo not use AMQP queue priority"]
```

## 4. Classic Queue: Declaring `x-max-priority` and Setting the Property

### 4.1 Declaring a Priority Queue

```java
import com.rabbitmq.client.Channel;
import java.util.Map;

channel.queueDeclare(
        "lab.priority.classic.q",
        true,   // durable
        false,  // exclusive
        false,  // autoDelete
        Map.of(
                "x-queue-type", "classic",
                "x-max-priority", 4
        )
);
```

- `x-max-priority` **applies only to classic priority queues**; positive integer from 1 to 255.
- In practice, use **2–4 levels** (e.g., 0,1,2,3/4) rather than 100 or 255.
- A classic queue without `x-max-priority` **does not prioritize**, even when messages carry a `priority` property.
- Values sent above queue max are **clamped**: with `max=4`, property 8 is treated as 4.
- Messages lacking a priority property are treated by classic queues as **level 0**.
- Within the same priority without concurrency/requeue, dispatch typically preserves relative enqueue order; do not mistake this for a global strict FIFO guarantee.

### 4.2 Publishing with `BasicProperties.priority`

```java
AMQP.BasicProperties urgentProps =
        new AMQP.BasicProperties.Builder()
                .messageId("evt-urgent-001")
                .contentType("application/json")
                .deliveryMode(2)
                .priority(4)
                .build();

channel.basicPublish(
        "", // default exchange
        "lab.priority.classic.q",
        urgentProps,
        "{\"eventId\":\"evt-urgent-001\",\"level\":\"urgent\"}"
            .getBytes(java.nio.charset.StandardCharsets.UTF_8)
);
```

AMQP basic properties `priority` is an unsigned byte on the wire, so keep values in `0..255`. Java Client accepts an `Integer` on the builder, yet **never send out-of-range values** or assume the broker handles negative/huge numbers as desired.

### 4.3 Why Not Use Policies to Set `x-max-priority`?

RabbitMQ **does not support setting classic priority levels via dynamic policies**. Reason: priority levels define internal queue data structures at creation time and cannot be safely toggled dynamically like TTL or max-length policies on existing queues.

```bash
# RIGHT: x-max-priority declared at classic queue creation by client.
# CONCEPTUALLY WRONG: using set_policy to dynamically "upgrade"
# an existing classic queue into a priority queue.
```

If the queue already exists with different arguments, redeclaring to add `x-max-priority` triggers `406 PRECONDITION_FAILED` and closes the channel; **never delete a queue containing real orders just to change config**. See Section 14 for migration planning.

### 4.4 Cost Model: More Levels Mean More Overhead

Classic priority queues maintain internal sub-queue structures per priority level, increasing CPU, RAM, Erlang process counts, and management overhead. A max of 255 **does not mean you should use 255 levels**.

| Chosen Levels | Benefit | Cost / Risk |
|---|---|---|
| **2–4 levels** | Fits most business tiers, easy to test starvation. | Moderate overhead, easy to verify. |
| **5–10 levels** | Finer granularity in specialized domains. | Hard to distinguish real gain, extra memory/scheduling cost. |
| **Dozens/hundreds of levels** | Looks like finer control. | Significant overhead, hard to operate, still no completion order guarantee. |

Never map priority directly from order value or untrusted user input; use a bounded mapping so one tenant cannot monopolize the highest priority.

## 5. Quorum Queues Before RabbitMQ 4.0: No Message Priority

Quorum queues were built for durability/replication, and prior to **4.0**, message priorities were unsupported. If a publisher sends `BasicProperties.priority(9)`, do not expect priority-ordered dispatch.

```java
channel.queueDeclare(
        "lab.priority.quorum.q",
        true, false, false,
        Map.of("x-queue-type", "quorum")
);
```

This declares a quorum queue given proper permissions and version, yet **does not bring 4.3 priority semantics to a 3.x broker**. Depending on version, properties may be accepted without producing the desired prioritization.

**Approach on older brokers:** split queues by priority tier (`jobs.high`, `jobs.normal`), assign separate consumer capacity, or plan a broker upgrade with compatibility testing; never add `x-max-priority` to a quorum queue expecting to "enable" it.

## 6. Quorum RabbitMQ 4.0–4.2: Two Proportional Buckets, Not 32 Strict Levels

Versions 4.0, 4.1, and 4.2 implement two message priority buckets:

| Publisher AMQP `priority` | Quorum 4.0–4.2 Bucket |
|---|---|
| Unset | **Normal** |
| 0, 1, 2, 3, 4 | **Normal** |
| 5, 6, 7, ..., 255 | **High** |

When both buckets have waiting messages, the queue **proportionally favors** high:normal at roughly **2:1**. It does not distinguish 6 over 5 or 200 over 20, nor does it follow a "drain all high before any normal" rule.

```text
RabbitMQ 4.0–4.2, when both buckets have backlog:
  high, high, normal, high, high, normal, ...
(Conceptual 2:1 ratio; not a rigid per-message timeline in every run)
```

**Proportional fairness:** normal messages keep getting opportunities despite continuous high backlog. Real order still depends on prefetch, arrival timing, requeues, consumer concurrency, and enqueue details; never write tests asserting every group of 3 messages follows a fixed exact sequence.

### 6.1 `x-max-priority` Does Not Control These Two Buckets

On quorum 4.0–4.2, no `x-` argument is needed to enable priority. Adding `x-max-priority=4` **does not** turn a quorum queue into a 4-level classic queue and does not alter the normal/high threshold. Declare quorum queues with `x-queue-type=quorum` only, and attach priority properties when publishing.

### 6.2 Example: Migrating from Classic to Quorum

If a classic setup uses `x-max-priority=4` with levels 0/1/2/4, migrating to quorum 4.2 puts **all of them into the normal bucket**. The app will observe business priority tiers no longer differentiating.

Therefore check queue type and broker version **before migrating**; never assume "switching to quorum is strictly better just because it adds durability."

## 7. Quorum RabbitMQ 4.3+: 32 Strict Priority Levels

From RabbitMQ **4.3**, quorum queues provide **32 priority levels (0 through 31)** enabled by default.

- Higher priorities dispatch ahead of lower priorities among messages currently in the queue.
- Values above 31 are **clamped to 31**.
- **Unset `priority` defaults to level 4**, unlike classic's default of 0.
- **Do not use `x-max-priority`**; quorum queues always support 0–31 in this release.
- Management UI can display **message counts per priority**, aiding starvation investigation.
- **Returned messages (requeued via reject/nack/modify)** are an important exception: they enter a **returns queue** processed in returned order, **no longer sorted by original priority** per quorum 4.3 semantics.
- TTL scanning in quorum queues can operate per priority; do not blindly apply classic expired-head caveats as universal rules.

### 7.1 Comparing 4.2 and 4.3 with the Same Message Set

| Message | Property Priority | Quorum 4.2 | Quorum 4.3+ |
|---|---:|---|---|
| A | 1 | Normal | 1 |
| B | 4 | Normal | 4 |
| C | 5 | High | 5 |
| D | 8 | High | 8 |
| E | 31 | High | 31 |
| F | 80 | High | 31 (clamped) |
| G | Unset | Normal | 4 |

In 4.2, C/D/E/F **share the high bucket**. In 4.3+, E/F **share level 31** and precede D/C, then G/B, then A—as long as all are waiting and unaffected by returned messages/prefetch.

**Do not claim F (80) beats E (31):** both clamp to 31.

### 7.2 Upgrade Impact Is Not Just an API Change

When upgrading a cluster from 4.2 to 4.3:

- `priority=8` now **strictly precedes** `priority=5` instead of sharing a high bucket.
- A continuous stream of `priority=31` messages can **indefinitely starve** lower-priority messages unless intake limits or dedicated capacity exist.
- Messages without priority receive default **4**; check the effect on legacy events omitting the property.
- Returned messages do not keep original strict order; test NACK/redelivery separately.
- Stricter scheduling makes **normal/low SLOs** require closer monitoring.

Official sources: [RabbitMQ 4.3 highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release) and [Priority Support in Queues](https://www.rabbitmq.com/docs/priority).

## 8. Interactions Making Priority Differ from Completion Order

### 8.1 Prefetch and Unacked: Delivered Messages Are Not "Recalled"

Suppose a consumer already received 10 low-priority messages under `basic.qos(10)`; all 10 are Unacked. Then a publisher sends a high-priority message.

```text
Consumer prefetch=10
Unacked: L1 L2 L3 L4 L5 L6 L7 L8 L9 L10
Ready: H1(high priority)

→ H1 must wait for an ACK / freed prefetch slot.
→ The queue does not reclaim L1..L10 currently in flight.
```

With `prefetch=1`, a high-priority message still waits for one in-flight low message to finish/ACK, though fewer low messages occupy slots. Conversely, too low a prefetch hurts throughput when network RTT or handler latency is high.

**Choosing prefetch is a trade-off between throughput and urgent-message delay**, not simply "bigger prefetch equals faster."

### 8.2 Consumer Already Running When Queue Is Empty

If a consumer is idle and waiting, RabbitMQ dispatches messages immediately upon publish, so a low message can go straight to the consumer **before** a high message is published. Priority only reorders messages **queued and waiting together**. A lab must **publish all three messages before starting the consumer** to observe scheduler behavior clearly.

### 8.3 Competing Consumers and Completion Order

```text
Queue dispatch (by priority): H1 → M1 → L1
Consumer A receives H1, takes 8 seconds
Consumer B receives M1, takes 1 second
Consumer C receives L1, takes 200 ms

Completion: L1 → M1 → H1
```

You cannot infer from dispatch priority that "urgent jobs always finish first" when multiple workers, DB locks, API timeouts, or varying task durations exist.

### 8.4 Requeue/Redelivery

Consumer `basicNack(tag,false,true)` or connection loss before ACK returns messages to the queue. This can scramble order and create duplicate deliveries.

**Quorum 4.3 returned messages** follow a special rule: messages enter the returned queue in return order, **no longer sorted by original AMQP priority** inside that returned queue. Never rely on priority to force retries ahead of new messages.

### 8.5 TTL and Max-Length

- **Classic priority queue:** expired low-priority messages can remain counted in queue metrics until reaching the head of their priority sub-queue; they are not delivered to consumers once expired.
- **Quorum 4.3+** uses priority-aware TTL scans and does not share that exact classic limitation.
- **Queue max-length with `drop-head`:** RabbitMQ can evict messages from the head of the queue to stay within bounds; **high-priority messages can also be dropped** when newer low-priority messages arrive. Priority is **not a retention or anti-loss policy**.

### 8.6 Priority Does Not Solve External Side Effects

A consumer handling a `priority=31` payment that ACKs before DB commit can still lose the update. Conversely, committing to the DB and losing the consumer ACK causes redelivery and duplicate side effects. Publisher confirms, manual ACK after commit, and event ID/idempotency remain **orthogonal** to priority.

## 9. Single Priority Queue vs. Splitting Multiple Queues

Priority inside **one** queue works well when task classes share the same handler logic and need lightweight dispatch preference. However, when **isolated SLAs** are required—such as fraud alerts within 1 second while background notifications can wait 10 minutes—a single priority queue makes resource isolation and fairness difficult.

### 9.1 Starvation of Lower-Priority Tiers

```text
Queue holds:
  priority 31: H1,H2,H3,... arriving continuously
  priority 1:  L1,L2,L3,... waiting

Quorum 4.3+: strict high-priority scheduling
→ L1 can go un-dispatched indefinitely
as long as H messages remain ready.
```

RabbitMQ 4.3+ quorum uses strict scheduling: **there is no built-in quota** guaranteeing low gets a turn after N highs. Quorum 4.0–4.2's 2:1 ratio gives normal better progress; classic priority queues cycle across sub-queues to reduce absolute starvation, yet **still do not guarantee** low meets a latency SLA.

### 9.2 Three Queues with Isolated Worker Capacity

```mermaid
flowchart LR
    P["Producer"] --> R{"Routing by job class"}
    R --> HQ[("jobs.critical")]
    R --> MQ[("jobs.normal")]
    R --> LQ[("jobs.bulk")]
    HQ --> HC["Critical worker pool\nreserved capacity"]
    MQ --> MC["Normal worker pool"]
    LQ --> LC["Bulk worker pool"]
    HC --> D[("Business DB / API")]
    MC --> D
    LC --> D
```

Benefits:

- **Dedicated resources** can be reserved for critical workloads.
- Separate queue types, retry/DLQ, prefetch, and concurrency per tier.
- Clear backlog/oldest-age/SLO metrics per tier.
- Avoids sharing a priority scheduler when isolation needs are strict.

Trade-off: more queues, bindings, consumer processes, capacity planning, and operational config. You must also prevent the high tier from exhausting **shared downstream bottlenecks** (DB pools/API rate limits), as splitting queues alone does not isolate a shared backend.

### 9.3 Consumer Priority Is Not Message Priority

RabbitMQ also supports **consumer priorities**: a consumer/subscription can register with `x-priority`. The broker prefers **high-priority consumers** when dispatching messages, without reordering messages by `BasicProperties.priority`.

Java example:

```java
Map<String, Object> consumerArgs = Map.of(
        "x-priority", 10
);

channel.basicConsume(
        queueName,
        false,
        consumerArgs,
        (consumerTag, delivery) -> {
            // Process then ACK matching tag/channel.
            process(delivery.getBody());
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
        },
        consumerTag -> {
            System.out.println("Consumer cancelled: " + consumerTag);
        }
);
```

This is an **illustrative snippet**; `process` is application-defined and must commit before ACK. Consumer priority governs delivery allocation across eligible consumers, **not queue message priority defaults**. In RabbitMQ 4.x, quorum queues also support consumer priorities, with special rules when combined with Single Active Consumer.

### 9.4 Architecture Selection Table

| Requirement | Option to Consider | Why |
|---|---|---|
| Three levels urgent/normal/bulk sharing one handler and moderate load | Classic `x-max-priority=3/4` or quorum 4.3+ | Fewer queues, dispatch tuned via priority property. |
| Guaranteed reserved capacity per class | Multiple queues + dedicated worker pools | Prevents high traffic from taking all low slots. |
| Quorum 4.2 broker needing >2 tiers | Split queues or upgrade and test 4.3+ | Quorum 4.2 has only normal/high. |
| Continuous high stream while low needs an SLA | Multiple queues, app-level weighted scheduling | Quorum 4.3+ strict scheduling carries starvation risk. |
| Millions of events needing offset replay | RabbitMQ Streams / partitioned streams | Priority queues do not replace log replay. |
| Prefer healthier/primary workers to receive first | Consumer priority | Prioritizes consumers rather than reordering messages. |
| Preserve order per order/aggregate | Partition/route by aggregate key + cap concurrency | Priority can let a second message jump ahead of the first. |

## 10. Java 17 Lab — Observing Standard Classic, Classic Priority, and Quorum Queues

The lab uses **RabbitMQ Java Client 5.x** with isolated queues. It intentionally finishes publishing the sequence before draining so priority behavior can appear clearly.

### 10.1 Topology

```mermaid
flowchart TB
    P["Java Publisher\nBasicProperties.priority"] -->|"Default exchange"| F[("lab.priority.008.classic.fifo.q\nclassic, no priority")]
    P -->|"Default exchange"| C[("lab.priority.008.classic.priority.q\nclassic, x-max-priority=4")]
    P -->|"Default exchange"| Q[("lab.priority.008.quorum.q\nquorum, version-dependent priority")]
    F --> A["Lab read/ACK"]
    C --> A
    Q --> A
```

| Queue Name | Queue Type | Arguments | What It Demonstrates |
|---|---|---|---|
| `lab.priority.008.classic.fifo.q` | classic | `x-queue-type=classic`, no `x-max-priority` | Priority property **does not alter dispatch**. |
| `lab.priority.008.classic.priority.q` | classic | `x-queue-type=classic`, `x-max-priority=4` | Ready messages prioritize across levels 0..4. |
| `lab.priority.008.quorum.q` | quorum | `x-queue-type=quorum` | Same property, semantics depend on 3.x, 4.0–4.2, or 4.3+. |
| `lab.priority.008.prefetch.q` | classic | `x-queue-type=classic`, `x-max-priority=4` | Proves high must wait for already-delivered Unacked low when `prefetch=1`. |

Queues are **durable**; simulated events use persistent messages and publisher confirms. No background consumers run during setup/send. Queue names do not collide with other lessons; **never** modify/delete real application queues.

### 10.2 Program Commands

| Mode | Action |
|---|---|
| `setup-classic` | Declares the two comparison classic queues and the prefetch queue. |
| `setup-quorum` | Declares the separate quorum queue; **omits** `x-max-priority`. |
| `broker-version` | Prints the broker version from connection properties to set expectations. |
| `send fifo` | Sends `LOW(1)`, `MEDIUM(2)`, `HIGH(4)` to classic FIFO. |
| `send priority` | Sends the same three messages to classic priority. |
| `send quorum` | Sends the same three messages to quorum (check version). |
| `send-buckets quorum` | Sends multiple normal/high messages illustrating 4.0–4.2 buckets. |
| `send-unset priority` / `send-unset quorum` | Sends unset-priority, priority 1, and priority 2 messages to compare queue-type defaults. |
| `inspect <alias>` | Passive-declares queue and prints Ready and consumer subscription counts. |
| `read <alias>` | Reads/ACKs Ready messages sequentially, printing body/original priority; **mutates queue**. |
| `prefetch-demo` | Delivers low and holds it Unacked; publishes high, then releases ACK gate to show high waited for a slot. |

### 10.3 Maven Project

```text
rabbitmq-message-priority-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── MessagePriorityLab.java
```

Illustrative Java 17 `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-message-priority-lab</artifactId>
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

Dependency versions are illustrative for learning; real projects should use managed versions/BOMs and check security compatibility, Java client, and broker releases.

### 10.4 Before Running: Verify Exact Broker Version

```bash
rabbitmqctl version
rabbitmq-diagnostics status
```

Or check the connected node version in Management UI. Clusters can run mixed versions during rolling upgrades; never assert strict-priority conclusions before verifying the queue leader/cluster is on a supported version.

**Never attempt to force RabbitMQ 4.3 quorum semantics onto a 4.2 broker via `x-` arguments.** The lab prints the broker version, while setting expectations according to actual version support remains your responsibility.

## 11. Java Code — From Topology to Publisher Confirms

Save **the code blocks in Sections 11.1–11.3** consecutively into **one file** `src/main/java/demo/MessagePriorityLab.java`. The first block opens the class and the last closes it. To avoid masking priority behavior, the code waits for publisher confirm after each message and starts no consumer until the publish batch completes.

### 11.1 Class, Connection, and Queue Declarations

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicBoolean;

public final class MessagePriorityLab {

    private static final String PREFIX = "lab.priority.008.";
    private static final String CLASSIC_FIFO =
            PREFIX + "classic.fifo.q";
    private static final String CLASSIC_PRIORITY =
            PREFIX + "classic.priority.q";
    private static final String QUORUM =
            PREFIX + "quorum.q";
    private static final String PREFETCH =
            PREFIX + "prefetch.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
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
        return cf;
    }

    private static String queueName(String alias) {
        return switch (alias) {
            case "fifo" -> CLASSIC_FIFO;
            case "priority" -> CLASSIC_PRIORITY;
            case "quorum" -> QUORUM;
            case "prefetch" -> PREFETCH;
            default -> throw new IllegalArgumentException(
                    "Unknown queue alias: " + alias);
        };
    }

    private static void setupClassic(Channel channel)
            throws Exception {

        channel.queueDeclare(
                CLASSIC_FIFO, true, false, false,
                Map.of("x-queue-type", "classic"));

        channel.queueDeclare(
                CLASSIC_PRIORITY, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-max-priority", 4));

        channel.queueDeclare(
                PREFETCH, true, false, false,
                Map.of(
                        "x-queue-type", "classic",
                        "x-max-priority", 4));

        System.out.println(
                "Declared CLASSIC FIFO, CLASSIC PRIORITY and PREFETCH");
    }

    private static void setupQuorum(Channel channel)
            throws Exception {

        channel.queueDeclare(
                QUORUM, true, false, false,
                Map.of("x-queue-type", "quorum"));

        System.out.println(
                "Declared QUORUM without x-max-priority");
    }

    private static void brokerVersion(Connection connection) {
        Object version =
                connection.getServerProperties().get("version");
        System.out.println("RabbitMQ server version=" + version);
        System.out.println(
                "Verify major/minor and queue type before "
                + "asserting quorum priority behavior.");
    }

    private static AMQP.BasicProperties properties(
            String eventId, Integer priority) {

        AMQP.BasicProperties.Builder b =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2);

        if (priority != null) {
            if (priority < 0 || priority > 255) {
                throw new IllegalArgumentException(
                        "priority outside AMQP 0..255");
            }
            b.priority(priority);
        }
        return b.build();
    }

    private static String body(String eventId, Integer priority) {
        String label = priority == null
                ? "unset"
                : Integer.toString(priority);

        return """
                {"eventId":"%s","declaredPriority":"%s"}
                """.formatted(eventId, label).trim();
    }
```

### 11.2 Publisher with Confirms and Mandatory Returns

```java
    private static void sendBatch(
            Connection conn,
            String alias,
            String mode) throws Exception {

        String queue = queueName(alias);

        try (Channel channel = conn.createChannel()) {
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);

            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN messageId="
                        + message.getProperties().getMessageId()
                        + " reason=" + message.getReplyText());
            });

            Integer[] values;
            if ("send".equals(mode)) {
                values = new Integer[] {1, 2, 4};
            } else if ("send-unset".equals(mode)) {
                values = new Integer[] {null, 1, 2};
            } else if ("send-buckets".equals(mode)) {
                values = new Integer[] {1, 6, 2, 8, 3, 30, 4, 12};
            } else {
                throw new IllegalArgumentException(
                        "Unknown publishing mode: " + mode);
            }

            for (int i = 0; i < values.length; i++) {
                Integer priority = values[i];
                String eventId =
                        mode + "-" + alias + "-M" + (i + 1);

                returned.set(false);

                channel.basicPublish(
                        "",           // default exchange
                        queue,        // route directly by queue name
                        true,         // mandatory
                        properties(eventId, priority),
                        body(eventId, priority)
                                .getBytes(StandardCharsets.UTF_8));

                channel.waitForConfirmsOrDie(5_000);

                if (returned.get()) {
                    throw new IllegalStateException(
                            "Message was unroutable: " + eventId);
                }
                System.out.println(
                        "Confirmed publish: " + eventId
                        + " priority=" + priority);
            }
        }
    }

    private static void inspect(Channel channel, String alias)
            throws Exception {
        String queue = queueName(alias);
        AMQP.Queue.DeclareOk info =
                channel.queueDeclarePassive(queue);

        System.out.println(
                queue + ": Ready=" + info.getMessageCount()
                + ", consumer subscriptions="
                + info.getConsumerCount());

        System.out.println(
                "Ready != Total; use Management UI/CLI/API "
                + "to inspect Unacked and effective queue arguments.");
    }

    private static void readAndAck(
            Channel channel, String alias) throws Exception {

        String queue = queueName(alias);

        System.out.println(
                "Reading (and ACKing!) messages from " + queue);

        int received = 0;
        while (received < 100) {
            GetResponse delivery = channel.basicGet(queue, false);
            if (delivery == null) {
                break;
            }

            Integer priority =
                    delivery.getProps().getPriority();

            String body = new String(
                    delivery.getBody(),
                    StandardCharsets.UTF_8);

            System.out.printf(
                    "Received #%d, priority property=%s, "
                    + "redelivered=%s, body=%s%n",
                    received + 1,
                    priority == null ? "unset" : priority.toString(),
                    delivery.getEnvelope().isRedeliver(),
                    body);

            // Lab has no DB business side effects:
            // ACK after reading to clear the delivery.
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            received++;
        }

        System.out.println(
                "Received and ACKed " + received + " lab messages");
    }
```

**Distinction:** a publisher confirm ACK only states the broker confirmed the publish; it does **not** mean a consumer processed it. Lab `read` is a queue-consuming operation; **never use `read` on real queues**.

**Lab callback limit:** sending one publish per loop and awaiting confirms lets `AtomicBoolean returned` suffice for illustration. With many in-flight production publishes, correlate `basic.return` via message ID and publisher confirms via channel sequence number or Spring `CorrelationData`; never use a global boolean across concurrent messages.

### 11.3 Remaining Java Code — Prefetch Demo, CLI, and Closing Class

```java
    private static void sendSingle(
            Connection conn,
            String queue,
            String eventId,
            int priority) throws Exception {

        try (Channel publisher = conn.createChannel()) {
            publisher.confirmSelect();
            publisher.basicPublish(
                    "", queue, true,
                    properties(eventId, priority),
                    body(eventId, priority)
                            .getBytes(StandardCharsets.UTF_8));
            publisher.waitForConfirmsOrDie(5_000);
        }
    }

    private static void prefetchDemo(Connection conn)
            throws Exception {

        try (Channel consumer = conn.createChannel()) {
            AMQP.Queue.DeclareOk before =
                    consumer.queueDeclarePassive(PREFETCH);

            if (before.getMessageCount() != 0
                    || before.getConsumerCount() != 0) {
                throw new IllegalStateException(
                        "Prefetch lab queue must be empty "
                        + "and have no other subscribers");
            }

            consumer.basicQos(1);
            sendSingle(conn, PREFETCH, "prefetch-low", 1);

            CountDownLatch firstSeen = new CountDownLatch(1);
            CountDownLatch allowAck = new CountDownLatch(1);
            CountDownLatch secondDone = new CountDownLatch(1);
            AtomicInteger received = new AtomicInteger();

            String consumerTag = consumer.basicConsume(
                    PREFETCH, false,
                    (tag, delivery) -> {
                        int n = received.incrementAndGet();

                        System.out.println(
                                "Consumer delivery #" + n
                                + " ID="
                                + delivery.getProperties().getMessageId()
                                + " priority="
                                + delivery.getProperties().getPriority());

                        if (n == 1) {
                            firstSeen.countDown();
                            try {
                                // Only allow ACK when user presses Enter
                                allowAck.await(60, TimeUnit.SECONDS);
                            } catch (InterruptedException ie) {
                                Thread.currentThread().interrupt();
                            }
                        }

                        consumer.basicAck(
                                delivery.getEnvelope().getDeliveryTag(),
                                false);

                        if (n == 2) {
                            secondDone.countDown();
                        }
                    },
                    tag -> System.out.println(
                            "Consumer cancelled: " + tag));

            if (!firstSeen.await(10, TimeUnit.SECONDS)) {
                allowAck.countDown();
                throw new IllegalStateException(
                        "No initial LOW delivery");
            }

            // Once LOW is delivered yet Unacked,
            // HIGH cannot preempt the prefetch=1 slot.
            sendSingle(conn, PREFETCH, "prefetch-high", 4);

            AMQP.Queue.DeclareOk after =
                    consumer.queueDeclarePassive(PREFETCH);
            System.out.println(
                    "HIGH Ready=" + after.getMessageCount()
                    + "; LOW still Unacked. Press Enter to ACK LOW.");

            System.in.read(); // requires interactive terminal
            allowAck.countDown();

            if (!secondDone.await(10, TimeUnit.SECONDS)) {
                System.err.println(
                        "HIGH delivery not observed in time");
            }

            consumer.basicCancel(consumerTag);
        }
    }

    private static void usage() {
        System.out.println("""
            Usage:
              MessagePriorityLab setup-classic
              MessagePriorityLab setup-quorum
              MessagePriorityLab broker-version
              MessagePriorityLab send fifo|priority|quorum
              MessagePriorityLab send-unset priority|quorum
              MessagePriorityLab send-buckets quorum
              MessagePriorityLab inspect fifo|priority|quorum|prefetch
              MessagePriorityLab read fifo|priority|quorum|prefetch
              MessagePriorityLab prefetch-demo
            """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length < 1 || args.length > 2) {
            usage();
            return;
        }

        String mode = args[0];

        boolean withAlias =
                mode.equals("send")
                || mode.equals("send-unset")
                || mode.equals("send-buckets")
                || mode.equals("inspect")
                || mode.equals("read");

        if ((withAlias && args.length != 2)
                || (!withAlias && args.length != 1)) {
            usage();
            return;
        }

        try (Connection conn = factory().newConnection();
             Channel admin = conn.createChannel()) {

            switch (mode) {
                case "setup-classic" -> setupClassic(admin);
                case "setup-quorum" -> setupQuorum(admin);
                case "broker-version" -> brokerVersion(conn);

                case "send", "send-unset", "send-buckets" -> {
                    String alias = args[1];

                    if (mode.equals("send-unset")
                            && alias.equals("fifo")) {
                        throw new IllegalArgumentException(
                                "send-unset: priority or quorum only");
                    }
                    if (mode.equals("send-buckets")
                            && !alias.equals("quorum")) {
                        throw new IllegalArgumentException(
                                "send-buckets: quorum only");
                    }

                    sendBatch(conn, alias, mode);
                }

                case "inspect" -> inspect(admin, args[1]);
                case "read" -> readAndAck(admin, args[1]);
                case "prefetch-demo" -> prefetchDemo(conn);
                default -> usage();
            }
        }
    }
}
```

**Lab limits:** `read` consumes and ACKs up to 100 messages—it is not a peek. `prefetch-demo` intentionally holds the LOW callback unacked and may proceed immediately if stdin is non-interactive. These queues belong solely to the lab; never purge/delete or disrupt real environments. In production apps, never block a consumer callback on stdin and never share a channel across concurrent threads without coordination.

## 12. Running the Lab and Verifying by Queue Type/Version

### 12.1 Configuring Test Credentials

By default the Java code connects to `127.0.0.1:5672`, vhost `/`, `guest/guest`. RabbitMQ normally restricts `guest` to loopback access; for an isolated test environment:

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

Never commit real passwords to Git/source code; prefer secret managers/TLS. Use a dedicated test vhost and avoid colliding with queue names from other modules.

### 12.2 Check Broker Version Before Predicting Order

From the Maven directory containing `pom.xml`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args=broker-version
```

Example output (not an actual version check from your machine):

```text
RabbitMQ server version=4.3.0
Verify major/minor and queue type before asserting quorum priority behavior.
```

On a 4.2 broker, **do not** expect 32-level strict priority. Cross-check with `rabbitmqctl version` or Management UI.

### 12.3 Classic FIFO: Priority Property Does Not Enable Priority Scheduling

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args=setup-classic

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send fifo"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="inspect fifo"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read fifo"
```

On a freshly declared empty lab queue with no other consumers, `send fifo` publishes **LOW(1), MEDIUM(2), HIGH(4)** before `read`. Standard classic FIFO delivers **LOW → MEDIUM → HIGH**, even though the messages carry priority properties.

### 12.4 Classic Priority: HIGH Before MEDIUM Before LOW

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send priority"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read priority"
```

When `x-max-priority=4` and all three messages are Ready before consuming, expect **HIGH(4) → MEDIUM(2) → LOW(1)**.

**Do not extrapolate DB commit order** when real systems have multiple differing consumers, API latencies, or redeliveries.

### 12.5 Quorum: Same Batch, Three Version Tiers

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args=setup-quorum

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send quorum"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read quorum"
```

| Broker Version | Expectation for LOW(1), MEDIUM(2), HIGH(4) |
|---|---|
| Before 4.0 | No quorum priority; do not expect reordering. |
| 4.0–4.2 | All three fall into **normal**; no strict 1/2/4 differentiation. |
| 4.3+ | Three distinct levels, normally **4 → 2 → 1** when all Ready with no returned messages. |

The quorum queue may retain old messages from prior runs; run `inspect quorum` and read/clean only owned lab queues to keep measurements clean.

### 12.6 Quorum 4.0–4.2: Testing Normal/High Buckets

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send-buckets quorum"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read quorum"
```

The batch sends `1,6,2,8,3,30,4,12` sequentially. On 4.0–4.2, `1/2/3/4` are normal and `6/8/30/12` are high; high receives **proportional** preference around 2:1 when both buckets hold backlog. This is **not** a small-batch exact-order assertion test; measuring the ratio requires larger message counts and repeated runs in an isolated environment.

On 4.3+, values map to strict priorities 1/2/3/4/6/8/12/30—fundamentally different behavior from 4.2.

### 12.7 Classic and Quorum Default Priorities Differ

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send-unset priority"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read priority"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="send-unset quorum"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args="read quorum"
```

This batch sends **A with unset priority**, B priority=1, C priority=2. Ensure each queue is **empty before sending**.

| Queue | Effective Priority of A | Expected Order |
|---|---:|---|
| Classic priority max=4 | 0 | C(2), B(1), A(0). |
| Quorum 4.0–4.2 | Normal | A/B/C all normal; no strict 3-level order. |
| Quorum 4.3+ | 4 | A(4), C(2), B(1). |

This is why migrating to quorum 4.3+ requires auditing producers that **omit priority**. Those messages can dispatch ahead of priority 1/2 messages even though classic priority queues placed them lower.

### 12.8 Prefetch Demo

On a fresh classic priority prefetch queue with no other consumers:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.MessagePriorityLab \
  -Dexec.args=prefetch-demo
```

The code publishes LOW(1), the consumer takes LOW and holds **Unacked=1** with `basicQos(1)`, and then it publishes HIGH(4).

While waiting for Enter:

```text
Prefetch queue:
  Ready=1   (HIGH still waiting)
  Unacked=1 (LOW currently processing)
  Total=2
```

Upon pressing Enter, LOW ACKs, freeing the prefetch slot, and only then can HIGH be delivered. **Priority does not preempt already-issued deliveries.**

### 12.9 Running Modes in PowerShell

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=setup-classic"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=send priority"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=read priority"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=broker-version"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=setup-quorum"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=send quorum"

mvn -q compile exec:java "-Dexec.mainClass=demo.MessagePriorityLab" "-Dexec.args=read quorum"
```

If stdin is non-interactive, `prefetch-demo` may blow past the pause immediately; use a real terminal or debugger to observe Unacked.

### 12.10 Acceptance Table

| Scenario | What Must Hold | What Must NOT Be Inferred |
|---|---|---|
| Classic without `x-max-priority` | Priority property does not alter scheduling. | Global FIFO across multiple producers/consumers. |
| Classic with `x-max-priority` | When messages are all Ready, high is preferred. | High always commits business state before low. |
| Quorum before 4.0 | No message priority. | Setting `x-max-priority` enables the feature. |
| Quorum 4.0–4.2 | Two buckets normal/high, ~2:1 relative preference. | 32 strict levels. |
| Quorum 4.3+ | Strict 0–31, unset=4, >31 clamped. | Returned messages stay sorted by original priority. |
| `prefetch=1` | High waits on already-delivered Unacked low. | Priority can recall issued deliveries. |
| Consumer NACK/requeue | Can alter ordering. | Message was never processed by business logic. |

## 13. Spring AMQP: Declaring Queues and Sending Messages with Priority

In Spring Boot/Spring AMQP, **queue configuration** and **message properties** are two separate steps. Setting priority in `RabbitTemplate` alone will not turn a classic queue into a priority queue.

### 13.1 Two Queue Beans of Different Types

```java
import java.util.Map;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriorityTopologyConfig {

    @Bean
    Queue classicPriorityQueue() {
        return new Queue(
                "lab.priority.008.spring.classic.q",
                true, false, false,
                Map.of(
                    "x-queue-type", "classic",
                    "x-max-priority", 4
                )
        );
    }

    @Bean
    Queue quorumQueue() {
        return new Queue(
                "lab.priority.008.spring.quorum.q",
                true, false, false,
                Map.of("x-queue-type", "quorum")
        );
    }
}
```

These beans can be declared by `RabbitAdmin`/`AmqpAdmin` if Spring auto-declaration is enabled and the account holds configure permissions. In production, topology can be managed via infrastructure provisioning; **never redeclare an existing queue with different arguments** as `406 PRECONDITION_FAILED` can occur.

Specifically: `x-max-priority` is **classic only**. Quorum queues natively follow RabbitMQ version semantics without opt-in properties.

### 13.2 Publisher Setting `MessageProperties.priority`

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PriorityPublisher {

    private final RabbitTemplate template;

    public PriorityPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData send(
            String queueName, String eventId,
            String json, int priority) {

        if (priority < 0 || priority > 255) {
            throw new IllegalArgumentException(
                    "AMQP priority out of range");
        }

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
        properties.setDeliveryMode(
                MessageDeliveryMode.PERSISTENT);
        properties.setPriority(priority);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8),
                properties);

        CorrelationData correlation =
                new CorrelationData(eventId);

        template.send(
                "",         // default exchange
                queueName,
                message,
                correlation);

        return correlation; // Does NOT mean broker confirmed yet!
    }
}
```

Confirms/returns config in Spring Boot:

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5672
    virtual-host: /
    username: lab-admin
    password: ${RABBITMQ_PASS}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`${RABBITMQ_PASS}` here is a placeholder for a secret from your application's environment/secret manager. In Spring Boot use the `RABBITMQ_PASS` variable with matching placeholder syntax; never commit passwords to files.

**Note:** `RabbitTemplate.send` returns before publisher confirms arrive. Production must track `CorrelationData` outcomes, mandatory returns, timeouts/UNKNOWN, and durable outbox/retries. A confirm ACK neither proves consumer business commit nor ensures a message survives `drop-head`/TTL eviction forever.

### 13.3 Prefetch and Manual ACK in Spring

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriorityListenerConfig {

    @Bean("priorityManualFactory")
    SimpleRabbitListenerContainerFactory priorityFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(1);
        f.setConcurrentConsumers(1);
        f.setMaxConcurrentConsumers(1);
        return f;
    }
}
```

`prefetch=1` is solely to demonstrate clearly how one Unacked low can block a high. In production, tune prefetch based on latency, throughput, and DB/API capacity rather than hardcoding blindly without measurement.

Listener illustrating ACK after commit:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class PriorityListener {

    private final IdempotentJobService business;

    public PriorityListener(IdempotentJobService business) {
        this.business = business;
    }

    @RabbitListener(
            queues = "lab.priority.008.spring.classic.q",
            containerFactory = "priorityManualFactory")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId =
                message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Can reject to DLX/quarantine once configured.
            channel.basicReject(tag, false);
            return;
        }

        // Application-implemented service committing transaction
        // + idempotency marker before returning cleanly.
        business.commitOnce(eventId, message.getBody());

        channel.basicAck(tag, false);
    }
}
```

**Sample code limits:** `IdempotentJobService` is an application-implemented service/interface; `commitOnce` must execute via a Spring transaction proxy, recording `processed_events` and business updates in the same DB transaction. Explicit DB/container error handling, backoff, NACK/requeue, or DLQ routing must be configured for `MANUAL` mode. Never copy a snippet lacking error handling into production. Even with DB commit before ACK, lost ACKs still cause redeliveries; the `priority` property **never replaces idempotency**.

**Distinction:** Spring `AcknowledgeMode.AUTO` normally has the container ACK after listener success, unlike Java Client `autoAck=true` where the broker does not wait for handler completion.

## 14. Monitoring, Operations, and Classic → Quorum Migration

### 14.1 Checking Actual Configuration

```bash
rabbitmqctl version
rabbitmqctl list_queues -p / \
  name type arguments messages_ready \
  messages_unacknowledged consumers
```

If RabbitMQ runs in Docker container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name type arguments messages_ready \
  messages_unacknowledged consumers
```

Verify: queue name/vhost, classic vs. quorum, classic `x-max-priority` value, actual RabbitMQ broker version, Ready/Unacked counts, prefetch, requeues, and TTL/overflow policies.

Never confuse **Java Client version** with **RabbitMQ broker version**. Quorum priority scheduling is executed by the broker; upgrading client dependencies alone will not enable 4.3 features.

### 14.2 Management UI

In RabbitMQ Management UI (typically `http://127.0.0.1:15672`) → **Queues and Streams** → select queue in vhost.

| Field/Metric | Meaning |
|---|---|
| Queue type / arguments | Verify classic `x-max-priority` vs. quorum. |
| Ready / Unacked / Total | Waiting backlog, issued deliveries, total queued. |
| Consumers / prefetch | Spot high blocked behind Unacked low. |
| Deliver/Get/Ack rates | Confirm messages are being delivered and handled. |
| Redelivery | Spot requeues scrambling order. |
| TTL/max-length/DLX | Check whether high-priority messages are dropped/expired. |
| Quorum 4.3+ per-priority counts | Track backlog per priority level and starvation. |

Per documentation, from 4.3 Management UI can display **per-priority message counts** on quorum queues. Do not assume every broker version/exporter exposes identical metric names.

### 14.3 HTTP API

Vhost `/` URL-encodes as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.priority.008.classic.priority.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.priority.008.quorum.q"
```

Abbreviated JSON example for the classic priority queue:

```json
{
  "name": "lab.priority.008.classic.priority.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 3,
  "messages_unacknowledged": 0,
  "arguments": {
    "x-queue-type": "classic",
    "x-max-priority": 4
  }
}
```

Numbers are point-in-time illustrations; Management HTTP API calls need proper credentials—never treat HTTP 401/403 as evidence a queue lacks priority. CLI/UI only reflect broker state, never guaranteeing business commit order.

### 14.4 Metrics to Track

| Metric | Purpose |
|---|---|
| `queue_ready_by_priority` (if supported) | View high/low backlog levels. |
| `oldest_wait_age_by_class` | Alert when low starves even while high progresses. |
| `dispatch_latency_by_class` | Time from enqueue to delivery. |
| `business_completion_latency_by_class` | End-to-end SLA; distinct from dispatch latency. |
| `unacked_count` and prefetch saturation | High waiting because consumers already hold low. |
| `consumer_redelivery_total` | Requeues and unstable order. |
| `publisher_confirm_latency` | Is the broker confirming slowly? |
| `expired_total` / `dlq_depth` | Priority does not prevent TTL/overflow eviction. |
| `duplicate_event_total` | Idempotency hits from publisher retries/redeliveries. |

These metric names are **dashboard/exporter suggestions**, not claims that RabbitMQ emits all series under those exact names natively. Avoid high-cardinality event IDs as metric labels; put them in access-controlled structured logs/traces.

### 14.5 Migration Cannot Be Done by Redeclaring the Queue

Changing from classic to quorum changes the **queue type and storage/scheduling engine**, not merely an argument on an existing queue:

1. **Inventory:** record `x-max-priority`, sent priority values (including unset), producers/consumers, vhost, and backlog.
2. **Target version:** distinguish quorum 4.2 two-bucket vs. 4.3+ 32 strict levels.
3. **Mapping:** if classic used 0/1/2/4, quorum 4.2 groups all up to 4 into normal; quorum 4.3 distinguishes them yet defaults unset to 4.
4. **Create a new queue:** give it a new name, `x-queue-type=quorum`; **omit `x-max-priority`**.
5. **Routing cutover:** coordinate exchanges/bindings, publishers, consumers, and idempotent redrives. If dual-publishing, consumers need unique event IDs.
6. **Canary/test:** publish batches before consuming; test high/normal/low, unset, prefetch, returned/requeue, TTL, and overflow.
7. **Load/HA:** measure throughput, quorum replication, CPU/disk, priority starvation, and SLAs.
8. **Rollback:** preserve audit trails and drain remaining events from the old queue; never purge production data to "clean up a migration."
9. **Monitor:** alert per priority class and oldest age, not solely queue totals.

In particular, **4.3 strict priority can starve normal/low indefinitely** under continuous high traffic; a broker version upgrade alone can alter business fairness without changing a single line of Java.

### 14.6 Security and Multi-Tenant Fairness

Publisher-assigned priorities can be abused if external callers arbitrarily request maximum values. Enforce server-controlled mappings:

```java
int mapPriority(String trustedTier, boolean authorizedEmergency) {
    if (authorizedEmergency) {
        return 4;
    }
    return "premium".equals(trustedTier) ? 2 : 1;
}
```

This simple example **does not** replace authentication/authorization. Production needs per-tenant quotas/rate limits, auditing of emergency privileges, and protection of shared downstream resources (DB pools/API limits) so one tenant's priority traffic cannot starve others. Avoid placing PII/credentials in routing keys, event IDs, or logs.

## 15. Troubleshooting Common Bugs and Misconceptions

| Symptom or False Belief | Possible Real Cause | Resolution |
|---|---|---|
| Publisher sets `priority`, yet classic still reads FIFO | Classic queue **lacks `x-max-priority`**. | Check arguments; create new queue/migrate if needed. |
| Redeclaring classic priority queue throws `406 PRECONDITION_FAILED` | Queue with same name already exists with different arguments. | Never delete data queues; provision new topology. |
| `set_policy` fails to turn classic into priority queue | RabbitMQ **does not support `x-max-priority` via dynamic policies**. | Declare at queue creation; do not confuse with TTL/max-length policies. |
| `priority=200` performs no better than 4 on classic max=4 | Priorities above maximum are clamped. | Restrict mapping to 0..4. |
| Quorum 4.2 does not distinguish 6 from 30 | Both land in the high bucket. | Split queues or upgrade to 4.3+ after testing. |
| Quorum 4.2 does not distinguish 1 from 4 | Both land in the normal bucket. | Do not write tests expecting 4 strict levels. |
| Quorum 4.3 dispatches unset messages ahead of priority 2 | Unset defaults to 4, not 0. | Publishers should set the property explicitly. |
| Quorum 4.3 continuous high starves low | Strict priority allows starvation. | Separate queues/capacity; monitor oldest waiting age. |
| High-priority message still waiting for consumer | Unacked lows fill prefetch slots. | Adjust prefetch and concurrency; do not expect preemption. |
| Low finishes processing before high | Multiple consumers, different job durations. | Separate dispatch latency from business completion latency. |
| Priority order changes after `basicNack` | Requeue/returned messages have distinct semantics, especially quorum 4.3. | Test retries separately with idempotency; do not assert fixed order. |
| Low exceeded TTL yet metrics still show it on classic | Classic priority expiry may wait until messages reach head. | Track TTL and dead-letter rates; do not treat as deliverable. |
| High message dropped when queue full | `max-length/drop-head` enforces queue retention policy, not business importance. | Choose suitable overflow policy and durable producer outbox. |
| Expecting consumer `priority=10` to boost message priority | `x-priority` on subscription prioritizes consumer, not messages. | Use `BasicProperties.priority` and right queue config. |
| Quorum lacks per-priority counts | Broker version/UI/exporter does not expose the same metric. | Check 4.3+, plugin version, and metric docs. |
| Adding `x-max-priority` to quorum changed nothing | Quorum sets priority natively; argument is classic-only. | Remove the argument and verify broker version. |
| Classic → quorum 4.2 lost tier granularity | 0..4 all map to normal. | Remap priorities, split queues, or upgrade target. |
| Queue Ready=0 yet SLA missed | Messages Unacked or business/outbox incomplete. | Check Unacked, DB commits, and downstream status. |
| Publisher confirm ACKed yet queue has zero messages | Consumer already ACKed, TTL/overflow evicted, or misrouted. | Trace queue lifecycle rather than blaming priority. |
| Using `messageId` as delivery tag for ACK | Two distinct identifier scopes. | ACK matching tag/channel; deduplicate by event ID. |

### 15.1 Repeatable Investigation Procedure

1. Record **vhost, broker version, queue type, and args** before measuring.
2. Ensure the lab queue has no other consumers and no leftover messages from earlier runs.
3. Publish a batch with clear event IDs and publisher confirms; never assume `basicPublish` returning means broker persisted.
4. Inspect Ready snapshot without starting consumers prematurely if testing priority scheduling.
5. Use one sequential consumer (or `basic.get`) to observe order; log both priority property and `redelivered`.
6. If results diverge, inspect prefetch/Unacked, version gates, requeues, TTL, queue max-length, and overflow policies.
7. Compare **dispatch** order separately from **DB commit** order.
8. For production, evaluate per-tier starvation and finalize capacity/routing/rollback plans.

## 16. Practice Exercises and Design Scenarios

### Exercise A — Configuring a Classic Priority Queue

1. Declare a classic queue with `x-max-priority=4`.
2. Send LOW=1, MEDIUM=2, HIGH=4, starting the consumer **only after** all are sent.
3. Record read order and compare against a classic queue lacking `x-max-priority`.
4. Test `priority=7`, explaining why effective priority becomes 4.
5. Propose an appropriate level count for a system with three SLA tiers.

**PASS:** recognizes both queue declaration and publisher property are required on classic; never sets priority via dynamic policy.

### Exercise B — Version-Specific Quorum Expectations

Given events:

| Event | Priority |
|---|---|
| A | unset |
| B | 1 |
| C | 4 |
| D | 5 |
| E | 8 |
| F | 31 |
| G | 80 |

Build the mapping table for quorum 3.13, 4.2, and 4.3+; explain why quorum 4.2 lacks 7-level strict priority, and why 4.3+ can dispatch A before B/C.

**PASS:** pre-4.0 no priority, 4.2 normal/high with 4/5 boundary, 4.3 strict 0..31, unset=4, 80→31.

### Exercise C — Prefetch and Unacked

A consumer with `prefetch=5` received LOW1..LOW5, unacked. HIGH6 is then published.

1. Will HIGH6 be delivered immediately?
2. What is required to free a prefetch slot?
3. Why does `prefetch=1` usually improve high's ability to jump ahead yet risk reducing throughput?
4. With two independent consumers at `prefetch=5`, how many deliveries can be Unacked?
5. Why can business commit order still differ from dispatch order?

**PASS:** never attributes the power to preempt issued low deliveries to priority.

### Exercise D — Quorum 4.3 Starvation

A tenant continuously emits `priority=31` at 20,000 events/minute; `priority=1` bulk Ready depth grows by 5,000/hour.

Design:

- Reserved workers or separate queues for high/normal/bulk.
- Per-tenant rate limits/quotas.
- Oldest-age and low-SLA alerts.
- Backlog and retry/DLQ handling policies.
- Failover/requeue testing preserving idempotency.
- Fair communication plan with operations and business owners.

**PASS:** never "fixes" starvation by bumping every message to priority 31.

### Exercise E — Priority and Per-Aggregate Order

A service receives two events for the same `orderId`: `order.created` (LOW) then `order.cancelled` (HIGH). If the queue prioritizes HIGH first, the consumer may see cancel before create.

Propose how to guarantee correctness: state machine/event versioning, monotonic sequence per order, partition/serialize per aggregate, idempotency, or durable workflow deferral for unmet prerequisites. Explain why simply lowering cancel's priority is not a general ordering guarantee.

### Exercise F — TTL, Overflow, and Retries

A classic priority queue (`max=4`) has `max-length`, `overflow=drop-head`, and TTL. A publisher sends a critical high message while the queue is overloaded.

1. Does priority prevent high from being evicted?
2. Under `drop-head`, does publisher confirm guarantee high survives?
3. Why keep events in a publisher outbox with controlled retries?
4. Propose a better queue/overflow configuration if tasks must not be lost.
5. Describe a case where classic priority TTL metrics differ from quorum priority-aware expiration.

### Lab Report Template

```text
Timestamp:
RabbitMQ node/cluster version:
Vhost:
Queue name:
Queue type:
Queue arguments (x-max-priority / x-queue-type):
Publisher event IDs:
AMQP priority properties:
Which message(s) omit priority:
Publisher confirms/returns:
Queue Ready before consuming:
Prefetch and consumers:
Expected dispatch order for version:
Observed delivery order:
Unacked / redelivered:
Business commit order (if applicable):
TTLs / length limits / DLX:
Backlog by class / oldest age:
Starvation risk checked?:
UI/CLI/API/log evidence:
Conclusion PASS/FAIL:
```

## 17. Self-Test Questions

1. Does message priority alter dispatch order or business commit order?
2. Is the `priority` property located in AMQP `BasicProperties` or the routing key?
3. Does a classic queue prioritize if publishers set the property yet the queue omits `x-max-priority`?
4. Which configuration values does `x-max-priority` accept?
5. Why should you avoid configuring 100–255 levels on a classic queue?
6. What default priority does a classic queue assign when a message omits the property?
7. On a classic queue with `max=4` receiving `priority=9`, what is the effective level?
8. Can a regular dynamic policy create a classic priority queue?
9. Did quorum queues before RabbitMQ 4.0 support message priority?
10. How many priority buckets does quorum RabbitMQ 4.0–4.2 have?
11. Which bucket do priorities 4 and 5 fall into on quorum 4.2?
12. What is the relative high:normal ratio on quorum 4.2?
13. How many strict priority levels did RabbitMQ 4.3 add for quorum queues?
14. What is the effective quorum priority range from 4.3 onward?
15. At what priority does quorum 4.3 treat an unset message?
16. Do quorum queues need `x-max-priority`?
17. How does quorum 4.3 handle returned messages?
18. Why can prefetch make high wait behind low?
19. Can you always conclude high commits before low?
20. Can quorum 4.3 strict priority starve low?
21. How does classic starvation mitigation differ from strict quorum 4.3?
22. How does consumer priority differ from message priority?
23. Can queue `max-length`/`drop-head` evict a high message?
24. Can expired low-priority messages in classic queues remain visible in metrics temporarily?
25. Does priority guarantee event order for the same `orderId`?
26. Does a publisher confirm ACK mean the consumer ACKed?
27. Can consumer requeue/redelivery scramble order?
28. How will migrating classic `max=4` to quorum 4.2 treat priorities 1/2/4?
29. How will migrating to quorum 4.3 make unset events behave differently from classic?
30. Which metrics help detect low-priority starvation?

**Suggested answers:** (1) Dispatch. (2) AMQP property. (3) No. (4) Positive integer 1..255; few levels recommended. (5) CPU/RAM/scheduling overhead. (6) 0. (7) 4. (8) No. (9) No. (10) Two buckets. (11) 4 normal, 5 high. (12) 2:1 when both have backlog. (13) 32 levels. (14) 0..31, >31 clamped to 31. (15) 4. (16) No. (17) Returned queue in returned order rather than original priority. (18) Unacked lows occupy prefetch. (19) No. (20) Potentially indefinitely. (21) Classic cycles sub-queues; quorum 4.3 is strict. (22) Picks consumer, not message. (23) Yes. (24) Yes. (25) No, requires partitioning/sequence/state machine. (26) No. (27) Yes. (28) All three normal. (29) Unset→4, so it can precede priority 1/2. (30) Ready by class, oldest age, dispatch/completion latency, Unacked, requeues, TTL/DLQ.

## 18. References

- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority) — classic `x-max-priority`, quorum 4.3 strict 32 levels, defaults, starvation, prefetch, TTL/max-length, and returned messages.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — version-specific priority semantics, replication, returned queue, and priority-aware expiration.
- [RabbitMQ — 4.3 Release Highlights, 2026-04-23](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release) — quorum update from two buckets to 32 strict levels.
- [RabbitMQ — Quorum Queues 4.1](https://www.rabbitmq.com/docs/4.1/quorum-queues) — two normal/high buckets in 4.0–4.2.
- [RabbitMQ — Quorum Queue Features in 4.0](https://www.rabbitmq.com/blog/2024/08/28/quorum-queues-in-4.0) — change history and older version notes.
- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority) — subscription `x-priority` argument, not message.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — `basic.qos`, Unacked, and in-flight limits.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — queue types, ordering, declarations, and concurrency.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies) — dynamic policies vs. `x-max-priority`.
- [RabbitMQ — TTL](https://www.rabbitmq.com/docs/ttl) — expiration/TTL.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength) — overflow and `drop-head` potentially evicting high.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — publish vs. delivery confirmation.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — queue declaration, `BasicProperties`, confirms, consumers.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `RabbitTemplate`, `Queue` beans, listener containers.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams) — retention/replay distinct from priority queues.

> **Key takeaway:** **Message priority selects which waiting message is dispatched next, without governing business completion order.** Classic requires `x-max-priority`; quorum **before 4.0 lacked priority**, **4.0–4.2 offered normal/high at ~2:1**, and **4.3+ provides 32 strict levels 0–31 (unset=4)** without using `x-max-priority`. Prefetch, competing consumers, retries/returned messages, and TTL/overflow can all alter outcomes. Always verify **queue type, broker version, SLAs, and starvation**, while keeping publisher confirms, ACK after commit, idempotency, and proper monitoring in place.
