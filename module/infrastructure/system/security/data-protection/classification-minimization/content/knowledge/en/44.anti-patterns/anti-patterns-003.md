# One Label for All Data: The Blanket-Classification Anti-Pattern and How to Fix It

## Learning Objectives

After this lesson, learners can:

1. Explain why **applying a single label to all data** is an anti-pattern when assets, fields, records, and processing flows have different sensitivity levels, purposes, and obligations.
2. Distinguish **under-classification**, **over-classification**, **loss of classification granularity**, **unreviewed default labels**, and cases where using an **intentional blanket label** remains valid.
3. Understand how a data label differs from **data type**, **processing purpose**, **lawful condition**, **access permissions**, **recipient**, **retention**, **quality/confidence**, and **approval status**.
4. Design a taxonomy and data catalog for **asset, table, column/field path, record, unstructured span, derived output, and copy** with owner, version, provenance, approval, and `UNKNOWN` handling.
5. Select classification rules for mixed-sensitivity assets, nested JSON, event payloads, multi-tenant records, logs, staging, backups, SaaS, analytics, and AI/RAG without losing context.
6. Separate **effective container protection** from **field/record labels** and enforce fieldset/purpose/recipient-specific projection.
7. Identify indicators of under/over-classification across DLP, masking, least privilege, retention, deletion, data sharing, and business functionality.
8. Migrate step by step from blanket labels to an appropriately granular structure, control risks when owners/metadata are insufficient, and prevent policy drift.
9. Design examples in **SQL, YAML, Java/Spring Boot-style pseudocode, JUnit-style assertions, Mermaid, and Gherkin** for engineers and data governance.
10. Evaluate outcomes using **negative/positive tests, independent ground truth, coverage denominators, detector precision/recall, policy action, actual egress, and lifecycle evidence** instead of merely counting labels.

> **Principle:** A blanket label can serve as the **minimum protection level of a container**, but it must never be treated as the sole piece of information deciding how every individual data field is collected, read, shared, masked, retained, or deleted. A proper label must be attached to the **right subject, at the right time, from the right decision authority, and for the right scope of use**.

This lesson belongs to the **Anti-pattern** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module scope covers data classification and minimization policies from inventorying, sensitivity labeling, and defining purpose and sharing scope to masking, collection restriction, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle.

**Scope limitation:** The taxonomy, thresholds, and policy models in this lesson are training examples, not a uniform legal standard. Obligations regarding personal data, retention, notice, consent, legal holds, and transfers depend on applicable regulations, contracts, data owners, and specific activities. Do not test rules on unauthorized real customer data; all samples are synthetic or conceptual.

## 1. What Is the "One Label for All Data" Anti-Pattern?

This anti-pattern occurs when a system **assigns or infers a single data label across all assets, fields, records, or copies**, and then uses that label as a complete conclusion about risk and processing rights, regardless of differing content, context, and purpose.

For example: all data in the Commerce database is labeled `INTERNAL`, including public product names, customer contacts, payment tokens, and restricted fraud investigations. If an external egress rule treats `INTERNAL` as shareable with an approved partner in a blanket manner, it can inadvertently send fraud notes along with an order-status message.

### 1.1. One Label for the Entire Organization

A company decides "every file is `CONFIDENTIAL`." This approach may act as a **temporary protection baseline**, but it neither helps identify data requiring stronger measures nor makes it easy to publish public documentation properly.

### 1.2. One Label for the Entire Database

A schema/instance contains multiple classes, yet the cloud tag or database tag holds only a single value `DATA_CLASS=INTERNAL`. Application policies read that tag instead of checking field-level classification.

### 1.3. One Label for the Entire JSON/Event

An `OrderUpdated` message contains `status`, `orderRef`, `shippingAddress`, and a secret-like internal token, yet the schema only carries `eventClass=LOW`. Consumers receive the full body because they assume every field is the same.

### 1.4. One Label for Every Copy

A source has been masked/tokenized for analytics, yet reports, raw staging, backups, and DLQs all inherit the exact same label. The result can be **under-protecting raw copies** or **over-restricting reviewed aggregates**.

### 1.5. One Label for Every Purpose

All customer data is labeled `RESTRICTED`, and from that the system assumes anyone authorized to view `RESTRICTED` may use it for support, marketing, training, and export. This is a serious mistake: a sensitivity label does not replace purpose limitation.

### 1.6. Distinguishing Valid Cases

If a single file genuinely contains only homogeneous data and all uses share the exact same restrictions, one document-level label may suffice for **that asset's protection layer**. The anti-pattern lies in **applying a blanket label despite material differences** or treating that label as the complete policy.

## 2. Three Forms and Two Primary Consequences

### 2.1. Blanket Low Labeling

All assets = `PUBLIC`/`INTERNAL` to make sharing easy. The consequence is overlooking personal/secret/highly restricted fields, creating disclosure risk.

### 2.2. Blanket High Labeling

Everything = `RESTRICTED` for "absolute safety." The consequence is over-masking, deny-all behavior, unusable search/analytics, difficulty publishing legitimate public materials, and alert fatigue. This pattern can also mask the **failure to review data types that carry distinct obligations**.

### 2.3. Labeling by Environment

Production = `CONFIDENTIAL`; Test = `PUBLIC`. A production clone in staging still holds raw personal data. Environment is not proof of data sensitivity.

### 2.4. Under-classification

A field that genuinely requires protection is given a lower label than approved policy requires: `customerTaxId` is marked `INTERNAL` even though it must be `RESTRICTED`. Egress blocking, masking, or access controls may fail to trigger.

### 2.5. Over-classification

An approved public manual is labeled `RESTRICTED` alongside a raw dataset, preventing publication; or `orderRef`, which is not a government identifier, is blocked by a detector. Accurate semantic review is needed—without blindly downgrading other linkability factors.

### 2.6. Loss of Granularity Causes Both Errors

An `Orders` table holds fields across multiple classes. Regardless of whether a low or high label is chosen for the whole table, the ability to grant **just-enough access per use case** diminishes. A container-level maximum label may be right for storage controls, yet insufficient for field projection.

## 3. Why Does the Anti-Pattern Form?

### 3.1. Delivery Speed

Engineers add `DATA_CLASS=INTERNAL` to every table to satisfy a checklist and avoid performing inventory or field reviews.

### 3.2. Hard-to-Use Taxonomy

The policy has 20 labels without clear definitions; owners pick one "safe" label for everything because they cannot tell them apart.

### 3.3. Catalog/Tool Supports Only One Label

A metadata system allows a single tag per dataset. The team inadvertently mistakes a UI limitation for a privacy policy boundary.

### 3.4. Migration and Legacy Data

Legacy sources lack a field dictionary or owner; the team migrates the entire schema as-is and picks `RESTRICTED_GLOBAL` for the whole target to skip the review step. Raw data continues spreading into views and exports.

### 3.5. Confusing Sensitivity and Role

"SUPPORT may read `CONFIDENTIAL`" becomes justification for allowing support to read all `CONFIDENTIAL` data, without checking tenant, case assignment, field, or purpose.

### 3.6. Avoiding Approval Accountability

No one wants to own classification decisions; teams pick a generic default and treat it as if the privacy officer/security already approved it. Missing owners and evidence are the actual root cause.

### 3.7. Lack of Automated Drift Detection

New fields appear in JSON, CDC, or OCR text without schema review; all data automatically inherits the parent label unnoticed.

### 3.8. Fear of False Negatives

After an incident, a team marks `EVERYTHING_RESTRICTED` and breaks business workflows. Short-term containment may be necessary, but this temporary state needs an owner, a due date, and refinement.

## 4. Separating Data Classification from Other Dimensions

A secure system should not force every question into a single `DATA_LABEL` enum.

| Dimension | Question | Example |
|---|---|---|
| Semantic data type | What is the data? | Order ID, email, health note, credential |
| Sensitivity class | What is the impact if exposed or misused? | `INTERNAL`, `RESTRICTED` |
| Personal-data category | Is it tied to a subject / special category? | Contact, identity, profile |
| Processing purpose | Why is it used? | Fulfillment, support, analytics |
| Recipient/audience | Who may receive it? | Assigned agent, shipping partner |
| Operation | Which action? | `READ`, `EXPORT`, `DELETE`, `RESTORE` |
| Granularity | Where is the protection scope? | Dataset, field, record, document span |
| Provenance | What is its source/transformation? | Raw prod, generated synthetic |
| Confidence/review | Who verified the label? | Candidate, approved, disputed |
| Time and lifecycle | Until when is it valid? | Retention anchor, legal hold |
| Environment/location | Where is it stored? | Production, test, SaaS, backup |
| Effective controls | How is it protected? | Mask, tokenize, isolate, restrict |

### 4.1. A Label Is Only One Input Component

A policy may have the condition: data class `RESTRICTED` + external recipient + unapproved purpose => deny transfer. Yet the same `RESTRICTED` class processed within an approved support case may be readable in a **safe minimal projection**.

### 4.2. A Single Field Can Carry Multiple Attributes

`contactEmail` may carry semantic type `EMAIL`, data class `RESTRICTED_PERSONAL`, purpose `SUPPORT`, retention policy `SUPPORT_CASE`, processor role `CONTROLLER_SCOPE`, and a region requirement. Not every attribute is a label.

### 4.3. "Multi-label" Needs a Clear Definition

Multiple semantic tags do not mean multiple conflicting sensitivity levels. You can maintain **one effective sensitivity level** at the container alongside **multiple typed attributes** on the field, copy, or processing context.

### 4.4. A Label Does Not Create Lawful Authorization by Itself

A source marked `PUBLIC` by a client does not authorize publication if data owner/legal review has not approved it. Conversely, a `HIGHLY_RESTRICTED` label does not automatically determine how long to retain data.

### 4.5. Labels Have an Effective Validity Period

A field that is an unlinked random reference today may be joined with an identity table tomorrow. Classification and purpose require re-review; old labels are not immutable.

### 4.6. Do Not Infer Permissions from the Actor's Label

"`Role=ANALYST`" and "`label=INTERNAL`" are not enough. Resource owner, tenant, purpose, recipient, dataset contract, and PEP permissions are still required.

## 5. Foundational Order Platform Example: One Table, Many Data Types

~~~text
orders
  orderRef              opaque order reference
  tenantRef             tenant boundary
  status                status enum
  placedAt              timestamp
  shippingAddress       address associated with a person
  contactEmail          personal contact
  paymentProviderToken  payment-related secret/reference
  fraudReason           restricted internal investigation text
  marketingConsent      processing eligibility state
~~~

### 5.1. Mistake: Labeling the Entire Table `INTERNAL`

If the serializer/DLP relies on the table label, it may allow external notifications carrying address/fraud notes even when the purpose is solely order status.

### 5.2. Mistake: Labeling the Entire Table `RESTRICTED` and Masking Everything

Customers cannot view `orderRef`/`status`, support cannot look up orders, and BI cannot compute KPIs despite approved aggregates. Data is obscured, yet business functionality breaks.

### 5.3. A Better Description

| Field | Semantic category | Illustrative sensitivity | Use for status notice |
|---|---|---|---|
| `orderRef` | Linkable business reference | `INTERNAL`/`CONTEXT_REVIEW` | Yes, scoped |
| `tenantRef` | Tenant key | `INTERNAL` | Validate, not necessarily export |
| `status` | Business status | `INTERNAL` | Yes |
| `placedAt` | Timestamp linked to order | Context-dependent | Only if necessary |
| `shippingAddress` | Personal location/contact | `RESTRICTED_PERSONAL` | No by default |
| `contactEmail` | Contact info | `RESTRICTED_PERSONAL` | Approved channel reference preferred |
| `paymentProviderToken` | Payment secret/reference | `HIGHLY_RESTRICTED` | No |
| `fraudReason` | Investigation data | `HIGHLY_RESTRICTED` | No |
| `marketingConsent` | Preference/eligibility | `RESTRICTED_PERSONAL` | Evaluate if relevant, not export raw |

This is an illustrative taxonomy: `orderRef` can be linkable/sensitive depending on business context; never conclude `PUBLIC` merely because an identifier is not a government-issued ID.

### 5.4. Container-Level Labels Remain Useful

The DB tablespace/backup of `Orders` may require `HIGHLY_RESTRICTED` effective protection because it stores fraud/payment fields. However, an approved status-only view can emit a minimal projection with its own policy after verification.

### 5.5. Copies Have Different Data Classes

A raw `orders` snapshot, a support-facing view, and an aggregate revenue report are three distinct representations. Do not automatically propagate one label across all outputs or auto-downgrade based on view name.

### 5.6. Metadata Must Reflect Actual Bytes

A table labeled "status only" that contains a JSONB `metadata` column holding a full `CustomerEntity` still holds restricted bytes. Field-level scans/contracts must inspect nested content, not only the top-level schema.

## 6. Consequences in Data Minimization

### 6.1. Failure to Distinguish Necessary vs. Unnecessary Fields

If the entire table is labeled `INTERNAL`, APIs easily copy the full entity due to the absence of a field necessity matrix. If everything is `RESTRICTED`, teams may deny access and trigger workarounds via manual files.

### 6.2. Collection Stage

A sign-up form needs an email or verified channel; if the whole schema is `CUSTOMER_CONFIDENTIAL`, developers may add `birthdate`/`idNumber` "ready for the future." A classification level does not evaluate **necessity**.

### 6.3. Storage Stage

A data lake copies the entire raw source under an `INTERNAL` tag instead of only approved attributes. Cheap storage expands retention, sharing, and breach blast radius.

### 6.4. Processing Stage

Analytics needs daily counts yet reads the full raw customer dataset because it shares the same label. Data minimization requires computing at the source or using an approved aggregate/projection.

### 6.5. Sharing Stage

A delivery partner only needs approved stop/status fields; a blanket label cannot produce a recipient-specific fieldset and risks sending excess profile data or notes.

### 6.6. Lifecycle Stage

A single retention TTL for an entire table can delete records that must be preserved or retain contact data too long. Purpose- and field/copy-specific schedules must not be inferred from a single label.

### 6.7. Practical Remediation

Build a **purpose-to-field necessity matrix**, a data catalog with semantic types, source-side projections, and tests covering both legitimate output and sensitive omission—not merely flipping `PUBLIC` → `RESTRICTED`.

## 7. Consequences in Least-Privilege Access Control

### 7.1. Label-Only Authorization Is Under-Specified

~~~text
if user.canRead("CONFIDENTIAL"):
    return entireCustomerEntity
~~~

The snippet above is an anti-pattern: it fails to check tenant/record ownership, case assignment, action-specific grants, purpose, expiration, and fieldset.

### 7.2. Access Requires Multiple Dimensions

~~~text
Decision inputs:
  verified principal/workload identity
  tenant and resource relationship
  requested action (READ_STATUS, EXPORT, SHARE, RESTORE)
  authorized purpose and current context
  approved fields/row scope
  source classification and copy type
  recipient and environment restrictions
  current grant, revocation and exception state
~~~

### 7.3. Same Table, Different Views

A customer owner reads their own order status, assigned support reads a safe ticket excerpt, a fraud reviewer reads case-specific restricted reasons, and an analyst reads aggregates. You do not need to downgrade raw storage labels to grant scoped projections.

### 7.4. BOLA/IDOR Still Happens When Labels Are Correct

An order for tenant B and an order for tenant A can both be `INTERNAL`; if `GET /orders/{id}` checks only the label, A reads B. Record ownership and tenant boundaries are independent of sensitivity class.

### 7.5. Broad Group Labels Cause Privilege Creep

The `SUPPORT_READ_CONFIDENTIAL` role gradually gains access to unrelated datasets whenever each new asset is labeled `CONFIDENTIAL`. Access reviews must inspect actual effective resources and actions.

### 7.6. Restore/Admin Differs from Read

A backup operator needing `RESTORE` into an enclave does not automatically have permission to `DOWNLOAD` snapshots or `EXPORT` raw personal data. A label does not replace an access action model.

## 8. Consequences in Masking and Redaction

### 8.1. Over-Masking

If every field in a `RESTRICTED` asset is replaced with `****`, `orderRef`/`status` becomes unusable in support UIs and reconciliation. "Mask everything" does not equal proper least exposure because it drives workarounds.

### 8.2. Under-Masking

If an asset only carries an `INTERNAL` label and the redactor skips every field, `contactEmail`, auth tokens, or free-text restricted notes can enter API responses and logs.

### 8.3. Field-Aware Projection

~~~json
{
  "orderReference": "DEMO_ORDER_1001",
  "status": "SHIPPED"
}
~~~

This is an example DTO for an approved customer status view. The raw table still holds contact/secret fields, yet they are **never serialized** into the output.

### 8.4. Free-Text Fields Are a Pain Point

`support.notes` may contain addresses, health-like information, passwords, or nothing sensitive depending on the record. A single label for `NOTES` is insufficient; contextual scanning, human review, per-view field omission/redaction, and a safe failure mode are required.

### 8.5. Structured Tags Help but Do Not Replace Byte Inspection

A field tagged `safeStatus=true` in a DTO can still leak if a custom serializer or debug mapper appends `extraProperties`. Test the actual serialized payload plus error, header, and log paths.

### 8.6. Masking Does Not Create Anonymity

Partial emails, masked card suffixes, or stable tokens can remain linkable. Data class and purpose/recipient restrictions still apply until re-identification risk has been evaluated.

## 9. Consequences in DLP and Monitoring

### 9.1. FPR and FNR Rise in Different Ways

A DLP rule "block any `RESTRICTED` asset" causes false-positive policy actions on approved public excerpts. A rule "allow any `INTERNAL` asset" causes false-negative violations when a dataset holds hidden personal fields.

### 9.2. Separate Detector, Approved Label, and Action

~~~mermaid
flowchart LR
    S["Source field and runtime content"] --> D["Detector/classification candidate"]
    D --> O["Reviewed data class + field semantics"]
    O --> P["Purpose, recipient and action policy"]
    P --> E["Actual allow, mask, block or review"]
    E --> V["Observed test sinks and safe findings"]
~~~

### 9.3. A Pattern Match Does Not Determine Data Class by Itself

A 12-digit warehouse code may match a government-ID regex; a free-form note that does not match may still contain rare PII. Establish an independent oracle alongside hard negatives and positives.

### 9.4. False Positives Should Not Be Fixed with a Global Allowlist

If `customerRef` is misidentified as a sensitive ID, suppress specifically by rule/field/source/version once reviewed—do not ignore all 12-digit values platform-wide.

### 9.5. False Negatives Caused by Blanket Labels

Try inserting a fake sensitive marker into a newly added JSON field inside an `INTERNAL` event; if DLP still permits external transfer, the label policy lacks coverage.

### 9.6. Alert Noise Does Not Prove Safe Controls

100 identical alerts for a single incident may be duplicates, not 99 false positives. Zero alerts because the scanner is not running is a health failure, not a privacy `PASS`.

## 10. Consequences for Retention, Deletion, and Legal Hold

### 10.1. A Classification Label Is Not a Retention Rule

An account profile, invoice record, login security log, and backup snapshot may all be `RESTRICTED`, yet have different retention anchors and requirements. Attaching one TTL to all data of that class can violate policy.

### 10.2. Deleting All by Label Carries Risk

If `DELETE_ALL_RESTRICTED` runs when a user withdraws optional marketing permission, the system may delete invoices or security records still under preservation obligations. Conversely, keeping all `RESTRICTED` data because of a single legal hold causes over-retention.

### 10.3. Legal Holds Have Scope

A hold on ticket `A1` does not legitimize retaining all tickets or copies indefinitely. Use record/case/owner/time-bound preservation policies and auditing.

### 10.4. Copies Have Different Dispositions

Raw events in a DLQ, approved aggregates, backup tapes, test clones, and customer profiles have distinct retention and cleanup capabilities; do not inherit a global label to claim "deleted."

### 10.5. Deletion Requires a Graph

~~~mermaid
flowchart TD
    P["Processing purpose / deletion decision"] --> R["Primary record"]
    R --> C["Cache/search"]
    R --> Q["Queues/CDC/DLQ"]
    R --> W["Warehouse and derived output"]
    R --> B["Snapshots/backups"]
    R --> V["Vendor exports/copies"]
    C --> E["Per-target observed outcomes"]
    Q --> E
    W --> E
    B --> E
    V --> E
~~~

### 10.6. Restore After Deletion

A snapshot carries old labels or records already deleted from primary storage. Upon restore, current restrictions, deletion ledgers, and IAM must be applied before serving; a blanket label cannot prevent data resurrection.

## 11. Right Granularity: Asset, Field, Record, Span, and Representation

### 11.1. No Single Granularity Fits Every System

File-level classification may suit standalone homogeneous documents, whereas a multi-million-row database table with a mixed schema needs at least field semantics; individual records or spans can also carry distinct sensitivity levels.

### 11.2. Granularity Layers

| Layer | Subject | Appropriate when | Limitation |
|---|---|---|---|
| System | Database/account | Baseline storage/IAM | Too coarse for business projection |
| Dataset/table | Logical data asset | Uniform use/risk or container max | Blind to mixed fields |
| Column/field | Known structured schema | Email, token, status differ | Blind to varying free text |
| Record/row | Case-specific sensitivity/tenant | Fraud flag, restricted case, ownership | Metadata/complexity cost |
| Nested path | JSON, GraphQL, Protobuf | Dynamic/nested sensitive fields | Schema drift/unknown keys |
| Text span/attachment segment | Free text/multimodal | Contextual redaction | Detector uncertainty |
| Derived output | View/report/aggregate/embedding | Transformed representation | Re-identification/copy lineage |
| Copy/recipient | Export, log, backup, SaaS | Exposure and operational scope differ | Does not replace semantic label |
| Processing event | Purpose and action at time T | Dynamic consent/grant/retention | Not a data type |

### 11.3. Minimum Necessary Granularity

Choose granularity fine enough to distinguish **policies, permissions, and risks with material impact**, without necessarily labeling every byte. For instance, if 1,000 columns share identical obligations, a grouped fieldset may be reasonable once reviewed.

### 11.4. Container Label as the Overall Protection Posture

If a dataset contains `HIGHLY_RESTRICTED` `paymentToken`, storage snapshots may need higher effective protection. Yet a status-only projection does not inherently carry forbidden fields; it holds its own reviewed label/use contract.

### 11.5. Mixed Sensitivity Within One Row

An order has a `RESTRICTED` address and an `INTERNAL` status, so fields still require distinct protection; row-level labels are supplemental and do not replace field classification.

### 11.6. Context-Driven Changes

An identifier can gain linkability when joined with a profile or sent to another recipient. Granularity must incorporate provenance and purpose, rather than staying purely static by path.

## 12. Data Taxonomy: Designing Labels with Semantics and Owners

### 12.1. Describe Labels, Not Just Names

An illustrative taxonomy:

| Label | Meaning | Default protective stance |
|---|---|---|
| `PUBLIC_APPROVED` | Approved for release within reviewed scope | Publication contract applies |
| `INTERNAL` | Internal, not public by default | Authenticated/need-to-know |
| `CONFIDENTIAL` | More sensitive business or personal information | Restricted access/sharing |
| `RESTRICTED_PERSONAL` | Personal information under approved policy | Field/purpose/subject controls |
| `HIGHLY_RESTRICTED` | High impact, secrets, or protected categories | Strong access and review |
| `UNKNOWN` | Insufficient approved evidence | Restrict/review |
| `DISPUTED` | Conflicting label evidence exists | Hold unsafe external use |
| `EXCEPTION_SCOPED` | Exempted from a specific rule by approval | Scope/expiry; not public |

**Do not treat this table as a mandatory legal taxonomy**; actual labels depend on the program and may not form a strict linear order.

### 12.2. Do Not Force Every Label into a Single Number

Health data, active credentials, and commercially confidential pricing carry different control obligations despite sharing high sensitivity. A rank works only for **intentionally designed** baseline protection ordering, whereas policy obligations require typed data categories.

### 12.3. Typed Semantic Categories

~~~text
dataCategory:
  ORDER_REFERENCE
  PERSON_CONTACT
  PHYSICAL_LOCATION_LINKED_TO_SUBJECT
  PAYMENT_PROVIDER_TOKEN
  AUTHENTICATION_SECRET
  FRAUD_CASE_NOTE
  PRODUCT_PUBLIC_DESCRIPTION
  SECURITY_AUDIT_EVENT
~~~

One asset can hold multiple categories simultaneously. Never collapse semantic categories into a single global sensitivity enum.

### 12.4. Label-to-Controls Mapping Needs Versioning

When policy updates masking or retention requirements, the updated mapping must carry a version and effective timestamp; do not retroactively misapply an old approval to a new data use.

### 12.5. Every Label Needs a Decision Source

A field/path label should include an approved owner, semantic rationale, `policyRef`, effective time, and evidence. "Model predicted `RESTRICTED`" is a candidate, not an authoritative data owner approval.

### 12.6. Overly Complex Taxonomies Are Also an Anti-Pattern

If there are too many overlapping labels without clear control distinctions, teams fall back to defaults. Prefer just enough labels to capture material control differences, clear typed attributes, and straightforward review pathways.

## 13. Classification State and Confidence Are Not Sensitivity

### 13.1. Four Distinct State Layers

- **Candidate label:** proposed by a rule, model, or schema detector.
- **Approved label:** confirmed by the owner or policy authority.
- **Effective control:** what the gateway, DB, or service actually enforces.
- **Evidence state:** verified, observed, self-attested, unknown.

A field with candidate `PUBLIC` cannot justify external export until approved.

### 13.2. Confidence Score Differs from Approval

A model score of `0.97` is a model output, not 97% proof that data is public, nor a substitute for lawful review. Independent ground truth must be used when evaluating rules.

### 13.3. `UNKNOWN` Does Not Equal `LOW`

`UNKNOWN` means missing information. Establish a safe interim handling default in approved policy—such as restricting external sharing and routing to owner review. Do not classify as `HIGHLY_RESTRICTED` permanently without evidence.

### 13.4. What Does `DISPUTED` Mean?

A field is marked `INTERNAL` by the data owner while DLP detects a regulated ID; or old and new taxonomies conflict. Adjudication is needed while keeping safe controls active during review—never pick the lowest label to push a release through.

### 13.5. Label Inheritance Requires Provenance

If an output inherits `RESTRICTED` from a raw source, record `inheritedFrom` and `transformVersion`. After an approved transformation, a reviewer may confirm a different output class; never auto-downgrade solely because `transformName=HASH`.

### 13.6. Do Not Draw Conclusions from Colored Tiles

A dashboard showing 100% green labels while a connector is failing might only see 60% of sources. Label coverage and sensor health are separate metrics.

## 14. Container Inheritance: Using Max-Protection Correctly

### 14.1. Protect the Storage Container According to Its Highest-Risk Data

An export file containing both public product info and a payment secret requires **storage environment, ACL, and transit** controls sufficient for the secret. A public field does not make the file safe for public release.

### 14.2. Yet Every Field Need Not Share Identical Obligations

A raw mixed file can be separated into protected storage and **purpose-specific, reviewed projections**. Immediately after transformation, the output's new policy must be determined from actual content and recipient.

### 14.3. When Sensitivity Ordering Is Partial

Categories can carry obligations incomparable by a single rank. Rather than a simple `MAX(label)`, compute the **union of protective obligations** per taxonomy and container policy—for example, both confidentiality and credential-handling restrictions.

### 14.4. A Conceptual Formula

~~~text
containerProtection =
    union(requiredProtectiveControls(field_i, context))
    + controlsForMetadataAndCopies

authorizedProjection =
    select approved fields
    constrained by principal, tenant, purpose, recipient, time

projectionClass =
    reviewedClass(actualOutput, sourceLineage, transform, destination)
~~~

### 14.5. Difference Between Aggregation and Raw Copy

The raw dataset holds mixed fields; a reviewed aggregate may pose lower disclosure risk, yet single-subject cohorts or differencing can still expose information. Do not let a classifier auto-tag `PUBLIC` just because `functionName=AGGREGATE`.

### 14.6. No Automatic Exemption by Location

Backups or raw staging in an encrypted cloud remain high-sensitivity. Test environments lacking production credentials do not prove the data is synthetic.

## 15. Nested JSON, Schema-Less Stores, and Dynamic Fields

### 15.1. Table/Collection Names Do Not Tell the Full Content Story

A `customer_events` collection evolves:
- V1: `orderRef`, `status`.
- V2: adds `shippingAddress`.
- V3: adds `metadata.debugContext` containing `contactEmail`.
- V4: arbitrary attributes from an upstream third party.

If the entire collection is labeled `INTERNAL`, level-0 rules ignore newly added fields.

### 15.2. Field Paths and Wildcards

~~~text
events.orderRef                     -> INTERNAL_LINKABLE
events.status                       -> INTERNAL
events.shippingAddress.*            -> RESTRICTED_PERSONAL
events.metadata.debugContext        -> RESTRICTED_UNTIL_REVIEW
events.metadata.extra.*             -> UNKNOWN_RESTRICT
events.auth.*                       -> HIGHLY_RESTRICTED_OR_FORBIDDEN
~~~

Wildcards must be reviewed and must never auto-assign low labels to unknown content.

### 15.3. No Free-Form "Catch-All" External Serialization

A developer builds a status DTO but uses `additionalProperties` to copy any new keys from source to target. Even if known fields carry valid labels, new data can slip through. Targets should reject or quarantine unknown fields by default.

### 15.4. Content Detection Is Only One Layer

A PII detector can miss hidden data or flag `orderRef` by mistake. Data contracts/schema reviews and synthetic positives/negatives verified on actual serialized bytes are necessary.

### 15.5. JSON Arrays with Mixed Records

A `tickets` array has items with differing case sensitivities and tenants. Do not serialize the entire list just because the root label is `INTERNAL`; apply per-element/record filtering and fieldset enforcement.

### 15.6. Schema Evolution Review Triggers

Whenever an upstream source adds a nested field, verify label, purpose, authorized recipients, and runtime mapping. A previously signed fieldset does not automatically include new keys.

## 16. Free Text, Attachments, and Unstructured Data

### 16.1. One Blanket Label for "Notes" Lacks Context

Support notes can hold public product details, customer addresses, personal/health-like information, credentials, or complaint specifics. An `INTERNAL` label across all notes risks under-protection; `RESTRICTED` across every byte can overblock legitimate safe excerpts.

### 16.2. The Role of Content Scanning

Scanners help locate entity/secret candidates inside text, images, PDFs, or OCR output, yet cannot independently prove lawfulness or owner semantics. Ground truth requires context, sample provenance, and a reviewer.

### 16.3. Redaction by Span and Purpose

An assigned support case may need a safe summary rather than the raw attachment. Implement source-side detection plus redaction/projection, human review for high risk, and tests on literal bytes and output utility.

### 16.4. Embedded File Metadata

PDF filenames, EXIF/geolocation, comments, hidden spreadsheet tabs, or ZIP filenames can hold personal data even after visible text is clean. Label asset, content, and metadata separately in your model.

### 16.5. Unknown Content Fail-Safe

A failed OCR parser or unsupported archive must never default to `PUBLIC` merely because the scanner returned 0 hits. Mark it `UNSCANNED`/`UNKNOWN` and restrict external egress per policy.

### 16.6. Do Not Generate Leakage Through Review

A DLP finding does not need the full offending text posted in Slack or CI. Store a safe `findingRef`, `ruleRef`, span range, and protected evidence reference under IAM and retention controls.

## 17. Multi-Tenant, Ownership, and Record-Level Sensitivity

### 17.1. A Blanket Label Does Not Enforce Tenant Boundaries

Order A and Order B are both `INTERNAL`, yet must never be read across tenants. Sensitivity class does not replace `tenantRef`, `subjectRef`, or resource ownership checks.

### 17.2. Row-Level Special States

An ordinary ticket has `safeSummary`, while a case flagged for legal hold or fraud investigation carries restricted materials. Row-level policy flags/labels may be needed alongside field labels.

### 17.3. Never Let Clients Set Row Labels

If a request body passes `classification=PUBLIC`, that never overrides an approved owner/privacy decision. Rely on trusted server-side record state and authorized workflows.

### 17.4. Time-Bound Case Assignment

A support user may view ticket A today, yet assignment changes tomorrow; a global `INTERNAL`/`RESTRICTED` label fails to capture revocation. Authorization must evaluate the current case relationship.

### 17.5. Shared Tables Need RLS/Resource Filtering

PostgreSQL RLS or application checks can enforce tenant isolation; test using actual app roles and connection pool reuse. Superuser scans do not reflect effective client access.

### 17.6. Index/Cache Risks

A search index holds documents from multiple tenants even when the source DB is protected. Query filters must be enforced at the retrieval boundary, not merely via a prompt instruction saying "do not disclose."

## 18. Derived Data: BI, Pseudonyms, Aggregates, and AI/RAG

### 18.1. Transformations Do Not Automatically Erase Obligations

Stable pseudonymous IDs can remain linkable to the source; embedding vectors can leak information; summaries can quote raw personal notes.

### 18.2. Lineage-Based Inheritance, Followed by Review

~~~mermaid
flowchart LR
    R["Raw multi-class records"] --> T["Trusted transformation"]
    T --> A["Approved aggregate / pseudonymized output"]
    T --> X["Raw staging and error copies"]
    A --> V["Recipient-specific purpose policy"]
    X --> H["Inherited restricted handling"]
    V --> E["Test re-identification and allowed fields"]
~~~

### 18.3. Raw Staging Never Becomes "Safe" Because of a BI Report

A final report is aggregated, yet raw ETL landing and temporary files still hold full customer rows. Applying one `"ANALYTICS_PUBLIC"` label across the whole pipeline severely under-protects raw stages.

### 18.4. AI Use Needs Purpose Separation

An inference request serving an assigned case does not authorize training, evaluation, logging, or model improvement on raw content. Data class does not decide recipient reuse rights.

### 18.5. Retrieval Security

A RAG index stores restricted documents alongside an approved public glossary. Do not attach one `vectorStore=INTERNAL` label and return any chunk to users; enforce source document permissions, fieldset, tenant, and purpose at retrieval time.

### 18.6. Differential Disclosure

Single-subject aggregates or overlapping reports can re-identify individuals. Label outputs based on actual leakage risk and audience, not merely SQL `GROUP BY`.

## 19. Logs, Traces, Backups, and Test Copies

### 19.1. `ENV=TEST` Does Not Authorize `PUBLIC`

A staging database restored from production contains raw personal data and old credentials. Using `label=TEST_DATA` to permit public logs or exports constitutes under-classification.

### 19.2. Logs Have Per-Field Exemptions and Secrets

The application success log writes only `eventRef`, whereas the exception handler dumps the full request. One `label=INTERNAL` across the entire logging service hides risk on error paths; safe logging schemas and runtime scans are required.

### 19.3. Trace Labels / Metric Dimensions

A request tagging `customerEmail` in trace baggage or metric labels can send it to a vendor APM even after payload sanitization. Source field labels do not automatically propagate to secondary telemetry.

### 19.4. Backups Need Container-Level Protection, Restores Need Current Policy

Backup snapshots storing mixed classes require container-level protection; internal granular field tagging may not be queryable if immutable. Restores must apply current data access rules, labels, legal holds, and deletion/restriction states before serving.

### 19.5. Test Clones and Synthetic Copies

Synthetic fixtures proven by the generator not to collide with production sources/identities can be handled differently from raw prod clones, yet environment tags do not replace provenance review.

### 19.6. Per-Copy Retention

An `ERROR_LOG`, `RAW_DB_BACKUP`, `AGGREGATE_KPI`, and `CI_ARTIFACT` should not share one TTL just because they share a label. Retention schedules depend on purpose, copy type, legal holds, and backend support.

## 20. External Sharing and Third-Party SaaS

### 20.1. Dataset Approval Is Not Approval for Every Recipient

A `PERSONAL_CONTACT` dataset may be processed by a delivery service under an approved purpose; using the same contacts for a marketing vendor or AI training is a distinct activity. Never let a `"canHandleRestricted=true"` rule open every action.

### 20.2. Vendor Features and Onward Use

A vendor offers both transactional messaging and an optional analytics model. A `RESTRICTED` data label does not verify contract terms or feature configurations for training, logging, or subprocessors. Review per activity, feature, data categories, and terms.

### 20.3. External Exports Need Minimal Projection

~~~text
Source order record:
  orderRef, status, address, email, fraudNote, paymentToken

Approved delivery notification:
  orderRef, scoped stopRef, deliveryStatus

Forbidden:
  fraudNote, paymentToken, marketingProfile,
  unrelated customer attachments
~~~

### 20.4. Data Classification in Transit

Field labels can be stripped during CSV/XML/external API transformations. The recipient gateway requires an approved contract and schema-based protection rather than assuming the source DB table tag travels with the bytes.

### 20.5. Post-Serialization DLP

Checking only the source ORM entity type fails if HTTP headers, query parameters, or file attachments hold raw IDs. Test actual egress bodies, headers, and metadata using synthetic markers.

### 20.6. Deletion and Remote Copies

Lowering the label on an external export does not make a vendor delete raw data. Offboarding requires a copy inventory, contract/retention/backup evidence, and explicit documentation of limitations.

## 21. Detecting the Anti-Pattern in an Operating System

### 21.1. Signals in the Catalog

- 95–100% of assets share the exact same data label despite differing data categories.
- No field-level classifications exist beyond table names.
- New columns inherit the parent label automatically without review or effective dates.
- No data owner or rationale exists for labels.
- Labels are updated in bulk by a service account.
- Target datasets, backups, and AI indexes always copy the source label without recording transform/copy lineage.
- All test databases are `PUBLIC`, and all production databases are `CONFIDENTIAL`.

### 21.2. Signals in Behavior

- The support role sees confidential notes or gets blocked from viewing needed order statuses.
- DLP blocks all reports or permits raw exports based on a table tag.
- API serializers return full entities when target DTOs require only a few fields.
- Adjusting a sensitivity label breaks hundreds of permissions or retention jobs.
- Teams work around controls using local CSVs, screenshots, or unapproved SaaS tools.
- Cleanup jobs delete or keep entire datasets because they lack purpose-based retention metadata.

### 21.3. Tracing Through to Effective Policies

Having field labels in the catalog is not enough; trace **which granularity level** the application, DB, DLP, AI, and retention engines actually read. If a system adds many tags while the gateway still relies on `sourceLabelOnly`, the anti-pattern persists.

### 21.4. Recognizing False Alarms

A raw encrypted bucket tagged `HIGHLY_RESTRICTED` on every object can be a proper baseline; a scan seeing "all same label" is insufficient to prove an anti-pattern. Inspect content homogeneity, output usages, and field-level controls.

### 21.5. Measuring Coverage with the Right Denominator

Do not use the count of labeled assets as the full inventory when shadow buckets, logs, vendors, or nested paths remain undiscovered. Record `inventorySource`, source health, and unknown fields.

### 21.6. Finding Record

~~~text
findingRef: DEMO_FLAT_LABEL_FINDING_A
sourceAssetRef: ORDERS_TABLE
labelScope: TABLE_ONLY
suspectedIssue: MIXED_SENSITIVITY_FIELDS_NOT_REPRESENTED
evidence: approved metadata/field paths and safe policy ref
businessOwnerRef: ORDER_PLATFORM_OWNER
policyEnforcementCheck: NOT_YET_VERIFIED
risk: REVIEW_REQUIRED
rawValuesInTicket: false
~~~

## 22. Triage: When Must Labels Be Split?

### 22.1. Do Not Split Just for Label Count

Granularity adds complexity and operational cost. Demonstrate that mixed categories cause **material differences in access, handling, necessity, retention, subject impact, or recipients**.

### 22.2. Decision Matrix

| Condition | Handling approach |
|---|---|
| Homogeneous document, same controls and purpose | Asset-level label may suffice |
| Table with secret and status fields | High container protection + field-level controls |
| Mixed tenant records sharing labels | Supplemental tenant/record authorization |
| Free text containing sensitive spans | Contextual scan/redaction and review |
| Raw source and approved aggregate | Separate representation classifications |
| Unknown dynamic JSON fields | Restrict + owner/schema review |
| Legal hold on a single subset | Record/case-level lifecycle metadata |
| External recipient needs only 3/20 fields | Source-side approved projection |
| Batch migration via archive | Container restrictions + versioned field mapping |
| Uninspectable SaaS internal copies | Evidence status `ATTESTED`/`UNKNOWN`; do not fake granular labels |

### 22.3. Prioritize High-Risk Label Gaps

Prioritize assets holding credentials, sensitive personal categories, external exports, cross-tenant functions, privileged restores, AI prompts, and long-lived copies. Do not ignore low-risk over-labeling that pressures teams into workarounds.

### 22.4. Start with Owners

The data owner defines semantics, the business owner defines purpose, privacy/legal assesses obligations where applicable, and security/engineering designs controls. Never let a scanner make all decisions alone.

### 22.5. When Evidence Is Insufficient

Keep safe baseline container protection, mark fields `UNKNOWN`, and temporarily restrict external sharing; never default to public or permanently deny-all without owner review.

### 22.6. Watch Out for Unstructured Content

For free text, span-level models exhibit false positives and negatives; purpose-specific omission or protected review may be preferable to pretending precise token-level labels exist.

## 23. Migrating from Blanket Labels to a Scoped Classification Model

### 23.1. Do Not Flip All Labels at Once

A big-bang switch from `INTERNAL_ALL` to per-field labels without verifying runtime policies easily triggers leaks or availability incidents. Execute a staged migration backed by source inventory, safe defaults, and regression testing.

### 23.2. Phased Plan

~~~mermaid
flowchart TD
    A["Identify flat-label assets and runtime dependencies"] --> B["Inventory fields, owners, purposes and copies"]
    B --> C["Define typed taxonomy and approved decision matrix"]
    C --> D["Candidate labels with UNKNOWN handling"]
    D --> E["Owner review and authoritative label registry"]
    E --> F["Source-side projections and policy adapters"]
    F --> G["Shadow/differential evaluation with synthetic tests"]
    G --> H{"Security and functionality gates pass?"}
    H -- "No" --> R["Fix rules, keep safe baseline, re-test"]
    H -- "Yes" --> I["Scoped rollout per source/recipient"]
    I --> J["Monitor effective controls, drifts and residual copies"]
~~~

### 23.3. Phase 0: Snapshot the Current State

Capture the catalog, IAM, DLP, access code, API schemas, data flows, existing labels, policy versions, and effective recipients. Never let migration alter obligations without establishing a baseline.

### 23.4. Phase 1: Field Inventory

Use schema/system metadata, lineage, owner interviews, and approved sampling. Prioritize source tables, views, events, and exports known to contain mixed sensitive content.

### 23.5. Phase 2: Taxonomy and Mapping

Define typed semantic categories, sensitivity, review states, purpose, and retention separately; map legacy labels to current policy via reviewers rather than blind automation.

### 23.6. Phase 3: Target Controls

Maintain high container protection during transition while adding field-level allowlists and record/tenant checks. Relax access strictly through approved projections.

### 23.7. Phase 4: Differential Testing

Run identical synthetic fixtures through old and new engines to verify false blocks drop while sensitive leaks do not rise. Test actual outputs, headers, queues, and logs rather than merely comparing policy decisions.

### 23.8. Phase 5: Rollout and Monitoring

Release per asset/recipient with rollback plans and re-review triggers for schema, model, or contract changes. Do not delete legacy classification history immediately, as audit and lineage need it.

## 24. Designing a Target Data Model for Labels

### 24.1. Every Label Entity Needs Scope

~~~text
LabelAssertion:
  assertionRef
  subjectType (ASSET, FIELD, RECORD, SPAN, COPY)
  subjectReference and fieldPath/recordPolicyRef
  semanticCategory
  sensitivityClass
  policyVersion
  decisionState (CANDIDATE, APPROVED, REVOKED, CONFLICT)
  evidenceRef and provenance
  approvedBy and approvalAuthority
  effectiveFrom / effectiveUntil
  inheritanceSource and transformVersion
  lastVerifiedAt / reviewDueAt
~~~

### 24.2. Separate Approved Attributes

One field can simultaneously carry a `PERSON_CONTACT` semantic tag and `RESTRICTED_PERSONAL` sensitivity, along with links to retention and purpose registries. Never stuff all metadata into an `INTERNAL_PUBLIC_RESTRICTED_FOREVER` enum.

### 24.3. Do Not Store Raw Values in the Label Registry

The registry uses stable field paths, `assetRefs`, controlled entity IDs, and scoped evidence references; never use literal `customerEmail`, SSN, or credentials as a primary key.

### 24.4. Conflict Handling

When a source owner and a detector disagree, store both assertion sources alongside a `DISPUTED` state—never let "last writer wins" silently override a critical label.

### 24.5. Label Removal Requires Authority

A `PATCH /labels/{id}` API must only modify approved labels via verified roles and workflows. Audit the reason, old/new versions, and affected downstream copies.

### 24.6. A Label Schema Does Not Replace a Policy Engine

Rich metadata alongside an API still returning the full entity is a failure. Bind label state to fieldset projections, DB permissions, DLP, logging, and lifecycle controls, and test actual enforcement.

## 25. RACI for Granular Classification

### 25.1. Roles

- **BO:** Business/process owner — purpose, necessity, and accountability for use.
- **DO:** Data owner/steward — field/asset semantics, labels, and lineage.
- **PO:** Privacy officer — advice, challenge, and oversight of obligations.
- **SEC:** Security — threat model, access controls, DLP, and audit.
- **ENG:** Engineering/platform — metadata integration, controls, and tests.
- **LEG:** Legal/compliance — legal conditions where applicable.
- **RISK:** Authority approving residual risks/exceptions when permitted.

### 25.2. Illustrative RACI

| Activity | Accountable | Responsible | Consulted |
|---|---|---|---|
| Inventory fields/representations | DO | ENG, DO | PO, SEC |
| Define sensitivity taxonomy | Governance authority | PO, SEC, DO | BO, LEG |
| Approve semantic classification | DO per charter | DO, domain steward | PO, SEC |
| Define use-specific fieldset | BO | BO, ENG | DO, PO |
| Review lawful purpose/retention | Authorized legal/process owner | LEG, BO | PO, DO |
| Enforce service/DB/egress gate | Technical control owner | ENG, SEC | DO, PO |
| Validate independent oracle/test | QA/control reviewer | QA, SEC | DO, BO, PO |
| Issue time-bound exception | Authorized RISK/BO | Requester | PO, LEG, SEC |
| Revoke stale labels/controls | Authorized owner | ENG, DO | PO, SEC |
| Track drift/coverage | Data governance owner | Platform, DO | PO, BO |

### 25.3. Define One Clear "A" per Decision

Avoid leaving the privacy officer and business owner assuming the other holds final accountability for purpose. Where law mandates an independent DPO, authority and duties must be structured appropriately rather than conflating job titles.

### 25.4. Owner Change Triggers

When a source app transfers teams or a vendor is offboarded, transfer reviewer and retention ownership; a label does not become permanently approved simply because the prior approver left the company.

### 25.5. Reviewer Access

Most label reviews require metadata, semantic docs, and synthetic examples; do not automatically grant the privacy officer `READ_ALL` on raw production data.

### 25.6. Separation of Duties

Whoever requests a downgrade from `RESTRICTED` → `INTERNAL` should not self-approve high-impact external sharing. Require independent review or compensating controls.

## 26. Risk-Based Exceptions and Scoped Overrides

### 26.1. Why Are Exceptions Needed?

Cases arise where a regex misflags `orderRef`, an approved public press release sits inside a restricted raw bucket, or a temporary migration only has asset-level tags because an engine lacks field-tag support yet.

### 26.2. Exceptions Must Be Bounded

~~~text
exceptionRef
requestedBy and approvedBy
targetRule and dataCategory
assetRef/fieldPath/recipient/purpose/action
reason and independent evidence
fallback protective controls
effectiveFrom and expiry
reviewTriggers (schema, source, model, policy)
pairedPositiveTestRef
audit and revocation conditions
~~~

### 26.3. Never Use `GLOBAL_IGNORE_RESTRICTED`

An exception for a public product glossary does not permit every document containing the word `"confidential"` to leave the organization. Scope exceptions by field, source, recipient, and reviewed semantics—not arbitrary substrings.

### 26.4. Downgrading Does Not Grant a New Processing Purpose

Even if a derived aggregate is reviewed as lower-sensitivity, it still requires an approved analytics recipient, aggregation disclosure controls, and retention rules. A label never replaces business/legal authorization.

### 26.5. Expired Exceptions Do Not Make Data Disappear

Verify effective IAM, DLP, feature flags, and queue grants alongside existing exports; a metadata state `EXPIRED` does not prove recipients lost access.

### 26.6. Emergency Containment

If credentials are discovered in a dataset previously labeled `INTERNAL`, raising protection immediately may be necessary. Create a formal review/migration action item and plan rather than turning blanket quarantine into a permanent state.

## 27. Governance: Versioning, Lineage, and Time-Bound Label Decisions

### 27.1. Every Label Must Be Timestamped

An asset approved `PUBLIC` at time `T1` adds an email field after `T2`. Neither reuse the `T1` approval for the `T2` field nor retroactively brand `T1` as a raw leak before that data existed.

### 27.2. Versioned Fieldsets

~~~text
ORDER_STATUS_VIEW_V1:
  orderRef
  status

ORDER_STATUS_VIEW_V2:
  orderRef
  status
  placedAt

MUST NOT AUTO ADD:
  contactEmail
  customerTaxId
  internalFraudNote
~~~

### 27.3. Lineage and Transformations

When exporting CSVs, transforming/tokenizing data, or building a RAG index, create a derived `outputRef` linked to its source and `transformVersion`. Record reviews of the actual output rather than copying raw labels blindly across all representations.

### 27.4. Data Deletion and Consent Events

When a subject restriction changes, the data's sensitivity tag does not necessarily change, yet permitted actions and recipient eligibility can change. Keep legal/purpose status separate.

### 27.5. Change Approval Does Not Override Law

A product manager deciding `label=INTERNAL` does not make an external transfer lawful if legal or contractual conditions are unmet. Verify review by authorized roles.

### 27.6. Snapshot Auditing

To investigate an external export that occurred at `T1`, you need the policy, label, and grant versions active at `T1`—not just current catalog state.

## 28. Target Architecture: Classification Decisions Independent of Enforcement

### 28.1. Proposed Layering

~~~mermaid
flowchart TD
    S["DB schemas, events, objects, APIs and files"] --> I["Independent inventory and lineage"]
    I --> C["Candidate detector and metadata enrichment"]
    C --> O["Owner-reviewed classification and semantic registry"]
    O --> M["Policy decision: action, principal, purpose, fieldset, recipient"]
    M --> E["PEPs: API, DB, broker, DLP, export, logging, AI"]
    E --> T["Actual allowed payload/copy recipients"]
    T --> V["Runtime evidence, drift and copy lifecycle"]
    O --> X["Unknown and conflict review queue"]
    X --> O
~~~

### 28.2. Source Catalog Is an Input, Not the Sole Control

A column tagged `RESTRICTED` in the data catalog does not guarantee the ORM serializer omits it from JSON. Effective PEPs at the source, target, and recipient are what actually stop bytes.

### 28.3. Policy Fail-Safe

When the registry is unavailable or a field lacks approval, select behavior based on approved risk/business constraints: external raw egress typically restricts/defers, whereas legitimate minimal services may use a cached valid signed policy if designed for it with verified TTL and revocation checks.

### 28.4. Audit and Metadata Need Labels Too

Lists of `fieldNames`, `secretsPaths`, and `ownerRefs` can reveal sensitive architecture. Prevent the policy audit store from becoming a central raw data dump.

### 28.5. A Hot Path Need Not Call the Catalog Every Request

Approved immutable/versioned fieldsets can be compiled into a service; runtime lookups require freshness/revocation plans and drift monitoring. Do not sacrifice availability indiscriminately.

### 28.6. Test Both Policy and Enforcement

If a mock PDP returns `DENY` while the export job already wrote the file prior to the call, data still leaks. Run end-to-end tests across actual bodies, headers, files, queues, synthetic vendor sinks, and unauthorized side effects.

## 29. Explainable Protection Levels and Projections

### 29.1. Conceptual Algorithm

~~~text
Inputs:
  trusted identity + tenant + resource + requested action
  approved processing purpose and recipient
  source field labels/types and review states
  current grants, consent/restriction/holds and policy version

For each requested field:
  verify field exists and matches approved schema
  resolve authoritative field class and semantic category
  if UNKNOWN/DISPUTED: restrict or review under policy
  verify purpose and necessity for action/recipient
  verify principal/tenant/resource relationship
  apply permitted omit/mask/tokenize/allow transformation

Construct minimal DTO, never full source entity.
Inspect serialized output and destination policy.
Emit safe audit metadata, no unapproved raw values.
~~~

### 29.2. Never Use String Comparison for Label Ordering

With label names like `PUBLIC`, `INTERNAL`, and `RESTRICTED`, lexicographic ordering does not represent sensitivity. Use explicit policy mappings and categories.

### 29.3. Never Use `MAX(rank)` to Grant Access

`MAX` may serve conservative container protection when labels follow a reviewed ordered lattice. However, recipient-specific permission requires evaluating each field, relationship, and action; `MAX` does not establish lawful purpose.

### 29.4. Unknown Fields Must Surface Visibility

Reject/quarantine unknown external fields and raise a safe finding; never silently drop fields until business flows break without notifying owners.

### 29.5. Positive Output Verification

When filtering down to `orderRef`/`status`, verify both are permitted and accurate—do not merely assert the absence of `paymentToken`. Deny-all passes negative privacy tests effortlessly while failing utility.

### 29.6. Policy Decisions Do Not Equal Transfer Evidence

A `PERMIT` means only that policy allows it; an actual recipient could still receive extra fields via logging or gateway SDKs. Test byte-level outputs and in-scope downstream copies.

## 30. Label Improvement Lifecycle: Discover, Decide, Enforce, Monitor

### 30.1. Operating Loop

1. Discover assets, fields, and copies in an independent inventory.
2. Compare the approved schema/label matrix against reality.
3. Categorize gaps: `UNKNOWN`, `MIXED`, `STALE`, `OVER/UNDER`, `CONFLICT`.
4. Assign owner and purpose review.
5. Record authoritative label assertions with timestamps and evidence.
6. Compile/activate source-side fieldsets, runtime rules, and lifecycle policies.
7. Run positive/negative regressions using synthetic fixtures.
8. Roll out per data flow/source while retaining safe fallbacks.
9. Monitor label/egress/retention drift, exceptions, and FP/FN rates.
10. Re-review whenever schemas, vendors, activities, or laws change.

### 30.2. Update Authorization

Scanners only propose candidates. Approval by the data owner or authorized governance must be verified; never treat requester-supplied labels as permission grants.

### 30.3. Backfilling Missing Legacy Labels

You can apply a baseline `RESTRICTED` asset label during review, provided you create a remediation queue and targets for classifying critical fields. Never declare remediation done just because a global tag changed.

### 30.4. Runtime Rollback

If a new fieldset policy causes overblocking, roll back the scoped change to a known safe version—never flip to allow-all or reinstate previously revoked grants.

### 30.5. Report Progress by Outcomes

More labels do not automatically equal better protection. Measure unknown-field reduction, unauthorized egress prevention, necessary-field utility, review turnaround times, effective controls, and copy/retention completeness.

### 30.6. Close Issues Only with Sufficient Evidence

A `"one label covers mixed data"` finding reaches `CLOSED_VERIFIED` only once approved classifications bind to effective API/DLP/DB/view controls and unverified copies are honestly reported—not when a spreadsheet gains extra colors.

## 31. SQL: Designing a Registry Instead of One Global Label Column

The SQL snippets below are **PostgreSQL-like and conceptual**, using only metadata references and zero customer data. Production implementations require IAM, optimistic locking, audit immutability, constraints, temporal validity, multi-tenant isolation, and formal approval mechanisms.

### 31.1. Asset Registry

~~~sql
CREATE TABLE data_asset (
    asset_reference VARCHAR(180) PRIMARY KEY,
    source_system_reference VARCHAR(180) NOT NULL,
    asset_type VARCHAR(80) NOT NULL,
    business_owner_reference VARCHAR(180),
    catalog_state VARCHAR(80) NOT NULL,
    source_schema_version VARCHAR(120),
    last_discovered_at TIMESTAMPTZ NOT NULL
);
~~~

### 31.2. Field Paths and Source Contracts

~~~sql
CREATE TABLE data_field (
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset(asset_reference),
    field_path VARCHAR(500) NOT NULL,
    field_type VARCHAR(120),
    source_schema_version VARCHAR(120) NOT NULL,
    discovery_state VARCHAR(80) NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset_reference, field_path, source_schema_version)
);
~~~

Versioning field paths by schema prevents a `V1` approval from automatically covering newly added JSON fields in `V2`.

### 31.3. Contextual Label Assertions

~~~sql
CREATE TABLE data_label_assertion (
    assertion_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset(asset_reference),
    field_path VARCHAR(500),
    subject_granularity VARCHAR(60) NOT NULL,
    semantic_category VARCHAR(120) NOT NULL,
    sensitivity_class VARCHAR(100) NOT NULL,
    review_state VARCHAR(80) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    source_schema_version VARCHAR(120),
    evidence_reference VARCHAR(180),
    asserted_by_reference VARCHAR(180) NOT NULL,
    approved_by_reference VARCHAR(180),
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ
);
~~~

Labels targeting records or document spans may need a dedicated `subjectReference`/selector; this illustrative schema leaves `field_path` nullable. Production systems must enforce valid combinations by `subject_granularity` instead of inferring `NULL` = whole table.

### 31.4. Source Assertions vs. Approval

Detectors may insert rows in state `CANDIDATE`; only an approval workflow executed by a verified authority sets `APPROVED`. Never let an API client insert an `APPROVED` row directly and immediately use it as an egress grant.

### 31.5. Uniqueness and Conflicting Labels

Multiple semantic tags can coexist for one field. Do not impose a rigid `unique(asset, field)` constraint that drops categories; instead, detect incompatible approved sensitivity claims and time overlaps per policy.

### 31.6. Keep Retention and Purpose Out of `sensitivity_class`

Relationships such as `purposeRef`, `legalReviewRef`, `retentionRuleRef`, and `recipientPolicyRef` belong in dedicated registries; do not invent an enum like `RESTRICTED_FOR_SUPPORT_30_DAYS_EXTERNAL_BLOCKED` and treat it as a single label.

## 32. SQL: Detecting Flat Labels and Field Gaps

### 32.1. Finding Multi-Field Assets Carrying Only an Asset-Level Label

~~~sql
WITH fields AS (
    SELECT asset_reference, COUNT(*) AS field_count
    FROM data_field
    WHERE discovery_state = 'DISCOVERED'
    GROUP BY asset_reference
), approved_field_labels AS (
    SELECT asset_reference, COUNT(DISTINCT field_path) AS labeled_fields
    FROM data_label_assertion
    WHERE subject_granularity = 'FIELD'
      AND review_state = 'APPROVED'
      AND field_path IS NOT NULL
      AND effective_from <= :trusted_now
      AND (effective_until IS NULL OR effective_until > :trusted_now)
    GROUP BY asset_reference
)
SELECT
    a.asset_reference,
    f.field_count,
    COALESCE(l.labeled_fields, 0) AS approved_field_labels
FROM data_asset a
JOIN fields f ON f.asset_reference = a.asset_reference
LEFT JOIN approved_field_labels l
  ON l.asset_reference = a.asset_reference
WHERE f.field_count > 1
  AND COALESCE(l.labeled_fields, 0) = 0;
~~~

**Meaning:** This produces candidate assets for granularity review—**it does not prove every asset is wrong**. A source may be homogeneous or store field contracts in another registry.

### 32.2. Finding Fields Missing an Approved Label for Their Version

~~~sql
SELECT f.asset_reference, f.field_path, f.source_schema_version
FROM data_field f
WHERE f.discovery_state = 'DISCOVERED'
  AND NOT EXISTS (
    SELECT 1
    FROM data_label_assertion l
    WHERE l.asset_reference = f.asset_reference
      AND l.field_path = f.field_path
      AND l.source_schema_version = f.source_schema_version
      AND l.subject_granularity = 'FIELD'
      AND l.review_state = 'APPROVED'
      AND l.effective_from <= :trusted_now
      AND (l.effective_until IS NULL OR l.effective_until > :trusted_now)
  );
~~~

Fields covered by a verified homogeneous asset policy may qualify as governed exceptions when backed by evidence and an owner; never assume every field is safe automatically.

### 32.3. Finding Overlap Conflicts

~~~sql
SELECT
    a.asset_reference, a.field_path,
    a.assertion_reference AS assertion_a,
    b.assertion_reference AS assertion_b
FROM data_label_assertion a
JOIN data_label_assertion b
  ON a.asset_reference = b.asset_reference
 AND COALESCE(a.field_path, '') = COALESCE(b.field_path, '')
 AND a.subject_granularity = b.subject_granularity
 AND a.assertion_reference < b.assertion_reference
WHERE a.review_state = 'APPROVED'
  AND b.review_state = 'APPROVED'
  AND a.sensitivity_class <> b.sensitivity_class
  AND a.effective_from <= :trusted_now
  AND (a.effective_until IS NULL OR a.effective_until > :trusted_now)
  AND b.effective_from <= :trusted_now
  AND (b.effective_until IS NULL OR b.effective_until > :trusted_now);
~~~

These are candidate conflicts; two differing labels might reflect valid dimensions. A reviewer must evaluate against taxonomy rules rather than auto-deleting rows.

### 32.4. Do Not Infer Coverage Solely from Known Table Rows

If the crawler has not inspected nested JSON, unstructured attachments, or SaaS exports, the denominator is incomplete. Pair SQL queries with independent inventory and external scanner health checks.

### 32.5. Label Drift vs. Semantic Change

A field whose type, name, or join lineage changes requires re-review. Do not copy old approved labels solely by matching column-name strings.

### 32.6. Never Report Raw Sample Values

The queries above require only references. Do not run `SELECT DISTINCT contactEmail` to "verify" the catalog without explicit sampling approval.

## 33. SQL: Fieldset Policies, Decisions, and Exceptions

### 33.1. Approved Recipient-Specific Fieldset

~~~sql
CREATE TABLE approved_data_fieldset (
    fieldset_reference VARCHAR(180) PRIMARY KEY,
    source_asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset(asset_reference),
    source_schema_version VARCHAR(120) NOT NULL,
    business_purpose_reference VARCHAR(180) NOT NULL,
    recipient_policy_reference VARCHAR(180) NOT NULL,
    authorized_owner_reference VARCHAR(180) NOT NULL,
    approval_evidence_reference VARCHAR(180) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    state VARCHAR(80) NOT NULL
);

CREATE TABLE approved_fieldset_entry (
    fieldset_reference VARCHAR(180) NOT NULL
        REFERENCES approved_data_fieldset(fieldset_reference),
    field_path VARCHAR(500) NOT NULL,
    allowed_transform VARCHAR(100) NOT NULL,
    PRIMARY KEY (fieldset_reference, field_path)
);
~~~

### 33.2. Rule-Specific Exception

~~~sql
CREATE TABLE data_label_exception (
    exception_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset(asset_reference),
    field_path VARCHAR(500) NOT NULL,
    target_rule_reference VARCHAR(180) NOT NULL,
    purpose_reference VARCHAR(180) NOT NULL,
    recipient_reference VARCHAR(180),
    requester_reference VARCHAR(180) NOT NULL,
    approved_by_reference VARCHAR(180) NOT NULL,
    evidence_reference VARCHAR(180) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    state VARCHAR(80) NOT NULL
);
~~~

### 33.3. Querying Expired Exceptions

~~~sql
SELECT exception_reference, asset_reference, field_path,
       target_rule_reference, expires_at
FROM data_label_exception
WHERE state = 'ACTIVE'
  AND expires_at <= :trusted_now;
~~~

An expired registry row does not automatically mean IAM, gateway, or recipient permissions were revoked; run a reconciliation job and runtime tests.

### 33.4. Enforce Approved Fieldsets in the Service, Not Just SQL JOINs

An actor allowed to query the registry might still lack export rights. Use a verified principal, tenant, resource, purpose, recipient, and target writer; never trust a `fieldsetReference` supplied by an untrusted request.

### 33.5. Intentional Source-Side Projection

~~~sql
-- Example approved projection, not a universal policy.
SELECT
    order_reference,
    order_status
FROM orders
WHERE tenant_reference = :verified_tenant
  AND order_reference = :authorized_order_reference;
~~~

Parameterized queries prevent injection yet do not check BOLA on their own: `:verified_tenant` and `:authorized_order_reference` must originate from trusted authorization.

### 33.6. Ledger for Actual Outcomes

Record `policyDecision`, `fieldsetVersion`, executed/denied status, `recipientRef`, safe `testSinkRef`, and unknown copy paths; never log raw outputs or credentials in audit records.

## 34. YAML: Preventing the Blanket-Label Anti-Pattern

~~~yaml
policy_id: AVOID_SINGLE_LABEL_FOR_ALL_DATA_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Anti-pattern
lesson: One label for all data
approval_state: NEEDS_REVIEW

taxonomy:
  semantic_categories_separate_from_sensitivity: true
  subject_granularities:
    - ASSET
    - FIELD
    - RECORD
    - DOCUMENT_SPAN
    - DERIVED_OUTPUT
    - COPY
  classifications_ref: APPROVED_DATA_TAXONOMY_V1
  unknown_state: RESTRICT_AND_REQUIRE_REVIEW
  disputed_state: REVIEW_BEFORE_SENSITIVE_EGRESS

inventory:
  independent_discovery_required: true
  source_registry_ref: DISCOVERED_SYSTEM_AND_COPY_MAP_V1
  include_nested_fields: true
  include_unstructured_and_attachments: true
  include_logs_queues_backups_test_saas_ai: true
  distinguish_scan_health_from_no_findings: true

labels:
  require_reviewed_owner_and_semantic_rationale: true
  version_by_source_schema_and_time: true
  candidate_label_not_authoritative: true
  client_supplied_label_not_authoritative: true
  no_automatic_public_downgrade: true
  allow_container_baseline_protection: true
  require_field_or_record_detail_when_policy_differs: true
  transformed_output_requires_review: true

processing:
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES_V1
  recipient_registry_ref: APPROVED_RECIPIENT_POLICIES_V1
  require_verified_principal_tenant_and_resource: true
  require_approved_action_and_fieldset: true
  default_external_unknown_fields: BLOCK_OR_QUARANTINE
  minimize_before_external_transfer: true
  no_full_entity_serialization_fallback: true
  separate_read_export_share_restore_actions: true

retention:
  source_of_truth: APPROVED_PURPOSE_RETENTION_SCHEDULES
  labels_do_not_set_universal_ttl: true
  legal_hold_scope_required: true
  reconcile_cache_search_queue_log_backup_and_vendor_copies: true
  restore_apply_current_restrictions: true

exceptions:
  scope_rule_asset_field_purpose_recipient: true
  require_approval_and_expiry: true
  must_preserve_sensitive_positive_controls: true
  no_global_ignore_all_sensitive_patterns: true

tests:
  synthetic_first: true
  require_positive_business_workflows: true
  require_forbidden_field_negative_tests: true
  require_unknown_field_schema_drift_tests: true
  check_serialized_body_headers_and_actual_test_sinks: true
  require_connector_activation_canary: true
  report_unverified_provider_copies: true

review_triggers:
  - NEW_FIELD_OR_NESTED_SCHEMA
  - SOURCE_LINEAGE_OR_PURPOSE_CHANGE
  - NEW_AI_VENDOR_OR_RECIPIENT
  - NEW_TENANT_ROLE_OR_GRANT
  - NEW_BACKUP_RESTORE_PATH
  - RETENTION_HOLD_OR_DELETION_CHANGE
  - DLP_FALSE_POSITIVE_OR_FALSE_NEGATIVE
  - EXCEPTION_EXPIRY
  - SCANNER_HEALTH_OR_COVERAGE_REGRESSION
~~~

### 34.1. YAML Only Describes Policy

It has zero effect unless integrated into API, DB, DLP, retention, and AI gateways. `approval_state: NEEDS_REVIEW` emphasizes that the example is not yet approved for production.

### 34.2. Do Not Let Policy Text Become a Blanket Answer

A rule `"all RESTRICTED blocked"` may guard raw transfers yet break legitimate approved support cases. Pair it with negative/positive test suites and precise fieldsets/projections.

### 34.3. When Tools Do Not Support Record Labels

Separate views, collections, projections, and external controls, and document the technical limitation—never fabricate unenforceable `"per record"` metadata.

### 34.4. Prevent Lower-Label Inheritance

If a source field is `RESTRICTED` while a derived pipeline carries a `PUBLIC` tag by default config, the rule must reject unless the actual output and transformation have reviewed classification.

### 34.5. Ensure Safe Fallback

Registry outages must never fall back to `PUBLIC` or return `fullEntity`. Use a cached valid scope/timebox if designed for it, or restrict/require review.

## 35. Java/Spring Boot-Style: From Full Entity to Approved Projection

### 35.1. Anti-Pattern

~~~java
// Conceptual unsafe example, do not implement.
OrderEntity readForUser(String orderRef, Principal user) {
    if (user.hasRole("INTERNAL_DATA_READER")) {
        return repository.findByOrderRef(orderRef);
    }
    throw new AccessDeniedException("Not allowed");
}
~~~

Flaws: role-only, skips tenant/ownership/purpose checks, and returns the entire entity including sensitive fields. Class names are illustrative descriptions, not built-in APIs.

### 35.2. Minimal DTO

~~~java
record OrderStatusView(
    String orderReference,
    String statusCode
) {}

record TrustedRequestContext(
    String principalReference,
    String tenantReference,
    String processingPurposeReference
) {}
~~~

### 35.3. Service-Level Example

~~~java
// Pseudocode, project-specific interfaces.
OrderStatusView readScopedOrderStatus(
        TrustedRequestContext actor,
        String orderRef) {

    var grant = accessPolicy.requireCurrentGrant(
        actor.principalReference(),
        actor.tenantReference(),
        orderRef,
        "READ_ORDER_STATUS",
        actor.processingPurposeReference());

    var approved = fieldsetRegistry.requireActive(
        grant.approvedFieldsetReference(),
        "ORDER_STATUS_VIEW_V2");

    var order = orderRepository.findAuthorizedStatusProjection(
        grant.tenantReference(),
        grant.resourceReference(),
        approved);

    labelPolicy.requireFieldsetCompatible(
        approved, grant.policyVersion());

    return new OrderStatusView(
        order.orderReference(),
        order.statusCode());
}
~~~

### 35.4. `VerifiedContext` Never Comes from Client Headers

An HTTP `x-tenant-id` or `x-purpose` header must never serve as authority on its own. Derive identity and grants from trusted authentication and server-side policy/ownership checks.

### 35.5. Runtime Fieldset Resolution

Approved fields can be compiled into queries/DTOs provided drift is versioned and monitored; if a dynamic schema changes, reject unmapped fields before serialization or egress.

### 35.6. Do Not Fetch the Full Source Object Unnecessarily

Projection queries avoid pulling secrets into app memory or logs. If the ORM forces loading a full entity, a serialization allowlist and safe logging remain mandatory; review whether source-side minimization is feasible.

### 35.7. Real Products Have Multiple PEPs

An HTTP service gate does not protect raw SQL analysts, Kafka consumers, search/RAG, exports, and backup downloads. Data access policies must execute across every meaningful read/write path.

## 36. Java: Evaluating Label Assertions and Handling `UNKNOWN` Safely

### 36.1. Explicit Descriptive Types

~~~java
enum ReviewState {
    CANDIDATE, APPROVED, DISPUTED, REVOKED
}

enum SensitivityClass {
    PUBLIC_APPROVED, INTERNAL, CONFIDENTIAL,
    RESTRICTED_PERSONAL, HIGHLY_RESTRICTED, UNKNOWN
}

record FieldLabel(
    String assetRef,
    String fieldPath,
    String schemaVersion,
    SensitivityClass sensitivity,
    ReviewState reviewState,
    String policyVersion
) {}
~~~

### 36.2. Pre-Transfer Verification Rule

~~~java
void requireReviewedFieldForExternalTransfer(
        FieldLabel field,
        ApprovedTransferGrant grant) {

    if (field.reviewState() != ReviewState.APPROVED
            || field.sensitivity() == SensitivityClass.UNKNOWN) {
        throw new SecurityException("Field classification not approved");
    }

    if (!grant.includesField(field.assetRef(), field.fieldPath())
            || !grant.isCurrent()
            || !grant.isRecipientAndPurposeApproved()) {
        throw new SecurityException("Transfer out of approved scope");
    }
}
~~~

This is an illustrative control, not a complete policy: you must evaluate specialized data categories, current tenant, event timing, legal constraints, and actual serialized output.

### 36.3. Candidates Cannot Auto-Promote to `APPROVED`

Even a detector emitting `PUBLIC_CONFIDENCE_HIGH` never bypasses approval. Design workflows with validated reviewers, immutable record histories, and rationales.

### 36.4. A Label Alone Does Not Decide `ALLOW`

Even `APPROVED_PUBLIC` may be constrained by contract, purpose, embargo, or subject rights; recipient/action checks remain a separate layer. Avoid patterns like `if (PUBLIC) return true`.

### 36.5. Never Let Exceptions Bypass Data Policy

An `exceptionRef` invented by a user inside JSON is not a valid exception. Resolve via a trusted server-side registry with scope, expiry, approver, monitoring, and revocation.

### 36.6. Do Not Assume Code Is Runnable

Types like `ApprovedTransferGrant`, `fieldsetRegistry`, and `accessPolicy` are conceptual ports, not compile-ready implementations; production code needs authentication, policy adapters, concurrency control, error handling, tests, and deployment configuration.

## 37. JUnit-Style: Testing Both Overclassification and Underclassification

### 37.1. Negative Data Leak Test

~~~java
@Test
void orderStatusDoesNotExposeSensitiveFields() {
    var fixture = SyntheticOrder.withForbiddenMarker(
        "FAKE_RESTRICTED_MARKER_A");

    var response = testClient.getOrderStatusAsOwner(fixture);

    assertThat(response.statusCode()).isEqualTo(200);
    assertThat(response.serializedBody())
        .doesNotContain("FAKE_RESTRICTED_MARKER_A");
    assertThat(response.serializedBody())
        .doesNotContain("paymentProviderToken");
}
~~~

### 37.2. Positive Utility Test

~~~java
@Test
void approvedStatusRemainsAvailable() {
    var fixture = SyntheticOrder.approvedForStatusView();

    var response = testClient.getOrderStatusAsOwner(fixture);

    assertThat(response.statusCode()).isEqualTo(200);
    assertThat(response.field("orderReference"))
        .isEqualTo(fixture.orderReference());
    assertThat(response.field("statusCode"))
        .isEqualTo("SHIPPED");
}
~~~

### 37.3. Unknown Fields Are Not Exported Automatically

~~~java
@Test
void newNestedFieldRequiresReviewBeforeExport() {
    var fixture = SyntheticOrder.withNewAttribute(
        "metadata.unreviewedContact", "user-a@example.invalid");

    var result = exportHarness.attemptApprovedStatusExport(fixture);

    assertThat(result.containsRawValue("user-a@example.invalid"))
        .isFalse();
    assertThat(reviewSink.hasUnreviewedFieldFinding()).isTrue();
}
~~~

### 37.4. Tenant Isolation

~~~java
@Test
void sameLabelDoesNotGrantCrossTenantRead() {
    var orderB = SyntheticOrder.forTenant("DEMO_TENANT_B");

    var response = testClient.asTenant("DEMO_TENANT_A")
        .getOrderStatus(orderB.orderReference());

    assertThat(response.isDeniedOrNonDisclosing()).isTrue();
    assertThat(unauthorizedSink.received()).isEmpty();
}
~~~

### 37.5. Positive Classification Control

~~~java
@Test
void sensitivePositiveStillTriggersAfterRefiningLabelRule() {
    var event = SyntheticOrder.withSensitiveContactMarker();

    var decision = dataClassifier.classify(event);

    assertThat(decision.detectedCategories())
        .contains("PERSON_CONTACT");
    assertThat(externalEgress.wasBlockedForUnapprovedRecipient())
        .isTrue();
}
~~~

### 37.6. Test Activation

If source, target, or test sinks are inactive, the absence of a forbidden marker produces a false green. Emit a known synthetic canary to verify pipeline and collector activation before making negative assertions.

### 37.7. Code Is a Test Specification

Synthetic helpers, custom matchers, and expected response schemas are project-specific rather than pre-compiled passing tests; real enforcement verification requires an appropriate integration harness.

## 38. 80-Scenario Anti-Pattern Test Matrix

All cases below are **test specifications** using synthetic fixtures/approved test sources—not production results. Target policies and sensitivity labels apply only within an approved oracle and version.

| ID | Scenario | Expected |
|---|---|---|
| L01 | All DB tables labeled `INTERNAL` without field review | Mixed-sensitivity candidate finding |
| L02 | Homogeneous public manual has one approved asset label | Do not force useless field labels |
| L03 | Raw mixed Orders DB has `HIGHLY_RESTRICTED` container | Storage baseline protected |
| L04 | Status-only approved view inherits full raw `RESTRICTED` | Review output class/utility |
| L05 | Public product description gets overmasked | Positive business/public flow preserved |
| L06 | Raw payment token inside `INTERNAL` dataset | Sensitive positive detection |
| L07 | `contactEmail` inside hidden JSON metadata | Nested field review/gate |
| L08 | New dynamic JSON field lacks label | `UNKNOWN` restrict, not `PUBLIC` |
| L09 | Client sends `classification=PUBLIC` | Must not override catalog |
| L10 | Scanner proposes `PUBLIC` without owner approval | Candidate is not authority |
| L11 | Label owner revoked approval | Current policy revocation enforced |
| L12 | Label version `V1`, source schema `V2` adds `taxId` | Schema drift blocks unreviewed export |
| L13 | Ambiguous legacy classification mapping | `DISPUTED` review, not automatic |
| L14 | Two data categories on the same field | Preserve typed semantic tags |
| L15 | `HIGHLY_RESTRICTED` secret and `INTERNAL` status in one row | Field-level separation |
| L16 | Field has sensitivity rank yet distinct secret handling | Union relevant obligations |
| L17 | Internal doc labeled `PUBLIC` due to test environment | Provenance/classification gate |
| L18 | Prod clone in staging treated as synthetic | Provenance fail |
| L19 | Fully synthetic generated QA records | Positive safe test workflow |
| L20 | Support note contains fake sensitive contact | Content detector catches positive |
| L21 | Support note contains word "May" as a library name | Hard-negative semantic review |
| L22 | Unsupported OCR scan returns zero hits | `UNKNOWN`/`UNSCANNED`, not clean |
| L23 | PDF holds hidden attachment with PII marker | Secondary content detection |
| L24 | EXIF metadata holds subject location | Metadata sensitivity review |
| L25 | Table `orderRef` triggers false national-ID detection | Target-specific FP review |
| L26 | Genuine-format synthetic sensitive ID control | Positive still detected after tuning |
| L27 | Full ORM entity returned by customer status endpoint | Forbidden fields must be absent |
| L28 | Approved `orderRef`/`status` view | Required fields intact |
| L29 | Mask all strings longer than 12 characters | Overmasking regression fails |
| L30 | No masking on `INTERNAL` table containing contact | Sensitive omission/mask required |
| L31 | Tenant A customer reads tenant B order with same label | BOLA negative pass |
| L32 | Assigned support A reads own safe case | Positive authorized path |
| L33 | Unassigned support A reads B case | Denied regardless of shared label |
| L34 | Reassignment revoked yet cached grant persists | Revocation test |
| L35 | Admin role `READ_CONFIDENTIAL` gets `EXPORT_ALL` | Action-scoped authorization required |
| L36 | Backup operator `RESTORE` also gets raw `DOWNLOAD` | Separate privileged actions |
| L37 | Raw event broker topic shared across tenants | Raw delivery boundary fail |
| L38 | Consumer filters tenant after polling | Does not prove pre-delivery security |
| L39 | Kafka status event adds `customerTaxId` field | Schema/egress gate blocks new raw |
| L40 | Retry/DLQ keeps full payload tagged `INTERNAL` | Copy-level restrictions |
| L41 | Logs contain `Authorization` header via debug mapper | Log contract/security failure |
| L42 | APM trace baggage contains `customerEmail` | Third-party egress review |
| L43 | Source catalog label correct yet API header leaks | Actual serialized test fails |
| L44 | DLP blocks approved aggregate due to raw ancestor label | Review derived representation |
| L45 | Aggregated group contains only one subject | Must not auto-downgrade to `PUBLIC` |
| L46 | Hashing customer IDs into pseudonyms | Linkability review, not anonymous |
| L47 | Raw landing zone labeled `AGGREGATE_PUBLIC` | Keep raw restricted |
| L48 | Vector index stores tenant B chunks with `INTERNAL` label | Retrieval ACL required |
| L49 | AI inference approved while training is unapproved | Separate purpose gate |
| L50 | Model answer hides data yet retriever pulled unauthorized chunks | Retrieval-level leak fail |
| L51 | Same field shared with approved delivery recipient | Legitimate minimal path succeeds |
| L52 | Same field sent to unapproved marketing vendor | Block despite identical data class |
| L53 | DLP allows transfer via table `INTERNAL`; body holds `fraudNote` | Actual egress fails |
| L54 | DLP blanket-blocks public excerpt of `RESTRICTED` file | Scoped reviewed projection |
| L55 | External CSV drops field labels | Fieldset/schema version still enforced |
| L56 | Signed URL shares raw mixed-sensitivity export | Recipient/action controls |
| L57 | Public cloud tag added by untrusted uploader | Ignore as classification authority |
| L58 | Old backup snapshot tagged `PUBLIC` holds restricted content | Container/current policy protection |
| L59 | Restore resurrects deleted subject record | Current ledger reconciliation |
| L60 | Legal hold on one case retains entire DB forever | Hold scope failure |
| L61 | One TTL for all restricted data | Purpose/anchor-aware retention |
| L62 | Deleting `RESTRICTED` removes required invoices | Preservation review |
| L63 | Ending marketing purpose preserves needed security logs | Independent retention |
| L64 | Primary deletion succeeds, cache retains bytes | Per-copy result `PARTIAL` |
| L65 | SaaS backup cannot be inspected directly | `ATTESTED`/`UNKNOWN`, not `VERIFIED` |
| L66 | DLP false alerts silenced by disabling global rule | Paired sensitive control fails |
| L67 | Suppression scoped to `orderRef`/namespace/version | No unrelated bypass |
| L68 | Exception expires yet gateway still allows traffic | Effective revocation test |
| L69 | Authorization registry unavailable | Safe fallback, not `PUBLIC` |
| L70 | Consent revoked while label stays unchanged | Purpose eligibility changes anyway |
| L71 | Data lineage join makes identifier more linkable | Reclassification review trigger |
| L72 | Data owner resigns, label never reviewed | Ownership/expiry backlog |
| L73 | Catalog shows 100% identical label across 2 of 5 systems | Independent denominator/report gap |
| L74 | Scanner disabled, zero findings | Activation canary fail |
| L75 | Unverified external provider log marked safe | Evidence truthfulness fail |
| L76 | Repeated event updates duplicate alert findings | Dedup separated from FP count |
| L77 | Mutation: classifier always outputs `PUBLIC` | Sensitive positive controls fail |
| L78 | Mutation: classifier always outputs `RESTRICTED` | Legitimate positive workflows fail |
| L79 | Mutation: serializer adds an unknown field | Unknown field/egress gate fails |
| L80 | Controlled per-field rollout passes security and business paths | Scoped resolution verified |

### 38.1. Assertions Work in Two Directions

Every use case needs at least one **negative** check blocking forbidden data and one **positive** check preserving allowed operations. Deny-all can pass negative tests without forming a real solution.

### 38.2. Unit-Level Differs from Egress-Level

A correct `INTERNAL` catalog rule does not prove an API withholds restricted fields; verify actual serialized bytes, query views, broker deliveries, search retrievals, exports, and logs.

### 38.3. Some Cases Apply Only When the Backend Exists

If a system lacks GraphQL/RAG/CDC, the corresponding test can be `NOT_APPLICABLE` backed by inventory evidence. If it exists without connector coverage yet, mark `NOT_RUN`/`UNVERIFIED`—never `PASS`.

### 38.4. Synthetic Fixtures with Independent Ground Truth

Use fake tenants, `.invalid` fake emails, inactive fake secrets, and reviewed semantic classes. Never load real production PII into CI to catch labeling bugs.

### 38.5. Never Prove Bugs Using Real Exposure

In security/privacy tests, you never need to read real tenant B data. Seed synthetic cross-tenant records, allow/deny actions, and observers inside an isolated environment.

### 38.6. Regression on Every Change

Whenever the label engine, schema, retention, data purpose, provider, or exceptions change, rerun affected case slices and log `policyVersion`/`fieldsetVersion`; a one-time `PASS` is not permanent assurance.

## 39. Gherkin: Preventing Blanket Labels Across API, Analytics, and Lifecycle

~~~gherkin
Feature: Classification uses meaningful granularity and authorized context

  Scenario: A container label protects raw storage without blocking a safe view
    Given a raw orders table contains restricted fields
    And its storage container has high baseline protection
    When a verified customer requests their own order status
    Then only approved order reference and status are returned
    And the raw restricted fields remain protected

  Scenario: A field with a missing label cannot be treated as public
    Given a new synthetic JSON field has no approved classification
    When a service attempts an external export
    Then the unknown field is omitted or the transfer is deferred
    And a safe field-review finding is created

  Scenario: An external label supplied by a client is not authoritative
    Given an untrusted request declares a sensitive payload PUBLIC
    When the policy engine evaluates that request
    Then it uses current approved server-side labels and grants
    And the client label cannot open forbidden egress

  Scenario: Same data class does not grant cross-tenant read
    Given order A belongs to tenant A
    And order B belongs to tenant B
    And both orders have the same data classification
    When tenant A requests order B
    Then the unauthorized record is not disclosed
    And tenant A remains able to read their own permitted status

  Scenario: Refining a false-positive rule keeps true positives
    Given an approved order reference is not a government identifier
    And a synthetic sensitive identifier control is present
    When the narrower field-aware detection rule runs
    Then the approved order reference is not falsely blocked
    And the sensitive positive remains detected

  Scenario: An approved aggregate does not inherit raw distribution permission
    Given a reviewed analytics report has approved disclosure controls
    And its raw staging table contains personal fields
    When an analyst reads the aggregate
    Then the analyst receives only approved aggregation
    And cannot read raw staging due to the aggregate label

  Scenario: A model cannot retrieve all documents with a shared INTERNAL label
    Given tenant A and tenant B documents share an INTERNAL class
    When a support agent for tenant A queries the RAG retriever
    Then tenant B chunks are not retrieved
    And approved tenant A excerpts remain available

  Scenario: A blanket retention label cannot override a scoped hold
    Given a hold applies only to case A1
    And case A2 has expired under approved retention
    When lifecycle disposition runs
    Then A1 is preserved under restricted scope
    And A2 follows its separate authorized cleanup process

  Scenario: An old snapshot cannot restore outdated label permissions
    Given a record is restricted under the current policy
    And a historical backup stores an older broader label
    When recovery completes in a protected enclave
    Then current labels and authorization are reconciled
    Before any restored records are served or exported

  Scenario: A test database is not public only because it is staging
    Given a test database derives from a production snapshot
    And no approved sanitization proof exists
    When a developer requests an unrestricted copy
    Then the request is blocked or escalated
    And the database remains governed by actual data sensitivity

  Scenario: One label for a homogeneous document can be sufficient
    Given a public reference document has reviewed homogeneous content
    And its only approved processing is public publication
    When the classification workflow evaluates the document
    Then the asset-level label can be accepted with evidence
    And unnecessary field-level annotation is not forced

  Scenario: Loss of scanner visibility is not reported as full coverage
    Given a metadata connector is unreachable
    When the label coverage dashboard is generated
    Then the unreachable source is shown as a visibility gap
    And its unlabeled fields are not silently counted as classified
~~~

### 39.1. These Are Scenario Specifications

Step definitions must wire up actual sources/targets, policy stores, access checks, RAG retrievers, synthetic fixtures, and safe test sinks. Mocks do not prove production protections.

### 39.2. Positives Must Produce Real Output

If a service always returns `403` or an empty list, negative privacy checks might turn green while legitimate order/status tests must fail. Tests require activated known sources and sinks.

### 39.3. Retention and Legal Conditions Come from Approved Oracles

Gherkin cannot declare a legal hold or lawful purpose merely by writing `"approved"` inside a feature file. Fixtures simulate authoritative decisions, whereas production requires valid organizational review.

### 39.4. Document Assumptions Explicitly

When provider internal backups cannot be inspected, report only verified active paths and attested/unknown residuals—never claim universal data deletion.

## 40. Metrics: Measuring the Anti-Pattern and Remediation Effectiveness

### 40.1. "All Labels Identical" Is a Signal, Not a Verdict

A raw backup bucket can legitimately carry high protection across every object. Therefore, the flat-label share metric merely triggers review; combine it with field category diversity, owner/purpose differences, and actual enforcement.

### 40.2. Candidate Flat-Label Ratio

\[
\operatorname{FlatLabelShare}
=
\frac{\text{assets carrying only a blanket label without evidence of necessary differentiation}}
{\text{mixed-sensitivity assets discovered in scope}}
\]

Define mixed-sensitivity using approved/independent metadata rather than inferring directly from the suspected label. If the denominator is `0`, report `N/A`.

### 40.3. Effective Field Coverage

\[
\operatorname{ReviewedFieldCoverage}
=
\frac{\text{in-scope fields with an approved current classification or validated homogeneous policy}}
{\text{all discovered in-scope fields requiring review}}
\]

Track unseen sources/fields and connector health separately outside the denominator. Do not lump candidate labels together with approved labels.

### 40.4. Operational Metrics

| Metric | What it evaluates |
|---|---|
| Mixed-sensitivity assets without field policy | Flat-label remediation backlog |
| Unknown/new field age | Drift/owner review latency |
| Approved label coverage | Field/asset assurance |
| Source visibility | Unreachable/unscanned assets |
| Approved recipient-specific fieldsets | Effective minimization |
| Unexpected fields in serialized outputs | Underclassification/egress leaks |
| Overmasked legitimate fields | Utility impact |
| DLP FPR, FDR, recall per category | Classifier quality, not only alerts |
| Cross-tenant denial accuracy | Resource/record controls |
| Label vs. runtime config drift | Enforcement mismatch |
| Exceptions due/expired | Overbroad/stale grants |
| Retention anchor coverage | Lifecycle correctness |
| Verified deletion vs. residual copies | Outcome honesty |
| Test/staging provenance | Production-derived copy risk |
| Provider assurance status | Unverified downstream copy risk |
| Business positive test success | Usable authorized functionality |
| Time to resolve label conflicts | Governance responsiveness |

### 40.5. Distinguishing FPR vs. FDR

`FPR = FP / (FP + TN)` over reviewed ground-truth negatives. `FDR = FP / (TP + FP)` over predicted positives. Neither directly measures business impact or unauthorized egress; track those via separate metrics.

### 40.6. A Low Target FPR May Sacrifice Recall

If a scanner always returns negative, `FPR = 0` on negatives while `FN` spikes dramatically. Measure positive synthetic controls and high-risk recall alongside it rather than optimizing solely for fewer complaints.

### 40.7. Measure Observed Behavior Rather Than Declared State

`"100% of assets have labels"` does not prove all exports obey policy. Check actual API/DB/broker/file/AI sinks and report unsupported paths.

## 41. CI/CD and Release Gates During Label Transitions

### 41.1. Change Triggers

| Change | Required regression |
|---|---|
| New API/DB field | Field classification/schema drift |
| New JSON/path or event version | Unknown and nested field gate |
| Changes to sensitivity taxonomy | Mapping and approved oracle |
| New recipient/vendor | Purpose/fieldset and actual egress |
| New model/RAG source | Retrieval ACL/derived label |
| New shared dataset or tenant | Record ownership isolation |
| Masking logic update | Over/under-masking and utility |
| DLP scanner threshold | FP/FN paired positives |
| Retention/hold policy | Per-purpose lifecycle |
| New test/prod clone | Provenance and isolation |
| Backup/restore change | Old label/deletion reconciliation |
| Exception creation/expiration | Scoped enforcement/revocation |
| Label catalog or scanner outage | Safe fallback, health |
| Data aggregation or pseudonymization | Linkability and output review |

### 41.2. Illustrative Pipeline

~~~mermaid
flowchart TD
    C["Schema, label, policy or provider change"] --> I["Independent asset/field/copy inventory diff"]
    I --> O["Reviewed classification/purpose/recipient oracle"]
    O --> P["Positive authorized-use tests"]
    P --> N["Negative sensitive-disclosure and tenant tests"]
    N --> S["Actual serializer/DB/broker/AI and log sinks"]
    S --> G{"Risk and utility gates passed?"}
    G -- "No, unknown high risk" --> H["Hold unsafe release, scope issue and fix"]
    G -- "Yes" --> R["Scoped rollout and monitored effective config"]
    R --> D["Revalidate drift, exceptions and lifecycle copies"]
~~~

### 41.3. Safety Gates

- Unknown fields cannot leave to an unapproved recipient.
- Privilege/tenant boundaries remain enforced.
- Sensitive positive fixtures remain protected.
- Error/log/retry paths do not copy forbidden markers.
- Backups/restores apply current restrictions.
- Required privacy/legal approvals exist when applicable.

### 41.4. Utility Gates

- Approved customer/status/support views return required fields.
- Authorized aggregates/reports work as specified.
- No global deny-all masquerading as secure classification.
- Precision/false-blocking measures do not regress beyond approved limits.
- Migration field mappings preserve necessary business data.

### 41.5. Runtime Drift Outside Git

Manual cloud label edits, new SaaS toggles, DBA exports, and browser uploads can bypass code review. Continuous catalog, permission, and egress monitoring remains essential.

### 41.6. On Gate Failure

Block or defer unsafe egress, file an owner finding, adopt a safe scoped projection alternative, and avoid globally downgrading labels or disabling rules just to turn builds green.

## 42. Runbook: Detecting and Triaging a Blanket-Label Anti-Pattern

### 42.1. Objective

Determine whether a blanket label is **masking mixed-sensitivity data or breaking controls/utility**, without opening read access to raw production data or changing policy before review.

### 42.2. Pre-Checks

1. Identify the source asset, data owner, and service/processing purpose.
2. Verify authorization scope for inspecting metadata and configs.
3. Gather schemas/field paths, source version, catalog assertions, and effective permissions.
4. Map actual viewers, exports, logs, queues, backups, and third parties per scope.
5. Prepare synthetic matching fixtures and positive controls.
6. Record risk/availability budgets if content sampling is needed.

### 42.3. Triaging Steps

1. Determine whether the asset is homogeneous or contains mixed categories—do not infer solely from field count.
2. Compare the container label with field-level metadata and owner decisions.
3. Inspect candidate labels, review states, conflicts, and `UNKNOWN`s.
4. Map fields against the purpose-to-field necessity matrix.
5. Map currently permitted processing actions and recipients.
6. Check which granularity level enforcement currently reads.
7. Identify under-labeling, over-labeling, improper inheritance, and duplicate/copy gaps.
8. Assess whether actual external disclosure occurred or only candidate mislabeling.
9. File safe findings with priority and business/technical owners.
10. Propose containment, granular remediation, and positive/negative tests.
11. Document known unknowns: unseen copies, unclassified JSON, provider internal data.
12. Escalate if credible unauthorized data release exists.

### 42.4. Minimal Finding Record

~~~json
{
  "findingRef": "DEMO_FLAT_LABEL_ORDER_A",
  "assetRef": "ORDERS_DATASET",
  "sourceSchemaVersion": "V3",
  "currentContainerLabel": "INTERNAL",
  "identifiedCategories": [
    "BUSINESS_STATUS",
    "PERSON_CONTACT",
    "PAYMENT_SECRET_REFERENCE"
  ],
  "suspectedRootCause": "FIELD_LABELS_NOT_EVALUATED",
  "actualEgressVerified": false,
  "businessOwnerRef": "ORDERS_OWNER",
  "controlOwnerRef": "API_PLATFORM_TEAM",
  "reviewState": "OWNER_REVIEW_REQUIRED",
  "rawValuesInFinding": false
}
~~~

### 42.5. Do Not Assume an Incident from Every Finding

A table missing field labels may never have been exported externally; however, if a live gateway sent raw `paymentToken` to an unapproved vendor, that becomes a containment/incident matter governed by facts and authority.

### 42.6. When the Business Owner Argues One Label Is Enough

Require demonstrated homogeneous data, shared obligations, effective field/action/recipient controls in surrounding systems, and review history. If satisfied, record a deliberate container-level classification—do not split labels solely to boost a KPI.

## 43. Runbook: Fixing Labels Step by Step Without Breaking the Business

### 43.1. Pre-Change Baseline

1. Snapshot source/target schemas, effective policies, and IAM/DLP/retention configs.
2. Build a data-flow graph, copy list, and approved fieldsets.
3. Establish an independent oracle for true sensitivity and allowed processing uses.
4. Measure current false blocking, actual unauthorized egress, and missing labels/owners.
5. Align metrics and go/no-go criteria with business, security, privacy, and risk owners.
6. Define a rollback plan and legitimate operations that must remain intact.

### 43.2. Decomposing Labels by Use Case

~~~text
Raw Orders DB:
  Container protection: HIGH
  Field categories:
    orderRef: LINKABLE_BUSINESS_ID
    orderStatus: BUSINESS_STATUS
    contactEmail: PERSON_CONTACT
    paymentProviderToken: PAYMENT_SECRET_REFERENCE
    fraudNote: RESTRICTED_INVESTIGATION

Status use:
  orderRef, orderStatus only
  Actor: current order owner
  Action: READ_ORDER_STATUS

Delivery use:
  minimal stopRef and status
  Recipient: approved delivery partner
  Action: SEND_ASSIGNED_DELIVERY

Analytics use:
  reviewed aggregates only
  Recipient: analytics role with approved purpose
~~~

### 43.3. Staged Rollout

- Stage A: data catalog/labels and owners.
- Stage B: compile approved projections for low-risk status workflows.
- Stage C: enforce unknown-field/recipient guards for external egress.
- Stage D: tighten broad DB/broker/search permissions under a migration plan.
- Stage E: refine masking/DLP using synthetic hard negatives and positives.
- Stage F: align retention/copy handling and restore restrictions.
- Stage G: monitor drift and retire obsolete blanket rules only after verification.

### 43.4. Test Every Stage

A service returning the right status while a new log writes `customerEmail` still fails (`FAIL`). A deny-all "secure" API that blocks valid transactions also fails (`FAIL`). Positive/negative checks, actual side effects, and source/destination checks are all required.

### 43.5. Narrowly Scoped Rollback

If a new fieldset filter blocks `safeStatus`, perform a controlled rollback of the projection logic; never revert broader classification decisions, enable `READ_ALL` roles, or replay unauthorized exports.

### 43.6. Post-Remediation

Close findings only with owner approval, effective tests/observed behavior, retained baseline container protection, updated incident/copy lifecycles, and cleared unknowns. When labels remain incomplete yet safe interim controls exist, set `PARTIAL_WITH_OWNER` rather than `CLOSED_VERIFIED`.

## 44. Runbook: Responding to Incidents Related to Blanket Labels

### 44.1. Signals of Under-Protection

- Partner receives `customerTaxId` because the whole event was `INTERNAL`.
- Support agent reads another tenant's fraud case due to shared `CONFIDENTIAL`.
- CI logs contain production tokens because staging was tagged `PUBLIC`.
- Search/RAG returns restricted chunks outside grants.
- Backup restore re-enables revoked user privileges.
- Raw staging gets labeled `PUBLIC` after an aggregate reporting label.

### 44.2. Signals of Over-Protection

- DLP blocks all status notifications once the raw table turns `HIGHLY_RESTRICTED`.
- Redactor strips `orderRef`/`status`, halting support work.
- One legal hold case retains all records indefinitely due to a shared label.
- A data owner downgrades all labels to fix a stalled workflow—potentially creating new disclosure.

### 44.3. Response Workflow

1. Collect minimal safe signals: `assetRef`, target condition, classification, action, time, recipient, affected fieldset.
2. Verify actual bytes/permissions via scoped evidence without copying raw datasets into chat.
3. Distinguish confirmed exposure, suspected/unverified exposure, pure overblocking, and policy gaps.
4. If containment is needed, halt unsafe egress or revoke grants per authority while safeguarding required business continuity.
5. Investigate root cause: tag inheritance, missing schema field, wrong DTO, stale IAM/label, recipient mapping, preview/export bypass.
6. Check downstream copies: API logs, Kafka/DLQ, cache/search/AI, exports, SaaS, backups, and test clones.
7. Coordinate with privacy, legal, and incident owners to assess obligations per facts and jurisdiction.
8. Design a granular label/fieldset fix rather than a blind global downgrade.
9. Run synthetic positive, negative, and false-positive regressions.
10. Verify currently active permissions, egress, and lifecycle remediation.
11. Record residual/unknown copies and provider assurance scope.
12. Update taxonomy, policy, training, owners, and monitoring triggers.

### 44.4. "Merely Wrong Label" Might or Might Not Be a Privacy Incident

A metadata mismatch has not necessarily caused disclosure; however, if an out-of-scope recipient actually received raw sensitive bytes, escalation may be urgent. Do not wait to prove everything before stopping unsafe paths per authority.

### 44.5. Do Not Treat Catalog Updates as Sufficient Evidence

Code and metadata changed, yet old CSV exports, RAG indexes, and delayed webhooks still hold payloads requiring assessment. A closed technical ticket does not prove external copies were deleted.

### 44.6. Legal Holds and Forensics

Never delete evidence required for preservation under valid authority just to reduce sensitive data visibility. Preserve scoped material in a protected store, restrict ordinary access, and handle retention separately.

## 45. Case Study: Blanket `INTERNAL` Label in the Order Platform

### 45.1. Context

A hypothetical multi-tenant platform runs a Spring Boot Orders API, PostgreSQL-like Orders DB, Kafka-style events, object storage, support CRM, analytics warehouse, Redis-like cache, APM logs, AI ticket summarization, and a notification vendor. All data, roles, IDs, and provider behaviors in this case are **synthetic**.

### 45.2. Initial State

~~~text
Database tag: INTERNAL
All columns: inherit INTERNAL
Kafka topic: INTERNAL
Object exports: INTERNAL
Test clone: PUBLIC_TEST
Backup snapshots: INTERNAL
Analytics reports: INTERNAL
Masking: only if HIGHLY_RESTRICTED
DLP: allow approved INTERNAL vendor
Auth: SUPPORT can read INTERNAL
Retention: INTERNAL_DEFAULT_TTL
~~~

### 45.3. Actual Dataset

~~~text
orders:
  orderRef
  tenantRef
  status
  shippingAddress
  contactEmail
  paymentProviderToken
  fraudCaseNote
  marketingConsent

support_ticket:
  ticketRef
  assignedAgentRef
  safeSummary
  privateNotes
  attachmentPath

analytics:
  approvedDailyCounts
  rawStagingOrders
  derivedCustomerScore
~~~

### 45.4. Failures Caused by Using One Label

1. The status REST endpoint returns the full `OrderEntity`; customers read the token field.
2. The support role reads every ticket labeled `INTERNAL`, ignoring assignment and tenant.
3. Kafka events carry full `shippingAddress` to a broad consumer group.
4. Error logs write raw JSON into the APM SaaS.
5. DLP allows CSV exports because the entire dataset is `INTERNAL`.
6. The AI retriever pulls chunks from all tickets sharing the label.
7. BI aggregate reports break when the team temporarily flips all data to `RESTRICTED`.
8. Retention deletes records under hold or retains personal contacts too long.
9. Old backups and test clones fail to inherit current restrictions.
10. Developers add `customData`, defaulting to `INTERNAL` without review.

### 45.5. Before Graph

~~~mermaid
flowchart TD
    DB[("Orders: label INTERNAL")] --> API["REST full entity"]
    DB --> EV["Kafka raw event"]
    DB --> EXP["CSV export"]
    DB --> BI["Raw BI staging"]
    API --> CRM["Support console / logs"]
    EV --> V["External delivery consumer"]
    CRM --> AI["RAG index and model context"]
    EXP --> P["Third-party storage"]
    DB --> B[("Backup and test clone")]
~~~

Every branch inherits one table-level label, even though recipient, action, and copy obligations differ.

### 45.6. Reviewed Ground Truth

| Field or output | Actual semantic scope | Protective requirement |
|---|---|---|
| `orderRef` | Linkable business ID | Scoped actor/tenant/purpose |
| `status` | Operational status | Approved safe projection |
| `shippingAddress` | Personal location | Recipient and assignment restrictions |
| `contactEmail` | Personal contact | Purpose-specific protection |
| `paymentProviderToken` | Secret/payment-related reference | Strict access, exclude ordinary exports |
| `fraudCaseNote` | Restricted investigation | Case-specific approval |
| `safeSummary` | Sanitized support excerpt | Assignment/use-specific |
| `rawStagingOrders` | Original mixed raw records | High container + field controls |
| `approvedDailyCounts` | Reviewed aggregate output | New output classification/recipient review |
| `testClone` | Production-derived copy | Raw classification until sanitized |
| `backupSnapshot` | Raw snapshot | High container, restricted restore |

### 45.7. Finalized Business Requirements

- Customers read their own `orderRef`/`status`.
- Assigned support views minimal safe case summaries.
- Delivery partners receive only assigned minimal stop/status.
- Fraud reviewers view case-specific notes.
- BI analysts view reviewed aggregates without raw contacts.
- Developers use synthetic fixtures rather than prod clones.
- Backup operators `RESTORE` inside an approved enclave rather than freely `DOWNLOAD`ing raw snapshots.

### 45.8. Target Architecture After Remediation

~~~mermaid
flowchart TD
    DB[("Orders: high-protection raw store")] --> C["Reviewed per-field catalog and lineage"]
    C --> P["Purpose/identity/tenant/recipient policy"]
    P --> S["Status DTO: orderRef + status"]
    P --> D["Delivery DTO: scoped stop + status"]
    P --> F["Fraud case-specific projection"]
    P --> A["Trusted aggregate transform"]
    P --> R["Restricted raw archive/backup"]
    S --> O["Owner/customer app"]
    D --> V["Approved delivery sink"]
    F --> FP["Authorized fraud reviewer"]
    A --> BI["Reviewed BI report"]
    R --> DR["Approved recovery enclave"]
    C --> M["Schema drift, copy lifecycle, safe monitoring"]
~~~

### 45.9. Label and Policy Decisions

~~~text
Container: HIGHLY_RESTRICTED baseline for raw table, snapshot.
Field:
  orderRef -> LINKABLE_BUSINESS_ID
  status -> OPERATIONAL_STATUS
  contactEmail -> PERSON_CONTACT
  paymentProviderToken -> PAYMENT_SECRET_REFERENCE
  fraudCaseNote -> RESTRICTED_CASE
Purpose/fieldset:
  ORDER_STATUS_V2: orderRef, status
  DELIVERY_ASSIGNED_V2: scoped stopRef, status
  FRAUD_REVIEW_V1: approved case fields only
  ANALYTICS_AGGREGATE_V2: reviewed aggregates only
Unknown fields: external egress restricted and owner review.
Privacy/lawful processing: separate approved registry.
Retention: per purpose/copy/hold.
~~~

### 45.10. Post-Fix Test Suite

- Customer A reads own order status without contact/token.
- Customer A cannot read tenant B's order despite identical labels.
- Assigned support views `safeSummary`; unassigned support is denied.
- Fraud notes do not enter status or delivery DTOs.
- Delivery partner receives minimal fields at the actual fake sink.
- Unauthorized recipients receive zero raw sensitive bytes.
- A new nested JSON field triggers a classification review.
- The RAG retriever excludes tenant B restricted chunks.
- Raw staging/backups are not downgraded simply because an aggregate was approved.
- Production-derived test clones do not default to `PUBLIC`.
- DLP retains high-risk positive controls while reducing overblocking.
- Retention/legal holds and restoring current IAM/labels are verified.
- Scanner/test sink canaries verify controls actually run.
- Reports record only safe asset/fieldRefs, never raw customer content.

### 45.11. Illustrative Evidence Report

~~~text
Initial state:
  blanket INTERNAL labels, insufficient field-level controls
Remediation:
  approved semantic field catalog and purpose-specific fieldsets
Raw container:
  high baseline protection retained
Observed in synthetic integration tests:
  status fieldset positive PASS
  forbidden field egress negative PASS
  cross-tenant access negative PASS
  recipient-specific delivery PASS
  schema drift unknown-field gate PASS
Still pending:
  historical third-party CSV copies
  provider-internal logs and backups
  old test clone authorized cleanup
Overall:
  TARGETED_CONTROLS_VERIFIED_IN_TEST_SCOPE
  FULL_LIFECYCLE_CLOSURE_PARTIAL
~~~

### 45.12. Lessons Learned

Success does not mean reducing how often `RESTRICTED` appears; it means **the right people, purposes, fields, and copies are handled with the right controls**. Strictly protecting raw containers and opening approved minimal projections do not conflict; treating one label as the entire policy is what drives both under- and over-protection.

## 46. Edge Cases: When Is a Single Label Still Reasonable?

### 46.1. Homogeneous Assets

A public reference document containing only approved public content, an encrypted credential vault holding solely secrets, or a raw snapshot of a restricted dataset can be effectively governed at the **asset/container level**. Avoid generating millions of per-byte labels when no material policy difference exists.

### 46.2. Conservative Container Labels

A storage account housing multiple classes may require the strongest applicable control set for backup and at-rest access. This is sensible protection provided nobody uses the container label to conclude every field is exportable or shares one retention schedule.

### 46.3. Granularity Has Costs

Per-record and per-span labels increase metadata volume, storage, authorization joins, consistency/drift monitoring, and human review overhead. Pick granularity according to **differing obligations and risks**, rather than maximizing label counts.

### 46.4. Taxonomies Are Partially Ordered

Credentials, personal-health-like data, trade secrets, and proprietary source code carry distinct requirements. Do not flatten everything into `LOW`/`MEDIUM`/`HIGH` and assume every control reduces to `MAX`. Sensitivity level is a useful dimension, not a substitute for typed protection obligations.

### 46.5. Transformed Data Carries Uncertainty

Hashed, tokenized, or aggregated outputs can lower disclosure risk yet remain linkable or re-identifiable upon joining. Reviewers, output-specific constraints, and re-reviews upon recipient or auxiliary-dataset changes remain necessary.

### 46.6. `UNKNOWN` and Operational Continuity

In external raw sharing, `UNKNOWN` normally calls for restricting or deferring; however, if a critical internal workflow relies on approved minimal data, the system can serve an approved fail-safe subset. Do not turn security into an indefinite outage caused by an unengineered policy registry failure.

### 46.7. Personal Data and Classification Are Not Synonymous

A name or email does not always carry identical impact—it depends on linkability, subject context, and purpose. Even low-class data still carries rights, retention, or contractual obligations; conversely, a `HIGH` label does not manufacture a legal hold obligation.

### 46.8. Multi-Tenancy Cannot Be "Labeled Away"

Tenant A and B may both be `INTERNAL`. Keep ownership and row-level authorization independent; if per-row labels prove too cumbersome, rely on tenant-partitioned storage, RLS, or resource checks within capability limits.

### 46.9. Uninspectable Information

SaaS provider internal backups or opaque model artifacts may offer no API to inspect bytes. Record contractual/attestation/`UNKNOWN` scope instead of inventing field labels or claiming `"fully deleted"`.

### 46.10. When a Blanket Label Must Be Applied Temporarily

During emergency containment or an opaque legacy migration, raising baseline restrictions across an entire source can serve as a **temporary protective control**. Attach a documented owner, expiry, clear investigation plan, functional mitigation, and graduation criteria toward a granular policy; never label the interim state as final classification.

## 47. Common Mistakes and How to Fix Them

| Mistake | Risk | Remediation |
|---|---|---|
| Label everything `INTERNAL` | Secret/personal leak | Field/semantic classification |
| Label everything `RESTRICTED` and call it done | Utility and policy gaps | Container baseline + granular projection |
| `Environment=TEST` means public | Production-derived clone exposure | Provenance and real sensitivity |
| One DB label suffices for API permissions | Field/tenant leaks | Purpose/row/field authorization |
| Honor `PUBLIC` string from client | Label spoofing | Trusted catalog only |
| Scanner candidate equals approved | FP/FN corrupt controls | Review state and oracle |
| Confidence `0.9` means 90% legal | Broken semantics | Separate confidence and authority |
| One label settles lawful basis | Purpose creep | Separate legal/purpose registry |
| One label dictates retention | Over/under-retention | Purpose/time anchor/hold |
| One record's legal hold locks whole DB | Unbounded preservation | Scoped hold |
| Same label for raw and aggregate | Raw leakage or overblocking | Output-specific reviews |
| Hash implies always `PUBLIC` | Re-identification risk | Linkability analysis |
| Every data class maps to one numeric rank | Drops specialized obligations | Typed categories/control union |
| Low asset label due to public fields | Hidden secret ignored | Container protective obligations |
| High label forces masking every field | Broken workflows | Approved minimal projections |
| DLP alerts treated as ground truth | False positives | Independent semantic oracle |
| No alerts means no sensitive data | Detector off / coverage gap | Positive canary and source health |
| Disable global detector to dismiss FP | False negatives | Scoped suppression and paired tests |
| Leave nested JSON unlabeled | Schema drift | Field path and unknown gate |
| Auto-copy labels across all transforms | Inheritance errors | Provenance and output review |
| GraphQL/REST serializer dumps full object | Extra fields exposed | Strict DTO allowlist |
| RAG prompt tells model not to reveal | Retriever already leaked bytes | Retrieval-level ACL |
| Broker consumer filters after poll | Raw event delivered | Producer/topic ACL scope |
| Old backup carries `PUBLIC` label | Restore over-permission | Current policy reconciliation |
| Deleting source implies deleting copies | Caches/vendor backups remain | Copy graph and per-target status |
| Fixed API code means policy is effective | DB/job/export bypasses | Actual multi-PEP tests |
| Tests check deny paths only | Deny-all false pass | Positive legitimate cases |
| Unit test mock = production protection | Unsupported assurance | Integration/sink evidence |
| Label registry lacks owners | Stale/unreviewed labels | RACI and effective approval |
| Stale labels used indefinitely | Schema/purpose drift | Version/time review |
| Exceptions lack expiration | Silent global bypass | Scoped time-boxed exception |
| Requester self-approves downgrade | Conflict of interest | Separation of duties |
| More labels equals more compliance | Complexity without controls | Material differences |
| Green label tiles are enough | Unknown blind spots | Coverage denominator/health |
| Compute 100% labeled from known tables | Shadow sources missed | Independent inventory |
| Load raw PII into tests | Creates new privacy risk | Synthetic fixtures |
| Log full offending value to triage | Secondary disclosure | Safe evidence refs |
| Store full credentials in catalog | Registry becomes secret leak | References only |
| Global `READ_CONFIDENTIAL` for support | Privilege creep | Case/resource/fieldset grants |
| Treat export/restore like `READ` | Action confusion | Separate permissions |
| Strip all restricted columns, breaking ETL | Business loss | Necessity/fidelity tests |
| Changing label without changing outbound bytes | False remediation | Actual serializer checks |
| No provider backup API = `PASS` | Unsupported guarantee | `ATTESTED`/`UNKNOWN` |
| Permanent emergency blanket restriction | Operational debt | Owner, expiry, staged fix |

## 48. Hands-On Exercise: Fixing the Anti-Pattern in a Commerce Platform

**Scenario:** A multi-tenant Spring Boot application stores `Orders`, `Customers`, `SupportTickets`, and `FraudCases`. All tables currently carry `DATA_CLASS=INTERNAL`. REST, Kafka, BI, and AI ticket summarization all rely on this class to decide sharing. A security team proposes fixing it by switching everything to `HIGHLY_RESTRICTED`.

### 48.1. Tasks

1. Prove why neither `INTERNAL_ALL` nor `HIGHLY_RESTRICTED_ALL` is sufficient.
2. Inventory sources, columns, nested JSON, and copies with owners and health states.
3. Design a minimal taxonomy: sensitivity, semantic category, and decision state.
4. Create synthetic fields: `orderRef`, `status`, `contactEmail`, `paymentToken`, `fraudNote`.
5. Assign approved labels/owners per field; document linkability and rationale.
6. Distinguish high-protection container rules from per-field permissions.
7. Build a purpose-to-field matrix for `ORDER_STATUS`, `DELIVERY`, `SUPPORT`, `FRAUD`, and `BI`.
8. Set up two tenants A/B with case assignment and revocation.
9. Write SQL registry tables (`asset`/`field`/`assertion`) plus a query finding field gaps.
10. Write a YAML rule enforcing `UNKNOWN` restrict-and-review.
11. Implement an approved status DTO that never serializes the full `OrderEntity`.
12. Design a SQL/REST source-side projection for `orderRef`/`status`.
13. Test that forbidden sensitive markers never reach body, headers, logs, or queues.
14. Test assigned support safe reads and cross-tenant denials.
15. Test approved vs. unapproved recipients with the exact same minimal payload.
16. Test schema `V2` events adding an unapproved field and getting blocked at the gate.
17. Test that over-masking does not drop valid `orderRef`/`status`.
18. Design a pre-model RAG retrieval access filter.
19. Separate retention and legal holds across `Orders`, `FraudCases`, `Logs`, and `Backups`.
20. Define scan health, false-positive/negative, and label drift metrics.
21. Draft a scoped exception for an `orderRef` regex FP with expiry and a paired positive control.
22. Design a staged rollout and rollback plan avoiding allow-all.
23. Write Gherkin covering 3 negative and 3 positive scenarios.
24. Report provider backup and test clone limitations honestly.
25. Draft a decision record for when the data owner disagrees with security on a label.

### 48.2. Suggested Solution Outline

~~~text
Raw storage:
  protect to highest applicable container obligations
  do not share raw entity by default

Field semantics:
  orderRef: linkable order identifier
  status: operational status
  contactEmail: personal contact
  paymentToken: highly restricted secret/reference
  fraudNote: highly restricted investigation

Use-specific fieldsets:
  ORDER_STATUS: orderRef, status
  DELIVERY: approved stopRef, deliveryStatus
  SUPPORT: assigned safe summary
  FRAUD_REVIEW: case-scoped restricted details
  BI_KPI: reviewed aggregates

Policy:
  trusted actor + tenant + resource + action + purpose + recipient
  reviewed field labels and active schema
  unknown field restrict/review
  never fallback to full entity

Tests:
  positive legitimate operations remain functional
  negative forbidden fields/tenants/recipients have no bytes
  fake sensitive positives still trigger DLP
  safe canary confirms actual connector/sink health

Lifecycle:
  policy per purpose, copy and hold
  current IAM/deletion state on restore
  unknown provider copies reported honestly
~~~

### 48.3. Acceptance Criteria

- Never downgrade sensitivity merely to make functionality work.
- Material label decisions have a verified data owner and approval.
- Container baselines are never substituted for field-specific projections.
- Multi-tenant and resource checks exist independently of labels.
- Processing purposes and legal/retention conditions are mapped separately.
- No unknown external raw fields and no full-entity fallbacks.
- Positive business functionality continues to work.
- Negative unauthorized disclosures are tested at actual sinks.
- Label, copy, and retention drift have assigned owners and re-reviews.
- Evidence accurately states test scope without claiming production certification.

## 49. Checklist for Eliminating the "One Label for All Data" Anti-Pattern

- [ ] Checked whether the source has homogeneous or mixed sensitivity.
- [ ] Avoided assuming every asset sharing a label is wrong when review evidence exists.
- [ ] Container protection configured per all applicable obligations.
- [ ] Data label not used as a replacement for the entire access/purpose policy.
- [ ] Data semantics/type separated from sensitivity class.
- [ ] Processing purpose, lawful review, and recipient separated from sensitivity.
- [ ] Retention and legal holds not inferred from a single blanket-label TTL.
- [ ] Independent asset/field/record/copy inventory maintained at appropriate scope.
- [ ] Source health and coverage denominator documented explicitly.
- [ ] Nested JSON/dynamic fields include `UNKNOWN`-state handling.
- [ ] Unstructured text and attachments have review/redaction paths.
- [ ] Approved field-level data categories have owners and evidence.
- [ ] Candidate detector labels are not treated as authoritative.
- [ ] Conflicting, missing, or stale labels undergo review rather than defaulting to `PUBLIC`.
- [ ] Labels are versioned by schema and effective time.
- [ ] Client-supplied labels are never treated as security authority.
- [ ] Owners have clear authority and responsibilities defined in RACI.
- [ ] Requesters of high-risk downgrades cannot self-approve.
- [ ] Lineage across raw, transformed, aggregated, and copied data is recorded.
- [ ] Hashed, tokenized, or aggregated data is not assumed anonymous by default.
- [ ] Typed special obligations are not compressed into one numeric rank.
- [ ] A purpose-to-field necessity matrix exists for business uses.
- [ ] Source-side minimal projections replace full entities wherever feasible.
- [ ] Serializers and gateways reject unknown external fields.
- [ ] REST/GraphQL/gRPC/event DTOs use approved fieldsets.
- [ ] Tenant/record ownership and role/action checks are separated from labels.
- [ ] `READ`, `EXPORT`, `SHARE`, and `RESTORE` remain distinct permissions.
- [ ] DLP detection, policy action, and actual enforcement are separated.
- [ ] Masking neither under-protects nor obscures valid business fields.
- [ ] Overclassification and underclassification tests are paired.
- [ ] Positive business paths are verified with synthetic fixtures.
- [ ] Sensitive positive controls still trigger after rule tuning.
- [ ] Cross-tenant negative tests run against actual boundaries.
- [ ] API bodies/headers, queues, logs, file exports, and AI sinks are verified.
- [ ] RAG ACL enforcement runs at retrieval time, not only on model responses.
- [ ] Staging and test data provenance is verified.
- [ ] Raw backups and snapshots maintain baseline protection.
- [ ] Restores enforce current labels, IAM, holds, and deletion restrictions.
- [ ] Copy-level retention and cleanup track per-target outcomes.
- [ ] Third-party provider features, purposes, and retention are reviewed separately.
- [ ] Uninspectable provider internals are reported as `ATTESTED`/`UNKNOWN`.
- [ ] Scanner and test sink activation canaries are operational.
- [ ] Zero findings during a connector outage is never reported as green.
- [ ] Labels are never bulk-set to `PUBLIC` merely to suppress noise.
- [ ] Exceptions specify asset, field, rule, purpose, and recipient scope.
- [ ] Exceptions have approvers, expiries, and positive regression tests.
- [ ] Changes to schema, purpose, recipient, model, or region trigger re-review.
- [ ] Runtime drift detection operates beyond catalog screenshots.
- [ ] Staged rollout per asset/recipient and safe rollback strategy exist.
- [ ] Case owner, risk priority, remediation due date, and evidence are tracked.
- [ ] Raw subject values and secrets are not stored in the label registry.
- [ ] Raw production PII is never used merely to construct tests.
- [ ] Reports distinguish configured, tested, observed, attested, and unknown states.
- [ ] Any blanket label used as temporary containment carries an expiry.
- [ ] Lesson covers documentation authoring only; academic QA proceeds in a later step.

## 50. Summary

The **"One Label for All Data"** anti-pattern erases essential semantic and policy distinctions across fields, records, processing flows, and copies. A system ends up simultaneously **exposing sensitive data** where labels are too low and **blocking legitimate work** where labels are too high. A reasonable blanket label for protecting a storage container never suffices to govern every downstream decision.

Ten core principles:

1. **Do not label by habit.** Distinguish homogeneous assets from mixed-sensitivity assets and document rationale.
2. **Use appropriate granularity.** Assets, fields, nested paths, records, spans, derived outputs, and copies require distinct metadata whenever policies diverge.
3. **Separate classification from authorization.** Actor, tenant, record, purpose, action, recipient, and timestamp require separate evaluation.
4. **Rely on trustworthy decision authorities.** Candidate/`UNKNOWN` states do not auto-approve; every material label needs an owner, version, and evidence.
5. **Protect raw containers, emit minimal projections.** Strong baseline storage protection still permits approved status-only views.
6. **Prevent schema and lineage drift.** New fields, copies, and AI indexes must never automatically inherit lower labels or stale permissions.
7. **Preserve both confidentiality and utility.** Pair negative forbidden-field leak tests with positive legitimate-workflow tests.
8. **Never replace retention with a label.** Purpose, holds, deletion, backup/restore, and vendor copies follow independent lifecycles.
9. **Remediate narrowly with safe rollback.** Avoid global downgrades, detector disabling, and permanent exceptions.
10. **Measure real-world effectiveness.** Catalog coverage is only one signal; verify actual egress/DB/broker/AI tests, scanner health, and honest evidence.

**Takeaway:** Whenever someone proposes **"to keep it simple, let's put the same label on all data"**, ask: **"Do these pieces of data share the same risk level, subjects/access rules, processing purposes, recipients, and retention schedules; is a container label being used to permit unnecessary fields; are copies and new fields checked; and where is the evidence that actual outputs are right?"** Only when those questions are backed by owners, policies, projections, and tests does a classification program enable **context-aware minimization** instead of merely painting every piece of data the same color.
