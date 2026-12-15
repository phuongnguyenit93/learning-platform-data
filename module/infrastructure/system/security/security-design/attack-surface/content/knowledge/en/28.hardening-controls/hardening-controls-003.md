# Least Privilege

## Learning Objectives

After this lesson, you will be able to:

- Explain the least privilege principle and relate it to attack surface, blast radius, and trust boundaries.
- Identify the principal, action, resource, scope, context, and expiration of a permission.
- Design permissions for human users, service identities, automation, containers, and vendors.
- Apply RBAC, ABAC, resource-level authorization, and separation of duties.
- Restrict administrative privileges using just-in-time access, privileged access management, and step-up authentication.
- Narrow IAM permissions, database grants, network access, secret access, and storage permissions.
- Manage permissions across their lifecycle: provisioning, modification, review, revocation, and handling credential compromise.
- Detect excess permissions, shared accounts, stale grants, and privilege escalation.
- Test allow/deny permissions by principal, action, resource, and context.
- Measure and maintain least privilege as systems, teams, and workloads evolve.

## 1. What Is Least Privilege?

**Least privilege** is the principle of granting each user, process, service, or workload only the minimum permissions needed to complete its assigned task, within an appropriate resource scope and timeframe. Permissions must be constrained by action, resource, tenant, environment, and context; additional access is granted only upon verified need.

Least privilege is a cornerstone of **hardening controls** because it reduces the likelihood that a compromised identity can be abused to access other assets or perform unintended actions. If a service is compromised but has permission only to read a specific set of objects, an attacker will struggle to use that service to alter IAM, read secrets, or access all tenants.

This principle applies to human identities, service accounts, CI/CD runners, containers, database users, cloud roles, API tokens, vendor access, and operator privileges.

### 1.1. Least privilege does not mean read-only

A job may need to write data, but only to a specific prefix, table, or resource. An operator may need to restart a service without modifying network policies. Grant the exact required actions and resources rather than only categorizing broadly as read/write.

### 1.2. Least privilege and deny by default

Deny by default means any permission not explicitly granted is denied. Least privilege defines the smallest necessary set of permissions. The two principles complement each other: deny by default, then grant task-specific permissions.

### 1.3. Permissions are part of the attack surface

Every role, token, key, policy, group membership, and trust relationship creates an access path. Permission inventories help trace paths from principals to assets and identify permissions that could enable privilege escalation or lateral movement.

## 2. Permission Model: Principal, Action, Resource, and Context

An authorization decision must determine who performs what action on which resource under what conditions.

### 2.1. Components

- **Principal:** user, group, service identity, workload, or delegated actor.
- **Action:** read, write, delete, export, approve, deploy, decrypt, administer.
- **Resource:** record, file, database, bucket, API, namespace, account, or system.
- **Scope:** tenant, project, environment, region, resource prefix, or collection.
- **Context:** time, device, network, authentication assurance, ticket, or job.
- **Decision:** allow, deny, or require additional approval/step-up.

### 2.2. Example

A reporting service needs to read objects within an assigned tenant's prefix. Reasonable permission would be read access on a specific prefix in the production account. Permissions to list the entire bucket, delete objects, change bucket policies, or decrypt keys for all tenants are unnecessary for that task.

### 2.3. Scope must be enforced

Writing scope into a policy is insufficient if the application ignores resource context. The destination service must verify resource ID, tenant, and action before executing. Never trust tenant IDs or roles self-declared by the caller in a request.

### 2.4. Effective permissions

Effective permissions are the union of roles, groups, direct grants, inherited policies, resource policies, token claims, and delegated access. Evaluate effective permissions rather than inspecting a single role in isolation.

## 3. Classifying Identities and Permissions

Each principal type requires different provisioning and review mechanisms.

| Identity | Example | Key Controls |
|---|---|---|
| Human user | Employee, operator, support | SSO, MFA, role, access review |
| Privileged human | Security admin, cloud admin | PAM, JIT, approval, session audit |
| Service identity | Microservice, API client | Workload identity, scope, audience |
| Automation | CI job, scheduler, bot | Short-lived credential, job-specific role |
| Container/workload | Pod, VM, function | Runtime identity, namespace/resource scope |
| Vendor/partner | External support, integration | Federation, expiry, tenant scope |
| Emergency identity | Break-glass account | Custody, MFA, alert, post-review |

### 3.1. Do not use shared identities

Shared accounts destroy attribution and allow one person's or workload's permissions to be used by multiple actors. Use individual identities or traceable delegated identities.

### 3.2. Separate humans and workloads

Human administrators should not share credentials with services or scheduled jobs. Separating identities allows scoping, rotation, and auditing by purpose.

### 3.3. Inactive identities

Accounts, service principals, or keys without an owner should be disabled/revoked after verifying dependencies. Do not keep permissions indefinitely simply because usage is unclear.

## 4. Distinguishing Necessary vs. Excessive Permissions

Least privilege starts by understanding the actual task.

### 4.1. Task-based analysis

For each principal, record:

- Business task.
- Systems and resources requiring access.
- Actions to perform.
- Frequency and duration.
- Environment and tenant.
- Dependencies and failure behavior.
- Owner and approver.

### 4.2. Usage telemetry

Use audit logs, cloud access analyzers, database audits, and application telemetry to see which permissions are actually used. Low usage does not automatically prove excess permission; infrequent tasks like DR or key rotation may still be needed.

### 4.3. Compare granted vs. used

Compare granted permissions against actions used over a representative timeframe. Identify unused permissions, overly broad grants, and permissions that can be narrowed in scope.

### 4.4. Do not narrow automatically from a single snapshot

A single observation window does not cover every cycle. Combine owner confirmation, scheduled workflows, DR tests, and incident response requirements before removing permissions.

## 5. RBAC and Role Design

Role-Based Access Control (RBAC) assigns permissions to roles and assigns principals to roles.

### 5.1. Task-oriented roles

Create roles based on job functions: report reader, deployment operator, incident responder, tenant support, or key custodian. Avoid broad roles like superuser for daily operations.

### 5.2. Role composition

A user may hold multiple roles. Evaluate combined permissions when roles overlap to avoid two seemingly safe roles combining into administrative access.

### 5.3. Role hierarchy

Role inheritance must be explicit and bounded. Verify child roles do not inadvertently inherit sensitive permissions from parent roles.

### 5.4. Role sprawl

Too many roles are hard to review and encourage exceptions. Use a role catalog, naming conventions, owners, and versioning. Separate roles by service/environment when permissions differ significantly.

### 5.5. Role review

Periodically confirm membership, purpose, owner, and effective permissions. Remove memberships when users switch teams, leave, or change responsibilities.

## 6. ABAC and Contextual Authorization

Attribute-Based Access Control (ABAC) uses attributes of the principal, resource, action, and context to make access decisions.

### 6.1. Attribute examples

- Principal: team, job function, clearance, employment status.
- Resource: tenant, owner, classification, environment.
- Action: read, approve, delete, export.
- Context: device posture, network zone, time, ticket, MFA strength.

### 6.2. Policy example

A support operator can view files of an assigned tenant only with a valid ticket, recent MFA session, and active support entitlement. Policies must be enforced server-side and decisions audited.

### 6.3. Attribute integrity

Do not trust client-supplied attributes. Obtain roles, tenants, device posture, and employment status from trusted identity/configuration sources or verify signatures/context.

### 6.4. Policy complexity

ABAC is flexible, but complex policies can be difficult to test. Use policy-as-code, allow/deny tests, reviews, and versioning. Define fail-closed behavior when the policy service fails.

## 7. Resource-Level and Tenant-Level Least Privilege

Broad roles are insufficient to protect data and resources.

### 7.1. Object-level authorization

Each request must verify whether the principal has permission on the specific object. Do not rely on hard-to-guess IDs or the fact that a user could call the endpoint.

### 7.2. Tenant isolation

Tenant context must come from a verified identity or server-side mapping. Queries must be scoped by tenant and resource ownership. Check bulk operations and nested objects.

### 7.3. Field-level permissions

A user may be allowed to read a profile but not credentials, payment references, or security metadata. Use projections/field policies to return only necessary data.

### 7.4. Collection and list access

Permission to read one object does not imply permission to list the entire collection. Restrict pagination, filtering, and exports by scope.

### 7.5. Cross-tenant exceptions

Cross-tenant access requires a purpose, approval, expiration, scope, and dedicated audit. Do not use a global admin role to bypass tenant boundaries.

## 8. Privileged Access Management and Just-in-Time Access

Privileged permissions should be granted when needed and revoked upon completion.

### 8.1. JIT access

Just-in-time access grants temporary permissions for time-bound tasks. Requirements typically include a ticket/change reference, justification, scope, approver, and expiry.

### 8.2. PAM

Privileged Access Management can manage credentials, session recording, approvals, password rotation, and privileged workflows. Protect the PAM system itself because it controls elevated access.

### 8.3. Step-up authentication

For granting roles, exporting keys, purging data, or changing security policies, require appropriate MFA/re-authentication. Authentication assurance must tie to the action and duration.

### 8.4. Session control

Limit session lifetimes, idle timeouts, concurrent sessions, and source contexts. Record actor, target, command/action, and result per policy.

### 8.5. No standing privilege

Minimize standing admin permissions. Keep emergency access separate, with custody, MFA, alerts, and post-incident review. Never use break-glass accounts for routine tasks.

## 9. Service Identity and Workload Privilege

Service identities often run continuously and can create a large blast radius if compromised.

### 9.1. Identity per service

Create a distinct identity for each service or workload. Do not reuse a single service account across multiple applications or tenants.

### 9.2. Task-based scope

An email-sending worker only needs permission to send via the provider. A file parser only needs permission to read specific objects and write output to a dedicated area. Do not grant storage or database admin permissions if unnecessary.

### 9.3. Workload identity

Prefer workload identity or federation over static keys. Restrict issuer, subject, audience, environment, and trust conditions.

### 9.4. Token lifetime

Use short-lived credentials that automatically rotate and can be revoked. Avoid storing long-lived tokens in images, source code, or configuration files.

### 9.5. Caller context

If a service calls downstream services on behalf of a user, preserve delegated context and verify permissions at the destination. Prevent broad service accounts from becoming a confused deputy.

## 10. Cloud IAM Least Privilege

Cloud IAM typically involves multiple policy layers and trust relationships.

### 10.1. Actions and resources

Restrict to required actions and specific resources. Avoid wildcard actions/resources without clear justification and approval.

### 10.2. Conditions

Use conditions based on account, region, tag, network, principal, encryption context, or session context when supported by the platform. Test both allow and deny cases.

### 10.3. Trust policies

Restrict who can assume roles, federation subjects, and token audiences. Do not allow external principals or all workloads to assume the same role.

### 10.4. Resource policies and key policies

A narrow IAM role is insufficient if a bucket, queue, or KMS key policy widens access. Evaluate effective permissions across both identity and resource policies.

### 10.5. Root and organization admin

Restrict usage of root accounts, organization admins, and break-glass accounts. Protect with MFA, custody, alerts, and approval processes.

## 11. Container, Kubernetes, and Host Privilege

Runtime privileges directly affect an attacker's ability to escalate from a container to a node or cluster.

### 11.1. Containers

- Run as non-root whenever possible.
- Drop unnecessary Linux capabilities.
- Avoid privileged mode.
- Do not arbitrarily mount the host filesystem or runtime sockets.
- Use a read-only root filesystem when appropriate.
- Limit CPU, memory, processes, and writable paths.

### 11.2. Kubernetes RBAC

Separate roles by namespace and resource. Avoid `cluster-admin` for service accounts. Restrict creating pods, `exec`, secrets, role bindings, and admission controls.

### 11.3. Workload identity

Separate service accounts per workload. Do not auto-mount tokens unless needed. Restrict token audiences and cloud API permissions.

### 11.4. Node and host access

Restrict SSH, `hostPath`, debug containers, and node administration. Use access gateways/JIT and auditing when administration is required.

### 11.5. Admission and policy

Use policies to block privileged containers, host namespaces, unsafe volumes, and unauthorized service accounts. Monitor policy drift and exception expiry.

## 12. Database and Storage Permissions

Data must be protected by action, schema, table, row, object, and key.

### 12.1. Database accounts

Separate application users, migration users, reporting users, and DBAs. Runtime applications should not use owner/superuser accounts.

### 12.2. Read/write scope

Grant only required `SELECT`/`INSERT`/`UPDATE`/`DELETE` permissions on specific schemas/tables. Use row-level security or tenant-scoped queries when appropriate. Restrict DDL and `GRANT` privileges for applications.

### 12.3. Storage permissions

Restrict by bucket/container/prefix, object action, and tenant. Separate upload, read, scan, promote, delete, and administer permissions.

### 12.4. Encryption keys

Grant decrypt permissions only to required principals. Separate keys by purpose/environment/tenant when appropriate and audit decrypt operations.

### 12.5. Backups and exports

Backup operators do not inherently need access to all plaintext data. Separate permissions to create, restore, export, and delete backups.

## 13. Network and Management Privilege

Network access is also a privilege that must be granted minimally.

### 13.1. Network paths

Open only required sources/destinations/ports/protocols. Avoid unrestricted egress or access to management networks from application workloads.

### 13.2. Admin networks

Separate the management plane from the data plane. Use access gateways, MFA, JIT, and source restrictions for admin endpoints.

### 13.3. Service-to-service

Authenticate workload identities and authorize actions/resources at the destination. Being on an internal network is not sufficient proof of authorization.

### 13.4. DNS and proxies

Restrict who can modify DNS, proxy routes, and egress policies. Network control plane admin rights must be separated from application operations.

### 13.5. Network exceptions

Temporary rules require an owner, purpose, expiry, and alerts. Review periodically to remove obsolete rules.

## 14. Secret, Key, and Certificate Access

Permission to read a secret can equate to access across many downstream systems.

### 14.1. Secret scope

Each workload reads only the secrets it needs. Separate secrets by environment, service, and tenant. Do not use a shared vault credential across all workloads.

### 14.2. Key usage

Distinguish encrypt, decrypt, sign, verify, and administer. A service that only verifies signatures should not have permission to use the private signing key.

### 14.3. Certificate lifecycle

Restrict permissions to issue, renew, revoke, and export private keys. Monitor certificates with overly broad SANs/subjects.

### 14.4. Rotation and revocation

When a service or user no longer needs access, revoke secrets/keys/tokens and identify consumers. Do not simply remove references while leaving old credentials valid.

### 14.5. Secret access auditing

Record principal, secret ID, operation, timestamp, and result; do not record secret values. Alert when a principal reads secrets outside its baseline.

## 15. CI/CD and Developer Privilege

Build/release identities can alter code and production workloads.

### 15.1. Pipeline permissions

Separate permissions to read source, build, publish artifacts, sign, deploy, and administer. Each job receives only the permissions needed for its stage.

### 15.2. Untrusted pull requests

Do not provide production secrets or deployment permissions to workflows running code from forks/untrusted sources. Isolate runners and caches by trust level.

### 15.3. Developer access

Developers need permissions on appropriate repositories and environments, not default production admin access. Use JIT or approvals for production debugging/deployments when needed.

### 15.4. Artifact registries

Separate push, pull, delete, and admin. Release pipelines push only to required repositories. Deployments accept only signed/approved artifacts.

### 15.5. IaC permissions

Restrict deployment identity permissions by stack/account. Review policy changes and prevent roles from modifying the very controls restricting them.

## 16. API, Application, and Business Permissions

Least privilege must exist inside business logic, not just IAM.

### 16.1. Action-level permissions

Distinguish view, update, approve, export, delete, grant-role, and impersonate. Do not use a single admin role for every action.

### 16.2. Object-level permissions

Verify ownership and tenant scope for each resource. Do not rely on hard-to-guess IDs or hidden UI controls.

### 16.3. Field-level permissions

Return only needed fields and prevent mass assignment to server-owned fields such as role, owner, tenant, or security state.

### 16.4. Delegation

When support or a service acts on behalf of a user, record the original actor, represented subject, purpose, scope, and expiry. Preserve caller context.

### 16.5. Approval and separation of duties

Separate request, approve, and execute for high-impact actions. Prevent any principal from granting themselves permissions above their role ceiling.

## 17. Permissions Across the Identity Lifecycle

Permissions must evolve with a principal's role and status.

### 17.1. Joiner

Grant permissions based on job function and approved roles. Do not copy all permissions of a predecessor.

### 17.2. Mover

When changing teams or roles, revoke old permissions while granting new ones. Avoid accumulating permissions across multiple positions.

### 17.3. Leaver

Disable accounts, revoke sessions/tokens/keys, remove group memberships, and handle delegated access. Check local accounts and vendor identities outside the primary IdP.

### 17.4. Workload lifecycle

When a service/job retires, revoke service principals, secrets, certificates, role trusts, queue ACLs, and storage permissions. Clean up related artifacts, caches, and backups.

### 17.5. Temporary access

Attach expirations and automate revocation. Do not rely on manual reminders to end temporary permissions.

## 18. Access Reviews and Entitlement Governance

Least privilege must be maintained through periodic and event-driven reviews.

### 18.1. Review scope

Review users, groups, roles, service principals, API keys, tokens, database grants, cloud policies, storage ACLs, and vendor access.

### 18.2. Owner attestation

Owners confirm purpose, scope, usage, business need, and expiration. Reviews must display effective permissions and inherited grants.

### 18.3. Risk-based cadence

Admin, cross-tenant, production, key management, and data export permissions require more frequent reviews than low-sensitivity read permissions.

### 18.4. Orphan and stale access

Identify ownerless principals, inactive accounts, roles without consumers, expiring keys, or purposeless trust relationships.

### 18.5. Evidence

Record reviewers, decisions, revoked permissions, exceptions, and next review dates. Do not treat sending reminder emails as evidence of completion.

## 19. Monitoring and Detecting Privilege Abuse

### 19.1. Events to log

- Role/group membership changes.
- IAM policy and trust relationship changes.
- Assume-role/token exchanges.
- Secret/key reads/decrypts/signs.
- Admin APIs and privileged actions.
- Database grants and storage ACL changes.
- Container privilege/host access.
- CI/CD permissions and deployment identities.
- JIT/PAM requests, approvals, and sessions.

### 19.2. Anomalous indicators

- Principal accessing out-of-baseline resources.
- Role granted immediately before an export/delete.
- Service account calling management APIs unrelated to its task.
- Tokens with unusual audiences/scopes.
- Multiple denied requests preceding a privileged success.
- Old credentials used after retirement.
- Workloads accessing other secrets or tenants.

### 19.3. Correlation

Correlate actor, session, request, job, resource, approval, and policy decision. A single permission change might be legitimate; combined with secret reads and data exports, it may warrant investigation.

### 19.4. Response

Revoke tokens/sessions, disable principals, remove roles, rotate secrets, isolate workloads, and preserve audit evidence. Identify affected downstream credentials or artifacts.

## 20. Implementing Least Privilege Step by Step

Do not narrow permissions en masse without understanding dependencies.

### 20.1. Baseline

Collect granted permissions, usage telemetry, owners, dependencies, and current policies. Classify permissions by risk.

### 20.2. Observe and simulate

Use policy simulation, access analyzers, or audit-only modes to predict denies before enforcing. Identify affected legitimate requests.

### 20.3. Narrow scope

Narrow actions, resources, tenants, environments, and conditions incrementally. Split shared identities before narrowing their permissions.

### 20.4. Canary rollout

Apply to a single service or small group. Monitor denied requests, error rates, and business workflows.

### 20.5. Remove stale grants

After verification, remove excess permissions and old credentials. Update IaC/policy sources so permissions are not recreated.

### 20.6. Continuous review

Assign owners, expirations, review cadences, and drift detection. Reassess when services, teams, or data flows change.

## 21. Scoped Testing of Least Privilege

Testing must define principal, action, resource, tenant, environment, and policy. Use test accounts/resources; do not attempt privilege escalation against production data outside authorized scope.

| Category | Cases to Verify | Expected Result |
|---|---|---|
| Principal | User/service without grant | Denied |
| Action | Read role calling delete/export | Denied |
| Resource | Principal accessing out-of-scope object | Denied |
| Tenant | Tenant A accessing tenant B resource | Denied |
| Field | Request modifying role/owner/tenant | Server-owned fields unchanged |
| RBAC | Combined roles creating out-of-policy permissions | Detected and blocked |
| ABAC | Untrusted or stale attributes | Not used to allow |
| JIT | Expired permission | Automatically revoked |
| Token | Wrong audience/issuer/scope | Rejected by destination |
| Service | Workload calling unauthorized downstream service | Denied |
| Cloud IAM | Wildcard action/resource | Blocked by policy review/gate |
| Kubernetes | Pod requesting privileged/host access | Blocked by admission policy |
| Secret | Principal reading unrelated secret | Denied and audited |
| CI/CD | Untrusted PR requesting deploy secret | Not issued |
| Revocation | Old token after revocation | No longer accepted |
| Review | Ownerless principal or stale grant | Detected |
| Monitoring | Out-of-baseline privileged action | Alert/correlation fires |
| Recovery | Break-glass access | Requires MFA, expiry, and audit |

### 21.1. Permission matrix

Build a principal/action/resource matrix per service. Include allow and deny cases, delegated access, tenant boundaries, and emergency paths.

### 21.2. Post-change testing

Re-evaluate whenever adding roles, services, tenants, APIs, data stores, cloud accounts, workloads, vendors, or automation. Test after changing identity providers, policy engines, token claims, and deployment pipelines.

## 22. Example: Narrowing Permissions of a Report Worker

A worker generates scheduled reports for tenants. It reads data from a database, fetches templates from object storage, and writes reports to a dedicated bucket.

### 22.1. Risky design

- Shared service account across multiple workers.
- Database account has read/write access across the entire schema.
- Storage role allows list/read/write/delete on the entire bucket.
- Worker can read secrets belonging to other services.
- Tokens lack audience and lifetime restrictions.
- No access reviews or per-tenant auditing.

A compromised worker could read other tenants' data, delete objects, or steal other workloads' credentials.

### 22.2. Least privilege design

1. Create a dedicated identity for the report worker per environment.
2. Database grants allow reading only necessary views/tables.
3. Queries always scope to the verified tenant.
4. Storage role only reads the template prefix and writes to the report prefix.
5. Do not grant delete or bucket administration unless required.
6. Secrets contain only credentials for required dependencies.
7. Short-lived tokens with a specific audience.
8. Restrict network egress to database, storage, and telemetry.
9. Audit tenant, report job, object, and result.
10. Review permissions periodically and revoke when the worker retires.

### 22.3. Reference flow

~~~text
Scheduled report job
        |
        v
Dedicated workload identity
        |
        +----> Read-only scoped database view
        |
        +----> Read approved template prefix
        |
        v
Generate tenant-scoped report
        |
        v
Write-only report destination
        |
        v
Audit + retention
~~~

### 22.4. Verification

Verify the worker can read the right views/templates and write to the right prefix, cannot list or delete other buckets, cannot read other services' secrets, and cannot access out-of-scope tenants. Verify token expiration and identity revocation after the job/service retires.

## 23. Common Mistakes

- **Granting admin to avoid permission errors:** increases blast radius and hides dependencies.
- **Reviewing only role names:** misses inherited and resource policies.
- **Using shared service accounts:** loses attribution and expands privileges across workloads.
- **Restricting actions without restricting resources:** principals can still impact all tenants.
- **Trusting client-supplied tenants/roles:** authorization can be spoofed.
- **Not revalidating at the destination:** intermediate services become confused deputies.
- **JIT without expiry:** temporary permissions become standing privileges.
- **Not revoking tokens/sessions:** roles are removed while old credentials remain valid.
- **Wildcard cloud permissions:** hard to justify needing all actions/resources.
- **Forgetting databases, storage, and KMS:** narrow application roles while the data plane remains wide open.
- **Giving CI/CD default production permissions:** compromised PRs or runners can deploy arbitrarily.
- **Not checking role combinations:** multiple roles together exceed policy limits.
- **No access reviews:** excess permissions accumulate over time.
- **Mass narrowing without canaries:** can disrupt production.
- **Not measuring effective permissions:** new policies fail to alter actual permissions as expected.

## 24. Least Privilege Review Checklist

- [ ] Every principal has a clear owner, purpose, and task.
- [ ] Permissions are described by principal, action, resource, scope, and context.
- [ ] Effective permissions including inherited/direct/resource policies are evaluated.
- [ ] RBAC roles are task-based with no overly broad roles.
- [ ] ABAC attributes come from trusted sources and policies have tests.
- [ ] Resource/tenant/field-level authorization is enforced.
- [ ] Human, service, automation, vendor, and emergency identities are separated.
- [ ] Service identities are dedicated per workload/environment/job.
- [ ] Tokens have appropriate audience, scope, and lifetime.
- [ ] JIT/PAM/step-up apply to privileged actions.
- [ ] Cloud IAM, trust policies, and resource policies lack unnecessary wildcards.
- [ ] Kubernetes/container/host privileges are restricted.
- [ ] Database, storage, backup, and KMS grants match tasks.
- [ ] Network ingress/egress opens only required flows.
- [ ] Secrets, keys, and certificates have scope, rotation, and revocation.
- [ ] CI/CD runners and deployment identities have least privilege.
- [ ] Joiner/mover/leaver and workload retirement have revocation workflows.
- [ ] Temporary access has expiration and auto-revocation.
- [ ] Access reviews cover orphan/stale grants and role combinations.
- [ ] Privileged activities and permission changes have auditing/alerts.
- [ ] Procedures exist to revoke tokens, isolate workloads, and preserve evidence.
- [ ] Policies roll out via simulation/canary with a rollback plan.
- [ ] Allow/deny tests cover principal/action/resource/tenant.
- [ ] Permissions are retested after changes and on schedule.

## Conclusion

Least privilege limits the actual permissions of each principal by task, action, resource, tenant, context, and time. This principle must be applied consistently across human users, service identities, cloud IAM, containers, databases, storage, networking, secrets, and CI/CD. RBAC/ABAC, JIT/PAM, resource-level authorization, short-lived credentials, and access reviews prevent excess privileges from accumulating. Narrowing permissions should rely on usage evidence, policy simulation, canaries, and retesting to avoid disrupting legitimate operations. When permissions are inventoried, audited, revoked, and continuously evaluated, a compromised identity is far less likely to become a broad access path to other assets.
