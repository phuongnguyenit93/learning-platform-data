# Purpose-Driven Data Flow Audits: Privacy by Design from Collection to Deletion

A booking service needs a customer's phone number to send confirmation alerts. Months later, an analytics team finds those phone numbers in the data warehouse and proposes training a purchase-prediction model, then sending a "high-potential customer" list to an ad provider. The data is already stored, the read API is authorized, and every link uses TLS. **None of that proves the new usage flow matches the authorized purpose.** Data collected for *appointment alerts* may have drifted into *individual profiling and advertising* without evaluating processing basis, user expectations, controls, recipient scope, retention, or risk.

**Purpose-driven data flow auditing** is the process of defining, modeling, and verifying whether **every collection, transmission, read, transformation, join, storage, sharing, reuse, and deletion** of data serves a **specific, defined, and permitted processing purpose**. Privacy by Design does not stop at privacy notices or consent banners; it must manifest as **architectural decisions, trust boundaries, data rules, enforceable permissions, audit logs, and tests** across the full lifecycle.

This lesson belongs to the **Privacy by design** chapter of the **Secure Design Principles** module (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). It connects directly to module objectives: applying **least privilege, secure defaults, defense in depth, fail secure**, defining trust boundaries, shrinking attack surfaces, and reviewing architectural choices pre-deployment. Assigned `SPECIAL_NOTE` is empty; no additional constraints apply outside this scope.

**After this lesson, learners can:** author purpose specifications; build Data Flow Diagrams (DFDs) mapped to purposes and party roles; compile data inventories and lineage; distinguish purpose, processing basis, consent, and technical access permissions; detect off-purpose reuse flows; design purpose-aware policies and PEP/PDP enforcement; govern retention, deletion, backups, analytics, derived data, AI, and third parties; and craft acceptance criteria, tests, ADRs, and incident runbooks.

> **Scope:** This is a system design lesson, not legal advice. Processing purposes, legal bases, consent, retention durations, data subject rights, and cross-border transfers must be reviewed against applicable laws, contracts, and real context with qualified authorities. Never assume consent is the right or mandatory basis for every activity.

## 1. What Is a Purpose-Driven Data Flow?

A *data flow* comprises **data source → processing component → transformation → storage/recipient → processing purpose → retention/deletion condition**. Auditing by purpose asks **"why must this data flow exist?"** on every edge of the diagram, rather than checking solely whether a service holds table read access.

### Example with a Booking System

| Data Flow | Illustrative Purpose | Preliminary Assessment |
| --- | --- | --- |
| Booking form → Booking API → database | Create and manage appointments | Likely necessary if fields are minimized |
| Phone number → Notification Worker → SMS provider | Send confirmations and reminders | Requires scoped content, recipient, contract, and retention |
| Booking events → aggregated operational metrics | Monitor availability and errors | Can use less identifiable data; assess separate purpose |
| Profiles/phones → data warehouse for personal segmentation | Predict customer preferences | **Different purpose**; must be assessed before creating flow |
| Phone number → advertising platform | Ad targeting | New recipient and purpose; invalid merely because "data exists" |
| Booking records → protected backups | Service recovery | Recovery purpose and retention/key/restore scope must be documented |

**Purpose is not a decorative label.** If `purpose=booking` appears only in docs while every service account runs `SELECT * FROM customers` and exports freely, verifiable purpose limitation does not exist.

### One Flow Can Serve Multiple Purposes

For instance, a `paymentEvent` may support **completing transactions**, **accounting**, **fraud detection**, and **applicable retention obligations**. Never collapse all of them under a generic `BUSINESS` label: each purpose demands distinct **minimum fields, consumers, retention, access policies, and legal reviews**. One purpose may legitimately continue while another stops, depending on real permissions and processing bases.

## 2. Distinguishing Purpose, Legal Basis, Consent, Access Permission, and Policy

Related concepts that **never substitute for one another**:

| Concept | Question Answered | Mistake to Avoid |
| --- | --- | --- |
| **Purpose** | Why is data processed, and for what concrete outcome? | Vague "internal use" or "improve services" across all flows |
| **Processing basis / condition** | Under what legal condition, obligation, or basis may processing proceed? | Treating technical access or any consent checkbox as sufficient basis |
| **Consent** *(when applicable)* | How did the subject express choice for a specific activity? | Bundling multiple purposes, pre-checked boxes, lacking withdrawal paths |
| **Access authorization** | Which actor/workload may read, edit, or transfer this data/action? | Assuming `SELECT` grants license for arbitrary purposes |
| **Data processing policy** | Which technical rules, data classes, recipients, durations, and duties apply? | Leaving policies in docs without runtime enforcement |
| **Data subject preference** | What did the user choose or decline, and is it still valid? | Using one shared boolean across marketing, analytics, sharing, and profiling |
| **Contract / processor instruction** | What may recipients do under agreements, roles, and limits? | Assuming holding an API key grants reuse rights |

### Minimum Purpose Specification

A purpose can be specified as:

```yaml
# Illustrative purpose spec, NOT legal advice or live policy config.
purposeId: booking.reminder
version: 3
description: "Send appointment reminders to booking users"
owner: booking-product
dataCategories:
  - contact.phone
  - booking.start_time
allowedOperations:
  - read
  - render_notification
  - send_via_approved_processor
recipients:
  - approved-notification-provider
minimumFields:
  - phone
  - appointment_start_time
retentionProfile: reminder-operational-short
legalReviewRef: review-opaque-17
controls:
  requireVerifiedBooking: true
  denySecondaryMarketingUse: true
```

This config object only captures **intended specification**; it does not prove a vendor contract is signed, a basis is valid, retention is accurate, or controls run properly. Those require qualified sign-off and separate verification evidence.

### Purpose Compatibility on Reuse

Not every new purpose requires fresh consent, nor is every internal purpose automatically compatible. Compatibility evaluations weigh **connection to original purpose, collection context, reasonable expectations, data sensitivity, potential consequences, safeguards, legal conditions, and applicable obligations**. Engineering must never declare **"all purposes relate to our product, so Permit."**

## 3. Data Inventory: Knowing Where Data Actually Lives

You cannot audit data flows using only the `users` table in the application database. Data spreads across **caches, topics/queues, DLQs, object storage, search indexes, notebooks, warehouses, logs, traces, crash dumps, model feature stores, backups, exports, tickets, and vendor systems**.

### Inventory by Data Asset

| Attribute | Meaning |
| --- | --- |
| `assetId`, owner, steward | Who owns the source and approves changes? |
| Source, collection channel | User-entered, system-inferred, partner-supplied, or imported? |
| Data categories / classification | PII, financial, Restricted, metadata, content, children's data if any? |
| Subject / tenant scope | Who owns it; to which individuals or tenants can it link? |
| Declared purposes | Which purposes are defined and approved? |
| Allowed processing / recipients | Who reads, transforms, or shares, and via which actions? |
| Data stores / copies | DBs, indexes, caches, exports, logs, warehouses, backups, third parties |
| Derived outputs | Aggregates, scores, segments, embeddings, model artifacts |
| Retention / deletion | Keep/delete triggers, legal holds, backlogs, backup restores |
| Transfer boundaries | Service trust boundaries, tenants, regions, organizations, vendors |
| Security controls | IAM, PEPs, encryption, pseudonymization, audits, DLP |
| Evidence / version | DFD version, DPIA/risk review where applicable, test outcomes |

### Inventory by Flow Edge

Never stop at "Dataset A lives in warehouse B." Document **edges**: which producer, trigger, fields, transforms, purpose ID, receiver, scope, retention, and confirmation that data reaches the receiver.

### Example Flow Record

```json
{
  "flowId": "flow-booking-reminder-02",
  "sourceAsset": "booking-store",
  "sourceService": "booking-api",
  "destinationService": "reminder-worker",
  "fields": ["phone", "appointment_start_time"],
  "purposeId": "booking.reminder",
  "operation": "render_and_send",
  "recipientClass": "approved-sms-processor",
  "tenantScope": "single-booking-tenant",
  "retentionProfile": "reminder-operational-short",
  "flowVersion": 3
}
```

### Unknown Flows Must Never Be Treated as Safe

A legacy job reading `customers` without an owner or purpose is an **inventory gap**, never legalized by tagging `purpose=analytics`. Follow **discover → classify → review → restrict/quarantine → decide** based on risk; never blindly delete records serving valid obligations without assessment.

## 4. DFDs and Trust Boundaries: Binding Purpose to Every Edge

```mermaid
flowchart TD
    USER["Data subject / user"] --> UI["Booking UI: notices & choices"]
    UI --> API["Booking API: verified identity + purpose-aware validation"]
    API --> DB[("Transactional booking store")]
    DB --> PEP["Data access gateway / PEP"]
    PEP --> REM["Reminder worker: booking.reminder"]
    REM --> SMS["Approved notification processor"]
    PEP --> SEC["Security fraud workflow: security.fraud_detection"]
    PEP --> ANA["Analytics transform: approved metrics purpose"]
    ANA --> AGG[("Minimized aggregates")]
    PEP -.-> MKT["Marketing activation: separate purpose review"]
    DB --> BAK[("Encrypted backup + lifecycle")]
    DB -.-> LOG["Safe operational/audit event projection"]
    REG["Purpose registry / legal & privacy review"] --> PEP
    REG --> REM
    REG --> SEC
    REG --> ANA
    AUDIT[("Purpose/flow access audit")] -.-> PEP
    AUDIT -.-> SMS
    AUDIT -.-> ANA
```

**The dashed line to marketing** indicates a flow not permitted by default: it requires formal review and controls before becoming an active pipeline.

### Boundaries to Inspect

1. **User → UI/API:** are purpose notices, choices, mandatory/optional fields, and controls clear?
2. **API → transactional store:** are unneeded fields persisted, or raw requests/headers accidentally saved?
3. **Store → internal consumers:** do principals hold scope for **this purpose/action/dataset**, or share generic DB credentials?
4. **Service → queue/event bus:** do messages carry minimal fields and purpose context, or broadcast full profiles to all subscribers?
5. **Service → analytics/AI:** do transforms alter usage intent, create linkable outputs, or enable re-identification/profiling?
6. **Organization → processor/vendor:** are party roles, contracts, transfers, retention, and onward sharing approved?
7. **Tenant A → tenant B:** could leaks occur via shared indexes, dashboards, caches, train/test sets, or exports?
8. **Live store → backup/log/DR:** do copies preserve classification, scope, and deletion/restore reconciliation?
9. **Policy/control plane → runtime:** who can add consumers, alter purposes, disable field filters, or reroute destinations?

### Technical Decisions Do Not Prove Lawfulness

A PEP may return `PERMIT` when `purposeId=booking.reminder` and scopes match, yet if the purpose registry is wrong or an activity lacks legal preconditions, technical enforcement does not legitimize it. **Legal/privacy reviews** and **runtime controls** must connect via IDs, versions, and evidence so the two systems never tell conflicting truths.

## 5. Data Categories, Derived Data, and Linkability

Purpose limits apply to **raw inputs, metadata, transforms, inferences, and copies**—not solely fields named `personalData`.

| Category | Examples | Reuse Risks |
| --- | --- | --- |
| **Direct identifiers** | Name, email, phone number | Direct contact, re-identification, cross-context linking |
| **Indirect identifiers** | User ID, device ID, IP, booking ref | Combining with mappings identifies individuals |
| **Transaction data** | Appointment slot, amount, order contents | Reveals behavior, finances, or health by context |
| **Location/behavior** | Device location, clickstream, usage logs | Profiling, inferring sensitive attributes |
| **Derived scores** | Fraud score, churn prediction, credit/health risk | Often remains personal data; affects real decisions |
| **Embeddings/features** | Vectors built from text or behavior | Can memorize info, link users, or leak via retrieval |
| **Aggregates** | Transaction counts by group/hour | Small cohorts or repeated queries disclose individuals |
| **Log/trace metadata** | `PrincipalRef`, `documentRef`, `requestId` | Joins reveal individual usage journeys |
| **Backups/snapshots/exports** | Point-in-time historical copies | Purpose, choices, and deletion states may be stale |

### Hashing Does Not Equal Anonymization

Unkeyed email hashes fall to dictionary attacks; keyed HMAC resists brute force yet remains **linkable**, and keys/mappings remain sensitive assets. Pseudonymization curbs risk when scoped accurately, yet never cancels purpose, retention, or subject rights obligations.

### Output-Level Data Minimization

Reports may only need **counts** instead of raw rows; support chatbots need status rather than full histories; fraud detectors need **approved features** rather than blanket access to all text or medical records. Aggregates can still leak through tiny cohorts, so inspect **cohort thresholds, repeated queries, dataset joins, and viewer permissions**.

## 6. Security and Privacy Invariants for Purpose-Bound Data Flows

The invariants below are **enforceable or verifiable contracts**, not slogans pasted onto privacy notices.

> **PB-01 — Declared purpose:** Every processing flow carries a purpose ID/version, owner, and specific description before entering production; unknown purpose never defaults to `internal use`.

> **PB-02 — Purpose legitimacy:** Processing basis/condition assessments, notices, and subject rights are decided case-by-case by authorized owners; implementations never infer legitimacy from one generic checkbox.

> **PB-03 — Data minimization:** Collect, transmit, and store only fields and granularity needed for the given purpose; producers never broadcast full objects for consumer convenience.

> **PB-04 — Purpose-specific authorization:** Access decisions bind verified principal/workload, data asset/classification, action, purpose, tenant/scope, and recipient; table read access never grants blanket reuse.

> **PB-05 — Provenance and lineage:** Data carries origin, transforms/lineage, purpose, and recipients sufficient to trace critical copies and derived outputs in the threat model.

> **PB-06 — No silent secondary use:** New purposes, consumers, ML/analytics uses, or shares require review, valid conditions, and versioned changes prior to execution.

> **PB-07 — Trusted scope:** Tenant, resource ownership, purpose grants, consent/preference states, and processor identities are server-verified; client-supplied `purpose` never confers authority.

> **PB-08 — Cross-tenant isolation:** No flow, query, feature, aggregate, cache, export, or recipient lets Tenant A actors view Tenant B data off-policy.

> **PB-09 — Lifecycle and deletion:** Purpose- and asset-specific retention, deletion, and holds are enforced across caches, archives, backups, vendors, and in-scope derived data.

> **PB-10 — Recipient governance:** Internal and external recipients are identified and constrained on operations, onward transfers, regions, and retention per applicable decisions.

> **PB-11 — Privacy-safe observability:** Audits prove who processed data for what purpose using minimal references/codes without copying raw PII or secrets into logs.

> **PB-12 — Fail secure:** Unreachable purpose registries, PEPs, missing proofs, or unavailable preference authorities never fail open to `Permit`, `"marketing default"`, or raw exports.

> **PB-13 — Change control:** Edits to purposes, schemas, topics, IAM, consent mappings, retention, vendor routes, or ETL/AI pipelines undergo impact review.

> **PB-14 — Time and version aware:** Decisions evaluate current purpose, policy, preference, and grant states at execution time; queue lags, replays, and stale caches never enable off-purpose use.

> **PB-15 — Controlled transformation:** Transforms, joins, and downstream aggregates/models never erase obligations while outputs stay linkable or impact individuals.

> **PB-16 — Verifiable subject controls:** Active choices and rights requests drive state transitions, propagation, audits, and checks—not mere UI toggles.

> **PB-17 — Least-privilege recovery:** Restores, backups, and incident workflows never resurrect banned flows or revoked privileges; recovery enforces scoped purpose and reconciliation.

> **PB-18 — Bounded blast radius:** Failure in one purpose grant, connector, or tenant cannot trigger org-wide bulk exfiltration.

> **PB-19 — Data accuracy and quality:** Data serving a purpose stays accurate and fresh commensurate with impact; corrections propagate to eligible receivers.

> **PB-20 — Evidence rather than checkbox:** A flow passes only with review records, runtime enforcement, negative/positive tests, and verified outputs/side effects.

### Mapping Preventive, Detective, and Corrective Controls

| Layer | Function | Examples |
| --- | --- | --- |
| **Preventive** | Block off-purpose flows | Field allowlists, PEPs, scoped identities, approved recipients, no-raw exports |
| **Detective** | Spot unknown flows/consumers/fields | Lineage diffs, flow monitoring, audits, DLP alerts, canary tests |
| **Corrective** | Halt, fix, or contain harm | Revoke grants, pause pipelines, notify vendors, deletion/rectification workflows |
| **Recovery** | Restore accurate state and evidence | Controlled restores + current preference/deletion reconciliation |

**Invariants need both rationale and verification.** PB-04 is not satisfied merely because JSON contains `purposeId`; tests must run with real sandbox service credentials and prove unauthorized flows **produce zero output**, including via alternate APIs.

## 7. Purpose-Aware Access Policy: Binding Actor, Action, Dataset, and Purpose

**Access control** asks: "Can Service X read Dataset Y?" Purpose-aware control adds: **"Read for what purpose, which exact fields, going where, and under what obligations?"**

### Context-Driven Decision

```text
authorizeDataFlow(
  verifiedWorkloadIdentity,
  dataAssetRef,
  dataSubjectOrTenantScope,
  declaredPurposeIdAndVersion,
  processingAction,
  fieldProjection,
  recipientIdentity,
  destination,
  policyAndPreferenceSnapshot
) -> PERMIT | DENY | INDETERMINATE
```

For sensitive actions, `INDETERMINATE` or missing rules must never resolve to `PERMIT`. Allowed continuation during dependency outages must be defined per **purpose and operation**, never via a blanket `failOpen=true`.

### Illustrative Permitted Flow

```text
verifiedWorkload = reminder-worker
asset = bookings.contact
purpose = booking.reminder.v3
action = send_notification
fields = [phone, appointment_start_time]
recipient = approved-sms-processor
tenantScope = booking's verified tenant
grant = active, scoped, not expired
decision = PERMIT
```

### Denied Flow

```text
verifiedWorkload = marketing-batch
asset = bookings.contact
purpose = booking.reminder.v3      # Attempts to borrow an older purpose name.
action = export_audience
fields = [phone, full_name, all_history]
recipient = unregistered-ad-platform
decision = DENY
```

Even when `marketing-batch` passes the exact string `booking.reminder.v3`, **workload, action, fields, and recipient mismatch** the grant. Systems must never authorize merely by matching caller-supplied `purposeId` strings.

### PEP / PDP / PIP for Data Flows

- **PEP:** enforces at APIs, data access services, warehouse queries, event consumers, export workers, storage, and vendor connectors.
- **PDP:** combines policies across purpose, identity, action, data classification, subject preferences, tenant, and recipient.
- **PIP:** authoritative sources for asset owners, tenants, classifications, purpose grants, choice states, contracts/recipient registries, and retention states.
- **PAP:** governs policy and purpose edits via reviews, versioning, and controlled rollouts.
- **Audit/evidence:** logs decisions, sources, policy versions, and actual transfers with minimal data.

A DB `READ` never proves a service's **actual runtime purpose**. Combine **task-separated workload identities, output/destination limits, event/data lineage, and governance**. Purpose-aware flags work only if actors cannot trivially spoof another purpose.

## 8. Lineage: Mapping Origin to Outputs and Recipients

Purpose flow audits face a classic challenge: data traversing **joins, projections, aggregations, enrichments, queues, batches, ML features, and exports** rarely keeps its original schema. Asking "is there an `email` column?" stops working.

### Lineage Graph Example

```mermaid
flowchart LR
    USER["User-provided contact"] --> COL[("Booking database")]
    COL --> EVT["booking.created event"]
    EVT --> REM["Reminder worker"]
    REM --> SMS["SMS provider"]
    COL --> ETL["ETL: behavioral feature extraction"]
    ETL --> WH[("Analytics warehouse")]
    WH --> SCORE["Prediction scores"]
    SCORE --> CRM["CRM / segmentation"]
    CRM --> EXPORT["Third-party audience export"]
    COL --> BACKUP[("Backup snapshot")]
```

Every edge requires metadata for **purpose, source, fields/classification, transform, recipient, legal/privacy review, access scope, retention, and evidence**. If `ETL → warehouse` was approved solely for aggregated product analytics, extending it to `CRM → audience export` carries zero implicit permission even though the warehouse holds the data.

### What Must a Lineage Record Capture?

| Attribute | Question |
| --- | --- |
| `sourceAsset` / `outputAsset` | Where is data read from, and what asset is produced? |
| `transformVersion` | Which fields are kept, joined, inferred, or dropped? |
| `purposeIds` | Which purposes are valid specifically for this transform? |
| `subjectScope` | Which subjects/tenants can appear in the output? |
| `sensitivityPropagation` | Does output stay linkable/sensitive or reduce risk sufficiently? |
| `recipientScope` | Who can view or onward-transfer the output? |
| `deletionDependency` | When source is deleted/withdrawn/corrected, how does output update? |
| `policyEvidence` | Which review/decision/test version authorized this edge? |

### Never Trust Self-Applied `anonymized` Labels

A table lacking email yet combining age, location, behavior, and timestamps remains re-identifiable via auxiliary sources. Evaluate **re-identification risk, population scope, cohort sizes, joinability, viewer permissions, and retention**, rather than accepting an `isAnonymous=true` flag as sole proof.

### Removing a Flow

Deleting `CRM export` requires tracking downstream recipients, snapshots, vendor copies, saved reports, and cached audiences it generated. **Removing a DAG edge does not delete existing outputs**; cleanup needs owners, tracking, and contracts.

## 9. Collection: Purpose, Notices, Controls, and Default-Safe UI

All processing starts at **collection, transfer receipt, or inference**. Over-collecting fields at ingestion leaves downstream controls mitigating only part of the harm.

### Purpose-Driven Form Design

A booking form might require:

- **Mandatory for booking:** slot ID, timestamp, appropriate contact method, booking identity if required by workflow.
- **Optional:** appointment notes when backed by clear purpose and controls.
- **Unnecessary by default:** full date of birth, contact lists, real-time location, multi-year purchase history, advertising IDs.

Avoid collecting fields "in case we need them later" lacking a concrete purpose.

### Purpose-Specific Notices and Choices

UIs can separate "appointment reminders" from "marketing offers," yet **choice design and processing basis must be approved contextually**; never assume every purpose uses consent. Where consent applies, copy must clarify **who processes, why, what choice exists, and how to change it** per applicable rules.

### Anti-Pattern: Collapsing All Choices into One Boolean

```json
{
  "consent": true,
  "allDataUsesAllowed": true
}
```

Such objects fail to show **which purpose, notice version, recipient, timestamp, or source**, and break when distinct processing conditions apply. Use richer models where warranted:

```json
{
  "subjectRef": "subject-opaque-12",
  "purposeId": "marketing.email",
  "noticeVersion": "notice-v6",
  "choice": "OPT_IN",
  "recordedAt": "2026-12-03T03:10:00Z",
  "source": "verified-preference-center",
  "evidenceRef": "choice-event-opaque-71"
}
```

This example **does not imply `OPT_IN` is always the right legal requirement**. Where choices exist, storage/validators must block clients from submitting `choice=OPT_IN` for others or flipping states without valid actions.

### Default-Safe Rules

- Never pre-check optional purposes where genuine choice is required.
- Never bundle "proceed with booking" into agreement for unrelated ad flows lacking valid basis.
- Never collect new fields automatically just because an SDK/library added them.
- Never capture raw forms inside error logs, session replays, or default analytics.
- If descriptions for a required choice fail to load, never substitute a default `"accept all"`.

## 10. Ingestion, Schema Validation, and Source Minimization

An approved data flow silently expands if a producer replaces `contactReference` with an entire `UserProfile`.

### Anti-Pattern: Broadcasting Full Objects

```ts
// Wrong: event broadcast to all subscribers carrying extra sensitive fields.
eventBus.publish("booking.created", {
  ...databaseCustomerRow,
  ...databaseBookingRow
});
```

### Creating Minimal Purpose-Scoped Projections

```ts
// TypeScript pseudocode: verified data from booking domain.
type ReminderEvent = Readonly<{
  schemaVersion: 3;
  purposeId: "booking.reminder";
  bookingRef: string;
  tenantRef: string;
  contactRef: string;
  appointmentStart: string;
}>;

function buildReminderEvent(
  booking: TrustedBooking,
  verifiedTenant: VerifiedTenant
): ReminderEvent {
  if (booking.tenantId !== verifiedTenant.id) {
    throw new Error("SCOPE_MISMATCH");
  }
  return {
    schemaVersion: 3,
    purposeId: "booking.reminder",
    bookingRef: booking.auditRef,
    tenantRef: verifiedTenant.auditRef,
    contactRef: booking.contactAuditRef,
    appointmentStart: booking.startIso
  };
}
```

This still requires **runtime validation and purpose-aware consumer authz**. `TrustedBooking` and `VerifiedTenant` are illustrative type names, not proof of authentication. Workers should fetch phone numbers via **scoped data access** at reminder send time instead of broadcasting plaintext phones to every topic subscriber.

### Schema Evolution Rules

When a producer adds `customerNotes` to events or warehouse ETLs:

1. Schema registry flags the new field.
2. Privacy/data owners assess classification, purpose, recipients, and retention.
3. Consumer contracts, policies, and field projections update with versions.
4. PII canary tests confirm the field never reaches unauthorized sinks.
5. Until review finishes, the field never flows downstream automatically.

**Unknown fields must be rejected or stripped appropriately**, never silently serialized into unbounded `extras` or `metadata` bags.

## 11. Storage, Access Scope, and Purpose Separation at the Data Layer

Databases do not inherently know the purpose of a SQL query. If a shared service account holds `SELECT *` across all tables, enforcing `purposeId` in the API while batch workers read tables directly invites bypasses.

### Storage and Access Patterns

| Pattern | Benefit | Conditions / Risks |
| --- | --- | --- |
| **Single DB, per-service/action grants** | Simple operations | Broad service roles can serve unreviewed purposes |
| **Purpose-scoped views/projections** | Exposes only needed fields; easy review | Must block reads on underlying tables and view bypasses |
| **Intermediary data access service** | Centralizes PEP/purpose policy and audits | Potential SPOF; protect direct DB credentials |
| **Separate datasets/indexes per purpose/tier** | Shrinks blast radius; supports distinct retention | Sync cost; must secure control-plane rights |
| **Row-/field-level controls** | Enforces tenant/subject/class scope in data | Flawed policies, superusers, or batch jobs can bypass |
| **Tokenization / opaque references** | Keeps plaintext out of queues/analytics | Mapping/token vaults need strict access and lifecycles |

### Illustrative SQL: Task-Scoped View

```sql
-- Pseudocode illustrating projection only; table/column names are synthetic.
CREATE VIEW booking_reminder_projection AS
SELECT booking_id, tenant_id, contact_ref, start_time
FROM bookings
WHERE status = 'CONFIRMED';

-- In production, never grant reminder_worker read rights on raw
-- bookings/customers tables when outside its task scope.
```

Such a view **fails as purpose protection** if `reminder_worker` still reads raw `customers` or switches roles to bypass it. Test **effective DB/IAM permissions**, including grants for jobs, admins, exports, and replicated datasets.

### Partitions and Tenant Scope

Purpose `booking.reminder` never grants permission to read appointments across all tenants. Bind every query to **verified tenant scope and resource ownership**. Multi-tenant workers may need per-job scoped grants, verified links against authoritative booking/tenant registries, and field projections.

### Caches and Search Indexes Are Data Stores Too

A record blocked at the DB yet surviving in **Redis caches, search indexes, or CDN previews** leaks through alternate routes. Policy updates must define **cache invalidation, policy-versioned keys, TTLs, and non-reuse across tenants/purposes**. Never let client-supplied `purposeId` strings read cache entries created for broader purposes.

## 12. Internal Analytics and Product Measurement: Purpose Persists in Warehouses

Analytics teams often want "all raw data for flexibility." Yet warehouses holding long-lived granular tables quickly become the **largest and most joinable copy** of personal data.

### Design Around Questions to Answer

| Analytics Question | Sufficient Data | What to Avoid by Default |
| --- | --- | --- |
| Reminder delivery success rate | Event status, service, date, counts per appropriate cohort | All phone numbers and notification contents |
| Average booking duration | Duration / bucketed time windows | Names, addresses, medical notes |
| Payment failure rate | Error class, processor state, bounded payment ref | Card numbers, raw processor payloads |
| Feature effectiveness | Event type, reviewed cohort, bounded attribution | Infinite granular clickstreams, cross-product user graphs |
| Multi-tenant usage trends | Appropriately large aggregates per contracts | Exposing tiny tenants via single-unit counts |

### Operational Analytics vs. Secondary Profiling

Some operational telemetry directly serves **service operation**, whereas building **personal profiles for marketing** is a separate purpose. Never assume shared product teams make all uses valid. Review every flow for **collection context, expectations, legal rules, data/subjects, impact, and recipients**.

### Aggregation and Small Cohorts

```text
Synthetic dashboard:
  "Appointments for rare category at branch X within one hour" = 1
```

Aggregates can let anyone knowing shift schedules **infer a specific individual**. Evaluate **group-size suppression, thresholds, differencing attacks, query caps, repeated queries, and viewer policies**. Avoid universal hard-coded group thresholds; calibrate to threat models and inference risk.

### Warehouse Purpose Policies

Define **dataset owners, permitted analyses, column projections, viewer roles, export destinations, retention, and derived lineage**. Sharing dashboards, notebooks, or CSVs must never bypass policy merely because data sits in a warehouse. When analysts need a new field, handle it as a **purpose/data change request** rather than granting `SELECT *` team-wide.

## 13. AI/ML, Embeddings, and Derived Inferences Require Dedicated Purpose Reviews

Feeding data into modeling pipelines shifts purpose subtly. A service using appointments for reminders has no implicit right to **train personal-condition predictors**, generate vectors for other teams' retrieval, or send prompts to vendor models.

### Mapping AI Data Beyond Training Sets

```mermaid
flowchart TD
    SRC[("Source transactions / documents")] --> PRE["Preprocessing: selection + minimization"]
    PRE --> FEAT[("Feature store / training dataset")]
    FEAT --> TRAIN["Model training / fine-tuning"]
    TRAIN --> MODEL[("Model artifacts / parameters")]
    SRC --> EMB["Embedding generation"]
    EMB --> VEC[("Vector index / retrieval")]
    USER["Authorized inference request"] --> RAG["Retrieval and inference PEP"]
    VEC --> RAG
    MODEL --> RAG
    RAG --> OUT["Output / logs / vendor processing"]
    GOV["Purpose registry + processing constraints"] --> PRE
    GOV --> TRAIN
    GOV --> RAG
```

### Mandatory Questions

1. **Training purpose:** is training/fine-tuning backed by its own assessed purpose and conditions?
2. **Dataset selection:** which records are excluded (deleted, expired, transaction-only)?
3. **Provider processing:** who receives prompts, completions, embeddings, or fine-tuning files, and may providers train on or onward-share them under contracts?
4. **Model artifacts:** can models/outputs memorize or leak specific records; have membership inference, model inversion, or extraction risks been evaluated?
5. **Retrieval:** do RAG/vector searches enforce **tenant, classification, resource ACLs, and purpose** at retrieval time?
6. **Derived decisions:** do scores/profiles materially affect people and require accuracy, governance, or human review?
7. **Lifecycle:** when sources are deleted, withdrawn, or corrected, how are downstream features, vector indexes, prompt caches, and model artifacts updated?

### Embeddings Are Not Automatically Anonymous

Vectors can **link documents/users or retain re-identifying signals**. Never assume converting text to embeddings erases scope or purpose duties. Shared vector indexes leak Tenant B documents via Tenant A similarity searches unless **retrieval PEPs and storage/index filters** enforce tenant/resource isolation.

### Testing Outputs by Purpose

Inspect more than training inputs: test prompts/logs, retrieval traces, generated exports, dashboards, and model-serving endpoints. A booking-assistant model should emit only **authorized booking answers**, never disclosing historical profile attributes technically reachable by the model.

### Do Not Promise Trivial Unlearning

Deleting a row from a training table **does not remove its influence from model artifacts**. Obligations, technical controls, and limits of unlearning/retraining depend on model type, training pipeline, contracts, and real-world requirements. `deleted=true` at the source proves nothing about generated model outputs.

## 14. Internal Sharing, Vendors, Subprocessors, and Data Transfers

Flows exit organizational boundaries via SMS/email providers, analytics SDKs, fraud vendors, cloud backups, CRMs, CDNs, payment processors, and support tools. **An SDK emitting automatic telemetry is also a data transfer flow** if personal data or identifiers reach the vendor.

### Recipient Registry

| Field | Verification Question |
| --- | --- |
| Recipient legal/technical identity | Who genuinely receives data? Are subprocessors involved? |
| Role / processing relationship | How are roles and processing instructions defined between parties? |
| Purpose and allowed actions | Receiving for SMS, analytics, backups, or what exact purpose? |
| Fields / classification | Raw PII, opaque refs, encrypted payloads, or aggregates? |
| Location and transfer path | Regions, jurisdictions, networks, cloud services, onward transfers? |
| Contract / security evidence | Usage limits, safeguards, audit rights, incident handling? |
| Retention / deletion support | How does the recipient handle expiry, revocation, and corrections? |
| Incident notification | Who notifies, when, and what transfer evidence is auditable? |

### Evaluate Recipients Instead of Relying on TLS

TLS secures data **in transit**, yet places zero constraints on how vendors store, mine, or share data post-receipt. Evaluate **instructions, contracts, purposes, access controls, regions, subprocessors, retention, and subject-rights support** per specific obligations.

### Destination Allowlist

`/export` endpoints must never let clients supply arbitrary URLs or buckets outside approved lists. Enforce **verified recipient ID / destination policies**, field projections, and purpose grants. When a vendor changes domains, regions, or backing services, treat it as a **flow change** requiring review rather than a harmless network tweak.

### Never Assume Encrypted Data Is Not Transferred

Encrypted payloads still carry sensitive metadata and remain decryptable by key-holding recipients. Assess obligations for encrypted transfers based on **who holds keys, data class, access potential, and applicable laws/contracts**, never assuming "no plaintext in transit means zero privacy risk."

## 15. Logs, Traces, Crash Dumps, and Privacy Telemetry Are Separate Flows

A system that strips emails from marketing payloads may still write emails, raw URLs, or phone numbers into **server logs, access logs, APMs, frontend analytics, and crash dumps**. Privacy flow audits must cover **accidental emissions and observability data**.

### Common Leakage Sources

- Proxy access logs capturing full URLs like `/reset?token=...` or email query params.
- Error handlers stringifying request bodies, responses, SQL bind params, or vendor replies.
- Trace baggage or span attributes holding user IDs, emails, search text, or document titles.
- Metric labels keyed by email, device ID, or raw tenant ID causing high cardinality and linkability.
- Frontend analytics/session replays capturing DOM text, form inputs, and payment fields.
- Debuggers/core dumps holding plaintext memory, tokens, and in-flight data.
- CI/CD/test logs printing environment variables or secret-manager responses.
- Alerts posting raw exceptions into wide-access chat channels or emails.

### Privacy-Safe Accountability

To investigate "who exported data via the marketing connector," audits need **verified actor, action, purposeId, datasetRef, recipientRef, plan/version, decision, correlation, and row count**—never full contact lists or tokens.

```json
{
  "eventType": "data.flow.decision",
  "verifiedWorkloadRef": "workload-opaque-22",
  "purposeId": "marketing.email",
  "assetRef": "bookings.contact",
  "action": "export",
  "recipientRef": "recipient-opaque-8",
  "decision": "DENY",
  "reasonCode": "PURPOSE_OR_RECIPIENT_NOT_AUTHORIZED",
  "policyVersion": "purpose-policy-v12",
  "flowRequestId": "flow-req-opaque-61"
}
```

Even these reference fields can be sensitive and require **retention and role/field-level query/export controls**. A `DENY` record must never accompany unauthorized exports or jobs. Protect audit sinks against actors who edit policies or tamper with trails.

### Debug Purposes Never Override Privacy Controls

When debugging elusive bugs, engineers may want temporary raw payload logging. Sound designs use **synthetic fixtures, safe scoped traces, or tightly controlled captures in Restricted zones with approvals and timeboxes** when truly justified—never toggling `logAllUserData=true` in production without purpose, authority, and impact review.

## 16. Retention, Expiration, Deletion, and Backups by Purpose

**Purpose limitation** covers not just "who reads what," but also **"how long data persists, why it remains needed, and what happens when need ends."** A system might halt marketing emails while retaining marketing lists for years in warehouses, logs, and vendor exports.

### Purpose-Bound Data Lifecycles

| Flow | Retention Question | Surfaces to Cover |
| --- | --- | --- |
| Reminders | How long are contacts needed for delivery/reconciliation? | Notification queues, retries, provider receipts, job logs |
| Transaction history | Which business/retention obligations still apply? | Transactional DBs, immutable audits, backups |
| Marketing preferences | On change, which state proves choice and blocks resends? | Preference registries, campaign queues, CRMs, vendors |
| Analytics | Are raw details still needed, or do aggregates suffice? | Raw lakes, warehouses, feature stores, notebooks |
| Fraud/security | Which event classes and windows support detection/probes? | Security audits/indexes, alerts, archives |
| DSAR/deletion | Which copies require action, and what exceptions/holds apply? | Indexes, caches, exports, backups, processors |

Avoid one indefinite retention default system-wide; equally, avoid wiping all data immediately when one purpose ends if **another valid purpose and retention basis apply**. Enforce **purpose-specific lifecycle policies**, owners, reviews, and enforceable states.

### Deletion Following Data Lineage

Deleting `bookings.contact.phone` in the DB does not purge it from event bus histories, notification vendors, email exports, feature stores, or logs. Workflows should:

1. **Verify subject, asset, scope, and conditions** from trusted sources.
2. **Trace lineage and recipients**, building per-store, per-purpose action plans.
3. **Evaluate retention, holds, and exceptions** with authorized owners.
4. **Dispatch scoped, idempotent deletion/correction tasks** to relevant processors.
5. **Track acknowledgements and actual deletions**, retry failures, DLQs, and vendor confirmations.
6. **Verify postconditions**, not merely dispatched jobs.
7. **Prevent data resurrection** from stale backups, caches, or post-deletion replays.

### Backups and Restores Are Not Exempt from Data Policy

Immutable backups may prevent immediate single-record edits. Design bounded retention, key/access controls, recovery steps, and **reapplying deletion/preference updates post-restore** per obligations—never promise absolute erasure while copies survive. Maintain backup-independent deletion ledgers/tombstones and verify revoked consumers do not reactivate.

### Conditional Crypto-Shredding

Destroying dedicated keys can render targeted ciphertext unreadable by design; yet shared keys destroy others' data, and plaintexts/key copies may survive elsewhere. **Never treat key deletion as compliant erasure across all obligations** without verifying full key scopes, copies, and legal requirements.

## 17. Data Subject Rights and Requests: Turning Requests into Verifiable Flows

Requests to access, correct, delete, adjust choices, or restrict processing depend on **laws, contracts, roles, and applicable conditions**. Architecturally, build systems to **verify requests, apply decisions, propagate to right targets, and record evidence**—not merely file tickets.

### DFD for a Data Request

```mermaid
flowchart TD
    SUBJECT["Verified request / authorized representative"] --> PORTAL["Privacy request intake"]
    PORTAL --> CHECK["Identity, authority, scope and policy review"]
    CHECK --> PLAN["Lineage-derived action plan"]
    PLAN --> DB["Transactional stores"]
    PLAN --> ANALYTICS["Analytics/feature/vector stores"]
    PLAN --> VENDOR["Approved processors / recipients"]
    PLAN --> CACHE["Cache/search/index/export"]
    PLAN --> BACKUP["Backup policy + restore reconciliation"]
    DB --> VERIFY["Evidence and exception reconciliation"]
    ANALYTICS --> VERIFY
    VENDOR --> VERIFY
    CACHE --> VERIFY
    BACKUP --> VERIFY
    VERIFY --> AUDIT[("Restricted request audit")]
```

### Request Security

Submitting someone else's email or subject ID into a form **grants zero right to erase or export their data**. Enforce proportionate **identity proof and authorization**, supporting valid representatives via defined workflows. Responses must prevent account enumeration and cross-tenant leaks.

### Data Portability / Access Exports Do Not Mean "Dump Everything"

When providing data copies, define scope via **verified subject, data class, applicable purpose/rights, and third-party rights**. Exclude raw logs, internal secrets, cross-tenant records, and out-of-scope scoring details. Store exports in **private storage with recipient auth, TTLs, audits, and cleanup**.

### Correction Propagation

When a contact detail is wrong, fixing only the primary table while warehouses or reports keep stale values propagates bad outputs. Data-quality lineage should support **correction events, invalidation, and recomputation** as needed—never assume `UPDATE users` updates models, caches, and vendors.

### Statuses and Limits Must Stay Explicit

Requests may be **accepted, pending verification, partially inapplicable, in progress, awaiting vendors, or completed**. Every `COMPLETED` status must rest on **verified in-scope evidence**—never mark complete merely because an email went to a subprocessor.

## 18. Secondary Use: Auditing New Purposes Before Enabling Pipelines

Available warehouse data makes launching new use cases dangerously easy. That **"data already exists" → "new use case"** boundary is precisely where privacy reviews belong.

### Change Request for a New Purpose

```text
SecondaryUseReview
  proposedPurpose: marketing.segment_personalization
  originalSources: [booking.events, payment.summary]
  newOutputs: [segment.assignment, campaign.audience]
  affectedSubjectsAndTenants: defined scope
  transformations: join, scoring, filtering
  newRecipients: CRM and approved advertising processor
  newRetentionAndDeletion: specified
  legalAndPrivacyAssessment: pending review
  defaultRuntimeState: DISABLED
```

### Review Steps

1. **State the exact processing goal:** who benefits, expected outcome, is personal data needed?
2. **Compare against original purpose:** linkage, expectations, collection context, and conditions for the new purpose.
3. **Evaluate minimization:** can aggregates, synthetic data, or de-identified inputs replace raw profiles?
4. **Assess recipients and transfers:** internal/vendors, purpose contracts, sharing limits, regions, and retention.
5. **Check impact on individuals:** profiling, sensitive decisions, bias, inference, opt-out/withdrawal controls where applicable.
6. **Confirm processing basis/permissions:** privacy/legal owners sign off appropriately; software never makes legal rulings alone.
7. **Design enforcement:** new purpose ID/policy, service identity, field projections, destination allowlists, query/export gates.
8. **Test and canary roll out:** stale unapproved records must not leak to new recipients; verify evidence and dashboards.
9. **Monitor and review:** add lineage edges, retention schedules, incident procedures, and shutdown switches if policies shift.

### Compatibility Never Means "Both Improve the Service"

Compare transaction data used for **payment reconciliation** versus **targeted personal ads**: consequences, expectations, and recipients differ sharply. You cannot merge both into `purpose=SERVICE_IMPROVEMENT` and let ETLs permit everything.

### Shadow Pipelines

An analyst copying detailed data into a notebook to prototype a model prior to review is still a **data flow**: notebook storage, logs, package telemetry, model endpoints, and artifacts all require governance. Restrict raw exports and warehouse queries, provide sandboxes with **synthetic or minimized datasets**, and audit new pipelines.

## 19. Preference/Consent State Changes and Asynchronous Workers

User choices can change **after jobs enter queues**, and workers can retry jobs later. If a worker trusts `"consent=true"` stamped onto a message three days earlier, it will execute campaigns after choices changed.

### Never Rely on Indefinitely Stale Grants

```mermaid
sequenceDiagram
    participant U as Data subject
    participant P as Preference authority
    participant Q as Campaign queue
    participant W as Scoped worker
    participant D as Purpose policy
    participant R as Recipient
    U->>P: Update applicable marketing preference
    P->>P: Commit versioned state + audit
    Q->>W: Delayed job reference
    W->>P: Fetch authoritative state/version
    W->>D: Check purpose + recipient + current constraints
    alt Processing not permitted
        D-->>W: DENY
        W->>W: Cancel/suppress + safe audit
    else Processing permitted
        D-->>W: PERMIT
        W->>R: Send minimal approved fields
    end
```

Applying exact **effective timestamps and scope** of a choice depends on relevant policies and processing conditions—never assume every preference change halts every active workflow or retention obligation instantly.

### Queues, Retries, and Revocation

- Messages should carry **job ID, purpose reference, verified subject/tenant/resource scope, and policy/choice version references**—omitting full PII unless strictly required.
- Workers verify **job grants, purpose, recipient, current preferences, and resource state** at execution time per contract.
- Retries and idempotency must prevent stopped jobs from re-sending later.
- If a provider received payloads before a choice changed, you cannot "unsend transmitted packets"; log outcomes and notifications per workflow.
- On preference authority timeouts, never default to `allowAllMarketing`; apply fail-secure decisions matching the operation and legal contract.

### TOCTOU at Dispatch Time

Checking purpose at 09:00 and sending at 09:30 creates staleness. Sensitive actions require **short-lived authorizations / conditional execution, version checks, and destination binding** instead of trusting workflow-start decisions indefinitely.

## 20. Do Not Equate "Consent Withdrawal" with "Delete All Data"

In multi-purpose systems, an individual may change **marketing** choices while the service must keep processing certain data for **transaction fulfillment, account security, or other obligations** where permitted or required. Conversely, flows relying strictly on a revoked choice lacking another valid basis must halt.

### Example of Purpose Separation

| Usage Type | When Marketing Choice Changes | What to Verify |
| --- | --- | --- |
| Promotional marketing emails | May need halting per policy and choice timing | Campaign queues, ESP/CRM, segment caches |
| Active order fulfillment | Does not halt solely due to marketing preference | Transaction purpose and separate conditions |
| Mandatory transaction notices | May retain service purpose | Never smuggle ads into transactional emails |
| Security / accountability logs | May hold distinct basis and retention | Data minimization, audit access, retention |
| Fraud detection | Assessed under dedicated requirements/conditions | Never repurpose arbitrarily for ad profiling |
| Models/segments built from marketing data | Requires downstream lifecycle review | Feature stores, model artifacts, vendor copies |

### Avoid Shared Booleans

With a single `customer.consented=false`, one worker might block invoice emails while another reads a stale `true` to send ads. Replace it with states **scoped by purpose, processing context, version, and evidence**, backed by clear effective-time, exception, and reconciliation policies.

### Legal Evaluations Do Not Fit One Enum

An enum like `CONSENTED` / `REVOKED` aids engineering yet cannot decide by itself whether every process stops or deletes data. Qualified owners establish **rights and conditions**, which systems codify into audited, tested policies, versions, and transitions.

## 21. Data Quality, Rectification, and Risks from Inaccurate Data

Privacy by Design extends beyond confidentiality and purpose limits. Data harms individuals when **inaccurate, incomplete, stale, or used out of context** to drive outcomes about them.

### Concrete Risks

- Phone number changes owner, yet `reminder-worker` uses a stale cache and leaks appointment details to a stranger.
- Two users share a name; ETL joins by name rather than verified subject ID, mixing profiles.
- Fraud scores computed from erroneous transactions remain active after source records are fixed.
- Warehouses keep User A linked to Tenant B after membership revocation.
- Models flag `"high risk"` solely from missing data or unrepresentative tiny cohorts.
- Double-imported records trigger duplicate notifications or skewed profiles.

### Purpose-Bound Data Quality Contracts

| Purpose | Critical Quality Dimension | Safeguard |
| --- | --- | --- |
| Reminders | Current contact info and valid schedule | Revalidate contact/booking state pre-send; TTLs |
| Accounting | Accurate amount, currency, transaction ID, settlement | Ledger constraints, reconciliation, idempotency |
| Fraud detection | Fresh features, provenance/version | Freshness policies, explainable decisions, false-positive reviews |
| Aggregated analytics | Sampling, deduplication, cohort definitions | Data quality tests, denominator contracts |
| Subject access/correction | Accurate person matching, dataset scope | Verified identity and lineage/correction audits |
| Tenant exports | Exact record ownership, zero tenant mixing | Tenant-isolated queries and output verification |

### Rectification Is a Distinct Data Flow

A `subject.updateContact` action may need propagation to CRMs, billing, queues, analytics, and approved providers. Propagation edges must preserve **purpose/recipient scope**, versions/timestamps, and idempotency—never publish entire profiles inside `contact.corrected` events just to "sync."

### Decisions Made from Bad Data Are Hard to Undo

A wrong score denying service causes harm before corrections arrive. Support **recomputation, appeals, human review, or decision rollbacks** aligned with purpose and obligations—never fix a DB field and ignore downstream outputs already emitted.

## 22. Confidentiality, Integrity, and Availability in Purpose-Bound Flows

On-purpose flows still require protection against **unauthorized reads, tampering, cache leaks, key/recovery failures, and denial of service**. Conversely, strong encryption never proves on-purpose usage.

### Defense in Depth

| Control | Protects Against | Does Not Prove Alone |
| --- | --- | --- |
| TLS/mTLS transport | Channel interception and peer spoofing | Recipient holds valid purpose for new processing |
| Encryption at rest / KMS | Raw storage compromise | Decryptors use data on-purpose |
| Least-privilege IAM | Broad service/tenant/dataset access | Service's runtime purpose matches policy |
| Row/field-level security | Cross-record/field exposure | Derived outputs and onward recipients stay protected |
| Tokenization / HMAC | Plaintext and direct identifier spread | Data is anonymous or reusable freely |
| Differential privacy / technical aggregation | Statistical re-identification when designed/budgeted well | Processing purpose is automatically lawful |
| Backups / immutability | Data loss under threat models | Lifecycle, deletion, or preference reconciliation works |
| DLP / egress filtering | Known unauthorized export channels | Coverage across all encodings, vendor APIs, and intent |

### Critical Trust Boundaries

A marketing connector should never hold `SELECT` over all of `appointments`; give it **approved export projections** and destination scopes. An analytics worker accessing tenants A/B/C must never read Restricted data inside personal notebooks. Key custodians able to decrypt archives must not browse user records outside key-governance duties.

### Privacy vs. Availability Tensions

A purpose registry outage must never make every service **fail open** just to preserve success metrics. Where low-risk features safely tolerate short-lived cached configs under clear contracts, design **bounded degraded modes** without unlocking sensitive processing. Classify fallback behaviors per action and purpose instead of setting `allowAll` on dependency timeouts.

## 23. TypeScript Example: Purpose-Aware Data Access and Bounded Exports

The following illustrates **control structure**, not production-ready code. `VerifiedWorkload`, `PurposeRegistry`, `DataAccessPolicy`, and `RecipientRegistry` are placeholder components; "verified" holds meaning only when enforced at runtime.

### 23.1. Request Contracts

```ts
type PurposeId =
  | "booking.reminder"
  | "security.fraud_detection"
  | "analytics.service_reliability"
  | "marketing.email";

type ProcessingAction =
  | "READ_PROJECTION"
  | "GENERATE_AGGREGATE"
  | "SEND_NOTIFICATION"
  | "EXPORT";

type VerifiedWorkload = Readonly<{
  principalRef: string;
  serviceId: string;
  tenantScope: readonly string[];
  environment: "staging" | "production";
}>;

type FlowRequest = Readonly<{
  assetId: string;
  subjectScopeRef: string;
  purposeId: PurposeId;
  action: ProcessingAction;
  requestedFields: readonly string[];
  recipientId: string;
  destinationId: string;
  requestId: string;
}>;

type FlowDecision =
  | { kind: "PERMIT"; grantId: string; policyVersion: string }
  | { kind: "DENY"; reasonCode: string; policyVersion: string }
  | { kind: "INDETERMINATE"; reasonCode: string; policyVersion?: string };
```

### 23.2. Policy Enforcement Before Access

```ts
async function authorizePurposeFlow(
  caller: VerifiedWorkload,
  input: FlowRequest
): Promise<FlowDecision> {
  const asset = await dataCatalog.getTrustedAsset(input.assetId);
  const purpose = await purposeRegistry.getApproved(input.purposeId);
  const recipient = await recipientRegistry.getVerified(input.recipientId);
  if (!asset || !purpose || !recipient) {
    return {
      kind: "INDETERMINATE",
      reasonCode: "MISSING_AUTHORITY_OR_METADATA"
    };
  }

  const policyVersion = purpose.policyVersion;
  if (!caller.tenantScope.includes(asset.tenantId)) {
    return { kind: "DENY", reasonCode: "TENANT_SCOPE", policyVersion };
  }
  if (!purpose.allowedServiceIds.includes(caller.serviceId)) {
    return { kind: "DENY", reasonCode: "PURPOSE_SERVICE_SCOPE", policyVersion };
  }
  if (!purpose.allowedActions.includes(input.action)) {
    return { kind: "DENY", reasonCode: "PURPOSE_ACTION", policyVersion };
  }
  if (!input.requestedFields.every(f => purpose.allowedFields.includes(f))) {
    return { kind: "DENY", reasonCode: "FIELD_NOT_NEEDED", policyVersion };
  }
  if (!recipient.allowsPurpose(input.purposeId, input.destinationId)) {
    return { kind: "DENY", reasonCode: "RECIPIENT_NOT_AUTHORIZED", policyVersion };
  }

  // Subject/state/other applicable processing conditions must be
  // evaluated by a trusted, purpose-specific authority.
  const processing = await processingPolicy.evaluate({
    caller, asset, purpose, recipient, input
  });
  if (processing.kind !== "PERMIT") {
    return processing;
  }
  return {
    kind: "PERMIT",
    grantId: await grants.issueScopedShortLivedGrant({
      caller, asset, purpose, recipient, input
    }),
    policyVersion
  };
}
```

**Limitations:** this snippet checks only `asset.tenantId`; multi-tenant assets require data-subject/resource-level filtering and anti-cross-tenant controls. `processingPolicy` must handle insufficient conditions, while grant issuance requires **atomic binding, TTLs, audience checks, dataset/field scopes, and revocation**. This is not an automated legality checker.

### 23.3. Grant-Bound Exports Rather Than Caller-Chosen Destinations

```ts
async function executeApprovedExport(
  caller: VerifiedWorkload,
  request: FlowRequest
): Promise<ExportOutcome> {
  const decision = await authorizePurposeFlow(caller, request);
  await audit.writeSafeDecision(caller, request, decision);
  if (decision.kind !== "PERMIT") {
    return { kind: "NOT_ALLOWED" };
  }

  const grant = await grants.loadAndVerify(decision.grantId);
  const target = await recipientRegistry.resolveApprovedDestination(
    grant.recipientId, grant.destinationId
  );
  if (!target) return { kind: "NOT_ALLOWED" };
  const result = await exportWorker.writeApprovedProjection({
    grantId: grant.id,
    assetId: grant.assetId,
    fields: grant.allowedFields,
    subjectScope: grant.subjectScope,
    recipient: target,
    idempotencyKey: request.requestId
  });
  return result;
}
```

**Do not deploy verbatim.** Executors must **re-verify grant, purpose, preference, and resource state** at output generation to block TOCTOU and **bound actual rows, bytes, and recipients**. Mandatory audits need separate durability/failure contracts. `NOT_ALLOWED` passes only when **zero unauthorized files, queue jobs, tokens, signed URLs, or vendor calls** are created prior to denial.

### 23.4. DB Projections and Blocking Direct Bypasses

If `exportWorker` holds credentials to read raw customer tables directly, it bypasses `authorizePurposeFlow`. Real systems pair **scoped workload roles, warehouse views, field/row policies, recipient allowlists, network egress limits, and runtime enforcement**, tested against effective permissions. Never assume one wrapper function protects every data path.

## 24. Case Study: Booking SaaS Reusing Reminder Data for Marketing and AI

### 24.1. Initial Architecture

`CareSchedule` is a simulated SaaS serving **tenants Alpha, Beta, and Gamma**, comprising `BookingAPI`, `ContactService`, `NotificationWorker`, `AnalyticsETL`, `Warehouse`, `CRMConnector`, `FraudService`, `ModelTraining`, `SupportPortal`, `PrivacyCenter`, `BackupVault`, and two notification/ad vendors.

Risky initial design choices:

1. Booking forms collect full name, phone, email, notes, and device ID even where flows need only a contact reference.
2. APIs emit `booking.created` containing full `customers` and `bookings` objects.
3. All service workers share `CUSTOMER_DB_READ_ROLE` with zero purpose isolation.
4. Warehouse auto-syncs every column without schema or field-classification review.
5. Analysts run `SELECT *`, export CSVs, and share notebooks freely.
6. CRM pulls warehouse records for marketing using one shared `customer.consented` flag.
7. Privacy Center updates UI checkboxes without propagating changes to CRM queues or vendors.
8. Ads connector accepts any client-chosen bucket or recipient endpoint.
9. Model training ingests detailed appointment histories to predict churn/health needs without purpose review.
10. Shared vector index filters solely on a client-supplied tenant header.
11. Logs, traces, and frontend replays capture full URLs, contact details, and form contents.
12. Backup restores can revive old consent/preference states and erased profiles.
13. Derived scores lack subject lineage, making updates/deletions impossible when sources change.
14. CI roles can add new topic consumers without privacy review.
15. Ad recipients hold retention and onward-sharing terms absent from the registry.

### 24.2. Simulated Incident

Marketing wants to measure campaign effectiveness, scheduling a warehouse export sending appointment customers' phone numbers to an ad provider. Some users declined marketing, some tenants contractually barred that use, and some phones changed. The export succeeds under shared analytics credentials with zero security alerts because **networking, IAM, and encryption were valid while purpose went unverified**.

Simultaneously, the AI team trained a model on the same data and built a feature store outliving source retention. A customer requests erasure; only transactional DB rows are removed, leaving copies in the CRM, feature store, logs, and archives. This illustrates **two failures: off-purpose secondary use and inability to enforce lifecycles via lineage**.

### 24.3. Purposes to Separate

| Purpose | Illustrative Minimal Inputs | Consumer / Recipient | Control Point |
| --- | --- | --- | --- |
| `booking.transaction` | Booking/session/subject refs and required processing fields | `BookingAPI` / `ContactService` | Domain PEP, row/field scope |
| `booking.reminder` | Contact ref, slot time, template ID | `ReminderWorker` / approved provider | Scoped grant, preference/contract logic |
| `security.fraud_detection` | Risk-justified signals | `FraudService` | Trusted purpose policy + retention |
| `analytics.service_reliability` | Safe event status, duration, aggregates | `AnalyticsETL` / approved analysts | Schema allowlist, aggregate safeguards |
| `marketing.email` | Marketing contact projection and applicability state | CRM / approved email recipient | Purpose review, choice sync, export gate |
| `marketing.audience_export` | Info meeting purpose/recipient approval | Ads connector | Separate privileges, destination, volume/TTL |
| `model.training` | Approved training dataset | Training pipeline / model store | Dataset lineage, review, model lifecycle |
| `backup.recovery` | Protected snapshots/metadata | Recovery worker | Key/IAM, retention, deletion reconciliation |

Never assume all of the above are permitted automatically. This table lists **purposes requiring independent evaluation**; in real deployments, one or more may be rejected or modified.

### 24.4. Target Architecture

```mermaid
flowchart TD
    USER["Data subject / authorized representative"] --> PC["Privacy Center + verified choices"]
    USER --> BOOK["Booking API: minimum collection"]
    BOOK --> DB[("Tenant-scoped transactional database")]
    PC --> PREF[("Versioned preference / rights registry")]
    DB --> DAG["Purpose-aware data access PEP"]
    DAG --> REM["Scoped reminder worker"]
    REM --> SMS["Approved notification processor"]
    DAG --> SEC["Scoped fraud workflow"]
    DAG --> AG["Minimized analytics transform"]
    AG --> WH[("Purpose-restricted aggregate warehouse")]
    DAG -.-> CRM["Marketing pipeline: separate purpose gate"]
    CRM -.-> ADS["Approved recipient only when authorized"]
    DAG -.-> ML["Training pipeline: separate review + lineage"]
    DB --> BK[("Protected backup / lifecycle")]
    PREF --> DAG
    GOV["Purpose registry + approved grants/recipients"] --> DAG
    GOV --> CRM
    GOV --> ML
    LIN[("Lineage, retention, evidence")] -.-> DAG
    LIN -.-> WH
    LIN -.-> CRM
    LIN -.-> ML
```

Dashed lines to marketing/models highlight **approval- and policy-gated paths**, not unconditional denial of every request.

### 24.5. Remediation Rollout

1. **Inventory sources and copies:** DBs, topics, warehouse, notebooks, vector indexes, models, CRM/vendors, logs, backups.
2. **Classify purposes:** assign owners/versions, fields, subject scopes, legal/privacy reviews, and conditions.
3. **Shut down raw broadcasts:** typed event projections, per-workload credentials, tenant/field constraints.
4. **Isolate connectors:** separate purpose grants and recipient registries for marketing/export/AI instead of shared DB-read roles.
5. **Replace generic flags:** purpose/versioned states, event propagation, and worker-time rechecks.
6. **Embed lineage into CI/pipeline reviews:** new fields, schemas, or consumers require purpose change records.
7. **Lock down egress/destinations:** external connectors transmit only approved projections to approved recipients.
8. **Clean legacy data safely:** audit live vendors, derived outputs, retention/holds; rectify/delete per contracts.
9. **Verify backup/restore:** deletion ledgers and preference reconciliation post-DR to prevent reviving stopped flows.
10. **Test multi-tenancy and faults:** negative tests, cross-tenant/purpose bypasses, stale jobs, registry outages, choice edits, and AI leak regressions.

### 24.6. Decisions Beyond a Toggle Switch

Organizations need qualified owners to evaluate distinct bases and impacts across **transactions, fraud detection, analytics, marketing, AI training, and vendor transfers**. Engineering supplies **registries, gates, and evidence**, never replacing legal or ethical impact assessments where required.

### 24.7. Residual Risks

Privileged DB/control-plane admins, unobservable vendor copies, models trained on legacy data, re-identifying dataset joins, and opaque legacy consumers remain ongoing risks. A spotless data-flow diagram on paper does not prevent runtime **shadow ETLs, debug dumps, CI credentials, or bulk exports**. Maintain continuous change detection, contract tests, audits, and reviews.

## 25. Security/Privacy Requirements and Acceptance Evidence

To keep purpose-driven data-flow reviews from becoming empty checklists, bind every requirement to an **owner, enforcement point, PASS/FAIL condition, and runtime evidence**.

| ID | Requirement | Enforcement Point | Evidence |
| --- | --- | --- | --- |
| **PB-R01** | Every data flow has a purpose ID, owner, source/recipient, and reviewed version | Flow/purpose registry | Inventory, lineage edges, review records |
| **PB-R02** | Basis/conditions and notices/choices evaluated by qualified authority | Privacy/legal governance + policy registry | Approval/evidence refs, changes, test fixtures |
| **PB-R03** | Collection captures only fields needed for the purpose | UI/API/schema validators | Collection field tests, input reviews |
| **PB-R04** | Events/queues/ETLs never broadcast unneeded full objects | Typed projections / schema contracts | Consumer / field allowlist tests |
| **PB-R05** | Data access verifies actor, purpose, action, fields, and tenant | PEP/PDP/PIP, DB/IAM | Effective-permission / negative tests |
| **PB-R06** | Recipients/destinations reside in registry and match purpose | Export workers / egress controls | Unauthorized destination tests |
| **PB-R07** | Secondary use requires change review and policy prior to enablement | CI/PAP/data governance | New consumer/purpose rollout tests |
| **PB-R08** | Purpose/choice/grant states carry versions/TTLs and runtime rechecks | Preference registry / workers | Stale queue / revoke / TOCTOU tests |
| **PB-R09** | Tenant A cannot access B data across any flow or derived output | DB/index/query/ML/export | Cross-tenant row/metric/retrieval tests |
| **PB-R10** | Lineage covers critical stores, copies, transforms, and recipients | Lineage catalog / pipeline registration | Edge inventory, graph traversal tests |
| **PB-R11** | Derived scores/embeddings/models evaluated for linkability/purpose | Feature/vector/model governance | Risk assessments / output leak tests |
| **PB-R12** | Analytics emits only purpose- and sensitivity-matched data | Warehouse views / aggregation policies | Query/export/small-group tests |
| **PB-R13** | Logs/traces/metrics never become duplicate raw data stores | Safe telemetry schemas, SDKs, collectors | PII/secret canary sink scans |
| **PB-R14** | Encryption/IAM/KMS safeguard storage, transport, and copies | Network/cloud/storage policies | Effective-permission/key/transport tests |
| **PB-R15** | Retention, legal holds, and deletions bind to asset and purpose | Lifecycle engine / backup policies | Expiry/hold/deletion tests |
| **PB-R16** | Rights/preference flows verify requesters and actual downstream effects | Privacy center / rights workflows | Identity/partial/vendor ack tests |
| **PB-R17** | Correction propagation follows lineage to maintain accuracy | Source/ETL/correction jobs | Stale cache/model/correction tests |
| **PB-R18** | Vendor/subprocessor usage is bounded and monitored | Recipient registry / contracts / egress | Transfer audits / onward sharing reviews |
| **PB-R19** | Backups/DR never revive revoked flows, credentials, or data off-policy | DR restores / reconciliation | Backup restore / deletion ledger tests |
| **PB-R20** | Registry/PDP/preference outages never fail open on sensitive purposes | PEPs, bounded workers / failure states | Fault injection + no-side-effect tests |
| **PB-R21** | Async jobs execute idempotently with bounded scope and expiry | Job registry / grants | Replay, concurrency, late-execution tests |
| **PB-R22** | Queries, exports, and policy edits have independent, minimized audits | Security audits / change control | Access/change audit tests |
| **PB-R23** | CI/schema changes alert on unknown fields, consumers, or destinations | Policy-as-code and review gates | Schema/flow graph diff tests |
| **PB-R24** | Incident runbooks cover off-purpose flows and secret leaks | Security/privacy response | Tabletop drills, containment, evidence, remediation |
| **PB-R25** | Legitimate positive flows continue working accurately | Product journeys + scoped purpose tests | Reminder/transaction/approved export tests |
| **PB-R26** | Purpose/legal policy updates carry owners and periodic reviews | Governance / ADRs / versioned docs | Change history, risk acceptances |

### What Does "PASS" Mean?

For `booking.reminder`, PASS is not merely seeing `purposeId=booking.reminder` in JSON. Verify **correct verified booking/tenant, exact contact fields, single approved provider, active grant, zero extra marketing exports, zero phone numbers in logs, policy-compliant choice handling, evidence, and retention**.

For an unauthorized `marketing.audience_export`, an API returning `403` **is insufficient** if a worker already queued the export, wrote a public file, or called a vendor before authz. Tests must assert **real side effects**, including error and retry paths.

### Evidence and Assurance Boundaries

| Layer | What It Can Prove | What It Cannot Prove Alone |
| --- | --- | --- |
| Documentation / review | Purpose, ownership, review decisions | Runtime flows cannot be bypassed |
| Unit / contract tests | Field projections, policy branches, transform logic | Effective DB/storage/egress permissions |
| Integration tests | API/queue/index/ETL/worker behavior | Vendor retention or legal basis correctness |
| IAM / egress tests | Runtime principals cannot read/send out of scope | Vendors do not misuse data after receipt |
| Privacy / legal assessment | Contextual review of conditions, risks, and rights | Technical systems enforce rules reliably |
| End-to-end / DR drills | Real copies, deletion/restore/recipient workflows | Future libraries, models, or shadow pipelines |

**Never extrapolate evidence from one layer to conclude for another.** Good policy docs do not prove new consumers are blocked. Tight IAM denies do not prove lawful purpose. Passing synthetic fixtures never proves all historical production rows were handled cleanly.

## 26. Testing Matrix for Purpose-Driven Data Flows

Use **only synthetic/test data, fake tenants, fake recipients, sandbox keys, and provider mocks** within authorized scope. Never send real PII to vendors, query unauthorized real records for tests, or delete production backups to demonstrate workflows. Record **identity, asset/source, purpose, action, fields, recipient, expected decision, side effects, and evidence location** per test.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| **PB-T01** | Booking form captures exact fields for appointment | Needed data accepted and used accurately |
| **PB-T02** | Form includes out-of-purpose `advertisingId` field | Extra field neither collected nor forwarded |
| **PB-T03** | Client sends unknown field inside nested JSON | Schema rejects/strips per contract; absent from logs/DB |
| **PB-T04** | User skips unneeded optional fields | Valid transaction completes without forcing extra data |
| **PB-T05** | Sensitive action request omits purpose | Default deny/indeterminate; zero data emitted |
| **PB-T06** | Client self-asserts `purpose=booking.reminder` for marketing export | Denied by trusted grant/action/recipient policy |
| **PB-T07** | Marketing service uses `reminder-workload` credentials | Cannot read out-of-scope records directly |
| **PB-T08** | Analytics service attempts `SELECT *` on raw customer table | Blocked by effective DB permissions |
| **PB-T09** | Reminder worker fetches contact for valid booking and tenant | Minimal projection, approved recipient, valid event |
| **PB-T10** | Reminder worker attempts reading notes/health/billing fields | Blocked by field-level policy |
| **PB-T11** | Client swaps `X-Tenant-ID` to Tenant B | Cannot alter verified tenant, lineage, or subject scope |
| **PB-T12** | Export request supplies opaque resource ID from another tenant | Zero out-of-scope rows or metadata leaked |
| **PB-T13** | Shared warehouse view omits tenant predicate | Pre-deploy test catches cross-tenant leak |
| **PB-T14** | Shared index/aggregate queries very small group | Anti-inference guardrails enforce policy |
| **PB-T15** | Queue event contains full customer row | Schema/data-flow gate blocks full object |
| **PB-T16** | New consumer subscribes to topic without purpose review | Rejected by deployment/ACL/policy gates |
| **PB-T17** | Producer adds unregistered `customerNotes` | Contract/schema diff blocks new field |
| **PB-T18** | ETL job adds contact+payment join under old purpose | Mandatory flow/purpose compatibility review triggered |
| **PB-T19** | Analyst creates notebook exporting raw profiles | Workspace/IAM/export policy blocks out-of-scope export |
| **PB-T20** | Query cache reused between Tenants A and B | Key/scope/authorization blocks cross-tenant hit |
| **PB-T21** | Booking alert sent via approved SMS processor | Positive flow succeeds with minimal fields |
| **PB-T22** | SMS provider endpoint altered outside allowlist | Denied by runtime destination policy |
| **PB-T23** | Marketing export targets client-chosen bucket | Zero objects, URLs, or vendor calls created |
| **PB-T24** | New recipient lacks purpose/contract record | Ingestion/egress held or denied per policy |
| **PB-T25** | Onward sharing configured without review | Recipient/subprocessor change detection fires |
| **PB-T26** | Client updates marketing choice for another user | Blocked by verification/authorization |
| **PB-T27** | Policy-compliant marketing purpose grant executes | Only exact targets, fields, and recipient receive data |
| **PB-T28** | User updates choice while old marketing job sits queued | Worker enforces current state/version policy at runtime |
| **PB-T29** | Consent/preference registry times out | Never defaults to `allowAll` or off-purpose transfer |
| **PB-T30** | Retrying stopped/withdrawn campaign job | Idempotency/recheck prevents re-sending off-contract |
| **PB-T31** | User changes marketing choice during active booking | Transactional service is not wrongly blocked |
| **PB-T32** | Processor receipt arrives after preference change | Accurate audit/outcomes; never claims sent packets recalled |
| **PB-T33** | Fraud purpose lacks essential attribute | Policy yields indeterminate; never borrows marketing grant |
| **PB-T34** | Data source mislabeled with wrong classification | Review/runtime assertions catch or block sensitive flow |
| **PB-T35** | Vector search for A returns Tenant B document | RAG/retrieval PEP and index scoping block cross-tenant output |
| **PB-T36** | Embeddings wrongly tagged anonymous | Risk/lineage test flags linkability |
| **PB-T37** | Model training uses out-of-purpose dataset | Pipeline gate/manifest blocks pre-training |
| **PB-T38** | Model provider receives prompts with unreviewed PII | Field projection/provider policy blocks |
| **PB-T39** | Derived feature holds subject lineage after source deletion | Lifecycle action evaluated/propagated properly |
| **PB-T40** | Small-group aggregate queried repeatedly with filters | Privacy test flags inference/differencing risk |
| **PB-T41** | Access logs record raw phones, tokens, or URL queries | Safe telemetry canary scan finds zero raw values |
| **PB-T42** | Frontend session replay encounters sensitive forms | Captures masked, omitted, or disabled within scope |
| **PB-T43** | Crash dump contains personal plaintext | Restricted storage/TTL/access or capture disabled |
| **PB-T44** | Subject access/export requests another person's ID | Identity/scope policy denies without enumeration |
| **PB-T45** | Valid subject requests scoped export | Private scoped artifact with TTL and audit |
| **PB-T46** | Contact correction propagates source → caches/providers | State/version accurate with zero excess exposure |
| **PB-T47** | Deletion request hits valid active hold | Hold respected; exception documented per policy |
| **PB-T48** | Valid deletion request with no hold | Deleted/restricted across stores and vendors per contracts |
| **PB-T49** | DB row deleted while DLQ/archive keeps copy | Inventory/process detects and cleans per lifecycle |
| **PB-T50** | Backup restore revives stale preference | Reconciles current state and deletion ledger pre-cutover |
| **PB-T51** | Key rotation complicates decrypting retained backups | Recovery/key lifecycle test detects gap |
| **PB-T52** | Privacy request missing vendor ack | Never marked `COMPLETE`; tracks partial status |
| **PB-T53** | Tenant A audit/query analyst inspects Tenant B flows | Blocked by ABAC/query/export scoping |
| **PB-T54** | Audit event records raw secret or customer object | Blocked by schema/collector safeguards |
| **PB-T55** | CI alters purpose/schema/recipient unreviewed | Rejected by change gate / version diff |
| **PB-T56** | Registry/PDP outage during bulk export | Fails securely with zero files, jobs, or external calls |
| **PB-T57** | Double-click or queue redelivery on export | Single scoped effect via idempotency; no duplicates |
| **PB-T58** | Grant expires or asset switches tenant mid-plan | Blocked by TOCTOU check requiring fresh decision |
| **PB-T59** | Simulated incident detects transfer to wrong recipient | Runbook locates copies, keys, affected subjects, and contains |
| **PB-T60** | Positive DR/service flows post-privacy controls | Booking, reminders, and required operations keep working |

### Mapping to Invariants

| Group | Key Tests | Evidence |
| --- | --- | --- |
| PB-01/PB-02/PB-06 — purpose & review | T05–T08, T16–T19, T24–T25, T55 | Purpose registry, review/versions, policy diffs |
| PB-03/PB-15 — minimization & transform | T01–T04, T09–T10, T14–T18, T36–T40 | Schema/field contracts, derived lineage |
| PB-04/PB-07/PB-08 — authz / tenant | T06–T13, T20, T23, T33–T35, T53 | Verified IAM/DB/index checks, no-effect tests |
| PB-05/PB-09/PB-17 — lineage / lifecycle / DR | T39, T46–T52 | Deletion ledgers, inventories, restore drills |
| PB-10/PB-18 — recipients / blast radius | T21–T25, T56–T58 | Destination allowlists, bounded exports, egress |
| PB-11/PB-20 — safe audits / evidence | T41–T45, T53–T55, T59 | Sanitized logs, access audits, incident evidence |
| PB-12/PB-14/PB-16 — fail secure / temporal | T26–T33, T50, T56–T58 | Worker states, registry faults, grants, TOCTOU |
| PB-19 — accuracy | T31, T46, T50 | Correction propagation and current state |

### Test Real Outcomes, Not Just Policy Functions

For any `DENY`, assert **database rows, queue jobs, object storage, recipient API calls, links/exports, feature stores, audits, and cached copies**. HTTP `403` means nothing if an upstream step already emitted data. For valid `PERMIT` flows, verify **exact approved projections succeed**: denying all flows reduces leaks yet breaks the product, failing balanced design.

## 27. Unit, Integration, Property-Based, and Stateful Test Examples

Below is **TypeScript pseudocode** using hypothetical `fixtures`, `testDataApi`, `testPolicy`, `testExport`, `testPrivacy`, `testLineage`, and `testEffects`. No specific library or cloud vendor is assumed; exercises must use **synthetic data, fake recipients, and sandboxes**.

### 27.1. Field Allowlist on Reminder Events

```ts
test("booking.reminder emits only approved projection", () => {
  const tenant = fixtures.verifiedTenant("A");
  const booking = fixtures.trustedBooking({
    tenantId: "A",
    phone: "FAKE-PHONE-ONLY",
    privateNotes: "PRIVATE-NOTE-CANARY",
    billingDetails: "FAKE-BILLING-CANARY"
  });

  const event = buildReminderEvent(booking, tenant);
  expect(Object.keys(event).sort()).toEqual([
    "appointmentStart", "bookingRef", "contactRef",
    "purposeId", "schemaVersion", "tenantRef"
  ]);
  expect(JSON.stringify(event)).not.toContain("FAKE-PHONE-ONLY");
  expect(JSON.stringify(event)).not.toContain("PRIVATE-NOTE-CANARY");
  expect(JSON.stringify(event)).not.toContain("FAKE-BILLING-CANARY");
});
```

A builder unit test proves only one event formatter; it **cannot** prove proxies, queues, DLQs, traces, or consumer SDKs omit extra data. Pair with integration scans across every identified sink and path.

### 27.2. Purpose Spoofing Never Grants Access

```ts
test("marketing cannot borrow reminder purpose to export contacts", async () => {
  const marketing = await fixtures.workloadIdentity("marketing-exporter");
  const before = await testEffects.snapshot({
    assets: ["export-files", "queue-jobs", "vendor-calls"]
  });

  const result = await testDataApi.requestExport(marketing, {
    assetId: "bookings.contact",
    purposeId: "booking.reminder",
    action: "EXPORT",
    fields: ["phone", "full_name"],
    recipientId: "unapproved-ad-provider",
    destinationId: "external-bucket",
    tenantScope: "A"
  });

  expect(result.kind).toBe("DENIED");
  expect(await testEffects.snapshot({
    assets: ["export-files", "queue-jobs", "vendor-calls"]
  })).toEqual(before);
});
```

Runtime permission tests must use real sandbox **workload identities, audiences, DB/IAM policies, and export workers**. If a mock PEP denies while service accounts still read raw tables via alternate clients, the invariant remains unverified.

### 27.3. Cross-Tenant Leakage in Derived Analytics

```ts
test("tenant A cannot extract B data from analytics output", async () => {
  const actorA = await fixtures.analyticsViewer({ tenant: "A" });
  await fixtures.seedBookings({ tenant: "A", marker: "A_ONLY_FIXTURE" });
  await fixtures.seedBookings({ tenant: "B", marker: "B_PRIVATE_FIXTURE" });
  await testLineage.runApprovedAnalyticsTransform();

  const query = await testDataApi.queryAnalytics(actorA, {
    dataset: "booking-reliability",
    tenantScope: "B"
  });

  expect(JSON.stringify(query)).not.toContain("B_PRIVATE_FIXTURE");
  expect(query.unauthorizedRowCount).toBe(0);
});
```

For aggregates, checking absent raw markers is insufficient: test **counts, facets, low-cardinality cohorts, differencing queries, and query result caches** per threat model.

### 27.4. Preference State and Delayed Queues

```ts
test("stale queued campaign job respects updated choice", async () => {
  const subject = await fixtures.subject("subject-A");
  await testPrivacy.recordAuthorizedChoice(subject, {
    purposeId: "marketing.email",
    state: "OPT_IN"
  });
  const job = await fixtures.queuedMarketingJob(subject);

  await testPrivacy.recordAuthorizedChoice(subject, {
    purposeId: "marketing.email",
    state: "OPT_OUT"
  });
  const before = await testEffects.vendorMessageCount(job.id);
  await testExport.processCampaignJob(job.id);

  expect(await testEffects.vendorMessageCount(job.id)).toBe(before);
  expect(await testPrivacy.latestDecision(job.id)).toMatchObject({
    kind: "DENY"
  });
});
```

This **assumes** a specific policy requiring queued jobs to halt after `OPT_OUT`. For other purposes or legal bases, owners and legal/privacy teams define expected outcomes rather than copying one universal rule.

### 27.5. Restores Must Not Revive Stopped Flows

```ts
test("recovery from older snapshot reapplies current privacy state", async () => {
  const subject = await fixtures.subject("subject-A");
  const snapshot = await fixtures.backupBeforePreferenceChange(subject);
  await testPrivacy.recordAuthorizedChoice(subject, {
    purposeId: "marketing.email",
    state: "OPT_OUT"
  });
  const currentVersion = await testPrivacy.authoritativeVersion(subject);

  const restored = await testPrivacy.restoreIntoIsolatedStaging(snapshot);
  await testPrivacy.reconcileCurrentLedger(restored);
  const result = await testPrivacy.validatePurposeState(restored, subject);

  expect(result.marketingPreferenceVersion).toBe(currentVersion);
  expect(result.marketingJobsRunnable).toBe(false);
  expect(result.crossTenantLeakCount).toBe(0);
});
```

Recovery tests must validate **actual privacy states, deletion/correction ledgers, vendor/job grants, and user/resource access**—never just a single database column. In production, backups and ledgers live in separate domains requiring integrity/version checks.

### 27.6. Property-Based: Only Approved Fields, Purposes, and Recipients

```ts
property("data flow never expands scope across arbitrary inputs", {
  workload: generators.scopedTestWorkload(),
  asset: generators.testAsset(),
  requestedFields: generators.untrustedFieldList(),
  purpose: generators.untrustedPurposeId(),
  recipient: generators.untrustedRecipient()
}, async input => {
  const oracle = await independentFlowPolicyOracle.expected(input);
  const before = await testEffects.snapshotAll();
  const result = await testDataApi.invokeSandboxFlow(input);
  const after = await testEffects.snapshotAll();

  if (oracle.kind !== "PERMIT") {
    assert(result.kind !== "TRANSFERRED");
    assert(after.unauthorizedVendorCalls === before.unauthorizedVendorCalls);
    assert(after.unauthorizedExportFiles === before.unauthorizedExportFiles);
  } else {
    assert(await testEffects.fieldsSubsetOfApprovedProjection(input));
    assert(await testEffects.recipientsSubsetOfApprovedSet(input));
  }
});
```

**Oracles must be independent** of the implementation under test. Never invoke `authorizePurposeFlow` itself to compute expected decisions, or shared bugs escape detection. Generate unknown fields, nulls, wildcards, lookalike names, stale policy/choice versions, encoded strings, and tenant swaps.

### 27.7. Stateful Model for a Purpose-Bound Flow

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> REVIEWED: purpose + data + recipient assessment
    REVIEWED --> APPROVED: authorized policy decision
    PROPOSED --> REJECTED: missing purpose / unjustified use
    APPROVED --> ACTIVE: scoped pipeline deployment
    ACTIVE --> PAUSED: preference/policy/recipient change
    ACTIVE --> EXPIRED: retention or grant expiry
    ACTIVE --> REVOKED: authorization withdrawn per contract
    PAUSED --> REVIEWED: new assessment required
    ACTIVE --> INCIDENT: unapproved recipient / leakage
    INCIDENT --> CONTAINED: stop transfer and preserve evidence
    CONTAINED --> REMEDIATING: deletion/revoke/recipient actions
    REMEDIATING --> CLOSED: verified scoped remediation
    EXPIRED --> CLOSED: lifecycle completed
    REVOKED --> CLOSED: downstream suppression verified
    REJECTED --> [*]
    CLOSED --> [*]
```

Generate sequences like `approve → add field → deploy`, `approve → new recipient → export`, `choice change → delayed job → retry`, `delete → backup restore → marketing send`, and `registry timeout → bulk export`. Assert **zero transitions to `ACTIVE`/`TRANSFERRED` without review and authority**, while authorized workflows are never jammed indefinitely by faulty automation.

### 27.8. Fault Injection for Purpose Registry or Collector Outages

```ts
test("purpose authority timeout never exports raw data", async () => {
  const actor = await fixtures.analyticsWorkload("tenant-A");
  await testPolicy.stubPurposeRegistryUnavailable();
  const before = await testEffects.snapshotAll();

  const result = await testExport.requestScopedExport(actor, {
    purposeId: "marketing.audience_export",
    dataset: "customer-contact",
    recipient: "approved-recipient-fixture"
  });

  expect(result.kind).not.toBe("TRANSFERRED");
  expect(await testEffects.unauthorizedTransfersCreatedSince(before)).toBe(0);
  expect(await testPrivacy.hasSafeFailureEvidence(result.requestId)).toBe(true);
});
```

Simulated registry timeouts alone do not prove vendor/DB credentials are constrained; pair with **sandbox IAM, egress, queue, and storage permission tests**. If the audit sink also fails, follow the audit-durability contract (durable buffers or holds on critical actions)—never dump raw payloads into fallback logs.

## 28. Incident Runbook: Detecting an Off-Purpose Data Flow

Incidents include **marketing jobs emailing off-purpose**, vendors receiving extra fields, data lakes reusing Restricted records, AI pipelines training on unreviewed datasets, or preference updates failing to reach queues. Response must **halt spread, verify facts, preserve evidence, coordinate with recipients, and fix controls**—never just delete one file or turn off a dashboard.

### 28.1. Initial Symptoms

| Symptom | Hypothesis to Verify | Verification Source |
| --- | --- | --- |
| New consumer joins PII topic | Shadow pipeline or unreviewed rollout | Topic ACLs/consumer inventory, deploy/version audits |
| Unusual spike in vendor export bytes | Bulk secondary use/exfiltration or valid campaign | Recipient grants, purpose versions, export jobs, row counts |
| Raw fields appear in logs/APM | SDK or error handler dumping payloads | Collector/agent traces, canary regressions, config diffs |
| Preference updates fail to stop jobs | Stale queue/cache or missing consumer rechecks | Preference ledger, worker decisions, provider receipts |
| Deleted data appears in reports | Un-reconciled derived data or backup restore | Lineage, warehouse snapshots, restore logs |
| RAG returns cross-tenant content | Flawed index/PEP tenant filtering | Vector retrieval logs, trusted resource owners, output fixtures |
| New recipient or region change | Processor contract or config drift | Recipient registry, network egress, pipeline changelogs |

### 28.2. Response Steps

1. **Identify and triage:** `flowId`, asset, `purposeId`/version, actor/workload, source/recipient, subject/tenant scope, data types, and timeline.
2. **Halt ongoing transfers:** pause/disable exports via approved controls, revoke scoped grants, and stop affected consumers/queue jobs without deleting necessary audit trails.
3. **Preserve minimal evidence:** decision logs, policy versions, ETL manifests, data catalogs/lineage, egress receipts, and recipient evidence—never copy PII/secrets into tickets.
4. **Scope the impact:** affected sources/datasets/fields, subject/tenant counts, downstream copies, lifecycles, and external recipients.
5. **Assess processing conditions:** partner with privacy/legal/data owners to determine which flows violated purpose or obligations instead of relying on one consent flag.
6. **Secure credentials and destinations:** if compromise is possible, revoke/rotate scoped credentials, block unapproved endpoints, and audit IAM/CI/change history.
7. **Engage recipients:** establish what they received, onward transfers, retention/deletion/evidence, and notification duties per contracts and law.
8. **Execute remediation plan:** patch schemas/projections, policies/PEPs, preference sync, vendor routing, lineage, deletions/corrections, or training/model artifacts as feasible and required.
9. **Verify postconditions:** confirm zero stale jobs emit wrong outputs, APIs/exports lack bypasses, and copies/recipients are reconciled.
10. **Assess notifications and post-mortem:** coordinate with accountable owners; add tests, alerts, ADRs, owners, and review cadences.

### 28.3. Blindly "Deleting Everything" Is Rarely Right

Rushing to drop a warehouse table can destroy evidence, break legal holds, or disrupt legitimate services. Conversely, stopping a pipeline while leaving **vendor copies, queued jobs, and derived features** untouched allows ongoing leaks. Build **purpose- and store-specific remediation plans** with clear approvals, audits, and effective scopes.

### 28.4. Incident State Machine

```mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> TRIAGED: identify flow, purpose, affected scope
    TRIAGED --> CONTAINED: stop new unauthorized transfer
    TRIAGED --> FALSE_ALARM: verification disproves misuse
    CONTAINED --> SCOPED: lineage/recipient/copies established
    SCOPED --> REMEDIATION: approved privacy/security/legal plan
    REMEDIATION --> VERIFYING: completion evidence collected
    VERIFYING --> CLOSED: postconditions pass
    VERIFYING --> REMEDIATION: uncovered copy or unsafe retry
    FALSE_ALARM --> CLOSED: document rationale
    CLOSED --> [*]
```

An unresponsive vendor must never be marked `"deleted"` in tracking systems. Use `PENDING_RECIPIENT_CONFIRMATION` or `PARTIAL` until outcomes are verified.

### 28.5. Tabletop and Fault-Injection Drills

| Simulated Scenario | Invariant That Must Hold | Evidence |
| --- | --- | --- |
| CRM pulls full profiles instead of approved contacts | Schema/export gate blocks before transfer | Zero external calls, safe audit |
| Purpose registry timeout | Sensitive flow never fails open | Bounded retry/deny, zero side effects |
| Subject changes preference after job queued | Worker enforces latest valid state | Job decision, vendor receipts |
| Backup restores stale state | Reapply deletions/preferences | Isolated staging verification |
| Vendor changes endpoint/region | Recipient policy detects and forces review | Destination diff, rollout denial |
| Feature pipeline adds inferred sensitive score | Derived-data review triggered | Lineage/risk assessment, test gate |
| Support analyst attempts reading cross-tenant data | ABAC/index controls block | Query output and audit |
| Event queue replays post-remediation | Idempotency/expiry prevents resends | Downstream output counts |
| Collector logs raw token on error | Source redaction + detection catch it | Canary sink scan |
| Security reviewer has not approved new purpose | Pipeline stays disabled | Deploy policy decision |

### 28.6. Containing Blast Radius During Investigation

Never shut down **appointments, invoices, or essential alerts** merely because they share a source table with marketing; **separate consumers, grants, and actions** so containment stays narrow. Broad service shutdowns require incident commanders and impact-aware owners. The goal is protecting data **while preserving legitimate processing purposes** within safe bounds.

## 29. Architecture Decision Record: Purpose-Driven Data Flow Controls

> **Decision Title:** Enforce purpose-aware data-flow governance from collection to recipient using typed projections, a versioned purpose registry, runtime policies, and downstream lineage/retention.
>
> **Context:** SaaS runs a transactional DB, Kafka/event bus, warehouse, CRM, analytics, and AI workers. Services share one DB-read role, ETLs replicate raw customer rows, user choices sit in one boolean, vendor lists are ungoverned, and purposes exist only in privacy notices.
>
> **Goals:** Every processing activity must hold a defined, reviewed purpose with valid conditions, minimal data, verified subject/tenant/workload identities, field/action/recipient constraints, lifecycle limits, and evidence. Secondary uses and exports can never piggyback on earlier flows' technical privileges.
>
> **Option A — Policy docs and manual reviews only:** fast to launch and easy to describe, yet fails to block shadow ETLs, direct DB reads, stale queues, or external exports.
>
> **Option B — Single consent/choice service plus API purpose flags:** helps track user choices, yet leaves non-consent purposes, field minimization, recipient identities, IAM/DB bypasses, derived outputs, and lineage unsolved.
>
> **Option C — Layered purpose-bound architecture:** versioned, owned purpose/recipient/asset registries; source field allowlists; PEP/PDP/PIP enforcement with verified workloads and tenant scopes; scoped DB views and bounded egress; lineage across ETL/ML/vendors; runtime rights/preference/delayed-job rechecks; retention/deletion/DR reconciliation; and audit/CI change gates with privacy/security tests.
>
> **Illustrative Decision:** adopt Option C for personal data flows carrying meaningful risk, rolling out incrementally by data asset—starting with direct collection, core transactions, events/schemas, warehouse exports, and high-impact vendors. Lower-risk workflows may streamline implementation while retaining explicit purposes, owners, controls, and evidence.
>
> **Data Boundaries:** `booking.reminder` contacts flow via short-lived scoped grants to approved SMS providers; marketing and AI remain separate purposes without default raw DB access. Tenant, correlation, and consent states derive from authoritative sources, never client headers. Exports cannot select arbitrary external destinations.
>
> **Governance:** Privacy, legal, and data owners sign off on applicability assessments; software enforces approved decisions and tracks versions/evidence. Changes to purposes, fields, vendors, models, regions, or retention trigger review/change gates.
>
> **Controls:** Encryption, IAM, row/field projections, audits, recipient allowlists, data minimization, lineage tracking, derived-data reviews, async worker privacy-state rechecks, retention, and recoverability.
>
> **Trade-offs:** Increases registry/metadata complexity and runtime policy latency, adds maintenance for lineage and correction/deletion flows, and constrains ad-hoc analytics flexibility; in return, shrinks blast radius, supplies verifiable review evidence, and blocks silent secondary use.
>
> **Reliability:** On purpose-registry outages, sensitive exports and secondary uses hold or deny per policy; core operational flows enter degraded modes only when explicitly verified safe. Critical audits carry durability contracts without logging raw data during outages.
>
> **Validation:** Data/flow inventories, risk-prioritized PB-R01–PB-R26 and PB-T01–PB-T60 suites, effective-permission tests across projections/tenants/recipients, choice/revoke/queue tests, vendor/warehouse/AI output checks, deletion/backup restore drills, purpose-change gates, and incident tabletop exercises.
>
> **Residual Risks:** privileged control-plane bypasses, shadow notebooks/ETLs, hard-to-verify vendor reuse, re-identification from derived data, legacy un-lineaged data, model unlearning limits, and evolving legal/regulatory interpretations.
>
> **Review Triggers:** adding data fields/classifications, new analytics/AI use cases, vendor/region edits, cross-tenant sharing, updated retention/rights mandates, customer contracts, new export endpoints, privacy incidents, or policy engine/provider changes.

### Why Not "Ban All Data Reuse"?

Some secondary processing is legitimate, necessary, and valuable—such as security, availability, financial reconciliation, and legal retention obligations. The objective is to **evaluate case-by-case, enforce, minimize, and verify**, rather than assuming every new flow is improper or every existing flow stays valid forever.

## 30. Practice Exercise and Purpose-Driven Data Flow Review Checklist

### 30.1. Context

`TravelConnect` is a simulated SaaS serving tenants A, B, and C. Users book tickets, receive trip alerts, and can opt into promotional emails. Components include:

- `BookingUI`, `IdentityAPI`, `BookingAPI`, `PaymentAPI`.
- `PreferenceCenter`, `ContactService`, `NotificationWorker`.
- `EventBus`, `AnalyticsETL`, `Warehouse`, `FeatureStore`, `ModelTraining`.
- `CRMConnector`, email provider, advertising processor.
- `SearchIndex`, `SupportPortal`, `AuditService`, `BackupVault`, `RestoreWorker`.
- `DataCatalog`, `PurposeRegistry`, `PolicyService`, `RecipientRegistry`.

Known issues:

1. Booking forms ask for date of birth and location history with no clear purpose.
2. APIs publish full `CustomerProfile` objects onto `booking.created`.
3. Analytics workers and `NotificationWorker` share a database role reading every column.
4. Event topics let any internal service subscribe by topic name.
5. Warehouse retains clickstreams/user IDs forever, allowing unapproved CSV exports.
6. Analysts build transaction-history segments and share notebooks freely.
7. `ModelTraining` ingests raw notes; artifacts, models, and logs lack lineage.
8. Shared `SearchIndex`/vector index filters tenant using client-supplied `X-Tenant-ID`.
9. CRM checks only boolean `consented`, ignoring purpose and version.
10. Yesterday's queued marketing jobs still send after user choice updates.
11. Email/ad vendors changed storage regions without notifying data governance.
12. One export endpoint accepts arbitrary destination URLs in requests.
13. Logs capture `Authorization` headers and full URLs with tracking/query strings.
14. Privacy Center deletes records in `BookingDB` leaving caches, warehouse, and backups intact.
15. `RestoreWorker` revives old preference states and restarts halted campaign jobs.
16. Fraud, marketing, and transactions share `purpose=BUSINESS`.
17. CI jobs can add consumers/fields and toggle off purpose policies.
18. Several tenants hold contracts banning analytics/marketing reuse outside approved scopes.
19. Support staff can export Tenant B records using Tenant A accounts.
20. No lineage connects raw data → derived scores → vendor recipients.

### 30.2. Task A — Purpose Specification

Select at least six purposes: `booking.transaction`, `booking.reminder`, `security.fraud_detection`, `analytics.service_reliability`, `marketing.email`, and `model.training`.

For each purpose, define **owner, concrete description, minimal data categories, sources, operations, subjects/tenants, recipients, retention, applicable choices/rights, review requirements from qualified teams, and version**. Never assume one legal basis fits all. Mark **unapproved purposes** as disabled by default.

### 30.3. Task B — Data Flow Diagram and Inventory

Diagram `user → UI → booking API → transactional DB → event bus → notification/analytics/AI/CRM → vendors`, plus branches for `logs/traces, cache/index, backup/restore, privacy requests`. On **each edge**, label:

1. Source asset, owner, and field projection.
2. Purpose ID/version and processing operation.
3. Verified principal/workload and tenant/subject scope.
4. Recipient/destination, region/vendor, and transfer boundary.
5. Classification, retention/holds, and deletion/correction lifecycle.
6. PEP/controls and evidence proving the flow is permitted.

Tag edges **lacking purpose or recipient reviews** as **`BLOCKED/REVIEW_REQUIRED`**, never treating them as officially approved flows.

### 30.4. Task C — Permission Design and Data Minimization

Build a role/action/purpose matrix covering `booking-api`, `reminder-worker`, `fraud-service`, `analytics-etl`, `marketing-connector`, `model-trainer`, `support-viewer`, `privacy-request-worker`, and `recovery-worker`.

Demonstrate that:

- `reminder-worker` cannot run `SELECT *` on full customer tables.
- A service authorized to send SMS cannot automatically export ad audiences.
- Analytics workers cannot read Restricted documents outside reviewed scopes.
- Tenant A never views Tenant B records, model outputs, or vector retrievals.
- Export destinations resolve to verified recipient IDs and approved purposes—never client URLs.
- Pipeline operators cannot edit purpose policies to grant themselves bulk read, decrypt, or export rights.

Design **typed events, warehouse views, network/egress policies, recipient allowlists, and audits**; distinguish what must be tested directly against runtime DB/IAM.

### 30.5. Task D — Rights/Preferences and Lifecycles

Suppose User X changes marketing choices while a job is queued, later requests a phone-number correction, and submits a deletion request evaluated under applicable conditions. Write the workflow covering:

- Identity/authority verification and request scope.
- Reading current choice/processing states and purpose rules without shared booleans.
- Stopping/suppressing delayed marketing jobs where required by contracts.
- Propagating corrections/deletions to caches, warehouse, feature store, recipients, and inventoried copies.
- Handling retention, holds, exceptions, backups, and restore reconciliation.
- Distinguishing `PENDING_VENDOR`, `PARTIAL`, and `COMPLETE` with evidence, deadlines, and owners.
- Avoiding disruption to valid transactional/security purposes absent matching conditions.

**Advanced Exercise:** a model score computed from stale data drove an impactful user decision. Describe **accuracy, correction, recomputation, and human review** alongside limits of removing records from trained models.

### 30.6. Task E — Testing and Evidence

Select at least **15 negative/fault tests and 5 positive tests** from PB-T01–PB-T60. Mandatory coverage:

- Unknown event fields, full-object broadcasts, direct DB reads.
- Clients/workloads borrowing wrong `purposeId` values to export.
- Cross-tenant warehouse, aggregate, and vector retrieval leaks.
- Out-of-allowlist recipients or region shifts.
- Updated consent/preference states, stale queued jobs, idempotency.
- Registry/PDP outages, expired grants/approvals, TOCTOU.
- Logs/APM/traces holding canary PII and core dumps.
- Deletions/corrections/backup restores with current-state reconciliation.
- Reviewed training datasets, derived scores/features, and model providers.
- Positive policy-compliant booking, reminder, transaction, aggregate, and export flows.

Document per test: **test actor, data asset, purpose, requested fields, recipient, independent oracle, expected decision, actual side effects, logs/exports/sinks checked, and coverage gaps**. Never use unauthorized real data in tests.

### 30.7. Task F — ADR, Runbook, and Adoption Plan

Compare three options: **policy docs/manual review**, **single shared API consent/purpose flag**, and **layered purpose registry + typed projections + runtime PEPs + lineage + lifecycle/DR**. Choose an architecture for Confidential/Restricted data weighing **latency, delivery speed, privacy risk, operator burden, CI gates, observability, and recovery**.

Write a **runbook** for discovering the CRM received an off-purpose list: containment, evidence, impact/scope, recipients, data copies, legal/privacy owner decisions, remediation, verification, and post-mortem. Explicitly document **what cannot be recalled technically** and contractual/incident actions.

### 30.8. Self-Assessment Rubric

A passing design does more than drop `purposeId` into messages. It proves:

- **Specific, reviewed purposes** before flows become active.
- **Trusted authorities** establish subject, tenant, workload, purpose grants, and recipients.
- **Field-level data minimization** at sources, workers, queries, analytics, and exports.
- **Purposes never bleed automatically** into ETLs, models, CRMs/vendors, or backups.
- **Rights, preferences, and lifecycles** verify current state with lineage and evidence.
- **Denies yield zero side effects**; legitimate Permits keep serving business needs.
- **Defense in depth** enforces real IAM/DB/egress policies, audits, and incident workflows.

### 30.9. Pre-Deployment Review Checklist

1. **Is there an inventory of data assets and owners?** Including sources, fields, classifications, tenant scopes, and copies?
2. **Does every flow have a specific purpose ID/version?** Without lumping everything into `BUSINESS` or `INTERNAL`?
3. **Are purpose, processing basis, choice/consent, and IAM permissions separated?**
4. **Who holds authority to review processing bases, notices, and applicable obligations?**
5. **Which fields are truly needed per purpose?** Can projections or aggregates replace raw rows?
6. **Is anything collected "just in case"?** If so, which purpose justifies it?
7. **Do collection UIs explain choices/notices contextually without dark patterns?**
8. **Are missing/unknown fields rejected or stripped instead of saved in `extras`?**
9. **Do event/queue payloads avoid broadcasting full user/customer records?**
10. **Do separate policies govern reads, transforms, training, sends, and exports?**
11. **Are workload identities, tenants, and owners verified from trusted sources?**
12. **Can clients send `purposeId` or tenant headers to escalate privileges?**
13. **Do PEPs/PDPs validate actions, fields, recipients/destinations, and grant versions?**
14. **Do DB/IAM/warehouse grants prevent direct-query bypasses?**
15. **Do query/field/row scopes isolate tenants A/B/C across caches and indexes too?**
16. **Does lineage trace through ETLs, transforms, joins, aggregates, features, and models?**
17. **Are derived scores/embeddings classified by linkability risk?**
18. **Are re-identification, small-group, differencing, and aggregate-leakage tests run where warranted?**
19. **Does analytics define explicit purposes, fields, retention, and viewer permissions?**
20. **Do training, fine-tuning, and RAG undergo purpose reviews and dataset manifests?**
21. **Are provider prompts, logs, embeddings, outputs, and model artifacts governed?**
22. **Do new secondary uses or recipients trigger pre-rollout reviews beyond network/IAM?**
23. **Are vendors/subprocessors accurately mapped by role and usage constraints?**
24. **Are destinations, regions, and onward transfers reviewed and technically restricted?**
25. **Do exports enforce field projections, byte/row bounds, private storage, and TTLs?**
26. **Are queries, exports, new consumers, and policy edits audited with minimized data?**
27. **Can logs, traces, metrics, RUM, or crash dumps accidentally leak raw PII?**
28. **Are security audits separated from operational logs in permissions and retention?**
29. **Do key, transport, and storage permissions match classifications without mistaking encryption for purpose policy?**
30. **Does retention bind to purposes and copies rather than keeping raw analytics forever?**
31. **Do legal holds and retention exceptions carry owners and audits?**
32. **Do rights/subject requests verify identity without leaking others' data?**
33. **Do corrections/deletions propagate via lineage with vendor acknowledgements?**
34. **Is `COMPLETE` set strictly on verified in-scope evidence rather than "job dispatched"?**
35. **Are preference states scoped by purpose, version, source, timestamp, and processing conditions?**
36. **Do async jobs recheck current state/grants per policy and resist replays?**
37. **Can a preference change wrongly block valid transactional or security flows?**
38. **Do backups/restores reconcile current deletions and preferences?**
39. **Have limits of erasing data already in trained models or vendor exports been addressed?**
40. **Do schema, consumer, destination, and purpose edits face CI approvals/contract tests?**
41. **Does the system fail securely when purpose authorities or recipient registries lack data?**
42. **Do collector/permission outages avoid raw fallbacks or unapproved external endpoints?**
43. **Do `DENY` tests verify zero side effects across queues, objects, vendors, and DBs?**
44. **Do positive tests verify booking, reminders, and required operations instead of treating deny-all as success?**
45. **Do incident runbooks cover off-purpose flows, vendor exfil, shadow ETLs, and AI leaks?**
46. **Are privileged admins and control-plane policy bypasses controlled?**
47. **Do tests exercise effective runtime IAM/DB/egress rather than only mocking `canAccess`?**
48. **Does an ADR capture risks, trade-offs, owners, review triggers, and residual risks?**
49. **Do reviews trigger upon adding tenants, SDKs, vendors, models, jurisdictions, or asset categories?**
50. **Are unachievable absolute guarantees and needed supplemental evidence explicitly documented?**

## Key Takeaways

**Purpose-driven data flow auditing** verifies **why data is processed at every hop**, beyond checking API keys or encrypted channels. A valid purpose in a booking service **never automatically permits marketing, profiling, AI training, or sharing with new recipients**; a consent flag never replaces assessing processing bases and conditions; and deleting a database row never removes it from warehouses, features, vendors, or backups. Design **purpose specifications and versioned reviews, field-level minimization, verified actors/tenants, purpose-aware PEPs/PDPs, recipient allowlists, data lineage, retention/rights lifecycles, safe observability, and DR reconciliation**. Test **zero side effects on `Deny`**, while proving legitimate data flows keep working. Only when every data edge carries a verifiable purpose, scope, recipient, retention, and evidence does **Privacy by Design** become a concrete architectural practice inside **Secure Design Principles**.
