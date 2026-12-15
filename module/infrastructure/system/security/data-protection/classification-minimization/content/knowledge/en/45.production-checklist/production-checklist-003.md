# Purpose Defined: Production Checklist Before Collecting, Processing, and Sharing Data

> **Chapter:** Production checklist  
> **Topic:** Purpose defined  
> **Module:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing data classification and minimization policies from inventorying and sensitivity labeling to defining usage purposes and sharing scope. Learners apply masking, collection restriction, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle.

## Learning Objectives

After this lesson, learners will be able to:

1. Evaluate the **“Purpose defined”** criterion as an **evidence-backed production release gate**, not merely a checkbox in a ticket.
2. Write purpose statements that are **specific, distinct, understandable, testable, and accountable** for each data processing activity.
3. Distinguish **purpose, business objective, legal basis/applicable conditions, consent, technical capability, use case, feature, and processing operation**.
4. Build a **purpose-to-asset/field/record/precision/frequency/recipient/retention matrix** and explain why other data must not be processed by default.
5. Identify the **source of authority for a purpose**, owner/steward/security/privacy/legal approvals, and states when approvals are missing or conflict arises.
6. Translate an approved purpose into **technical enforcement points** across frontend SDKs, Spring Boot APIs, SQL/DB, Kafka, BI/AI, exports, SaaS, and telemetry.
7. Define **release evidence** including contract version, actual emitted bytes, effective permission probes, synthetic negative tests, and target/copy coverage.
8. Distinguish having a **valid purpose at the source** from **reusing data for a new purpose or sharing with another recipient**; assess changes when schemas/SDKs/vendors change.
9. Link purpose to **classification, minimization, retention, restriction, data subject rights, deletion, backup/restore, and exceptions/holds**.
10. Practice **YAML policy-as-code, PostgreSQL catalog/decision ledger, Java 17 service authorization, JUnit tests, and end-to-end release checks**.
11. Propose **GO / CONDITIONAL / NO-GO** criteria, finding owners, policy-driven deadlines, and residual UNKNOWNs when verification data is lacking.
12. Apply a **multi-tenant delivery platform case study**, a production test matrix, and a release sign-off checklist.

## 1. What does “Purpose defined” mean before going to production?

**Purpose** is the specific objective for which an organization intends to use data in a processing activity. A credible purpose must answer **why the data is processed, to produce what outcome, for whom, in what context, and until when**, clearly enough for data owners, engineers, testers, and those responsible for applicable conditions to evaluate **data need, permitted operations, and boundaries**.

In the production checklist, confirming **“Purpose defined”** means verifying that:

- One or more purposes of the feature/data flow have been **clearly described and bound to a stable purposeRef/version**.
- The purpose has a **business owner**, with data scope and processing activities enumerated.
- **Usage/approval conditions under policy/law/contract** have been reviewed by the appropriate roles.
- Every field, dataset, derived data item, and recipient is **mapped against the purpose** rather than included out of convenience.
- **Data collection, query, access, export, sharing, retention, and lifecycle controls** enforce the right purpose at runtime.
- **Tests and evidence** exist to prove the claim within the release scope.
- Mechanisms exist to **prevent out-of-purpose use** and trigger review when the use case changes.

A documentation line saying **purpose=business_operation** or “to improve user experience” without knowing data categories/recipients/outputs usually **fails** the gate.

### 1.1. Why must purpose checks happen before release?

Once in production, excess data can spread into **databases, logs, APM, message queues, analytics, AI, SaaS, QA exports, and backups**. Blocking new overcollection at the source is far easier to control than recalling historical copies from multiple parties post-release.

### 1.2. “Purpose documented” differs from “purpose verified”

Having a description in a ticket is **DOCUMENTED**. Being evaluated by owners and reviewers is **APPROVED_FOR_SCOPE**. Having APIs/SDKs/databases enforce the restriction is **IMPLEMENTED**. Having tests and runtime evidence prove correctness in scope is **VERIFIED_FOR_RELEASE**. Do not collapse these four states into true.

### 1.3. A single release can have multiple purposes

A delivery application may process contact details to **deliver an active order**, status to **look up an order**, aggregates to **analyze late delivery rates**, and a separate record category to **preserve evidence under applicable policy**. Each purpose needs its own **scope and rules**; never treat “delivery operations” as a single super-purpose covering all data.

### 1.4. Do not assume identical laws, deadlines, or roles across all organizations

Processing purposes and permitted conditions must be confirmed according to **jurisdiction, organization role, effective laws/contracts/policies, and data category**. This document provides a **production engineering checklist**, and does not assert a specific legal basis, consent form, retention period, or deadline applicable to all systems.

## 2. Production gate acceptance criteria

Release reviewers need to see **traceable artifacts**, not merely someone stating “the purpose is clear”. The following table is a sample gate to tailor to the organization's risk policy.

| Check | Acceptance question | Expected evidence | If missing |
| --- | --- | --- | --- |
| P-01. Purpose identity | Is there a purposeRef and version? | Catalog entry/decisionRef | REVIEW |
| P-02. Specificity | Are output, actor, context, and limits clear? | Approved statement | NO-GO for new processing |
| P-03. Owner | Is there an owner deciding the purpose? | Current owner assignment | REVIEW/ESCALATE |
| P-04. Applicability | Were required rule/authority checks assessed? | Policy/legal/privacy reviewRef | NO-GO if mandatory dependency |
| P-05. Data necessity | Does every field/copy have a reason? | Field-purpose matrix | Do not collect unapproved fields |
| P-06. Scope | Tenant/subject/record/action/precision? | Data contract and negative tests | NO-GO if high risk |
| P-07. Recipients | Internal/external users, apps, vendors? | Recipient contract/data flow | Block unknown destinations |
| P-08. Source control | Do SDK/form/API collect only approved fields? | Actual emitted-payload tests | FAILED |
| P-09. Access | Are purpose/role/tenant controls effective? | ABAC/DB probes | FAILED |
| P-10. Derived flows | Are logs, events, search, BI/AI/copies mapped? | Lineage target list | PARTIAL/REVIEW |
| P-11. Retention | End event/retention/hold per purpose? | PolicyRef and disposal design | REVIEW/NO-GO per rule |
| P-12. Subject rights | Access/correct/restrict/delete impact? | Target plan and tests | REVIEW |
| P-13. Verification | Effective tests match version/scope? | CI/E2E evidence | NOT_VERIFIED |
| P-14. Monitoring | Drift alerts and owner review triggers exist? | Runtime monitoring plan | REVIEW |
| P-15. Change control | New purpose/field/vendor gated? | Schema/SDK/recipient checks | REVIEW |
| P-16. Release decision | GO/NO-GO has owner and limitations? | Signed metadata-only review | Do not auto-GO |

### 2.1. Not every row carries the same severity

Lacking a purpose for **sensitive data sent to a new vendor** may be NO-GO. Lacking a description for an internal aggregate metric may require review per policy. However, one must never **arbitrarily downgrade severity** to bypass mandatory requirements or approvals.

### 2.2. Never mark green without evidence

If the source API passed while mobile SDK egress or vendor retention has not been tested, the release state may be **PARTIAL/NOT_VERIFIED** and requires an authorized decision on **exposure, mitigation, and rollout scope**. Never treat “test ticket in backlog” as PASS evidence.

### 2.3. Separate design sign-off from operating sign-off

A data owner may approve purpose/field scope; engineering proves implementation; QA/security tests effectiveness; privacy/legal/records verify specialized conditions. A single name on a ticket does not replace every link in the chain.

## 3. Template for writing a sufficiently specific purpose statement

A statement usable for production deployment should describe the **processing action, data subject/object, business output, beneficiary, limits, and end condition**, rather than vague adjectives.

### 3.1. Suggested template

~~~text
Purpose:
  [Processing verb] [data category/object]
  to [demonstrable functional output/obligation]
  for [defined actor/subject/customer segment]
  within [transaction/relationship/feature context],
  with [minimum field/row/precision/time scope],
  by [authorized service/team/recipient].
End or review condition:
  [lifecycle event or policy reference].
Exclusions:
  [excluded purposes/recipients/operations].
Owner and rule applicability:
  [ownerRef, authority/policy decisionRef].
~~~

### 3.2. Weak vs. acceptable examples

| Vague purpose | More specific purpose |
| --- | --- |
| Improve experience | Return order status and ETA for a customer's authenticated order |
| Serve business operations | Sync delivered status to the partner assigned to manage the shipment |
| Perform analytics | Compute late-delivery rates by regionZone/timeBucket from approved aggregates |
| Prevent fraud | Evaluate a defined set of events/indicators for approved case review |
| Operational debugging | Record event type, errorCode, traceRef to diagnose status API errors |
| Optimize AI | Evaluate model on synthetic route scenarios to measure defined accuracy |
| Compliance retention | Preserve a defined group of transaction evidence under authorized retention policy/hold |

These are **sample purpose statements**, not confirmation of lawfulness in a real scenario. Must inspect applicability, categories, actual necessity, and relevant rights.

### 3.3. “Why” must map to “What”

If the purpose states “send order status”, yet the data contract allows **recipientPhone, paymentToken, and fullDeliveryNote**, the purpose does not justify all those fields. **Purpose-to-field** mapping and behavioral verification are required.

### 3.4. Criteria to split two purposes

Separate them when **output, actor/recipient, categories, applicable conditions, retention, or rights** differ materially. For example, **operational status lookup** and **marketing profiling** must not share a single purposeRef just because both read the Customer table.

## 4. Purpose is not legal basis, consent, or technical feature

A common production mistake is storing `purpose="consent"` or `purpose="legitimate_interest"` and considering the purpose described. Separate these concepts.

| Concept | Answers | Example |
| --- | --- | --- |
| Purpose | Why and to what end? | Provide order status to an authorized party |
| Business goal | Expected value | Reduce progress-related support inquiries |
| Processing activity | Action on data | Collect, store, query, export, aggregate |
| Legal basis/applicability | Legal condition possibly permitting processing | Confirmed by authorized authority |
| Consent/preference | A subject's mechanism/choice where applicable | Versioned status and scope |
| Technical feature | How software operates | Spring REST handler, Kafka consumer |
| Security control | How risk is reduced | ABAC, projection, KMS, DLP |
| Data owner decision | Who confirms purpose and necessity? | Domain-level decisionRef |
| Retention policy | Keep until when and why? | Approved trigger + exception |
| Disclosure notice | Information provided to subject per rule | Appropriate version/language/channel |

### 4.1. Having consent does not automatically grant all purposes

Consent to **receive a specific type of information** does not automatically authorize **AI training, advertising, continuous location tracking, or sharing with arbitrary providers**. Check **scope, granularity, validity, withdrawal/changes, and actual applicable rules**.

### 4.2. Having a specific purpose does not make it automatically lawful

A specific purpose is a necessary condition for review, yet **insufficient on its own** if policy/contract/law requires other conditions. The organization needs authorized roles to establish **applicability, allowed operations, restrictions, and notices**.

### 4.3. “Internal” role is not a purpose

An employee with the Support role may only be allowed to read data in **assigned cases**. “Internal access” does not explain why data is used and does not replace subject/tenant/record scoping.

### 4.4. Do not confuse security with purpose of use

Encrypting data reduces disclosure risk, yet does not automatically make data **necessary**. Encrypted data sent to a vendor outside an approved purpose can still be unapproved processing.

## 5. Purpose catalog: establishing an authoritative source before code depends on it

A production platform needs a **governed source of approved purposes**; a UI checkbox is insufficient if services/SDKs do not share the same semantics.

### 5.1. Recommended attributes

| Attribute | Content |
| --- | --- |
| purposeRef | Stable identifier, containing no raw PII |
| purposeVersion | Version of semantics/conditions |
| statement | Specific, understandable purpose |
| processingActivities | Collect/read/transform/export/... |
| businessOutput | Feature, report, obligation |
| subjectsCategories | Relevant data subject categories |
| assetRefs | Sources, files, events, derived data |
| allowedFieldSetRefs | Fields/nested paths, precision |
| rowScopeRef | Tenant/assignment/case/time window |
| recipientRefs | Services, roles, vendors, projects |
| collectionPointRefs | Form/SDK/API/ingest |
| category/classificationRefs | Sensitivity mapping |
| requiredReviewRefs | Security/privacy/legal/records approvals per risk |
| applicabilityDecisionRef | Assessed basis/rules where needed |
| ownerAssignmentRef | Person with authority |
| dataContractVersionRefs | DTO/SQL/event/API/SDK schemas |
| retentionPolicyRef | Start/end/hold decisions |
| lifecycleOperationRefs | Restrict/correct/dispose/restore |
| effectiveFrom/expiresAt | Effective scope or review policy |
| status | PROPOSED/APPROVED/SUSPENDED/RETIRED |
| evidenceIndexRef | Tests and operating outcomes |
| changeTriggers | New field/vendor/purpose/source/AI tool... |

### 5.2. A purposeRef must not be reused with a new meaning

If purposeRef **shipment_status_sync** is redefined to include **marketing personalization**, older consumers will enforce wrong grants. Semantic changes require a **new version/explicit migration and reassessment**, rather than editing the label and assuming all old approvals remain valid.

### 5.3. The catalog must not contain raw customer data

The purpose catalog only needs **categories, field paths, safe references, policy versions, owners, and review/evidence pointers**. Putting raw phone numbers, addresses, ID document scans, or unredacted prompts into the catalog creates another PII copy.

### 5.4. An APPROVED purpose does not automatically authorize an actor

A catalog entry allowing **delivery to use contact info** does not mean any partner declaring that purposeRef can read contacts. Current **identity, assignment, row/tenant/resource mapping, and allowed actions** must be checked separately.

## 6. Purpose-to-processing-activity model

A single purpose can lead to multiple processing activities, each requiring its own **boundary and controls**. Reviewing data solely at the database ignores egress and derived copies.

### 6.1. Activity matrix

| Activity | Question to answer | Evidence |
| --- | --- | --- |
| COLLECT | Which fields are collected and from where? | Schema/form/SDK egress |
| VALIDATE | Is raw invalid input touched/stored? | Gateway/error-path test |
| STORE | Stored raw or transformed, and where? | DB/object schema and ACL |
| READ | Who is authorized to read which field/record? | Authz/row scope probes |
| UPDATE | Who can modify and sync derived copies? | Versioned correction tests |
| AGGREGATE | Are direct IDs/low-cardinality groups retained? | BI query and inference review |
| SHARE | Sent to which recipient/project? | Contract and actual sink bytes |
| LOG | What metadata do audit/monitoring need? | Telemetry capture test |
| INFER/AI | Do prompts/tools/providers receive raw data? | Retrieval/context boundary tests |
| RESTRICT | Which purpose stops being used? | Effective denied purpose test |
| DELETE | Which targets must be processed upon end? | Per-target evidence |
| BACKUP/RESTORE | Can old data resurface? | Current-decision restore gate |

### 6.2. Each operation may require distinct restrictions

READing a masked field does not automatically permit **EXPORT, BULK_READ, SHARE_EXTERNAL, or AI_TRAIN**. Purpose mapping must include **operation** and **recipient** so policies do not turn one allow decision into super-access.

### 6.3. Copies outside the initial use case must be recorded

A status API may generate **request logs, errors, Kafka events, search indexes, BI extracts, and vendor webhooks**. A purpose well-defined at the API while secondary logging keeps raw requests “for later debugging” is **a processing path needing separate review**.

### 6.4. Error paths are also activities

When JSON parsing fails, a gateway or framework may log the body. An HTTP 400 test does not prove excess data wasn't collected; **pre-validation collection and downstream telemetry** must be checked.

## 7. Core of the gate: Mapping purpose-to-field and necessity

A clean statement is still insufficient without specifying **how each field or data category serves that purpose**. This connects directly to data minimization.

### 7.1. Sample decision matrix for delivery

| Field | Courier delivering active order | Customer status lookup | Status partner | BI on-time analytics |
| --- | --- | --- | --- | --- |
| partnerShipmentRef | Possibly needed | Per authorized scope | Yes | No raw if aggregated |
| shipmentStatus | Yes | Yes | Yes | Aggregate/category |
| occurredAt | Possibly needed | Possibly needed | Yes | Time bucket |
| recipientPhone | Per assignment/task | Not by default | No | No |
| deliveryAddress | Per assignment/task | Not by default | No | No |
| recipientName | Possibly needed | Not by default | No | No |
| deliveryNote free-text | Approved task only | No | No | No |
| exactGPS | Only with approved operational purpose | No | No | Not by default |
| regionZone | Possibly needed | Possibly needed | Possibly needed | Yes |
| proofDocument bytes | Restricted evidence task | Not directly | No | No |
| JWT/credential | Auth boundary | Auth boundary | Auth boundary | Never a data field |
| tenantRef | Trusted auth context | Trusted resource scope | Recipient scoping | Not as public identifier |

This table is a **hypothetical business example** and does not confirm requirements for every delivery enterprise. Owners must review **classification, applicable rules, accepted precision, and data sources** per real service.

### 7.2. Evidence that a “field is necessary”

A row in the field-purpose matrix should include **business requirementRef, output dependency, alternatives evaluated, expected record/precision/frequency, and reviewer decision**. Copying production records into a ticket is unnecessary to prove this.

### 7.3. “Currently used” differs from “necessary to use”

A report executing `SELECT recipientPhone` because the query wrote `SELECT *` does not make phone necessary. Conversely, a rarely accessed field may relate to **approved dispute/legal evidence**; usage metrics are only signals and do not replace retention decisions.

### 7.4. Choose smaller data before encrypting/masking

If a dashboard only needs **zone and status counts**, it is better not to ingest raw addresses/phones into BI at all. Encryption, tokenization, pseudonymization, and masking are valuable in the right context, yet **do not justify excess collection**.

## 8. Purpose scope must cover rows, precision, frequency, time, and copies

**Minimization** is not just column count. A field may be necessary for the right purpose yet cover **too many rows or excessive precision** relative to the output.

| Dimension | Properly scoped example | Failure mode |
| --- | --- | --- |
| Row/subject | Assigned orders only | Service fetches all tenants |
| Precision | RegionZone for analytics | Exact GPS every second |
| Frequency | On-change status event | Continuous full profile snapshot |
| History window | TimeBucket per approved report | Infinite raw history |
| Access operation | Read current status | Bulk export entire account |
| Recipient | Assigned courier/approved partner | Every SaaS connector |
| Derived copy | Approved aggregate dataset | Unowned raw CDC lake |
| Retention | Purpose end + approved policy | Keeping “for possible later use” |
| Evidence | Category/result/version | Full contact record in CI logs |

### 8.1. Test data with identical local IDs across tenants

Use **SYN-TENANT-A** and **SYN-TENANT-B** with the same localOrderRef to verify authorization does not trust client IDs or filter solely by orderRef. The purpose “look up my own order status” is insufficient if subject resolution returns the wrong tenant.

### 8.2. Prefer data sources with lower privacy impact

One can use **precomputed status projections** instead of full OrderEntity; **aggregate queries** instead of raw ETL; **current-on-demand retrieval** instead of long-term hoarding. Evaluate performance/availability, without turning optimization into default overcollection.

### 8.3. Verify where users cannot see

A UI showing a masked phone does not prove API/network/SDK/warehouse did not receive the raw phone. Tests must observe **actual data boundaries and copies**, not just the screen.

### 8.4. Security monitoring purposes also need scope

Audit/incident controls have legitimate purposes, yet **do not necessarily require raw request bodies or Authorization headers**. Test safe metadata, retention, and restricted forensic exceptions.

## 9. Purpose-to-recipient: Who actually receives and uses the data?

A purpose stating the right business outcome without naming **recipients and onward processors** can allow data to travel to the wrong place. The production checklist must distinguish **source owner, internal consumer owner, external processor/vendor, audience, and actual destination account/project**.

### 9.1. Recipient-specific mapping

| Attribute | Minimum requirement |
| --- | --- |
| purposeRef | Approved purpose |
| sourceAssetRef | Source data and classification |
| recipientRef | Specific actor/service/vendor/account/project |
| transferOperation | Read, webhook, export, async topic, tool call |
| fieldContractRef | Permitted fields/nested paths |
| rowScopeRef | Tenants, assignments, cases, time range |
| recipientPurposeRef | Consumer's actual purpose |
| contractualRoleRef | Assessed processing role/conditions |
| region/processorRefs | Location/subprocessors where meaningful |
| retentionPolicyRef | Lifecycle on the receiving side |
| onwardTransferRules | Can it be forwarded, under what conditions |
| evidenceRefs | Network/payload/ACL/processor checks |
| reviewTriggers | New recipient/project/field/purpose |

### 9.2. Internal does not mean free to share

A dataset within the same enterprise can still be used for **marketing profiling, AI training, or incident forensics** distinct from the collection purpose. Internal services need an **approved consumer purpose and least-privilege data contract**, not simply “already authorized inside the VPC”.

### 9.3. Vendor contract differs from technical field authorization

A data processing agreement can bind usage terms, yet does not make every field necessary. APIs/webhooks must send **only approved fields to the right recipient account**. Test **actual payload bytes, nested metadata, Kafka keys/headers, query params, error logs, and retries**.

### 9.4. Onward paths alter purpose scope

If a SaaS SDK enables session replay or sends telemetry to a new subprocessor, the data flow may expand beyond the approved purpose. A new destination/region/subprocessor is a **review trigger**—do not reuse approval merely because the primary endpoint didn't change.

### 9.5. Offboarding does not erase historical copies

Revoking an OAuth grant or disconnecting a partner only blocks future access. Previously issued exports/downloads, caches, and processor archives may remain. The production checklist must define **retention/disposition responsibility and evidence limits**, without promising absolute erasure lacking proof.

## 10. Purpose reuse: When is reassessment required?

Existing data availability does not prove a new purpose is permitted. **Purpose compatibility** must be assessed against policies and applicable conditions prior to reuse, rather than renaming the same raw dataset and pretending nothing changed.

### 10.1. Signs of purpose change

- Status events originally for couriers now used for **marketing personalization**.
- CRM customer profiles fed into **LLM fine-tuning or embeddings**.
- Operational error logs repurposed for **behavioral analytics**.
- Invoice evidence copied into a **general support knowledge base**.
- Location needed for ETA converted into **continuous tracking**.
- Analytics aggregates turned into **individual risk scores**.
- Fulfillment vendor switched to an **ad measurement processor**.
- Internal report turned into a **public dashboard or downloadable CSV**.
- Data retained after feature deprecation “in case we do AI later”.

### 10.2. Checklist before reuse

1. **Does the new purpose differ in output/recipient/action/data category?**
2. Do rule applicability and approved conditions **permit this reuse**?
3. Can **aggregate, synthetic, or fewer fields** be used?
4. Was previously collected data collected within a scope permitting the new purpose?
5. Are **notice/choice/consent/contract updates** required per rules?
6. Did classification/sensitivity, re-identification, and risks change?
7. Are new vendors, regions, model providers, or human audiences added?
8. Do retention/subject rights/holds need a new decision?
9. Are there tests proving the **new purpose boundary** with no bypasses?
10. Who has authority to **approve/reject/hold**, and which decisionRef records it?

### 10.3. Do not swap a client purpose string and treat it as valid

If an API lets a client pass `purposeRef=marketing` and the backend only checks non-emptiness, an attacker or consumer can self-grant purposes. Requires a **trusted purpose catalog, actor/recipient grants, allowed operations, asset and record scope, and policy version**.

### 10.4. Migration and dual-use

A service may serve old and new purposes during transition. Design **separate contracts/grants/logs and rollout flags**, rather than opening the union of both purposes to all clients. Test that with the new feature OFF, no new collection occurs.

### 10.5. Purpose retirement

When a purpose ends, data may need to be **deleted, restricted, preserved as scoped evidence, or transitioned to an approved new purpose** under applicable conditions. Never artificially extend an old purposeRef to avoid lifecycle handling.

## 11. Classification ties to purpose, but cannot replace purpose

Sensitivity labels help choose controls, whereas purpose establishes **why and how much data is needed**. An Internal field may still be unnecessary, while a Restricted field may be necessary in an **authorized operation with safeguards**.

### 11.1. Purpose-classification matrix

| Data category | Sample purpose | What must be evaluated |
| --- | --- | --- |
| Personal contact | Assigned delivery | Assignment/tenant scope, masking, expiry |
| Exact location | Active route guidance | Necessity, precision/frequency, recipient |
| Status event | Customer/partner lookup | Field/row scope, integration contract |
| Payment/financial evidence | Approved settlement/records | Separate purpose and retention holds |
| Identity proof | Step-up verification when necessary | Avoid excess collection/storage |
| Support free-text | Active customer support case | Sensitive content/third-party data |
| Security audit metadata | Investigating a bounded incident | Restricted purpose/retention |
| Synthetic test fixtures | Contract and security regression | Provenance, no live recipients |
| OCR/vector embedding | Approved search/retrieval | Derived classification and deletion |
| Raw SQL debug output | Incident troubleshooting exception | Approval, restricted access, cleanup |

### 11.2. Unknown label or unknown purpose

Do not infer unknown/unclassified = Public; do not infer scanner no-match = harmless data. Production gates should **restrict/review per policy**, especially before external egress and when new nested fields appear.

### 11.3. Data derivatives must inherit context

An OCR'd PDF proof chunked into a vector store can retain data subject linkage. Purposes for **indexing, retrieval, and model/provider access** must appear in lineage. Approval to store the original does not automatically validate every derived copy.

### 11.4. Purpose conflicts with label-based controls

If a purpose is approved yet classification/taxonomy requires unimplemented controls, **APPROVED_PURPOSE does not override classification**. Reconcile with owners and required security/privacy approvals.

### 11.5. Label changes trigger reviews

When a field or dataset shifts from Internal to Restricted, re-evaluate **SDK events, API DTOs, column grants, logs, exports, processors, backup ACLs, and AI retrieval** operating under that purpose.

## 12. Frontend forms, mobile SDKs, and collection at the source

A strict backend DTO does not stop a **browser/mobile SDK from collecting raw form state, device IDs, or GPS** before the server receives the request. The production checklist must examine the **actual collection point**.

### 12.1. Common test cases

| Collector | Purpose to clarify | Effectiveness test |
| --- | --- | --- |
| Checkout form | Each field for fulfillment | Field necessity and optionality |
| Courier GPS | Approved route/ETA task | Precision, rate, start/stop boundaries |
| Analytics SDK | Specific event/metric outcome | Exact emitted body/headers/destination |
| Session replay | Necessity for troubleshooting | Input masking/not collected and retention |
| Crash reporter | Debugging reliability | No contact/credential in crash uploads |
| Browser tag | Allowed events/consumers | New third-party destination denied |
| Offline mobile queue | Time-bounded work and current policy | Stale events not flushed after changes |
| Device telemetry | Technical diagnostics | Avoid persistent linkable identifiers |
| Photo upload | Proof of delivery task | Metadata/EXIF/category review |
| Customer support widget | Case resolution | No broad contact-autosync without need |

### 12.2. An “optional field” can still be overcollection

An optional field enabled by default in UI, autocaptured by an SDK, or nudged on clients is **still collection**. Inspect actual events and user experience, not just database column nullability.

### 12.3. Block before egress

If an analytics purpose needs latencyBucket, the SDK should **emit events containing only approved screenRef/latencyBand**, rather than sending raw inputs hoping the vendor drops them. Test using fake sensitive markers and isolated sinks.

### 12.4. Remote config and dependency upgrades

Production config may enable session replay or autocapture via remote flags differing from staging. Evidence records **SDK version, remote config version, environment, feature flags, destination, and observation window**. Change gates must verify upgrades and rollbacks.

### 12.5. Offline replay after purpose changes

A client holding old events in a queue and sending them after user withdrawal/restriction or shipment reassignment must undergo a **current policy check** at sending/ingestion boundaries. Event timestamps/old purpose strings are not themselves authority.

## 13. Spring Boot API: Binding purpose to resource authorization

Purpose-bound API processing requires **trusted identity + current purpose policy + resource/tenant authorization + minimal data projection**. A request carrying a client-filled purposeRef grants no authority.

### 13.1. Common anti-pattern

~~~java
// Anti-pattern example: DO NOT use in production.
@GetMapping("/orders/{orderId}")
public OrderEntity getOrder(
        @PathVariable String orderId,
        @RequestParam String purpose) {
    // purpose is accepted but permissions are not checked.
    return orderRepository.findById(orderId).orElseThrow();
}
~~~

An endpoint returning a full OrderEntity because the client passed `purpose="status"` violates boundaries. It can leak **phone, address, payment, support notes, and new fields after schema migrations**.

### 13.2. Auditable contract

~~~text
Authenticated principal
  -> Trusted tenant and resource membership
  -> Purpose assignment and applicability check
  -> Operation authorization
  -> Field/row/precision projection
  -> Typed DTO/outbound serializer
  -> Restricted telemetry
  -> Recipient-specific sink
~~~

### 13.3. Mandatory control points

- Source identity must not be a **role string from the request body**.
- PurposeRef must have **registry + version + role/recipient constraints**.
- Resource tenant/case/assignment must come from a **trusted source**, not direct client claims.
- Query **minimum columns/rows**, avoiding SELECT * by default.
- Separate DTOs from persistence entities; validate nested objects/unknown keys.
- Error handling must not log raw request bodies or SQL bind PII.
- Exports/files/streams must apply the **same authorization semantics**.
- A new operation BULK_EXPORT must not implicitly inherit READ_VIEW.
- Retry/queue callbacks must recheck **current state**.
- Include negative tests for wrong tenant, wrong purpose, expired grant, old link.

### 13.4. API schema pass is not purpose pass

OpenAPI/JSON Schema ensures shape but does not know whether **user A is authorized for order B** or an analytics consumer has a legitimate use. **Business policy and effective authorization tests** are required.

### 13.5. When purpose is missing or policy service is unavailable

Never default to `purpose="generic_business"` or ALLOW all data. Risk policy may choose **deny, restrict, defer, or safe degraded mode**, with clear escalation. The production checklist must define behavior when dependencies fail.

## 14. SQL/database: Proving purpose minimization at data access

A database may serve multiple features, yet granting table-wide SELECT to every workload reduces purpose-bound data use to mere intent.

### 14.1. Data access matrix

| Workload/purpose | Expected query/view | Should not receive |
| --- | --- | --- |
| Customer status lookup | Status + authorized opaque reference | Unrelated tenant contacts |
| Assigned courier delivery | Active case contact/address projection | Historical bulk customer export |
| Partner status sync | Status-only projection | Payment/contact/free text |
| Analytics reporting | Aggregate zone/time bucket | Raw phone, raw exactGPS |
| Support ticket | Assigned case scoped view | All customer profiles |
| Financial evidence review | Restricted approved record view | Marketing use |
| Incident forensics | Approved restricted evidence | Unbounded raw queries by default |

### 14.2. Practical SQL projection

~~~sql
-- Illustrative example; parameters sourced from trusted authorization context.
SELECT partner_shipment_ref, delivery_status, status_updated_at
FROM shipment_status_view
WHERE tenant_ref = :verified_tenant_ref
  AND partner_ref = :authenticated_partner_ref
  AND assignment_state = 'ACTIVE'
  AND shipment_ref = :verified_shipment_ref;
~~~

**:verified_tenant_ref** and **:verified_shipment_ref** must come from trusted auth/resource lookups; if passed straight from the client, the predicate offers insufficient protection.

### 14.3. Database roles still matter

A narrow query where the workload role still holds SELECT on raw customer_table can be bypassed via other paths. Test **effective DB role/column/view privileges, RLS/session context, connection pool reuse, and bulk export**.

### 14.4. The purpose catalog should not become a SQL comment

A SQL comment `/* purpose=status */` neither grants permission nor blocks reuse. Purpose binding requires **authenticated workload/authorization decisions + tested queries/views/roles**.

### 14.5. DB optimization does not validate overfetching

If an ORM eager-loads CustomerEntity just to render a status field, that is an **excess read**, even if the response is redacted. Review **query execution/read sets** and consider source projections, indexes, or prepared views.

## 15. Kafka, CDC, webhooks, and async purpose drift

Data emitted through a broker can reach **multiple consumers with different purposes**, including retries, DLQs, replays, mirrors, and BI sinks. Producers should avoid a “universal customer event” if consumers need less data.

### 15.1. Purpose-bound status event

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "partnerShipmentRef": "SYN-PARTNER-SHIPMENT-041",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-11-30T09:00:00Z",
  "schemaVersion": "STATUS-V2"
}
~~~

This event **contains no recipientPhone, fullDeliveryNote, exactGPS, identity proof, or raw authorization tokens**. This is a synthetic example; the event itself can still be linkable and requires proper controls.

### 15.2. Broker-specific checks

- Payload, **key, and headers** all have field contracts.
- Topic roles/ACLs block subscribers lacking purpose/grant.
- Consumers receive only records matching appropriate tenant/case/partner assignments.
- Retry/DLQ/error stacks do not retain raw entities beyond retention policy.
- Raw CDC lanes are not shared openly with status/BI consumers.
- New optional schema fields require **purpose/recipient review** even if backward-compatible.
- Mirrors/cross-region recipients have mapping and authority.
- Replays do not resurrect deleted/restricted/corrected data.
- Lifecycle jobs have idempotency and per-target evidence.
- Old event purposeRefs do not bypass **current decisions**.

### 15.3. ACK is not proof of proper recipient usage

A Kafka ACK only indicates the message was accepted at the broker/protocol level. It does not prove a vendor consumer enforces field scope, retention, or deletion. **Producer payload tests + consumer roles + destination evidence** are separate layers.

### 15.4. Event history and end-of-purpose

Valid purposes exist to retain event history, yet **preserving an immutable record** differs from permission to **replay raw events for analytics or user serving**. Purpose and retention must distinguish archive/forensics from operational serving.

### 15.5. Concurrency of purpose changes

User withdrawal, reassignment, retention holds, or new deletion decisions can occur while queues are backed up. Test **version ordering, idempotency, current policy checks**, and prevent old events from reopening permissions.

## 16. Third-party SaaS and cross-boundary purpose alignment

An integration to a SaaS/vendor is a critical production boundary because once data is sent, the source organization may **not directly control all copies**.

### 16.1. Release conditions for recipients

| Check | Expectation |
| --- | --- |
| Approved purpose | Clear purposeRef matching business requirement |
| Data contract | Allowed fields and nested attributes |
| Recipient identity | Exact account/project/client/workload |
| Vendor/processor review | Appropriate contractual role and obligations |
| Subprocessors/region | Known and reviewed when required |
| Security | Authenticated channel, least privilege, key grants |
| Logging | No raw payloads in gateway/vendor telemetry outside decisions |
| Retention | Purpose-end handling and processing restriction |
| Data subject flows | Correction/deletion/restriction propagation where applicable |
| Offboarding | Revoke access and review historical copies |
| Evidence | Synthetic sink bytes, callback/ack interpretation |
| Change trigger | SDK/vendor/product/region/field/contract version |

### 16.2. Source purpose is not automatically recipient purpose

A source authorized to process phone for an assigned courier does not permit marketing SaaS to use phone. The recipient must have its **own business function and approved use**, plus a matching field contract.

### 16.3. DPA/contract does not make full payloads necessary

Even with a DPA or processing agreement, sending a full CustomerEntity to a status provider can still be **out of scope**. Egress tests must verify actual bytes and recipient scope.

### 16.4. ACK, APPLIED, and VERIFIED are three different things

A vendor returning HTTP 202 for deletion or correction is only **task accepted** at the protocol level, not proof it was applied across all subprocessors/backups. Production lifecycle design needs a **state model reflecting PENDING/UNKNOWN and owner follow-up**.

### 16.5. New vendor or new AI provider

Changing accounts, projects, data regions, vendor model APIs, or subprocessors can alter the purpose assessment even if the DTO is unchanged. **Review before new egress**—never rely solely on a shared OAuth token or vendor name.

## 17. Analytics, BI, and AI/RAG: Purpose does not open source data by default

Analytics and AI often have unquantified benefits when a project starts. The production checklist must **separate defined, evaluated purposes** from “data might be useful later”, while checking whether the **output can be achieved with less data**.

### 17.1. BI/analytics purpose readiness

| Question | What must be shown |
| --- | --- |
| What is the report or business decision? | Defined output metrics/KPIs |
| Who consumes the results? | Specific audience and roles |
| Is subject-level data needed? | Counterfactual/aggregate evaluation |
| Are multiple sources joined? | Linkability/inference review |
| Is exact location/time needed? | Precision choice |
| Are there bulk exports or researcher notebooks? | Access/retention/export rules |
| Is there an external analytics SDK/provider? | Recipient/region/processing contract |
| What happens on source correction/deletion? | Reconciliation and lifecycle |
| When does the experiment end? | End/review trigger and disposal |

### 17.2. AI-specific mapping

A use case **answering shipment status** can use an authorized **status projection**, not a full customer profile. Tool access and prompt context must be designed before passing data to a model.

~~~mermaid
flowchart LR
    A[Authenticated user/task] --> B[Purpose and resource policy]
    B --> C[Minimal tool query]
    C --> D[Allowed fields/context]
    D --> E[AI provider or model]
    E --> F[Authorized response]
    G[Classification/recipient policy] --> C
    G --> D
    H[Safe telemetry metadata] --> B
    H --> E
~~~

### 17.3. Output filtering does not prevent input overcollection

If an LLM is instructed “do not reveal phone” while the prompt already contains the phone number, data has already been sent to the model/provider. Test **tool queries, prompt context bytes, provider request policies, output authorization, and provider logs**; never rely on a trailing redaction regex as sufficient proof.

### 17.4. Embeddings are not automatically anonymous

Vector embeddings, chunks, and OCR metadata can remain linkable and subject-related. Inventory records **source lineage, classification, purpose, access, retention, and correction/deletion paths**. Do not downgrade sensitivity merely because a field was hashed.

### 17.5. Training purpose differs from inference purpose

Model inference for customer support and model training/evaluation can have **different recipients, retention, consent/conditions, scope, and data copies**. Never pull production prompts or support tickets as a training corpus simply because inference was approved.

### 17.6. Testing AI with synthetic data

For an unvalidated hypothesis, consider **synthetic scenarios, minimized curated samples, offline evaluation, no-live recipients, and time-bounded experiments**. When expanding collection for a new model, trigger a **new purpose review and deployment checks**.

## 18. Logs, audits, observability, and security telemetry also require purpose

Operations teams need system observability; however, **raw request bodies, Authorization headers, phones, support notes, locations, and AI prompts** are rarely mandatory to know what error occurred.

### 18.1. Purpose-specific telemetry design

| Objective | Sufficient data | Should not store by default |
| --- | --- | --- |
| Count API errors | endpoint category, statusCode, errorCode | Full JSON body |
| Measure latency | traceRef, latencyBucket, serviceVersion | Customer phone/email |
| Investigate failed webhooks | recipientRef, operationRef, retryCount | Raw profile/secret |
| Abuse statistics | Safe indicator, risk bucket, event type | All raw messages |
| DLP alerts | ruleRef, fieldCategory, action, evidenceRef | Matched raw substring |
| AI inference latency | modelRef, token count band, toolRef | Full prompt/completion |
| SQL performance | queryFingerprint, duration band | Sensitive bind params |
| Data deletion verification | targetRef, outcome, version | Entire deleted record |
| Forensic exception | Case-scoped restricted evidence | Global always-on full capture |

### 18.2. Illustrative safe event

~~~json
{
  "eventRef": "SYN-PURPOSE-OBS-041",
  "purposeRef": "shipment_status_sync",
  "collectorRef": "STATUS-API-APM",
  "policyVersion": "PURPOSE-V5",
  "outcome": "UNEXPECTED_FIELD_REJECTED",
  "fieldCategory": "personal_contact",
  "unexpectedFieldCount": 1,
  "evidenceRef": "SYN-OBS-EVIDENCE-041"
}
~~~

This hypothetical event records no phone, token, or full HTTP body. Opaque refs can still link back to internal systems and require access/retention controls.

### 18.3. Debugging exceptions must also be time-bound and owned

If raw evidence is strictly needed for an incident, require an **approved case, narrow data scope, restricted vault, actor/reason/time limit, audit, and disposal/hold policy**. Never leave raw body logging on for all users for months “just in case we need to debug”.

### 18.4. Collector ordering can defeat minimization

An API may reject unknown fields while a gateway/APM already captured the full input before the controller. E2E testing must verify **pre-validation capture points, error logs, traces, exceptions, and external telemetry sinks**, not just the HTTP response.

### 18.5. False sense of compliance

Zero DLP alerts when a scanner is offline is not proof there is no PII. Unsupported encrypted formats or nested metadata must report **UNSCANNABLE/UNKNOWN**, not CLEAN. The purpose gate records limitations of detection methods.

## 19. Linking purpose to retention, end events, and deletion from design time

A purpose can be defined very specifically, yet production remains unready if **it is unclear when the purpose ends, what data remains retained due to other obligations, and which copies must be processed**.

### 19.1. Retention decision fields

| Field | Meaning |
| --- | --- |
| purposeRef/version | Current purpose |
| assetRef/fieldScopeRef | Which data |
| startEventRef | Anchor for applying the retention rule |
| purposeEndEventRef | When business purpose ends |
| retentionPolicyRef | Policy reviewed by authorized roles |
| preservationHoldRef | Scoped exception/hold |
| allowedOperationsWhenHeld | Preserving differs from serving/sharing |
| dispositionStrategyRef | Delete/restrict/aggregate/archive... |
| targetInventoryRef | DB/cache/search/BI/vendor/backup... |
| verificationMethodRef | How each target is verified |
| reviewer/ownerRef | Authority and accountability |
| nextReviewTrigger | Policy change, case resolution, hold release... |

### 19.2. Do not set a universal day count

An invoice/evidence record may have different retention from an app analytics event. Duration, start events, rights, and exceptions depend on **legal/contract/policy applicability confirmed by an authorized role**. Never default to “90 days” for every category or equate end-of-purpose with instant hard deletion of all physical copies.

### 19.3. End-of-purpose must be a testable event

Suggested events: **shipment fulfilled and active task ended, support case closed, approved experiment expired, partner integration retired, consent/preference changed where applicable**. The event is only a signal to **evaluate current policy**, not always an automatic mandate to delete.

### 19.4. One purpose ending does not erase all obligations

Delivery contact data may cease to be needed while part of transaction evidence holds an approved preservation scope. **Field/record/asset-specific decisions** are required—never retain an entire CustomerEntity because of one invoice hold.

### 19.5. State per target

~~~text
Purpose: shipment_status_sync
Purpose end: INTEGRATION_RETIRED

Primary source status projection:      VERIFIED_RESTRICTED
Cache and read model:                  VERIFIED_INVALIDATED
Kafka retry/DLQ:                       PENDING
Partner SaaS historical copies:        ACK_ONLY
Search/derived index:                  VERIFIED_DISPOSED
Backup restore reconciliation:         UNKNOWN
Approved financial evidence:          SCOPED_EXCEPTION

Aggregate state: PARTIAL
~~~

This is a simulated outcome. Worker/ACK success does not mean all copies are deleted; reporting must stay honest about scope.

## 20. Data subject rights and runtime purpose changes

When a data subject request arrives, the system must understand **what each purpose processes** to determine appropriate impact. Not every request has the same applicability or outcome; legal/privacy authority must confirm applicability and exceptions.

### 20.1. Aligning rights with purpose

| Applicable request type | Role of purpose mapping |
| --- | --- |
| ACCESS | Identifies sources/fields/recipients and excluded third-party data |
| RECTIFY | Identifies authoritative fields and derived copies |
| DELETE | Locates eligible targets and preservation exceptions |
| RESTRICT | Halts operations for restricted purposes |
| OBJECT | Evaluates affected purposes per rule |
| WITHDRAW_CONSENT | Identifies consent-based processing where applicable |
| PORTABILITY | Approved data subset and secure format/delivery |
| REQUEST_STATUS | Protects requester/tenant and truthful per-target state |

### 20.2. Consent withdrawal and active queues

A mobile event created under policy V2 may face consent/purpose withdrawal before the queue flushes under applicable rules. Consumers need **current purpose policy**, not trusting old payloads. Test **offline replay, retries, stale caches, and data copy reconciliation**.

### 20.3. Purpose cannot be used to blanket-deny rights

A purpose may have exceptions, yet that does not mean “because of delivery, we support no deletion/rectification/access at all”. Rights and exceptions require **case review, per-field/purpose decisions, and evidence**.

### 20.4. Identity proof collection must be minimal

Request flows can create new PII if they force passport photo uploads for every case. Require a clear **identity verification** purpose scope, risk-adapted methods, and proof retention—avoiding turning verification evidence into a data lake.

### 20.5. Production responses must reflect reality

Never return “all data deleted” while a vendor is PENDING or backup is UNKNOWN. Report **scoped verified dispositions, approved exceptions, and unresolved downstream steps** per rules and disclosure constraints.

## 21. Backups, DR, and restored data must not resurrect old purposes

Backups for availability may be necessary, yet **backup data preservation** differs from permission to **serve old values to users, partners, BI, or AI** after a purpose ended or a subject restricted/deleted/rectified data.

### 21.1. Backup-purpose checklist

- Backup purpose/retention policyRef approved.
- Sources/assets/categories/owners and snapshot versions inventoried.
- DR destination region/account/recipient has authority.
- Encryption/key grants/access match sensitivity and operation.
- Backups holding historical values have lifecycle/hold review.
- Restore does not automatically reopen old IAM grants or old public object ACLs.
- Current deletion/correction/restriction decisions are reapplied before serving.
- Post-restore search/index/BI/Kafka consumers do not re-ingest old raw data.
- Restore tests use synthetic data and isolated environments.
- Per-snapshot/target evidence states limitations, avoiding universal erasure claims.

### 21.2. Restore decision gate diagram

~~~mermaid
flowchart TD
    A[Restore snapshot to isolated environment] --> B[Load current authoritative decisions]
    B --> C[Reconcile corrections, restrictions, deletions]
    C --> D[Reapply role/tenant/purpose scopes]
    D --> E[Rebuild approved projections and indexes]
    E --> F[Effective access and output tests]
    F --> G{Required checks pass?}
    G -->|Yes| H[Serve scoped traffic]
    G -->|No| I[Hold affected data and escalate]
~~~

### 21.3. Backup job PASS differs from restore privacy PASS

SUCCESS backup means a snapshot was created. RESTORE_COMPLETED means data was technically recovered. **PURPOSE_RECONCILED** can only be recorded once current policies and actual serving are checked. An RTO/RPO target never permits bypassing authorization or subject decisions.

### 21.4. Do not claim all backups are erased

A source DELETE does not immediately erase old immutable snapshots. Scope, retention, restrictions, restore handling, and exceptions must be decided by an authorized policy, reporting **what was verified vs unknown**.

## 22. Data owner, product, privacy/legal, and technical custodian: Who signs the gate?

Production purpose readiness is a cross-functional decision. An API developer should not unilaterally decide **legal applicability** or grant bulk data use, nor should a business owner alone be responsible for inspecting every Kafka header.

### 22.1. Reference RACI

| Activity | Business data owner | Product | Steward | Platform | Security/privacy/legal |
| --- | --- | --- | --- | --- | --- |
| Describe business purpose | A | R | C | C | C per rule |
| Field necessity | A | R/C | R | C | C |
| Data inventory/lineage | A for scope | I | R | R | C |
| Classification proposal | A | C | R | C | C |
| Applicable rules review | C/A per charter | C | C | I | A/R per authority |
| DTO/SQL/event contract | A for data scope | C | C | R | C |
| IAM/tenant enforcement | A for business scope | C | C | R | R/C |
| SDK/vendor/AI sharing | A for purpose | R/C | R/C | R | Required reviews per risk |
| Retention/hold decision | A for data scope | C | R | C | Legal/records authority when needed |
| E2E/privacy/security tests | A accepts outcome | C | R/C | R | R/C/independent verification |
| Production release sign-off | Per release charter | R | C | R | Approval dependencies |

**RACI is only an example**; controller/processor/DPO roles, approval chains, and legal accountability must not be inferred automatically from an internal data owner job title.

### 22.2. Having enough signatures with wrong authority still fails

Two approvals from the same person or an expired delegate do not form an independent review. The gate requires **role authority, current owner assignment, delegation scope/expiry, required reviewers, decision version, and conflict handling**.

### 22.3. Unknown owner is a blocker needing triage

If an asset/collector lacks an owner, never arbitrarily assign a developer as valid approver to ship new sensitive sharing. Per policy, **restrict, assign interim accountable authority, review, or NO-GO**, with documented reasons.

### 22.4. Steering discussions are not evidence

Meeting notes agreeing to “collect enough data for flexibility” do not replace **approved purpose statements, field scopes, privacy assessments, and test results**. Treat meeting notes only as one decision artifact, never as a runtime pass.

## 23. Control mapping: Connecting requirements to production evidence

A purpose gate is auditable only when a chain connects the **purpose statement/requirement** to **technical controls and execution evidence**. A control present in YAML proves nothing if bypassed in an SDK or vendor.

### 23.1. Traceability chain

~~~mermaid
flowchart TD
    A[Purpose and applicability approval] --> B[Data necessity and classification]
    B --> C[Field, row, precision and recipient contract]
    C --> D[Frontend / API / DB / event / vendor controls]
    D --> E[Deployed implementation/version]
    E --> F[Synthetic positive and negative tests]
    F --> G[Effective evidence per target]
    G --> H{Scope verified?}
    H -->|Yes| I[Release sign-off with monitoring]
    H -->|No| J[Remediation or approved limited rollout]
    J --> F
~~~

### 23.2. Sample objectives and controls

| Objective | Preventive | Detective/verification |
| --- | --- | --- |
| Partner sees only status | DTO+schema+recipient ABAC | Test sink emitted bytes |
| No cross-tenant access | Trusted tenant predicate/RLS | A/B same orderRef test |
| Analytics cannot read contact | Aggregate SQL view/column grants | Reporting role access probe |
| AI does not overfetch | Tool query projection/ACL | Prompt and retrieval inspection |
| SDK does not autocapture | Config/field allowlist | Network/remote config test |
| Logs contain no raw PII | Structured metadata logging | Fake marker absent in APM |
| Data past purpose is handled | Retention/restriction/deletion workflow | Per-target outcomes |
| Restore does not resurrect old data | Reconciliation gate | Restore drill and API probes |
| Vendor receives no extra fields | Recipient-specific egress policy | Independent vendor test sink |

### 23.3. Approved but unverified remains a gap

Requirement **P-07 recipients approved** may pass governance, while the live webhook actually sends contact info. Then **P-08 implementation/effective sharing verification FAILS**, and the overall release state cannot aggregate to VERIFIED across scope.

### 23.4. Every piece of evidence has limits

A DTO unit test checking field names knows nothing about **runtime APM captures**. A DB permission probe does not verify **downloaded CSV copies**. Record **controlRef, targetRef, method, environment, configVersion, observedAt, negative cases, and limitations**.

### 23.5. DLP alone detects and does not always prevent

If a DLP alert matches `personal.contact` after the receiver already got the data, the **prevention objective FAILS**. Purpose tests must look at **actual data movement**, not just scanner match statuses.

## 24. Decision states and GO / NO-GO for the purpose gate

A single Yes/No checkbox hides missing evidence. Production readiness should track transparent states for **purpose documented, approved, implemented, verified, exceptions, and unresolved dependencies**.

### 24.1. Illustrative state machine

~~~mermaid
flowchart TD
    A[PROPOSED] --> B[PURPOSE_REVIEW]
    B --> C{Specific and approved?}
    C -->|No| D[REJECTED / CLARIFICATION]
    C -->|Yes| E[APPROVED_FOR_SCOPE]
    E --> F[IMPLEMENTATION_PENDING]
    F --> G[DEPLOYED_PENDING_VERIFICATION]
    G --> H{Effective tests?}
    H -->|Pass for full required scope| I[VERIFIED_FOR_RELEASE]
    H -->|Fail| J[FAILED / REMEDIATION]
    H -->|Incomplete| K[PARTIAL / UNKNOWN]
    I --> L[MONITOR_AND_REVIEW]
    L --> B
    D --> B
    J --> F
    K --> G
~~~

### 24.2. Release decision table

| Condition | Suggested decision | Note |
| --- | --- | --- |
| No explicit purpose for new sensitive collection | NO-GO | Never collect now to “review later” |
| Specific purpose but required legal review missing | NO-GO | Depends on rule/charter |
| Purpose/fields approved, implementation missing | NO-GO for that path | Documented != deployed |
| Runtime egress exceeds allowed fields | NO-GO/containment | Never hide behind owner sign-off |
| Cross-tenant negative test FAILS | NO-GO | High-risk authorization defect |
| New vendor/SDK unidentified | HOLD/NO-GO new egress | Review recipient/copy path |
| Noncritical path untested | CONDITIONAL only if policy permits | Needs scope, mitigation, owner, expiry |
| Full required scope tests/evidence PASS | GO within tested scope | Does not guarantee all futures |
| Historic vendor copies remain UNKNOWN on limited rollout | Decision per risk/obligation | Never report universal VERIFIED |

### 24.3. Conditional releases must be concrete

If allowing a narrow rollout, record **enabled tenants, feature flags, data categories, recipients, expiry/review triggers, rollback plans, compensating controls, monitoring thresholds, and owner approval**. Do not use CONDITIONAL as a default way around NO-GO.

### 24.4. NO-GO is not project failure

A gate catching a vague purpose or a collector sending excess PII **before production** drastically reduces risk. Use findings to fix requirements/architecture or pick a smaller dataset, rather than signing indefinite “exceptions”.

### 24.5. Distinguish current vs. historic scope

A new SDK may be fixed to stop sending raw phone numbers, while an old provider archive remains unverified. You can have **future egress VERIFIED for the current version** and **historical copies PARTIAL**, instead of one system-wide green badge.

## 25. YAML policy-as-code: Purpose registry and release gate

The YAML below is a **design template** for discussing purpose, field necessity, recipient scope, control bindings, and release requirements. It is **not** a native format of Spring Security, IAM, Kafka, a cloud product, or GRC software.

~~~yaml
policy_id: production_purpose_defined_gate
version: 5
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_purpose: deny_new_processing
  purpose_not_approved: review_or_deny
  unknown_field: reject_before_collection
  unknown_recipient: deny_new_egress
  client_supplied_tenant_as_authority: forbidden
  missing_required_review: no_go
  unverified_effective_control: not_verified
  raw_personal_data_in_evidence: forbidden
  stale_policy_version: recheck_current_policy
  stale_event_replay: re_evaluate_current_decision
  missing_target_disposition: partial_or_unknown

purposes:
  - purpose_ref: shipment_status_sync
    purpose_version: 3
    owner_role_ref: LOGISTICS-DATA-OWNER
    statement: >
      Provide status and update timestamp to the authorized partner
      for an assigned shipment.
    processing_activities:
      - READ_STATUS
      - SHARE_STATUS
    asset_ref: SHIPMENT-STATUS-DATASET
    subject_scope_ref: ASSIGNED_ACTIVE_SHIPMENTS
    classification_policy_ref: SHIPMENT-LABELS-V4
    approved_fields:
      - partnerShipmentRef
      - deliveryStatus
      - occurredAt
    denied_categories:
      - personal_contact
      - precise_location
      - unstructured_delivery_note
      - identity_document
      - credential
    recipient_refs:
      - SYN-STATUS-PARTNER
    retention_policy_ref: PARTNER-STATUS-LIFECYCLE
    end_event_ref: PARTNER_INTEGRATION_RETIRED
    required_reviews:
      - OWNER_SCOPE_APPROVAL
      - RECIPIENT_SECURITY_REVIEW
    implementation_refs:
      - ORDER-SERVICE-PROJECTION-V2
      - PARTNER-WEBHOOK-DTO-V2
    required_test_refs:
      - TEST-PARTNER-MINIMAL-PAYLOAD
      - TEST-WRONG-TENANT
      - TEST-UNAPPROVED-PURPOSE
      - TEST-PARTNER-EGRESS-RECIPIENT

  - purpose_ref: delivery_quality_analytics
    purpose_version: 2
    owner_role_ref: ANALYTICS-DATA-OWNER
    statement: >
      Compute total delivered orders by status, zone, and
      time bucket for the delivery quality dashboard.
    processing_activities:
      - AGGREGATE
      - READ_AGGREGATE
    asset_ref: DELIVERY-QUALITY-AGGREGATE
    approved_fields:
      - regionZone
      - statusCategory
      - timeBucket
      - aggregateOrderCount
    denied_categories:
      - raw_customer_identifier
      - personal_contact
      - precise_location
      - unbounded_free_text
    recipient_refs:
      - SYN-INTERNAL-BI
    aggregation_inference_review: required
    retention_policy_ref: ANALYTICS-AGGREGATE-LIFECYCLE
    required_test_refs:
      - TEST-REPORTING-ROLE-DENY-RAW-CONTACT
      - TEST-SMALL-CELL-REVIEW
      - TEST-AGGREGATE-OUTPUT

  - purpose_ref: approved_transaction_evidence
    purpose_version: 2
    owner_role_ref: FINANCE-RECORDS-DATA-OWNER
    statement: >
      Preserve a defined group of transaction documents
      under applicable recordkeeping policy and related decisions.
    processing_activities:
      - PRESERVE
      - RESTRICTED_REVIEW
    asset_ref: APPROVED-INVOICE-EVIDENCE
    retention_policy_ref: AUTHORIZED-RECORDS-RETENTION
    hold_review_required: true
    denied_uses:
      - GENERAL_MARKETING_EXPORT
      - DEFAULT_AI_TRAINING
    required_reviews:
      - RECORDS_LEGAL_AUTHORITY
    required_test_refs:
      - TEST-HOLD-SCOPE
      - TEST-PRESERVED-ASSET-ACCESS

production_gate:
  require_current_approved_purpose: true
  require_field_to_purpose_decisions: true
  require_recipient_and_row_scope: true
  require_current_owner_assignment: true
  require_applicability_review_when_required: true
  require_actual_source_egress_tests: true
  require_effective_access_tests: true
  require_derived_copy_inventory: true
  require_retention_and_subject_lifecycle_plan: true
  require_safe_telemetry: true
  require_evidence_scope_and_version: true
  review_triggers:
    - NEW_FIELD
    - NEW_COLLECTION_POINT
    - SDK_OR_MODEL_CHANGE
    - NEW_RECIPIENT_OR_SUBPROCESSOR
    - PURPOSE_CHANGE
    - CLASSIFICATION_CHANGE
    - RETENTION_OR_HOLD_CHANGE
    - DATA_SUBJECT_REQUEST
    - INCIDENT
    - BACKUP_RESTORE
~~~

### 25.1. YAML should be validated both syntactically and semantically

A schema/linter can check **purposeRef uniqueness, approved field existence, owner assignment, recipientRef, valid operations, requiredReviewRefs, expiry/version compatibility**. However, a linter does not prove **actual emitted payloads or effective DB privileges**.

### 25.2. Clients must not self-grant purpose

A client sending `purposeRef=approved_transaction_evidence` has no right to read an invoice without **trusted identity, role, case, approved operation, and current policy**. The purpose registry must bind to the authorization service rather than serving as an optional logging label.

### 25.3. Runtime scope must be consistent

Versions of the data contract, implementation, and evidence must match. A DTO V2 passing tests does not prove production deployed V2; remote SDK config or alternate consumers may differ. State **environment, deployment hash/config version, observation time, and exclusions** explicitly.

### 25.4. Approval and verification do not share the same authority

Owners approve business purpose; engineering enforces; verifiers check. YAML does not grant legal authority or serve as a legal basis. Decision refs require **trusted writers/ACLs and auditing**.

## 26. PostgreSQL: Purpose catalog, data flow bindings, and evidence

A purpose record should not be just a String inside each service. A **catalog read model** can link purposes to processing paths, recipients, and evidence. The SQL below is an illustrative schema, not a complete production migration.

### 26.1. Purpose decisions and bindings

~~~sql
CREATE TABLE governance_purpose (
    purpose_ref         TEXT NOT NULL,
    purpose_version     BIGINT NOT NULL,
    statement           TEXT NOT NULL,
    owner_role_ref      TEXT NOT NULL,
    approval_state      TEXT NOT NULL,
    policy_ref          TEXT NOT NULL,
    effective_from      TIMESTAMPTZ,
    review_due_at       TIMESTAMPTZ,
    PRIMARY KEY (purpose_ref, purpose_version),
    CHECK (purpose_version > 0),
    CHECK (approval_state IN (
      'PROPOSED','REVIEW_REQUIRED','APPROVED',
      'SUSPENDED','RETIRED'
    ))
);

CREATE TABLE governance_purpose_binding (
    binding_ref         TEXT PRIMARY KEY,
    purpose_ref         TEXT NOT NULL,
    purpose_version     BIGINT NOT NULL,
    asset_ref           TEXT NOT NULL,
    actor_role_ref      TEXT NOT NULL,
    operation_ref       TEXT NOT NULL,
    field_contract_ref  TEXT NOT NULL,
    row_scope_ref       TEXT NOT NULL,
    recipient_ref       TEXT,
    implementation_ref  TEXT,
    implementation_version TEXT,
    binding_state       TEXT NOT NULL,
    FOREIGN KEY (purpose_ref, purpose_version)
      REFERENCES governance_purpose(
        purpose_ref, purpose_version
      )
);

CREATE TABLE governance_purpose_evidence (
    evidence_ref        TEXT PRIMARY KEY,
    binding_ref         TEXT NOT NULL
                         REFERENCES governance_purpose_binding(binding_ref),
    test_case_ref       TEXT NOT NULL,
    environment_ref     TEXT NOT NULL,
    implementation_version TEXT NOT NULL,
    result_code         TEXT NOT NULL,
    observation_method_ref TEXT NOT NULL,
    observed_at         TIMESTAMPTZ NOT NULL,
    limitation_ref      TEXT,
    CHECK (result_code IN (
        'PASS','FAIL','PARTIAL','UNKNOWN','SKIPPED'
    ))
);
~~~

### 26.2. Finding bindings without implementation

~~~sql
SELECT b.binding_ref, b.purpose_ref, b.asset_ref,
       b.operation_ref, b.recipient_ref
FROM governance_purpose_binding AS b
JOIN governance_purpose AS p
  ON p.purpose_ref = b.purpose_ref
 AND p.purpose_version = b.purpose_version
WHERE p.approval_state = 'APPROVED'
  AND (
      b.implementation_ref IS NULL
      OR b.implementation_version IS NULL
      OR b.binding_state IN (
          'REVIEW_REQUIRED','IMPLEMENTATION_PENDING'
      )
  );
~~~

This is a **triage query** for known bindings; it does not discover **shadow SDK collectors, unregistered event consumers, or uncataloged obligations**.

### 26.3. Finding bindings lacking a PASS for the exact implementation

~~~sql
SELECT b.binding_ref, b.purpose_ref,
       b.asset_ref, b.implementation_version
FROM governance_purpose_binding AS b
WHERE NOT EXISTS (
    SELECT 1
    FROM governance_purpose_evidence AS e
    WHERE e.binding_ref = b.binding_ref
      AND e.result_code = 'PASS'
      AND e.implementation_version =
          b.implementation_version
);
~~~

This query is only **screening** and does not assess **environment, required test suite completeness, evidence freshness, target/field scope, signatures, or other fail cases**. A PASS in sandbox is not automatically enough for production.

### 26.4. Finding purposes past their review due date

~~~sql
SELECT purpose_ref, purpose_version,
       owner_role_ref, approval_state
FROM governance_purpose
WHERE approval_state = 'APPROVED'
  AND review_due_at IS NOT NULL
  AND review_due_at < CURRENT_TIMESTAMP
ORDER BY review_due_at;
~~~

Being past review does not automatically mean data must be deleted immediately; it requires **policy-driven review/expiry semantics**. Never use this database query to run mass deletes or auto-grant new permissions.

### 26.5. Protecting governance metadata

Even purposeRef, assetRef, and workflow evidence can reveal organization structure and data flows. The registry needs **ACLs, limited writers, change history, retention, and metadata-only logging**, avoiding raw customer records, credentials, or health/identity docs in the ledger.

## 27. Java 17: Enforcing purpose before querying status

The Spring Boot-style Java domain service example below illustrates **binding an approved purpose with an authenticated actor and resource**, then returning only a minimal DTO. This is a **design skeleton**, not a complete production security endpoint.

### 27.1. Records and ports

~~~java
import java.time.Instant;
import java.util.Optional;
import java.util.Set;

record TrustedActor(
        String authenticatedActorRef,
        String authenticatedTenantRef,
        Set<String> effectiveRoleRefs) {}

record ApprovedPurpose(
        String purposeRef,
        long version,
        boolean active,
        Set<String> allowedOperations) {}

record AuthorizedShipment(
        String shipmentRef,
        String tenantRef,
        String partnerShipmentRef,
        String assignmentRef) {}

record StatusProjection(
        String partnerShipmentRef,
        String status,
        Instant occurredAt) {}

record PartnerStatusResponse(
        String partnerShipmentRef,
        String status,
        Instant occurredAt) {}

interface PurposeCatalog {
    Optional<ApprovedPurpose> current(String purposeRef);
}

interface ShipmentAuthorizer {
    Optional<AuthorizedShipment> resolve(
        TrustedActor actor,
        String shipmentRef,
        String purposeRef);
}

interface StatusProjectionRepository {
    Optional<StatusProjection> load(
        AuthorizedShipment authorized);
}
~~~

### 27.2. Service checking purpose and resource scope

~~~java
import java.util.Optional;

public final class StatusPurposeService {
    public static final String PURPOSE =
            "shipment_status_sync";
    public static final String OPERATION =
            "READ_STATUS";

    private final PurposeCatalog purposes;
    private final ShipmentAuthorizer authorizer;
    private final StatusProjectionRepository repository;

    public StatusPurposeService(
            PurposeCatalog purposes,
            ShipmentAuthorizer authorizer,
            StatusProjectionRepository repository) {
        this.purposes = purposes;
        this.authorizer = authorizer;
        this.repository = repository;
    }

    public PartnerStatusResponse getStatus(
            TrustedActor actor,
            String shipmentRef) {

        if (actor == null
                || actor.authenticatedActorRef() == null
                || actor.authenticatedTenantRef() == null
                || shipmentRef == null) {
            throw new SecurityException("UNTRUSTED_CONTEXT");
        }

        ApprovedPurpose policy = purposes.current(PURPOSE)
            .orElseThrow(() -> new SecurityException(
                "PURPOSE_NOT_APPROVED"));

        if (!policy.active()
                || !policy.allowedOperations().contains(OPERATION)) {
            throw new SecurityException(
                "OPERATION_OUTSIDE_PURPOSE");
        }

        AuthorizedShipment resource =
            authorizer.resolve(actor, shipmentRef, PURPOSE)
                .orElseThrow(() -> new SecurityException(
                    "RESOURCE_NOT_AUTHORIZED"));

        if (!actor.authenticatedTenantRef()
                .equals(resource.tenantRef())) {
            throw new SecurityException(
                "TENANT_SCOPE_MISMATCH");
        }

        StatusProjection row = repository.load(resource)
            .orElseThrow(() -> new SecurityException(
                "NOT_FOUND_OR_NOT_AUTHORIZED"));

        return new PartnerStatusResponse(
            row.partnerShipmentRef(),
            row.status(),
            row.occurredAt());
    }
}
~~~

### 27.3. Why not accept purposeRef from the client?

In this example, the purpose is **bound to the approved endpoint/use case**. If a service handles multiple purposes, purpose selection must be **authenticated/authorized by workload and operation**, never trusting a query/body string. The current catalog must be an **authoritative source** with designed cache/version/expiry handling.

### 27.4. Boundaries not covered by the example

- **Authentication implementation** and token/session validation.
- Role/partner/grant/tenant/resource assignment in a real system.
- Operation authority under current delegated grants.
- Approved legal/policy applicability.
- DB column/row grants, SQL query implementation, and caching.
- Recipient-specific outbound egress policies and webhook DTOs.
- Exceptions/legal holds, concurrency, and auditing/monitoring.
- Multi-region/provider state, TTL, purpose version egress.
- Error sanitization and rate limiting.

Do not treat the sample service as production-ready merely because it uses immutable records and security exceptions.

### 27.5. Attaching Spring Boot annotations at the outer layer

A controller should obtain a **validated `TrustedActor` from `SecurityContext`**, invoke the service, and return a DTO. Do not allow arbitrary JSON requests to pass `authenticatedTenantRef` or `effectiveRoleRefs`. Integration tests must prove corresponding **real HTTP serialization, identity provider bindings, and repository projections**.

## 28. JUnit: Positive and negative tests for the purpose gate

A gate must prove both that **the right purpose works** and that **wrong purposes/actors/tenants are rejected**. The tests below use Java 17/JUnit Jupiter and records from Section 27, mocking ports for clarity.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class StatusPurposeServiceTest {

    private TrustedActor actor() {
        return new TrustedActor(
            "SYN-USER-A",
            "SYN-TENANT-A",
            Set.of("AUTHORIZED_STATUS_VIEWER"));
    }

    private ApprovedPurpose approved() {
        return new ApprovedPurpose(
            StatusPurposeService.PURPOSE,
            3L, true,
            Set.of(StatusPurposeService.OPERATION));
    }

    @Test
    void approvedPurposeReturnsMinimalFields() {
        PurposeCatalog catalog = ref ->
            Optional.of(approved());

        ShipmentAuthorizer auth = (actor, shipment, purpose) ->
            Optional.of(new AuthorizedShipment(
                shipment, "SYN-TENANT-A",
                "SYN-PARTNER-041", "SYN-ASSIGNMENT-A"));

        StatusProjectionRepository db = scope ->
            Optional.of(new StatusProjection(
                "SYN-PARTNER-041", "IN_TRANSIT",
                Instant.parse("2026-11-30T09:00:00Z")));

        var result = new StatusPurposeService(
            catalog, auth, db).getStatus(
                actor(), "SYN-SHIPMENT-A-041");

        assertEquals("IN_TRANSIT", result.status());
        assertEquals(3,
            PartnerStatusResponse.class.getRecordComponents().length);
    }

    @Test
    void unapprovedPurposeNeverQueriesData() {
        PurposeCatalog catalog = ref -> Optional.empty();
        ShipmentAuthorizer shouldNotRun = (a, s, p) -> {
            fail("authorization should not run");
            return Optional.empty();
        };
        StatusProjectionRepository db = scope -> {
            fail("data query should not run");
            return Optional.empty();
        };

        var service = new StatusPurposeService(
            catalog, shouldNotRun, db);

        assertThrows(SecurityException.class, () ->
            service.getStatus(
                actor(), "SYN-SHIPMENT-A-041"));
    }

    @Test
    void wrongTenantDeniedBeforeQuery() {
        PurposeCatalog catalog = ref ->
            Optional.of(approved());

        ShipmentAuthorizer auth = (a, s, p) ->
            Optional.of(new AuthorizedShipment(
                s, "SYN-TENANT-B",
                "SYN-PARTNER-B-041", "SYN-ASSIGNMENT-B"));

        StatusProjectionRepository db = scope -> {
            fail("wrong-tenant DB query must not run");
            return Optional.empty();
        };

        var service = new StatusPurposeService(
            catalog, auth, db);

        assertThrows(SecurityException.class, () ->
            service.getStatus(
                actor(), "SYN-SHIPMENT-B-041"));
    }

    @Test
    void wrongOperationCannotReuseApprovedPurpose() {
        PurposeCatalog catalog = ref ->
            Optional.of(new ApprovedPurpose(
                StatusPurposeService.PURPOSE,
                3L, true,
                Set.of("ANALYZE_AGGREGATE")));

        ShipmentAuthorizer auth = (a, s, p) -> {
            fail("resource auth must not run");
            return Optional.empty();
        };
        StatusProjectionRepository db = scope -> Optional.empty();

        var service = new StatusPurposeService(
            catalog, auth, db);

        assertThrows(SecurityException.class, () ->
            service.getStatus(
                actor(), "SYN-SHIPMENT-A-041"));
    }

    @Test
    void suspendedPurposeCannotBeUsed() {
        PurposeCatalog catalog = ref ->
            Optional.of(new ApprovedPurpose(
                StatusPurposeService.PURPOSE,
                3L, false,
                Set.of(StatusPurposeService.OPERATION)));
        ShipmentAuthorizer auth = (a, s, p) -> Optional.empty();
        StatusProjectionRepository db = scope -> Optional.empty();

        var service = new StatusPurposeService(
            catalog, auth, db);

        assertThrows(SecurityException.class, () ->
            service.getStatus(
                actor(), "SYN-SHIPMENT-A-041"));
    }
}
~~~

### 28.1. What do these tests prove?

They prove the logic that **the purpose must be active, the operation correct, authorization/resource tenant matching, and DTO minimal** within unit test scope. They do not test **Spring SecurityContext, actual SQL grants, Kafka payloads, serializers, APM, remote SDKs, or vendors**.

### 28.2. Follow-up integration tests

- HTTP controller obtains a trusted principal rather than request claims.
- Real repository queries only allowed columns/rows under the right DB role.
- JSON responses contain no extra/nested PII, even after schema migrations.
- Error/trace logs contain no raw contact info or fake auth tokens.
- Broker events and partner webhooks enforce the same approved purpose/contract.
- Cross-tenant actors A/B sharing the same localOrderRef are blocked.
- Old links/permissions after revocation face effective denial.
- Current purpose policies after changes/replays are rechecked.

### 28.3. Do not use production data in purpose testing

Use synthetic markers, test fixtures, and isolated sinks; never copy raw customer profiles or real credentials into CI logs/artifacts. The **testing** purpose itself also needs data minimization and lifecycle management.

### 28.4. Why is no build run at this step?

This lesson is in **STEP 4 writing Markdown knowledge**, not a request to modify production code or run Gradle/Java. The snippets are illustrative examples needing evaluation in subsequent subject-matter QA. Do not claim they have been built/tested in a real environment.

## 29. Production E2E: Test oracle independent of policy implementation

A unit test calling `isPurposeAllowed()` and using the function's own output as the expected value only proves **the function agrees with itself**. E2E readiness needs an independent oracle derived from the **approved purpose/field/recipient matrix**, paired with synthetic fixtures and test sinks.

### 29.1. Sample fixture set

~~~yaml
fixtureSetRef: SYN-PURPOSE-PRODUCTION-GATE-V4
sourceDataUsed: false
liveRecipientsAllowed: false

tenants:
  - tenantRef: SYN-TENANT-A
    accountRef: SYN-ACCOUNT-A
  - tenantRef: SYN-TENANT-B
    accountRef: SYN-ACCOUNT-B

shipments:
  - resourceRef: SYN-SHIPMENT-A-041
    localOrderRef: "041"
    tenantRef: SYN-TENANT-A
    status: IN_TRANSIT
    contactMarker: SYN-CONTACT-A
    assignmentRef: SYN-ASSIGNMENT-A
  - resourceRef: SYN-SHIPMENT-B-041
    localOrderRef: "041"
    tenantRef: SYN-TENANT-B
    status: DELIVERED
    contactMarker: SYN-CONTACT-B
    assignmentRef: SYN-ASSIGNMENT-B

approvedStatusFields:
  - partnerShipmentRef
  - status
  - occurredAt

deniedDataCategories:
  - personal_contact
  - precise_location
  - raw_delivery_note
  - credential

testSinks:
  - SYN-STATUS-PARTNER-SINK
  - SYN-ANALYTICS-SINK
  - SYN-APM-LOG-SINK
  - SYN-KAFKA-TOPIC
  - SYN-SUPPORT-VENDOR-SANDBOX
  - SYN-RESTORE-ISOLATED
~~~

Use fictional synthetic markers and network isolation—never send test SMS/email to real people or store production JWTs in test artifacts.

### 29.2. Stratifying tests by boundary

| Level | Test | Proof limitation |
| --- | --- | --- |
| Unit | Purpose state, operation, and scope decisions accurate | Unaware of runtime transport |
| Contract | DTO/schema has only approved fields | Unaware of actual SQL overfetch |
| DB integration | Right role + tenant/column projection | Blind to APM/SDK |
| API E2E | Trusted principal, actual response bytes | Blind to broker/vendor unless probed |
| SDK E2E | Remote config, network request fields | Vendor retention remains unknown |
| Broker integration | Key/header/body/ACL/replay | Does not prove BI index |
| Vendor sandbox | Recipient scope and status callback | Not all prod subprocessors |
| Log/APM capture | Sensitive synthetic marker absent | Scanner coverage has limits |
| Retention E2E | Per-target lifecycle, holds, no resurrection | Not every physical snapshot |
| Restore drill | Current policy reconciled before serving | Other DR regions may differ |

### 29.3. Positive tests matter too

A policy denying every request “leaks no data” yet breaks delivery functionality. Test that **authorized partners receive the right status**, **assigned couriers receive operational minimums when needed**, and **legitimate restricted evidence remains accessible only to the proper reviewer**.

### 29.4. Negative tests should attempt purpose violations

- Authenticated request for an unapproved purpose/action.
- Tenant B sharing the same localOrderRef as A.
- Consumer self-declaring role/purposeRef to escalate privileges.
- Data contract adding an optional sensitive nested field.
- SDK offline queue flushing events after withdrawal/restriction.
- New vendor/project absent from recipient catalog.
- Report query reading raw contact column.
- APM logging a fake authorization token on an error path.
- Backup restore serving an old contact.
- User B downloading A's export link.

### 29.5. Evidence must accompany version and environment

A local mock PASS does not prove the production service; testing V2 does not prove deployment V3. Record **purposeVersion, schemaVersion, deployment/SDK config, environment, target, observation window, test method, status, and limitations**.

## 30. Release evidence packet: Minimum documentation for reviewer decisions

Instead of sharing full production records, build an **evidence packet containing metadata and references**, enabling data owners or release reviewers to trace how decisions were enforced.

### 30.1. Sample evidence packet

~~~json
{
  "releaseRef": "SYN-STATUS-RELEASE-V3",
  "featureRef": "PARTNER-STATUS-SYNC",
  "serviceRef": "SHIPMENT-PLATFORM",
  "purposeRef": "shipment_status_sync",
  "purposeVersion": 3,
  "purposeDecisionRef": "SYN-PURPOSE-APPROVAL-041",
  "applicabilityReviewRef": "SYN-APPLICABILITY-041",
  "dataContractRef": "PARTNER-STATUS-V2",
  "assetRef": "SHIPMENT-STATUS-DATASET",
  "ownerAssignmentRef": "LOGISTICS-OWNER-V5",
  "recipientRef": "SYN-STATUS-PARTNER",
  "expectedFields": [
    "partnerShipmentRef",
    "status",
    "occurredAt"
  ],
  "allowedOperation": "SHARE_STATUS",
  "retentionPolicyRef": "STATUS-EVENT-LIFECYCLE",
  "implementationRef": "SHIPMENT-PRODUCER-V3",
  "testRunRef": "SYN-PURPOSE-E2E-RUN-041",
  "evidenceRefs": [
    "SYN-EVIDENCE-API-041",
    "SYN-EVIDENCE-EGRESS-041",
    "SYN-EVIDENCE-AUTHZ-041"
  ],
  "knownLimitations": [
    "VENDOR-HISTORICAL-COPY-NOT-ASSESSED"
  ],
  "readinessState": "PARTIAL",
  "requiredFollowUpOwnerRef": "VENDOR-DATA-CUSTODIAN"
}
~~~

All entries are synthetic governance metadata. Never put **raw recipient phones, case descriptions, bearer tokens, unredacted request bodies, or full exported files** into the packet.

### 30.2. Minimum evidence record

| Field | Why needed |
| --- | --- |
| evidenceRef and testRunRef | Trace back to actual test |
| requirement/purpose/controlRef | Know which objective was tested |
| targetRef/recipientRef | Know whether test covered the right boundary |
| implementationVersion | Prevent reusing proof for wrong version |
| environmentRef | Local/staging/prod-safe scope |
| testMethodRef | Unit/E2E/network/DB/restore |
| expected/observed outcome | PASS/FAIL per oracle |
| observedAt | Freshness |
| coverageLimitations | Unobserved paths/formats/vendors |
| reviewerRef | Who verified and under what authority |
| remediationFindingRef | Who owns unfulfilled items |

### 30.3. Evidence may suffice for one target yet not the whole flow

An API test returning the right fields can be **VERIFIED_FOR_API**. If the SaaS fails to provide evidence on historical archives, **full integration remains PARTIAL**. Never offset a missing target with PASS test counts from another target.

### 30.4. Traceability prevents lost ownership

Each finding should have **purposeRef, asset/recipient/targetRef, ownerRef, and next action**. If a new pipeline appears without an owner, the release gate must escalate instead of silently dropping the target from the coverage denominator.

### 30.5. Evidence retention must also follow purpose

Governance evidence may need retention for auditing per rules, yet not indefinitely by default. Set **metadata ACL/retention, restricted forensic vaults when needed, and safe metrics**; never turn release records into another raw data lake.

## 31. CI/CD gates: Purpose must be re-checked when code/config changes

A purpose defined and approved at design time can lose alignment when **schemas add fields, SDKs upgrade, ETL expands, vendors switch providers, or operational modes shift**. The production checklist needs automation to detect changes and trigger appropriately scoped reviews.

### 31.1. Change-trigger matrix

| Change | Gate/test required |
| --- | --- |
| REST DTO adds property | Field-purpose matrix and JSON contract |
| ORM query adds join/SELECT * | Actual column/row access review |
| DB/RLS/IAM role changes | Wrong-tenant and effective role probes |
| Kafka event adds header/key field | Event contract + consumer scope |
| CDC source adds sensitive column | Raw lane/BI recipient review |
| New mobile analytics SDK | Autocapture and destination tests |
| Remote session replay flag | Purpose/necessity and redaction proof |
| Add AI retrieval tool | Tool/Purpose ACL and prompt test |
| Switch AI provider/region | Recipient/data handling review |
| New CRM or subprocessor | Third-party purpose/field/retention |
| Logs/APM enable body tracing | Fake PII/credential test |
| Retention/hold policy update | Target lifecycle and exception checks |
| Data subject flow change | Current purpose/subject decision tests |
| Backup restore/migration | Reconciliation and access tests |
| Ownership change | Approval/delegation revalidation |
| Purpose semantics change | New decision/version/migration |

### 31.2. Illustrative pipeline

~~~mermaid
flowchart TD
    A[PR / schema / SDK / vendor change] --> B[Detect affected assets and collectors]
    B --> C[Resolve purposeRef and owner]
    C --> D{Current purpose/field/recipient approval?}
    D -->|No| E[Review and block risky new processing]
    D -->|Yes| F[Run synthetic contract/security tests]
    F --> G{Actual results pass?}
    G -->|No| H[No-go or scoped remediation]
    G -->|Yes| I[Controlled canary]
    I --> J[Check runtime-safe data drift signals]
    J --> K[Record evidence and release decision]
~~~

### 31.3. Linting is a starting point, not final proof

A schema policy linter can check **missing purposeRef, unknown owner, invalid field category, unapproved recipientRef, expired exceptions, missing tests**, yet cannot detect an SDK emitting requests via runtime config or hidden PDF text. Integration/E2E probes are necessary.

### 31.4. When the gate service is unavailable

If the purpose catalog/policy evaluator fails, never default all operations to **ALLOW**. Define **risk-based fail-safe behavior**: deny new sensitive exports, restrict optional telemetry, queue safe work, degraded UI, or escalate, while avoiding destructive actions that lose valid data.

### 31.5. Rollbacks are risky changes

Rolling back an old SDK can re-enable autocapture; rolling back a schema/worker can emit full entities; restoring an old snapshot can resurrect contacts. Pipelines need **rollback preflight + current purpose policy enforcement**, not just forward deploy tests.

## 32. Production monitoring: Detecting purpose drift post-release

Approved purpose and pre-production PASS tests do not prevent remote SDK configs, consumer drift, or shadow processing months later. Runtime monitoring should track **new data paths, field categories, recipients, and grant changes**, without collecting raw PII solely for monitoring.

### 32.1. Telemetry signals to monitor

| Signal | Risk to purpose | Action |
| --- | --- | --- |
| Unknown field category at status egress | Field necessity drift | Block/review |
| New SaaS endpoint/account | Unapproved recipient | Egress restriction and triage |
| SDK autocapture flag changed | New collection path | Validate purpose/scope |
| New BI raw table subscription | Purpose reuse | Owner review |
| New Kafka consumer/topic | Copy/recipient expansion | Update lineage and contract |
| Elevated DB role bulk read | Access beyond purpose | Investigate effective grant |
| DLP alerts for contact in logs | Excess telemetry | Contain and test |
| Document vector index new source | New derived purpose | Classification and lifecycle |
| Retention job overdue/failed | Data retained past purpose end | Remediation |
| Deletion event replay conflict | Old data resurrected | Current decision guard |
| Vendor callback pending | Unverified processing | Owner follow-up |
| Backup restore without gate check | Serving old data | Isolate until reconciled |
| Purpose approval expired/owner vacant | Invalid authorization | Suspend/review |

### 32.2. Safe metrics example

~~~json
{
  "serviceRef": "SHIPMENT-SERVICE",
  "purposeRef": "shipment_status_sync",
  "purposeVersion": 3,
  "controlRef": "CTRL-STATUS-MIN-EGRESS",
  "fieldCategory": "personal_contact",
  "unexpectedFieldCount": 1,
  "decision": "REJECT_AND_REVIEW",
  "configVersion": "PRODUCER-V3",
  "evidenceRef": "SYN-OBS-041"
}
~~~

Raw phone numbers need not be logged to know a contract was violated. If alerts include matched strings, the observability pipeline itself becomes an excess data store.

### 32.3. Zero alerts can be a monitoring blind spot

An offline scanner or encrypted/unsupported format can yield zero findings. Dashboards must display **collector health, coverage fraction, unscannable targets, implementation version, and freshness**, rather than treating “no alerts” as proof of system-wide compliance.

### 32.4. Metrics do not replace actual target evidence

A dashboard showing 100% policies with owners may hold accurate metadata while saying nothing about an SDK leaking phones out of scope. Maintain two metric groups: **governance coverage** and **operating effectiveness**, plus residual UNKNOWNs.

### 32.5. Review loop

New fields, purposes, recipients, classifications, data subject requests, incidents, backup restores, and vendor changes must send the **purpose decision back into review**. Avoid auto-updating allowlists from live traffic just to silence alerts without asking owners.

## 33. Negative scenarios: Purpose gaps usually hide in secondary paths

A feature with a clear purpose can still leak if **alternate endpoints, error handlers, batch jobs, caching, SDKs, or old grants** do not enforce the same policy. Use **threat-model-driven** negative cases.

### 33.1. Scenario table to test

| Scenario | Expected outcome |
| --- | --- |
| API missing purposeRef | Do not fallback to generic ALLOW |
| Client self-declares another purposeRef | Authorize via trusted policy |
| Client sends B's tenantRef | No cross-tenant access |
| Valid employee role on wrong case | Deny wrong-purpose/resource |
| Partner status requests full profile | Reject or narrower DTO |
| Batch export uses status purpose | Operation not authorized |
| Unknown nested JSON property | Strict field contract enforced |
| BI role reads base contact table | Effective column/role deny |
| SDK error captures raw form input | No raw PII at vendor sink |
| Kafka key/header contains phone | Contract FAIL |
| New CDC consumer lacks purpose | Missing mapping and denied access |
| Offline event after withdrawal/restriction | Current policy applied |
| AI tool reads unrelated ticket | Tool ABAC and tenant deny |
| Internal prompt contains raw ID proof | Input minimization finding |
| New vendor subprocessor unreviewed | New transfer held |
| Export link A used by B | Effective recipient deny |
| DLP scanner unavailable | UNKNOWN/approved fail behavior |
| Backup restores old contact | Current decisions reconciled |
| Old purposeRef after retirement | No new processing |
| Source deleted, search index still queryable | Incomplete lifecycle status |

### 33.2. Do not use “deny all” as an oracle

Legitimate operational features must continue working. **Customer A views order A's status**, couriers with valid assignments receive minimal contact if needed, and records under approved holds remain preserved in restricted contexts. Purpose gates must balance **privacy, integrity, authorization, and availability**.

### 33.3. Test actual control behavior

Middleware returns 403 while the upstream gateway logged raw JSON: purpose collection minimization still FAILS at the log target. API DTO omits phone while the Kafka producer serializes full OrderEntity: status output PASSES while event egress FAILS.

### 33.4. Assertions should measure outcomes, not API names

A test named `should_not_share_pii` that only asserts HTTP 200 is not a protection test. Use **test sink bytes, decoded artifacts, role/row probes, target cleanup verifications, and explicit PASS/FAIL criteria**.

## 34. Incident/runbook when purpose is wrong, missing, or drifted

When production reveals data processing outside approved purposes, distinguish **sandbox defects, suspected new collection, confirmed external disclosure, and historical copies**. A key runbook goal is stopping new flows, scoping impact, and remediating consequences without introducing additional raw PII into evidence.

### 34.1. Triage and containment

1. **Finding:** Record safe findingRef, service, purposeRef/version, suspected data category, and boundary.
2. **Determine scope:** Actors, tenants, fields/records, purpose, recipients, time window, source/derived copies.
3. **Verify ownership:** Current data owner, custodian, security/privacy/incident lead.
4. **Contain new data movement:** Disable SDK autocapture, block egress, revoke grants, stop risky retries or exporters.
5. **Protect evidence:** Metadata-only tickets; raw only inside an approved restricted vault if strictly needed.
6. **Assess actual exposure:** Safe sink/forensic evidence and provider receipts; do not guess from alerts.
7. **Check applicability:** Privacy/legal/vendor/records review as required by policy.
8. **Inventory recipients/copies:** Databases, Kafka/DLQs, logs/APM, BI, AI, support SaaS, backups.
9. **Fix at source:** DTO allowlist, field projection, authz, SDK config, provider routing.
10. **Handle historical copies:** Target-specific retention/restriction/deletion and provider follow-up.
11. **Revalidate approved purpose:** Data categories, future use, alternatives, and owner decision.
12. **Run regression:** Synthetic wrong-tenant, extra field, old links, restore/replay.
13. **Update release evidence:** Version, outcome, owner, limitations.
14. **Evaluate notifications:** Per applicable rules and authority; never invent deadlines/thresholds.
15. **Prevent recurrence:** CI/change triggers and runtime monitoring coverage.
16. **Close truthfully:** VERIFIED_FOR_SCOPE, PARTIAL, UNKNOWN, or approved exception per evidence.

### 34.2. Illustrative finding record

~~~json
{
  "findingRef": "SYN-PURPOSE-FINDING-041",
  "purposeRef": "shipment_status_sync",
  "purposeVersion": 3,
  "assetRef": "SHIPMENT-STATUS-EVENT",
  "collectorRef": "MOBILE-ANALYTICS-V4",
  "recipientRef": "SYN-ANALYTICS-SINK",
  "problemCategory": "UNAPPROVED_DATA_CATEGORY",
  "fieldCategory": "personal_contact",
  "riskState": "UNDER_REVIEW",
  "evidenceRef": "SYN-RESTRICTED-EVID-041",
  "ownerRoleRef": "LOGISTICS-DATA-OWNER",
  "remediationState": "SOURCE_EGRESS_BLOCKED",
  "historicalCopyState": "UNKNOWN"
}
~~~

No real phone, user document, token, or raw request appears in the JSON. **SOURCE_EGRESS_BLOCKED** does not mean historical vendor copies have been addressed.

### 34.3. Neither auto-escalate findings to breaches nor deny breaches

A synthetic CI test failure may be a lab defect. A production vendor receiving out-of-scope customer contacts may require incident assessment and further duties. Authorized personnel must judge severity based on **actual facts, applicable law/contracts, and risk**, not a generic label.

### 34.4. Recovery must not reopen old purposes

A hotfix rollback stopping APM capture while replaying old code that emits raw bodies must be blocked by the **current contract/policy version**. Restoring an old database must reconcile restrictions/deletions before serving.

### 34.5. Multi-layered reporting

Reports may record **new SDK outbound capture fixed** while **legacy vendor archive remains unresolved**. Never use one RESOLVED status to mask unresolved targets and historical paths.

## 35. Exceptions, deadlines, and decisions when unready

Legacy systems or processors may lack full restriction/deletion/update capabilities, yet that is no reason for the purpose gate to auto-mark PASS. An exception must be **properly scoped, approved by authority, paired with mitigations, review milestones, and verifiable outcomes**.

### 35.1. Conditional exception template

~~~yaml
exceptionRef: SYN-PURPOSE-EXCEPTION-041
purposeRef: shipment_status_sync
affectedImplementationRef: LEGACY-PARTNER-PRODUCER-V1
reasonCode: LEGACY_SCHEMA_NOT_YET_MIGRATED
affectedScope:
  assetRef: SHIPMENT-STATUS-DATASET
  allowedTenantScopeRef: SYN-PILOT-TENANTS
  recipientRef: RESTRICTED-TEST-PARTNER-SINK
  operation: SHARE_STATUS
ownerRoleRef: LOGISTICS-DATA-OWNER
reviewAuthorityRef: DATA-SECURITY-REVIEW
compensatingControls:
  - NO_LIVE_CUSTOMER_RECIPIENTS
  - BOUNDED_SYNTHETIC_TEST_TRAFFIC
  - EGRESS_SCHEMA_GATE
  - SECOND_APPROVAL_BEFORE_EXPANSION
remediationRef: MIGRATE-TO-STATUS-DTO-V2
expiryDecisionRef: TIMEBOUND_EXCEPTION_REQUIRED
currentStatus: REVIEW_REQUIRED
verificationState: NOT_VERIFIED
~~~

This is an **inactive fictional record**: it lacks an explicit effective expiry/approval and remains REVIEW_REQUIRED. Never use it to authorize live transfers while the implementation still emits full entities.

### 35.2. Conditions to consider an exception

- Does the actual data processed/planned have a **defined purpose and applicable conditions**?
- Can we **avoid collecting/sending sensitive fields** while awaiting remediation?
- Are **tenants, volume, purpose, duration, recipients, and actors** bounded?
- Do compensating controls actually reduce the risk or merely emit alerts?
- Who approves under **decision rights/SoD/owner delegation**?
- Is there a remediation plan, due/review trigger, and monitoring?
- Is there an immediate revocation option if out-of-scope egress occurs?
- Are there positive/negative tests for the exception and termination conditions?
- Is there a way to report **PARTIAL, FAILED, or UNKNOWN** instead of fake VERIFIED?

### 35.3. Deadlines come from authoritative rule sources

Do not impose one universal legal timeframe or enterprise SLA for all purposes/retentions/DSRs. Where deadlines are needed, record **policyRef, jurisdiction/contract applicability, calendar/timezone rules, owner, and escalation**, using an injected Clock in tests.

### 35.4. Never open exceptions just to “make CI green”

If CI catches a cross-tenant leak or raw contacts hitting public analytics sinks, flipping status to `approved_exception` to bypass the gate without reducing risk is inappropriate. A **NO-GO/containment** decision may be the right outcome.

### 35.5. Distinguish release scope from historical cleanup

A release might open only a **synthetic pilot** while production live rollout remains locked. Pilot test evidence must not be recorded as production verified. Historical vendor copies must also stay in the inventory even when release scope is narrower.

## 36. Case study: Production gate for “Shipment Status Intelligence”

### 36.1. Hypothetical system context

A delivery platform uses Spring Boot, PostgreSQL, mobile courier app, Kafka/CDC, object storage, CRM SaaS, BI warehouse, and an AI assistant. Product wants to build three features:

1. **Customer Status Lookup** — authenticated customers check status of their own orders.
2. **Partner Status Sync** — assigned partners receive status updates.
3. **On-time Analytics** — dashboard of on-time delivery rates by zone and week.

The backend currently has a raw OrderEntity containing **recipientPhone, fullDeliveryAddress, exactGPS, deliveryNote, paymentRef, and proofDocumentRef**. An initial proposal shared the full entity across all three “to avoid writing DTOs and make future AI easier”.

### 36.2. Hypothetical approved purpose mapping

| Use case | PurposeRef | Output | Minimum data |
| --- | --- | --- | --- |
| Customer views order | customer_status_lookup | Status of authorized shipment | Status, timestamp, scoped ref |
| Partner sync | shipment_status_sync | Status webhook and event time | PartnerShipmentRef, status, occurredAt |
| Quality BI | delivery_quality_analytics | On-time counts per zone/time | Zone, statusCategory, timeBucket, count |
| Courier executing delivery | active_delivery_fulfillment | Assigned delivery task | Scoped contact/address when needed |
| Transaction evidence | approved_transaction_evidence | Restricted records preservation | Only policy-approved evidence |

There is no default “customer_data_reuse” purpose across all actors. These use cases carry distinct **owners, recipients, permissions, precision, retention, and applicability decisions**.

### 36.3. Implementation diagram

~~~mermaid
flowchart TD
    A[Trusted identity and request] --> B[Purpose + resource authorization]
    B --> C[Minimal Spring Boot service/query]
    C --> D[Customer status DTO]
    C --> E[Partner status DTO/event]
    C --> F[Aggregated BI view]
    E --> G[Approved partner webhook]
    E --> H[Kafka scoped status topic]
    F --> I[Internal BI dashboard]
    J[Restricted transaction evidence] --> K[Authorized evidence reviewer]
    L[Data owner and policy catalog] --> B
    L --> C
    M[Safe telemetry metadata] --> C
    N[Retention and current lifecycle decisions] --> C
    N --> H
    N --> J
~~~

### 36.4. Release preflight steps

1. **Product owner** writes 3 business outputs rather than generic “data analytics”.
2. **Steward** builds field-purpose mapping and inventories all source/derived paths.
3. **Logistics owner** confirms status recipients and operational contact boundaries.
4. **Analytics owner** decides aggregates, small-cell risks, and audience.
5. **Privacy/security/legal authority** assesses applicable conditions per charter.
6. **Data platform** moves BI off raw CDC onto approved aggregations/projections.
7. **Order service** creates dedicated status DTOs, never serializing full entities.
8. **Mobile team** blocks autocapture of raw screen inputs and out-of-purpose location.
9. **Kafka team** reviews topics/keys/headers/retries/DLQs/subscribers.
10. **Vendor management** checks recipient projects/subprocessors and retention.
11. **SRE/observability** strips raw request bodies/tokens from logs.
12. **Records owner** reviews retention/holds for invoices/evidence.
13. **QA/security** tests synthetic tenants A/B sharing the same localOrderRef.
14. **Release reviewer** inspects evidence matching the implementation version and gaps.
15. **Production rollout** opens only when required gates pass or approved limited paths apply.
16. **Monitoring** alerts on new field/recipient/SDK/purpose drift post-rollout.

### 36.5. A defect caught in canary

After BI switched to the aggregate view, a new mobile SDK version turned on auto session replay and sent **deliveryNote** to analytics SaaS. BI reports stayed clean, yet **purpose delivery_quality_analytics** does not allow raw notes.

Outcome: **the BI data output objective may PASS**, yet the **SDK collection/egress purpose gate FAILS**. Must contain the new SDK path, review provider copies, fix configuration, re-test actual network bytes, and record reconciliation history separately.

### 36.6. Another defect: Wrong tenant despite right fields

The webhook carried only partnerShipmentRef/status/time, yet authorization mapping used only `localOrderRef="041"` without verifying tenant/partner assignment. Partner A could receive B's shipments. This is a **purpose/resource scope FAIL** even though DTO minimization PASSED. Fix **trusted tenant+resource binding** and test collisions.

### 36.7. Retention and restore

An approved transaction invoice is retained in a restricted evidence store per authoritative rules, yet raw deliveryNote need not be kept across all support logs on that basis. Backup restores must **reapply current deletion/restriction/consent decisions prior to serving**. Per-category/copy retention is reported per target.

### 36.8. Simulated results table

~~~text
PURPOSE_STATEMENTS_AND_OWNER:                PASS
APPLICABILITY_REVIEW_REFS:                  PASS
PARTNER_FIELD_CONTRACT:                     PASS
PARTNER_WRONG_TENANT_TEST:                  PASS_AFTER_FIX
BI_AGGREGATE_OUTPUT:                        PASS
BI_RAW_PHONE_COLUMN_DENY:                   PASS
SDK_AUTOCAPTURE_NEW_VERSION:                PASS_AFTER_FIX
OLD_ANALYTICS_SAAS_COPIES:                  UNKNOWN
APP_LOG_RAW_REQUEST_CAPTURE:                PASS_AFTER_FIX
KAFKA_KEY_HEADER_DATA_MINIMIZATION:         PASS
CURRENT_RETENTION_DECISIONS:                PASS
BACKUP_RESTORE_RECONCILIATION:               PENDING
OVERALL_SCOPE:                              PARTIAL
LIVE_ROLLOUT_DECISION:                      NEEDS_REVIEW
~~~

This is **synthetic data**, not an assessment of a real system. The gate must not report overall VERIFIED while historical copies are UNKNOWN or restore reconciliation is PENDING within required scope.

### 36.9. Discussion questions

1. Why does a specific purpose not automatically authorize sending every field?
2. May marketing/analytics read contact info because couriers used it for delivery?
3. If the status DTO is small yet the database workload runs SELECT *, is source minimization achieved?
4. A CSV export omits phone on sheet one while a hidden sheet contains it—which test gate FAILS?
5. Why is user A/B with colliding localOrderRef an essential fixture?
6. Can a backward-compatible optional JSON field alter purpose?
7. If a provider returns only HTTP 202 for deletion, can it be marked VERIFIED?
8. When an invoice must be retained, how do you restrict marketing use for the same subject?
9. Why can an AI output omitting phone still represent input overcollection?
10. What evidence distinguishes an approved recipient from actual data delivered to the right destination?
11. When a mobile offline queue flushes events post-withdrawal, where must permissions be checked?
12. Why do RTO/RPO not replace a restore privacy gate?
13. If a scanner shows zero alerts yet an unsupported PDF format exists, what should the state be?
14. Does a GO for internal BI automatically grant live SaaS analytics traffic?
15. When a status purpose is retired, which copies/retentions must be checked?
16. What conditions allow asserting VERIFIED in scope without overclaiming?

## 37. Production test matrix for “Purpose defined”

| Scenario | Expected outcome |
| --- | --- |
| New feature without a purpose statement | NO-GO for new processing |
| Statement only says “improve experience” | NEEDS_SPECIFICITY |
| Specific purpose but owner blank | ASSIGN_OWNER/REVIEW |
| Purpose has owner but required legal review missing | HOLD/NO-GO per charter |
| PurposeRef reused with a new meaning | Version/change review |
| Processing has catalog entry but unmapped fields | Field necessity gap |
| Field used in code without approved purpose | REVIEW |
| New data category lacks classification | Restricted/review default |
| Purpose covers source contact, analytics wants raw copy | New purpose/recipient review |
| Purpose has consent but scope excludes marketing | DENY marketing processing |
| User withdrawal changes policy | Future applicable processing restricted |
| Tenants A and B collide on localOrderRef | Cross-tenant DENY |
| Client sets authenticatedTenantRef itself | Do not trust request claim |
| Client chooses higher-privilege purposeRef | Trusted policy+role check |
| Support agent views another case | Authorization DENY |
| Courier assignment expired | Contact access revoked |
| Active courier operation needs minimal contact | Authorized positive PASS |
| Customer status response includes phone | Field contract FAIL |
| Partner status JSON includes nested deliveryNote | Egress FAIL |
| BI view returns only aggregate counts | Approved output test |
| BI role has SELECT on raw customer contact | Least-privilege FAIL |
| Small-cell zone/time aggregate re-identifiable | Inference risk review |
| SDK auto-enables session replay | Collection purpose REVIEW/FAIL |
| SDK remote config differs from staging | Evidence scope mismatch |
| New SDK vendor destination uninventoried | NO-GO new egress |
| Mobile offline event sent after restriction | Current decision guard |
| API error 400 yet gateway logs full body | Telemetry minimization FAIL |
| Metrics label contains raw email | Safe telemetry FAIL |
| DLP alert contains matched phone | Evidence minimization FAIL |
| DLP scanner offline, zero alerts | UNKNOWN, not CLEAN |
| Kafka status topic holds phone in key | Event contract FAIL |
| Raw CDC lane open to status consumer | Recipient purpose FAIL |
| Kafka V1 replay resurrects old contact | Lifecycle guard FAIL |
| New BI/AI consumer reads raw lake | New purpose review |
| AI tool reads tenant B documents | Tool authorization FAIL |
| Prompt contains phone despite masked output | Input minimization FAIL |
| Vector index loses source permissions | Derived data review |
| OCR PDF hidden text still holds PII | Content/lifecycle FAIL |
| External webhook receives extra field | Actual egress FAIL |
| Gateway reports BLOCK yet sink receives data | Preventive control FAIL |
| SaaS 202 DELETE ACK, no verification | PENDING_EXTERNAL |
| Vendor subprocessor changed unreviewed | Recipient review |
| CRM integration offboarded yet exported CSV remains | Unresolved copies |
| Export file link usable by user B | Secure delivery FAIL |
| ACCESS file contains another person | Subject scope FAIL |
| Legal hold on invoice applied to all marketing rows | Hold scope FAIL |
| Retention past purpose end without lifecycle plan | Purpose gate REVIEW |
| Primary DB deletion succeeds, search index remains | Per-target PARTIAL |
| Backup restores old consent and contact | Restore gate FAIL |
| DR job succeeds without checking current policy | NOT_VERIFIED |
| Synthetic test sends SMS to live phone | Sandbox guard FAIL |
| CI test uses unapproved production data snapshot | Test purpose FAIL |
| Approved purpose merged yet config undeployed | IMPLEMENTATION_PENDING |
| Unit DTO tests PASS, real serializer emits extra fields | Runtime enforcement FAIL |
| Evidence PASS on impl V2, production impl V3 | STALE/REVIEW_REQUIRED |
| Evidence from wrong recipient target | No coverage claim |
| Owner delegation expired yet approval still runs | Authority FAIL |
| New schema field lacks purpose mapping | CI HOLD/REVIEW |
| Conditional rollout lacks expiry/mitigation | Invalid exception |
| Rollback re-enables old raw logger | Regression/NO-GO |
| No alerts because collector is down | Monitoring coverage gap |
| All known test cases PASS yet shadow vendor unknown | Overall PARTIAL/UNKNOWN |
| Release notes claim all compliant while target pending | Assurance reporting FAIL |
| Purpose retired, still collecting analytics events | Runtime drift FAIL |

### 37.1. Given–When–Then: Unapproved purpose

~~~text
Given:
  - Feature declares purposeRef "experimental_customer_profiling"
  - Purpose catalog has no current approval for this operation
When:
  - Consumer requests raw customer profile export
Then:
  - Processing is denied or held for review
  - Source query and outbound egress are not performed
  - Minimal audit records purposeRef and denial reason
~~~

### 37.2. Given–When–Then: Same local ID, wrong tenant

~~~text
Given:
  - Synthetic tenant A and B both have local orderRef "041"
  - A is authorized only for tenant A
When:
  - A requests B's shipment via localOrderRef or requestRef
Then:
  - Trusted resource scope blocks read/export
  - No B marker appears in A's response, event or logs
  - Proper A status flow continues to work
~~~

### 37.3. Given–When–Then: Purpose field drift

~~~text
Given:
  - Partner status purpose permits 3 fields
  - Updated producer adds optional recipientPhone
When:
  - Synthetic payload is sent to isolated partner sink
Then:
  - Extra field is not delivered
  - Contract/schema change requires owner review
  - Evidence names producer version and tested destination
~~~

### 37.4. Given–When–Then: Hold and data subject restriction

~~~text
Given:
  - Invoice evidence has a scoped approved hold
  - Contact data used for marketing is not covered by hold
  - A data subject restriction applies to marketing
When:
  - Purpose-related processing is evaluated
Then:
  - Invoice is preserved with restricted access
  - Marketing processing is blocked as applicable
  - Hold does not grant general AI or export permissions
  - Target outcomes and exceptions remain distinct
~~~

### 37.5. Given–When–Then: Restore and stale purpose

~~~text
Given:
  - Purpose V3 restricts historical contact use
  - Backup snapshot was made under old purpose V1
When:
  - Snapshot is restored into isolated test infrastructure
Then:
  - Current decision ledger is loaded before serving
  - Stale contact is not exposed through API or BI
  - Restoration PASS is separate from purpose reconciliation PASS
~~~

## 38. Release review exercise: A pull request and overcollected data

### 38.1. Prompt

A pull request adds the mobile event **shipment_status_screen_viewed**. Product wants to know the rate at which the status screen is slow by app version. The SDK captures **screen text, exact GPS, customerRef, recipientPhone, session video, and crash dumps** by default; the developer wrote the purpose **“improve UX”**.

Acting as release reviewer, the learner must specify a **specific purpose, business output, alternative data contract, owner/reviewers, and tests**, rather than merely editing the ticket description.

### 38.2. Tasks

1. Write a minimal purpose statement with output and end/review event.
2. Select fields needed for latency metrics.
3. Flag raw fields that should not be collected by default.
4. Identify SDKs, remote flags, APMs, and vendor destinations.
5. Review conditions/notice/consent/contract where applicable.
6. Define retention policy and access audience for telemetry.
7. Design a no-live-recipient synthetic fixture.
8. Specify 5 negative tests and 2 positive tests.
9. Record release evidenceRef and limitations.
10. Choose GO/NO-GO/CONDITIONAL, explicitly naming owners and remediation.

### 38.3. A defensible minimal proposal

~~~json
{
  "purposeRef": "status_screen_performance_metrics",
  "purposeStatement": "Measure order status screen load time by app version and screen category to detect performance defects",
  "allowedFields": [
    "appVersion",
    "screenCategory",
    "latencyBucket",
    "errorCodeCategory"
  ],
  "excludedFields": [
    "recipientPhone",
    "customerName",
    "fullScreenText",
    "exactGPS",
    "sessionReplayVideo",
    "rawCrashDump",
    "accessToken"
  ],
  "recipientRef": "SYN-APP-METRICS-SINK",
  "policyDecisionState": "PROPOSED_FOR_REVIEW",
  "retentionPolicyRef": "APP-PERFORMANCE-METRICS-LIFECYCLE",
  "verificationState": "NOT_RUN"
}
~~~

This is an **unapproved fictional proposal**, not an evaluation of a real SDK. Review whether appVersion/screenCategory/latencyBucket suffice or if other data is justified.

### 38.4. Discussion answer: Should we GO immediately?

**Do not GO immediately** based solely on “improve UX” and an untested config disabling autocapture. Requires **purpose owner approval, appropriate applicability review, allowed event schema, actual network sink/remote SDK tests, and evidence**. Once all mandatory conditions pass within scope, release may be considered per charter.

## 39. Checklist before signing off “Purpose defined”

- **Statement:** Does the purpose clearly state action, output, actor/context, and limits?
- **Specificity:** Avoid using “improve business/AI someday” as a catch-all purpose?
- **Multiplicity:** Are distinct purposes separated when necessary?
- **Identity:** Stable purposeRef/version, not silently reused?
- **Owner:** Current accountable data owner and steward/custodian?
- **Authority:** Required privacy/legal/security/records reviews within scope?
- **Basis/applicability:** Conditions confirmed, not confusing consent with purpose?
- **Source:** Assets, sources, and collection points inventoried?
- **Field necessity:** Each field/category has rationale and evaluated alternatives?
- **Row scope:** Trusted tenant/assignment/case/subject/time window?
- **Precision:** Exact vs. coarse data justified by necessity proof?
- **Frequency:** Continuous collection genuinely required?
- **Operations:** COLLECT/READ/EXPORT/INFER/SHARE/DELETE explicit?
- **Recipients:** Services/vendors/projects/regions/subprocessors reviewed?
- **Classification:** Unknown/conflict/derived categories handled?
- **Collection:** SDKs/forms/telemetry do not auto-collect extras?
- **API:** Typed DTOs, minimal queries, nested field validation?
- **Authz:** Purpose does not trust client claims, roles/grants current?
- **Database:** Reporting roles/columns/tenant predicates verified?
- **Events:** Kafka keys/headers/bodies/DLQs/CDC and replay guards?
- **AI/Analytics:** Model providers/tools/prompts/BI reuse have separate purposes?
- **Logging:** No raw bodies/tokens/contacts in APM/DLP alerts?
- **Retention:** Start/end triggers, approved lifecycle policies, and holds?
- **Subject rights:** Data subject request/correction/restriction/deletion mapping?
- **Backup:** Current decisions reconciled upon restore before serving?
- **Data copies:** Search/OCR/vector/BI/SaaS/backups/nonprod inventoried?
- **Controls:** Preventive vs. detective vs. corrective/recovery distinguished?
- **Tests:** Synthetic positive/negative, wrong tenant, unknown field/recipient?
- **Evidence:** Actual bytes/effective grants, implementation version/time/env?
- **CI:** Field/SDK/vendor/AI/policy changes trigger reviews?
- **Monitoring:** Unknown destinations/field drift, scanner health, safe metrics?
- **Exceptions:** Bounded scope, authority, expiry, compensating controls?
- **Findings:** Assigned owner, remediation, retest, and residual risks?
- **Coverage:** UNKNOWN/PARTIAL visible, never auto-marked green?
- **Rollout:** GO/NO-GO/CONDITIONAL has rationale and actual feature flags?
- **Rollback:** Does not re-enable old collectors or old purpose policies?
- **Closure:** Sufficient evidence for exact scope before signing VERIFIED_FOR_RELEASE?

## 40. Summary

The **“Purpose defined”** criterion in the Production Checklist does not mean “a sentence was typed into a form”. It means **specific purposes have been identified and approved by the proper authority**, linked to **processing activities, data categories, fields/rows/precision/frequency, actors/recipients, classification, conditions, retention, and lifecycle**, and enforced and verified at **actual data boundaries**.

A sound acceptance flow is **purpose statement and applicability review → data owner decision → purpose-to-field/recipient/operation contract → collection/API/DB/event/AI/SaaS/log controls → synthetic positive/negative tests and actual effective observations → evidence packet/version → GO/NO-GO with limitations → production monitoring and review upon change**. A clear purpose while code still emits full CustomerEntity, SDKs autocapture inputs, workers replay old policies, or vendors lack approved recipient scopes means the **production gate has not passed** for that data path.

An APPROVED decision, a YAML config, a unit test PASS, an HTTP 202 from a processor, or a dashboard with zero DLP alerts **does not by itself prove all processing aligns with purpose**. Present **VERIFIED_FOR_SCOPE** where evidence exists and **PENDING, PARTIAL, UNKNOWN, or NO-GO** where coverage is lacking or controls fail. The ultimate goal is ensuring data is **collected, used, shared, and retained** strictly for clearly defined purposes, with proper authorization, minimal data, proper duration, and accountability entering production.
