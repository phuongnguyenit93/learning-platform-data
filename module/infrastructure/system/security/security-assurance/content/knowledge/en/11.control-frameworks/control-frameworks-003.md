# Control Statement

## Learning Objectives

After this lesson, you will be able to:

- Explain a **control statement** within a **control framework** and distinguish it from security objectives, policies, security requirements, control objectives, execution procedures, and test cases.
- Write control statements with clear **targets, scope, mandatory actions/outcomes, triggering conditions, accountable roles, and verification criteria**.
- Map **risk → requirement → control statement → implementation → verification check → evidence → residual risk decision**.
- Distinguish **design effectiveness**, **implementation**, and **operating effectiveness** so you do not confuse “having described a control” with “the control operating.”
- Design a set of control statements for a Java/Spring Boot application and assess evidence coverage across CI/CD, operations, audits, and exception management.
- Recognize vague, unscoped, hard-to-measure, duplicated, or deviation-hiding statements.

## 1. What Is a Control Statement?

In governance and **security assurance**, a **control framework** is a structure used to organize control objectives, measure groupings, responsibilities, and assessment mechanisms. A **control statement** is a sentence or set of sentences describing a **control measure to be performed or a protective state to be maintained** within a specific scope, in order to address one or more risks.

For instance, the sentence **“Learner data must be secure”** states a goal without specifying an enforceable control. A more useful control statement:

> **CTRL-AUTHZ-01:** For every API returning learner progress data, the application **must** verify permissions against the **requested learner** on the server before returning data; requests from unauthorized subjects must be denied and new access paths must be verified prior to release.

This sentence does not prove security on its own. It establishes **targets and criteria** so architects, developers, operators, and reviewers can ask: are permissions checked on the right resource; were secondary endpoints missed; do tests pass through the real application; which build is running in production?

In the **SECURITY_SECURITY_ASSURANCE** module, a control statement is a **link between risk and evidence**. An assurance program must be able to evaluate that the control is required, implemented, and operating effectively within the specified scope, version, and point in time.

### 1.1. Distinguishing Conceptual Layers

| Concept | Question Answered | Example |
|---|---|---|
| **Security objective** | Which property do we want to protect? | Only authorized people may view progress data. |
| **Risk scenario** | What could cause harm? | A user swaps `learnerId` to read someone else's progress. |
| **Policy** | What principles and obligations does the organization set? | All personal data access must be controlled by valid authorization. |
| **Control objective** | What protective outcome does the control aim for? | Prevent unauthorized access to individual learner records. |
| **Control statement** | Within this scope, **what must be performed or maintained**? | Perform server-side permission checks for each `learnerId` before returning data. |
| **Implementation** | How is the measure specifically built? | Java service uses `canReadProgress(principal, learnerId)` policy checked against trusted data. |
| **Procedure/runbook** | How do staff execute, monitor, and handle situations? | Review permission changes; respond when an authorization bypass is detected. |
| **Test/audit procedure** | What must be done to verify the control? | Use two accounts and verify cross-account access is denied. |
| **Evidence** | What facts support the conclusion? | Build-linked integration test results, endpoint reviews, runtime evidence. |

**A control statement is not a test case**: one statement may require multiple checks; one check may support multiple controls. **A control statement does not have to prescribe a specific product detail**: “must check resource permissions on the server” is usually more durable than “must call exact function X in library Y,” unless that specific technology is an organization-approved mandatory requirement.

## 2. Structure of a Good Control Statement

A practical template:

```text
FOR [target/asset/scope],
[accountable role or system]
MUST [perform action or maintain mandatory state]
WHEN [relevant event, timing, or frequency],
IN ORDER TO [protection objective or risk to reduce].

PASSES when [observable and testable criteria].
PROVEN BY [evidence sources and conditions].
DEVIATIONS are [logged, escalated, remediated, or exception-handled].
```

You do not need to cram every component into **one long sentence**. You can put a concise normative sentence in `statement` and use additional fields for `scope`, `frequency`, `owner`, `verification`, and `evidence`. What matters is governing them **under the same control ID and version**.

### 2.1. Minimum Fields

| Field | Meaning | Example |
|---|---|---|
| **Control ID** | Durable identifier linking risks, requirements, tests, and findings. | `CTRL-AUTHZ-01` |
| **Statement** | **Mandatory** action or state, phrased unambiguously. | “APIs must check permissions per resource on the server.” |
| **Scope/applicability** | Applications, assets, data classes, environments, and access paths involved. | Progress-reading APIs in `learning-progress-api`. |
| **Purpose/risk link** | Objective or threat scenario the control helps address. | Prevent cross-learner access. |
| **Trigger/frequency** | When is the control executed or required to be re-verified? | Every request; tested pre-release and after authorization changes. |
| **Owner/performer** | Who is accountable for the outcome and who executes it? | Service owner; developer implements; Operator operates. |
| **Acceptance criteria** | Verifiable pass/fail state. | Owner can read; others denied across all inventoried paths. |
| **Verification method** | Tests/reviews/runtime observations within which scope? | Integration tests, flow reviews, and deploy checks. |
| **Evidence expectation** | Provenance and freshness required for evidence. | CI run, build ID, code review, config/runtime snapshot. |
| **Failure handling** | How are deviations, missing evidence, or exceptions handled? | Open finding, block gate if over threshold, retest before closing. |

### 2.2. Using Evaluable Language

An organization may standardize **MUST**, **MUST NOT**, **SHOULD**, and **MAY**. When using `SHOULD`, define how non-applicability is documented; do not default recommended items into mandatory `PASS/FAIL` conditions like `MUST`.

Comparison:

| Weak Statement | Problem | More Verifiable Statement |
|---|---|---|
| “The system must be secure.” | Unclear threat, action, and criteria. | “Each profile-reading API must check profile permissions on the server before returning data.” |
| “Check permissions regularly.” | Unclear conditions and frequency. | “Enforce permission checks on every request and run regression tests when authorization logic changes.” |
| “Staff must follow least privilege.” | Unclear accounts, approvals, and checks. | “Production privileges must be granted per approved requests and reconciled against runtime permissions on a defined cadence.” |
| “Log all activities thoroughly.” | Vague; risks over-collecting sensitive data. | “Admin permission changes must emit an audit event with actor, action, outcome, and correlation ID; do not log credentials.” |
| “Patch vulnerabilities quickly.” | Unclear scope, risk rating, or verification method. | “Confirmed findings must have an owner, priority, policy-aligned SLA, and retest evidence before closure.” |
| “Enabling backups passes.” | Does not prove recoverability. | “In-scope backups must undergo scheduled restore tests; results are compared against approved RPO/RTO.” |

Timeframes, cadences, and severity tiers must be **defined by the organization based on risk, capability, commitments, and applicable obligations**. Do not hardcode unfounded “industry standard” thresholds into control statements.

## 3. From Risk Scenario to Control Statement

A statement has value when it answers **which risk is being reduced** and **which segment of the harm path the control affects**.

```mermaid
flowchart TD
    A["Assets + security objectives"]
    B["Threat scenario and assumptions"]
    C["Risk evaluation and risk appetite"]
    D["Control objective"]
    E["Control statement + scope + owner"]
    F["Implement control / procedure"]
    G["Testing, review, audit, runtime evidence"]
    H{"Does control pass & evidence suffice?"}
    I["Conclude within scope; monitor"]
    J["Finding, remediation, or risk decision"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Yes| I
    H -->|No / unclear| J --> F
```

### 3.1. Example: API Authorization Flaw

**Asset:** learner grade and progress data.

**Threat:** an authenticated user substitutes `learnerId` to read unauthorized data; the API checks authentication only without checking whether the subject is authorized on the requested record.

**Control objective:** prevent unauthorized subjects from accessing another person's progress.

**Control statement:**

> `CTRL-AUTHZ-01` – Every endpoint within platform scope reading or exporting progress data must verify the **authenticated subject's permissions on each requested resource** on the server side before processing data; unauthorized requests must be denied and events recorded per logging policy.

**Execution:** rely on server-controlled ownership or assigned-instructor relationships; never trust client-supplied IDs, `role`, or `ownerId`.

**Verification:** test authorized/unauthorized accounts across each read and export path; review bypass paths, security configurations, and deployed versions.

**Evidence:** test results with fixtures and commit, service policy review, relevant endpoint inventory, build artifacts, post-deploy check results.

**Residual risk:** if unassessed endpoints or export mechanisms remain, the conclusion must clearly record the **gap**, and cannot claim the control passes system-wide.

### 3.2. One Threat May Require Multiple Controls

For the risk of leaking progress data, API authorization is **preventive**, yet you may also need:

- **Identity/authentication:** ensure subject identity and identity assurance level are known.
- **Object-level authorization:** decide access per profile or class.
- **Storage/IAM:** workers and file stores hold only necessary privileges.
- **Data minimization:** return only fields needed by the feature.
- **Audit/monitoring:** record and detect anomalous access.
- **Response:** mechanisms to revoke credentials, contain impact, and investigate signs of abuse.

Do not write one giant control statement “must do all security” and assume one test covers it all. Split along **reasonable control objectives and owners**, link them via risk IDs, and avoid duplicating near-identical requirements.

## 4. Grouping Control Statements in a Framework

A control framework may organize statements by **protective purpose**, **technology scope**, **accountability**, or **operational phase**. These groupings support cataloging and assessment; they are not prerequisites for a statement to be valid.

| Group | Purpose | Example Control Statement |
|---|---|---|
| **Preventive** | Block exploit paths or errors before impact occurs. | “Every grade-edit action must be permission-checked by learner, class, and function on the server.” |
| **Detective** | Detect deviations or suspicious actions in time. | “Production IAM changes outside approved changes must generate an alert to the on-call contact.” |
| **Corrective** | Restore compliant state after detection. | “Confirmed findings must have an owner and retest before closure.” |
| **Recovery** | Restore data, services, and integrity after disruption. | “Restores from backup must be tested and compared against approved RPO/RTO targets.” |
| **Directive/governance** | Define accountability, decisions, and mandatory behavior. | “Critical control exceptions must be approved by an authorized role with scope and expiry.” |
| **Monitoring/assurance** | Maintain effectiveness evidence and detect control degradation. | “After ingress changes, actual network paths must be reconciled against the exposure baseline.” |

**One control can serve multiple groups.** For instance, periodic access reviews are detective when spotting excess privileges and corrective when initiating revocation; pre-approved provisioning is preventive. Specify the concrete steps to verify rather than substituting category labels for requirements.

### 4.1. Technical, Manual, and Hybrid Forms

| Form | Example Control Statement | Specific Assessment Approach |
|---|---|---|
| **Automated** | “The system denies unauthorized resource-level progress read requests.” | Unit/integration/security tests, config/runtime checks, bypass checks. |
| **Manual** | “The service owner must review and sign off on special privilege requests before grant.” | Population, review substance, authority, timestamps, outcomes. |
| **IT-dependent manual/hybrid** | “Service owners review privileged access reports exported by IAM on schedule.” | **Both** input data quality and review quality, plus revocation outcomes. |

Do not assume more automation always yields stronger assurance. A flawed automated rule or incomplete source data can still produce false `PASS` outcomes. Conversely, a signed manual review without data reconciliation is not strong enough evidence either.

## 5. Turning Statements Into Acceptance Criteria and Checks

A control statement expresses **what must be achieved**, whereas a **verification procedure** specifies how to check it. Verification procedures typically span multiple layers:

1. **Design review:** where does the control sit, does it address the right threat, are there bypass paths or common failure points?
2. **Implementation check:** do code, policies, configurations, permissions, and data sources reflect the statement?
3. **Operating check:** test actual behavior on the relevant build and environment; does it behave correctly when the control triggers?
4. **Continuous operational check:** are drift, monitoring owners, alerts, and post-change evidence present?

### 5.1. Test Mapping Table

| Control | Acceptance Criteria | Test / Review Method | Evidence to Retain |
|---|---|---|---|
| `CTRL-AUTHZ-01` | Valid subject reads; unauthorized denied; no in-scope cross-read paths. | Integration tests across identities and resources, service + export review. | CI run/build, fixtures, review records, post-deploy checks. |
| `CTRL-IAM-02` | No unapproved privileged access; expired privileges revoked. | Runtime IAM reconciliation, access reviews, and revocation tests. | Source snapshot, approvals, review decisions, revoke evidence. |
| `CTRL-LOG-03` | Admin permission change events emitted, delivered to sink, queryable, no secrets. | End-to-end log tests, access/retention inspection. | Correlation IDs, query outputs, log pipeline status. |
| `CTRL-CHG-04` | Security-relevant changes have proper pre-deploy approval and post-deploy checks. | Reconcile change/deploy population against records. | Change tickets, gate logs, runtime snapshots. |
| `CTRL-BACKUP-05` | Correct data restored within approved RPO/RTO for test scope. | Restore drill, result reconciliation, and timing measurement. | Restore report, targets, metrics, errors, and remediation. |
| `CTRL-EXC-06` | Exceptions valid only within approved scope, timeframe, authority, and conditions. | Test expired/out-of-scope exceptions, audit approvals, review residual risk. | Exception records, risk decisions, test gates, and expiry. |

Do not treat the number of passing tests as a **complete proxy** for a control. For instance, a `403` test can pass because the route does not exist or authentication failed, without proving object-level authorization. You need **positive controls** and confirmation that tests exercise the right control path.

### 5.2. Three Transparent Assessment Outcomes

| Status | Meaning | Next Decision |
|---|---|---|
| **PASS within scope** | Valid, current evidence supports selected criteria. | Maintain monitoring; record exact build, environment, timestamp, and limits. |
| **FAIL** | Tests/reviews show evidence the control does not meet requirements. | Create finding, assess risk, remediate, and retest. |
| **INSUFFICIENT_EVIDENCE** | No valid test results or inadequate scope/reliability. | Supplement evidence; do not default to pass. |

If a policy exception is approved under proper authority, a distinct status such as `EXCEPTION_APPLIED` can describe the **decision permitting deviation**. It does not turn a `FAIL` requirement into `PASS`, and must still show the risk owner, validity, expiration, and compensating measures.

## 6. Java/Spring Boot Example: Object-Level Authorization Control Statement

### 6.1. Context

The learning platform exposes `GET /api/learners/{learnerId}/progress`. Learners may view their own records; instructors may view records of learners in classes they oversee; others may not. The risk is **BOLA/IDOR**: an actor with a valid account swaps IDs to access another's resource.

**Control statement `CTRL-AUTHZ-01`:**

> Every request to read learner progress must verify permissions by **subject and `learnerId`** using a trusted server-side authorization source before returning data; API paths reading or exporting progress data must apply equivalent rules within approved scope.

**Verification conditions:**

- The learner owner can read their own record.
- Only assigned instructors may view learners within their assigned scope.
- Other learners and unassigned instructors are denied.
- Unauthenticated access must not return protected data.
- Corresponding download/export or batch paths are checked separately.
- Changes to authorization logic must trigger regression tests and update evidence.

### 6.2. Illustrative Control Implementation

The application may implement service-layer checks with Spring Security:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class ProgressService {
    private final ProgressRepository progressRepository;

    ProgressService(ProgressRepository progressRepository) {
        this.progressRepository = progressRepository;
    }

    @PreAuthorize("@progressAccess.canRead(authentication, #learnerId)")
    public ProgressView readProgress(long learnerId) {
        return progressRepository.loadView(learnerId);
    }
}
```

This is **illustrative code**, assuming `progressAccess` is a policy bean reading ownership/assignment relations from trusted data. Note:

- Method security is enabled and calls flow through the real proxy/control point without self-invocation or bypass flows.
- Checks use **real authentication** from the security context; never trust client-supplied `ownerId` or `role`.
- If the system has `export` endpoints, batches, workers, or direct queries, they must be verified within control scope.
- Do not equate `@PreAuthorize` appearing in code with **implementation effectiveness**: tests and release verification are required.

### 6.3. Verification With MockMvc

The example below assumes the application configures `MockMvc` with security filters and fixtures: `learnerId=42` belongs to `student-a`, while `student-b` lacks permissions on that resource.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProgressAuthorizationIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "student-a", roles = "STUDENT")
    void ownerCanReadProgress() throws Exception {
        mockMvc.perform(get("/api/learners/42/progress"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "student-b", roles = "STUDENT")
    void otherStudentCannotReadProgress() throws Exception {
        mockMvc.perform(get("/api/learners/42/progress"))
            .andExpect(status().isForbidden());
    }
}
```

Tests must exercise the real policy instead of mocking out `progressAccess`; this code alone is not enough to prove instructor access, export endpoints, or production state. For unauthenticated cases, depending on the authentication mechanism, the system may return `401` or a **deliberately designed** redirect/response; the essential security criterion is **never returning unauthorized data**.

### 6.4. From Code/Tests to Assurance

| Component | Data / Evidence Example | Limitation |
|---|---|---|
| Statement | `CTRL-AUTHZ-01` and API scope. | Missing endpoint inventory can omit access paths. |
| Design argument | Permissions bind subject–learner or instructor–class on server. | Sound design does not prove sound code/config. |
| Implementation review | Code review of `ProgressService` and all callers. | Does not cover code or configs outside review scope. |
| Behavior tests | Positive/negative MockMvc for each permission relation. | Fixtures and test paths must reflect reality; does not cover unwritten cases. |
| Release evidence | Build/commit, active config, CI results, and review findings. | CI passing does not prove production matches staging. |
| Operating evidence | Deploy checks, audit logs/alerts, incidents/findings if any. | A snapshot reflects only the observed moment. |

**Accurate conclusion:** “Control passes tested criteria on build X in environment Y; paths Z remain unassessed/missing,” rather than “the platform has no authorization vulnerabilities.”

## 7. Operational and Manual Control Statement Examples

A control framework must cover both **application behavior** and **governance and operational procedures**, not just technical APIs.

### 7.1. Production Privilege Management

**Statement `CTRL-IAM-02`:**

> All privileged access to in-scope production systems must have an approved request prior to grant, be assigned at least privilege, and be reviewed on schedule by asset owners; privileges found no longer valid must be revoked and verified at the authoritative IAM source.

**Execution:** provisioning workflow, approver restrictions, trusted IAM source, actual permission reconciliation.

**Test:** sample privilege grants, verify approval preceded grant, compare against role mapping; verify revocation outcome at the authoritative IAM source.

**Evidence:** full population, per-entitlement decisions, timestamps, reviewers, grant/revoke events, reconciliation results.

**Uncertainty:** a CSV missing service accounts or inherited permissions is **insufficient** to prove all privileges were reviewed. A signed manual approval does not guarantee actual permissions are correct.

### 7.2. Administrative Audit Logging

**Statement `CTRL-LOG-03`:**

> When administrative permissions change in an in-scope application, the system must record an audit event containing subject identifier, action, target, outcome, and timestamp, forwarded to the approved logging system; content must not contain credentials or unnecessary data.

**Test:** perform a permission change in an authorized test environment; verify event generation, arrival at the log sink, queryability, and absence of secrets.

**Evidence:** test run, correlation ID, record in protected sink, log pipeline health, read permissions and retention per policy.

**Limitation:** merely “enabling logging” does not prove events are actually emitted, shipped, stored, and queryable. Logging also does not replace authorization.

### 7.3. Exception Review and Approval

**Statement `CTRL-EXC-06`:**

> Any temporary non-compliance with a security standard eligible for an exception must have a record specifying the clause, asset, risk assessment, compensating measures, and expiration date; authorized roles must approve prior to application, and exception conditions must be monitored and re-verified upon scope changes or expiration.

**Test:** check exceptions with valid/invalid IDs, assets, versions, approvers, and expirations; reconcile compensating control evidence against runtime state.

**Evidence:** exception register, risk owner decision, reviewer records, policy revision, test gates, and remediation status.

**Limitation:** following approval procedures is evidence of the **decision**, and does not by itself prove the weakness is fixed or compensating controls are effective.

## 8. Mapping Frameworks, Avoiding Duplication, and Preserving Traceability

Organizations may reference control frameworks such as **ISO/IEC 27001 and ISO/IEC 27002**, **NIST SP 800-53**, or **CIS Controls**, depending on goals and scope. These sets do not share the same structure, objectives, or assessment requirements. This learning material uses **self-defined illustrative control IDs**, without asserting clause codes from an external standard.

The purpose of mapping is managing **many-to-many** links:

- **One risk** may require multiple statements (authorization, logging, recovery).
- **One statement** may support multiple objectives and multiple policy requirements.
- **One implemented control** may partially satisfy multiple statements.
- **One piece of evidence** may support multiple statements, provided it matches each statement's exact scope and criteria.

### 8.1. Illustrative Mapping Table

| Risk / Scenario | Internal Control Statement | Implementation | Verification | Status |
|---|---|---|---|---|
| `R-AUTHZ-01`: unauthorized progress read | `CTRL-AUTHZ-01` | Service-level object authorization. | Owner/non-owner tests, API review. | Pending new build evidence. |
| `R-PRIV-02`: personal data in audit logs | `CTRL-LOG-03` | Audit event allowlist and log sink. | Inspect payload/retention/log access. | Requires runtime verification. |
| `R-IAM-03`: overly broad production access | `CTRL-IAM-02` | IAM approvals + access reviews. | Population, approvals/revokes, and reconciliation. | Open finding present. |
| `R-GOV-04`: uncontrolled exceptions | `CTRL-EXC-06` | Exception workflow with expiry. | Audit records/gates/revocation. | Under assessment. |

Never flip illustrative status labels to `PASS` without executing verification. Tables must link to the **version of the framework mapping and control statement** so you can explain why previously sufficient evidence has expired.

### 8.2. Principles for Quality Mapping

1. **Do not equate by name:** two controls containing “access control” may differ in conditions, scope, or objectives.
2. **Map condition by condition:** if standard A requires periodic access reviews while the internal statement checks only at grant time, the mapping can only be **partial**.
3. **Preserve provenance:** requirement source, version, timestamp, and mapping interpretation.
4. **Separate requirements from evidence:** an artifact must not be reused as evidence for something it does not prove.
5. **Assign accountability:** when one control serves multiple obligations, clarify who owns implementation and who verifies per scope.
6. **Re-evaluate upon change:** updates to frameworks, architecture, vendors, environments, or risks can invalidate older mappings.

## 9. Claim – Argument – Evidence at the Control Statement Level

**Claim – Argument – Evidence (CAE)** structures **what is claimed, why, and what proves it**. The control statement is the anchor for selecting claims and acceptance conditions.

### 9.1. CAE Example

**Control statement:** `CTRL-AUTHZ-01` – verify permissions per learner on the server.

**Claim:** “On `release-R` within the inventoried progress-reading API scope, subjects lacking permissions for the requested learner do not receive data.”

**Argument:**

1. The API inventory and in-scope read/export flows are defined.
2. All in-scope read paths invoke an enforcement point backed by server-trusted authorization relations.
3. Positive/negative tests using distinct identities and fixtures demonstrate allowed/denied behavior.
4. Code reviews and post-deploy checks tie results to the actual running build/configuration.
5. Findings, exceptions, and untested cases are surfaced independently in the assessment.

**Evidence:** API inventory, data-flow/threat model, code reviews, integration security test reports, commit/build IDs, runtime revision, external application checks if relevant, finding tracker.

**Limitation:** a successful test on staging does not prove uninventoried endpoints are protected or production config matches staging. Claims hold only within the proven scope and point in time.

### 9.2. Diagrammatic View

```mermaid
flowchart LR
    R["Risk R-AUTHZ-01"] --> O["Security objective"]
    O --> S["Statement CTRL-AUTHZ-01"]
    S --> I["Application control + owner"]
    I --> T["Test/review/runtime checks"]
    T --> E["Evidence per build/environment"]
    E --> C{"Claim well-founded?"}
    C -->|Yes| P["PASS within scope"]
    C -->|Fail/missing| F["Finding or missing evidence"]
    F --> A["Remediation / risk decision"]
    A --> T
```

This chain must exist as **real links** in records—IDs of risks, controls, tests, artifacts, and assessment outcomes—not just a presentation diagram.

## 10. Design Effectiveness and Operating Effectiveness

Two frequently confused assessment layers:

| Perspective | Question | Evidence Examples | Limitations |
|---|---|---|---|
| **Design effectiveness** | If operating as designed, can the control mitigate the right risk? | Threat model, policy logic, architecture review. | Sound design does not prove code/config is right. |
| **Implementation** | Is the measure actually placed in the right spots with sufficient scope? | Code review, IaC/config, role mapping, change records. | Source code/config may differ from live runtime state. |
| **Operating effectiveness** | Did the control operate properly, on time, and consistently during the assessed period/environment? | Behavioral tests, runtime snapshots, end-to-end logs, audit samples. | Results are bounded by timestamp, sample, and test conditions. |

For instance, the statement “all production permissions are reviewed periodically” may have good design and full procedural steps, yet the actual IAM report omits service accounts. A manager signing off on an incomplete set **does not prove** the control passes across the whole scope.

### 10.1. Signs of Weak Assurance

- Only a checklist “Control implemented = Yes,” lacking execution data.
- Statement and tests mismatch in scope: statement requires **all export APIs**, while tests check only one endpoint.
- Missing build/version, environment, or permission source; hard to reproduce results.
- A “403” test with no “200” positive baseline, leaving unclear which control caused denial.
- Last month's CI results still showing `PASS` after authentication or ingress changed.
- Findings closed on a fix commit without retesting the deployed release.
- A valid exception rolled into “control passing,” skewing residual risk reporting.

## 11. Control Statement Template Manageable as Data

An organization can store its catalog in YAML/JSON/database to manage versions, owners, mappings, checks, and assurance states. Example (**not a standard format**):

```yaml
control_id: "CTRL-AUTHZ-01"
catalog_revision: "example-2026-r1"
title: "Object-level authorization for learner progress"
objective: "Prevent unauthorized disclosure of learner progress"
threat_refs:
  - "R-AUTHZ-01"
statement: >-
  Every in-scope API reading or exporting learner progress
  must verify the authenticated subject's authorization
  for the requested learner resource on the server.
scope:
  system: "learning-progress-api"
  data: "learner-progress"
  environments: ["production"]
  interfaces:
    - "GET /api/learners/{learnerId}/progress"
    - "related export/download endpoints"
owner_role: "learning-service-owner"
implementer_roles:
  - "backend-engineering"
  - "platform-operator"
trigger:
  runtime: "Each data access request"
  reassessment: "API, role, ownership or identity-provider change"
acceptance_criteria:
  - "Allowed user can access an authorized learner record"
  - "Unassigned user cannot access another learner's record"
  - "All in-scope routes are assessed"
verification:
  - "Integration authorization tests with real policy behavior"
  - "Code and route inventory review"
  - "Relevant deployment/configuration check"
evidence_refs:
  - "<actual-ci-artifact>"
  - "<approved-code-review>"
  - "<runtime-verification-artifact>"
assurance:
  status: "INSUFFICIENT_EVIDENCE"
  reason: "Export route has not yet been tested"
  assessed_build: "<build-id>"
  assessed_at: "<timestamp>"
open_findings:
  - "<finding-reference-if-any>"
exception_refs: []
```

This is a **template to visualize data relationships**, not an actual assessment result or automatically compatible with any tool. Do not mark `PASS` just because fields contain text; evidence must point to **existing artifacts**, properly scoped, with provenance, timestamps, versions, and qualified verifiers.

### 11.1. Versioning and Conclusion Immutability

When changing a statement, scope, or acceptance criteria, maintain versions or changelogs and evaluate impact on:

- Does prior release evidence still support the updated statement?
- Which test cases, manual controls, and runbooks need updates?
- Do open findings and exceptions link to an obsolete version?
- Are audit reports comparable across periods under the same definition?
- Who approves catalog updates, and when do they take effect?

Do not **silently edit** a statement from “all APIs” to “some APIs” to turn KPIs green. If scope must narrow for valid reasons, govern the decision, effective date, and rationale.

## 12. Turning Control Statements Into Tasks and Responsibilities

A statement needs clear owners and lines of accountability to be executed. Example for `CTRL-AUTHZ-01`:

| Role | Responsibility |
|---|---|
| **Risk owner** | Decides residual risk treatment within authority per appetite/limits. |
| **Service owner** | Accountable that the control is implemented in the service and remediation is resourced. |
| **Security architect/control designer** | Defines objectives, scope, threats, verification criteria; reviews design logic. |
| **Backend developer** | Implements server-side authorization, updates tests, and fixes related findings. |
| **Operator/platform** | Deploys right build/config, monitors drift, provides operational evidence. |
| **Assurance reviewer** | Assesses evidence quality and concludes in-scope pass/fail status. |
| **Independent auditor (if any)** | Evaluates design/procedures/evidence per audit scope; reports findings. |

**RACI** can distinguish `Responsible`, `Accountable`, `Consulted`, `Informed` per step; do not assign only “Security team” as owner of all controls. The authority to **design**, **execute**, **accept risk**, and **independently assess** should not default to the same person.

### 12.1. Handling Failures

1. Log a finding with control ID, test/evidence, build/environment, impact, and assumptions.
2. Triage severity by threat and consequence, not solely scanner labels.
3. Assign action owner and deadline per risk limits; escalate when exceeding thresholds.
4. Fix the control or apply suitable mitigations; if requesting an exception, secure authorized decision with scope and expiry.
5. Re-verify using the same attack path and needed variants.
6. Reviewer confirms evidence before closure; update residual risk, claims, and mappings.
7. Feed lessons into tests, runbooks, catalogs, or guardrails to reduce recurrence.

Never treat `Risk Accepted` as equivalent to `Remediated`; risk-retention decisions must be tracked separately.

## 13. Continuous Assurance at the Control Statement Level

A control statement should not be inspected only during year-end audits. Maintain **effectiveness evidence** across changes and time:

| Event | Why Reassess? | Evidence or Action |
|---|---|---|
| Adding endpoints or export flows | Expands data access surface beyond legacy APIs. | Update scope, threat model, permission tests, claims. |
| Changing roles/SSO/JWT issuer | Source and interpretation of permissions may shift. | Test identities, token claims, authorization. |
| Changing ingress or cloud IAM | Runtime exposure and service privileges may differ. | IaC/runtime review, network path tests, actual permissions. |
| Upgrading Spring Boot/Security | Filter chain, routing, or defaults may be impacted. | Regression tests, config comparison, post-deploy verification. |
| Audit finding or incident | Exposes control flaw or flawed assumption. | Triage, root cause, remediation, and retest. |
| Old evidence expires or loses source | No longer supports near-current conclusions. | Recollect; report insufficient evidence if needed. |
| Control owner or standard changes | Accountability and acceptance criteria may shift. | Catalog review, version mapping, new decision. |

### 13.1. Useful Metrics

| Metric | Question Answered | Caution |
|---|---|---|
| Share of critical statements with clear owner and scope | Is someone accountable for each necessary control? | Complete metadata does not prove effectiveness. |
| Share of statements with verification mapping | Is there a method to test the conclusion? | A superficial test mapping may lack scope. |
| Share of statements with current valid evidence | Where does current assurance stand? | Check provenance, scope, and quality, not mere file presence. |
| Open control failures and overdue findings | Which risks exceed limits? | Judge by severity/context, not raw count alone. |
| Count of statements in `INSUFFICIENT_EVIDENCE` | Where are the proof gaps? | Never treat this status as pass. |
| Share of exceptions nearing/past expiration | Are temporary deviations truly governed? | Valid exceptions remain a type of residual risk. |
| Rate of changes triggering re-verification | Is evidence refreshed when architecture evolves? | Missing triggers create falsely green KPIs. |

A useful assurance dashboard links **each control statement** to requirements, risks, assets, current evidence, findings, and owners; viewers can understand **why a status is rated passing or failing**.

## 14. Case Exercise: Writing and Verifying Control Statements

### Context

A Java/Spring Boot learning platform prepares to release three changes:

1. Add `POST /api/courses/{courseId}/grades/exports` so teachers export class grades into object storage.
2. Migrate API authentication to JWTs from a new IdP; some legacy tokens remain valid during transition.
3. Change logging configuration: the app still logs events locally, yet the forwarder shipping audit logs to the central system occasionally fails.

The organization drafted three control statements:

- **S1:** “APIs must be secure.”
- **S2:** “Review permissions regularly.”
- **S3:** “Always log thoroughly.”

The dev team reports CI is green, reviewers signed the checklist, and they want to assert all three controls are `PASS`.

### 14.1. Practice Tasks

1. Point out **at least three ambiguities** in each statement S1–S3: scope, action, conditions, data, roles, or evidence.
2. Rewrite them into **three control statements with ID, scope, owner, trigger, and acceptance criteria**: (a) export creation/download authorization, (b) token and permission verification during IdP transition, (c) end-to-end audit logging.
3. For the export feature, identify **attack paths** when altering `courseId` or `exportId`. Why does a passing `TEACHER` role test fail to prove object-level authorization?
4. Write a **claim, argument, and at least four pieces of evidence** for the authorization statement; separate code, test, IAM/storage, and runtime evidence.
5. For the IdP switch, propose tests for wrong issuer, wrong audience, expired tokens, and invalid roles/permissions; identify assumptions to verify while legacy tokens remain valid.
6. For logging, design a test creating a simulated privilege-change event, tracing it from application to log sink, and checking permissions and content confidentiality.
7. Select `PASS`, `FAIL`, or `INSUFFICIENT_EVIDENCE` for each control **based on the given facts**; list evidence needed to change the conclusion.
8. Propose how to display an approved exception on a dashboard without **distorting** the percentage of truly passing controls.

### 14.2. Self-Check Hints

- S1 must distinguish **permission to create a job** from **permission to download the file**; both must check class or resource ownership, not just a generic role.
- S2 must record who reviews, which permission targets, before/after which events, and confirmation evidence, especially during an IdP migration.
- S3 must specify critical events, transport path, storage location, queryability, and rules against logging secrets.
- **Green CI** proves only that executed tests passed in that test environment and scope. A signed checklist does not prove runtime behavior or log pipelines work completely.
- When valid evidence is absent, select **`INSUFFICIENT_EVIDENCE`**. Where checks already confirmed audit logs fail to reach the required destination, the status is **`FAIL`**, requiring a finding and remediation.
- A valid exception is tracked separately with **risk owner, scope, expiry, and compensating controls**, not replacing the conclusion on control effectiveness.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “Having a list of controls satisfies the framework.” | A list only states expectations; you must prove design, implementation, and operating effectiveness. |
| “A statement is a tool name.” | Statements should define control objectives and behaviors; tools are specific implementations. |
| “One passing test proves the entire statement.” | Examine scope, entry points, data, conditions, and environment tested. |
| “More statements mean more security.” | Overlap, ambiguity, or unowned statements weaken governance. |
| “One control maps to exactly one risk.” | Risks and controls typically relate many-to-many; govern specific mappings and conditions. |
| “Missing evidence means an incident occurred.” | Missing evidence lowers confidence in conclusions; it does not confirm an incident. |
| “An approved exception turns the control into PASS.” | An exception is a separate risk decision; findings and control status must remain transparent. |
| “Code is fixed, so the finding can close.” | Requires deployment, checking the exact attack path, and retesting on the relevant version. |
| “Statements do not need updates when systems change.” | Scope, risk, trust boundaries, and evidence can expire; manage versions and reassessments. |
| “Mapping two frameworks by clause title is enough.” | Must verify individual requirements, scope, and evidence; mappings may only be partial. |

## Summary

A **control statement** turns a **control objective** into an assignable, implementable, and verifiable requirement inside a **control framework**. A good statement clearly defines **targets, mandatory states/actions, scope, triggers, accountable owners, and passing criteria**. In security assurance, credible conclusions must connect **risk → control statement → implementation → test/audit → build- and environment-linked evidence → finding/remediation → residual risk and reassessment**. What matters is not merely writing an accurate statement, but proving that the measure it describes **genuinely operates within the declared scope**.
