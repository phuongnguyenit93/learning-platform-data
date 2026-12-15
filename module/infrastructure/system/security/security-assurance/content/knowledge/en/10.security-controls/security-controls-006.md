# Manual Controls

## Learning Objectives

After this lesson, you will be able to:

- Explain a **manual control** in security assurance and distinguish it from an **automated control** and a **hybrid / IT-dependent manual control**.
- Design a manual control with clear **objectives, triggers, frequency, scope, executor, approver, exception-handling criteria, and evidence**.
- Analyze controls such as **change approvals, access reviews, security exception evaluations, manual review of scan findings, and remediation verification**.
- Evaluate **design effectiveness** and **operating effectiveness** without confusing having a checklist or signature with evidence that the control truly operated.
- Link **risk → security requirement → manual control → execution → evidence → finding → remediation → residual risk**.
- Build repeatable verification workflows, overdue tracking, and manual/automated improvements across the development and operations lifecycle of a Java/Spring Boot system.

## 1. What Is a Manual Control?

A **security control** is a technical, organizational, or procedural measure intended to alter the likelihood or impact of a risk against security objectives. A **manual control** is a control in which one or more **humans must perform a meaningful action, evaluation, or decision** to manage risk. Tools may assist by delivering data, sending reminders, and storing records, yet the critical judgment or verification step is **not executed fully automatically by the system**.

Example: a change granting the `EXPORT_ALL_GRADES` permission in production must be reviewed by an authorized person independent of the requester to **evaluate the business justification, reconcile against least-privilege policy, and approve** before an operator provisions the permission. The ticket and form may be auto-generated, yet the evaluation and approval constitute a manual control.

Manual controls suit situations requiring contextual understanding, business reasoning, or risk judgment that an automated rule cannot fully express. However, **humans can forget, carry bias, get overloaded, or rubber-stamp approvals**. Therefore, manual controls must be designed so they can be **executed consistently, traced, and verified with evidence**.

In the **SECURITY_SECURITY_ASSURANCE** program, a manual control is never deemed effective merely because it appears in a policy. It must be proven to run on the right targets, at the right time, by authorized personnel, using sufficient information, and producing remediation for deviations.

### 1.1. Three Control Forms by Automation Level

| Form | Decision Component | Example | Evidence to Inspect |
| --- | --- | --- | --- |
| **Manual control** | A human directly performs an assessment, verification, or operation step. | Security lead reviews a partner integration design and signs off risk comments. | Review record with content, executor, timestamp, outcome, and findings. |
| **Automated control** | System automatically applies a predefined rule. | Pipeline blocks a build when a mandatory security test fails. | Rule/version, CI run, gate-edit permissions, and build status. |
| **IT-dependent manual / hybrid control** | System generates a report/alert; humans rely on it to review/decide. | IAM exports a permission list; service owner reviews each permission and requests revocations. | Quality of source report **and** evidence of human review, decisions, and revocation outcomes. |

**Having tools does not mean a control is automated.** If a tool merely emails someone without ensuring anyone evaluated the contents, the workflow retains a manual component requiring verification. Conversely, a human approving a dashboard does not mean every downstream step is manual; the backend may automatically execute permission grants or revocations.

### 1.2. Two Questions to Identify a Manual Control

1. Without a human performing this step, **would the mechanism preventing/investigating/detecting the risk still operate sufficiently per requirements**?
2. Can you point to **a specific human decision or action**, with verifiable inputs and outputs, rather than just a generic "reviewed" status?

If network change checks are automatically blocked by policy-as-code and humans only receive FYI notifications, the primary preventive control is **automated**; humans may play an oversight role. If the system only flags a risky config and an expert must assess and decide whether to roll back, it is a **hybrid control**.

## 2. When Should Manual Controls Be Used?

Never assume humans are always better than automation or vice versa. Choose the model based on the **threat/risk scenario**, data characteristics, expressibility as rules, decision explainability needs, and operational cost.

| Context | Why May Humans Be Needed? | Suggested Tool Pairing |
| --- | --- | --- |
| **Complex business authorization** | Teacher permissions depend on class assignments, contract status, and usage purpose. | Automated runtime authorization checks; manual review of special privileges, exceptions, or role changes. |
| **Architectural changes** | New trust boundaries and security objective impacts require analysis. | Threat modeling checklists, data-flow diagrams, tests, and tickets supporting reviewers. |
| **Evaluating scanner outputs** | Scanner severity lacks exploit context and business impact. | Automated scanning and grouping; experts confirm status and prioritize by risk. |
| **Accepting residual risk** | Trade-off decisions must align with risk appetite, authority, obligations, and consequences. | System logs approvals, enforces expirations, sends reminders, and blocks out-of-scope use. |
| **Incident response lacking full playbooks** | Indicators, impact, and unforeseen options must be weighed. | Automated telemetry aggregation, incident creation, alerting; incident commander decides. |
| **Periodic access reviews** | Managers know who still legitimately needs which permissions. | Automated complete list export, reminders, revocation, and post-review reconciliation. |

**Do not use manual approval as the sole measure** to stop a repeatable technical exploit path. For example, having someone sign off that an API is secure does not replace **server-side resource-level authorization** when requests arrive. Manual controls support designing, verifying, and governing automated controls; they do not by themselves provide runtime authorization.

## 3. Types of Manual Controls by Purpose

Manual controls can be classified by **when they act on risk**:

| Type | Purpose | Example | Limitations |
| --- | --- | --- | --- |
| **Preventive** | Stop risky activity before it is permitted to proceed. | Two independent reviewers approve granting special production privileges. | Superficial reviews can let flawed decisions slip through. |
| **Detective** | Detect control drift or anomalous behavior after activity occurs. | Monthly service owner reconciliation of actual permissions against approved lists. | Intervals between reviews may harbor undetected risk. |
| **Corrective** | Return the system to a compliant state after finding a flaw. | Control owner verifies a patch and reopens if the flaw persists. | Closing findings without retesting fails to prove remediation. |
| **Directive** | Establish rules and behavioral guidance. | Mandatory training on secrets handling for operational staff. | Completing training does not prove every real operation is compliant. |
| **Compensating** | Reduce risk when the expected control is not fully available. | Special manual review for a change flow during a temporary exception window. | Must prove sufficient risk reduction; does not remove the primary flaw. |

These are **overlapping labels**: access reviews are detective when hunting unnecessary permissions; post-review revocations are corrective; approving new access requests is preventive. When designing, specify **which concrete action** performs which function.

## 4. Structure of a Verifiable Manual Control

A manual control should have a design record containing these components:

| Component | Mandatory Question | Example |
| --- | --- | --- |
| **Control ID and requirement** | Which risk objective and requirement does it support? | `MAN-IAM-01`: privileged access review. |
| **Scope** | Which assets, environments, users, and data does it cover? | All production permissions of `learning-platform`. |
| **Trigger/frequency** | When must it execute? Are there post-incident or post-change triggers? | Before each special privilege grant; periodic review cycle. |
| **Inputs** | Which records, reports, and context does the reviewer need? | Runtime permission list, owner, business purpose, last-used date from available data. |
| **Activity** | Which specific checks must the reviewer perform? | Compare granted permissions against job need and active approvals. |
| **Decision criteria** | What counts as valid, invalid, or insufficient data? | `KEEP`, `REVOKE`, `INVESTIGATE` with justification. |
| **Executor/independence** | Who reviews and who is barred from self-approval? | Service owner or delegate; no self-approval of personal privileges. |
| **Outputs and evidence** | What is retained so others can re-verify? | Report snapshot, per-item decisions, approver, timestamps, revocation tickets. |
| **Exception tracking** | How are excess permissions, missing data, or overdue items handled? | Findings, assignee, internal SLA, escalation. |
| **Effectiveness check** | Who verifies reviews were executed properly? | Assurance reviewer samples and reconciles runtime permissions. |
| **Reassessment conditions** | When does the control design become invalid? | Changes to IAM/IdP, role model, or report sources. |

A statement like *"management reviews access regularly"* omits most necessary information. Conversely, a concrete standard need not dictate every mouse click: the **standard** sets requirements, the **SOP/runbook** describes execution, and the **control record** links both to outcomes and evidence.

### 4.1. Designing on the Principle of "Specify Who Does What"

**Who:** executing reviewer, accountable system owner, approver, and independent verifier when needed.

**What:** not just "review," but reconcile data, note discrepancies, decide handling, and track completion.

**When:** prior to granting access, post-change, on schedule, upon alert, or upon signs of privilege abuse.

**By what criteria:** is the permission needed, approved, bound to the right identity, time-limited, and within risk limits?

**With what evidence:** list origin, snapshot version, commentary, decision, actor, timestamps, remediation requests, and re-verification outcomes.

## 5. Example 1: Manual Access Review

### 5.1. Risk Scenario

A learning platform lets operators access grade data via privileged accounts. Staff switch teams, leave, or receive temporary permissions that are never revoked. **Threat scenario**: a compromised account or an actor no longer needing access uses leftover privileges to read/alter data.

Control `MAN-IAM-01` is designed to **detect and remediate unneeded privileges** by reconciling runtime permissions against business need. The organization hypothetically runs it periodically and adds triggers when users change roles, incidents occur, or IAM models change. **No single default cycle fits all organizations**; frequency must reflect risk level and applicable obligations.

### 5.2. Execution Process

1. **Prepare data source:** IAM exports all in-scope permissions, including human accounts, service accounts, and inherited permissions if relevant. Record timestamp, filters, environment, and query version.
2. **Verify completeness:** reconcile account counts, source systems, roles/groups, and inherited permissions; never assume a report is complete simply because a CSV downloaded.
3. **Assign reviewers:** service owners or authorized delegates who understand business needs, with backup reviewers and rules blocking self-certification.
4. **Review each permission/binding:** assess functional need, expiration, link to system owner, special privileges, and changes since prior approval.
5. **Record decision:** `KEEP` (with justification), `REVOKE` (no longer needed), `INVESTIGATE` (insufficient data), plus comments; avoid bulk `KEEP` without rationale for high-risk permissions.
6. **Execute revocation:** open tickets for Operator / IAM service; ensure permissions are modified **on the source system**, not merely in the review spreadsheet.
7. **Reconcile:** verify runtime permissions post-action and track incomplete or escalated items.
8. **Archive records:** review outcomes, per-permission decisions, change history, revocation evidence, and active exceptions.

### 5.3. Statuses That Must Be Distinguished

| Status | Meaning | Action |
| --- | --- | --- |
| `KEEP_VERIFIED` | In-scope permission verified by reviewer as still appropriate, with rationale and evidence. | Retain and re-review on trigger/schedule. |
| `REVOKE_PENDING` | Reviewer decided to revoke, but revocation evidence is not yet confirmed. | Track owner, deadline, and escalate if overdue. |
| `REVOKED_VERIFIED` | Permission confirmed gone in the inspected IAM source. | Store reconciliation result. |
| `INVESTIGATE` | Report lacks data or conflicts on owner/purpose. | Gather extra data; do not mark passing. |
| `EXCEPTION_ACTIVE` | Valid exception decision with clear scope/expiry exists. | Monitor conditions and do not merge into plain `KEEP_VERIFIED`. |

Reporting only "100% of managers clicked complete" is weak: one must know **which individual permissions were reviewed**, whether source reports were complete, and how many revocation requests were actually carried out.

## 6. Example 2: Manual Approval of Security-Critical Changes

### 6.1. Scenario

The development team proposes adding Java/Spring Boot endpoint `POST /api/classes/{classId}/grades/exports` so teachers can export gradebooks. The change expands data scope, introduces file storage, and adds a download path.

Control `MAN-CHG-02`: **every change introducing a new student-data read/export path into production must have its impact assessed and affected security requirements confirmed by a security reviewer prior to release approval**.

This is a **manual preventive control** at the release-process level. However, runtime authorization controls must still be implemented and tested independently; a reviewer's signature **does not replace** authentication/authorization logic.

### 6.2. Review Checklist with Substantive Evaluation

| Area Reviewer Must Inspect | Specific Questions | Evidence |
| --- | --- | --- |
| Data scope | Which fields and records does the endpoint export; is excessive personal data included? | Data-flow diagram, export schema, data test results. |
| Identity/permissions | Is teacher assignment checked on the server? Are there ID or export-job bypasses? | Code review, per-class allow/deny tests. |
| File flow | Who generates and downloads files, do URLs expire, how are storage rights and deletion handled? | Storage policy, TTL tests, download API tests. |
| Abuse/availability | Are quotas, job limits, and error rollbacks in place? | Appropriate load/abuse tests, metrics, and runbooks. |
| Audit | Are file creation/download events traceable without leaking secrets? | Audit-event tests, log pipeline. |
| Risks/findings | Are Critical/High findings or assurance gaps still open? | Risk register, release gate, authorized exceptions. |

### 6.3. Valid Decision Flow

```mermaid
flowchart TD
    A["Change proposal + risks/requirements"]
    B["System gathers CI results, designs, and diffs"]
    C["Independent reviewer checks scope, threats, and evidence"]
    D{"Review outcome?"}
    E["APPROVED with conditions and audit trail"]
    F["CHANGES_REQUIRED with findings and owner"]
    G["INSUFFICIENT_EVIDENCE: supply tests/reviews"]
    H["Gate checks authority, expiry, build, and status"]
    I["Deploy, verify runtime, and monitor"]
    A --> B --> C --> D
    D -->|Sufficient basis| E --> H --> I
    D -->|Control fails| F --> A
    D -->|Missing evidence| G --> B
```

Crucially, **decisions must bind to revision and scope**. An approval for commit `abc` does not automatically apply to commit `def` if subsequent edits affect security. Similarly, a staging review does not prove production config will match; runtime and related changes must be verified.

### 6.4. The System Must Enforce Decisions, Not Just Display Labels

If policy mandates pre-release review, the release gate must check that **the decision is currently valid, from the right person, for the exact build, exact asset, and not revoked**. Never let the change author flip `approved=true` in a request and gain production deployment rights.

A Java snippet **illustrating decision-protection logic** inside a change-management application:

```java
public record ApprovalDecision(
        String changeId,
        String reviewedRevision,
        String requesterId,
        String reviewerId,
        String decision,
        Instant reviewedAt
) {}

public final class ApprovalRules {
    public static boolean isValidForRelease(
            ApprovalDecision approval,
            String releaseChangeId,
            String releaseRevision
    ) {
        return approval != null
                && "APPROVED".equals(approval.decision())
                && approval.changeId().equals(releaseChangeId)
                && approval.reviewedRevision().equals(releaseRevision)
                && !approval.requesterId().equals(approval.reviewerId());
    }
}
```

This is only **part of a predicate** illustrating scope and the two-person rule; it is **not production-ready**: one must verify the reviewer's identity from a trusted system, approval authority, revocation status, expiration, record integrity, subsequent code changes, policy conditions, and linkage to test outcomes. Fields `requesterId`/`reviewerId` must never be trusted if sent by the client; the backend must obtain them from authentication and authorization management systems. Storage and transit of approvals must also be tamper-protected.

### 6.5. Manual Reviews Can Be Tested Automatically

Manual controls do not preclude automated testing. The **workflow** can be tested to catch bypasses:

```text
Case 1: No approval -> release blocked
Case 2: Requester self-approves -> blocked
Case 3: Approval belongs to old commit -> blocked
Case 4: Reviewer lacks authority -> blocked
Case 5: Valid approval but mandatory security test FAILS -> still blocked
Case 6: Valid approval, tests pass, runtime verification requested -> proceeds per process
```

These checks help verify the **approval enforcement mechanism**; the quality of the human reviewer's judgment must still be assessed through record contents, decision samples, and real outcomes.

## 7. Example 3: Manual Controls in Vulnerability and Exception Handling

An SCA scanner detects a dependency with a CVE. **Automated scanners flag indicators**, yet concluding business priority may require a specialist to examine the actual running version, exploit path, exposure, data context, and mitigations.

Control `MAN-VULN-03`: **every critical finding unresolved within the defined SLA must be evaluated by an authorized risk owner, with a treatment decision, documented compensating measures, and tracking through verified remediation**.

| Step | Human Action | Indispensable Evidence |
| --- | --- | --- |
| Triage | Confirm component exists in the running build and related functions. | SBOM / dependency inventory, version, scoping method. |
| Risk assessment | Examine exploitability, impact, privileges, and data involved. | Threat scenario, inherent/residual risk, assumptions. |
| Treatment | Patch, reduce exposure, pause feature, or request valid exception. | Action plan, controls, owner, deadline. |
| Approval | Authorized person reviews evidence and approves/rejects. | Decision record, authority, rationale, scope, expiry. |
| Verification | Reviewer tests patch/measure in real environment and reopens if unmet. | Retests, runtime evidence, closure results. |

**Risk acceptance does not fix a vulnerability.** If a finding persists under a valid exception, clearly display `EXCEPTION_APPLIED`, never changing it to `PATCH_VERIFIED` or `PASS`. If the scanner reports a false positive, handle it via **verified false-positive evidence**, rather than filing unnecessary exceptions.

## 8. Effectiveness of Manual Controls: Design and Operation

Security assurance must separate **a well-designed control** from **a control executed completely and properly in reality**.

### 8.1. Design Effectiveness

A manual control is well-designed when:

- Tied to **specific risks and security objectives**, stating which risks it does *not* address.
- Triggered **completely**, without missing out-of-Git changes like IdP or cloud IAM configs.
- Executors hold **appropriate expertise, input data access, and authority**.
- Review **granularity** is defined (permissions per resource, version, timestamp), not vague summaries like "viewed report."
- **Independence** matches risk and prevents self-approval.
- Handles **absences, insufficient data, overdue items, and conflicting findings**.
- Produces a **traceable evidence trail** and detects bypassing of the manual control itself.

For instance, a quarterly access review may be poorly designed if its input list pulls users from one IdP while omitting service accounts or inherited roles from other in-scope systems.

### 8.2. Operating Effectiveness

When evaluating operations, verifiers ask:

1. Was the control triggered for **every in-scope event/interval**?
2. Is there evidence the authorized person **actually inspected the specific information**?
3. Did the reviewer have sufficient information and devote adequate analysis to reach a sound conclusion?
4. Were exceptions detected, logged, escalated, and tracked?
5. Were corrective actions **executed on the source system** and re-verified?
6. Do outcomes match the exact revision, environment, timestamp, and real state?
7. Are there signs of mechanical batch-approvals or backdated decisions?

**Signatures or timestamps** help prove an action occurred, but do not suffice to establish review quality. For example, a manager clicking "Approve all" in 10 seconds across 400 high-risk permissions may be operationally valid as a click, yet requires examining whether the review actually met expected rigor.

### 8.3. Evaluating Input Reports for Hybrid Controls

When humans review system-exported data, assurance depends on **data completeness and accuracy**. Assess:

- Are source systems and asset scopes complete; do filters omit any targets?
- When was the report generated, in what timezone, and does it include inherited, temporary, and non-interactive accounts?
- Could anyone alter the CSV/snapshot before the reviewer inspects it?
- Is the data still **current at decision time**, or did it change after export?
- Can sample report rows be reconciled back against source IAM/DB/logs?

If the data source is flawed, a manager carefully reviewing an incomplete report will still reach a flawed conclusion.

## 9. Audit Testing and Sampling Methods

Assessors do not just pick the cleanest ticket; they identify the **entire population of events where the control should have operated**, then apply suitable testing methods.

### 9.1. Define the Population Before Sampling

For `MAN-CHG-02`, the *population* is **all in-scope changes requiring security review during the period**, not just tickets labeled `security-reviewed`. To test completeness, reconcile deployment/config-change logs against change tickets and trigger rules.

For `MAN-IAM-01`, the population may comprise all privileged accounts/permissions in the designated environment and window. Sampling only accounts opened by reviewers fails to spot omitted groups.

### 9.2. Testing Each Sample Item

For each sampled item, verify:

1. **Proper trigger:** did the event fall within scope and required timing?
2. **Trusted inputs:** were permission lists/builds/manifests/scans on the right version and complete?
3. **Substantive manual action:** what did the reviewer inspect, and what comments/decisions did they make?
4. **Authority and separation of duties:** who executed, were they independent and authorized?
5. **Timing:** did review happen **before** the activity was allowed if the control is preventive?
6. **Post-decision action:** did permission revocations, config fixes, retests, or opened findings happen?
7. **Evidence:** are timestamps, artifacts, outcomes, and edit histories preserved for others to verify?

**One passing sample does not prove the entire population passes.** Sample size, selection method, risk level, and confidence must be stated per assessment goals. One may prioritize high-risk items, period-end items, new approvers, exceptions, or holiday changes for deep checks; however, that is **risk-based sampling** and does not automatically support random statistical inference across the entire population.

### 9.3. Sample Evidence Table for One Review

| Attribute | Illustrative Value | Verification Role |
| --- | --- | --- |
| Review ID | `REV-IAM-042` | Unique record identifier. |
| Population ref | `iam-export/snapshot-2026-11` | Identifies source and target set. |
| Scope | Learning service production permissions | Prevents over-generalizing beyond scope. |
| Reviewer and role | `service-owner-role` | Reconciles authority and independence. |
| Input timestamp | `2026-11-28T02:00:00Z` | Verifies freshness. |
| Findings | 2 unneeded permissions; 1 needing clarification | Proves detailed evaluation occurred. |
| Follow-up refs | `IAM-REVOKE-42`, `IAM-INV-43` | Links to execution and investigation. |
| Closure evidence | Runtime permissions revoked, reviewer confirmed | Separates decision from execution. |

Values illustrate structure only, **not real review results**.

## 10. Claim – Argument – Evidence for Manual Controls

**Claim**: "During assessment period K, all production privileged-access grants within `MAN-IAM-01` scope were evaluated by an authorized person independent of the requester prior to provisioning, and all revocation decisions have reconciliation evidence."

**Argument**:

1. The full list of permission changes is pulled from IAM and change management, with reconciliation to catch out-of-process grants.
2. The workflow prevents requesters from self-approving and enforces reviewer role checks.
3. Reviewers examine business justification and specific permissions to make commented decisions.
4. Only valid decisions made prior to provisioning proceed; exceptions follow a separate path.
5. Revocation actions and IAM state verifications are stored; overdue items escalate.

**Evidence**:

| Argument Point | Required Evidence | What May Remain Unproven |
| --- | --- | --- |
| Complete event set | IAM change logs, deployment/change logs, reconciliation method. | Unintegrated source systems or unlogged inherited permissions. |
| Valid approvers | Role assignments at approval time, audit trail, separation-of-duties checks. | Reviewer permissions changed mid-period; unexamined special requests. |
| Substantive review | Per-permission decisions, business comments, and conditions. | Reviewer clicked without genuinely reconciling. |
| Preventive operation | Approval and provisioning timestamps, gate logs. | Unchecked out-of-gate/break-glass provisioning paths. |
| Revocation completed | Tickets, post-fix IAM source queries, reviewer sign-off. | Permissions persisting in caches, secondary systems, or active tokens. |

**Claim limitations**: a sampled audit supports conclusions only within the checked scope/method. Do not declare "all permissions are safe" when permissions are missing from reports or service accounts remain uncovered.

### 10.1. Manual Control Record Template for Assurance

```yaml
control_id: "MAN-IAM-01"
type: "IT_DEPENDENT_MANUAL"
purpose: "Detect and remediate unnecessary production privileges"
requirement_id: "SEC-IAM-LEAST-PRIVILEGE"
scope:
  system: "learning-platform"
  environments: ["production"]
  identities: ["human-admin", "service-accounts"]
trigger:
  - "Scheduled review according to approved policy"
  - "Role/ownership or high-risk access change"
owner_role: "service-owner"
reviewer_role: "authorized-access-reviewer"
population_source:
  ref: "<trusted-iam-snapshot>"
  timestamp: "<observed-instant>"
quality_checks:
  - "Coverage of all in-scope identities"
  - "Reconciliation with source IAM and inherited roles"
decisions:
  - subject_ref: "<identity-reference>"
    permission_ref: "<permission-reference>"
    outcome: "REVOKE_PENDING"
    reason: "<documented-justification>"
    followup_ref: "<remediation-ticket>"
evidence_refs:
  - "<secure-review-record>"
  - "<runtime-reconciliation-evidence>"
assurance_result: "INSUFFICIENT_EVIDENCE"
uncertainties:
  - "Permission revocation has not yet been confirmed on source system"
reassess_when:
  - "IAM source or access model changes"
```

The YAML above is an **illustrative structural template**. No tool automatically guarantees control evaluation simply because a file includes an `outcome` field. Real records must point to real, access-controlled artifacts with trustworthy trails. The status `INSUFFICIENT_EVIDENCE` is neither `PASS` nor an automatic conclusion that the control failed: missing evidence must be gathered.

## 11. Risks and Weaknesses of Manual Controls

| Control Risk | Observable Signal | Improvement |
| --- | --- | --- |
| **Rubber-stamping** | Hundreds of `Approve All` decisions in seconds with no comments. | Surface key context to reviewers, require rationale on high-risk items, sample review quality. |
| **Reviewer lacks independence** | Change creator also approves or verifies completion. | Separation of duties, automated approval-authority checks, and audit trails. |
| **Incomplete input data** | IAM list omits service accounts or inherited roles. | Reconcile against source systems; verify completeness and accuracy. |
| **Overdue or skipped** | No assignee, reviewer on leave, stalled tickets. | Backup owners, reminder schedules, escalations, and explicit blocking rules. |
| **Missing evaluation criteria** | One reviewer approves while another rejects the same case. | Build risk rubrics, clear examples, and train reviewers. |
| **Unverified post-review actions** | Revocation requested, yet permissions remain active. | Create owned tasks with deadlines and post-action source checks. |
| **Mutable or unversioned evidence** | Loose CSVs lacking origin and timestamp. | Store in controlled artifact repositories with audit trails and revision/timestamps. |
| **Excessive exceptions** | Manual process becomes a bypass around automated controls. | Report exception risk, limit scope and expiry, fix root causes. |
| **Single-person dependency** | Sole reviewer away, forcing release bypasses. | Assign backups, escalation paths, and safe stop conditions. |
| **No reassessment on change** | Reviewing against old patterns despite API or data changes. | Reassessment triggers when trust boundaries, risk appetite, tools, or roles shift. |

### 11.1. What Can Be Automated?

A typical improvement path is:

1. **Standardize inputs** and requirement/control IDs to cut free-form entry.
2. **Automate population generation and data-quality checks**, preserving provenance.
3. **Automate reminders, approver-permission checks, and self-approval blocks**.
4. **Automate partial evidence collection and remediation ticket creation**.
5. **Leave contextual/exception judgment requiring reasoning to humans**.
6. **Automate outcome reconciliation** (e.g., whether IAM permissions were actually revoked).
7. **Monitor manual review quality** via audit sampling, overdue rates, and deviation causes.

Automation cuts repetitive errors, yet introduces new risks: buggy rules, missing data, overprivileged pipeline accounts, or misgranted approval rights. Transitioning from manual to automated requires change-based risk assessment and fresh effectiveness evidence.

## 12. Continuous Operational Monitoring of Manual Controls

For manual controls, evaluating **frequency, timeliness, and quality** matters just as much as counting decisions:

| KPI/KRI | Question | Avoiding Misinterpretation |
| --- | --- | --- |
| % of in-scope events reviewed on time | Was the control triggered completely and punctually? | Population must come from an independent source, not just completed tickets. |
| Self-approved or unauthorized approvals | Any signs of separation-of-duties breaches? | Must verify roles **at approval time**. |
| % of reviews marked `INSUFFICIENT_EVIDENCE` | What inputs or evidence do reviewers lack? | Do not merge with `FAIL` or treat as `PASS`. |
| Open required fixes not yet completed | Did findings turn into real action? | Reconcile source system state, not just ticket status. |
| Age of overdue permissions/exceptions | How long has risk lingered? | Segment by sensitivity and impact, not averages alone. |
| % of sampled reviews with valid rationale/evidence | Did reviewers actually apply criteria? | Long comments do not prove right decisions; inspect substance. |
| % of reviews reopened after independent check | Are there design or quality weaknesses? | Rising numbers may also reflect better detection. |
| % of source reports checked for completeness/accuracy | Do hybrid controls rest on reliable data? | Source tests and reconciliations must fit the system. |

**Reporting cadence** should match purpose: execution results and findings for control owners; trends and threshold breaches for risk owners; evidence, samples, and deviations for assurance/audit. Certain issues require immediate escalation without waiting for periodic reports.

## 13. Practical Scenario: Rubber-Stamped Production Access Review

### Context

A learning platform runs Spring Boot, holding a grades database and a CSV export service. Internal policy requires special production permissions to be reviewed periodically by authorized personnel. The system emails a CSV monthly. Over the past three months:

- Each month the manager clicks `Approve All` in under a minute.
- The report lists employee accounts only, **excluding the export worker's service account**.
- An employee transferred departments yet kept access to reports for all classes.
- The reviewer flagged that permission "needs revocation," yet no IAM fix ticket was opened and access stayed active.
- The dashboard displays **`100% reviews completed`**, so operations plans to use it to prove control compliance.

### 13.1. Assurance Analysis

**1. Design and data source:** a population gap exists because the service account is missing from the report. This is a **completeness** issue in the hybrid control's data source.

**2. Operating quality:** clicking `Approve All` too fast without rationale signals the need to check whether **substantive review** occurred versus mere formality. One cannot conclude every individual decision is wrong solely from short duration, yet a click cannot be accepted as sufficient evidence.

**3. Incomplete remediation:** deciding to revoke access does not equal revoking it. While IAM still allows access, the remediation requirement **fails**.

**4. Unproven claim:** the "100% completed" figure may reflect confirmation clicks on recorded items, not that all in-scope permissions were properly reviewed and handled.

**5. Action:** file findings on report source, review quality, transferred employee access, and post-decision handling. Assign owners, assess impact, revoke access per authority, reconcile IAM sources, review omitted account groups, and update the control.

### 13.2. Self-Practice Questions

1. Identify the **risk scenario**, **security objective**, and **manual control** to evaluate in the scenario.
2. State at least **four design weaknesses** and **three operating weaknesses**, distinguishing them from vulnerabilities inside the app itself.
3. Redesign the population source to cover staff permissions, service accounts, inherited rights, and temporary rights; explain how to verify completeness.
4. Build a review workflow with outcomes `KEEP`, `REVOKE`, `INVESTIGATE`, including rationale, approvers, and evidence.
5. Write a **claim – argument – evidence** for the improved process; state limitations of a sampled audit.
6. Propose at least **three automated checks** supporting (without fully replacing) human reviewer judgment.
7. Upon discovering the transferred employee still holds data-read rights, who must be notified and what must be investigated before concluding an incident occurred?

**Check hints:** the right claim is not "dashboard shows 100%" but "all in-scope permissions were evaluated by authorized reviewers within deadline, with revocation decisions executed and reconciled in IAM." Evidence includes source lists, reconciliation results, per-permission decisions, reviewer rights, revocation tickets, IAM change logs, and post-fix checks. Lingering permissions are a confirmed issue; there is not yet enough data to assert unauthorized usage occurred. Evaluate logs/events, asset scope, and escalate per playbook if incident indicators appear.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Manual controls do not need tools." | Tools can compile lists, coordinate, record evidence, and track; key judgment remains manual. |
| "A signature is enough for audit." | Must show the right person, right inputs, right timing, review substance, and real execution results. |
| "Manual reviews replace API authorization checks." | Reviews are procedural controls; runtime authorization must still execute on requests. |
| "A CSV has complete data because it came from IAM." | Must check population, filters, inherited rights, timestamps, and source accuracy. |
| "Managers are always the right reviewers." | Reviewers need authority, business/data context, and freedom from conflicts of interest. |
| "Closed ticket means risk is resolved." | Requires evidence the control was fixed or a valid residual risk decision, not just a status label. |
| "Quarterly reviews automatically fit all risks." | Cadence depends on impact, threats, and anomaly triggers; interim checks may be needed. |
| "One error-free sample proves the whole process is effective." | Conclusions are bounded by population, sampling method, and test scope. |
| "Automated controls are always safer than manual ones." | Automation cuts human error yet can suffer bad rules or missing data; must be verified. |
| "An approved exception makes the control pass." | Exceptions govern deviations under authority; they do not turn a FAIL test into PASS. |

## Summary

**Manual controls** bring **human judgment and decision-making** into security risk governance: access reviews, change approvals, risk verification, and remediation tracking. The value of manual controls in **security assurance** lies not in the number of signed checklists, but in proving the chain **risk → requirement → authorized executor → trustworthy inputs → reasoned decision → executed action → evidence and re-verification → residual risk**. Good design avoids self-approval, incomplete data, and rubber-stamping; good operations catch overdue items, preserve audit trails, and reassess whenever systems or risk contexts change.
