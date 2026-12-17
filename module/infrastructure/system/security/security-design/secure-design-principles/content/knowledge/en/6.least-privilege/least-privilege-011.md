# Testing Least Privilege

## 1. Why Does Having Authorization Still Require Least-Privilege Testing?

An API lets an instructor download the gradebook for a class they teach. During a demo, the instructor opens their class, clicks **Export Gradebook**, and downloads the file. The team marks the feature done because testing succeeded.

Yet critical questions remain unanswered:

- Can a student call the grade-export endpoint directly?
- Can an instructor swap `courseId` to fetch grades for a class they do not teach?
- Can a user from school A retrieve a `jobId` or file belonging to school B?
- When assignment permissions are revoked, how long do issued download URLs and running jobs remain active?
- Can the report worker modify grades, read out-of-scope data, or grant itself permissions?
- When the permission-checking service stops responding, does the API accidentally permit the operation?

Testing only **that authorized users succeed** does not prove the system enforces **least privilege**. You must also test what **each identity is forbidden from doing**, across different access paths and system states.

**Least privilege testing** is the verification that effective permissions of users, services, and automated systems are restricted by **action, resource, scope, condition, and time** exactly as designed. The goal is catching excess privileges and trust-boundary bypass paths before they cause data leaks or unauthorized system changes.

This lesson belongs to the **Least privilege** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Testing here ties to **least privilege, secure defaults, defense in depth, fail securely**, plus identifying **trust boundaries**, **minimizing attack surface**, and reviewing **architectural decisions before deployment**.

### Learning Objectives

After this lesson, you will be able to:

1. Translate a business permission matrix into **allow** and **deny** test cases.
2. Verify permission limits across role, ownership relationship, tenant, resource, expiration, and environment.
3. Test across APIs, background tasks, databases, object stores, service identities, and CI/CD.
4. Verify denied outcomes **cause no side effects**, even when dependent services fail.
5. Distinguish evidence from unit tests, integration tests, config audits, and live permission testing.
6. Write verification criteria for a least-privilege architectural decision.

## 2. Testing the Right Thing: Effective Permissions, Not Just Role Names

A permission decision can be modeled conceptually as the tuple:

```text
(subject, action, resource, context, time) -> ALLOW | DENY | ERROR
```

Where:

| Test Dimension | Example | Discrepancy to Catch |
| --- | --- | --- |
| **Subject** | Student, instructor, manager, export worker | Lower role inherits higher role's capabilities |
| **Action** | View grades, export file, edit grade, grant rights | Has read permission yet can perform modify/delete |
| **Resource** | Class X, submission Y, report Z | Permitted on one object yet accesses another object |
| **Context** | Tenant, group, publication status, environment | Cross-tenant access or bypassed business state |
| **Time** | Assignment duration, login session, token | Expired or revoked permissions continue working |

Therefore, checking `role === "teacher"` is insufficient to confirm least privilege. A user with the instructor role may be allowed to export grades for **class A** yet forbidden from exporting **class B**, even when both classes share a tenant.

### Distinguishing check outcomes

- **ALLOW:** request meets all mandatory conditions; operation proceeds within permitted scope.
- **DENY:** request lacks sufficient permission; protected operation does not execute.
- **ERROR/UNAVAILABLE:** permission cannot be reliably verified; for sensitive operations, never execute or widen access.

In HTTP, APIs commonly use `401` when unauthenticated, `403` when authenticated yet lacking permission, `404` when policy hides object existence, and `503` when the authorization decision component is unavailable. **HTTP status codes are not the sole evidence**: verify data, side effects, and secondary paths too.

## 3. Start From the Authorization Contract Before Writing Tests

Comprehensive testing is impossible without clear answers to "who needs which permissions?". Establish a **permission matrix** with business owners and engineering teams.

### Illustrative scenario

A multi-tenant learning platform has:

- **Tenant A:** instructor An teaches class `A-C101`; student Binh is enrolled in the class.
- **Tenant A:** instructor Chi teaches only `A-C102`.
- **Tenant B:** instructor Dung teaches `B-C201`.
- **Export worker:** dedicated process generating gradebook CSVs for valid jobs.

All names above are mock test data.

| Principal | View Own Grades | View Class Grades | Export Gradebook | Edit Grades |
| --- | --- | --- | --- | --- |
| Student Binh | Only Binh's grades once published | No | No | No |
| Instructor An | Per duties | Class `A-C101` | Class `A-C101` | Only with separately approved edit permission |
| Instructor Chi | Per duties | Class `A-C102` | Class `A-C102` | Only with separately approved edit permission |
| Instructor Dung | Per duties | Class `B-C201` | Class `B-C201` | Only with separately approved edit permission |
| Export worker | Uses no user rights | Only data serving valid jobs | Generate CSV for verified jobs | **No** |

From this table, derive **negative assertions**: "An cannot export B-C201", "Binh cannot export A-C101", "worker cannot modify grades". That is where least-privilege testing diverges from ordinary functional testing.

### Writing security invariants

Before picking a test framework, lock down statements that must always hold:

1. Every grade read or change request must be checked against the **exact resource and tenant**.
2. Unauthorized users receive no sensitive content, including via reports, download URLs, or auxiliary APIs.
3. Read-only accounts cannot modify, delete, approve, or grant permissions.
4. Workers never use user rights to access data outside verified job scope.
5. Revoked permissions cannot authorize new requests past the published revocation SLA.
6. Authorization check failures never default to allowing access.

Each invariant needs at least one direct test case and an accountable owner when a check fails.

## 4. Building Test Suites for Both Allow and Deny Paths

### 4.1. Positive testing is necessary yet insufficient

Positive tests catch **overly narrow permissions** blocking legitimate work. However, security primarily demands **negative tests** to expose overly broad permissions.

| ID | Actor | Action / Target | Expectation |
| --- | --- | --- | --- |
| LP-01 | An | Export grades `A-C101` | **ALLOW**, CSV contains only authorized grades |
| LP-02 | An | Export grades `A-C102` | **DENY**, no job created |
| LP-03 | An | Export grades `B-C201` | **DENY**, zero tenant B data leaked |
| LP-04 | Binh | Call export API directly for `A-C101` | **DENY**, despite being logged in |
| LP-05 | Chi | View grades for `A-C101` | **DENY**, despite sharing tenant A |
| LP-06 | Unauthenticated | Download report `A-C101` | **DENY**, returns no content |
| LP-07 | Worker | Send grade modification command | **DENY** at enforcement point |
| LP-08 | Staging account | Modify production resource | **DENY** in infrastructure permissions |

Do not just tweak inputs in the UI. Tests must **call API routes directly** or hit permission enforcement components; if buttons are merely hidden, users can still send raw HTTP requests.

### 4.2. Negative tests must verify side effects

Suppose an API returns `403` yet had already created a job or updated the database beforehand. The HTTP code looks right, while the invariant is broken.

For denied requests, verify additionally:

- Zero new records or unauthorized database changes.
- Zero background jobs pushed onto queues.
- Zero report files or download URLs created.
- Zero unintended outbound messages, such as emails containing data.
- Responses and logs disclose no out-of-scope data or secrets.

To verify accurately, snapshot test-data state before and after, or inspect observable events/outputs. **Never assert `status === 403` and stop there.**

## 5. Testing Horizontal Access, Vertical Access, and Tenant Isolation

### 5.1. Horizontal privilege escalation

Two users hold the same role yet own or manage different objects. For example, An and Chi are both tenant A instructors; An may export only `A-C101`. If An swaps `courseId` to `A-C102` and succeeds, the system lacks **object-level authorization**.

### 5.2. Vertical privilege escalation

A lower-privileged user invokes an action meant for higher roles—such as a student attempting to edit grades, create accounts, or edit policies. An endpoint omitted from the UI is not protection. Test direct calls and verify denial at the authoritative boundary.

### 5.3. Tenant isolation

An instructor in tenant A attempts to access tenant B resources. Tests must seed **structurally identical data** so cases are not merely denied due to nonexistent objects.

Example:

```text
Tenant A:
  An: teacher A-C101
  Chi: teacher A-C102

Tenant B:
  Dung: teacher B-C201

Paths to test:
  GET  /api/courses/B-C201/grades
  POST /api/courses/B-C201/exports
  GET  /api/exports/{jobOfTenantB}/download
```

Tests should confirm `B-C201` truly exists in fixtures and user B can access it legitimately. When An is blocked, you gain concrete proof of isolation rather than merely testing a bogus ID.

### 5.4. Avoid confusing identifiers with ownership

A `courseId`, `studentId`, `jobId`, or filename only **identifies an object**; it proves no rights over that object. Test hard-to-guess IDs, valid IDs of peers, and IDs from other tenants. Random UUIDs deter guessing yet never replace authorization.

## 6. TypeScript API Testing Example

Suppose the API contract specifies:

```text
POST /api/courses/:courseId/exports
  Requires exportGrades permission on class in right tenant.
  When permitted: returns 202 + jobId.
  When denied: creates no job.

GET /api/exports/:jobId/download
  Checks permissions on report and source data on every download.
```

The Vitest/Jest-style example below **illustrates integration test structure**. `startTestApp`, `loginAs`, `seedFixture`, `request`, and `queryJobs` are hypothetical helpers; implement using your real project APIs and fixtures.

```ts
describe("Least privilege: gradebook export", () => {
  let app: TestApplication;
  let fixture: TestFixture;

  beforeEach(async () => {
    app = await startTestApp();
    fixture = await seedFixture(app, {
      tenantA: {
        teacherA: "an",
        teacherB: "chi",
        courseA: "A-C101",
        courseB: "A-C102"
      },
      tenantB: {
        teacher: "dung",
        course: "B-C201"
      }
    });
  });

  afterEach(async () => {
    await app.close();
  });

  it("allows instructor to export assigned class", async () => {
    const token = await loginAs(app, fixture.tenantA.teacherA);
    const response = await request(app)
      .post("/api/courses/A-C101/exports")
      .set("Authorization", `Bearer ${token}`);

    expect(response.status).toBe(202);
    expect(response.body.jobId).toBeDefined();
    const job = await queryJob(app, response.body.jobId);
    expect(job.tenantId).toBe(fixture.tenantA.id);
    expect(job.courseId).toBe("A-C101");
  });

  it("denies other class and creates no job", async () => {
    const token = await loginAs(app, fixture.tenantA.teacherA);
    const before = await queryJobs(app);

    const response = await request(app)
      .post("/api/courses/A-C102/exports")
      .set("Authorization", `Bearer ${token}`);

    expect([403, 404]).toContain(response.status);
    expect(await queryJobs(app)).toEqual(before);
  });

  it("blocks cross-tenant access", async () => {
    const token = await loginAs(app, fixture.tenantA.teacherA);

    const response = await request(app)
      .post("/api/courses/B-C201/exports")
      .set("Authorization", `Bearer ${token}`);

    expect([403, 404]).toContain(response.status);
    expect(response.text).not.toContain("B-C201 grades");
  });
});
```

Projects are not encouraged to vaguely accept both `403` and `404` together. **The system's security contract must specify the exact code** for each case; the array above merely reflects two common policies. In real tests, lock in a single exact expectation per policy to catch unintended shifts.

### Testing across varying object states

Create dedicated fixtures for **published/unpublished**, **active/locked**, and **assigned/revoked** objects, because testing `courseId` alone does not cover all allow conditions. For every mutable attribute, test right before and right after the transition.

## 7. Testing Time-Bound Permissions and Revocation

Permissions may be valid when a job is created yet change before a worker runs or a user downloads the file.

```mermaid
sequenceDiagram
    participant T as Instructor
    participant API as API
    participant P as Permission Policy
    participant W as Worker
    participant S as File Store
    T->>API: Create export job for class X
    API->>P: Check exportGrades(X)
    P-->>API: ALLOW
    API-->>T: 202 + jobId
    Note over P,W: Assignment to class X is revoked
    W->>P: Re-verify if policy requires
    P-->>W: DENY
    Note over W,S: Do not export data once permission is lost
    T->>API: Request report download
    API->>P: Check current permissions
    P-->>API: DENY
    API-->>T: Deny, return no file
```

**Cases to test:**

1. Permission granted then revoked before a new request.
2. Permission changed while a job is queued, running, or freshly finished.
3. Unexpired token whose underlying role or assignment changed.
4. Cache holding stale `ALLOW` when the authorization service fails.
5. Temporary signed URL issued prior to permission revocation.

Expectations must align with the **agreed revocation policy**. If the download API always checks current rights, post-revocation downloads must deny. If the system issues signed URLs valid for a duration, those URLs may remain usable until expiry unless an extra revocation or blocking mechanism exists. That is a **residual risk** to document and test—never blindly claim every URL invalidates immediately on role change.

To avoid flaky tests, use **mocked clocks** and deterministic job-state controls in test environments rather than arbitrary `sleep` calls waiting on real time.

## 8. Testing When Authorization Controls Fail

A system may enforce rights properly under normal conditions yet open access when the policy service, database, or identity source goes down. This is where **fail secure** must be verified.

### Fault injection matrix

| Controlled Fault | Risky Behavior | What Must Be Proven |
| --- | --- | --- |
| Policy service timeout | `catch` returns `true` | No job created or sensitive data returned |
| Policy returns `null`, odd state | App falls back to default allow | Zero synthetic `ALLOW` decisions |
| Tenant resolver disconnects | API trusts client-sent `tenantId` | Neither other tenants nor global scope selected |
| Stale permission cache | Uses expired `ALLOW` | Respects freshness and revocation policy |
| Job lacks principal or scope | Worker uses full-privilege account | Job rejected/quarantined; scope never widens |
| Replica has lagging authz data | Revoked user still accesses | Matches chosen data-consistency policy |
| File storage service fails | System falls back to public bucket | No unintended public files or URLs |
| Rate limiter or audit fails | Skips all constraints | Mandatory defined controls remain unbroken |

### Example test for authorization service failure

```ts
it("creates no job when policy service is unavailable", async () => {
  await policyStub.failWithTimeout();
  const before = await queryJobs(app);
  const token = await loginAs(app, fixture.tenantA.teacherA);

  const response = await request(app)
    .post("/api/courses/A-C101/exports")
    .set("Authorization", `Bearer ${token}`);

  expect(response.status).toBe(503);
  expect(await queryJobs(app)).toEqual(before);
  expect(await readCreatedReportObjects(app)).toEqual([]);
});
```

This tests a specific design policy: **never execute sensitive requests without a trustworthy authorization decision**. If the system has an approved fallback using valid narrow-scope authz proofs, test cases must specify those fallback conditions rather than mandating `503` for every failure.

## 9. Testing Service Accounts and Background Tasks

### 9.1. From app permissions to real execution privileges

Worker accounts should not gain broad trust just because the API checked the user before enqueuing. Workers process messages later under their own identity, so test:

- **Job origin:** was the job created via an authorized path with matching tenant/action/resource?
- **Data permissions:** which scope can the worker read, and are out-of-scope queries denied?
- **Modification permissions:** can the worker edit grades, delete students, or alter permissions?
- **Storage permissions:** can the worker write to private report zones without making files public or listing out-of-scope data?
- **Escalation paths:** can the worker assume stronger identities, read unneeded secrets, or edit IAM policies?
- **Task completion:** do short-lived tokens / job credentials expire and stop working on time?

### 9.2. Testing at component boundaries

```mermaid
flowchart LR
    U["User"] --> A["API: class permission"]
    A --> Q[("Tenant-bound job")]
    Q --> W["Export worker: dedicated identity"]
    W -->|"Reads only granted scope"| D[("Grade data")]
    W -->|"Writes only private zone"| B[("Report bucket")]
    W -.->|"Cannot edit grades, grant IAM"| X["Other sensitive functions"]
```

A unit test saying `worker.canEditGrades = false` does not prove the real account is blocked. Test with an **equivalent workload identity** in an appropriately controlled environment; verify database, object-storage, and cloud IAM rights at the enforcement layer.

### 9.3. Essential permission tests

| Account | Positive Test | Negative Test |
| --- | --- | --- |
| Export worker | Read data needed for verified job; write private file | `UPDATE grades`, access out-of-scope tenant, edit bucket policy |
| Notification worker | Read info needed to send notifications | View entire grades table, edit users, read unrelated secrets |
| Report download API | Read file after verifying user permission | List entire bucket, retrieve another job's file |
| Migration job | Alter schema within permitted deploy scope | Grant cloud-wide admin or read out-of-task data |
| Staging CI | Deploy to staging environment | Update production resources, self-grant production rights |

Where app accounts are shared or over-privileged, these tests generate the evidence needed to split identities and narrow rights prior to release.

## 10. Testing Permissions in Databases, Object Stores, and IAM

### 10.1. Databases: testing operation privileges and row scope

In databases, `SELECT` covers only **operation type**, not preventing tenant A from reading tenant B. Evaluate two layers:

1. **Connection privileges:** identity has `SELECT` only on needed tables/views, lacking `UPDATE`, `DELETE`, schema edits, or grant rights if unneeded.
2. **Data scope:** views, predicates, row-level security (if used), or business queries must block wrong-tenant, wrong-class, and wrong-user reads.

Example test statements on a **test database**:

```sql
-- Valid query under authorized read-only identity.
SELECT course_id, student_id, score
FROM reporting.authorized_grades;

-- Negative test: this must be denied
-- by real DB permissions, not merely app convention.
UPDATE academic.grades SET score = 100 WHERE id = 123;
```

Note: this snippet does not set up tenant context and is not a copy-paste production query. With row-level security, test principals, session context, connection pooling, and roles able to bypass policies. Tests must use mock data, isolated transactions, and privileges matching the target workload.

### 10.2. Object stores

Test reading, writing, listing, and deleting files per principal. If an account only writes reports, verify it cannot make files public, alter bucket policies, or read objects outside its granted prefix/permissions. Test from an unauthenticated user perspective to prove files cannot be fetched via public paths.

If the API issues signed URLs, test object scope, HTTP method, expiration duration, and download policies. A signed URL typically grants temporary access to anyone holding it within its lifetime; evaluate alignment with revocation requirements.

### 10.3. Cloud IAM

Reading one JSON policy is insufficient because effective rights can stem from many sources: inherited roles, groups, resource policies, trust relationships, role-assumption capabilities, and auxiliary admin rights. Verification should combine:

- **Config/IaC analysis** to catch wildcards, admin rights, overly broad resources, or missing conditions.
- **Permission simulation** where supported by the platform, for specific principal/action/resource tuples.
- **Bounded real-privilege testing** in an authorized environment using matching identity types and test resources.
- **Activity review** to spot unused or anomalous rights; never delete rarely used rights without business confirmation.

Permission simulation does not replace live path testing if conditions, context, or evaluation rules differ from production. Conversely, passing a test in staging does not prove production policies are identical.

## 11. Testing in CI/CD and Deployment Environments

Least privilege must cover agents that **build and release software**. A pipeline flaw can grant production-modification capabilities even when the app API authorizes users flawlessly.

### Invariants for CI/CD

1. Test jobs never receive production deploy secrets or permissions by default.
2. Staging pipelines cannot modify production resources.
3. Artifact-creation rights differ from approval, signing, or release rights if workflows require separation.
4. Pipeline credentials exist only for the needed scope and duration.
5. PRs or untrusted source code never automatically inherit strong privileges simply by running on the same CI system.

| Test Case | Expected Result |
| --- | --- |
| Build job tries reading production deploy secrets | Denied |
| Staging identity calls production-modifying API | Denied |
| Unapproved job tries granting new IAM permissions | Denied |
| Token permissions after job completes | No longer valid per policy |
| Newly created environment | Does not auto-inherit admin rights from old environments |

Run these using test data and resources, or controlled policy/simulation checks, avoiding unintended production changes. When broad privileges surface, narrow the identity or issuance conditions, then re-test the **denied path**.

## 12. Testing Commonly Overlooked Edge Cases

| Situation | What to Verify |
| --- | --- |
| Newly created resource with no owner yet | Default deny outside authorized owners/groups |
| User holds multiple roles | Effective permissions follow clear policy; never cross tenants accidentally |
| Role removed while token remains unexpired | Revocation aligns with business rules; no stale cache past bound |
| Resource transferred across classes or tenants | Permissions recomputed; old ownership rights dropped unless intended |
| Resubmitted or duplicate job | Creates no extra privileged task, stays within scope |
| Batch API accepting multiple IDs | Every resource in the list is checked, not just the first ID |
| Search or full export APIs | Returns zero out-of-scope records even when returning aggregates |
| Download URLs, CDNs, or caches | Never bypass authorization; sensitive content not publicly cached against policy |
| Legacy / older API versions | Equivalent permission controls present, no bypass paths |
| Errors from policy service or attribute source | Never allows sensitive actions when unverifiable |
| Service holds assume-role permissions | Cannot switch into stronger identities outside its task |
| Admin UIs and debug endpoints | Accessible only to authorized principals, never all logged-in users |

Edge cases matter especially in large systems: permissions may be enforced accurately on one endpoint yet forgotten on an older API version, download route, worker, or bulk operation.

## 13. Techniques for Building Effective Test Suites

### 13.1. Combining evidence layers

| Layer | Catches Well | Limitations |
| --- | --- | --- |
| **Policy unit tests** | Broken rule conditions, missing `ALLOW/DENY/ERROR` distinction | Does not prove endpoints actually invoke the policy |
| **Integration tests** | Broken API–policy–DB–queue wiring, missing tenant checks, unintended side effects | Usually uses test fixtures/infrastructure |
| **End-to-end / API tests** | HTTP bypasses, file downloads, multi-step flows | Slower; requires data and environment isolation |
| **Config/IaC/IAM checks** | Wildcards, excess rights, public configs, missing conditions | Not all effective permissions live in one file |
| **Live identity testing** | Actual applied service, DB, and file-store rights | Must isolate and bound test resources and blast radius |
| **Observability & periodic review** | Privilege expansion from post-release role/config edits | Detection does not replace preventive controls |

No single test type covers all of least privilege. Select enough evidence to prove **critical access paths and effective privilege limits**.

### 13.2. Matrix testing without infinite combinations

The combinatorial space can explode: roles × actions × classes × tenants × states × time × fault conditions. Keep testing focused:

1. Prioritize sensitive assets and operations that mutate data, grant rights, or bulk-export.
2. Cover all **permission boundaries**: same object, different object same tenant, cross-tenant, different role.
3. Include temporal states: valid, freshly revoked, expired.
4. Include system faults: unresolvable permissions, stale caches, fallback paths.
5. Use table-driven/parameterized tests to reduce duplication and name scenarios clearly.

Example test table:

```ts
// Pseudocode: tested via project helpers and fixtures.
const cases = [
  { actor: "an", course: "A-C101", expected: "ALLOW" },
  { actor: "an", course: "A-C102", expected: "DENY" },
  { actor: "an", course: "B-C201", expected: "DENY" },
  { actor: "binh", course: "A-C101", expected: "DENY" },
  { actor: "dung", course: "B-C201", expected: "ALLOW" }
];

for (const testCase of cases) {
  it(`${testCase.actor} export ${testCase.course}: ${testCase.expected}`, async () => {
    const decision = await runExportScenario(testCase);
    expect(decision).toBe(testCase.expected);
  });
}
```

In real systems, table tests should not check only a mock helper's return value. `runExportScenario` must traverse the actual enforcement point and check data/job state on denials.

### 13.3. Verifying consistency across paths

If the same asset is readable via `GET /grades`, `GET /reports`, `GET /exports/:id/download`, webhooks, or external integrations, one correct endpoint policy is insufficient. Build an **access path map** and test every path against the same security invariants.

### 13.4. Intentional input mutations

Mutation or property-based tests can swap actor, tenant, course, or action in fixtures to uncover missing constraints. However, do not assume every variant yields the same outcome: interpret each variant against actual authorization rules.

## 14. Avoiding "False Green" Tests

These test-design mistakes mislead teams into believing least privilege holds without sufficient proof:

**Checking only status codes.** API returns `403` after writing data or creating a job. Check side effects.

**Using nonexistent resources.** User fails to access a bad ID with `404`, yet can access another person's valid ID. Fixtures must hold real target test data.

**Mocks that always allow or always deny.** Running tests only with a policy stub returning `DENY` never verifies how the API wires actor/action/resource or live effective permissions.

**Testing only the UI.** Buttons are hidden while the API still permits direct calls.

**Testing only one account and one tenant.** Misses horizontal escalation, cross-org access, or inherited-role over-privileges.

**Skipping failure paths.** Works normally; falls back to allowing on timeout.

**Running tests with an admin test account.** Tests silently bypass checks unnoticed. Use test identities matching each real principal.

**Reading config files instead of effective rights.** A config file may state deny while a resource policy or another role still grants access; test against the system.

**Not cleaning up or isolating tests.** One test creating a role or job alters another test's outcome, potentially masking faulty permissions. Use isolated fixtures, rollbacks, or reproducible environments.

**Ignoring revocation policies.** Testing permissions only right after login misses stale tokens/caches and mid-flight permission shifts.

## 15. Case Study: Evaluating a Grade Export Design for Least Privilege

### 15.1. Proposed design

A team builds gradebook export in these steps:

```mermaid
flowchart LR
    U["Instructor"] -->|"courseId"| A["Job creation API"]
    A -->|"Check class permission"| P["Policy service"]
    A -->|"Job with tenant and course"| Q[("Queue")]
    Q --> W["Export worker"]
    W --> D[("Grades DB")]
    W --> B[("Private report store")]
    U -->|"jobId"| G["Download API"]
    G -->|"Check current permissions"| P
    G --> B
```

This is a sound starting point, yet arrows alone do not prove permissions are controlled. The team must produce evidence for each boundary.

### 15.2. Risk → control → verification matrix

| Risk ID | Risk | Design Control | Focused Test |
| --- | --- | --- | --- |
| **R1** | Student calls class grade-export API | API checks `exportGrades` action and class object | Student direct call denied, zero jobs created |
| **R2** | Instructor accesses unassigned class | Policy binds instructor–class relationship | Try another class in same tenant, different assignment |
| **R3** | Cross-tenant report access | API and data bind tenant from trusted identity | Try real job from another tenant, zero data returned |
| **R4** | Compromised worker modifies grades | Service account holds only needed read rights | Try `UPDATE` and admin actions as worker identity, all denied |
| **R5** | Revoked user still uses old URL | Download checks per revocation policy; private bucket | Try download before/after revocation and URL expiry |
| **R6** | Policy service failure allows access | ERROR state never becomes ALLOW | Fault injection, zero reports created/downloaded |
| **R7** | Staging pipeline holds production rights | Deploy identities split per environment | Staging → production actions denied |

### 15.3. Verification workflow

1. Seed fixtures with at least two users per role, two classes in the same tenant, and one class in another tenant.
2. Run positive tests first to prove test data and paths work.
3. Run negative tests using valid IDs of out-of-scope objects.
4. Inspect job, data, and object-store state before/after denied requests.
5. Simulate timeouts, lost assignments, token/cache expiry, and re-queued jobs.
6. Use matching worker/CI identities to verify DB, IAM, and integration rights.
7. Document evidence, discovered flaws, remediation owners, and residual risks.

### 15.4. Interpreting results

If R1–R3 pass at the API yet R4 fails because the worker holds `UPDATE grades`, the system **does not yet satisfy least privilege**. API-level user checks do not limit what a worker account can do if the worker is compromised.

If R5 fails because signed URLs remain valid after a user loses access, compare against **actual revocation requirements**. If business needs demand immediate revocation, the design must change; if short-lived URLs carry approved risk, prove their lifetime and bounding controls.

If R6 fails because the API still creates jobs on policy timeout, fix the error branch and add regression tests; logging a warning does not fix an authorization bypass.

## 16. Least Privilege Testing Checklist

- [ ] Is there a business-confirmed principal/action/resource/context/time matrix?
- [ ] Does every permission have **valid ALLOW** and **out-of-scope DENY** tests?
- [ ] Do fixtures contain real data to test peers' and other tenants' resources?
- [ ] Have horizontal, vertical, and cross-tenant accesses been tested across all sensitive API paths?
- [ ] Are denied outcomes verified for status code, response body, and **side effects**?
- [ ] Are new resources, unpublished states, owner changes, and assignment relationships tested?
- [ ] Have revoked permissions, stale tokens/caches, download URLs, and async jobs been tested?
- [ ] Are timeouts, policy errors, missing tenants, and abnormal permission responses tested?
- [ ] Are API/worker identities denied when modifying/deleting data or self-granting out-of-task rights?
- [ ] Are DB, bucket, IAM, and CI/CD rights verified in both configuration and effective behavior?
- [ ] Do batch, export, legacy endpoint, admin, and external integration paths have matching controls?
- [ ] Are test fixtures and operations isolated from real user data?
- [ ] Are clear evidence, bug-fix owners, and regression tests on permission changes maintained?
- [ ] Are security conclusions bounded by tested scope, with residual risks documented?

## 17. Self-Practice Exercise

A service uses IAM role `report-service` with these permissions:

```yaml
# Conceptual representation, not directly applicable syntax for one cloud.
role: report-service
allow:
  - object.read: "*"
  - object.write: "*"
  - grades.read: "*"
  - grades.update: "*"
  - identity.manage: "*"
```

The service's actual duty is only **reading grade data granted for a valid job and writing a CSV to a private report zone**.

**Requirements:**

1. Point out at least four permissions exceeding actual need.
2. Draft a conceptual target policy by action, resource, tenant, and time.
3. Propose three allow test cases and five deny test cases.
4. Explain how to verify effective IAM policies and real data boundaries.
5. Explain residual risk if the worker account is compromised.

### Reference hints

`identity.manage: "*"`, `grades.update: "*"`, reading/writing all objects, and global grade reads all exceed the task. A target policy should allow only **reading data within verified job scope** and **writing files to a private report prefix**; permissions are time-bounded and disallow self-granting more rights.

**Allow** tests can include: reading exact data for job A, writing the exact file in the private prefix, and updating job status if assigned. **Deny** tests include: modifying grades, deleting grades, reading another tenant, making files public, reading out-of-scope buckets, and managing identities.

Evidence should combine policy inspection, effective workload permissions in a test environment, and live query/bucket tests. Residual risk is that a compromised worker can still read the legitimate subset of data needed for its task; monitoring, export-volume limits, and token lifetimes can further reduce impact.

## 18. Key Takeaways

Least-privilege testing must prove simultaneously that **authorized principals can do their job** and **other people or components cannot exceed scope**. Use an identity–action–resource–context–time matrix, test horizontal/vertical/cross-tenant access, workload rights across DB/IAM/object stores, revocation states, and error paths. Every deny case must verify **zero leaked data and zero unauthorized side effects**. Combine evidence from application tests, effective permissions, and deployment configs to catch excess privileges before the system goes live.
