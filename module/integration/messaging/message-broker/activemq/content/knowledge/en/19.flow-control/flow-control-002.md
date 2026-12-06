# ActiveMQ Classic Prefetch and Its Impact on Load Distribution

> **Chapter:** Flow Control  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring ActiveMQ Classic and Artemis in asynchronous communication using queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Focus:** **ActiveMQ Classic's consumer prefetch** mechanism, how the broker **pre-pushes** messages into each consumer's buffer, the trade-off between **throughput** and **fair load distribution**, the impact of acknowledgment/transactions, and how to configure/measure with Java JMS. Sections mentioning Artemis are used only to define **compatibility boundaries**, not to equate the two brokers.

## 1. The Symptom: Two Workers Are Running, Yet Only One Is Busy

A `payments.jobs` queue holds 40 messages; each message takes about 2 seconds to call an external service. The application runs two consumer instances:

- **Worker A** connects first, receives the first message, and processes slowly.
- **Worker B** connects later, is healthy and ready to take work, yet receives almost no messages.
- The dashboard may still show many unacknowledged messages or a large *in-flight* count.

Operators easily ask: "We already have **two competing consumers**, why doesn't the broker split them 20/20?"

In ActiveMQ Classic, the cause is usually **prefetch**. A consumer is not necessarily handed a message by the broker only when Java code calls `receive()`. The broker can **push a batch ahead of time** to the client; that batch is already **assigned to consumer A** and sits in its buffer, even though A's handler has not processed it yet. Consumer B arriving later cannot arbitrarily take messages already sitting in A's buffer.

Illustrative example, assuming A starts before B and no other consumers exist:

```text
Queue: [M01, M02, M03, ... M40]

t0: A connects, prefetch=100
    Broker ──── pre-dispatches many messages ────► A
    A has been assigned processing rights for M01..M40 (some may only be in buffer)
    B not connected yet

t1: B connects, prefetch=100
    Broker has no available messages left to dispatch to B
    A is processing M01, B is idle

t2: A is still slow
    A local buffer [M02..M40] is still large
    B can still be idle

t3: A closes connection / process dies
    Broker reclaims unacknowledged deliveries per policy
    After recovery/redelivery, B gets a chance to receive
```

**Do not infer exact ordering or counts across every run.** Classic has dispatch policies, consumer priorities, prefetch extensions, prefetch refills, and other broker/client states. However, the principle behind the imbalance is accurate: **pre-dispatching differs from completing processing**, and a late-joining consumer has no right to immediately steal messages already dispatched to another consumer.

### 1.1. Learning Objectives

After studying this lesson, you should be able to:

1. Explain that **prefetch is the limit of unacknowledged messages the broker can push to each consumer**, not thread count, DB batch size, or a producer setting.
2. Understand why a large default queue prefetch boosts throughput but easily causes **worker starvation/imbalance** when jobs are few and take long to process.
3. Distinguish between `pending` messages on the broker, `dispatched/in-flight`, client-side `prefetched`, `processing`, and `acknowledged`.
4. Configure `queuePrefetch` on Classic ConnectionFactory, URI, per consumer, and broker queue policy.
5. Measure distribution across a fast and slow worker at `prefetch=100` versus `prefetch=1`; understand why the result does not have to be 50/50.
6. Correctly understand the impact of `CLIENT_ACKNOWLEDGE`, `SESSION_TRANSACTED`, prefetch/transaction batching, redelivery, and consumer pooling.
7. Choose a value based on **SLOs, processing speed, message size, memory, fairness, and throughput**, instead of applying one threshold to every queue.

## 2. Prefetch Is a Credit Mechanism on the Dispatch Path

### 2.1. Pre-Pushing to Reduce Network Latency

ActiveMQ Classic favors a **push** model: when a consumer registers, the broker can pre-deliver multiple messages over OpenWire so the consumer has them ready in RAM. When the handler finishes one message, it can usually grab the next message immediately from its local buffer without waiting for a request–response round trip to the broker.

```mermaid
flowchart LR
    P["JMS Producer"] --> Q[("Broker Queue<br/>messages pending")]
    Q -->|"push up to prefetch limit"| A["Consumer A<br/>client prefetch buffer"]
    Q -->|"push up to prefetch limit"| B["Consumer B<br/>client prefetch buffer"]
    A --> HA["Handler A<br/>process then ACK/commit"]
    B --> HB["Handler B<br/>process then ACK/commit"]
    HA -. "ACK/credit refill" .-> Q
    HB -. "ACK/credit refill" .-> Q
```

| Term | Where does it reside? | Has business processing occurred? |
|---|---|---|
| `Pending/available` | Messages still waiting for the broker to pick a consumer | **No** |
| `Dispatched/in-flight` | The broker has handed the message to a consumer, still awaiting ACK | **Not necessarily** |
| `Prefetched buffer` | Messages may be sitting in the client/JMS dispatch pipeline buffer | **Not necessarily**, the handler may not have seen them yet |
| `Processing` | The handler is executing business logic | **Not necessarily finished** |
| `Acked/committed` | The broker has received confirmation per the session mode | JMS has completed that delivery; **does not prove DB/API succeeded** |

A message can be **in-flight** without having been returned by `MessageConsumer.receive()` in code yet. Therefore, the total messages "currently belonging to consumer A" cannot be inferred from worker A's `count of handlerStarted`.

### 2.2. Prefetch Limit and the 50% Refill Mechanism

Classic documentation describes the basic mechanism: once the broker has pushed up to a consumer's `prefetch=P` limit, it waits to receive acknowledgments for **at least roughly half** of the batch before replenishing, then *tops up* by a corresponding amount.

Model example with `P=10`:

```text
                       Client A            Broker credit/dispatch
Connect                buffer takes up 10  ── push 10 ──────►
Process & ACK 1..4     6 left unacked      threshold not yet met for top-up
ACK 5th message        about 5 left        can push ~5 more
Repeat                 buffer replenished  fewer network round trips
```

**This is an explanatory model, not an exact formula for in-flight counts under every configuration.** Options such as optimized acknowledgment, transacted batching, `usePrefetchExtension`, network reconnects, and other dispatch settings can cause actual measurements to differ from this simple addition.

The prefetch limit **applies per consumer subscription**, not "each queue allows at most P pending messages." If there are 10 consumers, each with `P=100`, total unacknowledged dispatched messages in the system **can** be much larger than for one consumer; do not interpret this as the queue having a "total prefetch of 100."

### 2.3. Default Values Must Be Verified by Consumer Type

According to ActiveMQ Classic's **What is the Prefetch Limit For?** reference page, typical defaults are:

| Consumer Type | Default Cited by That Doc | Relevance to This Lesson |
|---|---:|---|
| Queue, both persistent and non-persistent | **1000** | **Key focus:** many messages can be pre-assigned to a single queue consumer |
| Persistent topic / durable subscription | **100** | Same buffer mechanism, but per-subscription delivery semantics differ from queue competing consumers |
| Non-persistent topic | **`Short.MAX_VALUE - 1`** | Large prefetch is possible in pub/sub models |

Some older performance documents or specific versions list different numbers for topics/durable topics. **Do not hardcode all defaults across every version or transport.** When diagnosing, inspect the actual `ActiveMQPrefetchPolicy` and running broker policy; prefer testing on the pinned Classic client/broker version you use.

**The queue default of 1000 is the root cause of many late-joining consumer starvation cases.** If a queue has only 40 messages, a single consumer arriving first with a sufficiently large prefetch can be dispatched all of those messages by the broker.

## 3. Large vs. Small Prefetch: Understanding Through a Numerical Example

Consider a queue with **40 messages**, each taking **2 seconds** to process:

### 3.1. Large Prefetch, Staggered Consumer Arrival

```text
40 messages already on queue
     │
     ▼
A connects first, queuePrefetch=100
     │
     ├── Broker dispatches most or all 40 messages to A
     ├── A processes sequentially, 2s per message
     │
     └── B connects later, gets no pending messages dispatched
```

If A indeed holds all 40, a single worker can take nearly **80 seconds** to process them, even though B is idle. That outcome is a **possibility under the stated conditions**, not a guarantee that ActiveMQ will always route every message to A by default.

### 3.2. Prefetch=1: Giving Other Workers a Chance After Each ACK

```text
40 messages already on queue
     │
     ├─► A (prefetch=1) ─► process 2s ─► commit ─► requests/has credit
     │
     └─► B (prefetch=1) ─► process 0.2s ─► commit ─► requests/has credit
```

With `prefetch=1`, the broker has little opportunity to "lock" many unprocessed messages onto A. Because B ACKs quickly, it frequently becomes eligible for new dispatches and can process **more messages than A**.

This is generally **capacity-based distribution** (*work-conserving/demand-driven*), **not an even 20/20 split**. A fast worker taking 35 messages and a slow worker taking 5 can be **better** than an even split if both would otherwise sit idle waiting for work.

### 3.3. What Kind of Fairness Are We Talking About?

| Goal | Question | How Much Does Low Prefetch Help? |
|---|---|---|
| **Avoid starving idle workers** | Can worker B pick up work while A is slow? | Usually improves significantly |
| **Equal count split** | Does each instance get exactly 50% of messages? | **Not guaranteed**; uneven split makes sense when speeds differ |
| **Maximize total throughput** | Are the most messages/second processed? | Can decrease if too low, increasing network/ACK overhead |
| **Preserve strict ordering** | Does message `M1` always finish before `M2`? | **No** when there are multiple workers, rollbacks, or retries |
| **Limit load on external systems** | Are at most N concurrent DB/API requests running? | **Not directly**; requires worker concurrency/bulkhead/rate limits |
| **Data durability** | Are messages safe if a worker crashes? | Prefetch does not replace persistence and ACK/transactions |

Do not use prefetch to implement **weighted routing**, **affinity**, or a **global concurrency limit**. It is solely a **dispatch buffer/credit** limit.

## 4. Configuring ActiveMQ Classic Prefetch

The following are **Classic client and broker** configurations, not standard JMS parameters. Before changing them, verify that the application uses Classic OpenWire's `org.apache.activemq.ActiveMQConnectionFactory`, along with the actual library and broker versions.

### 4.1. ConnectionFactory: Applies to Every Queue Consumer Created from the Factory

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

ActiveMQPrefetchPolicy policy = factory.getPrefetchPolicy();
policy.setQueuePrefetch(1);

// Create Connection/Session/Consumer AFTER configuring the factory.
```

- `setQueuePrefetch(1)` applies the base value to **queue consumers** created by connections from this factory.
- If you have multiple `ConnectionFactory` instances or connection pools, modifying one factory does not ensure every worker uses it.
- Configure prefetch **before creating consumers**. Do not expect changing the factory policy afterward to automatically reclaim messages already dispatched to live consumers.
- Topic/QueueBrowser consumers have their own policies. Do not call `setAll(1)` if you only need queues, as it will unintentionally alter the behavior of other subscribers.

Example comparing two policies:

```java
ActiveMQPrefetchPolicy fastLane = new ActiveMQPrefetchPolicy();
fastLane.setQueuePrefetch(100);

ActiveMQPrefetchPolicy slowLane = new ActiveMQPrefetchPolicy();
slowLane.setQueuePrefetch(1);
```

Respective factories should only be used when you know the workload: not every application should use `1`.

### 4.2. Connection URI: Easy to Manage via Deployment Config

When the application obtains connections from a URI, Classic supports nested options:

```text
tcp://127.0.0.1:61616?jms.prefetchPolicy.queuePrefetch=1
```

If you want to apply it to all consumer types:

```text
tcp://127.0.0.1:61616?jms.prefetchPolicy.all=50
```

**Recommendation:** For queue competing consumers, use `queuePrefetch` instead of `all` to avoid unintended effects on topics. TLS and failover connections have different transport syntax; verify that URI options are placed at the **right layer** of Classic `FailoverTransport` rather than blindly appending query strings with multiple `?`/`&`.

Note: `queuePrefetch` here is a **Classic JMS client option**, not a universal parameter for AMQP, STOMP, or native Artemis drivers.

### 4.3. Configuring a Single Consumer via Destination Options

If the same application needs consumer A with low prefetch and consumer B with a different prefetch, you can use a destination URI option:

```java
import org.apache.activemq.command.ActiveMQQueue;
import javax.jms.MessageConsumer;

ActiveMQQueue tuned =
    new ActiveMQQueue("lab.prefetch.jobs?consumer.prefetchSize=1");

MessageConsumer consumer = session.createConsumer(tuned);
```

`consumer.prefetchSize` is a **Classic destination option**. It is not a new physical queue name containing `?` stored by the broker; the Classic client interprets the option when creating the consumer.

Do not append options to destination names everywhere and let other systems treat them as real queue names. If the system uses JNDI, Spring JMS, or escaped queue names, verify that the option is understood by the client and the consumer actually subscribes to the intended destination.

### 4.4. Broker Destination Policy: Applies to Queue Consumers Using Defaults

In `conf/activemq.xml`, prefetch can be defined in a **policyEntry** for queues. Place the fragment **inside the existing `<policyEntries>`**:

```xml
<policyEntry queue="lab.prefetch.>"
             queuePrefetch="10"
             strictOrderDispatch="false" />
```

- `queuePrefetch="10"` sets broker-side prefetch for queue consumers **currently using the default** according to Classic policy.
- A consumer that has requested an **explicit** value via client factory/destination may take precedence differently; do not treat `policyEntry` as a mandate overriding all client settings.
- `strictOrderDispatch="false"` is the typical default queue dispatch policy and fits competing consumers better when multiple workers need a fair chance.
- In an XML file that already has multiple `policyEntry` elements, consider **destination wildcard matching, entry precedence, and existing settings**; do not create multiple `<destinationPolicy>` blocks arbitrarily.

**A common mistake:** Plug-in classes like `<roundRobinDispatchPolicy/>` and `<strictOrderDispatchPolicy/>` are used primarily in dispatch policies for **topics**. For Classic **queues**, the static queue dispatch mechanism uses the `strictOrderDispatch` attribute on `policyEntry`. Do not put `<roundRobinDispatchPolicy/>` inside a queue policy expecting it to fix prefetch imbalance.

### 4.5. Prefetch 0: Switching from Push to Pull

Prefetch can be set to `0`:

```text
tcp://127.0.0.1:61616?jms.prefetchPolicy.queuePrefetch=0
```

Meaning: the consumer **polls the broker for each receive**, rather than having the broker pre-push a buffer. This behaves differently from `prefetch=1`:

| Value | Basic Delivery Behavior | Trade-off |
|---|---|---|
| **0** | Consumer pulls when it needs a message | Minimizes client-held messages, but increases requests/latency/network cost |
| **1** | Broker pushes at most very few outstanding messages | Often balances fairness and network overhead for slow handlers |
| **10–100** | Moderate buffer, refilled on ACK | Useful for moderate/high throughput, still carries client buffering risk |
| **1000** (common queue default) | Large buffer, optimal for very fast handlers | Risk of hogging a large batch when messages are few or workers arrive staggered |

Do not assume `0` is "always fairest" or "always safest": polling has significant overhead, depends on timeout/transport handling, and factors like selectors, consumer priority, and transactions can still affect distribution.

## 5. How Does Prefetch Interact with Acknowledgments and Transactions?

### 5.1. ACK Returns Credit So the Broker Can Continue Dispatching

In a synchronous **`AUTO_ACKNOWLEDGE`** consumer, when `receive()` returns successfully, the provider can treat the message as acknowledged per JMS semantics; business processing occurring afterward **is outside any JMS transaction**. Prefetch still governs how many messages are pushed before `receive()` is called.

In **`CLIENT_ACKNOWLEDGE`**, `message.acknowledge()` acknowledges **all consumed messages in the session** per JMS semantics, not only the message you just passed to the handler. If the application receives 10 messages and acknowledges only the 10th, it may have acknowledged the entire batch and released credits; do not design around it as per-message acknowledgment.

In **`SESSION_TRANSACTED`**, `session.commit()` both acknowledges receives and commits sends in the **same transaction**. If a handler has not committed yet, dispatched messages remain unacknowledged; the broker may hold credits on that consumer.

```text
Broker             Client A (prefetch=10)
  |                        |
  |----- dispatch 10 ----->|  buffer up to 10
  |                        |  receive M1
  |                        |  process M1 (slow)
  |                        |  session.commit()
  |<--------- ACK ---------|  broker knows one delivery finished
  |                        |  (after threshold/top-up per policy)
  |----- dispatch more --->|  client gets messages again
```

### 5.2. Prefetch=1 Is NOT a Semaphore for "At Most One Side Effect"

A transaction can receive multiple messages in one Session before committing; Classic has the `usePrefetchExtension` mechanism and specific interactions with transaction batching. Furthermore, the application might open 20 consumers/threads, **each with prefetch=1**: the external system can still receive 20 concurrent requests.

Therefore:

- To limit processing to **N concurrent business operations**, set worker count/bulkheads/semaphores/rate limits separately.
- To optimize message distribution fairness, tune **prefetch**.
- To acknowledge safely, use **session modes and commit/rollback**.
- To protect DBs/gateways from duplicates, use a **business idempotency key**.

Do not toggle `usePrefetchExtension` based on guesswork: it is a subtle broker-level setting that interacts with transaction batching; adjust it only when tests prove the desired behavior on a specific broker version.

### 5.3. Why Can Batch Commits Make Prefetch Even More "Risky"?

If a worker reads 100 messages and commits only at the end of the batch:

- Many messages remain in the dispatched/in-flight state while the transaction is open.
- A worker crash causes unacknowledged receives to be redelivered, even if some external operations have already run.
- The broker lacks acknowledgments to refill that consumer under the normal credit model, while another consumer may receive a different volume of messages.
- A prefetch limit does not replace choosing a **transaction batch size**.

For long-running work with side effects, **receive → process idempotently → commit per message** is usually easier to reason about and measure than batching 100 messages in one transaction. When throughput is high and batching side effects is safe, benchmark batch size independently rather than just raising prefetch.

## 6. Runnable Lab: Proving "Late-Joining Worker Starvation"

Use **Java 17, Maven 3.9+, ActiveMQ Classic 5.19.x** over OpenWire. The test creates separate queues for each `runId` so it never touches business data; the consumer uses a **transacted Session**, committing after each message or rolling back to simulate holding unacknowledged messages.

**Environment Prerequisites:**

- A Classic broker running at `tcp://127.0.0.1:61616` with permissions to create/send/receive on queue `lab.prefetch.<runId>`.
- The broker allows persistent messages and has no other consumers on the test queue.
- No `exclusive consumer`, `consumer priority`, or message groups configured that would skew the comparison.
- If the broker already enforces other queue policies or client connection options, record them to avoid interference.
- To run two Java processes concurrently, open separate terminals and keep the broker stable during the test.

### 6.1. Maven Dependency

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
              https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.activemq</groupId>
  <artifactId>classic-prefetch-lab</artifactId>
  <version>1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.19.12</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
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

### 6.2. Program `PrefetchBalanceLab.java`

Create `src/main/java/demo/PrefetchBalanceLab.java`:

```java
package demo;

import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.util.concurrent.TimeUnit;

public final class PrefetchBalanceLab {
    private static final String PREFIX = "lab.prefetch.";

    public static void main(String[] args) throws Exception {
        if (args.length < 3) {
            usage();
            return;
        }

        String command = args[0];
        String queueName = PREFIX + validateName(args[1]);
        int prefetch;

        switch (command) {
            case "publish" -> {
                if (args.length != 3) {
                    usage();
                    return;
                }
                prefetch = 1;  // Publisher has no consumer.
            }
            case "hold" -> {
                if (args.length != 4) {
                    usage();
                    return;
                }
                prefetch = parseRange(args[2], "prefetch", 0, 1000);
            }
            case "work" -> {
                if (args.length != 6) {
                    usage();
                    return;
                }
                validateName(args[2]); // workerId is for logging only.
                prefetch = parseRange(args[3], "prefetch", 0, 1000);
            }
            default -> {
                usage();
                return;
            }
        }

        Connection connection = connect(prefetch);
        try {
            connection.start();

            switch (command) {
                case "publish" -> publish(
                        connection, queueName,
                        parseRange(args[2], "count", 1, 1000));
                case "hold" -> hold(
                        connection, queueName, prefetch,
                        parseRange(args[3], "seconds", 1, 120));
                case "work" -> work(
                        connection, queueName, args[2], prefetch,
                        parseRange(args[4], "processMs", 0, 10000),
                        parseRange(args[5], "durationSec", 1, 120));
                default -> throw new IllegalStateException(command);
            }
        } finally {
            connection.close();
        }
    }

    private static Connection connect(int prefetch) throws JMSException {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        ActiveMQPrefetchPolicy policy =
                factory.getPrefetchPolicy();
        policy.setQueuePrefetch(prefetch);

        // Lab uses transacted Session, committing per message.
        // Optimized AUTO_ACK is unnecessary; disable it to prevent
        // environment factory settings from complicating interpretation.
        factory.setOptimizeAcknowledge(false);

        return user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);
    }

    // Send the whole batch before consumers start to create
    // a committed backlog for easy distribution comparison.
    private static void publish(Connection connection,
                                String queueName, int count)
            throws JMSException {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(queueName);
            MessageProducer producer = session.createProducer(queue);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                for (int seq = 1; seq <= count; seq++) {
                    TextMessage message = session.createTextMessage(
                            "work-item-" + seq);
                    message.setIntProperty("sequence", seq);
                    message.setStringProperty("testQueue", queueName);
                    producer.send(message);
                }
                session.commit();
                System.out.println("PUBLISHED queue=" + queueName
                        + " count=" + count);
            } finally {
                producer.close();
            }
        } catch (JMSException | RuntimeException error) {
            rollbackWithSuppression(session, error);
            throw error;
        } finally {
            session.close();
        }
    }

    // Receive exactly one message and HOLD the transaction unacked.
    // With high prefetch, many other messages may already sit
    // in this consumer's client buffer.
    private static void hold(Connection connection, String queueName,
                             int prefetch, int seconds)
            throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            MessageConsumer consumer = session.createConsumer(
                    session.createQueue(queueName));
            try {
                Message first = consumer.receive(10000L);
                if (first == null) {
                    session.rollback();
                    System.out.println("HOLD_NO_MESSAGE");
                    return;
                }

                System.out.println("HOLDING firstSequence="
                        + first.getIntProperty("sequence")
                        + " prefetch=" + prefetch
                        + " seconds=" + seconds);
                System.out.println("HOLD_START: start the other worker now");
                Thread.sleep(TimeUnit.SECONDS.toMillis(seconds));

                // No side effects performed; do not acknowledge the message.
                session.rollback();
                System.out.println("HOLD_ROLLBACK_AND_EXIT");
            } finally {
                consumer.close();
            }
        } catch (Exception error) {
            rollbackWithSuppression(session, error);
            throw error;
        } finally {
            session.close();
        }
    }

    // Worker processes/commits ONE message at a time, without sharing
    // the Session across threads. processMs simulates slow/fast handler.
    private static void work(Connection connection, String queueName,
                             String workerId, int prefetch,
                             int processMs, int durationSec)
            throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        int committed = 0;
        int timeouts = 0;
        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(durationSec);

        try {
            MessageConsumer consumer = session.createConsumer(
                    session.createQueue(queueName));
            try {
                System.out.printf(
                        "WORK_START worker=%s prefetch=%d processMs=%d%n",
                        workerId, prefetch, processMs);

                while (System.nanoTime() < deadline) {
                    Message message = consumer.receive(1000L);
                    if (message == null) {
                        timeouts++;
                        continue;
                    }

                    int seq = message.getIntProperty("sequence");
                    Thread.sleep(processMs);
                    // This is the JMS transaction ACK point.
                    session.commit();
                    committed++;

                    System.out.printf(
                        "ACK worker=%s sequence=%d count=%d"
                        + " redelivered=%s%n",
                        workerId, seq, committed,
                        message.getJMSRedelivered());
                }
                System.out.printf(
                        "WORK_END worker=%s committed=%d"
                        + " receiveTimeouts=%d%n",
                        workerId, committed, timeouts);
            } finally {
                consumer.close();
            }
        } catch (Exception error) {
            rollbackWithSuppression(session, error);
            throw error;
        } finally {
            session.close();
        }
    }

    private static void rollbackWithSuppression(
            Session session, Exception primary) {
        try {
            session.rollback();
        } catch (JMSException rollbackError) {
            primary.addSuppressed(rollbackError);
        }
    }

    private static String validateName(String name) {
        if (!name.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException(
                    "Use 1..40 letters/digits/_/- only: " + name);
        }
        return name;
    }

    private static int parseRange(String text, String label,
                                  int min, int max) {
        int value = Integer.parseInt(text);
        if (value < min || value > max) {
            throw new IllegalArgumentException(
                    label + " must be " + min + ".." + max);
        }
        return value;
    }

    private static void usage() {
        System.out.println("publish <runId> <count:1..1000>");
        System.out.println("hold <runId> <prefetch:0..1000>"
                + " <seconds:1..120>");
        System.out.println("work <runId> <workerId>"
                + " <prefetch:0..1000> <processMs:0..10000>"
                + " <durationSec:1..120>");
    }
}
```

**Intentional Design Characteristics of the Code:**

- `publish` commits the entire batch before consumers arrive; each test uses a **different `runId`**, creating an isolated `lab.prefetch.<runId>` queue. Never use business queues.
- `hold` calls `receive()` only once and holds the transaction uncommitted. With high prefetch, many other messages can be pushed into that consumer's local buffer even without additional `receive()` calls in Java.
- `hold` calls `rollback()` after sleeping and closes the consumer; the broker can redeliver the unacknowledged messages to other consumers. Timing and the `JMSRedelivered` flag depend on actual policy.
- `work` processes sequentially and then calls **`session.commit()` per message**, allowing you to observe how many messages each worker actually commits.
- `processMs` simulates business handler duration **within the same JVM**, without spawning threads or pushing new messages.
- `getPrefetchPolicy().setQueuePrefetch(prefetch)` sets the policy **before** `createConnection()`; there is no need to reconfigure the broker between runs.
- `count` in the worker log is the **number of messages committed by the worker**, not the number dispatched/prefetched to it by the broker. Check JMX as well to see the difference.
- `Session.SESSION_TRANSACTED` is chosen to cleanly separate "handler received" from "JMS ACK"; with `AUTO_ACKNOWLEDGE`, ACK timing differs and complicates prefetch analysis.

### 6.3. Setting Environment Variables

Bash:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'
```

Replace the username/password with your actual lab broker account; if the demo broker allows anonymous access, `BROKER_USER` can be omitted. Avoid storing production credentials in source code, shell history, or shared reports.

All terminals participating in the lab must point to the **same broker and the same `runId` queue**. If Docker host port mappings differ, re-export `BROKER_URL` in each terminal.

### 6.4. Experiment A: High Prefetch "Holds" a Batch of Messages

**Step 1 — Publisher (Terminal P):** create a new queue `lab.prefetch.largeA` with 40 messages.

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.PrefetchBalanceLab' '-Dexec.args=publish largeA 40'
```

**Step 2 — Consumer A (Terminal A):** receive one message and hold the connection/transaction for 30 seconds, with prefetch=100:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.PrefetchBalanceLab' '-Dexec.args=hold largeA 100 30'
```

When you see `HOLD_START`, **keep Terminal A running**, then open Terminal B while A is still holding the message.

**Step 3 — Worker B (Terminal B):**

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.PrefetchBalanceLab' '-Dexec.args=work largeA B 100 100 10'
```

Expected observable output provided A has indeed received the prefetch buffer before B connects:

```text
Terminal A:
  HOLDING firstSequence=1 prefetch=100 seconds=30
  HOLD_START: start the other worker now
  ... (neither committed nor rolled back yet)

Terminal B:
  WORK_START worker=B prefetch=100 processMs=100
  WORK_END worker=B committed=0 receiveTimeouts=...

Terminal A, after 30 seconds:
  HOLD_ROLLBACK_AND_EXIT
```

**Correct conclusion:** `committed=0` on B while A holds the connection is evidence that B **received no messages to process during the measurement window**, consistent with the prefetch monopoly hypothesis. To know how many messages the broker actually dispatched to A, **inspect JMX subscription/in-flight metrics** rather than inferring "40" solely from the `HOLDING` log.

If B receives a few messages, that does not automatically mean the test failed. Check whether A actually received all 40 dispatches before B, consumer priorities, broker memory/store cursors, queue policies, connection timing, and the actual prefetch setting.

After A closes and unacknowledged deliveries are reclaimed, you can run B again to drain the lab queue:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.PrefetchBalanceLab' '-Dexec.args=work largeA B 1 100 15'
```

Do not expect all messages to be instantaneously ready the moment B starts its second run: redelivery delay, connection state, and broker policy can introduce delays.

### 6.5. Experiment B: Prefetch=1 with Fast and Slow Workers

Create a new runId `fairB`, **and start both workers before publishing**:

**Terminal A — slow worker:**

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.PrefetchBalanceLab' '-Dexec.args=work fairB A 1 800 25'
```

**Terminal B — fast worker:**

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.PrefetchBalanceLab' '-Dexec.args=work fairB B 1 100 25'
```

Wait for both terminals to print `WORK_START`, then in **Terminal P**:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.PrefetchBalanceLab' '-Dexec.args=publish fairB 40'
```

If the broker and network behave normally, worker B will typically commit **more messages** than A because it returns credits faster. Their combined commits **can** reach 40 within 25 seconds if nothing slows them down unexpectedly; if not, run a consumer again to drain the remainder.

Do not force a 20/20 result: **capacity-proportional distribution is the realistic goal**. Record the following:

```text
runId=fairB
prefetchA=1, processA=800ms, committedA=...
prefetchB=1, processB=100ms, committedB=...
totalCommitted=...
remainingQueue=...
brokerInFlight=...
```

Note: if you publish **before starting the workers**, or one worker connects significantly later, the distribution can differ. Always record **startup order**, not just final message counts.

### 6.6. Experiment C: Change Only Prefetch, Keep Speed Constant

With a new runId `equalC`, give both workers the same `processMs=300`, and run two configurations sequentially in two **separate queues**:

- Run 1: both `prefetch=100`, publish 100 messages after both start.
- Run 2: both `prefetch=1`, publish 100 messages after both start.

Measure `committedA/B`, total throughput, and oldest message age. The results may not differ noticeably on localhost with a 300 ms handler; fairness differences are usually **most visible when workers arrive staggered or one worker is very slow**. Do not conclude "prefetch=1 is always faster" from a single short run.

### 6.7. Experiment D: Prefetch=0 Is Pull

Create `pullD`, publish 50 messages, and start two `prefetch=0` workers staggered with different processing times. Observe that each `receive(timeout)` call may have to wait for the broker to return a message, rather than reading from a pre-pushed local buffer.

Also record throughput and latency in a high-RTT environment. Prefetch 0 can reduce backlog hoarding on a consumer at the cost of more round trips. **Compare directly against `prefetch=1`**, not only against the default of 1000.

## 7. Reading the Dashboard Correctly: Why Does "Queue Have 40 Messages" While B Is Idle?

No single counter replaces all of the following metrics:

| Metric Group | Meaning | Common Misunderstanding |
|---|---|---|
| `EnqueueCount` | Total messages enqueued by broker | Can increase even when consumers are not processing |
| `DispatchCount` | Total dispatch attempts by broker | **Not** equivalent to app `receive()` or ACK |
| `InFlightCount` | Messages dispatched but not yet ACKed as tracked by broker | Can include prefetch buffers, not only actively running handlers |
| `DequeueCount` | Messages removed from queue/confirmed processed per broker semantics | Cross-check against commit logs and DLQ/expiry cases |
| `QueueSize` / pending count | Must verify exact definition of MBean and broker version | Do not assume low queue size means all messages are ACKed |
| `ConsumerCount` | How many subscriptions are connected | Two consumers present **does not** prove load is balanced |
| Per-subscription dispatched/pending | How many each consumer has been dispatched/is waiting on | Most useful when investigating starvation |
| `OldestMessageAge` / end-to-end latency | How long messages wait before processing completes | Measure of impact on real SLOs |

**Point-in-time cross-check example:** The broker has enqueued 40 and dispatched 40 to A, but A has invoked its handler on only one message and has not committed yet. The dashboard may show **high in-flight** on A while B has `ConsumerCount=1` yet receives no dispatches. When A disconnects, unacknowledged messages are reclaimed and redistributed; `DispatchCount` can rise further due to redelivery, not because the producer sent 40 more messages.

### 7.1. Procedure to Diagnose an Imbalanced Queue

1. Verify it is the **same physical queue name**, not two different groups, different VirtualTopics, or selectors partitioning messages.
2. Inspect each worker's connection factory config: `queuePrefetch`, destination `consumer.prefetchSize`, client/broker version.
3. Check startup order and when producers published relative to when consumers registered.
4. Compare `ConsumerCount`, per-subscription dispatch, broker `InFlightCount`, and `handlerStarted/commit` logs.
5. Check whether a consumer is holding transactions open for long, using large batch ACKs, using high prefetch, or has stalled handlers while the connection remains alive.
6. Check `consumer.exclusive`, `consumer.priority`, `strictOrderDispatch`, `JMSXGroupID`, and selectors, as they intentionally skew load.
7. Try **lowering prefetch in a controlled way on a lab/canary queue**, keeping everything else constant; measure throughput, p95/p99 latency, and balance when a worker slows down or dies.

**Never change production prefetch based solely on a single Web Console snapshot.** Collect metrics and actual handler outcomes across a sufficiently long window, including peak hours and consumer autoscaling events.

## 8. Classic Features That Alter Results Compared to Simple Examples

### 8.1. Queue Dispatch Policy: Round-Robin Does Not Reclaim Prefetched Messages

ActiveMQ Classic queue dispatch typically defaults to `strictOrderDispatch=false` (round-robin style). However, round-robin in the **dispatch** decision does not force each worker to complete an equal number of messages. If one consumer arrives early and its buffer is filled, a new consumer cannot "steal" that buffer.

`strictOrderDispatch=true` can cause a queue to keep dispatching to one consumer until its prefetch is full, making load imbalance even more pronounced. It is a specialized tool, **not a default tuning setting for fairness**.

### 8.2. Consumer Priority and Exclusive Consumers

A consumer with higher priority may be dispatched messages ahead of lower-priority consumers, depending on configuration. `consumer.exclusive=true` or the broker exclusive consumer setting allows **only one active consumer** to receive messages—an intentional design for primary/standby single-consumer use cases.

So before changing prefetch, check whether the following are configured:

```text
consumer.priority=<value>
consumer.exclusive=true
```

in the destination URI, JNDI, or code. **Lowering prefetch cannot make two exclusive consumers compete normally.**

### 8.3. Message Groups (`JMSXGroupID`)

If messages carry `JMSXGroupID=order-101`, the broker can pin messages of the same group to a single consumer to preserve queue affinity. Two workers with `prefetch=1` can still see heavily skewed load if most messages belong to **one large group**.

```text
1000 messages:
  950 messages: JMSXGroupID="tenant-big"
   50 messages: JMSXGroupID="tenant-small"

→ It can be completely valid for one consumer to process nearly all of tenant-big.
```

This is **group affinity**, not necessarily a prefetch bug. To increase parallelism for one group, consider changing the grouping key and checking ordering/idempotency requirements—do not simply add workers.

### 8.4. Selectors and Heterogeneous Workloads

If worker A listens with selector `kind='billing'` and B with `kind='reporting'`, messages go to the same queue, yet the two workers **do not compete on the same set of messages**. Comparing counts like 50/50 is wrong.

Similarly, when one worker receives heavy messages (10 seconds each) and another receives light messages (20 ms each), **committed message count** is not the sole measure of work distribution. Measure **processing time/cost** per class and completion latency to evaluate true fairness.

### 8.5. Consumer Caching/Pooling Can Hold Prefetch Unexpectedly Long

A framework may appear to call "close" in application logic while actually **caching the consumer** for reuse. Unprocessed prefetched messages can remain held in the client pool until the consumer is truly closed or reused. Classic documentation emphasizes:

- Do not blindly pool many consumers across different threads when prefetch is large.
- `org.apache.activemq.pool.PooledConnectionFactory` **does not pool consumers** in that manner.
- Spring's `CachingConnectionFactory` has consumer caching options and can behave surprisingly if consumers are reused inappropriately.
- Spring's `DefaultMessageListenerContainer` with `CACHE_CONSUMER` typically reuses the same consumer for the lifecycle of one listener, which is **unlike** an arbitrary consumer pool shared across many threads.

If the application uses Spring/Camel, determine precisely **who owns the consumer/session** before adjusting prefetch and session caching. `prefetch=0` can help when a consumer pooling model cannot be changed, though the long-term fix is usually **explicit consumer lifecycle management**.

### 8.6. Slow Consumer vs. Producer Flow Control Are Two Separate Issues

**Consumer prefetch** limits how many messages the broker pushes to each consumer. **Producer flow control** blocks/throttles producers when the broker hits memory/store/temp limits. Both can reduce throughput, yet they are not the same setting.

```text
Producer ── producer flow control ──► Broker persistent store
                                          │
                                          └─ consumer prefetch/credit ──► Worker
```

If the broker store is nearly full due to a queue backlog, lowering prefetch to 1 **does not add disk capacity**. If two consumers fail to share load because A is hoarding a buffer, increasing producer credits **does not help B pull** the messages A already holds.

### 8.7. Topics and Virtual Topics

- **One queue + two consumers:** each message is normally processed successfully by **one consumer** in the competing-consumer model. Prefetch governs how they split batches.
- **One JMS topic + two non-durable subscriptions:** each subscriber receives **its own copy** of the message; do not use a two-consumer count to reason about load splitting.
- **Classic Virtual Topic:** each group has its own **physical queue**, such as `Consumer.Billing.VirtualTopic.Orders`. Workers within the same group compete on **that queue**, and queue prefetch affects distribution **within that group**. Workers in different groups do not share a backlog.
- **Durable topic subscriptions:** prefetch and backlog retention follow subscription semantics different from queues; do not apply queue balancing conclusions directly to topics.

## 9. Production Tuning: Choosing Based on Workload and SLOs

There is no single "best" prefetch value. Suggested starting points by workload characteristics:

| Workload Type | Starting Value to Benchmark | Key Metrics to Measure |
|---|---|---|
| Slow handler (DB/API 500 ms–several seconds), few threads per instance | **1** | Worker starvation, oldest message age, crash recovery time |
| Fast handler, still needing balance across multiple workers | **10 or 20** | Throughput, p95 delivery-to-commit, in-flight per consumer |
| Lightweight CPU work, small messages, very high throughput | **100 or higher** | Network/ACK round trips, client RAM, heap/GC, broker dispatch |
| Consumers running over high-RTT networks | Test **10–100** before increasing | RTT, throughput, stop/rebalance time |
| Consumer cannot hold local buffers or uses unusual consumer pooling | **0 or 1** after testing | Poll latency, memory, distribution when consumers close |
| Very large messages (MBs per message) | Start low | Heap/client memory, GC pauses, OOM, producer backpressure |

**These values are only starting points for experiments**, not fixed standards. For each queue, record message rate/second, message size, handler duration, per-consumer message distribution, and behavior when a worker slows down or abruptly disconnects.

### 9.1. Estimating RAM Pressure from Prefetch

If you have `C` consumers, each with prefetch `P` messages and average payload `S` bytes:

```text
Estimated payload bytes potentially held on the client side ≈ C × P × S
```

For example, `C=8`, `P=1000`, `S=32 KiB`:

```text
8 × 1000 × 32 KiB ≈ 250 MiB payload
```

This is **only an order-of-magnitude estimate**, not an exact upper bound for JVM heap:

- Messages carry headers/properties, object graphs, and serialization copies.
- Additional messages may be in-flight outside the buffer depending on implementation.
- Payload sizes are skewed and large messages may occur.
- GC, compression, memory limits, and transaction extensions affect actual usage.
- Messages in the broker store do not mean the entire payload sits on the client heap.

With uneven payloads, use **p95/p99 size** for OOM testing rather than just the average.

### 9.2. Throughput Cost When Lowering Prefetch

With very small messages and handlers taking a few hundred microseconds, `prefetch=1` can cause refill/ACK waiting to become a significant fraction of runtime; `prefetch=0` can even add a poll round trip per receive. The throughput drop depends on network RTT, batch ACKs, transaction boundaries, broker dispatch, and client version.

Conversely, with a 2-second handler and a 2 ms RTT, the network cost of `prefetch=1` is usually negligible relative to business time, while the benefit of preventing A from hoarding hundreds of messages can be huge. Measure the **service time / RTT ratio** before deciding.

### 9.3. Do Not Change Multiple Variables at Once

If a single experiment changes `prefetch 1000→1`, scales workers from 2→10, enables optimized ACK, and alters transaction batch size simultaneously, you cannot tell which factor made the difference.

A meaningful benchmark plan:

1. Keep broker/client versions, queue, payload, and worker count fixed.
2. Run separate workloads for **fast handlers**, **slow handlers**, and **mixed slow/fast**.
3. Run `prefetch=0, 1, 10, 100, 1000` sequentially under the same conditions.
4. Measure total commits/sec, p50/p95/p99 processing age, worker utilization, per-consumer in-flight, and heap.
5. Test **late-joining workers** and **worker crashes** under each configuration.
6. Choose based on business SLOs, not just peak throughput.

## 10. ActiveMQ Artemis: Do Not Copy Classic's `queuePrefetch`

ActiveMQ Artemis has its own **consumer credits/flow control** mechanism and parameters such as `consumerWindowSize` (for the Artemis Core client) with units, calculations, and implementations that **differ** from Classic OpenWire queue prefetch. Do not copy:

```java
ActiveMQPrefetchPolicy policy = new ActiveMQPrefetchPolicy();
policy.setQueuePrefetch(1);
```

into an **Artemis native client** assuming it uses the same API; this class belongs to the **Classic client**. When a Classic client connects to Artemis over OpenWire, Artemis provides a protocol compatibility layer, yet you must not assume every dispatch/credit detail, broker queue policy, and fairness behavior matches Classic.

If evaluating a Classic → Artemis migration:

1. Record real Classic behavior: worker count, handler latency, in-flight, prefetch, and crash redelivery.
2. Choose the target Artemis client protocol (native Core/JMS or OpenWire compatibility).
3. Identify the units and configuration method for **consumer window/credits** on that client.
4. Re-run **both the slow/fast and late-join labs** on Artemis.
5. Declare equivalence only when throughput, memory, fairness, and recovery all meet criteria.

**This lesson covers Classic prefetch**, not Artemis Core tuning; Artemis is mentioned to prevent conceptual mix-ups when both brokers appear in the same module.

## 11. Common Issues and Root Cause Analysis

| Symptom | Hypothesis | Verification / Fix |
|---|---|---|
| B is idle while A is very slow | A already holds a prefetch batch before B arrived | Check JMX per-subscription dispatched/in-flight; lower prefetch in a controlled test |
| Queue size is low yet handlers have not finished | Messages are **in-flight** in client buffers | Compare QueueSize, InFlightCount, DispatchCount, and commit logs |
| Two workers receive skewed loads despite both having prefetch=1 | Speed difference, startup order, group affinity, priority | Compare processing time, `JMSXGroupID`, selectors, connection order |
| `prefetch=1` yet many DB requests occur | Multiple consumers/threads or batching | Measure concurrency at handler; add an explicit semaphore/bulkhead |
| `prefetch=0` sharply reduces throughput | Network poll per receive | Benchmark RTT; try 1 or 10 if fairness permits |
| Worker A dies, B receives old messages | Unacked prefetched messages reclaimed/redelivered by broker | Log `JMSRedelivered`, delivery count, redelivery policy |
| Worker A closed, yet B still sees no messages | Consumer is cached by framework, or redelivery delay applies | Check consumer lifecycle, reconnects, and DLQ/expiry |
| B receives messages only after new publishes | Old backlog sits in A's buffer | Run late-join test; use small prefetch / start consumers first |
| Client `queuePrefetch` has no effect | URI override, destination option, broker policy, wrong client | Check effective configuration and broker/client protocol |
| `strictOrderDispatch=true` makes one worker receive most | Queue policy prioritizes filling one consumer's buffer | Inspect `policyEntry`, test default `false` as needed |
| Adding `roundRobinDispatchPolicy` does not fix queue | Wrong mechanism for queue policy | Use queue `strictOrderDispatch` and prefetch |
| Slow consumer causes data loss on topic | Pending message eviction on non-durable topics | Inspect pending strategy; do not apply queue assumptions |
| Consumer sees high `JMSXDeliveryCount` with few handler runs | Prefetch/connection crash before handler runs | Measure `handlerStarted` separately from broker dispatch attempts |
| Client RAM grows when raising prefetch | Many messages/objects in client buffer | Estimate payload, inspect heap/GC, lower prefetch |
| Raising prefetch leaves producer still blocked | Broker store/resource producer flow control | Investigate store/temp/memory limits, not just prefetch |

### 11.1. Pre-Merge Configuration Review Checklist

- [ ] I know whether this consumer uses a **queue** or **topic**, and Classic OpenWire client vs. Artemis native.
- [ ] I recorded the **effective queuePrefetch** of every worker and checked for config overrides.
- [ ] I understand `prefetch=0` is pull, `1` is a small push buffer, and `1000` is Classic's common queue default.
- [ ] I distinguish broker dispatch/in-flight from app `receive()` and JMS commit/ack.
- [ ] I have lab results for **late join** (worker joining later) and **mixed slow/fast**.
- [ ] I do not confuse `strictOrderDispatch`, consumer priority/exclusive, or `JMSXGroupID` with prefetch effects.
- [ ] I checked transaction mode, acknowledgment, consumer pooling, and redelivery.
- [ ] I measured throughput, p95/p99 latency, backlog age, heap, and DLQ before and after the change.
- [ ] I do not use prefetch to limit concurrent API/DB operations or guarantee ordering/exactly-once.
- [ ] I have a configuration rollback plan and will run a canary before wide rollout.

## 12. Self-Check Exercises

### Exercise 1 — Why Doesn't B Receive Messages?

A queue has 60 messages; worker A arrives first with `queuePrefetch=100` and takes 2 seconds per message; worker B arrives 2 seconds later. B sits nearly idle while A remains busy.

**Solution:** Many messages may already have been dispatched/prefetched to A by the broker. A processing only one message does not mean 59 messages remain pending for B. Check per-consumer in-flight counts and test `prefetch=1` in the late-join lab.

### Exercise 2 — Does Prefetch=1 Guarantee a 50/50 Split?

Worker A takes 1 second/message, while B takes 50 ms/message. Both read from the same queue with `prefetch=1`.

**Solution:** No. B returns credits rapidly and will usually receive many more messages. That can be **throughput-optimal distribution**, not a fairness bug. The goal is to avoid holding messages idly, not to split counts evenly.

### Exercise 3 — "Does QueueSize=0 Mean Everything Is Finished?"

`QueueSize` on the dashboard drops sharply right after consumer A connects, yet A has committed only two messages.

**Solution:** No. Check in-flight/dispatched counts and the broker's metric definitions; messages may be sitting unacknowledged in the prefetch buffer. Cross-check `DequeueCount` and application commit logs.

### Exercise 4 — Two Workers Actually Belong to Two Virtual Topic Groups

Billing A listens on `Consumer.Billing.VirtualTopic.Orders`; Billing B listens on `Consumer.BillingB.VirtualTopic.Orders`. Both receive every event despite `prefetch=1`.

**Solution:** Those are **two physical queues**, each receiving its own copy of every event. They are not competing consumers on the same queue; prefetch does not explain why both receive every event.

### Exercise 5 — What Is Prefetch=0?

A consumer has `queuePrefetch=0` and calls `receive(1000)` repeatedly. Does the broker maintain a local buffer of size 0 without needing network calls anymore?

**Solution:** No. It is **per-receive pull/polling**, requiring a request to the broker to fetch a message. It can reduce client buffering and improve some pooling scenarios at the cost of latency/throughput overhead.

### Exercise 6 — Raising Prefetch for Throughput Exhausts RAM

20 workers, each with prefetch 1000, average message size 256 KiB. Roughly how much payload could be pushed to clients?

**Solution:** `20×1000×256KiB ≈ 4.88 GiB` of theoretical payload before overhead. Actual usage depends on available messages, broker/credit behavior, and serialization; do not treat that figure as a fixed heap upper bound. Lower prefetch or review message size/lifecycle.

### Exercise 7 — Prefetch and FIFO

A receives M1, B receives M2, and B finishes M2 before A finishes M1. Does lowering prefetch on A and B from 100 to 1 force M1 to finish before M2?

**Solution:** No. Multiple consumers, varying processing times, and rollbacks still cause completion order to differ from publish order. If ordering per `orderId` is required, use message groups/partitioning or a single worker per group, paired with idempotency.

## 13. Summary of Engineering Decisions

- **Prefetch is the number of messages the broker can pre-push to each consumer**, not the number processed by handlers. Classic's common queue default is **1000**.
- **Large prefetch** optimizes throughput by reducing network waits, but can cause **late-joining consumer starvation** if the first consumer holds many messages in its local buffer.
- **Prefetch=1** is often a good starting point for low-volume/long-running jobs, giving the broker more opportunities to assign work to idle consumers; **it guarantees neither equal counts nor strict order**.
- **Prefetch=0** is a pull model with its own network/poll costs. Do not set `0` merely assuming "smallest = best."
- **ACK/commit** determines when a delivery is finalized. Prefetch does not replace transactions, redelivery/DLQs, persistence, idempotency, or global concurrency controls.
- **Tuning must be workload-driven:** measure per-subscription dispatch/in-flight counts and processing times, test late joins, slow/fast workers, and failovers, and keep Classic effects distinct from native Artemis clients.

## 14. Official References

1. [ActiveMQ Classic — What is the Prefetch Limit For?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for) — push/credit, refill, default values, prefetch 0/1, pooled consumers.
2. [ActiveMQ Classic — I do not receive messages in my second consumer](https://activemq.apache.org/components/classic/documentation/i-do-not-receive-messages-in-my-second-consumer) — late-joining worker starvation case.
3. [ActiveMQ Classic — Dispatch Policies](https://activemq.apache.org/components/classic/documentation/dispatch-policies) — queue `strictOrderDispatch`, consumer priorities, and topic dispatch policy boundaries.
4. [ActiveMQ Classic — Destination Options](https://activemq.apache.org/components/classic/documentation/destination-options) — `consumer.prefetchSize` and per-consumer options.
5. [ActiveMQ Classic — Connection Configuration URI](https://activemq.apache.org/components/classic/documentation/connection-configuration-uri) — `jms.prefetchPolicy.*`.
6. [ActiveMQ Classic — Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies) — `queuePrefetch`, `strictOrderDispatch`, and `usePrefetchExtension`.
7. [ActiveMQ Classic — Consumer Dispatch Async](https://activemq.apache.org/components/classic/documentation/consumer-dispatch-async) — characteristics of synchronous/asynchronous dispatch.
8. [ActiveMQ Classic — Slow Consumer Handling](https://activemq.apache.org/components/classic/documentation/slow-consumer-handling) — pending/eviction and monitoring, especially for non-durable topics.
