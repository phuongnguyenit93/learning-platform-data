# Least-Privilege Defaults

## 1. Why Must the Default State Be Least-Privileged?

A newly installed system has often not yet been tuned by operators. During that window, if every default account holds administrative rights, every API is reachable, or a service automatically has rights to read all data, a single misstep or compromised account can impact the entire system.

**Least-privilege defaults** is a design approach ensuring an identity, service, or feature **starts with only the minimal permissions defined as necessary when created or activated**. Additional permissions must be granted explicitly, with specific scope, an accountable owner, and revocability. Capabilities unnecessary for normal operation should be disabled from the start.

This principle combines two ideas:

- **Least privilege:** each subject operates only on the resources needed for its task, at the required time and under defined conditions.
- **Secure by default:** if the user or deployer changes nothing, the system still starts in a restricted configuration; out-of-scope permissions never arise automatically.

The goal is not to "forbid everything until the application stops working." The goal is to **permit approved tasks while denying everything else**. Configurations must therefore be evaluated against both permitted and unpermitted scenarios.

Example: when registering an account on a learning platform, a regular user can view public information and courses they purchased; by default they cannot export the entire platform's student roster, access payment data, or administer classes. If a report-export service only needs to read limited aggregates, it should not default to write, delete, or full-read access across raw transaction tables.

### 1.1. Types of Privilege to Examine

| Privilege Type | Overly Broad Example | Better Default |
| --- | --- | --- |
| **User identity** | New accounts assigned the `admin` role. | New accounts receive a base role with a defined, verified permission set. |
| **Action permissions** | A read-only service gets `read/write/delete`. | Separate `read` from `write` and `delete`; grant only needed actions. |
| **Resource scope** | Access to all tenants, projects, or buckets. | Access only resources in the job scope, bound to verified tenant/object. |
| **Temporal rights** | Production access left permanent after one support incident. | Elevated access is time-bound and expires automatically when work finishes. |
| **Network permissions** | All admin ports open to the Internet. | Expose only required ports; restrict admin paths by source and identity. |
| **Workload privileges** | Containers running as root with all capabilities. | Run as non-privileged identity as needed, dropping unused capabilities. |
| **Data permissions** | Any service account can read backups and secrets. | Separate service identities; restrict access to the exact stores and secrets needed. |
| **Deployment rights** | Any developer can modify production. | Separate approval and deployment rights; grant permissions per role/task. |

"Least privilege" does not mean "fewest roles." A single catch-all role is often more dangerous than several roles designed for distinct responsibilities. Conversely, creating too many roles without tracking who holds them does not improve security either.

## 2. Distinguishing Default State, Granted Permissions, and Checked Behavior

A default configuration helps only when the system **enforces** it where resources are accessed. You cannot infer someone lacks permission simply because a "Delete" button is hidden in the UI; nor can you assume a service is protected if only the API Gateway validates tokens while the business API blindly trusts client-supplied parameters.

Access conditions can be framed through four questions:

1. **Who is requesting?** Verified identity of the user, service account, or workload.
2. **What do they want to do?** Specific action such as read, update, delete, export, or grant permission.
3. **On which resource?** Exact object, tenant, namespace, table, file, or secret.
4. **Under what conditions?** Ownership context, resource state, environment, time, or approval requirements.

A solid default permission constrains all four factors. Being "logged in" proves identity only, not permission to read someone else's order or project.

**Default deny** means that without a valid allow rule, the outcome is **denial**. When the authorization engine returns "unknown," times out, or hits a configuration error, sensitive operations must never flip to allow (**fail securely**). The system can provide error notices, bounded retries, and recovery paths, but never skip permission checks for availability.

Separate two layers of responsibility:

- **Provisioning configuration:** when creating users, roles, tokens, service accounts, buckets, or workloads, grant minimal permissions.
- **Check at time of use:** when a request actually reads/modifies data, the resource-owning component must still authenticate and authorize against current context.

Both layers must exist. Proper provisioning still leaks data if an endpoint skips checks; proper API checks still widen blast radius if the workload credential holds system-wide admin privileges and is compromised.

## 3. Starting from Trust Boundaries and Privilege Paths

In system design, a **trust boundary** is where requests, data, or privileges cross between trust domains. Default privileges must be evaluated at every boundary crossing, including between internal services.

```mermaid
flowchart LR
    B["Browser"] -->|User token| G["API Gateway"]
    G -->|Verified identity| A["Course API"]
    A -->|Service identity| D[("Course DB")]
    A -->|Service identity| E["Enrollment Service"]
    E -->|Scoped task| Q[("Event Queue")]
    Q -->|Consumer identity| W["Notification Worker"]
    W -->|Dedicated credential| P["Email provider"]
```

The diagram illustrates data flow; **arrows do not imply granted permissions**. If Notification Worker only sends emails, its default needs no write permission to Course DB. If Course API determines content visibility, it needs policies for specific course resources; never trust that every request passing the Gateway is authorized for all courses.

A helpful review method is a **subject – action – resource – condition matrix**:

| Subject | Default Permitted Actions | Scope | Must Not Have by Default |
| --- | --- | --- | --- |
| Learner | View own profile, view entitled courses | Exact user ID and verified enrollment | View others' profiles, edit grades, export whole-class data |
| Instructor | Update content of courses they manage | Assigned courses | System-wide admin rights, read payment data |
| Course API | Read course data needed to serve API | Relevant tables/views; under business constraints | Drop databases, read all infrastructure secrets |
| Notification Worker | Consume messages from notification queue; call email-send API | Designated queue and credential | Read payment queues, alter roles, access business DBs |
| Backup job | Read data requiring backup and write to backup destination | Selected store and backup path | Arbitrarily delete old backups or modify application |
| Staging CI deploy | Deploy approved artifacts to staging | Staging namespace and config | Deploy to production or alter IAM policies |

This matrix is a **starting point for validation**, not automatically the final policy. For instance, "learners view purchased courses" still must handle refunded purchases, locked courses, stale tokens, multi-tenancy, and authorization-service status. Even "service reads only one table" can be overly broad if that table holds multiple tenants; restrict rows, columns, or expose controlled APIs/views.

## 4. Establishing Secure Defaults at Each Layer

### 4.1. User Accounts, Roles, and Admin Operations

Each user type needs an **explicit initial role** and must never self-escalate when config is missing. When creating accounts:

- The base role includes only permissions supporting a new user's tasks.
- Never auto-add users to privileged groups merely because their email matches a domain; grant conditions must be verified and approved.
- Admin rights, support access to sensitive data, bulk exports, and permission changes require separate workflows.
- Limit catch-all "superuser" roles for daily work; provide a **break-glass** mechanism for incidents with strong authentication, expiration, logging, and post-use review.
- On role changes or offboarding, follow a process to revoke credentials, sessions, and related permissions.

Conceptual RBAC description example (independent of any specific IAM vendor):

```yaml
roles:
  learner:
    permissions:
      - resource: enrollment
        actions: [read_self]
      - resource: course
        actions: [read_if_enrolled]
  instructor:
    permissions:
      - resource: course
        actions: [read_assigned, update_assigned]
  security_admin:
    permissions:
      - resource: access_policy
        actions: [read, change_with_approval]

account_creation:
  default_roles: [learner]
  allow_self_assign_role: false
  allow_unknown_permissions: false
```

Names like `read_self` and `read_if_enrolled` are policy labels only. The application must **enforce the "self," "enrolled," and "assigned" constraints server-side**. If policy only checks the action name `read` without checking the target object, cross-object access risks remain.

**RBAC** works well when rights tie to relatively stable roles. When access depends on ownership, tenant, enrollment status, or time, supplement with **ABAC** (user/resource/context attributes) or relationship-based rules (**ReBAC**). Every model must default to deny when reliable attributes are missing.

### 4.2. APIs and Multi-Tenant Resources: Scoped Object Authorization

A common error is granting `order:read` and letting callers read any `order_id`. In multi-tenant systems, defaults must restrict by **verified tenant** and **resource-specific permission**.

```python
# Pseudocode illustrating policy, not a complete application.
def get_course(request, course_id):
    actor = verify_identity(request)
    if actor is None:
        raise Unauthorized()

    # Obtain tenant from verified context, never from self-declared params.
    course = repository.get_scoped(
        course_id=course_id,
        tenant_id=actor.active_tenant_id,
    )
    if course is None:
        raise NotFound()

    decision = policy.may_read_course(actor, course)
    if decision is not True:  # DENY, UNKNOWN, or errors never grant access.
        raise Forbidden()

    return project_allowed_fields(actor, course)
```

This snippet enforces four layers: **authenticate → scope query → check object permission → project permitted fields**. Real systems also require infrastructure error handling, safe logging, error-disclosure prevention, and equivalent checks across export paths, caches, GraphQL resolvers, batch jobs, and admin endpoints.

For state-changing APIs, add checks on **action and current state**. Read access to a course does not implicitly permit changing the instructor, deleting enrollments, or issuing refunds.

### 4.3. Service Accounts, Tokens, and Secrets

A service often has wider blast radius than a user account because it runs continuously and touches multiple systems. Never share a single admin credential across services.

Secure defaults typically include:

- Each workload has its own identity; permissions are scoped by task, resource, and environment (dev/staging/production).
- Service accounts cannot create new roles, read all secrets, or edit their own policies unless strictly required.
- Tokens carry appropriate scopes and audiences; lifetimes reflect risk, with rotation and revocation capabilities.
- Prefer short-lived credentials or platform-managed workload identities where supported; never embed long-lived keys in source code or images.
- Secrets are delivered through access-controlled secret management with auditing and rotation workflows.
- Credentials issued for one partner are never reused for another or given extra privileges just to work around an error.

**Hypothetical policy** example: if a worker only reads the `course-notifications` queue and calls an email provider, it must not have `queue:*`, `database:*`, or `iam:*`.

```yaml
principal: notification-worker-prod
grants:
  - resource: queue/course-notifications
    actions: [receive, acknowledge]
  - resource: secret/email-provider-token
    actions: [read]
default_effect: deny
```

This format illustrates the permission model; real IAM services differ in syntax and evaluation semantics. Copy only the principle of **explicitly enumerated permissions**—never apply illustrative YAML directly to cloud providers without checking provider semantics.

### 4.4. Data, Object Storage, and Backups

Newly created data should be **private** unless an approved public requirement exists. Distinguish read, write, list, delete, ACL/policy modification, and share-URL creation rights. A private bucket that permits unbounded public URLs can still leak data.

Sensible defaults:

- Block anonymous/public access on sensitive stores; public sharing must be an explicit exception.
- DB accounts receive only required operations and tables/views; reporting jobs do not need `DROP TABLE`.
- Enforce tenant and object scoping in business logic or appropriate data mechanisms; never treat "connected to DB" as sufficient authorization.
- Backups and snapshots must be encrypted, restrict read/restore/delete identities, and include tamper/deletion protections aligned with recovery needs.
- Exports, caches, logs, temp files, and backups inherit protection requirements from the source data.

**Encryption supports data security but does not replace authorization.** If an account holds overly broad decrypt and read permissions, encryption will not fix that over-permissioning.

### 4.5. Networks and Service Ports

A workload that only calls named dependencies should not reach the entire internal network by default. Restrict both **ingress** (who may call in) and **egress** (where it may call out) in high-risk zones; when using default-deny policies, intentionally allow DNS, monitoring, and valid communication flows so the system keeps running.

The Kubernetes NetworkPolicy example below shows **blocking ingress/egress as supported by Kubernetes** for selected Pods. It neither replaces service authentication nor takes effect if the CNI does not enforce NetworkPolicy.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: course-api-default-deny
  namespace: learning
spec:
  podSelector:
    matchLabels:
      app: course-api
  policyTypes:
    - Ingress
    - Egress
```

This policy defines no allow rules and thus blocks ingress and egress **for selected Pods** when supported by cluster networking. To run the service, define explicit allow rules for Gateway → Course API, Course API → DB, DNS, and permitted dependencies. Before rollout, test both allowed traffic and blocked network paths; never turn on default-deny blindly in production.

### 4.6. Process and Container Privileges

Use OS/container mechanisms to reduce the chance an application bug becomes host or cross-resource access. For instance, a Kubernetes Pod can be configured along these lines:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: course-api
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/course-api:1.0.0
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
```

`automountServiceAccountToken: false` is appropriate when the Pod **does not need** to call the Kubernetes API using an auto-mounted token. If the app genuinely needs that API, configure a task-scoped identity and RBAC. The image above is an illustrative placeholder and the manifest shows selected secure defaults; compatibility also depends on image, runtime, volumes, file-write needs, and cluster policy.

Never grant `privileged`, mount the container runtime socket, or mount the host filesystem simply to work around a routine config issue. Exceptions require defining function, scope, and compensating controls before approval.

### 4.7. Features, Admin Interfaces, Logs, and Deployments

Secure defaults also govern **what is enabled**:

- Disable debug endpoints, test accounts, publicly exposed admin UIs, and unneeded upload/execute rights in operational environments.
- Logs default to enough detail to investigate access and permission changes without capturing passwords, access tokens, secrets, payment details, or full sensitive payloads.
- CI/CD uses environment-specific deployment identities; production requires approval controls and minimizes direct modification rights.
- Provision new infrastructure from templates with bounded permissions, security defaults, and automated policy checks rather than post-deploy manual edits.
- When a new feature reads sensitive data, default it off for unauthorized users; feature flags do not replace backend authorization.

A disabled debug endpoint alongside a permanent admin credential—or a pipeline scanning secrets cleanly while holding deploy rights across the whole platform—still carries high risk. Evaluate configurations by the **effective capabilities of every identity**.

## 5. Designing Permission Grants Around Real Workflows

### Step 1 — Enumerate Subjects, Resources, Actions, and Conditions

List user roles, service accounts, jobs, pipelines, partners, and admin components. Identify exact business tasks and required data for each subject. Without evidence that a task needs a permission, leave it **ungranted** and flag it for review.

### Step 2 — Separate Read, Modify, Admin, and Share Rights

Do not collapse "manage course" into one `course:*` permission. Reading a course, updating content, publishing, deleting, and changing ownership carry different impacts. Separate roles so a routine action cannot become a privilege-escalation path.

### Step 3 — Define Grant Conditions and Time Bounds

Bind permissions to specific resources, tenants, business states, and expirations where appropriate. For incident response or high-risk actions, prefer just-in-time grants requiring approval and automatic revocation. Never leave emergency rights as the default after an incident closes.

### Step 4 — Write Default-Deny Policies and Safe Failure Handling

Declare allow rules explicitly; avoid "if no deny, allow" logic. Handle missing attributes, wrong token audience, undetermined tenant, policy engine errors, revoked permissions, and stale cache entries. For sensitive operations, unverifiable cases must deny or return controlled errors.

### Step 5 — Measure Permission Usage and Narrow Safely

Observe permissions **actually used** in valid flows to spot excess rights. However, telemetry alone does not prove an unseen permission is useless: periodic jobs, incident flows, backups, restores, or fiscal period-end tasks exist. Confirm with owners, test in a safe environment, then narrow permissions and monitor errors.

### Step 6 — Embed Configurations into Templates, Pipelines, and Lifecycles

Use Infrastructure as Code, policy-as-code, standard roles, and baselines so least privilege is **created automatically**. Review permissions periodically and on events (staff changes, service changes, tenant changes, project wrap-ups, vendor changes, suspected secret leaks). Granted permissions need rationale, owners, and revocation rules.

## 6. Example: From Overly Broad Permissions to Secure Defaults

Suppose `Report Worker` generates learning progress reports. The initial design gives it the same credential as Course API, read/write access to the entire database, and permission to download any object storage file for "easy integration."

**Threat scenario:** a dependency of Report Worker has a command-execution flaw. If the process is compromised, an attacker can use the worker's credential to alter grade tables, export every tenant's data, or delete stored files—even though its valid job is merely generating reports.

| Area | Before Improvement | Default Target |
| --- | --- | --- |
| Identity | Credential shared with business API | Dedicated service identity `report-worker` |
| Data | `SELECT/INSERT/UPDATE/DELETE` on all tables | Read access on scoped reporting views/tables; no write/delete |
| Tenant | Can read all tenants | Derive tenant scope from verified job; enforce per-tenant checks |
| Object storage | Can read/delete all buckets | Write reports only to designated storage area; no delete permission |
| Network | Unrestricted access to all services | Connect only to required report sources and output destination |
| Token | Long-lived secret without clear owner | Workload-scoped credential, centrally managed, monitored, and rotated |
| Verification | Tested only report generation success | Test valid reporting **and** denials on grade edits, cross-tenant reads, and file deletes |

**Explicitly stated security objective:**

> `OBJ-REPORT-01`: Report Worker may only read reporting data for an authorized tenant and write files to the designated report bucket; even if the worker is compromised, its credential lacks rights to alter academic records, manage identities, or delete source data.

That objective states a **credential privilege boundary**, not a promise that "a compromised worker can cause zero harm." An attacker could still abuse report generation or read data within valid scope. Additional controls—job authorization, size/rate caps, caller verification, anomaly detection, and audit trails—remain necessary.

### 6.1. Tests Proving the Objective

| Test Type | Scenario | Expected Result |
| --- | --- | --- |
| **Positive** | Report Worker reads tenant A data for authenticated job | Produces tenant A report with permitted fields only |
| **Negative — action** | Worker attempts `UPDATE` on grades | DB/IAM denies; data unchanged |
| **Negative — object** | Tenant A job tries reading tenant B data | Blocked by tenant scoping |
| **Negative — resource** | Worker calls API to delete stored files | Lacks delete permission; operation fails |
| **Negative — privilege** | Worker attempts to alter IAM role or read other secrets | Denied |
| **Failure** | Policy engine / tenant verifier times out | Does not guess access; error logged safely |
| **Regression** | Redeploy worker from template/IaC | No admin role or unexpected wildcard reappears |

Positive tests ensure least privilege **does not block valid functionality**; negative tests prove privilege boundaries hold. Depending on the stack, evidence includes integration tests, IAM policies, database grants, policy engine rules, network probes, and denial logs.

## 7. Managing Exceptions, Elevation, and Configuration Drift

Operations sometimes require rights above baseline. To keep exceptions from turning into the new default, every exception should have:

1. **Concrete business or incident justification**, requesting owner, and appropriate approver.
2. **Narrow scope:** actions, resources, environment, expiration, and access conditions.
3. **Strong identity verification** for sensitive operations; no unattributed shared accounts.
4. **Monitoring and logging** of who activated it, actions taken, target resources, and outcomes.
5. **Timely revocation**, post-use review, and a path back to baseline.

Break-glass accounts must be reserved strictly for cases where normal authorization systems are unavailable; control their storage, access, usage alerts, and periodic testing. Never use them as routine service accounts.

When **migrating legacy systems** from broad to minimal rights, evaluate real dependencies: seasonal access, overnight jobs, backup restores, and incident procedures. Record observed permissions, test policies in a controlled environment, narrow group by group, and then enforce broadly. Avoid two extremes: leaving `admin` forever out of fear of breakage, or revoking production rights wholesale without understanding valid tasks.

**Configuration drift** is a long-term risk. Even with safe initial templates, manual permissions granted during an incident can linger. Compare live configs against approved policies/IaC, alert on `*` permissions, public resources, unused privileged accounts, and expired exceptions; remediation needs an owner and schedule.

## 8. Common Mistakes When Setting Least-Privilege Defaults

**Granting `admin` at setup to "tighten later."** The window before tightening can suffice for data leaks or credential abuse. Establish baselines before resources receive live traffic or real data.

**Treating hidden UI buttons as authorization.** Users can still send direct HTTP requests. The server must check action and object permissions on every critical access path.

**Restricting only by role, not by object.** The `teacher` role does not implicitly grant editing rights to every instructor's course. Verify the "assigned" condition.

**Accepting `*` permissions to avoid config errors.** Wildcards expand blast radius if a credential leaks. Grant new permissions only after identifying exact needed actions/resources, verifiable through valid workflows.

**Applying only to users while forgetting workloads and CI/CD.** Service accounts, pipelines, backups, and background jobs often hold broad, long-lived privileges with little human oversight. They need distinct identities and policies.

**Allowing on policy engine errors.** Defaulting to allow when authorization cannot decide turns an operational outage into a security vulnerability. Design, test, and monitor failure behavior.

**Checking permissions only at account creation.** Permissions change when ownership shifts, enrollments expire, or roles are revoked. Check at time of use with appropriate caching and revocation strategies.

**Having no negative evidence.** An API succeeding for a valid user does not prove unauthorized callers are blocked. Every critical access path needs denial test cases.

## 9. Practice Exercise: Least-Privilege Defaults for an Exam System

A learning platform launches online exams. Four subjects exist: `student`, `instructor`, `grading-worker`, and `deployment-bot`. The system stores unpublished exam papers, submissions, grades, answer keys, and aggregated results. New accounts are created without manual permission setup.

**Requirements:**

1. Set the initial role for new users and list minimal permissions per subject. Distinguish reading, submitting, grading, publishing, and editing grades.
2. Identify at least two trust boundaries requiring permission checks.
3. Propose a mechanism for when an instructor must adjust a grade due to an appeal.
4. Write at least three negative tests and one failure test.
5. Describe how to verify that re-provisioning the environment does not revert to broad permissions.

**Suggested solution:**

| Subject | Recommended Defaults | Must Not Have by Default |
| --- | --- | --- |
| Student | View assigned exam, submit own work within valid window, view results once published | Read unopened exams, secret answer keys, others' submissions, edit grades |
| Instructor | Manage exams and view submissions in assigned classes, publish per policy | Manage other classes' exams, edit any grade outside workflow |
| Grading Worker | Read assigned submissions to grade and write results to approved grading scope | Assign roles, alter identities, read all other classes, or delete exams |
| Deployment Bot | Deploy approved artifacts into designated environment | Self-grant extra IAM, read submission data, arbitrarily change production rights |

Example boundaries: **browser → Exam API** (authentication and authorization on exam, class, and time window) and **Grading Worker → submission/grade store** (workload identity, task-scoped permissions). Grade adjustments can require a specific role permission, reason, secondary approval for sensitive changes, audit logging, and time limits. Minimum negative tests: student accessing unpublished answer keys; instructor editing another class's submission; grading worker requesting admin rights. Failure test: policy source unresponsive, causing publish/grade-edit operations to deny cleanly. Infrastructure templates and policy tests must verify permissions after every deployment.

## 10. Checklist Before Moving a Design to Production

- [ ] Every user role, service account, pipeline, and background job has an owner and documented business purpose.
- [ ] New accounts do not receive admin, data-export, or IAM-modification permissions beyond approved need.
- [ ] Permissions are scoped by **action, resource, tenant, condition, and time** where appropriate.
- [ ] Both **default permission provisioning** and **resource-access checks** are enforced on the server/infrastructure.
- [ ] Policies deny when valid allow evidence is missing; authorization failures never turn into allow.
- [ ] Secrets, tokens, DB credentials, backups, network ports, and workload privileges follow minimal need.
- [ ] Debug endpoints, admin features, and unneeded public access are disabled before deployment.
- [ ] Tests cover successful valid tasks, denied unauthorized requests, and dependency failures.
- [ ] Mechanisms exist for temporary elevation, auditing, revocation, and exception review.
- [ ] Policies/IaC and periodic checks can detect overly broad grants or configuration drift.

**Expected outcome** is a clear traceability map: *valid task → identity → required actions and resources → default permissions → enforcement controls → test evidence*. When one component has a vulnerability, least privilege limits what attackers can do with that component's identity. When designing a new feature, secure defaults prompt the team to evaluate permissions and trust boundaries **before deployment** rather than fixing issues after an incident.