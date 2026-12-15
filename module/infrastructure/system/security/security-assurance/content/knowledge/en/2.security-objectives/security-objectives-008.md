# Required Assurance Levels in Security Assurance

## 1. What Is a Required Assurance Level and Why Define It?

In the **Security Objectives** chapter, asking about the "**required assurance level**" (target assurance level) means: **How trustworthy and thorough must our evidence be before we accept a claim that a security objective is being met, within a defined scope and timeframe?**

This is a decision **grounded in risk and intended use**, not merely a demand to "test more." It guides:

- **What objective to prove:** which assets and properties require protection (confidentiality, integrity, availability, authenticity, accountability, etc.).
- **Assessment depth and breadth:** how far to inspect design, code, configurations, business flows, attack scenarios, and live operations.
- **Evidence quality and independence:** where evidence originates, who gathers it, whether it is reproducible, and whether independent assessors are required.
- **Acceptance criteria:** which thresholds must pass to approve release, continue operations, or conclude a control is effective.
- **Maintenance cadence:** how often to reassess and which changes mandate refreshing evidence.

Within the **SECURITY_SECURITY_ASSURANCE** module, the aim is building an **evidence-backed** way to confirm systems meet security objectives: starting from risks and requirements, selecting security controls, organizing testing and audits, handling findings, and sustaining assurance across development and operations. Setting the required assurance level bridges **the risk an organization can tolerate** with **the rigor of proof engineering and assessors must deliver**.

For example, the exact same authorization bug carries different consequences on a public news page versus a grade-modification API. The grade API may demand per-resource authorization checks, business logic review, negative testing, regression tests, change trails, independent review, and production monitoring. Simply running one unit test suite and reporting "PASS" is insufficient for such a high-risk objective.

> **Accurate statement:** "For version X, environment Y, and scope Z, evidence A, B, and C shows requirement R meets criterion T at the accepted confidence level; documented limitations and residual risks are recorded." Never conclude "the system is completely secure."

### Distinguishing Frequently Confused Concepts

| Concept | Question Answered | Note |
| --- | --- | --- |
| **Security objective** | What needs to be protected? | Example: exam grades cannot be altered without authorization. |
| **Risk level** | If the objective fails, how likely and severe is the impact? | Depends on assets, threats, exposure, controls, and context. |
| **Required / target assurance** | To trust a control meets the objective, how deep, broad, and independent must testing and evidence be? | A **target** level decided upfront or during change reviews. |
| **Achieved assurance** | How strongly does current evidence actually support the conclusion? | Can sit below target even when features appear to work. |
| **Security strength / level** | How strong is the control designed to resist threats? | Not synonymous with evidence quality about the control. |
| **Residual risk** | After applying controls and treatments, what loss can still occur? | Can persist even when target assurance is met. |
| **Compliance** | Does it meet criteria of a specific standard or regulation? | A scoped certification does not cover every risk. |

**Strong protection** and **strong evidence** are related yet not interchangeable. A well-designed authorization mechanism that has never been tested may protect well in practice, yet **achieved assurance remains low**. Conversely, thorough test reports proving a control has a critical flaw do not make the system safe; they provide **high confidence that the objective is not met**.

## 2. Selecting Assurance Levels from Objectives, Risks, and Failure Impact

No single fixed assurance level suits every component. To set a target, evaluate at least these factors:

| Factor | Decision Question | Impact on Assurance Level |
| --- | --- | --- |
| **Asset value and sensitivity** | Do assets include personal data, exam grades, signing keys, or public info? | Sensitive/critical assets generally demand deeper evidence. |
| **Impact severity** | If exposed, corrupted, or disrupted, who suffers and for how long? | Higher impact raises required proof rigor. |
| **Likelihood and attack surface** | Is the endpoint Internet-facing? Many users? Unauthenticated paths? | High exposure demands testing more abuse scenarios. |
| **Trust boundaries** | Does the system process external input, third-party services, or privileged roles? | Usually requires boundary and cross-system privilege testing. |
| **Complexity / rate of change** | Branching workflows, service dependencies, frequent releases? | Increases traceability, regression, and evidence-refresh demands. |
| **Legal / contractual obligations** | Are assessments, monitoring, recordkeeping, or independent audits required? | Certain checks are mandatory even if internal risk scores look low. |
| **Detection and recovery capability** | Are anomalies monitored, rollbacks ready, backups tested, response timely? | Influences residual risk and how operational effectiveness is proven. |
| **Risk appetite / tolerance** | How much disruption, fraud, or unauthorized access will the organization accept? | Governs acceptance thresholds and approval authority. |

A good risk scenario traces **actor/event → vulnerability or weakness → asset → consequence → existing controls**. Only after defining protective objectives and scenarios should the team choose the **required assurance level** to verify risk reduction.

### Examples in a Learning Platform

| Feature | Prominent Security Objective | Risk if Objective Fails | Assessment Rigor Direction |
| --- | --- | --- | --- |
| Public course catalog page | Content integrity, reasonable availability. | Defaced content or temporary unavailability. | Verify release process, edit permissions, config, and change checks. |
| Learner profile viewing | Confidentiality and object-level authorization. | Exposure of others' personal data. | Test permission matrices, access flows, logs, and live configs. |
| Online exam submission | Submission integrity, authenticity, deadline availability. | Lost/altered submissions, outage during exams. | Test boundary conditions, consistency, load/recovery, and ops. |
| Grade modification | Integrity, privileged control, accountability. | Grade tampering, reputational harm, student impact. | Evaluate permissions across all write paths, independent review, abuse tests, logs/audits. |
| Token signing key management | Key confidentiality, lifecycle governance, trusted issuance. | Mass account impersonation, lateral access. | Verify secrets management, permissions, rotation procedures, monitoring, and remediation plans. |

Assessment levels in the table show **reasoning direction**, not an automatic grading scheme. Formal decisions must follow an organization-approved risk matrix and criteria.

## 3. Dimensions That Make Up an Assurance Level

Assurance is not simply "number of test cases." It can be expressed as a **profile across dimensions of proof**.

| Assessment Dimension | What Might a Basic Level Do? | What Is Needed at Higher Assurance? |
| --- | --- | --- |
| **Rigor** | Cross-check requirements and run standard positive tests. | Threat models, abuse cases, negative/boundary cases, logic inspection, controlled re-execution. |
| **Coverage** | Selected components or main flows. | All high-risk controls/access paths, roles, APIs, and business exceptions in scope. |
| **Independence** | Implementer self-checks and peer review. | Assessment by people/teams outside direct development; independent audit when warranted. |
| **Evidence quality** | Inspection notes, manual results, or a test log. | Artifacts with criteria, version, actor/tool, timestamp, outcome, hash/ref, independently verifiable. |
| **Repeatability** | Manual checks following written steps. | Standardized test scripts and environments; CI/CD re-runs retaining comparable history. |
| **Freshness** | Point-in-time evidence from one check. | Evidence matching current release and live config; retesting after significant changes. |
| **Operating effectiveness** | Prove controls exist in design and deployment. | Observe controls operating over time: audit logs, alerts, ops samples, production configs. |
| **Transparent limitations** | Note basic test scope. | State assumptions, exclusions, residual risks, weak evidence, and invalidation triggers. |

For example, adding more automated tests without covering "instructor alters grades of another class" **does nothing to prove** grade-editing authorization policy. Likewise, a high-quality pentest report on an older release cannot confirm a newly deployed authorization filter in production.

These dimensions **should not be mechanically summed into a score**. An unresolved flaw in a critical control cannot be "offset" by extra tests on minor features. Assurance dossiers must bind to **concrete claims** and mandatory target criteria.

## 4. Illustrative Assurance Framework A1–A4

For consistent practice, teams can define an internal scale. The table below is an **illustrative framework created for this lesson**, not levels standardized by NIST, ISO, OWASP, or Common Criteria. Labels "A1–A4" carry meaning only when an organization defines explicit criteria and publishes its scope.

| Internal Level | Confidence to Establish | Illustrative Minimum Activities | Illustrative Accepted Evidence |
| --- | --- | --- | --- |
| **A1 – Basic** | Grounds to confirm control presence and basic operation. | Define requirements, review implementation, run functional tests and relevant error cases. | Requirements/acceptance criteria, build-linked test results, assigned owner. |
| **A2 – Systematic** | Traceable and repeatable verification of common risks. | A1 + negative tests, code/config reviews, suitable SAST/SCA, requirement–control–test matrix, CI regression. | CI reports, reviews, test scope, and triaged finding list. |
| **A3 – Enhanced** | Deep evidence for high risks from multiple methods and assessors. | A2 + threat modeling, abuse cases, trust-boundary tests, relative independence in review, deployment verification. | Threat model, independent review results, finding retests, config snapshots, risk decisions. |
| **A4 – Rigorous, Sustained** | High confidence in critical controls, including operating effectiveness and durability. | A3 + in-depth scoped independent assessment, time-series ops evidence, recovery/response verification, change-driven reassessment. | Structured assurance case, technical and operational evidence, proper independent audit, decision trails, continuous monitoring. |

**Rules for using the scale:**

1. Assign targets per **claim/control or requirement group** sharing risk characteristics; never assume an entire service shares one uniform level.
2. Higher levels inherit relevant goals from lower levels, yet methods must **adapt to risk**. For example, SAST adds little value to a pure network config; substitute equivalent config/operational evidence aligned with the goal.
3. Mark **A3 achieved** only when every mandatory A3 condition in scope has satisfactory evidence. Never average A1 on a critical control and A4 on a minor one to claim A3 overall.
4. Conclusions must specify **scope, version, timestamp, and validity/reassessment triggers**. A control might reach A3 on staging while lacking operational evidence for A3 in production.
5. **Target** levels are approved by authorized decision-makers. Testers report **achieved levels** alongside gaps and limits, never lowering the target to match available evidence.

### Do Not Confuse Internal Scales with External Standards

| Framework / Concept | Relationship to Assurance | What to Avoid |
| --- | --- | --- |
| **Common Criteria – Evaluation Assurance Level (EAL)** | Defines assurance components and EAL packages for evaluating products within a Target of Evaluation (TOE). | Never call internal A3 "EAL3"; never extrapolate an EAL into org-wide operational safety. |
| **OWASP ASVS** | Provides application security verification requirements and ASVS-defined verification levels. | Never map verification levels 1:1 to A1–A4 without a documented, approved mapping. |
| **NIST SP 800-53A** | Defines procedures and methods for assessing security/privacy controls, with depth and coverage attributes. | Do not treat this publication as a single universal application assurance score. |
| **ISO/IEC 27001** | Requires an information security management system, risk assessment, treatment, and continual improvement. | Management system certification has a defined scope; it does not certify every endpoint was pentested. |
| **IEC 62443 – Security Level** | In industrial control systems, describes target/capability protection levels against adversary tiers in scope. | Never treat "Security Level" as an automatic synonym for assurance evidence confidence. |

When a project adopts a mandatory standard, use **that standard's exact definitions, version, and levels**. An A1–A4 scale can aid internal governance, never replace formal audit or certification criteria.

## 5. Seven-Step Process to Determine Required Assurance

Follow seven steps yielding an **auditable assurance decision**, not an isolated number.

### Step 1 – Define Assets, Objectives, and Scope

Describe the system, features, version, environment, actors, and data flows. Phrase objectives by protected outcome:

> **OBJ-GRADE-01:** Only assigned instructors and policy-authorized roles may alter exam grades; every change must trace to actor and reason.

An objective like "secure authorization" is too broad to decide which evidence to collect. The statement above pinpoints **asset (grades), action (edit), condition (authorization), integrity, and accountability**.

### Step 2 – Describe Threat Scenarios and Assess Risk

For instance, instructor A calls the API to alter class B's grades because the backend checks only `TEACHER` role without class assignment; grades are tampered with. Assess likelihood/impact per organizational methodology, factoring in detectability and recovery. Never let scanner severity scores substitute for business risk assessment.

### Step 3 – Define Verifiable Requirements and Controls

| ID | Requirement / Criterion | Planned Control |
| --- | --- | --- |
| `REQ-GRADE-01` | Instructors not assigned to a class cannot alter grades of learners in that class. | Backend authorization check on instructor–class assignment across all write paths. |
| `REQ-GRADE-02` | Unauthenticated users cannot alter grades. | Server-side authentication; reject requests lacking a valid principal. |
| `REQ-GRADE-03` | Each valid update records actor, target, timestamp, and before/after values per data policy. | Tamper-protected audit trail; correlation ID. |
| `REQ-GRADE-04` | Assignment changes take effect promptly without leaving stale access paths. | Privilege sync workflow, cache handling, revocation tests, and re-verification. |

Bind requirements to **verifiable success indicators**—such as unauthorized requests being rejected **with zero data mutation**, not merely checking HTTP status codes.

### Step 4 – Choose Target Level and Rationale

Suppose the organization rates unauthorized grade tampering high risk and assigns **A3** to `OBJ-GRADE-01` under the illustrative scale. Reasons might include grade integrity criticality, multi-role class relationships, internal/external APIs, and fraud risk. A3 will require threat-scenario testing and review by someone who did not write the control.

**Who decides?** A security architect or GRC team proposes methodology and target level; product/system and risk owners review within authority; independent functions may require higher bars when warranted. Assign decision roles explicitly in organizational policy. Engineering should never unilaterally downgrade targets to meet release dates.

### Step 5 – Build the Assessment and Evidence Plan

Specify **methods, samples, data, environments, executors, criteria, pass/fail thresholds, artifacts, and timing**.

| Claim to Prove | Method | Pass Criteria | Retained Evidence |
| --- | --- | --- | --- |
| Unassigned users cannot edit grades | Integration/API tests with external principal; DB check post-call | Rejected; score and record version unchanged | Test report, assertions, build ID |
| Every update path checks object permissions | Route/service review; test update/import/batch APIs | Zero write paths bypass permission checks | Route inventory, review record, test matrix |
| Assignment changes take effect | Revocation, cache expiry, and transaction timing tests | Post-revocation, new requests are blocked per policy | Scenario reports, cache/policy configs |
| Actions are accountable | Inspect audit events for allowed and denied attempts | Logs contain required fields without leaking sensitive data | Audit samples, log schema/configs |
| Controls fit design and deployment | Threat model + independent review + config checks | No release-blocking findings; config diffs explained | Review minutes, finding tracker, config snapshot |

### Step 6 – Evaluate Achieved Level and Decide

After execution, compare each claim against requirements. Separate three outcomes:

- **Control effectiveness:** does evidence show the control meets the objective?
- **Assurance achieved:** do depth, coverage, independence, and freshness **meet the chosen A3 target**?
- **Residual risk:** which scenarios still need fixes, monitoring, or authorized acceptance?

For instance, if the API passes all integration tests yet the A3 independent review was skipped: **target A3 assurance is not achieved**, even though every executed test passed. Conversely, if an A3 assessment uncovers a real authorization bypass: **deep assessment occurred, yet the control failed**. Assessment rigor can never serve as proof that a security objective was satisfied.

### Step 7 – Approve, Monitor, and Reassess

Release gates must define approvers, release conditions, blocking findings, accepted exceptions, and expiration dates. Post-release, reassess impacted claims and stale evidence whenever authorization code, role models, IAM, import paths, policies, or environments change.

```mermaid
flowchart TD
    A["Assets + security objectives"] --> B["Scenarios and risk level"]
    B --> C["Requirements and security controls"]
    C --> D["Select target assurance level"]
    D --> E["Plan methods, scope, and evidence"]
    E --> F["Execute assessment and gather evidence"]
    F --> G{"Control passes & evidence sufficient?"}
    G -- "Yes" --> H["Approve within scope and timeframe"]
    G -- "No" --> I["Finding, fix, or authorized exception"]
    I --> E
    H --> J["Monitor changes and operating effectiveness"]
    J --> B
```

## 6. Java/Spring Boot Example: Grade Editing Assurance at Level A3

Consider the API:

```http
PATCH /api/submissions/{submissionId}/grade
Authorization: Bearer <access-token>
Content-Type: application/json

{"score": 8.5}
```

Business rule: only the assigned instructor may modify grades; admin overrides must follow a separate policy. Using **only** a `ROLE_TEACHER` check is insufficient, because one class's instructor could alter another class's grades.

Simplified service logic illustrating object-level authorization:

```java
@Transactional
public void updateGrade(
        UUID submissionId,
        BigDecimal score,
        UUID authenticatedTeacherId) {
    Submission submission = submissionRepository.findById(submissionId)
        .orElseThrow(() -> new NotFoundException("Submission not found"));

    boolean assigned = assignmentRepository.isTeacherAssignedToClass(
        authenticatedTeacherId, submission.getClassId());

    if (!assigned) {
        throw new AccessDeniedException("Not assigned to this class");
    }

    gradePolicy.validateScore(submission, score);

    BigDecimal before = submission.getScore();
    submission.setScore(score);
    submissionRepository.save(submission);
    gradeAudit.recordChange(
        authenticatedTeacherId, submissionId, before, score);
}
```

**Example assumptions:** `authenticatedTeacherId` must come from backend-verified identity (never trust client-sent IDs); `gradeAudit.recordChange` must persist reliably when transactions succeed and resist tampering; class reassignment, concurrency, admin rights, error handling, and async events require evaluation against the real architecture. This snippet depicts one control; it does not prove A3 by itself.

### Sample Test Cases Demonstrating Assurance Requirements

| Scenario | Observed Outcome Needed | Why Valuable |
| --- | --- | --- |
| Teacher A edits class A grade | Permitted per policy, valid update persisted, linked audit created | Proves legitimate workflow operates. |
| Teacher A edits class B grade | Denied, class B data unchanged | Proves object-level authorization. |
| Student calls grade edit endpoint | Denied with no data mutation | Proves both role and resource checks. |
| Teacher A's assignment revoked, then retries | Denied per policy; cache does not retain stale rights | Proves privilege revocation. |
| Use batch/import API instead of standard endpoint | Authorization enforced; invalid targets remain untouched | Proves write-path coverage. |
| Submit out-of-range score or finalized state | Rejected per business rules, no partial updates | Proves business integrity. |
| Inspect deployment/config in production or equivalent | Routes, IAM, feature flags, audit, and links match design | Bridges staging results to live system. |

For illustrative A3, link these cases to **requirements and threat scenarios**, run on an identified build, verify **zero data mutation** on unauthorized calls, and obtain sufficiently independent review. Penetration testing helps where scope, risk profile, and specific rules call for it; not every control requires the exact same tooling.

### Sample Target Assurance Decision Record

```yaml
objectiveId: OBJ-GRADE-01
claimId: CLAIM-GRADE-AUTHZ
claim: >-
  All grade update paths from the teacher portal allow only assigned
  instructors; all valid changes leave a traceable audit trail.
asset: grade-records
environment: production
scope:
  service: assessment-service
  interfaces:
    - "PATCH /api/submissions/{id}/grade"
    - "POST /api/grades/batch"
  roles:
    - teacher
    - student
riskScenario: RISK-GRADE-EDIT-07
requiredAssurance:
  scheme: INTERNAL_EXAMPLE_A1_A4
  level: A3
  rationale: "Grade integrity is critical; multiple write paths and privilege boundaries."
  decidedByRole: risk-owner
  approvalRef: "<decision-record-id>"
criteria:
  - "Unauthorized access causes no data mutation."
  - "All write paths in scope have authorization checks and tests."
  - "Independent review completed and release-blocking findings resolved."
  - "Relevant deployment configurations verified."
evidenceRequired:
  - "integration-test-report@build-id"
  - "authorization-route-matrix"
  - "threat-model-review"
  - "independent-review-record"
  - "deployment-configuration-assessment"
reassessmentTriggers:
  - "Changes to policy, roles, or teacher-class mapping."
  - "Adding update endpoints or changing import mechanisms."
  - "Changes to IAM, API gateway, or production configs."
```

This is an **illustrative data template**, not a mandatory format. For verification, track `actualAssurance`, `assessmentResult`, `residualRisks`, `findings`, `approvedAt`, `validUntil`, and evidence paths as separate metadata or linked records. Never place live tokens or sensitive personal data into shared evidence bundles.

## 7. Judging When the Assurance Level Has Been Achieved

Never conclude with a single percentage. Use an **assurance case**: an explicit argument linking **claim → rationale → evidence → limitations**.

Example claim: "Unassigned teachers cannot modify grades." Argument: permissions are checked in the backend against class assignments, all write paths share this policy, negative tests confirm zero data changes, independent review found no bypasses in scope, and deployed configurations match the assessed build.

| Assurance Case Component | What Is Required? |
| --- | --- |
| **Claim** | Narrow, concrete, testable statement. |
| **Context / assumptions** | System, threat model, principals, roles, environment, version, dependencies. |
| **Argument** | Why controls and evidence support the claim; how key attack paths are mitigated. |
| **Evidence** | Test reports, code/config reviews, triaged scans, audit samples, event logs, retests, decision records. |
| **Defeaters / limitations** | Conditions invalidating conclusions: out-of-scope APIs, mismatched builds, buggy privilege caches, stale evidence. |
| **Decision** | Who concluded, date, achieved assurance level, open findings/residual risks, reassessment triggers. |

### Illustrative Outcome Classification

| Status | Meaning | Action |
| --- | --- | --- |
| **Control and assurance met** | Control passes criteria; evidence satisfies target level completely. | Approve within scope, archive records, monitor triggers. |
| **Control appears passing, assurance insufficient** | Existing tests pass, yet lack independence, coverage, production parity, or ops time-series evidence. | Add assessments/evidence; do not declare target met. |
| **Control failed** | Evidence confirms a security requirement violation. | Open finding, assess impact, fix and retest; enforce release gate. |
| **Inconclusive** | Evidence has wrong scope, untrusted provenance, or missing prerequisites. | Clarify scope/methods and re-collect evidence. |
| **Exception / risk accepted** | An unmet condition received time-bound authorized approval. | Document gap, rationale, compensations, owner, expiry, and monitoring. |

**Achieving an assurance level** does not mean **zero risk**. It means a set of claims was substantiated at the approved depth, confidence, and scope. Residual risks can remain. Nor does an approved exception **turn an unmet condition into a met one**.

## 8. Evidence for Rigor, Coverage, and Operating Effectiveness

### 8.1. Traceability Matrix and Coverage Control

If A3 requires verifying all grade update paths, compile the **write-path inventory** before computing percentages:

| Requirement ID | Call Path | Control | Test / Assessment | Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| `REQ-GRADE-01` | `PATCH /grade` | `CTRL-AUTHZ-01` | `TC-01..TC-08` | `EVD-API-015` | Assessed |
| `REQ-GRADE-01` | `POST /grades/batch` | `CTRL-AUTHZ-01` | `TC-09..TC-14` | `EVD-BATCH-002` | Assessed |
| `REQ-GRADE-04` | Teacher assignment change | `CTRL-REVOKE-02` | `TC-15..TC-18` | `EVD-REV-003` | Assessed |
| `REQ-GRADE-03` | Change audit logging | `CTRL-AUDIT-03` | Review + log check | `EVD-LOG-010` | Needs independent review |

The matrix exposes where verification is missing. **Coverage** is meaningful only with an explicit denominator: endpoints, requirements, risk scenarios, or controls. "100% green tests" can still leave an uninventoried endpoint untested.

### 8.2. Freshness and Environment Parity

A valid test outcome loses value when:

- Release branch code differs from tested code, or changed dependencies alter controls.
- Assessment and production environments differ in auth config, feature flags, network policies, key stores, or service account rights.
- New APIs or batch/import paths fall outside the original scope.
- Production data/roles are far more diverse than test fixtures.
- Newly discovered vulnerabilities or threat model shifts invalidate old assumptions.

Retain **commit/build, dependency versions, environment, config references, timestamps, assessor/tool, and finding statuses**. You need not rerun every test after every minor tweak, yet you need **change impact analysis** to decide which controls and evidence must be re-verified.

### 8.3. Independence and Conflicts of Interest

Peer reviews among teammates have value, yet differ in independence from assessments by people who neither designed nor operate the control. Where targets require independence, document reviewer roles, scope, competence, and separation. Independence does not guarantee correctness; methodology and evidence quality still require scrutiny.

### 8.4. Runtime Assurance

Controls that pass at release can degrade after config or privilege changes. For continuous assurance, monitor:

- **Configuration drift:** baseline deviations in IAM, service accounts, API gateway, TLS, and audit logging.
- **Authorization failures & anomalies:** unauthorized access spikes, cross-class probing, unexplained grade-edit volumes.
- **Audit coverage:** proportion of sensitive operations emitting complete, safely queryable events.
- **Vulnerability & dependency updates:** shifting risk when dependencies gain new CVEs.
- **Recovery effectiveness:** periodic checks confirming recovery, backups, and response still meet requirements.

Logs and alerts are only **signals**; evaluate accuracy, protect personal data, tune thresholds, and back them with response workflows. A green dashboard never proves by itself that controls operate effectively.

## 9. Release Gates, Findings, and Exceptions

Assurance levels matter when tied to **deployment decisions and remediation accountability**.

Suppose grade editing targets A3. Illustrative release policy:

1. Requirements/claims, risk owner, and assurance scale are approved.
2. All mandatory object-level authorization tests pass with zero unauthorized edits.
3. In-scope write-path inventory is complete; independent review and config checks finished.
4. Release-blocking findings are fixed, retested, and verified; remaining findings follow risk criteria.
5. Evidence matches the exact release build and environment, with approver sign-off.

If independent review is missing, the accurate status is **"A3 not yet proven."** If an unauthorized edit flaw exists, status is **"control failed,"** even with complete review paperwork. The two are fundamentally different and trigger different remediation actions.

### Minimum Fields for Exception Decisions

| Field | Required Content |
| --- | --- |
| Subject and scope | Claim/control, environment, version, assets, affected data types. |
| Unmet condition | Missing/violated test, control, or assurance rule; current evidence. |
| Residual risk | Scenario, likelihood/impact per internal method, potential consequences. |
| Mitigations / compensations | Interim controls and how effectiveness is monitored, if any. |
| Authorized approver | Risk owner/approving role and decision date. |
| Expiration and triggers | Expiry date, revocation conditions, events forcing reassessment. |
| Remediation plan | Owner, milestones, evidence required for retest and closure. |

Exceptions must not automatically override mandatory legal or contractual obligations. If a critical security objective cannot be met and risk exceeds tolerance, reasonable options include **halting release, disabling the feature, narrowing scope, or redesigning** until reassessed.

## 10. Sustaining Assurance Levels in a Continuous Program

Target levels are not one-time stickers. To run **continuous security assurance across development and operations**, embed checkpoints into the SDLC:

| Stage | Decisions Needed | Evidence Created / Updated |
| --- | --- | --- |
| **Discovery / design** | Which objectives carry high impact, who is risk owner, target level, and scope? | Risk scenarios, objectives, threat model, assurance decision record. |
| **Control design** | Which controls meet the objective; what dependencies or limits exist? | Architecture review, requirement–control mapping. |
| **Pull request / CI** | Which controls does the change affect? Which tests must rerun? | Unit/integration tests, suitable SAST/SCA, reviews, build metadata. |
| **Pre-release** | Does achieved assurance meet target? Any blocking findings? | Assessment report, retests, independent checks if required, release decision. |
| **Operations** | Have configs/conditions drifted since assessment? | Config monitoring, audit samples, incident reviews, vulnerability status. |
| **Major changes / incidents** | Which claims/evidence are invalidated? Should target level rise? | Reassessment record, risk treatment, new tests/reports. |
| **Periodic review** | Do targets still fit new assets, tech, risks, and obligations? | Review minutes, updated risk register and assurance plan. |

**Trackable metrics** (each needing defined denominators, scope, and collection rules):

- Percentage of critical claims with an **approved target assurance level** and clear owner.
- Percentage of A3/A4 claims with **valid, version-matched, unexpired evidence**.
- Percentage of critical routes/controls verified against the live inventory.
- Open release-blocking findings, expired exceptions, and fix verification turnaround time.
- Control-related changes **lacking impact assessment** on assurance evidence.
- Monitoring coverage and time to detect critical deviations.

These numbers are operational indicators, never a "97% secure" composite score. When metrics improve, check whether the team truly **closed proof gaps on priority risks** or simply generated more reports.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Every service needs level A3." | Wastes effort on low risks while potentially under-protecting critical risks. | Tie target levels to assets, claims, and risk scenarios. |
| "SAST found zero issues, so assurance is high." | Misses business logic and object-level authorization flaws. | Combine threat-model-driven methods, negative tests, and code reviews. |
| "Staging passed, so production is guaranteed." | Ignores config and version differences. | Verify parity and deployment evidence. |
| "Lots of tests means sufficient coverage." | Misses uninventoried routes or behaviors. | Maintain requirement/route/object inventories and traceability matrices. |
| "Expert audit means absolute safety." | Overstates scope, samples, and point-in-time assessment. | Record claims, assumptions, limits, and residual risks. |
| "Bug fixed, close the finding immediately." | Fails to prove the fix works or caused no regressions. | Retest against criteria, archive artifacts, and approve closure. |
| "Risk owner accepted it, so the control passes." | Confuses risk governance with control effectiveness evidence. | Track exceptions/acceptances separately; keep assurance status honest. |
| "We passed assurance once, no need to check again." | Misses drift, new threats, and privilege changes. | Establish triggers and reassessment schedules. |

## 12. Self-Check Exercises

**Scenario 1:** A team releases a grade-recording API with 120 passing tests, yet has no test for Teacher A editing Class B's grades. Can they claim A3 under the illustrative framework?

**Hint:** No. The primary object-level authorization attack path is unverified; test volume does not replace target coverage. Add abuse cases, zero-mutation tests, full write-path reviews, and A3 evidence.

**Scenario 2:** A control reached A3 on build X after independent review, but production now runs build Y with a modified authorization filter. What conclusion is sound?

**Hint:** Evidence for X does not cover changes in Y. Perform impact analysis, inspect the filter, and rerun affected tests before claiming assurance for Y.

**Scenario 3:** A control is thoroughly tested and reveals a flaw permitting unauthorized grade edits. Which statement is right?

- (A) "Assurance is high, so the security objective is met."
- (B) "Reliable evidence shows the control fails the objective; remediate the finding and reassess."

**Answer:** **B**. Assessment quality and protection effectiveness are distinct dimensions.

**Scenario 4:** A risk owner temporarily accepts skipping an independent review mandatory for A3. How should achieved assurance be recorded?

**Hint:** Record **A3 not yet proven**, note the missing check, authorized exception decision, expiry, conditions, and evidence plan. Never quietly lower the target or label it "achieved."

**Scenario 5:** A public landing page is set to A1 while token signing key management is set to A4. Is this contradictory?

**Hint:** Not necessarily; the components have different assets, threats, and impacts. Still check dependencies: a landing page can impact security if it hosts login entrypoints, loads sensitive scripts, or could redirect users to phishing sites.

## 13. Decision Checklist and Key Takeaways

Before concluding an objective has reached its required assurance level, verify you can answer:

1. **Objective:** what assets and security outcomes need protection? Is the claim specific enough?
2. **Risk:** which threat scenarios and consequences justify the target level?
3. **Scope:** which components, roles, API paths, environments, versions, and timeframes?
4. **Criteria:** which requirements are mandatory, what defines pass/fail, and who approved the target?
5. **Controls:** how are controls designed, implemented, and operated? Any bypasses or dependencies?
6. **Methods:** are depth, coverage, independence, repeatability, and freshness sufficient?
7. **Evidence:** are artifacts verifiable and tied to the right controls/requirements, build, and time?
8. **Outcome:** did the control pass, what assurance level was achieved, and what gaps remain?
9. **Decision:** who holds authority to release, accept exceptions, or require fixes?
10. **Sustainment:** which triggers mandate reassessment, and who monitors operating effectiveness?

**Key point:** A "required assurance level" is a **justified standard of proof for a security objective within a specific risk context**. It is meaningful only when linking objectives → risks → requirements → controls → assessment methods → evidence → conclusions and maintenance plans. Achieved levels must honestly reflect evidence quality and control results, even when the outcome blocks a release.

### References for Further Study

- **NIST SP 800-30:** risk assessment guidance, suited for justifying assurance level choices.
- **NIST SP 800-37:** risk management and continuous monitoring across the system lifecycle.
- **NIST SP 800-53 and SP 800-53A:** security/privacy controls and assessment methods for those controls.
- **ISO/IEC 27001 and ISO/IEC 27002:** information security risk management and organizing controls.
- **OWASP Application Security Verification Standard (ASVS):** verification requirements tailored for applications and APIs.
- **Common Criteria (ISO/IEC 15408):** product security evaluation framework defining assurance concepts and EALs within evaluation scopes.

When citing these frameworks in formal records, specify **document version, applicable scope, and exact clauses/criteria**, avoiding treating this lesson's illustrative scale as a certification.
