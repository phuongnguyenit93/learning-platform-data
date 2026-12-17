# What is Least Privilege?

## 1. Why is "granting only necessary permissions" a design decision?

A learning platform has three user groups: students, instructors, and administrators. To quickly implement the grade-viewing feature, the development team grants every logged-in account read access to the `grades` table. The UI only displays the current user's grades, so basic functional tests all pass.

However, if a student calls the API directly with another person's `studentId`, they can retrieve grades outside their authorized scope. If the notification service also uses a database account with read and modify permissions on the entire grades table, when that service is compromised, an attacker can cause far greater impact than the notification task warrants.

Both cases are different, yet share one root cause: **granted permissions are broader than actual needs**.

**Least privilege** requires each identity or component to hold only **the permissions needed**, on **the right resources**, to perform **assigned actions**, within **the appropriate context and time window**. By default, there are no permissions, and any additional permission must have a clear justification.

This is a principle of **secure design**: limiting the paths a user or component can take to reach assets, and reducing the impact when an account is exposed, software has a bug, or a component is hijacked. This lesson belongs to the **Least privilege** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, alongside related principles such as **secure defaults**, **defense in depth**, **fail securely**, **trust boundaries**, and **attack surface minimization**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain least privilege and distinguish it from authentication, authorization, separation of duties, and "simply being logged in".
2. Analyze permissions along **who – does what – on which resource – within what scope – when**.
3. Identify excessive permissions across users, APIs, service identities, databases, infrastructure, and pipelines.
4. Design minimal privilege assignment with RBAC, ABAC, object-level authorization, temporary permissions, and default deny.
5. Propose testing, monitoring, and reviews to prevent permission expansion over time.

## 2. Precise Definition: Minimal in Permissions, Scope, and Time

A concise statement is:

> An actor is only allowed to perform the operations necessary for approved work, on the right objects, within the right scope, and for the required duration.

In practice, there are at least five dimensions to restrict:

| Dimension | Design Question | Example |
| --- | --- | --- |
| **Subject / Principal** | Who or which component uses the permission? | Instructor A; report export worker; deployment account |
| **Action** | Allowed to read, create, update, delete, grant permissions, or administer? | `grades:read` but not `grades:write` |
| **Resource** | Which object is allowed to be operated on? | Only class X, not all classes |
| **Context / Scope** | Which tenant, organization, environment, or business state does it belong to? | Only school A's data, within classes currently assigned |
| **Time** | How long is the permission valid and when is it revoked? | Report export permission while the instructor is assigned |

An authorization decision can be expressed conceptually:

```text
ALLOW if and only if:
  subject is authenticated
  AND action is within granted permissions
  AND resource belongs to the allowed scope
  AND business/context conditions are satisfied
  AND permission is still valid
Otherwise: DENY
```

This is an interpretation of the requirement; actual implementations must also handle situations where permissions cannot be verified, policies change, and dependencies fail. For sensitive operations, **inability to verify permissions is not equivalent to `ALLOW`**.

### "Minimal" does not mean "as little as possible at all costs"

If an instructor account cannot view grades for the class they teach, the system fails to fulfill its mission. Least privilege means granting **enough permissions to complete legitimate work**, while removing the excess. Overly narrow permissions can push staff to find workarounds (such as sharing an admin account), creating new risks.

Therefore, you must start from **identified business needs**, then design specific permissions with a mechanism to request additional permissions when genuinely necessary.

## 3. What Risks Does Least Privilege Solve?

### 3.1. Reduce blast radius when an identity is exposed

Suppose the email-sending service's token is leaked. If the token only allows sending templated emails and reading the notification queue, an unauthorized actor cannot use it to update grades or delete users. If the token has system-wide admin permissions, the same initial incident can lead to severe damage.

The scope of consequences from a compromised component is often called the **blast radius**. Least privilege does not guarantee preventing initial intrusion, but it limits what an attacker can do afterward.

### 3.2. Reduce unauthorized access caused by application bugs

A bug that skips a permission check in an API can expose data. If the data layer and service identity are bound to an appropriate scope, the impact of the bug can be narrowed. This is an application of **defense in depth**, even though database controls do not replace business authorization checks at the API.

### 3.3. Prevent privileges from growing over time

Permissions are often granted to resolve a short-term need and not revoked afterward. After several months, an account can accumulate access to old projects, other environments, or no longer relevant data. This phenomenon is called **privilege creep**. Least privilege must be maintained through periodic reviews and revocation, not applied only at account creation.

### 3.4. Limit accidental operations and unintended changes

Excessive permissions are not only useful to attackers. An engineer intending to view logs who has permission to delete production data can accidentally cause an outage. Separating read, write, deploy, approve, and administer permissions helps reduce operational errors.

### 3.5. Protect boundaries between organizations

In a multi-tenant platform, a valid account belonging to school A must not read school B's resources by default. Even when tenants share the same API and database, permissions must still be tied to actual ownership scope.

| Risk | Overly Broad Permission | How to Restrict |
| --- | --- | --- |
| Student views others' grades | Everyone logged in has `grades:read_all` | Permission to view only one's own grades, after publication |
| Instructor exports another class's grades | `exportGrades` on any `courseId` | Only classes still assigned and within the right tenant |
| Buggy worker modifies grades | Worker has both read and modify grade permissions | Only read permission for required export data and write reports |
| CI token is leaked | Token has admin permissions across the entire cloud | Deployment identity scoped by environment, resource, and task |
| Staff leaves project yet still views data | Static permissions with no expiration or not revoked | Revoke on role change and conduct periodic reviews |

## 4. Distinguishing Authentication, Authorization, and Least Privilege

These three related concepts answer different questions:

- **Authentication:** Who is making the request? For example, verifying a session, password, MFA, or token.
- **Authorization:** Is that identity allowed to perform the action on the specific resource?
- **Least privilege:** Which permissions should be granted and enforced to meet the need with the smallest appropriate scope?

For example, authentication identifies the caller as instructor A. Authorization checks whether A has `exportGrades` permission on class X. Least privilege requires that A is granted this permission only while still assigned to X, does not automatically inherit it for class Y, and does not include permission to modify grades.

**MFA does not replace least privilege.** MFA reduces certain account-takeover risks; an account with strong authentication that holds overly broad permissions can still cause heavy damage if abused or operated by mistake.

**RBAC does not automatically guarantee least privilege.** A role named `teacher` that has `read_all_grades` across every tenant still exceeds actual needs. You must examine the **content, objects, and scope** of permissions, not just the role name.

## 5. Designing User Permissions: From Roles to Objects

### 5.1. Build a permission matrix before writing APIs

Suppose the system has the actions `viewOwnGrade`, `viewClassGrades`, `exportClassGrades`, and `editGrades`.

| Subject | Individual Grades | View Entire Class Grades | Export Gradebook | Edit Grades |
| --- | --- | --- | --- | --- |
| Student | **Own** grades once published | No | No | No |
| Instructor | Within assigned class scope | Currently assigned classes | Currently assigned classes | Only when business rules allow, within granted scope |
| Academic Manager | Within managed unit | Classes in granted unit | Per approved task | No by default |
| Notification Service | Minimal data to send notifications | No | No | No |

A cell saying "yes" is not enough. You must specify **yes for which resources**, based on which relationship, and when the permission expires. The matrix helps state requirements, while the API still needs to enforce conditions per resource.

### 5.2. RBAC, ABAC, and Relationship-Based Access

These models can complement one another:

| Model | Decision Basis | Strengths | Things to Watch |
| --- | --- | --- | --- |
| **RBAC** (Role-Based Access Control) | Roles are assigned sets of permissions | Easy to express task-based permissions like `teacher`, `student` | Overly broad roles or role proliferation can be hard to manage |
| **ABAC** (Attribute-Based Access Control) | Evaluates attributes of user, object, and context | Expresses tenant, state, organization, time, and granular conditions | Must ensure attributes come from trusted sources and policies are verifiable |
| **Relationship-based access** | Permission depends on relationship between user and object | Fits "instructor currently teaching class X" | Must maintain accurate relationships as assignments change |

For example, combining role and relationship:

```text
Allow exportGrades(actor, course) when:
  actor.role = TEACHER
  AND actor.tenantId = course.tenantId
  AND actor is currently assigned to teach course
  AND assignment status is active
```

The `courseId` sent by the caller only identifies the resource. Role, tenant, and assignment must be verified from authoritative server-side context and data; never trust self-asserted `role=teacher` or `tenantId=A` values in a request.

### 5.3. Distinguishing Vertical and Horizontal Privilege Escalation

- **Vertical privilege escalation:** a student performs an action reserved for administrators, such as creating accounts or modifying permission policies.
- **Horizontal privilege escalation:** a student views another student's data, or an instructor views another class's data despite having the same role type.

Blocking vertical escalation with role checks while skipping resource conditions still leaves horizontal flaws open. Least privilege must cover both.

## 6. From Principle to API Enforcement

### 6.1. Error-prone example

```ts
// COUNTEREXAMPLE — checking login alone is not enough.
app.get("/api/courses/:courseId/grades", requireLogin, async (req, res) => {
  const grades = await gradeRepo.findByCourseId(req.params.courseId);
  return res.json(grades);
});
```

This API does not verify that the caller has permission to read the corresponding class's grades. If the client changes `courseId`, access can exceed scope.

### 6.2. Design example with resource-level authorization

```ts
// Illustrative pseudocode; functions, types, and error handling depend on the real app.
app.get("/api/courses/:courseId/grades", requireLogin, async (req, res) => {
  const actor = req.authenticatedPrincipal;

  // Tenant comes from the authenticated identity, not from query/body.
  const course = await courseRepo.findInTenant(
    req.params.courseId,
    actor.tenantId
  );
  if (!course) return res.sendStatus(404);

  const decision = await policy.evaluate({
    actor,
    action: "viewClassGrades",
    resource: course
  });

  if (decision === "DENY") return res.sendStatus(403);
  if (decision !== "ALLOW") return res.sendStatus(503);

  const grades = await gradeRepo.findForAuthorizedScope({
    tenantId: actor.tenantId,
    courseId: course.id,
    viewerId: actor.id,
    action: "viewClassGrades"
  });
  return res.json(grades);
});
```

What matters is:

1. Identity must be authenticated **before** fetching attributes to make a decision.
2. The resource is looked up within the right tenant; a valid ID does not by itself prove permission.
3. Policy evaluates the action on the **specific resource**, not just a global role.
4. The data query further constrains scope as an additional safeguard.
5. When permissions cannot be verified, the API does **not** default to `ALLOW`.

The example only depicts one endpoint. CSV download routes, search APIs, background tasks, and admin endpoints accessing the same data must apply corresponding controls. A UI check cannot protect against users calling the API directly.

### 6.3. Granular permissions need clear naming

Instead of granting `grades:*` to every instructor, you can define permissions:

```text
grades:view-own
grades:view-class
grades:export-class
grades:edit-class
grades:approve-change
grades:manage-policy
```

Permission names are conceptual examples. Each permission needs to specify its object, conditions, and enforcement point. `grades:view-class` is not secure enough if it does not identify **which class**.

## 7. Least Privilege for Services, Databases, and Infrastructure

Service accounts, workloads, and pipelines are also subjects that can be compromised. They typically run automatically, so excessive permissions can cause widespread impact without user interaction.

### 7.1. Service-to-service: each component has its own identity and permissions

Suppose the platform has a notification service, a report export service, a grading service, and a user management service. Do not let all of them share a single admin account.

```mermaid
flowchart LR
    API["API: verifies user permissions"] -->|"Job scoped to tenant/class"| Q[("Export queue")]
    Q --> W["Export worker"]
    W -->|"Reads restricted data"| G[("Grades data source")]
    W -->|"Writes report to private area"| O[("Object storage")]
    N["Notification worker"] -->|"Reads minimal notification data"| M[("Notification queue")]
    N -.->|"No permission to edit grades"| G
```

A service should only have permission to call the APIs, read the queues, and access the resources it needs. **Service-to-service authentication** identifies the calling workload; **service-to-service authorization** determines what that workload may do. Using internal networking or mTLS does not automatically replace authorization checks.

### 7.2. Authorization in the database

A read-only reporting account does not need permissions to create tables, delete data, alter schemas, or grant permissions to others. Separate identities for **migrations**, **report reading**, **grade updates**, and **administration** if the operational model requires it.

Illustrative example with a relational database:

```sql
-- Conceptual SQL example; verify against your actual DBMS
-- and data policy before use.
GRANT SELECT ON reporting.approved_grade_view TO export_reader;
```

This `GRANT SELECT` statement **only restricts the operation type**; it does not yet guarantee data isolation across tenants. `approved_grade_view` and the actual connection must enforce appropriate tenant/class constraints. Row-level security or a data-layer control mechanism can be considered, provided you check how tenant context is obtained, connection pooling, and policy-bypass privileges. Do not grant broad permissions and merely rely on a convention that "the worker won't query the wrong data".

### 7.3. Infrastructure identities and cloud permissions

An identity used to write reports only needs operations on the appropriate bucket and prefix; it does not need permission to create IAM users, edit network policies, or read all buckets. For cloud resources:

- Specify required actions instead of broad wildcards.
- Restrict `Resource`, environment, tags/labels, and conditions where the platform supports them.
- Separate workload identities from operator accounts.
- Prefer short-lived / workload-issued credentials where appropriate, instead of shared static keys.
- Also control permissions to **delegate permissions** or **assume other identities**, as these can negate an initially narrow policy.

Example of **policy intent** (not directly applicable IAM JSON):

```yaml
principal: report-export-worker
allow:
  - action: grades.read-for-authorized-job
    resource: authorized-course-scope
  - action: object.write
    resource: private-report-prefix
deny-by-absence:
  - grades.edit
  - identity.manage
  - object.public-read
```

Each platform's policies have their own syntax and semantics. During implementation, you must inspect actual effective permissions, permission inheritance, deny conditions, and role-assumption capabilities; an intent-description file does not enforce security boundaries on its own.

### 7.4. CI/CD, containers, and runtime

A build pipeline needs permission to read source code and create artifacts; the production deployment step only needs permission to update the exact target resources. Do not hand every job permission to modify production environments, access secrets, or administer the entire cloud.

Containers and processes should also run with appropriate OS privileges: avoid running under privileged accounts when unnecessary, and restrict writable filesystems, capabilities, and device access. This helps limit the impact of execution flaws in the application, but must be verified in the actual runtime environment.

## 8. Time-Bound Permissions: Just-in-Time and Revocation

Least privilege not only limits **what can be done**, but also **when it can be done**.

### 8.1. Standing vs. temporary permissions

An engineer regularly needs to view production metrics but only occasionally needs to change sensitive configurations. Granting permanent admin permissions to that engineer increases the time window during which those permissions can be abused.

One approach is **just-in-time (JIT) access**: when there is a valid need, the user requests task-based elevation with appropriate authentication and approval, the permission expires automatically, and activity is logged. Do not design JIT to self-grant permissions via a button lacking corresponding controls.

### 8.2. Moments requiring revocation

- A user leaves the organization or changes departments.
- An instructor is no longer assigned to a class.
- A project, contract, or operational phase ends.
- A background job finishes and no longer needs access.
- A key, token, or identity shows signs of compromise.
- A role or data scope changes per policy.

Removing a permission from the management source does not guarantee immediate invalidation across all tokens or caches. Revocation policy must account for **token lifetimes, permission decision caches, active sessions, and dependent systems**. If business requirements demand immediate revocation, do not accept stale `ALLOW` results for long periods by default.

### 8.3. Break-glass and special permissions

A system may need an emergency access mechanism during incident response. This mechanism still requires dedicated identities, a defined scope, time limits, auditing, alerts, and post-use review. **Break-glass is not a shared root account with permanent validity**.

## 9. Applying Least Privilege Alongside Other Design Principles

Least privilege is especially effective when paired with complementary principles:

| Principle | Role for Least Privilege | Example |
| --- | --- | --- |
| **Secure defaults** | No permissions initially; grant only when conditions are met | New staff do not automatically have permission to view production data |
| **Complete mediation** | Every access path to a resource must check appropriate permissions | UI viewing, CSV downloading, and API calls all enforce authorization |
| **Defense in depth** | Add independent restriction layers to reduce impact when one layer fails | API checks permissions; worker has narrow read permissions; data is isolated |
| **Fail securely** | When permissions cannot be verified, do not automatically widen scope | If the policy service times out, do not return sensitive data |
| **Minimize attack surface** | Reduce entry points and capabilities that can be exploited | Disable unnecessary admin APIs; do not expose debug ports on workloads |
| **Separation of duties** | Prevent one identity from executing an entire sensitive chain alone | The person proposing a grade change differs from the approver, if business rules require |

**Least privilege and separation of duties are different.** Least privilege asks what permissions an identity needs to do its job; separation of duties asks whether a risky action needs to be split across multiple independent people or components. Both can be used together when designing sensitive approval workflows.

## 10. Process for Designing Least Privilege Before Deployment

A practical workflow for a new architecture:

1. **Identify assets and actions.** List data to protect, APIs, background jobs, connections, file stores, and administrative operations.
2. **List all principals.** Include humans, service accounts, temporary jobs, integration systems, and CI/CD accounts.
3. **Document legitimate needs.** For each principal, describe the job and the actions genuinely required.
4. **Narrow permissions by resource, tenant, and environment.** Avoid global permissions when only one class, bucket, or project is needed.
5. **Specify duration and revocation.** Define when permissions are granted, expire, are revoked, and how caches/tokens are updated.
6. **Choose enforcement points at trust boundaries.** API, policy engine, database, IAM, queue, object store, and network policies.
7. **Design failure states.** Missing attributes, policy errors, or inability to verify permissions must be handled to protect assets.
8. **Write tests before deployment.** Test valid cases, unauthorized access, cross-tenant access, out-of-scope privileges, and dependency failures.
9. **Assign maintenance ownership.** Review after role changes, added resources, new deployments, or detection of excessive permissions.

### Template for describing a permission

```text
Permission ID: GRADES_EXPORT_CLASS
Principal: instructor assigned to the class
Action: exportGrades
Resource: assigned class belonging to the right tenant
Conditions: assignment is active; data is eligible for export
Enforcement: job creation API and download API; data scoping in worker/DB
Expiry/revocation: updated when assignment changes
Failure behavior: do not grant permission if valid evidence is missing
Owner: team responsible for class management and application security
Verification: cross-class, cross-tenant, revocation, and policy-failure tests
```

This template can be attached to an architecture decision record (ADR), policy-as-code, or feature acceptance criteria.

## 11. Case Study: Restricting Permissions of a Report Export System

### 11.1. Initial architecture

A system has a report creation API, queue, processing worker, and storage repository. Both the API and worker share a single DB account with `SELECT`, `UPDATE`, `DELETE` permissions on grade data across all tenants. The report bucket managed by the worker also allows making files public.

When a bug occurs in the worker or a service key is leaked, an actor can read, modify, or delete vast amounts of data beyond report export needs.

### 11.2. Redesigning for least privilege

| Component | Actually Needed Permissions | Removed / Unissued Permissions | What to Verify |
| --- | --- | --- | --- |
| **Instructor** | Request export for assigned classes; download still-authorized reports | Export any class, edit permissions, view other tenants | Try changing `courseId`, `jobId`, revoking assignment |
| **Job Creation API** | Authenticate, check permissions, create job scoped to tenant/class | Directly modify grades table, grant IAM permissions | Test policy and query scoping |
| **Export Worker** | Read data needed for job, write private file, update status | Edit/delete grades, manage users, make bucket public | Test effective permissions in DB/file store |
| **Report Download API** | Check current permissions and read exact job file | List entire bucket, grant public access | Test download path with a job from another tenant |
| **CI/CD** | Deploy specified component with dedicated identity | Blanket admin permissions across all environments | Review permissions by pipeline and environment |
| **Operations Staff** | Metrics and logs needed for incident response | Default access to all grades or sensitive keys | Test access via operations role |

**Important note:** A worker receiving a job that passed permission checks does not mean the worker may trust everything in the payload. The job must be verified from an authoritative source, constrained by tenant and data scope; if permissions can change while the job waits, define a re-verification policy before processing. The worker identity should also be unable to self-escalate via IAM operations or using other credentials.

### 11.3. Before and after risk assessment

| Risk | Before Reducing Permissions | After Applying Controls |
| --- | --- | --- |
| Worker compromised | Can modify or delete grade data broadly | No permission to edit grades; read scope narrowed by design |
| User switches class | Can expose data if API only checks login | API requires permission on the class; data is tenant-scoped |
| File fetched via URL | Public bucket or too many components have read access | Files private by default; download path checks permissions |
| Operations account exposed | Can access student data outside duties | Permission to view service health, not business data by default |

Residual risk **is not zero**. An instructor account with real permissions can still be compromised; a bug in authorization policy can still leak data; the worker still needs to read a subset of data to function. Therefore, appropriate authentication, consistent access control, monitoring, and re-evaluation when business scope changes are still required.

## 12. Verification: How Do We Know Permissions Are Narrow Enough?

### 12.1. Testing allow and deny paths

| Test Scenario | Expected Result |
| --- | --- |
| Instructor A exports grades for assigned class X | Allowed |
| Instructor A exports grades for unassigned class Y | Denied |
| Student calls the gradebook export API directly | Denied |
| Tenant A account requests tenant B resource | Receives no tenant B data |
| Instructor A downloads report after losing permission | Denied per current permission policy |
| Worker attempts grade modification operation | Denied by service/DB permissions |
| Notification worker attempts to read all grade tables | Denied |
| Staging pipeline attempts to modify production resources | Denied |
| Policy service unresponsive | API does not allow sensitive operations by default |

For sensitive paths, integration tests help prove permissions are enforced across API, worker, and data. Unit tests for a `canExport()` function do not prove that every real endpoint actually calls that function.

### 12.2. Reviewing effective permissions instead of only reading config files

A policy file that looks narrow does not guarantee narrow actual permissions. You must consider permissions coming from **inherited roles, groups, resource policies, trust relationships, role-assumption capabilities, and auxiliary admin permissions**. For data systems, inspect connection accounts, views, stored procedures, and policy-bypass mechanisms. For user accounts, check legacy roles and exception grants.

If a permission simulator is available, you can test principal/action/resource pairs; however, cross-check against real tests in an appropriate environment because simulators may not cover all conditions.

### 12.3. Tracking unused and anomalous permissions

Safely designed access logs can help identify:

- An administrative permission never used during the evaluation period.
- A service identity accessing resource types outside its task.
- An account requesting data across multiple tenants or beyond its usual scope.
- A temporary permission not revoked on time.

A "rarely used" permission does not automatically prove it is redundant; some permissions are only used during incident recovery. Confirm with the business owner and recovery plan before revoking, while avoiding writing sensitive data into logs.

## 13. Common Misconceptions

**"Restricting by role already achieves least privilege."** A `teacher` role can still be granted permissions across every class. You must check down to objects and scope.

**"Running inside an internal network means services can share an admin account."** Network boundaries do not eliminate the risk of buggy code, leaked accounts, or compromised services. Each workload should have an appropriate identity and permissions.

**"It is only read permission, so it cannot cause harm."** Reading others' grades or personal information can cause serious consequences. Read permissions must also be narrowed.

**"If permissions are missing, temporarily grant `admin` and fix it later."** An overly broad permission easily persists long-term and hides what is actually needed. Identify the missing action and grant the right scope and duration.

**"A narrow IAM permission is enough."** Cloud permissions, business authorization, and tenant conditions live at different layers. One protection layer does not automatically replace the others.

**"Having no permission to modify database tables means no damage is possible."** An identity can still list data, export files, generate heavy query volume, or make files public if granted those permissions. Inspect all actual capabilities.

**"Revoking a role immediately removes permissions everywhere."** Unexpired tokens, caches, and background jobs may continue using old permissions. Define a revocation policy and test slow-processing paths.

## 14. Practice Exercise: Fixing an Overly Broad Permission Matrix

An application has three service accounts:

| Account | Primary Task | Current Permissions |
| --- | --- | --- |
| `notification-service` | Send result notification emails | Read and modify grades across all tenants; account administration |
| `grade-export-worker` | Generate CSVs for authorized classes | Read and modify grades table; bucket admin; read all tenants |
| `deployment-bot` | Deploy notification service to staging | Admin permissions across all environments and identity management |

**Requirements:** For each account, describe (1) permissions to keep, (2) permissions to revoke, (3) resource and time scope, (4) tests proving permissions are restricted, and (5) residual risks.

### Suggested Solution

**`notification-service`:** Only receive minimal notification info from an authorized source and send emails; do not directly read/write all grades if there is no valid need. Test that this identity cannot update grades, manage accounts, or retrieve data from other classes.

**`grade-export-worker`:** Only read data needed for a verified job, write files to a private area, and update processing status. Revoke grade modification, public bucket exposure, and identity administration permissions. Test that wrong-tenant jobs, grade update attempts, and out-of-scope file access are denied.

**`deployment-bot`:** Only have permission to deploy approved staging components; separate the identity for production with dedicated controls. Do not grant cloud-wide identity management permissions if the deployment workflow does not need them. Test that the staging bot cannot modify production or grant itself extra permissions.

**Residual risks:** services can still be compromised within their valid permissions, configurations can drift over time, and data can leak through an uncontrolled path. Monitor effective permissions, review after changes, and test new access paths.

## 15. Architecture Review Checklist

- [ ] Have **all principals** been listed, including humans, services, workers, CI/CD, and external integrations?
- [ ] Does each principal have its legitimate job and actions described?
- [ ] Are permissions constrained by **action, resource, tenant/context, environment**, and duration?
- [ ] Are read, write, delete, grant, and administer permissions distinguished?
- [ ] Are permissions checked per object and on every sensitive access path?
- [ ] Is access denied by default when no valid allow decision exists?
- [ ] Do service/worker identities have narrow permissions in DB, queues, file stores, and infrastructure?
- [ ] Can any principal self-escalate or assume a more privileged account?
- [ ] Is there a way to grant temporary permissions and revoke them when roles or tasks change?
- [ ] Have unauthorized horizontal, vertical, and cross-tenant accesses been tested?
- [ ] Have policy service failures, stale tokens/caches, and slow-running jobs been considered?
- [ ] Have inherited permissions, shared accounts, and exception grants been reviewed?
- [ ] Is there evidence from testing and actual effective permissions, along with a maintenance owner?

## 16. Key Takeaways

**Least privilege** is designing so that a user or component **has only the exact capabilities needed** for legitimate work, on the right objects, and for the right duration. To apply it effectively, you must identify assets, identities, actions, scope, and permission lifecycle; enforce at trust boundaries; test both allow and deny paths; and review effective permissions as the system changes. This principle reduces the blast radius of bugs and incidents while laying the foundation for secure defaults, defense in depth, and fail-secure error handling.
