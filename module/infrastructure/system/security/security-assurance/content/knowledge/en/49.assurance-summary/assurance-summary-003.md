# Control Checklist: Evidence-Based Security Assurance Verification Summary

## 1. Why Do We Need a Control Checklist?

**A control checklist** is a structured list of questions and verification criteria that helps learners, engineering teams, Security Assurance, risk owners, and auditors **systematically inspect required security controls, their actual state, and the evidence supporting conclusions**. In the **Security Assurance Summary** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the checklist serves as a synthesis tool after studying risks, security requirements, architecture, controls, testing, auditing, remediation, and continuous operations.

The module's goal is **building an evidence-based approach to evaluating whether a system meets security objectives**, from risk analysis, requirements, and security controls to testing, auditing, and remediating findings. Therefore, the checklist does not merely ask **"is the control deployed?"** but continues to ask:

- Which **objective** does the control protect, against which threat scenario and business impact?
- Does the control **apply** to the asset, data flow, identity, environment, and period under assessment?
- What is the **expected behavior** criterion, and has suitable testing been performed?
- Do **observed behavior and evidence sources** match the right target, version, and conditions?
- Are there **FAIL, INCOMPLETE, UNTESTED, stale evidence**, or active exceptions that must be disclosed?
- Is the conclusion bounded **to the right scope**, and if unmet, who fixes it and when is it retested?

Example:

> "MFA enabled: Yes" is a configuration fact. "Every applicable privileged access path in the approved matrix enforces appropriate authentication, negative tests have PASS evidence across tested paths, and all bypass paths are recorded and handled" moves closer to a **verifiable assurance claim**.

**A checklist is not a certification that a system is 100% secure**. A `[x]` checkmark is only meaningful if the question is clear, the checker has proper authority, evidence is sufficiently trustworthy, and scope is transparently stated.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Organize a checklist along **objective → risk → requirement → control → test → evidence → decision**.
2. Write criteria checking control **design, implementation, operation, and effectiveness** rather than vague checkboxes.
3. Determine applicable population, scope, ownership, test method, evidence freshness, and outcomes.
4. Use **PASS, FAIL, INCOMPLETE, UNTESTED, N/A** alongside separate risk treatment states.
5. Review control groups covering governance, IAM, data/crypto/privacy, architecture/cloud, secure development, testing, logging, detection, vulnerability, incident, DR, release, and third parties.
6. Build an **auditable checklist**, avoiding conflating "has documentation/ran a tool" with "met the objective."
7. Design risk-based prioritization, control test sampling, and escalation.
8. Record findings, exceptions, evidence limitations, and remediation with verified retests.
9. Create reusable **worksheets, evidence manifests, control registers, and summary decision records**.
10. Practice the checklist on a Java/cloud platform and draw conclusions without exceeding the data.

### 1.2. Scope, Caveats, and Usage

The IDs, policies, deadlines, and numeric values in this lesson are **illustrative data only**. Checklists must be tailored to business context, asset inventory, security requirements, risk appetite, contracts, and applicable legal obligations. Non-applicable items must have **reviewed rationale**, never silently dropped from the denominator to polish reports.

A checklist in this lesson operates at three levels:

- **Design review**: does the control fit the risk scenario and have clear check criteria?
- **Assessment/test**: verify implementation and operating behavior over a specific scope/time.
- **Periodic assurance**: re-verify effectiveness, drift, data quality, exceptions, and remediation upon changes.

Do not conflate these three levels. A design checklist PASS is not evidence that the control operates in production.

## 2. Distinguishing Security Control, Checklist Item, and Assurance Evidence

Foundational concepts:

| Concept | Meaning | Example |
|---|---|---|
| **Security objective** | Security property to ensure | No order data leakage between two tenants |
| **Risk/threat scenario** | Harmful scenario, conditions, impact | Tenant A user uses order ID to view tenant B data |
| **Security requirement** | Condition the system must satisfy | Server-side object-level authorization on all applicable routes |
| **Security control** | Mechanism/process deployed to satisfy requirement | Authorization middleware + resource ownership check |
| **Checklist item** | Question with clear criterion to evaluate control | Do negative cross-tenant access tests PASS? |
| **Test case/execution** | Method and single check on a specific target | `TC-AUTHZ-021` on image digest D in staging |
| **Evidence** | Raw/derived records supporting actual outcome | Test output, redacted request/response, policy, log, trace |
| **Finding/deviation** | Deviation from applicable criterion | Test receives tenant B data instead of being denied |
| **Risk treatment/exception** | Conditional decision to handle/permit deviation | Approved exception with scope/version/expiry |
| **Assurance conclusion** | Scoped judgment based on results and limitations | 18/20 required authz cases PASS; two FAILs need handling |

One `Security Policy` can contain many requirements; one requirement can be implemented by many controls; one control can require many test cases; one finding can be detected by many tests. **Do not force everything into a single checkbox.**

### 2.1. Preventive, Detective, Corrective, and Recovery Controls

| Control type | Goal | Suitable check |
|---|---|---|
| **Preventive** | Prevent unauthorized actions | Negative authorization/traffic test, secure config |
| **Detective** | Identify critical behaviors/deviations | Source-to-alert canary, event completeness, routing |
| **Corrective** | Fix or isolate deviations after detection | Remediation runbook, effective state retest |
| **Recovery** | Restore functions, data, and controls | Restore/DR drill against business-ready RTO/RPO |
| **Administrative/governance** | Ensure authority, process, and accountability | Decision record sampling, SoD/expiry tests |

A checklist must examine **control intent**, avoiding one test method for every group. An issued policy cannot replace testing real permissions, just as a PASS backup job cannot replace a recovery drill.

### 2.2. Weak Questions vs Testable Questions

| Weak checkbox | Better checklist item |
|---|---|
| "Is IAM present?" | "Do effective privileged grants in the reconciled population match the least-privilege baseline, with valid negative tests and active reviews?" |
| "Is encryption present?" | "Do data-at-rest encryption/KMS key policies apply to the right data scope and backups; is unauthorized key/data access denied per tests?" |
| "Are logs present?" | "Do required privileged/data events contain actor/resource/outcome and travel from source to centralized store with appropriate retention?" |
| "Scanned for vulnerabilities?" | "Do applicable assets have valid scans on the exact version, required coverage, and freshness; do findings exceeding tolerance have verified fixes or treatments?" |
| "Is DR present?" | "Do approved business recovery scenarios have restore/failover tests meeting RTO/RPO/MBCO and data integrity?" |
| "Was release approved?" | "Does the deployed artifact match the tested/approved digest, do critical tests pass, and are missing results handled per gate?" |

## 3. Checklist Flow from Risk to Conclusion

```mermaid
flowchart TD
    A["Business process / assets / data"] --> B["Security objective and risk scenario"]
    B --> C["Applicable requirement and control"]
    C --> D["Control owner and acceptance criteria"]
    D --> E["Checklist item / test design"]
    E --> F["Scope, evidence and observed behavior"]
    F --> G{"Valid evidence and applicable test?"}
    G -->|No| H["INCOMPLETE / UNTESTED / more evidence"]
    G -->|Yes| I{"Criterion met?"}
    I -->|Yes| J["PASS in tested scope"]
    I -->|No| K["FAIL / finding"]
    K --> L["Risk treatment and remediation"]
    H --> M["Assurance limitation and owner action"]
    J --> N["Scoped assurance report"]
    L --> O["Verified retest"]
    O --> N
    M --> N
    N --> P["Change-triggered reassessment"]
```

Key point: **an approved exception does not turn a FAIL test into PASS**, and an `INCOMPLETE` test cannot be marked `PASS` merely because no flaw was found yet. Structural errors, missing evidence, or lacking test permissions must be disclosed.

### 3.1. A Control Checklist Covers Both Design and Effectiveness

A control can be evaluated across these dimensions:

1. **Risk fit:** does the control address the right attack path/failure mode?
2. **Implementation:** is the control configured properly on applicable assets?
3. **Operating effectiveness:** does actual behavior meet expected behavior in the tested scope/time?
4. **Coverage:** how many required units were validly checked?
5. **Reliability over time:** does it operate across the period or only at one snapshot?
6. **Observability:** are there logs/tests proving operation?
7. **Ownership and governance:** who reviews, fixes, accepts risk, and retests?
8. **Interactions:** can another control bypass or mask failure of this control?

## 4. Mandatory Metadata for Each Checklist Item

A reusable checklist needs **enough context for another reviewer to re-verify** without asking "why was this checked?"

| Attribute | Question to answer |
|---|---|
| `item_id` and `version` | Which check condition, which revision? |
| `objective_id` / `risk_scenario_id` | Why does the control matter? |
| `requirement_id` / `control_id` | Which applicable criterion and source? |
| `asset/business scope` | Which service, environment, account, region, tenant, data class, and identities? |
| `applicability` | Which objects must be checked; is N/A rationale reviewed? |
| `criticality` | What business impact and priority level? |
| `owner/reviewer` | Who operates, who verifies, who owns risk? |
| `expected/test_method` | What is passing behavior, how tested, are positive/negative controls present? |
| `evidence_source` | Raw reference, tool, query, config, run ID, timestamps? |
| `observed/outcome` | Actual result, PASS/FAIL/INCOMPLETE/UNTESTED/N/A? |
| `freshness/period` | Does the test remain valid after artifact/config/threat changes? |
| `finding/treatment` | Deviation, severity, exception scope/expiry, or remediation? |
| `decision/follow-up` | Reviewer conclusion, deadline, retest, and acceptance? |

### 4.1. Stable Item ID; Separate Test Run IDs

```text
CHECK-AUTHZ-001 v3  -- checklist criterion
    ├── TC-AUTHZ-021 v4       -- test definition
    ├── RUN-2026-EXAMPLE-11  -- execution on digest D1: FAIL
    ├── FIND-EXAMPLE-217     -- issue record and remediation
    └── RUN-2026-EXAMPLE-12  -- execution on digest D2: PASS
```

Do not overwrite D1's FAIL with D2's PASS, because **historical trail and artifact differences** are part of assurance. The checklist item stays stable while run records carry versions and timestamps.

### 4.2. Never Put Secrets or PII into the Checklist

Checklists can record account IDs, role types, policy revisions, test fixtures, and restricted evidence references, but **must not store access tokens, passwords, private keys, or raw customer records** in YAML or widely shared screenshots. Evidence stores require access control, redaction, and retention.

## 5. Preflight Checklist: Scope, Requirement Sources, and Asset Inventory

Before checking controls, define **the exact system and applicable requirements**. A passing test on one asset does not represent all of production.

### 5.1. Scoping Checklist

- [ ] Identify business service, security objectives, critical business processes, and stakeholders.
- [ ] Build inventory/reconciliation of environments, accounts, regions, workloads, endpoints, APIs, and external dependencies.
- [ ] Classify data (public/internal/confidential/PII or organizational schema) and identify critical data flows.
- [ ] Identify human identities, workload identities, privileged/access paths, and emergency accounts.
- [ ] Document threat scenarios, trust boundaries, blast radius, and business impact.
- [ ] Link controls to **applicable** policies, security standards, compliance/contract obligations by revision.
- [ ] Maintain a catalog of **applicable control–asset/control–process units**; know who approves N/A exclusions.
- [ ] Define assessment period, cutoff, test environment, artifact/version, and out-of-scope boundaries.
- [ ] Identify assessor/reviewer with independence commensurate with risk, authorized risk owner, and escalation channel.
- [ ] Have a plan to handle missing asset inventory, tool errors, and stale evidence.

**Never equate "how many assets the scanner saw" with the entire asset population.** Reconcile against relatively independent inventories, including ephemeral resources and newly created cloud accounts.

### 5.2. Applicability Differs from PASS

| Case | Decision |
|---|---|
| Control genuinely does not apply to an isolated synthetic lab | `N/A` if rationale is reviewed |
| Production workload not yet read by scanner | `INCOMPLETE/UNTESTED`; do not drop from population |
| Control applies but lacks test or evidence | `UNTESTED/INCOMPLETE` |
| Control FAILs but risk owner temporarily accepts | `FAIL` + separate risk treatment state |
| Object validly decommissioned in a subsequent period | Update scope per lifecycle; keep history |
| Asset has no owner | Governance/inventory finding; do not default to N/A |

### 5.3. Review Scope Sign-Off Checklist

An assessment record should include:

```text
Business scope: Order Service / customer order processing
Environments: production and specified pre-production scopes
Data classes: customer data, payment references, operational metadata
Control catalogue: approved security baseline revision
Inventory snapshot: canonical asset IDs and timestamp
Required evaluation: control-asset units and relevant threat scenarios
Assessors: engineering/test, Security Assurance reviewer
Exclusions: explicitly approved N/A with rationale
Period: exact UTC start/end or point-in-time cutoff
Limitations: systems not accessible, tests not authorized, source gaps
```

The values above illustrate scope recording methodology only, not a real system record.

## 6. Checklist for Evaluating Results and Evidence Quality

A checklist system supports decisions only when **statuses carry exact semantics** and missing data cannot make results look better.

### 6.1. Technical Assurance Statuses

| Outcome | Condition | How to report |
|---|---|---|
| **PASS** | Valid test/inspection with evidence proving criterion met | Conclude only within tested scope and time |
| **FAIL** | Valid evidence proving applicable deviation | Finding, risk, owner, and remediation |
| **INCOMPLETE/INCONCLUSIVE** | Test error, missing source, insufficient observed data, wrong preconditions, or stale | Never treat as PASS; fix data/test gap |
| **UNTESTED/NOT_RUN** | Required item has no execution in period | Insufficient assurance; add to test backlog |
| **N/A** | Not applicable per reviewed criterion/scope | Exclude from applicable denominator only with rationale |

Additional statuses such as `ERROR`, `SKIPPED`, `STALE`, `PARTIAL` must be **explicitly mapped**, never coerced to `PASS`. An approved exception can exist **in parallel** with `FAIL`. Example:

```yaml
control_outcome: FAIL
evidence_health: VALID
risk_treatment: APPROVED_EXCEPTION_WITH_CONDITIONS
remediation_state: IN_PROGRESS
exception_expiry_utc: "2026-12-15T10:00:00Z"
assurance_conclusion: NOT_MET_FOR_DECLARED_SCOPE
```

This is an illustrative record; it is not an actual approval.

### 6.2. Result Quality Checklist

- [ ] Expected criterion is defined **before or per approved test procedure**, not altered after seeing observed results.
- [ ] Does the test match the exact asset, environment, identity, resource, config revision, and immutable artifact digest?
- [ ] Are preconditions valid, e.g., did the canary object actually exist before the negative authorization test?
- [ ] Does the test method measure **the exact control** rather than an ambiguous proxy?
- [ ] Are required units reconciled against test cases/observations, including units lacking results?
- [ ] Does raw evidence exist with run/source IDs, timestamps, tool/rule revisions, and collector identity?
- [ ] Are tool errors, parser gaps, missing log categories, and skipped cases clearly flagged?
- [ ] Do tests and evidence remain valid after relevant changes?
- [ ] Do FAIL/INCOMPLETE results have an owner and handling path?
- [ ] Can another reviewer trace from the assurance claim back to authorized raw evidence?

### 6.3. Reading Ratios Properly

Suppose 50 required control–asset units have:

| Outcome | Number of units |
|---|---:|
| PASS | 31 |
| FAIL | 7 |
| INCOMPLETE | 5 |
| UNTESTED | 7 |
| **Total required** | **50** |

\[
\text{Conclusive coverage}=\frac{31+7}{50}\times100\%=76\%.
\]

\[
\text{Verified PASS coverage}=\frac{31}{50}\times100\%=62\%.
\]

\[
\text{PASS among conclusive}=\frac{31}{31+7}\times100\%\approx81.58\%.
\]

**81.58% PASS among conclusive tests does not mean all controls are 81.58% effective.** 12 units still lack conclusions and 7 FAIL. When the applicable denominator is unknown or zero, never auto-report 100%: return `UNKNOWN` or `N/A` per reviewed rule.

### 6.4. Do Not Equate "Checked" with "Passed"

- A scan job `SUCCESS` may have missed 15 production assets.
- SAST finding nothing does not prove all authorization business logic is correct.
- CI test `PASS` for image D1 does not apply directly to D2.
- Backup job `COMPLETED` does not guarantee RTO/RPO.
- Risk owner `ACCEPTED` does not turn a noncompliant control into compliant.

## 7. Checklist for Risk-Based Prioritization and Sampling

No program can test every combination of identity, asset, threat, and configuration at every moment. **Risk-based selection** helps focus effort, provided **scope and extrapolation limits** are disclosed.

### 7.1. Prioritizing Control Units

| Factor | High-priority example |
|---|---|
| Business criticality | Payment, identity, order processing, Tier-1 availability |
| Data sensitivity | PII, secrets, encryption keys, credentials |
| Exposure | Internet-facing APIs, shared admin paths, partner integrations |
| Threat evidence | Relevant active exploitation, credible compromise signals |
| Change impact | Authz engine, KMS/IAM, CI deploy privileges, storage baseline |
| Dependency concentration | Shared IdP/KMS/DNS/logging/backup used by many services |
| Past failures | Repeated control FAILs, expired exceptions, recurring incidents |
| Assurance blind spots | Unowned assets, missing telemetry, stale tests, no DR exercise |

### 7.2. Sampling Design Checklist

- [ ] Population, sampling unit, and sampling purpose are defined.
- [ ] Stratified by Tier-1/Tier-2, critical data, region, and Internet exposure.
- [ ] Critical scenarios/privileged paths have mandatory tests if required by policy, never replaced by simple random sampling.
- [ ] If probability sampling is used, frame, selection method, and analytical assumptions are documented.
- [ ] If judgmental/risk-based sampling is used, conclusions explicitly state **no statistical extrapolation**.
- [ ] Unchecked units retain status and rationale rather than disappearing.
- [ ] Review failure modes that could **bypass multiple controls simultaneously**.
- [ ] Repeat/retest triggers exist after material change or incident.

### 7.3. Do Not Infer "0 Vulnerabilities" from "0 Findings"

Checking 10 routes out of 200 and finding no errors **only supports claims for those 10 routes under tested conditions**. One cannot declare the entire API completely secure. A single high-risk path FAIL can outweigh 100 low-risk PASS checks.

### 7.4. Verification Types

| Method | When useful | Limitations |
|---|---|---|
| **Automated full-scope verification** | Inventory/config checkable exhaustively via API | Tool access/rule coverage still need validation |
| **Threat-informed scenario tests** | Negative authz, attacker paths, detection scenarios | Only assures paths/scenarios attempted |
| **Random sampling** | Checking operating controls over standardized population | Requires assumptions, frame, and sample size |
| **Judgmental sampling** | Selecting Tier-1, outliers, recent changes, exceptions | Cannot compute confidence intervals like random samples |
| **Tabletop/process walkthrough** | IR/BCM decisions, SoD, escalation | Does not prove executable technical recovery |
| **Restore/failover drill** | Availability and recovery behavior | Scope, data volume, dependencies may differ from real incidents |

## 8. Governance, Security Objectives, and Risk Management Checklist

This is the orchestration layer for all technical controls. Without ownership, risk acceptance authority, or policy traceability, test outcomes are often neglected.

### 8.1. Control Governance Checklist

- [ ] Business/security objectives are defined for confidentiality, integrity, availability, accountability, and applicable obligations.
- [ ] Risk scenarios record business process, asset, threat source, attack/failure path, impact, and assumptions.
- [ ] Risk register includes owner, assessment/review date, treatment, and material changes.
- [ ] Security requirements have ID, source, revision, applicability, and testable criteria.
- [ ] Control framework/standard mappings have scope and version, without fabricating unverified control IDs.
- [ ] Each material control has an authorized control owner, evidence owner, reviewer, and risk owner.
- [ ] Design reviews examine trust boundaries, dependencies, alternative attack paths, and common-mode failures.
- [ ] Segregation of duties applies to modifying policies, approving releases, granting exceptions, and editing evidence.
- [ ] Exceptions have business justification, impact, precise scope/time, compensating controls, and exit plan.
- [ ] Risk decisions exceeding authority are escalated; internal approval does not replace legal/contractual obligations.
- [ ] Policies/requirements are reviewed after architecture changes, incidents, and regulatory applicability shifts.
- [ ] Assurance program has review cadence, scope coverage, findings backlog, and retest capacity.

### 8.2. Evidence to Look For

Versioned risk register; control/requirement catalog; threat-model diagrams; design review records; sampled approved change/risk decisions; exception inventory; audit trail; and active owner roster. These files **prove governance was designed or executed**, not on their own that technical controls are effective.

### 8.3. Testing an Approval Workflow

In sampled changes, inspect requester, reviewer, approver, effective time, scope, and permissions. Test a case with **insufficient approval** in a policy simulator to verify the change is rejected. "Having an approval form" does not prove users cannot bypass the form in production.

### 8.4. Bounded Conclusion

A control with a proper owner and signed policy that has not been practically tested only supports **governance/design assurance**, not full-period operating effectiveness.

## 9. Identity, Authentication, and Access Control Checklist

In many systems, IAM determines who can read data, alter artifacts, create service identities, or disable logging. Verify **effective access paths**, not merely whether users enrolled in MFA.

### 9.1. Implementation and Effectiveness Checklist

- [ ] Inventory exists for human/service/workload identities, privileged principals, break-glass, and external federation.
- [ ] Identity joiner/mover/leaver lifecycle has owner, approval, and effective deprovision verification.
- [ ] Authentication policies meet requirements for every **relevant access path**; do not skip legacy/recovery/API/token paths.
- [ ] Strong authentication/MFA is enforced per applicable rule, not merely counting enrolled users.
- [ ] Least privilege on effective grants, inherited permissions, service accounts, delegated roles, and cross-account trusts.
- [ ] Privileged access is granted/revoked time-bound per governance, with audit events and SoD.
- [ ] Sensitive API operations verify authorization **server-side, by resource/tenant/ownership**.
- [ ] Positive controls for authorized users PASS on actually existing objects.
- [ ] Negative controls for unauthorized actor/role/tenant PASS, with no data leakage or state change.
- [ ] Session/token handling, revocation, rotation, expiry, and leaked-credential response are tested per scope.
- [ ] Break-glass activation is monitored, post-reviewed, and confirmed revoked.
- [ ] IAM policy drift, group changes, third-party access, and dormant privileged grants are reviewed.
- [ ] Findings of excessive privileges or authorization bypass have verified remediation and retests.

### 9.2. A Valid Authorization Test

For Order API, create a synthetic order belonging to tenant B:

```text
Precondition: order B-201 exists; owner tenant B can read it.
Positive test: authorized B user → expected success and correct data.
Negative test: tenant A user → denied, no B data, no side effects.
Audit check: actor/target/result event present in central logging.
Evidence: test case ID, run ID, exact artifact digest, request trace.
```

If an unauthorized test returns 404 because the object does not exist, **authorization is not proven**. If a network gateway blocks all traffic before authz, clarify which layer the check targets.

### 9.3. Critical Deviations Requiring Escalation

Cross-tenant data access, shared permanent admin secrets, unrevoked emergency roles, service principals with rights to alter IAM audit logs or CI deploy policies. Prioritize based on **data impact, reachability, and business/risk criteria**, not merely IAM checklist item PASS counts.

## 10. Data Protection, Privacy, Encryption, and Key Management Checklist

A checkbox reading "Encrypted: Yes" does not prove confidentiality or satisfy privacy obligations. Check **data classification, flows, authorized paths, key use, retention, backups, and deletion**.

### 10.1. Data and Privacy Controls

- [ ] Sensitive data classes and data inventories/flow maps are updated.
- [ ] Collection/processing purpose, retention, sharing, and deletion requirements are defined per applicable source.
- [ ] Production data is not copied into test/logging/analytics outside permissions, purpose, and policy.
- [ ] Data minimization, masking/redaction, export, and bulk access have testable controls.
- [ ] Object/database/queue/storage access has least-privilege and negative authorization tests.
- [ ] Encryption in transit and at rest is implemented per current baseline, scope, and dependencies.
- [ ] Backups, snapshots, replication, caches, exports, and logs fall within appropriate data-protection boundaries.
- [ ] Key ownership, lifecycle, storage, access, rotation, revocation, recovery, and separation of duties have evidence.
- [ ] No hardcoded secrets or active tokens detected in source/artifacts outside handling processes.
- [ ] Audit records of data access, privileged KMS actions, and sensitive exports have sufficient sources, fields, and retention.
- [ ] Third-party/subprocessor data access, contractual obligations, and transfer boundaries are reviewed under proper authority.
- [ ] Deletion/retention requests have **effective completion validation** across applicable systems/scopes.

### 10.2. Bidirectional and Key Access Tests

A test on a canary object:

1. Authorized principal can read the object and key per policy.
2. Unauthorized principal **is denied on the same existing object**.
3. Check alternate access paths, exports, replication, or pre-signed links if applicable.
4. Trace events at source and log destination without exposing raw secrets in reports.

**Encryption does not replace authorization**: an application that can read the key yet returns data to the wrong tenant user still causes data exposure. A KMS test only proves key policy in that scope, not all privacy objectives.

### 10.3. Evidence and Conclusion

Effective policies, allowed/denied canary results, KMS operation logs, encryption metadata, rotation/restore exercises, data-flow mappings, and privacy assessment records. Never use an internal waiver to self-exempt mandatory legal/contractual obligations; escalate through authorized parties.

## 11. Secure Architecture and Threat Modeling Checklist

Security controls do not operate in isolation. A tightly configured network with an unauthenticated alternate admin path; encrypted backups whose KMS key cannot recover; logging present yet detectors not receiving events. **Threat modeling and architecture reviews** reveal intersecting gaps.

### 11.1. Architecture Checklist

- [ ] Current architecture/data-flow diagrams exist, showing trust boundaries, external/internal paths, and critical dependencies.
- [ ] Security objectives translate into requirements at each trust boundary and data classification.
- [ ] Assets, entry points, identity roles, and high-impact operations have explicit threat scenarios.
- [ ] Shared dependencies (IdP, DNS, secrets, KMS, CI/CD, logging, backup, cloud region) are analyzed for common-mode failures.
- [ ] Positive/negative authorization/segmentation tests tie to real routes, not just diagrams.
- [ ] Network trust model restricts east–west, north–south, management plane, and egress where applicable.
- [ ] Defense-in-depth does not rely on a single control without suitable fallback/monitoring.
- [ ] Security boundaries across tenants, workloads, management accounts, and environments are defined.
- [ ] Architecture changes and attack surface changes trigger reviews and control retests.
- [ ] Residual risks, assumptions, open design tradeoffs, and exception dependencies are documented.

### 11.2. Checking Alternate Paths and Interactions

With API gateway + service mesh:

1. Verify users only access permitted routes through the gateway.
2. Verify direct-to-service or alternate ingress paths are appropriately blocked.
3. Verify workload identities do not exceed privileges east–west.
4. Verify cross-tenant data access from service to DB, cache, and object storage.
5. Verify audit logs on both successful and denied paths.

**Trust diagrams can be wrong if not reconciled against effective routes and permissions.** Testing scope must be authorized and use canary/synthetic data, never probing outside permitted scope.

### 11.3. Evidence

Threat model revisions, diagrams, asset/dependency lists, security design decisions, test matrices, policy/runtime snapshots, approvals, and open risk findings. Having held a review meeting **does not mean the threat model remains valid after an architecture change**.

## 12. Cloud, Network, Platform, and Configuration Assurance Checklist

Cloud/containers bring deployment speed while easily introducing **configuration drift, IAM overprivilege, unmanaged assets, or shared-control gaps**. Checklists must compare **declared configuration against effective runtime state**.

### 12.1. Cloud Governance and Account Baseline

- [ ] In-scope cloud accounts/subscriptions/projects have owners, lifecycle, and risk tiers.
- [ ] Organization/landing-zone guardrails, IAM boundaries, and privileged access have effectiveness tests.
- [ ] Security logging, time sync, and event delivery from each required account/region are verified.
- [ ] Network segmentation, public exposure, private endpoints, routing, and egress policies are reconciled.
- [ ] Storage/database permissions, encryption/key access, backups, and secrets management follow baseline.
- [ ] Managed-service shared responsibility is defined: what does the provider cover vs customer controls?
- [ ] Cloud asset inventory covers ephemeral instances, new regions, and shadow services per audit method.
- [ ] Findings/configuration drift have owners, priority, exceptions, and verified remediation.

### 12.2. Kubernetes/Container/Platform Controls

- [ ] Workload image digests and provenance match approved/tested artifacts.
- [ ] Container images have valid vulnerability/SBOM assessments and properly scoped exemptions.
- [ ] Admission controls, namespace policies, and runtime effective security settings are reconciled.
- [ ] Service accounts, secrets, mounted tokens, and pod/workload permissions meet least privilege.
- [ ] Network policies actually block unauthorized flows in test scope; not merely existing YAML.
- [ ] Cluster API/admin access, workload isolation, and audit logs are tested against threat paths.
- [ ] Node/base image patching, runtime events, and drift are monitored.
- [ ] Cluster-state and persistent workload backup/restore align with recovery objectives.

### 12.3. IaC and Effective State

A `public_access=false` rule in Terraform does not prove production object storage was not modified directly by an operator. Require:

```text
Approved IaC source / baseline revision
  → Build/plan/policy test
  → Applied change record
  → Effective provider/resource state readback
  → Negative access or network-path validation where appropriate
  → Drift detection and remedial change
```

For network rules, use positive connections to allowed destinations and negative connections to denied canaries; test in authorized environments with stop conditions. "Rule count = 50" does not indicate effective segmentation.

### 12.4. Failures to Record

Public data buckets, overly broad IAM roles, disabled cloud audit logging, unnecessary service account tokens, unmanaged cloud accounts, missing secrets rotation, deployed image differing from approved digest, policy bypass after change. **Certain failures can be critical blockers** even when overall configuration compliance is high.

## 13. Secure SDLC, Build, and Software Supply Chain Checklist

In Java and microservices systems, release assurance depends on **source, dependencies, build environment, security tests, artifact identity, and deployment permissions**.

### 13.1. Secure Development Checklist

- [ ] Security requirements, abuse cases, and threat-driven tests attach to user stories or changes.
- [ ] Code reviews on relevant changes have independent reviewers commensurate with risk and retain evidence.
- [ ] CI/CD runners/service principals have least privilege; avoid broad default admin rights.
- [ ] Source repositories, branch protection, change approvals, and credentials/secret handling have control evidence.
- [ ] SAST, SCA, secrets, IaC/image scans run on the exact target and tool/rule versions.
- [ ] SBOM/provenance/attestation, if required, are generated, protected, and verified against trust policies.
- [ ] Security regression suite covers critical authorization, validation, session, data handling, and logging behavior.
- [ ] Build artifacts are pinned by immutable digests; promotions never silently rebuild another artifact.
- [ ] Security gates handle FAIL, ERROR, SKIPPED, NOT_RUN explicitly; never turn source outages into success.
- [ ] Critical findings have triage/risk owners, remediation, and retests per policy.
- [ ] Exceptions bypass only approved finding/control/digest/scope/time, never disabling the entire gate.
- [ ] Release manifests and deploy runtime readbacks confirm the exact approved artifact.

### 13.2. Testing a Security Gate with Negative Scenarios

| Gate test | Expected behavior |
|---|---|
| Confirmed critical finding in blocker category | Gate rejects release per policy |
| Security scanner unavailable | Do not treat as "0 findings"; handle HOLD/fail-safe |
| A required authorization test NOT_RUN | Report missing assurance; do not count PASS |
| Approved exception matching finding/digest/account/time | Bypass only allowed deviation; keep other gates active |
| Expired exception/mismatched digest | No bypass |
| Production image differs from approved digest | Gate/runtime validation alerts or blocks rollout per policy |
| Legitimate signed artifact but authorization test FAILs | Never replace critical tests with a signature |

Run in a **policy test harness/synthetic release** or authorized pipeline. A valid signature proves identity/provenance within its trust boundary; **it does not prove the code lacks vulnerabilities**.

### 13.3. Supply Chain Evidence

Source commit, build ID, runner identity, dependency lockfiles, SBOM, scan reports, image digest, signer/trust policy, gate evaluation, change approval, and target runtime digest. Retain test records on D1 even after D2 PASSes post-fix.

## 14. Security Testing Checklist: Static, Dynamic, API, and Penetration Testing

No single tool checks all **business logic, runtime authorization, dependencies, configuration, and attack chaining**. Checklists should examine **coverage by risk scenario** and confidence per test.

### 14.1. Test Planning

- [ ] Test cases link to requirement/control/threat scenario, business criticality, and expected results.
- [ ] Test plan defines assets/endpoints/roles/tenants, rules of engagement, time window, and authorized identities.
- [ ] Positive controls and negative/abuse-case tests are used where appropriate.
- [ ] Synthetic test fixtures have preconditions and cleanup; never treat a 404 from a missing object as authz PASS.
- [ ] Test environment/config/identity/version sufficiently match target, or limitations are explicit.
- [ ] Required cases have an inventory to detect skipped/not-run tests.
- [ ] Tests carry test IDs, revisions, run IDs, expected, observed, and raw evidence.
- [ ] Failures are triaged: confirmed finding, evidenced false positive, harness error, inconclusive, N/A.
- [ ] Retests run on exact artifact and scenario after fix; previous FAILs are not overwritten.
- [ ] Testers and reviewers hold proper authority without exceeding scope when probing vulnerabilities.

### 14.2. Verifying Capabilities Per Layer

| Method | Can support | Cannot replace |
|---|---|---|
| **SAST** | Source patterns and data-flow issues per rules | Comprehensive runtime authz/business logic |
| **SCA/SBOM** | Known vulnerable components and dependency inventory | Unknown vulnerabilities, exploitability of every path |
| **Secrets scan** | Exposure patterns in source/artifacts | Guarantees runtime secrets/keys are always safe |
| **IaC/image scan** | Declared configs, package issues | Actual cloud/network permissions |
| **DAST** | Reachable web/API behaviors per scope and credentials | Every API path/role, internal business logic |
| **Manual/penetration testing** | Threat-informed scenarios and chains within time box | Guarantee no flaws remain outside scope |
| **Integration/E2E tests** | Realized behavior across components | Exhaustive threat combinations |

### 14.3. Checklist for a Valid FAIL

- [ ] Expected behavior comes from an approved requirement, not an arbitrary assumption.
- [ ] Test uses exact account, artifact, and role.
- [ ] Fixture checks positive control to rule out setup errors.
- [ ] Observed deviation includes correlation IDs, logs, responses, and state checks where needed.
- [ ] Contains no real secrets or PII in uncontrolled evidence.
- [ ] Classification/risk verified before entering blocker decisions.
- [ ] Remediation and retest specify test case/version to avoid "merge PR = fixed."

### 14.4. Test Tool ERROR

Unauthenticated DAST scans, SCA parsers skipping lockfiles, SAST missing source folders, pipelines lacking permissions, or pentests lacking target access are all **scope/evidence limitations**. Never add them to PASS counts or call the system "vulnerability-free."

## 15. Vulnerability, Configuration Finding, and Remediation Checklist

A security assurance assessment is not finished when an issue ticket is created. The goal is **reducing exposure and proving the control is restored**.

### 15.1. Vulnerability Management Checklist

- [ ] Scanner coverage is determined against an independent asset inventory, with rule/tool/version/freshness and scope.
- [ ] Findings are triaged with version, exploitability/reachability, business/data criticality, and threat context.
- [ ] Severity/cutoff criteria have revisions, avoiding arbitrary downgrades to meet KPIs.
- [ ] Confirmed findings have canonical IDs, owner, affected assets, and accurate backlog status.
- [ ] Due cohorts/SLAs include open items in the denominator, not solely closed tickets.
- [ ] Critical exposures, Internet-facing assets, and privileged paths are prioritized by risk.
- [ ] Fix/mitigation has plan, change ID, owner, deadline, and monitoring while unpatched.
- [ ] Approved exceptions have time boxes, scope, compensating controls, and appropriate risk owners.
- [ ] Post-fix has effective runtime/config verification, matching scan/test, and regression review.
- [ ] Recurring/reopened findings are logged and investigated for root cause.
- [ ] CVE/scan results are never used to claim unknown vulnerabilities do not exist.

### 15.2. Verified Remediation Example

A Java dependency has a confirmed finding on image D1. Engineering merges a dependency bump and closes the ticket; production still runs D1:

| Milestone | Evidence | Can mark `VERIFIED_FIXED`? |
|---|---|---|
| PR merged | Source change/approval | Not yet |
| Artifact D2 built | Build/provenance | Not sufficient |
| Scan D2 PASS | Scanner on exact digest/rules | Supports D2 only |
| Runtime deploy D2 | Deployment digest readback | Insufficient if control needs behavior test |
| Security regression/affected path PASS on D2 | Test evidence, review | Can close per criteria and policy |

**Technical closure** must bind to the exact affected scope, not just ticket workflow state. If instances still run D1, the finding cannot be considered remediated across the entire applicable fleet.

### 15.3. Metrics with Proper Denominators

Suppose 20 critical findings came due: 15 verified fixed on time, 3 fixed late, 2 still open:

\[
\text{On-time verified fix rate}=\frac{15}{20}=75\%.
\]

Do not take 15/18 to drop the two unfixed findings. Approved risk acceptances must be reported separately so technical fix rates are not skewed.

## 16. Security Logging, Event Integrity, and Retention Checklist

Security logging supplies evidence for detection, incident investigation, and audit. If an event source stops or events lack fields, conclusions from downstream dashboards can become untrustworthy.

### 16.1. Log Source and Pipeline Checklist

- [ ] Inventory of required event sources exists by risk, data class, account, service, and environment.
- [ ] Critical security events are defined: authentication success/failure, privilege changes, data access, administrative actions, security policy changes, release/deploy, backups/recovery.
- [ ] Event schemas include actor/identity, target/resource, action, outcome, timestamp, correlation/request ID, and required context.
- [ ] Real source events reach collector/transport, parser, store, and detection rules on schedule.
- [ ] UTC/time synchronization and ingestion delay are checked; clock skew is accounted for.
- [ ] Storage/log pipelines have access control, appropriate tamper resistance, and retention per policy/obligations.
- [ ] Credentials, tokens, or excessive PII are not logged; redaction is tested.
- [ ] Source health, ingestion lag, parser errors, and missing categories are monitored.
- [ ] Logging pipeline keeps operating during failover/release/incidents per approved scenarios.
- [ ] Lost logs are never counted as "no suspicious events"; open a finding and recovery owner.
- [ ] Investigation logs have source references and chain-of-custody where applicable.

### 16.2. End-to-End Canary Test

```text
Controlled privileged action at source
  → Application/cloud audit event emitted
  → Collector receives event
  → Parser preserves required actor/resource/outcome fields
  → Central store retains with correct time/permissions
  → Correlation/search query retrieves exact event
```

A SIEM query finding **a synthetic JSON event injected directly** only proves the pipeline from the injection point onward—not that the original application/cloud audit source emits properly. **Checklists must record the injection point.**

### 16.3. Period Conclusions

If a logging source PASSes a canary on day 30 yet lost telemetry for 10 days mid-month, never report **the whole month PASSed**. Record the gap period, impact on investigation/detection, compensating controls if any, and action plan.

## 17. Detection Engineering and Security Monitoring Checklist

Numbers of enabled rules, alerts, and dashboard widgets **do not directly measure detection capability**. Check by threat scenarios, event sources, rule logic, routing, and response readiness.

### 17.1. Detection Effectiveness Checklist

- [ ] Inventory of critical threat scenarios/techniques exists per business/service and risk priorities.
- [ ] Each required scenario has a detector/control owner, telemetry prerequisites, and test method.
- [ ] Required event sources have verified health/field completeness before assessing the detector.
- [ ] Controlled scenario tests trigger from the **source**, or note clearly if testing only a pipeline segment.
- [ ] Positive tests generate expected alerts with accurate actor/resource/risk context.
- [ ] Negative/benign tests check false positives and prevent alert rules from disrupting operations.
- [ ] Alerts have suitable destination/priority/acknowledgement and response workflows.
- [ ] Event-to-alert latency and time semantics are measured against criteria, not merely job duration.
- [ ] Detector/parser/schema/rule revisions link to results and regression tests.
- [ ] Missing tests, telemetry errors, and stale results stay in the required population.
- [ ] False positives/negatives are analyzed using a **labeled test cohort** or incident evidence, never fabricated from unlabeled traffic.
- [ ] Detection gaps have owners, remediation, suppression/exception expiry, and revalidation triggers.

### 17.2. Coverage on the Right Unit

Example of 20 required scenario–service units: 12 source-to-alert PASS, 3 FAIL, 2 INCOMPLETE, 3 UNTESTED.

\[
\text{Validated detection PASS coverage}=\frac{12}{20}=60\%.
\]

Having 150 rules can still mean only 60% verified coverage in the test matrix. Examine untested scenarios and risk impact rather than inferring the detector catches 60% of all production attacks.

### 17.3. Bounded False Positive/Negative Metrics

Given a trustworthy labeled set:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

Without ground truth of production negatives and false negatives, **accurate production recall cannot be claimed** solely from analyst-handled alerts. Checklists should verify input data rather than forcing KPIs when sources do not support them.

### 17.4. Failure Triggers

A parser upgrade dropping `tenant_id` from events, collector timeouts, or SIEM routing changes require **immediate retests** for affected detectors. Do not wait for quarterly reviews when a critical detection path stops working.

## 18. Incident Response and Corrective Actions Checklist

Written playbooks and existing hotlines are **design evidence**. Incident response effectiveness depends on people, permissions, tools, telemetry, and real containment capability.

### 18.1. IR Readiness Checklist

- [ ] Incident classification, severity, declaration authority, and escalation paths are defined.
- [ ] On-call/backup contacts, decision rights, and coordination with legal/privacy/business/suppliers are clear.
- [ ] Playbooks cover relevant scenarios: credential compromise, ransomware, unauthorized data access, cloud misconfiguration, supply-chain incidents, logging loss.
- [ ] Detection→triage→declare→contain→eradicate→recover→lessons learned link to control owners.
- [ ] Forensic/log evidence handling maintains integrity, preservation, access, and proper retention periods.
- [ ] Credential/session/key revocation procedures and permissions are exercised/tested.
- [ ] Exercises record scenarios, participants, timestamps, expected outcomes, limitations, and improvement actions.
- [ ] Containment is verified by **effective state**, not merely "ticket closed."
- [ ] Communication/notification obligations are assessed under proper authority and applicable requirements.
- [ ] Post-incident activities include root cause, risk assessment, control changes, and validated retests.
- [ ] Exercises/real incidents measure detection/response/recovery durations with **defined timestamps**.

### 18.2. Example Measuring Containment

Synthetic admin credential abuse scenario:

1. Source emits controlled anomalous event; detector sends alert.
2. Analyst triages and incident commander activates playbook.
3. IAM team revokes grant/credential/session per authorized runbook.
4. **Negative authorization test** proves the principal no longer has access.
5. Audit trail records actor/action/approval/time and evidence reviewer.

"Called the revoke API" is insufficient if effective sessions still have access. **Checklist PASSes when the outcome is met**, not simply when the script ran successfully.

### 18.3. Unambiguous Time Metrics

Define `t0` = known event/incident onset or estimated window, `t1` = actionable detection, `t2` = declaration, `t3` = effective containment, `t4` = business-ready recovery. MTTD/MTTR are only meaningful when stating whether R means **respond, repair, resolve, or recover**, along with population and missing timestamps.

### 18.4. Do Not Turn "0 Incidents" into PASS

Few reported incidents can reflect poor detection, under-reporting, or broken log sources. IR readiness conclusions must include controlled exercises, response quality, source health, and material limitations.

## 19. Business Continuity, Backup, and Disaster Recovery Checklist

BCM/DR controls protect **the ability to recover operations and data**, not merely creating backup files. Verification must rely on **Business Impact Analysis (BIA)**, scenarios, and business-ready criteria.

### 19.1. BIA and Recovery Strategy

- [ ] Critical business processes, dependencies, data, locations, and responsible owners have a BIA.
- [ ] RTO, RPO, MBCO, maximum tolerable disruption, and priorities are defined and approved.
- [ ] Recovery strategy is selected per scenario: host/AZ/region failure, cyber incident, accidental deletion, third-party outage.
- [ ] Backups/replication/snapshots have security isolation, key availability, integrity, and retention.
- [ ] Recovery architecture accounts for IdP, DNS, KMS, network, secrets, databases, queues, and provider dependencies.
- [ ] DR environment has IAM least privilege, logging, encryption/data protection, and audit controls.
- [ ] Recovery runbooks specify decision authority, failover/failback, data reconciliation, and rollback/stop conditions.
- [ ] Restore/failover exercises run with meaningful scope/data volume and within authorization.
- [ ] RTO/RPO are measured from the appropriate event/time window, not solely script duration.
- [ ] MBCO/business transactions and data integrity have post-restore tests.
- [ ] Cyber recovery addresses clean restore points, compromised identities/artifacts, forensic preservation, and trusted rebuilds.
- [ ] Exercise FAIL/INCOMPLETE items have owners, risk decisions, remediation, and retests.

### 19.2. Drill Example

Suppose a region failure starts at **10:00 UTC**, the service meets business-ready requirements at **11:20 UTC**, and consistent data is restored up to **09:52 UTC**, against targets RTO = 120 minutes and RPO = 15 minutes.

- Observed recovery duration: **80 minutes**.
- Observed data-loss window: **8 minutes**.

If data integrity, authentication, authorization, logging, and minimum business operations all succeed, the test **can PASS within the tested scenario/scope**. Do not extrapolate that every ransomware/region/supplier failure behaves identically.

### 19.3. Backup Job Completed Is Not Enough

A `SUCCESS` backup job may fail to restore due to missing KMS keys, corrupted replication, schema mismatch, or wrong cross-region IAM. Require **restore tests and business transaction verification**; a "backup green" screenshot is evidence of the job, not recoverability.

## 20. Change Assurance, Release Gate, and Post-Deployment Checklist

Every change can invalidate prior controls. Release assurance ties testing to the artifact actually deployed.

### 20.1. Before Change/Release

- [ ] Change scope, impact, and rollback/deployment plan are documented and approved under proper authority.
- [ ] Risk/security impact review identifies requirements/controls requiring retesting.
- [ ] Artifact provenance, SBOM, and immutable digest match the release candidate.
- [ ] Required tests (unit/integration/security/static/dynamic/IaC/image/negative) executed per approved policy.
- [ ] PASS, FAIL, ERROR, SKIPPED, NOT_RUN remain separate; missing cases are not dropped from the denominator.
- [ ] Critical findings and applicable obligations are triaged before decisions.
- [ ] Exceptions match exact scope/finding/digest/time, with compensating controls and risk-owner approval; never use pending requests to bypass.
- [ ] Release approver reviews evidence, limitations, and policy revision.
- [ ] Deployment pins exact artifacts; mutable branches/tags never replace digests.

### 20.2. During/Post Deployment

- [ ] Runtime digest, config, IAM, admission, and network policies are read back on targets.
- [ ] Canary/rollout steps have health and security acceptance criteria, with target tenants/accounts defined.
- [ ] Positive/negative authorization, logging source-to-alert, and critical service behaviors are safely tested where applicable.
- [ ] Security monitoring/incident readiness and on-call owners are active during rollout.
- [ ] Stop/rollback criteria have decision authority; database/data integrity impacts are analyzed.
- [ ] Rollback artifacts/configs are verified safe, not redeploying known unmitigated vulnerabilities.
- [ ] Material regressions trigger halt/contain/remediate per policy.
- [ ] Post-deploy evidence, observations, reviewer, and follow-up actions are recorded.

### 20.3. Illustrative Gate Rule

```text
IF exact release artifact != tested/approved artifact:
    HOLD or NO_GO per policy
ELSE IF non-waivable critical requirement has valid FAIL:
    NO_GO
ELSE IF required evidence is ERROR/INCOMPLETE/UNTESTED:
    HOLD pending remediation/evaluation
ELSE IF valid time-boxed exception covers exact deviation:
    evaluate conditional release using authorized decision
ELSE IF all required approved conditions satisfied:
    GO for declared target and period
```

This pseudocode expresses **governance logic**, not a complete CI engine. For live systems, stops/rollbacks must follow a **safety plan**, never auto-cutting production due to missing artifact metadata.

### 20.4. A PASS Test Does Not Transfer to Another Artifact

If negative authorization tests PASS on digest D1 while production deploys digest D2, the report must evaluate **test validity and replay/impact review for D2**; never inherit PASS automatically. Records must link build/run/test/artifact/deploy IDs.

## 21. Audits, Compliance Evidence, and Exception Management Checklist

Security assurance and compliance are related but not identical. **Control effectiveness** requires verified behavior; **compliance** requires exact criteria/obligations, scope, period, and applicable assessment methods. A finding with an exception remains a **technical gap** if the control is unmet.

### 21.1. Compliance/Audit Preparation Checklist

- [ ] Identify obligations, policies, and contractual controls that **genuinely apply** to the organization, data, and period.
- [ ] Obligation → requirement → control → evidence/test mapping has owners and revisions.
- [ ] Control scope and applicability are approved, avoiding excluding difficult items from the denominator.
- [ ] Check design and operating effectiveness against relevant criteria, distinguishing point-in-time from period-of-time evidence.
- [ ] Raw evidence and report versions carry timestamps, source/tool/reviewer, and proper access rights.
- [ ] Sampling procedures and exclusions are documented; never extrapolate judgmental samples statistically.
- [ ] Finding/issue register records expected vs observed, risk, affected assets, control ID, and owner.
- [ ] Audit outcomes `FAIL`, `INCOMPLETE`, and `UNTESTED` are recorded; never use `N/A` to mask missing evidence.
- [ ] Approved exceptions and risk acceptances include authority, scope, expiry, compensating controls, monitoring, and exit criteria.
- [ ] Remediation closure requires verified fix/retest, not merely ticket transitions.
- [ ] Audit report includes material limitations, affected controls, and status at cutoff.
- [ ] Evidence is protected and shared with appropriate permissions, avoiding leaking secrets/PII/attack paths.

### 21.2. Do Not Merge Technical and Treatment Statuses

| Control unit | Technical result | Risk treatment | Appropriate report |
|---|---|---|---|
| Privileged access path A | PASS | None needed | Verified within scope |
| Legacy login B | FAIL | Active approved exception | Technical FAIL + conditional risk treatment |
| Data log source C | INCOMPLETE | Undecided | Insufficient evidence; owner action |
| DR scenario D | UNTESTED | None | No assurance yet on scenario |
| Cloud object E | FAIL | EXPIRED exception | Fail + expired bypass risk; escalation |

Compliance metrics **do not add FAILs with accepted risk into PASS**, unless a specific obligation criterion states otherwise and is evaluated under proper authority—never inferred from internal approval.

### 21.3. Exception/Waiver Checklist

- [ ] Is the requirement genuinely applicable and the finding validated?
- [ ] Were fix/rollback/feature-disable/scope-reduction options considered?
- [ ] Is there evidenced business justification, not merely a deadline?
- [ ] Is scope bounded by control, finding, asset, identity, artifact, environment, and time?
- [ ] Does threat/risk review consider exploit paths, business impact, and cumulative active exceptions?
- [ ] Do compensating controls have **tests/monitoring**, not just promises?
- [ ] Are requester, reviewer, risk owner, approver, and authority/SoD appropriate?
- [ ] Does approval have `valid_from`, expiry, review triggers, without backdating to erase noncompliance?
- [ ] Does CI/config enforcement permit only the exact exception while keeping other controls active?
- [ ] Do renewals require reapproval against fresh evidence rather than automatic extension?
- [ ] Upon expiry or revocation, is the bypass safely removed and effective state tested?
- [ ] Upon remediation completion, are finding and exception closed via **verified retest**?

### 21.4. Limits of Compliance and Risk Acceptance

A risk owner has authority to accept **risks within their governance mandate**, but cannot use an internal waiver to erase legal/contractual obligations. If a mandatory obligation disallows deviation, handle via accountable functions and specific conditions; checklists highlight the issue rather than granting exemptions.

## 22. Third-Party, Vendor, and Supply-Chain Dependencies Checklist

Many controls depend on providers: cloud platforms, IdPs, payment providers, SaaS logs, security tooling, external library registries. Checklists must examine **the scope of provider assurance evidence** and responsibilities the customer must still execute.

### 22.1. Third-Party Controls

- [ ] Inventory of vendors/dependencies exists by business process, data types, criticality, and region.
- [ ] Contractual/security/privacy obligations and service-level requirements are clearly defined.
- [ ] Shared responsibility delineates provider-executed controls vs customer-executed controls.
- [ ] Does the provider audit/certification report cover the exact **service, location, period, control criteria, and exclusions**?
- [ ] Are complementary user/customer entity controls mapped to specific checklist items?
- [ ] Missing or outdated provider evidence is marked `INCOMPLETE`, never assuming comprehensive provider compliance.
- [ ] Supplier privileged access, data sharing/subprocessors, encryption, logging, backups, and incident notifications are reviewed.
- [ ] Critical services have contingency/exit strategies, recovery dependencies, and third-party outage tests where feasible.
- [ ] Software dependencies and build/download provenance are verified per risk/requirements.
- [ ] Vendor findings have action owners, due dates, compensating controls, and residual risk reviews.
- [ ] Material provider changes/incidents trigger reassessment.

### 22.2. Misinterpreting Assurance Reports

A provider supplies an assurance report for **Service A, Region X, Period Q1**. The application uses **Service B in Region Y during Q3**. One cannot infer Report A proves Service B meets all requirements. Reviewers need a **service/control/period/location** crosswalk and supplemental evidence for gaps; if complementary controls exist, the customer must verify their own share.

### 22.3. Supply-Chain Attack Paths

Do not check package signatures alone. A dependency may **be fetched from a legitimate source yet contain vulnerabilities**, a CI role may be compromised, or a tested image digest may differ from the deployed digest. Combine provenance, permissions, SCA, signed metadata verification, source review, and runtime identity checks.

## 23. Master Control Checklist: Comprehensive Verification Table for an Assessment

After checking each group, a **master checklist** helps assurance reviewers ensure no critical link is missed. This is not a formal control framework table; organizations must select applicable items and add specific obligations.

### 23.1. Foundation Layer (Governance, Risk, Scope)

- [ ] **M-01 — Business scope:** define critical processes, owners, data classes, and inventory snapshot.
- [ ] **M-02 — Risk/threat:** material threat scenarios and business impacts reviewed.
- [ ] **M-03 — Requirement:** applicable security objectives/requirements with sources and revisions.
- [ ] **M-04 — Control mapping:** each material requirement has control owner, expected behavior, and test plan.
- [ ] **M-05 — Applicability:** N/A/exclusions have rationale and authority, without dropping missing assets.
- [ ] **M-06 — Assessment authorization:** scope, permitted test methods, test environments, and reviewers clear.

### 23.2. Technical Controls Layer (Prevent, Detect, Respond, Recover)

- [ ] **M-07 — IAM:** effective privileged grants, authentication, authorization, session/revocation tests.
- [ ] **M-08 — Data protection:** data access, encryption, key use, privacy handling, retention/deletion.
- [ ] **M-09 — Architecture:** trust boundaries, dependencies, network/control paths, and threat models.
- [ ] **M-10 — Cloud/platform:** baseline, least privilege, network policies, runtime drift, workload isolation.
- [ ] **M-11 — Secure SDLC:** code review, CI roles, SAST/SCA/secrets/IaC/image checks, SBOM/provenance.
- [ ] **M-12 — Security testing:** risk-driven positive/negative tests, valid fixtures, and source/target identity.
- [ ] **M-13 — Vulnerability:** coverage, triage, risk-based priority, due cohorts, and verified fixes.
- [ ] **M-14 — Logging:** source events, critical fields, transport/storage/retention, gaps, and integrity.
- [ ] **M-15 — Detection:** threat-to-rule mapping, end-to-end tests, latency, alert routing.
- [ ] **M-16 — Incident response:** escalation, effective containment, forensic evidence, and corrective retests.
- [ ] **M-17 — Recovery:** BIA, RTO/RPO/MBCO, backup integrity, restore/failover/cyber recovery.
- [ ] **M-18 — Release:** security quality gates, exact artifact match, canary, monitoring, and rollback.
- [ ] **M-19 — Third party:** scoped provider assurance, shared responsibilities, and contingency.

### 23.3. Assurance and Decision Layer

- [ ] **M-20 — Evidence:** raw source/run IDs, expected/observed, timestamps, versions, and restricted storage.
- [ ] **M-21 — Data quality:** completeness, freshness, test validity, errors, skipped/untested.
- [ ] **M-22 — Control effectiveness:** design/implementation/behavior and negative/failure tests.
- [ ] **M-23 — Reporting:** PASS/FAIL/INCOMPLETE/UNTESTED and scope/criticality clear; risk treatment unmixed.
- [ ] **M-24 — Exceptions:** right authority, scope, expiry, mitigations, and stop triggers.
- [ ] **M-25 — Remediation:** issue owner, risk decision, due date, retest, and verified closure.
- [ ] **M-26 — Auditability:** independent reviewer, versioned snapshots, limitations, and evidence index.
- [ ] **M-27 — Continuous assurance:** change/incident/threat-triggered reassessment, drift, and evidence freshness.

### 23.4. Why Not Score "27/27 = 100% Secure"?

Items M-01 through M-27 are **meta-checklist questions**, not 27 equal-risk controls. One item "M-07 IAM" may encompass **hundreds of identity–access paths**; M-17 DR may contain scenarios with differing business impacts. Checking off an entire item after inspecting only a portion does not prove effectiveness across the whole control family.

When reporting, **drill down to applicable control–asset/scenario units** with test evidence and keep critical failures separate. The master checklist prevents **skipping phases**; it does not replace risk-based control evaluation.

### 23.5. Building an Actionable Status Table

| Master item | Applicable scope | Outcome | Evidence/finding | Action owner |
|---|---|---|---|---|
| M-07 IAM | Privileged paths on Tier-1 | 23 PASS / 4 FAIL / 3 INCOMPLETE | Test matrix, access review IDs | IAM owner |
| M-14 Logging | Required source–event pairs | 20 PASS / 2 FAIL / 3 UNTESTED | Canary run IDs | Platform logging owner |
| M-17 Recovery | Business process–scenario pairs | 7 PASS / 2 FAIL / 1 INCOMPLETE | DR report/retest refs | BCM/SRE |
| M-18 Release | Candidate artifact D2 | HOLD due to missing critical test | CI/test evidence | Release owner |

Numbers are **illustrative**. Master item outcomes can show distributions rather than forcing a Boolean `check`. This preserves both operational manageability and auditability.

## 24. Reusable Evidence Package and Checklist Record Formats

A modern checklist needs an **evidence manifest**, not merely a Word doc or spreadsheet with tick boxes. YAML/JSON, GRC records, or internal databases can work if revisions, access, and audit history are managed.

### 24.1. Sample YAML for One Control

```yaml
# Synthetic data for learning purposes; not an approved control assessment
assessment_id: SA-SUMMARY-EXAMPLE-003
programme: SECURITY_SECURITY_ASSURANCE
chapter: "Security Assurance Summary"
checklist_item:
  id: CHECK-AUTHZ-001
  version: 3
  master_item: M-07
  title: "Server-side object-level authorization"
security:
  objective: "Protect cross-tenant order confidentiality"
  risk_scenario_id: RISK-ORDER-EXAMPLE-001
  requirement_id: REQ-ORDER-AUTHZ-01
  control_id: CTRL-ORDER-AUTHZ-01
applicability:
  applicable: true
  source: approved-api-identity-matrix-example-v3
  affected_service: order-api
  environment: security-staging
  cloud_account: orders-stage-a
  artifact_digest: "sha256:example-not-a-real-digest"
  criticality: tier_1
test:
  case_id: TC-ORDER-AUTHZ-021
  version: 4
  run_id: RUN-ORDER-EXAMPLE-100
  allowed_actor: tenant-b-owner-synthetic
  forbidden_actor: tenant-a-user-synthetic
  target: tenant-b-canary-order-201
  positive_expected: "Owner access succeeds"
  negative_expected: "Forbidden access denied with no data leakage"
  observed: "Owner success and forbidden user denied"
  result: PASS
  validity: validated_for_specified_case
evidence:
  request_response_ref: example/restricted/authz-test-output.json
  application_event_ref: example/restricted/audit-event.json
  tested_at_utc: "2026-11-28T06:00:00Z"
  data_classification: synthetic
  freshness: current_for_recorded_artifact_and_policy
governance:
  technical_owner: example-order-platform-owner
  assurance_reviewer: example-security-reviewer
  risk_owner: example-business-owner
  exception_id: null
  finding_id: null
  next_trigger: artifact_or_authorization_policy_change
conclusion:
  state: PASS_FOR_DECLARED_TEST_SCOPE
  limitations:
    - "Only described actor/route/resource combination validated"
    - "Does not prove all APIs secure or production compliant"
```

**All evidence references and IDs above are illustrative only and do not point to real created files.** `sha256:example-...` is not a valid digest. Real assessments must populate from outputs and decisions of authorized systems.

### 24.2. Evidence Manifest for an Entire Assessment

```yaml
assessment_id: SA-SUMMARY-EXAMPLE-003
scope:
  service: order-service
  environments: [production, security-staging]
  assessment_period_utc:
    from: "2026-11-01T00:00:00Z"
    to: "2026-11-28T00:00:00Z"
  inventory_revision: example-asset-snapshot-v4
  criteria_revision: example-security-control-catalogue-v5
control_evaluation:
  applicable_units: 50
  pass: 31
  fail: 7
  incomplete: 5
  untested: 7
  not_applicable_excluded_after_review: 3
metrics:
  conclusive_coverage_pct: 76
  validated_pass_coverage_pct: 62
  pass_rate_among_conclusive_pct_rounded: 81.58
evidence:
  registry_ref: example/restricted/control-evidence-index.yml
  raw_source_inventory_ref: example/restricted/source-index.json
  test_plan_revision: example-control-tests-v4
  quality: partial_required_evidence_missing
decisions:
  current_overall_assurance: PARTIAL_WITH_MATERIAL_GAPS
  critical_findings: [FIND-EXAMPLE-217]
  approved_exceptions: []
  reviewer_state: pending
limitations:
  - "Outcomes apply only to declared scope and sampled tests"
  - "Missing and untested control units are not counted PASS"
```

The manifest reconciles **50 = 31 + 7 + 5 + 7**. Three reviewed N/A items sit **outside the 50 applicable units**; never add N/A into PASS. If the decision changes after late-arriving data, issue a **new revision/addendum** per governance.

### 24.3. Evidence Integrity and Retention Checklist

- [ ] Source records and result revisions have IDs, timestamps, owner, parser/tool version.
- [ ] Evidence is stored with appropriate access controls and tamper-resistant history.
- [ ] Raw and redacted views are separated; raw secrets/PII never enter public dashboards.
- [ ] Evidence links remain accessible throughout applicable retention periods.
- [ ] If hashes/checksums are used, references are protected; hashes do not self-prove input accuracy.
- [ ] Audit trail preserves prior conclusions and reasons for all revisions.
- [ ] Source health and data-quality limitations are stored alongside reports.

### 24.4. Do Not Claim Evidence Exists Just from a Path

A YAML file with `evidence_ref: example/...` or a screenshot named `PASS` is insufficient. The checklist must verify **the target file/record exists, belongs to the right run/candidate, comes from a trusted source, holds meaningful data, and can be inspected by the reviewer**.

## 25. Control Checklist Execution Process and Decision Gates

A checklist may be executed manually or via GRC/CI/CD, but **evaluation sequence and accountability** must be explicit so PASS is never marked before evidence arrives.

### 25.1. 10-Step Sequence

1. **Define scope:** select business process, asset/data population, risk scenarios, assessment period, and responsible owners.
2. **Select applicable controls:** map requirements, architecture, obligations, security baselines, and risk appetite.
3. **Define acceptance:** each checklist item gets expected/test method, positive/negative/failure scenarios where needed.
4. **Prepare evidence:** verify tooling, credentials/permissions, synthetic fixtures, test authorization, and raw storage.
5. **Execute observations:** run authorized checks on exact artifact/config/environment/time; record run IDs.
6. **Validate quality:** check prerequisites, inventory completeness, tool/parser errors, freshness, and source health.
7. **Classify outcomes:** PASS, FAIL, INCOMPLETE, UNTESTED, N/A per criterion; keep treatment separate.
8. **Prioritize and decide:** critical findings, risks, dependencies, and approved exceptions; owner actions.
9. **Remediate and verify:** control change→deployed state→positive/negative retest→review.
10. **Freeze report and monitor:** dashboard/manifest with scope, cutoff, version, limitations; retest after changes.

### 25.2. Verifiable Gates

| Gate | Condition | If unmet |
|---|---|---|
| **G0 — Context** | Business scope/risk/asset inventory sufficient | Do not declare full-scope conclusion |
| **G1 — Applicability** | Requirement/control, source, and N/A rationale clear | Review/resolve applicability |
| **G2 — Method** | Expected behavior, test authorization, and risk-based coverage | Revise test plan |
| **G3 — Evidence validity** | Raw source, right target, timestamps, preconditions, source health | INCOMPLETE and fix measurement |
| **G4 — Control outcome** | PASS/FAIL clear; critical cases stratified | Finding/remediation/NO-GO per risk |
| **G5 — Treatment authority** | Exception/risk decision by right person, scope/time/condition | Cannot consider approved yet |
| **G6 — Verified closure** | Fix has effective retest and bypass removed | Keep finding open |
| **G7 — Reporting** | Scoped conclusion, limitations, evidence index, and reviewer | Do not publish complete assurance claim |

### 25.3. Quick Decision Tree

```text
For each applicable control unit:
  if not in approved population:
    review inventory and applicability; do not silently drop it
  if no valid test or evidence:
    result = UNTESTED or INCOMPLETE
  else if observed behavior violates criterion:
    result = FAIL; create/attach finding
  else if observed behavior meets criterion:
    result = PASS within tested scope

  if result == FAIL:
    assess risk and treatment; keep technical FAIL
  if treatment is approved exception:
    check authority, scope, expiry and compensating control tests
  if remediation claimed:
    require effective state and retest evidence before verified closure

Report: outcomes, source quality, scope, critical gaps, owner actions.
```

This is **guiding logic**, not a full program handling conflicts/races/authorization. Production changes require **safety gates** and separate authority. Never auto-shut down services on missing evidence without an approved safety plan and risk response.

### 25.4. Definition of Done for a Control Assessment

- [ ] Applicable item/criterion identified with clear version.
- [ ] Population/scope/time, reviewer, and authority clear.
- [ ] Appropriate test/observation, expected, and actual exist.
- [ ] Raw evidence complete, valid, with access/retention controls.
- [ ] PASS/FAIL/INCOMPLETE/UNTESTED/N/A accurately classified.
- [ ] Critical failures, related exceptions, and risk impacts reviewed.
- [ ] Findings have owner, action/expiry, and verified retest when closed.
- [ ] Conclusion stays within scope, recording limitations and material unknowns.
- [ ] Report snapshot reviewed and stored in audit trail.
- [ ] Reassessment triggers and periodic review defined.

## 26. Integrated Case Study: Control Checklist for Order Service

### 26.1. Technical Context

Suppose an organization runs **Order Service** written in Java, deployed on Kubernetes; the service receives orders via Order API, has an Order Worker, managed database, queue, object storage, IdP, KMS, SIEM, and backup/DR. Customer order data must remain isolated across tenants, and the Tier-1 system requires availability and auditability.

This is an **entirely simulated learning case**. The figures below depict expected results of an assessment over an illustrative period, **not an actual production state**.

Security objectives:

- **Confidentiality:** tenant A user cannot read/modify/export tenant B orders.
- **Integrity:** CI/deploy artifacts and privileged changes require authorization and provenance.
- **Availability:** ordering service has a recovery strategy meeting business criteria.
- **Accountability:** sensitive actions reach centralized audit/detection per requirements.

### 26.2. Identifying Applicable Control Units

| Family | Counted unit | Required population |
|---|---|---:|
| API authorization | Operation–actor–tenant scenario | 24 |
| IAM privileged access | Identity–access path | 30 |
| Vulnerability coverage | Applicable production workload | 50 |
| Logging/detection | Scenario–service source-to-alert pair | 20 |
| Data access | Object/storage–actor negative scenario | 12 |
| Recovery | Business process–disruption scenario pair | 10 |
| Release integrity | Approved deployment–digest check | 4 |

Do not sum the seven denominators **24+30+50+20+12+10+4** into a single "controls" count and compute an unconditional average, because units span distinct threats, impacts, and controls. Unit counts can track **operational progress**, not overall risk reduction.

### 26.3. Round 1 Check Results

| Family | PASS | FAIL | INCOMPLETE | UNTESTED | Total required |
|---|---:|---:|---:|---:|---:|
| API authorization | 18 | 3 | 2 | 1 | 24 |
| IAM privileged access | 23 | 4 | 2 | 1 | 30 |
| Valid vulnerability scan | 41 | 0 | 6 | 3 | 50 |
| Logging/detection | 12 | 3 | 3 | 2 | 20 |
| Data access | 10 | 1 | 1 | 0 | 12 |
| Recovery | 6 | 2 | 2 | 0 | 10 |
| Release integrity | 3 | 0 | 1 | 0 | 4 |

**Note:** the "valid vulnerability scan" row evaluates only **scan coverage/validity**, not that 41 workloads are vulnerability-free. If the scanner finds confirmed vulnerabilities on those 41 workloads, they require **separate finding/remediation results**.

### 26.4. Reading Metrics Accurately

API authorization verified PASS coverage:

\[
\frac{18}{24}=75\%.
\]

IAM privileged path PASS coverage:

\[
\frac{23}{30}\approx76.67\%.
\]

Vulnerability valid scan coverage:

\[
\frac{41}{50}=82\%.
\]

Detection end-to-end PASS coverage:

\[
\frac{12}{20}=60\%.
\]

Recovery scenario PASS coverage:

\[
\frac{6}{10}=60\%.
\]

**Do not** conclude "Order Service is on average 70.7% secure." Those ratios represent distinct units and threat contexts. **Critical findings** and data quality must remain separate.

### 26.5. Material Findings

**Finding A — Cross-tenant bulk export**

A synthetic tenant A user receives tenant B data from a bulk export test, with a valid positive control. This can be a **critical confidentiality deviation**. The checklist must open a finding, check the scope of affected versions/routes/tenants, assess incident/containment, and enforce a release gate. Never flip FAIL to PASS because simple GETs pass.

**Finding B — Broad CI service role**

A workload/CI principal has permissions to deploy into an unauthorized namespace against baseline; negative policy simulation shows the control FAILs. Inspect effective IAM grants, artifact approval, audit logging, and cumulative interaction with Finding A.

**Finding C — Telemetry source failure**

Three required detection units FAIL because the parser drops the resource/tenant field and alerts fail to route properly. "SOC saw no suspicious exports" during this window **does not prove no events occurred**. Restore the source-to-alert path, run canary tests, and review the source data gap.

**Finding D — DR failover issue**

Two recovery scenarios fail business-ready gates due to KMS key access and queue reconciliation. Backup jobs still report completed, yet **do not prove recoverability**. Fix dependencies and test integrity/RTO/RPO/MBCO in approved drills.

**Finding E — Incomplete release artifact readback**

One deployment lacks runtime digest match evidence. Do not mark supply-chain integrity PASS based solely on the source build signature; collect runtime identity and review scope.

### 26.6. Risk-Based Prioritization

| Topic | Immediate decision | Owner | Verified closure |
|---|---|---|---|
| Cross-tenant export | Triage, containment/NO-GO per policy, incident assessment if needed | API engineering, AppSec, risk owner | Negative authz, no data/side effects, exact digest |
| Broad CI privilege | Narrow permissions/SoD and assess impact | IAM/platform | Effective grants and unauthorized deploy denied |
| Detection gaps | Restore parser/source/routing | SOC/platform logging | Source-to-alert canary PASS |
| Missing scans | Onboard/repair scanner access, prioritize Tier-1 | Vulnerability/platform | Fresh valid scan on 9 missing workloads |
| DR failures | Fix KMS and queue consistency | BCM/SRE/data owner | Business-ready restore/failover test PASS |
| Missing runtime digest | Restore deployment attestation/readback | Release/platform | Exact tested/approved digest match |

The **9 missing vulnerability scans** come from \(50 - 41\). Among them, **6 INCOMPLETE** have tool/source issues, and **3 UNTESTED** have no execution yet. If any of the nine assets is Internet-facing Tier-1, risk may require higher escalation.

### 26.7. Round 2 Assessment After Remediation

Suppose after authorized fixes and retests:

| Family | Applicable | Verified PASS | FAIL | INCOMPLETE/UNTESTED |
|---|---:|---:|---:|---:|
| API authorization | 24 | 24 | 0 | 0 |
| Privileged access | 30 | 28 | 1 | 1 |
| Valid vulnerability scan | 50 | 48 | 0 | 2 |
| Detection | 20 | 17 | 1 | 2 |
| Recovery | 10 | 8 | 1 | 1 |

Results show **verified coverage increased**, yet one privileged path FAIL, one detection unit FAIL, and one recovery scenario FAIL may still be material. The reviewer must:

- Verify population/criteria share the same version as prior round or annotate changes.
- Ensure new PASS results bind to exact artifacts/runtime and business processes.
- Retain original FAIL records, fixing changes, and test IDs.
- Confirm no risk acceptance was used to flip a technical status to PASS.
- Record limitations and open actions without claiming every system is secure.

### 26.8. Substantiated Executive Conclusion

> "The Order Service assessment identified and tested critical control units against the approved risk/requirements matrix. Confirmed cross-tenant authorization deviations and assurance gaps in CI privileges, telemetry, scanner coverage, and recovery were observed. Items were assigned owners and verification criteria; round two shows improved coverage, though open FAIL/UNKNOWN items remain for resolution. Conclusions apply only to stated assets, period, test scenarios, and artifacts. There is no basis to claim overall security program perfection or substitute average PASS rates for risk-based decisions."

A good checklist not only helps auditors spot issues, but also gives **engineering actionable fix duties and risk owners a sound basis for decisions**.

## 27. Practical Exercise: Executing an Evidence-Based Control Checklist

### 27.1. Prompt

You serve as the Security Assurance reviewer for a **Customer Order API** system running on Java/cloud. The business owner wants a new release and asks for a conclusion that "all controls are satisfied." However, evidence sources from CI, IAM, scanners, SIEM, and DR only supply:

| Control group | Required units | Available evidence |
|---|---:|---|
| API authorization | 20 | 14 PASS, 2 FAIL, 2 INCOMPLETE, 2 UNTESTED |
| Privileged MFA/least privilege | 25 | 20 PASS, 3 FAIL, 2 INCOMPLETE |
| Vulnerability scan coverage | 40 | 32 valid scans, 6 scanner errors, 2 NOT_RUN |
| Required audit/detection paths | 16 | 10 PASS, 3 FAIL, 1 INCOMPLETE, 2 UNTESTED |
| Critical recovery scenarios | 8 | 5 PASS, 2 FAIL, 1 INCOMPLETE |
| Release artifact identity | 3 | 2 PASS, 1 INCOMPLETE |

Assumptions:

- Authorization FAILs include a **cross-tenant export** path on synthetic data and a test showing missing server-side authorization for an operator.
- Scanner errors relate to registry/asset read permissions, not proof that 6 workloads have zero vulnerabilities.
- One logging source fails to generate audit records with complete fields, limiting certain detection conclusions.
- The backup tool reports **100% jobs completed**, yet DR scenarios have FAILs regarding key access.
- The release gate has one item missing runtime digest evidence; the team suggests approving because "the build is signed."

All figures are **synthetic data**; there is no real system to exploit and no mandatory policy derived from this example.

### 27.2. Task A — Select Applicable Checklist Items

From master items M-01…M-27 in section 23, select the items needing inspection for this request. For each item:

1. Related control requirement and threat scenario?
2. Unit/population and owner?
3. What existing evidence is missing?
4. Does the test plan include needed positive/negative/failure cases?
5. PASS/FAIL/INCOMPLETE/UNTESTED/N/A conditions?
6. If FAIL or unknown, who decides release hold, remediation, or escalation?

**Note:** do not auto-mark M-07 "IAM" PASS because 20/25 paths PASSed; retain 3 FAIL and 2 INCOMPLETE, stratified by privilege and business impact.

### 27.3. Task B — Calculate Exact Ratios and Interpret Limits

**Authorization:**

\[
\text{Validated PASS coverage}=\frac{14}{20}=70\%.
\]

\[
\text{Conclusive coverage}=\frac{14+2}{20}=80\%.
\]

\[
\text{PASS among conclusive}=\frac{14}{16}=87.5\%.
\]

**IAM:**

\[
\frac{20}{25}=80\%\quad\text{(verified PASS coverage)}.
\]

**Vulnerability scan coverage:**

\[
\frac{32}{40}=80\%\quad\text{(workloads with valid scans)}.
\]

Do not state 80% of workloads are secure; 8 workloads lack **valid scans**, and findings may still exist on the 32 scanned workloads.

**Audit/detection:**

\[
\frac{10}{16}=62.5\%\quad\text{(source-to-outcome validated PASS coverage)}.
\]

**DR recovery scenario:**

\[
\frac{5}{8}=62.5\%\quad\text{(verified scenario PASS coverage)}.
\]

**Artifact identity verification:**

\[
\frac{2}{3}\times100\%\approx66.67\%\quad\text{(verified target checks)}.
\]

These ratios represent **different units and risks**; never sum or average them into an "overall security level."

### 27.4. Task C — Triage and Plan Remediation

For each case:

- **Cross-tenant export:** confirm fixture object exists, right actor/claims, data response, and state; assess incident/containment and release gate per risk.
- **Operator role broad privilege:** verify effective grants, negative access tests, SoD, and impact across cloud/CI/data.
- **Scanner permission errors:** fix scanner permissions under least privilege; rescan exact affected workloads while retaining units in denominator.
- **Missing logging path:** check source→collector→parser→destination, event fields, and dependent detector impacts; never report zero incidents during missing logs.
- **DR KMS issue:** fix key access/recovery credentials, rerun restore/failover, measure RTO/RPO/integrity and security readiness.
- **Unknown artifact identity:** verify deployed digest and approval chain; a signed build does not prove runtime uses that artifact.

For each case, complete the table:

| Finding | Expected vs observed | Risk/business impact | Owner + due | Verified exit criterion |
|---|---|---|---|---|
| F-01 | Cross-tenant request must deny; observed allow | Customer data confidentiality | API/AppSec | Negative test on exact digest, no data leak |
| F-02 | Restricted operator must be denied privileged action | Integrity/privilege escalation | IAM/platform | Effective grants & denied canary |
| F-03 | Scanner must have valid data for all required assets | Unknown exposure | Vulnerability owner | Valid scans + reconciled inventory |
| F-04 | Required events must have fields and routing | Detection/investigation gaps | Logging/SOC | Source-to-alert canary PASS |
| F-05 | Restore must meet business-ready gates | Availability/data integrity | BCM/SRE | RTO/RPO/MBCO/integrity retest PASS |
| F-06 | Runtime must match approved digest | Release integrity | Platform/release | Runtime readback/canary verification |

IDs/owner names in the table are guidance for filling the exercise; in practice, pull from a managed registry.

### 27.5. Task D — Design an Evidence Manifest

For **F-01**, write a `checklist_item` YAML containing:

- `item_id`, `version`, `requirement_id`, `control_id`, `risk_scenario_id`.
- `scope`: service, environment, account, actor, role, data class, endpoint, artifact digest.
- `positive_test`, `negative_test`, and preconditions/expected.
- `test_run_id`, tool/harness revision, timestamps, observed behavior, and source references.
- Independent `outcome` and `data_quality`.
- `finding_id`, reviewer, risk owner, and remediation.
- `retest_criteria`, exit status, evidence retention, and limitations.

**Never fabricate fake evidence and present it as actually run.** In the exercise, mark `synthetic`/`example` clearly so readers do not mistake it for production approval.

### 27.6. Task E — Issue a Conditional Release Decision

Choose `GO`, `HOLD`, or `NO_GO` under a **hypothetical policy** stating "confirmed cross-tenant data exposure is a non-waivable blocker" and "artifact identity must be proven."

**Guidance:** if the authorization FAIL is verified as cross-tenant data access, the release candidate requires **NO_GO** under this policy; INCOMPLETE artifact identity is also missing assurance. Never use 14/16 conclusive PASS or 100% backup jobs to self-grant approval. After fixing, retest on the exact digest/target and keep the original FAIL.

If the organization permits conditional release for certain other deviations, the request must specify exact scope, authority, time box, compensating controls, monitoring, and exit plan; **never** use a waiver to bypass an illustrative policy condition that prohibits exemption.

### 27.7. Task F — Write an Executive Summary

In 150–200 words, report:

- Scope/period of assessment and unit types.
- At least two material failures, evidence quality, and unknowns.
- Several coverage metrics with **numerator/denominator**, not percentages alone.
- Which risks need immediate decisions and who owns them.
- Finding closure and retest conditions.
- Conclusion limitations (what remains untested, which version/scope).

Avoid writing "Order API is 75% secure" or "0 findings so compliant" when control units differ and source data is incomplete.

### 27.8. Submission Worksheet

```markdown
# Control Checklist — Security Assurance Worksheet

Assessment ID / criteria version / assessment period:
Business service / critical processes / data classes:
Inventory snapshot / applicable asset and control units:
Assessment/test authorization and reviewer:

Security objective / risk scenario / business impact:
Requirement and control IDs / revision:
Master checklist group M-01..M-27:
Control owner / risk owner / evidence source owner:

Applicability and approved exclusions (if any):
Scope: asset, environment, account, region, tenant, identity:
Artifact/config/policy versions and timestamps:
Expected behavior and acceptance criterion:
Positive/negative/failure test method:
Preconditions, synthetic fixtures and validity:
Observed behavior and raw source references:
Test case/run IDs and source/tool revisions:

Technical outcome: PASS | FAIL | INCOMPLETE | UNTESTED | N/A:
Data quality / evidence freshness / limitations:
Required population / PASS / FAIL / UNKNOWN counts:
Critical failures and affected paths:
Related findings, incidents and active exceptions:
Risk treatment decision with authority, scope and expiry:

Remediation change, owner, due date and milestones:
Verified retest: exact scope/artifact and expected outcome:
Runtime/period validation and monitoring:
Reviewer conclusion and report version:
Next reassessment event/date:
```

### 27.9. Grading Rubric

| Criterion | Meets expectations | Needs improvement |
|---|---|---|
| **Risk fit** | Control ties to objective/threat/asset and impact | Writes only "Security OK" |
| **Applicability** | Independent population and reviewed N/A | Uses tool-visible assets as full scope |
| **Method** | Expected/actual and valid tests | Checkbox `enabled=true` treated as PASS |
| **Evidence** | IDs, time, raw refs, scope, versions, and data health | Screenshots or unsourced assertions |
| **Outcome** | Separates PASS/FAIL/INCOMPLETE/UNTESTED/treatment | Unknown counted as PASS |
| **Prioritization** | Material critical failures reviewed separately | Average hides cross-tenant access |
| **Governance** | Clear owner/approver/expiry/SoD | Developer self-signs accepted risk |
| **Remediation** | Fix + effective retest + preserved history | Merge PR then mark fixed |
| **Reporting** | Conclusion states scope/time/limitations | Claims "comprehensive security" |
| **Continuous assurance** | Triggers and post-change validation present | One-and-done review |

### 27.10. Self-Check Questions

**Question 1.** A checklist item is marked PASS because an IAM policy exists, yet a negative access test shows an under-privileged account can still deploy. What is the right outcome?

**Answer:** Technical **FAIL** for expected authorization behavior; policy existence is only implementation evidence. Requires finding, owner, risk assessment, and fix/retest.

**Question 2.** The scanner sees only 80/100 applicable workloads and scans all 80. Is coverage 100%?

**Answer:** No. If the 80 scans are valid, validated scan coverage is **80/100 = 80%**; 20 workloads are missing and must be reported by asset risk.

**Question 3.** A risk owner approves an exception for a FAILing control. Can the technical checkbox be changed to PASS?

**Answer:** No. Keep **FAIL**, reporting the approved exception as a treatment state with scope, expiry, compensating controls, and decision history.

**Question 4.** SIEM shows zero anomalies for 10 days, but the cloud audit source was disabled. Can logging/detection control be marked PASS?

**Answer:** No. The source gap makes evidence **INCOMPLETE/DEGRADED** and does not prove absence of bad behavior; restore the source and assess investigation impact.

**Question 5.** DR backup jobs are 100% completed, but restore lacks the KMS key and cannot decrypt the database. Does DR control PASS?

**Answer:** No. Restore/recovery **FAILs** for the tested scenario; backup completion is only a technical indicator of the backup job.

**Question 6.** A negative authorization test returns 404 because order B does not exist. Is there evidence the control properly denied the actor?

**Answer:** Not yet. The test lacks a valid precondition; create a synthetic object with an owner positive control and rerun before counting PASS.

**Question 7.** Checking 30 arbitrarily selected assets shows 30 PASS. Can we extrapolate 100% compliance across all 1,000 assets?

**Answer:** No. Sample frame, selection method, and assumptions are needed. Judgmental sampling supports findings only within scope, prohibiting arbitrary generalization.

**Question 8.** Tests ran on image D1, production deployed image D2. Can `PASS` be retained as evidence for D2?

**Answer:** Not by default; requires impact analysis and appropriate checks on exact D2 or valid evidence per policy. Artifact identity is part of scope.

## 28. Anti-Patterns to Avoid When Using a Control Checklist

| Anti-pattern | Why wrong or harmful | How to handle |
|---|---|---|
| Many checked boxes equals secure | Checkbox count ignores impact and effectiveness | Risk/control/test/evidence linkage |
| Only `Yes/No` | Loses missing-data and N/A states | PASS/FAIL/INCOMPLETE/UNTESTED/N/A |
| Asking "do we have a tool?" | Does not test behavior | Positive/negative/end-to-end tests |
| Not writing criteria | Unclear what PASS means | Expected/observed, acceptance criteria |
| Undefined asset population | Hard-to-see assets vanish | Independent inventory/reconciliation |
| Dropping scanner ERROR from denominator | Artificial 100% coverage | Keep error/incomplete in required population |
| Skipped tests counted PASS | Security requirement untested | Required test list and missing status |
| `N/A` rows without rationale | Easily masks gaps | Approval/revision/accessibility review |
| Policy screenshot instead of runtime test | Effective behavior may differ | Runtime readback and negative checks |
| Testing only API happy paths | Misses authorization/trust boundary bypasses | Negative/abuse-case matrix |
| Accepting 404 from nonexistent object | False-positive control PASS | Positive controls and fixture validity |
| 150 rules = full detection coverage | Source/routing/scenarios may fail | Threat-to-source-to-alert validation |
| 0 incidents = effective | Could be under-detection | Source health and controlled drills |
| Backup completed = recoverability | Keys/schemas/queues may break | RTO/RPO/MBCO/restore integrity |
| Merge PR = finding fixed | Production may still run old image | Exact deploy/readback and retest |
| Scan PASS = zero vulnerabilities | Known checks/coverage limited | Scoped conclusion, threat review |
| Signed artifact = secure artifact | Signature does not test business logic | SAST/SCA/authz/behavior tests |
| Testing D1 to approve D2 | Wrong artifact identity | Pin digests and versioned evidence |
| Approved exception = PASS | Technical requirement still unmet | Separate technical outcome/treatment |
| Auto-renewing exceptions | Temporary becomes permanent | New risk review/authority/expiry |
| Ordinal risk scores treated as probability | Addition/subtraction lacks model | Explain ranking and limits |
| Ignoring common-mode failures | Controls share IdP/KMS/logging dependencies | Dependency/threat-path cross-checks |
| One end-of-period screenshot for whole period | Hides prior downtime or drift | Period evidence and history |
| Reviewer also self-grants risk acceptance | Conflict of interest | SoD, proper authority, and audit trail |
| Counting only PASS control numbers | Critical FAILs hidden | Segmentation and non-compensatory blockers |
| Discarding raw evidence | Cannot audit/recalculate | Restricted evidence manifest |
| Raw evidence contains tokens/PII | Checklist adds exposure | Redact, access controls, retention |
| Unrepresentative sample extrapolated | False assurance | Method and scope limitations |
| Dashboard shows numbers without owners | Drives no remediation | Action, deadline, retest |
| Closing tickets without verifying effective state | Risk remains | Verified remediation evidence |
| Not revalidating after change | Old PASS goes stale | Reassessment triggers |
| Measuring every metric without decisions | Measurement debt | Goal–Question–Metric–Action |
| Using checklist as legal certification | Compliance obligations differ | Applicability/authorized review |

## 29. Summary: The Control Checklist Connects Continuous Security Assurance

An effective **Control Checklist** is not a list of "done" boxes, but a system of **evidenced, criteria-backed questions** evaluating from design/implementation through operating effectiveness, risk treatment, and verified remediation.

For the **SECURITY_SECURITY_ASSURANCE** module, the chain to preserve is:

```text
Business/security objective and material risk
  → Applicable requirement and control
  → Asset/identity/data/period scope
  → Checklist criterion and test method
  → Raw evidence, validity and data health
  → PASS / FAIL / INCOMPLETE / UNTESTED / N/A
  → Scoped assurance conclusion + material limitations
  → Risk decision, authorized exception or remediation
  → Effective-state retest and audit record
  → Continuous monitoring and change-triggered reassessment
```

### 29.1. Seven Principles to Remember

1. **Start from risks and objectives:** never create checkboxes just to pad control counts.
2. **Verify what the control must achieve:** never equate policy/tool/backup job existence with effective controls.
3. **Keep scope and denominators honest:** applicable units, environment, artifact, identity, and period clear; missing sources never become PASS.
4. **Evaluate with valid tests:** positive/negative/failure cases where appropriate, expected and observed backed by raw evidence.
5. **Never let accepted risk rewrite technical reality:** a FAIL finding stays FAIL; treatment is a separate, authorized state.
6. **Never let averages hide material gaps:** critical assets, sensitive data, privileged access, and recovery scenarios require stratification.
7. **Close the loop after assessment:** owner, remediation, valid retest, evidence freshness, audit history, and reassessment after changes.

### 29.2. Final Question Before Signing Off a Checklist

> "If this control **fails to operate properly**, are our evidence and tests capable of detecting that within the **concluded scope, period, and risk**? If not, what must be reported as unknown and who is accountable for testing further?"

If you can answer that question for critical controls, the checklist has become **a substantive part of the security assurance program**, rather than a formalistic form.

**Conclusion:** A mature Security Assurance system must be able to **prove which controls pass within tested scope, see which controls fail, disclose what lacks sufficient evidence, and route findings to the right owners until verified fixed**. The Control Checklist is the tool that summarizes and sustains that verification loop **continuously across development and operations**.
