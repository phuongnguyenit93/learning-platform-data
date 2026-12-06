# Absorbing Traffic Bursts While Keeping Wait Times Controlled

An e-commerce system normally handles ~300 order events per second. During a 90-second promotion, publishers surge to **600 messages/second**, yet all consumers combined only process **400 messages/second**. RabbitMQ can still **accept and buffer messages for later processing**, sparing downstream services from handling the entire spike instantaneously. However, if the queue keeps growing, some events will be processed **too late for business deadlines**. For inventory alerts, transactional emails, or payments, "eventually processed" may fail requirements.

The challenge is two-fold: **absorb a burst in a controlled way** and **keep wait times within acceptable bounds**. RabbitMQ decouples producers from consumers; it does not magically turn 400 messages/second of capacity into 600 messages/second, nor can it promise an infinite queue alongside low latency.

This lesson belongs to the **Flow Control** chapter of `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Within asynchronous messaging using exchanges, queues, bindings, and routing in Java/Spring AMQP, it focuses on **burst buffering, queueing delay, backpressure, consumer scaling, and deadline-aware processing**, connecting with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, resource limits, security, and RabbitMQ cluster operations. Examples use **AMQP 0-9-1**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how RabbitMQ **absorbs bursts with queues** without increasing actual processing capacity.
2. Calculate **backlog growth rate**, **drain time**, and **estimated wait times** from arrival and service rates.
3. Know when to **autoscale**, **rate-limit publishers**, **split traffic**, or **reject expired work**.
4. Distinguish **queue ready**, **unacknowledged deliveries**, **processing time**, and **end-to-end latency**.
5. Size prefetch, concurrency, and worker pools to downstream capacity instead of shoving unbounded messages into RAM.
6. Understand limits of **TTL, max-length, overflow policies, and DLX/DLQ**, and why they don't guarantee SLOs by themselves.
7. Implement Java Client and Spring AMQP publishers/consumers with **publisher confirms, timely ACKs, and consumer deadline checks**.
8. Design labs measuring p95/p99 wait times, backlog, recovery, and retry storms with real numbers.

## 2. System Diagram: A Buffer Is Not Processing Capacity

~~~mermaid
flowchart LR
    U["API / Order Service"] --> OUT[("Outbox<br/>durable events")]
    OUT --> G["Publisher rate limit<br/>and confirm window"]
    G --> E{"orders.events<br/>Exchange"}
    E --> Q[("orders.jobs.q<br/>Ready buffer")]
    Q --> C["Consumers<br/>bounded concurrency"]
    C --> DB[("Business DB")]
    C -.->|"ACK after commit"| B["RabbitMQ broker"]
    E -.->|"publisher confirm"| G
    Q --> D{"DLX on expired/rejected<br/>per policy"}
    D --> DLQ[("orders.failed.q")]
~~~

In this diagram, dashed arrows depict logical **client ↔ broker** signals; consumer ACKs do not go directly into a queue object. Outbox, publisher, RabbitMQ, and database are **separate failure domains**.

Queues act as **buffers**: producers can emit faster than consumers for **a finite duration**. If ingress exceeds egress too long, waiting messages accumulate. Thus a burst-absorption strategy requires:

- **Allowed buffer capacity:** message count/bytes, storage, and retention.
- **Target wait time:** how soon a message must be handled after creation/receipt.
- **Consumption capacity:** sustainable throughput of consumers **and downstream systems**.
- **Load-shedding controls:** throttling/shaping publishers, prioritizing work, or transparently rejecting excess load.
- **Expiration strategy:** whether late processing still has value or must be cancelled/quarantined/reported upstream.

**Never treat RabbitMQ as an infinite data store.** Queues need resource bounds and explicit policies for stale or expired messages.

## 3. Three Rates Governing Backlog

Notation:

- `λ_in(t)`: rate at which messages are **accepted into the queue** at time `t`, in messages/second.
- `μ(t)`: rate at which messages are **processed and ACKed by consumers** at time `t`, in messages/second.
- `B(t)`: pending unfinished work in scope, usually viewed as `ready + unacknowledged` excluding external buffers.

In a simple model with **no drops, no routing changes, and no extra retries**:

\[
\frac{dB}{dt} \approx \lambda_{\mathrm{in}}(t)-\mu(t)
\]

When `λ_in > μ`, backlog grows; when `λ_in < μ` and backlog is positive, backlog shrinks. Once backlog hits 0, actual throughput cannot exceed arriving messages.

### A Measurement Caveat

RabbitMQ involves **publisher confirms, multi-queue routing, retries/requeues, DLXs, and TTLs**. Thus the formula holds only when defining **one single input/output queue flow**. One message routed to two queues creates **two queued work items**. Redeliveries should not be counted as fresh business events, whereas application republishes add new messages to the backlog.

## 4. Calculating a 90-Second Burst

Consider purely illustrative assumptions:

| Quantity | Before Burst | During Burst (90 s) | After Burst |
| --- | ---: | ---: | ---: |
| Arrival rate `λ_in` | 300 msg/s | **600 msg/s** | 300 msg/s |
| Total service capacity `μ` | **400 msg/s** | **400 msg/s** | **400 msg/s** |
| Initial backlog | 0 | 0 | Measured at burst end |

**During the 90 seconds**, backlog accumulates at:

\[
600 - 400 = 200\;\text{messages/second}
\]

Assuming steady rates with no drops/extra retries:

\[
B_{\mathrm{peak}}=200 \times 90=18\,000\;\text{messages}
\]

**After the burst**, publishers drop back to 300 msg/s while consumers keep processing 400 msg/s. Net drain capacity is only:

\[
400-300=100\;\text{messages/second}
\]

Therefore time to drain the **total backlog** near 0 is:

\[
T_{\mathrm{drain}} \approx \frac{18\,000}{100}=180\;\text{seconds}
\]

That is **3 minutes after the burst ends**, twice as long as the 90-second spike itself. Messages created late in the burst still wait while normal traffic keeps arriving behind them.

**Do not mistake 180 seconds for every message's wait time.** That is how long it takes to clear the backlog while 300 msg/s keep arriving. With a FIFO queue processing steadily at 400 msg/s, a message arriving right at the end of the burst behind 18,000 messages has an **estimated queue wait** around `18,000 / 400 = 45 seconds`, before adding processing time, ACKs, or retries. Actual wait times depend on scheduling, prefetch, payload size, consumer concurrency, and consumer fairness.

### Backlog Growth and Drain Model

~~~mermaid
flowchart LR
    A["Pre-burst<br/>B≈0"] -->|"600 in / 400 out<br/>90s"| P["End of burst<br/>B≈18,000"]
    P -->|"300 in / 400 out<br/>180s"| Z["Backlog cleared<br/>B≈0"]
~~~

In practice, backlog curves are **never perfectly straight lines**. Use these math estimates for initial sizing and **verify with live metrics** in production.

## 5. Translating Wait-Time SLOs Into Backlog Limits

Suppose product requirements demand **p95 time from event receipt to business completion ≤ 20 seconds**. Never just drop 20 seconds into a queue TTL and consider the problem solved.

If **queue waiting time alone** had a 20-second budget at 400 msg/s steady processing under simple FIFO:

\[
B_{\mathrm{ready,budget}} \approx 400 \times 20 = 8\,000\;\text{messages}
\]

This is an **estimated threshold**, not a p95 guarantee. In Section 4's burst, `B=8,000` is breached after just:

\[
\frac{8\,000}{600-400}=40\;\text{seconds}
\]

Meaning **well before the 90-second burst finishes**, merely "buffering more" already threatens queue wait budgets for incoming messages.

### Allocating the Latency Budget Properly

Break down end-to-end latency:

~~~text
T0: Business event created
T1: Publisher receives broker confirmation
T2: Message enters target queue
T3: Consumer receives delivery
T4: Consumer begins actual processing
T5: Database / business side effect commits

Publish delay         = T2 - T0
Queue waiting         = T3 - T2
Consumer local wait   = T4 - T3
Processing            = T5 - T4
End-to-end completion = T5 - T0
~~~

With a **20-second p95 end-to-end SLO**, you **do not get all 20 seconds for queue waiting**. Subtract publish time, processing time, downstream hops, and headroom for jitter/tail latency. Across sequential stages, never simply add independent p95s expecting the sum's p95; measure the real end-to-end distribution.

### A Practical Alerting Rule

- Alert early when **estimated backlog / actual processing rate** nears the wait budget, such as 50–70% of the limit.
- Track **oldest waiting message age** where reliably instrumented; age beats raw queue length whenever processing speeds vary.
- Separate **warnings** from **admission limits**: warnings trigger early scaling/investigation, whereas admission caps require business agreement on deferring vs. rejecting work.

## 6. p95/p99 Latency Is What Users Feel

A queue can show high average drain speed yet leave **a subset of messages stuck waiting long** when:

- Consumers pre-fetch many messages and execute sequentially (high prefetch).
- Certain messages take far longer than average.
- Retries/backoff or external APIs spread completion times widely.
- Sibling consumers run at uneven speeds.
- One queue mixes workloads with conflicting SLAs.

**High average throughput is not enough.** Processing 99% of events in 1 second while 1% wait 5 minutes still breaks SLAs for urgent events.

### Metrics Not to Confuse

| Metric | What It Measures | Limitation |
| --- | --- | --- |
| `messages_ready` | Messages ready for delivery | Excludes unacked deliveries |
| `messages_unacknowledged` | Delivered messages awaiting ACK | May be running or merely waiting inside consumers |
| ACK rate | Rate deliveries are acknowledged | Doesn't equal DB commit rate if code ACKs wrongly |
| Queue age / oldest waiting age | How long work has waited | Needs reliable instrumentation; Management UI doesn't always expose exact metrics for every queue type |
| Processing p95/p99 | Business execution duration | Excludes time spent waiting in queue |
| Event end-to-end p95/p99 | Creation through completion | Needs reliable correlation/`eventId` and synced clocks |
| Queue drain time | How long post-peak backlog takes to clear | Not equivalent to individual message latency |

## 7. Little's Law: Calculating Steady-State In-Flight Levels

Near steady state, **Little's Law** states:

\[
L=\lambda W
\]

Where `L` is average work inside the **segment under study**, `λ` is average completion rate, and `W` is average time spent in that segment.

For example, if processed throughput is 400 msg/s and each delivery remains unacked for 0.2 seconds on average:

\[
L \approx 400 \times 0.2 = 80\;\text{unacked deliveries}
\]

During bursts where backlog **grows continuously**, steady-state assumptions break down. **Never use Little's Law as a p99 guarantee** or claim every message waits exactly 0.2 seconds.

### Approximate Drain Time Formula

Given backlog `B` and processing rate `μ` exceeding arrival rate `λ`:

\[
T_{\mathrm{drain}} \approx \frac{B}{\mu-\lambda}
\]

Conditions: steady rates, `μ>λ`, no retry-generated backlog, no drops/TTL, and sufficient CPU/DB. If `μ ≤ λ`, no finite drain time exists under these assumptions.

## 8. Scaling Consumers: Must Increase Real Capacity, Not Just Instance Count

When bursts exceed capacity, the instinctive first step is scaling consumers:

~~~mermaid
flowchart TB
    Q[("orders.jobs.q<br/>Backlog")]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
    Q --> C4["Consumer 4"]
    C1 --> DB[("DB / downstream<br/>capacity ceiling")]
    C2 --> DB
    C3 --> DB
    C4 --> DB
~~~

**Adding consumers helps only if consumers are the bottleneck and downstream still has headroom.**

| Bottleneck | Does Adding Consumers Help? | Proper Fix |
| --- | --- | --- |
| App CPU at 100%, DB healthy | Yes, if extra CPU/nodes added | Scale consumers and measure |
| Database caps at 450 tx/s | Unlikely to pass DB ceiling | Optimize queries/DB, rate-limit, partition writes |
| Downstream API quota 200 req/s | Extra consumers trigger 429s/timeouts | Respect quotas, use token buckets / bounded concurrency |
| RabbitMQ network/storage pressured | Adding consumers won't fix publish/queue bottlenecks | Check resource alarms, queue placement, I/O |
| Messages held unacked from missing ACKs | Extra consumers only mask the bug | Fix ACK/error handling and monitoring |

### Capacity Planning Example

To sustain **600 msg/s** when each consumer reliably handles **75 msg/s**, initial consumer count is:

\[
C_{\mathrm{min}}=\left\lceil\frac{600}{75}\right\rceil=8
\]

Yet eight consumers hit 600 msg/s only if **DB, network, broker, and downstream limits** also sustain 600 msg/s. Always budget extra headroom for resource distribution, tail latency, and recovery overhead.

## 9. Autoscale by Backlog and Deadlines, Not Just CPU

CPU-only autoscalers **react too late** when consumers spend most of their time waiting on databases/APIs. Track:

- **Backlog:** `messages_ready + messages_unacknowledged`, interpreting unacked carefully.
- **Backlog growth rate:** `arrival - completion`.
- **Estimated queue wait:** `ready / effective ACK throughput`, with explicit cautious assumptions.
- **Oldest ready message age / remaining deadline** if instrumented by the app.
- **DB/API headroom:** concurrency caps, connection pools, p95 latency, error rates.
- **Consumer warm-up time:** scaling takes seconds/minutes, so use predictive/early thresholds.

### Illustrative Policy

~~~text
Every 15 seconds:
  if estimated_wait > 8s for 3 consecutive windows
     and downstream has headroom:
         add 1-2 consumers, up to C_max

  if estimated_wait < 2s for several minutes
     and queue/consumers steady:
         scale down step-by-step after cooldown

  if downstream saturated:
         DO NOT scale consumers infinitely
         activate upstream admission/rate limiting
~~~

This is **policy pseudocode**, not default RabbitMQ or Spring AMQP logic. Always enforce scale-out caps, hysteresis/cooldowns, and failover impact checks.

## 10. Prefetch and Concurrency: Avoid "Hiding the Queue" Inside Consumers

With multiple consumers, high prefetch lets consumers **pre-fetch** many messages. Delivered-but-unfinished messages sit **unacknowledged**, absent from the ready queue. One slow consumer can hoard a big batch while fast peers sit idle.

~~~mermaid
flowchart LR
    Q[("Ready queue")] -->|"prefetch=50"| A["Slow Consumer A<br/>holds 50 unacked"]
    Q -->|"prefetch=50"| F["Fast Consumer B<br/>holds its own batch"]
    A --> WA["A's internal wait time<br/>can grow huge"]
    F --> WF["B finishes fast<br/>yet cannot take A's batch"]
~~~

| Setting | Benefit | Burst Risk |
| --- | --- | --- |
| **Prefetch=1–5** | Minimal consumer hoarding; better fairness | Ultra-fast tasks may pay round-trip penalties |
| **Moderate prefetch (e.g. 10–20)** | Balanced pipelining for many workloads | Must monitor unacked and heap |
| **High prefetch (e.g. 100+)** | Cuts delivery wait for fast/batch handlers | Hoarding, heap, GC, larger crash recovery blasts |
| **Prefetch=0** | No prefetch limit | **Dangerous** with large messages or slow downstream |

**Prefetch is not worker thread count.** With **sequential** callbacks, `prefetch=100` never runs 100 transactions concurrently. When consumers offload to worker pools, enforce **bounded task queues**, ACK on the receiving channel after completion, and avoid `basicAck(tag,true)` when tasks finish out of order.

### Bounding In-Flight Memory

For example, **6 consumers × prefetch 20 × 256 KiB payload ≈ 30 MiB of body data** can sit delivered/outstanding under simple per-consumer rules. Actual heap usage **is not just 30 MiB**: objects, JSON decoding, buffers, GC, client overhead, and batches add substantially more.

With 2 MiB payloads, that same window holds **240 MiB of bodies alone**. Bursts of large messages therefore need **byte** quotas alongside **message-count** caps.

## 11. When You Can't Keep Up: Admission Control and Rate Limiting

Autoscaling isn't always fast enough. When SLOs face breach, decide at the door whether to **accept, defer, or reject** work:

~~~mermaid
flowchart TD
    R["Incoming work request"] --> A{"Latency budget and<br/>capacity left?"}
    A -->|"Yes"| Q["Accept, persist durably, publish"]
    A -->|"Temporarily overloaded, still valuable"| P["Record as deferred / outbox<br/>return PENDING status"]
    A -->|"Out of budget or expired"| E["Reject/quarantine per contract<br/>notify caller clearly"]
~~~

Depending on business rules:

- **Rate limit / token bucket:** cap admitted rate by client quota or true processing capacity.
- **Concurrency cap:** prevent excessive simultaneous transactions/downstream calls.
- **Shed low-priority work:** defer non-urgent jobs or route them to separate queues; **never silently drop critical tasks**.
- **Defer to durable outbox:** accept with `PENDING` status and process later if contracts permit longer waits.
- **Reject explicitly:** return overload errors with backoff guidance when API contracts allow (e.g., proper HTTP 429/503), never returning "success" for unsaved work.

**Backpressure must reach upstream.** Letting RabbitMQ bloat without adjusting intake pushes deadlines further out of reach.

## 12. Bounded Buffers: Queue `max-length`, `max-length-bytes`, and Overflow

RabbitMQ bounds **queued counts** and **bytes** via queue configs/policies:

| Mechanism | Purpose | What Never to Assume |
|---|---|---|
| `max-length` | Caps **ready** messages per RabbitMQ semantics | Total ready + unacked stays under this value |
| `max-length-bytes` | Caps **ready** body bytes per semantics | It caps total broker RAM |
| `overflow=drop-head` | Evicts oldest head messages when exceeded; may go to DLX | Safe for critical order streams |
| `overflow=reject-publish` | Rejects excess publishes; publisher confirms may NACK | All callers see a synchronous exception from `basicPublish` |
| `overflow=reject-publish-dlx` | Rejects publish and attempts dead-lettering | Any DLQ guarantees 100% retention in all failures |
| Message/queue TTL | Limits how long messages wait in queue | Guarantees every event processes before business deadline |

Configure limits **via operator policies** where possible for safe tuning instead of rigid x-arguments requiring queue redeclaration/migration. Verify exact policy keys, queue-type behavior, and length/byte accounting for your **RabbitMQ version**. Unacked deliveries normally **do not** count toward ready `max-length`, so monitor both.

### When Overflow Rejects Publishes

If business rules forbid **silently dropping work**, pair **`reject-publish`** overflow with publisher confirms and a durable outbox:

~~~text
Queue exceeds limit
    -> Broker can NACK publish attempt
    -> Publisher retains outbox record
    -> Retry with backoff / rate throttling
    -> Consumers drain backlog; queue frees space
~~~

This is a design flow, **not a promise every overflow immediately fires an isolated NACK**. When a publish routes to multiple queues, analyze composite outcomes and RabbitMQ semantics. Missing confirms still yield **`UNKNOWN`**.

### When `drop-head` Is Acceptable

For a **transient price-snapshot stream**, stale snapshots may lose relevance. Evicting older ones to prioritize current state makes sense. Yet for **payment commands**, silent `drop-head` loses business work. Define "discardable vs. must-deliver" contracts before choosing overflow.

## 13. TTL and Business Deadlines Are Two Separate Layers

RabbitMQ supports **message TTL** (via queue policy or per-message expiration) so waiting messages expire and drop/dead-letter per config.

**TTL is not a 20-second completion guarantee.** A message can deliver to a consumer just before TTL expires, then wait in a local buffer or slow handler; queue-level TTL cannot abort side effects already running.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant API as Business DB/API
    B->>C: Deliver job at t=18s (TTL 20s)
    Note over C: Message left ready queue
    C->>C: Waits 5s for worker
    C->>API: Execute business call at t=23s
    Note over API: Past 20s deadline unless checked
~~~

### Checking Deadlines at the Consumer

If work truly loses validity after a deadline, publishers attach metadata like:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "createdAtEpochMs": 1795842000000,
  "deadlineAtEpochMs": 1795842020000
}
~~~

Consumers must **check deadlines before executing side effects**, and re-check before irreversible steps if processing takes long; upon expiration, apply an explicit policy:

- **Discard + audit/ACK** if stale events have zero value and dropping is allowed.
- **Reject without requeue → DLQ/quarantine** if investigation is desired with verified DLX/bindings.
- **Reject at ingress API** or route to compensation/`TIMEOUT` workflow if users need notification.

Generate deadlines from **trusted clocks** with synchronized timekeeping, and **never trust arbitrary untrusted client headers to skip critical transactions**. RabbitMQ expiration typically triggers at queue head or per queue mechanics; never assume sub-millisecond expiration accuracy.

## 14. DLX/DLQ and Retries During Bursts

When downstream fails, immediate retries **amplify** the burst:

~~~mermaid
flowchart LR
    Q[("orders.jobs.q")] --> C["Consumer"]
    C -->|"Transient error"| R["Retry scheduler<br/>backoff + jitter"]
    R -->|"Due"| Q
    C -->|"Permanent error / exhausted"| D{"Dead-letter exchange"}
    D --> DLQ[("orders.failed.q")]
~~~

If consumers spin on `basicNack(tag,false,true)` during a DB outage, messages redeliver instantaneously, spiking **redelivery rate, CPU, network, and wait times for healthy messages**, slowing burst recovery.

Retry design needs:

1. **Transient vs. permanent classification**; bad routing/keys/schemas must never hot-retry like brief disconnects.
2. **Attempt budgets and business deadlines**; stop retrying expired events.
3. **Backoff + jitter** so retries don't stampede in the same second.
4. **Durable retry queues/workflows** with attempt metadata; note app republishes create fresh messages.
5. **Tested DLX/DLQ** routes, durability, retention, alerts, and replay runbooks.
6. **Consumer idempotency**, since retries and redeliveries still risk duplicates.

**DLQs do not capture `UNKNOWN` publish attempts:** publishers hold source events in outboxes to retry with the same `eventId`. DLX/DLQs handle messages **already queued** that hit dead-letter conditions.

## 15. Comparing Three Strategies Under the Same Burst

Returning to 600 msg/s for 90 seconds, then 300 msg/s:

| Strategy | Service Capacity in Burst | Backlog Growth Rate | Backlog at 90s | Est. Queue Wait for Last Burst Message |
| --- | ---: | ---: | ---: | ---: |
| **Buffering only** | 400 msg/s | 200 msg/s | 18,000 | `18,000/400 ≈ 45s` |
| **Scale consumers (downstream headroom)** | 500 msg/s | 100 msg/s | 9,000 | `9,000/500 ≈ 18s` |
| **Capacity matches peak** | 600 msg/s | ≈0 msg/s | ≈0 (ignoring jitter) | No sustained backlog growth |

Numbers represent an **idealized model**, not benchmarks. They assume scaled capacity activates at burst start, steady rates, FIFO, and zero retries/errors. Real scaling takes time, processing varies, and RabbitMQ/DB add latency, requiring extra margin.

### If Scaling Only to 500 msg/s

End-of-burst backlog is ~`9,000`. Post-burst arrival drops to 300 msg/s, giving net drain `500 − 300 = 200 msg/s` and drain time:

\[
T_{\mathrm{drain}}\approx 9\,000/200=45\;\text{seconds}
\]

This may **fit a 20-second queue-wait budget in the simplified model**, yet excludes internal buffering and processing time. Always measure end-to-end p95/p99.

### When Downstream Caps at 450 msg/s

If the DB handles at most 450 transactions/s, spawning 20 consumers won't push throughput past 450. Under a 90-second 600 msg/s burst, backlog still grows at **at least ~150 msg/s** unless ingress is throttled. Meeting deadlines requires **selective admission/throttling**, DB optimization, or an explicitly deferred contract.

## 16. Java Client: Configurable-Rate Publisher Demo with Confirms

This demo generates **adjustable ingress**, attaching creation timestamps and deadlines rather than acting as a microsecond-accurate load generator. Uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), Java 11+, broker `localhost:5672`, existing vhost `burst-lab`, and a lab account authorized to declare topology and publish.

Publisher declares a **durable direct exchange** and **durable queue**, emits persistent messages with confirms enabled, confirms in batches to reduce overhead, and caps total lab message count.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class BurstPublisherDemo {
    private static final String EXCHANGE = "burst.events";
    private static final String QUEUE = "burst.tasks.q";

    public static void main(String[] args) throws Exception {
        int count = args.length > 0 ? Integer.parseInt(args[0]) : 1000;
        int targetRate = args.length > 1 ? Integer.parseInt(args[1]) : 200;
        if (count < 1 || count > 100_000 || targetRate < 1) {
            throw new IllegalArgumentException(
                "Usage: BurstPublisherDemo <1..100000> <ratePerSecond>");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("burst-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "task.created");

            AtomicInteger returned = new AtomicInteger();
            channel.addReturnListener(message -> {
                returned.incrementAndGet();
                System.err.println(
                    "UNROUTABLE messageId="
                    + message.getProperties().getMessageId());
            });

            channel.confirmSelect();
            long startNanos = System.nanoTime();
            String runId = UUID.randomUUID().toString();

            for (int i = 1; i <= count; i++) {
                String eventId = runId + "-task-" + i;
                long now = System.currentTimeMillis();
                long deadline = now + 20_000L; // Lab: 20 seconds.
                byte[] body = eventId.getBytes(StandardCharsets.UTF_8);

                var properties = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("text/plain")
                    .deliveryMode(2)
                    .headers(Map.of(
                        "createdAtEpochMs", now,
                        "deadlineAtEpochMs", deadline,
                        "eventId", eventId))
                    .build();

                channel.basicPublish(
                    EXCHANGE, "task.created", true, properties, body);

                // Wait for confirms every 100 messages; not per message.
                if (i % 100 == 0) {
                    channel.waitForConfirmsOrDie(10_000L);
                }

                // Pace against elapsed run time.
                long desiredNanos = (long) i * 1_000_000_000L
                    / targetRate;
                long remaining = desiredNanos
                    - (System.nanoTime() - startNanos);
                if (remaining > 0) {
                    long millis = remaining / 1_000_000L;
                    int nanos = (int) (remaining % 1_000_000L);
                    Thread.sleep(millis, nanos);
                }
            }
            // Wait final partial batch if count not divisible by 100.
            if (count % 100 != 0) {
                channel.waitForConfirmsOrDie(10_000L);
            }

            if (returned.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable messages: " + returned.get());
            }
            System.out.printf(
                "Sent and confirmed %d attempts; target=%d msg/s%n",
                count, targetRate);
        }
    }
}
~~~

### Demo Limitations

1. **`channel.confirmSelect()`** enables confirms pre-publish; `waitForConfirmsOrDie` checks broker publish acceptance, **not** consumer completion.
2. **`mandatory=true`** requests return when unroutable to any queue under applicable conditions; returns are tracked separately from confirms.
3. `targetRate` is a **target**, not a strict guarantee. `waitForConfirmsOrDie`, OS scheduling, network, and storage can lower actual speed.
4. `desiredNanos` pacing avoids accumulating per-sleep drift, yet is neither a production token bucket nor a precision benchmark harness.
5. `deadlineAtEpochMs` is an **application contract**; RabbitMQ does not read this header to delay or drop messages. Consumers must enforce it.
6. On timeout/disconnect, outcomes become **`UNKNOWN`**; the demo throws. Real systems keep outbox records, retry with the same `eventId` and new attempts, and enforce idempotency.
7. The demo creates no DLX/DLQ or queue limits; test those separately on a lab vhost before rollout.

## 17. Java Client: Manual-ACK Consumer with Deadline Enforcement

This consumer reads the same queue using `prefetch` and `processingDelayMs` arguments. It inspects **headers** for timestamps/deadlines before running and handles expired messages explicitly.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class BurstConsumerDemo {
    public static void main(String[] args) throws Exception {
        int prefetch = args.length > 0 ? Integer.parseInt(args[0]) : 5;
        int delayMs = args.length > 1 ? Integer.parseInt(args[1]) : 100;
        if (prefetch < 1 || delayMs < 0) {
            throw new IllegalArgumentException(
                "Usage: BurstConsumerDemo <prefetch>=1+ <delayMs>=0+");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("burst-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(prefetch);

            DeliverCallback onDelivery = (consumerTag, message) -> {
                long tag = message.getEnvelope().getDeliveryTag();
                Map<String, Object> headers =
                    message.getProperties().getHeaders();
                Object rawDeadline = headers == null
                    ? null : headers.get("deadlineAtEpochMs");
                Object rawCreatedAt = headers == null
                    ? null : headers.get("createdAtEpochMs");

                if (!(rawDeadline instanceof Number)
                    || !(rawCreatedAt instanceof Number)) {
                    System.err.println(
                        "INVALID_METADATA tag=" + tag);
                    // Can dead-letter if queue configures DLX.
                    channel.basicReject(tag, false);
                    return;
                }

                long deadline = ((Number) rawDeadline).longValue();
                long createdAt = ((Number) rawCreatedAt).longValue();
                long started = System.currentTimeMillis();

                if (started >= deadline) {
                    System.err.printf(
                        "EXPIRED_BEFORE_PROCESSING tag=%d ageMs=%d%n",
                        tag, started - createdAt);
                    // In lab: do not requeue. Production needs audit/DLQ
                    // or EXPIRED state per business contract.
                    channel.basicReject(tag, false);
                    return;
                }

                String eventId = message.getProperties().getMessageId();
                String body = new String(
                    message.getBody(), StandardCharsets.UTF_8);

                try {
                    // Simulation only; production commits idempotently
                    // and handles mid-flight deadline breach.
                    Thread.sleep(delayMs);
                    if (body.isBlank()) {
                        throw new IllegalArgumentException("Empty payload");
                    }
                } catch (IllegalArgumentException permanentError) {
                    channel.basicNack(tag, false, false);
                    return;
                } catch (InterruptedException stopping) {
                    Thread.currentThread().interrupt();
                    // Lab: route to error path if DLX exists.
                    channel.basicNack(tag, false, false);
                    return;
                }

                long committedAt = System.currentTimeMillis();
                if (committedAt > deadline) {
                    System.err.println(
                        "COMPLETED_LATE eventId=" + eventId);
                }
                // ACK after simulated logic completes.
                channel.basicAck(tag, false);
                System.out.printf(
                    "eventId=%s prefetch=%d ageMs=%d redelivered=%s%n",
                    eventId, prefetch, committedAt - createdAt,
                    message.getEnvelope().isRedeliver());
            };

            channel.basicConsume(
                "burst.tasks.q", false, onDelivery,
                tag -> System.err.println("Cancelled: " + tag));

            System.out.println("Running; Enter to stop");
            System.in.read();
        }
    }
}
~~~

### Key Points to Understand

- `basicConsume(..., false, ...)` enables **manual acknowledgement**; `basicAck(tag,false)` runs on the **exact receiving channel**.
- `prefetch` controls pre-delivered count, **not worker threads**. This example runs sequentially on one consumer callback.
- When expired **before processing**, the example uses `basicReject(tag,false)`. Without a DLX, messages drop. Use only when business rules **permit discarding/quarantining**; critical events need different policies.
- If expired **during processing**, this code just prints `COMPLETED_LATE` afterward; production must check deadlines at **safe points before irreversible side effects**, cancelling/compensating or allowing late completion per contract.
- `Thread.sleep` only simulates lab delay, **not a real DB transaction**. Production needs `eventId` idempotency, bounded retries, and graceful shutdown.
- If `basicAck` fails over the network, messages can redeliver on channel close. `redelivered` is not a retry counter.

## 18. Spring AMQP: Bounded Concurrency and Prefetch Configuration

In Spring Boot with `spring-boot-starter-amqp`, **simple** listener container setup:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: burst-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 4
        max-concurrency: 8
        prefetch: 10
~~~

| Setting | Meaning |
| --- | --- |
| `simple.concurrency: 4` | Starts with four container-managed consumers |
| `simple.max-concurrency: 8` | Internal simple-container autoscaling ceiling |
| `simple.prefetch: 10` | Standard limit of up to 10 unacked deliveries **per consumer** |
| `simple.acknowledge-mode: auto` | Container **ACKs after listener success** per Spring semantics, unlike AMQP `autoAck=true` |
| `publisher-confirm-type: correlated` | Enables `CorrelationData` matching for `RabbitTemplate` |
| `publisher-returns` and `mandatory` | Detects unroutable publishes |

With **4 consumers × prefetch 10**, up to ~**40 unacked deliveries** can exist here. If scaled to 8 consumers, ~**80**, excluding peer consumers/services. Actual counts depend on batching, broker policies, and Spring AMQP version; inspect Management UI/metrics rather than reading YAML alone.

### Deadline-Aware Synchronous Listener

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DeadlineAwareTaskListener {
    private final TaskBusinessService service;

    public DeadlineAwareTaskListener(TaskBusinessService service) {
        this.service = service;
    }

    @RabbitListener(queues = "burst.tasks.q")
    public void receive(Message message) {
        var props = message.getMessageProperties();
        Object raw = props.getHeaders().get("deadlineAtEpochMs");
        if (!(raw instanceof Number)) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid deadline header");
        }

        long deadline = ((Number) raw).longValue();
        if (System.currentTimeMillis() >= deadline) {
            // Use only if business rules allow skipping expired tasks.
            // Real systems record EXPIRED/audit/DLQ appropriately.
            throw new AmqpRejectAndDontRequeueException(
                "Task expired before processing");
        }

        String eventId = props.getMessageId();
        String payload = new String(
            message.getBody(), StandardCharsets.UTF_8);
        service.processIdempotently(eventId, payload, deadline);
        // Spring AUTO ACKs when listener returns normally.
        // Service must commit before returning.
    }
}
~~~

`TaskBusinessService` must be **implemented separately**, e.g., using `@Transactional` and a `processed_message(consumer_name,event_id)` deduplication table. Production services should **re-verify deadlines right at side effects** for multi-step work; an entry check never guarantees completion before the deadline.

**Spring `AUTO` vs. AMQP `autoAck=true`**: Spring container manages ACKs by listener outcome; swallowing exceptions and returning normally ACKs incomplete work. Under `MANUAL`, explicitly invoke `basicAck(tag,false)` post-commit on the right channel. Pick one clear mode; never double-ack.

### Spring Publisher: Correlating Confirms and Deadlines

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class TaskPublisher {
    private final RabbitTemplate template;

    public TaskPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishOnce(String eventId, String payload)
            throws Exception {
        long created = System.currentTimeMillis();
        long deadline = created + 20_000L;
        CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());

        template.convertAndSend(
            "burst.events", "task.created", payload,
            message -> {
                var p = message.getMessageProperties();
                p.setMessageId(eventId);
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                p.setHeader("createdAtEpochMs", created);
                p.setHeader("deadlineAtEpochMs", deadline);
                return message;
            },
            attempt
        );

        var confirm = attempt.getFuture().get(5, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException("Broker NACK");
        }
        if (attempt.getReturned() != null) {
            throw new IllegalStateException("Message unroutable");
        }
        // Broker confirm does not prove consumer committed.
    }
}
~~~

`TaskPublisher` shows a **single publish attempt** using Spring AMQP `CorrelationData.getFuture()` and `getReturned()`. **Never retry blindly on `Future.get` timeout**: outcome may be `UNKNOWN` where the broker accepted the message yet the confirm dropped. Production outbox relays persist state, cap in-flight, apply backoff, and reuse `eventId`.

## 19. Testing Queue Limit Policies in the Lab Vhost

On an **isolated environment** where you have admin permissions, configure test queue bounds via RabbitMQ CLI:

~~~bash
rabbitmqctl set_policy -p burst-lab burst-bounds '^burst\.tasks\.q$' '{"max-length":8000,"overflow":"reject-publish"}' --apply-to queues
~~~

Intended effect: `burst.tasks.q` caps ready messages near 8,000 with **`reject-publish`** at threshold. **Verify syntax, permissions, version, queue type, and effective policy** on your environment; higher-priority policies or operator policies can alter effective bounds.

**This is a lab command example, not executed output.** Never apply directly to production or match real queue patterns. If overflow rejects publishes, publishers must process confirm/NACK/`UNKNOWN` and **never delete unconfirmed outbox events**.

### Why Not Set `max-length` Equal to the SLA?

- `max-length=8000` caps **ready message count**, not "20 seconds" inside the broker.
- If throughput drops from 400 to 200 msg/s, 8,000 messages take far longer than 20 seconds.
- **Unacknowledged** messages still represent unfinished work even when excluded from Ready.
- If events dead-letter or get rejected, source policies and business outcomes are needed—never silently drop critical commands.

## 20. Lab A: Controlled Burst Creation and Metrics Collection

**Do not try pushing 600 msg/s on tiny lab hardware.** Scale to match your lab. Run only inside vhost `burst-lab` on dedicated queues with no unintended consumers.

### Setup

1. Provision the lab vhost/user and `RABBITMQ_USER`/`RABBITMQ_PASSWORD` environment variables in an authorized setup.
2. Compile Sections 16 and 17 Java examples with RabbitMQ Java Client on the classpath.
3. Run the publisher **briefly** (e.g., 1 message) or pre-declare topology via admin tools; verify the queue starts empty before each run.
4. Start the consumer first with `prefetch=5` and `delayMs=100`.
5. Emit a burst exceeding consumer speed, keeping **message count and duration bounded**.

~~~text
# Terminal 1 - lab consumer, 100 ms / task (~10 msg/s/instance)
java BurstConsumerDemo 5 100

# Terminal 2 - lab publisher, 1000 messages, target 100 msg/s
java BurstPublisherDemo 1000 100
~~~

**Do not assume `targetRate=100` equals measured actual speed**; confirms, OS scheduling, or the broker can lower real rate. One consumer sleeping 100 ms averages at most ~10 msg/s sequentially before overhead. Thus backlog grows during the burst and drains once the publisher stops.

### Record Metrics Every 5–10 Seconds

| Checkpoint | Publishes Accepted/s | Consumer ACK/s | Ready | Unacked | Oldest Ready Age | p95 End-to-End |
| --- | --- | --- | --- | --- | --- | --- |
| Pre-burst | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* |
| Burst start | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* |
| Burst end | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* |
| Post-burst | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* |
| Backlog cleared | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* | *Measure* |

`Oldest ready age` often requires **application-level or specialized instrumentation**; RabbitMQ Management UI does not automatically guarantee exact age metrics across all queue types.

### CLI Queue Check

~~~bash
rabbitmqctl list_queues -p burst-lab name messages_ready messages_unacknowledged consumers
~~~

If `ready=0` yet `unacked>0`, **never** conclude work is finished.

## 21. Lab B: Scaling Concurrency and Testing Downstream Limits

Repeat the measurement with **two, four, and eight consumers** sharing the queue while holding arrival rate and simulated delay constant.

| Consumers | Simulated Delay | Theoretical Max Capacity (Ignoring Overhead) |
| ---: | ---: | ---: |
| 1 | 100 ms/message | 10 msg/s |
| 2 | 100 ms/message/consumer | 20 msg/s |
| 4 | 100 ms/message/consumer | 40 msg/s |
| 8 | 100 ms/message/consumer | 80 msg/s |

**Never assume actual results match the table.** Measure ACK rates, p95 event age, CPU/RAM, fairness, and drain times. With real databases, scaling concurrency can hit connection pool caps, row locks, or API quotas—causing throughput to plateau while latency climbs.

### Same Consumer Count, Different Prefetch

Hold four consumers and test `prefetch=1, 5, 20, 50` under identical load:

- `prefetch=1` minimizes hoarding and often improves fairness.
- `prefetch=50` pre-delivers many messages; demo callbacks still execute sequentially.
- Measure unacked and p95/p99 completion; **never pick high prefetch merely because Ready drops faster**.

If network RTT between clients and broker is substantial, moderate/high prefetch helps pipelining; if CPU/DB is saturated, high prefetch mainly inflates outstanding counts.

## 22. Lab C: 20-Second Deadlines and Expired Work

Using publisher `deadlineAtEpochMs=createdAt+20,000`:

1. Send enough messages to keep a backlog over 20 seconds (in the **lab**).
2. Watch `EXPIRED_BEFORE_PROCESSING`, `COMPLETED_LATE`, and `ACK` logs.
3. Check DLX/DLQ: **without a DLX**, `basicReject(tag,false)` drops messages; never assume "it went to DLQ" without verifying.
4. Compare policies for **droppable-when-late** vs. **must-process-even-late** jobs; split queues/routing/SLOs where requirements diverge.
5. Check publisher/consumer clock sync and authenticate deadline origins; never trust unverified client timestamps.

### Questions to Answer

**What does a 20-second SLO mean?** If a job finishes at second 23, should you:

- Log late completion and emit appropriate status?
- Reject before starting business side effects?
- Abort in-progress work or trigger compensation?
- Route to a separate queue for inspection?

Each choice carries different business consequences. **Never let a broker-level TTL decide business contracts implicitly.**

## 23. Lab D: Overflow Policies and Publisher Confirms

Use disposable test queues only:

1. Configure a small `max-length` via lab policy with `overflow=reject-publish`.
2. Stop the lab consumer so messages stay **ready**.
3. Publish beyond the limit with publisher confirms enabled.
4. Observe ACK/NACK/timeout results. **Never** treat `basicPublish` returning as confirmation.
5. Reconcile queue ready counts against unconfirmed outbox records.
6. Start the consumer, let backlog drain, and have the publisher relay retry with backoff.

**Expectation to verify:** when overflow rejects publishes, publishers can receive **publisher confirm NACKs** per RabbitMQ semantics. If the connection drops before confirm arrives, status stays **`UNKNOWN`**. Setting a queue length limit does not automatically cap unacked messages at `max-length`.

### Another Experiment: DLX and TTL

Configure a lab queue with **message TTL + valid DLX** and let a message expire. Verify where expired messages dead-letter and how replay works. TTL caps **queue wait duration**, never replacing consumer deadline checks once delivered prior to expiration.

## 24. Lab E: Consumer Crash and Recovery Impact

While a consumer holds many unacked deliveries:

1. Monitor `messages_unacknowledged` and active `eventId`s.
2. **Stop your own lab consumer process**—never kill production brokers/clusters.
3. Wait for the broker to detect channel/connection loss and requeue/redeliver unacked messages.
4. Start a fresh consumer; compare duplicate callbacks vs. unique side effects.
5. Repeat with low vs. high prefetch to compare recovery blast radius.

Notice **deliveries can outnumber unique events**, and high prefetch leaves more work stranded mid-flight. Never call Ready=0 data loss while messages sit unacked; reconcile unacked and commit records.

With **quorum queues**, test failing over one lab node while majority survives; publishers and consumers still need reconnects, confirms, manual ACKs, and idempotency. Quorum does not eliminate duplicates caused by post-timeout publish retries.

## 25. Reading the Dashboard to Decide Action

| Observation | Likely Cause | Priority Action |
| --- | --- | --- |
| Ready rises, steady ACK/s, higher publisher/s | Burst exceeds service rate | Estimate drain time, scale if downstream has headroom |
| Ready drops quickly, unacked climbs, p99 degrades | Prefetch/worker queues hoarding work | Lower prefetch/bound queues, measure consumer wait |
| Ready climbs, low consumer CPU, high DB latency | DB/API bottleneck | Lower concurrency, optimize DB, rate-limit upstream |
| Confirm latency climbs, broker memory/disk alarm | Broker resource pressure | Backpressure publishers, adjust storage/retention |
| NACK/returns spike as queue hits max-length | Admission cap active | Check outbox retry/backoff, notify callers |
| Redeliveries and DLQ surge post-burst | Retry storms, data/downstream errors | Classify errors, stop hot retries, inspect DLQ |
| p95 event age rises despite low Ready | Consumer buffering or slow processing | Measure local waits and processing delays |
| Deadline violations climb | Work missing SLOs | Adjust admission, capacity, split streams |
| Queue lacks leader/quorum | Broker/cluster outage | Run quorum recovery runbook, pause upstream, protect outbox |

### Structured Log Sample

~~~json
{
  "service": "order-worker",
  "queue": "burst.tasks.q",
  "eventId": "evt-order-1001",
  "createdAtEpochMs": 1795842000000,
  "deadlineAtEpochMs": 1795842020000,
  "consumerReceivedEpochMs": 1795842008000,
  "processingFinishedEpochMs": 1795842012000,
  "prefetch": 10,
  "redelivered": false,
  "outcome": "COMMITTED",
  "ackAction": "ACK_REQUESTED"
}
~~~

This is an **illustrative application JSON log**, not RabbitMQ output. `ACK_REQUESTED` means the app invoked ACK; on network failure, the broker might not receive it. Never attach per-message `eventId`, `deliveryTag`, or `messageId` as Prometheus labels due to high cardinality. Aggregate metrics by service, queue, outcome, and environment.

## 26. Runbook When Bursts Threaten SLOs

**Detection Phase**

1. Read `publish ingress/s`, `ACK/s`, and `ready/unacked` backlogs.
2. Compute `net growth/s` and estimate `drain time` from current throughput.
3. Check `p95/p99 end-to-end age` and oldest message age if measured; never look only at queue length.
4. Check cluster/quorum health, disk/memory alarms, CPU/GC, DB latency, and API quotas.

**Mitigation Phase**

1. If downstream has headroom, scale consumers within limits; verify results rather than scaling blindly.
2. If downstream is saturated, **do not** keep adding consumers: rate-limit publishers/admission, shed low-priority work, or persist to durable outboxes when deferral is allowed.
3. Stop hot retries and contain DLQ/poison-message loops.
4. Review `max-length`/overflow settings before triggering unintended rejections or drops.
5. For expired work, apply business rules (expired/audit/reject/compensate); never silently ACK failures.

**Recovery Phase**

1. Let outbox relays retry with backoff, **preserving `eventId`** across attempts.
2. Monitor consumer duplicate suppression and confirm idempotent transactions.
3. Verify backlog drain, p95/p99 latency, and deadline violations normalize.
4. Reconcile returned, rejected, expired, dead-lettered, `UNKNOWN`, and retry-exhausted messages.
5. Write a postmortem covering trigger, peak rates, capacity bottlenecks, scaling/admission effectiveness, and forecasting updates.

## 27. Common Mistakes

| False Conclusion | Why Is It Dangerous? | Correct Thinking |
| --- | --- | --- |
| "RabbitMQ can buffer whatever we send." | Queues, RAM, and storage are finite; latency climbs | Set budgets and admission policies |
| "Adding another queue automatically speeds processing." | Workers/DB gain zero capacity | Scale the real bottleneck |
| "`Ready=0` means everything finished." | Deliveries may still sit unacked | Check ready + unacked + transaction state |
| "Drain time equals individual message latency." | Drain depends on net inflow; wait depends on queue position and service rate | Calculate both separately |
| "`Max-length=8000` guarantees wait ≤ 20 seconds." | Throughput varies, and unacked isn't in that budget | Use as guardrail; measure age/deadlines |
| "`TTL=20s` guarantees completion ≤ 20s." | TTL cannot stop already-delivered/executing jobs | Check deadlines before side effects |
| "`Prefetch=100` creates 100 workers." | Prefetch is delivery quota, not threads | Use bounded concurrency and measure |
| "Infinite consumer scaling survives any burst." | DB/APIs still cap capacity | Scale only within downstream headroom |
| "Overflow NACK means the event is lost forever." | Outbox can safely retry later | Track confirms/`UNKNOWN` and retry |
| "Confirm ACK means consumer committed." | Confirm only reflects broker receipt | Consumer transactions + ACKs |
| "`Requeue=true` adds automatic backoff." | Causes hot retry loops | Delays/budgets/DLX |
| "Quorum queues have no bottlenecks." | Quorum still has I/O, network, majority limits | Benchmark and maintain runbooks |
| "Publisher retries can't duplicate if `messageId` is set." | RabbitMQ doesn't auto-dedupe on standard `messageId` | Stable `eventId` + idempotent consumer |
| "Logging every full body is great monitoring." | Leaks PII/tokens and bloats storage | Structured metadata/traces, redact bodies |

## 28. Pre-Production Checklist

- [ ] Clear **throughput SLO** and **p95/p99 end-to-end latency SLO**.
- [ ] Estimated peak `λ_in`, service rate `μ`, max backlog, and drain time.
- [ ] Latency SLO budgeted across publish, queue wait, consumer wait, and processing.
- [ ] Reliable measurement of **event age/deadlines**, not just ready counts.
- [ ] Queue message/byte caps, retention/TTL/overflow aligned with business contracts.
- [ ] Rejection/drop rules intentional; must-deliver work never silently lost.
- [ ] Rate limits/admission control when out of capacity; clear caller feedback.
- [ ] Autoscaling includes upper caps, cooldowns, and downstream headroom checks.
- [ ] Prefetch, consumer count, and worker pools sized to DB/API capacity, RAM, and GC.
- [ ] Publisher confirms, return/NACK/`UNKNOWN` handling, durable outbox, and backoff/jitter.
- [ ] Consumers ACK post-transaction with `eventId` idempotency and no unsafe multi-acks.
- [ ] Deadline-aware consumer checks if business validity expires.
- [ ] Bounded retries, tested DLX/DLQ, and audited replay procedures.
- [ ] Dashboards tracking publish/s, ACK/s, ready/unacked, p95/p99 age, deadline misses, DB latency, and RAM/GC.
- [ ] Tested bursts, consumer crashes, broker/node failovers, and outbox recovery in lab/staging.
- [ ] Chosen classic/quorum and replication deliberately; managed disk/memory alarms and failure domains.
- [ ] Scoped vhost/ACLs, TLS where needed, secure secrets, and zero sensitive data in logs.

## 29. Self-Assessment Questions

1. Why do queues only **absorb** bursts rather than increasing actual processing capacity?
2. Arrival rate is 600 msg/s and successful ACK rate is 400 msg/s for 90 seconds; roughly how much backlog builds?
3. Post-burst arrival drops to 300 msg/s while service rate stays 400 msg/s. How long to drain 18,000 backlog in an ideal model?
4. Why does backlog drain time **not equal** an individual message's wait time?
5. With a 20-second queue-wait budget and 400 msg/s actual throughput, what is the estimated ready backlog limit? What invalidates that estimate?
6. During an unstable burst, why can't Little's Law serve as a p99 guarantee?
7. If the DB supports at most 450 tx/s, will scaling to 30 consumers guarantee 600 msg/s?
8. How can high prefetch drop Ready counts while driving p95/p99 end-to-end latency up?
9. Do `max-length` and `max-length-bytes` cap total ready + unacked?
10. With `overflow=reject-publish`, what outcomes must publishers handle and what role does the outbox play?
11. Why doesn't message TTL replace consumer deadline checks?
12. When a message expires pre-processing, why must business rules clearly decide among discard, reject, audit, or compensation?
13. What can unbacked `basicNack(tag,false,true)` cause when the broker is already overloaded?
14. Why can a CPU-only consumer autoscaler misreact when the DB is the bottleneck?
15. Design a lab comparing 1, 4, and 8 consumers with fixed prefetch; which variables stay constant and which metrics do you record?
16. A publisher loses confirm mid-burst: why must you never delete the outbox row or generate a new `eventId` to retry?
17. Do quorum queues eliminate duplicates from post-timeout publish retries?
18. Draft a runbook when queue age and deadline breaches rise even though `messages_ready` stays near 0.

## 30. References

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer/channel in-flight quotas.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycles and message management.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, overflow policies.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): TTL/expiration behavior.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): internal flow control and publisher pressure.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publisher blocking on resource alarms.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): two-way confirmations and delivery lifecycles.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): overflow/reject/expiration and dead-lettering.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, resource management, and delivery limits.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `basicPublish`, `basicQos`, `basicAck`, and confirms.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, correlated confirms, `@RabbitListener`, prefetch, and acknowledgement modes.

### Key Takeaway

**Burst absorption uses queues to convert sudden spikes into bounded backlogs, not to create infinite processing capacity.** Sustaining peaks while controlling wait times requires calculating **`λ_in − μ`, backlog, and drain time**, measuring **p95/p99 end-to-end latency**, and enforcing **deadline budgets**. Scale within limits when consumers/DB have headroom; when downstream saturates, **throttle admission, prioritize traffic, or return overload responses**. Match prefetch and concurrency to RAM/DB limits, remembering **`max-length`/overflow/TTL are guardrails**, never substitutes for consumer-side deadline checks. Prevent data loss or duplicate side effects across retries and failovers by combining **publisher confirms + outboxes + post-commit consumer ACKs + idempotency**, backed by backoff retries, DLX/DLQ, quorum/backups, metrics, and recovery runbooks.
