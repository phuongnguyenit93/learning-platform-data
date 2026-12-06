# Browse, Move, Retry, Purge Operations and Data Protection Safeguards

> **Chapter:** Operations  
> **Scope:** Operational procedures for messages sitting in queues of **ActiveMQ Artemis** and **ActiveMQ Classic**. This guide distinguishes non-destructive inspection, moving, copying, retrying from DLQ, and bulk deletion; focusing on safety preconditions, administrative permissions, scope control, and post-operation verification.

## 1. Choosing the Right Operation for the Operational Goal

A queue **orders.incoming** contains messages with schema errors. An operator needs to inspect payloads, isolate the bad messages, reprocess fixable ones, and clean up expired test data. These four goals require four different operations; misusing **Purge** to "clean the queue" can wipe out valid orders too.

| Operation | Meaning | Source Queue After Operation | Use Case |
| --- | --- | --- | --- |
| **Browse** | View messages and metadata without receiving/ACKing them | Unchanged | Investigation, verifying selectors, inspecting DLQ |
| **Move** | Transfer messages from source queue to target queue | Selected messages removed from source | Isolating to quarantine, shifting backlog |
| **Copy** | Create a copy in target queue while keeping source message | Unchanged | Keeping a copy for investigation or test processing |
| **Retry** | Return messages in DLQ to their original destination per broker metadata | Message removed from DLQ and re-sent | Reprocessing after fixing the root cause |
| **Purge** | Delete all waiting messages in a queue | Queue empty; queue resource remains | Cleaning up lab data or an approved queue |

These operations are **not equivalent**:

- Browse is not receive: a browser does not ACK or remove messages from the queue. However, displayed data may still be sensitive.
- Move differs from Copy: move transfers messages to the target queue; copy retains source messages and creates another copy to be processed at the target.
- Retry is redrive aware of the **original queue**; moving from DLQ to an arbitrary queue does not automatically restore original routing.
- Purge only deletes messages in the selected queue; **Delete Queue** deletes the queue resource itself. If an address has multiple queues, purging one queue does not purge other queues on the same address.

```mermaid
flowchart TD
    Q["Queue holding messages"] --> B["Browse: read metadata/body"]
    B --> D{"Investigation result"}
    D -->|"Need isolation"| M["Move → quarantine"]
    D -->|"Need to keep original"| C["Copy → archive/test"]
    D -->|"Message in DLQ,\nroot cause fixed"| R["Retry → original queue"]
    D -->|"Data approved for deletion"| P["Purge"]
    M --> V["Verify source/target"]
    C --> V
    R --> V
    P --> V
```

**Decision rule:** browse first, identify exact messages and root cause, choose the narrowest operation meeting the goal, then reconcile counts and states across both queues. Never start with deletion just to "see if the errors stop."

## 2. Safety Preconditions Before Any Data-Mutating Operation

A move/retry/purge operation can alter data sent by producers and durably stored by the broker. Before executing, determine scope, business owner, consumer status, and recoverability.

### 2.1. Mandatory Preflight

| Check | Question to Answer | Evidence to Record |
| --- | --- | --- |
| Broker/cluster | Which exact broker, active node, and environment are being modified? | Broker name, node ID, URL, environment |
| Queue/address | Exact queue or just address? Is routing type anycast or multicast? | Queue name, address, routing type |
| Owner | Which application/team owns these messages? Who approved? | Service owner, incident/change ticket |
| Scope | How many messages match the selector? Are valid messages mixed into the selection? | Exact selector, count preview, sample message IDs |
| In-flight | Are messages currently dispatched to consumers or in uncommitted transactions? | Consumer count, delivering/in-flight count |
| Producers | Are producers still sending into the queue? | Upstream status, ingress pause/maintenance window |
| Target | Does the target queue exist with the right type, sufficient capacity, and suitable consumers? | Queue config, storage headroom, ACL |
| Recovery | Is there a tested save/rollback path? | Backup/export reference, restore evidence |
| Security | Does the operator have the right permissions for this action? | Principal, role, audit trail |

**Pre-counting does not lock the queue.** `countMessages(selector)` or Console counts are only a snapshot. If producers/consumers are still running, counts can change right after preview. For broad-scope operations, coordinate freezing producers/consumers or use a maintenance window to stabilize the message set.

### 2.2. Handling In-Flight Messages

A queue may have messages dispatched but not yet ACKed. Administrative operations on in-flight messages may miss them, fail to delete them, or behave differently across providers/versions.

- Check `DeliveringCount` (Artemis) or `InFlightCount` (Classic) alongside `ConsumerCount`.
- For sensitive work, pause consumer flows per runbook, wait for open transactions to finish, and confirm in-flight drops to the expected level.
- If you only pause a queue, new messages can still route into the queue even though dispatch stops. **Pause does not block producer ingress.**
- If intake must stop completely, coordinate upstream or use disable/block/maintenance mechanisms suited to the topology; understand effects on other queues sharing the address.

Do not mass-close worker connections without knowing whether listeners have open transactions. Forcibly closing connections can cause redelivery and duplicate business effects.

### 2.3. Selectors Are Data Boundaries

JMS selectors filter on headers and supported message properties; they **do not read JSON fields inside the body**.

Selector example:

```sql
eventType = 'OrderCreated'
AND schemaVersion = 2
AND region = 'vn'
```

Before running a selector on a large set:

1. Browse a few messages to confirm the property exists and has the expected type.
2. Run a count using the exact selector.
3. Cross-check against total queue count and distribution by event type.
4. Check whether the selector misses messages due to case differences or numeric/string type mismatches.
5. Where possible, use an approved list of `eventId`/`JMSMessageID` values for highly sensitive operations.

**Watch out for quotes:** never concatenate raw user input directly into a selector. Values containing single quotes must be escaped per selector syntax; prefer system-generated, validated IDs. An empty or null selector may mean **all messages**, depending on the management operation.

## 3. Browse: Viewing Messages Without Consuming

### 3.1. Browse via Console

Artemis Console displays queues paginated; it supports filtering with JMS selectors, viewing headers/properties, and viewing bodies when formats are supported. Procedure:

1. Select the right broker and the **Queues** tab.
2. Locate the exact queue; cross-check address and routing type.
3. Open **Browse** from the queue/message count.
4. Use a narrow selector, e.g., **eventType = 'OrderCreated' AND schemaVersion = 2**.
5. Inspect Message ID, Correlation ID, Timestamp, delivery metadata, and properties before opening the body.
6. Only open bodies for the small set of messages needed for investigation; avoid downloading full large payloads or sensitive data to personal machines.

In Artemis Console, browsing is paginated; re-browsing may fetch fresh pages from the broker when order or filters change. Because the queue may still be active, **a message shown on a browse page is not guaranteed to still be there when the operator clicks Move/Delete**. Re-verify message ID/count right before mutation.

### 3.2. Browse via JMS QueueBrowser

This is the portable observation approach in Jakarta Messaging. Java 17+ example:

```java
import java.util.Enumeration;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

public final class QueueBrowseSample {

    public static void browse(
            ConnectionFactory factory,
            String queueName,
            String selector) throws Exception {

        try (Connection connection = factory.createConnection();
             Session session = connection.createSession(
                     false, Session.AUTO_ACKNOWLEDGE)) {

            Queue queue = session.createQueue(queueName);

            try (QueueBrowser browser =
                         session.createBrowser(queue, selector)) {
                connection.start();

                Enumeration<?> rows = browser.getEnumeration();
                int shown = 0;
                while (rows.hasMoreElements() && shown < 20) {
                    Message message = (Message) rows.nextElement();

                    String eventId = message.propertyExists("eventId")
                            ? message.getStringProperty("eventId")
                            : null;

                    String bodySummary =
                            message instanceof TextMessage text
                                    ? text.getText()
                                    : "<non-text body>";

                    System.out.printf(
                            "id=%s eventId=%s redelivered=%s body=%s%n",
                            message.getJMSMessageID(),
                            eventId,
                            message.getJMSRedelivered(),
                            bodySummary);
                    shown++;
                }
            }
        }
    }
}
```

The example prints at most 20 messages to limit data exposure. In production, never log raw bodies; substitute body length, hash, event ID, and a few permitted properties.

`QueueBrowser`:

- Does not ACK messages and does not delete messages from the queue.
- Does not create an exclusive lock protecting messages from other consumers.
- Does not guarantee browse results are an immutable snapshot throughout investigation.
- Can load broker/client resources if browsing huge queues; cap row count, use selectors, and close the browser when done.

**Never replace `QueueBrowser` with `MessageConsumer.receive()` just to peek.** `receive()` is a consuming operation and acknowledgment modes can confirm messages.

### 3.3. Limiting Browse Data in Artemis

Artemis provides address settings to cap messages per management page and attribute sizes extracted during browse:

```xml
<address-settings>
    <address-setting match="orders.#">
        <management-browse-page-size>100</management-browse-page-size>
        <management-message-attribute-size-limit>512</management-message-attribute-size-limit>
    </address-setting>
</address-settings>
```

- `management-browse-page-size` limits how many messages management resources browse per page; Artemis 2.57.0 docs list default 200.
- `management-message-attribute-size-limit` limits bytes of message attributes collected during browse; default 256 bytes. Too high a value can increase memory needed for displayed messages.
- These are management browse data limits; they do not replace producer payload limits or body access permissions.

Pattern `orders.#` must match the actual address using Artemis wildcard syntax. If a queue uses an address name different from its queue name, configure by **address**, not assuming queue name and address are always identical.

## 4. Move and Copy: Transferring or Duplicating Messages?

### 4.1. Move

Move transfers messages matching a selector from a source queue to a target queue:

```text
orders.incoming
  ├─ eventId=evt-101, eventType=OrderCreated
  ├─ eventId=evt-102, eventType=OrderCreated
  └─ eventId=evt-103, eventType=LegacySchema

Move selector:
  eventType = 'OrderCreated'
Target:
  orders.replay

After operation:
  orders.incoming: non-matching messages remain
  orders.replay:   evt-101, evt-102
```

Use move when you want to:

- Isolate malformed-schema messages to a quarantine queue.
- Transfer a group of messages to a specialized processing queue after consumer changes.
- Offload backlog from a troubled queue to restore priority flow.

Requirements:

- Target queue must exist or the broker must be allowed to create it per policy; production should provision explicitly.
- The administrative principal needs appropriate permissions on source and send/route permissions on target.
- Target queue must have compatible consumers, retention, and schema contract.
- Verify which metadata the provider operation preserves; do not assume all headers, priorities, expirations, and delivery metadata remain a byte-for-byte copy.
- After move, reconcile source/target counts and verify sample event IDs.

### 4.2. Copy

Copy adds a duplicate to the target queue while keeping the original message in source. Use for:

- Creating a copy for investigation or parser testing.
- Keeping source messages in the original queue while another team tests a consumer.
- Sending select messages to an archive queue with separate retention.

Copy carries the risk of **double business processing**. If both queues have production consumers, both may execute side effects for the same event. An archive queue does not automatically become an immutable backup; it remains a queue that consumers or operators can modify.

If long-term evidence is needed, export/back up to a controlled store with retention, checksums, encryption, and a restore procedure. Copying into a queue is only an operational copy.

### 4.3. Artemis Console: Move and Copy

In the queue Browse view:

1. Select verified messages.
2. Click **Move** and pick the target queue; Console deletes messages from source and adds them to target.
3. Click **Copy** to retain source messages and add copies to target.
4. Confirm the count and target queue before confirming the action.
5. Afterward, refresh both source and target queues and verify message IDs/event IDs.

Console can act on multiple selected messages, yet work should still be batched by incident and capacity. Do not select entire pages repeatedly without calculating actual message counts.

### 4.4. Artemis Management API: Move by Selector

Artemis `QueueControl` provides `countMessages(filter)` and `moveMessages(filter, otherQueueName, rejectDuplicates)`. The following example demonstrates the management message API via the Core client. Use only on lab brokers or inside approved workflows.

Maven dependency for Artemis Core client (choose version matching the broker):

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-core-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

The method takes an already-created `ClientSession` and `ClientRequestor`; the requestor is initialized with management address `activemq.management`:

```java
import org.apache.activemq.artemis.api.core.client.ClientMessage;
import org.apache.activemq.artemis.api.core.client.ClientRequestor;
import org.apache.activemq.artemis.api.core.client.ClientSession;
import org.apache.activemq.artemis.api.core.management.ManagementHelper;
import org.apache.activemq.artemis.api.core.management.ResourceNames;

static int moveMatchingMessages(
        ClientSession session,
        ClientRequestor requestor,
        String sourceQueue,
        String selector,
        String targetQueue) throws Exception {

    if (selector == null || selector.isBlank()) {
        throw new IllegalArgumentException(
                "Refusing an empty selector");
    }

    ClientMessage request = session.createMessage(false);
    ManagementHelper.putOperationInvocation(
            request,
            ResourceNames.QUEUE + sourceQueue,
            "moveMessages",
            selector,
            targetQueue,
            false);

    ClientMessage reply = requestor.request(request, 5_000L);
    if (reply == null) {
        throw new IllegalStateException(
                "Management operation timed out");
    }
    if (!ManagementHelper.hasOperationSucceeded(reply)) {
        throw new IllegalStateException(
                "Move rejected: " + ManagementHelper.getResult(reply));
    }

    return ((Number) ManagementHelper.getResult(reply)).intValue();
}
```

How to create the requestor:

```java
ClientSession session = sessionFactory.createSession(
        username, password,
        false,  // xa
        true,   // autoCommitSends
        true,   // autoCommitAcks
        false,  // preAcknowledge
        0);

try (ClientRequestor requestor =
             new ClientRequestor(session, "activemq.management")) {
    session.start();

    int moved = moveMatchingMessages(
            session,
            requestor,
            "orders.incoming",
            "eventType = 'OrderCreated' AND schemaVersion = 2",
            "orders.replay");

    System.out.println("Moved messages: " + moved);
}
// ClientRequestor.close() closes its request/reply resources and session.
```

`ResourceNames.QUEUE + sourceQueue` builds a resource name like `queue.orders.incoming`. The `moveMessages` operation takes selector, target queue name, and `rejectDuplicates` flag. The snippet passes `false`; if enabling duplicate rejection, understand the broker's duplicate detection mechanism and matching duplicate ID configuration.

**Permissions:** the user needs `manage` permission on the management address. If fine-grained management message RBAC is enabled, data-mutating operations require `edit` permission; `view` alone is insufficient. Never grant these admin permissions to ordinary business producers/consumers.

**Race condition:** preview count and move are two separate calls, not a single queue-locking transaction. If producers/consumers are active, actual counts can differ from preview. For large operations, stabilize ingress/consumers first and verify results afterward.

### 4.5. ActiveMQ Classic: Move/Copy via QueueViewMBean

ActiveMQ Classic exposes `QueueViewMBean` via JMX. The example assumes an authenticated `MBeanServerConnection` and exact broker name `broker-a`.

```java
import javax.management.JMX;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;

import org.apache.activemq.broker.jmx.QueueViewMBean;

public final class ClassicQueueOperations {

    public static int moveMatching(
            MBeanServerConnection mbeans,
            String brokerName,
            String sourceQueue,
            String selector,
            String targetQueue,
            int maxMessages) throws Exception {

        if (selector == null || selector.isBlank()) {
            throw new IllegalArgumentException(
                    "Refusing an empty selector");
        }
        if (maxMessages < 1) {
            throw new IllegalArgumentException(
                    "maxMessages must be positive");
        }

        ObjectName name = new ObjectName(
                "org.apache.activemq:type=Broker,brokerName="
                + ObjectName.quote(brokerName)
                + ",destinationType=Queue,destinationName="
                + ObjectName.quote(sourceQueue));

        QueueViewMBean queue = JMX.newMBeanProxy(
                mbeans, name, QueueViewMBean.class, true);

        return queue.moveMatchingMessagesTo(
                selector, targetQueue, maxMessages);
    }
}
```

Classic also provides:

- `copyMatchingMessagesTo(selector, targetQueue, maxMessages)` for bounded copy.
- `moveMessageTo(messageId, targetQueue)` and `copyMessageTo(messageId, targetQueue)` for a single message.
- `removeMatchingMessages(selector, maxMessages)` for filtered deletion; this is destructive.

The MBean `ObjectName` must match the real broker name and destination name. If names contain special characters, escape/quote properly per `ObjectName` syntax; never interpolate arbitrary user input into JMX strings.

## 5. Retry: Only Redrive Properly Classified Messages

### 5.1. Retry vs. Moving From DLQ

A Dead Letter Queue (DLQ) holds messages that exceeded redelivery policies or were routed to a dead-letter address per configuration. Before retrying, understand **why messages reached the DLQ**.

Broker retry has special semantics: returning messages to the **original queue** using source metadata retained by the broker. Move simply puts messages onto whatever queue the operator specifies.

| Situation | Appropriate Action | Why |
| --- | --- | --- |
| Consumer failed due to transient DB outage, DB recovered | Bounded retry | Can reprocess on original queue |
| Consumer failed due to unsupported schema version | Isolate/migrate payload first | Immediate retry will repeat the failure |
| Message sent to wrong destination | Move to right queue after verification | Original destination may not be the desired one |
| Need to test new consumer while preserving original DLQ | Copy select messages to a test queue | Preserves evidence in DLQ |
| Poison or permanently invalid message | Keep in quarantine or delete per retention/approval | Retry will cause a poison loop |

**Never retry an entire DLQ simply because a new release was deployed.** First verify the new release fixes the exact bug, the original destination exists, downstream dependencies are healthy, and consumers are idempotent.

### 5.2. Artemis: Retry One Message or a Filtered Group

Artemis `QueueControl` provides:

- `retryMessage(messageID)`: retries one DLQ message back to its original queue.
- `retryMessages()`: retries all messages on the DLQ back to their respective original queues.
- `retryMessages(filter)`: retries messages matching filter on the DLQ back to original queues.

These retry operations are **only appropriate for messages in a DLQ**. Do not call `retryMessages` on an ordinary business queue expecting generic redelivery.

Filters should rely on properties verified during browse. For example, if the application populated `eventType` and `schemaVersion`:

```sql
eventType = 'OrderCreated'
AND schemaVersion = 2
```

Before retrying, verify messages carry original destination metadata, event ID, and delivery count. If the original queue was deleted/renamed or no longer accepts the schema, do not run bulk retry.

### 5.3. ActiveMQ Classic: Retry via QueueViewMBean

Classic `QueueViewMBean` provides `retryMessage(messageId)` to move one DLQ message back to its original destination and `retryMessages()` to retry messages sent to the DLQ.

Single-message example:

```java
ObjectName dlqName = new ObjectName(
    "org.apache.activemq:type=Broker,brokerName="
    + ObjectName.quote("broker-a")
    + ",destinationType=Queue,destinationName="
    + ObjectName.quote("ActiveMQ.DLQ"));

QueueViewMBean dlq = JMX.newMBeanProxy(
        mbeanServerConnection,
        dlqName,
        QueueViewMBean.class,
        true);

boolean retried = dlq.retryMessage("ID:broker-a-12345-1:7:1:1");
if (!retried) {
    throw new IllegalStateException(
            "DLQ message was not retried");
}
```

`retryMessages()` in Classic is a bulk operation across the DLQ. Do not invoke it in standard runbooks without a message list, root cause, and approval covering the entire DLQ.

### 5.4. Controlling Retries to Avoid Poison Loops

Recommended procedure:

1. Browse the DLQ and categorize by error type, event type, schema version, timestamp, and original destination.
2. Confirm the root cause is fixed; e.g., DB recovered, new consumer supports the schema, or destination permissions were updated.
3. Pick **one canary message** with a clear event ID.
4. Retry that one message, then watch consumer logs, business results, and the original queue.
5. If the canary succeeds, retry a small batch using a reviewed filter.
6. Monitor redelivery count, DLQ ingress rate, queue age, and duplicate business effects.
7. Stop retrying immediately if messages return to DLQ or error rates rise.

Retry does not undo side effects that happened before a consumer crash. If a payment committed in the database while the ACK was lost, retrying the message can re-execute the payment. Consumers must be idempotent by business event ID.

### 5.5. Retry Does Not Automatically Fix Payloads

A DLQ message with a malformed body still has a malformed body after retry. If the payload must be repaired, execute a controlled workflow:

- Copy to a lab/quarantine queue to test transformation.
- Run a validator/schema migration on the copy and record old-to-new mappings.
- Produce a new message with explicit event ID/lineage or use an application-supported replay mechanism.
- Only after verifying output decide to retry/replay into the business queue.

Do not hand-edit payloads in Console and treat it as a reproducible migration. Console resend may create a new message from selected fields; it is not guaranteed to be an exact replica of the old message.

## 6. Purge: Deleting Messages, Not the Queue

### 6.1. Exact Scope of Purge

Purge deletes waiting messages inside **the selected queue**. The queue resource remains, along with its address binding and configuration.

| Operation | Messages | Queue Resource | Address |
| --- | --- | --- | --- |
| Artemis `QueueControl.removeAllMessages()` | Deletes all queue messages | Kept | Kept |
| Artemis `removeMessages(filter)` | Deletes messages matching filter | Kept | Kept |
| Artemis Console Purge | Deletes entire queue messages | Kept | Kept |
| Classic `QueueViewMBean.purge()` | Deletes entire queue messages | Kept | Kept |
| Delete Queue | Queue's messages removed with resource | Deleted | May remain if other queue bindings exist |
| Delete Address | Affects queues bound to address per operation/policy | May delete multiple queues | Deleted |

Artemis management APIs define null or empty filters on many filtered operations as **applying to all messages**. For example, `removeMessages("")` can wipe the entire queue. Never pass an uninitialized selector variable into a destructive API.

### 6.2. Mandatory Conditions Before Purge

Purge only when all of the following conditions are met:

- The queue is confirmed to be test/temporary or the business owner confirmed the data has no remaining value.
- Producer ingress is stopped/throttled so no new messages arrive during purge.
- Consumers and in-flight transactions are handled; delivering count is checked.
- Required evidence is saved: message IDs, counts, event IDs, incident/ticket, and deletion reason.
- If retention applies, data is exported/backed up per a verified, restorable procedure.
- Explicit approval exists for purge; the executor holds scoped permissions.
- Afterward, queue count is verified and producers/consumers re-enabled in order.

**Purge has no undo.** An ad-hoc copy of the journal directory while the broker is running is not automatically a consistent backup. Use a supported backup process for your broker version and test restores in an isolated environment.

### 6.3. Artemis: Filtered Delete API and Full-Queue Purge

With Artemis, prefer selector-based operations if only a subset of messages needs cleanup:

```java
// QueueControl.removeMessages(String filter) -> count of removed messages.

String selector =
        "eventType = 'TestEvent' AND testRunId = 'run-2026-11-17'";

// Never invoke with null or blank string.
if (selector == null || selector.isBlank()) {
    throw new IllegalArgumentException(
            "Refusing an unbounded delete");
}
```

`QueueControl.removeMessages(selector)` returns the count of removed messages. To purge the entire queue, Console has a **Purge** button or the `removeAllMessages()` API; that action must sit under separate change approval.

### 6.4. Classic: Purge via JMX

```java
ObjectName queueName = new ObjectName(
    "org.apache.activemq:type=Broker,brokerName="
    + ObjectName.quote("broker-a")
    + ",destinationType=Queue,destinationName="
    + ObjectName.quote("LAB.TEST.QUEUE"));

QueueViewMBean queue = JMX.newMBeanProxy(
        mbeanServerConnection,
        queueName,
        QueueViewMBean.class,
        true);

// Run only after approval and preflight.
// queue.purge(); // Deletes all waiting messages in the queue.
```

For filtered removal, Classic provides `removeMatchingMessages(selector)` and an overload accepting `maximumMessages`. Use a specific selector, cap the maximum count, and verify the returned count; never use `purge()` as a substitute for cleanup by event type.

## 7. Safe Operational Procedures by Action Type

### 7.1. Browse/Investigation

1. Select the right broker, queue/address, and environment.
2. Read queue depth, consumer count, delivering/in-flight, and oldest message age.
3. Browse using a narrow selector; open bodies only as necessary.
4. Record message ID/event ID and required metadata in a secure incident record.
5. Classify whether messages are valid, schema-invalid, transient errors, or unhandled data.
6. Do not ACK messages during investigation.

**Done when:** evidence identifies which group messages belong to and the owner confirms the next action.

### 7.2. Move to Quarantine

1. Create/verify the quarantine queue has suitable retention, permissions, and consumer state.
2. Preview count with selector; browse a few messages to confirm the selection set.
3. Stop ingress or stabilize the queue if exact accounting is required.
4. Move by selector in small batches.
5. Record the count reported moved by the API.
6. Verify source decreased and quarantine increased accordingly; reconcile sample event IDs.
7. Enable quarantine consumers only after a data-handling policy is decided.

**Done when:** bad messages are isolated and can no longer be picked up unexpectedly by business consumers.

### 7.3. Retry From DLQ

1. Browse DLQ and group messages by original destination, error reason, and schema version.
2. Verify the original queue still exists, has healthy consumers, and supports the payload.
3. Fix the root cause and deploy/canary the updated consumer first.
4. Retry one message; observe business outcomes, not just queue count.
5. Retry a small filtered batch; stop if DLQ ingress climbs or duplicates appear.
6. Verify DLQ drops, original queue receives messages, consumers ACK, and business state is right.

**Done when:** messages are processed successfully by the business logic, not merely moved out of the DLQ.

### 7.4. Purge a Test Queue

1. Owner confirms the queue belongs to a test run and data may be deleted.
2. Stop test producers/consumers; confirm delivering/in-flight is 0.
3. Record queue count and event ID lists needed as evidence.
4. Execute purge via Console or JMX/management API in the lab broker.
5. Re-read queue count and confirm it equals 0.
6. Confirm other queues on the same address are unaffected.
7. Record actor, timestamp, ticket, broker, queue, and outcome in the audit log.

**Done when:** the queue still exists with intact config, holds no messages within purge scope, and other queues remain unchanged.

## 8. Data Protection and Administrative Access Control

### 8.1. Separating Browse, Move/Retry, and Purge Permissions

Do not assign the same broad admin account to dashboards, investigators, and data deleters.

| Role | Appropriate Permissions | Should Not Have |
| --- | --- | --- |
| **Observer** | View metrics, browse metadata within scope | Purge, delete queue, modify config |
| **Incident analyst** | Controlled body browse, copy to quarantine/test | Bulk purge, broker administration |
| **Operator** | Move/retry on designated queues, pause/resume per runbook | Delete arbitrary queues/addresses |
| **Data custodian** | Approve/export/retention, verify backups | Unilateral business replay |
| **Broker admin** | Manage resources and permissions, destructive actions with approval | Using admin credentials inside business apps |

### 8.2. Artemis Security

Artemis defines distinct permissions:

- `browse`: inspect messages on queues bound to matching addresses.
- `consume`: receive messages from queues.
- `manage`: invoke management operations via the management address.
- `view` and `edit`: separate read-only management operations from data-mutating operations when fine-grained management RBAC is enabled.

Example security-setting snippet (merge into existing `security-settings` in `broker.xml`):

```xml
<security-settings>
    <security-setting match="ops.quarantine.#">
        <permission type="browse" roles="ops-observer,ops-operator"/>
        <permission type="consume" roles="quarantine-worker"/>
        <permission type="send" roles="ops-operator"/>
        <permission type="manage" roles="ops-operator,broker-admin"/>
    </security-setting>
</security-settings>
```

This example only illustrates permissions on the quarantine address. It does not automatically grant JMX/Console access to every MBean, nor is it a complete user/role configuration. When fine-grained management message RBAC is enabled, browse/list operations require `view`, while move/remove/retry require `edit` alongside `manage` on the management address per broker config.

### 8.3. Classic Authorization and JMX

In Classic, destination authorization typically uses `read`, `write`, and `admin` per queue/topic. Those govern destination access; calling JMX `QueueViewMBean.purge()`/`moveMessageTo()` must be protected separately at the JMX management plane.

- Do not assume a user with queue `read` is allowed to invoke JMX purge.
- Never expose remote JMX/RMI publicly.
- Use dedicated operator JMX roles, authentication/TLS/firewall, and auditing.
- For Classic Web Console, restrict accounts and network paths; never share admin accounts inside scripts.

### 8.4. Protecting Message Content

Browsing can expose PII, access tokens, payment details, or identifying data. Apply these safeguards:

- Do not paste message body screenshots/exports into public tickets or unauthorized chats.
- Access message bodies only when metadata is insufficient for investigation.
- Redact secrets before saving evidence; keep hashes/event IDs for reconciliation.
- Limit the number of browsed messages and retention of copies.
- Archive/quarantine queues require explicit encryption, ACLs, retention, and ownership.
- Audit who viewed/copied/moved/retried/purged; never log credentials or full bodies.

## 9. Verifying Results and Post-Operation Reconciliation

Do not rely solely on an "operation succeeded" response. Compare **before and after** across source, target, and business consumers.

| Metric | Before Operation | After Operation Check |
| --- | --- | --- |
| Source queue count | Pre-mutation snapshot | Decreases by exact selected scope |
| Target queue count | Initial snapshot | Increases roughly by moved/copied count; factor in active consumers |
| Delivering/in-flight | May be non-zero | No messages left stranded by active consumers |
| DLQ count | Baseline | Drops on successful retry; may climb again if bug persists |
| Messages acknowledged | Baseline counter | Increases after consumer processing, not merely after move |
| Business event IDs | Selected list | Clearly completed, rejected, or pending |
| Duplicate effects | Baseline by event ID | No unexpected increase |
| Audit log | Ticket/actor/scope | Records actual counts and outcome |

A successful move only proves the broker transferred messages; it **does not** prove business consumers processed them. A successful retry only proves the broker redrove messages; it **does not** prove business transactions committed.

If source drops by 100 while target rises by only 90, do not jump to "10 messages were lost": target consumers may have consumed them immediately, duplicate rejection may have triggered, or concurrent queue activity occurred. Reconcile message IDs/event IDs, delivering count, and application logs.

## 10. Hands-On Lab on a Test Broker

**Setup:** one Classic or Artemis test broker; queues `lab.orders`, `lab.quarantine`, test DLQ; a producer sending messages with `eventId`, `eventType`, and `schemaVersion` properties. Never use real production data.

### Lab A — Non-Consuming Browse

1. Send 5 messages to `lab.orders`.
2. Use Console Browse or Java `QueueBrowser` with selector `eventType = 'OrderCreated'`.
3. Read message ID and event ID of 2 messages.
4. Browse again; queue count must still be 5 if no other consumers are running.
5. Run `receive()` in a separate test to compare; verify `receive` consumes messages.

**PASS:** understand browse does not ACK, selectors filter only headers/properties, and browse results can shift if consumers run concurrently.

### Lab B — Move by Selector

1. Produce 2 messages with `schemaVersion=1` and 3 messages with `schemaVersion=2`.
2. Preview count for `eventType = 'OrderCreated' AND schemaVersion = 1`.
3. Move only the schema 1 group to `lab.quarantine`.
4. Verify source still has 3 messages and target has 2 messages (with no target consumer running).
5. Browse target and reconcile event IDs.

**PASS:** source decreases by the exact selected set; target receives exact messages; schema 2 is untouched.

### Lab C — Copy and Duplicate Risk

1. Copy one message from `lab.orders` to test queue `lab.copy`.
2. Browse both queues; verify the original message stays in source.
3. Run test consumers on both queues to observe the same event ID processed twice.
4. Use an idempotency key/event ID to prevent duplicate business side effects.

**PASS:** distinguish copy from move and understand why two queues with active consumers can cause duplicate business processing.

### Lab D — Retry One DLQ Message

1. Have a test consumer intentionally reject/roll back a message until it lands in DLQ per lab policy.
2. Browse DLQ; record original destination, event ID, delivery metadata, and failure reason.
3. Fix the consumer bug, then retry one message.
4. Verify the message returns to the original queue, the consumer processes it, and the business event finishes.
5. Test retrying before fixing the bug; observe the message returning to DLQ.

**PASS:** retry only after fixing root cause; understand retry does not guarantee exactly-once side effects.

### Lab E — Approved Purge

1. Create queue `lab.purge` containing only test messages.
2. Stop producers/consumers, confirm delivering/in-flight equals 0.
3. Record queue count and event ID list needed for evidence.
4. Run purge via Console or JMX/management API on the lab broker.
5. Confirm the queue still exists while message count equals 0.
6. Confirm other queues on the same broker are unaffected.

**PASS:** distinguish purging a queue from deleting a queue/address; save audit evidence and enforce strict scope.

## 11. Troubleshooting Operational Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Browse misses expected messages | Wrong property type in selector, queue differs from address, or consumer already took messages | Verify queue, selector, consumer/in-flight, and browse timing |
| Move returns 0 messages | Selector mismatch, messages already dispatched, or wrong source queue | Browse message IDs/properties, check in-flight |
| Move reports target queue does not exist | Queue not provisioned or misspelled | Create/verify target per policy and ACL |
| Move succeeded but consumers do not receive | Target queue lacks consumers, queue paused/disabled, or routing mismatch | Check queue state, consumers, and routing type |
| Copy causes double business execution | Both source and target have consumers processing the same event | Stop one consumer, enforce idempotency by event ID |
| Retry does not return message to original queue | Missing original destination metadata, original queue changed, or operation not run on DLQ | Browse DLQ metadata, check DLQ configuration and API/provider version |
| Retried message goes right back to DLQ | Root cause unfixed or new consumer still failing | Stop bulk retry, check stack trace/schema/dependencies |
| Purge did not clear all messages | Producers still sending, consumers/in-flight active, or narrow selector scope | Freeze ingress, check delivering count and API scope |
| Purge deleted valid data | Wrong queue, null/empty selector, or missing approval | Halt action, evaluate restore/backup and incident response |
| JMX operation denied | Missing JMX role or wrong `ObjectName` | Verify broker name, destination name, and RBAC |
| Artemis management message denied | Missing `manage`, `view`/`edit`, or wrong `ResourceNames` | Check security settings and `ResourceNames` |
| Count preview differs from moved count | Queue changed during operation or concurrent consumers | Reconcile event IDs, freeze workload, and batch |
| Console cannot browse body | Unsupported message type or low attribute limit | Read metadata, use an appropriate client, do not blindly remove limits |

## 12. Checklist Before Closing an Incident/Change

- [ ] Right broker, node, environment, address, and queue verified.
- [ ] Owner and goal confirmed: browse, move, copy, retry, or purge.
- [ ] Explicit selector previewed and property types checked.
- [ ] Consumer/in-flight counts, producer ingress, and open transactions inspected.
- [ ] Target queue provisioned with right permissions, capacity, and consumer policy.
- [ ] Move/copy/retry scoped to a small canary batch before scaling up.
- [ ] Retry restricted to DLQ; original destination and root cause verified.
- [ ] Purge has approval, backup/evidence, frozen ingress, and zero in-flight confirmed.
- [ ] No null/empty filters passed outside approved full-queue purge plans.
- [ ] Browse permissions separated from destructive permissions; actor, selector, IDs, and counts audited.
- [ ] Source/target/DLQ counts and event IDs checked post-operation.
- [ ] Business consumers verified successful processing; not relying solely on operation return count.
- [ ] Duplicates/idempotency, PII, and retention reviewed.
- [ ] Rollback/restore runbook ready if outcomes diverge from expectations.

## References

1. [Apache Artemis — Management API](https://artemis.apache.org/components/artemis/documentation/latest/management.html): `QueueControl`, browse, move, retry, remove, and management messages.
2. [Apache Artemis — QueueControl Javadoc 2.57.0](https://artemis.apache.org/components/artemis/documentation/javadocs/javadoc-latest/org/apache/activemq/artemis/api/core/management/QueueControl.html): signatures for `moveMessages`, `retryMessage`, `retryMessages`, `removeMessages`, and `browse`.
3. [Apache Artemis Console — Browsing Messages](https://artemis.apache.org/components/artemis-console/documentation/latest/): Browse, filter, move, copy, resend, delete, and purge.
4. [Apache Artemis — Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): `management-browse-page-size` and `management-message-attribute-size-limit`.
5. [Apache Artemis — Authentication & Authorization](https://artemis.apache.org/components/artemis/documentation/latest/security.html): `browse`, `consume`, `manage`, `view`, and `edit`.
6. [ActiveMQ Classic 5.17 — QueueViewMBean API](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/jmx/QueueViewMBean.html): `moveMessageTo`, `moveMatchingMessagesTo`, `retryMessage`, `retryMessages`, and `purge`.
7. [ActiveMQ Classic — JMX](https://activemq.apache.org/components/classic/documentation/jmx): MBean `ObjectNames` and administrative permissions.
