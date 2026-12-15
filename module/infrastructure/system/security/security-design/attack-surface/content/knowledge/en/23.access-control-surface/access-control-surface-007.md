# Role assignment

Role assignment is the process of binding an identity (user, group, workload, service account, or application) to a role within a specific resource scope to grant the required set of permissions. A role describes allowed actions; an assignment specifies who or which component receives those permissions, where, for how long, and under what conditions. A well-designed role can still introduce serious risk if assigned to the wrong principal, at the wrong scope, or kept active longer than needed.

Within the access-control attack surface, role assignment is the link between identity, permission, and resource. A small change—such as adding a user to a group, assigning a role at the subscription level rather than the resource level, enabling inheritance, or granting a role to a service account—can significantly expand the blast radius. Attackers commonly look to compromise a principal holding strong roles, abuse role-assignment permissions, establish persistent assignments, or traverse inherited permission chains to achieve privilege escalation.

The objective is to define clear roles, assign them to the right principals and scopes, enforce least privilege, separate duties, bound durations, control approvals, and monitor changes. The inventory must link principal, role, permission set, resource scope, assignment source, conditions, owner, approver, start/end times, justification, and review evidence.

## 1. What is a role assignment?

A role assignment is a record or grant relationship linking a principal to a role within a scope. An assignment typically answers:

- **Who:** which principal receives the permissions?
- **What:** which role is assigned?
- **Where:** on which resource, project, namespace, account, or tenant is the role effective?
- **When:** when does the assignment start and expire?
- **Under what conditions:** are conditions such as MFA, device, network, tag, approval, or session context required?
- **Why:** what is the business justification and who is the accountable owner?

For example, an engineer may be assigned the `DatabaseReadOnly` role on a staging database for the duration of a project. A deployment workload may receive the `ArtifactPublisher` role on a specific registry. An operator may activate an administrative role during incident response through a just-in-time (JIT) workflow.

Role assignment is not equivalent to login or authentication. Authentication verifies the principal; assignment and authorization determine what that principal may do with resources.

## 2. Components of a role assignment

A common model includes:

| Component | Meaning | Examples |
|---|---|---|
| Principal/subject | Identity receiving permissions | User, group, workload identity |
| Role | Name of assigned role | `Reader`, `Operator`, `BillingApprover` |
| Permission set | Actions permitted by the role | Read, update, approve, deploy |
| Resource/scope | Where permissions apply | Project, account, database, namespace |
| Condition | Additional constraints | MFA, device posture, resource tag |
| Assignment source | How the relationship was created | Direct, group, inherited, automation |
| Time boundary | Duration | Permanent, start/end, JIT session |
| Governance | Rationale and controls | Ticket, approver, owner, review date |

Not every platform stores these fields in a single object. Some systems store separate role bindings, some inherit from groups or policies, and some use entitlement packages. The inventory must normalize them into a unified model while preserving assignment provenance.

## 3. How role, permission, and principal differ

A permission is a specific action on a resource, such as reading records, creating users, modifying configurations, or deleting artifacts. A role groups permissions serving a business purpose into a manageable unit. A principal is an authenticated identity eligible to receive roles.

Examples:

- Permission: `orders.read`.
- Permission: `orders.refund`.
- Role: `OrderSupportReader` containing `orders.read`.
- Role: `RefundOperator` containing `orders.read` and `orders.refund` within permitted scope.
- Principal: group `customer-support-tier-2`.

Do not assign permissions directly by job title when actual responsibilities do not match the role. Titles like "Engineer" or "Admin" are usually too broad to serve as authorization units. Describe roles by task, data, resource, and risk.

## 4. Role assignment in the RBAC model

Role-Based Access Control (RBAC) attaches permissions to roles, then assigns roles to users or groups. This model reduces direct permission relationships and streamlines functional access reviews.

A simple model:

```mermaid
flowchart TD
    U[User / Workload] --> A[Role assignment]
    A --> R[Role]
    R --> P[Permissions]
    P --> S[Resource scope]
    G[Group membership] --> U
```

RBAC fits well when duties are relatively stable and expressible as roles. However, roles do not restrict every context on their own. An `Editor` role may need to apply only to one project or one data category; scope and conditions remain crucial.

Review:

- Does the role have a clear name and purpose?
- Do permissions in the role match the duties?
- Are there duplicate or nearly identical roles?
- Are principals assigned directly or via groups?
- Is the scope as narrow as possible?
- Does any role contain unexpectedly sensitive permissions?

## 5. ABAC and conditions in role assignments

Attribute-Based Access Control (ABAC) uses attributes of the principal, resource, action, and environment to make access decisions. Role assignments can incorporate ABAC conditions—for example, allowing a role to take effect only when the principal belongs to the right team, the device passes posture checks, the resource carries the right tag, or the request originates from an allowed network.

Attributes may include:

- Principal: department, team, employment status, workload identity.
- Resource: owner, classification, environment, project tag.
- Action: read, write, approve, delete, administer.
- Environment: time, location, network, device state, MFA context.

Conditions must be evaluated at a trusted authorization point. Never rely on client-sent attributes that the server has not verified. Check how missing, stale, or unloadable attributes are handled; for sensitive permissions, fail-closed is generally appropriate.

## 6. Designing roles around duties

Roles should reflect a clearly bounded set of duties rather than bundling permissions for operational convenience.

Principles:

- Each role has a specific purpose and owner.
- Role names reflect function and privilege level.
- Permissions are added based on verified use cases.
- Separate read, operational, approval, and administrative roles.
- Keep rarely used permissions out of baseline roles.
- Sensitive roles require an owner, approval, and review cadence.
- Maintain separate roles for workloads instead of reusing human roles.
- Retire roles with no remaining consumers or owners.

For instance, `ReportViewer` only reads reports; `ReportPublisher` publishes reports; `ReportAdmin` modifies data sources and access permissions. Avoid creating a `ReportManager` role combining all three if users typically need only one subset.

## 7. Role granularity and role explosion

Overly broad roles create overprivilege; overly fine-grained roles cause role counts to explode and assignments to become unmanageable. This is a trade-off between least privilege and operability.

Evaluate granularity by:

- Differences in duties and accountability.
- Permission sensitivity.
- Resource scope and blast radius.
- Number of consumers and frequency of change.
- Audit or segregation of duties requirements.
- Role reusability across environments.

If two user groups have nearly identical permissions except for one sensitive action, consider splitting roles or applying conditions. If roles differ only in name while sharing identical permissions/scopes, consolidation reduces complexity. Never create a new role merely to bypass an approval workflow.

## 8. Scope and role inheritance

Many systems allow roles to be assigned at a parent level and inherited by child resources. For example, organization-level permissions can affect projects, folders, accounts, or underlying resources.

Common risks:

- Assigning roles at a higher scope than needed.
- Overlooking assignments inherited from groups or parent resources.
- New resources automatically receiving broad permissions.
- Denies/exceptions at child scopes not behaving as administrators expect.
- Moving resources altering effective access.

Every assignment must specify its exact scope. During reviews, compute effective permissions after accounting for inheritance, group memberships, nested groups, conditions, and deny policies. Never inspect only direct assignment lists.

## 9. Direct assignment and group-based assignment

Direct assignment binds a role straight to a principal. Group-based assignment binds a role to a group, and users or workloads receive permissions through membership.

Group-based assignment is generally easier to govern and review by team; direct assignment may be needed for exceptions or dedicated workloads. Both carry risks:

- Nested group memberships lacking full visibility.
- Users leaving teams without membership revocation.
- Group owners adding members to grant permissions indirectly.
- Direct assignments left behind after projects end.
- One principal receiving the same role via multiple paths.

The inventory must preserve the assignment path: direct, group, nested group, inherited, or dynamic. When removing access, trace every path granting the role so permissions do not persist via another source.

## 10. Role assignment for human identities

Users typically need permissions tied to teams, duties, projects, and durations. Assignments must track personnel lifecycles and shifting responsibilities.

Controls:

- Use individual identities; do not share administrative accounts.
- Synchronize lifecycle events from HR or identity governance systems.
- Assign roles via managed groups with clear owners.
- Revoke or adjust permissions upon team transfers, departures, or contract end.
- Require MFA/strong authentication for sensitive roles.
- Restrict permanent privileged assignments.
- Conduct access reviews proportional to risk.
- Retain approval and business justification evidence.

Do not leave old permissions active simply because a user remains in the directory. Roles must reflect current duties and resources still requiring access.

## 11. Role assignment for service accounts and workloads

Service accounts, managed identities, Kubernetes service accounts, and workload federations are non-human principals. They typically run automated tasks continuously, so overly broad roles create persistent attack paths.

Principles:

- Each workload or trust boundary has its own identity.
- Never use personal user accounts for automation.
- Do not share a single service account across unrelated applications.
- Assign roles scoped to the exact actions and resources the workload requires.
- Prefer short-lived credentials and federation.
- Restrict workloads' permission to create role assignments.
- Document owner, purpose, deployment source, and rotation/expiry.
- Revoke identities and assignments when workloads are decommissioned.

A workload needing to read object storage should not hold permissions to administer IAM, create credentials, or assign roles to other principals. Separate runtime roles from deployment/provisioning roles.

## 12. Privileged roles and administrative assignments

Privileged roles can modify identities, policies, networks, keys, audits, or critical resources. These carry a high blast radius and require dedicated controls.

Controls:

- Separate identity, security, network, data, and platform administration roles.
- Limit the number of principals holding permanent privileges.
- Require strong MFA and device posture for activation.
- Use JIT/PIM with short durations when supported by the platform.
- Require justification and independent approval.
- Audit assignment, activation, and actual operations.
- Alert when admin roles are assigned or activated outside workflow.
- Maintain separately controlled break-glass accounts.

Do not use `Owner`, `Global Admin`, `Administrator`, or equivalent roles as default roles for engineers. Use narrow task-oriented roles and elevate only when genuinely needed.

## 13. Just-in-time (JIT) and Privileged Identity Management

JIT grants permissions for a short interval based on approved need. PIM or equivalent mechanisms allow eligible users to activate roles rather than holding active privileges continuously.

An activation flow typically includes:

1. User requests role activation and states a justification.
2. System checks eligibility, MFA, device, and conditions.
3. Independent approver approves if required by policy.
4. Role is activated for the defined duration.
5. System records audit logs and may monitor the session.
6. Permissions expire automatically and revocation is confirmed.

Review:

- Are eligible and active assignments distinguished?
- Is activation duration bounded?
- Can activations be extended repeatedly without review?
- Is the approver independent of the requester?
- Does role activation require fresh MFA?
- Are permissions automatically revoked upon session expiry?

JIT reduces exposure time but does not make a role safe if its permissions are too broad or approvals are rubber-stamped.

## 14. Segregation of duties (SoD)

Segregation of duties separates responsibilities that could create conflicts of interest or allow one individual to execute an entire sensitive chain of actions.

Examples:

- The person creating a payment does not simultaneously self-approve that payment.
- The person releasing an artifact cannot alter verification and signing policies.
- The person requesting admin access cannot self-approve their own access.
- The IAM administrator cannot delete audit evidence.
- The production deployer cannot alter approval gates.

SoD can be implemented via role separation, approval workflows, dual control, or policies prohibiting combinations. Evaluate both direct permissions and permissions combined across multiple roles/groups. A user might lack a direct `PaymentApprover` role yet still hold that permission through nested groups.

## 15. Role assignment request and approval workflow

Access request workflows should capture enough detail for approvers to assess need and risk.

A solid request includes:

- Principal and manager/owner.
- Role, permission purpose, and resource scope.
- Environment, data classification, and business impact.
- Duration or expiration condition.
- Related ticket/project/incident.
- Justification and specific duties.
- Authorized approver without SoD conflicts.
- Completion evidence and next review date.

Reject vague requests like "need admin access to work." Requests must specify action, resource, and duration. For sensitive permissions, approvals must be independent and verifiable.

## 16. Temporary, permanent, and eligible assignments

Distinct assignment states:

- **Permanent active:** permissions remain effective until revoked.
- **Time-bound active:** permissions expire automatically at a specified time.
- **Eligible:** principal may request activation but currently lacks active permissions.
- **JIT activation:** permissions enabled for a short session/duration.
- **Emergency/break-glass:** emergency access under exception procedures.

Inventories and access reviews must distinguish these states. An eligible assignment still represents a capability to obtain privileges and requires governance; it is not equivalent to having no access.

For temporary assignments, verify that expiration is actually enforced by the platform or reliable automation. Avoid merely noting an end date in a ticket and hoping administrators remember to revoke it.

## 17. Role hierarchies and nested roles

Some applications or platforms allow roles to inherit other roles. Hierarchies reduce duplicate permission definitions but can produce obscure effective permissions.

Review:

- Which child roles does a parent role include?
- Are there cycles or overly deep inheritance chains?
- How many principals are affected by adding a permission to a parent role?
- Can child roles be assigned directly outside the hierarchy?
- Do deny policies override allow policies as expected?
- Can effective permissions be computed automatically?

Modifying a parent role can expand permissions for hundreds of users. Conduct impact analysis and proportional approval before altering hierarchies. Avoid complex hierarchies that prevent reviewers from understanding final privileges.

## 18. Cloud IAM role assignments

Cloud IAM typically supports roles across multiple scopes such as organization, folder, account/subscription, project, resource group, and resource. High-scope assignments can affect many child resources.

Controls:

- Choose the narrowest scope satisfying the requirement.
- Prefer maintained predefined roles where suitable.
- Review custom role permissions and wildcard actions.
- Separate resource management roles from IAM management roles.
- Restrict `PassRole`, `AssumeRole`, impersonation, or equivalent permissions.
- Inspect policy inheritance and deny controls.
- Monitor cross-account/cross-project trust relationships.
- Apply conditions/resource tags when reliably supported by the policy engine.

Never assign an organization-wide role to handle a task on a single bucket or database. Understand each cloud provider's semantics and how scope inheritance is enforced.

## 19. Kubernetes RBAC role assignments

Kubernetes uses `Role`/`ClusterRole` to define permissions and `RoleBinding`/`ClusterRoleBinding` to bind subjects to roles. A `Role` is typically namespace-scoped; a `ClusterRole` can apply cluster-wide or be bound within a namespace.

Illustrative example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: reports-reader-binding
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: reports-api
    namespace: reports
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: reports-reader
```

Review:

- Is the subject the exact user/group/service account?
- Is the binding namespace-scoped or cluster-wide?
- Does the role contain wildcard `*` verbs/resources?
- Does it grant permissions to read Secrets, create Pods, `exec`, `impersonate`, or `bind`/`escalate` roles?
- Are service account tokens mounted when unnecessary?
- Who holds permissions to create `RoleBinding`/`ClusterRoleBinding`?
- Do stale role bindings remain after workloads are deleted?

Permissions such as `bind`, `escalate`, `impersonate`, creating Pods in sensitive namespaces, or reading Secrets can enable privilege escalation. Inspect combined paths, not just individual verbs in isolation.

## 20. Application role assignments

Applications may store roles in a database, group claims inside tokens, or a policy service. Ensure role claims come from a trusted issuer and are verified server-side.

Controls:

- Never trust client-sent roles in request bodies/headers.
- Verify token issuer, audience, signature, and expiry.
- Verify assignments and scope server-side.
- Do not rely solely on hiding UI buttons to enforce authorization.
- Handle stale tokens after roles are revoked.
- Implement appropriate cache invalidation or short token lifetimes.
- Separate application admins from platform admins.
- Record audit logs when roles are assigned, modified, or revoked.

If an application relies on JWT role claims, updating a role in the database does not automatically take effect for already-issued tokens. Implement revocation, short TTLs, or authorization lookups aligned with risk requirements.

## 21. Group memberships and nested groups

Groups are a common way to distribute roles to many principals. However, nested groups and dynamic groups can make effective permissions hard to trace.

Review:

- Who can add/remove members?
- Does the group have an owner and purpose?
- Are there multi-tier nested groups?
- Which attributes drive dynamic membership?
- Are attributes verified and updated promptly?
- Are group memberships synchronized from HR/IdP according to lifecycle?
- Through how many groups does a user receive a role?
- Is any group shared across multiple environments or tenants?

Limit deep nesting and unowned groups. During role reviews, expand actual memberships and retain the grant path so access can be revoked accurately.

## 22. Cross-account, cross-tenant, and federated assignments

Role assignments can allow principals from another account, organization, or tenant to access resources. This is a high-risk trust relationship if subjects or conditions are overly broad.

Controls:

- Specify the exact external tenant/account and principal.
- Constrain audience, subject, issuer, and claims in federation.
- Require resource owner approval.
- Avoid wildcard principals or wildcard subjects unnecessarily.
- Apply conditions by repository, branch, workload, environment, or source identity.
- Review external trusts periodically and whenever partners change.
- Document data boundaries and responsibilities between both organizations.
- Revoke trust when contracts or integrations end.

Federation avoids long-lived credentials but does not automatically make trust safe. A trust policy accepting every repository in an organization can grant access to unrelated workloads.

## 23. Role assignment for CI/CD and automation

CI/CD pipelines commonly need permissions to read source, publish artifacts, deploy, or modify infrastructure. If every stage shares one powerful role, code running in less-trusted stages can abuse production privileges.

Design:

- Separate roles for build, test, publish, sign, and deploy.
- Use identity federation and short-lived tokens.
- Bind trust to specific repositories, protected branches, workflows, and environments.
- Restrict write and IAM permissions on pull request jobs.
- Require approvals for production deployments.
- Prevent build identities from granting themselves new roles.
- Audit role assumptions, session durations, and resource actions.
- Revoke roles when pipelines/repositories are decommissioned.

Pipeline role assignments must rely on verified workflow identities, not merely service account names or job names editable by contributors.

## 24. Role assignment changes and privilege escalation

A principal can gain higher privileges by assigning roles to themselves, adding themselves to groups, creating credentials for another identity, or modifying policies to expand permissions.

Permissions requiring close scrutiny:

- Creating/deleting role assignments.
- Modifying role definitions or permission sets.
- Managing group memberships.
- Impersonating/assuming another identity.
- Creating service accounts or credentials.
- Modifying trust/federation policies.
- Changing scopes, conditions, or inheritance.
- Disabling audits or deleting evidence.

Evaluate attack paths across permission chains. For example, permission to create a service account combined with permission to assign roles and create keys can produce a new broadly privileged principal. Do not check only who is currently an admin; identify who can become an admin through intermediate administrative permissions.

## 25. Deny policies, conflicts, and effective access

Some systems support explicit denies, permission boundaries, session policies, or conditions to constrain role-granted permissions. Precedence among allow, deny, and inheritance varies by platform.

Review:

- Do denies apply across parent/child scopes as expected?
- Do permission boundaries constrain role sessions?
- Does group/role inheritance bypass conditions?
- Do policy conflicts open permissions unexpectedly?
- Does any default-allow or fallback exist?
- Is policy evaluation covered by test cases?

Do not assume every system shares the same "deny overrides allow" semantics. Read the authorization engine's semantics and verify effective permissions via simulation tools or scoped tests.

## 26. Access reviews and recertification

Access reviews confirm that principals still need their current roles and scopes. Review frequency should reflect sensitivity, privilege, and organizational churn.

Reviews should check:

- Does the principal still exist and belong to the team/organization?
- Does the role match current duties?
- Is the scope broader than needed?
- Is the assignment direct, group-based, inherited, or eligible?
- Are there duplicate roles or permissions received through multiple paths?
- Are justification and owner still valid?
- Have temporary assignments expired?
- Are there SoD conflicts or external trusts?

Admin, signing, finance, production data, and IAM roles should be reviewed more frequently than ordinary document-reading roles. Reviews must produce explicit keep, reduce, revoke, or justification decisions with preserved evidence.

## 27. Joiner, mover, leaver, and lifecycle automation

Role assignments must evolve with personnel and workload lifecycles. Joiner/mover/leaver (JML) processes provision initial access, update roles upon role changes, and revoke access upon departure.

Design:

- Joiner: grant baseline roles based on verified team and position.
- Mover: recalculate roles for new duties, removing old permissions before or alongside granting new ones per policy.
- Leaver: disable identity, revoke sessions/tokens, and remove assignments/group memberships.
- Contractor: attach sponsor, end date, and review cadence.
- Workload decommission: delete identity, federation trust, roles, and credentials.

Do not merely disable a user while leaving service tokens or access keys valid. Lifecycle governance must cover principals, groups, role assignments, credentials, and sessions.

## 28. Break-glass and emergency access

Break-glass access provides emergency privileges to restore service or handle incidents when normal workflows are unavailable. This is a high-risk exception requiring dedicated controls.

Requirements:

- Minimal number of emergency principals.
- Strongly protected credentials/identities stored under secure procedures.
- Activation requires justification and immediate notification.
- Bounded duration, auto-expiry, and post-use review.
- Audits cannot be deleted by that principal.
- Periodic testing to confirm availability when needed.
- Credential rotation after use if exposure risk exists.
- Review of every action executed during the emergency session.

Never use break-glass as a daily administrative account. Whenever used, conduct a post-incident review and verify permissions return to normal state.

## 29. Role assignments via APIs and automation

Role assignments are often created via console, API, CLI, IaC, or workflows. Automation brings consistency but can amplify mistakes if templates or service identities are overprivileged.

Controls:

- Allow only API callers with required assignment permissions.
- Validate principal, role, and scope before writing.
- Enforce idempotency to avoid duplicate assignments.
- Enforce approval gates for sensitive roles.
- Record actor, source, change ID, and before/after state.
- Restrict assignment delete/update permissions.
- Detect drift between desired state and runtime state.
- Provide rollback and reconciliation upon mid-flight API failures.

Do not use one automation identity permitted to assign every role at every scope if a pipeline manages only a single application. Partition provisioning privileges by domain and resource boundary.

## 30. Policy-as-code and role assignment governance

Policy-as-code can block baseline violations prior to deployment or detect drift afterward.

Example policies:

- Disallow permanent admin roles for regular users.
- Disallow workloads from receiving IAM admin rights without an exception.
- Disallow sensitive roles at organization scope when only one resource is needed.
- All external principals must have an owner, expiry, and approval.
- Production assignments must carry a ticket/change reference.
- New roles require permission review and an owner.
- Disallow untrusted CI jobs from assuming production deploy roles.
- All temporary assignments must have enforced expirations.

Exceptions require an owner, rationale, scope, compensating controls, expiry, and reviewer. Never turn policies into permanent allowlists.

## 31. Logging, monitoring, and alerting

Monitor both assignment changes and permission usage to detect abuse.

Events to log:

- Principal, role, scope, and action.
- Actor creating, modifying, or deleting assignments.
- Assignment source: direct, group, inherited, federation, or automation.
- Approval/ticket and justification references.
- Start/end times, activations, and session IDs.
- Group membership or role definition changes.
- Role assumptions, impersonations, and token issuances.
- Denied actions, privilege escalation attempts, and policy failures.
- Break-glass activations and post-use reviews.

Alert when admin roles are assigned outside change windows, assignments broaden scope, external principals are added, service accounts receive IAM rights, users self-elevate, or audit logging is altered. Protect log integrity and retention; never allow monitored principals to erase their own trails.

## 32. Role assignment inventory

The inventory must reflect effective permissions and grant sources, not just direct role lists.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Principal | ID, type, issuer, status | Identify identity |
| Role | Role ID/name, version, owner | Identify role |
| Permission | Action/resource type, sensitive flag | Understand permissions |
| Scope | Tenant/account/project/namespace/resource | Identify scope |
| Assignment path | Direct/group/nested/inherited/federated | Trace grant provenance |
| Condition | Attribute, MFA, device, network, tag | Understand conditions |
| Time | Created, activated, expires, last used | Manage duration |
| Governance | Request, justification, approver, ticket | Control approvals |
| Ownership | Principal owner, resource owner, role owner | Assign accountability |
| Lifecycle | Permanent/eligible/JIT/emergency | Identify state |
| Effective access | Calculated permissions and conflicts | Assess actual privileges |
| Evidence | Last review, audit reference, `observed_at` | Verify |

Sample record:

```yaml
assignment_id: orders-report-reader-prod
principal:
  type: group
  id: grp-orders-analysts
  owner: orders-data-owner
role:
  name: ReportViewer
  version: 3
  permissions:
    - reports.read
scope:
  resource: orders-production-reports
  level: resource
assignment:
  source: group
  state: active
  start: approved-start-time
  expires: review-or-expiry-date
governance:
  request: access-request-reference
  approver: data-owner
  justification: read-operational-reports
review:
  last_review: recorded-in-evidence
  next_review: scheduled-date
```

Values are illustrative only. Never place credentials or tokens in the inventory. For group-based assignments, store the membership path or reference so actual receiving principals can be computed.

## 33. Scoped testing of role assignments

Testing must define identities, roles, scopes, resources, and allowed operations. Use test tenants/projects or canary principals; never attempt self-escalation in production outside approved scope.

The plan should record:

- In-scope identities/principals and roles.
- Related resources, tenants, accounts, projects, or namespaces.
- Assignment sources: direct, group, inheritance, federation, or automation.
- Expected allow/deny actions and scope boundaries.
- Whether operations are read-only or assignment changes in a test environment.
- No production admin assignments or out-of-scope data access.
- Request count and duration limits.
- Stopping conditions, owner, rollback, and contacts.
- Audit references and evidence to retain.

Safe verification steps:

1. Reconcile role definitions, owners, and permissions against the inventory.
2. Compute effective access across direct, group, nested group, and inheritance paths.
3. Verify assignments match expected principal, role, scope, and conditions.
4. Verify users cannot self-assign roles or alter memberships outside authority.
5. Test deny policies, permission boundaries, and scope inheritance.
6. Attempt out-of-scope resource access with a canary principal to confirm denial.
7. Verify temporary/JIT assignments auto-expire and sessions revoke per policy.
8. Check SoD combinations and approval independence.
9. Verify service accounts/CI identities lack excess IAM permissions.
10. Verify audits record actor, assignment path, role, scope, and outcome.
11. After remediation, retest and update the inventory.

Never use real production privileges to test privilege escalation or self-grant admin. Use sandbox environments, test identities, and rollback-capable policy tests.

## 34. Responding when role assignments are abused

When anomalous assignments, sudden privilege increases, or principal compromises are detected, identify effective permissions and every grant path.

Procedure:

1. Identify principal, role, scope, assignment source, and change timestamp.
2. Preserve identity audits, group membership history, API events, and approval records.
3. Identify the actor who created the assignment and which principals used the permissions.
4. Disable/revoke assignments or sessions per runbook, accounting for service impact.
5. Revoke related tokens, credentials, federation trusts, or sessions.
6. Inspect role definitions, groups, nested memberships, inheritance, and policy changes.
7. Identify resources/data/actions accessed or modified.
8. Restore approved roles/scopes and verify effective access.
9. Check for persistence such as new service accounts, keys, tokens, or automation jobs.
10. Rotate credentials and remediate resources if compromise indicators exist.
11. Update inventories, alerts, policies, and access reviews.

Do not simply delete the anomalous assignment if the attacker still holds permission to recreate it via group management, role administration, or an automation identity. Close both the grant path and already-issued sessions.

## 35. Risk prioritization and management metrics

Prioritize based on permission sensitivity, scope, principal type, escalation capability, and assignment duration.

| Factor | Evaluation question |
|---|---|
| Privilege | Can the role administer IAM, keys, networks, data, or audits? |
| Scope | Is the assignment at resource level or organization/cluster level? |
| Principal | Human, workload, external identity, or shared account? |
| Path | Direct, nested group, inherited, or federated? |
| Duration | Permanent, eligible, JIT, or emergency? |
| Change control | Does it have an owner, justification, approval, and expiry? |
| SoD | Are there combinations allowing one principal to control an entire chain? |
| Escalation | Can the principal self-assign roles or alter trust policies? |
| Effective access | Are permissions broadened by inheritance or duplicate paths? |
| Evidence | Are recent audits and access reviews present? |

Typically high-priority cases:

- Permanent admin roles assigned to users or broad groups.
- Assignments at tenant/organization/cluster scope when only resource scope is needed.
- Workloads holding permission to create role assignments or impersonate identities.
- External federation trusts accepting overly broad subjects.
- Group owners able to add members to privileged groups without approval.
- Temporary assignments lacking enforced expiration.
- Users able to both request and approve sensitive permissions.
- Role definitions containing wildcard actions or secret-read permissions.
- Inability to compute effective access due to complex nested groups/inheritance.

Metrics to track:

| Metric | Meaning |
|---|---|
| Number of principals with active privileged roles | Tracks privileged footprint |
| Percentage of privileged access using JIT/PIM | Measures reduction in standing privilege |
| Percentage of assignments with owner/justification/expiry | Measures governance coverage |
| Number of assignments broader than required scope | Tracks over-scoping |
| Percentage of access reviews completed on time | Measures recertification |
| Number of orphan roles/groups and unowned principals | Detects orphaned privileges |
| Number of unreviewed external trusts/assignments | Tracks external exposure |
| Number of unresolved SoD conflicts | Measures duty conflicts |
| Revocation time after leaver or incident | Measures lifecycle/containment |
| Number of out-of-workflow assignment changes | Detects bypasses |

Each metric needs a defined scope, denominator, data source, and cadence. Do not use raw role counts as a safety metric; evaluate effective permissions, scope, principal, and assignment paths.

## 36. Practical example: time-bound production operations access

An on-call engineer needs to restart a production workload and view logs in the `orders` namespace. The team currently grants permanent `ClusterAdmin` to the entire operations group for convenience. This allows every member to read Secrets, create `RoleBinding`s, and modify workloads across all namespaces.

| Observation | Risk | Remediation direction |
|---|---|---|
| Permanent `ClusterAdmin` | Cluster-wide blast radius | Split roles by duty |
| Entire group receives identical rights | Not tied to specific incidents | Assign roles by principal and on-call shift |
| Permissions to read Secrets and edit RBAC | Can extract credentials and self-escalate | Remove unneeded permissions |
| No expiry | Privileges persist after shift ends | Time-bound JIT activation |
| No access reviews | Former members retain rights | Sync lifecycle and recertification |

The team creates an `OrdersWorkloadOperator` role permitting only required operations in the `orders` namespace, alongside an `OrdersLogReader` role for reading logs. Eligible engineers request activation via PIM/JIT, supply an incident reference, complete MFA, and obtain independent approver sign-off. Assignments auto-expire, audits record activations and operations, and `ClusterAdmin` is reserved solely for break-glass under a separate procedure. Sandbox testing confirms the principal cannot read Secrets, create `RoleBinding`s, or act in other namespaces.

This example shows role assignments must bind to duty, scope, and duration. A production operational role need not default to cluster-wide administrative privileges.

## 37. Common mistakes

- **Assigning roles by generic job title:** permissions do not match actual duties.
- **Using admin roles as default roles:** creates overprivilege and large blast radius.
- **Checking only direct assignments:** misses groups, nested groups, and inheritance.
- **Omitting scope:** roles may apply more broadly than intended.
- **Sharing service accounts:** hinders accountability and accurate revocation.
- **Granting workloads overly broad roles:** code compromise becomes IAM compromise.
- **Failing to separate assignment creation and approval:** one person can self-escalate.
- **Leaving temporary assignments without enforced expiry:** permissions persist indefinitely.
- **Assuming JIT is automatically safe:** role permissions and approvals may still be overly broad.
- **Not reviewing role hierarchies:** changing a parent role expands permissions unexpectedly.
- **Not calculating SoD across multiple groups:** conflicting privileges remain hidden.
- **Ignoring tokens/sessions after revocation:** permissions remain usable until expiration.
- **Deleting only the assignment without fixing the grant path:** attackers can reassign via groups/APIs.
- **Not auditing role definition changes:** permissions can grow without any assignment change.
- **Not inventorying external federations:** external principals retain access after integrations end.

## 38. Role assignment management checklist

- [ ] Every role has a purpose, owner, and reviewed permissions.
- [ ] Roles are designed around duties, not merely job titles.
- [ ] Principal, role, scope, conditions, and duration are clearly defined.
- [ ] Scope is the narrowest meeting requirements; inheritance is included in effective access.
- [ ] Direct, group, nested group, dynamic, and federated assignments are inventoried.
- [ ] Human identities are tied to joiner/mover/leaver lifecycles.
- [ ] Workloads/service accounts have dedicated identities and least-privilege permissions.
- [ ] Privileged roles are separated, limited as permanent grants, and protected with MFA.
- [ ] JIT/PIM enforces justification, approval, duration, and auto-expiry.
- [ ] SoD conflicts are evaluated across combined permissions and group memberships.
- [ ] Temporary/eligible/emergency assignments have distinct states and workflows.
- [ ] Cloud IAM, Kubernetes RBAC, and application role bindings are checked per platform semantics.
- [ ] Cross-account/tenant federations have explicit subject, audience, owner, and expiry.
- [ ] CI/CD roles are separated across build, publish, sign, and deploy.
- [ ] Permissions to create role assignments, edit roles, and manage groups are restricted.
- [ ] Deny policies, permission boundaries, and role hierarchies are tested.
- [ ] Access reviews are completed on schedules matching risk.
- [ ] Break-glass is protected, audited, and reviewed after use.
- [ ] API/automation assignments enforce validation, approval, idempotency, and auditing.
- [ ] Policy-as-code blocks assignments exceeding baseline and governs exceptions.
- [ ] Logging covers assignment changes, activations, role usage, and denied actions.
- [ ] Incident response covers revoking assignments, sessions, tokens, and grant paths.
- [ ] Testing uses sandboxes/canaries without self-escalating in production out of scope.
- [ ] Inventories contain owner, justification, review date, expiry, and evidence.

Role assignment is the mechanism turning roles and permissions into real privileges for each principal on resources. When organizations govern principals, role definitions, scopes, inheritance, group memberships, durations, approvals, and effective access, permissions match duties and can be traced and revoked before becoming privilege escalation paths.
