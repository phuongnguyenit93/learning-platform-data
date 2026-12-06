# In-Process Retries and Their Impact on Consumers in RabbitMQ

## 1. Problem to Solve

In an asynchronous order-processing system, **Billing Consumer** reads `orders.created` events from RabbitMQ and calls the database and an invoicing service.

Some failures are fleeting: the database just failed over, an HTTP endpoint returned `503` for 100 ms, the connection pool temporarily lacked a slot, or an optimistic lock conflicted. Instead of returning the message to the broker immediately for redelivery, the team wants to **retry immediately within the currently running execution**:

```text
Consumer receives one delivery
    → business call attempt 1: transient error
    → retry attempt 2: transient error
    → retry attempt 3: succeeds
    → ACK once
```

The solution sounds simple, yet it has major consequences:

- The message remains **Unacked** across all attempts.
- The consumer's prefetch credit is not released.
- If the listener runs synchronously, the consumer cannot process other deliveries while retrying.
- When multiple consumers hit a dependency failure simultaneously, continuous retries can cause **retry amplification**, lengthen tail latency, and overload downstream systems.
- If local retries take too long, the application may hit the **consumer acknowledgement timeout** depending on the RabbitMQ version and queue type.
- If a side effect already committed but the response was lost, retrying can produce **duplicate business effects**.
- Once attempts are exhausted, the application still has to decide between **ACK, NACK, dead-lettering, delayed retry, durable inbox, or manual intervention**.

This lesson belongs to the chapter **Retries and Failed Messages** in module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The module focuses on building asynchronous messaging systems with RabbitMQ, exchanging via exchanges/queues/bindings/routing using Java or Spring AMQP, while practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

### Learning Outcomes

After this lesson, you can:

1. Distinguish **in-process retry**, **broker requeue/redelivery**, **delayed retry queue**, and **republish**.
2. Explain why local retries **do not increment broker delivery count** and **do not create a new delivery tag**.
3. Calculate the cost of retries on **listener occupancy, Unacked, prefetch, throughput, p95/p99 latency, and downstream**.
4. Choose a retry policy based on **transient/permanent/unknown outcomes**, bounding attempt counts, duration, and total budget.
5. Write a Java consumer with **manual ACK, bounded retries, DLX for exhausted errors, interruption handling, and idempotency**.
6. Configure Spring AMQP **stateless retry advice**, understanding termination via `RejectAndDontRequeueRecoverer` and DLX.
7. Explain when to use **stateful retry** and when to switch to **delayed broker retry/durable inbox**.
8. Design monitoring, failure tests, runbooks, and pre-production checklists.

> **Technical scope:** RabbitMQ AMQP 0-9-1, long-lived `basic.consume`, and Spring AMQP listener containers. Code examples assume Java 17+ and RabbitMQ Java client 5.x. Where behavior varies by RabbitMQ version/queue type, the lesson states it explicitly rather than promising one universal behavior across all releases.

## 2. Proper Definition: Retrying Within the Same Delivery

**In-process retry** (local retry) is **re-invoking the business operation inside the application process while still handling the exact same message delivery**.

Example:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant C as Billing Consumer
    participant D as Database / HTTP API
    Q-->>C: basic.deliver(tag=42)
    C->>D: Attempt #1
    D-->>C: 503 / brief timeout
    Note over C: No ACK/NACK yet<br/>delivery stays Unacked
    C->>D: Attempt #2
    D-->>C: transient failure
    C->>D: Attempt #3
    D-->>C: COMMIT OK
    C->>Q: basic.ack(tag=42, multiple=false)
```

In this sequence:

- The broker issues only **one** `basic.deliver` with **one delivery tag**.
- Attempts #1, #2, and #3 all take place **inside the same callback/listener execution**.
- The consumer **does not ACK/NACK** between attempts.
- **There is no broker redelivery** simply because code invokes the business function again.
- The `redelivered` header sent by RabbitMQ **does not change** across local attempts.
- `basic.qos`/prefetch continues counting this delivery toward the Unacked count.
- If the callback finishes successfully, it ACKs exactly **once** after commit.

**Do not confuse:** Retry is an **application policy** concept; RabbitMQ only knows the delivery is outstanding. The broker cannot observe that the app called the API three times unless the app emits logs/metrics or publishes another event.

## 3. Four Mechanisms Commonly Lumped Together as "Retry"

| Mechanism | Does the message leave the current consumer? | Delivery tag | Prefetch credit | Cost / Risk |
| --- | --- | --- | --- | --- |
| **Local retry in callback** | **No**, until processing finishes or rejects | Remains the same across attempts | **Held** throughout the retry process | Blocks listener, accumulates latency |
| **`basic.nack(tag,false,true)`** | **Yes**: returns to queue for broker redelivery | New delivery gets a tag on the receiving channel | Released after broker processes NACK | Fast requeue loop, loses order, may switch consumer |
| **Delayed retry via DLX/TTL or scheduler** | **Yes**: event leaves the main processing path for a period | New delivery on return | Does not occupy main queue credit during delay | Needs topology, TTL/routing, durability |
| **Republish copy + ACK original** | **Yes**: creates a new publish | New delivery when copy arrives | Released after ACKing original | Needs confirms/returns and duplicate/loss handling |

### 3.1. Why `basic.nack(requeue=true)` Is Not Local Retry

```java
channel.basicNack(
        deliveryTag,
        false, // do not NACK multiple deliveries at once
        true); // ask RabbitMQ to requeue
```

That call **ends the current delivery from the broker's perspective**, allowing the message to be redelivered to another consumer or back to the previous one. It does not mean "call this Java method again immediately while keeping the same tag".

RabbitMQ warns that requeued messages can be redelivered **immediately**. If all consumers see the same failing dependency and continuously NACK/requeue, the system creates a **requeue/redelivery loop** burning CPU and bandwidth.

### 3.2. Local Retry Does Not Guarantee End-to-End At-Least-Once

An application can retry successfully and ACK, yet if:

- The publisher never got the event into the queue due to a wrong binding.
- The consumer ACKed before the database committed.
- The consumer retried a payment API with a new key and created two charges.
- No DLX was configured so the message was discarded upon exhaustion.

then the system can still miss or duplicate **business outcomes**.

Reliability requires combining **publisher confirms, mandatory returns, durable topology/persistent messages, consumer acknowledgements, outbox, and appropriate idempotency**.

## 4. Timeline: Retrying One Delivery and Impact on the Queue

### 4.1. Ready/Unacked State

```text
Initially:
  queue Ready=10, Unacked=0
  1 consumer, prefetch=1

Broker delivers m1:
  Ready=9, Unacked=1

Consumer runs attempt #1 (500 ms): error
  Ready=9, Unacked=1

Consumer runs attempt #2 (500 ms): error
  Ready=9, Unacked=1

Consumer runs attempt #3 (500 ms): success
  Ready=9, Unacked=1

Consumer ACKs m1:
  Ready=9, Unacked=0
  Broker can deliver m2 next
```

**Key point:** Throughout the retry, m1 remains **one** Unacked delivery, while m2..m10 remain Ready. If the listener has only one processing slot, **one failing message can occupy the entire consumer for several seconds**.

### 4.2. With Prefetch Greater Than One

```text
prefetch=8, 1 listener processing inline

Broker sends m1..m8:
  Unacked=8
  Ready still has m9..m10

Listener locally retries m1 for 3 seconds:
  m2..m8 have been delivered and sit in the client buffer.
  If the listener callback is sequential, they are not yet processed.
  The consumer has no credit to receive m9/m10.

When m1 is ACKed:
  Broker can send m9
  but this does not make m2..m8 waiting in the buffer run faster.
```

A large prefetch helps fast workloads pipeline deliveries, but with long local retries it also **increases the number of messages held at the client** and makes it harder for other application instances to pull work from the queue.

### 4.3. Multiple Competing Consumers

With 4 consumers, each with prefetch=1:

```mermaid
flowchart LR
    Q["billing.orders.q<br/>Ready backlog"] --> A["Consumer A<br/>m1 retries 3 times"]
    Q --> B["Consumer B<br/>m2 OK"]
    Q --> C["Consumer C<br/>m3 OK"]
    Q --> D["Consumer D<br/>m4 retries"]
    B --> DB["Billing DB"]
    C --> DB
    A -->|"holds Unacked"| W["No more sent to A<br/>until ACK/NACK"]
    D -->|"holds Unacked"| W
```

Consumers B and C can still process other messages. However:

- The number of truly available workers shrinks when multiple consumers retry simultaneously.
- Completion order may differ from enqueue order.
- A failing shared dependency can stall **all** consumers on retries, causing head-of-line blocking and dropping **consumer capacity**.
- Adding unlimited consumers just to mask retries can hammer a struggling API/DB even harder.

## 5. Relationship to Consumer Prefetch, Concurrency, and Fairness

### 5.1. Prefetch Is the Unacked Window

RabbitMQ typically applies `basic.qos(n)` per consumer with `global=false`:

```java
channel.basicQos(1);
channel.basicConsume(
        "billing.orders.q",
        false, // manual consumer acknowledgement
        deliverCallback,
        cancelCallback);
```

With `prefetch=1`, a consumer holds at most one unacknowledged delivery. While the listener retries m1, the broker will not send m2 even if the queue has a backlog.

| Prefetch | During Local Retry of One Message | What to Watch |
| ---: | --- | --- |
| 1 | Only one delivery occupies the consumer; minimal hoarding | Throughput, dispatch delay after ACK |
| 2–8 | A few other deliveries are already buffered on the client | Unacked per consumer, client buffer |
| 10–100 | Easy to hoard many deliveries when one callback stalls | Heap, P99 business latency, fairness |
| 0 | QoS **unlimited** count | Risk of flooding client with messages |

Prefetch **does not** limit how many times one delivery can be retried. Nor does it equal the number of DB transactions or business threads. If a callback spawns async tasks into an executor with an unbounded queue, additional bounds are needed in the application.

### 5.2. Consumer Capacity Is Not "Consumer Is Idle"

RabbitMQ displays **consumer capacity** (formerly consumer utilisation), reflecting the fraction of time the queue can deliver immediately to consumers.

Long local retries can starve consumers of credit, lowering consumer capacity and growing Ready. However:

- Low capacity can stem from CPU/DB overload, too few consumers, low prefetch, or retries.
- High capacity does not prove consumers complete **business work** quickly.
- Queue Ready=0 does not prove no work remains, because messages may be Unacked or in retry/DLQ.

Measure **ACK rate, Ready/Unacked, local retry rate, processing p95/p99, and downstream wait time** together.

### 5.3. Do Not Use `basic.get` to Infer Prefetch

`basic.get` is synchronous polling. RabbitMQ does not apply prefetch to `basic.get`, even with manual ACK. For continuous workers, use `basic.consume` or Spring `@RabbitListener` and regulate in-flight deliveries properly.

## 6. Cost: Why Can a Few Retries Sharply Reduce Throughput?

### 6.1. Each Attempt Extends Worker Occupancy

If one message takes 200 ms per HTTP call:

```text
No retry:
  Worker occupancy ≈ 200 ms

3 retry attempts (no delay):
  200 ms + 200 ms + 200 ms = 600 ms

3 retry attempts + backoff 100 ms, 200 ms:
  200 + 100 + 200 + 200 + 200 = 900 ms
```

In this example, **callback occupancy increases 4.5x**. The broker may not see the extra attempts, yet the worker thread stays occupied. If all consumers retry concurrently, throughput for new messages drops sharply.

### 6.2. Simple Probabilistic Model

Suppose each attempt fails transiently with probability `p`, assuming **independent** failures purely for illustration. With a limit of `N=3` attempts, the expected number of attempts is:

\[
E[A] = 1 + p + p^2.
\]

For example, `p=0.25`:

\[
E[A] = 1+0.25+0.0625=1.3125.
\]

If each attempt takes an average of 200 ms, excluding backoff:

\[
E[T_\text{busy}] \approx 1.3125 \times 0.2s = 0.2625s.
\]

To sustain `\lambda=60` messages/s, the average number of occupied worker slots estimated by Little's Law is:

\[
L \approx \lambda E[T] = 60 \times 0.2625 = 15.75.
\]

Even in an idealized model, **at least roughly 16 slots** are needed, before accounting for overhead, p99, job distribution, backoff, or downstream capacity.

**Warning on assumptions:** Real-world failures are typically correlated: a DB outage makes **all attempts** fail together. Then `p` across attempts is not independent, and the formula above **overly optimistically estimates** recovery odds.

### 6.3. Increasing Retries Amplifies Load on Dependencies

Suppose 50 messages/s arrive and each calls HTTP up to 3 times while the API is failing:

```text
Incoming to RabbitMQ      : 50 messages/s
HTTP attempts if all fail : 50 × 3 = 150 calls/s
HTTP error budget         : increasingly depleted
Queue backlog             : grows as completion slows
Consumer Unacked          : held longer
```

**Retry storms** occur even when the application **never NACKs/requeues** to the broker. Therefore, in-process retries also require a **retry budget, circuit breaker, concurrency limits**, and error classification.

### 6.4. Why Should You Not Optimize Solely for "Retry Success Rate"?

A message might succeed on attempt 5 while tying up a worker for 30 seconds, causing 100 other messages to breach SLA. The "event eventually succeeded" ratio may look good while **end-to-end p99 and queue lag deteriorate**.

Measure both **retry salvage rate** *and* **resource cost**, not just post-retry success rate.

## 7. Which Errors Should Be Retried In-Process?

### 7.1. Not Every Exception Is Transient

| Error Type | Examples | Local Retry? | Typically Appropriate Action |
| --- | --- | --- | --- |
| **Brief transient** | Rare DB connection reset, fleeting HTTP 503 | **Yes, tightly bounded** | 1–3 attempts, tiny delay, metrics |
| **Optimistic locking conflict** | Row version just updated | Yes if state is reloaded and safe | Retry independent idempotent transaction |
| **Rate limit/429** | API requests `Retry-After: 30s` | **Do not block listener 30s** | Delayed retry/circuit breaker |
| **Prolonged outage** | DB disconnected for minutes | **No**, local retry causes congestion | Pause/cancel consumers or delayed retry |
| **Permanent validation** | Invalid JSON schema, missing required field | **No** | Reject no-requeue → DLQ/parking |
| **Authorization/configuration** | Bad token, RabbitMQ `ACCESS_REFUSED` | Do not hot-retry | Fix config/secret/ACL |
| **Entity not found due to early event** | Dependent event not yet arrived | Do not retry indefinitely | Durable inbox, deadline-bounded retry |
| **Unknown outcome** | HTTP timeout after server may have committed | Only with idempotency key | Reconcile or retry with same key |
| **Insufficient storage/quorum** | Broker unavailable | Consumer local retry won't fix broker | Recover infrastructure, outbox/recovery |

### 7.2. Distinguish "Connection Error" from "Business Definitely Not Executed"

A timeout does not necessarily mean the side effect did not occur:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Payment API
    participant DB as Payment DB
    C->>A: Capture(paymentId=PAY-1)
    A->>DB: COMMIT capture
    DB-->>A: OK
    A--xC: response lost
    Note over C: Client sees timeout,<br/>uncertain if captured
    C->>A: Retry with SAME idempotency key
    A-->>C: Return previous capture result
```

If you retry a payment with a **different idempotency key**, you can double-charge. The system must have a stable `eventId`, operation key, or transaction state reconciliation step.

### 7.3. Classify Exceptions First—Do Not Catch Everything and Retry

```java
// ANTI-PATTERN: every error is retried, including logic bugs.
for (int i = 0; i < 10; i++) {
    try {
        process(message);
        break;
    } catch (Exception ignored) {
        Thread.sleep(1_000);
    }
}
```

This snippet does not even track whether the last attempt succeeded; if it still ACKs after the loop, failed messages are dropped from the queue. Replace it with an **explicit retry policy** and a single terminal branch for success/failure.

## 8. Retry Policy: Bounding Attempts, Duration, Delay, and Concurrency

A policy must specify:

```yaml
# Application pseudo-configuration, not RabbitMQ keys.
consumerLocalRetry:
  maxAttempts: 3            # Includes the initial attempt
  maxElapsedMs: 1500        # Total local retry elapsed time
  initialBackoffMs: 100     # If short delay is allowed
  maxBackoffMs: 300
  retryableErrors:
    - BriefDbConnectionError
    - ShortHttp503Error
  nonRetryableErrors:
    - ValidationError
    - PermissionDenied
  concurrentRetryBudget: 4 # Per instance; add cluster limit if needed
  exhaustedAction: DEAD_LETTER_OR_DELAYED_RETRY
```

This is an **illustrative app config**. The RabbitMQ broker does not read these keys. Developers must implement/instrument them in code or configure Spring Retry accordingly.

### 8.1. Should "Immediate" Retry Sleep?

Strict **immediate retry** invokes the operation again with zero delay. This suits very short or non-time-dependent errors, such as an optimistic lock with state refresh. However, during an overload HTTP 503, instant retry can weaken the dependency further.

Two options:

- **0 delay, very few attempts:** only when the failure truly recovers immediately and resources are not overloaded.
- **Short backoff with jitter:** fits transient I/O, though since it holds the consumer thread/Unacked, keep the total budget small.

If waiting **seconds to minutes** is needed, consider **delayed retry outside the callback** to free consumer credit instead of sleeping long inside the listener.

### 8.2. Total Time Limit Is Mandatory

```text
business timeout per attempt = 300 ms
maxAttempts                  = 3
backoff 100 ms + 200 ms
worst-case total approx      = 3×300 + 100 + 200 = 1200 ms
maxElapsed policy            = 1500 ms
```

**`maxAttempts` alone is not enough:** a single attempt could hang indefinitely. Each DB/HTTP call must have an appropriate timeout, and the callback must have a **total elapsed/deadline guard**.

### 8.3. Exponential Backoff with Jitter

An illustrative formula:

\[
d_k=\min(d_{\max},d_0\cdot 2^{k-1}).
\]

Delay can be randomized within an interval, for example:

```text
initial base=100 ms, cap=400 ms

After attempt 1 failure: base 100ms, jitter 50..100ms
After attempt 2 failure: base 200ms, jitter 100..200ms
After attempt 3 failure: DO NOT sleep — attempts exhausted
```

Jitter prevents multiple consumers from retrying in lockstep at the exact same moment. However, **do not sleep too long inside the callback**; for larger delays, move to delayed retry.

## 9. Java Lab: Bounded Local Retry and Timely ACK/NACK

This lab connects to RabbitMQ at `localhost:5672` and **creates temporary queues**, leaving production topology untouched. To demonstrate both success and exhaustion paths, the main queue has a **dead-letter route** to a temporary error queue.

### 9.1. Goals and Conditions

Test flow:

- Event `OK-1`: succeeds on attempt #1 → ACK.
- Event `TRANSIENT-2`: fails on the first two attempts, succeeds on attempt #3 → **ACKed only once**.
- Event `INVALID-3`: permanent failure → **no retry**, NACK `requeue=false` → DLQ.
- Consumer prefetch is **1**, illustrating how callback retries hold credit.

Java 17+, Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

The version is an API-compatible example; real projects must choose an approved client version.

### 9.2. Complete Source Code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class LocalRetryConsumerLab {
    private static final int MAX_ATTEMPTS = 3;

    static class TransientFailure extends Exception {
        TransientFailure(String message) { super(message); }
    }

    static class PermanentFailure extends Exception {
        PermanentFailure(String message) { super(message); }
    }

    // Failure simulation ONLY, NO database.
    static void simulatedBusiness(String event, int attempt)
            throws TransientFailure, PermanentFailure {

        if (event.startsWith("INVALID")) {
            throw new PermanentFailure("Invalid schema");
        }

        if (event.startsWith("TRANSIENT") && attempt < 3) {
            throw new TransientFailure("Short database outage");
        }

        System.out.println(
                "Business OK event=" + event
                + " at local attempt=" + attempt);
    }

    static void processOneDelivery(
            Channel consumer, long deliveryTag,
            String event, CountDownLatch settled) throws Exception {

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                simulatedBusiness(event, attempt);

                // Exactly one ACK, after business succeeds.
                consumer.basicAck(deliveryTag, false);
                System.out.println("ACK " + event
                        + " after attempts=" + attempt);
                settled.countDown();
                return;

            } catch (PermanentFailure permanent) {
                System.err.println("PERMANENT " + event);

                // Reject without requeue: DLX is configured.
                consumer.basicNack(deliveryTag, false, false);
                settled.countDown();
                return;

            } catch (TransientFailure temporary) {
                if (attempt == MAX_ATTEMPTS) {
                    System.err.println("EXHAUSTED " + event);
                    consumer.basicNack(deliveryTag, false, false);
                    settled.countDown();
                    return;
                }

                // Bounded, short delay; just to show the callback
                // holds the delivery during retries.
                long backoffMs = attempt * 100L;
                System.out.println("RETRY_LOCAL " + event
                        + " nextAttempt=" + (attempt + 1)
                        + " backoffMs=" + backoffMs);

                try {
                    Thread.sleep(backoffMs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();

                    // In lab: request requeue so a new instance
                    // handles it after shutdown. Do not hot-retry infinitely.
                    consumer.basicNack(deliveryTag, false, true);
                    return;
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                     factory.newConnection("local-retry-lab");
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Create server-named DLQ exclusive to the lab connection.
            String deadQueue = publisher.queueDeclare(
                    "", false, true, false, null).getQueue();

            // Default exchange "" routes automatically by queue name.
            // On reject, messages route to deadQueue.
            Map<String, Object> mainArgs = Map.of(
                    "x-dead-letter-exchange", "",
                    "x-dead-letter-routing-key", deadQueue);

            String mainQueue = publisher.queueDeclare(
                    "", false, true, false, mainArgs).getQueue();

            publisher.confirmSelect();

            String[] events = {
                    "OK-1", "TRANSIENT-2", "INVALID-3"
            };
            for (String event : events) {
                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(event)
                                .contentType("text/plain")
                                .build();

                publisher.basicPublish(
                        "", mainQueue, true,
                        properties,
                        event.getBytes(StandardCharsets.UTF_8));
            }
            publisher.waitForConfirmsOrDie(10_000);

            consumer.basicQos(1);
            CountDownLatch settled =
                    new CountDownLatch(events.length);

            String tag = consumer.basicConsume(
                    mainQueue,
                    false, // manual ACK
                    (consumerTag, delivery) -> {
                        String event = new String(
                                delivery.getBody(),
                                StandardCharsets.UTF_8);

                        System.out.println(
                                "DELIVERY tag="
                                + delivery.getEnvelope().getDeliveryTag()
                                + " redelivered="
                                + delivery.getEnvelope().isRedeliver()
                                + " event=" + event);

                        // Callback does not return before local retries.
                        try {
                            processOneDelivery(
                                    consumer,
                                    delivery.getEnvelope().getDeliveryTag(),
                                    event,
                                    settled);
                        } catch (Exception unhandled) {
                            System.err.println(
                                    "Unexpected callback error: "
                                    + unhandled);
                            // In production, needs error policy and
                            // supervision; do not ACK when unprocessed.
                        }
                    },
                    cancelled -> System.out.println(
                            "Consumer cancelled: " + cancelled));

            if (!settled.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Not all deliveries settled within lab timeout");
            }

            consumer.basicCancel(tag);

            // DLX does not necessarily finish concurrently with the latch:
            // bounded poll to observe the dead-lettered message.
            GetResponse failed = null;
            for (int i = 0; i < 20; i++) {
                failed = publisher.basicGet(deadQueue, true);
                if (failed != null) break;
                Thread.sleep(100);
            }

            if (failed == null) {
                throw new IllegalStateException(
                        "Expected INVALID-3 in DLQ");
            }

            System.out.println(
                    "DLQ contains: "
                    + new String(failed.getBody(),
                            StandardCharsets.UTF_8));

            // Exclusive lab queues are deleted when connection closes.
        }
    }
}
```

### 9.3. Expected Output

```text
DELIVERY tag=1 redelivered=false event=OK-1
Business OK event=OK-1 at local attempt=1
ACK OK-1 after attempts=1

DELIVERY tag=2 redelivered=false event=TRANSIENT-2
RETRY_LOCAL TRANSIENT-2 nextAttempt=2 backoffMs=100
RETRY_LOCAL TRANSIENT-2 nextAttempt=3 backoffMs=200
Business OK event=TRANSIENT-2 at local attempt=3
ACK TRANSIENT-2 after attempts=3

DELIVERY tag=3 redelivered=false event=INVALID-3
PERMANENT INVALID-3
DLQ contains: INVALID-3
```

This is **expected output**, not live output captured from your environment. Log order depends on dispatch/scheduling, though with prefetch=1 and a single inline consumer this sequence is the expected behavior.

### 9.4. What the Lab Proves

- `TRANSIENT-2` is invoked three times yet has only **one delivery tag** and **one ACK**.
- There is no broker redelivery between attempts, so `redelivered` does not flip to true.
- During the 100/200 ms sleeps, the message stays **Unacked**, and the consumer lacks credit for the next event.
- `INVALID-3` follows the DLX route rather than hot-requeuing.
- Source queue and DLQ are **non-durable exclusive lab queues**; the program does not prove durability across broker crashes.
- The demo business logic only prints logs, not real transactions. Real data requires **committing before ACK and idempotency by eventId**.

### 9.5. Limitations to Fix Before Production

This is an **educational demo**, not a payment system:

1. Production broker topology/DLX must be provisioned via IaC with restricted permissions.
2. Unexpected callback errors need an error handler/monitoring; never leave deliveries Unacked forever.
3. Bounded per-call timeouts and a total retry deadline are required.
4. If an HTTP operation can have an unknown outcome, use an idempotency key/reconciliation.
5. During graceful shutdown, cancel consumers, drain tasks, close channels, and enforce requeue rules.
6. When dead-lettering critical business messages, use a durable DLQ, retention policy, and processing ownership.
7. For quorum queues, verify dead-lettering semantics/durability for your queue type and RabbitMQ version.
8. Producers must handle mandatory returns if a route has no destination; the demo routes to the queue just declared.

## 10. Three Terminal States of a Local Retry

Completing delivery processing is not just "success/fail":

| Business Outcome | Consumer Signal | Consequence and Conditions |
| --- | --- | --- |
| **Succeeded, committed** | `basicAck(tag,false)` | Broker removes delivery from queue; ACK only after commit |
| **Permanent failure** | `basicNack(tag,false,false)` or `basicReject(tag,false)` | Dead-letters if valid DLX route exists; otherwise may discard |
| **Exhausted local retries** | Depends on contract: NACK no-requeue, delayed retry, durable inbox | Do not hot-retry forever; must have a next processing path |
| **Client interrupted/shutdown** | Controlled draining/NACK or channel close | Unacked may redeliver; requires idempotency |
| **Unknown outcome** | Do not ACK before clarifying; can recover via state | Must reconcile, prevent duplicate side effects |
| **ACK I/O failure** | Cannot confirm broker received ACK | Delivery may be redelivered; handler must be idempotent |

### 10.1. Why Must ACK/NACK Happen on the Same Channel?

Delivery tags are scoped strictly to the **receiving channel**. Never call `basicAck` on a publisher channel or a new channel after reconnect; RabbitMQ can close the channel with `PRECONDITION_FAILED - unknown delivery tag`.

If local retries run on a different worker thread, ACK/NACK must still use the original consumer channel; when tasks complete out of order, use `multiple=false` to avoid ACKing uncommitted deliveries.

### 10.2. On Exhaustion, DLX Does Not Appear Automatically

```java
channel.basicNack(tag, false, false);
```

This only routes the message to a DLX if the queue has a dead-letter exchange configured. If the DLX does not exist, lacks a binding to the target queue, or the target queue rejects it, the message can be lost. Testing the actual DLQ path is mandatory.

### 10.3. Do Not Swallow Exceptions and ACK

```java
// ANTI-PATTERN: logs then always ACKs despite business failure.
try {
    processBusiness(event);
} catch (Exception e) {
    logger.warn("failed", e);
}
channel.basicAck(tag, false);
```

If `processBusiness` rolls back, the message is still confirmed as processed. Correctness matters more than keeping Unacked low on a dashboard.

## 11. Retry Loops: Typical Anti-Patterns

### 11.1. Infinite Retry Inside the Callback

```java
// WRONG: no attempt cap, deadline, or circuit breaker.
while (true) {
    try {
        callExternalApi(event);
        break;
    } catch (Exception e) {
        Thread.sleep(5_000);
    }
}
```

Consequences:

- One delivery can occupy the consumer forever.
- `Unacked` stays high while queue Ready grows.
- Quorum consumer acknowledgement timeout may trigger.
- No error budget/alert when a dependency goes down.
- During shutdown, sleeping threads hinder draining.

### 11.2. Retrying After ACKing on the First Attempt

```java
// WRONG: ACKing first ends the delivery.
try {
    channel.basicAck(tag, false);
    processBusiness(event);
} catch (Exception e) {
    processBusiness(event); // no longer protected by broker redelivery
}
```

Keep the delivery Unacked on the broker until business completes or another durable copy is saved per contract.

### 11.3. Opening a New Channel on Each Attempt

```java
// DESIGN ERROR: wastes resources and cannot
// replace retrying a business operation on the old delivery.
for (int attempt = 0; attempt < 5; attempt++) {
    Channel newChannel = connection.createChannel();
    // ACKing the old channel's deliveryTag on newChannel is invalid.
}
```

Application retries do not require new channels/connections. Constantly opening/closing channels causes protocol overhead, and old delivery tags are invalid on new channels.

### 11.4. Long Sleeps Waiting for Dependency Recovery

If `Retry-After=60 seconds`, sleeping 60 seconds inside the listener is very expensive. Use delayed retry or a circuit breaker that keeps inputs queued without tying up worker slots for long periods.

## 12. Spring AMQP: Local Retry in Listener Containers

In Spring Boot using `spring-boot-starter-amqp`, listeners typically run via `SimpleMessageListenerContainer` (SMLC) or `DirectMessageListenerContainer` (DMLC). Spring Retry can wrap each listener execution with a **retry advice interceptor**.

### 12.1. Spring AUTO ACK Is Not Broker autoAck

Before configuring retries, understand:

| Spring Container Acknowledge Mode | What Happens |
| --- | --- |
| `AUTO` | Container ACKs when listener/advice completes successfully, and decides reject/requeue on exception |
| `MANUAL` | Listener must manually ACK/NACK using the channel and delivery tag |
| `NONE` | Corresponds to broker auto acknowledgement; does not hold delivery until business commit |

**For local retries via an interceptor, Spring `AUTO` is usually the simplest choice:** the interceptor executes multiple attempts before the container decides whether to ACK or reject. Never use `NONE` for work that must survive application crashes.

### 12.2. A Explicitly Bounded Spring Retry Advice

Illustrative configuration for Spring AMQP with Spring Retry:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingLocalRetryConfig {

    @Bean("billingLocalRetryFactory")
    public SimpleRabbitListenerContainerFactory
            billingLocalRetryFactory(ConnectionFactory cf) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(cf);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(1);

        // Provision DLX/DLQ before enabling reject(false).
        factory.setDefaultRequeueRejected(false);

        factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                // maxAttempts includes the initial attempt.
                .maxAttempts(3)
                // Near-immediate local retry with small delay.
                .backOffOptions(100L, 2.0, 200L)
                // After exhausting retries, signal reject without requeue.
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build()
        );

        return factory;
    }
}
```

Practical meaning:

- `maxAttempts(3)` = first attempt + at most 2 retries.
- `backOffOptions(100,2.0,200)` introduces short waits per policy; this time **occupies the listener**.
- Retries occur **within the listener/advice execution**, without the broker redelivering the message.
- `RejectAndDontRequeueRecoverer` converts exhausted errors into a reject-no-requeue signal; the broker dead-letters **if the queue has a valid DLX route**.
- `setPrefetchCount(1)` bounds Unacked deliveries per consumer, not total retries.
- With 5 pods and 2 consumers per pod, ~10 subscriptions exist; total concurrent attempts must be capacity-planned.

**Important:** The builder above does not filter exceptions yet. Under the default retry policy, permanent errors like malformed JSON will also be retried three times. **Production must include exception classification**; the next section shows how to replace the policy.

### 12.3. Retry Only Transient Exceptions

A `RetryPolicy` can be supplied to the interceptor. This example uses `org.springframework.retry.policy.SimpleRetryPolicy`, which can inspect **nested causes** because Spring listeners can wrap business exceptions in framework exceptions.

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.retry.policy.SimpleRetryPolicy;

import java.util.HashMap;
import java.util.Map;

// TransientBillingException is an application-defined business exception.
Map<Class<? extends Throwable>, Boolean> retryables =
        new HashMap<>();
retryables.put(TransientBillingException.class, true);

SimpleRetryPolicy policy = new SimpleRetryPolicy(
        3,          // max attempts, including initial
        retryables, // only permitted exceptions
        true,       // traverseCauses when Spring wraps errors
        false);     // other exceptions DO NOT retry

var advice = RetryInterceptorBuilder.stateless()
        .retryPolicy(policy)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();

// Attach advice via factory.setAdviceChain(advice).
// This snippet omits backoff to illustrate immediate retry.
```

This is a **configuration fragment**: you must supply `TransientBillingException` and a real bean/container. Retry APIs can vary across Spring AMQP/Spring Retry versions; verify dependencies/compilation in your project before running.

With this policy set:

- `TransientBillingException` → retried locally up to three times.
- `ValidationException` or anything not in `retryables` → exits the retry path and goes to the recoverer.
- Avoid accidentally retrying `OutOfMemoryError`, schema errors, permission errors, or code bugs.
- For deeply wrapped exceptions, write targeted tests verifying classification; do not assume `traverseCauses=true` handles every application exception chain.

For **backoff combined with a custom policy**, build a suitable `RetryTemplate`/`BackOffPolicy` and configure the interceptor per your verified library version; do not blindly chain conflicting builder options.

### 12.4. Real Listeners Must Throw When Uncommitted

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingLocalRetryListener {

    private final BillingService billingService;

    public BillingLocalRetryListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(
        queues = "billing.orders.q",
        containerFactory = "billingLocalRetryFactory")
    public void onOrderCreated(String json) {

        // Service must:
        // - validate and parse eventId
        // - run an independent transaction per attempt
        // - enforce unique eventId/idempotency
        // - return only after DB commit succeeds
        billingService.processAndCommitIdempotently(json);

        // Do not write a while/retry loop here if the interceptor
        // already performs local retries.
    }
}
```

`BillingService` is an application interface/service backed by a real database; examples must not fake commits with `System.out.println`.

**Common pitfall:** If the service catches the exception, merely logs it, and returns, Spring Retry considers the attempt successful and the container will ACK despite an uncommitted transaction. If the service uses `@Transactional`, place the transaction boundary properly so **each attempt gets a fresh transaction**, avoiding reusing a transaction already marked rollback-only across retries.

### 12.5. Why Avoid Using Both `@Retryable` and Container Advice Together Arbitrarily?

If both a service method's `@Retryable` and listener container retry advice are enabled:

```text
Container retry maxAttempts = 3
Service @Retryable maxAttempts = 3

Worst case:
    3 × 3 = 9 business attempts for one delivery
```

Adding an HTTP client with 3 auto-retries turns one message into **27 HTTP calls**.

Designate **one owner for the retry policy** or allocate clear per-layer budgets and instrument total calls.

## 13. Spring Stateless vs. Stateful Retry: Different Impact on Consumers

### 13.1. Stateless Retry

**Stateless retry** normally retries the operation within the same listener execution. It fits when:

- There is no outer transaction requiring full rollback.
- Each attempt can start a new transaction.
- Retries are short and bounded.
- You want to hold one delivery and ACK upon a successful attempt.

Pros: easy to understand, no need to map retry state across broker redeliveries.

Cons: ties up the listener thread and prefetch credit; unsuitable for long backoff.

### 13.2. Stateful Retry

Spring AMQP also supports **stateful retry**. This fits when transactions/rollbacks must propagate back to the container so the broker can redeliver, or when retry state must be keyed to message identity across deliveries.

Key points to know:

- Typically requires a **stable `messageId`** or a `MessageKeyGenerator` so the framework recognizes the same message.
- Can trigger **broker redeliveries** between attempts due to transaction rollback/exceptions, meaning delivery tags and `redelivered` can change.
- Retry state/counters and interactions with quorum delivery limits/requeues must be tested per version.
- It is not a magical way to "make local retries non-blocking for consumers" without affecting throughput and error handling.

### 13.3. Do Not Confuse Types of "Attempt Count"

| Field | Who Manages It? | What Does It Count? |
| --- | --- | --- |
| `localAttempt` | Java/Spring Retry | Logic invocations inside the process |
| `deliveryTag` | RabbitMQ channel | Delivery ID on the channel, **not retry count** |
| `redelivered` | Broker | Boolean indicating this delivery may have been sent before |
| `x-death` | RabbitMQ dead-lettering | Metadata about dead-letter events by reason/queue |
| `x-delivery-count` / `x-acquired-count` | Quorum queue per version | Failure/acquisition info per queue rules |
| `businessAttemptId` | Application | ID for each external side-effect attempt |
| `eventId` | Business source | Stable ID of an event across retries |

**Do not use `x-death` to count local attempts:** local retries do not pass through a dead-letter exchange between attempts. Likewise, `redelivered=false` **does not prove this invocation is application attempt #1**.

## 14. Quorum Queues, Acknowledgement Timeout, and Delivery Limit

### 14.1. Delivery Timeout Spans Across Local Attempts

During consumer local retries, the message is neither ACKed nor NACKed between attempts. Thus the broker sees a single delivery remaining Unacked for a long time.

**As of RabbitMQ 4.3+**, the **consumer delivery acknowledgement timeout** applies to **quorum queues**. When exceeded:

- For AMQP 0-9-1 clients supporting consumer cancel notifications, the broker can **cancel the consumer** that timed out.
- If the client does not support that notification mechanism, the broker can **close the channel with `PRECONDITION_FAILED`**.
- Unacked messages are returned for redelivery per queue semantics.
- The default timeout is around **30 minutes**, configurable per node, queue, or consumer per documentation and version.

**RabbitMQ 4.2 and earlier** had different ack timeout behavior (some releases applied it broadly at the channel level). Do not assume "quorum-only and single-consumer cancellation" applies to every deployed broker.

### 14.2. Example of Local Retry Exceeding Timeout

```mermaid
sequenceDiagram
    participant Q as Quorum queue 4.3+
    participant C as Consumer A
    participant D as Slow API
    participant B as Consumer B
    Q-->>C: Deliver eventId=E1
    C->>D: Attempt #1 (long wait)
    C->>D: Attempt #2 (long wait)
    Note over Q,C: ACK timeout expires
    Q-->>C: Cancel consumer / close channel
    Q-->>B: Redeliver E1
    B->>D: Process E1
    Note over C,D: C might still be processing<br/>if cancellation isn't checked
```

When two processes handle the same event concurrently, **business idempotency, cancellation, and fencing** are vital. Raising timeouts indefinitely does not fix an API outage.

### 14.3. Quorum Delivery Limit Does Not Bound Local Retries

A message retried five times by Java code inside **one delivery** is still a single delivery to the broker. Hence quorum `delivery-limit` will not break a local retry loop.

Additionally, starting in **RabbitMQ 4.3**, quorum queues changed how failures are counted:

- `x-delivery-count` reflects **failed deliveries** under the updated definition.
- `x-acquired-count` reflects how many times a consumer acquired the message, distinct from real failures.
- Explicit AMQP 0-9-1 `basic.nack`/requeue does not necessarily increment `delivery-count` as in earlier versions.
- `basic.reject`, client crashes, and other errors follow distinct rules.

**Conclusion:** Never rely solely on broker delivery-limit to enforce business operation attempts. The application must enforce its own **maxAttempts, total deadline, retry budget, and idempotency**, while checking the exact rules of the running RabbitMQ version.

### 14.4. When Local Retries Are Long, Choose Another Architecture

If a job takes 45 minutes or must wait 10 minutes for a dependency, consider:

1. Writing a **durable inbox/job state** in the database keyed by `eventId`.
2. ACKing from the consumer once the inbox/job state commits safely.
3. Having a separate worker execute long jobs with leases, heartbeats, checkpoints, and idempotency.
4. Handling retry/backoff in the job scheduler rather than holding AMQP deliveries Unacked for tens of minutes.
5. Updating business state upon completion and emitting result events via an outbox if needed.

This is far more reliable than keeping a callback sleeping for hours.

## 15. When to Move from Local Retry to Broker-Level Delayed Retry

### 15.1. Decision Rules by Duration and Error Type

| Question | If "Yes" | Preferred Direction |
| --- | --- | --- |
| Does the error usually clear in milliseconds? | Yes | 1–2 immediate local retries, tiny budget |
| Does HTTP/API ask to wait 30–60 seconds? | Yes | Delayed retry, do not sleep in callback |
| Does the error hit all consumers simultaneously? | Yes | Circuit breaker, reduce/cancel intake, delayed retry |
| Must messages be ordered per key? | Yes | Durable inbox/ordered lane, avoid order-breaking requeue |
| Can retry duplicate a side effect? | Yes | Idempotency key and reconciliation before retry |
| Does the business operation have a hard deadline? | Yes | Deadline-aware scheduling, DLQ/compensation |
| Is quorum consumer timeout at risk? | Yes | Cap local elapsed time, offload to scheduler |
| Are payloads huge and prefetch high? | Yes | Limit in-flight count, avoid holding long in client |

### 15.2. A Practical Hybrid Model

```mermaid
flowchart TD
    Q["billing.orders.q"] --> C["Billing Consumer"]
    C --> A{"First attempt succeeded?"}
    A -->|"Yes"| ACK["COMMIT + ACK"]
    A -->|"Brief transient"| LOCAL["Local retry max 2 times<br/>within 1s"]
    LOCAL --> B{"Succeeded?"}
    B -->|"Yes"| ACK
    B -->|"Still failing"| DELAY["Send to delayed retry<br/>safely, bounded"]
    A -->|"Permanent"| DLQ["Reject → DLX/DLQ"]
    DELAY --> R["Retry queue / scheduler"]
    R --> Q
```

**Note:** How messages enter delayed retry requires safe design. If the app republishes a copy and ACKs the original:

1. Attach a stable `eventId` and `attempt metadata`.
2. Publish to the retry exchange with publisher confirms and handle mandatory returns when needed.
3. ACK the original only after confirming the copy was accepted per contract.
4. Accept **duplicates** if the broker received the copy but the confirm was lost.
5. Ensure idempotent consumer processing; keep retry count/TTL accurate.

If using `basicNack(requeue=false)` to dead-letter into a delay queue by policy, there is no "delay" unless topology and TTL are configured. Quorum **at-least-once dead-lettering** has specific configuration prerequisites if strong protection during broker transfer is required.

### 15.3. Do Not Retry All Messages into the Same Hot Queue

A retry queue with proper delay, attempt limits, and a DLQ reduces load compared to hot requeueing. Still, avoid:

- Applying TTL to a single queue where varying delays suffer **head-of-line blocking**.
- Missing bindings from the retry queue back to the main exchange/queue.
- Wrong routing keys causing events to vanish.
- Infinite retry counts or resetting counts upon republish.
- Missing alerts on DLQ depth and oldest age.

For strict SLAs, use multiple delay tiers, a durable scheduler, or a delay plugin/feature **verified for availability and operations**, rather than assuming every RabbitMQ deployment has arbitrary scheduling built in.

## 16. Idempotency and Transaction Boundaries: Retries Must Not Duplicate Side Effects

### 16.1. Idempotency Is Mandatory When Outcomes Are Uncertain

A consumer can:

1. Successfully create an invoice in the DB.
2. Lose connection before the consumer ACK.
3. Have RabbitMQ redeliver the event.
4. Locally retry due to an API timeout.
5. Without deduplication, create a second invoice.

You need a stable `eventId` or `businessOperationId`. For Billing, the DB can contain:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      VARCHAR(120) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside the **same transaction** as writing the invoice:

```text
BEGIN

If processed_events already has (Billing, eventId):
    COMMIT no-op
    consumer ACK

If not:
    Validate event
    Create invoice with unique orderId/business key
    Insert processed_events(Billing, eventId)
    COMMIT

After COMMIT:
    consumer ACK
```

If inserting into `processed_events` fails due to a concurrent duplicate, classify the duplicate accurately and inspect existing results; do not blindly ACK when business state is unclear.

### 16.2. Do Not Retry a Transaction Marked Rollback-Only

Spring example:

```text
Listener (retry advice)
  → BillingService.processAndCommit(...)
      → @Transactional method starts a DB transaction
      → transient failure → rollback
  → retry advice calls method again
      → NEW transaction
```

This pattern usually fits **stateless retry**. If a transaction is opened **outside** the interceptor and marked rollback-only, subsequent attempts may fail even after the original error clears; in that case, reconsider transaction boundaries or use stateful retry.

### 16.3. When Retrying External APIs

For payments/subscriptions/emails:

- Reuse the idempotency key for the **same business operation**.
- Never change `eventId` just to "make the request look fresh".
- On response timeout, query the API for status if it supports reconciliation.
- Never dispatch concurrent retries of the same operation without fencing/unique constraints.
- Track business attempt count separately from broker redelivery count.

## 17. Subtle Impacts on the Consumer Pool and System

### 17.1. Head-of-Line Blocking and Fairness

A callback holding m1 in retry for 20 seconds blocks m2..mN on that consumer. If messages vary greatly in duration (some 10 ms, others 5 seconds), lowering prefetch or splitting queues by workload limits how many deliveries stall behind one slow task.

If ordering per `orderId` is required, "adding 20 competing consumers" can allow version 2 to commit before version 1. In that case, partition by business key and/or enforce `aggregateVersion` checks in the DB.

### 17.2. Blocked Listener Callbacks and Asynchronous Executors

An anti-pattern:

```java
// Does NOT automatically provide backpressure:
ExecutorService pool = Executors.newFixedThreadPool(8);

channel.basicConsume(
    "billing.orders.q",
    false,
    (tag, delivery) ->
        pool.submit(() -> retryBusinessForever(delivery.getBody())),
    tag -> {});
```

Aside from lacking ACK/NACK, `newFixedThreadPool` has an **unbounded pending queue**. With high prefetch or consumer counts, many messages accumulate inside the JVM during slow retries. Use a bounded executor/semaphore and consumer channel coordination, ACKing each tag with `multiple=false` when workers finish out of order.

### 17.3. Backpressure from RabbitMQ Does Not Fix Downstream Outages

Broker disk/memory alarms can block publishers. However, local retries consume resources on the **consumer** and external APIs:

- Producers should use an outbox, publisher confirms, and bounded in-flight limits.
- Consumers should have retry concurrency quotas and circuit breakers.
- Monitoring must track Ready/Unacked and business completion lag.
- During prolonged external API outages, **throttle intake** or defer work to delayed retry to avoid connection exhaustion.

### 17.4. Channel Recovery Does Not Replay Local Functions

When a connection/channel drops mid-way through local attempts:

- Deliveries may be returned to the queue by RabbitMQ for redelivery.
- The old callback may abort or stay waiting on an async operation, depending on app lifecycle.
- Java client automatic recovery **does not re-run business logic that was mid-callback** as a transaction.
- Incoming deliveries on a recovered consumer/subscription must be handled by an idempotent business handler.
- Never ACK an old channel's delivery tag on a recovered channel.

### 17.5. Graceful Shutdown Matters More Than "Fast Drain"

Preferred order:

1. Stop accepting new deliveries: cancel subscriptions/stop listener containers.
2. Stop scheduling new retries.
3. Let in-flight business attempts finish within a **bounded deadline**.
4. ACK messages that committed; do not ACK indeterminate ones.
5. Handle NACK/requeue per policy for unstarted/interrupted work.
6. Close channels/connections and emit metrics for remaining in-flight items.
7. Expect redeliveries due to shutdown races; idempotency protects side effects.

`basicCancel` does not automatically ACK or immediately requeue already-delivered messages; the shutdown manager must handle lifecycle and timeouts.

## 18. Monitoring: Measuring Local Retries Correctly

### 18.1. Essential Metrics

| Metric | Meaning | Alerts to Watch |
| --- | --- | --- |
| `consumer_local_attempts_total` | Total business attempts | Spikes during downstream errors |
| `consumer_local_retries_total` | Extra invocations after first attempt | Retry amplification |
| `consumer_local_retry_exhausted_total` | Messages exhausting local retry budget | Need delayed retry/DLQ |
| `consumer_local_salvaged_total` | Messages succeeding thanks to local retry | Actual salvage effectiveness |
| `consumer_processing_p95_p99` | Time holding delivery until commit/reject | Retries degrading tail latency |
| `consumer_local_backoff_seconds` | Sleep/backoff time inside listener | Wasted thread occupancy |
| `consumer_processing_deadline_exceeded` | Total local elapsed budget exceeded | Ineffective timeout policies |
| `messages_ready` | Undelivered backlog on broker | Can rise when consumers block |
| `messages_unacknowledged` | Delivered but unacked deliveries | Sustained high indicates retry/slow handler |
| `consumer_capacity` | Whether queue can immediately deliver | Drops from credit/worker saturation |
| `consumer_active_slots` | Running business workers | Is concurrency actually lacking? |
| `client_executor_pending` | Work queued inside JVM | Lack of boundedness |
| `db_pool_wait_p99`, `http_5xx_rate` | Downstream health | Retry storm |
| `redelivery_rate` | Broker redeliveries | Does **not** include local attempts |
| `dlq_depth`, `oldest_dlq_age` | Uncompletable work | Risk of SLA breach |
| `publisher_confirm_unknown` | Producer unsure of publish outcome | Outbox/retry needs handling |

These metric names are **application naming suggestions**, not guaranteed out-of-the-box in every RabbitMQ exporter.

### 18.2. Distinguish "Retry Saved a Message" from "Retry Helped the System"

You can measure:

\[
\text{Local salvage rate}
=\frac{\text{Messages succeed after >=2 attempts}}
{\text{Messages that had a local retry}}.
\]

Yet a 99% local salvage rate can still be **unacceptable** if worker occupancy severely degrades end-to-end p99. Set SLOs covering:

- Business completion rate and error rate.
- Consumer latency and queue wait p95/p99.
- Total attempts per event and system-wide.
- Downstream 429/503 and timeout rates.
- DLQ count, duplicates, and deadline misses.

### 18.3. Log by Event ID, Not Full Payloads

```text
eventId=evt-order-1001
consumerTag=billing-2
deliveryTag=42
redelivered=false
localAttempt=2
maxAttempts=3
errorClass=TRANSIENT_DB
nextBackoffMs=100
elapsedMs=420
queue=billing.orders.q
outcome=RETRY_LOCAL
```

Event ID correlates all attempts. `deliveryTag` is channel-scoped and changes across redeliveries/reconnects; never use it as a stable business identifier.

## 19. Failure Matrix and Correct Consumer Responses

| Incident | What Happens with Local Retry | Impact | Recommended Response |
| --- | --- | --- | --- |
| Fleeting HTTP 503, attempt #2 succeeds | Same delivery processed twice | Unacked held ~80 ms longer | ACK after commit; measure retry salvage |
| 30s DB timeout per attempt, max 5 attempts | Holds callback long | Backlog grows; consumer credit stuck | Cap per-call and total deadline |
| 5-minute API outage | All consumers may retry together | Retry amplification, downstream overload | Circuit breaker, shed intake, delayed retry |
| Invalid JSON schema | Retrying cannot fix payload | Wastes worker slot | Permanent reject, DLQ |
| HTTP timeout after payment commit | Business outcome unknown | Risk of double charge | Same idempotency key, reconcile |
| Spring listener swallows exception and returns | Advice thinks it succeeded | Container may ACK | Throw when uncommitted |
| Default Spring recoverer only logs | Retries exhausted but error consumed | May ACK, no DLX | `RejectAndDontRequeueRecoverer` |
| Local retry exceeds consumer timeout | Broker cancels consumer or closes channel | Redelivery, possible concurrent overlap | Bounded elapsed time, idempotency |
| Connection lost mid-attempt | Unacked may requeue | Extra duplicate/recovery | Idempotent handler, reconnect |
| ACK lost after DB commit | Broker unaware of commit | Duplicate redelivery | Unique eventId |
| `nack(requeue=true)` for all errors | Broker redelivers rapidly | Requeue loop, loss of fairness | Delay, backoff, breaker |
| `nack(requeue=false)` with no DLX | Delivery rejected | May be discarded | Provision/test DLX/DLQ |
| Poison event with prefetch 1 | Holds consumer on one delivery | Head-of-line blocking | Local attempt cap |
| Unbounded pending executor | Jobs pile up in JVM | Heap/GC, high Unacked | Semaphore/bounded queue |
| Quorum queue loses majority | Business retry won't fix broker | Channel/broker ops fail | Recover cluster, backpressure |
| DLQ holds failed/expired events | Messages left main queue | Ready drops but business incomplete | DLQ alerts, replay runbook |
| v3 commits before v2 | Completion order flips during retry | Corrupted state | Aggregate version guard |
| Both Spring + HTTP client retry 3 times | Multiplicative attempts | API load surges | Cross-layer total retry budget |

## 20. Benchmarking Local Retries: Cost and Benefit

### 20.1. Test Variables

| Test | Consumer Setup | Simulated Fault | Metrics to Capture |
| --- | --- | --- | --- |
| A — No retry | 2 consumers, prefetch 1 | 10% transient | Throughput baseline, DLQ |
| B — 2 attempts | Same as A | Same fault | Salvage, Unacked age |
| C — 3 attempts | Same as A | Same fault | P99, attempts, extra load |
| D — Short backoff 100/200 ms | Same as A | Brief HTTP 503 | Occupancy and success rate |
| E — 60s API outage | 2 consumers | 100% HTTP 503 | Amplification, backlog growth |
| F — Prefetch 20 | Same consumer count | Slow retry tasks | Hoarding, Ready/Unacked |
| G — Delayed retry | 2 consumers | Outage >10s | Worker availability |
| H — Kill consumer before ACK | With business commit | Connection loss | Redelivery, dedupe |
| I — Quorum consumer timeout | Quorum lab | Long-running handler | Consumer cancel, replay |
| J — Poison message | Permanent validation | Cannot succeed | No hot retry, DLQ |

**Do not inject faults or tweak timeouts on a production cluster.** Run in a test environment with bounded duration, message count, and volume.

### 20.2. Measurement Table Template

| Configuration | Attempts/msg | ACK/s | Business p99 (ms) | Max Ready | Max Unacked | DLQ | HTTP calls/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No local retry | Measure | Measure | Measure | Measure | Measure | Measure | Measure |
| 2 attempts immediate | Measure | Measure | Measure | Measure | Measure | Measure | Measure |
| 3 attempts + backoff | Measure | Measure | Measure | Measure | Measure | Measure | Measure |
| Delayed retry | Measure | Measure | Measure | Measure | Measure | Measure | Measure |

Populate with **real measured numbers**, recording broker/client versions, queue type, concurrency, message size, and sample count. Never treat illustrative documentation figures as benchmarks.

### 20.3. Measurement Procedure

1. Provision lab topology and valid DLX/DLQ; verify permissions and routing.
2. Hold producer rate, payload, and business constraints constant.
3. Run the no-retry baseline; measure business completion p95/p99.
4. Enable 2 local attempts, then 3; keep other variables constant.
5. Compare 0 backoff vs. short backoff; check total elapsed time.
6. Measure **ACK after business commit**, not just message delivery.
7. Simulate outages/circuit breakers; measure downstream amplification.
8. Crash a consumer between commit and ACK; verify idempotency.
9. Evaluate exhausted routing to the DLQ and retry delays.
10. Pick the simplest configuration meeting SLOs with resource bounds and rollback.

### 20.4. Misleading Metrics

- **Higher ACK/s** can result from ACKing prematurely rather than better business throughput.
- **Lower DLQ** can reflect successful retries or swallowed exceptions.
- **Lower Ready** can mean higher Unacked, expired messages, or dead-lettering.
- **Low broker redeliveries** hide local retries.
- **Good P95** can mask terrible P99/max tails caused by a few long-retrying messages.
- **Adding consumers** may just amplify HTTP 503/429s without improving business throughput.

## 21. Diagnostic Runbook When Local Retries Cause Bottlenecks

### 21.1. High Unacked, Low ACK Rate

First distinguish:

- Long retries: `consumer_local_retries_total` and processing time rise together.
- Database deadlocks: threads hold transactions long without necessarily logging retries.
- HTTP timeouts: callbacks waiting on network.
- Executor queue congestion: deliveries arrived, but business work has not started.
- Channel/consumer timeouts: broker reports cancellations or protocol errors.
- Broker/network failures: consumer recovery and redeliveries.

Read-only commands:

```bash
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl list_consumers -p /

rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

rabbitmqctl list_connections name user vhost state channels
```

Depending on RabbitMQ version, CLI columns may differ; check `help` in your environment. Do not repeatedly use "Get messages" in the Management UI just to gauge queue depth because fetching messages can interfere with deliveries.

### 21.2. During a Full Downstream Outage

1. Check DB/API health, error budgets, and recent changes.
2. Stop retry amplification: circuit breaker, rate limiter, reduce consumer concurrency.
3. Do not ACK uncommitted events.
4. Move events exhausting local budget to delayed retry/durable inbox or hold safely at the source per policy.
5. Watch oldest Ready/Unacked, retries, DLQ, and deadlines.
6. Once the dependency recovers, ramp load gradually; avoid dumping the backlog at once.
7. Reconcile eventId, idempotency keys, and business commits.

### 21.3. Why Do Duplicates Still Happen When `redelivered=false`?

Possible causes:

- Multiple local retries within the same delivery.
- Producer published duplicate copies; both deliveries look like the "first".
- HTTP client auto-retried.
- A retry queue republished a new copy.
- The application changed `eventId` on retry, breaking idempotency.

Therefore logs must include `eventId`, `localAttempt`, `brokerRedelivered`, `businessOperationId`, `publishAttemptId`, and the transaction outcome.

## 22. Scenario Exercises and Answers

**Q1.** A consumer receives delivery tag 15. Logic fails on attempts 1 and 2 and succeeds on attempt 3, with no ACK/NACK in between. How many deliveries did the broker send?

**Answer:** **One delivery**. All three calls occurred inside one callback; only one consumer ACK followed successful processing.

**Q2.** A consumer with `prefetch=1` sleeps 300 ms before its second retry. Can RabbitMQ deliver a new message to that same consumer?

**Answer:** No while the first delivery remains Unacked, because its prefetch credit is exhausted.

**Q3.** With `prefetch=20`, the callback runs inline and retries m1 for 5 seconds. Where might messages m2..m20 be?

**Answer:** The broker may already have delivered them into the client buffer in the Unacked state. Ready is low, yet business work is incomplete.

**Q4.** What is the difference between calling `processBusiness` again and `basicNack(tag,false,true)`?

**Answer:** Re-invoking the function is **local retry**, keeping the current delivery. NACK with requeue tells the broker to take back the message and potentially send it as a new delivery.

**Q5.** A worker calls an HTTP 503 endpoint infinitely for the same event, without timeouts or a breaker. What are the consequences?

**Answer:** The worker holds the delivery Unacked indefinitely; backlog grows, throughput drops, retry amplification occurs, and acknowledgement timeouts may trigger.

**Q6.** Is invalid JSON schema worth retrying locally three times?

**Answer:** No; it is a permanent error. Reject/dead-letter with full diagnostics and ownership.

**Q7.** Does `maxAttempts=3` in Spring Retry mean initial attempt + three retries?

**Answer:** No. It means **three attempts in total**, i.e., initial attempt + at most two retries.

**Q8.** True or false: Spring `RetryInterceptorBuilder.stateless()` executes multiple attempts without broker redelivery in between?

**Answer:** True for standard stateless retry advice: retries happen within one listener execution/delivery.

**Q9.** A Spring listener catches a DB exception and returns normally. What is the risk?

**Answer:** The advice and container treat it as success and may ACK when the DB has not committed. Throw the error so the retry/recovery path handles it.

**Q10.** Does `RejectAndDontRequeueRecoverer` create a DLQ automatically upon exhaustion?

**Answer:** No. It signals reject without requeue; the broker only dead-letters if the queue has a valid DLX/binding/target queue.

**Q11.** Can a default Spring recoverer that logs and consumes errors prevent messages from reaching the DLX?

**Answer:** Yes. When a recoverer handles the exception and returns normally, the container may ACK the delivery. Choose a recoverer matching your contract.

**Q12.** Do five local retries increment quorum `x-delivery-count` by four?

**Answer:** No. The broker only sees one delivery; local function invocations are not broker redeliveries.

**Q13.** In RabbitMQ 4.3+, which queue type does acknowledgement timeout apply to per current documentation?

**Answer:** **Quorum queues**; older versions had different behavior/scope. Verify against the actual broker.

**Q14.** A quorum queue handler holds Unacked for 40 minutes when the default timeout is ~30 minutes. What can happen?

**Answer:** The consumer is cancelled or the channel is closed depending on client capability, and the Unacked message can be redelivered. Handlers must be idempotent and enforce total time limits.

**Q15.** The Payment API committed, then the response was lost; the consumer sees a timeout. Should a new idempotency key be generated on retry?

**Answer:** No. Reuse the same key or reconcile state to prevent duplicate payment.

**Q16.** Input is 50 messages/s, 100% failing, and each message tries HTTP up to three times. How high can the HTTP call rate go?

**Answer:** Roughly **150 calls/s** if the pipeline has capacity and every message runs all three attempts—retry amplification.

**Q17.** Does `basicNack(tag,false,false)` always put the message into a DLQ?

**Answer:** No. If no DLX exists or routing fails, the message may be discarded.

**Q18.** An API returns `Retry-After=60s`. Why is `Thread.sleep(60000)` in the consumer usually bad?

**Answer:** It ties up the listener and holds Unacked for 60 seconds, reducing capacity for other events. Use delayed retry or a scheduler.

**Q19.** The consumer commits to the database, but the ACK never reaches the broker. Can the event be received again?

**Answer:** Yes. The broker can redeliver; use a unique `eventId`/idempotent business transaction.

**Q20.** Spring service retries 3 attempts, container retries 3 attempts, HTTP client retries 3 attempts. Worst-case HTTP calls?

**Answer:** Up to **27 calls** for one delivery if all nested layers exhaust their retries.

**Q21.** Broker redelivery rate is low, yet DB logs show many failed calls followed by retries. Are the metrics broken?

**Answer:** Not necessarily. Local retries do not appear as broker redeliveries; add dedicated application-level counters.

**Q22.** Suppose each attempt fails independently with `p=0.25` and max 3 attempts. What is the average number of attempts?

**Answer:** `1+0.25+0.25²=1.3125`. Real outages are usually correlated, so do not use this formula to promise SLAs.

**Q23.** Can you rely on quorum delivery-limit to break an infinite `while(true)` loop in a Java callback?

**Answer:** No. It does not count local function invocations. You need `maxAttempts` and total elapsed/deadline bounds.

**Q24.** Lowering prefetch from 20 to 1 reduces throughput slightly but improves business p99. Must you always roll back?

**Answer:** No. Weigh SLOs, fairness, Ready/Unacked, worker utilization, and downstream saturation.

**Q25.** How do you choose between local stateless retry, stateful retry, and delayed retry?

**Answer:** **Stateless** for brief transients with an independent transaction per attempt; **stateful** when transaction/rollback and retry state must attach to the message across broker redeliveries; **delayed retry** for long waits, broad outages, or to avoid holding consumer slots.

## 23. Pre-Production Checklist

- **Classified transient/permanent/unknown outcomes**, not retrying all errors?
- **Configured `maxAttempts`, per-call timeout, and total elapsed budget**, and tested those bounds?
- **Used short backoff/jitter where suitable**, without sleeping long inside listeners?
- **Single owner for the retry policy**, avoiding multiplication across Spring, services, and HTTP clients?
- **Have retry budget/circuit breaker/concurrency cap** during dependency outages?
- **Consumer uses manual ACK or Spring AUTO properly**, not broker autoAck for critical business work?
- **ACK after commit**, never when the outcome is unknown?
- **Have durable `eventId` and idempotency keys**, with transaction/business guards against duplicates?
- **Understood that local attempts do not trigger broker redeliveries or increment delivery-count**?
- **Prefetch and concurrency are bounded**, avoiding hoarding excessive Unacked on clients?
- **Using a bounded executor/semaphore** if processing asynchronously, avoiding unbounded queues?
- **Checked ack timeout per queue type and RabbitMQ version**, especially quorum 4.3+?
- **Safe recovery path upon exhaustion:** DLX/DLQ, delayed retry, durable inbox, or manual intervention?
- **DLX and DLQ provisioned and genuinely tested**, never assuming NACK creates a DLQ?
- **Retry count/TTL/delivery-limit designed**, avoiding hot requeues?
- **Spring retry policy classifies nested exceptions properly**, avoiding retrying permanent errors?
- **Recoverer does not swallow errors and ACK**, using `RejectAndDontRequeueRecoverer` or an equally safe alternative?
- **Have graceful shutdown/drain/reconnect policies**, never ACKing tags on another channel?
- **Tested crash after DB commit before ACK**, proving idempotency?
- **Dashboards track attempts, salvaged, exhausted, ACK rate, Unacked age, p99, DLQ, and downstream saturation**?
- **Considered per-business-key ordering**, ensuring retries do not invert state versions?
- **Producer uses publisher confirms/mandatory returns/outbox** for critical events?
- **Have a runbook for tuning retries during outages**, including rollback triggers?
- **TLS, least-privilege permissions, secrets management, and scrubbed logs excluding sensitive payloads**?

## 24. Summary

**In-process retry helps with brief transient failures, yet it consumes the resources of the very consumer holding the delivery.**

1. **One delivery, multiple attempts:** RabbitMQ only sees one Unacked message. Local retries do not generate new `basic.deliver` frames, change delivery tags, or increment broker delivery counts.
2. **Prefetch credit stays held:** Long retries starve the listener of new work, increase Unacked age, lower consumer capacity, and can spike p99.
3. **Never retry infinitely:** Retry only recoverable errors, bounding attempts, duration, per-call timeouts, concurrency, and overall retry budget.
4. **ACK after business commit:** Timeouts can occur after side effects; stable `eventId`/idempotency keys and reconciliation are essential.
5. **Distinguish requeue from delayed retry:** `basicNack(requeue=true)` returns the message to the broker and can redeliver immediately; delayed retry frees the consumer but requires explicit routing, durability, and retry counting.
6. **Spring Retry needs a recovery policy:** `stateless` suits short retries; exception classification and the recoverer decide whether a message is ACKed, rejected, or dead-lettered.
7. **RabbitMQ version matters:** Quorum acknowledgement timeouts and delivery counting in 4.3 have specific semantics; broker delivery-limit does not replace application retry policies.
8. **Measure business outcomes:** Business commit p95/p99, local attempts/salvage/exhausted, Ready/Unacked, DLQ, and downstream load matter more than raw delivered message counts.

**Practical rule:** *Retry in-process only when briefly holding a consumer is likely to let the glitch pass. If a long wait is required, switch to delayed retry/durable workflows. If you do not know whether the side effect occurred, reconcile and use idempotency instead of blind retries.*

### Official References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumers, Delivery Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Quorum Queues, Timeouts and Poison Messages](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers, Routing and Returns](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — RabbitMQ 4.3 Release: Consumer Timeouts and Delivery Counting](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [Spring AMQP — Resilience and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring Retry — SimpleRetryPolicy API](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/policy/SimpleRetryPolicy.html)
