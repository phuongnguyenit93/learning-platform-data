# Label review: reviewing and approving data labels in manual classification

## Learning objectives

After this lesson, learners can:

1. Explain what **label review** is and why the review step carries distinct significance compared to automated discovery, labeling, and policy-change approval.
2. Recognize situations requiring review: inferred labels, hard-to-classify content, missing or conflicting labels, derived data, purpose changes, recipients, and proposed protection downgrades.
3. Build a review workflow with **reviewers, data owners, decision criteria, evidence, statuses, and version history**.
4. Distinguish **APPROVED, REJECTED, NEEDS_MORE_EVIDENCE, and ESCALATED** outcomes and handle data safely when no conclusion exists yet.
5. Apply risk-based reviews and negative sampling to reduce both **false positives (FP)** and **false negatives (FN)** in classification.
6. Link approved labels to **data minimization, masking, access, sharing, retention, deletion, and protection of logs/backups/test**.
7. Design review metadata, policy gates, tests, and operational metrics proving reviews properly affect real systems.

> **Key message:** A data label does not become accurate merely because it was entered into a catalog or predicted by a machine with high confidence. **Label review** must answer: **What object is being labeled, what evidence proves the label fits, who has authority to decide, and how does the system change how it processes the data following that decision?**

This lesson belongs to the **Manual classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's scope is designing classification and data minimization policies from inventory, sensitivity labels, processing purpose, and sharing scope to masking, retention, deletion, logs, copies, and test data across the entire lifecycle.

## 1. What is label review?

**Label review** is the activity of **inspecting, verifying, correcting, and making an accountable decision about a data asset's label**. Labels may be proposed by:

- Automated discovery tools, DLP, or machine learning models.
- An engineer designing a schema.
- A data steward or data administrator.
- A data owner, business team, or operations team.
- Inheritance rules from source datasets/columns.
- An older classification decision needing reassessment.

**Review** is not identical to clicking **Approve**. Reviewers must understand **content, purpose, usage scope, impact, and evidence reliability** before deciding.

### 1.1. Example

In an order processing service, there is a field **customer_contact**:

- Scanner recognizes a phone number pattern and proposes **data_category=PERSONAL_CONTACT**.
- Catalog currently lists **sensitivity=INTERNAL** from an older version.
- Order Service wants to use this field to contact customers regarding delivery.
- Analytics Service wants to receive the field for sales statistics.

The reviewer must separate several questions:

1. What is the **Category**? Is the content genuinely contact info or synthetic data?
2. What level should **Sensitivity** be per policy and context?
3. Which **Purpose** needs the field? Has that purpose been evaluated for appropriate processing conditions?
4. **Necessity:** does the reporting team need plaintext contact numbers?
5. **Handling:** how must read permissions, masking, sharing, retention, logs, and test be applied?

The outcome might be: approve category **PERSONAL_CONTACT** and appropriate protection tier, permit the delivery service to use it per task, and **deny** reporting from receiving plaintext. These are **related yet distinct decisions**.

### 1.2. Distinguishing activities

| Activity | Input | Primary output |
|---|---|---|
| **Data discovery** | Systems and assets | Catalog of discovered assets/fields |
| **Automated classification** | Content, schema, and rules/models | Predicted label, confidence, signals |
| **Manual classification** | Evidence and business understanding | Label established by accountable person |
| **Label review** | Current/proposed label, policy, evidence | Decision to approve, reject, request additions, or escalate |
| **Policy enforcement** | Approved label plus purpose, actor, context | Allow, deny, mask, reduce data, retain/delete |
| **Content QA** | Academic content or training materials | Content quality checks, distinct from data-label review |

A review conclusion **does not automatically prove access blocking is working**. Policies must be implemented and tested at points actually processing data.

## 2. Which attributes does label review inspect?

Do not create a form containing only **"Sensitive: Yes/No."** Risk and processing conditions are multi-dimensional.

| Attribute group | Question reviewer must answer | Example |
|---|---|---|
| **Data category** | What kind of content is it? | PERSONAL_LOCATION, AUTHENTICATION_SECRET |
| **Sensitivity/classification** | What is the impact if exposed, altered, or misused? | CONFIDENTIAL, HIGHLY_SENSITIVE |
| **Purpose** | Why is the data collected and used? | PHYSICAL_DELIVERY |
| **Necessity** | Is this field needed for the purpose and recipient? | REQUIRED, CONDITIONAL, NOT_NECESSARY |
| **Data source/lineage** | Where did data come from, how was it joined/transformed? | shipping_address → delivery_zone |
| **Recipient** | Who needs to read, view, export, or store it? | Assigned delivery partner |
| **Handling** | Is plaintext needed, or must it be masked/omitted? | MASK_BY_DEFAULT |
| **Retention/deletion** | Under what conditions must data still be kept? | RET_ORDER_ADDRESS_V1 |
| **Legal/contractual context** | Are there additional processing obligations or conditions? | LEGAL_REVIEW_REQUIRED |
| **Review evidence** | What evidence and which version? | sample_ref, schema_version |
| **Decision provenance** | Who proposed, who approved, and when effective? | reviewer_id, approved_at |

Every label must have a **definition in the taxonomy**; never invent a plausible-sounding category name and implicitly use it system-wide.

### 2.1. Category differs from sensitivity

A **shipping_address** field has category **PERSONAL_LOCATION**, whereas the classification tier must be assessed by context and consequences. A published warehouse address does not carry the same impact as the address of an individual needing protection.

Similarly, **AUTHENTICATION_SECRET** is a data category while HIGHLY_SENSITIVE is an illustrative protection tier; what is needed may be **never storing raw secrets in code or logs**, not merely raising the label.

### 2.2. Sensitivity differs from lawful basis

A data reviewer can determine sensitivity tier, yet that **does not itself establish a lawful basis** to collect, use, or share data. When facing unclear legal requirements, the proper state is **ESCALATE_TO_PRIVACY_LEGAL** or equivalent—never self-approve merely because the label is right.

### 2.3. Necessity is a purpose-based decision

A field may be needed for delivery yet unnecessary for reporting. Label **CONFIDENTIAL** does not mean every purpose may use the data once authenticated.

Review by relationship:

**field + purpose + operation + recipient + context + retention**.

## 3. Objects that can be reviewed

Review is not limited to table level. Common granularities:

| Object | Example | Risk when reviewing only at high level |
|---|---|---|
| **Database/dataset** | orders database | Fails to spot new sensitive columns |
| **Table/collection** | orders, support_tickets | Distinct fields treated identically |
| **Column/field** | customer_email, shipping_address | FREE_TEXT field holds unexpected content |
| **Record** | A ticket with special notes | Field-level label misses per-record values |
| **JSON nested path** | recipient.address.street | Misses nested object or array elements |
| **Event payload** | OrderCreated.v2 | New schema may carry extra PII to consumers |
| **File/object** | PDF, image, CSV, export | Scanner might fail to read full content |
| **Source code/config** | .yml, fixtures, notebook output | Secrets and real data may hide in history |
| **Derived dataset** | sales by region | Post-JOIN/aggregation risk differs from source |
| **Backup/log/test** | snapshot, trace, staging | Copies carry different labels or permissions from source |

The **decision unit** must be stated clearly. Approving a category for a field does not mean inspecting every value across millions of rows. Approving one sample file does not mean all files in a folder match.

### 3.1. Labels on free-text fields

A **support_note** field may contain:

- Harmless text: "Deliver after 6 PM."
- Additional phone numbers or addresses.
- Information about personal circumstances.
- Accidentally submitted credentials.
- Unpredictable user-entered content.

A reviewer seeing a few harmless samples **must not conclude the entire field is always non-sensitive**. A **FREE_TEXT/POTENTIALLY_SENSITIVE** label, collection limits, content checks, masking, and independent forwarding limits may be needed.

### 3.2. Labels for derived copies

Detailed addresses are transformed into zone codes, then aggregated into order counts by zone/week. Review must check:

1. Spatial and temporal granularity.
2. Do order_id or user_id remain for linking?
3. Are groups too small or rare?
4. Do recipients hold auxiliary data enabling re-identification?
5. Is there API/SQL permission to retrieve source addresses?
6. Is the analytics purpose assessed separately?

Do not auto-downgrade merely because the field was renamed to **region_code**.

## 4. When must label review be triggered?

A review workflow should support multiple triggers, not solely periodic checks.

| Trigger | Situation | Review purpose |
|---|---|---|
| **NEW_ASSET** | New table or file created | Identify owner, category, sensitivity, purpose |
| **NEW_FIELD** | Phone added to event | Prevent new field from auto-sharing |
| **AUTOMATED_FINDING** | Scanner detects PII/secret | Verify finding and handling direction |
| **LOW_CONFIDENCE** | Classifier lacks sufficient evidence | Avoid approving based on weak prediction |
| **CONFLICTING_LABELS** | Catalog A says PUBLIC, B says CONFIDENTIAL | Resolve conflict with traceability |
| **DOWNCLASSIFICATION** | Request to lower RESTRICTED to INTERNAL | Assess downgrade risk and export paths |
| **NEW_PURPOSE** | Use delivery data for AI analytics | Assess necessity and new processing conditions |
| **NEW_RECIPIENT** | Add contractor or partner | Review shared data scope |
| **SCHEMA_OR_LINEAGE_CHANGE** | JOIN additional table, add column to view | Assess derived set and label |
| **FALSE_NEGATIVE_FOUND** | Sensitive data was missed | Fix label; examine impact scope |
| **INCIDENT** | Export file, token, or log leaks PII | Prioritize limiting impact and review related data |
| **RETENTION_CHANGE** | Extend retention or end purpose | Reassess lifecycle and copies |
| **OWNER/POLICY_CHANGE** | Ownership transfer, taxonomy update | Verify continuing validity |
| **PERIODIC_REVIEW** | Risk-based review milestone reached | Catch stale labels |

A trigger may prompt a **narrow or broad review**. For example, renaming a field without changing meaning may need a mapping update; adding location history attributes to the same object usually needs deeper impact assessment.

## 5. Label review workflow from proposal to enforcement

~~~mermaid
flowchart TD
    A["Label proposed or detected"] --> B["Identify asset, field, schema, and owner"]
    B --> C["Check completeness: category, source, purpose, evidence"]
    C --> D{"Sufficient evidence?"}
    D -- "No" --> E["NEEDS_MORE_EVIDENCE; apply safe limits"]
    E --> C
    D -- "Yes" --> F["Reviewer analyzes context, risk, and necessity"]
    F --> G{"Label/proposal appropriate?"}
    G -- "No" --> H["REJECTED/CHANGE_REQUESTED + reason"]
    H --> B
    G -- "Unclear/high risk" --> I["ESCALATED: owner, security, privacy/legal"]
    I --> F
    G -- "Yes" --> J["APPROVED per scope and version"]
    J --> K["Update catalog, policies, and data paths"]
    K --> L["Test access, projection, masking, sharing, retention"]
    L --> M{"Enforcement passed?"}
    M -- "No" --> N["BLOCK_RELEASE / REMEDIATE"]
    N --> K
    M -- "Yes" --> O["ACTIVE + monitor + review triggers"]
    O --> P{"New changes/risks?"}
    P -- "Yes" --> B
    P -- "No" --> O
~~~

### Step 1 — Intake proposal

Records must include:

- Asset ID, field path, system, and version.
- Current label and proposed label.
- Trigger type and requesting person/application.
- Scope: field, table, file, event, derived dataset.
- Related purpose and recipients.
- Evidence references and scanner results if any.
- Preliminary priority, active processing systems, and change impact.

Avoid sending raw credentials, real personal info, or entire records into review tickets.

### Step 2 — Check completeness

If owner or critical evidence is missing, move to **NEEDS_MORE_EVIDENCE**. This is not **APPROVED_NEGATIVE**.

For unlabeled assets or unsupported formats, apply **safe default handling**: restrict new flows or require review before broad sharing, depending on policy and service criticality.

### Step 3 — Verify label against taxonomy

Reviewers rely on category definitions, sensitivity criteria, and counter-examples. If a field can hold multiple data categories, do not pick only the most convenient label and ignore the rest.

### Step 4 — Assess purpose and flows

Classifying **what the data is** is insufficient; one must understand:

- From where is data collected?
- Which business outcome does it serve?
- Who can read, update, export?
- Are there derived or combined datasets?
- At what granularity and duration is the field needed?
- What is the impact on affected individuals or systems if exposed/altered/misused?

### Step 5 — Authoritative decision

Possible conclusions include:

- **APPROVED_AS_PROPOSED:** accept exact label and scope.
- **APPROVED_WITH_CORRECTION:** adjust category/tier or limits before approval.
- **REJECTED:** unsuitable proposal; record reason.
- **NEEDS_MORE_EVIDENCE:** insufficient basis.
- **ESCALATED:** route to specialized authority.
- **RETIRED/SUPERSEDED:** old label or field unused; still check copies.

Use consistent status names within the organization's workflow; the labels above are examples.

### Step 6 — Enforce and verify

If a label changes to CONFIDENTIAL, the following layers may need syncing:

- Data catalog and schema mappings.
- API DTOs, field projections, and serializers.
- SQL/BI/service account privileges.
- Event contracts, topics/subscriptions, and ETL.
- Log redaction and observability.
- Recipients/partners and export permissions.
- Retention, deletion, and backup policies.
- Test data and derived copies.

Closing a review **does not mean closing all implementation actions**. Manage label decision state and control verification state separately.

## 6. Risk-based review: do not treat every request identically

Not every field needs cross-department meetings, yet certain changes must be prioritized and tightly controlled.

### 6.1. Review triage criteria

| Factor | Question | When to prioritize |
|---|---|---|
| **Impact** | Consequence if label is wrong? | Secrets, highly sensitive personal data, critical systems |
| **Exposure** | How many people/consumers can receive it? | Public exports, external sharing, bulk access |
| **Change direction** | Raising or lowering tier? | Downgrades or expanding permissions need thorough checks |
| **Confidence/evidence** | Is evidence sufficiently reliable? | New rules, low-confidence scanner, unscanned sources |
| **Scale** | How many records and copies? | Large sets, multi-year data |
| **Data subject context** | Are vulnerable subjects involved? | Locations or records needing special protection |
| **Reversibility** | Recoverable if mis-shared? | Public release, exposed secrets |
| **Dependency** | Are releases or partners waiting? | Needs early triage without skipping controls |
| **Drift/history** | Have FNs or stale labels occurred? | Must re-review entire related set |

Set processing targets by **risk tier**, avoiding arbitrary SLAs like "every label approved in one day" if that forces reviewers to approve without evidence.

### 6.2. Sample priority tier matrix

| Tier | Example | Handling |
|---|---|---|
| **CRITICAL** | Active credential in logs or request to make highly sensitive identity data public | Limit exposure immediately; escalation/incident as needed |
| **HIGH** | Lower sensitivity tier, add external recipient for personal data, complex data lineage | Owner + relevant specialist review before opening permissions |
| **MEDIUM** | New field for internal use, category has evidence yet needs verification | Domain reviewer; test before export |
| **LOW** | Metadata rename without meaning change or verified synthetic test asset | Simpler workflow, with checks and audit |

Tiers are **governance examples**, not legal criteria or mandatory thresholds. A proposal affecting small volume yet carrying massive consequences still warrants high priority.

## 7. Roles in Label review and separation of duties

| Role | Primary responsibilities |
|---|---|
| **Requester** | Describe reason for label change, purpose, evidence |
| **Data steward** | Check taxonomy, IDs, lineage, metadata completeness |
| **Domain reviewer** | Understand business content/meaning of field or file |
| **Data owner** | Accountable for data decisions within management scope |
| **Security reviewer** | Assess security impact, secrets, permissions, and controls |
| **Privacy/Legal/Compliance** | Review obligations, processing grounds, and privacy impact as needed |
| **System owner/Engineering** | Implement schemas, masking, access, ETL, and tests |
| **Audit/Assurance** | Independently inspect decisions and evidence by role |

**Permission to view labels does not mean permission to alter labels or grant data read access.** Separate:

- **Proposing** changes.
- **Approving** label decisions.
- **Executing** technical changes.
- **Verifying** effectiveness.

### 7.1. Avoid self-approval of high-risk proposals

If someone wanting to downgrade a label to export data also holds full authority to approve and edit policy, conflict-of-interest risk rises. Apply **separation of duties**, multi-party approval, or independent checks proportional to risk.

Not every minor change needs four signatures; approval layers should be **commensurate with impact and organizational reality**.

### 7.2. Access to evidence

Reviewers may need to inspect content, yet that does not mean downloading entire sensitive datasets. Instead:

1. Use data dictionaries, schemas, and lineage first.
2. View synthetic/redacted samples if sufficient.
3. Grant plaintext viewing only when necessary, with separate permissions and logging.
4. Avoid storing plaintext in comments, issues, emails, or review dashboards.
5. Delete or restrict samples per purpose and retention.

Review workflows must not turn into **a new personal data repository**.

## 8. Required evidence for label approval

Reviewers must answer **why** a label was chosen, rather than merely echoing scanner predictions.

### 8.1. Evidence types

| Evidence | Utility | Caveat |
|---|---|---|
| **Schema/data dictionary** | Understand field definition and origin | May be outdated |
| **Data owner statement** | Understand business and purpose | Must check reality when conflicts arise |
| **Scanner finding** | Detect suspicious structures/strings | Has false positives/negatives |
| **Controlled sample** | Inspect actual data shape | Minimize plaintext and viewer permissions |
| **API/event contract** | Know how data is being shared | Contracts may diverge from actual payloads |
| **Lineage** | Know source and transformations | Does not self-prove anonymization |
| **Risk/impact assessment** | Estimate impact if mishandled | Depends on assumptions and scope |
| **Policy/decision history** | Know why old label was chosen | May have expired |
| **Test evidence** | Prove controls are active | Must update when code/policy changes |

Reviewers should mark **confidence/uncertainty** of evidence where helpful, without turning confidence into a substitute for impact-based decisions.

### 8.2. "Sufficient evidence" principle

For **customer_email**, schema and redacted samples may suffice to confirm category. Downloading a table holding all user emails is unnecessary.

For a **notes** field, reviewers may need contextual evidence and data characteristics. One cannot assert the field is non-sensitive based on a single short example lacking personal info.

### 8.3. When evidence conflicts

Example:

- Old catalog: **INTERNAL**.
- Scanner: **PERSONAL_LOCATION**.
- Data owner: "Only zone codes."
- Controlled sample: some values contain detailed addresses.

Record **CONFLICT**, investigate why two data forms coexist, and evaluate splitting fields/schemas, relabeling, or moving sensitive data off the current sharing path.

Never let someone flip a label to PUBLIC just to clear an alert.

## 9. False positives, false negatives, and manual review

### 9.1. False positive

**FP** occurs when a detector flags a sensitive category, yet ground truth under established criteria **does not have it**.

For example, a scanner identifies **TEST_TOKEN_PLACEHOLDER** in sample docs as an active secret. The reviewer verifies the string is synthetic and grants no actual access.

Handling:

- Record decision and rationale **FALSE_POSITIVE_VERIFIED**.
- Do not store real secrets if verifying credentials.
- Evaluate narrow exceptions by rule, path, and duration.
- Avoid disabling detection across an entire repository or category.
- Keep regression tests so rules do not over-alert.

### 9.2. False negative

**FN** occurs when data truly belongs to a sensitive category yet automation predicts negative. Reviewers can uncover FNs via:

- Negative sampling checks.
- Schema/lineage reviews.
- Feedback from owners.
- Purpose/consumer change reviews.
- Data-exposure incidents or testing.

A common pitfall: review teams inspect only **positive alerts**. That reduces FP, yet **cannot measure FNs inside data the scanner missed**.

### 9.3. Distinguish FN from unscanned sources

If a scanner lacks image/PDF support or a connector has not run, the system **has no valid prediction yet**. Status should be **UNSCANNED/UNSUPPORTED/NEEDS_REVIEW**, never counted as true negative.

### 9.4. Confusion matrix for a category

| Actual / Predicted | Predicted sensitive | Predicted not-sensitive |
|---|---:|---:|
| Actual sensitive | TP | **FN** |
| Actual not-sensitive | **FP** | TN |

With appropriate ground truth:

\[
\text{Recall} = \frac{TP}{TP + FN}
\qquad
\text{FNR} = \frac{FN}{TP + FN}
\]

When **TP + FN = 0**, these rates are undefined for that sample. **Never report FNR=0** merely because the sample had no positives.

Manual review can contribute to ground truth, yet if reviewers are inconsistent, metrics lose reliability. Criteria, adjudication, and review quality checks are required.

## 10. Designing review queues and priority triage

### 10.1. What should a review item contain?

~~~yaml
review_id: LREV_EXAMPLE_008
asset_id: commerce.orders
field_path: recipient.address.street
schema_version: "v3"
trigger: CONFLICTING_LABELS
current_label:
  data_category: UNKNOWN
  sensitivity: INTERNAL
proposed_label:
  data_category: PERSONAL_LOCATION
  sensitivity: CONFIDENTIAL
evidence_references:
  - SCAN_FINDING_EXAMPLE_21
  - DATA_DICTIONARY_EXAMPLE_07
purpose_ids:
  - PHYSICAL_DELIVERY
recipient_scope:
  - assigned_delivery_partner
risk_tier: HIGH
decision_state: NEEDS_REVIEW
owner: order_data_owner
reviewer_group: privacy_data_stewards
policy_version: "1.0"
raw_personal_value_in_ticket: false
~~~

This is **illustrative** metadata, not a mandatory schema. References are meaningful only when pointing to real, access-restricted evidence.

### 10.2. Preventing backlogs from eroding safety

A workflow focused solely on closed ticket counts pressures reviewers into rubber-stamping. Instead:

- Prioritize items by impact tier and sharing paths.
- Batch genuinely identical items per evidenced policy.
- Maintain a canonical decision source to avoid redundant reviews.
- Auto-validate metadata completeness before entering the queue.
- Keep unapproved items in a safe state.
- Provide escalation for stale or ownerless items.
- Audit sample quality of approved decisions.

**Never** auto-flip unreviewed labels to APPROVED merely because a processing SLA expired.

## 11. Review rules when downclassification is proposed

**Downclassification** is changing from a stricter protection tier to a lower one, or changing labels in ways that broaden potential recipients.

### 11.1. Why is it especially risky?

Suppose delivery addresses are labeled **CONFIDENTIAL**. A team wants to switch to **INTERNAL** so BI reads them easily.

Even if changing the label does not edit data, the policy engine may:

- Allow more roles to read plaintext.
- Disable dashboard masking.
- Permit bulk record exports.
- Send the field to new consumers.
- Skip required retention or review constraints.

**Classification tiers must not be lowered solely to avoid fixing reporting architecture.** If BI only needs districts, the solution may be creating **delivery_zone** or an aggregate dataset, keeping source addresses protected.

### 11.2. Downclassification checklist

1. Did content and data category **genuinely** change, or only the name?
2. Is there a verified transformation reducing identifiability?
3. Are source labels and lineage trustworthy?
4. Do any combined datasets or copies retain sensitive info?
5. Does the lower tier match taxonomy and impact criteria?
6. Who gains new permissions after the change?
7. Are there restricting processing/contractual conditions?
8. Did appropriate owner and reviewer approve?
9. Were APIs, SQL, BI, logs, exports, and retention retested?
10. If wrong, how can permissions be revoked and copies handled?

### 11.3. Cases eligible for tier reduction after review

For example, **daily_order_count** is total orders across a sufficiently large group, omitting order_id, customer_id, and plaintext addresses. After examining combinability, small groups, and business info, the owner can approve an appropriate tier for the derived set.

This is a **decision for the derived dataset**; never auto-downgrade **shipping_address** at the source.

## 12. Reviewing conflicting and missing labels

### 12.1. Common conflict types

| Conflict | Example | Review direction |
|---|---|---|
| **Cross-system** | Data catalog says CONFIDENTIAL, OpenAPI extension says PUBLIC | Establish source of truth and fix mapping |
| **Scanner vs. owner** | Scanner finds addresses; owner says only zone codes | Check samples/source and mixed-data likelihood |
| **Schema vs. content** | "comment" field contains health info | Tighten protection/reduce input if needed |
| **Source vs. derivative** | Post-JOIN dataset labeled INTERNAL yet source has PII | Assess risk and lineage of output |
| **Label vs. policy** | Label CONFIDENTIAL yet export is open-to-all | Fix enforcement, not just metadata |
| **Old vs. new decision** | Old APPROVED label; sharing needs changed | Reassess with new version |
| **Missing label** | New field in event | NEEDS_REVIEW; never default to PUBLIC |

### 12.2. Auditable conflict resolution

- Scope exact **asset/field/version**.
- Snapshot metadata state **without plaintext**.
- Identify reference sources and owners.
- Apply temporary safe handling per policy.
- Assess true field semantics and purposes.
- Record conclusion, change decision, approver.
- Sync catalogs/contracts and verify data paths.
- Track copies/consumers affected prior to the change.

**Do not use "last write wins"** to choose labels for sensitive data. The pipeline updating metadata last does not necessarily understand context best.

## 13. Lineage-based review and label propagation

Suppose the flow is:

~~~mermaid
flowchart LR
    A["Checkout: shipping_address"] --> B[("Orders DB")]
    B --> C["Geocoding/zone derivation"]
    C --> D[("analytics.delivery_zone")]
    D --> E["Weekly aggregation"]
    E --> F[("BI report")]
    B --> G["Order event projection"]
    G --> H["Assigned delivery partner"]
    B --> I["Redacted log / trace"]
    B --> J[("Backup + restore controls")]
~~~

Checkpoints reviewers must confirm:

1. Source **shipping_address** label rests on content and delivery purpose.
2. Does **delivery_zone** still link order_id or was it separated/de-identified?
3. Can small-group reports expose individual transactions?
4. Does the partner receive only addresses of assigned orders or full history?
5. Are logs genuinely free of addresses?
6. Do backups apply source protection and handle post-restore deletion decisions?

### 13.1. Do not propagate labels mechanically

| Transformation | Sound review approach |
|---|---|
| **Rename/raw copy** | Retain source protection requirements; inspect new purpose/recipients |
| **JOIN** | Assess increased linkability |
| **Partial masking** | Inspect remaining exposure and where plaintext read rights reside |
| **Hash/tokenization** | Inspect lookup capability/mapping tables |
| **Aggregation** | Assess small groups and auxiliary data |
| **Anonymization claim** | Requires context-appropriate identifiability evidence |
| **AI feature/embedding** | Inspect inference/re-identification and new usage |
| **Omit field** | Check whether proxy fields remain to infer information |

A derived dataset may be classified differently from its source after review, yet reviewers should not declare it "anonymized" merely from an algorithm name or dropping one identifier.

## 14. From label review decisions to policy enforcement

Approved labels are **one input** to the policy engine. Proper protection also requires purpose, actor, record scope, and operation.

### 14.1. Post-review usage matrix

| Consumer | Field | Purpose | Illustrative conclusion |
|---|---|---|---|
| Order Notification | customer_email | ORDER_NOTIFICATION | Use only when notification channel requires |
| Assigned Delivery Partner | shipping_address | PHYSICAL_DELIVERY | Plaintext of assigned order when needed |
| Operations BI | shipping_address | OPERATIONS_REPORT | Do not export plaintext; use reviewed derived zone |
| Support Agent | support_note | ASSIGNED_SUPPORT_CASE | Per-ticket permissions, free-text controls |
| Log pipeline | request_body | DIAGNOSTICS | Do not log plaintext by default |
| Unapproved external vendor | customer_contact | UNSPECIFIED | Deny |
| Test Environment | customer_contact | TEST_AUTOMATION | Synthetic data per policy |

Reviewers must define **handling obligations/decisions**, rather than writing "CONFIDENTIAL" and assuming every service may read it.

### 14.2. Pseudocode gating sharing

~~~text
function authorizeExport(asset, field, actor, recipient, purpose, context):
    label = catalog.resolveReviewedLabel(asset, field, context.schemaVersion)
    decision = purposeRegistry.lookup(purpose)

    if label is missing or label.reviewState != APPROVED:
        return DENY_AND_REVIEW

    if decision is missing or decision.state != APPROVED:
        return DENY_AND_REVIEW

    if not actor.isAuthenticated:
        return DENY

    if not actor.canUse(field, purpose, context.recordScope):
        return DENY

    if not recipient.isApprovedFor(field, purpose, context):
        return DENY

    if not policy.permitsExport(label, recipient, context):
        return DENY

    return ALLOW_WITH_APPROVED_FIELD_PROJECTION_AND_AUDIT
~~~

This is pseudocode, not a ready-to-use library. Values for purpose, assignments, review status, and recipients must come from **authenticated/approved sources**, never trusting client-sent strings.

### 14.3. Policy may require enforcement at multiple points

- Form/API: **never request or accept surplus fields**.
- Service DTO: return only needed fields.
- Database: view/column/row privileges where technology permits.
- Events: contracts and per-consumer allowlists.
- BI/ETL: process only suitable derived data.
- Logs: allowlists and redaction.
- Test: synthetic data and exception controls.
- Backups: source protection, restore permissions, retention, and proper deletion.

**Data owner approving a label does not mean these technical layers auto-sync.** Workflows should maintain a distinct **ENFORCEMENT_PENDING/VERIFIED** state.

## 15. Label review decision metadata

A review record needs enough detail so months later anyone can understand **why the label was chosen**.

~~~yaml
review_id: LABEL_REVIEW_DEMO_2026_008
asset_id: support.ticket
field_path: message
schema_version: "v4"
trigger: AUTOMATED_FINDING
requested_change:
  previous:
    data_category: FREE_TEXT
    sensitivity: INTERNAL
  proposed:
    data_category:
      - FREE_TEXT
      - POTENTIALLY_PERSONAL
    sensitivity: CONFIDENTIAL
evidence:
  - type: SCANNER_RESULT
    reference_id: SCAN_DEMO_010
  - type: OWNER_CONTEXT
    reference_id: OWNER_CONTEXT_DEMO_002
  - type: CONTROLLED_REVIEW
    reference_id: EVIDENCE_DEMO_003
decision:
  state: APPROVED_WITH_CORRECTION
  approved_data_category:
    - FREE_TEXT
    - POTENTIALLY_PERSONAL
  approved_sensitivity: CONFIDENTIAL
  reviewer_id: authorized_data_reviewer
  decision_owner_id: support_data_owner
  rationale_code: UNPREDICTABLE_FREE_TEXT_CONTENT
  policy_version: "1.0"
controls:
  purpose_scope:
    - ASSIGNED_SUPPORT_CASE
  default_visibility: RESTRICTED_VIEW
  external_export: DENY_UNLESS_SEPARATELY_REVIEWED
  log_raw_value: false
  retention_policy_id: RET_SUPPORT_MESSAGE_V1
enforcement:
  status: PENDING_VALIDATION
  test_evidence_reference: null
review_triggers:
  - NEW_RECIPIENT
  - NEW_PURPOSE
  - SCHEMA_CHANGE
  - FALSE_NEGATIVE_FOUND
  - RETENTION_CHANGE
raw_personal_data_in_review_ticket: false
~~~

This is a **hypothetical record**, not an approved decision in a live system. Evidence IDs must point to verification documents, not places holding credentials or personal data with broadened access.

### 15.1. Distinguish two statuses

- **Label decision state:** whether the reviewer confirmed category/sensitivity/rules.
- **Control implementation state:** whether technical controls updated and passed testing.

Never equate metadata **APPROVED** with **DEPLOYED_AND_VERIFIED**.

### 15.2. What should the audit trail store?

- Review ID, asset/field/schema version.
- Requester and approver.
- Old and new label values.
- Rationale, evidence references, and conditions.
- Affected scope/recipients.
- Effective date, superseded decisions.
- Deployment and test results.
- Exceptions, expirations, and accountable owners.

Audit trails **need not store source plaintext** merely to record a review decision.

## 16. Reviewer quality and disagreements

Humans understand business context yet can still err, lack info, or face schedule pressure.

### 16.1. Sources of manual errors

- Taxonomy has overlapping definitions.
- Approvers do not know where data is actually used.
- Samples are too small or cherry-picked from easy records.
- Reviewers miss combined or inferred data.
- Release pressure leads to rubber-stamping.
- Unclear authority: who can approve downgrades?
- Missing policy version or reviewers viewing stale decisions.
- System allows picking only one label for multi-category fields.
- Reviewers shown model outputs too early suffer **automation bias**.

### 16.2. Adjudication

When two reviewers disagree:

1. Record both assessments and rationales; never edit silently.
2. Check category definitions and counter-examples.
3. View additional minimized evidence as needed.
4. Route to data owner or independent reviewer.
5. If the issue involves legal conditions, escalate to the right expertise.
6. Update guidelines or taxonomy so future cases stay consistent.
7. Save final decision, applicable scope, and effective date.

Do not treat **majority vote** as the sole rule for high-risk cases if participants lack authority or necessary data.

### 16.3. Measuring consistency

Useful approaches:

- Inter-reviewer agreement rate on sample sets.
- Rate of items needing adjudication.
- Sample audits of approved decisions.
- Rate of decisions reversed after quality review.
- Rate of FNs found when inspecting negative labels.
- Frequency of taxonomy edits needed to reduce ambiguity.

**High agreement does not guarantee accurate labels** if all reviewers misunderstand criteria. Trusted ground truth, risk evaluation, and reality checks are required.

## 17. Sampling, re-review, and quality audits

### 17.1. Do not review only scanner alerts

Reviewing only fields flagged positive reduces false positives, yet **leaves unknown how much sensitive data hides in predicted negatives**.

Maintain an appropriate **negative sampling** program:

- Sample from fields/files predicted non-sensitive.
- Stratify by source, file type, environment, potential sensitivity.
- Oversample free text, logs, new data, and formats scanners handle poorly.
- Reviewers inspect under the same taxonomy and store ground truth.
- Report metrics alongside sampling limits and coverage.

Do not use FN rates found in high-risk-targeted samples to directly claim enterprise-wide FNR if sampling is unrepresentative.

### 17.2. Time- and change-based re-review

A label right today can become wrong when:

- New fields are added to JSON.
- Tickets start containing different info.
- Data is JOINed with another system.
- Partners or API consumers are added.
- Fields are used for AI training.
- Data owner changes or policies update.
- Source data changes granularity.
- New copies/warehouses are added.
- Incidents or FN reports occur.

Do not pick one fixed cycle for every asset. Cycles and triggers should reflect **risk, change frequency, recipient scope, and applicable requirements**.

### 17.3. Criteria to close a review cycle

A review cycle should be reported complete only with:

- Clear asset list and coverage percentage.
- Unapproved or unreadable items **listed separately**.
- Stable ground truth/criteria in evaluation scope.
- Decisions backed by owners and evidence.
- Major policy changes tested.
- Open items and residual risks assigned to accountable owners.

High counts of APPROVED items alone do not prove the system is protected.

## 18. Impact of Label review on data minimization

### 18.1. Correct labeling does not legitimize over-collection

Suppose **date_of_birth** is accurately classified as personal data. If the feature only needs to verify a user meets an age threshold, the reviewer must still ask whether an **age-threshold flag** can substitute for storing full birthdates.

Review outcomes can include:

- Confirm data category and sensitivity tier.
- Mark date of birth **NOT_NECESSARY** for that specific flow.
- Propose modifying API/form to stop collecting it.
- Propose retention/deletion for already-collected unneeded data.

**Minimization is a decision about processing necessity**, not merely a technique to mask data after keeping it.

### 18.2. Review by recipient

| Recipient | Purpose | Potentially needed data | Handling direction |
|---|---|---|---|
| Order Service | Process orders | Order ID, status, related data | Scope to business function |
| Delivery Partner | Deliver exact order | Address and conditional contact channel | Assigned orders only |
| Payment Adapter | Reconcile payments | Suitable transaction reference | Support notes unnecessary |
| BI Reporting | Operational summary | Metrics, groups/areas | No plaintext contact exports |
| Support Service | Resolve tickets | Ticket-related fields | Per-case permissions, masking |
| Observability | Diagnose errors | Technical metadata | Do not log unneeded request bodies |
| Testing | Functional tests | Fake data with edge cases | Synthetic first; reviewed exceptions |

Reviewers can determine **a field is needed for recipient A yet unnecessary for recipient B**, regardless of identical sensitivity.

### 18.3. Is masking enough?

If BI does not need emails, **omit emails** from the pipeline. Masking helps when recipients need part of a value for confirmation or reconciliation, yet should not justify piping unneeded fields across multiple data stores.

## 19. Retention, deletion, backups, and test data in Label review

### 19.1. Purpose-based retention

A field may be needed for an active transaction yet unnecessary once purpose ends. Reviews should record:

- Active purpose.
- Clock-start milestone for retention.
- Corresponding retain/restrict/delete policy.
- Justified exceptions (if any), owner, and deadline.
- Affected systems and copies.
- Deletion job evidence or non-processing status.

**Never assign every field the same retention day count.** Duration depends on purpose, data category, and applicable obligations.

### 19.2. When review shifts a label from low to high sensitivity

For example, a dataset treated as INTERNAL is found to contain exact addresses:

1. Fix label and policy.
2. Check who read/exported under the old label.
3. Inspect copies in BI, logs, exports, caches, and partners.
4. Determine new retention and permissions to enforce.
5. If misuse or leakage occurred, route to incident handling and related obligations.
6. Check test/backup data.
7. Record residual risk and remediation evidence.

Never update only the catalog and assume old copies relabeled themselves.

### 19.3. Backups and restores

Field-level labels may not be stored directly in every snapshot. Required actions:

- Protect copies commensurate with source content sensitivity.
- Control restore permissions and recovery destinations.
- Re-apply current policies upon system recovery.
- Reconcile deletion/restriction decisions made since snapshot creation.
- Do not assume deleting from primary DB immediately deletes all backups.

### 19.4. Non-production and test data

Reviews should prioritize **synthetic data** for testing. If test fixtures contain real data, proper remediation may be **replacing data, handling copies, and checking commit history** rather than merely raising the fixture label to CONFIDENTIAL.

## 20. End-to-end example: reviewing Order Service labels

Suppose an e-commerce platform has these fields:

| Field | Current label | New proposal | Issues reviewer must resolve |
|---|---|---|---|
| order_id | INTERNAL | INTERNAL | Can it open profiles? |
| customer_email | INTERNAL | PERSONAL_CONTACT/CONFIDENTIAL | Purpose, permissions, masking |
| shipping_address | CONFIDENTIAL | CONFIDENTIAL | Which recipients and retention? |
| payment_reference | INTERNAL | FINANCIAL_TRANSACTION | Can it retrieve or manipulate transactions? |
| support_note | INTERNAL | FREE_TEXT/POTENTIALLY_SENSITIVE | Unpredictable content |
| delivery_zone | Inherited CONFIDENTIAL | INTERNAL post-review | Re-identifiable when combined? |
| auth_token_in_log | INTERNAL | AUTHENTICATION_SECRET/HIGHLY_SENSITIVE | Must strip from logs and revoke if active |
| weekly_order_count | Inherited CONFIDENTIAL | Assess new tier | Small groups, business secrets |

### 20.1. customer_email field

- **Review:** verify PERSONAL_CONTACT category.
- **Necessity:** only purposes requiring email channel.
- **Enforcement:** notification service gets task-scoped access; BI gets no raw emails.
- **Test:** reporting APIs and events contain no emails.
- **Retention:** per purpose/applicable conditions, not merely CONFIDENTIAL tier.

### 20.2. support_note field

- **Review:** flag free text potentially holding sensitive info.
- **Design:** constrain input, support redaction, isolate content from events and logs.
- **Access:** assigned ticket handlers only.
- **Sampling:** negative-sample to spot unexpected addresses or info.
- **Retention:** policy for tickets and related derivatives.

### 20.3. delivery_zone set

- **Review:** derived from detailed addresses.
- **Questions:** does order_id remain; are zones too small; does BI hold auxiliary data?
- **Decision:** downgrade only with evidence for derived set and recipient scope.
- **Enforcement:** keep BI separated from tables storing raw addresses.

### 20.4. Tokens in logs

- **Review:** do not merely mark HIGHLY_SENSITIVE.
- **Immediate response:** check whether credentials are active and revoke/rotate appropriately; stop further plaintext logging.
- **Scope:** check where logs copied, who has access, and retention period.
- **Closure:** evidence no new secret copies are created; permissions and retention handled.

This is a hypothetical scenario, not an assertion that all systems always use these exact illustrative tiers.

## 21. Testing Label review and decision-driven controls

### 21.1. Test never auto-approving unverified labels

~~~text
GIVEN a newly discovered field has review_state = NEEDS_REVIEW
WHEN an external consumer requests it
THEN export is denied or routed through approved review workflow
AND the field is not automatically classified PUBLIC
~~~

### 21.2. Test proposers cannot self-downgrade

~~~text
GIVEN actor A proposes to downgrade shipping_address
AND policy requires independent approval for this risk tier
WHEN actor A attempts to approve the same change
THEN approval is blocked
AND an auditable decision event is recorded
~~~

### 21.3. Test new labels are enforced

~~~text
GIVEN customer_email is reviewed as PERSONAL_CONTACT / CONFIDENTIAL
WHEN reporting_service requests an order report
THEN raw customer_email is omitted
AND the response contains only fields approved for OPERATIONS_REPORTING
~~~

### 21.4. Test per-record permissions

~~~text
GIVEN delivery_partner is assigned to order_A only
WHEN it reads shipping_address of order_B
THEN access is denied
AND a safe audit event records the attempt
~~~

### 21.5. Test logs and unscanned sources

~~~text
GIVEN controlled fake sensitive markers are included in a test request
WHEN normal and exception paths execute
THEN no raw marker appears in approved log sinks

GIVEN an image file cannot be inspected by the current detector
WHEN catalog state is resolved
THEN coverage_state = UNSCANNED_OR_UNSUPPORTED
AND review_state is not APPROVED_PUBLIC
~~~

### 21.6. Test lineage and retention changes

~~~text
GIVEN analytics introduces a new JOIN with personal data
WHEN the derived dataset is prepared for sharing
THEN classification and recipient review must run
AND external export remains blocked until the applicable decision is approved

GIVEN a reviewed field's purpose has ended
WHEN lifecycle processing runs
THEN cleanup follows the effective retention policy
AND copy and restore handling are checked against the deletion decision
~~~

These tests express **requirements**, not proof a live system already satisfies them. Run tests and retain evidence from real configs/data paths, using synthetic data rather than live secrets or real customer info.

## 22. Metrics for monitoring Label review quality

| Metric | Interpretation |
|---|---|
| **Review coverage** | Percentage of in-scope assets/fields with clear status and owner |
| **Pending high-risk reviews** | High-risk items lacking conclusions |
| **Time to decision by tier** | Ability to resolve without leaving risk backlogs |
| **Reversal rate** | Rate of decisions changed after finding errors |
| **Reviewer disagreement** | Clarity of taxonomy and guidelines |
| **FN found in negative sampling** | Sensitive data missed within inspected sets |
| **FP exception rate** | Volume of false alerts/exceptions; check for overly broad exceptions |
| **Downclassification count** | Downgrade decisions, especially when widening sharing |
| **Policy deployment lag** | Gap between label approval and enforcement |
| **Enforcement test pass rate** | Percentage of controls passing tests per defined sample |
| **Unknown/unsupported asset count** | Areas lacking sufficient evidence to approve |
| **Missing lineage/recipient** | Assets missing path or recipient info |
| **Retention/deletion exceptions** | Overdue data or unhandled copies |
| **Re-review trigger response** | Responsiveness when schema/purpose/recipients change |

Metrics need **numerators, denominators, sampling methods, and scope**. High APPROVED counts do not guarantee low FN if reviewers inspect only positive alerts and skip unscanned assets.

### 22.1. Do not optimize a single metric

For instance, cutting review turnaround by auto-APPROVING everything below some confidence threshold can **boost speed while wrecking quality**. Track label quality, open backlogs, deployment evidence, and residual risk together.

### 22.2. Effective review reduces real risk

Positive signs:

- Fewer raw PII/secrets leaking into logs, test, and events.
- New fields do not auto-export to unapproved consumers.
- Derived datasets carry appropriate lineage and decisions.
- High-risk review backlogs are handled accountably.
- Downgrades are verified by impact and identifiability.
- Retention/deletion and copies are handled per policy.

## 23. Common mistakes

| Mistake | Consequence | Handling |
|---|---|---|
| "Label review = click Approve" | Missing evidence, wrong category or purpose | Review by taxonomy, risk, and context |
| Inspect only scanner-flagged sensitive labels | Misses false negatives | Negative sampling and coverage reviews |
| Treat no sensitive data found as PUBLIC | Unscanned sources broadly exported | NEEDS_REVIEW/UNSCANNED and safe defaults |
| Rely solely on field names | Misses mixed data in FREE_TEXT | Inspect samples, schema, owner, and lineage |
| Merge category, classification, and purpose | Cannot protect and use per purpose | Separate attributes and rules |
| Proposer self-approves downgrade | Conflict of interest | Risk-based independent approval |
| Table-level label makes all fields identical | Over-sharing/over-restriction | Field-level review and projection |
| Lower label after hashing/masking | Linkage or decryption still possible | Review derived data |
| Pick newest label on conflict | Latest update can be wrong | Conflict workflow, source of truth |
| Approve metadata without updating policy | Data still exported or logged wrongly | Enforce and test post-review |
| Store raw PII in review tickets | Creates new sensitive copy | Evidence refs, redaction, view limits |
| Upgrade secret label while leaving it in code/logs | Credentials remain usable | Remove secret, revoke/rotate, and scan copies |
| Review without versioning | Unknown which decision is effective | Policy/version and audit trail |
| Skip re-review when adding consumers | Right label yet wrong sharing path | Purpose/recipient/schema triggers |
| Watch only closed-ticket dashboards | Hides FN and enforcement gaps | Track coverage, review quality, and tests |
| Assign retention ID and assume deleted | Data stays in caches, BI, backups | Lifecycle jobs, evidence, restore controls |
| Let reviewers download entire customer store | Raises leak risk during review | Minimal samples, permissions, redaction |
| Downgrade to fix BI difficulties | Expands plaintext access | Use derived aggregates or views |
| Fail to separate decision from deployment | APPROVED yet controls idle | Two states and technical acceptance |

## 24. Hands-on exercise: reviewing labels before sharing data

**Scenario:** An order service team adds two fields **recipient_phone** and **delivery_comment** to the OrderCreated JSON. The scanner flags phone, yet leaves comment unflagged. The old data catalog marks the event INTERNAL and a shipping partner wants the full event. Reporting wants the event to analyze delivery volumes by region.

Hypothetical facts:

- **recipient_phone** may be needed when the partner delivering that order needs contact.
- **delivery_comment** is free text, potentially holding address instructions and unexpected data.
- BI needs order counts by region/week.
- Test environments and logs consume event data.
- Project team wants quick approval to release.

### 24.1. Requirements

1. Identify data categories and sensitivity tiers needing review for both fields.
2. Distinguish **sensitive detected**, **not detected**, and **unscanned**.
3. List required evidence before the owner decides.
4. Build a purpose/necessity matrix for the shipping partner and BI.
5. Propose a review workflow with states, proposer, reviewer, and approver.
6. Explain why **delivery_comment** cannot be assumed INTERNAL merely because the scanner stayed silent.
7. Design per-consumer payloads with field allowlists.
8. Propose tests for per-order permissions and logs excluding unnecessary data.
9. If comment already went to multiple consumers, state how to handle copies/lineage and retention.
10. Define criteria allowing the release to proceed.

### 24.2. Reference solution guide

| Field | Likely needed categories | Review |
|---|---|---|
| recipient_phone | PERSONAL_CONTACT | Verify necessity for assigned order delivery, assignment-scoped permissions, retention |
| delivery_comment | FREE_TEXT/POTENTIALLY_SENSITIVE | Limit collection, inspect content/conditions, distrust negative scan |
| delivery_zone (if created) | DERIVED_LOCATION | Assess linkability, small groups, and sharing |
| weekly_delivery_count | AGGREGATED_METRIC | Review output dataset; avoid plaintext beyond need |

**Delivery partner:** receives only **assigned orders**, order ID, delivery location, and contact channel when needed. Never auto-send full events or historical data.

**BI:** receives aggregated **region, week, and metrics**, needing neither phone numbers nor plaintext delivery notes.

**Workflow:** NEW → NEEDS_REVIEW → (NEEDS_MORE_EVIDENCE / ESCALATED) → APPROVED → ENFORCEMENT_PENDING → VERIFIED. Exact states may vary by system yet must distinguish **decision** from **implementation**.

**If comment already spread:** inventory consumers, event archives, queues, logs, BI, test, backups, and recipients; review permissions, purpose, copies, and policy-based retention/deletion; fix contracts and assess relevant impact.

### 24.3. Sample tests

~~~text
GIVEN OrderCreated v2 contains recipient_phone and delivery_comment
WHEN event is published for operations_analytics
THEN payload does not contain raw recipient_phone or delivery_comment

GIVEN delivery_partner is assigned to order_A only
WHEN partner asks for recipient_phone of order_B
THEN access is denied and a safe audit event is recorded

GIVEN delivery_comment has review_state = NEEDS_REVIEW
WHEN a new external consumer requests it
THEN the request is denied or routed to an approved review process
AND the field is not treated as PUBLIC
~~~

**Release conditions:** fields handled per purpose, consumer-scoped contracts updated and tested; labels still needing review never auto-exported; surplus data in logs/test addressed; remaining risks have explicit owners and decisions.

## 25. Label review deployment checklist

- [ ] Clear taxonomy exists for category, sensitivity, purpose, necessity, and retention.
- [ ] Assets/fields have IDs, owners, schema versions, and source/lineage.
- [ ] Predicted labels are separated from reviewer/owner-approved labels.
- [ ] Unscanned or unsupported assets carry distinct statuses, never treated as verified negatives.
- [ ] Triggers exist for new fields, schema/purpose/recipient changes, drift, and incidents.
- [ ] Review items store rationale, minimal evidence, reviewer, approver, version, and timestamps.
- [ ] Appropriate risk tiering and escalation exist.
- [ ] Downgrades/permission expansions receive independent checks per policy.
- [ ] Conflicting labels are resolved with audits, never last-write-wins.
- [ ] Negative sampling, adjudication, and reviewer quality checks exist.
- [ ] Reviews do not leak secrets or personal data in tickets, logs, and inspection samples.
- [ ] Purpose/necessity assessed per field, operation, recipient, and context.
- [ ] Data minimization prioritizes omitting unneeded fields before masking.
- [ ] Approved labels connect to API, SQL, event, ETL, BI, logging, and export policies.
- [ ] Per-record and assignment permissions checked beyond field-level labels.
- [ ] Derived data after JOIN/masking/aggregation receives separate review.
- [ ] Retention and deletion tracked at sources, caches, queues, exports, logs, backups, test, and partners.
- [ ] Label decision and control deployment have separate acceptance statuses.
- [ ] Policy tests, regressions, and evidence exist for critical data flows.
- [ ] Review outcomes include due dates/triggers and auditable change records.

**Takeaway:** **Label review** is the **accountable verification** step in manual classification: applying taxonomy, evidence, business knowledge, and impact assessment to make label decisions. An effective review does not stop at **APPROVED**; it must drive **collection and sharing limits, authorization, masking, retention, deletion, and testing** along actual data paths. For missing, conflicting, or low-trust labels, maintain proper state management and safe defaults until a justified decision is made.
