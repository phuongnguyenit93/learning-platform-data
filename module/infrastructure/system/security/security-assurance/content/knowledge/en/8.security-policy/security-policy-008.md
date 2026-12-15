# Secure Development Policy in Security Assurance

## 1. What Is a Secure Development Policy?

A **secure development policy** is an organizationally approved set of principles, requirements, and responsibilities governing how systems are protected **across the entire software development lifecycle**: from requirements elicitation, design, coding, testing, integration, and release through operations, maintenance, and decommissioning. Policy must establish rules that are actionable, measurable, verifiable, and enforceable when unmet.

For instance, saying "the development team should keep security in mind" is general advice, not a testable rule. A more useful statement is:

> **Every feature accessing tenant-scoped data must have a backend authorization requirement and a negative test verifying cross-tenant access fails before entering production. Test results must be tied to the release version.**

The second statement specifies **who executes, which requirement, which scope, when it must finish, and what evidence is required**. If tests fail, the team knows to file a finding, remediate, retest, or escalate for an authorized decision.

In the **Security policy** chapter of the **SECURITY_SECURITY_ASSURANCE** module, development policy aims beyond merely reducing bug counts. Its goal is enabling the organization to **substantiate with evidence that systems meet security objectives**—from risk analysis and requirements, security control design, testing, and auditing through finding remediation and continuous security assurance improvement in development and operations.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish a secure development policy from technical standards, procedures, and implementation guidelines.
2. Establish scope, roles, responsibilities, applicability thresholds, and exception mechanisms for a secure development policy.
3. Write verifiable requirements across every phase of the Secure Software Development Lifecycle (Secure SDLC).
4. Map policy clauses to risks, security controls, tests, evidence records, and release decisions.
5. Organize compliance verification, deviation handling, and policy updates based on feedback from testing, audits, incidents, and technology changes.

## 2. Distinguishing Policy, Standard, Procedure, and Guideline

An effective policy must stay stable enough to guide many projects without becoming too vague to verify. Organizations therefore separate document tiers:

| Tier | Question Answered | Access Control Example |
| --- | --- | --- |
| **Policy** | What **must the organization achieve**, who is accountable, and what are the approval terms? | Every feature reading/modifying sensitive data must enforce server-side authorization, verified pre-release. |
| **Standard** | What are the **specific rules and minimum criteria** proving compliance? | Defines tenant-check patterns, session management rules, log formats, and testing levels per data tier. |
| **Procedure** | What are the **execution steps, approvers, and checkpoints**? | How to build a threat model, request reviews, run tests, handle findings, and archive evidence. |
| **Guideline** | What **recommended practices** help meet requirements? | Spring Security authorization patterns, MockMvc test examples, pull-request checklists. |
| **Record / Evidence** | Within what scope was the rule **implemented and effective**? | Commit-linked authorization test reports, approval logs, release-decision minutes. |

Not every organization uses identical names; what matters is **mandatory force, approval authority, and clear verification**. Policy states "permissions must be checked per resource"; standards specify design and minimum criteria; procedures detail steps; evidence demonstrates results on the real release.

### 2.1. Distinguishing Normative Terms to Keep Policy Auditable

- **MUST:** mandatory requirement within the defined scope, permitting exceptions only if policy allows.
- **SHOULD:** strong recommendation; deviations require documented justification per process.
- **MAY:** permitted option.

Use "MUST" only where the organization has **enforcement mechanisms, evidence, and authority to handle deviations**. Never label an engineering preference an enterprise-wide mandate without formal approval.

### 2.2. Policy Alone Does Not Prove a System Is Secure

An approved policy proves only that **the organization established requirements**. Adding a CI check proves **that check runs in that scope**. Concluding a control is effective requires checking:

1. Does the requirement apply to the right products, assets, and data flows?
2. On which environment and version is the mechanism deployed?
3. Does evidence demonstrate the desired security behavior?
4. Which features remain untested or carry open exceptions?
5. Who verified residual risk and authorized the release within proper authority?

## 3. Essential Components of a Secure Development Policy

A policy document should specify **at minimum**:

| Component | Content to Clarify |
| --- | --- |
| **Purpose** | Security objectives, consequences, and business needs the policy protects. |
| **Applicability scope** | New projects, live systems, internal apps, APIs, mobile, cloud, third-party code, outsourced integrations, and dev/test/prod environments. |
| **Target roles** | Product owners, risk owners, engineering, QA, security, operations, suppliers. |
| **Mandatory requirements** | Secure SDLC controls, pre-release gates, data and dependency protections. |
| **Referenced standards & procedures** | Where to find detailed criteria, threat-model templates, checklists, test plans, incident/remediation flows. |
| **Evidence to retain** | Record types, authors, provenance, scope, versions, timestamps, access controls, and retention rules. |
| **Deviations & exceptions** | Eligibility criteria, authority, exposure mitigations, expirations, monitoring, and refusal rights. |
| **Effectiveness monitoring** | Metrics, compliance checks, response duties, review cadence, and update triggers. |
| **Version control** | Document owner, approver, effective date, change scope, and revision history. |

Policy should scale by **risk severity and system tier**, without leaving arbitrary blind spots. A public brochure site and a funds-transfer service may require different test depths, yet both must fulfill baseline duties defined for their scopes.

### 3.1. Scope Extends Beyond Coders

A system also depends on pipelines, registries, artifacts, CI accounts, code-review tools, dependency packages, infrastructure, logs, and vendors. Secure development policy cannot merely tell "developers to write safe code." It must assign conditions across engineering, operations, security, legal, and business owners.

**For suppliers**, embed obligations in contracts/addenda or third-party assessments. Outsourcing development never relieves the buyer from reviewing evidence, risks, and integration conditions.

## 4. Foundational Principles of Secure Development Policy

### 4.1. Security by Design and Risk-Driven

Build security into **requirements and architecture** before writing code, rather than scanning only at project end. Start with assets, **confidentiality – integrity – availability**, traceability/privacy needs, data flows, and threat scenarios. Review rigor should match consequence; where impact lacks evidence, verify rather than guessing low.

### 4.2. Least Privilege, Defense in Depth, and Secure Defaults

- **Least privilege:** users, services, CI runners, and vendors hold only permissions required for approved tasks.
- **Defense in depth:** layer controls across backend, database, infrastructure, monitoring, and workflows—never rely on one partial barrier.
- **Secure defaults:** sensitive features, permissions, and sharing paths remain closed unless explicitly requested; deny unauthorized access.
- **Environment separation:** never copy production data or production secrets casually into dev/test; separate deployment privileges from approval authority.
- **Change control:** code, config, schema, and permission edits undergo review, leave trails, and define deviation handling.

### 4.3. Evidence-Based Assurance

A security control provides assurance value only when verified **to mitigate the exact risk scenario**. Disk encryption does not fix an API leaking unauthorized data post-decryption; "backups exist" does not prove recoverability. Evidence must match risk and requirements, carrying **version, environment, timestamp, scope, and outcome**.

### 4.4. No Unauthorized Risk Acceptance

Engineering owns implementation, QA owns verification, security supports assessment—yet only the **risk owner** or authorized leadership may accept residual risk per rules. Never use exceptions to legitimize violating mandatory laws, contracts, or non-waivable obligations.

## 5. Policy Requirements Across Secure SDLC Phases

### 5.1. Initiation and Requirements Analysis

**Proposed policy clauses:**

1. **Every product or material change must identify a service/risk owner**, data classes, business impact, and applicable mandatory obligations prior to design.
2. **Security requirements must describe verifiable behavior**, not merely "be secure" or "comply."
3. Create or update a risk assessment / threat model when adding data paths, elevated privileges, vendors, payments, sensitive data, or organization-defined triggers.
4. Every requirement must carry an **ID, owner, acceptance criteria, and evidence repository**.

**Examples:**

| Weak Requirement | Verifiable Requirement |
| --- | --- |
| "Protect HR data." | "Users in tenant A cannot read, search, export, or download tenant B records across any in-scope API." |
| "Payment features must be safe." | "Payout-account edits take effect only after backend verification of authorized role and approval state." |
| "System has backups." | "Recoverability is tested against RTO/RPO approved by the business owner." |

**Minimum evidence:** asset inventory, data classification, requirements list, risk IDs and approvers, and logged unverified conditions.

### 5.2. Architecture and Design

Policy should mandate security reviews for risky changes, covering:

- Data-flow diagrams and **trust boundaries** across browsers, APIs, services, databases, partners, and file stores.
- Design of **authentication, authorization, sessions**, service identities, and tenant isolation rules.
- Handling of data in transit/at rest, encryption and key management, secrets, backups, logs, exports, and access controls.
- Untrusted input entry points, validation, injection defenses, error handling, and resource bounds.
- Third-party dependencies, availability assumptions, incident workflows, and recovery plans.

**Design gates** must ask more than "do you have a diagram?" Verify **major threats map to controls and test plans**. Unmitigated risks require an assigned owner and explicit treatment decision.

### 5.3. Coding and Source Code Management

Practical rules:

1. Manage code and config edits in access-controlled repositories with full history.
2. Protected branches or equivalents enforce **authorized peer reviews**; authors cannot bypass mandatory approvals.
3. Apply language- and platform-appropriate **secure coding standards**: input validation, contextual output encoding, parameterized queries, server-side authorization, safe error handling, and secret protection.
4. Never hardcode tokens, passwords, production keys, credentials, or real personal data in source, commits, test fixtures, or logs.
5. Prioritize security reviews for changes touching identity, authorization, payments, cryptography, secrets, sensitive data, and tenant boundaries.
6. Exceptions to code review, secret checks, or critical gates require time-bound approval; prohibit untracked bypasses.

**Evidence:** pull requests, reviewers, commits, automated check outputs, decision logs, and risk/requirement links. Reviewer counts or zero lint warnings **do not prove** authorization logic meets requirements.

### 5.4. Software Dependencies and Supply Chain

Development policy must cover **libraries, container images, build tools, CI runners, package registries, and release artifacts**:

- Consume dependencies and registries solely from organization-approved sources.
- Maintain component/version inventories with update owners; generate a **Software Bill of Materials (SBOM)** where warranted by product and obligations.
- Scan and triage dependency/image vulnerabilities by real exploitability, version, and usage scope—never solely by raw severity scores.
- Restrict CI/CD privileges and secrets; protect artifacts and provenance commensurate with system criticality.
- Operate workflows to ingest advisories, verify impact, prioritize patches, handle unsupported versions, and retest.

**Example:** A library carries a theoretically critical flaw whose vulnerable function is never invoked by the app. The team must still **evaluate and document rationale**, never dismissing it as "not applicable" blindly. Conversely, a medium-scored flaw sitting on an internet-facing API serving sensitive records may demand urgent priority.

### 5.5. Security Testing and Acceptance Criteria

Policy must define **which test types are mandatory for which systems or changes**, rather than merely saying "run a security scan":

| Verification Category | Objective | Evidence to Retain |
| --- | --- | --- |
| **Code / dependency / secret scanning** | Catch risky patterns, vulnerable dependencies, and leaked secrets early. | Commit-linked scan outputs, scope, tool configs, triage status. |
| **Unit / integration security tests** | Verify auth, authorization, validation, error handling, and integrity logic. | Test cases, test data, expected/actual outputs, build and environment. |
| **Authorization negative tests** | Prove insufficient-privilege subjects are denied backend-side, especially cross-tenant and per-object. | Test reports for missing roles, wrong tenant, invalid state, out-of-scope roles. |
| **API / DAST or appropriate dynamic checks** | Verify runtime behavior across entry points and malformed cases. | Endpoint scope, deployed build, results, findings, and limits. |
| **Config / IaC and runtime checks** | Detect overly broad privileges, exposed services, baseline drift. | Config snapshots, policy-check outputs, environment verification. |
| **Restore / failover / incident drills** | Verify availability and response capability, not just written plans. | Measured timings, data loss, results against approved targets. |
| **Independent review (where needed)** | Challenge assumptions, design, and flaws beyond routine test suites. | Scoped review/pentest/audit reports and remediation decisions. |

**Sample rule:** if a critical security requirement lacks suitable verification evidence, its status is **unverified**—never default to "pass." Confirmed flaws require severity, owner, action, deadline, exposure mitigation, and **retest** before closure.

### 5.6. Release Gate

Policy must clearly specify **what blocks a release or requires authorized sign-off**, e.g.:

1. Identifiable release commit/artifact, proposer, and approver.
2. Mandatory security requirements for the release scope are verified with suitable evidence.
3. Findings/risks exceeding thresholds or unresolved undergo policy-defined decisions; violations of mandatory non-waivable rules cannot be bypassed arbitrarily.
4. Deployment enforces segregation of duties, rollback/containment plans, and accountable responders.
5. Special decisions, remaining limitations, and post-release actions are recorded.

**"Green pipeline" is a signal, not an absolute guarantee.** If the pipeline misses a new export API or runs against configs diverging from production, document that gap rather than claiming all objectives passed.

### 5.7. Post-Release: Operations, Maintenance, and Decommissioning

- Monitor critical controls (privileged access, config drift, dependency CVEs, test failure rates, audit logs, backups/restores, security alerts) per risk and capacity.
- Maintain vulnerability reporting channels and coordinated incident response including on-call/escalation paths.
- Emergency hotfixes still require logging, authorized approval, and post-emergency regression checks/reviews.
- Re-evaluate threat models and risk registers when architectures, vendors, data, interfaces, or business milestones shift.
- At decommissioning, plan disposition of data, keys, backups, access rights, logs, and surviving dependencies per retention policy.

This closes the feedback loop: **operational and audit data** must update requirements, controls, tests, and policies when initial assumptions fail.

## 6. Sample Policy – Risk – Evidence Matrix

Suppose a multi-tenant HR SaaS stores employee records, payroll, and file exports. The matrix shows how policy must **translate into testable criteria**:

| Policy ID | Development Obligation | Risk / Objective | Enforcing Control | Assurance Evidence | Accountable Party |
| --- | --- | --- | --- | --- | --- |
| **SDP-01** | Update threat model for new sensitive data flows. | Missed exposure path; confidentiality. | Data-flow & trust-boundary review. | Versioned threat model, risk IDs, review decision. | Product / risk owner. |
| **SDP-02** | Enforce server-side tenant & object authorization. | BOLA/IDOR; confidentiality & integrity. | API/service/data-tier authorization. | Build-linked negative tests across detail/list/export/download. | Engineering lead (impl); QA (tests). |
| **SDP-03** | Guard payout-account edits with roles & approvals. | Fraud; integrity. | Role, state, segregation-of-duties, audit checks. | Unauthorized/step-skip tests, audit event reconciliation. | Payment-flow product/risk owner. |
| **SDP-04** | Exclude secrets from source, artifacts, or logs. | Credential leak; confidentiality & blast radius. | Secret scanning, secrets manager, redaction, least privilege. | Commit scans and synthetic-data log tests. | Control owner & security verifier. |
| **SDP-05** | Vet new dependencies & triage findings by risk. | Vulnerable components, supply-chain compromise. | Dependency inventory, scans, source reviews, patching. | Matching manifest/SBOM, finding triage, fix verification. | Engineering / supply-chain owner. |
| **SDP-06** | Test recovery after major backup changes. | Unrecoverable data; availability. | Backups, restore drills, permission/key reviews. | Restore drill measuring RTO/RPO against approved targets. | Operations & service owner. |
| **SDP-07** | Block releases bypassing approved control gates. | Unaddressed risk or missing evidence. | Release gate, exception hierarchy, decision records. | Gate reports, finding lists, approvals, and conditions. | Release authority / risk owner. |

**Do not collapse approval authorities:** control implementer, test verifier, and risk acceptor can be separate roles. Adapt this illustrative matrix to your organization's approved RACI and delegations.

### 6.1. Audit Traceability Chain

```mermaid
flowchart TD
    P["SDP-02: backend authorization policy"] --> R["R-01: cross-tenant data exposure"]
    R --> Q["REQ-AUTH-01: tenant/object access requirement"]
    Q --> C["CTRL-AUTH-01: API/service authorization"]
    C --> T["TEST-AUTH-01: wrong tenant, missing role, export tests"]
    T --> E["EVIDENCE: build, environment, test outcomes"]
    E --> D{"Criteria met?"}
    D -->|"Yes"| A["Update assurance and authorized release decision"]
    D -->|"No"| F["Finding: contain exposure, fix, and retest"]
    F --> T
```

Without tracing **policy to evidence and decision**, an organization cannot prove issuing policies produced real security outcomes.

## 7. Turning Policy into Automatable Control Gates

### 7.1. What Can Be Checked Automatically?

Some conditions suit automation or *policy-as-code*:

- Pull requests into protected branches require rule-compliant reviews.
- Builds run unit/integration/security tests relevant to the change.
- Secret/dependency/static scans execute across defined scope and store results.
- Artifacts carry traceable identifiers and build provenance.
- Gates block or escalate releases lacking required evidence or carrying over-threshold findings.
- CI permissions and artifact registry settings are checked against configuration baselines.

Automation cuts repetitive errors, yet **never replaces analyzing business logic, data impact, exploitability, and risk-acceptance authority**.

### 7.2. Conceptual Release Gate Pseudocode

The following is **pseudocode illustrating policy**, not runnable CI config:

```text
function evaluateRelease(release):
    require release.artifactId and release.commitId
    require release.changeOwner and release.releaseApprover
    require allMandatoryControlsHaveEvidence(release.scope)
    require securityTestsPassedFor(release.artifactId, release.scope)

    findings = openFindingsInScope(release.scope)
    for finding in findings:
        if violatesNonWaivableObligation(finding):
            return BLOCK_AND_ESCALATE
        if exceedsApprovedRiskThreshold(finding):
            if not hasValidRiskDecision(finding, release, correctAuthority=true):
                return BLOCK_AND_ESCALATE

    require deploymentPlanAndRollbackAvailable(release)
    return ELIGIBLE_FOR_AUTHORIZED_RELEASE_DECISION
```

Meaning: the pipeline verifies machine-checkable conditions and reports **eligibility for an authorized human decision**, not necessarily blind auto-release. Severe findings may still demand extra action; **passing automated tests** differs from a **release decision**.

### 7.3. Avoid Gaming Metrics via Misconfigured Gates

A pipeline stays green if tests are skipped, scan failures are ignored, or blockers are downgraded to "warning." Verify:

1. Does the gate cover the **right repo, branch, artifact, and environment**?
2. Do mandatory tests **actually run**, and do failures trip the gate properly?
3. Can rules be edited, checks disabled, or approvals altered without an audit trail?
4. Do security scans cover the full target scope rather than easy-to-scan directories only?
5. Are outputs retained well enough for QA, risk owners, and auditors to reconstruct decisions?

## 8. Practice Example: Policy for a Payroll Export Change

**Hypothetical context:** a multi-tenant HR SaaS is releasing "CSV Payroll Export." Previously HR viewed single records via a detail API. The new export gathers thousands of rows, writes a file to object storage, and returns a download link.

### 8.1. Identifying Applicable Policy Requirements

| Phase | Mandatory Requirements to Apply | Illustrative Evidence |
| --- | --- | --- |
| **Intake** | Classify payroll data; define authorized exporters and sharing limits. | Data classification, business requirements, owner. |
| **Design** | Analyze trust boundaries across API, export job, object storage, and download links. | Updated threat model, risk register with cross-tenant export scenario. |
| **Implementation** | Enforce backend tenant/role checks, field allowlists, file protection, link TTLs. | Control design, PR reviews, per-environment storage configs. |
| **Testing** | Test wrong tenant, wrong role, ID tampering, expired links, and log hygiene. | Positive/negative test reports with build, environment, and outcomes. |
| **Release** | Resolve or escalate findings; log decision with residual risk. | Release gate report, decision record, assigned actions. |
| **Operations** | Monitor export accesses, object-storage permissions, drift, and new endpoints. | Role-attributed logs, config checks, reassessment schedule. |

### 8.2. Failed Test Scenario

Suppose QA uses a tenant A token to request tenant B's export and receives the CSV. This is an **observed finding**, not merely a theoretical threat. If real customer data could have been exposed, evaluate incident indicators and trigger incident response.

Per policy:

1. **QA** logs reproduction evidence with synthetic data, endpoint, build, and redacted response.
2. **Security/assessor** links the finding to data-leak risk and authorization requirements, identifying related export/list/download paths.
3. **Product/risk owner** and engineering assess impact and contain exposure; escalate if beyond authority.
4. **Engineering** fixes object- and tenant-level checks—not merely hiding an "Export" button in UI.
5. **QA** retests within agreed scope; evidence explicitly names version and environment.
6. **Release authority** inspects test outputs, untested paths, residual risk, and exception terms—never letting code authors self-approve past policy.

**Key distinction:** merging a fix proves only **code changed**. Concluding the control works requires appropriate tests and evaluation evidence. Never lower current risk ratings merely because a task moved to "Done."

### 8.3. Traceable Compliance Record

| Field | Illustrative Value |
| --- | --- |
| Release | `HR-EXPORT-2026-11`, commit/build stored in CI. |
| Policy | `SDP-01` (threat model), `SDP-02` (authorization), `SDP-07` (release gate). |
| Risk | `R-HR-EXPORT-01`: cross-tenant payroll exposure. |
| Requirement | `REQ-AUTH-EXPORT-01`: wrong-tenant or unauthorized users are denied. |
| Control | Backend tenant/object checks; storage serves strictly scoped files. |
| Test | `TEST-EXPORT-NEG-01`: token A cannot download file B; tested across roles/paths. |
| Evidence | Report ID, build, timestamp, environment, expected/actual, reviewer. |
| Finding / action | `F-EXPORT-01` and `ACT-EXPORT-01`: fix and retest. |
| Decision | Block/restrict release until criteria pass or an authorized treatment decision exists. |
| Follow-up | Re-evaluate on new endpoints, storage policy edits, or findings/incidents. |

Never embed live production download URLs, tokens, or real payroll data in records; use evidence IDs and access-controlled repositories.

## 9. Customizable Secure Development Policy Template

The YAML below is a **pedagogical template** outlining recommended policy fields. It is neither a mandatory format nor executable automation; organizations must review and approve content before adoption.

```yaml
policy_id: "POL-SEC-DEV-001"
title: "Secure Software Development Policy"
version: "1.0"
owner_role: "Security governance lead"
approver_role: "Authorized executive"
effective_date: "Per approval decision"
review_cycle: "Per governance schedule and change triggers"
scope:
  services: ["Internal apps", "APIs", "Customer-facing systems"]
  stages: ["requirements", "design", "development", "test", "release", "operations"]
  third_party_development: "Applies per appropriate contractual obligations"
principles:
  - "security-by-design"
  - "least-privilege"
  - "evidence-based-assurance"
mandatory_requirements:
  - id: "SDP-01"
    rule: "Update threat model on material changes"
    evidence: ["threat_model_ref", "risk_register_ref", "review_decision"]
  - id: "SDP-02"
    rule: "Enforce server-side authorization on sensitive resources"
    evidence: ["requirement_ref", "negative_test_report", "build_id"]
  - id: "SDP-04"
    rule: "Keep production secrets out of source, artifacts, and logs"
    evidence: ["secret_scan_result", "log_review_ref"]
  - id: "SDP-07"
    rule: "Record release decisions grounded in evidence and risk status"
    evidence: ["release_gate_result", "approval_record"]
exceptions:
  request_requirements:
    - "Business justification and applicable scope"
    - "Risk, exposure mitigations, and evidence"
    - "Authorized approver, expiration, and revocation triggers"
  non_waivable: "Mandatory applicable obligations cannot be waived"
governance:
  measures: ["coverage", "overdue_findings", "evidence_validity"]
  change_triggers: ["incident", "audit_finding", "major_architecture_change"]
```

**Tailor before real use:** define "material change," per-product boundaries, linked technical standards, remediation SLAs, and approval tiers. Never treat illustrative dates/IDs as enterprise mandates.

## 10. Roles, Responsibilities, and Approval Mechanisms

The matrix below illustrates **RACI**: R = Responsible, A = Accountable ultimately, C = Consulted, I = Informed. `A/R` means one role is both accountable and executes directly. Each row assigns one `A` for clear decision ownership; align with your organization's actual hierarchy.

| Activity | Leadership (LD) | Product / Risk Owner (PO) | Security / GRC (SEC) | Engineering (ENG) | QA | Operations (OPS) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Approve policy and applicability scope | **A** | C | **R** | C | C | C |
| Classify data, assess impact, define requirements | I | **A** | **R** | R | C | C |
| Threat modeling and security control selection | I | **A** | **R** | R | C | C |
| Implement controls, review code and configs | I | I | C | **A/R** | C | R |
| Design/run security tests and retests | I | I | C | R | **A/R** | C |
| Reconcile evidence and compliance posture | I | C | **A** | R | **R** | R |
| Approve release within delegated authority | I | **A** | C | **R** | C | C |
| Decide exceptions/risks exceeding product authority | **A** | **R** | **R** | C | C | C |
| Operate monitoring and routine response | I | I | C | R | I | **A/R** |
| Review policy effectiveness and propose updates | **A** | C | **R** | C | C | C |

**Engineering is `A` for implementation, not automatically `A` for risk acceptance.** QA verifies behavior within test scope yet does not decide on behalf of the risk owner. SEC may hold challenge or escalation rights per policy—state this explicitly rather than inferring it from a `C` cell.

### 10.1. Conflicts of Interest and Independence

Especially for critical changes, prevent one person from writing code, skipping tests, and signing risk acceptance without independent review. In small teams with overlapping hats, add **secondary reviews, separate approvals, or reproducible tests** and document those compensating safeguards.

### 10.2. Supplier Responsibilities

Outsourced teams may hold `R` for coding and testing under contract. The organization still owns requirements, receives evidence, evaluates risk, and approves integration/release in its systems. Never substitute an internal RACI for contractual obligations or third-party assurance.

## 11. Managing Exceptions and Policy Deviations

Legacy systems or emergencies cannot always meet every rule on time. Policy may allow **controlled exceptions** within authorized limits:

1. **Log exception request:** policy ID, clause, system, version, asset, scope, and factual justification.
2. **Assess risk:** scenario, impact, likelihood, existing controls, and evidence reliability.
3. **Propose compensating controls:** restrict features, tighten permissions, boost monitoring, block public access, add workarounds and tests.
4. **Enforce approval hierarchy:** risk owner or authorized level reviews; escalate if above threshold—never self-approve.
5. **Set conditions and expiration:** accountable owner, fix deadline, validity bounds, revocation criteria, and reassessment triggers.
6. **Track and verify closure:** require retest/evidence and formal closure—never silently auto-renew.

**Not every requirement can be waived.** Where laws, contracts, or parent policies forbid exceptions, valid options are **holding release, disabling the feature, or changing the solution**—never signing a waiver.

### 11.1. Distinguishing Waiver vs. Risk Acceptance

- **Waiver / exception:** permits omitting a specific policy requirement within approved scope and duration.
- **Risk acceptance:** authorized decision to retain a scenario's residual risk.

These records relate yet differ. Every exception requires risk assessment, yet signing an exception does not blindly accept every system risk. Conversely, accepting risk never legalizes violating non-waivable obligations.

## 12. Measuring Policy Compliance and Effectiveness

Metrics must pair **process adherence** with **control effectiveness**. Define numerators, denominators, scope, and sources to prevent vanity numbers.

| Illustrative Metric | Calculation / Observation | Pitfalls to Avoid |
| --- | --- | --- |
| **Threat-model coverage on material changes** | In-scope changes with approved reviews / total material changes in period. | Shrinking denominator by omitting new API changes. |
| **Authorization test coverage on sensitive APIs** | In-scope sensitive APIs with passing negative tests / total inventoried sensitive APIs. | High % achieved by leaving risky export APIs out of inventory. |
| **Controls with valid, current evidence** | Mandatory requirements with build/env-matched evidence / total requirements needing verification. | Treating design docs as operational proof. |
| **Overdue critical findings** | Open findings past approved SLA / total open critical findings. | Closing tickets pre-retest to flatter ratios. |
| **Expiring / overdue exceptions** | Exceptions lacking renewal decisions within monitoring window. | Renewing without reassessing risk and obligations. |
| **Releases with evidence-backed decisions** | In-scope releases with gate report + valid approval/exception / total in-scope releases. | Green pipeline despite disabled mandatory tests. |
| **Post-fix regressions** | Findings recurring with the same root cause in subsequent releases. | Confusing better detection with higher true risk. |

**Example:** "47/50 sensitive APIs have tests = 94%." If the three untested APIs export full customer datasets, 94% conveys nothing about residual risk. Reporting must highlight **untested paths, impact, and priority actions**.

### 12.1. Fact-Based Policy Review

Inputs for updating policy include:

- Testing, audit, pentest, code-review results, and recurring findings.
- Incidents, near-misses, and response/recovery lessons.
- Current risk posture and shifts in data, architecture, access, and vendors.
- Evidence quality and cases stalled by ambiguous criteria.
- Feedback from engineering, operations, QA, and business owners.
- Applicable legal/contractual shifts or governance priority changes.

Reviews produce decisions to **retain, adjust, add, or retire** rules; record rationale, approver, effective date, communication plan, training, and updates to linked standards/procedures.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing only "security is top priority." | Impossible to judge pass vs. fail. | Use clauses with clear targets, scope, conditions, and evidence. |
| Checking security only at project end. | Late threat discovery; costly architecture fixes. | Place gates at requirements, design, coding, test, release, and ops. |
| Running one scan tool and claiming full compliance. | Misses business logic, authorization, configs, availability. | Combine tests, reviews, and drills matched to risk types. |
| Mixing policy and tool-level instructions. | Policy churns constantly with tooling, hindering enforcement. | Separate stable mandatory rules from updatable standards/procedures. |
| Permitting unlogged CI bypasses. | Breaks auditability and elevates risk. | Protect gates, audit logs, and time-bound authorized exceptions. |
| Equating "PR approved" with secure code. | Unclear what reviewers checked or whether tests passed. | Scope reviews to risk, gather requirement evidence, add independent checks where needed. |
| Embedding real secrets in reports or fixtures. | Evidence itself becomes a leak vector. | Use synthetic data, redact payloads, restrict evidence store access. |
| Closing findings upon PR merge. | Flaws may persist at runtime or in sibling paths. | Retest, verify live deployments, reassess risk. |
| Open-ended or ownerless exceptions. | Temporary waivers become permanent; accountability vanishes. | Bound scope, duration, compensating controls, and revocation triggers. |
| Ignoring dependency/cloud updates as security changes. | Old controls break; new exposure paths emerge. | Reassess on events and inspect live configurations. |
| Reporting "100% compliant" without denominators. | Hides uninventoried systems. | Lock scope, disclose gaps, sources, and limitations. |

## 14. Practice Exercise: Building a Secure Development Policy for a New Service

**Context:** A company is building a multi-tenant payment and transaction platform. It exposes APIs to create transactions, edit beneficiary accounts, ingest partner webhooks, emit central logs, and run databases/backups. Engineering wants daily releases. An external vendor builds the webhook module.

In staging, QA finds an endpoint letting under-privileged users edit payout accounts. Scanners flag a dependency CVE, though reachability is unknown. No restore drill has been run.

**Tasks:**

1. **Draft a policy outline:** purpose, scope, target audience, owner, approver, effective date, review schedule, definitions of "must/should/may."
2. **Select Secure SDLC requirements:** write at least eight concrete clauses spanning requirements, threat modeling, design, code review, dependencies/secrets, tests, release, and ops—each with an ID and verification method.
3. **Build a traceability matrix:** link the three risks (account edit, dependency, restore) to requirements, controls, tests/audits, evidence, and owners.
4. **Design the release gate:** specify release blockers, exception approval criteria, non-waivable cases, and who decides when QA fails.
5. **Govern the vendor:** specify evidence required for code review, webhook secret handling, deployment privileges, and testing; assign internal acceptance accountability.
6. **Simulate an exception:** the product owner asks to ship while authorization tests fail. Draft a decision covering risk assessment, exposure limits, authority, expiration, and terms; explain when the feature must be halted.
7. **Report policy effectiveness:** define at least five metrics with numerator, denominator, source, and how to catch false "pass" rates from missing tests or scope.
8. **Improvement workflow:** suppose an incident reveals the webhook API accepted forged requests; describe how to revise policy/standards, add tests, update gates, and prove controls work.

**Evaluation criteria:** someone outside the dev team can tell which rules apply, who holds authority, pass/fail criteria, which version evidence covers, and how failures are handled. Exclude real tokens, production data, or unnecessary harmful exploit instructions from training records.

## 15. Self-Check Questions

**1. Must a secure development policy mandate a specific SAST tool?**  
Not necessarily. Policy should state mandatory objectives, scope, owners, and evidence; standards or procedures can name tools and configs so tooling can evolve without rewriting policy.

**2. Does a green pipeline mean all security objectives are met?**  
No. Pipelines reflect only checks configured and executed in that scope. Verify risk coverage, actual test execution, evidence trustworthiness, and unassessed areas.

**3. Who decides pre-release risk acceptance?**  
The risk owner or authorized role per policy and thresholds; coders or testers do not automatically hold authority to accept every risk.

**4. Why cover libraries, images, and CI pipelines?**  
Software can be compromised through dependencies, artifacts, secrets, and build/deploy permissions even if business code passed review.

**5. Can an approved exception last indefinitely?**  
No. Exceptions require scope, conditions, authorized approval, expiration, and reassessment triggers; some mandatory obligations forbid exceptions entirely.

**6. After fixing an authorization bug, can the finding close immediately upon PR merge?**  
Not by default. Retest in the target scope and deployment, verify against requirements, and update residual risk.

**7. How do we prove policy is effective rather than merely "published"?**  
Measure compliance with valid denominators/scope, link policy IDs to requirements, controls, and build-tied evidence, analyze findings/incidents, verify fixes, and revise ineffective rules.

## 16. Summary

A **secure development policy** establishes verifiable security obligations across the entire software lifecycle. It cleanly separates mandatory principles from technical standards and procedures; assigns accountable roles; protects source code, dependencies, secrets, CI/CD, data, and configs; and defines test/release gates alongside properly authorized exception handling.

In **SECURITY_SECURITY_ASSURANCE**, policy value lies not in page count or signatures, but in the chain **policy → risk → requirement → security control → test/audit → evidence → finding → remediation/retest → decision and reassessment**. Only when each link has an owner, clear criteria, and traceable records can an organization justify claiming its security objectives are continuously executed, verified, and improved across development and operations.
