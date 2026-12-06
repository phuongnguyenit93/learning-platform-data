# Classic Web Console, JMX, and Per-Destination Metrics

> **Chapter:** Monitoring  
> **Scope:** **Apache ActiveMQ Classic** (e.g., 6.x) with the Web Console, Java Management Extensions (JMX), and per-queue/topic metrics. This guide emphasizes how to observe **backlog, in-flight messages, enqueue/dequeue rates, consumers, and resource limits**, without repeating basic JMS send/receive knowledge. Practical code snippets use Java 17 and a lab broker; Artemis has a different management console/MBeans, so **do not** apply Classic ObjectName strings directly to Artemis.

## 1. A destination has more states than “how many messages are left?”

Suppose queue `orders.fulfillment` receives a steady 200 events/second. When a dashboard reports `QueueSize=5.000`, you need to distinguish:

- Messages **waiting** to be received by a consumer;
- Messages **dispatched/in-flight** to a consumer that have not yet been ACKed;
- Messages already ACKed, moved to a DLQ/expiry destination, or handled by other policies;
- Historical counters that increase/decrease since the broker started or statistics were reset.

```text
Producer                    ActiveMQ Classic                    Consumer
   │                              │                                │
   ├── SEND ─────────────────────▶ │ EnqueueCount ↑                 │
   │                              │ QueueSize ↑                    │
   │                              ├──────── dispatch ────────────▶│
   │                              │ DispatchCount ↑                │
   │                              │ InFlightCount ↑                │
   │                              │                                │
   │                              │◀──────── ACK/commit ──────────┤
   │                              │ DequeueCount ↑                 │
   │                              │ InFlightCount ↓                │
   │                              │ QueueSize ↓                    │
```

Three key questions when on call:

1. **Is the backlog still growing?** Compare `EnqueueCount` and `DequeueCount` rates on the **same destination** over a time interval.
2. **Are consumers down or holding onto messages?** Check `ConsumerCount` together with `InFlightCount`, `DispatchCount`, and processing traces in the application.
3. **Is there a resource bottleneck or are messages expiring?** Check the destination's `MemoryPercentUsage`, the broker's `StorePercentUsage`, `ExpiredCount`, and logs/policies.

**Do not use a single `QueueSize` reading as proof of message loss or business completion.** ActiveMQ Classic counts the number of messages in the queue/store that have **not yet been acknowledged**; therefore, unACKed in-flight messages can also be included in `QueueSize`. <https://activemq.apache.org/components/classic/documentation/how-do-i-find-the-size-of-a-queue>

## 2. Classic Web Console: quick observation, but with data-modifying privileges

In Classic distributions that include the Web Console, the URL is typically:

```text
http://127.0.0.1:8161/admin
```

The port, context path, and whether Jetty/web applications are enabled depend on the active configuration/packaging files. If the URL is unreachable, **do not assume the JMS broker is dead**: the OpenWire listener (commonly port `61616`) and the HTTP console (commonly `8161`) are **two separate components**.

### 2.1. Screens you should know

| Screen | What can you read? | Operational question |
|---|---|---|
| **Home** | Broker status, memory/store/temp usage | Is the broker approaching resource limits? |
| **Queues** | Queue name, message count, consumers, enqueue/dequeue, Browse action | Which destination is accumulating backlog? |
| **Topics** | Active topics | Are publishers/subscribers registered on the right topic names? |
| **Subscribers** | Subscription details, including durable subscriptions depending on the version | Which durable subscription is falling behind? |
| **Connections** | Clients connected over transport | Does the consumer actually have an active connection? |
| **Scheduled** | Scheduled messages if the scheduler is enabled | Are messages undelivered due to a schedule or missing consumers? |
| **Send** | Send a test message | **Write operation**, not pure monitoring |

The UI and columns may vary across Classic/Jetty versions, but the diagnostic questions remain the same. Check the destination name, broker instance, and timestamp before drawing conclusions.

### 2.2. Safe Console inspection workflow

1. Confirm you are viewing the **correct broker** (instance/host name, environment, URL), and do not confuse staging with production.
2. Open **Queues**, select the queue to observe, and record `QueueSize`, `ConsumerCount`, enqueue/dequeue totals, and the timestamp.
3. Open **Connections** to verify that consumers are actually connected, not merely that a process is running.
4. If you need to inspect specific messages, use **Browse** with appropriate permissions and a small scope. Be careful: message bodies/properties may contain PII or sensitive data.
5. Repeat measurements after an interval to observe the trend rather than acting on a single snapshot.

**Clearly distinguish read vs. write operations:**

| Operation | Impact |
|---|---|
| View queue/topic list, view metrics | Primarily read |
| Browse messages | Does not ACK messages, but can consume resources or expose contents |
| Send | Creates new messages |
| Delete/Remove/Purge | **Causes loss of pending messages**, not a “metrics refresh” |
| Move/Retry from DLQ | Changes routing and can cause duplicate side effects |
| Reset Statistics via JMX | Does not necessarily delete messages, but **erases the counter comparison baseline** |

**Do not click `Purge` in production to quiet a backlog alert.** You must have a playbook, approval, saved manifest/event IDs, and a replay assessment. When the console is used solely for observation, use an account with restricted read permissions; do not use a full admin account for everyday dashboards.

### 2.3. Enable JMX on the broker without exposing remote management recklessly

Classic uses the `useJmx` attribute on `<broker>`; Apache documentation notes that JMX is enabled by default in many Classic configurations. The snippet below illustrates **values to verify in your existing `conf/activemq.xml`**, not a full file replacement:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-monitor-lab"
        useJmx="true">
    <managementContext>
        <managementContext createConnector="false"/>
    </managementContext>
    <!-- Keep existing persistenceAdapter, destinationPolicy, transportConnectors... -->
</broker>
```

`createConnector="false"` allows using the MBeanServer inside the JVM without **automatically opening a separate JMX connector** over the network. This is a safe starting choice when using `jconsole` on the same machine/JVM. If the project already configures `managementContext`, **edit the existing element** rather than creating two elements with the same function.

**When the Console is not running:** check the Jetty/webapps configuration of that **specific distribution**, startup logs, port 8161, and web app authentication. Some Classic builds integrate the Web Console via `conf/jetty.xml`; do not modify Jetty just to make the JMS broker work.

## 3. JMX: MBean names for the broker and individual destinations

JMX is the management/instrumentation interface inside the JVM. Classic registers MBeans under the domain typically named `org.apache.activemq`. You should distinguish:

```text
org.apache.activemq:
  type=Broker,
  brokerName=classic-monitor-lab
      ├── Broker MBean          : total connections, memory/store/temp usage
      ├── Queue destination     : QueueSize, Enqueue/Dequeue/InFlight...
      ├── Topic destination     : Enqueue/Dispatch/Consumer...
      ├── Connection/Consumer   : client, subscription, slow-consumer state
      └── PersistenceAdapter    : store information
```

### 3.1. Per-destination ObjectName

Example for queue `orders.fulfillment` on broker `classic-monitor-lab`:

```text
org.apache.activemq:type=Broker,brokerName=classic-monitor-lab,destinationType=Queue,destinationName=orders.fulfillment
```

Example for topic `events.orders`:

```text
org.apache.activemq:type=Broker,brokerName=classic-monitor-lab,destinationType=Topic,destinationName=events.orders
```

Broker-level MBean:

```text
org.apache.activemq:type=Broker,brokerName=classic-monitor-lab
```

**Names must match the running broker.** `brokerName` is not necessarily equal to the hostname or Kubernetes service name. Destination names containing commas, colons, or wildcards must be handled according to `javax.management.ObjectName` syntax; do not arbitrarily concatenate strings from HTTP input.

In `jconsole`: connect **locally** to the broker JVM → **MBeans** tab → domain `org.apache.activemq` → `type=Broker` → select `brokerName` → `destinationType=Queue` or `Topic` → **Attributes** to read properties. The actual tree may group nodes in a different order, but the ObjectName is the reliable lookup key.

### 3.2. Remote JMX requires dedicated protection

**Do not enable** `createConnector="true"` and expose port `1099` to the Internet for convenient scraping. JMX/RMI can use **separate registry and RMI server ports**, carrying risks of administrative access and deserialization attacks.

When remote JMX is strictly required:

- Protect it with **authentication and TLS**, enforce read/write roles, and configure an appropriate JDK serialization filter.
- Pin the host/port of both the registry **and** the RMI server according to your topology/firewall; do not open only one port and assume connectivity will succeed.
- Prefer connecting over a dedicated management network, bastion/SSH tunnel/VPN; never expose it on the public Internet.
- Verify that `jconsole`/monitoring clients are granted **read-only** access and cannot invoke `purge`, `stop`, or `terminateJVM`.
- Separate **Web Console** accounts, **JMS broker** accounts, and **JMX connector** accounts; configuring one system does not automatically secure the others.

When remote JMX is not yet securely configured, use the internal Console, local JConsole/JMX, or an exporter deployed by the operations team under current security policies.

## 4. Destination-level metrics reference table

The names below are attributes on `DestinationViewMBean` (especially useful for **queues**) in ActiveMQ Classic.

| Attribute | Unit | Meaning | Interpretation notes |
|---|---:|---|---|
| `QueueSize` | Messages | Number of messages remaining in the queue/store, **not yet ACKed** | **May include in-flight messages**; not only ready messages |
| `EnqueueCount` | Count | Number of messages added to the destination in the counter period | May reset on broker restart or statistics reset |
| `DequeueCount` | Count | Number of messages ACKed/removed from the destination in the period | Not the count of successful business transactions |
| `DispatchCount` | Count | Number of times the broker dispatched messages to consumers | A redelivered message can generate **multiple dispatches** |
| `InFlightCount` | Messages | Dispatched but not yet ACKed | Increases when consumers hold messages/transactions for a long time |
| `ExpiredCount` | Count | Messages whose TTL expired and were processed as expired | Can increase even if no consumer receives them |
| `ConsumerCount` | Consumers | Number of consumers currently attached to the destination | `>0` does not prove consumers are processing quickly |
| `ProducerCount` | Producers | Number of producers currently attached to the destination | Does not replace enqueue rate |
| `MemoryPercentUsage` | % | Percentage of the destination's memory usage limit | 100% can trigger flow control; check policy |
| `BlockedSends` | Count | Number of sends blocked due to resources per destination statistics | Correlate with memory/store pressure and producer latency |
| `AverageEnqueueTime` | Time | Average time messages have spent in the destination per provider stats | Not end-to-end business latency |

**For Topics:** enqueue/dispatch/consumer metrics are useful, but **`QueueSize` is a Queue concept**; a topic with multiple subscriptions cannot be evaluated by a single overall QueueSize to assume no subscriber has a backlog. You must look up the corresponding **subscription MBeans**/durable subscriptions and inspect each group if data must be retained while offline.

### 4.1. Periodic counters differ from state gauges

There are two kinds of data:

**Gauge (state at the time of reading):** `QueueSize`, `InFlightCount`, `ConsumerCount`, `MemoryPercentUsage`.

**Counter (cumulative over a period):** `EnqueueCount`, `DequeueCount`, `DispatchCount`, `ExpiredCount`, `BlockedSends`.

If the broker restarts or an operator calls `resetStatistics`, counters can return to 0. An exporter must not treat a negative difference as a negative rate.

### 4.2. Formulas that commonly mislead

- **Do not use:** `backlog = EnqueueCount - DequeueCount`. These two counters are scoped to a measurement period, while QueueSize can reflect data persisting across restarts.
- **Do not use:** `outstanding = QueueSize + InFlightCount`. UnACKed in-flight messages may **already be included in QueueSize**, so adding them double-counts.
- **Do not use:** `business processing rate = DispatchCount/sec`. Dispatches can repeat due to rollbacks/redeliveries.
- **Do not assume:** `QueueSize=0 ⇒ event was processed successfully`. Messages may have expired, moved to DLQ, been purged, or been ACKed by a consumer before external side effects completed.

You can use `QueueSize - InFlightCount` as a **quick estimate of the undispatched portion** on a stable queue, but do not treat it as an exact figure when scheduled messages, cursors, selectors, transactions, and non-atomic reads are involved.

## 5. Calculating ingress/egress rates from two JMX snapshots

Take two samples `S1` and `S2` for the **same broker/destination**, separated by `Δt` seconds:

\[
\text{enqueueRate} = \frac{\text{EnqueueCount}_{S2}-\text{EnqueueCount}_{S1}}{\Delta t}
\]

\[
\text{dequeueRate} = \frac{\text{DequeueCount}_{S2}-\text{DequeueCount}_{S1}}{\Delta t}
\]

Apply this only when `S2 ≥ S1` for the compared counter and the broker **did not restart/reset** between the two samples. Illustrative example:

| Time | QueueSize | EnqueueCount | DequeueCount | ConsumerCount |
|---|---:|---:|---:|---:|
| T0 | 1,200 | 8,000 | 6,800 | 3 |
| T0 + 60 seconds | 1,800 | 8,900 | 7,100 | 3 |

In these 60 seconds, `enqueueRate = 900/60 = 15 msg/s`, `dequeueRate = 300/60 = 5 msg/s`; backlog grew by 600 messages. **This is illustrative data**, not an actual measurement. The cause may be consumers falling behind; inspect `InFlightCount`, p95 processing time, and store usage before scaling up consumers.

**Do not substitute broker-wide totals for per-queue figures.** Broker-level `TotalEnqueueCount`/`TotalDequeueCount` aggregates multiple destinations and can hide one critical backed-up queue while the rest remain fast.

### 5.1. Choosing meaningful alerts instead of just alerting on large QueueSize

| Combined symptoms | Primary hypothesis | Additional evidence needed |
|---|---|---|
| QueueSize steadily rising, enqueueRate > dequeueRate | Consumers falling behind or insufficient consumers | ConsumerCount, processing latency, thread pool, downstream DB |
| QueueSize rising, ConsumerCount = 0 | Workers stopped, lost connection, or not subscribed to queue | Connection MBeans, app logs, readiness |
| High InFlightCount and DequeueCount barely increasing | Consumers holding messages/not ACKing, long transactions | App listener logs, prefetch, transaction time |
| DispatchCount rising sharply but DequeueCount low | Redelivery or consumers failing to complete ACK | Redelivery policy, DLQ count, listener errors |
| ExpiredCount rising | TTL too short for backlog or producer setting inappropriate expiry | JMSExpiration, age in queue, consumer latency |
| High BlockedSends and MemoryPercentUsage | Broker throttling producers due to flow control | Destination policy, `systemUsage`, StorePercentUsage |
| Low QueueSize yet SLA still breached | Lag in DB/API or another subscription | Business tracing, dependent destinations, Topic subscribers |

Do not set a blanket threshold like “any queue >100 is an error” across all systems. A batch queue with a scheduled large backlog may be normal, whereas a near-real-time payment queue with a few hundred messages can already be critical. Combine **backlog growth rate, oldest message age (if measurable), processing time, and SLA**.

## 6. Java 17: reading per-destination JMX and safely computing rates

The program uses **standard JMX built into the JDK** (`javax.management`), so **no ActiveMQ client jar is needed** to read metrics. This is the Java SE JMX namespace and is **unrelated** to modern JMS using `jakarta.jms`.

This assumes the operations team has prepared a **JMX endpoint protected by authentication and a secure connection** over a management network. The program **only reads attributes** and invokes no operations.

### 6.1. `ClassicDestinationJmxProbe.java`

```java
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeUnit;

public final class ClassicDestinationJmxProbe {
    private record Sample(long nanos,
                          long queueSize,
                          long enqueued,
                          long dequeued,
                          long dispatched,
                          long inFlight,
                          long expired,
                          long consumers,
                          long memoryPercent) {}

    private static String env(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return value;
    }

    private static long number(MBeanServerConnection server,
                               ObjectName object,
                               String attribute) throws Exception {
        Object value = server.getAttribute(object, attribute);
        if (!(value instanceof Number n)) {
            throw new IllegalStateException(
                attribute + " is not numeric on " + object);
        }
        return n.longValue();
    }

    private static Sample read(MBeanServerConnection server,
                               ObjectName queue) throws Exception {
        long at = System.nanoTime();
        return new Sample(
            at,
            number(server, queue, "QueueSize"),
            number(server, queue, "EnqueueCount"),
            number(server, queue, "DequeueCount"),
            number(server, queue, "DispatchCount"),
            number(server, queue, "InFlightCount"),
            number(server, queue, "ExpiredCount"),
            number(server, queue, "ConsumerCount"),
            number(server, queue, "MemoryPercentUsage")
        );
    }

    private static ObjectName queueMBean(MBeanServerConnection server,
                                         String broker,
                                         String destination) throws Exception {
        // Use an ObjectName pattern to locate the MBean exported by the broker:
        // never concatenate arbitrary input into ObjectName syntax.
        ObjectName pattern = new ObjectName(
            "org.apache.activemq:type=Broker,brokerName=*,"
          + "destinationType=Queue,destinationName=*");
        Set<ObjectName> names = server.queryNames(pattern, null);

        return names.stream()
            .filter(n -> broker.equals(n.getKeyProperty("brokerName")))
            .filter(n -> destination.equals(n.getKeyProperty("destinationName")))
            .findFirst()
            .orElseThrow(() -> new IllegalStateException(
                "Queue MBean not found: " + broker + "/" + destination));
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: ClassicDestinationJmxProbe <brokerName> <queueName>");
        }
        String broker = args[0];
        String destination = args[1];
        // URL must be provided by admin; do not open an insecure JMX connector yourself.
        JMXServiceURL url = new JMXServiceURL(env("JMX_SERVICE_URL"));
        String user = env("JMX_USER");
        String password = env("JMX_PASSWORD");

        // JMXConnector.CREDENTIALS = "jmx.remote.credentials".
        Map<String, ?> credentials = Map.of(
            JMXConnector.CREDENTIALS, new String[] {user, password});

        try (JMXConnector connector =
                 JMXConnectorFactory.connect(url, credentials)) {
            MBeanServerConnection server = connector.getMBeanServerConnection();
            ObjectName queue = queueMBean(server, broker, destination);

            Sample before = read(server, queue);
            Thread.sleep(5_000L);
            Sample after = read(server, queue);

            double seconds = (after.nanos - before.nanos) / 1e9;
            long deltaEnqueued = after.enqueued - before.enqueued;
            long deltaDequeued = after.dequeued - before.dequeued;
            if (deltaEnqueued < 0 || deltaDequeued < 0) {
                System.out.println("COUNTER_RESET_OR_RESTART: rates unavailable");
            } else {
                System.out.printf(
                    "enqueueRate=%.1f msg/s dequeueRate=%.1f msg/s%n",
                    deltaEnqueued / seconds, deltaDequeued / seconds);
            }
            System.out.printf(
                "queue=%s size=%d inFlight=%d consumers=%d "
              + "dispatched=%d expired=%d memory=%d%%%n",
                destination, after.queueSize, after.inFlight, after.consumers,
                after.dispatched, after.expired, after.memoryPercent);
        }
    }
}
```

**Example of running against an environment with an existing secure JMX endpoint:**

```text
JMX_SERVICE_URL=service:jmx:rmi:///jndi/rmi://127.0.0.1:1099/jmxrmi
JMX_USER=<monitor-user>
JMX_PASSWORD=<secret-from-secure-environment>

java ClassicDestinationJmxProbe classic-monitor-lab lab.monitor.orders
```

The values above are **illustrative format examples only**, not live endpoints, and **not instructions to enable unencrypted JMX**. The RMI URL may differ when using TLS/tunnels and your operations team's JMX/JVM configuration. Never store passwords in source code, output, or shell history. Manage secrets in the process/container runtime.

**What this program guarantees:** it queries the MBean for the exact broker/queue, reads attributes only, and computes rates when neither counter decreases. **What it does not guarantee:** if the broker restarts very quickly between two samples and a counter happens to climb past the previous value, checking only for a negative delta is insufficient to detect the restart; a production exporter should track **broker lifecycle/uptime/connection resets**, label epochs, and discard discontinuous samples.

**Other limitations:** `queryNames` can be expensive if the broker has hundreds of thousands of dynamic destinations; cache ObjectNames in a controlled manner and refresh upon broker restart. A snapshot calling multiple `getAttribute` invocations is **not strictly atomic** because the queue continues changing during the reads. Therefore, do not use the output as a financial ledger or proof of exactly-once delivery.

## 7. Jolokia: reading JMX over HTTP without confusing it with JMS REST

Some Classic distributions expose **Jolokia** at a common path:

```text
http://127.0.0.1:8161/api/jolokia/
```

This is a **management** REST interface to access MBeans; it is **different** from message send/receive APIs like `/api/message`. Even over HTTP, Jolokia can execute **management operations**, including dangerous ones if permissions are overly broad. Use it only over internal networks with authentication and operation-restricting policies.

Example **read-only GET** for queue `lab.monitor.orders` on the lab broker:

```bash
# --netrc requires an operator-managed credentials file
# with strict file permissions; do not put passwords directly on the command line.
curl --fail --silent --show-error --netrc \
  -H 'Origin: http://127.0.0.1:8161' \
  'http://127.0.0.1:8161/api/jolokia/read/org.apache.activemq:type=Broker,brokerName=classic-monitor-lab,destinationType=Queue,destinationName=lab.monitor.orders/QueueSize'
```

**Inspecting the JSON output:** the `value` field contains the measurement on a successful response; Jolokia's `status` code must indicate success (typically 200). If the server returns 401/403 or the CORS/Origin policy rejects the request, **do not disable authentication/CORS** just to make the test pass: fix the account, trusted origin, or allowed proxy configuration. The path/context may differ across versions/distributions.

When building an exporter, prioritize **controlled reads**, limit scrape frequency, and exclude message payloads from metrics. Never create metric labels with `eventId`, `JMSMessageID`, or payload values: cardinality will explode and data may leak.

## 8. Lab queue practice: observing three states via Console and JMX

Use queue **`lab.monitor.orders`**, not a business queue. Create the queue according to your lab environment's Classic provisioning and ensure the broker has `useJmx=true`, a running Web Console, and a user with sufficient permissions on **this specific lab queue**.

### 8.1. Code to send a batch of 10 persistent messages

Dependency for a Classic 6.x/Jakarta JMS application (placed in a Java 17 Maven project):

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>6.4.0</version>
</dependency>
```

`ClassicMonitoringSeed.java`:

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import org.apache.activemq.ActiveMQConnectionFactory;

import java.util.UUID;

public final class ClassicMonitoringSeed {
    private static String env(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return value;
    }

    public static void main(String[] args) {
        String runId = "mon-" + UUID.randomUUID();
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(env("BROKER_URL"));

        try (JMSContext tx = factory.createContext(
                env("BROKER_USER"),
                env("BROKER_PASSWORD"),
                JMSContext.SESSION_TRANSACTED)) {
            Queue queue = tx.createQueue("lab.monitor.orders");
            for (int i = 1; i <= 10; i++) {
                tx.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .setProperty("runId", runId)
                    .setProperty("seq", i)
                    .send(queue, "ORDER-" + i);
            }
            tx.commit();
            System.out.println("SEED_COMMIT_CONFIRMED runId=" + runId);
        }
    }
}
```

Do not run competing seed/consumer processes concurrently when you want to capture accurate snapshots. In production code, you normally reuse a producer inside a loop; the lab keeps the code simple and sends only 10 messages. `createQueue(...)` creates a **client-side destination handle** and does not guarantee that the broker queue is provisioned under every security configuration.

### 8.2. Measuring at three checkpoints

| Checkpoint | Action | Expected observation |
|---|---|---|
| **T0** | No consumers, lab queue empty | `QueueSize≈0`, `ConsumerCount=0` |
| **T1** | Run `ClassicMonitoringSeed`, commit succeeds | `QueueSize` increases by about 10; `EnqueueCount` increases by 10 in the period |
| **T2** | Start a transacted consumer, receive 1 message but **do not commit yet** | `InFlightCount` increases; `QueueSize` still counts the unACKed message |
| **T3** | Consumer commits/ACKs 1 message | `DequeueCount` increases by 1; `InFlightCount` decreases; `QueueSize` decreases accordingly |

Example transacted consumer holding exactly one message for observation:

```java
try (JMSContext tx = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {
    jakarta.jms.Message msg = tx.createConsumer(
        tx.createQueue("lab.monitor.orders")).receive(5_000L);
    if (msg == null) {
        throw new IllegalStateException("Queue lab has no message");
    }

    // In the lab terminal, pause processing for a few seconds to capture JMX InFlightCount.
    Thread.sleep(8_000L);
    tx.commit();
}
```

This snippet must be placed inside a method where `factory`, `user`, and `password` are already declared; it is not a standalone Java file. When testing on a broker with prefetch where the client already holds multiple messages, `InFlightCount` may be **greater than 1** even though Java only called `receive()` once; to keep the in-flight test close to one message, reduce the Classic consumer prefetch via client policy or isolate a single message.

**Observed metric patterns are trends, not absolute assertions.** After a stop/restart, periodic counters may reset, so compare before/after deltas within the **same broker lifecycle**. A browse or console view may capture numbers right as a scheduler/consumer modifies them.

### 8.3. Redelivery test without creating new business events

Have a transacted consumer `receive` one message and then `rollback()`, and observe:

- `DispatchCount` can increase as the broker redelivers the **same message**.
- `InFlightCount` increases/decreases across phases.
- `DequeueCount` does not increase simply because `receive` was called.
- `QueueSize` still reflects the unACKed portion, unless the message expires or moves to DLQ per policy.

Conclusion: if `DispatchCount > EnqueueCount` in a measurement interval, this **can happen due to redelivery** and does not necessarily mean the producer sent duplicates. To verify business duplicates, inspect `eventId` and the consumer ledger rather than treating dispatch count as event count.

## 9. Dashboards, alerts, and per-destination troubleshooting

A minimal dashboard for a critical queue should include:

| Panel | Metrics | Goal |
|---|---|---|
| Backlog | `QueueSize` and 5–15 min growth rate | Detect sustained accumulation |
| Ingest/Drain | Enqueue/dequeue msg/s | Show how much faster ingress is than processing |
| Delivery/ACK | `DispatchCount` rate, `InFlightCount` | Spot stuck/rolling-back consumers |
| Consumer health | `ConsumerCount` + app errors | Detect queues with no active consumers |
| TTL/errors | `ExpiredCount` rate and DLQ queue size | Spot expirations or poison messages |
| Capacity | Destination `MemoryPercentUsage`, broker `StorePercentUsage`/`TempPercentUsage` | Forecast flow control and storage exhaustion |
| End-to-end | Publish-to-business-commit latency, oldest event age if instrumented | Ensure real SLO compliance, not just broker health |

**Recommended conditional alerts** (must be tuned to your baseline):

1. `ConsumerCount=0` continuously for several minutes **while QueueSize is rising**.
2. `enqueueRate > dequeueRate` for a sustained window and projected backlog exceeds processing SLO.
3. `InFlightCount` abnormally high while `DequeueCount` is nearly flat.
4. `ExpiredCount` rising on a queue that should not experience expired messages.
5. Broker store/temp usage approaching configured thresholds; detect before producers get blocked.

Do not fire alerts on a transient `QueueSize` number. For batch or cron queues, wait according to the operational window; for real-time queues, use stricter thresholds. With HA failover, dashboards must switch the scrape source to the new active broker and mark **counter discontinuities/resets**.

### 9.1. MBean cardinality and monitoring overhead

When a system creates many dynamic destinations, connections, and consumers, registering every MBean can increase overhead. Classic provides `suppressMBean` to skip registering certain endpoint groups, but **if suppression is too broad, dashboards will not find the MBeans they need to read**.

Example configuration fragment **to use only after evaluating MBean requirements**:

```xml
<managementContext>
    <managementContext createConnector="false"
        suppressMBean="endpoint=dynamicProducer,endpoint=Consumer,connectionName=*"/>
</managementContext>
```

This fragment replaces the existing `managementContext` element rather than inserting a duplicate element. Meaning: it saves part of the MBean registration overhead for connections/dynamic producers/consumers; the trade-off is **losing full per-consumer/connection data** for tracing. Use it only once you have verified that queue/broker MBeans still meet monitoring goals.

### 9.2. Short troubleshooting decision tree

```text
Is QueueSize increasing?
  ├── No: Is the SLO still breached? -> check business consumer/DB/API and Topic subscribers
  └── Yes
       ├── ConsumerCount = 0?
       │    └── check connections, listener startup, auth, deployment
       └── ConsumerCount > 0
            ├── InFlightCount high, Dequeue low?
            │    └── check transactions, ACKs, prefetch, hung workers
            └── InFlightCount low
                 ├── enqueue rising? -> insufficient capacity/consumers or selector mismatch
                 └── memory/store high? -> flow control, disk, paging/store
```

If JMX cannot see the destination at all:

- Verify the exact `brokerName`, domain `org.apache.activemq`, `destinationType`, and physical name; the broker may not have created the destination yet.
- Check `useJmx`, `managementContext`, suppression settings, and exporter permissions.
- Check lifecycle: failover can make old MBeans disappear; re-query the active broker.
- If the Web Console shows the queue but remote JMX is unreachable, distinguish **connector/RMI/auth/firewall** errors from broker failures; **do not** disable security just to connect.

## 10. Acceptance checklist

- [ ] Distinguish Web Console (HTTP/Jetty), JMS transport, and JMX; verify you are looking at the right broker/environment.
- [ ] JMX is enabled on the broker without exposing the remote connector publicly; authentication/TLS/roles are controlled.
- [ ] Know queue/topic ObjectNames; can read `QueueSize`, `EnqueueCount`, `DequeueCount`, `InFlightCount`, `ConsumerCount`.
- [ ] Understand that `QueueSize` is the unACKed count **which may include in-flight messages**, and do not add `InFlightCount` when reporting outstanding work.
- [ ] Counters are sampled at **two points within the same broker uptime**, with no false negative rates after restarts/resets.
- [ ] For Topics, check **subscription-level backlog** instead of using a single queue metric for all subscribers.
- [ ] Web Console/Browse/Jolokia perform read-only actions per authorization; no Purge/Reset/Move outside playbooks.
- [ ] Lab queue tested: seeded 10 persistent messages, observed in-flight before commit, measured dequeue after ACK, and distinguished redelivery from producer duplicates.
- [ ] Dashboard includes backlog/rates/in-flight/consumers/expired/capacity, tied to business processing SLOs and DLQs.
- [ ] Procedure exists for handling JMX disconnects, suppression, and failover without assuming destinations/messages vanished.

**Conclusion:** The Web Console helps with rapid investigation but carries sensitive administrative privileges; JMX enables reading **per-destination MBeans** and computing rates over time. To monitor Classic properly, combine **`QueueSize` (unACKed), `InFlightCount` (dispatched), `EnqueueCount`/`DequeueCount` (periodic counters), consumer count, and broker resources**. These metrics describe **broker state** and do not replace verifying business side effects or event ledgers.

## Official Documentation

1. [ActiveMQ Classic — Web Console](https://activemq.apache.org/components/classic/documentation/web-console): URL, UI, Jetty, and Web Console security.
2. [ActiveMQ Classic — Monitoring ActiveMQ](https://activemq.apache.org/components/classic/documentation/monitoring-activemq-classic): Web Console and JMX.
3. [ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): `useJmx`, `managementContext`, MBeans, remote JMX, and `suppressMBean`.
4. [ActiveMQ Classic — How Do I Find the Size of a Queue?](https://activemq.apache.org/components/classic/documentation/how-do-i-find-the-size-of-a-queue): `QueueSize`, `EnqueueCount`, `DequeueCount`, `DispatchCount`, `InFlightCount`, and `ExpiredCount`.
5. [ActiveMQ Classic — DestinationViewMBean API](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/jmx/DestinationViewMBean.html): destination attributes and operations.
6. [ActiveMQ Classic — REST/Jolokia Management](https://activemq.apache.org/components/classic/documentation/rest): REST management API, paths, and security policy.
7. [ActiveMQ Classic — Slow Consumer Handling](https://activemq.apache.org/components/classic/documentation/slow-consumer-handling): subscription metrics and slow consumer mechanisms.
