# Time-to-Live, Expiration, and Handling Messages Past Their Useful Time

> **Chapter:** Ordering and Timing  
> **Scope:** Apache ActiveMQ Classic and Apache Artemis in asynchronous queue/topic flows using Java/JMS. This lesson distinguishes **broker-handled message expiration** from **actual business validity deadlines**, designs TTL so retries/forwards do not unintentionally extend lifetimes, and verifies behavior on the broker. Examples use JDK 17, `jakarta.jms`, and Artemis 2.57.x/ActiveMQ Classic 6.x; when using Classic 5.x, select the corresponding JMS namespace/provider.

## 1. Two Clocks: Broker TTL and Business Deadline

A fare-pricing application publishes a `FareQuoteReady` event at 10:00 with a quote valid only until 10:00:05. The message sits in the queue because consumers are paused; at 10:00:08 a consumer finally receives it. Processing the stale quote then can produce a wrong decision even though the payload is completely valid.

The system must evaluate **two independent conditions**:

1. **Broker expiration:** the producer sends the message with a time-to-live (`TTL`). The provider sets the absolute expiration time in the `JMSExpiration` header. The broker restricts dispatching expired messages and handles them under its expiry policy.
2. **Business staleness:** an attribute of the event itself—such as `businessDeadlineEpochMs`—marking when the data is no longer allowed to affect business state. The consumer **must verify the deadline itself**, even if the message has not passed `JMSExpiration` or was received before TTL elapsed.

```text
10:00:00          10:00:03            10:00:05              10:00:08
   │                 │                    │                     │
   ├── publish ──────┼── backlog ─────────┼── deadline ─────────┤
   │                                      │                     └── consumer online
   └───────────── TTL = 5 seconds ───────┘
                                          │
                             Broker should not dispatch new
                             Consumer must still check deadline
```

**Do not equate three states:** `message sent successfully`, `message delivered`, and `business processing validly completed`. TTL only helps discard messages no longer worth delivering; it **does not roll back** HTTP calls, database transactions, or work a consumer has already started.

| Scenario | `JMSExpiration` | `businessDeadlineEpochMs` | Appropriate Handling |
|---|---|---|---|
| Fare quote valid for 5 seconds | Yes, ~5 seconds after send | Same quote deadline or shorter by a safety margin | Broker expiry + check at consumer |
| Marketing email pointless after 7 days | Can set 7 days | Often has an independent campaign cutoff | If overdue, do not send email; record skip reason |
| Accounting event that must be fully stored | Usually `0` (no TTL) | May have an SLA deadline, which does not mean deleting the event | Retain/replay/reconcile per retention policy |
| Short-lived cache invalidation | Short TTL may be reasonable | Consumer should verify cache version | Drop stale messages or prefer newer versions |
| Unprocessed refund command | Do not auto-cancel merely due to wait time | Needs a business validity decision workflow | Escalate, compensate, or approve; **never** silently drop |

TTL is a **delivery policy**, not a tool for solving every retention or business-correctness requirement.

## 2. How Does JMS Compute Expiration Time?

Jakarta Messaging defines:

\[
\text{JMSExpiration} =
\begin{cases}
0 & \text{if TTL = 0 (does not expire)}\\
t_{\text{send}} + \text{TTL}_{ms} & \text{if TTL > 0}
\end{cases}
\]

`t_send` is the **time the message is sent**, in epoch milliseconds (UTC). For a **transacted send**, this time is when the client calls send, **not when the transaction commits**. `setTimeToLive(0)` is the default and means **no automatic expiration**.

Examples:

| Operation | Result |
|---|---|
| Send at 10:00:00 with `setTimeToLive(3000)` | `JMSExpiration≈10:00:03` |
| Send inside transaction at 10:00:00, commit at 10:00:05 | Message is already past expiration at commit time; do not assume 3 extra seconds from commit |
| Send with `setTimeToLive(0)` | `JMSExpiration=0`, broker does not auto-expire by TTL |
| Send with `setDeliveryDelay(10000)` and TTL 3000 ms | Earliest deliverable time is **later** than expiration; message can expire before delivery |

**Jakarta Messaging API example:**

```java
try (JMSContext context = factory.createContext(user, password)) {
    Queue queue = context.createQueue("quotes.live");
    context.createProducer()
        .setDeliveryMode(DeliveryMode.PERSISTENT)
        .setTimeToLive(3_000L)
        .send(queue, "quote-123");
}
```

In classic JMS usage, call `MessageProducer.setTimeToLive(3000)` before `send`; or specify a per-send TTL using the `send` overload accepting delivery mode, priority, and TTL. Do **not** call `message.setJMSExpiration(...)` to set TTL: `JMSExpiration` is a **provider-managed output header** populated during send.

### Distinguishing TTL, Delivery Delay, Redelivery Delay, and Retention

| Parameter | Question Answered | When Does the Clock Start? |
|---|---|---|
| `timeToLive` | For how long is the message still allowed to be delivered? | At `send` |
| `deliveryDelay` | At least how long must elapse before first delivery? | At `send` |
| Artemis `redelivery-delay` | After rollback, how long to wait before redelivery? | When scheduling redelivery |
| Artemis `expiry-delay` | How does the broker apply expiry to incoming messages per policy? | When the broker applies address settings |
| Data retention/audit policy | How long must evidence be retained even when no longer deliverable? | Per storage and compliance requirements, not JMS TTL |

A message can simultaneously wait for redelivery and approach `JMSExpiration`. **Redelivery does not extend TTL.** Once TTL has elapsed, the broker should handle expiration rather than retrying forever.

## 3. Expiration Does Not Mean Physical Deletion on the Exact Millisecond

JMS requires providers to make a reasonable effort not to deliver expired messages, yet **does not promise millisecond-exact timing**. A broker may detect expired messages upon ingress, when preparing dispatch, when browsing a queue, or during periodic reaper scans. Consequently:

- A message may **temporarily remain in queue stats** past `JMSExpiration` until the broker scans/touches it; this does not mean it is still eligible for fresh delivery.
- Under certain race conditions, or if already dispatched to a consumer prior to expiry, an application can still see a message after its business deadline passed. The JMS specification **does not absolutely guarantee** no client will ever receive an expired message.
- Expiration **does not abort** a message already received by a consumer before the deadline and currently executing in application code. The consumer must check the deadline **before side effects** and, if work runs long, re-check at decision points.
- Expiration depends on producer/provider and broker clocks. Sync clocks with NTP, log UTC timestamps, and monitor clock skew; do not design safety margins of only a few milliseconds when distributed latencies are large.

### Technical Expiry and Business Deadline Can Diverge

Suppose an event is created at 10:00:00 with a deadline of 10:00:10, yet the outbox relay sends it only at 10:00:08. If the relay blindly sets `TTL=10000`, the broker keeps the message until **10:00:18**—**8 seconds** past its valid window.

**Correct approach:** store an **absolute deadline** when the event is created, then on every send/retry recalculate TTL from the **remaining time**. Never resend with the original TTL, because doing so unintentionally extends validity.

## 4. Artemis: Routing Expired Messages to an Expiry Address

Artemis lets you route expired messages to an **expiry address** for investigation instead of discarding them immediately. This configuration is **distinct** from `dead-letter-address`: expiry is for **elapsed time**, whereas DLQ is primarily for **processing failures/exhausted delivery attempts**. Do not mix the two if you need independent operations and replay.

### 4.1. `broker.xml` for the Lab

Place these fragments inside the **existing blocks** in `<core>` of `broker.xml`, without creating duplicate `<addresses>` or `<address-settings>` elements.

**Inside `<address-settings>`:**

```xml
<!-- Expiry specifically for the source address. -->
<address-setting match="quotes.live">
    <expiry-address>quotes.expired</expiry-address>
</address-setting>

<!-- Do not loop back onto the expiry address itself. -->
<address-setting match="quotes.expired">
    <expiry-address/>
</address-setting>
```

**Inside `<addresses>`:**

```xml
<address name="quotes.live">
    <anycast>
        <queue name="quotes.live"/>
    </anycast>
</address>

<address name="quotes.expired">
    <anycast>
        <queue name="quotes.expired"/>
    </anycast>
</address>
```

**Inside `<core>` if faster scanning is desired for the lab:**

```xml
<message-expiry-scan-period>1000</message-expiry-scan-period>
```

`message-expiry-scan-period` is in **ms**; the Artemis 2.57.0 default is **30,000 ms**, and `-1` disables the reaper thread. One second is suitable only for easy lab observation; setting it too small across millions of queues/messages can increase CPU/I/O overhead. Restart/reload per your broker version's procedure and verify via logs/management that the XML took effect before testing.

When a source message expires, Artemis can move it from `quotes.live` to `quotes.expired` while preserving properties useful for investigation; among them, `_AMQ_ACTUAL_EXPIRY` is a Long property holding the timestamp when the broker **actually** processed expiration. If no `expiry-address` is set (or it is explicitly declared empty), expired messages are **discarded** from the queue rather than forwarded for tracking. <https://artemis.apache.org/components/artemis/documentation/latest/message-expiry.html>

**Do not confuse three timestamps:**

- `JMSExpiration`: initial technical expiry of the message (deadline for the broker to stop delivering).
- `_AMQ_ACTUAL_EXPIRY`: time when Artemis detected/processed the expiration event.
- `businessDeadlineEpochMs`: independent business deadline defined by the application and preserved across the flow.

For an expiry queue used for auditing, define a **separate retention policy** (for example, up to 7 days per governance rules), access controls, and monitoring. Routing a message to an expiry queue **does not mean the data is stored forever or safe to replay automatically**.

### 4.2. `expiry-delay`, `min-expiry-delay`, `max-expiry-delay`, and `no-expiry`

Artemis also provides policies to apply **or adjust** message expiration upon arrival at an address:

| Property on `address-setting` | Effect | Note |
|---|---|---|
| `no-expiry=true` | Clears all expiration (`0`), regardless of producer TTL | Highest precedence; can nullify useful business expiry |
| `expiry-delay=60000` | Assigns 60 seconds to messages **without expiration** (`0`) | Does not alter producer-set expiration |
| `min-expiry-delay=1000` | Raises expiry delays below 1 second to at least 1 second | Can **extend** messages meant to expire sooner |
| `max-expiry-delay=60000` | Caps maximum delay at 60 seconds | Messages without expiration may also be assigned this max limit |
| `expiry-address` | Destination for expired messages | Not the target for failed redeliveries |

Artemis precedence order: **`no-expiry` → `expiry-delay` → `min/max-expiry-delay`** (an earlier matching group renders subsequent ones inactive). Defaults are `no-expiry=false`, `expiry-delay=-1`, min/max `-1`, meaning no override policy is active. If source configs use wildcards, check which policy **actually matches the address** before concluding the producer set the wrong TTL.

**Example alternative policy for systems receiving messages from producers whose TTL is uncontrolled:**

```xml
<address-setting match="quotes.live">
    <expiry-address>quotes.expired</expiry-address>
    <max-expiry-delay>10000</max-expiry-delay>
</address-setting>
```

The policy above caps/sets TTL at **10 seconds** on the broker; it **cannot know the business deadline** of individual quotes unless the producer includes a deadline. Conversely, `min-expiry-delay` can keep messages alive longer than intended, so use it only with solid justification. **Do not declare two `address-setting` blocks with the same `match`**: when practicing, pick **one** configuration variant.

### 4.3. Expiry Queue Lifecycle

Artemis can **auto-create expiry resources** (`auto-create-expiry-resources`) using prefix/suffix rules, though auto-created queues may be subject to auto-delete policies. For labs needing straightforward verification, **explicitly declaring** `quotes.expired` as above is easier to audit.

If you want messages **already moved into the expiry queue** to expire after 7 days as well, configure `quotes.expired` separately and avoid routing it back to itself; clearly decide that this is an **evidence** retention limit, not an extension of business-processing eligibility. Reusing a shared DLQ as an expiry queue makes it hard to separate “expired” from “processing failure” and can create loops if policies match too broadly.

## 5. ActiveMQ Classic: Expiration and DLQ Routing Decisions

Classic also computes `JMSExpiration` from producer TTL, and broker/client check it as messages pass through queues. However, Classic **does not use** Artemis's `<expiry-address>`. In Classic, expired messages can pass through the **dead-letter strategy**.

**Example when you only want to drop expired messages in a lab queue**, keeping DLQ behavior for other poison messages:

```xml
<!-- Snippet placed inside destinationPolicy/policyMap/policyEntries
     of a complete conf/activemq.xml. -->
<policyEntry queue="quotes.live">
    <deadLetterStrategy>
        <sharedDeadLetterStrategy processExpired="false"/>
    </deadLetterStrategy>
</policyEntry>
```

`processExpired="false"` instructs Classic **not to route expired messages to the DLQ**, discarding them instead. If you want to retain expired messages for reconciliation, do **not enable** that discard setting; design a dedicated dead-letter strategy with clear classification and confirm how the broker tags metadata to distinguish expired from poison messages. Configuring `deadLetterStrategy` also affects other undeliverable messages, so **review existing policies** to avoid overwriting business strategies merely to trim expired backlog.

Never configure expiration across all DLQs using an uncontrolled `queue=">"` wildcard policy. Classic documentation warns that if records in a DLQ expire and get forwarded to another DLQ, it can create a **loop**. Never use `purge` to clear an expiry queue without an evidence-retention policy and deletion approval.

### Observability Differences

| Question | ActiveMQ Classic | Apache Artemis |
|---|---|---|
| Who sets message expiry? | Producer via JMS TTL or corresponding provider mechanism | Producer/JMS TTL and/or address-setting override |
| Where does the broker send expired messages? | Per dead-letter strategy (`processExpired`), or drop | `expiry-address`, or drop if unset |
| Is there a dedicated expiry queue? | Must be designed via dead-letter strategy/appropriate observation; no Artemis `expiry-address` | Explicit `expiry-address` and queue, or auto-create expiry resources |
| Scan interval? | Broker checks expiry during dispatch/destination scan; check version parameters and metrics | `message-expiry-scan-period` in `broker.xml` |
| Observable metadata? | `JMSExpiration`, broker stats, JMX expired count, destination policy | `JMSExpiration`, `_AMQ_ACTUAL_EXPIRY`, expiry queue, and management counters |

Use **expired/expiry-routed metrics**, expiry queue backlog, and consumer logs rather than guessing from a single `QueueSize=0`: messages may have expired, been consumed elsewhere, routed to expiry, or discarded per policy.

## 6. Producer Setup: Absolute Deadline, Remaining TTL, and No Extension on Retry

For time-bounded data, create `businessDeadlineEpochMs` **right at the source event**; every relay/retry/forward reuses that exact value.

For example, an order quote valid until `deadlineEpochMs`. Leave a **safety margin** for network, broker, and clock skew:

\[
\text{Remaining TTL} = \text{deadline} - \text{now} - \text{safetyMargin}
\]

If the result is `≤ 0`: **do not send** (the record has lost business value). If the result is `> 0`: set TTL to the exact remaining amount, not the original TTL.

**Critically important:** `setTimeToLive(0)` means **never expire**. Therefore, never write `setTimeToLive(Math.max(0, remaining))`—when `remaining≤0`, that accidentally turns an overdue message into a non-expiring one!

### 6.1. Java Code Compatible with Both JMS Providers

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;

import java.time.Clock;

public final class DeadlinePublisher {
    private static final long SAFETY_MARGIN_MS = 250L;

    private final ConnectionFactory factory;
    private final Clock clock;

    public DeadlinePublisher(ConnectionFactory factory, Clock clock) {
        this.factory = factory;
        this.clock = clock;
    }

    // true = called send and provider returned success.
    // false = skipped because deadline passed; this status must be audited separately.
    public boolean publish(String user, String password,
                           String eventId, String payload,
                           long deadlineEpochMs) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }
        long remaining = deadlineEpochMs - clock.millis() - SAFETY_MARGIN_MS;
        if (remaining <= 0L) {
            System.out.println("SKIP_EXPIRED eventId=" + eventId);
            return false;
        }

        try (JMSContext context = factory.createContext(user, password)) {
            Queue queue = context.createQueue("quotes.live");
            context.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .setTimeToLive(remaining)
                .setProperty("eventId", eventId)
                .setProperty("businessDeadlineEpochMs", deadlineEpochMs)
                .send(queue, payload);
            return true;
        }
    }
}
```

The code uses the **common Jakarta Messaging API**, and `Clock` can be swapped for `Clock.fixed` in unit tests. Creating the `ConnectionFactory` must use the matching provider:

- Classic 6.x: `org.apache.activemq:activemq-client` and `org.apache.activemq.ActiveMQConnectionFactory` — OpenWire.
- Artemis 2.x: `org.apache.artemis:artemis-jakarta-client` and `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` — Core.

Example Jakarta dependency for Artemis:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

**Formula limitation:** TTL is anchored by the provider to the **actual send time**, which can be later than when the application computed `remaining`. The safety margin shrinks discrepancy, yet **cannot guarantee** perfection under clock skew or stalled sends. Therefore, producers must still embed the absolute deadline in the message and consumers must re-verify before side effects. If a send times out or loses its response, keep `eventId` and `deadlineEpochMs` fixed for retries/idempotency; do not mint a new event ID or deadline.

### 6.2. Consumer Re-Checking Useful Lifetime

Even when the broker delivers a message before `JMSExpiration`, a worker can stall in memory, run slowly, or pause. Place the deadline check **right before mutating business state**:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;

import java.time.Clock;

public final class DeadlineConsumer {
    public static void consumeOnce(ConnectionFactory factory,
                                   String user, String password,
                                   Clock clock) throws Exception {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue input = context.createQueue("quotes.live");
            Message message = context.createConsumer(input).receive(5_000L);
            if (message == null) {
                return;
            }

            String eventId = message.getStringProperty("eventId");
            if (!message.propertyExists("businessDeadlineEpochMs")) {
                // Lab policy: missing deadline -> skip, record metric;
                // production must handle per system contract/schema.
                System.out.println("REJECT_MISSING_DEADLINE " + eventId);
                context.commit();
                return;
            }

            long deadline = message.getLongProperty("businessDeadlineEpochMs");
            if (clock.millis() >= deadline) {
                // Business overdue: ACK via commit to avoid infinite rollback.
                // Audit by eventId; execute no side effect.
                System.out.println("SKIP_STALE " + eventId);
                context.commit();
                return;
            }

            // Example: in-memory transformation only; no side effect executed yet.
            String body = message.getBody(String.class);
            System.out.println("READY_TO_PROCESS " + eventId + " " + body);
            context.commit();
        }
    }
}
```

In real systems, do not `commit()` the input after `READY_TO_PROCESS` unless processing completion is guaranteed. When DB/HTTP side effects exist, design transactions/outbox/idempotency and **check the deadline right before the side effect**. For messages received on time that execute slowly, checking once at `receive()` is not enough.

**Skip classification should use separate metrics:**

- `BROKER_EXPIRED`: broker expired an undelivered message.
- `APP_STALE`: consumer received the message, yet business deadline check failed.
- `APP_REJECTED`: missing/malformed schema, no valid deadline.
- `PROCESSED`: side effect completed on time per business workflow.

Do not lump everything into `ERROR` or continuously retry a clearly overdue message. A stale message should be handled as a **recorded decision**, not a transient failure.

## 7. Artemis Lab: Proving Broker Expiration and Routing to the Expiry Queue

This lab **does not use a DLQ**, only the dedicated expiry address `quotes.expired`. Assume the fragments from Section 4.1 are applied and `Artemis 2.57.x` is running with Core protocol on `tcp://127.0.0.1:61616`. Run only on an empty lab queue, with one producer and no other consumers.

### 7.1. Java Probe

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class ArtemisExpiryProbe {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalArgumentException("Missing broker credentials");
        }

        String eventId = "exp-" + UUID.randomUUID();
        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(
            "tcp://127.0.0.1:61616");
        try {
            // No consumer on source while message is still alive.
            try (JMSContext sender = factory.createContext(user, password)) {
                sender.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setTimeToLive(1_500L)
                    .setProperty("labEventId", eventId)
                    .send(sender.createQueue("quotes.live"), "expired-quote");
            }

            // Wait past TTL. Avoid 1,500 ms right on the clock boundary.
            Thread.sleep(3_000L);

            try (JMSContext source = factory.createContext(user, password)) {
                Message unexpected = source.createConsumer(
                    source.createQueue("quotes.live")).receive(1_000L);
                if (unexpected != null) {
                    throw new IllegalStateException(
                        "Source delivered a message expected to be expired");
                }
            }

            // Expiry queue is separate; do not consume the DLQ.
            try (JMSContext inspect = factory.createContext(user, password)) {
                Message expired = inspect.createConsumer(
                    inspect.createQueue("quotes.expired")).receive(10_000L);
                if (expired == null ||
                    !eventId.equals(expired.getStringProperty("labEventId"))) {
                    throw new IllegalStateException("Expiry record missing");
                }

                if (expired.propertyExists("_AMQ_ACTUAL_EXPIRY")) {
                    System.out.println("actualExpiryEpochMs=" +
                        expired.getLongProperty("_AMQ_ACTUAL_EXPIRY"));
                }
                System.out.println("PASS: expired eventId=" + eventId);
            }
        } finally {
            factory.close();
        }
    }
}
```

**Important points before running:** the example uses an `AUTO_ACKNOWLEDGE` consumer on the expiry queue, so it **will consume the lab expiry record**. It is not meant for a production audit queue. For repeated runs, ensure the queue is isolated; if older expiry messages exist, the consumer may read another message first and fail the assertion. When inspecting real queues with live data, use `QueueBrowser` or read-only management APIs filtered by ID rather than ACKing indiscriminately.

**Expected result:** no message received from `quotes.live` after 3 seconds; one message with matching `labEventId` in `quotes.expired`; `_AMQ_ACTUAL_EXPIRY` reveals when the broker actually processed expiry. If the broker uses the default 30-second scan period instead of 1 second, increase observation/poll time on the expiry queue; **do not** infer from a single `receive(1000)` returning null that the message should have moved instantaneously.

### 7.2. Four Tests That Catch Design Bugs

| Scenario | How to Test | What to Verify |
|---|---|---|
| **A — expires before consumer** | TTL 1.5s, no consumer for 3s | No fresh delivery; Artemis moves message to expiry queue when scanned |
| **B — received on time, slow processing** | Consumer receives within 0.5s, waits 2.5s before side effect | Code checks `businessDeadlineEpochMs` and executes **no** late side effect |
| **C — deliveryDelay exceeds TTL** | `setDeliveryDelay(5000)`, `setTimeToLive(1500)` | Message may expire before becoming deliverable; do not assume receipt after 5s |
| **D — late commit on transacted send** | Send at T0 with TTL 1.5s in transacted Session; commit at T0+3s | Lifetime starts at **send**, not extended from commit |
| **E — retry drifts past deadline** | Create event with deadline T0+5s; send at T0+4s, retry at T0+6s | Retry at T0+6s is **skipped**, not published with original 5s TTL |

Scenarios B and E matter more than pure broker tests because they prove **no business side effect occurs past the deadline**. This lab outlines expected outcomes only; the code snippets above have not been executed in this learning environment.

## 8. Common Implementation Mistakes

| Symptom | Likely Cause | Check and Fix |
|---|---|---|
| Message expected to expire remains in queue | TTL set to `0`, `no-expiry` policy, or scan hasn't run yet | Inspect `JMSExpiration`, address-setting config, expiry reaper interval |
| Message vanished from source yet missing from Artemis expiry queue | `expiry-address` unset, no target queue, or another policy in effect | Inspect effective `broker.xml`, logs, and actual addresses/queues |
| Classic places expired messages in shared DLQ | `processExpired` still enabled per dead-letter strategy | Decide audit vs. drop; configure appropriate prefix/strategy |
| Expired message still processed by consumer | Received before expiration, or race/prefetch/clock skew | Check `businessDeadlineEpochMs` right before side effect |
| Retries resend message indefinitely | Every retry reuses original TTL from creation | Store absolute deadline, compute remaining TTL; skip if expired |
| Messages expire too early on broker | Clock skew between producer and broker, TTL too tight for real latency | Sync time, inspect `JMSExpiration`, increase safety margin appropriately |
| Expiry queue grows unbounded | No retention, no review/remediation workflow | Set separate retention and alert on backlog/oldest message age |
| Many expirations despite fast producer | Slow consumers, backlog/paging, downstream stall, TTL shorter than wait time | Measure oldest age, enqueue-to-consume latency, throughput, expiry rate |
| Enabling `min-expiry-delay` keeps stale messages alive | Broker raised minimum TTL | Review precedence of `no-expiry` / `expiry-delay` / min-max |

## 9. Deciding to Discard, Retain, or Handle Stale Messages

When a message expires or passes its useful time, do not assume “it's an error, so retry”:

1. **Discard only** if the data genuinely has no remaining value and dropping it is an approved policy—for instance, an old price tick superseded by newer ticks.
2. **Route to an expiry/audit queue** when you need to investigate slowdowns, reconcile SLAs, or recover in a controlled manner. Never automatically route stale messages back to the source queue if the deadline has passed.
3. **Transform into another event** such as `QuoteExpired` or `TaskTimedOut` when downstream logic needs to know validity lapsed. This resulting event has its **own `eventId`, type, schema, and TTL**, without extending the original event's validity.
4. **Escalate or require manual resolution** for financial, payment, safety, or mandatory commands. TTL is not an automatic license to erase business obligations.

In multi-hop pipelines, every hop must **propagate the original business deadline**. If hop B reads an old message and sends the outcome onward with a brand-new TTL, the message “comes back to life” even though its meaning expired. For certain data types, attach a **version** or **sequence number** to discard older info even while TTL remains; TTL does not guarantee ordering.

## 10. Acceptance Checklist

- [ ] Producer sets TTL **in milliseconds** and understands `0` means **no expiration**.
- [ ] `JMSExpiration` is distinguished from `businessDeadlineEpochMs`; transacted sends do **not** shift TTL start to commit time.
- [ ] Retries/outbox preserve `eventId` and absolute deadline, recomputing remaining time; no fresh TTL after deadline passes.
- [ ] Consumer checks deadline before side effects, even when the broker just delivered a TTL-valid message.
- [ ] Artemis has a valid `expiry-address`/target queue or intentional drop; not conflated with DLQ; expiry queue retention is explicitly decided.
- [ ] Classic reviewed `processExpired` and dead-letter strategy, avoiding expiration loops on DLQs.
- [ ] Tested expiration under backlog, delivery delay greater than TTL, late commit, retries, and clock skew.
- [ ] Metrics cover expiry rate, queue dwell time, expiry backlog, and `APP_STALE` counts.

**Conclusion:** JMS TTL lowers the chance of **delivering technically expired messages**, yet does not guarantee **zero business side effects from stale messages**. A reliable system preserves an immutable deadline across all retries/forwards, applies appropriate expiry policies in Classic/Artemis, and validates the deadline at the consumer right at the final decision point.

## Reference Documentation

1. [Jakarta Messaging 3.1 — JMSProducer.setTimeToLive](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/JMSProducer.html): `JMSExpiration`, TTL 0, send timing, and delivery delay.
2. [Jakarta Messaging 3.1 — MessageProducer](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/MessageProducer.html): TTL via `setTimeToLive` or `send` parameter.
3. [Apache Artemis 2.57.0 — Message Expiry](https://artemis.apache.org/components/artemis/documentation/latest/message-expiry.html): expiry address, `_AMQ_ACTUAL_EXPIRY`, `no-expiry`, `expiry-delay`, min/max, and reaper.
4. [ActiveMQ Classic — Message Expiry](https://activemq.apache.org/components/classic/documentation/message-expiry): computing and checking `JMSExpiration` on broker/client, system clocks.
5. [ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): `processExpired` and warnings about expiration on DLQs.
