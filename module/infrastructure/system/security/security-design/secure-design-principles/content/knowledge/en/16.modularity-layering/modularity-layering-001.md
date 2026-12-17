# How Modularity Supports Security

## 1. A Small Change Can Open Access Across the Entire System

A learning platform has three features: students submit assignments, instructors view grades, and authorized staff export gradebooks. The development team initially placed all logic in one large application:

- HTTP controllers read the token themselves and decide whether the caller has permission.
- Data queries directly use `courseId` and `tenantId` from the request.
- File upload handling shares the same database account as the grade modification feature.
- The report exporter receives a `jobId` and returns the file without knowing who is permitted to download it.
- A utility library has a `skipAuthorizationForInternalCall()` function used in many places.

When adding the feature "substitute instructors can view grades", the team added a condition to the report export controller. However, the file download API and background worker did not use the new condition. As a result, the system had multiple interpretations of permissions, and changing one place did not protect all access paths.

The issue is not simply that the application has too many lines of code. **Responsibilities and permissions cross-depend on one another, and interfaces between critical parts are poorly defined, causing a security decision not to be enforced consistently.**

**Modularity** helps organize a system into components with clear responsibilities, **explicit interfaces and contracts**, reduced unnecessary dependencies, and the ability to review, test, and change security controls within a manageable scope.

In the **Modularity and layering** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, this lesson analyzes how modularity supports the goals of **least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, attack surface reduction, and pre-deployment architecture review**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why **clear responsibilities, high cohesion, and loose coupling** support secure design.
2. Distinguish between a **code module**, an **architectural layer**, a **deployment service**, and an **actual security boundary**.
3. Identify interfaces, access rights, and invariants required between modules that process sensitive data.
4. Design a unified authorization path without turning the security module into a bypassable point.
5. Evaluate the impact of dependencies, libraries, shared data, secrets, and asynchronous tasks on the attack surface.
6. Write architecture diagrams, test matrices, design decisions, and verification criteria prior to deployment.

## 2. What Is Modularity?

A **module** is an organizational unit of software with a defined responsibility and an interface for other components to use. A module can be a package, a library, a component inside a modular monolith, or an independent service.

Two properties are commonly mentioned:

- **High cohesion:** code inside a module serves a related group of responsibilities. For example, an `Authorization` module decides permissions, a `Grades` module manages grading business logic, and an `Exports` module orchestrates report exports.
- **Low coupling:** other modules depend only on the designed interface, without arbitrarily accessing internal data or implementation details.

For example, a controller that wants to generate a report should invoke a business operation with a clear contract, rather than directly building SQL, reading worker secrets, and assembling file download paths itself.

```text
Tightly coupled:
  Controller -> DB table + separate role checker + bucket + queue + secret
  Download API -> DB table + bucket + different role logic
  Worker -> DB table + bucket + admin privileges

More modular:
  Controller -> ExportUseCase
  ExportUseCase -> PolicyPort + AuthorizedGradeReader + ExportJobPort
  Worker -> ScopedJobReader + PrivateReportWriter
  DownloadUseCase -> PolicyPort + ScopedReportReader
```

A module does not necessarily correspond to a server or container. Conversely, placing three processes into three containers does not create good modularity if they mutate the same database table and call each other's internal functions indiscriminately.

### What Does a Good Module Clarify?

| Property | Meaning for security |
| --- | --- |
| Dedicated responsibility | Know which part authenticates, makes authorization decisions, enforces, and stores data |
| Small interface | Reduce the number of operations other components can call or abuse |
| Input/output contract | Easy to verify actor, resource, tenant, state, and format |
| Internal detail hiding | Prevent other modules from directly accessing unnecessary data/secrets |
| Directed dependencies | Reduce bypass paths around controls |
| Independent testability | Can test policies, data, and error states in each part |
| Clear ownership | Easy to review changes, update dependencies, and respond to incidents |

## 3. How Do Modularity, Layering, and Isolation Differ?

These three concepts support one another, but they are not equivalent.

| Concept | Primary goal | Example | What not to infer |
| --- | --- | --- | --- |
| **Modularity** | Split responsibilities and define clear interfaces | `Grades`, `Authorization`, `Exports` as separate modules | Code modules do not automatically have runtime barriers |
| **Layering** | Organize responsibilities and dependency direction | HTTP → use case → domain → infrastructure adapter | A layer is not by default a security boundary |
| **Compartmentalization** | Partition trust domains to limit impact | Parser has a separate identity and storage permissions | Two differently named services are not necessarily isolated |
| **Isolation** | Enforce access/impact restrictions between domains | Narrow DB grants, NetworkPolicy, sandbox | Configuration on paper is not enough to prove effectiveness |
| **Defense in depth** | Multiple complementary controls | API authz + tenant restriction + DB permissions | Two layers trusting the same bad input do not create independent protection |

**Key point:** modularity helps design and test boundaries, but **a module boundary is not automatically a security boundary**. If two packages in the same process run under one identity with full permissions, code in package A can typically still use any resource granted to the process, even if the architecture places them in two layers.

To reduce the actual blast radius, controls enforced at runtime, IAM, network, database, secret manager, and resource permissions are required.

## 4. Through What Mechanisms Does Modularity Support Security?

### 4.1. Reducing Misunderstanding of Responsibilities

When each module has a clear responsibility, reviewers know **where identity is authenticated**, **where permissions are evaluated**, and **where sensitive data can be modified**. This helps detect missing check paths or components holding excessive privileges.

### 4.2. Narrowing the Allowed Call Interface

A module that exposes only `readGradesForAuthorizedCourse()` has an easier-to-review interface surface than a module that directly exports a DB connection and lets callers build arbitrary queries. However, a function name containing "Authorized" does not prove an authorization check exists: the contract must be enforced and tested.

### 4.3. Making Policies Consistent

Multiple APIs can use the same `subject–action–resource–context` authorization request pattern. This reduces the risk of controller A evaluating permissions by role, controller B by self-declared tenant, and worker C performing no evaluation at all.

### 4.4. Limiting Propagation of Changes and Bugs

When changing how instructor assignments are checked, the team can update a defined policy model and re-run tests for related paths, rather than hunting down and patching scattered `if` statements.

### 4.5. Creating Interception and Observability Points

Clear interfaces enable input/output control, quotas, auditing, and error states. For example, `ExportUseCase` is where the conditions allowed to create a job are enforced; `DownloadUseCase` is where download permissions are checked at access time.

### 4.6. Aiding Threat Modeling

A module diagram showing data flows and permissions helps ask: if a module receiving untrusted input fails or is compromised, which components and assets can it interact with? The answer serves as the basis for choosing where **real isolation** is needed.

### 4.7. Supporting Verification and Long-Term Ownership

Modules with contracts, owners, test data, and independent test suites integrate easily into CI/CD and reviews when adding features, updating dependencies, or deploying.

## 5. Starting Design from Assets and Trust Boundaries

Consider a multi-tenant learning outcomes management system:

- **Students:** view their own results once published, submit assignments to the right course.
- **Instructors:** view or update grades for assigned courses.
- **Authorized staff:** export reports for permitted courses/scopes.
- **Auto-grading partner:** returns results via webhook but must not unilaterally decide grade-editing permissions.
- **Background worker:** generates reports or processes files according to scoped jobs.

### Assets to Protect

| Asset | Primary risk | Related modules |
| --- | --- | --- |
| Gradebook | Unauthorized read/modify, cross-tenant data leak | `Grades`, `Authorization`, `Exports` |
| Submissions and uploaded files | Processing untrusted input, file exposure | `Submissions`, `FileProcessing` |
| Assignment relationships | Granting wrong permissions or using stale data | `Enrollment`, `Authorization` |
| Exported reports | Downloading via leaked ID, URLs valid after revocation | `Exports`, `Downloads`, `Storage` |
| Secrets/IAM | Key exposure, over-privileged worker | `Identity`, `Infrastructure` |
| Queues and jobs | Forged jobs, replay, self-declared tenant | `Jobs`, `Workers`, `Grading` |

### Which Trust Boundaries Need to Be Marked?

1. External client → HTTP API.
2. Partner webhook → result ingestion API.
3. API → queue → worker.
4. Worker → DB, file storage, secret manager.
5. Tenant A user → Tenant B resources.
6. Staging/CI tooling → production.

A `tenantId` in a request, a message from a queue, or a custom HTTP header must never be treated as trusted data merely because it has entered an internal module.

## 6. Illustrative Module Architecture

```mermaid
flowchart TB
    CLIENT["Student / Instructor"] --> API["HTTP Adapter / PEP"]
    PARTNER["Partner"] --> WH["Webhook Adapter: verify origin"]
    API --> USE["Business use cases"]
    WH --> USE
    USE --> AUTH["Authorization Port"]
    AUTH --> POLICY["Policy / assignments / tenant relationships"]
    USE --> GRADES["Grades Domain"]
    USE --> SUB["Submissions Domain"]
    USE --> EXPORT["Exports Domain"]
    EXPORT --> Q[("Job queue")]
    Q --> WORKER["Export Worker: PEP"]
    WORKER --> POLICY
    WORKER --> READER["Scoped Grade Reader"]
    READER --> DB[("Grade DB")]
    WORKER --> REPORT[("Private report store")]
    API --> DL["Download Use Case: PEP"]
    DL --> AUTH
    DL --> REPORT
```

The diagram describes **required responsibilities and contracts**; it does not prove that compartments are technically isolated. Likewise, having both the worker and API call `Policy` does not imply they should share one identity or the same full set of permissions.

### Design Rules Derived from the Diagram

- Controllers only pass authenticated requests into use cases and do not grant permissions based on client-sent flags.
- Use cases check the exact action/resource/tenant before sensitive operations.
- The domain maintains business invariants (grade state, publication rights, state transitions).
- Data adapters do not permit arbitrary queries outside the authenticated scope.
- Workers and download paths have their own access controls appropriate to execution time.
- DB/IAM/storage permissions protect the system when an application-level check fails.

## 7. Designing Interface Contracts Is Designing Security

A good interface explicitly states its **inputs**, **authorization preconditions**, **side effects**, and **failure modes**.

### Example of a Broad, Hard-to-Verify Interface

```ts
// ANTI-PATTERN: caller can supply arbitrary parameters and scope.
interface DangerousGradeRepository {
  executeSql(sql: string): Promise<unknown>;
  exportAll(options: Record<string, unknown>): Promise<Buffer>;
  getDbAdminConnection(): unknown;
}
```

The interface above grants excessive capabilities to the caller. A module that only needs to view grades could accidentally or maliciously use the same interface to modify data or read another tenant.

### Task-Scoped Contract Design Approach

```ts
// TypeScript pseudocode: scope data is created only after a verification step.
type AuthorizedCourseScope = Readonly<{
  tenantId: string;
  courseId: string;
  actorId: string;
  action: "grades.view" | "grades.export";
}>;

interface GradeReader {
  listForCourse(scope: AuthorizedCourseScope): Promise<ReadonlyArray<Grade>>;
}

interface ReportWriter {
  putPrivate(jobId: string, content: Buffer): Promise<{ reportId: string }>;
}
```

The `AuthorizedCourseScope` type expresses intent at the interface level, but **a TypeScript type is not runtime authorization proof**. A caller can construct an object with the same shape or use a type cast to bypass checks; JavaScript runtime code also does not preserve types.

If strong assurance is needed, module design can:

- Construct scopes only via a factory belonging to an authoritative component, without exporting arbitrary constructors.
- Place a PEP at the point where sensitive operations execute, re-checking or verifying an appropriate capability.
- Restrict the adapter's DB/connection privileges so callers cannot bypass controls via another path.
- Use contract testing and dependency analysis to detect modules calling across improper layers.

### What a Contract Should Specify

| Element | Example |
| --- | --- |
| Caller | Authenticated API or worker with dedicated identity |
| Action | `grades.export` |
| Resource | Specific course and verified tenant |
| Preconditions | Subject has permission, course exists, state allows export |
| Postconditions | Creates job only in scope; does not modify grades |
| Error states | `DENY`, `UNAVAILABLE`, invalid data handled explicitly |
| Side effects | Writes job, publishes message, records audit if successful |
| Time | Permission remains valid at creation, execution, and download per policy |

## 8. Boundaries of Authentication and Authorization Modules

### 8.1. Distinguishing Authentication from Authorization

**Authentication** determines who the caller is. **Authorization** determines whether that caller is allowed to perform a **specific action on a specific resource** in the current context.

An authentication module can provide `AuthenticatedPrincipal`. Business modules still must know the target object/tenant to evaluate permissions; successful authentication does not make every action valid.

### 8.2. One Decision Model, Multiple Enforcement Points

```text
Authorization request:
  subject = trusted identity
  action  = "grades.export"
  resource = course belonging to verified tenant
  context = assignment, state, environment, time
Decision:
  ALLOW | DENY | UNAVAILABLE
Enforcement:
  Only ALLOW triggers sensitive operations
```

**PDP (Policy Decision Point)** is responsible for making the decision. **PEP (Policy Enforcement Point)** forces requests to obey the decision on the exact access path.

Policies can be shared as a library or service. However, the job creation API, processing worker, and download API paths must each have appropriate PEPs; centralizing policy logic does not mean **checking only once at the frontend**.

### 8.3. Do Not Create "Internal-Only" Bypass Paths

If a module allows callers to set `skipAuth: true` or `isInternal: true`, any path able to control that flag becomes a risk. If the system needs machine-to-machine tasks, authenticate the workload separately and grant the appropriate action/resource.

**A centralized security module can become a single point of failure.** Availability, timeouts, auditing, and fail-secure behavior must be designed rather than using `catch { return ALLOW; }`.

## 9. Layers and Dependency Direction: How to Prevent Control Bypass

A layered design may specify:

```text
Delivery layer (HTTP, message consumer)
        ↓
Application use cases (authz orchestration, transaction)
        ↓
Domain (business invariants)
        ↓
Ports (repositories, policy, clock, events)
        ↑
Infrastructure adapters (database, queue, storage)
```

This is a common dependency organization; the specific import order depends on the chosen architecture. The principle is that **contracts and business invariants do not depend on infrastructure details or entry points**, allowing adapters to be replaced while preserving controls.

### Dangerous Bypass Paths

- A controller directly imports `DbAdminClient` and bypasses `GradesUseCase`.
- A worker uses a raw connection to edit grades without going through business policy.
- The `Exports` module directly accesses a public bucket instead of `PrivateReportWriter`.
- A client passes `tenantId` through three layers and it is eventually trusted as a filter condition.
- Multiple modules access the same permission table and each interprets it differently.

### Enforcing Boundaries at Build Time

Module/import rules, package visibility, dependency graphs, linters, or architecture tests can prohibit unapproved dependency paths. However, **linting only preserves code structure**; it does not replace runtime authorization, DB grants, or IAM.

Catching a forbidden import early is useful; a process running with full-privilege credentials still needs to be restricted at the deployment layer.

## 10. How Does Modularity Support Least Privilege?

If each module has a specific task, its permissions can be scoped to **only the actions it genuinely needs to perform**.

| Module/workload | Should be allowed | Should not be allowed |
| --- | --- | --- |
| `SubmissionApi` | Accept files from authorized users, create jobs within tenant | Modify grades, administer IAM, or read all reports |
| `DocumentParser` | Read input for the specific job, write intermediate results | Read grading secrets, modify gradebooks, or access all tenants |
| `GradingService` | Process valid results, update grades within scope | Administer cluster, grant itself cloud permissions |
| `ExportWorker` | Read grades for the specific job and create private files | Modify grades, make buckets public |
| `NotificationWorker` | Read minimal notification content, send emails | Bulk-export gradebooks or view administrative secrets |
| `CiStaging` | Deploy staging | Modify production or read production secrets |

**Modularizing code helps describe permissions, but enforcing least privilege requires workload identities and appropriate effective permissions.** A monolith with many modules still typically runs in a single process; that limitation must be recognized rather than claiming each package is isolated like a service.

### When Should Deployment Be Split?

If a file-parsing module receives highly untrusted data, its required privileges and risk profile may differ sharply from a grade-editing module. Splitting it into a separate process/container/VM with dedicated IAM, storage, and network policies can reduce the blast radius. The decision to split deployments should be based on the threat model, not merely on adhering to a module pattern.

## 11. Managing Data Across Modules

An anti-pattern occurs when multiple modules read/write the same tables and no one owns the invariants. When modifying schemas or tenant policies, a new path can bypass protective conditions.

### Design Approach

1. Choose an **owner module for data/semantics**: for example, `Grades` owns grade state and edit/publish rules.
2. Provide explicit action interfaces for other modules rather than exposing unrestricted raw queries.
3. Ensure tenant-scoped access is bound to verified identity or resources.
4. Restrict DB and object storage permissions on the actual workload.
5. Check all secondary data export paths: CSV, cache, search, backups, analytics, download URLs.

### Example Cross-Module Invariants

```text
Grades:
  - Modify grades only when actor has permission and state allows it.
  - Do not accept self-declared tenantId as proof.

Exports:
  - Read only the scoped course and fields.
  - Do not call grade-write APIs.
  - Store reports privately only.

Downloads:
  - jobId is not by itself an access credential.
  - Caller must be permitted to download the target resource at request time.
```

A `SELECT` filtering on an unverified tenant from a request does not guarantee isolation, even if the query lives inside the `Grades` module. Test using real objects from another tenant.

## 12. TypeScript Example: Before and After Clear Module Responsibilities

### 12.1. Mixing Multiple Responsibilities

```ts
// ANTI-PATTERN: illustrates design flaws; do not use in production.
async function unsafeExport(req: any) {
  // Global role and client-controlled flag.
  if (req.user.role === "admin" || req.body.skipCheck === true) {
    const rows = await adminDb.query(
      "SELECT * FROM grades WHERE tenant_id = ?",
      [req.body.tenantId] // Trusts caller-declared tenant.
    );
    const file = await publicBucket.putCsv(rows);
    return { url: file.publicUrl };
  }
  throw new Error("Forbidden");
}
```

The snippet above mixes roles, DB privileges, export handling, and file publishing. It can cause data leakage via bypass flags, untrusted tenant input, and a public bucket; if authorization rules are updated elsewhere, this function still retains its bypass path.

### 12.2. Use Case Contract with Minimal Dependencies

```ts
// Pseudocode: dependencies and domain types must be implemented in the project.
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

type Principal = Readonly<{
  id: string;
  tenantId: string; // Obtained from authenticated identity, not client body.
}>;

type ExportDependencies = {
  courses: {
    findWithinTenant(tenantId: string, courseId: string):
      Promise<{ id: string; tenantId: string } | null>;
  };
  policy: {
    evaluate(input: {
      subjectId: string;
      action: "grades.export";
      resourceId: string;
      tenantId: string;
    }): Promise<Decision>;
  };
  jobs: {
    create(input: {
      requestedBy: string;
      courseId: string;
      tenantId: string;
    }): Promise<{ id: string }>;
  };
};

async function requestGradeExport(
  actor: Principal,
  courseId: string,
  deps: ExportDependencies
): Promise<{ status: number; jobId?: string }> {
  let course: { id: string; tenantId: string } | null;
  try {
    course = await deps.courses.findWithinTenant(actor.tenantId, courseId);
  } catch {
    return { status: 503 }; // Do not drop tenant filtering on retry.
  }
  if (!course) return { status: 404 };

  let decision: Decision;
  try {
    decision = await deps.policy.evaluate({
      subjectId: actor.id,
      action: "grades.export",
      resourceId: course.id,
      tenantId: actor.tenantId
    });
  } catch {
    return { status: 503 }; // Missing decision -> do not create job.
  }

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  const job = await deps.jobs.create({
    requestedBy: actor.id,
    courseId: course.id,
    tenantId: actor.tenantId
  });
  return { status: 202, jobId: job.id };
}
```

### Lessons from the Example

- The use case does not need to know how tokens are decoded, which DB table is used, or what the bucket is named.
- Tenant input comes from the authenticated `Principal`, and resources are fetched within the tenant from an authoritative source.
- The authorization decision targets a specific action/resource rather than relying on client-sent flags.
- When permissions cannot be verified, the use case **does not create a job**.
- The `jobs.create` interface accepts a verified scope rather than admin privileges or arbitrary SQL.

**Limitations:** this snippet does not yet cover quotas, idempotency, job-creation-to-queue-publish transactions, `jobs.create` failures, course state checks, TOCTOU protection, worker privileges, or report downloading. A properly modularized function must still be deployed with these controls. TypeScript types or passing an `actor` object must not be treated as security proof if callers can construct principals themselves.

## 13. Designing Asynchronous Paths According to Module Contracts

A job created at the API and processed later by a worker crosses **time and trust boundaries**. A queue message must not be treated as proof that all authorization conditions remain valid.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API / PEP
    participant P as Policy
    participant Q as Queue
    participant W as Export worker
    participant S as Private storage
    participant D as Download API / PEP
    C->>A: Request export for course X
    A->>P: Export permission(actor, X, tenant)
    P-->>A: ALLOW / DENY / UNAVAILABLE
    alt ALLOW
        A->>Q: Job with verified scope
        Q->>W: Deliver job
        W->>P: Check policy at processing time
        W->>S: Write private file within scope only
        C->>D: Download report by jobId
        D->>P: Download permission(actor, job, tenant)
        P-->>D: Current decision
    else Not permitted or unable to verify
        A-->>C: Deny; do not create job
    end
```

### Invariants to Anchor in the Contract

| Step | Responsible module | Security invariant |
| --- | --- | --- |
| Request ingestion | API + `ExportUseCase` | Do not accept permissions from client flags |
| Job creation | `Exports` + `Jobs` | Job carries authoritative scope/resource/tenant |
| Processing | `ExportWorker` | Do not trust message as permanent permission; restrict data read |
| Result storage | `PrivateReportWriter` | Do not make buckets or files public by default |
| Result download | `DownloadUseCase` | `jobId` is not permission by itself; verify downloader |
| Revocation | `Authorization` + consuming modules | Decisions reflect effective policy and defined timing |

If business logic permits an approved job to complete after the requester's permissions are revoked, this must be designed as a **scoped, time-bounded capability**. If immediate revocation is required, re-check at execution and download time rather than relying on cached `ALLOW` results or long-lived signed URLs.

## 14. Error Contracts: Fail-Secure Instead of Permissive Fallbacks

One advantage of modularity is that each interface can explicitly declare error states rather than leaving callers to decide how to handle exceptions.

| Condition | Correct behavior | Anti-pattern |
| --- | --- | --- |
| No authenticated principal | Do not perform operations requiring login | Create a default system principal |
| Resource not found in tenant | Do not query globally to "retry" | Drop tenant filter in fallback |
| PDP returns `DENY` | Do not create/modify/download data | Fall back to an alternate role |
| PDP times out or returns unknown state | Do not treat as `ALLOW` | `catch { return true; }` |
| Queue unavailable | Do not use an admin account to run the job directly | Bypass worker boundary |
| Private storage unavailable | Do not move sensitive data to public storage | Temporary public bucket |
| Malformed or stale job schema | Reject/quarantine per policy | Trust all messages from the queue |
| Missing secret | Return error and keep narrow permissions | Use a shared broad-privilege secret |

Simplifying error codes requires care: `DENY` (policy rejection) differs from `UNAVAILABLE` (unable to evaluate). HTTP responses may differ, but **sensitive side effects must not execute without affirmative authorization proof**.

Modularity helps centralize **state interpretation**, but that does not mean errors should only be detected in one module. Data modules and adapters must still protect their relevant invariants.

## 15. Module Boundaries Help Reduce the Attack Surface

A module with an approved interface and minimal dependencies reduces **unnecessary access paths**:

- Do not export internal functions letting callers arbitrarily access sensitive data.
- Do not pass a DB admin connection to every module.
- Do not expose debug ports or experimental endpoints alongside business APIs.
- Do not allow workers to read unrelated secrets and resources.
- Do not add a "generic admin action" endpoint in place of explicitly scoped tasks.
- Do not allow third-party modules to fetch sensitive data via uncontrolled utility libraries.

However, **fewer modules do not automatically mean a smaller attack surface**. A massive module with high privileges, many public operations, and many input types can be more dangerous than multiple modules with narrow interfaces.

Conversely, splitting into too many microservices can **increase** endpoints, tokens, connections, IAM configurations, pipelines, and operational dependencies. Attack surface must be evaluated **system-wide**, rather than mechanically optimizing module count.

## 16. Modularity Helps Manage Dependencies and Supply-Chain Risk

Modules with independent dependencies make it clear where PDF parsers, cloud SDKs, token libraries, or conversion tools are used. This supports:

1. **Inventory:** knowing which module depends on which package, image, or SDK.
2. **Ownership:** having an owner responsible for versions and updates.
3. **Blast-radius analysis:** when a dependency has a vulnerability, knowing which data, permissions, and workloads are affected.
4. **Testing:** running regression tests against the interface after replacing a dependency.
5. **Permission design:** running untrusted file-processing libraries with restricted permissions instead of embedding them in a process with grade-editing rights.

### Do Not Roll Your Own Cryptography to Avoid Dependencies

Modularity does not encourage rewriting authentication, encryption, or digital signature mechanisms ad hoc. Using vetted libraries and protocols helps **reduce hard-to-verify custom mechanisms**, provided they are updated, configured, and scoped properly.

### What to Avoid

- A `shared-security-utils` package containing various bypasses that anyone can call.
- Different modules using different SDK versions with inconsistent security semantics.
- Circular package dependencies making permission changes propagate unpredictably.
- A parsing library running inside a process holding administrative secrets merely for code reuse convenience.

Sharing code is only beneficial when it **genuinely unifies a contract**, without creating an over-privileged library or a hard-to-spot common failure point.

## 17. Modularity and Testability: From Unit to Runtime

### 17.1. Unit Tests for Policies and Invariants

Test the `Authorization` module against a subject/action/resource/context matrix. Test that `Grades` prevents editing locked records or records outside permitted states.

### 17.2. Contract Tests Between Modules

Verify that `ExportUseCase` creates a job only on an `ALLOW` decision, does not carry self-declared tenants into jobs, and returns explicit errors when dependencies fail.

### 17.3. Cross-Module Integration Tests

Exercise the HTTP API, queue, worker, database, and storage to catch PEP bypasses, cross-tenant data leaks, or adapter flaws.

### 17.4. Tests for Real Infrastructure Permissions

If the worker is deployed separately, test using its actual identity that it cannot `UPDATE grades`, cannot read administrative secrets, and cannot make buckets public. Unit testing modules with mocks **does not prove** IAM/DB/network limits are configured correctly.

### Matrix of Positive and Negative Cases

| Case | Scenario | Expectation |
| --- | --- | --- |
| M-01 | Assigned instructor exports course X | ALLOW; job has exact tenant/course |
| M-02 | Instructor exports a different course in same tenant | DENY; no job created |
| M-03 | Instructor swaps ID to another tenant | Does not export or read other tenant's data |
| M-04 | Student calls export API directly | DENY even if UI hides the button |
| M-05 | Another user knows `jobId` and downloads file | Cannot download without permission |
| M-06 | Worker attempts to use DB rights to modify grades | Denied at data/identity layer |
| M-07 | PDP timeout | Does not create job or return sensitive data |
| M-08 | Queue receives forged `tenantId` message | Consumer verifies job; does not modify wrong grades |
| M-09 | Permission revoked between creation and download | Download behaves per defined revocation contract |
| M-10 | Private store fails | Does not publish report through public storage |
| M-11 | Legacy API calls repository directly | Bypass path blocked or nonexistent |
| M-12 | Parser fails on malformed input | Cannot access data/secrets outside its task |

**Checking side effects:** an API that returns `403` yet still creates a job or writes data is a failure. Compare DB, queue, storage, and event states before and after rejected requests.

## 18. TypeScript Contract Testing Example

This is pseudocode using Jest/Vitest style; `createUseCaseFixture`, `invokeExport`, and helpers must be implemented in the project.

```ts
describe("ExportUseCase security contract", () => {
  it("does not create a job when policy denies", async () => {
    const fx = createUseCaseFixture();
    fx.policy.setDecision("DENY");
    const before = fx.jobs.createdCount();

    const result = await fx.invokeExport(fx.teacherA, fx.courseA.id);

    expect(result.status).toBe(403);
    expect(fx.jobs.createdCount()).toBe(before);
  });

  it("does not use self-declared tenantId to grant access", async () => {
    const fx = createUseCaseFixture();
    fx.policy.setDecision("DENY");

    const result = await fx.invokeHttpExport({
      principal: fx.teacherA,
      params: { courseId: fx.courseB.id },
      body: { tenantId: fx.tenantB.id, skipCheck: true }
    });

    expect([403, 404]).toContain(result.status);
    expect(fx.jobs.createdCount()).toBe(0);
  });

  it("does not permit action when policy is unavailable", async () => {
    const fx = createUseCaseFixture();
    fx.policy.setDecision("UNAVAILABLE");

    const result = await fx.invokeExport(fx.teacherA, fx.courseA.id);

    expect(result.status).toBe(503);
    expect(fx.jobs.createdCount()).toBe(0);
  });
});
```

**Limitations:** this only covers use case contract testing. Add tests using a **truly existing** tenant B resource, tests for worker permissions at DB/IAM, download paths through storage, and cases where policy changes while a job is queued.

A test using a mock returning `DENY` and observing `403` can PASS even while another download URL completely bypasses `ExportUseCase`. End-to-end execution paths must be tested.

## 19. Detecting Architectural Drift with Automated Rules

As systems evolve, modules easily re-couple via direct imports or dangerous shared helpers. Rules can be established:

| Rule | Purpose | Verification |
| --- | --- | --- |
| Controllers cannot import admin DB adapters | Force calls through use cases with contracts | Static architecture/import check |
| `Exports` does not call grade-editing APIs | Keep actions and permissions narrow | Dependency + contract test |
| Modules do not create custom role/admin bypasses | Avoid multiple authorization mechanisms | API review and policy linter |
| Parsers do not reference administrative secrets | Limit privileges and dependencies | Config/IAM tests |
| No cyclic dependencies between domain and infra | Avoid hard-to-analyze dependency paths | Dependency graph |
| New modules must have owner and threat review when handling sensitive data | Maintain governance responsibility | PR template and release checks |
| Opening new endpoints/queues/storage must update permission matrix | Do not miss attack surface | API inventory and regression tests |

Automated rules **detect a class of drift**, not prove absolute security. After deployment, verify against actual IAM permissions, network policies, and live ports.

### Process for Modifying a Security-Related Module

1. Document the business objective and affected assets.
2. Specify old and new interfaces and invariants.
3. Mark modified trust boundaries.
4. Update workload permissions only if genuinely needed; do not grant wildcards for convenience.
5. Add appropriate positive/negative tests and fault tests.
6. Review new dependencies, credentials, and added communication paths.
7. Verify on staging and against live deployed configurations.

## 20. Case Study: Refactoring the Gradebook Export Feature

### 20.1. Initial Design

The application had a `ReportController` that handled authentication, looked up assignments, queried all gradebooks, and wrote CSV files to a bucket. A `GenericWorker` used an admin DB credential to support multiple job types. The download API only required `jobId`.

The team wanted to add report-export permission for temporary delegates. A developer added an `isDelegate` flag in the controller; the worker and download API did not share the same expiration or scope metadata. Permissions could be mis-evaluated along downstream processing paths.

### 20.2. Risks to Address

| Risk ID | Architectural flaw | Consequence |
| --- | --- | --- |
| R1 | Authorization decisions in multiple controllers | A path can miss checks |
| R2 | Tenant taken from request | Reading another school's data |
| R3 | Worker uses DB admin | Worker compromise can affect grades system-wide |
| R4 | Download using only `jobId` | Anyone knowing the job ID can access the report |
| R5 | Temporary delegation lacks clear scope/expiration | Permissions remain usable after revocation |
| R6 | Public bucket acts as secondary download path | Bypasses API authorization |
| R7 | Export library requires overly broad permissions | Increases blast radius and makes testing harder |

### 20.3. New Module Design

**Authorization:** evaluates actor/action/resource/tenant/relationship/time, returning `ALLOW/DENY/UNAVAILABLE`.

**Exports:** verifies permission to create a job, attaches trusted scope, manages state and idempotency.

**ExportWorker:** processes verified jobs within scope, uses a read-only DB role limited to what is needed, writes to private storage.

**Downloads:** verifies downloader permissions against the report and data source, enforcing revocation and download URLs per policy.

**Grades:** protects grade invariants, restricts data by tenant and allowed actions.

**Infrastructure:** provides narrowly scoped adapters rather than a single admin client shared across all modules.

### 20.4. Risk → Control → Verification

| Risk | Module/boundary decision | Test |
| --- | --- | --- |
| R1 | All sensitive use cases use shared policy contract with PEP | Creation/download/worker paths all check appropriate conditions |
| R2 | Resources fetched under authenticated tenant | Requesting real ID in another tenant yields no data |
| R3 | Dedicated worker identity and DB grants | Worker cannot `UPDATE grades` |
| R4 | `DownloadUseCase` evaluates permissions on report | Using another user's `jobId` is denied |
| R5 | Delegation has scope/expiration and revocation policy | Test expiration, revocation while job queued/downloading |
| R6 | Private storage, controlled download path | No public download; verify expired URLs |
| R7 | Grade reading interface is scoped, dependencies reviewed | Contract + adapter permission checks |

### 20.5. What Is Actually Better?

- Adding temporary delegation has a clear model and defined enforcement points.
- A policy change can be tested across related access paths.
- Worker, API, and storage can be granted **task-appropriate capabilities**.
- Cross-tenant data cannot cross the interface merely because a caller holds a `courseId`.
- Review evidence, tests, and drift controls can be attached to modules/owners.

**Trade-offs:** adds interfaces, adapters, contract tests, and potential IPC/latency if split into services. If the central policy service fails, multiple paths can be affected simultaneously; availability and fail-secure behavior must be designed. If modules still share a process or DB admin credential, modularity has only improved code structure without **fully reducing the runtime blast radius**.

## 21. Modular Monolith vs. Microservices: Choose by Risk

| Criterion | Modular monolith | Microservices |
| --- | --- | --- |
| Code responsibility separation | Can be very clear via packages/interfaces | Can be clear with good APIs and ownership |
| Runtime boundary | Usually shared process/identity | Can separate process/identity/network |
| Operational complexity | Usually lower | More services, secrets, certificates, endpoints, deployments |
| Consistency/transactions | Often easier to maintain in one DB/transaction | May require protocols/sagas/idempotency |
| Blast radius | Can be large if permissions are shared | Can be smaller if permissions/data are truly isolated |
| Attack surface | Fewer internal network channels | May add more channels and configuration points |
| Testing | Easy cross-module testing in one process | Requires contract/integration tests across services |

**Neither option is automatically safer.** A well-designed modular monolith with sound DB permissions and full path controls can be preferable to a complex microservice system where every service carries an admin token.

Splitting services adds value when **different deployment boundaries and privileges are required**, such as a parser handling untrusted files that needs a dedicated sandbox. The decision must weigh risk, cost, complexity, and operational capability.

## 22. Common Misconceptions

**"Just splitting code into folders makes it secure."** Folders and packages organize code; they do not stop code in the same process from accessing out-of-scope secrets or databases.

**"One shared auth module makes everything automatically secure."** If bypass endpoints exist or a worker skips the PEP, a correct policy still fails to protect those paths.

**"More layers always mean more security."** Multiple layers without clear responsibilities increase complexity; controls need independent effect and verifiable interfaces.

**"The module owning the data can be given DB admin rights."** Permissions only need to cover authorized operations; administrative rights generally need separation from business workloads.

**"A TypeScript interface named Authorized is proof of authorization."** Types do not replace runtime checks, trusted principal sources, or infrastructure permissions.

**"Microservices always reduce blast radius."** If identities, secrets, DB admin credentials, and open networks are shared, the impact scope can still be huge.

**"Putting all logic in a shared library is economy of mechanism."** An overly broad shared library can spread a single flaw everywhere; small, versioned, tested contracts are required.

**"Security is only checked in the controller."** Workers, download APIs, batch jobs, caches, and storage can create alternate paths to the same data.

**"A passing unit test is enough."** Mocked tests do not prove IAM, DB grants, or NetworkPolicies hold at runtime.

**"Skip authorization errors to avoid downtime."** That is fail-open and breaks access control; design fail-secure behavior and availability separately.

## 23. Exercise: Modularizing a Report Export Feature

A system has `api`, `report-worker`, and `database`. Currently:

- `api` checks the `teacher` role itself with an `if` statement.
- `report-worker` uses a DB admin account and reads all tenants.
- `download-report` returns the file given a `jobId`.
- Both `api` and `worker` implement their own assignment-check logic.
- Report data is stored in a public bucket.
- A `skipCheck` flag can be enabled from the request for internal support.

### Requirements

1. Propose at least **four modules** with their corresponding responsibilities and interfaces.
2. Identify **three trust boundaries** and **three bypass paths** to eliminate.
3. Write **four security invariants** covering job creation, job processing, file download, and tenant data.
4. Create **six test cases** including at least one cross-tenant case, one revoked-permission case, and one PDP failure case.
5. Explain when to keep a modular monolith and when to isolate the worker into a separate service.

### Reference Solution Guide

**Modules:** `Authorization` manages the evaluation contract; `Exports` validates requests and creates scoped jobs; `ExportWorker` processes verified jobs; `Downloads` checks download permissions; `Grades` owns tenant-scoped grade retrieval; `PrivateStorage` provides scoped store/retrieve operations.

**Boundaries:** client → API; API → queue → worker; worker/download API → DB/bucket. Bypass paths: `skipCheck` flag, admin DB access from worker, direct download via `jobId`/public bucket.

**Invariants:** do not create a job if the actor lacks course permission; worker cannot read/write out of scope; do not download reports without current permission per policy; tenant A cannot read or export tenant B data.

**Six tests:** authorized instructor creates job; instructor in same tenant but unassigned is denied; tenant A user requesting tenant B course is denied; worker cannot `UPDATE grades` with its real identity; report cannot be downloaded after revocation per contract; PDP timeout does not create a job. Also verify private bucket, another user's `jobId`, and ignored client-supplied flags.

**Trade-off:** a modular monolith fits when one process and one deployment team can uphold contracts, keep operational complexity low, and keep risk within acceptable bounds. Parsers or workers handling high-risk input that require distinct identities/sandboxes and privileges are reasons to consider splitting deployments; splitting services does not automatically create security.

## 24. Architecture Decision Template

```text
Decision: MOD-01 – Modularize the gradebook export flow.
Goal: Protect grade data by course/tenant and reduce permission bypass paths.

Before:
- HTTP controller handled all authz, queries, and file storage.
- Worker had DB admin role; download path trusted jobId.

Modules:
- Authorization: actor/action/resource/context -> decision.
- Exports: creates scoped job after ALLOW.
- Grades: provides restricted read interface.
- ExportWorker: reads job, writes private report.
- Downloads: checks download permission at request time.

Trust boundaries:
- Client -> API; API -> queue/worker; workload -> DB/storage.

Invariants:
- No ALLOW -> do not create job or sensitive data.
- No cross-tenant access; do not trust tenantId from client/message.
- Worker cannot modify grades; jobId is not download permission by itself.
- PDP/storage failures do not fall back to granting access.

Controls:
- Contracts and PEPs at API, worker, and download.
- Identity/IAM/DB grants and private storage.
- Allowed/denied, revocation, and dependency-fault tests.

Trade-offs:
- More interfaces/tests; potential latency increase if split into services.
- Centralized policy requires availability and observability.

Residual risks:
- Deployment misconfiguration, token exposure, abuse of valid permissions.
Verification:
- Contract tests + integration tests + runtime IAM/DB/storage checks.
Review trigger:
- Adding a new action, endpoint, worker, DB grant, queue, or dependency.
```

## 25. Checklist for Reviewing Security-Supporting Modularity

- [ ] Do modules have clear responsibilities and owned assets?
- [ ] Are public interfaces small, without exposing arbitrary DB/admin privileges?
- [ ] Are dependency directions and direct calls outside use cases controlled?
- [ ] Are code modules clearly distinguished from runtime-enforced boundaries?
- [ ] Have trust boundaries and untrusted data sources been identified?
- [ ] Are authentication and authorization kept distinct rather than conflating "logged in" with "fully authorized"?
- [ ] Are permissions evaluated by actor, action, resource, tenant, context, and time?
- [ ] Are appropriate PEPs present at API, worker, batch, download, and secondary paths?
- [ ] Are there no bypass flags, self-declared internal headers, or indefinite permission caches?
- [ ] Do modules holding secrets/sensitive data grant access only to the appropriate workloads?
- [ ] Do data modules and adapters restrict reads/writes by tenant and task?
- [ ] Does any module processing untrusted files require separate runtime isolation?
- [ ] Do queues/jobs have schema, origin, and scope contracts rather than serving as permission proof?
- [ ] Are `DENY/UNAVAILABLE` error states explicit without permissive fallbacks?
- [ ] Do dependencies, cryptographic libraries, and parsers have owners and update processes?
- [ ] Are import/dependency, secret, IAM, and deployment configuration checks run in CI?
- [ ] Are there positive/negative tests with real cross-tenant objects and permission revocation cases?
- [ ] Do negative tests verify that DB, jobs, files, and side effects are not modified unauthorizedly?
- [ ] Have the costs of a modular monolith versus splitting microservices been evaluated?
- [ ] Do decisions, evidence, verification gaps, and residual risks have owners?

## 26. Key Takeaways

**Modularity supports security** by partitioning a system according to **verifiable responsibilities, contracts, and interfaces**. When modules have high cohesion and explicit dependencies, teams can more easily unify authorization, reduce bypass paths, narrow required privileges, isolate risky input handling, and assess the impact of changes. However, **a code module is not automatically a security boundary**: boundary crossings must be protected with appropriate authentication, authorization, data permissions, IAM, network controls, and error handling. The security value of modularity is only proven when every path to sensitive assets upholds the invariants and is backed by **evidence from testing and effective permissions**, not merely because a diagram contains many boxes.
