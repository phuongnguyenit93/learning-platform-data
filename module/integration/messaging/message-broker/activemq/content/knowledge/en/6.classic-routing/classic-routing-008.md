# Cleaning up inactive destinations and avoiding accidental data loss

> **Chapter:** Classic Routing  
> **Scope:** Apache ActiveMQ **Classic** (do not use Artemis configurations). This lesson focuses on queue/topic lifecycles, inactive destination deletion policies, JMX administrative operations, and protecting pending messages. Java examples use ActiveMQ Classic 6.4.x, JDK 17, and the `jakarta.jms` namespace; on Classic 5.x, select the matching JMS client/namespace.

## 1. Problem: the broker has thousands of destinations—how many can safely be removed?

Classic can create destinations whenever producers or consumers access new names. If applications name queues per job, request, tenant, or deployment version, over months the broker can accumulate many unused queues. A large destination count increases MBean management overhead, advisories, statistics, memory usage, and operational friction.

For example, an application previously created `lab.ephemeral.export-2026-10-01` and changed the name on every run. The old queue may be empty, have no consumers, and be safe to delete. However, `invoice.processing` might **have no consumers at midnight** while still holding invoices waiting to be processed the next morning. If an administrator deletes it merely because no consumer is connected, data can be lost.

The goal of cleanup is to **reduce abandoned destinations without losing business data**. Three questions must be separated:

1. Is the destination currently empty with no consumers at measurement time?
2. Does the destination still belong to a business flow that must be preserved in the future?
3. Once confirmed obsolete, should the broker garbage-collect it automatically, should it be deleted manually, or should the application be fixed so it stops generating stray names?

A point-in-time measurement **is not enough** to answer the second question.

## 2. Precisely distinguishing “cleanup” operations

| Operation | Affected target | Impact on data | When appropriate |
|---|---|---|---|
| **Read-only monitoring** via JMX/Web Console | Statistics, queue/topic inventory | Deletes no messages | First step for every decision |
| **Auto-GC inactive destinations** | Destinations matching `destinationPolicy` after idle period | Broker removes destination when inactive criteria are met; not a data archival tool | Short-lived dynamic queues with clear naming conventions |
| **`QueueViewMBean.purge()`** | Messages inside a **queue** | **Deletes messages in the queue**, keeps the destination | Only when business explicitly approves discarding the backlog |
| **`BrokerViewMBean.removeQueue(name)`** | The queue itself | Risks **deleting unprocessed messages**; never treat as harmless | Retired queues already verified and producer-isolated |
| **`BrokerViewMBean.removeTopic(name)`** | The topic itself | Can disrupt active/retained topic subscriptions and data | Only after thoroughly evaluating subscribers and retention |
| **Delete durable subscription** | Subscriber delivery registration state | Can discard backlog retained specifically for an offline subscriber | Separate workflow requiring owner approval |
| **Delete data directory/KahaDB** | Entire broker data store | **Wipes wide-ranging data**, including messages and metadata | Not a destination cleanup method; never use routinely |

In Apache documentation, the word *purge* occasionally appears in the configuration name `schedulePeriodForDestinationPurge`, yet that setting **schedules checks and garbage collection of inactive destinations**. It is completely different from `QueueViewMBean.purge()`, which deletes messages sitting inside a queue. Keep these two mechanisms clearly separated in runbooks.

## 3. What does “Inactive” mean to Classic?

Per ActiveMQ Classic's **Delete Inactive Destinations** documentation, a destination is considered inactive when **it has no pending messages and no connected consumers for a configured duration**. By default, Classic **does not auto-scan** because `schedulePeriodForDestinationPurge="0"` and `gcInactiveDestinations="false"`.

That criterion is an internal broker rule for reclaiming resources; it **does not prove a queue has reached the end of its business lifecycle**.

| Observed signal | Meaning | Why it is insufficient to authorize deletion |
|---|---|---|
| `QueueSize = 0` | No messages currently pending at poll time | Messages may still be in-flight or arrive in the next batch |
| `ConsumerCount = 0` | No consumers currently connected | Consumers may run on a schedule or be temporarily down |
| `InFlightCount = 0` | No dispatched messages awaiting completion | New messages can still arrive mid-operation |
| `ProducerCount = 0` | No active producer currently registered on the broker | Producers may connect briefly and disconnect; inspect traffic over time |
| `EnqueueCount`, `DequeueCount` unchanged | No activity between two metric snapshots | Counters can reset on restart or manual reset |
| No logs during observation window | No activity seen in the inspected log source | Log level, retention, or monitoring coverage may be incomplete |
| No consumers on one broker | That specific broker has no direct consumers | Network connectors may route traffic across brokers; check full topology |

For queues, monitor `QueueSize`, `InFlightCount`, `ConsumerCount`, `ProducerCount`, and **deltas** in enqueue/dequeue over a window covering business cycles, such as several batch runs. Metrics only **nominate** a queue for cleanup; they are not an order to delete.

### Categories to exclude from automatic deletion

- Primary business queues, queues used by weekly/monthly batches, or queues whose consumers are intentionally paused.
- `ActiveMQ.DLQ` and dedicated DLQs: error backlogs may be forensic evidence or data requiring replay.
- `Consumer.<group>.VirtualTopic.<name>` queues: an offline consumer group can still be valid; check Virtual Topic flows and consumption contracts.
- Topics with offline **durable subscribers**: `ConsumerCount = 0` does not mean no messages are being retained for subscribers.
- Advisory/temporary destinations (`ActiveMQ.Advisory.*`, `TemporaryQueue`, `TemporaryTopic`), internal bridges, or network connector queues: these have their own lifecycles and should not be swept by a generic business rule.
- Destinations used for scheduled/delayed messages, pending transactions, or applications not yet confirmed decommissioned.

**Specifically for durable topics:** backlogs may live in subscription state and cannot be inferred from a topic `QueueSize` metric alone. ActiveMQ Classic has a **separate** setting to expire offline durable subscribers (`offlineDurableSubscriberTimeout`); that is a data-retention decision and must not be enabled merely to tidy up the destination list.

## 4. Inventory before deletion: take two snapshots and verify ownership

Start with **a dedicated namespace for temporary queues**, such as `lab.ephemeral.>` (`>` is the ActiveMQ wildcard matching remaining name levels). Avoid scanning with the intent to delete all destinations matching `>` right away.

**Fields to capture in an assessment record:**

| Evidence group | Fields to record | How to collect |
|---|---|---|
| Identity | Broker name, environment, exact queue/topic, namespace, owner | JMX, app config, operational docs |
| Backlog | `QueueSize`, `InFlightCount`, related DLQ | `QueueViewMBean`, Web Console, monitoring |
| Connections | `ConsumerCount`, `ProducerCount`, network consumers | JMX and network topology info |
| Activity | `EnqueueCount`, `DequeueCount` at T0 and T1, last producer/consumer time | Time-series monitoring; never rely on a single counter |
| Retention | TTL, durable subscriptions, retry policy, batch schedule | Application owner and broker config |
| Decision | KEEP / CANDIDATE / BLOCKED / APPROVED | Review by data-flow owner |

Example assessment on three queues:

| Destination | Observation | Decision |
|---|---|---|
| `lab.ephemeral.report-42` | No messages, no in-flight/consumers; zero enqueues across several cycles, job ended | **CANDIDATE**, continue verification and await sign-off |
| `billing.invoice` | `QueueSize=0`, `ConsumerCount=0` at 02:00; batch runs at 07:00 | **KEEP** |
| `ActiveMQ.DLQ` | `ConsumerCount=0`, contains failed messages | **BLOCKED**, investigate DLQ separately |

A good “cleanup candidate” list **never** contains passwords, invoice contents, or business payloads. Store structural metadata and counters; export actual messages only if preservation is required and properly authorized.

## 5. Reading statistics safely via JMX

Classic registers MBeans under the `org.apache.activemq` domain (unless `jmxDomainName` is customized). A queue MBean follows the form:

```text
org.apache.activemq:type=Broker,brokerName=<broker>,
  destinationType=Queue,destinationName=<exact-queue-name>
```

In **JConsole** or an authenticated internal JMX tool, navigate to broker → Queue destination and inspect `QueueSize`, `ConsumerCount`, `InFlightCount`, `EnqueueCount`, and `DequeueCount`. Only read attributes during inventory; **do not click `purge`, `removeQueue`, or `resetStatistics`** because those mutate state.

**Administrative access:** remote JMX is often disabled by default in Classic for security. Expose it only over authenticated, network-protected admin channels (localhost/SSH tunnel or controlled TLS); never expose public JMX ports just to run a lab.

### Java/JMX: read-only program to list queues under a prefix

Example using Java 17, **requiring no ActiveMQ libraries** since it uses JDK built-in JMX APIs. The program contains no deletion methods; it only queries queue MBeans and prints stats.

**`DestinationAudit.java`**

```java
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

public final class DestinationAudit {
    private static long number(MBeanServerConnection mbs,
                               ObjectName name, String attribute) throws Exception {
        return ((Number) mbs.getAttribute(name, attribute)).longValue();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2 || !args[1].startsWith("lab.ephemeral.")) {
            throw new IllegalArgumentException(
                "Usage: java DestinationAudit.java <JMX_URL> lab.ephemeral.");
        }

        String prefix = args[1];
        Map<String, Object> env = new HashMap<>();
        String user = System.getenv("JMX_USER");
        String pass = System.getenv("JMX_PASSWORD");
        if (user != null && pass != null) {
            env.put(JMXConnector.CREDENTIALS, new String[]{user, pass});
        }

        JMXServiceURL url = new JMXServiceURL(args[0]);
        try (JMXConnector connector = JMXConnectorFactory.connect(url, env)) {
            MBeanServerConnection mbs = connector.getMBeanServerConnection();
            ObjectName pattern = new ObjectName(
                "org.apache.activemq:type=Broker,brokerName=*," +
                "destinationType=Queue,destinationName=*,*");
            Set<ObjectName> names = mbs.queryNames(pattern, null);

            System.out.println(
                "Queue | Pending | InFlight | Consumers | Producers | Enqueued | Dequeued");
            for (ObjectName name : names) {
                String queue = name.getKeyProperty("destinationName");
                if (queue == null || !queue.startsWith(prefix)) {
                    continue;
                }
                System.out.printf("%s | %d | %d | %d | %d | %d | %d%n",
                    queue,
                    number(mbs, name, "QueueSize"),
                    number(mbs, name, "InFlightCount"),
                    number(mbs, name, "ConsumerCount"),
                    number(mbs, name, "ProducerCount"),
                    number(mbs, name, "EnqueueCount"),
                    number(mbs, name, "DequeueCount"));
            }
        }
    }
}
```

**Run once a securely configured JMX endpoint is available:**

```bash
java DestinationAudit.java \
  'service:jmx:rmi:///jndi/rmi://127.0.0.1:1099/jmxrmi' \
  lab.ephemeral.
```

The URL and port `1099` here are examples, **not a guarantee that remote JMX is enabled on your broker**. When authentication is enabled, supply `JMX_USER`/`JMX_PASSWORD` through a local secret mechanism, never hardcode passwords into commands or Git. In multi-broker setups, query each broker individually with timestamps; never infer cluster-wide state from one node.

The program gives a **point-in-time snapshot**. Capture at least two runs T0/T1 spanning the business cycle; cross-check batch schedules, logs, and the application creating destinations. Never auto-label a queue “safe to delete” from a single all-zeros row.

### Java/JMS: browsing headers before deciding

If JMX confirms a queue **already exists**, you can use JMS `QueueBrowser` to inspect a sample of pending messages without consuming or acking them. This sample uses Classic 6.4.x:

**Maven dependency (inside `<dependencies>` of `pom.xml`):**

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>6.4.0</version>
</dependency>
```

**`QueuePeek.java`:**

```java
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import org.apache.activemq.ActiveMQConnectionFactory;

import java.util.Enumeration;

public class QueuePeek {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 || !args[0].startsWith("lab.ephemeral.")) {
            throw new IllegalArgumentException("Queue name must start with lab.ephemeral.");
        }

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalArgumentException("Missing broker credentials");
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
        try (JMSContext context = factory.createContext(user, password)) {
            Queue queue = context.createQueue(args[0]);
            QueueBrowser browser = context.createBrowser(queue);
            try {
                Enumeration<?> items = browser.getEnumeration();
                int seen = 0;
                while (items.hasMoreElements() && seen < 20) {
                    Message m = (Message) items.nextElement();
                    System.out.println("JMSMessageID=" + m.getJMSMessageID()
                        + " JMSTimestamp=" + m.getJMSTimestamp());
                    seen++;
                }
                System.out.println("Browsed at most 20 pending messages.");
            } finally {
                browser.close();
            }
        }
    }
}
```

`QueueBrowser` does not consume/ack messages, yet it is **not a consistent snapshot** and does not guarantee showing the entire queue or in-flight messages. Opening a browser on a non-existent name can cause Classic to **create a new destination**, so always verify the name via JMX first. Use an account with minimal required permissions and avoid printing message bodies containing sensitive data. On Classic 5.x, use the matching `javax.jms` client version or compatible Jakarta transition client; never blindly copy 6.x dependencies into a 5.x app.

## 6. Auto-collecting inactive destinations by prefix

GC requires **two settings active together**:

1. `schedulePeriodForDestinationPurge` on the broker element must be greater than 0, in **milliseconds**.
2. `gcInactiveDestinations="true"` on the matching `policyEntry`; also set `inactiveTimeoutBeforeGC` (or the older spelling `inactiveTimoutBeforeGC` if required by your version).

**Modern Classic example**, configuring **a dedicated, approved temporary-queue namespace**, not enabled for all queues:

```xml
<!-- Snippet showing only the modified parts of a full activemq.xml. -->
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-lab"
        schedulePeriodForDestinationPurge="60000">

  <destinationPolicy>
    <policyMap>
      <policyEntries>
        <policyEntry
            queue="lab.ephemeral.>"
            gcInactiveDestinations="true"
            inactiveTimeoutBeforeGC="86400000"/>
      </policyEntries>
    </policyMap>
  </destinationPolicy>

</broker>
```

In this example:

- Every **60,000 ms (1 minute)** the broker scans for inactive destinations.
- Only queues matching `lab.ephemeral.>` are considered for GC.
- `86,400,000 ms` corresponds to **24 hours inactive**; this is an example value, not a fixed production recommendation.
- An eligible queue can be collected **on the next sweep afterward**, not necessarily at the exact 24-hour mark.

The snippet above illustrates structure only. In real Classic configs, **add the attribute to the existing `<broker>` element and add the `policyEntry` inside the existing `<policyEntries>`**, rather than creating duplicate broker or destinationPolicy elements. A specific `policyEntry` can be chosen **instead of** a broad wildcard policy; check prior `deadLetterStrategy`, `memoryLimit`, `producerFlowControl`, and limit settings so you do not inadvertently alter routing/policy behavior.

### Attribute spelling across versions

Older Classic documentation includes examples with `inactiveTimoutBeforeGC` (*missing the `e`* in “Timeout”), while newer APIs/schemas use the corrected `inactiveTimeoutBeforeGC`; both spellings appear in version-specific docs. **Check the XSD and docs for your exact running Classic version**, test broker startup in staging, and inspect validation logs. Do not rely on default timeouts since different versions document different defaults; set an explicit reviewed value.

### Why not use `queue=">"`?

`queue=">"` matches all queues broadly, including business queues, retry queues, queues for scheduled consumers, and potentially DLQs. GC can delete a destination when it happens to be empty with no consumers, without **knowing** a business contract requires keeping that name. Therefore:

- Enable only for prefixes explicitly designed as ephemeral; enforce consistent naming in producer apps.
- Never apply to Virtual Topic consumer queues, DLQs, or long-interval batch queues.
- Never enable `gcWithNetworkConsumers` to force-clean queues in network-consumer topologies without simulating and verifying bridge behavior.
- Watch for log entries along the lines of `Inactive for longer than ... - removing`, and cross-check MBean lists before/after; the log confirms the broker removed the destination, not that removal was business-safe.

If producers keep using old names, Classic can **recreate the destination** after GC. The root fix is correcting application naming/lifecycle, not merely shortening timeouts.

## 7. Manual cleanup: double-checking before mutating state

When a destination lies outside auto-GC prefixes or requires one-off handling, follow an auditable workflow.

### Phase A — Proposal and isolation

1. Record **exact** `brokerName`, `destinationType`, and `destinationName`; confirm you are connected to the right environment. Never pass wildcards to delete calls.
2. Identify the owner, purpose, and send/receive schedule; obtain retirement sign-off. Check older app versions, batch schedulers, network connectors, durable subscriptions, and Virtual Topic rules.
3. Capture T0/T1 metrics: `QueueSize`, `InFlightCount`, consumers/producers, enqueue/dequeue counts, and logs. If unprocessed messages remain, halt deletion; process/replay/archive per business decision first.
4. **Block producers from sending to the old name** and prevent queue auto-recreation (via app changes, broker permissions, or controlled rollout). Let active transactions/in-flight work finish; re-verify after isolation.
5. Record the ticket, approver, maintenance window, rollback plan, and pre-change evidence. If data retention is needed, take a **consistent broker-supported backup/snapshot**; never arbitrarily copy a live KahaDB directory while writes occur.

If you cannot close the race window between “queue is empty” and “delete”, **do not perform manual deletion**. A producer can insert a new message right after you read the counters.

### Phase B — Targeted deletion, verification, and follow-up

1. Using authenticated internal JConsole/Web Console with proper privileges, navigate to the exact broker MBean. Invoke **`BrokerViewMBean.removeQueue(String)`** passing **one exact approved queue name**, or `removeTopic(String)` only after separately assessing subscribers.
2. Immediately before clicking execute, re-read queue size, in-flight count, and all safeguards; if conditions changed, **abort**.
3. Afterward, confirm the destination MBean disappeared, other queues and DLQs remain intact, and logs show no unexpected errors. Watch to verify old producers do not recreate the queue.
4. Reconcile metrics and attach operational logs to the ticket. If data loss is detected, halt any further batch cleanup and execute recovery from trusted backups per runbook.

**JMX call to understand clearly (never put inside the inventory script):**

```java
// Illustrative code for a CONFIRMED change on the right broker.
// mbs is an MBeanServerConnection with admin privileges.
// brokerName matches the actual broker ObjectName.
ObjectName broker = new ObjectName(
    "org.apache.activemq:type=Broker,brokerName=classic-lab");

String approvedQueue = "lab.ephemeral.report-42";
mbs.invoke(
    broker,
    "removeQueue",
    new Object[]{approvedQueue},
    new String[]{String.class.getName()});
```

This snippet is an API example for one concrete queue, **not a finished automation tool**. Before building an operational tool, require default dry-run mode, allowlists/prefixes, immediate pre-operation JMX re-checks, exact broker/destination confirmation, authorization, audit logging, and rate limits. **Never** merge delete calls into the read-only scanner in section 5.

### Why `purge()` is wrong for cleaning up “stray queues”

`QueueViewMBean.purge()` discards messages inside a queue while **leaving the queue intact**. It is used when the approved goal is dropping a backlog, not shrinking the destination inventory. After a purge, “the queue still exists” does not mean data is safe. Similarly, `activemq-admin purge` in the CLI operates on messages; the word “purge” is not synonymous with destination GC.

## 8. Integration test: proving GC does not lose backlogs

Test on a **dedicated lab Classic broker** using prefix `lab.ephemeral.`, never production or live-data queues. The test uses three queues:

- `lab.ephemeral.empty-1`: created with no messages or consumers.
- `lab.ephemeral.with-message-1`: holds one **unconsumed persistent** message.
- `billing.keep`: empty with no consumers, yet **outside** the GC policy scope.

In the lab, temporarily set `schedulePeriodForDestinationPurge="1000"` and `inactiveTimeoutBeforeGC="5000"` (1-second sweep, 5-second idle) to observe quickly; never use these timeouts in production.

### Setting up state with Java/JMS

With the Classic 6.4.x Maven dependency from section 5, a test app can touch these destinations using:

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import org.apache.activemq.ActiveMQConnectionFactory;

public class GcLabProducer {
    public static void main(String[] args) {
        String user = System.getenv("BROKER_USER");
        String pass = System.getenv("BROKER_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalArgumentException("Missing broker credentials");
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
        try (JMSContext ctx = factory.createContext(user, pass)) {
            Queue empty = ctx.createQueue("lab.ephemeral.empty-1");
            Queue withMessage = ctx.createQueue("lab.ephemeral.with-message-1");
            Queue protectedQueue = ctx.createQueue("billing.keep");

            // JMS createQueue creates a client handle; send or browse so the broker
            // actually registers the destination. In practice use a brief consumer
            // or broker admin to create empty queues for GC testing.
            ctx.createProducer().setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(withMessage, "MESSAGE-MUST-SURVIVE");
            // Do not send messages to empty or protectedQueue.
            System.out.println("Handles: " + empty + ", " + protectedQueue);
        }
    }
}
```

**Exact note:** `Session.createQueue` / `JMSContext.createQueue` may create only a *client-side destination object*; it does not force immediate queue creation on the broker. For an objective test, create `lab.ephemeral.empty-1` and `billing.keep` first via broker admin tools or by opening and closing a brief consumer, then verify both queues have JMX MBeans. Never treat two `createQueue` lines as proof the queues appeared on the broker.

### Expected outcomes

| Destination | Prediction after idle window | Evidence |
|---|---|---|
| `lab.ephemeral.empty-1` | GC'd once genuinely created, empty, and no consumers remain | MBean disappears and GC log appears |
| `lab.ephemeral.with-message-1` | **Survives** because a pending message remains | `QueueSize >= 1`, browse shows message ID |
| `billing.keep` | **Survives** because it does not match the GC prefix | MBean remains even though empty |

After the test, consume from `lab.ephemeral.with-message-1` using **a separate properly acknowledged consumer** and verify the text “MESSAGE-MUST-SURVIVE”. Only after that message is processed and the queue remains inactive does it become eligible for GC. If an empty queue gets GC'd and a producer returns later, observe it being recreated under auto-create policy: technically valid, though potentially a lifecycle design flaw.

Run an extra **rollback/acknowledgment** check: while a message is held unacked by a consumer, inspect `InFlightCount` and confirm the queue is not deleted. Never use `purge()` to “clean up the test” while verification messages remain.

## 9. Scenarios prone to accidental deletion in real systems

### 9.1. Infrequently running or unstable consumers

A month-end reporting queue can stay empty with zero consumers for days yet still need its stable address preserved. The queue name is part of the deployment contract; do not feed it to GC merely for passing a technical idle threshold. If a consumer crashed, deleting the queue hides the underlying outage.

### 9.2. Virtual Topics and networks of brokers

With Virtual Topics, `Consumer.*.VirtualTopic.*` queues represent independent consumer groups. One group being temporarily offline does not mean it is retired. With network connectors, producers/consumers may reside on another broker; one node's inactivity does not substitute for verifying topology and delivery contracts. Avoid enabling `gcWithNetworkConsumers` without testing bridge disconnect/reconnect scenarios.

### 9.3. DLQs and retries

Messages in DLQs may need forensic investigation, recovery, or replay. A dead-letter queue that is empty today may still be needed when redelivery policies route errors tomorrow. Never place DLQs in an “auto-delete temporary” namespace, and never purge DLQs just to clear backlog threshold alerts.

### 9.4. Offline durable topic subscribers

A durable subscriber retains rights to future/offline messages per broker policy. Its lifecycle is managed separately from regular queue cleanup. To remove an offline subscriber, verify `clientID`, subscription name, retained message count, and owner approval; `offlineDurableSubscriberTimeout` defaults to no auto-cleanup (`-1`). Enabling that timeout changes data retention policy and must be evaluated independently.

### 9.5. Scheduled messages and in-progress transactions

Scheduled messages or pending transactions may **not appear** in simple pending counts at check time. For apps using `AMQ_SCHEDULED_DELAY` or Classic's scheduler, review jobs and business contracts before deleting target destinations. Never treat `QueueSize=0` as sole proof that no messages will arrive for that destination.

## 10. Runbook and completion criteria

A cleanup record should capture the following fields:

```text
Change ID:
Environment / BrokerName / Broker version:
Destination exact name / type:
Owner / producer app / consumer app:
T0, T1, and observation window:
QueueSize / InFlightCount / ConsumerCount / ProducerCount:
Delta EnqueueCount / DequeueCount:
Network / VirtualTopic / durable subscriber / DLQ check:
Producer application isolated?:
Pending messages processed/safely preserved?:
Action: KEEP / AUTO-GC / REMOVE / BLOCKED:
Approver, timestamp, and related backup:
Before evidence / After evidence:
Did the queue reappear during observation?:
```

**Checklist before marking DONE:**

1. Verified the exact **Classic broker** and concrete queue/topic; did not confuse Classic with Artemis or staging with production.
2. Collected multi-point observations and owner approval; retained all queues with pending/in-flight messages, durable subscribers, DLQs, or unisolated producers.
3. If auto-GC enabled: `schedulePeriodForDestinationPurge > 0`, policy matches only approved prefixes, explicit timeout, staging test PASS, and existing DLQ/security policies intact.
4. If manually removed: targeted one exact name, isolated producers, re-checked immediately beforehand, and recorded ticket/logs/recovery plan.
5. Post-cleanup: MBean list matches expectations, zero data loss, unrelated queues unaffected; monitoring continues watching for destination recreation, backlogs, and consumption errors.

If queue counts keep rising despite GC running, inspect **naming rules, per-request queue creation, and application lifecycles**. Garbage collection only treats the symptom; fixing where new destinations originate matters more than deleting faster.

## References

1. Apache ActiveMQ Classic — [Delete Inactive Destinations](https://activemq.apache.org/components/classic/documentation/delete-inactive-destinations): inactive definition, scheduler, policy, and GC logs.
2. Apache ActiveMQ Classic — [Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): `gcInactiveDestinations` and policy attributes.
3. Apache ActiveMQ Classic — [JMX](https://activemq.apache.org/components/classic/documentation/jmx): MBeans, counters, operations, and JMX security.
4. Apache ActiveMQ Classic — [How do I purge a queue?](https://activemq.apache.org/components/classic/documentation/how-do-i-purge-a-queue): distinguishing message purging from destination deletion.
5. Apache ActiveMQ Classic — [How do I delete a destination?](https://activemq.apache.org/components/classic/documentation/how-do-i-delete-a-destination): `removeQueue` and `removeTopic`.
6. Apache ActiveMQ Classic — [Manage Durable Subscribers](https://activemq.apache.org/components/classic/documentation/manage-durable-subscribers): offline subscriber data and timeouts.
7. Apache ActiveMQ Classic — [Advisory Messages](https://activemq.apache.org/components/classic/documentation/advisory-message): advisory topics, lifecycle notifications, and network broker notes.
8. Apache ActiveMQ Classic — [Jakarta Messaging 3.1/JMS 2.0 Support](https://activemq.apache.org/components/classic/documentation/jms2): selecting client namespaces for Classic 5.x vs 6.x.
