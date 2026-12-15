# Least privilege

## Learning objectives

After this lesson, you will be able to:

- Explain **least privilege** in access control and distinguish it from authentication, authorization, **need-to-know**, **default deny**, and **separation of duties**.
- Identify **subject/principal**, **resource**, **action**, **scope**, and **context** to design minimal permissions for humans, service accounts, and workloads.
- Apply RBAC, ABAC, object relationships, time bounds, and **just-in-time access (JIT)** without confusing general roles with permissions on specific resources.
- Design security controls and verifiable requirements for **Java/Spring Boot** applications, data, IAM, and deployment infrastructure.
- Organize the **request → approval → provisioning → usage → monitoring → review → revocation** access lifecycle, including emergency privileges and exceptions.
- Construct **Claim – Argument – Evidence** to evaluate least privilege effectiveness using tests, runtime permissions, logs, reviews/audits, and remediation verification.

## 1. What is least privilege?

The **Principle of Least Privilege (PoLP)** requires that a subject be granted only **the permissions genuinely needed to perform authorized duties, on the right resources, within the right scope, and for the required duration**. When job duties change or end, permissions must be adjusted or revoked.

For example, an instructor assigned to class A may view learner progress for class A to support teaching. Having the `TEACHER` role does **not** mean they can read data across all classes, export school-wide data, or edit grades outside their authority. An export worker only needs to read data belonging to valid jobs and write files to approved destinations; it does not implicitly need database administration rights or access to every organizational bucket.

In the **SECURITY_SECURITY_ASSURANCE** module, least privilege is a **verifiable security control**, not just a slogan in a policy document. An assurance program must answer:

1. **Who or which component** holds the permission?
2. **What actions does the permission allow**, on which resources, and in which environments and conditions?
3. **Why** are those permissions necessary for legitimate duties?
4. **Who has the authority** to grant and review them?
5. **What evidence** proves granted permissions and runtime-enforced permissions match design?
6. **What happens** when the subject changes duties, permissions expire, configurations drift, or signals of abuse appear?

### 1.1. Related but distinct terms

| Concept | Core question | Relation to least privilege |
| --- | --- | --- |
| **Authentication** | Who is the subject, and how is identity proven? | Valid authentication is an input condition; it does not determine permissions. |
| **Authorization** | May the subject perform this action on this resource? | The mechanism enforcing permission boundaries at access points. |
| **Least privilege** | Is the granted permission set at the **minimum necessary** level? | Principle limiting privilege levels across the entire lifecycle. |
| **Need-to-know** | Does the user need to know specific information to do the duty? | Especially useful for sensitive data; complements provisioning. |
| **Default deny / deny by default** | When no explicit basis to allow exists, how is it handled? | Denies rather than granting by default; avoids accidental privilege expansion. |
| **Separation of duties (SoD)** | Does one person hold conflicting privileges requiring separation? | Reduces abuse risk even when each individual permission is justified. |
| **Just-in-time / time-bound access** | Does the privilege need to exist permanently? | Granted only for the required window; auto-expires or is revoked after the task. |
| **Privilege escalation** | Can a subject gain higher privileges outside authority? | A threat to prevent, detect, and verify. |

**MFA** reduces the risk of account impersonation, yet cannot fix an account **granted excessive privileges**. Similarly, TLS encrypts traffic in transit rather than deciding which instructor can view a class.

### 1.2. Mental formula: context-aware permissions

Instead of asking only “which role does the user have?”, express the decision as:

```text
Decision = Permit(subject, action, resource, context, policy)

subject  : authenticated user / workload / service account
action   : read, create, update, delete, export, approve, administer...
resource : learner profile, class, export file, secret, database, bucket...
context  : environment, organization/tenant, assignment relationship, time,
           session state, approval requirements, and risk conditions
policy   : rules approved by an authorized authority
```

This is a **mental model**, not a standard framework function. A `Permit` decision is meaningful only when **identity, attributes, and relationships come from trusted sources**, are evaluated at the appropriate enforcement point, and no alternate access paths bypass the same policy.

## 2. Why does least privilege reduce risk?

Permissions exceeding need increase the **blast radius** during application bugs, stolen tokens, account compromise, or operator mistakes. Limiting permissions does not necessarily eliminate incident likelihood, yet can constrain **accessible resources**, **executable actions**, and **abuse duration**.

| Threat scenario | Overly broad privilege | Least privilege design |
| --- | --- | --- |
| Instructor changes `classId` in URL | `TEACHER` role can export any class. | Must verify the instructor is **actively assigned** to the specific class. |
| Export worker token leaked | Workload can read all tables and delete all files. | Read access scoped to job dataset and write/delete limited to assigned destination. |
| Employee transfers department | Old admin rights persist indefinitely. | Joiner–mover–leaver process revokes unneeded privileges. |
| Accidental deployment mistake | CI account holds admin rights across all environments. | Split privileges by pipeline/environment, scoping changes to exact resources. |
| Support account compromised | Holds grade editing and bulk export rights. | Read-only minimal support data; sensitive actions require separate approval. |
| Engineer uses break-glass | Special privileges remain long after service recovery. | Elevation requires justification, time bound, logging, and independent post-review. |

**Least privilege does not guarantee every valid command is harmless.** A legitimately authorized person can still act improperly; supplement with monitoring, sensitive-action approval workflows, separation of duties, data governance, and incident response.

## 3. Determining least privilege from real duties

Least privilege is not “granting the bare minimum so the system barely runs.” If permissions are too narrow and legitimate tasks repeatedly fail, operators may seek ways to bypass controls. The goal is **the smallest permission set that fully supports approved actions** with evidence justifying the grant.

### 3.1. Permission scoping process

1. **List subjects:** learners, instructors, administrators, support, export workers, CI/CD, database migrations, and Operators. Service accounts are subjects too.
2. **List legitimate duties:** viewing own progress, grading assigned classes, exporting valid reports, processing backups, deploying approved releases.
3. **Identify resources:** specific learners, classes, tenants, tables or views, secrets, APIs, storage prefixes, and environments.
4. **Decompose actions:** `read`, `update`, `export`, `approve`, `delete`, `administer` are distinct permissions; `read` does not implicitly include `export all`.
5. **Define conditions:** active class assignment, job purpose, account type, time, special approvals, and data limits.
6. **Document expected allow/deny access:** build an access matrix alongside test fixtures before implementation.
7. **Implement across appropriate layers:** business authorization at API/service, DB and IAM permissions, network and storage.
8. **Verify at runtime:** compare granted permissions, actual behavior, and approved tasks; refresh when business logic changes.

### 3.2. Sample access matrix

Suppose a learning platform has objects `LearnerProgress`, `CourseGrades`, and `ExportJob`:

| Subject | View progress | Edit grades | Request export | Download export | Administer permissions |
| --- | --- | --- | --- | --- | --- |
| Learner | Only own profile. | No. | No, unless explicitly enabled feature. | Only own export if feature exists. | No. |
| Instructor | Only learners in **actively assigned** classes. | Only assigned grades per workflow. | Only assigned classes. | Only jobs/files within still-valid scope. | No. |
| Support team | Only minimal data and assigned cases. | Not by default. | Not by default. | Not by default. | No. |
| Academic admin | Per business authority, with audit trail. | Per approved function and workflow. | Not necessarily school-wide by default. | Per approved scope. | Cannot self-grant all permissions if SoD applies. |
| Export worker | No user-facing UI access. | No. | Processes valid assigned jobs only. | Reads/writes only files needed for job. | No. |
| CI/CD service | No learner data read access. | No. | No. | No. | Only deploy/config privileges for approved pipeline. |

This is an **illustrative design**, not a default policy for every educational system. Real matrices must clarify **tenants, term status, assignment relationships, sensitive data, specific fields**, and approval responsibilities. “Teacher” is a broad role; permission on a record depends on **the teacher’s relationship with that record**.

### 3.3. Dimensions of “least”

Permissions should stay minimal across multiple dimensions:

- **Action:** read-only instead of write/delete; separate `EXPORT` from `VIEW`.
- **Resource:** one assigned class or dataset instead of the entire system.
- **Environment:** staging does not default to production access; CI deploy cannot read production DB.
- **Time:** time-limited privileges for short tasks or emergencies.
- **Data:** only required fields; exports may contain more data than screen views.
- **Sensitivity:** IAM administration, policy modification, and audit-log deletion require tighter controls than routine reads.
- **Access origin:** device, network, and authentication-level conditions may be added based on risk; however, they do not replace resource-level permissions.

## 4. Enforcement mechanisms for least privilege

### 4.1. RBAC, ABAC, and relationship-based access

| Model | Decision based on | Fit for | Watch-outs |
| --- | --- | --- | --- |
| **RBAC** | Assigned roles and role permissions. | Functional groups like `STUDENT`, `TEACHER`, `PLATFORM_OPERATOR`. | Role `TEACHER` does not say which class; easy scope creep when roles are too generic. |
| **ABAC** | Attributes of subject, resource, action, and context. | Tenant, data sensitivity, time or environment conditions. | Attribute sources must be trusted and timely; complex rules are hard to audit. |
| **Relationship-based / ReBAC** | Relationships between subject and resource. | Instructor assigned to class; profile owner; org member. | Must manage relationship lifecycle, inheritance, and permission changes. |
| **ACL** | List of subjects/groups authorized on a resource. | Private files, specifically shared objects. | Lists can bloat, becoming hard to review and revoke. |
| **Policy-based access** | Decisions from policies combining multiple conditions. | Multi-service systems with varying sensitivity levels. | Requires consistent enforcement points, rule versioning, testing, and monitoring. |

In practice, models are **combined**: RBAC defines usable function classes; ABAC or relationships decide whether a subject **has rights on a specific record**; IAM restricts service accounts; extra conditions mitigate high-risk actions.

### 4.2. Decision point and enforcement point

A system may separate:

- **Policy Administration Point (PAP):** where policies and versions are managed.
- **Policy Decision Point (PDP):** where subject, action, resource, and conditions are evaluated to allow/deny.
- **Policy Enforcement Point (PEP):** where requests are blocked if the decision does not allow.
- **Policy Information Point (PIP):** where trusted attributes and relationships are supplied for decisions.

This is a **reference architecture model**, not a requirement that every system deploy four distinct products. In a Spring Boot application, controllers/services may act as enforcement while a domain policy method makes decisions using DB-stored relationships. Crucially: **every sensitive access path must pass through appropriate controls** and entitlement data sources must be trustworthy.

```mermaid
flowchart LR
    U["Client / User"] -->|"Request resourceId"| PEP["API/service: enforcement"]
    PEP --> PDP["Authorization policy decision"]
    PDP --> PIP[("Identity + assignment + resource ownership")]
    PDP -->|"Permit / Deny"| PEP
    PEP -->|"Only when Permit"| DB[("Learning data")]
    PEP --> LOG[("Audit events")]
    ATK["User alters resourceId"] -.-> PEP
```

**Never trust the client**: hiding an “Export” button in the frontend helps UX but does not replace server checks. Clients can alter URLs, request bodies, query parameters, or send requests directly.

### 4.3. Deny by default and inherited privileges

The default rule should be **no permission until an explicit basis to allow exists**. Yet `denyAll` on one endpoint does not prove secondary paths, background jobs, or storage are protected. A role may inherit permissions from multiple groups, or cloud policies may combine multiple grant sources; **effective permissions** must be computed rather than reading one configuration line.

During design, inspect for “hidden privilege expansions” such as:

- An `EDITOR` role implicitly granted `DELETE` or `EXPORT`.
- A group inheriting admin rights from a parent group.
- One service account shared across multiple microservices.
- Wildcard `*` permissions or admin actions assigned account/project-wide.
- Test-environment accounts using production credentials.
- Export files having download URLs or bucket policies broader than API-granted permissions.

## 5. Least privilege in Java/Spring Boot

### 5.1. Business scenario

The `learning-progress-api` service exposes endpoints:

```text
GET  /api/learners/{learnerId}/progress
POST /api/courses/{courseId}/grades/exports
GET  /api/exports/{exportId}/download
```

A learner may read their own progress. An instructor assigned to a class may view and export data for that class. An export worker produces files per approved jobs. A common mistake is checking only `hasRole('TEACHER')` without verifying **the relationship between the instructor and the requested class**.

**Security requirement `SEC-LP-01`:** Every path reading or exporting personal data must enforce permissions server-side by subject, action, and resource; unauthorized subjects must be denied before data is returned or jobs take effect.

### 5.2. Securing the service layer with method security

An illustrative example using Spring Security:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
class ProgressService {
    private final ProgressRepository progressRepository;

    ProgressService(ProgressRepository progressRepository) {
        this.progressRepository = progressRepository;
    }

    @PreAuthorize("@progressAccess.canRead(authentication, #learnerId)")
    public ProgressView getProgress(long learnerId) {
        return progressRepository.loadView(learnerId);
    }
}

@Service
class CourseExportService {
    private final ExportJobRepository exportJobs;

    CourseExportService(ExportJobRepository exportJobs) {
        this.exportJobs = exportJobs;
    }

    @PreAuthorize("@courseAccess.canExport(authentication, #courseId)")
    public ExportJobId requestExport(long courseId) {
        return exportJobs.enqueue(courseId);
    }
}
```

In this example, `progressAccess` and `courseAccess` are **hypothetical policy beans** that must verify permissions against trusted server sources. `ExportJobRepository`, `ProgressRepository`, and DTO types are also illustrative application components, not built-in Spring Boot APIs. Production safety also requires:

- Ensuring method security is **genuinely enabled and applied via Spring proxies**; self-invocation or paths bypassing the service must be inspected.
- Policy must distinguish learners, instructors, classes, and assignment statuses—not just `hasRole('TEACHER')`.
- Avoid feeding `role`, `ownerId`, or `tenantId` from the request into policy as trusted attributes; source them from controlled identity and ownership stores.
- Control **export download access** separately from job creation; temporary time-bound URLs do not prove recipient authorization.
- Apply authorization and record filtering on alternate access paths, including batch jobs, admin endpoints, and exports.
- Account for race conditions if permissions change between check and use; download time may require re-checking.

### 5.3. Domain-layer policy decision pattern

To avoid checking only broad roles, a decision method can explicitly take trusted input data:

```java
@Component("courseAccess")
class CourseAccessPolicy {
    private final CourseAssignmentRepository assignments;

    CourseAccessPolicy(CourseAssignmentRepository assignments) {
        this.assignments = assignments;
    }

    public boolean canExport(Authentication auth, long courseId) {
        if (auth == null || !auth.isAuthenticated()
                || auth instanceof AnonymousAuthenticationToken) {
            return false;
        }
        String subjectId = auth.getName();
        return assignments.isActiveTeacherOfCourse(subjectId, courseId);
    }
}
```

This is **teaching code**, assuming `Authentication.getName()` is a safely mapped system subject ID, `assignments` queries active assignment relationships, and no special export privileges exist outside this policy. Real applications may also need valid role checks, tenant checks, timestamps, account lock status, and data type checks. **Do not apply verbatim** if identity sources use mutable usernames or multiple tenants; use stable identifiers within scope.

### 5.4. Testing real permissions without mocking away the policy

Suppose integration tests have fixtures: `student-a` owns `learnerId=42`; `student-b` has no access to that profile; `teacher-a` is assigned to `courseId=7`, while `teacher-b` is unassigned.

```java
@SpringBootTest
@AutoConfigureMockMvc
class LeastPrivilegeAuthorizationIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "student-a", roles = "STUDENT")
    void ownerCanReadOwnProgress() throws Exception {
        mockMvc.perform(get("/api/learners/42/progress"))
               .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "student-b", roles = "STUDENT")
    void anotherStudentCannotReadProgress() throws Exception {
        mockMvc.perform(get("/api/learners/42/progress"))
               .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void teacherNotAssignedToCourseCannotRequestExport() throws Exception {
        mockMvc.perform(post("/api/courses/7/grades/exports")
                .with(csrf()))
               .andExpect(status().isForbidden());
    }
}
```

These test cases **only illustrate** structure; Spring Security test support, MockMvc, routes, fixtures, data access, and CSRF must be configured per actual mechanisms. `csrf()` is required when CSRF protection applies; never disable security filters just to make tests pass. Also test `teacher-a` allowed, unauthenticated accounts, wrong roles, revoked access, cross-tenant, download URLs, and export file permissions.

**Distinguish `403` for the right reason:** a request can fail due to CSRF, missing route, or test misconfiguration rather than least-privilege checks. Positive controls, tracing the actual policy path, and verifying no job creation/data reads occur on denial are required.

### 5.5. Enforcing permissions right at the data layer

When querying data from a DB or cache, avoid **loading everything and filtering on the frontend**. APIs should query using **IDs and server-derived authorization predicates**, or apply DB row-level security if designed and verified. Application-layer and DB-layer authorization can act as **complementary layers**, rather than assuming one replaces the other.

For example, a class-scoped query must bind parameters safely and ensure `teacherId` comes from authenticated identity; meanwhile, direct DB access privileges of the service account must be independently restricted. Do not treat `WHERE teacher_id = ?` alone as proof of authorization if client values are passed or secondary queries omit the predicate.

## 6. Least privilege for workloads and infrastructure

An application may enforce user permissions tightly yet remain exposed if the **service runtime account** holds administrative rights over the entire infrastructure, database, or file store.

### 6.1. Service accounts and machine identities

Apply these principles:

- **One identity per distinct responsibility**, avoiding sharing one service account across export workers, APIs, and CI when privilege needs differ.
- Separate read, write, delete, admin, and grant-management permissions appropriately; do not assign `ADMIN` when only `READ` is needed.
- Grant access only to specific resources, cloud accounts/projects, or namespaces; avoid `*` whenever narrower identification is possible.
- Avoid **long-lived static credentials** when infrastructure supports workload identity, short-lived tokens, and appropriate rotation/revocation.
- Never place secrets in images, repositories, tickets, or logs; inspect secret store permissions and deployment paths.
- Track unused accounts, temporary privileges, and decommissioned services.

**Least privilege must be based on designed legitimate operations**, not solely recent usage statistics. A permission used only for incident recovery may be legitimate despite not appearing in logs for a month; tie it to explicit duties and conditions.

### 6.2. Scoped Kubernetes RBAC example

Suppose a workload only needs to **read one ConfigMap** in its namespace, without listing the whole namespace. Example:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: learning-prod
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-export-settings
  namespace: learning-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["progress-export-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: learning-prod
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: learning-prod
roleRef:
  kind: Role
  name: read-export-settings
  apiGroup: rbac.authorization.k8s.io
```

In this example, the **Role** is restricted to one namespace, resource `configmaps`, name `progress-export-settings`, and verb `get`; it does not grant `list`, `watch`, `update`, `delete`, or cross-namespace access. Actual deployments must set the right `serviceAccountName`, define Kubernetes API token needs, and verify effective permissions. Workloads **not needing to call the Kubernetes API** typically should not auto-mount API tokens.

**Important limitation:** Kubernetes RBAC on ConfigMaps does not restrict database, object storage, network, or cloud IAM access. Those privileges live in separate mechanisms and must be assessed independently. A `RoleBinding` also does not prove the live workload actually uses that ServiceAccount unless verified against the deployment.

### 6.3. Data and storage

For the export worker, inspect:

| Layer | Least privilege question | Evidence |
| --- | --- | --- |
| **DB** | Does the worker read only necessary tables/views/queries? Does it hold unnecessary DDL/DROP rights? | Live DB role grants, denied-privilege tests, query review. |
| **Object storage** | Does the worker write only to approved buckets/prefixes, or can it read/delete any object? | Actual IAM/bucket policies, allow/deny operation tests. |
| **Queue** | Does it consume only the service’s job queue and publish scoped outcomes? | Queue policy, runtime principal, tests. |
| **Kubernetes/cloud** | Does it need an API token, deployment edit rights, or namespace-wide secret reads? | ServiceAccount/RoleBinding, workload identity, effective permissions. |
| **Logging/telemetry** | Can it emit audit events without modifying/deleting central logs? | Log sink permissions, end-to-end event tests, retention settings. |

For services running across environments, production rights should not automatically be granted to local developer accounts simply for debugging convenience. Support paths require **authorized, time-bound, auditable access with data protection measures**.

## 7. Verifiable access lifecycle

Least privilege is **a state to maintain**, not just initial provisioning.

```mermaid
flowchart TD
    A["Business need / specific task"]
    B["Request minimal privilege + scope + duration"]
    C["Risk assessment and SoD check"]
    D{"Authorized approval?"}
    E["Deny / adjust / request more info"]
    F["Provision via auditable workflow"]
    G["Verify runtime effective permissions"]
    H["Monitor usage, drift alerts, periodic reviews"]
    I{"Task change / expiry / anomaly detected?"}
    J["Revoke or reduce privilege, verify effect"]
    K["Update evidence, findings, and residual risk"]
    A --> B --> C --> D
    D -->|No| E --> B
    D -->|Yes| F --> G --> H --> I
    I -->|No| H
    I -->|Yes| J --> K --> H
```

### 7.1. Joiner–Mover–Leaver (JML)

- **Joiner:** new accounts receive only privileges needed for approved positions and tasks; do not grant default admin sets “for convenience.”
- **Mover:** when an instructor switches classes or staff change roles, **revoke old permissions** and establish new ones rather than simply accumulating roles.
- **Leaver:** disable privileges, sessions/tokens, and related access paths per procedure; preserve proof of effectiveness in source systems, including secondary systems.

If permissions are cached or tokens remain valid after relationship revocation, clearly define **revocation latency** requirements. Removing an IAM group does not prove issued tokens are no longer accepted; verify token TTL, revocation, and risk limits.

### 7.2. Periodic access review

A meaningful review must:

1. Pull a complete **population**: human users, service accounts, direct, inherited, temporary, and privileged grants.
2. Reconcile against assets, owners, duties, grant dates, expiry dates, and approval sources.
3. Require authorized reviewers to make `KEEP`, `REVOKE`, or `INVESTIGATE` decisions with justification.
4. Prevent self-approval of sensitive permissions or apply independent compensating controls for small teams.
5. Execute revocations in **source systems**, then re-verify effective permissions and update records.
6. Log findings and escalate excessive privileges, missing data, or overdue items.

**Review completion does not equal permission revocation.** A “100% reviews completed” dashboard means little without knowing scope, decision quality, omitted permissions, and execution status.

### 7.3. Temporary access, JIT, and break-glass

Special privileges needed only for deployments or incident investigation can be granted via **JIT** with request, justification, proper approval, TTL, and audit. During emergencies, **break-glass** can use streamlined playbook approvals, yet post-use behavior must be controlled:

- Bound subjects, functions, assets, environments, and **durations** as tightly as reasonable.
- Enforce appropriate strong authentication and keep trusted identity sources.
- Generate alerts upon special privilege use and preserve audit logs.
- Revoke or expire post-task, verifying no unintended lingering access.
- Conduct post-incident review: who activated, why, what was done, whether any controls/secrets changed.

Never leave permanent admin privileges enabled simply because “emergencies happen occasionally.” However, JIT mechanisms must still guarantee **availability in emergencies** per availability objectives; test procedures and backup responders.

## 8. Separation of duties and non-self-approval

**Least privilege** limits individual permissions; **separation of duties** prevents one subject from holding conflicting combinations enabling fraud or evidence tampering. One person might legitimately perform **one** action, yet should not **propose, approve, execute, and self-verify** the same high-risk change.

| Activity | Conflict to watch | Control approach |
| --- | --- | --- |
| Requesting and approving permission changes | Requester self-grants privileges. | Two-person rule or independent authorized reviewer; workflow logging and verification. |
| Editing grades and deleting audit logs | Could alter data and erase traces. | Separate grade-write permissions, log administration, and retention policies. |
| Deploying code and accepting standard waivers | Could bypass gates under release pressure. | Risk owner/policy owner decides; gates prohibit self-status overrides. |
| Managing backups and deleting all copies | Could render data unrecoverable. | Restrict delete privileges, independent retention, and restore tests. |
| Administering IAM and reviewing own access | Review lacks independence. | Alternate reviewer, audit trails, and compensating controls. |

SoD does not always require splitting into separate departments in small teams. Scheduled independent approvals, tamper-resistant logging, post-event reviews, or automated condition checks may be used. However, compensating measures must be **risk-assessed**, not assumed equivalent out of convenience.

## 9. Measuring, detecting drift, and assessing residual risk

### 9.1. Verifiable control statements

| Control ID | Control statement | Verification | Evidence |
| --- | --- | --- | --- |
| `LP-APP-01` | APIs reading/exporting learner data must enforce server-side resource authorization. | Positive/negative identity/resource tests; access path reviews. | Per-build CI runs, policy reviews, runtime verification. |
| `LP-IAM-02` | All production privileged access must have owner, justification, approval, and scope. | Reconcile IAM grants against approvals, including inherited rights. | Source IAM exports, approval/audit records. |
| `LP-JIT-03` | Temporary privileges expire or are revoked upon task completion. | Test expiration and verify rights no longer apply. | TTL metadata, revoke events, effective permission check results. |
| `LP-SVC-04` | Workloads hold only API/DB/storage rights required for approved duties. | Role/IAM reviews, test unauthorized operations. | ServiceAccounts, cloud/DB grants, runtime identities. |
| `LP-REV-05` | In-scope access is reviewed on triggers/schedule, with revocations verified. | Population reconciliation, decision sampling, post-revoke IAM tests. | Snapshots, per-grant decisions, tickets, and tests. |
| `LP-SOD-06` | Conflicting privilege combinations are prevented or have approved compensating controls. | Test non-self-approval, review conflicting grants. | Workflow logs, approval matrices, exception records. |

A good control statement specifies **exact scope, state to maintain, acceptance criteria, accountable owner, and verification triggers**. Never collapse everything into “least privilege = yes” and assume one IAM screenshot proves it all.

### 9.2. Inherent risk and residual risk

Suppose the export worker has bucket admin and `DELETE` permissions across all objects. Inherent risk may include **mass data exposure or loss** if credentials leak or jobs malfunction. After restricting to read access on assigned sources and write access to a specific prefix, risk decreases. Yet **residual risk** still includes mis-authorized file download paths, unintended bucket settings, or broadly privileged secondary accounts.

Do not quantify risk reduction by subtracting fixed points per control. Assess threat paths, exploitability, impact, verified control effectiveness, and **uncertainty**. In particular, permissions “looking narrow” in IaC may not be narrow at runtime if another RoleBinding, IAM policy, or group grants additional privileges.

### 9.3. Useful metrics

| KRI/KPI | Question | Pitfall to avoid |
| --- | --- | --- |
| Identities with standing admin rights | Which rights can move to JIT or shrink in scope? | Fewer accounts do not ensure each account has fewer rights. |
| % of grants with valid approval and owner | Does provisioning follow process? | Approval alone does not prove necessity or timely revocation. |
| Overdue temporary privileges | Are JIT and access expiry working? | Expired metadata does not prove tokens/sessions are invalid. |
| % of permissions reviewed across full population | Are excess privileges detected? | Counting completed tickets may omit service accounts. |
| Time from revoke decision to verified removal | Is revocation timely? | Must measure across source IAM/DB and relevant token policies. |
| Privilege drift or policy bypass detections | Do runtime rights still match baseline? | Zero detections may indicate poor monitoring coverage. |
| Negative authorization test ratio on sensitive paths | Are “not permitted” cases tested properly? | Passing tests do not cover uninventoried endpoints. |

An assurance report should break out **unknown-owner permissions**, **unverified permissions**, **valid exceptions**, and **actual privilege reductions**, rather than rolling everything into one green percentage.

## 10. Claim – Argument – Evidence for least privilege

### 10.1. Building a clearly scoped claim

**Claim:** “In release R and the inventoried progress API scope, users lacking permission on a learner profile cannot read or export that profile’s data; associated service accounts hold only approved necessary resource permissions in production.”

This is a **multi-part claim**. Without sufficient evidence for both application behavior and infrastructure privileges, split it into narrower claims rather than marking the whole `PASS`.

**Argument:**

1. Business roles, objects, and per-profile permission rules are explicitly defined; clients are not trusted entitlement sources.
2. All in-scope read, download, and export API paths enforce server-side checks against current data relationships.
3. Allow/deny tests and code reviews support conclusions on authorization logic effectiveness in the target build.
4. Service accounts, DB/storage privileges, and runtime identities are reconciled against baselines and minimum required actions.
5. Privileged rights and exceptions have authority, expiry, and audit trails; permission changes trigger reassessment.

**Evidence:**

| Argument pillar | Evidence type | Scope and limitations |
| --- | --- | --- |
| Valid permission relationships | Access matrix, assignment data, per-resource policies. | Relationships may change after sampling time. |
| Server enforcement | Code/policy reviews, integration security tests, and negative tests. | Tests must traverse real security chains; inspect secondary endpoints. |
| Narrow service accounts | IAM/DB grants, K8s Role/RoleBindings, live identity verification. | Multiple policies may combine privileges; check effective permissions. |
| Properly approved rights | Requests, approvals, role mappings, SoD policies, audit trails. | Approval does not prove runtime permissions match. |
| Revocation and temporary grants | Revoke events, post-expiry access attempts, session/token behavior. | Group removal may not immediately invalidate tokens. |
| Monitoring and drift | IAM change alerts, review outcomes, findings, and retests. | Absence of alerts does not prove absence of excess rights. |

**Claim limitations:** Some privileges may stem from inherited groups or cloud accounts outside inspected systems. Staging tests do not prove production. Conclusions must state version, environment, IAM scope, observation timestamp, and remaining gaps.

### 10.2. Illustrative verification record

```yaml
control_id: "LP-APP-01"
related_controls: ["LP-IAM-02", "LP-SVC-04", "LP-REV-05"]
system: "learning-platform"
scope:
  service: "learning-progress-api"
  environment: "production"
  release: "<deployed-release-id>"
  data: "learner-progress"
threats:
  - "Cross-account progress disclosure"
  - "Excessive privilege of export worker"
requirements:
  - "Object-level authorization for all relevant API paths"
  - "Runtime workload privileges match approved minimum"
owners:
  service_owner: "<role>"
  platform_operator: "<role>"
  assurance_reviewer: "<role>"
verification:
  - check: "Cross-account read and export denied"
    status: "INSUFFICIENT_EVIDENCE"
    evidence_ref: "<actual-test-run>"
  - check: "Effective permissions of export worker"
    status: "INSUFFICIENT_EVIDENCE"
    evidence_ref: "<actual-runtime-iam-check>"
  - check: "Access review and revocation"
    status: "INSUFFICIENT_EVIDENCE"
    evidence_ref: "<actual-approval-and-revoke-record>"
residual_risk: "UNDER_REVIEW"
uncertainties:
  - "Related download endpoint has not been assessed"
  - "Inherited cloud IAM grants not yet reconciled"
reassess_on:
  - "Change in role mapping, API, workload identity or IAM"
```

This is a **template record**, not actual verification. Without real artifacts, `INSUFFICIENT_EVIDENCE` must remain. In particular, never attach credentials, live tokens, or raw personal data into broadly shared audit reports; evidence requires proper access control and retention.

## 11. Handling findings, exceptions, and remediation

When a security test shows a learner can read another person’s data, that is evidence of **control FAIL** under tested conditions; it may require blocking a release and evaluating incident indicators if found in a live environment. When the export worker’s effective permissions cannot be determined due to a broken inspection tool, that is an **evidence gap**, proving neither right nor wrong permissions.

### 11.1. Three assessment statuses

| Status | Meaning | Action |
| --- | --- | --- |
| **PASS within scope** | Requirement and related cases verified sufficiently at specified version/environment. | Record scoped conclusion, continue monitoring, and reassess on changes. |
| **FAIL** | Observed violation of least privilege or mandatory test failure. | Open finding, classify risk, narrow privileges/fix authorization, and retest. |
| **INSUFFICIENT_EVIDENCE** | No valid result or IAM/test sources lack coverage. | Collect evidence, refrain from passing conclusion; escalate if impacting release/risk limits. |

**Policy exceptions** apply only when policy permits and an authorized approver accepts exact scope, residual risk, compensating controls, expiry, and review conditions. It does not mean every excess privilege or authorization flaw is acceptable. Approving an exception also **does not turn a FAIL test into a PASS**.

### 11.2. Remediating over-scoped privileges

1. **Document:** subject, resource, over-granted action, grant source, environment, timeline, and preserved evidence.
2. **Triage:** inspect affected data and activity, signs of abuse, and incident response needs.
3. **Contain per authority:** reduce scope, disable access paths, or revoke tokens per runbook when needed; avoid destroying evidence.
4. **Fix root cause:** role mappings, policies, IAM inheritance, authorization code, account lifecycle, or approval processes.
5. **Verify:** test permitted rights still work and unpermitted rights are denied; check effective permissions post-fix.
6. **Independent verification:** reviewer checks results against threat paths, never closing findings merely because a pull request merged.
7. **Prevent recurrence:** add negative tests, baselines, policy-as-code, IAM reconciliation, and review triggers.

## 12. Common mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| “Logged in means allowed to access.” | BOLA/IDOR exposes other profiles. | Server-side authorization by subject, action, and resource. |
| “TEACHER role suffices to view all classes.” | Expands role privileges to unassigned data. | Verify active instructor–class relationship. |
| “Hiding the UI button blocks it.” | Users can invoke APIs directly. | Server-side PEP; test unauthorized requests. |
| “Internal service accounts should have admin for convenience.” | Credential leaks or bugs create huge blast radius. | Narrow rights per workload/resource/action; test denied actions. |
| “Sharing one service account is simpler.” | Cannot distinguish functions or trace workload accountability. | Split identities by duty and owner when appropriate. |
| “Removing the IAM role completes revocation.” | Tokens/caches/sessions may retain access for a window. | Check effective permissions and revocation/TTL mechanisms. |
| “IAM report is enough because CSV exported.” | Misses inherited rights, service accounts, or alternate sources. | Reconcile population and entitlement layers. |
| “Disabling all special privileges is safest.” | Loses recovery/response capability, driving uncontrolled workarounds. | Time-bound JIT/break-glass, logging, tested procedures, post-review. |
| “A 403 test proves authorization works.” | Request might fail due to CSRF, routing, or other config. | Include positive controls and inspect real policy paths. |
| “No alerts means no privilege drift.” | Monitoring may lack coverage or be disabled. | Independently verify configuration and alert quality. |
| “Approved exception means least privilege passes.” | Excess privilege remains; risk reporting distorted. | Track residual risk and exception conditions separately. |
| “Source code is fixed so production is safe.” | Production may run an older build or IAM config. | Verify build, identity, and effective permissions post-deploy. |

## 13. Practical scenario: over-privileged access in a learning platform

**Context:** `learning-progress-api` runs Spring Boot alongside an export worker on Kubernetes. A review uncovers:

- The controller checks only `hasRole('TEACHER')` for exports; no instructor–class relationship check.
- The export worker runs with a shared service account used across deployed services; this account can modify ConfigMaps and read Secrets across multiple namespaces.
- The worker uses cloud credentials able to read, write, and delete all project buckets, though jobs only write files to one dedicated prefix.
- Instructor `teacher-a` recently stopped teaching class 42, yet previously issued tokens are still accepted and cached assignments have not refreshed.
- Last month’s access review dashboard shows `100% Completed`, yet excluded service accounts and lacked evidence reconciling requested revocations.

### 13.1. Exercises

1. Write at least **four distinct threat scenarios**, naming subject, over-scoped privilege, asset, and consequence. Distinguish application flaws from IAM/workload flaws.
2. Design a **subject–action–resource–context matrix** for learners, assigned/unassigned instructors, export worker, CI/CD, and Operators.
3. Explain how to fix export authorization. Why are the `TEACHER` role and an authenticated token insufficient?
4. Write **control statements** for per-class export access, worker IAM limits, temporary privileges, and review/revocation.
5. List **positive and negative tests** for the API, including when an instructor loses access and when downloading files from earlier jobs.
6. Propose how to **split service accounts** and limit DB, object storage, and Kubernetes permissions for the worker. How do you verify effective permissions post-deploy?
7. Build **Claim – Argument – Evidence** for one control; highlight assumptions needing tests and how to represent missing evidence.
8. Identify conditions requiring an incident, escalation to the risk owner, when an exception could be considered, and evidence required before closing findings.

### 13.2. Self-check hints

An instructor holding the `TEACHER` role does not prove access to class 42. Check trusted assignment relationships and consider revocation timing across permissions/tokens/caches, not only `hasRole`. The worker should not share deployment identities if duties do not require deploy privileges; cloud accounts must be scoped to resources and actions used by jobs. K8s RBAC, database grants, and bucket IAM must be checked separately because they do not substitute for each other.

Items lacking evidence—such as inherited permissions or uninspected instances—must remain **`INSUFFICIENT_EVIDENCE`**; reproducible unauthorized access is **`FAIL`** within tested scope. Never conclude real leakage occurred solely because a flaw exists; inspect logs, exposure windows, and affected data per response procedures. A review ticked “completed” does not prove all rights were revoked and verified.

## Summary

**Least privilege** requires granting and maintaining **the right permissions, right actions, right resources, right environments, and right durations** for each human or workload, beyond merely naming roles sensibly. In a **security assurance** program, you must connect **risks → authorization requirements → access policies and enforcement points → runtime grants → positive/negative tests → evidence → review/revocation → residual risk**. Actual least privilege effectiveness depends on **business-aligned permission design, consistency across infrastructure layers, evidence quality, and re-verification mechanisms as context evolves**.
