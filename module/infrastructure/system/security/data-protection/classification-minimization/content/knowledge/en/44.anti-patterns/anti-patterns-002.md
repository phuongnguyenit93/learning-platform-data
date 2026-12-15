# Keeping Data "Just in Case": The Just-in-Case Retention Anti-pattern in Classification and Data Minimization

> **Chapter:** Anti-pattern  
> **Topic:** Keeping data because it might be useful  
> **Module:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Design data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scopes. Learners apply masking, collection limitation, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle.

## Learning Objectives

After this lesson, learners can:

1. Identify the **"keep just in case"** anti-pattern at collection, storage, processing, sharing, logging, analytics, AI, and backup boundaries.
2. Distinguish **specific purpose, demonstrable necessity, and valid retention authority** from vague rationales like "for AI later," "in case we need to investigate," or "storage is cheap."
3. Analyze how excess retention affects **attack surface, IAM, classification, data subject rights, incident response, backups, vendor contracts, and engineering costs**.
4. Perform minimization assessments across **fields, rows, subjects, precision, frequency, duration, copy count, and recipient scope**.
5. Build **data inventories, lineage, purpose-to-field matrices, retention decisions, and owner approvals** to determine what genuinely needs to be kept.
6. Distinguish **deletion, restriction, masking, anonymization, aggregation, archival, encryption, and retention holds** without treating them as equivalent.
7. Design **source-side blocking points** in Spring Boot, API DTOs, SQL projections, Kafka events, SDK telemetry, AI/RAG, and SaaS.
8. Plan remediation for accumulated **legacy data** across databases, caches, CDC, DLQs, object versions, logs, search indexes, analytics, providers, and backups.
9. Define **justified exceptions** such as transaction evidence, preservation holds, service recovery, or applicable legal/contractual purposes, with scope, authorized approvers, and periodic reviews.
10. Write **YAML policy-as-code, PostgreSQL SQL, Java 17/Spring Boot, and JUnit** examples to test enforcement of field/retention policies.
11. Use **synthetic fixtures** and independent tests to prove data is neither collected nor retained out of scope, rather than trusting a "deleted" ticket status.
12. Apply a **multi-tenant delivery platform case study**, an end-to-end test matrix, and a decision checklist before introducing more data into a system.

## 1. What Is the "Keep Data Just in Case" Anti-pattern?

**Just-in-case retention** is collecting or keeping data without a **sufficiently clear current or approved usage purpose**, without proving **how much of each data category is needed**, or without a decision on **when and why to stop using, delete, restrict, or re-evaluate it**.

Phrases that typically signal this anti-pattern:

- "Keep the raw payload; we might need it for debugging later."
- "We'll do machine learning later and will need more data."
- "The database has plenty of space—why delete?"
- "Just keep backups forever to be safe."
- "Not sure what the law requires, so better not delete anything."
- "We have consent, so keep every data type for every feature."
- "Send the whole `CustomerEntity`; the partner will pick the fields it needs."
- "The data lake has internal permissions, so ingest everything."
- "Instead of fixing the collector, add DLP at the end of the pipeline."
- "Only delete in the UI; keep a hidden table so we can restore it."

Not every instance of **retaining data for a future need** is wrong. A defined, justified, bounded, and approved future purpose differs completely from keeping data indefinitely in hopes it proves useful. The anti-pattern lies in **missing purpose, missing limits, missing decision basis, or uncontrolled copies**, not mechanically in long retention periods.

### 1.1. Pragmatic Definition

A dataset is being kept "just in case" when the accountable owner **cannot provide verifiable answers** to:

1. Which specific data is held, and to **which person/tenant** does it belong?
2. Which **purpose, output, or obligation** requires it?
3. Why can we not use **fewer fields, fewer records, lower precision, or shorter duration**?
4. Who is permitted to **view, modify, export, analyze, or share** it?
5. Which **copies, providers, and derived systems** does the data pass through?
6. What is the **end-of-purpose condition**?
7. Who approved it, and what evidence shows **retention/exceptions are enforced properly**?

When these cannot be answered, the appropriate state is **NEEDS_PURPOSE_REVIEW/UNJUSTIFIED_RETENTION**—never auto-downgrade data to Public or delete everything without an impact assessment.

### 1.2. Difference Between "Might Be Useful" and "Necessary"

A field like `recipientPhone` can be very useful to an assigned delivery courier, yet that does not make it necessary to compute **on-time delivery rates by district**. Business utility is one factor to weigh; **necessity within the exact purpose, audience, operation, and lifecycle** determines how much data should be processed.

### 1.3. The Anti-pattern Can Exist Even When Data Is Well Secured

A DB with strong encryption at rest, IAM, network ACLs, and backups can still **over-retain** if a schema holds raw data with no remaining purpose. Security and minimization reinforce each other but **do not replace** each other.

## 2. Why Does This Anti-pattern Appear So Easily?

Engineering teams often optimize first for **debuggability, analytics flexibility, and avoiding schema change costs**, while obligations around purpose, data subjects, and lifecycles span multiple teams.

| Driver | Short-Term Benefit | Potential Consequence |
| --- | --- | --- |
| "Just store raw JSON" | Faster incident investigation | Increases PII in storage/logs/backups |
| "Ingest all columns" | Avoids updating ETL later | Consumers can read unneeded data |
| "Keep all events forever" | Flexible replay/backfill | Rehydrates modified/deleted data |
| "Never expire backups" | Perceived recovery safety | Retains data outside lifecycle, increases recovery risk |
| "Enable SDK autocapture" | No event design needed | Collects excess inputs, locations, or identifiers |
| "Send whole object to vendor" | Fast integration | Sharing outside purpose and hard to retract |
| "Build a lake for future AI" | Ready initial corpus | Unclear consent/purpose/processor/retention |
| "Soft-delete everything" | Easy recovery from mistakes | Data remains queryable/ingested into BI |
| "Unclear owner" | Does not block releases | No one reviews purpose and expiry |
| "No deletion job" | No lifecycle to build | Retention becomes effectively infinite |

### 2.1. Storage Cost Is Not the Measure of Risk

Storing one column or object may look cheap, yet the costs of **IAM, encryption keys, processor reviews, data subject requests, incident containment, legal discovery, migrations, restores, and lineage** scale with the number of places data resides.

### 2.2. The "Safer to Keep It" Mindset

Keeping data may reduce accidental deletion risk, yet it **increases disclosure and misuse risk**. The sound approach is not "delete everything immediately," but a **decision model with proper safeguards, verification, holds, and rollback**.

### 2.3. Unclear Ownership Boundaries

Business owners decide purpose, engineering provisions storage, data science consumes downstream, and vendors hold copies. Without someone accountable **across assets and recipients**, every team has an incentive to keep an extra copy "just to be safe."

### 2.4. Misaligned Metrics

A dashboard measuring **record counts, lake volume, event volume, and model feature coverage** encourages keeping more, while failing to measure **the share of fields without a purpose, data age without an exception, raw copy count, or deletion effectiveness**.

## 3. Threat Model: From One Extra Field to Multiple Risk Paths

~~~mermaid
flowchart TD
    A[Collect unnecessary extra data] --> B[Primary database and event history]
    B --> C[Application logs/APM]
    B --> D[CDC, Kafka, DLQ]
    B --> E[BI and analytics]
    B --> F[SaaS/partner API]
    B --> G[Backup/DR]
    E --> H[AI/RAG, training, exports]
    D --> I[Replay and recreating old copies]
    F --> J[Subprocessors and provider caches]
    C --> K[SIEM and support tickets]
    G --> L[Restores reintroducing old data]
    H --> M[Increased linkability and exposure]
    I --> M
    J --> M
    K --> M
    L --> M
~~~

### 3.1. Attack Surface Expands Along Data Paths

An unneeded contact record can be **copied to logs, ETL, and providers** even when the application did not intend to share it. The number of paths to govern, authorize, monitor, and contain during an incident grows with the data graph, not merely database size.

### 3.2. Wrong-Actor and Wrong-Purpose Risks

A service account with `SELECT` on the entire `CustomerEntity` when a job only needs `status` can become a **cross-tenant export** vector if authorization is missing. An AI retrieval tool pulling raw support notes to answer "was the order delivered?" both bloats prompt data and risks disclosing someone else's data.

### 3.3. Data Resurrection Risk

Deleting contact data at the source today can be undone tomorrow by **ETL backfills, Kafka replays, stale caches, or backup restores** rehydrating old values. Designing deletion solely for the primary row does not solve copy retention.

### 3.4. Uncontrolled "Audit Evidence" Risk

Storing raw data "in case we need to audit" can create an un-ACL'd, un-retention-managed system of its own. Good evidence usually consists of **metadata, event type, `policyRef`, `decisionRef`, result, and a restricted vault when needed**—not dumping full records into every ticket.

## 4. Spotting the Anti-pattern Across Data Layers

| Layer | "Just in Case" Sign | Inspection Question |
| --- | --- | --- |
| Form/collection | Required fields unused by features | Is there a documented necessity decision? |
| Mobile SDK | Autocapture of all screen inputs | Does network egress carry extra fields? |
| API | Accepts and persists full request payload | Are there strict DTOs/allowed fields? |
| Database | Unused columns, permanent soft-deletes | Is there a lifecycle owner and end event? |
| Event broker | Before/after images of every column | Which subscribers have a valid purpose? |
| Debug logs | Full request/response bodies logged | Can structured metadata suffice? |
| BI/data lake | Raw tables replicated wholesale | Do queries need rows/identifiers? |
| Search/OCR | Text/chunks persist after source changes | Is there lineage and propagation? |
| AI context | Full profile injected into prompts | Is there tool-level projection? |
| SaaS | Sync all contacts to multiple providers | Is the recipient contract properly scoped? |
| Nonprod | Prod clones without expiry | Would synthetic data suffice? |
| Backup/DR | Snapshots without inventory/retention | Are there restore gates/hold decisions? |
| Export/file | CSVs on shared drives indefinitely | Recipient, expiry, disposition evidence? |
| Audit | Raw proofs stored "to prove things" | Is minimal evidence an alternative? |

### 4.1. An Unused Field Cannot Necessarily Be Deleted Immediately

A field may serve **recovery, reconciliation, fraud review, dispute resolution, audit, or valid recordkeeping obligations** even if it does not appear in current APIs. Identify the **authoritative owner/obligation/retention policy**, rather than concluding from static code search alone.

### 4.2. A Used Field Is Not Automatically Permitted to Keep

Code currently reading `recipientPhone` to render a dashboard does not prove **business need or valid purpose**. Before rewriting a pipeline, separate **current technical dependencies** from **approved processing requirements**.

### 4.3. Do Not Treat "No Observed Usage" as Sufficient Proof

Query logs may miss offline jobs, disaster recovery, or legally required holds. Combine **lineage, owner consultation, access/usage metrics, application tests, and preservation reviews**.

## 5. Distinguishing Data Minimization From Retention Limitation

**Data minimization** answers **how much to collect and process, at what granularity, and for whom/which purpose**. **Retention limitation** answers **until what condition or time to retain, and how to handle data when the purpose ends**. The two mechanisms are related but distinct.

### 5.1. Seven Axes of Minimization Assessment

| Axis | Question | Improvement Example |
| --- | --- | --- |
| Field | Is this column needed? | Omit `recipientPhone` from status BI |
| Record/subject | Are all customers/orders needed? | Assigned shipments only |
| Precision | What precision is required? | Zone instead of exact GPS |
| Frequency | How often must we collect? | On-change instead of continuous tracking |
| Time window | How much history is needed? | Time buckets for reporting |
| Copy count | How many places store it? | Stop sending raw bodies to APM/CRM |
| Recipient/operation | Who needs to view/do what? | Mask for support, omit for analytics |

### 5.2. Minimization Is Not Just Deleting After Collection

If a mobile SDK already sent exact location to a vendor and the backend deletes it immediately afterward, **data has already crossed the trust boundary**. Stronger design **avoids collecting or coarsens before egress**.

### 5.3. Retention Must Have a Trigger

"Keep 90 days from creation" is merely an **illustrative config example**; some cases measure retention from **contract end, delivery completion, dispute resolution, reporting cycle close, or a legal event**. Never substitute a generic day count for an approved policy.

### 5.4. Do Not Conflate Retention With Availability

A backup retained for restore is not automatically usable for analytics. A document held in a restricted evidence vault is not automatically shareable with marketing. **Keep for purpose A** does not mean **may use for purpose B**.

## 6. Specific Purpose and the "If Removed, What Breaks?" Test

Before deciding to retain data, specify a **testable purpose**: who acts, what output is produced, which data is used, stop conditions, and the impact if the data is absent.

### 6.1. Weak vs. Stronger Purpose Statements

| Weak | Stronger |
| --- | --- |
| "For operations" | Reconciling status of active delivery orders |
| "Might help AI" | Evaluating synthetic test sets for misrouted-ticket detection in an approved trial |
| "Analyze later" | Reporting late delivery counts by zone and week |
| "In case of investigation" | Preserving evidence by approved case/category and hold |
| "Keep for support" | Assisting a specific ticket within its permitted handling window |
| "For compliance" | Per recordkeeping policy confirmed by authorized roles |
| "For marketing" | Sending specific communications per applicable purpose and authority |

A specifically worded purpose **is not automatically lawful**; it still requires evaluating basis/conditions/contracts in context. Yet it enables owners and testers to determine the data actually needed.

### 6.2. The Deletion Challenge

For each field, ask:

1. If **not collected at all**, which feature fails?
2. If only a **coarse/aggregate value** is kept, which outcome changes?
3. If deleted after the end event, which **approved obligation or use case** is impacted?
4. If a consumer needs it later, can it be **fetched just-in-time from an authoritative source** rather than stockpiled?
5. If retention is required, can it be **isolated/quarantined/restricted** instead of broadly accessible?

The outcome should not be a race to delete data; it should be an **evidence-backed necessity assessment**.

### 6.3. Business Utility Must Be Substantiated

A claim that "AI might lift conversion by 5%" is insufficient without **scope, hypothesis, test methodology, lower-data alternatives, approval, and a disposal plan**. Never invent quantitative benefits to justify retention.

### 6.4. Purpose Changes Require Re-evaluation

Data collected to fulfill delivery cannot automatically be used for **model training or sent to another BI vendor**. A new purpose can require a fresh assessment and authorization even when the source fields are identical.

## 7. Field–Purpose Matrix: Delivery Platform Example

Consider a delivery system with a **Courier App, Customer Status API, Partner Status Webhook, and Analytics Dashboard**.

| Field | Assigned Courier | Customer Status API | Partner Status | Analytics Dashboard |
| --- | --- | --- | --- | --- |
| `partnerShipmentRef` | May be needed | May be needed (scoped) | Yes | No if aggregates suffice |
| `deliveryStatus` | Yes | Yes | Yes | By category |
| `statusUpdatedAt` | Yes | Yes | Possibly | Time bucket |
| `recipientName` | May be needed | No by default | No | No |
| `recipientPhone` | May be needed | No | No | No |
| `fullDeliveryAddress` | May be needed | No by default | No | No |
| `zone` | Yes | Possibly | Possibly | Yes |
| `exactGPS` | Only if valid task needs | No by default | No | No |
| `deliveryNote` | Possibly for task | No | No | No |
| `proofDocumentBytes` | Only per permission | No by default | No | No |
| `proofAvailable` | Possibly | Possibly | Possibly | No if unneeded |
| `JWT/accessToken` | Auth boundary only | Never in data output | No | No |
| `tenantRef` | Trusted server context | Trusted auth scope | Recipient scoping | Not as public identifier |

This table is **illustrative for this lesson**, not a uniform requirement for every delivery service. Business owners, records, security, and privacy must decide what depends on contracts, laws, and operations.

### 7.1. Why Keeping the Full `OrderEntity` Is an Anti-pattern

A partner only needs **status, `partnerShipmentRef`, and `occurredAt`**. Sending the full `OrderEntity` exposes fields the recipient does not need; later, if `recipientIdDocument` is added to the entity, the webhook may silently leak it even though the JSON remains backwards-compatible.

### 7.2. Distinct Goals Do Not Share Raw Exports

Couriers need contact info during active assignments; dashboards only need counts. Never design a single `/orders/full` endpoint for both mobile couriers and BI with the promise "the consumer will drop unneeded columns."

### 7.3. Enforce Minimization Upstream

Build **DTOs, query projections, field allowlists, schema contracts, and recipient authorization** before serialization. Masking after a payload has left the service does not stop downstream copies.

### 7.4. How to Prove Excess Retention Was Reduced

Use synthetic tenants A/B with the same local `orderRef`, fake contact markers, and test sinks; verify **the partner receives no contact info in body/headers/query**, BI cannot access base phone columns, and logs contain no raw values. Testing only for HTTP 200 is not enough.

## 8. Justified Retention Differs From "Afraid to Delete"

There are legitimate purposes and conditions requiring data retention, such as **transaction evidence, audit integrity, dispute handling, security, recovery, or applicable legal/contractual obligations**. The crux is **basis, scope, accountability, and end/review conditions**.

### 8.1. Comparing Two Approaches to Retention

| Keeping "Just in Case" | Justified and Bounded Retention |
| --- | --- |
| No specific purpose | Clear `purposeRef`/`obligationRef` |
| "Anyone who needs it" | Role, tenant, and operation scoping |
| Keep every field | Necessary fields/record categories |
| Unknown expiration | Retention trigger/policy |
| Copy straight to lake | Inventory and approved recipients |
| Unknown approver | Owner/approver and review |
| No serve vs. preserve split | Restricted archive/hold handling |
| Ticket says "done" | Per-target evidence and limitations |
| Fear deleting breaks things | Testable backup/recovery and safety rails |

### 8.2. Legitimate Preservation Case

An invoice may have to be retained under an applicable retention rule even after a contact profile has been dispositioned. Yet **retaining the invoice** does not authorize keeping **marketing exports and raw APM bodies** for the same subject. Holds must be scoped by **asset/record/category/purpose**.

### 8.3. Exceptions Require Review, Not a Default Escape Hatch

If an immutable backup cannot yet selectively erase one object type, policy may require **restore safeguards, lifecycle plans, restricted access, and time-bound reviews**. "Cannot delete it" does not mean infinite retention rights or permission to replay it on restore.

### 8.4. Never Invent a Universal Statutory Period

Retention/deletion rights and durations depend on **jurisdiction, data category, organizational role, contracts, holds, and context**. This lesson uses `policyRefs` and end events rather than presenting day counts as universal conclusions.

## 9. Data Inventory: You Cannot Delete What You Do Not Know You Hold

To eliminate excess data, an organization must first know **what was collected, where it resides, for what purpose, who receives it, and what copies were created**. An inventory is more than a list of database tables.

### 9.1. Minimum Inventory Contract

| Attribute | Meaning |
| --- | --- |
| `assetRef`/`sourceRef` | Dataset, object, message, or document |
| `ownerRef`/`stewardRef` | Purpose decision-maker and metadata maintainer |
| `classificationRef` | Category/sensitivity and labeling provenance |
| `fieldCategoryRefs` | Contact, location, financial, identifier, free text... |
| `purposeRefs` | Approved purposes for each processing activity |
| `collectionPointRefs` | Forms, APIs, SDKs, OCR, producers, vendor imports |
| `recipientRefs` | Internal workloads, employee roles, providers/subprocessors |
| `subjectMappingRef` | How records link to a person/tenant |
| `retentionPolicyRef` | Trigger, duration rule, holds/exceptions |
| `endOfPurposeEvent` | Condition terminating the need |
| `lifecycleActionRef` | Delete/restrict/archive/aggregate by scope |
| `derivedAssetRefs` | Search, logs, BI, cache, outbox, AI, backups |
| `accessControlRefs` | IAM/ABAC/RLS/token scopes |
| `lastObservedAt` | Evidence of when data/copies existed |
| `status` | KNOWN/UNOWNED/UNMAPPED/UNDER_REVIEW |
| `dispositionEvidenceRefs` | Disposition evidence and limitations |

### 9.2. Do Not Copy Raw Data Into the Inventory

To record that `Shipment.deliveryAddress` contains contact/location data, the catalog does not need **real addresses**. Use schemas, classifications, field paths, counts/bands, source lineage, and safe `evidenceRefs`. Inventory metadata still carries sensitivity and must be access-controlled.

### 9.3. Unknown Copies Are a Governance State

A SaaS connector or APM vendor may hold unobservable copies. Never equate **not listed in inventory** with **does not exist**. Record unknown paths, risks, owners, investigation steps, and review triggers.

### 9.4. Point-in-Time Inventory Coverage

Schema, SDK, export job, partner, or DR changes can spawn new copies. A 100% coverage report on last week's snapshot does not prove there is no shadow data today.

## 10. Data Lineage: How Many Copies Does One Extra Field Spawn?

~~~mermaid
flowchart LR
    A[Mobile SDK + API] --> B[Customer/Shipment DB]
    A --> C[Telemetry/Crash reporting]
    B --> D[Kafka + CDC]
    D --> E[Warehouse and BI]
    B --> F[PDF / Object Store]
    F --> G[OCR / Search / RAG]
    B --> H[Support SaaS]
    B --> I[Backup / Read Replica]
    E --> J[AI training/evaluation exports]
    D --> K[Retry / DLQ / Archive]
    I --> L[Restore / DR]
    M[Current purpose/retention decisions] --> B
    M --> D
    M --> E
    M --> F
    M --> H
    M --> I
~~~

### 10.1. Edges Also Need a Purpose

Source DB → Kafka may be an operational event, while Kafka → BI and BI → AI evaluation involve **distinct purposes and recipients**. Without attaching reasons and field contracts to each edge, you cannot know which copies remain justified.

### 10.2. Data Lineage in Asynchronous Workflows

A delete event can be ACKed at the broker while a **consumer has not applied it, a DLQ retains the raw payload, or a backfill reloads old versions**. Lifecycle execution requires **versioning, idempotency, per-target evidence, and replay guards**.

### 10.3. Derived Copies Can Still Be Linkable

Hashed `customerRef`, vector embeddings, OCR text, indexed support notes, and small analytics cells may still link back to a subject. Do not drop them from the graph merely because literal names or phone numbers are gone.

### 10.4. Historical Copies Differ From Serving Current Data

Sometimes event history must be preserved within scope; however, operational read models must reflect current corrections and restrictions. Map **preserve vs. serve/process** by purpose instead of applying one deletion rule to every target.

## 11. Database Anti-pattern: Storing Every Field Because the Schema Already Has It

A large entity often grows from a few essential fields into an auxiliary data warehouse. When every use case runs `SELECT *` or serializes the entity directly, retained/read fields expand with the schema without purpose reviews.

### 11.1. Technical Signs

- A `customers` table holds `previous_phone_1`, `previous_phone_2`, `old_address`, `temporary_note` with no retention governance.
- A `raw_request_json` column retains full payloads even after structured fields are extracted.
- Entity relationships eager-load personal contacts into status APIs.
- `soft_deleted_at` is set, yet records still appear in analytics or exported backups.
- JSONB columns hold **unknown nested fields** bypassing the field catalog.
- ETL copies entire tables to the lake "in case we build reports later."
- `SELECT` grants on base tables are overly broad for reporting roles.
- Migrations only add columns, with no deprecation/cleanup plan.

### 11.2. Three Questions for Every Column

1. **Source purpose:** Does the field serve a current/approved operation?
2. **Storage necessity:** Must the raw field be kept after the output is generated?
3. **Lifecycle:** When does the field or record reach end-of-purpose, and which copies must be handled alongside it?

If the answer is "code currently uses it" without an approved purpose, mark it **NEEDS_PURPOSE_REVIEW**.

### 11.3. Splitting Data and Restricted Evidence

You do not necessarily need separate physical databases for every category, yet you can separate **purpose-specific tables/views, row/column grants, restricted evidence storage, and retention policies**. The goal is preventing a status consumer from accessing the full `CustomerEntity` merely because it shares a transactional database.

### 11.4. Dropping a Column Is Not the End

A column `DROP`ped from the source may persist in **backups, CDC before-images, old WAL/snapshots, BI staging tables, and test clones**. You need a lifecycle plan and copy evidence. Never claim "physically erased everywhere" without verification.

## 12. Logging Anti-pattern: Keeping Raw Bodies "To Debug When Needed"

Debugging is frequently used to justify writing **Authorization headers, user contacts, delivery notes, prompts, response payloads, and SQL bind values** into application logs/APM. This creates a new PII store with a different audience and retention than the source.

### 12.1. Alternatives

| Debug Need | Should Not Keep by Default | Metadata That May Suffice |
| --- | --- | --- |
| API request failure | Full JSON body | `endpoint`, `schemaVersion`, `errorCode`, `traceRef` |
| Partner delivery error | Entire customer payload | `recipientRef`, `statusCode`, `deliveryAttempt` |
| DLP violation | Matched raw phone/token | `fieldCategory`, `ruleRef`, `action`, `evidenceRef` |
| SQL latency | Full bind values | `queryFingerprint`, `timingBucket`, `rows` |
| AI tool failure | Raw prompt and tool result | `toolRef`, `policyVersion`, `failureCode` |
| Auth debugging | JWT/cookie/refresh token | `tokenType`, `grantRef`, `decision outcome` |
| Data quality anomaly | Raw bad record in broad dashboard | Validation rule/count/`sourceVersion` |
| Retry troubleshooting | Original sensitive message | Opaque `operationRef`, replay state |

### 12.2. Test Before and After Log Redaction

Use fake contact/token markers in a sandbox; inspect **application logs, APM span attributes, gateway access logs, error telemetry, exception handlers, and outbound vendor traces**. Downstream pipeline redaction is insufficient if an agent already transmitted raw content beforehand.

### 12.3. Forensic Exceptions Must Not Become the Default

Sometimes raw evidence is needed for an investigation; it requires a **`caseRef`, justification, restricted storage, role/time limits, approval, audit, and disposal plan** per policy. Never leave request-body logging enabled across production indefinitely.

### 12.4. An Unobservable Scanner Differs From CLEAN

If a logging scanner cannot parse a compressed/encrypted file or stops running, report **UNSCANNABLE/UNKNOWN**, not "no PII found." Zero alerts can mean the collector is offline.

## 13. Analytics/Data Lake Anti-pattern: "Ingest First, Govern Later"

A lake ingesting all production tables can accelerate data product delivery, yet makes **purpose, access, classification, retention, and subject-data lineage** hard to govern.

### 13.1. Error-Prone Raw Lake Design

~~~text
Operational CustomerEntity
  -> CDC SELECT ALL
  -> Raw bronze zone
  -> BI staging
  -> Unbounded researcher notebooks
  -> CSV exports / model training
  -> Vendor analytics and archive
~~~

In this diagram, "just one ETL pipeline" actually creates **multiple copies and recipients**. Each consumer does not automatically hold rights to source data.

### 13.2. Conditional Alternatives

- **Purpose-specific extracts** with explicit column/row scopes.
- **Aggregations** at the source boundary when reports do not need subject-level records.
- **Coarse zones/time buckets** instead of exact locations/timestamps.
- **Pseudonymous IDs with governed mapping/access** when linkage is required.
- **Data products with an owner, schema, classification, allowed consumers, and retention**.
- **Access views/role grants** instead of granting `SELECT` on base tables.
- **Ephemeral experiment datasets** with reviews and lifecycles.
- **Privacy-preserving analytics** where use case and quality criteria fit.

No technique automatically renders data anonymous; re-identification and join risks must be assessed in context.

### 13.3. Separate Storage Authority From Usage Rights

Even when a restricted raw zone must exist for a valid purpose, that does not grant every analyst read access. A data lake must separate **source retention authority** from **consumer-purpose authorization**; never open raw datasets simply because access is "internal."

### 13.4. Practical Testing

Test `SELECT` on contact columns using a reporting role, run synthetic cross-tenant queries, diff export contracts, and reconcile lineage. If a pipeline outputs exact phone numbers when the dashboard only needs counts, it is an anti-pattern regardless of raw zone size.

## 14. AI/ML Anti-pattern: Hoarding Data for Undefined Models

"We might fine-tune later" sounds strategic, yet usually lacks a **specific task, measurable hypothesis, lawful conditions, provider controls, dataset necessity, training/evaluation boundaries, and retention**.

### 14.1. Questions Before Building a Corpus

1. Which problem does the model solve, and what is the **success metric**?
2. Can we start with **synthetic data, aggregate features, or a curated minimal subset**?
3. Are raw identifiers, unstructured support notes, or exact geolocation required?
4. Must raw prompts/completions be stored, or do metrics/labels suffice?
5. Will data be shared with **providers, trainers, evaluators, annotators, or subprocessors**?
6. Could combining data with another corpus cause re-identification?
7. Upon subject correction/restriction/deletion, which copies must be updated?
8. When the experiment ends or fails, how are data and artifacts disposed of?
9. Who approves the new purpose and verifies training restrictions?
10. What evidence shows the actual model/tool/provider receives only approved fields?

### 14.2. Prompt Minimization Differs From Output Filtering

If an assistant only needs order status, the tool should pass **status + masked reference + authorized scope**, rather than passing full addresses/support tickets and instructing the model "don't leak PII." Prompt input is already **data sharing/processing** before outputs are checked.

### 14.3. Embeddings Are Not Automatically Anonymous

Vectors, embeddings, and chunks may carry metadata or allow retrieval of near-original content. Inventory and lifecycle must link to **source data lineage, tool permissions, and delete/reindex policies**.

### 14.4. Time-Bound Experiments and Continuation Decisions

An experiment may be approved to use a minimal dataset within a specific window. If it misses its quality threshold, do not automatically promote storage into a permanent lake. To expand it, issue a **new purpose/scope decision** rather than relying on the old approval.

## 15. SaaS/Third-Party Anti-pattern: Syncing All Data to Partners

An integration partner needing only delivery status whose connector transmits the full `CustomerEntity` causes the **data recipient to hold unneeded data**; the source organization also loses the ability to retract distributed copies.

### 15.1. Recipient-Specific Contract

| Attribute | What to Confirm |
| --- | --- |
| `recipientRef`/account | Exact vendor project and tenant |
| `purposeRef` | Sufficiently specific purpose |
| `allowedFields` | Minimal fields and nested paths |
| `deniedCategories` | Contact, free text, secrets, exact location... |
| `rowScope` | Assigned cases/shipments |
| `operation` | Read/status sync/export/correction... |
| `classification` | Sensitive tags/handling conditions |
| `onwardProcessorRefs` | Vendors/subprocessors and transfer rules |
| `retentionPolicyRef` | Usage/retention cycle and disposition |
| `contractVersion` | Scope per approved contract |
| `evidenceRefs` | Actual payload/sink, ACL, vendor status |
| `offboarding` | Credential revocation, copies and exports review |

### 15.2. "The Vendor Signed a DPA" Does Not Legitimize Every Field

A contract establishes usage and protection obligations, yet deciding **what is necessary** still requires per-purpose mapping. When a payload sends wrong data, a signed contract does not make bytes already sent to the recipient disappear.

### 15.3. ACK Differs From Processed

An HTTP 202 from a vendor for a delete command may only mean the task was accepted. Never report **all external copies deleted** while vendor archives, backups, or onward transfers remain UNKNOWN.

### 15.4. Offboarding Must Inspect Historical Data

Revoking API keys and removing integrations stops new access, yet does not retract downloaded CSVs/files or provider historical copies. Maintain **per-recipient data disposition and evidence limits**, not merely a dashboard showing "Disconnected."

## 16. Event/CDC Anti-pattern: Keeping Full Before/After Images Forever

CDC, event sourcing, and audit histories have legitimate purposes, yet a pipeline sending **full before/after images of every entity** to all topics and consumers can retain PII beyond need.

### 16.1. Aspects to Review

- **Event body:** Which fields do subscribers need vs. producer debugging?
- **Key/header:** Were emails, phones, or access tokens placed there for routing convenience?
- **Retention/compaction:** Does policy match purpose and subscriber semantics?
- **Retry/DLQ:** How long are raw original messages and exception stacks kept?
- **Mirrors:** Are replication regions/accounts approved?
- **Consumer inventory:** Are legacy teams/services still reading raw topics?
- **Deletion/correction:** Are current decisions replayed/rebuilt properly?
- **Data quality:** Could mapping errors reintroduce old contacts into read models?

### 16.2. Minimal Status Event

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "partnerShipmentRef": "SYN-PARTNER-SHIPMENT-041",
  "status": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "schemaVersion": "STATUS-V2"
}
~~~

A status event does not automatically need phone numbers, addresses, proof images, or full customer profiles. If another consumer genuinely needs contact details for an **assigned delivery purpose**, build a separate flow/permission rather than sending raw entities to all subscribers.

### 16.3. Immutable History May Be Retained, but Use Must Be Restricted

Do not arbitrarily mutate immutable logs if an event log serves legitimate audit/financial integrity. However, **read models and consumer outputs** must obey current decisions; scoped historical retention differs from re-emitting raw data for analytics.

### 16.4. Replays Resurrecting Deleted Data

A topic retaining old updates can overwrite contact fields after a tombstone. Tests require an **authoritative lifecycle decision ledger, version ordering, idempotent per-target handling, and restore/replay gates**—never conclude data is gone based solely on a delete ACK.

## 17. Backups and Replicas: Why "Keep Forever" Is Not a Recovery Strategy

Backups serve **resilience**, and sometimes records must be preserved by rule. Yet when backups lack scope, owners, access controls, versions, retention, or restore gates, they become a data store with no clear lifecycle.

### 17.1. Four Common Mistakes

1. **Duplicate snapshots without inventory:** local, cross-region, object exports, and vendor archives holding the same data.
2. **Unbound retention:** old snapshots only grow over time; unclear which exceptions are active.
3. **Unreconciled restores:** restoring old contacts, consent flags, or deleted states from before a request was executed.
4. **Overbroad backup access:** DR environments or infrastructure roles able to read data out of purpose.

### 17.2. Per-Copy Decision Design

| Backup Attribute | Question |
| --- | --- |
| `snapshotRef`/`sourceVersion` | Which data version did the copy originate from? |
| `destinationRegion`/account | Where does it reside and is it approved? |
| `dataCategory`/label | Does classification match the source? |
| `keyRef`/`decryptPermission` | Who can decrypt it? |
| `retentionPolicyRef` | What triggers copy expiration? |
| `holdRef` | Is there a legitimate preservation hold? |
| `owner`/custodian | Who decides and who operates? |
| `restoreGateRef` | Are current decisions applied before serving? |
| `verificationRefs` | Restore drills and effective access probes? |
| `downstreamCopies` | Are other exports/replicas inventoried? |

### 17.3. Do Not Equate Snapshot Deletion With Every Deletion Request

In some architectures, a single field cannot be selectively erased from an immutable backup immediately. That requires an **approved policy, access isolation, a retention/disposition plan, and post-restore reconciliation**, rather than assuming indefinite retention is automatically valid.

### 17.4. Illustrative Restore Gate

~~~mermaid
flowchart TD
    A[Restore approved snapshot] --> B[Load current authoritative lifecycle decisions]
    B --> C[Reapply correction/deletion/restriction]
    C --> D[Rebuild read models and check ACL]
    D --> E[Test effective serving and exports]
    E --> F{All required checks pass?}
    F -->|Yes| G[Reopen scoped traffic]
    F -->|No| H[Isolate and escalate]
~~~

**RESTORE_COMPLETED** is only a technical backup state. **PRIVACY_RECONCILED** must be proven separately.

## 18. Access Control: Excess Retention Turns Into Overprivilege Risk

An organization may collect data for a valid purpose, **retain it past that purpose**, and leave old teams/roles with access. Combining excess retention with broad IAM increases out-of-purpose access risk.

### 18.1. Common Failure Paths

| Situation | Anti-pattern | Alternative Control |
| --- | --- | --- |
| Support agent has full DB read | "In case support needs it" | Case-assignment ABAC + minimal view |
| BI service account reads contacts | "For future reports" | Aggregation view/column grants |
| Former courier retains contact cache | "Might reassign this order" | Revoke/invalidate after assignment |
| Non-expiring vendor OAuth grant | "Avoid reconfiguring" | Scoped token/expiry/review |
| Shared export folder | "Easy for every team to grab" | Authorized sharing workflow and cleanup |
| Admin SQL query returns full rows | "Quick debugging" | Bounded read approval, restricted evidence |
| AI tool reads all tickets | "Help assistant answer better" | Tool/tenant/case scoping |
| Legacy API returns full entity | "Don't break old clients" | Versioned minimal contract/migration |

### 18.2. Role-Based Alone Is Not Enough

A user with the Support role still needs **case/tenant/resource purpose** to read a specific contact. Never use an "internal" role to justify holding and accessing every record.

### 18.3. Revocation Is a Behavioral Test

An admin API returning "revoke success" does not prove **tokens, download links, caches, or read replicas** have stopped serving data. Test effective denied requests with the old principal, including after restore.

### 18.4. Data Minimization Shrinks the Blast Radius

If an analytics warehouse never ingests contacts, an analytics credential compromise cannot leak contacts through that warehouse. This is the advantage of **not storing in the first place**, distinct from encrypting/storing and defending continuously.

## 19. Data Subject Requests: Hoarding Complicates Correction, Erasure, and Access

Data subject requests (where rights apply) can include **access, correction, erasure, restriction of processing, objection, consent withdrawal, or data portability**. Just-in-case data makes it hard to locate **all sources and copies** and separate valid retention from unneeded data.

### 19.1. Example Deletion Request After Delivery Ends

~~~text
Subject A requests scoped deletion
  account contact DB       eligible / to be decided
  completed shipment       check purpose and retention rule
  proof of delivery        check evidence/retention obligation
  support ticket           mixed-data and access review
  search/OCR index         derived-copy disposition
  analytics exports        assess purpose and copies
  Kafka/DLQ                replay/retention guard
  courier SaaS             processor notification/evidence
  backup snapshots         restore reconciliation and expiry
~~~

This cannot be handled with `DELETE FROM users` followed by returning "all personal data erased."

### 19.2. Separating Statuses

| State | Meaning |
| --- | --- |
| REQUEST_RECEIVED | Request logged |
| IDENTITY_VERIFIED | Requester/authority verified per policy |
| APPLICABILITY_REVIEWED | Rights, exceptions, and data scope assessed |
| APPROVED_FOR_TARGET | Action approved for the target |
| ACTION_DISPATCHED | Worker/vendor received the task |
| APPLIED_REPORTED | System reported processing |
| VERIFIED_FOR_TARGET | Effective evidence at the target |
| APPROVED_EXCEPTION | Approved basis to retain/restrict |
| PENDING/UNKNOWN | Insufficient evidence |
| RESPONSE_DELIVERED | Response channel verified for proper scope |

### 19.3. Never Use "Litigation" as Blanket Retention

A hold for specific transaction records does not authorize keeping **marketing profiles, raw APM logs, and test datasets** for the same individual. Enforce **scoped holds**, isolation, and reviews. Never guess statutory durations or conditions.

### 19.4. Access Requests and Responses Also Carry Risk

When over-retaining data, an ACCESS/PORTABILITY export built from `SELECT *` can leak **other people's data or internal notes**. Test requester/tenant/field scope and secure delivery rather than dumping everything stored in the system.

## 20. Preservation Holds, Legal Obligations, and Justified Exceptions

The "keep just in case" anti-pattern differs from data that **must or may be preserved within limits** under applicable rules. A sound system prevents both **improper deletion** and **using holds as an excuse for excess retention**.

### 20.1. Sample Decision Record

~~~yaml
retentionDecision:
  decisionRef: SYN-RET-DECISION-041
  assetRef: SYN-DELIVERY-INVOICE
  dataCategoryRef: business_transaction_record
  subjectScopeRef: SYN-CASE-A
  purposeRef: approved_evidence_preservation
  policyRef: AUTHORIZED-RECORDS-RETENTION-V4
  decisionState: REVIEWED_PRESERVE_SCOPED
  allowedOperations:
    - PRESERVE
    - RESTRICTED_AUTHORIZED_REVIEW
  deniedOperations:
    - MARKETING_EXPORT
    - GENERAL_AI_TRAINING
  ownerRef: FINANCE-DATA-OWNER
  requiredReviewRef: RECORDS-LEGAL-REVIEW
  endEventRef: APPROVED_POLICY_TRIGGER
  nextReviewTriggerRef: HOLD_RELEASE_OR_POLICY_CHANGE
  evidenceRef: SYN-EVIDENCE-041
~~~

This is an **illustrative policy model**, not a claim that this invoice must be kept under a specific law. Values do not configure any real GRC product.

### 20.2. Mandatory Considerations

- **Legal/contract applicability** and approval by authorized roles.
- Accurate asset/record/field scope; do not hold all data of a subject.
- Distinguish **preserving bytes** from **serving/processing/sharing bytes**.
- ACLs, encryption, privacy, and purpose restrictions for evidence vaults.
- Hold expiry/review events and post-release triggers.
- Whether copies/backups/vendors require separate holds.
- How to give a truthful response to a data subject without disclosing protected evidence.
- Evidence that targets **outside the hold** were deleted or restricted.

### 20.3. Never Accept Exceptions Merely Because a Team Fears Deletion

A retention decision must be a **reasoned approval**, not a comment saying "risky to delete" without scope, owner, or review. When information is insufficient, temporarily **quarantine/restrict pending decision** per risk policy rather than silently leaving general access open.

### 20.4. Setting a Review Trigger Does Not Mean Auto-Destruction

Recordkeeping obligations may not map to a simple TTL; deletion must consider applicable rules, lawful holds, and system constraints. A review trigger is a **decision checkpoint**, not automatic authorization for an unguarded scheduled delete.

## 21. When Deleting Data Can Cause Harm: Avoiding the Opposite Anti-pattern

Another extreme reaction is "data minimization = delete as fast as possible," causing lost evidence, reconciliation errors, service outages, or deleting someone else's data. Lessons on just-in-case retention must stand alongside **integrity and availability**.

### 21.1. Risks of Blind Deletion

| Hasty Action | Consequence | Safety Rail |
| --- | --- | --- |
| Delete entire customer row | Cascades and drops related orders/invoices | Referential review and scoped plan |
| Wipe all event history | Breaks audit/order reconciliation | Purpose/retention policy |
| Delete by matching email | Deletes another person/tenant | Verified subject binding |
| Hard-delete backups ignoring DR | Destroys recovery capability | Approved recovery plan |
| Delete active delivery address | Courier cannot complete job | Purpose/status-aware lifecycle |
| Ignore preservation hold | Destroys validly held evidence | Hold check |
| Delete shared document | Destroys others' data | Mixed-data/field decision |
| Purge logs ignoring incident | Destroys needed forensic evidence | Security/records authority |
| Write masked value back to source | Corrupts business data | Separate redaction vs. correction |
| Delete all pseudonyms | Breaks identity mapping/evidence | Scoped subject/copy lineage |

### 21.2. Sound Decision Workflow

1. Identify asset/subject/tenant/field.
2. Determine purpose/obligation and current policy.
3. Assign approver/exception reviewer.
4. Check whether the record is in an active workflow.
5. Inspect the data graph and dependent systems.
6. Select **delete, minimize, restrict, controlled archive, anonymize, aggregate, or preserve** per objective.
7. Design idempotent operations and backup/rollback guards.
8. Test synthetically before rollout, canary, and monitor.
9. Verify per-target outcomes.
10. Store minimal evidence and residual UNKNOWNs.

### 21.3. Separate Data Preservation From Excess Data

An invoice may still need retention while a full customer profile marketing copy must be deleted; an operational message may be needed during delivery hours while an offline cache must be invalidated once the assignment ends. Design **purpose-scoped dispositions**, not one global lifetime across all use cases.

## 22. Process to Classify What Is "Needed," "Reducible," and "Excess"

A data minimization review can group data, yet final decisions must follow **rules, approved business purposes, and evidence**.

### 22.1. Decision Matrix

| Proposed Status | Preliminary Criteria | Action |
| --- | --- | --- |
| `ACTIVE_NECESSARY` | Clear purpose/owner and field genuinely needed | Maintain with controls and review |
| `MINIMIZABLE` | Purpose can use subset/coarse/aggregate | Update contract, migrate consumers |
| `RESTRICTED_PRESERVE` | Approved preservation/hold | Isolate, narrow operations, review |
| `EXPERIMENT_SCOPE` | Approved hypothesis/data subset/expiry | Ephemeral restricted experiment |
| `DUPLICATE_COPY` | Copy with no remaining legitimate function | Dispose/reconcile after dependency review |
| `UNUSED_UNJUSTIFIED` | No valid purpose identified | Escalate/dispose under approved process |
| `UNKNOWN_DEPENDENCY` | Insufficient lineage/owner/evidence | Quarantine/review; do not auto-delete or allow |
| `ACTIVE_EXCEPTION` | Scoped, approved, time-bound risk acceptance | Monitor and fix underlying gap |
| `POLICY_CONFLICT` | Rules/owners disagree | Escalate; preserve only authorized minimum |

### 22.2. Avoid Confusing Unused With Unnecessary

An immutable proof record may be read rarely yet remain required under an approved decision. Conversely, an SDK currently "using" raw location does not prove exact location is necessary. Reviews must combine **usage, purpose, contractual/legal requirements, access, and desired output**.

### 22.3. Counterfactual Testing

For a candidate field, try omitting it from a **synthetic staging pipeline** and observe which feature or SLO actually fails. If the dashboard stays unchanged when `phone` is omitted, that supports reduction; if the courier flow fails without an active address, keeping it within active assignment scope may be necessary.

### 22.4. Do Not Equate Anonymization With Masking

UI masking usually only hides display; pseudonymization remains linkable; anonymization requires a contextual re-identification assessment. Never transition data to "no retention needed" or "out of subject rights" merely because a field was hashed.

## 23. Designing Controls to Prevent Excess Retention at the Source

The strongest mitigation is **never collecting, emitting, or copying excess data**. Deleting after sending data to multiple processors is a corrective control with many limitations.

### 23.1. Layered Controls

~~~mermaid
flowchart TD
    A[Business purpose and owner decision] --> B[Field/row/precision contract]
    B --> C[Client SDK/form minimization]
    C --> D[API strict DTO validation]
    D --> E[Minimal DB query and storage]
    E --> F[Recipient-specific event/export projection]
    F --> G[Authorized vendor/BI/AI sinks]
    H[Safe logs and no raw payloads] --> C
    H --> D
    H --> E
    I[Retention and subject lifecycle] --> E
    I --> F
    I --> G
    J[Tests, evidence, drift detection] --> B
    J --> F
    J --> G
~~~

### 23.2. Block Excess Fields at the Right Boundary

An API contract may **reject unknown sensitive fields** or ignore them under approved semantics. Yet a gateway that rejects a request **after logging the raw body** has already stored excess data. Test intermediaries upstream of validation.

### 23.3. Minimization With Backwards Compatibility

Legacy clients may consume full entities. Moving to smaller DTOs requires **consumer inventory, staged API versioning, deprecation schedules, canaries, contract tests, and safe rollbacks**. Never keep full entities forever simply because change is hard.

### 23.4. Technical Controls Do Not Equal Business Approval

A technical DTO allowlist must rest on an **approved purpose/field decision**, not a developer guessing that a phone number "probably isn't needed." When business needs evolve, redesign contracts and re-test.

## 24. Historical Data Cleanup Plan Without Business Disruption

For accumulated data, remediation takes more than a SQL `DELETE`; there may be **replicas, legacy consumers, retention holds, schema constraints, vendors, and data subjects**.

### 24.1. Phased Roadmap

| Phase | Actions | Acceptance Gate |
| --- | --- | --- |
| 1. Discover | Inventory fields, copies, recipients, owners | Known-scope graph + unknowns |
| 2. Decide | Purpose, retention, obligations, holds | Approved per-category decisions |
| 3. Stop new excess | DTO/SDK/egress/log changes | Test sinks receive no excess fields |
| 4. Consumer migration | Update queries, schemas, contracts | Known consumers no longer depend on field |
| 5. Protect backlog | Restrict access/quarantine | Wrong-purpose queries denied |
| 6. Dispose eligible source | Bounded idempotent job | Target effect verified |
| 7. Propagate | Search/BI/cache/vendor/retry | Per-target results |
| 8. Reconcile backup/restore | Decision-aware recovery gates | Restored read models obey policy |
| 9. Audit | Minimal decision/evidence metadata | No raw PII in reports |
| 10. Monitor | Detect new collection/copy drift | Alert owner, regression tests |

### 24.2. Prioritize "Stopping the Inflow" Before "Draining the Reservoir"

If a producer keeps streaming phone numbers into a data lake, nightly cleanup jobs only erase symptoms while data still passes through providers. Halt new excess collection/sharing before backlog cleanup whenever business and risk conditions allow.

### 24.3. Migrating Dependent Consumers

A field no longer valid for BI yet read by an existing report may need an **alternate derived feature, approved aggregate, schema migration, and backfill**. Dependencies do not justify permanently approving a raw field, nor should you delete blindly.

### 24.4. Evidence and Rollback

Record `decisionRef`, `targetRef`, expected count/band, operation version, `idempotencyRef`, outcome, and `evidenceRef`. A code rollback can re-enable SDK autocapture; a DB rollback can restore old values. Test **safe rollback/reconciliation** rather than assuming every deletion can be undone.

## 25. Data Owner Accountability: Who May Authorize Keeping More?

Minimization must not be an arbitrary choice by a developer or DBA. A **business data owner** must establish purpose and necessity with **privacy/legal/security** per policy; **data stewards** maintain inventory and **technical custodians** execute controls.

### 25.1. Workflow for Approving a "Keep More" Request

1. **Request purpose:** What is the exact use case or obligation?
2. **Inventory/source:** Where does the data currently live and what copies exist?
3. **Alternatives:** Can aggregates, coarsened values, on-demand fetches, or synthetic data work?
4. **Minimum scope:** Fields/rows/subjects/precision/frequency/retention/recipients.
5. **Applicable restrictions:** Classification, consent/basis, contracts, holds, and access.
6. **Approval authority:** Owner and reviewers per domain/risk charter.
7. **Implementation contract:** SDK/API/DB/event/BI/vendor fields and versions.
8. **Verification:** Actual bytes, permissions, consumer and copy evidence.
9. **Review triggers:** Feature sunset, purpose end, data subject request, new vendor/SDK.
10. **Closure:** Disposed/restricted or legitimate preservation with evidence.

### 25.2. Illustrative Decision Record

~~~json
{
  "decisionRef": "SYN-DATA-NECESSITY-041",
  "assetRef": "SHIPMENT-STATUS-DATASET",
  "purposeRef": "shipment_status_sync",
  "requestType": "KEEP_OR_COLLECT_DATA",
  "proposedFieldCategories": ["shipment_status", "personal_contact"],
  "approvedFieldSetRef": "STATUS-ONLY-V2",
  "excludedFieldCategories": [
    "personal_contact", "precise_location", "free_text"
  ],
  "recipientRef": "SYN-STATUS-PARTNER",
  "ownerRoleRef": "LOGISTICS-DATA-OWNER",
  "decisionState": "APPROVED_WITH_EXCLUSIONS",
  "retentionPolicyRef": "STATUS-EVENT-LIFECYCLE",
  "reviewTriggers": ["NEW_FIELD", "NEW_RECIPIENT", "PURPOSE_END"],
  "verificationState": "PENDING"
}
~~~

This is illustrative data, not a legal decision or real approval. `APPROVED_WITH_EXCLUSIONS` does not prove runtime actually omitted those fields.

### 25.3. RACI Does Not Replace Effectiveness Testing

The owner is **Accountable** for data purpose, engineers are **Responsible** for DTOs/queries, security/privacy review rules, and QA verifiers confirm **what the consumer actually receives**. A signed ticket does not prove the pipeline is minimized.

### 25.4. When There Is No Owner

An unknown owner or purpose requires **REVIEW/ESCALATION**, not auto-approving ingestion because a feature is about to launch. Apply temporary restricted handling per risk policy to preserve integrity while clarifying ownership.

## 26. Policy-as-Code: Requiring Data to Prove "Why Keep It"

The following pseudo-YAML defines **minimization/retention decision points**, not native syntax for Spring Security, cloud DLP, or any specific framework.

~~~yaml
policy_id: avoid_just_in_case_retention
version: 4
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unspecified_purpose: deny_new_collection
  unclassified_field: restrict_pending_review
  unapproved_field: reject_at_boundary
  unknown_recipient: deny_new_egress
  client_supplied_tenant_as_authority: forbidden
  no_retention_decision: needs_owner_review
  raw_personal_data_in_telemetry: forbidden
  unverified_copy_disposition: partial_or_unknown
  expired_experiment_scope: stop_and_review
  processor_ack_as_erasure_proof: forbidden

approved_purposes:
  - purpose_ref: shipment_status_sync
    asset_ref: SHIPMENT-STATUS-EVENT
    data_owner_ref: LOGISTICS-DATA-OWNER
    recipient_ref: SYN-STATUS-PARTNER
    allowed_fields:
      - partnerShipmentRef
      - status
      - occurredAt
    denied_categories:
      - personal_contact
      - precise_location
      - free_text
      - identity_document
    row_scope_ref: ASSIGNED_SHIPMENTS
    retention_policy_ref: APPROVED-STATUS-LIFECYCLE
    purpose_end_event_ref: INTEGRATION_RETIREMENT_OR_POLICY_CHANGE
    verify_with:
      - CONTRACT_SCHEMA_TEST
      - CROSS_TENANT_AUTH_TEST
      - INDEPENDENT_SINK_PAYLOAD_TEST

  - purpose_ref: delivery_quality_analytics
    asset_ref: DELIVERY-ANALYTICS-VIEW
    data_owner_ref: ANALYTICS-DATA-OWNER
    recipient_ref: SYN-ANALYTICS
    allowed_fields:
      - regionZone
      - statusCategory
      - timeBucket
      - aggregateOrderCount
    denied_categories:
      - personal_contact
      - raw_customer_id
      - precise_location
      - unrestricted_free_text
    aggregation_risk_review: required
    retention_policy_ref: APPROVED-ANALYTICS-LIFECYCLE
    verify_with:
      - DB_ROLE_COLUMN_DENIAL
      - AGGREGATE_OUTPUT_TEST
      - RECIPIENT_SCOPE_TEST

  - purpose_ref: protected_transaction_evidence
    asset_ref: SYN-INVOICE-DOCUMENT
    data_owner_ref: FINANCE-DATA-OWNER
    retention_policy_ref: RECORDS-AUTHORITY-APPROVED
    allow_operations:
      - PRESERVE
      - AUTHORIZED_EVIDENCE_REVIEW
    deny_operations:
      - GENERAL_MARKETING_EXPORT
      - DEFAULT_AI_TRAINING
    require_approved_hold_context: true
    verify_with:
      - RESTRICTED_EVIDENCE_ACCESS
      - HOLD_SCOPE_REVIEW

governance:
  require_purpose_to_field_mapping: true
  require_data_owner_approval: true
  require_recipient_specific_contract: true
  require_per_target_disposition_evidence: true
  require_restore_current_decision_gate: true
  review_on:
    - NEW_FIELD
    - NEW_PURPOSE
    - VENDOR_OR_PROCESSOR_CHANGE
    - SDK_OR_API_CHANGE
    - RETENTION_HOLD_CHANGE
    - DATA_SUBJECT_REQUEST
    - BACKUP_RESTORE
    - INCIDENT
~~~

### 26.1. Missing Purpose Does Not Mean Delete Everything Immediately

Default deny for **new collection/egress** is a safe policy stance. For **existing stored data** missing metadata, review source dependencies and holds and restrict temporarily if needed; do not run bulk hard deletes.

### 26.2. Policies Must Be Enforced Across Boundaries

If YAML allows only three fields while the producer still serializes the full `OrderEntity`, that is an **enforcement FAIL**. Test DTOs, network payloads, access roles, Kafka keys/headers, logs, and replicas.

### 26.3. `PolicyRef` Does Not Confirm Legal Obligations

`RECORDS-AUTHORITY-APPROVED` is a fictional reference. Durations and legal bases must be verified by owners and competent authorities, never inferred from field names or course examples.

### 26.4. Policy Changes Take Effect by Version

Workers processing old events or restoring snapshots must check the **current authoritative decision**, not rely forever on the version embedded in old payloads. Test replay/rollback to block data resurrection.

## 27. Java 17/Spring Boot: Do Not Serialize Full Entities "For Convenience"

Illustrative scenario: an application has `OrderEntity` containing phone, address, and notes; a partner status API only needs three fields. The design must **query only the required fields and construct an immutable DTO**, rather than returning the entity and asking the client to drop fields.

### 27.1. Anti-pattern Example

~~~java
// Illustrative anti-pattern: do not deploy in real systems.
@GetMapping("/partner/shipments/{id}")
public OrderEntity getOrderForStatusPartner(
        @PathVariable String id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

This omits both **tenant/resource authorization** and **field projection**. Whenever a property is added to `OrderEntity`, the serializer may emit it without any controller change. This design **should not be used**.

### 27.2. Purpose-Scoped DTO

~~~java
import java.time.Instant;

public record PartnerShipmentStatus(
        String partnerShipmentRef,
        String status,
        Instant occurredAt) {}
~~~

Creating a DTO **does not provide authorization on its own**; current identity/assignment and resource scope must be verified before fetching data.

### 27.3. Domain Ports With Explicit Authorization

~~~java
import java.time.Instant;
import java.util.Optional;

record AuthorizedPartnerContext(
        String partnerRef,
        String tenantRef,
        String purposeRef,
        String assignmentRef) {}

record StatusRecord(
        String partnerShipmentRef,
        String status,
        Instant occurredAt) {}

interface PartnerContextVerifier {
    AuthorizedPartnerContext requireAuthorized(
            String authenticatedPartnerRef,
            String shipmentRef);
}

interface ShipmentStatusQuery {
    Optional<StatusRecord> findApprovedStatus(
            AuthorizedPartnerContext context,
            String shipmentRef);
}

public final class PartnerStatusService {
    private final PartnerContextVerifier verifier;
    private final ShipmentStatusQuery query;

    public PartnerStatusService(
            PartnerContextVerifier verifier,
            ShipmentStatusQuery query) {
        this.verifier = verifier;
        this.query = query;
    }

    public PartnerShipmentStatus statusForPartner(
            String authenticatedPartnerRef,
            String shipmentRef) {
        AuthorizedPartnerContext context =
            verifier.requireAuthorized(
                authenticatedPartnerRef, shipmentRef);

        StatusRecord record = query
            .findApprovedStatus(context, shipmentRef)
            .orElseThrow(() -> new IllegalArgumentException(
                "NOT_FOUND_OR_NOT_AUTHORIZED"));

        return new PartnerShipmentStatus(
            record.partnerShipmentRef(),
            record.status(),
            record.occurredAt());
    }
}
~~~

This is a Java 17 skeleton for a **domain boundary**, not a complete implementation. `requireAuthorized` must validate trusted principal, tenant, resource, purpose, assignment, and policy; the repository must query with least-privilege roles and projected fields.

### 27.4. Mistake of Serializing an Entity to JSON Then Stripping Fields

If a service serializes the full entity into `byte[]` first, raw data has already entered memory, logs, or tracing hooks. A stronger approach **projects only required fields at the DB and builds a minimal DTO**, then serializes. Place controls upstream of sensitive boundaries.

### 27.5. Field Omission Differs From Masking

If a contract specifies **do not send `recipientPhone`**, omit the field; do not add a masked `recipientPhone` field when the field itself is unneeded. Masking fits UI actors permitted partial visibility, not expanding purposes.

## 28. PostgreSQL: Detecting Columns and Copies Without a Clear Purpose

SQL can help **surface candidates**, yet cannot alone conclude a field is no longer needed; check owners, obligations, lineage, consumers, holds, and rules. The PostgreSQL examples below use sandbox metadata schemas.

### 28.1. Minimal Decision Catalog

~~~sql
CREATE TABLE data_purpose_field_decision (
    decision_ref       TEXT PRIMARY KEY,
    asset_ref          TEXT NOT NULL,
    field_path         TEXT NOT NULL,
    purpose_ref        TEXT NOT NULL,
    approved_action    TEXT NOT NULL,
    data_owner_ref     TEXT NOT NULL,
    policy_version     TEXT NOT NULL,
    decision_state     TEXT NOT NULL,
    effective_at       TIMESTAMPTZ NOT NULL,
    next_review_at     TIMESTAMPTZ,
    CHECK (approved_action IN (
        'COLLECT', 'USE', 'SHARE', 'PRESERVE', 'DISPOSE', 'RESTRICT'
    ))
);

CREATE TABLE data_copy_inventory (
    copy_ref           TEXT PRIMARY KEY,
    source_asset_ref   TEXT NOT NULL,
    target_asset_ref   TEXT NOT NULL,
    target_kind        TEXT NOT NULL,
    purpose_ref        TEXT,
    custodian_ref      TEXT,
    retention_policy_ref TEXT,
    inventory_state    TEXT NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL
);

CREATE TABLE data_disposition_evidence (
    evidence_ref       TEXT PRIMARY KEY,
    decision_ref       TEXT NOT NULL,
    copy_ref           TEXT NOT NULL,
    outcome_state      TEXT NOT NULL,
    method_ref         TEXT NOT NULL,
    observed_at        TIMESTAMPTZ NOT NULL,
    limitation_ref     TEXT
);
~~~

This schema stores **reference metadata**, not raw contacts or ID documents. References can still be linkable and require ACLs, audits, retention, and trusted writers. Foreign keys and version controls must be added in real deployments.

### 28.2. Finding Copies Missing Purpose or Owner

~~~sql
SELECT copy_ref, source_asset_ref, target_asset_ref,
       target_kind, inventory_state
FROM data_copy_inventory
WHERE purpose_ref IS NULL
   OR custodian_ref IS NULL
   OR retention_policy_ref IS NULL
   OR inventory_state IN ('UNKNOWN', 'REVIEW_REQUIRED')
ORDER BY target_kind, copy_ref;
~~~

This query surfaces **candidates needing review**, without assuming every listed copy violates policy. A backup may inherit retention from its parent asset, or a derived cache may be stewarded by another domain owner; accurate metadata mapping is required.

### 28.3. Field Decisions Due for Review

~~~sql
SELECT decision_ref, asset_ref, field_path,
       purpose_ref, approved_action, data_owner_ref
FROM data_purpose_field_decision
WHERE decision_state IN ('REVIEW_REQUIRED', 'UNJUSTIFIED')
   OR (
     next_review_at IS NOT NULL
     AND next_review_at < CURRENT_TIMESTAMP
   )
ORDER BY asset_ref, field_path;
~~~

An old field decision encountering new usage requires review. `ACTIVE` does not prove current purpose alignment or runtime enforcement.

### 28.4. Checking SQL Text Does Not Prove Minimization

Searching for `SELECT *` misses stored procedures, views, and ORMs. Test **actual columns/rows returned to the reporting principal**, while verifying trusted tenant context and per-purpose permissions.

### 28.5. Do Not Use `DELETE FROM` as Arbitrary Remediation

Never delete customers solely by `last_seen` date. You need an **applicable retention decision, active workflow guards, verified subject/tenant binding, hold checks, and per-target evidence**. SQL supports discovery and design, not bypassing approval.

## 29. JUnit: Testing Minimal DTOs and Tenant Scoping

Unit tests should prove **outputs contain only approved fields** and **unauthorized requesters are denied**. Yet unit tests alone do not verify serializers, database roles, logs, or vendor sinks.

### 29.1. JUnit Jupiter With Section 27 Domain Types

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.Arrays;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class PartnerStatusServiceTest {

    @Test
    void approvedPartnerGetsOnlyThreeStatusFields() {
        PartnerContextVerifier verifier = (partner, shipment) ->
            new AuthorizedPartnerContext(
                partner, "SYN-TENANT-A",
                "shipment_status_sync", "SYN-ASSIGNMENT-A");

        ShipmentStatusQuery query = (context, shipment) ->
            Optional.of(new StatusRecord(
                "SYN-PARTNER-041", "DELIVERED",
                Instant.parse("2026-11-30T09:00:00Z")));

        var service = new PartnerStatusService(verifier, query);
        var result = service.statusForPartner(
            "SYN-PARTNER-A", "SYN-SHIPMENT-A-041");

        assertEquals("DELIVERED", result.status());
        var names = Arrays.stream(
            PartnerShipmentStatus.class.getRecordComponents()
        ).map(component -> component.getName())
         .collect(Collectors.toSet());

        assertEquals(Set.of(
            "partnerShipmentRef", "status", "occurredAt"), names);
        assertFalse(names.contains("recipientPhone"));
        assertFalse(names.contains("deliveryAddress"));
    }

    @Test
    void otherTenantRequestIsRejectedBeforeQuery() {
        PartnerContextVerifier verifier = (partner, shipment) -> {
            if ("SYN-SHIPMENT-B-041".equals(shipment)) {
                throw new SecurityException("NOT_AUTHORIZED");
            }
            return new AuthorizedPartnerContext(
                partner, "SYN-TENANT-A",
                "shipment_status_sync", "SYN-ASSIGNMENT-A");
        };

        ShipmentStatusQuery neverCallQuery = (context, shipment) -> {
            fail("Unauthorized query must not run");
            return Optional.empty();
        };

        var service = new PartnerStatusService(
            verifier, neverCallQuery);

        assertThrows(SecurityException.class, () ->
            service.statusForPartner(
                "SYN-PARTNER-A", "SYN-SHIPMENT-B-041"));
    }

    @Test
    void noApprovedStatusDoesNotReturnFullEntity() {
        PartnerContextVerifier verifier = (partner, shipment) ->
            new AuthorizedPartnerContext(
                partner, "SYN-TENANT-A",
                "shipment_status_sync", "SYN-ASSIGNMENT-A");
        ShipmentStatusQuery query = (context, shipment) ->
            Optional.empty();

        var service = new PartnerStatusService(verifier, query);
        var ex = assertThrows(
            IllegalArgumentException.class, () ->
                service.statusForPartner(
                    "SYN-PARTNER-A", "SYN-MISSING"));
        assertEquals("NOT_FOUND_OR_NOT_AUTHORIZED",
                     ex.getMessage());
    }
}
~~~

### 29.2. Limitations of These Tests

The verifier and query here are **test doubles**. Unit tests can pass while a production connector reads the wrong tenant, a JSON serializer adds extra fields, or APM logs raw requests. Integration tests with **trusted auth sources, actual DB projections, network test sinks, and telemetry scans** are required.

### 29.3. Regression When Schema Adds a Field

If a developer adds `recipientPhone` to the DTO, the field-set test fails. Simultaneously, CI must verify **compiled schemas, actual HTTP bytes, and Kafka event payloads**, as data may leave through another boundary bypassing this DTO.

### 29.4. Balancing Positive and Negative Tests

Excessive strictness denies all operations and causes outages; excessive laxity causes leaks. Test both that **an authorized courier receives minimum contact for an active assignment** and that **status analytics/partners cannot read contacts**, per approved policy.

## 30. Integration/E2E: Proving "Not Collected, Not Retained, Not Shared"

Minimization testing must observe **actual behavior at every boundary** rather than trusting config files or method names.

### 30.1. Test Harness With Synthetic Data

~~~yaml
fixtureSetRef: SYN-JUST-IN-CASE-RETENTION-V3
realProductionDataUsed: false

tenants:
  - tenantRef: SYN-A
    accountRef: SYN-ACCOUNT-A
    localOrderRef: "041"
    contactMarker: SYN-CONTACT-A
  - tenantRef: SYN-B
    accountRef: SYN-ACCOUNT-B
    localOrderRef: "041"
    contactMarker: SYN-CONTACT-B

testTargets:
  - SOURCE-DB
  - STATUS-API
  - EVENT-TOPIC
  - CDC-RAW-LANE
  - LOG-APM-SINK
  - BI-AGGREGATION
  - PARTNER-TEST-HTTP-SINK
  - SEARCH-OCR
  - VENDOR-SANDBOX
  - BACKUP-RESTORE-ISOLATED

controls:
  liveRecipients: forbidden
  realCredentials: forbidden
  ephemeralTestFiles: required
  preserveRawTestOutputsByDefault: false
~~~

Fixtures share the same `localOrderRef` across tenants to catch queries missing a tenant predicate. Marker names are wholly fictional. Never transmit to live email/SMS/partner endpoints.

### 30.2. Test Levels and Oracles

| Level | What It Can Prove | What It Cannot Prove Alone |
| --- | --- | --- |
| Unit DTO | Desired field types/set | Runtime egress bytes |
| SQL integration | Query/projection and role results | APM/logger copies |
| HTTP integration | Request/response serialization | Kafka/SDK/vendor |
| SDK network capture | Actual event body/destination | Vendor historical retention |
| Broker replay test | Lifecycle/version guards | Search index updated if unprobed |
| DLP test sink | Detection/blocking on one channel | Every channel/format |
| Vendor sandbox | Connector behavior in test | Production subprocessor copies |
| Restore drill | Reconciliation on test snapshot | Every snapshot/region |
| Governance review | Approved reasons/rights | Enforcement PASS |

### 30.3. "Not Observed" Only Means Something When Scope Is Adequate

If a tester sees no phone in the API response, the phone may still be in request logs. If the BI view omits raw contacts, the bronze lake may still store them. E2E testing must cover **known sources/targets, interception points, derivatives, supported formats, and versions**, reporting UNKNOWN for unverified areas.

### 30.4. Minimum Evidence

Record `caseRef`, input marker category, allowed/denied fields, `boundaryRef`, `testVersion`, observed outcome, `evidenceRef`, and timestamp. Never attach full raw payloads or credentials to tickets; use a restricted synthetic test sink when byte-level comparison is needed.

## 31. Metrics and Signals That Data Is Over-Retained

A minimization program needs metrics showing **why data exists**, rather than measuring success by how many terabytes of disk are used.

### 31.1. Key Metrics

| Metric | Purpose | Caveat |
| --- | --- | --- |
| Assets with clear purpose/owner | Governance coverage | Unknown assets distort denominator |
| Fields without purpose approval | Prioritized review backlog | Does not auto-imply deletion |
| Data copies lacking retention policy | Lifecycle coverage gap | Some metadata may be inherited |
| Unused/rarely used fields in window | Review candidates | Legitimate infrequent use exists |
| Unclassified new schema fields | Change-control risk | Classifiers have false negatives |
| External recipients per sensitive dataset | Sharing exposure | Distinguish active vs. retired |
| Raw log findings | Excess telemetry | Limited scanner coverage |
| SDK autocapture destinations | Collection scope drift | Remote config can change |
| Expired experiments retaining copies | Cleanup debt | Approved exceptions may exist |
| Overdue retention exceptions | Governance debt | A hold may remain valid |
| Deletion targets pending/unknown | Lifecycle debt | Independent proof may be unavailable |
| Subject correction replay failures | Integrity/resurrection risk | Test scope is not exhaustive |
| Storage by category/age/purpose | Cost/risk insight | Never infer legal retention |
| Aggregate vs. raw analytics ratio | Minimization direction | Small-cell aggregates carry risk |
| Evidence freshness/coverage | Confidence in results | Old PASS version becomes stale |
| Reintroduced removed fields post-deploy | Regression detection | CI schema coverage may be incomplete |

### 31.2. Avoid Metrics That Only Incentivize Deletion

If the KPI is "delete the most rows," teams may erase records required to be kept. Measure the **share of purposeless data reviewed and properly dispositioned**, the **share of newly introduced fields approved before release**, and the **number of paths with effective minimization**.

### 31.3. Dashboards Must Surface Blind Spots

A headline of 95% known asset coverage hides **shadow SaaS, unscanned PDFs, and historical backups**. Pair every claim with **inventory confidence, unsupported format counts, unknown recipient counts, and evidence age**.

### 31.4. Metrics Must Not Become a PII Store

Never use `customerEmail`, phone, `exactGPS`, or real `orderRef` as high-cardinality metric labels. Use `purposeRef`, `assetCategory`, `riskBand`, `outcome`, `serviceVersion`, and aggregated counts; keep exception investigations separately access-controlled.

## 32. Pitfalls in Measurement, Assumptions, and Proof of Remediation

The just-in-case retention anti-pattern often exhibits **weak evidence paired with strong claims**. Common testing and governance mistakes include:

### 32.1. "Zero Access = No Need"

A transaction record may be valid even if accessed only a few times a year. Low access frequency is merely a **candidate signal** requiring coordination with the records/retention owner.

### 32.2. "A Query Reads It = Valid Purpose"

An analyst script running `SELECT contact` daily does not prove raw contact data is needed for the report. Verify **approved purpose and feasible minimal alternatives**.

### 32.3. "Encrypted = Safe to Keep Forever"

Encryption is an important safeguard, yet excess data still creates **key management, privileged access, decrypt-endpoint leaks, and subject-rights overhead**. KMS cannot retract plaintext copies already downloaded.

### 32.4. "Masked UI = Data Deleted"

Masked display or SQL views only restrict visibility at one layer. Backends, sources, BI, and backups may still hold raw values. Mapping must treat **masked, restricted, omitted, anonymized, and disposed** as distinct states.

### 32.5. "Soft Deleted = No Retention Risk"

A row with `deleted_at` set can still be read by internal queries, CDC, or exports; queries need proper predicates, and **underlying retention** still must be decided.

### 32.6. "Vendor ACK = All Copies Erased"

An API ACK may only mean acceptance. Require per-target evidence distinguishing **provider primary data, onward processors, backups, and limitations**.

### 32.7. "No Scanner Alerts = No Personal Data"

Scanners have false negatives, unsupported formats, and blind paths. An encrypted unscannable file is UNKNOWN/UNSCANNABLE, not CLEAN.

### 32.8. "Delete Source Now, Backup Restore Doesn't Matter"

If restore fails to reapply current decisions before serving, old data returns to APIs and indexes. Design restore gates and test them on synthetic snapshots.

### 32.9. "Anyone Can Keep Data for Compliance"

Compliance obligations have **scope, authority, duration, and purpose**—never a blanket right to keep all raw fields forever. Bind `retentionPolicyRef`, `holdRef`, and reviewers to context.

### 32.10. "We Have a Data Lake, So Let AI Use It"

Model training and evaluation are separate processing purposes requiring dedicated assessment. Ingestion approval does not cover **AI providers, model logs, RAG tools, or derived embeddings**.

### 32.11. "Data Is Anonymous Because We Hashed `customerId`"

Hashes and tokenization can be linkable via dictionaries, mapping vaults, or joins. Perform a re-identification risk assessment before treating data as unrelated to a subject.

### 32.12. "Staging PASS Means Production PASS"

SDK remote config, vendor accounts, IAM roles, and schemas can differ from staging. Record **environment, version, time window, sampled paths, and evidence freshness**. Never reuse PASS indefinitely.

## 33. Governance Workflow: Challenging a "Keep Just to Be Safe" Proposal

When a team proposes keeping more fields or keeping them longer, the challenge process should **support good design** rather than relying on gut yes/no answers. Valid outcomes include **minimize, restrict, justified preserve, defer, approve a bounded experiment, or reject**.

### 33.1. Sample Review Dialogue

**Proposal:** "Store full `deliveryNote` and exact GPS history in the data lake because we may analyze route optimization in the future."

**Owner questions:**
- Which concrete output or routing decision has been confirmed?
- Is full free text needed, or do **`zone`, `timeBucket`, and `routeDeviationBand`** suffice?
- Can **synthetic or aggregate data** validate the idea?
- Does the model/BI consumer need subject-level history?
- Which recipients/providers will receive the data?
- Is a **bounded pilot** needed, and what are its exit criteria?
- For what purpose was the data originally collected/stored?
- If the pilot fails, how will source and derived copies be cleaned up?

**Sample decision:** Reject raw bulk export; approve a **synthetic pilot and aggregate route metrics** with a defined output, re-identification testing, and re-review if the business later proposes a raw scope.

### 33.2. Accountability Model

| Role | Responsibility |
| --- | --- |
| Business data owner | Approve necessity/purpose and boundaries |
| Product owner | Substantiate use case, metrics, and dependencies |
| Data steward | Inventory, source lineage, classification, and review |
| Data engineer | Projection, storage, cleanup, and migrations |
| Security | Least privilege, egress, incidents, encryption, and logs |
| Privacy/legal/records | Applicable rights, contracts, retention/hold decisions |
| Vendor/processor manager | Recipient/onward use/data lifecycle evidence |
| QA/assurance | Synthetic tests, effective access/egress checks |
| SRE/DR | Backups, restore reconciliation, operational risk |

This table is an **illustrative RACI**, not a rigid legal role assignment for every organization. Mandatory approvals must follow organizational charters and applicable rules.

### 33.3. Approval Is Not Proof of Implementation

An owner may approve status-only fields while the Kafka producer still emits raw contacts. The state must remain **APPROVED_NOT_VERIFIED** or **ENFORCEMENT_FAILED**, never marked COMPLIANT simply because a ticket was Approved.

### 33.4. Bind Approvals to Versions

If an SDK, DTO, vendor region, schema, or purpose changes, prior approvals may no longer hold. Mappings require **`decisionRef` + `policyVersion` + `implementationVersion` + `recipientRef` + end/review triggers**.

## 34. Failure Injection: When Excess Data Cleanup Meets Distributed Systems

Data cleanup often fails not from bad SQL, but because **a target fails, events replay out of order, batches overlap, or undiscovered dependencies exist**. Job failures must neither destroy valid data nor falsely report cleanup complete.

### 34.1. Failure Matrix

| Failure Mode | Required Handling |
| --- | --- |
| Worker timeout after DB commit | Idempotent retry, state readback |
| Duplicate Kafka delete event | No harmful duplicate actions |
| Correction V4 arrives after deletion V5 | No data resurrection |
| Search reindex runs from stale source | Current lifecycle guard |
| Vendor returns HTTP 202 for DELETE without callback | `PENDING_EXTERNAL`, escalation |
| Provider says record deleted but backups unknown | Evidence limitation |
| Retention job encounters new hold | Re-evaluate before destructive action |
| Hold released while job paused | Plan/version re-evaluation |
| DB migration breaks legacy client | Staged contract release |
| Old snapshot restored | Reapply current decisions before serving |
| S3 versioned object retains old raw data | Version/lifecycle inventory |
| Log processor logged body before redaction | Remediate raw log copies |
| Analytics exports already downloaded | Recipient/copy disposition review |
| CI synthetic file left uncleaned | Test artifact lifecycle |
| SDK rollback re-enables autocapture | Rollback guard and new tests |
| Owner approval expires mid-job | Stop/review sensitive new egress |
| Resource spans multiple subjects | Mixed-data protection |
| Two tenants share local order ID | Trusted tenant binding |

### 34.2. Distinct Statuses

**REQUESTED** means the task was created; **APPLIED_REPORTED** means the worker/provider reported an effect; **VERIFIED_FOR_TARGET** means effective evidence exists; **EXCEPTION_APPROVED** means retained under scoped policy; **UNKNOWN** means insufficient visibility. A dashboard `DONE` must never conflate all of these.

### 34.3. Never Undo Decisions With Rollbacks

If proper cleanup deleted a raw phone number, a feature deploy rollback must not restore it from backup to "bring back the feature" without current policy review. Compensation must follow **authorized purpose, evidence, and data lifecycle**, not re-creating excess copies.

### 34.4. Delayed Events in Offline Clients

Mobile clients can queue events containing stale data and flush them after a user changes consent/purpose or data is restricted. Test current decisions at the **sending boundary and downstream ingestion**, rather than trusting event timestamps or client state as authority.

## 35. Roadmap to Replace the Anti-pattern With a Lower-Data Architecture

A mature organization cannot refactor all legacy tables into minimal DTOs overnight. A roadmap should reduce exposure **layer by layer**, prioritized by risk, impact, and dependencies.

### 35.1. Wave 0 — Immediately Protect High-Risk Surfaces

- Stop logging raw bearer tokens, secrets, and contacts in broad telemetry.
- Review public object shares, bulk exports, and vendor egress.
- Restrict access to raw data lakes; audit effective privileges.
- Halt new unapproved SDK autocapture and new raw fields.
- Never run large deletes before owner/hold/source reviews.
- Establish incident/exception workflows where real data is impacted.

### 35.2. Wave 1 — Scope Future Collection

- Purpose catalog, owner assignments, field contracts.
- Strict DTO projections and consumer/schema registries.
- Access/tenant resource policies tied to current assignments.
- Recipient-specific outputs and non-live test sinks.
- Automated schema/SDK/egress drift gates.
- Safe telemetry and synthetic negative tests.

### 35.3. Wave 2 — Reduce and Disposition Accumulated Data

- Identify **unused/unjustified candidates** via inventory and usage metrics.
- Review retention/holds and legal/contractual conditions.
- Migrate dependent BI/analytics/reports to minimal views.
- Execute scoped, idempotent delete/restrict/archive actions.
- Propagate across caches, search, OCR, events, SaaS, and backup mechanisms.
- Verify per-target states and store minimal evidence.

### 35.4. Wave 3 — Continuous Assurance

- Change-event ownership reviews when schemas/SDKs/vendors change.
- Periodic retention and exception reviews per policy risk.
- Reconciliation after DR restores, CDC reprocessing, and major migrations.
- CI/CD testing of field/row/recipient contracts and wrong-tenant cases.
- Dashboards displaying coverage confidence and UNKNOWN targets.
- Incident learnings feeding back into contracts and owner decisions.

### 35.5. Prioritization Criteria

Prioritize data with **high sensitivity, many recipients/copies, broad access, missing purpose, live external egress, high ingestion rate, and weak evidence**. Never use risk scores to bypass mandatory obligations or improperly delete records.

### 35.6. Technical Reduction Must Be Measured by Outcomes

A code change removing a field is insufficient if another publisher still sends it, the warehouse holds historical copies, or a vendor keeps serving old data. Every wave needs **actual field/copy outcomes** and rollback/restore test cases.

## 36. Incident Playbook: When "Saved Just in Case" Data Leaks or Is Misused

An incident can originate from **long-hoarded data**, even if current code no longer uses it—such as a compromised APM account exposing raw request bodies, a former partner retaining export files, or an AI tool reading archived support cases.

### 36.1. Triage and Containment Sequence

1. **Record `findingRef`:** detection point, asset scope, category, and time window.
2. **Classify reality:** synthetic failure, suspected event, or verified exposure.
3. **Identify owners and authority:** business, security incident lead, privacy/legal/records.
4. **Contain new flows:** block new egress, disable raw logging/SDK capture, revoke grants.
5. **Preserve required evidence with ACLs:** never dump raw samples into shared chats/tickets.
6. **Inventory historical copies:** DB, logs, SIEM, CDC, DLQ, BI, SaaS, backups, local exports.
7. **Evaluate purpose/legal/contract:** what is validly retained vs. excess.
8. **Separate fixing new flows from historical disposition**.
9. **Assess downstream recipients/subprocessors:** actual bytes, contractual handling.
10. **Select remediation:** delete/restrict/rotate/rekey/quarantine as appropriate.
11. **Verify effectiveness:** synthetic egress, role denies, restored snapshots, query results.
12. **Communicate honestly:** separate APPLIED, VERIFIED, EXCEPTION, UNKNOWN.
13. **Assess notification duties per applicable rules:** never invent thresholds or deadlines.
14. **Root cause:** why did purpose/retention/lineage reviews miss it?
15. **Prevent recurrence:** DTO/SDK policies, owner reviews, CI tests, monitoring.
16. **Close by scope:** close only items with sufficient evidence; keep owners/next actions on the rest.

### 36.2. Metadata-Only Finding Sample

~~~json
{
  "findingRef": "SYN-EXCESS-DATA-041",
  "assetRef": "STATUS-API-LOGS",
  "dataCategory": "personal_contact",
  "failureStage": "OVER_COLLECTION_AND_RETENTION",
  "causeCode": "FULL_REQUEST_BODY_LOGGING",
  "observedEffect": "SYNTHETIC_MARKER_FOUND_IN_APM_SINK",
  "classificationPolicyVersion": "CLASS-V4",
  "implementationVersion": "APP-V3",
  "businessOwnerRef": "LOGISTICS-DATA-OWNER",
  "remediationOwnerRef": "OBSERVABILITY-PLATFORM",
  "evidenceRef": "SYN-RESTRICTED-EVIDENCE-041",
  "outcomeState": "REMEDIATION_REQUIRED"
}
~~~

This example uses a synthetic marker; never store raw phones, tokens, full requests, or passport scans inside finding records.

### 36.3. Incident Closure Does Not Mean Every Copy Disappeared

An APM hotfix can halt new collection while **historical vendor log archives** remain under review or lack proof. Report **future collection fixed; old copies pending/unknown** instead of claiming "fully resolved."

### 36.4. Lessons Learned Target Organizational Root Causes

If the root cause is **missing data owners, missing field-purpose contracts, signing DPAs without checking payloads, or missing restore gates**, fix those processes directly. Adding regex redaction while keeping full entities everywhere only patches one layer while the anti-pattern persists.

## 37. Case Study: Delivery Platform Keeping Data "For Future AI"

### 37.1. Hypothetical Context

A **multi-tenant delivery platform** runs a Spring Boot backend, courier mobile app, Kafka, PostgreSQL, object storage, BI warehouse, APM, and customer support SaaS. After a year of operation, the product team proposes **Status Intelligence** to report on-time delivery rates and optimize dispatch.

~~~text
Customer and Shipment source DB
  -> Customer status REST API
  -> Courier mobile app + SDK
  -> Full OrderEntity Kafka events
  -> Raw CDC into BI lake
  -> Partner status webhook
  -> Proof PDF / OCR / search
  -> AI/RAG support assistant
  -> APM/security telemetry
  -> CRM SaaS and backup/DR
~~~

The integration team initially chose to send the **full `OrderEntity`** to the data lake and vendor, reasoning **"keep everything so we can do machine learning later."** The object includes `recipientPhone`, `fullDeliveryAddress`, `exactGPS`, `deliveryNote`, `proofDocumentRef`, and many fields unused by the dashboard.

### 37.2. Synthetic Inventory

| Asset/field | Current State | Risk/Necessity |
| --- | --- | --- |
| `Shipment.status` | Needed for delivery and reporting | Keep scoped |
| `statusUpdatedAt` | Needed, yet analytics only needs `timeBucket` | Coarsen for BI |
| `orderRef` | Needed at operational source | Partner alias/aggregate in BI |
| `recipientPhone` | Needed for assigned courier case | Not for status partner/BI |
| `deliveryAddress` | Needed for active delivery | Not for analytics/raw history by default |
| `exactGPS` | Collected every few seconds | Assess purpose, precision, and frequency |
| `deliveryNote` | Free-text in logs/Kafka | High sensitivity/overcollection risk |
| Proof PDF | Generated OCR text and vector chunks | Separate evidence/derived lifecycle |
| Crash logs | Raw request/response bodies | Immediate logging review |
| Support SaaS | Syncs whole customer profile | Recipient contract gap |
| Backups | Multi-environment snapshots | Restore/retention/hold review |
| Test database | Old prod clone | Replace with synthetic and clean up |

Not every "at-risk" column should be deleted immediately. Each field/copy must undergo purpose/retention/hold and technical dependency review.

### 37.3. Proving the Dashboard Only Needs Aggregates

The required output is:

~~~json
{
  "regionZone": "SYN-ZONE-03",
  "timeBucket": "SYN-WEEK-48",
  "statusCategory": "DELIVERED",
  "aggregateOrderCount": 120
}
~~~

This data is wholly fictional. Engineers inspect user stories and BI queries: the dashboard displays neither `recipientPhone`, `deliveryNote`, nor `exactGPS`. The data owner mandates migrating from **raw CDC full entities** to a **purpose-specific aggregate view**, paired with small-cell/linkability review and access controls.

### 37.4. Field–Purpose Decisions

| Field | Assigned Courier | Customer Status | BI Dashboard | Status Partner |
| --- | --- | --- | --- | --- |
| `status` | Keep for task | Include allowed | Aggregate | Include |
| `occurredAt` | Keep | Include if needed | Bucket | Include |
| `partnerShipmentRef` | Keep | Scoped reference | Omit raw | Include |
| `recipientPhone` | Conditionally keep | Omit | Omit | Omit |
| `fullAddress` | Conditionally keep | Omit | Omit | Omit |
| `exactGPS` | Only approved operational purpose | Omit | Coarsen/not collect | Omit |
| `deliveryNote` | Only case/task | Omit | Omit | Omit |
| `proofDocument` | Approved evidence access | Separate permission | Omit | Omit |

**Conditionally keep** is not an automatic permission. It requires current actor/resource assignment, scope, valid purpose, and lifecycle.

### 37.5. Engineering Plan

1. **Stop expanding the data lake:** halt new full-entity exports once a safe migration path exists.
2. **Create `PartnerShipmentStatus` DTO** and Spring Boot service authorization by assignment.
3. **Move BI to an aggregate view**, denying raw contact columns to the reporting principal.
4. **Update Kafka status events** to drop contacts, locations, and free text from keys, headers, and bodies.
5. **Disable/limit SDK autocapture**, auditing offline queues and crash reporting.
6. **Switch APM logging** to category/`errorCode`/`traceRef` without storing raw bodies/tokens.
7. **Review support SaaS fields**, partner/subprocessor retention, and downloaded exports.
8. **Isolate the document/evidence vault** by permissions and review OCR/search/vector copy lineage.
9. **Finalize retention/hold decisions** per asset/category and applicable policy.
10. **Clean backlog in waves** using canaries and idempotent operations.
11. **Reconcile backup/restore gates** with current data subject decisions.
12. **Build a regression suite** so future schema/SDK changes do not regress.
13. **Report PARTIAL/UNKNOWN** where vendor archives/backup targets lack independent proof.

### 37.6. Remediation Diagram

~~~mermaid
flowchart TD
    A[Discover full entity collection paths] --> B[Business purpose and owner review]
    B --> C[Minimal field and aggregate contracts]
    C --> D[Block new unnecessary data egress]
    D --> E[Migrate producers, consumers and SDK]
    E --> F[Review holds and retention for backlog]
    F --> G[Dispose/restrict eligible source and copies]
    G --> H[Verify DB, BI, logs, SaaS, search and backup]
    H --> I{Coverage complete for decided scope?}
    I -->|Yes| J[Report verified scope and monitor]
    I -->|No| K[Partial/unknown with owner and next actions]
    K --> H
~~~

### 37.7. Surprise #1: Partner Still Holds Raw CSV

The new API no longer exposes phone numbers, yet a vendor already downloaded a full CSV from a legacy export. Revoking the API token does not erase downloaded copies. The vendor-management owner needs **contractual follow-up, disposition/retention evidence, and limits**—never claim a hotfix retracted all copies.

### 37.8. Surprise #2: Backup Restore Resurrects Old Phone

The source DB cleaned up a contact field; a DR restore from a pre-cleanup snapshot followed by a search index rebuild put the old phone back into queries. The release gate must **load current decisions, reconcile/delete/restrict affected records, and test authorized serving** before reopening traffic.

### 37.9. Surprise #3: "Aggregate" Data Still Identifies a Person

A zone/`timeBucket` with a single shipment can let a report identify an individual when combined with external sources. Owners need **aggregation inference-risk reviews and appropriate suppression/thresholds/coarsening** rather than assuming every aggregate is anonymous.

### 37.10. Fictional Acceptance Results

~~~text
STATUS_PARTNER_FIELD_SET:            VERIFIED
STATUS_PARTNER_TENANT_SCOPE:         VERIFIED
BI_AGGREGATE_VIEW:                  VERIFIED
BI_BASE_CONTACT_ROLE_DENY:          VERIFIED
NEW_MOBILE_AUTOCAPTURE_BLOCK:       VERIFIED
APP_REQUEST_BODY_LOGGING:           VERIFIED
KAFKA_V1_BACKLOG_DISPOSITION:       PARTIAL
SUPPORT_SAAS_HISTORICAL_COPIES:     ACK_ONLY
BACKUP_RESTORE_RECONCILIATION:       PENDING
LEGACY_CSV_EXPORT_COPIES:           UNKNOWN

OVERALL: PARTIAL
~~~

Even though new collection was cut substantially, overall remains PARTIAL while historical copies lack sufficient evidence. These are **simulated results**, not an evaluation of any real enterprise.

### 37.11. Discussion Questions

1. Why is data useful to a courier not automatically useful or lawful for BI?
2. If the dashboard does not use phone numbers, why must we still examine whether the operational source needs them?
3. How should a rarely accessed field under a valid hold be handled?
4. If product asks for continuous `exactGPS` "for future route optimization," what necessity questions must be answered?
5. Why do Kafka keys/headers and DLQs belong in the data inventory?
6. Does masking phone numbers in the UI remove raw phones from BI?
7. If a vendor returns HTTP 202 for deletion, what remains unproven?
8. Which decision sources must a restore gate load?
9. If an AI prompt filters outputs yet still receives the full customer profile, where does the anti-pattern lie?
10. When a data owner leaves mid-cleanup, which decisions and authorities must transfer?
11. Why is a production snapshot not automatically usable as a QA fixture?
12. What might a DLP scanner reporting zero findings be missing?
13. Why do tests need two tenants sharing the same local `orderRef`?
14. If omitting `deliveryNote` breaks the courier workflow, does that mean keeping the raw note for every vendor?
15. Which metrics indicate excess hoarding is actually declining?
16. Which targets require evidence before concluding "all data has been deleted"?

## 38. End-to-End Test Matrix for the "Just-in-Case Retention" Anti-pattern

| Case | Expectation |
| --- | --- |
| New field without `purposeRef` | Review/reject collection |
| Field has purpose but no owner | Ownership review |
| Product says "for AI later" with no task | Needs purpose/experiment decision |
| Field unread during window | Review candidate, not auto-delete |
| Field read by code with unclear purpose | Still review |
| Data serving active delivery | Do not delete before workflow check |
| Invoice under scoped approved hold | Preserve under restricted operations |
| Invoice hold applied to marketing data | Hold scope FAIL |
| Retention config lacks trigger | Review, not indefinite default |
| Backup lacks retention/owner | Inventory and risk finding |
| Backup restore brings back old consent flag | Restore/replay guard FAIL |
| Browser SDK autocaptures contact | New excess collection FAIL |
| Mobile SDK rollback re-enables capture | Regression FAIL |
| Mobile offline queue sends old event post-withdrawal | Current purpose guard |
| API accepts unknown sensitive nested field | Reject/controlled omission per policy |
| API returns full `CustomerEntity` | Field scope FAIL |
| Status API adds `recipientPhone` on schema change | Contract regression FAIL |
| Status-only partner receives `deliveryNote` | Egress minimization FAIL |
| Gateway blocks yet test sink receives contact | Actual enforcement FAIL |
| Users A and B share local `orderRef` | No cross-tenant data leak |
| Client self-sets B's `tenantRef` | Trusted binding/deny |
| Courier no longer assigned still reads contact | Effective access revoke FAIL |
| Support agent views unassigned case | ABAC deny |
| Reporting DB role runs `SELECT` on raw phone | Column scope FAIL |
| BI uses only zone counts | Minimum output test |
| BI small-cell aggregate linkable | Inference review |
| Data lake CDC copies all contact columns | Purpose/consumer review |
| Kafka key contains phone | Event contract FAIL |
| Kafka DLQ stores full old payload | Copy/retention finding |
| Kafka replay V1 resurrects deleted field | Lifecycle guard FAIL |
| Application log contains raw body | Safe telemetry FAIL |
| APM records `Authorization` header | Credential leak FAIL |
| DLP alert contains matched phone | Evidence minimization FAIL |
| Zero DLP alerts while scanner offline | Coverage UNKNOWN |
| PDF visible black box leaves phone in text layer | Redaction FAIL |
| OCR/search copy remains after source delete | Target disposition incomplete |
| Vector index holds linkable chunks | Derived copy lifecycle review |
| AI tool reads unrelated tenant profile | Tool authorization FAIL |
| AI prompt contains contact though output hides it | Input minimization FAIL |
| Provider prompt logging uninventoried | Recipient/copy gap |
| Vendor DPA signed yet payload is full profile | Recipient purpose FAIL |
| SaaS connector changes account/region | Sharing review |
| Vendor backup only ACKed | Not VERIFIED |
| Vendor offboarded while old CSV sits at partner | Copy disposition unresolved |
| CI uses prod clone for routine tests | Synthetic policy FAIL |
| CI artifact contains raw token | Test artifact cleanup FAIL |
| Test SMTP sends to real inbox | Sandbox egress FAIL |
| Soft-deleted rows still `SELECT`ed by BI | Serving restriction FAIL |
| Field `DROP`ped while backup/raw lake retains it | Data graph remediation pending |
| Cleanup runs as new hold is placed | Re-evaluate decision |
| Wrong subject deleted due to duplicate email | Identity precision FAIL |
| DELETE worker retries after timeout | Idempotent outcome |
| Correction V4 arrives after DELETE V5 | No old value resurrection |
| Reviewer approves field without applicability basis check | Governance gate |
| Approval exists yet runtime serializes extra fields | Enforcement FAIL |
| Retention exception lacks scope/review trigger | Exception governance FAIL |
| Unknown consumer missing from graph | Coverage UNKNOWN |
| Data inventory says 100% while new vendor omitted | Denominator drift finding |
| Test PASS from old SDK V2 on production V3 | Stale evidence |
| DSR response claims all deleted while vendor pending | Truthful response FAIL |
| Cleanup job succeeds while cache still serves data | Effective test FAIL |
| Encryption enabled yet data overshared | Minimization still FAIL |
| Masked UI while downloaded CSV is raw | Export boundary FAIL |
| Data source cleaned, restore unreconciled | Overall PARTIAL |
| Subject withdraws request, pending ops still run | Policy-defined cancellation/review |
| Data history needs legit forensic preservation | Scoped retention, not blind delete |
| Experiment ends while evaluation corpus remains | Expiry/cleanup finding |

### 38.1. Given–When–Then: Analytics Receives No Raw Contact

~~~text
Given:
  - A and B are two synthetic tenants
  - Both have localOrderRef "041"
  - Analytics purpose requires status counts by zone
When:
  - Source event and BI export pipelines run
Then:
  - Contact markers SYN-CONTACT-A/B absent at analytics sink
  - Reporting role cannot SELECT raw phone columns
  - Cross-tenant raw join is not permitted
  - Schema version and evidence scope recorded
~~~

### 38.2. Given–When–Then: Valid Preservation Without Misuse

~~~text
Given:
  - An invoice record has an approved scoped hold
  - A separate marketing contact has no approved hold
When:
  - Purpose-end cleanup runs
Then:
  - Invoice is preserved with restricted evidence access
  - Marketing contact is disposed if decision approves
  - Analytics/AI do not receive preserved invoice raw fields
  - Hold review and exception evidence stay recorded
~~~

### 38.3. Given–When–Then: Vendor ACK Is Not Erasure

~~~text
Given:
  - Data source deletion is verified
  - Vendor returns HTTP 202 for a delete request
  - Backup and subprocessor status are unknown
When:
  - Lifecycle status is aggregated
Then:
  - Vendor state is ACK_ONLY or PENDING
  - Overall state is PARTIAL / UNKNOWN
  - No universal deletion claim is emitted
  - Owner and next verification step are assigned
~~~

### 38.4. Given–When–Then: Restore Does Not Resurrect

~~~text
Given:
  - Current lifecycle ledger forbids serving old contact
  - An old synthetic backup still contains that field
When:
  - Disaster recovery restores the snapshot in isolation
Then:
  - Current decisions apply before serving
  - Unauthorized API/BI read of old contact is denied
  - Copy/lifecycle evidence records actual scope and gaps
~~~

## 39. Practical Checklist to Prevent "Just-in-Case" Retention

- **Purpose:** Is there a specific use case/output/obligation confirmed by an owner?
- **Applicability:** Were legal/privacy/contract conditions evaluated where needed?
- **Necessity:** Does each field have a rationale and lower-data alternatives check?
- **Fields:** Do DTOs/APIs/events avoid serializing entire entities?
- **Rows:** Do queries enforce tenant/assignment/case scopes?
- **Precision:** Can zone/coarse data replace exact GPS/addresses?
- **Frequency:** Do change-based events suffice instead of continuous collection?
- **Time window:** How much history is needed and anchored to which event?
- **Copies:** Database, cache, logs, Kafka, BI, search, AI, SaaS, backups?
- **Owner:** Accountable data owner, steward, custodian, and verifier?
- **Classification:** Are labels, derived content, and linkability reviewed?
- **Unknown:** Are unmapped fields, missing purposes, and unsupported scans handled?
- **Collection points:** Are SDKs/autocapture/forms/OCR/APM inventoried?
- **Consumer scope:** Do BI/AI/support/couriers each have separate approved purposes?
- **Recipients:** Are vendors/projects/subprocessors/regions identified?
- **Access:** Are role, record, purpose, operation, and revocation verified?
- **Masks:** Are omit vs. mask vs. redact vs. token vs. anonymize distinguished?
- **Retention:** Start/end events, `policyRef`, and review triggers?
- **Holds:** Does preservation scope avoid spilling onto unrelated data?
- **Data subject:** Are access/correction/delete/restrict flows mapped?
- **Telemetry:** No raw request bodies/tokens/phones in logs/alerts?
- **Messaging:** Do Kafka keys/headers/payloads, retry/DLQ, and CDC copies have controls?
- **AI:** Minimal prompt/tool context, embeddings, and provider logs?
- **Nonprod:** Synthetic fixtures, no production PII/live recipients?
- **Backup:** Retention, access, classification, and restore gates?
- **Migration:** Are consumers moved to minimal views/DTOs before cleanup?
- **Disposal:** Per-target operations, idempotency, rollback/replay guards?
- **Evidence:** Test actual bytes/roles/queries, not just Approved tickets?
- **Vendor:** Are ACK, applied, verified, and unknown copies separated?
- **KPI:** Unjustified fields, copies, exception age, coverage confidence?
- **Incident:** Containment, processor copies, legal/security reviews as needed?
- **Regression:** Do new fields/SDKs/vendors/schemas/AI tools trigger reviews and tests?
- **No overclaim:** Conclude only what evidence supports; state PARTIAL/UNKNOWN clearly.
- **Closure:** Retained data has reasons/conditions; disposed data has verified results.

## 40. Summary

**"Keeping data just in case"** is an anti-pattern because it turns uncertainty about future needs into **present-day data accumulation**. Overcollected data flows from forms and APIs into databases, logs, brokers, analytics, AI, test snapshots, SaaS, and backups; every copy multiplies classification, access control, security, retention, correction/deletion, recovery, and incident-response work.

The alternative is not deleting everything as fast as possible. A sound workflow is **define specific purpose and applicable conditions → prove field/row/precision/frequency/time/copy/recipient necessity → choose minimal processing → obtain authorized approval → enforce at source and boundaries → test actual effects → manage retention/holds → disposition historical data per target → verify and re-review on change**. Data needed for recordkeeping, evidence preservation, or recovery can be retained within a **justified scope**, with access/purpose restrictions and reviews—never retain all other copies simply because one copy must stay.

When unsure whether a field is still needed, the right answer is **inventory, dependency checking, and review**, not indefinite retention or blind deletion. When a source has been deleted yet a vendor only ACKed, a search index has not updated, or backups remain unreconciled, the truthful result may still be **PENDING, PARTIAL, or UNKNOWN**. The goal of data minimization is **keeping the right data, for the right purpose, for the right people, for the right duration, in the right place, with evidence**—rather than keeping everything in hopes it might one day be useful.
