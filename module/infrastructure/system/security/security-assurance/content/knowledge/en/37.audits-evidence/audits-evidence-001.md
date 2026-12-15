# What Is an Audit? Auditing in Security Assurance and the Role of Evidence

An **audit (assessment/audit evaluation)** is a planned, methodical process performed with an appropriate degree of independence to **objectively collect, examine, and evaluate evidence** in order to determine **the extent to which the evaluated subject meets established criteria**. Audit results must clearly state the scope, review period, criteria, findings, evidence, and limitations of the conclusion.

Within the **Audit and Evidence** topic of the **SECURITY_SECURITY_ASSURANCE** module, auditing is a critical mechanism for establishing **evidence-based assurance** that a system and organization have defined, implemented, and operated security controls in accordance with approved objectives. Auditing connects risk analysis, security requirements, *security controls*, testing, monitoring, and corrective actions through arguments traceable to evidence.

A typical security audit question is:

> "Policy requires all administrative accounts to use MFA and undergo periodic access reviews. Within the **audit scope and period**, do we have sufficiently reliable evidence to conclude that these requirements are fulfilled?"

An audit does not stop at an operator's verbal answer, nor does it automatically equate "having a policy" with "being compliant." The auditor must verify what has actually been designed, configured, enforced, and operated in practice.

## 1. Learning Objectives

After this lesson, learners can:

- Explain what an audit is, and distinguish auditing from operational checks, monitoring, penetration testing, risk assessment, and certification.
- Define the **audit objective**, **scope**, **criteria**, **period**, **evidence**, **finding**, and **conclusion** for a security audit.
- Describe the workflow from planning, scoping/discovery, control testing, and recording findings to reporting and remediation follow-up.
- Evaluate evidence quality through relevance, sufficiency, reliability, integrity, and traceability.
- Design basic control tests; understand the limits of sampling and the difference between control design and operating effectiveness.
- Turn audit findings into actions with owners, due dates, and retesting to support a continuous security assurance program.

---

## 2. The Nature of Auditing: Evaluating Against Criteria and Evidence

To understand auditing, separate three elements:

1. **Audit criteria:** requirements or benchmarks used as the basis for evaluation. These may be approved policies, contractual clauses, selected standards, internal security requirements, applicable regulations, or a control set defined within an assurance program.
2. **Audit evidence:** verifiable information relevant to the criteria and scope—for example, system configurations, access records, test results, approval documents, change history, or direct observation.
3. **Audit finding / conclusion:** the result of evaluating evidence against criteria; showing areas of conformity, nonconformity, evidence limitations, and issues requiring action.

**Basic example:** An organization requires privileged accounts to use multi-factor authentication (MFA).

| Component | Audit Example |
|---|---|
| Subject | Administrative accounts on the cloud platform |
| Criteria | Approved IAM policy version requiring MFA for all human administrative accounts |
| Scope | Accounts belonging to three production environments during the reviewed quarter |
| Evidence | List of accounts/roles, MFA configuration, authentication logs, list of approved exceptions |
| Testing | Reconciling the privileged account population against MFA enforcement status, verifying exceptions and coverage |
| Finding | Three privileged accounts did not enforce MFA during the assessment period |
| Scoped conclusion | The MFA control did not fully meet the criteria within the tested scope |

The key point: **the auditor must have a sound basis for explaining why the evidence leads to the conclusion**. The statement "the administrator says MFA is enabled" is a lead to investigate, but is usually insufficient as the sole evidence for a conclusion on enforcement.

An audit can be viewed as a traceability chain:

```mermaid
flowchart LR
    A["Risks and security objectives"] --> B["Requirements / audit criteria"]
    B --> C["Controls to enforce"]
    C --> D["Evidence and test procedures"]
    D --> E{"Compare against criteria"}
    E -->|Conforms| F["Conformity result within scope"]
    E -->|Does not conform| G["Finding / deviation"]
    E -->|Insufficient evidence| H["Limitation or inconclusive"]
    G --> I["Remediation and re-verification"]
    H --> I
    F --> J["Report with explicit limitations"]
    I --> J
```

An audit provides **assurance bounded by scope and evidence quality**. It does not prove that a system has zero vulnerabilities, cannot be compromised, or will remain compliant indefinitely in the future.

## 3. Why Does Security Assurance Need Audits?

A security assurance program must answer two groups of questions: **are the requirements and controls appropriate for the risks?** and **how do those controls actually operate?** Audits help provide answers based on systematically examined evidence.

### 3.1. Confirming Conformity with Requirements

For example, an enterprise has the following rules:

- Employees access customer data only according to granted permissions and business need.
- Special privileges are approved, recorded, and periodically reviewed.
- Sensitive data is encrypted in transit and at rest according to policy.
- Suspicious activity must be logged, monitored, and backed by a response procedure.
- Backups must be restore-tested according to approved RTO/RPO.

An audit investigates whether the organization can **demonstrate** implementation of those requirements, and across which systems, user groups, and time periods.

### 3.2. Detecting Gaps Between Documentation and Practice

Two common situations:

- Policy requires quarterly access reviews; records show calendar invites for meetings, but no list of reviewed accounts, keep/revoke decisions, or evidence of post-review actions.
- A runbook describes backup restoration; backup jobs report success, yet restoration has never been tested at realistic data scale or over the recovery access path.

In both cases, the organization may possess documentation that is **formally complete** while lacking evidence that the controls operate effectively.

### 3.3. Informing Risk Decisions

Audit results help leadership and service owners decide: which weaknesses must be addressed first, where to allocate resources, what level of risk must be time-bound accepted, and which activities require retesting. To be useful, reports must distinguish **observed facts**, **risk/impact inferred from facts**, and **remediation recommendations**.

### 3.4. Driving Continuous Improvement

An audit delivers the most value when it creates a closed loop:

**Requirements → testing → findings → remediation → effectiveness verification → design/monitoring updates.**

Stopping at report issuance without tracking remediation means the audit has not fulfilled its improvement role in security assurance.

## 4. Core Terminology in an Audit

| Term | Meaning | Example |
|---|---|---|
| **Auditee** | Individual, group, unit, or organization whose activities fall within the audited scope | Payment service operations team |
| **Auditor** | Person performing the assessment, collecting, and reviewing evidence | Internal audit staff independent from operations |
| **Audit objective** | Purpose the audit needs to answer | Verify privileged account management meets policy |
| **Audit scope** | Boundaries of organization, systems, processes, locations, and time | Cloud production and IAM in Q3 |
| **Audit criteria** | Benchmarks used to evaluate against | IAM Policy v3.2, approved controls |
| **Audit program** | How a set of audits is organized and managed over a period | Annual security audit plan |
| **Audit plan** | Execution plan for a specific audit | Scope, schedule, techniques, resources, participants |
| **Working paper** | Work records documenting methodology, samples, tests, and reasoning | Verification sheet for 25 admin accounts |
| **Audit evidence** | Relevant, verifiable information | Logs, configurations, tickets, approvals, test results |
| **Audit finding** | Result of evaluating evidence against criteria | Two accounts lack privilege approval |
| **Nonconformity** | Failure to fulfill a specified requirement | Failure to perform access reviews on the defined schedule |
| **Audit conclusion** | Overall outcome based on audit objective, scope, and limitations | Access controls are generally implemented but lack periodic review evidence |
| **Corrective action** | Action to eliminate the cause of a nonconformity and reduce recurrence | Integrate provisioning workflow with approval and monitoring systems |

Organizations may use different terminology, templates, and rating scales. What matters is keeping **the definitions used in the audit** explicit and avoiding a "PASS" conclusion when criteria or test procedures have not been described.

### 4.1. Is an Audit Trail an Audit?

An **audit trail** is a trace of events, decisions, or changes in a system—for instance, who logged in, who modified a policy, or when a transaction was approved. It can serve as a **source of audit evidence**, but it is not the audit itself.

For example, enabling logging does not prove that all access grants were valid; the auditor still needs to reconcile logs against the access inventory, approval decisions, and policy. Conversely, not finding an event in logs is insufficient to assert the event never occurred without verifying that logging covers the right sources, covers the right time window, and experienced no data loss.

## 5. Common Types of Audits

There are several ways to classify audits. The groupings below help clarify **who inspects, against what, and for what purpose**.

### 5.1. By Relationship to the Audited Subject

| Type | Performed By | Application | Key Considerations |
|---|---|---|---|
| **First-party / internal audit** | Inside the organization; must remain objective and independent from the evaluated activity | Internal controls, policy compliance, operational effectiveness | Independence in judgment despite being in the same organization |
| **Second-party audit** | Customer or representative assessing a supplier/partner | Auditing partner security clauses | Access rights, scope, and information security require agreement |
| **Third-party audit** | External independent audit organization | Independent assessment or supporting certification under an applicable scheme | Assurance level, criteria, and authority depend on contractual/program purpose |

An **independent audit** does not mean "always issuing a certification." A third-party report, a contractual assessment result, and a certificate under a certification scheme have different objectives and rules.

### 5.2. By Assessment Objective

- **Compliance audit:** examines conformity with applicable requirements, policies, contracts, or a specific control set.
- **Operational audit:** examines the effectiveness, consistency, and operability of processes, including security controls.
- **Security / IT audit:** examines technology governance, access, changes, logging, data protection, recovery, and related risks.
- **Supplier audit:** evaluates service providers and controls within dependent relationships based on agreed access rights.
- **Certification / surveillance audit:** conducted within the context of a certification scheme with specific assessment requirements and procedures.

A single audit may belong to multiple categories simultaneously—for example, an internal audit of IAM compliance and the operational effectiveness of privileged accounts.

### 5.3. What Role Do Standards and Frameworks Play?

Documents such as **ISO/IEC 27001**, **ISO 19011**, **NIST Cybersecurity Framework**, **NIST SP 800-53**, or contractual requirements can support defining criteria, methodology, or control categorization depending on purpose. However:

- **ISO 19011** provides guidance on auditing management systems; it is not automatically a mandatory checklist for every security audit.
- Frameworks or control catalogs are reference sources for selecting and mapping requirements; their version, applicability scope, and specific criteria must be defined.
- "Using a framework" does not mean the organization is certified or meets every item in that framework.

When writing a report, clearly document **which criteria were selected** and **why they apply** to the in-scope services.

## 6. How Does Audit Differ from Reviews, Risk Assessments, and Penetration Testing?

| Activity | Primary Question | Typical Output | Limitations |
|---|---|---|---|
| **Audit** | Do controls/activities meet criteria within the scope and period? | Evidence, findings, conclusions, recommendations | Constrained by scope, sampling, and evidence |
| **Risk assessment** | What risks exist, what is their likelihood/impact, and how should they be treated? | Risk register, risk priorities, treatment options | Does not by itself prove controls are operating |
| **Vulnerability assessment** | What technical weaknesses are detected by tools/processes? | Vulnerability list, priority levels | Does not cover all governance and process risks |
| **Penetration testing** | Can vulnerabilities be exploited to achieve attack goals within authorized scope? | Exploit chains, demonstrated impact | Not an exhaustive test of every control or every point in time |
| **Continuous monitoring** | How are health and security signals changing? | Alerts, dashboards, logs, metrics | Raw data must be evaluated against criteria to form conclusions |
| **Control self-assessment** | Owners self-assess the controls they operate | Self-declarations, team-provided evidence | Risk of bias; requires independent verification depending on requirements |

An audit may **use** results from penetration tests, scans, monitoring, or risk assessments as part of its evidence, provided it verifies the quality, timing, scope, and meaning of those results.

**Example:** A vulnerability scanner reports zero critical CVEs across 20 scanned hosts. That may support a vulnerability management audit, but to conclude the vulnerability management process is effective, the auditor also needs to know whether the 20 hosts cover critical assets, triage criteria, remediation SLAs, exceptions, and resolution evidence across the entire audited period.

## 7. Principles for Credible Audits

Audits support decision-making only when the working methodology is trustworthy:

1. **Integrity and professional ethics.** Record facts accurately; do not alter results to satisfy the auditee or management.
2. **Objectivity and appropriate independence.** Assessors must manage conflicts of interest and must not self-attest work they designed or operated without independent review.
3. **Professional competence.** Understand systems, controls, risks, audit methodology, and tool limitations. Where cryptography, cloud, or legal expertise is needed, engage appropriate specialists.
4. **Evidence-based approach.** Conclusions must be commensurate with the quantity, quality, coverage, and reliability of the evidence.
5. **Risk-based focus.** Focus more heavily on high-impact functions, assets, accounts, data, dependencies, and processes.
6. **Information confidentiality.** Audits frequently handle access lists, configurations, sensitive logs, and customer data. Practice data minimization, manage access, and avoid placing secrets into audit workpapers.
7. **Truthful reporting with explicit limitations.** Distinguish findings, hypotheses, and recommendations; state cases where evidence was insufficient or could not be tested.
8. **Due care and traceability.** Maintain records of criteria, methodology, samples, procedures executed, tester identity, timestamps, source data, and decisions.

Independence does not necessarily mean the auditor must come from another company. An internal audit function can be organizationally and decisionally independent from the system-owning team. What must be controlled is **evaluating one's own work, conflicts of interest, and unencumbered access to data**.

## 8. Lifecycle of a Security Audit

A practical workflow consists of seven phases. Exact naming and sequencing may vary by audit type.

```mermaid
flowchart TD
    A["1. Define objective and scope"] --> B["2. Select criteria & plan"]
    B --> C["3. Understand system, controls, and risks"]
    C --> D["4. Collect evidence & test"]
    D --> E["5. Validate facts and draft findings"]
    E --> F["6. Report and make decisions"]
    F --> G["7. Remediate, retest, and follow up"]
    G --> H["Improve audit plan and assurance"]
    H --> A
```

### 8.1. Defining Objective, Scope, and Audit Period

Example:

```text
Objective:
  Evaluate privileged access provisioning and periodic review controls.

Scope:
  Production cloud platform, interactive admin accounts,
  service principals with sensitive permissions, approval workflow,
  access revocation, and logging.

Period:
  July 1 to September 30 of the specified audit year.

Out of scope:
  Test accounts not connected to production, unless cross-boundary
  permissions are discovered that impact production.

Criteria:
  Approved IAM policy; access provisioning/revocation procedure;
  logging requirements applicable to in-scope systems.
```

The scope must specify **units/assets**, **processes**, **systems**, **third-party responsibility boundaries**, **time period**, and **control types**. A statement like "audit cloud security" is too broad to select evidence and reach concrete conclusions.

If a new application only went live during the last 10 days of the quarter, indicate the period during which it existed. Do not treat the absence of data on days prior to deployment as a violation; nor ignore risks simply because the application is new.

### 8.2. Defining Criteria and Key Risks

The auditor reviews applicable requirements to build a mapping:

```text
Security objective
  -> risk to control
  -> policy/requirement
  -> specific control
  -> expected evidence
  -> testing technique
  -> result evaluation rule
```

For example: risk that terminated employee accounts retain access → policy requiring access revocation within a defined deadline → HR-to-IAM integration workflow → reconcile terminated personnel list, revocation tickets, and account status.

**Do not invent criteria during evaluation.** If the organization lacks an explicit access revocation deadline, the auditor may record a missing requirement and governance risk, but must not unilaterally assert a "24-hour" violation without an applicable basis.

### 8.3. Planning and Evidence Requests

The plan should specify owners, schedule, systems requiring access, document list, sampling rules, data protection measures, testing methods, and finding communication channels.

A *prepared-by-client (PBC) list* or evidence request may include: asset inventory, architecture diagrams, policy versions, account and role exports, activity logs, change request lists, security test results, and risk exceptions.

Agree on **how data will be extracted** to preserve semantics: source system, query, extractor identity, timestamp, timezone, filters, and record counts. A CSV file lacking "extracted from where, when, and filtered how" can introduce scope errors that are difficult for the auditor to detect.

### 8.4. Discovery and Testing

Common approaches:

| Technique | Action | Appropriate Situations |
|---|---|---|
| **Inquiry** | Interview control owners about processes and exceptions | Understanding design, identifying evidence sources to verify |
| **Observation** | Observe an execution of a process or operation | Understanding workflow and actual execution |
| **Inspection** | Review logs, configurations, tickets, approval decisions | Verifying audit trails and historical evidence |
| **Reperformance** | Auditor independently re-executes an authorized reconciliation or test | Validating result accuracy and whether the control operates |
| **Data analysis** | Analyze datasets of accounts, events, and exceptions | Testing large populations and finding rule-based exceptions |

Interviews help understand how a system *is expected* to work; inspecting configurations and event history helps confirm *what actually happened*. Combine methods when risk is high or a single source may be biased or incomplete.

### 8.5. Synthesizing Findings and Fact Validation

When an issue is identified, the auditor must verify facts with the control owner to distinguish:

- Was the event recorded accurately, or caused by faulty export/normalization?
- Which requirement actually applied at that point in time?
- Was there an approved, active exception with compensating controls?
- What is the business and security impact?
- Is there other evidence that alters the conclusion?

The validation process provides an opportunity to correct **factual errors**, not a right for the control owner to delete evidence-backed findings simply to avoid being named.

### 8.6. Reporting

The report should clearly state: objectives, period, scope, criteria, methodology, samples, limitations, overall assessment within scope, findings, risk levels, evidence, owner responses, actions, and due dates.

### 8.7. Follow-Up and Remediation Verification

An action should be considered **verified effective** only when closure conditions are satisfied via the corresponding verification test. Submitting a post-fix configuration screenshot may prove configuration at a single point in time; for periodic access review failures, subsequent operational cycles must also be examined.

---

## 9. Designing a Repeatable Control Test

A good test completely describes what should happen, input data, processing steps, and PASS/FAIL rules. Example:

| Attribute | Administrative IAM Test |
|---|---|
| Control objective | Privileged access is restricted to approved individuals and protected by MFA |
| Risk | Account compromise or excessive privileges causing data disclosure/modification |
| Criteria | Policy requires pre-grant approval and MFA for privileged accounts |
| Population | All administrative accounts in cloud production during the audit period |
| Evidence | Point-in-time account/role exports, approval requests, enforcement config, sign-in logs |
| Method | Reconcile role list against accounts, approvals, MFA configuration, and exceptions |
| Expected | No non-compliant accounts; all exceptions justified and approved |
| Finding | Describe each non-conforming subject, timestamp, and unmet criterion |
| Limitation | Accounts outside source systems or uncollected time periods |

An audit may need to test both whether **the control is properly designed** (*design effectiveness*) and whether **the control operated effectively during the audit period** (*operating effectiveness*).

- **Design:** if the process is followed as documented, is it sufficient to prevent or detect the target risk? For instance, provisioning requires approval from an appropriate manager.
- **Implementation at test time:** does the control currently exist in the system, or only on paper? For instance, the MFA policy is actually assigned to the administrative account group.
- **Operation over the period:** did the control operate continuously/at the required frequency when triggering events occurred? For instance, all grants during the quarter went through approval, and revocations were processed within deadline.

Operating effectiveness over an entire quarter cannot be concluded from a single end-of-quarter configuration screenshot if the policy could have been disabled at other times. Change logs, historical configurations, or evidence commensurate with the risk and control operation are required.

## 10. Audit Evidence: What Characterizes Good Evidence?

Evidence quality determines how trustworthy the conclusion is. When receiving evidence, the auditor should ask:

1. **Relevance:** which specific criterion does this data answer? Sign-in logs alone do not prove access was approved.
2. **Sufficiency:** are quantity and coverage appropriate for the risk, period, control type, and sampling method?
3. **Reliability:** which source generated it, who can modify it, and could the data be filtered or forged? Can it be independently verified?
4. **Accuracy:** do records reflect the right subject, time, state, conditions, and field definitions?
5. **Integrity:** was data truncated, altered, or lost during extraction/storage?
6. **Timeliness:** does evidence reflect the exact target period, rather than an outdated snapshot or future state?
7. **Traceability:** can another reviewer trace from the conclusion back to original records, queries, versions, and tests?

| Evidence | Value | What Must Be Verified |
|---|---|---|
| **Approved policy** | Proves criteria are established | Effective date, version, applicability scope |
| **Configuration export** | Shows configuration at one or more timestamps | Source, environment, filters, read permissions, and timestamp |
| **System audit logs** | Records events and changes within logging scope | Logging coverage, time synchronization, retention, and tamper protection |
| **Approval tickets** | Proves decision and approver | Linkage to actual account/role, chronological order (before vs. after) |
| **Scan or automated test results** | Provides repeatable verification | Scan scope, rule/tool version, inputs, false negatives |
| **Interview notes** | Clarifies how processes operate | Must corroborate against records/execution for material conclusions |
| **Screenshot** | Quickly illustrates UI state | Environment, timestamp, authenticity, lack of history and full population |

Strong evidence typically allows **cross-verification across multiple sources**. For example, cloud role exports, approval tickets, and IAM logs all point to the same permission change; if they disagree, the discrepancy itself is an issue to investigate.

### 10.1. Evidence Chain of Custody

Technical evidence can be recorded with metadata such as:

```yaml
evidence_id: EVD-IAM-EXAMPLE-001
criterion_id: IAM-PRIV-01
asset: cloud-production
period_start_utc: "2026-07-01T00:00:00Z"
period_end_utc: "2026-10-01T00:00:00Z"
source_system: identity-and-access-platform
collected_at_utc: "2026-10-03T08:15:00Z"
collected_by_role: audit-readonly
collection_method: privileged-role-export
filters: "include all interactive privileged identities"
source_record_count: 120
artifact_ref: "evidence/restricted/iam-privileged-export"
integrity:
  algorithm: sha256
  digest_ref: "evidence/restricted/iam-privileged-export.sha256"
handling:
  classification: confidential
  allowed_readers: [audit-team, designated-control-owner]
  retention_policy_ref: "organization-approved-policy"
```

This is only an **illustrative template**. A hash can help detect modifications to a recorded file; **a hash does not by itself prove the source data is accurate, complete, or untampered prior to extraction**. Sensitive evidence should be stored in a permission-controlled repository with access logging, versioning, and policy-compliant preservation; never embed passwords, tokens, private keys, or unnecessary personal data into reports.

### 10.2. Missing Evidence Does Not Always Equal Control Failure

Distinguish three situations:

- **Evidence shows nonconformity with criteria:** for example, logs and configuration confirm MFA was not applied to privileged accounts when required by policy.
- **Insufficient evidence provided:** for example, the system deleted logs so the auditor cannot determine whether access reviews were completed on time.
- **Evidence confirms conformity within tested scope:** for example, all selected samples had valid approvals, supporting a conclusion under the applied methodology.

Missing evidence may result in a *scope limitation*, *not demonstrated*, or a finding related to record-retention obligations if the criteria themselves require preserving evidence. **Do not turn missing evidence into a definitive claim that a violating event occurred**, nor declare PASS when verification is impossible.

## 11. Audit Sampling: Inferring Accurately Within Scope

Auditors cannot always inspect every single event. With millions of records, it may be necessary to combine full-population structured data analysis with sampling a subset for deep verification.

### 11.1. Decisions That Must Be Documented

- **Population:** what is the complete set of eligible items within the audit scope and period? Is it complete and accurate?
- **Sampling unit:** an account, a permission grant, a ticket, a change, an operational day, or a transaction?
- **Sampling approach:** risk-based, random, stratified by sensitivity, or 100% testing for critical privileged groups.
- **Sample size:** based on objective, risk, variability, and desired assurance level; do not use a fixed sample size for every audit.
- **Exception handling:** how exceptions are recorded, root cause investigated, and sample expanded when deviations are found.
- **Conclusion boundary:** what claims the results support, and whether generalization to the full population is valid.

For example, selecting **25/120** accounts for approval testing using a risk-based method, where 3 accounts lack valid approvals. The conclusion can assert **3 exceptions among the 25 tested accounts** and require investigating impact scope. It must not be extrapolated as "12% of all 120 accounts are non-compliant" if the sampling method does not support statistical inference.

Even when querying 100% of accounts, verify **completeness of the input list, correctness of the query rules, and reliability of source data**. Scanning 100% of a list that omits one cloud account still leaves a major blind spot.

### 11.2. When Should Testing Be Expanded?

Expand testing when an issue appears systemic: permissions granted via a workflow that bypasses approval, inventory sources missing assets, logging periodically disabled, or a deployment pipeline granting overly broad roles across multiple services.

A single exception may reflect an isolated mistake or a broader process flaw. Assessing cause, impact, and adding targeted samples helps distinguish between them, provided the **expanded test and its results are transparently disclosed**, rather than merely merging numbers while ignoring the methodology change.

## 12. From Evidence to Audit Finding

A compelling finding fully answers:

- **Criteria:** what is the applicable requirement?
- **Condition:** what is the actual observed state?
- **Evidence:** which sources, samples, and timestamps prove the condition?
- **Cause (if supported by evidence):** why did this occur? What is verified cause versus hypothesis?
- **Effect / risk:** what is the actual consequence or potential impact, bounded by finding scope?
- **Recommendation / corrective action:** what must be done to fix it and prevent recurrence?
- **Owner, due date, verification:** who is responsible, by when, and how will it be verified?

An example finding record:

| Field | Example |
|---|---|
| ID | IAM-AUD-007 |
| Criteria | Policy requires administrative privileges to be approved prior to grant |
| Condition | 3/25 sampled admin accounts lacked valid approval records in the provided data |
| Evidence | Role exports, ticket registry, reconciliation query, and re-verification workpapers |
| Risk | Special privileges may be granted outside process, increasing risk of unauthorized actions |
| Root cause | Not yet concluded; investigation found the service-account creation system has a provisioning path outside the standard workflow |
| Recommendation | Bring all provisioning paths under approval/control mechanisms; review existing accounts |
| Owner & due | IAM service owner, per organization-approved deadline |
| Closure test | Test provisioning paths, post-remediation account set, and approval logs over an appropriate cycle |

**Severity** is not based solely on exception count: a single full-production admin account without MFA may be far more severe than many narrowly scoped test accounts. Assessment must consider assets, effective permissions, exploitability, compensating controls, exposure, and impact.

Avoid vague advice such as "increase security awareness" when the cause may be an automated provisioning path lacking approval checks. Useful actions fix the failing mechanism and produce **measurable outcomes**.

## 13. End-to-End Example: Auditing the Privileged Access Process

Assume a retail platform has three production cloud accounts and 120 identities/accounts holding elevated privileges; numbers are illustrative.

**Scenario:** Verify in Q3 whether special privileges were approved, protected by appropriate MFA, and periodically reviewed.

### Step 1 — Establish Scope and Criteria

The auditor locks down identity sources, roles classified as privileged, effective policies, audit period, and which automated principals do not use interactive MFA but must satisfy equivalent workload identity controls. Do not impose human interactive MFA criteria onto service principals if policy distinguishes the two types.

### Step 2 — Verify List Completeness

Collect cloud account inventory, role exports, account lists, and service principals. Cross-check across sources to avoid missing accounts, orphaned accounts, and permissions inherited via groups.

### Step 3 — Stratified Testing

- **Interactive group:** reconcile MFA enforcement status, sign-in records, and approved exceptions.
- **Workload identity group:** verify secret/key rotation, permission scope, and machine identity management evidence per applicable criteria.
- **New grants:** verify request records and approver sign-off prior to policy/role application.
- **Periodic review:** inspect the reviewed list, responsible reviewer decisions, and revocation of unneeded privileges.

### Step 4 — Record Hypothetical Results

| Test | Illustrative Result | Meaning |
|---|---|---|
| Match inventory against role list | 120 subjects identified in scope | Basis for defining population; still note source limitations |
| Approval check on 25 sampled accounts | 22 had records; 3 lacked demonstrated approval | Finding on approval trail; requires checking justification and cause |
| MFA enforcement check on interactive users | 2 accounts retained a sign-in path not enforcing MFA | Basis for configuration deviation under applied criteria |
| Quarterly access review | Confirmation sheet exists, but lacks revocation evidence for 4 flagged unneeded privileges | Process fails to demonstrate a closed post-review remediation loop |
| IAM logging | Logs exist, but events missing from one newly added account | Limits monitoring and verification of that account's activity |

Do not sum these numbers into a "total number of violations" because a single account may appear in multiple tests, findings apply to different criteria, and some cases represent **insufficient proof**.

### Step 5 — Conclusion and Remediation

An appropriately scoped conclusion:

> Within the production IAM scope and specified audit period, some provisioning, MFA, and review mechanisms showed evidence of operation. However, exceptions documented in the findings indicate enforcement and monitoring remain inconsistent. This conclusion applies to the stated systems, period, and tests; it does not extend to out-of-scope environments.

Following the audit, the IAM owner implements changes: closes the out-of-workflow provisioning path, fixes MFA, integrates logs for the new account, and adds automated reconciliation of unneeded privileges. The auditor retests against closure criteria: tests new provisioning scenarios, inspects affected accounts, reviews monitoring logs, and observes an appropriate review cycle.

A screenshot showing MFA configuration changed is **not enough** to close a multi-month operating effectiveness finding if the root cause was a provisioning workflow containing a path that bypassed policy.

## 14. Audit Reporting and Writing Accurate Conclusions

A report may include the following sections:

1. Purpose, intended audience, and performing unit.
2. Scope, period, applicable criteria/versions, and scope exclusions.
3. Evidence collection methodology, population, sampling, and testing.
4. Summary conclusion per audit objective, confidence level, and limitations.
5. Findings mapped to criteria, evidence, risk, priority, and root cause if determined.
6. Control owner responses, remediation plan, owner, and due date.
7. Follow-up items, residual risks, re-verification schedule, or inputs for next period's audit plan.

A structured results section:

```yaml
audit_id: SEC-AUD-EXAMPLE-2026
service: order-platform
objective: privileged-access-governance
scope:
  environments: [production]
  period: "2026-Q3"
criteria:
  - "approved-iam-policy-version"
  - "approved-access-review-procedure"
tests:
  - id: ACCESS-APPROVAL
    population: 120
    sample_checked: 25
    exceptions_observed: 3
    result: FINDING
  - id: MFA-ENFORCEMENT
    result: FINDING
  - id: ACCESS-REVIEW-FOLLOWUP
    result: FINDING
limitations:
  - "non-production accounts were not examined"
findings:
  - "IAM-AUD-007"
  - "IAM-AUD-008"
  - "IAM-AUD-009"
overall_conclusion: "gaps identified within defined scope"
evidence_index: "restricted-audit-evidence-index"
```

This template only illustrates how to structure information. **Do not treat FINDING/PASS strings or self-reported numbers as independent evidence**; everything must trace back to documents, logs, tests, and the responsible assessor.

### 14.1. Do Not Overgeneralize Beyond Scope

Accurate: "The sampled transactions within the tested scope had complete approval records."

Misleading: "All company transactions are always properly approved."

Accurate: "No unauthorized access events were found in the evaluated log sources, during the period with available data, and under the described analysis rules."

Misleading: "The company has experienced zero unauthorized access."

**Absence of evidence** can result from missing log sources, short retention, incomplete detection rules, or out-of-scope subjects. Assurance levels must therefore remain tied to explicit conditions.

## 15. Post-Audit: Corrective Action and Effectiveness Tracking

Issuing a report does not eliminate risk. In a security assurance program, the control owner must manage findings through their lifecycle:

```mermaid
flowchart LR
    A["Finding confirmed"] --> B["Risk triage & owner"]
    B --> C["Corrective action plan"]
    C --> D["Implemented"]
    D --> E["Retest & evidence"]
    E --> F{"Effective per criteria?"}
    F -->|Yes| G["Verified closed"]
    F -->|No| H["Reopened / replan"]
    H --> C
    B --> I["Risk exception approval"]
    I --> J["Track expiry and residual risk"]
```

Each finding should include:

- **ID and evidence links** to explain accurately what occurred.
- **Owner** accountable for remediation, decision authority, and supporting teams.
- **Action plan** addressing root cause; specifying interim risk mitigation while remediation is pending.
- **Due date** and priority based on security/business impact.
- **Measurable acceptance criteria** and retest method.
- **Retest result** with new data, timestamp, and verifier identity.
- **Residual risk** remaining and formal acceptance by authorized approvers when needed.

Common statuses distinguish: *OPEN*, *ACTION IN PROGRESS*, *IMPLEMENTED*, *RETEST FAILED*, *VERIFIED CLOSED*, *RISK ACCEPTED WITH EXPIRY*. These are examples; not all organizations must use identical names.

**Note:** "Implemented" does not mean "effective." If the root cause was an inoperative quarterly access review control, at least one appropriate review cycle must be observed or a representative test constructed to demonstrate the new workflow functions. If an urgent change lacks time to wait for a new cycle, technical implementation may be partially closed while keeping operational effectiveness evidence open under an approved approach, avoiding claims beyond the data.

## 16. Audit Readiness and Continuous Assurance

Rather than scrambling for documents right before audit season, organizations can build **continuous evidence readiness**:

- Link each control to its **owner, criteria, evidence sources, frequency, storage location, and retention policy**.
- Collect evidence in a controlled manner from IAM, SIEM, cloud configurations, CI/CD, change management, and approval systems.
- Standardize timestamps, asset identifiers, policy versions, test results, and ticket links.
- Configure alerts for **drift**: overly broad new roles, disabled logging, untested backup restores, overdue unrevoked access.
- Verify **telemetry quality and coverage** before relying on it as audit evidence.
- Track overdue finding rates, failed retests, expired exceptions, and controls lacking evidence.
- Conduct risk-based independent reviews, especially where operations teams cannot self-attest.

**Automated evidence collection** reduces manual effort, but does not replace professional judgment. A tool may pull MFA settings daily; the auditor still needs to verify account mapping, exceptions, inherited permissions, data-gap intervals, and whether MFA is actually enforced on the target sign-in paths.

### 16.1. Security Boundaries for the Evidence Repository

An evidence repository often contains sensitive system details and must itself be protected: role-based access control, access logging, data minimization, redaction of unnecessary details, appropriate encryption, and policy-driven retention and deletion. In situations involving incident investigation, separate evidence preservation procedures may be required per legal and organizational obligations.

Do not copy bulk account lists, tokens, customer data, or secret configurations into widely shared report files. Use **reference IDs** and an access-restricted evidence repository so authorized personnel can verify details when needed.

## 17. Common Pitfalls in Understanding and Conducting Audits

| Mistake | Why It Is Wrong | Corrective Approach |
|---|---|---|
| Treating audit as filling out a checklist | Checklists may miss risk context and fail to test effectiveness | Always link criteria to risks, controls, and evidence |
| Concluding compliance just because a policy exists | Policies do not prove controls are enforced | Inspect configurations, events, and operational samples |
| Using a single screenshot as historical proof | Reflects only one state lacking source and period | Use historical exports/logs; verify source and timestamps |
| Failing to clearly define the audit period | Cannot tell if data covers the required timeframe | Lock scope and period from the outset |
| Failing to verify population | May miss accounts, workloads, or suppliers | Reconcile inventory against independent sources |
| Treating sample results as the entire population | Invalid statistical inference | Explicitly state sampling method and limitations |
| Treating missing evidence as guaranteed violation | Could be retention, access, or data-source failure | Classify evidence gap and establish proper basis |
| Treating zero findings as absolute security | Audits do not cover every scenario or future state | Conclude within scope, method, and limitations |
| Assigning auditors to evaluate their own controls | Prone to bias and conflict of interest | Enforce cross-checks/independent assessment |
| Issuing findings without follow-up | Risk persists indefinitely | Assign owner, due date, closure criteria, and retest |
| Closing findings as soon as a ticket hits "Done" | Does not prove the action is effective | Retest against actual runtime/operational data |
| Storing all evidence in uncontrolled locations | Increases data exposure and tampering risks | Access-restricted vault, audit logs, explicit retention |

## 18. Practice Exercise

**Scenario:** An online payment service provider establishes three requirements: (a) all production permissions must be approved prior to grant; (b) human privileged accounts must use MFA; (c) access must be reviewed quarterly and unneeded permissions revoked.

The auditor receives: an approved policy; an Excel spreadsheet listing 40 admin accounts without source information; a screenshot showing MFA enabled on one account; five access grant tickets; one access review meeting minutes document; and IAM logs missing 20 days due to retention settings.

**Questions:**

1. Define the **audit objective, scope, period, and criteria** that must be locked before testing.
2. Why are the provided materials **insufficient** to conclude that all three requirements are met?
3. What additional evidence sources should be requested to verify population completeness and operating effectiveness?
4. Regarding the 20 days of missing logs, when is it a retention violation finding, when is it an **evidence scope limitation**, and when can it be both?
5. If 10/40 accounts are sampled and 2 lack approvals, what can be accurately concluded? What must be done to understand the extent of impact?
6. Write a finding containing **criteria, condition, evidence, risk, recommended action, owner, and verification**.
7. When the IAM team submits a post-fix screenshot showing "MFA enabled," what else must be checked before closing the MFA finding?

**Self-Check Guidance:**

- Additional sources could include IAM/cloud production inventories, role memberships, access requests, timestamped approvals, MFA enforcement status, configuration logs, and permission change history.
- Missing logs may violate retention requirements if policy specifies corresponding retention; simultaneously, they prevent the auditor from verifying part of the operational period. These two conclusions must be recorded **separately with distinct bases**.
- Two exceptions in a sample of 10 indicate **at least two instances in the tested sample had issues per available evidence**. Do not automatically conclude 20% of all accounts are non-compliant when the sampling method does not support that inference.
- A post-fix screenshot helps verify a configuration at capture time. Closing a broader MFA finding requires evaluating the relevant account population, actual sign-in paths, inherited permissions, exceptions, and operational data against established criteria.

## 19. Key Takeaways

An **audit** is an objective process of evaluating a subject **against defined criteria**, based on **verifiable evidence**, to deliver findings and conclusions **within an explicit scope and period**. In security assurance, an audit's value lies in turning security requirements into testable questions, identifying gaps between design and operation, and tracking remediation through to verified effectiveness evidence.

A trustworthy audit conclusion must answer: **What was examined? Against which criteria? Over what timeframe? Using which tests and evidence? What were the actual results? How far does the conclusion apply, and what limitations remain?** Wherever these cannot be fully answered, the audit program must continue collecting evidence or clarify scope before making decisions.
