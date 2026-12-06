# Verifying Least Privilege for Users, Services, and Operational Tools

A service may meet its SLOs and have complete dashboards, backups, and runbooks, yet still not be production-ready if access permissions are overly broad or lack an accountable owner. Shared administrative accounts, service accounts with owner permissions, non-expiring tokens, and production access granted directly to many individuals all increase the risk of human error, abuse, or lateral compromise.

Within the scope of **DevOps Reliability Operations – Operational Readiness**, the team must verify least privilege across three identity groups: users, workloads/services, and operational tools. Each identity must only be permitted to perform the actions necessary for its assigned task, within an appropriate resource and time scope. Permissions must have an owner, an approval source, an expiration or review cycle, an audit trail, and a verified revocation process.

## The Principle of Least Privilege

Least privilege is the principle of granting an identity the smallest set of permissions sufficient to complete a legitimate task. Permissions are constrained by action, resource, environment, data scope, and time.

Examples:

- An on-call engineer can view production dashboards and logs, without needing permission to modify database configurations.
- A service only needs to read a specific group of secrets, without needing permission to list or download all secrets in the project.
- A deployment pipeline only needs to update workloads in a single namespace, without needing cluster-admin.
- A backup tool needs to read data and write backups to target storage, without needing permission to delete old backups or manage user accounts.
- A support account only needs to view order status, without needing access to full payment information.

Least privilege does not mean no one is ever granted elevated permissions. Some emergency tasks require special privileges. However, such permissions must be granted through a controlled process with a justification, a time limit, and traceability.

### Dimensions to Constrain

When reviewing a permission, do not only ask "who has access?". Check:

| Dimension | Verification Question | Example Constraint |
|---|---|---|
| Identity | Who is the acting subject or which workload? | Individual account, dedicated service identity |
| Action | What is permitted? | Read, list, create, update, delete, approve |
| Resource | Which objects can be acted upon? | A specific database, bucket, or namespace |
| Environment | Where does the permission apply? | Dev, staging, production |
| Data scope | Which portion of data can be viewed or changed? | A single tenant, schema, or field type |
| Time | How long does the permission exist? | A 60-minute JIT session |
| Conditions | When does the permission take effect? | MFA, trusted device, approved ticket |
| Context | From where and through which tool? | VPN, bastion, workload identity |

A permission may be narrow in action scope yet still too broad in resource scope. For example, read-only permission across all of production can expose sensitive data. Similarly, permission on a single bucket that includes delete and policy-change capabilities can cause severe impact.

## Classifying Identities to Manage

### Human Identities

Human identities include employees, contractors, support personnel, auditors, and users with access to administrative interfaces. Each person should use an individual account tied to a verified identity. Do not use shared accounts where multiple people operate together, because audit logs will not be able to identify who performed an action.

Basic controls:

- Individual accounts linked to the organization's identity provider.
- MFA for sensitive access and production environments.
- RBAC/ABAC based on role, group, task, and conditions.
- Administrative privileges separated from daily-use accounts.
- Production access granted upon request and time-bound where appropriate.
- Accounts for departing employees or role-changing staff revoked/updated promptly.
- Contractor access with an internal owner, defined scope, and expiration date.

Do not grant standing production access merely because someone belongs to a development team. Identify the actual task: viewing logs, performing deployments, running migrations, changing network settings, or handling incidents. Each task may require a different set of permissions.

### Service and Workload Identities

A service identity represents an application, worker, job, agent, or workload that needs to call APIs and access resources. Each workload should have its own identity or an identity separated by trust level, environment, and task.

For example, an invoice-processing worker should not share credentials with a user-facing API if the two components have different permissions and risk profiles. If one workload is compromised, dedicated permission scopes help limit lateral movement.

Prefer platform-managed workload identities or short-lived credential issuance mechanisms over static keys stored in images, source code, or configuration files. When secrets are needed, grant access only to the specific secrets the workload requires and record access events.

### Operational Tool Identities

Operational tools may include:

- CI/CD runners and deployment controllers.
- Infrastructure-as-code runners.
- Monitoring agents, log collectors, and tracing collectors.
- Backup/restore agents.
- Database migration tools.
- Configuration management and remote execution agents.
- Secret managers, key management services, and certificate automation.
- Incident automation or chatbots with execution permissions.

These tools often have broad permissions because they can modify infrastructure or multiple services. Separate identities by function and environment, restrict which runners can pick up production jobs, control who can edit pipelines, and log audit records for each execution.

A tool with a user interface does not automatically carry only the permissions of the currently logged-in user. Check the permissions of underlying integrations, bot tokens, API keys, and service accounts used by the tool as well.

## Building a Task-Based Permission Matrix

Role-based access control (RBAC) assigns permissions through roles. Attribute-based access control (ABAC) determines permissions based on attributes such as team, environment, resource tags, sensitivity level, time, or approval status.

RBAC helps standardize common tasks; ABAC adds fine-grained conditions and scope. Both can be combined.

Example permission matrix:

| Role/Identity | View Status | View Logs | Deploy | Modify Config | Delete Data |
|---|---:|---:|---:|---:|---:|
| Product support | Yes, per tenant | Limited | No | No | No |
| Developer | Yes | Yes, per service | Via approved pipeline | Not directly | No |
| Release operator | Yes | Yes | Yes, per release approval | Per approved change | No |
| SRE on-call | Yes | Yes | Per runbook/incident | JIT when needed | Only via special process |
| Auditor | Yes, read-only | Scoped audit logs | No | No | No |
| Backup workload | Read designated source | Write job logs | No | No | Cannot delete retention |

The matrix is a starting example, not a default policy. Each organization must define specific actions based on its systems, data, and separation of duties. Do not grant permissions based solely on job title if the task does not require them.

### Separation of Duties

Some actions require multiple roles to participate in order to reduce the risk of mistakes or abuse:

- The person creating a release does not simultaneously self-approve production releases in all cases.
- The person proposing a permission change does not grant administrative privileges to themselves.
- The person performing a restore does not self-validate data correctness if the process requires an independent data owner.
- The person changing retention or deleting backups should not simultaneously control the audit logs of that action.
- A secret manager administrator does not necessarily need to read secret contents if they only need to manage metadata and policies.

Separation of duties should not create bottlenecks that prevent incident resolution. For urgent tasks, a break-glass process with auditing and independent post-review is required.

## Controlling Production Access

Production typically contains live data and supports business operations, so access must be tighter than in lower environments.

A common model:

- Dev/staging allows development teams to experiment within a defined scope.
- Production read-only is granted to those who need to investigate, with sensitive data controls.
- Production changes go through an audited pipeline or change process.
- Direct write access is granted only to approved groups and tasks.
- Special administrative privileges use JIT or break-glass.
- Remote access passes through an identity-aware proxy, VPN, or bastion according to policy.

### Just-in-Time Access

JIT access grants permissions for a short duration for a specific task. The workflow typically includes:

1. The requester states the reason, resource, action, and required duration.
2. The system verifies identity, MFA, and device/network conditions.
3. The appropriate owner or approver approves the request.
4. Policy grants a time-bound role or credential.
5. Actions are audited and linked to a ticket/incident.
6. Permissions automatically expire or are revoked when the task finishes.
7. Managers review logs and confirm the outcome.

JIT helps reduce the number of accounts with standing production privileges. The granted duration should be sufficient to complete the task, but should not default to a full day or an indefinite period. For extended operations, users should renew through the same process rather than holding unbounded access.

### Break-Glass Access

Break-glass is emergency access used when normal processes cannot meet incident response requirements. For example, the primary identity provider fails and prevents the normal JIT flow, or access must be restored to resolve a severe incident.

A break-glass process needs to:

- Define permitted usage scenarios and authorized personnel.
- Separate emergency credentials from daily-use accounts.
- Protect credentials with a vault, MFA, or equivalent controls.
- Record the user, reason, timestamp, resource, and actions.
- Trigger an immediate alert whenever the credential is used.
- Enforce a time limit and revoke/rotate credentials after the event.
- Conduct an independent post-review and link to the incident record.

Do not use break-glass as a routine shortcut to bypass approvals. Repeated usage signals that normal access workflows or identity platform resilience need improvement.

## Managing Service Accounts and Workload Identities

A service account is a technical identity; it should not be treated like a shared user account. Each account needs an owner, purpose, environment, accessible resources, and a revocation method.

Minimum information to manage:

- Name and unique identifier.
- Owning workload or pipeline.
- Team/service owner.
- Allowed resources and APIs.
- Permissions and applicable conditions.
- Credential type, lifetime, and rotation policy.
- Environment and network scope.
- Creation date, review date, and expiration date if applicable.
- Status: active, deprecated, or revoked.

### Prefer Short-Lived Credentials

Short-lived credentials reduce the window during which a stolen secret can be used. Depending on the platform, you can use:

- Cloud workload identity or instance roles.
- Kubernetes service account tokens with appropriate audience and expiration.
- OAuth client credentials with short token TTLs.
- Automatically issued certificates with bounded lifecycles.
- Federated identity from CI/CD to the cloud provider.

Do not mount a cloud admin key into every pod or store production tokens in a repository. If a workload can obtain its identity from a metadata service or federation, restrict the trust relationship to the specific repository, branch, environment, namespace, or workload identity.

### When Static Secrets Are Still Required

Some legacy systems or external dependencies still require static API keys/passwords. In those cases:

- Store them in a secret manager, not in source code or images.
- Grant dedicated secret read access to the specific workload.
- Avoid sharing secrets across multiple services whenever they can be separated.
- Assign an owner and a rotation date.
- Monitor access events, exports, and policy changes.
- Maintain a rotation procedure for suspected exposure or personnel/workload changes.
- Verify the old secret is revoked after switching over.

Rotation succeeds only when the old credential is genuinely no longer accepted. Creating a new key while leaving the old key active indefinitely does not reduce risk.

## Pipeline and Deployment Tool Permissions

CI/CD can hold some of the most powerful identities. If a pipeline is modified or a runner is compromised, an attacker can deploy code, read secrets, or alter infrastructure.

Controls to consider:

- Separate build, test, approval, and deploy pipelines according to appropriate roles.
- Use federated identity or short-lived credentials for cloud access.
- Allow only trusted runners to execute jobs with production permissions.
- Restrict which repositories, branches, tags, and environments can request credentials.
- Protect pipeline definitions, reusable workflows, and action dependencies.
- Require approvals for sensitive environments.
- Scope deployment permissions by namespace, project, or service.
- Do not grant cluster-admin or subscription owner if the task only requires deploying a workload.
- Log the initiator, commit, artifact digest, approval, and deployment target.

For Infrastructure as Code, runner permissions often need to create or update resources. Separating state by environment and management scope prevents a single pipeline from modifying the entire organization. Control read access to state files because state can contain secrets or sensitive metadata.

## Access Permissions in Kubernetes and Cloud

### Kubernetes RBAC

Kubernetes `Role` and `RoleBinding` are namespace-scoped; `ClusterRole` and `ClusterRoleBinding` can grant permissions across the entire cluster. Use the narrowest appropriate scope.

Example of a Role that only allows reading pods and viewing logs in a namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-observer
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "list", "watch"]
~~~

This Role does not allow creating, modifying, or deleting workloads. If users need to deploy, use a separate role with only the required resources and verbs. Avoid granting wildcard permissions on `apiGroups`, `resources`, or `verbs` without a clear justification.

Points to verify:

- Which service account is attached to pods and which workloads use it?
- Is there unnecessary token automounting?
- Which `RoleBinding`/`ClusterRoleBinding` grants permissions via groups or service accounts?
- Are there bindings to `system:masters`, `cluster-admin`, or overly broad custom roles?
- Does the namespace boundary actually protect resources under the deployment model?
- Does admission policy block workloads from using sensitive service accounts?

### Cloud IAM

Cloud IAM often has roles at multiple levels: organization/account, folder/project/subscription, resource group, and specific resource. Permissions at parent levels can inherit down to many resources.

During review, check:

- Direct and group-based role bindings.
- Policy inheritance and organization-level permissions.
- Wildcard actions/resources.
- Impersonation, pass-role, service account key creation, or role assignment permissions.
- Audit, logging, key, and backup management permissions.
- Cross-account/cross-project permissions.
- Conditional access, MFA, and session duration.

Permissions that allow creating or assigning identities can be more dangerous than typical data-read permissions because they can enable privilege escalation later. Evaluate both direct permissions and the ability to self-grant permissions.

### Databases and Data

Database roles should separate read, write, schema migration, administration, and backup permissions. An application that only needs to read a few tables should not use a database superuser. A migration job may need DDL permissions during a deployment window, but the API does not need that credential at runtime.

For sensitive data, consider row-level security, column masking, tenant scoping, and access auditing. Read-only does not mean low risk if the data contains personal information, trade secrets, or authentication data.

## Permission Granting, Modification, and Revocation Lifecycle

Permissions must be managed throughout the identity lifecycle:

~~~text
Request
   |
   v
Owner and business justification
   |
   v
Approval and policy evaluation
   |
   v
Grant least-privilege access
   |
   v
Monitor and audit usage
   |
   v
Periodic recertification
   |
   +----> Still required? ---- Yes ---> Keep with scope review
   |                         |
   |                         No
   |                         v
   +---------------------- Revoke
                              |
                              v
                      Verify access removed
~~~

### Granting Access

Access requests should specify the receiving person or workload, task, resource, action, environment, duration, and approving owner. The system should grant existing standard roles rather than creating new custom policies for every request when standard roles already suffice.

### Modifying Access

When an employee changes teams, a workload changes duties, or a service is split, old permissions must be re-evaluated. Do not just add new permissions while keeping all old ones. Check inherited permissions via groups, role bindings, pipelines, and secret access.

### Revoking Access

When staff depart, contractors finish contracts, tokens are exposed, or workloads are retired:

- Disable or revoke the identity and active sessions.
- Revoke tokens, keys, certificates, and refresh tokens.
- Remove role bindings, group memberships, and policy grants.
- Rotate shared secrets if usage scope cannot be determined.
- Revoke permissions for runners, webhooks, integrations, and automations.
- Verify access has been removed via controlled access testing or policy evaluation checks.
- Store the audit record and owner confirmation.

Do not merely remove a user from one group if permissions are still granted directly or through another group. Verify effective permissions after revocation.

## Periodic Access Reviews and Detecting Excessive Permissions

Access review or recertification is the process where an owner confirms existing permissions are still necessary. Review cadence should be based on sensitivity and risk:

- Production administrative privileges and security controls: review more frequently.
- Access to sensitive data: on a cycle aligned with data policy.
- Contractor and temporary access: check expiration dates and contract status.
- Service accounts and pipeline identities: review when workloads, teams, or pipelines change.
- Rarely used or unused permissions: investigate and revoke if no confirmed need exists.

Indicators of excessive permissions:

- An account holds an administrative role but only reads logs.
- A service account has project-wide permissions while accessing only a single bucket.
- A token has no expiration or no rotation owner.
- A user belongs to multiple groups with overlapping permissions.
- Direct permissions persist after group-based roles have replaced them.
- Orphaned accounts with no owner or belonging to deleted workloads.
- Production permissions unused for a long time that remain active.
- A pipeline can modify the very policy controlling its own permissions.

Do not automatically delete a permission just because no usage is observed over a short period. A break-glass or restore permission may be rarely used yet essential during emergencies. Verify with the owner and check runbooks before revoking.

## Monitoring and Auditing Privileged Actions

Audit logs must record at minimum:

- Who or which workload performed the action.
- Timestamp and access source.
- Action, resource, and environment.
- Success/failure outcome.
- Relevant role, policy, or credential context where possible.
- Ticket, change, or incident reference.

For sensitive operations such as creating credentials, assigning admin roles, changing audit policies, deleting backups, or modifying network access, appropriate alerts or reviews are required. Audit logs should be sent to storage separated from accounts that have permission to perform the actions, with retention and controlled deletion rights.

Do not record secrets, private keys, access tokens, or sensitive payloads in audit logs. Logs must be sufficient for investigation without creating another data leak source.

## Checking Effective Permissions Instead of Only Reading Policies

An individual policy may appear narrow, yet actual effective permissions are aggregated from multiple sources: groups, inherited roles, resource policies, organization policies, service account bindings, token scopes, and impersonation rights.

To verify:

1. Identify the specific principal.
2. List direct groups, roles, and policy bindings.
3. Check permissions inherited from project, folder, account, or organization levels.
4. Check permissions obtainable via service account impersonation or role assumption.
5. Compute effective permissions on the target resource.
6. Test permitted actions and actions that must be denied in a test environment.
7. Save the policy evaluation or access review results.

For example, a user might lack direct delete permissions but belong to a group assigned the Editor role; or a pipeline might only have deploy permissions yet be able to impersonate an administrative service account. Reviewing individual bindings in isolation misses effective permissions.

### Negative Testing

Permission testing must prove both permitted actions and denied actions. For example:

- A log viewer can read assigned service logs but cannot read secrets.
- The `orders` pipeline can update workloads in the `orders` namespace but cannot modify the `payments` namespace.
- A backup workload can read the source and write to the backup destination but cannot delete retention locks.
- A support user can view order status for an assigned tenant but cannot access another tenant.
- A developer cannot self-assign a production admin role.

Negative tests must run using the actual principal or an equivalent test environment. Do not use an admin account to test permissions of a lower role, as the results will not reflect actual policy enforcement.

## Example: Verifying Permissions for an Order Processing Service

A system consists of `orders-api`, a payment processing worker, a deployment pipeline, and an SRE team on production call. The team builds a matrix:

| Identity | Task | Least Privilege | Constraint |
|---|---|---|---|
| Support agent | Look up order status | Read order status | Assigned tenant only; hide payment data |
| Developer | Investigate app errors | Read logs/traces | `orders` service only; no secret reads |
| Orders deploy pipeline | Deploy API/worker | Update deployment and rollout status | `orders` namespace; approved artifact digests only |
| Payment worker | Call payment provider and update status | Read payment secret; write required tables | Worker's own workload identity only |
| SRE on-call | Respond to incidents | Read production; JIT for write actions | Ticket/incident, MFA, short duration |
| Backup agent | Back up data | Read database backup interface; write backup objects | No permission to delete or alter retention |

The team runs the following checks:

1. The support agent cannot view orders belonging to another tenant.
2. Developers cannot read payment secrets or directly modify production deployments.
3. The pipeline deploys only image digests in the release catalog and cannot create IAM roles.
4. The payment worker cannot access databases or buckets of other services.
5. SREs have write access only during approved JIT sessions; permissions expire automatically.
6. The backup agent can write backups but cannot delete objects or modify the retention policy.
7. When the worker's identity is revoked, old tokens can no longer call the payment provider.

Results are stored alongside role definitions, policy evaluations, audit logs, and negative test evidence. If a pipeline is found to hold cluster-wide admin rights, the team creates an action item to scope the role to the namespace before ORR approval.

## Runbook When Overly Broad Permissions or Exposed Credentials Are Detected

### Step 1: Identify the Identity and Scope

- Identify the user, service account, workload, token, or tool involved.
- Determine effective permissions, accessible resources, and environments.
- Check when permissions were granted, the owner, approval source, and last usage.
- Search for anomalous activity in audit logs.

### Step 2: Reduce Risk

Depending on severity, disable the identity, revoke tokens, pause runners, remove role bindings, or restrict network access. Weigh operational impact: mistakenly revoking a backup or control-plane identity can disrupt recovery. For suspected exposed credentials, prioritize preventing further use and perform rotation per the runbook.

### Step 3: Verify Scope of Impact

- Review actions performed using that identity.
- Check secrets, data, or resources that may have been read, modified, or deleted.
- Check for newly created identities, privilege escalations, or audit modifications.
- Identify shared credentials and dependent workloads.
- Preserve logs and evidence for investigation.

### Step 4: Restore Access Safely

Create a new identity or credential with narrow scope, update workloads, verify operation, and revoke the old credential. Do not re-enable broad roles just to restore the service quickly before understanding the root cause. If emergency privileges are needed, use break-glass per policy and record the incident reference.

### Step 5: Post-Review and Prevent Recurrence

Record time to detect, time to revoke, permission scope, actions that occurred, and reconciliation results. Update access reviews, pipeline policies, secret rotation, alerts, and runbooks. Assign an owner and expiration date to any remaining excessive permissions.

## Evidence Required for Operational Readiness Review

Reviewers should verify:

- An inventory of human, service/workload, and operational tool identities with owners.
- A permission matrix by task, resource, environment, and action.
- Evaluated RBAC/ABAC policies and effective permissions.
- Shared accounts, broad admin roles, and wildcard permissions remediated or covered by approved exceptions.
- MFA and production access conditions enabled per policy.
- JIT/break-glass with approval, expiry, auditing, alerting, and post-review.
- Dedicated service identities, workload identities, or short-lived credentials used where appropriate.
- Secrets stored in a secret manager with owners, rotation, and revocation tests.
- CI/CD runners and operational tools scoped to project/namespace/service.
- Appropriate separation of backup, restore, key management, and audit log permissions.
- Access reviews with cadence, owners, confirmation evidence, and revocation procedures.
- Tested offboarding and role-change workflows.
- Negative tests proving out-of-scope actions are denied.
- Audit logs stored separately with retention and without secrets.
- Executable runbooks for handling exposed credentials or overly broad permissions.
- Remaining exceptions have justification, owner, expiration date, and risk acceptor.

If the owner of a service account cannot be identified, effective permissions cannot be proven, or old credentials cannot be revoked, this represents a significant operational safety gap. ORR must document the impact and conditions that must be completed before production handoff.

## Common Mistakes

- **Using shared accounts:** impossible to identify who performed an action.
- **Granting permissions by job title:** permissions do not reflect actual tasks.
- **Using admin privileges for workloads:** an application vulnerability can escalate into full-environment control.
- **Using long-lived static credentials:** extends the exploitation window if a secret is leaked.
- **Failing to separate environments:** staging credentials can access production.
- **Checking only direct policies:** misses inherited permissions, groups, or impersonation.
- **Treating read-only as completely safe:** sensitive data can still be exfiltrated.
- **JIT without automatic expiration:** temporary privileges become standing privileges.
- **Unaudited break-glass access:** emergency actions cannot be post-reviewed.
- **Pipelines able to self-grant permissions:** a pipeline change can bypass controls.
- **Deleting users while keeping tokens:** old sessions or credentials remain active.
- **Skipping negative permission tests:** only proves allowed actions work, not that out-of-scope actions are blocked.
- **Failing to check audit/backup deletion rights:** evidence or recovery data can be destroyed.

## Maintaining Controls After Deployment

Service owners are responsible for application identities and permissions; team leads confirm team members' permissions; IAM/security teams maintain the identity provider, role catalog, MFA, and access reviews; platform teams manage workload identities, Kubernetes/cloud IAM, and runners; SRE/operations maintain JIT, break-glass, auditing, and runbooks.

Review permissions when staff change, workloads are split/merged, pipelines change sources, services add dependencies, data sensitivity increases, or environments expand. Periodically check for orphaned accounts, unrotated tokens, unused roles, and inherited permissions. After any credential or unauthorized-access incident, re-verify effective permissions and check whether the same permission pattern exists in other services.

Verifying least privilege for users, services, and operational tools limits incident blast radius and ensures every production action has a clear identity, justification, and trail. When permissions are task-based, appropriately time-bound, verified at the effective level, and revocable, the organization has concrete evidence to evaluate security readiness in the Operational Readiness Review.
