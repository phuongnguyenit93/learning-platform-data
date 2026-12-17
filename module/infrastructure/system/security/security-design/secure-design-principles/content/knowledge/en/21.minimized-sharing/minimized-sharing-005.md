# Limiting Fields in Events

## 1. The Problem: An Event Can Share More Data Than the Publisher Intended

In an *event-driven architecture*, a service publishes events such as `GradePublished`, `StudentEnrolled`, or `CertificateIssued` so other systems know that **an occurrence took place**. Events routinely pass through brokers, consumer groups, retries, dead-letter queues, observability pipelines, long-term archives, and analytics pipelines. Consequently, any field placed inside an event can end up with **far more copies and recipients** than a direct one-to-one API response.

**Minimized sharing** in this lesson means: **include in an event only the fields genuinely required for the contract and purpose of authorized recipients; never dump entire source entities, profiles, or credentials into messages by default**.

Suppose a learning platform emits an event when grades are published:

```json
{
  "event_type": "GradePublished",
  "tenant_id": "school-A",
  "class_id": "class-18",
  "student_id": "student-92",
  "student_email": "learner@example.test",
  "score": 8.5,
  "teacher_notes": "Internal review comment",
  "session_token": "SECRET-DO-NOT-PUBLISH",
  "published_at": "2026-11-28T10:30:00Z"
}
```

If the consumer's goal is solely **refreshing class status listings**, emails, scores, internal notes, and session tokens are all unnecessary. Broadcasting them creates **data-leakage paths**, widens the set of principals able to access information, and complicates revocation/deletion.

A more minimal event for this case might be:

```json
{
  "event_id": "evt-0471",
  "event_type": "GradeBatchPublished",
  "schema_version": 1,
  "occurred_at": "2026-11-28T10:30:00Z",
  "tenant_scope": "school-A",
  "aggregate_id": "grade-batch-18",
  "aggregate_version": 7
}
```

Even this **is not automatically a public event**: tenant ID, aggregate ID, and the fact of publication can be sensitive in some contexts. Include them only when consumers are authorized to know them and need them to process. If a consumer needs detailed data, it must go through an API/datastore enforcing **purpose- and resource-based authorization**, never inferring rights from knowing `aggregate_id`.

> **Core principle:** An event is a **data- and fact-sharing contract**, not an unconditional dump of internal objects. Limit fields at the source rather than hoping consumers ignore extra fields.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why event payloads expand attack surface and propagate data through brokers, replay, DLQs, audits, analytics, and logs.
2. Determine **minimal field sets** based on use cases, consumer groups, and data classification.
3. Distinguish **event business facts**, commands, and data snapshots; avoid turning events into carriers for tokens, private info, or self-declared authority.
4. Design event envelopes, schemas, serializers, and producer allowlists to prevent accidental publication of newly added fields.
5. Assess **tenant boundaries, broker ACLs, service/workload identities, event retention, data residency, encryption, and lifecycles**.
6. Compare full-payload events against **notification/reference + authorized fetch** for reliability, availability, and consistency.
7. Write security objectives, negative tests, schema-evolution tests, and metrics for an architecture before deployment.

This lesson belongs to the **Minimized sharing** chapter in module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`: applying least privilege, secure defaults, defense in depth, and fail-secure error handling; identifying trust boundaries; reducing attack surface; and evaluating architectural decisions.

## 2. Events Are Not Like One-to-One API Responses

An API response typically sends data from a service to **one specific caller** at one point in time. An event can be **retained, replayed, copied, and consumed by many consumers** that do not share the same permissions or needs.

| Characteristic | API response | Broker event |
| --- | --- | --- |
| **Recipients** | Verified caller at request time | One or more subscribed consumers, which may change over time |
| **Usage window** | Primarily at call time, despite caches/logs | Can be replayed days/months later per retention and storage |
| **Copy spread** | Client, proxies, caches, observability | Broker partitions, consumer storage, retries/DLQs, connectors, analytics, backups |
| **Data access control** | Can directly check subject/action/resource | Often controlled at topic/stream/consumer level; lacks built-in per-record authz |
| **Schema changes** | Client/API versioning | One producer can affect many consumers, including unknown or late-added ones |
| **Data revocation** | Limited to caches/clients that received it | Hard to retract all distributed copies |

This does not mean APIs are always safer: they can also leak via caches/logs. The difference with events is that **fan-out, persistence, and replayability** sharply amplify over-sharing risk.

### 2.1. "The Consumer Ignores That Field" Is Not a Security Control

A Notification Worker might read only `email_template` and ignore `national_id` in the same message. Yet the message still sits in the broker, DLQ, and worker logs; any principal with topic read access can inspect the full payload. Ignoring a field in business code **does not prevent access**.

### 2.2. Event Fields Are Part of the Attack Surface

Extra fields increase risks of:

- **Secret exposure:** access tokens, refresh tokens, API keys, signed URLs, private keys, or recovery codes.
- **Private data exposure:** student identifiers, scores, teacher comments, health or payment data depending on domain.
- **Information inference:** certificate issuance status, disciplinary timing, existence of sensitive classes, enrollment counts.
- **Forged authority:** `is_admin=true`, `approved=true` treated by consumers as authoritative commands.
- **Tenant mix-ups:** consumer processes another tenant's records due to shared topics or missing scope.
- **Error propagation:** oversized messages with unbounded structures crashing consumers or inflating storage costs.

Trimming fields at the source is generally **far more effective than patching every receiver** after sensitive data has spread.

## 3. Identifying the Event You Actually Want to Announce

Before writing a schema, complete this sentence:

> "When event X occurs, consumer Y needs to know **what** to perform task Z, and is caller/workload Y **authorized** to know that information?"

For example, when grades are published, use cases differ:

| Consumer | Purpose | Sufficient data | Should not be stuffed into shared event |
| --- | --- | --- | --- |
| **Learning Dashboard** | Update grade-sheet status | Batch ID, tenant scope, version, change type | Individual student scores, teacher comments |
| **Notification Service** | Send "grades available" alert | Batch/job ID, notification type, version; fetch recipients via authorized API | Full class email list or access tokens |
| **Reporting Worker** | Run report for approved job | Job/aggregate ID, revision, and minimal context | Full report/PII when pullable with authorization |
| **Audit Service** | Record reconcilable business event | Event ID, authorized actor/service ID, action, resource, outcome | Sensitive raw payloads, tokens, or full scores |
| **Analytics Pipeline** | Count published batches | Event type, tenant/group if granted, coarsened timestamp where suitable | Student roster or submission content |

**One shared event serving all consumers** easily balloons to hold "every field for everyone's convenience." When needs differ in sensitivity, consider **separate contracts, separate topics/streams per audience, or reference + authorized fetch**.

### 3.1. Not Every Event Must Carry Only an ID

Some systems require events to be **immutable facts** carrying enough data to build projections or reconcile history independently of the source service. That may require an **intentionally selected** data snapshot rather than referencing live mutable state.

For example, an accounting system needs transaction amount, currency, immutable transaction identifier, and business timestamp to post accurate ledger entries. Still, **that need does not justify broadcasting the entire customer profile**. The field set should be the minimum needed to reconstruct the committed business fact for that exact audience.

### 3.2. Do Not Confuse "Minimized" with "Empty"

An event lacking enough fields to distinguish change types, versions, or correlation can force consumers into excessive API calls or wrong state guesses. The goal is **minimal yet sufficient** for the contract—not stripping fields until correctness breaks.

## 4. Classifying Fields Before Deciding to Publish

Never judge field sensitivity by name alone. `student_id`, `tenant_id`, `record_count`, or even timestamps can become sensitive when combined with other data.

| Category | Examples | Default decision when designing events |
| --- | --- | --- |
| **Secrets / credentials** | Passwords, bearer tokens, refresh tokens, API keys, private keys, OTPs, privileged signed URLs | **Never publish**; use dedicated authorization/secret channels |
| **Contextually sensitive personal data** | Individual grades, submissions, national IDs, private comments | Keep out of broad topics; share only with explicit purpose, audience, and controls |
| **Standard PII** | Emails, phone numbers, full names, addresses | Consider reference + fetch, surrogate identifiers, and consumer scope |
| **Linkage / internal identifiers** | User ID, tenant ID, class ID, order ID | Include only if needed; can enable correlation or personal inference |
| **Business metadata** | Event type, aggregate version, status transition | Usually needed, yet still classify by context |
| **Technical metadata** | Event ID, schema version, timestamp, trace/correlation ID | Keep minimal; never embed tokens, emails, or sensitive query strings in IDs |
| **Aggregated data** | Classes published per day | Less sensitive generally, though tiny groups and auxiliary context can still leak |
| **Public data** | Approved public course titles | Can be shared more broadly if genuinely public under current policy |

### 4.1. Field-Level Threat Modeling

For each candidate field, ask:

1. Who **generates** the field and can it be spoofed?
2. Is it a **business fact** or **authorization proof**?
3. Which consumer needs it, and for which action?
4. Can the field reveal **identity, relationships, state, or the existence of an entity**?
5. Can knowing the value serve as a **bearer capability** or lead to unauthorized access?
6. If the message is replayed or sits in a DLQ for 90 days, does the data still comply with retention policy?
7. If a new consumer subscribes later, does reading this field widen access improperly?

Never label an entire event `public` simply because its field names look like metadata.

### 4.2. Never Treat Plain Hashing as Default "PII Removal"

Hashing emails or student IDs with ordinary algorithms can still allow dictionary lookups over small domains, cross-event record linkage, or re-identification with auxiliary data. **Pseudonymization** reduces direct identifiability under certain conditions; it is not full anonymization.

When using tokens or opaque IDs, assess where reverse-mapping exists, who holds the mapping table, retention, and permissions; never treat unguessable IDs as a license to read resources.

## 5. Event Envelopes: Necessary Metadata, Not Broad Authority

An envelope frames the event. Good envelope design aids routing, tracing, and idempotency without broadcasting excessive context.

```json
{
  "event_id": "evt-000083",
  "event_type": "GradeBatchPublished",
  "schema_version": 1,
  "occurred_at": "2026-11-28T10:30:00Z",
  "producer": "grade-service",
  "tenant_scope": "school-A",
  "aggregate_id": "batch-18",
  "aggregate_version": 7
}
```

This is an illustrative example, **not a mandatory schema for every platform**. Some consumers should not see `tenant_scope`; in that case split topics/audiences or use non-disclosing handles per the threat model.

### 5.1. Distinguishing Envelope Fields

- **`event_id`:** for identification/deduplication and reconciliation; never a credential.
- **`event_type`:** denotes a fact that occurred; never label an incomplete command as a fact.
- **`schema_version`:** helps consumers parse the contract; does not prove trustworthiness.
- **`occurred_at`:** business timestamp; distinguish from `published_at` and `processed_at` when needed.
- **`producer`:** operational origin label; verify producer identity at transport/broker level, never trust self-declared strings.
- **`tenant_scope`:** routing/authorization context metadata where suitable; never treat it as caller-verified authorization proof.
- **`aggregate_id/version`:** lets consumers identify the fact/version; not permission to read the whole aggregate.

### 5.2. Correlation IDs Must Not Leak User Data

Use random IDs or controlled identifiers; never concatenate `email`, tokens, query URLs, phone numbers, or student answers into correlation IDs. IDs get copied widely into logs and metrics across services.

### 5.3. Never Grant Authority via Metadata

An `approved=true`, `role=admin`, or `producer=trusted-app` field in an event **is merely data** until bound to authoritative proof and emission channels. Consumers must never treat such fields as active policy decisions.

## 6. Event Business Facts vs. Commands and Snapshots

Three message types are easily conflated:

| Type | Meaning | Example | Risk if designed poorly |
| --- | --- | --- | --- |
| **Event** | A committed/occurred fact | `GradeBatchPublished` | Emitting `PublishGradeRequested` as "published" before DB commit |
| **Command** | Requests an actor/service to act | `PublishApprovedBatch(job_id)` | Caller sends `approved=true` as authority |
| **Snapshot / data transfer** | Data representation for sync/recovery | `GradeProjectionSnapshot` | Copying entire entities/PII onto shared topics |

An event should describe **what happened**; a command must authenticate the principal and check requested permissions; a data-bearing snapshot must enforce appropriate audience, authorization, retention, and integrity policies.

### 6.1. Anti-Pattern: Event Carrying Both Profile and Instructions

```json
{
  "type": "StudentProfileChanged",
  "student": {
    "id": "student-92",
    "name": "Example Learner",
    "email": "learner@example.test",
    "grades": [8.5, 9.0],
    "private_notes": "Internal-only text"
  },
  "should_notify": true,
  "send_to": "arbitrary@example.test",
  "admin_override": true
}
```

This mixes personal data, internal state, and email-sending instructions. A poorly checking consumer might treat `send_to` and `admin_override` as commands, while the producer or publisher could be compromised.

### 6.2. Clearer Design Direction

```text
Business event:
  StudentProfileChanged(student_ref, version, changed_fields_category)

Separate authorized notification job:
  NotificationJob(job_id, template_id, recipient_scope, expiry)

Recipient resolution:
  service with approved access fetches current contact data
  and applies consent/preferences as required by business policy.
```

You do not need to put every recipient's email into public/broad events for Notification Service to work. However, if a workflow requires **an immutable historical record of the recipient at send time**, store it in an appropriately permissioned vault/job rather than inferring from later live state.

## 7. Producer Field Allowlists: Never Serialize Raw Entities

The strongest safeguard against excess fields is an **explicit projection function at the event emitter**, selecting only contracted attributes.

### 7.1. Anti-Pattern: `asdict` or ORM Auto-Serialization

```python
# RISKY Pseudocode: do not use in production.
def on_grade_batch_published(batch):
    message = vars(batch)       # Or model.__dict__, asdict, to_json().
    broker.publish("grades.events", message)
```

Initially `batch` might contain only ID, status, and timestamp. After one migration, the model gains `student_scores`, `reviewer_comments`, or `internal_secret`. The event **silently leaks new fields** when the serializer dumps the whole entity.

### 7.2. Projection Allowlist

```python
# Pseudocode: explicit per-field mapping, never dumping raw DB models.
def to_grade_batch_published_event(batch):
    return {
        "event_id": new_event_id(),
        "event_type": "GradeBatchPublished",
        "schema_version": 1,
        "occurred_at": batch.published_at_iso,
        "tenant_scope": batch.tenant_id,
        "aggregate_id": batch.publication_reference,
        "aggregate_version": batch.version,
    }

def publish_after_commit(batch):
    event = to_grade_batch_published_event(batch)
    validate_against_producer_schema(event)
    broker.publish(authorized_topic_for(batch.tenant_id), event)
```

**Important:** a real implementation must ensure the event describes only a **committed** publication; `publish_after_commit` is an illustrative name and does not solve dual-write failures by itself. Transactions/outbox are covered below.

### 7.3. Using Dedicated DTO Objects

You can declare an immutable `GradeBatchPublishedV1` with fixed fields, keeping its constructor inside the producer module and having the serializer inspect only those fields. This aids reviews and prevents accidental schema drift.

Even so, if an untrusted actor can deserialize JSON directly into `TrustedEvent`, the class name provides no security guarantee. **Producer authentication, runtime policy, broker ACLs, and consumer validation** remain mandatory.

### 7.4. Never Allow Arbitrary Fields via `metadata`

A `metadata: dict<string, any>`, `context`, `extra`, or `payload_raw` field easily becomes a backdoor for PII/secrets:

```json
{
  "event_type": "GradeBatchPublished",
  "aggregate_id": "batch-18",
  "metadata": {
    "debug_dump": "...full SQL row...",
    "access_token": "...",
    "private_notes": "..."
  }
}
```

If metadata extensions are needed, define an **allowlist of fields, types, sizes, purposes, and sensitivity levels** rather than permitting arbitrary strings/maps.

## 8. Schema Contracts: Bounding Shape and Version Compatibility

A schema helps producers and consumers agree on payloads, catch out-of-contract fields, and prevent incompatible changes.

### 8.1. Illustrative JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "GradeBatchPublishedV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "event_id",
    "event_type",
    "schema_version",
    "occurred_at",
    "tenant_scope",
    "aggregate_id",
    "aggregate_version"
  ],
  "properties": {
    "event_id": { "type": "string", "minLength": 1, "maxLength": 80 },
    "event_type": { "const": "GradeBatchPublished" },
    "schema_version": { "const": 1 },
    "occurred_at": { "type": "string", "format": "date-time" },
    "tenant_scope": { "type": "string", "minLength": 1, "maxLength": 80 },
    "aggregate_id": { "type": "string", "minLength": 1, "maxLength": 128 },
    "aggregate_version": { "type": "integer", "minimum": 1 }
  }
}
```

**Schema validation does not guarantee security by itself.** It checks shape/types according to the actual validator; valid fields can still hold a wrong-tenant ID, unauthoritative content, or an abusable handle. `format: date-time` also depends on whether the validator enforces format checks. Distinguish contract validation from **authentication, authorization, semantics, and classification**.

### 8.2. How Does `additionalProperties: false` Help?

If a producer tries emitting `student_email`, `access_token`, or `debug_context` outside the schema, an emission-path validator can block it before it reaches the broker. This holds only if **that exact serializer/validator runs at every producer**, with no escape hatch pushing raw messages onto the topic.

### 8.3. Avro, Protobuf, and Schema Registries

Systems may use Avro/Protobuf with a schema registry instead of JSON Schema. Schema registries help enforce compatibility, yet **a schema registry does not decide which fields ought to be shared**. A valid schema carrying full PII is still an over-sharing design.

### 8.4. Backward Compatibility Is Not Privacy Compatibility

Adding a new field may **not break older consumers** technically, while still expanding data distributed to existing consumers. Every schema change requires **data classification and audience review**, even when technically labeled compatible.

## 9. Consumer Need-to-Know: A Shared Topic Is Not a License to Read Everything

Brokers typically enforce permissions at the **topic, group, stream, queue, or principal** level, rather than field-level policies by default. If a topic carries sensitive multi-tenant data, any consumer permitted to subscribe can view **every message delivered to it**, unless a separate trusted authorization/filtering mechanism exists.

### 9.1. Event Read Permission Matrix

| Principal | Permitted topic or source | Needed data | Unneeded permissions |
| --- | --- | --- | --- |
| `learning-dashboard-prod` | Granted batch status events | Batch ref, version, status fact | Individual scores and contact details |
| `notification-prod` | Authorized notification jobs | Job ref, template ref, recipient scope | Full student profiles inside shared events |
| `reporting-prod` | Approved work/report events | Job ref, scoped data fetch | Read access to all other private topics |
| `security-audit-prod` | Dedicated audit events | Action/resource/outcome, allowed identity | Raw secrets/credentials and unneeded PII payloads |
| `analytics-prod` | Authorized stats topic/stream | Allowed metadata or aggregates | Raw student grades when task is only counting |
| `preview-worker-prod` | File preview jobs | Preview job ref | Grade-publishing topics or KMS signing keys |

Broker **least privilege** is necessary yet insufficient: if all consumers share a topic whose payloads hold sensitive fields, topic subscription exposes fields outside individual use cases. Either shrink the payload or split by **audience/data classification**.

### 9.2. When to Split Topics?

Splitting topics/streams makes sense when:

- Consumers have **clearly distinct data scopes or purposes**.
- One event subset carries PII/secrets approved for only a few principals.
- Tenants/customer groups require separate isolation, retention, or regions.
- Workloads processing untrusted inputs must not touch sensitive messages.
- Independent auditing and revocation per stream are required.

Still, **splitting topics does not secure anything automatically** if producers emit wrong fields, ACLs are broad, bridges/connectors mirror all topics, or services share a `broker-admin` credential.

### 9.3. Inspect Bridges and Connectors

Kafka Connect, ETL, CDC, mirror replication, webhook delivery, serverless triggers, or monitoring agents may act as consumers **omitted from business diagrams**. Include them when determining "who can read the event."

## 10. Tenant Isolation: Bound Fields and Bound Recipients Together

An event containing `tenant_scope=school-A` published to a topic readable by all tenants is **not isolated merely by its tenant label**. Likewise, consumer A receiving B's event and "filtering in code" may fail security requirements because B's message already entered A's process.

### 10.1. Three Separation Layers

1. **Routing / broker authorization:** which principals may publish/subscribe to defined topics or partitions?
2. **Business / tenant authorization:** for which tenants/resources may a producer emit events, and which actions/resources may a consumer process?
3. **Data minimization:** which fields are allowed in messages reaching that recipient scope?

To ensure one tenant **never sees another tenant's payload**, checking `if event.tenant_id != my_tenant: ignore` after receipt is insufficient. Separate topics, namespaces, keying, bridge filtering, or dedicated delivery **with verifiable enforcement boundaries** may be needed depending on platform and threat model.

### 10.2. Broker ACLs Do Not Replace Resource Authorization

A consumer may be authorized to read `GradeBatchPublished` events without being authorized to call the grade-sheet download API. When fetching details, the backend must verify permissions by **consumer identity, action, resource/tenant, and state**. Event IDs or aggregate IDs grant no authority.

### 10.3. Wrong Tenant from Untrusted Input

If an API accepts a user-supplied `tenant_id` and the producer copies it straight into the event, missing validation can produce **forged events attributed to another tenant**. Tenant/resource scope must come from verified identity and authoritative business records; the producer must bind it to the real aggregate.

## 11. The "Notification + Authorized Fetch" Pattern

One way to minimize fields is emitting a **short notification** containing only event type, reference, and version; consumers needing more details call the data-owning service through an authorized API.

```mermaid
sequenceDiagram
    participant P as Grade Service
    participant B as Broker
    participant C as Authorized Consumer
    participant A as Grade API / PEP
    participant D as Grade Store

    P->>D: Commit publication
    P->>B: GradeBatchPublished(ref, version)
    B->>C: Minimal event
    C->>A: Fetch permitted details by ref
    A->>A: Verify workload + action + tenant scope
    A->>D: Query only allowed resource/fields
    D-->>A: Authorized projection
    A-->>C: Minimal data needed for this use case
```

### 11.1. Benefits

- Events do not carry emails/scores/comments to every subscriber.
- The data service can verify permissions **when the consumer actually needs the data**.
- Can serve **per-consumer projections** rather than one shared full entity.
- Internal field changes do not leak onto the broker automatically.
- Easier to separate fact-event retention from sensitive-data retention.

### 11.2. Limitations and Trade-Offs

- Adds API calls, latency, complexity, and availability dependency on the source service.
- Data at fetch time may have changed since event emission, creating a **consistency gap**.
- A consumer lacking fetch privileges may require changing the delegation model or use-case contract.
- Event IDs/references can still be sensitive metadata.
- Embedding **long-lived privileged pre-signed URLs** in events exposes replayable bearer rights and defeats minimization.

### 11.3. Handling Consistency Properly

If a consumer must process **the exact snapshot at emission time**, the API can support versioned queries or retain a permissioned **versioned projection**. Never let a consumer silently fetch the latest record and treat it as the content of an older event.

For facts not requiring point-in-time snapshots (such as refreshing a dashboard), simply knowing "batch changed, load current state" may be acceptable per contract. Document the semantics so consumers do not misinterpret them.

### 11.4. A Reference Is Not a Capability

`aggregate_id`, `job_id`, and `student_id` are merely identifiers unless explicitly designed as protected capabilities. Knowing them **must not automatically authorize** reading the underlying data; data endpoints must still verify AuthN/AuthZ.

## 12. When Payloads Are Needed: Minimize by Purpose and Audience

Reference-only does not fit every case. A source service may be decommissioned, the data API may not guarantee history retention, or a consumer may need exact data to execute within an independent bounded context.

### 12.1. A Way to Evaluate Fields

For a field `f`, write down:

```text
Purpose:
  Which consumer uses f to make which decision?
Authority:
  Is the consumer authorized to know and process f?
Necessity:
  Can the goal be achieved safely without f?
Time:
  How long must f be retained and could it go stale?
Alternatives:
  Can f be replaced by a category, opaque reference, aggregate,
  projection, or authorized fetch?
Impact:
  If the broker/topic/DLQ is read without authorization, what damage does f cause?
```

If you cannot justify *necessity* or *authority*, leave the field out of the event until a clear requirement exists.

### 12.2. Justified Retention of a Sensitive Field

An accounting event might need **transaction amount and currency** as an immutable fact for an authorized ledger; sending only a reference may fail if the source changes or purges history. In that case, use a **dedicated topic for accounting**, narrow broker/consumer ACLs, appropriate retention, and encryption—never broadcast the same payload to Notification Service or general analytics.

### 12.3. Separating Public and Restricted Event Contracts

```text
Public/domain-status event:
  GradeBatchPublishedV1(batch_ref, version, occurred_at)

Restricted accounting/official record:
  AuthorizedGradeReportSnapshotV1(
    job_ref, approved_scope, required_fields, immutable_version
  )

Different audience, different ACL, different retention—
never one "full_entity" message expecting consumers to drop fields.
```

The word "public" here refers only to **broad within-domain sharing**, not exposing to the Internet. Use formal organizational classifications like `general-internal`, `restricted`, and `tenant-private` where defined.

## 13. Never Emit Bearer Tokens, Secrets, or Temporary Credentials in Events

Some values are especially dangerous because any holder can **act immediately without further checks**, such as access tokens, API keys, reset links, or signed download URLs.

### 13.1. Dangerous Example

```json
{
  "event_type": "DocumentUploaded",
  "document_id": "doc-12",
  "download_url": "https://files.example.test/download?signature=SECRET",
  "authorization_header": "Bearer SECRET"
}
```

If the event is retained for 30 days or an unneeded consumer reads the topic, the token/signed URL can be harvested and replayed until expiration or revocation (if supported).

### 13.2. Alternative Design

- Emit `document_ref`/job reference instead of privileged URLs.
- Consumers authenticate with **workload identities** and job/resource authorization.
- At download time, the service issues a **short-lived, narrowly scoped download capability** directly to the verified principal.
- If credential delivery is unavoidable, use a dedicated secret-delivery mechanism rather than mixing it into broad fan-out events.
- Never log tokens on message errors; apply redaction across producer/broker/consumer/DLQ as appropriate.

**Encryption at rest does not render tokens harmless** if an authorized consumer decrypts the entire payload and logs it elsewhere.

## 14. Field-Level Encryption, Pseudonymization, and Their Limits

Some architectures encrypt sensitive fields individually inside messages. This can **narrow the set of principals able to decrypt content**, provided you understand its limits.

| Control | Helps with | Does not solve alone |
| --- | --- | --- |
| Broker/client TLS | Protects traffic per config and peer trust | Authorized topic consumers see plaintext after decryption |
| Encryption at rest | Mitigates raw storage media/snapshot exposure | Broker admins / valid consumers can still view payloads |
| Field-level encryption | Only key holders decrypt that field | Metadata, routing, size/timing still leak; needs key management & contracts |
| Opaque / pseudonymous IDs | Reduces direct exposure of names/emails | May still be linkable/re-identifiable via mappings or auxiliary data |
| Masking / redaction | Reduces data shown to a given audience | Does not erase previously emitted copies; bad redaction leaks |
| Retention controls | Bounds how long data stays in broker/DLQ | Does not retract copies already persisted by consumers |

### 14.1. Never Use Encryption to Justify Excess Transmission

If Notification Worker does not need `student_score`, it is better **not to send the score** at all. Encrypting the score inside a broad event complicates schemas, retention, and key lifecycles, and risks misconfigured decryption elsewhere.

### 14.2. Never Grant Global Decryption Rights to All Workloads

Field-level encryption works only if keys/grants align strictly with **purpose, tenant, consumer group, or data classification** per risk. A shared `platform-decrypt-all` role collapses boundaries. Evaluate rotation, revocation, backups, and who can modify key policies.

## 15. Transactional Outbox: Preventing Leaks Even Before the Broker

In many systems, events are emitted when entities change. Writing to the DB and publishing directly can cause **dual-write inconsistency**: DB commits without the event being published, or the event publishes before DB rollback.

**Transactional outbox** writes the event in the same database transaction as the business state change. However, the outbox is **a datastore**; writing entire entities into the outbox copies sensitive payloads **even before the broker**.

### 15.1. Conceptual Recommended Flow

```mermaid
flowchart LR
    CMD["Authorized domain command"]
    TX["DB transaction"]
    STATE[("Business state")]
    OUT[("Minimal outbox event")]
    RELAY["Outbox relay"]
    BROKER[("Restricted broker topic")]
    C1["Dashboard consumer"]
    C2["Notification consumer"]

    CMD --> TX
    TX --> STATE
    TX --> OUT
    OUT --> RELAY --> BROKER
    BROKER --> C1
    BROKER --> C2
```

### 15.2. Pseudocode

```python
# Pseudocode: domain command must enforce authorization before writing.
def publish_grade_batch(actor, batch_id, expected_version):
    with db.transaction() as tx:
        batch = tx.load_authoritative_batch(batch_id)
        require_publish_permission(actor, batch)
        require_approval_matches_revision(batch, expected_version)

        if not tx.publish_if_version(batch_id, expected_version):
            raise Conflict()

        event = grade_published_projection(
            batch_id=batch.id,
            tenant=batch.tenant_id,
            committed_version=expected_version + 1,
            occurred_at=server_time(),
        )
        validate_schema_and_classification(event)
        tx.insert_outbox(event)

    return {"status": "committed"}
```

Producers must never do `tx.insert_outbox(vars(batch))`. The relay must read the exact outbox record, preserve event ID/ordering/version per contract, and publish to a properly ACL'd topic. Outbox relays may emit duplicates on failures, so consumers need idempotency/deduplication.

### 15.3. Distinguishing Commit Time from Publish Time

- **Business commit:** data changed and outbox record written atomically inside one transaction.
- **Broker publish:** relay sends to broker later; may retry or lag.
- **Consumer processing:** another point in time; may repeat or fail.
- **Downstream side effects:** may require separate transactions/idempotency, not conflated with publishing.

`GradeBatchPublished` must reflect only a committed fact under system semantics; never turn `RequestPublish` into a success event before the transaction completes.

### 15.4. Outboxes Also Need Retention

Keep outbox records minimal, with dedicated read/delete permissions, cleanup windows, audits, and backup policies. If historical trails are required, avoid storing full sensitive payload copies across multiple unnecessary layers.

## 16. Retries, DLQ, Replay, and Backups: Commonly Forgotten Copies

An event traverses many paths **outside the happy path**:

```mermaid
flowchart TD
    P["Producer"]
    B[("Broker topic")]
    C["Consumer"]
    DLQ[("Dead-letter topic")]
    LOG[("Error logs / traces")]
    ARC[("Archive / backup")]
    ETL["ETL / connector"]

    P --> B --> C
    C -->|"Processing failed"| DLQ
    C -.-> LOG
    B --> ARC
    B --> ETL
    DLQ -.-> LOG
```

Every arrow is a **data-sharing point**. Minimizing payloads at the source reduces risk across all paths, yet each destination still needs bounded permissions and retention.

### 16.1. A Dead-Letter Queue Is Not a "Non-Sensitive Trash Bin"

DLQs can hold **entire failed messages**, stack traces, and failure metadata. If DLQ read permissions are broader than the source topic, sensitive data leaks whenever a consumer fails. You must:

- Make DLQ ACLs at least as strict as payload sensitivity demands.
- Never log full messages or secret-containing exceptions during retries.
- Bound retention and govern inspection/re-drive procedures.
- On re-drive, re-verify identity, schema, and state/permissions per semantics; never treat "once valid" as permanent authority.

### 16.2. Replay Can Expose Out-of-Window Data

A new consumer granted broker history access can read events emitted before it was authorized. Define **replay boundaries** and approve historical access for that audience, not merely current events.

Reference-only topics reduce long-term sensitive content, yet can still reveal event history, resource links, or activity patterns.

### 16.3. Backups, Mirrors, and Consumer-Owned Copies

Broker retention does not delete data from object storage, data lakes, analytics, consumer DBs, mirror clusters, or backups. When policy requires reducing/deleting data, inventory **every receiving system**, its lifecycle contracts, and its operational permissions.

Never claim "deleting the topic made the data disappear" when connectors or consumers already copied it.

## 17. Data Lifecycle: Updating, Deleting, and Revoking Over Immutable Events

Event logs are commonly treated as **append-only** to support replay and history. This can conflict with limits on personal-data retention or deletion when purpose expires.

### 17.1. Designing Lifecycles Up Front

For each event type, decide:

1. **Retention:** how long does the broker keep it? How long for DLQ, outbox, logs, archive?
2. **Purpose:** what tasks use the data; may analytics/ML reuse it?
3. **Deletion strategy:** can sensitive data live outside events and be deleted/updated at the source?
4. **Consumer obligations:** which fields may consumers copy, where may they store them, and for how long?
5. **Replay:** do old events remain meaningful once primary data is deleted or altered?
6. **Recovery:** under what policy are copies/backups managed and restored?
7. **Verification:** can you verify sensitive data no longer appears in new DLQs/logs/connectors?

### 17.2. Immutable Events Do Not Mean Keeping PII Forever

A design carrying only **references and minimal facts** reduces privacy complexity compared to events holding entire dossiers. When business rules require preserving sensitive facts, enforce explicit access/retention controls and copy governance rather than hiding data existence.

### 17.3. Data Deletion and Tombstones

A `StudentRecordDeleted` event can instruct downstreams to delete derived data. Yet **emitting a deletion event does not automatically erase all copies**: consumers may be offline, topics have varying retention, DLQs hold old messages, or analytics stores separate tables. You need reconciliation, retries, outcome tracking, and clear deletion semantics.

Avoid putting the very data requested for deletion inside the `Deleted` event.

## 18. Schema Evolution Must Not Accidentally Widen Sharing

A tiny change to an internal model can become a major incident if the event serializer dumps every field. Even with well-managed schemas, event changes require **audience and data review**.

### 18.1. A Dangerous Change

Before:

```json
{
  "event_type": "StudentEnrolled",
  "student_ref": "ref-12",
  "course_ref": "course-8"
}
```

After:

```json
{
  "event_type": "StudentEnrolled",
  "student_ref": "ref-12",
  "course_ref": "course-8",
  "email": "learner@example.test",
  "date_of_birth": "2008-01-01",
  "private_support_notes": "restricted"
}
```

The change may be **backward-compatible** for consumer parsers that ignore unknown fields, yet **privacy-incompatible**: every principal reading the topic now receives unapproved data.

### 18.2. Event Schema Governance Rules

- Every new field requires a **business owner, consumer justification, classification, and retention**.
- Check producer sample payloads to verify no fields sit outside the allowlist.
- Review changes to audience/topic ACLs and connectors.
- When adding sensitive fields, consider a **dedicated new event type/topic** instead of widening a broad event.
- Maintain versioning and compatibility tests, separating **technical compatibility** from **security approval**.
- Never add `extra: any` merely to bypass schema review.
- Verify whether legacy consumers log raw payloads when encountering new fields.

### 18.3. Distinguishing Removed Schema Fields from Stored Historical Data

Removing a field in a new version does not erase older events in the broker/archive. When fixing a leak, **inventory and remediate existing stored copies** per policy rather than only deploying the fixed serializer.

## 19. Observability: Do Not "Redact" at the Producer Only to Reconstruct Data in Logs

A minimal message can still be logged verbatim into a broadly accessible sink. Conversely, a sensitive message sent to an authorized consumer can leak if debug logging, tracing, or error handling persists the payload.

### 19.1. Good Logging Example

```json
{
  "event_id": "evt-000083",
  "event_type": "GradeBatchPublished",
  "consumer": "dashboard-projection",
  "processing_result": "SUCCESS",
  "duration_ms": 24
}
```

Where tenant tracking is needed, use approved references and protect log read permissions accordingly. Never log raw scores, PII, or tokens just for "easier debugging." In metrics, avoid putting `student_id`, email, or high-cardinality IDs in labels unnecessarily, as that both leaks data and inflates observability costs.

### 19.2. Failure Logging

Avoid:

```python
# Dangerous pseudocode: exception handler dumps entire payload.
except Exception:
    logger.error("Cannot process event: %s", json.dumps(event))
    raise
```

Instead, log `event_id`, error category, location, correlation, and safely classified fields. For rare investigations requiring raw payloads, use a separate restricted-access/short-retention procedure rather than logging all messages by default.

### 19.3. Audits vs. Raw Telemetry

Audits may require actor, action, resource, decision, and outcome; they rarely need every business field. Design an **intentional audit schema** rather than treating raw events as audit records. When the actor is a user and the executor is a workload, link them cleanly without stuffing access tokens into messages.

## 20. Case Study: `GradeBatchPublished` Event in a Learning Platform

Suppose the platform serves Schools A and B with services:

- `Grade Service` manages grades and publishes grade sheets.
- `Learning Dashboard` displays status.
- `Notification Service` notifies learners.
- `Reporting Worker` exports approved reports.
- `Analytics` tracks publication statistics.
- Broker, outbox, DLQ, logs/traces, and archives.

### 20.1. Initial Design

The producer calls `broker.publish("all-events", grade_batch.to_json())`. `grade_batch` includes tenant ID, student roster, individual scores, emails, internal notes, reviewer details, and a `download_link` with a signed token. Consumers needing none of those fields still subscribe to the shared topic; the retry logger prints full JSON on errors.

Furthermore, the producer accepts `tenant_id` from the request body, queues publication before DB commit, and workers trust `approved=true` carried inside the message.

**Risks span data sharing, authorization, and event truthfulness:**

- Multiple consumers/connectors view unneeded PII.
- Signed URLs can be replayed from broker/logs.
- Tenant scope can be spoofed via request body.
- `Published` events can appear even when the business transaction rolls back.
- Messages carrying approval flags can be abused as authority by consumers.
- DLQs/archives retain data longer than the primary DB.
- Internal model changes inadvertently leak new fields into events.

### 20.2. Security Objectives

> **OBJ-EVT-01 – Payload minimization:** `GradeBatchPublishedV1` on the status topic contains only event metadata and approved batch reference/version; no grades, emails, comments, access tokens, or signed download capabilities.

> **OBJ-EVT-02 – Audience and tenant boundary:** Only authorized producers and consumers may publish/subscribe to the topic; no path delivers another tenant's payload against policy. Knowing a batch ref grants no right to read grade details.

> **OBJ-EVT-03 – Truthfulness:** `GradeBatchPublished` represents only committed state; event ID/version support deduplication and never turn messages into approvals.

> **OBJ-EVT-04 – Lifecycle:** Outbox, broker, DLQ, audits, connectors, and archives retain data per defined classification/lifetimes; no unneeded raw PII stored.

> **OBJ-EVT-05 – Failure security:** When schema validation, tenant authorization, or broker policy cannot be verified, producers/consumers never emit or execute unauthorized effects.

### 20.3. Proposed Design

```mermaid
flowchart TB
    TEACH["Authorized teacher"]
    GRADE["Grade Service: domain + PEP"]
    DB[("Grade DB")]
    OUT[("Minimal transactional outbox")]
    B[("Status event topic")]
    DASH["Dashboard"]
    NOTI["Notification Worker"]
    REPORT["Restricted Report API"]
    DATA[("Scoped grade details")]
    AUD[("Audit / schema checks")]

    TEACH --> GRADE
    GRADE -->|"Commit approved publication"| DB
    GRADE --> OUT
    OUT --> B
    B --> DASH
    B --> NOTI
    NOTI -->|"Authorized recipient resolution"| REPORT
    REPORT -->|"Business authorization"| DATA
    GRADE -.-> AUD
    NOTI -.-> AUD
```

Each component has clear duties:

1. Grade Service verifies actor, tenant, class, approval, and revision before commit.
2. Outbox stores **minimal event projections** in the same transaction as publication state.
3. Relay emits to the right topic, authenticates as producer, and enforces schema allowlists.
4. Dashboard updates status by batch ref/version.
5. Notification Worker verifies its task and retrieves recipient lists via an authorized API/Job Store rather than receiving bulk emails.
6. Reporting receives only scoped/approved jobs; never reads the entire DB just because it saw an event.
7. Logs and DLQs never re-record raw PII or tokens.
8. All consumers enforce retries/idempotency, audits, and retention per requirements.

### 20.4. Event Contract

```json
{
  "event_id": "evt-000083",
  "event_type": "GradeBatchPublished",
  "schema_version": 1,
  "occurred_at": "2026-11-28T10:30:00Z",
  "tenant_scope": "school-A",
  "aggregate_id": "batch-18",
  "aggregate_version": 7
}
```

This event fits the **assumption** that status consumers are permitted to know `tenant_scope`, batch ref, and publication time. If even that information must not be shared with a specific consumer, trim further or split audiences.

### 20.5. Distinguishing ID Semantics

- `event_id` supports deduplication, not bearer permission.
- `aggregate_id` is a reference, not proof of grade-read access.
- `tenant_scope` indicates routing/context scope, not a verified JWT claim.
- `aggregate_version` helps consumers avoid overwriting newer state with stale events, per projection strategy.
- `schema_version` guides payload parsing, not sender authentication.

## 21. Test Matrix for Limiting Event Fields

Test suites must inspect **actual emitted payloads and persisted copies**, not merely business API responses. Use synthetic data in controlled environments.

| ID | Scenario | Required evidence |
| --- | --- | --- |
| `MSH-01` | Producer emits publish event per contract | Only allowlisted fields, all required fields present |
| `MSH-02` | Internal model adds `student_email` | Email does not appear automatically in event projection |
| `MSH-03` | Model adds `reviewer_private_note` | No sensitive field in message/outbox |
| `MSH-04` | Code attempts to publish `access_token` | Schema/security guard rejects or blocks safely before emission |
| `MSH-05` | Unauthorized `metadata.debug_dump` added | Producer emits no arbitrary extra payload |
| `MSH-06` | Status consumer receives valid event | Functions using only reference/version |
| `MSH-07` | Consumer unauthorized for scores | Never receives scores via topic, DLQ, logs, or projections |
| `MSH-08` | New consumer added to broad status topic | Subscription access and data reviewed prior to grant |
| `MSH-09` | Tenant A passes B's ID/tenant to publish API | No unauthorized B-scoped event created |
| `MSH-10` | Tenant A consumer tries reading B's topic/event | Broker/delivery boundary blocks cross-scope payloads per design |
| `MSH-11` | Consumer knows B's aggregate ref and calls Grade API | Resource/tenant authz denies B's data |
| `MSH-12` | Publisher identity unauthorized for status topic | Broker ACL denies |
| `MSH-13` | Unauthorized workload subscribes to topic | Broker ACL denies |
| `MSH-14` | Publish attempted then DB transaction rolls back | No out-of-state `Published` fact emitted |
| `MSH-15` | Outbox relay retries due to lost ack | May redeliver; consumer deduplicates properly by event ID/version |
| `MSH-16` | Out-of-order version messages received | Projection never overwrites newer state with stale state against contract |
| `MSH-17` | Consumer fails and message goes to DLQ | DLQ enforces ACL/retention; adds no raw sensitive dump |
| `MSH-18` | Consumer exception handler triggers | Logs hold no tokens, emails, or sensitive raw events |
| `MSH-19` | Field removed in new schema version | New events omit field; historical events handled per policy |
| `MSH-20` | Technically valid but sensitive new field added | Security review blocks assuming backward-compatible means sharable |
| `MSH-21` | Connector/ETL added as consumer | Audience/ACL/data-classification reviewed with least privilege |
| `MSH-22` | Historical replay for new consumer | Consumer cannot view data beyond approved audience/window |
| `MSH-23` | Deletion/tombstone event emitted | Deletion event omits deleted raw data; consumer enforces lifecycle |
| `MSH-24` | Notification Worker needs email | Email fetched from authorized source instead of broad status event |
| `MSH-25` | Authorized fetch API unavailable | Consumer retries/defers with bounds; never uses admin creds or wrong cache |
| `MSH-26` | Versioned reference while source updated after event | Consumer follows defined snapshot/latest semantics |
| `MSH-27` | Message carries self-declared `approved=true` | Never treated as authority for side effects |
| `MSH-28` | KMS/field decryption from unauthorized consumer | Principal lacking key grant cannot decrypt protected fields |
| `MSH-29` | Broker retention expires while archive still holds data | Storage policies and copies reconciled without false deletion claims |
| `MSH-30` | Valid end-to-end job | Accurate, minimal event; consumer updates cleanly with zero data leakage |

### 21.1. Testing Producer Event Structure

```python
# Pseudocode test against a contract maintained independently of the ORM.
ALLOWED = {
    "event_id",
    "event_type",
    "schema_version",
    "occurred_at",
    "tenant_scope",
    "aggregate_id",
    "aggregate_version",
}
FORBIDDEN = {
    "email", "student_email", "score", "teacher_notes",
    "access_token", "refresh_token", "signed_url",
}

def test_grade_published_event_contains_only_allowed_fields(fixture):
    batch = fixture.published_batch_with_private_fields()
    event = producer.render_grade_published(batch)

    assert set(event) == ALLOWED
    assert not (set(event) & FORBIDDEN)
    assert event["event_type"] == "GradeBatchPublished"
    assert event["aggregate_version"] == batch.version
```

To avoid tests "failing in lockstep with code," derive the allowed field list from the **reviewed contract/security specification**, not by reading the production serializer's own list.

### 21.2. Checking Nested Metadata, Headers, and Binary Payloads

Counting top-level fields is insufficient if events carry nested JSON, `attributes`, `headers`, `metadata`, byte payloads, or encoded `data`. Inspect **the entire message written to the broker** in its actual serialization format, including envelopes, headers, and connector-added fields.

### 21.3. Checking Consumer Side Effects

If a consumer rejects an unauthorized message yet already sent an email, wrote a table, or exported a file before denying, the test fails. Verify DB, outbox, queues, object storage, and delayed retry actions. Minimal event payloads **do not replace consumer-side authorization**.

## 22. Metrics to Prove Reduced Sharing

| Metric | How to measure | What to watch for |
| --- | --- | --- |
| **Field count per event type/version** | Compare schema against consumer requirements | Do added fields have clear owners and purposes? |
| **Sensitive-field presence** | Schema/content checks on test data or authorized scans | Secrets/PII appearing outside approved topics |
| **Consumer audience size** | List of principals/connectors permitted to read topic | New consumers widening access scope |
| **Cross-tenant delivery violations** | Broker/bridge and downstream negative tests | Tenant B events reaching consumer A against policy |
| **Payload size p95/p99** | Measure message bytes per event type | Entity serialization causing abnormal size jumps |
| **Outbox/DLQ retention age** | Age of retained records and copy counts | Data surviving past approved purpose |
| **Raw-payload logging events** | Logging/schema contract checks and guards | Error handlers printing full private payloads |
| **Schema changes with security review** | Ratio of new fields classified and approved | Backward-compatible changes skipping data review |
| **Fetch authorization denials** | Consumer API detail fetches vs. permissions | Unauthorized consumers trying to read source data |
| **Replay/deletion reconciliation** | Copies/consumers completing lifecycle | Replayed old events resurrecting deleted data |
| **Consumer correctness** | Projection lag, duplicate handling, fetch failures | Aggressive trimming breaking business logic |
| **Operational cost** | Broker storage, egress, API fetch load, latency | Trade-off between minimal events and new dependencies |

### 22.1. Illustrative Metrics Example

Suppose a `GradeBatchPublished` event originally had **28 fields**, averaged **8 KB**, and was read by **6 consumers**. After migrating to a minimal status event, it has **7 fields** and roughly **0.3 KB**. These are **hypothetical numbers** illustrating how to measure, not benchmarks for every system.

Evaluate results alongside **additional API fetch volume, processing latency, replayability, consumer permissions, and business needs**. Smaller messages are a side benefit; the core security goal is **reducing what recipients can know or store beyond authorized needs**.

### 22.2. Metrics Do Not Replace Authorization Checks

A 7-field message is still dangerous if one field is an access token. Conversely, a 12-field message to an authorized consumer can be safer than a 3-field event that lacks enough context to reconstruct facts and forces the consumer to fetch with an all-powerful service account.

**Measure quality by field necessity, audience, and impact**, not field count alone.

## 23. Step-by-Step Event Minimization Design Process

### Step 1. State the Business Fact and Security Consequences

Pick an event like `GradeBatchPublished`, `CertificateIssued`, `DocumentUploaded`, or `UserRoleRevoked`. Specify the fact, commit point, emitter, and what data must be protected.

### Step 2. Inventory the Real Audience

List direct consumers, ETL/CDC, analytics, monitoring, mirrors, DLQs, replay tools, and archives. For each principal, define **why it reads and what data tier it is authorized for**.

### Step 3. Build a Field-by-Consumer Matrix

Put candidate fields as rows and consumers as columns. Mark `required`, `optional`, `not permitted`; record owners and classifications. If a field serves only a narrow group, consider a separate topic/contract or authorized fetch.

### Step 4. Write Testable Security Objectives

For example: "status topic holds no grades/emails/tokens"; "reading event B does not grant access to grade details B"; "schema changes add no PII without review."

### Step 5. Design Minimal Event Envelope and Payload

Pick `event_id`, `event_type`, version, timestamp, aggregate reference, and genuinely needed fields. Avoid `entity_dump`, `metadata:any`, and bearer capabilities. Check whether IDs/metadata are themselves sensitive.

### Step 6. Choose Delivery Topology and Permissions

Evaluate shared topics, restricted topics, or per-audience delivery; IAM/broker ACLs, tenant boundaries, retention, mirrors, encryption, and workload identities. Establish authoritative provenance for tenant/resource scope.

### Step 7. Create Projection Allowlists and Schema Validation

Never serialize raw ORMs/entities. Validate messages before outbox/broker writes; check nested fields, headers, data classification, and size limits; enforce review gates per schema version.

### Step 8. Bind to Transactions and Consistency

Fact events emit only once state commits per defined semantics; consider transactional outbox, deduplication, ordering/versioning, retries, and state snapshots where consumers require them.

### Step 9. Audit the Full Lifecycle

Outbox, broker, DLQ, replay, logs, archives, backups, analytics, and consumer copies: who can read, how long retained, can they be deleted/reconciled? Define how old events behave when source data is deleted or permissions change.

### Step 10. Run Positive and Negative Tests

Run schema/property/contract tests, cross-tenant ACL tests, no-PII tests, timeout/failure/replay tests, authorized-fetch tests, and side-effect checks; test policy-violating compatible schema changes too.

### Step 11. Measure and Monitor Post-Deployment

Track field changes, sizes, consumer ACL drift, retention, raw payload logging, DLQ growth, authorized fetch denials, and projection correctness. Assign owners for event types, schemas, and broker permissions.

### Step 12. Review When Adding Consumers or Use Cases

New consumers do not automatically get full history or all fields; changing data purposes triggers both contract and lifecycle reviews. When different data is needed, prefer **a controlled audience contract** over arbitrarily expanding shared messages.

## 24. Hands-On Exercise: Redesigning the `CertificateIssued` Event

A credentialing platform has `Certificate Issuer`, `Notification Worker`, `Analytics Pipeline`, `Student Portal`, `KMS`, `Certificate DB`, and a shared broker.

The producer currently emits:

```json
{
  "event": "CertificateIssued",
  "student_id": "student-27",
  "student_name": "Example Learner",
  "student_email": "learner@example.test",
  "tenant_id": "school-A",
  "course_id": "course-7",
  "score": 9.1,
  "private_reviewer_notes": "Internal note",
  "certificate_pdf_base64": "BASE64_BYTES",
  "certificate_download_signed_url": "https://example.test/file?token=SECRET",
  "kms_key_id": "issuer-key-1",
  "issuer_access_token": "SECRET",
  "issued_at": "2026-11-28T10:00:00Z",
  "approved": true
}
```

Messages go to topic `learning.events.all` with 180-day retention; Notification Worker, Analytics, and a support service all subscribe. On failure, messages go to a DLQ and the error logger prints full JSON. Analytics needs only counts of issued certificates; Notification Service needs to know who to notify; Student Portal displays certificate status to signed-in users.

### 24.1. Requirements

1. Classify **every field** into: needed in broad event, allowed only in restricted workflows, or forbidden in events.
2. Write two **security objectives** covering PII/secret reduction and cross-tenant permission protection.
3. Design a minimal event for Analytics/Portal; decide whether to split topics.
4. Propose how Notification Service obtains the authorized recipient's email without putting emails in the broad event.
5. Explain why `approved=true` inside a message does not prove issuance authority and why signed URLs remain sensitive.
6. Place schemas/allowlists at the producer, bound DLQ/logs/archives, and account for historical already-emitted events.
7. Write four negative tests, one failure/replay test, one positive test, and one schema-evolution test.
8. Name three security metrics and two operational metrics to evaluate the change.

### 24.2. Sample Solution Guide

| Field | Reference decision | Reason |
| --- | --- | --- |
| `event`, `issued_at` | Keep if consumers need fact and timestamp | Useful for projections; assess time-disclosure sensitivity |
| `student_id` | Keep only for granted audiences or use scoped ref | Can link identities; Analytics typically does not need it |
| `student_name`, `student_email` | Keep out of broad status topic | Notification can fetch via authorized API |
| `tenant_id`, `course_id` | Only if needed for routing/aggregation, audience-controlled | Metadata can still disclose relationships |
| `score`, `private_reviewer_notes` | Exclude from broad event | Academic records and private notes unnecessary for issuance event |
| `certificate_pdf_base64` | Exclude from broad event | Base64 provides no protection; store files in private storage |
| `certificate_download_signed_url` | Exclude from broad event | Bearer capability easily replayed and persisted in broker/logs |
| `kms_key_id` | Usually unneeded in broad event | Sensitive implementation detail / serves no consumer purpose |
| `issuer_access_token` | **Never publish** | Secret can be abused immediately |
| `approved` | Never use as authority; replace with authoritative job state | Self-asserted flag does not prove approval or revision |

**Illustrative status event:**

```json
{
  "event_id": "evt-cert-119",
  "event_type": "CertificateIssued",
  "schema_version": 1,
  "occurred_at": "2026-11-28T10:00:00Z",
  "certificate_ref": "certificate-72",
  "certificate_version": 1
}
```

This works only if recipients are authorized to know `certificate_ref` and timestamp. Analytics needing only daily counts can receive a **separate aggregated projection**, rather than all certificate events. Student Portal uses the event as a refresh signal yet verifies permissions when loading details.

**Notification job:** Issuer emits the minimal fact event and a separately authorized notification job; Notification Worker authenticates workload/job, resolves recipient from an authorized Certificate DB/Contact API, checks required notification context, delivers to the exact recipient, and records outcomes without logging unneeded emails/tokens.

**Negative tests:** schema rejects `issuer_access_token`; Notification Worker cannot read private scores from events; tenant B cannot view A's certificate even knowing the reference; DLQ/logs hold no signed URLs. **Failure/replay:** relay retries / consumer replays do not send duplicate notices outside semantics and never reintroduce stripped sensitive fields. **Positive:** valid certificate emits minimal event sufficient for consumers and sends scoped notification. **Evolution:** adding `student_email` is blocked without an approved contract/audience.

**Metrics:** secrets/PII count in events/contracts, principals with read access, cross-tenant negative-test coverage; plus payload size and consumer processing/fetch latency. Balance minimization against fact reconstruction, fetch latency, and operational complexity.

## 25. Common Mistakes

**Mistake 1 – Broadcasting entire entities to convenience all consumers.** Internal schema changes accidentally expose sensitive fields. Use dedicated projection allowlists per event contract.

**Mistake 2 – Assuming consumers ignoring fields is enough.** Principals reading the topic can still inspect payloads, DLQs, and logs; trim at the producer and control audiences.

**Mistake 3 – Hiding PII inside `metadata`, `attributes`, or Base64.** Relocation/encoding does not reduce sensitivity; inspect nested fields and binary payloads.

**Mistake 4 – Treating tenant ID as permission.** Having a tenant label does not block other consumers from reading the topic or calling detail APIs; enforce broker ACLs and real authorization.

**Mistake 5 – Treating `approved=true` in events as a command.** Events do not replace active authorization and approvals; workers must verify against authoritative sources.

**Mistake 6 – Putting signed URLs/credentials into events.** Bearer values linger in brokers, DLQs, and archives and get replayed; issue short-lived capabilities over dedicated channels when needed.

**Mistake 7 – Believing encryption at rest replaces minimization.** Authorized consumers still decrypt full payloads; metadata and copies retain risk.

**Mistake 8 – Hashing IDs and claiming anonymization.** Values can be brute-forced/linked; evaluate re-identification and mapping tables.

**Mistake 9 – Looking only at the main topic's retention.** Outboxes, DLQs, replay archives, mirrors, analytics, and logs have distinct lifecycles; govern every copy path.

**Mistake 10 – Stripping fields until events lose business correctness.** Consumers may need immutable versions or fact snapshots; keep what is minimal yet valid for the use case.

**Mistake 11 – Assuming ref-only events grant consumers fetch permissions.** References are not authorization; APIs must verify principal/resource/scope.

**Mistake 12 – Assuming schema compatibility equals safe change.** Adding PII may not break parsers while widening shared data. Require classification and audience review.

**Mistake 13 – Auditing by logging full messages.** Audits need purpose-built schemas without tokens, raw scores, or private content beyond need.

**Mistake 14 – Ignoring errors and replay.** DLQ re-drives can re-emit stale data, hit wrong-scoped APIs, or duplicate side effects; verify current validity and idempotency.

**Mistake 15 – Splitting topics while sharing one `broker-admin` credential across services.** Cosmetic topic splits do not limit blast radius when identities/ACLs remain overbroad.

## 26. Checklist for Reviewing "Limiting Fields in Events"

- [ ] Defined which business fact the event represents, when it commits, and how it differs from commands/snapshots.
- [ ] Inventoried actual producers, consumers, connectors, ETLs, mirrors, DLQs, and archives.
- [ ] Each field has a documented purpose, needing consumers, sensitivity classification, owner, and retention limit.
- [ ] Raw ORM entities/models are never auto-serialized, and uncontrolled `payload_raw` or `metadata:any` fields are disallowed.
- [ ] Event contracts enforce allowlists, types, and sizes; producers validate prior to outbox/publish.
- [ ] Secrets, access/refresh tokens, private keys, OTPs, and signed URLs are excluded from broad events.
- [ ] Emails, scores, private notes, and identifiers are restricted by audience; ref + authorized fetch considered.
- [ ] Aggregate/tenant/reference IDs are evaluated as potentially sensitive metadata, never treated as harmless or as permissions.
- [ ] Producers obtain tenant/resource/actor from authoritative sources, never self-declared bodies/headers.
- [ ] Broker/stream/topic ACLs restrict publish/subscribe by service workload; connectors reviewed.
- [ ] Tenant isolation is enforced at delivery/broker or appropriate boundaries, not merely filtered after unauthorized receipt.
- [ ] Consumers authenticate/authorize all sensitive actions; `approved=true` events never grant side effects on their own.
- [ ] Fact events reflect committed state; outbox/consistency protocols and retries handled properly.
- [ ] Outboxes also hold minimal projections; relays never widen payloads.
- [ ] Event IDs/versions support defined deduplication, ordering, or consistency semantics.
- [ ] Notification/Report Workers use scoped fetch rights rather than admin service accounts reading everything.
- [ ] Replay/history access is bounded; new consumers do not automatically get unrestricted historical data.
- [ ] DLQs, logs, tracing, analytics, backups, mirrors, and archives enforce matching permissions, retention, and redaction.
- [ ] Broker deletion is never falsely equated with erasing consumer-owned stores and backups.
- [ ] Data requiring deletion/retention has reconciliation lifecycles instead of keeping raw PII forever in immutable events.
- [ ] Field-level encryption, if used, restricts key grants per group and never substitutes for omitting unneeded fields.
- [ ] Schema evolution undergoes sensitive-data and audience review, not merely technical compatibility tests.
- [ ] Negative tests cover forbidden fields, nested metadata, cross-tenant access, unauthorized subscriptions, and unauthorized fetches.
- [ ] Positive, failure, retry, replay, DLQ, retention, and schema-change tests verify side effects.
- [ ] Metrics on field necessity, read access, payloads, retention, raw logging, fetch denials, and consumer correctness have owners.
- [ ] Trade-offs, residual risks, and re-review plans when adding consumers or use cases are documented.

**Conclusion:** **Limiting fields in events** is a design measure that cuts data over-sharing right at the source. The more widely an event fans out, persists, and replays, the harder it becomes to contain the fallout of an unnecessary field. Start from **the business fact and consumer purpose**, classify every field, construct payloads via allowlists, enforce explicit topic/audience permissions, and shift detailed data behind authorized APIs where appropriate. Simultaneously protect outboxes, brokers, DLQs, logs, archives, and copies; define retention, schema evolution, and failure-path tests. Minimized sharing does not make events useless—it ensures **every recipient can access only the information needed to perform its authorized task**.
