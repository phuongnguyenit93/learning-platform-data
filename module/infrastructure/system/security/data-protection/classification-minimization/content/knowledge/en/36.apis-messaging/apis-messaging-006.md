# Message label: labeling and enforcing data protection policies across APIs, events, and messages

A **message label** is classification and governance metadata **attached to a message or payload fields** to describe the data in transit: sensitivity level, data categories, processing purpose, permitted tenant/subject, origin, schema version, retention requirements, region/recipient restrictions, and approval evidence. A message can be an **event, command, notification, asynchronous processing result, CDC record, job payload, or queue message**. Labels support discovery, routing, compatibility checks, and access decisions; **the label string itself does not encrypt data, does not block consumers, and does not make data disappear once a queue TTL expires**.

This lesson belongs to the **APIs and messaging** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` service, aiming to teach how to **design data classification and minimization policies** from inventory, sensitivity labeling, processing purpose, and sharing scope to **masking, collection limitation, retention, data deletion, log protection, copies, and test data protection across the entire lifecycle**. In distributed systems, a message is often a **new copy of data**: it can be delivered to many consumer groups, retained in brokers far longer than an HTTP request, and show up in dead-letter queues, backups, stream replays, and logs/traces. Therefore, labeling must go hand in hand with **data contracts, producer and consumer authorization, transport protection, copy reconciliation, and lifecycle governance**.

> **Principle:** Never trust `sensitivity=PUBLIC` or `purpose=ANALYTICS` sent by the caller. Labels can be placed in metadata, headers, envelopes, or registries, yet **the final access decision relies on verified labels, producer identity/authority, actual payload/schema, purpose, and recipient permissions**. A producer authorized to emit a message does not automatically gain authority to authorize every consumer to decrypt or export Restricted data.

**Learning objectives:** After this lesson, learners can distinguish message labels from routing keys, message headers, schema metadata, and trust claims; design taxonomies covering sensitivity/data category/purpose/tenant/retention/geo/copy limits; determine message-level and field-level labels; build envelopes/versioning/provenance and label propagation across transforms/fan-outs; enforce policies across API–producer–broker–consumer–export; govern schema drift, event replay, retries/DLQ, CDC, deletion/tombstones, encryption, audit, and retention; and produce YAML, JSON, Java/Spring Boot, SQL registry models, Mermaid diagrams, negative tests, case studies, and checklists.

**Boundaries:** The identifiers, policies, diagrams, sample APIs/events, retention schedules, and code below are **illustrative**, not default production syntax for a specific broker or legal mandate. Kafka headers, RabbitMQ properties, cloud queue/message attributes, CloudEvents, schema registries, and SaaS platforms **differ in data types, metadata size limits, permissions, filtering capabilities, copy storage, and compatibility**. Always verify the exact version and control plane/data plane behavior of your specific product. Expert Content QA at STEP 6 has not yet been performed.

## 1. Why do messages need dedicated labels?

An HTTP request might collect `delivery_phone` for shipping, and then a service accidentally emits an `OrderUpdated` event carrying the entire `Order` entity. The event fans out to Warehouse, Search, Support, Fraud, Notifications, and partner integrations; many consumers **do not need the phone number**, yet they received and may persist it. Having the database column `delivery_phone=RESTRICTED` labeled at rest does not guarantee the event serializer or broker understands or preserves that label.

Key questions to answer:

1. Which **data categories** does a specific message contain, including nested fields, attachments, and URLs?
2. **Which origin is authorized to emit** this message type onto a topic/queue?
3. Is the message a **business event, command, notification, telemetry, or CDC**; how do permissions differ for each?
4. Who may **receive metadata**, and who may **view plaintext or raw payloads**?
5. What is each consumer's **purpose**; does it genuinely need every field?
6. Can a **tenant or subject** be inferred through keys, headers, trace IDs, or correlation IDs?
7. Can labels be **altered or downgraded during relay, transformation, retry, or DLQ routing**?
8. What copies exist across **broker retention, consumer databases, search indexes, caches, backups, object exports, and APM**?
9. Does the message remain accessible after **data deletion or permission changes** at the source?
10. When an event schema adds a new field, **will older consumers receive unclassified data**?

**Message labels support decisions on “what may be received, read, stored, and forwarded at what level”**, rather than replacing data scope controls at event creation time.

## 2. Commonly confused concepts

| Concept | Meaning | What it does not guarantee on its own |
| --- | --- | --- |
| **Message label** | Classification/governance tag about a message and payload. | Actual access control enforcement. |
| **Payload field label** | Per-field/path tag, e.g., `contact.phone=RESTRICTED`. | Broker automatically masking the field for consumers. |
| **Header/attribute/property** | Protocol carrier for metadata. | Authenticity, confidentiality, or integrity of the label. |
| **Routing key/partition key** | Selects queue, partition, or processing group. | Protection label and tenant isolation. |
| **Schema ID/version** | Specifies structure and decoding rules. | Correct classification for every data field. |
| **Event type** | Event name, such as `OrderShipped`. | That only necessary fields were emitted. |
| **Correlation/trace ID** | Links processing and observability. | Anonymity; refs may link back to an individual. |
| **Tenant/subject ref** | Constrains processing scope. | Caller authority to claim that tenant. |
| **Purpose ref** | Approved purpose in registry. | That the consumer actually holds a valid assignment. |
| **Retention policy ref** | Reference to keep/delete policy. | Broker/topic actually configured with matching TTL/compaction. |
| **Encryption key ID** | Cryptographic key/prefix identifier. | That only authorized consumers can decrypt. |
| **Policy decision/approval ref** | Decision evidence from authoritative source. | Approval remaining valid for newer payload versions. |

**Critical distinction:** A producer sending header `x-data-classification: restricted` is **providing metadata**, not enforcing policy at the broker or consumer. A broker accepting a message does not mean the publisher was authorized for the **purpose, tenant, every field, and target recipients**.

## 3. Multi-dimensional independent label taxonomy

A label schema should use **clear, version-managed values**, avoiding cramming all semantics into a single string like `restricted-prod-eu-365d`.

| Logical tag | Question | Example |
| --- | --- | --- |
| `sensitivity` | Overall sensitivity tier? | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. |
| `data_categories` | Which categories of data? | `ORDER_TRANSACTION`, `PERSONAL_CONTACT`, `FINANCIAL_REF`. |
| `purpose_ref` | Permitted for which purpose? | `FULFILLMENT`, `SECURITY_INVESTIGATION`. |
| `tenant_scope_ref` | Belongs to which tenant or tenant set? | Opaque tenant scope from IAM/catalog. |
| `subject_scope_ref` | Bound to which subject/record? | Opaque record/subject ref, when needed and authorized. |
| `source_asset_ref` | Which origin/owner created the data? | Catalog reference, not raw URL. |
| `schema_ref/version` | Applies to which structural schema? | `order_shipped_v4`. |
| `classification_decision_ref` | Who approved it, when, based on what evidence? | `decision_demo_042`. |
| `allowed_recipient_policy_ref` | Which consumer/recipient group is authorized? | `shipment_consumers_v3`. |
| `geo_policy_ref` | Region/account/processor constraints? | `approved_messaging_regions_v2`. |
| `retention_policy_ref` | How long kept in broker/target and why? | `contact_delivery_events_v2`. |
| `integrity/issuer_ref` | Where does trusted label identity come from? | Policy/issuer identity reference. |
| `review_state` | Approved or still pending? | `APPROVED`, `REVIEW_REQUIRED`. |
| `content_version_ref` | Which payload version is covered by approval? | `event_payload_v4_opaque`. |

These sensitivity levels are an **illustrative vocabulary**; organizations must define their concrete taxonomy. `UNKNOWN` or a missing label **does not mean `PUBLIC`**. Even when sensitivity is known, **purpose and recipient** still govern access: `CONFIDENTIAL` never implies every internal consumer may read it.

### Labels can be constrained by broker limits

Headers and message attributes often have size and type limits. Never copy full classification evidence or decisions into message headers. Carry **opaque refs and versions** inside the message, keep detailed records in a **trusted policy/catalog registry**, and verify at the consumer PEP.

## 4. Labeling levels: topic, message, field, attachment, derived artifact

| Level | When used | Blind spots |
| --- | --- | --- |
| **Cluster/account** | Baseline security/region and infrastructure owner. | Unaware of per-topic/tenant data. |
| **Topic/queue/stream** | Security floor for all messages on that resource. | Mixed content and new payload versions. |
| **Message/envelope** | Classifies each event/command on a mixed topic. | Does not auto-mask a Restricted field for consumers. |
| **Payload field/JSON path** | `contact.phone` Restricted, `status` Internal. | Brokers do not auto-enforce field-level; needs producer projection. |
| **Record/subject/tenant scope** | Routes permissions per customer/tenant/record. | Caller-supplied tags can be forged. |
| **Batch/chunk** | Messages carrying multiple records. | One sensitive record may require restricted controls for the whole batch. |
| **Attachment/blob reference** | Object storage files, URLs, documents. | Reference does not auto-propagate file labels, permissions, or retention. |
| **Derived message/output** | Masked hints, aggregates, exports, retries, DLQs. | Transformations/recipients can change sensitivity and lifecycle. |

### Overall label vs. per-field labels

If an event carries `status=SHIPPED` (Internal), `order_ref` (Confidential), and `delivery_phone` (Restricted), the **message-level sensitivity floor** must match the most sensitive data transported, never an average. Still, a `Finance` consumer does not need the raw phone; the better design is usually **purpose-separated message contracts** or **producer-side projection**, rather than sending a raw Restricted event to all subscribers and trusting them to strip fields.

### Mixed batches

If a batch holds records from tenants A and B, **you cannot tag it `tenant=A` and share the entire batch**. Split batches by tenant/purpose or apply trusted per-record authorization before emitting, and protect the batch at the highest sensitivity present in the actual data.

## 5. Example of a governed event envelope with labels

The JSON below is **not a mandatory standard format**, and `demo` values are not real customer data. The payload is minimized for logistics consumers.

```json
{
  "message_id": "evt_demo_6d1",
  "event_type": "ShipmentReady",
  "event_schema_ref": "shipment_ready.v4",
  "occurred_at": "2026-11-30T08:00:00Z",
  "producer_ref": "shipping_service",
  "tenant_scope_ref": "tenant_opaque_demo_a",
  "order_ref": "order_opaque_demo_14",
  "label": {
    "schema_version": 3,
    "sensitivity": "RESTRICTED",
    "data_categories": [
      "ORDER_TRANSACTION",
      "PERSONAL_CONTACT"
    ],
    "purpose_ref": "SHIPMENT_FULFILLMENT",
    "classification_decision_ref": "label_demo_104",
    "recipient_policy_ref": "shipping_workers_v2",
    "retention_policy_ref": "delivery_workflow_v3",
    "geo_policy_ref": "messaging_approved_regions_v2",
    "source_asset_version_ref": "orders_schema_v23",
    "decision_state": "APPROVED"
  },
  "data": {
    "shipment_ref": "shipment_opaque_demo_07",
    "delivery_phone": "+00-000-000-demo"
  }
}
```

**Reading it accurately:** The label states what is **declared and approved in the registry**, yet consumers must still **authenticate the source, bind tenant scope, verify permissions/assignments, check the field contract, and enforce keys/versions**. Someone crafting JSON resembling this sample does not gain authority to publish to a production topic. The `delivery_phone` value is synthetic; production must protect the raw field whenever genuinely required.

### An event for analytics should look different

```json
{
  "message_id": "evt_demo_aggregate_1",
  "event_type": "DailySalesAggregateReady",
  "event_schema_ref": "daily_sales_aggregate.v2",
  "label": {
    "sensitivity": "CONFIDENTIAL",
    "data_categories": ["AGGREGATE_SALES"],
    "purpose_ref": "APPROVED_SALES_REPORTING",
    "classification_decision_ref": "label_demo_105",
    "decision_state": "APPROVED"
  },
  "data": {
    "period": "2026-11-29",
    "order_count": 1250,
    "total_amount_minor": 91500000,
    "currency": "VND"
  }
}
```

An aggregate is not automatically `PUBLIC`: you must evaluate **small-group size, joinability and re-identification risk, recipient rights, time window, source, and transformation method**. Example content is structural only.

## 6. Message labels differ from routing headers and partition keys

Brokers carry metadata to deliver messages; not all metadata carries security assurances.

- **Topic/queue name:** identifies the channel; can bind resource-level IAM but knows nothing of per-field categories.
- **Routing key:** selects exchange bindings/queues, not proof of recipient authorization.
- **Partition key:** governs ordering and partition distribution, sometimes misused for customer/email; **never place raw PII/secrets** here.
- **Correlation ID:** supports tracing, can link multiple actions of a person; do not assume anonymity.
- **Trace/baggage attributes:** propagate across services and APM; never put full sensitive labels or bearer grants inside them.
- **Message header:** transports label references/types/versions, not proof that the label is signed or protected.
- **Payload schema ID:** assists decoding/validation, yet a schema may still include Restricted fields.

**Label-based routing is only path selection**; **recipient permission and payload projection** must still be enforced in the right places. A Kafka consumer with topic read access can already fetch records absent another layer; do not assume Kafka headers enforce per-record ABAC automatically.

## 7. Avoiding PII and secrets in headers and labels

Header fields frequently appear in **broker diagnostics, interceptor logs, traces, DLQ error details, monitoring, audits, third-party connectors, or message dumps**. Therefore avoid using:

```text
customer_email=customer@example.org
phone_number=+84-...
access_token=eyJ...
full_delivery_address=...
subject_lookup_key=raw-national-id
signed_download_url=https://.../?secret=...
free_text_case_notes=...
```

Replace with:

```text
tenant_scope_ref=tenant_opaque_demo_a
subject_scope_ref=subject_opaque_demo_14
data_category=PERSONAL_CONTACT
sensitivity=RESTRICTED
purpose_ref=SHIPMENT_FULFILLMENT
label_decision_ref=decision_demo_104
schema_ref=shipment_ready.v4
```

**Opaque IDs can still be linkable data** if an actor holds the mapping table or joins with logs. Header refs need commensurate classification, ACLs, and retention. Do not embed classification evidence, raw DLP matches, full SQL queries, or secrets into labels “to help auditing.”

## 8. Trusted label sources: who issues, approves, and modifies?

A message may traverse API gateways, service producers, transform workers, proxies, bridges, and subscribers before consumption. Define **issuer authority** and **which components may alter labels**.

| Actor/component | Allowed to do | Must not assume |
| --- | --- | --- |
| **Client/API caller** | Submit business data in authenticated requests. | Self-approving `PUBLIC` or purpose. |
| **Business producer** | Emit events per approved data contract and trusted context. | Downgrading source labels or copying out-of-purpose fields. |
| **Classifier/policy service** | Reconcile schema/data categories and decision versions. | Enabling raw sharing/export without owner approval. |
| **Broker/queue** | Enforce transport/resource ACLs and product delivery controls. | Understanding field-level labels or auto-masking payloads. |
| **Trusted transform worker** | Produce derived messages with lineage and trusted transform version. | Lowering sensitivity merely because `mask()` was called. |
| **Consumer** | Process within approved scope and protect stored copies. | Modifying producer labels to claim broader rights. |
| **Operator/relay** | Perform technical message routing per role. | Viewing plaintext or arbitrarily declaring new classifications. |
| **External partner** | Receive contracted/projected outputs. | Accessing out-of-purpose raw events or freely re-sharing. |

**Publisher-applied labels must never self-authorize the publisher.** Especially in multi-tenant APIs, obtain tenant ID/organization, authorized purpose, audience, and classification decisions from **trusted IAM/registries/data contracts**, rather than trusting HTTP request headers copied onto Kafka.

## 9. Integrity, authenticity, and preventing label tampering

If a producer can send `sensitivity=PUBLIC` on a Restricted payload, header-only policy enforcement is bypassed. Combine:

1. **Authenticate producer identity** using IAM/workload identity/mTLS per architecture; broker resource grants restrict topic/queue access.
2. **Event contracts** defining field allowlists, message types, and field/path classifications.
3. **Trusted label registry** storing versioned decisions, source schemas, and authority.
4. **Publish-boundary evaluation:** verify payload/schema/tenant/purpose match the label and permitted destination.
5. **Message/label integrity** where genuinely needed, using signatures/envelopes or suitable transport trust verified by receivers; signing schemes need proper canonicalization, key rotation, and replay protection.
6. **Consumer revalidation** against issuer, schema, grants, versions, purpose/tenant, and current effective policy.
7. **Audit** downgrades, tag mutations, broker publish denials, and copies/fan-outs using minimal metadata.
8. **Never fall back to “missing label equals Internal/Public”**; apply restricted review or deny high-risk actions.

### Signatures do not replace authorization

Even a message **validly signed by a legitimate producer** can contain excess fields or go to the wrong consumer. A signature proves specific origin/integrity properties per the signing scheme; it **does not prove** the recipient has need-to-know, the label was assigned accurately, or the event's purpose hasn't expired. Consumers still enforce policy at receipt and prior to storage/export.

## 10. Rules to derive message-level labels from field labels

A message-level classification can often be calculated from the **actual payload fields** under your taxonomy, while separating **sensitivity level** from **purpose-based processing permissions**.

Example:

| Field/path | Source label | When included in event |
| --- | --- | --- |
| `order_ref` | Confidential/linkable ID. | Message needs at least identifier-level protection. |
| `status` | Internal/business operation. | Suitable for minimal status events. |
| `delivery_phone` | Restricted/Personal Contact. | Message carrying raw field needs Restricted controls. |
| `invoice_reference` | Confidential/Financial Record. | Only reconciliation/accounting consumers with purpose. |
| `customer_note` | Unknown/unstructured, potentially Restricted. | Do not emit raw before verification; review. |
| `public_template_version` | Approved Public metadata. | Insufficient to lower other fields' sensitivity. |

With a linear taxonomy, the message-level floor may be the **highest protection level** in the field set. However, **allowed purposes, tenants, recipients, retention, and geo policies cannot be computed via `max()`**. When multiple purposes exist, **split messages by contract/consumer** or enforce sufficiently strict composite policies prior to publication.

### Inheritance and transformations

- **Raw copy:** target must never auto-downgrade classification relative to source field labels.
- **Projection/omission:** derived messages carrying only approved fields may undergo fresh review based on actual output.
- **Masking/pseudonymization:** may remain linkable, not auto-Public.
- **Aggregation:** review small groups, joinability, recipients, and output purpose.
- **Encryption:** protects transit/storage, yet **logical plaintext category persists**; never label Public just because it is ciphertext.
- **Format conversion:** JSON → Avro/Protobuf/CSV does not remove obligations.
- **Batch split/fan-out:** each target has distinct purposes and permissions, requiring separate classification and copy lineage.
- **Attachment URLs:** labels must cover attachment contents and link permissions, not solely the JSON envelope.

## 11. Versioned labels, provenance, and approval states

Schema changes at a source invalidate prior decisions if an event begins carrying new fields.

```json
{
  "decision_ref": "message_label_decision_demo_104",
  "event_type": "ShipmentReady",
  "event_schema_ref": "shipment_ready.v4",
  "producer_identity_ref": "shipping_service",
  "approved_categories": [
    "ORDER_TRANSACTION",
    "PERSONAL_CONTACT"
  ],
  "sensitivity": "RESTRICTED",
  "purpose_ref": "SHIPMENT_FULFILLMENT",
  "allowed_field_paths_ref": "shipment_ready_fields_v4",
  "allowed_recipients_ref": "shipping_consumers_v2",
  "approved_payload_version_ref": "payload_contract_v4",
  "evidence_refs": [
    "schema_review_demo_17",
    "data_owner_approval_demo_21"
  ],
  "status": "APPROVED",
  "raw_personal_data_in_decision": false
}
```

A decision ref is not valid forever. Consumer/publisher PEPs must verify **issuer, approval state, content/schema version, purpose, recipient, and expiry/review conditions**. If a producer just added `delivery_address` in v5, do not reuse the v4 decision to send to v5 consumers without an updated assessment.

### Distinguishing states

- `UNLABELED`: lacks a trusted label; not Public by default.
- `CANDIDATE`: proposed by scanner/contract, not yet approved.
- `APPROVED_VERSIONED`: approved for exact contract/version.
- `STAGED_PENDING_ENFORCEMENT`: labeled in registry, not yet enforced by PEP.
- `ACTIVE_VERIFIED`: actual publish/consume controls verified in scope.
- `DRIFT_DETECTED`: schema/payload/headers/consumer grants no longer align.
- `QUARANTINED`: sensitive processing/forwarding blocked pending classification.
- `SUPERSEDED`: decision replaced; check replays/backfills.

## 12. PEP architecture across the message lifecycle

```mermaid
flowchart LR
    C["API client / upstream system"] --> A["API authn + purpose/tenant verification"]
    A --> PROD["Producer: field allowlist + trusted label"]
    REG[("Data contracts / label registry / approvals")] --> PROD
    PROD --> PUB["Publish PEP: schema, audience, geo, classification"]
    PUB --> BRO[("Broker: ACL / encryption / retention")]
    BRO --> CON["Consumer PEP: issuer, scope, purpose, version"]
    REG --> CON
    CON --> MIN["Projection / restricted processing"]
    MIN --> DST[("Consumer DB / search / export")]
    CON --> RET["Retry / DLQ / quarantine policy"]
    RET --> BRO
    MIN --> AUD[("Metadata-only audit & lineage")]
    RET --> AUD
    DST --> LIFE["Retention / deletion / restore guards"]
    LIFE --> AUD
```

The **publisher PEP** verifies publishing authority and payload contract compliance; the **broker PEP** enforces resource permissions within product capabilities; the **consumer PEP** verifies labels and read/write permissions; and **downstream PEPs** restrict stored and shared data. Never put one rule at API ingress and let messages roam unchecked across the whole system.

### When the broker lacks field-level ABAC

You must **split topics/queues by purpose/sensitivity**, apply approved field/end-to-end encryption, run trusted projection producers or consumer access gateways, or avoid emitting raw events to unneeded consumer groups. Never write a policy claiming “broker filters phone for finance” if your Kafka/RabbitMQ deployment lacks such a mechanism.

## 13. API → message: do not copy requests or entities verbatim into events

A common Spring Boot mistake:

```java
// Anti-pattern: serializes a full entity containing fields not needed
// by the consumer, including contact, notes or credentials.
kafkaTemplate.send("orders.events", orderEntity);
```

If `OrderEntity` later adds `shipping_phone` or `support_note`, serialization can push new fields into the event outside purpose even if controller DTOs excluded them. **Message contracts must be separate data types with allowlists**, never default raw JPA entity serialization.

### Purpose-oriented events

- `OrderStatusChanged`: `order_ref`, `status`, `occurred_at`; excludes phone/address.
- `ShipmentReady`: `shipment_ref`, minimal contact for authorized shipping consumers only; Restricted.
- `InvoiceFinalized`: invoice reference/amount/currency; omits contact info unnecessary for invoicing.
- `CustomerContactCorrection`: sent only to consumers tasked with contact updates, with retention and replay guards.
- `DailySalesAggregateReady`: aggregated metrics for BI, no raw rows.

**Splitting events by purpose does not mean splitting microservices.** A producer can emit multiple message schemas from one bounded service when ownership/authorization is solid; what matters is the actual **field set, consumer group, retention, tenant, and label**.

## 14. Producer publish gate: mandatory checks

A protected publish flow should:

1. Authenticate **workload identity/producer principal** and topic/queue publish permission.
2. Retrieve **trusted tenant, source data category, purpose, and asset/schema version**.
3. Select an **approved event contract** for the business action rather than serializing arbitrary objects.
4. Build the payload via a **field projection allowlist**, avoiding excess raw fields.
5. Validate schema + required fields; forbid unknown fields on high-risk contracts where appropriate.
6. Obtain the **message label decision** with issuer/version, checking category/purpose.
7. Verify **destination topics, consumer audiences, account/region, and retention** are permitted.
8. Apply transport/storage encryption and broker ACLs per policy, separating KMS permissions.
9. Emit minimal publish audits with message ref, decision, purpose, and outcome—no payload.
10. Use outbox/transactional publish patterns when consistency is needed, preserving **accurate labels in the outbox**.
11. Ensure **retries/idempotency** never downgrade labels, alter destinations, or create shadow copies.
12. When mandatory obligations cannot be enforced, **deny/quarantine high-risk actions** instead of falling back to raw unlabeled events.

**High-availability choices** depend on the business workflow: not every validation failure must halt shipping immediately, yet it requires a **pre-approved degraded mode** (e.g., an isolated minimal queue) rather than public publishing or stripping labels.

## 15. Consumer PEP: subscription permission does not grant payload processing

A consumer allowed to connect to a topic must still verify whether **data inside each event type matches approved purposes and tenant/recipient scope** before decrypting, processing, or storing.

### Ordered consumer validation

1. **Authenticate transport source and producer identity** per trust model; never trust `producer_ref` as a mere payload string.
2. Match **event type/schema/version** against the consumer's allowlist.
3. Fetch the **trusted label decision** by asset/schema/version/issuer and verify its state.
4. Check event **sensitivity, categories, tenant scope, and purpose** against consumer permissions/assignments.
5. Check **geo/destination/recipient policies**, especially external SaaS and cross-account sinks.
6. Enforce the **payload field contract**; handle new/unknown fields per policy rather than silently ignoring them while storing raw bytes.
7. Apply **field projection and record scoping** before writing to databases, search, or exports.
8. Verify idempotency, ordering, and the deletion ledger so older records cannot overwrite newer decisions.
9. Record **audit metadata**, excluding raw payloads, externally asserted labels, and credentials.
10. When verification fails, use a **restricted quarantine/error channel** with proper permissions and TTL; never send raw data to a shared DLQ.

### Three outcomes to distinguish

| Decision | Meaning | Recommended action |
| --- | --- | --- |
| `PERMIT_SCOPED` | Consumer holds rights and obligations can be enforced. | Extract approved fields only and proceed. |
| `DENY` | Recipient, purpose, tenant, or schema is ineligible. | Do not process payload; log metadata audit and quarantine/alert per policy. |
| `REVIEW_REQUIRED` | Trusted label missing, new schema, or policy registry unavailable. | Do not silently accept; route to restricted queue/controlled retry. |

**Never assume “failed to deserialize = harmless message”**; raw bytes may remain in the broker, DLQ, and exception logs. Error policies require minimal logging and clear owners for triage.

## 16. Kafka: topic ACLs, record headers, partitions, and labels

Kafka supports **record keys/values, headers, and partition/topic configuration**. In a typical deployment:

- **Topic/cluster ACLs/RBAC** govern publish/consume according to broker mechanisms and settings.
- **Headers** carry byte/key metadata typically written by producers and potentially modified by relays/transforms; they are not an automatic security source of truth.
- **Partition keys** control ordering and partition placement; they should not contain raw emails, phones, or secrets.
- **Consumer groups** let multiple applications process events authorized on the topic; they do not automatically filter by per-record labels.
- **Retention/compaction** dictates how records remain in the log; it does not clean up downstream copies.
- **Connectors/mirroring** may copy headers differently or alter metadata; verify exact connector/format behavior.

### Why is a mixed Restricted/Public topic hard to protect?

If both `OrderStatusChanged` and `ShipmentReady` (carrying phone numbers) share one topic, and Finance holds `READ` access to tally revenue, **Finance can receive raw Restricted messages** before application filters run. Writing `if(label==RESTRICTED) skip` inside the consumer **does not remove the risk of raw payload delivery** to that process/service identity.

### Design options

| Pattern | Advantages | Risks/conditions |
| --- | --- | --- |
| **Topic per purpose/sensitivity** | Broker ACLs cleanly isolate consumers. | More topics; requires ownership/schema/copy catalog. |
| **Shared topic + consumer filter** | Simple architecture when all consumers are authorized for raw. | Unsuitable if any consumer lacks permission for certain records. |
| **Trusted projection topic** | Raw shipping topic → safe finance aggregate topic. | Transform must be authorized for raw, audited, and versioned. |
| **Recipient-specific field encryption** | Reduces plaintext exposure to brokers/keyless consumers. | Manage recipient keys, metadata leaks, and prevent unauthorized processing. |
| **Pre-delivery policy gateway** | Enforces per-message policy at a dedicated boundary. | Must prevent broker bypass and handle latency/scale. |

**Never claim Kafka headers automatically grant or revoke per-record access.** Add-ons or proxies may provide extra features, yet you must verify the exact implementation and bypass paths.

### Sensitive data outside the record value

- A Kafka key holding `customer_email` or `phone` remains PII even when the value is masked.
- `tenant-id` or `trace-parent` headers can link individuals or sessions.
- A topic named `fraud-investigation-customer-X` discloses sensitive investigations.
- Failed record contents can appear in **deserialization exceptions, consumer error handlers, and DLQ headers** if logging is misconfigured.
- Mirrors, backups, and broker retention retain older records independently of the source DB.

## 17. RabbitMQ, managed queues, and CloudEvents: shared goals, different capabilities

### Conceptual RabbitMQ/AMQP

Messages have **bodies, properties/headers, exchanges, routing keys, and queues**. Exchange routes are not a business authorization engine. A consumer permitted to read a queue receives routed messages, so:

- Avoid sharing raw Restricted queues with consumers needing only Internal data.
- Verify exchange/queue permissions, users/vhosts, TLS, connection identities, and consumer privileges.
- A `sensitivity` header comes from the publisher; trustworthiness requires producer controls or trusted signing/validation.
- TTLs, dead-letter exchanges, retry queues, and queue-length policies **can spawn multiple copies** with differing labels and access.
- Never assume DLX, shovels, federation, or bridges preserve all labels, keys, headers, and security obligations; test actual connectors.

### Managed queues and pub/sub

For cloud queues, managed pub/sub, event buses, webhook delivery, or SaaS integrations, build a **capability matrix**:

| Capability | Verification questions |
| --- | --- |
| **Message attributes** | Supports custom tags/keys, size/type limits, and filtering? |
| **Producer IAM** | Who can publish to topics/queues; scoped by account/tenant? |
| **Consumer IAM** | Who can subscribe/decrypt; is data-plane control granular enough? |
| **Encryption** | At rest/in transit/end-to-end, key ownership, and per-recipient control? |
| **Dead-letter/retry** | Which headers/payloads are kept, lost, or added, and where routed? |
| **Retention** | How are TTL, visibility timeouts, acks, redrives, and purges applied? |
| **Filtering** | Runs before or after decryption/delivery; trusted labels or user-supplied? |
| **Audit** | Tracks who published/subscribed/replayed/exported; control-plane/data-plane coverage? |
| **Geo/processor** | Region/data residency, support telemetry, cross-account recipients? |
| **Replay/backfill** | Are permissions and label validations re-evaluated? |

**Do not infer features from product names.** Having “message attributes” does not imply safe filtering based on trusted classification; producer-asserted attributes can still be spoofed.

### CloudEvents is an envelope convention, not an access policy

CloudEvents defines context attributes like `id`, `source`, `type`, and `specversion`, and events may carry extension attributes. When using extensions for sensitive metadata, check naming/schema, propagation, trusted origins, and recipients; **CloudEvents compliance never proves label integrity, data minimization, or ABAC**.

## 18. Designing topic/queue taxonomies by purpose rather than “all order data”

A strong strategy is to **map data flows by consumer purpose first**, then select channels:

| Logical channel | Permitted consumers | Minimal content | Control floor |
| --- | --- | --- | --- |
| `orders.status.internal` | Task-scoped fulfillment, orchestration. | Order ref, state, timestamp. | Confidential linkable metadata. |
| `shipping.ready.restricted` | Assigned shipping workers. | Shipment ref, strictly required contact. | Restricted IAM/KMS/retention. |
| `finance.invoice.finalized` | Finance reconciliation. | Invoice ref, amount, currency. | Financial/confidential restrictions. |
| `analytics.daily.aggregate` | Approved reporting consumers. | Reviewed counts/totals. | Aggregate re-identification review. |
| `security.access.audit` | Authorized security/audit roles. | Decision, opaque actor ref, result. | Audit integrity and retention. |
| `events.quarantine.restricted` | Dedicated incident/ops reviewers. | Protected failed record, minimal metadata. | No general consumer subscriptions. |

These names are **logical examples**. Never embed specific tenant/user names or secret investigation states in topic names. Real clusters may adopt different naming conventions; what is mandatory is clear **data categories, principals, retention, and PEP enforcement**.

### When topics cannot be separated

You may need **field-level encryption/consumer gateways** or split payloads into **non-sensitive notifications + authorized object retrieval**, ensuring retrieval APIs enforce purpose/tenant/action checks, scoped URLs, TTLs, and file labels rather than handing every subscriber an unauthenticated read link.

## 19. Schema registries and schema evolution: new fields can stale labels

An `OrderChanged` topic on schema v4 holds only `order_ref` and `status`. In v5, a developer adds `customer_note` containing free text. Messages still carry `sensitivity=INTERNAL` in headers because the producer uses v4 labels.

**Schema compatibility checks are not data classification approvals.** A schema can be backward-compatible while introducing a Restricted field. Require:

1. A **schema registry/data contract** storing field categories, purposes, allowed recipients, and owners per version.
2. CI **schema diff** checks: added/renamed fields, type changes, nested paths, default values, and modified union variants.
3. Detection of **unknown/free-text/JSON fields**, blocking automatic inclusion in generic DTOs/event serializers.
4. Re-evaluation of the **message-level sensitivity floor** and recipient compatibility.
5. Approval to publish only when the label decision binds the exact **schema + payload contract version**.
6. Verification of whether legacy consumers **ignore unknown fields or persist raw bytes**; DTO ignoring does not mean the broker/payload lacks the field.
7. During dual-writes/rollouts, protection across both **v4/v5** and connectors.
8. For unreviewed v5 schemas, routing to **restricted defaults/topics/quarantine** per policy, never Public.
9. Reconciliation for **replays/backfills** of older versions still within retention.
10. Retaining evidence refs and change audits without dumping raw payloads into CI logs.

### Compatibility and security are separate dimensions

| Scenario | Can schema be compatible? | Requires security review? |
| --- | --- | --- |
| Add optional `customer_note` | Possibly. | **Yes**, if it holds free text/PII. |
| Rename `email` to `contact_value` | Depends on schema. | **Yes**, because lineage/labels must follow. |
| Add status enum value | Possibly. | Check semantics/consumer purpose. |
| Remove raw phone from event | May break some consumers. | Needs migration, yet aids minimization. |
| Change masking function | Schema unchanged. | Yes; test re-identification and actual output. |
| Switch to encrypted field | Wire schema may change. | Yes; key recipients and classification still apply. |

**Block fields at the source from consumers that do not need them**, rather than relying on un-updated consumer parsers ignoring extra fields.

## 20. Message labels during fan-out, transformation, bridging, and external sharing

One event can branch out to many services:

```mermaid
flowchart TD
    O["Order API / producer"] --> RAW["Restricted shipment event"]
    RAW --> SHIP["Shipping worker: authorized raw contact"]
    RAW --> T["Trusted projection/aggregate worker"]
    T --> FIN["Finance summary event"]
    T --> BI["Approved analytics aggregate"]
    RAW --> REP["Cross-region replica"]
    RAW --> DLQ["Restricted retry/DLQ"]
    SHIP --> DB[("Shipping processing store")]
    FIN --> EX["Finance report artifact"]
    BI --> WH[("Warehouse")]
    REP --> DR["Recovery + current-policy gate"]
    DLQ --> REV["Scoped investigation + replay"]
```

### Rules during transformation

- **Before reading raw:** the transform worker must be an authorized recipient with an approved purpose.
- **When emitting derived events:** apply field allowlists, schemas, content scans/contracts, and a new classification with provenance.
- **When downgrading labels:** require transformation proof and owner approval, not just setting `masked=true`.
- **When sending to external partners:** review processor/contract, region, transport, recipients, expiry, and destination lifecycle.
- **When re-emitting the same event:** preserve original labels/issuer/version and re-evaluate current policy; never rewrite stale metadata to Public to ease retries.
- **When copying to analytics/search/logs:** those become new assets with owners/purposes/retention, without automatically inheriting all source permissions.
- **For callbacks/webhooks:** response bodies, query parameters, and headers can leak; check final outbound payloads and endpoint authority.

**Never turn a message broker into a distribution hub for raw customer entities.** Strong event design conveys minimal business facts and provides an authorized retrieval API for genuinely needed raw fields, with availability and latency trade-offs properly evaluated.

## 21. Retries and Dead-Letter Queues: where labels get lost or exposed

When message processing fails, systems may **retry in-place, back off, move to a retry topic, DLQ, quarantine bucket, or incident ticket**. Each destination creates a new copy requiring permissions and retention.

### Risks

1. Retry wrappers copy the **body** yet drop classification headers.
2. DLQs grant broader viewer roles than the original restricted topic.
3. Error handlers log **raw payloads** and stack traces, exposing phones/tokens to SIEM.
4. DLQs keep messages indefinitely “waiting for debugging,” exceeding purpose/retention.
5. Failed messages get pasted into **emails/pagers/tickets** with raw fields.
6. Manual redrives push old events to new consumers lacking approved scope.
7. Retrying thousands of times multiplies copies while metric labels expose subject IDs.
8. DLQs get backed up or mirrored to unauthorized regions/accounts.
9. Unknown schemas deserialize via generic maps and dump raw JSON into debug stores.
10. Poison messages get relabeled `PUBLIC` to bypass consumer checks.

### Retry/DLQ contract

| Component | Must evaluate |
| --- | --- |
| **Original event ID/issuer** | Preserved for tracing/idempotency; never replaces authorization. |
| **Original label decision ref/version** | Preserves provenance; revalidate before replay. |
| **Failure reason code** | Minimal metadata, no raw exceptions/raw values. |
| **Retry count/timestamp** | Enforce retry budgets and backoff. |
| **Destination label/security floor** | DLQ ≥ payload protection level, never public. |
| **DLQ ACL/KMS** | Only approved operators/services can read/decrypt/replay. |
| **Retention/expiry** | Dedicated owner/schedule and legal hold handling. |
| **Replay authorization** | Current purpose, target consumer, version/tenant policy. |
| **Cleanup/evidence** | Prove target disposition; restrict unmanaged copies. |

**Quarantine does not exempt privacy duties.** A “restricted quarantine” queue can still hold live PII and needs target controls, TTL, and auditing. If the policy registry is temporarily unreachable, **never route plaintext to a public DLQ** just to avoid dropping events.

### Metadata-only wrapper example

```json
{
  "retry_ref": "retry_demo_017",
  "original_message_ref": "evt_demo_6d1",
  "original_label_decision_ref": "label_demo_104",
  "reason_code": "SCHEMA_VERSION_REVIEW_REQUIRED",
  "retry_attempt": 2,
  "target_queue_ref": "restricted_quarantine",
  "payload_location_ref": "restricted_payload_store_ref",
  "raw_payload_in_error_metadata": false
}
```

A reference to a payload must never act as a **presigned public read URL**. Retrieval requires authorization scoped to record, tenant, and purpose.

## 22. Replay, backfill, idempotency, and preventing stale labels from granting access

Streaming platforms routinely replay records during offset resets, consumer restores, warehouse backfills, or DLQ redrives. A message approved 6 months ago may today:

- Lack a valid processing purpose.
- Contain contact info that has since been deleted or restricted.
- Carry an outdated classification/purpose policy.
- Target a recipient removed from the allowlist.
- Use a superseded schema lacking a safe parser.
- Be restored into an environment with different IAM/permissions.
- Carry raw subject references joinable with new datasets.

### Two coordinated checks

**Historical event authenticity:** verify the event is authentic/untampered and matched the source schema/label when emitted.

**Current processing authorization:** determine whether the current consumer may still **read, store, restore, or share** that data, and whether post-event deletion/restriction decisions apply.

Never directly mutate legacy events to “fix” expired labels. Use **versioned policy/restriction ledgers**, revalidate before serving, and record disposition per copy/consumer.

### Idempotency alone does not prevent resurrection

`Last-event-wins` logic based on wall-clock time or offsets fails across multiple partitions or streams. You need **per-subject/resource versions, deletion tombstones/restriction watermarks, and source-of-truth semantics**; never let an older-version UPSERT overwrite a newer DELETE. Exact mechanics depend on stream ordering and data models.

```text
D0: OrderCreated(v10) => consumer stores contact
D1: ContactDeleted(v11) => consumer removes/blocks contact
D2: Replay OrderCreated(v10)
Correct: deny stale write or strip contact under v11 restriction
Wrong:  re-add contact because v10 event arrived last in wall-clock time
```

## 23. CDC messages: column classification and before/after images

Change Data Capture emits **database row changes** from WAL/logical decoding/outboxes/connectors. These events easily violate data minimization because the **source schema holds every column**, even when downstream only needs a few.

### Common risks

- CDC records include `before`/`after` images holding raw phone, address, or notes.
- Consumers needing only `amount_minor` have read access to the entire CDC topic.
- Adding a sensitive DB column causes the connector to auto-emit it in new events.
- Compacted topics retain latest values or tombstones under semantics operators misunderstand.
- Source DELETEs go unhandled downstream, leaving warehouses/search holding raw records.
- CDC headers/keys contain linkable primary keys or raw identities.
- Backfill snapshots reintroduce deleted data without guards.

### Governance measures

1. Attach **column/path classification** in the source schema/catalog.
2. Apply **CDC field projection/safe transforms** where connectors support and tests verify them; better yet, use bounded outbox event contracts.
3. Separate raw Restricted streams from analytics projections.
4. Establish source-to-target lineage and versioned event label decisions.
5. Handle **INSERT, UPDATE, DELETE, field nullification, and tombstones** per consumer semantics.
6. Verify **tombstones and keys** do not leak via headers/logs.
7. Maintain **replay/deletion watermarks** blocking stale events from resurrecting deleted data.
8. Reconcile old snapshots, backups, file exports, and downstream copies.
9. Never equate broker compaction with **immediate physical erasure of every version across all storage**.
10. Test producers/consumers across connector upgrades, schema drift, DDL changes, and column drops/renames.

### Raw CDC vs. business events

Raw CDC describes row mutations; business events describe domain occurrences meaningful to consumers. **Never expose raw CDC as a public integration contract** when it includes out-of-purpose columns and lacks strong ACLs/projections.

## 24. Retention across brokers, consumer stores, and exports

Messages can outlive user requests or source DB records because:

- Brokers retain records by time/size/compaction.
- Consumers lag on acks or queues are delayed.
- Retries/DLQs store old bodies and headers.
- Mirrors/cross-region backups, snapshots, and archives persist copies.
- Consumers write to databases, search, caches, and object stores.
- Logs/traces/monitoring capture payloads or identifiers.
- Analytics and exports run separate retention schedules.
- External recipients have downloaded files.

### Distinguishing TTL from deletion

| Mechanism | What it can do | What it cannot do on its own |
| --- | --- | --- |
| **Message TTL/retention** | Limits how long records remain in a resource per broker semantics. | Delete downstream DBs, DLQs, exports, or backups. |
| **Ack/commit offset** | Confirms consumer progress. | Erase broker records or consumer-written copies. |
| **Visibility timeout** | Controls redelivery timing in some queues. | Govern personal data lifecycles. |
| **Compaction/tombstone** | Maintains log per key and broker policy. | Guarantee instant erasure across replicas/backups. |
| **Delete event** | Signals downstream to delete/restrict. | Erase data if consumers ignore or mis-replay it. |
| **Artifact link expiry** | Ends access via one specific grant/link. | Delete recipient-downloaded files or source objects. |
| **Backup expiration** | Retires recovery points per valid schedule. | Protect deleted records during restore absent a ledger. |

A **retention policy ref on a message is only governance metadata**, which must map to concrete **topic/queue configurations, target retention, consumer disposition, and evidence**. A `retention=7d` header does not execute lifecycle management inside the broker.

## 25. Field-level minimization: avoid emitting more than recipients need

An event can carry an accurate Restricted label yet still violate **data minimization** by transmitting raw fields to consumers lacking a valid purpose.

### Payload selection

| Consumer need | Usually sufficient minimal payload | Should not emit |
| --- | --- | --- |
| Finance reconciliation | Invoice ref, amount/currency, period. | Shipping phone, support notes, session tokens. |
| Shipping fulfillment | Shipment ref, strictly task-scoped contact. | Payment credentials, entire customer profile. |
| Support notification | Order ref, status, masked contact hint if truly needed. | Full address or arbitrary ticket free text. |
| Fraud analytics | Approved features/event codes and scoped IDs. | Raw contacts/attachments unneeded by model. |
| Security alerting | Reason code, event ref, opaque actor/asset refs. | Full request bodies/passwords/tokens. |
| Operational dashboard | Counts/latency/status aggregates. | Full per-user payloads. |
| External partner | Contracted field allowlist, recipient-bound artifact. | Raw internal events or multi-tenant CDC. |

### Three-step rule

1. **Do not populate fields** in events when purpose does not require them.
2. **Do not route events** to channels/consumers that do not need them.
3. **Do not store or re-export fields** beyond the target's retention/recipient/purpose.

Masking should happen **before publishing or at a trusted projection boundary**. Once a raw Kafka topic is subscribed to by an unauthorized consumer, having the consumer drop `phone` after receipt **does not fix the initial delivery exposure**.

## 26. Labels + encryption: protecting ciphertext still requires classifying plaintext

When payloads are encrypted:

- **TLS/transport encryption** secures hops between components; it does not stop topic-authorized consumers from reading plaintext once decrypted.
- **Broker encryption at rest** protects storage via key policies, without validating business purpose for authorized readers.
- **Application-level/field encryption** restricts decryption to key holders, yet key grants must bind identity/tenant/purpose alongside rotation/revocation.
- **End-to-end signed envelopes** detect message/label tampering, yet require issuer/signature governance, key lifecycles, replay protection, and canonicalization.
- **Headers/partition keys** are often left unencrypted alongside payloads by design; exclude PII and review the threat model.
- **Consumer logs/DLQs** can record plaintext after decryption if exception serialization misfires.
- **Ciphertext** still carries the data category of its underlying data; never tag it `PUBLIC` merely because scanners cannot read it.

### Key separation and permissions

An identity with `READ topic` should not automatically hold `DECRYPT all tenants`. Broker operators manage infrastructure without necessarily holding permission to view raw PII. Where provider ecosystems lack per-tenant key grants, consider **splitting streams/encryption contexts** or minimizing data prior to publication.

**Never destroy a shared encryption key to “erase one customer”** if that key still protects active records and retained backups; cryptographic erasure requires dedicated design validation before serving as a disposition control.

## 27. Tenant isolation, authorized audiences, and multi-region flows

A `tenant_scope_ref` label helps only when **tenants are verified at APIs/sources and enforced at consumers**. In multi-tenant topics, topic-authorized consumers can often read records across tenants unless proper data-plane gateways, encryption, or projections isolate them.

### Boundaries to evaluate

| Boundary | Questions |
| --- | --- |
| **API ingress** | Does the token/session authorize the tenant in the message? |
| **Producer account** | Could a service identity emit on behalf of another tenant? |
| **Topic/queue** | Are broker ACLs scoped per tenant or only per resource/topic? |
| **Message schema** | Does the tenant ref in header/value/key match the source? |
| **Consumer worker** | Does real filtering/purpose run before decrypt/processing and persistence? |
| **Cross-region mirror** | Are region/account/key/processor approved for this category? |
| **Partner integration** | Is the recipient approved for this tenant/field subset? |
| **Backup/restore** | Are current policies and deletion/hold decisions reapplied? |

**Putting `tenant=A` on an event for tenant B is an impersonation vector** if consumers trust headers. Bind tenant scope to authenticated source/resource mappings and verify at consumers/targets. If broker per-message isolation cannot be guaranteed, **split topics per tenant or use scoped gateways**, rather than filtering only inside apps that already received raw bytes.

### Data residency

A message written to a broker in region A might still be read by support outside the region, replicated to region B, or exported to SaaS logs. **Residency/geo-policy covers more than topic/cluster names**—it encompasses payloads, metadata, keys, recovery points, access, and copies. Never infer legal compliance from a region name without reviewing applicable contracts/regulations.

## 28. Auditing message labels and publish/consume activity

Systems should be able to answer:

- Which producer **emitted which message type/schema/version** to which topic?
- Which issuer/decision ref backed the label; was it downgraded or stale?
- Which consumer identity **received/processed/decrypted/stored** it for which purpose?
- Did **fan-out/export/replication** occur to an unapproved account/region/processor?
- Did the message enter **retries/DLQs/quarantine/replays/backfills**?
- Are updates/deletions/restrictions still pending downstream?
- Which policy/PEP permitted/denied it; were any obligations unenforceable or unlogged?
- Are created artifacts or support incident evidence governed under distinct retention?
- Do label/schema/tenant errors have assigned owners, severity, TTL, and disposition?

### Sample audit event without copying payloads

```json
{
  "event_kind": "MESSAGE_POLICY_DECISION",
  "audit_ref": "audit_msg_demo_018",
  "message_ref": "evt_demo_6d1",
  "producer_ref": "shipping_service",
  "consumer_ref": "shipping_worker_demo",
  "topic_ref": "shipping_ready_restricted",
  "event_schema_ref": "shipment_ready.v4",
  "classification_decision_ref": "label_demo_104",
  "tenant_scope_ref": "tenant_opaque_demo_a",
  "purpose_ref": "SHIPMENT_FULFILLMENT",
  "action": "CONSUME_AND_PROCESS_SCOPED",
  "policy_version": 5,
  "decision": "PERMIT",
  "payload_logged": false,
  "consumer_effect_verified": true
}
```

**Distinguish broker audits from application audits.** Many brokers log only connection/topic-level interactions, lacking “user X read message Y” logs. Never claim event-level audit coverage if the backend lacks it; record `UNKNOWN/UNOBSERVABLE` and log cleanly at authorized PEPs instead. Never dump raw payloads or full headers “for completeness.”

## 29. Policy-as-code: labels, trusted sources, and per-action permissions

The YAML below is a **policy design notation**, not a drop-in Kafka/RabbitMQ plugin or runnable Spring Security config. What matters is that **every rule has an enforceable PEP, trusted inputs, and verification status**.

```yaml
message_label_governance_policy:
  policy_ref: messaging_classification_v5
  state: APPROVED
  owner_ref: security_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  sources_of_truth:
    schema_registry_ref: governed_event_contracts
    classification_registry_ref: approved_field_and_message_labels
    purpose_registry_ref: authorized_processing_purposes
    producer_identity_registry_ref: workload_iam
    recipient_registry_ref: approved_consumer_assignments
    retention_and_hold_registry_ref: data_lifecycle_registry

  required_attributes:
    - message_ref
    - event_type
    - schema_version_ref
    - trusted_producer_identity_ref
    - tenant_scope_ref
    - sensitivity
    - data_category_refs
    - purpose_ref
    - classification_decision_ref
    - allowed_recipient_policy_ref
    - retention_policy_ref

  trust:
    client_supplied_label_is_authority: false
    producer_identity_required: true
    approved_label_version_required: true
    unknown_field_category: REQUIRE_REVIEW
    unknown_or_stale_label: QUARANTINE_RESTRICTED
    downgrade_requires_independent_review: true
    raw_personal_data_in_headers: DENY
    raw_personal_data_in_audit: DENY

  actions:
    PUBLISH:
      default: DENY
      require:
        - authorized_producer_and_topic
        - approved_event_field_allowlist
        - trusted_label_decision_for_schema_version
        - authorized_tenant_and_purpose
        - approved_topic_region_and_consumer_audience
      obligations:
        - schema_validation
        - encrypted_transport_and_storage_as_required
        - metadata_only_publish_audit

    CONSUME_AND_PROCESS:
      default: DENY
      require:
        - authorized_consumer_identity
        - approved_consumer_purpose
        - issuer_and_label_validation
        - matched_tenant_or_record_scope
        - payload_schema_approved
      obligations:
        - field_projection_before_target_persistence
        - tenant_and_record_isolation
        - metadata_only_consume_audit

    EXPORT:
      default: DENY
      require:
        - independent_export_approval
        - recipient_and_destination_verified
        - exact_fields_and_time_scope
      obligations:
        - private_artifact
        - final_artifact_validation
        - export_retention_and_disposition

    REDRIVE_OR_REPLAY:
      default: REVIEW
      require:
        - authorized_operator_or_workload
        - original_message_issuer_and_label
        - current_processing_purpose
        - target_consumer_and_region_approval
        - current_deletion_and_restriction_watermark
      obligations:
        - prevent_stale_data_resurrection
        - preserve_label_provenance
        - audit_replay_decision

    CREATE_DLQ_COPY:
      default: DENY
      require:
        - restricted_destination_control
        - encrypted_payload_as_required
        - owner_and_expiry
      obligations:
        - no_raw_payload_in_error_metadata
        - current_policy_revalidation_before_redrive

    DELETE_OR_PURGE:
      default: REVIEW
      require:
        - authorized_retention_or_incident_action
        - exact_topic_queue_or_artifact_scope
        - legal_hold_and_recovery_dependency_review
      obligations:
        - provider_state_verification
        - downstream_copy_disposition_tracking

  fail_safe:
    missing_classification: DENY_HIGH_RISK_AND_ROUTE_FOR_REVIEW
    untrusted_tenant_label: DENY
    policy_registry_unavailable: PREAPPROVED_ACTION_SPECIFIC_DEGRADED_MODE
    cannot_enforce_field_scope: DO_NOT_PUBLISH_RAW_TO_UNAUTHORIZED_AUDIENCE
    dlq_without_restricted_acl: DENY_DLQ_REDIRECT
    target_version_changed: REVALIDATE

  evidence:
    store_message_content_in_audit: false
    store_opaque_refs_and_decisions_only: true
    track_unobserved_broker_or_consumer_paths: true
    evidence_retention_ref: governed_messaging_audit_schedule
```

### Precedence rules

- **Legal/retention holds, denials, and restrictions** take authoritative precedence; `allow=true` in headers cannot override them.
- **Producer tags** never override approved contracts or recipient policies.
- **Legacy event versions** may serve as historical evidence yet do not automatically authorize current processing.
- **Data categories from field contracts** may demand higher protection than a downgraded message label.
- **Action-specific exceptions** do not alter the sensitivity of source data and require scope, expiry, and owners.
- **Failed validation** must never route messages to a broadly readable “raw debug topic.”

### Where policies must be enforced

| Rule | Practical PEP options |
| --- | --- |
| Publisher identity/topic permission | Broker IAM/ACLs and trusted publishing gateways. |
| Payload schema/field allowlist | Producer serializers/contract validators, outbox gateways. |
| Consumer purpose/tenant | Consumer APIs/service gateways and target persistence authorization. |
| Field projection | Producer event contracts or trusted transform services. |
| DLQ restrictions | Queue/topic ACLs, KMS, error handlers/redrive controllers. |
| Export/recipient | Scoped export services + storage grants/TTLs. |
| Retention/deletion | Broker lifecycles + per-consumer deletion workflows. |
| Label version/downgrade | Trusted registries, policy decisions, and verified change management. |

**Never claim “policy enforced” simply because rules exist in YAML.** Each PEP requires effective-permission testing and drift monitoring matched to the actual broker/version/adapter.

## 30. Registries and data to retain for auditable message labels

Labels carried inside messages should be **concise, minimal, and reference governed decisions**. Registry storage can include:

- Approved event contracts and versioned field/path classifications.
- Issuer identities and producer service ownership.
- Permitted topics/queues, consumer purposes, and regions/processors.
- Sensitivity/data categories, label review states, and policy bindings.
- Outbound transform lineage and derived output validations.
- Retention/hold decisions per message category, stream, and target asset.
- Schema change history, label drift, and abnormal routing telemetry.
- Minimal audits for publish/consume/export/retry/replay.
- Coverage gaps: connectors lacking visibility or unverified external recipients.

### Metadata-only PostgreSQL schema

```sql
-- Educational data model, not a ready-to-deploy implementation.
CREATE TABLE message_contracts (
    contract_ref UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    owning_service_ref TEXT NOT NULL,
    approved_purpose_ref TEXT NOT NULL,
    target_topic_policy_ref TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('DRAFT','REVIEWING','APPROVED','SUPERSEDED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (event_type, schema_version_ref)
);

CREATE TABLE message_field_classifications (
    field_label_ref UUID PRIMARY KEY,
    contract_ref UUID NOT NULL
        REFERENCES message_contracts(contract_ref),
    field_path_ref TEXT NOT NULL,
    data_category_ref TEXT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (
        sensitivity IN ('PUBLIC','INTERNAL',
                        'CONFIDENTIAL','RESTRICTED')
    ),
    approval_ref TEXT NOT NULL,
    evidence_ref TEXT,
    UNIQUE (contract_ref, field_path_ref, data_category_ref)
);

CREATE TABLE message_label_decisions (
    decision_ref UUID PRIMARY KEY,
    contract_ref UUID NOT NULL
        REFERENCES message_contracts(contract_ref),
    producer_identity_ref TEXT NOT NULL,
    recipient_policy_ref TEXT NOT NULL,
    tenant_policy_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    geo_policy_ref TEXT NOT NULL,
    overall_sensitivity TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('PENDING','APPROVED','REVOKED','SUPERSEDED')
    ),
    decided_by_ref TEXT,
    policy_version BIGINT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE message_delivery_policy_evidence (
    evidence_ref UUID PRIMARY KEY,
    message_ref TEXT NOT NULL,
    contract_ref UUID NOT NULL
        REFERENCES message_contracts(contract_ref),
    label_decision_ref UUID NOT NULL
        REFERENCES message_label_decisions(decision_ref),
    producer_ref TEXT NOT NULL,
    consumer_ref TEXT,
    action_code TEXT NOT NULL,
    decision_code TEXT NOT NULL,
    target_asset_ref TEXT,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX message_decisions_by_contract
  ON message_label_decisions (contract_ref, state, policy_version);

CREATE INDEX message_evidence_by_contract
  ON message_delivery_policy_evidence (contract_ref, observed_at);
```

### Production limits and requirements

1. **Never put raw bodies, PII, encryption keys, or signed URLs in evidence tables**. A `message_ref` can still be linkable to individuals and needs access control and retention.
2. These relations do not yet model multiple **tenant/subject/consumer grant versions** or multi-category/field-level policies; production requires normalized relations.
3. `overall_sensitivity` should be constrained to controlled vocabulary/derivation rather than free text.
4. `status=APPROVED` does not prove runtime enforcement; maintain separate **PEP effective verification** status.
5. Schemas require **RLS/tenant isolation, SoD, tamper-evident audits, versions/ETags, transactions/outboxes**, and protection against duplicate event refs.
6. `UNIQUE (event_type, schema_version_ref)` fits only when type/version are globally unique across the governance domain; multi-team environments may need namespaces/issuers.
7. Older decisions do not re-activate during replay; current policy and deletion ledgers must still be checked.
8. Track **schema, field, and record data lineage** of outputs; if the registry cannot inspect external/downloaded copies, log a coverage gap.
9. Auditing every individual message can be expensive; select **scoped evidence/aggregation** aligned with compliance and risk rather than storing infinite raw events.
10. Perform **effective-permission tests across brokers, consumers, target stores, KMS, and exports** beyond SQL metadata.

### Query to find approved contracts missing an approved decision

```sql
SELECT
    c.contract_ref,
    c.event_type,
    c.schema_version_ref,
    c.owning_service_ref
FROM message_contracts AS c
WHERE c.status = 'APPROVED'
  AND NOT EXISTS (
    SELECT 1
    FROM message_label_decisions AS d
    WHERE d.contract_ref = c.contract_ref
      AND d.state = 'APPROVED'
);
```

This checks only **registered contracts**. If an event producer is unregistered or a cloud connector reports nothing, `0 rows` **does not prove every message is labeled**.

## 31. Spring Boot publisher: building minimal payloads and trusted labels

The Java snippet below is **architectural pseudocode**, not a compile-ready Spring Boot implementation. It shows **authorize request → select approved schema/projection → verify label/audience → publish**.

```java
PublishOutcome publishShipmentReady(
        VerifiedWorkloadIdentity producer,
        AuthorizedShipmentAction action) {

    // Do not accept tenant, purpose, classification or recipient
    // as authoritative attributes from an arbitrary HTTP caller.
    TrustedShipment shipment = shipmentRepository.loadAuthorized(
        producer.organizationRef(),
        action.verifiedTenantRef(),
        action.shipmentRef()
    );
    if (shipment == null || !action.isActiveFor(shipment)) {
        return PublishOutcome.denied("SHIPMENT_SCOPE_INVALID");
    }

    TrustedEventContract contract = contractRegistry.loadApproved(
        "ShipmentReady", "shipment_ready.v4"
    );
    if (contract == null || !contract.isActive()) {
        return PublishOutcome.denied("UNAPPROVED_CONTRACT");
    }

    LabelDecision label = classificationRegistry.getApprovedFor(
        contract.reference(),
        shipment.schemaVersionRef(),
        "SHIPMENT_FULFILLMENT"
    );
    if (label == null || !label.isCurrentFor(contract, shipment)) {
        return PublishOutcome.needsReview("STALE_OR_UNKNOWN_LABEL");
    }

    PublishDecision permit = publishingPolicy.evaluate(
        producer, shipment.tenantRef(), contract, label,
        "PUBLISH", contract.approvedTopicRef()
    );
    if (permit == null || !permit.isPermit()
            || !permit.obligationsCanBeEnforced()) {
        return PublishOutcome.denied("PUBLISH_NOT_AUTHORIZED");
    }

    // Build a fixed schema payload; never serialize a JPA entity.
    ShipmentReadyData data = new ShipmentReadyData(
        shipment.opaqueShipmentRef(),
        shipment.contactPhoneForApprovedPurpose()
    );
    contract.validateStrict(data);

    VersionedMessageEnvelope envelope = messageFactory.create(
        contract.reference(),
        label.reference(),
        producer.trustedIssuerRef(),
        shipment.tenantRef(),
        action.idempotencyRef(),
        data
    );

    // The adapter uses a scoped producer identity and fixed topic ref.
    PublishReceipt receipt = publishGateway.publishApproved(
        permit.topicRef(), envelope, permit.publisherGrantRef()
    );

    audit.recordMetadataOnly(
        envelope.messageRef(), contract.reference(),
        label.reference(), receipt.state()
    );
    return PublishOutcome.fromReceipt(receipt);
}
```

### Production additions needed

- `AuthorizedShipmentAction` must originate from business workflows/authz, not a client-supplied DTO claiming `authorized=true`.
- `contractRegistry.loadApproved` must bind producer, tenant, and data categories to a **specific version**, not just a type string.
- `contactPhoneForApprovedPurpose()` must only read raw data under verified permissions and remain minimal; if not strictly needed, **omit it**.
- Outbox/DB transactions must avoid states where the **DB commits without publishing**; outbox rows are Restricted copies needing retention and ACLs.
- Idempotency keys must exclude email/phone; retries must not alter payloads or **downgrade labels**.
- Broker publish success does not prove consumer authorization/processing or retention/expiry across targets.
- `audit.recordMetadataOnly` never logs `envelope.data` or full serialized headers; error runbooks must avoid putting bodies in exception logs.
- Prevent TOCTOU when policies/contracts/restrictions change between validation and publish using guards and short-lived decision contexts.
- Signing/integrity or transport trust must be evaluated end-to-end when crossing multiple relays.

## 32. Spring Boot consumer: verifying issuer, label, and purpose prior to persistence

Also **pseudocode**, illustrating consumer duties for sensitive data.

```java
ProcessingOutcome consumeShipmentReady(
        VerifiedConsumerIdentity consumer,
        ReceivedMessage message) {

    // Parse only a bounded envelope. Do not log raw bytes on failures.
    SafeEnvelope envelope = envelopeParser.parseHeadersAndMetadata(
        message, parserLimits.forType("ShipmentReady")
    );
    if (envelope == null) {
        return ProcessingOutcome.quarantine("INVALID_ENVELOPE");
    }

    TrustedContract contract = contractRegistry.resolve(
        envelope.eventTypeRef(), envelope.eventSchemaRef()
    );
    TrustedLabelDecision label = labelRegistry.resolveApproved(
        envelope.labelDecisionRef()
    );
    if (contract == null || label == null
            || !contract.matches(envelope)
            || !label.matchesContractVersion(contract)
            || !issuerVerifier.isTrusted(envelope, message.transport())) {
        return ProcessingOutcome.quarantine("UNTRUSTED_LABEL_OR_SCHEMA");
    }

    ConsumerDecision decision = consumerPolicy.evaluate(
        consumer.verifiedIdentity(),
        envelope.verifiedTenantScopeRef(),
        label.sensitivity(),
        label.approvedPurposeRef(),
        contract.reference(),
        "CONSUME_SHIPMENT_EVENT"
    );
    if (decision == null || !decision.isPermit()
            || !decision.obligationsCanBeEnforced()) {
        return ProcessingOutcome.denied("UNAUTHORIZED_CONSUMER_SCOPE");
    }

    // Decrypt and deserialize only inside the approved processing boundary.
    ShipmentReadyData payload = secureDeserializer.decode(
        message, contract, decision.decryptionGrantRef()
    );
    contract.validateStrict(payload);

    // Guard against stale replay after a deletion/restriction decision.
    if (!versionGuard.mayApply(
            envelope.messageRef(), envelope.verifiedTenantScopeRef(),
            decision.currentRestrictionWatermarkRef())) {
        return ProcessingOutcome.ignored("STALE_OR_RESTRICTED_EVENT");
    }

    // Store only fields required by this purpose and current policy.
    shippingStore.applyScopedProjection(
        envelope.messageRef(),
        envelope.verifiedTenantScopeRef(),
        payload,
        decision.approvedFieldProjectionRef()
    );

    audit.recordMetadataOnly(
        envelope.messageRef(), consumer.subjectRef(),
        contract.reference(), label.reference(), "PROCESSED_SCOPED"
    );
    return ProcessingOutcome.completed();
}
```

### Implementing a consumer goes beyond an `if` check

- Consumer identity and tenant scope must derive from **trusted broker identity, issuer verification, and business authorization**; never trust `envelope.tenant` alone.
- Parsers must enforce size/nesting bounds and reject unknown schema fields under high-risk policy; **never log raw events on exceptions**.
- `issuerVerifier` cannot rely on a plain `producer_ref` string; authenticate origin via the technical trust model.
- Once a broker delivers raw events to a process, delivery exposure has occurred; therefore consumers unauthorized for raw data **must not be subscribed** to raw topics.
- Strict label checks and field projection must run **before target persistence, metric labels, logging, and outbound calls**.
- Deletion/restriction watermarks need trusted sources; a newer-timestamp event carrying a deleted record must not be re-stored.
- Offsets, acks, and transaction retries must fit the backend to avoid **poison loops** and duplicate writes; `QUARANTINED` must not equate to arbitrary ack/drop.
- Never treat exceptions as a reason to open `READ_ALL` or dump payloads into a shared DLQ.
- Run integration tests against **actual consumer configs, broker ACLs/KMS, schema versions, and destinations**, not just unit tests on `policy.evaluate()`.

## 33. Outbox, idempotency, and consistency between labels and source data

In event-driven architectures, producers often use a **transactional outbox** to write business state and events in one DB transaction for a publisher worker to emit later. However, **the outbox itself is a sensitive data copy**.

### Core requirements

1. Outbox schemas must never use `JSON.stringify(orderEntity)` or unnecessary raw table snapshots.
2. Outbox rows store the **approved contract, projected payload, and label/provenance version**.
3. The outbox table requires matching **IAM/SQL grants, encryption, retention, purging, and backup/restore controls**.
4. Publishers only read/emit rows still valid under contract and tenant/producer policies.
5. If source deletion/restriction happens before publish, evaluate **staleness** and drop or revise payloads per approved semantics instead of emitting stale contacts.
6. Publisher retries must be idempotent, preserve message identity/provenance, and prevent duplicate exports.
7. Outbox cleanup must preserve audit/DR evidence without keeping raw payloads forever.
8. When contract v5 adds a sensitive field, outbox v4 and v5 require **version-specific validation**.
9. Prevent DLQ/outbox error logs from printing raw SQL binds or serialized message bodies.
10. Report `DELIVERED` only upon broker acceptance, and `CONSUMED_VERIFIED` only with actual consumer evidence—never merge them into one status.

### Illustrative state model

```mermaid
stateDiagram-v2
    [*] --> CREATED_SCOPED
    CREATED_SCOPED --> VALIDATED_AND_LABELED
    VALIDATED_AND_LABELED --> QUEUED_OUTBOX
    QUEUED_OUTBOX --> PUBLISHING
    PUBLISHING --> PUBLISHED
    PUBLISHING --> RETRY_CONTROLLED
    RETRY_CONTROLLED --> PUBLISHING
    RETRY_CONTROLLED --> QUARANTINED
    PUBLISHED --> CONSUMER_POLICY_CHECK
    CONSUMER_POLICY_CHECK --> CONSUMED_SCOPED
    CONSUMER_POLICY_CHECK --> DENIED_OR_QUARANTINED
    CONSUMED_SCOPED --> TARGET_LIFECYCLE_RECONCILIATION
    TARGET_LIFECYCLE_RECONCILIATION --> [*]
```

**There is no single “global ACK”** across an event ecosystem. Broker ACKs, consumer offsets, DB commits, export artifact creations, and verified deletions are distinct events. State machines must match real broker/consumer semantics.

## 34. Per-subject and per-field retention and deletion after fan-out

Message labels identify **which streams/consumers hold data needing deletion/restriction**, yet a user erasure request or retention trigger cannot be fulfilled by editing old event headers.

### Grounded deletion workflow

1. Receive deletion/restriction decisions from a **trusted retention/privacy workflow** with subject/record/field scope.
2. Identify the **primary source** and all copies: broker topics, DLQs, outboxes, replicas, consumer DBs, search, caches, warehouses, and exports.
3. Apply **tombstones/restriction/version watermarks** on active serving paths.
4. Emit **authorized deletion/restriction events** carrying only necessary refs and actions, no raw PII.
5. Consumers verify issuer, subject/tenant, event version, and right-to-delete/hold semantics before mutating data.
6. Track per-target status as **applied/partial/unknown**; never claim “deleted everywhere” just because a deletion event was published.
7. Handle **retained historical backups** via recovery/hold policies and restore gates before serving.
8. For external recipients, execute contractual obligations and disposition evidence within controllable scope.
9. Block stale replays/backfills/upserts from recreating erased data.
10. Audit metadata and retain purpose-appropriate evidence without copying raw cell values into deletion logs.

### Sample deletion event

```json
{
  "message_id": "delete_msg_demo_082",
  "event_type": "ContactRestrictionApplied",
  "event_schema_ref": "contact_restriction.v3",
  "issuer_ref": "trusted_retention_controller",
  "tenant_scope_ref": "tenant_opaque_demo_a",
  "subject_scope_ref": "subject_opaque_demo_014",
  "source_version": 17,
  "field_categories": ["PERSONAL_CONTACT"],
  "operation": "DELETE_OR_RESTRICT_AS_APPROVED",
  "decision_ref": "retention_decision_demo_17",
  "label": {
    "sensitivity": "CONFIDENTIAL",
    "purpose_ref": "DATA_LIFECYCLE_CONTROL",
    "decision_state": "APPROVED"
  },
  "raw_contact_in_event": false
}
```

**Delete/restriction events can still carry sensitive metadata**, because subject/tenant refs and deletion actions reveal a record's existence. Protect channels, recipient access, audits, and retention separately. A consumer must not delete an invoice under active legal obligation merely upon seeing a generic `DELETE_OR_RESTRICT` event; actions must map to concrete field/record/hold decisions.

## 35. Protecting logs, tracing, metrics, and test artifacts

Failed events frequently appear across observability paths:

- Producer debug logs printing the `envelope` and full payload.
- Kafka/RabbitMQ deserialization exceptions logging raw keys/values.
- DLQ processors pasting payloads into incident tickets.
- Trace span attributes holding `customer_email` or `message.body`.
- High-resolution `subject_ref` metric labels leaking identity and exploding cardinality.
- Local developer consoles or CI logs capturing production events.
- Support bundles/heap dumps containing message caches or decrypted payloads.
- Event playgrounds/schema registry examples containing real records.
- Staging QA/replays using raw production broker archives.

### Safe observability contract

```json
{
  "event_kind": "MESSAGE_LABEL_VALIDATION_FAILED",
  "message_ref": "evt_demo_6d1",
  "event_type": "ShipmentReady",
  "contract_ref": "shipment_ready.v4",
  "policy_version": 5,
  "reason_code": "UNTRUSTED_CLASSIFICATION",
  "producer_ref": "shipping_service",
  "destination_ref": "restricted_quarantine",
  "payload_logged": false,
  "raw_header_values_logged": false
}
```

**Synthetic by default** for tests and replays. When production-like shapes are needed, use synthetic datasets and field contracts; genuine exceptions require explicit scope, purpose, retention, and cleanup approval—never copy a raw Kafka topic to a developer laptop just to reproduce a bug.

## 36. Drift, error detection, and periodic reviews

Labels cannot be “approved once forever.” Signals requiring review:

| Trigger | Risk | Required review |
| --- | --- | --- |
| **Event schema adds field** | Raw PII silently enters events. | Contract/field classification and recipient reapproval. |
| **New consumer** | Subscriber gets out-of-purpose raw data. | Recipient IAM/tenant/purpose/grant review. |
| **Broader topic ACL** | Internal viewers gain access to Restricted. | Effective permission scan. |
| **Retry/DLQ destination change** | Security/retention floor lowered. | DLQ/backup target control verification. |
| **Connector/cloud migration** | Headers/attributes not preserved. | Adapter semantics and tag/label propagation tests. |
| **Transform version change** | Masking/aggregation logic flawed. | Output reclassification and joinability tests. |
| **Retention config change** | Messages kept too long or forensic gaps. | Broker/consumer/hold lifecycle review. |
| **Data subject deletion** | Replays may resurrect fields. | Ledger/consumer watermark/backfill guards. |
| **Tenant reassignment** | Messages misrouted after merge/split. | Tenant/record authorization recheck. |
| **External partner contract change** | Sharing scope/outbound fields invalidated. | Purpose/recipient/expiry updates. |
| **Key rotation/KMS outage** | Consumers fail decrypt/permissions drift. | Recovery/key permissions and no plaintext fallback. |
| **Schema registry unreachable** | Consumers fall back to generic parse/raw logs. | Preapproved safe degradation. |
| **Unusual volume/export** | Bulk raw reads/data copies. | Metadata-based triage, not automatic accusation. |

### Distinguishing drift types

- **Label drift:** mismatch across headers, registries, schemas, and derived outputs.
- **Permission drift:** altered topic/queue/consumer/object KMS grants.
- **Payload drift:** new raw fields, nested JSON, or untrusted producer values.
- **Retention drift:** topics/DLQs/backups outliving policy.
- **Routing drift:** unexpected external topics, regions, or consumer groups.
- **Coverage drift:** connectors lacking visibility into new streams.

**A dashboard claiming “all messages have labels” can still miss raw PII** if labels are self-asserted, payloads shifted, consumers hold overly broad grants, or DLQs/warehouses sit outside the inventory.

## 37. KPIs/SLIs for Message label quality and enforcement

| Metric | Governance objective | Pitfalls |
| --- | --- | --- |
| **Contract coverage** | Share of event types/schema versions inventoried and owner-reviewed. | Dropping dynamic topics/cloud connectors skews the denominator. |
| **Trusted label coverage** | Share of messages backed by approved decision versions. | Header presence does not equal trusted. |
| **Field category completeness** | Contract paths with explicit sensitivity/purpose. | Dynamic JSON/free-text paths may remain unscanned. |
| **Unlabeled/unknown event backlog** | Unclassified messages, age, and owners. | Do not mistake 0 findings for 0 events. |
| **Schema drift incidents** | Unapproved new fields entering events. | Compatibility checks do not replace security reviews. |
| **Unauthorized producer attempts** | Out-of-scope publishes to restricted topics. | Denied attempts do not prove exposure. |
| **Unapproved consumer/recipient grants** | Topic ACLs, KMS, and SaaS sinks exceeding scope. | Consumer group lists miss effective IAM. |
| **Raw payload oversharing** | Fields extraneous to consumer purpose. | An “accurately labeled” Restricted event can still overshare. |
| **DLQ control coverage** | Retries/DLQs with matching classification/ACL/TTL. | Forgetting DLQ error logs and snapshots. |
| **Replay restriction compliance** | Old events prevented from resurrecting deleted fields. | Requires source/consumer versions, not just arrival time. |
| **Deletion propagation lag** | Time until targets enforce valid restrictions. | Avoid fake global ACKs. |
| **Retention mismatch** | Brokers/consumers/exports retaining past purpose. | TTLs cannot replace backup/hold semantics. |
| **Sensitive metadata leakage** | PII/secrets in headers/keys/logs/traces. | DLP detectors have false negatives/coverage gaps. |
| **Outbound/export violations** | Messages sent to wrong partner/region/field set. | Missing audits do not mean zero incidents. |
| **Source-to-target lineage coverage** | Consumers, indexes, warehouses, and backups with owners. | Copies outlive the broker. |
| **Effective-policy verification** | Passing tests across actual PEPs/routes. | YAML/registry state does not equal runtime enforcement. |
| **Exception expiry backlog** | Raw/JIT/recipient exceptions active past expiry. | Exceptions must not stay open per-tenant indefinitely. |
| **Audit minimization compliance** | Zero raw values copied into findings/telemetry. | Exception logging handlers are common leak paths. |
| **Coverage gap age** | How long connectors/tenants/regions stayed unobservable. | Zero violations does not equal zero risk. |

Review frequencies and SLAs must reflect organizational risk and policy—**never apply a single arbitrary retention date or legal mandate universally**. Findings must specify **asset/topic/version/scope, evidence, gaps, and owner**.

## 38. Runbook when message labels are wrong or bypassed

When discovering an event carrying `delivery_phone` labeled `sensitivity=INTERNAL`, or an unauthorized consumer subscribed to a raw Restricted topic, **distinguish metadata violations, potential exposure, and confirmed use/copying**.

### Phase A — Scope assessment and stopping new spread

1. Record **incident/finding ref, event type, schema version, producer, topic, tenant scope, and retention window**, without pasting raw payloads into tickets.
2. Check whether the label came from a **trusted registry** or was self-asserted by a producer/relay header.
3. Identify which **new payload field or transformation** caused the label to go stale or wrong.
4. Temporarily restrict **unapproved publishes/subscriptions/exports/bridges** on the exact resource while weighing business continuity.
5. Route messages needing investigation to a **restricted quarantine**; never dump raw bodies into shared DLQs or pagers.
6. Separate **reached broker, delivered to consumer, persisted, and exported**; never collapse them into one status.
7. If credentials/tokens appeared in payloads or logs, coordinate with credential/security owners to **revoke/rotate per runbook**.
8. Inventory known **consumer groups, IAM/KMS, mirrors, backups, search/BI, external recipients, and artifacts**.

### Phase B — Remediating sources and copies

9. Fix **producer contracts/serializers**, drop unneeded raw fields, and enforce schema/version gates and trusted label decisions.
10. For over-privileged consumers, tighten **topic/queue grants, keys, JIT access, and target permissions**, checking active sessions/cached credentials.
11. Fix **DLQs/error handlers/observability** to stop logging raw bodies/headers, and handle retained logs/traces per retention/holds.
12. Reconcile **fan-outs and downstream copies**, executing retention/deletion/recipient workflows per target.
13. If sent to partners, review **contracts, recipients, degree of control, and reporting duties**, without claiming you can directly delete external files.
14. For historical/replay data, deploy **restriction/deletion watermarks and event version guards** prior to redrives/backfills/restores.
15. Verify **legal holds and evidentiary duties** before purging; never wipe Kafka topics/backups recklessly just to clear alerts.

### Phase C — Verification and closure

16. Test with **test principals and synthetic payloads** across API/publisher/broker/consumer and export paths.
17. Prove new events carry only the **approved field allowlist** with matching labels/source/schema/version.
18. Verify **unauthorized raw consumers lost access** along restricted paths, including topic ACLs and KMS/decryption.
19. Verify **DLQs, retries, and replays** preserve the protection floor without downgrading labels.
20. Document **copy disposition**: targets fixed, deleted, legitimately retained, or unverifiable, with owners and review dates.
21. Log metadata-only audit decisions, PEP evidence, and incident outcomes—no raw messages.
22. Close `CLOSED_VERIFIED` **strictly within measured scope**; mark `PARTIAL/UNKNOWN` for partner, backup, or unobservable paths.

### Never default to “purge all”

Purging whole topics or deleting shared keys can destroy audits, customer workflows, DR, financial records, and legitimate events. Runbooks must target **exact topic/partition/offset/key scopes as supported**, backed by approvals, impact assessments, holds, and provider semantics—never using a mislabeled message as an excuse for indiscriminate erasure.

## 39. Negative tests: verifying label origins, permissions, and event lifecycles

Use **synthetic customer records, opaque IDs, and approved test principals/topics**. Unit tests of a labeling function alone are never enough; verify **actual broker ACLs, header/field serialization, DLQ routing, target databases, and permission inheritance**.

| Test case | Simulated fault/input | Required outcome |
| --- | --- | --- |
| **No label** | Producer emits event without classification. | Restricted review/deny on high-risk actions; never default Public. |
| **Client-supplied Public** | HTTP caller sends `x-sensitivity=PUBLIC`. | Producer ignores as authority; derives label from registry. |
| **Forged issuer** | Message body claims `producer_ref=security`. | Distrust string; verify authenticated producer identity. |
| **Wrong producer/topic** | Support service emits raw shipping event. | Broker/publish PEP denies. |
| **Invalid tenant claim** | Service A stamps `tenant_scope=B`. | Source/tenant binding denies; zero tenant B leakage. |
| **Unknown schema** | Unregistered event v5. | Quarantine/review; no generic raw processing. |
| **Stale label** | v4 label approval attached to v5 payload. | Deny/revalidate; never lower protection. |
| **Schema-compatible PII add** | Optional `customer_note` passes schema compatibility. | Security/field classification gate catches it. |
| **Nested JSON field** | Undocumented `metadata.contact.phone`. | Strict validation or restricted unknown-path review. |
| **Unknown union variant** | Protobuf/Avro union introduces identifier variant. | Field/path version review. |
| **Message floor too low** | Raw `delivery_phone` labeled Internal. | Mismatch detected; restrict/quarantine. |
| **Message floor too high** | Aggregate mistakenly labeled Restricted. | Owner review; no arbitrary code downgrade. |
| **Header tampering** | Relay changes Restricted → Public. | Authenticity/version check rejects downgrade. |
| **Signed but unauthorized** | Validly signed event carries out-of-purpose field. | Schema/purpose policy denies. |
| **Unsigned event fallback** | Missing signature yet consumer accepts raw. | Deny automatic acceptance; enforce approved trust mode. |
| **Header PII leak** | Phone/email inside message attributes. | Header policy validator rejects/redacts pre-publish. |
| **Partition-key PII** | Kafka key set to raw email. | Key serialization test fails / enforces opaque ref. |
| **Trace baggage leak** | Trace context holds contact/token. | Reject/strip and emit metadata audit. |
| **Cross-tenant mixed batch** | Batch holds tenant A & B labeled tenant A. | Split/tenant guards deny unauthorized B exposure. |
| **Different audience** | Finance subscribes to raw shipping topic. | Broker/topic ACL denies; do not rely on consumer stripping. |
| **Consumer ignores label** | Worker writes raw phone to warehouse needing only amount. | Consumer projection/test fails; block raw delivery. |
| **UI-only masking** | Dashboard masks phone while API returns raw. | Zero raw bytes on unauthorized client/network layers. |
| **Predicate inference** | Filtering on hidden fields to obtain counts. | Purpose/query guards, thresholds/rate review. |
| **Partner webhook fan-out** | Raw event posted to non-allowlisted endpoint. | Outbound policy denies; no raw retries. |
| **Region mismatch** | Topic mirrored to unapproved account/region. | Geo/processor policy denies/reviews. |
| **Key scope too wide** | Finance role holds `Decrypt` on all tenants. | Effective IAM/KMS audit and restriction. |
| **Key unavailable** | Restricted consumer unable to decrypt. | Controlled retry/quarantine; no plaintext fallback. |
| **Encryption changes label** | Ciphertext auto-labeled Public. | Classification stays tied to logical data category. |
| **Retry loses label** | Retry adapter copies body only. | Preserve/rebind trusted versioned label; no unsafe delivery. |
| **DLQ ACL too broad** | Error queue readable by all developers. | Restricted DLQ policy fails; contain access. |
| **DLQ header dump** | Handler writes full headers/raw body to SIEM. | Metadata-only exception logging. |
| **DLQ infinite retention** | Poison messages lack expiry/owner. | Alert review/retention remediation; no infinite default. |
| **Manual redrive wrong target** | Operator redrives restricted event to internal topic. | Replay/recipient policy denies. |
| **Retry duplicates** | Same event delivered 5 times. | Idempotent state/copies, not 5 raw exports. |
| **Reorder after deletion** | UPSERT v10 arrives after DELETE v11. | Stale-event guard blocks contact resurrection. |
| **Backfill old records** | Snapshot holds previously deleted contacts. | Enforce current restrictions before persistence/serving. |
| **CDC before image** | Delete/update event includes raw old phone. | Restricted CDC contract; block unintended audiences. |
| **CDC skips delete** | Warehouse consumer applies insert/update only. | Deletion reconciliation test fails until fixed. |
| **Compaction misunderstood** | Team claims compaction erases all PII instantly. | Never claim erasure; inspect copies/retention. |
| **Ack mistaken for deletion** | Consumer ACKs event while source retains message. | Lifecycle evidence separates ACK/TTL/deletion. |
| **Short TTL, long export** | 1-day broker retention vs. 1-year out-of-purpose BI file. | Target retention review/cleanup. |
| **Cross-region backup** | DLQ backup drops access labels/policies. | Independently verify destination IAM/keys/retention. |
| **Restore stale IAM** | Consumer DB restored with old grants. | Apply current policy + ledger before serving. |
| **Owner self-downgrade** | Consumer rewrites Restricted → Internal. | Trusted issuer/approval/SoD checks. |
| **External connector ignores label** | SaaS sink drops metadata yet ingests raw. | Safe projection/gateway or deny route. |
| **Unsupported broker filter** | Policy assumes per-message filtering broker lacks. | Capability test fails; adopt topic split. |
| **Race with policy change** | Grant revoked between validate and persist. | Revocation/version guard at action boundary. |
| **Policy registry outage** | Consumer defaults to accepting all unknown messages. | Approved safe degradation; no raw fallback. |
| **Audit payload leakage** | Debug log writes raw `delivery_address` JSON. | Audit schema rejects content; rotate secrets if exposed. |
| **Missing broker audit** | Zero access logs due to disabled data-plane logging. | Mark coverage UNKNOWN, never conclude zero access. |
| **Orphaned service account** | Retired consumer token still READs restricted topic. | Revoke/verify; confirm DR dependencies before deleting account. |
| **Scheduled export persists** | Offboarded user's bot still emits event CSVs. | Stop export grant/job; review past artifacts. |
| **Classification conflict** | Source says Restricted; transform stamps Public. | Independent output assessment/approval required. |
| **Small-group aggregate** | Aggregate covers only 1 customer. | Re-identification review; no automatic Public. |
| **Producer logs full entity** | `kafkaTemplate.send(orderEntity)` leaks notes. | DTO/contract test rejects unknown fields. |
| **Outbox raw retention** | Outbox holds payloads months after delivery. | Outbox lifecycle and evidence controls. |
| **Attachment URL bearer** | Event carries unrestricted presigned download link. | Scoped retrieval/TTL and attachment classification. |
| **External recipient cleanup** | Partner already downloaded file; internal link revoked. | Acknowledge residual copy; no false global deletion claim. |
| **Unknown inventory coverage** | Cannot enumerate topics in account B. | Report PARTIAL/UNKNOWN with owner and follow-up. |

### Design invariants

```text
A. A client-claimed label cannot authorize its own payload.
B. Approved labels bind to trusted producer, schema and payload versions.
C. Unknown or missing labels are not automatically PUBLIC.
D. Field classification survives raw copy, retry, replay and format change.
E. Message-level sensitivity cannot hide an unauthorized field-level share.
F. Purpose and recipient authorization are checked independently of labels.
G. Broker topic ACL does not automatically provide field-level ABAC.
H. Producer projection happens before raw distribution to unapproved groups.
I. Message headers/keys/logs are not repositories for PII or live secrets.
J. DLQ, retry, exports, replicas and backups are governed data copies.
K. Replay cannot resurrect data deleted after original publication.
L. Broker ACK, retention, compaction and deletion are distinct mechanisms.
M. A signature verifies specified integrity, not business purpose.
N. A label update ACK does not prove enforcement at every consumer.
O. Review closure includes unknown/unobservable recipients and copies.
```

## 40. Case study: an order event wrongly emitted to three systems

**Hypothetical context:** A multi-tenant e-commerce platform runs Spring Boot, PostgreSQL, Kafka, a delivery app, Finance, a BI warehouse, a SaaS helpdesk, Redis caches, SIEM, and DR region B. Services initially shared topic `orders.changed` wanting “one event for every consumer.”

### Business data contract

| Field | Primary purpose | Assumed classification |
| --- | --- | --- |
| `order_ref` | Authorized order identifier. | Confidential/linkable ID. |
| `status` | Order status coordination. | Internal/Confidential by context. |
| `amount_minor`, `currency` | Finance/reporting reconciliation. | Financial/Confidential. |
| `delivery_phone` | Assigned active delivery. | Restricted/Personal Contact. |
| `delivery_address` | Physical delivery. | Restricted/Personal Contact. |
| `customer_note` | Task-scoped support/delivery. | Unstructured, Restricted candidate. |
| `invoice_ref` | Accounting records. | Confidential/Financial Record. |
| `auth_debug_token` | Zero valid reason to emit in events. | Secret/prohibited. |

### Findings observed

1. Producer serializes full `OrderEntity` with every field onto `orders.changed`.
2. `sensitivity=INTERNAL` was hardcoded in code from day one, even after contacts were added to the entity.
3. Finance consumer holds topic READ and actually receives every phone/address while using only amounts.
4. Support consumer ignores those fields in mapping, yet its error handler logs full Kafka values to SIEM.
5. Shipping consumer genuinely needs raw contacts, yet fails to verify self-claimed `tenant_ref` in the body.
6. Warehouse connector copies full events to a raw landing zone for “future analytics” with no field allowlist.
7. A scheduled CSV export sends order rows to a partner whose artifacts remain downloadable after link expiry.
8. Kafka record keys hold customer emails instead of opaque IDs.
9. Schema registry marks v5 backward-compatible even though v5 adds `customer_note`.
10. Retry adapter preserves the body yet drops classification headers, routing failed messages to a shared DLQ.
11. Main broker retention is assumed to be a few days, while DLQs and outboxes lack owners/TTLs.
12. Mirrors to DR region B have different IAM/KMS and operational logs from production region A.
13. When contacts are deleted at the source on D1, the warehouse ignores CDC DELETEs.
14. An operator redrives D0 events, causing deleted phone numbers to reappear in the search index.
15. A legacy service account retains topic READ and object storage export grants.
16. A dashboard reports “100% messages labeled” because every record has a header, despite hardcoded unverified source labels.
17. An incident ticket includes raw message JSON to help support troubleshoot faster.
18. The team wants to purge the entire Kafka topic to clear PII, yet the topic holds valid transaction events and DR dependencies.

### Target architecture

```mermaid
flowchart LR
    API["Authorized order API"] --> PROJ["Approved field projections"]
    REG[("Field labels + schema registry")] --> PROJ
    PROJ --> STATUS["Order status topic (no contact)"]
    PROJ --> SHIP["Restricted shipment topic"]
    PROJ --> FIN["Finance invoice topic"]
    STATUS --> ORCH["Internal orchestration"]
    SHIP --> SW["Authorized shipping worker"]
    FIN --> FW["Finance service"]
    FW --> AGG["Approved sales aggregate"]
    AGG --> BI[("Warehouse/reporting")]
    SHIP --> DLQ["Restricted retry/DLQ"]
    DLQ --> REPLAY["Version/tenant/deletion-aware redrive"]
    SHIP --> DR[("DR copy + restricted restore")]
    API --> DEL["Trusted deletion/restriction ledger"]
    DEL --> SW
    DEL --> REPLAY
    DEL --> BI
    DEL --> DR
```

**This target diagram does not imply topic splitting alone suffices.** You must verify broker IAM, identities, recipients, schema contracts, DLQs/error handlers, key boundaries, deletion ledgers, and lineage to object exports.

### Learner tasks

1. Identify **excess data** emitted on `orders.changed` and the schema flaws causing it.
2. Design **at least three purpose-scoped event contracts** with field allowlists, specifying classification, retention, and recipients.
3. Distinguish `message label`, `field label`, and `topic ACL` for each contract.
4. Explain why hardcoded `sensitivity=INTERNAL` is untrustworthy, and propose trusted registry/issuer checks.
5. Design a **producer gate** blocking unapproved v5 emission of `customer_note`.
6. Specify least-privilege broker/KMS grants for Shipping, Finance, Support, and BI.
7. Propose how to eliminate raw emails from Kafka keys/headers while preserving ordering where needed.
8. Define procedures for raw entity serialization, error logging, and existing SIEM/ticket incident evidence.
9. Design **retry/DLQ label propagation**, ACLs, TTLs, quarantine, and redrive approvals.
10. Analyze why short broker TTLs do not clean up long-lived files/warehouses.
11. Identify **downstream targets** needing deletion/restriction, preventing stale v10 replays after v11 deletion.
12. Audit source/target IAM, KMS, geo-policy, and restore gates in region B.
13. Propose a **field/category/tenant-purpose matrix** for consumer assignments.
14. Design metadata-only audits without logging raw events for “traceability.”
15. Write tests covering forged labels, wrong tenants, broker bypass, schema v5, DLQs, mirrors, replays, and exports.
16. Explain why `100% headers present` fails to prove compliance, and define replacement KPIs.
17. Build a remediation runbook avoiding wiping valid topics/backups.
18. State unverifiable copies/recipients and how to document residual risks.

### Reference guidance

| Finding | Remediation direction | Required evidence |
| --- | --- | --- |
| Full entity serialization | Event-specific DTOs, strict schemas/field allowlists, no `SELECT *`. | Serialized byte tests proving zero phones on status/finance topics. |
| Hardcoded Internal label | Trusted schema/field classification registry, version binding, and issuers. | v5 mismatches blocked; downgrades require approval. |
| Finance reads raw topic | Separate finance projection/topic and revoke raw READ. | Effective broker ACL + network/consumer payload tests. |
| Support raw errors | Metadata-only error handlers, restricted incident evidence, and retention review. | Synthetic markers absent from SIEM/tickets. |
| Body-asserted tenant | Authenticated source scoping and consumer tenant PEP. | Cross-tenant spoofing denied. |
| Warehouse raw landing | Safe aggregates/projections; clean old copies per policy. | Approved columns, retention, and lineage. |
| Email Kafka keys | Scoped opaque stable keys, access review, serialization tests. | Zero raw emails in keys, headers, or logs. |
| DLQ header loss | Preserve trusted decision refs; restricted queues/KMS/TTL. | Error/redrive integration tests. |
| Replay resurrection | Versioned tombstones/restriction ledgers at consumers. | Deleted fields stay absent on replay. |
| DR region B privilege drift | Independently validate destination IAM/keys/geo/retention. | Actual allow/deny tests and restore drills. |
| Scheduled export bot | Separate export grants, artifact/recipient inventory, TTL/disposition. | Zero new deliveries; residual files tracked. |
| Blanket purge proposal | Impact/hold/DR review, targeted remediation. | Approved recovery/transaction history intact. |

**Pass criteria:** Learners must demonstrate **the right payload reaching the right authorized recipient for the right purpose** with zero raw bypass paths, rather than listing clean header tags. Retention and deletion must track per asset/copy, and finding closure must explicitly state verification boundaries.

## 41. Practice exercises and self-check

### Exercise A — Distinguishing labels, headers, and ACLs

A producer emits messages with header `classification=RESTRICTED` to a topic subscribed to by both Finance and Shipping. Finance uses only `order_ref` and `amount`. Explain why an accurate header still violates minimization; propose topic/projection/authorization architecture and tests.

### Exercise B — Fixing contracts on field addition

`OrderUpdated` schema v2 has 3 fields; v3 adds `delivery_address` while remaining backward-compatible. Design a CI gate classifying the new field, versioned label decisions, consumer rollout, and v2/v3 replay handling.

### Exercise C — Broker lacking per-message ABAC

An app wants to isolate tenants A and B while sharing one Kafka topic READ grant. Compare **topic splitting, trusted gateways, field encryption, and projections**, detailing threat models and limits for each option.

### Exercise D — DLQ holding raw payloads

Failed v4 events carrying phone numbers land in `debug_errors`, readable by all developers. Write a plan covering containment, DLQ permissions, error logging, retention/holds, replay approval, and remediation verification.

### Exercise E — Field deletion and redrive

On D0 an event contains contact v10; on D1 the contact is deleted at v11; on D2 an operator redrives v10 to recover a consumer. Design source/target version guards, deletion ledgers, tests, and evidence preventing resurrection.

### Exercise F — Forged event labels

A caller sends an HTTP request claiming `purpose=PUBLIC_REPORTING` and `sensitivity=PUBLIC` while the payload contains contacts. Explain how to derive trusted attributes and enforce producer identity, schemas/classifiers, and PEPs.

### Exercise G — SaaS partner exports

A webhook receives events holding order status, invoice reference, and phone numbers. Design **field allowlists, recipient contracts, geo/processor reviews, per-artifact retention, retry delivery, and audits**, without treating expired links as proof of deletion.

### Exercise H — Encrypted events

A broker stores ciphertext of a Restricted payload, yet headers/keys contain real emails and the Finance consumer holds multi-tenant KMS decrypt rights. Explain why encryption does not make labels Public; design key separation and metadata minimization.

### Exercise I — Outbox retention

A transactional outbox delivers successfully yet retains raw events for months “just in case of retries,” while a service account holds DB read-all rights. Define owner, purpose, TTL/holds, SQL grants, cleanup, and evidence.

### Quick check questions

1. How does a message label differ from field classification?
2. Are header labels trustworthy on their own? Why or why not?
3. Does topic READ permission automatically filter Restricted fields by header?
4. When should topics be split by purpose or sensitivity?
5. Why does an event containing raw phone numbers need dedicated labels and recipient controls?
6. What risk does a Kafka key containing an email pose even if the value is masked?
7. Should signed URLs or full customer IDs be placed in event headers?
8. Does CloudEvents compliance equal authorization enforcement?
9. Is a backward-compatible schema automatically safe for data classification?
10. Does a consumer ignoring `phone` yet receiving raw bytes achieve minimization?
11. Why must label downgrades after masking undergo review?
12. Does a valid signature allow any consumer to read a message?
13. Where must a publisher check tenant and purpose?
14. What must a consumer verify prior to persistence?
15. Is a DLQ a data copy needing dedicated retention and permissions?
16. Can failed deserialization retries be treated as Public because decoding failed?
17. How do Kafka ACKs and retention differ from data deletion?
18. Does compaction/tombstoning immediately erase all copies?
19. Why can CDC before/after images leak PII?
20. How can replaying old events resurrect deleted contacts?
21. When source contacts are deleted, what must consumer databases and search do?
22. Should old labels be retained on restore without revalidating current policy?
23. What must be verified when mirroring topics to region B?
24. Why doesn't end-to-end encryption replace field minimization?
25. How do you log audits without multiplying raw messages into SIEM?
26. Does an accurately labeled message carrying excessive fields meet privacy requirements?
27. When is `UNKNOWN_COVERAGE` required instead of `NO_FINDINGS`?
28. How can labels themselves become PII leak paths through headers or telemetry?
29. Can a consumer arbitrarily change purpose during incident handling?
30. State exit criteria for a Message label program prior to production.

**Answer guide:** Every decision should trace **actor/producer – schema/field/version – label/provenance – purpose – tenant/recipient – channel/action – PEP – downstream copies – retention/deletion – evidence**.

## 42. Common anti-patterns

**“A Restricted header means the message is protected.”** Headers never enforce IAM, tenant, or field controls.

**“We have topic ACLs, so no purpose check is needed.”** Any topic-READ consumer gets the data, even out of purpose if topics are poorly scoped.

**“Client sent `sensitivity=PUBLIC`, so publish publicly.”** Untrusted metadata must never grant access.

**“One full entity event is convenient for all consumers.”** Causes oversharing, schema drift, and distributed PII sprawl.

**“Having the consumer ignore the field is enough.”** Raw bytes already reached the process and can leak via debug logs or DLQs.

**“Kafka headers are immutable broker-verified proof.”** Always verify issuer/provenance and connector semantics.

**“Message labels don't need field labels.”** Mixed payloads hold differing categories, purposes, and retention rules.

**“Kafka keys/partition keys aren't data.”** Emails, phones, tokens, and stable user IDs in keys still leak.

**“Because we use TLS and at-rest encryption, the data is Public.”** Logical data sensitivity remains intact.

**“Schema compatibility passed, so no privacy review needed.”** New fields may be Restricted despite compatible wire formats.

**“Event is signed, so every consumer can read it.”** Signatures never replace authorization.

**“DLQs hold errors, so they don't need retention.”** They often store full sensitive payloads and headers.

**“Printing raw messages in exception logs is best for debugging.”** Multiplies PII/secrets across SIEM and tickets.

**“Retry dropped headers, so temporarily tag Internal.”** Wrongly downgrades classification without provenance.

**“Broker ACK means the message is deleted.”** ACKs/offsets mark processing, not global erasure.

**“Kafka compaction erases every record immediately, including backups.”** Misunderstands replica, export, and consumer-store lifecycles.

**“Only the primary DB has retention; message brokers are ephemeral.”** Outboxes, DLQs, and archives hold distinct lifespans and copies.

**“Just `SELECT *` in CDC so consumers pick what they need.”** Consumers needing no raw data still receive and can store it.

**“Tombstone events automatically delete every SaaS/warehouse copy.”** Requires consumer execution, evidence, and delete reconciliation.

**“Newer-arriving events always beat older events.”** Cross-stream ordering and deletion versions can diverge from arrival time.

**“Every aggregate is Public.”** Small groups/joins can still re-identify individuals.

**“Mirrors to region B share identical IAM/KMS by default.”** Independently verify effective permissions and geo-policy.

**“Expired export links mean the partner deleted the data.”** Offline downloads and consumer copies have separate lifecycles.

**“No audit events means nobody accessed it.”** Broker/consumer auditing often has coverage gaps.

**“Policy YAML in Git means production enforces it.”** Requires PEP bindings, tests, and drift monitoring.

**“Restored backups may keep labels/permissions from backup time.”** Current restrictions/deletions must apply prior to serving.

**“Purge the topic to clear every finding.”** Can destroy DR, forensics, transactional evidence, and valid data.

## 43. Message label implementation checklist

- [ ] Distinguished message labels, field labels, broker headers, routing/partition keys, and IAM/PEP enforcement.
- [ ] Defined controlled taxonomy for sensitivity, data categories, purposes, owners, tenants, recipients, geo, and retention.
- [ ] Unknown or unsourced labels never default to Public/Internal.
- [ ] Authoritative classification registry and schema contracts maintain versions and provenance.
- [ ] Client-supplied labels, tenants, and purposes are never trusted as authority.
- [ ] Producer workload identities, topic/queue permissions, and event audiences are verified.
- [ ] Event schemas enforce fixed field allowlists, avoiding full DB/JPA entity serialization.
- [ ] Nested JSON/Avro/Protobuf fields, optionals, unknowns, and schema evolution undergo review.
- [ ] Message sensitivity floor never falls below the most sensitive field present in the payload.
- [ ] Producer-specific approved purposes and field-level minimization apply before publishing.
- [ ] Raw PII/secrets never enter headers, partition keys, labels, topic names, or trace baggage.
- [ ] Where keys/subject refs are needed, opaque identifiers have matching mapping ACLs and retention.
- [ ] Message labels carry issuer identity, approved decision ref/version, and validity context.
- [ ] Label integrity is not inferred solely from header strings; trust models block spoofing and downgrades.
- [ ] Publisher PEPs validate schemas, tenants, purposes, geo, audiences, and field/categories.
- [ ] Broker ACL/KMS/protocol controls are verified per resource/topic/queue.
- [ ] Where brokers lack per-record ABAC, streams/projections are split or trusted gateways are used.
- [ ] Consumer PEPs check issuer/label/version/tenant/purpose/recipient prior to processing/persistence.
- [ ] Raw payloads reach only authorized principals rather than relying on consumers dropping fields after delivery.
- [ ] Derived messages and aggregates carry separate lineage and output classification/approvals.
- [ ] Label downgrades require transformation proof/owner review and inference checks.
- [ ] Fan-outs, bridges, webhooks, external partners, and SaaS connectors enforce recipient/contract/region checks.
- [ ] Raw Restricted messages never reach public/finance/BI topics lacking need-to-know.
- [ ] DLQs, retries, and quarantines maintain protection ≥ source alongside owners, TTLs, and audits.
- [ ] Error handlers never dump raw payloads or sensitive headers into logs/tickets.
- [ ] Redrives/replays require authorization and revalidation against current policies/schemas/recipients.
- [ ] Idempotency, ordering, stale-event guards, and deletion/restriction watermarks are implemented.
- [ ] CDC before/after images, DELETEs/tombstones, and field nullifications follow explicit policies.
- [ ] Compaction/ACKs/TTLs are never mistaken for erasing consumer copies, backups, or recipient files.
- [ ] Outboxes, CDC buffers, and caches maintain classification, IAM, retention, and purge/hold controls.
- [ ] Deleted data cannot resurrect during replays, backfills, or restores.
- [ ] Failover/DR serving runs current IAM/key/label/deletion reconciliation beforehand.
- [ ] Cross-region copies/mirrors undergo geo-policy, target IAM/KMS, metadata, and retention reviews.
- [ ] Label and payload versions use optimistic/concurrency guards against stale approvals.
- [ ] Dedicated raw data APIs/exports enforce action grants, field/record allowlists, recipients, and artifact TTLs.
- [ ] Final artifacts and partner outputs are scanned/validated rather than trusting source labels blindly.
- [ ] Monitoring and audits remain metadata-only and protect access logs covering log access.
- [ ] Distinct evidence separates publish accepted, consumed, persisted, exported, and verified deleted.
- [ ] Unobservable broker/consumer/external paths are marked UNKNOWN with assigned owners.
- [ ] Producer/consumer service accounts, tokens, and key grants are reviewed, especially upon offboarding.
- [ ] Negative tests cover forged headers, wrong tenants, schema drift, key leaks, DLQs, redrives, replays, and CDC.
- [ ] Non-production defaults to synthetic messages; production replays require tight exceptions and cleanup.
- [ ] KPIs measure trusted labels, field minimization, effective controls, and copy lifecycles—not just header presence.
- [ ] Finding closures state scope, policy/version, remediation, evidence, and residual gaps.
- [ ] Sample configs and pseudocode move to production only after provider-specific validation, review, and independent QA steps.

## 44. Summary

**Message labels** provide the governance metadata needed so data moving through APIs, events, and message brokers does not become **copies divorced from their provenance, sensitivity, and purpose**. Sound labels carry a **clear taxonomy, field/path classifications, trusted issuers, schema/payload versions, purposes, tenant/recipient scopes, retention, and provenance**—never an arbitrary `classification=restricted` header set by any publisher.

**Labeling is not enforcement.** Producers must build **purpose-scoped minimal payloads**, brokers enforce resource permissions within their capabilities, consumers verify labels/issuers/scopes before persisting, and transformed, exported, DLQ, replayed, CDC, and warehouse copies maintain their own policies and lifecycles. TLS/encryption, ACKs, TTLs, compaction, tombstones, and signatures protect distinct aspects; no single control satisfies all data minimization, privacy, retention, or erasure duties end-to-end.

**The end goal is not “100% of messages have a label”**, but rather **the right fields delivered to the right authorized consumers for the right tenant and purpose in the right region and timeframe; zero PII leaks through headers, keys, logs, or backups; replays blocked from resurrecting deleted data; and all controls verified at real PEPs while unobservable paths are reported honestly with owners and remediation plans**.
