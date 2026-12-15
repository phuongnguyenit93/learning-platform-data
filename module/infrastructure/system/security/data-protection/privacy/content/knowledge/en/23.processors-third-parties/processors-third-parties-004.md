# Processing Contracts and Instructions

> **Chapter:** Processors and Third Parties  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — exploring privacy protection across the personal data lifecycle, from purpose specification, collection minimization, transparent notice, and data subject rights to Privacy by Design, sharing governance, retention, deletion, and impact assessment.  
> **Focus:** Determining the correct roles of data recipients, designing **data processing agreements** (*DPA*) and **documented processing instructions**, enforcing purpose limitation across services/vendors, evaluating subprocessors, handling incidents and data rights, reconciling evidence, and concluding the data lifecycle on change or termination.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **purpose/means decision-makers**, **processors acting on behalf**, **joint decision-makers**, and **independent third parties** per activity, rather than assigning roles solely from contract titles.
2. Explain why a generic confidentiality agreement or a “DPA signed” checkbox is insufficient to authorize sending data to a new service.
3. Build a map of **processing activity → legal entity → purpose → data → recipient → subprocessor → processing location → retention and rights**.
4. Identify core components of a processing contract, such as mechanisms under **GDPR Article 28 where applicable**, distinguishing them from requirements under Vietnamese law and other jurisdictions.
5. Draft a specific **processing instruction** with a valid issuing authority, version, scope, operations, data, recipients, timing, and execution conditions.
6. Design workflows to **create, approve, dispatch, acknowledge, update, suspend, revoke, and archive evidence of instructions**, including via API/events and when facts are unclear or conflict with law.
7. Manage **subprocessors**, vendor changes, international recipients, reuse restrictions, and duties under other contracts/agreements.
8. Execute data subject rights, processing halts, deletion/return, retention, incidents, and audits across organizational boundaries.
9. Distinguish **instruction dispatched**, **received**, **accepted**, **applied**, and **verified**, avoiding closing cases from a single API response.
10. Practice designing DPA/instruction registers, RACI matrices, technical tests, and scenarios for learner data at SaaS vendors.

## 1. Opening Scenario: “The Vendor Already Has a Contract”

Learning platform **LearningHub** engages vendor `InsightCloud` to analyze course completion rates. Product integrates the SDK and sends learner IDs, lesson-view events, and progress. The service contract is signed, with an appendix stating “the vendor commits to security.”

Three months later, enterprise customers discover `InsightCloud` also uses certain events to improve its own products and shares data with a subcontractor in another processing region. When LearningHub submits a deletion request for one learner, the vendor API returns `202 Accepted`; operations immediately marks the case “deleted.”

At least six questions require analysis:

- Are LearningHub and `InsightCloud` genuinely in a **decision-maker – instructed processor** relationship for this activity, or is the vendor deciding purposes independently?
- Are there **valid, scope-bound processing instructions** for collecting, analyzing, retaining, and deleting data?
- Does the contract specify **purposes, data types, recipients, duration, safeguards, subprocessors, and rights assistance**?
- Was sending data to the new subcontractor/region evaluated, and which conditions apply?
- Is there a mechanism **preventing the vendor from using data for proprietary products** outside permitted purposes?
- Does `202 Accepted` mean the request was received, or does it prove data, copies, and derived data were handled?

> **Core message:** Contracts are vital to governance, yet **a signature does not replace role classification, establishing processing conditions, controlling actually transmitted data, and verifying instructions were executed**.

## 2. Processors and Third Parties Are Not Identical Concepts

Under **GDPR**, the *controller* determines the purposes and essential means of processing; the *processor* performs processing **on behalf of** the controller. When two or more parties genuinely jointly determine purposes and means, *joint controllers* may arise. Not every third party receiving data is a processor.

| Model | Who Decides the Purpose? | Illustrative Governance Consequence |
| --- | --- | --- |
| **Controller → Processor** | Controller decides; processor acts under valid scoped instructions | Requires appropriate processing agreement/clauses, instructions, and execution oversight. |
| **Controller → Independent Controller** | Each party decides its own processing purposes within its scope | Must assess disclosure/sharing, each side's conditions, and appropriate terms; never mislabel as processor. |
| **Joint Controllers** | Parties jointly determine the relevant processing activity | Under GDPR, Article 26 requires transparent allocation of respective responsibilities. |
| **Processor → Subprocessor** | Processor delegates part of on-behalf processing under permitted conditions | Requires authorization mechanism, flow-down obligations, and corresponding accountability. |
| **Vendor receiving no personal data** | Supplies software/tools without accessing personal data in the activity | May still require contract, security, and live telemetry review; do not attach a DPA blindly just because it is a vendor. |
| **Organization's employees** | Usually act under organizational authority and internal instructions | Employee status does not turn individuals into separate processor legal entities. |

### 2.1. Roles Are Determined per Activity, Not Once per Company

A SaaS service can simultaneously:

- Process **learner progress controlled by a school** under valid instructions from that enterprise customer.
- Independently decide purposes for certain **account administration or service security activities** within applicable context and law.
- Use a cloud provider to store data within agreed service scope.

Thus you cannot sign one addendum saying “we are always a processor” and assume every future activity shares the same role.

### 2.2. Do Not Look Solely at Who Owns the Servers

Hosting data on vendor infrastructure **does not automatically make the vendor a controller**, nor does it mean the vendor is strictly a processor. Look at who actually decides **why** processing happens, **which data**, **whose data**, **for whom**, and other essential choices; a processor may choose non-essential technical implementation details within instructions/contract limits.

### 2.3. Roles Under Vietnamese Law Must Be Checked Separately

Concepts and duties for controllers, processors, and third parties under Vietnamese law must be checked against **current effective statutes, definitions, and specific activity types**. Do not copy GDPR provisions wholesale as default obligations everywhere.

## 3. Contracts, Instructions, and Legal Bases Are Three Distinct Layers

| Layer | Question It Answers | Example | What It Does Not Prove |
| --- | --- | --- | --- |
| **Processing legal basis/conditions** | Is the activity permitted under applicable rules? | Assessment of purpose, conditions, rights, and duties. | That contracts were executed properly. |
| **Contract/DPA** | How are relationships and obligations set between organizations? | Service scope, security, rights support, subprocessors, exit. | That every event matched schema or was deleted. |
| **Documented instructions** | Exactly what may the processor do, and on whose decision? | Instruction to analyze per-tenant metrics, handle DSAR, stop an event. | That the instruction was received or executed. |
| **Technical data contract/policy** | Testable fields, flows, endpoints, retention, consumers, and rules? | Purpose ID, field allowlist, destination, schema version. | That the purpose's legal conditions are valid. |
| **Operational evidence** | What actually happened, where, and when? | Network tests, audit events, vendor confirmations. | That obligations outside the test scope passed. |

**A signed contract is not a license to process any data.** Nor does a contract replace required notices to data subjects, transfer assessments, DPIAs, or other duties where applicable.

### 3.1. An NDA Is Not Equivalent to a DPA

An **NDA** typically governs confidentiality duties. A data processing agreement also addresses purpose, scope, adherence to instructions, technical/organizational security, subprocessors, rights assistance, incidents, termination, and verification. Both can complement each other without replacing each other.

### 3.2. “Clicked Agree to Terms” Does Not Replace Role Assessment

A Terms of Service screen may omit proper on-behalf processor workflows, audit rights, subprocessors, or deletion/return terms. Inspect the substance and validity **of actual terms**, not merely filenames or checkboxes.

## 4. Map All Parties Before Negotiating

Do not start from a DPA template. Understand the actual processing path.

Example activity `course_progress_reporting`:

| Party | Data | Purpose | Role to Assess |
| --- | --- | --- | --- |
| School customer | Class rosters, learner outcomes | Training administration | May be the processing decision-maker within scope. |
| LearningHub | Progress, accounts, reports | Deliver contracted SaaS and separate operations | Role may vary by activity. |
| Cloud storage | Stored records | Infrastructure storage/recovery | Usually examine on-behalf processing and processor tiers. |
| Email provider | Recipient address, notice email | Send purpose-aligned notices | Determine role and actual data received. |
| Analytics SDK | Learning events, device metadata | Service analytics or other purposes | Closely check auto-collection and vendor reuse rights. |
| Payment provider | Transaction details | Process payments | May hold independent or mixed roles; check reality. |
| AI scoring provider | Records/features/model outputs | Grading/recommendations if any | Separately assess purpose, inputs, and reuse. |

Each row should include **legal entity, processing activity, purpose, location, recipient, subprocessors, retention, and contacts**. Labels like “cloud” or “AI” are insufficient.

### 4.1. When Must the Data Map Expand?

- Adding a new vendor or infrastructure.
- Vendor adding a subcontractor.
- SDK or upgrade collecting extra metadata.
- Moving data from one processing region to another.
- Adding AI/analytics features atop existing data.
- Contract or customer changing purposes.
- An incident or rights request revealing uninventoried copies.

### 4.2. Do Not Overlook Derived Data

Vendors may produce aggregates, features, embeddings, logs, caches, and model outputs from initial data. Determine whether they **remain personal/linkable and which duties/instructions apply**, never labeling all derived data anonymous merely because format changed.

## 5. Core Clauses in a Data Processing Agreement

Under **GDPR**, Article 28(3) sets out core elements required in a contract or binding legal act between controller and processor, alongside related duties in Articles 28(2) and 28(4). In other jurisdictions, tailor to applicable law, activity types, and actual agreements.

| Clause Group | Questions to Clarify | Supporting Annexes or Evidence |
| --- | --- | --- |
| **Subject matter, duration** | Which services, when processing begins and ends? | Service scope and effective dates. |
| **Nature and purpose** | Collect, store, analyze, transmit, delete—for what? | Processing activities, purpose register. |
| **Data types and subjects** | Learning data, identifiers, telemetry, which individuals? | Data categories, field inventory. |
| **Controller rights/duties** | Who decides, issues instructions, and approves changes? | Authorized instruction contacts, governance. |
| **Documented instructions** | Processor acts solely on valid instructions, including transfer rules where applicable? | Instruction register and change log. |
| **Personnel confidentiality** | Are authorized persons bound by appropriate confidentiality? | Access/training controls, confidentiality clauses. |
| **Security measures** | How is risk-proportionate security ensured? | Security annex, audit evidence, incident playbook. |
| **Subprocessors** | Authorization mechanism, change notice, objection right, flow-down? | Subprocessor register and approval/change notices. |
| **Rights assistance** | How does the processor support rights requests within capability and duty? | DSAR process, task interface, evidence. |
| **Security/incident/DPIA support** | Coordinating security, breach response, DPIAs, and related duties? | SLAs, technical docs, escalation contacts. |
| **Return or deletion** | On termination per valid choice, how are data returned/deleted, and legal retention exceptions? | Exit plan, deletion/return evidence. |
| **Audit and compliance info** | How are needed evidence provided and audits enabled/supported? | Audit rights, reporting cadence. |
| **Problematic instructions** | If processor believes an instruction violates applicable rules, how is it flagged/escalated? | Legal escalation workflow. |

### 5.1. Common Gaps in Template Contracts

A DPA stating “delete on request” without specifying **data paths, subprocessors, backup copies, API states, and execution evidence** is hard to operationalize.

Similarly, “data are encrypted” without clarifying **who holds decryption rights, key management, vendor staff access, and retention** leaves key risks unaddressed.

### 5.2. Do Not Invent Arbitrary Response Deadlines as Universal Law

Timelines for incidents, DSARs, rectification/deletion, or termination depend on **applicable law, contracts, and operational needs**. Set concrete internal/contractual SLAs, but never claim one hour/day count is mandatory everywhere.

### 5.3. Keep Audit Rights Practical

Audit clauses lacking scope, evidence formats, schedules, protection for other customers' data, and finding workflows are hard to execute safely. Design **transparency with data protection**, rather than demanding unrestricted root access to vendor environments and secrets.

## 6. Master Agreements, DPAs, Security Annexes, and Data Contracts

A practical agreement suite often spans several documents:

| Document | Role | Example |
| --- | --- | --- |
| **Master Service Agreement** | Overall commercial and service terms | Term, pricing, general SLAs. |
| **Data Processing Agreement (DPA)** | Processing terms and duties per party roles | Instructions, subprocessors, rights assistance, deletion/return. |
| **Processing Schedule / Scope Annex** | Lists activities, purposes, data categories, and subjects | Learning progress, class reports, notifications. |
| **Technical & Organizational Measures (TOMs) Annex** | Specific organizational/technical controls | IAM, encryption, logging, backups, incident response. |
| **Subprocessor Schedule** | List and change mechanism for onward processors | Cloud host, email dispatch, analytics provider. |
| **Data Transfer Terms / Assessment** | Processing/transfer terms by location and law | Transfer mechanisms, supplementary assessments if needed. |
| **Operational Instructions / Work Orders** | Task-, version-, and scope-specific instructions | Generate report, delete data for an approved request. |
| **Data Contract / API Schema** | Technical enforcement conditions | Purpose ID, allowed fields, recipient, retention. |
| **Incident/DSAR Playbooks** | Operational coordination workflows | Intake channels, statuses, escalation, evidence. |

### 6.1. Order of Precedence on Document Conflicts

Establish an agreed **order of precedence** compatible with applicable law. Never let an ad-hoc support ticket expand purposes in violation of the DPA or mandatory legal conditions.

For instance, a marketing manager cannot send a chat message saying “use all learner events to train a new model” and treat that as a valid instruction if the activity is unassessed and unauthorized.

### 6.2. General Terms Do Not Replace Activity Annexes

A broad service agreement may span multiple purposes. Annexes should specify **actual data and processing** per service rather than turning “any data the vendor sees” into an unbounded scope.

## 7. What Are Documented Processing Instructions?

A **documented instruction** is a directive from an authorized party to a processor, recorded appropriately so one can verify **who requested, what was requested, in what scope, when, and execution status**.

It can exist in:

- Mutually accepted contracts and processing schedules.
- Work orders/tickets via agreed channels.
- Authenticated API requests within appropriate scope.
- Approved governance decisions.
- Versioned, audited configuration changes.
- Automated workflows covered under approved general instructions.

**Not every email or chat from any employee is a valid instruction.** The issuer must hold authority, and the request must fit scope and processing conditions.

### 7.1. Seven Elements an Instruction Needs

1. **Origin:** legal entity/controller or authorized delegate, identifying the issuing person/system.
2. **Purpose and activity:** `processing_activity_id`, `purpose_id`, and DPA link.
3. **Data/subjects:** tenant, subjects, data categories, reference IDs, and bounds.
4. **Action:** collect, store, export, analyze, rectify, transfer, delete, return, or suspend.
5. **Recipient and processing location:** permitted service/vendor/subprocessor/region.
6. **Conditions and timing:** effective time, deadline, retention, basis for rights/exceptions where relevant.
7. **Status and evidence:** receipt acknowledgement, execution decision, per-target outcome, and reconciliation result.

### 7.2. Instructions Should Avoid Carrying Full Personal Profiles

For example, a deletion instruction can carry `request_id`, `scope_ref`, and a protected `target_reference` rather than attaching a learner's full dossier just so the vendor knows which record to delete.

### 7.3. Never Equate “API Called” with “Valid Instruction”

An engineer holding an API key does not hold authority to alter processing purposes. APIs must validate **actor, tenant, action, contract, resource, and approval status**, not merely the key.

## 8. Lifecycle of a Processing Instruction

~~~mermaid
flowchart TD
    A["Business need or rights request<br/>arises"] --> B["Owner assesses purpose,<br/>scope, and authority"]
    B --> C{"Processing conditions,<br/>DPA, and roles aligned?"}
    C -->|"Unclear / no"| STOP["Halt, clarify, or<br/>escalate to legal/privacy"]
    C -->|"Verified"| D["Approve & create versioned/ID<br/>instruction"]
    D --> E["Dispatch via approved channel<br/>to processor"]
    E --> F{"Processor receives and<br/>accepts within scope?"}
    F -->|"No / conflict"| STOP
    F -->|"Yes"| G["Execute strictly on fields,<br/>systems, recipients, deadlines"]
    G --> H["Return outcome and evidence<br/>per target"]
    H --> I{"Reconciled complete<br/>or valid exception?"}
    I -->|"Not yet"| J["Retry, investigate,<br/>resolve dependencies"]
    J --> H
    I -->|"Yes"| K["Close scoped instruction,<br/>store evidence & retention"]
    K --> L["Monitor contract, vendor,<br/>purpose, and rights changes"]
~~~

### 8.1. Separating States

| State | Practical Meaning | What Must Not Be Assumed |
| --- | --- | --- |
| `DRAFT` | Being authored; not in effect | Vendor permitted to process |
| `APPROVED` | Authorized authority/scope approved | Vendor has received it |
| `DISPATCHED` | Sent via channel | Vendor understood and acted |
| `RECEIVED` | Received per channel semantics | Completed |
| `ACCEPTED` | Vendor accepts scoped processing | Data rectified/deleted |
| `IN_PROGRESS` | Currently executing | All targets finished |
| `APPLIED` | Applied at an activity/target | All copies and subprocessors finished |
| `VERIFIED` | Checked within defined scope and method | Zero copies exist anywhere |
| `REJECTED` | Not accepted for execution as requested | Instruction automatically lawful or unlawful |
| `NEEDS_REVIEW` | Legal, technical, or scope issue | Processing can proceed unrestricted |
| `CANCELLED` | Workflow halted per decision | Already-completed operations reversed |
| `EXCEPTION_RECORDED` | Exception reviewed and logged | All obligations waived |

### 8.2. Distinct Timestamps

Separate `requested_at`, `approved_at`, `received_at`, `effective_at`, `applied_at`, and `verified_at`. Operational effective times may **differ from when the vendor receives notice**; define rules for network loss, retries, and late events.

## 9. Versioned Processing Instruction Template

An instruction should be explicit enough for operators and downstream systems to verify. The YAML below is an **educational illustration**, not a legal document or approved configuration:

~~~yaml
instruction_id: PI-EXAMPLE-20261130-042
instruction_version: "1.0"
issued_by:
  legal_entity_ref: controller_entity_approved_ref
  authorized_role: privacy_rights_owner
  approval_ref: APPROVED_DECISION_REQUIRED

processor:
  legal_entity_ref: analytics_processor_contract_party
  service_ref: insightcloud_course_analytics
  dpa_ref: DPA_EFFECTIVE_VERSION_REQUIRED

processing:
  processing_activity_id: optional_course_analytics
  purpose_id: optional_product_analytics
  action: STOP_FUTURE_PROCESSING_AND_REVIEW_DATA
  subject_scope_ref: restricted-subject-reference
  tenant_scope_ref: school-a
  data_categories:
    - lesson_event
    - analytics_profile
    - derived_features
  approved_destinations:
    - vendor_primary_region
  permitted_subprocessors_ref: APPROVED_SUBPROCESSOR_LIST

conditions:
  reason_ref: approved_withdrawal_and_rights_review
  effective_policy_version: "2026.11"
  no_secondary_use: true
  include_pending_queue_and_derived_data_review: true
  handling_of_existing_data_ref: APPROVED_LEGAL_DECISION_REQUIRED
  retention_exception_ref: null

execution:
  request_channel: authenticated_vendor_api
  idempotency_key: instruction-scope-revision-042
  requires_outcome_per_target: true
  evidence_reference_required: true
  deadline_ref: CONTRACT_AND_LAW_BASED_DEADLINE
  on_conflict_or_illegal_instruction: ESCALATE_AND_HOLD

evidence:
  expected_states:
    - RECEIVED
    - ACCEPTED
    - APPLIED
    - VERIFIED
  prohibit_raw_personal_payload_in_shared_log: true
~~~

**Do not infer that `STOP_FUTURE_PROCESSING_AND_REVIEW_DATA` automatically equals a deletion right.** Handling historical data, retention, and exceptions requires separate determination under law and actual purpose.

### 9.1. Instruction ID and Idempotency

A retried API call must not spawn duplicate executions or corrupt prior results. Bind idempotency keys to **instruction, tenant, scope, and revision**; prevent other parties from reusing keys to probe records.

### 9.2. Versioning and Effective Dates

If instruction `v2` narrows permitted outbound data, jobs running under `v1` need clear rules on whether they remain valid or must adopt the new version. Never store only the final PDF and erase applied history.

## 10. Data Contracts Bridge Instructions to Engineering

DPAs set obligations; **data contracts** let systems enforce concrete fields and flows.

| Component | Example | Effect |
| --- | --- | --- |
| `processing_activity_id` | `course_progress_reporting` | Links activity to processing register. |
| `purpose_id` | `course_management` | Distinguishes purpose from marketing/other analytics. |
| `event_schema_version` | `2.1` | Detects field additions. |
| `allowed_fields` | course category, completion bucket | Minimizes transmitted data. |
| `prohibited_fields` | tokens, private notes, precise GPS | Blocks unnecessary data. |
| `subject_scope` | learners in approved tenant/class | Prevents pulling all accounts. |
| `approved_recipient` | DPA processor vendor | Bounds destination. |
| `retention_policy_ref` | separate raw/derived retention | Links lifecycle. |
| `rights_interface` | deletion/reconciliation API | Executes rights and instructions. |
| `audit_requirements` | status, policy version, outcome | Scoped accountability. |

### 10.1. Blocking Schema Drift

When a vendor SDK adds `device_fingerprint` or `raw_email` to events, the DPA does not physically block the new payload. Enforce **collector allowlists, outbound tests, and change reviews**.

### 10.2. Never Let Vendors Self-Assign Purposes

An event stamped `purpose_id=security_monitoring` does not legitimize a vendor using it for ads. Purposes must be set by the organization and verified against **each recipient's actual behavior**.

### 10.3. Instruction Validation Pseudocode

~~~text
function dispatchProcessingInstruction(actor, instruction):
    requireAuthenticatedAuthorizedIssuer(actor)

    contract = loadEffectiveContract(instruction.processorRef)
    activity = loadApprovedProcessingActivity(instruction.activityId)
    scope = resolveAuthorizedScope(instruction.scopeReference)

    if not issuerMayInstruct(actor, contract, activity, scope):
        return DENIED_UNAUTHORIZED_ISSUER

    if not instructionMatchesApprovedPurposeAndData(
        instruction, activity, contract
    ):
        return NEEDS_PRIVACY_LEGAL_REVIEW

    if not recipientsAndSubprocessorsAreApproved(instruction):
        return BLOCKED_UNAPPROVED_RECIPIENT

    persisted = createVersionedInstructionWithIdempotency(instruction)
    sendThroughApprovedChannel(persisted.reference)
    return DISPATCHED_NOT_YET_APPLIED
~~~

This is **pseudocode** and does not replace legal assessment or subject verification. `DISPATCHED` does not mean the vendor received or executed it.

## 11. Security and Confidentiality Duties of Processor Personnel

A processor handling personal data must control **which people and systems gain access**. A company-level NDA does not restrict individual employee permissions.

### 11.1. Items to Assess

- Identity and authentication of vendor/support staff.
- Roles, need-to-know, tenant isolation, and field/record-level authorization.
- Encryption in transit and at rest where appropriate, key management, and decryption rights.
- Expiry of service accounts, API keys, JIT, and break-glass access.
- Logging/auditing free of raw secrets or excess data.
- Segregation of duties for exports or high-risk access.
- Vulnerability management, patching, backup/restore, and test environments.
- Joiner–mover–leaver processes and revoking access when vendor staff switch duties.
- How real data are treated in debugging or proprietary AI/analytics.
- Conditions for remote access and support subprocessors.

### 11.2. “Encryption at Rest” Is Insufficient

If vendor admins can decrypt and export every profile without a task justification, encryption does not prevent insider abuse. **Privacy** requires bounding purpose, data scope, and verifiability at both organizational and technical layers.

### 11.3. Do Not Demand Excessive Evidence

The controller may need security compliance evidence, yet does not inherently need other customers' raw logs, vendor employee passwords, or all network internals. Use **proportionate evidence, redaction, and secure channels**.

## 12. Managing Subprocessors

A processor may engage multiple supporting entities: cloud, email delivery, observability, support tooling, AI hosting. If data traverse them, establish **processing roles and authorization conditions**.

Under GDPR, **Article 28(2)** requires prior written authorization (specific or general) before a processor engages another processor; under general written authorization, the processor must inform the controller of intended changes so the controller has the opportunity to object. **Article 28(4)** addresses flowing down essentially equivalent data protection obligations to the subprocessor and the initial processor's remaining liability to the controller.

### 12.1. Subprocessor Register

| Field | Meaning |
| --- | --- |
| Legal entity and service name | Who actually participates? |
| Specific service | Cloud storage, queue, error monitoring, email… |
| Data categories | Identifiers, progress, events, logs, content… |
| Role and purpose | Processing on behalf of which activity? |
| Processing/transfer locations | Storage, access, and relevant transfer conditions |
| Effective dates | When start/end occurred |
| Approval conditions | Specific/general authorization, review/objection where applicable |
| Flow-down obligations | Security, rights support, incidents, deletion/return |
| Owner and evidence | Who monitors, checks, and reconciles? |

### 12.2. New Subcontractors Must Not “Hide Behind APIs”

If a vendor switches logging tools to a new provider receiving events with IPs and user IDs, that may be a **processing change** requiring review. A vague release note saying “improved diagnostics” does not prove boundaries stayed intact.

### 12.3. Change Notification Mechanisms

Contracts should define notification channels, required contents, reasonable review windows, recipients, objection rights/conditions, fallback options, and when changes take effect. Timelines must follow law and contracts rather than assuming one universal figure.

### 12.4. Accountability Does Not Vanish After Adding a Subprocessor

When a subprocessor fails to delete per an instruction, the primary processor cannot automatically close the case citing “task forwarded.” **Chain-level reconciliation** is required per actual obligations.

## 13. Cross-Jurisdictional Transfers and Remote Access

Part of a DPA may state where data are stored, yet **international transfer conditions** may require separate legal assessment.

### 13.1. Separate Three Questions

1. **Where are data stored?** DB, backup, queue, and vendor regions.
2. **Who can access from where?** Admin support, on-call, subprocessors, monitoring tools.
3. **Which transfer rules and conditions apply?** Mandatory mechanisms/assessments depending on jurisdiction, data types, roles, and actual processing.

Selecting a cloud region does not prove all access and subprocessors remain inside that region.

### 13.2. GDPR Example

Where GDPR's third-country transfer rules apply, examine **Chapter V** and appropriate transfer mechanisms (potentially including adequacy decisions, appropriate safeguards like SCCs, and contextual supplementary measures). **An Article 28 DPA does not replace transfer mechanisms.**

### 13.3. Vietnam Example

Check conditions, procedures, obligations, and filings under **currently effective Vietnamese law**, which can differ substantially from GDPR. Never conclude all duties are met merely from “signed SCCs” or “selected a server in Vietnam.”

## 14. Processing Limits and Processor Data Reuse

Processors must act within the relationship and applicable obligations, never opening purposes like **AI training, advertising, data sales, or proprietary product analytics** merely because data sit in their systems.

### 14.1. Vendor-Proposed Purposes Requiring Contractual Clarity

| Vendor-Proposed Purpose | Question |
| --- | --- |
| Deliver the purchased service | What minimal data serve the task? |
| Service reliability/security | Is there separate processing, separate retention, and proper conditions? |
| Vendor's own product analytics | Is this still on-behalf processing? Who decides and on what legal basis? |
| AI model training or improvement | Why does the vendor keep raw inputs/outputs/embeddings? Valid authority or conditions? |
| Marketing/cross-customer insights | Does this disclose or reuse beyond purpose? |
| Sharing with subcontractors | Are authorization and flow-down duties met? |
| Generating aggregated statistics | Is it genuinely unlinkable to individuals? Who verifies and proves it? |

### 14.2. When a Vendor Independently Decides Purposes

If a processor decides to use data for its own purposes, **re-evaluate roles and legal consequences**. Under GDPR, Article 28(10) addresses a processor determining purposes and means beyond its role, treating it as a controller for that processing—which **does not make violating instructions lawful**.

### 14.3. De-Identification Does Not Automatically Authorize Reuse

Hashing emails, replacing IDs with tokens, or creating embeddings does not prove data are anonymous. Assess **linkability/re-identification risk** and auxiliary data held by the vendor.

## 15. Deployment-Time Instructions: Who Can Change What?

A minor product change can expand data sent to a vendor:

- Adding `device_id` to an event.
- Enabling SDK autocapture.
- Adding a consumer feeding training data to marketing.
- Sending raw video/audio to an AI service.
- Extending raw log retention.
- Enabling cross-region backups.
- Granting vendor support full-tenant access.

Enforce **change control** so a quiet merge request never becomes an out-of-scope processing instruction.

### 15.1. Change Classification

| Type | Example | Workflow |
| --- | --- | --- |
| Scope-preserving | Job performance optimization; no new data/recipients | Engineering review and appropriate tests. |
| Schema change, same purpose | Adding needed diagnostic field | Necessity review; update data contract/DPA annex if needed. |
| New recipient/region | Adding observability subprocessor | Legal, subprocessor/transfer, technical review. |
| Expanded purpose | Using data for marketing/AI training | Re-assess roles, conditions, transparency/choice, contracts. |
| Extended retention | Keeping raw logs longer | Review purpose, duties, and impact; update policies. |
| Rights-function change | Modifying deletion or access support APIs | Test DSARs, vendor obligations, evidence. |
| Termination | Ending service or switching vendor | Exit/deletion/return, continuity, verification. |

### 15.2. Review Triggers

Do not rely solely on people remembering to notify Privacy. Connect:

- Pull requests tagged with `processing_activity_id`.
- Schema registries detecting new fields.
- Cloud/network inventories detecting new endpoints.
- Vendor/subprocessor notifications.
- Contract renewals/terminations.
- Security incidents/findings.
- Failed DSARs or data found outside the data map.

## 16. Data Subject Rights: How Must Processors Assist?

A learner requests access, rectification, or deletion. In a controller–processor model, the processor typically assists the decision-making party under applicable obligations and contracts.

### 16.1. Chain of Responsibility

~~~mermaid
sequenceDiagram
    participant U as Data Subject
    participant C as Decision-Making Party
    participant I as Instruction Registry
    participant P as Processor
    participant S as Subprocessor
    participant V as Verification / Response

    U->>C: Submit data request
    C->>C: Verify and assess rights/scope
    C->>I: Approve scoped instruction
    I->>P: Instruction ID + purpose + target
    P->>P: Verify contract and conditions
    P->>S: Task per authorization if applicable
    S-->>P: Outcome + per-target evidence
    P-->>I: Applied / exceptions / evidence
    I->>V: Reconcile scope and state
    V-->>C: Scoped conclusion
    C-->>U: Appropriate response
~~~

The accountable party **cannot skip verification merely because the processor returned “success”**; verify what success means, which sources were processed, and what exceptions remain.

### 16.2. Do Not Let Processors Unilaterally Decide Every Exception

If a vendor claims certain data must stay due to its own obligation or legal ground, **classify roles, grounds/exceptions, and communication mechanisms** per law/contract. Never delete when prohibited, nor hold indefinitely without basis.

### 16.3. Identity Verification and Access Rights

Do not forward full identity documents to every subprocessor just to execute a rights request. The accountable party should verify appropriately, then use **scope references and secure protocols** when dispatching instructions.

## 17. Consent/Choice Withdrawal and Halting Processing Across Vendors

When optional activities rely on consent, if a user withdraws, **toggling a UI switch alone** does not prove processing stopped.

### 17.1. Points to Check

- Have SDKs and clients stopped collecting/sending appropriately?
- How are offline-buffered events handled under rules?
- Do collectors/workers recheck conditions at processing time?
- Has the vendor received a stop-processing instruction?
- Have subprocessors been updated?
- How must legacy and derived data be handled per law and purpose?
- Is state propagated across devices/accounts within scope?
- Is there `APPLIED` evidence, not just `ACCEPTED`?

### 17.2. Separate Three Decisions

1. **Halt future processing** per purpose.
2. **Handle existing data** per legal basis, retention, and applicable rights.
3. **Reconcile state** across vendors/subprocessors, backups, and derived data per conditions.

Never collapse all three into a single `deleteUser()` call and claim every obligation is met.

## 18. Personal Data Incidents: Establish Coordination Channels Beforehand

Contracts should define how processors inform and assist accountable parties on **personal data incidents**.

### 18.1. Items to Define

| Topic | Example Content |
| --- | --- |
| **Emergency channel** | 24/7 security/privacy contact or appropriate on-call schedule. |
| **Trigger** | Which situations require reporting/discussion—not only confirmed breaches. |
| **Initial facts** | Time of awareness, systems, potentially affected data, active measures. |
| **Continuous updates** | As investigation uncovers facts, who receives updates? |
| **Containment** | Who holds authority to block accounts, endpoints, subprocessors, or exports? |
| **Evidence** | Audit metadata, timeline, scope, appropriate chain of custody. |
| **Obligation analysis** | Which party bears legal duty to assess and decide notifications/reports? |
| **Remediation** | Patches, configs, key rotation, retests, vendor outcomes. |
| **Subprocessors** | How facts and support are gathered from downstream links. |
| **Review** | Lessons learned, risk assessment, DPA/instruction updates. |

### 18.2. Never Wait for 100% Certainty Before Communicating

Contracts and playbooks can specify preliminary notices updated as facts emerge, aligned with applicable obligations. Do not wait until the vendor is 100% done investigating before informing the accountable party.

### 18.3. Distinguish Obligations by Role

Under GDPR, the processor's duty to notify the controller upon becoming aware of a personal data breach and the controller's assessment/reporting duties under Articles 33–34 have distinct structures. **Never mechanically impose a controller's SLA or duty onto a processor**, nor use internal agreements to waive statutory duties.

## 19. Retention, Deletion, and Return at End of Service

Contract termination is where data most easily linger in vendor accounts, backups, or test environments.

### 19.1. Outcomes to Define

| Outcome | Question |
| --- | --- |
| **Return** | Export in which format, to what completeness, over which channel? |
| **Delete** | Delete which data types, in which systems, by what milestone? |
| **Derived data** | How are individual-linked features, caches, and aggregates handled? |
| **Subprocessors** | Are downstream providers required to halt/return/delete correspondingly? |
| **Backups** | Are there retention exceptions, restore restrictions, and scheduled purge terms? |
| **Logs/evidence** | Are security/legal records retained appropriately? |
| **Access** | Are user/service/token/vendor console accesses still active? |
| **Test environments** | Have QA, notebook, and staging copies been inventoried? |
| **Verification** | What evidence confirms completion, and what limits remain? |
| **Exit continuity** | How do learners retain necessary access and service continuity? |

Under GDPR Article 28(3)(g), contracts require **deleting or returning all personal data at the controller's choice after processing services end**, and deleting existing copies unless applicable law requires storage. Check exact clause wording and applicable law.

### 19.2. Backups Do Not Authorize Continued Use

If snapshots must be kept temporarily under backup policies or valid duties, protect them with narrow access, restrict reuse, and design restores not to reopen processing against newer states. Neither demand instant byte-by-byte erasure across all immutable backups nor cite “we have backups” to keep active data indefinitely.

### 19.3. Define Evidence Levels

- `RETURN_PACKAGE_CREATED`: export bundle built.
- `RETURN_DELIVERED`: transmitted via approved channel.
- `DELETE_REQUESTED`: deletion instruction sent.
- `DELETE_APPLIED_AT_PRIMARY`: applied in primary system.
- `SUBPROCESSOR_CONFIRMED`: scoped confirmation obtained.
- `BACKUP_POLICY_APPLIED`: backups governed by defined lifecycle.
- `VERIFICATION_COMPLETED`: reconciled within known scope.

**No single “deleted everywhere” state automatically fits every architecture.**

## 20. Handover Records and Migration to a New Vendor

Switching vendors creates a window where **two processors hold data simultaneously**. Old contracts, new contracts, and instructions must control timing for:

1. When the new party is permitted to receive data.
2. When the old party stops regular processing.
3. Which data are returned/transferred and in what format.
4. Which people/systems hold export/import permissions.
5. Business-retained data, copies, and retention rules.
6. How open DSARs, withdrawals, and incidents transfer ownership.
7. When migration is accepted as successful.
8. When old accounts/permissions are revoked.
9. Fallback recovery if migration fails.
10. Evidence confirming decisions.

### 20.1. Avoid “Nobody Is Accountable” Windows

If a deletion request arrives on migration day, clarify **which party executes across old sources, new systems, and backups**. Never cite an expired old contract to drop in-flight cases.

### 20.2. File Transfer Does Not Prove Authority

A CSV moved from an old vendor to a new one may hold more fields than the current purpose requires. Apply data minimization, contract schemas, recipient verification, and secure channels—not just “we had export permission.”

## 21. Pre-Signature Vendor Assessment: Test Execution Capability

A long paper checklist does not guarantee a vendor can properly fulfill rights. Ask about **operational capability along the data flow**.

### 21.1. Technical Questions

- Which metadata does the vendor auto-collect when SDK/API initializes?
- Are tenants and per-customer keys/instructions isolated?
- Can fields and regions be restricted at the collector?
- Can secondary use, training, or advertising be disabled where scope requires?
- Are there APIs or workflows to halt/rectify/delete/export data?
- When an API returns Accepted, what are the semantics of Applied/Verified?
- Can evidence cover systems, replicas, backups, and subprocessors?
- Are retention limits enforced on raw logs, backups, and derived data?
- During incidents, what contact channels and practical reporting speeds apply?
- Are independent assessments/assurances available with exact scope?
- Do subprocessor changes provide clear enough notice to decide?
- On termination, can data be returned in usable form and copies handled?

### 21.2. Risk Tiering

A vendor processing only large-cohort aggregated metrics differs from one receiving video, individual grades, or children's learning history. Scale review depth by **data types, volume, linkability, purpose, individual impact, and access permissions**, not contract dollar value.

### 21.3. Limits of Certifications

Certifications or audit reports support control reviews, yet check **scope, period, exceptions, services, and subprocessors**. Never treat a cloud provider's certificate as proof that the application layer minimizes fields or that DSAR APIs work.

## 22. Audits, Evidence, and Vendor Information Rights

A contract may require a processor to supply information needed to demonstrate compliance and allow/contribute to audits under applicable law. To make this work, both sides must agree on **claims to verify** and **suitable evidence**.

### 22.1. Evidence Matrix

| Claim | Useful Evidence | Still Needs Checking |
| --- | --- | --- |
| Receives only approved fields | Data contracts and outbound payload tests | Does SDK/collector auto-add metadata? |
| No other-purpose reuse | Terms, configs, access controls, monitoring | Any secondary use, derived data, or new subprocessors? |
| Vendor staff access restricted | IAM policies, access reviews, JIT logs | Admin bypasses and shared accounts? |
| Processing halted post-instruction | API outcomes, consumer/SDK tests | Queues/batches/backups and late events? |
| DSARs supported | Per-destination task/results | Accepted vs. Applied; open exceptions? |
| Retention enforced | TTL configs, job results, reconciliation samples | Raw logs, derived stores, and backups? |
| Subprocessors governed | Registers, change notices, flow-down evidence | Actual regions, services, and timing? |
| Incidents coordinated | Timelines, contact tests, drill outcomes | Real responsiveness during live events? |
| Exit/deletion complete in scope | Return packages, deletion statements, reconciliation | Out-of-scope copies or valid retention exceptions? |

### 22.2. Avoid Context-Free Screenshots

A screenshot showing “retention 30 days” may exclude production raw logs or exports created before the setting changed. Require **version, environment, source, period, owner, and limits**.

### 22.3. Protect Privacy During Audits

An audit is not a license for a controller to download all other customers' records from a vendor. Prefer reports, controlled samples, redaction, restricted access, and evidence references.

## 23. Managing Changes to Contracts and Instructions

Contracts are living documents across multi-year lifecycles. Review when features, laws, or processors change.

### 23.1. Key Triggers

| Trigger | Mandatory Review Scope |
| --- | --- |
| Adding a purpose | Roles, basis, notice/choice, new DPA and instructions |
| Adding data categories | Necessity, sensitivity, schema, retention |
| Adding a subprocessor | Authorization, flow-down, processing region, risk |
| Changing storage/remote access | Data transfer conditions and corresponding safeguards |
| Changing AI algorithms | Data reuse, model training, outputs, rights, DPIA if needed |
| Changing retention or backups | Historical data, rights, policies, and evidence |
| Changing DSAR APIs | Semantics, SLA, outcomes, idempotency, replay |
| Contract renewal | Roles, service changes, evidence, current obligations |
| Legal/policy changes | Gap assessment, updated terms and workflows |
| Vendor incident | Measures, notifications, accountability, recurrence risk |
| Service termination | Return, deletion, access revocation, verification |

### 23.2. Versioned Contracts Do Not Automatically Update Systems

Updating DPA v3 does not reconfigure SDK v2 or a migration job. Use **change tickets linking clauses → controls → evidence**, rather than merely uploading a signed PDF.

## 24. Handling Unclear, Conflicting, or Potentially Unlawful Instructions

A processor should not execute vague requests like “pull all learner data for analysis” without knowing purpose, source, and conditions.

### 24.1. Situations Requiring Pause/Clarification

- Sender lacks authority or is unauthenticated.
- Instruction exceeds contract scope.
- New purpose has not been assessed.
- Instruction asks to transfer data to an unapproved recipient/subprocessor.
- Deletion request conflicts with an identified retention duty.
- Subject scope is too ambiguous to pinpoint the exact target.
- Another tenant's data were mistakenly included.
- Two instruction revisions conflict.
- Indications that the instruction conflicts with applicable regulations.

### 24.2. Duty to Flag Problematic Instructions

Under GDPR Article 28(3)(h), the processor must **immediately inform the controller if, in its opinion, an instruction infringes the GDPR or other Union or Member State data protection provisions**. Exact handling depends on wording and applicable law; never assume a processor may invent new purposes or bypass safeguard duties.

### 24.3. Do Not Override Legal Risk via Tickets

A Product-approved ticket does not make processing or transfers lawful. Require proper specialist consultation and authority rather than letting a manager's signature act as a universal hard-stop override.

## 25. RACI for Controller–Processor Relationships

The table below illustrates **internal work responsibilities**. It does not alter each legal entity's statutory liability.

| Deliverable | Illustrative Accountable (A) | Responsible (R) | Consulted/Informed |
| --- | --- | --- | --- |
| Legal role and scope analysis | Processing Owner | Privacy + Legal | Product, Vendor Management |
| Activity record / data map | Processing Owner | Data Owner + Engineering | Privacy, Security |
| Processor evaluation and selection | Vendor Relationship Owner | Procurement + Security + Privacy | Legal, Product |
| Finalize/sign DPA and required terms | Authorized Contract Owner | Legal + Vendor Management | Privacy, Processing Owner |
| Issue scoped instructions | Authorized Processing Owner | Privacy Operations + Service Owner | Legal as needed |
| Enforce API/data contracts | Engineering Owner | Engineering + Platform | Privacy, Security |
| Monitor subprocessors and regions | Vendor Relationship Owner | Vendor Ops + Privacy | Legal, Security |
| Execute subject rights across vendors | Privacy Rights Owner | Rights Coordinator + Service Owners | Legal, Vendor Ops |
| Coordinate processor incidents | Incident Owner | Security + Privacy + Vendor Ops | Legal, Processing Owner |
| Verify deletion/return on exit | Data/Processing Owner | Operations + Vendor Coordinator | Privacy, Legal |
| Review evidence and findings | Compliance/Control Owner | Reviewer + Service/Vendor Owners | DPO where appointed and applicable |

### 25.1. One Person May Hold Multiple Roles, Yet Check Conflicts

In smaller organizations, one person might act as both Product Owner and vendor manager. For sensitive decisions, apply proportionate independent review; a DPO (where required/appointed) must not become the decision-maker for all purposes they are meant to oversee.

### 25.2. Who Is Accountable When a Vendor Fails to Respond?

Designate an **internal A for coordination and escalation**, even when the processor bears contractual execution duties. Never treat “vendor received task” as workflow completion.

## 26. Pre-Deployment Processor Evaluation Template

This table can serve as a discussion worksheet:

| Item | Verification Question | Required Outcome |
| --- | --- | --- |
| Role | Does vendor process on behalf or have independent purposes? | Reviewed role assessment |
| Purpose | Are all activities and secondary uses described? | Purpose/instruction scope |
| Data | Fields/raw/derived, sensitive groups, and children? | Data inventory and minimization |
| Contract | Appropriate terms for law and service? | Effective DPA/terms |
| Instructions | Who sends/accepts, channel, versioning, conflicts? | Instruction governance |
| Subprocessors | List, changes, authorization, flow-down? | Register and change workflow |
| Data transfers | Storage/remote access locations and mechanisms? | Assessment/terms where needed |
| Security | IAM, authorization, encryption, logging, backups? | TOMs and evidence |
| Consent/choice | If choice-dependent, how are SDKs/workers halted? | Enforcement tests |
| Rights | APIs/processes for access/rectification/deletion/restriction? | DSAR tests and outcome semantics |
| Retention | Raw logs, derived data, backups, test copies? | Retention/cleanup evidence |
| Incident | Contacts, escalation, disclosures, investigation support? | Playbook/drill results |
| Exit | Return, delete, key revocation, evidence? | Exit/migration plan |
| Monitoring | Ongoing audits/assurances and owner reviews? | Control assessment |
| Feasibility | Does each duty have an endpoint, executor, milestone, and evidence source? | Operational acceptance criteria |

Do not treat a worksheet filled with “Yes” answers as proof of compliance. **Verify answer substance and scope.**

## 27. Processing Contract and Instruction Test Matrix

| Test Case | Expectation |
| --- | --- |
| Unauthorized account sends instruction | Rejected; no task dispatched |
| Instruction targets another tenant | Blocked even if actor holds valid API token |
| Event field exceeds allowlist | Collector/vendor integration blocks or quarantines |
| Vendor emits events to new endpoint | Change detected and reviewed before permitting |
| SDK starts collecting before choice conditions | No collection/transmission until mandatory conditions met |
| `WITHDRAW` newer than old `GRANT` | Does not process under stale revision |
| Old queue job replayed after purpose halted | Rechecks policy/choice per design |
| Reuse idempotency key across tenants | No state/instruction leakage |
| Vendor API returns `202 Accepted` | Not automatically marked Applied/Verified |
| Processor uses unapproved subprocessor | Blocked/evaluated per authorization and conditions |
| Subprocessor moves data to new region | Triggers transfer/terms review |
| Vendor keeps raw data past retention | Detected via evidence/checks and remediated |
| Valid profile deletion request | Per-destination outcome and exception handling |
| DSAR record returned to wrong person | Scope and recipient verified per workflow |
| Processor reports incident | Intake channel, timeline, minimal data, escalation active |
| Vendor only says “no incidents” | Not assumed safe if evidence conflicts |
| Contract expires while token still active | Revoke access; block out-of-scope processing |
| Contract v2 narrows purpose while app runs schema v1 | Drift detected; non-conforming path blocked |
| Primary DB exit succeeds | Reconcile caches, derived data, subprocessors, backup policy |
| Backup restored from before withdrawal | Does not resurrect optional processing against current state |
| Vendor sends subprocessor change notice | Routed to authorized owner and reviewed |
| Legal hold / retention exception | Proper decision, scope, and expiry; no arbitrary deletion |
| Export instruction includes others' data | Row/field authorization checked prior to delivery |
| Processor audit log holds raw payload | Data minimized, access-restricted, bounded retention |
| Instruction edited after approval | Revision/audit integrity preserved; no silent overwrite |
| DPA includes clause yet engineering not built | Control not marked effective; finding and owner opened |
| Sample audit report outdated | Version/time/scope reviewed; never auto-marked PASS |
| Switching vendors mid-open DSAR | Handled and reconciled across both old and new systems |

### 27.1. Test Evidence

Tests should record **contract/instruction/schema version, scope, environment, target system, expected/actual, timestamp, owner, and limitations**. Never log full personal profiles just to prove a test ran; use synthetic data or scoped references when possible.

### 27.2. Never Mark Effective from Contract Alone

`CONTRACT_SIGNED`, `INSTRUCTION_DISPATCHED`, and `CONTROL_VERIFIED` are three separate states. Privacy reviews must never merge them into one checkbox.

## 28. End-to-End Scenario: Engaging a Learning Analytics Service

### 28.1. Context

LearningHub processes learner progress for enterprise customers `School-A` and `School-B`. Product wants to use `InsightCloud` to produce aggregated reports.

Proposed flow:

~~~text
Learning service
  -> event collector
  -> analytics topic
  -> InsightCloud API
  -> analytics raw store
  -> aggregated reporting
  -> customer dashboard
  -> retention / rights / exit workflows
~~~

Initially proposed fields:

- `tenant_id`.
- `learner_id`.
- `course_id`.
- `lesson_completed_at`.
- `device_id`.
- `full_email`.
- `learning_activity_history`.

### 28.2. Necessity Analysis

The real need is reporting completion rates per course and period. Fields like **full email, device ID, and detailed click histories** may be unnecessary for the final output. Metrics can be computed near the source, sending only controlled aggregates while assessing small-group re-identification risk.

### 28.3. Role Analysis

Before signing, clarify:

- Which reporting purposes does `School-A` decide?
- In what scope does LearningHub process progress under customer instructions?
- Does LearningHub decide any separate analytics purposes itself?
- Does InsightCloud act solely on behalf, or does it claim product improvement/training purposes?
- Which party bears notice, rights, and risk assessment responsibilities?
- Which subprocessors and processing regions participate?

**Never conclude roles merely from the label “Analytics Vendor.”**

### 28.4. Document Suite to Prepare

| Document | Content to Finalize |
| --- | --- |
| Role assessment | Roles per activity |
| Purpose/legal review | Processing conditions and purpose boundaries |
| Processing schedule | Data types, subjects, activities, duration |
| DPA/terms | Processing duties, security, subprocessors, DSAR, incidents, exit |
| Subprocessor/region register | Recipients, locations, change mechanisms |
| Technical data contract | Event allowlist, destination, retention |
| Instruction governance | Issuers, channels, versions, approvals, outcomes |
| Privacy risk assessment | Individual risks, mitigations, DPIA/PIA where needed |
| Tests/evidence | Network, SDK, API, vendor, rights, deletion, restore |
| Exit plan | Return/delete, key/access revocation, evidence |

### 28.5. Illustrative Activity Instruction

Instructions may state:

- Process only approved events for `course_progress_reporting`.
- Do not receive emails or device fingerprints in aggregated reporting flows unless needed and assessed.
- Never use learner data for marketing or proprietary model training outside approved conditions.
- Never add subprocessors/regions outside the authorization mechanism.
- Enforce agreed retention on raw and derived data.
- Support halting, access, rectification/deletion per scope, law, and contract.
- Return per-task outcomes/evidence; notify immediately on conflicts or incidents per mechanism.
- On termination, execute return/deletion and reconcile.

### 28.6. Post-Integration Discovery

A network test discovers the SDK also transmits `device_fingerprint` and IP metadata to InsightCloud. The DPA says “vendor receives only minimal data,” yet the data contract never listed this field.

This is a **gap between obligation and execution**. Actions needed:

1. Verify where it originated and which data moved.
2. Assess purpose, roles, impact on individuals, and processing duties.
3. Block out-of-scope fields/flows as needed.
4. Check whether the vendor stored or used those metadata.
5. Fix the SDK/collector and field allowlist—do not rewrite the DPA just to legitimize past behavior.
6. Check whether rights/retention requests were affected.
7. Retest and record fresh evidence.
8. Update findings and relevant disclosures where duties apply.

### 28.7. Learner Deletion Request

A customer sends a deletion instruction for learner `L-24` after verifying rights and exceptions. The vendor returns `202 Accepted`, then `APPLIED_AT_RAW_STORE`. The vendor's warehouse still holds an aggregate potentially linkable to the learner, and backups retain snapshots under scheduled TTL.

Do not mark `VERIFIED_ALL_TARGETS` merely because the raw store deleted the record. Identify **sources, copies, derived data, retention conditions, and verification limits**, reporting status accurately.

### 28.8. Changing Vendors

One year later, LearningHub retires InsightCloud for an internal solution. Required steps:

- Stop new outbound flows at the right milestone.
- Revoke vendor API keys and permissions.
- Return needed data per instructions/contract.
- Reconcile deletion at the vendor and subprocessors.
- Handle logs, derived data, and backup exceptions.
- Keep open DSAR/incident records assigned to owners.
- Retain minimal accountability evidence without keeping full raw exports indefinitely.

**Lesson:** a sound DPA must connect to **authorized instructions, data contracts, technical access controls, retention, and execution evidence**; otherwise clauses fail in real scenarios.

## 29. Practical Exercises

### Exercise A — Role Identification

For each case below, explain **what additional checks are required** before concluding controller / processor / joint controller / third party:

1. Cloud provider storing an encrypted database for LearningHub.
2. School using LearningHub to manage learner grades.
3. Email provider sending notifications per LearningHub's instructions.
4. Payment service carrying independent transaction obligations.
5. Analytics vendor generating reports for LearningHub while seeking to train its own model.
6. Two organizations jointly deciding the purpose of an inter-school research study.
7. An AI tool running strictly locally inside LearningHub-managed infrastructure.
8. An external contractor accessing logs via tickets without purpose authority.

**Hint:** never decide from industry sector or server location; inspect **who determines essential purposes/means and actual relationships per activity**.

### Exercise B — Drafting a Deletion Instruction

Scenario: `School-A` requests LearningHub to assist with deleting verified progress data for one learner under valid rights/scope. Two subprocessors and one backup region exist.

Design an instruction specifying:

- Issuer/mechanism and approval.
- DPA/processing activity/purpose scope.
- Target reference and data categories.
- List of destinations, subprocessors, and derived data.
- Retention/exception conditions to verify.
- Effective time and deadline policy.
- `RECEIVED/ACCEPTED/APPLIED/VERIFIED` states.
- Idempotency/retry and protection against stale instructions.
- Minimal evidence avoiding copying the full profile.
- Reporting approach if the vendor refuses or cannot verify backups.

### Exercise C — Spotting Contract Gaps

An addendum states:

> “The vendor protects customer data, complies with law, and deletes data on request.”

Identify at least ten missing items to specify, such as **subject matter/duration, nature/purpose, data types/subjects, instructions, personnel confidentiality, TOMs, subprocessors, rights, incidents, deletion/return, audits, processing locations, data contracts, and changes**. Distinguish statutory mandates from negotiated operational terms.

### Exercise D — Vendor SDK Change

A new SDK begins collecting `device_id`, IP, and screen data while using a new subprocessor in another country. The old DPA is unamended, yet Product wants to launch immediately.

Present:

1. What may have changed in purposes, data types, or recipients?
2. Why “the DPA is still active” is insufficient?
3. Which steps must pause, review, or open a change request?
4. How to inspect already-sent data and related duties?
5. Which tests/evidence must be added?
6. When a separate impact or transfer assessment is triggered?
7. Who is accountable for vendor reconciliation and individual rights?

## 30. Processing Contract and Instruction Checklist

### Role and Scope Identification

- [ ] Data map and role classification performed **per activity**, not one blanket label per vendor.
- [ ] Purposes, data categories, subjects, sources, recipients, retention, and locations defined.
- [ ] Legal bases/processing conditions and duties evaluated under applicable law.
- [ ] Processors distinguished from independent-purpose recipients and joint controllers where present.
- [ ] Secondary reuse, derived data, and proprietary AI/marketing checked.

### Contracts and Annexes

- [ ] Agreement clearly defines subject matter, nature, purpose, duration, data categories, and subjects.
- [ ] Obligation to process strictly on documented instructions within appropriate scope.
- [ ] Personnel confidentiality and appropriate technical/organizational measures included.
- [ ] Subprocessor authorization, change notice, and flow-down mechanisms established.
- [ ] Assistance workflows for data rights, security, incidents, and impact assessments included where needed.
- [ ] Deletion/return, audit support, and evidence provision scoped appropriately.
- [ ] Data transfer/regional conditions assessed separately where needed.
- [ ] Owners, versions, effective dates, precedence, and amendment mechanisms defined.

### Documented Instructions

- [ ] Issuers hold authority, scope, and verified channels.
- [ ] Instructions carry ID/version, purpose, action, data scope, recipient, and effective time.
- [ ] Excess data or identity documents omitted from instructions when references suffice.
- [ ] Clear status tracking for `RECEIVED/ACCEPTED/APPLIED/VERIFIED/EXCEPTION`.
- [ ] Idempotency, retries, revisions, and handling of conflicting/late instructions defined.
- [ ] Escalation path exists for vague, out-of-scope, or potentially unlawful directives.
- [ ] HTTP 202 or `ticket DONE` never treated as proof all targets completed.

### Enforcement Controls

- [ ] Data contracts specify purpose IDs, field allowlists, destinations, schemas, and retention.
- [ ] SDKs/collectors/APIs/consumers enforce processing bounds and detect schema changes.
- [ ] Vendor access strictly minimized, using JIT/break-glass where needed and periodic access reviews.
- [ ] No secondary use, AI training, or unapproved subprocessors outside assessed conditions.
- [ ] Tests cover outbound payloads, queues/retries, subject rights, vendor outcomes, and restores.
- [ ] Raw data, derived artifacts, logs, backups, and test copies governed across their lifecycles.
- [ ] Evidence specifies source, version, timestamp, and scope—not bare policy screenshots.

### Operations and Termination

- [ ] Internal A/R assigned for vendor relationships, incidents, rights, and exit.
- [ ] Tested contacts/escalation channels ready for incidents and urgent requests.
- [ ] Vendor/region/contract/schema changes trigger re-review and retesting.
- [ ] Exit plan covers return/deletion, access, keys, subprocessors, and backups on termination.
- [ ] Minimal evidence retained under restricted access and proper retention limits.
- [ ] Workflow resolves findings, retests, and runs risk/PIA/DPIA reviews when needed.
- [ ] Statutory accountability and data subject rights never fall through the cracks between parties.

## Reference Guidance

- **GDPR — Regulation (EU) 2016/679:** [Official text on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Read Article 4 on controller/processor definitions, Article 26 on joint controllers, Article 28 on processors/subprocessors and contracts, Article 29 on processing under instructions, Articles 32–36 on security/breaches/assessments, and Chapter V on transfers where applicable.
- **European Data Protection Board (EDPB):** [Guidelines and documents](https://www.edpb.europa.eu/), especially guidance on controller–processor concepts and party roles under GDPR.
- **European Commission:** [Standard Contractual Clauses and related info](https://commission.europa.eu/law/law-topic/data-protection_en); inspect applicability and official texts when GDPR transfer mechanisms are needed. **Do not confuse transfer SCCs with full DPA obligations.**
- **ISO/IEC 27001 and ISO/IEC 27701:** Reference for security management, supplier governance, privacy roles, accountability, and evidence; verify actual standard versions and scopes.
- **NIST Privacy Framework:** [NIST documentation](https://www.nist.gov/privacy-framework) on integrating privacy risk management into operations and external relationships.
- **Vietnam:** Check the Personal Data Protection Law No. **91/2025/QH15**, implementing decrees, and sector regulations in force at deployment time. Roles, instructions, processing/sharing, transfers, and incident duties must be evaluated under corresponding statutes.

**Note:** Legal examples and instruction templates above are educational illustrations, not legal advice or universal default clauses. Always check **applicable law, purposes, party roles, signed contracts, and live technologies**.

## Key Takeaways

**Contracts establish obligations; documented instructions clarify what the processor may do; controls and evidence show what actually happened.** Start with **activity-based role analysis**—never call every vendor a processor or treat a signed DPA as legitimizing new purposes. An accountable processing relationship needs **clear scope, authorized instruction issuers, bounded fields/recipients/retention, governed subprocessors, rights and incident coordination, and a termination return/delete plan**. Never conflate **dispatched – received – accepted – applied – verified**, especially across derived data, queues, backups, and subprocessors. Privacy by Design across organizational boundaries requires aligned **contracts, workflows, data contracts, technical controls, access permissions, and runtime evidence**; organizational accountability and data subject rights do not vanish when data move to third parties.
