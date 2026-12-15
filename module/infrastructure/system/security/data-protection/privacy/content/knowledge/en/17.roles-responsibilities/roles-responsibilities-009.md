# Separation of Duties in Approval and Execution

## 1. Why Should One Person Not Both Approve and Self-Execute Every Data Operation?

A privacy request can start very simply: “Export a copy of my personal data,” “Delete expired records,” “Grant a partner access to a dataset,” or “Enable a new analytics feature.” Yet these actions can alter human rights, disclose data to new recipients, or wipe critical evidence. If a single individual can **propose, self-approve, execute, and self-confirm success**, mistakes, conflicts of interest, or privilege abuse easily slip past unnoticed.

**Separation of Duties (SoD)** is a principle for designing responsibilities and permissions so that **potentially conflicting functions are never wholly controlled by a single actor within the same high-risk transaction or decision**. Requesters, assessors, authorized approvers, executors, verifiers, and monitors need role allocation proportional to risk, organizational size, and legal conditions.

Within the **Roles and responsibilities** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**, **Separation of Duties in Approval and Execution** operationalizes Privacy by Design: purpose specification, collection control, change approval, sharing boundaries, rights fulfillment, retention/deletion, and privacy impact assessment. It is a **governance and technical mechanism**, not merely an “Approved by” spreadsheet column.

**Example:** An engineer supports a learner’s data deletion request. The engineer may hold permission to run authorized jobs, yet should never thereby hold permission to **unilaterally pick which learner to delete, waive retention exceptions, self-approve broad scope, run bulk deletion jobs, and edit audit logs**. Sensitive requests require appropriate independent approval and verification checkpoints.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **initiator, assessor, approver, executor, verifier, and monitor**.
2. Explain SoD, **maker–checker**, least privilege, dual control, four-eyes review, and where they differ.
3. Design a **conflict-of-duties matrix** for risky personal data operations.
4. Apply SoD to **DSARs, data exports, data deletion, access grants, vendor sharing, retention updates, tracking launches, and AI**.
5. Define decision gates, approval evidence, and enforceable constraints on **who may do what, on which data, for which purpose, and when**.
6. Design **emergency/break-glass** workflows with temporary permissions, post-review, and anti-abuse controls.
7. Operate in small teams using **compensating controls**, automation, and independent oversight.
8. Test workflows, IAM permissions, async jobs, logs/audits, and responses to bypass attempts.
9. Connect SoD to **PIA/DPIA, transparency, data subject rights, retention, processor controls, and accountability**.

> **Legal scope:** GDPR illustrates principles of accountability, data protection by design/default, security, and the DPO role. Vietnamese law and other frameworks carry specific roles, duties, authorities, and workflows requiring reference to **currently effective statutes**. SoD is a risk-reduction practice, **not automatically a mandatory two-signature procedure for every operation under every law**. Nor should the DPO be assumed the final approver of all processing.

## 2. Essence of SoD: Separating Conflicting Privileges

A typical data operation involves these functions:

- **Request / Initiate:** State the need or submit a change request.
- **Assess:** Check purpose, basis, necessity, scope, consequences, and risk.
- **Approve:** Authorized party decides whether to proceed, within what scope, and under which conditions.
- **Execute:** Person or system applies changes, exports/shares/deletes data, or grants access.
- **Verify:** Confirm outcomes match approved scope without overreach.
- **Monitor / Audit:** Detect bypasses, abuse, drift, and perform periodic independent checks.

Every function need not sit in a separate department in all cases. What matters is **eliminating dangerous combinations of rights within one request**, backed by independent checks at material points.

### 2.1. Flow Illustration

~~~mermaid
flowchart TD
    A[Requester: states purpose/scope] --> B[Assessor: privacy/security/business]
    B --> C{Authorized party approves?}
    C -->|No| D[Return or deny with rationale]
    C -->|Yes| E[Lock scope, conditions, duration]
    E --> F[Authorized person or job executes]
    F --> G[Reconcile results against approved scope]
    G --> H[Independent audit and close case]
    G -->|Drift| I[Stop, revoke/recover, and handle incident]
~~~

**Principle:** Never alter scope post-approval while reusing the old signature. When scope, subjects, recipients, or risks change, the system must **re-evaluate per workflow**.

### 2.2. Approval and Execution Require Different Access Levels

Approvers generally need **purpose, basis, scope, and risk**, not raw data downloads. Executors may need bounded task execution rights, without permission to **alter approval policies**.

Sound design avoids handing broad data access to every reviewer merely because they sit in a workflow.

## 3. How SoD Differs From Dual Control, Four-Eyes, and Least Privilege

| Concept | Core Question | Example |
| --- | --- | --- |
| **Separation of Duties (SoD)** | Which tasks should one person not control end-to-end? | Sensitive access requesters cannot self-approve their own grant |
| **Maker–checker** | Does an independent person check/approve work prepared by another? | A prepares export list; B checks scope then approves |
| **Four-eyes principle** | Do at least two people review a risky decision? | Second reviewer inspects an extra-sensitive data package |
| **Dual control** | Does execution require two independent actors/privileges acting together? | Two separate roles authorize special decryption/export |
| **Least privilege** | Does each human/service hold minimum access for its task? | Operator runs jobs strictly for approved cases |
| **Need to know** | Must they view data content to perform their duty? | Approver views metadata, not medical records |
| **Just-in-time access (JIT)** | Is sensitive access granted strictly on demand with expiry? | Short-lived recovery privileges |
| **Immutable / tamper-evident audit** | Can executors erase or edit control trails? | Audit events ship to a separate restricted-access store |

These principles reinforce one another yet **are not identical**. Two signatures on a job fail if Signer B is just Person A’s secondary account. Good approvals still fail SoD if the executor can modify policies and purge audits.

### 3.1. “Two Accounts” Does Not Equal “Two Independent Humans”

An employee’s primary and admin accounts carry two technical roles yet **provide zero independent verification**. When SoD requires two distinct humans, mechanisms must link accounts to real identities and block self-approval.

### 3.2. “Two Departments” Fails If Controlled by Shared Interests

Roles may answer to one manager or share identical KPI pressures. Check **conflicts of interest, role-assignment powers, approver-editing powers, and bypass routes**, not merely org-chart boxes.

## 4. Think in Harm Scenarios Instead of Rubber-Stamping Everything

Two signatures are unnecessary every time a learner updates their nickname. Over-broad SoD slows rights fulfillment, pushes staff toward workarounds, or leads to permanent “special” bypass permissions.

Assess by **consequences to individuals** and **abuse potential**, for example:

| Activity | Threat | Suggested SoD Design |
| --- | --- | --- |
| Learner edits own UI language | Low, easily reversible | Self-service authn/authz, fitting audit |
| Learner downloads basic own profile | Bounded when authenticated and scoped | Subject-bound self-service, no default manual approval |
| Staff exports someone’s full sensitive data | High, leaks easily, hard to recall | Verified case, risk-based approval, separate pre-delivery reviewer |
| Sharing multi-person dataset with new partner | High, affects many people | Privacy/legal review, owner approval, bounded executor |
| Bulk deletion of production data | Potentially irreversible, breaks retention duties | Independent scope approval, bounded job, post-verification |
| Altering retention period | Increases retention or causes early deletion | Owner and privacy/legal assess conditions; implementation/verification split |
| Enabling tracking SDK for all users | Expands data beyond notices | Purpose/data-flow review and separate release gate |
| Granting admin access to PII stores | Large-scale unauthorized access risk | Asset owner approves, IAM executes, independent audit |
| Emergency access to protect safety/security | Time pressure | Conditional break-glass, temporary access, mandatory post-review |

**Key point:** Control rigor scales with **volume, sensitivity, irreversibility, new recipients, decision automation, or impact on rights**.

## 5. Spotting Conflicts via an SoD Conflict Matrix

An **SoD conflict matrix** maps function pairs that one individual should never hold together in a risky transaction.

| Function A | Function B | Core Conflict | Control |
| --- | --- | --- | --- |
| Propose export | Self-approve export | Self-legitimizing sharing | Block self-approval |
| Propose deletion | Self-approve bulk deletion | Out-of-purpose or wrong-scope deletion | Independent approver |
| Approve access | Self-grant/edit own role | Privilege escalation | Separate IAM admin and resource owner |
| Execute deletion | Edit/delete deletion audit | Concealing actions | Separate audit system, write-only logging |
| Deploy SDK | Self-decide no privacy review | Data creep | Release gates and data contracts |
| Manage vendor | Self-pick recipient and send data | Unreviewed sharing | Data owner/privacy review |
| Verify requester | Self-swap final recipient unchecked | Mis-delivery to wrong person | Recipient binding, independent review on risky cases |
| Author PIA | Self-approve excess residual risk | Obscuring design flaws | Authorized independent approver |
| Operator | Self-grant break-glass and wipe evidence | Abusing emergency access | JIT, audit outside operator control, post-review |

This matrix is a **starting point**; organizations must define transaction scopes, banned pairs, exceptions, owners, and enforcement. Staff may hold two roles org-wide yet **never combine both on the same transaction** where policy bars transaction-level conflicts.

### 5.1. Static vs. Dynamic SoD

- **Static SoD:** Prevents one account/person from holding two conflicting role sets simultaneously. For example, someone approving JIT requests cannot administer the audit platform.
- **Dynamic SoD:** One person may hold multiple roles when needed, yet **cannot propose and approve the same transaction**. For instance, a manager proposes changes in Project A while approving a peer’s proposal in Project B.

Dynamic SoD suits small teams, provided it is **enforced in workflows/backends**, not left to staff memory.

## 6. Distinguishing Organizational Functions From Statutory Data Roles

Never confuse workflow roles with **controller/processor** roles under personal data laws.

### 6.1. Statutory Roles of Processing Activities

- **Controller:** determines purposes and essential means within applicable law.
- **Processor:** processes on behalf of the controller per instructions, duties, and agreements.
- **Joint controllers:** co-determine under statutory conditions.
- **Independent controller:** holds own purposes/means within its operations.

Exact terminology and obligations must be judged under **applicable law**, not contract titles alone.

### 6.2. Internal Operational Roles

- **Business/process owner:** owns business goals and accepts conditions within authority.
- **Data owner / dataset owner:** governs usage scope, access, and data quality.
- **Privacy/legal:** advises and evaluates bases, rights, duties, and risks per assignment.
- **Security/IAM:** controls permissions, auth, audits, and technical incidents.
- **Engineering/data operations:** implements approved changes faithfully.
- **Support/privacy operations:** intakes requests and coordinates rights.
- **Compliance/audit:** independent evaluation and compliance monitoring.
- **DPO if present:** holds statutory role under applicable frameworks, emphasizing independence and avoiding conflicts of interest.

**An internal ticket approver does not automatically become the statutory controller.** Controller status attaches to entity-level purpose/means decisions and statutory duties; workflow approvals are internal governance.

## 7. Role of the DPO: Independent Advice, Not Default “Approve Everything”

Under GDPR, **Articles 38–39** establish the DPO’s position, safeguards, and tasks, including advising, monitoring compliance, advising on DPIAs, and cooperating with supervisory authorities where applicable. The DPO must be involved timely, supported adequately, and receive no instructions on performing tasks under Article 38.

### 7.1. Why Not Put the DPO in Charge of All Purpose Decisions?

If one person both **determines processing purposes/means** and carries duty to **independently monitor those decisions**, a conflict of interest emerges. Under GDPR, evaluate conflicts against DPO duties and Article 38(6).

A sound model separates:

- Business owner owns goals and decisions within authority.
- Privacy/legal/DPO consulted within scope, issuing assessments and warnings.
- Authorized governance leader accepts or rejects risk per policy and law.
- Engineering executes strictly within approved scope.
- Audit or fitting functions check independently.

**Never conclude** the DPO can never join internal approvals. The goal is **proper functional design, avoiding self-auditing one’s own decisions, and preserving statutory independence**.

### 7.2. DPO Advice Must Be Handled Responsibly

If a DPO flags risk yet authorized leadership proceeds anyway, require formal evaluation and documented rationale—never recording “DPO viewed” as proof the DPO bears liability for the decision.

## 8. Building Sound RACI Matrices

**RACI** distinguishes:

- **R – Responsible:** does the work.
- **A – Accountable:** ultimately accountable for the deliverable/decision inside org structure.
- **C – Consulted:** consulted before deciding.
- **I – Informed:** informed.

Each activity generally needs **one clear A**, yet real legal accountability can be subtler than org charts. Never use RACI to erase controller liabilities or party obligations.

### 8.1. Sample Matrix for Privacy Operations

| Activity | Product/Business Owner | Data Owner | Fitting Privacy/Legal/DPO | Security/IAM | Engineering/Operator | Internal Audit |
| --- | --- | --- | --- | --- | --- | --- |
| Define new purpose | **A/R** | C | C | C | C | I |
| Assess basis and conditions | A for business decision | C | **R/C** per assignment | C | I | I |
| Approve new sensitive field | **A** | R | C | C | I | I |
| Implement schema/SDK | A for feature | C | C on triggers | C | **R** | I |
| Approve new vendor sharing | A | R/C | C | C | I | I |
| Execute approved sensitive export | I | A for scope | C | C | **R** | I |
| Delete data per approved schedule | I/C | **A** | C | C | **R** | I |
| Approve privileged access | C | **A** for asset | C when needed | R/C | I | I |
| Post-audit access/break-glass | I | C | C | R | C | **A/R** or fitting independent oversight |

This is an **organizational example**, not mandatory RACI. Never default A to the DPO merely because they know law best. In mature designs, internal RACI pairs with an **SoD conflict matrix**, because RACI alone does not block one person from holding two roles inside one ticket.

### 8.2. RACI Is Not an Authorization Mechanism

A doc saying “Data owner is A” while any developer can export data anytime lacks control. RACI must connect to **IAM, approval workflows, CI/CD gates, API bounds, logging, and post-audits**.

## 9. Verifiable Approval Lifecycle

A change/processing request should pass through explicit states:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Requester submits
    Submitted --> UnderReview: Triaged
    UnderReview --> Rejected: Unmet conditions
    UnderReview --> ChangesRequested: Missing info
    ChangesRequested --> Draft: Supplement/change scope
    UnderReview --> Approved: Authorized approver approves
    Approved --> Executing: Distinct authorized executor
    Executing --> Verification: Outcomes and evidence ready
    Verification --> Completed: Reconciled successfully
    Verification --> Remediation: Drift or failure
    Remediation --> Verification: Fix and re-verify
    Rejected --> [*]
    Completed --> [*]
~~~

### 9.1. Key Invariants

1. Never execute without mandatory approval.
2. Requesters **cannot self-approve** on transactions barring self-approval.
3. Executors cannot **expand subjects, datasets, tenants, recipients, or lifetimes** beyond the approved ticket.
4. Approval invalidates or requires re-review if material fields change.
5. Approvals carry explicit **expiry, version, and conditions**.
6. On execution failure, never skip verification to mark success.
7. Actors able to execute cannot alter logs/audits to erase trails.
8. Exceptions must be defined, bounded, recorded, and monitored.

### 9.2. Separate Decisions From Operations

Approvers decide **“what is permitted.”** Executors perform strictly **“what was authorized.”** Verifiers confirm **“what actually happened.”** These three independent questions shrink paper-vs-system gaps.

## 10. What Must Ticketing Systems Record for SoD to Work?

An `approve=true` field fails without knowing **who**, **for which purpose**, **in which scope**, and **on which version** approved.

### 10.1. Fields to Govern

| Field | Meaning |
| --- | --- |
| Case/change ID | Immutable transaction identifier |
| Purpose | Processing/system-change purpose |
| Requester | Proposer and unit |
| Data subject scope | Related individuals/groups/tenants |
| Data categories | Data types, sensitivity |
| Legal basis/conditions | Assessment conclusion under applicable law |
| Action | Export, delete, share, grant, retain, deploy |
| Intended recipient | Recipient or processor, role |
| Retention/deletion impact | Duration/copy impacts |
| Risk assessment | Risk tier and safeguards |
| Required approvals | Roles, sequence, rationale |
| Approval time/version | Timestamp and approved version |
| Execution identity | Executing person/job/service |
| Execution parameters | Exact parameters run |
| Verification result | Verification outcome |
| Audit reference | Trail and inspection pointer |
| Expiry | Permission/approval/link expiry |
| Exception/review | Exceptions and supplemental approvals |

### 10.2. Governance YAML Template

~~~yaml
# Learning template, not a mandatory schema.
change_id: privacy-op-2026-example-001
purpose: fulfil_verified_access_request
requester: support_operator_01
action: export_personal_data
subject_ref: verified_subject_123
tenant_ref: tenant_alpha
datasets:
  - account_profile
  - learning_progress
recipient:
  channel: authenticated_subject_portal
  authorized_subject_ref: verified_subject_123
risk_tier: high_if_sensitive_content
assessment:
  legal_basis_and_scope: documented_in_case
  third_party_data_review: required
approval:
  required_role: authorized_data_owner_or_delegate
  approver_must_differ_from_requester: true
  status: pending_independent_approval
  bound_to_case_version: 3
execution:
  allowed_only_after_approval: true
  service_role: restricted_export_runner
  parameters_locked_to_approved_scope: true
verification:
  independent_review_when_required: true
  manifest_and_recipient_match: required
audit:
  recorded_separately_from_executor: true
  retention: approved_evidence_schedule
expiry:
  access_and_package: governed_by_policy
~~~

`pending` or `documented_in_case` values are placeholders requiring resolution in real files. Never treat a YAML file as active authorization unless backends enforce matching constraints.

## 11. Constraining Privileges via IAM, RBAC, ABAC, and Transaction Rules

### 11.1. RBAC: Role-Bounded Access

**Role-Based Access Control (RBAC)** bounds permissions by role: initiator, approver, operator, auditor, IAM admin. Yet multi-role users cause conflicts unless workflows check who initiated the request.

### 11.2. ABAC: Attributes and Context

**Attribute-Based Access Control (ABAC)** can evaluate:

- Authenticated account.
- Verified data subject and tenant.
- Data sensitivity tier.
- Purpose and operation type.
- Approval status.
- Requester differs from approver.
- Representative standing.
- Validity window.
- Environment type, security posture, and device compliance.

Enforce at **backends, job runners, download APIs, storage, and final execution points**, not merely hiding UI buttons.

### 11.3. Control Pseudocode

~~~text
function authorizeSensitiveOperation(actor, request, approval):
    require actor.authenticated
    require request.purpose_documented
    require approval.status == APPROVED
    require approval.version == request.immutable_version
    require approval.not_expired
    require approval.scope == request.scope

    if request.policy.requires_independent_approver:
        require approval.person_id != request.requester.person_id

    require actor.has_execution_role_for(request.action)
    require actor.scope.includes(request.tenant, request.data_categories)
    require request.recipient == approval.approved_recipient

    allow_execution_with_approved_parameters_only()
~~~

This is **illustrative logic**, not production code. Production systems still require session/token security, race-condition locks, idempotency, logging, and failure handling.

### 11.4. Do Not Let Someone Edit Policies to Unblock Themselves

If someone barred from self-approving can toggle `requires_independent_approver=false`, SoD collapses. Changes to **SoD policies, role mappings, or approver directories** require separate governance, audits, and testing.

## 12. Data Access Grants: Avoiding Self-Approval and Self-Provisioning

A personal data access grant can involve:

- Requester needing access for a defined task.
- Dataset owner deciding needed scope.
- Privacy/security consulted when risk requires.
- IAM or automated provisioning granting the exact role.
- Periodic access reviewers checking actual access and revocation schedules.

### 12.1. Access Request Flow

~~~mermaid
flowchart TD
    A[Staff requests access] --> B[Check purpose and minimum data level]
    B --> C[Data owner approves scope/duration]
    C --> D[IAM provisions role/JIT]
    D --> E[System enforces policy at source]
    E --> F[Access audit and periodic review]
    F --> G[Revoke on expiry/role change]
~~~

### 12.2. Never Grant Blanket Approvals

“Allow access to production database” omits **which tables, which columns, which environment, for how long, and for which purpose**. Approvals must be specific enough to enforce and test.

### 12.3. Ban Privilege Escalation Chains

An IAM administrator manages technical provisioning yet holds no authority to **self-decide sensitive data usage**. For emergencies, use JIT/break-glass workflows instead of permanent read-everything grants.

## 13. DSAR: Separating Verification, Compilation, Approval, and Delivery

**Data Subject Rights Requests (DSAR)** may cover access, rectification, erasure, restriction, or other rights under applicable law. Workflows must ensure data goes **to the right person** and actions run **within exact scope**.

### 13.1. Risk-Based Role Split

| Stage | Task | SoD Control |
| --- | --- | --- |
| Intake | Receive request, log timestamp | Prevent arbitrary request deletion |
| Identity/authority | Verify subject or representative | Export preparer cannot overwrite verification result |
| Scope/legal review | Determine right, sources, and exceptions | Privacy/legal joins on high risk or disputes |
| Retrieval | Query via bounded adapters | Operator cannot pick new recipients |
| Redaction/review | Handle third-party data and valid secrets | Independent review for multi-person/sensitive sets |
| Release | Approve final package if needed | Releaser cannot alter subject/recipient out of scope |
| Delivery | User downloads via secure channel | Backend verifies subject/case at download time |
| Close/audit | Record outcome and clean temp files | Evidence cannot be altered/deleted solely by executor |

### 13.2. Never Turn SoD Into an Unreasonable Barrier to Valid Rights

A logged-in learner downloading **their own routine fields** can use authorization-checked self-service without waiting on two staff sign-offs. Conversely, staff **extracting medical files for multiple learners** under an unusual request demands strict multi-party checks.

### 13.3. Maker–Checker Must Read Only What Is Needed

Reviewers need not read all personal data. They can inspect **manifests, subject IDs, tenants, data categories, redaction status, delivery channel, and approved scope**. Where third-party data exists, reviewers inspect relevant portions inside bounded tools rather than downloading local copies.

## 14. Preventing Mis-Delivery in Multi-Role Workflows

SoD cannot keep data safe if steps fail to stay bound to identical data.

### 14.1. Binding Invariants

~~~text
approved_case.subject == export_package.subject
approved_case.tenant == export_package.tenant
approved_case.scope == export_package.allowed_scope
approved_case.recipient == delivery.recipient
approved_case.version == released_package.version
approver.person_id != requester.person_id  # when SoD applies
downloader.authorized_for(package) == true
download_link.not_expired == true
~~~

If any invariant fails, the system **halts delivery**, never picking a “close match” record or bypassing because signatures exist.

### 14.2. Redaction Needs Independent Verification at High Risk

A PDF covering names with black boxes while text remains copyable underneath shows how visual checks miss flaws. Enforce **true redaction** and inspect text layers/metadata/attachments. Never substitute SoD for output testing.

### 14.3. Who May Edit the Recipient?

If support staff can change the final email after package approval, prior approval loses value. Changing recipients requires **re-verifying authority and channels** proportional to risk, not simply editing a ticket field.

## 15. Data Deletion: Separating Legal Decisions From Technical Operations

Deletion can be irreversible and span multiple copies. Scenarios include:

- Individuals requesting erasure under applicable rights.
- Data reaching expiry under retention schedules.
- Organizations retiring a purpose and disposing of related data.
- Data retained under legal duties or valid exceptions.
- Systems holding backups, queues, archives, caches, and vendors.

### 15.1. Who Decides What?

**Rights/basis assessment:** Check applicable law, scope, exceptions, and retention conditions.

**Scope approval:** Specify subject, tenant, dataset, purpose, target stores, and lawfully retained fields.

**Execution:** Restricted job/operator executes deletion strictly against approved parameters.

**Verification:** Reconcile per store, backend state, and evidence—never relying on a single `deleted=true` flag.

### 15.2. Controlled Deletion Pseudocode

~~~text
function runApprovedDeletion(jobActor, approvedCase):
    require approvedCase.action == DELETE
    require approvedCase.status == APPROVED
    require jobActor.has_role(DELETION_OPERATOR)
    require approvedCase.scope_immutable
    require approvedCase.not_expired

    targets = resolve_exact_approved_subjects_and_datasets()
    require targets.match(approvedCase.scope)
    require no_unreviewed_legal_hold_conflict()

    execute_deletion_using_restricted_job(targets)
    emit_tamper_evident_result_metadata()
    request_independent_verification()
~~~

This example does not decide **which law mandates deletion or retention**; that assessment happens beforehand and feeds the workflow.

### 15.3. Scheduled Retention Deletion

Not every expiring row needs human sign-off. **Approve the retention policy once with proper authority**, run automated purges against policy, then audit periodically and watch exceptions. Here SoD separates **who sets/approves policy** from **execution and outcome evaluation**.

## 16. Changing Retention Periods and Legal Holds

Proposing “keep logs two extra years for research” expands processing scope; proposing “wipe all old records immediately” may violate evidence preservation duties.

### 16.1. Distinguish Three Decisions

| Decision | Participants Needed | SoD Risk |
| --- | --- | --- |
| Set retention periods | Business/data owner, privacy/legal per assignment | One person sets policies to hoard data forever |
| Apply or lift valid legal holds | Authorized function per law/workflow | Affected party lifts hold to destroy evidence |
| Run scheduled purges | Restricted-privilege engineering/platform job | Executor alters policy right before deleting |

### 16.2. Retaining for Law Does Not Mean Retaining for Every Purpose

When retention duties apply, restrict **viewers, purposes, and actual duration**. Never let analytics reuse held data simply because it still sits on disk without proper assessment.

### 16.3. Reviewing Policy Changes

Every retention increase/decrease needs reviewing:

- Basis and purpose.
- Data categories and risk.
- User notice where applicable.
- Scope across primary stores, caches, queues, backups, vendors.
- Impact on erasure/restriction rights.
- Verifiability of enforcement.
- Safe rollback/recovery when permitted.

## 17. Data Sharing and Partner Exports

Sharing can cause hard-to-reverse impact. Once data reaches another independent controller, your organization may lack unilateral control over all its processing.

### 17.1. Four-Question Approval Flow

1. **Why share?** Purpose, basis, and conditions.
2. **Which data?** Fields, subject groups, sources, sensitivity, minimum scope.
3. **Who receives it?** Controller/processor role, subprocessors, storage/access locations, secondary uses.
4. **How to deliver and verify?** Channels, permissions, contracts, retention, audits, and rights support.

### 17.2. SoD Between Business and Engineering

A business manager pushing a vendor deal should not generate API keys reading all profiles. A vendor manager negotiating contracts should not run export scripts. Engineering building integrations must not invent new purposes upon noticing data could fuel extra analytics.

### 17.3. Data Sharing Gate

~~~mermaid
flowchart TD
    A[Proposal to share with partner] --> B[Purpose/basis and necessity review]
    B --> C[Assess roles, contracts, transfers, and risk]
    C --> D[Approval by authorized person]
    D --> E[Configure recipient and field allowlist]
    E --> F[Test with simulated payloads]
    F --> G[Allow scoped transmission]
    G --> H[Monitor and reassess on change]
~~~

Never treat “DPA signed” as proof payloads are minimal and recipients hold bounded permissions.

## 18. Privacy by Design in Product, SDK, and AI Changes

New features add fields, create inferred labels, or toggle behavioral SDKs. If engineers can self-configure and deploy without **risk-proportional approval**, privacy docs quickly diverge from live systems.

### 18.1. Stage Roles

- **Product/business:** describe feature goals and value.
- **Data engineering:** document fields, flows, storage, and recipients.
- **Fitting privacy/legal/DPO:** assess basis, transparency duties, special-data conditions, and risks.
- **Security:** inspect permissions, encryption, logging, and recipients.
- **Authorized decision-maker:** approve release within authority.
- **Release operator/CI:** deploy strictly approved versions without arbitrary payload swaps.
- **Monitoring/audit:** compare live flows against contracts and approval conditions.

### 18.2. Triggers Requiring Re-Evaluation

- Adding purposes or user groups.
- Adding fields, especially sensitive or derived data.
- Changing SDKs, telemetry, session replay, or AI providers.
- Shifting from assistive suggestions to high-impact decisions.
- Changing recipients, processing locations, or subprocessors.
- Extending retention or data linkability.
- Altering consent, withdrawal, objection, or rights mechanisms.
- Detecting live payload drift from notices.

### 18.3. Bind Approvals to Artifacts

Approving **event schema v3** does not authorize shipping schema v4 with email added. CI should block version mismatches. Approvals never act as blank checks for future changes.

## 19. Approving PIA/DPIA and Accepting Residual Risk

**PIAs/DPIAs** evaluate risks to individuals’ rights and freedoms, mitigations, and whether deployment is viable. Having a “risk register” does not mean risks are resolved.

### 19.1. Separate Author, Advisor, and Decision-Maker

| Role | Function |
| --- | --- |
| Feature/data owner | Describe activity, purpose, data, and alternatives |
| Fitting privacy/legal/DPO | Advise/assess duties, risks, required conditions |
| Security/engineering | Evidence technical controls, flows, and feasibility |
| Risk-acceptance authority | Decide within statutory and policy boundaries |
| Independent reviewer | Check evidence, completeness, and safeguard execution |
| Auditor | Monitor workflow and decision quality per charter |

### 19.2. Unlawful Activities Cannot Be “Approved”

Leadership may accept business risk within authority, yet **never turns an activity lacking legal basis or barred by law into lawful processing via a signature**. When requirements fail, **redesign, halt, or handle via specific legal conditions**.

### 19.3. DPO Consultation Does Not Transfer Decision Accountability

Under frameworks like GDPR, the DPO advises on DPIAs and monitors compliance; DPO participation never removes controller or delegated decision-maker accountability.

## 20. Approving Activities Involving Sensitive Data

Health info, children’s data, biometrics, or other sensitive categories often carry **heightened conditions and safeguards** by law/context.

### 20.1. Pattern to Avoid

A support team wants to “understand learners better,” opens full health records to instructors after quick chat sign-off from a line manager, and edits production roles immediately.

Missed questions:

- Specific purpose and necessity?
- Could only **accessibility accommodations** be shared rather than diagnoses?
- Who holds approval authority?
- Does a valid basis/condition exist for sensitive data?
- Who genuinely needs visibility?
- How long does access last?
- Must data subjects be notified?
- Who verifies and revokes?

### 20.2. Separated Design

Business owner proposes action, privacy/legal assesses conditions, data owner locks scope, IAM grants narrow timed permissions, and independent monitoring audits use. At high risk, reviewers restrict outputs to **needed accessibility settings**, stripping clinical diagnoses.

### 20.3. Never Collect Sensitive Data Just to “Document Approvals”

Approval workflows must never require staff to attach copies of learners’ health files. Use **metadata, classification labels, and controlled assessments**, opening source records strictly to duty-bound handlers.

## 21. Break-Glass: Controlled Emergency Exceptions

Sometimes waiting for an online approver delays critical incident containment or protecting vital interests. SoD needs **pre-designed emergency procedures**, never permanent “immortal admin” accounts for rushing.

### 21.1. Typical Conditions to Include

- Defined emergency condition in policy.
- Authenticated operator authorized for break-glass use.
- Reason/case ID matching the emergency.
- **JIT access** bounded by resource, action, and timer.
- Real-time alert to independent monitors.
- Audit sent outside the executor’s edit/delete reach.
- Auto-expiry and token revocation.
- Mandatory post-incident review within policy SLA.
- Review of necessity, proportionality, and incident/notification duties.

### 21.2. Emergency Flow Diagram

~~~mermaid
flowchart TD
    A[Detect emergency event] --> B[Authenticate operator and bind case]
    B --> C[Verify break-glass eligibility]
    C --> D[Grant bounded temporary monitored access]
    D --> E[Execute needed action]
    E --> F[Auto-expire/revoke]
    F --> G[Independent post-event review]
    G --> H[Fix drift, adjust policy]
~~~

### 21.3. Not Every “Urgent” Request Is an Emergency

“Partner is waiting” or “KPI deadline is close” never justifies bypassing flows to export data. Policies must define **thresholds, eligible scenarios, and post-audit owners**.

### 21.4. When Pre-Approval Is Impossible

If emergencies permit acting without prior sign-off, apply strong **compensating controls**: narrow permissions, short TTLs, instant alerts, independent logs, mandatory post-verification, and sanctions on abuse. Never present this as routine SoD.

## 22. SoD in Privacy Incident Response

When mis-sharing, mis-sent data, or token leaks surface, organizations must act fast while preventing someone from **both causing an incident and self-declaring no reporting needed**.

### 22.1. Reference Role Split

| Task | Typically Involved | Critical Control |
| --- | --- | --- |
| Detect and report | Any staff member/monitoring system | No retaliation pressuring cover-ups |
| Technical containment | Security/operations | Emergency permissions logged |
| Identify data and affected subjects | Data owner/engineering/privacy | Evidence-grounded conclusions, not guesses |
| Legal evaluation and notification duties | Fitting privacy/legal/DPO | Follow applicable law and clocks |
| Decide response/notifications within authority | Incident decision owner | Block involved actors from unchecked self-clearance |
| Execute notifications and fixes | Assigned teams | Accurate content/recipients/channels |
| Post-mortem | Independent audit/security/privacy per policy | Block out-of-process evidence tampering |

### 22.2. Never Let SoD Slow Containment

Allow bounded operators to **lock public links or revoke tokens immediately** on leak detection with post-review, instead of convening a five-person committee. Good SoD **separates long-term decisions and reviews**, never delaying obvious harm reduction.

### 22.3. Never Approve Covering Up Incidents

Internal authority cannot waive statutory obligations once notification triggers fire. GDPR sets personal data breach rules and notifications in Articles 33–34; other statutes have their own requirements to check.

## 23. Auditing: Executors Must Not Erase Trails

Properly approved workflows still fail accountability if audit logs are easily altered.

### 23.1. Events Audits Should Capture

- Who proposed, reviewed, approved, or denied.
- Role and delegation basis at execution time.
- Data scope, operation type, and approved version.
- Executing human or job, timestamp, target systems.
- Outcomes and critical errors.
- Verification checks and exception rulings.
- JIT/break-glass grants and revocation timestamps.
- Changes to policies, roles, and privileged accounts.
- Links to test records and risk files.

### 23.2. Record Enough Without Making Audits a Sensitive Data Store

Audits need not hold full personal profiles, raw exports, or tokens. Log **case ID, dataset ID, record counts, operation type, status, and evidence refs** where sufficient. Protect identifiers inside audits since they still link to individuals.

### 23.3. Tamper Evidence and Permissions

Strong setups ship logs to separate stores with **append-only/restricted writes, separate read permissions, and immutability or tamper-detection mechanisms** fitting needs and rules. No single tech is mandatory everywhere; the goal is preventing audited actors from **erasing evidence undetected**.

### 23.4. Auditing the Audit System

Who can shorten log retention, delete case files, shift time sources, or alter approver lists? Those privileges also demand governance and approval because abusing them defeats all SoD.

## 24. What Must an Independent Reviewer Check?

Never force a second person to click “Approve” blindly. **Rubber-stamp approval** means purely ceremonial sign-off.

A competent reviewer checks:

1. Is the purpose specified, lawful, and within scope?
2. Is the requester authorized to submit?
3. Are recipient/subject/tenant verified?
4. Are data fields **minimal and appropriate**?
5. Do sensitive types or others’ data require extra conditions?
6. Are data maps and vendors accurate?
7. Were retention, backups, deletion, and rights weighed?
8. Are timeframes, channels, and revocation controls bounded?
9. Does residual risk sit within risk-acceptance authority?
10. Are test results or documentation reliable?
11. Are there role conflicts across requester, approver, executor?
12. Do approvals auto-expire if conditions shift?

**Reviewers must not approve what they cannot assess.** If info is missing, workflows must support requesting updates, rejecting, or escalating to qualified specialists.

## 25. Risk-Tiered Approval Design

Use **approval tiers** to avoid applying identical friction everywhere:

| Illustrative Tier | Characteristics | Control |
| --- | --- | --- |
| **T0 – Bounded self-service** | Users act normally on their own low-risk data | Authentication, authorization, backend checks, fitting audits |
| **T1 – Pre-approved standard process** | Repeatable tasks with fixed policies and scope | Independently approved policy, bounded executor, exception monitoring |
| **T2 – Sensitive or scope changes** | Sensitive exports, new vendors, admin access | Maker–checker or fitting independent approval |
| **T3 – High-impact / hard to reverse** | Multi-subject exports, bulk deletion, major retention changes, impactful AI | Cross-functional review, authorized sign-off, tests, independent post-audit |
| **Emergency** | Genuine emergency unable to wait | Conditional break-glass, JIT, alerts, post-review |

This is a **learning framework**, not universal statutory thresholds. Organizations define triggers: headcounts, data categories, consequences, recipients, reversibility, and sector duties.

### 25.1. Prevent Splitting Transactions to Dodge Higher Tiers

If exporting 10,000 rows gets split into 100 batches of 100 rows to stay under executive approval limits, systems must detect **linked operation series** by purpose and requester. Never tier solely by single-request row count.

## 26. SoD With Automated Jobs and Service Accounts

Executors are not always human. Cron jobs, data pipelines, operator bots, or CI/CD runners export, delete, copy, and provision access.

### 26.1. Service Account Privileges

Service accounts should:

- Execute only **designed action types**.
- Stay bounded by dataset/tenant where feasible.
- Never **self-approve policies**.
- Accept only verified/approved parameters.
- Rotate and protect secrets/tokens per policy.
- Have independent logs, named owners, and revocation plans.
- Never hold rights to delete their own audits.

### 26.2. Approve at Policy Configuration Time

Nightly purge jobs need **no awake midnight approver** if policies, scopes, code, and changes were properly approved. SoD separates **who edits code, who edits retention schedules, who approves releases, and who inspects outcomes**.

### 26.3. Can CI/CD Replace Human Approvers?

Passing tests or rule engines can **enforce human-defined approval criteria** on standard/low-risk cases. They hold zero authority to accept activities requiring fresh legal or risk judgment.

### 26.4. Job Retries and Delayed Results

Async jobs may finish after approvals expire, subjects/recipients change, or new versions supersede. Enforce **idempotency, version binding, pre-execution scope rechecks**, and never deliver stale outputs to changed recipients.

## 27. Small Teams: Practical SoD With Limited Headcount

A three-person startup lacks six humans for six roles. The answer is not **dropping controls altogether**, but designing **dynamic SoD and compensating controls**.

### 27.1. Viable Approaches

- Person A proposes, Person B approves, automated jobs execute within fixed bounds.
- One engineer builds changes; another reviews code/payloads and approves release.
- Pre-approved policies govern repeatable jobs, monitoring exceptions instead of every record.
- Use JIT instead of permanent admin rights.
- Ship audits to separate stores executors cannot edit.
- Periodic reviews by managers, advisors, or fitting independent functions.
- Raise review thresholds for sensitive, large-scale, or irreversible data actions.
- Handle absent approvers via backups rather than letting requesters self-approve.

### 27.2. When Full Separation Is Impossible

Dual-hatting may be unavoidable due to operational realities. Record **conflicts, rationale, boundaries, conditions, audits, and post-reviewers** explicitly—never assuming all dual-hatting is valid. Where law mandates strict independence, logging alone cannot compensate.

### 27.3. Prevent Disguised Self-Approval

Signing off as `product_owner` and running as `operator` using two accounts held by one human fails maker–checker. Link accounts to real individual identities while keeping identity data within minimal scope.

## 28. Managing Conflicts of Interest and Approver Delegation

Approvers may face incentives to push processing for business targets or hide their own errors.

### 28.1. Detection Checks

- Is the approver also the requester?
- Does the approver directly gain from the outcome?
- Does the approver own the system under audit?
- Can the approver edit the approver list?
- Can the approver purge logs or alter evidence post-approval?
- Are backup approvers independent when primaries are away?
- Can privacy/legal objections escalate cleanly?

### 28.2. Delegations Must Be Time- and Scope-Bound

When managers delegate approval rights, specify **decision types, data scope, expiry dates, and conflict rules**. Never issue permanent delegations to “approve all privacy requests.”

### 28.3. Escalation Is Not a Bypass Loop

If a privacy reviewer rejects a request for missing conditions, shopping it to another approver without new facts constitutes **approval shopping**. Systems must preserve rejection histories and reasons, blocking resetting tickets “clean.”

## 29. Approval Workflows Must Enforce Minimum Data

SoD can backfire if everyone gets read-all access just to approve tickets. That violates **least privilege and minimization**.

### 29.1. “Review by Metadata” Design

Example approval for an access-request export:

~~~text
Reviewer sees:
  request_id, right type, verified subject_ref
  data categories, expected record count, recipient channel
  source/tenant, redaction status, risk tier
  verification proof and needed exceptions

Not exposed automatically:
  full medical records
  raw private chats
  passwords, tokens, or secrets
  unrelated third-party info
~~~

Where viewing contents is strictly necessary, grant **purpose-, time-, and audit-bounded access**, never broad access for all reviewers.

### 29.2. Executors Rarely Need Full Data Either

Deletion scripts run on approved subject/dataset lists without operators reading payloads. Export jobs build packages inside secure tools for authorized review rather than dropping files into employees’ Downloads folders.

### 29.3. Never Over-Collect Identity Docs Just to Sign

Approver verification must support accountability without demanding passport scans or biometrics when enterprise SSO, MFA, and logs already suffice.

## 30. Tenant- and Subject-Scoped Authorization in Education Platforms

Platforms serve multiple schools, enterprises, or learner cohorts. A `school_admin` role works only when **bound to tenant and data types**.

### 30.1. Threats

- Admin of School A approves exporting School B’s data.
- Operator tweaks API params to delete out-of-tenant learners.
- Approver approves Scope A while the job runs Scope `all`.
- Class manager receives health records outside teaching duties.
- Shared multi-tenant service account mixes results and audits.

### 30.2. Invariants to Enforce

~~~text
approval.tenant == operation.tenant
approval.subject_scope == operation.subject_scope
approval.dataset_scope == operation.dataset_scope
actor.role_scope includes approval.tenant
approver.authority_scope includes approval.tenant
service_account.scope includes operation.tenant
actual_result.scope subset_of approval.scope
~~~

Never trust frontend parameters conflicting with backend-verified auth and approvals. This directly connects SoD to preventing **IDOR/BOLA and cross-tenant data exposure**.

## 31. SoD in Policy Governance and System Configuration

Data exports/deletions are not the only risky acts. Editing **policies** can do more damage than running one job.

### 31.1. High-Impact Changes

- Lowering DSAR verification thresholds.
- Enabling a role to self-approve.
- Granting admin read access across all datasets.
- Disabling audits or cutting log retention.
- Turning off sensitive-data detectors.
- Extending retention across all accounts.
- Default-enabling tracking SDKs.
- Adding unreviewed recipients.
- Changing AI automated-decision thresholds.
- Flipping default consent/withdrawal states.

### 31.2. Separating Authorities

Policy authors draft PRs/proposals, authorized reviewers approve, CI deploys signed/approved versions, and audit monitors impact. Avoid concentrating **policy author, approver, deployment admin, and audit admin** in one unlimited role wherever separable.

### 31.3. Config Is Code

A YAML/feature-flag change opens data flows just like application code. Require **versioning, reviewers, tests, rollbacks, and privacy review triggers** for configs impacting personal data.

## 32. Controls Over Processors and Vendors

Across processing chains, processors employ their own support staff, ops teams, logs, and subprocessors. Controllers must check contractual duties and rights-support capacity under applicable law.

### 32.1. Never Outsource SoD via One Generic Clause

Writing “vendor must secure data” fails to clarify:

- Who at the vendor can export data?
- Do independent approvers check sensitive requests?
- Are JIT or break-glass controls active?
- Can they isolate tenants/subjects and prevent mis-delivery?
- Who can edit/delete vendor audits?
- Under what rules do vendors add subprocessors or recipients?
- Who reports incidents and assists recalls?
- Does the controller receive verifiable evidence as needed?

### 32.2. DSAR Support Flow

Controller sends a **minimal subject reference** over an authenticated channel. Vendor verifies sender authority, retrieves within contract scope, filters to exact subject/tenant, delivers via approved channel. Controller compiles/verifies and replies per real accountability.

Never let vendors send data directly to new addresses typed by support agents without **recipient and authority verification**.

### 32.3. Appropriate Vendor Auditing

Use **process proofs, control docs, integration tests, contract reviews, and independent reports** as fitting. You rarely need access to vendor staff files or other customers’ data to verify SoD.

## 33. Designing SoD Tests

A policy means little until tested against bypass attempts.

### 33.1. Authorization and Workflow Tests

| Test Case | Attempted Scenario | Expected Outcome |
| --- | --- | --- |
| Self-approval | Requester approves own ticket | Blocked when transaction requires independence |
| Two-account same person | One human approves via second account | Blocked when policy requires two distinct humans |
| Role escalation | Operator self-grants approver role | Denied or routed through separate workflow |
| Approval scope tampering | Swap subject/tenant post-approval | Approval invalidates; re-review required |
| Expired approval | Run job past expiry | Blocked or requires renewal flow |
| Cross-tenant | Execute on unapproved tenant | Blocked at backend/adapter |
| Recipient change | Swap email/partner post-approval | Requires risk-based re-check/authority |
| Duplicate execution | Retry export/delete job | Never duplicates disallowed actions |
| Replayed approval | Reuse old approval on new request | Rejected |
| Reviewer bypass | Build and ship package skipping mandatory review | Delivery blocked |
| Audit tampering | Executor attempts editing/deleting logs | Blocked or detected |
| Break-glass expiry | JIT access passes timer | Revoked automatically |
| Break-glass no review | Emergency case misses post-review | Alerted/escalated |
| Policy downgrade | Self-disable approver requirement flag | Blocked or requires high-tier approval |
| Vendor wrong scope | Vendor sends wrong subject/tenant | Detected and isolated |
| High-risk release | SDK adds uncontracted field | CI/release gate blocks |
| Parallel state change | Scope updates while job queues | Execute-time check catches version mismatch |
| Small-team fallback | Primary approver out; requester tries self-approve | Blocked; routes to valid delegate |

### 33.2. Testing With Synthetic Data

Create duplicate-name synthetic learners, two tenants, export cases, and multi-party datasets using **simulated values**. Never copy real learner records into QA just to test SoD.

### 33.3. Never Test Only the Approve Button

Actors call APIs, queues, or storage URLs directly. Enforce checks across **all execution and download paths**. Hiding UI buttons is not SoD.

## 34. Measuring SoD Operational Health

Metrics spot workflows that are too loose, overly heavy, or ceremonial.

| Metric | Insight | Caveat |
| --- | --- | --- |
| % of approval-required requests missing approval | Enforcement gaps | Do not measure UI tickets alone |
| Blocked self-approval attempts | Bypass tries or role bugs | Do not assume every hit is fraud |
| Approvals returned for unclear scope | Request quality | Improve forms and guidance |
| Processing time by risk tier | Does friction hinder valid rights? | Never speed SLAs by dropping reviews |
| Reviewer change-request rate | Review substance | Few changes do not prove quality |
| Exception/break-glass count | Emergency-path abuse? | Evaluate legitimacy too |
| Post-review completion rate | Exception governance | Late reviews leave open risk |
| Overdue unrevoked JIT grants | Lingering privilege | Fix provisioning lifecycle |
| % of jobs matching approved scope | Enforcement verification | Reconcile actual outcomes |
| Vendor/processor drift count | Coordination quality | Check contract terms |
| Expired temp files persisting | Data sprawl risk | Inspect queues/exports/backups |
| Complaints over slow/blocked rights | Hurting legitimate users? | Balance safety with rights |

**Never use signature count as your sole gauge.** Ten signatures checking neither scope nor recipient perform worse than a strong rule engine paired with targeted independent reviews.

## 35. When an SoD Violation Surfaces: Response and Remediation

Warning signs requiring action:

- Requester approved their own ticket.
- Operator holds rights to alter approvers and audits.
- Job exported more records than approved.
- Temporary access worked past expiry.
- Download link issued to an unapproved recipient.
- Vendor shared data from an unverified email request.
- SDK or retention change deployed without review.
- Signed approval lacks verification proof or scope.

### 35.1. Response Steps

1. **Halt ongoing action:** stop jobs/sharing, revoke access/links as needed.
2. **Protect evidence:** keep needed metadata without duplicating sensitive data.
3. **Assess data:** subjects, categories, scope, recipients, timeframe.
4. **Assess impact:** affected people, actual access, rights risk.
5. **Determine obligations:** personal data breach or statutory/contractual notifications?
6. **Remediate:** roles, policies, tokens, workflows, data contracts, and copies.
7. **Independent review:** root-cause analysis not owned solely by involved actors.
8. **Retest:** prove the bypass path is closed.
9. **Improve rights UX:** reduce undue delays for legitimate requesters.

### 35.2. Not Every SoD Breach Equals Data Exposure

A blocked self-approval attempt is a **control event**, not necessarily leaked data. Conversely, a two-signature transaction delivered to the wrong address remains a personal data incident. Separate **control bypasses** from **actual processing and harm**.

## 36. End-to-End Case: Exporting Learner Data to a Partner

### 36.1. Context

Hypothetical platform **LearnSphere** serves schools and enterprises. Partnerships wants to send a dataset so a partner can recommend hands-on programs.

Initial request:

- Export names, emails, schools, grades, schedules, and majors.
- Maybe include accessibility notes or instructor comments “to understand learners better.”
- Email the file to a partner contact.
- Partnerships manager signs approval.
- Partnerships staffer with warehouse access runs the export script.
- That staffer manually deletes logs/temp files post-send.

### 36.2. SoD Gap Analysis

| Point | Gap | Impact |
| --- | --- | --- |
| Purpose | “Recommend programs” overly broad | Fails to justify each field |
| Data fields | Includes grades, comments, accessibility | High risk of over-sharing sensitive data |
| Approval | Requester or same team self-approves | Zero independent check |
| Execution | Business user runs raw warehouse query | Broad read rights, easy over-export |
| Recipient | Unverified email destination | Wrong person or unclear independent controller |
| Transfer/vendor | Unreviewed contract and locations | Unclear sharing/transfer duties |
| Logging | Executor can erase trails | Zero accountability |
| Retention | No recipient limit | Data may linger or get reused |
| Rights | No plan for erasure/access requests | Individual rights blocked |
| Data minimization | Skipped aggregated options | Discloses more than needed |

### 36.3. SoD Redesign

**Step 1 – Product/partnerships proposes:** Write concrete purpose; test **aggregated industry/demand counts** instead of individual records.

**Step 2 – Data owner evaluates:** Identify genuinely needed fields; drop sensitive/comment fields lacking basis or need.

**Step 3 – Privacy/legal evaluates:** Assess basis, transparency, recipient role, transfer rules, contracts, retention, and rights.

**Step 4 – Authorized decision-maker:** Approve **exact scope, version, and verified recipient**. No blanket approvals for future exports.

**Step 5 – Engineering executes:** Bounded job reads strictly approved datasets/fields with locked parameters.

**Step 6 – Pre-delivery review:** Verify manifest, fields, row count, tenant, others’ data, recipient, and channel.

**Step 7 – Secure delivery:** Approved transfer channel with permissions/expiry and evidence.

**Step 8 – Post-audit:** Independent audit, clean temp files, partner confirmation, and retention/rights tracking.

### 36.4. Expected Outcome

If aggregated stats meet the goal, **zero personal data export happens**. That Privacy by Design win beats adding ten signatures to an unnecessary share.

Where individual sharing is genuinely needed and lawful, systems must prove **role split, scope, conditions, channel, and duration** held firm.

## 37. Secondary Case: Bulk Deletion After a Deployment Bug

An engineer discovers progress data copied mistakenly into an analytics table. They want to run a script deleting affected records. Deletion lowers privacy risk, yet the draft script wipes the whole table rather than only mis-copied fields.

### 37.1. Questions to Answer

- Can **ongoing copying** stop right now?
- Does the table hold records required under separate purposes/bases?
- What is the exact scope of mis-copied records?
- Who holds authority to approve deletion per policy?
- Can a dry-run manifest and row count run first?
- Which vendors, caches, backups, or pipelines need coordination?
- Who verifies post-run separately from the operator?
- Does this require data incident or statutory notification assessment?

### 37.2. Balanced Approach

An operator can **stop the leaking pipeline immediately** under defined response authority, while wide deletion requires proper **scope assessment and approval**. Run the script under a bounded role, log affected counts/targets, verify independently, and prepare safe rollback plans.

### 37.3. Never Wait for Approval While Leaks Continue

For pre-defined, low-risk, reversible containment, allow immediate execution followed by review. Never let rigid SoD force prohibited flows to keep running.

## 38. Secondary Case: AI System Requests New Data

An AI team using progress for lesson suggestions wants to add **support chat transcripts** to the feature store and feed predicted scores into scholarship priority decisions.

### 38.1. Decisions Never to Bundle

- Is using chat contents for training/inference necessary and lawful?
- Is moving from study help to scholarship decisions a **new higher-impact purpose**?
- Do chats contain third-party or sensitive info?
- Does the AI vendor hold secondary purposes?
- Does the model pose inference, bias, or discrimination risks?
- Are automated-decision and PIA/DPIA reviews required?
- Who approves each activity? Who deploys features/models?
- Can less data or non-AI methods decide scholarships?

### 38.2. One Approval Cannot Cover Both Changes

Data cleared for **lesson recommendations** is not cleared for **scholarship selection**. Separate assessments for **new purposes** and **new datasets**, avoiding one blanket `AI approved` flag.

### 38.3. Enforcement

Feature stores, APIs, model serving, and scholarship systems need **purpose gates**: jobs pull features strictly within approved contracts and recipients. Log model version changes and fire reviews whenever fields or downstream actions diverge from approval.

## 39. Lifecycle SoD Operational Checklist

### A. Governance Foundation

- [ ] Every processing activity has an assessed purpose, owner, and basis/conditions.
- [ ] High-risk transactions needing role separation are identified.
- [ ] SoD conflict matrix and specific approval authorities exist.
- [ ] RACI reflects reality, not merely paper org charts.
- [ ] DPO/privacy/legal roles are scoped cleanly without conflicts.
- [ ] Delegation, backup, and escalation policies exist.
- [ ] Risk tiers and policy-governed automation boundaries are defined.
- [ ] Multi-role staff cannot self-approve barred transactions.

### B. Permissions and Approvals

- [ ] Requesters and approvers authenticate to verified real individuals.
- [ ] Approvers hold matching authority over dataset/tenant/action.
- [ ] Approvals bind scope, version, recipient, and expiry.
- [ ] Material post-approval edits trigger re-evaluation.
- [ ] IAM/JIT limits execution rights and auto-expires.
- [ ] Operators cannot edit policies or verification logs.
- [ ] Admin grants undergo independent review and auditing.

### C. Data and Execution

- [ ] Jobs/APIs process strictly approved fields and subjects.
- [ ] Subject/tenant bindings block mis-directed data.
- [ ] Third-party data and valid exceptions are checked.
- [ ] Redaction/export inspection runs as needed.
- [ ] Recipients/channels verify before delivery and recheck at download.
- [ ] Staging files, links, queues, and copies carry expiry limits.
- [ ] Deletion and retention verify post-execution.
- [ ] Vendors are controlled on roles and rights support.

### D. Operations and Continuous Improvement

- [ ] Break-glass carries criteria, JIT, logs, and post-review.
- [ ] Independent audits preserve proof without hoarding raw data.
- [ ] Tests cover self-approval, two-account tricks, escalation, cross-tenant, replays, and retries.
- [ ] SLA tracking ensures controls never obstruct legitimate user rights.
- [ ] Metrics watch bypasses, exceptions, review quality, and real impact.
- [ ] Response plans handle out-of-scope jobs/approvals.
- [ ] PIA/DPIA screening covers high-risk activities.
- [ ] Review triggers fire on new SDKs, vendors, datasets, AI, or retention changes.

## 40. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “SoD means every action needs two signatures.” | Controls scale by risk; self-service and policy automation fit appropriately. |
| “Two accounts for one person equal two approvers.” | Link accounts to real humans and block transaction conflicts. |
| “Ticket approval is enough.” | Backends/jobs/storage must enforce scope and permissions. |
| “DPO always holds final sign-off on all processing.” | DPO carries specific legal/independent duties; do not assign operational decision liability. |
| “Approvers take statutory liability from the controller.” | Internal roles never replace statutory roles/duties under applicable law. |
| “Approvers must view all raw data.” | Supply sufficient evaluation info without expanding access needlessly. |
| “Operators with run rights can pick purposes.” | Execution rights must stay separate from defining/approving purposes. |
| “One approval allows all future purposes.” | Must check scope, version, conditions, and changes. |
| “Too few staff means SoD is impossible.” | Dynamic SoD, compensating controls, and automation help. |
| “Break-glass is a permanent admin password.” | Emergencies need scope, expiry, audits, and post-review. |
| “Two peers on one team are always independent.” | Inspect conflicts, decision power, and substantive checks. |
| “Reviewers just click Approve without reading.” | Require criteria/evidence and authority to reject or demand fixes. |
| “Signed DPA means the vendor owns everything.” | Verify actual roles, tech controls, contracts, and rights coordination. |
| “Retention deletion needs human sign-off per row.” | Approve policy once, automate execution, monitor exceptions. |
| “Users downloading own data always need manual approval.” | Scoped, authenticated self-service fits appropriately. |
| “Two signatures prevent mis-delivery.” | Require subject/recipient binding, download checks, and tests. |
| “More reviewers make data safer.” | Expanding viewers raises exposure; apply least privilege. |
| “Audits should store maximum personal data.” | Keep sufficient evidence while minimizing sensitive content and setting retention. |
| “Frontend permission checks suffice.” | Backends, adapters, queues, storage, and service accounts must enforce. |
| “Approval makes an unlawful activity legal.” | Never. Law and processing conditions cannot be waived internally. |

## 41. Self-Check Questions

**Q1.** An engineer proposes deletion, self-approves, and runs the script. What control is missing?

**Hint:** Assess SoD conflicts across request, approval, and execution by risk; need scope, independent approver, and verification.

**Q2.** Why do two accounts belonging to one employee fail maker–checker?

**Hint:** Lack of two independent individuals; one human still self-legitimizes decisions.

**Q3.** A user downloads their own profile. Must staff always approve?

**Hint:** No. Properly authenticated/authorized scoped self-service fits risk without obstructing rights.

**Q4.** A DPO is assigned to decide all system purposes and monitor those same decisions. What is wrong?

**Hint:** Evaluate legal role, independence, and conflicts of interest; the DPO is not default decider of all purposes.

**Q5.** Approved ticket names Subject A, yet the job runs Subject B via an altered API parameter. Is SoD intact?

**Hint:** No. Missing backend binding across case/version/subject/scope and live execution.

**Q6.** A vendor signed a DPA yet its support staff can export all records freely. What is needed?

**Hint:** Check permissions, workflows, recipients, audits, and rights-support clauses; DPAs never replace live controls.

**Q7.** Why is approving a retention policy once for automated scheduled deletion often better than per-row approvals?

**Hint:** Separates policy decisions from execution alongside outcome monitoring; cuts empty bureaucracy.

**Q8.** An operator must lock a public link immediately upon leak detection. Must they wait for two approvers?

**Hint:** Not necessarily. Pre-defined emergency containment executes immediately with audits and post-review; never delay cutting harm.

**Q9.** If an approver can edit/delete logs of actions they approved, what risk persists?

**Hint:** Trails can be concealed; require separated permissions and independent audits.

**Q10.** A data-sharing requester swaps the recipient after approval. How to handle?

**Hint:** Material change; re-verify recipient and re-approve/re-assess per risk.

**Q11.** A two-person team shares both product and engineering. How can SoD work?

**Hint:** Transaction-level dynamic SoD, automated gates, JIT, independent audits, and compensating reviews; block banned self-approvals.

**Q12.** Why can a reviewer often approve export scope without reading full medical files?

**Hint:** Check metadata, subject, purpose, data categories, permissions, and manifests; restrict raw records per need-to-know.

**Q13.** Does approving event schema v3 automatically cover v4 adding phone numbers?

**Hint:** No. Approvals bind to scope/version; adding fields requires matching change review.

**Q14.** An AI assistant approved for lesson suggestions is reused to screen out scholarships. What must be checked?

**Hint:** New purpose, high impact, basis/conditions, fairness, rights, recipients, risk assessment, and approval authority.

## 42. Case Exercise: Designing SoD for a Multi-Organization Learning Platform

**Context:** Hypothetical platform **EduControl** serves schools and enterprises with accounts, progress, support history, accessibility-related sensitive data, analytics, email vendor, recommendation AI, and backups. Currently:

- Product managers self-approve new purposes and tell engineers to enable SDKs.
- One engineer holds DB read, data export, IAM role-grant, and audit-delete privileges.
- Support can edit recipient emails after privacy approves DSARs.
- Retention deletion jobs lack policy owners or outcome logs.
- Operator break-glass rights never expire.
- Vendors send files to requester emails without verifying tenants.
- The DPO must sign every release and bear full liability for incidents.
- Scholarship systems want to consume AI labels built for learning support.
- Learners requesting routine own data wait through three manual approvals.

### Assignment Tasks

1. **List SoD conflicts** in current roles, separating static and dynamic.
2. **Identify harm to individuals** for each flaw, rather than merely writing “missing control.”
3. **Draft RACI** for at least six flows: SDKs, DSAR exports, deletion, access grants, vendor sharing, and AI.
4. **Build conflict matrix** covering request–approve, approve–execute, execute–audit, and policy-edit–check.
5. **Design approval tiers** by impact, sensitivity, scale, recipients, and reversibility.
6. **Position DPO/privacy/legal** cleanly in advisory/oversight versus authorized decision-makers under applicable law.
7. **Design DSAR workflow** protecting subject, tenant, redaction, recipient, and channel while keeping low-risk self-service.
8. **Design deletion workflow** uniting approved retention policy, bounded job privileges, legal holds, and post-verification.
9. **Design break-glass** with criteria, JIT, independent audit, post-review, and anti-abuse controls.
10. **Design job/CI gates** stopping operators from altering scope, disabling audits, or shipping out-of-contract SDK fields.
11. **Govern vendors**: authenticate controller requests, verify tenants, delivery channels, and support evidence.
12. **Design fairness/PIA checks** for shifting AI from support to scholarships and name decision approvers.
13. **Set access and retention** for audits, tickets, temp exports, links, tokens, and backups.
14. **Write at least fifteen test cases** covering self-approval, same-person dual accounts, replayed approvals, cross-tenant, recipient tampering, job retries, and break-glass expiry.
15. **Propose KPIs** measuring both security/controls and timely user rights execution.
16. **Draft response plan** when an export went out wrong and the executor holds log-delete access.

### Passing Criteria

The design must prove **proposers cannot self-legitimize barred transactions, approvers hold proper authority, executors process strictly approved scope, recipients are verified, and executors cannot erase evidence**. Simultaneously, regular users exercise routine rights unhindered by needless red tape. Strong answers choose **zero personal data sharing** whenever aggregates meet goals, rather than piling on signatures.

## 43. Takeaways

**Separation of Duties in Approval and Execution** allocates decision rights, execution permissions, and verification duties so no single individual or account controls a sensitive data operation unchecked. It never implies waiting on two signatures for every trivial event. **Good SoD targets real conflicts, proportional risk, and technical enforcement points**.

Under Privacy by Design, combine **conflict matrices, RACI, maker–checker, least privilege, JIT, scope- and version-bound approvals, backend authorization, independent verification, tamper-evident audits, retention, and monitored emergency procedures**. Every step safeguards privacy goals: **minimal data, right purpose, right recipients, right duration, executable individual rights, and assessed risks**. An accountable system proves not just “who signed,” but **what was approved, who executed, exactly what ran, and who verified the outcome independently**.
