# Post-Pentest Remediation: From Weakness Discovery to Verified Fixes and Residual Risk Management

## 1. A Pentest Report Is Not the Finish Line

The security team completed penetration testing on a learning platform written in Java/Spring Boot. The report contained eight findings: two API authorization flaws, one CORS configuration needing review, an unbounded file-processing path, one affected library version, and three operational configuration issues. Engineering closed the tickets right after merging pull requests and declared "everything resolved."

Yet upon re-checking, production still ran the old image. Furthermore, one API was patched at the controller, yet the asynchronous worker still generated grade-export files across tenants. In short, **recording a code change does not prove risk has been eliminated from the live running system**.

**Post-pentest remediation** is a governed process to **verify, prioritize, resolve the root causes of discovered weaknesses, verify the effectiveness of changes, and manage residual risk**. This process begins at finding intake, yet succeeds only when appropriate evidence confirms security requirements are met across the defined assets and versions.

Within the **Penetration testing** chapter of **SECURITY_SECURITY_ASSURANCE**, remediation links **threat scenario → security requirement → security control → pentest finding → fix → retest → evidence → risk decision → monitoring**. The goal is not closing tickets fastest, but **proving risk was properly reduced without reintroducing bugs in later releases**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish remediation, mitigation, containment, workarounds, compensating controls, retesting, and risk acceptance.
2. Build an intake, verification, classification, and prioritization workflow for pentest findings.
3. Locate root causes and scope sibling failure paths instead of patching symptoms alone.
4. Design remediation plans with acceptance criteria, owners, evidence, and deadlines.
5. Verify fixes across code, artifacts, deployment environments, and runtime behavior.
6. Interpret retest results and handle partially fixed, not reproducible, or regression cases.
7. Produce auditable assurance records and residual-risk management decisions.
8. Apply concepts to a multi-tenant example with Java/Spring Boot APIs, queues, workers, and object storage.

## 2. Terminology: Fixing a Bug Does Not Automatically Eliminate Risk

| Term | Meaning | Example |
|---|---|---|
| **Finding** | Documented issue with preconditions, evidence, impact, and scope | API exports Tenant B data under Tenant A token |
| **Root cause** | Underlying flaw creating the weakness | Service checks permissions after publishing job |
| **Remediation** | Eliminating or fixing the cause to satisfy security requirements | Enforce object authz before side effects and in worker |
| **Mitigation** | Reducing exploitability or impact while risk may remain | Temporarily disable exports or tighten access |
| **Containment** | Immediately bounding spread/impact during active hazard or incident | Block exposed endpoint; revoke leaked tokens |
| **Workaround** | Operational alternative avoiding the flaw without fixing root cause | Switch exports to manual approval workflow |
| **Compensating control** | Alternative or supplemental control achieving needed protection | Enforce worker-side checks while patching API |
| **Verification** | Checking whether fix conditions are satisfied | Assert zero unauthorized jobs/files; verify image digest |
| **Retest** | Re-evaluating finding/attack path post-change | Tester replays prior case and related variants |
| **Regression testing** | Ensuring changes do not break legitimate features or other controls | Authorized teacher can still export reports |
| **Residual risk** | Risk remaining after treatments are applied | Legacy worker un-upgraded in one environment |
| **Risk acceptance** | Authorized decision accepting residual risk under conditions | Time-bound exception with monitoring |

### Three Statements Often Conflated

1. **"Code fixed":** merely states a change was written.
2. **"Fix deployed":** states updated software rolled out somewhere.
3. **"Finding verified remediated":** requires proving **the right root cause, right version, right scope, and proper security behavior**.

Only the third supports an assurance claim of remediation effectiveness—and must still state **scope, point in time, and limitations**.

### Temporary Controls Help, Yet Are Not "Fixed"

If a file-import endpoint has a parser flaw, disabling the API at the gateway sharply cuts exposure. Yet if a worker still pulls files from another queue, mitigation misses part of the attack surface. Even if full coverage holds, the vulnerable package remains present; `MITIGATED_PENDING_FIX` fits better than `FIXED_VERIFIED`.

## 3. Required Inputs from the Pentest Report

Never file a ticket containing only "Critical vulnerability" and one screenshot. Each finding needs enough context for fixers to separate **proven facts from assumptions**.

| Field | Required Content | Why Needed |
|---|---|---|
| **Finding ID** | Stable ID across reports, tickets, and retests | Prevents losing links across tools |
| **Asset and owner** | Service, responsible team, environment, tenant scope | Routes accountability accurately |
| **Version/scope** | Commit, release, image digest, route/config | Avoids patching the wrong build |
| **Security requirement** | Required security condition | Turns advice into acceptance criteria |
| **Threat scenario** | Actor, entry point, path, goal | Explains why the flaw poses risk |
| **Preconditions** | Roles, privileges, configs, data | Gauges real-world exploitability |
| **Expected/observed** | Requirement vs. observed behavior | Defines a verifiable bug |
| **Evidence** | Redacted logs/test data/responses | Supports reproduction and independent review |
| **Impact** | Confidentiality, integrity, availability, privacy, business | Drives prioritization |
| **Methodology/limitations** | Testing method and untested areas | Prevents extrapolating beyond scope |
| **Remediation guidance** | Root-cause or control suggestions | Technical starting point |
| **Retest criteria** | Conditions required before closure | Prevents subjective closure |

### Validate Finding Quality Before Assigning Fixes

Reviewers should check:

- Does evidence confirm the risk, or is it merely suspicion?
- Can it be reproduced with fixtures without real data?
- Is impact stated accurately or exaggerated from an HTTP status?
- Was the core finding separated from unrelated issues?
- Did the attack path fall within authorized scope?
- Does the app config at pentest time still match the current release?

If evidence is missing, set **Needs investigation** with an owner and deadline. Never auto-downgrade severity or close a finding just because the tester supplied sparse logs.

## 4. End-to-End Remediation Workflow

An auditable workflow:

```mermaid
flowchart TD
    A["Pentest report / finding"] --> B["Intake: verify scope and evidence"]
    B --> C["Triage: severity, risk, exposure, owner"]
    C --> D{"Urgent hazard or incident signs?"}
    D -->|Yes| E["Containment + incident escalation"]
    D -->|No| F["Root cause and sibling scope"]
    E --> F
    F --> G["Select fix/mitigation/exception per authority"]
    G --> H["Security requirement + acceptance criteria"]
    H --> I["Modify code/config/dependency/infra"]
    I --> J["Review, build, regression tests, deploy"]
    J --> K["Retest + verify side effects and runtime"]
    K --> L{"Is claim proven?"}
    L -->|Not yet| M["Reopen / expand fix / document limitations"]
    M --> F
    L -->|Yes| N["Evidenced closure and sign-off"]
    N --> O["Regression controls, monitoring, root-cause lessons"]
```

### Step 1 — Intake and Protect Evidence

Store reports in an access-controlled repository, assigning reviewers and owners. Redact tokens, PII, and sensitive details; never copy payloads, secrets, or unauthorized data into public tickets.

### Step 2 — Verify the Finding

Reconcile against scope and policy. Confirm the case genuinely violates requirements rather than reflecting test-harness or fixture errors. If uncertainties remain, log specific technical questions.

### Step 3 — Risk-Based Triage

Evaluate exploitability, exposure, business impact, exploitation signals, controls, and uncertainty. Assign owner, treatment goal, priority, and SLA per organizational policy.

### Step 4 — Urgent Risk Reduction When Needed

If a critical flaw is actively reachable, consider feature disablement, privilege tightening, route blocking, or other **tested and approved** measures. Do not wait for a final code fix when immediate containment is warranted.

### Step 5 — Locate Root Cause and Blast Radius

Pinpoint causes in design, code, configuration, IAM, pipelines, architecture, or processes. Check other entry points, services, tenants, or versions sharing the same pattern.

### Step 6 — Design the Fix

Write clear, testable security requirements. Place fixes at the right trust boundaries, add defense in depth where suitable, and check compatibility/data migrations and dependencies.

### Step 7 — Execute Controlled Changes

Code review, security review, trustworthy artifact build, scanning/testing, and proper deployment. Never apply unrecorded manual production tweaks that break traceability.

### Step 8 — Retest and Verify Deployment

Replay the original scenario, check variants and side effects, and reconcile builds/API routes/runtimes in scope. Distinguish tester retests from engineering regression suites.

### Step 9 — Evidenced Closure and Monitoring

Close findings strictly per acceptance criteria; log status, reviewer, sign-off, residual risk, and triggers. Convert critical invariants into regression tests, drift detection, and process improvements.

## 5. Triage: Deciding What to Fix First

Report severity is not the sole timer. **Risk-based prioritization** must weigh deployment reality.

| Factor | Assessment Question |
|---|---|
| **Technical severity** | How does the weakness affect confidentiality/integrity/availability? |
| **Exploitability** | What privileges/conditions are needed, and how easily triggered in live deployments? |
| **Exposure** | Internet-facing, authenticated, internal, service-to-service? |
| **Threat evidence** | Any active exploitation, public exploits, or relevant threat intel? |
| **Business impact** | Are exam grades, personal data, or exam continuity at risk? |
| **Blast radius** | One user, one tenant, multiple tenants, or entire cluster? |
| **Control effectiveness** | Are WAF, authorization, segmentation, rate limits, or sandboxes verified? |
| **Asset criticality** | Production services, admin apps, test/CI, privileged systems? |
| **Uncertainty** | What remains unknown, and what happens if assumptions fail? |
| **Remediation lead time** | Clean patch/quick rollout vs. major architectural refactor? |

### Four Distinct Scenarios

| Finding | Risk Assessment | Reasonable Priority |
|---|---|---|
| Learner A reads Tenant B results | Path leaks sensitive data without needing admin rights | High priority; containment if exposure is substantial |
| Critical CVE in build-tool-only package | Unlikely to affect runtime, though CI/supply-chain risk exists | Verify scope and prioritize CI risk separately |
| Debug endpoint exposed in isolated staging | Low production exposure, yet must block unsafe promotion | Fix config, enforce policy tests, verify absent in production |
| Missing rate limit on export API during exams | Quota abuse/DoS threatens availability | Prioritize around business window; test safely without disruptive load |

### How Do CVSS, EPSS, and KEV Help?

- **CVSS:** expresses technical severity by version and vector; not probability of attack.
- **EPSS:** models probability of CVE exploitation in the next 30 days; not an instance-specific guarantee.
- **CISA KEV:** signals CVEs with observed wild exploitation per catalog criteria; does not prove your asset was breached.

Not every business finding has a CVE. Especially for **BOLA, mass assignment, tenant isolation, or online-exam logic**, prioritize using direct technical proof and business impact—never wait for a CVE ID.

### SLAs Are Governance Commitments, Not Severity Labels

Organizations must set triage, containment, remediation, and retest timelines based on risk appetite, obligations, and capacity. Never impose one rigid deadline across all "Criticals" without policy backing. If SLAs slip, escalate or seek authorized residual-risk decisions—never flip status to "accepted" just to clear dashboards.

## 6. Root-Cause Identification: Fix the Cause, Not Just the Symptom

A pentest report often captures external symptoms. Engineering must uncover **why the design or implementation permitted that symptom**.

### 6.1. Distinguishing Symptoms from Root Causes

| Pentest Observation | Symptom | Possible Root Cause |
|---|---|---|
| API returns another user's data | Privacy leak in response | Missing object-level authz in service/query |
| API returns `403` yet creates job | Side effect before denial | Wrong authorization ordering; flawed transaction boundary |
| Broad CORS on sensitive API | Header permits unapproved origins | Wrong shared config ignoring data classification |
| Expired token still accepted | Auth validation error | Verifier missing exp/issuer/audience rules or stale cache |
| Worker processes cross-tenant message | Internal trust boundary skipped | Consumer trusts messages without verifying origin/identity |
| Scanner still flags old package post-patch | Runtime unpatched | Flawed build/redeploy or lingering old image |
| Export file downloadable after revocation | Download policy ignores lifecycle | Missing signed URL TTL/ACL or access check |

One symptom may have **multiple causes**. Never guess root cause from an endpoint name or single log line; review code, configs, call chains, runtimes, and tests within scope.

### 6.2. The "5 Whys" as a Guide

Example:

1. Why could Tenant A create an export for Tenant B? Because the API wrote the job before checking class ownership.
2. Why did the job run after the API errored? Because the worker only reads queue messages without checking permissions.
3. Why did the worker trust all messages? Because design assumed the queue was a trusted boundary without authenticating job origin.
4. Why wasn't the design flagged? Because the threat model omitted asynchronous paths.
5. Why didn't tests catch it? Because integration tests checked only HTTP status, ignoring queues/storage.

Investigation may drive **multiple fixes**: architectural updates, worker permission checks, test suites, threat models, review checklists, and design guides.

### 6.3. Systemic Remediation

When BOLA appears in `/api/results/{id}`, check:

- Do read, edit, delete, export, and batch endpoints share the same query/service?
- Do API v1/v2 or GraphQL resolvers bypass it?
- Do workers, scheduled jobs, caches, or download links share the flaw?
- Do other services call `findById` without tenant scoping?
- Is authorization enforced by a consistent policy or left to developers to remember?

Never expand pentesting outside authorized scope; **internal engineering remediation reviews** may inspect sibling services under proper access. If testers must assess newly added assets, update engagement authorization formally.

## 7. Designing Fixes via Security Requirements

A remediation plan must never simply say "fix authentication," "sanitize input," or "enable security." Specify **what must hold true post-fix**.

### Testable Requirement Example

> **REQ-EXPORT-001:** For every class-report export request, the backend verifies identity, tenant, and class permissions using trusted server-side data **prior to any side effects**. If unauthorized, zero jobs, queue messages, files, or invalid business audit records may be created.

Such criteria drive:

- **Implementation:** where policy lives.
- **Review:** bypass paths to inspect.
- **Testing:** concrete expected/actual outcomes.
- **Assurance:** evidence bound directly to claims.

### Combining Defense Layers

| Layer | Proposed Control | Role |
|---|---|---|
| API gateway | Token validation, request limits, routing | Outer boundary defense; insufficient for object authz |
| Application service | Verify identity and enforce role/tenant/object rights | Primary business control |
| Domain/query layer | Tenant scoping, row-level policies where suitable | Limits query bypasses |
| Message publisher | Publish only after valid authz/transaction commit | Stops premature side effects |
| Worker | Re-verify job validity, tenant scope, and authorized origin | Defense in depth at queue boundary |
| Storage/download | ACLs, TTLs, ownership, and download authorization | Prevents leaks once files exist |
| Audit/monitoring | Log denials, anomalies, and job states | Detection/traceability; does not block alone |

**Defense in depth never substitutes for fixing the primary control.** Adding rate limits does not cure BOLA; it only slows some abuse patterns.

## 8. Choosing Treatment Options: Fix, Mitigate, Replace, or Accept

| Option | When Appropriate | What Must Be Verified |
|---|---|---|
| **Code remediation** | Flaw resides in application logic/structure | Negative tests, code review, integration behavior |
| **Configuration remediation** | Flawed CORS, access policy, TLS, debug exposure | Live config, environment checks, regressions |
| **Dependency/runtime patch** | Component has an advisory and suitable patch | Artifact inventory, version/digest, runtime check |
| **Architecture change** | Flawed trust boundaries or scattered policies | DFD, threat model, integration/security tests |
| **Permission reduction** | Shrink blast radius of compromised accounts/workloads | IAM, effective permissions, negative tests |
| **Feature disable** | Urgent containment or unneeded feature | Route genuinely disabled across internal paths too |
| **Network restriction** | Access surface can be narrowed | Effective ingress/egress with no bypasses |
| **WAF/monitoring rule** | Mitigate certain payloads or boost detection | Rule accuracy, false positives, bypass paths |
| **Retirement/replacement** | Legacy system unsupported or too brittle to patch | Old workloads/routes confirmed inactive |
| **Risk acceptance** | Remaining risk accepted by proper authority | Approval, scope, expiry, compensating controls |

### Avoid Counterproductive "Fixes"

- Blocking one request pattern instead of enforcing permissions; variants will bypass it.
- Switching `403` to `404` while still letting the worker spawn jobs.
- Disabling security logs to "stop leaking info," blinding incident response.
- Disabling TLS certificate validation to fix post-upgrade compatibility errors.
- Escaping/validating at one layer while ignoring alternate data paths.
- Hardcoding secrets in static configs or source to simplify deploys.
- Suppressing scanners without affectedness proof or backport evidence.

A sound fix **eliminates the vulnerable condition without weakening other controls**.

## 9. Authorization Remediation: Core Principles

In multi-role, multi-class, multi-tenant apps, **authentication (who calls)** differs from **authorization (what they may do to which object)**.

### 9.1. Common Flaws Needing Remediation

- Checking "logged in" without checking object ownership.
- Trusting client-supplied `tenantId` or `role`.
- Checking roles at the controller while services/workers remain callable elsewhere.
- Executing side effects before checking permissions.
- Hiding UI buttons while backend endpoints stay open.
- Keying caches by ID without tenant and permission scope.
- Bulk endpoints validating only the first element.
- Legacy API versions missing updated policies.

### 9.2. Where Should Authorization Live?

Good designs enforce authorization at a **reusable server-side business boundary**, never relying solely on controller annotations or API gateways. Supplement at persistence layers and downstream services where needed.

When backends expose multiple entry points (REST, GraphQL, scheduled jobs, queue consumers), apply rules consistently across every path capable of sensitive actions.

### 9.3. Never Trust Client-Supplied Context

Fields like `userId`, `tenantId`, or `permissions` in requests must never establish authorization unless validated against server-side identity and policy. Even if the UI locks them down, direct API clients can send arbitrary values.

### 9.4. Post-Fix Verification

Test all of:

- Legitimate actor with owned resource (**positive**).
- Same role, different class/object (**negative intra-tenant**).
- Foreign tenant (**negative cross-tenant**).
- Insufficient role (**negative BFLA**).
- Disallowed fields (**negative BOPLA/mass assignment**).
- Exports, downloads, caches, queues, and workers (**alternate paths**).
- Permissions revoked mid-flow (**lifecycle tests**).

A single `403` test fails to protect against unauthorized jobs/files. Asynchronous operations require checking final downstream outcomes.

## 10. Remediating Dependency, Config, and Infrastructure Findings

Not every finding lives in application source code.

### 10.1. Dependencies and Runtimes

When pentesting flags a Java runtime or document parser advisory:

1. Verify package, vendor, version, build, and affected conditions.
2. Confirm the dependency actually exists in the target artifact/runtime.
3. Select a fixed release or alternative from a trusted source.
4. Assess compatibility and related configuration changes.
5. Rebuild artifact, test, and scan at the patched layer.
6. Deploy by approved image/package digest.
7. Verify live instances run the updated version—not just updated source manifests.
8. Enforce rules preventing vulnerable versions from returning.

If vendors backport patches while keeping older version strings, collect vendor/distro evidence and scanner mapping—never assume "scanners are always wrong."

### 10.2. Network/IAM/Cloud Configuration

When pentesting finds over-privileged service accounts or exposed storage:

- Identify genuinely affected resources and identities.
- Scope down to least privilege without breaking legitimate workloads.
- Check network paths, IAM policy inheritance, and cross-workload access.
- Reconcile IaC/GitOps with live runtime state.
- Save negative denied-access tests, not just screenshots of "fixed" configs.
- Check peer environments, accounts, regions, and resources built from the same template.

### 10.3. Exposed Secrets or Tokens

If evidence shows credential exposure, **merely deleting the value from source code is insufficient**. Revoke/rotate credentials, audit everywhere the secret was copied, review granted scope and past activity, upgrade secret storage/sharing practices, and verify old keys no longer work per policy.

If compromise indicators or unauthorized live data access exist, coordinate remediation with **incident response** immediately—never wait for the next release train.

## 11. Java/Spring Boot Scenario: Cross-Tenant Export

### 11.1. System Context

Suppose the system comprises:

- `result-api` serving student grades.
- `report-service` creating export jobs via HTTP.
- `export-worker` consuming messages and building files.
- PostgreSQL storing tenant/class mappings and job states.
- Object storage holding reports; download API enforcing access.
- Identity service issuing access tokens for learners, teachers, and tenant admins.

Business requirement: **Teachers may export grade reports only for assigned classes within their own tenant**. Denied requests must create zero unauthorized jobs or files.

### 11.2. Illustrative Finding

Authorized pentesting used synthetic data for Tenants A and B. The tester sent a Teacher A request targeting Class B. The server returned `403`, yet DB and queue still showed a Class B job.

```http
POST /api/reports/export HTTP/1.1
Host: api.test.example.org
Authorization: Bearer <teacher-A-test-token>
Content-Type: application/json

{
  "classId": "class-B1"
}
```

Domains and tokens here are **hypothetical**, representing no live system. Restrict checks to authorized staging environments and test accounts.

### 11.3. Plausible Fault Flow

```mermaid
sequenceDiagram
    participant C as Teacher A (test)
    participant API as Report API
    participant DB as Job DB
    participant Q as Queue
    participant AUTH as Authorization
    participant W as Worker
    C->>API: Request export class-B1
    API->>DB: Create pending job
    API->>Q: Publish job
    API->>AUTH: Check class/tenant permission
    AUTH-->>API: Deny
    API-->>C: 403 Forbidden
    Q-->>W: Job may still be consumed
    Note over API,W: Side effect happened before authorization
```

This diagram illustrates a **root-cause hypothesis**. Live projects must reconcile code, DB state, event logs, and transactions—never conclude solely from `403`.

### 11.4. Service-Layer Fix

One implementation enforces permissions prior to side effects:

```java
@Service
public class ExportApplicationService {
    private final ClassAuthorization classAuthorization;
    private final ExportJobRepository jobRepository;
    private final OutboxRepository outboxRepository;

    @Transactional
    public UUID requestExport(
            AuthenticatedActor actor,
            UUID classId,
            String idempotencyKey) {

        // Must verify tenant + assignment + export permission on the backend.
        ClassAccess permitted = classAuthorization.requireExportPermission(
            actor, classId
        );

        // Deduplication and binding the idempotency key to actor/tenant/payload
        // must be enforced by the repository/service.
        ExportJob job = jobRepository.createAuthorized(
            actor.userId(),
            permitted.tenantId(),
            classId,
            idempotencyKey
        );

        // Transactional outbox: store event within the same DB transaction.
        // Separate publisher emits post-commit; consumer must be idempotent.
        outboxRepository.append(
            ExportRequested.from(job)
        );

        return job.id();
    }
}
```

This code expresses **design intent**, not a complete runnable implementation. `AuthenticatedActor`, `ClassAuthorization`, `OutboxRepository`, `ExportJobRepository`, and `ExportRequested` are hypothetical types/helpers; merely having a method named `requireExportPermission` **does not prove** its authorization logic is right.

### 11.5. Follow-Up Considerations for the Fix

Pre-job checks are essential yet may be insufficient alone:

| Risk | Mitigation Focus |
|---|---|
| **Time-of-check/time-of-use (TOCTOU)** | Rights may be revoked between check and worker run; enforce policy at execution/download |
| **Transactions & messaging** | Keep DB commits and queue publishing consistent, e.g., outbox pattern where suitable |
| **Duplicate requests** | Idempotency keyed by identity/tenant/action/payload; prevent duplicate jobs |
| **Forged queue messages** | Worker verifies origin, job state, and tenant/permissions rather than trusting raw payloads |
| **Download bypasses** | Proper file link/ACL/TTL and download authorization |
| **Cross-tenant caching** | Cache keys and scoping preventing data cross-contamination |
| **Bulk exports** | Authorize every class/object, not just the first item |
| **Auditing** | Record actor, decision, correlation/job ID without leaking tokens/PII |

### 11.6. Worker-Side Defense-in-Depth Layer

Workers can verify `jobId` originated from a trusted backend, stays in a valid state, and references an object belonging to the recorded tenant. If policy requires rights to remain active at execution time, the worker must re-check permissions or validate an approved authority snapshot per business requirements and threat model.

Never blindly trust `tenantId` in queue messages if alternate producers can publish. Enforce message identity, publish permissions, schema validation, and idempotent handling.

### 11.7. Verifying Expected Outcomes

| Case | Expected HTTP | Expected Side Effect |
|---|---|---|
| Teacher A exports assigned Class A | `202 Accepted` per contract | Single valid job; proper audit |
| Teacher A exports Tenant B Class B | `403` or `404` per contract | Zero unauthorized jobs/queues/files |
| Teacher A exports unassigned Class A | Deny | Zero unauthorized side effects |
| Learner calls teacher export endpoint | Deny | Zero jobs |
| Expired token or wrong audience | Auth denial | Zero jobs |
| Rights revoked before worker runs | Per revocation policy | No out-of-policy export/file |
| Request retried post-timeout | Per idempotency contract | No duplicate rule-breaking jobs |
| Worker hits storage failure | Controlled error | Never falsely mark completed or expose file public |

## 12. Writing Regression Tests for the Fix

### 12.1. Negative Integration Test

Spring Boot `MockMvc` example. Fixtures and helpers are illustrative pseudocode showing behavioral assertions—not runnable without a matching codebase.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ExportAuthorizationSecurityIT {

    @Autowired MockMvc mvc;
    @Autowired TestFixtures fixtures;
    @Autowired SignedTestTokenIssuer tokens;

    @Test
    void foreignTenantExportMustNotCreateSideEffects() throws Exception {
        var teacherA = fixtures.teacher("tenant-A");
        var classB = fixtures.classInTenant("tenant-B");
        String jwt = tokens.validAccessToken(teacherA);

        mvc.perform(post("/api/reports/export")
                .header("Authorization", "Bearer " + jwt)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"classId\":\"" + classB.id() + "\"}"))
            .andExpect(status().isForbidden());

        assertThat(fixtures.jobsFor(classB.id())).isEmpty();
        assertThat(fixtures.publishedMessagesFor(classB.id())).isEmpty();
        assertThat(fixtures.exportFilesFor(classB.id())).isEmpty();
    }
}
```

If the product intentionally uses `404` to conceal resource existence, adjust the expected status per contract. The core assertion is **preventing any unauthorized data exposure or creation**.

### 12.2. Positive Test Preventing Deny-All Fixes

```java
@Test
void assignedTeacherCanStillCreateOneExport() throws Exception {
    var teacherA = fixtures.teacher("tenant-A");
    var classA = fixtures.assignedClassFor(teacherA);
    String jwt = tokens.validAccessToken(teacherA);

    mvc.perform(post("/api/reports/export")
            .header("Authorization", "Bearer " + jwt)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"classId\":\"" + classA.id() + "\"}"))
        .andExpect(status().isAccepted());

    assertThat(fixtures.jobsFor(classA.id())).hasSize(1);
}
```

Testing only denials lets a broken "deny-all" patch pass while breaking legitimate features. Remediation needs both **positive functional regression** and **negative security regression**.

### 12.3. Real vs. Mocked Authentication Tests

`SignedTestTokenIssuer` is a hypothetical test helper. Tests injecting mock principals or `with(jwt())` help check policy logic, yet **may bypass real JWT signature verification**. For token-validation findings, run integration tests exercising the live verifier with wrong issuers, audiences, signatures, expiries, and endpoints along the target path.

### 12.4. Reliable Async Testing

For queues/workers:

- Reset job DB, queue, and storage fixtures between tests.
- Use test consumers/outboxes or bounded state polling—avoid arbitrary `Thread.sleep`.
- Attach correlation IDs linking API calls to jobs/events/files.
- Confirm denied jobs never publish, or if a stale event arrives, the worker blocks out-of-policy processing.
- Test idempotency and partial-failure states.

**`MockMvc` tests can bypass ingress/gateways or workload IAM.** When claims span those boundaries, supplement with staging tests matching production topology and state limitations.

## 13. Retesting: What Does It Mean?

**Retesting** verifies that a finding was resolved after changes by re-running the original discovery conditions and related paths. It may be done by the original tester or an independent qualified party per organizational process.

### Differences Between Fix Verification and Full Re-Pentest

| Form | Goal | When Used |
|---|---|---|
| **Developer verification** | Confirm code/config meets acceptance criteria | Every PR/fix |
| **Security regression tests** | Prevent recurrence in CI/CD | Maintained continuously |
| **Targeted pentest retest** | Confirm original finding no longer exploitable in scope | Prior to closing critical findings |
| **Adjacent-path review** | Hunt for same-root-cause variants elsewhere | Systemic flaws |
| **Full reassessment** | Broad re-evaluation after major architecture/risk shifts | When targeted retesting is insufficient |
| **Production verification** | Fix runs live and policies hold | Post-deploy within safe authorized bounds |

Never report "passed pentest" from developer unit tests alone. Equally, a full new pentest is unnecessary when a finding has clear retest criteria and well-bounded scope.

### 13.1. Retest Acceptance Criteria

Define prior to fixing:

1. Original scenario no longer violates the security requirement.
2. Same-root-cause paths appropriately checked.
3. Side effects and data states remain clean.
4. Authorized users can still perform business actions.
5. No new weaknesses introduced via configs/rollbacks/alternate routes.
6. Tests ran against the exact identified build, environment, and version.
7. Expected/actual evidence and reviewer sign-off exist.

### 13.2. Failed Retests

If the main API is patched while v1 still allows cross-tenant exports, do not close the finding as fully fixed. Record:

- **Partially fixed:** one path fixed, another remains vulnerable.
- **Failed retest:** original condition or equivalent impact persists.
- **Needs investigation:** inconclusive due to environment, data, or permission issues.

State clearly **which scope passed and which still fails**; schedule follow-up fixes or adjust plans accordingly.

### 13.3. "Not Reproducible" Is Not "Safe"

If a tester cannot reproduce because a fixture token expired, the service was down, or test data vanished, conclude **retest inconclusive**—never auto-mark `FIXED_VERIFIED`. Restore valid preconditions, check logs, or verify via independent means.

## 14. From Code to Production: The Remediation Evidence Chain

A flaw may be fixed in source code while remaining live in production. Link:

**Finding → security requirement → fix commit → reviewed PR → CI tests → build artifact digest → deployment → runtime verification → retest → closure.**

### 14.1. Verification Layers

| Layer | Question | Evidence |
|---|---|---|
| **Source** | Changed code/config in the right spot? | PR diff, review, commit |
| **Build** | Artifact built from exact source and dependencies? | CI run, build/provenance, SBOM, digest |
| **Pre-release test** | Security invariants and related features pass? | Automated tests, test data, reports |
| **Deployment** | Exact artifact deployed to target environment? | Image ID/digest, release record, rollout state |
| **Runtime behavior** | Controls active in target environment? | Safe post-deploy checks, config validation |
| **Independent retest** | Tester confirmed fix within scope? | Retest report, expected/observed, limits |
| **Ongoing monitoring** | Does flaw reappear or get rolled back? | Alerts, deployment drift, finding lifecycle |

### 14.2. Look Beyond Tags or Green Pipelines

Container tags are mutable. Reconcile digests when verifying which artifact was tested and which runs live. Across multi-region/tenant/worker fleets, verify every in-scope instance.

For instance, bumping a dependency in `pom.xml` does not prove runtime images updated. Fixing a Kubernetes manifest in Git does not prove the cluster applied it. Editing Terraform code does not prove live IAM permissions changed.

### 14.3. Reopen on Rollback

If a patched release passes retesting yet production rolls back to an older vulnerable build, policy must evaluate reopening the finding. Maintain versioned findings/evidence and drift detection for returning vulnerable artifacts.

## 15. Finding Governance: Statuses, Owners, and Approval Flows

| Suggested Status | Interpretation |
|---|---|
| **RECEIVED** | Finding received, unverified |
| **TRIAGED** | Evidence/risk/owner assessed |
| **CONFIRMED** | In-scope requirement violation verified |
| **FIX_PLANNED** | Remediation plan and deadline set |
| **MITIGATED** | Interim controls active; residual risk remains |
| **FIX_IMPLEMENTED** | Source/config updated; deployment unverified |
| **DEPLOYED_PENDING_RETEST** | Deployed, awaiting sufficient retesting |
| **PARTIALLY_FIXED** | Some paths fixed; others remain vulnerable |
| **RETEST_INCONCLUSIVE** | Insufficient evidence to decide fixed vs. unfixed |
| **FAILED_RETEST** | Original flaw or same-cause variant persists |
| **FIXED_VERIFIED** | Acceptance criteria met within recorded scope |
| **RISK_ACCEPTED** | Residual risk formally approved with conditions |
| **CLOSED** | Workflow complete per policy with evidence and sign-off |
| **REOPENED** | Flaw recurred or assumptions/controls failed |

These names are **illustrative**, not universal across all trackers. Programs may use fewer states while preserving exact semantic boundaries—especially among **implemented, deployed, verified, and accepted**.

### Separation of Duties

- **Engineering/service owner:** fixes code/configs, tests, and deploys.
- **Security/AppSec:** triages, proposes criteria, reviews risks and evidence.
- **Pentest assessor:** validates findings and retests per scope/authority.
- **Platform/DevOps/SRE:** manages infra, artifacts/deploys, monitoring.
- **Risk owner:** approves residual risk within authority.
- **Release/change approver:** authorizes releases per policy and evidence.
- **Audit/assurance reviewer:** verifies completeness, integrity, and traceability.

The discoverer does not automatically hold authority to accept residual risk. Nor should the code fixer serve as sole evidence source for high-risk closures when policy demands independence.

## 16. Risk Acceptance and Exceptions When Immediate Fixes Are Blocked

Organizations may encounter findings unfixable right away due to missing vendor patches, legacy incompatibilities, or major architectural rewrites. The right choice is never relabeling "Safe," but **evaluating residual risk and applying an authorized exception process**.

### 16.1. Mandatory Questions

1. Which assets, releases, and environments remain exposed?
2. How can exposure be tightened immediately?
3. Are compensating controls genuinely effective or merely documented?
4. If interim controls fail, what is the plausible worst-case impact?
5. Which risk owner holds authority; must business/data owners be notified?
6. Does the exception carry a clear expiry date and revocation trigger?
7. Is there a root-cause fix milestone, budget, or replacement roadmap?
8. Will new exploits, advisories/KEVs, or increased exposure trigger re-review?

### 16.2. Conditional Exception Example

```yaml
exception_id: "PT-EX-DEMO-01"
finding_id: "PT-F-DEMO-07"
service: "legacy-import-worker"
scope:
  environment: "restricted-staging"
  artifact_digest: "sha256:<verified-artifact-digest>"
  functionality: "Import files from designated partner source"
reason: "Legacy dependency incompatible with upgraded release"
residual_risk:
  scenario: "Parser processes external data under legacy config"
  impact: "Confidentiality/availability per risk review"
  uncertainty: "Dynamic plugins not fully tested"
compensating_controls:
  - "Restrict ingress and egress via allowlist"
  - "Reduce worker privileges"
  - "Cap file sizes and download sources"
verification:
  - "Network policy negative tests"
  - "Worker sandbox/config checks"
  - "Monitoring alerts test"
owner: "service-risk-owner"
approved_by: "<authorized-risk-approver>"
expires_at: "<approved-expiry-date>"
remediation_target: "<approved-migration-milestone>"
reassessment_triggers:
  - "Patch or supported replacement available"
  - "Exposure or trust boundaries change"
  - "Active exploitation signals or new findings"
status: "CONDITIONAL_ACCEPTANCE"
```

This sample uses synthetic data, not an approved exception. **Scope and compensating controls must be verified**, never hand-waved as universally accepted.

### 16.3. Never Use Suppression in Place of Risk Decisions

Hiding or suppressing findings in scanners/tickets is not remediation. True false positives need disproving evidence. Unpatched yet temporarily accepted flaws retain risk status and approvals. Dashboards may filter accepted items without erasing history or falsely reporting "patched."

## 17. Connecting to Incident Response When Pentesting Reveals Live Harm

Authorized pentesting does not mean risks are purely theoretical. Sometimes evidence reveals possible prior unauthorized access, leaked tokens, integrity loss, or active exploitation.

### 17.1. Escalation Triggers

- Live out-of-scope user data observed in responses.
- Logs reveal suspicious use of tokens or credentials.
- Indicators an account/worker was already compromised.
- Unauthorized export/file created or downloaded in production.
- System instability or outages during testing.
- Critical-system finding paired with fast-rising exploitability.

### 17.2. Coordination Steps

1. Follow RoE: halt or restrict risky tests.
2. Notify designated contacts and Security Operations/Incident Response immediately where appropriate.
3. Preserve minimal evidence with access controls and timestamps.
4. Assess authorized containment: cut exposure, revoke credentials, pause features.
5. Investigate impact scope through a separate incident response process—never expand pentesting unilaterally out of scope.
6. Once stabilized, remediate root cause and verify alongside detection controls.
7. Update lessons learned, test coverage, playbooks, and evidence.

Where breach/data-protection notification laws apply, responsible legal/compliance parties must evaluate duties by jurisdiction and exact data involved—never assume every pentest finding triggers a breach notice.

## 18. Building Traceable Remediation Records

Records should link business decisions to technical changes rather than collecting disconnected links.

### 18.1. Sample Remediation Record

```yaml
remediation_id: "REM-PT-DEMO-001"
source:
  pentest_engagement: "PT-DEMO-2026-Q4"
  finding_id: "PT-F-DEMO-001"
  assessor_report: "restricted-report://<report-reference>"
service:
  name: "report-service"
  owner: "report-service-team"
  data_classification: "student-records"
affected_scope:
  environments: ["staging", "production-under-review"]
  api: "POST /api/reports/export"
  artifact_digest_before: "sha256:<before-digest>"
risk:
  root_cause: "Export job persisted before object authorization"
  scenario: "Tenant A teacher creates job for Tenant B class"
  priority: "HIGH (illustrative)"
  decision_owner: "authorized-risk-owner"
security_requirement:
  id: "REQ-EXPORT-001"
  invariant: "No job/message/file created without class/tenant permissions"
remediation:
  approach: "Fix ordering and enforcement in service/worker"
  change_reference: "pr://<reviewed-change>"
  code_review: "review://<review-id>"
  build_id: "<ci-run-id>"
  artifact_digest_after: "sha256:<new-digest>"
verification:
  tests:
    - "negative-cross-tenant-export"
    - "positive-assigned-class-export"
    - "worker-job-authorization"
    - "download-authorization"
  artifact_scan: "ci://<artifact-scan>"
  deployment: "change://<release-record>"
  runtime_check: "evidence://<deployed-digest-and-config>"
retest:
  assessor: "<authorized-retester>"
  scope: "staging with fake tenant A/B"
  result: "PENDING"
  report: "<retest-report>"
limitations:
  - "Production object storage policy will be verified separately"
residual_risk:
  status: "PENDING_DECISION"
closure:
  status: "OPEN"
  approver: "<authorized-closure-reviewer>"
```

URLs, digests, IDs, and statuses illustrate structure only. Never populate `PASS` or `FIXED_VERIFIED` before actual testing.

### 18.2. Required Evidence Attributes

| Attribute | Question to Answer |
|---|---|
| **Relevance** | Which exact fix claim does the evidence support? |
| **Correctness** | Do methods/expected outcomes match valid policy? |
| **Completeness** | Covered in-scope entry points, identities, environments, and side effects? |
| **Freshness** | Tied to current commit, build, config, and timestamp? |
| **Provenance** | Who/which tool produced the evidence, on what data? |
| **Integrity** | Can reports/logs detect tampering and maintain audit trails? |
| **Repeatability** | Can tests be re-run with documented fixtures and preconditions? |
| **Independence** | Does review independence match risk and policy? |
| **Availability/retention** | Can auditors/reviewers access it under proper rights when needed? |
| **Honest uncertainty** | Are untested areas, assumptions, and inconclusive outcomes explicit? |

For example, a `403 Forbidden` screenshot alone cannot disprove side effects. Conversely, a bundle containing requests/responses, job counts, queue inspection, storage assertions, and artifact digests builds a far stronger claim.

## 19. Retest Plan Template: From Finding to Acceptance Criteria

Retest plans require approval/coordination beforehand, especially when touching shared environments.

```yaml
retest_plan_id: "PT-RETEST-DEMO-001"
finding: "PT-F-DEMO-001"
objective: "Verify object authorization prior to any export side effects"
authorization:
  reference: "<approved-retest-authorization>"
scope:
  service: "report-service"
  environment: "isolated-staging"
  artifact_digest: "sha256:<candidate-digest>"
  identities:
    - "teacher-A"
    - "learner-A"
    - "tenant-admin-A"
  resources:
    - "class-A-assigned"
    - "class-A-unassigned"
    - "class-B-foreign"
cases:
  - id: "RT-01"
    action: "Teacher A exports assigned class A"
    expected: "Allowed, exactly one authorized job"
  - id: "RT-02"
    action: "Teacher A exports foreign tenant class B"
    expected: "Denied, zero jobs/messages/files"
  - id: "RT-03"
    action: "Learner A calls teacher export operation"
    expected: "Denied, zero jobs/messages/files"
  - id: "RT-04"
    action: "Teacher A with revoked role, pending job"
    expected: "Behavior conforms to approved revocation policy"
  - id: "RT-05"
    action: "Repeat request after simulated retry"
    expected: "No duplicate unauthorized side effects"
  - id: "RT-06"
    action: "Use old API version and worker entry point"
    expected: "No authorization bypass in reviewed scope"
evidence:
  - "Redacted HTTP assertions"
  - "DB/queue/storage state comparisons"
  - "CI run, source commit, runtime config"
stop_conditions:
  - "Unexpected impact on non-test data"
  - "Service stability below approved limit"
results:
  status: "NOT_RUN"
  reviewer: "<authorized-reviewer>"
```

This template illustrates **defensive verification in an authorized environment**, never guidance to probe third-party assets.

### Retest Matrices Must Distinguish Four Outcomes

| Test | Possible Result | Meaning |
|---|---|---|
| RT-01 positive | Pass | Did not break into deny-all |
| RT-02/03 negative | Pass | Tested unauthorized paths blocked |
| RT-04 lifecycle | Fail | Revoked rights not enforced per policy |
| RT-05 retry | Inconclusive | Could not reproduce timeout condition in run |
| RT-06 alternate path | Not run | Lacks evidence for legacy API/worker |

Here, **you cannot conclude the finding is fully fixed across scope** despite some passing tests. Document what passed/failed, gather missing evidence, and resolve remaining gaps.

## 20. CI/CD: Preventing Fixed Bugs from Returning

Remediation should convert discovered weaknesses into **durable controls**.

### 20.1. Phased Verification Layers

| Phase | Action | Evidence |
|---|---|---|
| **Design** | Update threat models, requirements, ADRs | DFD/ADR, risk scenarios |
| **PR/code review** | Review root-cause fix, data flows, alternate paths | Code diffs, reviewer approvals |
| **CI** | Unit/security integration tests, SAST/SCA, config checks | Test runs, issue links |
| **Release candidate** | Check built artifact, regressions, and retest scope | Image digest, test report, SBOM/provenance if used |
| **Pre-release gate** | Review open findings, exceptions, and owner sign-offs | Release risk record |
| **Deployment** | Reconcile deployed runtime artifact/config | Revision/digest, rollout evidence |
| **Post-release** | Safe smoke tests, monitoring, drift detection | Alerts, runtime inventory |
| **Change-driven review** | Retest when actors/tenants/routes/trust boundaries change | New test evidence, changelog |

### 20.2. Illustrative Pipeline

```yaml
# Process description pseudocode, not verbatim executable CI YAML.
pipeline: pentest-remediation-verification
source:
  finding: "PT-F-DEMO-001"
  fix_commit: "<reviewed-commit>"
stages:
  - check_root_cause_fix_and_security_review
  - build_immutable_artifact
  - run_unit_and_positive_functional_tests
  - run_cross_tenant_negative_tests
  - verify_queue_storage_and_audit_side_effects
  - run_sast_sca_and_config_checks
  - deploy_candidate_digest_to_isolated_staging
  - run_targeted_retest_scenarios
  - link_evidence_to_finding_and_release
  - evaluate_policy_for_release_and_exceptions
gate:
  critical_security_invariants: "MUST_PASS"
  test_errors_or_skips: "NOT_EQUIVALENT_TO_PASS"
  confirmed_high_risk_findings: "BLOCK_OR_APPROVED_EXCEPTION"
evidence:
  - "reviewed-commit-and-digest"
  - "test-matrix-and-actual-results"
  - "redacted-retest-report"
  - "risk-and-release-decision"
```

### 20.3. Avoid Automation Traps

- Never treat `SKIPPED` or `ERROR` as `PASS`.
- Never run the entire test suite under one over-privileged principal.
- Never mock the very authorization policy being verified.
- Never rely on mutable image tags without checking digests.
- Never let scripts swallow security test exit codes.
- Never run negative tests without positive tests.
- Never auto-close findings solely on a green pipeline; check scope, evidence, and retest policy.

## 21. Multi-Layer Remediation and Change Management

A finding may span multiple teams and affect service availability, making remediation a **change management** problem too.

### 21.1. Factors Requiring Planning

- Affected services, tenants, regions, and dependencies.
- Minimal-impact timing around classes/exams.
- Compatibility across APIs, DB schemas, queue messages, and file formats.
- Post-change TLS, authentication, IAM, and observability configs.
- Rolling/canary/blue-green strategies, capacity, and health checks.
- Data migration and reconciliation plans if prior data was corrupted.
- Stop, rollback, or roll-forward criteria.
- Approvers, communications, and incident response readiness.

### 21.2. Rollbacks Can Reopen Vulnerabilities

If a security patch causes a regression requiring rollback, assess:

1. Is the older version still exploitable, and what is current exposure?
2. Can we roll forward with a corrected patch or isolate the feature?
3. How long will the rollback last, and what compensating controls exist?
4. Who approves residual risk while the vulnerable build returns?
5. Do monitoring and inventory detect old artifacts reappearing?
6. Were findings and risk records reopened/updated?

**Rollbacks are never security-neutral.** Restoring availability can re-elevate confidentiality/integrity risk, requiring a holistic decision.

### 21.3. Coordinated Multi-Team Changes

Fixing API BOLA might require:

| Team | Change |
|---|---|
| Backend | Service authorization, request validation, transactions |
| Worker | Job identity, tenant scope, revocation/permission policy |
| Database | Constraints, tenant scoping, migrations if needed |
| API gateway | Consistent token/audience/routing policies |
| Object storage | Bucket/object ACLs, lifecycle/TTL, signed-link policies |
| QA/Security | Positive/negative/async tests, targeted retests |
| SRE/Platform | Deploy ordering, rollout, monitoring, rollback constraints |
| Risk/Business | Assess prior affected data, sign off changes |

A small backend patch may remain incomplete until dependent teams finish their corresponding controls.

## 22. Assurance Case: Proving Remediation Achieved Objectives

Security assurance does not aim for a vague "all findings fixed," but **specific evidence-backed claims**.

### 22.1. From Finding to Claim

```text
GOAL: Release R prevents cross-tenant grade-report exports within tested scope
 |
 +-- CLAIM A: Root cause is fixed in service and worker
 |     +-- EVIDENCE: Reviewed code, design review, policy implementation
 |
 +-- CLAIM B: Security invariant holds in multi-tenant data tests
 |     +-- EVIDENCE: Positive/negative test matrix, DB/queue/storage checks
 |
 +-- CLAIM C: Related entry points and variants are covered
 |     +-- EVIDENCE: API inventory, legacy-version tests, download/worker tests
 |
 +-- CLAIM D: Tested artifact matches deployed artifact in scope
 |     +-- EVIDENCE: Commit, build provenance, image digest, runtime state
 |
 +-- CLAIM E: Retests and risk decisions are valid
 |     +-- EVIDENCE: Assessor retest, finding status, approvals
 |
 +-- ASSUMPTIONS: Test identities/fixtures accurately model authorization policy
 +-- LIMITATIONS: Out-of-scope third-party workflows remain untested
```

### 22.2. Claim – Control – Evidence Matrix

| Claim | Security Control | Post-Remediation Evidence | Conclusion |
|---|---|---|---|
| CLM-01: Only authorized actors create jobs | Service object-level authz | Negative role/tenant tests + code review | Pass/fail/inconclusive |
| CLM-02: Zero unauthorized side effects | Transaction/outbox/worker validation | DB/queue/storage assertions | Pass/fail/inconclusive |
| CLM-03: Properly authorized downloads | ACL, TTL, signed-link policy | Cross-tenant download tests | Pass/fail/inconclusive |
| CLM-04: Legitimate functionality intact | Positive regression tests | Allowed-flow tests | Pass/fail/inconclusive |
| CLM-05: All in-scope releases patched | Artifact digest + deployment controls | Image inventory, runtime validation | Pass/fail/inconclusive |
| CLM-06: Recurrence will be detected | CI regressions + monitoring | Test gate configs, observed alerts | Pass/fail/inconclusive |

**Claim boundaries must match evidence boundaries.** Passing staging tests does not prove identical production configuration; add runtime checks or state assumptions explicitly.

### 22.3. Evidence Independence

For findings touching sensitive data, organizations may mandate independent AppSec or assessor retesting rather than accepting "developer says fixed." Independence should scale with risk, complexity, and audit obligations—though an independent reviewer never replaces reproducing preconditions and understanding the domain.

## 23. Quality and Protection of Remediation Evidence

Technical evidence records often contain tokens, endpoints, responses, and sensitive data. Enforce:

- **Data minimization:** keep only values needed to prove findings and fixes; prefer synthetic data.
- **Redaction:** scrub tokens, cookies, API keys, PII, and unnecessary details.
- **Access control:** restrict detailed logs/reports to authorized roles.
- **Integrity:** log IDs, timestamps, tool versions, edit histories, and artifact digests/hashes where suitable.
- **Retention:** retain per policy with timely deletion workflows.
- **Traceability:** link findings, fix commits, CI runs, test cases, and releases.
- **Scope limitation:** state environments, test data, versions, tested paths, and untested areas.
- **Incident evidence separation:** forensic investigation data may carry stricter protection/retention rules.

### Weak vs. Strong Evidence Examples

| Weak Evidence | Why Weak? | Stronger Evidence |
|---|---|---|
| "Fixed in commit abc" | Does not prove deployed | PR/review + build/digest + deployed runtime |
| "HTTP returned 403" | Side effects may still occur | HTTP + DB/queue/file assertions |
| "Scanner stopped complaining" | Rules/coverage/advisories may have shifted | Artifact inventory + affectedness + test/report |
| "We disabled the feature" | Unknown if alternate paths stay open | Gateway/worker configs + negative reachability tests |
| "Retest passed" | Unclear which cases or build | Retest matrix, environment, assessor, expected/actual |
| "Risk accepted verbally" | Unauditable, lacks expiration | Risk record with owner, approval, scope, expiry |

## 24. When Findings Should Be Split, Merged, or Expanded

Pentests may report multiple symptoms of one root cause, or one finding may harbor several distinct causes.

### 24.1. Merging Findings with Shared Root Cause

If five endpoints lack object authorization due to one flawed service library, manage them under one remediation workstream to fix the shared policy. Still retain traceability to **every affected endpoint and test**—never merge to hide bug counts or skip retesting.

### 24.2. Splitting Multi-Cause Findings

One "export data leakage" finding might span:

- API failing class/tenant checks.
- Worker trusting forged messages.
- Object storage exposing overly long public download links.

Three causes need three owners or three acceptance criteria. Split into subtasks/findings to clarify ownership and verify each control.

### 24.3. Discovering Similar Issues Outside Pentest Scope

Engineering may proactively audit sibling services, especially when a flaw originates in a shared library/pattern. However, if assessors must test assets outside the old pentest RoE, update scope and authorization first. Never mark out-of-scope services "pentested" just because similar patches landed.

### 24.4. Avoid Duplicate Closure Mismatches

When multiple teams patch one issue, maintain a single source of truth for statuses/decisions or synced tracker mappings. Never leave a finding "fixed" in the pentest tracker while "open" without an owner in the vulnerability register, or vice versa.

## 25. Metrics: Measuring Risk Reduction Rather Than Ticket Closure

| Metric | What It Measures | Pitfall to Avoid |
|---|---|---|
| **Time to acknowledge** | Report delivery to owner acknowledgment | Speed does not guarantee accurate triage |
| **Time to triage** | Finding to clear priority/impact/owner | Downgrading severity to look faster is wrong |
| **Time to mitigate** | Discovery to verified interim control | Mitigated does not equal fixed |
| **Time to remediate** | Finding to deployed fix | Deployed is not yet retested |
| **Time to verified closure** | Finding to passing evidence and sign-off | Measure separately from code merge |
| **Reopen/failed retest rate** | Incomplete fixes or regressions | Analyze root causes; do not blame testers |
| **Recurrence by weakness class** | Do BOLA/SSRF/logging flaws recur? | Depends on coverage and classification |
| **Systemic fix coverage** | Sibling paths sharing root cause reviewed? | Does not replace targeted scope tests |
| **Residual risk backlog/age** | Accepted, open, overdue findings | Exceptions must not persist forever |
| **Patch/release drift** | Do vulnerable artifacts return to prod? | Requires live runtime reconciliation |
| **Regression adoption** | Critical findings converted to automated tests | Skipped tests provide zero value |
| **Evidence completeness** | Closures backed by retests/artifacts/decisions | Filled fields can still hold wrong substance |
| **Business-risk exposure window** | Duration assets faced confirmed risk | Separate detection time from onset time |

### Sample Operational Dashboard

| Finding | Owner | Risk | Action | Verification | Status |
|---|---|---|---|---|---|
| PT-01 — Cross-tenant export | Report team | High (demo) | Service + worker authz | Negative + async tests | Retest pending |
| PT-02 — Outdated parser | Platform team | Under review | Patch/replace | Artifact + runtime scan | Fix planned |
| PT-03 — Debug exposure | SRE | Medium (demo) | Close ingress route | Runtime route check | Fixed verified |
| PT-04 — Legacy CORS | Web team | Under review | Review API scopes | Origin/credential tests | Needs investigation |

This table is hypothetical; never treat demo priorities as production defaults. Good dashboards display **risk, owner, deadline, scope, evidence, and retest timing** rather than bare "Open/Closed" counts.

### Beware KPI Pressure

Rewarding solely "high ticket closure" pushes teams to suppress alerts, abuse false-positive flags, or close pre-deployment. Metrics should incentivize **verified fix effectiveness, shrinking high-risk age, and preventing recurrence**.

## 26. Common Post-Pentest Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating the pentest report as the end | Findings lack owners/plans | Enforce intake-to-verified-closure workflow |
| Closing tickets on PR merge | Target artifact may remain stale | Link build/digest/deployment/retest |
| Patching only one sample endpoint | Sibling routes using same pattern stay flawed | Root-cause and systemic reviews |
| Changing status code without stopping side effects | Data/worker hazard persists | Assert DB, queue, file, audit state |
| Using WAF as sole cure for BOLA | Object-level authz remains absent | Fix core business control |
| Suppressing scanner and calling it fixed | Underlying risk may persist | Require affectedness proof or risk acceptance |
| Retesting only the initial failing case | Variants bypass the patch | Positive/negative + adjacent paths |
| Skipping positive tests post-fix | Fix may break legitimate access (deny-all) | Functional and security regressions |
| Omitting test version/config | Hard to reproduce; prod may differ | Artifact/release traceability |
| "Not reproducible" = fixed | Test data/preconditions may be broken | Mark inconclusive; investigate |
| Accepting risk without owner/expiry | Exceptions linger indefinitely | Approvals, expiries, reassessment triggers |
| Skipping incident response coordination | Misses signs of live data leaks | Follow escalation/containment procedures |
| Rolling back to flawed image without updating finding | Risk returns while dashboard stays green | Reopen triggers and runtime drift detection |
| Deleting old reports after passing retest | Loses audit history | Retain before/after evidence properly |
| Automating tests misaligned with policy | Tests pass while invariants fail | Map risk → requirement → test |
| Prioritizing solely by CVSS | Priorities mismatch real asset risk | Exploitability, exposure, impact, uncertainty |

## 27. Post-Pentest Remediation Checklist

### A. Intake and Triage

- [ ] Every finding has ID, asset, owner, version, and evidence?
- [ ] Expected/actual, security requirement, and impact clear?
- [ ] Confirmed, candidate, false positive, or unknown separated with evidence?
- [ ] Risk level and priority follow organizational methodology?
- [ ] SLA, escalation, and containment triggers set where needed?
- [ ] Evidence stored securely, redacted, and traceable?

### B. Root Cause and Fix Design

- [ ] Root cause identified rather than patching response symptoms?
- [ ] Sibling entry points, services/workers/tenants sharing logic reviewed?
- [ ] Security invariants and acceptance criteria testable?
- [ ] Fix design reviewed with business, platform, and AppSec teams?
- [ ] Fix preserves authn/authz, TLS, logging, and data integrity?
- [ ] Appropriate migration, rollout, and rollback/roll-forward plans ready?

### C. Execution and Verification

- [ ] Code/config/dependency changes reviewed?
- [ ] Positive (authorized) and negative (unauthorized) tests included?
- [ ] DB/queue/cache/storage state/side effects verified where relevant?
- [ ] CI, source commit, build ID, artifact digest, and environment linked?
- [ ] Deployment verified running fixed artifact across all in-scope instances?
- [ ] Targeted retests use proper data/identities without exceeding scope?
- [ ] Failed/inconclusive/skipped tests kept distinct from passes?
- [ ] Related adjacent paths and API versions evaluated?

### D. Closure and Continuity

- [ ] Finding closed per criteria with authorized sign-off?
- [ ] Residual risks/exceptions carry owner, expiry, controls, and triggers?
- [ ] Critical findings converted into regression tests/guardrails?
- [ ] Monitoring active for rollbacks, config drift, and recurrence?
- [ ] Design/threat model and lessons learned revisited?
- [ ] Risk register, pentest report, and ticket statuses aligned?
- [ ] Final closure states exact scope, limitations, and assessment time?

Checklists do not replace engineering judgment. **A valid closure is a conditional conclusion backed by evidence of fix effectiveness and managed residual risk within defined scope.**

## 28. Scenario Exercise

An authorized pentest of a learning platform uncovers three staging issues:

1. **PT-A:** Tenant A teacher sends Tenant B's `classId` to the export API and gets `403`, yet an unauthorized job enters the queue.
2. **PT-B:** File-import API bundles a parser package carrying an advisory, without confirming whether the affected version/config applies.
3. **PT-C:** Admin endpoint `/api/v1/admin/reports` is unused by the UI, yet the gateway still exposes it under an outdated policy.

Engineering merges a controller PR for PT-A, adds an interim rule for PT-C, and suppresses PT-B because "no PoC exists." No new artifact has deployed; product managers ask to close all three tickets for release.

### Tasks

1. Distinguish which findings are confirmed vs. needing further evidence.
2. Identify plausible root causes and sibling processing paths to inspect for PT-A.
3. Write acceptance criteria for PT-A across service, worker, and storage.
4. Propose positive/negative tests and side-effect assertions for PT-A.
5. Explain why merging the PR cannot close PT-A.
6. For PT-B, specify how to check package/version, runtime affectedness, and exploitability before deciding.
7. Explain why suppressing PT-B is neither remediation nor risk acceptance.
8. For PT-C, how do you verify the interim rule genuinely blocks the route and lacks internal bypasses?
9. Build a `finding → owner → priority → fix/mitigation → evidence → retest → status` table for all three items.
10. When are authorized containment/exceptions needed before release?
11. Assuming production still runs the old image, determine accurate statuses for each finding.
12. Write a scoped assurance claim for the updated release post-retest and live deployment.

### Self-Assessment Hints

Never mark all three "fixed" just because CI or PRs are green. PT-A demands verifying object authorization **before side effects** plus worker/queue/storage checks; PT-B demands checking advisory and artifact affectedness; PT-C demands runtime policy verification and bypass checks. Unknowns require owners and deadlines—never flip them to safe.

## 29. Self-Review Questions

1. Where does post-pentest remediation begin and end within an assurance program?
2. Distinguish remediation, mitigation, containment, and risk acceptance.
3. Why must every finding include expected/actual and root cause?
4. Which inputs inform risk-based priority beyond severity alone?
5. Why does a high CVSS score not automatically jump to the front of every fix queue?
6. How do you recognize a systemic cause versus a single-endpoint flaw?
7. How should a strong requirement for BOLA express its security invariant?
8. Why can returning `403` still leave a cross-tenant export bug open?
9. Transactional outboxes ensure DB/queue consistency, yet why don't they replace authorization?
10. Which trust boundaries need review when workers consume queues?
11. Why do fixes need both positive and negative tests?
12. When is `MockMvc` insufficient proof of live JWT verification?
13. How do retests differ from regression tests and full pentest reassessments?
14. Does "not reproducible" permit closing a finding as `FIXED_VERIFIED`?
15. How do commits, builds, image digests, deployments, and retests connect?
16. What must be checked when a rollback risks reintroducing a flaw?
17. How must risk acceptance be documented to stay auditable?
18. If a pentest reveals live data exposure, which process must remediation coordinate with?
19. Which evidence attributes make a closure record trustworthy?
20. Which metrics gauge remediation effectiveness without encouraging rubber-stamp ticket closures?
21. Which changes should trigger retesting or threat-model re-reviews?
22. How do you turn a pentest finding into durable controls and regression tests?

## 30. Key Takeaways

- **Post-pentest remediation** spans **from finding intake to verified changes and residual-risk management**—never ending at PR merge, deployment, or ticket closure.
- Prioritize via **exploitability, exposure, impact, threat signals, asset criticality, controls, and uncertainty**, not severity labels alone.
- **Root-cause** and **systemic reviews** resolve underlying causes and sibling paths rather than patching single symptoms.
- **Mitigated** and **fixed verified** are distinct; exceptions require **risk owners, scope, authority, expiry, and verified compensating controls**.
- Multi-tenant remediation must verify **identity/role/tenant/object authorization** across all trust boundaries, including queues, workers, and file storage.
- **Retesting** confirms the original scenario, related paths, side effects, positive behavior, exact artifacts, and target environments.
- Evidence must trace **risk → requirement → finding → fix → test → build/deploy → retest → closure** with explicit limitations.
- "Fixed" reports hold only within **verified scope and time**; rollbacks and config changes can reintroduce flaws.
- Mature **SECURITY_SECURITY_ASSURANCE** programs turn pentest lessons into **security controls, regression tests, monitoring, and continuous risk governance**.

### Guiding References

- **NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment:** planning, executing, and reporting security tests.
- **OWASP Web Security Testing Guide (WSTG):** web testing methodology and vulnerability verification.
- **OWASP API Security Top 10 (2023):** API risk categories including BOLA, BFLA, BOPLA, and business flows.
- **OWASP Application Security Verification Standard (ASVS):** requirements for crafting acceptance criteria and security regression tests.
- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** security verification, vulnerability management, and SDLC remediation.
- **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** vulnerability management, change management, auditing, and access controls.
- **NIST SP 800-40 Rev. 4 — Guide to Enterprise Patch Management Planning:** risk-based patching program guidance.
- **MITRE CWE:** classifying root causes/weaknesses to track sibling bugs.
- **FIRST CVSS:** interpreting technical severity by version and vector.
- **OWASP Cheat Sheet Series:** guidance on authorization, SSRF, secrets, logging, and application controls.

In live deployments, verify document versions, organizational requirements, authorized scope, and current release state. **A post-pentest finding should only be declared remediated when evidence demonstrates the security requirement holds within verified scope, and remaining risk is governed by proper authority.**
