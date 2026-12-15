# Requirement Acceptance

## Learning objectives

After this lesson, you will be able to:

- Explain **security requirement acceptance** across two distinct contexts: **approving requirements for baselining** and **accepting requirement fulfillment based on evidence**.
- Distinguish **requirement acceptance**, **acceptance criteria**, **verification**, **validation**, **sign-off**, **risk acceptance**, **exceptions/waivers**, and **release approval**.
- Convert a broad security statement into a requirement that is **properly scoped, owned, backed by verifiable criteria, specifies failure scenarios, and traces to risks**.
- Design an acceptance workflow covering requirement quality reviews, agreeing on verification methods, checking evidence, handling deviations, and obtaining authorized sign-offs.
- Execute acceptance across authentication/authorization, data, APIs, cryptographic keys, logs, networking, and asynchronous processing in Java/Spring Boot systems.
- Build a **Requirements Traceability Matrix (RTM)** and **Claim – Argument – Evidence** records clearly tracking `PASS`, `FAIL`, `INSUFFICIENT_EVIDENCE`, and exceptions.
- Identify when **accepted requirements must be re-evaluated** due to architecture, environment, policy, threat changes, or expired evidence.

## 1. What does "requirement acceptance" mean?

In systems engineering, a *requirement* is a condition or capability a system must satisfy. A **security requirement** concretizes a security objective into an evaluable behavior, boundary, or property—for example: "Only instructors assigned to a class with active valid permissions may view that class's gradebook."

The phrase **requirement acceptance** causes confusion because it happens at **two different points in time**:

1. **Approving the requirement itself (requirement approval/baselining):** stakeholders agree the requirement is clearly written, aligned with risks and obligations, feasible, owned, prioritized, and paired with acceptance criteria; it enters a controlled baseline.
2. **Accepting fulfillment of the requirement (acceptance of fulfillment):** an authorized party reviews evidence demonstrating the implementation or control met **acceptance criteria** within the exact tested scope, build, environment, and point in time.

These two decisions are **not interchangeable**. A brilliantly written, approved requirement may still be unimplemented; a passing test may still be insufficient for acceptance if it missed the target threat or the initial requirement was incomplete.

### 1.1. Opening example

A learning platform exposes the endpoint:

```text
GET /api/courses/{courseId}/grades
```

The development team proposes a requirement: "Only authorized teachers may view gradebooks." This points in the right direction yet cannot be baselined: does **authorized** mean a global role or per-course assignment? Are there separate tenants/schools? What if an assignment was just revoked? If the policy service is unreachable, how must the API behave? What evidence proves access is blocked across **every read path**?

Clarified requirement:

> **SR-AUTHZ-001:** In production, when a principal requests grades for `courseId`, the API returns data only if the principal is authenticated and server-side policy confirms `VIEW_GRADES` permission on that course within the exact tenant at processing time; if conditions fail or permissions cannot be verified, the system discloses no grades. Related direct/asynchronous access paths must enforce equivalent controls per approved scope.

Stakeholders can **approve this requirement** along with acceptance criteria and owners. Yet only after code reviews, positive/negative tests, proper configurations, and version-bound verification evidence should **acceptance of fulfillment** be considered.

### 1.2. Requirement acceptance differs from risk acceptance

| Concept | Decision being made | Accurate outcome |
| --- | --- | --- |
| **Requirement approval** | "Is this a needed requirement, stated clearly and verifiably?" | Added to baseline with version, owner, criteria. |
| **Requirement verification** | "Does the implementation satisfy the defined conditions?" | Scoped evidence and test/review results. |
| **Requirement acceptance** | "Is evidence sufficient for an authorized party to accept within this scope?" | Grounded decision; clear pass/fail/unknown. |
| **Risk acceptance** | "Does the organization accept remaining residual risk within authority?" | Separate risk record, with conditions/expiry where applicable. |
| **Exception/waiver** | "Is a deviation from an internal requirement permitted within a defined scope?" | Tracked exception, never disguised as control PASS. |
| **Release approval** | "Is the release fit for deployment to the target environment?" | Aggregate decision across multiple criteria, not one requirement. |

**RISK_ACCEPTED does not mean REQUIREMENT_PASSED.** When a control falls short, verification status must stay truthful; risk acceptance, if permitted, lives in a separate record. Never use internal exceptions to self-waive mandatory legal or contractual duties.

## 2. Role of requirement acceptance in security assurance

The **SECURITY_SECURITY_ASSURANCE** service centers on **evidence-based evaluation** that systems meet security objectives—from risks, requirements, and security controls to tests, audits, findings, and remediation. Thus, requirement acceptance is the **bridge between organizational commitments and proven reality**.

```mermaid
flowchart TD
    A["Business objectives, assets, risk and obligations"]
    B["Security objectives and requirement draft"]
    C["Review quality, scope, owner and acceptance criteria"]
    D{"Requirement baseline approved?"}
    E["Clarify and revise requirement"]
    F["Design controls and verification plan"]
    G["Implement + collect evidence"]
    H["Test, review, analyze and reconcile coverage"]
    I{"Acceptance decision in defined scope"}
    J["Accepted / PASS with evidence"]
    K["FAIL or INSUFFICIENT_EVIDENCE"]
    L["Finding, remediation, reassessment"]
    M["Monitor changes and evidence expiry"]
    A --> B --> C --> D
    D -->|No| E --> B
    D -->|Yes| F --> G --> H --> I
    I -->|Criteria met| J --> M
    I -->|Not met / unknown| K --> L --> H
    M -->|Change or new threat| B
```

The chain requires **traceability**:

```text
Risk R-01: Cross-tenant grade disclosure
  → Objective SO-01: Confidentiality of academic grades
    → Requirement SR-AUTHZ-001: Object- and tenant-level authorization
      → Control design C-AUTHZ-01: Server-side policy and denied access
        → Implementation: GradeService + policy + storage access model
          → Verification: MockMvc, policy tests, IAM/runtime review
            → Evidence: test report/build, effective permissions, logs
              → Acceptance decision: scope, result, owner, date
                → Finding / exception / reassessment when needed
```

A requirement lacking a clear risk or objective wastes effort; a critical risk lacking a requirement/control leaves a gap. **Requirement acceptance must examine both statement quality and traceability back to what needs protecting.**

## 3. Criteria for accepting a security requirement into baseline

Requirements must meet quality bars before teams commit to implementing them. Never use vague lines like "the application must have good security" as acceptance criteria.

### 3.1. Attributes of a good requirement

| Attribute | Verification question | Signs of inadequacy |
| --- | --- | --- |
| **Necessary/relevant** | Which objective, threat, risk, or obligation does it solve? | "Just turn on all security features" with no target. |
| **Clear/unambiguous** | Do implementers and testers interpret the exact same behavior? | Undefined words like "strong enough", "fast", "timely". |
| **Atomic/cohesive** | Can each major obligation be verified independently? | Mixing MFA, logs, backups, and encryption in one sentence without split criteria. |
| **Bounded scope** | Applies to which actors, systems, data, environments, transactions? | "All data is always safe" lacks scope. |
| **Feasible** | Is there a viable solution within resources without breaking other goals? | Demanding zero downtime and zero risk unconditionally. |
| **Verifiable** | Can it be tested, inspected, analyzed, or demonstrated? | "System is completely trustworthy". |
| **Traceable** | Links to risks, controls, design, tests, and evidence? | Requirement ID unlinked to assets/owners. |
| **Consistent** | Conflicts with other requirements or policies? | "Store no logs" alongside requiring audit trails. |
| **Prioritized** | Clear criticality, release gating, and authority? | Marking everything Critical without rationale. |
| **Maintainable** | Versioned with update triggers when scope shifts? | Requirement buried in emails with no owner. |

A single requirement need not rely on a single test. Critical security requirements often need **multiple evidence types** to prove full in-scope behavior.

### 3.2. From vague statements to acceptable requirements

| Vague statement | Verifiable requirement | Minimum suggested evidence |
| --- | --- | --- |
| "Passwords must be strong." | Passwords must follow the approved password policy regarding length, blocklists, rate limits, storage, and recovery flows. | Policy revision, positive/negative tests, password storage design. |
| "APIs must be secure." | Grade APIs return data only to principals authorized for the exact course/tenant; denials leak no grades. | Object authz tests, code reviews, runtime controls. |
| "Data must be encrypted." | Gradebook data is encrypted at rest and in transit per approved cryptographic profile, with clear key lifecycles/KMS scopes. | Configs, KMS policies, decrypt/negative tests, key inventory. |
| "System must log completely." | Successful/denied exports emit audit events with actor/resource/action/outcome/time, excluding raw grades/tokens. | Event schemas, log-to-sink samples, negative error-path tests. |
| "Backups must be ready." | Data and key dependencies recover via approved procedures meeting service RTO/RPO in scoped DR drills. | Restore outcomes, integrity checks, RTO/RPO evidence. |
| "Partners cannot grab excess data." | Outbound analytics events contain only fields approved by schema revision and destination ID; non-allowlisted fields are stripped/blocked. | Contract tests, payload/egress reviews, transfer decisions. |

**Table examples do not dictate fixed algorithms, durations, or compliance numbers.** Details like cryptoperiods, RTO/RPO, or log retention must be determined from risks, business goals, and applicable rules before becoming acceptance criteria.

### 3.3. Minimum metadata of a requirement

Record:

- **Requirement ID, title, version, and statement**.
- Origin: security objective, risk scenario, policy/standard, contract, or applicable obligation.
- **Scope**: application/service, actors, assets, data, environment, region, release.
- Priority/severity and **accountable requirement owner**.
- Acceptance criteria, negative/failure behaviors, and verification methods.
- Implementation/control owners, reviewers, approvers/risk authorities.
- Links to designs/ADRs, code/configs, tests, evidence, and findings.
- Status, decision date, validity, exceptions, reassessment triggers.

The **requirement owner** is not necessarily the developer writing code. Those defining what needs protection (data/business/security owners) and those implementing controls hold distinct duties; handoff points must appear in the record.

## 4. Acceptance criteria: bridging prose and evidence

**Acceptance criteria** are concrete conditions deciding whether a requirement is satisfied within scope. Criteria must be defined **prior to testing**; otherwise teams easily shift goalposts after seeing results to force a "pass".

### 4.1. Structure of acceptance criteria

A security requirement should cover:

1. **Preconditions:** user state, data, versions, and environmental assumptions.
2. **Stimulus/action:** requests, jobs, events, permission edits, or failure scenarios.
3. **Allow behavior:** valid operations continue working.
4. **Deny/failure behavior:** unauthorized or indeterminate attempts are rejected, held, or restricted per policy.
5. **No-leak/no-side-effect condition:** no data/secrets leaked, no jobs created, no files exported, no out-of-scope audit disclosures.
6. **Coverage/population:** which roles/tenants/objects, endpoints, data types, environments, and bypass paths must be tested.
7. **Evidence/measurement:** how measured, artifacts, expected results, tolerances if any.
8. **Decision authority:** who confirms criteria and who holds authority to accept results.

For example:

```text
Requirement: SR-AUTHZ-001
Given: teacher-a has VIEW_GRADES on course 42 in tenant A
When: teacher-a calls GET /api/courses/42/grades
Then: authorized grade DTOs are returned.

Given: teacher-b has the same TEACHER role but no assignment to course 42
When: teacher-b calls the same endpoint
Then: no grade data is returned and the request is denied.

Given: a teacher from tenant A targets course 99 in tenant B
When: the endpoint is called
Then: the request cannot read tenant B records.

Given: the policy source is unavailable
When: the endpoint is called
Then: the system does not grant access based on role alone.
```

### 4.2. Criteria must cover both positive and negative cases

Testing only negative cases leads to **deny-all**: everything returns 403, security looks satisfied, yet the feature is unusable. Testing only positive cases permits **allow-all**: valid users succeed yet unauthorized users also get through.

Proper acceptance proves **both valid access works and invalid access is blocked**, while verifying zero unauthorized side effects.

| Case | Expected behavior | Why needed |
| --- | --- | --- |
| Teacher assigned to course 42 | Allowed to view scoped grade DTOs. | Avoids false PASS from deny-all. |
| Teacher with same role yet unassigned | Denied; returns no grades, creates no exports. | Catches BOLA/IDOR. |
| Tenant A teacher accesses tenant B course | Denied without cross-tenant data leakage. | Verifies tenant isolation. |
| Unauthenticated principal | Denied reading grades. | Verifies AuthN boundary. |
| Permission revoked right before request | Denied per active policy. | Catches stale claims/caches. |
| Policy store errors | Does not permit solely for lacking a decision. | Fail-safe in indeterminate states. |
| Alternate API/worker/download paths | Cannot bypass requirement. | Checks path completeness. |

### 4.3. Quantitative and nonfunctional requirements

Some requirements need **measurable thresholds**, yet figures must have origins:

- RTO/RPO: chosen from business impact and recovery policies.
- Session timeouts: based on threat/risk, UX, and operating context.
- Audit retention: based on policies, contracts, obligations, and investigative needs.
- Rate limits/abuse thresholds: based on workload capacity and threat models.
- Coverage targets: e.g., all endpoints in a **completely inventoried** resource class, not a few cherry-picked URLs.

If using a target like "100% of critical APIs enforce object authorization", define the **denominator** of APIs and how unregistered APIs are discovered. Never claim 100% over an incomplete list.

### 4.4. Criteria should not rigidly dictate implementation details

Requirements specify **target outcomes**, whereas design/control specifies **how to achieve them**. For instance, "only role TEACHER may access" may be the **wrong requirement** if it omits object relationships. Conversely, "must have `@PreAuthorize` on line 18" is an **implementation constraint**; it fails to fit if the system uses a policy engine, gateway, or equivalent guard.

Accepting an alternative solution must rest on whether it satisfies the **security property and evidence**, not syntactic similarity to a template.

## 5. Distinguishing verification and validation

When evaluating requirements:

- **Verification:** does the implementation satisfy the defined requirement/specification and criteria?
- **Validation:** do the requirement and solution genuinely address protection needs, usage scenarios, risks, and business goals?

For example, a team writes "only role TEACHER may view gradebooks", builds code/tests, and everything passes. **Verification against a weak requirement** passes, yet **validation** fails because one teacher must not view every class. Hence, requirement acceptance examines both **correctness of what is required** and **evidence of fulfillment**.

### 5.1. Verification methods

| Method | What it checks | Example | Limitations |
| --- | --- | --- | --- |
| **Inspection/review** | Docs, code, configs, permissions, designs. | Reviewing annotations, IAM policies, data schemas. | Good code does not prove runtime enforcement. |
| **Static analysis** | Detectable patterns/flaws in source/IaC/dependencies. | SAST, secret scanning, IaC rules. | False positives/negatives; struggles with business logic. |
| **Automated testing** | Behavior in one environment/fixture. | MockMvc object-authz; outbound schema contract tests. | Does not auto-cover all paths, data, or production. |
| **Integration/system testing** | Interactions across components. | API → queue → worker → storage → download. | Sandboxes may differ in IAM/network from production. |
| **Analysis/modeling** | Reasoning/quantification across architecture/threats/metrics. | Threat coverage, capacity models, key dependency analysis. | Depends on assumptions and input data reliability. |
| **Demonstration/operation** | Observed ability to perform operational tasks. | Restore drills, key rotations, failover tests. | One drill does not prove continuous readiness. |
| **Runtime evidence/auditing** | Production configs and behaviors within scope. | Effective IAM, flow logs, KMS events, alerts. | Snapshots/logs may lack coverage or drop events. |

**No single evidence type is "strongest" for every requirement.** Many claims require combining design reviews, tests, and runtime evidence.

### 5.2. Design, implementation, and operating effectiveness

| Evaluation layer | Question | Evidence |
| --- | --- | --- |
| **Design effectiveness** | If deployed as described, does the control mitigate the threat and requirement? | DFD, security design reviews, threat models, ADRs, acceptance criteria. |
| **Implementation effectiveness** | Did code/configs execute the design properly? | Code reviews, unit/integration tests, IaC, deployment records. |
| **Operating effectiveness** | Does the control stay effective in live operations? | Runtime permissions, logs, alerts, periodic tests, drift reviews. |

"Design approved" cannot be relabeled "requirement fulfilled in production". State **which layer is being accepted** and avoid mixing layers.

## 6. Baselines, traceability, and change management

### 6.1. What is a requirement baseline?

A **baseline** is an agreed, versioned set of requirements used as the reference anchor for design, implementation, testing, and acceptance. Baselines are not frozen forever; when threats, data, purposes, or applicable laws evolve, requirements change via **change control**.

For example:

```text
Baseline B1:
 SR-AUTHZ-001 rev1: TEACHER may read grades of assigned courses.

Change C-021:
 Support staff gains limited incident-only access.
 → New actor / privilege / purpose / audit requirement.
 → Security + Data owner impact review.

Baseline B2:
 SR-AUTHZ-001 rev2: precise TEACHER and incident-support policy.
 SR-AUDIT-004 rev1: ticket-bound, audited support access.
```

Tests executed against rev1 cannot automatically serve as sufficient evidence for rev2. Tests and decisions must **bind to requirement versions**.

### 6.2. Requirements Traceability Matrix (RTM)

| Req ID / rev | Risk / objective | Control location | Verification IDs | Evidence / outcome |
| --- | --- | --- | --- | --- |
| `SR-AUTHZ-001/r2` | Grade confidentiality, cross-tenant access. | Spring policy, worker, download authz. | `T-AUTH-01..08`, effective IAM review. | Build+test refs; worker path under-assessed → `INSUFFICIENT_EVIDENCE`. |
| `SR-DATA-002/r1` | PII minimization in exports. | DTO/schema, CSV generator, logging. | `T-DATA-01..05`. | Schema and log-to-sink tests. |
| `SR-KEY-003/r1` | Keys protected by scoped KMS. | KMS policy, key lifecycle, workloads. | `T-KMS-01..04`. | Effective IAM, KMS audits, rotation evidence. |
| `SR-LOG-004/r1` | Auditing without PII/secret leakage. | Structured event producer/collector. | `T-LOG-01..05`. | Event samples incl. error paths. |
| `SR-DR-005/r1` | Recovery capability within approved objectives. | Backups/restore, key dependencies. | `T-DR-01..03`. | Restore drills, RTO/RPO measurements. |

IDs, statuses, and test counts here are **illustrative only**. Real deployments store access-controlled evidence links bound to concrete builds/environments. An RTM row lacking tests or evidence must not be assumed "complete" merely because an owner is listed.

### 6.3. Bidirectional coverage

An RTM must support navigating both ways:

1. **Requirement → controls/tests/evidence:** is each requirement implemented and proven?
2. **Test/control → requirement/risk:** which objective does this check serve, and are we testing trivia while missing major risks?

Reconcile against **asset/API inventories, routes, data flows, cloud resources, vendor records, and IAM/network runtimes** to avoid "100% coverage" over an incomplete denominator.

### 6.4. Changes and evidence expiration

Re-review when adding APIs/roles/tenant relationships, changing data categories, moving cloud regions, adding vendors/subprocessors, changing IdP/KMS, altering worker/job contracts, or encountering new incidents/threats. Impact assessments can be scoped per requirement rather than redoing everything, yet must document **what expired, which tests need rerunning, and who decides**.

## 7. Step-by-step requirement acceptance workflow

### Step 1 – Identify proposals and origins

Business/data owners and security teams state assets, objectives, and risk scenarios—e.g., preventing unauthorized cross-assignment grade access. Sources may include risk assessments, policies, regulations/contracts, or approved security objectives.

### Step 2 – Review requirement completeness/accuracy

Reviewers inspect scope, actors, data, conditions, exceptions, outcomes, failure behavior, consistency, and verification methods. If unclear, return as **NEEDS_CLARIFICATION** rather than marking `APPROVED` just because a ticket exists in the backlog.

### Step 3 – Agree on acceptance criteria and evidence

Before coding, agree on positive/negative tests, environments, populations, thresholds, tools, and reviewers. If runtime evidence is required, never substitute a unit test.

### Step 4 – Approve baseline

Authorities matching each domain approve the requirement/version: data owner for data scope, security owner for objectives/controls, service owner for feasibility, legal/privacy for applicable duties, risk owner for residual risk within authority. Record **decision, rationale, date, and conditions**.

### Step 5 – Design and implement controls

Teams implement app logic, workers, IAM/networking, KMS, logging, and privacy controls per the traceability matrix. Code and design reviews must inspect alternate paths. If design diverges significantly from baseline, open a change request and re-review.

### Step 6 – Collect defined evidence

Execute tests and gather artifacts; reconcile environments/releases, fixtures, configs, auth policies, error paths, and runtimes. Never alter expected results after seeing test failures just to pass acceptance.

### Step 7 – Evaluate results

Reviewers determine:

- Which criteria passed/failed?
- Which evidence is missing or untrustworthy?
- Are any endpoints, actors, environments, or datasets uncovered?
- Do findings, exceptions, or residual risks need owner action?
- For compound requirements, should clauses split to prevent one PASS from hiding multiple FAILs?

### Step 8 – Make and record acceptance decision

Authorized acceptors sign off or record justified decisions. **Never force every result into true/false**; `INSUFFICIENT_EVIDENCE` is a valid, vital outcome.

### Step 9 – Remediate/retest when needed

If FAIL or lacking evidence, open findings with owners, remediation, deadlines, and required tests/decisions. Mark verified closure only upon fresh evidence matching the **exact version/environment**.

### Step 10 – Monitor validity and re-review

Post-acceptance, monitor drift, findings, access/secret/region edits, key rotations, and policy shifts; upon triggers, prior decisions may **expire for the new scope**.

```mermaid
flowchart LR
    R["Requirement draft"]
    Q["Quality, risk, scope and criteria review"]
    B{"Baseline accepted?"}
    D["Design + implement control"]
    T["Verification tests + operating evidence"]
    E{"Enough evidence and all mandatory criteria met?"}
    P["PASS in bounded scope + authorized sign-off"]
    X["FAIL / INSUFFICIENT_EVIDENCE"]
    F["Finding / remediation / exception decision"]
    C["Continuous change monitoring"]
    R --> Q --> B
    B -->|No| R
    B -->|Yes| D --> T --> E
    E -->|Yes| P --> C
    E -->|No| X --> F --> D
    C -->|Material change| Q
```

## 8. Java/Spring Boot example: accepting an authorization requirement

### 8.1. Problem scope

A Spring Boot application stores grades across multiple schools (multi-tenant). School A has course 42; school B has course 99. Both `teacher-a` and `teacher-b` hold role `TEACHER`, yet only `teacher-a` holds an active assignment on course 42. `teacher-a` has no rights on course 99.

**Requirement `SR-AUTHZ-001/r2`:** The API permits grade reads only when the principal is authenticated and server policy verifies permissions by **action + course + tenant + active assignment state**. If unauthorized or unverifiable, return no grades.

### 8.2. Anti-pattern: false acceptance from checking roles only

```java
@RestController
class GradeController {
    private final GradeRepository repository;

    GradeController(GradeRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/api/courses/{courseId}/grades")
    @PreAuthorize("hasRole('TEACHER')")
    List<GradeView> list(@PathVariable long courseId) {
        return repository.findViewsByCourseId(courseId);
    }
}
```

If the repository lacks independent permission checks, any teacher can read any course's grades. A passing test where `teacher-a` reads course 42 is **insufficient** to mark the requirement PASS. This is **flawed verification coverage**: testing only valid paths while ignoring the threat that motivated the requirement.

### 8.3. Implementation closer to approved design

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
class GradeService {
    private final GradeRepository repository;

    GradeService(GradeRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "@courseAccess.canViewGrades(authentication, #courseId)"
    )
    @Transactional(readOnly = true)
    public List<GradeView> getGrades(long courseId) {
        return repository.findViewsByCourseId(courseId);
    }
}
```

`courseAccess` is a **hypothetical application policy bean**, not a built-in API that automatically solves BOLA. The bean must read principal details from trusted sources, resolve real course/tenant ownership and active assignments, and define clear behavior when databases/policy sources are unavailable. Never trust client-sent `tenantId` fields as proof of access.

**Design limits:** Spring Method Security requires proper configuration and proxied invocation; self-invocation, direct repository access, batch workers, or alternate APIs can bypass it. Requirement acceptance must therefore inventory **all in-scope grade access paths**, not just one method.

### 8.4. Acceptance tests with MockMvc

```java
@SpringBootTest
@AutoConfigureMockMvc
class GradeAccessAcceptanceIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void assignedTeacherCanViewOwnCourse() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$").isArray());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void anotherTeacherCannotViewCourse() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void anotherTenantIsNotAccessible() throws Exception {
        mockMvc.perform(get("/api/courses/99/grades"))
            .andExpect(status().isForbidden());
    }
}
```

This is a **teaching example** needing controllers, fixtures, imports, and matching Spring Security/Test dependencies. Systems may return `404` instead of `403` to conceal resource existence per policy; acceptance criteria must state **accepted behavior and response policies** before running tests.

For denial tests, also verify **responses contain zero grades/PII** and zero out-of-policy jobs or side effects occur. A bare `403` can come from missing routes, CSRF configs, or broken test security setups; require **positive controls** and verify the real policy bean ran. MockMvc **does not automatically prove** database IAM, load balancers, networks, logs, or other APIs/workers.

### 8.5. An acceptance evidence bundle

| Evidence ID | Content | When considered adequate? |
| --- | --- | --- |
| `EV-AUTHZ-DESIGN` | Threat model, DFD, object relationships, and review decisions. | Covers courses/tenants/roles, paths, and trust assumptions. |
| `EV-AUTHZ-CODE` | Policy and service/query scope code review. | Bound to exact tested commit/build with no known bypasses. |
| `EV-AUTHZ-TEST` | Positive/negative tests, fixtures, and test reports. | Real tests run on active build; cross-tenant/role fail closed. |
| `EV-AUTHZ-RUNTIME` | Security configs, identities, logs, and effective permissions. | Confirms in-scope deployment environment and relevant channels. |
| `EV-AUTHZ-FINDINGS` | Open issues and retests. | Never masks critical findings behind high green test counts. |

**Illustrative acceptance decision:** if three API tests pass while an export worker uses shared database credentials capable of bypassing policy and remains unassessed, the conclusion may be "API path passed in tested scope", while the **overall requirement remains `INSUFFICIENT_EVIDENCE`** if worker paths fall inside scope.

## 9. Security requirements across queues, workers, and file exports

An API may authenticate/authorize when creating a job while the worker executes minutes later after permissions were revoked. If requirements check only "API enforces permissions", the organization misses the **trust boundary between requests and background tasks**.

### 9.1. Requirements requiring separate acceptance

| Req ID | Requirement and scope | Acceptance evidence |
| --- | --- | --- |
| `SR-EXPORT-01` | Only principals authorized to export the course/tenant may create jobs. | API positive/negative tests, no jobs on deny. |
| `SR-EXPORT-02` | Job scope is server-determined and integrity-protected; workers reject arbitrary payload inputs. | Job schema reviews, tampered/replayed message tests. |
| `SR-EXPORT-03` | Workers handle permission/job-state changes per approved model. | Revoked permission, stale approval, duplicate job tests. |
| `SR-EXPORT-04` | Workers read data and write objects/storage strictly within needed scope. | Runtime IAM, negative access tests, network policies. |
| `SR-EXPORT-05` | CSV files include only needed fields, protected against file/download/log leaks. | Schemas, direct object denials, log-to-sink and cross-user tests. |
| `SR-EXPORT-06` | Files carry appropriate TTL/retention/deletion and do not linger indefinitely on failed retries. | Cleanup/reconciliation, orphan object tests, retention logs. |
| `SR-EXPORT-07` | Downloads check permissions by recipient/resource and expiry/revocation policies. | Other-user, expired/revoked, copied-link tests. |

For compound multi-obligation requirements, **never treat an API `201 Created` or `202 Accepted` test as proof of the entire chain**. Workers, storage, queues, logs, and downloads each need matching evidence.

### 9.2. Behavior when permissions change

For example:

1. Teacher A holds rights on class 42 and creates an export job.
2. An administrator revokes the assignment before the worker executes.
3. The worker pulls the job from the queue and prepares to query grades.

Design must state **whether permissions snapshot at job creation or must be rechecked at execution time**, plus the approval rationale. For systems protecting learner data, **rechecking near data read time** and rechecking on download may be mandated. Make this an explicit requirement/acceptance criterion rather than assuming initial allows remain valid forever.

### 9.3. Negative tests preventing false passes via success statuses

| Scenario | What it proves |
| --- | --- |
| Permission revoked before worker runs. | Data is not processed once conditions become invalid. |
| Message carries out-of-tenant `jobId`. | Worker does not trust unverified job references. |
| Duplicate delivery/retries. | No extra uncontrolled files created; idempotent state transitions. |
| Object storage upload succeeds yet DB commit fails. | Cleanup/reconciliation works and orphaned objects stay protected. |
| Another user grabs `exportId` or shared URL. | Downloads cannot exceed scope; expiry/revocation holds. |
| Logger catches exception holding CSV and tokens. | Sinks receive no policy-violating data. |
| Policy store unreachable. | Fail-safe/hold per requirement, never auto-permitting. |

**Never test live environments by extracting real learner data.** Use synthetic fixtures and governed test environments; in production, perform safe, scoped, authorized runtime verification.

## 10. Accepting requirements beyond application code

### 10.1. Encryption and key management

Sample requirement: "Gradebook records are encrypted at rest per approved profile, with keys managed in KMS/HSM with purpose-scoped usage, versions, and lifecycles."

Accepting this requires checking:

- Do algorithms/modes/parameters and authenticated encryption match the profile?
- Is key material hardcoded or written to logs/configs?
- Which workloads hold encrypt/decrypt/wrap/unwrap permissions?
- Are ciphertexts, wrapped DEKs, key IDs/versions, and nonces stored/validated properly?
- Are key rotation, rewrapping/re-encryption, and backups/restores designed/verified?
- When KMS is unavailable, does the system fall back to plaintext or static keys?

A unit test "AES encrypt/decrypt round-trips" **is insufficient** if runtime IAM lets every service decrypt keys or backups fail to restore post-rotation. Conversely, a console screenshot saying "KMS enabled" does not prove all gradebooks are properly encrypted.

### 10.2. Audit logs and privacy

Sample requirement: "Reads/exports of sensitive data generate audit records with actor, action, resource reference, timestamp, outcome, and correlation ID; audit sinks must not contain gradebook data or out-of-policy secrets."

Acceptance should include:

- Positive tests emitting events on valid access.
- Negative tests emitting events on denials, when policy requires.
- Error-path tests, log-to-sink samples, and tracing/APM collector reviews.
- Audit log access controls/retention/integrity.
- Testing audit pipeline outages: are actions blocked, degraded, or buffered per requirement?

Never claim "no PII in logs" from a single log sample. Inspect the **population of log sources/sinks and error-path classes**.

### 10.3. Network segmentation

Sample requirement: "In production, databases accept connections only from approved workload IDs/zones on required ports; other workloads cannot reach them across in-scope network paths."

Evidence needs effective cloud firewalls/security groups, Kubernetes NetworkPolicy/CNI enforcement, positive/negative packet tests, and flow logs. **A NetworkPolicy YAML in Git does not prove the CNI enforces it**; a connection timeout does not prove the policy blocked it if the target service was simply down.

### 10.4. Recovery and availability

Sample requirement: "The system restores data and signing/encryption keys within approved RTO/RPO targets without bypassing data integrity and auth during DR."

Acceptance relies on **backup/restore drills** with real measurements, data/key dependencies, failover networking/IAM, and integrity outcomes. Never substitute untested DR plans or successful snapshot creation for actual recovery proof.

### 10.5. Third-party and cross-border processing

Requirements must specify recipients, data categories, purposes, locations/regions, processors/subprocessors, and in-scope conditions. Having a DPA or TLS alone does not prove lawful transfers or minimal payloads; obtain **current Legal/Privacy reviews where applicable regulations require**, contract evidence, schema tests, runtime egress checks, and vendor reviews.

## 11. Who holds authority to accept?

**Acceptance is a governance decision backed by evidence**, not a developer ticking a "Done" box. Organizations vary in RACI yet must distinguish at least these roles:

| Role | Responsibility |
| --- | --- |
| **Business/product owner** | Confirms business objectives, use-case scope, and necessity of requirements. |
| **Data owner/Privacy** | Defines data-handling conditions, classification, purposes, personal rights, and related obligations. |
| **Security requirement/control owner** | Drafts/challenges security properties, threat/risk mappings, and acceptance criteria. |
| **Solution architect/tech lead** | Assesses feasibility, security designs, and trade-offs. |
| **Developer/Operator** | Implements, collects evidence, and explains actual runtime behavior. |
| **QA/Security tester** | Designs and executes verification with positive/negative cases; manages fixtures and provenance. |
| **Independent assurance reviewer** | Evaluates reliability, completeness, evidence limits, and findings. |
| **Risk owner** | Decides residual risks/exceptions within authority, never flipping FAIL to PASS. |
| **Release authority** | Makes aggregate release decisions from accepted requirements and other criteria. |

Separate **implementer**, **verifier**, and **risk acceptor** appropriately. Not every requirement needs the same committee sign-off, yet requirements heavily impacting PII, identity, privileged access, or legal duties require proper reviewers/approvers.

### 11.1. Three sign-off types that must not be mixed

| Sign-off | What is confirmed | What is NOT yet confirmed |
| --- | --- | --- |
| **Requirement baseline sign-off** | Wording, objective, scope, criteria, and ownership are sound. | That controls are implemented or running properly. |
| **Requirement fulfillment acceptance** | Adequate evidence proves criteria met within scope. | That out-of-scope threats/systems are secure. |
| **Release decision** | Release meets acceptance criteria and residual risk per authority. | That zero vulnerabilities or incidents will occur. |

### 11.2. Do not approve on incomplete facts

If test tools broke, runtime IAM was unreviewed, vendors have not confirmed regions, or a worker path went untested, the right decision may be **`INSUFFICIENT_EVIDENCE`**. If controls are known not to comply, record **`FAIL`**. Use `PASS` only when criteria are proven within scope; avoid "PASS with major gaps" without clearly marking which requirements failed.

## 12. Acceptance statuses and exception handling

### 12.1. Statuses by stage

| Group | Example statuses | Meaning |
| --- | --- | --- |
| **Requirement definition** | `DRAFT`, `NEEDS_CLARIFICATION`, `BASELINED` | Drafting, clarifying, or baselined. |
| **Implementation** | `PLANNED`, `IN_PROGRESS`, `READY_FOR_VERIFICATION` | Control under construction or awaiting assessment. |
| **Verification** | `PASS`, `FAIL`, `INSUFFICIENT_EVIDENCE`, `NOT_APPLICABLE` | Scoped test result; N/A requires valid scope rationale. |
| **Governance** | `ACCEPTED`, `REJECTED`, `CONDITIONALLY_ACCEPTED` | Authorized policy decision; does not alter test outcomes. |
| **Risk treatment** | `RISK_ACCEPTED`, `EXCEPTION_APPLIED`, `SUSPENDED` | Separate record of residual risk, deviation, or suspension. |
| **Lifecycle** | `SUPERSEDED`, `RETIRED`, `REASSESS_REQUIRED` | Baseline or evidence no longer applies intact. |

Organizations need not use these exact strings. What matters is a state model that **never hides discrepancies**, enforces transition rules, and links to versions, evidence, and authorities.

### 12.2. What does "Conditionally accepted" mean?

Conditional acceptance may apply **where policy permits**, distinguishing:

- Design criteria pass, while runtime verification is a **pre-production gate condition**.
- Partially implemented requirement backed by **compensating controls** and a bounded risk decision, with the unmet part explicitly marked FAIL/exception.
- Unmet mandatory legal/contractual conditions: **cannot be self-waived via internal conditional acceptance**.

All conditions require **owners, deadlines, release restrictions, metrics, and reassessment triggers**. Never use "Accepted pending everything" to mark unresolved issues complete.

### 12.3. Finding handling workflow

1. Record requirement ID/revision, violated acceptance criterion, and affected assets.
2. Gather before/after evidence under procedures that avoid leaking sensitive data.
3. Assess severity, scope, threats, exposure, and impact.
4. Select remediation, compensating controls, or escalation; assign owners and due dates.
5. If an exception is valid, record rationale, residual risk, approver, scope, expiry, and monitoring.
6. Implement fix, retest on target build/config, and check for regressions.
7. Reviewer verifies sufficient evidence prior to `CLOSED_VERIFIED`; update RTM and acceptance decisions.

A `RISK_ACCEPTED` finding remains an existing risk; never mark it `CLOSED_VERIFIED` without fixing the control.

## 13. Claim – Argument – Evidence for requirement acceptance

### 13.1. Claim about baseline

**Claim A:** "Security requirements for the grade viewing and export feature version B2 have been reviewed with risk origins, scope, criteria, owners, and verification methods, and approved as a baseline under proper authority."

**Argument A:**

1. Risk/asset analysis identified needs to prevent unauthorized access and data leaks.
2. Requirements cover related API/worker/storage/logging/key dependencies.
3. Statements passed clarity, consistency, feasibility, and verifiability checks.
4. Reviewers agreed on positive/negative criteria and planned evidence.
5. Accountable stakeholders approved versions/scope and logged unresolved assumptions.

**Evidence A:** requirement catalog/RTM, review comments, DFD, risk mapping, approved acceptance criteria, baseline ID, and decision record.

### 13.2. Claim about fulfillment

**Claim B:** "In build R and inspected production environment scope X, requirement `SR-AUTHZ-001/r2` for course/tenant-scoped grade authorization is implemented and meets approved acceptance criteria."

**Argument B:**

1. Authoritative policy binds principal, action, course, tenant, and active assignment state.
2. Code reviews confirm enforcement points across in-scope paths.
3. Positive and negative tests prove authorized allow and denied wrong-class/tenant/revoked/policy-unavailable cases.
4. Runtime evidence verifies matching builds/configs/security controls.
5. Related findings are remediated or explicitly bounded in scope, status, and residual risk.

**Evidence B:** source/PR/build IDs, fixtures and test reports, runtime configs/permissions, controlled logs, RTM, review decisions, and retest artifacts.

### 13.3. Evidence quality and limitations

| Attribute | Question for acceptance | Weak evidence |
| --- | --- | --- |
| **Relevance** | Does evidence test the exact criterion and threat? | Testing successful login for an anti-BOLA requirement. |
| **Integrity/provenance** | Are source, build, timestamp, executor/tool, and tamper protections clear? | Undated screenshot from unknown system. |
| **Freshness** | Does it match the current revision and environment? | Tests run before IAM/worker changes. |
| **Completeness** | Which populations, paths, roles, tenants, and failure cases were covered? | Only one cherry-picked endpoint/happy path. |
| **Independence** | Is reviewer independence commensurate with risk? | Author self-certifies PASS with no artifacts. |
| **Reproducibility** | Are fixtures, steps, configs, and expected results traceable? | "Tested manually and looked fine". |
| **Limitations** | Are uncovered areas and assumptions stated? | Claiming "100% secure" from one unit test. |

**CAE is not for dressing up conclusions.** If evidence does not support the claim, narrow the claim or collect more evidence; never pad the argument text to hide gaps.

```mermaid
flowchart TD
    CA["Claim: Requirement satisfied in scope"]
    AR["Argument: threat → control → criteria → tests"]
    EV1["Design + policy evidence"]
    EV2["Code/config + positive/negative tests"]
    EV3["Runtime + IAM/log/worker evidence"]
    GAP{"Evidence complete, current and relevant?"}
    PASS["Accept bounded claim"]
    OPEN["Narrow claim or record finding / insufficient evidence"]
    CA --> AR
    AR --> EV1
    AR --> EV2
    AR --> EV3
    EV1 --> GAP
    EV2 --> GAP
    EV3 --> GAP
    GAP -->|Yes| PASS
    GAP -->|No| OPEN
```

## 14. Auditable requirement acceptance record

### 14.1. YAML example

This is an **illustrative data template**, not an approved or tested requirement from a real project. Pending statuses are intentional.

```yaml
requirement_id: "SR-AUTHZ-001"
revision: "r2"
title: "Object- and tenant-level access to course grades"
statement: >
  Only authenticated principals with current VIEW_GRADES permission
  on the requested course in the correct tenant may access grade data.
source:
  security_objective_id: "SO-GRADE-CONFIDENTIALITY"
  risk_id: "R-CROSS-TENANT-READ"
  policy_refs: ["<approved-policy-version>"]
scope:
  service: "learning-api"
  environment: "production"
  release: "<verified-build-id>"
  data_categories: ["course-grades", "learner-identifiers"]
  actors: ["assigned-teacher", "unassigned-teacher", "other-tenant"]
  entry_points: ["GET /api/courses/{courseId}/grades"]
  excluded_paths: ["<explicitly-justified-out-of-scope>"]
ownership:
  requirement_owner_role: "academic-data-owner"
  control_owner_role: "learning-api-lead"
  test_owner_role: "security-qa"
  acceptance_authority_role: "authorized-security-approver"
baseline:
  state: "BASELINED"
  decision_ref: "<actual-baseline-signoff>"
acceptance_criteria:
  - id: "AC-ALLOW-01"
    behavior: "Assigned teacher in same tenant may read authorized DTOs"
    verification_ref: "<positive-test-id>"
  - id: "AC-DENY-02"
    behavior: "Same-role unassigned teacher cannot read grades"
    verification_ref: "<negative-test-id>"
  - id: "AC-DENY-03"
    behavior: "Cross-tenant access is denied without data leakage"
    verification_ref: "<negative-test-id>"
  - id: "AC-FAILSAFE-04"
    behavior: "Policy uncertainty does not grant access"
    verification_ref: "<failure-test-id>"
traceability:
  design_ref: "<versioned-design>"
  threat_model_ref: "<verified-threat-model>"
  implementation_refs: ["<code-review>", "<policy-source>"]
verification:
  test_report_ref: "<actual-CI-artifact>"
  runtime_review_ref: "<actual-effective-config>"
  population_coverage_ref: "<endpoint-and-tenant-inventory>"
  result: "INSUFFICIENT_EVIDENCE"
  assessed_at: null
  assessor_role: "independent-assurance-reviewer"
exceptions: []
findings:
  - id: "F-WORKER-PATH"
    state: "OPEN"
    reason: "Worker access path not verified in current scope"
acceptance:
  fulfillment_state: "NOT_ACCEPTED"
  decision_ref: null
  conditions: ["Verify worker-related access paths"]
reassess_on:
  - "Authorization model, tenant relation or IdP change"
  - "New grade access API, worker or download path"
  - "New critical finding or policy/source availability change"
```

Real records must point to **references of access-controlled artifacts**. Never store tokens, keys, passwords, raw grades, or sensitive personal data inside requirement records just to prove a requirement.

### 14.2. Acceptance decision template

| Field | Required content |
| --- | --- |
| Decision ID / date / authority | Decision ID, authorized decision-maker, timestamp. |
| Requirement ID/revision | Exact reviewed baseline and statement. |
| Scope | Services, endpoints, tenants, data categories, environment, release/region. |
| Criteria evaluated | Each criterion and expected behavior. |
| Evidence | Links to tests/reviews/runtime with provenance and retention. |
| Result | PASS/FAIL/INSUFFICIENT_EVIDENCE per criterion and overall. |
| Findings/exceptions | IDs, owners, remediation, residual risks, approvals, and expiries where applicable. |
| Decision & rationale | Accepted/rejected/conditional per policy with clear conditions. |
| Reassessment | Triggers, deadlines if any, and monitoring owner. |

**Never fabricate acceptance records by flipping `verification.result` to `PASS` in Git while bypassing approval workflows.** Workflows must protect decision integrity and enforce proper separation among control authors, verifiers, and acceptors.

## 15. Acceptance gates in SDLC and CI/CD

### 15.1. Three common gates

| Gate | Illustrative conditions | Do not pass when |
| --- | --- | --- |
| **Requirements gate** | Baseline, origin/risk, scope, criteria, and owners approved. | Security properties vague or conflicting requirements unresolved. |
| **Implementation/verification gate** | Code/configs, tests, and design reviews meet chosen criteria. | Critical negative tests FAIL, evidence mismatches build, key bypass paths uncovered. |
| **Release/operating gate** | Runtime configs, access/network/storage, monitoring, and residual risk assessed in scope. | Open blocking rules, missing mandatory legal/privacy reviews or required production evidence. |

CI/CD can automatically verify:

- Every mandatory requirement has ID/version, owner, and acceptance criteria.
- Test IDs and artifacts exist matching builds/configs.
- Relevant tests do not fail and are not disabled outside workflows.
- IaC/secret/SCA checks meet technical conditions.
- Requirements impacted by changes are re-reviewed.

Yet **CI cannot replace decision authority**: changes to data-processing purposes, applicable laws, or residual risks cannot rely solely on a developer-written YAML flag.

### 15.2. Gherkin acceptance scenarios

```gherkin
Feature: Course grade access within the authorized tenant

  Scenario: Assigned teacher reads an authorized course
    Given teacher-a is assigned to course 42 in tenant A
    When teacher-a requests grades for course 42
    Then the response contains only grades allowed by policy

  Scenario: A teacher with the same role is not assigned
    Given teacher-b has the TEACHER role but no assignment to course 42
    When teacher-b requests grades for course 42
    Then the request is denied
    And no grade data is disclosed

  Scenario: Cross-tenant course access
    Given teacher-a belongs to tenant A
    And course 99 belongs to tenant B
    When teacher-a requests grades for course 99
    Then the request is denied without cross-tenant data leakage
```

This is an **acceptance specification**, not proof tests ran. Only wiring into an appropriate test runner, executing against the in-scope build/config, and archiving reports produces verification evidence.

### 15.3. False PASSES and how to avoid them

A requirement may be falsely marked PASS when:

1. Tests call a mock policy hardcoded to return `false`.
2. All requests return `403` due to CSRF or bad routes rather than object authorization.
3. Fixtures omit cross-tenant users.
4. Only controllers are tested; workers/direct storage remain wide open.
5. CI tests new code while production runs an old build.
6. Evidence lacks timestamps, environments, test populations, or reviewers.
7. Exceptions are entered as `PASSED` to pretty up dashboards.
8. Rules exist in IaC yet runtime drifted or lives in another region.

To cut false PASSES, combine **positive controls, negative tests, side-effect assertions, path inventories, test provenance, and runtime reconciliation**.

## 16. Continuous assurance and managing acceptance post-release

Requirements are not reviewed once on go-live day. Post-release, systems add services, vendors, token issuers, KMS, data classes, or change policies. Such changes prevent old evidence from **proving the full current scope**.

### 16.1. Reassessment triggers

| Change | Why does it affect acceptance? | Action |
| --- | --- | --- |
| Add API/export path | Expands population and policy bypass surface. | Update inventory/RTM, design additional tests. |
| Add role/tenant relation | Authorization conditions shift. | Review requirements/versions and run cross-role/cross-tenant tests. |
| Change IdP/token issuer/claims | AuthN/AuthZ trust assumptions shift. | Token validation, audience, key rollover, and runtime tests. |
| Change KMS/crypto profile | Key access, lifecycles, and recovery may change. | New evidence on key use, rotation, backups. |
| Cloud region/network policy shifts | Security boundaries, data residency, and egress shift. | Design/Privacy/Legal reviews where applicable, effective policy tests. |
| New vendor/subprocessor | New recipients, purposes, or external data flows. | Contract/privacy reviews, data schema/egress verification. |
| Security incident or new high-risk finding | Prior threat/risk basis may be invalid. | Reassess criteria, controls, remediation, and acceptance decisions. |
| Log/export schema change | May expose PII/secrets or exceed minimization. | Log-to-sink/data classification tests and re-approval. |

### 16.2. Monitoring acceptance beyond PASS counts

| KPI/KRI | Governance question | Avoiding misinterpretation |
| --- | --- | --- |
| % critical requirements with criteria and owners | How good is baseline quality? | Denominator must cover requirements from risk/asset inventories. |
| % requirements with tests and evidence on exact build | What is verification coverage? | Having test IDs does not prove execution or threat accuracy. |
| Count of overdue `INSUFFICIENT_EVIDENCE` | Where do assurance gaps persist? | Never flip unknown to pass to polish metrics. |
| Count of unremediated FAIL/critical findings | Which risks block acceptance? | Separate technical FAIL from accepted risk/exceptions. |
| Time from FAIL to verified closure | How effective is remediation/retesting? | Ticket Done is not retest evidence. |
| % releases with full requirement sign-offs | Are gates working? | Rubber-stamp sign-offs do not replace test/runtime evidence. |
| % change triggers leading to reassessment | Is acceptance maintained as systems evolve? | Must count non-code changes: cloud, vendor, IAM, logs. |
| % requirements with negative/bypass-path reviews | Are real threats tested? | Test counts do not replace quality or completeness. |
| Count of expired/unowned exceptions | Is residual risk managed? | Exceptions do not mean requirements pass. |

### 16.3. Auditing the right sample population

Audits must not sample only requirements already marked `ACCEPTED`. To catch omissions, reconcile:

- Risk registers/security objectives and data inventories.
- Requirements backlogs and approved baselines.
- API/workload/data-flow inventories, cloud/Kubernetes resources, and third-party integrations.
- Tests/CI artifacts, release records, runtime configs, finding/incident registers.
- Exceptions, overdue reviews, and superseded requirements still in use.

**Sampling only "passed" items distorts coverage.** Auditors must document how populations were determined, sampling methods, and conclusion limitations.

## 17. Common mistakes

| Mistake | Consequence | Right practice |
| --- | --- | --- |
| "Approved requirement means the system passes." | Confuses baseline with fulfillment. | Separate both sign-offs and verification evidence. |
| "Risk accepted means requirement PASSED." | Masks control failures/residual risk. | Keep FAIL, store separate risk decisions with scope/expiry. |
| "One green test suffices for the whole requirement." | Misses negative/failure/worker paths. | Criteria coverage + positive/negative + scoped runtime. |
| "403 test proves authz works." | CSRF/route misconfigs can produce bogus 403s. | Positive controls, verify policy execution and side effects. |
| "Role TEACHER alone is enough." | BOLA/cross-tenant grade leaks. | Server-enforced object- and tenant-level checks. |
| "Generic requirements stay more flexible." | Unclear when met or who is accountable. | Clear actors, assets, scope, failure behavior, verification. |
| "CI tests suffice for production." | IAM/storage/network/runtimes differ. | Bind builds/configs, post-deploy verification, fresh evidence. |
| "Multi-control sentence passes if one control works." | Masks log/backup/key findings. | Split atomic criteria and assess each item. |
| "No evidence means PASS based on experience." | Unverifiable assurance. | Use `INSUFFICIENT_EVIDENCE` with owner/action. |
| "Exceptions can last forever." | Deviations go unfixed and risks pile up. | Owners, conditions, expiries, monitoring, reassessment. |
| "Requirements only need review at kickoff." | Scope and threats shift over time. | Versions, change impact, and acceptance revalidation. |
| "Having TLS means data security passes." | Ignores authz, recipients, logging, and key management. | Design controls across threat/data flows. |
| "100% PASS dashboard means all services are safe." | Denominator omits APIs, workers, vendors, or requirements. | Inventory/RTM reconciliation and risk-based sampling. |
| "One blanket sign-off covers all domains." | Lacks authority for Privacy/Legal/Security/Risk. | Approvals from proper domain and risk owners. |
| "Code fixed means finding closed." | Undeployed, unverified at runtime, or untested against threat. | Verified closure with fresh evidence. |

## 18. Case exercise: accepting security requirements for grade export

**Context:** a multi-school Java/Spring Boot learning platform adds CSV gradebook export. The feature spans API → queue → worker → object storage → download. The team prepares to release and presents "evidence":

1. Requirement `SR-01` states "only authorized users may export", without defining class/tenant permissions.
2. Controller uses `hasRole('TEACHER')`; positive test for an assigned teacher returns HTTP `202 Accepted`.
3. No negative tests exist for same-role different-class or different-tenant users.
4. Worker takes `tenantId` and `courseId` from messages and queries using a DB account holding access to all gradebooks.
5. Download API checks file existence yet fails to check whether the downloader belongs to an authorized tenant/class.
6. Presigned URLs last for long durations; team claims object storage encryption makes it safe.
7. Error logs contain bearer tokens and CSV rows; logs ship to an observability SaaS absent from the data-flow inventory.
8. Backups still use an older KMS key version with no post-rotation restore tests.
9. Team fixes a few code spots, marks tickets `Done`, and switches requirement status to `PASS` in PR YAML.
10. Risk owner signs temporary acceptance for download URLs without expiry or re-verification criteria.
11. QA ran tests on staging; no production runtime IAM/storage/egress evidence exists.
12. Dashboard shows "100% requirements accepted" by counting only requirements with test IDs.

### 18.1. Practical tasks

1. **Rewrite at least five security requirements** with IDs, scope, actors, conditions, behaviors, owners, and risk sources. Separate API authz, workers, downloads, data minimization/logs, IAM/KMS, and recovery where needed.
2. Build **acceptance criteria** for `SR-AUTHZ-001` covering authorized users, same-role wrong class, wrong tenant, revoked permissions, and policy unavailable.
3. Distinguish **requirement baseline approval** from **verification/fulfillment acceptance** and **release approval**. Which records need signing before release?
4. Build a **Requirements Traceability Matrix** linking requirement → threat/objective → control → test → evidence → owner → status.
5. Classify each presented item as design, implementation, operating, or **insufficient** evidence. Explain why HTTP `202` does not prove properly authorized exports.
6. Design positive/negative tests for worker message tampering/replay, revoked permissions, wrong-user downloads, log error paths, and backup restores.
7. Identify **at least six findings/unknowns**; distinguish confirmed FAILs from `INSUFFICIENT_EVIDENCE` caused by missing tests/runtime evidence.
8. Examine whether the risk owner's sign-off on download URLs makes the requirement PASS. What conditions, scope, authority, expiry, and residual risk records are required?
9. Propose a **release gate**: what blocks, what needs extra review, and what may be conditionally accepted per policy? Never drop mandatory obligations.
10. Draft **Claim – Argument – Evidence** for baseline quality and feature implementation correctness. State limitations of staging relative to production.
11. Explain why "100% accepted" is misleading; how to build the denominator from risks, APIs, workers, data inventories, and vendors?
12. Design re-acceptance triggers when adding `learnerEmail`, changing IdPs, adding workers, or swapping object storage providers.

### 18.2. Self-check hints

- `SR-01` is not clear enough to accept because **object/tenant/action** are undefined. Revise and re-approve into baseline.
- `hasRole('TEACHER')` does not prove rights to a specific course; test same-role cross-course/cross-tenant.
- HTTP `202` proves only request acceptance/queuing in the tested scenario; it proves neither accurate worker file generation nor secure downloads.
- Workers, queues, object storage, log exporters, and backups are **distinct control points** uncovered by one API test.
- Evidence showing logs holding bearer tokens/CSVs is a **FAIL** on the corresponding data-handling control, not merely "insufficient evidence".
- Missing restore tests post-key rotation is an **evidence gap**; verify key/backup validity before concluding recovery.
- Over-broad DB accounts are risk/control issues requiring effective-permission and blast-radius assessment, not just role names.
- Staging tests do not prove production IAM, networking, and data flows; run appropriate post-deploy checks.
- Risk-acceptance decisions never convert verification FAILs into PASS, especially lacking scope, owner, expiry, and conditions.
- Test IDs are not executed result artifacts; reconcile **populations and coverage** against the real system, not just the backlog.
- Conclusions should preserve distinct statuses: `BASELINED`, `PASS`, `FAIL`, `INSUFFICIENT_EVIDENCE`, `RISK_ACCEPTED`, and `REASSESS_REQUIRED`.

## Summary

**Requirement acceptance** operates on two layers that must never be confused: **approving a sufficiently clear security requirement into a baseline** and **accepting evidence that the requirement is met within a concrete execution scope**. Doing this right requires linking **security objectives/risks → quality requirements → acceptance criteria → controls and designs → verification tests/runtime evidence → authorized acceptance decisions → findings, exceptions, and reassessment**.

In **security assurance**, acceptance's value lies not in flipping a status cell to `PASS`, but in clearly explaining **what has been proven, which evidence supports it, in which environment/build, which paths remain uncovered, and who owns remaining risks**. Unclear requirements must be clarified; flawed controls must record FAIL and be fixed; missing evidence must record `INSUFFICIENT_EVIDENCE`. Only bounded, traceable, authorized, and evidenced conclusions legitimately support release decisions and continuous security improvement.
