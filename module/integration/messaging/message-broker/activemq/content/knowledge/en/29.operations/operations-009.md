# Managing Destinations, Orphaned Subscriptions, and Retention Policies

> **Chapter:** Operations  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring ActiveMQ Classic and Artemis in asynchronous communication using queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Focus:** Managing the lifecycle of addresses, queues, topics, and durable subscriptions; identifying genuinely orphaned subscriptions; configuring retention for normal, expired, and failed messages; retiring destinations safely without deleting active backlogs or dropping events still used by the business.

## 1. Destinations Have a Lifecycle, Not Just a Name

A long-running broker accumulates destinations auto-created by applications, left behind by older versions, offline durable subscribers, retry/DLQ queues, and expired messages. Without an inventory and lifecycle policy, these resources keep holding storage, metadata, journal records, and messages with no responsible consumer.

Before cleaning up, distinguish these concepts:

| Resource | Meaning | What Must Be Managed |
| --- | --- | --- |
| **Address** (Artemis) | Endpoint receiving messages and applying routing; can bind multiple queues | Routing type, owner, auto-create, auto-delete |
| **Queue** | Holds messages and distributes them to consumers | Backlog, consumers, scheduled/delivering, retention, delete permissions |
| **Topic** (JMS) | Publish/subscribe model; maps to a MULTICAST address in Artemis | Subscribers, durable subscriptions, and corresponding queue lifecycles |
| **Durable subscription** | Named topic subscription where the broker retains messages while the subscriber is offline | Client ID, subscription name, last activity, backlog, and lifetime limit |
| **Expiry destination** | Receives expired TTL messages for inspection or audit | Separate retention, access control, and cleanup procedure |
| **Dead-letter destination (DLQ/DLA)** | Holds messages exceeding failed delivery thresholds | Investigation, replay, retention, and poison message handling |

**An address is not a queue.** One Artemis address can bind multiple queues; deleting one queue does not necessarily delete the address, whereas deleting an address can affect every queue bound to it. In Classic, queues and topics are managed directly as destinations.

```mermaid
flowchart TB
    A["Address / JMS Topic"] --> Q1["Queue / Subscription A"]
    A --> Q2["Queue / Subscription B"]
    A --> Q3["Queue / Subscription C"]
    Q1 --> C1["Consumer A"]
    Q2 --> C2["Consumer B"]
    Q3 -. "Subscriber offline" .-> O["Durable subscription\nbacklog retained"]
    Q1 -. "TTL reached" .-> E["Expiry address / queue"]
    Q1 -. "Delivery attempts exceeded" .-> D["Dead-letter address / queue"]
```

A resource with zero consumers is not automatically orphaned. Durable subscriptions are designed to outlive offline periods. Deleting solely based on `consumer count == 0` can wipe backlogs a subscriber expects upon returning.

## 2. Build an Inventory Before Deleting

### 2.1. Required Details for Each Destination

Minimum inventory fields:

| Field | Example | Purpose |
| --- | --- | --- |
| Broker/cluster | `broker-orders-prod` | Identify where the resource lives |
| Resource type | Address, queue, topic subscription, DLQ | Choose the right API and lifecycle |
| Full name | `orders.created`, `billing-v2` | Avoid confusing similar names |
| Owner/service | `order-service`, `billing-worker` | Identify the responsible team |
| Environment | `dev`, `staging`, `prod` | Avoid acting on the wrong environment |
| Routing | ANYCAST, MULTICAST | Understand message distribution |
| Durable/temporary | Durable queue, temporary queue | Gauge persistence across restarts |
| Consumers | 0, 1, 8 | Spot active subscribers |
| Message count | 0, 12,450 | Check if backlog remains |
| Delivering/scheduled | 3 / 20 | Detect in-flight or scheduled messages |
| Last producer/consumer activity | Timestamp | Spot unused resources |
| Retention class | 15 minutes, 7 days, 90 days | Determine TTL and cleanup |
| Change owner / ticket | `OPS-1234` | Audit and deletion approval |

Not every broker stores owner or last-activity metadata natively. Those fields may need to come from deployment manifests, service catalogs, client IDs, metrics, and logs. **Never guess an owner solely from a queue name prefix.**

### 2.2. Artemis: Inspecting Addresses and Queues at the Right Level

Artemis exposes management APIs/JMX for the broker and individual queues:

- `ActiveMQServerControl.getQueueNames()` lists deployed queues.
- `QueueControl.getConsumerCount()` reports consumers on a specific queue.
- `QueueControl.getMessageCount()` reports remaining messages on the queue.
- `QueueControl.getDeliveringCount()` reports messages currently delivering.
- `QueueControl.getScheduledCount()` reports scheduled messages.
- `QueueControl.getMessagesAdded()` and `getMessagesAcknowledged()` help reconcile activity.

You can run the Artemis CLI inside a connected shell for statistics:

```text
Apache Artemis > queue stat
```

The output table usually lists queue name, address, consumer count, message count, messages added, delivering count, acknowledged count, scheduled count, and routing type. This is a snapshot; during investigation, record timestamps and re-read after workloads stop.

**Do not look at `message count == 0` alone.** A queue may still hold scheduled messages, delivering messages, open transactions, or active producers. Before deleting, verify all these fields and confirm producers have stopped.

### 2.3. Classic: Inspecting Queues, Topics, and Durable Subscribers

ActiveMQ Classic provides JMX MBeans:

- `BrokerViewMBean` lists queues/topics, connections, and durable subscribers.
- `getDurableTopicSubscribers()` returns active durable subscribers.
- `getInactiveDurableTopicSubscribers()` returns durable subscribers currently without consumers.
- `DestinationViewMBean`/`QueueViewMBean` exposes `QueueSize`, `ConsumerCount`, `InFlightCount`, enqueue/dequeue counts, and destination stats.

Web Console/JConsole can browse queues, view durable subscriptions, and monitor backlogs. An inactive durable subscription can still hold messages. Inspect **client ID + subscriber name + topic + backlog**, not just offline status.

### 2.4. When Is a Subscription Genuinely Orphaned?

A durable subscription should be flagged for review when multiple indicators align:

1. No active consumer for a prolonged period.
2. No service/deployment owner can be found using that client ID and subscription name.
3. The application was decommissioned or migrated to a new subscription identity.
4. Backlog has no remaining business value, or was exported/replayed per owner decision.
5. Offline duration exceeds the limit defined in the retention policy.
6. No active change, DR, audit, or legal hold requires retaining the subscription.

**Offline does not mean orphaned.** A subscriber may run on a schedule, wait for the next batch window, or be undergoing DR. Only clean up after owner and policy confirmation.

## 3. Distinguishing Auto-Create and Auto-Delete in Artemis

### 3.1. Settings with Different Scopes

Artemis controls automatic resource creation/deletion via `address-setting` in `broker.xml`. Commonly confused settings:

| Setting | Effect |
| --- | --- |
| `auto-create-addresses` | Allows auto-creating an address when a client sends/consumes on a nonexistent resource |
| `auto-create-queues` | Allows auto-creating queues where protocol/clients require it |
| `auto-delete-queues` | Auto-deletes **auto-created queues** when consumer count is zero and message count hits threshold |
| `auto-delete-created-queues` | Auto-delete policy for queues created via other mechanisms; defaults to `false` |
| `auto-delete-queues-delay` | Wait duration before deleting eligible queues, in ms |
| `auto-delete-queues-message-count` | Maximum message count for a queue to qualify for auto-delete; defaults to `0` |
| `auto-delete-addresses` | Deletes auto-created addresses when no queues remain |
| `auto-delete-addresses-delay` | Wait duration before deleting empty addresses |
| `address-queue-scan-period` | Broker scan interval checking queues/addresses for auto-delete eligibility |

Defaults for certain auto-delete settings may delete empty auto-created queues with zero consumers after a scan. Never apply those defaults to durable business destination namespaces without reviewing.

**Special note for JMS topics:** Artemis creates queues representing subscriptions when consumers connect to a MULTICAST topic/address. Subscription queue creation for JMS semantics can occur even when `auto-create-queues=false`; do not rely on that setting to conclude durable subscriptions cannot appear automatically.

### 3.2. Disabling Auto-Delete on Business Namespaces

The example below preserves provisioned destinations in the `app.orders` namespace. Merge these settings into the **existing** `address-settings` section inside `<core>` of `broker.xml`:

```xml
<address-settings>
    <address-setting match="app.orders.#">
        <auto-create-addresses>false</auto-create-addresses>
        <auto-create-queues>false</auto-create-queues>

        <!-- Business destinations managed by release -->
        <auto-delete-queues>false</auto-delete-queues>
        <auto-delete-created-queues>false</auto-delete-created-queues>
        <auto-delete-addresses>false</auto-delete-addresses>
    </address-setting>
</address-settings>
```

This is a snippet; do not create a second `address-settings` block if one already exists. `#` is the multi-segment wildcard in default Artemis syntax; inspect more specific rules because address settings apply by match specificity.

**Why disable auto-delete in this namespace?** Order queues may temporarily have zero consumers during deploys, scale-to-zero, or DR while still retaining backlog that needs processing. Deleting the queue destroys the very storage holding those messages.

### 3.3. Separating Ephemeral and Durable Namespaces

Do not disable auto-delete broker-wide just for one critical queue group. Split namespaces instead:

| Namespace | Resource Type | Policy |
| --- | --- | --- |
| `app.orders.#` | Durable business queues | Pre-provisioned, no auto-delete |
| `app.reply.#` | Short-lived reply/temporary or request-response queues | Allow cleanup with delay and conditions |
| `app.events.#` | Subscription/event queues | Clear owner and retention |
| `DLQ.#` | Dead-letter queues | Never auto-delete before investigation |
| `EXP.#` | Expiry queues | Explicit retention and archive procedure |

If allowing auto-delete for ephemeral queues, configure explicit delays and message count thresholds. For example, a queue qualifies for deletion only when it has zero consumers and has been empty for a set period:

```xml
<address-setting match="app.reply.#">
    <auto-delete-queues>true</auto-delete-queues>
    <auto-delete-queues-delay>300000</auto-delete-queues-delay>
    <auto-delete-queues-message-count>0</auto-delete-queues-message-count>
    <auto-delete-addresses>true</auto-delete-addresses>
    <auto-delete-addresses-delay>300000</auto-delete-addresses-delay>
</address-setting>
```

`300000` is 5 minutes in milliseconds. Deletion also depends on the broker scan period and whether the resource was previously used. For explicitly created queues, `auto-delete-created-queues` is a separate setting; do not assume `auto-delete-queues=true` deletes all queues.

**Do not arbitrarily enable `auto-delete-queues-skip-usage-check=true`.** When skipping the prior-usage check, delay must exceed 0; otherwise newly created queues can become eligible for deletion almost immediately.

## 4. Message Retention: TTL, Expiry, and Expiry Queues

### 4.1. TTL Is the Message's Expiration Time

A JMS producer can set time-to-live (TTL) on send. The broker converts TTL into an absolute expiration timestamp (`JMSExpiration`). For example, a message valid for only 15 minutes:

```java
long ttlMillis = java.util.concurrent.TimeUnit.MINUTES.toMillis(15);

try (jakarta.jms.Connection connection = connectionFactory.createConnection();
     jakarta.jms.Session session = connection.createSession(
         false, jakarta.jms.Session.AUTO_ACKNOWLEDGE)) {

    jakarta.jms.Queue queue = session.createQueue("app.orders.status");
    jakarta.jms.MessageProducer producer = session.createProducer(queue);

    producer.setTimeToLive(ttlMillis);

    jakarta.jms.TextMessage message =
        session.createTextMessage("{\"orderId\":\"O-1001\",\"status\":\"PENDING\"}");

    producer.send(message);
}
```

`setTimeToLive(0)` means the message has no TTL and does not auto-expire by TTL. Producers should not set `JMSExpiration` directly; the provider sets it upon send.

**Clock synchronization is a critical operational requirement.** TTL uses absolute timestamps; clock skew between producers and brokers can expire messages too early or too late. Use NTP/chrony and monitor clock drift across hosts.

### 4.2. TTL Expiration Does Not Mean Deletion at That Exact Millisecond

The broker does not necessarily scan every queue continuously. Expired messages may be detected during delivery/processing or when the expiry scanner sweeps queues. Thus TTL guarantees expired messages are not delivered, while storage reclamation may lag behind based on scan intervals and broker load.

Artemis configures the expiry scan interval broker-wide inside `<core>`:

```xml
<core>
    <!-- Keep existing settings unchanged -->
    <message-expiry-scan-period>30000</message-expiry-scan-period>
</core>
```

`30000` ms is 30 seconds; `-1` disables the expiry reaper thread. Do not create a second `<core>` element. Choose the scan period based on load and operational needs; overly frequent scans across many queues increase CPU/I/O overhead.

### 4.3. Artemis: Routing Expired Messages to an Expiry Address

Without an `expiry-address`, expired messages are dropped from the queue. To investigate or retain audit trails, configure an expiry address:

```xml
<address-settings>
    <address-setting match="app.orders.#">
        <expiry-address>EXP</expiry-address>
        <auto-create-expiry-resources>true</auto-create-expiry-resources>
        <expiry-queue-prefix>EXP.</expiry-queue-prefix>

        <!-- Apply default 24h TTL when producer sets no TTL -->
        <expiry-delay>86400000</expiry-delay>
    </address-setting>
</address-settings>
```

Key behaviors:

- `expiry-address` is the destination receiving expired messages.
- `auto-create-expiry-resources=true` lets the broker create the expiry address and multicast queues classifying messages by source address.
- The default expiry queue prefix is `EXP.`; queue names and filters distinguish messages by source address.
- `expiry-delay` is in milliseconds. It applies to arriving messages with default expiration 0; messages already carrying a specific TTL retain theirs.
- `expiry-delay=-1` disables default TTL assignment.
- `min-expiry-delay`/`max-expiry-delay` clamp message TTL ranges; `no-expiry=true` overrides expiration so messages never expire.

**Expiry queues also need retention.** Retaining every expired message forever turns `EXP` into a new backlog. Define who can browse/replay, how long to keep them, when to archive, and how to clean up. If messages in an expiry queue also have expiry rules configured, clearly define a terminal destination to prevent forwarding loops.

Artemis can add `_AMQ_ACTUAL_EXPIRY` when moving expired messages; origin properties like `_AMQ_ORIG_ADDRESS` and `_AMQ_ORIG_QUEUE` support tracing. Use them for classification rather than relying solely on queue names.

### 4.4. Classic: Expiry Scans and Offline Durable Subscribers

Classic handles expiry based on message TTL and destination policies. `expireMessagesPeriod` defines the scan interval for expired messages in queues/topics; policy documentation lists `30,000` ms as the default. `0` disables expiry scanning.

Example in existing `destinationPolicy` of `activemq.xml`:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue=">" expireMessagesPeriod="30000"/>
            <policyEntry topic=">" expireMessagesPeriod="30000"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

This is a broad policy example; in production, replace wildcards with namespace-specific policies when destinations differ in retention. For offline durable topic subscriptions, the broker still needs to check TTLs on held messages; otherwise expired messages continue occupying store space while subscribers remain disconnected.

Classic can route expired messages to a DLQ if dead-letter strategy is configured to process expired messages, yet **expiry and dead-letter carry distinct meanings**. To keep expired messages for investigation, design a separate expiry destination rather than mixing everything into the DLQ.

## 5. DLQ Is a Fault Quarantine, Not Infinite Storage

### 5.1. Why Do Messages Land in the DLQ?

Messages can redeliver after rollbacks, session recovery, or consumer crashes. Upon exceeding `max-delivery-attempts`, Artemis can move the message to a dead-letter address (DLA). This prevents poison messages from looping endlessly on the main queue.

Artemis example:

```xml
<address-settings>
    <address-setting match="app.orders.#">
        <dead-letter-address>DLQ</dead-letter-address>
        <auto-create-dead-letter-resources>true</auto-create-dead-letter-resources>
        <dead-letter-queue-prefix>DLQ.</dead-letter-queue-prefix>
        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>5000</redelivery-delay>
    </address-setting>
</address-settings>
```

In this example:

- `max-delivery-attempts=5`: after failed deliveries exceed the threshold, messages move to the DLA.
- `redelivery-delay=5000`: waits 5 seconds before the next redelivery attempt.
- `dead-letter-address=DLQ`: target address for unprocessable messages.
- `auto-create-dead-letter-resources=true`: broker auto-creates corresponding DLQ resources; prefix `DLQ.` separates queues by source address.

Without a configured DLA, Artemis may discard messages once allowed delivery attempts are exhausted. Never let that default surprise you in production: explicitly decide whether to retain, drop, or dead-letter.

### 5.2. DLQs Need Processing Workflows and Separate Retention

A DLQ should never become a "dump and forget" queue. Every message needs:

- Failure reason, exception category, or error code.
- Original address/queue and message ID.
- Business event ID for deduplication on replay.
- Delivery count, DLQ entry timestamp, and service owner.
- Triage status: `NEW`, `TRIAGED`, `REPLAYED`, `DISCARDED`, or `ARCHIVED`.

Operational workflow:

1. Alert when new DLQ messages arrive or ingress rate exceeds baseline.
2. Browse metadata/payloads with restricted access and auditing.
3. Group failures: transient errors, invalid data, schema incompatibility, consumer bugs, or business rejections.
4. Fix the root cause before replaying; replaying to the old queue while the bug persists just sends messages right back to DLQ.
5. Replay using stable event IDs while controlling duplicate business effects.
6. After retention expires, archive or delete per approved policy.

### 5.3. Do Not Apply a Blanket TTL to Wipe DLQs Without Understanding Consequences

Messages in a DLQ may serve as incident evidence or transactions requiring reconciliation. Applying a short TTL across `DLQ.#` can delete critical messages before operations can investigate.

If automatic DLQ expiration is required, use selective policies by error/queue class, document retention windows, and archive before deletion. Some Classic versions support expiration in dead-letter strategies; documentation warns against broad wildcards because expired messages in a DLQ can loop back and forth if audit strategies are incomplete.

## 6. Capacity Limits Are Not Retention

A common misconception is setting `max-size-bytes` assuming the broker will retain messages for a given duration. In reality, that caps address memory and triggers full-address actions—not TTL.

Common Artemis address-full behaviors:

| Policy | Behavior | Impact |
| --- | --- | --- |
| `PAGE` | Offloads messages to paging store when exceeding memory limit | Messages retained; disk usage can rise |
| `BLOCK` | Blocks producers when address is full | Backpressure; producer sends may slow |
| `DROP` | Discards messages per policy semantics | Risks data loss |
| `FAIL` | Rejects sends when address is full | Application receives errors and must handle them |

Example configuring memory limits and paging for a namespace:

```xml
<address-settings>
    <address-setting match="app.events.#">
        <max-size-bytes>256M</max-size-bytes>
        <address-full-policy>PAGE</address-full-policy>
        <page-size-bytes>10M</page-size-bytes>
    </address-setting>
</address-settings>
```

`256M` and `10M` are illustrative; size them to payload sizes, throughput, disk budgets, and expected consumer offline windows. PAGE lets the broker keep accepting messages by writing to disk; it **does not expire old messages by age**. Time-based retention still requires TTL/expiry policies.

Classic uses memory/store/temp usage limits and cursor policies to block or page messages to disk. These limits protect resources rather than replacing retention policies. Separate three questions:

- **Retention:** How long are messages permitted to exist?
- **Capacity:** How many messages/bytes can the broker hold?
- **Backpressure:** When nearing full, are producers blocked, rejected, or are messages dropped?

## 7. Durable Topic Subscriptions: Managing Identity and Backlog

### 7.1. Identity of a Durable Subscription

A JMS durable subscription is identified by the pair:

```text
(clientID, subscriptionName)
```

Topic name, selectors, and shared/non-shared flags also shape subscription configuration. For non-shared durable subscribers, only one active consumer attaches to a given subscription identity at a time. When the client goes offline, the broker keeps matching messages for that subscriber.

**Durable subscription and persistent delivery are separate properties.** A durable subscription preserves registration and backlog while offline; per-message delivery mode governs whether messages survive broker restarts. If messages must survive broker/host restarts, producers must send persistent messages and the broker must enable persistence properly. Creating a durable subscriber alone does not make non-persistent messages durable.

**Never arbitrarily change `clientID` during deployments.** If a new release uses a different client ID or subscription name, the broker creates a new subscription while the old one continues holding backlog. This is a common source of orphaned subscriptions.

### 7.2. Artemis Represents Durable Subscriptions as Queues

Artemis uses MULTICAST addresses for pub/sub. Each subscription has its own queue receiving message copies. For JMS durable subscriptions, queue identity derives from client ID and subscription name per protocol mapping. Consequently:

- A single topic/address can have many subscription queues.
- Offline subscribers may show zero consumers while their queue holds messages.
- Deleting a subscription queue removes backlog belonging exclusively to that subscriber.
- Do not guess queue names via manual string concatenation without confirming client/protocol/version naming conventions; list queues and inspect addresses and metadata instead.

```mermaid
flowchart LR
    T["JMS Topic\napp.events"] --> A["Artemis MULTICAST address"]
    A --> Q1["Durable queue\nclient-A / sub-orders"]
    A --> Q2["Durable queue\nclient-B / sub-audit"]
    A --> Q3["Non-durable queue\nsubscriber UUID"]
    Q1 --> C1["Consumer A"]
    Q2 -. "offline" .-> O["Backlog retained"]
    Q3 --> C3["Consumer C"]
```

### 7.3. Removing a Subscription via JMS API While an Owner Exists

When the application still owns the identity, the cleanest removal is `Session.unsubscribe(subscriptionName)` after confirming no consumers remain active on that subscription.

Jakarta JMS example:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Session;

public final class DurableSubscriptionCleanup {
    private DurableSubscriptionCleanup() {}

    public static void unsubscribe(
            ConnectionFactory connectionFactory,
            String clientId,
            String subscriptionName) throws Exception {

        try (Connection connection = connectionFactory.createConnection()) {
            // Client ID must be set before starting the connection.
            connection.setClientID(clientId);

            try (Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE)) {
                // Subscription must have no active consumer.
                session.unsubscribe(subscriptionName);
            }
        }
    }
}
```

This is the standard API pattern for non-shared durable subscriptions. Run it with the exact `clientId` and `subscriptionName` used at creation. If a subscriber remains active in another process, `unsubscribe` fails; stop consumers first, confirm the old process exited, then retry.

### 7.4. Classic: Auto-Reclaiming Inactive Durable Subscribers

Classic has two broker properties:

- `offlineDurableSubscriberTimeout`: duration a durable subscriber may stay offline before the broker auto-unsubscribes it; default `-1` disables automatic removal.
- `offlineDurableSubscriberTaskSchedule`: check interval; default `300,000` ms (5 minutes).

Example capping offline durable subscribers at 30 days, scanning hourly:

```xml
<broker
    brokerName="localhost"
    offlineDurableSubscriberTimeout="2592000000"
    offlineDurableSubscriberTaskSchedule="3600000">
    <!-- Existing broker elements -->
</broker>
```

This snippet belongs to the existing root `<broker>` element; do not add a second broker. `2592000000` ms is 30 days; `3600000` ms is 1 hour. When configured, subscribers offline past the limit may be deleted along with their backlogs.

**Do not enable timeouts just to shrink disk usage.** Identify which subscribers legitimately stay offline for long periods (DR, month-end reports, batch consumers) and exempt them. Manage differing timeouts manually if a single broker-wide policy lacks granularity.

### 7.5. Classic: Deleting Inactive Durable Subscribers via JMX

`BrokerViewMBean` exposes:

```java
brokerView.destroyDurableSubscriber(clientId, subscriberName);
```

This destroys the durable subscriber identified by client ID and subscriber name. Invoke only after:

1. Confirming the subscriber is inactive.
2. Locating the owner and confirming subscription retirement.
3. Recording backlog count and deciding archive/replay/discard.
4. Obtaining appropriate change approval.
5. Auditing the actor and outcome.

Never confuse `destroyDurableSubscriber` with `removeTopic`: one removes a subscription identity, the other deletes the topic destination itself.

## 8. Safe Destination Retirement Procedure

Deleting resources is an administrative action capable of losing data. Follow a runbook with verification gates and stop conditions.

### 8.1. Recommended Sequence

```mermaid
flowchart TD
    I["Inventory destination/subscription"] --> O["Confirm owner and retention"]
    O --> P["Stop or redirect producers"]
    P --> D["Drain consumers / handle backlog"]
    D --> C{"Messages, delivering,\nscheduled meet criteria?"}
    C -- "Not yet" --> H["Keep resource, investigate"]
    C -- "Met" --> B["Archive/export if needed"]
    B --> R["Delete queue/subscription"]
    R --> A{"Address has other queues?"}
    A -- "Yes" --> V["Keep address"]
    A -- "No" --> X["Review then delete address if permitted"]
    V --> Z["Verify and audit"]
    X --> Z
```

**Step 1 — Inventory:** record broker, resource type, address/queue, routing type, owner, consumer count, message count, delivering/scheduled counts, and last activity.

**Step 2 — Confirm owner:** service owner confirms migration/decommissioning. If no owner can be found, open an investigation and set a review deadline; never delete simply because a name looks old.

**Step 3 — Stop producers:** deploy config halting publishing, block old routes, or repoint producers to the new destination. Wait for in-flight sends and open transactions to finish.

**Step 4 — Drain:** consumers process backlog per business logic. Watch `messageCount`, `deliveringCount`, `scheduledCount`, ACKs/dequeues, and errors. If messages must shift to a new queue, use filtered management moves and verify results.

**Step 5 — Verify state:** confirm no producers, consumers, or scheduled messages remain. For queues required to be empty, verify `messageCount=0` and `deliveringCount=0`; also inspect prepared transactions and HA state if the broker had incidents.

**Step 6 — Archive:** export/browse messages required for audit/legal hold. Do not treat raw journal directory snapshots as human-readable business exports; broker backups must still follow appropriate persistence/HA procedures.

**Step 7 — Delete at the right level:** remove subscriptions/queues first. Delete an address only when no other queues/diverts/bindings remain and the owner approves.

**Step 8 — Verify:** list resources again, confirm old clients do not recreate the destination, metrics show zero backlog, and producers are no longer sending to the old name.

### 8.2. Artemis: Management Operations and Purge vs. Delete

Artemis exposes management APIs via JMX, Jolokia, Core management messages, JMS management clients, and Web Console. Key operations:

| Goal | Management Operation | Meaning |
| --- | --- | --- |
| List queues | `ActiveMQServerControl.getQueueNames()` | Queue inventory |
| Inspect queue state | `QueueControl` | Message count, consumers, delivering, scheduled |
| Delete queue | `ActiveMQServerControl.destroyQueue(name)` | Destroys the queue resource |
| Delete address | `ActiveMQServerControl.deleteAddress(name)` | Destroys the address; check remaining queues/bindings |
| Selective expire | `QueueControl.expireMessages(filter)` | Marks matching messages expired per expiry policy |
| Selective move | `QueueControl.moveMessages(filter, destination)` | Transfers messages to another queue |
| Send to DLA | `QueueControl.sendMessagesToDeadLetterAddress(filter)` | Isolates messages per DLQ policy |
| Remove messages | `QueueControl.removeMessages(filter)` | Deletes messages from queue; accepts filter |

**Purge and delete are distinct actions:**

- Purging/removing messages clears contents while leaving the queue intact.
- Destroying a queue deletes the resource and its attached backlog.
- Deleting an address removes the routing endpoint and can affect multiple queues.

In Artemis management APIs, an empty/null filter on many queue operations applies to **all messages**. Never call `removeMessages("")`, `expireMessages("")`, or unfiltered moves when targeting only a subset of messages.

If a queue still has consumers, `destroyQueue(name)` may reject or handle consumers depending on API/version. Never force-disconnect consumers to bypass draining. If emergency force actions are required during an incident, follow a runbook and assess active transactions.

### 8.3. Classic: Purge vs. Remove Destination

Classic manages destinations via `BrokerViewMBean`:

```java
brokerView.removeQueue("app.orders.old");
brokerView.removeTopic("app.events.legacy");
```

These operations delete the respective destinations. `QueueViewMBean.purge()` clears messages while keeping the queue. Use the right operation:

| Need | Classic Operation |
| --- | --- |
| Inspect queue | `QueueViewMBean` |
| Clear all messages while keeping queue | `QueueViewMBean.purge()` |
| Delete queue destination | `BrokerViewMBean.removeQueue(name)` |
| Delete topic destination | `BrokerViewMBean.removeTopic(name)` |
| Delete durable subscriber | `BrokerViewMBean.destroyDurableSubscriber(clientId, subscriberName)` |

`purge()` is a bulk destructive operation, not a harmless "light cleanup." Record before/after message counts and change tickets. If messages are needed for audit/replay, browse/export or forward before purging.

## 9. Retention Policies by Data Type

No single TTL fits all messages. Define policies by business semantics:

| Message Type | Suggested TTL/Retention | Behavior on Expiry |
| --- | --- | --- |
| Typing indicators, presence, cache invalidation | Seconds to minutes | Drop or expiry metrics |
| Transient statuses, notifications with deadlines | Minutes to hours | Short-lived expiry queue if investigation needed |
| Commands with business deadlines | TTL matching SLA/deadline | Expiry queue + alert if still unprocessed |
| Integration events requiring audit | Matches business/compliance retention | Archive prior to broker cleanup |
| Retry/redelivery | Bounded delays and attempt limits | Route to DLQ after threshold |
| DLQ | Matches approved triage/replay window | Archive then clean up |
| Durable topic subscriptions | Matches owner, offline policy, and backlog value | Unsubscribe post-retirement; never delete merely for being offline |
| Expiry queues | Less than or equal to investigation retention | Archive/drop per separate policy |

**Broker retention is not a compliance archive.** If business requires multi-year audit retention, ship events to appropriate long-term storage (data lake/object storage/audit store) with dedicated retention, encryption, and access policies. Broker queues should hold messages long enough for SLA processing/replay, not serve as legal archives replacing databases/archives.

### 9.1. Distinguishing Three Clocks

1. **Message TTL:** How long is this message valid for delivery?
2. **Subscription offline timeout:** How long can a subscription stay consumer-less before reclamation?
3. **Destination auto-delete delay:** How long must an empty, unused queue/address wait before deletion?

These three clocks act on different resources. An expired message TTL does not delete a durable subscription; a subscription timeout does not impose TTLs on messages; an auto-delete delay is not message retention.

### 9.2. Prevent Expiry and DLQ Loops

When expired messages move to an expiry address, or failed messages move to a DLA, target resources may have their own `address-setting` rules. If an expiry queue is also configured to route expired messages back to itself, it creates a loop. Similarly for DLQs, if expired messages forward to another DLQ sharing identical rules, messages can bounce back and forth.

Design explicit terminal points:

- `EXP` has a final expiry policy of drop or archive.
- `DLQ` holds messages until triage/replay with explicit retention.
- Never configure wildcard expiry/dead-letter rules causing system destinations to forward back into themselves.
- Inspect origin metadata `_AMQ_ORIG_ADDRESS`, `_AMQ_ORIG_QUEUE`, and `_AMQ_ORIG_MESSAGE_ID` on Artemis when investigating moved/expired/DLQ messages.

## 10. Automation and Auditing

### 10.1. Review Cadence

A practical operational cadence:

| Cadence | Tasks |
| --- | --- |
| Continuous | Alert on queue backlog, expiry rate, DLQ growth, disk usage, and unexpected auto-created destinations |
| Daily | Review new DLQs, consumer-less queues with rising backlogs, and expiry spikes |
| Weekly | Inventory inactive destinations and subscriptions offline past review thresholds |
| Monthly | Reconfirm owners, retention classes, create/delete permissions, and decommissioned resources |
| Post-release/migration | Compare old and new queues/subscriptions; confirm old subscriptions retired after drain |

Never auto-delete based on a single `consumerCount=0` query. Automation should produce candidate reports listing resources, owners, ages, counts, and retention policies; production deletion must follow organizational change control.

### 10.2. Audit Records for Every Retirement

Record:

- Broker/cluster and environment.
- Destination/address/queue or `(clientID, subscriptionName)` pair.
- Owner sign-off and change/ticket ID.
- Pre-operation message count, delivering count, scheduled count, and consumer count.
- Export/archive location if applicable.
- Operation executed: `unsubscribe`, `destroyQueue`, `deleteAddress`, `removeQueue`, `removeTopic`, or `purge`.
- Operator identity, timestamp, outcome, and post-operation resource state.
- Count of messages moved, archived, expired, or removed.

Never log sensitive payloads just to prove cleanup ran. Identifying metadata and counts generally suffice for auditing; payloads require separate access controls.

## 11. Sample Operational Scenarios

### Scenario A — Legacy Queue Has No Consumers Yet Holds Messages

`orders.v1` has had zero consumers for 12 days and holds 3,200 messages. An old service was replaced by `orders.v2`.

**Action plan:**

1. Verify whether producers still publish to `orders.v1`.
2. Decide whether the 3,200 messages need migration to `orders.v2`, replay, or archiving.
3. Owner confirms the legacy version is decommissioned.
4. If migrating, perform filtered moves or idempotent transformation consumers; reconcile counts and business IDs.
5. Wait until the old queue is empty with zero delivering/scheduled messages.
6. Delete the queue after approval; delete the address only if no other queues bind to it.

**Never delete immediately just because `consumerCount=0`.** The backlog is data requiring a decision first.

### Scenario B — Legacy Durable Subscription Holds a Large Backlog

Classic has `clientID=analytics-v1`, subscriber name `daily-report-v1` offline for 45 days with rapid backlog growth. Analytics migrated to `analytics-v2`.

**Action plan:**

1. Inspect `getInactiveDurableTopicSubscribers()` and verify exact topic, client ID, and subscriber name.
2. Confirm `analytics-v1` has no active deployment or scheduled batch job poised to restart.
3. Decide whether the backlog needs export for reconciliation.
4. With owner approval to retire the old subscription, invoke `destroyDurableSubscriber("analytics-v1", "daily-report-v1")` via JMX.
5. Verify the subscription disappears and store/backlog metrics drop accordingly.
6. Set appropriate offline timeouts for future subscribers; avoid short blanket timeouts across batch/DR subscribers.

### Scenario C — Artemis Expiry Queue Growing Continuously

`EXP.app.orders` holds 2 million messages; source `app.orders` sends messages with a 24-hour TTL.

**Action plan:**

1. Inspect the source queue, expiry rate, and message ages.
2. Verify producers set proper TTLs; messages with `TTL=0` may be inheriting default `expiry-delay`.
3. Inspect expiry queue consumers/archivers and access permissions.
4. Determine whether expired payloads have investigative/audit value or only metrics are needed.
5. If retention is required, archive in batches and reconcile event IDs.
6. If unneeded, enforce retention/drop on the expiry namespace; never blindly alter source TTLs just to shrink backlog.

### Scenario D — DLQ Spikes After a Release

`DLQ.app.orders.created` jumps from 0 to 18,000 after deploying a new consumer.

**Action plan:**

1. Inspect exceptions, schema mismatches, deserialization errors, and delivery counts.
2. Stop retry storms; fix the consumer before replaying.
3. Browse a representative message sample without loading full payloads into Console.
4. Group error categories and decide on replay, data repair, or approved discard.
5. Replay with stable event IDs; watch for duplicate business effects.
6. Configure alerts on DLQ growth rate and message age, not total count alone.

## 12. Verification Exercises

### Exercise A — Can an Empty Queue Be Deleted Immediately?

An Artemis queue shows `consumerCount=0`, `messageCount=0`, yet `scheduledCount=50`. Producers have stopped.

**Prompt:** Can it be deleted immediately? What must be checked?

*Guidance:* Do not delete yet. Check whether scheduled messages have deadlines or must run; handle/expire/archive per business decision and re-verify full state.

### Exercise B — Durable Subscriber Offline for 60 Days

A subscriber has had no consumers for 60 days yet retains 500,000 messages. The owner has not confirmed retirement.

**Prompt:** Why is it not yet eligible to be called orphaned? List evidence needed.

*Guidance:* It could be a batch/DR subscriber; collect owner identity, deployment/release history, `clientID`/subscription name, backlog value, retention/legal holds, and a message disposition decision.

### Exercise C — Auto-Delete and Business Destinations

Namespace `app.orders.#` holds durable queues where consumers may scale to 0 during deployments.

**Prompt:** Which settings must be reviewed to prevent auto-deletion? Distinguish `auto-delete-queues` from `auto-delete-created-queues`.

*Guidance:* Disable auto-delete for durable namespaces; the two settings govern queues created via different mechanisms. Never assume from the `auto-delete` prefix that one rule covers every queue.

### Exercise D — TTL Is Not DLQ

A producer sets a 10-minute TTL. A consumer receives a message and rolls back 5 times, routing the message to DLQ.

**Prompt:** What problems do TTL and `max-delivery-attempts` solve respectively? If a message expires before the next redelivery, what must be checked?

*Guidance:* TTL bounds how long a message stays valid; `max-delivery-attempts` bounds failed delivery retries. Broker expiry and DLQ policies dictate handling once expired; keep the two mechanisms distinct.

### Exercise E — Delete Topic or Delete Subscription?

A topic has three durable subscriptions; one subscriber retired while two remain active.

**Prompt:** Which resources should be deleted and which retained?

*Guidance:* Only unsubscribe/destroy the retired subscription; keep the topic/address and both active subscriptions. In Artemis, identify the exact subscription queue.

### Exercise F — Is `max-size-bytes` Retention?

An address sets `max-size-bytes=100M` and `address-full-policy=PAGE`; the queue still holds 20-day-old messages.

**Prompt:** Why? What must be configured if messages are only valid for 7 days?

*Guidance:* PAGE offloads messages to the paging store to cap memory; it does not age out messages. Configure a 7-day TTL/expiry policy and designate an expiry destination.

### Exercise G — Classic Offline Timeout

Classic configures `offlineDurableSubscriberTimeout=86400000` and `offlineDurableSubscriberTaskSchedule=3600000`.

**Prompt:** Explain the timeout and scan interval, plus the risk for a weekly batch subscriber.

*Guidance:* 1-day timeout, hourly scan; a weekly subscriber may be unsubscribed before running. Configure exemptions/longer policies or manage manually.

### Exercise H — Safe Retirement Runbook

Queue `legacy.invoice` has 12 consumers, 8,000 messages, and active incoming traffic.

**Prompt:** Write the action sequence from confirming the owner to deleting the destination; specify stop conditions.

*Guidance:* Confirm owner → stop/redirect producers → drain and handle backlog → check consumer/delivering/scheduled/transactions → archive if needed → delete queue → review address → verify/audit. Halt if producers keep sending, backlog disposition is undecided, or approvals are missing.

## 13. Pre- and Post-Cleanup Checklist

### Pre-Operation

- [ ] Correct broker, cluster, and environment verified.
- [ ] Exact resource type confirmed: address, queue, topic, or durable subscription.
- [ ] Owner and retention class documented.
- [ ] Active consumers, producer activity, and subscription identity verified.
- [ ] Recorded message count, delivering, scheduled, and DLQ/expiry state.
- [ ] Producers stopped or traffic redirection planned.
- [ ] Archive/replay/discard decision made with approval.
- [ ] Exact operation chosen: `unsubscribe`, `purge`, `destroyQueue`, or `deleteAddress`.

### Post-Operation

- [ ] Target resource gone or present strictly as designed.
- [ ] Other queues/addresses unaffected.
- [ ] No legacy clients unexpectedly recreate the resource.
- [ ] Queue counts, backlogs, store usage, and expiry/DLQ metrics reconciled.
- [ ] Legacy subscription identity no longer appears in management views.
- [ ] Audit record includes operator, timestamp, ticket, message counts, and outcome.
- [ ] Alerts/retention/auto-delete policies updated for subsequent releases.

## 14. Official References

1. Apache ActiveMQ Artemis — [Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, queues, ANYCAST/MULTICAST, and subscription queues.
2. Apache ActiveMQ Artemis — [Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): auto-create/auto-delete, expiry, DLQ, max size, and address-full policies.
3. Apache ActiveMQ Artemis — [Message Expiry](https://artemis.apache.org/components/artemis/documentation/latest/message-expiry.html): TTL, expiry addresses, expiry queues, and expiry scan periods.
4. Apache ActiveMQ Artemis — [Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): redelivery, `max-delivery-attempts`, and dead-letter addresses.
5. Apache ActiveMQ Artemis — [Management API](https://artemis.apache.org/components/artemis/documentation/latest/management.html): list/create/destroy queues, move/expire messages, and `QueueControl`.
6. Apache ActiveMQ Artemis — [Command Line Interface](https://artemis.apache.org/components/artemis/documentation/latest/using-cli.html): shell and queue/address management.
7. Apache ActiveMQ Classic — [Manage Durable Subscribers](https://activemq.apache.org/components/classic/documentation/manage-durable-subscribers): inactive subscriber timeouts, schedules, and expiry.
8. Apache ActiveMQ Classic — [Per-destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): `expireMessagesPeriod` and queue/topic policies.
9. Apache ActiveMQ Classic — [Message Expiry](https://activemq.apache.org/components/classic/documentation/message-expiry): TTL and broker expiry checks.
10. Apache ActiveMQ Classic — [Purge a Queue](https://activemq.apache.org/components/classic/documentation/how-do-i-purge-a-queue): Web Console, JMX purge, and destination removal.
11. Apache ActiveMQ Classic — [BrokerViewMBean Javadoc](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/jmx/BrokerViewMBean.html): `destroyDurableSubscriber`, `removeQueue`, `removeTopic`.
12. Jakarta Messaging — [Jakarta Messaging 3.1](https://jakarta.ee/specifications/messaging/3.1/): durable subscription identity, unsubscribe, producer TTL, and resource lifecycles.

> **Remember:** Destinations and durable subscriptions are resources with their own owners, data, and lifecycles. Offline does not automatically mean orphaned; an empty queue does not automatically grant permission to delete. Configure message TTL, subscription timeouts, and destination auto-delete as three distinct policies. Before retiring resources, confirm owners, stop producers, drain or archive backlogs, check delivering/scheduled states, delete at the right resource level, and keep an audit trail explaining exactly what was retained, moved, or removed.
