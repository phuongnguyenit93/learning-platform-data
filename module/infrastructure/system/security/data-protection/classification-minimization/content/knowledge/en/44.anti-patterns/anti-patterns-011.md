# Skipping Classification Review — An Anti-Pattern That Invalidates Data Labels Across the Entire Lifecycle

## 1. What Is the “Skipping Classification Review” Anti-Pattern?

**Skipping classification review** occurs when an organization **assigns a data classification level once and implicitly treats it as valid forever**, failing to re-examine it when content, purpose, source, recipients, risk, laws/contracts, technology, or access rights change. Another variant is **never assigning accountable label approvers**, relying solely on table names, filenames, regexes, or initial metadata while letting systems enforce permissions automatically from those stale tags.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, classification feeds **data inventory, sensitivity assessment, purpose definition, masking, access minimization, sharing, retention, data deletion, protecting logs, backups, test datasets, and vendor/AI egress**. When a label is wrong or stale, downstream controls fail in lockstep: genuinely Restricted data is exported as Internal, QA copies lose PII metadata, or data-subject deletion workflows miss downstream copies.

A `Public` label that was once accurate for promotional material becomes wrong if the same filename is overwritten with contracts and customer lists. A `Confidential` dataset kept for support may lose its purpose and transition to a retention-restricted state. **Classification review** must examine not merely “high vs. low label” but also **accuracy, rationale, purpose, context, lineage, and policy impact**.

### 1.1. Two Core Failure Modes

1. **No review at all:** Labels lack owners, review history, next review triggers, or evidence; nobody re-checks when data evolves.
2. **Rubber-stamp review:** A checklist gets ticked without inspecting content, lineage, purpose, recipients, control impact, or exceptions; decisions cannot be explained or reproduced.

Both produce **classification drift**: divergence between the real sensitivity/constraints of data and the label enforced by systems.

### 1.2. Short Example

~~~text
Day 1:
  Dataset public_campaign_report.csv
  Contains: public approved campaign aggregates
  Label: PUBLIC (reviewed)

Day 20:
  Pipeline appends customer-level rows and free-text notes
  Metadata label stays PUBLIC; public share link remains active

Day 30:
  No review; downstream BI and AI export inherit PUBLIC
  Result: sensitive content distributed beyond approved audience

Correct approach:
  Detect data/lineage transformation or sensitivity change
  -> mark review required / restrict exposure
  -> re-evaluate classification with owner
  -> propagate decision and repair affected copies/access
  -> verify controls, recipients and evidence
~~~

### 1.3. Learning Objectives

After this lesson, learners can:

1. Spot indicators of the “skipping classification review” anti-pattern.
2. Distinguish creation-time labels from currently valid labels.
3. Understand why reviews must assess **content + context + purpose + recipients + lineage + obligations**, not regexes alone.
4. Design taxonomies and review metadata carrying owners, evidence, versions, and expiries/triggers.
5. Differentiate **scheduled periodic reviews** from **event-driven reclassification**.
6. Build workflows handling `UNKNOWN`, `UNREVIEWED`, `STALE`, `REVIEW_PENDING`, and `APPROVED` states.
7. Embed classification reviews across APIs, databases, exports, BI, SaaS, cloud storage, AI/LLM, logs, backups, and QA.
8. Evaluate risks of upgrades/downgrades, including existing copies.
9. Design decision tables, policy-as-code, tests, and evidence structures.
10. Measure stale labels and review effectiveness without leaking raw data.
11. Build response playbooks when a `Public` source actually holds Restricted data.
12. Separate remediating classification metadata from remediating exposure/copied data.

## 2. Classification Is a Contextual Decision, Not a Permanent Attribute

### 2.1. Both Data and Usage Change Over Time

Contents can be edited, fields added, sources combined, new rows ingested, purposes shifted, records shared with vendors, or pulled into AI training/evaluation. A label accurate at tagging time may fail to reflect **current risk**.

| Change event | Why review is required |
|---|---|
| Schema adds `government_id` | New sensitive data category |
| Free text begins carrying names/emails | Legacy schema-only detection misses it |
| Source switches from synthetic to production-derived | Provenance and linkability changed |
| Two datasets merge | Combined attributes create re-identification risk |
| Transformation from raw to aggregate | Must check granularity and individual inference |
| Masked data retains stable IDs | Linkability still holds |
| Public document overwritten | New content may not be public |
| New vendor receives data | Recipient/purpose/contract shifted |
| Team enables anyone-link | Effective audience expanded |
| Retention/legal hold changes | New usage/disposition limits |
| Historical data backfill | Scope/volume and obligations changed |
| Old snapshot restored | Labels/ACLs may revert to legacy policy |
| DLP detects unexpected sensitive content | Concrete evidence forcing classification review |
| Policy taxonomy updated | Label mappings and controls need resync |

### 2.2. Classification and Exposure Are Distinct Concepts

A database labeled `Restricted` that is accidentally public remains Restricted—that incident combines an accurate classification with broken access control. Conversely, a dataset tagged `Public` despite holding credentials is a classification error. Both can also fail simultaneously.

Separate clearly:
- **Intrinsic/in-context sensitivity:** Content nature and potential harm.
- **Classification decision:** Label per organizational taxonomy and policy.
- **Handling requirements:** Required controls—IAM, masking, encryption, sharing restrictions, retention, etc.
- **Observed exposure:** Who accessed or could access data, and over which channels.
- **Approval state:** Reviewed, pending, or expired decision status.

### 2.3. One Label Cannot Describe Every Obligation

A record may contain both PII and contractual commercial terms; Confidential sets baseline handling, whereas purpose, consent/contract, retention, jurisdiction, legal hold, and recipient restrictions constitute **related yet independent metadata**. Classification reviews must not replace legal/records reviews.

### 2.4. Missing Label Does Not Equal Public

If an asset lacks a `classification`, never default it to open sharing. Enforce `UNCLASSIFIED` or `UNKNOWN` states, assign an owner to resolve, and apply conservative risk-aligned handling; avoid “invisible on the dashboard means safe.”

## 3. Common Anti-Pattern Variants

| Variant | Symptom | Consequence |
|---|---|---|
| Set-and-forget | Creation-day label with zero review schedule | Unnoticed drift |
| Filename-based | `public.csv` always marked Public | Actual content ignored |
| Table-name-based | `orders` table always marked Internal | PII/finance fields missed |
| Ownerless classification | Nobody assigned review ownership | Zero accountability |
| Checkbox review | Marked “Reviewed” with no scope/evidence | False assurance |
| Auto-downgrade | Masks one column and flips Public | Linkable data still exposed |
| Regex-only | No email regex match means non-sensitive | Free text/IDs/derived joins missed |
| Static label propagation | Derivatives inherit source label forever | Joins/transforms shift risk |
| No propagation | Targets and exports drop labels | Controls unenforced |
| No copy feedback | Reviews source while forgetting vendor/QA/log copies | Exposure persists |
| No version control | Policy shifts without tracking version in metadata | Non-reproducible decisions |
| Approval forever | Sharing exceptions carry no expiry | Purpose/recipient drift |
| Silent downgrade | Restricted dropped to Public unreviewed | Erroneous public release |
| Excessive classification | Every dataset pinned Restricted forever | Friction and shadow exports |
| No multi-tenant distinction | Single shared dataset label ignores tenant scopes | Wrong-tenant exposure or deletion |
| Review only after breach | Waiting for a DLP incident before reviewing | Discovered too late |
| DLP = classification | Trusting detector alerts blindly | Blind spots and false positives |
| Retention ignored | Right label kept past retention limit | Minimization failure |
| Copy metadata loss | CSV/PDF exports drop labels | Recipients mishandle data |
| AI trust shortcut | “Model already redacted it” so mark Public | Prompts/embeddings/outputs stay risky |

### 3.1. Insufficient Review Masked by “Default Labels”

A system initializing every object as `Internal` looks better than no labels, yet if data holds credentials or health/finance identifiers, `Internal` under-protects it. Defaults are **starting conditions**, never substitutes for reviews.

### 3.2. Over-Reviewing Is an Adjacent Anti-Pattern

If every whitespace tweak convenes a ten-person board, teams will route around governance. Implement **risk-tiered triggers, automated material-change detection, and proportionate approval authority** instead of turning reviews into senseless bottlenecks.

### 3.3. Policy Without System Integration

A wiki page saying “review annually” does not tell data catalogs, IAM, pipelines, SaaS exports, or deletion workflows which labels went stale. Governance demands **operational hooks and monitoring**, not paper rules alone.

## 4. Consequence Chain: One Stale Label Triggers Cascading Failures

~~~mermaid
flowchart TD
  A["Source content / purpose / lineage changes"] --> B["No classification review"]
  B --> C["Stale or wrong label"]
  C --> D["Over-broad permissions"]
  C --> E["Masking/field filtering skipped"]
  C --> F["DLP/egress policy mis-scoped"]
  C --> G["Retention/deletion decisions wrong"]
  C --> H["Derived copies inherit unsafe metadata"]
  D --> I["Data exposure / purpose creep"]
  E --> I
  F --> I
  H --> I
  G --> J["Overretention or improper deletion"]
  I --> K["Incident, recipient & copy review"]
  J --> K
  K --> L["Remediation + reclassification evidence"]
~~~

### 4.1. Access Minimization Breaks

When a table holding full customer profiles remains `Internal` instead of `Confidential`, a broad analytics role gains more access than purpose justifies. Label reviews must trigger grant/RLS/column policy reviews without treating labels themselves as authorization.

### 4.2. Masking and Log Safety Break

A new `customer_mobile` field missed by classifiers can serialize into API payloads, CSV exports, or error logs. Reviews must invoke **schema diffs, output contract tests, and logging allowlists**; editing a label alone blocks no leak paths.

### 4.3. Data Minimization and Retention Break

When a dataset shifts purpose to aggregate reporting yet keeps full raw sources under an old “Internal” tag, organizations accumulate unneeded copies. Reviews must inspect **necessity, retention clocks, and deletion eligibility**, not merely bump sensitivity tiers.

### 4.4. DLP Incident Counts Get Misread

Wrong labels can suppress DLP alerts or flood teams with false positives when over-labeled. **Zero alerts** never proves zero sensitive data. A drop in DLP alerts after a label downgrade is not evidence that risk declined.

### 4.5. Backups, QA, and AI Retain Old Labels

Restored snapshots carry old metadata; an AI prompt sent to a provider cannot be recalled by editing a source tag. Reconcile copy/recipient graphs and enforce controls at origination points.

## 5. Taxonomy: Categorizing by Policy and Accompanying Obligations

### 5.1. Illustrative Four-Tier Reference

| Level | Example assets | Handling guidance |
|---|---|---|
| **Public** | Content approved for release | Public only under approved version and purpose |
| **Internal** | Internal workflows lacking substantial sensitive data | Internal audience on a need-to-know basis |
| **Confidential** | Customer contacts, restricted business reports | Role/tenant limits, masking, sharing controls |
| **Restricted** | Credentials, critical financial/identity records | Strict protection, explicit approvals, monitoring |

This is an **illustrative taxonomy**, not a universal standard across all industries. Organizations may layer additional tiers or dimensions covering regulation, contractual terms, residency, and data-subject categories.

### 5.2. Classification Is a Review Record, Not a Standalone Attribute Name

Each asset should track:
- Label value and taxonomy version.
- Rationale and categories (PII, secrets, financial, health, employee, etc.).
- Source/lineage and transformation status.
- Data owner and steward.
- Purpose/recipient/retention/hold references.
- Effective timestamp and review history.
- Evidence references and confidence/caveats.
- State `reviewed / pending / stale / unknown`.

### 5.3. Combining Sources with Different Labels

Joining Public product metrics with Confidential customer records can produce a Confidential or higher derived dataset, **though taking the strict maximum label mechanically is not always right**. A reviewed transformation verified to strip re-identifiability can output a lower-sensitivity product, provided evidence and approved declassification rules exist—never via automatic downgrades.

### 5.4. Classification Does Not Decide Retention Alone

Two Confidential datasets may follow different retention clocks due to business purposes or record obligations. **Never** use `label=Confidential` as the sole criterion for purging or retaining data. Classification reviews should connect retention policy owners without signing off on legal/records rules unilaterally.

### 5.5. Default Access Policy Before Review Completes

Unreviewed/unknown sensitive assets may require restricting or blocking risky exports per policy. When critical systems cannot halt, issue governed temporary exceptions with scope/TTL/audit—never silently treat unknown as approved Public.

## 6. Classification Review Is a Lifecycle, Not a Single Meeting

### 6.1. Recommended Lifecycle

~~~mermaid
stateDiagram-v2
  [*] --> Discovered
  Discovered --> ReviewRequired
  ReviewRequired --> InReview
  InReview --> Reviewed: owner decision with evidence
  InReview --> NeedsEvidence: insufficient basis
  NeedsEvidence --> InReview: supplemental evidence
  Reviewed --> ReviewRequired: material change or expiry
  Reviewed --> IncidentReview: contradictory DLP/content evidence
  IncidentReview --> InReview
  Reviewed --> Retired: approved asset disposal
  Retired --> ReviewRequired: restore/recreation
~~~

This diagram sketches a suggested state model; whether physical data remains or was deleted must be tracked separately from review state. `Retired` does not mean `verified physically erased`.

### 6.2. Distinction Between Classification and Review State

| Attribute | Example |
|---|---|
| `classification` | Confidential |
| `review_state` | REVIEW_PENDING |
| `effective_handling` | Confidential restrictions remain in force |
| `decision_reason` | New sensitive free-text fields |
| `last_reviewed_at` | Old decision timestamp |
| `next_review_due_at` | Risk-based review deadline |
| `owner_ref` | Customer-data-steward |
| `trigger_ref` | Schema change alert |
| `policy_version` | classification-policy-v4 |

Never wipe the existing classification value during pending review if doing so defaults controls to Public. Keep **effective handling at least as strict as known requirements** while isolating pending/proposed labels.

### 6.3. Periodic Reviews Are a Safety Net, Not a Substitute for Event-Driven Checks

Risk-tiered schedules help, yet data changing today cannot wait until next quarter's audit. Event-driven reviews fire on schema/content/lineage/purpose/recipient changes. Exact cadences follow data risk and policy—**no universal number fits all**.

### 6.4. Closing the Feedback Loop

New decisions must propagate to catalogs, access controls, DLP, masking, exports/BI, data sharing, retention/deletion, and archived/derived copies. Updating only a data catalog while objects stay public leaves the review lifecycle incomplete.

## 7. When Is Re-Review Mandatory or Recommended?

### 7.1. Material-Change Triggers

| Trigger | Signal | Priority |
|---|---|---|
| New sensitive field | Schema diff adds contact/ID/secret | High |
| Free-text semantics shift | Tickets/chats carry new content | Proportional to exposure |
| New dataset ingestion | Vendor/prod data imported | High if unknown |
| New join/derivative | Correlatable IDs/rare groups | Risk-based |
| New recipient | SaaS, cloud account, partner, LLM provider | High |
| Public/anyone share | Audience exceeds approved scope | High |
| New processing purpose | Support data reused for marketing/AI | High |
| Legal/contract/retention update | New obligations | By effective date |
| Tenant/data residency shift | Scope shifted | High |
| DLP finding/incident | Unexpected sensitive data detected | Priority investigation |
| New API/export/BI endpoint | Data crosses trust boundary | High |
| Backup/old snapshot restore | Tag metadata may be stale | High before serving |
| Synthetic→production swap | Provenance shifted | High |
| Pseudonymization/masking change | Linkability may change | Risk-based |
| Policy taxonomy revision | New mappings/handling | Planned |
| Owner/org change | Accountability/permissions shifted | Scheduled/triggered review |
| Review due expired | Time-based requirement | Per policy |
| Vendor contract expired | Recipient may no longer be approved | High |
| New discovery capability | Scanners detect previously missed data | Re-evaluate affected scope |

### 7.2. Not Every Trigger Forces a Label Change

An added `test_email` column might be purely synthetic, and widening `VARCHAR(100)` to `VARCHAR(150)` leaves sensitivity unchanged. Triggers mandate **assessment**, not regex-driven auto-upgrades or auto-downgrades. Retaining the prior label with clear rationale and evidence is valid.

### 7.3. “At-Export” Review Cannot Be Just a Prompt

Users must not override classifications via download forms. When an asset is unreviewed or a recipient is new, workflows must enforce policy—requiring owner decisions and approved exceptions, never an “I understand the risk” checkbox.

### 7.4. Triggers When Copies Leave Label-Aware Systems

CSV/PDF/export files often lack catalog tags while keeping raw values. Systems should store immutable source lineage and classification metadata alongside objects or inside export registries, re-evaluating upon content/version changes. Never assume downstream recipients enjoy unrestricted access merely because a file lacks tags.

## 8. Who Has Review Authority? RACI and Separation of Duties

### 8.1. Stakeholders

| Role | Responsibility |
|---|---|
| Data asset owner | Accountable for content and purpose decisions |
| Data steward | Runs reviews; maintains metadata, lineage, and evidence |
| Privacy/records | Personal-data obligations, retention/holds, disclosures |
| Security team | Threat/exposure assessment, DLP, control mapping |
| Application/API owner | Fields, output contracts, and runtime enforcement |
| Platform/SRE | Cloud IAM, snapshots, object access, backup/restore |
| Analytics/ML owner | Aggregation and feature/RAG/training derivatives |
| Vendor management | Approved recipients, DPAs/subprocessors, and changes |
| Business process owner | Operational purpose and business scope realities |
| Audit/assurance | Evaluates evidence and decision reproducibility |
| User/worker | Reports mislabeled content; never self-publishes |

### 8.2. Illustrative RACI Matrix

| Activity | Accountable | Responsible | Consulted | Informed |
|---|---|---|---|---|
| Original asset label | Data owner | Data steward | Security/Privacy | Consumers |
| Review new raw PII field | Data owner | Steward + app owner | Privacy/Security | API/BI teams |
| Review derived AI dataset | ML/data owner | ML/data steward | Privacy/Security | Platform |
| Downgrade Restricted/Public | Authorized data owner | Steward | Security/Privacy/records | DLP/recipients |
| Update public access policy | System/data owner | Platform/IAM | Security | Consumers |
| Retention/legal hold | Records/privacy owner | Records operator | Data owner | Platform |
| Propagate labels to copies | Data platform owner | Integrations/engineering | Data governance | Downstream teams |
| Review mismatch incident | Security incident owner | SOC/Forensics | Data/privacy owners | Affected services |

Never apply a template RACI blindly to every organization: each organization must assign `A` explicitly by charter. Regardless, automated classifiers **cannot be accountable for business purposes**, and a cloud admin role does not make someone a data owner authorized to downgrade data.

### 8.3. Four-Eyes Review for High-Risk Decisions

Moving Restricted to Public or publishing individually linkable external data should require independent assessment per policy. Data preparers cannot grant themselves exemptions without proper owner/authority approval.

### 8.4. Reviews Need Deadlines and Escalation

Pending tickets must never auto-expire into Public. When reviews run past due, preserve appropriate restrictive controls, evaluate business impact, and escalate to owners/alternate reviewers. Base SLAs on risk and policy rather than treating illustrative numbers as legal mandates.

## 9. An Auditable Classification Review Workflow

### 9.1. Reference Workflow

~~~mermaid
flowchart TD
 A["Asset created or material change detected"] --> B["Catalog review case"]
 B --> C["Collect scoped evidence<br/>content, categories, lineage, recipients"]
 C --> D{"Enough evidence?"}
 D -->|"No"| E["UNKNOWN / restricted / owner escalation"]
 D -->|"Yes"| F["Compare against taxonomy and obligations"]
 F --> G["Proposed label + reason + impact"]
 G --> H{"Authority / independent review"}
 H -->|"Needs changes"| F
 H -->|"Approved"| I["Versioned classification decision"]
 I --> J["Propagate labels and dependent policies"]
 J --> K["Verify IAM, masking, export, DLP, retention"]
 K --> L{"All required targets reconciled?"}
 L -->|"No"| M["Pending copy/control remediation"]
 M --> K
 L -->|"Yes"| N["Close case, schedule next trigger"]
~~~

### 9.2. Step 1 — Identify Asset and Scope

- Which account/region/workspace/DB schema currently hosts the asset?
- Who are the owners, business processes, intended audience, and tenants?
- Which content or schema version is under review?
- Is this a source, derivative, or copy?
- Are sensitive data categories, free text, attachments, or credentials present?
- Which public/export/vendor paths, logs, backups, and snapshots exist?
- Which policy taxonomy/contract version governs it?

Accurate review fails without sufficient inventory. Still, **reviewers do not need raw customer datasets downloaded to laptops**; favor protected metadata, schemas, and policy-bounded samples inside secure environments.

### 9.3. Step 2 — Compare Material Changes Against Prior Review

Examine significant shifts:
- Column/field additions, removals, type changes, and semantic changes.
- PII/sensitive discovery signals.
- Source/target lineage, joins, enrichments, and transformations.
- Recipients, access groups, public links, and contract revisions.
- Purpose, retention/hold, and data-residency updates.
- Time range, record volume, small cohorts, and re-identification risks.
- New integrations, AI prompts/vector usage, or test/prod provenance.

An identical schema diff does not guarantee unchanged content—especially across free text, JSON blobs, and attachments.

### 9.4. Step 3 — Make Evidence-Backed Decisions

~~~yaml
classification_review_decision:
  review_ref: REVIEW-TEST-42
  asset_ref: catalog/support-contact-export
  asset_version_ref: v7
  prior_classification: internal
  proposed_classification: confidential
  decision: approve_upgrade
  reason_codes:
    - personal_contact_field_added
    - external_recipient_scope_review_needed
  data_categories:
    - contact_information
    - support_free_text
  policy_version: classification-v4
  reviewer_ref: authorized-data-owner
  second_reviewer_ref: security-steward
  evidence_refs:
    - protected/schema-diff/42
    - protected/classifier-summary/42
  effective_at: 2026-11-30T08:00:00Z
  propagate_to:
    - api-field-projection
    - export-service
    - object-metadata
    - sharing-iam
    - dlp-controls
    - search-index
    - retention-review
  open_actions:
    - audit-existing-public-links
    - review-vendor-copies
  source_payload_in_review: false
~~~

This YAML is solely an educational template; dates and owners are simulated and attest to no real policy deployment.

### 9.5. Step 4 — Approval Is Incomplete Until Systems Enforce It

A catalog-approved tag while CDNs remain public or BI still serves raw downloads leaves remediation incomplete. Maintain **distinct deployment and verification states** for every control and copy target.

### 9.6. Step 5 — Close Review with Scoped Evidence

A review case may close regarding “label approved” while copy cleanup and incident workstreams stay open. Explicitly separate **label decision completed** from **all derived copies reconciled**. For high-risk exposures, keep program-wide remediation open until required verifications succeed.

## 10. Metadata to Track “Has This Label Been Reviewed?”

### 10.1. Required Fields Under Data Contracts

| Field | Purpose |
|---|---|
| `asset_ref` | Opaque immutable asset identity |
| `asset_version_ref` | Reviewed schema/content epoch |
| `source_provenance_ref` | Synthetic, prod, vendor, or derivative origin |
| `classification` | Active label |
| `classification_taxonomy_version` | Interpretation baseline for the label |
| `review_state` | Verification status of the decision |
| `review_trigger_codes` | Why review was triggered |
| `last_reviewed_at` | Timestamp of last review |
| `reviewed_asset_version_ref` | Whether review still matches current asset |
| `review_owner_ref` | Accountable owner |
| `review_decision_ref` | Evidence/decision pointer |
| `classification_reason_codes` | Structured justification |
| `confidence_and_unknowns` | Documented uncertainty scope |
| `next_review_due_at` | Scheduled policy review date |
| `purpose_ref` | Approved processing purpose |
| `recipient_scope_ref` | Audience/contract scope |
| `retention_policy_ref` | Applicable retention obligation |
| `legal_hold_state` | Authoritative hold status |
| `derived_copy_refs` | Linked downstream outputs |
| `propagation_status` | Which systems applied the updated label |
| `effective_handling_profile` | Actively enforced controls |

### 10.2. Review State Independent of Label Value

~~~text
Asset X:
  classification = CONFIDENTIAL
  review_state = REVIEW_REQUIRED
  cause = SOURCE_SCHEMA_CHANGED
  effective_handling = CONFIDENTIAL_RESTRICTED
  share_to_public = DENY
  review_owner = assigned
  evidence_status = PENDING

After review:
  classification = RESTRICTED
  review_state = APPROVED
  effective_handling = RESTRICTED
  propagation = PARTIAL (vendor copy pending)
~~~

Never flip a pending asset to Public so users can “keep working.” Default handling during missing evidence should follow trust-boundary policy—generally restricting risky exports and escalating.

### 10.3. Keep Asset Identity Stable Across Renames

If `customer-list.csv` is renamed to `contacts-old.csv` with identical content, that is usually not a brand-new asset. Conversely, overwriting the same key with new content requires recording a **new asset version/material change**. Never rely solely on mutable pathnames to anchor reviews.

### 10.4. Never Put Real Person Identifiers Into Metrics

Use opaque IDs for `review_owner_ref`; aggregate dashboards by role/team under proper permissions rather than exposing owner emails or customer-ID paths in public labels. Classification metadata itself needs classification and retention rules.

## 11. Detecting Classification Drift: Which Signals Feed In?

### 11.1. Asset Registry and Schema Evolution

Catalogs should ingest events from database migrations, schema registries, object version updates, new blob paths, and ingestion jobs. Even an unchanged `details_json` column can start storing PII, requiring content-aware or lineage-based sampling inside authorized boundaries.

### 11.2. Discovery/Classifier Signals Are Evidence, Not Final Verdicts

A DLP regex can mistake synthetic markers for PII or miss sensitive free text. ML classifiers emit confidence scores yet still produce false positives/negatives. Separate **detection confidence** from **classification decision confidence**, engaging human/policy sign-off when risk warrants.

### 11.3. Data Lineage and Consumer Contracts

When datasets are joined, exported, indexed, or passed into LLM/RAG pipelines, upstream categories and restrictions must be re-evaluated at outputs. Require versioned transformations and destination references rather than copying parent tags blindly without context.

### 11.4. Runtime/DLP/Incident Alerts

Warning signs:
- DLP detects contact details in a Public-labeled dataset.
- Access logs record anonymous downloads of Confidential objects.
- API contract tests catch new fields outside allowlists.
- BI dashboards expose raw sensitive drill-through rows.
- SIEM logs contain CI synthetic private markers.
- AI prompt monitoring flags restricted references shipped to external providers.
- Vendors report receiving extra uncontracted fields.
- Users report screenshots containing PII inside public docs.

Do not declare every signal a confirmed breach automatically; apply triage and evidence, yet treat **mismatches as urgent triggers for label and control review**.

### 11.5. Drift Detection Pipeline

~~~mermaid
flowchart LR
 A["Schema/content scanners"] --> E["Normalization"]
 B["Data lineage changes"] --> E
 C["DLP/access/egress signals"] --> E
 D["Policy/recipient/retention changes"] --> E
 E --> F["Versioned classification drift rules"]
 F --> G{"Material trigger?"}
 G -->|"No"| H["Observe and record"]
 G -->|"Yes"| I["Set review required and safe handling"]
 I --> J["Owner assessment and approval"]
 J --> K["Propagate and verify controls"]
 K --> L["Coverage/evidence dashboard"]
~~~

### 11.6. Never Monitor Drift by Copying Entire Payloads

Scanners can emit metadata, types, categories, sampled risk signals, protected evidence refs, and confidence scores; avoid shipping raw customer fields to unapproved monitoring SaaS tools. Scanning itself constitutes processing and transfer requiring governance.

## 12. Designing Risk-Tiered Review Triggers

### 12.1. Grouping Triggers

| Group | Example | Response |
|---|---|---|
| **Immediate protection** | Public object just received restricted customer data | Restrict access per authority, start incident triage |
| **High-priority review** | New sensitive field, external vendor recipient | Quarantine high-risk exports pending owner review |
| **Policy transition** | Taxonomy tier definitions changed | Versioned remapping + regressions |
| **Periodic assurance** | Owner review due, asset unchanged | Reconfirm basis and scope |
| **Informational** | Harmless metadata rename | Record without heavy review |
| **Exception review** | Temporary access exemption expires | Renew with scope/rationale or revoke |
| **Lifecycle review** | Purpose ended, retention reached | Evaluate disposition and legal holds |

### 12.2. Avoid “Regex Match = Forever Restricted” Rules

Synthetic test fixtures carrying dummy numbers can look like payment data. Route signals to evidence-backed reviews, applying temporary restrictive handling for high-risk cases. When reviews confirm false positives, document the test fixture rationale to cut noise without creating blanket bypasses.

### 12.3. Never Auto-Downgrade Because a Classifier Found “Zero PII”

Absence of evidence is not evidence of absence. Free text, metadata, external recipient state, legacy snapshots, and linkability can still carry sensitivity even when regexes return zero hits. Declassification demands transformation/re-identification evaluation, approvals, and propagation.

### 12.4. Signs a Review Has Gone Stale

If `reviewed_asset_version_ref=v3` while production holds `v8`, the prior review may no longer hold. Even so, avoid re-reviewing every benign deployment; trigger engines should inspect **material changes** and exposure shifts rather than version counters alone.

### 12.5. Do Not Skip Review Deadlines for “Low-Traffic” Data

Legacy archives, backups, and old BI exports may see low traffic while retaining personal data and active permissions. Scheduled reviews/retention checks cannot rely on activity logs alone. Zero recent reads never proves an asset is safe—nor automatically deletable if holds apply.

## 13. Classifying Structured Data: Schemas Are Only the Starting Point

### 13.1. Frequently Overlooked Fields

- JSON blobs dynamically carrying contact/address details per case.
- Free-text ticket notes.
- Payment/reference IDs and financial event metadata.
- Password reset tokens or API keys embedded in diagnostic strings.
- Nameless yet stable subject identifiers.
- Session/device identifiers paired with timestamps.
- Off-table attachments referenced via URLs.
- Cryptic legacy column names.
- Enum values disclosing sensitive statuses.
- Small-group outputs permitting individual inference.

### 13.2. Schema Diff Example

~~~sql
-- Simulated schema to explain review mechanics, not for creating prod tables.
CREATE TABLE support_case_demo (
  tenant_ref text NOT NULL,
  case_ref text NOT NULL,
  category text,
  status text,
  created_at timestamptz,
  notes text,
  PRIMARY KEY (tenant_ref, case_ref)
);

-- Later the team adds:
-- ALTER TABLE support_case_demo ADD COLUMN customer_contact text;
-- ALERT: new contact data category, labels/output contracts review required.
~~~

If application code updates DB schemas without triggering classification reviews, API serializers may auto-expose the new column. Review migrations as **data-contract changes** backed by tests blocking raw leaks.

### 13.3. Querying SQL Metadata to Detect Drift

~~~sql
-- Using simulated metadata to find assets whose schema version outpaced review.
CREATE TEMP TABLE class_review_asset_test (
  asset_ref text PRIMARY KEY,
  classification text NOT NULL,
  reviewed_schema_version integer,
  current_schema_version integer,
  review_state text NOT NULL
);

INSERT INTO class_review_asset_test VALUES
 ('TEST-CRM', 'confidential', 3, 5, 'approved'),
 ('TEST-PUBLIC-CATALOG', 'public', 2, 2, 'approved'),
 ('TEST-UNKNOWN-BLOB', 'internal', NULL, 1, 'unreviewed');

SELECT asset_ref, classification, review_state
FROM class_review_asset_test
WHERE reviewed_schema_version IS NULL
   OR current_schema_version IS DISTINCT FROM reviewed_schema_version;
~~~

This query uses version mismatch strictly as a **signal**; it neither proves every schema bump is material nor guarantees unchanged schemas remain safe.

### 13.4. Check Row/Tenant Context

A single named schema can span multiple tenants carrying distinct obligations/permissions. Reviews should cover tenant/source regions and joined datasets so “the whole table is Internal” does not mask Restricted subsets. Handling profiles may need row/column/tenant granularity beyond dataset-wide labels.

### 13.5. Data Quality Matters Too

If a bug writes phone numbers into `internal_note`, column-name classifiers miss them. Connect data-quality anomaly tracking with sensitivity discovery alongside schema migrations.

## 14. Unstructured Data: Higher Risk of Unreviewed Classification Drift

### 14.1. Never Rely on Folder Names

A `marketing-assets` folder holding public images can also accumulate contract PDFs, invoice screenshots, or chat exports. Many files lack column schemas; classify by inspecting content/provenance, owner, intended audience, and effective ACLs.

### 14.2. OCR and PDF Redaction Pitfalls

A PDF bearing black boxes over national IDs may still hold copyable underlying text layers. Downgrading to Public after eyeing a thumbnail is dangerous. Enforce **true redaction verification** plus metadata/attachment checks rather than visual inspection alone.

### 14.3. Continuously Evolving Chatbot Transcripts

Collaboration/chat channels started for product talk can accumulate raw tickets, tokens, and contact PII over time. Channel tags may establish floor handling, yet incoming content still needs scanning and preventive guardrails instead of inheriting day-one Public labels.

### 14.4. Multimedia, Voice, and Screenshots

Images/videos may capture ID cards, profile screens, QR codes, locations, and names; audio carries spoken contacts. Workflows require modality-aware coverage reporting and explicit unknowns when tools lack visibility. Never equate “scanner cannot parse file” with “safe.”

### 14.5. Retention Windows and Edit History

Replacing an erroneous public file with clean content does not undo risk across prior versions, revision histories, or downloaded copies. Review object versions and copy/disposition registries—especially covering the window prior to correction.

## 15. Derived Datasets, BI, and Machine Learning: Source Review Alone Is Insufficient

### 15.1. Transformations Alter Risk Profiles

- Joining two sources → higher re-identification risk.
- Aggregating rare cohorts → small-cell disclosure.
- Hashing subject IDs → dictionary/join reversibility.
- Tokenizing with protected lookups → persistent linkability.
- Feature extraction → sensitive behavioral scores.
- RAG chunks → raw text excerpt retention.
- Embeddings → latent encoding of private features/metadata.
- Notebook outputs → accidental source-level snapshots.
- Training/eval samples → sensitive prompts/labels.
- CSV/dashboard exports → shifted recipient/retention boundaries.

### 15.2. Dangerous Aggregation Example

~~~text
Source: 100,000 orders with customer attributes (Confidential)
BI output:
  region=small village, cohort size=1, total_spend=known number
Filename: "anonymous_monthly_stats.csv"
Current label: PUBLIC by naming convention
Problem:
  Cohort size=1 may reveal an individual's activity;
  differencing across reports can isolate people.
Required:
  Evaluate grouping, small-cell suppression, linked data,
  audience, purpose and actual output/version before downgrade.
~~~

### 15.3. Data Product Contracts Must Carry Lineage Metadata

Derived outputs need references to source classifications, transformation/version, category constraints, approved downstream audiences, and review evidence. Never copy `classification=Public` from one parent when outputs join extra datasets.

### 15.4. Trained Models Are Not Simple Raw Copies

Where sensitive training sets exist, assess threat models, output leakage, membership inference, vendor contracts, and governance; model weights are not raw files, yet **deleting training files never proves models “forgot” the data**. Bring **model artifacts, provenance, and output exposure** into scope systematically.

### 15.5. BI Reports Can Expose External Data Even When Sources Are Locked Down

A source DB properly marked Confidential can still leak via public embedded dashboards permitting raw drill-throughs. Control verification must follow the serving path: exports/downloads, caches, filters, row-level ACLs, signed URLs, and small cohorts.

## 16. Label Propagation and “Reviewed Upstream, Unknown Downstream”

### 16.1. Propagation Is Not Blindly Copying One String

Labels should flow across ETL/CDC/events/exports, yet transformations alter sensitivity. Design **policy-aware classification propagation**, explicit lineage, and alerts requiring downstream review when labels or transforms shift.

### 16.2. Event Schema Example

~~~json
{
  "event_ref": "evt-classification-change-test-42",
  "asset_ref": "catalog/support-exports",
  "asset_version_ref": "v8",
  "previous_classification": "internal",
  "approved_classification": "confidential",
  "taxonomy_version": "classification-v4",
  "review_ref": "REVIEW-TEST-42",
  "effective_at": "2026-11-30T09:00:00Z",
  "affected_lineage_refs": [
    "object-export-v8",
    "bi-index-v3",
    "search-index-v5"
  ],
  "required_acknowledgments": [
    "export-service",
    "share-policy-service",
    "dlp-policy",
    "retention-review"
  ],
  "raw_sensitive_data_in_event": false
}
~~~

This event is an illustrative schema. Consumers must authenticate sources/signatures, enforce idempotency, tolerate out-of-order delivery, and preserve tenant scoping before applying changes.

### 16.3. When Propagation Fails

| Failure | Impact | Response |
|---|---|---|
| Event queue drops message | Downstream stays stale | Retry + reconciliation |
| Export connector strips metadata | External copy assumed Public | Include sidecar/export manifests and contracts |
| Object overwrite keeps legacy tag | Sensitive content served public | Version/content triggers and restriction |
| Search index misses reindex | Old snippets stay searchable | Rebuild/restrict index |
| SaaS ignores custom labels | Vendor holds raw fields | Contractual access/recipient controls |
| BI materialized view uninvalidated | Sensitive rows stay cached | Authorized refresh |
| Kafka replay restores old label | Controls roll back | Monotonic version guards |
| Target catalog accepts lower-case only | Mapping failure | Schema validation |
| Snapshot restore revives legacy ACL | Public links reopen | Current-policy restore gate |
| Shared multi-tenant output | Tag reflects tenant A only | Membership-aware review |

### 16.4. Never Treat Propagation ACKs as Absolute Safety Proof

A service returning “label updated” may not have revoked legacy public links, purged downloaded files, or invalidated CDN caches. **ACK, enforcement verification, and external copy disposition** are separate forms of evidence.

### 16.5. Governing Data That Has Left the Organization

Once records reach external recipients, organizations cannot directly flip labels inside vendor replicas. Enforce contractual handling terms, change notifications, recipient inventories, and follow-ups—never assuming internal catalog edits relabeled external systems automatically.

## 17. API Responses, Masking, and Authorization When Classification Goes Unreviewed

### 17.1. APIs Translate Data Labels Into Output Policies

Applications often read data catalogs to decide which fields to serialize, mask, or drop per role/tenant. If new columns or embedded JSON fields miss reviews, **default ORM serialization** leaks fields despite legacy contracts returning minimal attributes.

### 17.2. Anti-Pattern Example

~~~java
// Illustrative ANTI-PATTERN: do not use in production.
@GetMapping("/customers/{id}")
public CustomerEntity getCustomer(@PathVariable String id) {
    // Returns entire entity after new sensitive fields are added to schema.
    return repository.findById(id).orElseThrow();
}
~~~

Here both classification review and field projection/authorization are absent. Fixing catalog metadata without dropping raw entity responses fails to stop leakage.

### 17.3. Review Gates and DTO Allowlists

~~~java
// Contract-oriented Spring Boot pseudocode, not a complete application.
record CustomerSummary(String customerRef, String status, String phoneHint) {}

CustomerSummary getSummary(String customerRef, AuthContext auth) {
    CustomerRecord record = store.findAuthorizedForTenantAndAssignment(
        auth.tenantRef(), auth.actorRef(), customerRef);

    // Fixed field mapping aligned with approved purpose/role contract.
    return new CustomerSummary(
        record.opaqueCustomerRef(),
        record.status(),
        maskLastFourForAuthorizedViewer(record.phone())
    );
}
~~~

Even with safer DTOs, backends must enforce **tenant/row authorization** prior to mapping. A tenant A caller unauthorized for record B must never see even masked B. Review states can also gate export/API contract updates.

### 17.4. Mandatory Tests on Schema Evolution

- New fields do not auto-appear in JSON/GraphQL/CSV/PDF responses.
- Unauthorized roles see neither raw columns nor embedded blobs.
- Tenant A cannot read tenant B records.
- Error bodies, caches, traces, and audits omit raw sensitive values.
- Export endpoints obey identical minimization contracts.
- Pending classifications create no out-of-purpose bypasses.
- Generated SDKs/schemas expose no new sensitive fields unintentionally.
- Regressions run on synthetic markers rather than production rows.

### 17.5. Avoid Needless Outages During Review Metadata Blips

If catalog services briefly disconnect, API paths need signed cached handling profiles so controls never fail open to Public. For high-risk exports when label freshness is uncertain, block or queue for review; critical operational reads need documented bounded fail-safes. Design by risk tier rather than gating every request on manual approval.

## 18. Cloud/SaaS, Sharing, and External Recipients: Wrong Labels Travel Farther Than Sources

### 18.1. Effective Access Determines True Public Exposure

Google Drive/SaaS folders, S3 objects, Blob containers, and CDNs combine ACLs, inheritance, signed URLs, and anonymous access. Switching a label from `Internal` to `Restricted` does not auto-revoke open links.

**Review impact checks** must cover:
- Effective permissions on current objects/versions.
- Parent/group/inherited grants.
- Named external users and guests.
- Link-based anonymous sharing.
- Export/download logs where available.
- External copies, vendors, and subprocessors.
- Caches, search indexes, and preview thumbnails.
- Retention/holds before cleaning leaked files.

### 18.2. Consequences of Delayed Reviews

~~~text
T0: Folder contains approved public marketing images; classification PUBLIC.
T1: Support worker adds private customer screenshot to folder.
T2: No review trigger; folder remains publicly accessible.
T3: Search/thumbnail cache indexes image and a vendor sync occurs.
T4: Governance team changes folder label to CONFIDENTIAL.
T5: Public link remains active until separate access remediation.
T6: Vendor copy/preview/download scope still needs reconciliation.
~~~

Saying at T4 “label fixed” describes metadata truthfully yet misses exposure across T1–T3.

### 18.3. External Vendors Require Contract and Purpose Reviews

A vendor cleared for shipment tracking is not implicitly cleared for customer marketing profiles. Whenever data categories shift, classification reviews must trigger **recipient-purpose compatibility** and DPA checks—not mere label edits.

### 18.4. DLP Is Not an Oracle

CASB/DLP scanners spot patterns and block transfers, yet neither prove zero leaked payloads nor verify external deletions. Stale catalog labels blind DLP policies too. Pair data catalogs, telemetry, sharing policies, and independent tests.

### 18.5. Never Blindly Auto-Revoke Every Link on Label Edits

A regex false positive raising a tier could disrupt critical services. High-risk automation should enforce bounded containment within authority alongside triage, impact scoping, and rollback safety—never deleting out-of-scope data automatically.

## 19. AI/LLM and RAG: Classification Drift Enters Prompts, Indexes, and Outputs

### 19.1. An Internal Document Can Turn Restricted Post-Ingestion

A RAG index ingests document v3; document v4 adds customer data without classification review. If retrieval checks stale document tags, assistants leak sensitive snippets to under-privileged users.

### 19.2. Artifacts Requiring Classification Checks

| Asset | Classification question |
|---|---|
| Source documents | Contain PII/secrets or shifting policies? |
| Extracted chunks | Preserve raw text or sensitive metadata? |
| Embeddings | Carry linkability or membership risk? |
| Vector metadata | Are tenant, ACL, titles, or source refs sensitive? |
| Prompt templates | Do placeholders inject raw fields? |
| Tool calls | Can APIs/exports exceed authorized scope? |
| Conversation history | Where is it logged/synced/retained? |
| Model evaluation sets | Real prompts/answers or synthetic? |
| Vendor training/log copies | Contractual terms and subprocessors? |
| Cached responses | Do cached outputs reflect revised classifications? |

### 19.3. Correct Labels Alone Fail Unless Retrieval Checks Permissions

A Confidential-labeled vector index returning tenant B snippets to user A is an **authorization failure**, not merely a labeling miss. Reviews must verify control propagation alongside row-level ACLs anchored in source lineage and trusted identities.

### 19.4. Never Call a Prompt “Anonymized” Merely After Dropping Names

Prompts often retain stable account IDs, timestamps, location combos, or narrative details identifying real subjects. Assess linkability and purpose/recipient alignment; prefer approved tools, bounded context, synthetic illustrations, and pre-egress minimization.

### 19.5. Responding to Stale RAG Labels

1. Restrict retrieval routes under proper authority when exposure risk exists.
2. Identify source versions and derived chunk/index pointers.
3. Re-evaluate classifications on both sources and derivatives.
4. Update ACLs/filters and reindex or purge stale cached outputs.
5. Inspect vendor prompt/log retention and existing copies.
6. Verify cross-user/cross-tenant denials using synthetic fixtures.
7. Document open unknowns rather than claiming models “forgot” deleted index rows.

### 19.6. Model Training Data Cannot Simply Be “File-Deleted”

Purging a training extract cuts raw copy sprawl yet proves nothing about memorization inside weights. Run dedicated model privacy assessments and legal/contract checks proportional to risk, bringing **model artifacts, provenance, and output exposure** under documented review.

## 20. Retention/Deletion: Wrong Labels Cause Over-Retention or Premature Deletion

### 20.1. Two Opposite Failure Modes

**Over-retention:** Stale labels/owners/purposes leave records retained past approved windows and synced to backups/analytics. **Premature deletion:** Records under legal hold or audit mandates get mistagged or assigned wrong retention rules, triggering early purges. Classification reviews must connect retention policy owners and legal evidence rather than deriving retention periods from sensitivity labels alone.

### 20.2. Purposes Change Without Triggering Review

A contact list collected for support is repurposed for marketing; staff assume that because the label stayed Internal, reuse is fine. **Classification grants no purpose authorization.** Purpose changes require independent purpose/recipient/legal reviews and control updates.

### 20.3. Decision Table

| Review finding | Action required | Must not infer |
|---|---|---|
| Tier raised due to PII | Re-verify access/masking/DLP | All copies already protected |
| Tier lowered post true anonymization | Record transform evidence | Historical copies are anonymous too |
| Purpose ended | Review retention/deletion eligibility | Immediate blanket backup wipe |
| Legal hold applied | Restricted retention and access review | Open read access for everyone |
| Subject deletion approved | Check copies/recipients/restore ledger | Source row alone needs deletion |
| Vendor contract expired | Run recipient/export/deletion workflow | Provider purged all backups |
| Source migrated | Propagate labels/retention to target | Retention clock resets at migration |
| Snapshot restored | Apply current classification, ACLs, deletion ledger | Legacy labels remain valid |

### 20.4. Impact on Metrics

Reporting `expired_sensitive_copies=0` may be false whenever unreviewed sources went untagged as sensitive. Pair inventory classification quality/coverage with retention eligibility; never boast zero unapproved copies when label coverage lags.

### 20.5. Legal Holds Do Not Suspend Reviews

Held sources can remain over-exposed; verify classification, effective permissions, encryption, retention, and evidence scope carefully. Never invoke legal holds to justify leaving full raw data in open buckets.

## 21. Backups, Migrations, and Restores: Reviews Cannot Stop at Live Databases

### 21.1. Why Backups Complicate Classification Reviews

Snapshots capture point-in-time state carrying legacy labels and ACL versions. Upgraded sources or deleted subjects persist inside backups until retention expiry. Updating live source tags never updates historical snapshot metadata inside backups.

### 21.2. Migrations Altering Schemas and Purposes

A legacy CRM carries contact/identity fields while a target CRM takes only a subset. Reviews must confirm:
- Which source categories/labels stay, drop, or transform.
- Target data classifications under updated contracts.
- Whether retention clocks/holds propagate properly.
- Whether historical versions/copies stay live.
- Whether legacy QA/test clones remain controlled.
- Whether deprecated APIs, exports, or CDC streams keep serving consumers.
- Whether restores risk reintroducing deleted subjects or old tags.

### 21.3. Illustrative Restore Gate

~~~text
Backup restored to isolated quarantine
  -> identify snapshot time and inherited old classification
  -> compare with current policy, catalog and deletion ledger
  -> recompute effective label / access / purpose restrictions
  -> verify tenant authorization and masking
  -> prevent replay of deleted subjects or unauthorized copies
  -> enable only approved target workloads
  -> register new restored copy and approved retention/TTL
~~~

Never treat an old `Public` tag inside a snapshot as authorization to serve publicly when contents or policies changed.

### 21.4. Never Keep QA Clones “Because They Are Only Test Copies”

Production-derived QA dumps often strip labels and masquerade as synthetic data. Reviews must check provenance, linkability, storage, access, and retention. Default to synthetic-first; exceptions for production-derived fixtures need sign-off and verified cleanup.

### 21.5. Never Wipe Backups Simply Because a Tier Increased

Raising data to Restricted tightens controls without authorizing illegal backup destruction against DR/records rules. Reviews guide restricted restore permissions, retention alignment, and eventual disposition alongside legal/DR owners.

## 22. Mechanisms for Handling UNKNOWN/STALE Labels

### 22.1. State Machine Separating Technical Outcomes

| State | Meaning | Illustrative rule |
|---|---|---|
| `UNCLASSIFIED` | New asset lacking label | Assign owner and restrict high-risk egress |
| `PROVISIONAL` | Heuristic preliminary label | Enforce conservative handling; queue review |
| `REVIEW_REQUIRED` | Material trigger fired | Block risky changes per risk policy |
| `IN_REVIEW` | Evidence gathering active | Block auto-downgrades |
| `APPROVED` | Authorized decision for asset version | Apply controls; monitor triggers |
| `STALE` | Review outpaced by version/current risk | Re-evaluate |
| `CONFLICTED` | Two systems disagree on tier | Authoritative resolution; strict interim tier |
| `PROPAGATION_PENDING` | Catalog updated; consumers lagging | Mark assurance incomplete |
| `REMEDIATION_PENDING` | Label accurate; exposure/copies misaligned | Execute incident/copy remediation |
| `RETIRED` | Asset retired into disposition workflow | Never assume physically erased |

### 22.2. Unknown Does Not Mean Forever Frozen Across All Uses

Set interim handling around contextual risk and criticality: block public/external exports while allowing audited internal reads during urgent owner review. Freezing every unknown asset indefinitely without clear resolution drives teams to shadow exports. Aim for **conservative yet workable, accountable, deadline-bound** controls.

### 22.3. Trust Boundaries Override Client-Supplied Labels

An upload API payload asserting `classification:"public"` from a client is never authoritative. Validate against source content, caller permissions, recipient policy, and server-side review authorities. Users may suggest labels; they cannot authorize downgrades outside authority.

### 22.4. Conflict Resolution

If the catalog reports Internal, DLP flags Confidential, and a vendor contract states Restricted, never rely on last-write-wins. Inspect evidence, taxonomy versions, data categories, source scope, potential DLP false positives, and governing authorities. Enforce the safer risk-aligned tier and escalate until resolved—no silent overrides.

### 22.5. Preserve Historical Decisions When New Ones Take Effect

Evidence needs immutable audit trails and policy versions to explain why a file moved from Public yesterday to Confidential today. Whenever public links operated previously, historical state is vital for incident impact scoping.

## 23. Policy as Code: Blocking the Anti-Pattern at Decision Time

~~~yaml
classification_review_policy:
  policy_id: review-data-classification
  version: 2026-11-30-v1
  owner: data-governance
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  asset_requirements:
    asset_ref: required
    source_provenance: required
    classification_taxonomy_version: required
    owner_and_purpose_ref: required
    review_state: required
    reviewed_asset_version_ref: required_if_approved
    evidence_ref: required_for_risky_decisions
    retention_and_recipient_refs: linked_not_inferred_from_label

  triggers:
    - schema_or_content_material_change
    - new_sensitive_data_category_or_discovery
    - source_or_lineage_change
    - new_join_or_derived_data_product
    - new_public_or_external_recipient
    - new_processing_purpose_or_ai_use
    - new_export_or_bi_access_surface
    - retention_hold_or_contract_change
    - restored_snapshot_or_migration
    - dlp_alert_or_incident_classification_mismatch
    - periodic_risk_based_review_due

  interim_handling:
    unclassified_or_unknown: restrict_high_risk_exports_and_assign_owner
    review_required: preserve_or_strengthen_effective_controls
    conflicted: require_authorized_resolution
    stale: deny_unapproved_downgrade_and_escalate
    availability_exception: scoped_time_limited_audited

  approvals:
    data_owner: required
    review_high_risk_downgrade: independent_privacy_security_review
    public_release: requires_approved_purpose_and_version
    no_review_by_untrusted_client_input: true
    decisions_record_asset_and_policy_versions: true

  propagation:
    consumers:
      - api_response_policy
      - database_iam_and_rls
      - masking_and_redaction
      - exports_and_bi
      - cloud_object_metadata_and_links
      - dlp_and_egress
      - ai_rag_and_prompt_ingestion
      - retention_and_deletion
      - backups_restore_and_qa_copies
    verification_per_consumer: required
    failures_state: propagation_pending
    downstream_external_copies: track_unknowns

  evidence:
    use_protected_metadata_refs: true
    raw_customer_payload_in_notifications: prohibited
    show_review_scope_and_effective_date: true
    all_deleted_or_all_safe_claim_without_evidence: prohibited

  change_control:
    taxonomy_revision: require_mapping_tests
    new_sensitive_field: trigger_schema_contract_tests
    review_deadline: defined_by_risk_policy
    review_owner_missing: escalation
    historic_decision_history: immutable_or_audited
    publication_reports_include_coverage_and_staleness: true
~~~

This is an **illustrative policy schema**, not a turnkey rule pack for a DLP/catalog vendor. Real enforcement requires authoritative asset registries, policy engines, connectors, IAM guards, review workflows, and automated tests rather than YAML alone.

### 23.1. Never Treat Labels as Master Keys

`classification=Restricted` neither defines lawful purposes nor reveals legal holds, approved recipients, or data-subject deletion outcomes. Query dedicated authorities rather than overloading one enum.

### 23.2. Strict Rules Around Downgrades

High-confidence sensitive discoveries can justify automatic temporary protective upgrades under risk policy. Dropping Restricted to Public, however, demands verified transformation proofs, re-identification checks, exact output version pins, approved audiences, and independent sign-off—never an unchecked `make_public=true` toggle.

### 23.3. Time-Bound Exceptions

Urgent exports during catalog outages may use temporary, scoped, audited exceptions under authority. Never let exceptions harden into permanent `ignore_classification_review=true` flags; monitor active and expired counts on dashboards.

## 24. Review Registers and SQL Queries for Surfacing Backlogs

### 24.1. Illustrative PostgreSQL Metadata Schema

~~~sql
-- Example using opaque IDs; not a production schema migration.
CREATE TABLE classification_assets (
  asset_ref text PRIMARY KEY,
  asset_version_ref text NOT NULL,
  source_provenance_ref text NOT NULL,
  classification text NOT NULL,
  taxonomy_version text NOT NULL,
  owner_ref text,
  purpose_ref text,
  review_state text NOT NULL,
  reviewed_asset_version_ref text,
  last_reviewed_at timestamptz,
  next_review_due_at timestamptz,
  effective_handling_profile text NOT NULL,
  updated_at timestamptz NOT NULL
);

CREATE TABLE classification_review_cases (
  review_ref text PRIMARY KEY,
  asset_ref text NOT NULL REFERENCES classification_assets(asset_ref),
  detected_asset_version_ref text NOT NULL,
  trigger_code text NOT NULL,
  proposed_classification text,
  review_state text NOT NULL,
  reviewer_ref text,
  decision_reason_code text,
  decision_policy_version text,
  evidence_ref text,
  opened_at timestamptz NOT NULL,
  decided_at timestamptz
);

CREATE TABLE classification_propagation_targets (
  review_ref text NOT NULL REFERENCES classification_review_cases(review_ref),
  consumer_ref text NOT NULL,
  expected_handling_profile text NOT NULL,
  propagation_state text NOT NULL,
  verified_at timestamptz,
  evidence_ref text,
  PRIMARY KEY (review_ref, consumer_ref)
);
~~~

This schema serves educational clarity. Production systems need ownership bindings, RLS/tenant scoping, identity mapping, immutable decision histories, and retention/audit policies. Update `reviewed_asset_version_ref` only alongside approved decisions rather than syncing it eagerly before review.

### 24.2. Detecting Stale Asset Reviews

~~~sql
SELECT
    asset_ref,
    classification,
    review_state,
    asset_version_ref,
    reviewed_asset_version_ref
FROM classification_assets
WHERE review_state <> 'approved'
   OR reviewed_asset_version_ref IS DISTINCT FROM asset_version_ref
   OR owner_ref IS NULL
   OR (
     next_review_due_at IS NOT NULL
     AND next_review_due_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
   );
~~~

This returns **review candidates**, not definitive proof of mislabeling: version mismatches might be non-material, and owners might live in an external directory. Production queries should use trusted cutoffs, trigger metadata, and asset-type criteria.

### 24.3. Finding Incomplete Propagations

~~~sql
SELECT
  r.review_ref,
  r.asset_ref,
  COUNT(*) FILTER (
    WHERE p.propagation_state <> 'verified'
  ) AS unverified_consumers
FROM classification_review_cases r
LEFT JOIN classification_propagation_targets p
  ON p.review_ref = r.review_ref
WHERE r.review_state = 'approved'
GROUP BY r.review_ref, r.asset_ref;
~~~

If `classification_propagation_targets` has zero rows for a review, `COUNT(*) FILTER` returns 0 despite missing consumer tracking. **Never mistake 0 pending for success when required targets were never registered**. Validate against mandatory consumer expectations in catalogs/policies.

### 24.4. Never Query Raw Records to Measure Review Progress

Compute `review_count` and `stale_label_count` from metadata. To measure detection quality, use authorized protected scanners and summary signals without exporting PII samples into analytics queries or telemetry labels.

### 24.5. Decision Auditability

Updating state to `approved` proves little without reviewer, policy version, asset version, timestamp, rationale, and evidence. Maintain append-only histories or immutable snapshots to reconstruct past exposure; current-state rows alone erase historical context.

## 25. Metrics: Tracking Review Coverage, Stale Labels, and Conclusion Quality

### 25.1. Do Not Count Tag Presence Alone

Reporting 100% tagged assets while 30% predated schema/lineage/recipient changes, 20% lack owners, and 10% keep unreviewed public links makes `label_coverage=100%` meaningless regarding trustworthiness.

### 25.2. Essential Metrics

| Metric | Unit | Meaning | Pitfall |
|---|---|---|---|
| `classified_asset_coverage` | % known assets tagged | Measures metadata presence | Does not measure correctness |
| `reviewed_current_asset_coverage` | % eligible assets approved at current version | Decision freshness | Requires complete denominator inventory |
| `unreviewed_sensitive_assets` | Count | Sensitive assets awaiting valid review | Scanner category blind spots |
| `stale_classification_count` | Count | Labels triggered or mismatched in version | Trigger false positives |
| `classification_owner_missing` | Count | Assets lacking accountable owners | Stale owner mappings |
| `review_backlog` | Count | Open pending cases | Classifier may under-detect |
| `review_lag` | Time | Elapsed from trigger to decision | Needs severity/risk weighting |
| `classification_change_count` | Count | Label changes | Spikes can reflect improved oversight |
| `critical_downgrade_requests` | Count | High-risk downgrade requests | Not inherently malicious |
| `propagation_pending_count` | Count | Consumers awaiting new label verification | Missing required targets |
| `unexpected_public_sensitive_assets` | Count | Severe label/ACL mismatch | Public-share scanner coverage limits |
| `data_copy_review_gap_count` | Count | Known copies lacking current handling tags | External replicas unobserved |
| `review_exception_age` | Time | Age of temporary exemptions | Needs policy SLA bounds |
| `classification_disagreement_count` | Count | Scanner/catalog/vendor conflicts | Unclear authoritative source |
| `post_review_incident_rate` | Scope-aligned rate | Do leaks persist post-review? | Avoid naive causality |
| `sensor_inventory_coverage` | % known targets | Are storage/data locations scanned? | Shadow copies omitted |

### 25.3. Review Coverage Formula

\[
\text{CurrentReviewCoverage}
=
\frac{\text{eligible known assets reviewed for current material state}}
{\text{all eligible known assets in declared inventory scope}}
\times 100\%
\]

Clearly define:
- What qualifies as an eligible asset; do disposed legacy assets sit in the denominator?
- What constitutes current material state when a schema version changes without sensitivity impact?
- Which cloud accounts, SaaS tools, logs, databases, and on-prem stores enter scope?
- Are unknown/unmonitored stores reported separately?
- Return N/A when the denominator equals 0 rather than 100%.

### 25.4. Unchanged Labels Do Not Imply Failed Reviews

Confirming a Confidential asset remains Confidential after annual review is a valid outcome. Never incentivize quotas like “reclassify 20% annually” or measure review value strictly by upgrade counts.

### 25.5. Rising Review Counts Can Reflect Better Visibility

Better discovery surfaces unreviewed assets, temporarily increasing stale counts and findings. Assess **detection coverage, confidence, mitigated risks, and actual access outcomes** rather than penalizing reviewers when backlogs initially grow.

### 25.6. Illustrative Prometheus/OpenTelemetry Metrics

~~~text
# Counts and labels are illustrative examples, not real telemetry.
classification_assets_known{environment="prod",asset_class="dataset"} 1200
classification_assets_reviewed_current{environment="prod",asset_class="dataset"} 950
classification_assets_review_required{classification_band="confidential"} 120
classification_assets_unowned{asset_class="object_storage"} 32
classification_review_backlog{trigger_class="new_sensitive_field"} 16
classification_propagation_pending{consumer_class="export"} 5
classification_sensitive_public_exposure_candidates{environment="prod"} 2
classification_review_events_total{outcome="approved_unchanged"} 84
classification_review_events_total{outcome="approved_upgrade"} 18
classification_review_events_total{outcome="approved_downgrade"} 3
classification_inventory_last_success_timestamp_seconds{provider_class="cloud"} 1796000000
classification_inventory_scan_errors_total{provider_class="saas",reason="permission_denied"} 2
~~~

Keep raw asset IDs, PII-bearing object keys, emails, full URLs, case refs, and recipient names out of metric labels. Use bounded dimensions and enforce RBAC for detailed registry drilldowns.

### 25.7. Dashboard Views Worth Building

- Review coverage alongside known inventory gaps.
- Stale/unreviewed assets by classification, source, owner, and purpose.
- Unresolved schema/purpose/recipient triggers.
- High-risk Public/Confidential mismatches.
- Median/tail review latency by severity, never hiding high-risk tails.
- Propagation progress per consumer and pending verifications.
- External recipient/vendor copies still unknown.
- Downgrade history and expired exceptions.
- DLP/incident findings rooted in classification misses.
- Retention/deletion workflows blocked by unknown classification.
- Last successful scan timestamps, data cutoffs, and policy versions.

Never allow dashboards to leak raw cross-tenant assets or publicly name individual staff involved in mistakes.

## 26. Phased Remediation Roadmap Away from the Anti-Pattern

### 26.1. You Cannot Fix This via a Batch “Mark Everything Restricted” Script

Bulk-relabeling assets without review breaks production workflows, encourages shadow exports, and leaves root causes untouched. While interim restrictions protect high-risk gaps, **owner decisions, trusted lineage, and tests** prevent both under- and over-classification.

### 26.2. Four Phases

| Phase | Goal | Deliverable |
|---|---|---|
| Discover | Locate unlabeled/stale/unknown assets and active recipients | Inventory stating coverage and unknowns |
| Prioritize | Assess exposure risk, open paths, and material changes | Risk-ranked review backlog |
| Decide | Review evidence, classification/purpose/handling | Versioned approved decisions |
| Enforce/verify | Propagate controls, reconcile copies, and run tests | Per-target evidence + follow-ups |

### 26.3. Phase A — Baseline and Containment

1. Locate assets with unknown/stale labels, missing owners, or open public ACLs.
2. Identify sensitive contents, tenants, and recipients via safe metadata/discovery.
3. Immediately triage high-risk public or active egress flows.
4. Apply interim restrictive controls under incident/change authority.
5. Record unknowns, scanner coverage, and assigned owners.
6. Never blindly purge raw records or shut down critical services without checking holds/dependencies.

### 26.4. Phase B — Design Review Contracts

- Define taxonomy versions and handling matrices.
- Establish material triggers across sources, schemas, purposes, and recipients.
- Implement owner/steward workflows and independent downgrade approvals.
- Specify evidence schemas and immutable review histories.
- Govern policy updates and timed exceptions.
- Map integrations to IAM, APIs/masking, DLP, retention, and copy registries.

### 26.5. Phase C — Automate Discovery and Routing

Wire catalog events, schema registries, DLP alerts, CI checks, and vendor onboarding into review cases; classifiers recommend rather than decide unilaterally. Build queue deduplication, idempotency, review SLAs, and backlog alerts—preferring metadata/policy-bounded sampling over full payload copies.

### 26.6. Phase D — Enforce and Verify

Post-decision:
- Update authoritative catalogs and active handling profiles.
- Revalidate API/CSV/BI outputs alongside field/row allowlists.
- Propagate controls to object versions, search indexes, AI/RAG, and data products.
- Revoke unapproved public/external shares.
- Re-check retention, legal holds, and subject deletion queues.
- Reconcile downstream copies, recipient confirmations, and restore gates.
- Validate via synthetic tests and record per-target evidence.

### 26.7. Put Clear Bounds on Bulk Remediation

Prioritize batches by owner, risk tier, or cohort with explicit scopes, monitoring, and stop criteria. Never auto-mark every `.csv` Public or every `.pdf` Restricted. Optimize for **shrinking genuine stale-label risk** rather than cosmetic KPI wins.

## 27. Runbook: Misclassification Causing Sensitive Exposure

### 27.1. Trigger Scenario

DLP detects customer contacts inside a Public-tagged file carrying an active public share link. Download volume is unknown; multiple object versions exist, a BI dashboard embeds previews, and a vendor connector reads the link.

### 27.2. Incident Response Flow

~~~text
Unexpected sensitive content under low classification
  -> validate signal and source identity/tenant scope
  -> assess current effective audience and data categories
  -> contain active exposure under approved incident authority
  -> preserve minimal protected evidence
  -> open classification review and incident case if applicable
  -> correct label with owner/policy-version decision
  -> deploy IAM/masking/egress/export/retrieval corrections
  -> inventory object versions, downloads, recipients, caches
  -> reconcile retention/hold/deletion obligations
  -> verify controls and record residual unknowns
  -> update trigger detection and regression tests
~~~

### 27.3. Immediate Questions to Answer

| Question | Why it matters |
|---|---|
| Which actor/system set the old tag? | Root cause |
| Which versions/content carry PII? | Exposure window |
| Was the link genuinely publicly reachable? | Effective access |
| Do access/download logs exist? | Evidence strength |
| Which categories and tenants are affected? | Severity and obligations |
| Do derived BI/search copies exist? | Scope beyond source |
| Are vendors/subprocessors involved? | External follow-up |
| Do retention rules/legal holds apply? | Safe disposition |
| Did DLP block or merely alert? | Never assume no leak |
| How far did the new label propagate? | Enforcement completion |

### 27.4. Never Automatically Declare a “Confirmed Breach” from One Regex Hit

Regex PII detectors have false positives; verify content, provenance, and recipients carefully. Yet never delay containment while genuine restricted files remain public. Incident severity and legal notice decisions stand apart from catalog label updates.

### 27.5. Do Not Abuse Deletion Authority

Revoking public access curbs ongoing leakage immediately, whereas deleting objects under hold/DR rules or belonging to unaffected tenant B destroys required data. Separate access containment from retention/deletion workflows with explicit sign-off.

### 27.6. When Source Tags Are Correct Yet Derivatives Leak

For example, the CRM source is correctly Confidential, yet an aggregated public report added raw drill-through rows. Fix **derived output classification and execution controls** rather than merely bumping the source label and declaring victory. Root cause typically sits in export contracts or BI grants.

### 27.7. Honest Closeout Summary

A grounded summary reads: “File v8 was upgraded, public links were revoked, and API/BI controls were verified; external downloads lack full telemetry so copy reconciliation remains open.” Never announce “100% of all data is safe” while unknowns endure.

## 28. Synthetic Lab: Observing Classification Drift Without Real Customer Data

### 28.1. Lab Objectives

Learners observe how schema/content changes demand classification reviews, identify owners and scopes, avoid auto-downgrading masked payloads, and verify propagated output enforcement across isolated synthetic environments.

### 28.2. Dataset v1 — Public Approved Aggregates

~~~yaml
dataset:
  ref: DATASET-TEST-CAMPAIGN
  version: v1
  source_provenance: synthetic
  classification: public
  review_state: approved
  columns:
    - week_bucket
    - campaign_name
    - aggregate_impressions
  audience: approved_public
  no_raw_subjects: true
~~~

### 28.3. Dataset v2 — Adding Linkable Fields

~~~yaml
dataset:
  ref: DATASET-TEST-CAMPAIGN
  version: v2
  source_provenance: generated_synthetic_with_sensitive_shape
  classification: public
  review_state: review_required
  columns:
    - week_bucket
    - campaign_name
    - aggregate_impressions
    - synthetic_customer_ref
    - synthetic_contact_email
  distribution:
    export_job: paused_pending_review
    public_dashboard: restricted_in_sandbox
  trigger:
    - schema_new_contact_category
    - risk_of_linkable_individual_records
  expected_decision:
    do_not_reuse_v1_public_approval: true
    evaluate_classification_and_output_contract: true
~~~

Values are synthetic yet mirror **identifiable schema shape and lineage**. In real systems, classification tracks actual provenance/contents without misclassifying every test fixture email as real personal data.

### 28.4. Step-by-Step Exercises

1. Compare v1 and v2 and highlight material shifts.
2. Explain why v1's approval fails to cover v2.
3. Open a review case and assign ownership.
4. Define interim safe handling while review stays pending.
5. Design a public-safe aggregate excluding stable IDs/contacts.
6. Assess re-identification/small-cohort risk prior to any downgrade.
7. Update policy versions and evidence references.
8. Verify JSON/CSV/dashboard outputs hold no synthetic private markers.
9. Test tenant A/B isolation where datasets span tenants.
10. Simulate object versions (v1 public, v2 restricted) across live and historical reads.
11. Simulate provider `202 Accepted` on delete—confirming state remains pending.
12. Simulate scanner IAM permission error—recording unknown rather than safe.
13. Trace QA clones and logs holding v2 markers.
14. Write a closeout summary clearly separating verified items from pending follow-ups.

### 28.5. Code Review Exercise: Risk of Exposing Full Entities

~~~java
// Exercise pseudocode with no production database.
record ExportRequest(String purposeRef, String recipientRef, String tenantRef) {}

ExportResponse exportCampaign(ExportRequest request, AuthContext auth) {
    requireTrustedTenantAndPurpose(auth, request);
    AssetDecision decision = classificationRegistry.requireCurrentApprovedDecision(
        "DATASET-TEST-CAMPAIGN", "v2");

    requireApprovedRecipientAndHandling(decision, request.recipientRef());

    // Select only fields permitted inside the approved contract.
    return aggregateReportWithApprovedFields(
        request.tenantRef(), decision.approvedOutputContractRef());
}
~~~

This illustrates a conceptual design demanding server-side authz, trusted request bindings, query minimization, and automated tests—do not treat `classificationRegistry.requireCurrentApprovedDecision` as a built-in Spring Boot feature.

### 28.6. Lab Passing Criteria

| Criterion | Expected result |
|---|---|
| Material trigger | Linkable field changes caught |
| Owner/governance | Valid sign-off, no client-supplied label trust |
| Correct handling | v2 public exports blocked pending review |
| Data minimization | Public output limited to reviewed aggregates |
| Access | Tenant/role restrictions verified |
| Copy inventory | Prior versions and exports tracked |
| Evidence | Zero raw customer values embedded |
| Verification | Both metadata updates and access tests pass |
| Unknowns | Provider/scanner outages not treated as safe |
| Reflection | Recognizes need to triage regex/synthetic false positives |

### 28.7. Never Test Using Real Customer Files

Rely on synthetic markers, reserved test domains, and isolated sandboxes; never paste customer IDs or live secrets into courses, CI logs, or chat prompts. Should real sensitive records ever appear inside a sandbox unexpectedly, enter the incident workflow instead of cloning them as examples.

## 29. Comprehensive Test Matrix for Classification Review Programs

### 29.1. Review Triggers and Asset Identity

| Test | Scenario | Expected outcome |
|---|---|---|
| New field contains personal contact | Schema/data category changed | REVIEW_REQUIRED |
| Filename rename only | Identity/content unchanged | Do not auto-public/downgrade |
| Key reused with new object version | New contents | Review updated version |
| Content changed under identical schema | New free text injected | Content-aware trigger fires |
| Source provenance changed | Synthetic → production-derived | Re-evaluate |
| New join added | Two formerly separate sources merged | Re-evaluate linkability |
| New AI use purpose | Support tickets routed to LLM provider | Purpose/recipient review |
| New vendor recipient | CRM contacts shared externally | Recipient contract review |
| Unapproved public share | Anyone-link active on sensitive asset | Contain and review |
| Policy taxonomy revised | Legacy tier retired | Version migration |
| Legal hold changed | Retention semantics shifted | Records review, block auto-purge |
| Owner changed | Prior sign-off lacks live owner | Confirm/reassign |
| Review past due | Zero schema triggers detected | Scheduled backlog alert |
| Data volume climbs | Narrow cohorts become granular | Contextual risk review |
| New external region | Residency/contract boundary changed | Review |
| Source version unknown | Stale catalog metadata | Restrictive pending/unknown |
| Unsupported content type | Scanner fails to read PDF/image | Coverage gap flagged |
| Duplicate trigger events | Identical material event fires twice | Idempotent case handling |
| Out-of-order version event | Stale tag update arrives late | Current version wins |
| Malicious client-set Public label | Caller lacks review authority | Reject |

### 29.2. Classification Decisions and Governance

| Test | Scenario | Expected outcome |
|---|---|---|
| Existing Confidential confirmed unchanged | Evidence supports tier | Valid approved review |
| Downgrade Restricted to Public | Lacks independent approval | Block |
| Auto-downrank after zero regex hits | Free text unscanned | Block automatic downgrade |
| Upgrade triggered by sensitive signal | High confidence | Safe containment + review |
| False PII alert on synthetic fixture | Approved test dataset | Close as false positive with evidence |
| Ownerless asset | Asset contains sensitivity | Escalate, never auto-approve |
| Self-approved high-risk exception | Requester matches reviewer | Reject |
| Review references stale v3 | Current asset at v8 | Re-evaluate v8 |
| Decision lacks evidence | Public release requested | Reject/require evidence |
| Conflicting catalog/vendor tags | No authoritative resolution | CONFLICTED |
| Expired exception | External share remains live | Revoke/review |
| Active legal hold | Business purpose ended | Keep restricted; do not delete |
| Handling vs. ACL mismatch | Tagged Confidential yet ACL public | Control verification FAIL |
| Unapproved recipient | Export targets unknown domain | Deny/escalate |
| Expired contractual purpose | Same data and recipient | Reassess |
| Broad effective permissions persist | Catalog upgraded | Remediation pending |
| Review closes with zero consumers | Unlisted downstream targets | Coverage failure |
| Ambiguous legal interpretation | Rules need clarity | Escalate to Privacy/Records |

### 29.3. API, Storage, Pipeline, and AI Regressions

| Test | Scenario | Expected outcome |
|---|---|---|
| New ORM column auto-serialized | Sensitive column added | DTO allowlist test fails |
| Tenant A reads B | Missing RLS/authorization | Deny, never merely mask |
| Error log dumps contact info | Exception handler path | Sanitization test fails |
| CSV export emits raw phones | Masked in UI, raw in export | Fail |
| Kafka event omits label | Consumer treats as Public | Propagation gap |
| CDC replays legacy label | Newer policy active | Reject downgrade |
| Object v2 turns sensitive | Old Public tag lingers | Review and restrict |
| SaaS copies omitted from catalog | Sync known externally | External inventory gap |
| CDN caches stale public copy | Origin link revoked | Follow up on cached exposure |
| BI small cell | Cohort size = 1 | Inference risk review |
| RAG chunk leaks tenant B | Retrieval ACL missing | Deny + incident response |
| Prompt sent to unapproved AI provider | User submits restricted note | Egress guard test fails |
| Embeddings preserve linkable metadata | Source was masked | Review derived output |
| QA clone pulled from prod | Claimed synthetic | Provenance check fails |
| Restored legacy snapshot | Stale ACLs and tags | Current policy restore gate |
| Hold covers backup | User requests wipe after label change | Honor legal hold |
| Deletion API returns 202 | Accepted, unverified | Mark pending |
| Search index stays accessible | Source label tightened | Incomplete remediation |
| Vendor ACKs label change | Subprocessor copies unobserved | Partial evidence |
| Scanner loses permissions | Detected hits drop | Coverage gap alert |
| Audit log overwritten | Historical tag erased | Traceability FAIL |

### 29.4. Reporting, Privacy, and Negative Tests

| Test | Scenario | Expected outcome |
|---|---|---|
| 100% tagged, only 60% reviewed | Dashboard proclaims everything safe | Reject overclaim |
| Reviewed version superseded | Late schema event arrives | Mark stale promptly |
| Zero pending with no targets listed | Incomplete consumer registry | Mark unverified |
| Multi-tenant shared asset | Counts double-counted globally | Distinct asset counting |
| Raw email in Prometheus labels | PII + high cardinality | Reject |
| Untrusted review webhook | Forged approval event | Reject |
| Duplicate review callback | Identical decision resent | Idempotent handling |
| Outdated last scanner timestamp | Dashboard shows green fresh state | Stale warning |
| Scanner outage counts as 0 risk | Zero observations captured | Report Unknown |
| Fake public file used in test | Zero real subjects | Synthetic-only |
| Reviewer browses raw prod unnecessarily | Over-broad evidence collection | Minimize/escalate |
| Historic downgrade purged | Exposure timeline lost | Append-only history |
| Unauthorized cross-tenant review read | Tenant A views B's review | Deny |
| Aging review backlog | Missing owner escalation | Process gap |
| Scorecard penalizes upgrade spikes | Perverse incentive | Risk-context metrics |
| Report claims zero incidents | DLP lacks channel visibility | Qualify statement by scope |
| Post-review link stays public | Only catalog updated | Fail enforcement gate |
| Claim all copies erased | Vendor backups pending | Reject overclaim |
| Auto-wipe triggered by label change | Shared DR snapshot held | Block |
| Policy revised while UI hints lag | UI still displays Public | Change-release check fails |

### 29.5. Synthetic Test Fixture

~~~yaml
classification_review_test_fixture:
  environment: isolated-learning-test
  taxonomy_version: classification-v4
  assets:
    - asset_ref: TEST-PUBLIC-V1
      asset_version_ref: v1
      classification: public
      review_state: approved
      source_provenance: generated_synthetic
    - asset_ref: TEST-PUBLIC-V2
      asset_version_ref: v2
      classification: public
      review_state: review_required
      trigger: sensitive_shape_field_added
      expected_effective_handling: restrict_external_export
    - asset_ref: TEST-CONFIDENTIAL-V3
      asset_version_ref: v3
      reviewed_asset_version_ref: v3
      classification: confidential
      review_state: approved
      external_copies:
        - vendor_copy_pending_confirmation
    - asset_ref: TEST-UNKNOWN
      asset_version_ref: v1
      classification: unknown
      review_state: unreviewed
      owner_ref: null

  tenants: [TENANT-TEST-A, TENANT-TEST-B]
  simulated_controls:
    - api_field_projection
    - cloud_public_access_policy
    - bi_export
    - dlp
    - rag_retrieval_acl

  expected:
    v2_public_approval_reused: false
    v1_material_review_valid_for_v2: false
    unknown_asset_treated_public: false
    downgrade_without_authority: false
    cross_tenant_read_allowed: false
    source_label_change_erases_vendor_copy: false
    no_real_customer_values_used: true
    scoped_evidence_required: true
    late_provider_ack_implies_everything_safe: false
~~~

### 29.6. Test Exit Criteria

Do not test review-case unit state alone; validate **runtime handling** across APIs, exports, BI, RAG, cloud shares, copy inventories, retention, restore replays, and authoritative approvals. Block policy releases whenever critical paths still rely on stale labels without governed remediation or timed exceptions.

## 30. Case Study: A “Public” Report Turns Into a Multi-Tenant Customer Repository

### 30.1. Context

A commerce platform serves tenants A and B. Marketing stores a campaign aggregate file approved as Public. After one sprint, a new BI job adds customer references, emails, and free-text support metadata under the exact same cloud object key, while public dashboards embed it, an AI assistant indexes it, and an export job feeds a campaign analytics vendor.

~~~mermaid
flowchart TD
  A["CRM/support data tenants A/B"] --> B["BI transformation v1/v2"]
  C["Public marketing aggregates"] --> B
  B --> D["Cloud object campaign-report.csv"]
  D --> E["Public dashboard/CDN"]
  D --> F["RAG chunks & vector metadata"]
  D --> G["Vendor SaaS export"]
  D --> H["Downloadable CSV"]
  I["Data catalog label PUBLIC v1"] --> J["API/share policy"]
  J --> E
  K["Material schema/lineage change"] -. "review missing" .-> I
  L["DLP detects contact categories"] --> M["Review and incident triage"]
  M --> N["Restrict, relabel, propagate and reconcile"]
~~~

### 30.2. Simulated Timeline

| Milestone | Event | Impact |
|---|---|---|
| T0 | Report v1 aggregated, approved Public | Compliant in scope |
| T1 | Pipeline v2 appends IDs, emails, and ticket notes | Material classification trigger |
| T2 | No review; v1 label inherited | Anti-pattern triggered |
| T3 | Public dashboard/CSV keep serving v2 | Potential exposure |
| T4 | Campaign vendor ingests v2 | New recipient/copy |
| T5 | AI/RAG index ingests v2 | Derived copies/queries |
| T6 | DLP flags contact patterns | Review + incident triage |
| T7 | Owner upgrades v2 to Confidential | Label decision |
| T8 | Public shares locked, exports paused, RAG reindexed | Control remediation |
| T9 | Vendor/downloaded copies still need verification | Cannot claim “all safe” |

### 30.3. Root Cause Analysis

1. Asset ID bound to mutable object key rather than content versions.
2. Schema change events fired no classification reviews.
3. Public catalog label propagated indefinitely.
4. Exports/BI lacked allowlists and purpose validation.
5. Public share controls omitted label-version checks.
6. Vendor connector ingested all BI columns blindly.
7. RAG indexing skipped re-evaluating sensitive free text.
8. Derived outputs had no designated review owner.
9. Dashboards measured `label_coverage` instead of `reviewed_current_coverage`.
10. Review cases lacked linkage to external copy actions.

### 30.4. Step-by-Step Safe Decisions

| Item | Recommended action | Prohibited conclusion |
|---|---|---|
| Current public link | Restrict/revoke under authority and verify effective ACLs | Do not assume zero downloads |
| Content v2 | Assess categories/tenants/lineage | Public filename proves nothing |
| Classification | Owner approves Confidential with version/evidence | Regex DLP is not the final verdict |
| BI export | Field/row minimization, authorized delivery | Changing tag alone suffices |
| RAG | Strip/restrict sensitive chunks, run ACL tests | Models forget once index purges |
| Vendor copy | Confirm receipt, scope, retention/subprocessors | Vendor deleted because source label changed |
| Object versions | Reconcile v1/v2/replicas/caches | 404 on current key = all erased |
| Retention/deletion | Review purpose/holds and disposition | Wipe held datasets indiscriminately |
| DLP incident | Separate raw signal, validated incident, confirmed disclosure | Auto “confirmed breach” |
| Final report | Distinguish verified vs. pending/unknown | “100% all copies secure” |

### 30.5. Exercises

1. Pinpoint when label v1 lost validity for v2.
2. Identify owners for CRM source, BI derivative, and public distribution.
3. Draft a `classification_review_case` for object v2.
4. Specify tentative safe handling pending final decision.
5. List taxonomy/version and legal/purpose metadata requiring verification.
6. Design schema-drift detection catching new contact columns.
7. Write SQL querying metadata registries for reviewed-version mismatches.
8. Check whether Public/Confidential sources and joined outputs should share classifications.
9. Write API/export negative tests blocking email/ticket-note leakage.
10. Design tenant A/B authorization checks.
11. Contrast a DLP alert against confirmed external data disclosure.
12. Plan access revocation without breaking valid Public v1 assets.
13. Trace candidate copies across CDN, BI, RAG, vendors, and downloads.
14. Explain why deleting the current object does not equal physical erasure.
15. Add review triggers for new AI providers and shifting marketing purposes.
16. Define role separation for Public downgrade approvals.
17. Design a dashboard displaying `reviewed_current_coverage` and pending propagations.
18. Draft a report stating data cutoffs, confidence, and unknown vendor copies.
19. Propose source-side field minimization ahead of export.
20. Build regression tests ensuring v3 never repeats the anti-pattern.

### 30.6. Illustrative Report

~~~yaml
classification_incident_review:
  case_ref: CASE-CLASSIFICATION-TEST-42
  asset_ref: catalog/campaign-report
  affected_asset_versions: [v2]
  formerly_approved_version: v1
  previous_classification: public
  revised_classification: confidential
  review_trigger: downstream_sensitive_contact_detection
  root_causes:
    - missing_schema_change_trigger
    - unsafe_label_reuse
    - missing_export_field_allowlist
  reviewed_by: authorized-data-owner
  policy_version: classification-v4
  effective_access_actions:
    public_link_restricted: verified
    bi_export_projection: verified
    rag_acl_and_reindex: pending
  copy_reconciliation:
    object_versions: in_progress
    vendor_active_copy: pending_confirmation
    vendor_backup_scope: unknown
    prior_downloaded_copies: unknown
  reporting:
    raw_customer_records_in_report: false
    confirmed_external_download: not_established
    all_copies_eradicated: not_claimed
~~~

### 30.7. Case Study Conclusion

A trustworthy conclusion states: **“v2 labels were reviewed and upgraded, and public/BI paths were restricted or corrected within verified scope; RAG, vendor, object versions, and downloaded copies remain under follow-up.”** Never claim “updating the tag succeeded so zero exposure occurred” after sensitive files operated outside scope.

## 31. Preventing Recurrence: People, Processes, and Architecture

### 31.1. Never Reduce Incidents to “Someone Forgot to Review”

Systems often expect humans to remember reviews while **failing to alert on content shifts**, omitting owners, allowing public exports despite stale reviews, and lacking delegated approval roles. Whenever incidents happen, ask **what design flaw made skipping review easier than doing the right thing**.

### 31.2. Root-Cause Diagnostic Questions

- Do assets carry stable identities/versions and accountable owners?
- Do schema pipelines emit events when sensitive columns land?
- Do scanners inspect free text, attachments, and images?
- Who can apply or lower labels, and is there an audit trail?
- Do review decisions cover sources, derived copies, and affected tenants?
- Do runtime access/export policies enforce **current** approved classifications?
- Do UIs clearly show active labels and owner review hooks?
- When policies shift, are DLP/BI/RAG/APIs notified and tested?
- Are backups, old versions, vendors, and downloads inventoried?
- When catalog/scanner permissions fail, how cleanly do pipelines fail closed?
- Do users have safe alternatives avoiding raw exports?
- Do metrics track current review coverage and verification, not just tag counts?
- Do retention/deletion workflows check legal holds and purposes?
- Where do reviews stall from missing time or unclear authority?
- Do tests catch v1 tags surviving onto v2 payloads?

### 31.3. Safe-by-Default Design Reduces Manual Reliance

| Underlying anti-pattern | Systemic fix |
|---|---|
| Label once forever | Material-change triggers + periodic reviews |
| Unclear ownership | Asset ownership registry + escalation |
| Users pick Public freely | Trusted server-side classification authority |
| Unreviewed schema edits | CI/data-contract policy gates |
| Copies strip labels | Lineage + metadata/event propagation |
| Export APIs serialize Entities | DTO/field allowlists + authorization |
| Public links too easy to flip | Named-user defaults + risk-aware approvals |
| ACL-free RAG indexes | Retrieval-time tenant/role checks |
| Unlabeled QA prod clones | Synthetic-first + clone registries/TTLs |
| Restores bring back stale tags | Restore gates + current policy/ledger checks |
| Untracked vendor copies | Recipient inventories + contractual controls |
| Missing review metrics | Current-review coverage, pending/unknown tracking |
| Evidence contains PII | Protected metadata-only audits |
| Tag edits assumed sufficient | Per-consumer enforcement verification |
| Labels dictate retention | Independent obligation/hold policies |

### 31.4. Practical Role-Based Training

Staff should know how to flag mislabeled items without re-sharing them publicly; developers how to keep new ORM fields out of serializers; analysts how to inspect small-group/linkability exposure; vendor managers how to vet recipients; and SREs how to reconcile backup/restore labels. Skip vague slide decks in favor of default-safe engineering guardrails.

### 31.5. Evaluate Review Performance with Workload and Risk Context

Teams running frequent data transforms naturally generate more review cases; high counts never signify poor compliance on their own. Track **overdue backlogs, risk-weighted coverage, trigger precision, propagation failures, and verified control outcomes**, watching for friction pushing teams toward shadow tooling.

### 31.6. Fix Governance Before Expanding Taxonomies

Splitting four tiers into eight fixes zero drift if existing assets lack owners and versions. Prioritize authoritative catalogs, review workflows, lineage, and control hooks ahead of taxonomy complexity.

## 32. Difficult Decisions: Balanced Reviews Instead of Extremes

### 32.1. Should Internal Auto-Upgrade to Restricted?

Applying **temporary restrictive handling** on high-confidence credential/secret detections aligns with risk policy, provided review cases open with owners, due dates, and false-positive workflows. Neither lock labels permanently without human review nor keep live secrets public while “awaiting confirmation.”

### 32.2. Should Aggregated Datasets Auto-Downgrade?

Downgrade only after checking the exact output version and transformation: aggregation granularity, small cohorts, differencing vectors, linkable attributes, stable IDs, metadata, and intended recipients. A `GROUP BY` alone never establishes anonymity. An aggregate output can clear Public release while its source remains Confidential; keep decisions independent.

### 32.3. Should Every Overdue Review Block All Access?

No blanket rule applies: weigh risk tier, audience, purpose, and availability. Blocking external/public exports of overdue sensitive assets is generally justified, whereas critical internal operational reads may follow bounded policy fallbacks. Never silently default to Public during catalog outages, and forbid open-ended exemptions.

### 32.4. Should Data Be Deleted When Classification Changes?

Higher sensitivity does not command deletion; lower sensitivity does not command permanent retention. Purge decisions stem from purpose, retention clocks, holds, and verified subject requests across copies—with classification serving solely as a risk/handling input.

### 32.5. Should Sources and Derivatives Share One Review?

Never by default. Source reviews clarify baseline categories and obligations, whereas joins, aggregates, tokenization, RAG chunks, exports, and vendor feeds alter contexts and recipients. Define clear inheritance rules and explicit triggers demanding independent derivative reviews.

### 32.6. What If Reviewers Lack Access to Raw Data?

Use schema metadata, protected classifier alerts, bounded policy-approved samples, provenance/lineage, statistical risk scores, and decision support. Where evidence remains inadequate, keep unknown/pending states and conservative controls rather than handing out raw dumps or rubber-stamping “approved”.

### 32.7. What If Two Scanners Conflict?

Reject last-write-wins. Check taxonomy mappings, classifier confidence, content modalities, approval scopes, and asset versions. Route conflicts to owners/subject reviewers, keep audit trails intact, and hold permissions strict pending resolution.

### 32.8. When Is a Review Considered Complete?

Track two distinct milestones:
1. **Classification decision complete:** Authorized owners approved label/handling for the exact asset version.
2. **Remediation complete:** All required controls and copy/recipient streams passed scope verification or hold governed pending/retained exceptions.

Dashboards should expose both milestones instead of collapsing them into a single checkbox.

## 33. Advanced Exercises and Self-Assessment Questions

### 33.1. Exercise A — Schema Shifts Under Same Filename

Dataset `weekly_public_campaign` emitted 1,000 aggregate rows in v1; v2 adds per-user `account_ref` and `contact_email` under the identical object key labeled Public v1. Tasks:
1. State the trigger and why v1 approval cannot extend to v2.
2. Specify interim safe handling while under review.
3. List affected consumers: BI, CSV exports, CDN, AI, and vendors.
4. Write allowlist and effective public-audience tests.
5. Define evidence separating actual downloads from configured access.

### 33.2. Exercise B — Pseudonymized Data Proposed for Public Release

Data science hashed customer IDs via `SHA256(email)` and requested Public release. Explain dictionary/linkability risks, purpose/recipient gates, aggregate alternatives, independent risk review, and downgrade authority—using no real production emails.

### 33.3. Exercise C — Unchanged Schema Yet Shifted Content

A `note` column previously storing issue categories begins capturing customer phones and street addresses unnoticed by schema monitors. Design bounded content detection, review triggers, support-UI/training improvements, and safe sampling.

### 33.4. Exercise D — Legal Hold vs. Retention Conflict

A Confidential dataset ended reporting purpose while a subset sits under legal hold and an internal QA clone stays wide open. What must classification review address? Separate hold preservation, disposition eligibility, and tenant scopes without purging shared backups improperly.

### 33.5. Exercise E — RAG Leaks Cross-Tenant Docs

Document v2 carries an accurate Confidential tag, yet retrieval omits tenant filtering. Explain why classification review alone fails to repair authorization, and write negative tests spanning source indexes, vector metadata, retrieval APIs, and outputs.

### 33.6. Exercise F — Updated Policy vs. Stale Dashboards

Governance shifted customer contact categories from `Internal` to `Confidential`, yet DLP policies and dashboards still inspect legacy tags. Design versioned change events, consumer acknowledgments, false-complete alerts, and dashboard caveats.

### 33.7. Exercise G — DLP Fires 100 Alerts on Synthetic Files

A QA fixture mimicking card formats generates 100 alerts. Distinguish alert counts from validated classification defects, and design signal triage and regressions without disabling broad detectors.

### 33.8. Exercise H — Caller Submits Public Tag via API

An editor submits `{"asset_ref":"X","classification":"public"}` through an API. Define trust boundaries, authorization, owner approvals, audit history, and invalid-downgrade rejection rules.

### 33.9. Exercise I — Snapshots Pre-Date Reclassification

Restoring last month's backup loads an object once Public yet now containing Restricted context into staging. Specify quarantine, current policy checks, deletion ledgers, tenant isolation, restricted access, and copy lifecycle.

### 33.10. Exercise J — Assessing Remediation Program Outcomes

Post-rollout of triggers, stale asset counts double then decline, DLP alerts rise, and review completion hits 95%. Analyze:
- Did detection coverage improve or did user behavior change?
- How many high-risk Public mismatches actually closed?
- How many copies remain unverified?
- Does the review denominator include newly onboarded assets?
- Did actual exposure duration drop, or only tags?
- Do regression tests prove ongoing prevention?

### 33.11. Deliverables Package

Compile a **synthetic classification-review package** containing:
- Data inventory and asset versions.
- Taxonomy/handling matrix.
- Source/derived/recipient lineage graph.
- Material-change triggers and case routing.
- Decision record with owners/evidence.
- YAML policy and review state machine.
- Five negative tests across labels, ACLs, tenants, and copy propagation.
- Sample metadata dashboard showing coverage and unknowns.
- Remediation plan including external copy follow-up.
- Summary distinguishing decision approval from verified enforcement.

### 33.12. Grading Rubric

| Criterion | Standard |
|---|---|
| Anti-pattern diagnosis | Identifies root review gaps and drift drivers |
| Scope | Covers versions, contents, tenants, recipients, and copies |
| Decision | Grounded labels/handling under clear authority |
| Risk balance | Avoids auto-Public/auto-purge and blanket lockouts |
| Propagation | Controls verified with per-consumer evidence |
| Security/privacy | Zero raw PII pasted into submission |
| Technical tests | Catches stale labels, authz gaps, API/BI/RAG, restores |
| Reporting | States cutoffs, versions, coverage, and unknowns |
| Governance | Owners, review cadences/triggers, exception controls |
| Outcome | Remediates leak paths rather than catalog tags alone |

## 34. Checklist Against “Skipping Classification Review”

### 34.1. Inventory and Baseline

- [ ] Asset inventory spans structured/unstructured/cloud/SaaS/data products.
- [ ] Source provenance, classifications, and source/derived lineage tracked.
- [ ] Stable asset identities and versions/generations maintained.
- [ ] Data categories and label owners assigned.
- [ ] Unknown/unreviewed/stale/conflicted assets surfaced.
- [ ] Tenant/account/region/recipient scopes documented where applicable.
- [ ] Last review timestamps, taxonomy versions, and review evidence recorded.
- [ ] Scheduled review due dates and material-change triggers active.
- [ ] Unknown never defaults to Public.
- [ ] Filenames/extensions never treated as proof of sensitivity.

### 34.2. Review Workflow and Approval Authority

- [ ] Owners/stewards assigned alongside ownerless-asset escalation.
- [ ] Reviews log rationale, asset versions, decisions, and evidence.
- [ ] Downgrade rights and independent high-risk reviews enforced.
- [ ] Client-supplied labels carry no authority.
- [ ] Absence of PII detections never triggers auto-downgrades.
- [ ] Masked/aggregated data assessed for linkability.
- [ ] Reviews verify purposes, recipients, retention/holds rather than inferring from tags.
- [ ] Periodic reviews complement event-driven triggers.
- [ ] Prior approvals cannot apply silently after material content changes.
- [ ] Decisions and overrides preserve immutable audit trails instead of silent overwrites.
- [ ] Exceptions require scope, owner, expiry, and justification.
- [ ] High-risk unknown/pending items carry conservative handling.

### 34.3. Controls and Propagation

- [ ] API/JSON/GraphQL/CSV/PDF outputs use approved field projections.
- [ ] Row/tenant authorization operates independently from masking.
- [ ] Schema shifts trigger contract tests and label reviews.
- [ ] Public/anyone sharing enforces active classification versions.
- [ ] IAM/recipients/DLP/BI/exports receive propagated metadata.
- [ ] Search indexes, caches, and object versions included in reviews.
- [ ] AI/RAG sources, chunks, and vector metadata pass ACL/classification checks.
- [ ] Third-party SaaS and vendor copies tracked in recipient inventories.
- [ ] Backups/restores reconcile active labels, permissions, and deletion ledgers.
- [ ] Production-derived dev/test/CI datasets never masquerade as synthetic.
- [ ] Logs/telemetry exclude newly discovered raw sensitive values.
- [ ] Propagation ACKs verified separately from enforced access changes.
- [ ] Incident remediation and copy disposition run dedicated workstreams.

### 34.4. Metrics, Assurance, and Incidents

- [ ] Track current-review coverage rather than mere tag presence.
- [ ] Track backlogs, stale/unknown counts, and ownerless assets.
- [ ] Monitor per-consumer propagation coverage and failures.
- [ ] Pair scanner health/freshness metrics alongside asset counts.
- [ ] Triage critical Public/sensitive mismatches first.
- [ ] Never equate zero DLP alerts with zero sensitive data.
- [ ] Evaluate detection quality across false positives/negatives.
- [ ] Omit raw PII, signed URLs, and direct IDs from metric labels.
- [ ] Maintain containment runbooks for mislabeled public exposures.
- [ ] Separate incident severity evaluation from label edits.
- [ ] Reconcile external copies and download telemetry against evidence.
- [ ] Never claim all copies safe/erased while unknowns remain.
- [ ] Maintain regression suites across APIs/exports/BI/RAG, tags, and restores.
- [ ] Enforce tenant authz tests preventing cross-tenant access.
- [ ] Drive governance reviews into safer defaults rather than retraining alone.
- [ ] Reports state policy versions, cutoffs, coverage, reviewed scope, and open tasks.

## 35. Summary: Classification Review Keeps Policy Grounded in Reality

The **“Skipping Classification Review”** anti-pattern takes hold when organizations treat **data labels as immutable constants** while sources, contents, purposes, linkability, recipients, and storage continuously shift. An accurate day-one label guarantees nothing after migrations, BI joins, public links, schema updates, AI ingestion, or snapshot restores. One stale tag simultaneously widens **IAM grants, breaks API/export masking, blinds DLP, warps retention, leaves QA/cloud/SaaS copies ungoverned, and exposes sensitive assets outside bounds**.

~~~text
Inventory + provenance + data categories
  -> initial classification and authorized owner
  -> material-change / scheduled review triggers
  -> scoped evidence and risk/context assessment
  -> versioned classification and handling decision
  -> policy-aware propagation to every data path
  -> runtime verification: IAM, masking, DLP, exports, AI
  -> retention/copy/restore/recipient reconciliation
  -> drift detection, coverage metrics and incident feedback
  -> continuous improvement of controls and review rules
~~~

**Key Takeaway:** *“Tagged” does not mean “accurately tagged”; “review approved” does not mean “every access path secured”; “label updated” recalls zero downloaded files; and “no alerts” proves zero absence of sensitive data.* Effective reviews bind **exact asset versions, accountable owners and rationales, material-change triggers, safe interim handling, downstream control propagation, and verifiable evidence**.

Ultimately, the goal is treating **sensitive information proportionally to current risk and purpose**—neither stamping everything Restricted nor flipping Public recklessly. Whenever labels turn uncertain, **reduce exposure risk, escalate for authorized review, inspect copies, and state unknowns transparently** rather than waving workflows through unchanged.
