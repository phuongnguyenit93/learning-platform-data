# Procedures and Work Instructions

Procedures and work instructions translate governance requirements, information security policies, and standards into activities that can be executed, verified, and improved. A procedure describes how a workflow is initiated, who participates, how responsibilities and decisions are allocated, how steps follow one another, and what outcomes must be recorded. A work instruction drills down into a specific task, detailing exactly how the performer must operate to meet the requirement correctly.

Within the **SECURITY_GOVERNANCE_RISK** module, these two document types help organizations implement controls, delineate accountability, and produce evidence for decision-making, monitoring, and audits. Effective documentation must match the risk profile and user capability, reflect approved practices, and stay updated as technology, responsibilities, or requirements evolve.

## 1. Role of procedures and work instructions in the documentation system

Organizations typically maintain several document types to manage information security, each serving a distinct purpose and level of detail. Naming may vary across organizations, so terms must be defined consistently in document control rules.

| Document type | Question answered | Typical content |
|---|---|---|
| Policy | What does the organization commit to and require? | Principles, objectives, scope, and high-level responsibilities |
| Standard | What are the minimum requirements or mandatory criteria? | Configuration levels, technical requirements, thresholds, or verifiable criteria |
| Procedure | In what sequence and under what responsibilities is work organized? | Triggers, roles, execution steps, decisions, exceptions, outputs, and record keeping |
| Work instruction | How is a specific task carried out? | Prerequisites, detailed actions, tools, expected outcomes, and error handling |
| Form / Template | What information must be collected and in what structure? | Data fields, questions, confirmation checkboxes, and approval sections |
| Record | What actually occurred? | Request tickets, logs, approval records, minutes, and completion evidence |

The relationship between documents can be illustrated as follows:

~~~mermaid
flowchart TD
    P[Policy<br/>Direction and Principles]
    S[Standard<br/>Mandatory Requirements]
    R[Procedure<br/>Sequence and Accountability]
    W[Work Instruction<br/>Specific Operations]
    F[Forms and Recording Tools]
    E[Records and Evidence]
    P --> S
    P --> R
    S --> R
    R --> W
    R --> F
    W --> F
    F --> E
~~~

Not every procedure requires a separate work instruction. For straightforward workflows, performers can follow the steps directly within the procedure. For technical tasks that are complex, error-prone, or high-impact, dedicated work instructions reduce mistakes and support training.

Documents must remain consistent. A procedure must not introduce requirements contradicting a policy or standard; a work instruction must not permit actions that bypass authority or mandated approvals.

## 2. Distinguishing procedures and work instructions

The core difference lies in scope and granularity.

A **procedure** describes a workflow from trigger or request through completion. It answers:

- When does the procedure apply, and what is the starting condition?
- Who is accountable for executing, reviewing, approving, and monitoring?
- What major steps must occur, and in what order?
- At each decision point, which condition leads to which processing branch?
- When exceptions, incidents, or missing information occur, who handles escalation?
- Which outputs and records must be created, stored, and inspected?

A **work instruction** guides a specific task within one or more steps of a procedure. It answers:

- What permissions, tools, and inputs must the performer prepare?
- Where must actions be executed, and in what exact sequence?
- Which values must be entered or verified?
- What does a correct result look like?
- When errors or unexpected results occur, where should work stop and who should be notified?
- What evidence proves the task is complete?

| Criterion | Procedure | Work instruction |
|---|---|---|
| Scope | An entire process or end-to-end workflow | A single task or specific operation |
| Audience | All roles participating in the process | Personnel directly executing the task |
| Focus | Accountability, sequence, decisions, and coordination | Operational steps, conditions, and outcomes |
| Granularity | Sufficient to understand and coordinate work | Detailed enough for consistent execution |
| Common changes | Shifts in roles, approval flows, policies, or processes | Changes in UI, commands, tools, or operational steps |
| Example | Access provisioning and revocation procedure | Guide for creating an account in the identity management system |

One procedure may reference multiple work instructions. For example, an incident response procedure may point to instructions for isolating endpoints, collecting logs, locking accounts, or restoring from backups. Each instruction must clarify which step uses it and who is authorized to execute it.

## 3. When is each document type needed?

Do not create documents simply to inflate record counts. Start from requirements, risks, and operational needs.

Create a **procedure** when:

- Work spans multiple roles or business units.
- There are approval steps, decision gates, or escalation requirements.
- Consistent execution across teams must be ensured.
- Evidence must be retained to prove accountability and outcomes.
- Errors could significantly impact data, services, obligations, or risk appetite.
- Timelines, service levels, or exception handling rules must be clearly defined.

Create a **work instruction** when:

- A task involves multiple steps or depends on a specific tool.
- Performers need step-by-step guidance to avoid mistakes.
- Incorrect execution could cause data loss, service disruption, or unintended privilege escalation.
- Work is performed frequently by multiple people.
- New staff require training and competency verification before acting independently.
- Standardized evidence collection or result verification is needed.

Simple, low-risk tasks may only need a checklist or brief guide. Conversely, privileged operations on critical systems may require rigorously vetted work instructions, restricted access, pre-approval, and post-execution verification.

## 4. Minimum structure of a procedure

A procedure must contain enough information for readers to grasp its purpose, scope, roles, and workflow. A reference structure includes:

| Component | Required content |
|---|---|
| Purpose | Why the procedure exists and the intended outcome |
| Scope | Business units, systems, data, applicable scenarios, and exclusions |
| Related documents | Linked policies, standards, procedures, or forms |
| Terms | Acronyms and concepts requiring uniform interpretation |
| Roles and responsibilities | Requester, executor, reviewer, approver, monitor, and risk owner |
| Trigger condition | Event or request that initiates the procedure |
| Inputs | Required information, approvals, data, or prerequisites |
| Execution steps | Sequence, accountable roles, checks, and decision points |
| Exceptions and escalation | Handling missing prerequisites, SLA breaches, or out-of-authority cases |
| Outputs and records | Deliverables, evidence, storage location, and retention period |
| Metrics and monitoring | Tracking turnaround time, quality, and backlogs |
| Document control | Owner, approver, version, effective date, and review schedule |

Not every procedure needs identical length across all sections. Simple sections may be combined, provided users can still locate critical information easily.

## 5. Minimum structure of a work instruction

A work instruction must be concrete enough for an authorized, competent person to complete the task. A reference structure includes:

1. **Title and document ID:** identifies the task and version.
2. **Purpose and scope:** describes the task, system, or environment covered.
3. **Performer:** required role, access rights, and competency.
4. **Prerequisites:** required approvals, tickets, change windows, backups, or notifications.
5. **Tools and inputs:** devices, applications, commands, data, and credentials required.
6. **Operational steps:** clear order where each step states an action and expected outcome.
7. **Checkpoints:** pass verification conditions, limits, and stop triggers.
8. **Error and anomaly handling:** rollback steps, evidence preservation, and escalation.
9. **Outputs and records:** details to record, storage location, and completion confirmation.
10. **References and version control:** linked procedure, owner, approval, and effective date.

A well-written operational step typically follows the pattern: **condition -> action -> expected outcome -> verification method -> failure handling**.

For example, the instruction "check accounts" is too broad. A concrete instruction might direct the performer to open the account list using a defined filter, reconcile each account against current HR records and active approvals, log mismatches, and route them to the system owner for confirmation prior to revocation. Specific UI details or commands must be verified against the active toolset.

## 6. Writing clear and verifiable steps

Procedures and work instructions require direct, consistent, and verifiable language. Every step should designate an accountable role and an expected outcome.

Do:

- Use concrete action verbs such as "submit request," "reconcile," "approve," "log," "revoke," or "verify."
- Name explicit roles instead of vague phrases like "relevant department."
- Specify conditions and deadlines whenever they affect decisions.
- Distinguish mandatory actions from recommendations.
- Define the output of each step, such as an approved ticket or updated record.
- Use identical terminology for the same role, system, and record type.
- Place warnings immediately before high-impact actions.

Avoid vague phrasing:

| Unclear phrasing | Verifiable phrasing |
|---|---|
| Handle promptly | Complete within the defined SLA by priority level; if at risk of delay, notify the process owner |
| Check appropriately | Reconcile the request, approved entitlements, and actual state; record the outcome |
| Notify relevant parties | Send notification to the designated role via the official channel and log the timestamp |
| Approve when needed | Proceed to the next step only after receiving approval from the authorized approver |
| Ensure safety | Execute specified controls and verify against criteria documented in the guide |

Words like "usually," "if appropriate," or "when needed" can be useful only if accompanied by who decides and based on what criteria. Otherwise, performers will interpret them inconsistently.

## 7. Designing workflows and decision points

Procedures should depict the sequence and branching paths. A simple diagram helps readers see the starting point, responsibilities, approvals, and completion conditions.

~~~mermaid
flowchart TD
    A[Receive Request] --> B[Verify Completeness]
    B --> C{Information Complete?}
    C -->|No| D[Request Supplement and Track]
    D --> B
    C -->|Yes| E[Assess Risk and Scope]
    E --> F{Approval Required?}
    F -->|Yes| G[Submit to Authorized Approver]
    G --> H{Approved?}
    H -->|No| I[Reject or Request Revision]
    H -->|Yes| J[Execute Task]
    F -->|No| J
    J --> K[Verify Outcome]
    K --> L{Meets Requirements?}
    L -->|No| M[Remediate or Escalate]
    M --> K
    L -->|Yes| N[Save Evidence and Close Request]
~~~

Diagrams do not replace written procedure text. Each critical step still requires roles, inputs, criteria, outputs, and records. For complex branching workflows, separate the high-level overview diagram from detailed instructions to preserve readability.

Decision points must be phrased as determinable conditions. For instance, "approved" must tie to an approval level and evidence; "meets requirements" must have verification criteria; "escalate" must identify the recipient and timeframe.

## 8. Embedding accountability into procedures

A procedure that lists steps clearly without clear ownership can still fail. It is necessary to establish who executes, who holds ultimate accountability, who is consulted, and who must be informed.

A RACI matrix can be used:

- **R — Responsible:** the person directly performing the work.
- **A — Accountable:** the person ultimately answerable for the outcome.
- **C — Consulted:** people providing input before a decision or action.
- **I — Informed:** people who must be notified.

Example for an access provisioning procedure:

| Activity | Requesting Manager | System Owner | IAM / IT Team | Information Security |
|---|---|---|---|---|
| Submit request | R | I | I | I |
| Confirm business need | R | A | I | C |
| Assess privileged access | C | A | C | R/C as assigned |
| Provision approved access | I | A | R | I |
| Verify and retain evidence | I | A | R | C |
| Periodic access review | C | A | R | C |

This matrix is illustrative; organizations must define actual responsibilities. Each activity should have one clear A. Where multiple units co-execute, specify handoff points and who certifies the outcome.

Do not use RACI to override legal responsibilities or formal authorities established within the organization. When conflicts arise between documents, resolve them through document governance and delegation rules.

## 9. Tailoring procedures and work instructions to risk

Document granularity and control rigor should be proportionate to the impact of errors.

For low-risk tasks, a brief procedure or checklist may suffice. For tasks involving privileged access, sensitive data handling, critical system changes, or incident response, documentation must clearly define approvals, segregation of duties, outcome verification, evidence retention, and stop conditions.

When determining level of detail, consider:

- Severity of impact if executed incorrectly.
- Reversibility and recoverability.
- Complexity and execution frequency.
- Experience and competency of performers.
- Number of roles or units involved.
- Rate of change in tools and environments.
- Compliance, contractual, and audit requirements.

Do not embed every technical command inside high-level procedures. Keep accountability flows in the procedure and place frequently changing mechanics inside corresponding work instructions. This allows UI or tool updates without rewriting the entire process while preserving cross-document linkages.

## 10. Lifecycle of developing and maintaining documentation

Procedures and work instructions must be managed as controlled documents. A reference lifecycle includes:

1. **Identify need:** uncover new requirements, risks, audit findings, or unstandardized work.
2. **Assign owner:** designate someone accountable for content and suitability.
3. **Gather inputs:** review policies, standards, current workflows, business needs, and practitioner feedback.
4. **Design flow:** define triggers, roles, steps, decisions, exceptions, and outputs.
5. **Draft:** write content using standardized templates and terminology.
6. **Technical review:** have operations, information security, legal, or relevant teams validate their respective parts.
7. **Pilot test:** run a walkthrough or test on a representative case to spot missing steps, ambiguities, and operational risks.
8. **Approve:** route to the authorized level prior to publication.
9. **Publish and train:** distribute the effective version to target audiences, brief changes, and verify competency if needed.
10. **Monitor and review:** assess effectiveness, feedback, incidents, changes, and findings.
11. **Revise or retire:** manage new versions, retain history, and prevent use of obsolete versions.

Document owners must set review cycles based on risk and internal requirements. Beyond periodic reviews, reassess immediately upon major changes to systems, roles, tools, obligations, or post-incident findings.

## 11. Version control, approval, and distribution

Documents must display metadata so users can verify whether they hold an approved, active version.

Control metadata typically includes:

| Field | Purpose |
|---|---|
| Document ID | Unique identification |
| Document title | Clearly states the process or task |
| Owner | Accountable for content and reviews |
| Author and reviewer | Records contributors involved in drafting |
| Approver | Identifies publication authority |
| Version | Distinguishes revisions |
| Issue and effective dates | Establishes when the document takes effect |
| Next review date | Ensures scheduled periodic review |
| Classification and audience | Controls access and distribution |
| Change history | Explains what changed and why |

Organizations must designate the official repository and distribution method. Printed, downloaded, or local copies can go stale; users must know how to verify the current version. When a new version is published, old versions must be marked obsolete or archived per rules to prevent accidental use.

Documents may contain sensitive details such as system names, administrative commands, internal paths, or response playbooks. Therefore, read and edit permissions must match the target audience. Not every work instruction should be broadly accessible.

## 12. Testing and verifying feasibility

Before publishing, test the document with the people who will execute the work. Authors often carry implicit assumptions unfamiliar to users, so desk reviews alone are insufficient.

A walkthrough session can check:

- Do users understand when to initiate the process?
- Is there enough information to identify who is accountable at each step?
- Are inputs and approval prerequisites realistically available?
- Are rejection, missing info, technical error, and SLA breach branches documented?
- Do required tools, permissions, and data actually exist?
- Can performers recognize a correct outcome and how to save evidence?
- Are any steps redundant, contradictory, or requesting duplicate info?

For technical work instructions, test in an appropriate, controlled environment. Never test potentially disruptive or production-altering commands without approval and safeguards. Log discovered issues, owners assigned to fix them, and re-test results.

## 13. Managing exceptions and emergency situations

Not every situation follows the standard path. Procedures must describe exception handling rather than leaving staff to skip control steps informally.

An exception handling section should specify:

- What conditions qualify as an exception and acceptable justifications.
- Who has authority to request, review, and approve exceptions.
- Resulting risks and compensating controls.
- Duration, scope, and affected systems.
- Logging, notification, and tracking mechanisms.
- Conditions for closing or re-evaluating the exception.

For emergency situations, a procedure may authorize an expedited workflow within pre-approved limits. However, specify who can trigger it, how decisions are logged, interim safeguards, and post-event review timing. Emergency paths must never become routine shortcuts to bypass normal governance.

If a work instruction no longer matches the current system version or environment, the performer must halt at a safe checkpoint, notify the owner, and follow an approved alternative. Guessing commands or workarounds introduces new risks.

## 14. Records and evidence proving execution

Procedures define what must be done; records demonstrate it was done. Organizations must identify what evidence is generated at each step and how it is protected.

Example:

| Procedure step | Record or evidence |
|---|---|
| Request intake | Ticket or form with ID, requester, and timestamp |
| Completeness check | Verification outcome and supplemental info |
| Risk assessment | Assessment record, classification, and proposed measures |
| Approval | Approval trail from the proper authority |
| Execution | Action logs, system output, or work confirmation |
| Outcome verification | Evidence cross-checked against acceptance criteria |
| Exception handling | Decision, rationale, compensating controls, and expiration |
| Closure | Completion confirmation, closer identity, and archive location |

Evidence requires provenance, timestamp, scope, creator or verifier, and traceability. Protect records from unauthorized alteration, restrict access, and enforce organizational retention schedules.

A single screenshot may illustrate point-in-time state, but it may not prove who approved the action or that the full workflow occurred. Where needed, combine tickets, system logs, approvals, and post-action confirmations.

## 15. Monitoring the effectiveness of procedures and work instructions

After publication, monitor whether documentation helps achieve desired operational outcomes. Metrics should reflect quality, timeliness, errors, and compliance.

Reference metrics include:

- Percentage of requests completed within defined SLAs.
- Percentage of records containing complete mandatory approvals and evidence.
- Number of rework cases caused by unclear instructions or missing steps.
- Count of active exceptions and average exception duration.
- Number of audit findings tied to procedural non-compliance.
- Percentage of performers trained or competency-verified.
- Frequency of work instruction revisions driven by tool or UI changes.
- Count of recurring incidents or errors tied to the same step.

Each metric requires a definition, data source, owner, frequency, and action threshold. A high completion rate does not prove effectiveness if tickets are closed without checking outcomes. Likewise, do not pursue "zero exceptions" at all costs; controlled, approved exceptions may be necessary—what matters is understanding their cause, scope, and risk level.

When recurring errors appear, investigate whether the root cause lies in document clarity, training, tooling, permissions, workload, or process design. Tweaking wording without addressing operational root causes will not improve outcomes.

## 16. Practical example: Access provisioning procedure and account creation work instruction

A new employee requires access to the HR management system. The organization maintains an access provisioning procedure and a work instruction for the Identity and Access Management (IAM) team.

The **Access Provisioning Procedure** outlines the full flow:

1. The direct manager submits a request via the official channel specifying the user, system, role, and business justification.
2. The system owner validates the need and confirms appropriate privileges.
3. If the request involves privileged rights or sensitive data access, it routes to additional approval per policy.
4. The IAM team verifies approvals, provisions access, and records the result.
5. The requester or system owner verifies the provisioned rights are accurate.
6. The IAM team archives evidence and closes the ticket.
7. Access is reviewed or revoked upon role change, termination, or expiration.

The procedure also specifies handling for incomplete requests, rejections, emergency access, and out-of-authority requests.

The **Account Creation Work Instruction** details the IAM operator's task:

- Verify the ticket carries valid approval for the correct system.
- Match the user's identity against the organization-designated authoritative source.
- Select the exact approved role group.
- Execute creation steps in the IAM tool per current operating guidance.
- Confirm the account belongs to the right user and effective permissions match the request.
- Log account ID, timestamp, executor, and verification results in the ticket.
- If identity cannot be verified or displayed permissions differ from approval, stop further steps and escalate to the system owner.

In this example, the procedure ensures requests pass through proper accountability and approvals. The work instruction helps IAM staff execute consistently. Tickets, approvals, and logs serve as evidence for owners, oversight functions, or audits later.

## 17. Another example: Incident response procedure and device isolation instruction

When the organization detects a workstation showing signs of malware, the incident response procedure governs alert intake, severity triage, command coordination, notification, evidence preservation, recovery, and lessons learned.

The device isolation work instruction guides an authorized specialist:

1. Verify device ID, user, and incident ticket.
2. Check isolation prerequisites and confirm execution authority.
3. Execute isolation via the approved endpoint management tool.
4. Confirm network connectivity has been restricted as intended.
5. Log timestamp, executor, outcome, and relevant details.
6. Notify the incident commander to decide subsequent investigation steps.

The instruction must explicitly state boundaries: the performer must not delete data, reinstall the OS, or power down the device if doing so could destroy evidence without authorization from the designated lead. Cases where the tool fails or results cannot be confirmed must be escalated per procedure.

This example demonstrates how work instructions must account for operational impact and evidence preservation requirements, particularly during incident response.

## 18. Common pitfalls

- Writing procedures as lists of technical commands without defining roles, approvals, and outputs.
- Writing work instructions so broadly that new staff still have to guess.
- Duplicating the same content across multiple documents without synchronization mechanisms when changes occur.
- Failing to name who holds authority to approve or handle exceptions.
- Using vague words like "soon," "appropriate," or "as needed" without criteria.
- Leaving outdated commands or UI screenshots in instructions without review dates.
- Failing to test documentation with actual performers.
- Neglecting training or communication when issuing new versions.
- Failing to retire old versions, leading to accidental use of obsolete documents.
- Omitting required records and evidence at each step.
- Closing requests immediately after execution without verifying outcomes.
- Allowing emergency procedures to become routine paths without investigating root causes.

## 19. Pre-publication self-review checklist

Document owners can use the following checklist to review drafts:

| Question | What to verify |
|---|---|
| Are purpose and scope clear? | Readers know which tasks, systems, and cases the document covers |
| Does it align with policies and standards? | No conflicting requirements or overreach of authority |
| Are roles and decision rights clear? | Executors, accountable owners, and approval levels are identified |
| Are inputs and outputs defined? | Required inputs and expected deliverables are explicit |
| Do steps have sequence and check criteria? | Every step names an action, performer, and expected outcome |
| Are exception branches covered? | Stop conditions, error handling, and escalation paths exist |
| Is the work instruction executable? | Tools, permissions, and steps have been verified |
| Is required evidence specified? | Record types, storage locations, and owners are clear |
| Has it been tested with users? | Walkthrough or controlled pilot completed |
| Is document control complete? | Owner, approver, version, and effective date are present |
| Are training and review plans ready? | Users receive the active version and know how to provide feedback |

## 20. Learning outcomes self-check

Upon completing this lesson, learners should be able to:

1. Distinguish between policies, standards, procedures, work instructions, forms, and records.
2. Explain when a procedure is required versus when a work instruction is needed.
3. Structure a procedure covering purpose, scope, roles, sequence, exceptions, and records.
4. Write operational instructions containing prerequisites, actions, expected outcomes, and verification methods.
5. Assign accountability and approval authority to steps via role descriptions or RACI.
6. Calibrate granularity to match risk and performer competency.
7. Manage document lifecycles, versioning, approvals, distribution, and reviews.
8. Collect evidence and monitor effectiveness to drive process improvement.

Procedures and work instructions deliver value when users execute work within proper authority, outcomes are verifiable, and evidence is retained under control. When documentation is risk-based, tested with practitioners, and updated with real-world changes, organizations have a stronger foundation for upholding policies, assigning accountability, and demonstrating information security risk governance.
