# Event payload minimization: Emit only necessary data over APIs and messaging

> **Chapter:** APIs and messaging  
> **Topic:** Event payload minimization  
> **Module scope:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scopes. Learners practice masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data across the full lifecycle.

## Learning objectives

Upon completion, learners can:

1. Explain **event payload minimization** and distinguish notification events, domain events, integration events, event-carried state transfer, commands, CDC records, and webhooks.
2. Map **source → producer → broker → consumer → DLQ/replay → downstream copies**, identifying purpose, recipient, tenant, data category, and sensitivity level at each hop.
3. Design **envelopes, message keys, headers, and bodies** with field-level contracts; recognize that PII can sit outside the JSON body.
4. Decide when to emit only **event type, opaque `resourceRef`, and version**, versus including an approved status projection to reduce coupling and latency.
5. Avoid serializing **full entities, nested customer objects, free text, signed URLs, access tokens, credentials, request headers, and debug objects** into messages.
6. Implement **tenant/resource authorization, message source authentication, workload identity, row/field minimization, and recipient-specific projections** at producer or consumer boundaries.
7. Understand how **outboxes, CDC, schema registries, partition keys, trace contexts, idempotency, ordering, retries, dead-letter queues, compacted topics, and replays** affect data storage and propagation risks.
8. Distinguish **encryption, tokenization, masking, pseudonymization, and genuinely omitting a field**; assess re-identification risk via data linkage.
9. Practice **Java/Spring Boot, SQL outboxes, Avro/JSON schemas, orchestration pseudocode, policy-as-code, producer–broker–consumer tests**, and a logistics platform case study.
10. Verify **reduced payload content, absence of out-of-scope bypasses/recipients, and retention/deletion/replay handling** without mistaking a broker ACK as proof that all copies are safe.

## 1. What is event payload minimization?

**Event payload minimization** is the design principle ensuring each message or event carries **only the information strictly needed for a specific processing purpose** at the receiver, with appropriate precision, field count, record count, tenant scope, and lifespan. It applies to bodies, keys, headers, metadata, attachments, and derived artifacts.

In a shipping system, when an order transitions to DELIVERED, the producer might emit:

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "eventId": "EVT-SYN-000041",
  "shipmentRef": "SHP-SYN-000041",
  "newStatus": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

These values are **fictional for illustration**. If a consumer only builds reports counting completed deliveries, it does not need `recipientPhone`, `deliveryAddress`, `deliveryNote`, `customerProfile`, or evidence PDFs.

An example **not to use** for this use case:

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "entireOrderEntity": {
    "customer": {
      "fullName": "Example Person",
      "phone": "FAKE-NOT-CALLABLE",
      "email": "example@example.test",
      "homeAddress": "SYNTHETIC-ADDRESS"
    },
    "deliveryNote": "Could contain free-text personal details",
    "paymentDetails": {
      "cardOrToken": "DO-NOT-SEND"
    },
    "evidenceDocumentBytes": "DO-NOT-EMBED"
  },
  "requestHeaders": {
    "authorization": "DO-NOT-COPY",
    "cookie": "DO-NOT-COPY"
  }
}
~~~

The flaw is not JSON formatting, but **data breadth** relative to purpose. A single full-entity emission can spawn copies across brokers, logs, DLQs, backups, monitoring, data warehouses, and third parties.

### 1.1. There is no universal “smallest payload” for every event

A notification carrying only `resourceRef` can force consumers to call back into APIs, introducing synchronous coupling, load spikes, and non-deterministic replays. For a consumer with genuine need, **new status, version, and timestamp** may be the right minimal projection. The aim is **fit-for-purpose at lowest risk**, not stripping fields blindly regardless of correctness.

### 1.2. Event names do not prove content is safe

A topic named **`public-events`** can carry embedded PII; a message key named **`customerId`** can expose identities even if the body is redacted. Always inspect **actual emitted bytes and receiving purpose**, never relying on topic names or developer claims.

## 2. Where do events travel?

~~~mermaid
flowchart LR
    A[(Primary source)] --> B[Producer / outbox]
    B --> C[(Broker or event bus)]
    C --> D[Consumer A]
    C --> E[Consumer B]
    C --> F[Retry / DLQ / archive]
    D --> G[(Projection / search index)]
    E --> H[Partner API / webhook]
    F --> I[Replay processor]
    B --> J[Logs / APM]
    C --> K[Broker replicas / backup]
    L[Classification + purpose policy] --> B
    L --> D
    L --> E
~~~

One message can spawn **multiple copies with distinct lifecycles**, even when the producer emits just once. Producers, brokers, CDC connectors, consumers, and SaaS recipients must all be inventoried as data processing paths.

### 2.1. Hops that require clear answers

| Hop | Minimization question | Required evidence |
| --- | --- | --- |
| Source | Which fields and records are valid for the purpose? | Source schema/classification |
| Producer | Which DTO is built; does it auto-serialize entities? | Payload contract + tests |
| Outbox | Does it store full raw payloads and for how long? | Outbox schema/retention |
| Broker | Topic access, replication, retention, and compaction? | ACLs, configs, topology |
| Headers/key | Are sensitive identifiers, tokens, or baggage present? | Header/key allowlist |
| Consumer | Does it drop excess fields and enforce tenant scope? | Consumer contract/ACLs |
| Retry/DLQ | Are raw bodies or error details retained unmodified? | Queue rules + cleanup |
| Projections | Do search, warehouses, or caches create new copies? | Data lineage |
| Third party | Recipients, regions, and onward copies? | Contract + verification |
| Observability | Do logs/traces contain raw payloads? | Sanitization tests |
| Backup/restore | Can old messages resurrect? | Restore reconciliation |

### 2.2. Producer minimization is the earliest choke point

A consumer stripping `phone` from JSON before persistence does not change the fact that **`phone` already traversed the broker, retries, logs, and other consumers**. Reducing data at the producer is always stronger than “whoever doesn't need it can ignore it.”

## 3. Message types and appropriate data scope

| Type | Purpose | Typical payload contents |
| --- | --- | --- |
| **Domain event** | Represents a business occurrence inside a bounded context | Facts meaningful to the domain, not necessarily public |
| **Integration event** | Provides cross-system info under contract | Stable recipient-specific facts/projections |
| **Notification event** | Signals that a resource/state changed | Event ID, type, opaque reference, version |
| **Event-carried state transfer** | Lets consumers update local read models without callbacks | Strictly state needed to maintain projection |
| **Command message** | Requests a specific action | Inputs required for the action; authorized at recipient |
| **CDC event** | Streams DB changes from source logs | Before/after or changed fields per connector/config |
| **Audit/security event** | Records actor/action/outcome/evidence | Integrity-protected metadata; never dump raw records |
| **External webhook** | Notifies partners | Fields per recipient contract, never full entity |
| **Replay/control event** | Re-sync, backfill, or lifecycle decision | Keys, version, scope, action; no excess raw data |
| **Batch event** | Multiple changes in one message | Explicit scope; never mix tenants or categories arbitrarily |

### 3.1. Internal domain events rarely fit external buses directly

An event inside the Order domain may carry rich fields to satisfy domain invariants. **Never publish domain entities or internal event objects directly**. Create a reviewed **integration event DTO** to cross boundaries.

### 3.2. Notification vs. state transfer is an architectural trade-off

A thin event like **`OrderUpdated(orderRef, version)`** shrinks payloads but forces consumers to query the source. An event with **`status` and `updatedAt`** lets consumers update projections without callbacks. Choose based on **consistency, latency, authorization, availability, and strictly needed data**.

### 3.3. Commands do not earn blanket data scope

A command to send SMS needs text or recipient contact. Still, the Notification Worker does not need the **entire user profile**. When contact info is required, handle it within an authorized service and TTL rather than placing raw contacts on a wide fan-out bus.

## 4. Data minimization by purpose and recipient

A **`ShipmentDelivered`** event may serve many consumers:

| Consumer | Purpose | Usually sufficient data | Omit by default |
| --- | --- | --- | --- |
| BI count aggregator | Count completed orders | `eventId`, `status`, reviewed coarse zone/time bucket | Phone, name, address, notes |
| Notification Service | Send notification | `opaqueShipmentRef` + `eventType`/version; lookup contact across authorized boundary | Full `CustomerEntity` |
| Inventory Service | Release stock allocation | `orderRef`/`warehouseRef`/version | Contact, documents |
| Partner status webhook | Synchronize status | Recipient-scoped `shipmentRef`/status/time | Internal IDs, entire order |
| Fraud signal pipeline | Detect approved behavior patterns | Reviewed feature projection | Full raw payment/contact |
| Support case service | Update ticket | `caseRef`, `eventRef`, `status` | Full PDFs when ticket doesn't need them |
| Search index | Update searchable fields | Approved indexed fields, change version | Raw free text/OCR if unneeded |
| Security audit | Track access actions | Actor/workloadRef, action, objectRef, decision/outcome | Payloads and tokens |
| External analytics/AI | Approved functions | Aggregates, synthetic data, or minimized features | Full events with PII |

### 4.1. One topic does not have to serve every consumer

When consumers differ in purpose and sensitivity, design **two projections/topics**: `operational-status.v1` (status-only) and `restricted-notification-control.v1` in a separate trust boundary. Still, multiplying topics requires **owners, retention, ACLs, schemas, evidence, and cleanup**—avoid creating unowned copies.

### 4.2. Consumer scope evolves over time

A consumer initially reading only status may later add AI classification. Never auto-grant subscription to a sensitive topic just because “it already used that topic.” Whenever purpose, field lists, regions, vendors, or retention change, **review the consumer contract**.

### 4.3. Producers cannot assume unlimited consent

Producers have no grounds to emit full PII merely because “consumers might need it later.” Future needs must go through **new schema/event versions or authorized fetches** once approved.

## 5. Anatomy of a message: beyond the JSON body

A message typically contains these sections:

~~~text
Broker record:
  topic / stream: shipment-status-v1
  partition: 4
  key: opaqueShipmentPartitionRef
  timestamp: 2026-11-30T09:00:00Z
  headers:
    event-type: ShipmentStatusChanged
    schema-version: 1
    correlation-id: randomTechnicalRef
    traceparent: W3C technical context, if approved
  payload:
    eventId
    shipmentRef
    status
    statusVersion
    occurredAt
~~~

### 5.1. Body

Bodies can be JSON, Avro, Protobuf, CloudEvents payloads, XML, bytes, or file references. Serialize only contract-approved fields; never let framework serializers traverse full object graphs automatically.

### 5.2. Message key

Keys affect **partitioning, ordering, compaction, and indexes**. Using raw customer emails or phones as keys injects sensitive data into broker metadata, logs, offset diagnostics, and consumer traces. Prefer **opaque stable keys scoped per resource**, with linkability governed.

### 5.3. Headers

Headers can carry **`traceparent`, `tracestate`, `baggage`, user/tenant IDs, `Authorization`, JWTs, or retry error text**. Enforce header allowlists, bound sizes, and exclude secrets/PII. Baggage propagates across many services, making minimization even more critical.

### 5.4. Topic names and partition metadata

Never place customer names, user emails, government IDs, or case secrets inside **topic names, partition keys, consumer groups, or DLQ names**. Names appear in monitoring, access logs, and control planes with different permissions from the data plane.

### 5.5. Attachments and pointers

Sending **`objectRef`** instead of raw PDF bytes trims bus traffic, yet a **pre-signed URL** acts as a bearer capability; putting it in a fan-out event still exposes the data. Emit an **opaque `documentRef`** backed by a gateway validating recipient, tenant, and purpose at retrieval time.

## 6. Field-level classification: from source tables to contracts

A source schema might look like:

~~~text
orders:
  tenant_ref
  order_ref
  customer_ref
  recipient_name
  recipient_phone
  delivery_address
  delivery_note
  status
  status_changed_at
  payment_reference
  evidence_document_ref
  deleted_at
~~~

Design events using a **field purpose matrix**:

| Field | Category/risk | Status projection | Support event | Notes |
| --- | --- | --- | --- | --- |
| `tenant_ref` | Boundary and linkable metadata | Internal if needed, never raw public | Within serving scope | Do not trust client-supplied tenant |
| `order_ref` | Linkable business identifier | Opaque/recipient-specific if needed | Case-scoped reference | Never assume anonymous |
| `customer_ref` | Personal linkable | Omit | Restricted to authorized case | Access-controlled mapping |
| `recipient_name` | Personal identity | Omit | Only when strictly needed | Never broadcast |
| `recipient_phone` | Contact | Omit | Never over status topic | Safe lookup when needed |
| `delivery_address` | Location | Omit | Return per assignment/case | Unneeded for BI status |
| `delivery_note` | Unstructured/sensitive unknown | Omit | Only after content review | May hide unexpected PII |
| `status` | Operational state | Keep | Keep | Per contract |
| `status_changed_at` | Time/linkable | Keep or bucket | Keep if needed | Precision scoped to purpose |
| `payment_reference` | Linkable/financial | Omit | Omit if unrelated | Not a payment secret |
| `evidence_document_ref` | Document pointer | Omit | Scoped reference, no signed URL | Authenticate at fetch |
| `deleted_at` | Lifecycle signal | Omit raw timestamp unless needed | Dedicated control event | Prevents stale replay |

Sensitivity categories here are **illustrative**; anchor them to your organization's taxonomy and actual data semantics.

### 6.1. Do not equate column naming with true classification

A `delivery_note` field can contain emails, phone numbers, exact addresses, or health info even when the DB schema lacks tags. Content scans and human review may be needed; prefer **omitting the field** when unnecessary.

### 6.2. Retained fields can still link back to individuals

`OrderRef`, `tenantRef`, rare statuses, and exact timestamps can join to identify individuals. **Never auto-downgrade labels to Public merely because `phone` was removed**.

## 7. Contract example: status event instead of full entity

### 7.1. Recommended minimal contract

~~~json
{
  "eventId": "EVT-SYN-0041",
  "eventType": "ShipmentStatusChanged",
  "schemaVersion": 2,
  "tenantScopeRef": "TENANT-SYN-01",
  "shipmentRef": "SHIPMENT-SYN-0041",
  "statusVersion": 17,
  "newStatus": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

No **full customer profiles, addresses, notes, images, PDF bytes, or security credentials**. `statusVersion` supports idempotency/ordering; `eventId` supports deduplication. If `tenantScopeRef` is sensitive or unneeded by a recipient, avoid forwarding it raw outside the trust boundary; apply server/gateway-verified scope mappings instead.

### 7.2. An example not to emit

~~~json
{
  "eventId": "EVT-SYN-0041",
  "type": "ShipmentStatusChanged",
  "payload": {
    "orderEntity": {
      "tenantRef": "TENANT-SYN-01",
      "customer": {
        "id": "CUSTOMER-SYN-55",
        "name": "Synthetic Example",
        "email": "synthetic@example.test"
      },
      "contact": {
        "phone": "NOT-A-REAL-NUMBER",
        "address": "FICTIONAL-PLACE"
      },
      "freeText": "Unreviewed note",
      "payment": {
        "token": "DO-NOT-EMIT"
      },
      "internalDebugHeaders": {
        "authorization": "DO-NOT-EMIT"
      }
    }
  }
}
~~~

Although filled with synthetic values, **this shape is an anti-pattern in production**: dropping an entire nested domain aggregate onto the bus for consumers to cherry-pick. In production it readily creates long-lived PII sprawl.

### 7.3. What if a recipient genuinely needs an extra field?

Create a **recipient-specific contract** with owner approval, field sensitivity, version, and TTL; never fold `phone` into the general status event. Perform transformation at an authorized boundary rather than leaving everything “in JSON just in case.”

## 8. Thin events vs. event-carried state transfer: deliberate trade-offs

Two common choices:

~~~text
Notification event:
  OrderStatusChanged(orderRef, version)

Event-carried status:
  OrderStatusChanged(orderRef, status, changedAt, version)
~~~

| Criterion | Thin notification | Event-carried minimal state |
| --- | --- | --- |
| Payload | Very few fields | Includes needed state |
| Consumer coupling | Must call source to fetch | Reads and updates local projection |
| Replay accuracy | Current fetch may differ from event history | Preserves point-in-time snapshot |
| Availability | Depends on source API | Reduces synchronous call dependencies |
| Privacy | Broker holds less content | Broker retains extra state |
| Consistency | Source may have mutated | Uses event version and ordering |
| Retention | Fewer stored fields | State copies require lifecycles |
| Access | Fetch enforces recipient/purpose auth | Subscriptions and downstream ACLs govern |
| Throughput | Adds synchronous API traffic | Larger payloads and consumer copies |
| Backfill | Needs source/history access | Can rebuild projections if history suffices |

### 8.1. Do not sacrifice correctness for smaller payloads

If consumers require **`oldStatus`/`newStatus` and event version** to run state machines accurately, do not strip everything and fall back on fetching current state blindly. Choose a **compact yet sufficient state delta/projection**.

### 8.2. Snapshots vs. deltas

A **`statusChanged(old,new)`** delta carries exact changes, yet dropped events hinder self-healing. Carrying **current state + sequence** aids replay without needing phones or addresses. Design **minimization and recoverability together**.

### 8.3. Alternative: workflow-scoped commands

Rather than broadcasting contacts across the bus, producers can emit **`NotificationRequested(notificationIntentRef)`** to a dedicated service where an authorized worker looks up contact info under row/field/purpose rules and dispatches via an approved provider. This does not eliminate every copy (the provider receives the phone), yet **limits recipients and contact exposure duration**.

## 9. Tenant boundaries, recipient identity, and authorization

An event carrying `tenantRef` **does not prove the producer was authorized to emit for that tenant**. Payloads may originate from clients, webhooks, external apps, or compromised publishers. Consumers must separate **message metadata** from **authenticated origin identity**.

### 9.1. Trusted sources

- Producer workload identity via broker auth/mTLS/IAM.
- Approved topic/namespace + producer authorization.
- Trusted source asset/tenant mapping in databases/catalogs.
- Signed or trust-model-verified event schemas/versions where required.
- Consumer-specific policies, principals/recipients, and record ownership.
- Signed domain decisions/`eventRef` when provenance/integrity is genuinely needed.

Never rely on **`tenantId` in baggage, client-sent HTTP headers, or unverified message bodies** as sole authorization.

### 9.2. Broker ACLs are coarse-grained boundaries

Topic subscribe permissions are necessary, yet on multi-tenant topics consumers can read all messages across tenants. A broker ACL **does not enforce per-row/field purpose inside JSON**. Partitioning topics, per-tenant scopes, projections, or consumer services with server-side PEPs may be required.

### 9.3. Multi-tenant fan-out

Shared topics may suit trusted internal services under approved broad controls. For external partners, prefer **partner-specific event projections or API/webhook gateways**, avoiding granting access to shared raw topics.

### 9.4. Avoid customer identifiers as partition keys unless necessary

Partition ordering can use **`opaqueShipmentRef`** or mapped surrogate keys. Still, surrogate keys remain linkable over time and still need ACL/retention reviews; never treat “hashes” or “UUIDs” as non-personal data automatically.

## 10. Free text, files, OCR, and multimodal content

Event payloads go beyond structured fields. Documents, images, audio, PDFs, OCR text, vector embeddings, and free-text notes can carry **sensitive data outside the initial schema taxonomy**.

### 10.1. Common anti-patterns

- Embedding Base64 PDF documents inside Kafka events for consumer convenience.
- Putting OCR text of national IDs or invoices into general status messages.
- Copying chat transcripts or `deliveryNote` into retry headers.
- Attaching image URLs carrying bearer signatures into fan-out events.
- Appending exception stack traces plus request bodies to dead-letter events.
- Emitting embeddings/vector chunks while assuming they are anonymous.
- Forwarding raw AI prompts/completions into debug/analytics pipelines.
- Serializing generic `attachments` arrays from domain entities without field allowlists.

### 10.2. Use references, not public bearer capabilities

Events can carry a locator **`documentRef`**; authorized consumers then call a document gateway checking **recipient, tenant, purpose, asset version, redaction profile, and current lifecycle**. Never drop active pre-signed URLs onto broadly subscribed topics.

### 10.3. Hidden metadata inside documents

A visually redacted PDF may still contain hidden text layers, annotations, metadata, embedded files, or QR/raw links. When distributing object references, document services must inspect **actual bytes, OCR/search derivatives, labels, and versions** before granting recipients view access.

### 10.4. When should even a reference be omitted?

If recipients only need confirmation that **`evidenceAvailable=true`** or **`status=DELIVERED`**, omit `documentRef` altogether. Minimize **asset discovery rights**, not just raw bytes.

## 11. Schema registry and field-level contracts

A schema establishes producer–consumer agreement on **which data may exist in a payload**, beyond mere JSON parseability. Specify **owner, version, purpose, `allowedFields`, `forbiddenFields`, category/label, retention, and recipient scope**.

### 11.1. JSON Schema example for a status event

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ShipmentStatusChangedV2",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "eventType",
    "schemaVersion",
    "shipmentRef",
    "statusVersion",
    "newStatus",
    "occurredAt"
  ],
  "properties": {
    "eventId": {"type": "string", "maxLength": 80},
    "eventType": {"const": "ShipmentStatusChanged"},
    "schemaVersion": {"const": 2},
    "shipmentRef": {"type": "string", "maxLength": 100},
    "statusVersion": {"type": "integer", "minimum": 1},
    "newStatus": {
      "enum": ["CREATED", "ASSIGNED", "DELIVERING", "DELIVERED", "CANCELLED"]
    },
    "occurredAt": {"type": "string", "format": "date-time"}
  }
}
~~~

This is an **illustrative schema**; adjust constraints to fit business requirements. The **`format`** keyword's validation behavior depends on validator configuration; never rely on `format` alone to verify timestamp trustworthiness. JSON Schema **does not enforce tenant authorization or classification**—pair it with runtime policies.

### 11.2. Never leave `additionalProperties` unrestricted

Allowing arbitrary extra fields lets developers add `customerPhone`, `rawCustomerObject`, or `debugHeaders` while old consumers still parse cleanly. **`additionalProperties=false`** paired with validators catches unexpected fields structurally, yet never replaces semantic reviews.

### 11.3. Governance metadata alongside schemas

~~~yaml
eventContractRef: shipment_status_changed_v2
producerRef: delivery-domain-service
approvedPurposeRefs:
  - operational_status_projection
  - approved_delivery_status_notification
allowedConsumers:
  - order-status-projection
  - approved-notification-dispatch
dataCategoryRefs:
  - business.opaque_reference
  - operational.status
allowedFields:
  - eventId
  - eventType
  - schemaVersion
  - shipmentRef
  - statusVersion
  - newStatus
  - occurredAt
forbiddenFields:
  - customerRef
  - recipientName
  - recipientPhone
  - deliveryAddress
  - deliveryNote
  - paymentDetails
  - signedEvidenceUrl
  - authorizationHeader
classificationDecisionRef: EVENT-CLASSIFICATION-DEMO
retentionPolicyRef: STATUS-EVENT-LIFECYCLE
ownerRef: DELIVERY-EVENT-OWNER
reviewOnConsumerOrSchemaChange: true
~~~

This is governance metadata, **not live Kafka/Avro runtime configuration**. Bind rules to producer serialization, CI schema checks, broker permissions, and consumer policies.

## 12. Avro, Protobuf, JSON, and CloudEvents: formats do not replace minimization

| Format/standard | Value | Must still check |
| --- | --- | --- |
| JSON | Readable/debuggable, optional schema | Unknown fields, raw JSON logging, payload bloat |
| JSON Schema | Shape/rule validation | Content security, purpose, and auth sit outside |
| Avro | Schema-driven binary, tool-assisted evolution | New fields, nullables/defaults, registry ACLs |
| Protobuf | Typed fields, field-number evolution | Unknown fields, domain-wide generated objects |
| CloudEvents | Standardized event type/source/id/time metadata | `data` payload can still carry excessive PII |
| Custom binary | Compact and fast | Hard to inspect/DLP without custom tooling |
| Envelope + `objectRef` | Avoids raw blobs on bus | Document gateway must enforce authorization |
| CDC format | Captures insert/update/delete mutations | Before/after images, keys, snapshot/metadata leaks |

### 12.1. CloudEvents metadata still requires review

Attributes like **`source`, `subject`, `type`, `id`, `time`, and extensions** can disclose URLs, tenants, `resourceRef`s, or business IDs. Never set `subject` to an email/phone or a path containing government IDs. Conforming to the CloudEvents spec **does not grant payload privacy**.

### 12.2. Avro/Protobuf unknown fields

Depending on serializer versions, unknown fields may be ignored, preserved, or forwarded. Proxy services **must never auto-forward full message objects** merely because newer schemas remain wire-compatible; doing so can leak PII to unauthorized consumers. Build **explicit allowlist DTOs/projections** at egress.

### 12.3. Code generation must separate domain and integration DTOs

Generate Avro/Proto classes specifically for event contracts; **never reuse JPA/ORM `CustomerEntity` classes** that auto-serialize nested relations. Payload minimization belongs directly in types, schemas, and tests.

## 13. Schema evolution must not silently expand data scope

Backward/forward compatibility only answers “can consumers decode the new schema?”, **not “is emitting the new field permitted?”**.

### 13.1. Gates every schema change must pass

1. Who proposed the new field and for what purpose?
2. What are its data category, sensitivity, and joinability?
3. Which consumers need it, and are they approved?
4. Does a safer alternative exist like **`opaqueRef`, status codes, enums, or derived bands**?
5. Do current topics and recipients fit the higher sensitivity?
6. Must retention, replication, backups, or replay rules change?
7. Will downstream logs, DLQs, search, BI, or AI persist the new field?
8. Is a **separate event version/topic** and data migration needed?
9. Are negative tests added for unknown/excess and forbidden fields?
10. Could a rollback re-emit legacy data or widen permissions?

### 13.2. Example of an unsafe evolution

~~~text
V1: status, occurredAt
V2: status, occurredAt, customerPhone
Reason given: a new consumer might need phone later
~~~

This may pass schema compatibility yet **violates minimization** when topics fan out broadly or retain long-term. Instead, build a separate **notification intent / authorized contact lookup**, or a dedicated recipient-scoped projection after review.

### 13.3. Never improperly reuse field numbers or names

In Protobuf, deleting and reusing field numbers or names creates ambiguity and security bugs for older consumers; enforce **reserving/deprecation** per encoding rules and schema governance. In Avro/JSON, review defaults, unions, and optionals because **optional never means authorized to send**.

### 13.4. Versions serve as audit evidence

Audits should capture **contract version, producer build/version, deployed schema ID, classification decision, and verification outcomes**, not merely “schema validated.” Deployed services might run older schemas even after new versions hit the registry.

## 14. Transactional outbox: avoid storing full entities in outbox tables

Outboxes tie DB updates and event records together atomically so a relay later emits events to the broker. Outboxes do not sanitize payloads automatically; writing full customer JSON into an outbox immediately creates a raw copy inside the database.

~~~mermaid
flowchart TD
    A[Authorized business transaction] --> B[(Business tables)]
    A --> C[Build minimal integration event]
    C --> D[(Outbox minimal payload)]
    D --> E[Relay / schema validator]
    E --> F[(Approved topic)]
    F --> G[Consumer-specific projection]
    H[Data category and purpose policy] --> C
    H --> E
    I[Outbox cleanup / retention] --> D
~~~

### 14.1. Minimal SQL outbox design

~~~sql
-- PostgreSQL example for sandbox environments.
CREATE TABLE integration_outbox (
    event_id          TEXT PRIMARY KEY,
    tenant_scope_ref  TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    aggregate_ref     TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    schema_version    INTEGER NOT NULL,
    payload_json      JSONB NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at      TIMESTAMPTZ NULL
);
~~~

Never store access tokens, user profiles, or evidence bytes in outboxes. `aggregateRef` and `tenantScopeRef` can still link to individuals and require **ACLs, retention, and classification**.

### 14.2. Atomicity and concurrency

Within one DB transaction, update order status and insert an outbox row with **`eventId`/version**. Relays typically deliver **at least once**: crashing after broker publish but before marking `published_at` causes duplicates. Consumers require **idempotency** rather than demanding full raw entities in the outbox for self-healing.

### 14.3. Outboxes are not permanent audit archives

If the business needs transaction history, build dedicated **domain event/audit storage** with its own purpose; never retain outbox rows indefinitely “just to debug.” Run TTL/cleanup only after satisfying **delivery semantics, retention obligations, and recovery needs**.

### 14.4. Outboxes and encryption

Encrypting outbox payloads lowers at-rest exposure, yet principals holding DB read and service decrypt access can still see raw values. **Omitting unnecessary fields** remains distinct and generally preferable.

## 15. CDC and event payloads: before/after rows often exceed consumer needs

CDC tools tail transaction logs and emit **row mutations**. Depending on connector modes, payloads can carry **before/after images, primary keys, transaction metadata, source DB identifiers, snapshot markers**, or whole rows.

### 15.1. Risk example

~~~json
{
  "op": "u",
  "before": {
    "orderRef": "SYN-ORDER-041",
    "recipientPhone": "PLACEHOLDER-DO-NOT-EMIT",
    "status": "ASSIGNED"
  },
  "after": {
    "orderRef": "SYN-ORDER-041",
    "recipientPhone": "PLACEHOLDER-DO-NOT-EMIT",
    "status": "DELIVERED"
  }
}
~~~

When the purpose needs only status transitions, raw before/after CDC emits `phone` twice per update, plus copies across logs/queues. **Never treat raw CDC as a pre-minimized integration event**.

### 15.2. Minimizing data in CDC pipelines

- Prefer **dedicated source projections/tables** or verified connector field filters where appropriate.
- Emit only **changed fields** or contract-approved status projections, never whole rows.
- Where legitimate replication/DR needs full rows, **separate restricted topics** from analytics/notification consumers.
- Scope **snapshot/backfill and schema history topics** per source data categories.
- Review **before/after images, deletes/tombstones, row keys, transaction metadata, and headers**.
- Inspect actual payloads via DLP; encrypted/binary blobs require compatible scanners.
- Never let BI consumers subscribe to raw CDC topics just for “easy views.”
- Govern **connector credentials, database privileges, topic ACLs, retention/compaction, DLQs, and retries**.

### 15.3. Raw CDC has legitimate uses within narrow boundaries

Database recovery or authorized warehouse ingestion may require broad state. Place those behind a **restricted data plane with dedicated recipients, locations, encryption/key scopes, retention, and field policies**—never publish a general-purpose raw stream.

### 15.4. Snapshot connectors do not capture only new changes

Connectors often start with a full-table snapshot before streaming changes. Review **initial snapshots, catch-up logs, restart behaviors, and schema migrations** to avoid emitting historical data outside purpose.

## 16. Routing, fan-out, and recipient-specific projections

Sending one shared event to multiple systems creates **broadest-recipient risk**. If just one consumer needs a sensitive field, placing it on a shared topic exposes it to every subscriber.

### 16.1. Separating public/minimal and restricted data flows

~~~mermaid
flowchart TD
    A[Shipment changed] --> B[Approved event mapper]
    B --> C[Status-only topic]
    B --> D[Restricted workflow intent]
    C --> E[BI count projection]
    C --> F[Partner status gateway]
    D --> G[Authorized notification worker]
    G --> H[Contact vault / permitted lookup]
    H --> I[Approved delivery provider]
    J[Classification, recipient and purpose policy] --> B
    J --> F
    J --> G
~~~

In this topology, contact info never enters the status-only topic. The restricted intent still carries opaque refs needing ACLs/retention. Outbound gateways convert to **recipient-scoped opaque IDs**, avoiding leaking unnecessary internal tenant/customer IDs.

### 16.2. Avoid copying raw data and stripping at the consumer

Having producers emit raw events onto a shared topic while relying on Consumer B to “drop the phone number” fails to stop **broker storage, DLP alerts, debug consumers, DLQs, and data lake sinks** from receiving raw bytes. Status-only topics must **contain zero phone numbers in published bytes**.

### 16.3. Topic-per-tenant is not a default silver bullet

Spinning up a separate topic per tenant raises operational cost, metadata complexity, and misconfiguration surface. Choose **partitioning strategies, ACLs, stream privacy boundaries, and recipient-specific egress** based on tenant count and trust models—never trade clear isolation for sprawling unowned resources.

### 16.4. Routing itself can accidentally leak metadata

Topic names containing raw client emails or tenant legal names leak PII into control-plane logs. Use **opaque tenant codes or approved service namespaces** and restrict catalog visibility.

## 17. Message broker permissions and encryption

Payload minimization does not replace **transport security and subscription access controls**. Combine:

| Control | What it helps with | Does not guarantee on its own |
| --- | --- | --- |
| mTLS/SASL/managed identity | Authenticates connections/workloads | That consumer holds the right purpose |
| Topic ACLs | Restricts publish/subscribe | Per-field/row authorization inside payloads |
| Network isolation | Reduces endpoint exposure | That authorized services won't leak raw data |
| Encryption in transit | Prevents network eavesdropping | Hiding plaintext from brokers/consumers |
| Encryption at rest | Protects storage/broker disks | Hiding raw data from topic readers |
| Message payload encryption | Limits decryption to key holders | Valid purpose, retention, and hidden metadata |
| Separate keys per sensitivity | Limits blast radius | Eliminating unnecessary emitted fields |
| Schema validation | Catches bad shapes/fields | Proving permissions |
| DLP/content filtering | Flags some sensitive strings | Zero false negatives / unstructured gaps |
| Broker quotas | Caps abuse and cost | Blocking overly broad authorized disclosures |
| Audit logs | Investigates principals/actions | Erasing external copies |

### 17.1. Encryption is not minimization

An encrypted `CustomerEntity` message remains **a copy of the full `CustomerEntity`**. Key holders can read all fields. To share less data, drop fields or split data planes by purpose.

### 17.2. ACLs with shared principals

When all consumers share one broker credential, auditing which service subscribes becomes impossible. Enforce **per-workload identities**, least-privilege scopes, rotation, and periodic reviews. Never grant read-all wildcard permissions just for operational ease.

### 17.3. KMS and key sharing

For encrypted sensitive events, review **producer keys, recipient decrypt scopes, rotation, backups, holds, and revocation**. Destroying a key shared across archived topics can break legally required records; revoking keys does not erase already-decrypted plaintext.

## 18. Trace context, correlation, and metadata minimization

Observability is essential for tracing events across producer–broker–consumer flows, yet tracing metadata can become a **side-channel leak**.

### 18.1. Header values to restrict

| Header | Risk |
| --- | --- |
| `traceparent` | Technical correlation; not authentication |
| `tracestate` | Opaque vendor state that may propagate unwanted metadata |
| `baggage` | Often abused to carry `customerEmail`, `tenantId`, etc. |
| `authorization` | Tokens/credentials; never copy |
| `session-id` | Potential credential or linkable identifier |
| `customer-email` | Unnecessary PII for tracing |
| Raw `orderRef`/`customerRef` | Linkability and metadata scope |
| `debug-request-body` | Replicates full raw payloads |
| `message-error` | Exceptions may leak request data |
| `producer-build-id` | Helpful for debugging; still requires inventory |

### 18.2. Never trust tenant claims in baggage

A client can send **`baggage: tenant=other-tenant`**; trace propagation is unauthenticated. Broker and consumer authorization must trust **authenticated producer identities and domain scopes**, never trace baggage.

### 18.3. Audits and distributed traces serve different purposes

Traces are sampled and drop events. For evidentiary proof of publish/revoke/delete actions, implement **audits capturing actor/workload, `eventRef`, decision, target, and outcome** per policy—never treat trace IDs as complete audit records.

### 18.4. Never log raw payloads to troubleshoot transient bugs

When consumer parsing fails, developers often run `logger.error(message.toString())`, copying PII into SIEM/APM, logs, and tickets. Log **`eventId`, `schemaId`, `topicRef`, error codes, and sanitized field paths**, accessing raw evidence strictly inside restricted investigations when genuinely required.

## 19. Idempotency, ordering, and payload minimization

Integration events need enough data to handle duplicates and out-of-order delivery without shipping full entities.

### 19.1. Event IDs and per-aggregate versions

~~~json
{
  "eventId": "EVT-SYN-0042",
  "shipmentRef": "SHIPMENT-SYN-0041",
  "statusVersion": 18,
  "newStatus": "DELIVERED",
  "occurredAt": "2026-11-30T09:01:00Z"
}
~~~

- **`eventId`** identifies each publish/business mutation for deduplication.
- **`shipmentRef`** is the contract-approved aggregate key.
- **`statusVersion`** increases monotonically under source authority within aggregate scope.
- **`occurredAt`** aids display and forensics, though clock skew makes it unreliable for strict ordering.
- **`schemaVersion`** and policy version enable accurate parsing and verification.

### 19.2. Receiver idempotency

Consumers persist **processed `eventId`s** or **`lastAppliedVersion` per resource** matching domain semantics. Replayed events must not send duplicate SMSs or roll status backward. Size deduplication windows to replay horizons and contracts—too short a window lets old duplicates slip through.

### 19.3. Never compare unrelated sequences directly

A **source `statusVersion`** cannot be compared directly against a **deletion decision `ledgerVersion`** if they belong to separate sequences. Implement precedence rules grounded in domain decisions and current ledgers rather than naively comparing numbers and risking wrong deletes or replays.

### 19.4. Message keys and ordering

Kafka-style partition ordering depends on partitions, keys, and producer behavior. Streams reorder upon key changes, retries, multi-producer writes, failovers, or parallel consumption. **Versioned events** catch stale updates, though missing events still require consistency handling.

## 20. Retries, DLQs, replay, and long-lived sensitive data

Retries and dead-letter queues are **data copies**, not purely reliability tools. One raw event can sit simultaneously in main topics, retry topics, DLQs, consumer logs, and backups.

### 20.1. Error envelope anti-pattern

~~~json
{
  "errorType": "CONSUMER_FAILED",
  "originalEvent": {
    "fullCustomerObject": "DO-NOT-DUMP-HERE"
  },
  "exception": {
    "rawMessage": "Could include name, phone, address or token"
  },
  "requestHeaders": {
    "authorization": "DO-NOT-COPY"
  }
}
~~~

Better approach:

~~~json
{
  "eventRef": "EVT-SYN-0042",
  "topicRef": "STATUS-TOPIC-V2",
  "schemaVersion": 2,
  "failureCode": "INVALID_STATUS_TRANSITION",
  "attempt": 3,
  "sourceDecisionRef": "DECISION-SYN-041",
  "evidenceRef": "EVIDENCE-SYN-042"
}
~~~

This illustrates **safe error metadata** without raw payloads. If raw events must be retained for replay, keep them in a **restricted payload store/queue** with dedicated purpose, ACLs, and retention—never duplicate them into error logs.

### 20.2. Before replaying

1. Validate **schema/version** and origin provenance.
2. Verify **current tenant/resource permissions**.
3. Check **retention/deletion/hold decisions** and whether legacy payloads remain processable.
4. Detect stale events via versions/ledgers.
5. Apply idempotently without unintended duplicate side effects.
6. Project onto the current recipient/field contract; never forward legacy raw fields.
7. Record outcomes/evidence and enforce replay copy retention.
8. When verification fails, route to **QUARANTINED/REVIEW**, never fail-open.

### 20.3. Retries and duplication amplify PII footprint

Bloated messages incur a privacy cost on every retry. **Minimal payloads shrink blast radius** across failure modes and keep DLQs clear of unnecessary contacts and documents.

### 20.4. Never use DLQs as data warehouses

DLQs hold failed events for triage and repair, not long-term raw exports. Enforce risk-based TTLs, owners, and retention—balancing forensic holds against indefinite “just in case” accumulation.

## 21. Retention and log compaction: deleting messages is non-trivial

Brokers retain messages by **time, size, compaction, tiered storage, mirrors/replication, or snapshots**. Effective lifespan depends on provider settings, consumer lag, segment lifecycles, and archival policies.

### 21.1. Separating lifecycle goals per copy

| Copy | Purpose | Governance needed |
| --- | --- | --- |
| Main status topic | Event delivery/replay | Retention and subscriber list |
| Outbox table | Reliable publish | Post-publish/ack cleanup per design |
| Consumer inbox/dedup table | Idempotency | Refs/versions only and replay-aligned TTL |
| Retry queue | Controlled retries | Max attempts, backoff, TTL |
| DLQ | Failure quarantine | Restricted access, review deadlines |
| Compacted topic | Latest value per key per compaction rules | Old segments persist pre-cleanup; key linkability |
| Stream archive | Backfill/forensics | Owner, field classification, retention |
| Broker replicas | High availability | Region/key/admin access |
| Search/BI projections | Consumer outputs | Data minimization, deletion/correction |
| Metrics/logs/APM | Pipeline observability | Metadata allowlists, zero raw payloads |
| External webhook provider | Recipient delivery | Contracts, onward copies, deletion plans |
| DR backups | Recovery | Restore gates for stale events/permissions |

### 21.2. Log compaction does not erase every trace

In Kafka-style compacted topics, compaction merges/drops records asynchronously by **key**. Emitting a tombstone and watching consumers apply a delete **does not prove every segment, replica, backup, or log export vanished instantly**. Keys can also linger in external systems.

### 21.3. Do not retain messages for speculative future uses

“Keep for 10 years in case AI needs it” is not a valid purpose. Retention needs **owners, approved business needs, backup lifecycles, data categories, and recipients**. Never invent universal retention day counts absent verified legal/policy mandates.

### 21.4. TTLs and late consumers

Cutting retention too aggressively can leave lagging consumers missing events. Instead of hoarding raw PII longer, consider **periodic sanitized snapshots, minimal state events, authorized re-sync APIs, or scoped backfills** with bounded lifecycles.

## 22. Deletion, tombstones, and correction propagation

When a source deletes or corrects data, messaging pipelines must prevent **re-emitting stale values** or letting consumers rehydrate disposed records.

### 22.1. Minimal control events

~~~json
{
  "eventId": "EVT-SYN-DELETE-041",
  "eventType": "ResourceDispositionChanged",
  "resourceRef": "SHIPMENT-SYN-0041",
  "decisionRef": "DISPOSITION-SYN-041",
  "decisionKind": "DELETE_APPROVED",
  "decisionVersion": 3,
  "occurredAt": "2026-11-30T09:10:00Z"
}
~~~

Never embed raw phones/addresses inside deletion events just to explain what to remove. **`resourceRef`** must resolve through trusted domain mappings so users cannot abuse control messages to erase cross-tenant resources.

### 22.2. Tombstones vs. semantic deletion

| Concept | Meaning | Cannot be assumed |
| --- | --- | --- |
| Domain deletion event | Authoritative business/privacy workflow decision | All copies already gone |
| Kafka tombstone (null payload per key) | Clears key from compacted state | All segments/backups instantly clean |
| TTL expiration | Record aged out per storage policy | External copies handled |
| Consumer delete | Local projection removed | Raw broker events deleted |
| Key revocation | Decryption via that key path disabled | Already-exported plaintext erased |
| Access revocation | Recipient fails access tests | Physical bytes destroyed |
| Backup expiration | Snapshots retired per schedule | No out-of-inventory copies remain |

### 22.3. Out-of-order delivery and data resurrection

~~~text
source order version=21: address corrected
source disposition ledger=8: delete approved

consumer receives:
  DELETE decision
  then stale address update from retry/DLQ

Unsafe:
  UPSERT stale address -> customer data reappears

Required:
  authorize/reconcile with current decision ledger
  reject stale or forbidden upsert
  verify serving and downstream targets
~~~

Never treat **aggregate version 21** and **deletion ledger version 8** as one sequence. Maintain explicit precedence and watermarks per source with clear contracts.

### 22.4. Legal holds and copy-specific handling

A legal hold may require preserving an original record in a restricted vault while **blocking status topics from emitting phones or BI from reading raw addresses**. Preservation, processing restrictions, and deletion are distinct per-scope decisions.

### 22.5. Correcting inaccurate data

When an `orderRef` was misassigned to the wrong tenant or carried a wrong address, emit minimal **correction/retraction events** and update downstream stores. Never replay entire profiles expecting consumers to diff them; send `decisionRef`/`resourceRef`/version alongside approved replacement fields.

## 23. Privacy-aware replay and restore gates

Restoring a topic backup containing legacy events can happen long after source records changed or were deleted. **Replays are never exempt from current retention and authorization rules**.

### 23.1. Safe replay runbook

~~~text
1. Authenticate replay operator/workload
2. Verify approved purpose and target scope
3. Inventory source topic versions and sensitive fields
4. Resolve current schema/classification/consumer contracts
5. Load current deletion, correction, revoke and hold decisions
6. Validate event provenance, keys and source versions
7. Map old payload into current minimal projection
8. Skip or quarantine forbidden/stale events
9. Write to restricted replay target, not default public bus
10. Rate-limit side effects and deduplicate
11. Verify downstream data/authorization outcomes
12. Record per-target evidence and purge temporary artifacts
~~~

### 23.2. Replays must not re-trigger external side effects

Replaying old `NotificationRequested` events can re-send SMS/emails to customers months later. Consumers must separate **projection rebuilds** from **side-effectful delivery**, checking current purpose, consent, status, and idempotency before calling providers. Build a **replay mode** that rebuilds state without firing external side effects.

### 23.3. Data classification changes after emission

If a field was upgraded from Internal to Restricted since original emission, restoring v1 events must enforce **current protection requirements** on serving and egress—never weaken controls based on legacy tags inside old messages.

### 23.4. Do not grant bulk reader access just for backfills

Backfills move high volume, yet do not justify granting developers `SELECT` across full topics or raw CDC. Use **dedicated service identities, timeboxed access, recipient-scoped re-projections, output checks, and audits**.

## 24. Consumer-side safeguards: never assume broker payloads are valid

Broker producer auth and ACLs reduce risk, yet consumers must still assume incoming messages could be **stale, malformed, unexpected, malicious, or emitted by a compromised authorized publisher**.

### 24.1. Consumer verification sequence

1. Validate trusted source topic, workload, and producer identity.
2. Validate `eventType`, `schemaId`/`schemaVersion`, and max payload size.
3. Enforce recipient-specific **allowed event types and fields**.
4. Resolve tenant/resource scope from trusted registries where required.
5. Authorize domain actions at processing time, especially for contacts, documents, payments, or cross-tenant references.
6. Check **status versions, duplicate `eventId`s, and current disposition**.
7. Limit logging and debug fields.
8. Project strictly approved fields into local stores/search/indexes.
9. Restrict non-prod test outputs and outbound integrations.
10. Emit metadata-only evidence and metrics.

### 24.2. Consumers should not silently drop excess fields and assume safety

If a producer emits `phone` outside contract and a consumer reads only `status`, excess data **was still published**. Consumers should reject/quarantine unexpected fields, flag contract violations, and block further relay, while still fixing producer-side minimization.

### 24.3. Do not treat client headers as authentication

`traceparent`, `baggage`, and custom tenant headers **are not user identities**. Separate workload auth and domain permissions from correlation headers, with independent lifecycles.

### 24.4. Separate service identities from end-user identities

Kafka consumers typically run under service accounts. If processing acts on a user's behalf, represent **approved delegation/purpose** via trusted services rather than embedding end-user raw JWT access tokens inside messages for hours-later reuse. Tokens expire, get revoked, or leak on buses.

## 25. External webhooks and recipient-specific payloads

Sending messages to webhooks or third-party APIs represents **cross-trust-boundary sharing**. Partners rarely need internal `orderRef`/`tenantRef`, and never need raw customer profiles.

### 25.1. Minimal webhook payload

~~~json
{
  "eventId": "EVT-PARTNER-SYN-041",
  "eventType": "ShipmentStatusChanged",
  "recipientShipmentRef": "PARTNER-REF-SYN-41",
  "status": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

**`recipientShipmentRef`** is a contract-mapped reference rather than raw internal customer IDs. If partners do not need global `eventId`s, issue recipient-scoped IDs to prevent cross-partner correlation.

### 25.2. Gateways must enforce recipient contracts

- Authenticate partner identity (mTLS, signed webhooks, OAuth/app credentials per architecture).
- Resolve tenant/partner mappings server-side rather than trusting self-asserted payloads.
- Select **approved fields** per contract/schema version.
- Block fields whose sensitivity category exceeds purpose.
- Cap volumes, bulk exports, and retries.
- Prevent redirects/forwarding secrets to untrusted hosts.
- Review provider regions, retention, onward sharing, and lifecycles.
- Keep raw callback URLs holding secrets out of logs.
- Establish revocation/disposition paths with external recipients.
- Block replays from firing unauthorized workflow side effects.

### 25.3. ACKs do not prove proper data handling

A webhook HTTP 200 proves protocol receipt, **not that the partner stored data securely, purged excess fields, or blocked onward sharing**. Back it with contractual controls and verification evidence where needed.

### 25.4. Never cite “payload signing” to justify bloated payloads

HMACs and signatures aid integrity and authenticity when implemented correctly, yet recipients can still read bloated PII payloads. **Minimization and authentication are separate layers**.

## 26. Masking, tokenization, encryption, and precision reduction

When an event must convey subject-related data, choose the **least sensitive representation sufficient** and know each technique's limits:

| Technique | Benefit | Limitation |
| --- | --- | --- |
| Omit field | Stops unnecessary data emission | Consumers may need dedicated fetches |
| Projection | Strictly use-case fields/rows | IDs can remain linkable |
| Coarsening | Zones instead of addresses; days instead of exact timestamps | Small groups still carry inference risk |
| Aggregation | Counts and status totals | Differencing/rare groups can leak |
| Masking | Hides part of raw values | Metadata/partials stay linkable |
| Pseudonymization | Replaces IDs with surrogates/tokens | Mapping tables and cross-system linkage persist |
| Tokenization | Separates raw values behind mapping vaults | Tokens/mappings remain sensitive; ACLs required |
| Hashing | Technical one-way transformation | Vulnerable to low entropy/re-identification/dictionary attacks |
| Encryption | Protects transit/storage via keys | Key holders see full underlying data |
| Synthetic data | Simulates sources/behaviors | Trained models may memorize inputs |
| DLP filtering | Detects/blocks known patterns | False negatives; binary/encoded evasion |

### 26.1. Decision hierarchy

Prioritize **drop field → reduce precision → project/scope per recipient → secure transport/storage/keys**. Never start by “encrypting the whole customer entity and sending it to every topic”; encryption never answers **why the data is needed**.

### 26.2. References can become surrogate identities

An opaque stable ID reused across Notifications, BI, Fraud, and Partners enables long-term cross-system linkage. Consider **recipient-scoped aliases, lifecycle-bound IDs, or safe mapping layers** matching domain constraints and authorization.

### 26.3. Never move raw fields into metadata just to shrink the body

Dropping `phone` from the JSON body while putting it in the Kafka key, correlation ID, header, or topic name **is not minimization**. Inspect **envelopes, broker metadata, and telemetry** alongside payloads.

## 27. Logging, tracing, metrics, and DLP for event data

Producers and consumers rely on logs and traces for debugging; a serialization exception can easily dump whole objects, creating **unintended payload copies**.

### 27.1. Safer fields for observability

~~~json
{
  "eventRef": "EVT-SYN-0041",
  "eventType": "ShipmentStatusChanged",
  "schemaVersion": 2,
  "producerService": "delivery-service",
  "consumerService": "order-projection",
  "resultCode": "APPLIED",
  "processingLatencyMs": 14,
  "payloadSizeBand": "small",
  "policyVersion": "EVENT-MIN-V5"
}
~~~

This illustrates technical metadata without raw customer/recipient details. `eventRef` and service identifiers still need ACLs and retention whenever linkable to individuals or cases.

### 27.2. What not to log

- Full event JSON/Avro bodies or `CustomerEntity.toString()`.
- Request/response payloads carrying phones, addresses, or free text.
- Signed evidence URLs, access/refresh tokens, `Authorization`, `Cookie`.
- Baggage headers carrying identifiers, session info, or secrets.
- Raw exception messages/stacks mixed with user data.
- Kafka message keys whenever they hold raw customer IDs.
- DLP scanner matched snippets repeating source data.
- SQL binds and broker credentials.
- AI prompts/completions used to enrich events.
- Retry/dead-letter payloads forwarded to broadly accessible SIEMs.

### 27.3. Metric cardinality

Avoid `eventId`/`customerRef`/`orderRef`/email as metric labels when **`service`, `eventType`, consumer group class, policy version, error codes, and count bands** suffice. High-cardinality labels inflate costs and leak identifiers across dashboards.

### 27.4. DLP needs strict scoping too

Any DLP scanner reading raw payloads acts as a **processor/recipient** needing purpose, region, ACLs, and retention. Prioritize **producer contract/schema validation**, keeping content scanning as defense-in-depth for free text and unstructured data.

## 28. Monitoring and measuring minimization effectiveness

A team might boast “we cut payload size by 70%,” yet if the remaining 30% holds raw phones and signed URLs, privacy fails. Measure **field-level exposure, recipient scope, and actual bytes**.

| Metric | Meaning | Limitations |
| --- | --- | --- |
| Avg/P95 event bytes by type | Cost/size | Small does not mean safe |
| Forbidden field detection rate | Prohibited raw fields appearing | DLP suffers false negatives |
| Unexpected schema fields | Producer accidentally added fields | Semantic values can still shift |
| Full-entity serialization findings | Auto DTO spreads / nested entities | Static scans miss runtime reflection |
| Sensitive events on broad topics | Topic ACLs vs. sensitivity | Needs owner/purpose context |
| Consumers per topic | Fan-out exposure | Even a few consumers can be unapproved |
| Raw CDC feed subscriptions | Who reads before/after images | Connection grants may hide actual use |
| DLQ sensitive backlog | Stuck raw events count | Counts don't reveal full content |
| Retry/replay volume | Copy amplification | Legitimate retries still need minimization |
| Retention/compaction lag | How long data persists | Does not prove external copies are clean |
| Unverified external exports | Recipients lacking evidence | ACKs do not equal verified |
| Schema change approvals | Additions reviewed properly | Approval does not prove runtime deployment |
| Unexpected identifiers/linkability | Cross-boundary correlation | Requires risk assessment |
| Deletion/correction lag | Where stale state lingers | Source decision != per-target proof |
| Event payloads in logs | Raw message dumps | Absent search hits != guaranteed absence |
| Duplicate side effects | Replays re-firing SMS | Requires idempotency scope tracking |
| Time to quarantine breaches | Speed of containment | Risk-based SLAs, not one-size-fits-all |
| Synthetic fixture coverage | Non-production tests using synthetics | Synthetics don't cover all real edge cases |

### 28.1. Never collect raw event samples inside metrics

Metrics can record reviewed **lengths, `eventType`, schema IDs, policy versions, and field-presence flags**. Never pump raw payloads into another telemetry pipeline just to gather stats.

### 28.2. Separate pre-broker and post-broker controls

Measure **producer emission tests** (source restrictions), **broker sampling/scans** (actual wire bytes), **consumer projection tests** (downstream data), and **lifecycle tests** (copies/retention) independently. One passing gate does not validate the chain.

## 29. Policy-as-code for Event payload minimization

The pseudo-YAML below expresses data protection contracts, **not runnable Kafka/RabbitMQ/Confluent configs**:

~~~yaml
policy_id: event_payload_minimization
version: 5
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unclassified_field: reject_or_review
  unknown_consumer_purpose: deny_subscribe_or_export
  raw_entity_serialization: forbidden
  client_supplied_tenant_identity: untrusted
  raw_authorization_or_cookie_header: forbidden
  signed_url_in_message: forbidden
  full_payload_logging: forbidden
  unknown_schema_version: quarantine
  replay_after_deletion_without_review: deny

contracts:
  - eventType: ShipmentStatusChanged
    schemaVersion: 2
    approvedPurposeRefs:
      - operational_status_projection
    allowedBodyFields:
      - eventId
      - eventType
      - schemaVersion
      - shipmentRef
      - statusVersion
      - newStatus
      - occurredAt
    forbiddenFields:
      - recipientPhone
      - customerProfile
      - deliveryAddress
      - deliveryNote
      - evidenceBytes
      - signedEvidenceUrl
      - paymentToken
      - requestHeaders
    headerAllowlist:
      - event-type
      - schema-id
      - correlation-id
      - traceparent
    keyPolicyRef: opaque_per_resource_reference
    classificationDecisionRef: EVENT-CLASS-DEMO-V2
    topicRef: STATUS-TOPIC-V2
    allowedConsumerRefs:
      - order-status-projection
      - approved-status-gateway
    retentionPolicyRef: STATUS-TOPIC-LIFECYCLE
    subjectAuthorizationRequiredAtExternalEgress: true

    lifecycle:
      deletionLedgerReconciliation: required
      correctionAndVersionCheck: required
      replaySideEffectsDisabledByDefault: true
      dlqScopeAndExpiryRequired: true

governance:
  sourceInventoryAndOwnerApproval: true
  validateActualSerializedBytes: true
  requireSchemaFieldDiffReview: true
  testBrokerKeyAndHeaders: true
  providerRegionAndRecipientReview: true
  auditMetadataOnly: true
  perTargetVerification: true
~~~

### 29.1. Where is each rule enforced?

| Rule | Enforcement point |
| --- | --- |
| AllowedFields | DTO/serializer + CI contract tests |
| No unexpected headers | Publisher adapter + broker interceptor if available |
| Producer/workload identity | Broker auth/IAM/ACL |
| Event provenance/version | Consumer validator |
| Tenant/resource permission | Trusted domain policy/PDP, never baggage |
| External recipient fields | Webhook/API gateway |
| Topic retention and DLQ | Broker/worker storage configs |
| Deletion/replay protection | Lifecycle ledger + serving gate |
| No raw logs | Logger/APM SDK/collector sanitization |
| Model/provider copy policy | External data recipient governance |
| Schema evolution approval | CI/CD registry and owner reviews |

### 29.2. Keep business secrets out of YAML contracts

Contracts store **refs, rule IDs, purpose codes, and field names**—never bearer tokens, raw phone numbers, real customer emails, or keys as examples. Governance metadata itself needs access control if disclosing it reveals sensitive internal structure.

### 29.3. Effective policy differs from policy documents

Registry approval does not prove producers skip extra fields or connectors avoid raw CDC. **Capture emitted bytes in isolated tests, inspect schemas/headers/keys, and verify broker ACLs and per-consumer outputs**.

## 30. Java/Spring Boot: event DTOs without domain entities

The Java snippet below demonstrates **explicit projection**, focusing on building minimal DTOs instead of serializing JPA entities. Domain interfaces are **illustrative**, not a full Spring Boot application.

~~~java
import java.time.Instant;
import java.util.Set;

public record ShipmentStatusChangedV2(
        String eventId,
        String eventType,
        int schemaVersion,
        String shipmentRef,
        long statusVersion,
        String newStatus,
        Instant occurredAt
) {
    public ShipmentStatusChangedV2 {
        if (!"ShipmentStatusChanged".equals(eventType)) {
            throw new IllegalArgumentException("invalid eventType");
        }
        if (schemaVersion != 2) {
            throw new IllegalArgumentException("unsupported schemaVersion");
        }
        if (shipmentRef == null || shipmentRef.isBlank()) {
            throw new IllegalArgumentException("missing shipmentRef");
        }
        if (!Set.of("CREATED", "ASSIGNED", "DELIVERING",
                    "DELIVERED", "CANCELLED").contains(newStatus)) {
            throw new IllegalArgumentException("invalid status");
        }
        if (statusVersion < 1 || occurredAt == null) {
            throw new IllegalArgumentException("invalid version/time");
        }
    }
}

public interface MinimalEventPublisher {
    void publish(ShipmentStatusChangedV2 event);
}

public interface ApprovedShipmentEventPolicy {
    void requirePublishAllowed(
            AuthenticatedWorkload workload,
            String sourceShipmentRef,
            String intendedEventType);
}

public final class ShipmentStatusEventService {
    private final ApprovedShipmentEventPolicy policy;
    private final MinimalEventPublisher publisher;

    public ShipmentStatusEventService(
            ApprovedShipmentEventPolicy policy,
            MinimalEventPublisher publisher) {
        this.policy = policy;
        this.publisher = publisher;
    }

    public void sendStatusUpdate(
            AuthenticatedWorkload workload,
            String shipmentRef,
            long sourceVersion,
            String newStatus,
            Instant occurredAt,
            String trustedEventId) {
        policy.requirePublishAllowed(
                workload, shipmentRef, "ShipmentStatusChanged");
        var event = new ShipmentStatusChangedV2(
                trustedEventId,
                "ShipmentStatusChanged",
                2,
                shipmentRef,
                sourceVersion,
                newStatus,
                occurredAt);
        publisher.publish(event);
    }
}
~~~

### 30.1. What this illustrative code does not cover

- Does not provide transactions/outboxes or real DB persistence.
- Does not verify **aggregate existence, tenant mapping, or source version**—handled by the authoritative domain policy.
- Omits serializer-specific header/size limits, topic ACLs, and authentication wiring.
- Omits idempotency, retries, replay, deduplication, and DLQ recovery.
- Does not handle content classification when adding fields.
- Does not guarantee exactly-once delivery or total ordering.
- Does not implement separate external webhooks/projections.
- Does not compile standalone without defining **`AuthenticatedWorkload`** in the application.

In production, wrap business updates and outbox writes in proper transactions; publisher relays need **service identities**, serialization tests, and stack-specific schema registry/version pinning.

### 30.2. Why avoid emitting domain entities?

Calling **`publish(order)`** risks ORM lazy relations or newly added properties silently serializing PII into JSON. Record DTOs with explicit fields simplify **reviews and regression testing**.

### 30.3. Never log payloads inside error handlers

Serialization failures can trigger loggers printing `event.toString()`. Even if the DTO is lean today, future versions might carry sensitive IDs. Log **`eventId`, `schemaVersion`, and `failureCode`** instead of raw objects.

## 31. SQL and transactional outboxes: store only the required projection

An outbox table turns into an extra PII store if developers write **`to_json(full_entity)`**. Let the event contract determine columns/fields prior to insertion.

### 31.1. DDL with bounded schema and sizes

~~~sql
-- Illustrative PostgreSQL DDL; run inside a sandbox.
CREATE TABLE shipment_status_outbox (
    event_id         TEXT PRIMARY KEY,
    shipment_ref     TEXT NOT NULL,
    source_version   BIGINT NOT NULL CHECK (source_version > 0),
    event_type       TEXT NOT NULL
                     CHECK (event_type = 'ShipmentStatusChanged'),
    schema_version   INTEGER NOT NULL CHECK (schema_version = 2),
    payload_json     JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at     TIMESTAMPTZ,
    publish_attempts INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT payload_is_object
        CHECK (jsonb_typeof(payload_json) = 'object')
);
~~~

**JSONB object checks do not protect field privacy.** Production requires producer schema/contract validators, reviewed DB constraints/triggers where fitting, and least-privilege DB roles.

### 31.2. Atomic writes with domain updates

~~~sql
-- Values use synthetic data; transaction policies and tenant
-- authorization are enforced beforehand by trusted systems.
BEGIN;

UPDATE shipments
SET status = 'DELIVERED',
    status_version = status_version + 1
WHERE shipment_ref = 'SHIPMENT-SYN-0041'
  AND status_version = 16;

-- Application must verify UPDATE matched 1 row and derive version
-- from transaction outcome; do not run as standalone prod SQL.
INSERT INTO shipment_status_outbox (
    event_id,
    shipment_ref,
    source_version,
    event_type,
    schema_version,
    payload_json
)
VALUES (
    'EVT-SYN-0041',
    'SHIPMENT-SYN-0041',
    17,
    'ShipmentStatusChanged',
    2,
    jsonb_build_object(
        'eventId', 'EVT-SYN-0041',
        'eventType', 'ShipmentStatusChanged',
        'schemaVersion', 2,
        'shipmentRef', 'SHIPMENT-SYN-0041',
        'statusVersion', 17,
        'newStatus', 'DELIVERED',
        'occurredAt', '2026-11-30T09:00:00Z'
    )
);

COMMIT;
~~~

The **`shipments`** table is assumed to exist in the sandbox. This SQL illustrates transaction boundaries and payload fields; production requires **parameter binding, checked affected-row counts, authoritative versions, proper event IDs, unique constraints, and rollbacks on unmet preconditions**. Never accept `statusVersion` or untrusted `occurredAt` from clients.

### 31.3. Relays and idempotency

A relay flow:

~~~text
poll a bounded batch of un-published outbox rows
  -> validate schema/allowed fields
  -> publish with approved key/headers
  -> await broker acknowledgment according to client protocol
  -> mark successful publish in DB
  -> on timeout/uncertain outcome: retry with same eventId
  -> consumer deduplicates and checks resource version
  -> cleanup only after retention/recovery conditions
~~~

If a publisher **succeeds in sending yet crashes before writing `published_at`**, retries emit duplicates. Never promise exactly-once business side effects solely from transactional/idempotent broker producers; enforce **consumer-level idempotency and external provider semantics**.

### 31.4. Outbox cleanup

Cleanup jobs must consider **published status, retry/repair windows, approved retention, legal/preservation holds, and recovery plans**. Delete strictly in scope and log evidence—never keep JSONB forever like a data lake, nor purge pending events prematurely.

## 32. Testing producer serialization and headers in Java

Unit tests checking `record.toString()` or Java class fields are insufficient. Test the **actual bytes dispatched to the publisher/broker**, including serializer settings, custom headers, and message keys.

### 32.1. Testing JSON body excludes forbidden fields

Example using Jackson and JUnit 5 (with appropriate dependencies):

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.time.Instant;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ShipmentStatusPayloadTest {
    private final ObjectMapper mapper =
        new ObjectMapper().registerModule(new JavaTimeModule());

    @Test
    void statusEventHasOnlyApprovedFields() throws Exception {
        var event = new ShipmentStatusChangedV2(
            "EVT-SYN-041",
            "ShipmentStatusChanged",
            2,
            "SHIPMENT-SYN-041",
            17,
            "DELIVERED",
            Instant.parse("2026-11-30T09:00:00Z"));

        JsonNode data = mapper.readTree(
                mapper.writeValueAsBytes(event));

        Set<String> allowed = Set.of(
            "eventId", "eventType", "schemaVersion",
            "shipmentRef", "statusVersion",
            "newStatus", "occurredAt");

        var actualFields = new java.util.HashSet<String>();
        data.fieldNames().forEachRemaining(actualFields::add);
        assertEquals(allowed, actualFields);

        String serialized = data.toString();
        for (String forbidden : Set.of(
                "recipientPhone",
                "deliveryAddress",
                "deliveryNote",
                "customerProfile",
                "authorization",
                "signedEvidenceUrl")) {
            assertFalse(serialized.contains(forbidden));
        }
    }
}
~~~

This test uses **synthetic values** with zero network calls. Real services must test **actual `ProducerRecord`/AMQP messages**, headers, keys, serializer bytes, and test broker instances; testing JSON serialization on a DTO covers only one segment of the pipeline.

### 32.2. Negative test inputs

Feed **synthetic payloads** holding extra `recipientPhone`, a `baggage` header carrying a fake email, and a placeholder signed URL into the validator. Expect **reject/quarantine** per contract, and verify logs/DLQs never print raw bytes. Never use real tokens or real customer data to test detectors.

### 32.3. Schema update tests

When a model adds a field, CI must detect the **diff in serialized fields** and require owner approval; if a field is permitted for recipient A but not B, maintain independent contract/projection tests.

### 32.4. Full broker integration tests

Run embedded/isolated brokers or testcontainers matching your stack, subscribe using distinct reader identities, and capture actual records: **topic, key, headers, payload, timestamp, `schemaId`, size, and retention metadata**. Confirm producers cannot publish to unapproved topics and consumers cannot subscribe to restricted ones.

## 33. Rolling out from full-entity events to minimal contracts

Teams running a `FullOrderChanged` event cannot abruptly drop fields or rename topics when production consumers depend on them, yet they cannot retain full payloads indefinitely either.

### 33.1. Phase 1 — Inventory and classify

- Catalog producers, topics, schemas, broker ACLs, partitions, keys, and headers.
- Catalog consumer groups/services, purposes, owners, and processing regions.
- Locate **nested entities, raw CDC sources, unknown fields, logs, DLQs, and long-lived archives**.
- Reconcile classification catalogs against real payloads and consumer outputs.
- Determine which fields each consumer actually uses, not merely what it parses.
- Assess cleanup/retention and source deletion duties.

### 33.2. Phase 2 — Design minimal projections

- Build a **consumer field-use matrix**.
- Pick proper event semantics: notification, status projection, or restricted intent.
- Create **schema V2** without full entities.
- Define **opaque IDs and key/header allowlists**.
- Document version, replay, and idempotency semantics.
- Route fields needing sensitive handling to restricted services/channels.
- Establish owners, approvals, retention, and security test criteria.

### 33.3. Phase 3 — Controlled dual production

Running V1 and V2 in parallel temporarily aids migration, yet **dual publishing multiplies copies**. Enforce strict time limits, V1 recipient cuts, retention bounds, DLP/monitoring, and a hard cutoff date. Never treat dual-writes as inherently safe.

### 33.4. Phase 4 — Consumer-by-consumer migration

For each consumer:

1. Switch to V2 and verify sufficient fields for its use case.
2. Verify idempotency, ordering, and replay correctness.
3. Verify authorization, tenant/purpose scope, and service identity.
4. Strip unneeded input fields.
5. Update DLQ, error handling, and metric labels.
6. Record outcomes and contract version.
7. Revoke V1 subscriptions and unused app credentials.
8. Reconcile local projections/history and stale copies.

### 33.5. Phase 5 — Retire V1 and clean up history

Do more than stop publishing V1. Inspect **retained segments, compacted topics, archived data lakes, DLQs, backups, APM, partner copies, and CDC connectors** to enforce retention/restriction/cleanup per policy. Stopping a V1 producer does not erase existing V1 copies.

### 33.6. Rollbacks must not reopen forbidden fields

If a V2 consumer fails, never fall back to emitting `FullOrderEntity` V1 to all subscribers. Use **authorized repair APIs, re-projections, or controlled degraded functionality** per owner/incident decisions, with bounded scope and evidence.

## 34. Evidence and per-target verification

An implementation meets standards only with evidence of **actual emitted bytes matching contracts** and **in-scope read paths and copies addressed**—not merely a PR titled “remove phone.”

### 34.1. Sample evidence record

~~~json
{
  "reviewRef": "EVENT-MIN-REVIEW-SYN-041",
  "sourceEventRef": "ShipmentStatusChanged",
  "contractVersion": 2,
  "classificationDecisionRef": "EVENT-CLASS-SYN-V2",
  "targets": [
    {
      "targetRef": "PRODUCER-SERIALIZER",
      "test": "ACTUAL_SERIALIZED_FIELDS",
      "result": "VERIFIED",
      "evidenceRef": "EV-PRODUCER-SYN"
    },
    {
      "targetRef": "BROKER-STATUS-V2",
      "test": "KEY_HEADER_BODY_ACL_RETENTION",
      "result": "VERIFIED",
      "evidenceRef": "EV-BROKER-SYN"
    },
    {
      "targetRef": "NOTIFICATION-PROJECTION",
      "test": "AUTHORIZED_CONTACT_LOOKUP",
      "result": "VERIFIED",
      "evidenceRef": "EV-NOTIFY-SYN"
    },
    {
      "targetRef": "LEGACY-V1-DLQ",
      "test": "DISPOSITION_RECONCILIATION",
      "result": "PENDING",
      "evidenceRef": null
    },
    {
      "targetRef": "EXTERNAL-WEBHOOK-RECIPIENT",
      "test": "RECIPIENT_COPY_RETENTION",
      "result": "PENDING_EXTERNAL_CONFIRMATION",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

This is a fictional record. Never put **raw messages, subject details, or PII** inside shared evidence; when raw source checks are needed, rely on restricted evaluators issuing safe `evidenceRef`s.

### 34.2. States to distinguish

| State | What it means | Must not assume |
| --- | --- | --- |
| DESIGNED | Schema/policy documented | Producer code changed |
| APPROVED | Owner authorized contract | Broker deployed it |
| DEPLOYED | Code/schema/config rolled out | Runtime bytes are clean |
| EMITTED_VERIFIED | Sample/test paths show clean bytes | All consumers/paths clean |
| CONSUMER_APPLIED | Target processed event | No other copies exist |
| ACCESS_ENFORCED | IAM/tenant/purpose policy active | Historical data erased |
| REVOKE_REQUESTED | Revocation initiated | Grants already cleared |
| DISPOSITION_PENDING | Copy cleanup underway | Deletion finished |
| PARTIAL | One or more targets incomplete | Program complete |
| VERIFIED | Specific target/scope check passed | Out-of-scope copies safe |
| UNKNOWN | Evidence missing | Zero risk |

### 34.3. Closure never rests on message counts

A pipeline processing 99.99% of events successfully can still leak **`phone` in 100% of messages**. Reliability and throughput metrics never replace privacy verification.

## 35. Case study: minimizing payloads on delivery completion

### 35.1. Context

A logistics platform runs:

~~~text
Order Service
  -> OrderEntity / ShipmentEntity
  -> Kafka shipping-events-v1
      -> Notification Service
      -> BI Warehouse
      -> Partner Webhook Relay
      -> Search Indexer
      -> Risk Analytics

Other copies:
  Transactional outbox
  Kafka replicas / DLQ / retry
  Data lake archive / CDC mirror
  APM logs / trace exception events
  BI CSV exports / backups
  External partner storage
~~~

Orders include **tenant, customer profile, phone, address, delivery notes, status, timestamps, evidence documents, and payment references**, yet each recipient serves a distinct purpose.

### 35.2. Legacy design

An `OrderChangedEvent` class copied/serialized `OrderEntity` straight to JSON:

~~~json
{
  "type": "OrderUpdated",
  "order": {
    "orderRef": "SYN-ORDER-041",
    "tenantRef": "TENANT-SYN-A",
    "customerRef": "SYN-CUSTOMER-041",
    "recipientPhone": "PLACEHOLDER-NOT-REAL",
    "deliveryAddress": "FICTIONAL-ADDRESS",
    "deliveryNote": "Unreviewed free text",
    "status": "DELIVERED",
    "evidenceDocumentUrl": "DO-NOT-EMIT-SIGNED-URL",
    "paymentReference": "SYN-PAYMENT-041"
  }
}
~~~

Even with synthetic values, **this shape is a production anti-pattern**. The producer broadcasts excess PII and bearer URLs to all subscribers; retries/DLQs, metrics/error logs, and data lakes persist them further.

### 35.3. Recipient-specific needs

| Recipient | Actual purpose | New event design |
| --- | --- | --- |
| Order Status Projection | Display current status | `shipmentRef` + status + version + time |
| Notification Service | Notify delivery completion | `notificationIntentRef` + event/version; authorized contact lookup |
| BI Warehouse | Delivery statistics | Reviewed status / zone band / time bucket |
| Partner Relay | Sync with partner | Recipient-scoped ref + status/time |
| Search Indexer | Search orders owned by user | Minimal approved index fields, auth at query |
| Risk Analytics | Approved features/rules | Specific anonymization/coarsening review |
| Support Cases | View case-relevant documents | Case-bound `documentRef` via gateway |
| Backup/DR | Policy-based recovery | Restricted raw/source lane, separate from status topic |

### 35.4. Target event topology

~~~mermaid
flowchart TD
    A[(Shipment data with contacts)] --> B[Authorized status change]
    B --> C[Transactional minimal outbox]
    C --> D[(shipment-status-v2)]
    D --> E[Order projection]
    D --> F[BI aggregator]
    D --> G[Partner gateway projection]
    B --> H[(restricted notification intent)]
    H --> I[Authorized contact lookup]
    I --> J[Notification provider]
    K[Classification + purpose + tenant policies] --> C
    K --> F
    K --> G
    K --> I
    L[Deletion/correction ledger] --> E
    L --> F
    L --> G
    L --> I
~~~

No full customer/contact enters the status topic. The notification lane retains its own **contact processing risks**, yet stops cloning contacts to every unrelated subscriber. When consumers do not need `documentRef`, the contract omits it.

### 35.5. Implementation roadmap

1. Inventory producer fields, bodies/keys/headers, topic subscribers, versions, DLQs, and exports.
2. Classify source **`personal.contact`, location, free text, evidence, payment IDs**, and linkable metadata.
3. Confirm each consumer's purpose, tenant scope, recipients, fields, and side effects.
4. Build contract-enforced status V2 and validate serialized bytes.
5. Move contact handling to **authorized Notification Service** with no bulk access and timebound workflows.
6. Update producers/outboxes to store strictly approved event projections.
7. Switch broker keys/headers to opaque resource keys—no raw customer emails/phones.
8. Enforce schema registry change reviews and unknown-field rejection.
9. Apply per-workload topic ACLs; partners receive strictly mapped webhook projections.
10. Enforce dedup/version checks and block stale replays post-deletion.
11. Harden retries/DLQs so raw exceptions/payloads stay out of SIEM.
12. Scan/lint logs/APM/`tracestate`/baggage to exclude bearer URLs and PII.
13. Audit actual broker retention, compaction, tiered storage, and DR copies.
14. Migrate consumers from V1 to V2 under a timeboxed dual-publish window.
15. Revoke V1 subscriptions and block new consumers from legacy raw topics.
16. Reconcile warehouses, archives, BI extracts, third-party copies, and backups.
17. Test cross-tenant attempts, schema injection, replay side effects, and stale versions.
18. Drill restores/replays ensuring current deletion/correction ledgers reapply.
19. Record verification across producer/broker/consumer/recipient/copy targets.
20. Close once evidence suffices; mark PARTIAL where external copies remain pending.

### 35.6. Honest outcome report example

~~~text
PRODUCER_V2_SERIALIZATION:   VERIFIED
STATUS_TOPIC_HEADERS_KEYS:  VERIFIED
BROKER_ACL_AND_RETENTION:   VERIFIED
NOTIFICATION_LOOKUP_AUTH:   VERIFIED
PARTNER_WEBHOOK_PROJECTION: VERIFIED
LEGACY_V1_DLQ_DISPOSITION:  PENDING
BI_ARCHIVE_OLD_COPIES:     PARTIAL
EXTERNAL_PARTNER_COPIES:   UNKNOWN
RESTORE_REPLAY_TEST:       PENDING
OVERALL:                   PARTIAL
~~~

Never mark everything safe simply because V2 production dropped phone numbers: **historical V1 records, backups, and external copies** can still retain legacy data.

### 35.7. Practice questions

1. Why does dropping `phone` at the consumer fail to minimize the full pipeline?
2. When can thin events create harmful API dependencies?
3. Are message keys and headers within payload privacy scope?
4. Why does raw CDC before/after differ from an approved integration event?
5. Why does schema compatibility not imply permission to add a field?
6. How do you weigh `opaqueRef` against pre-signed URLs?
7. Does a consumer service account with topic access mean it may view all tenants?
8. How can replays resurrect deleted data?
9. Why don't Kafka tombstones prove all backups are clean?
10. When do status/version fields belong in events despite minimization goals?
11. Why are side-effect guards needed during notification replays?
12. How do `eventId` and `statusVersion` solve different reliability problems?
13. Why is retaining full error objects in DLQs dangerous?
14. When should you introduce recipient-specific topics/webhooks over a generic stream?
15. Beyond schema field lists, what else must producers check?
16. How do you prove excess fields are absent from actual broker bytes?

## 36. End-to-end test suite for Event payload minimization

| Scenario | Expected outcome |
| --- | --- |
| Producer serializes status V2 | Strictly explicit allowed fields |
| JPA entity gains new `phone` field | Does not auto-appear in event |
| Unknown JSON property | Rejected/quarantined per contract |
| CloudEvents `subject` carries raw email | Source/subject rejected/sanitized |
| Avro/Proto schema adds PII field | Governance review and tests catch it |
| Correct `eventType` with raw entity payload | Contract gate fails |
| Clean event body with `phone` in key | Test fails |
| `baggage` header contains `customerEmail` | Dropped/restricted per policy |
| Request `Authorization` copied to header | Fails and blocks emission |
| Signed evidence URL in payload | Denied; use scoped reference |
| Full Base64 document in status topic | Fails minimization |
| OCR text inside status event | Fails unless purpose needs it |
| Unknown classification field | Reviewed, not defaulted Public |
| Recipient purpose missing from registry | Subscription/export DENIED |
| Same `shipmentRef` across distinct tenants | Zero cross-tenant leakage |
| Client sends `tenantScopeRef` | Ignored as authority |
| Unprivileged workload tries publishing | Broker denies |
| Unapproved analytics consumer subscribes | Broker/egress policy denies |
| Stale-version event arrives after newer version | State does not roll backward |
| Duplicate `eventId` after producer retry | Idempotent; zero duplicate side effects |
| Multi-producer out-of-order writes | Consumer version/consistency checks catch |
| Partner webhook replayed | No duplicate notifications beyond policy |
| Signed webhook hits unexpected host redirect | Never forwards secrets |
| Outbox JSONB holds full entity | Serialization test fails |
| Outbox publish crashes before commit mark | Retries same `eventId`; deduplicated |
| Raw CDC before+after holds `phone` | Restricted routing/filtering and review |
| CDC initial full-table snapshot | Unapproved consumers denied |
| DLP meets binary-encoded PII | Coverage/uncertainty tracked |
| Retry DLQ includes raw exception text | Emits sanitized failure metadata |
| DLQ retains raw past policy | Lifecycle test fails |
| Broker compaction tombstone sent | Never claims all copies erased |
| Source deleted, stale CDC update arrives | Reconciliation blocks rehydration |
| Source corrected and consumer projected | Approved correction applied |
| Hold covers one specific asset | Other assets not blindly purged |
| Old topic replayed after deletion | Stale events skipped/quarantined |
| Legacy `NotificationRequested` replayed | Does not auto-resend SMS |
| Archive restored with old schemas/labels | Current classification/grants reapplied |
| BI consumer writes CSV from events | Per-copy retention/recipient review |
| AI consumer gets full raw event | Denied or minimal feature projection |
| Logs record full event JSON | Logging guardrail fails |
| Metric labels hold `orderRef`/`customerRef` | Cardinality/privacy test fails |
| OpenTelemetry trace header leaks token | Header filtering test catches |
| External partner only ACKs receipt | Copies not marked VERIFIED |
| Encryption enabled on bloated payload | Minimization does not pass |
| Topic access revoked after consumer copied | Separate copy tracking covers it |
| Long-lived source status events | Owner/lifecycle approval required |
| Unknown source version | Quarantined, not fail-open |
| Runtime serializer differs from CI | Runtime payload probes detect |
| Schema update adds nullable field | Data category/recipient review |
| Non-prod uses raw production messages | Test data policy blocks |
| Producer fails schema registry lookup | Safe fallback/quarantine, never raw dump |
| API fallback pulls raw `OrderEntity` | No overfetch/overshare |
| Topic deleted with preserved backups | Disposition follows lifecycle |
| Consumer group shared across tenants | Independent tenant/security verification |
| Public debug endpoint exposes DLQ | Denied |
| Reviewer checks output via raw PII tickets | Evidence minimization enforced |
| Negative fixtures use synthetic tokens | Zero real secrets transmitted |
| Bulk replay triggers duplicate notifications | Idempotency/side-effect gate blocks |
| Version/order test with skewed timestamps | Authoritative version governs |
| Partner contact purpose expired | Auth denies retrieval |
| Producer edits contract unapproved | CI governance rejects |

### 36.1. Given–When–Then

~~~text
Given:
  - ShipmentEntity contains customerPhone and deliveryAddress
  - producer emits ShipmentStatusChangedV2
When:
  - actual broker record is captured in sandbox
Then:
  - body/key/headers contain only approved fields
  - zero raw phone, address, signed URL, or JWT
  - topic ACL blocks unrelated consumers from subscribing

Given:
  - Source processed an approved deletion decision
  - DLQ still holds a pre-deletion update event
When:
  - replay processor runs
Then:
  - checks current lifecycle ledger
  - neither UPSERTs stale data nor triggers outbound side effects
  - records per-target evidence without dumping raw payloads

Given:
  - External partner only needs order status
  - producer holds rich internal event fields
When:
  - partner webhook fires
Then:
  - gateway uses recipient-specific status DTO
  - never forwards full internal domain event
  - recipient/resource/tenant authorization verified

Given:
  - Producer V3 adds optional recipientEmail
  - V2 topic already has multiple consumers
When:
  - schema compatibility check PASSES
Then:
  - privacy/field approval must still execute
  - build fails unless recipients/topics are approved
  - compatibility is never treated as authorization
~~~

### 36.2. Suggested fixture suite

Create **tenants SYN-A and SYN-B sharing identical local `orderRef`s**, status events at versions 3/4/5, an out-of-order event, a duplicate, an event with a forbidden synthetic field, an oversized `baggage` header, a tombstone, an expired purpose, and a simulated partner outage. Never use real customer records or tokens.

### 36.3. End-to-end verification from source to sink

Go beyond unit testing mappers. Execute **producer → outbox → broker → consumer → webhook/projection → logs/metrics** in an isolated sandbox, inspect emitted bytes and side copies, and verify authorization and deletion/replay outcomes. Only this proves true data reduction rather than clean schema files alone.

## 37. Common pitfalls

**Pitfall 1 — “Consumer dropping excess fields is enough.”** Brokers, DLQs, and other consumers already received the data.

**Pitfall 2 — “Small events aren't sensitive.”** One token or phone number inside 100 bytes remains sensitive.

**Pitfall 3 — “No PII in the JSON body means we're done.”** Keys, headers, topic names, and logs can still leak.

**Pitfall 4 — “Trace baggage is great for user profiles.”** Baggage propagates across services and is never authentication.

**Pitfall 5 — “Full entities keep development agile.”** They create tight coupling plus copy and privacy liabilities.

**Pitfall 6 — “Backward-compatible schema means adding email is fine.”** Wire compatibility differs from data-purpose approval.

**Pitfall 7 — “CDC events are already minimal integration events.”** Before/after images can carry every source column.

**Pitfall 8 — “Encrypting raw payloads counts as minimization.”** Key holders still receive excessive data.

**Pitfall 9 — “Hashed `customerId` is anonymous.”** Stable IDs stay linkable across streams.

**Pitfall 10 — “`eventId` solves all ordering issues.”** You still need source versions and domain precedence.

**Pitfall 11 — “Publish success equals exactly-once.”** Relays, consumers, and external side effects can still duplicate.

**Pitfall 12 — “Tombstones erase all copies immediately.”** Segments, backups, and external copies live on separately.

**Pitfall 13 — “Retries/DLQs hold only technical error info.”** They often store complete original payloads.

**Pitfall 14 — “Replaying history is always valid.”** Deletions, consent/purpose, and revocations change over time.

**Pitfall 15 — “Broker ACLs isolate tenant rows.”** ACLs typically operate coarsely at topic/resource level.

**Pitfall 16 — “Webhooks use HMAC so sending full `OrderEntity` is fine.”** Authentication never replaces field minimization.

**Pitfall 17 — “Partner HTTP 200 proves proper handling.”** That only confirms protocol receipt.

**Pitfall 18 — “AI needs real datasets so subscribe to raw topics.”** Evaluate engineered features, aggregates, or synthetics first.

**Pitfall 19 — “Logging raw events to debug isn't storage.”** Logs and APM create copies with separate recipients and retention.

**Pitfall 20 — “Stopping V1 topics deletes historical data.”** Archives, DLQs, BI stores, and backups still require reconciliation.

## 38. Pre-production implementation checklist

- **Purpose:** Event has an approved task and recipient contract.
- **Source inventory:** Source fields, owners, categories, sensitivity, and consent/retention context mapped.
- **Event semantics:** Correct choice of notification, state transfer, command, or CDC.
- **Producer projection:** Never auto-serializes full entities or nested profiles.
- **Field allowlists:** Explicit field sets and unknown-field rules enforced.
- **Keys/headers:** Free of raw PII, auth tokens, and signed URLs.
- **Identifiers:** Opaque refs properly scoped with linkage risks reviewed.
- **Tenant security:** Trusted actor/workload/topic permissions; message body fields never serve as auth.
- **Recipient separation:** Broad status feeds separated from restricted contact workflows.
- **Schemas:** JSON/Avro/Proto/CloudEvents metadata classified and versioned.
- **Schema evolution:** New fields pass classification/approval, not just wire compatibility.
- **Size/cardinality:** Payload budgets and broker/topic quotas enforced.
- **Outboxes:** Minimal JSON, atomic updates, idempotent relays, scheduled cleanup.
- **CDC:** Snapshots, before/after images, and keys projected or strictly isolated.
- **Transport:** Authenticated principals, TLS, topic ACLs, encryption/keys active.
- **Consumers:** Validate origin/schema/version, tenant, lifecycle, and allowed fields.
- **Notifications:** Authorized contact lookups; deduplicated side effects.
- **External webhooks:** Recipient DTOs, auth/signing, redirect/region/retention reviewed.
- **Observability:** Logs, traces, and metrics exclude raw payloads and sensitive headers.
- **DLP:** Scanners deployed as supplementary defense; false negatives and vendor copies tracked.
- **Retries/DLQs:** ACLs, schemas, safe error metadata, retention, and replay gates configured.
- **Compaction:** Tombstones never treated as proof of physical erasure.
- **Deletion:** Tombstones/domain decisions prevent stale rehydration; per-target evidence logged.
- **Corrections:** Retract/replace using authoritative versions.
- **Backups/restores:** Current policies and state reconciled before serving.
- **Test data:** Synthetic fixtures used; production records excluded from CI.
- **Integration tests:** Actual emitted bytes, keys, headers, and recipients verified.
- **Access tests:** Wrong tenants, unapproved consumers, and deprecated topics blocked.
- **Monitoring:** Tracks forbidden fields, schema drift, DLQ exposure, and external copies.
- **Retention:** Main topics, outboxes, retries, archives, search, and projections have lifecycles.
- **Rollback:** Does not fall back to full raw entities outside approved exceptions.
- **Evidence:** PASS/PENDING/UNKNOWN tracked per target; zero raw data in audits.
- **Next review:** Triggered on changes to producers, schemas, purposes, partners, consumers, or classifications.

## 39. Summary

**Event payload minimization** embeds “process only necessary data” directly into API, event, and message contracts. Producers should emit **contract-specific facts or state projections** instead of copying full entities; fields required by specialized consumers must cross **separate trust boundaries and approved purposes**. Payloads encompass **bodies, keys, headers, file pointers, retries/DLQs, trace metadata, and downstream copies**—far more than just the JSON visible in code.

A reliable workflow follows **inventory sources/consumers → confirm purposes/tenants/categories → choose event semantics → build explicit DTOs and field allowlists → verify schemas/keys/headers/actual emitted bytes → enforce broker ACLs, auth, and encryption → govern outboxes/CDC/retries/idempotency → constrain outbound projections → reconcile classifications, retention, deletions/corrections/replays/restores → record per-target evidence**.

A strong outcome delivers **exactly enough facts for authorized consumers to operate accurately without exposing extra data, access, or history**. Minimizing payloads in V2 never proves V1 archives, external copies, or backups are clean; unverified gaps must stay marked **PENDING, PARTIAL, or UNKNOWN** rather than claiming completion just because one schema or producer changed.
