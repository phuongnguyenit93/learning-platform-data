# Data consistency: Data consistency across the entire lifecycle

A customer updates their contact email in a booking application. The primary database saves the new value, yet the notification service still reads the old address from cache, the reporting warehouse receives two conflicting values, and an export sent to a partner still holds the previous email. At the same time, access permissions on a ticket are revoked, yet the search index still allows the former user to find its content. Components may operate "correctly" under local logic while the **overall data state lacks consistency**.

**Data consistency** is the degree to which data values, relationships, states, and rules **do not contradict one another beyond defined and managed tolerances** when evaluated within the same context, across systems, and over time. In data protection, consistency is not merely identical emails across two tables: **classifications, sensitivity labels, processing purposes, access permissions, derived copies, retention periods, and deletion decisions** must also be enforced consistently wherever they apply.

This lesson belongs to the **Accuracy and quality** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides designing data classification and minimization policies from inventory, sensitivity labeling, and defining purpose and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle.

After this lesson, learners can:

- Distinguish **consistency** from accuracy, validity, completeness, integrity, freshness, and other database meanings of "consistency."
- Identify invariants and authoritative sources (**sources of truth**) for an attribute or workflow.
- Detect contradictions at **field, record, relationship, version, copy, label, permission, purpose, and lifecycle** levels.
- Design synchronization via APIs, events, CDC, outbox, idempotency, versioning, and **reconciliation** without proliferating unnecessary sensitive data.
- Resolve cross-system discrepancies with strategies to **select the right source, resolve conflicts, verify, and remediate safely**, without blind overwrites.
- Apply consistency across masking, labeling, DLP, retention, deletion, backup/restore, analytics, and AI/RAG.
- Write SQL, policy metadata, pseudocode, test cases, and measurement metrics for quality data governance.

> **Context:** This lesson uses general technical terminology and governance principles. Actual correction/deletion rights, retention milestones, or personal data processing conditions must be determined by purpose, obligations, and applicable context; there is no single universal retention policy for every system.

## 1. Where does consistency sit in data quality?

In data governance, **consistency** is a quality dimension: representations and relationships must satisfy **clearly defined rules**. Rules may reside within one record, across multiple tables, or across copies at specific points in time.

For example:

- An appointment status `CANCELLED` must not simultaneously be reported as `COMPLETED` in the same workflow version if the two states are mutually exclusive.
- An `appointment_id` must bind to the verified tenant; export tables must not reassign a different tenant.
- Aggregate reports built from the same source set, cutoff, and status definitions should not yield two unexplained numbers.
- Files holding CONFIDENTIAL data must not lose labels or ACLs when sent to OCR, search indexes, and exports.
- An effective deletion decision must not be silently reversed when restoring an old backup.

Yet **two identical copies can still both be wrong**. If a user enters a wrong email initially, syncing that wrong address 100% does not make the data accurate.

### 1.1. Comparing quality dimensions

| Dimension | Question | Example |
|---|---|---|
| **Accuracy** | Does the value reflect reality or an authoritative source? | The email is still usable and belongs to the account owner |
| **Consistency** | Do representations/relationships obey the same rules in a defined context? | Effective contact email matches between source system and synced copies |
| **Validity** | Does the value conform to format, type, domain, and constraints? | Email passes syntax validation per applied validator |
| **Completeness** | Is all required information for the purpose present? | An appointment requiring notifications has a valid contact channel |
| **Uniqueness** | Did an entity acquire unintended duplicate records? | One idempotency key does not trigger two sends |
| **Timeliness/freshness** | Is the value fresh enough for needs and SLAs? | Cache reflects updates within the committed window |
| **Integrity** | Are relational rules, validity, and protection against unauthorized edits intact? | Foreign keys, history, and policies are not altered without authority |

**Example:** Two databases both store phone number `0000000000`. They are string-consistent yet likely inaccurate. Conversely, two sources displaying `2026-11-30T08:00:00Z` and `2026-11-30T15:00:00+07:00` represent the **exact same instant**, not a discrepancy if timezones normalize properly.

### 1.2. Consistency must be evaluated semantically

Do not mechanically enforce "strings must be byte-identical":

- Person names may be stored with different Unicode normalizations.
- Measurement units may be meters and centimeters; convert accurately.
- Monetary amounts may use different currencies and rounding rules.
- Timestamps in different timezones may denote the same instant.
- Some systems keep address **history**, while others keep **current contact address**.
- Masked data may intentionally differ from source data.
- Daily, weekly, or monthly reports differ in granularity and cutoffs.

Therefore, before comparing, establish **business meaning, scope, as-of time, version, and transformations**.

## 2. Three distinct technical meanings of "consistency"

The term "consistency" causes confusion unless the layer under discussion is specified.

| Context | Meaning | What to verify |
|---|---|---|
| **Data quality consistency** | Data does not contradict rules and authoritative sources | Business rules, semantic mapping, duplicates, lineage |
| **ACID Consistency** | A transaction moves a database from one invariant-satisfying state to another | Constraints, triggers, transaction logic, program correctness |
| **Distributed consistency model** | How reads/writes are observed across nodes and time | Linearizability, causal/session guarantees, eventual convergence, latency |
| **Policy consistency** | Permissions, labels, retention, and processing limits take equivalent effect everywhere | Policy version, authorization, label propagation, deletion |

**ACID Consistency does not mean every database in the company holds the same value.** It is only one aspect of the transaction model and depends on the rules enforced. Similarly, "consistency" in the CAP theorem concerns guarantees under network partitions in distributed stores, not a direct measure of whether data holds a customer's real email.

### 2.1. Strong consistency and eventual consistency

In some architectures, updates at the source may not immediately appear in replicas or indexes. Distinguish:

- **Strong/linearizable behavior** within an API/system designed to guarantee it: certain reads must observe results consistent with write order and the committed consistency model.
- **Eventual consistency:** absent new updates and under appropriate operational assumptions, copies **are expected to converge**; there is no promise that every read sees new values immediately.
- **Bounded staleness:** tolerating lag differences within defined limits.
- **Read-your-writes or session guarantees:** ensuring a user sees their own updates across certain read paths.

You cannot say "eventual consistency guarantees it will be right in a few seconds." **Reliable event delivery, lag monitoring, retries, DLQs, versioning, and reconciliation** are needed to meet target goals.

### 2.2. Different requirement levels by task

| Task | Tolerable divergence? | Design direction |
|---|---|---|
| Verify permission to view a sensitive record | Stale open access is usually unacceptable | Check permissions at a trusted source with timely revocation |
| Status the user just updated | Should read the new value per committed UX | Read-your-writes or query appropriate source |
| Daily count dashboard | Published lag may be acceptable | Cutoffs, watermarks, quality status |
| Syncing search index | Operational lag window may exist | Versioning, lag monitoring, pre-retrieval permission filters |
| Sending transaction notifications | Duplicate/wrong recipient has high impact | Idempotency, verify contact and status before sending |
| Deleting data past purpose | Multi-layer process allowed, must not reopen improper processing | Tombstones, propagation, verification, restore suppression |

Specifically, **data sync lag** and **permission revocation lag** do not necessarily share the same acceptable tolerance. Assess risk per use case.

## 3. Common forms of inconsistency

### 3.1. Intra-record contradiction

Example:

~~~json
{
  "appointment_ref": "appt-demo-004",
  "status": "CANCELLED",
  "completed_at": "2026-11-30T10:00:00Z",
  "cancellation_reason": null
}
~~~

This may violate business rules if a cancelled appointment cannot have `completed_at`. Yet **actual rules must be clear**: a system might allow completing an appointment before financially refunding/cancelling it. Never deduce data errors from field names alone without understanding the state machine.

### 3.2. Cross-table and relational contradiction

A `support_ticket` references a non-existent `customer_id` or one from another tenant. Foreign keys catch basic broken links, yet may miss **tenant isolation bugs** or wrong business subjects. Rules must inspect both IDs and contextual attributes.

### 3.3. Cross-system contradiction

The application updated the email, yet the notification service uses the old contact. Or CRM and booking share a field named `status` with different meanings. This may be **valid lag** or **broken mapping**; compare timestamps, business semantics, and sources.

### 3.4. Temporal contradiction

One system writes `updated_at` in local clock while another uses UTC; a late event arrives and overwrites a newer event. Choosing the "largest timestamp" when clocks or event times are untrusted can lose valid updates.

### 3.5. Protection policy contradiction

Examples vital to this module:

- Source dataset is labeled CONFIDENTIAL, yet the export file is tagged INTERNAL.
- A ticket changes ACL, yet the vector index keeps the old ACL.
- Processing purpose ended, yet scheduled jobs still analyze the data.
- API blocks external sharing, yet BI exports generate public links.
- Source data retention expired, yet caches, logs, or temp files remain.
- A user edits a contact address, yet queued notifications fail to recheck status before sending.

**Policy inconsistency can cause data exposure even when business values are 100% accurate.**

## 4. Defining data invariants

An invariant is a condition the system requires to hold **within a defined scope and state**. An invariant differs from a "general expectation" riddled with undocumented exceptions.

Examples:

| Invariant | Scope | Verification example |
|---|---|---|
| Every record belongs to exactly one verified tenant | Multi-tenant business tables | Non-NULL `tenant_id` and proper relational authorization |
| A state cannot move backward without a valid workflow | State machine | Valid state transitions and event versions |
| No raw export outside approved field allowlist | Purpose-scoped exports | Output schema validation |
| A destination receives only data matching recipient scope | APIs/messages/vendors | Pre-transmission policy checks |
| Sensitivity labels follow propagation/re-evaluation rules | Copies and derived assets | Label provenance and source versions |
| Data deleted under an active decision is never served again | Primary/replicas/restores | Deletion ledger and restore validation |
| Diagnostic logs contain no raw credentials | Logs/traces/collectors | Canaries and schema allowlists |
| Repeatedly received events do not cause double unintended side effects | Consumers | Idempotency keys/deduplication |

**Do not define impossible invariants.** For instance, "every cache holds the exact same value at every millisecond" contradicts asynchronous caching without extraordinary mechanisms and cost. Instead commit to lag bounds, detection mechanisms, or direct source reads on sensitive tasks.

### 4.1. Business rules need owners

Rules like "completed records cannot be edited" may have exceptions for valid adjustments or formal requests. Business/data owners define semantics; engineering implements them; security reviews permissions; privacy/legal determines processing conditions when personal data is involved.

Do not add a `CHECK` constraint unilaterally and treat it as an approved business decision.

## 5. Source of truth and system of record

A **source of truth** is the designated authoritative source for a concept or attribute within a scope. An organization may have multiple authoritative sources **for different attributes**.

Examples:

- Booking service is authoritative for appointment status.
- Identity service is authoritative for account identity.
- Preference service is authoritative for current contact preferences.
- Policy registry is authoritative for approved classifications and processing rights.
- Retention registry is authoritative for retention/deletion milestones per asset/purpose.
- Audit service records decision history under its own functional mandate.

You do not need a single database as the "sole source for all data." What matters is **defining ownership boundaries and conflict resolution rules**.

### 5.1. Attribute ownership matrix

| Attribute / decision | Authoritative source (illustrative) | Permitted copies | Sync conditions |
|---|---|---|---|
| `appointment.status` | Booking service | Notification, BI | Event version + cutoff |
| `account.contact_email` | Profile/contact service | Notification | Only within approved purpose, per required freshness |
| `ticket.assignee` | Support assignment service | Support UI, search | Revoke access when assignment changes |
| `asset.classification` | Classification registry | API, object metadata, index | Version/provenance; restrict if unlabeled |
| `purpose.approval` | Purpose registry | Policy decision caches | Effective upon purpose revocation/change |
| `retention.rule` | Retention registry | Data lifecycle jobs | Right policy version and time anchor |
| `deletion_decision` | Deletion coordinator/ledger | Replicas, caches, indexes | Reapply after restore |

This matrix requires **owners, tolerable lag, error handling, and reconciliation mechanisms**. If an authoritative source service can experience downtime, design safe behavior when it is unavailable.

### 5.2. Do not arbitrarily overwrite source data from copies

Suppose a warehouse stores an older address than the profile service. Never overwrite the profile from the warehouse merely because the warehouse job ran later. Instead:

1. Confirm the compared fields share identical semantics.
2. Inspect source versions and event history.
3. Determine the authoritative value.
4. Check which person/tenant owns the record.
5. Assess update obligations or restrictions.
6. Apply corrections with versioning/auditing and verify downstream.

## 6. Canonical data models and semantic standardization

Systems may differ in field names, enums, timezones, precision, and `NULL` conventions. Consistency requires a **data contract** documenting these differences.

### 6.1. Common issues

| Issue | System A | System B | Control |
|---|---|---|---|
| Status | `DONE` | `COMPLETED` | Versioned mapping, no naive string comparison |
| Timezone | UTC | GMT+7 | Normalize to instant and define local calendar rules |
| Missing values | `NULL` | `""` | Define missing/unknown/not-applicable |
| Phone | International format | User-entered string | Country/context-aware normalization without guessing |
| Units | seconds | milliseconds | Schema with explicit units and validation |
| Amount | integer minor units | decimal currency units | Conversion, currency, and rounding rules |
| Sensitivity label | `RESTRICTED` | `CONFIDENTIAL` | Approved taxonomy mapping |
| ID | Internal ID | Partner reference | Purpose-scoped mapping table, protect joins |

Be careful normalizing personal data: **person names cannot always be collapsed into a single canonical representation**. "Fixing them to look alike" can introduce cultural/linguistic distortion or overwrite valid user-supplied values.

### 6.2. Data contracts should describe semantics

A good schema states **type, unit, nullable, domain, owner, purpose, classification, and version**. A field named `timestamp` is insufficient if it is unclear whether it means event occurrence time, database write time, or warehouse ingestion time.

For timezones, a "daily report in Vietnam" may need grouping by the business's local calendar rather than `date_trunc` on UTC timestamps. Define both calendar day boundaries and edge rules.

## 7. Data consistency and data minimization

The more copies and unnecessary fields created, the harder consistency becomes to maintain.

Suppose a dashboard only needs monthly appointment counts yet copies the entire `appointments` table containing emails, phones, and notes. Whenever a user edits an email or requests deletion, every copy of those fields must be handled. If the dashboard receives only **risk-assessed aggregates**, sync points and sensitive data exposure shrink dramatically.

**Minimization reduces consistency complexity**:

- Fewer fields → fewer conversion, update, and conflict rules.
- Fewer copies → fewer targets needing propagation and deletion.
- Fewer recipients → smaller reconciliation scope.
- Proper retention → less historical data needing synchronization.
- Clear purpose → easier to determine the right source and required accuracy.

However, **do not delete records that must be retained merely to improve consistency metrics**. Data owners and authorized roles must confirm purpose, obligations, and scope before editing/deleting.

## 8. Sync models: events, CDC, outbox, and reconciliation

In multi-service systems, updating a source record often needs propagation to read models, caches, search, BI, or vendors. Options carry trade-offs.

| Mechanism | Purpose | Risks to control |
|---|---|---|
| **Synchronous API lookup** | Read current state from source when needed | Latency, availability, permissions, and over-querying |
| **CDC (Change Data Capture)** | Stream changes from database | Can pull sensitive fields into pipeline; schema mapping |
| **Transactional outbox** | Write state and outbox record in one transaction | Consumer duplicates, lag, cleanup, and outbox permissions |
| **Event-driven integration** | Consumers receive domain events | Late, duplicate, out-of-order events, missing schema versions |
| **Periodic reconciliation** | Compare source with copies or policies | Scan cost, privacy, and intermediate data |
| **On-demand refresh** | Update only upon query | Stale data before refresh; races |
| **Batch snapshot** | BI or cutoff-based reporting | Not real-time state; requires snapshot versioning |

### 8.1. Why is outbox useful?

If a service updates state and then publishes a message as two independent operations, failures can occur:

1. Database commits, yet event publishing fails → downstream misses the change.
2. Event publishes, yet database rolls back → consumers act on an uncommitted state.

The **transactional outbox** pattern writes the business change and an outbox row inside the same database transaction, after which a publisher emits the event. Still, it **does not automatically guarantee end-to-end exactly-once processing**: publishers can send duplicates; consumers still need idempotency/deduplication.

### 8.2. Events should minimize content

An `appointment_contact_updated` event does not have to broadcast the new email address to every consumer. It can emit **reference, version, and change type**, letting authorized consumers fetch needed projections via API.

Example minimized event:

~~~json
{
  "event_id": "evt-demo-884",
  "event_type": "appointment_contact_updated",
  "asset_ref": "appointment-demo-104",
  "source_version": 18,
  "occurred_at": "2026-11-30T08:05:00Z",
  "schema_version": 2,
  "source_service": "booking"
}
~~~

IDs are simulated data; an asset reference may still link to an individual, requiring proper permissions, purpose, and retention.

### 8.3. Do not assume every consumer needs the same event

BI may only need count updates, notification needs current contact channels, and security audit needs metadata. Broadcasting a full-object event to every consumer raises exposure risk and consistency burden. Design **purpose-scoped event contracts**.

## 9. Event ordering, versioning, and idempotency

A consumer may receive:

- Version 19 event before version 18.
- The same version 18 event multiple times due to retries.
- A `delete` event arriving before a delayed old `update`.
- Two valid updates from two sources without a tie-breaking rule.

If consumers apply "last event arrived wins", data can revert to stale states or **resurface after deletion**.

### 9.1. Versioning rules

For an entity with an authoritative source, apply a **monotonic source version** issued by the source per update order. The consumer:

1. Looks up current state and applied version.
2. If duplicate event ID → ignores duplicate side effects.
3. If version is older than or equal to processed → does not overwrite newer state.
4. If version gap exists → waits, calls API for state, or routes to reconciliation per design.
5. If deletion/restriction event → enforces lifecycle rules and tombstones, preventing stale events from resurrecting it.

Not every source supports global versions; per-entity sequences, CDC positions, or equivalent ordering mechanisms can be used. Explicitly state the **guarantee domain** of each version: a per-record version cannot globally order across all records.

### 9.2. Idempotency is more than dropping duplicate messages

A notification worker may receive an event twice. Deduplicating by event ID while still triggering duplicate calls to an email provider fails to achieve **end-to-end business idempotency**.

Design:

- Idempotency keys bound to operation and scope.
- Storage recording outcomes with appropriate transactions/reconciliation.
- Retries and uncertain states when a provider accepted a call yet the callback failed.
- Practical retention limits on idempotency keys.
- Avoid storing sensitive request payloads in dedup tables when opaque keys/safe hashes suffice.

## 10. Cross-system consistency diagram

~~~mermaid
flowchart TD
    A["User updates data"] --> B["API checks purpose, owner, record scope"]
    B --> C["Primary source: transaction + version"]
    C --> D["Transactional outbox"]
    D --> E["Event broker with retry/DLQ"]
    E --> F["Consumer: version + idempotency"]
    F --> G["Read model / cache"]
    F --> H["Search / index"]
    F --> I["BI projection / aggregate"]
    C --> J["Policy/label & lineage registry"]
    J --> K["Authorization and retention"]
    K --> F
    C --> L["Scoped reconciliation jobs"]
    G --> L
    H --> L
    I --> L
    E -. "Lag or failed event" .-> M["Monitor + quarantine metadata"]
    M --> L
    L --> N["Reviewed repair + evidence"]
~~~

This diagram illustrates **one architecture**. A small monolith might not need a message broker/outbox; a single database transaction and constraints may meet most needs. Choose mechanisms based on service count, latency tolerances, risk, and operational capacity.

**Every flow must enforce right labels and purposes**, never turning sync pipelines into indiscriminate copies of sensitive data.

## 11. SQL: checking consistency at the database

Hypothetical PostgreSQL example for appointments and status history tables:

~~~sql
CREATE TABLE appointments (
    appointment_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL,
    status_version BIGINT NOT NULL,
    appointment_time TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    contact_ref TEXT
);

CREATE TABLE appointment_status_history (
    appointment_id UUID NOT NULL,
    source_version BIGINT NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (appointment_id, source_version),
    FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id)
);
~~~

Schema is illustrative only; `contact_ref` may still link to users and requires protection. Do not use this history table for indefinite retention without an approved purpose/retention basis.

### 11.1. Checking state against concrete rules

Suppose business rules state **if status is COMPLETED then completed_at must be present**. Check:

~~~sql
SELECT COUNT(*) AS invalid_completed_count
FROM appointments
WHERE status = 'COMPLETED'
  AND completed_at IS NULL;
~~~

This is only **one check direction**. Do not conclude other statuses must have `completed_at IS NULL` if workflows permit completion followed by another status.

Where invariants fit well, `CHECK` constraints can be added; review all exceptions and legacy data migrations before adding constraints.

### 11.2. Counting version gaps in history

~~~sql
-- Assumes versions increment contiguously per appointment.
SELECT appointment_id,
       COUNT(*) AS history_rows,
       MIN(source_version) AS first_version,
       MAX(source_version) AS last_version
FROM appointment_status_history
GROUP BY appointment_id
HAVING COUNT(*) <> MAX(source_version) - MIN(source_version) + 1;
~~~

This query is **only valid if** per-entity source versions increment by one, history captures every update required, and no event compaction occurs; otherwise gaps may be normal. Define semantics before treating findings as errors.

### 11.3. Checking tenants and permissions

In multi-tenant systems, matching IDs alone is insufficient. A reconciliation query using an ID from tenant A to read tenant B's record can leak data.

Check queries must enforce **tenant scope, purpose, time window, and permissions** from trusted sources. Never build a "quality check" endpoint capable of querying all customer identities.

## 12. Versioned and classified data contract template

Domain events and quality responsibilities can be captured in metadata. The YAML below is a **learning template**, not default syntax for Spring Boot, Kafka, or any policy engine.

~~~yaml
contract_id: BOOKING_APPOINTMENT_STATUS_V2
contract_version: 2
owner: booking-data-owner
source_of_truth: booking-service
source_asset_id: booking/appointments

purpose:
  id: APPOINTMENT_WORKFLOW_SYNC
  approved_consumers:
    - booking-notification-service
    - booking-reporting-projection
  secondary_use: requires_separate_review

record_identity:
  key: appointment_ref
  tenant_scope: verified_tenant_from_source
  source_version_field: source_version

fields:
  appointment_ref:
    type: string
    required: true
    category: PSEUDONYMOUS_REFERENCE
  status:
    type: enum
    values: [CREATED, CONFIRMED, COMPLETED, CANCELLED]
    required: true
  source_version:
    type: integer
    required: true
    rule: monotonically_increasing_per_appointment
  event_time:
    type: timestamp
    format: iso8601_utc
    required: true

consistency:
  source_version_precedence: true
  reject_unknown_schema_version: true
  duplicate_event_action: IGNORE_SIDE_EFFECT
  stale_event_action: DO_NOT_OVERWRITE
  gap_action: RECONCILE_FROM_VERIFIED_SOURCE
  bounded_lag_policy_ref: BOOKING_EVENT_FRESHNESS_V2

classification:
  source_label_registry_ref: DATA_LABELS_BOOKING_V3
  unknown_label_action: RESTRICT_AND_REVIEW
  prohibit_raw_contact_fields: true

downstream:
  log_raw_payload: false
  consumer_identity_required: true
  lineage_required: true
  retention_policy_ref: BOOKING_EVENT_LIFECYCLE_V2
  deletion_sync_ref: BOOKING_DATA_DELETION_V2

governance:
  review_on_schema_change: true
  review_on_recipient_change: true
  review_on_purpose_change: true
  audit_metadata_only: true
~~~

A contract with a version field allows consumers to reject incompatible changes rather than guessing how to parse them. Still, this YAML **does not create consistency by itself**; sources, publishers, consumers, and tests must enforce the rules.

### 12.1. PSEUDONYMOUS_REFERENCE classification does not mean anonymous

An `appointment_ref` can be joined with source databases to identify subjects. Treat this category as **describing linkability**, not grounds for automatic label downgrading. Re-evaluate derived asset classifications based on contents and re-identification potential.

## 13. Pseudocode: consumer resisting stale and duplicate events

~~~text
onAppointmentEvent(event, consumerIdentity):
    validateTrustedProducer(event)
    validateSchemaVersion(event)
    authorizeConsumerPurpose(consumerIdentity, event.contractId)

    if event.containsFieldsOutsideAllowlist:
        rejectAndReviewWithoutLoggingRawPayload()

    key = verifiedTenant(event) + ":" + event.appointmentRef

    with databaseTransaction():
        state = projectionRepository.lockState(key)

        if processedEvents.contains(event.eventId):
            return ALREADY_PROCESSED

        if state.deletionDecisionBlocks(event):
            recordMetadataOnly(event.eventId, "SUPPRESSED_AFTER_DELETE")
            return REJECTED

        if event.sourceVersion <= state.sourceVersion:
            processedEvents.register(event.eventId)
            return STALE_OR_DUPLICATE

        if not expectedVersionTransition(state, event):
            enqueueReconciliation(key, event.sourceVersion)
            return PENDING_RECONCILIATION

        projected = approvedMinimalProjection(event)
        projectionRepository.update(key, projected, event.sourceVersion)
        processedEvents.register(event.eventId)

    emitMetadataOnly("APPOINTMENT_PROJECTION_UPDATED", key)
    return APPLIED
~~~

This pseudocode illustrates a consumer with local transactions. Full designs must address:

- Record not yet existing and valid creation events.
- Transaction commits yet message acknowledgment fails.
- Two consumers processing the same entity concurrently.
- Records under legal hold, deletion decisions, or changed permissions.
- Events missing versions, producer schema changes, and caches holding old versions.
- Reconciliation deciding whether the source or projection needs fixing.

**Do not store sensitive event payloads in `processed_events`** when only event ID, version, source, and timestamp metadata are needed. When state is uncertain, never overwrite with "latest by receipt time."

## 14. Reconciliation: reconciling without duplicating superfluous data

**Reconciliation** detects and resolves discrepancies between systems or between actual state and invariants. It does not automatically mean **copying the entire source into a file to diff**.

A sound process:

1. Define question and scope: asset, tenant, record range, cutoff, version.
2. Identify authoritative source and expected transformations.
3. Use metadata, counts, aggregate checks, or appropriate checksums to **localize divergence regions**.
4. Retrieve detailed records only for items needing inspection inside an authorized zone.
5. Classify error: lag, schema mapping, duplicate, stale event, permissions, deletion, wrong source, or business logic bug.
6. Assess impact and identify who has authority to approve remediation.
7. Remediate in checkpointed, idempotent batches; ensure repair creates no extra sensitive copies.
8. Verify post-repair, record metadata evidence, and prevent recurrence.

### 14.1. Do not use naive checksums on personal data

Hashing an email string does not make it anonymous: it can be dictionary-attacked, joined across tables, or become a stable identifier. If using fingerprints for reconciliation, evaluate linkability, HMAC keys, storage scope, retention, and comparison permissions. Avoid sending hash lists of all customers to vendors merely because "there is no plaintext email."

**Counts, sums, and checksums can match even when records differ**, or differ due to ordering, encoding, and normalization. Pick comparison checks to fit quality requirements; do not treat matching checksums as proof of business accuracy.

### 14.2. When is detailed data needed?

A bug might assign wrong emails to some accounts. Fixing accurately may require inspecting records in a trusted source. When doing so:

- Limit to specific cases/tenants/fields.
- Never export whole tables to tickets/CSVs for comparison.
- Use time-bound access permissions and metadata audits.
- Distinguish **user-provided contact info** from values guessed from another source.
- Consult data owners and appropriate roles if individual rights or processing obligations are affected.

## 15. Conflict resolution: do not blindly use "last write wins"

In some systems, **last-write-wins** may suit low-stakes values with reliable clocks. For personal data, access permissions, or deletion states, that strategy can be dangerous.

### 15.1. Strategies to consider

| Strategy | When appropriate | Risks |
|---|---|---|
| Source-of-truth wins | Clear single authoritative source for field | Must verify source is not erroneous and know effective time |
| Monotonic version | Ordered updates per entity | Does not resolve conflicts across two independent sources |
| Business rule precedence | Clear business laws on state | Wrong if rules miss exceptions |
| Compare-and-swap | Prevent concurrent overwrite | Must handle conflicts and retries |
| Field-level merge | Multiple fields have independent owners | Can create invalid records if fields interdepend |
| Human review | Discrepancies affect individuals or legalities | Slow; must hold safely while pending |
| CRDTs or specialized convergent structures | Certain data types allow decentralized merging | Not universal for all records or permission/deletion decisions |

**Do not take the latest value and immediately purge history** if traceability or error recovery is required. Still, history must also carry appropriate purpose, classification, and retention.

### 15.2. Contact address conflict example

CRM updates an email at 08:00 and the user changes their own email in Profile at 08:03. If policy designates the profile service as authoritative for user-controlled emails, a late-arriving CRM update must not overwrite the profile.

Clarify whether timestamps represent **business change time** or merely **ingestion time**. For data affecting individuals, unclear conflicts must go to review or verification rather than "picking randomly."

## 16. Consistency of data classification labels

A system may sync values accurately yet drop **protection metadata**. For example, a source file tagged SECRET becomes unlabeled on export and gets published as INTERNAL.

Components requiring synchronization:

- Verified data category and classification level.
- Policy version, owner, and classification rationale.
- Processing purposes and usage restrictions.
- Access permissions by actor, record, field, and recipient.
- Source–derived asset lineage and transformation confidence.
- Exceptions/holds, retention, and deletion conditions.

### 16.1. Label inheritance and re-evaluation

| Transformation | Rules to consider |
|---|---|
| Exact copy | Keep matching labels and restrictions or equivalent controls |
| Field-dropping projection | Assess remaining content before changing level |
| Aggregation | Evaluate small groups, inference potential, and joinable sources |
| Masking | Do not treat output as automatically anonymous if linkable |
| OCR/transcript | Extracted text can remain as sensitive as source |
| Chunks/embeddings | Preserve lineage and ACLs, do not auto-downgrade to PUBLIC |
| Join | May raise sensitivity; re-review output classification |
| Export to vendor | Verify scope and apply proper labels at recipient |

Not "every output must always inherit the highest label across all sources": if data was reduced and risk verified, an approved reclassification decision may apply. However, **consumers must never auto-downgrade due to missing metadata**.

### 16.2. Wrong labels cause business and security inconsistency

If the same field is INTERNAL in the catalog, CONFIDENTIAL in the API, and PUBLIC in BI, check:

1. Do the labels use the same taxonomy/version?
2. Are you comparing the source against a **data-reduced output**?
3. Were evidence and authority evaluated before downgrading?
4. Is there lag, stale cache, or wrong mapping?
5. Which label is the system actually enforcing permissions against?

While unresolved, maintain prudent protection and block out-of-scope sharing rather than picking the lowest label for convenience.

## 17. Consistency of access permissions and purpose

A support agent assigned to a ticket yesterday moves to another team today. If the search index lags, a query may still honor the old permission. This is not merely state drift: it can enable **out-of-scope access**.

### 17.1. Do not rely solely on long-lived ACL snapshots

For sensitive data:

- Check current permissions at a trusted API or service before returning content.
- Use signed or verified ACL/versions, with revocation-capable caches.
- Filter by tenant/assignment and purpose at query/retrieval time.
- Set appropriate TTLs on policy caches without treating TTL as the sole revocation mechanism when stricter guarantees apply.
- Ensure exports/downloads and RAG enforce permissions too, not only the UI.

**Never inject unauthorized chunks into a prompt hoping the model will refuse to answer.** Authorization must occur before content reaches the model or user.

### 17.2. Purpose consistency

When data was collected only to send confirmations, a downstream ETL cannot unilaterally assume permission to use it for marketing merely because the same table holds emails. Purpose must be checked **at each new boundary**. Expanding to a new purpose requires proper governance and conditions, never inferred from roles or database permissions.

## 18. Consistency of retention and deletion

A critical issue is **retaining data within scope and deleting consistently across copies**.

### 18.1. Deletion in distributed systems is not a single operation

Suppose a record is approved for deletion under proper conditions. Locations to check may include:

| Location | Common discrepancy | Handling |
|---|---|---|
| Primary DB | Record deleted | Record decision ref, audit metadata |
| Replicas | Replica lag or old snapshots | Monitor propagation/restores |
| Caches | Keys with long TTL | Invalidate or purge per policy |
| Search index | Document still searchable | Delete/reindex and verify queries |
| Event broker/DLQ | Old messages re-ingested | Tombstones/version-aware consumers |
| Analytics/warehouse | Detailed copies persist | Reconcile lineage and separate retention |
| File exports | Links expired yet files remain | Manage recipients/copies and deletion |
| Logs/traces | Older raw payloads remain | Separate policy, stop generating new ones |
| Vendors/subprocessors | Deletion unconfirmed | Track requests, evidence, and exceptions |
| Backups/restores | Snapshots restore deleted data | Reapply deletion decisions before serving |
| Test/staging | Out-of-lifecycle production copies | Synthetic replacement and purge |

**Do not announce "deleted from all systems" merely because the record vanished from the primary database.** Report which copies were handled, which cannot be deleted immediately, and remaining conditions/cycles.

### 18.2. Tombstones and deletion ledgers

Some systems retain a **tombstone/deletion marker** indicating an entity was deleted as of a version. When a stale UPDATE arrives after DELETE, consumers must not recreate the entity.

Tombstones themselves are protected data: they can link to individuals, so limit their fields, permissions, and retention. If used to prevent resurrection after backup restores, document required retention duration and scope.

~~~mermaid
flowchart TD
    A["Approved deletion decision"] --> B["Record deletion decision/version"]
    B --> C["Delete from primary in scope"]
    C --> D["Propagate to cache, replica, index, downstream"]
    D --> E["Reconcile and gather evidence"]
    B --> F["Tombstone blocks stale events"]
    F --> G{"Consumer gets stale update?"}
    G -- "Yes" --> H["Do not resurrect record"]
    G -- "No" --> I["Process per policy/version"]
    B --> J["Backup restore guard"]
    J --> K["Reapply deletions before opening access"]
    K --> E
~~~

### 18.3. Retention may differ across copy types

Application logs, security audits, and temporary exports may carry different purposes and retentions. "Consistency" does not mean every copy keeps **the exact same number of days**. It means every asset obeys an **authoritative retention policy matching its purpose**, with source relationships maintained accurately.

Do not deduce a statutory period from a classification level. For legal holds, record the hold basis, scope, owner, and review milestone; never use an indefinite flag to legitimize keeping everything.

## 19. Backup/restore and post-recovery consistency

Restoring an old backup can revert the system to states prior to recent updates:

- Emails before user corrections.
- Old ticket assignments.
- Old classifications.
- Revoked public permissions.
- Previously deleted data.
- Expired retention policies.

Therefore, a safe restore procedure needs:

1. Verify snapshot, timestamp, and asset scope.
2. **Isolate the restored system** before allowing it to serve sensitive queries.
3. Reconcile against newer authoritative decisions: permissions, labels, deletions, retention.
4. Replay or reconcile required decisions per design.
5. Verify schema/policy version compatibility.
6. Verify record scope, caches, search, and APIs before opening access.
7. Record restoration evidence without generating out-of-scope raw dumps.

A technically successful restore (database boots) **is insufficient to conclude data and permissions are consistent**.

### 19.1. Setting priorities during recovery

Distinguish **fast service recovery** from **restoring accurate data state**. In systems holding sensitive info, reopening service with revoked ACLs can cause exposure. Include policy and deletion verification in "ready to serve" criteria proportional to assessed risk.

## 20. Data consistency in analytics and reporting

Two dashboards reporting different completed appointment counts are not necessarily broken if one uses `completed_at` and the other uses `appointment_time`, or if cutoffs differ.

Before reconciling figures, define:

- Metric name, formula, and included statuses.
- Timezone and `[start, end)` interval.
- Data cutoff/watermark.
- Tenant, region, product scope, and filters.
- Exclusions: test, cancelled, duplicates, refunds.
- Pipeline and source snapshot versions.
- Tolerable lag and completeness status.

### 20.1. Example consistent metric definition

A definition could be:

> `completed_appointments_monthly` is the count of appointments in `COMPLETED` status by `completed_at` within the reporting period, for approved tenants, excluding test data per the published rule version. Reports are directly comparable only when sharing the same timezone, cutoff, rule version, and scope.

This is only an **illustrative definition**. In other businesses, `COMPLETED` status might change after refunds and require explicit "as-of" policy.

### 20.2. SQL counting by defined criteria

~~~sql
SELECT
    date_trunc('month', completed_at) AS report_month,
    COUNT(*) AS completed_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND status = 'COMPLETED'
  AND completed_at >= :approved_start
  AND completed_at < :approved_end
GROUP BY date_trunc('month', completed_at)
ORDER BY report_month;
~~~

This query assumes the table holds `completed_at` and verified predicates; for a month defined by business timezone, adjust grouping accordingly. Output is counts only; do not send emails/notes to BI if the report does not need them.

Very small statistical groups can still allow identity inference alongside auxiliary data. Never assume aggregates are automatically public.

## 21. Data consistency in RAG, search, and AI systems

A document repository can traverse multiple stages:

~~~mermaid
flowchart LR
    A["Source with version/label/ACL"] --> B["OCR or parser"]
    B --> C["Chunks with source reference"]
    C --> D["Vector/search index"]
    D --> E["Retrieval by identity and purpose"]
    E --> F["Minimal model context"]
    F --> G["Output and cache"]
    A -. "Edit, permission change, delete" .-> H["Change & deletion propagation"]
    H --> D
    H --> G
~~~

### 21.1. Inconsistency scenarios

- Source document updated yet index returns old chunks, producing outdated answers.
- Document ACL revoked yet chunks retain stale ACL snapshots.
- Source document classified SECRET, index stores INTERNAL label.
- Record deleted yet answer caches or vectors remain.
- Index document ID lacks source version, making reindex timing unknown.
- OCR misses fields or misreads characters, corrupting search results.
- A model summary misinterprets numbers yet gets treated as the source record.

### 21.2. Controls

1. Tag chunks with `source_id`, `source_version`, `label_version`, `acl_policy_ref`, `indexed_at`.
2. When source changes, emit events to reindex or invalidate within scope.
3. Retrieval checks **current permissions or equivalent mechanisms meeting revocation needs** before injecting chunks into prompts.
4. Use `STALE`, `PENDING_REINDEX`, or block when critical freshness cannot be confirmed.
5. Synchronize deletions across vectors, search, caches, and managed copies.
6. Minimize context data; never feed all of a user's chunks into the model just in case they relate.
7. Separate **source data** from **speculative model outputs**, requiring citations and verification for high-stakes decisions.

**Never treat embeddings as automatically anonymous or stripped of labels.** Label and ACL consistency is a direct security concern.

## 22. Logging and observing consistency without exposing data

Reconciliation needs telemetry: event lag, mismatch counts, retry counts, version gaps, job durations, outcomes. Yet logging full "before and after" objects creates extra sensitive data copies.

A safer audit event:

~~~json
{
  "event_name": "data_consistency_mismatch_detected",
  "asset_ref": "booking/appointments",
  "source_system": "booking-service",
  "target_system": "booking-search-index",
  "rule_id": "APPOINTMENT_STATUS_VERSION_MATCH",
  "rule_version": 3,
  "mismatch_count": 7,
  "source_cutoff": "2026-11-30T08:00:00Z",
  "severity": "needs_review",
  "investigation_ref": "quality-case-demo-27"
}
~~~

Values are simulated. References, counts, and timestamps can still become sensitive when linked to small groups; classify/audit/retain per purpose.

### 22.1. What not to log

- Full request/response bodies and customer profiles.
- Before/after values of emails, ID numbers, tokens, or passwords.
- SQL parameters carrying sensitive values.
- Raw rejected events in DLQ error logs.
- Full document/chunk content in reindex failure messages.
- Unprotected hashes used as durable user identifiers.

Enforce a **structured event allowlist** at producers, validate at collectors, and test error paths too. Do not rely solely on post-hoc masking after data already reached log stores or vendors.

## 23. Handling an impactful inconsistency

Example: support discovers a profile changed email, yet the notification worker sent a confirmation to the old address.

### 23.1. Response sequence

1. **Assess impact:** was it sent to an unauthorized address? What sensitive data did the message contain?
2. **Stop further exposure:** pause faulty sending paths, fix source lookup, or add pre-send checks.
3. **Verify authoritative source:** change history, scope, and effective timestamp.
4. **Locate copies:** notification caches, queues, retries, exports, logs, and vendor systems.
5. **Classify root cause:** stale cache, late event, bad overwrite, mapper reading old field, race condition, or source input bug.
6. **Security/privacy incident assessment:** coordinate with security/privacy/legal if exposure likely occurred; never unilaterally dismiss notification duties.
7. **Remediate:** update caches/queues with right version; recall or handle controllable copies.
8. **Reconcile:** verify consumers reached expected state and stopped using stale data.
9. **Prevent:** regression tests, lag alerts, contract/consumer fixes, and clear owners.
10. **Close case:** document evidence and any recipients/copies that cannot be fully verified.

Do not run "update all emails to match the latest record" without clarifying which systems hold **current values** versus **point-in-time historical truth**. History does not necessarily need rewriting to match current state.

### 23.2. Editing personal info requires proper scope

When inaccurate user data is found, check source, requester authority, processing conditions, and impact on copies and derived decisions. Fixing data is **not** an excuse to expand processing or create out-of-purpose exports.

## 24. Testing data consistency from unit to end-to-end

| Category | Scenario | Expected outcome |
|---|---|---|
| **Schema validity** | Event status outside approved enum | Reject/quarantine safely, no guessed mapping |
| **Business invariant** | COMPLETED lacks completed_at per rule | Detected, no fabricated timestamp |
| **Referential integrity** | Ticket references missing customer | Detected and routed to repair |
| **Cross-tenant** | Record combines Tenant A and B data | Blocked, metadata audited, no raw leak |
| **Semantic mapping** | DONE maps to COMPLETED | Versioned mapping accurate |
| **Timezone** | UTC and local represent same instant | No false mismatch alert |
| **Null semantics** | Unknown vs. not-applicable | Not auto-collapsed to empty string |
| **Freshness** | Replica lags past bounded lag | Alerted, appropriate read source selected |
| **Read-your-writes** | User updates then immediately reads | Sees result per API guarantee |
| **Outbox atomicity** | DB commits, publisher fails | Outbox retains event for retry |
| **Duplicate events** | Broker delivers event twice | No duplicate side effects |
| **Out-of-order** | Version 19 arrives before 18 | Newer version not overwritten by old |
| **Version gap** | Missing version 18 | Reconciled or held per policy |
| **Concurrent writes** | Two tasks edit same record | Conflict detected, invariants preserved |
| **Unknown producer** | Event lacks trusted provenance | Update not applied to source/copies |
| **Contract drift** | Producer adds sensitive field | Consumer does not ingest raw field |
| **CDC privacy** | Secret column added to source | CDC/connector omits out-of-scope field |
| **Cache stale** | Contact changes, cache holds old copy | Refreshed/revoked per freshness requirement |
| **Recipient scope** | New consumer subscribes to topic | Receives no out-of-purpose payload |
| **Classification drift** | Copy loses source label | Processing restricted and reviewed |
| **Label downgrade** | Consumer marks SECRET as INTERNAL | Unauthorized downgrade blocked |
| **ACL revocation** | Ticket changes assignee | Former assignee cannot retrieve content |
| **Policy cache** | Narrowed permissions while worker caches old policy | No access beyond current boundary |
| **Export state** | Vendor gets outdated version | Detected, handled per DSA/purpose |
| **Retention anchor** | created_at vs. closed_at | TTL follows approved anchor |
| **Deletion old event** | Stale UPDATE arrives after DELETE | Record not resurrected |
| **Search indexing** | Source edited while index holds old content | Lag metric and reindex/guard |
| **RAG ACL** | User A queries User B's document | Chunks filtered out before prompt |
| **AI stale answer** | Source document updates version | Stale copy blocked when freshness critical |
| **Backup restore** | Snapshot contains deleted data/permissions | Newer decisions reapplied before serving |
| **Reconciliation counts** | Same cutoff/scope yet counts differ | Discrepancy detected and classified |
| **Data repair audit** | Bulk repair job | Approval, job ID, counts, policy version logged |
| **Test data** | Staging copies production | Raw copies blocked outside scope |
| **Partial failure** | DB updated, index update fails | Not marked COMPLETE; retried and reported |
| **Log canary** | Synthetic error event holds secret | Value never reaches collector/backend |

### 24.1. Unit tests are not enough

An `isEventNewer()` unit test can pass while the consumer still logs full payloads before calling that function. Integration tests are needed for:

- Database transactions and outbox.
- Producer event schemas and broker payloads.
- Consumer state after duplicates/out-of-order.
- Search/BI/data lake post-transformation.
- Authorization at APIs and RAG retrieval.
- Logging, metrics, retries, and DLQs.
- Deletion/retention propagation and backup restores.
- Error detection at real sinks, not just mocks.

Use synthetic/canary data, never real tokens or sensitive record copies in tests.

## 25. Measurement metrics and data quality SLOs

A consistency program should track quality by **risk and purpose**, not raw error counts alone.

| KPI/SLO | Suggested definition | Caveats |
|---|---|---|
| **Consistency rule pass rate** | Ratio of records/assets satisfying invariants in review scope | Broad grouping can hide critical defects |
| **Mismatch rate** | Discrepancies over total compared records at same cutoff/scope | Compare normalized semantic equivalents |
| **Propagation lag** | Time from source commit to downstream applied | Track by percentile and workload |
| **Unresolved conflict backlog** | Conflicts lacking owners/decisions | Prioritize by risk |
| **Stale event rejected** | Count of old events blocked from overwriting | High count is not always bad |
| **Duplicate side-effect rate** | Unintended duplicate business effects | Keep near business-appropriate target |
| **Unknown provenance count** | Assets or events lacking trusted source | Block sensitive usage |
| **Label/version drift** | Copies with wrong label or policy version | Include search and exports |
| **ACL propagation delay** | Latency for permission revocation across read paths | Risk-prioritized assessment |
| **Deletion verification coverage** | Ratio of scoped copies verified handled | Never treat unverified as PASS |
| **Restore inconsistency incidents** | Old data/permissions resurfacing after restore | Requires drills |
| **Data repair completion** | Ratio of repair jobs with evidence and owners | Report PARTIAL accurately |
| **Contracts with versioning** | Ratio of events/APIs/data products with contracts/owners | Preventive metric |
| **Sensitive-data leak in diagnostics** | Detections of sensitive payloads in logs/traces/tests | Combine scanning and schema controls |

No single SLO threshold fits all use cases. 99% accuracy on summary reports may be inadequate for viewing secret records. **Tier targets by classification, impact, recipient, and operation type.**

### 25.1. Do not create extra sensitive data while measuring quality

A quality dashboard should never export email lists or raw tickets just to illustrate errors. Favor counts, rule IDs, protected event refs, statistical distributions, and links to authorized review workflows. Linkable metadata still requires proper classification and retention.

## 26. Governance: who owns consistency?

| Role | Responsibility |
|---|---|
| **Data/business owner** | Business rules, purposes, sources of truth, and edits affecting business |
| **Data steward/quality owner** | Data contracts, taxonomies, quality dimensions, rule catalogs, tracking drift |
| **Engineering/service owner** | Schemas, constraints, APIs, outbox/CDC, consumer idempotency, reconciliation, fixes |
| **Security owner** | Labels, permissions, cross-tenant, DLP, repair access, policy-drift impacts |
| **Privacy/legal/compliance** | Processing conditions, correction/deletion obligations, hold exceptions, individual-impact response |
| **Platform/SRE** | Lag, retries, DLQs, backups/restores, reliability, alerts |
| **Analytics/AI owner** | Metric definitions, cutoffs, index freshness, RAG ACLs, deletion sync |
| **Vendor/recipient owner** | Contracts, data scope, change handling, recipient processing evidence |

### 26.1. When must consistency rules be re-reviewed?

- Adding fields, enums, business statuses, or mappings.
- Changing source of truth, vendor, CRM, or storage systems.
- Adding event consumers, CDC connectors, or data products.
- Splitting a monolith into microservices or changing protocols.
- Changing classification taxonomy, purposes, permissions, or retention.
- Changing timezones, reporting period logic, units, or currencies.
- Using data for AI/RAG, adding corpora or model endpoints.
- Incidents involving wrong recipients, out-of-scope access, or failed deletions.
- Changing backup/restore, replication, or disaster recovery policies.

Every major change should have a **schema/contract version, downstream impact assessment, owner, tests, and migration plan**. Renaming a field without reviewing consumers can break mappings even when the producer works fine.

## 27. Common pitfalls

1. **Confusing consistency with accuracy.** Two copies that are both wrong are still consistent.
2. **Applying raw string equality across differing timezones, units, or formats.**
3. **Failing to designate sources of truth by attribute and domain.**
4. **Assuming ACID transactions synchronize every microservice.**
5. **Assuming eventual consistency guarantees correctness within seconds** without mechanisms or SLOs.
6. **Using last-write-wins for all data**, including permissions/deletions and critical personal data.
7. **Not versioning events or data contracts.**
8. **Not handling duplicate, late, and out-of-order events.**
9. **Assuming outbox gives end-to-end exactly-once.**
10. **Reading full tables and filtering in the UI**, multiplying unneeded data and copies.
11. **Reconciling by exporting all personal data** when counts and metadata suffice.
12. **Treating unprotected email hashes as anonymous data.**
13. **Syncing values while dropping classification or purpose restrictions.**
14. **Revoking permissions in UI only, not in APIs, search indexes, or RAG.**
15. **Deleting at source without tombstones**, letting stale events recreate records.
16. **Checking only the primary DB after deletion**, ignoring backups, vendors, tests, and indexes.
17. **Failing to define metric cutoffs and timezones**, causing valid reports to look contradictory.
18. **Treating AI outputs as sources of truth** without verifying evidence.
19. **Lacking PARTIAL status when downstream repairs fail.**
20. **Ignoring historical data valid at past points in time** and overwriting everything with current state.
21. **Omitting cross-tenant and actor permission checks** in reconciliation jobs.
22. **Logging raw before/after records**, turning a quality task into a data incident.
23. **Forgetting policy caches and restores** after protection scopes narrow.
24. **Measuring overall record match rates without impact weighting**, hiding critical permission bugs inside millions of trivial records.
25. **Auto-editing sensitive data without owners or verification**, introducing fresh errors.
26. **Ignoring retention on repair/evidence records**, turning evidence into an unnecessary data store.

## 28. Practice exercise: consistency for a booking system

**Hypothetical context:** A platform uses Spring Boot, PostgreSQL, Redis, a message broker, a data warehouse, a notification API, logs/traces, object storage, backups, and a RAG chatbot. Source data includes:

~~~text
appointments(
    appointment_id,
    tenant_id,
    status,
    source_version,
    appointment_time,
    completed_at,
    contact_ref,
    notes
)
~~~

A contact table in a separate service stores current emails. A search index holds support tickets, BI has monthly metrics, and a support vendor receives diagnostic datasets. The system uses PUBLIC/INTERNAL/CONFIDENTIAL/SECRET labels under an approved internal taxonomy.

Operations uncovers these issues:

- Users change emails, yet notification workers use old emails.
- Status event version 18 arrives **after** version 19.
- BI reports 1,002 completed appointments while the database reports 1,000 due to differing cutoffs.
- A support agent whose permissions were revoked can still find a chunk in RAG.
- An export from a CONFIDENTIAL source lacks a label.
- A deleted record reappears when a backup is restored.
- A CDC connector sends `notes` to a topic that does not need it.

### Task 1 — Concepts

Explain why consistency differs from accuracy and validity. Give an example of two values that are both wrong yet consistent, and a pair of differing timestamp strings representing the same instant.

### Task 2 — Invariants

Write at least **six invariants** covering business status, tenant isolation, version monotonicity, export field scope, label propagation, and deletion consistency. State scope and exceptions.

### Task 3 — Source of truth

Build an attribute source-of-truth table for: status, contact, assignment, classification, purpose, retention, and deletion. Define owners and fallback read sources when copies lag.

### Task 4 — Data contract

Design YAML for `appointment_status_changed` with event ID, source version, tenant scope, schema version, status, policy refs, consumer purpose, and retention. Exclude email/notes when consumers do not need them.

### Task 5 — Outbox and idempotency

Describe writing state and outbox in the same transaction. Write consumer pseudocode preventing duplicates and out-of-order overwrites. Explain why publisher retries can still emit events twice.

### Task 6 — Reconciliation

Design a tenant/cutoff-scoped reconciliation job prioritizing counts and metadata, using detailed records only when needed and authorized. Distinguish temporary lag from broken mapping or data loss.

### Task 7 — Analytics

Propose a metric contract for `completed_appointments_monthly`: time anchor, timezone, cutoff, status mapping, test data exclusion, and version. Explain how two dashboards can differ while each computes rightly under its own definition.

### Task 8 — Policy consistency

Explain how to ensure exports preserve labels and processing conditions. Design RAG ACL checks **before** chunks enter prompts; handle stale policy caches and unlabeled sources.

### Task 9 — Deletion/restore

Diagram deletion decision → primary → replica/cache/index → vendor → backup. Use tombstones/versions to stop stale updates from resurrecting records. Explain post-restore verification before reopening service.

### Task 10 — Incident

Draft a runbook when an old email was sent to an inappropriate recipient: halting further sends, containment, verification, privacy/security assessment, handling copies, and regression tests.

### Task 11 — Testing

Write at least **15 tests** covering positive/negative cases: schema drift, duplicates, reversed order, version gaps, stale caches, cross-tenant, event ACLs, policy labels, retention, deletion, RAG, log canaries, vendors, restores, and partial repairs.

### Task 12 — Metrics and governance

Propose risk-tiered KPIs/SLOs: mismatch rate, propagation lag, ACL revocation delay, label drift, deletion verification coverage, repair backlog. Assign data owner, steward, engineering, security, privacy/legal, and vendor owner.

### Solution hints

- Never pick the "later arriving" source without knowing authority and time semantics.
- An event reference and version often suffice for consumers without broadcasting full payloads.
- For BI, verify matching cutoffs, timezones, and metric contracts before calling data wrong.
- For permissions and deletions, design latency tolerances by risk—do not equate them with dashboard lag.
- When fixing consistency, never create extra out-of-purpose personal data dumps.
- DELETE/tombstone events must prevent stale events or restores from resurrecting records.

## 29. Data consistency acceptance checklist

- [ ] Every data domain has semantic rules, an owner, and an authoritative source.
- [ ] Invariants are defined with scope, exceptions, and verification checks.
- [ ] Data contracts specify schema/version, units, timezones, NULL semantics, and classification.
- [ ] APIs/backends check tenant, purpose, and field/record scope before reads/writes.
- [ ] Unneeded data is not automatically copied via events/CDC/exports.
- [ ] Consumers handle duplicates, stale events, and out-of-order delivery by version.
- [ ] Retry/DLQ mechanisms and reconciliation handle dropped or failed events.
- [ ] Sensitive operations do not rely on insufficiently fresh ACL/permission snapshots.
- [ ] Classification/purpose/recipient restrictions have provenance and persist on derived assets.
- [ ] ETL/BI use aligned metric contracts, cutoffs, and timezones when comparing numbers.
- [ ] Search/RAG check appropriate ACLs and freshness prior to retrieval.
- [ ] Retention and deletion decisions propagate to scoped copies.
- [ ] Tombstones/restore guards prevent deleted data from returning to active flows.
- [ ] Repair workflows have owners, approvals, dry runs, checkpoints, retries, and evidence.
- [ ] Reconciliation never logs raw sensitive data to logs, tickets, or CI.
- [ ] End-to-end tests cover events, caches, databases, analytics, logs, RAG, and vendors.
- [ ] KPIs measure lag and impact, not solely record match percentages.
- [ ] Unresolved discrepancies have clear owners and statuses.
- [ ] Schema, purpose, retention, or classification changes trigger re-reviews.
- [ ] Backup restore drills verify permissions and deletions before serving again.

**Takeaway:** *Data consistency* is verifiable alignment across **meaning, values, states, relationships, versions, and handling policies** in the right context and time. It does not equal data accuracy, is not merely ACID transactions, and does not mandate every copy be instantaneously identical. For sensitive data, maintain **sources of truth, data contracts, purpose limits, labels, permissions, retention, and deletion** across systems. Versioning, idempotency, reconciliation, minimal telemetry, and end-to-end testing detect and fix drift without creating extra data or expanding processing beyond authority.
