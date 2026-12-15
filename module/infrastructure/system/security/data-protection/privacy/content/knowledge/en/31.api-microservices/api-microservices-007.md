# Data in Events and Messages

When moving from a monolithic application to **APIs and microservices**, personal data often no longer resides in one database or passes through a single API. An action like placing an order can trigger events processed concurrently by inventory, shipping, payment, customer support, and analytics services. Sending the entire customer profile in every event duplicates data into queues, logging systems, temporary stores, dead-letter queues, and services that do not need to know the buyer's identity.

The lesson **"Data in Events and Messages"** in the **SECURITY_DATA_PROTECTION_PRIVACY** module focuses on designing, transmitting, storing, and deleting data in asynchronous communication. The goal is applying **Privacy by Design** throughout the data lifecycle: purpose definition, information minimization, recipient control, transparency notices, protecting data subject rights, retention management, and impact assessment when significant risks arise.

After this lesson, learners will be able to:

- Identify personal data across **payloads, metadata, headers, routing keys, and logs** of events/messages.
- Design event contracts that enable consuming services to complete their work with minimal data.
- Distinguish **event notification**, **state transfer**, and **authorized data lookup**.
- Control risks from brokers, topic permissions, retries, replays, dead-letter queues, backups, and system observability.
- Design retention, deletion, rectification, and subject rights fulfillment in architectures with many data copies.
- Test data contracts and privacy enforcement during schema evolution or consumer additions.

## 1. How Do Events and Messages Differ?

In asynchronous systems, a **message** is the unit of information passed through a transport channel or broker. An **event** describes something that happened in a business domain, such as "order paid." A message may carry an event, a command, or a technical notification. Making this distinction helps decide who needs to receive data and what they are permitted to do with it.

| Concept | Example | Privacy Question |
| --- | --- | --- |
| **Domain event** | OrderPaid: order has been paid | Which consumers genuinely need to know the order was paid? |
| **Command** | ReserveInventory: request to reserve stock | Can item codes and quantities be sent without customer identity? |
| **Integration event** | Status notification to other services | Which fields are mandatory in the inter-service contract? |
| **Event notification** | OrderReadyForDispatch with reference ID | Can the consumer fetch extra data under authorization when needed? |
| **Event-carried state transfer** | Order state copy carried inside the event | Is email, phone number, and address being replicated to too many places? |
| **Event log / event sourcing** | Storing an event sequence to rebuild state | How does long-term retention affect future rectification/deletion and access? |

**Event-driven** is not inherently safer or riskier than synchronous APIs. Risk rises when an event fans out to many consumers and persists in multiple copies. Yet proper design can also reduce reliance on raw data and restrict each service's read scope.

### Example Ordering Flow

~~~mermaid
flowchart LR
    A[Order Service] -->|OrderPaid| B[(Message Broker)]
    B --> C[Warehouse Service]
    B --> D[Shipping Service]
    B --> E[Analytics Service]
    D --> F[Authorized Shipping API]
    A --> G[(Primary Order Store)]
    F --> G
~~~

If `OrderPaid` carries name, email, full address, and payment details, every consumer in the diagram may receive unnecessary data. Instead, the system can publish an **order reference and minimal status**, letting the delivery service retrieve the address via a dedicated API after authentication and authorization. Warehouse needs only SKU and quantity; analytics can receive aggregated info or reduced-detail events aligned with its assessed purpose.

## 2. Sensitive Data Lives Beyond the Payload

An event typically has an **envelope**: event type, ID, schema version, timestamp, producer, correlation ID, routing key, and business data payload. Personal information can appear in any of those parts.

| Location | Easily Overlooked Examples | Consequence and Risk Reduction |
| --- | --- | --- |
| Payload | Email, phone number, delivery address, customer notes, health data | Unrelated consumers receive private info; include only purpose-necessary fields |
| Headers / message attributes | Authorization header, customer email, access token | Headers are often logged and forwarded; omit auth secrets or unneeded PII |
| Topic / queue / routing key | customer.email, ID document numbers, sensitive case IDs | Names and keys appear in dashboards, logs, metrics; use business names and non-disclosing IDs |
| Partition key | Stable User ID, device identifier | Enables cross-activity linkage; assess stability scope and access control |
| Correlation / trace ID | IDs traceable to a person or multiple transactions | Useful operationally but can serve as a linkage key; limit sharing and retention |
| Error and dead-letter queues | Full copies of failed messages | Data may persist longer than main queues; set strict retention and permissions |
| Logging, tracing, telemetry | Sample payloads, serialized objects, stack traces, exceptions | Redact before sending to observability systems or partners |
| Snapshots, replays, backups | Historical state or historical events | Modified/deleted data can return if replayed without controls |

**Pseudonymous data can still be personal data.** A `customer_ref` without a name that maps back to a master profile or links an entire purchase history still requires purpose, security, and retention controls. Deterministic email hashes likewise do not automatically become anonymous data.

## 3. Designing Event Data for Consumer Purpose

Before defining a schema, answer: **who produces the event, who will receive it, what decision must be made, and which fields genuinely serve that decision?** A schema suitable for shipping may be excessive for analytics.

### 3.1. Example of a Poor Design

The following event is published to a topic subscribed to by multiple services:

~~~json
{
  "event_type": "OrderPaid",
  "order_id": "order-demo-2048",
  "customer": {
    "name": "SYNTHETIC_CUSTOMER",
    "email": "buyer@example.invalid",
    "phone": "000-555-0142",
    "shipping_address": "SYNTHETIC_ADDRESS"
  },
  "payment_card": "CARD_DATA_MOCK",
  "items": [{"sku": "SKU-01", "quantity": 2}],
  "total": 450000,
  "internal_note": "SYNTHETIC_PRIVATE_NOTE"
}
~~~

This is **synthetic data**, using no real personal information. Even with transport encryption, the event copies too much data: warehouse needs only SKU and quantity, analytics needs neither address nor contact info, and payment card data does not belong to these consumers.

### 3.2. Separating Events and Data-Lookup Permissions

A leaner design for the warehouse-facing event:

~~~json
{
  "event_id": "evt-4bd2",
  "event_type": "OrderPaid",
  "schema_version": 1,
  "occurred_at": "2026-11-30T03:00:00Z",
  "order_ref": "order-demo-2048",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
~~~

Depending on domain boundaries, use a **dedicated topic** like `fulfillment.order-paid` granted to warehouse, rather than a shared topic open to every consumer. If shipping genuinely needs the address, it can call an internal API authorized to **read the address for the active order**, checking purpose, expiration, field limits, and access logging. Never send full addresses to every consumer "just in case for later."

**Note:** `order_ref` can still be linked to an individual. It only **reduces exposed data**; it does not prove the entire event is anonymized. If an SKU or timestamp in a specific context reveals sensitive preferences or conditions, perform a dedicated assessment.

### 3.3. Choosing a Sharing Pattern

| Pattern | Advantage | Risk / Applicability Condition |
| --- | --- | --- |
| **Notification + reference**: event notice and ref | Small payload, limits PII duplication, enforces permissions at API | Consumer depends on API to fetch data; manage availability, rate limits, freshness |
| **Event-carried state**: carries needed business data | Consumers process independently, fewer synchronous calls | Must cap fields, audience, retention; data is replicated in multiple places |
| **Topic per purpose / audience** | Consumers read only appropriate events | Requires ACLs, extra topic management, avoiding duplicate emissions |
| **Derived event**: transformed/aggregated event | Lower sensitivity for analytics, less reliance on raw data | Assess linkage and inference risks, especially for small groups |

No single pattern fits every system. Prefer the option with **the least data and fewest recipients** that still meets proven operational requirements.

## 4. Data Contracts: Schema, Classification, and Usage Rights

For each event, the contract should specify **both structure and usage limits**:

1. **Name, version, owner:** precisely what the event signifies and which team is accountable.
2. **Purpose and authorized consumers:** which functions use the event; prevent arbitrary subscription expansion.
3. **Field catalog:** name, type, required/optional, sensitivity classification, derivation, safe sample values.
4. **Minimization rules:** which fields must be omitted, aggregated, masked, or tokenized before publishing.
5. **Retention and storage locations:** retention on broker, consumer stores, logs, DLQs, copies, backups.
6. **Changes and revocation:** schema evolution, handling new fields, change notices, and consumer testing.
7. **Privacy rights requirements:** rectifying/deleting source data, locating downstream copies, handling subject requests.

An allowlist schema prevents an inadvertent code change from emitting the entire customer object. Example **JSON Schema (illustrative)**:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderPaidForFulfillmentV1",
  "type": "object",
  "required": [
    "event_id",
    "event_type",
    "schema_version",
    "occurred_at",
    "order_ref",
    "items"
  ],
  "additionalProperties": false,
  "properties": {
    "event_id": {"type": "string", "minLength": 1},
    "event_type": {"const": "OrderPaid"},
    "schema_version": {"const": 1},
    "occurred_at": {"type": "string", "format": "date-time"},
    "order_ref": {"type": "string", "minLength": 1},
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity"],
        "additionalProperties": false,
        "properties": {
          "sku": {"type": "string"},
          "quantity": {"type": "integer", "minimum": 1}
        }
      }
    }
  }
}
~~~

Setting `additionalProperties` to `false` on both the outer object and each item rejects out-of-contract fields like email or address when **the schema validator is actually executed**. Some JSON Schema libraries do not enforce `date-time` format validation unless format validation is enabled; test your tooling configuration. Schemas block unlisted keys, **not PII stuffed into an allowed string field**, such as placing an email into `order_ref`. Complement with business rules and value checks.

### Safe Schema Evolution

A general rule is **never add sensitive fields to an already widely subscribed event**. Even when technically backward-compatible, legacy consumers may automatically log or persist the new field. Before adding fields, confirm purpose, classification, audience, retention, and contract tests across all existing recipients.

For substantial changes, consider a distinct event type or topic with appropriate permissions and retention. Versioning does not absolve responsibility for legacy-version copies remaining in brokers or consumer stores.

## 5. Access Control and Security From Producer to Consumer

**Encryption in transit and at rest is necessary per risk models, yet does not replace recipient control.** An authorized consumer holding decryption rights can still process data beyond need if overly broadly subscribed.

Control layers to coordinate:

| Layer | Measure | Risk to Verify |
| --- | --- | --- |
| Producer | Publish only schema- and field-checked events | Serializing full domain objects or placing PII in headers |
| Broker connection | TLS, workload auth, certificate/credential management | Misconfigured unprotected connections or clients |
| Broker/topic/queue | Per-producer/consumer ACLs, topic split by purpose, least privilege | Analytics reading shipping or payment data |
| Message storage | Encryption at rest, key management, backups | Broadly accessible copies/snapshots or operator accounts |
| Consumer | Authorize reference lookups, store only needed fields, isolate own store | Consumer writing full payload into database or logs |
| Third-party links | Sharing contracts, vendor assessments, field limits | Data forwarded beyond disclosed scope |
| Observability | Redaction and minimization in logs, traces, metrics | Monitoring becoming an unrestricted PII copy |

For highly sensitive data, **application/field-level encryption** granting decryption keys only to specific consumers may be needed. This increases key management, rotation, debugging, and recovery complexity. Never share one decryption key across all services and call it authorization.

### Why Does a Shared Topic Easily Cause Leaks?

Suppose `customer.events` initially carries only registration status updates. A month later, the product team adds email and support notes to the payload. Every service already subscribed receives the new fields without any permission change. This **unintended data expansion** must be stopped via field classification and consumer reviews, not merely syntactic schema reviews.

## 6. Asynchronous Lifecycle: Retries, Replay, DLQ, and Backups

Messaging systems prioritize reliable delivery, often supporting **at-least-once delivery**, history retention, or replay. These operationally helpful features create data protection challenges.

### 6.1. Retries and Duplicates

A message can be delivered multiple times due to timeouts or ack failures. Consumers should process **idempotently** by `event_id` or an appropriate business key to prevent creating duplicate profile copies. Yet idempotency keys can also become linkable identifiers, so restrict who reads them and set retention limits.

Do not log full personal payloads to troubleshoot retries. Log `event_id`, `event_type`, status, sanitized error codes, and attempt counts; reserve privileged payload inspection for genuine necessity.

### 6.2. Dead-Letter Queue (DLQ)

A DLQ typically holds **copies of raw failed messages**, sometimes alongside exceptions, headers, and routing metadata. Therefore:

- Set DLQ access permissions narrower than or at least as strict as the main topic; limit which operators can read contents.
- Define explicit retention periods, deletion policies, and safe reprocessing paths.
- Redact sensitive data from extra metadata; avoid logging raw stack traces containing full payloads.
- When replaying a DLQ, re-verify permissions, purpose, schema, and data validity; never assume old data remains authorized for processing.

### 6.3. Replay and Event Sourcing

Replay helps restore state after incidents, yet can also **restore modified or deleted data** if subsequent privacy/change events are not respected. Long-lived event sourcing has distinct architectural needs: avoid embedding PII directly in immutable event stores, separate erasable data from referenced events, or apply lifecycle and key-management mechanisms properly.

**Tombstones/compaction do not guarantee instant removal of all copies.** A deletion marker removes data from logical state or subsequent compaction, yet records may persist in old logs, replicas, backups, consumer stores, or exports. Verify broker mechanics and actual data across each tier.

### 6.4. Retention and Backups

Retention periods for topics, DLQs, consumer apps, caches, logs, and backups can differ. Changing topic retention today does not automatically erase previously exported or backed-up copies. Maintain a **location and lifecycle inventory** with clear owners.

| Data Location | Required Decision |
| --- | --- |
| Main topic/queue | How long must messages remain for delivery and replay needs? |
| DLQ/retry queue | Error investigation window, access control, and post-handling deletion? |
| Consumer store | Is storing the payload separately truly needed, or only minimal outcomes? |
| Event store | Field restrictions and how to handle historical records needing rectification/deletion? |
| Traces/logs | Are raw payloads, headers, exceptions, or long-lived IDs accidentally logged? |
| Backups and snapshots | Expiration period, restore permissions, controls on post-restore data? |
| Reports/exports | Can copies be deleted/updated, access revoked, and recipients notified? |

**Crypto-erasure** can render encrypted subsets undecryptable if properly designed with dedicated keys and controlled copies/keys; never assume deleting a shared key equals erasing personal data everywhere.

## 7. Data Subject Rights in Multi-Consumer Systems

When an individual requests access, rectification, or deletion under applicable rights, the producer cannot merely update its own database and mark the request done. You must know **which services received, retained, or derived related data**.

Suggested workflow:

1. **Map:** trace from the source record which events and consumers received/are receiving personal data, including third-party exports.
2. **Verify request and scope:** check subject identity, processing scope, retention obligations, and exceptions under applicable rules.
3. **Dispatch controlled actions:** update/delete at the source and send requests to authorized consumers; protect reference IDs inside messages.
4. **Confirm outcomes:** each consumer handles its copy and reports status; apply retries, idempotency, and failure monitoring.
5. **Handle copies and archives:** address logs, caches, exports, DLQs, backups, plus technical constraints and retention schedules per policy.
6. **Record minimal evidence:** store request ID, action, timestamp, and outcome without duplicating sensitive data.

~~~mermaid
sequenceDiagram
    participant R as Privacy Workflow
    participant O as Order Service
    participant B as Broker
    participant S as Shipping Service
    participant A as Analytics Service
    R->>O: Action request with verified identifier
    O->>O: Check scope and update source data
    O->>B: PrivacyActionRequested (minimal reference)
    B-->>S: Rights action event
    B-->>A: Rights action event
    S-->>R: Execution outcome
    A-->>R: Execution outcome
    R->>R: Reconcile and save minimal audit trail
~~~

In practice, **sending a deletion message does not prove the consumer deleted the data**. Track confirmations, errors, overdue tasks, and remediation. Deleting source rows from one table also does not rule out an analytics system identifying individuals from event histories stored elsewhere.

If data was shared with partners, notification or coordination depends on each party's role, legal basis, contracts, and applicable rules. Avoid claiming deletion is always absolute or that one button instantly wipes every backup.

## 8. Embedding Privacy by Design Into Publishing Flows

API and event design is the opportunity to enforce **data minimization** upfront, rather than waiting for a DLP scanner to find excess data after it spreads across systems.

### 8.1. Do Not Serialize Whole Domain Objects

A risky habit is converting whole database or request objects to JSON. When a database column is added, events may inadvertently emit sensitive fields unreviewed.

Illustrative **Python example** building an event from an allowlist:

~~~python
from datetime import datetime, timezone
from uuid import uuid4


def build_order_paid_for_warehouse(order: dict) -> dict:
    """Build only the fields permitted by the event contract."""
    items = [
        {
            "sku": item["sku"],
            "quantity": int(item["quantity"])
        }
        for item in order["items"]
    ]
    if not items or any(item["quantity"] < 1 for item in items):
        raise ValueError("Invalid order item quantity")

    return {
        "event_id": str(uuid4()),
        "event_type": "OrderPaid",
        "schema_version": 1,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "order_ref": order["id"],
        "items": items,
    }


def test_order_paid_does_not_include_contact_details():
    order = {
        "id": "order-demo-2048",
        "items": [{"sku": "SKU-01", "quantity": 2}],
        "customer_email": "privacy-canary@example.invalid",
        "phone": "000-555-0142",
        "shipping_address": "PRIVATE_CANARY_ADDRESS"
    }

    event = build_order_paid_for_warehouse(order)

    assert set(event) == {
        "event_id", "event_type", "schema_version",
        "occurred_at", "order_ref", "items"
    }
    assert "customer_email" not in event
    assert "phone" not in event
    assert "shipping_address" not in event
~~~

This example shows controlled field mapping. In production, pair it with **JSON Schema validation**, invalid-value rejection, business constraints, and publish authorization. If `order["id"]` itself contains an email or sensitive identifier, this code could still emit unintended data. Never rely solely on field names.

### 8.2. Limit Data Emitted in Logging

Log event type, event ID, service, processing status, sanitized error codes, and retry count where appropriate, rather than full messages. On errors, never print raw payloads into exceptions or traces. If inspecting contents is required for investigation, use privileged access controls, auditing, and tightly bounded retention.

**Never place secrets in headers, URLs, routing keys, or metric labels**, as those fields replicate broadly across observability pipelines. Correlation IDs must also be generated and managed so they do not become unbounded personal identifiers.

### 8.3. Reduce Data Sent to Analytics

Analytics may only need order counts by day, region, and product type rather than every person-linked order. Statistics can be computed within an authorized domain, exporting **aggregated metrics** at appropriate granularity. Evaluate small groups, overlapping tables, and inference risks before broad sharing; aggregated data does not automatically mean anonymous.

### 8.4. Ensuring Consistent Event Publishing

For critical workflows, a **transactional outbox** writes state changes and event records in the same database transaction, later dispatched by a worker. This pattern helps consistency across network errors, yet **does not automatically ensure privacy**: the outbox table also needs minimal data, access control, encryption, and retention. Consumers still require idempotency since duplicate events may arrive.

## 9. Risk Model: Who Can Read the Data and How?

When assessing privacy impact, examine indirect viewers too:

- **Developers/operators:** can they access broker consoles, topics, traces, backups, or replays? Can they read real payloads?
- **New consumers:** can they subscribe to historical events broader than the original purpose? Are review and audit processes in place?
- **Service providers:** do cloud brokers, observability platforms, or analytics vendors receive linkable content or metadata?
- **Unauthorized actors:** could someone guess topic names, compromise credentials, or abuse over-privileged internal accounts?
- **Report viewers:** can someone join event IDs or rare attributes to identify subjects?

Scenarios to evaluate:

| Scenario | Cause | Mitigation |
| --- | --- | --- |
| Analytics consumer receives street addresses | Overly broad shared topic, producer dumps full order | Purpose-specific topics, schema allowlists, subscribe ACLs |
| Email appears in trace on message failure | Exception logs raw payload | Redact at source, test logs/traces, restrict access |
| Deleted order reappears during replay | History retains PII and consumer ignores latest delete state | Lifecycle design, rectify/delete orchestration, replay checks |
| DLQ retains data past expiration | Missing retention or overly broad default read access | Policy TTLs, dedicated ACLs, backlog monitoring |
| New event field leaks health info | Schema change only checked technically | Field classification, privacy review, contract and consumer tests |
| Analytics builds unintended personal profiles | Stable ID links multiple event streams | Purpose limits, access control, reduced granularity and link lifetimes |

An event may be safe when shared solely between two authorized services, yet high-risk if exported to a data lake or opened for company-wide subscription. Evaluation must reflect **recipient scope and auxiliary data they can access**.

## 10. Testing Data in Events and Messages

Test against **actual runtime system state**, not merely static types. Test cases should use **synthetic/canary** data, never putting real info into unapproved test environments.

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| EVT-01 | Producer publishes OrderPaid from test profile with email/address | Emits only contract fields; no private canary leaked |
| EVT-02 | `contact_phone` column added to source model | Existing event does not auto-emit new field; schema/contract test flags unapproved change |
| EVT-03 | Unauthorized consumer subscribes to topic | Broker denies; default config does not widen access |
| EVT-04 | Fail event delivery to trigger retry | Logs and traces contain no raw payloads/secrets; idempotency prevents bad duplicates |
| EVT-05 | Route failed message to DLQ | ACLs, TTL, metadata, and replay controls enforced |
| EVT-06 | Shipping consumer uses `order_ref` to fetch address | API verifies permissions and purpose, returning only needed fields |
| EVT-07 | Receive data deletion/rectification request | Consumers track execution; ordinary replays do not resurrect data |
| EVT-08 | Generate analytics export | No record-level personal data unless necessary; small groups assessed |
| EVT-09 | Schema change and new consumer added | Reviewed for purpose, data, permissions, retention; contract avoids PII sprawl |
| EVT-10 | Restore backup and run consumer | Active deletion/permission policies apply; expired copies detected |
| EVT-11 | Send event telemetry to monitoring | No sensitive content passed in tags, headers, attributes, or URLs |
| EVT-12 | Revoke legacy consumer credentials | Legacy service can no longer read events or fetch PII via API |

### Procedure for Testing an Event Pipeline

1. **Create synthetic data:** use `.invalid` emails, private strings marked `CANARY`, and order IDs disjoint from real people.
2. **Inspect producer:** confirm allowlist fields and verify message metadata holds no canaries.
3. **Verify broker:** permissions, connections, and retention match policy; test unauthorized roles.
4. **Inspect consumers:** data reaches only authorized services; persisted portions match purpose.
5. **Trigger controlled failures:** check retries, DLQ, logs, traces, and replay behavior.
6. **Test lifecycle:** update or delete synthetic data through approved flows; verify source, consumers, and copies per schedule.
7. **Record minimal evidence:** event ID, environment, service, leaked data category, location found, expected/actual, and restricted evidence access.

When a test detects no canary, the accurate conclusion is **"no leak found in the checked points and processing paths."** You cannot conclude that all data in the system is anonymous or impossible to leak.

## 11. Practical Scenario Walkthrough

**Context:** an appointment booking service emits `AppointmentBooked` onto a shared topic consumed by notification, analytics, and operations services. The payload carries patient ID, appointment datetime, clinic specialty, phone number, and visit-reason notes. Analytics uses the event to count daily appointments per facility. The producer proposes adding email to the event because "a future consumer might need it."

**Analysis:**

1. Notifications and analytics have **different purposes**. Analytics only needs daily counts by facility; it does not need patient ID, phone number, or visit-reason notes.
2. Visit-reason notes and specialty can be particularly sensitive; fanning data out to many consumers multiplies copies and re-identification risks.
3. Speculative needs of a "future consumer" do not justify expanding collection purpose or distribution scope.
4. Notifications can receive an appointment reference and look up the appropriate contact channel via an access-controlled API for active needs.
5. Analytics should consume aggregated metrics, assessed for identification risks across small groups and slices.
6. Existing topics holding sensitive data must be reviewed for retention, current consumers, DLQs, logs, and access rights; fixing only new payloads is insufficient.

**Design direction:** split streams by purpose, apply allowlist schemas and ACLs, set retention, run canary tests, and add downstream rectify/delete workflows. If processing falls into high-risk categories, complete privacy impact assessments and applicable legal reviews before expanding.

## 12. Pre-Release Checklist

- [ ] Each event/message type has a clear **purpose, owner, consumer list, and schema**.
- [ ] Producers emit only minimal fields; never serialize raw requests, domain objects, or full profiles.
- [ ] Payloads, headers, attributes, routing/partition keys, and correlation IDs reviewed for identification/linkage risks.
- [ ] Consumers and topics use least-privilege ACLs, workload auth, encrypted transport, and proper key management.
- [ ] Sensitive data is never inadvertently written to logs, traces, metrics, exceptions, DLQs, or monitoring channels.
- [ ] Retention limits and owners exist for topics, retries, DLQs, outboxes, consumer stores, backups, and exports.
- [ ] Replay, idempotency, compaction, and restores are tested so they do not create out-of-purpose copies or resurrect deleted data.
- [ ] Data subject rights workflows reach consumers and verify completion under applicable rules.
- [ ] Schema changes or new consumers trigger reviews of purpose, data classification, sharing, and contract tests.
- [ ] End-to-end canary tests run with real output evidence, keeping real data out of bug reports.
- [ ] Analytics reports and partner sharing flows are evaluated for inference, access control, and usage duration.
- [ ] Re-evaluation processes exist when events, fields, retention, vendors, or consumer scopes change.

**Takeaway:** in microservices architectures, protecting personal data depends on **the message's entire journey**, not just the first endpoint or broker encryption. When events carry only what each consumer needs, recipient scopes are controlled, and copies have explicit lifecycles, systems gain the benefits of asynchronous processing while curbing privacy risks.
