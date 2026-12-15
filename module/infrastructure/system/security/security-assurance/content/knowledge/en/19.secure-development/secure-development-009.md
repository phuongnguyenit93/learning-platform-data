# Developer training

## Learning objectives

After this lesson, you can:

- Explain what **developer security training** is, why it is part of **Secure Development** and **security assurance**, and why finishing a course does not mean generated code is secure.
- Identify **competencies needed by role, stack, system, and risk** rather than placing every developer into one generic course.
- Design a progression from onboarding and foundational principles to **secure coding, design review, threat modeling, security testing, cloud/IaC, supply chain, operations, and incident response**.
- Build **Java/Spring Boot labs** with intentional flaws, remediation tasks, positive/negative tests, and criteria proving fixes actually work.
- Assess **knowledge, practical skills, on-the-job application, and control outcomes**; distinguish types of evidence and inference limits.
- Organize training programs with owners, completion rules, coaching, reassessment on technology/threat changes, and skill-gap remediation.
- Apply **Claim – Argument – Evidence** to demonstrate a development team holds appropriate skills applied across Secure SDLC within a defined scope.

## 1. What is developer training?

**Developer training** in secure software development is a program equipping developers to understand **security risks in their daily work**, select sound designs and coding practices, spot flaws, verify their own fixes, and collaborate effectively with security, platform, operations, privacy, and risk owners.

Unlike passive policy briefings, effective training drives observable change: developers know **when to question trust boundaries, who may access which objects, which data must stay out of logs, how to evaluate dependencies, and which negative tests prove the system denies unauthorized actions**.

For instance, a learning platform has a Spring Boot API letting teachers download grade sheets. A developer already knows `@PreAuthorize("hasRole('TEACHER')")` yet does not realize they must check **whether that teacher is assigned to the right class and tenant**. A hands-on training program lets them discover **Broken Object Level Authorization (BOLA/IDOR)** themselves, fix the server-side policy, write negative tests, and grasp why role checks or hiding UI buttons are insufficient.

Within the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely “staff completed information security training,” but building an **evidence-based assessment confirming critical security skills are understood, applied, and verified across design, code, pipelines, and operations**. A course completion certificate evidences attendance or knowledge at test time; it **does not by itself prove** the product satisfies security objectives.

### 1.1. What problems does developer training solve?

| Problem | Project symptom | Competency to build |
| --- | --- | --- |
| Poor grasp of trust boundaries | Assuming requests from internal networks are automatically allowed. | Identifying actors, assets, entry points, trust boundaries, and authorization. |
| Knowing frameworks yet misapplying them | Checking roles only, missing per-resource permissions. | Secure API design, Spring Security, object- and tenant-level checks. |
| Neglecting secondary paths | API is safe yet workers, CSVs, logs, or storage leak data. | End-to-end data flows, async security, minimization, data lifecycle. |
| Missing negative-testing habits | Testing only legitimate user scenarios. | Negative testing, abuse cases, error-path testing, regressions. |
| Tool over-reliance | Treating green scans as completely secure code. | Understanding SAST/SCA/DAST limits and manual verification. |
| Poor secret hygiene | Putting tokens or passwords in configs, logs, or tickets. | Secret lifecycles, workload identity, KMS, and redaction. |
| Unchecked change impact | Adding APIs/regions/vendors without reviewing security impact. | Security review triggers, threat modeling, change assessment. |
| Misunderstanding evidence | Marking PASS without tests/runtime verification. | Claim–Argument–Evidence, verification scope, and findings. |

Training **does not replace** control design, code review, testing, IAM, network isolation, or security assurance. It helps practitioners **design and implement those controls accurately**, while actual effectiveness must be verified independently.

## 2. Distinguishing training, awareness, coaching, and verification

| Activity | Question answered | Appropriate evidence | Overclaims to avoid |
| --- | --- | --- | --- |
| **Security awareness** | Do staff recognize responsibilities and basic risk signs? | Attendance/awareness quizzes, acknowledgements. | Qualified to fix BOLA or design KMS. |
| **Developer training** | Do developers understand and execute taught techniques in labs? | Labs, code, tests, rubrics, reviews. | All production code is written securely. |
| **Coaching/pair review** | Are skills applied during real feature work? | Pull requests, mentor feedback, remediations. | All future changes will pass. |
| **Security champion program** | Does the team have peers spreading patterns and elevating reviews? | Mentoring activity, review decisions, knowledge sharing. | Champions replace security owners or independent reviewers. |
| **Code/security review** | Was a specific change assessed against threats and requirements? | Review comments, test artifacts, code/config revisions. | Developers hold complete expertise in all domains. |
| **Operating verification** | Do controls work in running environments? | Runtime settings, IAM, logs, egress, negative tests. | Completing courses alone suffices. |

**Training outcomes** and **control outcomes** relate yet remain distinct. Organizations should measure both and never substitute video-completion rates for security posture assessments.

## 3. Training needs analysis driven by risk and role

Before choosing courses, identify **who builds which components**, handles **which data/assets**, uses which stack, owns which controls, and lacks which skills.

### 3.1. Inputs for training needs analysis

1. **Service/technology inventory:** Java/Spring Boot, frontend, databases, messaging, Kubernetes, cloud IAM, KMS, CI/CD.
2. **Architecture/DFDs:** public APIs, workers, grade stores, personal data, admin control planes, external integrations.
3. **Threat models/risk registers:** BOLA, SSRF, injection, token misuse, lateral movement, secret exposure, data exfiltration.
4. **Findings/incident history:** recurring bug classes, missed checkpoints, whether developers grasp root causes.
5. **Security requirements and standards:** system-specific rules and obligations; reference OWASP ASVS, OWASP Top 10, OWASP SAMM, NIST SSDF **in applicable versions** to shape competencies, never treating external lists as automatic legal rules.
6. **Interviews and assessments:** developer self-assessments, coding tests, PR reviews, threat-modeling workshops.
7. **Change roadmap:** monolith-to-microservice splits, new vendors, cross-region data moves, token/key architecture shifts.

Handle this data responsibly. Individual assessment scores must never become public lists ranking “weak developers”; the aim is **learning and risk reduction**, with transparent access controls, retention, and evaluation methods.

### 3.2. Role–risk–competency matrix

| Role | Typical risks/decisions | Priority competencies | Assessment practice |
| --- | --- | --- | --- |
| **Backend Java/Spring Boot** | APIs/BOLA, injection, sessions, queues, logs, exports. | Spring Security, object authz, validation, safe data access, tests. | Fix an over-permissive API and write integration tests. |
| **Frontend** | Tokens/sessions, DOM XSS, leaking client data, browser trust. | Context output encoding, safe storage, API boundaries, CSP basics. | Spot XSS or raw data leaked to frontend. |
| **Mobile developer** | Local storage, credentials, deep links, transport, device assumptions. | Platform secure storage, TLS validation, session handling, logging. | Review app flows on expired/lost tokens. |
| **Platform/DevOps** | IAM/networking, containers, CI/CD secrets, IaC, backups. | Least privilege, policy-as-code, workload identity, runtime verification. | Review cloud/Kubernetes policies and negative access tests. |
| **Data engineer/analytics** | PII in pipelines, lineage, pseudonymization, retention. | Classification, minimization, data flows, privacy, transfer reviews. | Inspect schemas/logs/exports and re-identification risks. |
| **Technical lead/architect** | Trust boundaries, ADRs, vendors, crypto choices, abuse cases. | Threat modeling, design trade-offs, security requirements, assurance. | Design-review a high-risk feature. |
| **Security champion** | Helps teams catch flaws and escalate timely. | Facilitation, review patterns, findings, mentoring. | Lead workshops and verify remediation evidence. |
| **QA/test engineer** | Missing negative cases, weak fixtures, false-positive PASS. | Abuse-driven tests, authz matrices, failure injection, evidence. | Build comparative positive/negative test suites. |

Roles set **priorities**, not exemptions. A backend engineer editing CI/CD or data pipelines still needs matching competencies. Map **actual responsibilities** rather than job titles alone.

### 3.3. Scaling training depth by exposure

Even within Spring Boot, risks vary:

- Internal service reading non-sensitive config: needs baselines on inputs, auth, dependencies, secrets, and error handling.
- Public API serving multi-tenant grades: needs deep training on BOLA, tenant isolation, rate limits, data minimization, and negative tests.
- Certificate-signing worker: needs key-purpose governance, KMS, signing, revocation, provenance, and auditing.
- Pipeline processing identity proofing or special personal data: needs privacy/data handling and access, retention, and deletion constraints.

**Avoid “same training for everyone,”** while also preserving foundational skills for engineers currently on lower-risk features.

## 4. Verifiable competency model

### 4.1. From knowing to doing

Distinguish four competency levels:

| Level | Observable behavior | Evidence |
| --- | --- | --- |
| **L1 – Awareness** | Explains risk, spots red flags, knows when to escalate. | Short scenario exercises; explains an abuse case. |
| **L2 – Guided application** | Applies approved patterns to fix flaws in sandboxes, reads tests. | Guided labs, code diffs, green negative test cases. |
| **L3 – Independent execution** | Threat-models, designs fixes, and writes tests for owned features. | Open-ended labs, reviewed real PRs, evidence. |
| **L4 – Leadership/review** | Challenges assumptions, design-reviews, mentors peers, spots test/evidence gaps. | Review rubrics, mentorship, design decisions, and follow-ups. |

Never certify L3 via multiple-choice quizzes alone, nor L4 via years of tenure. Tie competencies to **practical tasks**, public criteria, and qualified evaluators.

### 4.2. Behavioral learning objectives

Instead of vague goals like “understand Spring Security,” write:

> Backend developers can design and implement a grade-reading endpoint enforcing **authenticated principal + course/tenant permissions**, write tests for authorized users and same-role/wrong-resource users, and prove denied calls return zero data and create no side effects.

This objective states **inputs, actions, expected behavior, and evidence**. Sub-skills include:

1. Pinpointing trust boundaries between caller and server.
2. Explaining why role checks alone fall short.
3. Identifying trusted policy sources.
4. Enforcing object-level authorization prior to returning data.
5. Writing positive/negative tests.
6. Interpreting test runs and diagnosing unusual PASS/FAIL outcomes.
7. Stating conclusion limits (e.g., MockMvc tests do not verify database IAM or network segmentation).

### 4.3. Illustrative practical rubric

| Criterion | Needs improvement | Satisfactory | Strong |
| --- | --- | --- | --- |
| **Threat identification** | States only “API is insecure.” | Spots cross-course data access. | Also identifies tenant scope, queues, logs, and download paths. |
| **Authorization** | Checks roles only at client/server. | Verifies resource per principal server-side. | Addresses policy failures, ownership shifts, and worker bypasses. |
| **Testing** | Tests happy path or asserts 403 status only. | Positive/negative tests with sound fixtures. | Verifies side effects, cross-tenant, revoked access, and failure paths. |
| **Data handling** | Logs raw data or returns full entities. | Returns strictly necessary fields. | Protects logs/exports/caches and applies retention. |
| **Evidence** | “Tested manually, looks fine.” | Build-bound test artifacts. | States scope, method, environment, limits, and findings. |

Calibrate rubrics across reviewers to reduce grading variance; set minimum pass bars based on **role risk** rather than subjective preference.

## 5. Tiered training program design

### 5.1. Developer progression path

| Stage | Focus | Methods | Advancement criteria |
| --- | --- | --- | --- |
| **Onboarding** | Policies, accountability, data classes, incident reporting, secret hygiene. | Microlearning + scenario checks. | Demonstrates recognizing and escalating basic risks. |
| **Foundation** | Trust boundaries, OWASP risks, secure APIs, authN/authZ, logging, data handling. | Guided labs and code reading. | Bug-fixing exercises paired with negative tests. |
| **Role-specific** | Spring Boot, frontend, cloud/IaC, data pipelines, mobile per role. | Stack-specific labs and code reviews. | Meets role competency rubric. |
| **Advanced** | Threat modeling, multi-tenant design, async security, KMS, supply chain, incidents. | Open-ended scenarios and tabletops. | Design/PR reviews backed by arguments and evidence. |
| **Continuous practice** | Emerging threats, finding lessons, secure patterns, mentoring. | Security champions, short clinics, PR coaching. | Reassessed when triggers/risks shift. |

Programs work best blending **concise theory – hands-on labs – feedback – on-the-job application – verification**. Increasing lecture hours alone does not ensure skill growth.

### 5.2. Sample 90-minute BOLA module

Illustrative schedule, adjustable to context:

| Activity | Duration | Expected outcome |
| --- | ---: | --- |
| Kickoff with abuse case: class A teacher reads class B grades | 10 min | Identifies assets, actors, and boundaries. |
| Explain sessions, roles, object-level, and tenant authorization | 15 min | Grasps principles and common pitfalls. |
| Read vulnerable Spring Boot service/controller | 15 min | Pinpoints missing enforcement. |
| Fix policy and write tests | 30 min | Produces code, positive, and negative cases. |
| Review and critique solutions | 10 min | Explains why the fix holds and its limits. |
| Mini-assessment and action plan | 10 min | Lists test cases needed for own service. |

**Do not equate finishing a lab with mastering every BOLA variant.** Learners may need reassessment against unseen, unguided scenarios.

### 5.3. Competency-based paths, not one-size courses

Experienced developers may test out of introductory modules **when demonstrating mastery** via rigorous assessments. Conversely, a newly hired engineer assigned to a high-risk signing service needs targeted training or paired reviews before making critical decisions. Waivers require clear criteria, approvers, and review expirations—never self-declared “I already know this.”

## 6. Core curriculum and advanced topics

### 6.1. Secure design and threat modeling

Learners must know how to:

- Identify **assets, actors, entry points, data flows, and trust boundaries**.
- Author abuse cases: “What if an attacker controls headers, paths, or job payloads?”
- Translate threats into **control statements and verification criteria**.
- Distinguish risk acceptance, mitigation, design changes, and exceptions.
- Know when to request security design reviews or Privacy/Cryptography specialists.

A valuable lab asks teams to add an export feature: drawing DFDs across queues, workers, storage, logs, backups, and partners, and specifying controls at every boundary.

### 6.2. Authentication, sessions, and authorization

| Topic | What developers must know | Practical exercise |
| --- | --- | --- |
| AuthN/IdP | Distinguish callers from permissions; validate issuer, audience, signature, expiry, and token type. | Reject wrong-audience or expired tokens. |
| Authorization | Roles never replace resource/tenant checks. | Test two teachers with identical roles on different classes. |
| Session management | Token lifetimes, revocation, refresh, cookie flags, and architectural CSRF defenses. | Design logout/revocation/threat responses. |
| Workload identity | Internal services also require narrow identities and permissions. | Review IAM across API/worker/KMS. |
| Privileged operations | MFA/JIT, step-up where warranted, audits, and separation of duties. | Design admin/break-glass paths. |

### 6.3. Input, output, and API security

- Schema and business-invariant validation; preventing **mass assignment**.
- Safe parameterized queries; never concatenate untrusted data into SQL.
- **Context-aware** output encoding to mitigate XSS; never apply one escape function across every sink.
- SSRF controls: never fetch arbitrary client-supplied URLs; restrict outbound targets and redirect behavior.
- File uploads: file types, size limits, storage locations, download permissions, and error paths.
- Pagination, rate limits, query complexity, and resource quotas to prevent abuse/DoS.
- Error handling: never leak stack traces, connection strings, tokens, or sensitive contents.

### 6.4. Data protection and privacy

- Classification, purpose, minimization, and retention.
- Encryption in transit/at rest and key responsibilities; never invent crypto algorithms.
- Data masking and redaction in APIs/logs/exports; never hide only in the UI.
- Pseudonymization does not automatically equal anonymization; naive email hashes can be guessed/linked.
- Data copied across queues, caches, analytics, reports, backups, and vendors needs handling rules.
- Cross-border data/remote support and applicable legal conditions must route to specialist review.

### 6.5. Cryptography, secrets, and credentials

- Differences among hashes, password hashing, MACs, encryption, signing, and tokenization.
- Using vetted libraries/SDKs and KMS/HSMs, managing key purpose and versions.
- Nonces/IVs, authenticated encryption, key rotation, JWT/JWKS, and TLS per design.
- Never hardcode API keys; keep secrets out of commits, logs, and tickets.
- Distinguish **rotating credentials** from **re-encrypting data**; understand compromise incident response.

### 6.6. Dependencies, CI/CD, and cloud-native

- SCA/dependency scanning, lockfiles, provenance, pinning/version policies, and tested updates.
- Container images, build isolation, CI secrets, artifact signing/provenance when required.
- IaC reviews, least-privilege IAM, Kubernetes RBAC/NetworkPolicy, secret injection, and runtime drift.
- Distinguish scanner signal detection from **proving controls** operate.
- Review release gates, exceptions, rollouts/rollbacks, and post-deploy verification.

### 6.7. Logging, observability, and incident readiness

Developers must know **what to log and what never to log**:

- Log actor/resource references, actions, decisions, correlation IDs, and timestamps per policy.
- Never log passwords, bearer tokens, private keys, raw proofing records, or grade tables merely for debugging.
- Inspect error paths, proxies, access logs, tracing/APM, dead-letter queues, and third-party sinks.
- Know how to emit investigable security events and protect event integrity.
- Know workflows for reporting leaked secrets, suspected unauthorized access, and preserving evidence.

## 7. A training program integrated with Secure SDLC

```mermaid
flowchart TD
    A["Risk + role + system inventory"]
    B["Competency baseline assessment"]
    C["Learning objectives and role paths"]
    D["Theory + sandbox labs + coaching"]
    E["Practical tests and rubric"]
    F{"Required competency demonstrated?"}
    G["Targeted remediation + reassessment"]
    H["Apply in design / PR / CI/CD"]
    I["Verify controls and real findings"]
    J["Update training from incidents, drift, changes"]
    A --> B --> C --> D --> E --> F
    F -->|No| G --> D
    F -->|Yes| H --> I --> J --> C
```

**Important note:** the learning loop and the security control verification loop do not wholly overlap. Someone may excel in labs yet lack chances to apply skills at work; a feature may run securely due to templates without proving the reviewer/author holds full competence. Retain **both evidence streams separately**, then cross-reference them to evaluate program impact.

### 7.1. Embedding into daily work

1. When building features, developers use security checklists and document security impact.
2. For high-risk changes, teams run threat modeling or design reviews.
3. Developers adopt **approved patterns** and vetted libraries.
4. PR reviewers check code, negative tests, configs, and relevant data flows.
5. CI enforces SAST/SCA/secrets/IaC and appropriate integration tests.
6. Releases include risk-based runtime verification, not CI alone.
7. Findings/incidents feed back as **training cases** and updated guidelines.

Training works best when learners have **short paths to application**, timely feedback, and reusable patterns/tooling turning knowledge into habit.

## 8. Lab 1 – Fixing BOLA in Java/Spring Boot

### 8.1. Scenario

API `GET /api/courses/{courseId}/grades` returns class grades. Two teachers both hold the `TEACHER` role, yet only the teacher assigned to the matching class and tenant is authorized to view them.

**Intentionally flawed** code example:

```java
@RestController
class GradeController {
    private final GradeService grades;

    GradeController(GradeService grades) {
        this.grades = grades;
    }

    @GetMapping("/api/courses/{courseId}/grades")
    @PreAuthorize("hasRole('TEACHER')")
    List<GradeView> list(@PathVariable long courseId) {
        return grades.listGrades(courseId);
    }
}
```

The defect is not a syntax bug in the annotation, but a **missing security requirement**: any user with the `TEACHER` role can probe another class's `courseId`. If the service/repository checks neither object nor tenant permissions, data leaks.

### 8.2. Learner tasks

1. Write a **threat statement** naming assets, actors, entry points, and trust boundaries.
2. Explain why hiding UI routes or carrying `TEACHER` in a JWT **does not solve** object-level authorization.
3. Design a policy using trusted identity and server-side teacher–class–tenant mappings.
4. Choose enforcement points and ensure alternate read paths cannot bypass them.
5. Write positive/negative tests with clear fixtures.
6. Verify denied calls return zero grades/PII and trigger zero side effects.
7. State limitations: application tests do not prove database IAM or network segmentation.

### 8.3. Improved design pattern

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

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
    public List<GradeView> listGrades(long courseId) {
        return repository.findGradeViewsByCourseId(courseId);
    }
}
```

The `courseAccess` bean is a **hypothetical application component**. It must check a trusted principal, active assignment relationship, tenant, action, and other business rules—never merely `authentication.isAuthenticated()`. `GradeView` should be a projection/DTO containing strictly permitted fields rather than serializing entities holding extra data.

**Teaching point to emphasize:** `@EnableMethodSecurity` must be active and calls must traverse the security proxy; self-invocation and alternate code paths can bypass annotations. Inspect actual runtime call sites rather than treating annotations as standalone proof.

### 8.4. Controlled integration tests

Suppose fixtures set up class 42 in tenant A with `teacher-a` assigned and `teacher-b` unassigned, plus class 99 in tenant B:

```java
@SpringBootTest
@AutoConfigureMockMvc
class GradeAuthorizationIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void assignedTeacherCanReadOwnCourse() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$").isArray());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void otherTeacherCannotReadGrades() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void otherTenantCannotBeRead() throws Exception {
        mockMvc.perform(get("/api/courses/99/grades"))
            .andExpect(status().isForbidden());
    }
}
```

This is a teaching test template, **not standalone runnable code**: it requires controllers, fixtures, repositories, Spring Security/Test dependencies, and static imports. Verify tests traverse real filters/policies with sound fixtures; a 403 could stem from misconfigured security rules without proving object-level policy works. For endpoints returning 404 under anti-enumeration policies, expected status codes differ, yet **zero data leakage** must still be asserted consistently.

### 8.5. Lab grading rubric

| Criterion | Suggested points | What reviewers look for |
| --- | ---: | --- |
| Identifying BOLA and tenant boundaries | 20 | Clearly states actors/resources/threats, not merely “missing role.” |
| Policy uses trusted sources | 25 | Checks principal–course–tenant, ignores client-supplied tenants. |
| Positive and negative tests | 25 | Controlled fixtures, same-role/wrong-course, wrong-tenant cases. |
| Protecting data/side effects | 15 | Denials leak no grades; minimal DTOs, clean logs. |
| Arguments/evidence and limits | 15 | Explains enforcement, build/test scope, and runtime verification needs. |

Points are **illustrative** and must be calibrated to learning objectives and competency tiers. Never award a pass if a learner alters tests to skip negative cases.

## 9. Lab 2 – Securing asynchronous export flows

### 9.1. System model

A learning platform lets teachers export grade CSVs. Traffic traverses API → queue → worker → object storage → download API.

```mermaid
flowchart LR
    T["Authenticated teacher"]
    A["Export API: object authorization"]
    Q[("Queue: opaque job reference")]
    W["Worker: revalidate job scope"]
    DB[("Grades DB")]
    S[("Private object storage")]
    D["Authorized download API"]
    L["Minimal audit / log sink"]
    T --> A --> Q --> W
    W --> DB
    W --> S
    T --> D --> S
    A -.-> L
    W -.-> L
    D -.-> L
```

**Learning problem:** after creating a job, a teacher loses access to the class; the worker still processes the old message and generates the file. Or a user alters `jobId` to download someone else's file. The core issue is **authorization across multiple trust boundaries**, unfixable by controller role checks alone.

### 9.2. Security requirements for the lab

| ID | Requirement | Test/evidence |
| --- | --- | --- |
| `TRN-JOB-01` | Job creation requests must verify export permission on the right course/tenant at request time. | Positive/negative tests verifying zero jobs on denial. |
| `TRN-JOB-02` | Job scope is server-created, holds trusted metadata, and avoids raw sensitive data if unnecessary. | Schema review, queue payload/serialization tests. |
| `TRN-JOB-03` | Worker validates eligibility at execution, including revoked permissions and message replay. | Revocation, replay, duplicate delivery tests. |
| `TRN-JOB-04` | Worker holds strictly scoped data read/object write rights without arbitrary egress. | IAM/network permission tests and runtime snapshots. |
| `TRN-JOB-05` | Downloads enforce file/export authorization, expiry, and revocation. | Cross-user downloads, expired URLs, direct storage denial tests. |
| `TRN-JOB-06` | Logs/traces/queue DLQs omit grades and bearer tokens outside policy. | Error-path log-to-sink checks and data handling reviews. |
| `TRN-JOB-07` | Retries, timeouts, and partial failures leave no duplicate/orphaned objects past retention. | Idempotency/reconciliation/cleanup tests. |

### 9.3. Escalating difficulty levels

**Level 1:** pinpoint trust boundaries and abusable flows. **Level 2:** design the job model, expiry, identity bindings, and access checks. **Level 3:** write tests for revoked access, tampered job IDs, retries, storage errors, and cleanup. **Level 4:** peer-review another group's design, spotting missing runtime IAM, vendor/log gaps, or unverified assumptions.

One option stores an **immutable server-defined scope** in the job record, passes only an opaque reference in messages, uses optimistic concurrency/idempotency, and re-validates permissions near execution/download time. Exact choices depend on obligations and threat models; never assume a single pattern resolves every race condition.

### 9.4. Key lessons for learners

- Queues do not make payloads inherently trustworthy; messages can be stale, replayed, or injected via secondary paths.
- Backend/worker identities need far fewer privileges than database administrators.
- Private buckets can still leak if download endpoints fail to check scope.
- Short-lived presigned URLs curb exposure, yet do not replace timely authorization checks.
- Audits must aid investigation without creating secondary learner data leaks.
- Security controls require **enforcement points, tests, evidence, and owners**.

## 10. Lab 3 – Secrets, logs, and dependency risk

### 10.1. Scenario

In a pull request, a developer:

1. Places an email service API key into `application.yml` and commits it.
2. Logs full request headers to debug auth failures, capturing bearer tokens.
3. Adds an unreviewed dependency and disables CI alerts because scan output was “too noisy.”
4. Enables debug logging in production to reproduce an issue without an expiration timer.

### 10.2. What learners must do

- Identify **secret exposure** and trigger appropriate response/rotation workflows; deleting lines in Git does not erase secrets from history or copies.
- Propose platform-native **secret managers/workload identities** and narrow API key scopes.
- Design structured logging/allowlists keeping only diagnostic fields while excluding raw headers and payloads.
- Inspect error paths, APM/tracing, log collectors, and retention rather than one unit test.
- Review dependencies by origin, version, provenance, usage, flaws, and mitigations; distinguish real findings from justified false positives.
- Never treat “turned off scanner” as remediation; log exceptions with owner, scope, due date, and residual risk if policy allows.

**Never use real API keys or touch production in labs.** Use dummy tokens, demo accounts, and synthetic sandbox repos to practice detection and fixes.

## 11. Training via secure code review and threat modeling

### 11.1. Peer review as a learning environment

Pull requests provide practical exercises in spotting:

- New trust boundaries and API responses returning excess fields.
- Broken object-level authorization and mixing tenant/client-supplied IDs.
- Inputs entering SQL, templates, file paths, or outbound URLs.
- Permission checks decoupled from side effects or missing worker rechecks.
- Logging, secrets, error paths, and retries.
- Missing negative tests, unrepresentative fixtures, or ignored scan failures.

Reviewers should explain **the attack path and right criteria**, not write “missing security.” Example: “Any teacher sharing the role can swap `courseId`; verify assignments against a trusted store and add a denial test for same role, different class.”

### 11.2. Mini threat-modeling workshops

Each team receives a DFD and performs:

1. Select assets (grades, tokens, certificate keys, user data).
2. List actors and entry points.
3. Mark trust boundaries.
4. Enumerate abuse cases via STRIDE or attacker questions.
5. Rank by risk without faking numerical precision.
6. Propose controls, locations, owners, and tests.
7. Write a short ADR capturing trade-offs.
8. Present unresolved assumptions and residual risks.

Evaluate **argument quality**, not threat count. Ten duplicate threats lacking mitigations add less value than three concrete threats paired with right controls and tests.

## 12. Learning evaluation: from attendance to practical competence

### 12.1. Four distinct evaluation layers

| Evaluation layer | Question | Evidence | Limitations |
| --- | --- | --- | --- |
| **Participation/engagement** | Did the developer attend and finish modules? | Attendance, LMS activity, completion records. | Proves neither comprehension nor application. |
| **Learning/competency** | Can they explain, fix, and test a flaw? | Open-ended quizzes, labs, rubrics, code/test artifacts. | Sandbox skill does not guarantee production behavior. |
| **Transfer to practice** | Is it applied in real designs/PRs/reviews? | PR reviews, tests, mentor observations, design decisions. | Behavior can be shaped by templates/tooling and task difficulty. |
| **Security outcome** | Are targeted bug classes prevented or caught earlier? | Findings by category, escape rates, incident root causes, verified controls. | Outcomes cannot be attributed solely to training; many factors interact. |

No single metric replaces all four layers. **100% completion does not mean 100% security assurance PASS.**

### 12.2. Testing genuine understanding over “memorizing answers”

Good assessments include:

- **Unseen** scenarios rather than merely swapping IDs from lecture examples.
- Positive/negative cases with **controlled fixtures**.
- A decoy failure (a test returning 403 due to CSRF/missing route) requiring learners to distinguish it from real authorization.
- An unmentioned secondary path (worker, logs, export, storage).
- Requiring explanations of *why* the fix holds in scope and its verification limits.
- Rubrics and feedback pinpointing missing skills.

For high-risk competencies, schedule **periodic reassessment or re-evaluation after stack/threat shifts**. Never equate last year's certificate with readiness to deploy a new KMS today.

### 12.3. When a learner does not pass

Remediation should build capability:

1. Pinpoint unmet criteria and causes (misunderstood trust boundaries, weak tests, wrong policies, etc.).
2. Assign targeted remedial labs/coaching addressing the exact gap.
3. Administer an equivalent unseen assessment rather than repeating identical answers.
4. For high-risk tasks, apply **peer pairing, supplemental reviewers, or supervised scope** until competent.
5. Retain records/decisions per policy while protecting personal evaluation privacy.

Never use lab failures to excuse production findings; **security incidents and skill gaps follow separate accountability tracks while linking for continuous learning**.

## 13. Designing safe lab environments

Labs must never introduce risk to the organization or real learner data.

### 13.1. Mandatory principles

- Use **synthetic datasets**, dummy accounts, test domains/endpoints, and fake secrets.
- Isolate sandboxes from production; restrict network egress and cloud privileges.
- Never supply production credentials or dumps of real personal data for code-review practice.
- Intentionally vulnerable exercises must stay within controlled environments, never shipping in production templates.
- Enforce resource limits, environment expirations, cost caps, and cleanup.
- Inspect lab logs/records since they may still capture learner account details.
- Provide clear reporting instructions if learners ever spot real secrets, open configs, or sensitive data in training materials.

### 13.2. Minimum infrastructure

A Spring Boot sandbox can bundle an API, test DB, a synthetic two-tenant/two-course dataset, MockMvc integration tests, and an automated output checker. For worker labs, add a local/containerized queue with network isolation; for IAM/cloud, use **policy fixtures** rather than live privileged accounts.

### 13.3. Preventing “gaming the test”

Learners might turn negative tests green by **blocking all requests**, rigging fixtures so permissions always fail, deleting tests, or mocking security services to return expected values. Rubrics must mandate **positive controls**, side-effect assertions, and implementation reviews rather than counting green test-runner lines.

## 14. Program organization, roles, and responsibilities

| Role | Responsibility in developer training | Evidence |
| --- | --- | --- |
| **Engineering leadership** | Allocates time, sets learning priorities, ties competence to role risks. | Training policy, resource allocation, review cadence. |
| **Security enablement/AppSec** | Builds content, labs, rubrics, updates threat patterns, coaches. | Curriculum revisions, lab designs, facilitator feedback. |
| **Service/technical lead** | Identifies stack/feature skill needs; creates application opportunities. | Role mappings, design/PR reviews, action tracking. |
| **Security champion** | Supports teams, bridges best practices and findings. | Mentorship, office hours, review contributions. |
| **Developer/QA/Platform learner** | Learns, practices, absorbs feedback, applies, and raises issues. | Assessments, code/test evidence, learning goals. |
| **Risk/Data/Privacy owners** | Define domain risks/objectives and vet domain materials. | Risk decisions, topic reviews, privacy conditions. |
| **Assurance reviewer** | Evaluates scope, training data, reliability of competence evidence, and links to controls. | Claim/argument/evidence, findings, review records. |

Security champions **do not replace** engineering owner accountability or security governance. Developers need not master every specialty, yet must know **their competency boundaries and when to escalate**.

### 14.1. Periodic planning cycle

1. Identify skill gaps from risks, findings, release roadmaps, and assessments.
2. Select concrete objectives, audiences, depth tiers, materials, and labs.
3. Confirm owners, resources, schedules, and completion rules.
4. Deliver with mentors/reviewers in safe environments.
5. Assess hands-on work, give feedback, coach, and reassess.
6. Observe real-world transfer in PRs, design reviews, and controls.
7. Refresh materials based on incidents, new vulnerabilities, tech shifts, and feedback.

Never build a program trapped in an LMS with zero connection to backlogs, PRs, releases, or security standards.

## 15. Claim – Argument – Evidence for developer capability

### 15.1. Verifiable claims

**Claim A – competence:** “Backend developers assigned to grade APIs in service S at time T were assessed as competent in object-level authorization, tenant isolation, and negative testing against the approved rubric, or operate under documented compensating review supervision.”

**Argument A:**

1. Role/service inventories establish the **population** of developers touching this high-risk API, including onboarding staff and contractors in scope.
2. Training needs analysis maps required skills from threat models, design reviews, and findings.
3. Curricula and labs define aligned learning objectives and practical criteria.
4. Assessments test spotting and fixing BOLA in unseen scenarios rather than rote answers.
5. Reviewers/mentors grade against rubrics, inspect code/tests, and log gaps and remediation plans.
6. Records bind to person/role/timestamp/version rather than inferring from attendance.

**Evidence A:** role rosters, learning objectives, lab revisions, grading rubrics, completed test artifacts, reviewer feedback, remediation/reassessment decisions, and timestamps.

### 15.2. Claim on translating skills into controls

**Claim B – secure practice:** “Selected changes in service S enforce server-side course/tenant permissions and include negative tests checking out-of-scope resource access; related findings were fixed and retested within the defined build/runtime scope.”

**Argument B:**

1. Security requirements and design reviews pinpoint authorization enforcement locations.
2. PR/code reviews verify implementation matches requirements.
3. Integration tests run through real Spring Security with positive/negative fixtures and side-effect assertions.
4. Pipeline/release evidence binds to builds and environments.
5. Findings hold remediation owners, retests, and reviewer closures.

**Evidence B:** design reviews/PRs, CI runs, build IDs, test fixtures, deployed versions, runtime configs where needed, and finding closure records.

**Never infer Claim B directly from Claim A.** Acing a lab does not prove production features are safe. Conversely, clean production code achieved via framework defaults or heavy peer review does not prove every developer mastered the skill.

### 15.3. Argument – evidence – limitations matrix

| What to prove | Evidence | Limitations to state |
| --- | --- | --- |
| Target team population trained | Developer/service ownership, joiner/mover logs, contractor rosters. | Temporary staff or cross-team contributors might be missed. |
| Objectives match risks | Threat models, findings taxonomy, skill matrices, approved curricula. | Threats and stacks evolve over time. |
| Learners understand and execute | Unseen labs, code/test artifacts, rubrics, and independent reviews. | Labs differ from production; untested patterns may remain. |
| Skills applied on the job | PR comments, design decisions, added tests, mentoring observations. | Outcomes cannot be attributed solely to training. |
| Controls are effective | Negative/positive tests, runtime IAM/configs, failure-path verification. | Covers only the inspected builds, environments, and samples. |
| Gaps are addressed | Action owners, coaching, retests, exception/risk records. | Scheduling remedial training does not equal achieving competence. |

### 15.4. Sample training/assurance record

```yaml
program_id: "SECDEV-TRAINING-EXAMPLE"
service: "SECURITY_SECURITY_ASSURANCE"
target_scope:
  system: "learning-platform"
  role: "backend-java-developer"
  responsibilities: ["grade-api", "grade-export-worker"]
  personnel_population_ref: "<verified-owner-roster>"
  assessment_window: "<approved-evaluation-window>"
risk_basis:
  threat_model_ref: "<applicable-threat-model>"
  findings_ref: "<verified-findings-taxonomy>"
competencies:
  - id: "AUTHZ-OBJECT-TENANT"
    target_level: "L3"
    learning_objective: "Enforce trusted course/tenant authorization"
    lab_ref: "<reviewed-lab-version>"
    rubric_ref: "<approved-rubric>"
  - id: "ASYNC-JOB-SECURITY"
    target_level: "L2"
    learning_objective: "Explain and test worker/job trust boundaries"
    lab_ref: "<reviewed-async-lab>"
    rubric_ref: "<approved-rubric>"
evidence:
  attendance_ref: "<LMS-artifact>"
  practical_assessment_ref: "<actual-code-test-artifact>"
  reviewer_feedback_ref: "<actual-feedback>"
  secure_pr_application_ref: "<actual-reviewed-PR>"
results:
  competence_status: "INSUFFICIENT_EVIDENCE"
  implementation_status: "NOT_ASSESSED"
  outstanding_gaps: ["<unverified-training-or-control-gap>"]
governance:
  program_owner_role: "appsec-enablement-owner"
  engineering_owner_role: "learning-backend-lead"
  assurance_reviewer_role: "independent-reviewer"
reassess_on:
  - "New framework or data classification"
  - "Repeated BOLA or export access findings"
  - "Role change, significant architecture change or incident"
```

This template is **neither a competency certificate nor proof that live controls work**. Never mark PASS on attendance alone or without inspecting artifacts; protect learner privacy on assessment records per policies and applicable obligations.

### 15.5. Assurance states

| Status | When used | Action |
| --- | --- | --- |
| **PASS within scope** | Appropriate evidence proves competencies/controls meet criteria in scope. | Record versions, timestamps, reviewers, and reassessment triggers. |
| **FAIL** | Lab fails rubric, or tests confirm a control flaw in scope. | Coaching/remediation; if production control, follow finding/incident process. |
| **INSUFFICIENT_EVIDENCE** | Missing rosters, practical assessments, scoped tests, or reliable artifacts. | Gather missing evidence; never auto-PASS. |
| **EXCEPTION/RISK_ACCEPTED** | Authorized deviation with scope, expiry, and compensating controls. | Monitor risk and expiry; never claim skill/control passed. |

**Never merge individual competency statuses with security control statuses.** The two scopes can differ in owners, verification methods, and impact.

## 16. Metrics and continuous improvement

### 16.1. Non-misleading KPIs/KRIs

| Metric | Question answered | Interpretation warnings |
| --- | --- | --- |
| % high-risk population assessed on right skills | How real is training coverage? | Denominator cannot be just enrolled LMS users. |
| % passing competency labs (not quizzes alone) | Can developers execute specific skills? | Repeated lab answers inflate pass rates. |
| Time from skill gap detection to passing reassessment | How fast do we close gaps? | “Enrolled in retake” is not passing. |
| % high-risk PRs with relevant negative tests | Is training transferring to delivery? | Having tests does not prove test quality. |
| Recurring BOLA/secret/logging findings | Are bug patterns dropping or shifting? | Fewer findings could reflect weaker tests. |
| % findings caught at design/code review vs production | Is early detection improving? | Account for coverage and change volume. |
| % change triggers matched with training updates/clinics | Does content keep pace with risk/stack? | Updating slides without assessments falls short. |
| % high-risk developers receiving real PR/design coaching | Is transfer to practice supported? | Session counts do not measure quality. |
| Overdue exceptions caused by missing key skills | Where does lingering risk sit? | Skill gaps never waive mandatory controls. |

### 16.2. Confounding factors when measuring effectiveness

If findings drop after training, that could signal genuine improvement—or **fewer new features, reduced testing, tool swaps, team turnover, or standardized code templates**. Analyze by flaw class, exposure, change scale, test coverage, and severity rather than crediting a single course for everything.

Better evaluations compare **cohorts or matched task types**, respect learner privacy, and avoid punitive metrics that pressure developers to hide bugs.

### 16.3. Triggers for updating training content

- New findings/incidents involving BOLA, tokens, KMS, workers, PII, supply chains, or cloud misconfigurations.
- Changes to Spring Boot/Spring Security, build tooling, IdP, KMS, CNI, or CI/CD policies.
- New sensitive data classes, privacy/retention rules, or vendors.
- Assessment results showing common mistakes across multiple people.
- Recurring code-review comments or overdue exceptions.
- New architectures: multi-tenancy, event-driven flows, AI features, cross-border integrations.

Materials need **owners, versions, review dates, and triggers**—never a static slide deck untouched for years.

## 17. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| “Everyone watched the video, so they know secure coding.” | Fails to prove practical skill. | Rubric-graded labs and assessments. |
| “One generic course fits every developer.” | Backend, platform, mobile, and data engineers miss role skills. | Role-risk competency paths. |
| “Developers only need to memorize OWASP Top 10.” | Does not teach authz, data flows, or race checks. | Abuse-case labs, design reviews, code/tests. |
| “Green tests mean the learner fixed the flaw.” | Easily gamed via mocks, dropped negative cases, or deny-all. | Positive controls, fixture/side-effect checks, code reviews. |
| “Only the security team worries about threats.” | Flaws caught late after design/code harden. | Train developers in threat thinking and review triggers. |
| “API role checks suffice.” | BOLA/cross-tenant exposure. | Server-side object/tenant authorization and negative tests. |
| “Internal queues need no policy checks.” | Workers run stale, replayed, or scope-tampered jobs. | Async security labs and worker-side validation. |
| “Deleting the commit fixes a secret leaked in Git.” | Copies and tokens remain valid. | Incident handling, revoke/rotate, scope investigation. |
| “Green scans mean zero vulnerabilities.” | Misses business logic, design flaws, misconfigurations. | Pair design reviews, tests, and runtime verification. |
| “Training needs real production data for realism.” | Proliferates sensitive data into sandboxes. | Synthetic fixtures and isolation. |
| “100% completion proves controls work.” | Conflates attendance with operating effectiveness. | Separate competence evidence from control evidence. |
| “Train once at onboarding only.” | Knowledge ages as frameworks, risks, and teams evolve. | Continuous learning and reassessment triggers. |
| “Counting findings suffices to evaluate training.” | Teams may hide bugs or cut test coverage. | Measure detection quality, exposure, and skill rubrics. |
| “Certified staff can self-approve any exception.” | Privilege conflicts and invalid authority. | Separate reviewers/risk authority and audit. |
| “Lab evidence transfers directly to production.” | Runtime IAM, logging, API paths, or configs differ. | Bind claims to builds/envs, runtime evidence, and limits. |

## 18. Case exercise: building a training program for a Spring Boot team

**Context:** a learning platform team includes Java/Spring Boot backend, QA, frontend, DevOps, and a part-time security champion. Over the past three months:

1. A grades API checked only `hasRole('TEACHER')`, letting one teacher view another class.
2. The export worker used a service account with read permissions across the whole database; queue messages carried raw emails and grades.
3. Exception handler logs captured bearer tokens and PII, shipping them to an observability vendor.
4. The team used an old dependency in a PDF module, with unclear ownership for scanner findings.
5. CI ran SAST/SCA, yet failures could be bypassed via a developer-editable config flag.
6. Zero negative tests existed for cross-tenant access; existing tests checked only happy paths.
7. 100% of staff watched a two-hour awareness course; the dashboard shows `TRAINING_COMPLETE`.
8. Management wants **evidence** that the team is capable of building certificate issuance and opening a verification API to partners next release.

### 18.1. Tasks

1. Define the **target training population** by role/service/feature, including contractors or anyone able to edit pipelines.
2. Build a **training needs analysis** from findings, threat models, asset/data classifications, and the roadmap.
3. Propose competency targets for backend, QA, platform, frontend, tech lead, and security champion; justify priorities.
4. Design a progression from foundation → role-specific → advanced → on-the-job coaching; write **verifiable learning objectives**.
5. Build a Spring Boot lab where learners find and fix BOLA; require positive/negative tests and explain how to block deny-all workarounds.
6. Design a queue/worker and storage lab covering revoked access post-enqueue, job replay, wrong-owner downloads, and logging flaws.
7. Propose a secret-exposure and dependency-review lab. When a real committed token is spotted, which escalation track applies?
8. Distinguish **training assessments** from **CI security tests**, **security design reviews**, **runtime verification**, and **incident findings**.
9. Write **two Claim – Argument – Evidence cases**: developer practical competence and release control effectiveness across the API/worker.
10. Propose metrics covering participation, skill, transfer-to-practice, and security outcomes; note confounding factors.
11. Design coaching/reassessment when a developer fails object-authorization skills yet works on a high-risk feature.
12. Define mandatory program update triggers upon cloud migrations, token architecture shifts, onboarding verification partners, or new incidents.

### 18.2. Self-check guidance

- `TRAINING_COMPLETE` proves only a learning activity was recorded, not that developers can fix BOLA or secure exports.
- The BOLA exercise must check **course/tenant permissions**, not roles alone, and test same-role/wrong-resource cases.
- The worker is a trust boundary; API-side checks at enqueue do not guarantee job validity at runtime.
- Secrets/PII in logs require risk/incident response; training never replaces containment and remediation.
- Scanners miss business logic; CI bypasses require risk-governed controls/approvals rather than developer toggles.
- Competency claims require **rosters, labs, rubrics, reviewers, code/test artifacts**; production effectiveness claims require **builds, tests, and runtime IAM/storage/log evidence**.
- `INSUFFICIENT_EVIDENCE` fits when practical assessments or runtime checks are missing, even at 100% attendance.
- Improvement plans need owners, deadlines, coaching, real PR reviews, and post-change reassessment mechanisms.

## Summary

**Developer training** is a deliberate investment in builders' capabilities to **identify threats, select designs, code, test, challenge assumptions, and evidence security controls**. Effective programs start from **roles and risks**, execute through **measurable learning objectives, safe labs, coaching, practical assessments, and Secure SDLC integration**—never stopping at course completion lists.

In **security assurance**, link **risks and accountabilities → required skills → training and competence evidence → design/code/test practices → runtime verification → findings and continuous improvement**. Training evidence helps establish human capability within an assessed scope, yet never replaces proof that the running system satisfies security objectives. When data is insufficient, explicitly document limitations and needed actions rather than auto-marking pass.
