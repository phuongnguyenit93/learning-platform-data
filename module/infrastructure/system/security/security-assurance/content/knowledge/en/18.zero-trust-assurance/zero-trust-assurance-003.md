# Use Least Privilege: Constraining Permissions in a Zero Trust Architecture

An employee needs to read their team's revenue report. Their account is added to the `finance-users` group, yet that group has permission to read every report across the company, download customer data, and access the production environment. An invoice-processing service also shares credentials with an analytics job. When the job is compromised, the attacker can use the service's permissions to read data outside its intended scope.

In both cases, identities may have been properly authenticated. The issue lies in **permission scope exceeding what is necessary**. Zero Trust requires evaluating each access request based on identity, resource, action, and context; the **least privilege** principle restricts the permissions a subject actually needs to complete a task within an approved scope.

In the **Zero Trust assurance** chapter of the SECURITY_SECURITY_ASSURANCE module, learning least privilege goes beyond creating low-privilege roles. You must prove that permissions are properly designed, assigned to the right subjects, scoped and time-bounded, enforced at every access path, reviewed and effectively revoked, and backed by reliable evidence throughout the lifecycle.

> **Core principle:** Grant only the permissions needed for a specific **subject, action, resource, scope, and time window**. If a mandatory condition cannot be verified, the access decision must follow approved fail-safe behavior. Granted permissions must be monitored and revoked when the task or justification ends.

## 1. What is Least Privilege?

**Least privilege** is the security principle whereby every user, process, application, service account, workload, or administrator is granted only the **minimum level of permission necessary** to perform an authorized task.

A least-privilege decision needs to answer:

- **Who:** Which subject is requesting access? From which source was the identity authenticated?
- **What action:** Does the subject need to read, write, modify, delete, sign, deploy, or administer?
- **Which resource:** Which resource, record, tenant, project, environment, or object?
- **Which scope:** How narrow are the specific data and operational boundaries?
- **When:** When do permissions start and end? Is temporary assignment required?
- **Under what context:** Do device, workload, network location, risk level, session state, and approvals meet policy?
- **Who approved:** Who holds approval authority and what evidence supports the decision?
- **How verified:** How is enforcement tested across APIs, databases, cloud control planes, and indirect paths?

Least privilege applies across multiple layers:

| Subject | Minimum permission example |
|---|---|
| Support staff | View only assigned tickets; mask sensitive data unnecessary for support |
| Accountant | Read and reconcile invoices for assigned units; cannot alter IAM permissions |
| Database administrator | Perform specific operational tasks via time-bounded privileged accounts |
| Backend service | Read only tables/buckets and invoke only APIs required for functionality |
| Batch worker | Process only authorized queues, tenants, and job types |
| CI/CD runner | Deploy only targeted apps and environments after approved release conditions |
| Auditor | Read evidence and configs within audit scope; no production modification rights |
| Break-glass operator | Use emergency access per incident, time-bounded, monitored, and post-reviewed |

### 1.1. Least privilege is more than "fewer roles"

A role named `READ_ONLY` may still read all PII, trade secrets, or every tenant's data. An `ADMIN` role may be used even for minor tasks like checking service status. Thus, a role name does not prove privilege level.

Inspect **effective permissions**: actual privileges resulting from combining group memberships, role inheritance, policies, resource ACLs, cloud IAM, database grants, token claims, delegation, service accounts, and indirect access paths.

For example, a user lacking direct `DELETE` permission may hold permission to call an admin API that schedules a data-deletion job; effective permissions can still result in deletion. Assurance must evaluate **paths to achieving an action**, not just a single ACL line.

### 1.2. Least privilege and Zero Trust

Zero Trust does not implicitly trust subjects merely because they are inside the internal network, logged in earlier, or belong to a familiar group. Every request must be evaluated against policies matching the resource and context.

Least privilege is a crucial principle for limiting consequences when:

- A user account is compromised.
- A device no longer meets security requirements.
- A workload is breached.
- A token or session is stolen.
- A group or role is misconfigured.
- An administrator makes a mistake or abuses access.
- A service becomes a confused deputy for a lower-privileged subject.

**Authentication** verifies identity; **authorization** decides permitted actions; **least privilege** limits the extent of permissions authorization can grant.

## 2. Distinguishing related access concepts

| Concept | Meaning | Assurance question |
|---|---|---|
| **Least privilege** | Minimum permissions needed | Does the subject hold more access than the task requires? |
| **Need to know** | Access only information required for the job | Can they view data outside their area of responsibility? |
| **Default deny** | Reject when no allow rule exists | Does missing or indeterminate policy fail safely? |
| **Separation of duties (SoD)** | Divide sensitive actions across distinct roles | Can one person initiate, approve, and finalize a critical transaction? |
| **Just-in-time (JIT) access** | Grant permissions when needed for a bounded period | Do privileges expire automatically and get effectively revoked? |
| **Just-enough administration (JEA)** | Allow only required administrative operations | Does an admin get a root shell when only one specific action is needed? |
| **Privileged access management (PAM)** | Manage privileged accounts, sessions, and actions | Are credentials, sessions, approvals, and audits controlled? |
| **Zero Standing Privilege (ZSP)** | Minimize permanent privileged access; grant on demand | Can standing admin rights be eliminated while sustaining operations? |
| **Access recertification** | Periodically review and confirm permissions remain appropriate | Do owners review accurate populations and effective privileges? |
| **Attribute-based access control (ABAC)** | Decisions based on subject, resource, action, and environment attributes | Where do attributes originate, and are they fresh and trustworthy? |

These concepts complement each other. JIT shortens privilege duration; JEA restricts actions; PAM manages sessions and credentials; recertification reviews permissions periodically. No single mechanism guarantees least privilege if scope, policy, or enforcement is flawed.

## 3. Why overly broad permissions create risk

### 3.1. Expanding blast radius

When an account is compromised, an attacker can act within that account's permissions. The broader the permissions, the larger the set of resources and actions impacted.

Examples:

- A reporting account needing only aggregated data holds read rights across the entire customer table.
- An email-sending worker is granted read access to all secrets in a namespace.
- A CI runner needing to deploy one service holds `cluster-admin` privileges.
- An employee supporting tenant A can access tenant B.
- An operations account can modify logs or disable alerts needed for auditing.

### 3.2. Risk from accumulated permissions

Permissions tend to grow over time:

- Employees transfer teams while old permissions remain unrevoked.
- Temporary production access for a project is forgotten and left open.
- Nested groups grant indirect permissions invisible to reviewers.
- Service accounts get reused across multiple applications.
- Roles are widened to fix an incident and never narrowed back.
- A vendor account stays active after the contract ends.

This is **privilege creep**. Inspecting only direct role lists can miss inherited permissions, group grants, policies, and secondary accounts.

### 3.3. Overly broad access also undermines accountability

When multiple people or workloads share a single credential, logs may record only one generic principal. It becomes hard to determine who executed an operation, which job initiated a request, or which approval backed the action.

Least privilege must pair with **individual identities, traceability, and auditing**. Shared accounts can erode accountability even when their permissions are limited.

## 4. Access decision model in Zero Trust

A conceptual model may include:

- **Policy Enforcement Point (PEP):** enforcement point permitting or denying requests.
- **Policy Decision Point (PDP):** component evaluating policy.
- **Policy Administrator (PA):** component orchestrating provisioning or termination of access paths based on policy decisions.
- **Policy Information Point (PIP):** attribute/context sources such as identity, device posture, resource classification, and risk signals.

Naming and separation vary across architectures. What matters is knowing **who decides, who supplies attributes, and where enforcement occurs**.

~~~mermaid
flowchart LR
    S["Subject / Workload"] --> PEP["Policy Enforcement Point"]
    PEP --> PDP["Policy Decision Point"]
    ID["Identity provider"] --> PIP["Policy Information / Context"]
    DEV["Device posture"] --> PIP
    RES["Resource classification"] --> PIP
    RISK["Risk / session signals"] --> PIP
    PIP --> PDP
    PDP --> PA["Policy Administrator"]
    PA --> PEP
    PEP --> R["Protected resource"]
    PDP --> AUD["Decision audit"]
    PEP --> AUD
~~~

### 4.1. Policies must consider multiple attributes

Decisions should not rest solely on `user belongs to finance`. They may need to consider:

- Subject identity and authentication strength.
- Workload identity, service account, or client certificate.
- Roles, groups, and delegated permissions.
- Resource owner, tenant, classification, and sensitivity.
- Action, method, operation, and requested scope.
- Device compliance or workload posture.
- Session age, risk signals, network context.
- Approvals, ticket/change references, and JIT duration.
- Account state, employment, vendor contract, or service lifecycle.

Not every request needs every attribute. Policies must select the **necessary and trustworthy set of attributes** for the risk level; adding signals also requires evaluating freshness, false positives, availability, and privacy.

### 4.2. Policy decision does not equal enforcement

A PDP may return PERMIT, yet if another service allows direct access to the database or object storage, requests can bypass the PEP. Assurance must map every path to a resource and verify **the PEP cannot be bypassed** within the threat model.

For instance, an API gateway checks permissions while the database user can read the whole schema. If the backend has SQL injection or another endpoint shares the DB credential, gateway limits alone may be insufficient.

## 5. Defining least privilege by action and resource

Permissions should be specified more concretely than a generic role name.

### 5.1. Permission model

~~~text
Principal : finance-analyst-17
Action    : report.read
Resource  : revenue-report
Scope     : tenant-A / department-3
Context   : managed-device, approved-session
Validity  : 2026-11-28T09:00Z to 2026-11-28T17:00Z
Approval  : ACCESS-REQ-1042
~~~

This is an illustrative example. In real systems, principal, scope, and context must come from authoritative sources, and expiry must be enforced at every point of use.

### 5.2. Resource hierarchy

~~~text
Organization
  ├── Tenant A
  │    ├── Department 1
  │    │    ├── Report X
  │    │    └── Report Y
  │    └── Department 2
  └── Tenant B
       └── Department 3
~~~

Permissions at the Organization level can inherit down to multiple tenants. A policy that looks like a single role can expand across thousands of resources. Review **inheritance semantics**, explicit deny/allow precedence, and how newly created resources are handled.

### 5.3. Keep scope as specific as possible yet operational

Too broad: `database.read`.

More specific: `invoice.read` on tenant A.

Task-specific: `invoice.read` for invoices belonging to assigned cases during case handling.

However, do not create millions of manual ACLs when policies can be expressed via attributes and relationships. The goal is the **smallest privilege that can be managed, understood, and verified**, not maximum complexity.

## 6. RBAC, ABAC, and ReBAC

### 6.1. Role-based access control (RBAC)

RBAC grants permissions via roles. For example, `REPORT_READER` permits reading reports within a defined scope.

Strengths:

- Easy to explain and govern when responsibilities are relatively stable.
- Integrates well with access reviews, SoD, and approvals.
- Avoids granting disconnected individual permissions.

Limitations:

- Roles can bloat and accumulate permissions.
- People with the same role may need different data scopes.
- Role inheritance/group nesting obscures effective permissions.
- A generic role may fail to capture tenant, resource, or duration.

RBAC needs role engineering, role owners, role mining/reviews, and effective permission checks.

### 6.2. Attribute-based access control (ABAC)

ABAC makes decisions based on subject, resource, action, and environment attributes.

~~~text
PERMIT if:
  subject.department == resource.department
  AND subject.role contains "REPORT_READER"
  AND subject.accountStatus == "ACTIVE"
  AND resource.classification <= subject.clearance
  AND environment.deviceCompliant == true
  AND request.action == "report.read"
~~~

Its strength is expressing dynamic conditions and granular scopes. Its limitation is dependence on **attribute quality**: provenance, updates, synchronization, missing-value handling, and decision explainability.

If the `department` attribute becomes stale after an employee transfers teams, ABAC may continue granting wrong access. If `deviceCompliant` cannot be fetched, policy must have defined fail-safe behavior.

### 6.3. Relationship-based access control (ReBAC)

ReBAC evaluates relationships between subjects and resources: owner, member, reviewer, assignee, parent-child, or delegated relationship.

Examples:

- Users can read a project when they are project members.
- Support agents view only tickets assigned to them.
- Managers view reports of direct-reporting teams per org hierarchy.
- Workloads read only objects belonging to jobs they are currently processing.

ReBAC fits when permissions depend on a relationship graph. Control **who can create/modify relationships**, whether relationships expire, and whether relationship changes take effect promptly.

### 6.4. Combining models

A system can use RBAC to determine functional permissions, ABAC to constrain context, and ReBAC to verify resource relationships. No single model is universally best.

| Use case | Illustrative combination |
|---|---|
| Read report | RBAC `REPORT_READER` + ABAC tenant/department + ReBAC assignment |
| Cloud administration | Operational role + JIT approval + device/session context |
| Workload accessing object | Workload identity + resource attributes + job ownership |
| Customer support | Support role + ticket assignment + field-level masking |
| CI/CD deploy | Pipeline identity + repository/branch/environment attributes + release approval |

## 7. JIT and JEA: right time, right level

### 7.1. Just-in-time access

JIT reduces standing privileges by granting permissions for a time window supporting a specific task.

A JIT request should record:

- Requesting person or workload.
- Resource/action/scope.
- Rationale and linked ticket/change/incident.
- Start time, expiry, and duration cap.
- Approver and separation-of-duties check.
- Device/session/MFA conditions if needed.
- Revocation method and post-expiry verification.
- Audit evidence of request, approval, activation, and use.

JIT is not simply adding an `expiresAt` column to a database. **Every enforcement point must actually reject access after expiry**, and old tokens/sessions/credentials must not retain privileges past design limits.

### 7.2. Just-enough administration

JEA restricts the set of administrative operations. Instead of granting a root shell, an operator may be permitted to:

- View status of a specific service.
- Restart a targeted workload.
- Read redacted logs.
- Run an approved runbook.
- Execute a specific migration with change approval.

JEA may use command allowlists or workflow APIs. Inspect commands with dangerous arguments, arbitrary shell execution capabilities, indirect invocation paths, and privileges of the process executing the command.

### 7.3. JIT/JEA do not eliminate the need for reviews

Someone might request temporary access repeatedly, effectively creating standing privilege. Monitor:

- Request frequency and duration.
- Approvers approving their own requests.
- Requests lacking tickets or corresponding work outcomes.
- Permissions remaining unrevoked after expiry.
- JIT scopes wider than the task.
- Frequent break-glass usage.

## 8. Privileged access and PAM

Privileged accounts can alter security controls, access sensitive data, administer infrastructure, or impact many users.

PAM may include:

- Privileged account inventory and ownership.
- Credential vaulting/rotation.
- JIT/JEA requests and approvals.
- Session brokering/recording where appropriate.
- MFA and device controls.
- Command/action restrictions.
- Auditing and alerting.
- Emergency access/break-glass.
- Periodic reviews and decommissioning.

### 8.1. Do not use admin accounts for daily work

Separating standard accounts from admin accounts reduces the risk of privileged actions occurring via phishing or compromised user applications.

An administrator can use a regular account to read email and a separate account for administration. Privileged accounts are activated only when needed and must adhere to appropriate policies.

### 8.2. Session management

For privileged sessions, check:

- Is the session bound to the right principal, ticket, target, and expiry?
- Can sessions be shared or switched to other accounts?
- Can credentials leak in clipboards, terminal history, or logs?
- Is the session terminated when approval expires or risk context changes?
- Can commands/actions be traced back to the executing individual?
- Are session recordings protected with appropriate retention?
- Does monitoring expose sensitive data outside scope?

Not every system needs full screen/terminal recording. Choose monitoring depth per risk, purpose, and applicable obligations.

## 9. Service identities and workload least privilege

Machine identities are often long-lived, automated, and granted broad permissions to avoid operational friction. This is a significant risk source in Zero Trust.

### 9.1. One workload, one appropriate identity

Do not share service accounts across workloads with different duties. If `invoice-worker` and `analytics-worker` share one credential, restricting privileges and attributing incidents becomes difficult.

Each workload needs:

- Owner and purpose.
- Dedicated identity per app/environment where appropriate.
- Short-lived credentials or suitable federation mechanisms.
- Specific permissions for APIs, queues, databases, and storage.
- Clear tenant/resource scope.
- Rotation/revocation and lifecycle.
- Principal auditing and correlation/job IDs.

### 9.2. Avoid wildcard permissions

Policies like `resource *` or `action *` might be needed in very narrow bootstrap/management components, but require rationale and special controls. For runtime workloads, constrain specific resources and actions.

### 9.3. Workloads must not grant permissions to themselves

A service authorized to create role bindings, modify IAM policies, or attach privileged service accounts can escalate its own privileges. Separate **runtime identities** from **deployment/admin identities**, protect the control plane, and review all policy mutations.

## 10. Data-plane and control-plane least privilege

In cloud/Kubernetes, distinguish:

- **Control plane:** creating, modifying, deleting resources, IAM, network policies, deployments, secrets, and configurations.
- **Data plane:** reading/writing actual data, calling APIs, accessing objects, processing messages.

A control-plane role can indirectly obtain data-plane privileges—for instance, modifying a workload to attach a service account that reads a bucket. Thus, checking only direct bucket permissions is insufficient.

Assurance must analyze **privilege escalation paths** from permissions to create/modify workloads, policies, secrets, or pipelines toward target data and systems.

### 10.1. Kubernetes example

A developer lacks permission to read a Kubernetes Secret, yet can create pods in the namespace and attach a service account authorized to read that Secret. Depending on admission/RBAC and workload config, the developer can create an indirect access path.

Check:

- Who can create/modify pods and deployments?
- Who can specify `serviceAccountName`?
- Who can create `RoleBinding`/`ClusterRoleBinding`?
- Who can exec into pods or mount host paths?
- Who can read secrets via API or via workloads?
- Do admission policies restrict privileged containers, host namespaces, and service accounts?
- Do network policies prevent unnecessary workloads from accessing secret/metadata services?

**Least privilege cannot be concluded from `RoleBinding` alone.** Deployer permissions, admission, service accounts, nodes, and workload runtime all contribute to effective privilege paths.

## 11. Inherited permissions and privilege graphs

Effective permissions often stem from multiple sources:

- Direct role assignments.
- Group memberships and nested groups.
- Role inheritance.
- Resource ACLs.
- Cloud IAM policies and grants.
- Organization/folder/project hierarchies.
- Service accounts and workload identities.
- Token claims and delegation.
- API gateway/service mesh policies.
- Database grants, stored procedures, and views.
- CI/CD pipeline credentials.
- Emergency access.

### 11.1. Privilege graph

Subjects, groups, roles, policies, resources, and actions can be represented as a graph. Each edge represents a permission grant or path to privilege.

~~~mermaid
flowchart LR
    U["User A"] --> G["Group: Finance"]
    G --> R["Role: Report Admin"]
    R --> P["Policy: Read / Export"]
    P --> T["Tenant A Reports"]
    P --> X["Tenant B Reports"]
    W["Batch Worker"] --> S["Shared Service Account"]
    S --> DB["All Customer Records"]
    D["Developer"] --> DEP["Deploy permission"]
    DEP --> W
~~~

In this example, the finance group inadvertently holds access to Tenant B; the shared service account reads all customer records; the developer has a deployment path to affect a privileged workload.

### 11.2. Analyzing privilege escalation paths

Reviews should look for:

- Can a lower-privileged subject edit policies/roles?
- Can they spawn workloads with privileged identities?
- Can they read secrets or tokens belonging to another service?
- Can they modify pipelines to extract production credentials?
- Can they alter resource ownership or tenant mappings?
- Can they disable logging/monitoring before acting?
- Can administrative access on one component compromise another?

IAM/attack-path analysis tools can help, but outputs must be verified against **actual privileges, conditions, and exploitability**. An edge in a graph is not always an executable path; conversely, a graph missing relationships can miss escalation paths.

## 12. Least-privilege provisioning workflow

A workflow may consist of:

~~~mermaid
flowchart TD
    A["Access request"] --> B["Verify requester and business need"]
    B --> C["Define resource/action/scope"]
    C --> D["Compute effective permissions and SoD conflicts"]
    D --> E["Select minimum privilege + duration"]
    E --> F["Approve per risk/ownership"]
    F --> G{"Approved?"}
    G -- "No" --> H["DENIED + audit"]
    G -- "Yes" --> I["Provision bounded privilege"]
    I --> J["Verify enforcement and expiry"]
    J --> K["Monitor usage / anomalies"]
    K --> L["Expire / revoke / recertify"]
    L --> M["Verify effective access removed"]
~~~

### 12.1. Requests must describe the task

A good request does not say "need admin." It specifies:

- Specific task and rationale.
- Resource/environment/tenant.
- Action required.
- Scope and accessible data.
- Duration.
- Ticket/incident/change reference.
- Accountable person.
- Lower-privilege alternatives considered.

### 12.2. Risk-based approvals

Not all permissions need the same approval tier. Reading internal documentation may be approved by a resource owner; IAM administration, bulk PII access, or signing transactions may require multi-tier approval, SoD, and independent checks.

Approvals must come from authorized persons and must not be inferred solely because the requester belongs to a group.

### 12.3. Provisioning and verification

After approval:

- Assign permissions to the right principal/resource.
- Set duration and scope.
- Check effective permissions after applying.
- Verify no unintended privileges arise via inheritance.
- Log approval, policy version, actor, and timestamp.
- Test expiry/revocation at proper enforcement points.

Do not treat an IAM API returning success as proof that effective permissions are right; read back actual state and run appropriate negative tests.

## 13. Revocation: revoking effective permissions

Revoking permissions is often harder than deleting an assignment row. Access may persist in:

- Issued access tokens or sessions.
- Policy decision point caches.
- Delayed group membership synchronization.
- Nested groups or role inheritance.
- Temporary cloud credentials.
- Database connection pools.
- Signed URLs or delegated tokens.
- Service account secrets or certificates.
- Long-running jobs that already acquired privileges.
- Break-glass sessions.

### 13.1. Revocation steps

1. Identify the **principal and all grant paths**.
2. Remove/disable relevant assignments, roles, group memberships, or policy grants.
3. Revoke or terminate sessions/tokens/credentials via supported mechanisms.
4. Refresh caches or policy states if needed.
5. Stop active privileged jobs/sessions when risk demands.
6. Verify actual access at APIs, databases, cloud resources, and indirect paths.
7. Retain evidence, executor, timestamp, and results.
8. Monitor retries/failures; do not mark complete while paths remain open.

### 13.2. Expiry does not automatically equal revocation

A grant with `expiresAt` only works if every enforcement point checks it or issued credentials are bounded accordingly. If a token carries a role and remains valid after the grant is deleted, the system may keep accepting access until token expiry or revocation takes effect.

Define a **revocation latency objective** per risk and architecture, measure it in practice, and never promise instant revocation if the system does not support it.

## 14. Separation of duties and permission conflicts

A person may hold individually legitimate permissions that together enable fraud or concealment.

Examples:

- Creating vendor payments while also approving and disbursing them.
- Deploying to production while also modifying approval policies.
- Administering an HSM by creating keys, self-approving backups, and deleting audits.
- Requesting JIT access and self-approving it.
- Editing audit data while also holding log-deletion privileges.

### 14.1. SoD matrix

| Role A | Role B | Conflict to check | Control |
|---|---|---|---|
| Payment creator | Payment approver | Self-create and self-approve transactions | Dual approval |
| Access requester | Access approver | Self-granting permissions | Independent approval |
| IAM policy editor | IAM auditor | Self-edit and self-certify policies | Separation and immutable audit |
| HSM key custodian | HSM security officer | Single person controls full key ceremony | Dual control/quorum |
| Production deployer | Release approver | Deploying unapproved changes | Protected release workflow |
| Data exporter | Data access reviewer | Self-certifying one's own exports | Independent review |

Not every role pair needs absolute prohibition. Identify **toxic combinations**, risk levels, exceptions, compensating measures, and monitoring.

### 14.2. SoD is not just role names

Two differently named roles can yield the same effective privileges. For instance, `APPROVER` and `RELEASE_MANAGER` might both call the approval API. Check **effective actions and inherited permissions**, not just role labels.

## 15. Break-glass and emergency privileges

Break-glass is an emergency access mechanism when normal workflows cannot address an incident. It is a controlled exception, not a daily-use admin account.

A break-glass mechanism requires:

- Allowed purpose and scenarios.
- Dedicated identities, protected credentials, and minimal situational privileges.
- Activation and approval workflows suited to emergency operations.
- Short lifetime, automatic expiry, or revocation triggers.
- Independent logging/alerting that users cannot erase.
- Notifications to owners/security teams.
- Post-event review and recertification after use.
- Periodic testing of usability and revocability.

Situations may arise requiring activation before all approvers are available to restore services. In such cases, apply **compensating controls**: log rationale, restrict scope, issue immediate alerts, conduct independent post-reviews, and set strict expiry. Emergency accounts must never be unaudited bypass paths.

## 16. Least privilege for data and privacy

Read permissions can cause major impact even without modification or deletion capabilities. Consider:

- Field-level access: do employees need to see all PII?
- Row-level/tenant-level access: do they need to see every record?
- Purpose limitation: are permissions bound to business purposes?
- Export/download: are bulk download privileges necessary?
- Search: can they query all individuals or only assigned records?
- Logs/analytics: is access to data copies restricted?
- Masking: can masked/redacted data be displayed instead?
- Retention: is access to historical data still necessary?

For example, support staff need to verify a partially masked email and shipping status, not full ID numbers or payment details.

**Read-only does not mean low risk.** Reading, searching, exporting, and inference can cause severe data exposure.

## 17. Java 17: evaluating permissions by principal, resource, and scope

The following example illustrates a minimal policy for a multi-tenant reporting API. A principal may read a report only if:

- Principal and resource data are valid.
- Role `REPORT_READER` is present.
- Tenants match.
- The resource belongs to a department the principal is permitted to access.
- Scope is `REPORT_READ`.

~~~java
import java.util.Objects;
import java.util.Set;

record AccessPrincipal(
        String subject,
        String tenantId,
        Set<String> roles,
        Set<String> departments) {}

record ReportResource(
        String reportId,
        String tenantId,
        String departmentId) {}

enum Permission {
    REPORT_READ,
    REPORT_EXPORT,
    REPORT_DELETE
}

enum Decision {
    PERMIT,
    DENY,
    REVIEW_REQUIRED
}

final class LeastPrivilegePolicy {
    private LeastPrivilegePolicy() {}

    static Decision evaluate(
            AccessPrincipal principal,
            ReportResource resource,
            Permission permission) {

        if (principal == null || resource == null
                || permission == null
                || principal.subject() == null
                || principal.subject().isBlank()
                || principal.tenantId() == null
                || principal.tenantId().isBlank()
                || principal.roles() == null
                || principal.departments() == null
                || resource.reportId() == null
                || resource.reportId().isBlank()
                || resource.tenantId() == null
                || resource.departmentId() == null) {
            return Decision.REVIEW_REQUIRED;
        }

        // Tenant isolation is enforced server-side.
        if (!Objects.equals(
                principal.tenantId(), resource.tenantId())) {
            return Decision.DENY;
        }

        // This policy grants read only, not export or delete.
        if (permission != Permission.REPORT_READ) {
            return Decision.DENY;
        }

        if (!principal.roles().contains("REPORT_READER")
                || !principal.departments().contains(
                        resource.departmentId())) {
            return Decision.DENY;
        }

        return Decision.PERMIT;
    }
}
~~~

**Demo limitations:**

- `AccessPrincipal` must be constructed from verified identity and entitlements, never directly from client JSON.
- `departments` and `tenantId` require authoritative, timely-updated sources.
- The example illustrates only one resource type and action; production must control all endpoints, repositories, caches, exports, batch jobs, and direct storage paths.
- `REVIEW_REQUIRED` must be handled safely, never defaulting to permit.
- This policy does not replace authentication, auditing, SoD, approvals, or access recertification.
- Time-bounded permissions must be enforced at token/session/resource boundaries, not merely by adding a field to an object.

### 17.1. JUnit 5: testing least privilege

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.Set;
import org.junit.jupiter.api.Test;

class LeastPrivilegePolicyTest {
    private static AccessPrincipal analyst(
            String tenant, Set<String> departments) {
        return new AccessPrincipal(
                "analyst-1", tenant,
                Set.of("REPORT_READER"), departments);
    }

    private static ReportResource report(
            String tenant, String department) {
        return new ReportResource(
                "report-42", tenant, department);
    }

    @Test
    void permitsReadWithinAssignedDepartment() {
        assertEquals(Decision.PERMIT,
                LeastPrivilegePolicy.evaluate(
                        analyst("tenant-A", Set.of("finance")),
                        report("tenant-A", "finance"),
                        Permission.REPORT_READ));
    }

    @Test
    void deniesCrossTenantRead() {
        assertEquals(Decision.DENY,
                LeastPrivilegePolicy.evaluate(
                        analyst("tenant-A", Set.of("finance")),
                        report("tenant-B", "finance"),
                        Permission.REPORT_READ));
    }

    @Test
    void deniesDepartmentOutsideAssignment() {
        assertEquals(Decision.DENY,
                LeastPrivilegePolicy.evaluate(
                        analyst("tenant-A", Set.of("finance")),
                        report("tenant-A", "hr"),
                        Permission.REPORT_READ));
    }

    @Test
    void deniesExportAndDeleteForReaderRole() {
        var principal = analyst(
                "tenant-A", Set.of("finance"));

        assertEquals(Decision.DENY,
                LeastPrivilegePolicy.evaluate(
                        principal, report("tenant-A", "finance"),
                        Permission.REPORT_EXPORT));
        assertEquals(Decision.DENY,
                LeastPrivilegePolicy.evaluate(
                        principal, report("tenant-A", "finance"),
                        Permission.REPORT_DELETE));
    }

    @Test
    void deniesMissingRole() {
        var noRole = new AccessPrincipal(
                "analyst-1", "tenant-A",
                Set.of(), Set.of("finance"));

        assertEquals(Decision.DENY,
                LeastPrivilegePolicy.evaluate(
                        noRole, report("tenant-A", "finance"),
                        Permission.REPORT_READ));
    }

    @Test
    void requiresReviewWhenIdentityOrResourceIsIncomplete() {
        assertEquals(Decision.REVIEW_REQUIRED,
                LeastPrivilegePolicy.evaluate(
                        null, report("tenant-A", "finance"),
                        Permission.REPORT_READ));
        assertEquals(Decision.REVIEW_REQUIRED,
                LeastPrivilegePolicy.evaluate(
                        analyst("tenant-A", Set.of("finance")),
                        null, Permission.REPORT_READ));
    }
}
~~~

Unit tests prove only the demo function's logic. Integration tests are needed to confirm principals are built from real tokens/identities, entitlements are synchronized, policies are invoked on every route, and repositories have no bypass paths.

## 18. Policy-as-code and permission change control

Policy-as-code stores authorization rules in a format that can be versioned, reviewed, tested, and deployed under control.

A policy should specify:

- Owner, purpose, and scope.
- Subject/resource/action attributes.
- Default decision and precedence.
- Handling for missing/unknown attributes.
- Duration and context conditions.
- Positive/negative test cases.
- Version, approver, and deployment environment.
- Rollback and auditing.

Conceptual YAML example:

~~~yaml
policy_id: "REPORT-READ-LEAST-PRIVILEGE"
version: "3"
default_decision: "DENY"
subject:
  required:
    - "verified_identity"
    - "active_account"
    - "tenant_membership"
resource:
  required:
    - "resource_id"
    - "tenant_id"
    - "department_id"
rules:
  - id: "allow-assigned-report-reader"
    effect: "PERMIT"
    actions: ["report.read"]
    conditions:
      - "subject.role contains REPORT_READER"
      - "subject.tenant_id == resource.tenant_id"
      - "subject.department_ids contains resource.department_id"
      - "request.scope == REPORT_READ"
  - id: "deny-export-for-reader"
    effect: "DENY"
    actions: ["report.export", "report.delete"]
    conditions:
      - "subject.role contains REPORT_READER"
exceptions:
  require:
    - "owner"
    - "approval_reference"
    - "scope"
    - "expires_at"
    - "reassessment"
~~~

This is an illustrative structure, not the standard policy language of a specific engine. Define **allow/deny precedence**, group/role semantics, missing claim handling, and actual engine evaluation behavior.

### 18.1. CI checks for policies

- Syntax/schema validation.
- Unit tests for policy cases.
- Negative tests for missing/unknown attributes.
- SoD conflict detection.
- Privilege expansion diff against the previous version.
- Policy review/approval.
- Environment-based deployment promotion.
- Runtime policy version telemetry.
- Drift detection and rollback.

A tiny change such as adding a resource wildcard can widen many permissions. CI should generate an **effective permission diff** so reviewers see the impact rather than just a few YAML lines.

## 19. Threat modeling for least privilege

| Threat scenario | Scenario | Measures to evaluate |
|---|---|---|
| **Credential theft** | An analyst's token is stolen and used to export data | Restricted scope, short-lived tokens, step-up, and anomaly detection |
| **Privilege escalation** | Developer can deploy workloads with a privileged service account | Separate deployment/runtime identities, admission policies, reviews |
| **Group nesting abuse** | User receives admin rights via nested groups invisible in reviews | Effective entitlement graph, group ownership, and access reviews |
| **Stale entitlement** | Employee transfers teams yet old roles remain active | JML integration, recertification, and revocation verification |
| **Confused deputy** | Privileged service executes requests exceeding caller's rights | Delegation context, resource-level authorization |
| **Token/session persistence** | Grant revoked yet old token remains accepted | Revocation strategy, token lifetime, session invalidation |
| **JIT approval abuse** | Requester self-approves or gets scope broader than ticket | SoD, approval policy, scope verification |
| **Break-glass misuse** | Emergency account used routinely | Alerts, expiry, post-event reviews |
| **Policy bypass** | API gateway checks yet direct database path bypasses | PEP inventory, network/DB enforcement, bypass tests |
| **Privilege creep** | Role gradually accumulates permissions over exceptions | Permission diffs, owner reviews, expiry |
| **Tenant escape** | Query or cache key lacks tenant scope | Server-side tenant binding, cross-tenant tests |
| **Audit tampering** | Admin erases traces of privileged operations | Immutable/independent audit pipeline, SoD |

### 19.1. Threat models must cover access paths

A resource can be accessed via:

- Web/API.
- Admin console.
- Direct database connection.
- Object storage URL.
- Queue consumer.
- Batch/ETL job.
- CI/CD pipeline.
- Support tooling.
- Break-glass account.
- Vendor integration.

Testing only the API gateway can leave other paths bypassing least privilege.

## 20. Control mapping: from risk to evidence

| Risk ID | Requirement | Control | Assessment / test | Evidence |
|---|---|---|---|---|
| RISK-LP-01: overly broad direct permissions | REQ-LP-01: scope by action/resource/tenant | CTRL-LP-01: fine-grained authorization | Cross-tenant/resource negative tests | Policy/config, test reports |
| RISK-LP-02: missed inherited permissions | REQ-LP-02: compute effective permissions | CTRL-LP-02: entitlement graph/review | Nested group/role expansion tests | IAM exports, graphs, reviewer records |
| RISK-LP-03: privileged standing access | REQ-LP-03: task-based JIT/JEA | CTRL-LP-03: PAM and time-bound grants | Expiry/revocation/session tests | Request/approval/activation logs |
| RISK-LP-04: shared service accounts | REQ-LP-04: dedicated identity and least privilege | CTRL-LP-04: workload identity controls | Wrong workload/permission tests | Identity registry, IAM policies |
| RISK-LP-05: unrevoked old permissions | REQ-LP-05: revoke effective access | CTRL-LP-05: lifecycle/revocation workflow | Token/cache/session negative tests | Revocation records, retests |
| RISK-LP-06: SoD conflicts | REQ-LP-06: prevent or control toxic combinations | CTRL-LP-06: SoD policy | Self-approval/dual-control tests | Role matrix, approval audits |
| RISK-LP-07: PEP bypass | REQ-LP-07: enforce on all access paths | CTRL-LP-07: layered PEP/data-plane controls | Direct DB/storage/queue tests | Network, DB, API policy evidence |
| RISK-LP-08: long-lived emergency privileges | REQ-LP-08: bounded and post-reviewed break-glass | CTRL-LP-08: emergency access governance | Activation/expiry/post-review tests | Emergency logs, review records |

These IDs are illustrative for learning traceability. In real deployments, link to approved risk registers, access control standards, IAM policies, and control catalogues.

## 21. Testing least privilege: positive, negative, and operational

A test plan must prove **necessary permissions work** and **out-of-scope permissions are denied**.

| Test ID | Scenario | Expected outcome | Evidence |
|---|---|---|---|
| TEST-LP-01 | Analyst reads report in right tenant/department | Permit | Integration test + decision log |
| TEST-LP-02 | Analyst reads another tenant | Deny | Cross-tenant test |
| TEST-LP-03 | Reader attempts export/delete | Deny | Action-scope test |
| TEST-LP-04 | Principal lacks role or is inactive | Deny | Identity/role test |
| TEST-LP-05 | Nested group grants unintended admin privilege | Detect privilege expansion; do not auto-permit | Effective entitlement report |
| TEST-LP-06 | JIT grant expires | New requests denied at PEP | Expiry and enforcement test |
| TEST-LP-07 | Grant revoked while token/cache remains | Old token/session cannot bypass policy past revocation objective | Revocation latency test |
| TEST-LP-08 | Requester self-approves privileged access | Rejected per SoD | Approval workflow test |
| TEST-LP-09 | Service account calls API outside duty | Deny | Workload identity/permission test |
| TEST-LP-10 | Developer creates pod with privileged service account | Admission/RBAC blocks or enforces approval | Kubernetes negative test |
| TEST-LP-11 | Direct database access bypasses API | Blocked by DB/network/data-layer controls | Direct-path test |
| TEST-LP-12 | Expired signed URL | Access no longer succeeds | Storage access test |
| TEST-LP-13 | Break-glass activated | Alerts, scope, and expiry present | Emergency access exercise |
| TEST-LP-14 | Break-glass expires | Effective access revoked | Effective-access retest |
| TEST-LP-15 | Attribute service fails or returns UNKNOWN | Fail-safe per policy | Failure injection |
| TEST-LP-16 | New resource created in tenant | Does not inherit broad permissions outside rules | New-resource policy test |
| TEST-LP-17 | Access review finds unneeded permissions | Revoked and verified end-to-end | Review/remediation record |
| TEST-LP-18 | Permission added via policy change | Effective permission diff reviewed | Policy CI evidence |
| TEST-LP-19 | Cache holds stale PERMIT decision | Cache invalidation/TTL meets risk objective | Cache/revocation test |
| TEST-LP-20 | Batch job processes record outside assigned scope | Deny/quarantine and audit | Queue/job integration test |

### 21.1. Testing must not cause out-of-scope impact

Privilege escalation, break-glass, direct DB access, and token replay tests must be **authorized and confined to test environments or test accounts**, avoiding data deletion or production disruption. When verifying production, use read-only methods, canaries, or controlled config/telemetry checks.

### 21.2. Verifying effective revocation

Measure time from revocation approval until every enforcement point denies access. Record:

- Revocation request timestamp.
- IAM/IdP/policy update timestamp.
- Cache/token/session expiry.
- Timestamp each API/data store denies.
- Paths not yet testable.
- Objective vs. deviation.

Never conclude revocation is complete solely from a deleted assignment record.

## 22. Claim – Argument – Evidence for least privilege assurance

An assurance claim must specify **subject, resource, action, scope, environment, and assessment period**.

| Component | Multi-tenant reporting example |
|---|---|
| **Claim** | In the assessed release and scope, analysts can read only reports in assigned tenants/departments; export/delete and cross-tenant accesses are denied |
| **Argument** | Principals are verified; entitlements have provenance; policy binds role, tenant, department, and action; PEPs operate across access paths; permissions are reviewed and revoked |
| **Evidence: identity** | IdP/workload identity configs, principal mappings, account lifecycles |
| **Evidence: entitlement** | Effective permission exports, group/role graphs, resource ACLs |
| **Evidence: policy** | Policy versions, approvals, default deny, rule tests |
| **Evidence: enforcement** | API/DB/storage/network configs, direct-path tests |
| **Evidence: lifecycle** | JIT requests, approvals, expiry, revocation, and recertification |
| **Evidence: operation** | Access logs, privileged session records, anomaly alerts |
| **Assumptions** | Identity attributes and resource ownership are updated from authoritative sources |
| **Limitations** | One vendor support path lacks runtime evidence; one legacy batch account still holds broad privileges |
| **Conclusion** | PASS/FAIL/INCONCLUSIVE in scope; residual risk and remediation |

### 22.1. Design, implementation, and operating effectiveness

| Level | Question | Evidence |
|---|---|---|
| **Design effectiveness** | Are permissions, policies, SoD, JIT/JEA, and revocation designed to reduce risk? | Architecture, role model, access matrix, threat model |
| **Implementation effectiveness** | Are policies and enforcement points implemented properly? | IAM config, PEP inventory, API/DB/storage tests |
| **Operating effectiveness** | Were actual permissions granted/reviewed/revoked properly in the period? | Access populations, JIT logs, review decisions, revocation samples |
| **Remediation effectiveness** | Have excess-privilege findings been fixed across all paths? | Effective permission diffs, retests, runtime evidence |

An approved role table only supports design. To conclude operating effectiveness, inspect the **population of requests, grants, usage, expirations, exceptions, and revocations** over the assessment period.

## 23. Sample least privilege assurance record in YAML

The following template is for educational use only. Placeholders must be replaced with real evidence references when used organizationally.

~~~yaml
least_privilege_assurance_id: "LP-ASSURE-003"
module: "SECURITY_SECURITY_ASSURANCE"
scope:
  application: "reporting-platform"
  environment: "production"
  tenant_scope: ["tenant-A"]
  resources: ["revenue-report"]
  assessed_period: "<start-to-end>"
principal:
  type: "human"
  identity_ref: "<verified-principal-reference>"
  owner: "<business-owner>"
  department: "finance"
entitlement:
  role: "REPORT_READER"
  actions: ["report.read"]
  denied_actions: ["report.export", "report.delete"]
  resource_scope: ["department-3"]
  source_policy: "<policy-id-and-version>"
  effective_permission_snapshot: "<evidence-reference>"
lifecycle:
  access_request: "<request-id>"
  approval: "<approver-and-record>"
  valid_from: "<ISO-8601>"
  expires_at: "<ISO-8601>"
  recertification_ref: "<review-record>"
  revocation_test: "<test-reference-or-pending>"
controls:
  - id: "CTRL-LP-01"
    evidence_refs: ["<policy-config>", "<cross-tenant-test>"]
  - id: "CTRL-LP-05"
    evidence_refs: ["<revocation-record>", "<effective-access-retest>"]
  - id: "CTRL-LP-06"
    evidence_refs: ["<SoD-matrix>", "<approval-workflow-test>"]
assessment:
  release: "<release-id>"
  policy_version: "<policy-version>"
  tested_at: "<ISO-8601>"
  tests: ["TEST-LP-02", "TEST-LP-03", "TEST-LP-07"]
  result: "INCONCLUSIVE"
  limitations:
    - "Legacy batch access path not assessed"
findings:
  - "<finding-id-or-none>"
residual_risk:
  owner: "<authorized-risk-owner>"
  decision_ref: "<risk-decision-or-pending>"
reassessment_triggers:
  - "Role, group, tenant, resource or policy change"
  - "Job transfer, termination, incident or privilege escalation finding"
~~~

Do not store tokens, passwords, private keys, or sensitive data directly inside records. Use reference IDs pointing to evidence with access control and retention.

## 24. Sample finding: cross-tenant read via nested group

Suppose an analyst needs only to read reports for department 3. A nested group was added to `finance-readers`, and that group inherits a role authorized to read reports across all tenants. The access review showed only direct groups, missing the issue.

| Field | Example |
|---|---|
| **Finding ID** | FND-LP-003 |
| **Criteria** | REQ-LP-02: effective permissions must be calculated from direct and inherited entitlements |
| **Condition** | Analyst holds read access to Tenant B via a nested group absent from the review report |
| **Evidence** | Group graph, effective permission calculation, cross-tenant test |
| **Risk** | Other tenants' data can be accessed outside job duties |
| **Root cause to verify** | Access review checks only direct assignments without expanding inheritance |
| **Owner** | IAM owner and finance application owner |
| **Remediation** | Narrow nested group, split roles by tenant/department, update entitlement reviews |
| **Verification** | Recompute effective permissions, test Tenant B access is denied, review related principals |
| **Residual risk** | Some legacy reports may use a shared service account requiring separate assessment |

Do not close the finding merely by removing the user from the direct group. Recompute **all inherited permissions and indirect paths**, inspect tokens/sessions/caches, and verify at the actual resource.

## 25. Auditing least privilege: population, sampling, and evidence

### 25.1. Determining the full population

The population is not just a user list. Identify within scope:

- Human identities and guest/vendor accounts.
- Service accounts and workload identities.
- Privileged/admin accounts.
- Roles, groups, nested groups, and policy grants.
- Resource ACLs and cloud IAM bindings.
- Temporary/JIT permissions.
- Break-glass accounts/sessions.
- API keys, tokens, certificates, and delegated credentials.
- Direct database/storage access.
- Legacy accounts and integration identities.

Reconcile inventories across IdP, IAM, cloud, Kubernetes, databases, PAM, application logs, and deployment pipelines within scope. If a system is missing from inventory, its permissions may be overlooked.

### 25.2. Sampling

Suppose an auditor selects 25 access grants from a population of 300 and finds 4 grants lacking an owner or current justification. The definitive conclusion from the sample is that **4/25 inspected grants have deviations**. Do not extrapolate 16% across all 300 grants unless the sampling method was designed to support statistical inference.

Use risk-weighted sampling: admin, export, cross-tenant, production, service accounts, and policy-modifying privileges deserve greater scrutiny.

### 25.3. Evidence quality

| Attribute | Audit question |
|---|---|
| **Completeness** | Are direct, inherited, temporary, delegated, and service identities included? |
| **Relevance** | Which privilege, action, and resource scope does the evidence prove? |
| **Provenance** | IAM/IdP source, timestamp, policy version, and creator? |
| **Integrity** | Are exports/configs/logs protected against tampering/deletion? |
| **Freshness** | Does the snapshot match the assessment period and current runtime? |
| **Repeatability** | Can effective permissions be recomputed and tests repeated? |
| **Independence** | Is the reviewer independent from the requester/owner when required? |
| **Traceability** | Does the grant link to request, approval, ticket, expiry, and revocation? |

Screenshots of role lists are insufficient if nested groups or resource-level permissions cannot be seen. A signed access review does not prove the reviewer saw the complete population.

## 26. Least privilege governance metrics

| Metric | Meaning | Limitations |
|---|---|---|
| **Standing privileged account count** | Number of accounts holding permanent privileged access | Must classify service/emergency accounts |
| **JIT adoption** | Usage of temporary privileges for suitable tasks | Repeated JIT can amount to standing privilege |
| **Expired grant still effective** | Expired permissions that remain usable | Must check all PEPs/tokens/caches |
| **Access review coverage** | Reviewed entitlements / in-scope population | Incomplete population skews rates |
| **Inherited permission coverage** | Inherited privileges expanded and reviewed | Must handle large graphs and stale relationships |
| **Unowned entitlement count** | Permissions lacking an owner/justification | Impact depends on resource/action |
| **Excess privilege findings** | Permissions exceeding identified needs | Measure severity and age |
| **Revocation latency** | Time from revocation to effective deny | Separate by each enforcement point |
| **SoD conflict count** | Unresolved permission conflicts | Some exceptions require compensating controls |
| **Break-glass usage** | Activation counts and scope | Infrequent use does not prove process readiness |
| **Direct-path bypass findings** | Access paths bypassing PEPs | Requires complete inventory and threat model |

Never report "98% least privilege" without defining denominators, scope, and criteria. Separate **reviewed privileges, genuinely minimal privileges, time-bounded privileges, effective revocation, and bypass coverage**.

## 27. Governance and responsibilities

| Role | Responsibility |
|---|---|
| **Business/resource owner** | Define tasks, resources, scopes, and permission needs |
| **Identity/IAM owner** | Manage identities, groups, roles, policies, provisioning, and revocation |
| **Application owner** | Enforce authorization at API/data layers and maintain access models |
| **Platform/cloud owner** | Control-plane/data-plane privileges, workloads, networks, and resource policies |
| **PAM/security operations** | Manage privileged credentials, sessions, JIT/JEA, and break-glass |
| **Approver** | Confirm business need and scope within authority |
| **Access reviewer** | Confirm entitlements remain needed, check conflicts and evidence |
| **Risk owner** | Decide residual risk/exceptions within authority |
| **Auditor/assessor** | Inspect populations, controls, evidence, and remediation |

Requesters should not self-approve permissions when policy requires independence. Resource owners must verify **need**, while IAM/platform teams ensure grants are enforced within the exact scope.

## 28. Continuous least privilege assurance

Least privilege must be maintained across the lifecycle because organizations, apps, tenants, and workloads change continuously.

| Stage | Activities | Evidence |
|---|---|---|
| **Design** | Role/permission model, trust boundaries, SoD, and JIT design | Architecture, access matrix, threat model |
| **Onboarding** | Initial task-based provisioning | Requests, approvals, entitlement records |
| **Development** | Policy-as-code, default-deny and resource-scope tests | PRs, policy diffs, unit/integration tests |
| **Deployment** | Verify IAM, PEP, DB/storage, and workload identities | Runtime configs, deployment evidence |
| **Operations** | Monitor access patterns, privilege changes, JIT, and break-glass | Logs, alerts, session records |
| **Mover/role change** | Recompute effective permissions, revoke old privileges | JML events, entitlement diffs, revocation tests |
| **Offboarding** | Disable identities, tokens/sessions, credentials, and delegated access | Deprovision records, effective-access tests |
| **Recertification** | Owners/reviewers confirm permissions remain needed | Review populations, decisions, remediation |
| **Incident** | Revoke/contain, investigate privilege misuse | Incident records, access timelines, retests |
| **Reassessment** | Re-evaluate when resources, policies, trust, or business purpose change | Updated risk/control/evidence mappings |

### 28.1. Reassessment triggers

- Changes to teams, roles, managers, tenants, or vendor contracts.
- New resources, APIs, actions, or data classes added.
- Changes to group nesting, policy inheritance, or IAM hierarchies.
- New workloads/service accounts or pipelines added.
- Changes to trust boundaries, cloud accounts, clusters, or network paths.
- Incidents, credential theft, privilege escalations, or audit findings.
- Anomalous JIT/break-glass usage.
- Revocations missing latency objectives.
- Resource owner changes or ownerless entitlements.
- Changes in regulations, policies, or data classification levels.

### 28.2. Continuous monitoring does not mean excessive surveillance

Telemetry should focus on **access decisions, privilege changes, privileged actions, anomalies, and control states**. Minimize unnecessary personal data in logs, restrict log viewer access, and set appropriate retention.

Zero Trust assurance is no excuse to collect unbounded user behavioral data. Monitoring must also have purpose, scope, and governance.

## 29. Common misconceptions

| Misconception | Why it is wrong | Proper understanding |
|---|---|---|
| "Logged-in users are trusted inside the internal network." | Authentication does not decide all permissions | Evaluate each request by resource and context |
| "READ_ONLY roles are always low risk." | May read all sensitive data | Evaluate data scope, export, and linkability |
| "Only check direct role assignments." | Group nesting, inheritance, and delegation can expand rights | Compute effective permissions |
| "JIT automatically means least privilege." | Scope can be too wide or privileges unrevoked | Verify purpose, scope, expiry, and enforcement |
| "Rarely used admin accounts are safe." | Credentials can still be stolen and rights remain standing | PAM, JIT, MFA, monitoring, and reviews |
| "Shared service accounts are convenient to manage." | Hard to attribute and bound blast radius | Dedicated identities per workload/purpose |
| "Deleting a grant revokes immediately." | Tokens, sessions, caches, signed URLs, or jobs remain valid | Verify effective access across all PEPs |
| "Read-only cannot cause harm." | Reading/exporting data can create severe exposure | Least privilege for reads, searches, and exports |
| "SoD just means separating role names." | Effective rights can overlap via APIs/groups | Analyze toxic combinations and action paths |
| "Break-glass having its own password is enough." | Can persist indefinitely without auditing | Scope, expiry, alerts, post-reviews, and retests |
| "PDP deny means the system is protected." | PEP bypasses or direct data access paths may exist | Inventory and test all access paths |
| "Completed access review means minimal privileges." | Reviewers may not see the complete population | Check effective entitlements and evidence |
| "Zero alerts means no abuse." | Logging/detection may be incomplete or disabled | Check telemetry coverage and test alerts |
| "Wildcards are just technical convenience." | Can dramatically expand blast radius | Specific scopes, rationale, and exceptions |
| "Expired permissions in the database are inactive." | Enforcement points may ignore expiry | Test tokens/sessions/caches and resource access |
| "Least privilege means granting as little as possible." | Can block valid tasks or drive dangerous workarounds | Grant what the task needs, with rationale and verification |

## 30. Scenario exercise

A multi-tenant SaaS platform has the following components:

- `support-portal` for support staff.
- `billing-service` processing invoices.
- `analytics-worker` generating reports.
- Kubernetes and cloud IAM.
- CI/CD pipelines deploying to production.
- PAM for the operations team.

An audit discovers:

1. Support role can read profiles across all tenants.
2. `billing-service` and `analytics-worker` share a service account.
3. Developers can deploy pods with a privileged service account.
4. A JIT grant expired, yet tokens are still accepted.
5. Requesters can self-approve production access.
6. Break-glass accounts have never been rehearsed and lack alerts.
7. Access reviews list only direct group memberships.
8. API gateway enforces policies, yet the database accepts connections from a broad subnet.

**Perform the following:**

1. Identify at least six **effective privilege paths** and their impact levels.
2. Design RBAC/ABAC/ReBAC for support, billing, and analytics.
3. Split workload identities and define minimum permissions for each service.
4. Design JIT/JEA/PAM and SoD for production access.
5. Propose token/session/cache revocation mechanisms and revocation latency checks.
6. Analyze control-plane permissions that could escalate to data-plane privileges.
7. Build a positive/negative test plan for direct DB, cross-tenant, expired JIT, self-approval, and break-glass.
8. Write a Claim–Argument–Evidence statement with limitations and list missing evidence.
9. Assign owners, remediation, and retests for each finding.
10. Select metrics to track privilege creep and effective access.

**Self-check hints:** do not merely remove support's cross-tenant read permission; check APIs, DB, exports, and caches. Splitting service accounts reduces shared blast radius. Developers deploying privileged pods are a control-plane escalation path. JIT must be enforced at PEPs, not just stored as an expiry field. Approvals require independence. Break-glass must be tested and audited. Access review populations must expand inheritance.

## 31. Least privilege assessment checklist in Zero Trust

- [ ] Fully identify human identities, service accounts, workload identities, vendors, and emergency accounts.
- [ ] Inventory resources, actions, scopes, environments, tenants, and access paths.
- [ ] Separate authentication from authorization; source identities/attributes from trusted providers.
- [ ] Base access decisions on appropriate subject, action, resource, and context.
- [ ] Apply default deny when no allow policy exists or mandatory attributes cannot be verified.
- [ ] Select RBAC/ABAC/ReBAC per use case with clear owners and semantics.
- [ ] Effective permissions include nested groups, inheritance, ACLs, grants, tokens, and delegation.
- [ ] Differentiate read/search/export/delete privileges by risk level.
- [ ] Enforce tenant/resource scope across APIs, databases, storage, queues, and batch jobs.
- [ ] Control-plane permissions do not create unintended escalation paths to the data plane.
- [ ] Separate service identities per workload/purpose; avoid arbitrary shared credentials.
- [ ] JIT/JEA include requests, rationale, scope, approvals, expiry, and enforcement.
- [ ] PAM manages credentials/sessions/recordings/rotation per risk and privacy.
- [ ] Separation of duties prevents self-approval and toxic combinations.
- [ ] Break-glass includes activation criteria, scope, expiry, alerts, post-reviews, and drills.
- [ ] Revocation checks tokens, sessions, caches, groups, credentials, jobs, and direct access.
- [ ] Recertification covers full populations, authorized reviewers, and decision trails.
- [ ] Policy-as-code includes versioning, reviews, negative tests, and effective permission diffs.
- [ ] PEPs cannot be bypassed via databases, object storage, queues, admin tools, or legacy paths.
- [ ] Monitoring logs decisions and privileged actions with integrity/retention and data minimization.
- [ ] Metrics distinguish standing privilege, JIT, expiry, reviews, revocation latency, SoD, and bypasses.
- [ ] Findings have owners, deadlines, root causes, remediation, and deployment-linked retests.
- [ ] Assurance claims specify principal, resource, action, scope, environment, period, and limitations.
- [ ] Identity, role, resource, workload, policy, tenant changes, or incidents trigger reassessment.

**Remember:** Least privilege in Zero Trust means **limiting effective permissions to the right subject, action, resource, scope, and time**, while continuously verifying those conditions remain valid. In SECURITY_SECURITY_ASSURANCE, prove the chain **identity/context -> policy decision -> enforcement -> effective permissions -> lifecycle/revocation -> monitoring/audit -> finding/remediation -> reassessment**. A role labeled "read-only," a JIT grant, or a signed access review is insufficient to conclude effective access is minimal; evidence must cover inherited permissions, indirect access paths, tokens/sessions, and actual enforcement points.
