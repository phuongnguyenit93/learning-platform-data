# Artemis Scheduled Delivery and Differences from JMS Delivery Delay

## 1. A Scheduled Timestamp and a Delay Duration Are Not the Same

Suppose the Reservation service emits a reminder message as soon as a user confirms a booking. There are two different requirements:

- **Remind at 09:00 tomorrow**: business logic knows an **absolute point in time**.
- **Check again in 30 seconds**: business logic knows only a **relative delay duration** from send time.

**Apache ActiveMQ Artemis scheduled delivery** supports an absolute timestamp via the broker-specific property **_AMQ_SCHED_DELIVERY**, holding a Unix epoch timestamp in **milliseconds**. **JMS delivery delay** (JMS 2.0/Jakarta Messaging) is the standard API **JMSProducer.setDeliveryDelay(long)** or **MessageProducer.setDeliveryDelay(long)**, taking **the number of milliseconds to delay**. The provider sets the **JMSDeliveryTime** header indicating the earliest time the message is permitted to be delivered.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant B as Artemis broker
    participant Q as Queue
    participant C as Consumer
    P->>B: send(scheduled message)
    P->>B: commit() if Session is transacted
    B->>Q: Hold scheduled reference
    Note over B,Q: Not yet eligible for dispatch
    B->>Q: Scheduled time reached
    Q-->>C: Delivery when an eligible consumer exists
    C-->>B: ACK / commit after processing
~~~

The scheduler controls only the **earliest time a message becomes eligible for dispatch**; it does not guarantee the consumer receives it on the exact millisecond, much less that the business transaction completes at that exact moment.

~~~text
t_send → t_commit → t_due → t_dispatch → t_business_commit → t_jms_ack
~~~

This lesson belongs to the **Ordering and Timing** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ**, focusing on comparing the two scheduling APIs, lifecycle inside Artemis, effects of TTL/transactions/ordering, and verification with Java/JMS.

## 2. Comparison Table: Time Source and Portability

| Criterion | Artemis Scheduled Delivery | JMS Delivery Delay |
|---|---|---|
| Input | **Absolute timestamp**, epoch milliseconds | **Relative duration**, milliseconds |
| How to set | **message.setLongProperty("_AMQ_SCHED_DELIVERY", epochMs)** | **producer.setDeliveryDelay(delayMs)** |
| Example | Deliver starting at **2027-01-02T09:00:00Z** | Deliver starting ~**5 seconds after send** |
| Scope | **Artemis** extension | Standard **JMS 2.0/Jakarta Messaging** API when provider supports it |
| Metadata | Artemis scheduling property and broker-side scheduled state | Standard **JMSDeliveryTime** header |
| Default | Without scheduling property, no native schedule is set | Default delivery delay **0** |
| Best suited for | Fixed-time appointments, specific reminder timestamps | Duration-based delays, waiting N seconds |
| Other brokers | Not portable automatically | Requires JMS client/provider supporting delivery delay |

At the exact instant of sending, both approaches can yield the same due timestamp:

~~~text
Send at 10:00:00.000
Artemis property = epochMillis(10:00:20.000)
JMS setDeliveryDelay(20_000L)
→ Both have eligible timestamp around 10:00:20.000
~~~

However, if the producer runs three minutes late, “**deliver at 09:00**” and “**deliver after three minutes**” are no longer equivalent.

**Avoid setting both _AMQ_SCHED_DELIVERY and setDeliveryDelay on the same message.** Internally a provider may map both to the same scheduler mechanism, yet there is no portable rule defining which wins if the two timestamps conflict. Pick one source of truth and verify on your running broker/client version.

## 3. Artemis Native Scheduled Delivery Uses an Absolute Timestamp

In Artemis Core, the scheduling field corresponds to **Message.HDR_SCHEDULED_DELIVERY_TIME**. Through the Artemis JMS client, you can pass the timestamp to the broker using property **_AMQ_SCHED_DELIVERY**:

~~~java
import java.time.Instant;
import jakarta.jms.TextMessage;

// context and queue have already been created via the Artemis JMS client.
long dueAt = Instant.parse("2027-01-02T09:00:00Z").toEpochMilli();

TextMessage message =
        context.createTextMessage("ReservationReminder");
message.setStringProperty("eventId", "reservation-R100-reminder");
message.setLongProperty("_AMQ_SCHED_DELIVERY", dueAt);

context.createProducer().send(queue, message);
~~~

**Five things that must be right:**

1. The **long** value is **epoch milliseconds**, not delay seconds. Setting **5000L** does not mean delaying five seconds; it is a timestamp in the distant past.
2. Never take **Instant.getEpochSecond()** and pass it directly into the property: always use **toEpochMilli()**.
3. If taking local time as input, convert using an explicit zone ID before extracting an Instant; do not depend on the JVM's default timezone.
4. Broker/host clocks must be synchronized. Clock skew can make the broker treat the due time as already reached or still far off.
5. Set the property **before send**. Mutating the message object after sending does not update the message already stored in the broker.

Example converting **09:00 in Vietnam** to a proper timestamp:

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

LocalDateTime local = LocalDateTime.of(2027, 1, 2, 9, 0);
ZonedDateTime zoned =
        local.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
long scheduledAtEpochMs = zoned.toInstant().toEpochMilli();
~~~

In regions with daylight saving time, a local time can be ambiguous or non-existent; business policy is needed for that edge case. Audit records should capture **business zone**, **Instant timestamp**, and **scheduleVersion**.

### What Happens If the Scheduled Time Is Already in the Past?

A native timestamp in the past normally makes the message **eligible for immediate delivery once accepted/committed and routed by the broker**, rather than causing any historical replay. If epoch units are wrong, messages can arrive nearly instantaneously. Therefore, log the native mark in both numeric form and **Instant.ofEpochMilli(value)** before sending.

### Scheduled References and Queue Existence

Once the broker receives/commits the message, Artemis manages the delivery copy according to the **queue/subscription**. Before the due time, the message can be held as a **scheduled reference**, not yet ready to dispatch. A durable queue and persistent messages, backed by valid storage/journal, are critical conditions if messages must survive a broker restart.

A queue must **exist or be auto-created per policy** to have a place to store the message. With topics/multicast, only queues/subscriptions matching at routing time receive a copy; scheduling does not retroactively create a durable subscription for a consumer that appears later.

## 4. JMS Delivery Delay: Relative and Computed by the JMS Provider

Jakarta Messaging provides **JMSProducer.setDeliveryDelay(milliseconds)**:

~~~java
import jakarta.jms.JMSProducer;

JMSProducer producer = context.createProducer()
        .setDeliveryDelay(5_000L); // Delay 5 seconds from send.
producer.send(queue, message);
~~~

The traditional producer API in JMS 2.0-capable clients also offers:

~~~java
MessageProducer producer = session.createProducer(queue);
producer.setDeliveryDelay(5_000L);
producer.send(message);
~~~

The JMS provider computes the eligible timestamp and populates **JMSDeliveryTime**. A Jakarta Messaging consumer can inspect it:

~~~java
long deliveryTime = received.getJMSDeliveryTime();
System.out.println(
        java.time.Instant.ofEpochMilli(deliveryTime));
~~~

**Do not call message.setJMSDeliveryTime(...) yourself expecting it to act as a standard scheduling request**. The header is provider-managed; the portable approach is configuring delay on the producer.

| Timestamp/Header | Question Answered |
|---|---|
| **JMSTimestamp** | What send timestamp did the provider record? |
| **JMSDeliveryTime** | When is the earliest time the message may be delivered per JMS? |
| **JMSExpiration** | From what point does the message expire per TTL/policy? |
| **_AMQ_SCHED_DELIVERY** | What timestamp was requested of Artemis's native scheduler? |
| Time **receive()** returns | When did the application actually observe delivery? |
| DB commit time | When did business work actually complete? |

**Delivery delay defaults to 0**. When reusing a mutable JMSProducer, explicitly manage delay per message type; **setDeliveryDelay** does not retroactively alter already-sent messages. With JMSContext, sessions/transactions remain lifecycle-bound resources; never share a context concurrently across threads.

### Caution Regarding the Native Timestamp and JMSDeliveryTime

Artemis can implement JMS delivery delay on top of its internal scheduling mechanism. However, when an application **sets _AMQ_SCHED_DELIVERY directly**, do not assume **JMSDeliveryTime** will automatically be rewritten to the identical value across every version/client. When verifying native scheduling, inspect the **native property, producer-computed timestamp, and broker scheduled state**; for the JMS delay API, check **JMSDeliveryTime**.

## 5. Transactions, TTL, and Two Clocks

A **transacted Session** can send a delayed message and commit later. **Before commit**, the broker must not dispatch a message belonging to an uncommitted transaction, even if its due time has already passed.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    P->>B: send M1, scheduledAt = 10:00:10
    Note over P,B: JMS transaction not yet committed
    P->>B: commit at 10:00:12
    B-->>C: M1 can dispatch after commit
~~~

If a scheduled message reaches its due time while the producer has not yet committed, it becomes eligible only after the transaction commits; if rolled back, no committed send exists. If **commit() throws a network error**, the outcome may be **UNKNOWN**: whether the broker committed the schedule or not. Use a stable `eventId`, outbox, and idempotency on retry rather than assuming every exception means rollback.

### Time-to-Live and Expiration Are Independent Conditions

**Scheduled delivery/JMS delivery delay** defines the **earliest time a message may be delivered**. **Time-to-live (TTL)/JMSExpiration** defines **when a message expires**. A persistent message can expire before it is ever consumed.

~~~text
send                  due                     expiration
 |---------------------|--------------------------|
 not yet eligible       eligible to deliver        no longer valid
~~~

Example at risk of never being received:

~~~java
context.createProducer()
       .setDeliveryDelay(60_000L)
       .setTimeToLive(5_000L)
       .send(queue, message);
~~~

Do not assume a TTL shorter than the delay will leave the message valid after 60 seconds. How providers calculate these headers must be verified via **getJMSDeliveryTime()**, **getJMSExpiration()**, and actual expiry policy. For labs focused solely on scheduling, use **TTL=0** first to isolate expiration; then test expiration separately.

A scheduled reminder can also **lose business validity** because the reservation was cancelled or rescheduled. The consumer must verify **reservationId/scheduleVersion** and current status, skipping stale versions idempotently; the broker does not automatically know business data changed.

## 6. Scheduled Delivery Does Not Preserve Send Order

Consider two messages in the same queue:

~~~text
10:00:00  Send M1, scheduledAt=10:00:15
10:00:01  Send M2, no delay
10:00:02  Consumer can receive M2
10:00:15+ Consumer can receive M1
~~~

**Sending M1 before M2 does not mandate receiving M1 before M2.** M1 is not yet eligible for dispatch while M2 is already ready.

| Misconception | Accurate Understanding |
|---|---|
| A queue is always FIFO even with scheduled messages | Undue messages can be overtaken by ready messages |
| Due time is when the handler finishes | Due time is only earliest-eligible time |
| High priority forces an undue message to deliver now | Priority does not bypass the schedule |
| Identical scheduledAt means all consumers process in the same order | Concurrency, prefetch, redelivery, and transactions can change completion order |
| Delay guarantees later versions never overtake earlier ones | You still need sequencing, state checks, or appropriate grouping |

If per-**orderId** ordering is mandatory, implement a state machine and version/sequence validation at the consumer; do not rely on send delays as the sole control mechanism.

### Queues, Topics, and Offline Subscribers

With a **durable queue** already present when the broker routes the message, persistent scheduled messages can wait while consumers are offline, subject to TTL and policy. With **Topic/MULTICAST**, each subscription has its own queue/binding. A **non-durable subscriber joining after publish** does not retroactively receive past messages merely because they are not yet due; scheduling does not create durable subscriptions.

## 7. Configuring Artemis and Distinguishing Redelivery Delay

Scheduled delivery is a built-in Artemis broker feature; no separate cron daemon is needed to use the native timestamp. However, queues, security, and the journal must be valid.

Example two **ANYCAST durable** queues merged into the existing **addresses** section of `broker.xml`:

~~~xml
<address name="lab.delivery.jms">
    <anycast>
        <queue name="lab.delivery.jms" durable="true"/>
    </anycast>
</address>
<address name="lab.delivery.native">
    <anycast>
        <queue name="lab.delivery.native" durable="true"/>
    </anycast>
</address>
~~~

This is not a complete `broker.xml` file. If the lab broker enables auto-create queues, dynamically created queues can work; for stable testing, pre-declare them as above without duplicate bindings.

An optional **address-setting** inside the existing `address-settings` block:

~~~xml
<address-setting match="lab.delivery.#">
    <expiry-address>ExpiryQueue</expiry-address>
    <redelivery-delay>2000</redelivery-delay>
    <max-delivery-attempts>5</max-delivery-attempts>
</address-setting>
~~~

To use **ExpiryQueue**, the address/queue and routing must exist appropriately. Notably, **redelivery-delay** delays redeliveries **after failure/rollback**, distinct from the **initial** delivery delay set by the producer.

| Mechanism | Set By | What Gets Delayed |
|---|---|---|
| Artemis scheduled delivery | Producer sets epoch timestamp | First dispatch |
| JMS delivery delay | Producer sets duration | First dispatch |
| Redelivery delay | Broker/client retry policy after rollback | Redelivery attempt |
| Producer resend after timeout | Producer application | New send, possibly a new JMS message |

Broker redeliveries can carry the same **JMSMessageID**, **JMSRedelivered=true**, and an incremented delivery count. Producer retries can generate a new JMSMessageID even for the same business `eventId`. Idempotency is needed independently of scheduling.

## 8. Java/JMS Lab: Comparing via Two Independent Queues

The experiment runs **Jakarta Messaging on Artemis**:

- **lab.delivery.jms**: delayed **4 seconds** using **setDeliveryDelay(4_000L)**.
- **lab.delivery.native**: scheduled for **System.currentTimeMillis() + 7_000L** using **_AMQ_SCHED_DELIVERY**.

Both are sent with **PERSISTENT**, **TTL=0**, and **SESSION_TRANSACTED**. Two separate queues prevent prefetch/ordering in a shared queue from interfering with observing each scheduling method. Use message property **labRun** to isolate practice runs.

### Prerequisites and POM

Requires JDK 17+, Maven, an Artemis broker, and send/consume permissions on the two queues from Section 7. If the broker disables auto-create and those queues do not exist, pre-configure them. Illustrative POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.messaging</groupId>
  <artifactId>artemis-scheduling-lab</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.42.0</version>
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
        <version>3.3.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

The client artifact is a reference version; verify compatibility with your exact broker and JDK when deploying. Do not mix **javax.jms** from Classic 5.x with **jakarta.jms** from the Artemis Jakarta client in the same program.

### Source ScheduledDeliveryLab.java

Create **src/main/java/ScheduledDeliveryLab.java** in the practice Maven project:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class ScheduledDeliveryLab {
    private static final String SCHEDULE = "_AMQ_SCHED_DELIVERY";

    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");

        String runId = UUID.randomUUID().toString();
        String selector = "labRun = '" + runId + "'";
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        try (JMSContext sender = factory.createContext(
                     user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext relativeReader = factory.createContext(
                     user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext absoluteReader = factory.createContext(
                     user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue relativeQueue = sender.createQueue("lab.delivery.jms");
            Queue absoluteQueue = sender.createQueue("lab.delivery.native");

            long startedNano = System.nanoTime();

            TextMessage relative = sender.createTextMessage(
                    "JMS delivery delay: 4 seconds");
            relative.setStringProperty("labRun", runId);
            relative.setStringProperty("eventId", runId + "-relative");

            sender.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setDeliveryDelay(4_000L)
                    .setTimeToLive(0L)
                    .send(relativeQueue, relative);

            long nativeDueEpochMs =
                    System.currentTimeMillis() + 7_000L;
            TextMessage absolute = sender.createTextMessage(
                    "Artemis native scheduled delivery: absolute due time");
            absolute.setStringProperty("labRun", runId);
            absolute.setStringProperty("eventId", runId + "-absolute");
            absolute.setLongProperty(SCHEDULE, nativeDueEpochMs);

            sender.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setDeliveryDelay(0L)
                    .setTimeToLive(0L)
                    .send(absoluteQueue, absolute);

            // Broker must not dispatch messages before JMS commit.
            sender.commit();

            System.out.println("runId=" + runId
                    + ", native due="
                    + Instant.ofEpochMilli(nativeDueEpochMs));

            JMSConsumer relativeConsumer = relativeReader.createConsumer(
                    relativeReader.createQueue("lab.delivery.jms"),
                    selector);
            JMSConsumer absoluteConsumer = absoluteReader.createConsumer(
                    absoluteReader.createQueue("lab.delivery.native"),
                    selector);

            expectNotReady(relativeConsumer, "JMS delay");
            expectNotReady(absoluteConsumer, "Artemis native");

            Message first = relativeConsumer.receive(15_000L);
            requireMessage(first, "JMS delay");
            printDelivery("JMS delay", first, startedNano);
            relativeReader.commit();

            Message second = absoluteConsumer.receive(15_000L);
            requireMessage(second, "Artemis native");
            printDelivery("Artemis native", second, startedNano);
            absoluteReader.commit();

            System.out.println("PASS: two messages delivered");
        }
    }

    private static void expectNotReady(
            JMSConsumer consumer, String label) {
        Message early = consumer.receive(500L);
        if (early != null) {
            throw new IllegalStateException(
                    label + " delivered unexpectedly early;"
                    + " inspect clocks, queue, and timing");
        }
        System.out.println(label + ": no early delivery");
    }

    private static void requireMessage(
            Message message, String label) {
        if (message == null) {
            throw new IllegalStateException(
                    label + " timed out; inspect scheduled count,"
                    + " queue routing, expiration, and consumer state");
        }
    }

    private static void printDelivery(
            String label, Message message, long startedNano)
            throws Exception {
        long elapsedMs =
                (System.nanoTime() - startedNano) / 1_000_000L;

        System.out.printf(
                "%s received at +%d ms, id=%s,"
                + " JMSTimestamp=%d, JMSDeliveryTime=%d,"
                + " JMSExpiration=%d%n",
                label, elapsedMs,
                message.getJMSMessageID(),
                message.getJMSTimestamp(),
                message.getJMSDeliveryTime(),
                message.getJMSExpiration());

        if (message.propertyExists(SCHEDULE)) {
            System.out.println("native scheduled property="
                    + message.getLongProperty(SCHEDULE));
        }
    }
}
~~~

**Explaining the code's boundaries:**

- Sender uses **SESSION_TRANSACTED** and calls **commit()** after both sends; before commit, neither schedule has finalized.
- Both consumers use separate contexts/sessions; they call **commit()** after receiving and verifying the message, avoiding cross-queue ACK confusion.
- **JMSContext** normally auto-starts when creating a consumer, unlike classic Connection APIs that require calling `start()` explicitly.
- **labRun** is a selector isolating test runs. It **does not delete** messages from prior runs; clean up lab queue backlog safely when finished.
- **getJMSDeliveryTime()** has standard meaning with JMS delivery delay. For the native property, do not rely on that header being automatically synchronized across every version.
- The early-receive check via `receive(500L)` is only meaningful if sender commit and consumer initialization finish **before the 4/7-second due times**. On very slow machines, inspect timestamps/logs rather than assuming the broker misbehaved.
- The program performs no DB side effects, because its focus is **delivery eligibility**, not a complete business transaction workflow.

## 9. Running the Lab and Reading Results

In a PowerShell terminal in the Maven project directory:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61617"
$env:BROKER_USER = "artemis_app"
$env:BROKER_PASSWORD = "<your-artemis-password>"

mvn -q compile exec:java "-Dexec.mainClass=ScheduledDeliveryLab"
~~~

If Artemis exposes host port **61616**, adjust the URL accordingly. When Java runs inside a container on the same Docker network, use the service DNS name and internal port; do not assume the container's localhost is the broker. Replace placeholder passwords with real secrets. Docker Compose `.env` files are not automatically loaded into PowerShell when running Maven.

Expected output in terms of **semantics**, not exact milliseconds:

~~~text
runId=..., native due=...
JMS delay: no early delivery
Artemis native: no early delivery
JMS delay received at +4xxx ms, JMSDeliveryTime=...
Artemis native received at +7xxx ms, JMSDeliveryTime=...
PASS: two messages delivered
~~~

If receive latency exceeds expectations, check broker load, transaction commit, scheduled count, consumer readiness, network, and clock skew. Never use a single run to claim the scheduler guarantees real-time execution. If sending and creating consumers take several seconds, **expectNotReady()** can lose significance; check trace timestamps and retry on a lightly loaded lab broker.

### Why Two Queues?

Using a single queue mixes prefetch, message priority, dispatch, and ACKs, making it harder to attribute receive timing to each scheduling method. Two independent queues clarify **JMSDeliveryTime**, **native due timestamp**, and actual receive timing.

## 10. ActiveMQ Classic Uses a Different Scheduler Extension

ActiveMQ Classic 5.x and Artemis **do not share every scheduling property**. In Classic, the broker scheduler must be enabled per release/configuration, typically with **schedulerSupport="true"** in broker XML. Classic uses properties such as **AMQ_SCHEDULED_DELAY**, **AMQ_SCHEDULED_PERIOD**, **AMQ_SCHEDULED_REPEAT**, and **AMQ_SCHEDULED_CRON**.

Classic JMS client example (**javax.jms** namespace):

~~~java
import org.apache.activemq.ScheduledMessage;

// producer and message belong to the ActiveMQ Classic JMS client.
message.setLongProperty(
        ScheduledMessage.AMQ_SCHEDULED_DELAY, 5_000L);
producer.send(message);
~~~

**AMQ_SCHEDULED_DELAY** in Classic is a **relative duration**, not an absolute timestamp like **_AMQ_SCHED_DELIVERY** in Artemis. Classic's repeat/cron options do not automatically share identical APIs/semantics in Artemis.

| Syntax | Time Kind | Scope |
|---|---|---|
| **setDeliveryDelay(5_000L)** | 5-second duration | JMS 2.0/Jakarta Messaging |
| **_AMQ_SCHED_DELIVERY = epochMs** | Absolute timestamp | Artemis extension |
| **AMQ_SCHEDULED_DELAY = 5_000L** | 5-second duration | Classic scheduler extension |
| **_AMQ_SCHED_DELIVERY = 5_000L** | Timestamp already in the past | Wrong if attempting a 5-second delay on Artemis |
| **setTimeToLive(5_000L)** | 5-second TTL | Expiration, not scheduling |
| **redelivery-delay = 5000** | Wait before retry after failure | Broker retry, not initial delivery schedule |

Use **setDeliveryDelay** only if both the JMS client and provider genuinely support the JMS 2.0/Jakarta Messaging API. A library implementing only JMS 1.1 may lack this method; do not mistake a compile error for a broker scheduler error.

## 11. Observing Scheduled References and Troubleshooting

Artemis can report **scheduled message count** per queue via management tools. Depending on version, scheduled/ready/delivering counts may be presented differently. Monitor **scheduled count**, **message count/ready**, **delivering/in-flight**, consumer count, expiry, and DLQ together.

| Symptom | Possible Cause | Check |
|---|---|---|
| Message delivered immediately | Epoch seconds instead of ms, due time in the past, delay of 0 | Convert epoch to Instant, inspect headers and client |
| Message delayed by many hours | Confused UTC/local timezone or clock skew | ZoneId, NTP, broker clock |
| Due yet no receive | No consumer, wrong queue, selector/permissions, backlog | Queue bindings, consumer count, scheduled vs. ready |
| Message disappears while scheduled | TTL expired, queue auto-deleted, or other policy | JMSExpiration, expiry metrics/queue |
| Message gone after broker restart | Mode/queue/storage not durable or already expired | PERSISTENT, durable queue, journal, and volume |
| Message appears a second time | Rollback/ACK error or producer resend | JMSRedelivered, JMSXDeliveryCount, eventId |
| Delivered long after due time | Busy broker, stalled consumers, flow control/paging | Broker load, ready count, latency |
| Scheduled count drops yet business work hasn't run | Message became ready or was dispatched | In-flight, DB commit, JMS ACK |

Log at least:

~~~text
eventId=reminder-R100-v2
destination=lab.delivery.native
scheduledAtEpochMs=...
jmsDeliveryTimeEpochMs=...
jmsExpirationEpochMs=...
producerCommitOutcome=CONFIRMED
observedAt=...
businessAppliedAt=...
jmsAckOutcome=...
~~~

**Queue depth = 0** or a drop in scheduled count **does not prove** business work succeeded. Reconcile using `eventId` and actual side-effect results in the business system.

### Cancelling or Rescheduling

JMS has no portable **cancelScheduledMessage(eventId)** API. Artemis offers scheduled-message management operations depending on version/operator permissions, though cancellation can race with dispatch right near due time. For reminders, design a **scheduleVersion** in the DB:

1. Create an `eventId`/`scheduleVersion` for the active schedule.
2. When rescheduling, increment the version in the source of truth and emit a new reminder.
3. When a consumer receives an old reminder, check version and reservation status.
4. If no longer valid, skip side effects and intentionally ACK.
5. If a message is redelivered or resent by the producer, deduplicate by `eventId`.

The broker controls **when a message may be delivered**; the business DB decides **whether it should still be executed**.

## 12. Boundary-Condition Verification Exercises

**A — Epoch seconds vs. milliseconds.** Take the same future timestamp from **Instant.getEpochSecond()** and **Instant.toEpochMilli()**. Predict the outcome when mistakenly assigning seconds to **_AMQ_SCHED_DELIVERY**; test only on a lab queue.

**B — Sent earlier yet received later.** Send M1 with native due +10 seconds, then M2 with no delay into the same queue. Record receive order and explain why M2 can overtake M1.

**C — Uncommitted means undispatched.** Send a scheduled message +3 seconds inside a transacted Session, wait 5 seconds, and only then commit. Verify no receipt before commit; repeat with rollback to confirm no committed send occurred.

**D — Delay and expiration.** Vary `timeToLive` on a message with `setDeliveryDelay`, printing **JMSDeliveryTime** and **JMSExpiration**. Watch the source queue and configured expiry address.

**E — Offline consumer.** Send a persistent scheduled message to a durable queue, stop the consumer until past due, then restart it. Compare against a JMS Topic non-durable subscription created after publish.

**F — Redelivery differs from first-delivery delay.** Send an immediate message, have the consumer receive and roll back, and measure redelivery delay. Compare with a fresh message using JMS delivery delay; inspect `JMSRedelivered` and `JMSXDeliveryCount` when supported by the provider.

## 13. Acceptance Checklist

| Question | Required Answer |
|---|---|
| What is the Artemis native property? | **_AMQ_SCHED_DELIVERY**, epoch milliseconds timestamp |
| What does JMS delivery delay accept? | **setDeliveryDelay** accepts duration in milliseconds |
| What does JMSDeliveryTime mean? | Earliest permitted delivery time per JMS |
| Is due time when processing finishes? | No; dispatch, consumer, DB, and ACK still follow |
| What about an uncommitted transaction? | Not dispatched as a committed message |
| Can TTL lose a waiting scheduled message? | Can expire before delivery; verify headers/policies |
| Does a queue still preserve strict send order? | No; delayed messages can be overtaken |
| How do offline consumers behave? | Depends on queue/subscription lifecycle, persistence, and TTL |
| Do Classic and Artemis share extensions? | No; properties and broker configs differ |
| What when a schedule is cancelled or changed? | Check `scheduleVersion`/state and handle idempotently |

**Conclusion:** **Artemis scheduled delivery** uses the absolute timestamp **_AMQ_SCHED_DELIVERY**, while **JMS delivery delay** uses **setDeliveryDelay** with a relative duration and provider-managed **JMSDeliveryTime**. Both determine only **when a message becomes eligible for delivery**, without replacing transactions, TTL, business ordering, or guaranteeing consumer completion time. Reliable designs add appropriate queue/subscription configuration, persistence, `eventId`, `scheduleVersion`, and visibility into all timing milestones.
