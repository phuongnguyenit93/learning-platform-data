# Analyzing, Fixing, and Replaying DLQs with Duplicate Control

> **Chapter:** Redelivery and DLQ  
> **Scope:** Apache ActiveMQ Artemis and ActiveMQ Classic via Java/JMS. Focuses on investigation procedures, remediation decisions, choosing how to **replay (redrive)** messages from a Dead Letter Queue, and protecting against duplicate business effects.

A message that has entered a Dead Letter Queue (DLQ) does not automatically become "a message safe to rerun." It may contain bad data, have already succeeded in an external system while losing its ACK, carry an obsolete destination, or have passed its business deadline. Simply clicking "Move all to original queue" risks causing a storm of repeated errors, delivering messages to the wrong subscriber, or executing a payment twice.

**Core principle of this lesson:** A DLQ is an **investigation and decision queue**, not an infinite retry queue. Every replay must answer **why the message failed, what was fixed, what prior side effects occurred, where it should be replayed, how much duplication is tolerable, and how to know when to stop**.

## 1. Distinguishing Automatic Retry from DLQ Replay

Suppose a worker processing queue **billing.payment.commands.v1** fails. The broker can perform several redeliveries per policy. Once dead-letter conditions are met, the message leaves the source queue's normal processing path.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Business queue"]
    Q --> C["Consumer"]
    C -->|Processing succeeded + ACK| OK["Completed"]
    C -->|Rollback / unacknowledged| R["Redelivery policy"]
    R -->|Retries left| Q
    R -->|Threshold reached| D["DLQ"]
    D --> I["Investigate root cause"]
    I --> F["Fix + approve"]
    F --> X["Bounded replay"]
    X --> Q
~~~

| Term | Who decides? | Where is the message? | Requires human/approval? |
|---|---|---|---|
| **Redelivery** | Broker/client per ACK/transaction and policy | Usually still on original queue/flow | Not necessarily |
| **Moving to DLQ** | Dead-letter policy after failed processing attempts | Separate queue for isolation | Requires observation and triage |
| **Replay / redrive** | Runbook or admin tooling | Moved from DLQ to selected processing flow | Should be controlled, especially for real data |
| **Reconcile** | Business/reconciliation logic | May need no message sent at all | Mandatory when side-effect outcome is unknown |

**Presence in a DLQ does not prove business logic never succeeded.** The consumer could have committed to a database or succeeded with a payment provider yet lost the connection before JMS ACK. Thus replay must be treated as an **additional potentially duplicate delivery**, never a "first-time execution."

This lesson does not dive back into recalculating redelivery counts. Its focus is what must happen **after a message is in the DLQ**.

## 2. Investigation Procedure: Read First, Without ACKing or Deleting

The first step is not calling **receive()** with an `AUTO_ACKNOWLEDGE` consumer just to "inspect contents." When `receive` returns successfully, the message may already be acknowledged and vanish from the DLQ. To inspect, prefer read-only **browse** features in the console, management APIs, or **JMS QueueBrowser**.

### 2.1. Evidence That Must Be Retained

A minimum DLQ investigation record includes:

| Group | Data to record | Why it is needed |
|---|---|---|
| **Source identity** | Broker/node, DLQ name, original address, original queue/subscription, DLQ entry time | Avoid replaying to the wrong receiving path |
| **JMS info** | JMSMessageID, JMSTimestamp, JMSExpiration, JMSCorrelationID, JMSRedelivered, relevant properties | Explain message context and processing constraints |
| **Business identity** | commandId/eventId, orderId, paymentAttemptId, tenantId where applicable | Deduplication and impact reconciliation |
| **Root cause** | Exception, error code, shortened stack trace, delivery count, consumer/schema version | Distinguish transient failures from data bugs |
| **Side-effect status** | Did DB commit? Was payment/fulfillment/email already executed? | Decide whether replay is permitted |
| **Remediation plan** | Code or data fix, target destination, message count, replay batch ID, approver | Audit and rollback |
| **Post-replay proof** | Count moved, succeeded, returned to DLQ, business outcome | Close incident based on facts |

**Depending on product and version**, DLQ messages may carry internal properties about original address/queue. On Artemis, internal metadata such as **_AMQ_ORIG_ADDRESS** and **_AMQ_ORIG_QUEUE** can appear on messages moved via appropriate broker/admin paths. Never assume those properties always exist, keep identical formatting, or survive across AMQP/bridges. If metadata is missing or ambiguous, verify origin via broker management, routing config, and logs before replaying.

**Never treat JMSXDeliveryCount as an immutable truth across DLQ → replay**: on a newly sent message or different queue, delivery counts can change/reset per provider. Maintain a separate admin-tracked **replayAttempt** and correlate audit logs.

### 2.2. Browsing with Java/JMS Without Removing Messages

JMS 1.1/2.x `QueueBrowser` example using **javax.jms**; works with corresponding Artemis or Classic JMS clients:

~~~java
import java.util.Enumeration;
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;

public final class DlqBrowse {
    public static void browse(ConnectionFactory factory)
            throws Exception {
        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
            try {
                connection.start();
                Queue dlq = session.createQueue("DLQ.billing.payment");
                QueueBrowser browser = session.createBrowser(dlq);
                try {
                    Enumeration<?> entries = browser.getEnumeration();
                    int inspected = 0;

                    while (entries.hasMoreElements() && inspected < 20) {
                        Message message = (Message) entries.nextElement();
                        System.out.println(
                            "JMSMessageID=" + message.getJMSMessageID()
                            + " commandId="
                            + message.getStringProperty("commandId"));
                        inspected++;
                    }
                } finally {
                    browser.close();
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

**QueueBrowser does not ACK or remove messages from the DLQ.** However, browsing **is not a transactional snapshot**: other consumers/admins can delete or move messages concurrently, and providers may limit pagination. Use a browser for small samples; when a DLQ holds hundreds of thousands of messages, use management APIs, filters, statistics, and bounded metadata export tools.

Never print entire bodies containing PII, secrets, or payment data into logs. When preserving evidence, use access-controlled storage and hashes/IDs rather than replicating raw payloads everywhere.

## 3. Classify the Root Cause Before Fixing

A DLQ only tells you **the previous processing path failed**, not whether the fault lies in producer, consumer, broker, or data.

| Classification | Indicators | Right action | Replay immediately? |
|---|---|---|---|
| **Transient dependency** | Database/API timeout, brief disconnect; dependency now healthy | Verify downstream recovery and rate-limit | Possible, after checks |
| **Consumer bug** | NullPointerException, parser bug, bad deployed version | Fix code, regression-test, deploy compatible consumer | **No** before deploying fix |
| **Incompatible schema** | Missing fields, new enum, old JSON version | Fix compatibility or perform authorized data migration | Only after validation |
| **Poison message** | A specific message causes consumer to fail repeatedly | Isolate, determine data contract, decide discard/repair | No bulk replay |
| **Wrong routing/ACL** | Message sent to wrong queue, missing user permissions, missing subscription | Fix topology/config/permissions within exact scope | Only once route is proven valid |
| **Work succeeded but ACK lost** | DB/provider has result; message still redelivered to DLQ | Reconcile by business key; ACK/mark complete with verification | **Do not replay side effects** |
| **Obsolete data** | Order canceled, message expired, schema retired | Evaluate audited close/reject | Usually no |
| **DLQ from misconfig** | Max-delivery too low, security glitch, DLQ loop | Fix policy, determine impact scope | After testing |

### 3.1. Mandatory Business Questions for Side-Effecting Messages

A **ChargePayment(paymentAttemptId=pay-741)** command sits in the DLQ. Before replaying, answer:

1. Has the payment provider already recorded **pay-741**?
2. If recorded, is the status **SUCCEEDED / DECLINED / PENDING / UNKNOWN**?
3. Has the internal database durably saved the outcome?
4. Does the consumer use an **idempotency key** compatible with the provider?
5. Is any other consumer or manual operation currently processing **pay-741**?

If you cannot answer, **mark it for reconciliation** rather than clicking replay and hoping the broker "won't send twice." The broker has no awareness of external payment side effects.

## 4. Fix the Right Layer: Code, Configuration, or Data?

There are three common types of changes; each requires different evidence.

### 4.1. Fixing Consumer Code

For instance, an old consumer only understands **schemaVersion=1**, while producers emit **schemaVersion=2**. Preferred path:

1. Confirm the **contract** and parser error using a sanitized payload.
2. Release a consumer supporting both old and new versions or a clear schema transformation.
3. Write tests covering the identified failing message.
4. Canary-test the consumer on a lab queue—never use the real DLQ as a parser sandbox.
5. Replay only after metrics/error rates confirm the fix works.

**Do not edit original payloads just to mask a consumer bug that will recur on every future message.** If the root cause is code, fixing code prevents generating new DLQ entries.

### 4.2. Fixing Broker or Downstream Configuration

Examples: wrong DLQ address, missing credential permissions, exhausted connection pool, aggressive redelivery interval overloading downstream, payment endpoint down.

After fixing, prove with **a separate test message** that the consumer completes its transaction and ACKs; then replay **one approved real message** and observe end-to-end. If the same error persists, stop immediately instead of pushing the whole backlog back onto the queue.

### 4.3. Repairing a Data-Corrupted Message

Repair a payload only when you know the **exact valid value from an authoritative source**. For example, an older record lacks **currency**, yet the order database confirms **VND**; you can create a new message with the approved currency.

Never guess financial values from config defaults or queue names. For incorrect **amountMinor** values, never "round and replay" without a formal business decision or refund/reconciliation workflow.

When repairing:

- Preserve **commandId/eventId/paymentAttemptId** if it remains the same logical operation.
- Record **repairReason, repairVersion, replayOperationId**, source message identity, and approver in an audit store.
- Create a **new message** via the appropriate JMS API; never assume you can mutate body or protected headers on a received message and send it as-is.
- Do not blindly copy **JMSMessageID**, **JMSRedelivered**, **JMSXDeliveryCount**, **JMSExpiration**, **JMSReplyTo**.
- Verify destination, schemaVersion, TTL, delivery mode, and routing properties before sending.
- Do not loop endlessly if the same message returns to the DLQ; cap `replayAttempt` at the **business/runbook level**.

### 4.4. Cases That Must Be Closed Without Replaying

Some messages should be handled via **audited rejection** or **reconciliation** instead of replay:

- A payment charge command already completed at the provider.
- The order is canceled and the command is no longer valid.
- Data violates schema with no authoritative source to recover it.
- Message missed its processing deadline and work was already compensated or superseded.
- Payload contains data subject to regulatory deletion and may no longer be retained.

**Deleting a DLQ message** is valid once procedures are satisfied, provided decision evidence and approver are recorded. Never bulk-purge just to "make dashboards look green."

## 5. Choosing a Redrive Strategy: Move Message or Create Repaired Message?

Not every message in the DLQ can be returned to the source queue with the same tool.

| Approach | When appropriate | Advantages | Risks |
|---|---|---|---|
| **Broker-native retry/move** by selected IDs | Payload valid, consumer/downstream bug fixed | Preserves broker metadata and source routing | Can requeue incorrectly if original route/queue is gone; product-specific semantics |
| **Consume DLQ + build repaired message + send in JMS transaction** | Payload requires approved transformation per contract | Explicit per-message validation and audit | Creates new message, changes provider ID; must manage TTL/ACL/routing |
| **Rebuild from business source/outbox** | DLQ payload untrustworthy or message too stale | Uses verified data and latest schema version | Can duplicate side effects without stable business IDs |
| **Do not replay, only reconcile/close** | Work already done or command invalid | Avoids unnecessary duplicate deliveries | Requires storing evidence and a formal close workflow |

### 5.1. Artemis: Distinguish Original Address from Original Queue

Artemis routes via **address** and bound queues. If the original message belonged to a **MULTICAST topic** and only one subscription queue failed and entered the DLQ, **republishing to the MULTICAST address** will send another event to **every subscription**, including teams that already processed it successfully.

~~~text
Address orders.events.v1   [MULTICAST]
    ├── inventory.subscription     processed successfully
    └── notification.subscription  moved its copy to DLQ

Naive replay: republish to orders.events.v1
    ├── inventory gets another event!    ← unintended
    └── notification gets another event
~~~

Therefore choose appropriately:

- **Retry to the exact original subscription queue** using a supported broker admin operation after inspecting metadata.
- **Rebuild and publish to the shared address** only if *all* downstreams have proper idempotency and doing so is intentional.
- **Deliver a repaired copy specifically to the failed consumer** via a dedicated receiving route.

**Never assume original address = original queue** across all topologies. With a single-queue ANYCAST setup, sending to the original JMS Queue is simpler, yet you must still verify the queue/address binding.

### 5.2. Where Do Artemis and Classic Differ?

**Artemis:** uses address/queue with DLQ attached via `dead-letter-address`; management typically offers browse and move/retry references by message or filter. Verify **version-specific** behavior and queue scope, especially with wildcards/multicast. Never guess queue names solely from an address.

**ActiveMQ Classic:** dead-letter strategies and destinations are configured via XML/JMX/console; deployments may use shared **ActiveMQ.DLQ** or individual per-policy DLQs. With a shared DLQ, seeing **ActiveMQ.DLQ** does not tell you all messages share the same origin. Verify metadata and target destination before moving.

Even when a console reports "move" succeeded, **check counters and business consumers**—do not treat an admin move as an ACK or completed business processing.

## 6. Configuring Artemis for a Traceable DLQ Lab

An illustrative config for a **lab broker** with an ANYCAST queue and dedicated DLQ:

~~~xml
<!-- Fragment inside <address-settings> of broker.xml -->
<address-settings>
    <address-setting match="billing.payment.commands.v1">
        <dead-letter-address>DLQ.billing.payment</dead-letter-address>
        <max-delivery-attempts>3</max-delivery-attempts>
        <redelivery-delay>2000</redelivery-delay>
    </address-setting>
</address-settings>
~~~

~~~xml
<!-- Fragment inside <addresses> of broker.xml -->
<addresses>
    <address name="billing.payment.commands.v1">
        <anycast>
            <queue name="billing.payment.commands.v1"
                   durable="true"/>
        </anycast>
    </address>

    <address name="DLQ.billing.payment">
        <anycast>
            <queue name="DLQ.billing.payment"
                   durable="true"/>
        </anycast>
    </address>
</addresses>
~~~

**Exact scope explanation:**

- **max-delivery-attempts=3** is the retry/delivery policy enforced by the broker before dead-lettering; do not use this number as the **allowed manual replay limit**.
- **redelivery-delay=2000** is the configured delay (ms), not a promise that messages always return in exactly 2 seconds.
- **dead-letter-address** designates the dead-letter destination. Depending on routing and bindings, a target queue must actually receive the message; declaring an address name alone is not enough to store messages in a DLQ.
- The DLQ here is a durable resource; enforce restricted access, retention, alerts, storage limits, and clear ownership.
- Some Artemis versions support auto-creating DLQ resources, whereas here we **provision explicitly** to avoid relying on defaults/versions.

**Never point a DLQ back to the business address** or form an endless DLQ → same failing consumer loop. If replays keep failing, messages return to the DLQ and replay counts climb; enforce a **hard limit** independent of `max-delivery-attempts`.

## 7. Controlled Replay Runbook

Apply this procedure for **real DLQ batches**, even when a single message looks simple.

### 7.1. Mandatory Steps

1. **Scope:** select exact broker, DLQ, original queue/subscription, tenant, and time window; avoid overly broad wildcards.
2. **Stop the bleeding:** fix code/config/downstream, confirm running consumer versions, pause incoming DLQ triggers if needed.
3. **Read and inventory** via browse/management, filtering by business ID and failure category. Never use an `AUTO_ACK` consumer just to read.
4. **Reconcile side effects:** check DB/provider by `commandId`/`paymentAttemptId`; tag **ALREADY_DONE / SAFE_TO_RETRY / NEEDS_REPAIR / UNKNOWN**.
5. **Approve:** record change/incident ID, owner, target ID list, remediation method, and execution window.
6. **Pick method:** native retry to exact original queue, validated transform, or reconcile/close without publishing.
7. **Enable duplicate guards:** verify unique constraints/inbox, downstream idempotency keys, absence of competing replayers, and replay cap.
8. **Dry-run:** validate schema, original destination, counts, and safety checks; do not call send during dry-run.
9. **Canary:** replay **1 message or a tiny batch**, inspect business outcome and watch for DLQ loops.
10. **Roll out in batches:** cap rate, batch size, concurrency, and total count; enforce automatic abort thresholds.
11. **Reconcile counts:** selected, replayed, remaining in DLQ, in-flight, returned to DLQ, completed, and rejected.
12. **Close incident:** store audit, fix evidence, outcomes, and dispositions for any remaining messages; never bulk-purge to hide errors.

### 7.2. Per-Message State Machine

~~~mermaid
stateDiagram-v2
    [*] --> QUARANTINED
    QUARANTINED --> INVESTIGATING: investigate
    INVESTIGATING --> RECONCILING: unclear side effects
    INVESTIGATING --> READY: data / consumer fixed
    INVESTIGATING --> CLOSED_NO_REPLAY: no longer valid
    RECONCILING --> READY: confirmed safe
    RECONCILING --> CLOSED_NO_REPLAY: already succeeded
    READY --> APPROVED: approve list + IDs
    APPROVED --> REPLAYING: run canary / batch
    REPLAYING --> VERIFIED: business success verified
    REPLAYING --> QUARANTINED: failed again / limit
    VERIFIED --> [*]
    CLOSED_NO_REPLAY --> [*]
~~~

These are **custom operational states**, not JMS headers or built-in ActiveMQ states. Persist state in a durable **replay ledger** so two operators never replay the same message simultaneously.

### 7.3. Example Abort Thresholds

A pre-configured batch can abort when:

- Any **already-processed** command shows signs of executing side effects a second time.
- The canary message returns to the DLQ with **the same root cause**.
- Error rate exceeds an approved threshold, or live latency/queue age spikes sharply.
- `replayAttempt` for any business ID hits its limit.
- A mismatch appears between messages ACKed from the DLQ and messages successfully routed to target.
- Operators detect original queue/subscription mismatches against the routing contract.

Specific thresholds depend on workload and SLOs. There is no universal safe replay count across all ActiveMQ workloads.

## 8. Java/JMS Example: Repairing and Moving One Message in a Transaction

Example for **Artemis ANYCAST** from Section 6. The lab assumes a legacy **ChargePayment** record is missing **currency**, while the authoritative order source confirms the currency to supply. The code requires the operator to pass the **approved currency**; the program itself **does not inspect the source database**.

**Strict boundary:** never use directly with real money; this demonstrates operating on **exactly one message** to preserve business IDs, select via selector, repair payload, send a new message, and ACK the DLQ message within **one JMS transaction on the same broker/provider**.

### 8.1. Prerequisites Before Running

- Artemis lab broker with existing ANYCAST queues **DLQ.billing.payment** and **billing.payment.commands.v1**; account has consume on DLQ and send on source queue.
- Uses **artemis-jms-client** compatible with **javax.jms** (JMS 2.x) and Jackson **jackson-databind**; if your project uses **jakarta.jms**, swap client and imports consistently.
- DLQ message is a JSON **TextMessage**, carrying JMS property **commandId** for the selector, and a body with **type=ChargePayment**, matching **commandId**, **schemaVersion=1**, and missing **currency**.
- Business ID has been reconciled: no blocking side effects exist, and **currency** comes from an authoritative source.
- No other replayer is touching the selected message; a dedicated `replayOperationId` is assigned for audit.
- Before sending, verify the original publish's **_AMQ_DUPL_ID** and duplicate detection policy; never copy the old duplicate ID verbatim onto the replayed message.

### 8.2. Sample Program

~~~java
import java.util.regex.Pattern;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ReplayOnePaymentDlq {
    private static final String DLQ = "DLQ.billing.payment";
    private static final String TARGET = "billing.payment.commands.v1";
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9._:-]{1,80}");
    private static final Pattern CURRENCY =
        Pattern.compile("[A-Z]{3}");
    private static final ObjectMapper JSON = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: <approvedCommandId> <approvedCurrency> "
                + "<replayOperationId>");
        }

        String commandId = args[0];
        String approvedCurrency = args[1];
        String replayOperationId = args[2];

        requireMatch(commandId, SAFE_ID, "commandId");
        requireMatch(approvedCurrency, CURRENCY, "currency");
        requireMatch(replayOperationId, SAFE_ID, "operation ID");

        ConnectionFactory factory = new ActiveMQConnectionFactory(
            required("MQ_URL"));

        try (JMSContext ctx = factory.createContext(
                required("MQ_USER"),
                required("MQ_PASSWORD"),
                JMSContext.SESSION_TRANSACTED)) {

            Queue dlq = ctx.createQueue(DLQ);
            Queue destination = ctx.createQueue(TARGET);

            // Process only the approved commandId.
            // Never concatenate arbitrary input directly into a JMS selector.
            String selector = "commandId = '" + commandId + "'";
            JMSConsumer source = ctx.createConsumer(dlq, selector);

            try {
                Message original = source.receive(3000);
                if (original == null) {
                    System.out.println("No matching DLQ message");
                    return;
                }

                if (!(original instanceof TextMessage)) {
                    throw new IllegalStateException(
                        "DLQ item is not a TextMessage");
                }
                if (!commandId.equals(
                        original.getStringProperty("commandId"))) {
                    throw new IllegalStateException(
                        "DLQ commandId mismatch");
                }

                String oldMessageId = original.getJMSMessageID();
                String oldText = ((TextMessage) original).getText();
                JsonNode parsed = JSON.readTree(oldText);

                if (!(parsed instanceof ObjectNode)) {
                    throw new IllegalStateException(
                        "Expected JSON object");
                }

                ObjectNode data = (ObjectNode) parsed;

                if (!"ChargePayment".equals(
                        data.path("type").asText())) {
                    throw new IllegalStateException(
                        "Unexpected command type");
                }
                if (!commandId.equals(
                        data.path("commandId").asText())) {
                    throw new IllegalStateException(
                        "Payload commandId mismatch");
                }
                if (data.path("schemaVersion").asInt(-1) != 1) {
                    throw new IllegalStateException(
                        "Unsupported schema version");
                }
                if (data.hasNonNull("currency")) {
                    throw new IllegalStateException(
                        "Currency already exists; manual review required");
                }

                int previousReplays =
                    original.propertyExists("dlqReplayCount")
                    ? original.getIntProperty("dlqReplayCount")
                    : 0;

                if (previousReplays >= 2) {
                    throw new IllegalStateException(
                        "Replay budget exhausted");
                }

                data.put("currency", approvedCurrency);
                TextMessage repaired = ctx.createTextMessage(
                    JSON.writeValueAsString(data));

                // Business identity stays stable across redrive.
                repaired.setStringProperty("commandId", commandId);
                repaired.setIntProperty("schemaVersion", 1);

                // Audit identities; replayOperationId belongs to runbook.
                repaired.setIntProperty(
                    "dlqReplayCount", previousReplays + 1);
                repaired.setStringProperty(
                    "dlqReplayOperationId", replayOperationId);

                if (oldMessageId != null) {
                    repaired.setStringProperty(
                        "sourceDlqJmsMessageId", oldMessageId);
                }

                String correlation =
                    original.getJMSCorrelationID();
                if (correlation != null) {
                    repaired.setJMSCorrelationID(correlation);
                }

                // DO NOT copy JMSMessageID, JMSReplyTo,
                // JMSRedelivered, JMSXDeliveryCount, or _AMQ_DUPL_ID.
                // 1-day TTL is a lab-specific decision.
                ctx.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .setTimeToLive(24L * 60 * 60 * 1000)
                   .send(destination, repaired);

                // DLQ receive and new send belong to one JMS transaction.
                ctx.commit();

                System.out.println(
                    "Committed replay operation " + replayOperationId
                    + " for commandId " + commandId);
            } catch (Exception error) {
                ctx.rollback();
                throw error;
            } finally {
                source.close();
            }
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing env: " + key);
        }
        return value;
    }

    private static void requireMatch(
            String value, Pattern pattern, String name) {
        if (!pattern.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "Invalid " + name);
        }
    }
}
~~~

**What the code guarantees within one broker/JMS transaction:**

1. **Receives** only the single message matching the authorized **commandId**, rather than scanning the entire DLQ.
2. Does not mutate the original in place; builds a **new TextMessage** after validating schema/type/business key.
3. Adds **currency** only when missing and supplied by the operator from a verified source.
4. Keeps **commandId**; attaches **dlqReplayOperationId** and a replay counter independent of delivery counters.
5. **Sends repaired message + ACKs DLQ source** in the same transacted JMS session; if an exception occurs before commit, rollback preserves the source message for further investigation.
6. **The replayed message gets a new JMSMessageID**, not a business key; consumers must still be idempotent.

**What the code does NOT guarantee:**

- Does not verify that the operator-entered currency is accurate; approval from an authoritative data source is required.
- Does not inspect side effects at the payment provider or database.
- Cannot eliminate **ambiguous commit** outcomes on connection loss; after a crash, **inspect the DLQ/target queue and replay ledger** instead of generating a new operation ID and resending.
- Not suitable for **MULTICAST subscriptions**, as sending to a JMS Queue may not correspond to a native retry targeting only the failed subscription.
- Does not itself provide a **durable replay ledger** or distributed lock against concurrent tool runs. That must be added before production.
- Does not automatically preserve every source message property; other business properties (`tenantId`, `eventId`, trace context, routing key) must be explicitly defined and copied via **allowlist**, never blindly.

### 8.3. Why Intentionally Omit `_AMQ_DUPL_ID`?

In Artemis, **_AMQ_DUPL_ID** activates broker-side duplicate detection. A command might already have been accepted with its original duplicate ID before landing in the DLQ. If you send the repaired message back to **the same address** with **the exact old duplicate ID**, the broker may recognize it as a duplicate publish and **drop the replayed message**.

~~~text
Original publish:
  commandId       = cmd-1042
  _AMQ_DUPL_ID    = pub-1042
  → enters queue, fails processing, moves to DLQ

Repaired replay:
  commandId       = cmd-1042          (KEEP for business dedupe)
  _AMQ_DUPL_ID    = pub-1042          (DO NOT blindly copy)
  → may be suppressed because cache already saw pub-1042
~~~

**Do not reuse the old duplicate ID as a "replay deduplication key."** If a replay pipeline needs protection against producer resend on its own, assign **a new duplicate ID stable per replay operation** (e.g., combining operation ID and command ID) with clear transaction and cache checks. Even then, that mechanism does not guarantee eternal business deduplication. Persist **commandId/eventId** and enforce an inbox or unique constraint at the consumer.

### 8.4. Watch Out for TTL and Read-Only Headers

When replaying, send a **new message**; the JMS provider generates a new **JMSMessageID** and assigns fresh timestamp/expiration values per producer settings. Never copy the old **JMSExpiration**: if already expired, the new message can expire immediately. TTL must be an intentional business decision for the replay batch.

**JMSReplyTo** may also point to a vanished `TemporaryQueue`. If the task requires a response after replay, use a **durable response channel** keyed by business ID rather than replying to a dead temporary destination.

**JMSXDeliveryCount** and **JMSRedelivered** are broker/provider-managed delivery metadata. Never substitute them for the operational **dlqReplayCount**.

## 9. Controlling Duplicate Messages During Replay

Two complementary deduplication layers:

~~~mermaid
flowchart TD
    L["DLQ: commandId=cmd-1042"] --> G["Replay ledger: decision + quota"]
    G --> R["Controlled move or republish"]
    R --> B["Broker routing / duplicate detection"]
    B --> C["Consumer receives message"]
    C --> I{"commandId already processed?"}
    I -->|Yes| A["Skip side effects; ACK safely"]
    I -->|No| T["Insert inbox + business update in DB transaction"]
    T --> A
~~~

### 9.1. Replay Ledger

An administrative table can be designed as:

~~~sql
CREATE TABLE dlq_replay_operations (
    operation_id     TEXT PRIMARY KEY,
    source_broker    TEXT NOT NULL,
    source_queue     TEXT NOT NULL,
    target_queue     TEXT NOT NULL,
    business_id      TEXT NOT NULL,
    source_message_id TEXT,
    approved_by      TEXT NOT NULL,
    reason_code      TEXT NOT NULL,
    state            TEXT NOT NULL,
    attempt_count    INT NOT NULL DEFAULT 0,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX dlq_replay_by_business
    ON dlq_replay_operations (business_id, state);
~~~

**Depending on the use case**, enforce uniqueness on **one active operation per source message/business ID**, but avoid overly broad unique constraints that block legitimate future replays. For instance, a repaired message that fails again may need a **new operation** with fresh approval after root-cause analysis, while preserving prior history for audit.

To prevent concurrent replayers:

- Lock by **operation ID/source message ID** in the replay ledger using DB transactions and bounded leases.
- Verify **lease ownership** before executing.
- Always re-verify the DLQ source message when starting the JMS transaction.
- Enforce **rate/batch limits**, not just unique keys.
- Define handling for **IN_DOUBT** states if the DB ledger and JMS commit span two different systems.

**A replay ledger table does not turn a DB transaction and a JMS transaction into a single atomic transaction.** On mid-flight disconnect, reconcile before resending.

### 9.2. Business Inbox / Idempotency

Example inbox using PostgreSQL:

~~~sql
CREATE TABLE processed_commands (
    consumer_name TEXT NOT NULL,
    command_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, command_id)
);
~~~

Inside the business transaction:

~~~text
BEGIN DATABASE TRANSACTION
  INSERT processed_commands(consumer_name, command_id)
  ON CONFLICT DO NOTHING

  If insert succeeded:
      execute business changes in the same transaction
  If already present:
      skip side effects; read saved result if needed
COMMIT DATABASE TRANSACTION

COMMIT JMS RECEIVE
~~~

For **non-database** side effects (payment gateways, email providers), this unique constraint alone does not make external effects atomic. Use **downstream idempotency keys**, state persistence, and reconciliation. No matter how many times the same **commandId** is replayed, a second charge must never occur for the same logical operation.

### 9.3. What About Artemis Duplicate Detection?

Artemis can use **_AMQ_DUPL_ID** to reject duplicate publishes at ingress while the ID remains in the address cache. It **does not replace consumer idempotency** and cannot catch every replay:

- Replaying via a new message may use a **new duplicate ID**.
- The cache is bounded and subject to eviction or changes across restarts/HA.
- Moving messages internally vs. republishing passes through different mechanisms.
- Consumer redelivery after rollback is not a new producer publish.
- Two commands with different duplicate IDs can still request **the same business effect**.

Therefore **preserve the business ID**, do not rely on preserving `JMSMessageID`, and never assume a duplicate-detection flag alone protects production replays.

### 9.4. Replay Loop: DLQ → Original → DLQ

A common loop occurs when buggy code remains unfixed or payloads are repaired incorrectly:

~~~text
DLQ (attempt 0)
   → replay
Business queue
   → consumer fails identically
DLQ (attempt 1)
   → replay again
Business queue
   → ...
~~~

Stop loops via:

- **Hard limit** on `dlqReplayCount` or replay ledger attempts per business ID.
- Attaching **repairVersion/deploymentVersion**, replaying only after deploying a root-cause fix.
- Aborting batches when the canary returns to the DLQ with the same error code.
- Never "auto-replay all DLQs every N minutes" for side-effecting commands.
- Maintaining manual investigation for **UNKNOWN / poison messages**.

## 10. Safe Verification Labs

### Lab A — Deliberately Sending a Failing Message to the DLQ

**Goal:** observe a message moving from the source queue to the DLQ and gather metadata.

1. On a lab broker, configure **max-delivery-attempts=3** and DLQ per Section 6.
2. Send **ChargePayment** with commandId **cmd-1042**, `schemaVersion=1`, and missing **currency**.
3. Lab consumer intentionally rolls back when currency is missing without calling the payment provider.
4. Wait per policy until the message enters the DLQ.
5. Use **QueueBrowser** to inspect `commandId`/`JMSMessageID` and check original route via management/logs.
6. Record reason code, delivery count (if available), and confirmed absence of side effects.

**Pass:** clearly distinguish a message sitting in the DLQ from one redelivering on the source queue; zero messages lost during inspection.

### Lab B — Repairing and Replaying One Message

**Goal:** verify sending to target queue and ACKing from DLQ belong to one JMS transaction.

1. Confirm `currency=VND` from your defined test data source.
2. Deploy the lab consumer supporting `currency` and backed by a `commandId` inbox.
3. Run **ReplayOnePaymentDlq** with `commandId=cmd-1042`, `currency=VND`, and a new `operationId`.
4. Read **DLQ count** and **target queue count** after commit; verify one business outcome.
5. Record the new `JMSMessageID`, unchanged `commandId`, and `replayOperationId`.
6. Rerun the same operation once the DLQ source is gone: outputs **No matching DLQ message** without sending anything extra.

**Pass:** source DLQ message is never ACKed before the new send commits; no duplicated side effects.

### Lab C — Simulating Failure Before Commit

**Goal:** verify rollback when send or validation fails.

1. Pick another lab message sitting in the DLQ.
2. Point the test target to an unauthorized destination or intentionally throw an exception before **ctx.commit()**.
3. Observe transaction rollback; the message stays in the DLQ.
4. Restore configuration and rerun after approval.

**Pass:** when a transaction has not committed, **never report replay success** and never delete from the DLQ simply because the app called `receive`.

### Lab D — Same `commandId`, Two Replays

**Goal:** prove you cannot rely on `JMSMessageID`.

1. Create two failed messages in the DLQ with **two different JMSMessageIDs** yet the same **commandId=cmd-1042** in a sandbox.
2. Replay both under two approved operation IDs.
3. Consumer inbox enforces unique **(consumer_name, command_id)** and performs side effects in the same DB transaction.
4. Observe the message may be delivered multiple times while the database records **only one effect**.

**Pass:** idempotency keyed by business ID; never deduplicate solely by `JMSMessageID`.

### Lab E — Multicast Subscriptions and Replay Paths

**Goal:** avoid replaying to subscribers that already succeeded.

1. Create MULTICAST address **orders.events.v1** with two subscription queues **inventory** and **notification**.
2. Let **inventory** succeed while **notification** intentionally drives its copy into the DLQ.
3. Compare an admin retry **to the exact subscription queue** against republishing the event to the MULTICAST address (sandbox only).
4. Record message counts per queue and business ID.

**Pass:** explain why republishing to the shared address creates a new copy for inventory too; distinguish **original address** from **original queue**.

### Lab F — Replay Canary Triggering a DLQ Loop

**Goal:** verify abort conditions.

1. Leave the unfixed consumer running in the sandbox.
2. Replay **one canary message**, measure timing, and confirm it returns to the DLQ with the same exception.
3. Abort the batch per rule without replaying remaining messages.
4. Fix the consumer, run regression tests, then try a new canary.

**Pass:** tooling avoids infinite loops and logs `replayOperationId`, failure reason, and attempt budget status.

## 11. Before–After Acceptance Reconciliation for Replay

A successful message move is an **intermediate step**, not the finish line.

| Measurement | Before | After canary | After batch | Acceptance criterion |
|---|---|---|---|---|
| DLQ pending | N | N − removed from DLQ + returned | Per error group | No unexplained loss or fluctuation |
| Target queue pending/delivering | Baseline recorded | Rises or handled by consumers | Returns to SLO | No live-flow blockage |
| Failures with same root cause | Baseline | Zero recurrence in canary | No spike | Must stop if recurring |
| Inbox duplicate hits | Baseline | May increase | May increase | Every duplicate produces zero extra side effects |
| Business outcome | Reconciled | One valid outcome | Every business key has valid outcome | Zero double charges / double shipments |
| Replay attempt count | Per ledger | Within quota | Within quota | Zero loops |
| Approver, logs, operation ID | Recorded pre-run | Logged completely | Logged completely | Full per-message traceability |

Never assume **DLQ decrease = successfully processed count**. A message moved out of the DLQ may still sit in-flight on the target queue or return to the DLQ later.

### 11.1. Numbers to View Side by Side

- **dlq_message_count** by queue, reason, and oldest message age.
- **dlq_ingress_rate** and top error codes, not just total backlog.
- **replay_selected / replay_committed / replay_failed / replay_in_doubt** per operation.
- **replay_back_to_dlq** and recurrence rate.
- **business_id_duplicate_detected** from inbox or payment provider.
- **queue_age / delivering / ACK / DLQ** on the target flow post-replay.
- **consumer version / repair version** handling the canary.

Retain the **replay audit ledger** long enough for post-incident reconciliation; avoid storing full sensitive payloads when hash/ID/version suffices.

## 12. Production Operations Checklist

- [ ] Know exact **original address and original queue/subscription**, never guessing solely from DLQ name.
- [ ] Browsed read-only; never consumed with `AUTO_ACK` or purged without approval.
- [ ] Classified error and confirmed fix on the right layer (**code/config/data**).
- [ ] Reconciled **business side effects**; `UNKNOWN` tasks are never replayed arbitrarily.
- [ ] Stable **business ID** for consumer deduplication; `JMSMessageID` used only for tracing.
- [ ] Approver, ID list, **replayOperationId**, `replayAttempt` budget, schedule, and owner recorded.
- [ ] Guardrails against concurrent replayers and plan for **commit in doubt**.
- [ ] Chosen **native retry** vs. **repaired republish** fitting message type and routing; extra caution for MULTICAST.
- [ ] Never blindly copy **JMSMessageID, JMSReplyTo, JMSXDeliveryCount, JMSExpiration, _AMQ_DUPL_ID**.
- [ ] When repairing payloads, enforce schema validation and source replacement values from **an authoritative data source**.
- [ ] On Artemis, do not reuse old **_AMQ_DUPL_ID** and accidentally suppress the replayed message.
- [ ] When moving one message between two queues on the same broker, use a JMS transaction or tested management operation.
- [ ] Never assume JMS transactions span databases/payment providers; still enforce inbox/idempotency.
- [ ] Ran **canary**, observed business outcome, and verified abort rules prior to batch execution.
- [ ] Enforced caps on **batch size, concurrency, rate, and max replay attempts**.
- [ ] Verified absence of DLQ loops, target queue health, consumer version, error rate, and duplicate side effects.
- [ ] Saved outcome evidence and explicit disposition for non-replayed messages.

**Conclusion:** Safe DLQ replay is not a simple message-move action. The proper process is **non-destructive read → root-cause analysis → business side-effect reconciliation → evidence-backed fix → approval & canary → bounded replay → outcome verification**. On ActiveMQ Artemis and Classic, verify original destinations and admin operation semantics; in Java/JMS, preserve **business IDs** to prevent duplicate effects without relying on `JMSMessageID` or duplicate-detection caches as absolute guarantees. Close an incident only when **every message group** is accounted for, including succeeded messages, intentionally non-replayed messages, and items still under investigation.
