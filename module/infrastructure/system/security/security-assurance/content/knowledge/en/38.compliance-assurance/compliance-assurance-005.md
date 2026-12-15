# Internal compliance: Ensuring compliance with internal security requirements and controls

## 1. What is internal compliance and what problem does it solve?

**Internal compliance** is the activity of establishing, implementing, testing, and monitoring whether individuals, processes, systems, and units within an organization **meet approved internal requirements**. In information security, these requirements are typically expressed through security policies, security standards, baselines, approval workflows, access control rules, data-handling regulations, and risk-control commitments.

In the **Compliance assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, internal compliance is not merely "checking off having read a policy." It is part of an **evidence-based security assurance** program linking risk analysis, security objectives, requirements, and controls to design/operating effectiveness testing, audits, finding logging, and remediation verification. The goal is to answer:

> At a given point in time or within an assessed period, which systems, subjects, and requirements have been verified as met; what evidence supports it; what has not been tested; and who must resolve remaining gaps?

Example: internal policy requires **all production administrative rights to be approved, scoped, and periodically reviewed**. Storing a signed policy document does not prove this requirement is executed. The organization needs the population of privileged accounts, effective permission lists, grant records, review histories, test results, and exceptions. If audit events have not yet been collected for a cloud account, the accurate conclusion is **missing evidence for that account**, not defaulting to "met."

**Important boundary:** internal policies can be built to support legal, contractual, or framework obligations; yet **internal policy compliance does not automatically mean legal compliance or certification**. External obligations must be separately identified and evaluated per applicability scope by authorized functions.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish policy, standard, baseline, procedure, guideline, control, requirement, and exception.
2. Turn internal requirements into verifiable obligations with right targets, scope, timelines, and owners.
3. Build a control catalog and map from risks to security objectives, controls, tests, and evidence.
4. Separate **control design**, **implementation**, and **operating effectiveness** when concluding compliance.
5. Organize risk-based self-assessments, independent checks, sampling, and continuous monitoring.
6. Handle `COMPLIANT`, `NON_COMPLIANT`, `UNKNOWN`, `NOT_APPLICABLE`, and `EXCEPTION_APPROVED` statuses honestly.
7. Produce auditable assurance claims explicitly stating limitations, remediation, and risk-approval accountability.

## 2. Distinguishing internal compliance from security assurance and internal audit

Three related concepts that do not replace one another:

| Concept | Primary Question | Output |
|---|---|---|
| **Internal compliance** | Do actual operations meet applicable internal requirements? | Compliance status, evidence, exceptions, remediation. |
| **Security assurance** | Is there sufficient verifiable basis that controls meet security objectives within stated scope? | Assurance claims, test outcomes, limitations, and residual risk. |
| **Internal audit** | Does an appropriately independent assessment verify design/operation, governance, and accurate reporting? | Audit findings, scoped conclusions, recommendations, follow-up. |

Internal compliance may leverage self-assessments and routine checks by control owners; internal audit may evaluate those activities. A self-assessment report filled out by the operator themselves is **one source of evidence**, yet carries bias risk and is not automatically equivalent to an independent assessment.

### 2.1. Compliance does not mean absolute security

A system can fully comply with existing internal requirements while still harboring unknown vulnerabilities or risks not covered by requirements. Conversely, a system may possess strong technical measures yet fail an internal requirement on reviews, retention, or logging. Manage in parallel:

- **Compliance gap:** violation of an issued and active requirement.
- **Security risk:** hazard to confidentiality, integrity, availability, or other objectives.
- **Assurance gap:** insufficient valid evidence to conclude on requirement/control effectiveness.
- **Policy gap:** internal requirements themselves are no longer complete, consistent, or aligned with risk.

Never turn "checklist completed" into "the system cannot be attacked."

## 3. Hierarchy of policy, standard, baseline, procedure, and control

An internal program must separate **mandatory requirements**, **execution methods**, and **completion evidence**.

| Component | Role | Example |
|---|---|---|
| **Policy** | Enterprise-level direction and obligations, approved by authority. | "Production access must be controlled and traceable." |
| **Standard** | Concrete, mandatory requirements enforcing policy. | "Privileged accounts must have MFA and be reviewed on a defined cadence." |
| **Security baseline** | Minimum configuration set for an asset/workload class. | "Production workloads deny public write access per approved catalog." |
| **Procedure/runbook** | Operational sequence, roles, inputs/outputs. | Process to request, approve, grant, revoke, and review access. |
| **Guideline** | Practice suggestions, potentially non-mandatory unless referenced. | Guide on designing least-privilege roles. |
| **Control** | Technical or procedural measure reducing risk/fulfilling requirements. | RBAC, IAM approval gate, audit logging, access recertification. |
| **Evidence** | Result/record proving an action or state. | Role-binding snapshot, approval ticket, authz test. |
| **Exception** | Authorized decision permitting conditional deviation. | Automation account permitted compensating controls for 30 days. |

A phrase "should use MFA" in a guideline is not automatically a mandatory obligation. Conversely, when a standard mandates MFA across production admins, reviewers must evaluate **the entire applicable population**, not merely accounts with easily collected data.

### 3.1. Document validity

Internal requirements must explicitly capture:

- ID, owner, version, approval date, effective start date, and review schedule.
- Applicable targets: units, personnel, environments, systems, cloud accounts, vendors, or data types.
- Mandatory clauses and testable acceptance criteria.
- Exception handling procedure, approval authority, and duration.
- Precedence rules across documents if provisions overlap or conflict.
- Review triggers when risks, architecture, laws, processes, and responsibilities change.

A newly issued criterion should not be applied retroactively to past periods without approved transition rules. Reviewers must apply the **policy version effective at the time or during the assessment period**, and disclose any mid-period changes.

## 4. Governance structure and accountability

Internal compliance cannot succeed if the security team only emails checklists while nobody owns the live systems.

| Role | Responsibility in the Compliance Lifecycle |
|---|---|
| **Policy owner** | Issue, interpret, and update requirements per authority. |
| **Business/service owner** | Confirm business scope, critical assets, accept impact, and prioritize. |
| **Control owner** | Design, operate, and remediate controls; supply live evidence. |
| **Asset/system owner** | Maintain inventories, configurations, data, and integrations in test scope. |
| **Compliance/assurance function** | Build methods, assess evidence, aggregate status, and track findings. |
| **Risk owner** | Review residual risk and approve exceptions within delegated authority. |
| **Internal audit** | Perform appropriate independent checks per organizational audit plan. |
| **Legal/privacy** | Determine legal/data obligations and sharing/retention limits when relevant. |
| **Platform/SecOps/DevOps** | Deliver automation, telemetry, enforcement, and technical control fixes. |

Never assume "the security team owns every control." For instance, a backup control may be operated by database/platform owners, business owners define RTO/RPO, security assurance validates verification rigor, and internal audit assesses governance if in plan.

**Segregation of duties (SoD):** creators or operators of a control can evidence their own work, yet should not be the sole party authorized to self-approve major risk exceptions or self-verify closure of all findings. Review-authority design must fit real team scale and staffing.

### 4.1. Decision authority must be clear

A typical workflow:

1. Policy owner defines mandatory content and applicability cases.
2. Control owner deploys, monitors, and self-checks.
3. Assurance reviewer verifies evidence/criteria and issues check outcomes.
4. Risk owner decides whether to continue or restrict operations under residual risk, within authority.
5. An independent audit unit, if present, can assess the completeness and reliability of the whole process.

**Compliance reviewers do not automatically hold power to permit policy violations.** Granting exceptions or amending requirements demands proper authority and formal records.

## 5. Initializing the requirement and obligation register

A dashboard listing only framework names or control IDs without knowing scope and owners cannot evaluate compliance. Establish a **requirement/obligation register** linked to real assets.

| Field | Meaning |
|---|---|
| `requirement_id` | Unique ID and version of the obligation. |
| `source_ref` | Which policy/standard/baseline, clause, and effective date. |
| `security_objective` | Confidentiality/integrity/availability/privacy or specific objective. |
| `risk_id` | Risk scenario the requirement helps reduce or control. |
| `applicability_rule` | Which targets must obligatorily comply. |
| `scope_snapshot` | Population of accounts, systems, tenants, artifacts, or users at assessment. |
| `control_id` | Measure supporting requirement fulfillment. |
| `control_owner` | Person/team accountable for execution. |
| `assessor` | Person/team verifying conformance. |
| `acceptance_criteria` | `PASS/FAIL` conditions and cases needing explanation. |
| `evidence_ref` | Evidence, query/test ID, source, and timeframe. |
| `assessment_period` | Time window or point-in-time milestone. |
| `status`, `finding_id` | Outcome and remediation link. |
| `exception_id`, `next_review` | Exception decision and next assessment schedule. |

### 5.1. Going from requirement to a test

A good requirement should be testable in the form:

> For all production administrative accounts active during period T, new privilege grant requests must hold authorized approval prior to grant, privileges must remain within approved scope, and all changes must be logged for traceability.

To assess this, one must know the **population** (all privileged grants), **how valid approval is defined**, **timing** (approval precedes grant), **data** (IAM events, approval records), **exceptions** (approved emergency procedures), and **outcome** (no violations, or violations explicitly identified).

Checking merely "how many approval tickets exist" is insufficient. A ticket may differ in actor, target, role, scope, or lack validity at the grant timestamp.

## 6. Risk-based scoping: scope must precede results

New systems, new cloud accounts, and shadow IT routinely make compliance reports look better than reality. The organization must establish **the mandatory population** before counting `PASS` items.

### 6.1. Scope dimensions

- Services or business capabilities, production/staging/dev, regions, cloud accounts, and tenants.
- Asset types: servers, containers, endpoints, APIs, service accounts, databases, CI/CD pipelines.
- Data: personal, customer, secrets, highly classified security assets.
- Subjects: employees, contractors, service identities, third parties, break-glass accounts.
- Timeframes: which policies were effective, when assets went live, whether mid-period changes occurred.
- Control types: preventive, detective, corrective; automated or manual; point-in-time or operating controls.

### 6.2. Applicability, exceptions, and not applicable

| Status | When Used | Required Evidence |
|---|---|---|
| **Applicable** | Requirement genuinely applies to asset/target. | Applicability rule, asset inventory. |
| **Not applicable (N/A)** | Requirement does not apply per formal conditions. | Explanation, scope data, reviewer. |
| **Exception approved** | Requirement applies, yet has a time-bound deviation decision. | Decision, owner, risk, compensating control, expiry. |
| **Out of scope of assessment** | Requirement may apply, yet was excluded from this assessment cycle. | Scope boundary and party accepting the limitation. |
| **Unknown applicability** | Missing inventory or data to decide. | Finding/owner and verification action. |

**N/A differs from exceptions.** A workload without interactive user accounts may be marked N/A for a human-MFA control by definition; yet administrative service accounts must still be evaluated against suitable machine-identity controls. Engineering "not yet supporting MFA" for an applicable account group does not create N/A.

When multiple requirements share supporting controls, one test can provide evidence for multiple requirements, yet **mapping and scope** must be proven for each requirement. Never clone a `PASS` result across different cloud accounts or products.

## 7. Designing a verifiable control model

An effective control must clearly specify operating conditions.

| Design Dimension | Question |
|---|---|
| **Risk scenario** | What specific risk does it reduce? |
| **Control objective** | What security condition must be achieved? |
| **Trigger/frequency** | When must the control execute? Every event, daily, periodically? |
| **Input/population** | Which data or operations does it ingest, from where, and is it complete? |
| **Logic/decision** | Which rules govern allow/deny/review/escalate? |
| **Actor/ownership** | Who operates, monitors, and handles errors? |
| **Failure behavior** | When a source fails, does the control deny, degrade, or alert? |
| **Evidence** | Which records prove individual executions or periodic outcomes? |
| **Exception** | How are exceptions managed and when do they expire? |
| **Independent validation** | Are there negative/replay tests or corroborating sources? |

For example, with **MFA for admin privileges**, clarify which users MFA covers, via which apps/IdP, whether API/token login paths fall inside scope, and how emergencies are handled. Seeing "MFA enabled" in an admin dashboard does not show all privileged paths are protected.

### 7.1. Mapping from risk to evidence

```mermaid
flowchart TD
    R["Risk scenario and security objective"] --> Q["Internal requirement / policy clause"]
    Q --> C["Preventive, detective, corrective controls"]
    C --> S["Population, scope, and owner"]
    S --> T["Design test / implementation test / operating test"]
    T --> E["Evidence + provenance + period"]
    E --> D{"Meets criteria and sufficient coverage?"}
    D -- "Yes" --> P["Scoped compliance conclusion"]
    D -- "No / unclear" --> F["Finding, evidence gap, or exception"]
    F --> A["Remediation / risk decision"]
    A --> T
```

A compliance conclusion should be issued only when evidence supports the exact **requirement, population, timeframe, and effectiveness type**. Never write "whole system passes" if the diagram reflects testing only a single tenant.

## 8. Three testing layers: design, implementation, operating effectiveness

This is a key distinction in compliance assurance.

| Layer | Question | Appropriate Evidence | Bounded Conclusion |
|---|---|---|---|
| **Design effectiveness** | If operated properly, can the control meet the requirement/risk? | Policies, architecture, rule logic, walkthroughs, threat analysis. | Does not yet prove deployed and running. |
| **Implementation** | Is the control actually enabled and applied to the right scope? | Config exports, IaC state, IAM policies, deployment versions. | Does not yet prove effective operation over time. |
| **Operating effectiveness** | Did the control operate consistently per criteria in the chosen period? | Event logs, approvals, incident records, negative tests, samples. | Concludes only for tested population/period and evidence quality. |

Examples:

- Policy mandating every admin grant be approved prior to grant: **design**.
- IAM workflow requiring an approval ID field and mapping roles properly in production: **implementation**.
- Sampling quarterly grants, reconciling approval ordering and audit events, and catching related exceptions: **operation**.

A well-designed system where users can bypass the workflow via manual cloud console actions can still **fail on implementation/operation**. Test paths outside the "happy path," break-glass rights, service identities, and cases where approval sources fail.

### 8.1. Positive and negative tests

For authorization controls, positive tests prove valid access is allowed; negative tests prove unauthorized access is denied. Testing only that an admin user can log in does not prove least privilege. For logging, emitting one event and seeing it land in storage proves only part of the chain; also test source loss, tampering, retention, and scoped retrieval.

## 9. Evidence: proving the right claim at the right time

Evidence should not be arbitrary screenshots showing only download timestamps. It must trace **source, collection method, state, and result**.

| Evidence | Claim It Can Support | What Must Not Be Inferred |
|---|---|---|
| Approved policy | An internal requirement has been issued. | That the control is being complied with. |
| IAM role snapshot | Permission list at `observed_at` within defined scope. | That all grants during the quarter had approvals. |
| Approval + IAM event | One grant did/did not have proper approval. | That other grants were also proper. |
| Independent audit report | Controls verified within report scope and period. | That all new products/regions pass. |
| Automated policy check | Configuration checked against rule version. | That runtime paths have no out-of-rule bypasses. |
| Penetration test summary | Targets/techniques that were tested. | That the entire system has no vulnerabilities. |
| Restore test | System recovers in defined scenario and environment. | That DR will pass all disaster scenarios. |
| Access review attestation | Someone attested to reviewing a population. | Actual review quality without underlying reconciliation data. |

### 9.1. Evidence metadata to retain

```yaml
evidence_id: EVD-IC-2026-0005
requirement_id: INT-IAM-01
control_id: CTRL-PRIV-GRANT
claim_type: operating_effectiveness
scope:
  environment: production
  cloud_accounts:
    - prod-a
    - prod-b
  population: "All privileged role grants in the assessment period"
assessment_period:
  start: "2026-10-01T00:00:00Z"
  end: "2026-10-31T23:59:59Z"
source:
  system: iam_audit_api
  query_version: "priv-grants-v3"
  collection_job_id: "evidence-job-example"
  approval_source: "change-management"
quality:
  completeness_status: "requires_verification"
  unknown_events: "must_be_reported"
  exceptions: "must_be_linked"
protection:
  classification: confidential_security
  artifact_ref: "controlled-evidence-repository"
review:
  owner: security_assurance_team
  status: pending
  reviewed_at: null
```

This is an **illustrative structure**, not real evidence or test outcomes. In live systems, all event IDs, artifact references, collector/runbook versions, and conclusions must come from verified sources.

### 9.2. Freshness and coverage

A freshly captured screenshot may still hold last week's data. Distinguish `observed_at`, `collected_at`, `period_start`, `period_end`, `verified_at`, and policy version. An IAM change right after a snapshot invalidates that image for current-state claims, even if the image is only minutes old.

`MISSING`/`STALE` statuses or disabled audit sources are typically **assurance gaps**, insufficient to conclude whether a control complies or violates. If direct evidence reveals an invalid grant, record a **control failure**. Both issue types can occur simultaneously yet must be managed separately.

## 10. Sampling and assessing operating effectiveness

When assessing periodically, many controls span thousands of transactions. Reviewers must decide **whether 100% checking is needed or sampling is allowed** based on risk, control nature, automation feasibility, and evaluation methodology.

### 10.1. Determine population first

For the requirement "all admin grants require approval," the population is **all grants within scope and period**, not existing tickets. Using tickets as the denominator makes unticketed grants vanish from the data.

Proper sequence:

1. Identify all assets/accounts/tenants and the time window.
2. Collect all events matching the in-scope definition, deduplicating retries by event ID.
3. Reconcile event counts and source coverage; log any log-loss intervals.
4. Decide full-population checking or sampling per documented methodology.
5. Bind each unit's test outcome to provenance-backed evidence.
6. Classify `PASS`, `FAIL`, `INCONCLUSIVE`, and `NOT_TESTED` per criteria.
7. Conclude within supported scope; never generalize arbitrarily.

### 10.2. Quantitative example

Suppose 200 privileged grants occurred in a period. The reviewer samples 40 grants using an approved method: 36 have valid approvals, 2 lack approvals, and 2 lack data to conclude.

- Across the **38 conclusive cases**, 36 pass and 2 fail. The pass rate on this set is \(36/38\approx94.7\%\).
- Across **all 40 sampled cases**, 36 are confirmed passing; 2 failing; 2 inconclusive. Confirmed pass rate in sample is \(36/40=90\%\).
- Do not claim "94.7% of all 200 grants pass" without considering sampling design, confidence, error margins, and limitations.
- The two missing-data cases are **evidence gaps**, not freely convertible to `PASS` or `FAIL`.
- If policy is an absolute requirement for every admin grant, the **two verified violations** must be reported and investigated despite a seemingly high overall percentage.

For automated high-risk controls, **100% population testing** from reliable audit streams can be used; yet verify source completeness and query logic. "Script checked 100% of records it received" does not guarantee **it received 100% of real records**.

### 10.3. Common sampling errors

| Error | Consequence |
|---|---|
| Selecting only ticketed events | Misses violations that bypassed tickets. |
| Selecting only accounts with complete logs | Hides groups missing log sources. |
| Taking pre-reviewed cases | Risks selection bias. |
| Mixing dev/staging with production | Skews rates for high-risk scope. |
| Ignoring policy effective dates | Wrongly judges transactions prior to policy adoption. |
| Merging multiple grants into one record | Can mask individual approval failures. |
| Omitting sampling methodology | Cannot reproduce or defend outcomes. |

## 11. Compliance outcomes: statuses must be honest and justified

A system may use the following statuses for **one requirement within one scope and assessment period**:

| Status | Meaning | Next Action |
|---|---|---|
| `COMPLIANT` | Verified sufficient evidence per approved method/criteria. | Save scope, timestamp, evidence, and review schedule. |
| `NON_COMPLIANT` | Evidence shows violation of applicable requirement. | Open finding, assess impact, and remediate. |
| `PARTIALLY_COMPLIANT` | Part of scope verified passing, other parts failing or insufficient. | Separate groups; do not hide critical flaws. |
| `UNKNOWN`/`NOT_TESTED` | No verification result or incomplete sources. | Collect evidence, assign owner/deadline. |
| `NOT_APPLICABLE` | Outside requirement scope per approved rules. | Save rationale and re-evaluate on scope change. |
| `EXCEPTION_APPROVED` | Does not meet requirement, yet conditional deviation approved. | Manage risk, compensating controls, expiry, and review. |
| `REMEDIATION_IN_PROGRESS` | Violation verified, fix underway. | Track finding; not yet counted as met. |
| `PENDING_RETEST` | Fix claimed, awaiting proper independent verification. | Re-test and link evidence. |
| `EXPIRED_EVIDENCE` | Evidence no longer represents current claim. | Refresh; do not preserve current `PASS` by assumption. |

One can split **compliance conclusion**, **evidence quality**, and **remediation status** into three separate fields. This prevents a failing control from showing "green" merely because a remediation ticket is open.

### 11.1. Violations vs. accepted exceptions

**Exception accepted is not compliant.** If policy mandates MFA, a system cannot yet support it, and the risk owner approves a 30-day compensating measure, status must still reflect that the normal requirement is unmet; the exception decision explains **why continued operation is permitted**, under what conditions and expiration.

To handle outdated requirements, rather than creating permanent exceptions, policy owners should review amending the standard with an impact review. Never lower criteria solely to raise compliance rates without proper authority.

## 12. Policy-as-code and continuous internal compliance

For machine-checkable controls, automation catches drift immediately after changes rather than waiting for audit cycles.

```mermaid
flowchart LR
    A["Versioned policies and standards"] --> B["Machine-readable rules"]
    B --> C["CI/CD + IaC pre-merge check"]
    B --> D["Cloud/API runtime scanning"]
    E["Asset inventory and ownership"] --> D
    C --> F["Test outputs / evidence"]
    D --> F
    G["Source health, changes, timestamps"] --> F
    F --> H["Evidence quality / freshness review"]
    H --> I["Dashboard by requirement and scope"]
    H --> J["Findings, owner, remediation"]
    J --> C
```

### 12.1. What to automate?

| Use Case | Check | Limitation |
|---|---|---|
| Cloud storage public access | Config/IaC rule bans public write outside approved scope. | Runtime policy may be altered post-pipeline. |
| Secrets in repositories | Secret scanning at push/CI. | Does not prove secrets outside repos are protected. |
| Privileged IAM roles | Compare bindings against approvals/role allowlists. | Approvals may be spoofed/stale; verify validity timing. |
| Encryption configuration | Verify resources use encryption and key policies. | Does not prove keys aren't leaked or plaintext in app. |
| Audit logging | Verify sources and end-to-end sample events. | One sample does not prove zero log loss over the period. |
| Dependency vulnerabilities | Scan build artifacts and SBOMs. | Must confirm which artifact actually deployed. |
| Backup policies | Verify backup schedules and storage retention. | Does not prove restores work securely. |
| Endpoint inventory | Reconcile devices against agent/EDR policies. | Devices not sending telemetry can vanish from samples. |

**Policy-as-code does not replace policy.** A machine-readable rule represents part of a requirement, complete with versions, reviewers, tests, and exception handling. Criteria hard to evaluate automatically (e.g., quality of an incident response tabletop) need manual procedures with clear evidence.

### 12.2. Configuration check pseudocode

Example internal requirement: every in-scope production bucket must block public write, unless a valid approved exception exists. This is **pseudocode**, not directly executable policy:

```text
for each bucket in requiredProductionInventory():
    config = readEffectiveBucketPolicy(bucket)

    if config is unavailable:
        result(bucket, "UNKNOWN", "missing_configuration_evidence")
        continue

    if blocksUnauthorizedPublicWrite(config):
        result(bucket, "COMPLIANT", "control_effectiveness_checked")
        continue

    exception = findApprovedException(
        resource=bucket.id,
        requirement="INT-STORAGE-01",
        evaluationTime=now
    )

    if exception is valid and compensatingControlsVerified(exception):
        result(bucket, "EXCEPTION_APPROVED", exception.id)
    else:
        result(bucket, "NON_COMPLIANT", "public_write_possible")
```

Points to verify during implementation:

- `requiredProductionInventory()` pulls from a reliable population source with alerts on source loss.
- `blocksUnauthorizedPublicWrite` checks **effective permissions**, not just one UI toggle.
- `exception` matches exact resource, requirement, timestamp, and authorized approver.
- Do not write secrets or sensitive bucket data into compliance logs.
- Automated remediation actions need safeguards, alerts, and business-impact handling.

## 13. End-to-end example: internal compliance for privileged access

### 13.1. Requirement and scope

A multi-tenant SaaS platform operates three production accounts (`prod-a`, `prod-b`, `prod-c`), using an IdP and IAM control plane. Internal standard states:

> Production administrative privileges must be granted per approval, time/scope-bounded, audited, and reviewed on an approved schedule; emergency/break-glass access must be traceable and post-reviewed after use.

To evaluate, split the requirement into multiple controls:

| Control | Verification Question | Evidence |
|---|---|---|
| **IAM-01: Approval** | Did role grant have valid approval prior to grant time? | IAM event and ticket joined on exact actor, target, role, time. |
| **IAM-02: Least privilege** | Does role scope fit need and approved profile? | IAM bindings, role definitions, business justification. |
| **IAM-03: Authentication** | Do privileged paths enforce appropriate authentication? | IdP policy, negative access test, privileged session logs. |
| **IAM-04: Revocation** | Have expired/unneeded privileges been revoked? | Expiry schedule, revoke events, current bindings. |
| **IAM-05: Review** | Was privilege population recertified on schedule? | Review records, population version, reviewer decisions. |
| **IAM-06: Audit** | Can all material changes to log stores be investigated? | End-to-end audit test, source coverage, retention. |
| **IAM-07: Emergency** | Is break-glass bounded, logged, and post-reviewed? | Emergency ticket, events, post-review. |

An overall conclusion "IAM compliant" is meaningful only if all requirements **applicable within the stated scope** are assessed with evidence. If `IAM-03` has not been tested for service identities, state the missing part instead of rolling everything into passing.

### 13.2. Hypothetical test data

Suppose during the month there were **120 admin privilege grants** across the three accounts. After population reconciliation:

| Account | Role Grants | Verification Status |
|---|---|---|
| `prod-a` | 45 | Fully reconciled against approval source. |
| `prod-b` | 50 | One grant lacks valid approval. |
| `prod-c` | 25 | Collector lost logs for 2 hours; full population unproven. |

Conclusions:

- `prod-a`: reconciled grants meet approval requirements within tested scope and period, assuming other completeness checks pass.
- `prod-b`: at least one **non-compliance finding** on approval; investigate actor, privilege, impact, and remediate.
- `prod-c`: **assurance gap** due to incomplete event verification; must not be counted as 25/25 `PASS` merely because the system returned 25 records.

A dashboard turning all three accounts green due to having an "access review document" uses **the wrong evidence type** for event-level operating effectiveness.

### 13.3. Finding handling workflow

1. Tag `requirement_id=INT-IAM-APPROVAL`, account, assessment period, and relevant event IDs.
2. Distinguish behavioral deviation (out-of-process grant) from missing source (incomplete collector).
3. For unapproved grants, verify if a valid emergency case existed; assess impact, revoke if needed.
4. For log loss, inspect root cause, restore source, backfill if possible, and assess unrecoverable scope.
5. Open findings and assign owners, risk-based severity; propose plan, deadline, and recheck.
6. Report conclusions per account/requirement; disclose unknowns, exceptions, and limitations.
7. After fixing, retest and preserve history: `OPEN → FIX_CLAIMED → VERIFIED_CLOSED`, never overwriting past period results.

### 13.4. Sample assurance claim

> During the October 2026 assessment period, the IAM grant and approval reconciliation process for `prod-a` found no violations across verified events and rules. In `prod-b`, a finding was opened for one grant lacking valid approval. In `prod-c`, a log collection outage left a window with incomplete evidence, preventing a compliance conclusion across the full account. Results apply strictly to listed controls and sources and do not constitute a compliance claim for all of IAM.

This is a **report structure example**, not live test outcomes. Formal reports need evidence IDs, period, sample/population definitions, rule version, owner, and reviewer.

## 14. Managing exceptions, compensating controls, and risk acceptance

In operations, an applicable requirement sometimes cannot be met immediately. An exception workflow must prevent "needing more time" from turning into permanent exemption.

| Exception Field | What to Record |
|---|---|
| `exception_id` | ID, linked requirement and control. |
| `scope` | Asset, service, account, user, and exempted timeframe. |
| `reason` | Why direct compliance is infeasible and urgency. |
| `risk_impact` | Risk scenario, assets, impact level, and uncertainties. |
| `compensating_control` | Temporary mitigating measure plus effectiveness test. |
| `approval` | Authorized risk owner/policy owner, decision date. |
| `effective_from/until` | Effective date and automatic expiration. |
| `monitoring` | Alert triggers, scope, and review cadence. |
| `remediation_plan` | Required work, owner, deadline, retest criteria. |

### 14.1. Example: system accounts not supporting interactive MFA

Do not mark N/A everywhere claiming "service accounts don't log in via browser." If a service account holds production admin privileges, general privileged-access control requirements still need fulfillment via suitable mechanisms such as workload identities, short-lived credentials, scope restriction, key management, and auditing.

If an applicable standard explicitly mandates MFA across all admin paths while a system lacks support, evaluate amending the architecture/requirement or securing authorized exceptions. A **compensating control** matters only when shown to reduce the target risk and tested; "having monitoring" is inadequate if it cannot detect the behavior requiring protection.

### 14.2. Risk acceptance differs from closing a finding

A finding may be "accepted temporarily," yet the requirement status does not flip to met. Monitor conditions and expiration dates; upon expiry, auto-escalate or restrict usage per policy. Deploying code fixes is also insufficient to close a finding without **retest evidence** or an approved verification mechanism.

## 15. Remediation and post-fix verification

Internal compliance does not end when a violation is detected. A finding lifecycle needs transparent states:

```mermaid
flowchart TD
    A["Assessment / continuous check"] --> B{"Evidence sufficient and control met?"}
    B -- "Yes" --> C["Record PASS by scope/period; continue review"]
    B -- "Missing evidence" --> D["Evidence gap: source, owner, due date"]
    B -- "Violation found" --> E["Finding: risk, impact, priority"]
    D --> F["Restore source / supplement data / recheck"]
    E --> G["Root cause + remediation plan"]
    G --> H["Deploy fix + evidence"]
    F --> I["Independent/suitable retest"]
    H --> I
    I --> J{"Meets criteria?"}
    J -- "Not yet" --> E
    J -- "Yes" --> K["Verified closure + audit trail"]
    K --> C
```

### 15.1. Minimum finding record

- ID, requirement/control/asset, detected timestamp/period.
- Raw evidence and reproduction steps, confidence level.
- Description of violation and variance from requirement, not merely "failed policy."
- Risk impact and blast radius, business/technical owners.
- Root cause, remediation, compensating control, and interim risk decision.
- Deadline and escalation mechanism if overdue.
- Retest case, `PASS/FAIL` outcome, evidence, verifier, and closure date.
- Links to incidents, change requests, or policy exceptions if any.

A finding may require both **fixing the cause of deviation** and **fixing measurement**. For example, a collector scans only two accounts because a third is missing from inventory: adding scanner capacity without fixing inventory still leaves new accounts unverified.

## 16. Compliance metrics: avoiding pretty yet misleading dashboards

### 16.1. Metrics requiring accurate denominators

| Metric | Formula or Measurement | Limitation |
|---|---|---|
| **Requirement verification coverage** | Requirement-scopes with verified results / total mandatory requirement-scopes. | Do not drop `UNKNOWN` from denominator. |
| **Verified compliance rate** | Requirement-scopes verified passing / total applicable requirement-scopes per reporting policy. | Separate exceptions and missing evidence. |
| **Non-compliance count by risk** | Findings by severity/criticality and age. | Understates reality if test coverage is low. |
| **Evidence freshness/coverage** | Fresh evidence / complete sources across population needing checks. | Recently uploaded file may not reflect current state. |
| **Exception aging** | Expiring/overdue exceptions by scope and risk tier. | Few exceptions may mean unrecorded deviations. |
| **Remediation SLA attainment** | Findings verified closed on time / due findings in defined cohort. | Closing tickets does not equal verified fixes. |
| **Repeat finding rate** | Recurring issues per control/asset per definition. | May reflect improved testing methods. |
| **Control test pass rate** | Passing test cases / total executed test cases, by type. | Does not replace population compliance. |
| **Asset inventory coverage** | Assets with owners and assessment status / total mandatory assets. | Must reconcile against sources outside main inventory. |
| **Policy review currency** | Policies/standards reviewed on schedule / total active. | New policy does not prove operating control. |

Example: a period has **300 mandatory requirement–scope pairs**:

- 240 pairs verified passing.
- 25 pairs have verified violations.
- 20 pairs lack sufficient evidence.
- 10 pairs have approved time-bound exceptions.
- 5 pairs remain untested.

**Verified compliant / total applicable = 240/300 = 80%** under this illustrative reporting rule; never silently add the 10 exceptions into `PASS`, nor strip the 25 unknown/untested pairs from the denominator. If reporting a rate over **concluded items**, state the formula, sample set, exclusion reasons, and never present that ratio as representing all 300 pairs.

### 16.2. Do not substitute one ratio for risk assessment

One admin privilege violation on a shared control plane can outweigh 20 documentation violations on test systems. Dashboards should layer **risk tier, asset criticality, data class, and aging**, while still publishing counts/frequencies so large-scale issues are not obscured.

For preventive controls, one negative test proves blocking only at the tested time, route, and actor. For detective controls, "no alerts" may mean no events occurred or the source was turned off. Metrics must reflect **observability and sample limits**.

## 17. Internal compliance in SDLC and cloud operations

Embedding compliance into development workflows cuts late-discovery costs, yet production verification sources must remain intact.

| Stage | Controls and Evidence | What to Watch Out For |
|---|---|---|
| **Design** | Threat model, policy applicability, data classification. | Scope omitting new data flows/tenants. |
| **Commit/PR** | Requirement review, SAST/secret scan, branch protection. | Tests skipping dependencies or post-build generated files. |
| **Build** | Artifact digest, dependency scan, signing, SBOM when needed. | Scanning one artifact while deploying another. |
| **Deploy** | IaC policy, config validation, approved changes. | Runtime drift and manual deploy permissions. |
| **Runtime** | IAM review, logging health, vulnerability/patching, monitoring. | Missing agents/permissions dropping population. |
| **Incident** | Audit trail, escalation, containment, and remediation. | Turning off controls for "fast recovery" without approval. |
| **Recovery** | Restore/DR tests, data integrity, tenant isolation. | Backup success does not prove safe restore. |
| **Retirement** | Data export/deletion, credential revocation, asset decommission. | Data lingering in backups, subprocessors, or logs. |

A compliance engine can provide automated gates in CI/CD, yet should not be designed to "auto-skip all checks if the pipeline errors." Establish **risk-based fail-open/fail-closed rules**, break-glass approval owners, and audits on bypass actions.

### 17.1. Internal vs. external dependencies

A vendor may meet contractual security terms while a customer still violates internal policy by granting overly broad API scopes. Conversely, a customer may pass internal controls while a vendor's failure to supply backup/DR evidence creates an assurance gap. Assign owners to every control path per **shared responsibility**, never dumping all liability on one side.

## 18. Audit readiness and writing compliance reports

An auditable report needs **accurate information over dashboard colors**. Suggested structure:

1. **Objective and period:** which requirements were evaluated, why, over what window.
2. **Policy sources:** versions, effective dates, approvals, applicability.
3. **Scope:** services, accounts, assets, users/tenants, and justified exclusions.
4. **Methodology:** design/implementation/operating tests, sample selection, automated/manual.
5. **Evidence:** sources, queries, test IDs, timestamps, coverage, integrity/provenance.
6. **Results:** `PASS/FAIL/UNKNOWN/N/A/EXCEPTION` per requirement–scope, without mixing denominators.
7. **Findings:** risk, severity, owner, action, timeline, and retest plan.
8. **Limitations:** data gaps, reporting period, partial populations, untested routes, version shifts.
9. **Approvals:** executor, reviewer, risk acceptor, next review schedule.

### 18.1. Sample assurance statement

> During the assessment period documented in record A, the internal compliance program tested requirements on privileged access grants and audit logging across production cloud accounts listed in B under policy version C. Results confirm passing items carry evidence matching scope and timeframe; violation finding D has opened remediation, while log-gap E lacks sufficient evidence to conclude. Assets outside list B were not assessed, and this report must not be used to assert compliance with all external obligations.

This is a **structural template**. Placeholders A/B/C/D/E must be replaced with real IDs, periods, results, and evidence; never generate a `PASS` conclusion if verification steps did not occur.

### 18.2. Checking "traceability" before release

An independent reviewer should be able to trace from:

```text
Risk ID / Security objective
  → Policy clause / Version / Effective period
  → Requirement ID + applicability scope
  → Control design + owner
  → Test procedure + population + run ID
  → Evidence ID + source + timestamp
  → Result + reviewer + limitations
  → Finding / exception / remediation / retest
```

If the chain breaks anywhere, conclusions may need narrowing. For example, having a test ID without knowing rule version, or a screenshot without knowing which tenant, prevents reliably reproducing the assessment.

## 19. Testing the internal compliance program

Beyond testing individual security controls, test **whether the compliance verdict system catches missing sources, expired exceptions, and mapping errors**.

| Test ID | Data/Scenario | Expected |
|---|---|---|
| **ICOMP-01** | New production asset created in cloud account | Automatically added to population per applicability rule. |
| **ICOMP-02** | IAM role grant with valid approval matching actor/target/time | Passes approval criterion in specific scope. |
| **ICOMP-03** | Role grant without approval yet referencing an unrelated ticket | `NON_COMPLIANT`; does not wrongly join unrelated ticket. |
| **ICOMP-04** | Collector loses permissions in one production account | `UNKNOWN`/evidence gap; does not report overall compliant. |
| **ICOMP-05** | New policy version takes effect mid-period | Evaluates applicable time conditions accurately. |
| **ICOMP-06** | Exception matches resource yet has expired | Stops receiving `EXCEPTION_APPROVED`. |
| **ICOMP-07** | Proposed N/A because system lacks interactive login | Evaluated by control definition and identity type. |
| **ICOMP-08** | In-scope account generates zero events | Verifies source health and population; does not infer from silent stream. |
| **ICOMP-09** | Control fails yet remediation ticket created | Stays `NON_COMPLIANT` or `remediation-in-progress`; never flips to `PASS`. |
| **ICOMP-10** | Post-fix lacks retest evidence | `PENDING_RETEST`; finding not closed verified. |
| **ICOMP-11** | New audit report covers only legacy product | `OUT_OF_SCOPE` for new product; does not auto-pass. |
| **ICOMP-12** | Recent IAM snapshot followed by role changes | Triggers revalidation/current-state evidence. |
| **ICOMP-13** | Positive-only privilege test | Does not conclude least privilege without testing negative paths. |
| **ICOMP-14** | Periodic logging obligation loses 30 minutes of data | Coverage gap and bounded conclusion. |
| **ICOMP-15** | Automation rule bypassed by manual deploy | Detects drift or runtime enforcement gap. |
| **ICOMP-16** | Reviewer lacks permission to view raw artifact | Requests controlled access channel or assessed alternate evidence. |
| **ICOMP-17** | Account deleted from inventory yet still active in control plane | Detects mismatch without shrinking denominator artificially. |
| **ICOMP-18** | Exception has untested compensating control | Not treated as verified risk reduction. |

### 19.1. Governance simulation tests

In a tabletop, present an unapproved grant and a missing source simultaneously; ask the security assurance reviewer, control owner, and risk owner to independently determine results, accountability, and escalation. If the three interpret `NON_COMPLIANT` vs. `UNKNOWN` differently, adjust the rubric.

A quality test records **inputs, expected outputs, actual results, policy version, test owner, and limitations**; testing only a handful of sample cases does not allow claiming the system catches all violation types.

## 20. Pitfalls to avoid

| Pitfall | Consequence | Right Practice |
|---|---|---|
| Equating compliance with security | Masks risks outside policy. | Combine risk assessment and assurance. |
| Signed policy equals passing control | Lacks operational evidence. | Test design, implementation, and operation. |
| "No findings" means compliant | May be untested, missing logs, or partial scope. | Use `UNKNOWN` status and coverage tracking. |
| Fresh snapshot missing an account | Wrong conclusion for all production. | Inventory and source completeness. |
| Using approved tickets as population | Misses grants without tickets. | Derive population from real actions. |
| Not managing policy effective dates | Applies wrong period's rules. | Version and track validity over time. |
| Marking hard-to-deploy controls N/A | Hides real violations. | Evidence-backed conditional applicability. |
| Counting approved exceptions as PASS | Inflates rates artificially. | Report exceptions and residual risk separately. |
| One sample size for all risk tiers | Misses high-risk cases. | Risk-based sampling or 100% testing. |
| Treating CI pipeline pass as runtime pass | Misses drift and manual edits. | Runtime monitoring, config attestation. |
| Closing on due date without retest | Fake finding closures. | Evidence-backed verified closure. |
| Editing policy to match messy reality | Breaks governance. | Authorized approval and impact assessment. |
| Passing rate of tested cases represents full scope | Wrong denominator and confidence. | Publish coverage and limitations. |
| Over-collecting sensitive data | Creates audit repository risk. | Minimal evidence, access protection. |
| Ignoring vendors/integrations | Shared responsibility blind spots. | Map accountability, contractual evidence. |
| Reviewing compliance only pre-audit | Drift persists long-term. | Continuous monitoring and change triggers. |

## 21. Practical exercise

You are responsible for internal compliance of a SaaS platform spanning three production cloud accounts, one staging environment, a CI/CD pipeline, and a vendor providing customer-data export functionality. Internal policy mandates all production admin privileges have pre-grant approval; logging covers IAM events; production buckets block public write; release changes undergo review; and critical systems have restore-test evidence within approved policy scope.

Hypothetical data in the assessment period:

- `prod-a`: 35 role grants detected, all matching valid approvals after reconciliation.
- `prod-b`: 50 role grants detected, 2 failing to match approvals; one break-glass account was used with a post-review record awaiting approval.
- `prod-c`: collector lost IAM logs for 3 hours; dashboard reports 100% because no record was flagged failed.
- Staging has many users without MFA; unclear whether control definition covers only production or staging as well.
- CI pipeline blocks public-write configs, yet operations can still edit buckets directly via the cloud console.
- Vendor supplied an audit report for an older service version; new export feature has multi-tenant read permissions and is not yet in scope.
- Restore-test document for the critical system was generated 50 days ago; KMS mechanisms changed this week, requiring re-evaluation of result validity.

**Tasks:**

1. Distinguish internal obligations, relevant external obligations, and shared responsibility mechanisms; do not claim legal compliance without legal review.
2. Build a requirement register for at least five controls, each with owner, applicability, verification criteria, evidence source, and cadence/triggers.
3. Define population and sampling methods for IAM grants, cloud config, and CI/CD reviews; explain why approval tickets cannot replace role grants as the population.
4. Separately evaluate statuses for `prod-a`, `prod-b`, `prod-c`, and staging. State which evidence is needed for `NON_COMPLIANT`, `UNKNOWN`, and `NOT_APPLICABLE`.
5. Design a policy-as-code rule for buckets; add detection for direct out-of-CI edits.
6. Propose how to evaluate break-glass, compensating controls, time-bound exceptions, and approval chains.
7. Explain why the vendor audit report and restore test are insufficient to conclude on the new feature/architecture.
8. Create one finding for mismatched approvals, one evidence-gap ticket for log loss, and one change-trigger review for DR; assign owner, deadline, retest.
9. Write an assurance claim for the current period detailing scope, proven outcomes, evidence gaps, and unapproved residual risks.
10. Build a test matrix containing at least six cases (positive, negative, missing source, expired exception, runtime drift, and pending retest).

### Solution hints

- `prod-a` has evidence meeting approval requirements on the checked population if sources are complete; do not infer all other controls pass.
- `prod-b` has unapproved grant cases requiring risk-based investigation and handling; break-glass may be valid per workflow, yet still needs post-review and evidence.
- `prod-c` faces an **assurance gap**; do not report compliant for the period missing sources.
- Staging must be decided per **approved policy applicability**, never defaulting to N/A just for not being production.
- Pipeline blocking public write does not prove zero runtime drift from the cloud console.
- Vendor reports and restore tests are historical facts bound to specific scopes/scenarios; major changes require reassessment.

**Completion criteria:** reviewers can trace from **risk → policy → requirement → scope/population → test → evidence → status → finding/exception → remediation**, with no section using "no deviations observed" as absolute proof of "compliant."

## 22. Key takeaways

**Internal compliance is the verification of executing internal security requirements within a defined scope and timeframe, not completing a checklist.** A trustworthy program requires policies/standards with clear validity, appropriate control owners and accountability, complete inventories, design–implementation–operation tests, evidence with provenance and freshness, honest statuses for missing-data gaps, controlled exceptions, and retested remediation. Within **SECURITY_SECURITY_ASSURANCE**, the chain **risk – requirement – control – test – evidence – conclusion – remediation** is the foundation for sustaining security assurance and compliance continuously across development and operations.
