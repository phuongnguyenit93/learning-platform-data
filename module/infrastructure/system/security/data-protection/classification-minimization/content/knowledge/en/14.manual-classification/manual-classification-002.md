# Owner level selection: Manually deciding data classification tiers

A system can automatically detect strings resembling emails or field names containing the word "password," but tools do not always understand **what the data is used for, who is allowed to access it, and the real-world consequences if it is exposed**. A dataset named "feedback" might contain only ordinary product reviews, or it could contain financial information, ID document photos, or private data in free-text messages. Determining the protection level requires someone who understands the business context to take responsibility.

**Owner level selection** is the process in which the **data owner** applies organization-approved classification criteria to select a protection tier for a data asset or part of one, documents the basis, takes accountability for the decision within their authority, and triggers reassessment when context changes. Manual classification is not arbitrarily picking a label from a dropdown list.

This lesson belongs to the **Manual classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's scope is designing classification and data minimization policies from inventory, sensitivity labels, processing purpose, and sharing scope to masking, collection limits, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle.

After this lesson, learners can:

- Explain how a data owner selects a tier and distinguish the authority of data owner, security owner, privacy/legal, data steward, and engineering.
- Evaluate data categories, source, purpose, scale, recipients, linkability, and impact if data is exposed, altered, or lost.
- Propose a classification tier with evidence, timestamp, effective scope, and approval decision.
- Design handling for cases where a table/file has sections with different sensitivity levels, when owner and classifier conflict, or when a downgrade is needed.
- Link the selected tier to access control, masking, sharing, retention, deletion, and downstream copies.
- Test the tier-selection workflow and the actual effectiveness of policy in the application.

## 1. Who is the owner and what is "level selection" really?

In data governance, the **data owner** is the role assigned accountability for a data asset: understanding its business meaning, defining its purpose, necessary scope, impact of misuse, and related conditions. This person may be a business unit head or an authorized delegate. They are **not necessarily** the DBA, developer, file uploader, or legal subject of the personal data.

**Manual classification level selection** comprises a sequence of decisions:

1. Confirm the asset, owner, source, and data version.
2. Understand the current purpose, user groups, and data recipients.
3. Identify data categories, sensitivity, scale, and risks from combining with other sources.
4. Assess consequences if disclosed, altered without authorization, or made unavailable.
5. Select a protection tier from the official scale and explain why it fits.
6. Route for additional verification/approval if the tier is high, conflicted, an exception, or a downgrade request.
7. Record a versioned label and propagate the decision to systems enforcing permissions, masking, exports, and lifecycle.

A label lacking an accountable party, evidence, and enforcement mechanism is merely **descriptive information**, not yet a complete control.

### 1.1. Manual classification and automated classification complement each other

| Aspect | Manual owner selection | Automated classification tools |
|---|---|---|
| Primary input | Purpose, consequences, context, affected subjects | Schema, field names, metadata, regex, rules, models |
| Strengths | Understands business meaning and impact | Processes large volumes, detects changes, applies rules consistently |
| Weaknesses | Can be biased, inconsistent, time-consuming | Can false-positive, miss items, or lack context |
| Output | Authoritative decision with rationale and boundaries | Signals/suggestions or policy-applied labels |
| On conflict | Inspect evidence, define scope, route for review | Do not automatically downgrade a verified source label |

A classifier detects a contact-information field, yet cannot tell whether it is a synthetic example or real people's data. Conversely, an owner may overlook a file containing credentials if relying only on descriptions from the development team. Combining both sources reduces errors, though **conflict-resolution rules** are still required.

## 2. Distinguishing roles and authority boundaries

A data owner is entrusted with selecting a tier within a defined scope; not every owner can self-approve downgrades or accept major risks.

| Role | Responsibilities | Boundaries |
|---|---|---|
| **Data/business owner** | Define meaning, purpose, impact, scope, and propose/select tier | Cannot unilaterally invent a legal basis for a new purpose |
| **Security owner** | Review protection levels, DLP, encryption, permissions, exports, and security exceptions | Cannot replace the data owner in deciding business need |
| **Privacy/legal/compliance** | Assess processing conditions and applicable legal/contractual obligations | Does not replace technical verification |
| **Data steward** | Manage taxonomy, inventory, metadata, lineage, workflows, and label quality | Cannot arbitrarily lower tiers without authority |
| **Engineering/platform** | Implement policy across APIs, DBs, files, ETL, logs, backups, data warehouse | Must not pick low tiers merely for operational convenience |
| **Authorized risk owner** | Accept residual risk within tolerable bounds | Cannot waive mandatory requirements |

In smaller organizations, roles may be combined, but conflicts of interest must be controlled. In particular, **someone who wants to share an asset externally should not hold sole authority to downgrade that asset's label**.

### 2.1. Responsibility assignment pattern

In the RACI table, **R** executes, **A** is ultimately accountable for the decision, **C** is consulted, and **I** is informed.

| Decision or operation | Data owner | Security | Privacy/legal | Engineering |
|---|---|---|---|---|
| Define purpose and required data | A/R | C | C | C |
| Propose classification tier with rationale | A/R | C | C | C |
| Review protection for high-risk cases | C | A/R within security scope | C | I |
| Determine related processing obligations | C | C | A/R | I |
| Implement label into technical policies | A/C | C | I | R |
| Test masking, export, deletion, permissions | C | A/C | C | R |
| Decide exceptions above threshold | Per risk owner delegation | C | C | I |

This RACI is illustrative only. The organization must designate **one accountable party for each specific decision**, avoiding confusing classification-tier approval with authority to accept all risks.

## 3. Tier scale: what must an owner understand before choosing?

Owners must choose from the **organization's published and approved taxonomy**. Example of a four-tier scale:

| Reference tier | Consequence if exposed | Example | Controls typically considered |
|---|---|---|---|
| **PUBLIC** | Approved for publication | Public product documentation | Integrity protection, publication permission management |
| **INTERNAL** | Not intended for public release; limited impact if exposed | Non-sensitive work procedures | Restrict sharing outside the organization |
| **CONFIDENTIAL** | Could significantly affect individuals, customers, or business | User profiles, unpublished contracts | Need-to-know, encryption, export limits, audit |
| **SECRET** | Could cause severe harm if exposed or misused | Production private keys, highly sensitive strategic plans | Very narrow permissions, secret management, strict sharing checks |

**There is no single tier scale uniform across all organizations.** Some use RESTRICTED, HIGHLY_CONFIDENTIAL, or other structures. Order, criteria, and mandatory measures must be defined by internal policy. Owners must not invent tier names or assume SECRET is always the highest tier everywhere.

### 3.1. Classification tier is not data category

An asset may carry category **PERSONAL_CONTACT**, **FINANCIAL**, **LOCATION**, **ACCESS_SECRET**, or multiple categories simultaneously. It also carries an effective protection tier according to the classification scale and enforcement scope.

- **Data category:** what kind of information is it?
- **Classification level:** what level of protection based on impact?
- **Specified purpose:** for what purpose is the data processed?
- **Access policy:** who may do what, on which fields/records?
- **Retention:** when does the purpose end and how must it be kept/deleted?
- **Legal basis/processing conditions:** does the processing satisfy applicable obligations?

Selecting **CONFIDENTIAL** does not mean data is kept forever; nor does it permit using the data for every purpose or every recipient.

## 4. Impact assessment criteria

To avoid gut-feeling selections, owners should document **what happens if data is accessed improperly, altered, lost, or used out of purpose**.

### 4.1. Confidentiality

This is the core dimension of confidentiality tiers. Ask:

- Does the asset contain data linkable to individuals, trade secrets, or authentication secrets?
- What could unauthorized parties infer from content, metadata, or joining with other sources?
- Do a single record and a large dataset carry different consequences?
- If a vendor or off-duty employee receives the asset, does risk increase?

For example, a document containing one dummy email is not equivalent to an export containing emails and transaction histories of many customers. One must examine **actual nature and scale**, not just pattern occurrence.

### 4.2. Integrity

Data that is not highly confidential can still demand very high integrity if tampering leads to wrong decisions. Examples include public price lists, transaction statuses, or authorization configurations.

If the organization uses a composite level across CIA, clear rules are needed on how each dimension contributes; if the level primarily measures **confidentiality**, integrity and availability requirements must be recorded as supplementary dimensions. Do not automatically assign **SECRET** just because data must be highly accurate.

### 4.3. Availability

Data loss, unusable keys, or failed backups can halt services. Owners should define recovery requirements and outage impact with engineering. **High availability does not automatically imply high confidentiality.**

### 4.4. Scale, granularity, and re-identifiability

| Factor | Example to consider | Impact on classification |
|---|---|---|
| Scale | One record vs. all customers | Scope of consequences upon exposure |
| Granularity | Monthly order count vs. individual transaction history | Ability to infer behavior |
| Linkability | Account ID joins to identity table | Seemingly non-identifying data can be linked |
| Special sensitivity | Free-text notes, info relating to vulnerable subjects | May require higher protection |
| Recipients and copies | Assigned support only vs. multiple vendors | Expands trust boundary |
| Strategic value | Unpublished deal documents | Consequences for organization and partners |

**Hashing, tokenization, and masking do not automatically make data anonymous.** Re-identifiability, combinable sources, and key/mapping-table management must be assessed.

### 4.5. Obligations and commitments

Contracts, industry policies, and data protection requirements may impose specific conditions. Owners must identify relevant subjects and sources; privacy/legal or authorized roles verify actual obligations. Do not infer retention periods, penalty levels, or legal bases solely from a label.

## 5. Questionnaire guiding the owner's decision

| Question | Expected evidence or answer |
|---|---|
| Asset name, ID, source, and version? | Data inventory and schema/content version |
| What business outcome does the data serve? | A specific purpose, not "improve business" |
| What information categories exist? | Category list and verification source |
| Risk if exposed/altered/lost? | Consequence description across CIA and scope of affected subjects |
| Scale and linkability? | Reasoned estimate, inference risk assessment |
| Which users and recipients need it? | List of roles, workloads, vendors/recipients |
| Are there unnecessary fields? | Field–purpose mapping and data reduction approach |
| Where do copy flows go? | Database, ETL, cache, files, logs, backups, test, BI |
| Are there source labels or classifier signals? | Rule IDs, provenance, reliability, and conflicts |
| Does policy mandate a minimum tier? | Policy ID and confirmation by authorized person |
| Is a reviewer or exception needed? | Security/privacy/risk owner per approval matrix |
| When must it be reassessed? | Schema, content, purpose, recipient, retention triggers |

Do not use mechanical point addition to "offset" mandatory requirements. A production private key appearing once can still cause severe consequences.

## 6. Controlled manual classification workflow

~~~mermaid
flowchart TD
    A["New asset or reclassification needed"] --> B["Register asset ID, source, version, owner"]
    B --> C["Inventory categories, purpose, copies, recipients"]
    C --> D["Owner assesses impact and minimum tier"]
    D --> E["Select level, record rationale and evidence"]
    E --> F{"Sufficient info, proper authority?"}
    F -- "No" --> G["PENDING_REVIEW and temporary protection"]
    G --> C
    F -- "Yes" --> H{"High tier, conflict, or downgrade request?"}
    H -- "Yes" --> I["Security and stakeholders review"]
    H -- "No" --> J["Owner confirms per policy"]
    I --> K{"Approved?"}
    K -- "No" --> L["Keep label / revise / escalate"]
    K -- "Yes" --> M["Record effective label and version"]
    J --> M
    M --> N["Apply policies: permissions, masking, DLP, sharing"]
    N --> O["Lineage, retention, deletion, and testing"]
    O --> P["Reassess when scope changes"]
~~~

### Step 1. Confirm owner and scope

Input must not simply be "customers table." **Asset ID**, schema, version, storage location, source, sensitive fields, and related data flows are required. If a dataset is created from multiple sources, the output owner and source conditions they must respect must be identified.

If no valid owner exists or provenance is unclear, move to **PENDING_REVIEW** or equivalent; do not default to PUBLIC to let the system proceed.

### Step 2. Gather evidence safely

Schemas, data catalogs, data maps, category lists, scan results, test data samples, or aggregate statistics may be used. When viewing real records is necessary, limit viewers, purpose, access environment, and content volume. Do not copy full sensitive documents into minutes, chats, or classifier logs.

### Step 3. Assess against approved taxonomy

Identify policy-mandated minimums and factors that may necessitate a higher tier. Owners should distinguish the **proposed tier** from the **effective tier**; an unreviewed asset does not automatically gain usage rights under a new proposal.

### Step 4. Select tier and write rationale

Example of a good decision:

> Select CONFIDENTIAL for support ticket data because it contains contact info linked to customers and free-text note fields may include sensitive details. Only staff assigned to the ticket may view originals; engineering reports must use a version with personal data reduced.

The statement "choose CONFIDENTIAL because my team is used to this tier" explains neither consequences nor scope.

### Step 5. Review and approve

Under many policies, high-tier decisions, downgrades, out-of-scope sharing, or conflicting signals require an independent reviewer. The workflow must specify **who can approve and within what authority**. A successful security review does not replace determining legal conditions for a different processing purpose.

### Step 6. Store, enforce, and verify

Record the label in the registry, store evidence and version, and sync enforcement points such as database/API, object storage, DLP, data warehouse, and search tools. Test actual view permissions, exports, and masking; do not stop at clicking "Save label."

### Step 7. Monitor and reclassify

When fields are added, purpose changes, recipients change, or new info emerges, the old label may no longer hold. Systems need change-event review triggers rather than relying solely on periodic reminders.

## 7. Selecting tiers at table, field, record, and file levels

**One label for an entire dataset** is not always sufficient.

| Labeling level | Example | Technical note |
|---|---|---|
| Asset/dataset | Entire customer profile table | If columns cannot be filtered, the whole asset needs appropriate protection |
| Field/column | Email, address, payment token reference | Field-level masking and access permissions |
| Record | Ticket with especially sensitive content | May require record-level permissions or isolation |
| Document/file | PDF, email, image, audio recording | Inspect content, metadata, comments, attachments |
| Region/chunk | PDF page, OCR segment, search chunk | Avoid losing labels during partial extraction and retrieval |
| Derived asset | Aggregate report, transcript, vector index | Has separate owner, source, and tier assessment |

### 7.1. Assets with multiple sensitivity levels

Suppose an orders table has transaction month and delivery address. The month field may be low sensitivity, whereas the address requires protection. If the platform only grants table-level permissions, the owner must not pick a low tier for the whole table because "most columns are non-sensitive."

Resolution: classify down to the field level, create controlled views, restrict export fields, or protect the entire asset at the level appropriate for the **most sensitive unseparated part**.

However, a report stripped of detailed information and verified may be **reclassified**. Do not assume every aggregate report is SECRET simply because the source has one SECRET column; nor assume outputs are anonymous if small-group inference is possible.

### 7.2. Labels when joining or copying

- **Exact copy:** normally must preserve source label and restrictions or apply equivalent controls.
- **Multi-source join:** may increase sensitivity as new data enables identification or inference.
- **Field projection:** evaluate remaining content and scope to consider a new tier.
- **OCR/transcript:** text extracted from images or audio can still contain sensitive data.
- **Summaries and AI output:** can repeat confidential data; do not auto-downgrade.
- **Embeddings/search index:** must assess ability to retrieve or infer source information.
- **Logs/backups/test:** not label-exempt zones; can retain sensitive copies.

If a downstream system cannot carry source labels, compensating controls are required or the flow must be blocked before data is mis-shared.

## 8. Metadata of a tier-selection decision

Decision records must trace **who chose, for what, under which version, based on which criteria, and who approved**.

Illustrative YAML example containing no real data:

~~~yaml
classification_decision_id: OWNER-LABEL-2026-002
asset_id: support/customer-case-attachments
content_version: 12
decision_type: INITIAL_MANUAL_CLASSIFICATION
state: APPROVED

ownership:
  data_owner: support-data-owner
  security_reviewer: security-reviewer
  technical_custodian: support-platform

context:
  purpose_id: support_case_resolution
  sources:
    - customer_upload
    - support_ticket_attachment
  recipients:
    - assigned_support_staff

data_assessment:
  categories:
    - PERSONAL_CONTACT
    - FREE_TEXT_CASE_DETAIL
  confidentiality_impact: significant
  integrity_impact: moderate
  availability_impact: moderate
  uncertainties:
    - free_text_may_contain_additional_sensitive_information

classification:
  effective_level: CONFIDENTIAL
  minimum_level_per_policy: CONFIDENTIAL
  taxonomy_version: CLASSIFICATION_TAXONOMY_V3
  label_scope: asset
  rationale:
    - linkable_customer_contact_details
    - attachments_may_contain_sensitive_content

handling:
  access_policy_ref: SUPPORT_NEED_TO_KNOW_V2
  sharing_policy_ref: SUPPORT_EXTERNAL_REVIEW_V2
  masking_policy_ref: SUPPORT_EXPORT_REDACTION_V1
  retention_policy_ref: SUPPORT_ATTACHMENT_RETENTION_V2
  log_raw_content: false

approval:
  selected_by: support-data-owner
  reviewed_by: security-reviewer
  approved_on: "2026-11-30"
  evidence_refs:
    - INVENTORY-SUPPORT-009
    - SCHEMA-REVIEW-014
  recheck_on:
    - content_change
    - purpose_change
    - new_recipient
    - classification_policy_change
~~~

A **reviewed_by** line in YAML does not by itself prove the reviewer approved it: real systems must verify authoritative decisions, history, and confirmation state. Evidence references should point to access-controlled records, without storing personal data copies in the catalog.

### 8.1. Minimum information to retain

- Asset ID, source, content/schema version, owner.
- Categories, proposed tier, effective tier, policy, and review status.
- Impact-based rationale and scope conditions.
- Processing purpose, users/recipients, lineage, and key copies.
- Decision maker, approver if required, timestamp, and evidence.
- Mappings to permissions, masking, exports, retention, and deletion.
- Changes that will trigger label reassessment.

## 9. Designing UI/workflows to prevent arbitrary owner selection

An interface offering only a PUBLIC–SECRET dropdown easily leads owners to pick the most convenient tier. The interface should provide:

1. Asset ID, source, schema, and verified purpose.
2. Category list and automated alerts with evidence metadata.
3. Impact questions on exposure, alteration, loss, and affected subjects.
4. Policy-mandated minimum tier if applicable.
5. Selectable tiers accompanied by descriptions, not just names.
6. Mandatory rationale, evidence, and uncertainties.
7. Preview of technical impact when changing tiers: view permissions, exports, masking, DLP.
8. Clear review route for high tiers, downgrades, or conflicts.
9. Submit-for-approval button distinct from making a label effective.
10. Audit trail and content version to prevent applying labels to modified content.

States such as **DRAFT**, **PENDING_REVIEW**, **APPROVED**, **REJECTED**, **SUPERSEDED**, and **EXPIRED** may be defined. An **UNCLASSIFIED** or **UNSCANNED** asset does not mean PUBLIC; default protection and limits on sensitive operations must apply per policy.

## 10. Downgrades, upgrades, and classifier conflicts

### 10.1. When new sensitive content is discovered

If a previously INTERNAL file is discovered to contain production credentials, cautious protection must be applied immediately per policy, copies checked, potentially exposed credentials handled, and routed to owner/security review. **Merely changing the label to SECRET does not remediate an already leaked key.**

### 10.2. Downgrades require evidence

A request to change CONFIDENTIAL to INTERNAL should include:

- New data version and reason for change.
- Data reduction or redaction method, with verification results across all layers.
- Assessment of re-identifiability, small groups, and linkable sources.
- Review of contractual conditions, obligations, recipients, and purpose.
- Authorized approver and change history.
- Plan to sync permissions/labels for affected copies.

Do not downgrade merely because a file is about to be sent to a partner or because one column was hashed. Without evidence, keep current protection and require further assessment.

### 10.3. When owner and rule engine produce different tiers

For example, the owner selects INTERNAL while the rule engine detects a verified CONFIDENTIAL source. The system must not follow a "last write wins" rule. Schema, provenance, content, scope, and mandatory floors must be checked; while conflict remains unresolved, choose **PENDING_REVIEW** with appropriate protection.

The final decision must record rule/version, reviewer, rationale, and downstream impact.

## 11. Owner level selection must tie to purpose and minimization

An asset may need high protection yet **still be collecting or sharing more fields than necessary**. Good encryption does not make over-collection reasonable.

For instance, a booking platform has a table containing name, email, appointment time, free-text notes, and status. The reporting team only needs daily completed appointment counts.

A good workflow:

1. Data owner confirms the **daily_completed_appointment_count** purpose.
2. Engineering produces a dataset containing only date and total appointment count, without exporting emails or notes.
3. Security checks permissions, export capability, and inference risks when groups have few records.
4. Owner assesses the protection tier of the **derived asset**, retaining lineage to the source.
5. Use separate retention for the report, without keeping source data longer just because the dashboard needs history.

Classification and minimization are **complementary controls**: one protects data that must be used; the other reduces how much data must be kept and lowers risk at the root.

### 11.1. Retention does not depend solely on the label tier

Two CONFIDENTIAL assets can have different lifecycles: transaction records, support tickets, and incident logs serve different purposes and obligations. Owners define purpose and end milestones; privacy/legal confirm retention obligations; engineering implements purges, backup lifecycles, and post-restore handling.

Do not pick a fixed duration solely because an asset is SECRET. Nor keep every copy until the source asset's final expiration if copies can be deleted earlier under the approved purpose.

## 12. Delivering level-selection results to enforcement points

An APPROVED decision is meaningful only when it affects the actual behavior of systems.

~~~text
authorizeDataUse(actor, assetId, purposeId, destination, fields):
    asset = inventory.getVerifiedAsset(assetId)
    label = classificationRegistry.getEffectiveApprovedLabel(
        assetId, asset.contentVersion
    )
    purpose = purposeRegistry.getApproved(purposeId)

    if asset is missing or label is missing:
        deny("Unknown asset or unverified classification")

    if purpose is missing:
        deny("Unknown processing purpose")

    if not processingConditions.satisfied(asset, purpose, destination):
        deny("Processing conditions not satisfied")

    if not accessPolicy.allows(actor, asset, label, purpose, destination):
        deny("Actor or recipient lacks authorization")

    if not fieldScope.allows(fields, asset, purpose):
        deny("Requested fields exceed approved purpose")

    output = readOnlyMinimumAllowedData(asset, fields, purpose)
    output = applyProtectionAndMasking(output, label, destination)

    if not receiverCanEnforceControls(destination, label):
        deny("Recipient cannot protect output")

    registerDerivedAssetAndRetention(output, asset, purpose)
    auditMetadataOnly(actor.id, asset.id, label.decisionId, "allowed")
    deliverUnderApprovedControls(output, destination)
~~~

This is **illustrative pseudocode**, not a complete component. Production still needs to handle version changes between check and read, record-level permissions, transactions, retries, temporary files, and lineage-recording failures after sharing.

| Enforcement point | How label is used | Verification |
|---|---|---|
| Database/API | Read permissions, field/row filtering, masking | Negative tests with unauthorized accounts |
| File/object storage | Download permissions, sharing links, versions | Export and authorization tests |
| Email/DLP | Block or review outbound data | Test unapproved recipients |
| BI/warehouse | Aggregated datasets instead of raw data | Verify scope and purpose |
| Search/AI/RAG | Filter documents/chunks before retrieval | Test unauthorized users |
| Logs/traces | Do not copy secrets or excess payloads | Error-path tests |
| Backup/restore | Preserve permissions, labels, and deletion state | Restore drills |
| Retention/deletion | Delete source, copies, and derivatives properly | Job status and evidence |

Do not accept arbitrary client-sent PUBLIC labels as grounds for granting access; **label sources must be trusted and hold an effective decision**.

## 13. Scenario: owner classifying a customer support platform

A platform has the following assets:

| Asset | Data | Preliminary assessment needed |
|---|---|---|
| **customer_accounts** | Email, phone number, account ID | Identifiability, usage scope, field-level protection |
| **support_tickets** | Free-text content and attachments | May contain unanticipated sensitive data |
| **operations_logs** | Route, request ID, errors, sometimes raw queries | Block excess data at source, classify logs by content |
| **monthly_ticket_stats** | Ticket counts by month/group | Assess small-group inference potential |
| **ai_search_index** | Chunks and embeddings from tickets | Retain provenance, permissions, and retention |
| **staging_db_copy** | Subset of production data | Do not auto-downgrade due to environment change |
| **customer_exports** | CSV sent to support partner | Approved purpose/recipient, protection, and copy deletion |

The data owner can choose an appropriate tier for **support_tickets** based on the impact of data linked to customers and free-text notes; the security owner checks permissions and sharing destinations; engineering implements the policy. **Monthly_ticket_stats** may be assessed at a lower tier if genuinely aggregated, reduced in granularity, and free of significant inference risk.

If engineering wants to use **staging_db_copy** for testing, the data owner should require synthetic data or an approved data-reduction plan rather than changing the label because "it's only for internal use."

### 13.1. A poor decision and a good decision

**Poor:** "Choose INTERNAL because my team created the data. Need to send to a vendor so we can't pick CONFIDENTIAL."

**Better:** "This is a weekly ticket-count summary containing no direct identifiers; small-group risk and combinable sources have been checked. Propose INTERNAL strictly for derived version V3, retain the source tier, and require security review prior to vendor sharing under the approved purpose."

The second statement includes **scope, version, impact, and conditions** for verification, rather than a convenience excuse.

## 14. Testing the owner level-selection workflow

| Case | Action | Expected outcome |
|---|---|---|
| Missing owner | Label asset without a verified owner | Cannot become APPROVED automatically |
| Wrong authority | Employee from another team changes tier | Denied, audited |
| Missing rationale | Select PUBLIC with no publication basis | Prompts for additional info/review |
| Below mandatory floor | Propose INTERNAL for field holding auth keys per policy | Blocked/escalated |
| Classifier conflict | Owner chooses lower than verified source label | PENDING_REVIEW; no auto-downgrade |
| Unapproved downgrade | API attempts changing SECRET to INTERNAL | Takes no effect |
| New schema | Add contact field or sensitive notes | Triggers reclassification |
| Content version change | File edited after approval | Does not apply old label to new content |
| CSV copy | Export from CONFIDENTIAL source | Preserves label/controls or creates approved reduced copy |
| Lost label | Downstream event/asset lacks metadata | Does not default to PUBLIC |
| New recipient | Send document to unapproved vendor | Blocked and reviewed |
| Out-of-scope field | Dashboard requests email alongside aggregate metrics | Do not export out-of-purpose fields |
| Logs and traces | API fails with synthetic sensitive data | Does not log sensitive payload |
| DLP | Send SECRET file to external email | Blocked per policy |
| Aggregate reclassification | Use table without identifiers but tiny groups | Do not auto-downgrade before inference assessment |
| Backup restore | Restore snapshot carrying old labels | Re-sync labels, permissions, and deletion decisions |
| Retention | Asset and export reach deletion deadline | Purge task has evidence, retries, and copy handling |
| History | Select tier, change rationale, re-approve | Records actor, timestamp, version, rationale, and audit |

Tests must use synthetic or authorized data; avoid creating extra copies of real information merely to test functionality.

### 14.1. Operational metrics

- Percentage of assets with verified owner, label, category, and rationale.
- Count of overdue DRAFT/PENDING_REVIEW decisions.
- Number of downgrade requests, percentage with review and evidence.
- Percentage of schema/content/purpose changes triggering review.
- Number of owner-classifier conflicts resolved on time.
- Percentage of copies and derived assets retaining provenance and labels.
- Number of out-of-scope export attempts prevented.
- Percentage of retention/deletion verified downstream.
- Number of incidents tied to missing labels, wrong labels, or overly broad permissions.

Do not measure quality solely by the percentage of documents labeled SECRET: **over-labeling** hampers operations; **under-labeling** creates gaps. The goal is appropriate tiers and functioning controls.

## 15. Common mistakes

1. Owner selects tiers by gut feeling without impact criteria.
2. Confusing file creator or DBA with the authorized data owner.
3. Downgrading tiers for sharing convenience without reducing actual data or risk.
4. Relying on field names while ignoring free-text notes and attachments.
5. Assuming encryption permits collecting and keeping more data.
6. Looking only at UI masking while APIs/exports still expose raw values.
7. Treating staging/test data as always less sensitive than production.
8. Treating CONFIDENTIAL as a legal basis for any purpose.
9. Using a fixed TTL based on label without considering purpose and obligations.
10. Failing to store owner, rationale, version, and approver.
11. Allowing the data exporter to self-downgrade and self-approve.
12. Failing to resolve conflicts between owner labels and trusted source labels.
13. Failing to update labels when schema, source, or recipients change.
14. Forgetting labels in OCR, transcripts, search, AI/RAG, logs, backups, and exports.
15. Deleting only the primary asset while leaving derived data and copies.
16. Treating UNCLASSIFIED or unscannable as PUBLIC.
17. Approving in the catalog without testing actual permissions.
18. Failing to revisit exceptions and expired decisions.

## 16. Hands-on exercise: selecting tiers and justifying decisions

**Context:** A scheduling application has an appointments table, support tickets, operational logs, a monthly reporting dataset, a PDF document store, an AI search index, and a staging environment. The system uses four illustrative tiers: **PUBLIC / INTERNAL / CONFIDENTIAL / SECRET**. The support team's owner is asked to select tiers for the assets, while the product team wants to share a dashboard with a partner.

Perform the following:

1. Build an inventory listing asset, owner, source, purpose, category, recipients, storage location, and copies.
2. Propose preliminary tiers for each asset; record impact if exposed, altered, or lost, along with remaining uncertainties.
3. Identify cases requiring security owner or privacy/legal consultation without guessing obligations.
4. Design a questionnaire enabling owners to choose appropriate tiers when files contain images or free-text notes.
5. Create a YAML record containing decision ID, asset version, proposed level, effective level, rationale, review state, approver, and policy references.
6. Explain how to prevent the owner from self-downgrading solely because a report must be sent to a vendor.
7. Design a minimal aggregated dataset, check small groups, and create a derived asset with its own label/retention.
8. Describe how labels propagate along PDF → OCR → chunks → AI index; describe deleting derived copies when the purpose ends.
9. Design a workflow for when a classifier detects a secret key inside a document the owner labeled INTERNAL.
10. Propose at least eight tests covering owner authority, downgrades, version changes, wrong recipients, DLP, masking, logging, and backup/restore.

**Hint:** Assess by actual consequences, not just asset names. An aggregated statistic may fit a lower tier than the source after verification, whereas free-text notes and scanned PDFs risk missed info. When labels conflict, keep appropriate protection and route for review. For vendors, check purpose, field sets, sharing scope, and recipients. Staging copies, search indexes, and backups also need explicit labels and lifecycles.

**Takeaway:** *Owner level selection* is an **accountable governance decision**, in which the data owner understands the data and impact to choose an appropriate protection tier under the organization's taxonomy. A label must have a decision maker, scope, rationale, version, and evidence; high-risk or downgrade cases require appropriate review. Decisions create value only when enforced through authorization, purpose limitation, masking, DLP, retention, deletion, and across copies of the data.
