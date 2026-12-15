# Security design review

## Learning objectives

After this lesson, you can:

- Explain a **security design review**, its purpose, inputs, outputs, and place in the Secure Software Development Lifecycle (Secure SDLC).
- Distinguish design review from **code review, threat modeling, periodic architecture review, vulnerability scanning, penetration testing**, and auditing; understand how these activities complement one another.
- Identify **assets, actors, entry points, data flows, trust boundaries, security assumptions**, and abuse scenarios before a design is implemented.
- Translate security objectives and risks into **security requirements, control statements, design decisions**, and measurable **verification criteria**.
- Conduct risk-based reviews covering APIs, authentication/authorization, tenant isolation, personal data, cryptography, asynchronous jobs, integrations, cloud/network, CI/CD, logging, and incident readiness.
- Organize reviews with clear owners, reviewers, decisions, findings, release conditions, exceptions, and re-verification workflows.
- Illustrate a **Java/Spring Boot** scenario and build a **Claim – Argument – Evidence** case proving a design was evaluated within a defined scope without mistaking design documentation for operating effectiveness.

## 1. What is a security design review?

A **security design review** is the process of examining a proposed design or technical change **before or during implementation** to uncover decisions that could introduce vulnerabilities, violate requirements, or leave the system unable to demonstrate its intended level of protection. A review must determine **why a design is secure or not yet secure**, which assumptions require verification, and **how controls will be tested once implemented**.

For example, a learning platform team proposes a grade-export API: a teacher calls an endpoint, the system creates a job, a worker generates a CSV, stores it in object storage, and returns a download URL. Before a single line of code is written, a security design review must ask:

- **Which classes**, within **which tenant/school**, and at **what point in time** is the teacher permitted to export?
- Could a request alter `courseId` or `exportId` to obtain another class's grade report?
- Who enforces authorization **at job creation, during worker execution, and at file download**?
- Which personal data does the CSV contain, are all those columns necessary, and what classification applies?
- How broad are the worker's permissions to read data and write storage?
- Can the download URL be shared; is access revoked when a user loses their assignment?
- Do logs, queue payloads, caches, backups, and expired files create uncontrolled data copies?
- If a job retries or the policy service becomes unavailable, what is the fail-safe behavior?

These are **design questions**: if discovered late during penetration testing, fixing them can require altering API contracts, storage models, authorization flows, and multiple downstream services.

Within the **Secure development** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the ultimate aim is not “we held a review meeting,” but building the chain:

```text
Business/security objectives + risk context
  → Design artifacts + data flows + trust boundaries
  → Threat/abuse cases + security assumptions
  → Review findings + control decisions
  → Security requirements + tests + evidence plan
  → Implementation + operating verification
  → Remediation / risk decision + continuous review
```

**An approved design does not mean the controls are working in production.** Design review establishes justification and criteria; testing, configuration, and operations provide evidence of implementation and operating effectiveness.

### 1.1. Key benefits

| Value | What improves | Example |
| --- | --- | --- |
| **Early flaw detection** | Reduces post-release redesigns. | Catching an endpoint that checks only role and lacks object-level authorization. |
| **Clarifying trust boundaries** | Avoids assuming internal networks or queues are safe. | A worker consuming jobs from a broker must still validate data scope. |
| **Binding controls to threats** | Avoids generic safeguard lists that miss actual attack paths. | Adding server-side scope checks to mitigate IDOR/BOLA. |
| **Minimizing data and privilege** | Limits blast radius if a service is compromised. | Export worker only needs read access for the class and write access to a specific prefix. |
| **Deriving tests from requirements** | Creates tests targeting what must actually be proven. | Testing that teacher of class A cannot export class B and creates no job. |
| **Decision traceability** | Tracks why options were approved and who is accountable. | ADR, findings, risk owner, approvals, and expirations. |
| **Supporting assurance** | Produces auditable scope, rationale, and evidence. | Review record linked to DFD, test runs, and runtime IAM snapshots. |

## 2. Distinguishing from other verification activities

| Activity | Focus | When typically performed | What it cannot replace |
| --- | --- | --- | --- |
| **Security design review** | Decisions, trust boundaries, data flows, requirements, and planned controls. | Before implementation or before significant changes. | Does not by itself prove code/configuration works. |
| **Threat modeling** | Threat actors, attack paths, abuse cases, and mitigations. | During design and on significant changes. | Does not fully decide implementation, ownership, and release evidence. |
| **Code review / secure coding review** | Implementation details, logic, and API/library usage. | In pull requests, refactors, or code audits. | Does not cover all architectural or environmental flaws. |
| **SAST / dependency / IaC scans** | Error patterns and deviations in code, dependencies, or config. | In CI, periodically, and on changes. | Does not fully understand business rules or data intent. |
| **DAST / penetration testing** | Runtime behavior and testable exploitation paths. | Once runnable, pre-release, or risk-triggered. | Cannot guarantee every design path was considered. |
| **Periodic architecture review** | Overall architectural fitness over time. | On a cadence or trigger. | Does not always inspect a single feature under design in depth. |
| **Compliance/audit review** | Checking obligations/controls within a defined scope. | Per assurance plan or applicable obligations. | Does not by itself make a design secure. |

**Threat modeling and security design reviews should reinforce each other.** A threat model may surface the risk of job *replay*; the design review must lock down anti-replay controls, enforcement placement, trade-offs, and acceptance tests. A review can leverage STRIDE, misuse cases, or attack trees without turning every minor review into a full-system threat modeling workshop.

## 3. When is a security design review needed?

### 3.1. Review by risk, not a board for every commit

Common triggers worth watching:

- **New assets/flows:** sensitive data, file uploads, export functionality, partner storage or sharing.
- **New trust boundaries:** internet-facing APIs, webhooks, message brokers, public cloud endpoints, remote support, cross-tenant communication.
- **New identity/privileges:** changing IdP, token claims, service accounts, roles, MFA, delegated administration, break-glass.
- **Cryptography and secrets:** algorithm selection, encryption/signing implementation, KMS changes, key usage or rotation policies.
- **Architectural changes:** splitting microservices, adding queues/workers, caches, clusters, network paths, or databases.
- **Third-party decisions:** analytics SDKs, vendor processors, webhook receivers, highly privileged libraries.
- **Scale and exposure changes:** bulk operations, exposing endpoints publicly, or onboarding multi-tenant data.
- **Risk feedback:** incidents, penetration findings, shifting threats, updated obligations, or suspected invalidation of prior assumptions.

A pure text UI tweak that leaves data, permissions, and trust boundaries untouched may only need lightweight review and standard tests. An endpoint downloading full grade transcripts requires deep review. **Depth must be driven by risk and scope**, not line count alone.

### 3.2. Review-tier routing criteria

| Example tier | Indicators | Review approach |
| --- | --- | --- |
| **Light** | No new trust boundary/privilege/data category; follows approved patterns. | Self-check + peer review with checklist and minimal evidence. |
| **Medium** | Changes API, permission model, integration, or moderate-risk data. | Service owner + security champion/architect review and test plan. |
| **High** | PII/grade bulk export, multi-tenant, signing keys, public endpoints, cross-border/vendor, admin flows. | Cross-functional review, focused threat modeling, risk/privacy input as needed, explicit release conditions. |
| **Emergency** | Critical hotfix resolving an active incident. | Expedited review per runbook, valid owner approval, risk tracking, and retrospective review; never waive mandatory requirements. |

These are **illustrative tiers**. There is no universal rule requiring every team to have exactly three tiers or a fixed number of review days.

### 3.3. Reviews at SDLC checkpoints

```mermaid
flowchart LR
    A["Product requirement / risk trigger"]
    B["Architecture + data flow draft"]
    C["Threat & security design review"]
    D{"Critical design gaps resolved?"}
    E["Revise design / control decisions"]
    F["Implement + code review"]
    G["SAST / tests / integration / IaC"]
    H["Deploy + runtime verification"]
    I["Monitor changes and findings"]
    A --> B --> C --> D
    D -->|No| E --> C
    D -->|Yes, with recorded conditions| F --> G --> H --> I
    I -->|Material change or new threat| C
```

**Key point:** reviews should occur early enough that multiple design options remain open. If an authorization requirement is discovered only after entities are serialized across every endpoint, remediation becomes far more expensive.

## 4. Inputs to a design review

A useful review needs a **design model detailed enough to ask the right questions**, not necessarily lengthy prose.

### 4.1. Minimum input set

| Input | What to record | Why |
| --- | --- | --- |
| **Business use case** | Actors, purpose, actions, success/failure conditions. | Defines authorization and scope. |
| **Asset/data inventory** | Data, classification, owner, retention, and systems holding copies. | Determines impact of disclosure/tampering/loss. |
| **Architecture diagram** | Services, deployment, network zones, dependencies. | Reveals entry points and trust boundaries. |
| **Data Flow Diagram (DFD)** | Read/write paths, queues, exports, logs, storage, and recipients. | Spots where data crosses boundaries. |
| **API/contract/schema** | Routes, payloads, identifiers, error responses, event schemas. | Reviews BOLA, mass assignment, data leakage, injection. |
| **Identity/access model** | Principals, roles, object relationships, service identities, target permissions. | Distinguishes RBAC from resource authorization. |
| **Design alternatives/ADR** | Options, trade-offs, assumptions, and consequences. | Evaluates alternatives and residual risk. |
| **Threat/risk inputs** | Threat scenarios, past findings, attack surface, requirements. | Focuses the review by risk. |
| **Deployment/operations plan** | Cloud, IAM, network, secrets, monitoring, backups, DR. | Prevents designs that only look valid on app diagrams. |
| **Verification plan** | Expected unit/integration/security tests and runtime evidence. | Establishes what conclusions can be proven after release. |

### 4.2. Scope, versioning, and assumptions

The review record must specify the **feature/change ID, target environment, release or architecture revision, owner, and explicit out-of-scope items**. Never use an outdated monolith DFD to approve a new microservice feature that introduces queues, storage, and vendors.

Assumptions must be explicit and verified by an owner: “queue messages are only emitted by the API,” “grades never appear in logs,” “object storage is private by default,” “workers cannot call external URLs.” None of these **automatically hold true** simply because the diagram author assumes so.

## 5. How to analyze a design: actors, assets, trust boundaries

### 5.1. Assets and security objectives

In a learning system, key assets include:

- Account identities, sessions/tokens, teacher–class permissions, and tenant relationships.
- Grades, progress, personal data, certificates, and identity-proofing records.
- Signing keys, secrets, KMS permissions, and workload identities.
- CSV/PDF files, download permissions, object storage, and backups.
- Audit trails, system configurations, control policies, and recoverability.

Evaluate each asset for **confidentiality, integrity, availability**, and where applicable **privacy, authenticity, accountability, non-repudiation**. Do not reduce all security objectives to a single question like “is the data encrypted?”

### 5.2. Actors and trust levels

Actors can be learners, teachers, support staff, operators, service accounts, vendor processors, or attackers. **Never assume an actor is trustworthy simply because they authenticated or reside inside a VPC.** Roles state general eligibility; permissions on a specific object must be verified via business relationships, tenant, and state.

### 5.3. Trust boundaries

A *trust boundary* is where data or decisions cross from one domain of assumptions/accountability to another: browser → API, API → worker via queue, worker → storage, system → SaaS, workload → KMS, admin → control plane.

Whenever crossing a boundary, ask:

1. Who can send data? Is the source identity authenticated and properly bound?
2. Which inputs are controlled by untrusted parties? Are validation and bounds enforced?
3. Where is authorization enforced, and against which policy source?
4. Can replay, reordering, timeouts, retries, duplicates, or concurrency occur?
5. What data moves across, in what form, and could it be stored or logged?
6. If the boundary control fails, are default deny, timeout policies, and alerts in place?
7. What secondary paths bypass the primary control (batch, admin, debug, backup, direct storage)?

### 5.4. Threat discovery methods

**STRIDE** can serve as a question prompt: spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege. For privacy risks, add questions on **linkability, data minimization, unwanted disclosure, and individual rights**. Do not force every issue into a rigid taxonomy; the goal is identifying **abusable paths and risk-reduction conditions**.

Examples:

| Threat scenario | Relevant boundary | Required control |
| --- | --- | --- |
| Teacher modifies `courseId` to fetch another class's grades. | Browser → API → database. | Object-level authorization, tenant boundary, negative tests. |
| Export job's `datasetId`/`tenantId` tampered in queue. | API → broker → worker. | Trusted job metadata, queue permissions, worker-side reauthorization/validation. |
| CSV download URL shared externally. | API → object storage → browser. | Private objects, download authorization, short-lived/scoped access and expiry. |
| Support/debug logger records full grades. | API/worker → log sink. | Data minimization, log allowlist/redaction, error-path tests. |
| Compromised worker calls out-of-policy endpoints. | Workload → network egress. | Least-privilege IAM, egress policy, monitoring, and outbound allowlist. |
| Worker KMS credential allows signing any certificate type. | Worker → KMS. | Key-purpose scope, service identity, audit, and separation of duties. |

## 6. From threats to verifiable security requirements

A statement like “the API must be secure” is untestable. A solid control statement specifies **who, which resource, under what conditions, expected behavior, and verification method**.

### 6.1. Requirement template

```text
CONTROL-ID:
Risk / asset:
Actors and action:
Entry point / trust boundary:
Trusted policy source:
Expected allow behavior:
Expected deny / failure behavior:
Test population and evidence:
Owner / review trigger:
```

### 6.2. Illustrative requirements for grade export

| ID | Requirement | Verification |
| --- | --- | --- |
| `DES-AUTH-01` | Only a teacher assigned to the class, within the right tenant, with export permission may request a class grade export. | Positive/negative tests per class/tenant; deny must create no job. |
| `DES-JOB-02` | Worker processes only jobs with valid source, dataset, scope, version, and permissions; re-checks necessary conditions at execution time. | Tampered/replayed/expired job tests; revoked permission while queued. |
| `DES-DATA-03` | CSV includes only purpose-approved fields; carries classification, owner, and retention. | Schema/field tests, object metadata, data mapping review. |
| `DES-STOR-04` | Export files are private; download path enforces recipient authorization and expiry/revocation. | Direct storage denial, cross-user download, expired/revoked tests. |
| `DES-LOG-05` | Events/logs contain no grade data or out-of-policy secrets. | Error-path and log-to-sink tests, structured event review. |
| `DES-IAM-06` | Export worker holds only necessary workload/network/queue/storage/KMS permissions. | Effective IAM/network review, negative permission tests. |
| `DES-RES-07` | Retries and partial failures do not leave extra/duplicate files or retain data indefinitely. | Idempotency, timeout, cleanup, DLQ, and recovery tests. |
| `DES-AUD-08` | Export requests, generation, and downloads produce an investigation-ready audit trail without copying raw PII. | Event consistency, timestamp, actor/resource/outcome, and log access tests. |

These IDs are **internal illustrative examples**, not clauses from an external standard. They connect **threat → control → test → evidence**. A test may only be marked passed when executed against a build/config within a provable scope.

## 7. Step-by-step design review process

### Step 1 – Intake change and classify risk

The service owner submits purpose, scope, data, exposure, integrations, and permission changes. The security lead determines the required review tier, participants, criteria, and mandatory conditions. If no design exists yet, draft a minimal sketch before reviewing.

### Step 2 – Establish design baseline

Reconcile diagrams, API contracts, DFDs, data classification, ADRs, and deployment plans; note missing assumptions. If multiple design versions exist, lock **one identified baseline** so reviewers do not assess different versions under one conclusion.

### Step 3 – Trace data flows and boundaries

Follow data and decisions from client through API, DB, queue, worker, storage, logs, backups, and vendors to recipients. Do not stop at the happy path: assess **error paths, replays, retries, and recovery**.

### Step 4 – Build attack/abuse cases

Consider unauthorized actors, spoofed inputs, wrong-tenant objects, leaked keys, compromised services, failing vendors, rate-limit bypasses, or secondary data misuse. Prioritize threats with **high consequences, realistic exploit paths, or sparse existing controls**.

### Step 5 – Evaluate options and controls

For each threat, identify the treatment:

- **Avoid** the risk: remove unnecessary data/features or redesign to eliminate the boundary.
- **Reduce** the risk: authorization, segmentation, cryptography, minimization, throttling, monitoring.
- **Transfer/coordinate** contractual responsibilities while retaining accountability under applicable obligations.
- **Accept residual risk** when policy permits and proper authority approves, without waiving mandatory obligations.

Document trade-offs across security, performance, complexity, reliability, and user experience; explain why the chosen option is acceptable.

### Step 6 – Produce decisions and verification plan

Each decision should specify **owner, control ID, enforcement location, tests, evidence, due date, and release conditions**. For critical issues, require design fixes or approved compensating controls before implementation.

### Step 7 – Track implementation and re-review

Developers implement, conduct peer/code reviews, run tests, configure IAM/networking, and collect evidence. Reviewers check deviations against the baseline. If implementation alters trust boundaries or security properties, **re-review the affected parts** rather than assuming old design sign-offs remain valid.

### Step 8 – Post-deployment verification and finding closure

Inspect the running build/config, effective permissions, logs/egress, storage, and negative tests. Never close a finding solely because a PR merged or a ticket moved to Done. Record a clear **scoped PASS, FAIL, INSUFFICIENT_EVIDENCE, or explicit exception**.

```mermaid
flowchart TD
    A["Change proposal + risk classification"]
    B["Design baseline, DFD, API/schema, ADR"]
    C["Threats, abuse cases and assumptions"]
    D["Security review + control decisions"]
    E{"Critical gaps or missing approval?"}
    F["Revise design / escalate"]
    G["Implement + code/IaC tests"]
    H["Runtime verification + evidence"]
    I{"Requirements proven in scope?"}
    J["Record verified closure / bounded PASS"]
    K["Finding / more evidence / re-test"]
    L["Monitor design drift and new changes"]
    A --> B --> C --> D --> E
    E -->|Yes| F --> B
    E -->|No, conditions recorded| G --> H --> I
    I -->|Yes| J --> L
    I -->|No or unknown| K --> G
    L -->|Material trigger| B
```

## 8. Review checklists by security domain

### 8.1. Authentication, sessions, and identity

- Who is the issuer/identity provider, and how do consumers verify issuer/audience/token signatures?
- Do sessions/tokens have appropriate lifetimes, scopes, refresh/revocation, and key management?
- Which actions require MFA or step-up authentication?
- Is identity mapped safely to tenants and resources?
- Does service-to-service authentication rely on workload identity rather than just private IPs or shared secrets?
- When the IdP experiences an outage, unknown claims, or invalid tokens, does the system fail safely?

### 8.2. Authorization and multi-tenancy

- Does authorization check **object-level** permissions rather than just roles or logged-in status?
- Is the tenant derived from a trusted source rather than taken directly from the request?
- Is IDOR/BOLA possible by altering path variables, query parameters, object keys, or export IDs?
- Is mass assignment possible when clients send `ownerId`/`role`/`status` fields?
- Do batch jobs/workers check permissions at execution time or bind decisions strictly to scope?
- Do direct storage or API paths bypass business authorization?
- Are there comparative tests with the same role across different tenants/resources?

### 8.3. Input, output, and API surface

- Does the API enforce schema validation, bounds, field allowlists, and safe error formats?
- Is data entering SQL, templates, commands, file paths, or URLs handled with context-safe APIs?
- Is there an SSRF risk when fetching client- or webhook-supplied URLs?
- Do uploads enforce file type limits, size limits, storage isolation, scanning/risk review, and download policies?
- Do outputs expose excess entity fields, debug details, stack traces, or PII?
- Are rate limiting, pagination, query complexity limits, and bulk operation bounds enforced?

### 8.4. Data protection and privacy

- Are data classification, purpose, owner, minimization, and retention defined?
- Is personal data masked/omitted from logs, metrics, traces, and error reports?
- Does encryption at rest/in transit match the threat model, key usage, and KMS policies?
- Do derived datasets/CSVs/PDFs/queues/caches/backups inherit handling rules?
- Has analytics/vendor/cross-border processing been reviewed against applicable obligations and contracts?
- Are correction/deletion/access requests enforced across all in-scope copies?

### 8.5. Cryptography, secrets, and supply chain

- Are algorithms/modes/parameters approved and invoked through trusted libraries?
- Are secrets/key material kept out of source/config/logs with rotation/revocation lifecycles?
- Do signing keys and JWT/JWKS support versioning, verification compatibility, and compromise response?
- Are dependencies, container images, build pipelines, and artifact provenance controlled?
- Do CI/CD runners/deploy credentials follow least privilege and prevent unauthorized release-gate bypass?
- Do test/staging environments receive real customer data or production secrets?

### 8.6. Deployment, infrastructure, and resilience

- Do network segmentation and ingress/egress enforce default deny at necessary boundaries?
- Are cloud IAM, security groups, and Kubernetes RBAC/NetworkPolicy actually enforced?
- Can backups/restores recover both data and required key versions?
- Are queues, retries, timeouts, partial failures, idempotency, and DLQs handled safely?
- When config/policy is unavailable, does the system deny, degrade, or queue; is that decision approved?
- Does monitoring capture enough audit data for investigation and drift detection without leaking sensitive data?
- Does management/break-glass access require JIT, approval, MFA, and session auditing commensurate with risk?

### 8.7. Critical challenge questions

“If an attacker compromises a teacher's account who is not assigned to this class, what blocks them?” differs from “does the endpoint have authentication?” “If the worker is compromised, what permissions do KMS and object storage restrict?” differs from “is the worker in a private subnet?” A good design review asks **by what mechanism, where, whether it holds on failure, and how it is proven**.

## 9. Spring Boot design example: secure grade export

### 9.1. Initial design and potential flaws

Initial proposal:

1. Client sends `courseId` and `tenantId` to create an export job.
2. Controller only checks `hasRole('TEACHER')` and enqueues the raw payload.
3. Worker reads `tenantId` and `courseId` from the payload and queries the DB with an account holding full-table read rights.
4. Worker uploads the CSV to a bucket and returns a direct unauthenticated download URL.
5. Exception handler logs the entire job payload and CSV contents for debugging.

**Design flaws:** holding the teacher role does not prove authorization for a specific class; client-supplied `tenantId` is untrusted; queue messages can be replayed/tampered; the worker can bypass the API; files and logs create out-of-policy copies. Merely adding SSL/TLS does not fix these authorization defects.

### 9.2. Design after review

```mermaid
flowchart LR
    U["Teacher / trusted login"] --> API["Export API"]
    API --> AUTH["Tenant + course authorization"]
    AUTH --> META[("Trusted data catalog + course scope")]
    API --> JOB["Job store: immutable scope + state"]
    JOB --> Q["Queue: opaque job reference"]
    Q --> W["Export worker"]
    W --> RECHECK["Re-check approval, scope, state"]
    RECHECK --> DB[("Grades DB")]
    W --> ST[("Private object storage")]
    U --> DL["Authorized download endpoint"]
    DL -->|"Owner + scope + expiry"| ST
    API --> LOG["Minimal audit events"]
    W --> LOG
    DL --> LOG
```

This design passes only an opaque **job reference** over the queue instead of full sensitive payloads. The job record stores server-determined scope and state. The worker re-validates conditions per policy requirements. The download endpoint also verifies permissions. Even so, object storage, KMS, IAM, queues, and log sinks still require independent review and verification.

### 9.3. Service-layer authorization (illustrative code)

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
class GradeExportService {
    private final ExportJobRepository jobs;
    private final CourseCatalog courses;

    GradeExportService(ExportJobRepository jobs, CourseCatalog courses) {
        this.jobs = jobs;
        this.courses = courses;
    }

    @PreAuthorize(
        "@gradeExportPolicy.canRequest(authentication, #courseId)"
    )
    public ExportJobId requestExport(long courseId) {
        CourseScope scope = courses.getTrustedScope(courseId);
        // Server independently resolves tenant, dataset, and classification.
        return jobs.createWithTrustedScope(
                scope.courseId(),
                scope.tenantId(),
                scope.datasetRevision(),
                "COURSE_GRADE_EXPORT"
        );
    }
}
```

`GradeExportPolicy`, `ExportJobRepository`, `CourseCatalog`, `CourseScope`, and `ExportJobId` are **hypothetical components**, not built-in APIs. The policy must rely on trusted identity and active assignment relationships, checking tenant/resource/action and business state rather than merely checking if the principal holds the TEACHER role.

**Limitations:** `@PreAuthorize` relies on Spring Method Security and proxy invocation; if self-invocation or a worker path bypasses the check point, the annotation provides no protection. `@EnableMethodSecurity` must be properly active and integration tests must exercise real call paths. When resolving tenant, **never trust a client-supplied `tenantId`**.

### 9.4. Worker-side policy and state transitions

```java
@Service
class GradeExportWorker {
    private final ExportJobRepository jobs;
    private final ExportPolicy policy;
    private final GradeExportEngine engine;

    GradeExportWorker(ExportJobRepository jobs,
                      ExportPolicy policy,
                      GradeExportEngine engine) {
        this.jobs = jobs;
        this.policy = policy;
        this.engine = engine;
    }

    public void handle(ExportJobId id) {
        ExportJob job = jobs.loadForProcessing(id);
        if (!policy.isJobStillAllowed(job)) {
            jobs.markDenied(id);
            return;
        }
        if (!jobs.tryClaimIdempotently(id, job.version())) {
            return;
        }
        engine.generateToPrivateStorage(job);
        jobs.markReadyIfStillCurrent(id, job.version());
    }
}
```

This is a design-level **pseudo-implementation** and does not solve all race conditions. A production implementation must define transaction boundaries, idempotency keys, job leases, duplicate delivery handling, concurrent updates, object cleanup on commit failures, and permission revocation occurring between check and upload. Where strict guarantees are needed, the design must include **authorization checks close to the sensitive action** and a mechanism to block downloads when permissions change.

The worker should not treat arbitrary attributes from the message broker as an authority source. Read permissions per dataset/tenant, storage permissions per prefix, egress to KMS/storage, and CSV TTLs must be reviewed independently. A job queued before a policy change must not proceed automatically.

### 9.5. Testing to prove requirement conformance

Suppose fixtures create class 42 in tenant A with `teacher-a` assigned, `teacher-b` unassigned, and class 99 in tenant B:

```java
@SpringBootTest
@AutoConfigureMockMvc
class GradeExportSecurityIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void assignedTeacherMayRequestExport() throws Exception {
        mockMvc.perform(post("/api/courses/42/grades/exports")
                .with(csrf()))
            .andExpect(status().isAccepted());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void anotherTeacherCannotRequestExport() throws Exception {
        mockMvc.perform(post("/api/courses/42/grades/exports")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void otherTenantGradesCannotBeExported() throws Exception {
        mockMvc.perform(post("/api/courses/99/grades/exports")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

This is a **test template** requiring properly configured controllers, security filters, fixtures, static imports, and Spring Security Test. Deny tests must verify **no job is created**; observing HTTP 403 alone does not prove the denial cause if routing or CSRF is misconfigured. Positive tests prove valid paths work, while negative tests differentiate permissions and classes/tenants.

Additional required tests:

- Unauthenticated, wrong-audience token, expired token, or disabled identity.
- Teacher with the right role whose assignment was just revoked; stale queued jobs are rejected.
- Replayed messages, modified `jobId`, or attempts to inject out-of-scope `tenantId`/`datasetId`.
- Worker retries after storage/DB errors: no duplicate files or unauthorized data retention.
- User A attempting to download user B's `exportId`, expired files, or revoked exports.
- Private bucket and wrong workload identity denied on direct object reads.
- CSV contains only fields permitted by classification; logs/traces contain no grades or tokens.
- Policy unavailable: does not create or dispatch unauthorized exports; emits appropriate logs/alerts.

**MockMvc does not prove IAM, bucket policies, networking, KMS, or worker runtime.** Integration/system tests and effective configuration verification on real environments are required.

## 10. Reviewing failure modes, race conditions, and trust degradation

Critical vulnerabilities often hide outside the “happy path.” Ask systematically:

| Scenario | Error-prone design | Behavior to define |
| --- | --- | --- |
| **Policy store timeout** | Default to allow to preserve availability. | Deny/hold per policy; do not silently lower protection when evidence is missing. |
| **Access revoked after enqueue** | Worker trusts stale snapshot permissions. | Re-check conditions at processing/download time, or design explicitly constrained snapshots. |
| **Duplicate queue delivery** | Generates multiple CSVs, sends multiple links. | Idempotency and atomic state transitions. |
| **Concurrent updates** | Job exports data while enrollment/grades change. | Appropriate snapshot/consistency model; record revisions to avoid mixed inconsistent data. |
| **Storage partial success** | Upload succeeds but DB job update fails. | Cleanup/reconciliation and permissions/TTL for orphaned objects. |
| **KMS unavailable** | Temporarily writes plaintext or falls back to hardcoded key. | Fail safely, retry/alert, and recover properly. |
| **Vendor/region changes** | Transfers to unapproved recipients. | Destination allowlist, change triggers, and re-review. |
| **Debug logging enabled** | Prints payloads containing grades, secrets, or PII. | Structured audit allowlist, log-to-sink tests, retention. |
| **Malicious CSV content** | Formulas execute when opened in spreadsheet tools. | Context-appropriate output encoding/sanitization and file testing. |
| **Cache/shared URL** | File remains accessible after permissions end. | Download authz, expiry/revocation, and scoped storage. |
| **Resource exhaustion** | User creates thousands of large jobs. | Quotas, rate limits, backpressure, and batch size limits. |

A **failure-mode review** asks not only “does it return 500 on error?”, but “could this failure accidentally permit an action, disclose data, or lose evidence?”

## 11. Roles and review governance

### 11.1. Simple RACI

| Role | Responsibility |
| --- | --- |
| **Feature/service owner** | Prepares design, scope, threat assumptions, trade-offs, and remediation plan. |
| **Security reviewer/architect** | Provides independent challenge, evaluates threats, controls, and acceptance criteria. |
| **Developer/tech lead** | Explains implementation, API contracts, feasibility, and test design. |
| **Data owner/Privacy** | Confirms purpose, classification, retention, individual rights, and data transfers as needed. |
| **Platform/Operator** | Confirms cloud/network/IAM, secrets, logging, backups, and runtime enforcement. |
| **Risk owner** | Decides residual risk within authority and risk appetite; cannot waive mandatory obligations. |
| **Assurance reviewer/auditor** | Inspects evidence, findings, and post-remediation outcomes. |

In small teams, one individual may wear multiple hats, yet high-risk decisions require an appropriate level of **independent challenge**. Never let a single author design a feature, self-approve a security exception, and self-attest testing without evidence.

### 11.2. Suggested review agenda

1. **Context:** why the feature exists, users, data, security objectives.
2. **Baseline:** architecture diagram, DFD, API contracts, assumptions, and alternatives.
3. **Attack surface:** trust boundaries, abuse cases, threats, and risk ranking.
4. **Controls:** authorization, cryptography, workload IAM, logging, network, data handling, failure modes.
5. **Verification:** test population, positive/negative cases, runtime evidence, and owners.
6. **Decisions:** accepted design, required changes, blocked items, exceptions, and release conditions.
7. **Follow-up:** remediation owners, deadlines, retesting, approvals, and next triggers.

### 11.3. When should a review be rejected?

- Missing owner or unidentified critical assets/flows.
- Design creates out-of-scope access privileges without mitigation.
- No trustworthy basis for critical authorization decisions.
- No protection for sensitive data or credentials across new paths.
- Mandatory obligations remain unmet or unassessed by an authorized authority.
- High-impact threats lack treatment, valid decisions, or sufficient key review evidence.

Do not force a “PASS” just to hit a release date. Distinguish **design readiness**, **implementation readiness**, and **release readiness** so teams know which stage requires remediation.

## 12. Design decisions, findings, exceptions, and release gates

### 12.1. A useful finding

Findings should contain:

- **ID, title, and description** of the deviation/risk or missing evidence.
- **Affected asset and trust boundary**; entry point/abuse case.
- **Impacted requirement** and threat/consequence.
- **Current evidence**: DFD, schema, code/config, tests, or decisions.
- **Severity/risk rationale** and accountable owner.
- **Remediation/options** with acceptance criteria, due date, and dependencies.
- **State**: OPEN, IN_PROGRESS, READY_FOR_RETEST, CLOSED_VERIFIED, RISK_ACCEPTED, or INSUFFICIENT_EVIDENCE.
- **Retest and decision record** with source, version, and reviewer.

### 12.2. Do not confuse decisions and states

| Status | Meaning | Can the control be called PASS? |
| --- | --- | --- |
| **DESIGN_APPROVED** | Design and conditions are accepted for the next phase. | Not yet: implementation/runtime still need verification. |
| **CHANGES_REQUIRED** | Design flaws must be fixed before implementation/release. | No. |
| **BLOCKED** | Mandatory conditions/risks remain unresolved. | No. |
| **INSUFFICIENT_EVIDENCE** | Scope, threats, or control effectiveness cannot yet be determined. | No. |
| **RISK_ACCEPTED / EXCEPTION_APPLIED** | Valid internal decision within scope and timeframe; residual risk remains. | Does not equate to a technical PASS. |
| **IMPLEMENTATION_VERIFIED** | Designed controls are verified on a defined build/env/scope. | May conclude passing **strictly within scope**. |
| **CLOSED_VERIFIED** | Finding fixed and retested with evidence. | Only for the fixed and verified requirement/scope. |

**Internal exceptions never waive statutory requirements or mandatory contractual obligations.** When authority to accept a deviation is lacking, stop or escalate rather than inventing an exception to push forward.

### 12.3. Risk-based gates

A release gate should evaluate **change type, risk level, open findings, and evidence**, rather than a single “Security review completed” checkbox. You can define:

```text
DESIGN_GATE:
  require reviewed design baseline and threat/control mapping
  block critical unresolved design flaws without valid authority
  record conditions to implement and test

IMPLEMENTATION_GATE:
  require relevant code, API, IAM, IaC and security tests
  reject missing owner or evidence for mandatory controls

RELEASE_GATE:
  require runtime/config verification appropriate to risk
  keep residual risk and exceptions visible
  identify rollback and monitoring ownership
```

**Policy-as-code checks existence and consistency**, but cannot evaluate every privacy, cryptography, or business authorization trade-off on its own. Never trust a YAML file where the PR author flips `approved: true` without an authenticated decision.

## 13. Auditable review documentation

### 13.1. Sample security design review record

```yaml
review_id: "SDR-EXAMPLE-003"
service: "learning-platform"
feature: "course-grade-export"
status: "PENDING_REVIEW"
scope:
  environment: "production-target"
  design_revision: "<versioned-design-id>"
  changed_components: ["grade-export-api", "worker", "object-storage"]
  affected_assets: ["academic-grades", "export-files"]
  excluded_flows: ["<explicit-out-of-scope-and-reason>"]
business_context:
  owner_role: "academic-service-owner"
  purpose: "Authorized teacher exports grades for assigned courses"
  data_classification: "CONFIDENTIAL"
inputs:
  architecture_ref: "<architecture-diagram-version>"
  dfd_ref: "<data-flow-version>"
  api_contract_ref: "<contract-revision>"
  threat_model_ref: "<reviewed-threat-scenarios>"
  requirements_ref: "<security-control-matrix>"
reviewers:
  security_role: "security-architect"
  privacy_role: "privacy-reviewer-if-applicable"
  platform_role: "platform-operator"
  risk_owner_role: "authorized-risk-owner"
decision:
  design_result: "INSUFFICIENT_EVIDENCE"
  rationale: "Awaiting effective IAM and worker authorization design"
  conditions: ["<design-condition>", "<verification-condition>"]
  exceptions: []
findings:
  - id: "SDR-F-001"
    topic: "Worker-side authorization"
    state: "OPEN"
    owner_role: "export-service-owner"
    remediation_ref: "<implementation-plan>"
    due_date: "<approved-date>"
verification:
  code_review_ref: "<actual-review-artifact>"
  authorization_test_ref: "<actual-ci-test-run>"
  bucket_policy_ref: "<actual-runtime-evidence>"
  log_to_sink_ref: "<actual-observation>"
  status: "INSUFFICIENT_EVIDENCE"
release:
  allowed: false
  authority_ref: "<approval-workflow-reference>"
reassess_on:
  - "Tenant/permission model change"
  - "Queue, worker or storage architecture change"
  - "New personal data field or vendor"
```

**This is a learning template, not approved evidence.** Pending statuses and placeholders are intentional; never pre-fill PASS merely because a form exists. Records must protect internal system details; never embed secrets or real learner data in broadly shared review documents.

### 13.2. Every artifact needs provenance

To be auditable, evidence should at minimum record: **creator/source, timestamp, build/config/architecture revision, environment, scope, inspection method, result, reviewer, and artifact location**. If a staging test differs from production IAM, document the limitation rather than assuming production runtime is safe.

## 14. Claim – Argument – Evidence for design review

### 14.1. Claim on design quality

**Claim A:** “Grade export design version D was reviewed across the API–queue–worker–storage scope, critical trust boundaries and abuse cases were identified, security controls and acceptance criteria were defined, and design decisions have assigned owners.”

**Argument:**

1. Business use case, data categories, and classification are defined.
2. DFD covers API, database, broker, worker, storage, download, and logging.
3. Threat model addresses BOLA/cross-tenant access, job tampering/replay, exfiltration, URL sharing, log leakage, and failure modes.
4. Control statements map to implementation points and positive/negative tests.
5. Appropriate reviewers challenged assumptions and recorded gaps/decisions/residual risks.

**Evidence A:** versioned DFD/API schemas, review comments, threat scenario list, control matrix, architecture decisions, reviewer/owner records, findings, and plans.

### 14.2. Claim on implementation effectiveness

**Claim B:** “On build R and the inspected configuration in environment X, the authorization, job handling, private storage, and log minimization requirements of design D operate as tested within scope.”

**Argument:**

1. Code review confirms enforcement points exist on real execution paths.
2. Integration tests verify authorized/unauthorized accounts, cross-tenant isolation, and negative cases.
3. Worker tests verify replay, revoked approvals, and retry behavior per design.
4. Effective IAM/storage/network tests verify workload permissions and download paths.
5. Log-to-sink tests and runtime snapshots confirm prohibited content is absent in tested cases.

**Evidence B:** CI runs with build ID, positive/negative tests, effective IAM/bucket policies, job audit, log sink review, deployment/config revisions, and retest reports.

### 14.3. Why two claims are required

**Claim A does not imply Claim B.** A sound design can still be misimplemented or misconfigured. Conversely, a few passing integration tests do not prove the overall architecture was evaluated for threats, data flows, and residual risks. These two claim layers complement each other in a **continuous security assurance** program.

| What to prove | Stronger evidence | Common limitations |
| --- | --- | --- |
| Threats properly identified | DFD + attack scenarios + reviewer challenge. | Reviews may miss unknown threats. |
| Authorization properly designed | Role–resource–tenant relationships + deny behavior. | Must examine workers/downloads, not just APIs. |
| Implementation accurate | Code review + integrated authorization tests. | Mocks or bad fixtures can produce false PASS. |
| Storage/network effective | Runtime IAM/configs and negative access tests. | IaC YAML does not prove runtime state. |
| Logs do not leak data | Event-to-sink tests and error-path samples. | Certain log paths or vendor sinks may lack coverage. |
| Finding remediated | Build/release evidence + retest per acceptance criteria. | Ticket Done is not evidence. |

**Claim limits:** never claim “the design has zero vulnerabilities.” Conclusions must state **what was reviewed, unverified assumptions, and out-of-scope parts**; any requirement lacking artifacts must remain in the corresponding insufficient-evidence state.

## 15. Continuous review, metrics, and keeping designs current

### 15.1. Review does not end after the meeting

Security design reviews must connect to **pull requests, CI/CD, deployment, and operations**:

- Designs are versioned and linked to tickets/ADRs.
- Control IDs trace from requirements to code/config/tests.
- Schema/API/identity/storage changes trigger re-reviews.
- Reviewers track findings through retesting and evidence storage.
- Platform teams monitor config drift, KMS/IAM/network permissions, and data flows.
- Security/Privacy update assessments when threats, vendors, data purposes, or obligations change.

### 15.2. Metrics to use

| KPI/KRI | Question | Caveats to note |
| --- | --- | --- |
| % high-risk changes reviewed pre-implementation/release | Does the review gate cover high-risk changes? | Denominator must come from an independent change inventory. |
| Time from request to review decision | Is review blocking delivery? | Speed does not equate to review depth. |
| Number of open critical design findings | Where do design risks accumulate? | Few findings may reflect weak threat modeling. |
| % findings with concrete tests and owners | Do decisions turn into verifiable work? | Having a test plan does not prove tests ran. |
| % design requirements with runtime evidence | Are controls deployed and verified? | Scope/env/build must match. |
| Number of overdue or unowned exceptions | Is residual risk unmanaged? | Exceptions never turn FAIL into PASS. |
| Number of major redesigns after pentest/incidents | Are bug classes caught too late? | Classify root cause before concluding. |
| Number of security-relevant changes skipping re-review | Is architecture drifting outside process? | Detect infra and vendor changes, not just code. |

**Metrics must inform decisions.** “100% reviews completed” is unreliable if teams only count pull requests tagged `security-review` and ignore undeclared changes.

### 15.3. When must conclusions be revisited?

- Adding endpoints, roles, object relationships, tenants, or privileged actions.
- Changing queue semantics, workers, storage, download URLs, or data schemas.
- Changing KMS, IdP, certificates, secrets, network boundaries, or public exposure.
- Adding third parties, subprocessors, cross-border flows, or observability sinks.
- Incidents, pentest findings, token leaks, unauthorized access, or config drift.
- Changes in requirements, risk appetite, applicable laws/contracts, or data classification.

Triggers need **owners and actions**, not merely a line saying “review as needed” in a policy.

## 16. Common mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| “Authentication means authorization is covered.” | BOLA/cross-tenant data exposure. | Test role + object + tenant + action on the server. |
| “Only review controllers; workers are internal.” | Policy bypass via queues/jobs or storage. | Review all trust boundaries and asynchronous paths. |
| “Pretty diagrams mean secure architecture.” | Missing threats, assumptions, and runtime evidence. | DFD, abuse cases, control mapping, and verification plans. |
| “Scanning code alone is enough.” | Design/business logic flaws evade static scanners. | Combine design reviews, tests, and runtime checks. |
| “HTTPS solves all data risks.” | Does not solve wrong recipients, authz, or purpose. | Security by design, minimization, and least privilege. |
| “Data in a private subnet is always trusted.” | Compromised internal services enable lateral movement. | Workload identity, segmentation, explicit authorization. |
| “Having `@PreAuthorize` protects every path.” | Self-invocation, batch, worker, or storage bypasses. | Test actual enforcement points and secondary paths. |
| “Short-lived download URLs replace authorization.” | Links can be shared within their validity window. | Scoped download authz and policy-based revocation/expiry. |
| “Loggers only run on errors so no review needed.” | Sensitive data ends up in logs/traces. | Error-path tests, structured allowlists, and retention. |
| “Approved design means approved release.” | Wrong implementation/config ships to production. | Separate design gates from verified implementation/release gates. |
| “Zero findings means zero risk.” | Coverage may be missing or reviewers did not challenge. | Review scope and evidence quality, not just finding counts. |
| “Exceptions turn FAIL into PASS.” | Residual risk is concealed. | Track exceptions separately with owners, expiry, and compensating controls. |
| “A 403 test proves the policy blocks properly.” | Test may fail due to wrong route or CSRF. | Positive controls, verify policy path and side effects. |
| “Findings auto-close after PR merge.” | Code may not be deployed or old workers remain active. | Retest on current builds/configs and verify runtime. |

## 17. Case exercise: designing multi-tenant grade export

**Context:** a Spring Boot learning platform serves multiple schools. The product team wants to release **bulk grade export**:

1. Teachers submit `courseId` and `tenantId` via API; the controller checks only the `TEACHER` role.
2. The job payload contains raw emails, grades, `learnerId`, and destination URL.
3. The worker holds read permission across the entire grades table and shares a service account with the notification worker.
4. CSVs are saved to a private bucket, but the endpoint returns a long-lived **presigned URL** without rechecking permissions after generation.
5. Export errors log the request body, sample grade rows, and tokens for debugging.
6. Analytics receives events containing `userId`, `courseId`, and `grade`; the team has not reviewed purpose or recipients.
7. Jobs can re-run on retry with no idempotency key.
8. Security was invited only after code merged; the review record currently states “JWT + TLS enabled.”

### 17.1. Tasks

1. Identify **assets, actors, and trust boundaries**, and sketch a DFD covering API, database, queue, worker, storage, download, analytics, and logs.
2. Author **at least eight abuse/threat scenarios**, covering BOLA, tenant spoofing, replay, exfiltration, logging, URL sharing, privilege abuse, and retries.
3. Write **security requirements** specifying API authz, worker-side checks, private storage, file TTL, data minimization, audit, and failure modes.
4. Propose how to replace client-supplied `tenantId` with a trusted source; define teacher–class authorization and revocation handling.
5. Design a job model with immutable server-defined scope, versioning/idempotency, states, and stale-job handling.
6. Assess worker IAM, segmentation, egress, and KMS/storage permissions. Why are private subnets or shared service accounts insufficient?
7. Build a **positive/negative security test table** for authorized users, wrong classes, wrong tenants, replayed/tampered jobs, unauthorized downloads, and unavailable policies.
8. Distinguish what **code review/MockMvc** can prove versus what requires **runtime IAM, storage, network, logs, and vendor evidence**.
9. Draft a risk-based review decision and findings: what **blocks release**, and what can proceed once conditions are met?
10. Write **Claim – Argument – Evidence** separating reviewed design from verified implementation; list unverified assumptions.
11. Propose re-review triggers for adding data fields, tenant relationships, third-party analytics, or changing worker/storage architecture.

### 17.2. Self-check guidance

- Teacher role alone is insufficient: must enforce **object-level authorization** by class/tenant/action and assignment status.
- Client- or untrusted-job-supplied `tenantId`, destination URLs, and emails/grades can broaden data scope; the server must establish scope and validate against trusted policy.
- The worker is a separate trust boundary; it needs narrow privileges and pre-execution job checks rather than trusting “the request passed the API.”
- A private bucket is insufficient if presigned URLs are shared without policy-driven download constraints. Use an authorized download gateway to check permissions near download time.
- Exports and analytics require data classification, purpose, minimization, recipients, and retention; TLS does not make data non-sensitive.
- Retries and partial failures require idempotency, cleanup, and orphaned-object reconciliation.
- Debug logs must exclude out-of-policy PII/secrets; test both error paths and sinks.
- “JWT + TLS enabled” proves neither BOLA prevention, worker authorization, least privilege, nor data minimization.
- Without runtime evidence, **never mark implementation PASS**, even if the design was approved.

## Summary

**Security design review** detects and addresses **risks from design decisions** before they harden into flaws across code, infrastructure, or data flows. A review adds value when it establishes **assets, actors, trust boundaries, threat scenarios, security requirements, control ownership, and verification criteria**; only then is there a basis to decide design readiness and release conditions.

In **security assurance**, you must connect **objectives/risks → design and DFD → threats/abuse cases → control decisions → code/config/tests → runtime evidence → findings/remediation/re-review**. Minutes from a meeting do not prove a system is secure; design approval does not replace operational verification. Conclusions must accurately state scope, evidence, uncertainty, and accountable owners so the security assurance program remains effective across changes.
