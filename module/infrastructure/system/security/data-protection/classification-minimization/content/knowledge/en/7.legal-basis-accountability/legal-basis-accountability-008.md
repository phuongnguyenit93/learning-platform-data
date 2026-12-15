# Privacy owner review

## Learning objectives

After this lesson, learners can:

- Explain what a **privacy owner review** is, why an accountable reviewer of data processing is needed, and distinguish privacy owner from business owner, security owner, legal department, DPO, and data processors.
- Identify changes that must trigger review: new collection, purpose change, external sharing, higher sensitivity, AI/processor integration, and changes to retention, logs, or test environments.
- Build a review submission record containing **purpose, basis permitting processing, data types, labels, sources, recipients, access permissions, minimum scope, retention, and deletion**.
- Implement a workflow for conditional decisions, evidence, and escalation when risk is high or information is missing.
- Connect review outcomes to enforceable policies across APIs, data flows, logs, backups, derived data, and testing activities.

This lesson belongs to the **Legal Basis and Accountability** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing **data classification and minimization** policies across the full lifecycle: inventory, labeling, purpose definition, sharing limits, masking, retention, deletion, and protecting logs, copies, and test data. Privacy owner review is the checkpoint ensuring those policies are accountably examined before deployment or change.

## 1. What is a privacy owner review?

A **privacy owner review** is an evaluation with a clearly designated owner aimed at confirming that a data processing activity has a **defined purpose**, appropriate data scope, processing bases/conditions assessed under applicable regulations, controlled party permissions, and safeguards that can be enforced and verified.

**Privacy owner** is a governance role assigned by an organization to coordinate or take responsibility for privacy assessments within a scope. This title is an internal operating model; **it does not automatically equate to a Data Protection Officer (DPO)**, a statutorily mandated officer, the entity deciding processing purposes, or someone with unilateral authority to approve every activity.

A privacy owner review does not merely ask: "Is there a consent checkbox?" or "Is the data encrypted?". The workflow must assess holistically:

1. **Why process:** is the business purpose sufficiently specific, permitted, and appropriately explained?
2. **What is processed:** are the fields, records, files, sources, and derived data genuinely necessary?
3. **Who participates:** who decides purposes, who processes, who receives, which groups access, and who are the subprocessors?
4. **How it is processed:** how are collection, enrichment, querying, sharing, exporting, AI use, logging, and testing conducted?
5. **For how long:** what are retention, termination events, deletion/return mechanisms, and exceptions?
6. **Who confirms and with what evidence:** decision, conditions, properly authorized approver, validity window, and monitoring plan.

### Short example

A product team wants to add automatic ticket summarization using an AI service. Tickets may contain ID numbers, attachments, and sensitive exchanges. Review must ask: is the purpose solely to help staff read faster or also to train models? Must the whole ticket be sent? Does the provider retain prompts/responses? Who may read summaries? How are logs, caches, and retention handled? Are additional impact assessments or legal opinions needed?

Confirming only that "the AI service uses TLS" provides **insufficient grounds** for a decision. TLS protects transport, yet does not prove valid purpose, minimal data, recipient roles, or deletion capability.

## 2. Distinguishing responsibilities across roles

| Role | Responsibility in a privacy review | Do not assume by default |
| --- | --- | --- |
| **Business/process owner** | Describes need, purpose, required data, expected output, and business impact; accountable for staying within purpose | "Having a business need" suffices to use any available data |
| **Privacy owner / data governance** | Coordinates and records assessments; checks inventory, purpose, data categories, individual rights, sharing flows, retention; escalates when needed | This person alone replaces all legal or technical reviews |
| **Legal/compliance** | Assesses applicable rules, processing conditions/bases, notice duties, data subject rights, contracts, transfers | Every activity needs only one generic contract template |
| **Security/technical owner** | Verifies authorization, encryption, masking, logging, backups, isolation, data flows, and enforceability | Encryption or security testing alone authorizes a new purpose |
| **Data/system owner** | Confirms data categories, labels, provenance, recipients, copy flows, and enforces retention/deletion | Technical owners can unilaterally change purposes or lower labels |
| **DPO or equivalent independent function (if applicable)** | Advises, monitors, or performs duties per applicable law and established structure | Always decides purposes or must sign off on every change |
| **Processor / vendor owner** | Supplies vendor details, processing flows, subprocessors, processing regions, contracts, and execution evidence | A certified vendor means every purpose and data type is permitted |
| **Authorized approver** | Signs off on decisions within delegated authority and bears responsibility for approval conditions | Reviewer and approver must always be the same person |

When using legal frameworks with **controller** and **processor** concepts, determine roles per **specific processing activity**. A provider may be a processor for service data under instructions while holding a different role for data used for its own purposes. Legal responsibilities do not change merely because an organization appoints an internal privacy owner.

To prevent conflicts of interest, sensitive cases or exception requests should include independent review and an appropriate approver. Requesting parties should not implicitly self-approve their own requests.

## 3. When must a review be triggered?

Do not rely solely on developers remembering to "open a privacy ticket". Define **triggers** tied to data processing changes and integrate them with product development, procurement, vendor management, and operations workflows.

| Trigger | Example | Key review questions |
| --- | --- | --- |
| **New data collection** | Adding date of birth field or requiring ID photos | Is it necessary for the purpose? Can less data be used? |
| **New purpose or data reuse** | Using ticket history for ads or AI training | How does the purpose differ, and under what conditions is it permitted? |
| **Expanding data subjects** | Feature previously for staff now applies to customers | Do labels, notices, scope, and impact change? |
| **Higher sensitivity or scale** | Adding ID numbers, sensitive records, or millions of rows | Are controls and risk assessments still adequate? |
| **New recipient/processor** | Adding OCR tool, support SaaS, or monitoring | Where does data go? Are there subprocessors? What is sharing scope? |
| **Changing processing region or transfer** | Vendor moves data to different infra/region | Which processing/transfer conditions and contracts need review? |
| **New export channel or permission** | Enabling CSV export, public API, presigned URLs | Who may export what, for which purpose, and how is access revoked? |
| **Changing retention/deletion** | Extending log retention or stopping OCR deletion | What rationale and conditions permit it? Which copies are affected? |
| **Test/backup/log environments** | Copying production to staging, logging request bodies | Can synthetic data, reduced payloads, and restricted access be used? |
| **AI models and derived data** | RAG indexes, embeddings, summaries, transcriptions | Are source permissions, purposes, and retention propagated to derivatives? |
| **Incidents, complaints, audits** | Discovering data reaching an unlisted vendor | Must we pause, investigate, add controls, or re-evaluate? |

Not every minor change needs a full review cycle. **Risk-based triage** can be used, provided criteria and escalation paths are clear. For instance, fixing a display bug that alters no data, recipients, or permissions can pass a lightweight check; adding sensitive fields to exports requires full assessment.

An approved activity does not mean all future implementation variants are approved. Decisions remain valid solely for the **defined scope, data, purposes, recipients, and conditions**.

## 4. Minimum intake record for a review request

Submissions should be detailed enough that evaluators do not guess from a feature name:

| Group | Information to provide | Example |
| --- | --- | --- |
| Request info | Request ID, proposer, owner, system, environment, target date | `PRV-2026-014`, support-platform |
| Processing activity | Specific purpose, business outcome, scope boundaries | Summarize tickets to assist assigned agents |
| Processing basis/conditions | Assessment outcome or documents requiring review under applicable law | `legal_assessment_ref`; never self-assert defaults |
| Subjects and sources | Involved individual groups, where data is collected from | Customers; tickets and attachments |
| Data types and labels | List of fields/files, current classification, sensitive info potentially present | Free text; may contain `RESTRICTED` |
| Processing operations | Collect, read, transform, infer, store, delete; frequency and scale | Summarize on demand; do not batch whole store |
| Data map | Source → API/job → destination → copies/logs/backups | Ticket → filter → AI provider → summary |
| Recipients | Staff, tenants, processors, subprocessors, processing locations | Assigned staff; provider and regions to verify |
| Permissions and protection | Roles, actions, masking, approvals, encryption, audit | `read_masked`; block raw file export |
| Lifecycle | Retention, end trigger, deletion, derived data, and copies | Separate policies for summaries and logs |
| Evidence | Contracts/DPAs, designs, threat/risk assessments, test cases, configs | Links to permissioned documents |

A request missing purpose, recipient map, labels, or retention must be marked **insufficient information**; never allow by default merely because risk evidence is missing. Reviewers should ask for needed fields without turning the form into a collector of real personal data.

### Separating three metadata types

- **Governance metadata:** purpose, processing basis/conditions, accountable parties, review status.
- **Technical metadata:** assets, fields, APIs, jobs, roles, destinations, policy versions, derivatives.
- **Evidence:** designs, contracts, test results, domain reviews, decisions, and closure of conditions.

All three groups must link via stable IDs. A single line reading "privacy approved" lacking scope and document versions is hard to trace when APIs or vendors evolve.

## 5. Reviewing purpose and grounds permitting processing

### 5.1. Purpose must be specific and verifiable

A description like `"improve service"` is too broad to evaluate necessary data volume, recipients, and retention. A description like `"aggregate resolved tickets weekly to measure support quality"` lets reviewers check whether **aggregated counts** suffice instead of sending ticket bodies and IDs.

The privacy owner should ask the business owner to answer:

1. Who benefits and what outcome is necessary?
2. Can that outcome be achieved with **fewer fields, aggregated data, synthetic data, or fewer copies**?
3. Is data collected for prior activities being reused?
4. Is data transmitted to new recipients or used for a provider's own purposes?
5. Can processing mandatory for the service be separated from optional processing?

### 5.2. Assessing legal bases and applicability conditions

Processing bases/conditions **depend on legal system, data category, purpose, and party roles**. Under the GDPR, for example, lawful bases for processing include consent, contract performance, legal obligation, vital interests, public task/official authority, and legitimate interests when applicable conditions are met. However, **never copy that list verbatim as a universal checklist across every country, organization, or data type**.

For data under Vietnamese law, concepts, conditions, exceptions, and obligations may differ. This lesson does not assert any specific basis is valid in all scenarios; legal/privacy teams must confirm regulations **currently in force**, applicability scope, notice/consent rules, data subject rights, transfer constraints, and recordkeeping requirements.

Mistakes to avoid:

- **Defaulting to consent for everything:** some activities require evaluating other bases/conditions; when consent is used, it must meet its own rules including proof and managing changes/withdrawals if applicable.
- **Using "contract performance" too broadly:** not all data available in a customer relationship is truly necessary to deliver a specific service.
- **Borrowing grounds from past activities:** collecting for verification does not automatically permit AI training or marketing.
- **Using a vendor contract instead of a processing assessment:** a service agreement does not prove every data category and purpose is lawful.

Outcomes should include `legal_assessment_ref` or `authorization_basis_ref` linking to a properly reviewed record alongside assumptions and conditions. Do not ask engineers to pick a "legal basis" by intuition.

### 5.3. Assessing data subject rights and notices

Depending on applicable rules, examine transparency notice requirements, ability to exercise access/rectification/deletion/restriction/objection/withdrawal rights where appropriate, request intake mechanisms, and coordination with processors. Review must locate **where data lives** to handle requests across primaries, derivatives, and recipients.

Never promise "immediate deletion of all copies" when backups or retention duties impose limits; accurately describe scope and timing per applicable policy.

## 6. Reviewing data classification and minimization

**Classification** establishes the needed level of protection. **Minimization** asks whether data needs to be collected or pass through each step at all. Privacy review must check both dimensions together:

| Data type per example policy | Scenario | Review questions |
| --- | --- | --- |
| `PUBLIC` | Approved published documentation | Is it the exact public version with no hidden sensitive metadata? |
| `INTERNAL` | Ticket status | Can only appropriately assigned staff/tenants view it? |
| `CONFIDENTIAL` | Unpublished contracts | Is sending entire contracts to support tools or BI genuinely necessary? |
| `RESTRICTED` | ID photos, secrets, high-impact records | Can verification statuses replace them? Who views originals; must exports be approved? |

These four labels are **internal policy examples**, not legally uniform tiers. A system may have many fields with different labels. If an entire file must be exported, the whole file must be protected to the most sensitive content a recipient could see; to share a less sensitive version, create a **redacted** copy and verify info cannot be recovered from text layers, metadata, or embedded objects.

### Checkpoints at each step

- **Collection:** Why is this field/attachment needed? Are there lower-data options?
- **Processing:** Must the unit or processor receive raw payloads, or can they receive reference IDs, smaller text spans, or masked data?
- **Display:** Does the backend return excess fields that only the frontend hides?
- **Sharing:** Does the recipient need only a boolean/result or the full profile?
- **Logs and telemetry:** Can request IDs, error codes, and counts replace bodies, cookies, or tokens?
- **AI/RAG:** Must raw documents enter prompts, chunks, or embeddings; are source permissions preserved?
- **Testing:** Can synthetic data be used, re-identification risks checked, and environments isolated?
- **Termination:** Are temporary files, OCR outputs, chunks, caches, and purposeless data deleted?

A successful review may result in **dropping a field or processing step altogether**, rather than merely adding encryption and permissions to redundant data.

## 7. Reviewing access control, sharing, and trust boundaries

Data labels do not automatically permit users to view or export content. Access must be evaluated by:

```text
subject + resource + action + relationship + purpose + context + destination
                           |
                  policy decision
                           |
                  ALLOW / DENY / REVIEW
```

For example, support staff may read status and view masked versions of assigned cases yet be barred from downloading raw ID photos or using images for behavioral analytics. Infrastructure admins can operate storage without permission to view every customer profile.

Reviews must inspect these **egress points**: UI/preview, API responses, CSV/PDF exports, signed URLs, emails, webhooks, event buses, batch/ETL, BI, logs/monitoring, OCR, AI APIs, backups, restores, and test environments. Identify sources, actual transmitted fields, recipients, channels, trust boundaries, and downstream copies.

### Three decisions frequently conflated

1. **Permitted to read:** viewing content in UI or API per authorization.
2. **Permitted to export/share:** moving data or copies outside the current system/group. This may require separate scopes and approvals.
3. **Permitted to use for a new purpose:** even if a user can read data, reusing it for AI, marketing, or employee monitoring requires separate evaluation.

For processors/subprocessors, privacy owner review must connect inventory with contracts and **actual processing flows**: which data goes to whom, storage/processing locations, whether support staff have access, whether they use it for own purposes, export rights, logs/backups, and return/deletion mechanisms. Looking only at vendor names or certifications does not prove specific flows are permitted.

## 8. Risk screening and supplemental assessment triggers

Use criteria-based screening rather than treating every request identically:

| Risk indicator | What to examine |
| --- | --- |
| Collecting new sensitive profiles, ID photos, or large-scale data | Necessity, classification, safeguards, and impact assessment if required |
| Combining multiple datasets creating identification or inference power | Re-identification risk and purpose shift |
| Automated monitoring or evaluation of individual behavior | Impact on individuals, transparency, rights, and review workflows |
| Collecting children's or vulnerable groups' data | Separate conditions/safeguards under applicable rules |
| Transferring data to third parties or new processing regions | Party roles, contracts, sharing/transfer conditions |
| Feeding sensitive data into AI or search models | Provider use, prompts/logs/caches, training, outputs, source permissions, deletion |
| Unreadable/uninventoried data or missing provenance | Cannot yet conclude safe; must restrict and review further |
| Missing retention or inability to handle derived data | Redesign lifecycle before scaling |
| Broad export rights, non-revocable links | Risk of data spreading beyond intended recipients |

**Privacy impact assessment (PIA)** or **data protection impact assessment (DPIA)** are risk/impact evaluation methods used where appropriate; some frameworks mandate specific triggers, contents, and duties. Privacy owners should not declare "no DPIA needed" simply because the product passed a security review. When statutory assessment duties are suspected, escalate to specialists to confirm.

### Suggested decision matrix

| Status | When used | Enforcement effect |
| --- | --- | --- |
| `DRAFT` | Proposal still being drafted | No new flow deployed |
| `NEEDS_INFORMATION` | Missing purpose, source, label, recipient, or retention | Request details; never allow by default |
| `UNDER_REVIEW` | Cross-functional or impact assessment in progress | Keep current scope; new flow awaits decision |
| `APPROVED` | Sufficient grounds and evidence; zero unmet conditions | Permit strictly the scope documented in the decision |
| `APPROVED_WITH_CONDITIONS` | Permissible once stated conditions complete and are verified | Keep condition-dependent parts blocked |
| `REJECTED` | Exceeds purpose/requirements and cannot be remediated appropriately | Do not deploy proposal |
| `SUSPENDED` | Issue discovered post-approval | Restrict or pause affected flows until fixed |
| `EXPIRED` / `SUPERSEDED` | Expired or replaced by newer evaluation | Re-evaluate before continuing under changed scope |

**`APPROVED_WITH_CONDITIONS` does not immediately open access.** Each condition needs an owner, closure evidence, and a corresponding gate. For instance, "complete DPA with OCR provider" must be executed/verified before sending real images to the provider.

## 9. Review workflow from proposal to condition closure

~~~mermaid
flowchart TD
  A["Proposed feature / activity / data change"] --> B["Check metadata completeness and purpose"]
  B --> C{"Minimum info sufficient?"}
  C -- "No" --> D["NEEDS_INFORMATION: request details"]
  D --> B
  C -- "Yes" --> E["Screen labels, risks, and applicable laws/policies"]
  E --> F{"Deep assessment needed?"}
  F -- "Yes" --> G["Legal / security / DPO / vendor / PIA-DPIA as appropriate"]
  F -- "No" --> H["Assess purpose, minimization, permissions, retention"]
  G --> H
  H --> I{"Decision within authority"}
  I -- "REJECTED" --> J["Do not open new flow"]
  I -- "Conditions unmet" --> K["Remediate and submit evidence"]
  K --> H
  I -- "APPROVED" --> L["Bind policy to approved version and scope"]
  L --> M["Test with synthetic data and verify conditions"]
  M --> N{"Tests and conditions pass?"}
  N -- "No" --> K
  N -- "Yes" --> O["Allow deployment within scope"]
  O --> P["Monitor changes, retention, permissions, and incidents"]
  P --> E
~~~

### Execution steps

**Step 1 — Intake:** proposer records activity, business outcome, subjects, data, sources/destinations, delta from current state, and target launch date. Systems may auto-link data assets and vendor records, yet must not auto-infer purpose.

**Step 2 — Completeness gate:** privacy owner verifies mandatory fields. If recipients, sensitivity, retention policy, or processing grounds are unclear, transition to `NEEDS_INFORMATION`. For high-risk data, missing info never implies low risk.

**Step 3 — Cross-functional review:** data owner confirms labels and provenance; security reviews authorization and egress points; legal/compliance reviews basis and obligations; vendor owner reviews subprocessors and contracts; DPO/relevant functions participate per applicable rules/structure.

**Step 4 — Decision:** record authorized decision-maker, date/version, approved scope, conditions, evidence, and re-review trigger. Never approve broadly "all customer data for AI".

**Step 5 — Enforcement:** translate conditions into configs/policies at checkpoints, e.g., API field limits, role + tenant + purpose, export blocks, log filters, OCR provider limits. Deploy only once tests and condition evidence pass.

**Step 6 — Monitoring:** post-launch, changes to schemas, data maps, vendors, models/providers, retention, or incident reports must trigger re-review of affected parts. When the activity ends, execute retention and deletion per policy.

## 10. Illustrative YAML review record

The example below uses **completely synthetic data**. It is a sample governance format, not a config directly loadable into every IAM, ticketing, or privacy product.

```yaml
review_id: PRV-2026-014
title: support-ticket-summary-ai
status: UNDER_REVIEW
proposed_by_role: support-product-owner
privacy_owner_role: data-governance-reviewer
activity_id: ACT-SUPPORT-SUMMARY-01
version: 1

purpose:
  statement: "summarize-ticket-for-assigned-agent"
  expected_output: "case_summary"
  prohibited_reuses:
    - general_model_training
    - marketing
    - unrelated_employee_monitoring

legal_and_accountability:
  applicable_rules_assessment_ref: "LEGAL-REVIEW-PENDING"
  transparency_review_ref: "NOTICE-REVIEW-PENDING"
  final_approver_role: privacy-approval-authority
  independent_review_required: true

data:
  subject_categories: [customers]
  sources: [support-ticket, authorized-attachments]
  categories: [case_text, contact_metadata]
  possible_classification: RESTRICTED
  allowed_fields_ref: "PURPOSE-FIELDS-REVIEW-PENDING"
  raw_identity_documents_allowed: false

flow:
  source: ticket-service
  transformation: field-filter-and-redaction
  external_processor: "AI-PROVIDER-TO-BE-VERIFIED"
  subprocessors: "PENDING_CONFIRMATION"
  processing_regions: "PENDING_CONFIRMATION"
  output: case_summary

controls:
  require_ticket_assignment: true
  require_tenant_match: true
  provider_training_use: prohibited_pending_verification
  log_raw_prompt_or_response: false
  cache_scope: authorized_case_users
  summary_classification_review: required
  audit_metadata_only: true

retention:
  source_policy_ref: support-ticket-retention
  output_policy_ref: "SUMMARY-RETENTION-PENDING"
  delete_related_cache_and_index: true
  provider_deletion_requirements_ref: "PENDING_CONFIRMATION"

review_conditions:
  - id: C1
    owner_role: legal-and-vendor-management
    requirement: "verify-provider-role-and-contract"
    state: OPEN
  - id: C2
    owner_role: security-engineering
    requirement: "test-field-allowlist-and-log-sanitization"
    state: OPEN
  - id: C3
    owner_role: data-governance
    requirement: "confirm-retention-and-deletion-plan"
    state: OPEN

decision:
  state: PENDING
  approved_scope_ref: null
  decision_evidence_ref: null
  effective_from: null
  re_review_trigger: [new_data_category, new_provider, new_purpose]
```

**How to read:** this is an unapproved request. Values like `PENDING_CONFIRMATION`, `OPEN`, and `decision.state: PENDING` explicitly show real data cannot yet be sent to the provider via this flow. `provider_training_use: prohibited_pending_verification` is a policy requirement awaiting verification—not proof the provider already disabled training. Confirmation must rely on effective contract terms and configurations.

A `retention_policy_ref` merely points to an approved rule; the field name creates no concrete period. Never invent day counts or assert a legal basis solely from this template.

## 11. Reviews must yield testable technical outcomes

An approval decision must translate into verifiable test requirements, for example:

| Review condition | Enforcement point | How to prove |
| --- | --- | --- |
| Only assigned ticket owner can summarize | API + search/RAG PEP; tenant and case relationship | Test users outside tenant/ticket are denied |
| Do not send raw identity photos | Request builder / field allowlist before provider | Payload tests using synthetic data and contracts |
| Summary inherits source document controls | Output store, labels, per-case permissions | Verify summary labels/owner and read permissions |
| Do not use prompts for training per evaluated scope | Verified provider terms/config | Vendor evidence + configuration check |
| Do not log raw prompts, responses, secrets | Source log filters; monitoring | Log tests with synthetic token/ID-like markers |
| Use only approved processors/subprocessors | Egress gateway, destination allowlists, vendor mgmt | Reconcile connections/configs against inventory |
| Limit retention and handle deletion | Schedulers, indexes, caches, processor contracts | Deletion tests on derived data and evidence |
| Sensitive exports need separate permission | Download/export APIs, not just UI | Test masked-view role cannot download originals |
| Purpose change forces re-review | Activity registry + invocation rules | Test one `activity_id` cannot be borrowed for another purpose |

An approval existing solely in a governance spreadsheet while APIs skip permission checks or jobs send full payloads leaves controls incomplete.

### Conceptual pseudocode: deployment gate check

```python
# Pseudocode illustrating rules; not a production policy engine.
def can_enable_processing(change, registry, evidence):
    review = registry.get_review(change.review_id)

    if review is None:
        return False
    if review.decision.state not in {"APPROVED", "APPROVED_WITH_CONDITIONS"}:
        return False
    if change.activity_id != review.activity_id:
        return False
    if change.purpose not in review.approved_purposes:
        return False
    if not change.data_categories.issubset(review.approved_data_categories):
        return False
    if not change.destinations.issubset(review.approved_destinations):
        return False
    if not evidence.all_required_conditions_closed(review.id):
        return False
    if not evidence.required_security_tests_passed(change.version):
        return False
    if review.expired_or_superseded:
        return False

    return True
```

This function checks at the **release gate**. When the system executes runtime accesses, it must still evaluate subject, resource, action, tenant, relationship, and purpose at APIs/jobs/egress points. Approving a feature does not grant read access to all feature data for every user.

Particularly with AI/RAG, filter permissions on chunks/documents **before** feeding data into prompts. Never pass unauthorized content and ask the model "not to reveal it".

## 12. Managing conditions, exceptions, and time-bound decisions

**Approval conditions** are verifiable work items—for example, "remove ID numbers from BI payload", "verify subprocessor", "add separate permission for export". Each condition should have:

- An ID and description of a measurable outcome.
- An owner accountable for implementation.
- A person or team verifying condition closure.
- Evidence linked to the exact deployed version.
- Target completion date or pre-launch gate.
- Action if unmet: block, narrow scope, or return to review.

**Exceptions** cannot rest on "manager said yes in chat". They need scope, rationale, residual risk, competent approver, expiry window, compensating controls, and review schedule. For processing failing mandatory legal obligations, internal exceptions cannot make the activity lawful.

**Time-bound decisions** prevent applying stale approvals to evolving products. Mandatory re-review triggers can be set for: changing data sources/categories, volume, purpose, API schemas, recipients, subprocessors, processing regions, AI provider/model use, retention, or policies. Not all approvals need identical schedules; risk- and change-driven triggers are typically more effective.

### When an incident or out-of-scope use is discovered

If data was exported to an out-of-scope destination, a process is needed to pause or restrict the flow, preserve appropriate evidence, assess impact, contact owners/security/privacy/legal and processors, remediate transmitted data where feasible, and verify fixes before re-enabling. Statutory notification or handling obligations must be determined by competent authorities. Never dump raw sensitive data into incident tickets or investigation logs merely to describe an incident.

## 13. Reviewing logs, backups, tests, and derived data

Secondary stores can escape review attention if only the production database is examined.

### Logs and observability

Logs serve monitoring and debugging, yet do not grant license to capture raw bodies, prompts, access tokens, cookies, ID numbers, or scans. Reviews must confirm:

- Which fields are allowed; can error codes, correlation IDs, and events replace content?
- Is sensitive data redacted **before** shipping to the log collector rather than only at display?
- Who can read logs, which monitoring vendors receive logs, and what is log retention?
- If the system crashes or debug mode is enabled, does the log sanitizer still run?

### Backups and restores

Backups are copies that may contain highly classified data. Reviews must document backup scope, encryption, restore permissions, storage regions, retention policies, and how deletion requests are handled within approved bounds. Restores must not recreate unauthorized access or bring restricted data into broader-access environments.

### Test/staging and synthetic data

For test environments, prefer **synthetic data**. If transformed production copies must be used, assess re-identification risk, test-user permissions, CI/CD vendors, logs, backups, and cleanup procedures. UI masking in test is insufficient if the underlying database holds real data.

### Derived data, indexes, and AI

OCR text, transcripts, thumbnails, embeddings, chunks, summaries, and caches may still expose or allow inferring source data. Reviews should require linking back to source assets and corresponding permission and retention/deletion policies. Revoking permissions or deleting source documents must trigger appropriate handling of related indexes and derivatives.

## 14. RACI and accountability evidence

RACI assigns **Responsible**, **Accountable** (ultimately answerable per delegation), **Consulted**, and **Informed**. The table below is an **internal example**, adjustable by organizational structure, authority, and legal duties.

| Activity | Business owner | Privacy owner | Legal/compliance | Security/tech | Delegated approver |
| --- | --- | --- | --- | --- | --- |
| Describe purpose, need, and scope | R/A | C | C | C | I |
| Inventory sources, labels, recipients | R | A | C | R | I |
| Assess legal conditions | C | C | R/A | C | I |
| Design authorization, masking, logs, deletion | C | C | C | R/A | I |
| Coordinate review and conditions | C | R/A | C | C | I |
| Issue approval decision in assigned scope | C | C | C | C | A |
| Verify technical controls pre-launch | I | C | C | R/A | I |
| Monitor changes and re-review | R | A | C | R | I |

In strict RACI, avoid assigning multiple **A**s to a **single atomic decision**; if work has two independent parts, split into two decisions. This table suggests role allocation, not a claim that privacy owner holds legal authority replacing the controller or DPO.

### Audit trail to retain

A decision should be traceable at minimum via: `review_id`, `activity_id`, proposer, participants, approved scope, policy version, conditions, closure evidence, effective timestamp, re-review triggers, and links to technical changes. Deployment logs should record which release satisfied which gate; runtime activity audits should record subject/action/resource/decision without logging sensitive payloads.

## 15. Measuring privacy owner review quality

| Metric | Meaning | How to avoid misinterpretation |
| --- | --- | --- |
| Share of activities with review/owner and scope | Governance coverage | "Has a ticket" does not equal "approved within proper scope" |
| Share of reviews with inventory/data map and retention | Information completeness | Must verify accuracy, not just require form fields |
| Open conditions and time to close | Ability to deploy controls | Discourage closing conditions for metrics without evidence |
| Number of unreviewed new flows | Indicator of out-of-process integrations | Reconcile against live configs/APIs/SDKs, not just project lists |
| Time to update approvals on change | Timeliness | Fast reviews that miss risks are not success |
| Pass rate of privacy/security gate tests | Enforceability | Needs positive/negative tests covering APIs, logs, exports, vendors |
| Fields/copies eliminated | Minimization results | Do not strip needed data and break business operations |
| Wrong-purpose processing or over-scope accesses | Operating control quality | Use findings to improve, never hide incidents |

Review both **false approvals** (allowing before conditions are met) and **false blocks** (blocking valid activities, creating prolonged loops). The goal is explainable, enforceable decisions—not maximizing the "approved" rate.

## 16. Illustrative test suite

Build tests with synthetic users, separate tenants, differently labeled documents, fake scans/OCR, and mock providers.

| Scenario | Expected outcome |
| --- | --- |
| New activity lacks approval yet job tries sending real data to AI provider | **DENY** at release/egress gate |
| Review says `APPROVED_WITH_CONDITIONS` but provider contract unverified | **Keep closed** the condition-dependent flow |
| User holds right role yet is not assigned to ticket downloads raw file | **DENY** due to missing relationship/permission |
| UI shows masked view while export API returns full ID number | Payload and export permission tests **detect drift** |
| Timeout error logs contain synthetic token/image | Filter strips sensitive data before monitoring sink |
| Sending support metrics needing counts only | **ALLOW** with aggregated fields and approved destination |
| New field `identity_document` added to API post-review | Trigger re-review and contract tests catch out-of-scope field |
| Subprocessor or processing region changes | Trigger re-evaluation before expanding per policy |
| Source data deleted yet cache/RAG chunk remains retrievable | Lifecycle test **catches bug**, handles derived data |
| Production copy to staging using UI masking only | Require re-evaluation and restrict per policy; UI masking is insufficient |
| Review expired yet job uses old approval ID | **DENY/REVIEW**, never apply stale decision automatically |
| Admin with debug permissions asks to use support data for marketing | **DENY** for new purpose despite technical permissions |

Alongside negative tests, verify legitimate operations: assigned agents read exact task data, reports use aggregated data per purpose, processors receive field-reduced payloads, and deletion requests leave verified evidence.

## 17. Common mistakes

1. **Treating review as ticking a checkbox:** failing to clarify purpose, data, recipients, scope, and conditions.
2. **Conflating privacy owner with legal decision-makers:** bypassing duties of controller, legal/compliance, or DPO where applicable.
3. **Approving by vendor name:** a single provider may handle multiple data categories/purposes; a master contract does not approve every flow.
4. **Believing consent solves every scenario:** bases/conditions depend on regulations and actual activities; new purposes need separate review.
5. **Writing "improve service" as purpose:** insufficient to justify raw profiles and long retention.
6. **Inspecting only primary production data:** overlooking logs, caches, OCR, embeddings, temp files, tests, and backups.
7. **Checking only the UI:** APIs, webhooks, signed URLs, exports, and search may still leak out-of-scope data.
8. **Deploying first and finishing conditions later:** especially when recipients, scope, or key obligations remain unverified.
9. **Approvals lacking versions and re-review triggers:** schemas, purposes, or providers change while stale approvals remain applied.
10. **Equating label tier with permissibility:** `INTERNAL` data still cannot be misused; `RESTRICTED` data can still be processed lawfully under tight bounds.
11. **Promising full deletion without managing copies:** lacking data maps to processors, indexes, logs, and backups.
12. **Collecting real personal data as review evidence:** creating another sensitive repository inside review tools or tickets.

## 18. Comprehensive hands-on exercise

An enterprise runs a customer support portal. The product team submits three requests in the same week:

- **Request A:** Add AI ticket summarization so assigned agents work faster. Tickets may hold contracts and ID photos. The new AI provider is unverified regarding training, subprocessors, and retention.
- **Request B:** Put ticket counts by status on a management dashboard. The job plans to send full ticket contents and attachments to BI because it's "easy to build".
- **Request C:** Copy the production database to staging to reproduce a bug; staging uses broad shared admin accounts and logs request bodies.

**Exercise:** Acting as privacy owner, build a review table for A/B/C covering: purpose, minimum data, labels, recipients, risks, legal questions, and conditions that must complete; decide interim status; propose two negative tests and two positive tests. List who must participate and which evidence must be stored.

### Suggested answer guide

| Request | Core assessment | Interim decision and conditions |
| --- | --- | --- |
| **A — Ticket summarization** | Has a concrete business purpose, yet inputs may contain `RESTRICTED`. Must filter fields, verify provider, access permissions, retention, logs, and training. | `UNDER_REVIEW`. Enable only once legal/vendor review and data-filter, authorization, and log/deletion tests pass. |
| **B — Dashboard** | Purpose needs only counts; sending full tickets and attachments is excessive data. | `NEEDS_CHANGES` or equivalent. Redesign API/ETL to export aggregated statistics only, with BI permissions and retention. |
| **C — Staging** | Production copies widen access and sensitive logs; lacks controls. | `REJECTED` for current design or require redesign. Prefer synthetic data, isolated permissions, log sanitizer, retention, and deletion. |

**Participants:** business/process owner confirms purpose; privacy owner coordinates and checks inventory; data/system owner confirms labels and provenance; security/tech owner designs authorization/masking/logging; legal/compliance assesses processing conditions and vendor terms; authorized approver makes the final decision within delegated scope.

**Negative tests:** non-assigned account cannot fetch summaries/files; release gate blocks AI provider calls while vendor conditions stay open; BI receives no raw attachments; staging cannot be seeded from unapproved production dumps.

**Positive tests:** assigned agent views data-reduced summary per approved policy; dashboard receives aggregated figures without raw profiles and displays to properly scoped roles.

**Evidence:** review ID, activity ID, proposal version, data map, field list, labels, appropriate legal basis/assessment, vendor terms/evidence, permission design, test cases, log/retention check results, and conditional decision. Unverified values must explicitly show pending status; never assume complete.

## Key takeaways

**Privacy owner review** is the accountable confirmation mechanism ensuring a data processing activity has a **specific purpose, evaluated processing basis/conditions, minimal scope, valid recipients, proportional controls, and a clear lifecycle**. Reviewers must document accountability and evidence, escalate cases needing legal expertise or impact assessment, and translate conclusions into testable technical conditions. Connecting reviews to data inventory, data maps, classification, access control, retention, and deletion reduces the risk of launching out-of-purpose features or leaking data through logs, copies, test environments, and AI systems.
