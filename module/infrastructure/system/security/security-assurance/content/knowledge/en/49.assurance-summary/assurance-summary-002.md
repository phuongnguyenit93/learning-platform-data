# Risk-to-Evidence Flow: Connecting Risks, Controls, and Evidence in Security Assurance

An engineering team reports: "The system has MFA deployed, runs daily vulnerability scans, and has 15 pages of audit evidence; therefore the risk is controlled." The reviewer asks further: **Which access paths does MFA protect? How many assets does the vulnerability scan cover? Which requirement does the evidence attach to? Which risks remain? Who verified the results and when must they be re-evaluated?** Without answers to those questions, many artifacts can create an impression of safety without forming a substantiated assurance conclusion.

**The risk-to-evidence flow** is a method for organizing a verifiable chain of reasoning: **which risk needs governance → which security objective must be met → which requirements and security controls address the risk → which checks evaluate effectiveness → which evidence is collected → which conclusion is permitted → what decisions and improvements follow**. It is not a strictly one-way linear process: a new finding can alter a risk assessment; an architecture change can invalidate prior evidence; a retest can lead to closing a finding while still requiring monitoring of residual risk.

This lesson belongs to the **Security Assurance Summary** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's overarching goal is **building an evidence-based approach to evaluating whether a system meets security objectives**, from risk analysis, requirements, and security controls to testing, auditing, remediating findings, and organizing continuous security assurance in development and operations. This summary lesson helps learners assemble those activities into an **evidence-driven decision system**, rather than disconnected checklists.

After studying this lesson, you can draw a risk–requirement–control–test–evidence–claim traceability graph, write a scoped security risk scenario, design a reproducible evidence set, distinguish control failure from an evidence gap, formulate PASS/FAIL/INCONCLUSIVE conclusions within scope, link findings and remediation, and identify triggers requiring reassessment over time.

## 1. Big Picture: Risk → Objective → Requirement → Control → Test → Evidence → Decision

~~~mermaid
flowchart TD
    B["Business process, assets, data, trust boundaries"] --> R["Risk scenario / threat / exposure"]
    R --> O["Security objective: what must be protected"]
    O --> Q["Requirement / acceptance criterion / policy version"]
    Q --> C["Control design and effective implementation"]
    C --> T["Test method / scope / expected outcome"]
    T --> E["Raw evidence + provenance + observed result"]
    E --> V["Control verdict: PASS / FAIL / INCONCLUSIVE"]
    V --> A["Assurance claim + warrant + limitations"]
    R --> K["Risk assessment / impact / likelihood"]
    V --> K
    A --> D["Risk owner and release/operate decision"]
    K --> D
    D --> F["Finding / mitigation / exception / remediation"]
    F --> X["Change + retest + verified residual risk"]
    X --> V
    X --> M["Continuous monitoring / event-driven reassessment"]
    M --> R
    M --> E
~~~

This diagram is a **conceptual model**, not forcing every organization into a single toolset. Different GRC platforms, ticketing systems, GitOps, CI/CD, log warehouses, and evidence vaults can be used. The invariant that must be preserved is **relationship traceability and decision quality**.

A sound flow supports inspection in both directions:

- **Top-down from risk to evidence:** Which controls address this risk? Which tests and evidence confirm effectiveness? Which assumptions remain unproven?
- **Bottom-up from evidence to risk:** Where did this artifact originate, which control does it evaluate, over what scope, and which risk assessment or assurance claim can it alter?

**A piece of evidence carries no inherent assurance meaning** until tied to appropriate criteria and reasoning. Conversely, **a risk score is not by itself evidence that a control is missing**.

## 2. Distinguishing Objects to Avoid "Same Word, Multiple Meanings"

| Object | Question it answers | Short example | Do not confuse with |
|---|---|---|---|
| **Asset / business process** | What has value and lies in scope? | Invoice service, tenant data, KMS, IdP. | A finding or a threat. |
| **Threat scenario** | What adverse event could occur, via which path? | Tenant A user reads tenant B data. | Proof that an incident has occurred. |
| **Risk** | What consequence/likelihood does that scenario have in context? | Invoice disclosure and data protection liability. | Merely a CVE or scanner severity. |
| **Security objective** | What prevention, detection, or recovery goal? | No unauthorized cross-tenant access. | A specific tool or setting. |
| **Requirement** | What testable condition, source, and version? | Every invoice API must verify ownership. | A promise that "the app is secure." |
| **Control** | Which technical/procedural measure meets the requirement? | Server-side authorization on every read. | Merely writing a design doc. |
| **Test / assessment** | Which method tests which condition? | Negative cross-tenant API tests. | Whole-system reality if only sampled. |
| **Evidence** | Which observed facts have source and timestamp? | Test request/response, policy export. | An absolute PASS conclusion. |
| **Finding** | What deviation was evaluated and recorded? | Two endpoints return wrong-tenant data. | Risk acceptance or completed remediation. |
| **Assurance claim** | What defensible conclusion based on grounds/warrant? | Tested paths block cross-tenant access. | "Zero vulnerabilities in all cases." |
| **Risk decision** | Who authorizes, mandates fixes, restricts, or accepts what? | Block release until fixed and retested. | Technical test results. |
| **Residual risk** | What risk remains after evaluated controls? | Potential authz errors on untested paths. | Planned target risk. |

In a real project, these objects typically have **many-to-many** relationships: one control can reduce multiple risk scenarios; one risk has multiple controls; one test can evaluate multiple control criteria; one evidence item can be reused, but **only within the scope it genuinely supports**.

## 3. Starting Point: Business Context and Verifiable Scope

A risk assessment starts from context, not an alert list. Identify services, data types, users, vendors, environments, assets, administrative privileges, and dependencies. Omitting an asset from inventory can accidentally make control coverage reports look better than reality.

### 3.1. Scoping Questions

1. Which business processes does the service support? What does losing confidentiality, integrity, availability, or recoverability lead to?
2. Which personal data, transactions, invoices, secrets, or critical assets does the system handle?
3. Which cloud accounts, clusters, regions, tenants, machine accounts, and vendor accounts are in scope?
4. Which flows cross a trust boundary? Are there direct accesses, break-glass paths, background jobs, or admin support paths?
5. Do components outside tool visibility still affect the claim?
6. Are we assessing at **point in time T** or assuring a **period**?
7. Are there applicable laws, contracts, policies, or standards requiring verification against the exact source and version?

### 3.2. Separating Two Populations

- **Target population:** all objects to which the requirement applies.
- **Assessed population:** the portion evaluated with qualifying evidence.

For example, there are 120 production workloads, but the scanner only reads 100. One cannot conclude "100% of workloads pass" if 100/100 scanned pass; **the 20 workloads lacking evidence remain in the target population**. Missing evidence does not automatically prove FAIL, nor can it be treated as PASS.

### 3.3. Artifact to Create

A **Scope Register** with stable asset IDs, owner, environment, data sensitivity, business service, trust boundary, `last_verified_at`, inventory source, and completeness status. If inventory is assumed or unreconciled, note that explicitly before calculating other metrics.

## 4. Risk Discovery: Writing Risk Scenarios Instead of Just Assigning Scores

A risk record should state **cause/condition, threat actor or accidental event, impact path, asset, adverse outcome, and impact on security objectives**.

### 4.1. Risk Statement Template

~~~text
Because [actor/event] can exploit [condition/vulnerability/control gap]
via [attack/operational path] on [assets and trust boundary],
leading to [undesired event] and causing [impact] to [business/data scope].
~~~

**Weak example:** "API authorization: Critical."

**Evaluatable example:** "A tenant A user can send an invoice retrieval request via an API endpoint lacking server-side ownership checks, receive data belonging to tenant B, and cause customer data confidentiality loss across affected endpoints."

**Unsubstantiated example:** "The backup system will definitely lose data because no restore test was run."

**More accurate phrasing:** "When recovery is needed after KMS rotation, there is a risk backups fail to decrypt or fail recovery objectives due to lacking sufficiently recent restore/decrypt evidence; recoverability is currently INCONCLUSIVE."

### 4.2. Sources of Risk Discovery

- Threat modeling across data flows, trust boundaries, and misuse cases.
- Findings from security testing, vulnerabilities, penetration testing, or configuration reviews.
- Audit observations, incidents, near misses, and relevant threat intelligence.
- Change/release impact analysis, vendor/dependency changes, and exception backlogs.
- Business Impact Analysis, resilience tests, and recovery time assumptions.
- Evidence pipeline gaps such as lost logs or incomplete inventory.

Risk discovery is a **reasoned hypothesis to test**, not a conclusion that an attack occurred. A finding has a test proving control failure; an occurred incident requires separate evidence of events and impact.

## 5. Assessing Risk: Likelihood, Impact, and Uncertainty

Risk depends on more than vulnerability severity. Examine **reachability, exposure, attacker prerequisites, asset value, recoverability, existing controls, and threat context**.

### 5.1. Illustrative 5×5 Scale in This Lesson

| Level | Likelihood — illustrative interpretation | Impact — illustrative interpretation |
|---|---|---|
| **1** | Path very constrained under known conditions. | Localized impact, easy to recover. |
| **2** | Unlikely; multiple conditions or effective protections exist. | Minor impact, non-widespread. |
| **3** | Scenario plausible; some conditions already present. | Significant impact to a function/dataset. |
| **4** | Favorable exposure, clear control gap, or easily executed path. | Major disruption or sensitive data exposure. |
| **5** | Active/very high likelihood per context and evidence. | Very severe, widespread, or hard-to-recover incident. |

**This scale is an illustrative model**, not a universal standard. **L × I** can prioritize discussion, but multiplying two ordinal levels **does not produce attack probability or expected monetary loss**. If the organization uses FAIR, loss quantification, or another risk method, follow approved definitions and data sources.

### 5.2. Four Fields to Separate

| Field | Meaning | What to record when evidence is insufficient? |
|---|---|---|
| **Inherent risk** | Prior to controls considered under the method. | Estimate with rationale/assumptions. |
| **Current risk** | Present risk after verified operating controls. | Provisional, with confidence and unknowns. |
| **Projected target risk** | Expected if treatment completes effectively. | Estimate; clearly mark NOT_VERIFIED. |
| **Verified residual risk** | Reassessed risk after remediation/retest. | NOT_ASSESSED until new evidence arrives. |

An unimplemented action plan **does not reduce current risk**; a signed risk acceptance **does not turn a control FAIL into PASS**. High confidence in a properly scoped test does not mean high confidence across the whole fleet or months of history.

## 6. From Risk to Security Objective

A security objective states clearly **what must be assured**. It is sufficiently technology-agnostic to evaluate multiple solutions.

For example, with cross-tenant access risk:

- **RISK-AUTH-01:** tenant A customer can read tenant B's invoices.
- **Objective SEC-OBJ-01:** protect confidentiality and authorization boundaries between tenants.
- **Avoid using as objective:** "Deploy a new authorization middleware," because that is only a **solution**, not an objective.
- **More measurable objective:** "Every invoice retrieval must have authenticated identity, permission, and valid tenant ownership binding; invalid paths are denied and audited per requirement."

Another risk regarding audit logs could have the objective "ability to detect and investigate critical data access." Multiple controls may support one objective; define the **outcome required**, not just a tool name.

### 6.1. Linking CIA and Other Properties

- **Confidentiality:** prevent unauthorized reading of customer data.
- **Integrity:** prevent unauthorized or undetected modification of invoices/transactions.
- **Availability:** system serves within SLO and reduces downtime.
- **Authenticity/accountability:** actor is verifiable, actions leave a trace.
- **Recoverability:** recoverable within appropriate RTO/RPO and security posture.
- **Privacy obligations:** data processed per applicable purpose and obligations.

Avoid writing every objective as "good security" because verifiable criteria cannot be designed from it.

## 7. From Objective to Requirement with Acceptance Criteria

**Requirements** turn an objective into an **evaluatable condition**, with source, version, scope, and authority.

| Objective | Illustrative requirement | Evidence/evaluation condition |
|---|---|---|
| Tenant isolation. | **REQ-AUTH-01:** every API reading/modifying invoices must check server-side authorization binding the resource to the principal's tenant. | Endpoint inventory + positive/negative tests in scope. |
| Protect stored data. | **REQ-DATA-02:** invoices must not be readable anonymously in production. | Effective bucket/access policy and anonymous-deny tests. |
| Least privilege. | **REQ-IAM-03:** service identities hold only effective permissions fit for duty; exceptions must be governed. | Principal inventory, policy export, and allowed/denied action tests. |
| Auditability. | **REQ-LOG-04:** critical admin events must reach protected log storage within published latency/retention criteria. | Source event → collector → SIEM test, coverage, and retention evidence. |
| Recoverability. | **REQ-DR-05:** backups/keys and restore procedures meet RTO/RPO defined from BIA. | Restore/decrypt rehearsal, integrity, and timing records. |

These REQ IDs are **lesson examples**. When applying external standards or obligations, store **source document/version, applicability, and nonconformity handling authority**. An internal decision does not self-waive laws or contracts.

### 7.1. Writing Falsifiable Criteria

**Weak:** "IAM must be sufficiently secure."

**Testable:** "For identities in the production inventory, actions outside each role's allowlist must be denied at effective permissions and/or policy enforcement per criteria, including defined support/break-glass paths."

Good criteria include a negative condition: **which behaviors, if successful, prove the control FAILs**. This enables proper test design and avoids arbitrary post-hoc interpretation.

## 8. From Requirement to Control: Design and Operation

A control is not merely a written policy; specify **how it works and the assumptions under which it protects against the exact risk**.

| Control class | Illustration | What must be proven |
|---|---|---|
| **Preventive** | Server-side resource authorization; block public buckets; MFA. | Unauthorized paths blocked in scope. |
| **Detective** | Audit logs, alert on privilege escalation, EDR. | Required events generated, received, and handled. |
| **Corrective** | Revoke access, remediation workflow, patch/restore. | Action actually fixes state and is retested. |
| **Recovery** | Backups, immutable copies, DR failover. | Data/service recoverable under test conditions. |
| **Administrative/governance** | Access reviews, change approval, risk acceptance. | Decisions proper and enforced; do not self-prove technical effectiveness. |
| **Compensating** | Bastion MFA + block direct access for legacy system. | Risk objective reduced via tests, constraints, and permitted usage authority. |

### 8.1. Distinguishing Three Verification Levels

1. **Control designed:** design aims at objective; assumptions and dependency paths reviewed.
2. **Control implemented:** config/code/process actually deployed across scope.
3. **Control operating effectively:** control performs properly per tests within assessed scope and period.

A merged PR supports changing source code; a screenshot of a rule **enabled** supports configuration existence; neither suffices to prove effective runtime behavior.

### 8.2. Defense in Depth Without Arbitrary PASS Addition

For example, a WAF blocking one request pattern does not replace server-side tenant authorization if the requirement mandates ownership checks in the application. A WAF can reduce risk across a set of attack paths, but bypasses, error handling, and cases unseen by the WAF must be evaluated. Never assume **two weak controls add up to one strong control** without justification.

## 9. From Control to Test: Designing Valid Checks

Test quality determines whether evidence truly supports a claim. State clearly **the claim to prove, scope, preconditions, expected, and actual outcome**.

### 9.1. Test Matrix for a SaaS Application

| Test ID | Control/requirement | Method / period | Expected | When does it FAIL? |
|---|---|---|---|---|
| **T-AUTH-01** | CTRL-AUTH-01 / REQ-AUTH-01 | Authenticated tenant A requests A's invoice. | Business PASS, returns correct resource. | Legitimate flow blocked or wrong data. |
| **T-AUTH-02** | CTRL-AUTH-01 / REQ-AUTH-01 | Tenant A requests B's invoice, with safe test data. | Deny; no B data leaked. | Returns data or performs unauthorized action. |
| **T-DATA-03** | CTRL-DATA-02 / REQ-DATA-02 | Anonymous read on test object in appropriate production-like scope. | Deny per policy. | Anonymous GET permitted. |
| **T-IAM-04** | CTRL-IAM-03 / REQ-IAM-03 | Effective service role: allowed/denied operations. | Needed business PASS; out-of-scope DENY. | Wildcard allows out-of-scope operations. |
| **T-LOG-05** | CTRL-LOG-04 / REQ-LOG-04 | Synthetic audit event from source to SIEM. | Complete attributes, timely delivery, searchable. | Event at source fails to reach destination per criteria. |
| **T-DR-06** | CTRL-DR-05 / REQ-DR-05 | Restore/decrypt backup test. | Data integrity, key access, recovery time meet targets. | Restore fails or exceeds published criteria. |

### 9.2. Required Attributes of a Test Record

- Test ID, method version, tester/collector, authorization for testing.
- Source revision/image digest/config version, asset IDs, environment, and timestamp.
- Inputs use permitted test data; avoid real customer data unnecessarily.
- Expected/actual outcomes, PASS/FAIL/SKIP/ERROR/INCONCLUSIVE.
- Coverage: how much of target population, which paths untested.
- Raw result reference, timestamp, tool version, and limitations.
- Reviewer explanation of whether the test sufficiently represents production/period.

**SKIP or ERROR must never auto-record as PASS**. A test PASSing on staging with different IAM/tenant routing from production may only partially support a claim and requires environment delta evaluation.

## 10. From Test to Evidence: Data Must Have Source, Scope, and Time

**Evidence** is information collected from observations, configurations, behavior, logs, tests, approvals, or relevant documents. Good evidence is not just many files; it must be **relevant, authentic, complete, timely, integrity-protected, and explainable**.

### 10.1. A Standardized Evidence Manifest

| Field | Meaning |
|---|---|
| **evidence_id** | Stable ID to link control/test/finding. |
| **source_system/resource_locator** | Which source, tenant/account/region/asset. |
| **observed_at / collected_at_utc** | When state occurred and when data was exported. |
| **collector_id / test_run / tool_version** | Who, with what, and under what permissions facts were collected. |
| **scope / population / coverage** | Which objects were tested, which were not. |
| **method / inputs / expected / actual** | Reproducibility of test and understanding of outcome. |
| **raw_artifact_ref** | Location of protected original artifact. |
| **normalization / derived_ref** | Transformations, filters, query version. |
| **digest / object version** | Indicator to detect tampering after locking. |
| **classification / retention** | Viewing rights and retention period per policy. |
| **reviewer / limitations** | Reviewer and boundaries of inference. |

### 10.2. Provenance Differs from "File Has a Hash"

A CSV file missing 20 cloud accounts still has a valid SHA-256 hash. A hash detects file modification **after a trusted checkpoint**; it does not verify the scanner exported completely, prove the collector had sufficient permissions, or establish content truth.

To check **completeness**, compare asset inventory, API pagination, error codes, access scopes, event source/collector health, and filtered records. To check **timeliness**, compare snapshots against change events after capture time. To check **authenticity**, examine source identity, pipeline trust, and audit trail.

### 10.3. Protecting Evidence Itself

Security evidence can contain network diagrams, access paths, vulnerability details, personal data, and privileged accounts. Apply **least privilege, classification, encryption, versioning/immutable storage where appropriate, retention, and access auditing**. Never paste plaintext secrets, tokens, or private keys into tickets/reports.

## 11. From Evidence to Assurance Claim: Grounds, Warrant, and Limitation

A **claim** is what the organization wants to assert. **Grounds/evidence** are supporting facts. **Warrant** is the rule explaining **why evidence leads to the claim**. **Backing** reinforces the warrant using methodology/architecture/requirements; **assumptions, qualifier, and defeaters** indicate boundaries and conditions that could invalidate the argument.

### 11.1. Example of a Bounded Argument

- **Claim:** In API version R, the two tested invoice retrieval paths **no longer return another tenant's invoices** at the time of retest.
- **Grounds:** T-AUTH-02 run on image digest H, effective route map, request/response of both endpoints across multiple test tenant pairs.
- **Warrant:** If the server authenticates the principal and checks resource ownership on the applicable handler path, negative tests with valid test accounts/data reflect active enforcement on the tested paths.
- **Backing:** Implementation review, route inventory, policy checks, and approved test method.
- **Assumptions:** Runtime artifact matches digest H; no other bypass path exists in scope; test identity/tenant mapping is accurate.
- **Defeaters:** New endpoint, different tenant routing, role bypass, emergency config, or untested token/session path.
- **Qualifier:** PASS on tested path set at checkpoint T; **insufficient to conclude the entire system is permanently secure**.

### 11.2. Assurance Case Structure

~~~mermaid
flowchart TD
    G["Goal / Claim: control passes within scope"] --> STR["Strategy: separate access paths and conditions"]
    STR --> S1["Subclaim 1: endpoint inventory is complete"]
    STR --> S2["Subclaim 2: unauthorized requests are denied"]
    STR --> S3["Subclaim 3: legitimate requests still succeed"]
    STR --> S4["Subclaim 4: deployment matches tested artifact"]
    S1 --> E1["Route inventory + reconciliation"]
    S2 --> E2["Negative test evidence"]
    S3 --> E3["Positive regression evidence"]
    S4 --> E4["Observed digest + approval"]
    A["Assumptions, warrant, backing, and rebuttals"] --> G
~~~

A screenshot reading "200 tests passed" only supports a claim if the 200 tests are **sufficiently relevant and under valid conditions**. When inventory is incomplete, the claim about all endpoints may be **INCONCLUSIVE** even though tested paths all PASS.

## 12. Four Verdicts to Use Properly: PASS, FAIL, INCONCLUSIVE, and NOT_APPLICABLE

| Verdict | When to use | Example |
|---|---|---|
| **PASS** | Sufficient-quality evidence within scope/time proves criterion is met. | Unauthorized requests blocked on all reconciled in-scope endpoints; test valid. |
| **FAIL** | Reliable evidence indicates an applicable criterion is not met. | Test returns tenant B data to tenant A. |
| **INCONCLUSIVE** | Insufficient evidence, missing coverage, broken source, unrepresentative test, or unclear claim. | Collector lacks permission to read new account; cannot verify audit logs. |
| **NOT_APPLICABLE** | Requirement does not apply per verified source and scope, with rationale. | Rule for a data type confirmed absent from the service under review. |

### 12.1. Fallacies to Prohibit

- "No alerts seen" **does not mean** "no attacks" if logging/coverage is missing.
- "No vulnerabilities found" **does not mean** "no flaws" beyond scanner limits.
- "Exception approved" **does not mean** the original control PASSes.
- "Risk score lowered" **does not mean** remediation is complete.
- "Change approved" **does not mean** runtime is right or post-deploy tests PASS.
- "Vendor has an audit report" **does not mean** customer tenant configuration was checked.
- "Backups exist" **does not mean** restore meets RTO/RPO.

When concluding evidence is missing, **INCONCLUSIVE is a useful finding**. It must drive requests for additional collection, an owner, and a deadline/escalation—never folded into green to polish KPIs.

## 13. How Is a Risk Assessment Updated from Evidence?

The flow does not stop at PASS/FAIL. New evidence can shift **likelihood, impact, control effectiveness, confidence, or scope**. This is the risk-to-evidence-to-risk feedback loop.

### 13.1. Checkpoint Example

| Checkpoint | New evidence | Risk interpretation |
|---|---|---|
| **T0: initial discovery** | Threat model suspects missing tenant authorization on API. | Risk scenario open; exposure/likelihood provisional. |
| **T1: initial test** | Negative test shows 2 endpoints return cross-tenant data. | Control FAIL confirmed on tested paths; priority increases per data and access. |
| **T2: containment** | Affected routes safely disabled temporarily; gateway deny tests pass. | Exposure reduced in scope if verified; root cause not fixed. |
| **T3: permanent fix** | New code deployed via approved release; route tests PASS. | Current risk/control effectiveness can be reassessed per scope and artifact. |
| **T4: independent retest** | Full route inventory reconciled; negative/positive tests and audit events PASS. | Basis for VERIFIED_CLOSED on finding per criteria; residual risk requires owner review. |
| **T5: service expands** | New region or endpoint, identity policy changes. | Re-evaluate assumptions and applicability; do not retain old PASS for new scope. |

### 13.2. Do Not Use Score as a "Fixed" Button

A scenario projected from 20 Critical down to 10 High after a fix **should not be reported as currently High** before the action is complete. After retest, the risk owner may assess residual risk differently from projections based on evidence. Preserve **original score, method version, rationale, reassessed_at, evidence IDs, and approval**.

## 14. End-to-End Case Study: From Cross-Tenant Risk to Verified Evidence

Consider the hypothetical SaaS platform **Orchid Invoice**, where multiple customers share an API application. The objective is tenant data isolation. Engineering plans to release a new invoice viewing feature.

### 14.1. Step A — Identify Assets and Risks

- **ASSET-01:** Production Invoice API, with invoice GET endpoint.
- **ASSET-02:** Invoice database, containing contact data and invoices across tenants.
- **ASSET-03:** IdP/authorization service.
- **ASSET-04:** Gateway/WAF.
- **ASSET-05:** Audit log pipeline.
- **RISK-01:** Tenant A user retrieves tenant B invoice due to missing server-side ownership check.
- **Threat context:** API reachable from Internet after authentication; attacker needs a valid account but no tenant B privileges.

Initially without evidence: unclear which endpoints lack checks, full route inventory unknown. Risk assessment is **PROVISIONAL**, not asserting a breach occurred.

### 14.2. Step B — Security Objective and Requirements

| Object | ID | Description |
|---|---|---|
| Security objective | OBJ-TENANT-01 | Invoice data accessed only by authorized tenant/role. |
| Requirement | REQ-TENANT-01 | Every API retrieving invoices must check ownership server-side. |
| Control | CTRL-TENANT-01 | Authorization enforcement at service/data access layer. |
| Supporting control | CTRL-LOG-02 | Audit log access and deny events per defined scope. |
| Test | TEST-AUTH-NEG-01 | Cross-tenant request must return deny, not invoice B. |
| Test | TEST-AUTH-POS-01 | Legitimate tenant can still view own invoice. |
| Test | TEST-LOG-01 | Audit event from API to SIEM is retrievable. |

### 14.3. Step C — Initial Evidence and Finding

Suppose T0 tests 6 endpoints: **2 endpoints fail to deny cross-tenant requests**; 4 endpoints handle properly in tests. Testing uses synthetic data and two authorized tenant accounts.

**Evidence:** request IDs, image digest, tested-version endpoint inventory, redacted actual responses, tester, timestamp, tool version, CI run, and raw artifact link.

**Proper conclusion:** CTRL-TENANT-01 **FAILs on the two verified paths**. Insufficient basis to claim every endpoint is broken or the whole application was compromised. **Finding FIND-TENANT-01** is opened; risk exposure is reassessed and containment chosen where appropriate.

**Wrong conclusion:** "4/6 endpoints PASS, so 67% of the system is secure"; endpoints are not equal in sensitivity, and a single cross-tenant data read path can be a blocking failure.

### 14.4. Step D — Risk Treatment and Release Decision

| Axis | Decision/action |
|---|---|
| **Immediate containment** | Restrict/temporarily disable both flawed paths via authorized change; check negative deny and legitimate flows. |
| **Permanent remediation** | Add server-side ownership authorization to routes, not just a WAF rule. |
| **Test expansion** | Reconcile API inventory, multiple tenant pairs, roles, tokens, service/admin paths. |
| **Operational safeguards** | Audit logging, alerts, and incident triage if access logs indicate suspected exploitation. |
| **Release gate** | NO GO for scopes still FAILing when mandatory authorization requirement is unmet. |
| **Authority** | Security reviewer verifies control, change/release authority approves deploy, risk owner decides risk within limits. |
| **Residual risk** | Reassess after verified remediation; do not auto-mark "Accepted" without authorized decision. |

If contracts or legal obligations disallow that deviation, an **internal risk acceptance does not alter obligations**. Separate evaluation is needed; never use a waiver as a release shortcut.

### 14.5. Step E — Retest and Final Assurance Claim

After deploying a fix with digest H2:

1. Verify observed runtime image/manifest matches H2 and the right environment.
2. Check inventory of all invoice endpoints defined in scope.
3. Run **negative tests** with different tenant accounts for every protected route.
4. Run **positive tests** ensuring legitimate flows operate.
5. Verify privileged paths, background jobs, support access, and error handling if in scope.
6. Verify audit logs are generated and reach destination per criteria.
7. Reconcile finding, release ID, test runs, evidence digest, reviewer sign-off.
8. Identify remaining assumptions and invalidation conditions.

If all gates pass, one may conclude **"Control passes within recorded scope and retest checkpoint,"** close the finding per process, and update the verified residual assessment. **Do not extrapolate that the system has zero bugs or that all past periods PASSed.**

## 15. Traceability Graph: How to Prevent Broken Links?

A mature assurance system needs **IDs and typed relationship links** rather than solely prose documentation.

~~~mermaid
flowchart LR
    R["RISK-01"] -->|threatens| O["OBJ-TENANT-01"]
    O -->|specified_by| Q["REQ-TENANT-01"]
    Q -->|implemented_by| C["CTRL-TENANT-01"]
    C -->|tested_by| T["TEST-AUTH-NEG-01"]
    T -->|produces| E["EVID-AUTH-01"]
    E -->|supports/contradicts| V["VERDICT-CTRL-01"]
    V -->|informs| F["FIND-TENANT-01"]
    F -->|addressed_by| A["ACTION-TENANT-01"]
    A -->|verified_by| RT["RETEST-TENANT-02"]
    RT -->|updates| V
    V -->|feeds| R
~~~

### 15.1. Relationships to Standardize

| Edge | Meaning | Example |
|---|---|---|
| **threatens** | Risk threatens objective or asset. | RISK-01 threatens OBJ-TENANT-01. |
| **specified_by** | Objective specified by requirement. | OBJ-TENANT-01 specified_by REQ-TENANT-01. |
| **implemented_by** | Requirement implemented by control. | REQ-TENANT-01 implemented_by CTRL-TENANT-01. |
| **tested_by** | Control/requirement tested by test. | CTRL-TENANT-01 tested_by TEST-AUTH-NEG-01. |
| **produces** | Test/collector produces evidence. | TEST-AUTH-NEG-01 produces EVID-AUTH-01. |
| **supports / contradicts** | Evidence supports or refutes claim in scope. | Test FAIL contradicts claim of enforcement. |
| **detected_as** | Control gap recorded as finding. | CTRL-TENANT-01 detected_as FIND-TENANT-01. |
| **addressed_by** | Finding/risk addressed by action. | FIND-TENANT-01 addressed_by ACT-TENANT-01. |
| **verified_by** | Action/fix verified by retest. | ACT-TENANT-01 verified_by RETEST-TENANT-02. |
| **accepted_by / authorized_by** | Risk decision or exception has decision-maker. | RISK-01 accepted_by DEC-RISK-01 if present. |

From a risk, an assessor must be able to reach the evidence; from a piece of evidence, it must be clear **which conclusion it supports**. Design relationships as many-to-many and versioned so editing one control ID does not erase historical traces.

### 15.2. Consistency Rules

- No evidence may PASS a control unless attached to an appropriate **test/assessment method and scope**.
- Do not close a finding solely because an action ticket is **DONE** when the required retest is missing.
- Do not mark a risk ACCEPTED when **risk decision/authority/expiry** is absent.
- Do not use tests on artifact A for claims on artifact B without justification proving representativeness.
- Do not drop a risk from the register because a control lacks an owner or an evidence source lost permissions.
- Do not grant a PASS verdict to the target population if only a small sample exists outside permitted extrapolation criteria.

## 16. Minimal Schema for a Linked Record Set

An organization can use many different tools. The logical table diagram below suffices to picture relationships.

~~~text
RISK(id, scenario, assets, impact, likelihood, confidence,
     owner, assessed_at, risk_method_version, state)
OBJECTIVE(id, statement, business_process, scope)
REQUIREMENT(id, objective_id, source, source_version,
            applicability, criteria)
CONTROL(id, design, owner, implementation_scope, status)
ASSESSMENT(id, control_id, test_id, source_revision,
           population, observed_at, verdict, limitations)
EVIDENCE(id, assessment_id, source, collector, raw_ref,
         digest_ref, collected_at, data_quality, classification)
CLAIM(id, requirement_id, scope, period, warrant,
      backing, assumptions, verdict, reviewer)
FINDING(id, control_id, evidence_ids, severity, opened_at, state)
ACTION(id, finding_id, owner, method, due_at, status)
RETEST(id, action_id, assessment_id, verdict, reviewer)
DECISION(id, risk_id, authority, choice, conditions, expiry, version)

Link tables or typed edges connect many-to-many relationships.
Historical records use versions/time; do not overwrite past verdicts.
~~~

Each table can become a document, ticket, database row, or graph node. State fields may have different names in real tools, but must preserve **semantics**, scope, time, and authority.

### 16.1. Versioning Rule

Risk scoring methods, requirement versions, scanner rules, test methods, source revisions, control implementations, and decisions can all change. Recording only the latest version without history makes it impossible for an auditor to reconstruct why last month's release was permitted.

## 17. Illustrative YAML Example for a Risk-to-Evidence Path

This is a **self-contained learning example**, not a standard schema of ISO/NIST/PCI or any specific GRC tool. Data, IDs, and outcomes are hypothetical. The example intentionally includes a **confirmed control failure** in a narrow scope, an **unverified target remediation**, and a **full-API conclusion still needing evidence**.

~~~yaml
assurance_trace:
  trace_id: "RISK-EVIDENCE-EXAMPLE-002"
  version: "1.0"
  module: "SECURITY_SECURITY_ASSURANCE"
  chapter: "Security Assurance Summary"
  topic: "Risk-to-evidence flow"
  service: "orchid-invoice"
  environment: "production-like-lab"
  assessment_as_of_utc: "2026-11-28T05:00:00Z"

context:
  business_process: "Multi-tenant invoice viewing"
  assets: ["ASSET-01", "ASSET-02", "ASSET-03"]
  data_classification: "CUSTOMER_CONFIDENTIAL"
  target_scope: "All invoice read endpoints and supported identities"
  observed_scope: "Six sampled endpoints, two tenant test accounts"
  scope_reconciled: false
  external_obligations: "APPLICABILITY_REVIEW_REQUIRED"

risk:
  risk_id: "RISK-01"
  scenario: >
    A tenant user may access another tenant's invoice when server-side
    ownership authorization is missing on an affected API route.
  owner: "Customer Data Business Risk Owner"
  assessed_at_utc: "2026-11-28T05:00:00Z"
  methodology_version: "LAB-RISK-5X5-v1"
  current:
    likelihood: 4
    impact: 5
    score: 20
    tier: "CRITICAL"
    confidence: "MEDIUM_FOR_ENTIRE_API_SCOPE"
  projected_target_after_fix:
    likelihood: 2
    impact: 5
    score: 10
    tier: "HIGH"
    status: "NOT_VERIFIED"
  verified_residual:
    status: "NOT_ASSESSED"
    score: null

objective:
  objective_id: "OBJ-TENANT-01"
  statement: "Tenant invoice data must be isolated by authorization"

requirement:
  requirement_id: "REQ-TENANT-01"
  source: "INTERNAL-SECURITY-STANDARD-EXAMPLE"
  source_version: "v1"
  applicability: "IN_SCOPE"
  criterion: >
    Every invoice-read path must enforce server-side resource ownership
    for the authenticated principal and tenant.

control:
  control_id: "CTRL-TENANT-01"
  owner: "Application Security Owner"
  design: "Per-resource ownership enforcement in invoice service"
  implementation_claim: "DEPLOYED_BUT_INEFFECTIVE_ON_SAMPLED_PATHS"
  operating_effectiveness: "FAIL_ON_CONFIRMED_PATHS"

assessment:
  assessment_id: "ASSESS-TENANT-01"
  method_version: "NEGATIVE-ACCESS-TEST-v2"
  source_artifact_digest_ref: "restricted/assurance-002/image-digest"
  test_population:
    sampled_endpoints: 6
    endpoints_with_confirmed_failure: 2
    total_endpoints: "NOT_RECONCILED"
  performed_at_utc: "2026-11-28T04:00:00Z"
  test_cases:
    - test_id: "TEST-AUTH-NEG-01"
      expected: "Unauthorized cross-tenant read denied"
      actual: "Two tested endpoints returned an unauthorized invoice"
      verdict: "FAIL"
    - test_id: "TEST-AUTH-POS-01"
      expected: "Authorized same-tenant read succeeds"
      actual: "Passed on sampled paths"
      verdict: "PASS_ON_TESTED_SCOPE"

evidence:
  evidence_id: "EVID-AUTH-01"
  produced_by: "ASSESS-TENANT-01"
  raw_ref: "restricted/assurance-002/test-run-001"
  collector: "Security Test Runner"
  source_system: "Authorized lab API endpoint"
  collected_at_utc: "2026-11-28T04:05:00Z"
  completeness: "PARTIAL_ENDPOINT_COVERAGE"
  integrity_ref: "restricted/assurance-002/digests/test-run-001"
  classification: "CONFIDENTIAL"
  limitations:
    - "No assertion of exploitation by real attacker"
    - "No claim about untested endpoints"

claim_and_reasoning:
  claim: "Invoice ownership enforced for the complete API scope"
  claim_verdict: "FAIL_FOR_GLOBAL_REQUIREMENT"
  grounds: ["EVID-AUTH-01"]
  warrant: >
    A successful unauthorized read on an in-scope endpoint contradicts
    the requirement that every invoice-read path enforce ownership.
  backing: ["REQ-TENANT-01", "NEGATIVE-ACCESS-TEST-v2"]
  assumptions:
    - "Test identities and tenant mapping are valid"
    - "Response data belongs to the unauthorized tenant"
  qualifier: "Failure confirmed for two sampled paths"
  unresolved_questions:
    - "Total endpoint population and historical impact"
  reviewed_by: "Security Assurance Reviewer"

finding_and_treatment:
  finding_id: "FIND-TENANT-01"
  state: "OPEN"
  confirmed_control_gap: true
  treatment: "MITIGATE_AND_REMEDIATE"
  containment: "Restrict affected paths under approved change procedure"
  permanent_action: "Enforce ownership across all invoice routes"
  action_owner: "Invoice API Engineering Owner"
  required_retests:
    - "Full route inventory reconciliation"
    - "Cross-tenant deny tests for in-scope routes"
    - "Authorized invoice access regression"
    - "Effective deployment digest check"
  required_retest_status: "PENDING"
  closure_condition: "Independent tests meet all defined criteria"
  risk_acceptance_state: "NOT_APPROVED"

assurance_decision:
  current_control: "FAIL"
  coverage_for_full_api: "INCONCLUSIVE"
  exception_authorization: "NOT_PRESENT"
  verified_remediation: "NOT_YET"
  release_recommendation: "NO_GO_WHILE_MANDATORY_GATE_FAILS"
  authorized_release_decision: "PENDING_CHANGE_AUTHORITY"
  next_assessment_triggers:
    - "authorization-fix-deployed"
    - "new-invoice-route"
    - "tenant-identity-mapping-change"
    - "new-security-finding"

governance:
  evidence_vault: "restricted-security-assurance"
  decision_history_preserved: true
  source_and_method_versions_preserved: true
~~~

### 17.1. Why Can "FAIL" and "INCONCLUSIVE" Both Be True?

- **The requirement "every invoice path must be protected" has FAILed** once at least one in-scope endpoint returns cross-tenant data; scanning everything is unnecessary to confirm a counterexample exists.
- **Assessment coverage of all endpoints remains INCONCLUSIVE** because the route population has not been reconciled. The breadth of the flaw cannot be concluded.
- **Current risk score is an assessment with rationale**, not proof a breach occurred; target after fix is only an estimate.
- **Release recommendation NO-GO** does not replace an authorized decision, but clearly marks a failing mandatory gate.
- **Closure pending** until the control and scope are retested.

This is a key point of the risk-to-evidence flow: **one piece of evidence can refute a universal "all objects pass" statement while remaining insufficient to assert the rate/breadth of failure**.

## 18. When One Risk Has Multiple Controls and Multiple Evidence Sources

Not every risk has a single control. For the risk of losing incident investigation capability, at least three layers may apply:

| Layer | Control | Evidence | Limitations |
|---|---|---|---|
| **Source generation** | App/database emits audit events with right schema, timestamp, and actor. | Source audit event and test generator. | Does not prove event reached SIEM. |
| **Transport/collection** | Agent/collector receives and forwards events within target latency. | Collector health, queue metrics, synthetic trace. | Does not prove all sources are onboarded. |
| **Retention & integrity** | Storage is protected and retained per policy. | Retention policy, object versions, access tests. | A retention setting does not prove no historical gaps. |
| **Detection/response** | Alert rule fires; on-call receives and acts per criteria. | Synthetic alert, ticket/action timeline. | ACK does not prove containment or full investigation. |

A claim of "complete logging all month" requires **historical coverage and pipeline health data**, not just a current synthetic event. If a source event exists but SIEM does not receive it within the defined window, the end-to-end control may FAIL on the tested path. If a source/API is unreachable, the status may be INCONCLUSIVE; distinguishing them drives the right action.

### 18.1. Shared Evidence Does Not Mean Identical Claims

A log event can support "control generates audit" and "incident actor operated" within suitable scope, but **does not automatically prove** all actor actions were logged or alerts were handled. When reusing evidence, keep separate evidence-to-claim links and interpretations.

## 19. Finding → Remediation → Retest: Closing the Loop with Evidence

Security assurance that uncovers issues without driving action is merely reporting. Link findings to a plan and **exit verification criteria**.

~~~mermaid
flowchart TD
    F["Confirmed finding / evidence gap"] --> T["Risk triage + root cause"]
    T --> M["Containment/compensating controls if appropriate"]
    T --> P["Action plan: owner, scope, dependency, due"]
    P --> CH["Change/release approved at exact revision"]
    CH --> DEP["Implementation + execution evidence"]
    DEP --> RET["Independent retest of original requirement"]
    RET --> V{"All acceptance criteria met?"}
    V -->|No| R["Reopen/replan; risk reassessment"]
    R --> P
    V -->|Yes| C["Verified closure + residual risk review"]
    M --> MON["Monitor conditions and expiry"]
    MON --> R
    C --> MON
~~~

### 19.1. States That Must Be Distinguished

- **Finding OPEN:** control unmet or evidence gap awaiting action.
- **Action PLANNED/IN_PROGRESS:** work underway; does not reduce risk without an effective control.
- **Mitigation VERIFIED:** partial exposure reduction tested; may not eliminate root cause.
- **Fix DEPLOYED:** change pushed to runtime; does not equal control PASS.
- **Retest PASS/FAIL/INCONCLUSIVE:** verification result against original criteria.
- **Finding VERIFIED_CLOSED:** closed per policy with sufficient evidence and reviewer sign-off.
- **Risk ACCEPTED_WITH_CONDITIONS:** risk governance decision with authority/expiry, not a fix.
- **External compliance:** separate evaluation; never automatically flips to PASS from an internal waiver.

### 19.2. When Must a Full Retest Occur?

If the root cause is fixed in shared middleware, review route inventory, backward compatibility, and bypass paths; testing one formerly broken endpoint is insufficient if the control objective spans the entire API. Retests must use the **exact deployed artifact, right environment, and permitted test data**.

## 20. Exceptions, Risk Acceptance, and Compliance in the Risk-to-Evidence Flow

A change that cannot be fixed immediately may require a **security exception** if permitted by the requirement source. This requires a separate record: deviation, risk scenario, effective mitigation, scope, owner, authority, expiry, monitoring, and remediation target.

| Axis | Example state | Meaning |
|---|---|---|
| **Original requirement effectiveness** | FAIL | Original control unmet. |
| **Compensating control** | PASS_ON_TESTED_SCOPE | Risk-reducing measure tested, with limitations. |
| **Exception authorization** | ACTIVE_VALID_UNTIL_T | Authorized to operate with deviation under conditions; does not make control PASS. |
| **Risk decision** | ACCEPTED_WITH_CONDITIONS | Authorized entity accepts bounded residual risk. |
| **Permanent fix** | PENDING_RETEST | No evidence yet closing the deviation. |
| **External obligation** | INCONCLUSIVE | Legal/contract requires separate review; never assumed waived. |

A sound register preserves **original finding, original due date, renewal history, accepted risk, and out-of-validity periods**. Do not remove risk from dashboards merely because an exception record exists.

### 20.1. Decision Point May Be NO-GO

When a mandatory requirement FAILs and no valid mechanism permits deviation, an internal risk owner may **lack authority** to allow release or operation contrary to obligations. Paths forward are fixing, reducing scope, changing design, restricting features, or seeking proper regulatory authority—never attaching an "accepted" label to bypass.

## 21. From Evidence to Release/Change Assurance

A security test result only applies to a release if it can be verified **which candidate was tested and which candidate was actually deployed**.

### 21.1. Required Trace Links

~~~text
change_id / release_id
  -> approved source revision
  -> build pipeline run
  -> artifact digest / manifest version
  -> required security test runs
  -> known findings and accepted exceptions
  -> risk/approval decision with conditions
  -> observed production deployment digest
  -> post-change verification results
~~~

If tests ran on digest H1 but H2 is deployed, the decision may require review even if the version tag matches. If deployment expands to a new region/tenant, scope and evidence may no longer be representative. Reapproval triggers and policy-based rollout halts are required.

### 21.2. Pre-Change, Post-Change, and Continuous Evidence

| Timing | Claim under review | Examples |
|---|---|---|
| **Before change** | Scope, baseline, risk, tests, and rollback readiness suffice to consider GO? | IAM diff, current state, integration tests, and approved plan. |
| **During deployment** | Exact artifact/procedure deployed; any drift or errors? | Deployment run, artifact digest, change events, staged rollout. |
| **After change** | Does control operate on the target? | Effective IAM, API negative tests, audit log synthetic checks. |
| **In operations** | Does claim remain valid after new events/threats? | Drift detector, new asset, CVE, exception expiry, alert health. |

**Approval records** are evidence of an authorized decision; they do not automatically prove production PASS. **Post-change retests** provide the evidence needed to assert effectiveness in the new state.

## 22. Third-Party, Audit, and Evidence Outside Your System

A control may be operated by a vendor or depend on an external service. Vendor documentation must be checked for **scope, period, entity, service, customer responsibilities, and exceptions**.

### 22.1. Transparent Responsibility Splitting

For instance, a cloud provider protects physical infrastructure; the customer must still configure bucket access, data classification, KMS policy, and logging per service model. A provider audit report **does not prove** the customer's tenant workload is properly configured.

| Vendor evidence | What it can support | Additional evidence needed |
|---|---|---|
| SOC/assurance report with scope, period, and exceptions. | A set of provider controls evaluated in period. | Customer controls, tenant configuration, shared responsibility mapping. |
| Data processing agreement/subprocessor list. | Agreed obligations and processing scope. | Actual data flows, access rights, changes, and notifications. |
| Vendor statement "encryption enabled." | Published design or feature. | Effective encryption/key ownership for your data. |
| Service availability report. | Uptime per provider methodology. | End-to-end dependencies and actual business RTO/RPO. |
| Vendor pen-test summary. | Reported testing within scope. | Out-of-scope APIs/features/customer configuration. |

If vendor evidence is missing, evaluate **risk uncertainty** and request additions rather than automatically concluding the vendor completely FAILs or PASSes. External obligations must be reviewed against their source, not inferred from a generic "compliant" label.

## 23. Continuous Assurance: When Does Old Evidence Expire?

**Security assurance is not a permanent one-time sign-off.** A PASS conclusion is conditional on **scope, revision, period, assumptions, and data sources**. When these change materially, reassessment is required.

### 23.1. Sample Trigger Catalog

| Event | Affected objects | Review to trigger |
|---|---|---|
| Deploy new version/config. | Tests, artifact binding, IAM, and logging. | Revalidate release gates and effective runtime state. |
| Create new cloud account/region/service. | Inventory, policy applicability, coverage. | Onboard asset, update population, baseline tests. |
| Elevate privileged identity. | Least privilege, approval, and session audit. | Effective permissions, allowed/denied tests, owner decision. |
| Add data category or vendor. | Encryption, privacy, DPA, data flow. | Applicability, supplier controls, and risk reassessment. |
| New CVE/advisory or exploit evidence. | Vulnerability exposure, mitigations. | Asset/component mapping, attack path, and priority. |
| Audit/log collector stops. | Detection claims and evidence quality. | Health checks, synthetic trace, incident triage if needed. |
| Backup/key rotation or failover. | Recoverability, RTO/RPO, DR security. | Restore/decrypt tests and integrity validation. |
| Exception expires or mitigation FAILs. | Authorization/risk treatment. | Reassess, revoke/renew with proper authority, action plan. |
| Finding fixed or recurs. | Control effectiveness, residual risk. | Independent retest, reopen/closure decision. |
| Framework/policy/contract changes. | Requirements and applicability. | Versioned requirements mapping, new gaps/deadlines. |

### 23.2. Self-Monitoring the Evidence Pipeline

If an event source or collector is offline, "no new events" **is not evidence of no changes**. Check heartbeats, API permissions, schema/versions, pagination, late events, dead-letter queues, clock skew, and independent inventory reconciliation sources. Assurance pipelines must report **coverage gaps** instead of staying silently green.

### 23.3. Preserving History Instead of Overwriting

A finding PASSing on day 10 and FAILing on day 15 are two point-in-time states, not contradictory if context changed. Store evidence/decision versions, source timestamps, invalidation causes, owners, and time-to-retest. Never turn past FAIL periods into PASS by keeping only the final status.

## 24. Automation: Turning Traceability into an Executable System

**Collection, linking, schema checks, population reconciliation, and review creation** can be automated, but one should not assume every risk decision should be made automatically without human authority.

~~~mermaid
flowchart LR
    I["Inventory, GRC, risk register"] --> MAP["Requirement/control/risk mapping"]
    S["CI/CD, cloud APIs, IdP, scanners, vendor"] --> COL["Trusted evidence collectors"]
    COL --> Q["Normalize, validate, reconcile"]
    MAP --> V["Rule/test/claim evaluators"]
    Q --> V
    V --> REG["Versioned results + evidence vault"]
    REG --> ACT["Findings, remediation, risk decisions"]
    ACT --> RT["Deploy/retest"]
    RT --> COL
    REG --> DASH["Scope-aware assurance reporting"]
    H["Collector health + trigger monitoring"] --> COL
    H --> V
~~~

### 24.1. What Can Be Checked Automatically

- Risk, objective, requirement, control, test, evidence IDs exist and link properly.
- No PASS when required evidence is missing, stale, or tests are SKIP/ERROR.
- Population reconciliation: in-scope assets are not silently dropped by scanners.
- Approval matches exact artifact digest, scope, risk tier, and expiry.
- Current risk is not auto-replaced by projected target before verification.
- Findings are not marked VERIFIED_CLOSED while retests remain NOT_RUN, FAIL, or INCONCLUSIVE.
- New deployment/region/role triggers required reassessment.
- Evidence source health, collection errors, and missingness are reported.
- Metric contract changes are versioned with audit history.

### 24.2. Pseudocode for Evaluating an Assurance Claim

~~~text
evaluate_claim(claim_id, target_population, assessment_period):
    required_controls = resolve_requirements_and_controls(claim_id)
    observed_population = reconcile_authoritative_inventory(target_population)
    evidence = collect_valid_evidence(required_controls, observed_population)

    if evidence.source_untrusted or evidence.missing_critical_scope:
        return INCONCLUSIVE_WITH_EVIDENCE_GAP

    verdicts = test_and_evaluate_controls(evidence, criteria_version)

    if any_blocking_requirement_contradicted(verdicts):
        return FAIL_WITH_FINDINGS

    if any_required_criterion_unknown_or_untested(verdicts):
        return INCONCLUSIVE_WITH_ACTION_OWNER

    return PASS_FOR_EXPLICIT_SCOPE_AND_PERIOD
~~~

This is a logic description, not production-ready code. In practice, **not every claim has universal "all objects" semantics**, and aggregation must follow defined criteria. One critical error can be a blocker despite a high overall rate; a sample may suffice for a statistical claim but not a universal claim without a valid extrapolation method.

## 25. Right Metrics for Tracking the Risk-to-Evidence Flow

A dashboard can be transparent without a "100% secure" label. Separate control effectiveness, observability, and remediation progress.

| Metric | Question | Pitfalls to avoid |
|---|---|---|
| **Risk scenario coverage** | How many key risks have owners, objectives, controls, and test/evidence plans? | Counting rows does not prove complete risk discovery. |
| **Control assessment coverage** | How many assets/controls are validly assessed in target population? | Dropping unseen/ERROR from denominator. |
| **Verified PASS coverage** | How many objects have PASS evidence across full scope? | Treating unknown as pass or merging distinct controls. |
| **Evidence freshness/completeness** | Are snapshots still representative, sources authorized, population complete? | Newly generated file containing stale/incomplete data. |
| **Critical FAIL and INCONCLUSIVE** | Which mandatory gates/risks need priority? | Using mean score to hide a critical failure. |
| **Risk treatment authorization** | Do risk acceptances and exceptions have right authority, scope, and expiry? | Mixing active exceptions with original control PASS. |
| **Verified remediation ratio** | Are findings retested and closed per criteria? | Counting PR merged/ticket closed as fixed. |
| **Reassessment latency** | How long after a trigger is a claim re-evaluated? | Counting ticket ACK instead of verdict. |
| **Overdue risk/action age** | How many risks/actions are overdue? | Dropping pending items to polish KPIs. |
| **Evidence lineage quality** | Can an independent party trace to raw source, tool, scope, and decision? | Having only screenshots or summary numbers on slides. |

### 25.1. Example with Complete Denominator

Suppose cloud has **50 assets** subject to logging requirements, but at assessment time:

- **40 assets** have valid assessments.
- Among those 40, **36 PASS**, **4 FAIL**.
- **10 assets** lack sufficient evidence because the collector could not read them.

Then:

~~~text
Target population             = 50
Assessment coverage           = 40/50 = 80%
Pass rate among assessed      = 36/40 = 90%
Verified PASS coverage        = 36/50 = 72%
Known FAIL coverage           =  4/50 =  8%
Unassessed / INCONCLUSIVE     = 10/50 = 20%
~~~

**Do not report "90% of the entire system compliant"**; 90% is only the pass rate on the tested subset. Even 72% is merely the **verified PASS ratio under current methods**, not "the probability the entire system is secure." If the 10 unseen assets include sensitive data systems, risk review priority may be high even though the unassessed share is only 20%.

### 25.2. Avoid Arbitrary Summation of Risk Scores

If a risk register has 3 Critical, 4 High, and 1 Medium, report the distribution and context; **do not sum ordinal scores** and call it a "total risk percentage." When changing scoring rubrics or populations, publish the version/change and avoid incomparable trend comparisons.

## 26. Synthesis Exercise: Reconstructing a Broken Risk-to-Evidence Flow

A commerce platform uses APIs, cloud IAM, and central logging. During the month, Security presents:

- "Data access risk dropped from Critical to Medium."
- "Service account permissions were fixed."
- "New release was approved."
- "Audit logs operate at 100%."
- "Finding is CLOSED."

However, the reviewer discovers:

1. The Medium risk score came from **projected target risk**, with no verified residual assessment.
2. The PR reducing permissions was merged but **not yet deployed to production**.
3. Release approval binds to image digest H1, while production runs image H2.
4. SIEM has events from 8/10 production accounts; two new accounts are not onboarded.
5. The finding was closed based on ticket status DONE, **without a retest**.
6. An external vendor accesses production via a support path absent from the IAM model.
7. The risk owner signed a "30-day" acceptance, but the record omits control deviation, mitigation, and effective date.

### 26.1. Practice Requirements

Produce:

1. A diagram of risk → objective → requirement → control → test → evidence → claim → decision.
2. A list of **confirmed facts**, **missing evidence**, and **assumptions**.
3. Separate **control verdicts** for IAM, logging, release integrity, and exception governance.
4. Risk reassessment separating current vs projected vs verified residual.
5. List of evidence IDs needed to verify the claims.
6. A finding or action for each control/evidence gap, with owner and verification gate.
7. Immediate actions, steps requiring authority, and when NO-GO applies.
8. An executive summary under 200 words, claiming no broader than the evidence.

### 26.2. Answer Hints

| Reported statement | Current reality | Provisional conclusion |
|---|---|---|
| Risk lowered to Medium | Only projected score; no effective controls/retest yet. | **Unsubstantiated**; requires new current assessment. |
| IAM fixed | PR merged, production undeployed; vendor path unmapped. | **Insufficient basis for PASS**; if current permission violates under test, FAIL. |
| Release authorized for exact build | Approval for H1, runtime running H2. | **Authorization mismatch**; review release/change immediately. |
| Logging complete | 8/10 accounts have observed evidence. | **80% coverage**, 2 accounts unassessed; cannot report 100%. |
| Finding verified closed | Ticket DONE without retest. | **Closure evidence gap**; reopen/retest per policy. |
| Risk acceptance valid | Missing scope/deviation/conditions/effective date. | **Governance INCONCLUSIVE/INVALID per criteria**; verify authority. |

**Actions:** check effective IAM permissions and support path, verify H2 provenance/risk and deployment authorization, onboard both accounts to logging, restore evidence and synthetic tests, reopen the finding until retested, require risk owner re-evaluation with clear conditions. If signs of exploitation or unauthorized data access appear, trigger incident response and containment per runbook; do not delay protecting the system just to polish slides.

### 26.3. An Appropriate Governance Conclusion

"There are indications some remediation tasks were planned, but production effectiveness evidence is lacking. Approval mismatches the deployed artifact, logging coverage is currently verified on only 8/10 accounts, and the finding lacks a retest. Therefore, there is insufficient basis to declare risk reduced to Medium or all controls PASS. Risk reassessment, release integrity review, IAM/tenant/vendor access tests, logging remediation, and authorized sign-off are required prior to expanding rollout."

## 27. Anti-Patterns That Break the Risk-to-Evidence Flow

| Anti-pattern | Where does the chain break? | Fix |
|---|---|---|
| Scoring risk without a threat scenario. | Context → Risk. | Record actor/event/path/impact and rationale. |
| Unmeasurable "good security" requirements. | Objective → Requirement. | Write clear criteria, scope, source/version. |
| Control on diagram but not running. | Requirement → Implementation. | Effective config and runtime verification. |
| Testing only happy paths. | Control → Test. | Negative/bypass tests and inventory coverage. |
| Extrapolating staging tests to production. | Test → Evidence applicability. | Environment delta and production verification. |
| Screenshots without source and timestamp. | Evidence provenance. | Raw artifact, IDs, collector, scope, digest/version. |
| 0 findings interpreted as zero flaws. | Evidence → Claim. | Scanner coverage/limitations, missing data. |
| One PASS on small sample generalized to fleet. | Claim scope/warrant. | Reconcile population; qualifiers and unknowns. |
| Risk acceptance turns FAIL into PASS. | Risk decision vs control verdict. | Separate governance, technical, and external obligations. |
| PR merged equals finding fixed. | Remediation → Retest. | Verify deployment and independent retest. |
| Approval A used to deploy B. | Release evidence binding. | Digest/manifest and reapproval triggers. |
| No owner/expiry on exceptions. | Decision governance. | Authority, validity, conditions, monitoring. |
| Dead collector while dashboard stays green. | Continuous evidence pipeline. | Health checks, synthetic events, INCONCLUSIVE. |
| Vendor audit report replaces customer control. | Third-party evidence. | Shared responsibility and tenant-specific tests. |
| Deleting history after fixing issues. | Auditability/time validity. | Append-only/versioned records, gap periods. |
| Reporting only total score. | Reporting → Decision. | Critical gates, coverage, confidence, and actions. |

## 28. Summary Checklist: Is a Risk-to-Evidence Chain Trustworthy?

Before publishing an assurance conclusion, self-check:

1. **Business context:** Are scope, business services, data, asset IDs, and trust boundaries defined?
2. **Population:** Have target and assessed populations been reconciled; do exclusions have rationale?
3. **Risk scenario:** Are actor/event, attack/operational path, asset, and impact specified?
4. **Risk method:** Are likelihood/impact, assumptions, confidence, and method version clear?
5. **Security objective:** Is what needs protection stated, rather than merely listing tools?
6. **Requirement:** Are ID, source/version, applicability, and falsifiable PASS/FAIL criteria defined?
7. **Control:** Are design, implementation, effective scope, and owner present?
8. **Control mapping:** Are risks and requirements properly linked to preventive/detective/corrective/recovery controls?
9. **Test scope:** Do positive/negative tests, coverage, environment, and artifact version match the claim?
10. **Evidence:** Are source, collector, timestamp, raw/derived references, tool version, method, and limitations recorded?
11. **Data quality:** Were missing accounts, permission errors, API pagination, collector health, and stale evidence considered?
12. **Integrity:** Is evidence/decision history protected without equating a hash with completeness?
13. **Claim/warrant:** Is there justification for why evidence supports the conclusion, plus assumptions and defeaters?
14. **Verdict:** Are PASS/FAIL/INCONCLUSIVE/NOT_APPLICABLE used accurately per scope/period?
15. **Risk feedback:** Are current vs projected vs verified residual separated and reassessed?
16. **Finding:** Are control gaps and evidence gaps classified for proper handling?
17. **Treatment:** Are containment, root cause, action owner, deadlines, and dependencies defined?
18. **Approval:** Do risk acceptances/exceptions/releases have right authority, scope, conditions, and expiry?
19. **External obligations:** Is there a separate review against applicable laws/contracts/programs if relevant?
20. **Deployment:** Do change/release artifact digests and observed runtime match what was tested/approved?
21. **Retest:** Was the fix verified against the original control, with independent sign-off where needed?
22. **Historical truth:** Are FAIL/unknown/approved/verified timestamps preserved without backdating?
23. **Continuous assurance:** Are triggers for IAM, data, vendor, release, threat, and evidence health defined?
24. **Reporting:** Are numerator/denominator, confidence, known FAILs, unknowns, and critical blockers shown?
25. **Decision:** Does the reader know what must be done, who decides, and what evidence is missing?
26. **Security of evidence:** Are confidentiality, privacy, retention, and access auditing enforced?
27. **Reproducibility:** Can an independent party trace back from executive claim to raw evidence and recompute results?
28. **Learning loop:** Do findings, incidents, drift, and test failures drive improvements in controls/methods?

### Final Self-Check Question

A team has a risk register, a list of controls, a scanner report, a compliance dashboard, and release tickets. They claim "we have all components of security assurance." What is missing?

**Hint:** **The links and effectiveness** among components have not yet been proven. Pick one Critical risk, trace from scenario to security objective/requirement, identify existing controls, tests on exact artifact/asset/scope, raw evidence and warrant, verdict/limitations, risk owner decision, remediation/verified retest, and reassessment triggers. If any link cannot be traced or a data source is missing, the claim must be narrowed or marked **INCONCLUSIVE**. Multiple standalone files do not equal a closed-loop assurance case.

**Conclusion:** The risk-to-evidence flow turns fragmented security activities into a defensible chain: **risks drive objectives; objectives generate requirements; requirements are realized by controls; controls are checked by tests; tests produce evidence; evidence supports or refutes claims within scope; conclusions drive decisions, remediation, and reassessment**. The value of security assurance lies not in artifact count or green dashboard colors, but in the organization **knowing what has been proven, what remains unknown, what is broken, and who is accountable for strengthening the conclusion with fresh evidence**.
