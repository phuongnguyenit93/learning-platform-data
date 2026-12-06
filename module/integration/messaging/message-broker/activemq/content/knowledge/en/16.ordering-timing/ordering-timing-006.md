# Message Priority and the Risk of Low-Priority Message Starvation

> **Chapter:** Ordering and Timing  
> **Scope:** JMS message priority levels (0–9), how ActiveMQ Classic and Artemis use priority during dispatch, the *starvation* risk for low-priority messages, the role of prefetch/in-flight messages, and ways to guarantee progress. The main Java example uses Classic 5.x with `javax.jms`; Artemis comparisons explicitly note configuration differences.

## 1. Problem: HIGH Needs to Be Fast, LOW Cannot Wait Forever

Queue `payments.jobs` receives two types of work:

- **HIGH (priority 9):** transaction verification needing a response within seconds.
- **LOW (priority 1):** periodic reconciliation, less urgent yet **must finish within 15 minutes**.

A pool of workers has finite capacity. When HIGH is scarce, processing HIGH before LOW cuts latency for urgent commands. When HIGH arrives continuously faster than workers can process it, LOW can wait indefinitely even though the broker is healthy, no messages are lost, and overall throughput looks great.

**Message priority is a processing-order scheduling signal, not an automatic minimum-progress guarantee for every priority tier.**

Lesson objectives:

1. Set and read `JMSPriority` accurately, distinguishing priority from custom properties.
2. Predict when priority can cause one message to overtake another.
3. Explain why prefetch, in-flight messages, transactions, multiple consumers, and retries keep observed ordering non-absolute.
4. Analyze starvation using arrival rates, service capacity, and wait time.
5. Enable prioritized message handling in ActiveMQ Classic and compare with Artemis.
6. Write Java/JMS to verify behavior and choose solutions that protect LOW's SLA.

## 2. The JMS Contract: Priority 0–9, Not Strict Total Sorting

JMS specifies **10 priority levels** from **0 (lowest)** to **9 (highest)**; **4** is the default. Levels 0–4 are normal priority, and 5–9 are expedited priority.

A `MessageProducer` can set a default for subsequent sends:

~~~java
producer.setPriority(9);
producer.send(message);
~~~

Or specify it per send:

~~~java
producer.send(
    message,
    DeliveryMode.PERSISTENT,
    9,
    0L); // TTL=0: producer sets no expiration
~~~

For JMS 1.1, the overload is `send(Message, int deliveryMode, int priority, long timeToLive)`.

**Distinctions to keep straight:**

- `producer.setPriority(9)` and the priority parameter of `send` control **JMS priority**.
- `message.setIntProperty("priority", 9)` only creates an **application property** named `priority`; it does not automatically change how the broker orders messages.
- `JMSPriority` is a **standard header** assigned by the provider based on the send value. Consumers read `message.getJMSPriority()`.
- `DeliveryMode.PERSISTENT` governs storage durability, not urgency.
- TTL determines validity lifetime; it grants neither processing quotas nor priority privileges.
- Providers make a best effort to deliver higher-priority messages first, yet JMS **does not promise strict priority or absolute global ordering** across all topologies/cases.

### 2.1. A LOW Message Arrives Before HIGH

~~~text
T0 Producer sends L1 priority=1
T1 Producer sends L2 priority=1
T2 Producer sends H1 priority=9
T3 Producer sends H2 priority=9

If no consumer exists before T3:
    all four messages can sit in backlog and be evaluated by priority

If L1 was already dispatched before T2:
    H1 has no power to preempt L1 while it is being processed
~~~

A priority-aware queue can deliver `H1,H2,L1,L2` when all four are waiting in the backlog. However, if LOW has already been dispatched/prefetched to a client before HIGH arrives, `L1` can complete before `H1`.

**Therefore, test priority with an existing backlog before starting the consumer**, rather than running producer and consumer concurrently and simply comparing logs.

### 2.2. Send, Dispatch, and Completion Are Three Different Orders

| Point | Context | Source of Divergence |
|---|---|---|
| Producer calls `send()` | Application-side order | Multiple producers, multiple threads |
| Broker enqueue/dispatch | Selecting messages for consumers | Priority, transactions, scheduler, cursor, prefetch, selectors |
| Consumer finishes/commits | Business completion order | Multiple workers, processing duration, retries, rollbacks |

If business logic requires `OrderCreated → OrderPaid` for the same `orderId`, simply giving `OrderPaid` a higher priority can make the later event arrive first. Priority is not a solution for per-business-key ordering.

## 3. Starvation Mechanics: HIGH Consumes All Service Capacity

Consider a queue with a nearly **strict-priority, non-preemptive** scheduler. Let:

- `μ`: total consumer capacity, messages/second.
- `λH`: HIGH arrival rate, messages/second.
- `λL`: LOW arrival rate, messages/second.

In an idealized model:

- If `λH < μ`, remaining capacity for LOW is roughly `μ − λH`.
- If `λH ≥ μ` continuously, HIGH can consume all capacity and LOW has **no guaranteed progress**.
- If `λH + λL > μ`, overall backlog grows regardless of priority.

Example:

| Quantity | Illustrative Value |
|---|---:|
| Worker capacity `μ` | 100 msg/s |
| HIGH arrival `λH` | 105 msg/s |
| LOW arrival `λL` | 5 msg/s |
| Consequence under strict priority | HIGH saturates capacity; LOW can wait indefinitely while load persists |

**This is an analytical model, not a claim that every ActiveMQ Classic/Artemis release implements strict priority and guarantees LOW starvation.** Brokers have specific dispatchers, cursors, buffering, and synchronization; operational conclusions must rest on actual measurement.

### 3.1. LOW Can Wait Very Long Even When HIGH Is Below Capacity

If HIGH has an existing backlog `B_H` and new HIGH arrivals have `λH < μ`, the approximate time to drain the HIGH backlog is:

\[
T_{\mathrm{drain,H}} \approx \frac{B_H}{\mu-\lambda_H}.
\]

Suppose `B_H=600`, `μ=100 msg/s`, `λH=90 msg/s`:

\[
T_{\mathrm{drain,H}} \approx \frac{600}{100-90}=60\ \text{seconds}.
\]

LOW may have to wait **around one minute just for the HIGH backlog**, not counting other LOW messages, network overhead, retries, or its own processing time. As `λH` approaches `μ`, the denominator shrinks and wait time climbs steeply.

This formula is a *queueing approximation*, not a JMS SLA; it assumes steady load, steady rates, and HIGH always being served ahead of LOW.

### 3.2. Starvation Differs from Backlog, Lag, and Expiration

- **Backlog:** messages waiting because arrival rate exceeds capacity, even on a plain FIFO queue.
- **Starvation:** LOW rarely gets scheduled because HIGH is continuously preferred; disproportionately long waits even while the system is actively processing messages.
- **Lag:** processing delay/message age; must be measured per priority tier.
- **Expiration:** messages exceeding TTL while waiting; being dropped or moved to expiry is not successful LOW completion.

**High aggregate queue throughput does not prove every class enjoys acceptable latency.**

## 4. Prefetch and In-Flight: HIGH Cannot Reclaim Already-Dispatched LOW

In ActiveMQ Classic, a queue consumer can **prefetch** multiple messages; Artemis likewise has client buffering/flow control and dispatched messages.

~~~mermaid
flowchart LR
    P["LOW/HIGH Producers"] --> B["Queue backlog: broker evaluates priority"]
    B -->|Dispatch / prefetch| C["Consumer buffer"]
    C --> R["receive() / onMessage()"]
    R --> A["Business work + ACK/commit"]
~~~

Example:

1. Consumer A prefetched 50 LOW messages into its buffer.
2. Producer then sends 100 HIGH messages.
3. Already-dispatched LOW messages are not automatically recalled to make room for HIGH.
4. Consumer B might be dispatched HIGH and complete before A; actual output order diverges further from enqueue order.

**Lower prefetch** usually helps the broker re-evaluate the backlog more often, at the cost of extra round trips and potentially lower throughput; it **creates no capacity quota** for LOW. Conversely, high prefetch can let pre-dispatched LOW execute ahead of later-arriving HIGH (*priority inversion*).

Other influencing variables:

| Factor | Potential Impact |
|---|---|
| Multiple producers | Cross-JVM enqueue order is non-absolute |
| JMS transacted send | Uncommitted messages are not ready like committed ones |
| Multiple consumers | **Completion** order depends on job duration |
| ACK and redelivery | Rollbacks/crashes can re-inject older messages |
| Selectors | Not every consumer is eligible for every message |
| Scheduled messages and TTL | Some messages are not yet due or have already expired |
| Paging/cursor/persistence | How backlog is paged affects effective ordering |
| Message grouping | Preserving per-group order can constrain dispatch and priority |

## 5. Configuring ActiveMQ Classic: `prioritizedMessages`

ActiveMQ Classic provides the `prioritizedMessages` option in **destination policy**. To test JMS priority, configure the test queue rather than assuming every queue sorts by priority.

Fragment inside `<broker>` of `conf/activemq.xml`:

~~~xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue="priority.lab"
                   prioritizedMessages="true"
                   producerFlowControl="true"
                   memoryLimit="64mb"/>
    </policyEntries>
  </policyMap>
</destinationPolicy>
~~~

Explanation:

- `queue="priority.lab"` applies only to the test queue; a topic of the same name does not inherit this policy.
- `prioritizedMessages="true"` enables prioritized message handling as supported by Classic.
- `producerFlowControl` and `memoryLimit` govern resources; they **create no fairness between HIGH and LOW**.

This is a **configuration fragment**, not a replacement for the full XML file. Verify that the broker instance actually loads the policy and that the version supports the attribute; policy changes may require a restart or appropriate reload procedure.

To match multiple Classic queues, you can use `queue="priority.>"`. That is **Classic** wildcard syntax, not Artemis's `#`. In the lab, use an exact match to avoid unintentionally altering other queues.

### 5.1. What the Policy Does Not Guarantee

`prioritizedMessages="true"` does **not**:

- Interrupt a LOW message currently being processed by a consumer to run HIGH.
- Safely recall every prefetched LOW message.
- Automatically boost priority as a message ages.
- Reserve minimum capacity for LOW.
- Increase consumer CPU/IO capacity.
- Turn `JMSPriority` into a global FIFO or global completion-order guarantee.

Tests must measure **consumer-observed priority**, receive order, and message age—not just inspect XML.

## 6. Artemis: Same JMSPriority, Different Configuration Model

Artemis uses the **address → routing type → queue** model. It supports JMS priority 0–9 and has corresponding queue dispatch logic, but does not use Classic's `policyEntry prioritizedMessages`.

Example declaring an anycast queue in `<addresses>` of `etc/broker.xml`:

~~~xml
<addresses>
  <address name="priority.lab">
    <anycast>
      <queue name="priority.lab" durable="true"/>
    </anycast>
  </address>
</addresses>
~~~

This is a fragment that must be merged into a valid `<core>` per version. Producers use an Artemis Jakarta JMS client compatible with the broker/JDK and send priorities 1/9 to JMS queue `priority.lab`.

Distinguish **three concepts** in Artemis:

| Concept | What It Controls |
|---|---|
| **Message priority** `JMSPriority` | Priority when selecting a **message** |
| **Consumer priority** (if supported/configured) | Priority when choosing which **consumer** receives messages |
| **Anycast/multicast routing** | Which **queue(s)** messages enter |

Address settings such as paging, expiry, DLQ, or flow control aid broker operations, but do not constitute a weighted-fair scheduler reserving quotas per priority level.

**Do not copy `prioritizedMessages="true"` from Classic to Artemis.** Nor should you assume the two brokers share identical dispatch order when prefetch, paging, HA, and protocols differ.

## 7. Java JMS 1.1: Sending LOW/HIGH and Observing Receive Order

The lab uses **ActiveMQ Classic 5.x**, Maven artifact `org.apache.activemq:activemq-client` compatible with `javax.jms`, and a broker listening on `tcp://localhost:61616`.

Prerequisites:

- Queue `priority.lab` configured as in Section 5.
- Lab account `app/lab-secret` with send/consume permissions; never hardcode real production credentials.
- Empty queue or isolated test environment, not mixed with messages from other runs.
- Java 8+ and proper project classpath.

### 7.1. Producer: Priority Is a Per-Send Parameter

File `PriorityPublisher.java`:

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class PriorityPublisher {
    public static void main(String[] args) throws Exception {
        if (args.length < 3 || args.length > 4) {
            throw new IllegalArgumentException(
                "Usage: PriorityPublisher <runId> <priority 0..9> <count> [pauseMs]");
        }
        String runId = args[0];
        int priority = Integer.parseInt(args[1]);
        int count = Integer.parseInt(args[2]);
        long pauseMs = args.length == 4 ? Long.parseLong(args[3]) : 0L;
        if (priority < 0 || priority > 9 || count <= 0 || pauseMs < 0) {
            throw new IllegalArgumentException("Invalid arguments");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");
        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("priority.lab");
                MessageProducer producer = session.createProducer(queue);
                try {
                    for (int i = 1; i <= count; i++) {
                        String eventId = runId + "-p" + priority + "-" + i;
                        TextMessage message =
                                session.createTextMessage(eventId);
                        message.setStringProperty("eventId", eventId);
                        message.setStringProperty("runId", runId);
                        message.setLongProperty(
                                "appSentAtMs", System.currentTimeMillis());

                        // JMS provider sets JMSPriority header for this send.
                        producer.send(
                                message, DeliveryMode.PERSISTENT,
                                priority, 0L);

                        if (i % 20 == 0) {
                            session.commit();
                        }
                        if (pauseMs > 0) {
                            Thread.sleep(pauseMs);
                        }
                    }
                    session.commit();
                    System.out.println("CONFIRMED run=" + runId
                            + " priority=" + priority
                            + " count=" + count);
                } catch (Exception error) {
                    try {
                        session.rollback();
                    } catch (Exception rollbackError) {
                        error.addSuppressed(rollbackError);
                    }
                    throw error;
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
~~~

In a transacted session, `commit()` finalizes the batch of sends. If `commit()` times out or loses its response, the producer cannot be sure the broker did not record the messages; that is a separate problem requiring event IDs and deduplication.

Example building a backlog **with no consumer connected**:

~~~text
java PriorityPublisher R001 1 30
java PriorityPublisher R001 9 30
~~~

The two commands send 30 LOW first, then 30 HIGH. Once the consumer starts, if the queue prioritizes undispatched messages, HIGH can be observed arriving ahead of some earlier LOW messages.

### 7.2. Consumer: Printing Priority Header and Message Age

File `PriorityConsumer.java`:

~~~java
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class PriorityConsumer {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: PriorityConsumer <maxMessages> <workMs>");
        }
        int maxMessages = Integer.parseInt(args[0]);
        long workMs = Long.parseLong(args[1]);
        if (maxMessages <= 0 || workMs < 0) {
            throw new IllegalArgumentException("Invalid arguments");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");
        // Used only to reduce prefetch in the lab with Classic client.
        factory.getPrefetchPolicy().setQueuePrefetch(1);

        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("priority.lab");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();
                    for (int i = 1; i <= maxMessages; i++) {
                        Message message = consumer.receive(8_000L);
                        if (message == null) {
                            System.out.println("No message in timeout");
                            break;
                        }

                        String eventId =
                                message.getStringProperty("eventId");
                        long appSentAt =
                                message.getLongProperty("appSentAtMs");
                        long approximateAge =
                                System.currentTimeMillis() - appSentAt;

                        System.out.printf(
                                "seq=%d event=%s priority=%d "
                              + "ageApproxMs=%d redelivered=%s%n",
                                i, eventId, message.getJMSPriority(),
                                approximateAge,
                                message.getJMSRedelivered());

                        Thread.sleep(workMs); // Simulate slow worker.
                        session.commit();     // Complete JMS receive.
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
~~~

Run after the two publisher runs:

~~~text
java PriorityConsumer 60 100
~~~

**Observations and conclusion boundaries:**

1. `getJMSPriority()` must match the sent priority 1 or 9.
2. If HIGH appears ahead of previously enqueued LOW, that is evidence of priority-based reordering.
3. Not seeing HIGH first **does not prove** the broker ignores priority; check the active queue policy, cursor, version, commit order, and prefetch.
4. `ageApproxMs` relies on the **producer host clock**, not the broker's enqueue-time metric; across two hosts with clock skew, measurements can be off.
5. The consumer commits each message for clarity; in production with a DB, coordinate business transactions and idempotency.

### 7.3. Testing Delayed LOW Under Continuous HIGH Load

On a new or drained lab queue:

1. Start a slow consumer, e.g. `100–200 ms/message`.
2. Have a HIGH producer send many messages at a rate **exceeding consumer capacity**:
   ~~~text
   java PriorityPublisher LOAD01 9 1000 20
   ~~~
3. While HIGH is still entering the queue, send a batch of LOW in another terminal:
   ~~~text
   java PriorityPublisher LOAD01 1 10
   ~~~
4. Record enqueue/receive timestamps, priority, message age, backlog, and in-flight count for each LOW message.
5. Wait for the HIGH producer to stop and keep draining to verify LOW can eventually be processed.

This experiment uses **finite load**, strictly in a lab environment. LOW may still be dispatched early if the consumer has room or the scheduler is non-strict; do not claim it must wait behind all 1,000 HIGH messages.

For a control comparison, repeat on a Classic queue **without `prioritizedMessages` enabled**, keeping message count, prefetch, worker delay, and topology identical.

## 8. Mitigating Starvation When LOW Has a Deadline

### 8.1. Reducing Prefetch: Improves Responsiveness, Does Not Create Fairness

In Classic:

~~~java
factory.getPrefetchPolicy().setQueuePrefetch(1);
~~~

Lower prefetch can reduce how many LOW messages are pre-allocated before HIGH arrives, though it also increases round trips/overhead. **LOW still has no guaranteed capacity share** if HIGH consumes all resources.

### 8.2. Separating Queues and Reserving Workers for LOW

When LOW must meet an SLA, the most verifiable approach is:

~~~mermaid
flowchart LR
    P["Producer"] -->|HIGH| H["payments.high"]
    P -->|LOW| L["payments.low"]
    H --> WH["HIGH worker pool"]
    L --> WL["LOW pool: reserved capacity"]
~~~

For example, allocate 8 workers for HIGH and at least 2 dedicated workers for LOW. LOW cannot have all resources starved by HIGH. You still must measure `λL < μL` and monitor real capacity rather than just counting workers.

Flexible workers can assist the other queue when idle, provided **LOW's minimum reserved capacity is protected** if you claim an SLA.

### 8.3. Application-Level Weighted Fair Scheduling

A turn-sharing idea:

~~~text
In each cycle:
  Process up to 3 HIGH messages, if available
  Then give a chance to process 1 LOW message, if available
  Repeat
~~~

A 3:1 ratio can protect LOW progress when both queues have backlog. However, this is **custom scheduler logic**, not built-in JMS priority semantics or a one-line Classic/Artemis setting.

A real implementation must manage **two consumers/queues**, sessions/ACKs, timeouts, prefetch, concurrent load, and idempotency. Do not treat this pseudocode as a runnable JMS program.

### 8.4. Aging: Boosting Effective Priority Over Wait Time

Theoretical aging strategy:

~~~text
LOW just arrived: effective priority 1
Waiting > 5 minutes: effective priority 4
Waiting > 10 minutes: effective priority 8
~~~

**JMS provides no portable guarantee that brokers automatically escalate `JMSPriority` with message age.** To implement aging, you must use a version-supported scheduler/plugin feature or build custom logic.

Dequeuing and republishing to change priority risks message duplication, alters `JMSMessageID`, resets TTL, and affects ordering. If forced to do this, preserve business `eventId` and clear transaction/expiry rules; prefer separate queues when SLAs are strict.

### 8.5. Capacity, Rate Limiting, and Deadlines

- **Rate-limit HIGH** or apply backpressure when upstream sources allow.
- **Scale processing capacity** when total `λH+λL` exceeds capacity.
- **Do not promote every message to priority 9**: when all messages share the same priority, tiering becomes meaningless.
- **Keep business deadlines separate** from JMS TTL; an expired LOW message is not on-time completion.
- **Monitor redeliveries/poison messages** consuming workers; retries can worsen starvation.
- **Use idempotency** when raising consumer concurrency or moving messages across queues.

## 9. Measuring Starvation with Per-Priority Metrics

A high-throughput queue can still push LOW past its deadline. Measure **each class** instead of only total queue depth.

| Suggested Metric | Meaning |
|---|---|
| `enqueue_total{priority}` | Incoming load per priority |
| `completed_total{priority}` | Completed messages per priority |
| `oldest_pending_age_seconds{priority}` | How long the oldest LOW message has waited |
| `queue_wait_seconds{priority}` p50/p95/p99 | Tail latency per priority tier |
| `inflight_messages` | Messages dispatched but not yet completed |
| `consumer_busy_ratio` | Whether workers are saturated or have spare capacity |
| `expired_total{priority}` | Messages that expired instead of completing |
| `redelivery_total{priority}` | Whether retries are consuming worker capacity |

Metric names in the table are **standardized observability suggestions**, not exact JMX/MBean names existing identically across all Classic/Artemis versions. Some metrics must be instrumented in producers/consumers or queried via version-specific management APIs.

**Illustrative** business SLO example:

~~~text
HIGH: p95 wait time < 2 seconds
LOW:  99% completed < 15 minutes
      oldest pending age < 10 minutes to leave remediation margin
~~~

If HIGH meets its SLO while LOW waits 30 minutes, continuous dequeue activity on the queue does not prove the system is healthy. Wait-time metrics must rely on trustworthy clocks; `System.currentTimeMillis()` across multiple hosts can skew.

## 10. Common Design Mistakes

| Myth | Why It Is Wrong |
|---|---|
| “Priority 9 always processes before priority 1.” | LOW may already be dispatched or actively processing |
| “Just add a `priority=9` property.” | Does not replace provider-assigned `JMSPriority`/header |
| “Classic definitely prioritizes without queue config.” | Must check and enable `prioritizedMessages` appropriately |
| “You can copy `prioritizedMessages` to Artemis.” | The two brokers have different schemas |
| “Prefetch=1 solves starvation.” | Only shrinks buffering; does not reserve capacity for LOW |
| “Raising LOW from priority 1 to 9 increases capacity.” | Adds no CPU/IO and erases differentiation across streams |
| “Priority is global FIFO.” | Priority reordering and multiple consumers do not guarantee global FIFO |
| “LOW missing from logs means the message was lost.” | It may be pending, prefetched/in-flight, expired, or filtered |
| “Short TTL helps LOW finish faster.” | Expiration discards work instead of completing it |
| “Consumer priority and message priority are the same.” | One selects the consumer; the other prioritizes messages |
| “Successful ACK means all messages of the same priority ran in order.” | ACK is a messaging milestone, not proof of business completion order |

## 11. Practice Scenarios with Answers

### A — HIGH Sent After LOW

The queue has priority handling enabled; before any consumer opens, the producer commits `L1(p1), L2(p1), H1(p9), H2(p9)`.

**Explanation:** The broker may dispatch HIGH before LOW while all four remain in the backlog, e.g., `H1,H2,L1,L2`. Do not treat this as a mandatory order across every JMS setup due to prefetch, cursors, transactions, and provider semantics.

### B — Why Must HIGH Wait for LOW?

The consumer already prefetched 50 LOW messages before H1(p9) arrived.

**Explanation:** Already-dispatched messages are not automatically recalled so H1 can jump into the client buffer. Lowering prefetch, separating queues, or dedicating consumers can improve HIGH latency.

### C — HIGH Exceeds Capacity

Workers process 80 msg/s, HIGH arrives at 85 msg/s, and LOW arrives at 3 msg/s continuously.

**Explanation:** Under strict priority, HIGH saturates capacity; LOW has no guaranteed spare capacity. Raising LOW from p1 to p4 does not solve it while HIGH remains p9. You need reserved capacity, rate limiting, or scaling capacity.

### D — Computing Approximate Wait Time

400 HIGH messages are pending; capacity is 50 msg/s, and new HIGH arrives at 45 msg/s.

**Answer:** The HIGH backlog drain rate is `50−45=5 msg/s`, so it takes roughly `400/5=80 seconds` before the current HIGH backlog clears. This is a model, excluding variance and other LOW messages.

### E — Designing to Meet a 15-Minute LOW Deadline

HIGH needs responses in seconds, while LOW must still finish within 15 minutes during sustained HIGH load.

**Solution:** Separate `payments.high` and `payments.low`, dedicate a LOW pool with minimum capacity, and monitor oldest pending age. A single queue with p9/p1 cannot by itself guarantee LOW's SLA.

### F — Test Shows No Reordering

LOW was sent and already received by the consumer before HIGH arrived one second later.

**Explanation:** This is not evidence that the broker ignores priority. To test priority ordering, build an **undispatched backlog** containing both HIGH and LOW before opening the consumer, keep the configuration unchanged, and observe.

## 12. Design and Operations Checklist

- [ ] Use only a few meaningful priority tiers; avoid letting everyone send priority 9.
- [ ] JMS producer sets priority via `setPriority` or `send` parameter, not a custom property by mistake.
- [ ] Classic queue has `prioritizedMessages` enabled on the exact instance and destination; Artemis uses its own config.
- [ ] Tested both backlog-before-consumer and sustained HIGH load.
- [ ] Accounted for prefetch/in-flight, multiple consumers, transactions, retries, and priority inversion.
- [ ] Metrics track message age per HIGH/LOW and p95/p99 SLOs per class.
- [ ] Estimated `λH`, `λL`, and `μ` during peak hours.
- [ ] LOW with a deadline has verifiable reserved capacity or fair scheduling.
- [ ] Do not use TTL/expiry to mask unprocessed LOW messages.
- [ ] Idempotency is in place when increasing concurrency, requeuing, or changing destinations.
- [ ] Rollback plan exists if enabling priority alters business processing order.
- [ ] Verified separate ordering protections for dependent messages sharing a business key.

## 13. Conclusion

**Message priority** in JMS lets the provider prioritize important messages within the **0–9** range, with **4** as the typical default. ActiveMQ Classic offers the queue-level `prioritizedMessages` policy; Artemis supports priority under a different address/queue model and configuration. Yet **priority does not equal strict total sorting or fairness**.

When HIGH continuously consumes nearly all processing capacity, LOW can wait indefinitely. Prefetch and in-flight buffers make actual ordering diverge even further from idealized models. To meet LOW's deadlines, **measure backlog age by priority and protect LOW's capacity share** via queue separation, rate limiting, scaling capacity, or fair scheduling. Priority governs **which message is considered first**; capacity and fairness determine **whether every class progresses as required**.
