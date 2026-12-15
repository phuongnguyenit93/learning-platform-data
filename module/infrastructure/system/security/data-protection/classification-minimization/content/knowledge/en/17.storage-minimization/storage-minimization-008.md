# Reducing Message Payloads

## 1. What Is Reducing Message Payloads?

**Message payload minimization** is designing every message to carry **only the data genuinely required for a defined purpose and recipient group**, at an appropriate level of granularity and lifetime. Messages include business events, asynchronous commands, queue messages, streams, webhooks, inter-microservice notifications, or database change records. The payload is the message body; however, **keys, headers, routing metadata, logs, and copies spawned by messaging infrastructure can also contain or expose data**.

For instance, when an order is handed to a delivery carrier, the system should not broadcast the entire customer profile—name, address, purchase history, payment details, notes, attachments, and marketing fields—to every consumer by default. An event needing only **delivery ID, status, timestamp, and a controlled reference**, or a minimal DTO scoped to that specific partner, fulfills the business flow while sharply reducing data residing across brokers, DLQs, logs, and backups.

The lesson **"Reducing Message Payloads"** belongs to the **Storage Minimization** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. The module guides classification and data minimization policy design from inventorying and sensitivity labeling to defining purposes and sharing scopes; learners apply masking, collection limits, retention, deletion, and lifecycle protection across logs, copies, and test data. This lesson centers on **"Which parts of data belong in a message, and which should never enter the messaging system in the first place?"**

### Learning Objectives

After this lesson, learners can:

1. Distinguish **information minimization**, **byte reduction**, **compression**, **encryption**, and **masking**.
2. Derive required fields from event/command purpose, consumer responsibilities, and data inventories.
3. Compare **thin events**, **authorized lookup references**, **minimal snapshots**, and full-state events.
4. Build message contracts with appropriate schemas, data labels, policy references, versions, owners, and retention.
5. Minimize sensitive copies in brokers, streams, queues/DLQs, retries, replays, caches, logs, BI, AI, tests, and backups.
6. Design deletion, purpose-change, schema-change, and recipient-authorization controls across asynchronous flows.
7. Verify effectiveness via contract tests, negative tests, and measuring field scope, size, latency, and business correctness.

## 2. Smaller Payloads Do Not Automatically Mean Minimized Data

Two 500-byte messages can carry vastly different risks. A message holding only **order ID and status** differs fundamentally from one holding **access tokens or personal contact details**. Conversely, a 100-byte compressed blob can still unpack to full sensitive content.

| Technique | What It Changes | Removes Unnecessary Data? | Caveats |
|---|---|---|---|
| **Field minimization** | Removes out-of-purpose fields | **Yes** | Prioritize before transmitting data |
| **Record minimization** | Scopes subjects, tenants, orders, time ranges, or events | **Yes** | Must enforce scope at source |
| **Purpose-specific DTO** | Tailors schema to an approved task/consumer | **Possibly** | Avoid sharing overly broad DTOs |
| **Opaque reference** | Sends ID/handle for authorized lookup instead of raw values | **Can cut copies** | IDs remain linkable; adds lookup dependency |
| **Aggregation** | Converts granular records into appropriate metrics | **Possibly** | Assess small groups, inference, or re-identification |
| **Redaction** | Strips sensitive sections from released copies when done right | **Yes** for derived copy | Inspect remaining content and metadata |
| **Masking** | Obscures values on display or export | **Depends on implementation** | UI-only masking leaves raw payload intact |
| **Compression** | Encodes representation to shrink bytes | **No** | Decompressed content stays full; ratio varies by data |
| **Binary serialization** | Shorter, schema-bound field encoding | **Not automatically** | Sensitive data persists if schema keeps fields |
| **Encryption** | Blocks reading without keys | **No** | Authorized decryptors still receive full data |
| **Tokenization/pseudonymization** | Replaces identifiers with linkable tokens | **Can cut exposure** | Not inherently anonymous; protect mapping tables |

**Priority rule:** minimize **transmitted content** first, narrow **subjects and recipients** next, and only then optimize serialization, compression, and transport. Compression and encryption remain essential, yet do not replace deciding **not to collect, send, or keep unneeded information**.

### 2.1. Why Check Headers and Keys Too?

An event with a minimal body whose topic key is an email, whose correlation ID holds a phone number, or whose headers carry addresses/secrets still leaks data. In some brokers, keys also drive partitioning, indexing, logs, or retention rules. Thus, minimization must inspect **bodies, keys, headers, topic names, routing keys, trace baggage, error details, and serialization/deserialization artifacts**.

For example, replacing `customer@example.com` with a content-free reference cuts direct exposure, yet that ID **can still be personal data** if recipients or systems can link it to real profiles. Never label it "anonymous" without assessing re-identification feasibility.

## 3. Impact of Excess Payloads on Storage and Security

Messages are usually copied multiple times: persisted on brokers, replicated across nodes, routed to retry queues, DLQs, app logs, test datasets, analytics stores, exports, or backups. Fan-out to many consumers multiplies sensitive copies far beyond the producer's initial expectations.

| Impact Dimension | When Payloads Are Overbroad | When Properly Scoped |
|---|---|---|
| **Confidentiality** | Multiple consumers and debug tools hold unneeded personal data/secrets | Bounds exposure points and required access |
| **Integrity** | Consumers may store or act on non-authoritative fields | Contracts clarify authoritative sources |
| **Availability** | Large messages raise network, processing, storage, and backlog cost | Cuts load, though reference lookups add dependencies |
| **Retention/deletion** | Many scattered copies, hard to locate and purge completely | Less raw content, clearer deletion paths |
| **Incident response** | Must investigate numerous systems potentially holding payloads | Easier containment of consumers and sources |
| **Performance/cost** | Network, disk, replication, deserialization, and replay consume resources | Measurable drops in bytes and processing |
| **Audit/compliance** | Hard to prove which data went to whom and why | Clear event contracts and purposes, minimal out-of-scope fields |

**Illustrative quantitative example:** suppose a system emits one million events/day; an old design averages 30 KB/event and a new design averages 1 KB/event. The logical difference is roughly **29 GB/day** (using decimal KB/GB), excluding broker headers, compression, replication, retention windows, and consumer copies. This **is not a production disk estimate**, yet illustrates how "send the whole object in every event" amplifies storage footprint.

### 3.1. Do Not Sacrifice Business Correctness Just to Shrink Bytes

A reconciliation event may need the exact amount, transaction reference, version, and timestamp **at emission time**. Sending only an ID to query "current state" fails if source values mutate later, breaking replays or audits of historical decisions. Thus, a **justified minimal snapshot** sometimes fits better than a thin event; the goal is not deleting every field, but **preserving immutable business facts actually needed**.

## 4. Identify What Purpose the Message Serves

Before optimizing payloads, classify the **message type and required outcome**:

| Message Type | Characteristics | Data Needed? |
|---|---|---|
| **Notification event** | Something happened; consumers react independently | Event/resource ID, event type, timestamp, version, essential attributes |
| **Command** | Instructs a consumer to perform a specific action | Action, resource, minimal params, idempotency key, authority |
| **State update** | Reflects state requiring synchronization | Truly needed state fields, version/ordering, authoritative source |
| **CDC/change stream** | Streams near-source database changes | Audit source schema, sensitive columns, consumers; avoid whole rows by default |
| **Partner webhook** | Shares events across organizational boundaries | Minimal fields per approved purpose, authentication, protected channel |
| **Audit event** | Records who did what for investigation or proof | Event code, subject/resource ref, timestamp, outcome; omit raw content |
| **Analytics event** | Computes behavioral or operational metrics | Aggregated/reduced-granularity attributes for defined metrics |
| **Trigger notification** | Sends email/SMS/push alerts | Template ref, recipient target, status, minimal render data |

### 4.1. An Event Is a Fact, Not an "Entity Copy"

An `OrderPaid` event expresses that **order payment was confirmed**, rather than hauling the entire `Customer`, `Order`, `PaymentCard`, `Shipment`, and `MarketingProfile` objects. If packing consumers only need to know the order is ready, order ID and status may suffice. If ledger consumers reconcile accounting, they may need amount, currency, transaction reference, and an immutable timestamp.

**The same source data can drive two distinct contracts** for two purposes instead of forcing one "all-purpose" event holding every field for every team to cherry-pick.

### 4.2. Distinguish Current State From Point-in-Time Evidence

| Need | Design Option to Consider |
|---|---|
| Consumer only needs to know order state changed | Thin event with order ID, event type, version |
| Consumer needs **current** contact details for an assigned order | Opaque reference + authorized lookup API, if availability allows |
| Consumer needs proof of payment at settlement time | Minimal snapshot of immutable reconciliation fields |
| Consumer works offline for hours without calling source | Minimal business snapshot with expiry and copy rules |
| Consumer needs monthly statistics | Separate aggregate or stats event; avoid raw PII if unneeded |

Never choose thin events purely for byte size. Weigh **latency, coupling, recoverability, versioning, lookup authorization, and retention rules**.

## 5. Data Inventory and Data Map of a Message Flow

To trim payloads in the right places, map existing assets and actual paths:

~~~mermaid
flowchart TD
    SRC[(Order DB: source data and labels)] --> PROD[Producer: select fields by purpose]
    CATALOG[Inventory, owner, field labels, and policy] --> PROD
    PROD --> CONTRACT[Message contract + schema version]
    CONTRACT --> BROKER[(Broker / stream / queue)]
    BROKER --> FUL[Approved fulfillment consumer]
    BROKER --> PAY[Approved reconciliation consumer]
    BROKER --> DLQ[(Retry/DLQ with TTL)]
    FUL --> PARTNER[Partner delivers assigned order only]
    PAY --> LEDGER[(Business reconciliation store)]
    BROKER --> OBS[(Minimal audit metadata)]
    PROD --> BACKUP[(Necessary recovery copies)]
    DLQ --> CLEAN[Lifecycle and deletion handling]
    BROKER --> CLEAN
    LEDGER --> CLEAN
~~~

**This diagram illustrates a target model.** In real systems, inspect connectors, stream processors, observability agents, CDC gateways, export jobs, BI, SaaS, and actual backups. A pipeline may **lack** some depicted blocks or hold uninventoried stores.

### 5.1. Minimal Inventory Table

| Field | Why Needed |
|---|---|
| `message_type`, `schema_version` | Defines verifiable event types and structures |
| `producer`, `data_owner`, `technical_owner` | Assigns accountability for creating/changing fields |
| `source_assets`, `field_lineage` | Traces labels and origin values |
| `purpose_id`, `business_outcome` | Justifies necessity of every field |
| `approved_consumers`, `recipient_scope` | Bounds receiving systems and records |
| `classification`, `category_tags` | Selects protection levels and specialized controls |
| `transport_channels`, `storage_locations` | Identifies where data may persist or replicate |
| `retention_rule_ref`, `deletion_workflow_ref` | Controls lifetime and erasure |
| `replay_policy`, `idempotency_strategy` | Preserves correctness across retries, replays, restores |
| `approval_refs`, `evidence_refs` | Audits versioned governance decisions |

**Do not let the inventory become a second sensitive data store.** Store field names, labels, purposes, references, and verification results; never copy raw payloads, tokens, or personal details into policy docs.

## 6. Field-Purpose Matrix: Deciding Which Fields to Drop

Suppose `OrderService` emits a delivery-request event. The table separates data needed for **dispatching delivery**, **contacting recipients**, and **reconciliation**:

| Source Field | Dispatch Delivery | Contact Recipient | Payment Reconciliation | Message Inclusion Decision |
|---|---|---|---|---|
| Order/shipment ID | Needed | May be needed | Reference ID needed | Keep appropriate opaque ID |
| Delivery status | Needed | May be needed | Usually unneeded | Keep on delivery event |
| Timestamp + version | Needed for processing/replay | May be needed | Needed for timeline | Keep per contract |
| Recipient name | Not always needed | May be needed | No | Send only where genuinely needed or authorized lookup |
| Street address | Unneeded for all consumers | Needed for doorstep delivery | No | Separate DTO or scoped lookup |
| Contact phone | Unneeded for internal routing | May be needed | No | Omit from shared topics; consider reference |
| Order total | Usually unneeded | No | May be needed | Send only on reconciliation stream |
| Card details/credentials | No | No | Never on routine events | Exclude from message |
| Full purchase history | No | No | No | Exclude |
| Free-text notes | Only if delivery-relevant | Risk of unexpected PII/secrets | No | Assess separately; bound content and recipients |
| Marketing campaign code | No | No | No | Exclude from delivery flow |

**A column marked "May be needed" is not automatic permission to send.** Verify step-level necessity, delivery service type, approved purpose, and personal-data processing conditions. When broadcasting to multiple consumers, follow the **least data safely shareable with that whole group**; route other fields via dedicated channels.

### 6.1. Necessity Questions for Every Field

1. **Which consumer decision or action depends on this field?**
2. **Can a boolean/result, status code, or reference replace it** without breaking business logic?
3. Does the consumer need the **current value** or the **point-in-time value**?
4. If omitted, can authorized lookup, retry, or fallback handle it?
5. Does the field carry special **labels, categories, or obligations**?
6. **Which consumers actually receive** the event/topic, including replays and DLQ viewers?
7. How **long** will data persist at each hop, and can it be deleted?
8. Could errors or schema changes introduce **excess nested fields**?

Document answers in the contract or policy review so field reductions rest on recorded reasoning rather than developer memory.

## 7. Payload Reduction Strategies

### 7.1. Purpose-Specific DTOs

Rather than serializing whole ORM entities, producers assemble DTOs containing only approved event attributes. Split `ShipmentAssigned`, `PaymentReconciled`, and `OrderStatusChanged` by need instead of overloading one `OrderUpdated` with every field.

**Pros:** clear schemas, testable, prevents new-field leaks; decouples consumers from internal domain models. **Trade-offs:** more contracts, versioning, and mapping; must ensure events do not contradict the source of truth.

### 7.2. Sending References Instead of Raw Data

Messages carry `shipment_ref` or `contact_ref`, and authorized consumers call APIs checking **service identity, tenant, assignment, purpose, and expiration**. Brokers and DLQs avoid storing raw phone numbers or addresses.

**Caveats:** references remain linkable to individuals, lookup APIs can fail or add latency, offline consumers cannot query live, and replaying old events may read mutated states. Define **TTLs, versions, consistency, fallbacks, and access bounds**. Never embed an unrestricted read token in payloads instead of raw values.

### 7.3. Minimal Snapshots for Immutable Evidence

Where replaying or auditing past transactions requires point-in-time proof, send only truly essential immutable fields: transaction reference, amount, currency, `occurred_at`, `source_version`. **Never drag along contact details or customer profiles merely for consumer convenience.**

Determine whether this snapshot requires a different **retention and recipient scope** than short-lived operational messages. Immutability does not mean keeping all copies forever.

### 7.4. Aggregation or Coarsening at the Source

Instead of streaming one million identifiable events to BI, compute periodic aggregates at appropriate granularity. Check **small groups, table joinability, and inference/re-identification risks** before downgrading derived data labels.

### 7.5. Detach Large Content From Event Streams

Never embed PDFs, images, transcripts, base64 blobs, or full conversations in events just to signal "file available." Store files in permissioned repositories and emit `attachment_ref`, MIME type, and minimal processing status. On download, authorize at the fetch endpoint, expire links, validate size/type, and manage separate retention.

### 7.6. Safe, Bounded Event Metadata

Keep operational metadata such as **message_id, event_type, schema_version, occurred_at, correlation_ref, classification/policy_ref**. Never put emails, diagnoses, customer names, access tokens, or raw text into routing keys or debug headers.

### 7.7. Compression and Serialization Are Complementary Layers

Avro, Protobuf, CBOR, or binary formats save bytes and enforce schemas, while batch/wire compression cuts transport cost. Yet **unneeded fields remain unneeded fields**. Evaluate real metrics—CPU, schema compatibility, latency, tooling—and never swap classification reviews for a codec choice.

## 8. Before-and-After Payload Minimization Example

Suppose the original event packs the entire order and customer profile:

~~~json
{
  "event_type": "ShipmentAssigned",
  "order_id": "ORD-204",
  "customer": {
    "name": "Khach hang vi du",
    "phone": "0900000000",
    "email": "demo@example.invalid",
    "address": "Dia chi gia dinh",
    "purchase_history": ["ORD-101", "ORD-122"],
    "marketing_profile": {"segment": "frequent"}
  },
  "payment": {
    "amount": 125000,
    "currency": "VND",
    "payment_method_details": "not-needed"
  },
  "shipment": {
    "shipment_ref": "SHP-204",
    "status": "ASSIGNED"
  },
  "attachment_base64": "placeholder-for-large-file"
}
~~~

This is **hypothetical data** illustrating a design flaw, not a production-approved template. Even with transport encryption, brokers and consumers receive and persist multiple full copies.

### 8.1. Thin Event for Dispatch Consumers

~~~json
{
  "message_id": "evt-204-01",
  "event_type": "ShipmentAssigned",
  "schema_version": 2,
  "occurred_at": "2026-11-30T08:00:00Z",
  "classification": {
    "label": "CONFIDENTIAL",
    "policy_ref": "shipment-events-v2",
    "purpose_id": "coordinate_assigned_shipment"
  },
  "payload": {
    "shipment_ref": "SHP-204",
    "order_ref": "ORD-204",
    "shipment_status": "ASSIGNED",
    "source_version": 17
  }
}
~~~

Dispatch consumers receive IDs and status to begin work. They **do not need** purchase history, marketing profiles, payment details, or attachments. `source_version` helps detect out-of-order arrivals; consumers still require ordering/idempotency rules.

### 8.2. Contact Lookup via Dedicated Channel

When an assigned courier needs to contact the recipient, an authorized API can return a scoped DTO:

~~~json
{
  "shipment_ref": "SHP-204",
  "recipient_name": "Nguoi nhan vi du",
  "delivery_address": "Dia chi giao gia dinh",
  "contact_method": "approved-contact-channel",
  "expires_with_assignment": true
}
~~~

In production, the API must **check permissions and purpose at query time**, return only task-needed fields, bound duration, and log minimal metadata. The `expires_with_assignment` flag here **does not enforce revocation by itself**; the backend must revoke access actively.

### 8.3. Reconciliation Consumer Uses a Separate Contract

~~~json
{
  "message_id": "evt-payment-204",
  "event_type": "PaymentSettled",
  "schema_version": 1,
  "occurred_at": "2026-11-30T08:01:00Z",
  "classification": {
    "label": "CONFIDENTIAL",
    "policy_ref": "payment-settlement-v1",
    "purpose_id": "reconcile_payments"
  },
  "payload": {
    "order_ref": "ORD-204",
    "settlement_ref": "SETTLE-204",
    "amount_minor_units": 125000,
    "currency": "VND",
    "transaction_version": 3
  }
}
~~~

Omit names, addresses, and purchase history from reconciliation events when unnecessary. Currency units and integer scales vary across systems; **contracts must specify them unambiguously** to avoid financial discrepancies. Hypothetical codes do not represent any specific payment standard.

## 9. Thin Events vs. Fat Events: Trade-Offs to Weigh

| Criterion | Thin Event / Reference | Minimal Snapshot | Full-Entity Event |
|---|---|---|---|
| **Raw data on broker** | Usually lowest | Only purpose-needed attributes | Easily exceeds scope |
| **Runtime coupling** | May depend on source API | Consumer runs self-contained | Self-contained, yet coupled to huge schemas |
| **Offline/replay** | May miss data if source mutated/deleted | Preserves point-in-time facts | Carries excess historical data |
| **Personal data protection** | Fewer copies if source API enforces auth | Needs tight auth and retention | Broad exposure surface |
| **Consistency** | Needs versions and proper read strategies | Relies on versioned snapshots | Multiple fields go stale |
| **Consumer scaling** | New consumers need lookup permissions | Clear per-purpose contracts | New consumers easily misuse extra fields |
| **Storage/transfer cost** | Low on broker, higher load on source | Balanced | Potentially high |

**No option is universally optimal.** If operations must process deliveries offline, pure references invite outages. If events must reconstruct financial history, current-state lookups fall short. Data minimization does not deny operational correctness or durability; it requires **justifying every field included**.

### 9.1. Do Not Shift Over-Collection Elsewhere

Removing raw contacts from brokers while letting any consumer call `GET /customers/{id}` to pull full profiles **is not genuine minimization**. Lookup APIs require field scope, record scope, purpose checks, rate limits, auditing, and TTLs—never becoming a wider data-exfiltration path than before.

## 10. Message Contracts, Labels, and Schema Evolution

Events must be both **data-minimal** and **semantically clear**. Contracts should specify:

| Contract Component | Example | Why Needed |
|---|---|---|
| Event type and version | `ShipmentAssigned` v2 | Track changes and test compatibility |
| Business outcome | Dispatch delivery of assigned order | Prevent adding unrelated fields |
| Field list/semantics | `shipment_ref`, `status`, `occurred_at`, `version` | Stops producers from serializing whole entities |
| Required/optional | Shipment ID required, notes optional | Avoid collecting unnecessary fields |
| Field/category labels | `personal_contact`, `internal_order_ref` | Drive controls and sharing rules |
| Producer identity | `trusted-order-service` | Verify event origin beyond string headers |
| Consumer scope | `approved-fulfillment-consumers` | Bound fan-out and authorization |
| Purpose and recipients | `coordinate_assigned_shipment` | Block reuse for marketing |
| Retention and deletion | `delivery-event-retention-v2` | Govern brokers, DLQs, and copies |
| Replay/idempotency | Event ID, source version, consumer dedupe | Handle retries, stale events, ordering |
| Data owner and approver | Owner role, approval ref | Assign change-approval accountability |

### 10.1. Example YAML Policy for a Minimal Event

~~~yaml
message_contract_id: shipment-assigned-v2
event_type: ShipmentAssigned
schema_version: 2
data_owner: order-operations-owner
technical_owner: order-messaging-team
business_outcome: coordinate_assigned_shipment
approved_purpose: fulfill_assigned_shipment
source_assets:
  - order.shipment_state
classification:
  message_label: CONFIDENTIAL
  policy_ref: shipment-message-policy
  field_categories:
    shipment_ref: business_reference
    order_ref: business_reference
    shipment_status: operational_state
allowed_payload_fields:
  - shipment_ref
  - order_ref
  - shipment_status
  - source_version
required_envelope_fields:
  - message_id
  - event_type
  - schema_version
  - occurred_at
prohibited_payload_fields:
  - customer_phone
  - delivery_address
  - payment_card_data
  - purchase_history
  - customer_free_text
  - authentication_token
approved_producers:
  - trusted-order-service
approved_consumers:
  - authorized-fulfillment-consumer
recipient_scope: assigned_active_shipments_only
runtime_controls:
  - server_side_schema_allowlist
  - authenticated_producer_and_consumer
  - topic_and_record_scope_authorization
  - no_sensitive_payload_in_logs
  - dlq_access_and_retention_control
  - replay_policy_validation
retention_rule_ref: approved-shipment-event-retention
deletion_workflow_ref: shipment-event-lifecycle
approval_ref: reviewed-message-contract-v2
review_triggers:
  - new_field
  - new_consumer
  - purpose_change
  - classification_change
  - broker_or_retention_change
  - replay_policy_change
~~~

References prefixed **approved-** or **reviewed-** are synthetic placeholders for learning. Real systems require **active authoritative records**; typing a string proves neither approval nor compliance.

### 10.2. New Fields Must Not Publish Automatically

If a domain entity gains `birth_date`, it must not leak into events via reflection-based serializers. Enforce **producer field allowlists**, schema registries, or contract validation, checking nested objects, extension maps, and fallback paths alike.

Versioning must reflect **live running consumers**, not just syntactically valid new schemas. Breaking changes may require transitional dual-publishing, adapters, or migrations; old events still need separate retention and deletion handling. Dropping a field from v2 **does not scrub it from existing copies in streams/DLQs/backups**.

### 10.3. Labels Must Follow Data, Not Just Topic Names

Naming a topic `internal-events` does not prove every message inside is INTERNAL. Derive labels from **source assets, actual fields, categories, and approved policies**. For mixed-sensitivity messages, overall protection must match the most sensitive component unless reliable field-level separation exists.

Tags like `secret` or sensitive personal data can trigger **dedicated rules** even before overall labels update. Labels never grant access by themselves: identity, purpose, tenant, and record scope must still be verified.

## 11. Producers and Consumers: Enforcing Minimization at Both Ends

### 11.1. Producers Must Select Data Before Serializing

Do not serialize entire objects and strip a few keys via blacklists if schemas evolve often. Unlisted new fields will leak automatically. Prefer **explicit allowlist DTOs**, type and size validation, protected headers, and blocking invalid payloads **before publishing**.

### 11.2. Consumers Must Not Trust Payloads Merely Because They Came From an Internal Broker

Consumers must verify producer/route identity via trusted mechanics, schema version, category/label, scoped authorization, and data necessity. Never accept an arbitrary `tenant_id` field as proof of scope. Consumers must also avoid logging full payloads or saving excess fields into local tables "for future convenience."

### 11.3. Minimal Producer Pseudocode

~~~python
APPROVED_FIELDS = {
    "shipment_ref",
    "order_ref",
    "shipment_status",
    "source_version",
}

def build_shipment_event(order, assignment, policy, trusted_context):
    if not policy.active_for("fulfill_assigned_shipment"):
        raise PermissionError("Message policy not active")
    if not trusted_context.is_authorized_source(order):
        raise PermissionError("Source not authorized")

    # Explicit projection: never serialize the whole domain entity.
    candidate = {
        "shipment_ref": assignment.public_reference,
        "order_ref": order.public_reference,
        "shipment_status": assignment.status,
        "source_version": assignment.version,
    }

    if set(candidate.keys()) != APPROVED_FIELDS:
        raise ValueError("Unexpected message fields")
    if not policy.validate_values(candidate):
        raise ValueError("Invalid field values")

    return {
        "message_id": trusted_context.new_event_id(),
        "event_type": "ShipmentAssigned",
        "schema_version": 2,
        "occurred_at": trusted_context.event_time(),
        "classification": {
            "label": policy.effective_label,
            "policy_ref": policy.id,
            "purpose_id": "fulfill_assigned_shipment",
        },
        "payload": candidate,
    }

def publish_shipment_event(event, broker, trusted_context):
    trusted_context.validate_whole_envelope(event)
    trusted_context.assert_no_sensitive_header_values(event)
    # Audit logs event ID, type, decision, and policy only—no raw payload.
    trusted_context.audit_metadata_only("publish_attempt", event["message_id"])
    broker.publish_to_approved_topic(event)
~~~

This is **pseudocode** illustrating a pattern, not a complete secure library or implementation. Production requires partial-failure handling, transactions, idempotency, broker ACLs, size caps, timeouts, serialization, schema migration, race checks, and ensuring audits themselves stay free of excess personal data.

### 11.4. Consumers and Schema Policies

~~~python
def consume_shipment_event(event, actor, policy_registry, trusted_services):
    policy = policy_registry.find(event["classification"]["policy_ref"])
    if policy is None or not policy.active:
        return "DENY_POLICY"
    if not trusted_services.producer_authenticated_for(event):
        return "DENY_SOURCE"
    if actor.service_id not in policy.approved_consumers:
        return "DENY_CONSUMER"
    if event["event_type"] != "ShipmentAssigned":
        return "DENY_EVENT"
    if event["schema_version"] not in policy.accepted_schema_versions:
        return "REVIEW_SCHEMA"

    payload = event["payload"]
    if not policy.payload_fields_allowed(payload):
        return "DENY_EXTRA_FIELDS"
    if not trusted_services.record_and_purpose_allowed(actor, payload, policy):
        return "DENY_SCOPE"
    if trusted_services.was_already_processed(actor, event["message_id"]):
        return "ALREADY_PROCESSED"

    trusted_services.apply_idempotent_shipment_update(actor, payload)
    return "ACCEPTED"
~~~

**Warning:** producer identity cannot be verified from a string inside the body; rely on broker identity, signatures, or trusted channels. Record/purpose validation may require checking the source system, especially when an order transfers from partner A to B. Missing policies must fail closed rather than allowing by default.

## 12. Outbox, Retries, and Replays: Keeping Them Both Small and Correct

### 12.1. Transactional Outbox Does Not Mean Storing Whole Entities

When updating a database and emitting events, systems often use a **transactional outbox** to avoid DB-commit-without-publish bugs. Yet outbox rows are **another payload store** needing minimal schemas, labels, permissions, and retention. Never use an outbox as an excuse to store full raw entity JSON indefinitely.

### 12.2. Retries Need Idempotency and Age Caps

Messages may redeliver on timeouts or consumer errors; **at-least-once delivery** is common. Consumers must prevent duplicate side effects via event IDs, business idempotency keys, or versioning. If messages carry business expiration (canceled delivery, revoked contact access), verify **whether stale events are still permitted** before retrying.

### 12.3. Replay Is Not an Indefinite Reuse License

Replaying from streams or backups can send old messages to new consumers, new purposes, or under changed policies. Check versions, recipients, permissions, deletion status, and business boundaries; never let historical authority bypass current permissions. If replay serves a separate authorized audit, define a **dedicated purpose and conditions**.

### 12.4. Understanding Compaction, Tombstones, and Retention Properly

In streams supporting **log compaction**, keeping the latest record per key does not mean immediate physical deletion of prior versions across segments or replicas. A **tombstone** is usually a logical delete marker in certain engines; when old data actually vanishes depends on broker settings, replicas, consumers, archives, and backups. Never promise personal-data erasure solely from sending a null-payload message; verify the entire ecosystem.

## 13. Brokers, DLQs, Logs, and Backups: Where Payloads Quietly Multiply

| Store / Stream | Risk When Messages Hold Excess Data | Controls |
|---|---|---|
| **Brokers/replicas** | Long retention or replication across nodes/regions | Minimal schemas, ACLs, encryption, purpose-based retention |
| **Retry queues** | Repeated redelivery of raw payloads | Bounded retries/TTLs, permissions, no extra debug fields |
| **Dead-letter queues** | Failed payloads hold PII/secrets and linger | Strict permissions, expiry schedules, metadata-only dashboards, controlled redrive |
| **Producer logs** | Serialized objects dumped on publish failures | Log event ID, schema, error code; never raw bodies |
| **Consumer logs/APM** | Trace baggage or exceptions attach headers/bodies | Filter at source; test both happy and error paths |
| **Stream processors/ETL** | State stores, checkpoints, or joined payloads | Field minimization, derived labels, retention, and access control |
| **Search/BI/AI** | Fan-out into indexes, prompts, or reports | Separate purposes, bounded data/consumers, downstream deletion |
| **CDC connectors** | Whole rows or before/after images exceed purpose | Configure table/column selection, schema review, protect connector logs |
| **Backups/DR** | Restoring old copies brings back dropped fields or deleted data | Lifecycle, restore permissions, post-restore deletion/label reconciliation |
| **Staging/test** | Replaying production events holding real data | Synthetic messages by default; bounded approved exceptions |
| **Debug/export files** | Queue dumps exported as CSV/JSON outside stores | Restrict exports, TTLs, recipient controls, cleanup |

### 13.1. Do Not Move Sensitive Data Into Headers to Keep the "Payload Clean"

If the body holds only an ID while trace headers carry **phone numbers, emails, access tokens, or customer notes**, total transported sensitive data has not dropped. Observability agents often capture headers without bodies, opening a parallel leak channel. Inspect the entire envelope and auxiliary logging paths.

### 13.2. DLQs Are Real Data Stores, Not Merely Error Plumbing

DLQs require data owners or clear governance, debug authorization, explicit retention, item caps, controlled redrive, and deletion mechanics. If an old message holds revoked data, never **blindly redrive** it past current policies or business state. For leaked secrets, follow security incident procedures; clearing the DLQ alone fails if tokens were exposed.

## 14. Label-Based Controls When Minimizing Payloads

Dropping fields can create **derived messages** whose contents differ from originals. Track source/lineage and classify resulting messages:

| Case | Classification Decision to Consider |
|---|---|
| Copying a CONFIDENTIAL event to another broker | Do not auto-downgrade for changing transport |
| Keeping only an opaque ID from a CONFIDENTIAL asset | Assess linkability, recipients, and metadata; never call anonymous automatically |
| Aggregating personal data | Check small groups and cross-source joins before lowering protection |
| Redacting PII fields from an export | Inspect actual emitted copy, side fields, metadata, and logs |
| Joining two thin events into a user profile | Can create new sensitive info; re-evaluate output label |
| AI summarizing a chat sequence | Output can still expose source info and carries separate retention |

Labels **are not authorization**. An INTERNAL event still requires checking producer/consumer, purpose, tenant, and record scope. Category tags like **secret** can mandate **never emitting raw tokens into this broker**, even if the overall message label is outdated.

## 15. Retention, Deletion, and Data Subject Rights

Message minimization shrinks sensitive exposure on brokers yet **does not guarantee proper deletion**. Know which copies exist, why they are kept, and what happens when source records change/delete or access is revoked.

### 15.1. Retention Spans Multiple Layers

| Layer | Retention Objective | Question |
|---|---|---|
| **In-flight messages** | Sufficient for valid retries | After how long does the task lose meaning? |
| **Broker logs/streams** | Sufficient for consumers, replays, or approved needs | Which history does replay actually require, and for how long? |
| **DLQs** | Sufficient to investigate and fix anomalies | Who can read, and how are items purged? |
| **Outbox** | Sufficient to guarantee publishing and status tracking | Must already-sent outbox rows remain? |
| **Consumer state** | Follows business outcome lifecycle | Which fields were persisted as separate copies? |
| **Logs/audits** | Sufficient for operations/essential proof | Can only IDs, decisions, and timestamps replace payloads? |
| **Backups/DR** | Aligned with recovery goals and approved schedules | Are restores and deleted data controlled? |

**Never derive durations mechanically from labels.** A RESTRICTED event may need only seconds in a queue, whereas a CONFIDENTIAL transaction may require longer business recordkeeping under valid obligations. Labels govern protection while alive; retention depends on purpose and applicable obligations.

### 15.2. Deletion Scenario When Events Already Exist in Streams

1. Confirm **purpose, conditions, and scope** of the valid deletion/revocation request; record asset/ref minimally.
2. Stop unauthorized new publishing; inspect consumers and records in brokers, queues, DLQs, state stores, indexes, and partners.
3. Disposition source and derived copies per policy and technical feasibility; avoid spawning out-of-scope copies.
4. For append-only streams, enforce retention and access restrictions; if targeted deletion/compaction exists, understand its **limits and lag**.
5. Guard replays so old messages do not **resurrect deleted/revoked data or permissions**; use deletion states, denylists, or sync controls, protecting deletion metadata itself.
6. For backups within valid windows, restrict restores and reapply deletions/revocations upon recovery.
7. Record outcomes, approved exceptions, pending items, and per-system evidence. Never claim "deleted everywhere" without basis.

### 15.3. Opaque References Do Not Guarantee "Forgetting" Everything

If events hold only `customer_ref`, deleting the source mapping blocks consumers from pulling profiles; yet **IDs, event timestamp histories, relationships, and prior consumer copies** can still permit inference or identification. Assess in context and govern lineage/retention of those copies.

## 16. Observability Without Collecting Raw Payloads

Messaging systems still need error detection, throughput, lag, and replay visibility. Observe via **minimal operational metadata** instead of dumping contents:

| What You Need to Know | Minimal Data to Log | Unneeded by Default |
|---|---|---|
| Did the event publish? | Event ID, type, schema version, timestamp, outcome | Customer name/address, full JSON |
| Which consumer failed? | Consumer ID, error code, retry count, offset/ref | Payloads and tokens |
| Did a message exceed limits? | Size bucket, field count, schema validation outcome | Individual field values |
| What data tier is flowing? | Policy label/category with restricted viewers | Verbatim PII samples |
| Why was an event blocked? | Policy code and denial reason | Raw violating values |
| Were retries/replays handled? | Message ID, idempotency outcome, source version | Entire source records |

**Even references, categories, and timestamps can be sensitive** if linkable to individuals. Audits need authorization, retention, and clear purpose; never treat all metadata as public.

### 16.1. Do Not Let Serializer Errors Leak Data

Exceptions and tracing middleware sometimes print entire objects when serialization fails. Test **validation errors, consumer timeouts, broker disconnects, DLQ redrives, poison messages, and parser failures**—not only happy paths. For third-party observability tools, inventory where event data flows and configure filters to strip raw bodies/headers.

## 17. Measuring Payload Reduction Effectiveness

Measure success by combining **data reduction**, **information protection**, and **business quality**:

| Metric | How to Measure | What to Avoid |
|---|---|---|
| **Payload p50/p95/max** | Byte sizes by event type, version, environment | Averages masking huge outlier payloads |
| **Sensitive field exposure** | Count of sensitive fields on contracts/streams | Field counts hiding free-text JSON blobs |
| **Purpose coverage** | Approved-justification fields / actually emitted fields | Approved contracts bypassed by serializers |
| **Consumer fan-out** | Actual receivers per event type and purpose | Counting intended groups while missing shadow subscribers |
| **Storage footprint** | Broker bytes, DLQs, outboxes, state stores, backups per period | Confusing logical bytes with compressed/replicated physical bytes |
| **DLQ aging** | Failed messages past approved thresholds | Keeping messages forever for debug convenience |
| **Unexpected-field incidents** | Schema checks catching fields outside allowlists | Logging sensitive values just to count violations |
| **Negative test pass rate** | Blocked extra fields, wrong-tenant consumers, stale replays | Testing schemas without testing authorization |
| **Consumer correctness** | Accurate delivery/reconciliation, idempotent retries, zero lost txns | Shrinking bytes while breaking business logic |
| **Dependency latency** | Lookup/fallback latency when using references | Overloading sources and triggering outages |
| **Deletion propagation** | Verified targets / total targets requiring action | Claiming full deletion while valid backups remain |

### 17.1. Reading Metrics Accurately

Dropping p95 payloads from 20 KB to 2 KB is a solid engineering win, yet sending **one access token in headers** leaves severe risk intact. Conversely, moving contacts off streams onto APIs raises request rates and latency; measure end-to-end rather than bytes/message alone.

### 17.2. Budgets and Guardrails

Enforce **max payload budgets**, **allowed field lists**, **field-growth alerts**, and **mandatory reviews on new consumers or sensitive categories**. Size caps are only secondary: a 40-char token is far riskier than a 10 KB public catalog payload. Target p95/max bounds and record limits must be set by system owners from real load and business needs.

## 18. Pre-Deployment Testing

| Scenario | Expected Outcome |
|---|---|
| Producer attempts to serialize whole `OrderEntity` | Schema/allowlist tests reject unapproved fields |
| `customer_phone` added to domain model | Dispatch events do not auto-emit the new field |
| Topic key holds email or phone number | Envelope checks detect/block leak path per policy |
| Header holds access token during exception | Token not emitted/logged; triggers secret incident if exposed |
| Consumer has wrong tenant or lacks approval | Cannot receive or dereference out-of-scope IDs |
| Marketing subscribes to delivery topic | ACLs and purpose policies block unneeded data |
| Mandatory event lacks label/policy ref | Fails closed rather than defaulting to INTERNAL/PUBLIC |
| Duplicate event after retry | Consumer avoids duplicate transactions or alerts |
| Out-of-order event arrival | Versioning or business rules prevent overwriting newer state |
| Reference expired or order reassigned | Lookup API denies once assignment ends |
| Lookup API outage | Follows approved RTO/RPO fallback; never calls broad endpoints |
| Payload holds unexpected nested objects | Validation rejects or quarantines; discards excess |
| Parser cannot read attachment | Never assumes "clean"; handles safely per policy |
| Message routed to DLQ | Tight retention/ACLs; dashboard hides raw payloads |
| Redrive after policy change | Enforces current permissions and conditions |
| Replay from pre-deletion backup | Never resurrects data deleted beyond scope |
| Legacy events carry deprecated fields | Migration/retention plan exists; new schema alone does not erase old copies |
| Staging replays production events | Uses synthetic data or approved exceptions only; zero secrets |
| Logging on publish/deserialize failures | Safe metadata only; zero bodies/PII/secrets |
| Small-group BI aggregates | Never auto-labeled PUBLIC; inference risk assessed |

### 18.1. Operational Readiness Testing

Alongside security tests, validate **consumer throughput, lookup timeouts, peak load, idempotency, outbox relays, replays, partitioning, message ordering, and latency during source outages**. A payload-shrinking design that makes consumers miss delivery SLAs needs adjustment before sign-off.

## 19. Governance: Who Is Accountable for Payloads?

| Role | Responsibility |
|---|---|
| **Business/Product owner** | Defines required outcomes and genuinely needed fields |
| **Data owner** | Accountable for labels, purposes, and sharing scope within authority |
| **Data steward** | Maintains inventories, field-purpose maps, lineage, categories, schema change history |
| **Producer team** | Minimal DTOs, controlled mappings, event semantics, validation |
| **Consumer team** | Validates purpose/record scope, avoids storing extra fields, manages derived data |
| **Platform/Messaging** | Broker ACLs, schema enforcement, retention, DLQs, observability, backups |
| **Security** | Evaluates exposure, labels, secrets, permissions, incidents, negative tests |
| **Privacy/Legal** | Reviews processing/sharing conditions and contextual obligations |
| **SRE/Operations** | Measures throughput, backlogs, RTO/RPO, restore drills, replays, failure modes |
| **Partners/vendors** | Processes strictly within approved purpose, scope, lifetime, onward-sharing rules |

### 19.1. Review Triggers

- Adding fields to events, nested objects, attachments, or headers.
- Adding consumers/partners, expanding fan-out, switching topics, or bridging systems.
- Switching between references and snapshots, or altering TTLs/lookup patterns.
- Reusing messages for marketing, analytics, AI, or training new models.
- Changing source labels/categories, sharing policies, or tenant boundaries.
- Modifying broker, DLQ, outbox, backup retention, or replay plans.
- Detecting payload leaks in logs, lost labels on transforms, exposed tokens, or out-of-scope access.
- Upgrading serializer schemas, CDC connectors, large-file handlers, or observability platforms.

Do not wait for an annual audit. Tie **schema reviews and change management** directly to pull requests, migrations, and new subscriber grants.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Compressed payloads mean minimized data" | All PII remains decompressible | Strip unneeded fields/records before compressing |
| "Encrypted means send anything" | Consumers decrypt and copy data | Enforce purpose, field scope, recipient auth |
| Serializing whole ORM entities | New fields auto-flow into streams | Purpose-specific DTOs and allowlists |
| Sending full customer objects "so consumers pick" | PII fan-out and secondary uses | Split events/channels by need |
| Using emails as message keys | Keys/logs/partitions leak identifiers | Appropriate references; review metadata permissions |
| Using references whose API returns whole profiles | Shifts exposure to another endpoint | Field/record/purpose enforcement at source |
| Using thin events for mandatory transaction proof | Replays can read mutated states | Minimal immutable snapshots when truly needed |
| Dropping versions and idempotency to save bytes | Retries cause duplicate or out-of-order updates | Keep essential technical metadata |
| Minimizing only new producer versions | Old events linger in DLQs/backups | Migration and lifecycle for legacy copies |
| Treating compaction as instant erasure | Replicas, segments, archives, consumer stores remain | Verify end-to-end retention and deletion |
| Turning off all logs out of leak fear | Breaks troubleshooting, detection, recovery | Minimal audit metadata, permissions, TTLs |
| Replaying prod events in tests by default | Sensitive copies spread to staging | Synthetic fixtures and controlled exceptions |
| Lowering labels because names are omitted | Linkable IDs/aggregates remain sensitive | Assess lineage and inference risk |
| Deleting source messages ends the task | Consumers, indexes, exports, backups remain | Data maps and per-target completion evidence |

## 21. Case Study Exercise: Improving a Delivery Pipeline

**Context.** An e-commerce platform runs a message broker. `OrderService` emits `OrderUpdated` with the entire order object to six consumers: warehouse, delivery, payments, customer support, reporting, and marketing. The payload includes name, address, phone number, total amount, purchase history, proof images, and free-text notes. Events stay for 30 days, DLQs have infinite retention, and consumers log raw payloads on errors. Marketing uses events to build segments; staging replays production streams. Developers propose **compressing payloads** to fix storage costs.

### 21.1. Questions

1. Why does compression fail to solve the full problem? List security, storage, and privacy risks.
2. Design separate message types/DTOs for **warehouse, delivery, and payment reconciliation** with minimal fields.
3. When should you use **opaque references** vs. **point-in-time snapshots**?
4. For marketing and BI, what purposes, conditions, and derived-data designs must be reviewed?
5. Propose controls for **headers, keys, broker ACLs, retries, DLQs, logs, backups, and staging**.
6. How do you handle old messages still holding a phone number validly requested to be deleted?
7. Define tracking metrics and negative tests prior to rollout.
8. Who must approve schemas, consumer scopes, retention, and new processing activities?

### 21.2. Reference Answers

**Q1:** compression shrinks bytes without removing sensitive fields, recipient scope, or lifetime. Consumers, DLQs, logs, and backups still decompress and store entire profiles. Evaluate copies and purposes, not just throughput.

**Q2:** emit `ShipmentAssigned` with `shipment_ref`, `order_ref`, `status`, `occurred_at`, `source_version`; warehouse receives pick-prep events with order ID and minimal SKU/quantities for assigned orders; `PaymentSettled` holds transaction/settlement ref, amount, currency, and appropriate timestamps. **Omit** purchase history or credentials unless an approved function requires them.

**Q3:** references work when consumers need live info, hold lookup permissions, and the source meets availability; minimal snapshots fit immutable transaction proof or offline execution. Define versions, expiry, idempotency, and recovery rules.

**Q4:** marketing does not gain rights to raw events merely by subscribing to the broker. For valid analytics purposes, authorized owners must review scope and processing conditions, preferring appropriate aggregates free of unnecessary PII and checked for small-group linkage risks.

**Q5:** exclude emails/tokens from keys/headers; enforce producer/consumer broker ACLs; use schema allowlists and field labels; give DLQs owners, permissions, and TTLs; log metadata only; govern backup/restore schedules; run staging on synthetic data while auditing lingering sensitive copies.

**Q6:** consult the data map covering source, broker, DLQ, consumer stores, indexes, exports, and recipients; purge where feasible, block new emissions and stale replays, manage retention on valid streams/backups, record exceptions with evidence, and prevent post-restore resurrection.

**Q7:** measure p50/p95 bytes, sensitive field counts, fan-out, DLQ aging, unauthorized consumers, schema violations, lookup latency, and idempotency rates. Test adding `phone` to entities, token-bearing headers, cross-tenant consumers, duplicate events, out-of-order arrivals, stale references, post-deletion replays, error logs, restores, and staging.

**Q8:** business owners validate needs and operational impact; data owners/stewards govern data types and purposes; security/privacy/legal review risks and terms; producer/consumer teams, messaging platform, and SRE implement contracts, controls, retention, and recovery. Purpose or recipient changes require separate authorized sign-off.

## 22. Message Payload Minimization Checklist

- [ ] Inventoried **events/commands, owners, producers, consumers, sources, and purposes**.
- [ ] Every field has documented **business necessity** and specific consumers; no raw entity serialization.
- [ ] Enforced **field/record allowlists**, checking nested objects, attachments, and newly added fields.
- [ ] Evaluated **thin events, references, minimal snapshots, aggregates, and redaction** per business need.
- [ ] Distinguished **information minimization** from compression, encryption, and serialization.
- [ ] Bodies, keys, headers, topics, trace baggage, and error logs contain no excess sensitive data.
- [ ] Reliable labels/categories, policy references, schema versions, and lineage are maintained.
- [ ] Producers and consumers enforce identity, purpose, tenant, record scope, and field scope.
- [ ] Adding consumers, changing schemas, or shifting purposes triggers sharing-scope re-reviews.
- [ ] Events preserve essential technical metadata for correctness, idempotency, and ordering.
- [ ] Reference APIs enforce permissions, TTLs, resilience, and check authorization at call time.
- [ ] Immutable-snapshot transaction evidence is separated from mutable current data.
- [ ] Brokers, outboxes, retries, DLQs, consumer state, indexes, and BI enforce matched retention/ACLs.
- [ ] Logs/audits store only essential metadata; happy and error paths are tested.
- [ ] Staging/test use synthetic data; no default production replays.
- [ ] Never assume compaction, tombstones, or schema changes erased all legacy copies.
- [ ] Implemented deletion/revocation workflows and anti-resurrection guards for replays/restores.
- [ ] Measured **payload sizes, sensitive field exposure, fan-out, correctness, and latency**.
- [ ] Negative tests cover extra fields, wrong tenants, missing policies, token headers, DLQs, and replays.
- [ ] Documented owners, review triggers, approval evidence, and periodic re-review schedules.

**Remember:** reducing message payloads is not simply **making JSON smaller**. It is bounding **the exact facts and attributes exchanged**, for the right consumers, purpose, and time—then protecting every place messages persist or replicate. Sound design combines minimal DTOs, schemas/labels, scoped authorization, justified references or snapshots, safe retries/replays, lifecycle-managed logs/DLQs/backups, and end-to-end testing. The ultimate goal is **fewer sensitive records existing while preserving business correctness and resilience**.
